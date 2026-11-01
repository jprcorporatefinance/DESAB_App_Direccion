"""Análisis interactivo del presupuesto y de lo real, para el consolidado o cualquier entidad (plaza, negocio o área).

GET /api/analisis/{vid}?entidad=Consolidado|<entidad>&escenario=central
Devuelve todo lo que necesitan los gráficos: presupuesto y real mes a mes, historia de tres ejercicios, mezcla de rubros,
composición del gasto por cuenta, cascada con sus partes, flujo (sankey) del dólar vendido, cintas (ranking mensual) y
dispersión entre entidades. Los textos de los tooltips se arman en la pantalla con estos datos.
"""
from __future__ import annotations

import copy

import numpy as np
import pandas as pd
from starlette.concurrency import run_in_threadpool
from starlette.routing import Route

import config as C
import control
import motor
import nucleo as N
import ppto_servicio as PS

TITULO = "Análisis"
GRUPOS = ["Ventas", "Costo de ventas", "Bonificaciones de proveedores", "Recuperos y servicios", "Otros ingresos operativos",
          "Sueldos y cargas", "Gastos fijos", "Gastos semifijos y no recurrentes", "Gastos variables", "Amortizaciones"]
GASTO = ["Sueldos y cargas", "Gastos fijos", "Gastos semifijos y no recurrentes", "Gastos variables"]
_cache: dict = {}


def _norm(df: pd.DataFrame) -> pd.DataFrame:
    d = df[~df.linea.isin(["Resultados financieros", "Impuesto a las ganancias"])].copy()
    d["grupo"] = control._grupo(d)
    return d


def _filtro(d: pd.DataFrame, ent: str) -> pd.DataFrame:
    if ent == "Consolidado":
        return d
    return d[d.entidad == ent]


def _mensual(d: pd.DataFrame, meses: list[str]) -> dict:
    p = d.groupby(["grupo", "ym"]).usd.sum().unstack().reindex(columns=meses).fillna(0.0)
    out = {g: N.num(p.loc[g].values) if g in p.index else [0.0] * len(meses) for g in GRUPOS}
    tot = p.sum().reindex(meses).fillna(0.0)
    out["Resultado"] = N.num(tot.values)                      # contribución de la entidad (o EBIT consolidado)
    out["Margen bruto"] = [a + b for a, b in zip(out["Ventas"], out["Costo de ventas"])]
    return out


def _partes(d: pd.DataFrame, grupo: str, n: int = 8) -> list[dict]:
    x = d[d.grupo == grupo].groupby("detalle").usd.sum()
    x = x[x.abs() > 1].sort_values(key=lambda s: -s.abs())
    return [{"n": k, "v": float(v)} for k, v in x.head(n).items()]


