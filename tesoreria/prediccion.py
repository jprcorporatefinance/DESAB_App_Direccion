"""Tesorería · predicción del riesgo de caja y decisiones del planificador (funciones puras, sin base de datos).

Qué hace cada pieza (y por qué):

* El centro de la proyección sale de lo que ya está comprometido (cheques, cobranzas, proveedores, deuda y reglas
  recurrentes: lo calcula `calculo.proyectar`). Con los datos reales de DESAB, el movimiento neto diario de caja y banco no
  tiene patrón por día de la semana ni del mes (promedio cercano a cero y desvío de unas 390 mil USD por día): la historia
  sola no sirve para predecir el nivel de cada día.
* La historia sirve para medir el RIESGO: cuánto se aparta la caja real de cualquier centro. Se arma remuestreando bloques
  de días hábiles reales (conserva la reversión que se ve en los datos, autocorrelación día a día de -0,27), escalados por
  la intensidad del mes (junio y julio mueven 3 veces más que noviembre). De ahí salen los caminos simulados y la banda
  P10-P90 del saldo.
* El largo del bloque no se fija a mano: `calibrar` prueba varios sobre los últimos 12 meses y deja el que mejor cubre
  (el 80 % de los casos debe caer dentro de la banda P10-P90).
* `decidir` convierte el camino (esperado o prudente) en lo que importa: ventanas en que hace falta buscar fondos, con
  costo, y cuánto se puede invertir hoy a 1, 3, 7, 14, 21 y 28 días sin quedar por debajo de la caja mínima.
"""
from __future__ import annotations

import datetime as dt

import numpy as np

BLOQUES = (5, 10, 15, 20)
VENTANA_DIAS = 1100          # tres años de historia para la intensidad estacional y el remuestreo
N_SIM = 3000


def _d(x):
    return x if isinstance(x, dt.date) else dt.date.fromisoformat(str(x)[:10])


def habil(d, feriados):
    return d.weekday() < 5 and d.isoformat() not in feriados


# ------------------------------------------------------------------ historia -> serie de días hábiles
def serie_habiles(neto: dict, feriados=()):
    """Fechas y valores (USD) de los días hábiles de la historia. Lo que se movió en un fin de semana o feriado se suma
    al hábil siguiente (en la caja real hay movimiento esos días: ver sábados). Un hábil sin asientos vale 0."""
    if not neto:
        return [], np.zeros(0)
    fer = set(feriados)
    a, b = _d(min(neto)), _d(max(neto))
    fechas, v, resto = [], [], 0.0
    d = a
    while d <= b:
        x = float(neto.get(d.isoformat(), 0.0))
        if habil(d, fer):
            fechas.append(d)
            v.append(x + resto)
            resto = 0.0
        else:
            resto += x
        d += dt.timedelta(days=1)
    return fechas, np.array(v)


def intensidad_por_mes(fechas, v):
    """Factor por mes del año = promedio de |neto| del mes / promedio general (3 años), acotado entre 0,5 y 2,5."""
    if len(v) < 60:
        return {m: 1.0 for m in range(1, 13)}
    tope = fechas[-1] - dt.timedelta(days=VENTANA_DIAS)
    idx = [i for i, d in enumerate(fechas) if d >= tope]
    av = np.abs(v[idx])
    g = av.mean() or 1.0
    out = {}
    for m in range(1, 13):
        xs = [av[j] for j, i in enumerate(idx) if fechas[i].month == m]
        out[m] = float(np.clip((np.mean(xs) / g) if len(xs) >= 10 else 1.0, 0.5, 2.5))
    return out


def estandarizada(fechas, v, factor):
    """Residuos hábiles sin el nivel del mes y sin la media (el centro lo pone la proyección, no la historia)."""
    if not len(v):
        return np.zeros(0)
    tope = fechas[-1] - dt.timedelta(days=VENTANA_DIAS)
    idx = [i for i, d in enumerate(fechas) if d >= tope]
    z = np.array([v[i] / factor[fechas[i].month] for i in idx])
    return z - z.mean()


