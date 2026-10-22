"""
Presupuesto DESAB · servidor
============================
Presupuesto integral (estado de resultados, estado de situación patrimonial y flujo de fondos) por entidad y consolidado,
optimizado por EVA dentro del apetito de riesgo, con reglas de decisión y control contra lo real.

    python servidor.py               -> http://localhost:8790
    python servidor.py --actualizar  -> toma la foto de lo real por consola y sale

Reglas que respeta:
  * La base del sistema se lee en modo READ ONLY (db.py, mismo filtro que las otras apps).
  * Los presupuestos (versiones), la dotación real y el historial van a un SQLite propio en DESAB_DIR_TRABAJO.
  * «Actualizar» trae lo real hasta el último asiento y recalcula el control de todas las versiones.

Configuración (variables de entorno): DESAB_DB_HOST, DESAB_DB_PORT, DESAB_DB_NAME, DESAB_DB_USER, DESAB_DB_PASSWORD,
DESAB_DIR_TRABAJO (carpeta del SQLite y de la foto de lo real), DESAB_APP_PUERTO (8790), DESAB_APP_HOST (127.0.0.1),
DESAB_APP_CLAVE (clave de edición: cada persona entra con su nombre), DESAB_APP_CLAVE_LECTURA (sólo consulta).
"""
from __future__ import annotations

import base64
import copy
import datetime as dt
import io
import json
import math
import os
import pathlib
import secrets
import sqlite3
import sys
import threading
import time
import traceback

import numpy as np
import pandas as pd
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

AQUI = pathlib.Path(__file__).resolve().parent
TRABAJO = pathlib.Path(os.environ.get("DESAB_DIR_TRABAJO") or (AQUI / "datos"))
TRABAJO.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("DESAB_DIR_DATOS_PRESUPUESTO", str(TRABAJO))

import base  # noqa: E402
import config as C  # noqa: E402
import control  # noqa: E402
import extraer  # noqa: E402
import motor  # noqa: E402
import optimizar  # noqa: E402

extraer.DIR = TRABAJO
CFG = {"puerto": int(os.environ.get("DESAB_APP_PUERTO", "8790")), "host": os.environ.get("DESAB_APP_HOST", "127.0.0.1"),
       "clave": os.environ.get("DESAB_APP_CLAVE", ""), "clave_lectura": os.environ.get("DESAB_APP_CLAVE_LECTURA", "")}
DBF = TRABAJO / "presupuesto.sqlite"
_lock = threading.Lock()
_estado = {"actualizando": False, "ultimo_error": None, "paso": None, "optimizando": None}
_X: dict | None = None
_cache: dict = {}


# ------------------------------------------------------------------ almacén
def _con():
    c = sqlite3.connect(DBF)
    c.execute("""CREATE TABLE IF NOT EXISTS versiones(id INTEGER PRIMARY KEY, nombre TEXT, ej INTEGER, creado TEXT, autor TEXT,
                 estado TEXT DEFAULT 'borrador', supuestos TEXT, optimizacion TEXT, modificado TEXT)""")
    c.execute("CREATE TABLE IF NOT EXISTS historial(fecha TEXT, usuario TEXT, version INTEGER, accion TEXT, detalle TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS dotacion_real(ym TEXT, entidad TEXT, personas REAL, usuario TEXT, fecha TEXT, PRIMARY KEY(ym, entidad))")
    return c


def _hist(usuario, version, accion, detalle=""):
    with _con() as c:
        c.execute("INSERT INTO historial VALUES(?,?,?,?,?)", (dt.datetime.now().isoformat(timespec="seconds"), usuario, version, accion,
                                                               detalle[:2000]))


def _version(vid: int) -> dict | None:
    with _con() as c:
        r = c.execute("SELECT id,nombre,ej,creado,autor,estado,supuestos,optimizacion,modificado FROM versiones WHERE id=?", (vid,)).fetchone()
    if not r:
        return None
    return {"id": r[0], "nombre": r[1], "ej": r[2], "creado": r[3], "autor": r[4], "estado": r[5], "supuestos": json.loads(r[6]),
            "optimizacion": json.loads(r[7]) if r[7] else None, "modificado": r[8]}


