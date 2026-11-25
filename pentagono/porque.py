"""Por qué cambia el ROIC repetible de un ejercicio a otro, y qué de la macro explica lo no repetible.

    python -m pentagono.porque          -> pentagono/datos/porque.json

1) Cada ejercicio (julio a junio, cierre de junio; y los 12 meses del último mes) con:
   venta, causas (las nueve de la plataforma, antes de impuesto), venta de insumos y de granos, bonificaciones, capital promedio
   y sus partes (deudores, inventario, bienes de uso, un mes de estructura).
2) El árbol del ROIC repetible:  ROIC rep = (1 − t) × margen repetible (Σ causas repetibles ÷ venta) × rotación (venta ÷ capital).
   La variación entre dos ejercicios se reparte EXACTA (punto medio: Δ(a·b) = Δa·b̄ + ā·Δb):
     efecto margen de la causa i   = (1 − t) · Δ(c_i/V) · promedio(V/K)
     efecto capital de la parte j  = (1 − t) · promedio(M) · (−Δ(K_j/V)) ÷ ((K/V)₀ (K/V)₁)
   y Σ efectos = ΔROIC repetible al centavo (control).
   El margen de insumos se abre además en tasa (margen ÷ venta de insumos) × mezcla (venta de insumos ÷ venta).
3) Por negocio (desde EJ23): Insumos, Combustibles, Granos y Servicios (pentagono/negocios.py).
4) La macro de cada ejercicio (promedios o variaciones de julio a junio): devaluación oficial, inflación local, tipo de cambio
   real, brecha, tasa BADLAR nominal y real, riesgo país, tasa de la Fed, inflación de EE. UU., precios de soja/maíz/trigo,
   actividad agrícola (EMAE agro), empleo asalariado agrícola (SIPA) y cosecha de la campaña (soja + maíz + trigo).
   Correlación de cada causa no repetible (en % de la venta) con cada variable: con 13 ejercicios es una pista, no una ley.
5) La provisión de rebates al cierre (devengamientos de la cuenta 4.1.06.01 sin proveedor: se registran el último día del mes
   y se revierten el primero del siguiente) se saca de «Servicios y bonificaciones» y se trata como NO repetible: su saldo en
   12 meses es la provisión de hoy menos la de hace un año, un efecto de calendario (EJ23 +2,05 M; EJ26 −1,09 M).
   Desde jun-2018 (primera provisión con reversión); antes, esos renglones son ajustes de cierre y quedan en la causa.
   La serie mensual sale de la base (estados.erp) con caché en datos/manual/provision_rebates.json.
Fuentes externas con caché local (si no responden, se usa lo último bajado): FRED, datos.gob.ar (INDEC, SIPA, Agricultura).
"""
from __future__ import annotations

import io
import json
import math
import pathlib
import sys

import numpy as np
import pandas as pd

AQUI = pathlib.Path(__file__).parent
RAIZ = AQUI.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from pentagono import motor as PM  # noqa: E402

SALIDA = AQUI / "datos" / "porque.json"
CACHE = AQUI / "datos" / "manual"
T = PM.T
REP, NOREP = PM.REP, PM.NOREP
K_MG, K_GR, K_SB, K_EST, K_FIN = REP
K_TEN, K_REM, K_INT, K_LIC = NOREP
K_PROV = "Provisión de rebates al cierre"
PROV_DESDE = "2018-06"   # primera provisión con su reversión (PREV BONIF DOW); antes los renglones sin proveedor son ajustes de cierre que no se revierten
REP_P, NOREP_P = list(REP), list(NOREP) + [K_PROV]
EXPLICA_PROV = ("Provisión de rebates de proveedores al cierre de cada mes, que se revierte al mes siguiente. En 12 meses suma la "
                "provisión de hoy menos la de hace un año: es calendario, no un rebate ganado de nuevo. Por eso va como no repetible.")
SQL_PROV = ("SELECT DATE_FORMAT(a.Fecha,'%Y-%m') m, ROUND(SUM(i.ImporteM2CR-i.ImporteM2DB),2) usd FROM asientos a "
            "JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta "
            "WHERE a.IdStatus IN (2,4) AND a.Tipo<>'0' AND p.CodCuenta LIKE '4.1.06.01%' AND IFNULL(i.IdProveedor,0)=0 GROUP BY 1")
PARTES = [("deudores", "Crédito a clientes"), ("inventario", "Stock"), ("bienes_uso", "Bienes de uso"), ("estructura_mes", "Un mes de estructura")]

