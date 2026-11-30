"""Tipo de cambio real bilateral con EE. UU. y proyección del dólar a 3–5 años.

DEFINICIÓN
  TCR = E × P* / P   (E: pesos por dólar · P*: precios de EE. UU. · P: precios de la Argentina)
  Más alto = peso más barato (depreciación real). Se usa el ITCRB Estados Unidos que publica el BCRA en el Excel del ITCRM
  (base 17-12-15 = 100), que ya trae empalmados los índices de precios de 2007–2015. Se usan niveles de índices (no tasas)
  y promedios mensuales del dato diario. Nota: el «TCR» de presupuesto_org/estimacion.py es otra medida a propósito
  (IPC ÷ dólar, sin P*): mide cuánto valen en dólares los gastos en pesos de DESAB, que no dependen de la inflación de EE. UU.

ANCLA
  Promedio de 20 años del ITCRB (o de 10 años, o el nivel actual, o un valor cargado). Que el TCR vuelva al promedio es un
  supuesto, no una ley: un cambio estructural (energía, agro, apertura) puede haber movido el nivel de equilibrio.

PROYECCIÓN (mensual)
  log TCR_t = log TCR_0 + f × min(t / (12 × años), 1) × (log ancla − log TCR_0)     f: fracción de la brecha que se cierra
  E_t = E_{t−1} × (TCR_t / TCR_{t−1}) × (1 + π_t) / (1 + π*_t)                       π, π*: inflación del MISMO mes
  π (Argentina): los meses del escenario macro del presupuesto (REM del BCRA); después, la inflación anual por año calendario
  de los supuestos (editable), pasada a mensual como (1 + π)^(1/12) − 1.
  π* (EE. UU.): el primer año, el CPI-U medido en los últimos 12 meses (BLS); el segundo, el promedio entre ese dato y la meta;
  desde el tercero, la meta de la Fed (2 %).
  Punto de partida: el nivel de hoy, estimado llevando el último dato del ITCRB (el BCRA lo publica con atraso) con el dólar
  mayorista de hoy contra el de ese día y la inflación esperada de los días transcurridos; E_0 = dólar mayorista de hoy.

CONTRASTE CON EL MERCADO
  El dólar esperado a 12 meses del REM, pasado a TCR con las mismas inflaciones, dice cuánto se espera que se mueva el peso en
  términos reales. Si la proyección queda muy por encima del REM, el ancla supone más depreciación real que el mercado.

PRIMA DE PARIDAD (costo en dólares de endeudarse en pesos)
  prima = (1 + tasa efectiva anual en pesos) / (1 + devaluación esperada a 12 meses) − 1
  La tasa en pesos es la de PRÉSTAMO (descuento de documentos del BCRA, TNA → TEA con capitalización mensual), no la de un
  plazo fijo: un plazo fijo es lo que se gana, no lo que cuesta financiarse. Si la prima supera la tasa en dólares, conviene
  endeudarse en dólares, siempre que los flujos estén en dólares. Es una comparación ex ante: si la devaluación efectiva
  difiere de la esperada, el costo efectivo cambia.
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from . import fuentes as F

SUP_DEFECTO = {
    "ancla": "prom_20a",            # prom_20a | prom_10a | actual | valor
    "ancla_valor": None,
    "anios_convergencia": 5,
    "fraccion_convergencia": 1.0,   # 1 = cierra toda la brecha con el ancla; 0 = TCR constante en el nivel de hoy
    "horizonte_anios": 5,
    "inflacion_ar": {"2027": 0.205, "2028": 0.14, "2029": 0.10, "2030": 0.08, "2031": 0.06},
    "inflacion_ar_fuente": "2027: REM del BCRA (dic-27 20,5 % i.a.). 2028 en adelante: supuesto de convergencia editable, "
                           "no es una fuente; reemplazar por el FMI (WEO) cuando se cargue.",
    "meta_fed": 0.02,
    "tasa_pesos_tna": None,         # None = la de descuento de documentos del BCRA (último dato)
    "tasa_usd": 0.095,
    "tasa_usd_fuente": "Ejemplo del texto 1.5.1 (préstamo bancario en dólares al 9,5 %): cargar la tasa que ofrece el banco.",
}


def _s(sid: str) -> pd.Series:
    pts = F.serie(sid)
    if not pts:
        return pd.Series(dtype=float)
    s = pd.Series([v for _, v in pts], index=pd.to_datetime([f for f, _ in pts]), dtype=float)
    return s[~s.index.duplicated()].sort_index().dropna()


def supuestos() -> dict:
    g = F.parametro("tcr_supuestos") or {}
    s = {**SUP_DEFECTO, **{k: v for k, v in g.items() if k in SUP_DEFECTO}}
    s["inflacion_ar"] = {**SUP_DEFECTO["inflacion_ar"], **(g.get("inflacion_ar") or {})}
    return s


def validar(b: dict) -> dict:
    s = {}
    if "ancla" in b:
        if b["ancla"] not in ("prom_20a", "prom_10a", "actual", "valor"):
            raise ValueError("ancla: prom_20a, prom_10a, actual o valor")
        s["ancla"] = b["ancla"]
    if b.get("ancla_valor") is not None:
        v = float(b["ancla_valor"])
        if not 30 <= v <= 300:
            raise ValueError("El valor del ancla tiene que estar entre 30 y 300 (base 17-12-15 = 100)")
        s["ancla_valor"] = v
    for k, lo, hi in (("anios_convergencia", 1, 10), ("fraccion_convergencia", 0, 1), ("horizonte_anios", 1, 10),
                      ("meta_fed", 0, 0.1), ("tasa_usd", 0, 0.5)):
        if b.get(k) is not None:
            v = float(b[k])
            if not lo <= v <= hi:
                raise ValueError(f"{k} tiene que estar entre {lo} y {hi}")
            s[k] = int(v) if k.endswith("anios") else v
    if "tasa_pesos_tna" in b:
        s["tasa_pesos_tna"] = None if b["tasa_pesos_tna"] in (None, "") else float(b["tasa_pesos_tna"])
    if b.get("inflacion_ar"):
        s["inflacion_ar"] = {str(int(a)): float(v) for a, v in b["inflacion_ar"].items() if v is not None}
        if any(not -0.05 <= v <= 3 for v in s["inflacion_ar"].values()):
            raise ValueError("Inflación anual fuera de rango (−5 % a 300 %)")
    return s


def _macro_meses() -> dict:
    """Inflación mensual del escenario macro del presupuesto (REM), con lo que haya editado la Dirección."""
    try:
        from presupuesto_org import _macro
        return {m: v["inflacion"] for m, v in (_macro().get("meses") or {}).items() if v.get("inflacion") is not None}
    except Exception:
        try:
            from presupuesto_org.estimacion import MACRO_DEFECTO
            return {m: v["inflacion"] for m, v in MACRO_DEFECTO["meses"].items()}
        except Exception:
            return {}


def _mensual(x: float) -> float:
    return (1 + x) ** (1 / 12) - 1


def calcular() -> dict:
    S = supuestos()
    d = _s("bcra_itcrb_eeuu")
    if d.empty:
        raise RuntimeError("No hay ITCRB Estados Unidos: bajá la fuente «itcrm» en Fuentes y actualización.")
    tc = _s("bcra_tc_mayorista")
    m = d.resample("MS").mean().dropna()
    d0, tcr0 = d.index[-1], float(d.iloc[-1])
    hist = {"desde": m.index[0].strftime("%Y-%m"), "hasta": d0.strftime("%Y-%m-%d"), "actual": tcr0}
    for k, a in (("prom_20a", 20), ("prom_10a", 10)):
        sub = m[m.index > d0 - pd.DateOffset(years=a)]
        hist[k] = float(sub.mean())
        hist[k + "_completo"] = bool(m.index[0] <= d0 - pd.DateOffset(years=a) + pd.DateOffset(months=1))
    hist["prom_total"] = float(m.mean())
    hist["percentil"] = float((m < tcr0).mean())
    hist["min"] = {"mes": m.idxmin().strftime("%Y-%m"), "v": float(m.min())}
    hist["max"] = {"mes": m.idxmax().strftime("%Y-%m"), "v": float(m.max())}
    ancla = {"prom_20a": hist["prom_20a"], "prom_10a": hist["prom_10a"], "actual": tcr0}.get(S["ancla"]) \
        if S["ancla"] != "valor" else float(S["ancla_valor"] or hist["prom_20a"])

    # inflación de EE. UU. medida (CPI-U, 12 meses; si falta el mes de hace un año se toma el más cercano anterior)
    cpi = _s("cpi_usa")
    pi_usa_12 = None
    if len(cpi) > 12:
        u = cpi.index[-1]
        prev = cpi[cpi.index <= u - pd.DateOffset(months=12)]
        if not prev.empty:
            meses = (u.year - prev.index[-1].year) * 12 + u.month - prev.index[-1].month
            pi_usa_12 = float((cpi.iloc[-1] / prev.iloc[-1]) ** (12 / meses) - 1)
    meta = float(S["meta_fed"])
    p1 = pi_usa_12 if pi_usa_12 is not None else meta
    pi_usa = [p1, (p1 + meta) / 2] + [meta] * 20

    mm = _macro_meses()
    inf_ar = S["inflacion_ar"]
    ult_anio = max(int(a) for a in inf_ar) if inf_ar else None

    def pi_ar(ym: str) -> tuple[float, str]:
        if ym in mm:
            return float(mm[ym]), "REM (escenario del presupuesto)"
        a = ym[:4]
        if a in inf_ar:
            return _mensual(float(inf_ar[a])), "supuesto anual"
        if ult_anio and int(a) > ult_anio:
            return _mensual(float(inf_ar[str(ult_anio)])), "supuesto anual (último año cargado)"
        # año en curso sin dato mensual: inflación esperada a 12 meses del REM
        r = _s("bcra_rem_inflacion_12m")
        return _mensual(float(r.iloc[-1]) / 100 if not r.empty else 0.25), "REM 12 meses"

    e0s = tc[tc.index <= d0]
    if e0s.empty:
        raise RuntimeError("No hay dólar mayorista para la fecha del último ITCRB.")
    e0 = float(e0s.iloc[-1])

    # nivel estimado hoy: el último TCR llevado con el dólar de hoy y la inflación esperada de los días transcurridos
    hoy_f, e_hoy = tc.index[-1], float(tc.iloc[-1])
    dias = (hoy_f - d0).days
    pim, _ = pi_ar(d0.strftime("%Y-%m"))
    tcr_hoy = tcr0 * (e_hoy / e0) * ((1 + _mensual(p1)) / (1 + pim)) ** (dias / 30.4)
    hist["hoy_estimado"] = {"fecha": hoy_f.strftime("%Y-%m-%d"), "tcr": tcr_hoy, "tc": e_hoy, "dias": dias}

    hist["brecha_ancla"] = ancla / tcr_hoy - 1

    # camino mensual: arranca en el nivel estimado de hoy (dólar de hoy), no en el último dato del BCRA
    n = int(S["horizonte_anios"]) * 12
    nconv = int(S["anios_convergencia"]) * 12
    f = float(S["fraccion_convergencia"])
    filas, E, T = [], e_hoy, tcr_hoy
    mes = pd.Timestamp(hoy_f.year, hoy_f.month, 1)
    for t in range(1, n + 1):
        mes = mes + pd.DateOffset(months=1)
        ym = mes.strftime("%Y-%m")
        Tn = tcr_hoy * np.exp(f * min(t / nconv, 1) * np.log(ancla / tcr_hoy))
        pa, fuente_pi = pi_ar(ym)
        pu = _mensual(pi_usa[(t - 1) // 12])
        E = E * (Tn / T) * (1 + pa) / (1 + pu)
        T = Tn
        filas.append({"ym": ym, "tcr": float(T), "tc": float(E), "pi": pa, "pi_usa": pu, "fuente_pi": fuente_pi})
    P = pd.DataFrame(filas).set_index("ym")

    # resumen anual (diciembre de cada año) y variaciones dic contra dic
    anual = []
    for a in sorted({ym[:4] for ym in P.index}):
        dic = f"{a}-12"
        if dic not in P.index:
            continue
        ant = f"{int(a) - 1}-12"
        fila = {"anio": int(a), "tc_dic": float(P.tc[dic]), "tcr_dic": float(P.tcr[dic]),
                "inflacion": float(np.prod(1 + P.pi[P.index.str[:4] == a]) - 1),
                "inflacion_usa": float(np.prod(1 + P.pi_usa[P.index.str[:4] == a]) - 1),
                "meses_proyectados": int((P.index.str[:4] == a).sum())}
        if ant in P.index:
            fila["devaluacion"] = float(P.tc[dic] / P.tc[ant] - 1)
            fila["var_tcr"] = float(P.tcr[dic] / P.tcr[ant] - 1)
        anual.append(fila)

    # contraste con el REM (dólar esperado a 12 meses) y con el escenario del presupuesto
    rem = {}
    r12 = _s("rem_tc_12m")
    if not r12.empty:
        fr = r12.index[-1]
        ym_obj = (pd.Timestamp(fr.year, fr.month, 1) + pd.DateOffset(months=12)).strftime("%Y-%m")
        rem = {"fecha": fr.strftime("%Y-%m-%d"), "mes": ym_obj, "tc_rem": float(r12.iloc[-1]),
               "tc_p10": float(_s("rem_tc_12m_p10").iloc[-1]) if not _s("rem_tc_12m_p10").empty else None,
               "tc_p90": float(_s("rem_tc_12m_p90").iloc[-1]) if not _s("rem_tc_12m_p90").empty else None}
        if ym_obj in P.index:
            rem["tc_modelo"] = float(P.tc[ym_obj])
            sub = P.loc[:ym_obj]
            rem["tcr_rem"] = float(tcr_hoy * (rem["tc_rem"] / e_hoy) * np.prod((1 + sub.pi_usa) / (1 + sub.pi)))
            rem["tcr_modelo"] = float(P.tcr[ym_obj])
            rem["dif_modelo_rem"] = rem["tc_modelo"] / rem["tc_rem"] - 1
            # devaluación que espera el REM desde el dólar de hoy, llevada a 12 meses
            rem["meses_desde_hoy"] = len(sub)
            rem["devaluacion_rem"] = (rem["tc_rem"] / e_hoy) ** (12 / len(sub)) - 1

    # prima de paridad: costo en dólares de una deuda en pesos a 12 meses
    doc = _s("bcra_tasa_documentos")
    tna = S["tasa_pesos_tna"] if S["tasa_pesos_tna"] is not None else (float(doc.iloc[-1]) / 100 if not doc.empty else None)
    paridad = {"tasa_usd": float(S["tasa_usd"]), "tasa_usd_fuente": S["tasa_usd_fuente"]}
    if tna is not None:
        tea = (1 + tna / 12) ** 12 - 1
        paridad.update({"tna": tna, "tea": tea, "fuente_tasa": "cargada a mano" if S["tasa_pesos_tna"] is not None else
                        f"BCRA · descuento de documentos (TNA, {doc.index[-1].strftime('%d/%m/%Y')})"})
        hoy_ym = pd.Timestamp(hoy_f.year, hoy_f.month, 1)
        ym12 = (hoy_ym + pd.DateOffset(months=12)).strftime("%Y-%m")
        esc = []
        if ym12 in P.index:
            esc.append(("Proyección por tipo de cambio real", float(P.tc[ym12]) / e_hoy - 1))
        if rem.get("devaluacion_rem") is not None:
            esc.append(("REM del BCRA (dólar esperado a 12 meses)", rem["devaluacion_rem"]))
        paridad["escenarios"] = [{"n": nm, "devaluacion": dv, "prima": (1 + tea) / (1 + dv) - 1,
                                  "conviene": "dólares" if (1 + tea) / (1 + dv) - 1 > S["tasa_usd"] else "pesos"} for nm, dv in esc]
        # devaluación de equilibrio: la que iguala el costo de las dos deudas
        paridad["devaluacion_equilibrio"] = (1 + tea) / (1 + S["tasa_usd"]) - 1

    hs = m[m.index >= "1997-01-01"]
    return {"supuestos": S, "defecto": SUP_DEFECTO, "ancla": ancla, "historia": hist,
            "serie": [[k.strftime("%Y-%m"), float(v)] for k, v in hs.items()],
            "inicio": {"fecha": d0.strftime("%Y-%m-%d"), "tcr": tcr0, "tc": e0},
            "pi_usa": {"medida_12m": pi_usa_12, "fecha": cpi.index[-1].strftime("%Y-%m") if not cpi.empty else None,
                       "camino": pi_usa[:int(S["horizonte_anios"])]},
            "proyeccion": [{"ym": k, **v} for k, v in P.to_dict("index").items()], "anual": anual,
            "rem": rem, "paridad": paridad, "metodo": __doc__,
            "calculado": dt.datetime.now().isoformat(timespec="seconds")}
