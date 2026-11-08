"""Tesorería · rutas HTTP bajo /api/tesoreria/... (portadas de DESAB_cashflow_app/servidor.py).

Lectura: estado, flujo, sucursales, resumen, parametros (GET), historial, versiones, csv.
Escritura (sólo con acceso de edición, N.edita): actualizar, ajuste, manual, regla, parametros (POST).
"""
from __future__ import annotations

import json
import uuid

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

import nucleo as N

from . import calculo, servicio as S

P = "/api/tesoreria"


async def _json(request: Request) -> dict:
    try:
        return await request.json()
    except Exception:
        return {}


async def api_estado(request):
    f = S.fecha_ultima_foto()
    return N.ok(demo=N.CFG["demo"], foto=f and f[0], grabada=f and f[1], actualizando=S._estado["actualizando"],
                ultimo_error=S._estado["ultimo_error"], usuario=N.usuario(request), edita=N.edita(request),
                almacen=str(N.TRABAJO / f"{S.MODULO}.sqlite"), migraciones=S.migraciones())


async def api_actualizar(request):
    if not N.edita(request):
        return N.solo_lectura()
    try:
        foto = await run_in_threadpool(S.actualizar, N.usuario(request))
        from . import cfo
        cfo.seguimiento()                 # foto del plan de caja del día para medir su calidad contra lo real (evals/cfo)
        return N.ok(fecha=foto["fecha"], partidas=len(foto.get("partidas", [])), avisos=foto.get("avisos", []),
                    segundos=foto.get("segundos"))
    except Exception as e:
        return JSONResponse({"error": f"No se pudo actualizar: {type(e).__name__}: {e}", "codigo": "actualizar"}, status_code=503)


async def api_flujo(request):
    fecha = request.query_params.get("fecha")
    try:
        foto = (await run_in_threadpool(S.foto_de, fecha)) if fecha else None
        res = await run_in_threadpool(S.proyeccion, foto)
    except Exception as e:
        return N.err(e)
    if res is None:
        return JSONResponse({"vacio": True, "mensaje": "Todavía no hay foto del día: tocá Actualizar."})
    out = {k: v for k, v in res.items() if k not in ("partidas", "anuladas")}
    out["parametros_todos"] = S.parametros()
    out["edita"] = N.edita(request)
    out["usuario"] = N.usuario(request)
    out = N.limpio(out)
    hab = res.get("habiles") or []
    out["partidas"] = [_liviana(p, hab) for p in res["partidas"]]
    out["anuladas"] = [_liviana(p, hab) for p in res["anuladas"]]
    return Response(json.dumps(out, ensure_ascii=False, separators=(",", ":"), default=str), media_type="application/json")


_FUERA = {"cuotas", "importe_sistema", "fecha_sistema", "vencida"}


def _liviana(p, habiles=None):
    """Partida para el navegador: sin campos vacíos. Las cuotas que son exactamente los primeros `cuotas_n` días hábiles
    del horizonte (vencidas repartidas desde la foto) van como cantidad; cualquier otro calendario (modelo de cobranza,
    operación nueva del presupuesto, etc.) va como lista de fechas `cuotas_f`.
    07/11/2026: antes sólo el modelo de cobranza mandaba las fechas, y la grilla ponía la cobranza del presupuesto
    dic–abr (38,6 M USD) en los primeros hábiles desde la foto: el saldo al 30/11 daba ≈37 M en vez de +0,3."""
    d = {k: v for k, v in p.items() if v not in (None, "") and k not in _FUERA}
    cs = p.get("cuotas")
    if cs:
        d["cuotas_n"] = len(cs)
        if p.get("modelo") or habiles is None or list(cs) != list(habiles[:len(cs)]):
            d["cuotas_f"] = list(cs)
    if p.get("importe_sistema") is not None and p.get("importe_sistema") != p.get("importe"):
        d["importe_sistema"] = p["importe_sistema"]
    if p.get("fecha_sistema") and str(p["fecha_sistema"])[:10] != p.get("fecha"):
        d["fecha_sistema"] = str(p["fecha_sistema"])[:10]
    for k in ("importe", "prob", "importe_usd"):
        if isinstance(d.get(k), float):
            d[k] = round(d[k], 2) if k != "prob" else round(d[k], 4)
    return d


async def api_sucursales(request):
    try:
        res = await run_in_threadpool(S.proyeccion)
        if res is None:
            return JSONResponse({"vacio": True})
        return N.ok(await run_in_threadpool(S.por_sucursal, res), tc=res["tc"], fecha=res["fecha"])
    except Exception as e:
        return N.err(e)


