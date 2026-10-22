"""Lo real ordenado igual que el presupuesto: resultados por entidad y mes, estado de situación patrimonial y flujo de fondos.

Formato común (lo usan el motor, el control y la pantalla):
  resultados → filas (ym, entidad, linea, detalle, cuenta, capa, usd), signo de resultado (+ ingreso, − gasto).
  balance    → índice ym, columnas config.ACTIVO + config.PASIVO + «Patrimonio neto».
"""
from __future__ import annotations

import json
import pathlib
import re

import numpy as np
import pandas as pd

import config as C

DIR = pathlib.Path(__file__).parent / "datos"
CAT = json.loads((DIR / "categoria_cuentas.json").read_text(encoding="utf-8"))

LINEAS_ER = ["Ventas", "Costo de ventas", "Bonificaciones y recuperos", "Gastos", "Resultados financieros", "Impuesto a las ganancias"]


# ---------------------------------------------------------------- tipo de cambio
def _mediana_ponderada(g: pd.DataFrame) -> float:
    g = g.sort_values("cot")
    c = g.peso.cumsum().values
    return float(g.cot.values[np.searchsorted(c, c[-1] / 2)])


def tipos_de_cambio(R: dict) -> pd.DataFrame:
    """TC de cierre (facturas USD de los últimos 7 días) y de referencia (todo el mes), como desab_metrics."""
    T = R["tc"]
    T = T[(T.cot > 0) & (T.peso > 0)]
    cie = T[T.fin_mes == 1].groupby("ym")[["cot", "peso"]].apply(_mediana_ponderada)
    ref = T.groupby("ym")[["cot", "peso"]].apply(_mediana_ponderada)
    idx = sorted(set(cie.index) | set(ref.index))
    return pd.DataFrame({"cierre": cie.reindex(idx), "referencia": ref.reindex(idx)}).ffill().bfill()


# ---------------------------------------------------------------- categoría de cada cuenta
def categoria(cta: str, tg=None) -> str:
    if cta in CAT:
        return CAT[cta]
    vecinas = [v for k, v in CAT.items() if k.startswith(cta[:13])] or [v for k, v in CAT.items() if k.startswith(cta[:9])]
    if vecinas:
        return max(set(vecinas), key=vecinas.count)
    return "GO" if cta.startswith("5") else "OI"


def es_sueldo(cta: str, des: str) -> bool:
    d = " " + (des or "").upper() + " "
    return cta.startswith(C.PREFIJOS_SUELDOS) or any(p in d for p in C.PALABRAS_SUELDOS)


def _plaza_de_cuenta(cta: str, des: str) -> str | None:
    """Plaza responsable del gasto. Igual que el ROIC por plaza (sufijo + nombre), con dos cambios para presupuestar por
    responsable: los centros de distribución (5.1.08) son de Logística de abastecimiento, y el sueldo comercial con el
    nombre de una plaza (PTAS OESTE, TEO CENTRO, VILLA DOLORES…) es de esa plaza aunque el sufijo no coincida."""
    if cta.startswith(("5.1.05", "5.1.08")):
        return None
    d = " " + (des or "").upper()
    p = C.X2P.get(cta[-3:])
    if p and any(t in d for t in C.TOKENS[p]):
        return p
    if cta.startswith("5.1.01.06"):
        hits = {q for q, ts in {**C.TOKENS, **C.TOKENS_EXTRA}.items() for t in ts if t in d}
        if len(hits) == 1:
            return hits.pop()
    return None


