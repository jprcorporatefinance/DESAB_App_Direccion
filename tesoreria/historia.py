"""Tesorería · historia diaria de caja y banco, por familia de contrapartida (para el planificador de caja).

Guarda en el SQLite del módulo el movimiento neto de cada día de las cuentas de bancos y caja (consulta `caja_diaria`),
partido en familias según la cuenta de la otra pata del asiento: cobranzas de clientes, valores depositados, pagos a
proveedores, cheques propios, impuestos, sueldos, deuda, inversiones, gastos y otras. La primera vez lee desde
`historia_desde` (por defecto 2022-01-01, unos 12 s); después sólo relee la última semana (por si se cargaron asientos con
fecha atrasada). Se llama sola al final de cada foto del día: cada mañana queda cargado el día anterior.

Los movimientos entre caja/bancos e inversiones (familia INV) no cambian la liquidez (el disponible incluye las
inversiones), así que se guardan pero no cuentan en el total.
"""
from __future__ import annotations

import datetime as dt
import random
import traceback
from collections import defaultdict

import nucleo as N

from . import servicio as S

DESDE_DEFECTO = "2022-01-01"
SOLAPE_DIAS = 7
SIN_LIQUIDEZ = ("INV",)        # familias que no cambian la liquidez (CB ⇄ inversiones)
NOMBRES = {"CLI": "Cobranzas de clientes", "VAL": "Cheques y valores depositados", "PRO": "Pagos a proveedores",
           "CPR": "Cheques propios que se debitan", "FIS": "Impuestos", "SUE": "Sueldos y cargas",
           "FIN": "Préstamos y deuda financiera", "GAS": "Gastos", "VTA": "Ventas de contado", "OTR": "Otros",
           "INV": "Inversiones (movimiento interno)"}

ESQUEMA = ("CREATE TABLE IF NOT EXISTS caja_hist_fam(fecha TEXT, fam TEXT, neto_usd REAL, neto_ars REAL, t TEXT, "
           "PRIMARY KEY(fecha, fam));")


def _asegurar():
    S.q(ESQUEMA)


def familias():
    """{familia: {fecha_iso: neto_usd}} de todo lo guardado."""
    _asegurar()
    out = defaultdict(dict)
    for f, fam, v in S.q("SELECT fecha, fam, neto_usd FROM caja_hist_fam ORDER BY fecha"):
        out[fam][f] = float(v or 0)
    return out


def serie(fam=None):
    """{fecha_iso: neto_usd} del total que cambia la liquidez (todas las familias menos las internas)."""
    fam = fam if fam is not None else familias()
    tot = defaultdict(float)
    for k, d in fam.items():
        if k in SIN_LIQUIDEZ:
            continue
        for f, v in d.items():
            tot[f] += v
    return dict(sorted(tot.items()))


def estado():
    _asegurar()
    r = S.q("SELECT MIN(fecha), MAX(fecha), COUNT(DISTINCT fecha), MAX(t) FROM caja_hist_fam", uno=True)
    return {"desde": r[0], "hasta": r[1], "dias": r[2], "actualizada": r[3]}


def _guardar(filas):
    if not filas:
        return 0
    with S._lock:
        c = S._con()
        try:
            c.execute(ESQUEMA)
            c.executemany("INSERT OR REPLACE INTO caja_hist_fam(fecha,fam,neto_usd,neto_ars,t) VALUES(?,?,?,?,?)", filas)
            c.commit()
        finally:
            c.close()
    return len(filas)


def _demo(desde: dt.date, hasta: dt.date):
    """Historia de demostración: familias con media propia, ruido con reversión y más movimiento en cosecha."""
    rnd = random.Random(11)
    media = {"VAL": 120e3, "PRO": -126e3, "CLI": 70e3, "CPR": -48e3, "FIS": -34e3, "GAS": -12e3, "SUE": -10e3, "OTR": 0.0, "INV": 0.0}
    desvio = {"VAL": 170e3, "PRO": 250e3, "CLI": 120e3, "CPR": 160e3, "FIS": 80e3, "GAS": 80e3, "SUE": 70e3, "OTR": 130e3, "INV": 400e3}
    filas, prev = [], {k: 0.0 for k in media}
    d = desde
    ahora = S._ahora()
    while d <= hasta:
        if d.weekday() < 5:
            vol = {4: 1.3, 5: 1.2, 6: 2.1, 7: 2.0, 10: .7, 11: .7}.get(d.month, 1.0)
            for k in media:
                x = media[k] * vol + rnd.gauss(0, desvio[k]) * vol - 0.27 * prev[k]
                if k == "SUE" and d.day > 5:
                    x = 0.0
                if k == "FIS" and not 10 <= d.day <= 21:
                    x *= 0.3
                prev[k] = x
                filas.append((d.isoformat(), k, round(x, 2), round(x * 1450, 2), ahora))
        d += dt.timedelta(days=1)
    return filas


def actualizar(hoy: dt.date | None = None) -> dict:
    """Trae lo que falta de la historia. Nunca corta la foto del día: devuelve el aviso en vez de levantar el error."""
    hoy = hoy or dt.date.today()
    try:
        _asegurar()
        ult = S.q("SELECT MAX(fecha) FROM caja_hist_fam", uno=True)[0]
        P = S.parametros()
        desde = (dt.date.fromisoformat(ult) - dt.timedelta(days=SOLAPE_DIAS)) if ult else dt.date.fromisoformat(str(P.get("historia_desde") or DESDE_DEFECTO))
        if N.CFG["demo"]:
            filas = _demo(desde, hoy - dt.timedelta(days=1))
        else:
            import db
            from . import fuentes
            sql = fuentes.leer_consultas()["caja_diaria"].replace("{desde}", desde.isoformat())
            with db.Sesion() as s:
                r = s.filas(sql)
            ahora = S._ahora()
            filas = [(x["f"], x["fam"], float(x["neto_usd"] or 0), float(x["neto_ars"] or 0), ahora) for x in r]
        n = _guardar(filas)
        return {"ok": True, "filas": n, **estado()}
    except Exception as e:  # la historia es un complemento: no puede impedir la foto del día
        traceback.print_exc()
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
