"""Planeamiento de cantidades del plan de equilibrio: cada dólar del presupuesto llevado a unidades físicas y a personas.

    unitarios()                -> precio y costo por unidad, y mezcla de medidas de cada rubro y plaza (kardex, últimos 12 meses cerrados)
    plan_unidades(o, sup, U)   -> unidades a vender por mes, plaza, rubro y medida; stock y compras en unidades por rubro y medida
    plan_dotacion(o, sup)      -> personas por entidad y mes, costo por persona y productividad (venta por persona)

Método. Venta del plan (USD, entidad × rubro × mes, del motor) × participación de la medida en la venta del rubro en esa plaza ÷ precio
por unidad de esa medida en esa plaza. Si la plaza vendió menos de 50.000 USD del rubro en los 12 meses, se usan la mezcla y el precio
de toda la empresa. Stock: bienes de cambio del plan repartidos con la mezcla del stock real al último cierre (valor por rubro y medida)
÷ costo por unidad del stock. Compras = unidades vendidas + variación del stock. Los precios quedan constantes en dólares (el presupuesto
está en USD): si cambian, cambian las unidades, no los dólares. Granos se planea en dólares (el kardex no tiene sus toneladas).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import config as C

MIN_PLAZA = 50_000.0


def unitarios(hasta: str) -> dict:
    """Precio, costo unitario y mezcla de medidas por rubro (empresa y plaza) en los 12 meses que terminan en `hasta`."""
    from . import real as RR
    L = RR._libro()
    V = RR._ventas_eco(L)
    fin = pd.Timestamp(hasta + "-01") + pd.offsets.MonthEnd(0)
    V = V[(V.fecha > fin - pd.DateOffset(months=12)) & (V.fecha <= fin) & (V.cant > 0)]
    V["ent"] = np.where(V.suc == C.SUC_COMBUSTIBLES, "Combustibles", V.suc.map(C.S2P))
    g = V.groupby(["rub", "medida"]).agg(cant=("cant", "sum"), venta=("valor_eco", "sum"), costo=("costo_total", "sum"))
    g = g[g.venta > 0]
    g["part"] = g.venta / g.groupby(level=0).venta.transform("sum")
    g = g[g.part >= 0.005]
    g["part"] = g.venta / g.groupby(level=0).venta.transform("sum")
    g["precio"] = g.venta / g.cant; g["costo_u"] = g.costo / g.cant
    p = V.groupby(["ent", "rub", "medida"]).agg(cant=("cant", "sum"), venta=("valor_eco", "sum"), costo=("costo_total", "sum"))
    p = p[p.venta > 0]
    tot = p.groupby(level=[0, 1]).venta.transform("sum")
    p = p[(tot >= MIN_PLAZA) & (p.venta / tot >= 0.005)]
    p["part"] = p.venta / p.groupby(level=[0, 1]).venta.transform("sum")
    p["precio"] = p.venta / p.cant; p["costo_u"] = p.costo / p.cant
    # stock: mezcla por rubro y medida al cierre, costo por unidad en stock
    st = L[L.fecha <= fin].groupby("clave").tail(1)
    st = st[st.stock > 0].groupby(["rub", "medida"]).agg(stock=("stock", "sum"), valor=("valor_stock", "sum"))
    st = st[st.valor > 0]
    st["part"] = st.valor / st.valor.sum()
    st = st[st.part >= 0.005]                     # medidas marginales (< 0,5 % del valor del stock) fuera: no se planean
    st["part"] = st.valor / st.valor.sum(); st["costo_u"] = st.valor / st.stock
    return {"hasta": hasta, "empresa": g.reset_index(), "plaza": p.reset_index(), "stock": st.reset_index()}


def _ventas_plan(o: dict) -> pd.DataFrame:
    df = o["resultados"]
    v = df[(df.linea == "Ventas") & (df.entidad.isin(C.NEGOCIOS))].groupby(["ym", "entidad", "detalle"]).usd.sum().reset_index()
    return v.rename(columns={"entidad": "ent", "detalle": "rub", "usd": "venta"})


def plan_unidades(o: dict, U: dict) -> dict:
    v = _ventas_plan(o)
    v = v[v.rub != "Granos"]
    G, P = U["empresa"], U["plaza"]
    filas = []
    for r in v.itertuples(index=False):
        mix = P[(P.ent == r.ent) & (P.rub == r.rub)]
        if mix.empty:
            mix = G[G.rub == r.rub]
        for m in mix.itertuples(index=False):
            filas.append({"ym": r.ym, "ent": r.ent, "rub": r.rub, "medida": m.medida, "venta": r.venta * m.part,
                          "unidades": r.venta * m.part / m.precio, "costo": r.venta * m.part / m.precio * m.costo_u,
                          "precio": m.precio})
    VU = pd.DataFrame(filas)
    S = U["stock"]
    B = o["balance"]["Bienes de cambio"]
    st = pd.DataFrame([{"ym": ym, "rub": s.rub, "medida": s.medida, "stock_usd": float(b) * s.part, "stock_u": float(b) * s.part / s.costo_u}
                       for ym, b in B.items() for s in S.itertuples(index=False)])
    vu = VU.groupby(["rub", "medida", "ym"]).unidades.sum()
    su = st.groupby(["rub", "medida", "ym"]).stock_u.sum()
    meses = list(B.index)
    comp = []
    claves = sorted(set(vu.index.droplevel(2)) | set(su.index.droplevel(2)))     # lo que se vende y lo que se tiene en stock
    for rub, med in claves:
        s_ = su.loc[(rub, med)].reindex(meses).fillna(0.0) if (rub, med) in su.index.droplevel(2) else pd.Series(0.0, index=meses)
        v_ = vu.loc[(rub, med)].reindex(meses).fillna(0.0) if (rub, med) in vu.index.droplevel(2) else pd.Series(0.0, index=meses)
        prev = np.r_[s_.iloc[0], s_.values[:-1]]
        for i, m in enumerate(meses):
            comp.append({"ym": m, "rub": rub, "medida": med, "vendidas": float(v_.iloc[i]), "stock_u": float(s_.iloc[i]),
                         "compras_u": max(float(v_.iloc[i] + s_.iloc[i] - prev[i]), 0.0)})
    CU = pd.DataFrame(comp)
    return {"ventas": VU, "stock": st, "rubro": CU}


def plan_dotacion(sup: dict, o: dict) -> pd.DataFrame:
    """Personas por entidad y mes: dotación del presupuesto (con sus cambios mes a mes) menos las bajas de los ajustes de estructura."""
    M = o["meses"]
    filas = []
    import motor
    for e, es in (sup.get("estructura") or {}).items():
        pers = np.zeros(12); costo = np.zeros(12)
        for d in es.get("dotacion", []):
            pm = motor._mes(np.full(12, float(d["personas"])), d.get("personas_mensual"))
            pers += pm; costo += pm * d["costo_mes"]
        aj = (sup.get("ajustes_estructura") or {}).get(e) or {}
        if aj.get("personas"):
            i0 = motor._idx(aj["desde"], M) + max(1, int(aj.get("plazo", 3))) - 1 if aj.get("desde") else 0
            baja = np.where(np.arange(12) >= i0, float(aj["personas"]), 0.0)
            cpp = costo / np.where(pers > 0, pers, 1)
            pers = np.maximum(pers - baja, 0); costo = pers * cpp
        ven = o["ventas_ent"].get(e)
        for i, m in enumerate(M):
            filas.append({"ym": m, "ent": e, "tipo": C.TIPO.get(e, "area"), "personas": float(pers[i]),
                          "costo_mes": float(costo[i] * 13 / 12), "venta": float(ven[i]) if ven is not None else None,
                          "vendedores_erp": es.get("vendedores_erp", 0)})
    return pd.DataFrame(filas)
