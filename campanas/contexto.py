"""Contexto de cada campaña: clima y humedad del suelo por plaza, cosecha recibida (kilos, humedad y secado), mercados de
granos e insumos, macroeconomía, y las interrelaciones históricas entre la venta y cada factor."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import datos as D
from . import motor as M

MACRO = [  # id, nombre, unidad, cómo se resume en la ventana
    ("bcra_tasa_documentos", "Tasa de documentos a sola firma (TNA)", "%", "media"),
    ("bcra_badlar", "Tasa BADLAR (TNA)", "%", "media"),
    ("bcra_inflacion_mensual", "Inflación mensual (IPC)", "%", "media"),
    ("bcra_rem_inflacion_12m", "Inflación esperada 12 meses (REM)", "%", "media"),
    ("bcra_tc_mayorista", "Dólar mayorista", "$", "media"),
    ("brecha", "Brecha CCL / oficial", "%", "media"),
    ("bcra_itcrm", "Tipo de cambio real multilateral", "índice", "media"),
    ("riesgo_pais", "Riesgo país (EMBI)", "pb", "media"),
    ("indec_emae", "Actividad económica (EMAE)", "índice", "media"),
    ("indec_emae_agro", "Actividad agropecuaria (EMAE agro)", "índice", "media"),
    ("indec_salarios", "Índice de salarios", "índice", "media"),
    ("indec_empleo_privado", "Asalariados registrados del sector privado (SIPA)", "miles", "media"),
    ("indec_desocupacion", "Tasa de desocupación (EPH)", "%", "media"),
    ("indec_remuneracion_privada", "Remuneración promedio privada registrada", "$", "media"),
    ("indec_ipi_agroquimicos", "Producción de agroquímicos (IPI)", "índice", "media"),
    ("bcra_prestamos_privados", "Préstamos al sector privado (en $)", "M$", "media"),
    ("bcra_tasa_prendarios", "Tasa de préstamos prendarios", "%", "media"),
]
MERCADOS = [("wb_soja", "Soja (USD/t, Banco Mundial)"), ("wb_maiz", "Maíz (USD/t)"), ("wb_trigo", "Trigo (USD/t)"),
            ("wb_urea", "Urea (USD/t)"), ("wb_dap", "DAP (USD/t)"), ("wb_brent", "Petróleo Brent (USD/bbl)")]


def _brecha() -> pd.Series:
    a, b = D.serie("usd_ccl"), D.serie("usd_oficial")
    if a.empty or b.empty:
        return pd.Series(dtype=float)
    j = pd.concat([a, b], axis=1, keys=["c", "o"]).dropna()
    return (j.c / j.o - 1) * 100


def _s(sid):
    return _brecha() if sid == "brecha" else D.serie(sid)


def _media(s: pd.Series, d0, d1):
    x = s[(s.index >= d0) & (s.index < d1)]
    if x.empty:   # mensual que todavía no publicó: último dato anterior al fin de la ventana
        x = s[s.index < d1].tail(1)
    return float(x.mean()) if len(x) else None


def _normal(s: pd.Series, d0, d1, desde=2001, func="sum"):
    vals = []
    for k in range(desde, d0.year):
        a, b = d0 - pd.DateOffset(years=d0.year - k), d1 - pd.DateOffset(years=d0.year - k)
        x = s[(s.index >= a) & (s.index < b)]
        if len(x) > 0.8 * (b - a).days:
            vals.append(x.sum() if func == "sum" else x.mean())
    return float(np.mean(vals)) if vals else None


def clima(w: dict) -> list[dict]:
    """Por plaza: lluvia de la ventana y de los 90 días previos (siembra) contra la normal, y humedad del suelo 0–28 cm."""
    d0, d1, _, _ = w["_d"]
    pre = d0 - pd.Timedelta(days=90)
    out = []
    for p in D.geo():
        ll, su, sp = D.serie(f"clima_lluvia:{p}"), D.serie(f"suelo_0_28:{p}"), D.serie(f"suelo_28_100:{p}")
        r = {"plaza": p}
        if not ll.empty:
            r["lluvia"] = float(ll[(ll.index >= d0) & (ll.index < d1)].sum()); r["lluvia_normal"] = _normal(ll, d0, d1)
            r["lluvia_previa"] = float(ll[(ll.index >= pre) & (ll.index < d0)].sum()); r["lluvia_previa_normal"] = _normal(ll, pre, d0)
            r["anom_lluvia"] = r["lluvia"] / r["lluvia_normal"] - 1 if r.get("lluvia_normal") else None
            r["anom_lluvia_previa"] = r["lluvia_previa"] / r["lluvia_previa_normal"] - 1 if r.get("lluvia_previa_normal") else None
        if not su.empty:
            ini = su[(su.index >= d0) & (su.index < d0 + pd.Timedelta(days=15))]
            r["suelo_inicio"] = float(ini.mean()) if len(ini) else None
            r["suelo_media"] = _media(su, d0, d1); r["suelo_normal"] = _normal(su, d0, d1, 2010, "mean")
            r["anom_suelo"] = r["suelo_media"] / r["suelo_normal"] - 1 if r.get("suelo_media") and r.get("suelo_normal") else None
            r["suelo_hoy"] = float(su.iloc[-1]); r["suelo_hoy_fecha"] = su.index[-1].date().isoformat()
        if not sp.empty:
            r["suelo_prof_media"] = _media(sp, d0, d1); r["suelo_prof_normal"] = _normal(sp, d0, d1, 2010, "mean")
        out.append(r)
    return out


def mercados(w: dict) -> dict:
    d0, d1, _, _ = w["_d"]
    m = {sid: _media(D.serie(sid), d0, d1) for sid, _ in MERCADOS}
    rel = {}
    if m.get("wb_urea") and m.get("wb_maiz"):
        rel["urea_maiz"] = m["wb_urea"] / m["wb_maiz"]
    if m.get("wb_dap") and m.get("wb_soja"):
        rel["dap_soja"] = m["wb_dap"] / m["wb_soja"]
    return {"precios": m, "relaciones": rel}


def precios_desab(a: pd.DataFrame) -> dict:
    """Precio medio de insumos clave de DESAB en la ventana (USD por unidad) para relacionarlo con el grano."""
    out = {}
    for nom, filt in [("bolsa_maiz", (a.rub == 3) & (a.cultivo == "Maíz")), ("glifosato", a["prod"].str.upper().str.contains("GLIFOSATO")),
                      ("urea", a["prod"].str.upper().str.contains("UREA")), ("gasoil", (a.rub == 5) & a.articulo.str.upper().str.contains("DIESEL"))]:
        x = a[filt & (a.cant > 0)]
        out[nom] = float(x.usd.sum() / x.cant.sum()) if x.cant.sum() > 0 else None
    return out


def macro(w: dict) -> list[dict]:
    d0, d1, _, _ = w["_d"]
    return [{"id": sid, "nombre": n, "unidad": u, "valor": _media(_s(sid), d0, d1)} for sid, n, u, _ in MACRO]


def cosecha(y: int, filtros: dict | None = None) -> dict:
    """Granos recibidos de la cosecha que financia la campaña y (la y−1/y) contra la anterior, por cultivo: kilos,
    productores, humedad media, merma por secado (kilos de merma por humedad sobre kilos) y zarandeo."""
    t = D.granos()
    if t.empty:
        return {"disponible": False}
    plaza = (filtros or {}).get("plaza")
    if plaza:
        t = t[t.plaza == plaza]
    def agg(cod):
        x = t[t.cosecha == cod]
        g = x.groupby("cultivo").agg(kg=("kg", "sum"), mh=("kg_mh", "sum"), mz=("kg_mz", "sum"), hk=("hk", "sum"), kh=("kh", "sum"), prod=("idcli", "nunique"))
        return {c: {"kg": float(r.kg), "productores": int(r["prod"]), "humedad": float(r.hk / r.kh) if r.kh else None,
                    "merma_secado": float(r.mh / r.kg) if r.kg else None, "merma_zarandeo": float(r.mz / r.kg) if r.kg else None} for c, r in g.iterrows()}
    ca, cb, cc = D.nombre_cosecha(y - 1), D.nombre_cosecha(y - 2), D.nombre_cosecha(y)
    return {"disponible": True, "previa_a": ca, "previa_b": cb, "en_curso": cc, "a": agg(ca), "b": agg(cb), "actual": agg(cc),
            "leido": D.estado_clarion().get("leido")}


def granos_por_cliente(y: int) -> pd.DataFrame:
    """Kilos entregados por cliente en la cosecha previa a la campaña y y en la anterior."""
    t = D.granos()
    if t.empty:
        return pd.DataFrame(columns=["kg_a", "kg_b"])
    ca, cb, cc = D.nombre_cosecha(y - 1), D.nombre_cosecha(y - 2), D.nombre_cosecha(y)
    g = t[t.cosecha.isin([ca, cb, cc])].pivot_table(index="idcli", columns="cosecha", values="kg", aggfunc="sum").fillna(0)
    return pd.DataFrame({"kg_a": g.get(ca, 0), "kg_b": g.get(cb, 0), "kg_actual": g.get(cc, 0)})


# ------------------------------------------------------------------ interrelaciones históricas
def _anom_mensual(prefijo: str, desde: int) -> pd.Series:
    vals = []
    for p in D.geo():
        s = D.serie(f"{prefijo}:{p}")
        if s.empty:
            continue
        m = s.resample("MS").sum() if prefijo == "clima_lluvia" else s.resample("MS").mean()
        h = m[m.index.year < pd.Timestamp.today().year]
        clim = h.groupby(h.index.month).mean()
        vals.append(m / m.index.month.map(clim).values - 1)
    return pd.concat(vals, axis=1).mean(axis=1) if vals else pd.Series(dtype=float)


def interrelaciones(rubro=None, plaza=None) -> dict:
    """Correlación (Spearman) entre la variación interanual de la venta trimestral móvil y la de cada factor, con rezagos
    de 0 a 3 meses. Sirve para ver qué se mueve con qué; no prueba causalidad."""
    v = D.ventas()
    if rubro:
        v = v[v.rub == int(rubro)]
    if plaza:
        v = v[v.plaza == plaza]
    vm = v.groupby(v.fecha.dt.to_period("M").dt.to_timestamp()).usd.sum()
    vm = vm[vm.index >= "2014-01-01"]
    vm = vm[vm.index < D.corte().to_period("M").to_timestamp()]
    q = vm.rolling(3).sum(); y = np.log(q / q.shift(12))
    fac = {}
    ll = _anom_mensual("clima_lluvia", 2001)
    if not ll.empty:
        fac["Lluvia (anomalía, 3 meses)"] = ll.rolling(3).mean()
    su = _anom_mensual("suelo_0_28", 2010)
    if not su.empty:
        fac["Humedad del suelo (anomalía)"] = su.rolling(3).mean()
    def yoy(sid, how="mean"):
        s = _s(sid)
        if s.empty:
            return None
        m = s.resample("MS").mean()
        return np.log(m / m.shift(12))
    for sid, n in [("wb_soja", "Precio de la soja (interanual)"), ("wb_maiz", "Precio del maíz (interanual)"), ("wb_urea", "Precio de la urea (interanual)"),
                   ("bcra_itcrm", "Tipo de cambio real (interanual)"), ("indec_emae_agro", "Actividad agropecuaria (interanual)"),
                   ("indec_emae", "Actividad económica (interanual)"), ("indec_salarios", "Salarios (interanual)"),
                   ("indec_empleo_privado", "Empleo privado registrado (interanual)")]:
        x = yoy(sid)
        if x is not None:
            fac[n] = x
    td, inf = _s("bcra_tasa_documentos"), _s("bcra_inflacion_mensual")
    if not td.empty and not inf.empty:
        tm = td.resample("MS").mean(); im = inf.resample("MS").mean()
        real = (1 + tm / 100 / 12) / (1 + im / 100) - 1
        fac["Tasa real mensual (documentos − inflación)"] = real * 12
    br = _brecha()
    if not br.empty:
        fac["Brecha cambiaria"] = br.resample("MS").mean()
    # cosecha recibida del mes (interanual)
    t = D.granos()
    if not t.empty:
        km = t.groupby(pd.to_datetime(t.ym + "-01")).kg.sum().resample("MS").sum()
        km = km.rolling(3).sum(); fac["Granos recibidos (interanual, 3 meses)"] = np.log((km + 1) / (km.shift(12) + 1))
    filas = []
    for n, f in fac.items():
        mejor = None
        for lag in range(0, 4):
            j = pd.concat([y, f.shift(lag)], axis=1, keys=["y", "x"]).replace([np.inf, -np.inf], np.nan).dropna()
            if len(j) < 24:
                continue
            r = float(j.y.rank().corr(j.x.rank()))
            if mejor is None or abs(r) > abs(mejor["r"]):
                mejor = {"factor": n, "r": r, "rezago": lag, "n": len(j), "signif": abs(r) > 2 / np.sqrt(len(j))}
        if mejor:
            filas.append(mejor)
    filas.sort(key=lambda x: -abs(x["r"]))
    return {"filas": filas, "metodo": "Spearman entre la variación interanual (log) de la venta de 3 meses móviles y cada factor; "
                                       "se elige el rezago de 0 a 3 meses con mayor correlación. Significativa si |r| > 2/√n. "
                                       "Correlación no es causa: es una pista para investigar."}
