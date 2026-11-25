"""Mellizo digital: un agente por puesto (director, gerente y sus subordinados), generado del manual de Organización.
Los agentes leen la plataforma con el perfil de su puesto, proponen y dictaminan según la escala de autorizaciones; la
persona del puesto aprueba o rechaza en la bandeja. Piloto: Administración y Finanzas (P02 Crédito y cobranzas, P07 Tesorería).

GET  /api/agentes/estado              credencial de la API, versión del SDK y modelos
GET  /api/agentes/plantel             agentes con su puesto, tipo, jefe, herramientas e instrucción generada
POST /api/agentes/encargar            {agente, tarea} → corrida (corre en segundo plano) (C)
GET  /api/agentes/corridas            últimas corridas raíz
GET  /api/agentes/corrida/{id}        corrida con sus pasos, sus delegaciones y sus propuestas
GET  /api/agentes/propuestas?estado   bandeja de propuestas
POST /api/agentes/decidir             {propuesta, decision: aprobar|rechazar, motivo} (C; quien encargó la tarea no aprueba)
POST /api/agentes/escalar             encarga a cada jefe las propuestas elevadas que esperan su dictamen (C)
POST /api/agentes/cfo                 {indicacion?} → corrida del agente CFO: las áreas clasifican sus compromisos y el CFO propone el plan de caja (C)
GET  /api/agentes/temarios            temarios de la reunión del Directorio que armó su agente
"""
from __future__ import annotations

import os

import nucleo as N

from . import almacen as A
from . import motor as M
from . import plantel as P

TITULO = "Mellizo digital: agentes por puesto"


def ver_estado() -> dict:
    try:
        import anthropic
        ver = anthropic.__version__
    except Exception:
        ver = None
    from . import herramientas as H
    try:
        k = H.costo_capital()
    except Exception as e:  # noqa: BLE001
        k = {"error": str(e)}
    from . import abono as AB
    return {"credencial": bool(M.credencial()) or AB.disponible(), "modo": "abono (Claude Code, plan Team)" if AB.disponible() else "api", "sdk": ver, "modelo": P.MODELO, "modelo_operativo": P.MODELO_OPERATIVO,
            "sin_login": os.environ.get("DESAB_SIN_LOGIN") == "1", "costo_capital": k, "vigencia_costo_capital": H.VIGENCIA_COSTO_CAPITAL}


def ver_plantel() -> dict:
    pl = P.plantel()
    from . import herramientas as H
    return {"agentes": [{**a, "herramientas": H.permitidas(a), "perfil": __import__("organizacion").catalogo.perfil_de(a["puesto"])} for a in pl.values()]}


def decidir(b: dict, usuario: str) -> dict:
    p = A.propuesta(int(b.get("propuesta") or 0))
    if not p:
        raise ValueError("No existe la propuesta.")
    if p["estado"] != "para aprobar":
        raise ValueError(f"La propuesta está «{p['estado']}».")
    dec = b.get("decision")
    if dec not in ("aprobar", "rechazar"):
        raise ValueError("Decisión inválida.")
    motivo = (b.get("motivo") or "").strip()
    if dec == "rechazar" and not motivo:
        raise ValueError("Para rechazar hace falta el motivo: el agente aprende de él.")
    dev = os.environ.get("DESAB_SIN_LOGIN") == "1"
    if usuario == p["usuario_origen"] and not dev:
        raise PermissionError("Cuatro ojos: quien encargó la tarea no aprueba su propuesta.")
    A.actualizar_propuesta(p["id"], estado="aprobada" if dec == "aprobar" else "rechazada", decision_usuario=usuario,
                           decision_fecha=A._ahora(), decision_motivo=motivo + (" [PC de desarrollo: sin control de cuatro ojos]" if dev else ""))
    datos = __import__("json").loads(p.get("datos") or "null") or {}
    if dec == "aprobar" and datos.get("tipo") == "plan_caja":      # el plan de caja aprobado se graba en el cash flow directo
        from tesoreria import cfo
        r = cfo.aplicar(datos.get("claves") or [], usuario, ref=f"propuesta {p['id']}")
        A.actualizar_propuesta(p["id"], decision_motivo=(motivo + f" [aplicadas {r['aplicadas']} acciones en el cash flow directo"
                                                         + (f"; {r['no_estaban']} ya no estaban en el plan vigente" if r["no_estaban"] else "") + "]").strip())
    N.historial(usuario, "agentes", f"propuesta {dec}", f"{p['titulo']} · {motivo}", p["id"])
    return A.propuesta(p["id"])