# ------------------------------------------------------------------ caminos simulados y banda
def simular(z, dias_futuros, feriados, factor, bloque=10, n_sim=N_SIM, semilla=20261023):
    """Caminos acumulados de desvío respecto del centro, uno por día del horizonte: matriz (n_sim, n_días)."""
    n = len(dias_futuros)
    if len(z) < 40:
        return np.zeros((n_sim, n))
    hab = [habil(d, feriados) for d in dias_futuros]
    m = sum(hab)
    rng = np.random.default_rng(semilla)
    nb = -(-m // bloque)
    ini = rng.integers(0, len(z), size=(n_sim, nb))
    idx = (ini[:, :, None] + np.arange(bloque)[None, None, :]) % len(z)
    seq = z[idx].reshape(n_sim, -1)[:, :m]
    esc = np.array([factor[d.month] for d, h in zip(dias_futuros, hab) if h])
    seq = seq * esc[None, :]
    out = np.zeros((n_sim, n))
    k = 0
    acum = np.zeros(n_sim)
    for j, h in enumerate(hab):
        if h:
            acum = acum + seq[:, k]
            k += 1
        out[:, j] = acum
    return out


def banda(z, dias_futuros, feriados, factor, bloque=10, escala=1.0):
    """P10, P50 y P90 del desvío acumulado por día (USD)."""
    c = simular(z, dias_futuros, feriados, factor, bloque) * escala
    return np.percentile(c, 10, axis=0), np.percentile(c, 50, axis=0), np.percentile(c, 90, axis=0)


# ------------------------------------------------------------------ calibración y prueba con lo real
def _cobertura(fechas, v, factor, feriados, bloque, origenes, horizontes=(7, 14, 28)):
    """Para cada origen, la banda con sólo la historia anterior contra el acumulado real. Devuelve aciertos por horizonte."""
    res = {h: [] for h in horizontes}
    for o in origenes:
        previo = [i for i, d in enumerate(fechas) if d <= o]
        if len(previo) < 250:
            continue
        pf, pv = [fechas[i] for i in previo], v[previo]
        fa = intensidad_por_mes(pf, pv)
        z = estandarizada(pf, pv, fa)
        H = max(horizontes)
        fut = [o + dt.timedelta(days=k + 1) for k in range(H)]
        c = simular(z, fut, feriados, fa, bloque, n_sim=800)
        p10, p90 = np.percentile(c, 10, axis=0), np.percentile(c, 90, axis=0)
        for h in horizontes:
            real = sum(v[i] for i, d in enumerate(fechas) if o < d <= o + dt.timedelta(days=h))
            res[h].append((p10[h - 1] <= real <= p90[h - 1], (p90[h - 1] - p10[h - 1]), real))
    return res


def calibrar(fechas, v, feriados=(), meses=12, paso_dias=14):
    """Prueba cada largo de bloque sobre los últimos `meses` meses. Devuelve el mejor y el detalle (para mostrar)."""
    if len(v) < 400:
        return {"bloque": 10, "ok": False, "motivo": "Historia corta (menos de 400 días hábiles): se usa el bloque de 10 días sin probar.", "detalle": []}
    fin = fechas[-1] - dt.timedelta(days=28)
    origenes = []
    o = fin
    while o > fin - dt.timedelta(days=30 * meses):
        origenes.append(o)
        o -= dt.timedelta(days=paso_dias)
    detalle, mejor = [], None
    for b in BLOQUES:
        r = _cobertura(fechas, v, intensidad_por_mes(fechas, v), feriados, b, origenes)
        fila = {"bloque": b, "origenes": len(r[7])}
        err = 0.0
        for h in (7, 14, 28):
            xs = r[h]
            cov = float(np.mean([a for a, _, _ in xs])) if xs else None
            fila[f"cobertura_{h}"] = cov
            fila[f"ancho_{h}"] = float(np.mean([w for _, w, _ in xs])) if xs else None
            fila[f"mae_{h}"] = float(np.mean([abs(x) for _, _, x in xs])) if xs else None
            err += abs((cov if cov is not None else 0) - 0.8)
        fila["error"] = err
        detalle.append(fila)
        if mejor is None or err < mejor["error"]:
            mejor = fila
    return {"bloque": mejor["bloque"], "ok": True, "detalle": detalle, "objetivo": 0.8}


# ------------------------------------------------------------------ ritmo habitual del calendario, por familia
def _pos_mes(d):
    return 0 if d.day <= 3 else 1 if d.day <= 10 else 2 if d.day <= 24 else 3


def esperado_familias(fam: dict, dias_futuros, feriados=(), k=20, ventana=730, excluir=("INV",)):
    """Flujo esperado de cada día futuro por familia (USD): promedio histórico de los días análogos (mismo día de la semana y
    misma parte del mes) de los últimos dos años, achicado hacia el promedio del día de la semana. Los días sin asientos
    cuentan como cero. Un feriado futuro vale cero. Devuelve {familia: np.array}.
    Con los datos de DESAB esto NO le gana a «cero» para el neto total (prueba sobre 12 meses): se usa para ver la forma
    del flujo y como piso de lo que hay que sumar al centro, no como pronóstico del nivel de caja."""
    fer = set(feriados)
    out = {}
    for f, serie_ in fam.items():
        if f in excluir or not serie_:
            continue
        ult = _d(max(serie_))
        ini = ult - dt.timedelta(days=ventana - 1)
        cel, wd = {}, {}
        d = ini
        while d <= ult:
            x = float(serie_.get(d.isoformat(), 0.0))
            c = cel.setdefault((d.weekday(), _pos_mes(d)), [0.0, 0])
            c[0] += x
            c[1] += 1
            w = wd.setdefault(d.weekday(), [0.0, 0])
            w[0] += x
            w[1] += 1
            d += dt.timedelta(days=1)
        v = []
        for d in dias_futuros:
            if d.weekday() < 5 and d.isoformat() in fer:
                v.append(0.0)
                continue
            base = wd[d.weekday()][0] / max(1, wd[d.weekday()][1])
            sm, n = cel.get((d.weekday(), _pos_mes(d)), [0.0, 0])
            v.append((sm + k * base) / (n + k))
        out[f] = np.array(v)
    return out


# ------------------------------------------------------------------ decisiones
def _habil_anterior(d, n, feriados, hoy):
    """El día hábil `n` días hábiles antes de d (no antes de hoy)."""
    x, c = d, 0
    while c < n and x > hoy:
        x -= dt.timedelta(days=1)
        if habil(x, feriados):
            c += 1
    return max(x, hoy)


def decidir(fechas, centro, p10, p90, saldo0, caja_min, tna_inv, tna_fin, linea=0.0, criterio="prudente",
            anticipacion=2, feriados=(), plazos=(1, 3, 7, 14, 21, 28), tope=None):
    """Todo en USD. `centro`, `p10`, `p90`: saldo al cierre de cada día. Devuelve ventanas de necesidad y escalera de inversión.
    `tope`: lo máximo que se puede colocar (la plata que está en caja y bancos; lo que ya está invertido no se vuelve a invertir)."""
    tope = float("inf") if tope is None else float(tope)
    fer = set(feriados)
    F = [_d(x) for x in fechas]
    hoy = F[0]
    ruta = np.array(p10 if criterio == "prudente" else centro, dtype=float)
    cen = np.array(centro, dtype=float)
    n = len(F)
    # --- ventanas en que el camino queda bajo la caja mínima
    ventanas, i = [], 0
    while i < n:
        if ruta[i] < caja_min:
            j = i
            while j + 1 < n and ruta[j + 1] < caja_min:
                j += 1
            seg = ruta[i:j + 1]
            falt = caja_min - seg
            k = int(np.argmin(seg))
            costo = float(np.sum(falt) * tna_fin / 365.0)
            ventanas.append({
                "desde": F[i].isoformat(), "hasta": F[j].isoformat(), "dias": j - i + 1,
                "pico_fecha": F[i + k].isoformat(), "faltante_max": float(falt.max()), "faltante_prom": float(falt.mean()),
                "costo_estimado": costo,
                "buscar_antes_de": _habil_anterior(F[i], anticipacion, fer, hoy).isoformat(),
                "segura": bool(np.any(cen[i:j + 1] < caja_min)),       # también con el camino esperado
                "cubre_linea": bool(falt.max() <= linea) if linea > 0 else False,
            })
            i = j + 1
        else:
            i += 1
    # --- cuánto se puede invertir hoy y por cuánto tiempo
    escalera = []
    for p in plazos:
        if p > n:
            continue
        piso = min(float(saldo0), float(ruta[:p].min()))
        libre = min(tope, max(0.0, piso - caja_min))
        escalera.append({"plazo": p, "libre": libre, "rendimiento": libre * tna_inv * p / 365.0,
                         "vence": (hoy + dt.timedelta(days=p)).isoformat()})
    # --- fondos libres hasta el fin del horizonte desde cada día (para el gráfico)
    libre_fin = []
    for t in range(n):
        libre_fin.append(min(tope, max(0.0, float(ruta[t:].min()) - caja_min)))
    # --- mejores momentos para colocar a 7 y 14 días (en días hábiles)
    ops = []
    for t in range(n):
        if not habil(F[t], fer):
            continue
        for p in (7, 14):
            if t + p > n:
                continue
            piso = float(ruta[t:t + p].min())
            libre = min(tope, max(0.0, piso - caja_min))
            if libre > 0:
                ops.append({"fecha": F[t].isoformat(), "plazo": p, "libre": libre, "rendimiento": libre * tna_inv * p / 365.0})
    ops.sort(key=lambda o: -o["rendimiento"])
    mejores, vistos = [], set()
    for o in ops:
        clave = (o["fecha"], o["plazo"])
        if clave in vistos:
            continue
        if any(abs((_d(o["fecha"]) - _d(m["fecha"])).days) < 4 and o["plazo"] == m["plazo"] for m in mejores):
            continue
        vistos.add(clave)
        mejores.append(o)
        if len(mejores) == 3:
            break
    return {"ventanas": ventanas, "escalera": escalera, "libre_hasta_fin": libre_fin, "oportunidades": mejores,
            "faltante_max": max([v["faltante_max"] for v in ventanas], default=0.0),
            "costo_total": sum(v["costo_estimado"] for v in ventanas)}


# ------------------------------------------------------------------ seguimiento: lo proyectado contra lo que pasó
def seguimiento(versiones: dict, feriados=()):
    """versiones: {fecha_foto: {"dias":[{fecha, saldo_final}], "saldo_inicial", "tc"}}. Para cada foto f se compara el saldo
    inicial real (en USD) con el saldo del cierre de f-1 que se proyectó en la última foto anterior. Devuelve la lista y el error medio."""
    fs = sorted(versiones)
    out = []
    for i, f in enumerate(fs):
        if i == 0:
            continue
        prev = versiones[fs[i - 1]]
        df = _d(f)
        objetivo = (df - dt.timedelta(days=1)).isoformat()
        pred = next((d["saldo_final"] for d in prev.get("dias", []) if d["fecha"] == objetivo), None)
        real = versiones[f].get("saldo_inicial")
        tc = versiones[f].get("tc") or prev.get("tc") or 1
        if pred is None or real is None:
            continue
        out.append({"fecha": f, "proyectado": pred / tc, "real": real / tc, "error": (pred - real) / tc})
    mae = float(np.mean([abs(x["error"]) for x in out])) if out else None
    return {"puntos": out[-30:], "mae": mae, "n": len(out)}
