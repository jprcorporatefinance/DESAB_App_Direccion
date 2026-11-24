"""Fase 4 · protocolo de escalones sobre la jerarquía de ventas (series.py), con validación de origen móvil.

Escalones (cada uno se valida contra el anterior; reglas del protocolo 3.2 de desab_bi, que ya está congelado):
    0  ingenuo estacional (el mismo mes del año anterior)                     · piso que hay que superar
    1  suavizado exponencial con tendencia amortiguada y estacionalidad (ETS) · línea base estacional
    2  LightGBM global sobre el panel, pronóstico directo a 1–12 meses        · cuantiles con pérdida pinball
    3  red neuronal profunda global (perceptrón multicapa, PyTorch)           · cuantiles con pérdida pinball
    4  modelos fundacionales sin entrenamiento: Chronos-2 (con y sin covariables) y TimesFM 2.5
    E  ensamble por promedio de cuantiles de los escalones 2 y 4

Todos los modelos devuelven los nueve deciles (p10 … p90) de cada nodo y mes: con esos deciles se mide la cobertura y se sortea el Monte Carlo.
Validación: 5 orígenes, 12 meses de prueba, cada origen 6 meses después del anterior; el último termina en el último mes cerrado.
Métricas: MASE (escala = error medio del ingenuo estacional dentro de la muestra), WAPE, cobertura real del intervalo p10–p90
(lo correcto es 80 %) y pérdida pinball media de los nueve deciles escalada (aproxima el CRPS).
"""
from __future__ import annotations

import os
import time
import warnings

import numpy as np
import pandas as pd

from . import config as C

os.environ.setdefault("HF_HOME", str(C.AQUI / "modelos_hf"))
warnings.filterwarnings("ignore")

QS = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
H = 12
N_ORIGENES = 5
PASO = 6
SEMILLA = 20261123


def origenes(hasta: str) -> list[str]:
    fin = pd.Period(hasta, "M")
    return [str(fin - H - PASO * (N_ORIGENES - 1 - k)) for k in range(N_ORIGENES)]


def _ordenar(q: np.ndarray) -> np.ndarray:
    """Cuantiles sin cruce (q, h, n): se ordenan sobre el eje de los cuantiles."""
    return np.sort(q, axis=0)


def _escala(y: np.ndarray) -> float:
    d = np.abs(y[12:] - y[:-12])
    e = float(np.mean(d[-60:])) if len(d) else np.nan
    return e if e > 0 else float(np.mean(np.abs(y)) + 1.0)


# ───────────────────────────────────────── escalón 0
def ingenuo(Y: pd.DataFrame, h: int = H, **_) -> np.ndarray:
    out = np.zeros((len(QS), h, Y.shape[1]))
    for j, c in enumerate(Y.columns):
        y = Y[c].to_numpy(float)
        base = np.resize(y[-12:], h)
        r = (y[12:] - y[:-12])[-48:]
        out[:, :, j] = base[None, :] + np.quantile(r, QS)[:, None]
    return _ordenar(out)


# ───────────────────────────────────────── escalón 1
def ets(Y: pd.DataFrame, h: int = H, **_) -> np.ndarray:
    from statsmodels.tsa.exponential_smoothing.ets import ETSModel
    out = ingenuo(Y, h)
    rng = np.random.default_rng(SEMILLA)
    for j, c in enumerate(Y.columns):
        y = Y[c].to_numpy(float)
        nz = np.flatnonzero(np.abs(y) > 0)
        if len(nz) == 0:
            continue
        y = y[nz[0]:]
        if len(y) < 36:
            continue
        try:
            m = ETSModel(y, error="add", trend="add", damped_trend=True, seasonal="add", seasonal_periods=12).fit(disp=False, maxiter=200)
            sim = m.simulate(nsimulations=h, repetitions=400, anchor="end", rng=np.random.default_rng(int(rng.integers(1e9))))
            out[:, :, j] = np.quantile(np.asarray(sim), QS, axis=1)
        except Exception:  # noqa: BLE001  serie que no converge: queda el ingenuo
            pass
    return _ordenar(out)


