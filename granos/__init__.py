"""Módulo Granos y cobertura de la plataforma DESAB: mercado de A3 (ajustes diarios de futuros, opciones y dólar), posiciones
de granos del ERP (contratos, acopio, canje esperado), valuación a mercado, registro de coberturas con resultado diario y
propuesta de cobertura con las reglas de la consultoría.

    rutas()    -> rutas HTTP bajo /api/granos/...
    resumen()  -> dict para Dirección y el cierre mensual
"""
from __future__ import annotations

import threading

TITULO = "Granos y cobertura"

from . import cobertura as COB  # noqa: E402
from . import mercado as M  # noqa: E402
from . import posiciones as P  # noqa: E402
from . import primary as PR  # noqa: E402

_iniciado = {"ok": False}


def resumen() -> dict:
    """Fecha del último ajuste, precios clave, toneladas comprometidas y canje esperado por cereal, exposición abierta en USD,
    % cubierto, resultado de coberturas del mes y la propuesta en una línea."""
    return COB.resumen()


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route
    import nucleo as N

    if not _iniciado["ok"]:
        _iniciado["ok"] = True
        threading.Thread(target=M.programador, daemon=True, name="granos-a3").start()

    def ref(r) -> bool:
        return r.query_params.get("refrescar") == "1"

    async def api_resumen(r):
        try:
            return N.ok(await run_in_threadpool(resumen))
        except Exception as e:
            return N.err(e)

    def _mercado():
        fecha = M.fecha_ajuste()
        curvas = {g: M.curva(g, fecha) for g in M.PRODUCTO}
        previas = {}
        for etq, dias in (("semana", 7), ("mes", 30)):
            fp = M.fecha_anterior(fecha, dias) if fecha else None
            previas[etq] = {"fecha": fp, "curvas": {g: M.curva(g, fp) for g in M.PRODUCTO} if fp else {}}
        cosecha = {g: M.serie_cosecha(g) for g in ("Soja", "Maíz", "Trigo")}
        tam = {g: M.tamano_contrato(g) for g in M.PRODUCTO}
        return {"estado": M.estado(), "fecha": fecha, "curvas": curvas, "previas": previas, "cosecha": cosecha, "dolar": M.dolar(),
                "dolar_historia": M.historia_dolar(), "ajustes": M.ajustes_del_dia(fecha), "tamanos": tam,
                "carry": COB.carry(), "parametros": COB.parametros(), "primary": PR.estado()}

    async def api_mercado(r):
        try:
            return N.ok(await run_in_threadpool(_mercado))
        except Exception as e:
            return N.err(e)

    async def api_mercado_actualizar(r):
        if not N.edita(r):
            return N.solo_lectura()
        if M.estado()["corriendo"]:
            return N.ok(ya=True)
        b = {}
        try:
            b = await r.json()
        except Exception:
            pass
        threading.Thread(target=M.actualizar, args=(N.usuario(r), b.get("dias")), daemon=True).start()
        return N.ok(iniciado=True)

    async def api_mercado_estado(r):
        return N.ok(M.estado())

    async def api_serie(r):
        s = r.query_params.get("simbolo", "")
        return N.ok(simbolo=s, serie=M.serie(s, r.query_params.get("desde")))

    async def api_opciones(r):
        s = r.query_params.get("subyacente", "")
        return N.ok(subyacente=s, opciones=M.opciones(s))

    def _base(F):
        out = []
        for z in P.pizarra(F):
            g = z["grano"]
            if g not in M.PRODUCTO:
                continue
            dis, cer = M.futuro_para(g, None), M.cercana(g)
            out.append({"cereal": g, "pizarra_usd": z["usd"], "pizarra_ars": z["ars"], "fecha": z["fecha"], "estimado": z["estimado"],
                        "disponible_a3": dis["ajuste"] if dis else None, "cercana": cer["simbolo"] if cer else None,
                        "cercana_usd": cer["ajuste"] if cer else None,
                        "base_disponible": (z["usd"] - dis["ajuste"]) if dis and z["usd"] else None,
                        "base_cercana": (z["usd"] - cer["ajuste"]) if cer and z["usd"] else None})
        return out

    def _posiciones(refrescar, r_agrupar="campaña"):
        F = P.foto_erp(refrescar)
        p = COB.parametros()
        E = COB.exposicion(F, p)
        ab = [c for c in E["contratos"] if c["abierto"]]
        return {"leido": E["leido"], "aviso": E["aviso"], "cos0": E["cos0"], "fecha_ajuste": M.fecha_ajuste(),
                "filas": E["filas"], "por_cereal": E["por_cereal"], "libro": E["libro"], "latente_ventas_usd": E["latente_ventas_usd"],
                "contratos": ab, "pizarra": P.pizarra(F), "base": _base(F), "propuesta": COB.propuesta(E, p, r_agrupar), "parametros": p,
                "canje_usd": sum(c["canje_usd"] for c in E["canje"]["clientes"])}

    async def api_posiciones(r):
        try:
            return N.ok(await run_in_threadpool(_posiciones, ref(r), r.query_params.get("agrupar") or "campaña"))
        except Exception as e:
            return N.err(e, 503)

    async def api_contratos(r):
        try:
            F = await run_in_threadpool(P.foto_erp, ref(r))
            cts = P.contratos(F)
            if r.query_params.get("todos") != "1":
                cts = [c for c in cts if c["abierto"]]
            return N.ok(contratos=cts, leido=F["leido"])
        except Exception as e:
            return N.err(e, 503)

    def _canje(refrescar):
        F = P.foto_erp(refrescar)
        p = COB.parametros()
        cj = P.canje(F, p["gastos_canje"])
        cos = {g: M.posicion_cosecha(P.REFERENCIA.get(g, g)) for g in ("Soja", "Maíz", "Trigo", "Girasol", "Sorgo", "Cebada")}
        cob = COB.coberturas_por_celda()
        por_sim = {}
        for o in COB.lista(False):
            por_sim[o["simbolo"]] = por_sim.get(o["simbolo"], 0) + COB.LADO[o["lado"]] * o["contratos"] * (o["t_contrato"] or 0)
        return {**cj, "parametros": p, "posiciones_cosecha": cos, "coberturas": [{"cereal": k[0], "mes": k[1], "t": v} for k, v in cob.items()],
                "coberturas_simbolo": por_sim,
                "leido": F["leido"], "aviso": F.get("aviso")}

    async def api_canje(r):
        try:
            return N.ok(await run_in_threadpool(_canje, ref(r)))
        except Exception as e:
            return N.err(e, 503)

    async def api_coberturas(r):
        if r.method == "POST":
            if not N.edita(r):
                return N.solo_lectura()
            try:
                nid = COB.alta(await r.json(), N.usuario(r))
                return N.ok(id=nid)
            except ValueError as e:
                return N.err(e, 400)
        try:
            cm = await run_in_threadpool(COB.coberturas_con_mtm)
            return N.ok(cm, tamanos={g: M.tamano_contrato(g) for g in M.PRODUCTO}, primary=PR.estado(),
                        historial=N.leer_historial("granos", 100))
        except Exception as e:
            return N.err(e)

    async def api_cobertura(r):
        if not N.edita(r):
            return N.solo_lectura()
        cid = int(r.path_params["cid"])
        try:
            b = await r.json()
            if b.get("accion") == "baja":
                COB.baja(cid, N.usuario(r), b.get("motivo", ""))
            else:
                COB.modificar(cid, b.get("datos") or {}, N.usuario(r), b.get("motivo", ""))
            return N.ok()
        except ValueError as e:
            return N.err(e, 400)

    def _propuesta(refrescar, agrupar):
        p = COB.parametros()
        F = P.foto_erp(refrescar)
        E = COB.exposicion(F, p)
        return {"propuesta": COB.propuesta(E, p, agrupar), "carry": COB.carry(p), "dolar": COB.dolar(F, p), "parametros": p,
                "por_cereal": E["por_cereal"], "filas": E["filas"]}

    async def api_propuesta(r):
        try:
            return N.ok(await run_in_threadpool(_propuesta, ref(r), r.query_params.get("agrupar") or "campaña"))
        except Exception as e:
            return N.err(e, 503)

    async def api_dolar(r):
        try:
            return N.ok(await run_in_threadpool(COB.dolar))
        except Exception as e:
            return N.err(e, 503)

    async def api_parametros(r):
        if r.method == "POST":
            if not N.edita(r):
                return N.solo_lectura()
            try:
                return N.ok(parametros=COB.guardar_parametros(await r.json(), N.usuario(r)))
            except ValueError as e:
                return N.err(e, 400)
        return N.ok(parametros=COB.parametros())

    async def api_tiempo_real(r):
        sims = [s for s in (r.query_params.get("simbolos") or "").split(",") if s]
        if not sims:
            sims = [x["simbolo"] for x in (M.cercana(g) for g in ("Soja", "Maíz", "Trigo")) if x]
        try:
            return N.ok(await run_in_threadpool(PR.tiempo_real, sims))
        except Exception as e:
            return N.ok(PR.estado(), error=f"{type(e).__name__}: {e}")

    async def api_historial(r):
        return N.ok(historial=N.leer_historial("granos", 300))

    return [
        Route("/api/granos/resumen", api_resumen),
        Route("/api/granos/mercado", api_mercado),
        Route("/api/granos/mercado/actualizar", api_mercado_actualizar, methods=["POST"]),
        Route("/api/granos/mercado/estado", api_mercado_estado),
        Route("/api/granos/serie", api_serie),
        Route("/api/granos/opciones", api_opciones),
        Route("/api/granos/posiciones", api_posiciones),
        Route("/api/granos/contratos", api_contratos),
        Route("/api/granos/canje", api_canje),
        Route("/api/granos/coberturas", api_coberturas, methods=["GET", "POST"]),
        Route("/api/granos/coberturas/{cid:int}", api_cobertura, methods=["POST"]),
        Route("/api/granos/propuesta", api_propuesta),
        Route("/api/granos/dolar", api_dolar),
        Route("/api/granos/parametros", api_parametros, methods=["GET", "POST"]),
        Route("/api/granos/tiempo-real", api_tiempo_real),
        Route("/api/granos/historial", api_historial),
    ]
