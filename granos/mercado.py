"""Mercado de A3 Mercados (ex Matba Rofex): ajustes diarios de futuros y opciones, guardados en el SQLite `granos`.

Fuente pública, sin clave:
    GET https://apicem.matbarofex.com.ar/api/v2/closing-prices?segment=<Agropecuario|Monedas>&type=<FUT|OPT>
        &excludeEmptyVol=false&from=YYYY-MM-DD&to=YYYY-MM-DD&page=N&pageSize=M
La respuesta trae {data[], page, pageSize, totalEntries}. Por defecto pagina de a 100; acepta pageSize hasta (al menos) 5000,
así que se pide de a 5000 y se recorren las páginas hasta cubrir totalEntries. Se baja por meses para que cada pedido sea chico.

Símbolos: SOJ.ROS/MAY27 (soja Rosario, USD/t), MAI.ROS/ABR27, TRI.ROS/DIC26, GIR.ROS/FEB27, SOR.ROS/DIS26 (disponible),
*.ROS.P/DIS26 (disponible en pesos), *.MIN (minis), SOY.CME/CRN.CME (réplicas de Chicago), DLR102026 (dólar, vence el último
día hábil de oct-2026; impliedRate = tasa implícita en pesos, TNA %). Opciones: «SOJ.ROS/MAY27 360 P».

El ajuste de soja y maíz se fija a las 17:00: la actualización automática corre los días hábiles después de las 17:30.
"""
from __future__ import annotations

import calendar
import datetime as dt
import json
import re
import threading
import time
import traceback
import urllib.parse
import urllib.request

import nucleo as N

URL = "https://apicem.matbarofex.com.ar/api/v2/closing-prices"
PAGINA = 5000
MESES = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]
# cereal de la plataforma -> producto de A3 (futuro en USD/t, Rosario)
PRODUCTO = {"Soja": "SOJ.ROS", "Maíz": "MAI.ROS", "Trigo": "TRI.ROS", "Girasol": "GIR.ROS", "Sorgo": "SOR.ROS"}
# posición de cosecha: meses de la cosecha de cada cereal en orden de preferencia
COSECHA = {"Soja": [5], "Maíz": [4, 7], "Trigo": [12, 1], "Girasol": [2, 3], "Sorgo": [5, 4], "Cebada": [12, 1]}
HISTORIA_DIAS = 740        # ~2 años
OPCIONES_DIAS = 45         # de las opciones se guarda sólo la última parte (son muchas filas y se usan para la prima)
HORA_AJUSTE = (17, 30)

_estado = {"corriendo": False, "paso": "", "ultimo": None, "error": None, "filas": 0}
_lock = threading.Lock()


# ------------------------------------------------------------------ almacén
def _con():
    c = N.sqlite("granos")
    c.execute("""CREATE TABLE IF NOT EXISTS ajustes(fecha TEXT, simbolo TEXT, segmento TEXT, tipo TEXT, producto TEXT,
                 ajuste REAL, apertura REAL, maximo REAL, minimo REAL, cierre REAL, interes_abierto REAL, volumen REAL,
                 unidades_ia REAL, tasa_implicita REAL, subyacente TEXT, opcion TEXT, strike REAL, PRIMARY KEY(fecha, simbolo))""")
    c.execute("CREATE INDEX IF NOT EXISTS ajustes_simbolo ON ajustes(simbolo, fecha)")
    c.execute("CREATE TABLE IF NOT EXISTS descargas(momento TEXT, desde TEXT, hasta TEXT, segmento TEXT, tipo TEXT, filas INTEGER, usuario TEXT, error TEXT)")
    return c


def _get(params: dict, intentos: int = 3) -> dict:
    url = URL + "?" + urllib.parse.urlencode(params)
    for i in range(intentos):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "DESAB-plataforma/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            if i == intentos - 1:
                raise
            time.sleep(2 * (i + 1))
    return {}


def bajar(desde: dt.date, hasta: dt.date, segmento: str = "Agropecuario", tipo: str = "FUT", traer=None) -> list[dict]:
    """Todas las filas del rango, recorriendo las páginas (pageSize=5000 hasta cubrir totalEntries)."""
    traer = traer or _get
    filas, pagina = [], 1
    while True:
        d = traer({"segment": segmento, "type": tipo, "excludeEmptyVol": "false", "from": desde.isoformat(), "to": hasta.isoformat(),
                   "page": pagina, "pageSize": PAGINA})
        datos = d.get("data") or []
        filas += datos
        total = int(d.get("totalEntries") or 0)
        tam = int(d.get("pageSize") or PAGINA)
        if not datos or pagina * tam >= total:
            break
        pagina += 1
    return filas


