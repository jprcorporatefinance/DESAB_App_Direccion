"""Fase 4 · coherencia jerárquica (MinT) e incertidumbre (Monte Carlo) sobre los deciles de los modelos.

Coherencia jerárquica — MinT con contracción (Wickramasuriya, Athanasopoulos y Hyndman, 2019):
    ỹ = S·G·ŷ,   G = (S'W⁻¹S)⁻¹ S'W⁻¹
    S = matriz de agregación (cada nodo como suma de las series de abajo); ŷ = pronósticos base de TODOS los nodos;
    W = covarianza de los errores base, estimada con contracción hacia su diagonal (Schäfer y Strimmer) sobre los errores del ingenuo
        estacional dentro de la muestra. Con contracción, W es invertible aunque haya más nodos que meses.
    Resultado: cada nivel suma exactamente al de arriba y los nodos con pronóstico más preciso pesan más.
Coherencia temporal: el modelo es mensual; trimestre, ejercicio y año salen de sumar meses de cada trayectoria del Monte Carlo, así que
cierran por construcción. La caja diaria (Fase 5) reparte cada mes con el perfil diario aprendido, que suma al mes.
Incertidumbre — Monte Carlo sobre la distribución de cada modelo (no una normal supuesta):
    cada sorteo toma un uniforme u por nodo y mes y lo pasa por la función de cuantiles del modelo (interpolada entre sus 9 deciles);
    la dependencia entre nodos y entre meses viene de una cópula gaussiana estimada con los errores reales (correlación de rangos entre
    nodos y autocorrelación de orden 1 entre meses). Después cada trayectoria se reconcilia con S·G: el resultado es coherente en
    todos los niveles y sus percentiles son los p10, p50 y p90 que se informan.
    Parada: lotes de 10.000 hasta que el semiancho del IC 95 % de la media del total de 12 meses cae bajo 0,2 % (máximo 100.000).
"""
from __future__ import annotations

import numpy as np
from scipy import stats

from .escalones import QS

LOTE = 10_000
MAXIMO = 100_000
TOLERANCIA = 0.002


def errores_base(Y: np.ndarray, n: int = 60) -> np.ndarray:
    """Errores del ingenuo estacional dentro de la muestra (últimos n meses), (n, nodos). Son coherentes: el de un total es la suma de abajo."""
    return (Y[12:] - Y[:-12])[-n:]


def W_contraida(E: np.ndarray) -> tuple[np.ndarray, float]:
    """Covarianza con contracción hacia la diagonal; lambda de Schäfer y Strimmer sobre las correlaciones."""
    T = E.shape[0]
    Ec = E - E.mean(0)
    sd = Ec.std(0, ddof=1)
    sd[sd == 0] = 1.0
    Z = Ec / sd
    Rm = Z.T @ Z / (T - 1)
    Wk = np.einsum("ti,tj->tij", Z, Z)
    var_r = Wk.var(0, ddof=1) * T / (T - 1) ** 2
    off = ~np.eye(len(sd), dtype=bool)
    lam = float(np.clip(var_r[off].sum() / (Rm[off] ** 2).sum(), 0, 1))
    Rs = (1 - lam) * Rm
    np.fill_diagonal(Rs, 1.0)
    return Rs * np.outer(sd, sd), lam


def proyector(S: np.ndarray, W: np.ndarray) -> np.ndarray:
    """S·G con G = (S'W⁻¹S)⁻¹ S'W⁻¹ (nodos × nodos)."""
    Wi = np.linalg.pinv(W)
    G = np.linalg.solve(S.T @ Wi @ S, S.T @ Wi)
    return S @ G


