"""Tesorería · pronóstico de la caja diaria con red neuronal (19/11/2026).

Qué predice: el saldo consolidado de caja (bancos + caja + cartera de valores), día por día, hasta 365 días después del
cierre de cada mes, y cada causa que lo mueve. Lo hace en dos capas, de más a menos cierta:

  COMPROMETIDO  lo que al cierre ya tiene documento y fecha: los cheques propios emitidos se debitan el día de su fecha
                (subdiario de bancos). Es caja segura: entra tal cual.
  PREDICHO      todo lo demás (cobranzas, proveedores, cheques propios todavía no emitidos, sueldos, impuestos, deuda,
                gastos). Una red neuronal por capas (perceptrón multicapa) entrenada con los cierres de mes desde 2011,
                16 ejercicios día por día, aprende la estacionalidad (mes, campaña), el calendario (día de la semana,
                del mes, fin de mes, feriados), el ciclo (cartera de cheques por vencer, deudores, proveedores) y la
                tendencia (los últimos 30, 90 y 365 días contra el año anterior).

Aprende del error: cada pronóstico se compara con lo que pasó. El sesgo de los pronósticos anteriores ya realizados se
mide por causa y por tramo de horizonte y corrige el siguiente (sólo con errores conocidos al cierre: sin mirar el futuro).

Prueba honesta (walk-forward): para cada ejercicio, la red se entrena sólo con lo que se sabía al empezarlo y pronostica
sus doce cierres. Se compara contra una regresión lineal con las mismas variables (referencia exigida por el método).

    python -m tesoreria.pronostico_caja        # entrena, prueba y guarda (≈ 10 min)
"""
from __future__ import annotations

import datetime as dt
import json
import math
import pathlib
import sqlite3
import sys
import time
from collections import defaultdict

import numpy as np

RAIZ = pathlib.Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from tesoreria import pronostico_hist as H  # noqa: E402

SALIDA = H.DIR / "pronostico.sqlite"
RESUMEN = H.DIR / "resumen.json"
HORIZONTE = 365
SEMILLA = 2026

GRUPOS = [
    ("cobranzas", "Cobranzas de clientes (efectivo, transferencias, cheques, cupones y granos)"),
    ("proveedores", "Pagos a proveedores y productores (transferencias, endosos y efectivo)"),
    ("cheques_propios", "Cheques propios que se debitan"),
    ("sueldos", "Sueldos y cargas sociales"),
    ("impuestos", "Impuestos"),
    ("financiacion", "Préstamos tomados y deuda financiera"),
    ("gastos_otros", "Gastos, comisiones y otros"),
    ("inversiones", "Colocaciones y rescates de inversiones"),
    ("internos", "Acreditaciones y movimientos entre cuentas (neto)"),
]
G = [g for g, _ in GRUPOS]
NOMBRE = dict(GRUPOS)
CONCEPTO_GRUPO = {
    "cob_efectivo": "cobranzas", "cob_transferencia": "cobranzas", "rec_cheques": "cobranzas", "rec_tarjetas": "cobranzas", "cob_granos": "cobranzas",
    "pago_prov_transf": "proveedores", "pago_prov_valores": "proveedores", "pago_prov_efectivo": "proveedores", "pago_productores": "proveedores",
    "pago_cheques_propios": "cheques_propios", "sueldos": "sueldos", "impuestos": "impuestos", "prestamos": "financiacion", "deuda": "financiacion",
    "gastos": "gastos_otros", "otros_ingresos": "gastos_otros", "otros_egresos": "gastos_otros", "int_inversiones": "inversiones",
    # 27/11/2026: la «acreditación de transferencias» (fam VALT en bancos, «COBRANZA SIN ESPECIFICAR») NO es un movimiento entre cuentas
    # propias: la transferencia del cliente entra directo al banco y la cuenta de transferencias de la cartera (1.1.01.01.002.004) no se
    # usa (oct-26: 218 USD contra 1,88 M en bancos). Es cobranza; contada como «internos» daba +1,4 a +3,1 M por mes de flujo sin causa.
    "acr_transferencias": "cobranzas", "acr_cheques": "internos", "acr_tarjetas": "internos", "dep_bancos": "internos", "int_movimientos": "internos",
}
TRAMOS_H = [(1, 30), (31, 90), (91, 180), (181, 365)]


