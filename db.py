"""Conexión de sólo lectura a la réplica MySQL `gestion` (mismo filtro que la app de clientes y el conector)."""
from __future__ import annotations

import datetime as dt
import decimal
import json
import os
import pathlib
import re
import time

import pymysql

SERVICIO_KEYRING = "desab-clarion-mcp"


def _cargar_env_de_claude():
    """En la PC de JPR, toma host/base/usuario del conector desab-clarion ya configurado en Claude."""
    if os.environ.get("DESAB_DB_HOST"):
        return
    p = pathlib.Path(os.environ.get("APPDATA", "")) / "Claude" / "claude_desktop_config.json"
    try:
        env = json.loads(p.read_text(encoding="utf-8")).get("mcpServers", {}).get("desab-clarion", {}).get("env", {})
        for k, v in env.items():
            if k.startswith(("DESAB_DB_", "DESAB_TIMEOUT")) and v and not os.environ.get(k):   # sólo la conexión: no la carpeta de trabajo
                os.environ[k] = str(v)
    except Exception:
        pass


_cargar_env_de_claude()


def _env(n, d=None):
    v = os.environ.get(n)
    return v if v not in (None, "") else d


CFG = {
    "host": _env("DESAB_DB_HOST"),
    "port": int(_env("DESAB_DB_PORT", "3306")),
    "database": _env("DESAB_DB_NAME", "gestion"),
    "user": _env("DESAB_DB_USER"),
    "timeout_s": int(_env("DESAB_TIMEOUT_S", "180")),
}


def _password():
    pwd = _env("DESAB_DB_PASSWORD")
    if pwd:
        return pwd
    f = _env("DESAB_DB_PASSWORD_FILE")      # secreto de Docker o archivo fuera del repositorio con la clave (una línea)
    if f:
        try:
            v = pathlib.Path(f).read_text(encoding="utf-8").strip()
            if v:
                return v
        except OSError:
            pass
    try:
        import keyring

        return keyring.get_password(SERVICIO_KEYRING, CFG["user"] or "")
    except Exception:
        return None


def conectar():
    faltan = [k for k in ("host", "database", "user") if not CFG[k]]
    if faltan:
        raise RuntimeError("Falta configurar: " + ", ".join("DESAB_DB_" + f.upper() for f in faltan))
    pwd = _password()
    if pwd is None:
        raise RuntimeError("No hay contraseña: definí DESAB_DB_PASSWORD o DESAB_DB_PASSWORD_FILE.")
    return pymysql.connect(host=CFG["host"], port=CFG["port"], user=CFG["user"], password=pwd,
                           database=CFG["database"], charset="utf8mb4", connect_timeout=15,
                           read_timeout=CFG["timeout_s"] + 10, write_timeout=30, autocommit=False)


_PERMITIDAS = {"select", "with"}
_PROHIBIDAS = re.compile(
    r"\binto\s+(out|dump)file\b|\bload_file\s*\(|\bsleep\s*\(|\bbenchmark\s*\(|"
    r"\bget_lock\s*\(|\bfor\s+update\b|\block\s+in\s+share\s+mode\b|\bfor\s+share\b|\binto\s+@", re.I)


def validar_sql(sql):
    s = re.sub(r"'(?:[^'\\]|\\.|'')*'", "''", sql, flags=re.S)
    s = re.sub(r"/\*.*?\*/", " ", s, flags=re.S)
    s = re.sub(r"(--\s|#)[^\n]*", " ", s).strip().rstrip(";").strip()
    if ";" in s:
        raise ValueError("Una sola sentencia por consulta.")
    if re.split(r"\s+|\(", s, maxsplit=1)[0].lower() not in _PERMITIDAS:
        raise ValueError("Sólo se admiten consultas de lectura (SELECT/WITH).")
    if re.search(r"\b(insert|update|delete|drop|alter|create|truncate)\b(?!\s*\()|\breplace\s+into\b", s, re.I):
        raise ValueError("La consulta contiene una operación de escritura.")
    if _PROHIBIDAS.search(s):
        raise ValueError("Construcción no permitida en la consulta.")
    return sql.strip().rstrip(";")


def _jsonable(v):
    if isinstance(v, decimal.Decimal):
        return float(v)
    if isinstance(v, (dt.datetime, dt.date)):
        return v.isoformat()[:10] if isinstance(v, dt.date) and not isinstance(v, dt.datetime) else v.isoformat()
    if isinstance(v, (bytes, bytearray)):
        return v.decode("utf-8", "replace")
    return v


class Sesion:
    """Una conexión READ ONLY para todas las consultas de la foto."""

    def __enter__(self):
        self.con = conectar()
        with self.con.cursor() as cur:
            cur.execute("SET SESSION TRANSACTION READ ONLY")
            for st in (f"SET SESSION max_execution_time = {CFG['timeout_s'] * 1000}",
                       f"SET SESSION max_statement_time = {CFG['timeout_s']}"):
                try:
                    cur.execute(st)
                except Exception:
                    pass
        return self

    def __exit__(self, *a):
        try:
            self.con.rollback()
        finally:
            self.con.close()

    def filas(self, sql):
        """Devuelve lista de dicts."""
        t0 = time.time()
        with self.con.cursor() as cur:
            cur.execute("START TRANSACTION READ ONLY")
            cur.execute(validar_sql(sql))
            cols = [d[0] for d in (cur.description or [])]
            out = [dict(zip(cols, (_jsonable(v) for v in r))) for r in cur.fetchall()]
        self.con.rollback()
        self.ultimo_s = round(time.time() - t0, 2)
        return out
