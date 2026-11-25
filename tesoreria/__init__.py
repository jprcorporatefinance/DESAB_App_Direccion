"""Módulo Tesorería de la plataforma DESAB: posición del día, flujo de fondos diario a 6 meses (consolidado y por
sucursal), conciliación con el mayor y planificación editable (ajustes, partidas a mano, reglas, parámetros).

Integra la app de flujo de fondos (DESAB_cashflow_app, puerto 8780) y reemplaza la tesorería anterior
(desab-estados/app/teso), de la que toma las capas de la posición (granos a cobrar y a pagar incluidos).

    rutas()    -> rutas HTTP bajo /api/tesoreria/...
    resumen()  -> dict en USD para Dirección y el cierre mensual (rápido: usa la última foto, no va a la base)
"""
from __future__ import annotations

import os
import threading

TITULO = "Tesorería"

from . import servicio  # noqa: E402
from .servicio import resumen  # noqa: E402,F401

_iniciado = {"ok": False}


def rutas():
    from . import api as R
    if not _iniciado["ok"]:
        _iniciado["ok"] = True
        try:
            servicio.migrar()          # una sola vez por archivo: trae lo editado en la app de flujo de fondos
        except Exception:
            import traceback
            traceback.print_exc()
        hora = os.environ.get("DESAB_ACTUALIZAR_HORA")
        if hora:
            threading.Thread(target=servicio.programador, args=(hora,), daemon=True).start()
    from . import caja_causal_api as CA
    from starlette.routing import Route
    from . import pronostico_api as PA
    from . import caja_multiescala_api as MA
    async def api_posicion_optima(request):
        from starlette.concurrency import run_in_threadpool
        from starlette.responses import JSONResponse
        from . import posicion_optima as PO
        hasta = request.query_params.get("hasta") or None
        parte = request.query_params.get("parte") or "optimo"
        try:
            if parte == "historia":
                from . import posicion_historia as PH
                d = await run_in_threadpool(PH.leer)
            elif parte == "backtest":
                d = await run_in_threadpool(PO.backtest_cache)
            elif parte == "cambiaria":
                from . import posicion_cambiaria as PC
                d = await run_in_threadpool(PC.medir, request.query_params.get("fecha") or None)
            elif parte == "seguimiento":
                d = await run_in_threadpool(PO.seguimiento)
            else:
                d = await run_in_threadpool(PO.leer, hasta)
            return JSONResponse({"ok": True, **d})
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "error": f"{type(e).__name__}: {e}"}, status_code=500)

    async def api_modelo_posicion(request):
        from starlette.concurrency import run_in_threadpool
        from starlette.responses import JSONResponse
        from . import modelo_posicion as MP
        try:
            d = await run_in_threadpool(MP.construir)
            return JSONResponse({"ok": True, **d})
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "error": f"{type(e).__name__}: {e}"}, status_code=500)

    return (R.lista() + CA.lista() + [Route("/api/tesoreria/pronostico", PA.api_pronostico),
                                      Route("/api/tesoreria/modelo-posicion", api_modelo_posicion),
                                      Route("/api/tesoreria/posicion-optima", api_posicion_optima)] + MA.lista())
