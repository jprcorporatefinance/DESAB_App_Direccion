"""Pentágono · elección por backtest del modelo de flujo de caja diario por categoría (27/11/2026).

Qué hace: arma la serie DIARIA en USD de cada categoría de movimientos de las cuentas BANCARIAS (1.1.01.02.001 y
1.1.01.02.002, lo que mide la pantalla), compara varios modelos con una prueba walk-forward (cada origen sólo ve lo
que se sabía ese día) y, con el ganador de cada categoría, proyecta día por día hasta el 30/06/2027 con bandas P10,
P50 y P90.

Datos (sólo lectura):
  · datos/tesoreria.sqlite, tabla directo_real3 (desde 2024-07-01), sin los asientos de apertura de ejercicio.
  · datos/tesoreria_pronostico/historia.sqlite, tabla mov (desde 2010-07-01), para la historia anterior a 2024-07-01.
    Esa tabla no distingue el asiento de apertura: el 1 de julio de cada año anterior a 2024 se pone en cero (supuesto).
  · datos/tesoreria_pronostico/pronostico.sqlite, tabla pron: pronósticos walk-forward de la red existente
    (tesoreria/pronostico_caja.py), por grupo y por cierre de mes.

Modelos:
  estacional_tendencia  el mismo tramo del año anterior (364 días antes, mismo día de la semana) × tendencia de 12 meses
                        (volumen bruto de los últimos 365 días contra los 365 anteriores, acotada entre 0,5 y 2).
  perfil_campanas       promedio del mismo tramo de las tres campañas anteriores, cada una llevada al nivel actual.
  media_90              referencia ingenua: el promedio diario de los últimos 90 días, repetido.
  red_existente         la red de tesoreria/pronostico_caja.py (comprometido + red + corrección). Sólo donde su grupo
                        equivale a una categoría bancaria (cheques propios, sueldos, impuestos, deuda), llevado a bancos
                        con la relación bancos/grupo de los 365 días previos al origen.
  chronos_mediana / chronos_media   Chronos-2 (Amazon, preentrenado), corrido localmente con motor_proyeccion/.venv.
  combinado             promedio de perfil_campanas y chronos_media.

    python -X utf8 -m pentagono.flujo_modelos                # backtest + proyección (con Chronos)
    python -X utf8 -m pentagono.flujo_modelos --sin-chronos  # sin Chronos (más rápido)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import pathlib
import sqlite3
import subprocess
import sys
import tempfile
import time

import numpy as np

RAIZ = pathlib.Path(__file__).resolve().parents[1]
DIR = RAIZ / "datos" / "flujo_modelos"
SALIDA = DIR / "backtest.json"
VENV_PY = RAIZ / "motor_proyeccion" / ".venv" / "Scripts" / "python.exe"
HF_HOME = RAIZ / "motor_proyeccion" / "modelos_hf"
HIST = RAIZ / "datos" / "tesoreria_pronostico" / "historia.sqlite"
PRON = RAIZ / "datos" / "tesoreria_pronostico" / "pronostico.sqlite"

FIN_PROY = dt.date(2027, 6, 30)
CORTE_DIRECTO = "2024-07-01"
HORIZONTES = (30, 90, 180)
N_ORIGENES = 18
CONTEXTO = 1456                       # días de historia que ve Chronos (cuatro campañas)
QS = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]

CATEGORIAS = [
    ("cobranzas_transferencia", "Cobranzas por transferencia y depósito", ("CLI", "VTA", "VALT")),
    ("cheques_depositados", "Cheques de clientes depositados", ("VALC",)),
    ("cupones", "Cupones de tarjeta", ("VALR",)),
    ("granos", "Granos", ("GC", "CER")),
    ("proveedores", "Proveedores por transferencia", ("PRO",)),
    ("cheques_propios", "Cheques propios debitados", ("CPR",)),
    ("productores", "Productores de granos", ("GP",)),
    ("sueldos", "Sueldos", ("SUE",)),
    ("impuestos", "Impuestos", ("FIS",)),
    ("bancos_deuda", "Bancos y deuda", ("FIN",)),
    ("gastos", "Gastos", ("GAS",)),
    ("otros", "Otros", ("OTR",)),
]
NETO = ("neto", "Neto total (sin internos ni inversiones)")
CLAVES = [c for c, _, _ in CATEGORIAS] + [NETO[0]]
NOMBRES = {c: n for c, n, _ in CATEGORIAS} | {NETO[0]: NETO[1]}
FAM_CAT = {f: i for i, (_, _, fams) in enumerate(CATEGORIAS) for f in fams}
RED_GRUPO = {"cheques_propios": "cheques_propios", "sueldos": "sueldos", "impuestos": "impuestos", "bancos_deuda": "financiacion"}
BANCOS = "(cod LIKE '1.1.01.02.001.%' OR cod LIKE '1.1.01.02.002.%')"


# ───────────────────────────────────────────────────────────── datos
def _ro(p: pathlib.Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=30)


def cargar():
    """Matriz diaria (días × categorías + neto) en USD, desde 2010-07-01 hasta el último día con movimientos."""
    if str(RAIZ) not in sys.path:
        sys.path.insert(0, str(RAIZ))
    import nucleo as N
    filas = []
    h = _ro(HIST)
    for f, fam, usd in h.execute(f"SELECT fecha, fam, SUM(usd) FROM mov WHERE {BANCOS} AND fecha < ? GROUP BY 1, 2", (CORTE_DIRECTO,)):
        if f[5:] == "07-01":          # apertura de ejercicio mezclada con el día: se pone en cero (supuesto)
            continue
        filas.append((f, fam, usd))
    h.close()
    t = _ro(N.TRABAJO / "tesoreria.sqlite")
    filas += t.execute(f"SELECT fecha, fam, SUM(usd) FROM directo_real3 WHERE {BANCOS} AND fecha >= ? "
                       "AND COALESCE(sub,'') NOT LIKE 'TAPERTURA%' GROUP BY 1, 2", (CORTE_DIRECTO,)).fetchall()
    t.close()
    d0 = dt.date(2010, 7, 1)
    ultimo = max(dt.date.fromisoformat(f) for f, fam, _ in filas if fam in FAM_CAT)
    n = (ultimo - d0).days + 1
    X = np.zeros((n, len(CLAVES)))
    for f, fam, usd in filas:
        j = FAM_CAT.get(fam)
        if j is None:
            continue
        X[(dt.date.fromisoformat(f) - d0).days, j] += float(usd or 0)
    X[:, -1] = X[:, :-1].sum(axis=1)
    return d0, ultimo, X


def origenes(d0: dt.date, ultimo: dt.date):
    """Cierres de mes con al menos 30 días de realidad posterior; los últimos N_ORIGENES."""
    out, m = [], dt.date(ultimo.year, ultimo.month, 1)
    while len(out) < N_ORIGENES:
        fin = m - dt.timedelta(days=1)
        if (ultimo - fin).days >= HORIZONTES[0]:
            out.append(fin)
        m = dt.date(fin.year, fin.month, 1)
    return sorted(out)


# ───────────────────────────────────────────────────────────── modelos base
def _vol(X, a, b):
    return np.abs(X[max(a, 0):b]).sum(axis=0)


def _razon(num, den, lo, hi):
    r = np.where(den > 0, num / np.where(den > 0, den, 1), 1.0)
    return np.clip(r, lo, hi)


def estacional_tendencia(X, i, h):
    f = _razon(_vol(X, i - 364, i + 1), _vol(X, i - 728, i - 364 + 1), 0.5, 2.0)
    return X[i + 1 - 364: i + 1 - 364 + h] * f


def perfil_campanas(X, i, h):
    act = _vol(X, i - 364, i + 1)
    partes = []
    for y in (1, 2, 3):
        g = _razon(act, _vol(X, i - 364 * (y + 1), i - 364 * y + 1), 1 / 3, 3.0)
        partes.append(X[i + 1 - 364 * y: i + 1 - 364 * y + h] * g)
    return np.mean(partes, axis=0)


def media_90(X, i, h):
    return np.repeat(X[i - 89: i + 1].mean(axis=0, keepdims=True), h, axis=0)


BASE = {"estacional_tendencia": estacional_tendencia, "perfil_campanas": perfil_campanas, "media_90": media_90}


# ───────────────────────────────────────────────────────────── red existente
def red_existente(X, d0, cortes, h_por_corte):
    """{corte: matriz (h × categorías) con NaN donde la red no aplica}, y motivo si no se pudo."""
    if not PRON.exists():
        return {}, "no existe datos/tesoreria_pronostico/pronostico.sqlite"
    c = _ro(PRON)
    real = {}
    for f, g, u in c.execute("SELECT fecha, grupo, usd FROM real WHERE grupo IN (%s)" % ",".join("?" * len(RED_GRUPO)), tuple(RED_GRUPO.values())):
        real.setdefault(g, {})[f] = u
    out = {}
    for corte in cortes:
        h = h_por_corte[corte]
        i = (corte - d0).days
        M = np.full((h, len(CLAVES)), np.nan)
        filas = c.execute("SELECT fecha, grupo, comprometido + red + correccion FROM pron WHERE corte = ? AND grupo IN (%s)"
                          % ",".join("?" * len(RED_GRUPO)), (corte.isoformat(), *RED_GRUPO.values())).fetchall()
        if not filas:
            continue
        por = {}
        for f, g, v in filas:
            por.setdefault(g, {})[f] = v
        for cat, g in RED_GRUPO.items():
            j = CLAVES.index(cat)
            ventana = [(corte - dt.timedelta(days=k)).isoformat() for k in range(365)]
            den = sum(real.get(g, {}).get(f, 0.0) for f in ventana)
            num = X[i - 364: i + 1, j].sum()
            esc = float(np.clip(num / den, 0.5, 1.5)) if abs(den) > 1 else 1.0
            for k in range(h):
                f = (corte + dt.timedelta(days=k + 1)).isoformat()
                if f in por.get(g, {}):
                    M[k, j] = por[g][f] * esc
        out[corte] = M
    c.close()
    return out, None


# ───────────────────────────────────────────────────────────── Chronos (subproceso local)
def _trabajador_chronos(entrada: str, salida: str):
    """Corre dentro de motor_proyeccion/.venv: lee contextos, pronostica cuantiles y los guarda."""
    import importlib.metadata as md
    import pandas as pd
    from chronos import Chronos2Pipeline
    z = np.load(entrada, allow_pickle=False)
    ctx, fines, h = z["ctx"], z["fines"], int(z["h"])
    p = Chronos2Pipeline.from_pretrained("amazon/chronos-2", device_map="cpu")
    partes = []
    for s in range(ctx.shape[0]):
        ts = pd.date_range(end=pd.Timestamp(str(fines[s])), periods=ctx.shape[1], freq="D")
        partes.append(pd.DataFrame({"id": f"s{s:05d}", "timestamp": ts, "target": ctx[s].astype(float)}))
    df = pd.concat(partes, ignore_index=True)
    r = p.predict_df(df, prediction_length=h, quantile_levels=QS, id_column="id", timestamp_column="timestamp",
                     target="target", batch_size=64, freq="D")
    out = np.zeros((ctx.shape[0], len(QS), h), dtype=np.float64)
    for s, rr in r.groupby("id"):
        k = int(s[1:])
        rr = rr.sort_values("timestamp")
        for q, nivel in enumerate(QS):
            out[k, q] = rr[str(nivel)].to_numpy(float)[:h]
    np.savez(salida, q=out)
    pathlib.Path(salida + ".json").write_text(json.dumps({"version": f"chronos-forecasting {md.version('chronos-forecasting')} · amazon/chronos-2"}))


def chronos(X, d0, cortes, h):
    """{corte: (cuantiles 9 × h × categorías)} o (None, motivo)."""
    if not VENV_PY.exists():
        return None, None, f"no está el entorno {VENV_PY}"
    ctx, fines, idx = [], [], []
    for corte in cortes:
        i = (corte - d0).days
        for j in range(len(CLAVES)):
            ctx.append(X[i + 1 - CONTEXTO: i + 1, j])
            fines.append(corte.isoformat())
            idx.append((corte, j))
    with tempfile.TemporaryDirectory() as tmp:
        ent, sal = os.path.join(tmp, "ent.npz"), os.path.join(tmp, "sal.npz")
        np.savez(ent, ctx=np.asarray(ctx, dtype=np.float32), fines=np.asarray(fines), h=h)
        env = {k: v for k, v in os.environ.items() if k != "TZ"}
        env.update(HF_HOME=str(HF_HOME), HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONIOENCODING="utf-8")
        try:
            r = subprocess.run([str(VENV_PY), "-X", "utf8", str(pathlib.Path(__file__).resolve()), "--trabajador-chronos", ent, sal],
                               env=env, capture_output=True, text=True, timeout=3600, cwd=str(RAIZ))
        except subprocess.TimeoutExpired:
            return None, None, "Chronos superó una hora"
        # el entorno a veces termina con código ≠ 0 al cerrarse (cargador de Intel); vale si dejó los resultados
        if not (os.path.exists(sal) and os.path.exists(sal + ".json")):
            return None, None, f"falló el subproceso de Chronos (código {r.returncode}): " + ((r.stderr or "") + (r.stdout or ""))[-800:]
        q = np.load(sal)["q"]
        version = json.loads(pathlib.Path(sal + ".json").read_text())["version"]
    out = {}
    for s, (corte, j) in enumerate(idx):
        out.setdefault(corte, np.zeros((len(QS), h, len(CLAVES))))[:, :, j] = q[s]
    return out, version, None


# ───────────────────────────────────────────────────────────── backtest
def _metricas(X, i_orig, preds, h, n_total):
    """MAE, relativo, sesgo y n sobre la suma de h días; preds: {i_origen: matriz}."""
    errs, acts = [], []
    for i in i_orig:
        if i + h >= n_total or i not in preds:
            continue
        p = preds[i][:h]
        a = X[i + 1: i + 1 + h].sum(axis=0)
        errs.append(np.where(np.isnan(p).any(axis=0), np.nan, p.sum(axis=0) - a))
        acts.append(a)
    if not errs:
        return None
    E, A = np.asarray(errs), np.asarray(acts)
    return E, A


def correr(sin_chronos: bool = False):
    t0 = time.time()
    d0, ultimo, X = cargar()
    n = X.shape[0]
    orig = origenes(d0, ultimo)
    i_orig = [(o - d0).days for o in orig]
    manana = dt.date.today() + dt.timedelta(days=1)
    inicio = ultimo + dt.timedelta(days=1)
    hp = (FIN_PROY - ultimo).days                     # días a proyectar desde el día siguiente al último real
    hb = max(HORIZONTES)
    preds = {m: {} for m in BASE}
    for m, f in BASE.items():
        for i in i_orig:
            preds[m][i] = f(X, i, hb)

    # red existente (backtest y proyección con el último corte disponible ≤ último real)
    cortes_red = list(orig)
    ult_corte = dt.date(ultimo.year, ultimo.month, 1) - dt.timedelta(days=1)   # último cierre de mes con pronóstico de la red
    hpc = {o: hb for o in orig}
    hpc[ult_corte] = (FIN_PROY - ult_corte).days
    if ult_corte not in cortes_red:
        cortes_red.append(ult_corte)
    red, motivo_red = red_existente(X, d0, cortes_red, hpc)
    preds["red_existente"] = {(o - d0).days: M[:hb] for o, M in red.items() if o in orig}

    # Chronos
    info_ch = {"disponible": False, "version": None}
    ch_proy = None
    t_ch = 0.0
    if sin_chronos:
        info_ch["motivo"] = "se corrió con --sin-chronos"
    else:
        tc = time.time()
        ch, version, motivo = chronos(X, d0, orig + [ultimo], hp)
        t_ch = time.time() - tc
        if ch is None:
            info_ch["motivo"] = motivo
        else:
            info_ch.update(disponible=True, version=version, segundos=round(t_ch, 1),
                           detalle=f"Chronos-2 diario, {CONTEXTO} días de contexto, cuantiles 0,1 a 0,9; corrido localmente en CPU")
            preds["chronos_mediana"] = {(o - d0).days: ch[o][4][:hb] for o in orig}
            preds["chronos_media"] = {(o - d0).days: ch[o].mean(axis=0)[:hb] for o in orig}
            preds["combinado"] = {i: (preds["perfil_campanas"][i] + preds["chronos_media"][i]) / 2 for i in i_orig}
            ch_proy = ch[ultimo]

    # errores
    errores, crudo = {}, {}
    for m, pm in preds.items():
        for h in HORIZONTES:
            r = _metricas(X, i_orig, pm, h, n)
            if r is None:
                continue
            E, A = r
            for j, cat in enumerate(CLAVES):
                e = E[:, j]
                ok = ~np.isnan(e)
                if ok.sum() == 0:
                    continue
                mae = float(np.abs(e[ok]).mean())
                base = float(np.abs(A[ok, j]).mean())
                errores.setdefault(cat, {}).setdefault(m, {})[str(h)] = {
                    "mae_usd": round(mae, 0), "relativo": round(mae / base, 4) if base > 0 else None,
                    "sesgo_usd": round(float(e[ok].mean()), 0), "real_medio_abs_usd": round(base, 0), "origenes": int(ok.sum())}

    # elección: menor error relativo promedio de los tres horizontes (y ganador por horizonte, informativo)
    elegido, por_h = {}, {}
    for cat in CLAVES:
        puntos = {}
        for m, d in errores.get(cat, {}).items():
            if all(str(h) in d and d[str(h)]["relativo"] is not None for h in HORIZONTES):
                puntos[m] = float(np.mean([d[str(h)]["relativo"] for h in HORIZONTES]))
        elegido[cat] = min(puntos, key=puntos.get)
        por_h[cat] = {str(h): min((m for m in errores[cat] if str(h) in errores[cat][m]),
                                  key=lambda m: errores[cat][m][str(h)]["mae_usd"]) for h in HORIZONTES}

    # proyección
    i_u = n - 1
    proy_modelo = {m: f(X, i_u, hp) for m, f in BASE.items()}
    if ult_corte in red:
        M = red[ult_corte]
        off = (ultimo - ult_corte).days
        R = M[off: off + hp]
        if R.shape[0] < hp:
            R = np.vstack([R, np.full((hp - R.shape[0], len(CLAVES)), np.nan)])
        proy_modelo["red_existente"] = R
    if ch_proy is not None:
        proy_modelo["chronos_mediana"] = ch_proy[4]
        proy_modelo["chronos_media"] = ch_proy.mean(axis=0)
        proy_modelo["combinado"] = (proy_modelo["perfil_campanas"] + proy_modelo["chronos_media"]) / 2

    proyeccion = {}
    for j, cat in enumerate(CLAVES):
        m = elegido[cat]
        p = proy_modelo[m][:, j]
        # bandas: cuantiles 10 y 90 del error acumulado (real − pronóstico) del backtest, por día de horizonte
        lo, hi = np.zeros(hb), np.zeros(hb)
        for k in range(hb):
            e = [X[i + 1: i + 2 + k, j].sum() - preds[m][i][: k + 1, j].sum() for i in i_orig
                 if i + 1 + k < n and i in preds[m] and not np.isnan(preds[m][i][: k + 1, j]).any()]
            if len(e) >= 3:
                lo[k], hi[k] = min(0.0, float(np.quantile(e, 0.1))), max(0.0, float(np.quantile(e, 0.9)))
            elif k:
                lo[k], hi[k] = lo[k - 1], hi[k - 1]
        lo, hi = np.minimum.accumulate(lo), np.maximum.accumulate(hi)
        if hp > hb:
            ext = np.sqrt(np.arange(hb + 1, hp + 1) / hb)
            lo, hi = np.concatenate([lo, lo[-1] * ext]), np.concatenate([hi, hi[-1] * ext])
        lo, hi = lo[:hp], hi[:hp]
        dlo, dhi = np.diff(np.concatenate([[0.0], lo])), np.diff(np.concatenate([[0.0], hi]))
        dias = []
        for k in range(hp):
            f = inicio + dt.timedelta(days=k)
            if f < manana:
                continue
            v = 0.0 if math.isnan(p[k]) else float(p[k])
            dias.append({"fecha": f.isoformat(), "p10": round(v + dlo[k], 2), "p50": round(v, 2), "p90": round(v + dhi[k], 2)})
        proyeccion[cat] = {"nombre": NOMBRES[cat], "modelo": m,
                           "total_p50": round(float(sum(d["p50"] for d in dias)), 0),
                           "total_p10": round(float(sum(d["p10"] for d in dias)), 0),
                           "total_p90": round(float(sum(d["p90"] for d in dias)), 0),
                           "dias": dias}

    modelos_txt = {
        "estacional_tendencia": "mismo tramo del año anterior (364 días antes) × tendencia de 12 meses del volumen bruto (acotada 0,5–2)",
        "perfil_campanas": "promedio del mismo tramo de las tres campañas anteriores, cada una llevada al volumen de los últimos 12 meses",
        "media_90": "referencia ingenua: promedio diario de los últimos 90 días",
        "red_existente": "red de tesoreria/pronostico_caja.py (comprometido + red + corrección), llevada a bancos con la relación de los 365 días previos",
        "chronos_mediana": "Chronos-2, mediana diaria",
        "chronos_media": "Chronos-2, media de los cuantiles 0,1–0,9 por día",
        "combinado": "promedio de perfil_campanas y chronos_media",
    }
    res = {
        "generado": dt.datetime.now().isoformat(timespec="seconds"),
        "ultimo_real": ultimo.isoformat(),
        "proyeccion_desde": max(manana, inicio).isoformat(),
        "proyeccion_hasta": FIN_PROY.isoformat(),
        "origenes": [o.isoformat() for o in orig],
        "categorias": {c: {"nombre": NOMBRES[c], "familias": list(f)} for c, _, f in CATEGORIAS} | {NETO[0]: {"nombre": NETO[1], "familias": ["todas las anteriores"]}},
        "modelos": {m: modelos_txt[m] for m in preds},
        "errores": errores,
        "elegido": elegido,
        "elegido_por_horizonte": por_h,
        "red_existente": {"categorias": list(RED_GRUPO), "motivo_resto": "sus grupos suman caja, cartera y bancos y juntan varias familias "
                          "(cobranzas, proveedores+productores, gastos+otros): no equivalen a una categoría bancaria",
                          "motivo": motivo_red},
        "chronos": info_ch,
        "proyeccion": proyeccion,
        "metodo": (
            "Serie diaria en USD de los movimientos de las cuentas bancarias 1.1.01.02.001 y 1.1.01.02.002 por familia de la contrapartida "
            "(sin internos ni inversiones), desde 2010-07-01 (historia.sqlite) y desde 2024-07-01 directo_real3 sin asientos de apertura; "
            "el 1 de julio de cada año anterior a 2024 se pone en cero porque la historia no separa la apertura (supuesto). "
            f"Prueba walk-forward: {len(orig)} orígenes al cierre de cada mes ({orig[0].isoformat()} a {orig[-1].isoformat()}); cada modelo sólo "
            "ve los datos hasta el origen y se compara la suma pronosticada contra la real a 30, 90 y 180 días (MAE en USD; relativo = MAE / "
            "promedio del valor absoluto de la suma real; a 90 y 180 días hay menos orígenes porque el futuro aún no ocurrió). "
            "Se elige por categoría el modelo de menor error relativo promedio de los tres horizontes (un solo modelo para toda la proyección, "
            "para que el camino diario sea coherente); el ganador de cada horizonte se informa aparte. "
            "Bandas: P50 = pronóstico del modelo elegido; P10 y P90 = P50 más los cuantiles 10 y 90 del error acumulado del backtest de ese "
            "modelo en cada día de horizonte (ensanchadas de forma monótona; más allá de 180 días crecen con la raíz del plazo, supuesto). "
            "Las bandas diarias son incrementos de las bandas acumuladas: sumadas desde el primer día dan el P10/P90 del acumulado, no el "
            "cuantil de un día aislado. El neto total se modela como serie propia (no es la suma de los P50 de cada categoría). "
            "Signo: entradas +, salidas −."),
        "duracion_s": None,
    }
    res["duracion_s"] = round(time.time() - t0, 1)
    DIR.mkdir(parents=True, exist_ok=True)
    tmp = SALIDA.with_suffix(".tmp")
    tmp.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, SALIDA)
    return res


def leer():
    """El último backtest.json, o None si no existe o no se puede leer."""
    try:
        return json.loads(SALIDA.read_text(encoding="utf-8"))
    except Exception:
        return None


def _tabla(res):
    ms = list(res["modelos"])
    print(f"{'categoría':26s} {'modelo':22s} " + " ".join(f"{h:>22s}" for h in ("30 d (MAE · rel)", "90 d", "180 d")))
    for cat, d in res["errores"].items():
        for m in ms:
            if m not in d:
                continue
            celdas = []
            for h in HORIZONTES:
                e = d[m].get(str(h))
                celdas.append(f"{e['mae_usd'] / 1e3:>10,.0f} k · {e['relativo'] if e['relativo'] is not None else float('nan'):5.2f}" if e else " " * 22)
            marca = " *" if res["elegido"][cat] == m else ""
            print(f"{cat:26s} {m + marca:22s} " + " ".join(f"{c:>22s}" for c in celdas))
    print("duración:", res["duracion_s"], "s · chronos:", res["chronos"])


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "--trabajador-chronos":
        _trabajador_chronos(sys.argv[2], sys.argv[3])
        sys.exit(0)
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sin-chronos", action="store_true", help="no corre Chronos (sólo modelos estacionales y la red existente)")
    a = ap.parse_args()
    _tabla(correr(sin_chronos=a.sin_chronos))
