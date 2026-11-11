"""Plan de trabajo dentro de la plataforma: tareas del Gantt con su estado, agenda de reuniones, manuales por persona y el
relevamiento de procesos (impositivos, de cierre y controles) que piden las tareas T101 y T111 de la semana 1.

El plan (tareas, hitos, agenda, manuales y objetivos) vive en valor/plan.json; los estados y el relevamiento se guardan
en datos/valor/valor.sqlite con usuario y hora (cada cambio es una fila nueva: queda la historia).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import sqlite3
import time

AQUI = pathlib.Path(__file__).resolve().parent
DB = AQUI.parent / "datos" / "valor" / "valor.sqlite"
ESTADOS = ("pendiente", "en curso", "hecha", "trabada")
PRIORIDADES = ("alta", "media", "baja")
CAMPOS_REL = ("quien", "cuando", "horas_mes", "herramienta", "fuente", "problemas", "coincide", "automatizable", "nota")
_cache: dict = {}


def plan() -> dict:
    return json.loads((AQUI / "plan.json").read_text(encoding="utf-8"))


def _db():
    c = sqlite3.connect(DB)
    c.execute("CREATE TABLE IF NOT EXISTS tarea_estado(id INTEGER PRIMARY KEY, tarea TEXT, estado TEXT, avance INTEGER, prioridad TEXT, nota TEXT, usuario TEXT, momento TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS relevamiento(id INTEGER PRIMARY KEY, proceso TEXT, datos TEXT, usuario TEXT, momento TEXT)")
    return c


def _ultimos(tabla: str, clave: str) -> dict:
    c = _db()
    c.row_factory = sqlite3.Row
    filas = c.execute(f"SELECT * FROM {tabla} WHERE id IN (SELECT MAX(id) FROM {tabla} GROUP BY {clave})").fetchall()
    c.close()
    return {f[clave]: dict(f) for f in filas}


def semana_de(fecha: dt.date, ini: dt.date = dt.date(2026, 11, 9)) -> int:
    return max(1, min(9, (fecha - ini).days // 7 + 1))


def clarion() -> dict:
    """Estado de la conexión de la plataforma con Clarion (tarea T131): usuario configurado y si responde."""
    if _cache.get("cl_t", 0) > time.time() - 300:
        return _cache["cl"]
    r = {"usuario": os.environ.get("DESAB_DB_USER") or "(sin configurar)", "ok": False, "detalle": ""}
    try:
        from db import conectar
        t = time.time(); cn = conectar()
        try:
            cur = cn.cursor(); cur.execute("SELECT MAX(Fecha) FROM cbtes WHERE Fecha <= CURDATE()"); u = cur.fetchone()[0]
        finally:
            cn.close()
        r.update(ok=True, detalle=f"responde en {time.time() - t:.1f} s · último comprobante {u}")
    except Exception as e:  # noqa: BLE001
        r["detalle"] = f"{type(e).__name__}: {str(e)[:160]}"
    _cache["cl"], _cache["cl_t"] = r, time.time()
    return r


def estado() -> dict:
    p = plan()
    est = _ultimos("tarea_estado", "tarea")
    hoy = dt.date.today()
    for t in p["tareas"]:
        e = est.get(t["id"]) or {}
        t["estado"] = e.get("estado") or "pendiente"
        t["avance"] = e.get("avance") if e.get("avance") is not None else (100 if t["estado"] == "hecha" else 0)
        t["prioridad"] = e.get("prioridad") or ("alta" if t["i"] <= "2026-11-20" else "media")
        t["nota"] = e.get("nota") or ""
        t["usuario"], t["momento"] = e.get("usuario"), e.get("momento")
        t["atrasada"] = t["estado"] != "hecha" and t["fin"] < hoy.isoformat()
    p["hoy"] = hoy.isoformat(); p["semana_actual"] = semana_de(hoy)
    try:
        p["clarion"] = clarion()
    except Exception as e:  # noqa: BLE001
        p["clarion"] = {"ok": False, "detalle": str(e)}
    rel = relevamiento()
    p["relevamiento_resumen"] = {"procesos": len(rel["procesos"]), "relevados": sum(1 for x in rel["procesos"] if x.get("datos", {}).get("quien")),
                                 "validados": sum(1 for x in rel["procesos"] if x.get("datos", {}).get("coincide") in ("sí", "parcial", "no"))}
    return p


def guardar_tarea(b: dict, usuario: str) -> dict:
    ids = {t["id"] for t in plan()["tareas"]}
    tid = str(b.get("tarea", ""))
    if tid not in ids:
        raise ValueError("Tarea desconocida.")
    est = b.get("estado") if b.get("estado") in ESTADOS else "pendiente"
    pri = b.get("prioridad") if b.get("prioridad") in PRIORIDADES else None
    av = max(0, min(100, int(b.get("avance") or (100 if est == "hecha" else 0))))
    c = _db()
    c.execute("INSERT INTO tarea_estado(tarea, estado, avance, prioridad, nota, usuario, momento) VALUES (?,?,?,?,?,?,?)",
              (tid, est, av, pri, str(b.get("nota", ""))[:2000], usuario, dt.datetime.now().isoformat(timespec="seconds")))
    c.commit(); c.close()
    return {"ok": True}


def historial_tarea(tid: str) -> list[dict]:
    c = _db(); c.row_factory = sqlite3.Row
    f = [dict(x) for x in c.execute("SELECT estado, avance, prioridad, nota, usuario, momento FROM tarea_estado WHERE tarea=? ORDER BY id DESC LIMIT 30", (tid,))]
    c.close()
    return f


def relevamiento() -> dict:
    """Procesos del mapa de la plataforma (impuestos/procesos.py) con lo que se relevó de cada uno."""
    import impuestos.procesos as P
    guard = _ultimos("relevamiento", "proceso")
    out = []
    # los controles son tuplas (id, qué, fuente A, fuente B, frecuencia, cómo, pantalla, estado)
    ctrl = [{"id": c[0], "nombre": c[1], "que": f"{c[2]} contra {c[3]} · {c[5]}", "momento": c[4], "responsable": c[6],
             "pasos": [{"t": c[2]}, {"t": c[3]}]} for c in P.CONTROLES]
    for grupo, lista, tarea in [("Cierre contable", P.CONTABLES, "T111"), ("Impuestos", P.IMPOSITIVOS, "T101"), ("Controles", ctrl, "T111")]:
        for x in lista:
            g = guard.get(x["id"]) or {}
            out.append({"proceso": x["id"], "grupo": grupo, "tarea": tarea, "nombre": x.get("nombre"), "que": x.get("que", ""),
                        "responsable_mapa": x.get("responsable", ""), "momento_mapa": x.get("momento", ""), "reemplaza": x.get("reemplaza", ""),
                        "pasos": [p.get("t") for p in (x.get("pasos") or [])],
                        "datos": json.loads(g["datos"]) if g.get("datos") else {}, "usuario": g.get("usuario"), "momento": g.get("momento")})
    return {"procesos": out, "campos": CAMPOS_REL}


def guardar_relevamiento(b: dict, usuario: str) -> dict:
    ids = {x["proceso"] for x in relevamiento()["procesos"]}
    pid = str(b.get("proceso", ""))
    if pid not in ids:
        raise ValueError("Proceso desconocido.")
    d = {k: str(b.get(k, ""))[:1500] for k in CAMPOS_REL if b.get(k) not in (None, "")}
    c = _db()
    c.execute("INSERT INTO relevamiento(proceso, datos, usuario, momento) VALUES (?,?,?,?)",
              (pid, json.dumps(d, ensure_ascii=False), usuario, dt.datetime.now().isoformat(timespec="seconds")))
    c.commit(); c.close()
    return {"ok": True}
