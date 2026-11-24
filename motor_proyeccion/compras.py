"""Fase 4 · compras de insumos consistentes con el costo de ventas proyectado y con la anticipación aprendida (días de inventario).

Regla aprendida por rubro (mínimos cuadrados no negativos sobre la historia mensual en USD):
    compras(m) = Σ_k  w_k · costo(m + k),   k = −1 … 6 meses
w_k ≥ 0 dice qué parte del costo de dentro de k meses se compra hoy. De ahí salen:
    · relación compras / costo de largo plazo = Σ w_k  (1 = se repone lo que se vende);
    · anticipación media = Σ k·w_k / Σ w_k × 30,4 días  → los días de inventario implícitos de la compra.
    · variación de stock = compras − relación × costo (costo de reposición). En Combustibles la relación es 0,77 y estable (EJ22–26:
      0,73–0,83): el costo de la venta es mayor que lo que se compra (a relevar con el cliente: impuestos incluidos en el costo unitario).
Costo de ventas = cantidad × costo unitario del renglón de venta (Combustibles lo trae en pesos: ÷ cotización).
Compras = facturas de compra de artículos (NC y LC restan: `usd_firmado`), con el rubro que el artículo tiene en las ventas.
Validación fuera de muestra: se ajusta con los meses hasta jun-2025 y se prueba en jul-2025 … abr-2026 (los meses del EJ26 que tienen
los 6 meses de costo siguientes ya registrados). Referencia: compras = costo del mismo mes × relación compras/costo de los 12 meses previos.
Proyección: costo = venta proyectada (media reconciliada del rubro) × (costo / venta de los últimos 12 meses); los meses de costo que
caen después del horizonte se extienden con el mismo mes del año anterior × (venta proyectada 12 m / venta real 12 m).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import nnls

from . import config as C

RUBROS = {1: "Fitosanitarios", 2: "Fertilizantes", 3: "Semillas", 4: "Varios", 5: "Combustibles"}
K = list(range(-1, 7))
DESDE = "2016-07"


def historia(hasta: str) -> pd.DataFrame:
    con = C.duck(lectura=True)
    d = con.execute("""WITH r AS (SELECT articulo, mode(rubro) rubro FROM ventas WHERE articulo > 0 GROUP BY 1),
        cos AS (SELECT mes, rubro, sum(cantidad * costo_unit / CASE WHEN rubro = 5 THEN tc_usado ELSE 1 END) costo, sum(usd) venta
                FROM v_ventas WHERE rubro BETWEEN 1 AND 5 AND mes BETWEEN ? AND ? GROUP BY ALL),
        com AS (SELECT c.mes, r.rubro, sum(c.usd_firmado) compra FROM v_compras c JOIN r USING (articulo)
                WHERE c.articulo > 0 AND c.mes BETWEEN ? AND ? GROUP BY ALL)
        SELECT * FROM cos FULL JOIN com USING (mes, rubro)""", [DESDE, hasta, DESDE, hasta]).df()
    con.close()
    d["rubro"] = d.rubro.map(RUBROS)
    meses = pd.period_range(DESDE, hasta, freq="M").astype(str)
    return {k: d.pivot_table(index="mes", columns="rubro", values=k, aggfunc="sum").reindex(meses).fillna(0.0) for k in ("costo", "venta", "compra")}


def _matriz(costo: np.ndarray, meses_idx: list[int]) -> np.ndarray:
    return np.array([[costo[m + k] for k in K] for m in meses_idx])


def ajustar(costo: pd.Series, compra: pd.Series, hasta_fit: str) -> np.ndarray:
    idx = list(costo.index)
    fin = idx.index(hasta_fit)
    ms = [m for m in range(1, len(idx) - 6) if m <= fin]
    w, _ = nnls(_matriz(costo.to_numpy(float), ms), compra.to_numpy(float)[ms])
    return w


def validar(H: dict) -> pd.DataFrame:
    filas = []
    for r in H["costo"].columns:
        c, q = H["costo"][r], H["compra"][r]
        w = ajustar(c, q, "2025-06")
        idx = list(c.index)
        prueba = [idx.index(m) for m in pd.period_range("2025-07", "2026-04", freq="M").astype(str) if idx.index(m) + 6 < len(idx)]
        pred = _matriz(c.to_numpy(float), prueba) @ w
        real = q.to_numpy(float)[prueba]
        rel = q.iloc[prueba[0] - 12:prueba[0]].sum() / c.iloc[prueba[0] - 12:prueba[0]].sum()
        ref = c.to_numpy(float)[prueba] * rel
        filas.append({"rubro": r, "relacion_largo_plazo": float(w.sum()), "anticipacion_dias": float((np.array(K) * w).sum() / w.sum() * 30.4) if w.sum() else None,
                      "wape": float(np.abs(pred - real).sum() / np.abs(real).sum()), "wape_referencia": float(np.abs(ref - real).sum() / np.abs(real).sum()),
                      "error_total": float(pred.sum() / real.sum() - 1), "error_total_referencia": float(ref.sum() / real.sum() - 1),
                      "compra_real_musd": float(real.sum() / 1e6), "pesos": dict(zip(K, np.round(w, 3)))})
    return pd.DataFrame(filas)


def proyectar(H: dict, venta_proy: pd.DataFrame) -> pd.DataFrame:
    """venta_proy: meses futuros × rubro (media reconciliada). Devuelve compras y costo proyectados por rubro y mes."""
    filas = []
    hasta = H["costo"].index[-1]
    for r in H["costo"].columns:
        c, q, v = H["costo"][r], H["compra"][r], H["venta"][r]
        w = ajustar(c, q, str(pd.Period(hasta, "M") - 6))
        margen_costo = c.tail(12).sum() / v.tail(12).sum()
        vp = venta_proy[r] if r in venta_proy else pd.Series(0.0, index=venta_proy.index)
        cp = vp * margen_costo
        crec = vp.sum() / v.tail(12).sum() if v.tail(12).sum() else 1.0
        extra = pd.period_range(pd.Period(cp.index[-1], "M") + 1, periods=6, freq="M").astype(str)
        ce = pd.Series([c.get(str(pd.Period(m, "M") - 12), 0.0) * crec for m in extra], index=extra)
        serie = pd.concat([c, cp, ce])
        arr = serie.to_numpy(float)
        ii = {m: i for i, m in enumerate(serie.index)}
        for m in cp.index:
            i = ii[m]
            compra = float(sum(w[j] * arr[i + k] for j, k in enumerate(K)))
            filas.append({"rubro": r, "mes": m, "venta_usd": float(vp[m]), "costo_usd": float(cp[m]), "compra_usd": compra,
                          "costo_reposicion_usd": float(w.sum() * cp[m]), "variacion_stock_usd": compra - float(w.sum() * cp[m]),
                          "costo_sobre_venta": float(margen_costo), "relacion_compra_costo": float(w.sum())})
    return pd.DataFrame(filas)


def construir(venta_proy: pd.DataFrame | None, hasta: str, log=print) -> dict:
    H = historia(hasta)
    V = validar(H)
    for _, x in V.iterrows():
        log(f"  compras {x.rubro}: relación {x.relacion_largo_plazo:.2f}, anticipación {x.anticipacion_dias:.0f} días; EJ26 WAPE "
            f"{x.wape:.0%} (referencia {x.wape_referencia:.0%}), error del total {x.error_total:+.0%} ({x.error_total_referencia:+.0%})")
    P = proyectar(H, venta_proy) if venta_proy is not None else None
    return {"historia": H, "validacion": V, "proyeccion": P}
