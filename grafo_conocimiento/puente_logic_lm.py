"""Puente entre el grafo de conocimiento y el motor de reglas tipo Logic-LM del Pentágono (pentagono/logic_lm.py).

Dos enganches, los dos opcionales y aditivos (si este módulo falla, el motor de reglas sigue igual):
  1. complementar(preg, res): si la pregunta es de costo de capital, agrega res["grafo"] con la respuesta del grafo
     (consulta formal, traza con citas, restricciones y verificador);
  2. rutas(): GET /api/pentagono/grafo (fichas, tabla de verificación y prueba DESAB) y POST /api/pentagono/grafo/preguntar.
"""
from __future__ import annotations

import json

from . import consulta
from .motor import AQUI, cargar_fichas


def complementar(preg: str, res: dict, usar_llm=False) -> dict:
    try:
        if consulta.es_de_costo_capital(preg):
            res["grafo"] = consulta.preguntar(preg, usar_llm=bool(usar_llm) and usar_llm != "demo")
    except Exception as e:  # noqa: BLE001
        res["grafo"] = {"error": f"grafo de conocimiento: {e}"}
    return res


def resumen() -> dict:
    f = cargar_fichas()
    sal = AQUI / "salidas"
    leer = lambda n: json.loads((sal / n).read_text(encoding="utf-8")) if (sal / n).exists() else None  # noqa: E731
    ver = leer("tabla_verificacion.json")
    des = leer("desab_costo_capital.json")
    return {"dominio": f["dominio"], "version": f["version"], "libros": f["libros"],
            "conteo": {k: len(f[k]) for k in ("conceptos", "formulas", "parametros", "restricciones", "relaciones", "reglas_eleccion")},
            "reglas_eleccion": f["reglas_eleccion"], "verificacion": ver and {"resumen": ver["resumen"], "filas": ver["filas"], "unidades": ver["unidades"]},
            "desab": des and {k: des.get(k) for k in ("generado", "reproduccion", "variantes", "puente", "restricciones", "recalculo_embi", "traza_ku", "sensibilidad", "simbolica", "valores", "extra")},
            "solvencia": solvencia(leer), "valor": valor(leer), "mapa": _mapa(),
            **{d: dominio(d, leer) for d in ("cfroi", "deuda", "manipulacion", "finanzas")}}


def dominio(nombre: str, leer) -> dict | None:
    """Cualquier dominio nuevo: fichas, verificación contra el libro y prueba con DESAB (salidas/tabla_verificacion_<d>.json y desab_<d>.json)."""
    from .motor import DOMINIOS
    if nombre not in DOMINIOS:
        return None
    try:
        f = cargar_fichas(AQUI / "fichas" / DOMINIOS[nombre][0])
    except Exception:  # noqa: BLE001
        return None
    ver, des = leer(f"tabla_verificacion_{nombre}.json"), leer(f"desab_{nombre}.json")
    if not ver or not des:
        return None
    return {"version": f["version"], "libros": f["libros"], "reglas_eleccion": f["reglas_eleccion"],
            "conteo": {k: len(f[k]) for k in ("conceptos", "formulas", "parametros", "restricciones", "relaciones", "reglas_eleccion")},
            "verificacion": {"resumen": ver["resumen"], "filas": ver["filas"], "unidades": ver["unidades"]}, "desab": des}


def valor(leer) -> dict | None:
    """Koller: fichas, verificación contra el libro y prueba con DESAB (ROIC, EVA y valor de continuidad)."""
    try:
        f = cargar_fichas(AQUI / "fichas" / "valor.json")
    except Exception:  # noqa: BLE001
        return None
    ver, des = leer("tabla_verificacion_valor.json"), leer("desab_valor.json")
    if not ver or not des:
        return None
    return {"version": f["version"], "libros": f["libros"], "reglas_eleccion": f["reglas_eleccion"],
            "conteo": {k: len(f[k]) for k in ("conceptos", "formulas", "parametros", "restricciones", "relaciones", "reglas_eleccion")},
            "verificacion": {"resumen": ver["resumen"], "filas": ver["filas"], "unidades": ver["unidades"]}, "desab": des}


