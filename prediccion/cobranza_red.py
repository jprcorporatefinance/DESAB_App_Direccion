"""Predicción de CUÁNDO se cobra cada factura de clientes (red neuronal contra métodos simples) y backtest fuera de tiempo.

Qué hace
--------
1. Arma la tabla de facturas (FC/ND con importe USD > 0) de `ctacte_movs` y le pega las aplicaciones de
   `cobranzas_aplicadas` (id_dest = id_trans; en las FC/ND el id_trans es único, renglon no hace falta).
2. Fecha de caja de cada aplicación = max(f_cobranza, f_vto_valor): un cheque diferido es caja recién a su vencimiento.
   Si f_vto_valor queda a más de 540 días de f_cobranza se toma como error de carga y vale f_cobranza.
   Son caja: RC (recibos), CEC/CEB (certificados de granos = canje). NO son caja: NC, AC, COM, CMD y el resto
   (notas de crédito, ajustes, compensaciones): bajan la deuda pero no traen dinero.
3. Variable a predecir, con horizonte H = 182 días después del vencimiento (todo lo de la ventana es observable en vto+H):
   * regresión: días entre vencimiento y fecha de caja, ponderados por los USD cobrados en caja dentro de la ventana;
   * clasificación: reparto de la factura en 40 tramos semanales relativos al vencimiento (≤ −92, −91…182 de a 7 días)
     más un tramo «sin caja en la ventana» (NC, compensaciones, impago o cobro a más de 182 días).
   Censura: una factura entra a un entrenamiento sólo si vto + H es anterior a la fecha de corte de ese entrenamiento
   (la etiqueta completa era conocida ese día). Las de prueba que todavía no cumplieron vto + H al 17/10/2026 no se usan
   en el error por factura, pero sí en la proyección semanal (se comparan sólo semanas ya transcurridas).
4. Rasgos sin fuga: historia del cliente estrictamente anterior a la fecha de la factura (merge_asof por cliente):
   atraso medio ponderado (toda la historia y últimos 365 d), % tarde > 30 d, % cobrado en granos, cantidad de cobros y
   facturas, USD comprados, días desde la última compra, antigüedad, saldo abierto y saldo vencido al día de la factura,
   porción cobrada en caja de sus facturas ya cerradas, y el atraso de todo el mercado en los 90 días previos.
5. Partición fuera de tiempo: entrenamiento = emitidas 2012-01-01 … 2025-06-30 con etiqueta conocida al 2025-07-01;
   prueba = emitidas 2025-07-01 … 2026-06-30. Hiperparámetros con validación temporal interna:
   ajuste = etiqueta conocida al 2024-01-01; validación = etiquetas que se conocieron entre 2024-01-01 y 2025-07-01.
6. Modelos: (a) ingenuo «cobra al vencimiento»; (b) atraso promedio histórico del cliente (segmento por plazo si tiene
   < 3 cobros previos); (c) HistGradientBoosting regresor; (d) MLPRegressor; (e) MLPClassifier sobre tramos semanales;
   (f) HistGradientBoosting clasificador sobre los mismos tramos (comparador justo de (e)).
   Para proyectar semanas, los modelos puntuales se reparten con la distribución empírica de sus residuos en validación
   (por eso (a) con reparto es la clásica «curva de cobranza»); también se informa (a) y (b) puntuales, como se hace hoy.
   El monto que se espera cobrar en caja para (a)–(d) = importe × porción en caja previa del cliente (encogida a la media);
   los clasificadores estiman su propio tramo «sin caja».
7. Métricas: MAE en días ponderado por USD (por factura), WAPE/MAPE semanal y WAPE a 13 semanas de la cobranza de las
   facturas de prueba, sesgo, separado granos/canje vs no granos, y cuantiles P10/P50/P90 de los errores para el Monte Carlo.

Cómo correrlo
-------------
    cd C:\\Users\\j_p_r\\jpr\\DESAB_plataforma
    set PYTHONIOENCODING=utf-8 && python -X utf8 prediccion\\cobranza_red.py
Variables opcionales: DESAB_COB_RAPIDO=1 (submuestra para probar), DESAB_COB_RAW=<carpeta de los csv.gz>.
Lee los datos en sólo lectura y escribe `datos/prediccion/cobranza_backtest.json`. Tarda ~15–40 min (16 núcleos).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.neural_network import MLPClassifier, MLPRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

warnings.filterwarnings("ignore")

RAIZ = Path(__file__).resolve().parent.parent
CARPETA_RAW = Path(os.environ.get("DESAB_COB_RAW", r"C:\Users\j_p_r\jpr\desab-clarion-mcp\desab_bi\datos\raw\costo"))
SALIDA = RAIZ / "datos" / "prediccion" / "cobranza_backtest.json"
RAPIDO = os.environ.get("DESAB_COB_RAPIDO") == "1"
SEMILLA = 7

H = 182                                   # ventana de observación después del vencimiento (días)
TIPOS_CAJA = {"RC", "CEC", "CEB"}
TIPOS_GRANOS = {"CEC", "CEB"}
INICIO_MODELO = pd.Timestamp("2012-01-01")
CORTE_AJUSTE = pd.Timestamp("2024-01-01")
CORTE_TRAIN = pd.Timestamp("2025-07-01")
FIN_PRUEBA = pd.Timestamp("2026-06-30")
FECHA_DATOS = pd.Timestamp("2026-10-18")  # los datos llegan al 17/10/2026
ULTIMA_SEMANA = pd.Timestamp("2026-10-05")  # lunes de la última semana completa (5–11/10/2026)
BORDE_IZQ = -91
N_TRAMOS = 40                              # 0: ≤ −92 d; 1..39: semanas −91…182; 40: sin caja en la ventana
TRAMO_SIN_CAJA = N_TRAMOS


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ------------------------------------------------------------------ carga
def cargar():
    m = pd.read_csv(CARPETA_RAW / "ctacte_movs.csv.gz", sep=";",
                    usecols=["id_trans", "f_mov", "f_vto", "tipo", "id_cliente", "imp_usd"])
    fac = m[m.tipo.isin(["FC", "ND"]) & (m.imp_usd > 0)].copy()
    del m
    fac["f_mov"] = pd.to_datetime(fac.f_mov)
    fac["f_vto"] = pd.to_datetime(fac.f_vto, errors="coerce")
    fac.loc[fac.f_vto > pd.Timestamp("2100-01-01"), "f_vto"] = pd.NaT
    fac["plazo"] = (fac.f_vto - fac.f_mov).dt.days
    fac = fac.rename(columns={"imp_usd": "monto"})
    c = pd.read_csv(CARPETA_RAW / "cobranzas_aplicadas.csv.gz", sep=";",
                    usecols=["id_dest", "tipo_dest", "tipo_orig", "usd", "f_cobranza", "f_vto_valor", "es_granos"])
    c = c[c.tipo_dest.isin(["FC", "ND"])].copy()
    c["id_dest"] = c.id_dest.astype("int64")
    c = c[c.id_dest.isin(fac.id_trans)]
    c["f_cobranza"] = pd.to_datetime(c.f_cobranza)
    fv = pd.to_datetime(c.f_vto_valor, errors="coerce")
    d = (fv - c.f_cobranza).dt.days
    c["f_caja"] = c.f_cobranza.where(d.isna() | (d <= 0) | (d > 540), fv)
    c["es_caja"] = c.tipo_orig.isin(TIPOS_CAJA)
    c["es_grano"] = c.tipo_orig.isin(TIPOS_GRANOS) | (c.es_granos == 1)
    c = c.merge(fac[["id_trans", "id_cliente", "f_vto", "f_mov"]], left_on="id_dest", right_on="id_trans", how="left")
    c["atraso"] = (c.f_caja - c.f_vto).dt.days
    return fac, c.drop(columns=["tipo_dest", "f_vto_valor", "es_granos", "id_trans"])


def tramo(d):
    return (np.clip(np.floor((np.asarray(d, float) - BORDE_IZQ) / 7), -1, N_TRAMOS - 2) + 1).astype(int)


def etiquetas(fac, ap):
    """Etiquetas por factura dentro de la ventana [.., vto+H]."""
    caja = ap[ap.es_caja & ap.atraso.notna() & (ap.atraso <= H)].copy()
    caja["atr_c"] = caja.atraso.clip(-182, H)
    caja["pond"] = caja.usd * caja.atr_c
    caja["usd_gr"] = caja.usd * caja.es_grano
    g = caja.groupby("id_dest").agg(caja_win=("usd", "sum"), pond=("pond", "sum"), caja_gr=("usd_gr", "sum"))
    fac = fac.merge(g, left_on="id_trans", right_index=True, how="left")
    fac[["caja_win", "pond", "caja_gr"]] = fac[["caja_win", "pond", "caja_gr"]].fillna(0)
    fac["caja_win"] = np.minimum(fac.caja_win, fac.monto * 1.0001)
    fac["atraso_y"] = np.where(fac.caja_win > 0, fac.pond / fac.caja_win.where(fac.caja_win > 0), np.nan)
    fac["pct_granos_real"] = np.where(fac.caja_win > 0, fac.caja_gr / fac.caja_win.where(fac.caja_win > 0), np.nan)
    fac["conocida_en"] = fac.f_vto + pd.Timedelta(days=H + 1)
    caja["tramo"] = tramo(caja.atraso)
    reparto = caja.groupby(["id_dest", "tramo"]).usd.sum().reset_index()
    # aplicaciones de caja de todas las facturas (incluye fuera de la ventana), para la serie real
    return fac.drop(columns=["pond", "caja_gr"]), reparto


# ------------------------------------------------------------------ rasgos sin fuga
def _asof(base, ev, tcol, cols, by="id_cliente", desfase_dias=0):
    """Suma acumulada de `cols` de los eventos del cliente con fecha estrictamente anterior a base.f_mov − desfase."""
    ev = ev.sort_values(tcol, kind="stable").reset_index(drop=True)
    acum = ev[[by, tcol]].copy()
    for col in cols:
        acum[col] = ev.groupby(by)[col].cumsum()
    acum = acum.rename(columns={tcol: "_t"})
    b = base[["_i", by, "f_mov"]].copy()
    b["_t"] = b.f_mov - pd.Timedelta(days=desfase_dias)
    b = b.sort_values("_t")
    r = pd.merge_asof(b, acum, on="_t", by=by, allow_exact_matches=False, direction="backward")
    return r.set_index("_i")[cols].reindex(base._i).fillna(0).to_numpy()


def rasgos(fac, ap):
    log("rasgos: historia de cobros, compras, saldos")
    f = fac.reset_index(drop=True).copy()
    f["_i"] = np.arange(len(f))
    ev = ap[ap.es_caja & ap.atraso.notna()].copy()
    ev["atr"] = ev.atraso.clip(-182, 365)
    ev["n"] = 1.0
    ev["u"] = ev.usd
    ev["ua"] = ev.usd * ev.atr
    ev["ut"] = ev.usd * (ev.atr > 30)
    ev["ug"] = ev.usd * ev.es_grano
    cols = ["n", "u", "ua", "ut", "ug"]
    A = _asof(f, ev, "f_cobranza", cols)
    B = _asof(f, ev, "f_cobranza", cols, desfase_dias=365)
    n, u, ua, ut, ug = A.T
    u365 = A[:, 1] - B[:, 1]
    ua365 = A[:, 2] - B[:, 2]
    f["cli_n_cobros"] = n
    f["cli_atraso_prom"] = np.where(u > 0, ua / np.where(u > 0, u, 1), np.nan)
    f["cli_atraso_365"] = np.where(u365 > 1, ua365 / np.where(u365 > 1, u365, 1), np.nan)
    f["cli_pct_tarde30"] = np.where(u > 0, ut / np.where(u > 0, u, 1), np.nan)
    f["cli_pct_granos"] = np.where(u > 0, ug / np.where(u > 0, u, 1), np.nan)
    # compras previas
    fv = f[["id_cliente", "f_mov", "monto"]].copy()
    fv["n"] = 1.0
    fv["t_ult"] = (fv.f_mov - pd.Timestamp("2000-01-01")).dt.days.astype(float)
    C = _asof(f, fv.assign(fm=fv.f_mov), "fm", ["n", "monto"])
    f["cli_n_facturas"] = C[:, 0]
    f["cli_usd_comprado"] = C[:, 1]
    ult = fv.sort_values("f_mov").rename(columns={"f_mov": "_t"})[["id_cliente", "_t"]].assign(f_ult=lambda d: d._t)
    b = f[["_i", "id_cliente", "f_mov"]].rename(columns={"f_mov": "_t"}).sort_values("_t")
    r = pd.merge_asof(b, ult, on="_t", by="id_cliente", allow_exact_matches=False).set_index("_i").reindex(f._i)
    f["dias_ult_compra"] = (f.f_mov.values - r.f_ult.values) / np.timedelta64(1, "D")
    pri = fv.groupby("id_cliente").f_mov.min()
    f["antig_dias"] = (f.f_mov - f.id_cliente.map(pri)).dt.days
    f["n_fact_mismo_dia"] = f.groupby(["id_cliente", "f_mov"]).monto.transform("size")
    # saldo abierto (+monto en emisión, −aplicación en su fecha) y saldo vencido (+monto al vencer, −aplicación en max(fecha, vto))
    todas = ap[["id_cliente", "usd", "f_cobranza", "f_vto"]].dropna(subset=["f_cobranza"])
    e1 = pd.concat([fv[["id_cliente", "f_mov"]].assign(s=fv.monto).rename(columns={"f_mov": "t"}),
                    todas[["id_cliente"]].assign(t=todas.f_cobranza, s=-todas.usd)])
    f["saldo_abierto"] = _asof(f, e1, "t", ["s"])[:, 0]
    fvv = fac.dropna(subset=["f_vto"])
    tv = todas.dropna(subset=["f_vto"])
    e2 = pd.concat([fvv[["id_cliente"]].assign(t=fvv.f_vto, s=fvv.monto),
                    tv[["id_cliente"]].assign(t=tv[["f_cobranza", "f_vto"]].max(axis=1), s=-tv.usd)])
    f["saldo_vencido"] = _asof(f, e2, "t", ["s"])[:, 0]
    # resultado de sus facturas ya cerradas (vto + H anterior a la factura)
    cer = f[["id_cliente", "conocida_en", "monto", "caja_win"]].dropna(subset=["conocida_en"])
    D = _asof(f, cer, "conocida_en", ["monto", "caja_win"])
    f["cli_monto_cerrado"] = D[:, 0]
    f["cli_caja_cerrada"] = D[:, 1]
    # mercado: atraso ponderado de todos los cobros de los 90 días previos
    dia = ev.groupby(ev.f_cobranza.dt.normalize())[["u", "ua", "ug"]].sum().asfreq("D", fill_value=0)
    rol = dia.rolling(90, min_periods=1).sum().shift(1)
    idx = f.f_mov.dt.normalize()
    f["mkt_atraso_90"] = (rol.ua / rol.u).reindex(idx).to_numpy()
    f["mkt_pct_granos_90"] = (rol.ug / rol.u).reindex(idx).to_numpy()
    # calendario y transformaciones
    f["log_monto"] = np.log1p(f.monto)
    f["es_nd"] = (f.tipo == "ND").astype(int)
    f["mes_emision"] = f.f_mov.dt.month
    f["mes_vto"] = f.f_vto.dt.month
    f["dia_sem_vto"] = f.f_vto.dt.dayofweek
    f["a_cosecha"] = ((f.plazo >= 120) & f.mes_vto.isin([4, 5, 6, 7, 12, 1])).astype(int)
    f["log_cli_n_cobros"] = np.log1p(f.cli_n_cobros)
    f["log_cli_n_facturas"] = np.log1p(f.cli_n_facturas)
    f["log_cli_usd"] = np.log1p(f.cli_usd_comprado)
    f["slog_saldo_abierto"] = np.sign(f.saldo_abierto) * np.log1p(np.abs(f.saldo_abierto))
    f["slog_saldo_vencido"] = np.sign(f.saldo_vencido) * np.log1p(np.abs(f.saldo_vencido))
    f["vencido_sobre_abierto"] = (f.saldo_vencido / f.saldo_abierto.where(f.saldo_abierto > 100)).clip(-2, 2)
    f["monto_sobre_compras"] = (f.monto / (f.cli_usd_comprado + 1)).clip(0, 10)
    f["dias_ult_compra"] = f.dias_ult_compra.clip(0, 3650)
    f["cli_pct_caja_cerrada"] = (f.cli_caja_cerrada / f.cli_monto_cerrado.where(f.cli_monto_cerrado > 0)).clip(0, 1.2)
    return f


NUM = ["log_monto", "plazo", "es_nd", "a_cosecha", "n_fact_mismo_dia", "log_cli_n_cobros", "cli_atraso_prom",
       "cli_atraso_365", "cli_pct_tarde30", "cli_pct_granos", "log_cli_n_facturas", "log_cli_usd", "dias_ult_compra",
       "antig_dias", "slog_saldo_abierto", "slog_saldo_vencido", "vencido_sobre_abierto", "monto_sobre_compras",
       "cli_pct_caja_cerrada", "mkt_atraso_90", "mkt_pct_granos_90"]
CAT = ["mes_emision", "mes_vto", "dia_sem_vto"]
RASGOS = NUM + CAT


def prepro():
    num = Pipeline([("imp", SimpleImputer(strategy="median", add_indicator=True)), ("esc", StandardScaler())])
    cat = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    return ColumnTransformer([("num", num, NUM), ("cat", cat, CAT)])


def hgb_reg(**kw):
    return HistGradientBoostingRegressor(categorical_features=[RASGOS.index(c) for c in CAT], max_iter=600,
                                         early_stopping=True, validation_fraction=0.1, n_iter_no_change=30,
                                         random_state=SEMILLA, **kw)


# ------------------------------------------------------------------ utilidades de métricas
def cuantil_pond(x, w, qs):
    x = np.asarray(x, float)
    w = np.asarray(w, float)
    o = np.argsort(x)
    x, w = x[o], w[o]
    cw = np.cumsum(w) / w.sum()
    return np.interp(qs, cw - w / w.sum() / 2, x)


def mae_pond(y, p, w):
    return float(np.sum(w * np.abs(y - p)) / np.sum(w))


def lunes(fechas):
    f = pd.to_datetime(fechas)
    return (f - pd.to_timedelta(f.dt.dayofweek, unit="D")).dt.normalize()


def semanal(fechas, usd, semanas):
    s = pd.Series(np.asarray(usd, float)).groupby(lunes(pd.Series(fechas)).values).sum()
    return s.reindex(semanas, fill_value=0.0)


def metricas_semana(real, pred):
    real, pred = np.asarray(real, float), np.asarray(pred, float)
    err = pred - real
    r13 = pd.Series(real).rolling(13).sum().dropna().to_numpy()
    p13 = pd.Series(pred).rolling(13).sum().dropna().to_numpy()
    nb = len(real) // 13
    rb = real[: nb * 13].reshape(nb, 13).sum(1)
    pb = pred[: nb * 13].reshape(nb, 13).sum(1)
    ok = real > 0.02 * real.mean()
    pe = err[ok] / real[ok]
    pe13 = (p13 - r13) / r13
    return {
        "wape_semanal": float(np.abs(err).sum() / real.sum()),
        "mape_semanal": float(np.mean(np.abs(pe))),
        "sesgo_total": float(pred.sum() / real.sum() - 1),
        "wape_13s_movil": float(np.abs(p13 - r13).sum() / r13.sum()),
        "wape_13s_bloques": float(np.abs(pb - rb).sum() / rb.sum()),
        "error_pct_semanal_p10_p50_p90": [float(v) for v in np.quantile(pe, [.1, .5, .9])],
        "error_pct_13s_p10_p50_p90": [float(v) for v in np.quantile(pe13, [.1, .5, .9])],
    }


# ------------------------------------------------------------------ modelos
def regla_cliente(df, seg):
    banda = pd.cut(df.plazo, [-1e9, 0, 30, 90, 180, 1e9], labels=False)
    p = df.cli_atraso_prom.where(df.cli_n_cobros >= 3)
    return p.fillna(banda.map(seg)).fillna(np.nanmean(list(seg.values()))).to_numpy()


def segmentos(df):
    banda = pd.cut(df.plazo, [-1e9, 0, 30, 90, 180, 1e9], labels=False)
    return {k: float(np.average(g.atraso_y, weights=g.caja_win)) for k, g in df.assign(b=banda).groupby("b")}


def peso(w, tope):
    return np.minimum(np.asarray(w, float), tope)


def expandir(df, reparto, tope):
    """Filas (factura, tramo) con peso = USD del tramo; el tramo 40 lleva lo que no entró en caja en la ventana."""
    r = reparto[reparto.id_dest.isin(df.id_trans)]
    resto = df[["id_trans", "monto", "caja_win"]].assign(usd=lambda d: (d.monto - d.caja_win).clip(lower=0))
    resto = resto[resto.usd > 0.01].rename(columns={"id_trans": "id_dest"})[["id_dest", "usd"]].assign(tramo=TRAMO_SIN_CAJA)
    x = pd.concat([r, resto], ignore_index=True)
    monto = df.set_index("id_trans").monto
    escala = np.minimum(1.0, tope / x.id_dest.map(monto).to_numpy())
    pos = pd.Series(np.arange(len(df)), index=df.id_trans.to_numpy())
    return pos.reindex(x.id_dest).to_numpy(), x.tramo.to_numpy(), x.usd.to_numpy() * escala


def logloss_pond(P, df, reparto):
    fila, y, w = expandir(df, reparto, np.inf)
    return float(-np.sum(w * np.log(np.clip(P[fila, y], 1e-9, 1))) / w.sum())


def punto_desde_proba(P, dias_tramo):
    """Mediana de la distribución condicional a cobrar en caja (minimiza el error absoluto)."""
    q = P[:, :N_TRAMOS]
    q = q / np.clip(q.sum(1, keepdims=True), 1e-12, None)
    cq = np.cumsum(q, 1)
    k = (cq < 0.5).sum(1)
    return dias_tramo[np.clip(k, 0, N_TRAMOS - 1)]


def main():
    t0 = time.time()
    fac, ap = cargar()
    log(f"facturas {len(fac):,}  aplicaciones a FC/ND {len(ap):,}")
    fac, reparto = etiquetas(fac, ap)
    valida = fac.f_vto.notna() & fac.plazo.between(0, 540)
    excl = fac[~valida]
    log(f"excluidas por vencimiento inválido o plazo fuera de 0–540 d: {len(excl):,} ({excl.monto.sum()/1e6:.1f} M USD)")
    f = rasgos(fac[valida], ap)
    f = f[f.f_mov >= INICIO_MODELO].reset_index(drop=True)

    con_caja = f.caja_win > 0
    ajuste = f[(f.conocida_en <= CORTE_AJUSTE)]
    val = f[(f.conocida_en > CORTE_AJUSTE) & (f.conocida_en <= CORTE_TRAIN) & (f.f_mov < CORTE_TRAIN)]
    train = f[(f.f_mov < CORTE_TRAIN) & (f.conocida_en <= CORTE_TRAIN)]
    prueba = f[(f.f_mov >= CORTE_TRAIN) & (f.f_mov <= FIN_PRUEBA)].reset_index(drop=True)
    prueba_obs = prueba[(prueba.conocida_en <= FECHA_DATOS)]
    if RAPIDO:
        ajuste = ajuste.sample(frac=0.25, random_state=1)
        train = train.sample(frac=0.25, random_state=1)
    emitidas_train = f[f.f_mov < CORTE_TRAIN]
    log(f"train {len(train):,} ({train.monto.sum()/1e6:.0f} M)  ajuste {len(ajuste):,}  val {len(val):,}  "
        f"prueba {len(prueba):,} ({prueba.monto.sum()/1e6:.0f} M)  prueba observable {len(prueba_obs):,}")

    tope = float(np.quantile(train.monto, 0.99))
    g_caja = float(train.caja_win.sum() / train.monto.sum())
    K = 20000.0

    def porcion_caja(df):  # monto esperado en caja dentro de la ventana, igual para (a)–(d)
        return ((df.cli_caja_cerrada + K * g_caja) / (df.cli_monto_cerrado + K)).clip(0, 1).to_numpy()

    # bin → día representativo (media ponderada en el train)
    ap_tr = ap[ap.es_caja & ap.id_dest.isin(train.id_trans) & (ap.atraso <= H)]
    tab = ap_tr.assign(t=tramo(ap_tr.atraso), a=ap_tr.atraso.clip(-182, H)).groupby("t").apply(
        lambda g: np.average(g.a, weights=g.usd + 1e-9))
    dias_tramo = np.array([tab.get(k, BORDE_IZQ + 7 * (k - 1) + 3) for k in range(N_TRAMOS)], float)

    def XY(df):
        return df[RASGOS].to_numpy(float)

    A_, V_, T_, P_ = ajuste[ajuste.caja_win > 0], val[val.caja_win > 0], train[train.caja_win > 0], prueba
    res = {"modelos": {}, "busqueda": {}}

    # ---------------- búsqueda de hiperparámetros (validación temporal) ----------------
    log("búsqueda HGB regresor")
    mejor_hgb, mejor = None, 1e9
    for loss in ["absolute_error", "squared_error"]:
        for lr in [0.05, 0.1]:
            for hojas in [31, 63]:
                mdl = hgb_reg(loss=loss, learning_rate=lr, max_leaf_nodes=hojas, min_samples_leaf=100)
                mdl.fit(XY(A_), A_.atraso_y, sample_weight=peso(A_.caja_win, tope))
                e = mae_pond(V_.atraso_y, mdl.predict(XY(V_)), V_.caja_win)
                res["busqueda"].setdefault("hgb_regresor", []).append({"loss": loss, "lr": lr, "hojas": hojas, "mae_val": e})
                log(f"  {loss} lr={lr} hojas={hojas}: MAE val {e:.2f}")
                if e < mejor:
                    mejor, mejor_hgb = e, dict(loss=loss, learning_rate=lr, max_leaf_nodes=hojas, min_samples_leaf=100)

    log("búsqueda MLP regresor")
    def mlp_reg(capas, alfa):
        return Pipeline([("pre", prepro()), ("red", MLPRegressor(hidden_layer_sizes=capas, alpha=alfa, batch_size=512,
                                                                 learning_rate_init=1e-3, max_iter=200, early_stopping=True,
                                                                 validation_fraction=0.1, n_iter_no_change=10,
                                                                 random_state=SEMILLA))])
    mejor_mlp, mejor = None, 1e9
    rejilla = [(c, a) for c in [(32,), (64, 32), (128, 64)] for a in [1e-4, 1e-3, 1e-2]]
    for capas, alfa in rejilla:
        mdl = mlp_reg(capas, alfa)
        mdl.fit(A_[RASGOS], A_.atraso_y, red__sample_weight=peso(A_.caja_win, tope))
        e = mae_pond(V_.atraso_y, mdl.predict(V_[RASGOS]), V_.caja_win)
        res["busqueda"].setdefault("mlp_regresor", []).append({"capas": list(capas), "alpha": alfa, "mae_val": e})
        log(f"  capas={capas} alpha={alfa}: MAE val {e:.2f}")
        if e < mejor:
            mejor, mejor_mlp = e, (capas, alfa)

    log("búsqueda MLP clasificador (tramos semanales)")
    def mlp_clf(capas, alfa):
        return Pipeline([("pre", prepro()), ("red", MLPClassifier(hidden_layer_sizes=capas, alpha=alfa, batch_size=512,
                                                                  learning_rate_init=1e-3, max_iter=100, early_stopping=True,
                                                                  validation_fraction=0.1, n_iter_no_change=8,
                                                                  random_state=SEMILLA))])

    def fit_clf_pipe(mdl, df, paso):
        fila, y, w = expandir(df, reparto, tope)
        Xr = df[RASGOS].iloc[fila]
        mdl.fit(Xr, y, **{f"{paso}__sample_weight": w})
        return mdl

    def proba_pipe(mdl, df, paso):
        p = mdl.predict_proba(df[RASGOS])
        out = np.zeros((len(df), N_TRAMOS + 1))
        out[:, mdl.named_steps[paso].classes_.astype(int)] = p
        return out

    mejor_clf, mejor = None, 1e9
    for capas, alfa in [((64, 32), 1e-3), ((128, 64), 1e-3), ((128, 64), 1e-2)]:
        mdl = fit_clf_pipe(mlp_clf(capas, alfa), ajuste, "red")
        e = logloss_pond(proba_pipe(mdl, val, "red"), val.reset_index(drop=True), reparto)
        res["busqueda"].setdefault("mlp_clasificador", []).append({"capas": list(capas), "alpha": alfa, "logloss_val": e})
        log(f"  capas={capas} alpha={alfa}: logloss val {e:.4f}")
        if e < mejor:
            mejor, mejor_clf = e, (capas, alfa)

    def hgb_clf():
        return Pipeline([("id", "passthrough"), ("arb", HistGradientBoostingClassifier(
            categorical_features=[RASGOS.index(c) for c in CAT], learning_rate=0.1, max_leaf_nodes=31,
            min_samples_leaf=200, max_iter=150, early_stopping=True, validation_fraction=0.1, n_iter_no_change=10,
            random_state=SEMILLA))])

    # ---------------- residuos en validación (para repartir los modelos puntuales) ----------------
    log("residuos en validación")
    seg_aj = segmentos(A_)
    ap_val = ap[ap.es_caja & ap.id_dest.isin(V_.id_trans) & (ap.atraso <= H)][["id_dest", "atraso", "usd"]]
    ap_val = ap_val.assign(atraso=ap_val.atraso.clip(-182, H))

    def nucleo_residuos(pred_val):
        pv = pd.Series(pred_val, index=V_.id_trans.to_numpy())
        r = ap_val.atraso.to_numpy() - pv.reindex(ap_val.id_dest).to_numpy()
        w = peso(ap_val.usd, tope)
        return cuantil_pond(r, w, (np.arange(50) + 0.5) / 50)

    hgb_aj = hgb_reg(**mejor_hgb).fit(XY(A_), A_.atraso_y, sample_weight=peso(A_.caja_win, tope))
    mlp_aj = mlp_reg(*mejor_mlp).fit(A_[RASGOS], A_.atraso_y, red__sample_weight=peso(A_.caja_win, tope))
    nucleos = {
        "a_ingenuo": nucleo_residuos(np.zeros(len(V_))),
        "b_promedio_cliente": nucleo_residuos(regla_cliente(V_, seg_aj)),
        "c_hgb_regresor": nucleo_residuos(hgb_aj.predict(XY(V_))),
        "d_red_mlp_regresor": nucleo_residuos(mlp_aj.predict(V_[RASGOS])),
    }

    # ---------------- ajuste final y predicción en prueba ----------------
    log("ajuste final sobre todo el entrenamiento")
    seg = segmentos(T_)
    hgb = hgb_reg(**mejor_hgb).fit(XY(T_), T_.atraso_y, sample_weight=peso(T_.caja_win, tope))
    mlp = mlp_reg(*mejor_mlp).fit(T_[RASGOS], T_.atraso_y, red__sample_weight=peso(T_.caja_win, tope))
    log("clasificador MLP final")
    clf_mlp = fit_clf_pipe(mlp_clf(*mejor_clf), train.reset_index(drop=True), "red")
    log("clasificador HGB final")
    clf_hgb = fit_clf_pipe(hgb_clf(), train.reset_index(drop=True), "arb")

    pred_punto = {
        "a_ingenuo": np.zeros(len(P_)),
        "b_promedio_cliente": regla_cliente(P_, seg),
        "c_hgb_regresor": hgb.predict(XY(P_)),
        "d_red_mlp_regresor": mlp.predict(P_[RASGOS]),
    }
    proba = {"e_red_mlp_clasificador": proba_pipe(clf_mlp, P_, "red"),
             "f_hgb_clasificador": proba_pipe(clf_hgb, P_, "arb")}
    for k, Pm in proba.items():
        pred_punto[k] = punto_desde_proba(Pm, dias_tramo)
    res["logloss_prueba_obs"] = {k: logloss_pond(proba[k][P_.conocida_en.le(FECHA_DATOS).to_numpy()],
                                                 P_[P_.conocida_en <= FECHA_DATOS].reset_index(drop=True), reparto)
                                 for k in proba}

    # ---------------- error por factura (prueba observable) ----------------
    obs = (P_.conocida_en <= FECHA_DATOS).to_numpy() & (P_.caja_win > 0).to_numpy()
    po = P_[obs]
    gr = (po.pct_granos_real >= 0.5).to_numpy()
    for k, p in pred_punto.items():
        e = p[obs] - po.atraso_y.to_numpy()
        w = po.caja_win.to_numpy()
        res["modelos"].setdefault(k, {})["por_factura"] = {
            "mae_dias_pond_usd": mae_pond(po.atraso_y.to_numpy(), p[obs], w),
            "mae_dias_granos": mae_pond(po.atraso_y.to_numpy()[gr], p[obs][gr], w[gr]),
            "mae_dias_no_granos": mae_pond(po.atraso_y.to_numpy()[~gr], p[obs][~gr], w[~gr]),
            "sesgo_dias_pond": float(np.average(e, weights=w)),
            "error_dias_p10_p50_p90": [float(v) for v in cuantil_pond(e, w, [.1, .5, .9])],
        }

    # ---------------- proyección semanal ----------------
    log("proyección semanal")
    semanas = pd.date_range(lunes(pd.Series([CORTE_TRAIN])).iloc[0], ULTIMA_SEMANA, freq="7D")
    apP = ap[ap.es_caja & ap.id_dest.isin(P_.id_trans) & (ap.atraso <= H)]
    gr_fac = np.where(P_.caja_win > 0, P_.pct_granos_real >= 0.5, P_.cli_pct_granos.fillna(0) >= 0.5)
    grupos = {"total": np.ones(len(P_), bool), "granos": gr_fac, "no_granos": ~gr_fac}
    ids_gr = {g: set(P_.id_trans[m]) for g, m in grupos.items()}
    real = {g: semanal(apP.f_caja[apP.id_dest.isin(ids_gr[g])], apP.usd[apP.id_dest.isin(ids_gr[g])], semanas)
            for g in grupos}
    real_total_todo = semanal(ap[ap.es_caja & ap.id_dest.isin(P_.id_trans)].f_caja,
                              ap[ap.es_caja & ap.id_dest.isin(P_.id_trans)].usd, semanas)
    vto = P_.f_vto.to_numpy()
    s_caja = porcion_caja(P_)
    monto = P_.monto.to_numpy()

    def serie_puntual(pred, montos, mask, nucleo=None):
        if nucleo is None:
            fechas = vto[mask] + (np.round(pred[mask]).astype(int) * np.timedelta64(1, "D"))
            return semanal(fechas, montos[mask], semanas)
        off = np.clip(np.round(pred[mask][:, None] + nucleo[None, :]), -182, H).astype(int)
        fechas = (vto[mask][:, None] + off * np.timedelta64(1, "D")).ravel()
        return semanal(fechas, np.repeat(montos[mask] / len(nucleo), len(nucleo)), semanas)

    def serie_proba(Pm, mask):
        off = np.round(dias_tramo).astype(int)
        fechas = (vto[mask][:, None] + off[None, :] * np.timedelta64(1, "D")).ravel()
        return semanal(fechas, (Pm[mask, :N_TRAMOS] * monto[mask][:, None]).ravel(), semanas)

    series = {"semanas": [d.strftime("%Y-%m-%d") for d in semanas],
              "real": {g: [round(v, 2) for v in real[g]] for g in grupos},
              "real_incluye_caja_fuera_de_ventana": [round(v, 2) for v in real_total_todo]}
    variantes = {}
    for k in pred_punto:
        for g, mk in grupos.items():
            if k in proba:
                s = serie_proba(proba[k], mk)
                variantes.setdefault(k, {})[g] = s
            else:
                variantes.setdefault(k, {})[g] = serie_puntual(pred_punto[k], monto * s_caja, mk, nucleos[k])
    for k in ["a_ingenuo", "b_promedio_cliente"]:
        for g, mk in grupos.items():
            variantes.setdefault(k + "_puntual_sin_reparto", {})[g] = serie_puntual(pred_punto[k], monto * s_caja, mk)
    series["predicha"] = {k: {g: [round(v, 2) for v in s] for g, s in d.items()} for k, d in variantes.items()}
    for k, d in variantes.items():
        res["modelos"].setdefault(k, {})["semanal"] = {g: metricas_semana(real[g], d[g]) for g in grupos}

    # variante «sólo calendario»: facturas observables con el monto real cobrado en caja (aísla el error de fecha)
    mo = (P_.conocida_en <= FECHA_DATOS).to_numpy()
    caja_real = P_.caja_win.to_numpy()
    ids_o = set(P_.id_trans[mo])
    real_o = semanal(apP.f_caja[apP.id_dest.isin(ids_o)], apP.usd[apP.id_dest.isin(ids_o)], semanas)
    for k in pred_punto:
        if k in proba:
            Pm = proba[k].copy()
            q = Pm[:, :N_TRAMOS] / np.clip(Pm[:, :N_TRAMOS].sum(1, keepdims=True), 1e-12, None)
            fechas = (vto[mo][:, None] + np.round(dias_tramo).astype(int)[None, :] * np.timedelta64(1, "D")).ravel()
            s = semanal(fechas, (q[mo] * caja_real[mo][:, None]).ravel(), semanas)
        else:
            s = serie_puntual(pred_punto[k], caja_real, mo, nucleos[k])
        res["modelos"][k]["semanal_solo_calendario"] = metricas_semana(real_o, s)
    for k in ["a_ingenuo", "b_promedio_cliente"]:
        res["modelos"][k + "_puntual_sin_reparto"]["semanal_solo_calendario"] = metricas_semana(
            real_o, serie_puntual(pred_punto[k], caja_real, mo))

    # ---------------- qué explica el atraso ----------------
    log("importancia de rasgos (permutación, en validación)")
    pi = permutation_importance(hgb_aj, XY(V_), V_.atraso_y.to_numpy(), sample_weight=peso(V_.caja_win, tope),
                                scoring="neg_mean_absolute_error", n_repeats=3, random_state=SEMILLA, n_jobs=4)
    imp = sorted(zip(RASGOS, pi.importances_mean), key=lambda t: -t[1])
    descr = {}
    T2 = T_.assign(banda=pd.cut(T_.plazo, [-1, 0, 30, 90, 180, 540], labels=["contado", "1-30", "31-90", "91-180", "181-540"]),
                   granos=(T_.pct_granos_real >= 0.5), hist=pd.qcut(T_.cli_atraso_prom.rank(method="first"), 5, labels=False),
                   vencido=(T_.saldo_vencido > 1000))
    for col in ["banda", "granos", "mes_vto", "hist", "vencido"]:
        descr[col] = {str(k): {"atraso_pond": float(np.average(g.atraso_y, weights=g.caja_win)), "usd_M": float(g.caja_win.sum() / 1e6),
                               "n": int(len(g))} for k, g in T2.groupby(col, observed=True)}
    por_anio = {str(y): float(np.average(g.atraso_y, weights=g.caja_win)) for y, g in
                f[con_caja & (f.conocida_en <= FECHA_DATOS)].groupby(f.f_vto.dt.year)}

    # ---------------- ganador y salida ----------------
    tabla = {k: {"mae_dias": v.get("por_factura", {}).get("mae_dias_pond_usd"),
                 "wape_semanal": v["semanal"]["total"]["wape_semanal"],
                 "wape_13s": v["semanal"]["total"]["wape_13s_movil"]} for k, v in res["modelos"].items()}
    ganador_sem = min(tabla, key=lambda k: tabla[k]["wape_semanal"])
    ganador_dias = min((k for k in tabla if tabla[k]["mae_dias"] is not None), key=lambda k: tabla[k]["mae_dias"])
    salida = {
        "generado": dt.datetime.now().isoformat(timespec="seconds"),
        "script": "prediccion/cobranza_red.py",
        "definiciones": {
            "fecha_caja": "max(f_cobranza, f_vto_valor); si f_vto_valor supera f_cobranza en más de 540 d se toma f_cobranza (error de carga)",
            "tipos_caja": sorted(TIPOS_CAJA), "tipos_granos": sorted(TIPOS_GRANOS),
            "no_caja": "NC, AC, COM, CMD y otros: bajan la deuda sin traer dinero; van al tramo 'sin caja en la ventana'",
            "ventana_dias_post_vto": H,
            "objetivo_regresion": "días vto→caja ponderados por USD cobrados en caja dentro de la ventana (recortado a −182…182)",
            "objetivo_clasificacion": "reparto del importe en 40 tramos semanales relativos al vto + tramo sin caja",
            "censura": "una factura entra a un entrenamiento sólo si vto+H+1 ≤ corte; en prueba, el error por factura usa sólo las observables al 18/10/2026",
            "granos": "factura con ≥ 50 % de su caja en certificados de granos (CEC/CEB); las de prueba sin caja aún, por la historia del cliente",
            "monto_esperado_a_d": "importe × porción en caja de las facturas cerradas del cliente, encogida a la media del train (K = 20.000 USD)",
            "semanas": "lunes a domingo; se comparan sólo semanas completas transcurridas (30/06/2025 a 11/10/2026)",
        },
        "periodos": {
            "train": {"emision": [str(train.f_mov.min().date()), str(train.f_mov.max().date())], "etiqueta_conocida_al": str(CORTE_TRAIN.date()),
                      "n_facturas": int(len(train)), "usd_M": float(train.monto.sum() / 1e6),
                      "n_con_caja": int(len(T_)), "usd_caja_M": float(T_.caja_win.sum() / 1e6),
                      "emitidas_hasta_corte_excluidas_por_censura": int(len(emitidas_train) - len(train)),
                      "usd_excluidas_por_censura_M": float((emitidas_train.monto.sum() - train.monto.sum()) / 1e6)},
            "ajuste_busqueda": {"n": int(len(A_)), "etiqueta_conocida_al": str(CORTE_AJUSTE.date())},
            "validacion_busqueda": {"n": int(len(V_)), "usd_caja_M": float(V_.caja_win.sum() / 1e6)},
            "prueba": {"emision": [str(CORTE_TRAIN.date()), str(FIN_PRUEBA.date())], "n_facturas": int(len(P_)),
                       "usd_M": float(P_.monto.sum() / 1e6),
                       "observables_n": int(obs.sum()), "observables_usd_caja_M": float(po.caja_win.sum() / 1e6),
                       "observables_granos_n": int(gr.sum()), "observables_granos_usd_caja_M": float(po.caja_win[gr].sum() / 1e6)},
            "excluidas_vto_invalido_n": int(len(excl)), "excluidas_vto_invalido_usd_M": float(excl.monto.sum() / 1e6),
        },
        "hiperparametros": {"hgb_regresor": mejor_hgb, "mlp_regresor": {"capas": list(mejor_mlp[0]), "alpha": mejor_mlp[1]},
                            "mlp_clasificador": {"capas": list(mejor_clf[0]), "alpha": mejor_clf[1]}, "busqueda": res["busqueda"]},
        "modelos": res["modelos"],
        "logloss_prueba_observable": res["logloss_prueba_obs"],
        "tabla_resumen": tabla,
        "ganador": {"proyeccion_semanal": ganador_sem, "dias_por_factura": ganador_dias},
        "nucleo_residuos_validacion_dias": {k: [round(float(v), 1) for v in n] for k, n in nucleos.items()},
        "dias_por_tramo": [round(float(v), 1) for v in dias_tramo],
        "explicacion": {"importancia_permutacion_hgb_val": [[k, float(v)] for k, v in imp],
                        "atraso_pond_train_por": descr, "atraso_pond_por_anio_vto": por_anio,
                        "porcion_caja_en_ventana_train": g_caja},
        "series_semanales": series,
        "tiempo_seg": round(time.time() - t0),
    }
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(salida, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    log("listo:", SALIDA)
    for k, v in tabla.items():
        print(f"  {k:42s} MAE días {v['mae_dias'] if v['mae_dias'] is None else round(v['mae_dias'],2)!s:>7}  "
              f"WAPE sem {v['wape_semanal']:.3f}  WAPE 13s {v['wape_13s']:.3f}")
    print("ganador semanal:", ganador_sem, " ganador días:", ganador_dias)


if __name__ == "__main__":
    sys.exit(main())
