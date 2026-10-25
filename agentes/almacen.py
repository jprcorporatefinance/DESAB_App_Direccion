"""Registro de los agentes (SQLite «agentes»): corridas, cada paso de cada corrida y la bandeja de propuestas.

Es la auditoría del sistema: qué tarea recibió cada agente, qué herramientas usó y con qué resultado, qué propuso, cómo lo
dictaminó cada nivel y quién lo aprobó o rechazó.
"""
from __future__ import annotations

import datetime as dt
import json

import nucleo as N

ESQUEMA = """
CREATE TABLE IF NOT EXISTS corridas(id INTEGER PRIMARY KEY AUTOINCREMENT, padre INTEGER, agente TEXT, tarea TEXT, usuario TEXT,
    inicio TEXT, fin TEXT, estado TEXT, resultado TEXT, error TEXT, tokens_in INTEGER DEFAULT 0, tokens_out INTEGER DEFAULT 0,
    cache_leido INTEGER DEFAULT 0, modelo TEXT);
CREATE TABLE IF NOT EXISTS pasos(id INTEGER PRIMARY KEY AUTOINCREMENT, corrida INTEGER, fecha TEXT, tipo TEXT, nombre TEXT,
    entrada TEXT, salida TEXT);
CREATE TABLE IF NOT EXISTS propuestas(id INTEGER PRIMARY KEY AUTOINCREMENT, corrida INTEGER, agente TEXT, usuario_origen TEXT,
    fecha TEXT, concepto TEXT, titulo TEXT, monto REAL, cliente INTEGER, accion TEXT, fundamento TEXT, eva REAL, caja REAL,
    nivel_req INTEGER, aprueba TEXT, estado TEXT, dictamenes TEXT, decision_usuario TEXT, decision_fecha TEXT, decision_motivo TEXT);
CREATE TABLE IF NOT EXISTS temarios(id INTEGER PRIMARY KEY AUTOINCREMENT, corrida INTEGER, usuario TEXT, fecha TEXT, titulo TEXT, contenido TEXT);
"""


def guardar_temario(corrida: int, usuario: str, titulo: str, contenido: str) -> int:
    with con() as c:
        return c.execute("INSERT INTO temarios(corrida, usuario, fecha, titulo, contenido) VALUES(?,?,?,?,?)",
                         (corrida, usuario, _ahora(), titulo, contenido)).lastrowid


def _ahora() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def con():
    c = N.sqlite("agentes")
    c.executescript(ESQUEMA)
    if "pendiente_de" not in {r[1] for r in c.execute("PRAGMA table_info(propuestas)")}:
        c.execute("ALTER TABLE propuestas ADD COLUMN pendiente_de TEXT")      # agente que la tiene que dictaminar ahora
    if "datos" not in {r[1] for r in c.execute("PRAGMA table_info(propuestas)")}:
        c.execute("ALTER TABLE propuestas ADD COLUMN datos TEXT")             # lo que se aplica al aprobar (p. ej. las acciones del plan de caja)
    return c


def nueva_corrida(agente: str, tarea: str, usuario: str, padre: int | None, modelo: str) -> int:
    with con() as c:
        return c.execute("INSERT INTO corridas(padre, agente, tarea, usuario, inicio, estado, modelo) VALUES(?,?,?,?,?,?,?)",
                         (padre, agente, tarea, usuario, _ahora(), "corriendo", modelo)).lastrowid


def cerrar_corrida(cid: int, estado: str, resultado: str = "", error: str = ""):
    with con() as c:
        c.execute("UPDATE corridas SET fin=?, estado=?, resultado=?, error=? WHERE id=?", (_ahora(), estado, resultado, error, cid))


def sumar_uso(cid: int, uso):
    if uso is None:
        return
    with con() as c:
        c.execute("UPDATE corridas SET tokens_in=tokens_in+?, tokens_out=tokens_out+?, cache_leido=cache_leido+? WHERE id=?",
                  ((getattr(uso, "input_tokens", 0) or 0) + (getattr(uso, "cache_creation_input_tokens", 0) or 0),
                   getattr(uso, "output_tokens", 0) or 0, getattr(uso, "cache_read_input_tokens", 0) or 0, cid))


def paso(cid: int, tipo: str, nombre: str = "", entrada=None, salida=None):
    js = lambda x: x if isinstance(x, str) or x is None else json.dumps(x, ensure_ascii=False, default=str)  # noqa: E731
    with con() as c:
        c.execute("INSERT INTO pasos(corrida, fecha, tipo, nombre, entrada, salida) VALUES(?,?,?,?,?,?)",
                  (cid, _ahora(), tipo, nombre, (js(entrada) or "")[:20000], (js(salida) or "")[:20000]))


def filas(sql: str, args=()) -> list[dict]:
    with con() as c:
        cur = c.execute(sql, args)
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def corrida(cid: int) -> dict | None:
    r = filas("SELECT * FROM corridas WHERE id=?", (cid,))
    if not r:
        return None
    out = r[0]
    out["pasos"] = filas("SELECT * FROM pasos WHERE corrida=? ORDER BY id", (cid,))
    out["hijas"] = [corrida(h["id"]) for h in filas("SELECT id FROM corridas WHERE padre=? ORDER BY id", (cid,))]
    out["propuestas"] = filas("SELECT id, titulo, estado FROM propuestas WHERE corrida=?", (cid,))
    return out


def arbol_ids(cid: int) -> list[int]:
    """La corrida y todas sus descendientes."""
    out, cola = [], [cid]
    while cola:
        x = cola.pop()
        out.append(x)
        cola += [r["id"] for r in filas("SELECT id FROM corridas WHERE padre=?", (x,))]
    return out


def raiz_de(cid: int) -> int:
    while True:
        r = filas("SELECT padre FROM corridas WHERE id=?", (cid,))
        if not r or r[0]["padre"] is None:
            return cid
        cid = r[0]["padre"]


def propuesta(pid: int) -> dict | None:
    r = filas("SELECT * FROM propuestas WHERE id=?", (pid,))
    if not r:
        return None
    p = r[0]
    p["dictamenes"] = json.loads(p["dictamenes"] or "[]")
    return p


def guardar_propuesta(**k) -> int:
    with con() as c:
        cols = list(k)
        return c.execute(f"INSERT INTO propuestas({','.join(cols)}) VALUES({','.join('?' * len(cols))})", [k[x] for x in cols]).lastrowid


def actualizar_propuesta(pid: int, **k):
    if "dictamenes" in k and not isinstance(k["dictamenes"], str):
        k["dictamenes"] = json.dumps(k["dictamenes"], ensure_ascii=False)
    with con() as c:
        c.execute(f"UPDATE propuestas SET {', '.join(f'{x}=?' for x in k)} WHERE id=?", [*k.values(), pid])
