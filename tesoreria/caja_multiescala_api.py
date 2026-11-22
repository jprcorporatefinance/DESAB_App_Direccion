"""Tesorería · API de la caja multiescala (lee datos/tesoreria_multiescala/caja_multiescala.json; no toca la base).

GET /api/tesoreria/multiescala?escala=dia|semana|mes|trimestre|anio&desde=AAAA-MM-DD&hasta=AAAA-MM-DD
    &detalle=1      agrega validación, cronograma de deuda, cuadre contra el mayor y claves de reparto
    &verificar=1    agrega la verificación de que las escalas cuadran al centavo con la suma diaria
POST /api/tesoreria/multiescala/actualizar   rearma el JSON desde Clarion y la foto vigente (sólo con acceso de edición)
"""
from __future__ import annotations

import json
import threading

from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

import nucleo as N

from . import caja_multiescala as M

_lock = threading.Lock()
_cache: dict = {}


def _json():
    firma = M.SALIDA.stat().st_mtime if M.SALIDA.exists() else None
    with _lock:
        if _cache.get("firma") != firma:
            _cache.clear()
            _cache["firma"], _cache["J"] = firma, M.leer()
        return _cache["J"]


def consulta(escala: str, desde: str | None, hasta: str | None, detalle: bool, verificar: bool) -> dict:
    J = _json()
    out = M.agregar(J, escala, desde, hasta)
    out.update({"generado": J["generado"], "tc_foto": J["tc_foto"], "proyecciones_congeladas": J["proyecciones_congeladas"],
                "cuentas": J["cuentas"], "saldo_inicial_ej": (J.get("saldo_inicial_ej") or 0) / 100})
    if detalle:
        out.update({k: J[k] for k in ("validacion", "deuda", "cuadre_mayor", "claves_reparto", "un_cobros_reales", "causal") if k in J})
    if verificar:
        out["verificacion"] = M.verificar(J)
    return out


async def api_multiescala(request):
    q = request.query_params
    try:
        escala = q.get("escala", "mes")
        if escala not in ("dia", "semana", "mes", "trimestre", "anio"):
            return JSONResponse({"error": "escala: dia | semana | mes | trimestre | anio"}, status_code=400)
        out = await run_in_threadpool(consulta, escala, q.get("desde") or None, q.get("hasta") or None,
                                      q.get("detalle") in ("1", "true"), q.get("verificar") in ("1", "true"))
    except Exception as e:
        return N.err(e)
    return Response(json.dumps(N.limpio(out), ensure_ascii=False, separators=(",", ":"), default=str), media_type="application/json")


async def api_actualizar(request):
    if not N.edita(request):
        return JSONResponse({"error": "Sólo con acceso de edición."}, status_code=403)
    try:
        J = await run_in_threadpool(M.construir)
        v = await run_in_threadpool(M.verificar, J)
    except Exception as e:
        return N.err(e)
    return JSONResponse({"ok": True, "foto": J["foto"], "ultimo_real": J["ultimo_real"], "verificacion": v})


def lista():
    return [Route("/api/tesoreria/multiescala", api_multiescala),
            Route("/api/tesoreria/multiescala/actualizar", api_actualizar, methods=["POST"])]
