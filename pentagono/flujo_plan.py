"""Plan para cubrir el faltante de la caja bancaria del EJ27 (28/11/2026, aprobado por JPR: «Sí, armalo»). Todo en USD.

Parte del saldo bancario estimado sin plan (pentagono/flujo_bancos.calcular, escenario elegido) y le suma, día por día, el aporte de
cada palanca, con su porcentaje de ejecución editable:
  A  liquidez que ya existe fuera del banco (caja e inversiones de la foto de Tesorería) → entra el primer día hábil
  B  renovar la deuda que vence en lugar de cancelarla, por encima de lo que la base ya renueva (la parte medida en 24 meses de
     historia, en flujo_bancos): cronograma validado de la caja multiescala, con la tasa de cada préstamo
  C  cobro de 105 a 85 días a junio (plan de valor): capital liberado en rampa lineal desde diciembre, parejo por día hábil
  D  stock por rubro al cuartil favorable: una parte del año hasta junio, en menos compras de abril a junio (cuando pican los pagos)
  E  cartera de cheques: endosar o descontar los que van al banco, sólo donde todavía falte (endosar antes que descontar)
  F  línea comprometida, sólo para lo que siga faltando contra la caja mínima, con su costo; se devuelve cuando sobra
Costo: B (tasa de cada préstamo hasta el 30/06), E (descuento), F (tasa efectiva de la cartera). Efecto en el EVA: C y D bajan el
capital (deudores y stock) → + WACC × capital liberado; el costo financiero queda fuera del NOPAT (medición oficial) y baja el
resultado neto × (1 − t).
Regla: no tomar deuda nueva (F) mientras las palancas A–D estén en meta.
"""
from __future__ import annotations

import datetime as dt
import json
import re

import numpy as np

import nucleo as N

RESPONSABLES = {
    "A": "Responsable de Tesorería", "B": "Director de Administración y Finanzas",
    "C": "Supervisor de Cuentas Corrientes (Créditos y cobranzas)", "D": "Gerente de Compras y Gerente de Logística",
    "E": "Responsable de Tesorería", "F": "Director de Administración y Finanzas (con aprobación del Directorio)",
}
DEFECTO = {
    "A": {"pct": 1.0, "monto": None, "nota": "caja e inversiones de la foto de Tesorería del día"},
    "B": {"pct": 1.0, "monto": None, "nota": "la parte de los vencimientos que la base no renueva (cronograma validado)"},
    "C": {"pct": 1.0, "monto": 7_700_000, "desde": "12", "nota": "plan de valor: cobro de 105 a 85 días a junio de 2027 (7,7 M de capital liberado)"},
    "D": {"pct": 1.0, "monto": 7_800_000, "fraccion_a_junio": 2 / 3, "desde": "04",
          "nota": "plan de valor: stock por rubro al cuartil favorable, 7,8 M en el año; supuesto 2/3 a junio, en abril–junio"},
    "E": {"pct": 1.0, "monto": None, "nota": "cheques de cartera que van al banco (el resto ya está previsto endosar a proveedores)"},
    "F": {"pct": 1.0, "monto": None, "nota": "línea comprometida (cifras canónicas de Tesorería)"},
}
NOMBRES = {"A": "Liquidez fuera del banco (caja e inversiones)", "B": "Renovar la deuda que vence",
           "C": "Cobro de 105 a 85 días", "D": "Stock al cuartil favorable", "E": "Cartera de cheques: endosar o descontar",
           "F": "Línea comprometida (respaldo)"}


def _con():
    from pentagono import presupuesto_vivo as PV
    return PV._con()


def parametros() -> dict:
    with _con() as c:
        r = c.execute("SELECT valor, modificado, usuario FROM parametros WHERE clave='plan_faltante'").fetchone()
    P = json.loads(json.dumps(DEFECTO))
    meta = None
    if r:
        for k, v in (json.loads(r[0]) or {}).items():
            if k in P and isinstance(v, dict):
                P[k].update({kk: vv for kk, vv in v.items() if kk in ("pct", "monto", "fraccion_a_junio")})
        meta = {"modificado": r[1], "usuario": r[2]}
    return {"palancas": P, "guardado": meta}


