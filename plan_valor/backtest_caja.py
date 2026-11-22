"""Prueba de métodos para la capa ESTIMADA de la caja (lo que todavía no tiene comprobante), familia por familia, en USD.

Historia: caja real diaria por familia desde julio de 2010 (datos/tesoreria_pronostico/historia.sqlite, el mayor de caja y bancos de
Clarion; montos con signo en USD). Prueba honesta: en cada cierre de mes desde 2012, cada método pronostica los 6 meses siguientes
sólo con lo conocido a ese cierre, y se compara contra lo real.

Familias (las mismas que estima tesoreria/caja_causal.py):
  clientes     CLI + VALC + VALR + VALT   cobranzas (transferencias, cheques y cupones depositados)
  proveedores  PRO + CPR                  pagos a proveedores y débito de cheques propios
  sueldos SUE · impuestos FIS · gastos GAS · otros OTR
Métodos: vigente (½ · año anterior × tendencia 12 m + ½ · promedio 3 meses, el que usa hoy la caja), anio_anterior, tendencia (año
anterior × tendencia 12 m), media3, media12, perfil3 (nivel de 12 meses × perfil estacional de 3 años), holt_winters y mezcla
(promedio de tendencia, perfil3 y media3).
Métrica principal: error absoluto del acumulado de los 6 meses (lo que importa para la liquidez); desempata el error mensual.

    python -X utf8 -m plan_valor.backtest_caja      -> plan_valor/datos/backtest_caja.json
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sqlite3
import warnings
from collections import defaultdict

import numpy as np

AQUI = pathlib.Path(__file__).parent
DAT = AQUI / "datos"
HIST = AQUI.parent / "datos" / "tesoreria_pronostico" / "historia.sqlite"
FAMILIAS = {"clientes": ("CLI", "VALC", "VALR", "VALT"), "proveedores": ("PRO", "CPR"), "sueldos": ("SUE",), "impuestos": ("FIS",),
            "gastos": ("GAS",), "otros": ("OTR",)}
METODOS = ["vigente", "anio_anterior", "tendencia", "media3", "media12", "perfil3", "holt_winters", "mezcla"]
H = 6


def series() -> tuple[list[str], dict]:
    c = sqlite3.connect(HIST)
    filas = c.execute("SELECT substr(fecha,1,7) ym, fam, SUM(usd) FROM mov GROUP BY 1, 2").fetchall()
    ult = c.execute("SELECT MAX(fecha) FROM mov").fetchone()[0]
    yms = sorted({r[0] for r in filas if r[0] < ult[:7]})                     # sólo meses completos
    fam_de = {f: k for k, fs in FAMILIAS.items() for f in fs}
    s = {k: defaultdict(float) for k in FAMILIAS}
    for ym, fam, u in filas:
        if fam in fam_de and ym in yms:
            s[fam_de[fam]][ym] += u or 0.0
    return yms, {k: np.array([v.get(m, 0.0) for m in yms]) for k, v in s.items()}


def pronostico(y: np.ndarray, t: int, h: int, metodo: str) -> float:
    """Monto del mes t+h con lo conocido hasta t (índices de meses)."""
    ly = y[t + h - 12]
    u12, l12 = y[t - 11: t + 1].sum(), y[t - 23: t - 11].sum()
    tr = float(np.clip(u12 / l12, 0.5, 2.0)) if u12 * l12 > 0 else 1.0
    a3 = y[t - 2: t + 1].mean()
    if metodo == "vigente":
        return 0.5 * ly * tr + 0.5 * a3
    if metodo == "anio_anterior":
        return ly
    if metodo == "tendencia":
        return ly * tr
    if metodo == "media3":
        return a3
    if metodo == "media12":
        return y[t - 11: t + 1].mean()
    if metodo == "perfil3":
        tot = [y[t - 11 - 12 * k: t + 1 - 12 * k].sum() for k in range(3)]
        sh = [y[t + h - 12 * (k + 1)] / tot[k] for k in range(3) if tot[k]]
        return u12 * (np.mean(sh) if sh else 1 / 12)
    if metodo == "mezcla":
        return (pronostico(y, t, h, "tendencia") + pronostico(y, t, h, "perfil3") + a3) / 3
    raise ValueError(metodo)


def _hw(y, t):
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            return np.asarray(ExponentialSmoothing(y[: t + 1], trend="add", damped_trend=True, seasonal="add", seasonal_periods=12,
                                                   initialization_method="estimated").fit().forecast(H), float)
        except Exception:
            return np.array([y[t + h - 12] for h in range(1, H + 1)])


def probar() -> dict:
    yms, S = series()
    origenes = [t for t in range(35, len(yms) - H)]                           # 3 años de historia, 6 meses para comparar
    out = {"generado": dt.datetime.now().isoformat(timespec="seconds"), "moneda": "USD", "meses": [yms[origenes[0]], yms[origenes[-1]]],
           "cortes": len(origenes), "familias": {}, "metodo": __doc__}
    for fam, y in S.items():
        err6 = {m: [] for m in METODOS}
        errm = {m: [] for m in METODOS}
        anual_ej = {m: defaultdict(list) for m in METODOS}
        for t in origenes:
            real = y[t + 1: t + 1 + H]
            hw = _hw(y, t)
            for m in METODOS:
                f = hw if m == "holt_winters" else np.array([pronostico(y, t, h, m) for h in range(1, H + 1)])
                err6[m].append(abs(f.sum() - real.sum()))
                errm[m].append(np.abs(f - real).mean())
                anual_ej[m][int(yms[t][:4]) + (int(yms[t][5:7]) >= 7)].append(abs(f.sum() - real.sum()))
        filas = []
        for m in METODOS:
            filas.append({"metodo": m, "error_6m_mediano_musd": float(np.median(err6[m])) / 1e6, "error_6m_medio_musd": float(np.mean(err6[m])) / 1e6,
                          "error_mensual_medio_musd": float(np.mean(errm[m])) / 1e6,
                          "error_6m_ult3ej_musd": float(np.median([e for ej, es in anual_ej[m].items() if ej >= 2024 for e in es] or [np.nan])) / 1e6,
                          "por_ej": {ej: round(float(np.median(es)) / 1e6, 3) for ej, es in sorted(anual_ej[m].items())}})
        filas.sort(key=lambda r: (r["error_6m_mediano_musd"], r["error_mensual_medio_musd"]))
        vig = next(r for r in filas if r["metodo"] == "vigente")
        out["familias"][fam] = {"ganador": filas[0]["metodo"], "mejora_vs_vigente_musd": vig["error_6m_mediano_musd"] - filas[0]["error_6m_mediano_musd"],
                                "flujo_medio_mensual_musd": float(np.abs(y[-24:]).mean()) / 1e6, "metodos": filas}
    DAT.mkdir(exist_ok=True)
    (DAT / "backtest_caja.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    o = probar()
    print("cortes", o["cortes"], o["meses"])
    for fam, v in o["familias"].items():
        m = {r["metodo"]: r for r in v["metodos"]}
        g = m[v["ganador"]]
        print(f"{fam:12s} gana {v['ganador']:13s} error 6 m {g['error_6m_mediano_musd']:.2f} M (vigente {m['vigente']['error_6m_mediano_musd']:.2f}; "
              f"año anterior {m['anio_anterior']['error_6m_mediano_musd']:.2f}) · flujo mensual {v['flujo_medio_mensual_musd']:.2f} M · últ. 3 EJ {g['error_6m_ult3ej_musd']:.2f}")
