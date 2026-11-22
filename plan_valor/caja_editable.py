"""Caja del EJ27 editable: la estimación de los días futuros se puede cambiar, concepto por concepto y día por día, y cada cambio queda
guardado con quién lo hizo, cuándo, el valor anterior y el motivo. Todo en USD.

Siempre se comparan dos cosas:
  · real (días pasados, mayor de Clarion) o estimado (días futuros: la proyección de la caja multiescala con los cambios aplicados);
  · presupuestado: la proyección congelada antes de cada día (la que se usó para planificar), sin los cambios de la gente.
Desvío = real o estimado − presupuestado.

Los cambios viven en el SQLite «plan_valor» (tabla caja_ajustes). El último cambio de cada concepto y día es el vigente; borrar un
cambio es guardar uno nuevo con «volver a la proyección».
"""
from __future__ import annotations

import datetime as dt

import nucleo as N

ESQUEMA = """CREATE TABLE IF NOT EXISTS caja_ajustes(id INTEGER PRIMARY KEY AUTOINCREMENT, creado TEXT, usuario TEXT, concepto TEXT,
    dia TEXT, valor_cent INTEGER, anterior_cent INTEGER, proyeccion_cent INTEGER, motivo TEXT, borra INTEGER DEFAULT 0)"""


def _con():
    c = N.sqlite("plan_valor")
    c.execute(ESQUEMA)
    return c


def vigentes() -> dict:
    """{(concepto, dia): valor en centavos} con el último cambio de cada celda (los que vuelven a la proyección no cuentan)."""
    with _con() as c:
        filas = c.execute("SELECT concepto, dia, valor_cent, borra FROM caja_ajustes WHERE id IN "
                          "(SELECT MAX(id) FROM caja_ajustes GROUP BY concepto, dia)").fetchall()
    return {(k, d): v for k, d, v, b in filas if not b}


def historial(limite: int = 200) -> list[dict]:
    with _con() as c:
        cur = c.execute("SELECT id, creado, usuario, concepto, dia, valor_cent, anterior_cent, proyeccion_cent, motivo, borra FROM caja_ajustes "
                        "ORDER BY id DESC LIMIT ?", (limite,))
        cols = [x[0] for x in cur.description]
        out = [dict(zip(cols, f)) for f in cur.fetchall()]
    for r in out:
        for k in ("valor_cent", "anterior_cent", "proyeccion_cent"):
            v = r.pop(k)
            r[k.replace("_cent", "_usd")] = None if v is None else v / 100
    return out


def _json_con_ajustes():
    from tesoreria import caja_multiescala_api as API
    J = API._json()
    aj = vigentes()
    if not aj:
        return J, aj
    J2 = dict(J)
    proy = {k: dict(v) for k, v in J["proyectado"].items()}
    for (k, d), v in aj.items():
        if d > J["ultimo_real"]:
            proy.setdefault(k, {})[d] = v
    J2["proyectado"] = proy
    return J2, aj


def consulta(escala: str = "mes", desde: str | None = None, hasta: str | None = None, version: int | None = None) -> dict:
    """version: id de una versión guardada; si viene, «presupuestado» es lo que esa versión decía de cada día (USD)."""
    out = _consulta(escala, desde, hasta)
    if version:
        from . import versiones as VER
        v = VER.leer(int(version))
        if not v:
            raise ValueError("No existe esa versión.")
        C = v["caja"]
        ix = {d: i for i, d in enumerate(C["dias"])}
        for f in out["filas"]:
            serie = C["conceptos"].get(f["id"], [])
            for c, p in zip(f["celdas"], out["periodos"]):
                ds = [d for d in _dias_de(p) if d in ix]
                c["presupuestado"] = round(sum((serie[ix[d]] or 0) for d in ds), 2) if ds and serie else None
                c["desvio_ppto"] = None if c["presupuestado"] is None else round(c["valor"] - c["presupuestado"], 2)
        for s, p in zip(out["saldos"], out["periodos"]):
            s["saldo_final_presupuestado"] = C["saldo"][ix[p["hasta"]]] if p["hasta"] in ix else None
        out["comparado_contra"] = {"version": v["id"], "nombre": v["nombre"], "creado": v["creado"], "usuario": v["usuario"]}
    else:
        out["comparado_contra"] = {"version": None, "nombre": "Proyección congelada antes de cada día"}
    return out