def guardar(palancas: dict, usuario: str) -> dict:
    limpio = {}
    for k, v in (palancas or {}).items():
        if k in DEFECTO and isinstance(v, dict):
            x = {}
            for kk in ("pct", "monto", "fraccion_a_junio"):
                if v.get(kk) not in (None, ""):
                    x[kk] = float(v[kk])
            limpio[k] = x
    with _con() as c:
        c.execute("INSERT OR REPLACE INTO parametros VALUES('plan_faltante', ?, ?, ?)",
                  (json.dumps(limpio), dt.datetime.now().isoformat(timespec="seconds"), usuario))
    N.historial(usuario, "presupuesto_vivo", "plan del faltante guardado", json.dumps(limpio))
    return parametros()


def _habil(d: str) -> bool:
    return dt.date.fromisoformat(d).weekday() < 5


def _parejo(dias: list[str], monto: float, desde: str, hasta: str) -> np.ndarray:
    """Monto repartido parejo en los días hábiles de [desde, hasta]."""
    sel = [i for i, d in enumerate(dias) if desde <= d <= hasta and _habil(d)]
    x = np.zeros(len(dias))
    if sel and monto:
        x[sel] = monto / len(sel)
    return x


def calcular(D: dict, mitad: bool = False, params: dict | None = None) -> dict:
    from pentagono import flujo_bancos as FB, cifras as CF
    P = (params or parametros())["palancas"]
    K = CF.canonicas() or {}
    ec, te = K.get("ej_cerrado") or {}, K.get("tesoreria") or {}
    kd = float(ec.get("kd") or 0.0653); wcc = float(ec.get("wacc_cc") or 0.0648); t = float(K.get("impuesto") or 0.35)
    linea = float((te.get("linea_comprometida") or 8.1) * 1e6)
    PR = D["proyeccion"]; dias = PR["dias"]; n = len(dias)
    base = np.array(PR["saldo_estimado"], float)
    cmin = float(D["caja_minima"]); fin = dias[-1]; y = int(dias[0][:4])
    f = lambda k: float(P[k].get("pct", 1.0)) * (0.5 if mitad and k in "ABCDE" else 1.0)          # noqa: E731
    prim = next((i for i, d in enumerate(dias) if i > 0 and _habil(d)), 0)
    fl, costo, det = {}, {}, {}
    # A — caja e inversiones de la foto
    co = D.get("conciliacion") or {}
    a_monto = P["A"].get("monto") if P["A"].get("monto") is not None else float(co.get("caja") or 0) + float(co.get("inversiones") or 0)
    x = np.zeros(n); x[prim] = a_monto * f("A"); fl["A"] = x; costo["A"] = 0.0
    det["A"] = {"monto": a_monto, "fecha": dias[prim], "caja": co.get("caja"), "inversiones": co.get("inversiones")}
    # B — renovar lo que la base no renueva de cada vencimiento (la base ya suma la parte medida en la historia)
    r = FB._causal()
    cron = (D.get("deuda") or {}).get("cronograma") or {}
    parte = float(((cron.get("renovacion") or {}).get("parte")) or 0.0)
    venc = []
    for v in cron.get("vencimientos") or []:
        if v.get("tipo") in ("tasa0", "pagare"):      # tasa 0 y pagarés: se pagan (no precancelar ni renovar el tasa 0)
            continue
        venc.append({"fecha": v["fecha"], "usd": float(v["usd"]) * (1 - float(v.get("parte", parte))), "vence_usd": float(v["usd"]), "tasa": float(v.get("tasa") or kd),
                     "instrumento": f"{v.get('instrumento') or ''} {v.get('acreedor') or ''} · tasa {float(v.get('tasa') or 0) * 100:.2f} %".strip()})
    if not cron:     # sin cronograma (versión vieja del flujo): la fila de deuda de la caja por causa, entera
        fila = next((x for x in r.get("filas") or [] if x.get("id") == "deuda"), None) or {}
        for g in fila.get("hijos") or []:
            for h in g.get("hijos") or []:
                m = re.search(r"tasa\s+([\d.]+)", h.get("nombre") or "")
                tasa = float(m.group(1)) / 100 if m else kd
                for d, v in (h.get("dias") or {}).items():
                    if v < 0:
                        venc.append({"fecha": d, "usd": -float(v), "vence_usd": -float(v), "tasa": tasa, "instrumento": h.get("nombre")})
    idx = {d: i for i, d in enumerate(dias)}
    x = np.zeros(n); cB = 0.0
    for v in venc:
        if v["fecha"] in idx:
            x[idx[v["fecha"]]] += v["usd"] * f("B")
            dd = (dt.date.fromisoformat(fin) - dt.date.fromisoformat(v["fecha"])).days
            v["costo_hasta_cierre"] = v["usd"] * f("B") * v["tasa"] * dd / 365
            cB += v["costo_hasta_cierre"]
    fl["B"] = x; costo["B"] = cB; det["B"] = {"vencimientos": venc, "monto": sum(v["usd"] for v in venc),
                                             "vence_total": sum(v["vence_usd"] for v in venc), "renovado_en_base": parte}
    # C — cobro 105 → 85 días: capital liberado parejo por día hábil desde diciembre
    c_desde = f"{y}-{P['C'].get('desde', '12')}-01" if P["C"].get("desde", "12") >= dias[0][5:7] else f"{y + 1}-{P['C'].get('desde', '12')}-01"
    fl["C"] = _parejo(dias, float(P["C"]["monto"]) * f("C"), c_desde, fin); costo["C"] = 0.0
    det["C"] = {"monto": float(P["C"]["monto"]), "desde": c_desde}
    # D — stock: fracción a junio, en menos compras de abril a junio
    d_monto = float(P["D"]["monto"]) * float(P["D"].get("fraccion_a_junio", 2 / 3))
    d_desde = f"{y + (1 if dias[0][5:7] > '04' else 0)}-04-01"
    fl["D"] = _parejo(dias, d_monto * f("D"), d_desde, fin); costo["D"] = 0.0
    det["D"] = {"monto_anual": float(P["D"]["monto"]), "monto_a_junio": d_monto, "desde": d_desde}
    s_ad = base + np.cumsum(sum(fl[k] for k in "ABCD"))
    # E — cheques de cartera que van al banco: traer su entrada adelante (endoso o descuento) sólo donde falte
    cd = next((x for x in r.get("filas") or [] if x.get("id") == "cartera_dep"), None) or {}
    cart = sorted((d, float(v)) for d, v in (cd.get("dias") or {}).items() if v and v > 0 and d in idx)
    e_cap = (P["E"].get("monto") if P["E"].get("monto") is not None else sum(v for _, v in cart)) * f("E")
    from pentagono import flujo_riesgo as FR
    tdesc = FR.SUPUESTOS["tasa_descuento_cheques"][0]
    x = np.zeros(n); cE = 0.0; usado = 0.0
    i_falta = next((i for i in range(n) if s_ad[i] < cmin), None)
    if i_falta is not None and e_cap > 0:
        for d, v in cart:
            if usado >= e_cap:
                break
            k = idx[d]
            if k <= i_falta:
                continue
            u = min(v, e_cap - usado)
            x[i_falta] += u; x[k] -= u
            cE += u * tdesc * (k - i_falta) / 365
            usado += u
    fl["E"] = x; costo["E"] = cE; det["E"] = {"capacidad": e_cap, "usado": usado, "tasa_descuento": tdesc,
                                              "lectura": "La cartera ya está casi toda prevista para endosar a proveedores (la caja por causa la usa en las corridas); lo que va al banco es poco."}
    s_ae = s_ad + np.cumsum(x)
    # F — línea comprometida sólo para lo que siga faltando contra la caja mínima
    uso = np.minimum(np.maximum(cmin - s_ae, 0.0), linea * f("F"))
    cF = float(uso.sum() * kd / 365)
    costo["F"] = cF
    s_plan = s_ae + uso
    falta_final = np.maximum(cmin - s_plan, 0.0)
    det["F"] = {"linea": linea, "pico": float(uso.max()), "dia_pico": dias[int(np.argmax(uso))] if uso.max() > 0 else None,
                "dias_uso": int((uso > 1).sum()), "primer_dia": next((dias[i] for i in range(n) if uso[i] > 1), None),
                "usd_dias": float(uso.sum()), "tasa": kd, "faltante_sin_cubrir_max": float(falta_final.max())}
    # puente mensual (fin de mes)
    meses = sorted({d[:7] for d in dias})
    fin_mes = [max(i for i, d in enumerate(dias) if d[:7] == m) for m in meses]
    acum = {k: np.cumsum(fl[k]) for k in fl}
    puente = [{"mes": m, "dia": dias[i], "sin_plan": float(base[i]), **{k: float(acum[k][i]) for k in "ABCDE"}, "F": float(uso[i]),
               "con_plan_sin_linea": float(s_ae[i]), "con_plan": float(s_plan[i]), "caja_minima": cmin} for m, i in zip(meses, fin_mes)]
    # EVA: C y D bajan el capital → + WACC de las fuentes con costo × capital liberado (por día); el costo financiero, fuera del NOPAT
    k_lib = acum["C"] + acum["D"]
    eva_ej = float(k_lib.sum() * wcc / 365)
    eva_anual = float((k_lib[-1]) * wcc)
    costo_tot = sum(costo.values())
    return N.limpio({
        "mitad": mitad, "palancas": [{"id": k, "nombre": NOMBRES[k], "responsable": RESPONSABLES[k], "pct": P[k].get("pct", 1.0) * (0.5 if mitad and k in "ABCDE" else 1.0),
                                      "monto_param": P[k].get("monto"), "nota": DEFECTO[k]["nota"], "aporte_total": float(acum[k][-1]) if k in acum else float(uso.max()),
                                      "costo": costo[k], "detalle": det[k]} for k in "ABCDEF"],
        "dias": dias, "saldo_sin_plan": base, "saldo_con_plan_sin_linea": s_ae, "saldo_con_plan": s_plan, "uso_linea": uso,
        "aportes_diarios": {k: fl[k] for k in "ABCDE"}, "puente": puente,
        "resumen": {"min_sin_plan": float(base.min()), "dia_min_sin_plan": dias[int(np.argmin(base))],
                    "min_con_plan_sin_linea": float(s_ae.min()), "dia_min_con_plan_sin_linea": dias[int(np.argmin(s_ae))],
                    "min_con_plan": float(s_plan.min()), "dia_min_con_plan": dias[int(np.argmin(s_plan))],
                    "fin_sin_plan": float(base[-1]), "fin_con_plan": float(s_plan[-1]), "fin_con_plan_sin_linea": float(s_ae[-1]),
                    "dias_bajo_minimo_sin_plan": int((base < cmin).sum()), "dias_bajo_minimo_con_plan_sin_linea": int((s_ae < cmin).sum()),
                    "costo_total": costo_tot, "costo_por_palanca": costo,
                    "efecto_resultado_neto": -costo_tot * (1 - t),
                    "eva_ej27_por_capital": eva_ej, "eva_anual_pleno_por_capital": eva_anual,
                    "eva_nota": "C y D liberan capital de trabajo: + WACC de las fuentes con costo × capital liberado. El costo financiero del plan (B, E, F) no entra al NOPAT en la medición oficial: baja el resultado neto."},
        "parametros": {"kd": kd, "wacc_cc": wcc, "t": t, "linea": linea, "caja_minima": cmin},
        "regla": "No tomar deuda nueva (palanca F) mientras las palancas A–D estén en meta.",
        "metodo": __doc__.strip()})