async def api_resumen(request):
    r = await run_in_threadpool(S.resumen)
    return JSONResponse(N.limpio(r), status_code=200 if r.get("ok") else 404)


async def api_ajuste(request):
    """Ajuste sobre una partida del sistema o de una regla: fecha, importe, probabilidad o anulación."""
    if not N.edita(request):
        return N.solo_lectura()
    b = await _json(request)
    key = (b.get("key") or "").split("#")[0]  # una vencida repartida se ajusta entera
    if not key:
        return JSONResponse({"error": "Falta la partida."}, status_code=400)
    u = N.usuario(request)
    if b.get("quitar"):
        await run_in_threadpool(S.guardar, "ajustes", key, None, u, "ajuste", b.get("motivo"), "key")
        return N.ok()
    data = {k: b.get(k) for k in ("fecha", "importe", "prob", "anulado", "nota") if b.get(k) not in (None, "")}
    data.update(motivo=b.get("motivo", ""), usuario=u, t=S._ahora())
    await run_in_threadpool(S.guardar, "ajustes", key, data, u, "ajuste", b.get("motivo"), "key")
    return N.ok()


async def api_manual(request):
    if not N.edita(request):
        return N.solo_lectura()
    b = await _json(request)
    id_ = b.get("id") or uuid.uuid4().hex[:12]
    u = N.usuario(request)
    if b.get("borrar"):
        await run_in_threadpool(S.guardar, "manuales", id_, None, u, "manual", b.get("motivo"))
        return N.ok()
    if b.get("concepto") not in calculo.CONCEPTO:
        return JSONResponse({"error": "Concepto desconocido."}, status_code=400)
    if not b.get("fecha"):
        return JSONResponse({"error": "Falta la fecha."}, status_code=400)
    data = {k: b.get(k) for k in ("concepto", "fecha", "importe", "importe_usd", "moneda", "prob", "contraparte", "detalle",
                                  "grano", "tn", "cuenta", "nota", "sucursal") if b.get(k) not in (None, "")}
    data.update(id=id_, activo=True, creado_por=u)
    await run_in_threadpool(S.guardar, "manuales", id_, data, u, "manual", b.get("motivo"))
    return N.ok(id=id_)


async def api_regla(request):
    if not N.edita(request):
        return N.solo_lectura()
    b = await _json(request)
    id_ = b.get("id") or uuid.uuid4().hex[:12]
    u = N.usuario(request)
    if b.get("borrar"):
        await run_in_threadpool(S.guardar, "reglas", id_, None, u, "regla", b.get("motivo"))
        return N.ok()
    if b.get("concepto") not in calculo.CONCEPTO:
        return JSONResponse({"error": "Concepto desconocido."}, status_code=400)
    data = {k: v for k, v in b.items() if k != "motivo"}
    data["id"] = id_
    await run_in_threadpool(S.guardar, "reglas", id_, data, u, "regla", b.get("motivo"))
    return N.ok(id=id_)


async def api_parametros(request):
    if request.method == "GET":
        return JSONResponse(N.limpio(S.parametros()))
    if not N.edita(request):
        return N.solo_lectura()
    b = await _json(request)
    n = await run_in_threadpool(S.guardar_parametros, b, N.usuario(request))
    return N.ok(cambios=n)


async def api_historial(request):
    n = int(request.query_params.get("n", "300"))
    clave = request.query_params.get("clave")
    if clave:
        rows = S.q("SELECT t,usuario,tipo,clave,antes,despues,motivo FROM historial WHERE clave LIKE ? ORDER BY id DESC LIMIT ?",
                   (clave + "%", n))
    else:
        rows = S.q("SELECT t,usuario,tipo,clave,antes,despues,motivo FROM historial ORDER BY id DESC LIMIT ?", (n,))
    import json
    out = []
    for r in rows:
        d = dict(zip(["t", "usuario", "tipo", "clave", "antes", "despues", "motivo"], r))
        for k in ("antes", "despues"):
            d[k] = json.loads(d[k]) if d[k] else None
        out.append(d)
    return N.ok(historial=out)