def rutas():
    from starlette.concurrency import run_in_threadpool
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

    async def encargar(r):
        b = await r.json()
        aid, tarea = b.get("agente"), (b.get("tarea") or "").strip()
        if aid not in P.PILOTO or not tarea:
            raise ValueError("Falta el agente o la tarea.")
        from . import abono as AB
        if AB.disponible():                        # en esta computadora: el abono de JPR, sin API
            return {"corrida": await run_in_threadpool(AB.lanzar, aid, tarea, N.usuario(r))}
        if not M.credencial():
            raise ValueError("Falta la credencial de la API de Claude (ANTHROPIC_API_KEY o ANTHROPIC_API_KEY_FILE en el servidor).")
        return {"corrida": await run_in_threadpool(M.lanzar, aid, tarea, N.usuario(r))}

    async def corridas(r):
        return {"corridas": await run_in_threadpool(A.filas, "SELECT id, agente, tarea, usuario, inicio, fin, estado, tokens_in, tokens_out, cache_leido "
                                                    "FROM corridas WHERE padre IS NULL ORDER BY id DESC LIMIT 30")}

    async def corrida(r):
        c = await run_in_threadpool(A.corrida, int(r.path_params["id"]))
        if not c:
            raise ValueError("No existe la corrida.")
        return {"corrida": c}

    async def propuestas(r):
        e = r.query_params.get("estado", "todas")
        await run_in_threadpool(M.completar_pendientes)
        q = "SELECT * FROM propuestas" + (" WHERE estado='para aprobar'" if e == "para aprobar" else "") + " ORDER BY id DESC LIMIT 100"
        filas = await run_in_threadpool(A.filas, q)
        for p in filas:
            p["dictamenes"] = __import__("json").loads(p["dictamenes"] or "[]")
        return {"propuestas": filas}

    async def decidir_r(r):
        b = await r.json()
        return {"propuesta": await run_in_threadpool(decidir, b, N.usuario(r))}

    async def temarios(r):
        return {"temarios": await run_in_threadpool(A.filas, "SELECT * FROM temarios ORDER BY id DESC LIMIT 12")}

    async def escalar_r(r):
        if not M.credencial():
            raise ValueError("Falta la credencial de la API de Claude.")
        return {"lanzado": await run_in_threadpool(M.lanzar_escalamiento, N.usuario(r))}

    async def cfo_r(r):
        from . import abono as AB
        b = await r.json()
        if AB.disponible():
            extra = str(b.get("indicacion") or "").strip()[:500]
            return {"corrida": await run_in_threadpool(AB.lanzar, "dir_ayf", "Posición de caja a 4 semanas y qué hacer" + (f" ({extra})" if extra else ""), N.usuario(r))}
        if not M.credencial():
            raise ValueError("Falta la credencial de la API de Claude.")
        return {"corrida": await run_in_threadpool(M.lanzar_cfo, N.usuario(r), str(b.get("indicacion") or "").strip()[:500])}

    async def est(r):
        return await run_in_threadpool(ver_estado)

    async def pl(r):
        return await run_in_threadpool(ver_plantel)

    return [Route("/api/agentes/estado", h(est)), Route("/api/agentes/plantel", h(pl)),
            Route("/api/agentes/encargar", h(encargar, True), methods=["POST"]), Route("/api/agentes/corridas", h(corridas)),
            Route("/api/agentes/corrida/{id}", h(corrida)), Route("/api/agentes/propuestas", h(propuestas)),
            Route("/api/agentes/decidir", h(decidir_r, True), methods=["POST"]),
            Route("/api/agentes/escalar", h(escalar_r, True), methods=["POST"]),
            Route("/api/agentes/cfo", h(cfo_r, True), methods=["POST"]),
            Route("/api/agentes/temarios", h(temarios))]
