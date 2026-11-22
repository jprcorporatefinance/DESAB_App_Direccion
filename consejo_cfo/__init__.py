"""Consejo CFO en la plataforma: la Dirección hace una pregunta, elige el modelo (Sonnet, Opus o Fable), ve el costo y
el tiempo estimados para cada uno y recién entonces decide ejecutarla. Progreso en vivo, «Detener» e informe final.

El motor vive en la carpeta del Consejo (DESAB_CONSEJO_DIR, por defecto ../DESAB_consejo_cfo); acá sólo están las rutas.

GET  /api/consejo/opciones            modelos con precio, especialistas, credencial
POST /api/consejo/estimar             {pregunta, agentes?, alcance} → costo y tiempo con los tres modelos (no gasta tokens)
POST /api/consejo/ejecutar            {pregunta, modelo, agentes, indicaciones}  (sólo con permiso de edición)
GET  /api/consejo/estado?id=          progreso de la corrida en curso (o de una terminada)
POST /api/consejo/detener             {id}
GET  /api/consejo/corridas            historial con costo estimado contra real
GET  /api/consejo/informe/{id}        informe HTML de una corrida
"""
from __future__ import annotations

import os
import pathlib
import sys

import nucleo as N

TITULO = "Consejo CFO"
DIR_CONSEJO = pathlib.Path(os.environ.get("DESAB_CONSEJO_DIR", pathlib.Path(__file__).resolve().parent.parent.parent / "DESAB_consejo_cfo"))
if str(DIR_CONSEJO) not in sys.path:
    sys.path.insert(0, str(DIR_CONSEJO))

from consejo import estimar as E  # noqa: E402
from consejo import servicio as S  # noqa: E402
from consejo.plantel import PLANTEL, por_rol  # noqa: E402


def opciones() -> dict:
    cred = True
    try:
        from consejo.motor import cliente
        cliente()
    except Exception:
        cred = False
    return {"modelos": {k: {"nombre": v["nombre"], "lectura": v["lectura"], "precio": v["precio"]} for k, v in E.MODELOS.items()},
            "especialistas": [{"id": a, "nombre": PLANTEL[a]["nombre"], "mandato": PLANTEL[a]["mandato"]} for a in por_rol("especialista")],
            "fuente_precios": E.FUENTE_PRECIOS, "credencial": cred, "en_curso": S.en_curso() is not None}


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.responses import HTMLResponse
    from starlette.routing import Route

    def h(fn, escribe=False):
        async def f(r):
            try:
                if escribe and not N.edita(r):
                    return N.solo_lectura()
                return N.ok(await fn(r))
            except PermissionError as e:
                return N.err(e, 403)
            except ValueError as e:
                return N.err(e, 400)
            except Exception as e:
                return N.err(e)
        return f

    async def r_opciones(r):
        return await run_in_threadpool(opciones)

    async def r_estimar(r):
        b = await r.json()
        q = (b.get("pregunta") or "").strip()
        if len(q) < 10:
            raise ValueError("Escribí la pregunta completa.")
        return await run_in_threadpool(E.comparar, q, b.get("agentes") or None, b.get("alcance") or "enfocado")

    async def r_ejecutar(r):
        b = await r.json()
        est = await run_in_threadpool(E.estimar, b.get("pregunta") or "", b.get("modelo") or "opus", b.get("agentes") or [])
        rid = await run_in_threadpool(S.ejecutar, b.get("pregunta"), b.get("modelo"), b.get("agentes") or [],
                                      b.get("indicaciones") or "", N.usuario(r), est)
        return {"id": rid}

    async def r_estado(r):
        return {"corrida": S.estado(r.query_params.get("id") or None)}

    async def r_detener(r):
        b = await r.json()
        return S.detener(b.get("id") or "")

    async def r_corridas(r):
        return {"corridas": await run_in_threadpool(S.listar)}

    async def r_informe(r):
        try:
            return HTMLResponse(await run_in_threadpool(S.informe, r.path_params["id"]))
        except ValueError as e:
            return HTMLResponse(f"<p>{e}</p>", status_code=404)

    return [
        Route("/api/consejo/opciones", h(r_opciones)),
        Route("/api/consejo/estimar", h(r_estimar), methods=["POST"]),
        Route("/api/consejo/ejecutar", h(r_ejecutar, escribe=True), methods=["POST"]),
        Route("/api/consejo/estado", h(r_estado)),
        Route("/api/consejo/detener", h(r_detener, escribe=True), methods=["POST"]),
        Route("/api/consejo/corridas", h(r_corridas)),
        Route("/api/consejo/informe/{id}", r_informe),
    ]
