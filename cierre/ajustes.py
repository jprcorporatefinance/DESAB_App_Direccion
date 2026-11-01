"""Cierre contable · ajustes de cierre: se proponen, se aprueban y quedan registrados (quién, cuándo y por qué).

Cada ajuste mueve un importe en moneda de cierre de un rubro o línea (debe) a otro (haber): por ejemplo, la previsión para
deudores incobrables (debe «Gastos de comercialización», haber «Cuentas por cobrar a clientes en moneda») o el impuesto a las ganancias del
ejercicio. Sólo los aprobados entran en los estados; los propuestos y los rechazados quedan en el historial.

Cada ajuste dice a qué medición se aplica: «todas» (una medición de cierre: impuesto, previsiones, reclasificaciones) o sólo
«libros» (las reasignaciones entre líneas que hace el contador sobre el ajuste por inflación que registró la empresa; sobre la
reexpresión propia no tienen sentido). «origen» dice de dónde salió: a mano o «balance firmado» (cotejo.py).
"""
from __future__ import annotations

import datetime as dt

import nucleo as N

ESTADOS = ("propuesto", "aprobado", "rechazado")


def _con():
    c = N.sqlite("cierre")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS ajustes(id INTEGER PRIMARY KEY AUTOINCREMENT, ej INTEGER, concepto TEXT, debe TEXT, haber TEXT,
        importe REAL, estado TEXT, nota TEXT, creado TEXT, creado_por TEXT, resuelto TEXT, resuelto_por TEXT);
    """)
    cols = {r[1] for r in c.execute("PRAGMA table_info(ajustes)")}
    if "base" not in cols:
        c.execute("ALTER TABLE ajustes ADD COLUMN base TEXT DEFAULT 'todas'")
    if "origen" not in cols:
        c.execute("ALTER TABLE ajustes ADD COLUMN origen TEXT DEFAULT ''")
    return c


def listar(ej: int) -> list[dict]:
    with _con() as c:
        cols = [d[0] for d in c.execute("SELECT * FROM ajustes LIMIT 0").description]
        return [dict(zip(cols, r)) for r in c.execute("SELECT * FROM ajustes WHERE ej=? ORDER BY id", (ej,))]


def aprobados(ej: int, base: str | None = None) -> list[dict]:
    """Ajustes aprobados del ejercicio; con base, sólo los que se aplican a esa medición."""
    return [a for a in listar(ej) if a["estado"] == "aprobado" and (base is None or (a.get("base") or "todas") in ("todas", base))]


def proponer(ej: int, concepto: str, debe: str, haber: str, importe: float, nota: str, quien: str, base: str = "todas", origen: str = "") -> dict:
    from . import rubros as RB
    validos = {x[0] for x in RB.ESP} | (set(RB.ER) - set(RB.SUBTOTALES))
    debe, haber = RB.actual(debe), RB.actual(haber)
    if debe not in validos or haber not in validos or debe == haber:
        raise ValueError("Elegí un rubro o línea del estado para el debe y otro para el haber")
    if not importe or importe <= 0:
        raise ValueError("El importe tiene que ser positivo (en moneda de cierre)")
    if base not in ("todas", "libros", "reexpresado"):
        raise ValueError("La base del ajuste es «todas», «libros» o «reexpresado»")
    with _con() as c:
        cur = c.execute("INSERT INTO ajustes(ej,concepto,debe,haber,importe,estado,nota,creado,creado_por,base,origen) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                        (ej, concepto.strip(), debe, haber, float(importe), "propuesto", nota or "", dt.datetime.now().isoformat(timespec="seconds"), quien,
                         base, origen or ""))
        i = cur.lastrowid
    N.historial(quien, "cierre", "ajuste propuesto", f"EJ{ej} #{i}: {concepto} · {debe} / {haber} · {importe:,.0f}")
    return {"id": i}


def resolver(i: int, estado: str, quien: str, nota: str = "") -> dict:
    if estado not in ESTADOS:
        raise ValueError("Estado inválido")
    with _con() as c:
        r = c.execute("SELECT creado_por, ej, concepto FROM ajustes WHERE id=?", (i,)).fetchone()
        if not r:
            raise ValueError("No existe ese ajuste")
        import acceso
        if estado == "aprobado" and r[0] == quien and not acceso.SIN_LOGIN:
            # cuatro ojos: quien propone no aprueba (en la PC de desarrollo sin ingreso, se permite)
            raise ValueError("Un ajuste lo aprueba otra persona, no quien lo propuso")
        c.execute("UPDATE ajustes SET estado=?, resuelto=?, resuelto_por=?, nota=CASE WHEN ?<>'' THEN nota||' · '||? ELSE nota END WHERE id=?",
                  (estado, dt.datetime.now().isoformat(timespec="seconds"), quien, nota, nota, i))
    N.historial(quien, "cierre", f"ajuste {estado}", f"EJ{r[1]} #{i}: {r[2]}")
    return {"id": i, "estado": estado}