def _guardar(sup: dict, usuario: str, vid: int | None = None, optim: dict | None = None, estado: str | None = None) -> int:
    ahora = dt.datetime.now().isoformat(timespec="seconds")
    with _con() as c:
        if vid:
            c.execute("UPDATE versiones SET nombre=?, supuestos=?, modificado=?" + (", optimizacion=?" if optim is not None else "")
                      + (", estado=?" if estado else "") + " WHERE id=?",
                      [sup.get("nombre"), json.dumps(sup, ensure_ascii=False), ahora]
                      + ([json.dumps(optim, ensure_ascii=False, default=_num)] if optim is not None else [])
                      + ([estado] if estado else []) + [vid])
        else:
            cur = c.execute("INSERT INTO versiones(nombre,ej,creado,autor,estado,supuestos,optimizacion,modificado) VALUES(?,?,?,?,?,?,?,?)",
                            (sup.get("nombre"), sup["ej"], ahora, usuario, estado or "borrador", json.dumps(sup, ensure_ascii=False),
                             json.dumps(optim, ensure_ascii=False, default=_num) if optim else None, ahora))
            vid = cur.lastrowid
    _cache.pop(vid, None)
    return vid


def _dotacion_real() -> dict:
    with _con() as c:
        out = {}
        for ym, e, p in c.execute("SELECT ym, entidad, personas FROM dotacion_real"):
            out.setdefault(ym, {})[e] = p
    return out


# ------------------------------------------------------------------ lo real
def real() -> dict:
    global _X
    if _X is None:
        R = extraer.leer()
        if R is None:
            raise RuntimeError("Todavía no hay foto de lo real: tocá «Actualizar».")
        _X = base.cargar(R)
    return _X


def actualizar(usuario="sistema") -> dict:
    global _X
    if not _lock.acquire(blocking=False):
        raise RuntimeError("Ya hay una actualización en curso.")
    t0 = time.time()
    try:
        _estado.update(actualizando=True, ultimo_error=None, paso="leyendo la base (3 a 5 minutos)")
        R = extraer.extraer(log=lambda s: _estado.update(paso=s.strip()))
        _estado["paso"] = "armando los estados reales"
        _X = base.cargar(R)
        _cache.clear()
        _hist(usuario, None, "actualizar", f"real hasta {_X['hasta']}; cerrado {_X['cerrado']}")
        return {"hasta": _X["hasta"], "cerrado": _X["cerrado"], "segundos": round(time.time() - t0)}
    except Exception as e:
        _estado["ultimo_error"] = f"{type(e).__name__}: {e}"
        traceback.print_exc()
        raise
    finally:
        _estado.update(actualizando=False, paso=None)
        _lock.release()


# ------------------------------------------------------------------ serialización
def _num(x):
    if x is None or isinstance(x, bool):
        return x
    if isinstance(x, int):
        return x
    if isinstance(x, (np.floating, float)):
        return None if (math.isnan(x) or math.isinf(x)) else float(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.ndarray):
        return [_num(v) for v in x.tolist()]
    if isinstance(x, (pd.Timestamp, dt.date)):
        return str(x)
    return str(x)


def _df(df: pd.DataFrame | None, cols=None) -> dict | None:
    if df is None:
        return None
    d = df if cols is None else df[[c for c in cols if c in df.columns]]
    return {"index": [str(i) for i in d.index], "columns": list(d.columns),
            "data": [[_num(v) if not isinstance(v, str) else v for v in fila] for fila in d.itertuples(index=False)]}


def _registros(df: pd.DataFrame) -> list[dict]:
    return [{k: (_num(v) if not isinstance(v, str) and v is not None else v) for k, v in r.items()} for r in df.to_dict("records")]


