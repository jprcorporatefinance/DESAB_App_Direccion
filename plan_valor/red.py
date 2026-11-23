"""Red neuronal con variables de mercado para la parte que falta proyectar (USD), sobre lo ya registrado.

Qué aprende: estacionalidad (mes del año), tendencia (nivel de 12 meses), ruido (promedios y regularización) y el efecto de lo externo:
  · mercado: soja, maíz, trigo, urea y petróleo (Banco Mundial, mensual desde 2012) y, para proyectar, la curva de futuros de A3
    (granos y dólar) del día de la foto;
  · macro: dólar oficial y blue (variación y brecha), riesgo país, inflación, EMAE y EMAE agro;
  · clima: lluvia de los últimos 3 meses y humedad del suelo, promedio de las plazas;
  · acontecimientos: sequías (2018, 2022/23), pandemia (2020), saltos del dólar (dic-15, may–sep-18, ago-19, dic-23), salida del cepo
    (abr-25). En la proyección valen 0 salvo que la Dirección cargue un evento.
Objetivo: el monto del mes t+h dividido por el promedio de los últimos 12 meses (así la red aprende la forma, no la escala), h = 1..12.
Modelo: 5 perceptrones multicapa (32-16, regularización L2, parada temprana) promediados.

Prueba honesta (walk-forward), cada ejercicio con lo conocido al junio anterior, en dos variantes de los precios futuros:
  · techo: los precios que finalmente ocurrieron (como si el futuro hubiera acertado);
  · piso: los precios del día del pronóstico, sin cambio (sin información del futuro).
Con la curva de futuros real la exactitud queda entre las dos. Se compara contra el método ganador de cada serie.

    python -X utf8 -m plan_valor.red        -> plan_valor/datos/red.json (prueba y proyección del EJ27)
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import pathlib
import sqlite3
import warnings

import numpy as np

AQUI = pathlib.Path(__file__).parent
DAT = AQUI / "datos"
RAIZ = AQUI.parent
MACRO = pathlib.Path("C:/Users/j_p_r/jpr/desab-clarion-mcp/desab_bi/datos/macro")
EVENTOS = {"sequia": [("2017-12", "2018-04"), ("2022-10", "2023-04")], "pandemia": [("2020-03", "2020-06")],
           "salto_dolar": [("2015-12", "2016-01"), ("2018-05", "2018-09"), ("2019-08", "2019-10"), ("2023-12", "2024-01")],
           "salida_cepo": [("2025-04", "2025-06")]}


def _ym(y, m):
    return f"{y}-{m:02d}"


def _mas(ym, k):
    y, m = int(ym[:4]), int(ym[5:7]) - 1 + k
    return _ym(y + m // 12, m % 12 + 1)


def _csv(nombre):
    p = MACRO / f"{nombre}.csv"
    if not p.exists():
        return {}
    with open(p, encoding="utf-8") as f:
        return {r["mes"]: float(r["valor"]) for r in csv.DictReader(f) if r.get("valor")}


def exogenas() -> dict:
    """{variable: {ym: valor}} mensual."""
    c = sqlite3.connect(RAIZ / "datos" / "mercado.sqlite")
    out = {}
    for k in ("wb_soja", "wb_maiz", "wb_trigo", "wb_urea", "wb_brent", "indec_emae_agro"):
        out[k] = {f[:7]: v for f, v in c.execute("SELECT fecha, valor FROM series WHERE id=?", (k,))}
    lluvia, suelo = {}, {}
    for f, v in c.execute("SELECT fecha, AVG(valor) FROM series WHERE id LIKE 'clima_lluvia:%' GROUP BY fecha"):
        lluvia[f[:7]] = lluvia.get(f[:7], 0) + (v or 0)
    for f, v in c.execute("SELECT substr(fecha,1,7), AVG(valor) FROM series WHERE id LIKE 'suelo_0_28:%' GROUP BY 1"):
        suelo[f] = v
    out["lluvia"], out["suelo"] = lluvia, suelo
    out["dolar"], out["blue"] = _csv("bna_largo"), _csv("blue_largo")
    out["riesgo"], out["inflacion"], out["emae"] = _csv("riesgo_pais_largo"), _csv("inflacion_largo"), _csv("emae_largo")
    return out


def _ev(ym):
    return [1.0 if any(a <= ym <= b for a, b in v) else 0.0 for v in EVENTOS.values()]


def _x(ym_t: str, h: int, y: dict, X: dict, modo: str, fut: dict | None = None) -> list[float] | None:
    """Variables para pronosticar el mes ym_t + h con lo conocido en ym_t. modo: techo | piso | futuros."""
    tm = _mas(ym_t, h)
    u12 = [y.get(_mas(ym_t, -k)) for k in range(12)]
    if any(v is None for v in u12):
        return None
    lvl = np.mean(u12) or 1.0
    ly = y.get(_mas(tm, -12))
    a3 = np.mean([y.get(_mas(ym_t, -k), 0) for k in range(3)])
    p24 = [y.get(_mas(ym_t, -k)) for k in range(12, 24)]
    tend = (sum(u12) / sum(p24)) if all(v is not None for v in p24) and sum(p24) else 1.0

    def val(k, ym):
        return X[k].get(ym)

    def precio(k):
        p0 = val(k, ym_t)
        if p0 is None:
            return None
        if modo == "techo":
            pf = val(k, tm)
        elif modo == "futuros" and fut and fut.get(k, {}).get(tm) is not None:
            pf = fut[k][tm]
        else:
            pf = p0
        return None if pf is None else [np.log(p0), np.log(pf / p0)]
    feats = [np.sin(2 * np.pi * int(tm[5:7]) / 12), np.cos(2 * np.pi * int(tm[5:7]) / 12), h / 12,
             (ly / lvl) if ly is not None else 1.0, a3 / lvl, float(np.clip(tend, 0.3, 3.0))]
    for k in ("wb_soja", "wb_maiz", "wb_urea", "wb_brent"):
        p = precio(k)
        if p is None:
            return None
        feats += p
    d0, d12, b0 = val("dolar", ym_t), val("dolar", _mas(ym_t, -12)), val("blue", ym_t)
    rp, inf_ = val("riesgo", ym_t), val("inflacion", ym_t)
    if None in (d0, d12, b0, rp, inf_):
        return None
    df = d0
    if modo == "techo" and val("dolar", tm):
        df = val("dolar", tm)
    elif modo == "futuros" and fut and fut.get("dolar", {}).get(tm):
        df = fut["dolar"][tm]
    feats += [np.log(d0 / d12), np.log(df / d0), np.log(b0 / d0), np.log(rp), inf_ / 10]
    ll = [X["lluvia"].get(_mas(ym_t, -k)) for k in range(3)]
    feats += [np.mean([v for v in ll if v is not None]) / 100 if any(v is not None for v in ll) else 0.8,
              (X["suelo"].get(ym_t) or 0.25) * 4]
    feats += _ev(tm) if modo == "techo" else [0.0] * len(EVENTOS)
    feats += _ev(ym_t)
    return feats


def _ajustar(Xs, ys, semillas=5):
    from sklearn.neural_network import MLPRegressor
    from sklearn.preprocessing import StandardScaler
    sc = StandardScaler().fit(Xs)
    Z = sc.transform(Xs)
    ms = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for s in range(semillas):
            ms.append(MLPRegressor(hidden_layer_sizes=(32, 16), alpha=1e-2, learning_rate_init=3e-3, max_iter=2000, early_stopping=True,
                                   validation_fraction=0.15, n_iter_no_change=40, random_state=2026 + s).fit(Z, ys))
    return lambda Xn: np.mean([m.predict(sc.transform(Xn)) for m in ms], axis=0)


def _muestras(y: dict, X: dict, hasta: str, modo: str, meses: list[str]):
    Xs, ys = [], []
    for t in meses:
        for h in range(1, 13):
            tm = _mas(t, h)
            if tm > hasta or y.get(tm) is None:
                continue
            f = _x(t, h, y, X, modo)
            if f is None:
                continue
            lvl = np.mean([y[_mas(t, -k)] for k in range(12)]) or 1.0
            Xs.append(f)
            ys.append(y[tm] / lvl)
    return np.array(Xs), np.array(ys)


def probar_serie(nombre: str, y: dict, X: dict, ganador_fn) -> dict:
    meses = sorted(y)
    origenes = [m for m in meses if m.endswith("-06") and "2014-06" <= m <= "2025-06"]
    res = {"techo": [], "piso": [], "ganador": []}
    por_ej = []
    for t in origenes:
        real = [y.get(_mas(t, h)) for h in range(1, 13)]
        if any(v is None for v in real):
            continue
        lvl = np.mean([y[_mas(t, -k)] for k in range(12)]) or 1.0
        fila = {"ej": int(t[:4]) + 1}
        for modo in ("techo", "piso"):
            Xs, ys = _muestras(y, X, t, modo, [m for m in meses if m <= t])
            if len(ys) < 60:
                continue
            f = _ajustar(Xs, ys)
            xq = [_x(t, h, y, X, modo) for h in range(1, 13)]
            if any(v is None for v in xq):
                continue
            p = f(np.array(xq)) * lvl
            res[modo].append((abs(p.sum() - sum(real)) / abs(sum(real)), np.abs(p - real).sum() / np.abs(real).sum()))
            fila[modo] = round(res[modo][-1][0], 4)
        g = np.array(ganador_fn(t))
        res["ganador"].append((abs(g.sum() - sum(real)) / abs(sum(real)), np.abs(g - real).sum() / np.abs(real).sum()))
        fila["ganador"] = round(res["ganador"][-1][0], 4)
        por_ej.append(fila)
    med = lambda L, i: float(np.median([x[i] for x in L])) if L else None
    return {"serie": nombre, "n": len(por_ej), "por_ej": por_ej,
            "error_anual": {k: med(v, 0) for k, v in res.items()}, "error_mensual": {k: med(v, 1) for k, v in res.items()}}


def futuros_a3(fecha: str | None = None) -> dict:
    """Curva de futuros del día: {wb_soja|wb_maiz|dolar: {ym: precio}} (USD/t y $/USD)."""
    from granos import mercado as GM
    out = {"wb_soja": {}, "wb_maiz": {}, "dolar": {}}
    for cereal, k in (("Soja", "wb_soja"), ("Maíz", "wb_maiz")):
        try:
            for r in GM.curva(cereal, fecha):
                ym = r.get("ym") or GM.ym(r.get("simbolo", ""))
                if ym and r.get("ajuste"):
                    out[k][ym] = float(r["ajuste"])
        except Exception:
            pass
    c = sqlite3.connect(RAIZ / "datos" / "granos.sqlite")
    f = fecha or c.execute("SELECT MAX(fecha) FROM ajustes WHERE simbolo LIKE 'DLR%'").fetchone()[0]
    for s, a in c.execute("SELECT simbolo, ajuste FROM ajustes WHERE fecha=? AND simbolo LIKE 'DLR%' AND tipo='FUT'", (f,)):
        mm, yy = s[3:5], s[5:9] if len(s) >= 9 else "20" + s[5:7]
        if mm.isdigit() and yy.isdigit():
            out["dolar"][f"{yy}-{mm}"] = float(a)
    return out


def generar() -> dict:
    from pentagono import resultados as RS
    from . import backtest as B
    from . import backtest_caja as BC
    X = exogenas()
    R = RS.leer()
    BT = json.load(open(DAT / "backtest_presupuesto.json", encoding="utf-8"))
    out = {"generado": dt.datetime.now().isoformat(timespec="seconds"), "moneda": "USD", "pruebas": {}, "metodo": __doc__}
    meses_r = R["meses"]
    for linea in ("Ventas", "Costo de ventas", "Gastos variables"):
        arr = R["real"][linea]
        y = {m: v for m, v in zip(meses_r, arr) if v is not None and m <= "2026-06"}
        yarr = {k: np.array([v if v is not None else 0.0 for v in R["real"][k]], float) for k in B.LINEAS}
        gan = BT["lineas"][linea]["ganador"]

        def gfn(t, linea=linea, gan=gan):
            i = meses_r.index(t)
            return B.pronosticar({k: yarr[k][: i + 1 + 12] for k in B.LINEAS}, i)[gan][linea]
        out["pruebas"][linea] = probar_serie(linea, y, X, gfn) | {"ganador": gan}
    yms, S = BC.series()
    BCJ = json.load(open(DAT / "backtest_caja.json", encoding="utf-8"))
    for fam in ("clientes", "proveedores"):
        y = {m: float(v) for m, v in zip(yms, S[fam])}
        gan = BCJ["familias"][fam]["ganador"]

        def gfn(t, fam=fam, gan=gan):
            i = yms.index(t)
            return [BC.pronostico(S[fam], i, h, gan if gan != "holt_winters" else "perfil3") for h in range(1, 13)]
        out["pruebas"]["caja:" + fam] = probar_serie(fam, y, X, gfn) | {"ganador": gan}
    # proyección del EJ27 con la curva de futuros del día (granos y dólar), sobre lo real hasta el último mes cargado
    fut = futuros_a3()
    out["futuros"] = {k: dict(sorted(v.items())[:14]) for k, v in fut.items()}
    proy = {}
    for linea in ("Ventas", "Costo de ventas", "Gastos variables"):
        y = {m: v for m, v in zip(meses_r, R["real"][linea]) if v is not None and m <= "2026-09"}
        t = max(y)
        Xs, ys = _muestras(y, X, t, "techo", sorted(y))
        f = _ajustar(Xs, ys)
        lvl = np.mean([y[_mas(t, -k)] for k in range(12)])
        filas = []
        for h in range(1, 10):
            xq = _x(t, h, y, X, "futuros", fut)
            if xq is not None:
                filas.append({"mes": _mas(t, h), "usd": float(f(np.array([xq]))[0] * lvl)})
        proy[linea] = {"desde": t, "meses": filas}
    out["proyeccion"] = proy
    DAT.mkdir(exist_ok=True)
    (DAT / "red.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return out


if __name__ == "__main__":
    o = generar()
    for k, v in o["pruebas"].items():
        ea, em = v["error_anual"], v["error_mensual"]
        print(f"{k:22s} n={v['n']:2d} anual: red techo {ea['techo']:.1%} · red piso {ea['piso']:.1%} · ganador ({v['ganador']}) {ea['ganador']:.1%}"
              f" | mensual: techo {em['techo']:.1%} · piso {em['piso']:.1%} · ganador {em['ganador']:.1%}")
    print({k: len(v) for k, v in o["futuros"].items()})
    for k, v in o["proyeccion"].items():
        print(k, round(sum(m["usd"] for m in v["meses"]) / 1e6, 2), [m["mes"] for m in v["meses"]][:3])