def _area_de_cuenta(cta: str, cat: str) -> str:
    if cta.startswith("5.1.05.00."):
        return C.AREA_CODIGO.get(cta[10:13], "Dirección y administración")
    if cta.startswith(("5.1.08", "4.1.05.01")):
        return "Logística de abastecimiento"
    if cta.startswith("4.1.05.02"):
        return "Planta de fertilizantes CPyD"
    if cta.startswith("4.1.05.04"):
        return "Marketing"
    if cta.startswith(("5.1.06.05", "5.1.01.17")):
        return "TIC y RRHH"
    if cta.startswith("5.1.01.08"):
        return "Logística de abastecimiento"
    if cta.startswith(("5.1.01.15", "5.1.01.19")):
        return "Créditos y cobranzas"
    if cta.startswith("5.1.01.09"):
        return "Impuestos sobre ventas y débitos bancarios"
    if cat == "AM":
        return "Amortizaciones centrales"
    if cta.startswith("5.1.01.18"):
        return "Marketing"
    if cta.startswith(("5.1.01.06", "5.1.01.10", "5.1.01.11")):
        return "Comercialización sin sucursal"
    return "Dirección y administración"


# ---------------------------------------------------------------- resultados por entidad
def resultados(R: dict) -> pd.DataFrame:
    filas = []
    # 1) venta y costo de facturas de insumos por plaza y rubro (rubros 1-4; combustibles y granos salen de cuentas)
    V = R["ventas"].copy()
    V["ent"] = V.suc.map(C.S2P)
    V = V[V.ent.notna() & V.rub.isin([1, 2, 3, 4])]
    g = V.groupby(["ym", "ent", "rub"])[["usd", "costo"]].sum().reset_index()
    for r in g.itertuples(index=False):
        filas.append((r.ym, r.ent, "Ventas", C.RUBROS[r.rub], "", "", r.usd))
        filas.append((r.ym, r.ent, "Costo de ventas", C.RUBROS[r.rub], "", "", -r.costo))
    fac = g.groupby("ym")[["usd", "costo"]].sum()

    # 2) cuentas de resultado
    A = R["resultados"].copy()
    A["x"] = -A.usd                         # signo de resultado
    A["cat"] = [categoria(c) for c in A.cta]
    cont_v = pd.Series(0.0, index=fac.index)
    cont_c = pd.Series(0.0, index=fac.index)
    for r in A.itertuples(index=False):
        cta, des, cat, x, ym = r.cta, r.des, r.cat, r.x, r.ym
        if cat == "RF":
            filas.append((ym, "Corporativo", "Resultados financieros", des, cta, "RF", x)); continue
        if cat == "IG":
            filas.append((ym, "Corporativo", "Impuesto a las ganancias", des, cta, "IG", x)); continue
        if cta.startswith(("4.1.01.01.005", "5.1.09")):
            ln = "Ventas" if cta.startswith("4") and cat == "V" else ("Costo de ventas" if cta.startswith("5.1.09.10") else "Gastos")
            det = "Combustibles" if ln != "Gastos" else des
            filas.append((ym, "Combustibles", ln, det, cta, "" if ln != "Gastos" else cat, x)); continue
        if cta.startswith(("4.1.02", "5.1.02")):
            ln = "Ventas" if cta.startswith("4") else ("Costo de ventas" if cat in ("CV", "V") else "Gastos")
            filas.append((ym, "Granos", ln, "Granos" if ln != "Gastos" else des, cta, "" if ln != "Gastos" else cat, x)); continue
        if cta.startswith("4.1.06.01"):
            filas.append((ym, "_bonif", "Bonificaciones y recuperos", "Bonificaciones de proveedores", cta, "", x)); continue
        if cat in ("V", "CV") or cta.startswith(("5.1.01.12", "5.1.01.14")):
            if cat == "V":
                cont_v[ym] = cont_v.get(ym, 0) + x
            else:
                cont_c[ym] = cont_c.get(ym, 0) + x
            continue
        p = _plaza_de_cuenta(cta, des)
        ent = p or _area_de_cuenta(cta, cat)
        ln = "Bonificaciones y recuperos" if cta.startswith("4") and cat == "OI" and not p else "Gastos"
        filas.append((ym, ent, ln, des, cta, cat, x))
    # 3) diferencia entre contabilidad y facturas (precio contable, notas de crédito sin artículo, costo asignado tarde)
    for ym in sorted(set(cont_v.index) | set(fac.index)):
        fv = fac.usd.get(ym, 0.0); fc = fac.costo.get(ym, 0.0)
        filas.append((ym, "Diferencia de costo contable", "Ventas", "Ajuste contable", "", "", cont_v.get(ym, 0.0) - fv))
        filas.append((ym, "Diferencia de costo contable", "Costo de ventas", "Ajuste contable", "", "", cont_c.get(ym, 0.0) + fc))
    df = pd.DataFrame(filas, columns=["ym", "entidad", "linea", "detalle", "cuenta", "capa", "usd"])
    # 4) bonificaciones de proveedores a las plazas por su venta de fitosanitarios y semillas del mes
    fs = df[(df.linea == "Ventas") & df.detalle.isin(["Fitosanitarios", "Semillas"]) & df.entidad.isin(list(C.PLAZAS))]
    fs = fs.groupby(["ym", "entidad"]).usd.sum()
    bon = df[df.entidad == "_bonif"].groupby("ym").usd.sum()
    extra = []
    for ym, b in bon.items():
        s = fs.get(ym)
        if s is None or s.sum() <= 0:
            extra.append((ym, "Dirección y administración", "Bonificaciones y recuperos", "Bonificaciones de proveedores", "", "", b)); continue
        for ent, v in (s / s.sum()).items():
            extra.append((ym, ent[1] if isinstance(ent, tuple) else ent, "Bonificaciones y recuperos", "Bonificaciones de proveedores", "4.1.06.01", "", b * v))
    df = pd.concat([df[df.entidad != "_bonif"], pd.DataFrame(extra, columns=df.columns)], ignore_index=True)
    df["ej"] = df.ym.map(C.ejercicio)
    df["sueldo"] = [(l == "Gastos") and es_sueldo(c, d) for l, c, d in zip(df.linea, df.cuenta, df.detalle)]
    return df


