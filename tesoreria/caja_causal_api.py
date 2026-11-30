"""Tesorería · rutas de «Caja por causa» (caja_causal.py) bajo /api/tesoreria/causal."""
from __future__ import annotations

import hashlib
import json
import threading

from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

import nucleo as N

from . import caja_causal as K

P = "/api/tesoreria/causal"
_cache = {}
_lock = threading.Lock()


def _clave(par):
    from . import servicio as S
    f = S.fecha_ultima_foto()
    c = (K.comportamiento() or {}).get("calculado")
    g = json.dumps([K.parametros_guardados(), K.endosos()], sort_keys=True)
    return hashlib.sha1(json.dumps([par, list(f or []), c, g], sort_keys=True, default=str).encode()).hexdigest()


def _calcular(par):
    k = _clave(par)
    with _lock:
        if k in _cache:
            return _cache[k]
    r = K.calcular(par)
    body = json.dumps(N.limpio(r), ensure_ascii=False, separators=(",", ":"), default=str)
    with _lock:
        if len(_cache) > 12:
            _cache.clear()
        _cache[k] = body
    return body


async def api_causal(request):
    try:
        par = json.loads(request.query_params.get("p") or "{}")
        body = await run_in_threadpool(_calcular, par if isinstance(par, dict) else {})
    except Exception as e:
        return N.err(e)
    edita = "true" if N.edita(request) else "false"
    return Response(body[:-1] + f',"edita":{edita}}}', media_type="application/json")


async def api_comportamiento(request):
    if not N.edita(request):
        return N.solo_lectura()
    try:
        r = await run_in_threadpool(K.actualizar)
    except Exception as e:
        return N.err(e, 503)
    _cache.clear()
    return JSONResponse(N.limpio(r))


async def api_parametros(request):
    if not N.edita(request):
        return N.solo_lectura()
    try:
        b = await request.json()
        r = K.guardar_parametros(b if isinstance(b, dict) else {})
    except Exception as e:
        return N.err(e)
    _cache.clear()
    return JSONResponse(N.limpio({"ok": True, "parametros": r}))


async def api_congelar(request):
    if not N.edita(request):
        return N.solo_lectura()
    try:
        b = await request.json()
        eid = "".join(ch for ch in str(b.get("id") or "") if ch.isalnum() or ch in "_-")[:60]
        if not eid:
            return JSONResponse({"error": "Falta el nombre de la estimación"}, status_code=400)
        r = await run_in_threadpool(K.congelar, eid, b.get("p") if isinstance(b.get("p"), dict) else None)
    except Exception as e:
        return N.err(e)
    return JSONResponse(N.limpio(r))


async def api_endosos(request):
    try:
        if request.method == "GET":
            return JSONResponse(N.limpio(await run_in_threadpool(K.candidatos_endoso)))
        if not N.edita(request):
            return N.solo_lectura()
        b = await request.json()
        if b.get("accion") == "quitar":
            r = K.quitar_endoso(b.get("id"), bool(b.get("todos")))
        else:
            r = await run_in_threadpool(K.aplicar_endosos, b.get("pares") or [], N.usuario(request))
    except Exception as e:
        return N.err(e)
    _cache.clear()
    return JSONResponse(N.limpio(r))


async def api_estimaciones(request):
    try:
        return JSONResponse(N.limpio({"estimaciones": await run_in_threadpool(K.estimaciones)}))
    except Exception as e:
        return N.err(e)


async def api_contraste(request):
    try:
        return JSONResponse(N.limpio(await run_in_threadpool(K.contrastar, request.query_params.get("id") or "")))
    except ValueError as e:     # estimación inexistente: es un pedido mal hecho, no un error del servidor
        return N.err(e, 404)
    except Exception as e:
        return N.err(e)


def lista():
    return [
        Route(P, api_causal),
        Route(P + "/endosos", api_endosos, methods=["GET", "POST"]),
        Route(P + "/estimaciones", api_estimaciones),
        Route(P + "/contraste", api_contraste),
        Route(P + "/comportamiento", api_comportamiento, methods=["POST"]),
        Route(P + "/parametros", api_parametros, methods=["POST"]),
        Route(P + "/congelar", api_congelar, methods=["POST"]),
    ]
