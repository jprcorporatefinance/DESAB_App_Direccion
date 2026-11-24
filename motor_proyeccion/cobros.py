"""Fase 4 · patrón de cobro aprendido de la historia: cuándo y cómo se cobra cada dólar facturado.

Fuente: las aplicaciones del ERP (`aplicaciones` = cbtes_aplica_val), que dicen qué comprobante canceló qué factura y en qué fecha.
Es el mismo vínculo que usa la caja causal de la plataforma; acá se lleva al nivel de cada factura y se separa por medio:
    recibo (RA)                       → cobro en caja o en cheques
    liquidación de granos (COM, LSG…) → canje: se cobra con grano, la caja entra cuando se vende el grano
    nota de crédito (NC) y otros      → no es caja: baja la venta
Curva = parte del USD facturado que se canceló en cada tramo de días desde la factura, por segmento:
    moneda de la factura × tamaño del cliente (la condición de venta es la misma en todas las facturas: no separa) (A = 80 % de la facturación de los 12 meses previos, B = siguiente 15 %, C = resto).
Probabilidad de mora (LightGBM, clasificación): que una factura no esté cancelada 30 días después de su vencimiento.
Se valida fuera del tiempo: se entrena con facturas hasta EJ24 y se prueba con EJ25 (la última cohorte con 16 meses de observación).
TabPFN-2 no se usa: su licencia exige mostrar «Built with TabPFN» en la interfaz y esa decisión es del cliente (Fase 2).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C

TRAMOS = [(0, 1), (1, 31), (31, 61), (61, 91), (91, 121), (121, 181), (181, 271), (271, 366), (366, 100000)]
ETIQ = ["mismo día", "1–30", "31–60", "61–90", "91–120", "121–180", "181–270", "271–365", "más de 365"]
# Medio de cada recibo: los valores (`cobros.forma`) del RA, en proporción a su USD. Medido el 23/11/2026 en EJ25.
MEDIO = {"CH3": "cheque", "DEP": "transferencia o efectivo", "EFE": "transferencia o efectivo", "TAR": "tarjeta agropecuaria",
         "CER": "canje en granos", "COM": "canje en granos", "NC": "nota de crédito o ajuste", "AJU": "nota de crédito o ajuste",
         "RET": "retenciones"}
MEDIOS_CAJA = ("cheque", "transferencia o efectivo", "tarjeta agropecuaria")
MORA_DIAS = 30
# Combustibles (sucursal 54) factura en pesos y sus facturas no tienen aplicaciones en el ERP (EJ25: 3.211 facturas, 12,2 M USD, ninguna
# aplicada): se cancelan por otra vía, a relevar. Quedan fuera de esta curva; su cobro se mide aparte (pendiente de la Fase 4).
SUC_COMBUSTIBLES = 54


def facturas_aplicadas(desde: str = "2015-07-01") -> pd.DataFrame:
    """Una fila por factura (FC/ND de clientes) con lo cancelado por medio y por tramo de días."""
    con = C.duck(lectura=True)
        # Medido el 23/11/2026: lo aplicado (cbtes_aplica_val.Importe) está en USD y coincide con ImporteTotalM2 (FC en USD: 99,9 %;
    # ND en pesos: el importe aplicado = ImporteTotalM2, que no es ImporteTotal / cotización). Si ImporteTotalM2 es 0 se usa pesos / cotización.
    con.execute("""CREATE OR REPLACE TEMP VIEW fx AS SELECT *, CASE WHEN total_usd > 0 THEN total_usd ELSE total_ars / nullif(tc, 0) END usd_fac,
                          CASE WHEN total_usd > 0 THEN total_usd ELSE total_ars END total_moneda FROM facturas""")
    f = con.execute("""SELECT id_trans, tipo, CAST(fecha AS DATE) fecha, CAST(vence AS DATE) vence, cliente, sucursal, cond_vta, moneda, tc,
                              usd_fac total_usd, total_ars
                       FROM fx WHERE tipo IN ('FC', 'ND') AND usd_fac > 0 AND fecha >= ? AND sucursal <> ?""", [desde, SUC_COMBUSTIBLES]).df()
    # Lo aplicado está en la moneda de la factura (USD si moneda 2; pesos si no). Se mide como FRACCIÓN cancelada de la factura y se
    # valoriza al USD de la factura: así la devaluación entre factura y cobro no aparece como deuda impaga.
    a = con.execute("""SELECT a.id_destino id_trans, a.id_origen, a.tipo_origen, CAST(coalesce(a.fecha_origen, a.fecha) AS DATE) f_cobro,
                              sum(a.importe / nullif(f.total_moneda, 0)) * any_value(f.usd_fac) usd
                       FROM aplicaciones a JOIN fx f ON f.id_trans = a.id_destino
                       WHERE a.tipo_destino IN ('FC', 'ND') AND f.cliente > 0 GROUP BY ALL""").df()
    mix = con.execute("""SELECT id_trans id_origen, forma, sum(abs(usd)) usd FROM v_cobros WHERE usd IS NOT NULL GROUP BY ALL""").df()
    con.close()
    mix["medio"] = mix.forma.map(MEDIO).fillna("otros")
    mix = mix.groupby(["id_origen", "medio"]).usd.sum()
    mix = (mix / mix.groupby(level=0).transform("sum")).rename("parte").reset_index()
    a = a.merge(mix, on="id_origen", how="left")
    a["medio"] = a.medio.fillna("recibo sin valores")
    a["usd"] = a.usd * a.parte.fillna(1.0)
    f["fecha"], f["vence"] = pd.to_datetime(f.fecha), pd.to_datetime(f.vence)
    a["f_cobro"] = pd.to_datetime(a.f_cobro)
    a = a.merge(f[["id_trans", "fecha", "vence"]], on="id_trans", how="inner")
    a["dias"] = (pd.to_datetime(a.f_cobro) - pd.to_datetime(a.fecha)).dt.days.clip(lower=0)
    a["dias_vto"] = (pd.to_datetime(a.f_cobro) - pd.to_datetime(a.vence)).dt.days
    return f, a


def segmentos(f: pd.DataFrame) -> pd.Series:
    """Tamaño del cliente por facturación de los 12 meses previos a cada factura (ABC 80/15/5), recalculado por ejercicio."""
    f = f.copy()
    f["ej"] = np.where(f.fecha.dt.month >= 7, f.fecha.dt.year + 1, f.fecha.dt.year)
    seg = {}
    for ej, g in f.groupby("ej"):
        prev = f[f.ej == ej - 1].groupby("cliente").total_usd.sum().sort_values(ascending=False)
        if prev.empty:
            prev = g.groupby("cliente").total_usd.sum().sort_values(ascending=False)
        acum = prev.cumsum() / prev.sum()
        abc = pd.Series(np.where(acum <= 0.80, "A", np.where(acum <= 0.95, "B", "C")), index=prev.index)
        seg.update({(ej, k): v for k, v in abc.items()})
    return pd.Series([seg.get((e, k), "C (nuevo)") for e, k in zip(f.ej, f.cliente)], index=f.index)


def curvas(f: pd.DataFrame, a: pd.DataFrame, cohorte_desde: str, cohorte_hasta: str) -> pd.DataFrame:
    """Parte del USD facturado en la cohorte que se canceló en cada tramo y medio, por segmento (y total)."""
    fc = f[(f.fecha >= pd.Timestamp(cohorte_desde)) & (f.fecha <= pd.Timestamp(cohorte_hasta))].copy()
    fc["seg"] = np.where(fc.moneda == 2, "USD", "pesos") + " · cliente " + fc.tam
    ac = a.merge(fc[["id_trans", "seg"]], on="id_trans", how="inner")
    ac["tramo"] = pd.cut(ac.dias, [t[0] for t in TRAMOS] + [TRAMOS[-1][1]], right=False, labels=ETIQ)
    filas = []
    for seg, g in list(fc.groupby("seg")) + [("todos", fc)]:
        tot = g.total_usd.sum()
        if tot <= 0:
            continue
        x = ac[ac.id_trans.isin(g.id_trans)] if seg != "todos" else ac
        piv = x.pivot_table(index="medio", columns="tramo", values="usd", aggfunc="sum", observed=False).reindex(columns=ETIQ).fillna(0) / tot
        for medio, fila in piv.iterrows():
            filas.append({"segmento": seg, "medio": medio, "facturado_usd": tot, "facturas": len(g), **fila.to_dict()})
        filas.append({"segmento": seg, "medio": "sin cancelar", "facturado_usd": tot, "facturas": len(g),
                      **{e: 0.0 for e in ETIQ}, "más de 365": max(0.0, 1 - piv.values.sum())})
    return pd.DataFrame(filas)


def dataset_mora(f: pd.DataFrame, a: pd.DataFrame, corte: pd.Timestamp) -> pd.DataFrame:
    """Una fila por factura vencida hace al menos MORA_DIAS a la fecha de corte; objetivo = saldo > 5 % a vto + 30 días.
    Variables sólo con información disponible al emitir la factura (historia del cliente previa a la fecha de la factura)."""
    d = f.copy()
    d["fecha"], d["vence"] = pd.to_datetime(d.fecha), pd.to_datetime(d.vence)
    d = d[d.vence + pd.Timedelta(days=MORA_DIAS) <= corte]
    cobrado = a[(a.dias_vto <= MORA_DIAS) & ~a.medio.isin(["nota de crédito o ajuste"])].groupby("id_trans").usd.sum()
    d["cobrado_a_tiempo"] = d.id_trans.map(cobrado).fillna(0.0)
    d["mora"] = (d.cobrado_a_tiempo < 0.95 * d.total_usd).astype(int)
    d = d.sort_values("fecha")
    # historia del cliente: mora de sus facturas que ya habían vencido + 30 días antes de esta (sin mirar el futuro)
    d["vto_obs"] = d.vence + pd.Timedelta(days=MORA_DIAS)
    hist = []
    for cli, g in d.groupby("cliente", sort=False):
        fe, vo, mo, us = g.fecha.values, g.vto_obs.values, g.mora.values, g.total_usd.values
        orden = np.argsort(vo)
        vo_s, mo_s, us_s = vo[orden], mo[orden], us[orden]
        cm, cu, cn = np.cumsum(mo_s * us_s), np.cumsum(us_s), np.cumsum(np.ones_like(mo_s))
        k = np.searchsorted(vo_s, fe, side="right")
        tasa = np.where(k > 0, cm[np.maximum(k - 1, 0)] / np.maximum(cu[np.maximum(k - 1, 0)], 1e-9), np.nan)
        hist.append(pd.DataFrame({"tasa_mora_previa": tasa, "facturas_previas": np.where(k > 0, cn[np.maximum(k - 1, 0)], 0)}, index=g.index))
    d = d.join(pd.concat(hist))
    d["plazo_dias"] = (d.vence - d.fecha).dt.days
    d["log_usd"] = np.log1p(d.total_usd)
    d["mes"] = d.fecha.dt.month
    d["dolares"] = (d.moneda == 2).astype(int)
    return d


VARS = ["tasa_mora_previa", "facturas_previas", "plazo_dias", "log_usd", "mes", "dolares", "sucursal"]


def modelo_mora(d: pd.DataFrame, corte_entreno: str, prueba_desde: str, prueba_hasta: str) -> dict:
    import lightgbm as lgb
    from sklearn.metrics import brier_score_loss, roc_auc_score
    tr = d[d.fecha <= corte_entreno]
    te = d[(d.fecha >= prueba_desde) & (d.fecha <= prueba_hasta)]
    m = lgb.LGBMClassifier(n_estimators=400, learning_rate=0.03, num_leaves=31, min_child_samples=50, subsample=0.8, subsample_freq=1,
                           colsample_bytree=0.9, random_state=20261123, verbose=-1)
    m.fit(tr[VARS], tr.mora, categorical_feature=["sucursal"])
    p = m.predict_proba(te[VARS])[:, 1]
    base = te.tasa_mora_previa.fillna(tr.mora.mean()).values                    # referencia: la mora histórica del cliente
    w = te.total_usd.values
    cal = pd.DataFrame({"p": p, "y": te.mora.values, "usd": w}).assign(decil=lambda x: pd.qcut(x.p, 10, labels=False, duplicates="drop"))
    cal = cal.groupby("decil").apply(lambda g: pd.Series({"p_media": g.p.mean(), "mora_real": g.y.mean(), "facturas": len(g),
                                                          "usd_m": g.usd.sum() / 1e6}), include_groups=False).reset_index()
    imp = dict(zip(VARS, m.booster_.feature_importance("gain") / m.booster_.feature_importance("gain").sum()))
    return {"modelo": m, "n_entreno": len(tr), "n_prueba": len(te), "mora_prueba": float(te.mora.mean()),
            "mora_prueba_usd": float((te.mora * w).sum() / w.sum()),
            "auc": float(roc_auc_score(te.mora, p)), "auc_referencia": float(roc_auc_score(te.mora, base)),
            "brier": float(brier_score_loss(te.mora, p)), "brier_referencia": float(brier_score_loss(te.mora, np.clip(base, 0, 1))),
            "calibracion": cal.to_dict("records"), "importancia": imp}


def construir(log=print) -> dict:
    f, a = facturas_aplicadas()
    f["tam"] = segmentos(f).values
    hoy = pd.Timestamp.today().normalize()
    # cohorte con 16 meses o más de observación: facturas de EJ25 (jul-2024 a jun-2025)
    cur = curvas(f, a, "2024-07-01", "2025-06-30")
    cur_ant = curvas(f, a, "2023-07-01", "2024-06-30")
    d = dataset_mora(f, a, hoy)
    M = modelo_mora(d, "2024-06-30", "2024-07-01", "2025-06-30")
    tot = cur[cur.segmento == "todos"].set_index("medio")[ETIQ]
    log(f"  cobros: {len(f):,} facturas, {len(a):,} aplicaciones; EJ25 cancelado por medio: "
        + ", ".join(f"{k} {v:.0%}" for k, v in tot.sum(1).items()))
    log(f"  mora: AUC {M['auc']:.3f} (referencia {M['auc_referencia']:.3f}), Brier {M['brier']:.3f} ({M['brier_referencia']:.3f}); "
        f"mora real {M['mora_prueba']:.1%} de las facturas, {M['mora_prueba_usd']:.1%} del USD")
    return {"facturas": f, "aplicaciones": a, "curvas_ej25": cur, "curvas_ej24": cur_ant, "mora": M}