# ───────────────────────────────────────── escalón 2 y 3: tabla global de pronóstico directo
def _tabla(Y: pd.DataFrame, meta: pd.DataFrame, h_max: int = H, futuro: bool = False):
    """Una fila por (serie, ancla t, horizonte h). Todo dividido por el nivel de la serie en t (media absoluta de 12 meses)."""
    A = Y.to_numpy(float)
    T, N = A.shape
    meses = pd.PeriodIndex(Y.index, freq="M")
    filas, ys, idx = [], [], []
    anclas = [T - 1] if futuro else range(24, T - 1)
    for t in anclas:
        lvl = np.mean(np.abs(A[t - 11:t + 1]), axis=0) + 1.0
        prev = np.mean(np.abs(A[t - 23:t - 11]), axis=0) + 1.0
        for h in range(1, h_max + 1):
            if not futuro and t + h >= T:
                break
            mt = (meses[t] + h).month
            X = np.column_stack([
                np.full(N, h), np.full(N, mt),
                A[t + h - 12] / lvl, A[t + h - 24] / lvl, A[t] / lvl, A[t - 2:t + 1].mean(0) / lvl,
                lvl / prev, np.log(lvl), meta.nivel_n.values, meta.rubro_n.values, meta.plaza_n.values])
            filas.append(X)
            idx.append(np.column_stack([np.full(N, t), np.full(N, h), np.arange(N)]))
            if not futuro:
                ys.append(A[t + h] / lvl)
    X = np.vstack(filas)
    # Acotado (23/11): en series que nacen o se apagan el nivel del año anterior es casi 0 y el cociente de crecimiento explota
    # (p90 de miles de M USD en el LightGBM). Rezagos relativos en [−5, 5] y crecimiento en [0, 5], igual que la red.
    X[:, 2:6] = np.clip(X[:, 2:6], -5, 5)
    X[:, 6] = np.clip(X[:, 6], 0, 5)
    I = np.vstack(idx).astype(int)
    y = np.clip(np.concatenate(ys), -5, 5) if ys else None
    return X, y, I


COLS = ["h", "mes_objetivo", "mismo_mes_hace_1_anio", "mismo_mes_hace_2_anios", "ultimo_mes", "media_3_meses",
        "crecimiento_12m", "log_nivel", "nivel_jerarquia", "rubro", "plaza"]


def _meta(Y: pd.DataFrame) -> pd.DataFrame:
    filas = []
    for c in Y.columns:
        if c == "Total":
            filas.append(("total", "-", "-"))
        elif c.startswith("Rubro: "):
            filas.append(("rubro", c[7:], "-"))
        elif c.startswith("Plaza: "):
            filas.append(("plaza", "-", c[7:]))
        else:
            p, r = c.split(" | ")
            filas.append(("abajo", r, p))
    M = pd.DataFrame(filas, columns=["nivel", "rubro", "plaza"], index=Y.columns)
    for k in ("nivel", "rubro", "plaza"):
        M[k + "_n"] = M[k].astype("category").cat.codes
    return M


