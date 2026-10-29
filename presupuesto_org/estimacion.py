"""Supuestos base del presupuesto por organigrama: la mejor estimación de cada impulsor con toda la historia y la macro.

Cada partida trae de la propuesta su base (2025/26 mes a mes). Acá se estiman los impulsores que la llevan a 2026/27; después
cada responsable los edita y envía el dato definitivo (los ajustes se aplican encima y la base no se pisa).

1. VENTA de cada plaza × rubro (insumos) y de Combustibles y Granos: tres estimaciones del crecimiento en USD, cada una con su
   ruido medido en la historia (2022/23 en adelante), combinadas por precisión (promedio ponderado por 1/σ²):
     · tendencia: crecimiento medio de los últimos ejercicios cerrados; σ = variabilidad del crecimiento año a año;
     · ritmo del ejercicio: venta de los meses cerrados contra los mismos meses del año anterior; σ = cuánto se equivocó
       ese mismo indicador en ejercicios pasados al predecir el año completo;
     · macro: crecimiento del agro (Presupuesto 2027) + elasticidad × variación del ingreso del productor por tonelada
       (futuros de soja y maíz de cosecha contra el precio de la cosecha anterior); σ fijo de la macro.
2. ESTACIONALIDAD: la base de cada cliente se mezcla con el perfil de varios años de su plaza × rubro. La proporción α se
   estima en la historia: es la que mejor predijo la venta mensual de 2025/26 de cada cliente desde su 2024/25.
3. MARGEN: el de la plaza × rubro (combinación por precisión del último ejercicio, el promedio de varios años y el ritmo
   del ejercicio), más el desvío propio de cada cliente contraído hacia la plaza según su volumen: w = V ÷ (V + V0), con V0
   estimado en la historia (el que mejor predijo el margen 2025/26 de cada cliente desde el de 2024/25).
4. GASTOS en pesos (fijos, semifijos, sueldos, financieros): en USD se mueven con el tipo de cambio real
   (índice de precios ÷ dólar). Por clase de gasto se estima la sensibilidad β con la historia (12 meses móviles, regresión
   contraída hacia 0,8); la proyección de cada mes es la base 2025/26 × (TCR proyectado ÷ TCR del mismo mes de 2025/26)^β,
   corregida por el nivel real de los meses cerrados según su ruido. Los gastos variables siguen a la venta estimada.
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib

import numpy as np
import pandas as pd

import config as C

from . import calculo as K
from . import reglas as RG

AQUI = pathlib.Path(__file__).resolve().parent
IPC_BCRA = AQUI.parent / "cierre" / "datos" / "inflacion_mensual_bcra.csv"

# Escenario macro de fábrica (editable por la Dirección desde la pantalla). Fuentes: REM del BCRA de septiembre de 2026
# (publicado el 6/10/2026), proyecto de Presupuesto 2027 y futuros de granos de A3 Mercados (28/10/2026).
MACRO_DEFECTO = {
    "fuente": "REM BCRA sep-2026 (6/10/2026): inflación oct 1,7 %, nov 1,6 %, dic-26 30,0 % i.a., dic-27 20,5 % i.a.; dólar mayorista "
              "oct $1.545, dic $1.614, ene-27 $1.661, dic-27 $2.015,7; TAMAR 23,5 % TNA; PBI 2027 +2,9 %. Presupuesto 2027: agro +0,9 %. "
              "Futuros A3 28/10/2026: soja may-27 USD 350,3 (cosecha 2026: 326), maíz abr-27 USD 190,5 (cosecha 2026: 185).",
    "meses": {
        "2026-10": {"inflacion": 0.017, "tc": 1545.0, "tamar": 0.2356},
        "2026-11": {"inflacion": 0.016, "tc": 1580.0, "tamar": 0.2350},
        "2026-12": {"inflacion": 0.016, "tc": 1614.0, "tamar": 0.2350},
        "2027-01": {"inflacion": 0.018, "tc": 1661.0, "tamar": 0.2330},
        "2027-02": {"inflacion": 0.016, "tc": 1690.0, "tamar": 0.2300},
        "2027-03": {"inflacion": 0.016, "tc": 1720.0, "tamar": 0.2270},
        "2027-04": {"inflacion": 0.015, "tc": 1751.0, "tamar": 0.2240},
        "2027-05": {"inflacion": 0.014, "tc": 1782.0, "tamar": 0.2210},
        "2027-06": {"inflacion": 0.014, "tc": 1814.0, "tamar": 0.2180},
    },
    "pbi": 0.029, "pbi_agro": 0.009,
    "precio_soja": {"cosecha_anterior": 326.0, "futuro": 350.3}, "precio_maiz": {"cosecha_anterior": 185.0, "futuro": 190.5},
    "peso_soja": 0.6, "elasticidad_ingreso": 0.5, "sigma_macro": 0.10,
}
CLASES_PESOS = ("Gastos: fijo", "Gastos: semifijo y no recurrente", "Amortizaciones", "Resultados financieros")
BETA_PRIOR, BETA_SD = 0.8, 0.3
TAU_NIVEL = 0.15            # cuánto puede cambiar de verdad el nivel de un gasto de un año a otro (para leer los meses cerrados)


# ===================================================================================== macro
def indices(macro: dict, R: dict) -> pd.DataFrame:
    """Por mes: índice de precios, dólar promedio y tipo de cambio real (índice ÷ dólar), real y proyectado."""
    inf = pd.read_csv(IPC_BCRA).set_index("mes").valor.astype(float) / 100
    for m, v in macro["meses"].items():
        if m not in inf.index:
            inf.loc[m] = float(v["inflacion"])
    inf = inf.sort_index()
    ipc = (1 + inf).cumprod()
    T = R["tc"]
    tc = (T.cot * T.peso).groupby(T.ym).sum() / T.peso.groupby(T.ym).sum()
    for m, v in macro["meses"].items():
        if m not in tc.index or m > max(tc.index):
            tc.loc[m] = float(v["tc"])
    tc = tc.sort_index()
    meses = sorted(set(ipc.index) & set(tc.index))
    D = pd.DataFrame({"ipc": ipc.reindex(meses), "tc": tc.reindex(meses)})
    D["tcr"] = D.ipc / D.tc
    D["tcr"] = D.tcr / D.tcr.iloc[-1]
    return D


def prior_ventas(macro: dict, negocio: str) -> tuple[float, float]:
    """Crecimiento esperado por la macro (log) y su σ."""
    s = macro.get("sigma_macro", 0.10)
    if negocio == "Combustibles":
        return float(np.log1p(macro.get("pbi", 0.029))), s
    ps, pm = macro["precio_soja"], macro["precio_maiz"]
    w = macro.get("peso_soja", 0.6)
    ingreso = w * ps["futuro"] / ps["cosecha_anterior"] + (1 - w) * pm["futuro"] / pm["cosecha_anterior"]
    if negocio == "Granos":       # el negocio de granos se mueve con volumen y precio
        return float(np.log1p(macro.get("pbi_agro", 0.009)) + np.log(ingreso)), s
    return float(np.log1p(macro.get("pbi_agro", 0.009)) + macro.get("elasticidad_ingreso", 0.5) * np.log(ingreso)), s


# ===================================================================================== estadística de una serie anual
def _crecimiento(serie: pd.Series, ej: int, k: int, ruido: dict, prior: tuple[float, float]) -> dict:
    """serie: venta mensual (index ym). Devuelve las tres estimaciones, su σ y la combinación por precisión."""
    T = {e: float(serie.reindex(C.meses_ej(e)).fillna(0).sum()) for e in range(ej - 4, ej)}
    Y = {e: float(serie.reindex(C.meses_ej(e)[:k]).fillna(0).sum()) for e in range(ej - 4, ej + 1)}
    gl = [np.log(T[e] / T[e - 1]) for e in range(ej - 3, ej) if T[e] > 20_000 and T[e - 1] > 20_000]
    comp = []
    if gl:
        n = len(gl)
        s2 = float(np.var(gl, ddof=1)) if n > 1 else ruido["tendencia"] ** 2
        s2 = (n * s2 + 4 * ruido["tendencia"] ** 2) / (n + 4)
        comp.append(("tendencia", float(np.mean(gl)), float(np.sqrt(s2 * (1 + 1 / n)))))
    if k and Y[ej] > 5_000 and Y[ej - 1] > 5_000:
        comp.append(("ritmo", float(np.log(Y[ej] / Y[ej - 1])), ruido["ritmo"]))
    comp.append(("macro", prior[0], prior[1]))
    w = np.array([1 / s ** 2 for _, _, s in comp])
    x = float(np.dot(w, [c[1] for c in comp]) / w.sum())
    x = float(np.clip(x, np.log(0.6), np.log(1.5)))
    s_est = float(1 / np.sqrt(w.sum()))
    s_ser = float(np.sqrt(s2)) if gl else ruido["tendencia"]
    s_tot = float(np.sqrt(s_est ** 2 + s_ser ** 2))
    return {"historia": {f"EJ{e % 100}": round(T[e]) for e in sorted(T)}, "ytd": round(Y[ej]), "ytd_anterior": round(Y[ej - 1]),
            "componentes": [{"n": n_, "g": float(np.expm1(v)), "sigma": s, "peso": float(1 / s ** 2 / w.sum())} for n_, v, s in comp],
            "g": float(np.exp(x)), "sigma_estimacion": s_est, "sigma_serie": s_ser, "sigma": s_tot,
            "p10": float(np.exp(x - 1.2816 * s_tot)), "p90": float(np.exp(x + 1.2816 * s_tot))}


def _ruido_ventas(series: dict[tuple, pd.Series], ej: int, k: int) -> dict:
    """σ de la tendencia (crecimiento año a año) y del ritmo de k meses como predictor del año, pooled y ponderado por venta."""
    dt_, dy, wt, wy = [], [], [], []
    for s in series.values():
        T = {e: float(s.reindex(C.meses_ej(e)).fillna(0).sum()) for e in range(ej - 4, ej)}
        Y = {e: float(s.reindex(C.meses_ej(e)[:k]).fillna(0).sum()) for e in range(ej - 4, ej)}
        g = [np.log(T[e] / T[e - 1]) for e in range(ej - 3, ej) if T[e] > 50_000 and T[e - 1] > 50_000]
        if len(g) > 1:
            dt_ += list(np.array(g) - np.mean(g)); wt += [T[ej - 1]] * len(g)
        for e in range(ej - 3, ej):
            if min(T[e], T[e - 1]) > 50_000 and min(Y[e], Y[e - 1]) > 5_000:
                dy.append(np.clip(np.log(Y[e] / Y[e - 1]) - np.log(T[e] / T[e - 1]), -1.5, 1.5)); wy.append(T[e])
    rms = lambda d, w: float(np.sqrt(np.average(np.square(d), weights=w))) if d else 0.25
    return {"tendencia": max(0.05, rms(dt_, wt) * 1.25), "ritmo": max(0.05, rms(dy, wy)) if k else 9.9}


# ===================================================================================== estacionalidad y margen por cliente
def _alfa_estacionalidad(V: pd.DataFrame, ej: int) -> dict:
    """α por rubro: mezcla entre la estacionalidad propia del cliente (año anterior) y la de su plaza × rubro (años
    anteriores) que mejor predijo las participaciones mensuales del último ejercicio cerrado."""
    e1, e0 = ej - 1, ej - 2
    out = {}
    for r, Vr in V.groupby("rubro"):
        perf = {}
        for (ent,), g in Vr[Vr.ej.isin(range(ej - 4, e1))].groupby(["ent"]):
            s = g.groupby(g.ym.map(lambda m: C.meses_ej(C.ejercicio(m)).index(m))).usd.sum().reindex(range(12)).fillna(0).clip(lower=0)
            perf[ent] = s / s.sum() if s.sum() > 0 else None
        a0 = Vr[Vr.ej == e0].groupby(["cli", "ent", "i"]).usd.sum()
        a1 = Vr[Vr.ej == e1].groupby(["cli", "ent", "i"]).usd.sum()
        t0, t1 = a0.groupby(level=[0, 1]).sum(), a1.groupby(level=[0, 1]).sum()
        comunes = [x for x in t0.index.intersection(t1.index) if t0[x] > 2_000 and t1[x] > 2_000 and perf.get(x[1]) is not None]
        if len(comunes) < 20:
            out[r] = 0.5
            continue
        u0 = a0.clip(lower=0).unstack(fill_value=0.0).reindex(columns=range(12), fill_value=0.0)
        u1 = a1.clip(lower=0).unstack(fill_value=0.0).reindex(columns=range(12), fill_value=0.0)
        O = u0.loc[comunes].values; Y = u1.loc[comunes].values
        O = O / np.where(O.sum(1, keepdims=True) > 0, O.sum(1, keepdims=True), 1)
        Y = Y / np.where(Y.sum(1, keepdims=True) > 0, Y.sum(1, keepdims=True), 1)
        Pf = np.array([perf[x[1]].values for x in comunes])
        W = np.array([t1[x] for x in comunes])
        err = {round(float(a), 1): float(np.dot(W, np.square((1 - a) * O + a * Pf - Y).sum(1))) for a in np.linspace(0, 1, 11)}
        out[r] = min(err, key=err.get)
    return out


def _v0_margen(V: pd.DataFrame, ej: int) -> float:
    """Volumen V0 de la contracción del margen de cada cliente hacia su plaza × rubro (el que mejor predijo 2025/26)."""
    e1, e0 = ej - 1, ej - 2
    a = V[V.ej.isin([e0, e1])].groupby(["cli", "ent", "rubro", "ej"])[["usd", "costo"]].sum()
    pr = V[V.ej == e0].groupby(["ent", "rubro"])[["usd", "costo"]].sum()
    mp = (1 - pr.costo / pr.usd).where(pr.usd > 0)
    filas = []
    for (cli, ent, rub), g in a.groupby(level=[0, 1, 2]):
        g = g.droplevel([0, 1, 2])
        if e0 in g.index and e1 in g.index and g.loc[e0].usd > 1_000 and g.loc[e1].usd > 1_000 and (ent, rub) in mp.index:
            m0, m1 = 1 - g.loc[e0].costo / g.loc[e0].usd, 1 - g.loc[e1].costo / g.loc[e1].usd
            filas.append((g.loc[e0].usd, np.clip(m0, -0.2, 0.5), np.clip(m1, -0.2, 0.5), mp[(ent, rub)], g.loc[e1].usd))
    if len(filas) < 50:
        return 50_000.0
    F = np.array(filas)
    err = {}
    for v0 in (5e3, 10e3, 20e3, 35e3, 50e3, 75e3, 100e3, 150e3, 250e3, 500e3, 1e6, 2e6, 5e6):
        w = F[:, 0] / (F[:, 0] + v0)
        pred = F[:, 3] + w * (F[:, 1] - F[:, 3])
        err[v0] = float(np.average(np.square(pred - F[:, 2]), weights=F[:, 4]))
    return float(min(err, key=err.get))


def _margen_er(g: pd.DataFrame, ej: int, k: int) -> dict:
    """Margen de la plaza × rubro: último ejercicio, promedio de varios años y ritmo del ejercicio, por precisión."""
    mb = {}
    for e in range(ej - 4, ej):
        x = g[g.ej == e]
        if x.usd.sum() > 20_000:
            mb[e] = float(1 - x.costo.sum() / x.usd.sum())
    if not mb:
        return {"mb": None}
    vals = np.array(list(mb.values()))
    sd_b = float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.02
    sd_b = max(sd_b, 0.005)
    comp = [("último ejercicio", mb[max(mb)], sd_b * np.sqrt(2)), ("promedio de varios años", float(vals.mean()), sd_b * np.sqrt(1 + 1 / len(vals)))]
    y1 = g[(g.ej == ej) & g.i.lt(k)]; y0 = g[(g.ej == ej - 1) & g.i.lt(k)]
    if k and y1.usd.sum() > 10_000 and y0.usd.sum() > 10_000 and (ej - 1) in mb:
        d = (1 - y1.costo.sum() / y1.usd.sum()) - (1 - y0.costo.sum() / y0.usd.sum())
        comp.append(("ritmo del ejercicio", mb[ej - 1] + float(d), max(0.01, sd_b)))
    w = np.array([1 / s ** 2 for *_, s in comp])
    x = float(np.dot(w, [c[1] for c in comp]) / w.sum())
    return {"mb": float(np.clip(x, -0.05, 0.4)), "mb_anterior": mb.get(ej - 1), "historia": {f"EJ{e % 100}": v for e, v in mb.items()},
            "componentes": [{"n": n, "mb": v, "sigma": s, "peso": float(1 / s ** 2 / w.sum())} for n, v, s in comp]}


# ===================================================================================== gastos en pesos
def _beta_clase(df: pd.DataFrame, D: pd.DataFrame) -> dict:
    """Sensibilidad del gasto en USD al tipo de cambio real, por clase (línea × sueldo), con 12 meses móviles por entidad."""
    out = {}
    lt = np.log(D.tcr.rolling(12).mean())
    for (ler, sue), g in df.groupby(["ler", "sueldo"]):
        if ler not in CLASES_PESOS and not sue:
            continue
        xs, ys = [], []
        for e, ge in g.groupby("entidad"):
            s = -ge.groupby("ym").usd.sum()
            s = s.reindex(D.index).fillna(0.0)
            r = s.rolling(12).sum()
            ok = (r > 1_000) & lt.notna() & (s.index <= df.ym.max())
            if ok.sum() < 12:
                continue
            y = np.log(r[ok]); x = lt[ok]
            ys += list(y - y.mean()); xs += list(x - x.mean())
        if len(xs) < 24:
            out[(ler, bool(sue))] = {"beta": BETA_PRIOR, "se": None, "n": len(xs)}
            continue
        xs, ys = np.array(xs), np.array(ys)
        b = float(np.dot(xs, ys) / np.dot(xs, xs))
        res = ys - b * xs
        se = max(0.25, float(np.sqrt(res.var() / np.dot(xs, xs)) * np.sqrt(12)))   # 12 meses móviles: observaciones no independientes
        w1, w0 = 1 / se ** 2, 1 / BETA_SD ** 2
        out[(ler, bool(sue))] = {"beta": float(np.clip((b * w1 + BETA_PRIOR * w0) / (w1 + w0), 0.0, 1.0)), "beta_datos": b, "se": se, "n": len(xs)}
    return out


# ===================================================================================== re-estimación de la propuesta
def reestimar(P: dict, X: dict, R: dict, macro: dict) -> dict:
    meta, parts = P["meta"], P["partidas"]
    ej, M = meta["ej"], meta["meses"]
    nr = len(meta["real"]); k = nr
    b = np.arange(12) >= nr
    D = indices(macro, R)
    # ---------- ventas de insumos por plaza × rubro
    V = R["ventas"].copy()
    V["ent"] = V.suc.map(C.S2P)
    V = V[V.ent.notna() & V.rub.isin([1, 2, 3, 4]) & (V.ym <= meta["cerrado"])].copy()
    V["rubro"] = V.rub.map(C.RUBROS)
    V["ej"] = V.ym.map(C.ejercicio)
    V["i"] = V.ym.map(lambda m: C.meses_ej(C.ejercicio(m)).index(m))
    series = {kk: g.groupby("ym").usd.sum() for kk, g in V.groupby(["ent", "rubro"])}
    ruido = _ruido_ventas(series, ej, k)
    pri = prior_ventas(macro, "insumos")
    alfa = _alfa_estacionalidad(V, ej)
    v0 = _v0_margen(V, ej)
    est_v, est_m, perfiles = {}, {}, {}
    for (e, r), s in series.items():
        est_v[(e, r)] = _crecimiento(s, ej, k, ruido, pri)
        est_m[(e, r)] = _margen_er(V[(V.ent == e) & (V.rubro == r)], ej, k)
        g = V[(V.ent == e) & (V.rubro == r) & V.ej.isin(range(ej - 4, ej))].groupby("i").usd.sum().reindex(range(12)).fillna(0).clip(lower=0)
        perfiles[(e, r)] = (g / g.sum()).round(5).tolist() if g.sum() > 0 else None
    ritmo = meta.get("ritmo_plazas", {})
    mb26 = {}
    for p in parts:
        if p["tipo"] in ("cliente", "nuevos"):
            dv = p["drv"]
            dv.setdefault("g0", dv["g"]); dv.setdefault("mb0", dv["mb"])
            e, r = p["entidad"], p["rubro"]
            ev = est_v.get((e, r))
            rr = ritmo.get(e, {})
            ajuste_nuevos = (rr.get("g_clientes", rr.get("g", 1.0)) / rr["g"]) if (p["tipo"] == "cliente" and rr.get("g")) else 1.0
            if ev:
                dv["g"] = round(ev["g"] * (ajuste_nuevos if p["tipo"] == "cliente" else 1.0), 4)
                dv["g_zona"] = round(ev["g"], 4)      # crecimiento estimado de la plaza × rubro (clientes + nuevos)
            if perfiles.get((e, r)):
                dv["s"] = perfiles[(e, r)]; dv["alfa"] = alfa.get(r, 0.5)
            em = est_m.get((e, r), {})
            if em.get("mb") is not None:
                v26 = float(np.sum(p["base"]["v26"])); c26 = abs(float(np.sum(p["base"]["c26"])))   # el costo de la base viene en positivo
                propio = 1 - c26 / v26 if v26 > 1_000 else None
                ref = em.get("mb_anterior") if em.get("mb_anterior") is not None else em["mb"]
                w = v26 / (v26 + v0) if propio is not None else 0.0
                dv["mb"] = round(float(np.clip(em["mb"] + w * (np.clip(propio, -0.2, 0.5) - ref) if propio is not None else em["mb"], -0.05, 0.4)), 4)
    # venta presupuestada por plaza (para los gastos variables)
    vb, v26e = {}, {}
    for p in parts:
        if p["tipo"] == "cliente":          # la plaza entera crece como su plaza × rubro (los nuevos son parte de ese total)
            x = np.array(p["base"]["v26"])
            vb[p["entidad"]] = vb.get(p["entidad"], 0.0) + float(x[b].sum()) * p["drv"].get("g_zona", p["drv"]["g"])
            v26e[p["entidad"]] = v26e.get(p["entidad"], 0.0) + float(x[b].sum())
    f_vta = {e: vb[e] / v26e[e] for e in vb if v26e.get(e)}
    # ---------- Combustibles y Granos (venta por entidad, de la contabilidad)
    df = X["resultados"]
    df = df[df.ym <= meta["cerrado"]].copy()
    est_neg = {}
    for e in ("Combustibles", "Granos"):
        s = df[(df.entidad == e) & (df.linea == "Ventas")].groupby("ym").usd.sum()
        if s.sum() > 0:
            est_neg[e] = _crecimiento(s, ej, k, ruido, prior_ventas(macro, e))
            f_vta[e] = est_neg[e]["g"]
    f_emp = sum(vb.values()) / max(1.0, sum(v26e.values()))
    # ---------- gastos en pesos
    df["ler"] = [K.CAPA_LINEA.get(c) if l == "Gastos" else l for l, c in zip(df.linea, df.capa.fillna(""))]
    betas = _beta_clase(df[df.ler.notna()], D)
    M26 = C.meses_ej(ej - 1)
    ratio = np.array([D.tcr.get(m, np.nan) / D.tcr.get(m0, np.nan) for m, m0 in zip(M, M26)])
    ratio = np.where(np.isfinite(ratio), ratio, 1.0)
    niveles = {}
    for p in parts:
        if p["tipo"] != "cuenta":
            continue
        dv = p["drv"]
        dv.setdefault("f0", dv["f"])
        if dv["regla"] == "venta":
            dv["f"] = round(float(f_vta.get(p["entidad"], f_emp)), 4); dv.pop("m", None)
        elif dv["regla"] in ("fijo", "nivel") and (p["linea"] in CLASES_PESOS or p.get("sueldo")):
            cl = (p["linea"], bool(p.get("sueldo")))
            bt = betas.get(cl) or betas.get((p["linea"], False)) or {"beta": BETA_PRIOR}
            key = (p["entidad"], p["linea"], bool(p.get("sueldo")))
            niveles.setdefault(key, {"beta": bt["beta"], "v26": np.zeros(12), "v27": np.zeros(12)})
            niveles[key]["v26"] += np.array(p["base"]["v26"]); niveles[key]["v27"] += np.array(p["base"]["v27"])
    # nivel de cada entidad × clase: los meses cerrados contra lo que predice el tipo de cambio real, según su ruido
    sig_y = _ruido_gastos(df, ej, k)
    for key, nv in niveles.items():
        modelo = nv["v26"][~b] * ratio[~b] ** nv["beta"]
        L, w, l_ = 1.0, 0.0, None
        if k and abs(modelo.sum()) > 3_000 and nv["v27"][~b].sum() * modelo.sum() > 0:
            l_ = float(np.log(nv["v27"][~b].sum() / modelo.sum()))
            s = sig_y.get(key[1], 0.3)
            w = TAU_NIVEL ** 2 / (TAU_NIVEL ** 2 + s ** 2)
            L = float(np.clip(np.exp(w * l_), 0.7, 1.4))
        nv.update(L=L, w=w, l=l_)
    for p in parts:
        if p["tipo"] == "cuenta" and (p["entidad"], p["linea"], bool(p.get("sueldo"))) in niveles and p["drv"]["regla"] in ("fijo", "nivel"):
            nv = niveles[(p["entidad"], p["linea"], bool(p.get("sueldo")))]
            p["drv"]["f"] = 1.0
            p["drv"]["m"] = [round(float(nv["L"] * x ** nv["beta"]), 4) for x in ratio]
    # ---------- resumen para la pantalla
    def tabla_v():
        out = []
        for (e, r), ev in sorted(est_v.items(), key=lambda kv: -kv[1]["historia"].get(f"EJ{(ej - 1) % 100}", 0)):
            em = est_m.get((e, r), {})
            out.append({"entidad": e, "rubro": r, **ev, "mb": em.get("mb"), "mb_anterior": em.get("mb_anterior"), "mb_historia": em.get("historia"),
                        "mb_componentes": em.get("componentes"), "alfa": alfa.get(r)})
        for e, ev in est_neg.items():
            out.append({"entidad": e, "rubro": "Total", **ev})
        return out
    gastos = {}
    for (e, ler, sue), nv in niveles.items():
        g = gastos.setdefault((ler, sue), {"linea": ler, "sueldo": sue, "beta": nv["beta"], "base_ppto": 0.0, "estimado": 0.0})
        g["base_ppto"] += float(nv["v26"][b].sum())
        g["estimado"] += float((nv["v26"][b] * nv["L"] * ratio[b] ** nv["beta"]).sum())
    for (ler, sue), g in gastos.items():
        bt = betas.get((ler, sue)) or {}
        g.update(beta_datos=bt.get("beta_datos"), se=bt.get("se"), n=bt.get("n"), sigma_ritmo=sig_y.get(ler))
    meta["estimacion"] = N_limpio({
        "fecha": dt.datetime.now().isoformat(timespec="seconds"), "macro": macro,
        "indices": [{"ym": m, "ipc": float(D.ipc.get(m, np.nan)), "tc": float(D.tc.get(m, np.nan)), "tcr": float(D.tcr.get(m, np.nan)),
                     "tcr_vs_anterior": float(x), "proyectado": m > meta["cerrado"]} for m, x in zip(M, ratio)],
        "ruido": ruido, "prior_insumos": {"g": float(np.expm1(pri[0])), "sigma": pri[1]}, "alfa": alfa, "v0_margen": v0,
        "ventas": tabla_v(), "gastos": list(gastos.values()), "f_vta": f_vta,
        "niveles": [{"entidad": e, "linea": l, "sueldo": s, "beta": nv["beta"], "L": nv["L"], "peso_meses_cerrados": nv["w"],
                     "desvio_meses_cerrados": nv["l"]} for (e, l, s), nv in niveles.items()]})
    return P


def _ruido_gastos(df: pd.DataFrame, ej: int, k: int) -> dict:
    """σ del ritmo de k meses de un gasto como predictor de su año, por línea (pooled entre entidades y ejercicios)."""
    out = {}
    if not k:
        return out
    for ler, g in df[df.ler.isin(CLASES_PESOS)].groupby("ler"):
        d, w = [], []
        for e, ge in g.groupby("entidad"):
            s = ge.groupby("ym").usd.sum()
            for a in range(ej - 3, ej):
                T1, T0 = s.reindex(C.meses_ej(a)).fillna(0).sum(), s.reindex(C.meses_ej(a - 1)).fillna(0).sum()
                Y1, Y0 = s.reindex(C.meses_ej(a)[:k]).fillna(0).sum(), s.reindex(C.meses_ej(a - 1)[:k]).fillna(0).sum()
                if min(T1 * T0, Y1 * Y0) > 0 and min(abs(T1), abs(T0)) > 20_000 and min(abs(Y1), abs(Y0)) > 2_000:
                    d.append(np.clip(np.log(Y1 / Y0) - np.log(T1 / T0), -1.5, 1.5)); w.append(abs(T1))
        out[ler] = float(np.sqrt(np.average(np.square(d), weights=w))) if d else 0.3
    return out


def N_limpio(x):
    import nucleo as N
    return N.limpio(x)


def macro_vigente(guardado: dict | None) -> dict:
    m = json.loads(json.dumps(MACRO_DEFECTO))
    if guardado:
        for k_, v in guardado.items():
            if k_ == "meses":
                for mm, vv in v.items():
                    m["meses"].setdefault(mm, {}).update(vv)
            else:
                m[k_] = v
    return m
