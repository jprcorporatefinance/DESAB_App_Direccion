"""Informes de la consultoría con datos del ERP: granos (posiciones, cobertura y rentabilidad) y personal (carga operativa y
dotación con automatización). Cada informe es una foto calculada con scripts y consultas SQL guardadas; la apertura a cuentas
y asientos se hace en vivo con /api/rentabilidad y /api/drill.

GET /api/informes/granos     series, evidencia e informe para el Directorio
GET /api/informes/personal   áreas, procesos, escenarios e informe
"""
from __future__ import annotations

import json
import pathlib

import nucleo as N

TITULO = "Informes: granos y personal"
D = pathlib.Path(__file__).parent / "datos"


def _leer(nombre: str) -> dict:
    out = json.loads((D / f"{nombre}.json").read_text(encoding="utf-8"))
    if nombre == "granos":
        out["evidencia"] = json.loads((D / "granos_evidencia.json").read_text(encoding="utf-8"))
    md = D / f"INFORME_{nombre.upper()}.md"
    out["informe_md"] = md.read_text(encoding="utf-8") if md.exists() else ""
    return out


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route

    def h(nombre):
        async def f(r):
            try:
                return N.ok(await run_in_threadpool(_leer, nombre))
            except Exception as e:
                return N.err(e)
        return f
    return [Route("/api/informes/granos", h("granos")), Route("/api/informes/personal", h("personal"))]