# series de datos.gob.ar (API de series de tiempo)
GOB = {"emae_agro": "11.3_ISOM_2004_M_39", "empleo_agro": "152.1_ACULTUREST_2009_M_47",
       "soja_t": "AGRO_A_Soja_0003", "maiz_t": "AGRO_A_Maiz_0003", "trigo_t": "AGRO_A_Trigo_0003"}
FRED = {"fed": "FEDFUNDS", "cpi_us": "CPIAUCSL", "soja_usd": "PSOYBUSDM", "maiz_usd": "PMAIZMTUSDM", "trigo_usd": "PWHEAMTUSDM"}


def _f(x):
    try:
        x = float(x)
        return None if math.isnan(x) or math.isinf(x) else x
    except Exception:
        return None


def _ej(ym: str) -> int:
    return int(ym[:4]) + (int(ym[5:7]) >= 7)


# ------------------------------------------------------------------ fuentes externas
def _gob(sid: str) -> pd.Series:
    cache = CACHE / f"gob_{sid}.csv"
    try:
        from pentagono import manual as MA
        txt = MA._http(f"https://apis.datos.gob.ar/series/api/series/?ids={sid}&format=csv&limit=5000", timeout=60)
        if "indice_tiempo" not in txt[:200]:
            raise ValueError("respuesta inesperada")
        CACHE.mkdir(parents=True, exist_ok=True)
        cache.write_text(txt, encoding="utf-8")
    except Exception:
        if not cache.exists():
            return pd.Series(dtype=float)
        txt = cache.read_text(encoding="utf-8")
    d = pd.read_csv(io.StringIO(txt))
    d.columns = ["fecha", "v"]
    d["v"] = pd.to_numeric(d["v"], errors="coerce")
    d = d.dropna()
    return d.set_index(d.fecha.astype(str).str[:7]).v


def _fred(sid: str) -> pd.Series:
    from pentagono import manual as MA
    return MA._fred(sid)


def _local(nombre: str) -> pd.Series:
    p = PM.BI / "macro" / f"{nombre}.csv"
    d = pd.read_csv(p)
    d.columns = ["mes", "v"]
    return d.set_index(d.mes.astype(str).str[:7]).v.astype(float)


def macro_por_ejercicio(ejs: list[int]) -> dict:
    """Variables macro de cada ejercicio (julio a junio)."""
    tc, blue, inf = _local("bna_largo"), _local("blue_largo"), _local("inflacion_largo") / 100
    embi, bad = _local("riesgo_pais_largo"), _local("badlar_largo") / 100
    try:
        itcrm = pd.read_csv(CACHE / "itcrm.csv")
        itcrm = itcrm.set_index(itcrm.columns[0])[itcrm.columns[1]].astype(float)
        itcrm.index = itcrm.index.astype(str).str[:7]
    except Exception:
        itcrm = pd.Series(dtype=float)
    S = {k: _fred(v) for k, v in FRED.items()}
    G = {k: _gob(v) for k, v in GOB.items()}

    def meses(e):
        return [f"{e - 1}-{m:02d}" for m in range(7, 13)] + [f"{e}-{m:02d}" for m in range(1, 7)]

    def prom(s, e):
        v = s.reindex(meses(e)).dropna()
        return float(v.mean()) if len(v) >= 6 else None

    def fin(s, e):
        v = s.reindex(meses(e)).dropna()
        return float(v.iloc[-1]) if len(v) else None

    def var(s, e, f=fin):
        a, b = f(s, e), f(s, e - 1)
        return a / b - 1 if a and b else None

    out = {}
    for e in ejs:
        ms = meses(e)
        i12 = inf.reindex(ms)
        inf_loc = float(np.prod(1 + i12.values) - 1) if i12.notna().all() else None
        cpi = S["cpi_us"]
        inf_us = var(cpi, e)
        dev = var(tc, e)
        tcr = (1 + dev) * (1 + inf_us) / (1 + inf_loc) - 1 if None not in (dev, inf_us, inf_loc) else None
        b = prom(bad, e)
        cos = None
        try:   # campaña que se cosecha en el ejercicio: la serie rotula la campaña 2022/23 como 2022 (EJ23 = sequía, 2022/23)
            y = f"{e - 1}-01"
            cos = sum(float(G[k].get(y)) / 1e6 for k in ("soja_t", "maiz_t", "trigo_t") if y in G[k].index)
            if not all(y in G[k].index for k in ("soja_t", "maiz_t", "trigo_t")):
                cos = None
        except Exception:
            cos = None
        out[e] = {
            "devaluacion": dev, "inflacion": inf_loc, "tcr": tcr,
            "itcrm": var(itcrm, e, prom) if len(itcrm) else None,
            "brecha": (prom(blue, e) / prom(tc, e) - 1) if prom(blue, e) and prom(tc, e) else None,
            "badlar": b, "tasa_real": ((1 + b / 12) ** 12 / (1 + inf_loc) - 1) if b is not None and inf_loc is not None else None,
            "embi": prom(embi, e), "fed": (prom(S["fed"], e) or 0) / 100 if prom(S["fed"], e) is not None else None,
            "inflacion_us": inf_us,
            "soja": prom(S["soja_usd"], e), "soja_var": var(S["soja_usd"], e, prom),
            "maiz": prom(S["maiz_usd"], e), "maiz_var": var(S["maiz_usd"], e, prom),
            "trigo": prom(S["trigo_usd"], e),
            "emae_agro": var(G["emae_agro"], e, prom), "empleo_agro": var(G["empleo_agro"], e, prom),
            "cosecha": cos,
        }
        if out[e]["cosecha"] is not None and (e - 1) in out and out[e - 1].get("cosecha"):
            out[e]["cosecha_var"] = out[e]["cosecha"] / out[e - 1]["cosecha"] - 1
    return out


