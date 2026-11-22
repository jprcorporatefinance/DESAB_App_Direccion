"""Tesorería · pronóstico del SALDO (flujo neto acumulado) y conciliación de las causas (19/11/2026).

Por qué una segunda red: en DESAB la cobranza y el pago a proveedores son flujos brutos enormes y atados entre sí (los
cheques que entran se endosan a los proveedores). Pronosticarlos por separado y sumarlos acumula errores que no se
compensan. Esta red pronostica directamente cuánto va a moverse el saldo desde el cierre hasta cada día del año
siguiente (flujo neto acumulado, sin lo comprometido) y las redes por causa sólo reparten ese total.

Variables al cierre: horizonte, calendario del día, el saldo contra su nivel habitual (la caja vuelve a su nivel: si
sobra se paga o se coloca, si falta se cobra o se toma deuda), el flujo neto de los últimos 30, 90 y 365 días, lo que
pasó en el mismo tramo del año anterior (estacionalidad de la campaña), lo comprometido (cheques propios por debitar),
la cartera de cheques por vencer y deudores y proveedores sobre ventas. Todo en meses de cobranza para que el
crecimiento no cambie la escala.

Aprende del error: a cada cierre se mide el error de los pronósticos anteriores ya realizados a ese mismo horizonte y
se corrige una fracción λ. El λ de cada cierre se elige con lo que se sabía a ese cierre (el que mejor hubiera
funcionado en los cierres anteriores), así que no mira el futuro.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import sqlite3
import time
from collections import defaultdict

import numpy as np

from tesoreria import pronostico_caja as PC
from tesoreria import pronostico_hist as H

LAMBDAS = (0.0, 0.25, 0.5, 0.75, 1.0)
PREVIOS = 6


def _datos(dias, Y, saldo, reval, chp, cart, tcs, ics):
    n = len(dias)
    G = PC.G
    net = sum(Y[g] for g in G)
    cs = np.concatenate([[0.0], np.cumsum(net)])
    cob = np.concatenate([[0.0], np.cumsum(np.abs(Y["cobranzas"]))])
    M = PC._metricas()
    X, T, META = [], [], []
    comp_por = {}
    for ic in ics:
        C = dias[ic]
        S = max((cob[ic + 1] - cob[max(0, ic - 364)]) / 12, 1e5)           # cobranza de un mes (USD)
        s_med = float(np.mean(saldo[max(0, ic - 364):ic + 1]))
        f30, f90, f365 = (cs[ic + 1] - cs[ic - 29]) / S, (cs[ic + 1] - cs[ic - 89]) / S, (cs[ic + 1] - cs[max(0, ic - 364)]) / S
        ym = C.strftime("%Y-%m")
        mm = M.loc[ym] if ym in M.index else None
        v12 = float(mm["ventas_12m"]) if mm is not None and mm.get("ventas_12m") == mm.get("ventas_12m") and mm.get("ventas_12m") else 1.0
        est = [float(mm[k]) / max(v12, 1) if mm is not None and mm.get(k) == mm.get(k) else 0.0 for k in ("deudores", "proveedores", "inventario")]
        sel = (cart[:, 0] <= ic) & (cart[:, 1] > ic)
        cv30 = cart[sel & (cart[:, 1] <= ic + 30), 2].sum() / S; cv90 = cart[sel & (cart[:, 1] <= ic + 90), 2].sum() / S
        selc = (chp[:, 0] <= ic) & (chp[:, 1] > ic) & (chp[:, 1] <= ic + PC.HORIZONTE)
        comp = np.zeros(PC.HORIZONTE + 1)
        for ie, idb, usd, ars in chp[selc]:
            v = usd if usd else ars / tcs[min(int(idb), n - 1)]
            comp[int(idb) - ic] -= abs(v)
        ccomp = np.cumsum(comp)
        comp_por[ic] = comp
        base = [(saldo[ic] - s_med) / S, saldo[ic] / S, (saldo[ic] - saldo[max(0, ic - 90)]) / S, f30, f90, f365, *est, cv30, cv90,
                math.sin(2 * math.pi * C.month / 12), math.cos(2 * math.pi * C.month / 12)]
        # referencia estacional: el mismo tramo de los últimos tres años, cada uno en meses de cobranza de su época
        Sy = [max((cob[ic - 365 * y + 1] - cob[max(0, ic - 365 * y - 364)]) / 12, 1e5) if ic - 365 * y - 364 >= 0 else None for y in (1, 2, 3)]
        for h in range(1, PC.HORIZONTE + 1):
            d = C + dt.timedelta(days=h)
            # el año anterior fue mejor referencia que el promedio de tres (prueba del 19/11: 2,4 contra 3,3 M a un año)
            # en dólares del año anterior, sin escalar por actividad: escalarlo empeoró la prueba (1,9 contra 2,1 M a 180 días)
            ant = (cs[ic - 365 + h + 1] - cs[ic - 365 + 1]) / S if ic >= 365 else f365 * h / 365
            X.append(base + [h / 365, math.sqrt(h / 365), math.sin(2 * math.pi * d.month / 12), math.cos(2 * math.pi * d.month / 12), d.day / 31,
                             float((d + dt.timedelta(days=1)).day == 1), ant, ccomp[h] / S])
            i = ic + h
            # objetivo: lo que el mismo tramo del año anterior no explica (la red aprende la corrección; si no aprende nada,
            # queda la estacionalidad pura)
            T.append(((cs[i + 1] - cs[ic + 1]) - ant * S) / S if i < n else np.nan)
            META.append((ic, h, S, ant * S, ccomp[h]))
    return np.array(X, dtype=np.float32), np.array(T, dtype=np.float32), np.array(META), comp_por


def _modelos():
    from sklearn.neural_network import MLPRegressor
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    red = make_pipeline(StandardScaler(), MLPRegressor(hidden_layer_sizes=(64, 32, 16), activation="relu", alpha=1e-2, learning_rate_init=1e-3,
                                                       batch_size=256, max_iter=200, early_stopping=True, n_iter_no_change=10, random_state=PC.SEMILLA))
    return red, make_pipeline(StandardScaler(), Ridge(alpha=3.0))


def correr(avisar=print):
    t0 = time.time()
    c = H.con()
    dias, Y, saldo, reval, tcs = PC.series(c)
    chp, cart = PC.comprometido(c, dias)
    ics = PC.cortes(dias)
    n = len(dias)
    X, T, META, comp_por = _datos(dias, Y, saldo, reval, chp, cart, tcs, ics)
    ic_a, h_a, S_a = META[:, 0].astype(int), META[:, 1].astype(int), META[:, 2]
    real_i = ic_a + h_a
    avisar(f"saldo: matriz {X.shape} ({time.time() - t0:.0f} s)")
    p_red = np.full(len(T), np.nan); p_lin = np.full(len(T), np.nan)
    ej_de = lambda d: d.year + (1 if d.month >= 7 else 0)
    pos = {d: i for i, d in enumerate(dias)}
    for e in sorted({ej_de(dias[i]) for i in ics if ej_de(dias[i]) >= 2013}):
        ini = pos.get(dt.date(e - 1, 6, 30))
        if ini is None:
            continue
        tr = np.where((real_i <= ini) & ~np.isnan(T))[0]
        te = np.where((ic_a > ini) & (ic_a <= ini + 366))[0]
        if len(tr) < 3000 or not len(te):
            continue
        red, lin = _modelos()
        red.fit(X[tr], T[tr]); lin.fit(X[tr], T[tr])
        p_red[te] = red.predict(X[te]); p_lin[te] = lin.predict(X[te])
        avisar(f"saldo EJ{str(e)[2:]}: {len(tr)} filas ({time.time() - t0:.0f} s)")
    falta = np.isnan(p_red)
    if falta.any():
        tr = np.where(~np.isnan(T))[0]
        red, lin = _modelos(); red.fit(X[tr], T[tr]); lin.fit(X[tr], T[tr])
        p_red[falta] = red.predict(X[falta]); p_lin[falta] = lin.predict(X[falta])
    # a USD: flujo neto acumulado SIN lo comprometido (lo comprometido se suma aparte, tal cual)
    ant_usd, ccomp_a = META[:, 3], META[:, 4]
    P_red, P_lin = ant_usd + p_red * S_a - ccomp_a, ant_usd + p_lin * S_a - ccomp_a
    R_ = np.where(np.isnan(T), np.nan, T * S_a + ant_usd - ccomp_a)
    # referencia: w × (mismo tramo del año anterior) + (1 − w) × (el saldo no cambia), con w por tramo de horizonte
    # elegido a cada cierre con lo que se sabía (a pocos días manda el «no cambia»; a meses, la estacionalidad)
    tram = np.digitize(h_a, [31, 91])
    filas_de0 = {ic: np.where(ic_a == ic)[0] for ic in ics}
    w_de = {}
    for k, ic in enumerate(ics):
        for tb in range(3):
            mejor, val = 1.0, None
            for w in (0.0, 0.25, 0.5, 0.75, 1.0):
                ee = []
                for p in ics[max(0, k - 36):k]:
                    jj = filas_de0[p]; jj = jj[(tram[jj] == tb) & ((ic_a[jj] + h_a[jj]) <= ic)]
                    if len(jj):
                        ee.append(np.abs(R_[jj] + ccomp_a[jj] - w * ant_usd[jj]).mean())
                if len(ee) >= 12:
                    v = float(np.mean(ee))
                    if val is None or v < val:
                        mejor, val = w, v
            w_de[(ic, tb)] = mejor
    wv = np.array([w_de[(ic, tb)] for ic, tb in zip(ic_a, tram)])
    base_usd = wv * ant_usd - ccomp_a
    P_red = base_usd + (P_red - (ant_usd - ccomp_a))          # la red corrige sobre la referencia
    P_lin = base_usd + (P_lin - (ant_usd - ccomp_a))
    # cuánto de la corrección de la red se usa: α elegido a cada cierre con lo que se sabía (si no mejoró, α = 0)
    alfa_de = {}
    for k, ic in enumerate(ics):  # noqa
        mejor, val = 0.0, None
        for a in LAMBDAS:
            ee = []
            for p in ics[max(0, k - 36):k]:
                jj = filas_de0[p]; jj = jj[(h_a[jj] <= 180) & ((ic_a[jj] + h_a[jj]) <= ic)]
                if len(jj):
                    ee.append(np.abs(R_[jj] - (base_usd[jj] + a * (P_red[jj] - base_usd[jj]))).mean())
            if len(ee) >= 12:
                v = float(np.mean(ee))
                if val is None or v < val:
                    mejor, val = a, v
        alfa_de[ic] = mejor
    alfa = np.array([alfa_de[ic] for ic in ic_a])
    P_red = base_usd + alfa * (P_red - base_usd)
    P_lin = base_usd + alfa * (P_lin - base_usd)
    # corrección por el error, con λ elegido a cada cierre con lo que se sabía
    filas_de = defaultdict(lambda: np.zeros(0, int))
    for ic in ics:
        filas_de[ic] = np.where(ic_a == ic)[0]
    corr_l = {l: np.zeros(len(T)) for l in LAMBDAS}
    for k, ic in enumerate(ics):
        prev = ics[max(0, k - PREVIOS):k]
        errs = []
        for p in prev:
            jj = filas_de[p]
            ok = (ic_a[jj] + h_a[jj]) <= ic                  # sólo horizontes ya realizados al cierre actual
            e = np.full(PC.HORIZONTE + 1, np.nan); e[h_a[jj][ok]] = (R_[jj] - P_red[jj])[ok]
            errs.append(e)
        if errs:
            E = np.nanmean(np.vstack(errs), axis=0) if any(~np.isnan(x).all() for x in errs) else np.full(PC.HORIZONTE + 1, np.nan)
            # donde el horizonte todavía no se realizó en ningún cierre anterior, se usa el último error conocido
            last = 0.0
            for h in range(1, PC.HORIZONTE + 1):
                if np.isnan(E[h]):
                    E[h] = last
                else:
                    last = E[h]
            jj = filas_de[ic]
            for l in LAMBDAS:
                corr_l[l][jj] = l * E[h_a[jj]]
    lam_de = {}
    for k, ic in enumerate(ics):
        mejor, val = 0.0, None
        for l in LAMBDAS:
            ee = []
            for p in ics[:k]:
                jj = filas_de[p]
                jj = jj[(h_a[jj] <= 90) & ((ic_a[jj] + h_a[jj]) <= ic)]
                if len(jj):
                    ee.append(np.abs(R_[jj] - P_red[jj] - corr_l[l][jj]).mean())
            if len(ee) >= 12:
                v = float(np.mean(ee[-36:]))
                if val is None or v < val:
                    mejor, val = l, v
        lam_de[ic] = mejor
    corr = np.array([corr_l[lam_de[ic]][j] for j, ic in enumerate(ic_a)])
    P_fin = P_red + corr
    # combinación final por tramo de horizonte: referencia y red corregida, con el peso que mejor funcionó en los cierres
    # anteriores (con lo que se sabía a cada cierre)
    mix_de = {}
    for k, ic in enumerate(ics):
        for tb in range(3):
            mejor, val = 0.5, None
            for m in (0.0, 0.25, 0.5, 0.75, 1.0):
                ee = []
                for p in ics[max(0, k - 36):k]:
                    jj = filas_de0[p]; jj = jj[(tram[jj] == tb) & ((ic_a[jj] + h_a[jj]) <= ic)]
                    if len(jj):
                        ee.append(np.abs(R_[jj] - (m * P_fin[jj] + (1 - m) * base_usd[jj])).mean())
                if len(ee) >= 12:
                    v = float(np.mean(ee))
                    if val is None or v < val:
                        mejor, val = m, v
            mix_de[(ic, tb)] = mejor
    mv = np.array([mix_de[(ic, tb)] for ic, tb in zip(ic_a, tram)])
    P_comb = mv * P_fin + (1 - mv) * base_usd
    corr = P_comb - P_red               # todo lo que no es la red pura (corrección por el error y combinación) va a «corrección»

    # conciliación: las causas se reparten el total diario pronosticado
    o = sqlite3.connect(PC.SALIDA)
    pron = o.execute("SELECT corte, fecha, grupo, comprometido, red, lineal FROM pron").fetchall()
    idx = {d.isoformat(): i for i, d in enumerate(dias)}
    por = defaultdict(dict)
    for co, fe, g, cm, r, li in pron:
        por[(co, fe)][g] = (cm, r, li)
    nuevas = []
    acum = {}
    for j in range(len(T)):
        ic, h = int(ic_a[j]), int(h_a[j])
        co = dias[ic].isoformat(); fe = (dias[ic] + dt.timedelta(days=h)).isoformat()
        prev_f, prev_c, prev_l = acum.get(ic, (0.0, 0.0, 0.0))
        d_fin, d_corr, d_lin = P_red[j] - prev_f, corr[j] - prev_c, P_lin[j] - prev_l
        acum[ic] = (P_red[j], corr[j], P_lin[j])
        gs = por.get((co, fe), {})
        if not gs:
            continue
        w = np.array([abs(gs[g][1]) for g in PC.G if g in gs]); w = w / w.sum() if w.sum() > 0 else np.ones(len(w)) / len(w)
        suma = sum(gs[g][1] for g in gs); suma_l = sum(gs[g][2] for g in gs)
        for k, g in enumerate([g for g in PC.G if g in gs]):
            cm, r, li = gs[g]
            nuevas.append((r + (d_fin - suma) * w[k], d_corr * w[k], li + (d_lin - suma_l) * w[k], co, fe, g))
    o.executemany("UPDATE pron SET red=?, correccion=?, lineal=? WHERE corte=? AND fecha=? AND grupo=?", nuevas)
    o.commit(); o.close()

    # métricas del saldo (flujo neto acumulado), fuera de muestra
    tab = {}
    for Hh in (7, 30, 90, 180, 365):
        sel = np.where((h_a == Hh) & ~np.isnan(R_) & (np.array([dias[i] for i in ic_a]) >= dt.date(2012, 6, 30)))[0]
        f = lambda e: {"mae": float(np.mean(np.abs(e))) / 1e6, "sesgo": float(np.mean(e)) / 1e6, "n": int(len(e))}
        tab[str(Hh)] = {"final": f(R_[sel] - P_comb[sel]), "red_corregida": f(R_[sel] - P_fin[sel]), "red": f(R_[sel] - P_red[sel]), "lineal": f(R_[sel] - P_lin[sel]),
                        "anio_anterior": f(R_[sel] + META[sel, 4] - ant_usd[sel]), "referencia": f(R_[sel] - base_usd[sel]), "sin_cambio": f(R_[sel] + META[sel, 4])}
    res = json.loads(PC.RESUMEN.read_text(encoding="utf-8")) if PC.RESUMEN.exists() else {}
    res.update({"mezcla_ultimo": {str(tb): mix_de[(ics[-1], tb)] for tb in range(3)}, "w_ultimo": {str(tb): w_de[(ics[-1], tb)] for tb in range(3)}, "error_saldo": tab, "lambda_ultimo": lam_de[ics[-1]], "alfa_ultimo": alfa_de[ics[-1]],
                "alfa_hist": {dias[ic].isoformat(): alfa_de[ic] for ic in ics}, "lambda_hist": {dias[ic].isoformat(): lam_de[ic] for ic in ics}, "metodo_saldo": __doc__, "generado": dt.datetime.now().isoformat(timespec="seconds")})
    PC.RESUMEN.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    avisar(json.dumps({h: {k: round(v["mae"], 2) for k, v in t.items()} for h, t in tab.items()}, indent=1))
    avisar(f"α {alfa_de[ics[-1]]} · λ del último cierre {lam_de[ics[-1]]} · listo ({time.time() - t0:.0f} s)")
    return tab


if __name__ == "__main__":
    correr()
