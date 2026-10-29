"""Estado de resultados por partida: de la venta al EBIT, del bloque a la partida, con presupuesto, real y objetivos.

GET  /api/pyg/arbol/{vid}?desde&hasta      árbol bloque › rubro › entidad › partida del período (presupuesto, real comparable)
POST /api/pyg/arbol/{vid}                  lo mismo con supuestos editados (vista previa, no guarda)
GET  /api/pyg/partida/{vid}?entidad&grupo&sub&cuenta   la partida mes a mes: presupuesto, real, real del año anterior, cómo se edita
GET  /api/pyg/objetivos/{vid}              objetivos y topes (objetivos.py); POST con supuestos = vista previa
Los montos van en signo de resultado (los gastos restan). La comparación con lo real usa sólo los meses cerrados del período.
"""
from __future__ import annotations

import copy

import numpy as np
import pandas as pd
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse
from starlette.routing import Route

import config as C
import control
import motor
import nucleo as N
import objetivos
import ppto_servicio as PS

BLOQUES = [
    ("Venta", ["Ventas"]),
    ("Costo de ventas", ["Costo de ventas"]),
    ("=Margen bruto", None),
    ("Bonificaciones y recuperos", ["Bonificaciones de proveedores", "Recuperos y servicios", "Otros ingresos operativos"]),
    ("Estructura", ["Sueldos y cargas", "Gastos fijos", "Gastos semifijos y no recurrentes", "Gastos variables"]),
    ("Amortizaciones", ["Amortizaciones"]),
    ("=EBIT", None),
]
EXPLICA = {
    "Venta": "Venta base del último ejercicio × (1 + crecimiento) × estacionalidad de cada negocio y rubro.",
    "Costo de ventas": "Venta × (1 − margen bruto del rubro). El margen sale del costo real del kardex del ejercicio base.",
    "Bonificaciones y recuperos": "Bonificaciones de proveedores (% de la venta de fitosanitarios y semillas, en los meses en que el "
                                  "proveedor las liquida: julio revierte) más recuperos y servicios cobrados.",
    "Estructura": "Sueldos por dotación × costo por persona × 13 sueldos; fijos y semifijos en USD por año; variables en % de la venta.",
    "Amortizaciones": "Amortización de los bienes de uso.",
}
_cache: dict = {}


def _norm(df: pd.DataFrame, M: list[str]) -> pd.DataFrame:
    d = df[~df.linea.isin(["Resultados financieros", "Impuesto a las ganancias"]) & df.ym.isin(M)]
    d = control._normalizar(d)
    return d[["ym", "entidad", "grupo", "sub", "cuenta", "usd"]]


def _edit(sup: dict, grupo: str, e: str, sub: str, cuenta: str) -> dict | None:
    """Cómo se edita una partida del presupuesto (qué supuesto la genera)."""
    if str(sub).startswith(("Palanca:", "Ajuste al tope", "Indemnizaciones", "Amortización de bienes")):
        return {"tipo": "calculado", "nota": "Sale de una palanca, de un ajuste al tope o de los bienes de uso: se cambia en Supuestos."}
    if grupo in ("Ventas", "Costo de ventas"):
        n = sup["negocios"].get(e)
        if n and sub in n["rubros"]:
            return {"tipo": "rubro", "entidad": e, "rubro": sub}
        return None
    if grupo == "Sueldos y cargas":
        return {"tipo": "dotacion", "entidad": e} if e in sup.get("estructura", {}) else None
    if grupo == "Bonificaciones de proveedores":
        return {"tipo": "bonif"}
    if grupo == "Recuperos y servicios" and e in sup.get("otros_ingresos", {}):
        return {"tipo": "otros_ingresos", "entidad": e}
    es = sup.get("estructura", {}).get(e)
    if es:
        for i, l in enumerate(es.get("lineas", [])):
            if l["detalle"] == sub and (l.get("cuenta") or "") == (cuenta or ""):
                return {"tipo": "linea", "entidad": e, "i": i, "clase": "variable" if l["tipo"] == "variable" else "fijo"}
    return None


def _calc(sup: dict, vid=None, modificado=None):
    if vid is not None:
        k = ("o", vid, modificado)
        if k not in _cache:
            _cache.clear()
            _cache[k] = motor.calcular(copy.deepcopy(sup))
        return _cache[k]
    return motor.calcular(copy.deepcopy(sup))


