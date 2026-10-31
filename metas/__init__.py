"""Metas: lo proyectado contra lo real, en el presupuesto y en la caja.

Por qué existe: el reforecast reemplaza los meses cerrados por lo real y el cash flow directo reemplaza cada día proyectado
por el mayor cuando el día pasa. Si sólo queda lo real se pierde de vista a dónde había que llegar. Este módulo congela la
meta (una versión del presupuesto, fijada con su nombre, fecha y autor) y cada proyección de caja de cada foto, y las
compara contra lo real para decir si la meta se cumple o no.

* Meta del presupuesto: la pantalla arma la foto de la versión (estado de resultados, balance, flujo, flujo directo, EVA,
  objetivos operativos) y la guarda acá. Nunca se recalcula: es la vara.
* Real del presupuesto: /api/control/{versión} (meses cerrados del ERP).
* Real de la caja: el cash flow directo (tesoreria.directo), mes a mes y por familia, sin el asiento de apertura.
* Proyección de caja de cada foto: el cash flow directo de los 70 días siguientes a la foto, por día y por familia. Se
  guarda sola la primera vez que se abre la pantalla con una foto nueva; cuando esos días pasan se comparan con el mayor.

GET  /api/metas                         metas fijadas
GET  /api/metas/{id}                    la foto completa de una meta
POST /api/metas/fijar                   {version, nombre, nota, datos, principal}
POST /api/metas/{id}/principal          la meta contra la que se mide por defecto
GET  /api/metas/caja/real?desde=&hasta= cobranzas, pagos y demás familias reales por mes (AAAA-MM)
GET  /api/metas/caja/bases              proyecciones de caja guardadas y su comparación contra lo real
POST /api/metas/caja/fijar              guarda ahora la proyección de la foto vigente
"""
from __future__ import annotations

import datetime as dt
import json
import traceback

from starlette.concurrency import run_in_threadpool
from starlette.routing import Route

import nucleo as N

TITULO = "Metas: plan contra real"
P = "/api/metas"
DIAS_BASE = 70           # lo que devuelve tesoreria.directo.periodo como máximo
_cache: dict = {}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS metas(id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT, version INTEGER, creado TEXT, autor TEXT,
    nota TEXT, principal INTEGER DEFAULT 0, datos TEXT);
