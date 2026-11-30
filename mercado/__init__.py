"""Mercado y entorno: macro, granos, insumos, clima, competencia y mapa por zona, conectados a fuentes públicas.

GET  /api/mercado/tablero                  semáforos de la campaña (a favor / en contra / neutro), balance e impactos medidos
GET  /api/mercado/indicadores?ids=&series=1  indicadores con evolución, variaciones, relación con la venta de DESAB
GET  /api/mercado/granos                   curvas de A3, posición de cosecha, dólar futuro, insumo-producto y poder de compra
GET  /api/mercado/mapa?periodo=&campania=  zonas de influencia, venta, EVA, mercado estimado y participación por plaza y departamento
GET  /api/mercado/geo                      departamentos del IGN (GeoJSON simplificado, guardado en mercado/geo/)
GET  /api/mercado/competencia              competidores con fuentes y datos públicos del mercado
GET  /api/mercado/fuentes                  estado de cada conector (último intento, último éxito, hasta qué fecha, error)
POST /api/mercado/actualizar               {fuentes?: [..]} baja ya las fuentes pedidas (en segundo plano)
GET/POST /api/mercado/supuestos            gasto en insumos por hectárea y radio de la zona de influencia (editables)
GET/POST /api/mercado/tcr                  tipo de cambio real bilateral con EE. UU., dólar proyectado a 3–5 años y prima de paridad
                                           (POST: supuestos editables; {restablecer: true} vuelve a los de fábrica)

Un programador interno refresca las fuentes vencidas cada 20 minutos (DESAB_MERCADO_SIN_PROGRAMADOR=1 lo apaga).
"""
from __future__ import annotations

import functools
import json
import os
import threading

import nucleo as N

TITULO = "Mercado y entorno"
_iniciado = {"ok": False}


@functools.lru_cache(maxsize=2)
def _foto(mtime: float):
    import extraer
    return extraer.leer()


def foto():
    p = N.AQUI / "datos" / "real.pkl"
    return _foto(p.stat().st_mtime) if p.exists() else None


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route

    from . import analisis as A, fuentes as F, zonas as Z

    if not _iniciado["ok"]:
        _iniciado["ok"] = True
        if os.environ.get("DESAB_MERCADO_SIN_PROGRAMADOR") != "1":
            threading.Thread(target=F.programador, daemon=True, name="mercado-fuentes").start()

    def envolver(fn):
        async def h(r):
            try:
                return N.ok(await run_in_threadpool(fn, r))
            except Exception as e:
                return N.err(e)
        return h

    def tablero(r):
        return N.limpio(A.tablero(foto()))

    def indicadores(r):
        ids = [x for x in (r.query_params.get("ids") or "").split(",") if x]
        return N.limpio(A.indicadores(foto(), con_series=r.query_params.get("series") == "1", ids=ids or None))

    def granos(r):
        R = foto()
        sup = Z.supuestos()
        M = Z.mapa(R) if R is not None else None
        deptos = sorted({d["id"] for p in (M["plazas"].values() if M else []) for d in p["deptos"]})
        return N.limpio(A.granos(sup["gasto_ha"], A.rindes_zona(deptos)))

    def mapa(r):
        R = foto()
        if R is None:
            raise RuntimeError("Todavía no hay foto de lo real (datos/real.pkl): el mapa necesita la venta por plaza.")
        return N.limpio(Z.mapa(R, r.query_params.get("periodo") or None, r.query_params.get("campania") or None))

    def geo(r):
        return Z.geojson()

    def competencia(r):
        return json.loads(Z.COMPETIDORES.read_text(encoding="utf-8"))

    def fuentes(r):
        return {"fuentes": F.catalogo_fuentes(), "corriendo": F._estado}

    async def actualizar(r):
        if not N.edita(r):
            return N.solo_lectura()
        try:
            b = await r.json()
        except Exception:
            b = {}
        threading.Thread(target=F.actualizar, args=(b.get("fuentes") or None, N.usuario(r), True), daemon=True).start()
        return N.ok(iniciado=True)

    async def supuestos(r):
        if r.method == "POST":
            if not N.edita(r):
                return N.solo_lectura()
            b = await r.json()
            if b.get("restablecer"):
                with F.con() as c:
                    c.execute("DELETE FROM parametros WHERE clave IN ('gasto_ha','radio_km')")
            if "radio_km" in b:
                rk = float(b["radio_km"])
                if not 5 <= rk <= 150:
                    return N.err(ValueError("El radio tiene que estar entre 5 y 150 km"), 400)
                F.guardar_parametro("radio_km", rk, N.usuario(r))
            if "gasto_ha" in b:
                g = b["gasto_ha"]
                if not isinstance(g, dict) or not isinstance(g.get("regiones"), dict):
                    return N.err(ValueError("gasto_ha debe traer «regiones»"), 400)
                F.guardar_parametro("gasto_ha", g, N.usuario(r))
            N.historial(N.usuario(r), "mercado", "supuestos del mapa", json.dumps(b, ensure_ascii=False)[:1500])
        return N.ok(**Z.supuestos(), defecto=Z.GASTO_HA_DEFECTO, radio_defecto=Z.RADIO_DEFECTO)

    async def tcr(r):
        from . import tcr as TC
        if r.method == "POST":
            if not N.edita(r):
                return N.solo_lectura()
            b = await r.json()
            try:
                nuevo = {} if b.get("restablecer") else {**(F.parametro("tcr_supuestos") or {}), **TC.validar(b)}
            except (ValueError, TypeError) as e:
                return N.err(e, 400)
            F.guardar_parametro("tcr_supuestos", nuevo, N.usuario(r))
            N.historial(N.usuario(r), "mercado", "supuestos del tipo de cambio real", json.dumps(b, ensure_ascii=False)[:1500])
        try:
            return N.ok(**N.limpio(await run_in_threadpool(TC.calcular)))
        except Exception as e:
            return N.err(e)

    return [
        Route("/api/mercado/tcr", tcr, methods=["GET", "POST"]),
        Route("/api/mercado/tablero", envolver(tablero)),
        Route("/api/mercado/indicadores", envolver(indicadores)),
        Route("/api/mercado/granos", envolver(granos)),
        Route("/api/mercado/mapa", envolver(mapa)),
        Route("/api/mercado/geo", envolver(geo)),
        Route("/api/mercado/competencia", envolver(competencia)),
        Route("/api/mercado/fuentes", envolver(fuentes)),
        Route("/api/mercado/actualizar", actualizar, methods=["POST"]),
        Route("/api/mercado/supuestos", supuestos, methods=["GET", "POST"]),
    ]