def arbol(sup: dict, desde: str | None, hasta: str | None, vid=None, modificado=None) -> dict:
    o = _calc(sup, vid, modificado)
    MA = o["meses"]
    desde = desde or MA[0]; hasta = hasta or MA[-1]
    M = [m for m in MA if desde <= m <= hasta]
    X = PS.real(); cer = X["cerrado"]
    Mc = [m for m in M if m <= cer]
    P = _norm(o["resultados"], M); R = _norm(X["resultados"], Mc)
    key = ["grupo", "entidad", "sub", "cuenta"]
    T = pd.concat([P.groupby(key).usd.sum().rename("ppto"), P[P.ym.isin(Mc)].groupby(key).usd.sum().rename("ppto_cmp"),
                   R.groupby(key).usd.sum().rename("real")], axis=1).fillna(0.0).reset_index()
    T = T[T[["ppto", "ppto_cmp", "real"]].abs().max(axis=1) >= 1]
    venta = {k: float(T[T.grupo == "Ventas"][k].sum()) for k in ("ppto", "ppto_cmp", "real")}
    nodos = []
    V = ["ppto", "ppto_cmp", "real"]

    def nodo(nid, padre, nivel, n, tipo, df, **kw):
        x = {"id": nid, "padre": padre, "nivel": nivel, "n": n, "tipo": tipo, **{k: float(df[k].sum()) for k in V}, **kw}
        nodos.append(x)
        return x

    acum = {k: 0.0 for k in V}
    for b, gs in BLOQUES:
        if gs is None:
            nm = b[1:]
            nodos.append({"id": nm, "padre": None, "nivel": 0, "n": nm, "tipo": "subtotal", **acum})
            continue
        dB = T[T.grupo.isin(gs)]
        nodo(b, None, 0, b, "bloque", dB, explica=EXPLICA.get(b))
        for k in V:
            acum[k] += float(dB[k].sum())
        varias = len(gs) > 1
        for g in gs:
            dG = dB[dB.grupo == g]
            if not len(dG):
                continue
            pg = b
            if varias:
                pg = f"{b}|{g}"
                nodo(pg, b, 1, g, "rubro", dG, grupo=g)
            for e, dE in sorted(dG.groupby("entidad"), key=lambda t: -abs(t[1].ppto.sum() or t[1].real.sum())):
                ie = f"{pg}|{e}"
                ne = nodo(ie, pg, 2 if varias else 1, e, "entidad", dE, grupo=g, entidad=e, tipo_ent=C.TIPO.get(e))
                hojas = dE.sort_values("ppto", key=lambda s: -s.abs())
                if g == "Sueldos y cargas" or len(hojas) == 1 and hojas.iloc[0]["sub"] in ("Sueldos y cargas",):
                    ne["edit"] = _edit(sup, g, e, "Sueldos y cargas", "")
                    ne["hoja"] = True
                    continue
                for r in hojas.itertuples():
                    nodo(f"{ie}|{r.sub}|{r.cuenta}", ie, ne["nivel"] + 1, r.sub, "partida", hojas[(hojas["sub"] == r.sub) & (hojas.cuenta == r.cuenta)],
                         grupo=g, entidad=e, sub=r.sub, cuenta=r.cuenta, hoja=True, edit=_edit(sup, g, e, r.sub, r.cuenta))
    # serie mensual de cada bloque (presupuesto del año y real cerrado) para el gráfico mes a mes
    PA = _norm(o["resultados"], MA); RA = _norm(X["resultados"], [m for m in MA if m <= cer])
    serie = {}
    for b, gs in BLOQUES:
        if gs:
            serie[b] = {"ppto": PA[PA.grupo.isin(gs)].groupby("ym").usd.sum().reindex(MA).fillna(0).tolist(),
                        "real": RA[RA.grupo.isin(gs)].groupby("ym").usd.sum().reindex(MA).tolist()}
    return N.limpio({"meses_ej": MA, "meses": M, "comparables": Mc, "cerrado": cer, "desde": desde, "hasta": hasta,
                     "venta": venta, "nodos": nodos, "serie": serie, "ej": sup.get("ej"),
                     "margen": objetivos.margen_necesario(o, sup)})