def _guardar(filas: list[dict], segmento: str, tipo: str) -> int:
    if not filas:
        return 0
    with _con() as c:
        c.executemany("INSERT OR REPLACE INTO ajustes VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", [(
            str(x.get("dateTime"))[:10], x.get("symbol"), segmento, tipo, x.get("product"), x.get("settlement"), x.get("open"),
            x.get("high"), x.get("low"), x.get("close"), x.get("openInterest"), x.get("volume"), x.get("unitsOpenInterest"),
            x.get("impliedRate"), x.get("underlying"), x.get("optionType"), x.get("strikePrice")) for x in filas if x.get("symbol")])
    return len(filas)


def _meses(desde: dt.date, hasta: dt.date):
    a = desde
    while a <= hasta:
        fin = min(hasta, dt.date(a.year, a.month, calendar.monthrange(a.year, a.month)[1]))
        yield a, fin
        a = fin + dt.timedelta(days=1)


def ultima_fecha(segmento: str | None = None, tipo: str = "FUT") -> str | None:
    with _con() as c:
        q = "SELECT MAX(fecha) FROM ajustes WHERE tipo=?" + (" AND segmento=?" if segmento else "")
        r = c.execute(q, (tipo, segmento) if segmento else (tipo,)).fetchone()
    return r[0] if r else None


def actualizar(usuario: str = "sistema", dias: int | None = None, traer=None) -> dict:
    """Trae lo que falta (o los últimos `dias`): futuros agro y dólar desde ~2 años o desde el último día guardado; opciones, el último mes y medio."""
    if not _lock.acquire(blocking=False):
        return {"ok": True, "ya": True}
    t0 = time.time()
    _estado.update(corriendo=True, error=None, filas=0)
    hoy = dt.date.today()
    total = 0
    try:
        for seg, tipo, hist in (("Agropecuario", "FUT", HISTORIA_DIAS), ("Monedas", "FUT", HISTORIA_DIAS), ("Agropecuario", "OPT", OPCIONES_DIAS)):
            ult = ultima_fecha(seg, tipo)
            if dias:
                desde = hoy - dt.timedelta(days=dias)
            elif ult:
                desde = dt.date.fromisoformat(ult) - dt.timedelta(days=3)     # se repiten 3 días: A3 corrige ajustes a veces
            else:
                desde = hoy - dt.timedelta(days=hist)
            desde = max(desde, hoy - dt.timedelta(days=hist))
            for a, b in _meses(desde, hoy):
                _estado["paso"] = f"{seg} {tipo} {a:%m/%Y}"
                try:
                    n = _guardar(bajar(a, b, seg, tipo, traer), seg, tipo)
                    err = None
                except Exception as e:
                    n, err = 0, f"{type(e).__name__}: {e}"
                    _estado["error"] = err
                total += n
                _estado["filas"] = total
                with _con() as c:
                    c.execute("INSERT INTO descargas VALUES(?,?,?,?,?,?,?,?)", (dt.datetime.now().isoformat(timespec="seconds"), a.isoformat(),
                                                                                b.isoformat(), seg, tipo, n, usuario, err))
        with _con() as c:   # las opciones viejas no se usan: se borran para que el archivo no crezca
            c.execute("DELETE FROM ajustes WHERE tipo='OPT' AND fecha < ?", ((hoy - dt.timedelta(days=OPCIONES_DIAS)).isoformat(),))
        _estado["ultimo"] = dt.datetime.now().isoformat(timespec="seconds")
        N.historial(usuario, "granos", "mercado_actualizar", f"{total} filas de A3 en {time.time() - t0:.0f} s")
        return {"ok": True, "filas": total, "segundos": round(time.time() - t0, 1), "error": _estado["error"]}
    except Exception as e:
        traceback.print_exc()
        _estado["error"] = f"{type(e).__name__}: {e}"
        return {"ok": False, "error": _estado["error"]}
    finally:
        _estado.update(corriendo=False, paso="")
        _lock.release()