def lightgbm(Y: pd.DataFrame, h: int = H, devolver_modelo: bool = False, **_):
    import lightgbm as lgb
    M = _meta(Y)
    X, y, _ = _tabla(Y, M, h)
    Xf, _, If = _tabla(Y, M, h, futuro=True)
    A = Y.to_numpy(float)
    lvl = np.mean(np.abs(A[-12:]), axis=0) + 1.0
    out = np.zeros((len(QS), h, Y.shape[1]))
    modelos = {}
    for k, q in enumerate(QS):
        m = lgb.LGBMRegressor(objective="quantile", alpha=q, n_estimators=500, learning_rate=0.04, num_leaves=31, min_child_samples=40,
                              subsample=0.8, subsample_freq=1, colsample_bytree=0.9, reg_lambda=1.0, random_state=SEMILLA, verbose=-1,
                              n_jobs=8)
        m.fit(pd.DataFrame(X, columns=COLS), y, categorical_feature=["nivel_jerarquia", "rubro", "plaza"])
        p = np.clip(m.predict(pd.DataFrame(Xf, columns=COLS)), -5, 5)
        out[k, If[:, 1] - 1, If[:, 2]] = p * lvl[If[:, 2]]
        if q == 0.5:
            modelos["p50"] = m
    out = _ordenar(out)
    if devolver_modelo:
        return out, {"modelo": modelos["p50"], "Xf": pd.DataFrame(Xf, columns=COLS), "If": If, "lvl": lvl}
    return out


def red(Y: pd.DataFrame, h: int = H, **_) -> np.ndarray:
    """Perceptrón multicapa global: entra la tabla del escalón 2 (con el nivel de jerarquía, rubro y plaza en one-hot), salen los 9 deciles."""
    import torch
    torch.manual_seed(SEMILLA)
    M = _meta(Y)
    X, y, _ = _tabla(Y, M, h)
    Xf, _, If = _tabla(Y, M, h, futuro=True)

    def prep(Z, ref=None):
        num = Z[:, [0, 2, 3, 4, 5, 6, 7]].copy()
        num[:, 0] /= H
        num[:, 1:5] = np.clip(num[:, 1:5], -5, 5)
        mes = np.eye(12)[Z[:, 1].astype(int) - 1]
        cat = [np.eye(int(M[k].max()) + 1)[Z[:, j].astype(int)] for j, k in ((8, "nivel_n"), (9, "rubro_n"), (10, "plaza_n"))]
        return np.hstack([num, mes] + cat).astype(np.float32)

    Xt, Xft = torch.tensor(prep(X)), torch.tensor(prep(Xf))
    yt = torch.tensor(y.astype(np.float32))
    qs = torch.tensor(QS)
    net = torch.nn.Sequential(torch.nn.Linear(Xt.shape[1], 128), torch.nn.ReLU(), torch.nn.Dropout(0.1),
                              torch.nn.Linear(128, 64), torch.nn.ReLU(), torch.nn.Linear(64, len(QS)))
    opt = torch.optim.AdamW(net.parameters(), lr=2e-3, weight_decay=1e-4)
    n = len(Xt)
    for ep in range(40):
        perm = torch.randperm(n)
        for i in range(0, n, 1024):
            b = perm[i:i + 1024]
            e = yt[b, None] - net(Xt[b])
            loss = torch.mean(torch.maximum(qs * e, (qs - 1) * e))
            opt.zero_grad()
            loss.backward()
            opt.step()
    net.eval()
    with torch.no_grad():
        p = net(Xft).numpy()
    A = Y.to_numpy(float)
    lvl = np.mean(np.abs(A[-12:]), axis=0) + 1.0
    out = np.zeros((len(QS), h, Y.shape[1]))
    for k in range(len(QS)):
        out[k, If[:, 1] - 1, If[:, 2]] = p[:, k] * lvl[If[:, 2]]
    return _ordenar(out)


# ───────────────────────────────────────── escalón 4: fundacionales
_CACHE = {}


def _chronos():
    if "chronos" not in _CACHE:
        from chronos import Chronos2Pipeline
        _CACHE["chronos"] = Chronos2Pipeline.from_pretrained("amazon/chronos-2", device_map=C.DISPOSITIVO)
    return _CACHE["chronos"]


