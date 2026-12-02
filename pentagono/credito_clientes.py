"""Crédito a clientes comparable entre períodos y reparto del capital empleado en partes que miden lo mismo siempre (01/12/2026).

Pedido de JPR: «que la plataforma haga todas las cifras comparables de un período a otro para poder determinar qué pasó con el cambio».

El problema. El crédito a clientes de DESAB cambió de FORMA a lo largo del tiempo:
  · hasta EJ21 se daba sobre todo con cheques diferidos de 190–210 días, que se endosaban a proveedores o se descontaban: salían del
    balance y no figuraban ni en clientes (1.1.03.01) ni en proveedores;
  · desde EJ24 se da en cuenta corriente (plazo de los cheques: 25 días en EJ26).
Con sólo la cuenta 1.1.03.01, el árbol del ROIC leía «13 → 10 días» en EJ16 contra «103 → 100» hoy: una comparación falsa. Y el resto
del capital («un mes de estructura») se calculaba por diferencia, con los proveedores sin costo adentro: daba −27 días.

La regla (una sola, para todas las pantallas):
  CRÉDITO A CLIENTES = clientes (1.1.03.01) + cheques de clientes en cartera (1.1.01.01.002) + cheques de clientes endosados o
                       descontados que todavía no vencieron (fuera de balance).
  Cheques por vencer: tabla `valores` (CH3, IdCliente>0, Fecha_Alta ≤ cierre < Fecha_Vence), la serie de pentagono/palancas.cheques.
  Fuera de balance = cheques por vencer − cartera del mayor (nunca negativo).
  Como un cheque endosado también bajó la deuda con el proveedor (o el banco adelantó la plata), el fuera de balance se suma al
  crédito y se resta en «Proveedores sin costo, tasa 0 y cheques endosados»: el capital empleado oficial (capital_empleado.py, usos =
  fuentes) NO cambia, el ROIC oficial tampoco; cambia sólo cómo se reparte entre las hojas, que ahora son comparables.

Partes (promedio de 12 meses, M USD; suman exacto el K usos del motor):
  credito    clientes + cartera + fuera de balance
  stock      bienes de cambio
  bienes_uso bienes de uso
  caja_otros caja operativa (un mes de estructura, con tope) + posición de IVA + otros activos operativos − deudas fiscales y otras
  proveedores  − (proveedores sin costo + préstamos a tasa 0 + cheques endosados o descontados por vencer)
"""
from __future__ import annotations

import pathlib
import sys
import threading

import pandas as pd

AQUI = pathlib.Path(__file__).parent
RAIZ = AQUI.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

PARTES = [("credito", "Crédito a clientes"), ("inventario", "Stock"), ("bienes_uso", "Bienes de uso"),
          ("caja_otros", "Caja operativa y otros del giro"), ("proveedores", "Proveedores sin costo y cheques endosados")]
QUE = {"credito": "cuenta corriente + cheques de clientes por vencer (en cartera, endosados o descontados)",
       "inventario": "días de stock", "bienes_uso": "inversión fija sobre la venta",
       "caja_otros": "un mes de estructura, IVA y otros activos del giro, menos deudas fiscales",
       "proveedores": "lo que financian sin costo proveedores, tasa 0 y los cheques endosados (resta capital)"}
_lock = threading.Lock()
_cache: dict = {}


def mensual() -> pd.DataFrame:
    """Saldos de fin de mes (M USD) de cada parte y su control contra K usos."""
    with _lock:
        if "M" in _cache:
            return _cache["M"]
        import capital_empleado as CE
        from pentagono import palancas as PL
        D = CE.mensual()
        hasta = max(D.index)
        try:
            ch = PL.cheques(False, hasta)
        except Exception:  # noqa: BLE001
            ch = pd.Series(dtype=float)
        ch = ch.reindex(D.index)
        # los meses sin serie de cheques (los últimos, hasta el próximo refresco) se toman como la cartera del mayor: sin fuera de balance
        cartera = D["Cheques de clientes en cartera"].fillna(0.0)
        por_vencer = ch.where(ch.notna(), cartera)
        fuera = (por_vencer - cartera).clip(lower=0.0)
        M = pd.DataFrame(index=D.index)
        M["clientes"] = D["Clientes"].fillna(0.0)
        M["cartera"] = cartera
        M["fuera_balance"] = fuera
        M["cheques_por_vencer"] = por_vencer
        M["credito"] = M.clientes + M.cartera + M.fuera_balance
        M["inventario"] = D["Bienes de cambio"].fillna(0.0)
        M["bienes_uso"] = D["Bienes de uso"].fillna(0.0)
        M["caja_otros"] = (D["Caja operativa"].fillna(0.0) + D["Posición de IVA"].fillna(0.0) + D["Otros activos operativos"].fillna(0.0)
                           + D["Deudas fiscales y otras del giro"].fillna(0.0))
        M["proveedores"] = D["Proveedores sin costo"].fillna(0.0) + D["Préstamos a tasa 0"].fillna(0.0) - fuera
        M["K"] = D["K usos"]
        M["control"] = M[[p for p, _ in PARTES]].sum(axis=1) - M.K
        M["serie_cheques"] = ch.notna()
        _cache["M"] = M
        return M


def promedio12(ym: str) -> dict | None:
    """Partes en promedio de 12 meses al mes ym (misma ventana que K_p del motor)."""
    M = mensual()
    if ym not in M.index:
        return None
    w = M.loc[:ym].tail(12)
    if len(w) < 12:
        return None
    r = {c: float(w[c].mean()) for c in ["credito", "clientes", "cartera", "fuera_balance", "inventario", "bienes_uso", "caja_otros", "proveedores", "K"]}
    r["meses_sin_serie_cheques"] = int((~w.serie_cheques).sum())
    return r


def serie12() -> pd.DataFrame:
    """Promedios móviles de 12 meses de todas las partes (para el motor)."""
    M = mensual()
    return M[["credito", "clientes", "cartera", "fuera_balance", "inventario", "bienes_uso", "caja_otros", "proveedores", "K"]].rolling(12, min_periods=12).mean()


def limpiar():
    with _lock:
        _cache.clear()


if __name__ == "__main__":
    M = mensual()
    print("control máx |partes − K usos|:", float(M.control.abs().max()))
    S = serie12()
    from pentagono import motor as PM
    V = pd.read_csv(PM.BI / "metricas" / "metricas_mensuales.csv", sep=";").set_index("mes").res_ventas_totales.rolling(12).sum()
    for ym in [f"{y}-06" for y in range(2014, 2027)] + [max(S.dropna().index)]:
        s, v = S.loc[ym], V.get(ym)
        print(ym, " · ".join(f"{p} {s[p] / v * 365:.0f} d" for p, _ in PARTES), f"· total {s.K / v * 365:.0f} d",
              f"(cta cte {s.clientes / v * 365:.0f} d, fuera de balance {s.fuera_balance:.1f} M)")