def partida(sup: dict, entidad: str, grupo: str, sub: str, cuenta: str, vid=None, modificado=None) -> dict:
    o = _calc(sup, vid, modificado)
    M = o["meses"]
    X = PS.real(); cer = X["cerrado"]
    Mprev = [f"{int(m[:4]) - 1}{m[4:]}" for m in M]
    sel = lambda d: d[(d.entidad == entidad) & (d.grupo == grupo) & ((d["sub"] == sub) & (d.cuenta == (cuenta or "")) if sub else True)]
    P = sel(_norm(o["resultados"], M)); R = sel(_norm(X["resultados"], [m for m in M if m <= cer]))
    Rp = sel(_norm(X["resultados"], Mprev))
    serie = lambda d, ms: d.groupby("ym").usd.sum().reindex(ms).fillna(0.0).tolist()
    Pall = _norm(o["resultados"], M)
    vent_e = Pall[(Pall.grupo == "Ventas") & (Pall.entidad == entidad)].groupby("ym").usd.sum().reindex(M).fillna(0).tolist()
    vent_t = Pall[Pall.grupo == "Ventas"].groupby("ym").usd.sum().reindex(M).fillna(0).tolist()
    ed = _edit(sup, grupo, entidad, sub, cuenta)
    item = None
    if ed:
        t = ed["tipo"]
        if t == "rubro":
            item = sup["negocios"][entidad]["rubros"][sub]
            costo = sel_c = _norm(o["resultados"], M)
            cc = costo[(costo.entidad == entidad) & (costo.grupo == "Costo de ventas") & (costo["sub"] == sub)]
            ed["costo"] = serie(cc, M)
            vv = costo[(costo.entidad == entidad) & (costo.grupo == "Ventas") & (costo["sub"] == sub)]
            ed["venta"] = serie(vv, M)
        elif t == "dotacion":
            item = sup["estructura"][entidad]["dotacion"]
        elif t == "linea":
            item = sup["estructura"][entidad]["lineas"][ed["i"]]
        elif t == "bonif":
            item = {"pct": sup.get("bonif_pct_fs", 0.0)}
        elif t == "otros_ingresos":
            item = {"pct": sup["otros_ingresos"].get(entidad, 0.0)}
    bloqueado = [m <= cer for m in M] if C.ejercicio(cer) == sup.get("ej") else [False] * len(M)
    return N.limpio({"entidad": entidad, "grupo": grupo, "sub": sub, "cuenta": cuenta, "meses": M, "cerrado": cer,
                     "ppto": serie(P, M), "real": [None if m > cer else v for m, v in zip(M, serie(R, M))],
                     "real_anterior": serie(Rp, Mprev), "venta_entidad": vent_e, "venta_total": vent_t,
                     "edit": ed, "item": item, "bloqueado": bloqueado})


# ---------------------------------------------------------------- rutas
def _q(r, k, d=None):
    v = r.query_params.get(k)
    return v if v not in (None, "", "null", "undefined") else d


async def _sup(r, vid):
    v = PS._version(vid)
    if not v:
        raise ValueError("No existe esa versión.")
    if r.method == "POST":
        b = await r.json()
        return b["supuestos"], None, None
    return v["supuestos"], vid, v["modificado"]


async def api_arbol(r):
    try:
        sup, vid, mod = await _sup(r, int(r.path_params["vid"]))
        return JSONResponse(await run_in_threadpool(arbol, sup, _q(r, "desde"), _q(r, "hasta"), vid, mod))
    except Exception as e:
        return N.err(e)


async def api_partida(r):
    try:
        sup, vid, mod = await _sup(r, int(r.path_params["vid"]))
        return JSONResponse(await run_in_threadpool(partida, sup, _q(r, "entidad"), _q(r, "grupo"), _q(r, "sub", ""), _q(r, "cuenta", ""), vid, mod))
    except Exception as e:
        return N.err(e)


_obj: dict = {}


def objetivos_version(vid: int) -> dict:
    v = PS._version(vid)
    k = (vid, v["modificado"])
    if k not in _obj:
        _obj.clear()
        _obj[k] = N.limpio(objetivos.evaluar(copy.deepcopy(v["supuestos"])))
    return _obj[k]


async def api_objetivos(r):
    try:
        vid = int(r.path_params["vid"])
        if r.method == "POST":
            b = await r.json()
            return JSONResponse(N.limpio(await run_in_threadpool(objetivos.evaluar, b["supuestos"])))
        return JSONResponse(await run_in_threadpool(objetivos_version, vid))
    except Exception as e:
        return N.err(e)


def rutas():
    return [Route("/api/pyg/arbol/{vid:int}", api_arbol, methods=["GET", "POST"]),
            Route("/api/pyg/partida/{vid:int}", api_partida, methods=["GET", "POST"]),
            Route("/api/pyg/objetivos/{vid:int}", api_objetivos, methods=["GET", "POST"])]
