"""Guardia de las consultas SQL de los agentes sobre la réplica del ERP (clarion_consultar y clarion_describir).

Se suma a las barreras que ya había (validador de estados.db, transacción READ ONLY, usuario de base sólo SELECT) y saca del
prompt lo que antes era sólo una regla escrita («clientes por número, sin nombres ni CUIT»):

1. Análisis sintáctico con sqlglot: una sola sentencia SELECT/WITH/UNION; sin escrituras, sin funciones peligrosas; sólo la base
   de gestión; information_schema sólo para describir tablas.
2. Tablas prohibidas para todos (seguridad, usuarios, sesiones, logs, correo, mensajería), las mismas del Consejo CFO.
3. Enmascarado del resultado antes de que llegue al modelo: columnas de identificación personal (CUIT, CUIL, DNI, CBU, correo,
   teléfono, domicilio) siempre, y los nombres o razones sociales cuando la consulta lee tablas de personas (clientes,
   proveedores, personal, productores, contactos). El origen de cada columna se sigue a través de los alias.
4. Valores con forma de CUIT, CBU o correo se enmascaran en cualquier columna de texto.

Límite conocido: un filtro WHERE sobre un nombre permite inferir que existe; la respuesta igual llega enmascarada.
"""
from __future__ import annotations

import fnmatch
import re

PROHIBIDAS = ["seg_*", "wsec_*", "app_users*", "suser_win*", "desabsessions", "intranet_log", "ws_log", "mail",
              "whatsapp*", "notifications", "agenda", "hagenda", "ia_*", "request", "terminales", "usuarios*", "passw*"]
INFO_SCHEMA_OK = {"tables", "columns", "key_column_usage", "statistics", "referential_constraints"}
FUNC_PROHIBIDAS = {"sleep", "benchmark", "load_file", "get_lock", "release_lock", "sys_exec", "sys_eval", "user", "current_user",
                   "session_user", "system_user", "database_user"}

COL_PII = re.compile(r"(^|_)(cuit|cuil|dni|documento|nro_?doc|num_?doc|cbu|alias_?cbu|e_?mail|mail|correo|tel|telefono|telefonos|"
                     r"celular|movil|fax|whatsapp|domicilio|direccion|calle|piso|depto)(_|$|\d)", re.I)
COL_NOMBRE = re.compile(r"(^|_)(nombre|nombres|razon_?social|razonsocial|apellido|apellidos|apeynom|ape_?nom|denominacion|titular|"
                        r"contacto|fantasia|firmante|librador)(_|$|\d)", re.I)
# tablas donde un nombre es de una PERSONA (clientes y productores suelen ser personas humanas). Los proveedores quedan afuera a
# propósito: son empresas (Corteva, BASF…) y los análisis de pagos las nombran; sus CUIT, correos, teléfonos y domicilios igual se reservan.
TABLA_PERSONAS = re.compile(r"client|personal|legajo|emplead|productor|contact|vendedor|chofer|transport|socio|firmante|"
                            r"librador|cuentas_?corr|ctacte|cheque|valores|padron|persona", re.I)
VAL_CUIT = re.compile(r"\b(20|23|24|27|30|33|34)-?\d{8}-?\d\b")
VAL_CBU = re.compile(r"\b\d{22}\b")
VAL_MAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
MASCARA = "‹reservado›"


class Rechazo(PermissionError):
    pass


def _prohibida(nombre: str) -> bool:
    t = (nombre or "").lower()
    return any(fnmatch.fnmatch(t, p) for p in PROHIBIDAS)


def analizar(sql: str, base: str = "gestion") -> dict:
    """Valida la consulta y devuelve {"tablas", "personas", "mascara_por_posicion"}. Lanza Rechazo si no se permite."""
    import sqlglot
    from sqlglot import exp
    try:
        arboles = [a for a in sqlglot.parse(sql, read="mysql") if a is not None]
    except sqlglot.errors.ParseError as e:
        raise ValueError("SQL inválido (MySQL 8): " + str(e).splitlines()[0][:300])
    if len(arboles) != 1:
        raise Rechazo("Una sola sentencia por consulta.")
    a = arboles[0]
    if not isinstance(a, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        raise Rechazo("Sólo se permiten consultas SELECT (con o sin WITH).")
    malos = tuple(getattr(exp, n) for n in ("Insert", "Update", "Delete", "Drop", "Create", "Alter", "AlterTable", "Command", "Into",
                                             "Lock", "Merge", "TruncateTable", "Set") if hasattr(exp, n))
    for nodo in a.walk():
        nodo = nodo[0] if isinstance(nodo, tuple) else nodo
        if isinstance(nodo, malos):
            raise Rechazo(f"Instrucción no permitida en una consulta de lectura: {type(nodo).__name__}.")
        if isinstance(nodo, exp.Func):
            nombre = (nodo.name if isinstance(nodo, exp.Anonymous) else nodo.sql_name()).lower()
            if nombre in FUNC_PROHIBIDAS:
                raise Rechazo(f"Función no permitida: {nombre}.")
    ctes = {c.alias_or_name.lower() for c in a.find_all(exp.CTE)}
    tablas = set()
    for t in a.find_all(exp.Table):
        nombre, db = (t.name or "").lower(), (t.db or "").lower()
        if db == "information_schema":
            if nombre not in INFO_SCHEMA_OK:
                raise Rechazo(f"information_schema.{nombre} no está permitido.")
            continue
        if db and db != base.lower():
            raise Rechazo(f"Sólo se puede leer la base {base}.")
        if not nombre or nombre in ctes:
            continue
        if _prohibida(nombre):
            raise Rechazo(f"La tabla {t.name} no se puede leer (seguridad, usuarios, sesiones, registros o mensajería).")
        tablas.add(nombre)
    personas = any(TABLA_PERSONAS.search(t) for t in tablas)
    # columnas de salida que tocan una columna sensible, sigan o no con su nombre (alias, CONCAT, CASE…)
    sel = a if isinstance(a, exp.Select) else next(iter(a.find_all(exp.Select)), None)
    mascara = set()
    if sel is not None:
        for i, proy in enumerate(sel.expressions):
            if isinstance(proy, exp.Star):
                continue
            for c in proy.find_all(exp.Column):
                n = c.name or ""
                if COL_PII.search(n) or (personas and COL_NOMBRE.search(n)):
                    mascara.add(i)
    return {"tablas": sorted(tablas), "personas": personas, "mascara_por_posicion": sorted(mascara)}


def _valor(v):
    if isinstance(v, str):
        v2 = VAL_CUIT.sub(MASCARA, v)
        v2 = VAL_CBU.sub(MASCARA, v2)
        return VAL_MAIL.sub(MASCARA, v2)
    return v


def enmascarar(columnas: list, filas: list, info: dict) -> tuple[list, list[str]]:
    """→ (filas enmascaradas, columnas enmascaradas). Usa el análisis de la consulta y el nombre de cada columna devuelta."""
    pos = set(info.get("mascara_por_posicion") or [])
    for i, c in enumerate(columnas):
        if COL_PII.search(str(c)) or (info.get("personas") and COL_NOMBRE.search(str(c))):
            pos.add(i)
    out = []
    for f in filas:
        out.append([MASCARA if (i in pos and v not in (None, "")) else _valor(v) for i, v in enumerate(f)])
    return out, [columnas[i] for i in sorted(pos) if i < len(columnas)]