def estado() -> dict:
    with _con() as c:
        r = c.execute("SELECT MAX(fecha), MIN(fecha), COUNT(*) FROM ajustes WHERE tipo='FUT'").fetchone()
        d = c.execute("SELECT momento, usuario, error FROM descargas ORDER BY momento DESC LIMIT 1").fetchone()
    return {**_estado, "ultimo_ajuste": r[0], "desde": r[1], "filas_guardadas": r[2],
            "ultima_descarga": d[0] if d else None, "ultima_descarga_usuario": d[1] if d else None, "ultima_descarga_error": d[2] if d else None}


def _habil(d: dt.date) -> bool:
    return d.weekday() < 5


def programador():
    """Hilo diario: al arrancar completa lo que falte; después, cada día hábil pasadas las 17:30 trae el ajuste del día."""
    time.sleep(5)
    while True:
        try:
            ahora = dt.datetime.now()
            ult = ultima_fecha("Agropecuario")
            hoy = ahora.date()
            falta_hoy = _habil(hoy) and (ahora.hour, ahora.minute) >= HORA_AJUSTE and (ult or "") < hoy.isoformat()
            atrasado = not ult or (hoy - dt.date.fromisoformat(ult)).days > 4
            if (falta_hoy or atrasado) and not _estado["corriendo"]:
                actualizar("automático")
        except Exception:
            traceback.print_exc()
        time.sleep(900)


# ------------------------------------------------------------------ símbolos
def vencimiento(simbolo: str) -> dt.date | None:
    """Fin del mes de la posición: «SOJ.ROS/MAY27» -> 31/05/2027; «DLR102026» -> 30/10/2026 (último hábil); DIS -> None."""
    m = re.search(r"/([A-Z]{3})(\d{2})(?:\s|$)", simbolo)
    if m and m.group(1) in MESES:
        a, mm = 2000 + int(m.group(2)), MESES.index(m.group(1)) + 1
    else:
        m = re.match(r"^DLR(\d{2})(\d{4})$", simbolo)
        if not m:
            return None
        a, mm = int(m.group(2)), int(m.group(1))
    d = dt.date(a, mm, calendar.monthrange(a, mm)[1])
    while d.weekday() >= 5:
        d -= dt.timedelta(days=1)
    return d


def ym(simbolo: str) -> str | None:
    v = vencimiento(simbolo)
    return v.strftime("%Y-%m") if v else None


def simbolo_de(cereal: str, ym_: str) -> str | None:
    p = PRODUCTO.get(cereal)
    if not p:
        return None
    a, m = int(ym_[:4]), int(ym_[5:7])
    return f"{p}/{MESES[m - 1]}{str(a)[2:]}"


# ------------------------------------------------------------------ lecturas
def _filas(sql: str, args=()) -> list[dict]:
    with _con() as c:
        cur = c.execute(sql, args)
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def fecha_anterior(fecha: str, dias: int) -> str | None:
    """Última rueda guardada en o antes de `fecha` − `dias`."""
    lim = (dt.date.fromisoformat(fecha) - dt.timedelta(days=dias)).isoformat()
    with _con() as c:
        r = c.execute("SELECT MAX(fecha) FROM ajustes WHERE segmento='Agropecuario' AND tipo='FUT' AND fecha<=?", (lim,)).fetchone()
    return r[0] if r else None


def fecha_ajuste() -> str | None:
    return ultima_fecha("Agropecuario")


def ajustes_del_dia(fecha: str | None = None, segmento: str = "Agropecuario") -> list[dict]:
    fecha = fecha or ultima_fecha(segmento)
    if not fecha:
        return []
    filas = _filas("""SELECT a.*, (SELECT b.ajuste FROM ajustes b WHERE b.simbolo=a.simbolo AND b.fecha<a.fecha ORDER BY b.fecha DESC LIMIT 1) anterior
                      FROM ajustes a WHERE a.fecha=? AND a.segmento=? AND a.tipo='FUT' ORDER BY a.simbolo""", (fecha, segmento))
    for f in filas:
        f["ym"] = ym(f["simbolo"])
        f["variacion"] = (f["ajuste"] - f["anterior"]) if f.get("anterior") not in (None, 0) and f.get("ajuste") is not None else None
    return filas


