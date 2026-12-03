"""Ventas por campaña: cosecha contra cosecha, con todas sus causas.

Compara campañas agrícolas (fina, gruesa o completa) en lugar de ejercicios, corrige el adelanto o atraso de la siembra y
abre la variación en precio, cantidad, artículos nuevos y discontinuados, clientes nuevos, recuperados, perdidos y
retenidos, plazas, margen y ritmo. La cruza con clima y humedad del suelo por plaza (Open-Meteo), granos entregados y su
secado (tickets de planta de Clarion), mercados, macro (BCRA, INDEC), la Central de Deudores del BCRA y responde preguntas
con un agente (Claude).

GET  /api/campanas/opciones                         campañas, grupos, rubros, plazas, parámetros y corrimientos
GET  /api/campanas/comparar?grupo&y&base&modo&rubro&plaza&cond&cultivo   análisis completo
GET  /api/campanas/interrelaciones?rubro&plaza      correlaciones históricas venta ↔ factores
GET  /api/campanas/mapa?grupo&y&base&...            plazas con coordenadas, variación, clima y suelo
GET  /api/campanas/cliente/{id}?y&base&grupo        ficha de un cliente
POST /api/campanas/clarion                          relee clientes y granos recibidos de Clarion (C)
GET  /api/campanas/deudores                         resumen y estado de la consulta al BCRA
POST /api/campanas/deudores                         {n} consulta la Central de Deudores (en segundo plano) (C)
POST /api/campanas/param                            ventanas de campaña y corrimiento (C)
GET  /api/campanas/agente                           si hay clave y qué modelo usa
POST /api/campanas/agente                           {pregunta, filtros, historial} → respuesta del agente (C)
POST /api/campanas/credencial                       {clave} guarda la clave de la API de Anthropic (módulo usuarios, C)
GET  /api/campanas/familias?per=dia|semana|mes|trim|anio&ej   venta por familia (insumos propios, cuenta y orden, combustibles,
                                                    granos, servicios) con el mismo período del año anterior (familias.py)
GET  /api/campanas/familias/apertura?fam&desde&hasta&ruta   drill: familia → subcategorías → … → comprobante
GET  /api/campanas/familias/conciliacion            control por ejercicio contra el mayor
"""
from __future__ import annotations

import traceback

import nucleo as N

TITULO = "Ventas por campaña: cosecha contra cosecha"


def _q(r, k, cast=None):
    v = r.query_params.get(k)
    if v in (None, "", "null", "undefined"):
        return None
    return cast(v) if cast else v


def _filtros(r) -> dict:
    return {"grupo": _q(r, "grupo") or "total", "y": _q(r, "y", int), "base": _q(r, "base", int), "modo": _q(r, "modo") or "auto",
            "rubro": _q(r, "rubro", int), "plaza": _q(r, "plaza"), "cond": _q(r, "cond"), "cultivo": _q(r, "cultivo")}


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route

    from . import agente as AG
    from . import analisis as A
    from . import contexto as X
    from . import datos as D
    from . import deudores as B
    from . import familias as FM

    def envolver(fn, escribe=False):
        async def h(r):
            try:
                if escribe and not N.edita(r):
                    return N.err(PermissionError("Sólo lectura"), 403)
                return N.ok(await fn(r))
            except PermissionError as e:
                return N.err(e, 403)
            except ValueError as e:
                return N.err(e, 400)
            except Exception as e:  # noqa: BLE001
                traceback.print_exc(); return N.err(e)
        return h

    async def opciones(r):
        return await run_in_threadpool(A.opciones)

    async def comparar(r):
        f = _filtros(r)
        return await run_in_threadpool(A.comparar, **f)

    async def interrel(r):
        return await run_in_threadpool(X.interrelaciones, _q(r, "rubro", int), _q(r, "plaza"))

    async def mapa(r):
        f = _filtros(r)
        def run():
            o = A.comparar(**{**f, "plaza": None})
            g = D.geo()
            return {"plazas": [{**p, **g.get(p["plaza"], {})} for p in o["plazas"]], "ventanas": o["ventanas"],
                    "clima_a": o["contexto"]["clima_a"]}
        return await run_in_threadpool(run)

    async def cliente(r):
        f = _filtros(r)
        y = f["y"] or A.opciones()["actual"]
        return await run_in_threadpool(A.cliente, int(r.path_params["id"]), y, f["base"] or y - 1, f["grupo"])

    async def clarion(r):
        res = await run_in_threadpool(D.leer_clarion)
        N.historial(N.usuario(r), "campanas", "releer Clarion", str(res))
        return res

    async def deudores(r):
        if r.method == "POST":
            if not N.edita(r):
                raise PermissionError("Sólo lectura")
            b = await r.json() if (await r.body()) else {}
            e = await run_in_threadpool(B.actualizar, int(b.get("n") or 600))
            N.historial(N.usuario(r), "campanas", "consultar Central de Deudores", f"{e.get('total')} CUIT")
            return {"estado": dict(e)}
        return await run_in_threadpool(B.resumen)

    async def param(r):
        b = await r.json()
        p = D.guardar_param(b)
        D._cache.pop("corr_k", None)
        N.historial(N.usuario(r), "campanas", "parámetros de campaña", str(p))
        return {"param": p}

    async def agente(r):
        if r.method == "GET":
            return {"credencial": AG.credencial(), "modelo": AG.modelo()}
        if not N.edita(r):
            raise PermissionError("Sólo lectura")
        b = await r.json()
        q = (b.get("pregunta") or "").strip()
        if not q:
            raise ValueError("Escribí una pregunta.")
        res = await run_in_threadpool(AG.preguntar, q[:4000], b.get("filtros") or {}, b.get("historial") or [])
        N.historial(N.usuario(r), "campanas", "agente de ventas", q[:200])
        return res

    async def credencial(r):
        b = await r.json()
        N.guardar_secreto("ANTHROPIC_API_KEY", (b.get("clave") or "").strip() or None)
        N.historial(N.usuario(r), "campanas", "clave de la API de Anthropic", "cargada" if b.get("clave") else "borrada")
        return {"credencial": AG.credencial()}

    async def familias(r):
        return await run_in_threadpool(FM.serie, _q(r, "per") or "mes", _q(r, "ej", int))

    async def fam_apertura(r):
        import json as _j
        ruta = _j.loads(_q(r, "ruta") or "[]")
        return await run_in_threadpool(FM.apertura, _q(r, "fam"), _q(r, "desde"), _q(r, "hasta"), ruta)

    async def fam_conc(r):
        return await run_in_threadpool(FM.conciliacion)

    return [
        Route("/api/campanas/familias", envolver(familias)),
        Route("/api/campanas/familias/apertura", envolver(fam_apertura)),
        Route("/api/campanas/familias/conciliacion", envolver(fam_conc)),
        Route("/api/campanas/opciones", envolver(opciones)),
        Route("/api/campanas/comparar", envolver(comparar)),
        Route("/api/campanas/interrelaciones", envolver(interrel)),
        Route("/api/campanas/mapa", envolver(mapa)),
        Route("/api/campanas/cliente/{id:int}", envolver(cliente)),
        Route("/api/campanas/clarion", envolver(clarion, True), methods=["POST"]),
        Route("/api/campanas/deudores", envolver(deudores), methods=["GET", "POST"]),
        Route("/api/campanas/param", envolver(param, True), methods=["POST"]),
        Route("/api/campanas/agente", envolver(agente), methods=["GET", "POST"]),
        Route("/api/campanas/credencial", envolver(credencial, True), methods=["POST"]),
    ]
