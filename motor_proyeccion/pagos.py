"""Fase 4 · patrón de pago a proveedores aprendido de la historia: cuándo y con qué se paga cada dólar comprado.

Mismo método que cobros.py, del lado de las compras:
    factura de compra (compras: FC, ND, LI) ← aplicación (cbtes_aplica_val, origen OP = orden de pago) ← medios de la OP (pagos.forma)
Medido el 23/11/2026: en las compras lo aplicado está en la MONEDA DE LA FACTURA (pesos en las facturas en pesos; USD en las de USD),
a diferencia de las ventas, donde está siempre en USD. Se mide la fracción cancelada y se valoriza al USD de la factura.
Segmentos: los 10 proveedores más grandes de los 12 meses previos, cada uno por separado (Corteva y los otros con planes propios),
y el resto por tamaño (A/B/C, igual que clientes).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C
from .cobros import ETIQ, TRAMOS

MEDIO = {"CH3": "cheque de terceros endosado", "CHE": "cheque propio diferido", "DEP": "transferencia o efectivo",
         "EFE": "transferencia o efectivo", "MB": "transferencia o efectivo", "TAR": "tarjeta agropecuaria",
         "COM": "compensación", "NC": "nota de crédito o ajuste", "AC": "nota de crédito o ajuste", "LC": "nota de crédito o ajuste",
         "IVA": "retenciones", "GAN": "retenciones", "I.B": "retenciones", "SUS": "retenciones"}
TOP = 10


def facturas_aplicadas(desde: str = "2015-07-01"):
    con = C.duck(lectura=True)
    f = con.execute("""SELECT id_trans, any_value(tipo) tipo, CAST(min(fecha) AS DATE) fecha, CAST(max(vence) AS DATE) vence,
                              any_value(proveedor) proveedor, any_value(moneda) moneda, any_value(tc) tc,
                              CASE WHEN any_value(moneda) = 2 THEN sum(neto_usd) + sum(iva_ars) / nullif(any_value(tc), 0)
                                   ELSE sum(neto_ars) + sum(iva_ars) END total_moneda
                       FROM compras WHERE tipo IN ('FC', 'ND', 'LI') AND fecha >= ? AND proveedor > 0 GROUP BY id_trans""", [desde]).df()
    f["total_usd"] = np.where(f.moneda == 2, f.total_moneda, f.total_moneda / f.tc.replace(0, np.nan))
    f = f[f.total_usd > 0].copy()
    con.register("_f", f[["id_trans", "total_moneda", "total_usd"]])
    a = con.execute("""SELECT a.id_destino id_trans, a.id_origen, CAST(coalesce(a.fecha_origen, a.fecha) AS DATE) f_pago,
                              sum(a.importe / nullif(f.total_moneda, 0)) * any_value(f.total_usd) usd
                       FROM aplicaciones a JOIN _f f ON f.id_trans = a.id_destino
                       WHERE a.proveedor > 0 AND a.tipo_origen IN ('OP', '') GROUP BY ALL""").df()
    mix = con.execute("SELECT id_trans id_origen, forma, sum(abs(usd)) usd FROM v_pagos WHERE usd IS NOT NULL GROUP BY ALL").df()
    con.close()
    mix["medio"] = mix.forma.map(MEDIO).fillna("otros")
    mix = mix.groupby(["id_origen", "medio"]).usd.sum()
    mix = (mix / mix.groupby(level=0).transform("sum")).rename("parte").reset_index()
    a = a.merge(mix, on="id_origen", how="left")
    a["medio"] = a.medio.fillna("aplicación sin orden de pago")
    a["usd"] = a.usd * a.parte.fillna(1.0)
    f["fecha"], f["vence"] = pd.to_datetime(f.fecha), pd.to_datetime(f.vence)
    a = a.merge(f[["id_trans", "fecha", "vence"]], on="id_trans")
    a["f_pago"] = pd.to_datetime(a.f_pago)
    a["dias"] = (a.f_pago - a.fecha).dt.days.clip(lower=0)
    return f, a


def segmentos(f: pd.DataFrame) -> pd.Series:
    f = f.copy()
    f["ej"] = np.where(f.fecha.dt.month >= 7, f.fecha.dt.year + 1, f.fecha.dt.year)
    con = C.duck(lectura=True)
    nom = dict(con.execute("SELECT proveedor, nombre FROM cat_proveedores").fetchall())
    con.close()
    seg = {}
    for ej, g in f.groupby("ej"):
        prev = f[f.ej == ej - 1].groupby("proveedor").total_usd.sum().sort_values(ascending=False)
        if prev.empty:
            prev = g.groupby("proveedor").total_usd.sum().sort_values(ascending=False)
        acum = prev.cumsum() / prev.sum()
        for i, (k, v) in enumerate(acum.items()):
            seg[(ej, k)] = f"top: {nom.get(k, k)}" if i < TOP else ("A" if v <= 0.80 else "B" if v <= 0.95 else "C")
    return pd.Series([seg.get((e, k), "C (nuevo)") for e, k in zip(f.ej, f.proveedor)], index=f.index)


def notas_credito(desde, hasta) -> pd.DataFrame:
    """NC de proveedores del período en USD: no se aplican a una factura (se netean de la cuenta). En Corteva y BASF son
    las bonificaciones (precio de compra diferido); medido el 23/11/2026: 10,6 M USD en EJ25."""
    con = C.duck(lectura=True)
    n = con.execute("""SELECT proveedor, sum(CASE WHEN moneda = 2 THEN neto_usd + iva_ars / nullif(tc, 0) ELSE (neto_ars + iva_ars) / nullif(tc, 0) END) usd
                       FROM compras WHERE tipo IN ('NC', 'LC') AND fecha BETWEEN ? AND ? AND proveedor > 0 GROUP BY 1""", [desde, hasta]).df()
    con.close()
    return n


def curvas(f, a, desde, hasta) -> pd.DataFrame:
    fc = f[(f.fecha >= pd.Timestamp(desde)) & (f.fecha <= pd.Timestamp(hasta))]
    nc = notas_credito(desde, hasta)
    seg_prv = fc.groupby("proveedor").seg.agg(lambda x: x.mode().iat[0])
    nc["seg"] = nc.proveedor.map(seg_prv)
    ac = a.merge(fc[["id_trans", "seg"]], on="id_trans")
    ac["tramo"] = pd.cut(ac.dias, [t[0] for t in TRAMOS] + [TRAMOS[-1][1]], right=False, labels=ETIQ)
    filas = []
    for seg, g in list(fc.groupby("seg")) + [("todos", fc)]:
        tot = g.total_usd.sum()
        x = ac[ac.id_trans.isin(g.id_trans)]
        piv = x.pivot_table(index="medio", columns="tramo", values="usd", aggfunc="sum", observed=False).reindex(columns=ETIQ).fillna(0) / tot
        for medio, fila in piv.iterrows():
            filas.append({"segmento": seg, "medio": medio, "comprado_usd": tot, "facturas": len(g), **fila.to_dict()})
        resto = max(0.0, 1 - piv.values.sum())
        nc_seg = (nc.usd.sum() if seg == "todos" else nc[nc.seg == seg].usd.sum()) / tot
        bonif = min(resto, max(nc_seg, 0.0))
        filas.append({"segmento": seg, "medio": "nota de crédito no aplicada (bonificación)", "comprado_usd": tot, "facturas": len(g),
                      **{e: 0.0 for e in ETIQ}, "más de 365": bonif})
        filas.append({"segmento": seg, "medio": "sin cancelar", "comprado_usd": tot, "facturas": len(g), **{e: 0.0 for e in ETIQ},
                      "más de 365": resto - bonif})
    return pd.DataFrame(filas)


def construir(log=print) -> dict:
    f, a = facturas_aplicadas()
    f["seg"] = segmentos(f).values
    cur = curvas(f, a, "2024-07-01", "2025-06-30")
    tot = cur[cur.segmento == "todos"].set_index("medio")[ETIQ].sum(1)
    dias = a[(a.fecha >= "2024-07-01") & (a.fecha <= "2025-06-30")]
    dm = float((dias.dias * dias.usd).sum() / dias.usd.sum())
    log(f"  pagos: {len(f):,} facturas de compra, {len(a):,} aplicaciones; EJ25 por medio: "
        + ", ".join(f"{k} {v:.0%}" for k, v in tot.items()) + f"; días medios ponderados {dm:.0f}")
    return {"facturas": f, "aplicaciones": a, "curvas_ej25": cur, "dias_medios_ej25": dm}