def curva(cereal: str, fecha: str | None = None) -> list[dict]:
    """Futuros en USD/t de un cereal (Rosario) en una fecha, ordenados por vencimiento; el disponible va primero con ym=None."""
    p = PRODUCTO.get(cereal)
    if not p:
        return []
    fecha = fecha or ultima_fecha("Agropecuario")
    filas = _filas("SELECT simbolo, ajuste, interes_abierto, volumen, unidades_ia FROM ajustes WHERE fecha=? AND tipo='FUT' AND simbolo LIKE ? "
                   "AND simbolo NOT LIKE '%.P/%' AND ajuste>0", (fecha, p + "/%"))
    for f in filas:
        f["ym"] = ym(f["simbolo"])
        f["disponible"] = "/DIS" in f["simbolo"]
    return sorted(filas, key=lambda f: (f["ym"] or "0000"))


def futuro_para(cereal: str, ym_: str | None, fecha: str | None = None) -> dict | None:
    """Futuro que corresponde a un mes de entrega: el de ese mes si cotiza; si no, el siguiente que cotice; si no, el último.
    ym_ None o pasado -> disponible (o la posición más cercana)."""
    c = [f for f in curva(cereal, fecha)]
    if not c:
        return None
    fut = [f for f in c if f["ym"]]
    hoy = dt.date.today().strftime("%Y-%m")
    if not ym_ or ym_ <= hoy:
        dis = [f for f in c if f["disponible"]]
        return dis[0] if dis else (fut[0] if fut else None)
    for f in fut:
        if f["ym"] >= ym_:
            return f
    return fut[-1] if fut else None


def cercana(cereal: str, fecha: str | None = None) -> dict | None:
    """Posición más cercana con interés abierto (sin el disponible)."""
    fut = [f for f in curva(cereal, fecha) if f["ym"] and f["ym"] >= dt.date.today().strftime("%Y-%m")]
    con_ia = [f for f in fut if (f.get("interes_abierto") or 0) > 0]
    return (con_ia or fut or [None])[0]


def posicion_cosecha(cereal: str, desde: dt.date | None = None, fecha: str | None = None) -> dict | None:
    """Próxima posición de cosecha del cereal (soja mayo, maíz abril, trigo diciembre, girasol febrero) que cotice."""
    desde = desde or dt.date.today()
    meses = COSECHA.get(cereal, [5])
    fut = [f for f in curva(cereal, fecha) if f["ym"] and f["ym"] > desde.strftime("%Y-%m")]
    for f in fut:
        if int(f["ym"][5:7]) in meses:
            return f
    return None


def mes_cosecha(cereal: str, desde: dt.date | None = None) -> str:
    """Primer mes de cosecha posterior a `desde` (aunque no cotice)."""
    desde = desde or dt.date.today()
    m0 = COSECHA.get(cereal, [5])[0]
    a = desde.year if desde.month < m0 else desde.year + 1
    return f"{a}-{m0:02d}"


def serie(simbolo: str, desde: str | None = None) -> list[dict]:
    return _filas("SELECT fecha, ajuste, interes_abierto, volumen, tasa_implicita FROM ajustes WHERE simbolo=? AND tipo='FUT' "
                  + ("AND fecha>=? " if desde else "") + "ORDER BY fecha", (simbolo, desde) if desde else (simbolo,))


def precio(simbolo: str, fecha: str | None = None) -> float | None:
    """Ajuste del símbolo en la fecha (o el último anterior)."""
    with _con() as c:
        r = c.execute("SELECT ajuste FROM ajustes WHERE simbolo=? AND fecha<=? AND ajuste>0 ORDER BY fecha DESC LIMIT 1",
                      (simbolo, fecha or "9999")).fetchone()
    return r[0] if r else None


def serie_cosecha(cereal: str) -> dict:
    """Evolución histórica de la posición de cosecha vigente y de la del año anterior (para comparar)."""
    p = posicion_cosecha(cereal)
    out = {"cereal": cereal, "simbolo": p["simbolo"] if p else None, "serie": serie(p["simbolo"]) if p else []}
    if p:
        a = int(p["ym"][:4]) - 1
        s_ant = simbolo_de(cereal, f"{a}-{p['ym'][5:7]}")
        out["anterior"] = {"simbolo": s_ant, "serie": serie(s_ant)}
    return out