def _covariables(meses: pd.Index) -> pd.DataFrame:
    """Covariables sólo pasadas (no hace falta conocerlas a futuro): tipo de cambio mensual (log) e inflación mensual (IPC)."""
    con = C.duck(lectura=True)
    tc = con.execute("SELECT strftime(fecha, '%Y-%m') mes, avg(tc) tc FROM tc_diario WHERE tc > 0 GROUP BY 1").df()
    ipc = con.execute("SELECT mes, inflacion_pct FROM ipc_mensual").df()
    con.close()
    d = pd.DataFrame({"mes": list(meses)}).merge(tc, on="mes", how="left").merge(ipc, on="mes", how="left")
    d["log_tc"] = np.log(d.tc.ffill().bfill())
    d["inflacion"] = d.inflacion_pct.ffill().fillna(0.0)
    return d[["mes", "log_tc", "inflacion"]]


def chronos2(Y: pd.DataFrame, h: int = H, covariables: bool = False, cruzado: bool = False, **_) -> np.ndarray:
    p = _chronos()
    ts = pd.to_datetime([m + "-01" for m in Y.index])
    partes = []
    cov = _covariables(Y.index) if covariables else None
    for c in Y.columns:
        d = pd.DataFrame({"id": c, "timestamp": ts, "target": Y[c].to_numpy(float)})
        if cov is not None:
            d["log_tc"], d["inflacion"] = cov.log_tc.values, cov.inflacion.values
        partes.append(d)
    df = pd.concat(partes, ignore_index=True)
    r = p.predict_df(df, prediction_length=h, quantile_levels=QS, id_column="id", timestamp_column="timestamp", target="target",
                     cross_learning=cruzado, batch_size=100, freq="MS")
    out = np.zeros((len(QS), h, Y.shape[1]))
    for j, c in enumerate(Y.columns):
        rr = r[r["id"] == c].sort_values("timestamp")
        for k, q in enumerate(QS):
            out[k, :, j] = rr[str(q)].to_numpy(float)[:h]
    return _ordenar(out)


def timesfm25(Y: pd.DataFrame, h: int = H, **_) -> np.ndarray:
    import timesfm
    if "timesfm" not in _CACHE:
        m = timesfm.TimesFM_2p5_200M_torch.from_pretrained("google/timesfm-2.5-200m-pytorch")
        m.compile(timesfm.ForecastConfig(max_context=512, max_horizon=128, normalize_inputs=True, use_continuous_quantile_head=True,
                                         force_flip_invariance=True, infer_is_positive=False, fix_quantile_crossing=True))
        _CACHE["timesfm"] = m
    m = _CACHE["timesfm"]
    _, cuant = m.forecast(horizon=h, inputs=[Y[c].to_numpy(np.float32) for c in Y.columns])
    c = np.asarray(cuant)                                               # (n, h, 10): media, q10 … q90
    return _ordenar(np.transpose(c[:, :h, 1:10], (2, 1, 0)))


MODELOS = {
    "0 ingenuo estacional": ingenuo,
    "1 ETS amortiguado": ets,
    "2 LightGBM global": lightgbm,
    "3 red neuronal": red,
    "4 Chronos-2": lambda Y, h=H: chronos2(Y, h),
    "4 Chronos-2 con covariables": lambda Y, h=H: chronos2(Y, h, covariables=True, cruzado=True),
    "4 TimesFM 2.5": timesfm25,
}
ENSAMBLE = ("2 LightGBM global", "4 Chronos-2", "4 TimesFM 2.5")


# ───────────────────────────────────────── métricas
def metricas(y_tr: np.ndarray, y_te: np.ndarray, q: np.ndarray) -> dict:
    """y_tr (T, n), y_te (h, n), q (9, h, n) → métricas por serie."""
    esc = np.array([_escala(y_tr[:, j]) for j in range(y_tr.shape[1])])
    p50 = q[QS.index(0.5)]
    ae = np.abs(y_te - p50)
    pin = np.mean([np.maximum(t * (y_te - q[k]), (t - 1) * (y_te - q[k])) for k, t in enumerate(QS)], axis=0)
    dentro = (y_te >= q[0]) & (y_te <= q[-1])
    return {"mase": ae.mean(0) / esc, "ae": ae.sum(0), "abs_real": np.abs(y_te).sum(0), "pinball_esc": pin.mean(0) / esc,
            "cobertura": dentro.mean(0), "real": y_te.sum(0), "pron": p50.sum(0)}