CREATE TABLE IF NOT EXISTS caja_bases(foto TEXT PRIMARY KEY, creado TEXT, autor TEXT, datos TEXT);
"""


def _con():
    c = N.sqlite("metas")
    c.executescript(ESQUEMA)
    return c


def _ahora():
    return dt.datetime.now().isoformat(timespec="seconds")


# ------------------------------------------------------------------ metas del presupuesto
def listar():
    with _con() as c:
        filas = c.execute("SELECT id,nombre,version,creado,autor,nota,principal FROM metas ORDER BY id DESC").fetchall()
    return [dict(zip(("id", "nombre", "version", "creado", "autor", "nota", "principal"), f)) for f in filas]


def leer(mid: int):
    with _con() as c:
        f = c.execute("SELECT id,nombre,version,creado,autor,nota,principal,datos FROM metas WHERE id=?", (mid,)).fetchone()
    if not f:
        return None
    d = dict(zip(("id", "nombre", "version", "creado", "autor", "nota", "principal"), f[:7]))
    d["datos"] = json.loads(f[7] or "{}")
    return d


def fijar(b: dict, usuario: str):
    datos = b.get("datos") or {}
    if not datos.get("meses") or not datos.get("er"):
        raise ValueError("La meta tiene que traer los meses y el estado de resultados de la versión.")
    with _con() as c:
        if b.get("principal"):
            c.execute("UPDATE metas SET principal=0")
        cur = c.execute("INSERT INTO metas(nombre,version,creado,autor,nota,principal,datos) VALUES(?,?,?,?,?,?,?)",
                        ((b.get("nombre") or "Meta").strip()[:200], b.get("version"), _ahora(), usuario, (b.get("nota") or "")[:1000],
                         1 if b.get("principal") else 0, json.dumps(datos, ensure_ascii=False)))
        mid = cur.lastrowid
        if not c.execute("SELECT 1 FROM metas WHERE principal=1").fetchone():
            c.execute("UPDATE metas SET principal=1 WHERE id=?", (mid,))
    N.historial(usuario, "metas", "fijar", f"Meta «{b.get('nombre')}» desde la versión {b.get('version')}", mid)
    return mid


def principal(mid: int, usuario: str):
    with _con() as c:
        if not c.execute("SELECT 1 FROM metas WHERE id=?", (mid,)).fetchone():
            raise ValueError("No existe esa meta.")
        c.execute("UPDATE metas SET principal=CASE WHEN id=? THEN 1 ELSE 0 END", (mid,))
    N.historial(usuario, "metas", "principal", f"Meta {mid} pasa a ser la de referencia", mid)


# ------------------------------------------------------------------ caja: lo real por mes y la proyección de cada foto
def _familias(D: dict, desde_i: int = 0, hasta_i: int | None = None) -> dict:
    """Suma por familia de los días [desde_i, hasta_i] de una vista del cash flow directo, sin el asiento de apertura."""
    v, fam_de = D["vista"], {c["id"]: c["familia"] for c in D["conceptos"]}
    hasta_i = len(D["fechas"]) - 1 if hasta_i is None else hasta_i
    out: dict = {}
    for cod, serie in (v.get("filas") or {}).items():
        fam = fam_de.get(cod)
        if not fam:
            continue
        t = sum(serie[desde_i:hasta_i + 1])
        for s in (v.get("subs") or {}).get(cod, []):
            if str(s.get("k", "")).upper().startswith("TAPERTURA"):
                t -= sum(s["v"][desde_i:hasta_i + 1])
        out[fam] = out.get(fam, 0.0) + t
    return out


def _foto_directo():
    from tesoreria import directo
    return directo


def caja_real(desde: str, hasta: str) -> dict:
    """Familias reales por mes entre dos AAAA-MM (los días hasta la foto del cash flow directo)."""
    directo = _foto_directo()
    y, m = int(desde[:4]), int(desde[5:7])
    meses = []
    while f"{y:04d}-{m:02d}" <= hasta and len(meses) < 24:
        meses.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    hoy = dt.date.today()
    out, foto, meta = [], None, None
    for ym in meses:
        a = dt.date(int(ym[:4]), int(ym[5:]), 1)
        b = dt.date(a.year + (a.month == 12), a.month % 12 + 1, 1) - dt.timedelta(days=1)
        D = directo.periodo(a, b, hoy, "consolidado", True)
        if D.get("vacio"):
            return {"vacio": True, "mensaje": D.get("mensaje")}
        foto = (D.get("directo") or {}).get("hasta") or D.get("foto")
        meta = {"familias": D["familias"], "rubros": D["rubros"]}
        fechas = D["fechas"]
        ult = max([i for i, x in enumerate(fechas) if foto and x <= foto] or [-1])
        if ult < 0:
            out.append({"ym": ym, "dias_reales": 0, "dias_mes": len(fechas), "familias": {}})
            continue
        out.append({"ym": ym, "dias_reales": ult + 1, "dias_mes": len(fechas), "hasta": fechas[ult], "familias": _familias(D, 0, ult),
                    "saldo_fin": D["vista"]["saldo"][ult], "saldo_ini": D["vista"].get("saldo_inicial")})
    return {"meses": out, "foto": foto, "tc": None, **(meta or {})}


def _guardar_base(usuario: str, forzar=False):
    """Guarda la proyección de la foto vigente del cash flow directo (70 días siguientes, por día y familia)."""
    directo = _foto_directo()
    hoy = dt.date.today()
    D0 = directo.periodo(hoy, hoy, hoy, "consolidado", True)
    if D0.get("vacio"):
        return None
    foto = (D0.get("directo") or {}).get("hasta") or D0.get("foto")
    with _con() as c:
        if not forzar and c.execute("SELECT 1 FROM caja_bases WHERE foto=?", (foto,)).fetchone():
            return foto
    a = dt.date.fromisoformat(foto) + dt.timedelta(days=1)
    D = directo.periodo(a, a + dt.timedelta(days=DIAS_BASE), hoy, "consolidado", True)
    fam_de = {c["id"]: c["familia"] for c in D["conceptos"]}
    por_dia: dict = {}
    for cod, serie in (D["vista"].get("filas") or {}).items():
        fam = fam_de.get(cod)
        if fam:
            acc = por_dia.setdefault(fam, [0.0] * len(D["fechas"]))
            for i, x in enumerate(serie):
                acc[i] += x or 0.0
    datos = {"fechas": D["fechas"], "familias": {k: [round(x, 2) for x in v] for k, v in por_dia.items()},
             "saldo": D["vista"]["saldo"], "saldo_inicial": D["vista"].get("saldo_inicial"), "tc": D.get("tc"),
             "catalogo": D["familias"], "rubros": D["rubros"]}
    with _con() as c:
        c.execute("INSERT OR REPLACE INTO caja_bases VALUES(?,?,?,?)", (foto, _ahora(), usuario, json.dumps(datos, ensure_ascii=False)))
    N.historial(usuario, "metas", "caja_base", f"Proyección de caja de la foto {foto} guardada como base", foto)
    return foto


def caja_bases(usuario: str) -> dict:
    """Cada proyección guardada contra lo real de los días que ya pasaron (por familia y por semana)."""
    try:
        _guardar_base(usuario if usuario and usuario != "sistema" else "sistema")
    except Exception:
        traceback.print_exc()
    directo = _foto_directo()
    hoy = dt.date.today()
    with _con() as c:
        filas = c.execute("SELECT foto,creado,autor,datos FROM caja_bases ORDER BY foto DESC LIMIT 20").fetchall()
    D0 = directo.periodo(hoy, hoy, hoy, "consolidado", True)
    foto_hoy = (D0.get("directo") or {}).get("hasta") or D0.get("foto")
    out = []
    for foto, creado, autor, txt in filas:
        B = json.loads(txt)
        f = B["fechas"]
        pas = [i for i, x in enumerate(f) if foto_hoy and x <= foto_hoy]
        item = {"foto": foto, "creado": creado, "autor": autor, "dias": len(f), "dias_pasados": len(pas), "catalogo": B.get("catalogo"),
                "rubros": B.get("rubros"), "desde": f[0] if f else None, "hasta": f[-1] if f else None}
        if pas:
            a, b = dt.date.fromisoformat(f[pas[0]]), dt.date.fromisoformat(f[pas[-1]])
            R = directo.periodo(a, b, hoy, "consolidado", True)
            proy = {k: sum(v[pas[0]:pas[-1] + 1]) for k, v in B["familias"].items()}
            real = _familias(R)
            item["comparacion"] = {"desde": f[pas[0]], "hasta": f[pas[-1]], "proyectado": proy, "real": real,
                                   "saldo_proyectado": B["saldo"][pas[-1]], "saldo_real": R["vista"]["saldo"][-1]}
            # semana a semana (lunes a domingo) del neto proyectado y real
            sem: dict = {}
            fam_de = {cc["id"]: cc["familia"] for cc in R["conceptos"]}
            fam_int = {x["id"] for x in (B.get("catalogo") or []) if x.get("rubro") == "tesoreria"} | {"inversiones"}
            for j, i in enumerate(pas):
                d = dt.date.fromisoformat(f[i]); k = (d - dt.timedelta(days=d.weekday())).isoformat()
                s = sem.setdefault(k, {"semana": k, "proyectado": 0.0, "real": 0.0})
                s["proyectado"] += sum(v[i] for fam, v in B["familias"].items() if fam not in fam_int)
                s["real"] += sum(serie[j] for cod, serie in R["vista"]["filas"].items() if fam_de.get(cod) and fam_de[cod] not in fam_int)
            item["semanas"] = list(sem.values())
        out.append(item)
    return {"bases": out, "foto": foto_hoy}


# ------------------------------------------------------------------ rutas
async def api_listar(request):
    try:
        return N.ok(metas=await run_in_threadpool(listar), edita=N.edita(request))
    except Exception as e:
        return N.err(e)


async def api_leer(request):
    m = await run_in_threadpool(leer, int(request.path_params["mid"]))
    return N.ok(meta=m) if m else N.err(ValueError("No existe esa meta."), 404)


async def api_fijar(request):
    if not N.edita(request):
        return N.solo_lectura()
    try:
        b = await request.json()
        return N.ok(id=await run_in_threadpool(fijar, b, N.usuario(request)))
    except Exception as e:
        return N.err(e, 400)


async def api_principal(request):
    if not N.edita(request):
        return N.solo_lectura()
    try:
        await run_in_threadpool(principal, int(request.path_params["mid"]), N.usuario(request))
        return N.ok()
    except Exception as e:
        return N.err(e, 400)


async def api_caja_real(request):
    q = request.query_params
    k = ("real", q.get("desde"), q.get("hasta"))
    try:
        t, r = _cache.get(k, (0, None))
        if r is None or dt.datetime.now().timestamp() - t > 600:   # 10 minutos: después de «Actualizar» se relee
            r = await run_in_threadpool(caja_real, q.get("desde") or "2026-07", q.get("hasta") or dt.date.today().strftime("%Y-%m"))
            _cache[k] = (dt.datetime.now().timestamp(), r)
        return N.ok(**r)
    except Exception as e:
        traceback.print_exc()
        return N.err(e)


async def api_caja_bases(request):
    try:
        return N.ok(**await run_in_threadpool(caja_bases, N.usuario(request)))
    except Exception as e:
        traceback.print_exc()
        return N.err(e)


async def api_caja_fijar(request):
    if not N.edita(request):
        return N.solo_lectura()
    try:
        foto = await run_in_threadpool(_guardar_base, N.usuario(request), True)
        return N.ok(foto=foto)
    except Exception as e:
        return N.err(e)


def rutas():
    return [
        Route(P, api_listar),
        Route(P + "/fijar", api_fijar, methods=["POST"]),
        Route(P + "/caja/real", api_caja_real),
        Route(P + "/caja/bases", api_caja_bases),
        Route(P + "/caja/fijar", api_caja_fijar, methods=["POST"]),
        Route(P + "/{mid:int}", api_leer),
        Route(P + "/{mid:int}/principal", api_principal, methods=["POST"]),
    ]