# ------------------------------------------------------------------ calendario argentino
def _pascua(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = ((h + l - 7 * m + 114) % 31) + 1
    return dt.date(y, mes, dia)


def feriados(y0, y1):
    out = set()
    for y in range(y0, y1 + 1):
        for m, d in ((1, 1), (3, 24), (4, 2), (5, 1), (5, 25), (6, 20), (7, 9), (12, 8), (12, 25), (8, 17), (10, 12), (11, 20), (6, 17)):
            out.add(dt.date(y, m, d))
        p = _pascua(y)
        for k in (-48, -47, -3, -2):           # carnaval (lunes y martes), jueves y viernes santo
            out.add(p + dt.timedelta(days=k))
    return out


# ------------------------------------------------------------------ historia → series diarias por causa
def series(c=None):
    """Devuelve (dias, Y[g] diario USD, saldo real diario USD, revaluación diaria, tc diario)."""
    from tesoreria import directo as DI
    c = c or H.con()
    filas = c.execute("SELECT fecha, cod, fam, signo, ars, usd FROM mov ORDER BY fecha").fetchall()
    ap = c.execute("SELECT cod, ars, usd FROM apertura").fetchall()
    d0 = dt.date.fromisoformat(H.DESDE)
    d1 = dt.date.fromisoformat(filas[-1][0])
    n = (d1 - d0).days + 1
    dias = [d0 + dt.timedelta(days=i) for i in range(n)]
    Y = {g: np.zeros(n) for g in G}
    es_usd = lambda cod: str(cod).startswith("1.1.01.02.002")
    # tipo de cambio implícito de cada día (pesos ÷ dólares de las cuentas en pesos), para valuar los saldos en pesos
    ars_d, usd_d = np.zeros(n), np.zeros(n)
    ars_cum, usd_cum = np.zeros(n), np.zeros(n)        # movimientos de cuentas en pesos (ars) y en dólares (usd)
    for f, cod, fam, sg, ars, usd in filas:
        tipo_ent = DI.entidad_de(cod)
        if not tipo_ent:
            continue
        i = (dt.date.fromisoformat(f) - d0).days
        tipo = "banco" if tipo_ent.startswith("1.1.01.02") else "cartera" if tipo_ent == "cartera" else "caja"
        if not es_usd(cod) and usd and ars and abs(usd) > 50:
            ars_d[i] += abs(ars); usd_d[i] += abs(usd)
        if es_usd(cod):
            usd_cum[i] += usd
        else:
            ars_cum[i] += ars
        g = CONCEPTO_GRUPO.get(DI.concepto_real(tipo, cod, fam, "", float(sg)), "gastos_otros")
        Y[g][i] += usd if usd else 0.0
    tc = np.where(usd_d > 0, ars_d / np.maximum(usd_d, 1e-9), np.nan)
    # tc diario suavizado: mediana de 5 días y relleno hacia adelante
    tcs = np.full(n, np.nan)
    for i in range(n):
        w = tc[max(0, i - 4):i + 1]; w = w[~np.isnan(w)]
        tcs[i] = np.median(w) if len(w) else np.nan
    last = np.nan
    for i in range(n):
        if np.isnan(tcs[i]):
            tcs[i] = last
        else:
            last = tcs[i]
    first = tcs[~np.isnan(tcs)][0]
    tcs[np.isnan(tcs)] = first
    # movimientos sin dólares (años viejos sin ImporteM2): se valúan al tc del día
    for f, cod, fam, sg, ars, usd in filas:
        if usd or not ars:
            continue
        tipo_ent = DI.entidad_de(cod)
        if not tipo_ent:
            continue
        i = (dt.date.fromisoformat(f) - d0).days
        tipo = "banco" if tipo_ent.startswith("1.1.01.02") else "cartera" if tipo_ent == "cartera" else "caja"
        g = CONCEPTO_GRUPO.get(DI.concepto_real(tipo, cod, fam, "", float(sg)), "gastos_otros")
        Y[g][i] += ars / tcs[i]
    ap_ars = sum(a for cod, a, u in ap if DI.entidad_de(cod) and not es_usd(cod))
    ap_usd = sum(u for cod, a, u in ap if DI.entidad_de(cod) and es_usd(cod))
    saldo = (ap_ars + np.cumsum(ars_cum)) / tcs + ap_usd + np.cumsum(usd_cum)
    flujo = sum(Y[g] for g in G)
    reval = np.diff(np.concatenate([[saldo[0] - flujo[0]], saldo])) - flujo     # lo que el saldo cambió sin flujo: diferencia de cambio
    return dias, Y, saldo, reval, tcs


def comprometido(c, dias):
    """chp[(i_corte)] → vector de débitos de cheques propios ya emitidos al cierre, por día. Se arma como lista de
    (emision, debito, usd) para calcular a cada corte."""
    d0 = dias[0]
    filas = []
    tc_cache = {}
    for em, de, ars, usd in c.execute("SELECT emision, debito, ars, usd FROM chp").fetchall():
        try:
            ie, idb = (dt.date.fromisoformat(em) - d0).days, (dt.date.fromisoformat(de) - d0).days
        except ValueError:
            continue
        filas.append((ie, idb, usd, ars))
    cart = []
    for al, ve, ars, usd in c.execute("SELECT alta, vence, ars, usd FROM ch3").fetchall():
        try:
            cart.append(((dt.date.fromisoformat(al) - d0).days, (dt.date.fromisoformat(ve) - d0).days, usd, ars))
        except ValueError:
            continue
    return np.array(filas, dtype=float) if filas else np.zeros((0, 4)), np.array(cart, dtype=float) if cart else np.zeros((0, 4))


# ------------------------------------------------------------------ variables de cada (corte, día, causa)
def cortes(dias):
    out = []
    for i, d in enumerate(dias):
        if (d + dt.timedelta(days=1)).day == 1 and d >= dt.date(2011, 6, 30):
            out.append(i)
    return out


def _metricas():
    from pentagono.motor import BI
    import pandas as pd
    M = pd.read_csv(BI / "metricas" / "metricas_mensuales.csv", sep=";").set_index("mes")
    return M


def construir(dias, Y, chp, cart, tcs, ic_lista, fer):
    """Matriz de variables y objetivos. Objetivo normalizado por la escala de cada causa al corte (media de |flujo| de
    los últimos 365 días): así la red aprende formas y no niveles, y el crecimiento entra por la escala."""
    M = _metricas()
    n = len(dias)
    YY = np.stack([Y[g] for g in G])                     # (ng, n)
    cs = np.concatenate([np.zeros((len(G), 1)), np.cumsum(YY, axis=1)], axis=1)
    csa = np.concatenate([np.zeros((len(G), 1)), np.cumsum(np.abs(YY), axis=1)], axis=1)
    win = lambda a, b: (cs[:, b] - cs[:, a]) / max(1, b - a)          # media de [a, b)
    wina = lambda a, b: (csa[:, b] - csa[:, a]) / max(1, b - a)
    fer_ok = np.array([d.weekday() >= 5 or d in fer for d in dias])
    dow = np.array([d.weekday() for d in dias]); dom = np.array([d.day for d in dias]); mes = np.array([d.month for d in dias])
    fin_mes = np.array([(d + dt.timedelta(days=1)).day == 1 for d in dias])
    # último y primeros hábiles del mes
    ult_hab = np.zeros(n, bool); hab_n = np.zeros(n)
    for i in range(n):
        if not fer_ok[i]:
            hab_n[i] = (hab_n[i - 1] + 1) if i and dias[i - 1].month == dias[i].month else 1
        elif i and dias[i - 1].month == dias[i].month:
            hab_n[i] = hab_n[i - 1]
    for i in range(n - 1, -1, -1):
        if not fer_ok[i]:
            j = i + 1
            while j < n and dias[j].month == dias[i].month and fer_ok[j]:
                j += 1
            ult_hab[i] = j >= n or dias[j].month != dias[i].month
    X, T, META = [], [], []
    for ic in ic_lista:
        C = dias[ic]
        esc = np.maximum(wina(max(0, ic - 364), ic + 1), 1.0)          # escala por causa (USD por día)
        m30, m90, m365 = win(ic - 29, ic + 1) / esc, win(ic - 89, ic + 1) / esc, win(max(0, ic - 364), ic + 1) / esc
        m90a = win(max(0, ic - 454), max(1, ic - 364)) / esc
        tend = np.clip((m90 - m90a), -5, 5)
        ym = C.strftime("%Y-%m")
        mm = M.loc[ym] if ym in M.index else None
        v12 = float(mm["ventas_12m"]) if mm is not None and mm.get("ventas_12m") == mm.get("ventas_12m") and mm.get("ventas_12m") else 1.0
        est = [float(mm[k]) / max(v12, 1) if mm is not None and mm.get(k) == mm.get(k) else 0.0 for k in ("deudores", "proveedores", "inventario")]
        # cartera de cheques de clientes por vencer al corte (endosable), en los próximos 30 y 90 días
        sel = (cart[:, 0] <= ic) & (cart[:, 1] > ic)
        cv30 = cart[sel & (cart[:, 1] <= ic + 30), 2].sum(); cv90 = cart[sel & (cart[:, 1] <= ic + 90), 2].sum()
        # cheques propios emitidos al corte, por día de débito
        selc = (chp[:, 0] <= ic) & (chp[:, 1] > ic) & (chp[:, 1] <= ic + HORIZONTE)
        comp = np.zeros(HORIZONTE + 1)
        for ie, idb, usd, ars in chp[selc]:
            v = usd if usd else ars / tcs[int(idb)] if int(idb) < n else ars / tcs[-1]
            comp[int(idb) - ic] -= abs(v)
        comp30, comp90 = comp[1:31].sum(), comp[1:91].sum()
        for h in range(1, HORIZONTE + 1):
            i = ic + h
            d = C + dt.timedelta(days=h)
            if i < n:
                wd, dd, mo, fe, fm, uh, hn = dow[i], dom[i], mes[i], fer_ok[i], fin_mes[i], ult_hab[i], hab_n[i]
            else:
                wd, dd, mo = d.weekday(), d.day, d.month
                fe = wd >= 5 or d in fer; fm = (d + dt.timedelta(days=1)).day == 1; uh = False; hn = 0
            ia = i - 364
            mismo = (cs[:, min(ia + 4, ic + 1)] - cs[:, max(ia - 3, 0)]) / max(1, min(ia + 4, ic + 1) - max(ia - 3, 0)) / esc if ia - 3 < ic else m365
            base = [h / 365, math.sqrt(h / 365), float(fe), float(fm), float(uh), min(hn, 23) / 23, dd / 31, math.sin(2 * math.pi * mo / 12), math.cos(2 * math.pi * mo / 12),
                    *[float(wd == k) for k in range(7)], *est, cv30 / max(v12, 1) * 12, cv90 / max(v12, 1) * 12, comp30 / max(v12, 1) * 12, comp90 / max(v12, 1) * 12]
            for k, g in enumerate(G):
                cm = comp[h] if g == "cheques_propios" else 0.0
                x = base + [*[float(k == j) for j in range(len(G))], m30[k], m90[k], m365[k], tend[k], mismo[k], cm / esc[k]]
                X.append(x)
                y = (YY[k, i] - cm) / esc[k] if i < n else np.nan
                T.append(y)
                META.append((ic, h, k, esc[k], cm))
    return np.array(X, dtype=np.float32), np.array(T, dtype=np.float32), np.array(META)


# ------------------------------------------------------------------ entrenamiento, prueba y corrección por el error
def _modelos():
    from sklearn.neural_network import MLPRegressor
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    red = make_pipeline(StandardScaler(), MLPRegressor(hidden_layer_sizes=(96, 48, 24), activation="relu", alpha=1e-3, learning_rate_init=1e-3,
                                                       batch_size=512, max_iter=60, early_stopping=True, n_iter_no_change=6, random_state=SEMILLA))
    lin = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    return red, lin


def _recorte(t):
    # los días con pagos o cobros extraordinarios (> 25 veces la escala) se acotan para que no dominen el entrenamiento
    return np.clip(t, -25, 25)


def entrenar_y_probar(avisar=print, max_filas=160_000):
    c = H.con()
    t0 = time.time()
    dias, Y, saldo, reval, tcs = series(c)
    chp, cart = comprometido(c, dias)
    fer = feriados(2010, dias[-1].year + 2)
    ics = cortes(dias)
    avisar(f"historia {dias[0]} a {dias[-1]}: {len(dias)} días, {len(ics)} cierres de mes ({time.time() - t0:.0f} s)")
    X, T, META = construir(dias, Y, chp, cart, tcs, ics, fer)
    avisar(f"matriz {X.shape} ({time.time() - t0:.0f} s)")
    n = len(dias)
    real_i = META[:, 0].astype(int) + META[:, 1].astype(int)
    rng = np.random.default_rng(SEMILLA)
    pred_red = np.full(len(T), np.nan, dtype=np.float32); pred_lin = np.full(len(T), np.nan, dtype=np.float32)
    # walk-forward por ejercicio: EJ13 (jul-12) en adelante; el último ejercicio con cierres pronostica hacia el futuro
    ej_de = lambda d: d.year + (1 if d.month >= 7 else 0)
    ejs = sorted({ej_de(dias[i]) for i in ics if ej_de(dias[i]) >= 2013})
    for e in ejs:
        ini = dias.index(dt.date(e - 1, 6, 30)) if dt.date(e - 1, 6, 30) in dias else None
        if ini is None:
            continue
        tr = np.where((real_i <= ini) & ~np.isnan(T))[0]
        te = np.where((META[:, 0] > ini) & (META[:, 0] <= ini + 366))[0]
        if len(tr) < 5000 or not len(te):
            continue
        if len(tr) > max_filas:
            tr = rng.choice(tr, max_filas, replace=False)
        red, lin = _modelos()
        red.fit(X[tr], _recorte(T[tr])); lin.fit(X[tr], _recorte(T[tr]))
        pred_red[te] = red.predict(X[te]); pred_lin[te] = lin.predict(X[te])
        avisar(f"EJ{str(e)[2:]}: entrenada con {len(tr)} filas, pronostica {len(te)} ({time.time() - t0:.0f} s)")
    # modelo final (todo lo realizado) para los cortes posteriores al último ejercicio probado
    tr = np.where(~np.isnan(T))[0]
    if len(tr) > max_filas:
        tr = rng.choice(tr, max_filas, replace=False)
    red, lin = _modelos()
    red.fit(X[tr], _recorte(T[tr])); lin.fit(X[tr], _recorte(T[tr]))
    falta = np.isnan(pred_red)
    pred_red[falta] = red.predict(X[falta]); pred_lin[falta] = lin.predict(X[falta])
    avisar(f"modelo final ({time.time() - t0:.0f} s)")

    # a USD
    esc, cm = META[:, 3], META[:, 4]
    p_red = pred_red * esc; p_lin = pred_lin * esc
    real = np.where(real_i < n, T * esc + cm, np.nan)
    # corrección por el error: sesgo medio (USD/día) de los pronósticos anteriores ya realizados, por causa y tramo
    corr = np.zeros(len(T))
    ic_arr, h_arr, k_arr = META[:, 0].astype(int), META[:, 1].astype(int), META[:, 2].astype(int)
    tramo = np.digitize(h_arr, [31, 91, 181])
    por_corte = defaultdict(list)
    for j, ic in enumerate(ic_arr):
        por_corte[ic].append(j)
    err = (real - p_red)
    sesgo = {}
    LAMBDA, MESES = 0.5, 6
    for ic in sorted(por_corte):
        idx = np.array(por_corte[ic])
        prev = [p for p in ics if p < ic][-MESES * 1:] if ic in ics else []
        for k in range(len(G)):
            for tb in range(4):
                vals = []
                for p in prev:
                    jj = np.array(por_corte[p])
                    sel = jj[(k_arr[jj] == k) & (tramo[jj] == tb) & (real_i[jj] <= ic) & ~np.isnan(err[jj])]
                    if len(sel):
                        vals.append(err[sel].mean())
                if vals:
                    sesgo[(ic, k, tb)] = LAMBDA * float(np.mean(vals))
        for j in idx:
            corr[j] = sesgo.get((ic, k_arr[j], tramo[j]), 0.0)
    p_fin = p_red + corr

    # Movimientos entre cuentas propias: netean cero dentro del consolidado (medido nov-25 a nov-26: −0,52 a +0,16 M por mes una vez que
    # las transferencias de clientes acreditadas sin pasar por la cartera se cuentan como cobranzas). No se proyectan como flujo.
    ki = G.index("internos")
    sel_int = k_arr == ki
    p_red[sel_int] = 0.0; p_lin[sel_int] = 0.0; corr[sel_int] = 0.0
    # guardar: real por día y causa, saldo real, y los pronósticos de cada corte
    o = sqlite3.connect(SALIDA)
    o.executescript("""DROP TABLE IF EXISTS real; DROP TABLE IF EXISTS saldo; DROP TABLE IF EXISTS pron;
        CREATE TABLE real(fecha TEXT, grupo TEXT, usd REAL, PRIMARY KEY(fecha, grupo));
        CREATE TABLE saldo(fecha TEXT PRIMARY KEY, usd REAL, reval REAL, tc REAL);
        CREATE TABLE pron(corte TEXT, fecha TEXT, grupo TEXT, comprometido REAL, red REAL, correccion REAL, lineal REAL, PRIMARY KEY(corte, fecha, grupo));""")
    o.executemany("INSERT INTO real VALUES(?,?,?)", [(dias[i].isoformat(), g, float(Y[g][i])) for g in G for i in range(n) if Y[g][i]])
    o.executemany("INSERT INTO saldo VALUES(?,?,?,?)", [(dias[i].isoformat(), float(saldo[i]), float(reval[i]), float(tcs[i])) for i in range(n)])
    o.executemany("INSERT INTO pron VALUES(?,?,?,?,?,?,?)",
                  [(dias[ic_arr[j]].isoformat(), (dias[ic_arr[j]] + dt.timedelta(days=int(h_arr[j]))).isoformat(), G[k_arr[j]], float(cm[j]), float(p_red[j]), float(corr[j]), float(p_lin[j]))
                   for j in range(len(T))])
    o.commit()

    # métricas: error del saldo acumulado a 30, 90, 180 y 365 días, red corregida contra red sin corregir, lineal e ingenuo
    res = {"generado": dt.datetime.now().isoformat(timespec="seconds"), "desde": dias[0].isoformat(), "hasta": dias[-1].isoformat(), "cortes": len(ics),
           "grupos": GRUPOS, "metodo": __doc__}
    tab = {}
    for H_ in (7, 30, 90, 180, 365):
        e_fin, e_red, e_lin, e_ing = [], [], [], []
        for ic in ics:
            if ic + H_ >= n or dias[ic].year < 2012:
                continue
            jj = np.array(por_corte[ic]); jj = jj[h_arr[jj] <= H_]
            rv = saldo[ic + H_] - saldo[ic] - reval[ic + 1:ic + H_ + 1].sum()
            e_fin.append(rv - (p_fin[jj].sum() + cm[jj].sum())); e_red.append(rv - (p_red[jj].sum() + cm[jj].sum()))
            e_lin.append(rv - (p_lin[jj].sum() + cm[jj].sum())); e_ing.append(rv - 0.0)
        f = lambda a: {"mae": float(np.mean(np.abs(a))) / 1e6, "sesgo": float(np.mean(a)) / 1e6, "n": len(a)} if a else None
        tab[str(H_)] = {"red_corregida": f(e_fin), "red": f(e_red), "lineal": f(e_lin), "sin_cambio": f(e_ing)}
    res["error_saldo"] = tab
    RESUMEN.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    avisar(json.dumps(tab, indent=1))
    avisar(f"listo ({time.time() - t0:.0f} s)")
    return res


if __name__ == "__main__":
    entrenar_y_probar()
    from tesoreria import pronostico_neto
    pronostico_neto.correr()