VARIABLES = [  # id, nombre, unidad, qué mide
    ("devaluacion", "Devaluación oficial", "p", "Variación del dólar oficial (BNA) de junio a junio"),
    ("inflacion", "Inflación local", "p", "IPC de julio a junio"),
    ("tcr", "Tipo de cambio real", "p", "Devaluación corregida por inflación local y de EE. UU.: positivo = el peso se abarató"),
    ("brecha", "Brecha cambiaria", "p", "Dólar libre sobre oficial, promedio del ejercicio"),
    ("badlar", "Tasa local (BADLAR)", "p", "Tasa nominal anual promedio de plazos fijos mayoristas"),
    ("tasa_real", "Tasa local real", "p", "BADLAR capitalizada menos la inflación del ejercicio"),
    ("embi", "Riesgo país", "pb", "EMBI de Argentina, puntos básicos promedio"),
    ("fed", "Tasa de EE. UU. (Fed)", "p", "Fed funds promedio"),
    ("inflacion_us", "Inflación de EE. UU.", "p", "CPI de junio a junio"),
    ("soja_var", "Precio de la soja", "p", "Variación del precio internacional promedio (FMI vía FRED)"),
    ("maiz_var", "Precio del maíz", "p", "Variación del precio internacional promedio"),
    ("emae_agro", "Actividad agrícola", "p", "EMAE Agricultura, ganadería, caza y silvicultura (INDEC), variación del promedio"),
    ("empleo_agro", "Empleo agrícola", "p", "Asalariados registrados privados del agro (SIPA), variación del promedio"),
    ("cosecha_var", "Cosecha (soja + maíz + trigo)", "p", "Variación de la producción de la campaña que se cosecha en el ejercicio"),
]


def _provision_mensual() -> dict:
    """Devengamientos de rebates por mes (USD, + = provisión neta del mes). Base si responde; si no, la caché."""
    cache = CACHE / "provision_rebates.json"
    try:
        from estados import erp
        r = erp.consultar(SQL_PROV)
        d = {str(m): float(u or 0) for m, u in r["filas"]}
        if not d:
            raise ValueError("sin filas")
        CACHE.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"medido": pd.Timestamp.now().isoformat(timespec="seconds"), "meses": d}, ensure_ascii=False), encoding="utf-8")
        return d
    except Exception:
        if cache.exists():
            return json.loads(cache.read_text(encoding="utf-8"))["meses"]
        return {}


