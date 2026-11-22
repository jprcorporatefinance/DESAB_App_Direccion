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
    return R.lista() + CA.lista() + [Route("/api/tesoreria/pronostico", PA.api_pronostico)] + MA.lista()
