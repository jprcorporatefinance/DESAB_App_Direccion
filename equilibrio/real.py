"""Lo real para el plan de equilibrio: resultado económico con el costo de ventas por kardex, bloque de reforecast del presupuesto
y cantidades reales (unidades vendidas, compradas y en stock por rubro y unidad de medida).

    resultado_kardex(meses)  -> DataFrame mensual: venta y costo kardex, granos, bonificaciones, estructura, EBIT
    bloque_real(sup)         -> sup["real"] del presupuesto con los meses cerrados (balance del ERP, renglones del ERP con el
                                ajuste a costo kardex y EBIT económico); el motor usa lo real hasta ahí y proyecta el resto
    cantidades_reales(meses) -> unidades por mes, rubro y medida (kardex)

El costo kardex sale del módulo Costo (costo/libro.pkl, recalculado desde el ERP con «Recalcular»); el balance y los renglones,
de la foto de lo real del presupuesto (datos/real.pkl, «Actualizar»). Las ventas sin precio (canjes a cosecha) se valúan al precio
medio del producto de los últimos 12 meses o, sin precio propio, al costo con el margen medio del rubro.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import config as C

BAL = ["Disponibilidades", "Créditos por ventas", "Otros créditos", "Bienes de cambio", "Bienes de uso netos", "Inversiones",
       "Deudas comerciales", "Deudas financieras", "Deudas fiscales", "Otras deudas", "Patrimonio neto"]
RUBRO = {"FERTILIZANTES": "Fertilizantes", "FITOSANITARIOS": "Fitosanitarios", "SEMILLAS": "Semillas", "VARIOS": "Varios",
         "COMBUSTIBLES": "Combustibles"}


def _libro() -> pd.DataFrame:
    import costo
    L = costo._cargar().copy()
    L["ym"] = L.fecha.dt.strftime("%Y-%m")
    A = pd.read_pickle(costo.RAW / "articulos.pkl").set_index("art")
    L["medida"] = L.art.map(A.medida).fillna("Unid.").str.strip()
    L["rub"] = L.rubro.map(RUBRO).fillna("Varios")
    return L


def _ventas_eco(L: pd.DataFrame) -> pd.DataFrame:
    V = L[L.clase == "venta"].copy()
    corte = L.fecha.max() - pd.Timedelta(days=365)
    ok = V[(V.cant > 0) & (V.valor > 0.2 * V.costo_total) & (V.fecha >= corte)]
    pu = ok.groupby("producto").valor.sum() / ok.groupby("producto").cant.sum()
    sinp = (V.cant > 0) & (V.valor.abs() < 0.02 * V.costo_total.abs()) & (V.costo_total > 1000)
    V["valor_eco"] = V.valor
    V.loc[sinp, "valor_eco"] = V.loc[sinp, "cant"] * V.loc[sinp, "producto"].map(pu).fillna(0)
    mr = ok.groupby("rubro").apply(lambda d: 1 - d.costo_total.sum() / d.valor.sum())
    falta = sinp & (V.valor_eco.abs() < 0.02 * V.costo_total.abs())
    V.loc[falta, "valor_eco"] = V.loc[falta, "costo_total"] / (1 - V.loc[falta, "rubro"].map(mr).fillna(0.1))
    V["sin_precio"] = sinp
    return V


def resultado_kardex(meses: list[str], X: dict | None = None) -> pd.DataFrame:
    """Resultado económico de cada mes: venta de insumos y combustibles con su costo kardex, granos y el resto del ERP."""
    import control
    import ppto_servicio as PS
    X = X or PS.real()
    L = _libro()
    V = _ventas_eco(L)
    venta_k = V[V.ym.isin(meses)].groupby("ym").valor_eco.sum().reindex(meses).fillna(0.0)
    costo_k = L[L.ym.isin(meses)].groupby("ym").costo_total.sum().reindex(meses).fillna(0.0)   # con devoluciones, mermas y ajustes
    R = control._normalizar(X["resultados"]); R = R[R.ym.isin(meses)]
    g = R.groupby(["ym", "grupo"]).usd.sum().unstack().reindex(meses).fillna(0.0)
    gr = R[R.entidad == "Granos"].groupby(["ym", "grupo"]).usd.sum().unstack().reindex(meses).fillna(0.0)
    E = pd.DataFrame(index=meses)
    E["Venta insumos (kardex)"] = venta_k
    E["Costo kardex"] = -costo_k
    E["Venta granos"] = gr.get("Ventas", 0.0)
    E["Costo granos"] = gr.get("Costo de ventas", 0.0)
    E["Venta"] = E["Venta insumos (kardex)"] + E["Venta granos"]
    E["Margen bruto"] = E.Venta + E["Costo kardex"] + E["Costo granos"]
    E["Bonificaciones y recuperos"] = sum(g.get(k, 0.0) for k in ("Bonificaciones de proveedores", "Recuperos y servicios", "Otros ingresos operativos"))
    E["Estructura"] = sum(g.get(k, 0.0) for k in ("Sueldos y cargas", "Gastos fijos", "Gastos semifijos y no recurrentes", "Gastos variables"))
    E["Amortizaciones"] = g.get("Amortizaciones", 0.0)
    E["EBIT"] = E["Margen bruto"] + E["Bonificaciones y recuperos"] + E.Estructura + E.Amortizaciones
    E["MB contable"] = g.get("Ventas", 0.0) + g.get("Costo de ventas", 0.0)
    E["EBIT contable"] = X["er"].reindex(meses).EBIT.values
    E.attrs["kardex_hasta"] = str(L.fecha.max().date())
    return E


def mes_cerrado(X: dict | None = None) -> str:
    """Último mes con contabilidad cerrada y kardex completo."""
    import ppto_servicio as PS
    X = X or PS.real()
    L = _libro()
    k = (L.fecha.max() - pd.offsets.MonthBegin(1)).strftime("%Y-%m") if L.fecha.max().day < 28 else L.fecha.max().strftime("%Y-%m")
    return min(X["cerrado"], k)


def bloque_real(sup: dict, X: dict | None = None, cierre_brecha: int = 6, recupera_brecha: float = 0.35) -> dict | None:
    """Bloque «real» del presupuesto con los meses cerrados de su ejercicio (None si todavía no hay ninguno)."""
    import ppto_servicio as PS
    X = X or PS.real()
    M = C.meses_ej(sup["ej"])
    hasta = mes_cerrado(X)
    MR = [m for m in M if m <= hasta and m in X["balance"].index]
    if not MR:
        return None
    E = resultado_kardex(MR, X)
    bal = {m: {c: float(X["balance"].loc[m, c]) for c in BAL} for m in MR}
    R = X["resultados"]; R = R[R.ym.isin(MR)]
    s = lambda x: x if isinstance(x, str) else ""
    filas = [[r.ym, r.entidad, r.linea, s(r.detalle), s(r.cuenta), s(r.capa), float(r.usd), bool(r.sueldo)] for r in R.itertuples()]
    for m in MR:
        filas.append([m, "Diferencia de costo contable", "Costo de ventas", "Ajuste a costo kardex (económico)", "", "",
                      float(E.loc[m, "Margen bruto"] - E.loc[m, "MB contable"]), False])
    sig = C.meses_ej(sup["ej"])
    i = sig.index(MR[-1])
    decide = sig[min(i + 2, 11)]     # el mes siguiente al cierre ya está en curso: las decisiones arrancan el mes que viene
    return {"hasta": MR[-1], "decide_desde": decide, "balance": bal, "er": {m: {"EBIT": float(E.loc[m, "EBIT"])} for m in MR},
            "filas": filas, "cierre_brecha": cierre_brecha, "recupera_brecha": recupera_brecha,
            "nota": f"Real cerrado del ERP a {MR[-1]} con el costo de ventas por kardex (kardex al {E.attrs['kardex_hasta']}); "
                    "canjes sin precio valuados al precio medio del producto o al margen del rubro"}


def cantidades_reales(meses: list[str]) -> pd.DataFrame:
    """Unidades por mes, rubro y medida: vendidas (y su venta y costo), compradas y en stock al cierre del mes."""
    L = _libro()
    V = _ventas_eco(L)
    v = V[V.ym.isin(meses)].groupby(["ym", "rub", "medida"]).agg(vendidas=("cant", "sum"), venta=("valor_eco", "sum"),
                                                                 costo=("costo_total", "sum"))
    c = L[(L.clase == "compra") & L.ym.isin(meses)].groupby(["ym", "rub", "medida"]).agg(compradas=("cant", "sum"), compras=("valor", "sum"))
    filas = []
    for m in meses:                  # stock al cierre: último saldo de cada clave hasta el fin del mes
        fin = pd.Timestamp(m + "-01") + pd.offsets.MonthEnd(0)
        st = L[L.fecha <= fin].groupby("clave").tail(1)
        st = st[st.stock > 0].groupby(["rub", "medida"]).agg(stock=("stock", "sum"), valor_stock=("valor_stock", "sum")).reset_index()
        st["ym"] = m
        filas.append(st)
    s = pd.concat(filas).set_index(["ym", "rub", "medida"]) if filas else pd.DataFrame()
    return pd.concat([v, c, s], axis=1).fillna(0.0).reset_index()