def calcular(vid: int, ent: str, escenario: str | None) -> dict:
    v = PS._version(vid)
    if not v:
        raise ValueError("No existe esa versión.")
    k = (vid, v["modificado"], ent, escenario)
    if k in _cache:
        return _cache[k]
    sup = copy.deepcopy(v["supuestos"])
    if escenario:
        sup["escenario"] = escenario
    o = motor.calcular(sup)
    X = PS.real()
    ej = sup["ej"]; M = o["meses"]
    P = _norm(o["resultados"]); R = _norm(X["resultados"])
    cerr = [m for m in M if m <= X["cerrado"]]
    Pe, Re = _filtro(P, ent), _filtro(R[R.ym.isin(M)], ent)
    tipo = "consolidado" if ent == "Consolidado" else C.TIPO.get(ent, "otro")
    out = {"entidad": ent, "tipo": tipo, "meses": M, "cerrados": cerr, "ej": ej,
           "ppto": _mensual(Pe, M), "real": _mensual(Re[Re.ym.isin(cerr)], cerr) if cerr else None}
    # ---- historia: los tres ejercicios anteriores (real), mismo orden de meses
    hist = {}
    for e in (ej - 3, ej - 2, ej - 1):
        mm = C.meses_ej(e)
        h = _filtro(R, ent)
        hm = h[h.ym.isin(mm)].groupby(["grupo", "ym"]).usd.sum().unstack().reindex(columns=mm).fillna(0.0)
        if len(hm):
            hist[f"EJ{e % 100}"] = {"Ventas": N.num(hm.loc["Ventas"].values) if "Ventas" in hm.index else None,
                                    "Resultado": N.num(hm.sum().values)}
    out["historia"] = hist
    # ---- mezcla de rubros: venta y margen por rubro, presupuesto del año y real acumulado
    def rubros(d):
        v = d[d.grupo == "Ventas"].groupby("detalle").usd.sum()
        c = d[d.grupo == "Costo de ventas"].groupby("detalle").usd.sum()
        return {r: {"venta": float(v.get(r, 0)), "margen": float(v.get(r, 0) + c.get(r, 0))} for r in sorted(set(v.index) | set(c.index))}
    out["rubros"] = {"ppto": rubros(Pe), "ppto_cerrado": rubros(Pe[Pe.ym.isin(cerr)]), "real": rubros(Re[Re.ym.isin(cerr)])}
    vr = Pe[Pe.grupo == "Ventas"].groupby(["detalle", "ym"]).usd.sum().unstack().reindex(columns=M).fillna(0.0)
    out["rubros_mes"] = {r: N.num(vr.loc[r].values) for r in vr.index}
    # ---- composición del gasto (presupuesto del año y real acumulado) por grupo y cuenta
    def arbol(d):
        a = []
        for g in GASTO:
            x = d[d.grupo == g].groupby("detalle").usd.sum()
            x = -x[x < 0].sort_values()
            if len(x):
                a.append({"n": g, "v": float(x.sum()), "hijos": [{"n": k2, "v": float(v2)} for k2, v2 in x.head(25).items()]})
        return a
    out["gasto"] = {"ppto": arbol(Pe), "real": arbol(Re[Re.ym.isin(cerr)]), "ppto_cerrado": arbol(Pe[Pe.ym.isin(cerr)])}
    # ---- cascada del año con partes
    g = lambda grp: float(Pe[Pe.grupo == grp].usd.sum())
    out["cascada"] = [
        {"n": "Venta", "v": g("Ventas"), "total": True, "partes": _partes(Pe, "Ventas")},
        {"n": "Costo", "v": g("Costo de ventas"), "partes": _partes(Pe, "Costo de ventas")},
        {"n": "Margen bruto", "v": g("Ventas") + g("Costo de ventas"), "total": True},
        {"n": "Bonificaciones", "v": g("Bonificaciones de proveedores")},
        {"n": "Recuperos y otros", "v": g("Recuperos y servicios") + g("Otros ingresos operativos"),
         "partes": _partes(Pe, "Recuperos y servicios") + _partes(Pe, "Otros ingresos operativos")},
        {"n": "Sueldos y cargas", "v": g("Sueldos y cargas"), "partes": _partes(Pe, "Sueldos y cargas")},
        {"n": "Gasto fijo", "v": g("Gastos fijos") + g("Gastos semifijos y no recurrentes"),
         "partes": _partes(Pe, "Gastos fijos") + _partes(Pe, "Gastos semifijos y no recurrentes")},
        {"n": "Gasto variable", "v": g("Gastos variables"), "partes": _partes(Pe, "Gastos variables")},
        {"n": "Amortizaciones", "v": g("Amortizaciones")},
    ]
    out["cascada"].append({"n": "Resultado propio" if ent != "Consolidado" else "EBIT", "v": float(Pe.usd.sum()), "total": True})
    ent_tab = o["entidades"].set_index("entidad")
    if ent in ent_tab.index and C.TIPO.get(ent) != "area":
        r = ent_tab.loc[ent]
        out["cascada"] += [{"n": "Estructura central", "v": float(r.estructura_central), "nota": "Parte de las áreas centrales que le toca a la entidad"},
                           {"n": "EBIT", "v": float(r.ebit), "total": True},
                           {"n": "Intereses de clientes", "v": float(r.intereses_clientes)},
                           {"n": "Impuesto", "v": -float(r.ebit + r.intereses_clientes) * sup["finanzas"]["tasa_impuesto"]},
                           {"n": "Interés implícito de proveedores", "v": float(r.get("interes_proveedores", 0) or 0), "nota": "Sale del costo de la mercadería: el crédito de proveedores con costo es financiación (medición oficial)"},
                           {"n": "Costo del capital", "v": -float(r.get("cargo", sup["finanzas"]["wacc"] * float(r.capital))), "nota": f"WACC × capital de {r.capital / 1e6:,.2f} M menos el subsidio de proveedores"},
                           {"n": "EVA", "v": float(r.eva), "total": True}]
        out["entidad_fila"] = N.limpio(r.to_dict())
    elif ent == "Consolidado":
        out["cascada"] += [{"n": "Intereses y financieros", "v": float(o["er"]["Resultados financieros"].sum())},
                           {"n": "Impuesto", "v": float(o["er"]["Impuesto a las ganancias"].sum())},
                           {"n": "Resultado neto", "v": float(o["er"]["Resultado neto"].sum()), "total": True}]
        out["eva"] = {"nopat": float(np.sum(o["nopat"])), "cargo": float(np.sum(o["cargo"])), "eva": o["eva_anual"]}
    # ---- flujo del dólar vendido (sankey): rubros → costo / margen → gastos / resultado
    nodos, enl = [], []
    def nodo(n, slot):
        if n not in [x["n"] for x in nodos]:
            nodos.append({"n": n, "slot": slot})
    rub = out["rubros"]["ppto"]
    for i, (r, x) in enumerate(sorted(rub.items(), key=lambda kv: -kv[1]["venta"])):
        if x["venta"] <= 0:
            continue
        nodo(r, i); nodo("Costo de lo vendido", 7); nodo("Margen bruto", 2)
        enl.append({"de": r, "a": "Costo de lo vendido", "v": x["venta"] - x["margen"]})
        enl.append({"de": r, "a": "Margen bruto", "v": max(x["margen"], 0), "txt": f"margen {x['margen'] / x['venta']:.1%}".replace(".", ",")})
    ingresos = g("Bonificaciones de proveedores") + g("Recuperos y servicios") + g("Otros ingresos operativos")
    if ingresos > 0:
        nodo("Bonificaciones y recuperos", 4); nodo("Fondos para cubrir la estructura", 0)
        enl.append({"de": "Bonificaciones y recuperos", "a": "Fondos para cubrir la estructura", "v": ingresos})
    mb = sum(max(x["margen"], 0) for x in rub.values())
    nodo("Fondos para cubrir la estructura", 0)
    if mb > 0:
        enl.append({"de": "Margen bruto", "a": "Fondos para cubrir la estructura", "v": mb})
    tot_fondos = mb + max(ingresos, 0)
    usos = [(gr, -g(gr)) for gr in GASTO + ["Amortizaciones"] if -g(gr) > 0]
    for j, (gr, vv) in enumerate(usos):
        nodo(gr, 5 + (j % 3)); enl.append({"de": "Fondos para cubrir la estructura", "a": gr, "v": vv})
    res = tot_fondos - sum(vv for _, vv in usos)
    if res > 0:
        nodo("Resultado", 2); enl.append({"de": "Fondos para cubrir la estructura", "a": "Resultado", "v": res})
    out["flujo"] = {"nodos": nodos, "enlaces": enl, "faltante": -res if res < 0 else 0.0}
    # ---- cintas: consolidado → venta mensual por plaza; entidad → venta mensual por rubro
    if ent == "Consolidado":
        vp = P[(P.grupo == "Ventas") & P.entidad.isin(list(C.PLAZAS))].groupby(["entidad", "ym"]).usd.sum().unstack().reindex(columns=M).fillna(0)
        out["cintas"] = {"titulo": "Venta de cada plaza por mes", "series": [{"n": e, "d": N.num(vp.loc[e].values)} for e in vp.index if vp.loc[e].sum() > 0]}
    else:
        out["cintas"] = {"titulo": "Venta de cada rubro por mes", "series": [{"n": r, "d": d} for r, d in out["rubros_mes"].items()]}
    # ---- dispersión entre entidades (presupuesto del año + real acumulado)
    pts = []
    ent_df = o["entidades"]
    rv = R[R.ym.isin(cerr)]
    for r in ent_df[ent_df.tipo != "area"].itertuples():
        e = r.entidad
        vpp = float(P[(P.entidad == e) & (P.grupo == "Ventas") & P.ym.isin(cerr)].usd.sum())
        vre = float(rv[(rv.entidad == e) & (rv.grupo == "Ventas")].usd.sum())
        mre = vre + float(rv[(rv.entidad == e) & (rv.grupo == "Costo de ventas")].usd.sum())
        mpp = vpp + float(P[(P.entidad == e) & (P.grupo == "Costo de ventas") & P.ym.isin(cerr)].usd.sum())
        dc = float(np.mean(sup["negocios"][e]["dias_cobro"])) if e in sup["negocios"] else None
        pts.append({"n": e, "tipo": r.tipo, "ventas": r.ventas, "eva": r.eva, "capital": r.capital, "roic": r.roic, "ebit": r.ebit,
                    "margen_pct": (r.margen_bruto / r.ventas) if r.ventas else None, "dias_cobro": dc,
                    "cumplimiento": (vre / vpp - 1) if vpp > 0 else None,
                    "desvio_margen": ((mre / vre if vre else 0) - (mpp / vpp if vpp else 0)) if vpp > 0 and vre > 0 else None,
                    "venta_real": vre})
    out["dispersion"] = pts
    # ---- deudores de la entidad (presupuesto y real)
    if ent in o["deudores_ent"]:
        out["deudores"] = {"ppto": N.num(o["deudores_ent"][ent]),
                           "real": N.num(X["deudores"][ent].reindex(cerr).values) if ent in X["deudores"].columns and cerr else None}
    elif ent == "Consolidado":
        out["deudores"] = {"ppto": N.num(o["balance"]["Créditos por ventas"].values),
                           "real": N.num(X["balance"]["Créditos por ventas"].reindex(cerr).values) if cerr else None}
    out = N.limpio(out)
    _cache[k] = out
    return out


async def api_analisis(request):
    try:
        vid = int(request.path_params["vid"])
        ent = request.query_params.get("entidad") or "Consolidado"
        esc = request.query_params.get("escenario")
        return N.ok(await run_in_threadpool(calcular, vid, ent, esc))
    except Exception as e:
        return N.err(e)


def rutas():
    return [Route("/api/analisis/{vid:int}", api_analisis)]