def _mapa(fijar=None):
    try:
        from .mapa import mapa_desab
        return mapa_desab(fijar)
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


def solvencia(leer) -> dict | None:
    """Altman y Merton: fichas, verificación contra los libros y prueba con DESAB."""
    try:
        f = cargar_fichas(AQUI / "fichas" / "solvencia.json")
    except Exception:  # noqa: BLE001
        return None
    ver, des = leer("tabla_verificacion_solvencia.json"), leer("desab_solvencia.json")
    if not ver or not des:
        return None
    nombres = {r["id"] for r in f["restricciones"]}
    return {"version": f["version"], "libros": f["libros"], "reglas_eleccion": f["reglas_eleccion"],
            "conteo": {k: len(f[k]) for k in ("conceptos", "formulas", "parametros", "restricciones", "relaciones", "reglas_eleccion")},
            "verificacion": {"resumen": ver["resumen"], "filas": ver["filas"], "unidades": ver["unidades"]},
            "desab": {**{k: des.get(k) for k in ("generado", "datos", "valores", "extra", "reproduccion", "sensibilidad_sigma", "kd_vias", "merton_con_rf",
                                                  "recalculo_ebit_repetible", "traza_pd_merton", "traza_pd_altman", "traza_kd_merton", "simbolica", "sensibilidad")},
                      "restricciones": [r for r in des["restricciones"] if r["id"] in nombres or r["id"] in ("kd_bajo_soberano", "kd_observado_vs_sintetico")]}}


def rutas():
    import asyncio

    from starlette.requests import Request
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    async def api(r: Request):
        try:
            return JSONResponse({"ok": True, **(await asyncio.to_thread(resumen))})
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)

    async def api_preg(r: Request):
        try:
            b = await r.json()
            q = str(b.get("pregunta") or "").strip()[:400]
            if not q:
                return JSONResponse({"ok": False, "error": "Falta la pregunta."}, status_code=400)
            res = await asyncio.to_thread(consulta.preguntar, q, b.get("usar_llm", True) is not False)  # abono (claude -p) si está; si no, determinístico
            return JSONResponse(json.loads(json.dumps({"ok": True, **res}, default=float)))
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)

    async def api_mapa(r: Request):
        try:
            b = await r.json()
            fij = {str(k): float(v) for k, v in (b.get("fijar") or {}).items()}
            return JSONResponse(json.loads(json.dumps({"ok": True, **(await asyncio.to_thread(_mapa, fij))}, default=float)))
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)

    async def api_sens(r: Request):
        try:
            from . import sensibilidad as SE
            b = await r.json()
            f = lambda k: None if b.get(k) in (None, "") else float(b[k])  # noqa: E731
            res = await asyncio.to_thread(SE.sensibilidad, str(b["x"]), [str(y) for y in (b.get("ys") or [])], f("desde"), f("hasta"), int(b.get("n") or 21),
                                          (str(b["z"]) if b.get("z") else None), f("z_desde"), f("z_hasta"), int(b.get("nz") or 11))
            return JSONResponse(json.loads(json.dumps({"ok": True, **res}, default=float)))
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "error": str(e)}, status_code=400)

    async def api_sens_op(r: Request):
        try:
            from . import sensibilidad as SE
            return JSONResponse(json.loads(json.dumps({"ok": True, **(await asyncio.to_thread(SE.opciones, r.query_params.get("x", "embi")))}, default=float)))
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "error": str(e)}, status_code=400)

    return [Route("/api/pentagono/grafo/sensibilidad", api_sens, methods=["POST"]), Route("/api/pentagono/grafo/sensibilidad/opciones", api_sens_op),
            Route("/api/pentagono/grafo/mapa", api_mapa, methods=["POST"]), Route("/api/pentagono/grafo", api), Route("/api/pentagono/grafo/preguntar", api_preg, methods=["POST"])]
