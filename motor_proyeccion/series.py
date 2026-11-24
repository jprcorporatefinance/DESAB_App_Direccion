"""Fase 4 · series de venta para el motor de predicción, desde la capa de operaciones (DuckDB).

Jerarquía agrupada, todo en USD por mes (la moneda de entrenamiento aprobada en la Fase 1):
    Total
    ├── por rubro   (Servicios y recuperos, Fitosanitarios, Fertilizantes, Semillas, Varios, Combustibles, Granos)
    ├── por plaza   (las plazas de la plataforma, config.PLAZAS; la sucursal 54 es Combustibles)
    └── plaza × rubro  ← nivel de abajo: lo que se modela
Las sucursales del ERP cambian (se abren «II», «virtual», «centro»); por eso se agrupan en plazas, que tienen historia continua.
Granos = venta contable (asiento 4102) de corredores y liquidaciones secundarias (v_granos_venta). La venta de granos por factura común
ya está dentro de v_ventas con el rubro del artículo.

Las celdas de abajo con poco volumen (menos de MINIMO_USD en los últimos 12 meses) se juntan en «Otras plazas» de su rubro, para que
el nivel de abajo no tenga series casi vacías que vuelven inestable el MASE (regla del protocolo 3.2).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C

DESDE = "2010-07"                      # EJ11: primer ejercicio completo
MINIMO_USD = 250_000                   # venta mínima de los últimos 12 meses para ser serie propia
RUBROS = {0: "Servicios y recuperos", 1: "Fitosanitarios", 2: "Fertilizantes", 3: "Semillas", 4: "Varios", 5: "Combustibles", 9: "Granos"}


def _plazas():
    import config as P                 # config.py de la plataforma (PLAZAS, S2P, SUC_COMBUSTIBLES)
    s2p = dict(P.S2P)
    s2p[P.SUC_COMBUSTIBLES] = "Combustibles Rufino"
    return s2p


def ultimo_mes_cerrado() -> str:
    hoy = pd.Timestamp.today()
    return str((hoy.to_period("M") - 1))


def operaciones_mes(hasta: str | None = None) -> pd.DataFrame:
    """USD por mes, sucursal y rubro desde las operaciones: ventas (FC/ND/NC con signo, ya en v_ventas) + granos contables."""
    hasta = hasta or ultimo_mes_cerrado()
    con = C.duck(lectura=True)
    v = con.execute("""SELECT mes, sucursal, rubro, sum(usd) usd FROM v_ventas WHERE mes BETWEEN ? AND ? GROUP BY ALL""", [DESDE, hasta]).df()
    g = con.execute("""SELECT mes, sucursal, 9 rubro, sum(usd) usd FROM v_granos_venta WHERE mes BETWEEN ? AND ? GROUP BY ALL""", [DESDE, hasta]).df()
    con.close()
    d = pd.concat([v, g], ignore_index=True)
    s2p = _plazas()
    d["plaza"] = d.sucursal.map(s2p).fillna("Otras sucursales")
    d.loc[d.rubro == 9, "plaza"] = "Granos"            # el acopio se liquida desde sucursales propias de granos: es un negocio, no una plaza
    d["rubro_n"] = d.rubro.map(RUBROS).fillna("Servicios y recuperos")
    return d


def panel(hasta: str | None = None) -> dict:
    """Devuelve el panel de abajo (meses × series), la matriz de agregación S y las etiquetas de cada nodo."""
    hasta = hasta or ultimo_mes_cerrado()
    d = operaciones_mes(hasta)
    meses = pd.period_range(DESDE, hasta, freq="M").astype(str)
    d["celda"] = d.plaza + " | " + d.rubro_n
    W = d.pivot_table(index="mes", columns="celda", values="usd", aggfunc="sum").reindex(meses).fillna(0.0)
    ult12 = W.tail(12).sum()
    chicas = ult12[ult12 < MINIMO_USD].index
    for c in chicas:                                   # se juntan en «Otras plazas | rubro»
        r = c.split(" | ")[1]
        W[f"Otras plazas | {r}"] = W.get(f"Otras plazas | {r}", 0.0) + W[c]
    W = W.drop(columns=list(chicas))
    W = W.loc[:, W.abs().sum() > 0]
    W = W[sorted(W.columns)]
    abajo = list(W.columns)
    rubros = sorted({c.split(" | ")[1] for c in abajo})
    plazas = sorted({c.split(" | ")[0] for c in abajo})
    nodos = ["Total"] + [f"Rubro: {r}" for r in rubros] + [f"Plaza: {p}" for p in plazas] + abajo
    S = np.zeros((len(nodos), len(abajo)))
    for j, c in enumerate(abajo):
        p, r = c.split(" | ")
        S[0, j] = 1
        S[nodos.index(f"Rubro: {r}"), j] = 1
        S[nodos.index(f"Plaza: {p}"), j] = 1
        S[nodos.index(c), j] = 1
    Y = pd.DataFrame(W.values @ S.T, index=W.index, columns=nodos)
    nivel = ["total"] + ["rubro"] * len(rubros) + ["plaza"] * len(plazas) + ["plaza × rubro"] * len(abajo)
    return {"abajo": W, "todos": Y, "S": S, "nodos": nodos, "nivel": nivel, "hasta": hasta, "juntadas": list(chicas)}


if __name__ == "__main__":
    P = panel()
    print(P["hasta"], len(P["abajo"].columns), "series de abajo;", len(P["nodos"]), "nodos;", len(P["juntadas"]), "celdas juntadas")
    print((P["todos"].tail(12).sum() / 1e6).round(2).to_string())


# ───────────────────────────────────────── jerarquías complementarias (Fase 4, cierre)
def _arbol(W: pd.DataFrame, padre: str) -> dict:
    """W: meses × celdas «hoja | grupo». Nodos: Total, «Rubro: grupo» (si hay más de un grupo) y las hojas. Misma forma que panel()."""
    abajo = sorted(W.columns)
    W = W[abajo]
    grupos = sorted({c.split(" | ")[1] for c in abajo})
    nodos = ["Total"] + ([f"Rubro: {g}" for g in grupos] if len(grupos) > 1 else []) + abajo
    S = np.zeros((len(nodos), len(abajo)))
    for j, c in enumerate(abajo):
        S[0, j] = 1
        if len(grupos) > 1:
            S[nodos.index(f"Rubro: {c.split(' | ')[1]}"), j] = 1
        S[nodos.index(c), j] = 1
    Y = pd.DataFrame(W.values @ S.T, index=W.index, columns=nodos)
    nivel = ["total"] + (["rubro"] * len(grupos) if len(grupos) > 1 else []) + ["plaza × rubro"] * len(abajo)
    return {"abajo": W, "todos": Y, "S": S, "nodos": nodos, "nivel": nivel, "padre": padre}


def panel_familias(hasta: str | None = None, minimo: float = MINIMO_USD) -> dict:
    """Rubro → familia (articulos.CodigoProducto, la misma familia del panel de desab_bi). Sin granos (no tienen artículo)."""
    hasta = hasta or ultimo_mes_cerrado()
    con = C.duck(lectura=True)
    d = con.execute("""SELECT v.mes, v.rubro, a.producto familia, sum(v.usd) usd FROM v_ventas v LEFT JOIN cat_articulos a USING (articulo)
                       WHERE v.mes BETWEEN ? AND ? GROUP BY ALL""", [DESDE, hasta]).df()
    nom = con.execute("""SELECT a.producto, arg_max(a.descripcion, s.usd) nombre FROM cat_articulos a
                         JOIN (SELECT articulo, sum(usd) usd FROM v_ventas WHERE mes >= ? GROUP BY 1) s USING (articulo) GROUP BY 1""",
                      [str(pd.Period(hasta, "M") - 23)]).df()
    con.close()
    nombres = {int(k): f"{int(k)} {str(v)[:28].strip()}" for k, v in zip(nom.producto, nom.nombre) if pd.notna(k)}
    d["rubro_n"] = d.rubro.map(RUBROS).fillna("Servicios y recuperos")
    d["fam"] = d.familia.map(lambda x: nombres.get(int(x), f"{int(x)}") if pd.notna(x) else "sin familia")
    d["celda"] = d.fam + " | " + d.rubro_n
    meses = pd.period_range(DESDE, hasta, freq="M").astype(str)
    W = d.pivot_table(index="mes", columns="celda", values="usd", aggfunc="sum").reindex(meses).fillna(0.0)
    ult = W.tail(12).sum()
    chicas = ult[ult < minimo].index
    for c in chicas:
        r = c.split(" | ")[1]
        W[f"Otras familias | {r}"] = W.get(f"Otras familias | {r}", 0.0) + W[c]
    W = W.drop(columns=list(chicas))
    W = W.loc[:, W.abs().sum() > 0]
    out = _arbol(W, "Total sin granos")
    out.update({"hasta": hasta, "juntadas": list(chicas)})
    return out


def panel_clientes(hasta: str | None = None, top: int = 40) -> dict:
    """Clientes relevantes de insumos (sin granos ni Combustibles Rufino): los `top` de mayor venta de los últimos 12 meses, uno por uno;
    el resto en «Resto de clientes». Se ancla al total de insumos de la jerarquía principal."""
    hasta = hasta or ultimo_mes_cerrado()
    con = C.duck(lectura=True)
    d = con.execute("""SELECT v.mes, v.cliente, any_value(c.nombre) nombre, sum(v.usd) usd FROM v_ventas v LEFT JOIN cat_clientes c USING (cliente)
                       WHERE v.mes BETWEEN ? AND ? AND v.sucursal <> 54 GROUP BY v.mes, v.cliente""", [DESDE, hasta]).df()
    con.close()
    ult = d[d.mes > str(pd.Period(hasta, "M") - 12)].groupby("cliente").usd.sum().sort_values(ascending=False)
    tops = set(ult.head(top).index)
    nom = d.groupby("cliente").nombre.first()
    d["celda"] = [f"{int(k)} {str(nom[k])[:28].strip()} | Insumos" if k in tops else "Resto de clientes | Insumos" for k in d.cliente]
    meses = pd.period_range(DESDE, hasta, freq="M").astype(str)
    W = d.pivot_table(index="mes", columns="celda", values="usd", aggfunc="sum").reindex(meses).fillna(0.0)
    out = _arbol(W, "Total insumos sin Combustibles Rufino")
    out.update({"hasta": hasta, "juntadas": [], "participacion_top": float(ult.head(top).sum() / ult.sum())})
    return out
