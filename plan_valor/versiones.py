"""Versiones del presupuesto y de la caja del EJ27 (USD): cada vez que alguien la guarda queda una foto con nombre, autor, fecha y nota.

Una versión congela:
  · presupuesto: la base por organigrama, el óptimo del plan y la estimación estadística, línea por línea y mes por mes;
  · caja: el valor de cada concepto día por día (real hasta el último día y lo estimado con los cambios manuales vigentes) y el saldo.
Después, lo real de Clarion se compara contra cualquier versión: en el presupuesto (pentagono/resultados.py la ofrece como un presupuesto
más) y en la caja (plan_valor/caja_editable.consulta(version=…)).
"""
from __future__ import annotations

import datetime as dt
import json

import nucleo as N

ESQUEMA = """CREATE TABLE IF NOT EXISTS versiones(id INTEGER PRIMARY KEY AUTOINCREMENT, creado TEXT, usuario TEXT, nombre TEXT, nota TEXT,
    datos TEXT)"""


def _con():
    c = N.sqlite("plan_valor")
    c.execute(ESQUEMA)
    return c


def fijar(nombre: str, nota: str, usuario: str) -> dict:
    from pentagono import resultados as RS
    from . import caja_editable as CE
    if not (nombre or "").strip():
        raise ValueError("Poné un nombre a la versión.")
    R = RS.calcular()
    pres = {p["id"]: {"nombre": p["nombre"], "meses": p["meses"], "lineas": p["lineas"]} for p in R["presupuestos"] if p["id"] in ("org", "plan_optimo", "modelo")}
    C = CE.consulta("dia")
    caja = {"dias": [p["clave"] for p in C["periodos"]], "ultimo_real": C["ultimo_real"],
            "conceptos": {f["id"]: [c["valor"] for c in f["celdas"]] for f in C["filas"]},
            "nombres": {f["id"]: f["nombre"] for f in C["filas"]},
            "saldo": [s["saldo_final"] for s in C["saldos"]], "ajustes_vigentes": C.get("ajustes_vigentes", 0)}
    datos = {"presupuestos": pres, "caja": caja}
    with _con() as c:
        vid = c.execute("INSERT INTO versiones(creado, usuario, nombre, nota, datos) VALUES(?,?,?,?,?)",
                        (dt.datetime.now().isoformat(timespec="seconds"), usuario, nombre.strip(), (nota or "").strip(),
                         json.dumps(N.limpio(datos), ensure_ascii=False))).lastrowid
    N.historial(usuario, "plan_valor", "versión guardada", f"{vid} · {nombre.strip()}", vid)
    return {"id": vid, "nombre": nombre.strip()}


def listar() -> list[dict]:
    with _con() as c:
        return [{"id": i, "creado": cr, "usuario": u, "nombre": n, "nota": no} for i, cr, u, n, no in
                c.execute("SELECT id, creado, usuario, nombre, nota FROM versiones ORDER BY id DESC").fetchall()]


def leer(vid: int) -> dict | None:
    with _con() as c:
        r = c.execute("SELECT id, creado, usuario, nombre, nota, datos FROM versiones WHERE id=?", (int(vid),)).fetchone()
    if not r:
        return None
    return {"id": r[0], "creado": r[1], "usuario": r[2], "nombre": r[3], "nota": r[4], **json.loads(r[5])}
