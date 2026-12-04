"""Posición financiera óptima de DESAB a una fecha: pesos, dólares, fondos, futuros, mercadería, crédito o inversión.

    python -X utf8 -m tesoreria.posicion_optima [AAAA-MM-DD]     -> datos/posicion_optima/AAAA-MM-DD.json (+ ultimo.json)
    GET /api/tesoreria/posicion-optima?hasta=AAAA-MM-DD

Pregunta: con la liquidez de hoy y lo que viene en la caja diaria, ¿en qué conviene tener la plata hasta la fecha elegida
(por defecto 90 días), medido en DÓLARES, que es la moneda del negocio?

1. PARTE DETERMINÍSTICA (lo que se sabe)
   - Liquidez real de hoy por moneda: Clarion (agentes/conocimiento.caja_real).
   - Pesos que la empresa SÍ necesita en el horizonte: sueldos, cargas, impuestos y gastos de la caja diaria proyectada
     (tesoreria/caja_multiescala). Cobros y proveedores van atados al dólar del día: no son exposición en pesos.
   - Colchón de liquidez: error medido de la proyección de caja (pronóstico con red, walk-forward) al horizonte.
   - Tasas y precios de hoy: TAMAR/BADLAR, dólar A3500, curva de dólar futuro A3, REM, bandas, brecha (datos/mercado.sqlite).
   - Costos visibles y ocultos de cada movimiento (spread de cambio, impuesto a los débitos y créditos, comisiones, garantías).

2. PARTE ESTOCÁSTICA (lo que hay que estimar): la devaluación hasta la fecha
   a) Modelo entrenado con la historia (2014→hoy, mensual): regresión de la devaluación a 3 meses sobre brecha, riesgo
      país y su cambio, tasa real, inflación, desalineo del tipo de cambio real, actividad (EMAE), cercanía de elecciones.
      Probado walk-forward (sólo con datos anteriores a cada mes) contra la paridad de tasas, la inflación y el momento.
   b) Combinación: modelo, paridad de tasas, paridad de inflaciones y momento, ponderados por la inversa de su error
      cuadrático walk-forward; hoy se suman el mercado (futuro A3) y el REM con el peso de la paridad de tasas
      (sin historia larga para medirlos).
   c) Riesgo de salto (riesgo político y cambiario): regresión logística de P(devaluación a 3 m > 15 %) sobre las mismas
      variables; el tamaño del salto sale de los meses de salto de la historia.
   d) Simulación (20.000 escenarios): mezcla de régimen normal (media combinada, desvío de los errores walk-forward) y
      salto (probabilidad c), escalado a los días del horizonte.

3. OPTIMIZACIÓN
   Para la liquidez invertible (liquidez − pesos necesarios − colchón) se elige la mezcla de instrumentos financieros que
   maximiza  E[resultado en USD] − λ × CVaR 5 %  (λ = aversión al riesgo; 3 por defecto porque la caja está bajo la mínima),
   con los costos de entrar y salir. Se compara con la posición actual y se recomienda moverse sólo si la mejora neta de
   costos supera un umbral. Las alternativas operativas (mercadería, crédito a clientes, pago anticipado, SGR, bienes de uso)
   se valúan con la misma vara (rendimiento en USD al horizonte, después de costos) y se informan al lado.

4. SEGUIMIENTO
   Cada corrida guarda su pronóstico; las corridas siguientes lo comparan con lo que pasó (datos/posicion_optima/seguimiento.json)
   y ese error se suma al desvío del modelo: si viene errando, se vuelve más prudente.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import pathlib
import sqlite3
import sys

import numpy as np
import pandas as pd

RAIZ = pathlib.Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
SALIDA = RAIZ / "datos" / "posicion_optima"
ELECCIONES = ["2015-10", "2017-10", "2019-10", "2021-11", "2023-10", "2025-10", "2027-10"]   # nacionales (generales/legislativas)
UMBRAL_SALTO = 0.15          # devaluación a 3 meses que se considera salto
LAMBDA = 3.0                 # aversión al riesgo (E − λ·CVaR5)
MEJORA_MINIMA = 0.0015       # mejora neta mínima (sobre lo invertible) para recomendar moverse

# Costos de entrar y salir (ida) y supuestos de tasas. Valores de referencia de mercado: revisarlos con Tesorería y el banco.
PARAM = {
    "spread_cambio_empresa": 0.004,   # compra/venta de dólares en el MLC por banco (empresa), ida
    "spread_mep": 0.006,              # bono + comisión de ALyC para MEP, ida
    "idc": 0.006,                     # impuesto a los débitos y créditos (Ley 25.413) por débito bancario, si el circuito lo paga
    "comision_futuro": 0.0015,        # A3: comisión + derechos + IVA sobre el nocional, ida y vuelta
    "garantia_futuro": 0.08,          # margen inicial inmovilizado (rinde caución)
    "fci_pesos_spread": 0.035,        # FCI de dinero ≈ TAMAR − 3,5 pp (TNA), T+0
    "pf_spread": 0.0,                 # plazo fijo / caución ≈ TAMAR (TNA)
    "usd_invertido_tasa": 0.035,      # dólares en FCI de T-bills u ON cortas (TNA), T+1/T+2
    "usd_cuenta_tasa": 0.0,
    "carry_stock_mensual": 0.004,     # costo de tener mercadería: depósito, seguro, merma, vencimiento (por mes)
    "mora_perdida": 0.03 * 0.23,      # pérdida esperada de dar crédito (mora grave 3 % × pérdida 23 %, base de la plataforma)
}


# ------------------------------------------------------------------ datos
def _serie(sid: str) -> list[tuple[str, float]]:
    c = sqlite3.connect(RAIZ / "datos" / "mercado.sqlite")
    try:
        return c.execute("SELECT fecha, valor FROM series WHERE id=? ORDER BY fecha", (sid,)).fetchall()
    finally:
        c.close()


def _ult(sid: str):
    s = _serie(sid)
    return (s[-1][1], s[-1][0]) if s else (None, None)


def _meses_a_eleccion(m: str) -> int:
    y, mm = int(m[:4]), int(m[5:7])
    for e in ELECCIONES:
        ey, em = int(e[:4]), int(e[5:7])
        d = (ey - y) * 12 + (em - mm)
        if d >= 0:
            return d
    return 24


def panel() -> pd.DataFrame:
    """Variables mensuales 2010→hoy y la devaluación realizada a 1 y 3 meses."""
    from tesoreria import posicion_historia as PH
    M = PH.macro_mensual()
    try:
        from pentagono import manual as MA
        cpi = MA._fred("CPIAUCSL")
        cpi.index = [str(i)[:7] for i in cpi.index]
        M["cpi_us"] = cpi.reindex(M.index).ffill()
        fed = MA._fred("FEDFUNDS")
        fed.index = [str(i)[:7] for i in fed.index]
        M["fed"] = (fed.reindex(M.index).ffill()) / 100
    except Exception:  # noqa: BLE001
        M["cpi_us"] = np.nan
        M["fed"] = 0.02
    M["tc"] = M.tc.ffill()
    M["brecha"] = M.blue / M.tc - 1
    M["infl12"] = (1 + M.inflacion).rolling(12).apply(np.prod, raw=True) - 1
    M["tasa_real"] = (1 + M.badlar / 12) ** 12 / (1 + M.infl12) - 1
    M["d_embi3"] = M.embi - M.embi.shift(3)
    # tipo de cambio real contra EE. UU.: TC × CPI US ÷ IPC local (índice), desvío contra su media móvil de 5 años
    ipc = (1 + M.inflacion.fillna(0)).cumprod()
    tcr = np.log(M.tc * (M.cpi_us.ffill().bfill() / ipc))
    M["desalineo_tcr"] = tcr - tcr.rolling(60, min_periods=36).mean()
    M["emae_yoy"] = M.emae / M.emae.shift(12) - 1
    M["eleccion_6m"] = [1.0 if _meses_a_eleccion(m) <= 6 else 0.0 for m in M.index]
    M["dev1"] = M.tc.shift(-1) / M.tc - 1
    M["dev3"] = M.tc.shift(-3) / M.tc - 1
    M["dev_pasada3"] = M.tc / M.tc.shift(3) - 1
    M["uip3"] = (1 + (M.badlar - 0.02).clip(lower=0) / 12) ** 3 / (1 + M.fed / 12) ** 3 - 1      # paridad de tasas a 3 meses
    M["ppp3"] = (1 + M.infl12) ** 0.25 - 1                                                          # paridad de inflación (aprox.)
    return M


FEAT = ["brecha", "embi_k", "d_embi3_k", "tasa_real", "inflacion", "desalineo_tcr", "emae_yoy", "eleccion_6m", "dev_pasada3"]


def _X(M: pd.DataFrame) -> pd.DataFrame:
    X = pd.DataFrame(index=M.index)
    X["brecha"] = M.brecha
    X["embi_k"] = M.embi / 1000
    X["d_embi3_k"] = M.d_embi3 / 1000
    X["tasa_real"] = M.tasa_real
    X["inflacion"] = M.inflacion
    X["desalineo_tcr"] = M.desalineo_tcr
    X["emae_yoy"] = M.emae_yoy
    X["eleccion_6m"] = M.eleccion_6m
    X["dev_pasada3"] = M.dev_pasada3
    return X


def _ridge(X, y, lam=1.0):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    A = np.column_stack([np.ones(len(Z)), Z])
    I = np.eye(A.shape[1]); I[0, 0] = 0
    b = np.linalg.solve(A.T @ A + lam * I, A.T @ y)
    return b, mu, sd


def _pred(b, mu, sd, x):
    return float(b[0] + ((x - mu) / sd) @ b[1:])


def _logit(X, y, lam=1.0, it=300):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = np.column_stack([np.ones(len(X)), (X - mu) / sd])
    w = np.zeros(Z.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-Z @ w))
        g = Z.T @ (p - y) + lam * np.r_[0, w[1:]]
        H = Z.T @ (Z * (p * (1 - p))[:, None]) + lam * np.diag(np.r_[0, np.ones(len(w) - 1)])
        w -= np.linalg.solve(H, g)
    return w, mu, sd


def _plogit(w, mu, sd, x):
    return float(1 / (1 + math.exp(-(w[0] + ((x - mu) / sd) @ w[1:]))))


def entrenar(M: pd.DataFrame, desde_eval: str = "2017-01") -> dict:
    """Walk-forward a 3 meses: en cada mes t se entrena con lo observado hasta t−3 y se predice dev3(t)."""
    X = _X(M)
    ok = X.notna().all(1) & M.dev3.notna() & M.uip3.notna() & M.ppp3.notna()
    idx = [m for m in M.index if ok.get(m, False)]
    filas = []
    for i, m in enumerate(idx):
        if m < desde_eval:
            continue
        tr = [k for k in idx if k <= (pd.Period(m, "M") - 3).strftime("%Y-%m")]
        if len(tr) < 30:
            continue
        b, mu, sd = _ridge(X.loc[tr].values, M.loc[tr, "dev3"].values, lam=2.0)
        x = X.loc[m].values
        mom = float(M.loc[tr[-12:], "dev3"].mean())
        filas.append({"mes": m, "real": float(M.loc[m, "dev3"]), "modelo": _pred(b, mu, sd, x), "uip": float(M.loc[m, "uip3"]),
                      "ppp": float(M.loc[m, "ppp3"]), "momento": mom})
    E = pd.DataFrame(filas).set_index("mes")
    errs = {k: float(((E[k] - E.real) ** 2).mean()) for k in ("modelo", "uip", "ppp", "momento")}
    w = {k: (1 / v) for k, v in errs.items()}
    s = sum(w.values())
    w = {k: v / s for k, v in w.items()}
    E["combinado"] = sum(E[k] * w[k] for k in w)
    res = E.real - E.combinado
    # salto: logística con todo el histórico
    yj = (M.loc[idx, "dev3"] > UMBRAL_SALTO).astype(float).values
    wl, mul, sdl = _logit(X.loc[idx].values, yj, lam=3.0)
    saltos = M.loc[idx][M.loc[idx, "dev3"] > UMBRAL_SALTO]
    normal = res[E.real <= UMBRAL_SALTO]
    # modelo final con todos los datos
    bF, muF, sdF = _ridge(X.loc[idx].values, M.loc[idx, "dev3"].values, lam=2.0)
    coef = dict(zip(FEAT, (bF[1:] / sdF).round(4).tolist()))
    return {"walk_forward": E, "rmse": {k: math.sqrt(v) for k, v in errs.items()},
            "rmse_combinado": float(math.sqrt((res ** 2).mean())), "pesos": w,
            "sd_normal_3m": float(normal.std()), "sesgo_normal_3m": float(normal.mean()),
            "logit": (wl, mul, sdl), "saltos": saltos[["dev3"]], "prob_salto_historica": float(yj.mean()),
            "ridge": (bF, muF, sdF), "coef_por_unidad": coef, "meses_entrenamiento": len(idx),
            "promedio_historico": dict(zip(FEAT, [round(float(v), 4) for v in muF])), "desde": idx[0], "hasta": idx[-1]}


# ------------------------------------------------------------------ hoy
def _hoy_features(M: pd.DataFrame, hoy: dt.date) -> tuple[pd.Series, dict]:
    """Última fila con variables completas, actualizada con los datos diarios de hoy (dólar, blue, riesgo país, TAMAR)."""
    X = _X(M)
    base = X.dropna().iloc[-1].copy()
    tc, f_tc = _ult("bcra_tc_mayorista")
    blue, _ = _ult("usd_blue")
    embi, f_embi = _ult("riesgo_pais")
    if tc and blue:
        base["brecha"] = blue / tc - 1
    if embi:
        base["embi_k"] = embi / 1000
        e3 = [v for f, v in _serie("riesgo_pais") if f <= (hoy - dt.timedelta(days=91)).isoformat()]
        if e3:
            base["d_embi3_k"] = (embi - e3[-1]) / 1000
    base["eleccion_6m"] = 1.0 if _meses_a_eleccion(hoy.strftime("%Y-%m")) <= 6 else 0.0
    t3 = [v for f, v in _serie("bcra_tc_mayorista") if f <= (hoy - dt.timedelta(days=91)).isoformat()]
    if tc and t3:
        base["dev_pasada3"] = tc / t3[-1] - 1
    return base, {"tc": tc, "fecha_tc": f_tc, "blue": blue, "embi": embi, "fecha_embi": f_embi}


def _liquidez() -> dict:
    from agentes import conocimiento as K
    c = K.caja_real(None, "")
    g = {z["grupo"]: z["usd"] for z in c["por_grupo"]}
    pesos = sum(g.get(k, 0) for k in ("Efectivo en sucursales", "Bancos en pesos", "Cuentas comitentes en pesos", "Fondos a rendir"))
    inv = g.get("Inversiones (FCI, bonos, plazos fijos)", 0)
    usd = sum(g.get(k, 0) for k in ("Cajas de seguridad (dólares)", "Bancos en dólares", "Cuentas comitentes en dólares"))
    return {"fecha": c["fecha"], "tc": c["tipo_de_cambio"]["valor"], "pesos_usd": pesos, "pesos_invertidos_usd": inv, "dolares_usd": usd,
            "cheques_usd": g.get("Valores en cartera (cheques de terceros)", 0), "por_grupo": c["por_grupo"]}


PESOS_FILAS = ("sueldos", "cargas", "imp_iva", "imp_ganancias", "imp_iibb_cm", "imp_iibb_agente", "imp_otros", "gastos", "fin_intereses")


def _necesidades(hoy: dt.date, hasta: dt.date) -> dict:
    J = json.loads((RAIZ / "datos" / "tesoreria_multiescala" / "caja_multiescala.json").read_text(encoding="utf-8"))
    P = J.get("proyectado", {})
    a, b = hoy.isoformat(), hasta.isoformat()
    det = {f: -sum(v for k, v in P.get(f, {}).items() if a <= k <= b) / 100 for f in PESOS_FILAS}
    pesos = sum(v for v in det.values() if v > 0)
    # semanas: cuánto hay que tener en pesos en cada momento (pico de 15 días)
    dias = pd.date_range(hoy, hasta)
    diario = pd.Series(0.0, index=dias.strftime("%Y-%m-%d"))
    for f in PESOS_FILAS:
        for k, v in P.get(f, {}).items():
            if k in diario.index:
                diario[k] += -v / 100
    pico15 = float(diario.rolling(15, min_periods=1).sum().max()) if len(diario) else 0.0
    fin = {}
    for k, v in sorted(J.get("saldo_proyectado", {}).items()):
        if a <= k <= b and (k.endswith(("-28", "-29", "-30", "-31")) or k == b):
            fin[k[:7]] = round(v / 100)
    # error de la proyección de caja: pronóstico con red, walk-forward (si está) o la regla del 1,1 M a 30 días
    err30 = 1_100_000.0
    try:
        R = json.loads((RAIZ / "datos" / "tesoreria_pronostico" / "resumen.json").read_text(encoding="utf-8"))
        for k in ("error_30d_usd", "mae_30_usd", "error_30"):
            if isinstance(R.get(k), (int, float)):
                err30 = float(R[k])
    except Exception:  # noqa: BLE001
        pass
    h = max((hasta - hoy).days, 1)
    colchon = err30 * math.sqrt(min(h, 90) / 30) * 1.28 / 1.25      # P90 si el error informado es MAE (σ ≈ 1,25 MAE)
    return {"pesos_necesarios_usd": round(pesos), "pico_15_dias_usd": round(pico15), "detalle_usd": {k: round(v) for k, v in det.items()},
            "saldo_proyectado_fin_de_mes_usd": fin, "minimo_proyectado": J.get("causal", {}).get("minimo"),
            "caja_minima_usd": J.get("caja_minima_cent", 0) / 100, "colchon_error_proyeccion_usd": round(colchon),
            "error_30d_usado": err30}


def _mercado(hoy: dt.date, dias: int) -> dict:
    from granos import mercado as GM
    D = GM.dolar()
    S = _ult("bcra_tc_mayorista")[0] or D.get("contado_implicito")
    curva = [(c["dias"], c["ajuste"]) for c in D.get("curva", []) if c.get("dias", 0) > 0]
    fut = None
    if curva:
        curva.sort()
        if dias <= curva[0][0]:
            fut = S * (curva[0][1] / S) ** (dias / curva[0][0])
        elif dias >= curva[-1][0]:
            fut = S * (curva[-1][1] / S) ** (dias / curva[-1][0])
        else:
            for (d0, f0), (d1, f1) in zip(curva, curva[1:]):
                if d0 <= dias <= d1:
                    fut = f0 + (f1 - f0) * (dias - d0) / (d1 - d0)
    tamar = (_ult("bcra_tamar")[0] or _ult("bcra_badlar")[0] or 25) / 100
    rem_tc, rem_f = _ult("rem_tc_12m")
    rem = S * (rem_tc / S) ** (dias / 365) if rem_tc else None
    banda_sup, _ = _ult("bcra_banda_superior")
    return {"spot": S, "futuro_al_horizonte": fut, "dev_futuro": (fut / S - 1) if fut else None, "tamar": tamar,
            "rem_al_horizonte": rem, "dev_rem": (rem / S - 1) if rem else None, "rem_fecha": rem_f,
            "banda_superior": banda_sup, "distancia_banda": (banda_sup / S - 1) if banda_sup else None, "fecha_curva": D.get("fecha")}


# ------------------------------------------------------------------ simulación y alternativas
def pesos_escenarios(E: pd.DataFrame, p_hoy: float, p_hist: float, vida_media_meses: float = 24.0) -> tuple[np.ndarray, np.ndarray]:
    """Errores del pronóstico combinado (walk-forward) y su peso: más peso a lo reciente (ruido del momento) y a los meses de
    salto si la probabilidad de salto de hoy supera la histórica (riesgo político)."""
    r = (E.real - E.combinado).values
    edad = np.arange(len(r))[::-1]
    w = 0.5 ** (edad / vida_media_meses)
    salto = E.real.values > UMBRAL_SALTO
    p_hist = min(max(p_hist, 0.01), 0.99)
    w = w * np.where(salto, p_hoy / p_hist, (1 - p_hoy) / (1 - p_hist))
    return r - float(np.average(r, weights=0.5 ** (edad / vida_media_meses))), w / w.sum()


def simular(mu3: float, resid: np.ndarray, pesos: np.ndarray, dias: int, n: int = 20000, semilla: int = 7) -> np.ndarray:
    """Devaluación al horizonte: media combinada + un error histórico sorteado con sus pesos (cola gruesa incluida)."""
    rng = np.random.default_rng(semilla)
    dev3 = np.maximum(mu3 + rng.choice(resid, n, p=pesos), -0.30)
    return (1 + dev3) ** (dias / 91.0) - 1


def alternativas(dev: np.ndarray, mk: dict, dias: int) -> dict:
    """Rendimiento en USD al horizonte de cada instrumento, por escenario (sin costos de entrada/salida, que van aparte)."""
    t = dias / 365
    i_fci = max(mk["tamar"] - PARAM["fci_pesos_spread"], 0)
    i_pf = max(mk["tamar"] - PARAM["pf_spread"], 0)
    A = {
        "dolares_en_cuenta": np.full_like(dev, PARAM["usd_cuenta_tasa"] * t),
        "dolares_invertidos": np.full_like(dev, PARAM["usd_invertido_tasa"] * t),
        "pesos_en_cuenta": 1 / (1 + dev) - 1,
        "pesos_fci_dinero": (1 + i_fci * t) / (1 + dev) - 1,
        "pesos_plazo_fijo": (1 + i_pf * t) / (1 + dev) - 1,
    }
    if mk.get("futuro_al_horizonte"):
        F, S = mk["futuro_al_horizonte"], mk["spot"]
        g = PARAM["garantia_futuro"]
        # pesos a plazo fijo + compra de dólar futuro: resultado en USD fijo (no depende del escenario) salvo la garantía
        A["dolar_sintetico"] = np.full_like(dev, ((1 + i_pf * t) * S / F - 1) - PARAM["comision_futuro"] - g * 0)
    return A


COSTO_ENTRADA = {"dolares_en_cuenta": 0.0, "dolares_invertidos": 0.002, "pesos_en_cuenta": 0.0, "pesos_fci_dinero": 0.0,
                 "pesos_plazo_fijo": 0.0, "dolar_sintetico": 0.0}
MONEDA = {"dolares_en_cuenta": "USD", "dolares_invertidos": "USD", "pesos_en_cuenta": "ARS", "pesos_fci_dinero": "ARS",
          "pesos_plazo_fijo": "ARS", "dolar_sintetico": "ARS"}
LIQUIDEZ = {"dolares_en_cuenta": "inmediata", "dolares_invertidos": "48 h", "pesos_en_cuenta": "inmediata", "pesos_fci_dinero": "inmediata",
            "pesos_plazo_fijo": "al vencimiento", "dolar_sintetico": "al vencimiento (garantía en A3)"}


def _cvar(x: np.ndarray, q=0.05) -> float:
    k = max(int(len(x) * q), 1)
    return float(np.sort(x)[:k].mean())


ILIQUIDOS = ("pesos_plazo_fijo", "dolar_sintetico")


def optimizar(A: dict, actual: dict, monto: float, lam: float = LAMBDA, paso: float = 0.05, liquido_min: float = 0.0) -> dict:
    """Busca en una grilla la mezcla que maximiza E − λ·CVaR5 del resultado en USD de `monto`, con costos de cambiar de moneda."""
    nombres = list(A)
    R = np.column_stack([A[k] for k in nombres])
    cur = np.array([actual.get(k, 0.0) for k in nombres])
    cur = cur / cur.sum() if cur.sum() > 0 else np.eye(len(nombres))[0]
    mejor, grilla = None, []
    pasos = int(round(1 / paso))

    def rec(i, resto, w):
        if i == len(nombres) - 1:
            yield w + [resto]
            return
        for k in range(resto + 1):
            yield from rec(i + 1, resto - k, w + [k])
    tope_iliq = max(0.0, 1 - liquido_min / monto) if monto > 0 else 0.0
    for w in rec(0, pasos, []):
        w = np.array(w) / pasos
        if sum(w[j] for j, k in enumerate(nombres) if k in ILIQUIDOS) > tope_iliq + 1e-9:
            continue
        r = R @ w
        usd_cur = sum(cur[j] for j, k in enumerate(nombres) if MONEDA[k] == "USD")
        usd_new = sum(w[j] for j, k in enumerate(nombres) if MONEDA[k] == "USD")
        mueve_moneda = abs(usd_new - usd_cur)
        costo = mueve_moneda * (PARAM["spread_cambio_empresa"] + PARAM["idc"]) + sum(w[j] * COSTO_ENTRADA[k] for j, k in enumerate(nombres))
        e, cv = float(r.mean()) - costo, _cvar(r) - costo
        obj = e + lam * min(cv, 0)
        fila = (obj, e, cv, w, costo)
        if mejor is None or obj > mejor[0]:
            mejor = fila
    r_cur = R @ cur
    e_cur, cv_cur = float(r_cur.mean()), _cvar(r_cur)
    obj_cur = e_cur + lam * min(cv_cur, 0)
    obj, e, cv, w, costo = mejor
    cambia = (obj - obj_cur) > MEJORA_MINIMA
    return {"monto_usd": round(monto), "lambda": lam, "liquido_minimo_usd": round(liquido_min),
            "actual": {"mezcla": {k: round(float(cur[j]), 3) for j, k in enumerate(nombres) if cur[j] > 0},
                       "esperado": round(e_cur, 5), "cvar5": round(cv_cur, 5), "objetivo": round(obj_cur, 5),
                       "esperado_usd": round(e_cur * monto), "cvar5_usd": round(cv_cur * monto)},
            "optimo": {"mezcla": {k: round(float(w[j]), 3) for j, k in enumerate(nombres) if w[j] > 0},
                       "esperado": round(e, 5), "cvar5": round(cv, 5), "objetivo": round(obj, 5), "costo_de_moverse": round(costo, 5),
                       "esperado_usd": round(e * monto), "cvar5_usd": round(cv * monto), "costo_usd": round(costo * monto)},
            "recomendacion": "moverse" if cambia else "quedarse (la mejora no paga los costos y el riesgo)",
            "mejora_esperada_usd": round((e - e_cur) * monto), "mejora_en_el_peor_5pct_usd": round((cv - cv_cur) * monto),
            "como_se_lee": ("mejora esperada = resultado promedio en USD al horizonte, neto del costo de moverse; mejora en el peor 5 % = "
                            "cuánto menos se pierde en los escenarios malos (devaluación brusca).")}


def operativas(dev: np.ndarray, mk: dict, dias: int) -> list[dict]:
    """Alternativas no financieras con la misma vara: rendimiento en USD al horizonte, después de costos."""
    t = dias / 365
    tasa_plan_corteva = 0.0044 * 12            # 0,44 % cada 30 días: precio del plazo en los planes con interés (memoria Corteva)
    recargo_usd = 0.10                          # recargo en USD que se podría cobrar por financiar a clientes (TNA, referencia)
    e_dev = float(dev.mean())
    return [
        {"alternativa": "Pagar antes un plan de Corteva CON interés", "rendimiento_usd": round(tasa_plan_corteva * t, 4),
         "riesgo": "nulo (ahorro cierto)", "liquidez": "se pierde", "nota": "Sólo planes con tasa. Los de tasa 0 NO se precancelan: son deuda en USD gratis."},
        {"alternativa": "Usar al máximo los planes de Corteva a tasa 0", "rendimiento_usd": "equivale a financiarse en USD al 0 %",
         "riesgo": "concentración en un proveedor; condiciones de pago en término", "liquidez": "libera caja",
         "nota": "Siempre conviene; la caja liberada se coloca con la mezcla óptima."},
        {"alternativa": "Adelantar compra de mercadería (insumos en USD)", "rendimiento_usd": round(-PARAM["carry_stock_mensual"] * dias / 30, 4),
         "riesgo": "precio del insumo, vencimiento, obsolescencia", "liquidez": "baja",
         "nota": "Protege contra devaluación igual que tener dólares, pero cuesta el carry del stock; conviene sólo con descuento por pago o suba de lista esperada mayor que ese costo."},
        {"alternativa": "Dar más plazo a clientes cobrando recargo", "rendimiento_usd": round((recargo_usd - PARAM["mora_perdida"]) * t, 4),
         "riesgo": "mora (3 % grave, 23 % de pérdida)", "liquidez": "baja",
         "nota": "Hoy el plazo se regala; cobrado al costo de capital + mora (regla del cotizador) rinde en USD. Sólo con clientes A/B."},
        {"alternativa": "Aporte al fondo de riesgo de una SGR", "rendimiento_usd": "a medir (plazo ≥ 2 años)",
         "riesgo": "inmovilización; rendimiento del fondo; cumplimiento de requisitos", "liquidez": "nula 2 años",
         "nota": "Beneficio impositivo del aporte y avales para clientes: verificar la norma vigente con legislacion_buscar (Ley 24.467) "
                 "y las condiciones de la SGR; no es una colocación de 3 meses."},
        {"alternativa": "Bienes de uso", "rendimiento_usd": "depende del proyecto", "riesgo": "del proyecto",
         "liquidez": "nula", "nota": "Comparar su TIR en USD contra el costo de capital (Ku de mercado) y la mejor colocación de esta tabla."},
    ]


# ------------------------------------------------------------------ cobertura del balance
def cobertura_balance(dev: np.ndarray, A: dict, opt: dict, mk: dict, dias: int) -> dict:
    """Posición neta en pesos del balance (tesoreria/posicion_cambiaria) y cuánto cuesta cubrir lo que queda después de mover la caja.
    Cubrir = comprar dólar futuro A3 por el monto: el resultado del peso cubierto queda en el del dólar sintético."""
    try:
        from tesoreria import posicion_cambiaria as PC
        C = PC.medir()
    except Exception as e:  # noqa: BLE001
        return {"error": f"{type(e).__name__}: {e}"}
    pos = C["posicion_pesos_neta_usd"]
    monto = opt["monto_usd"]
    usd_act = sum(w for k, w in opt["actual"]["mezcla"].items() if MONEDA.get(k) == "USD") * monto
    usd_opt = sum(w for k, w in opt["optimo"]["mezcla"].items() if MONEDA.get(k) == "USD") * monto
    caja_a_dolares = max(usd_opt - usd_act, 0.0)
    resto = max(pos - caja_a_dolares, 0.0)
    r_pes = A["pesos_en_cuenta"]                       # un peso fijo que no gana interés (cheque, crédito fiscal, cuenta en pesos), en USD
    fs = (mk["futuro_al_horizonte"] / mk["spot"]) if mk.get("futuro_al_horizonte") else 1 + float(dev.mean())
    r_cub = (1 - fs) / (1 + dev) - PARAM["comision_futuro"]   # peso fijo + compra de dólar futuro por el mismo monto
    filas = []
    for frac in (0.0, 0.5, 1.0):
        r = (1 - frac) * r_pes + frac * r_cub
        filas.append({"cubierto": frac, "monto_cubierto_usd": round(resto * frac), "esperado_usd": round(float(r.mean()) * resto),
                      "peor_5pct_usd": round(_cvar(r) * resto), "costo_comision_usd": round(resto * frac * PARAM["comision_futuro"]),
                      "garantia_inmovilizada_usd": round(resto * frac * PARAM["garantia_futuro"])})
    return {"fecha": C["fecha"], "posicion_pesos_neta_usd": pos, "devaluacion_implicita_futuro": round(fs - 1, 4),
            "formula_cubierto": "peso fijo + compra de futuro por el mismo monto, en USD: (1 − F/S) ÷ (1 + devaluación) − comisión", "posicion_dolares_neta_usd": C["posicion_dolares_neta_usd"],
            "dolares_monetarios_netos_usd": C["activos_dolares_usd"] + C["pasivos_dolares_usd"], "mercaderia_usd": C["mercaderia_atada_al_dolar_usd"], "mercaderia_metodo": C.get("mercaderia_metodo"),
            "lectura": C["lectura"], "por_rubro": C["por_rubro"], "sensibilidad": C["sensibilidad"], "remedicion_por_pieza_M_usd": C["remedicion_por_pieza_M_usd"],
            "caja_que_pasa_a_dolares_usd": round(caja_a_dolares), "posicion_en_pesos_que_queda_usd": round(resto),
            "cubrir_con_futuro": filas,
            "regla": ("1) Pasar a dólares la caja en pesos que excede el pico de 15 días (lo hace la mezcla óptima). 2) Lo que sigue largo en pesos "
                      "(cheques de terceros, cuentas a cobrar en pesos, créditos fiscales menos deudas en pesos) se cubre comprando dólar futuro A3 "
                      "al vencimiento de esos cobros cuando el futuro no está caro contra la devaluación esperada. 3) Se mide todas las semanas: "
                      "la posición en pesos va de −3,8 M (marzo) a +5,5 M (junio, cheques de la cosecha)."),
            "historia": json.loads((SALIDA / "cambiaria_historia.json").read_text(encoding="utf-8")) if (SALIDA / "cambiaria_historia.json").exists() else None}


# ------------------------------------------------------------------ corrida
def calcular(hasta: str | None = None, lam: float = LAMBDA) -> dict:
    hoy = dt.date.today()
    h = dt.date.fromisoformat(hasta) if hasta else hoy + dt.timedelta(days=90)
    dias = max((h - hoy).days, 7)
    M = panel()
    T = entrenar(M)
    x, diarios = _hoy_features(M, hoy)
    bF, muF, sdF = T["ridge"]
    modelo3 = _pred(bF, muF, sdF, x.values)
    ult = M.dropna(subset=["uip3", "ppp3"]).iloc[-1]
    mk = _mercado(hoy, dias)
    uip3 = (1 + mk["tamar"] / 12) ** 3 / (1 + float(ult.fed) / 12) ** 3 - 1
    ppp3 = float(ult.ppp3)
    mom3 = float(M.dev3.dropna().iloc[-12:].mean())
    w = T["pesos"]
    comb3 = modelo3 * w["modelo"] + uip3 * w["uip"] + ppp3 * w["ppp"] + mom3 * w["momento"]
    a3 = lambda d: (1 + d) ** (91 / dias) - 1 if d is not None else None  # noqa: E731
    fuentes = {"modelo": (modelo3, w["modelo"]), "paridad_tasas": (uip3, w["uip"]), "paridad_inflacion": (ppp3, w["ppp"]), "momento": (mom3, w["momento"])}
    if mk["dev_futuro"] is not None:
        fuentes["futuro_A3"] = (a3(mk["dev_futuro"]), w["uip"])
    if mk["dev_rem"] is not None:
        fuentes["REM"] = (a3(mk["dev_rem"]), w["uip"])
    tw = sum(v[1] for v in fuentes.values())
    mu3 = sum(v[0] * v[1] for v in fuentes.values()) / tw
    wl, mul, sdl = T["logit"]
    p3 = _plogit(wl, mul, sdl, x.values)
    seg = seguimiento()
    resid, pw = pesos_escenarios(T["walk_forward"], p3, T["prob_salto_historica"])
    if seg.get("vencidos", 0) >= 5 and seg.get("rmse_3m", 0) > float(np.sqrt(np.average(resid ** 2, weights=pw))):
        resid = resid * seg["rmse_3m"] / float(np.sqrt(np.average(resid ** 2, weights=pw)))   # si viene errando más, ensancha
    sd3 = float(np.sqrt(np.average(resid ** 2, weights=pw)))
    dev = simular(mu3, resid, pw, dias)
    A = alternativas(dev, mk, dias)
    liq = _liquidez()
    nec = _necesidades(hoy, h)
    total = liq["pesos_usd"] + liq["pesos_invertidos_usd"] + liq["dolares_usd"]
    reservado_pesos = min(nec["pico_15_dias_usd"], total)
    invertible = max(total - reservado_pesos, 0)
    colchon = min(nec["colchon_error_proyeccion_usd"], invertible)
    actual = {"pesos_en_cuenta": max(liq["pesos_usd"] - reservado_pesos, 0), "pesos_fci_dinero": liq["pesos_invertidos_usd"],
              "dolares_en_cuenta": liq["dolares_usd"]}
    opt = optimizar(A, actual, invertible, lam, liquido_min=colchon)
    sens = {f"lambda_{l}": optimizar(A, actual, invertible, l, liquido_min=colchon)["optimo"]["mezcla"] for l in (0.0, 1.0, 3.0, 6.0)}
    resumen_alt = []
    for k, r in A.items():
        resumen_alt.append({"instrumento": k, "moneda": MONEDA[k], "liquidez": LIQUIDEZ[k], "esperado": round(float(r.mean()), 4),
                            "p5": round(float(np.percentile(r, 5)), 4), "p50": round(float(np.median(r)), 4),
                            "prob_perder_vs_cero": round(float((r < 0).mean()), 3), "cvar5": round(_cvar(r), 4)})
    q = np.percentile(dev, [5, 25, 50, 75, 95])
    lo, hi = float(np.percentile(dev, 0.5)), float(np.percentile(dev, 99.5))
    hn, hb = np.histogram(np.clip(dev, lo, hi), bins=30, range=(lo, hi))
    out = {
        "generado": dt.datetime.now().isoformat(timespec="seconds"), "hoy": hoy.isoformat(), "hasta": h.isoformat(), "dias": dias,
        "pregunta": "¿En qué conviene tener la liquidez hasta la fecha, medido en dólares?",
        "liquidez_hoy": {k: (round(v) if isinstance(v, float) else v) for k, v in liq.items() if k != "por_grupo"},
        "necesidades": nec,
        "reparto": {"total_liquido_usd": round(total), "reservado_pesos_pico_15d_usd": round(reservado_pesos),
                    "colchon_liquido_por_error_de_proyeccion_usd": round(colchon), "a_optimizar_usd": round(invertible),
                    "regla": "Los pesos del pico de 15 días de sueldos, cargas, impuestos y gastos se tienen en pesos (FCI de dinero, T+0). "
                             "El resto se optimiza; el colchón por el error de la proyección de caja tiene que quedar en algo líquido "
                             "(dólares en cuenta o invertidos a 48 h, o FCI de dinero), no en plazo fijo ni en el sintético."},
        "mercado": mk, "variables_hoy": {k: round(float(v), 4) for k, v in x.items()}, "datos_diarios": diarios,
        "devaluacion": {
            "fuentes_a_3_meses": {k: {"dev": round(v[0], 4), "peso": round(v[1] / tw, 3)} for k, v in fuentes.items()},
            "media_3m_combinada": round(mu3, 4), "desvio_3m_ponderado": round(sd3, 4), "prob_salto_3m": round(p3, 3),
            "prob_salto_historica_3m": round(T["prob_salto_historica"], 3), "umbral_salto": UMBRAL_SALTO,
            "al_horizonte": {"esperada": round(float(dev.mean()), 4), "p5": round(q[0], 4), "p25": round(q[1], 4), "mediana": round(q[2], 4),
                             "p75": round(q[3], 4), "p95": round(q[4], 4), "tc_esperado": round(mk["spot"] * (1 + float(dev.mean())), 1),
                             "tc_mediana": round(mk["spot"] * (1 + q[2]), 1), "tc_p5": round(mk["spot"] * (1 + q[0]), 1),
                             "tc_p95": round(mk["spot"] * (1 + q[4]), 1),
                             "histograma": {"bordes": [round(float(x), 4) for x in hb], "n": [int(x) for x in hn]},
                             "prob_supera_banda": round(float((mk["spot"] * (1 + dev) > mk["banda_superior"]).mean()), 3) if mk.get("banda_superior") else None},
            "precision_walk_forward_3m": {"rmse": {k: round(v, 4) for k, v in T["rmse"].items()}, "rmse_combinado": round(T["rmse_combinado"], 4),
                                          "meses": len(T["walk_forward"])},
            "coeficientes_modelo": T["coef_por_unidad"],
            # aporte de cada variable = coef × (hoy − promedio histórico); base + Σ aportes = modelo entrenado
            "promedio_historico": T["promedio_historico"], "base_modelo": round(float(bF[0]), 4), "modelo_3m": round(float(modelo3), 4),
            "entrenamiento": {"desde": T["desde"], "hasta": T["hasta"], "meses": T["meses_entrenamiento"]}},
        "alternativas_financieras": sorted(resumen_alt, key=lambda z: -z["esperado"]),
        "optimizacion": opt, "sensibilidad_aversion_al_riesgo": sens,
        "cobertura_balance": cobertura_balance(dev, A, opt, mk, dias),
        "alternativas_operativas": operativas(dev, mk, dias),
        "costos": {**PARAM, "nota": "Costos de referencia: confirmarlos con el banco y la ALyC. Ganancias grava igual el interés y la diferencia de cambio (35 %), por eso el orden no cambia antes o después de impuesto."},
        "metodo": __doc__,
    }
    _registrar(out)
    return out


# ------------------------------------------------------------------ seguimiento de errores
def _registrar(o: dict) -> None:
    SALIDA.mkdir(parents=True, exist_ok=True)
    txt = json.dumps(o, ensure_ascii=False, indent=1, default=float)
    if o["dias"] == 90:                     # la corrida diaria de referencia; otras fechas se guardan aparte
        (SALIDA / f"{o['hoy']}.json").write_text(txt, encoding="utf-8")
        (SALIDA / "ultimo.json").write_text(txt, encoding="utf-8")
    else:
        (SALIDA / f"{o['hoy']}_a_{o['hasta']}.json").write_text(txt, encoding="utf-8")
    p = SALIDA / "pronosticos.json"
    L = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    L = [z for z in L if z["hoy"] != o["hoy"]] + [{"hoy": o["hoy"], "spot": o["mercado"]["spot"], "mu3": o["devaluacion"]["media_3m_combinada"],
                                                     "prob_salto": o["devaluacion"]["prob_salto_3m"], "hasta": o["hasta"],
                                                     "dev_esperada_horizonte": o["devaluacion"]["al_horizonte"]["esperada"]}]
    p.write_text(json.dumps(L, ensure_ascii=False, indent=1), encoding="utf-8")


def seguimiento() -> dict:
    """Compara los pronósticos de corridas anteriores que ya vencieron con el dólar que hubo."""
    p = SALIDA / "pronosticos.json"
    if not p.exists():
        return {"vencidos": 0}
    L = json.loads(p.read_text(encoding="utf-8"))
    tc = dict(_serie("bcra_tc_mayorista"))
    hoy = dt.date.today().isoformat()
    filas = []
    for z in L:
        f3 = (dt.date.fromisoformat(z["hoy"]) + dt.timedelta(days=91)).isoformat()
        if f3 <= hoy:
            real = [v for f, v in sorted(tc.items()) if f <= f3]
            if real and z.get("spot"):
                filas.append({"hoy": z["hoy"], "esperada": z["mu3"], "real": real[-1] / z["spot"] - 1})
    if not filas:
        return {"vencidos": 0}
    e = np.array([f["real"] - f["esperada"] for f in filas])
    out = {"vencidos": len(filas), "sesgo_3m": float(e.mean()), "rmse_3m": float(math.sqrt((e ** 2).mean())), "ultimos": filas[-10:]}
    (SALIDA / "seguimiento.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


# ------------------------------------------------------------------ backtest de la regla
def backtest() -> dict:
    """Cada mes desde 2017, con lo que se sabía en ese momento: pesos en FCI o dólares invertidos, según E + λ·CVaR5 del carry a
    3 meses con los errores de pronóstico conocidos hasta entonces. Se prueba con λ = 0, 1, 3 y 6 contra siempre dólares y
    siempre pesos; así se ve qué aversión al riesgo habría funcionado mejor."""
    M = panel()
    T = entrenar(M)
    E = T["walk_forward"]
    costo = (PARAM["spread_cambio_empresa"] + PARAM["idc"]) * 2
    res = {}
    for lam in (0.0, 1.0, 3.0, 6.0):
        acc, acc_p, acc_u, en = 1.0, 1.0, 1.0, 0
        estado = "usd"
        for k, m in enumerate(E.index):
            if pd.isna(M.loc[m, "dev1"]):
                continue
            conocidos = E.iloc[: max(k - 2, 0)]
            i_fci = max(float(M.loc[m, "badlar"]) - PARAM["fci_pesos_spread"], 0) / 12
            usd_m = PARAM["usd_invertido_tasa"] / 12
            if len(conocidos) >= 12:
                r = (conocidos.real - conocidos.combinado).values
                dev3 = np.maximum(E.loc[m, "combinado"] + r - r.mean(), -0.3)
                car = (1 + i_fci) ** 3 / (1 + dev3) - 1
                obj_p = car.mean() + lam * min(_cvar(car), 0)
                obj_u = (1 + usd_m) ** 3 - 1
                quiero = "pesos" if obj_p > obj_u + costo else "usd"
            else:
                quiero = "usd"
            r_p = (1 + i_fci) / (1 + M.loc[m, "dev1"]) - 1
            if quiero != estado:
                acc *= 1 - costo / 2
                estado = quiero
            acc *= 1 + (r_p if estado == "pesos" else usd_m)
            en += estado == "pesos"
            acc_p *= 1 + r_p
            acc_u *= 1 + usd_m
        res[f"lambda_{lam:g}"] = {"un_dolar_termina_en": round(acc, 3), "meses_en_pesos": en}
    res["siempre_dolares_invertidos"] = round(acc_u, 3)
    res["siempre_pesos_fci"] = round(acc_p, 3)
    return {"desde": E.index[0], "hasta": E.index[-1], "meses": len(E), "resultados": res,
            "nota": "Rendimiento mensual real de la decisión (dólares al 3,5 % anual o pesos en FCI con la devaluación oficial del mes), "
                    "con el costo de cambiar de moneda cada vez que la regla cambia de lado."}


def backtest_cache() -> dict:
    p = SALIDA / "backtest.json"
    if p.exists():
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("generado", "")[:10] == dt.date.today().isoformat():
            return d
    d = {"generado": dt.datetime.now().isoformat(timespec="seconds"), **backtest()}
    SALIDA.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


def leer(hasta: str | None = None) -> dict:
    p = SALIDA / "ultimo.json"
    if p.exists() and not hasta:
        d = json.loads(p.read_text(encoding="utf-8"))
        hoy = dt.date.today()
        if d.get("hoy") == hoy.isoformat() and d.get("hasta") == (hoy + dt.timedelta(days=90)).isoformat():
            return d
    return calcular(hasta)


if __name__ == "__main__":
    o = calcular(sys.argv[1] if len(sys.argv) > 1 else None)
    d = o["devaluacion"]
    print("Horizonte", o["hasta"], o["dias"], "días · spot", o["mercado"]["spot"])
    print("Fuentes 3m:", {k: (v["dev"], v["peso"]) for k, v in d["fuentes_a_3_meses"].items()})
    print("Media 3m", d["media_3m_combinada"], "σ", d["desvio_3m_ponderado"], "P(salto)", d["prob_salto_3m"], "hist", d["prob_salto_historica_3m"])
    print("Al horizonte", d["al_horizonte"])
    print("RMSE walk-forward", d["precision_walk_forward_3m"])
    print("Reparto", o["reparto"])
    for a in o["alternativas_financieras"]:
        print("  ", a)
    print("Óptimo", json.dumps(o["optimizacion"], ensure_ascii=False))
    print("Sensibilidad", json.dumps(o["sensibilidad_aversion_al_riesgo"], ensure_ascii=False))
    print("Backtest", json.dumps(backtest(), ensure_ascii=False))
