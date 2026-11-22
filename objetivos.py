"""Objetivos y restricciones del presupuesto: los cuatro objetivos del plan (rentable, líquido, solvente, riesgo y gobierno)
medidos con los topes que se firmaron (config.OPERATIVOS mes a mes y config.APETITO con Monte Carlo) más la rentabilidad del año.

evaluar(sup) -> {"cumple", "fuera", "checks": [...], "margen": {...}}
Cada check trae su valor, su tope, si está dentro y qué hay que cambiar para entrar. Un presupuesto sólo se aprueba si cumple todos.
"""
from __future__ import annotations

import numpy as np

import config as C
import motor
import optimizar

OBJETIVO = {
    "ebit": "Rentable", "eva": "Rentable", "estructura": "Rentable", "estructura_venta": "Rentable", "topes": "Rentable",
    "caja": "Líquido", "liq_acida": "Líquido", "p_caja_min": "Líquido", "cfar": "Líquido",
    "pct_proveedores": "Solvente", "apalancamiento": "Solvente", "uso_linea": "Solvente", "deuda_p90": "Solvente",
    "pn_min_p10": "Solvente", "p_pn_neg": "Solvente",
    "eva_p10": "Riesgo y gobierno", "p_eva_pos": "Riesgo y gobierno", "dividendos": "Riesgo y gobierno",
}
CAMBIO = {
    "caja": "Tomar línea antes del pico o bajar días de inventario y de cobro en esos meses.",
    "liq_acida": "Bajar inventario (días) y cobrar antes: la caja y los deudores tienen que cubrir el 80 % de proveedores y bancos.",
    "pct_proveedores": "Que los proveedores financien menos: convenio de plazo, línea comprometida o capital propio en lugar de plazo comercial.",
    "apalancamiento": "Bajar deuda total contra el patrimonio: capital de trabajo más chico y dividendos en cero.",
    "uso_linea": "La deuda bancaria come más del 85 % de la línea: bajar capital de trabajo o ampliar la línea comprometida.",
    "estructura_venta": "Recortar estructura fija o pasar fijo a variable (comisiones) hasta que la estructura de 12 meses quede ≤ 11 % de la venta.",
    "p_caja_min": "Subir la reserva o la línea no usada: hoy más de 1 de cada 10 futuros rompe la caja mínima algún mes.",
    "cfar": "La caja en riesgo supera la línea no usada: ampliar la línea o bajar el pico de capital de trabajo.",
    "deuda_p90": "En el futuro malo la deuda pasa la línea comprometida: ampliar la línea o bajar días de inventario y cobro.",
    "pn_min_p10": "El patrimonio no puede quedar negativo ni en el futuro malo: menos dividendos, más resultado.",
    "p_pn_neg": "Bajar la probabilidad de patrimonio negativo: más resultado o menos deuda.",
    "eva_p10": "El futuro malo destruye demasiado valor: más margen, menos estructura o menos capital.",
    "p_eva_pos": "Menos de la mitad de los futuros crea valor: activar palancas (Optimizar) o subir margen.",
}


def _m(x: float) -> str:
    return f"{x / 1e6:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _accion(k: str, o: dict, sup: dict, tope: float, fuera: list[int]) -> str:
    """Qué hacer para entrar en el límite, con el monto del peor mes."""
    if not fuera:
        return ""
    B = o["balance"].reindex(o["meses"]); M = o["meses"]
    caja, deu = B["Disponibilidades"].values + B["Inversiones"].values, B["Créditos por ventas"].values
    prov, ban, pn = B["Deudas comerciales"].values, B["Deudas financieras"].values, B["Patrimonio neto"].values
    mes = lambda i: M[i]
    if k == "liq_acida":
        falta = {i: tope * (prov[i] + ban[i]) - (caja[i] + deu[i]) for i in fuera}
        i = max(falta, key=falta.get)
        return (f"Faltan {_m(falta[i])} M de caja y deudores contra proveedores y bancos (peor: {mes(i)}). Se logra bajando "
                f"inventario en ese monto (se paga menos a proveedores) o cancelando deuda de proveedores con fondos propios.")
    if k == "pct_proveedores":
        x = {i: (prov[i] - tope * (prov[i] + ban[i] + pn[i])) / (1 - 0) for i in fuera}
        i = max(x, key=x.get)
        return (f"Los proveedores financian {_m(x[i])} M de más (peor: {mes(i)}). Reemplazar ese plazo comercial por línea "
                f"bancaria comprometida o por capital propio (sin dividendos), o bajar el inventario que lo genera.")
    if k == "caja":
        x = {i: tope - caja[i] for i in fuera}
        i = max(x, key=x.get)
        return f"Faltan {_m(x[i])} M para la caja mínima en {mes(i)}: tomar línea antes o adelantar cobranzas."
    if k in ("apalancamiento", "uso_linea"):
        return CAMBIO.get(k, "")
    if k == "estructura_venta":
        return CAMBIO[k] + " Meses fuera: " + ", ".join(mes(i) for i in fuera) + "."
    return ""


