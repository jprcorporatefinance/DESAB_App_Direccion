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
POST /api/agentes/analizar            {tipo: grafico|tabla|foto|posicion, pantalla, pregunta?, imagen?} → corrida del CFO con el abono (sólo PC de JPR sin ingreso)
GET/POST /api/agentes/consultas      consultas de la Dirección al CFO (bandeja que responde JPR): alta con ingreso; JPR ve todas
GET  /api/agentes/consulta/{id}       una consulta (quien preguntó ve la respuesta sólo si JPR la aprobó)
POST /api/agentes/consulta/{id}/correr|responder   sólo JPR en su PC: correr con el CFO, aprobar y enviar, guardar o rechazar con nota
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
    # Cuatro ojos SIEMPRE (antes se salteaba con DESAB_SIN_LOGIN=1, que es justo el modo en que corre el CFO con el abono).
    # Sin ingreso no hay identidad: ahí se puede rechazar (no ejecuta nada) pero no aprobar.
    sin_identidad = os.environ.get("DESAB_SIN_LOGIN") == "1" or not usuario or usuario == "local"
    if dec == "aprobar" and sin_identidad:
        raise PermissionError("Para aprobar hace falta una persona identificada: ingresá con tu usuario en la instancia con ingreso. "
                              "Desde la PC sin ingreso sólo se puede rechazar.")
    if dec == "aprobar" and usuario == p["usuario_origen"]:
        raise PermissionError("Cuatro ojos: quien encargó la tarea no aprueba su propuesta.")
    A.actualizar_propuesta(p["id"], estado="aprobada" if dec == "aprobar" else "rechazada", decision_usuario=usuario,
                           decision_fecha=A._ahora(), decision_motivo=motivo)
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
        if AB.cfo_local(r):                        # en esta computadora, sin ingreso y sin proxy: el abono de JPR, sin API
            return {"corrida": await run_in_threadpool(AB.lanzar, aid, tarea, N.usuario(r))}
        if not M.credencial():
            raise ValueError("Falta la credencial de la API de Claude (ANTHROPIC_API_KEY o ANTHROPIC_API_KEY_FILE en el servidor).")
        return {"corrida": await run_in_threadpool(M.lanzar, aid, tarea, N.usuario(r))}

    async def corridas(r):
        """Preguntas anteriores: las últimas corridas raíz con el titular de su respuesta (la nota o la primera línea del texto).
        q = busca en la pregunta y en la respuesta; limite = cuántas (hasta 300). Releerlas no llama al modelo."""
        from . import abono as AB
        from . import nota as NT
        q = (r.query_params.get("q") or "").strip()[:120]
        lim = max(1, min(300, int(r.query_params.get("limite") or (100 if q else 30))))
        cond, par = "padre IS NULL", []
        for w in q.split():
            cond += " AND (tarea LIKE ? OR resultado LIKE ?)"
            par += [f"%{w}%", f"%{w}%"]
        filas = await run_in_threadpool(A.filas, "SELECT id, agente, tarea, usuario, inicio, fin, estado, tokens_in, tokens_out, cache_leido, "
                                        f"resultado FROM corridas WHERE {cond} ORDER BY id DESC LIMIT {lim}", tuple(par))
        ocultas = set()
        if not AB.cfo_local(r):                   # las respuestas de consultas de la Dirección las ve JPR hasta que las aprueba
            t = await run_in_threadpool(A.filas, "SELECT name FROM sqlite_master WHERE type='table' AND name='consultas'")
            if t:
                ocultas = {x["corrida"] for x in await run_in_threadpool(A.filas, "SELECT corrida FROM consultas WHERE corrida IS NOT NULL")}
        for f in filas:
            res = f.pop("resultado") or ""
            n, _ = NT.extraer(res)
            f["nota"] = bool(n)
            f["titular"] = None if f["id"] in ocultas else ((n or {}).get("titular") or next(
                (l.strip("#*> -").strip() for l in res.splitlines() if l.strip() and not l.startswith("```")), "")[:180])
        return {"corridas": filas, "q": q}

    async def corrida(r):
        from . import abono as AB
        c = await run_in_threadpool(A.corrida, int(r.path_params["id"]))
        if not c:
            raise ValueError("No existe la corrida.")
        c["estimacion"] = await run_in_threadpool(AB.estimacion_de, c)
        if not AB.cfo_local(r):                   # la corrida de una consulta de la Dirección sólo la ve JPR hasta que la aprueba
            q = await run_in_threadpool(A.filas, "SELECT name FROM sqlite_master WHERE type='table' AND name='consultas'")
            if q and await run_in_threadpool(A.filas, "SELECT id FROM consultas WHERE corrida=?", (c["id"],)):
                c = {k: c.get(k) for k in ("id", "agente", "estado", "inicio", "fin", "estimacion")} | {"tarea": "Consulta de la Dirección (la responde JPR)", "pasos": [], "hijas": []}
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
        if AB.cfo_local(r):                        # nunca el abono para un pedido con ingreso o por el Funnel
            extra = str(b.get("indicacion") or "").strip()[:500]
            return {"corrida": await run_in_threadpool(AB.lanzar, "dir_ayf", "Posición de caja a 4 semanas y qué hacer" + (f" ({extra})" if extra else ""), N.usuario(r))}
        if not M.credencial():
            raise ValueError("Falta la credencial de la API de Claude.")
        return {"corrida": await run_in_threadpool(M.lanzar_cfo, N.usuario(r), str(b.get("indicacion") or "").strip()[:500])}

    def modo_cfo(r) -> str | None:
        """abono = JPR en su PC (corre el CFO); bandeja = usuario con permiso agentes en una instancia con ingreso (la consulta
        queda en la cola que responde JPR); None = sin CFO."""
        from . import abono as AB
        if AB.cfo_local(r):
            return "abono"
        perms = getattr(r.state, "permisos", None) or {}
        return "bandeja" if perms.get("agentes") == "C" else None

    async def est(r):
        from . import abono as AB
        from . import consultas as CQ
        m = modo_cfo(r)
        extra = {"cfo_en_pantalla": m == "abono", "cfo_modo": m}
        if m == "abono":
            extra["consultas"] = await run_in_threadpool(CQ.contador)
        return {**(await run_in_threadpool(ver_estado)), **extra}

    def solo_jpr(r):
        from . import abono as AB
        if not AB.cfo_local(r):
            raise PermissionError("Esto lo hace JPR en su PC (abono, sin ingreso).")

    async def consultas_r(r):
        from . import consultas as CQ
        if r.method == "POST":
            if not modo_cfo(r):
                raise PermissionError("Tu usuario no tiene el CFO digital.")
            b = await r.json()
            return {"consulta": await run_in_threadpool(CQ.crear, b, N.usuario(r))}
        jpr = modo_cfo(r) == "abono"
        return {"consultas": await run_in_threadpool(CQ.listar, N.usuario(r), jpr), "para_jpr": jpr}

    async def consulta_r(r):
        from . import consultas as CQ
        cid = int(r.path_params["id"])
        x = await run_in_threadpool(CQ.leer, cid, N.usuario(r), modo_cfo(r) == "abono")
        if not x:
            raise ValueError("No existe la consulta.")
        return {"consulta": x}

    async def anular_r(r):
        from . import abono as AB
        solo_jpr(r)
        return await run_in_threadpool(AB.anular, int(r.path_params["id"]), N.usuario(r))

    async def consulta_correr(r):
        from . import consultas as CQ
        solo_jpr(r)
        return {"corrida": await run_in_threadpool(CQ.correr, int(r.path_params["id"]), N.usuario(r))}

    async def consulta_responder(r):
        from . import consultas as CQ
        solo_jpr(r)
        b = await r.json()
        return {"consulta": await run_in_threadpool(CQ.responder, int(r.path_params["id"]), b, N.usuario(r))}

    async def analizar(r):
        """«Analizar con el CFO» (gráfico, tabla, foto) y la posición financiera: sólo con el abono en la PC de JPR, sin ingreso."""
        from . import abono as AB
        if not AB.cfo_local(r):
            raise PermissionError("El CFO en las pantallas corre sólo en la PC de JPR con su abono y sin ingreso; en esta instancia no está disponible.")
        b = await r.json()
        return {"corrida": await run_in_threadpool(AB.lanzar_analisis, b, N.usuario(r))}

    async def pl(r):
        return await run_in_threadpool(ver_plantel)

    return [Route("/api/agentes/estado", h(est)), Route("/api/agentes/plantel", h(pl)),
            Route("/api/agentes/encargar", h(encargar, True), methods=["POST"]), Route("/api/agentes/corridas", h(corridas)),
            Route("/api/agentes/corrida/{id}", h(corrida)), Route("/api/agentes/propuestas", h(propuestas)),
            Route("/api/agentes/decidir", h(decidir_r, True), methods=["POST"]),
            Route("/api/agentes/escalar", h(escalar_r, True), methods=["POST"]),
            Route("/api/agentes/cfo", h(cfo_r, True), methods=["POST"]),
            Route("/api/agentes/analizar", h(analizar, True), methods=["POST"]),
            Route("/api/agentes/consultas", h(consultas_r, True), methods=["POST"]),
            Route("/api/agentes/corrida/{id}/anular", h(anular_r, True), methods=["POST"]),
            Route("/api/agentes/consultas", h(consultas_r), methods=["GET"]),
            Route("/api/agentes/consulta/{id}", h(consulta_r)),
            Route("/api/agentes/consulta/{id}/correr", h(consulta_correr, True), methods=["POST"]),
            Route("/api/agentes/consulta/{id}/responder", h(consulta_responder, True), methods=["POST"]),
            Route("/api/agentes/temarios", h(temarios))]