def validar(P: dict, modelos: list[str] | None = None, log=print) -> dict:
    """Corre cada modelo en los 5 orígenes sobre TODOS los nodos (base para reconciliar) y guarda deciles y métricas."""
    Y = P["todos"]
    oo = origenes(P["hasta"])
    res = {"origenes": oo, "nodos": P["nodos"], "nivel": P["nivel"], "pron": {}, "seg": {}}
    for nombre in (modelos or list(MODELOS)):
        fn = MODELOS[nombre]
        res["pron"][nombre], res["seg"][nombre] = {}, 0.0
        for o in oo:
            t0 = time.time()
            Ytr = Y.loc[:o]
            res["pron"][nombre][o] = fn(Ytr, H)
            res["seg"][nombre] += time.time() - t0
        log(f"  {nombre}: {res['seg'][nombre]:.0f} s")
    res["pron"]["E ensamble (2 + 4)"] = {o: _ordenar(np.mean([res["pron"][m][o] for m in ENSAMBLE if m in res["pron"]], axis=0)) for o in oo}
    return res


def tabla_metricas(P: dict, V: dict) -> pd.DataFrame:
    Y = P["todos"]
    niv = np.array(P["nivel"])
    filas = []
    for nombre, por_o in V["pron"].items():
        for o, q in por_o.items():
            ytr = Y.loc[:o].to_numpy(float)
            yte = Y.loc[str(pd.Period(o, "M") + 1):str(pd.Period(o, "M") + H)].to_numpy(float)
            m = metricas(ytr, yte, q)
            peso = np.abs(ytr[-12:]).sum(0)
            for lv in ("total", "rubro", "plaza", "plaza × rubro"):
                s = niv == lv
                w = peso[s] / peso[s].sum()
                filas.append({"modelo": nombre, "origen": o, "nivel": lv, "mase": float((m["mase"][s] * w).sum()),
                              "wape": float(m["ae"][s].sum() / m["abs_real"][s].sum()), "cobertura_p10_p90": float(m["cobertura"][s].mean()),
                              "pinball_esc": float((m["pinball_esc"][s] * w).sum()),
                              "error_total_12m": float(m["pron"][s].sum() / m["real"][s].sum() - 1) if lv == "total" else None})
    return pd.DataFrame(filas)


def adopcion(T: pd.DataFrame, nivel: str = "plaza × rubro") -> dict:
    """Regla del protocolo 3.2: un escalón se adopta si mejora el MASE medio ≥ 2 % frente al vigente, no empeora la pinball (≈ CRPS)
    y gana en al menos 3 de los 5 orígenes. Se recorre en orden de escalón; el ensamble compite al final contra el vigente."""
    t = T[T.nivel == nivel]
    medias = t.groupby("modelo")[["mase", "pinball_esc", "wape", "cobertura_p10_p90"]].mean()
    orden = [m for m in list(MODELOS) + ["E ensamble (2 + 4)"] if m in medias.index]
    vigente, pasos = orden[0], []
    for m in orden[1:]:
        a, b = medias.loc[vigente], medias.loc[m]
        gana = int((t[t.modelo == m].set_index("origen").mase < t[t.modelo == vigente].set_index("origen").mase).sum())
        mejora = 1 - b.mase / a.mase
        ok = mejora >= 0.02 and b.pinball_esc <= a.pinball_esc * 1.0001 and gana >= 3
        pasos.append({"candidato": m, "contra": vigente, "mejora_mase": float(mejora), "pinball_candidato": float(b.pinball_esc),
                      "pinball_vigente": float(a.pinball_esc), "origenes_ganados": gana, "adoptado": bool(ok)})
        if ok:
            vigente = m
    return {"nivel": nivel, "adoptado": vigente, "pasos": pasos, "medias": medias.reset_index().to_dict("records")}
