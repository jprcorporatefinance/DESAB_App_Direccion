"""Núcleo común de la plataforma DESAB: configuración, acceso, serialización, almacenes SQLite e historial.

Cada módulo (paquete tesoreria/, bancos/, granos/, reporting/, direccion/, analisis/) expone `rutas() -> list[Route]` con sus
rutas bajo /api/<modulo>/... y usa estas utilidades. Nada de lo que está acá escribe en la base del ERP: la base se lee siempre
en modo READ ONLY (db.py). Lo que la gente edita va a SQLite propios en DESAB_DIR_TRABAJO.
"""
from __future__ import annotations

import base64
import datetime as dt
import json
import math
import os
import pathlib
import secrets
import sqlite3
import time
import traceback

import numpy as np
import pandas as pd
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

AQUI = pathlib.Path(__file__).resolve().parent
TRABAJO = pathlib.Path(os.environ.get("DESAB_DIR_TRABAJO") or (AQUI / "datos"))
TRABAJO.mkdir(parents=True, exist_ok=True)

CFG = {"puerto": int(os.environ.get("DESAB_APP_PUERTO", "8790")), "host": os.environ.get("DESAB_APP_HOST", "127.0.0.1"),
       "clave": os.environ.get("DESAB_APP_CLAVE", ""), "clave_lectura": os.environ.get("DESAB_APP_CLAVE_LECTURA", ""),
       "demo": os.environ.get("DESAB_DEMO", "0") == "1"}


# ------------------------------------------------------------------ almacenes
def sqlite(nombre: str) -> sqlite3.Connection:
    """Conexión al SQLite del módulo (datos editados por la gente, fotos, parámetros). Un archivo por módulo."""
    c = sqlite3.connect(TRABAJO / f"{nombre}.sqlite", timeout=30)
    c.execute("PRAGMA journal_mode=WAL")
    return c


def historial(usuario: str, modulo: str, accion: str, detalle: str = "", referencia=None):
    with sqlite("plataforma") as c:
        c.execute("CREATE TABLE IF NOT EXISTS historial(fecha TEXT, usuario TEXT, modulo TEXT, accion TEXT, referencia TEXT, detalle TEXT)")
        c.execute("INSERT INTO historial VALUES(?,?,?,?,?,?)", (dt.datetime.now().isoformat(timespec="seconds"), usuario, modulo, accion,
                                                                 None if referencia is None else str(referencia), (detalle or "")[:2000]))


def leer_historial(modulo: str | None = None, limite: int = 300) -> list[dict]:
    with sqlite("plataforma") as c:
        c.execute("CREATE TABLE IF NOT EXISTS historial(fecha TEXT, usuario TEXT, modulo TEXT, accion TEXT, referencia TEXT, detalle TEXT)")
        q = "SELECT * FROM historial" + (" WHERE modulo=?" if modulo else "") + " ORDER BY fecha DESC LIMIT ?"
        filas = c.execute(q, ((modulo, limite) if modulo else (limite,))).fetchall()
    return [dict(zip(("fecha", "usuario", "modulo", "accion", "referencia", "detalle"), r)) for r in filas]


# Credenciales cargadas desde la pantalla: un archivo por credencial, fuera del repositorio y fuera de DESAB_DIR_TRABAJO
# (no viajan en los respaldos de datos). En Docker, DESAB_SECRETOS apunta a un volumen propio.
SECRETOS = pathlib.Path(os.environ.get("DESAB_SECRETOS") or (pathlib.Path.home() / ".desab" / "secretos"))


def secreto(nombre: str) -> str | None:
    """Credenciales de integraciones (Interbanking, Primary): variable de entorno, archivo <NOMBRE>_FILE o la carpeta de
    secretos de la plataforma, en ese orden. Nunca se loguean."""
    v = os.environ.get(nombre)
    if v:
        return v
    f = os.environ.get(nombre + "_FILE")
    if f and os.path.exists(f):
        return pathlib.Path(f).read_text(encoding="utf-8").strip()
    p = SECRETOS / nombre
    if p.is_file():
        return p.read_text(encoding="utf-8").strip() or None
    return None


