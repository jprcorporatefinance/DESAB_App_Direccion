"""Beta país y R² del riesgo país (Pereiro, CAPM híbrido ajustado) con datos de hoy.

    python -X utf8 -m valuacion.beta_pais        -> valuacion/datos/beta_pais.json

Pereiro (2002), ec. 3.10:  CE = Rf + RC + βpaís · βGG · (RM − Rf) · (1 − R²)
  · βpaís: pendiente de los retornos mensuales en USD de la bolsa argentina contra el S&P 500.
  · R²:    parte de la volatilidad de la bolsa argentina que explica el riesgo país. (1 − R²) achica la prima de mercado
           para no contar dos veces el riesgo argentino que ya entra con el EMBI. NO es el R² del Merval contra el S&P 500.
Datos: bolsa argentina en USD = ETF ARGT (MSCI Argentina, NYSE Arca, precio ajustado por dividendos); S&P 500 (^GSPC);
ambos mensuales de Yahoo Finance. EMBI Argentina mensual del BI (desab_bi/datos/macro/riesgo_pais.csv).
R² principal: retornos mensuales de ARGT contra la variación mensual del EMBI. Control: volatilidad móvil de 12 meses
contra el nivel del EMBI. Si Yahoo no responde se usa el último JSON guardado; si no hay ninguno, los valores del libro
(βpaís 1, R² 0,44, datos 1994–2000).
Ojo: el MSCI Argentina tiene mucho peso de empresas que cotizan en EE.UU. (p. ej. MercadoLibre), lo que sube la
correlación con el S&P 500 respecto de un Merval en dólares.
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import urllib.request

import numpy as np
import pandas as pd

AQUI = pathlib.Path(__file__).resolve().parent
SALIDA = AQUI / "datos" / "beta_pais.json"
BI = AQUI.parent.parent / "desab-clarion-mcp" / "desab_bi" / "datos"
LIBRO = {"beta_pais": 1.0, "r2": 0.44, "fuente": "Pereiro (2002), Apéndice A, Argentina 1994–2000 (sin datos nuevos)"}
URL = "https://query1.finance.yahoo.com/v8/finance/chart/{s}?interval=1mo&period1=1293840000&period2={p2}&includeAdjustedClose=true"


def _yahoo(sym: str) -> pd.Series:
    url = URL.format(s=sym, p2=int(dt.datetime.now().timestamp()))
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    r = json.loads(urllib.request.urlopen(req, timeout=40).read().decode())["chart"]["result"][0]
    if r["meta"].get("dataGranularity") != "1mo":
        raise ValueError(f"{sym}: granularidad {r['meta'].get('dataGranularity')}")
    ts = pd.to_datetime(r["timestamp"], unit="s").strftime("%Y-%m")
    s = pd.Series(r["indicators"]["adjclose"][0]["adjclose"], index=ts, dtype=float).dropna()
    return s[~s.index.duplicated(keep="first")]


def _embi() -> pd.Series:
    e = pd.read_csv(BI / "macro" / "riesgo_pais.csv")
    e.columns = ["mes", "v"]
    return e.set_index(e.mes.astype(str).str[:7]).v.astype(float)


def _ols(y, x):
    X = np.column_stack([np.ones(len(x)), x])
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    res = y - X @ b
    se = float(np.sqrt(res.var(ddof=2) / ((x - x.mean()) ** 2).sum()))
    return float(b[1]), se, float(1 - res.var() / y.var())


def estimar() -> dict:
    ar, sp, em = _yahoo("ARGT"), _yahoo("%5EGSPC"), _embi()
    hoy = dt.date.today().strftime("%Y-%m")
    df = pd.DataFrame({"ar": ar, "sp": sp, "embi": em}).dropna().sort_index()
    df = df[df.index < hoy]                               # sólo meses cerrados
    r = pd.DataFrame({"ar": np.log(df.ar).diff(), "sp": np.log(df.sp).diff(), "de": df.embi.diff() / 1e4}).dropna()
    ventanas = {}
    for nom, sub in [("completa", r), ("desde_2016", r[r.index >= "2016-07"])]:
        b, se, r2_sp = _ols(sub.ar.values, sub.sp.values)
        _, _, r2 = _ols(sub.ar.values, sub.de.values)
        vol = sub.ar.rolling(12).std().dropna() * np.sqrt(12)
        _, _, r2v = _ols(vol.values, df.embi.reindex(vol.index).values)
        ventanas[nom] = dict(desde=sub.index[0], hasta=sub.index[-1], n=len(sub), beta_pais=b, se_beta=se, r2=r2, r2_vol_nivel=r2v,
                             r2_argentina_sp500=r2_sp, rho_argentina_sp500=float(np.corrcoef(sub.ar, sub.sp)[0, 1]),
                             vol_argentina=float(sub.ar.std() * np.sqrt(12)), vol_sp500=float(sub.sp.std() * np.sqrt(12)))
    v = ventanas["completa"]
    return dict(generado=dt.datetime.now().isoformat(timespec="seconds"), beta_pais=v["beta_pais"], r2=v["r2"], ventanas=ventanas,
                fuente=(f"Yahoo Finance mensual: ARGT y ^GSPC (precio ajustado); EMBI de {BI / 'macro' / 'riesgo_pais.csv'}; "
                        f"{v['desde']} a {v['hasta']}, {v['n']} meses"),
                metodo=__doc__)


def generar() -> dict:
    d = estimar()
    SALIDA.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


def leer() -> dict:
    """Lo guardado; si no hay, intenta estimar; si falla, los valores del libro."""
    if SALIDA.exists():
        return json.loads(SALIDA.read_text(encoding="utf-8"))
    try:
        return generar()
    except Exception as e:  # noqa: BLE001
        return {**LIBRO, "error": str(e)}


if __name__ == "__main__":
    d = generar()
    for k, v in d["ventanas"].items():
        print(f"{k:11} {v['desde']}–{v['hasta']} n {v['n']}: βpaís {v['beta_pais']:.2f} (±{v['se_beta']:.2f})  R² riesgo país {v['r2']:.2f}"
              f"  (vol/nivel {v['r2_vol_nivel']:.2f})  ρ AR–S&P {v['rho_argentina_sp500']:.2f}")