# ---------------------------------------------------------------- estado de situación patrimonial
def balance(R: dict, tc: pd.DataFrame) -> pd.DataFrame:
    P = R["patrimonial"]
    piv = P.pivot_table(index="ym", columns="cta", values="ars", aggfunc="sum").fillna(0.0).sort_index().cumsum()
    meses = [m for m in piv.index if m >= "2019-07"]
    piv = piv.loc[meses]
    t = tc.cierre.reindex(meses).ffill()
    out = {}
    usados = set()
    for linea, prefs in C.BALANCE.items():
        cols = [c for c in piv.columns if c.startswith(tuple(prefs))]
        usados |= set(cols)
        s = piv[cols].sum(axis=1)
        out[linea] = s if linea in C.ACTIVO else -s
    resto = [c for c in piv.columns if c not in usados and c[0] in "12"]
    if resto:   # cuentas patrimoniales fuera del mapa: a «Otros créditos» / «Otras deudas» para que el balance cierre
        ra = piv[[c for c in resto if c[0] == "1"]].sum(axis=1)
        rp = piv[[c for c in resto if c[0] == "2"]].sum(axis=1)
        out["Otros créditos"] = out["Otros créditos"] + ra
        out["Otras deudas"] = out["Otras deudas"] - rp
    rp = R["resultados_patrimonio"].set_index("ym").ars.reindex(piv.index).fillna(0.0).cumsum() + R["resultados_previos"].ars.sum()
    cap = piv[[c for c in piv.columns if c.startswith("3")]].sum(axis=1)
    out["Patrimonio neto"] = -(cap + rp)
    B = pd.DataFrame(out).div(t, axis=0)
    B["Activo"] = B[C.ACTIVO].sum(axis=1)
    B["Pasivo"] = B[C.PASIVO].sum(axis=1)
    B["Diferencia"] = B.Activo - B.Pasivo - B["Patrimonio neto"]
    return B


DIAS_COBRO_COMBUSTIBLES = 16.0   # cobro real de las facturas en pesos de combustibles (medido por la consultoría: 15,8–16,1 días)


