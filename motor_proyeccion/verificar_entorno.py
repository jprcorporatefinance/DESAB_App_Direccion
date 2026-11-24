"""Fase 2 · verificación del entorno del motor de proyección.

Comprueba el acelerador y corre cada modelo sobre una serie REAL de DESAB: la facturación mensual en USD de la capa de métricas
(desab_bi, réplica de Clarion), ene-2010 a sep-2026. Se reservan los últimos 12 meses y se mide el error de cada modelo, para
probar que corre y para tener una primera referencia. Esto no es el protocolo: la validación de origen móvil es la Fase 4.

    motor_proyeccion/.venv/Scripts/python.exe -X utf8 motor_proyeccion/verificar_entorno.py
"""
from __future__ import annotations

import json
import os
import pathlib
import time
import traceback

AQUI = pathlib.Path(__file__).parent
os.environ.setdefault("HF_HOME", str(AQUI / "modelos_hf"))
SERIE = pathlib.Path(os.environ.get("DESAB_BI_DATOS", r"C:/Users/j_p_r/jpr/desab-clarion-mcp/desab_bi/datos")) / "predictivo" / "agregados_mensuales.csv"
DISP = os.environ.get("MOTOR_DISPOSITIVO", "cpu")
H = 12

import numpy as np
import pandas as pd


def serie():
    d = pd.read_csv(SERIE, sep=";")
    d = d[["mes", "facturacion_usd"]].dropna()
    # serie completa, tal como está: feb-2013 da −0,83 M USD (notas de crédito mayores que la facturación del mes)
    return d.mes.tolist(), d.facturacion_usd.to_numpy(float)


def metricas(y_tr, y_te, p50, p10=None, p90=None):
    escala = np.mean(np.abs(y_tr[12:] - y_tr[:-12]))                 # MASE: contra el ingenuo estacional dentro de la muestra
    out = {"mase": float(np.mean(np.abs(y_te - p50)) / escala), "wape": float(np.abs(y_te - p50).sum() / np.abs(y_te).sum()),
           "error_total_12m": float(p50.sum() / y_te.sum() - 1)}
    if p10 is not None:
        out["cobertura_p10_p90"] = float(np.mean((y_te >= p10) & (y_te <= p90)))
    return out


def ingenuo(y_tr):
    return y_tr[-12:].copy(), None, None


def holt_winters(y_tr):
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    m = ExponentialSmoothing(y_tr, trend="add", damped_trend=True, seasonal="add", seasonal_periods=12).fit()
    f = m.forecast(H)
    s = np.std(m.resid[-36:])
    return f, f - 1.2816 * s, f + 1.2816 * s


def _tabla(y, meses, origen):
    """Variables conocidas en el origen para pronóstico directo a h meses: mes del año, el mismo mes de hace 12 y 24 meses, nivel de 12 meses."""
    X, Y = [], []
    for t in range(24, len(y)):
        X.append([int(meses[t][5:7]), y[t - 12], y[t - 24], np.mean(y[max(0, t - 12 - 11):t - 11])])
        Y.append(y[t])
    return np.array(X), np.array(Y)


def _futuro(y_tr, meses_te):
    n = len(y_tr)
    ext = np.concatenate([y_tr, np.full(H, np.nan)])
    return np.array([[int(meses_te[k][5:7]), ext[n + k - 12], ext[n + k - 24], np.mean(y_tr[-12:])] for k in range(H)])


def lightgbm(y_tr, meses):
    import lightgbm as lgb
    X, Y = _tabla(y_tr, meses, len(y_tr))
    fx = lambda a: lgb.LGBMRegressor(objective="quantile", alpha=a, n_estimators=300, learning_rate=0.03, num_leaves=8, min_child_samples=8, verbose=-1).fit(X, Y)
    Xf = _futuro(y_tr, meses[len(y_tr):])
    return fx(0.5).predict(Xf), fx(0.1).predict(Xf), fx(0.9).predict(Xf)


def tabpfn2(y_tr, meses):
    from tabpfn import TabPFNRegressor
    X, Y = _tabla(y_tr, meses, len(y_tr))
    m = TabPFNRegressor(device=DISP).fit(X, Y)
    q = m.predict(_futuro(y_tr, meses[len(y_tr):]), output_type="quantiles", quantiles=[0.1, 0.5, 0.9])
    return np.asarray(q[1]), np.asarray(q[0]), np.asarray(q[2])


def chronos2(y_tr, meses):
    from chronos import Chronos2Pipeline
    p = Chronos2Pipeline.from_pretrained("amazon/chronos-2", device_map=DISP)
    df = pd.DataFrame({"id": "facturacion", "timestamp": pd.to_datetime([m + "-01" for m in meses[:len(y_tr)]]), "target": y_tr})
    r = p.predict_df(df, prediction_length=H, quantile_levels=[0.1, 0.5, 0.9], id_column="id", timestamp_column="timestamp", target="target")
    return r["0.5"].to_numpy(float), r["0.1"].to_numpy(float), r["0.9"].to_numpy(float)


def timesfm25(y_tr, meses):
    import timesfm
    m = timesfm.TimesFM_2p5_200M_torch.from_pretrained("google/timesfm-2.5-200m-pytorch")
    m.compile(timesfm.ForecastConfig(max_context=512, max_horizon=128, normalize_inputs=True, use_continuous_quantile_head=True,
                                     force_flip_invariance=True, infer_is_positive=True, fix_quantile_crossing=True))
    punto, cuant = m.forecast(horizon=H, inputs=[y_tr.astype(np.float32)])
    c = np.asarray(cuant)[0]                                          # columnas: media, q10 … q90
    return c[:, 5], c[:, 1], c[:, 9]


def main():
    import torch
    acel = {"torch": torch.__version__, "dispositivo_usado": DISP, "xpu_dispositivos": None, "cuda": torch.cuda.is_available()}
    try:
        acel["xpu_dispositivos"] = torch.xpu.device_count()
    except Exception as e:  # noqa: BLE001
        acel["xpu_dispositivos"] = f"error: {e}"
    meses, y = serie()
    y_tr, y_te = y[:-H], y[-H:]
    res = {"serie": "Facturación mensual en USD (desab_bi, réplica de Clarion)", "desde": meses[0], "hasta": meses[-1],
           "prueba": f"{meses[-H]} a {meses[-1]}", "acelerador": acel, "modelos": {}}
    for nombre, fn in [("escalon0_ingenuo_estacional", lambda: ingenuo(y_tr)), ("escalon1_holt_winters", lambda: holt_winters(y_tr)),
                       ("escalon2_lightgbm", lambda: lightgbm(y_tr, meses)), ("tabpfn2", lambda: tabpfn2(y_tr, meses)),
                       ("escalon4_chronos2", lambda: chronos2(y_tr, meses)), ("escalon4_timesfm25", lambda: timesfm25(y_tr, meses))]:
        t0 = time.time()
        try:
            p50, p10, p90 = fn()
            res["modelos"][nombre] = {"ok": True, "segundos": round(time.time() - t0, 1), **metricas(y_tr, y_te, np.asarray(p50), p10, p90)}
        except Exception as e:  # noqa: BLE001
            res["modelos"][nombre] = {"ok": False, "segundos": round(time.time() - t0, 1), "error": f"{type(e).__name__}: {e}"[:400],
                                      "traza": traceback.format_exc()[-600:]}
        print(nombre, json.dumps(res["modelos"][nombre], ensure_ascii=False)[:300], flush=True)
    (AQUI / "verificacion_entorno.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


if __name__ == "__main__":
    main()