def _limpio(o):
    if isinstance(o, dict):
        return {str(k): _limpio(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_limpio(v) for v in o]
    if isinstance(o, pd.DataFrame):
        return _registros(o)
    if isinstance(o, str) or o is None or isinstance(o, bool):
        return o
    if isinstance(o, (int, float, np.integer, np.floating, np.ndarray)):
        return _num(o)
    return str(o)


# ------------------------------------------------------------------ cálculo para la pantalla
def vista(sup: dict, optim: dict | None = None, con_mc: bool = False) -> dict:
    o = motor.calcular(sup)
    M = o["meses"]
    ent = o["entidades"]
    topes = None
    if optim and optim.get("topes"):
        topes = pd.DataFrame(optim["topes"])
    else:
        try:
            topes = pd.concat([optimizar.topes_estructura(sup, o), optimizar.topes_areas(sup, o, 0.0)], ignore_index=True)
        except Exception:
            topes = pd.DataFrame()
    mc = motor.montecarlo(sup, 300) if con_mc else (optim or {}).get("mc_optimo")
    P = optimizar.piso_precio(sup, o)
    reg = optimizar.reglas(sup, o, topes if len(topes) else pd.DataFrame(columns=["tipo", "exceso", "entidad", "tramo_escalones",
                                                                                  "personas_menos", "fijo_actual"]),
                           mc or motor.montecarlo(sup, 150))
    I = o["indicadores"]
    oper = []
    for k, L in C.OPERATIVOS.items():
        serie = I[k] if k in I else None
        if serie is None:
            continue
        v = serie.values
        tope = sup["finanzas"]["caja_minima"] if k == "caja" else L["valor"]
        tol = 1.0 if k == "caja" else 1e-9         # la caja se sostiene exacta en el mínimo: un dólar de redondeo no es romperla
        ok = (v >= tope - tol) if L["sentido"] == ">=" else (v <= tope + tol)
        oper.append({"id": k, "txt": L["txt"], "limite": tope, "sentido": L["sentido"], "unidad": L["unidad"], "valores": _num(v),
                     "meses_fuera": [M[i] for i in range(len(M)) if not ok[i]]})
    # supuestos resumidos por negocio
    neg = []
    for e, n in sup["negocios"].items():
        v = sum(r["venta"] * (1 + r.get("crecimiento", 0)) for r in n["rubros"].values())
        neg.append({"entidad": e, "tipo": n["tipo"], "venta": v, "dias_cobro_medio": float(np.mean(n["dias_cobro"]))})
    E = o["er"]
    flujo_directo = pd.DataFrame({"Cobranzas": o["cobranzas"], "Pagos a proveedores": -o["pagos_proveedores"]}, index=M)
    return {"meta": {k: sup.get(k) for k in ("nombre", "ej", "escenario", "base", "creado", "optimizado", "sd_ventas")},
            "meses": M, "er": _df(E, base.ORDEN_ER), "balance": _df(o["balance"]), "flujo": _df(o["flujo"]),
            "flujo_directo": _df(flujo_directo), "indicadores": _df(I), "operativos": oper,
            "eva": {"anual": o["eva_anual"], "mensual": _num(o["eva"]), "nopat": _num(o["nopat"]), "cargo": _num(o["cargo"]),
                    "capital": _num(o["capital"])},
            "entidades": _registros(ent), "topes": _registros(topes) if len(topes) else [],
            "dotacion": o["dotacion"], "piso_precio": _registros(P), "piso_partes": dict(P.attrs), "reglas": reg,
            "mc": _limpio(mc) if mc else None, "negocios": neg,
            "palancas": [{"id": k, "nombre": v[0], "plazo": v[1], "efecto": v[2], "unidad": v[3], "fuente": v[4],
                          **(sup.get("palancas", {}).get(k) or {"intensidad": 0, "desde": None})} for k, v in motor.PALANCAS.items()],
            "valor_palancas": (optim or {}).get("palancas"),
            "resumen": {"ventas": float(E.Ventas.sum()), "margen_bruto": float(E["Margen bruto"].sum()), "ebitda": float(E.EBITDA.sum()),
                        "ebit": float(E.EBIT.sum()), "resultado_neto": float(E["Resultado neto"].sum()),
                        "estructura_total": float(-E["Estructura total"].sum()), "eva": o["eva_anual"],
                        "caja_min": float(o["caja"].min()), "deuda_max": float(o["deuda"].max()), "mes_deuda_max": M[int(np.argmax(o["deuda"]))],
                        "pn_final": float(o["pn"][-1]), "dotacion": int(sum(o["dotacion"].values())),
                        "capital_medio": float(np.mean(o["capital"]))}}


def detalle_entidad(sup: dict, entidad: str) -> dict:
    o = motor.calcular(sup)
    df = o["resultados"]; d = df[df.entidad == entidad].copy()
    d["grupo"] = control._grupo(d)
    M = o["meses"]
    piv = d.pivot_table(index=["grupo", "detalle", "cuenta"], columns="ym", values="usd", aggfunc="sum").reindex(columns=M).fillna(0.0)
    filas = [{"grupo": g, "detalle": det, "cuenta": cta, "meses": _num(r.values), "total": float(r.sum())}
             for (g, det, cta), r in piv.iterrows()]
    orden = {g: i for i, g in enumerate(control.ORDEN_GRUPO)}
    filas.sort(key=lambda f: (orden.get(f["grupo"], 99), -abs(f["total"])))
    es = sup.get("estructura", {}).get(entidad, {})
    neg = sup["negocios"].get(entidad)
    out = {"entidad": entidad, "tipo": C.TIPO.get(entidad), "meses": M, "filas": filas, "dotacion": es.get("dotacion", []),
           "vendedores_erp": es.get("vendedores_erp", 0), "ajuste": (sup.get("ajustes_estructura") or {}).get(entidad),
           "criterio": C.CRITERIO_TXT.get(C.AREAS.get(entidad, ""), None)}
    if neg:
        out["dias_cobro"] = neg["dias_cobro"]
        out["deudores"] = _num(o["deudores_ent"][entidad])
        out["rubros"] = neg["rubros"]
    return out


def control_version(v: dict) -> dict:
    X = real()
    o = motor.calcular(v["supuestos"])
    c = control.comparar(v["supuestos"], o, X, _dotacion_real())
    M = c["meses"]
    out = {k: c[k] for k in ("meses", "cerrados", "abiertos", "hasta", "cerrado", "generado", "calidad", "explicacion")}
    out["aviso"] = c.get("aviso")
    out["entidad_grupo"] = _registros(c["entidad_grupo"])
    out["cuentas"] = _registros(c["cuentas"][c["cuentas"]["var"].abs() >= 500])
    out["entidad_mes"] = _registros(c["entidad_mes"])
    out["margen"] = _registros(c["margen"]); out["estructura"] = _registros(c["estructura"])
    out["capital"] = _registros(c["capital"]) if len(c["capital"]) else []
    out["caja"] = c["caja"]; out["eva"] = c["eva"]
    for k in ("er", "balance", "flujo"):
        out[k] = {"ppto": _df(c[k]["ppto"]), "real": _df(c[k]["real"])}
    es = c["estimado"]
    out["estimado"] = {"cumplimiento": es.get("cumplimiento"), "factor_resto": es.get("factor_resto"),
                       "er": {k: _num(v) for k, v in es["er"].items()} if "er" in es else None,
                       "ppto": {k: _num(v) for k, v in es["ppto"].items()} if "ppto" in es else None}
    return out


# ------------------------------------------------------------------ rutas
def _usuario(r: Request) -> str:
    return getattr(r.state, "usuario", None) or "local"


def _edita(r: Request) -> bool:
    return getattr(r.state, "rol", "edicion") == "edicion"


def _solo_lectura():
    return JSONResponse({"error": "Tu acceso es de sólo consulta."}, status_code=403)


def _err(e: Exception, codigo=500):
    traceback.print_exc()
    return JSONResponse({"error": f"{type(e).__name__}: {e}"}, status_code=codigo)


async def inicio(request):
    return FileResponse(AQUI / "index.html", headers={"Cache-Control": "no-store"})


async def favicon(request):
    return Response('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><rect width="16" height="16" rx="3" fill="#1c5cab"/>'
                    '<path d="M3 12V7m4 5V4m4 8V8" stroke="#fff" stroke-width="2"/></svg>', media_type="image/svg+xml")


async def api_estado(request):
    with _con() as c:
        vs = [{"id": r[0], "nombre": r[1], "ej": r[2], "creado": r[3], "autor": r[4], "estado": r[5], "modificado": r[6],
               "optimizada": bool(r[7])} for r in c.execute(
            "SELECT id,nombre,ej,creado,autor,estado,modificado,optimizacion IS NOT NULL FROM versiones ORDER BY id DESC")]
    try:
        X = real(); foto = {"generado": X["generado"], "hasta": X["hasta"], "cerrado": X["cerrado"]}
    except Exception as e:
        foto = {"error": str(e)}
    return JSONResponse({"ok": True, "foto": foto, "versiones": vs, "actualizando": _estado["actualizando"], "paso": _estado["paso"],
                         "optimizando": _estado["optimizando"], "ultimo_error": _estado["ultimo_error"],
                         "usuario": _usuario(request), "edita": _edita(request), "palancas": {k: v[0] for k, v in motor.PALANCAS.items()}})


async def api_actualizar(request):
    if not _edita(request):
        return _solo_lectura()
    if _estado["actualizando"]:
        return JSONResponse({"ok": True, "ya": True})
    threading.Thread(target=lambda: _seguro(actualizar, _usuario(request)), daemon=True).start()
    return JSONResponse({"ok": True})


def _seguro(f, *a):
    try:
        f(*a)
    except Exception:
        pass


async def api_nuevo(request):
    if not _edita(request):
        return _solo_lectura()
    b = await request.json()
    try:
        X = real()
        ej = int(b.get("ej") or (C.ejercicio(X["cerrado"]) if X["cerrado"][5:] != "06" else C.ejercicio(X["cerrado"]) + 1))
        sup = await run_in_threadpool(motor.supuestos_base, X, ej, float(b.get("crecimiento", 0.042)))
        if b.get("nombre"):
            sup["nombre"] = b["nombre"]
        vid = _guardar(sup, _usuario(request))
        _hist(_usuario(request), vid, "nuevo", f"EJ{ej} base {sup['base']}")
        return JSONResponse({"ok": True, "id": vid})
    except Exception as e:
        return _err(e)


async def api_version(request):
    vid = int(request.path_params["vid"])
    v = _version(vid)
    if not v:
        return JSONResponse({"error": "No existe esa versión."}, status_code=404)
    if request.method == "POST":
        if not _edita(request):
            return _solo_lectura()
        if v["estado"] == "aprobado":
            return JSONResponse({"error": "La versión está aprobada: duplicala para cambiarla."}, status_code=409)
        b = await request.json()
        _guardar(b["supuestos"], _usuario(request), vid)
        _hist(_usuario(request), vid, "guardar", b.get("motivo", ""))
        return JSONResponse({"ok": True})
    return JSONResponse({"ok": True, **{k: v[k] for k in ("id", "nombre", "ej", "creado", "autor", "estado", "modificado")},
                         "supuestos": v["supuestos"]})


async def api_accion(request):
    vid = int(request.path_params["vid"]); acc = request.path_params["accion"]
    if not _edita(request):
        return _solo_lectura()
    v = _version(vid)
    if not v:
        return JSONResponse({"error": "No existe esa versión."}, status_code=404)
    u = _usuario(request)
    if acc == "aprobar":
        _guardar(v["supuestos"], u, vid, estado="aprobado"); _hist(u, vid, "aprobar")
    elif acc == "duplicar":
        s = copy.deepcopy(v["supuestos"]); s["nombre"] = s.get("nombre", "") + " (copia)"
        nid = _guardar(s, u, optim=v["optimizacion"]); _hist(u, nid, "duplicar", f"de {vid}")
        return JSONResponse({"ok": True, "id": nid})
    elif acc == "borrar":
        if v["estado"] == "aprobado":
            return JSONResponse({"error": "No se borra una versión aprobada."}, status_code=409)
        with _con() as c:
            c.execute("DELETE FROM versiones WHERE id=?", (vid,))
        _hist(u, vid, "borrar")
    elif acc == "optimizar":
        if _estado["optimizando"]:
            return JSONResponse({"error": "Ya hay una optimización en curso."}, status_code=409)

        def correr():
            _estado["optimizando"] = vid
            try:
                R = optimizar.optimizar(v["supuestos"])
                optim = {"palancas": R["palancas"], "topes": _registros(R["topes"]), "recorte_areas": R["recorte_areas"],
                         "base": {"eva": R["base"]["eva"], "mc": _limpio(R["base"]["mc"])},
                         "optimo": {"eva": R["optimo"]["eva"], "mc": _limpio(R["optimo"]["mc"])},
                         "mc_optimo": R["optimo"]["mc"]}
                nid = _guardar(R["supuestos"], u, optim=_limpio(optim))
                _hist(u, nid, "optimizar", f"de la versión {vid}")
            except Exception as e:
                _estado["ultimo_error"] = f"Optimización: {e}"
                traceback.print_exc()
            finally:
                _estado["optimizando"] = None
        threading.Thread(target=correr, daemon=True).start()
    return JSONResponse({"ok": True})


async def api_calculo(request):
    vid = int(request.path_params["vid"])
    v = _version(vid)
    if not v:
        return JSONResponse({"error": "No existe esa versión."}, status_code=404)
    esc = request.query_params.get("escenario")
    con_mc = request.query_params.get("mc") == "1"
    k = (vid, esc, con_mc, v["modificado"])
    if k in _cache:
        return JSONResponse(_cache[k])
    sup = copy.deepcopy(v["supuestos"])
    if esc:
        sup["escenario"] = esc
    try:
        r = await run_in_threadpool(vista, sup, v["optimizacion"], con_mc)
        r = _limpio(r)
        r["version"] = {k2: v[k2] for k2 in ("id", "nombre", "estado", "creado", "autor", "modificado")}
        r["optimizacion"] = {k2: v["optimizacion"].get(k2) for k2 in ("base", "optimo", "recorte_areas")} if v["optimizacion"] else None
        _cache[k] = r
        return JSONResponse(r)
    except Exception as e:
        return _err(e)


async def api_previa(request):
    b = await request.json()
    try:
        r = await run_in_threadpool(vista, b["supuestos"], None, False)
        return JSONResponse(_limpio(r))
    except Exception as e:
        return _err(e)


async def api_entidad(request):
    v = _version(int(request.path_params["vid"]))
    try:
        return JSONResponse(_limpio(await run_in_threadpool(detalle_entidad, v["supuestos"], request.path_params["entidad"])))
    except Exception as e:
        return _err(e)


async def api_control(request):
    v = _version(int(request.path_params["vid"]))
    try:
        return JSONResponse(_limpio(await run_in_threadpool(control_version, v)))
    except Exception as e:
        return _err(e, 503)


async def api_dotacion(request):
    if request.method == "POST":
        if not _edita(request):
            return _solo_lectura()
        b = await request.json()
        ahora = dt.datetime.now().isoformat(timespec="seconds")
        with _con() as c:
            for f in b.get("filas", []):
                c.execute("INSERT OR REPLACE INTO dotacion_real VALUES(?,?,?,?,?)", (f["ym"], f["entidad"], float(f["personas"]),
                                                                                       _usuario(request), ahora))
        _hist(_usuario(request), None, "dotacion_real", json.dumps(b.get("filas", []))[:1500])
        return JSONResponse({"ok": True})
    return JSONResponse({"ok": True, "dotacion": _dotacion_real()})


async def api_historial(request):
    with _con() as c:
        h = [dict(zip(("fecha", "usuario", "version", "accion", "detalle"), r))
             for r in c.execute("SELECT * FROM historial ORDER BY fecha DESC LIMIT 300")]
    return JSONResponse({"ok": True, "historial": h})


async def api_excel(request):
    import exportar
    v = _version(int(request.path_params["vid"]))
    try:
        ctrl = None
        try:
            ctrl = await run_in_threadpool(lambda: control.comparar(v["supuestos"], motor.calcular(v["supuestos"]), real(), _dotacion_real()))
        except Exception:
            pass
        data = await run_in_threadpool(exportar.excel, v, ctrl)
        nom = f"Presupuesto_DESAB_EJ{v['ej'] % 100}_v{v['id']}.xlsx"
        return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="{nom}"'})
    except Exception as e:
        return _err(e)


# ------------------------------------------------------------------ acceso con clave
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
            ok = False
            if h.lower().startswith("basic "):
                try:
                    usuario, clave = base64.b64decode(h[6:]).decode().split(":", 1)
                    if secrets.compare_digest(clave, CFG["clave"]):
                        ok = True
                    elif CFG["clave_lectura"] and secrets.compare_digest(clave, CFG["clave_lectura"]):
                        ok, request.state.rol = True, "lectura"
                    request.state.usuario = (usuario or "sin nombre").strip()[:40]
                except Exception:
                    ok = False
            if not ok:
                if h:
                    _fallos[ip].append(ahora)
                return Response("Clave requerida", status_code=401, headers={"WWW-Authenticate": 'Basic realm="Presupuesto DESAB"'})
        return await call_next(request)


app = Starlette(routes=[
    Route("/", inicio),
    Route("/favicon.ico", favicon),
    Route("/salud", lambda r: JSONResponse({"ok": True})),
    Route("/api/estado", api_estado),
    Route("/api/actualizar", api_actualizar, methods=["POST"]),
    Route("/api/nuevo", api_nuevo, methods=["POST"]),
    Route("/api/version/{vid:int}", api_version, methods=["GET", "POST"]),
    Route("/api/version/{vid:int}/{accion}", api_accion, methods=["POST"]),
    Route("/api/calculo/{vid:int}", api_calculo),
    Route("/api/previa", api_previa, methods=["POST"]),
    Route("/api/entidad/{vid:int}/{entidad}", api_entidad),
    Route("/api/control/{vid:int}", api_control),
    Route("/api/dotacion", api_dotacion, methods=["GET", "POST"]),
    Route("/api/historial", api_historial),
    Route("/api/excel/{vid:int}", api_excel),
    Mount("/static", StaticFiles(directory=AQUI / "static"), name="static"),
], middleware=[Middleware(Clave), Middleware(GZipMiddleware, minimum_size=2000)])


def preparar_inicial(usuario="sistema"):
    """Primera vez: si no hay versiones, crea el presupuesto base del ejercicio en curso y su versión optimizada."""
    with _con() as c:
        n = c.execute("SELECT COUNT(*) FROM versiones").fetchone()[0]
    if n:
        return
    X = real()
    ej = C.ejercicio(X["cerrado"]) if X["cerrado"][5:] != "06" else C.ejercicio(X["cerrado"]) + 1
    sup = motor.supuestos_base(X, ej)
    sup["nombre"] = f"Presupuesto EJ{ej % 100} · base (sin palancas)"
    vid = _guardar(sup, usuario)
    R = optimizar.optimizar(sup)
    optim = {"palancas": R["palancas"], "topes": _registros(R["topes"]), "recorte_areas": R["recorte_areas"],
             "base": {"eva": R["base"]["eva"], "mc": _limpio(R["base"]["mc"])},
             "optimo": {"eva": R["optimo"]["eva"], "mc": _limpio(R["optimo"]["mc"])}, "mc_optimo": R["optimo"]["mc"]}
    R["supuestos"]["nombre"] = f"Presupuesto EJ{ej % 100} · optimizado (propuesta)"
    _guardar(R["supuestos"], usuario, optim=_limpio(optim))
    _hist(usuario, vid, "inicial", "base y optimizado")


if __name__ == "__main__":
    if "--actualizar" in sys.argv:
        r = actualizar("consola")
        print(f"Real hasta {r['hasta']} (cerrado {r['cerrado']}) en {r['segundos']} s")
        sys.exit(0)
    if "--preparar" in sys.argv:
        preparar_inicial("consola")
        print("Versiones iniciales creadas.")
        sys.exit(0)
    import uvicorn
    print(f"Presupuesto DESAB en http://localhost:{CFG['puerto']}" + ("  · protegida con clave" if CFG["clave"] else "  · SIN CLAVE: no la publiques"))
    uvicorn.run(app, host=CFG["host"], port=CFG["puerto"], log_level="warning")