def copula(E: np.ndarray) -> tuple[np.ndarray, float]:
    """Correlación de rangos (puntajes normales) entre nodos y autocorrelación media de orden 1 de los errores."""
    T, n = E.shape
    Zs = stats.norm.ppf((stats.rankdata(E, axis=0) - 0.5) / T)
    R = np.corrcoef(Zs.T)
    R = np.nan_to_num(R)
    np.fill_diagonal(R, 1.0)
    w, V = np.linalg.eigh(R)                                     # se asegura semidefinida positiva
    R = V @ np.diag(np.clip(w, 1e-6, None)) @ V.T
    d = np.sqrt(np.diag(R))
    R = R / np.outer(d, d)
    rho = float(np.nanmean([np.corrcoef(Zs[1:, j], Zs[:-1, j])[0, 1] for j in range(n) if Zs[:, j].std() > 0]))
    return R, float(np.clip(rho, -0.9, 0.9))


def uniformes(n: int, h: int, R: np.ndarray, rho: float, rng) -> np.ndarray:
    L = np.linalg.cholesky(R)
    Z = np.empty((n, h, R.shape[0]))
    z = rng.standard_normal((n, R.shape[0])) @ L.T
    Z[:, 0] = z
    for t in range(1, h):
        z = rho * z + np.sqrt(1 - rho ** 2) * (rng.standard_normal((n, R.shape[0])) @ L.T)
        Z[:, t] = z
    return stats.norm.cdf(Z)


def cuantil_inverso(q: np.ndarray, U: np.ndarray) -> np.ndarray:
    """q (9, h, n) deciles; U (m, h, n) → valores. Lineal entre deciles; en las colas se prolonga la pendiente del decil vecino."""
    qs = np.array(QS)
    k = np.clip(np.searchsorted(qs, U) - 1, 0, len(qs) - 2)       # tramo [qs[k], qs[k+1]]
    hh, nn = np.meshgrid(np.arange(q.shape[1]), np.arange(q.shape[2]), indexing="ij")
    qa = q[k, hh[None], nn[None]]
    qb = q[k + 1, hh[None], nn[None]]
    return qa + (qb - qa) * (U - qs[k]) / (qs[k + 1] - qs[k])


def simular(q: np.ndarray, SG: np.ndarray, R: np.ndarray, rho: float, n: int, rng) -> np.ndarray:
    U = uniformes(n, q.shape[1], R, rho, rng)
    X = cuantil_inverso(q, U)
    return X @ SG.T                                               # cada trayectoria reconciliada


def montecarlo(q: np.ndarray, S: np.ndarray, Y_hist: np.ndarray, semilla: int = 20261123, minimo: int = LOTE) -> dict:
    """Monte Carlo reconciliado con parada por tolerancia. Devuelve percentiles por nodo y mes, y las trayectorias del total."""
    E = errores_base(Y_hist)
    W, lam = W_contraida(E)
    SG = proyector(S, W)
    R, rho = copula(E)
    rng = np.random.default_rng(semilla)
    lotes = []
    while True:
        lotes.append(simular(q, SG, R, rho, LOTE, rng))
        X = np.concatenate(lotes)
        tot = X[:, :, 0].sum(1)
        semi = 1.96 * tot.std(ddof=1) / np.sqrt(len(tot)) / abs(tot.mean())
        if (len(X) >= minimo and semi < TOLERANCIA) or len(X) >= MAXIMO:
            break
    pct = np.percentile(X, [10, 50, 90], axis=0)
    return {"p10": pct[0], "p50": pct[1], "p90": pct[2], "media": X.mean(0), "iteraciones": len(X), "semiancho_rel": float(semi),
            "lambda_contraccion": lam, "rho_temporal": rho, "trayectorias_total": X[:, :, 0], "X": X}


def reconciliar_deciles(q: np.ndarray, S: np.ndarray, Y_hist: np.ndarray, n: int = 4000, semilla: int = 7) -> np.ndarray:
    """Para el backtest: deciles reconciliados por muestreo (n sorteos), con W y cópula estimadas sólo con la historia hasta el origen."""
    E = errores_base(Y_hist)
    W, _ = W_contraida(E)
    SG = proyector(S, W)
    R, rho = copula(E)
    X = simular(q, SG, R, rho, n, np.random.default_rng(semilla))
    return np.quantile(X, QS, axis=0)