def deudores_por_negocio(R: dict, B: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
    """Créditos por ventas de cada negocio. Combustibles factura en pesos y pbi_deuda_clie sólo trae la deuda en USD: su saldo
    es la venta de 12 meses × 16 días. El resto del saldo contable se reparte entre las plazas con la deuda en USD por sucursal."""
    D = R["deuda_clientes"].copy()
    D["ym"] = D.fecha.astype(str).str[:7]
    D["ent"] = D.suc.map(C.S2P)
    D["v"] = np.where(D.tipo == "Deuda u$s", D.sub_total, -D.sub_total)
    D = D[D.ent.notna()]
    s = D.groupby(["ym", "ent"]).v.sum().unstack().fillna(0.0).clip(lower=0)
    s = s.div(s.sum(axis=1), axis=0)
    s = s.reindex(B.index).ffill().bfill()
    vc = df[(df.entidad == "Combustibles") & (df.linea == "Ventas")].groupby("ym").usd.sum()
    comb = (vc.rolling(12, min_periods=12).sum() * DIAS_COBRO_COMBUSTIBLES / 365).reindex(B.index)
    comb = comb.fillna(comb.dropna().iloc[0] if comb.notna().any() else 0.0)
    out = s.mul(B["Créditos por ventas"] - comb, axis=0).fillna(0.0)
    out["Combustibles"] = comb
    return out


# ---------------------------------------------------------------- estados consolidados
def er_consolidado(df: pd.DataFrame) -> pd.DataFrame:
    """Estado de resultados mensual consolidado (USD)."""
    g = lambda m: df[m].groupby("ym").usd.sum()
    E = pd.DataFrame({
        "Ventas": g(df.linea == "Ventas"),
        "Costo de ventas": g(df.linea == "Costo de ventas"),
        "Bonificaciones y recuperos": g(df.linea == "Bonificaciones y recuperos"),
    }).fillna(0.0)
    G = df[df.linea == "Gastos"]
    for cod, nom in C.CAPAS.items():
        if cod == "AM":
            continue
        E[f"Gastos: {nom.lower()}"] = G[G.capa == cod].groupby("ym").usd.sum()
    E = E.fillna(0.0)
    E["Margen bruto"] = E.Ventas + E["Costo de ventas"]
    # Estructura = gastos fijos + semifijos + variables (+ amortizaciones en «Estructura total»). Otros ingresos y cargos
    # internos van aparte para no netear la estructura. Cada asiento en USD de su fecha (el tablero de la consultoría
    # convierte los pesos al TC de referencia del mes: por eso su «gastos_estructura» de EJ26 es 17,19 y acá 16,3).
    E["Otros ingresos operativos"] = E["Gastos: cargos internos"] + E["Gastos: otros ingresos"]
    E["Estructura"] = E["Gastos: fijo"] + E["Gastos: semifijo y no recurrente"] + E["Gastos: variable"]
    E["EBITDA"] = E["Margen bruto"] + E["Bonificaciones y recuperos"] + E["Otros ingresos operativos"] + E.Estructura
    E["Amortizaciones"] = G[G.capa == "AM"].groupby("ym").usd.sum().reindex(E.index).fillna(0.0)
    E["Estructura total"] = E.Estructura + E.Amortizaciones
    E["EBIT"] = E.EBITDA + E.Amortizaciones
    E["Resultados financieros"] = g(df.linea == "Resultados financieros").reindex(E.index).fillna(0.0)
    E["Resultado antes de impuestos"] = E.EBIT + E["Resultados financieros"]
    E["Impuesto a las ganancias"] = g(df.linea == "Impuesto a las ganancias").reindex(E.index).fillna(0.0)
    E["Resultado neto"] = E["Resultado antes de impuestos"] + E["Impuesto a las ganancias"]
    E["Sueldos y cargas"] = df[df.sueldo].groupby("ym").usd.sum().reindex(E.index).fillna(0.0)
    return E


ORDEN_ER = ["Ventas", "Costo de ventas", "Margen bruto", "Bonificaciones y recuperos", "Otros ingresos operativos",
            "Gastos: fijo", "Gastos: semifijo y no recurrente", "Gastos: variable", "Estructura", "EBITDA", "Amortizaciones",
            "EBIT", "Resultados financieros", "Resultado antes de impuestos", "Impuesto a las ganancias", "Resultado neto",
            "Estructura total", "Sueldos y cargas"]


def flujo(E: pd.DataFrame, B: pd.DataFrame) -> pd.DataFrame:
    """Flujo de fondos mensual por el método indirecto. En lo real, la línea «Remedición y conversión» es la diferencia
    entre la variación de caja en USD y lo que explican resultado y variaciones: saldos en pesos que cambian de valor en
    dólares con el tipo de cambio (y el ajuste por inflación contable)."""
    idx = [m for m in B.index if m in E.index]
    d = B.diff().reindex(idx)          # la variación se toma contra el mes anterior aunque esté fuera de la ventana
    E = E.reindex(idx).fillna(0.0); B = B.reindex(idx)
    F = pd.DataFrame(index=idx)
    F["Resultado neto"] = E["Resultado neto"]
    F["Amortizaciones"] = -E.Amortizaciones
    F["Créditos por ventas"] = -d["Créditos por ventas"]
    F["Bienes de cambio"] = -d["Bienes de cambio"]
    F["Otros créditos"] = -d["Otros créditos"]
    F["Deudas comerciales"] = d["Deudas comerciales"]
    F["Deudas fiscales y otras"] = d["Deudas fiscales"] + d["Otras deudas"]
    F["Flujo operativo"] = F.sum(axis=1)
    # inversión bruta = variación del neto + amortización del mes (E.Amortizaciones es negativa)
    F["Inversiones en bienes de uso"] = -(d["Bienes de uso netos"] - E.Amortizaciones) - d["Inversiones"]
    F["Flujo libre"] = F["Flujo operativo"] + F["Inversiones en bienes de uso"]
    F["Deudas financieras"] = d["Deudas financieras"]
    dpn = d["Patrimonio neto"] - E["Resultado neto"]
    F["Remedición y conversión"] = d["Disponibilidades"] - (F["Flujo libre"] + F["Deudas financieras"])
    F["Variación de caja"] = d["Disponibilidades"]
    F["Caja al cierre"] = B["Disponibilidades"]
    F.attrs["dpn_no_resultado"] = dpn
    return F


DIA_CIERRE = 21   # el mes contable se cierra alrededor del día 21 del mes siguiente (relevamiento de control interno)


def ultimo_mes_cerrado(hoy=None) -> str:
    import datetime as dt
    hoy = hoy or dt.date.today()
    y, m = hoy.year, hoy.month - (1 if hoy.day >= DIA_CIERRE else 2)
    while m < 1:
        y, m = y - 1, m + 12
    return f"{y}-{m:02d}"


def cargar(R: dict | None = None) -> dict:
    import extraer
    R = R or extraer.leer()
    if R is None:
        raise RuntimeError("No hay foto de lo real: correr Actualizar (extraer.py).")
    tc = tipos_de_cambio(R)
    df = resultados(R)
    B = balance(R, tc)
    E = er_consolidado(df)
    F = flujo(E, B)
    deud = deudores_por_negocio(R, B, df)
    vend = R["vendedores"].copy()
    vend["ent"] = np.where(vend.suc == C.SUC_COMBUSTIBLES, "Combustibles", vend.suc.map(C.S2P))
    vend = vend[vend.ent.notna()].groupby(["ym", "ent"]).vend.sum().unstack().fillna(0)
    return {"generado": R["generado"], "hasta": R["hasta"], "cerrado": min(ultimo_mes_cerrado(), R["hasta"]), "tc": tc, "resultados": df, "balance": B, "er": E, "flujo": F,
            "deudores": deud, "vendedores": vend}