def margen_necesario(o: dict, sup: dict) -> dict:
    """Margen bruto mínimo sobre la venta para pagar la estructura (EBIT = 0) y el costo del capital (EVA = 0), por mes y año."""
    E = o["er"]; n = len(E)
    V = E.Ventas.values; MB = E["Margen bruto"].values
    B = (E["Bonificaciones y recuperos"] + E["Otros ingresos operativos"]).values
    ES = -E["Estructura"].values; AM = -E["Amortizaciones"].values
    fin = sup["finanzas"]
    # EBIT que paga el capital: medición oficial (WACC de las fuentes con costo sobre el capital con el crédito de proveedores con costo, menos su interés; sin subsidio desde 09/11/2026)
    cargo = np.asarray(o["cargo_ebit"], float) if "cargo_ebit" in o else fin["wacc"] / 12 * np.asarray(o["capital"], float) / (1 - fin["tasa_impuesto"])
    tope = C.OPERATIVOS["estructura_venta"]["valor"]
    fijo = -(E["Gastos: fijo"] + E["Gastos: semifijo y no recurrente"]).values
    var = -E["Gastos: variable"].values
    d = lambda a, b: np.divide(a, b, out=np.full(n, np.nan), where=np.abs(b) > 1)
    Vt = V.sum()
    return {"meses": o["meses"], "venta": V.tolist(), "margen": d(MB, V).tolist(),
            "ebit0": d(ES + AM - B, V).tolist(), "eva0": d(ES + AM - B + cargo, V).tolist(),
            "fijo_pct": d(fijo, V).tolist(), "variable_pct": d(var, V).tolist(),
            "anual": {"venta": float(Vt), "margen": float(MB.sum() / Vt), "ebit0": float((ES + AM - B).sum() / Vt),
                      "eva0": float((ES + AM - B + cargo).sum() / Vt), "estructura": float(ES.sum() / Vt),
                      "fijo": float(fijo.sum() / Vt), "variable": float(var.sum() / Vt), "bonif": float(B.sum() / Vt),
                      "amort": float(AM.sum() / Vt), "cargo_capital": float(cargo.sum() / Vt),
                      "ebit0_tope": float((tope * Vt + AM.sum() - B.sum()) / Vt),
                      "eva0_tope": float((tope * Vt + AM.sum() - B.sum() + cargo.sum()) / Vt), "tope_estructura": tope}}


