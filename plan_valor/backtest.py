"""Prueba de métodos de estimación del presupuesto sobre la historia real de DESAB (EJ11–EJ26), en USD.

Prueba honesta (walk-forward): para cada ejercicio de prueba, el método sólo ve lo real hasta el junio anterior y pronostica los doce
meses del ejercicio. Se compara contra lo real de Clarion (estado de resultados de gestión, pentagono/resultados.py).

Líneas que se pronostican: ventas, costo de ventas, bonificaciones y otros ingresos, gastos variables, fijos y semifijos, amortizaciones
y resultados financieros. Los niveles (utilidad bruta, marginal, EBITDA, EBIT, EBT, utilidad neta) se arman sumando las líneas.

Métodos:
  anio_anterior        el mismo mes del ejercicio anterior
  tendencia            el mismo mes del año anterior × (últimos 12 meses ÷ los 12 anteriores), acotado a [0,5; 2]
  perfil3              nivel de los últimos 12 meses × perfil estacional promedio de los últimos 3 ejercicios
  media12              promedio de los últimos 12 meses (sin estacionalidad)
  holt_winters         suavizado exponencial con tendencia amortiguada y estacionalidad aditiva de 12 meses
  proporcion_ventas    (sólo líneas que no son ventas) % de la venta del mismo mes en los últimos 3 ejercicios × ventas
                       pronosticadas con perfil3
  proporcion12         (líneas que no son ventas) % de la venta de los últimos 12 meses × ventas pronosticadas con la mezcla
  mezcla               promedio de tendencia, perfil3 y holt_winters
  compuesto            (niveles) cada línea con su método ganador, y el nivel como suma de las líneas
Métrica: WAPE = Σ|pronóstico − real| ÷ Σ|real| de los 12 meses (error mensual) y error del total del ejercicio (anual).
El ganador es el de menor error anual mediano (el presupuesto se juzga por el total del ejercicio); el WAPE mensual desempata.

    python -X utf8 -m plan_valor.backtest        -> plan_valor/datos/backtest_presupuesto.json
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import warnings

import numpy as np

AQUI = pathlib.Path(__file__).parent
DAT = AQUI / "datos"
LINEAS = ["Ventas", "Costo de ventas", "Bonificaciones y otros ingresos", "Gastos variables", "Gastos fijos",
          "Gastos semifijos y no recurrentes", "Amortizaciones", "Resultados financieros"]
NIVELES = {"Ventas": ["Ventas"], "Utilidad bruta": ["Ventas", "Costo de ventas"],
           "Utilidad marginal": ["Ventas", "Costo de ventas", "Bonificaciones y otros ingresos", "Gastos variables"],
           "Gastos fijos (estructura)": ["Gastos fijos", "Gastos semifijos y no recurrentes"],
           "EBITDA": ["Ventas", "Costo de ventas", "Bonificaciones y otros ingresos", "Gastos variables", "Gastos fijos", "Gastos semifijos y no recurrentes"],
           "EBIT": ["Ventas", "Costo de ventas", "Bonificaciones y otros ingresos", "Gastos variables", "Gastos fijos", "Gastos semifijos y no recurrentes", "Amortizaciones"],
           "EBT": LINEAS}
METODOS = ["anio_anterior", "tendencia", "perfil3", "media12", "holt_winters", "proporcion_ventas", "proporcion12", "mezcla"]


def serie_real() -> tuple[list[str], dict]:
    from pentagono import resultados as RS
    d = RS.leer()
    meses = d["meses"]
    fin = [i for i, m in enumerate(meses) if m <= "2026-06"]
    y = {k: np.array([v if v is not None else 0.0 for v in d["real"][k]], float)[: fin[-1] + 1] for k in LINEAS}
    return meses[: fin[-1] + 1], y


def _m(y, t, h, metodo, ventas_f=None, ventas=None):
    """Pronóstico de y en t+h (h = 1..12) con lo conocido hasta t (índices de meses)."""
    if metodo == "anio_anterior":
        return y[t + h - 12]
    if metodo == "tendencia":
        a, b = y[t - 11: t + 1].sum(), y[t - 23: t - 11].sum()
        f = np.clip(a / b, 0.5, 2.0) if b and np.sign(a) == np.sign(b) else 1.0
        return y[t + h - 12] * f
    if metodo == "media12":
        return y[t - 11: t + 1].mean()
    if metodo == "perfil3":
        nivel = y[t - 11: t + 1].sum()
        tot = [y[t - 11 - 12 * k: t + 1 - 12 * k].sum() for k in range(3)]
        sh = [y[t + h - 12 * (k + 1)] / tot[k] for k in range(3) if tot[k] and t + 1 - 12 * k - 12 >= 0]
        return nivel * (np.mean(sh) if sh else 1 / 12)
    raise ValueError(metodo)


def _hw(y, t):
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            m = ExponentialSmoothing(y[: t + 1], trend="add", damped_trend=True, seasonal="add", seasonal_periods=12,
                                     initialization_method="estimated").fit(optimized=True)
            return np.asarray(m.forecast(12), float)
        except Exception:
            return np.array([y[t + h - 12] for h in range(1, 13)])


def pronosticar(y: dict, t: int) -> dict:
    """{método: {línea: array(12)}} con lo conocido hasta el índice t (un junio)."""
    out = {m: {} for m in METODOS}
    vf_perfil = np.array([_m(y["Ventas"], t, h, "perfil3") for h in range(1, 13)])
    for k in LINEAS:
        s = y[k]
        for m in ("anio_anterior", "tendencia", "perfil3", "media12"):
            out[m][k] = np.array([_m(s, t, h, m) for h in range(1, 13)])
        out["holt_winters"][k] = _hw(s, t)
        if k == "Ventas":
            out["proporcion_ventas"][k] = vf_perfil
        else:
            r = []
            for h in range(1, 13):
                num = sum(s[t + h - 12 * (q + 1)] for q in range(3))
                den = sum(y["Ventas"][t + h - 12 * (q + 1)] for q in range(3))
                r.append(num / den if den else 0.0)
            out["proporcion_ventas"][k] = np.array(r) * vf_perfil
        out["mezcla"][k] = (out["tendencia"][k] + out["perfil3"][k] + out["holt_winters"][k]) / 3
    vf_mez = out["mezcla"]["Ventas"]
    for k in LINEAS:
        if k == "Ventas":
            out["proporcion12"][k] = vf_mez
        else:
            den = y["Ventas"][t - 11: t + 1].sum()
            out["proporcion12"][k] = (y[k][t - 11: t + 1].sum() / den if den else 0.0) * vf_mez
    return out


def wape(f, r):
    d = np.abs(r).sum()
    return float(np.abs(f - r).sum() / d) if d else None


def probar() -> dict:
    meses, y = serie_real()
    origenes = [i for i, m in enumerate(meses) if m.endswith("-06") and i >= 35 and i + 12 < len(meses)]   # 3 años de historia
    res = {k: {m: [] for m in METODOS} for k in list(LINEAS) + list(NIVELES)}
    anual = {k: {m: [] for m in METODOS} for k in list(LINEAS) + list(NIVELES)}
    abs_ = {k: {m: [] for m in METODOS + ["compuesto"]} for k in list(LINEAS) + list(NIVELES)}      # error anual en M USD
    detalle = []
    for t in origenes:
        ej = int(meses[t][:4]) + 1
        P = pronosticar(y, t)
        real = {k: y[k][t + 1: t + 13] for k in LINEAS}
        for m in METODOS:
            for k in LINEAS:
                res[k][m].append(wape(P[m][k], real[k]))
                anual[k][m].append(float(abs(P[m][k].sum() - real[k].sum()) / abs(real[k].sum())) if real[k].sum() else None)
                abs_[k][m].append(float(abs(P[m][k].sum() - real[k].sum())) / 1e6)
            for n, comp in NIVELES.items():
                fn, rn = sum(P[m][c] for c in comp), sum(real[c] for c in comp)
                res[n][m].append(wape(fn, rn))
                anual[n][m].append(float(abs(fn.sum() - rn.sum()) / abs(rn.sum())) if rn.sum() else None)
                abs_[n][m].append(float(abs(fn.sum() - rn.sum())) / 1e6)
        detalle.append({"ej": ej, "origen": meses[t]})
    ejs = [d["ej"] for d in detalle]
    # compuesto: el ganador de cada línea (por WAPE mediano) y los niveles como suma
    gan = {k: min(METODOS, key=lambda m: np.median([x for x in res[k][m] if x is not None] or [9])) for k in LINEAS}
    for n in NIVELES:
        res[n]["compuesto"], anual[n]["compuesto"] = [], []
    for t in origenes:
        P = pronosticar(y, t)
        for n, comp in NIVELES.items():
            fn = sum(P[gan[c]][c] for c in comp)
            rn = sum(y[c][t + 1: t + 13] for c in comp)
            res[n]["compuesto"].append(wape(fn, rn))
            anual[n]["compuesto"].append(float(abs(fn.sum() - rn.sum()) / abs(rn.sum())) if rn.sum() else None)
            abs_[n]["compuesto"].append(float(abs(fn.sum() - rn.sum())) / 1e6)

    def resumen(k):
        filas = []
        for m in [x for x in METODOS + ["compuesto"] if x in res[k]]:
            w = [x for x in res[k][m] if x is not None]
            a = [x for x in anual[k][m] if x is not None]
            filas.append({"metodo": m, "wape_mediano": float(np.median(w)) if w else None, "wape_ult5": float(np.median(w[-5:])) if w else None,
                          "error_anual_mediano": float(np.median(a)) if a else None,
                          "error_anual_musd_mediano": float(np.median(abs_[k][m])) if abs_[k].get(m) else None, "por_ej": dict(zip(ejs, [None if x is None else round(x, 4) for x in res[k][m]]))})
        # el presupuesto se juzga por el total del ejercicio y la caja por el mes: se ordena por el error anual y desempata el mensual
        filas.sort(key=lambda r: (r["error_anual_mediano"] if r["error_anual_mediano"] is not None else 9, r["wape_mediano"] or 9))
        return {"ganador": filas[0]["metodo"], "metodos": filas}
    out = {"generado": dt.datetime.now().isoformat(timespec="seconds"), "moneda": "USD", "ejercicios_de_prueba": ejs,
           "lineas": {k: resumen(k) for k in LINEAS}, "niveles": {k: resumen(k) for k in NIVELES}, "ganador_por_linea_mensual": gan, "metodo": __doc__}
    DAT.mkdir(exist_ok=True)
    (DAT / "backtest_presupuesto.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    o = probar()
    print("Ejercicios de prueba:", o["ejercicios_de_prueba"])
    for grupo in ("lineas", "niveles"):
        for k, v in o[grupo].items():
            m = {r["metodo"]: r for r in v["metodos"]}
            g = m[v["ganador"]]
            print(f"{k:38s} gana {v['ganador']:18s} WAPE mensual {g['wape_mediano']:.1%} (últ. 5: {g['wape_ult5']:.1%}) · error anual {g['error_anual_mediano']:.1%}"
                  f" ({g['error_anual_musd_mediano']:.2f} M USD) · año anterior: anual {m['anio_anterior']['error_anual_mediano']:.1%}")