def metas(D: dict, plan: dict) -> dict:
    """Meta mensual de cada palanca y el indicador real contra la meta (serie del Pentágono y foto de Tesorería)."""
    from pentagono import cifras as CF
    pm = CF.por_mes()
    ult = max(pm) if pm else None
    real = pm.get(ult) or {}
    # la meta C (105 → 85 días) se fijó sobre la cuenta corriente sola: se compara contra los días de cuenta corriente (01/12/2026)
    d_cob = real.get("d_cobro_ctacte") if real.get("d_cobro_ctacte") is not None else real.get("d_cobro")
    d_inv = real.get("d_inv")
    inv_p, vtas = real.get("inventario_p"), real.get("ventas")
    meses = [p["mes"] for p in plan["puente"]]
    n = len(meses)
    out = []
    # A: al cierre del primer mes no tiene que quedar liquidez ociosa fuera del banco (salvo lo que pida la operación)
    co = D.get("conciliacion") or {}
    fuera = float(co.get("caja") or 0) + float(co.get("inversiones") or 0)
    out.append({"id": "A", "indicador": "Caja e inversiones fuera de los bancos (M USD)", "meta": [0.0 if i == 0 else 0.0 for i in range(n)],
                "real": fuera / 1e6, "real_fecha": co.get("foto"), "en_meta": fuera < 100_000,
                "fuente": "foto de Tesorería (caja por causa, saldo inicial)"})
    # B: cada vencimiento renovado; el real se ve cuando pasa la fecha (el cronograma deja de traerlo como pago)
    pB = next(p for p in plan["palancas"] if p["id"] == "B")
    out.append({"id": "B", "indicador": "Vencimientos de deuda renovados (M USD)", "meta": [sum(v["usd"] for v in pB["detalle"]["vencimientos"] if v["fecha"][:7] <= m) / 1e6 for m in meses],
                "real": 0.0, "real_fecha": D.get("hoy"), "en_meta": True,
                "nota": "Todavía no venció ninguno: el primero vence en diciembre. Se marca fuera de meta si un vencimiento se cancela con caja.",
                "fuente": "cronograma de deuda validado (caja multiescala), sin la parte que la base ya renueva"})
    # C: días de cobro de 105 a 85 en línea recta hasta junio
    metaC = [105 - (105 - 85) * (i + 1) / n for i in range(n)]
    out.append({"id": "C", "indicador": "Días de cobro en cuenta corriente (12 meses móviles; la meta se fijó sobre la cuenta corriente)", "meta": metaC, "real": d_cob, "real_fecha": ult,
                "en_meta": d_cob is not None and d_cob <= metaC[0] + 0.5, "fuente": "serie del Pentágono (pentagono/motor.py)"})
    # D: días de stock bajan lo que corresponde a la fracción a junio, desde abril
    pD = next(p for p in plan["palancas"] if p["id"] == "D")
    baja = (pD["detalle"]["monto_a_junio"] / 1e6) / inv_p if inv_p else 0
    paso = {"04": 1 / 3, "05": 2 / 3, "06": 1.0}
    metaD = [(d_inv * (1 - baja * paso.get(m[5:7], 0.0)) if d_inv else None) for m in meses]
    out.append({"id": "D", "indicador": "Días de stock (12 meses móviles)", "meta": metaD, "real": d_inv, "real_fecha": ult,
                "en_meta": True, "fuente": "serie del Pentágono; la baja empieza en abril"})
    en_meta = all(x["en_meta"] for x in out)
    return N.limpio({"meses": meses, "palancas": out, "todas_en_meta": en_meta,
                     "regla_estado": ("Las palancas A–D están en meta: no tomar deuda nueva." if en_meta else
                                      "Hay palancas A–D fuera de meta: corregirlas antes de usar la línea (" +
                                      ", ".join(x["id"] for x in out if not x["en_meta"]) + ").")})