async def api_versiones(request):
    """Proyecciones guardadas de cada foto, más el saldo real de cada día (el disponible de las fotos siguientes)."""
    import json
    rows = S.q("SELECT fecha, resumen FROM versiones ORDER BY fecha DESC LIMIT 30")
    todas = {r[0]: json.loads(r[1]) for r in S.q("SELECT fecha, resumen FROM versiones")}
    reales = {f: v.get("saldo_inicial") for f, v in todas.items()}
    tcs = {f: v.get("tc") for f, v in todas.items()}
    return N.ok(versiones=[{"fecha": f, **json.loads(s)} for f, s in rows], reales=reales, tcs=tcs)


async def api_csv(request):
    res = await run_in_threadpool(S.proyeccion, None)
    if not res:
        return Response("Sin datos", status_code=404)
    que = request.path_params["que"]
    sep = ";"

    def num(x):
        return f"{x:.2f}".replace(".", ",")
    lineas = []
    if que == "diario":
        conc = [c[0] for c in calculo.CONCEPTOS]
        lineas.append(sep.join(["Fecha", "Hábil", "Semana", "Saldo inicial"] + [calculo.CONCEPTO[c]["nombre"] for c in conc]
                               + ["Ingresos", "Egresos", "Saldo final", "Necesidad", "Estado"]))
        for d in res["dias"]:
            lineas.append(sep.join([d["fecha"], "sí" if d["habil"] else "no", str(d["semana"]), num(d["saldo_inicial"])]
                                   + [num(d["conceptos"].get(c, 0)) for c in conc]
                                   + [num(d["ingresos"]), num(d["egresos"]), num(d["saldo_final"]), num(d["necesidad"]), d["estado"]]))
    else:
        lineas.append(sep.join(["Fecha", "Concepto", "Importe", "Probabilidad", "Importe ponderado", "Cuotas", "Ponderado total",
                                "Contraparte", "Detalle", "Cuenta", "Sucursal", "Origen", "Ajustada", "Clave"]))
        for p in res["partidas"]:   # una vencida repartida: una línea con el importe de cada cuota y la cantidad de cuotas
            n = len(p.get("cuotas") or (1,))
            lineas.append(sep.join([p["fecha"], calculo.CONCEPTO[p["concepto"]]["nombre"], num(p["importe"]), num(p["prob"]),
                                    num(p["importe"] * p["prob"]), str(n), num(p["importe"] * p["prob"] * n),
                                    str(p.get("contraparte", "")).replace(sep, ","), str(p.get("detalle", "")).replace(sep, ","),
                                    str(p.get("cuenta", "")), str(p.get("sucursal", "")), p.get("origen", ""),
                                    "sí" if p.get("ajustado") else "", p["key"]]))
    return Response("﻿" + "\r\n".join(lineas), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="tesoreria_{que}_{res["fecha"]}.csv"'})


async def api_planificador(request):
    """Planificador de caja: camino diario a 4 semanas o más con banda de riesgo, ventanas de necesidad y escalera de inversión.
    Parámetros (todos opcionales): dias, criterio=prudente|esperado, centro=mixto|historia|partidas, caja_min (USD), tna_inv, tna_fin, anticipacion, eventos (JSON)."""
    from . import planificador
    q_ = request.query_params
    try:
        ev = json.loads(q_.get("eventos") or "[]")
        num = lambda k: float(q_[k]) if q_.get(k) not in (None, "") else None
        out = await run_in_threadpool(
            planificador.calcular, int(q_.get("dias", "28")), q_.get("criterio", "prudente") if q_.get("criterio") in ("prudente", "esperado") else "prudente",
            num("caja_min"), num("tna_inv"), num("tna_fin"), ev if isinstance(ev, list) else [],
            int(q_["anticipacion"]) if q_.get("anticipacion") else None, q_.get("centro", "causal"))
    except Exception as e:
        return N.err(e)
    out["edita"] = N.edita(request)
    return JSONResponse(N.limpio(out))


async def api_historia(request):
    """Actualiza la historia diaria de caja (sin tomar una foto nueva). Sólo con acceso de edición."""
    if not N.edita(request):
        return N.solo_lectura()
    from . import historia
    r = await run_in_threadpool(historia.actualizar)
    return N.ok(**r) if r.get("ok") else JSONResponse({"error": r.get("error", "No se pudo leer la historia")}, status_code=503)


async def api_directo(request):
    """Cash flow directo: ?mes=AAAA-MM | ?semanas=4 | ?desde=&hasta= (máximo 70 días); &ent=<banco|caja|cartera|consolidado>;
    &cartera=0 para el consolidado sin la cartera de valores."""
    from . import directo
    import datetime as dt
    q_ = request.query_params
    hoy = dt.date.today()
    try:
        if q_.get("mes"):
            y, m = int(q_["mes"][:4]), int(q_["mes"][5:7])
            desde = dt.date(y, m, 1)
            hasta = (dt.date(y + (m == 12), (m % 12) + 1, 1) - dt.timedelta(days=1))
        elif q_.get("desde"):
            desde = dt.date.fromisoformat(q_["desde"][:10])
            hasta = dt.date.fromisoformat(q_["hasta"][:10]) if q_.get("hasta") else desde + dt.timedelta(days=27)
        else:
            desde = hoy
            hasta = hoy + dt.timedelta(days=7 * int(q_.get("semanas", "4")) - 1)
        out = await run_in_threadpool(directo.periodo, desde, hasta, hoy, q_.get("ent") or "consolidado", q_.get("cartera", "1") != "0")
    except Exception as e:
        return N.err(e)
    out["edita"] = N.edita(request)
    out["usuario"] = N.usuario(request)
    return Response(json.dumps(N.limpio(out), ensure_ascii=False, separators=(",", ":"), default=str), media_type="application/json")


async def api_directo_cheques(request):
    """Los cheques de una celda: ?fecha=&concepto=&ent=&sub= (reales del sistema o proyectados)."""
    from . import directo
    q_ = request.query_params
    try:
        out = await run_in_threadpool(directo.cheques, q_.get("fecha", "")[:10], q_.get("concepto", ""), q_.get("ent") or "consolidado", q_.get("sub") or None)
    except Exception as e:
        return N.err(e)
    return JSONResponse(N.limpio(out))


async def api_directo_operaciones(request):
    """Las operaciones de una celda: ?fecha=&concepto=&ent=&sub=&cartera=&desde=&hasta= (desde/hasta: el período que se ve).
    Pasado: los asientos del ERP con su comprobante; futuro: las partidas y reglas de la proyección, ediciones y reasignaciones."""
    from . import directo
    q_ = request.query_params
    try:
        out = await run_in_threadpool(directo.operaciones, q_.get("fecha", "")[:10], q_.get("concepto", ""), q_.get("ent") or "consolidado",
                                      q_.get("sub") or None, q_.get("cartera", "1") != "0", q_.get("desde") or None, q_.get("hasta") or None)
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    except Exception as e:
        return N.err(e)
    return JSONResponse(N.limpio(out))


async def api_directo_reasignar(request):
    """Pasa un importe de una celda futura a otro día, otra cuenta propia, otro medio u otro tercero:
    {entidad, fecha, concepto, sub, importe (USD, con el signo de la celda), a_entidad, a_fecha, a_concepto, a_sub, nota}."""
    if not N.edita(request):
        return N.solo_lectura()
    from . import directo
    b = await _json(request)
    try:
        g = await run_in_threadpool(directo.reasignar, b.get("entidad"), str(b.get("fecha") or "")[:10], b.get("concepto"), b.get("sub") or "",
                                    float(b.get("importe") or 0), b.get("a_entidad") or None, (str(b.get("a_fecha") or "")[:10] or None),
                                    b.get("a_concepto") or None, b.get("a_sub") or None, b.get("nota") or "", N.usuario(request))
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    except Exception as e:
        return N.err(e)
    return N.ok(grupo=g)


async def api_directo_quitar_ajuste(request):
    """Deshace una reasignación o un movimiento: {grupo}."""
    if not N.edita(request):
        return N.solo_lectura()
    from . import directo
    b = await _json(request)
    try:
        n = await run_in_threadpool(directo.quitar_ajuste, str(b.get("grupo") or ""), N.usuario(request))
    except Exception as e:
        return N.err(e)
    return N.ok(borrados=n)


async def api_directo_editar(request):
    """Edita una celda futura: {entidad, fecha, concepto, sub ('' = el total del concepto), importe (USD; null borra), nota}."""
    if not N.edita(request):
        return N.solo_lectura()
    from . import directo
    b = await _json(request)
    try:
        antes = await run_in_threadpool(directo.editar, b.get("entidad"), str(b.get("fecha") or "")[:10], b.get("concepto"), b.get("sub") or "",
                                        None if b.get("importe") in (None, "") else float(b["importe"]), b.get("nota"), N.usuario(request))
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    except Exception as e:
        return N.err(e)
    return N.ok(antes=antes)


async def api_directo_restablecer(request):
    """Vuelve lo futuro a lo que estima el sistema: {entidad (null = todas), desde, hasta}. Sólo con acceso de edición."""
    if not N.edita(request):
        return N.solo_lectura()
    from . import directo
    b = await _json(request)
    try:
        n = await run_in_threadpool(directo.restablecer, N.usuario(request), b.get("entidad"), b.get("desde"), b.get("hasta"))
    except Exception as e:
        return N.err(e)
    return N.ok(borrados=n)


async def api_directo_actualizar(request):
    """Relee lo real del cash flow directo (sin tomar una foto nueva). Sólo con acceso de edición."""
    if not N.edita(request):
        return N.solo_lectura()
    from . import directo
    r = await run_in_threadpool(directo.actualizar)
    return N.ok(**r) if r.get("ok") else JSONResponse({"error": r.get("error", "No se pudo leer")}, status_code=503)


# ------------------------------------------------------------------ plan de caja del CFO (cfo.py)
async def api_cfo_plan(request):
    """Plan de caja a 4 semanas por banco y caja: transferencias, reprogramaciones, colocaciones y lo que queda en descubierto."""
    from . import cfo
    try:
        out = await run_in_threadpool(cfo.calcular)
    except Exception as e:
        return N.err(e)
    out["edita"] = N.edita(request)
    return JSONResponse(N.limpio(out))


async def api_cfo_parametros(request):
    """GET: los parámetros del plan. POST: los cambia (mínimos y acuerdos por cuenta, tasas, qué se puede reprogramar,
    proveedores críticos, plazo máximo, monto mínimo). Sólo con acceso de edición."""
    from . import cfo
    if request.method == "GET":
        return JSONResponse(N.limpio(cfo.parametros()))
    if not N.edita(request):
        return N.solo_lectura()
    b = await _json(request)
    try:
        out = await run_in_threadpool(cfo.guardar_parametros, b, N.usuario(request))
    except (ValueError, TypeError) as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    except Exception as e:
        return N.err(e)
    return JSONResponse(N.limpio(out))


async def api_cfo_aplicar(request):
    """Graba como ajustes del cash flow directo las acciones elegidas del plan: {claves: [...]}."""
    if not N.edita(request):
        return N.solo_lectura()
    from . import cfo
    b = await _json(request)
    try:
        out = await run_in_threadpool(cfo.aplicar, list(b.get("claves") or []), N.usuario(request))
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    except Exception as e:
        return N.err(e)
    return N.ok(**out)


async def api_cfo_deshacer(request):
    """Quita todo lo aplicado desde el plan de caja o desde propuestas aprobadas."""
    if not N.edita(request):
        return N.solo_lectura()
    from . import cfo
    try:
        n = await run_in_threadpool(cfo.deshacer, N.usuario(request))
    except Exception as e:
        return N.err(e)
    return N.ok(borrados=n)


def lista():
    return [
        Route(P + "/directo", api_directo),
        Route(P + "/directo/editar", api_directo_editar, methods=["POST"]),
        Route(P + "/directo/cheques", api_directo_cheques),
        Route(P + "/directo/operaciones", api_directo_operaciones),
        Route(P + "/directo/reasignar", api_directo_reasignar, methods=["POST"]),
        Route(P + "/directo/quitar_ajuste", api_directo_quitar_ajuste, methods=["POST"]),
        Route(P + "/directo/restablecer", api_directo_restablecer, methods=["POST"]),
        Route(P + "/directo/actualizar", api_directo_actualizar, methods=["POST"]),
        Route(P + "/cfo/plan", api_cfo_plan),
        Route(P + "/cfo/parametros", api_cfo_parametros, methods=["GET", "POST"]),
        Route(P + "/cfo/aplicar", api_cfo_aplicar, methods=["POST"]),
        Route(P + "/cfo/deshacer", api_cfo_deshacer, methods=["POST"]),
        Route(P + "/planificador", api_planificador),
        Route(P + "/historia", api_historia, methods=["POST"]),
        Route(P + "/estado", api_estado),
        Route(P + "/actualizar", api_actualizar, methods=["POST"]),
        Route(P + "/flujo", api_flujo),
        Route(P + "/sucursales", api_sucursales),
        Route(P + "/resumen", api_resumen),
        Route(P + "/ajuste", api_ajuste, methods=["POST"]),
        Route(P + "/manual", api_manual, methods=["POST"]),
        Route(P + "/regla", api_regla, methods=["POST"]),
        Route(P + "/parametros", api_parametros, methods=["GET", "POST"]),
        Route(P + "/historial", api_historial),
        Route(P + "/versiones", api_versiones),
        Route(P + "/csv/{que}", api_csv),
    ]
