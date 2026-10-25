"""Consultas de lectura a la réplica del ERP para el módulo Estados (misma conexión READ ONLY de la plataforma)."""
from __future__ import annotations

import db


def consultar(sql: str, max_filas: int = 10_000_000) -> dict:
    """Ejecuta una consulta SELECT ya validada y devuelve {columnas, filas, n_filas_devueltas}."""
    con = db.conectar()
    try:
        with con.cursor() as cur:
            cur.execute("SET SESSION TRANSACTION READ ONLY")
            try:
                cur.execute(f"SET SESSION max_execution_time = {db.CFG['timeout_s'] * 1000}")
            except Exception:
                pass
            cur.execute("START TRANSACTION READ ONLY")
            cur.execute(db.validar_sql(sql))
            cols = [d[0] for d in (cur.description or [])]
            filas = [[db._jsonable(v) for v in r] for r in cur.fetchmany(max_filas)]
        con.rollback()
        return {"columnas": cols, "filas": filas, "n_filas_devueltas": len(filas)}
    finally:
        con.close()


def filas(sql: str) -> list:
    return consultar(sql)["filas"]