# ------------------------------------------------------------------ cálculo
def calcular() -> dict:
    S = json.loads((AQUI / "datos" / "serie.json").read_text(encoding="utf-8"))
    MM = {x["ym"]: x for x in S["meses"]}
    M = pd.read_csv(PM.BI / "metricas" / "metricas_mensuales.csv", sep=";").set_index("mes").sort_index()
    ultimo = max(k for k, v in MM.items() if v.get("causas12") and v.get("K_p"))
    ejs = sorted({_ej(k) for k in MM if k.endswith("-06") and MM[k].get("causas12") and MM[k].get("K_p") and _ej(k) >= 2013})
    puntos = [(f"EJ{e % 100:02d}", f"{e}-06", e) for e in ejs]
    if not ultimo.endswith("-06"):
        puntos.append(("12m", ultimo, _ej(ultimo)))
    try:
        from pentagono import negocios as NG
        NEG = NG.leer()
        NV = {v["ym"]: v for v in NEG["ventanas"]}
    except Exception:
        NV = {}

    PROV = _provision_mensual()
    filas = []
    for clave, ym, e in puntos:
        x = MM[ym]
        ms = list(M.loc[:ym].index[-12:])
        sm = lambda c: float(M.loc[ms, c].fillna(0).sum()) if c in M.columns else None
        V, K = x["ventas"], x["K_p"]
        partes = {"deudores": x["deudores_p"], "inventario": x["inventario_p"], "bienes_uso": x["bienes_uso_p"]}
        partes["estructura_mes"] = K - sum(partes.values())
        c = {k: (x["causas12"].get(k) or 0.0) for k in REP + NOREP}
        prov = sum(PROV.get(m, 0.0) for m in ms if m >= PROV_DESDE) / 1e6
        c[K_SB] -= prov
        c[K_PROV] = prov
        vi, vg, bon = sm("res_ventas_insumos"), sm("res_ventas_granos"), sm("res_bonificaciones")
        f = {"clave": clave, "ym": ym, "ej": e, "lbl": (f"EJ{e % 100:02d}" if clave != "12m" else f"12 meses a {ym}"),
             "ventas": V, "ventas_insumos": vi, "ventas_granos": vg, "bonificaciones": bon, "provision": prov,
             "bonificaciones_sin_prov": (bon - prov) if bon is not None else None, "K": K, "partes": partes, "causas": c,
             "dias": {k: v / V * 365 for k, v in partes.items()}, "dias_total": K / V * 365,
             "margen_rep": sum(c[k] for k in REP_P) / V, "margen_norep": sum(c[k] for k in NOREP_P) / V,
             "rotacion": V / K, "roic_rep": (1 - T) * sum(c[k] for k in REP_P) / K, "roic_rep_serie": x["roic_rep"],
             "roic_norep": x["roic_norep"] + (1 - T) * prov / K, "roic_norep_serie": x["roic_norep"], "roic": x["roic"], "wacc": x["wacc"],
             "eva": x["eva"], "eva_rep": x["eva_rep"] - (1 - T) * prov, "eva_rep_serie": x["eva_rep"], "d_prov": x.get("d_prov")}
        f["tasa_margen_insumos"] = c[K_MG] / vi if vi else None
        f["mezcla_insumos"] = vi / V if V else None
        f["tasa_margen_granos"] = c[K_GR] / vg if vg else None
        w = NV.get(ym)
        if w:
            f["unidades"] = {u: {"ventas": z["ventas"], "K": z["K"], "causas": z["causas"], "roic_rep": z["roic_rep"], "roic_norep": z["roic_norep"],
                                 "margen_rep": z["margen_rep"], "rotacion": z["rotacion"], "eva_rep": z["eva_rep"], "dias": z["dias"],
                                 "bonificaciones": z["raiz"]["bonificaciones"], "servicios_cobrados": z["raiz"]["servicios_cobrados"],
                                 "otros_recuperos": z["raiz"]["otros_recuperos"]} for u, z in w["m12"]["unidades"].items()}
        filas.append(f)

    # ---- variación exacta del ROIC repetible entre ejercicios consecutivos
    def puente(a, b):
        V0, V1, K0, K1 = a["ventas"], b["ventas"], a["K"], b["K"]
        k0, k1 = K0 / V0, K1 / V1
        M0, M1 = a["margen_rep"], b["margen_rep"]
        r0, r1 = (1 - T) * M0 / k0, (1 - T) * M1 / k1
        inv = (1 / k0 + 1 / k1) / 2
        ef = {}
        for k in REP_P:
            ef[k] = (1 - T) * (b["causas"][k] / V1 - a["causas"][k] / V0) * inv
        Mm = (M0 + M1) / 2
        for p, _ in PARTES:
            ef["K:" + p] = (1 - T) * Mm * (-(b["partes"][p] / V1 - a["partes"][p] / V0)) / (k0 * k1)
        # margen de insumos: tasa × mezcla (punto medio)
        sub = None
        if a.get("tasa_margen_insumos") is not None and b.get("tasa_margen_insumos") is not None:
            ta, tb, xa, xb = a["tasa_margen_insumos"], b["tasa_margen_insumos"], a["mezcla_insumos"], b["mezcla_insumos"]
            sub = {"tasa": (1 - T) * (tb - ta) * (xa + xb) / 2 * inv, "mezcla": (1 - T) * (xb - xa) * (ta + tb) / 2 * inv}
        tot = sum(ef.values())
        assert abs(tot - (r1 - r0)) < 1e-9, ("puente", a["clave"], b["clave"], tot, r1 - r0)
        return {"desde": a["clave"], "hasta": b["clave"], "roic0": r0, "roic1": r1, "efectos": ef, "insumos": sub,
                "margen": sum(v for k, v in ef.items() if not k.startswith("K:")), "capital": sum(v for k, v in ef.items() if k.startswith("K:"))}

    for i, fl in enumerate(filas):
        fl["roic_rep_arbol"] = (1 - T) * fl["margen_rep"] * fl["rotacion"]
        if i:
            prev = filas[i - 1] if fl["clave"] != "12m" else next((z for z in filas if z["ym"] == f"{int(fl['ym'][:4]) - 1}{fl['ym'][4:]}"), None) or filas[i - 1]
            fl["vs"] = puente(prev, fl)
    # contra el mejor ejercicio de la serie (para leer «qué hicimos distinto»)
    cerr = [z for z in filas if z["clave"] != "12m"]
    mejor = max(cerr, key=lambda z: z["roic_rep_arbol"])
    for fl in filas:
        if fl is not mejor:
            fl["vs_mejor"] = puente(fl, mejor)

    # ---- macro y correlaciones con lo no repetible
    MAC = macro_por_ejercicio(sorted({f["ej"] for f in filas}))
    for fl in filas:
        fl["macro"] = MAC.get(fl["ej"]) if fl["clave"] != "12m" else None
    corr = {}
    base = [f for f in filas if f["clave"] != "12m" and f["macro"]]
    for k in NOREP_P + ["norep_total", "rep_total"]:
        ys = [(f["causas"][k] / f["ventas"]) if k in NOREP_P else (f["margen_norep"] if k == "norep_total" else f["margen_rep"]) for f in base]
        corr[k] = {}
        for vid, *_ in VARIABLES:
            par = [(y, f["macro"].get(vid)) for y, f in zip(ys, base) if f["macro"].get(vid) is not None]
            if len(par) >= 6:
                a, b = np.array(par).T
                r = float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else None
                corr[k][vid] = {"r": r, "n": len(par)}
    # exposición de hoy (para dimensionar la cobertura): stock, estructura y venta de los 12 meses
    u = M.loc[ultimo]
    expo = {"inventario": _f(u.get("inventario")), "deudores": _f(u.get("deudores")), "proveedores": _f(u.get("proveedores")),
            "estructura_12m": -filas[-1]["causas"][K_EST], "ventas_12m": filas[-1]["ventas"], "mes": ultimo}
    # remedición en pesos por pieza (capítulo 3 del manual) y cobertura de hoy (capítulo 4)
    rem, cob = {}, None
    try:
        R = json.loads((CACHE / "remedicion.json").read_text(encoding="utf-8"))
        rem = {str(z["ej"]): z.get("piezas", {}) for z in R.get("ejercicios", [])}
    except Exception:
        pass
    try:
        cob = json.loads((CACHE / "cobertura.json").read_text(encoding="utf-8")).get("hoy")
    except Exception:
        pass
    return {"generado": pd.Timestamp.now().isoformat(timespec="seconds"), "t": T, "remedicion_piezas": rem, "cobertura_hoy": cob, "rep": REP_P, "norep": NOREP_P, "partes": PARTES,
            "explica": {**PM.EXPLICA, K_PROV: EXPLICA_PROV}, "provision_mensual": PROV, "filas": filas, "mejor": mejor["clave"], "variables": VARIABLES, "correlaciones": corr, "exposicion": expo,
            "metodo": __doc__}


def _limpio(o):
    if isinstance(o, dict):
        return {k: _limpio(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_limpio(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return _f(o)
    if isinstance(o, np.integer):
        return int(o)
    return o


def generar() -> dict:
    d = _limpio(calcular())
    SALIDA.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return d


def leer() -> dict:
    fuentes = [AQUI / "datos" / "serie.json", AQUI / "datos" / "negocios.json", pathlib.Path(__file__)]
    if not SALIDA.exists() or any(p.exists() and p.stat().st_mtime > SALIDA.stat().st_mtime for p in fuentes):
        return generar()
    return json.loads(SALIDA.read_text(encoding="utf-8"))


if __name__ == "__main__":
    d = generar()
    for f in d["filas"]:
        print(f"{f['lbl']:22} V {f['ventas']:6.1f} K {f['K']:5.1f} margen {100 * f['margen_rep']:5.2f}% rot {f['rotacion']:4.2f} ROIC rep {100 * f['roic_rep_arbol']:5.1f}% (serie {100 * f['roic_rep']:5.1f})")
