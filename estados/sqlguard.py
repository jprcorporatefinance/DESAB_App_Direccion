"""Control de las consultas que llegan desde la página.

La página manda SQL de lectura (saldos por cuenta, serie mensual, operaciones de una cuenta).
Esta capa acepta sólo un SELECT o WITH, sobre las cuatro tablas que usan los estados,
sin funciones peligrosas. Es una segunda barrera: la primera es que el usuario de MySQL
tenga sólo permiso SELECT (ver scripts/crear_usuario_mysql.sql).
"""
import re

TABLAS_PERMITIDAS = {"asientos", "asientos_items", "plan_cuentas", "ejercicios"}
PROHIBIDAS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|REPLACE|DROP|ALTER|CREATE|TRUNCATE|GRANT|REVOKE|CALL|HANDLER|LOCK|UNLOCK|"
    r"SET|DO|LOAD|INTO|OUTFILE|DUMPFILE|LOAD_FILE|SLEEP|BENCHMARK|GET_LOCK|RELEASE_LOCK|USER|DATABASE|SCHEMA|"
    r"INFORMATION_SCHEMA|PERFORMANCE_SCHEMA|MYSQL|SYS|PREPARE|EXECUTE|DEALLOCATE|SHUTDOWN|KILL)\b",
    re.IGNORECASE,
)


class ConsultaRechazada(ValueError):
    pass


def _sin_literales(sql: str) -> str:
    # quita textos entre comillas para no confundir palabras dentro de literales
    return re.sub(r"'(?:[^'\\]|\\.)*'", "''", sql)


def validar(sql: str) -> str:
    if not isinstance(sql, str) or not sql.strip():
        raise ConsultaRechazada("Consulta vacía")
    if len(sql) > 20000:
        raise ConsultaRechazada("Consulta demasiado larga")
    s = sql.strip().rstrip(";").strip()
    if "--" in s or "/*" in s or "#" in s:
        raise ConsultaRechazada("No se aceptan comentarios en la consulta")
    plano = _sin_literales(s)
    if ";" in plano:
        raise ConsultaRechazada("Sólo se acepta una sentencia")
    if not re.match(r"^\s*(SELECT|WITH)\b", plano, re.IGNORECASE):
        raise ConsultaRechazada("Sólo se aceptan consultas SELECT")
    m = PROHIBIDAS.search(plano)
    if m:
        raise ConsultaRechazada(f"Palabra no permitida: {m.group(0)}")
    ctes = {c.lower() for c in re.findall(r"(?:WITH|,)\s*([A-Za-z_][A-Za-z0-9_]*)\s+AS\s*\(", plano, re.IGNORECASE)}
    tablas = {t.lower().strip("`") for t in re.findall(r"\b(?:FROM|JOIN)\s+([`A-Za-z_][`A-Za-z0-9_.]*)", plano, re.IGNORECASE)}
    for t in tablas:
        if "." in t:
            raise ConsultaRechazada("No se aceptan referencias a otras bases")
        if t not in TABLAS_PERMITIDAS and t not in ctes:
            raise ConsultaRechazada(f"Tabla no permitida: {t}")
    return s
