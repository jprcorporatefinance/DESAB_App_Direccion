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
    out["partidas"] = [_liviana(p) for p in res["partidas"]]
    out["anuladas"] = [_liviana(p) for p in res["anuladas"]]
    return Response(json.dumps(out, ensure_ascii=False, separators=(",", ":"), default=str), media_type="application/json")


_FUERA = {"cuotas", "importe_sistema", "fecha_sistema", "vencida"}


def _liviana(p):
    """Partida para el navegador: sin campos vacíos; las cuotas de una vencida van como cantidad (son los primeros
    `cuotas_n` días hábiles de D.habiles) y no como lista de fechas."""
    d = {k: v for k, v in p.items() if v not in (None, "") and k not in _FUERA}
    if p.get("cuotas"):
        d["cuotas_n"] = len(p["cuotas"])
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


def lista():
    return [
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