def origen_secreto(nombre: str) -> str | None:
    """De dónde sale la credencial (entorno, archivo o plataforma), sin leer su valor."""
    if os.environ.get(nombre):
        return "entorno"
    f = os.environ.get(nombre + "_FILE")
    if f and os.path.exists(f):
        return "archivo"
    return "plataforma" if (SECRETOS / nombre).is_file() else None


def guardar_secreto(nombre: str, valor: str | None):
    """Guarda (o borra, con valor vacío) una credencial en la carpeta de secretos. Una variable de entorno sigue mandando."""
    p = SECRETOS / nombre
    if not (valor or "").strip():
        p.unlink(missing_ok=True)
        return
    SECRETOS.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(SECRETOS, 0o700)
    except OSError:
        pass
    tmp = p.with_suffix(".tmp")
    tmp.write_text(valor.strip(), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, p)


# ------------------------------------------------------------------ serialización
def num(x):
    if x is None or isinstance(x, (bool, str)):
        return x
    if isinstance(x, int):
        return x
    if isinstance(x, (np.floating, float)):
        return None if (math.isnan(x) or math.isinf(x)) else float(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, np.ndarray):
        return [num(v) for v in x.tolist()]
    if isinstance(x, (pd.Timestamp, dt.date, dt.datetime)):
        return x.isoformat()
    return str(x)


def df_json(df: pd.DataFrame | None, cols=None) -> dict | None:
    """DataFrame → {index, columns, data} (filas = índice)."""
    if df is None:
        return None
    d = df if cols is None else df[[c for c in cols if c in df.columns]]
    return {"index": [str(i) for i in d.index], "columns": [str(c) for c in d.columns],
            "data": [[num(v) for v in fila] for fila in d.itertuples(index=False)]}


def registros(df: pd.DataFrame) -> list[dict]:
    return [{str(k): num(v) for k, v in r.items()} for r in df.to_dict("records")]


def limpio(o):
    """Cualquier estructura (dict, list, DataFrame, numpy) → JSON."""
    if isinstance(o, dict):
        return {str(k): limpio(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [limpio(v) for v in o]
    if isinstance(o, pd.DataFrame):
        return registros(o)
    if isinstance(o, pd.Series):
        return {str(k): num(v) for k, v in o.items()}
    return num(o)


# ------------------------------------------------------------------ peticiones
def usuario(r: Request) -> str:
    return getattr(r.state, "usuario", None) or "local"


def edita(r: Request) -> bool:
    return getattr(r.state, "rol", "edicion") == "edicion"


def solo_lectura():
    return JSONResponse({"error": "Tu acceso es de sólo consulta."}, status_code=403)


def err(e: Exception, codigo: int = 500):
    traceback.print_exc()
    return JSONResponse({"error": f"{type(e).__name__}: {e}"}, status_code=codigo)


def ok(o=None, **k):
    return JSONResponse(limpio({"ok": True, **(o or {}), **k}))


# ------------------------------------------------------------------ acceso con clave (cada persona con su nombre)
_fallos: dict = {}


class Clave(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request.state.rol = "edicion"
        if CFG["clave"] and request.url.path != "/salud":
            ip = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "?")
            ahora = time.time()
            f = [t for t in _fallos.get(ip, []) if ahora - t < 900]
            _fallos[ip] = f
            if len(f) >= 10:
                return Response("Demasiados intentos. Probá de nuevo en 15 minutos.", status_code=429)
            h = request.headers.get("authorization", "")
            okk = False
            if h.lower().startswith("basic "):
                try:
                    u, clave = base64.b64decode(h[6:]).decode().split(":", 1)
                    if secrets.compare_digest(clave, CFG["clave"]):
                        okk = True
                    elif CFG["clave_lectura"] and secrets.compare_digest(clave, CFG["clave_lectura"]):
                        okk, request.state.rol = True, "lectura"
                    request.state.usuario = (u or "sin nombre").strip()[:40]
                except Exception:
                    okk = False
            if not okk:
                if h:
                    _fallos[ip].append(ahora)
                return Response("Clave requerida", status_code=401, headers={"WWW-Authenticate": 'Basic realm="DESAB Gestion"'})
        return await call_next(request)


def json_body(texto: str):
    return json.loads(texto) if texto else {}
