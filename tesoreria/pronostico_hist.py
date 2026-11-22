"""Tesorería · historia diaria de caja para el pronóstico (19/11/2026). Sólo SELECT sobre la réplica.

Lee, desde julio de 2010, el mismo mayor de caja, bancos y cartera que usa la Caja diaria (consulta `directo_real`), los
cheques propios emitidos (fecha de emisión y de débito: lo que a cada cierre ya está comprometido) y los cheques de
clientes recibidos (fecha de recepción y de vencimiento: la cartera por vencer a cada cierre). Lo guarda en
datos/tesoreria_pronostico/historia.sqlite, aparte de la Caja diaria, para no tocar lo que la vista usa.

    python -m tesoreria.pronostico_hist            # incremental (desde el último día guardado − 10)
    python -m tesoreria.pronostico_hist --todo     # vuelve a leer desde 2010-07-01
"""
from __future__ import annotations

import datetime as dt
import pathlib
import sqlite3
import sys
import time
from collections import defaultdict

RAIZ = pathlib.Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

DIR = RAIZ / "datos" / "tesoreria_pronostico"
BD = DIR / "historia.sqlite"
DESDE = "2010-07-01"
TRAMO = 61

ESQUEMA = """
CREATE TABLE IF NOT EXISTS mov(fecha TEXT, cod TEXT, fam TEXT, signo INTEGER, ars REAL, usd REAL, PRIMARY KEY(fecha, cod, fam, signo));
CREATE TABLE IF NOT EXISTS apertura(cod TEXT PRIMARY KEY, ars REAL, usd REAL);
CREATE TABLE IF NOT EXISTS chp(emision TEXT, debito TEXT, ars REAL, usd REAL, PRIMARY KEY(emision, debito));
CREATE TABLE IF NOT EXISTS ch3(alta TEXT, vence TEXT, ars REAL, usd REAL, PRIMARY KEY(alta, vence));
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
"""

SQL_CHP = """SELECT DATE_FORMAT(m.Fecha,'%Y-%m-%d') emision, DATE_FORMAT(m.Fecha_Acred,'%Y-%m-%d') debito,
       ROUND(SUM(m.Importe),2) ars, ROUND(SUM(COALESCE(m.ImporteM2,0)),2) usd
FROM ban_ctas_mov m WHERE m.Tipo_Movim=1 AND m.IdStatus IN (1,2) AND m.Fecha_Acred IS NOT NULL AND m.Fecha IS NOT NULL
  AND m.Fecha_Acred>='{desde}' GROUP BY 1,2"""
SQL_CH3 = """SELECT DATE_FORMAT(v.Fecha_Alta,'%Y-%m-%d') alta, DATE_FORMAT(v.Fecha_Vence,'%Y-%m-%d') vence,
       ROUND(SUM(COALESCE(v.ImporteM1,v.Importe)),2) ars, ROUND(SUM(COALESCE(v.ImporteM2,0)),2) usd
FROM valores v WHERE v.IdFormaDePago IN ('CH3','TAR') AND v.IdStatus<>0 AND v.IdCliente>0 AND v.Fecha_Vence>='{desde}' GROUP BY 1,2"""


def con():
    DIR.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(BD)
    c.executescript(ESQUEMA)
    return c


def actualizar(todo: bool = False, hoy: dt.date | None = None, avisar=print) -> dict:
    import db
    from tesoreria import fuentes
    Q = fuentes.leer_consultas()
    hoy = hoy or dt.date.today()
    c = con()
    t0 = time.time()
    with db.Sesion() as s:
        if todo or not c.execute("SELECT COUNT(*) FROM apertura").fetchone()[0]:
            c.execute("DELETE FROM mov"); c.execute("DELETE FROM apertura")
            r = s.filas(Q["directo_apertura"].replace("{desde}", DESDE))
            c.executemany("INSERT OR REPLACE INTO apertura VALUES(?,?,?)", [(x["cod"], float(x["ars"] or 0), float(x["usd"] or 0)) for x in r])
            ini = dt.date.fromisoformat(DESDE)
        else:
            ult = c.execute("SELECT MAX(fecha) FROM mov").fetchone()[0]
            ini = dt.date.fromisoformat(ult) - dt.timedelta(days=10)
            c.execute("DELETE FROM mov WHERE fecha>=?", (ini.isoformat(),))
        c.commit()
        while ini <= hoy:
            fin = min(hoy, ini + dt.timedelta(days=TRAMO - 1))
            acc = defaultdict(lambda: [0.0, 0.0])
            for x in s.filas(Q["directo_real"].replace("{desde}", ini.isoformat()).replace("{hasta}", fin.isoformat())):
                a, u = float(x["neto_ars"] or 0), float(x["neto_usd"] or 0)
                k = (x["f"], x["cod"], x["fam"], 1 if (u if u else a) >= 0 else -1)
                acc[k][0] += a; acc[k][1] += u
            c.executemany("INSERT OR REPLACE INTO mov VALUES(?,?,?,?,?,?)", [(*k, v[0], v[1]) for k, v in acc.items()])
            c.commit()
            avisar(f"{ini} a {fin}: {len(acc)} filas ({time.time() - t0:.0f} s)")
            ini = fin + dt.timedelta(days=1)
        for tabla, sql in (("chp", SQL_CHP), ("ch3", SQL_CH3)):
            r = s.filas(sql.replace("{desde}", DESDE))
            c.execute(f"DELETE FROM {tabla}")
            c.executemany(f"INSERT OR REPLACE INTO {tabla} VALUES(?,?,?,?)", [(x[list(x)[0]], x[list(x)[1]], float(x["ars"] or 0), float(x["usd"] or 0)) for x in r if x[list(x)[0]] and x[list(x)[1]]])
            c.commit()
            avisar(f"{tabla}: {len(r)} filas")
    c.execute("INSERT OR REPLACE INTO meta VALUES('actualizado', ?)", (dt.datetime.now().isoformat(timespec="seconds"),))
    c.commit()
    r = dict(zip(("desde", "hasta", "dias"), c.execute("SELECT MIN(fecha), MAX(fecha), COUNT(DISTINCT fecha) FROM mov").fetchone()))
    c.close()
    return r


if __name__ == "__main__":
    print(actualizar("--todo" in sys.argv))