def _consulta(escala: str = "mes", desde: str | None = None, hasta: str | None = None) -> dict:
    from tesoreria import caja_multiescala as M
    from tesoreria import caja_multiescala_api as API
    J0 = API._json()
    J, aj = _json_con_ajustes()
    con = M.agregar(J, escala, desde, hasta)              # real + estimado con los cambios
    sin = M.agregar(J0, escala, desde, hasta)             # la proyección sin cambios: lo presupuestado de los días futuros
    ult = J0["ultimo_real"]
    for fc, fs in zip(con["filas"], sin["filas"]):
        for c, s, p in zip(fc["celdas"], fs["celdas"], con["periodos"]):
            # presupuestado: en los días pasados, la proyección congelada antes de cada día; en los futuros, la proyección sin los cambios
            pas = s["proyectado_dias_reales"]
            fut = s["valor"] - (s["real"] or 0) if p["hasta"] > ult else 0
            c["presupuestado"] = None if pas is None and p["desde"] <= ult else round((pas or 0) + fut, 2)
            c["desvio_ppto"] = None if c["presupuestado"] is None else round(c["valor"] - c["presupuestado"], 2)
            c["editado"] = any((fc["id"], d) in aj for d in _dias_de(p)) if p["hasta"] > ult else False
    for sc, ss in zip(con["saldos"], sin["saldos"]):
        sc["saldo_final_presupuestado"] = ss["saldo_final"]
    con["ajustes_vigentes"] = len([1 for (k, d) in aj if d > ult])
    con["editable_desde"] = (dt.date.fromisoformat(ult) + dt.timedelta(days=1)).isoformat()
    con["moneda"] = "USD"
    return con


def _dias_de(p: dict) -> list[str]:
    a, b = dt.date.fromisoformat(p["desde"]), dt.date.fromisoformat(p["hasta"])
    return [(a + dt.timedelta(days=i)).isoformat() for i in range((b - a).days + 1)]


def guardar(concepto: str, dia: str, valor_usd: float | None, motivo: str, usuario: str) -> dict:
    from tesoreria import caja_multiescala_api as API
    J = API._json()
    if concepto not in {f["id"] for f in J["filas_def"]}:
        raise ValueError("Concepto desconocido.")
    if not (J["ultimo_real"] < dia <= J["hasta"]):
        raise ValueError(f"Sólo se editan días futuros: del {J['ultimo_real']} en adelante y hasta el {J['hasta']}.")
    if not (motivo or "").strip():
        raise ValueError("Escribí el motivo del cambio: queda en el historial.")
    proy = J["proyectado"].get(concepto, {}).get(dia, 0)
    ant = vigentes().get((concepto, dia), proy)
    borra = valor_usd is None
    nuevo = proy if borra else int(round(float(valor_usd) * 100))
    with _con() as c:
        c.execute("INSERT INTO caja_ajustes(creado, usuario, concepto, dia, valor_cent, anterior_cent, proyeccion_cent, motivo, borra) VALUES(?,?,?,?,?,?,?,?,?)",
                  (dt.datetime.now().isoformat(timespec="seconds"), usuario, concepto, dia, nuevo, ant, proy, motivo.strip(), int(borra)))
    N.historial(usuario, "plan_valor", "caja: volver a la proyección" if borra else "caja: cambio de estimación",
                f"{concepto} {dia}: {ant / 100:,.2f} → {nuevo / 100:,.2f} USD · {motivo.strip()}", None)
    return {"concepto": concepto, "dia": dia, "anterior_usd": ant / 100, "nuevo_usd": nuevo / 100, "proyeccion_usd": proy / 100}