def tamano_contrato(cereal: str) -> dict:
    """Toneladas por contrato verificadas con A3: unidades de interés abierto / contratos abiertos del último ajuste."""
    p = PRODUCTO.get(cereal)
    if not p:
        return {"t": 100.0, "fuente": "supuesto"}
    with _con() as c:
        r = c.execute("SELECT SUM(unidades_ia), SUM(interes_abierto) FROM ajustes WHERE simbolo LIKE ? AND simbolo NOT LIKE '%.P/%' "
                      "AND fecha=(SELECT MAX(fecha) FROM ajustes WHERE simbolo LIKE ?) AND interes_abierto>0", (p + "/%", p + "/%")).fetchone()
    if r and r[0] and r[1]:
        return {"t": round(r[0] / r[1], 2), "fuente": f"A3: {r[0]:,.0f} t en {r[1]:,.0f} contratos abiertos"}
    return {"t": 100.0, "fuente": "supuesto (sin interés abierto para verificar)"}


def opciones(subyacente: str, fecha: str | None = None) -> list[dict]:
    with _con() as c:
        f = fecha or c.execute("SELECT MAX(fecha) FROM ajustes WHERE tipo='OPT' AND subyacente=?", (subyacente,)).fetchone()[0]
    if not f:
        return []
    return _filas("SELECT simbolo, opcion, strike, ajuste, interes_abierto, volumen FROM ajustes WHERE tipo='OPT' AND subyacente=? AND fecha=? "
                  "ORDER BY opcion, strike", (subyacente, f))


# ------------------------------------------------------------------ dólar futuro
def dolar(fecha: str | None = None) -> dict:
    """Curva de DLR: ajuste, tasa implícita (TNA que informa A3), devaluación implícita mensual y acumulada; contado implícito."""
    fecha = fecha or ultima_fecha("Monedas")
    if not fecha:
        return {"fecha": None, "curva": []}
    filas = _filas("SELECT simbolo, ajuste, tasa_implicita, interes_abierto, volumen FROM ajustes WHERE fecha=? AND segmento='Monedas' "
                   "AND tipo='FUT' AND simbolo GLOB 'DLR[0-9]*' AND ajuste>0", (fecha,))
    tasa_fecha = fecha
    if filas and all(f.get("tasa_implicita") is None for f in filas):
        # A3 a veces publica el ajuste del día sin la tasa implícita: se toma la de la última rueda que la trae
        with _con() as c:
            r = c.execute("SELECT MAX(fecha) FROM ajustes WHERE fecha<? AND segmento='Monedas' AND tipo='FUT' AND simbolo GLOB 'DLR[0-9]*' "
                          "AND tasa_implicita IS NOT NULL", (fecha,)).fetchone()
        if r and r[0]:
            tasa_fecha = r[0]
            prev = {x["simbolo"]: x["tasa_implicita"] for x in _filas(
                "SELECT simbolo, tasa_implicita FROM ajustes WHERE fecha=? AND segmento='Monedas' AND tipo='FUT' AND simbolo GLOB 'DLR[0-9]*'", (tasa_fecha,))}
            for f in filas:
                f["tasa_implicita"] = prev.get(f["simbolo"])
    for f in filas:
        f["vence"] = vencimiento(f["simbolo"])
        f["ym"] = f["vence"].strftime("%Y-%m") if f["vence"] else None
    filas = sorted([f for f in filas if f["vence"]], key=lambda f: f["vence"])
    d0 = dt.date.fromisoformat(fecha)
    spot = None
    for f in filas:   # contado implícito: F / (1 + TNA · días / 365) con la primera posición que tenga tasa
        dias = (f["vence"] - d0).days
        if f.get("tasa_implicita") and dias > 0:
            spot = f["ajuste"] / (1 + f["tasa_implicita"] / 100 * dias / 365)
            break
    ant = spot
    for f in filas:
        f["dias"] = (f["vence"] - d0).days
        f["deval_mes"] = (f["ajuste"] / ant - 1) if ant else None
        f["deval_acum"] = (f["ajuste"] / spot - 1) if spot else None
        f["tna"] = (f["tasa_implicita"] / 100) if f.get("tasa_implicita") is not None else None
        f["tea"] = ((1 + f["deval_acum"]) ** (365 / f["dias"]) - 1) if spot and f["dias"] > 0 else None
        ant = f["ajuste"]
        f["vence"] = f["vence"].isoformat()
    return {"fecha": fecha, "tasa_fecha": tasa_fecha, "contado_implicito": spot, "curva": filas}


def historia_dolar(simbolo: str | None = None) -> list[dict]:
    if not simbolo:
        d = dolar()
        simbolo = d["curva"][0]["simbolo"] if d["curva"] else None
    return serie(simbolo) if simbolo else []