def evaluar(sup: dict, mc_n: int = 200, o: dict | None = None) -> dict:
    o = o or motor.calcular(sup)
    E, I, M = o["er"], o["indicadores"], o["meses"]
    venta = float(E.Ventas.sum()); ebit = float(E.EBIT.sum()); estr = float(-E["Estructura total"].sum())
    tope_e = C.OPERATIVOS["estructura_venta"]["valor"]
    checks = []

    def add(i, txt, valor, tope, sentido, unidad, ok, cambio="", meses=None, detalle=None):
        checks.append({"id": i, "objetivo": OBJETIVO.get(i, "Riesgo y gobierno"), "txt": txt, "valor": valor, "tope": tope,
                       "sentido": sentido, "unidad": unidad, "ok": bool(ok), "cambio": "" if ok else cambio,
                       "meses_fuera": meses or [], "detalle": detalle})

    add("ebit", "EBIT del año", ebit, 0, ">", "usd", ebit > 0, f"Faltan {-ebit / 1e6:.2f} M de EBIT: más margen bruto o menos estructura.")
    eva = float(o["eva_anual"])
    add("eva", "EVA del año (NOPAT − costo del capital)", eva, 0, ">=", "usd", eva >= 0,
        f"Faltan {-eva / 1e6:.2f} M de EVA: subir margen, bajar estructura o bajar el capital de trabajo.")
    exc = estr - tope_e * venta
    add("estructura", "Estructura total / venta del año", estr / venta if venta else None, tope_e, "<=", "pct", exc <= 0,
        f"Sobran {_m(exc)} M de estructura: recortarlos (o vender {_m(exc / tope_e)} M más con la misma estructura).")
    try:
        tp = optimizar.topes_estructura(sup, o)
        fuera = tp[tp.exceso > 1000]
        add("topes", "Fijo propio de cada plaza y negocio dentro de su tope", int(len(fuera)), 0, "<=", "n", not len(fuera),
            "Recortar el fijo de: " + ", ".join(f"{r.entidad} {r.exceso / 1e3:,.0f} mil".replace(",", ".") for r in fuera.itertuples()),
            detalle=[{"entidad": r.entidad, "exceso": float(r.exceso), "tope": float(r.tope)} for r in fuera.itertuples()])
    except Exception:
        pass
    for k, L in C.OPERATIVOS.items():
        if k not in I:
            continue
        v = I[k].values.copy()
        re_ = sup.get("real") or {}
        if re_.get("hasta"):         # reforecast: los meses reales (y el que está cerrando) ya no se deciden; se exige desde el primero que sí
            desde = re_.get("decide_desde") or re_["hasta"]
            v[[m < desde if re_.get("decide_desde") else m <= desde for m in M]] = np.nan
        tope = sup["finanzas"]["caja_minima"] if k == "caja" else L["valor"]
        tol = 1.0 if k == "caja" else 1e-9
        ok = np.isnan(v) | ((v >= tope - tol) if L["sentido"] == ">=" else (v <= tope + tol))
        peor = float(np.nanmin(v) if L["sentido"] == ">=" else np.nanmax(v))
        add(k, L["txt"] + " (peor mes)", peor, tope, L["sentido"], L["unidad"], bool(ok.all()),
            _accion(k, o, sup, tope, [i for i in range(len(M)) if not ok[i]]) or CAMBIO.get(k, ""),
            [M[i] for i in range(len(M)) if not ok[i]])
    mc = motor.montecarlo(sup, mc_n)
    for l in mc.get("limites", []):
        cam = CAMBIO.get(l["id"], "")
        if l["id"] in ("deuda_p90", "cfar") and l["valor"] is not None and l["limite"] is not None:
            cam = (f"Excede en {_m(l['valor'] - l['limite'])} M: ampliar la línea comprometida en ese monto o liberar la misma "
                   f"caja de capital de trabajo (≈ {(l['valor'] - l['limite']) / max(float(E.Ventas.sum()) / 365, 1):.0f} días de venta "
                   "entre inventario y cobro).")
        add(l["id"], l["txt"], l["valor"], l["limite"], l["sentido"], l["unidad"], l["dentro"], cam)
    otros_fuera = any(not c["ok"] for c in checks)
    div = float(sup["finanzas"].get("dividendos", 0) or 0)
    add("dividendos", "Dividendos en cero hasta volver al apetito de riesgo", div, 0, "<=", "pct", div <= 0 or not otros_fuera,
        "Hay límites fuera: los dividendos tienen que quedar en 0 % hasta volver al apetito.")
    fuera = [c for c in checks if not c["ok"]]
    return {"cumple": not fuera, "fuera": len(fuera), "total": len(checks), "checks": checks,
            "margen": margen_necesario(o, sup), "p_eva_pos": mc.get("p_eva_pos"), "eva": eva, "ebit": ebit, "venta": venta}
