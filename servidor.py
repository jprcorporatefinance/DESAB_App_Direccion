"""
DESAB · Gestión integral · servidor
===================================
Una sola plataforma: Dirección, presupuesto y análisis por entidad, tesorería y flujo de fondos, bancos (Interbanking),
granos y cobertura (A3 Mercados), cierre y reporting mensual. Este archivo arma la app: el núcleo (nucleo.py), las rutas del
presupuesto (abajo) y los módulos que estén instalados (paquetes con `rutas()`).

    python servidor.py               -> http://localhost:8790
    python servidor.py --actualizar  -> toma la foto de lo real por consola y sale

Reglas que respeta:
  * La base del sistema se lee en modo READ ONLY (db.py, mismo filtro que las otras apps).
  * Los presupuestos (versiones), la dotación real y el historial van a un SQLite propio en DESAB_DIR_TRABAJO.
  * «Actualizar» trae lo real hasta el último asiento y recalcula el control de todas las versiones.

Configuración (variables de entorno): DESAB_DB_HOST, DESAB_DB_PORT, DESAB_DB_NAME, DESAB_DB_USER, DESAB_DB_PASSWORD,
DESAB_DIR_TRABAJO (carpeta del SQLite y de la foto de lo real), DESAB_APP_PUERTO (8790), DESAB_APP_HOST (127.0.0.1),
DESAB_ADMIN_USUARIO / DESAB_ADMIN_CLAVE (primer administrador; el ingreso es con usuario y clave propios, ver acceso/), DESAB_SIN_LOGIN (sólo PC de desarrollo).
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
import warnings

# Aviso inocuo de openpyxl al leer planillas con encabezado/pie de impresión que no entiende: no afecta los datos.
warnings.filterwarnings("ignore", message="Cannot parse header or footer", module="openpyxl")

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

import nucleo as N  # noqa: E402
import acceso  # noqa: E402  (ingreso con usuario y clave, permisos por módulo)
from nucleo import AQUI, CFG, TRABAJO  # noqa: E402
from ppto_servicio import (DBF, _con, _hist, _version, _guardar, _dotacion_real, real, actualizar, vista,  # noqa: E402,F401
                           detalle_entidad, control_version, _estado, _cache, _lock)
import ppto_servicio as PS  # noqa: E402
import base, config as C, control, extraer, motor, optimizar  # noqa: E401,E402
import pyg  # noqa: E402  (estado de resultados por partida y objetivos)
_num, _df, _registros, _limpio = N.num, N.df_json, N.registros, N.limpio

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
        ob = await run_in_threadpool(pyg.objetivos_version, vid)     # sólo se aprueba un presupuesto que cumple todos los objetivos
        if not ob["cumple"]:
            return JSONResponse({"error": f"No se puede aprobar: incumple {ob['fuera']} de {ob['total']} objetivos y topes. "
                                 + " · ".join(c["txt"] for c in ob["checks"] if not c["ok"]), "objetivos": ob}, status_code=409)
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


# ------------------------------------------------------------------ módulos de la plataforma
MODULOS = ["acceso", "estados", "clientes", "consultoria", "analisis", "direccion", "reporting", "tesoreria", "bancos", "granos", "drill", "rentabilidad", "costo", "informes", "causas", "equilibrio", "punto_equilibrio", "agentes", "organizacion", "presupuesto_org", "valuacion", "cierre", "mercado"]
MODULOS.append("comercial")   # vendedores, clientes nuevos y perdidos por zona (comercial/)
MODULOS.append("metas")       # meta fijada contra lo real, en el presupuesto y en la caja (metas/)
MODULOS.append("valor")       # palancas de valor y verificación del plan de trabajo (valor/)
MODULOS.append("campanas")    # ventas campaña contra campaña: precio, cantidad, clientes, clima, granos, BCRA y agente (campanas/)
MODULOS.append("impuestos")   # impuestos y cierre mensual: Convenio, tasas, IVA, asientos propuestos, conciliación y optimizador (impuestos/)
MODULOS.append("excelencia")
MODULOS.append("consejo_cfo")  # Consejo CFO: preguntas de la Dirección al consejo de agentes, con costo y tiempo estimados (consejo_cfo/)
MODULOS.append("pentagono")   # Tablero de la Dirección: pentágono del valor, cierre, presupuesto DESAB, caja, RT 54, bienes de uso (pentagono/)
MODULOS.append("centros")     # centros de costo a través de la historia: plan de cuentas, negocios especiales, flota, granos, fletes (centros/)
#  # casos McKinsey (HBR 1980-1994) llevados a DESAB: inconveniente, solución y EVA (excelencia/)
_rutas_mod, ESTADO_MODULOS = [], {}
for _m in MODULOS:
    try:
        _mod = __import__(_m)
        _rutas_mod += list(_mod.rutas())
        ESTADO_MODULOS[_m] = {"ok": True, "titulo": getattr(_mod, "TITULO", _m)}
    except ModuleNotFoundError as _e:
        if _e.name == _m:
            ESTADO_MODULOS[_m] = {"ok": False, "error": "no instalado"}
        else:
            traceback.print_exc(); ESTADO_MODULOS[_m] = {"ok": False, "error": f"{type(_e).__name__}: {_e}"}
    except Exception as _e:  # un módulo roto no tumba la plataforma
        traceback.print_exc()
        ESTADO_MODULOS[_m] = {"ok": False, "error": f"{type(_e).__name__}: {_e}"}


VERSION_ARRANQUE = dt.datetime.now().strftime("%Y%m%d%H%M%S")   # los scripts se piden con esta marca: cada arranque invalida la caché


VERSION_APP = os.environ.get("DESAB_VERSION") or ((AQUI / "VERSION").read_text().strip() if (AQUI / "VERSION").exists() else "desarrollo")


async def api_plataforma(request):
    yo = acceso.yo(request)
    return N.ok(modulos=ESTADO_MODULOS, usuario=yo["usuario"], nombre=yo["nombre"], perfil=yo["perfil"], permisos=yo["permisos"],
                sin_login=yo["sin_login"], vendedor=yo["vendedor"], edita=N.edita(request), demo=CFG["demo"], version=VERSION_ARRANQUE, version_app=VERSION_APP)


# ------------------------------------------------------------------ «Actualizar todo»: una sola orden relee el ERP para todos los módulos
_todo = {"corriendo": False, "inicio": None, "fin": None, "usuario": None, "pasos": [], "paso": None}


def _pasos_todo():
    pasos = [("Estados financieros y Tablero Dirección", lambda u: __import__("estados").reconstruir(log=lambda t: _todo.update(paso=t))),
             ("Presupuesto, análisis, Dirección y cierre", lambda u: actualizar(u))]
    if ESTADO_MODULOS.get("tesoreria", {}).get("ok"):
        pasos.append(("Tesorería", lambda u: __import__("tesoreria").servicio.actualizar(u)))
    if ESTADO_MODULOS.get("cierre", {}).get("ok"):
        pasos.append(("Cierre contable: libros del ERP y ajustes que faltan para la contabilidad cerrada",
                      lambda u: __import__("cierre").actualizar(u, log=lambda t: _todo.update(paso=t))))
    if ESTADO_MODULOS.get("clientes", {}).get("ok"):
        pasos.append(("Clientes, costos y cotizador", lambda u: __import__("clientes").actualizar(log=lambda t: _todo.update(paso=t))))
    if ESTADO_MODULOS.get("pentagono", {}).get("ok"):
        pasos.append(("Pentágono, plan de valor y solvencia: serie, unidades, causas, EVA positivo, APV/Altman/Donaldson y presupuesto EJ27",
                      lambda u: __import__("pentagono.cadena", fromlist=["x"]).regenerar(log=lambda t: _todo.update(paso=t))))
        pasos.append(("Manual de la Dirección: capítulos con fuentes nuevas",
                      lambda u: __import__("pentagono.manual", fromlist=["x"]).generar(__import__("pentagono.manual", fromlist=["x"]).vencidos() or ["macro"],
                                                                                    motivo="Actualizar todo", log=lambda t: _todo.update(paso=t))))
    if ESTADO_MODULOS.get("equilibrio", {}).get("ok"):
        pasos.append(("Plan de equilibrio: kardex, cantidades y reforecast de EJ27 y EJ28",
                      lambda u: __import__("equilibrio.servicio_plan", fromlist=["x"]).actualizar(u, leer_presupuesto=False)))
    return pasos


def actualizar_todo(usuario="sistema"):
    if _todo["corriendo"]:
        return False
    _todo.update(corriendo=True, inicio=dt.datetime.now().isoformat(timespec="seconds"), fin=None, usuario=usuario, pasos=[], paso=None)
    try:
        for nombre, fn in _pasos_todo():
            t0 = time.time(); p = {"nombre": nombre, "estado": "corriendo", "segundos": None, "error": None}
            _todo["pasos"].append(p)
            try:
                fn(usuario); p["estado"] = "ok"
            except Exception as e:
                traceback.print_exc(); p.update(estado="error", error=f"{type(e).__name__}: {e}")
            p["segundos"] = round(time.time() - t0)
        N.historial(usuario, "plataforma", "actualizar todo", json.dumps(_todo["pasos"], ensure_ascii=False))
    finally:
        _todo.update(corriendo=False, fin=dt.datetime.now().isoformat(timespec="seconds"), paso=None)
    return True


async def api_actualizar_todo(request):
    if request.method == "GET":
        return JSONResponse({"ok": True, **_todo})
    if not N.edita(request):
        return N.solo_lectura()
    if _todo["corriendo"]:
        return JSONResponse({"ok": True, "ya": True, **_todo})
    threading.Thread(target=actualizar_todo, args=(N.usuario(request),), daemon=True).start()
    return JSONResponse({"ok": True})


def _programar_todo(hora: str):
    """Con DESAB_ACTUALIZAR_TODO_HORA=HH:MM corre «Actualizar todo» de lunes a viernes a esa hora."""
    hh, mm = (int(x) for x in hora.split(":"))
    ahora = dt.datetime.now()
    # si el servidor arranca después de la hora, la corrida de hoy no se dispara sola (la hace la instalación o el botón)
    hecho = ahora.date() if (ahora.hour, ahora.minute) >= (hh, mm) else None
    while True:
        ahora = dt.datetime.now()
        if ahora.weekday() < 5 and (ahora.hour, ahora.minute) >= (hh, mm) and hecho != ahora.date():
            hecho = ahora.date()
            try:
                actualizar_todo("programado")
            except Exception:
                traceback.print_exc()
        time.sleep(60)


if os.environ.get("DESAB_ACTUALIZAR_TODO_HORA") and not any(a.startswith("--") for a in sys.argv[1:]):   # sólo el servidor, no la consola
    threading.Thread(target=_programar_todo, args=(os.environ["DESAB_ACTUALIZAR_TODO_HORA"],), daemon=True).start()


class SinCacheEstatica(BaseHTTPMiddleware):
    """Los archivos de /static se revalidan siempre (ETag): una actualización de la plataforma se ve sin borrar la caché."""
    async def dispatch(self, request, call_next):
        r = await call_next(request)
        if request.url.path.startswith("/static/") or request.url.path == "/":
            r.headers["Cache-Control"] = "no-cache"
        return r


app = Starlette(routes=[
    Route("/", inicio),
    Route("/favicon.ico", favicon),
    Route("/salud", lambda r: JSONResponse({"ok": True})),
    Route("/api/plataforma", api_plataforma),
    Route("/api/estado", api_estado),
    Route("/api/actualizar", api_actualizar, methods=["POST"]),
    Route("/api/actualizar-todo", api_actualizar_todo, methods=["GET", "POST"]),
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
    *pyg.rutas(),
    *_rutas_mod,
    Mount("/static", StaticFiles(directory=AQUI / "static"), name="static"),
], middleware=[Middleware(acceso.Acceso), Middleware(SinCacheEstatica), Middleware(GZipMiddleware, minimum_size=2000)])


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
    if "--actualizar-todo" in sys.argv:
        actualizar_todo("consola")
        for p in _todo["pasos"]:
            print(f"{p['nombre']}: {p['estado']} en {p['segundos']} s" + (f" · {p['error']}" if p["error"] else ""))
        sys.exit(0 if all(p["estado"] == "ok" for p in _todo["pasos"]) else 1)
    if "--actualizar" in sys.argv:
        r = actualizar("consola")
        print(f"Real hasta {r['hasta']} (cerrado {r['cerrado']}) en {r['segundos']} s")
        sys.exit(0)
    if "--preparar" in sys.argv:
        preparar_inicial("consola")
        print("Versiones iniciales creadas.")
        sys.exit(0)
    import uvicorn
    print(f"DESAB · Gestión integral {VERSION_APP} en http://localhost:{CFG['puerto']}" + ("  · SIN INGRESO (modo PC de desarrollo): no la publiques" if acceso.SIN_LOGIN else "  · ingreso con usuario y clave"))
    uvicorn.run(app, host=CFG["host"], port=CFG["puerto"], log_level="warning")
