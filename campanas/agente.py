"""Agente de análisis de ventas: responde en lenguaje natural usando los mismos cálculos de la pantalla (herramientas).

Usa la clave de la API de Anthropic guardada en la plataforma (ANTHROPIC_API_KEY, la misma de los agentes por puesto) y el
modelo configurado para los agentes. No ve CUIT: sólo número de cliente, razón social y los resultados agregados.
"""
from __future__ import annotations

import datetime as dt
import json

import nucleo as N

from . import analisis as A
from . import contexto as X
from . import deudores as B

MAX_VUELTAS = 10

SISTEMA = """Sos el analista de ventas de DESAB S.A., distribuidor de insumos agropecuarios (fitosanitarios, fertilizantes,
semillas, combustibles) y acopiador de granos en el sur de Córdoba, sur de Santa Fe, noroeste de Buenos Aires y Villa Dolores.
Hablás en español rioplatense, claro y didáctico, con números exactos.

Cómo trabajás:
1. Comparás campaña contra campaña, no ejercicio contra ejercicio. Las ventanas son por cultivo (fina: marzo–julio; gruesa:
   agosto–febrero, más la semilla de cada especie en su campaña) y se corren un mes si la siembra se adelantó o atrasó. Si la
   campaña está en curso se compara «a la fecha» (mismo tramo del calendario) y se mira el ritmo de avance. SIEMPRE decí qué
   meses estás comparando.
2. Abrís la variación en: precio y cantidad de los artículos comparables, artículos nuevos (sustitutos o líneas nuevas) y
   discontinuados; y por otro lado en clientes nuevos, recuperados, perdidos y retenidos que suben o bajan. Las dos aperturas
   explican la misma variación: no las sumes entre sí.
3. Cruzás con el contexto: lluvia y humedad del suelo por plaza, granos que entregaron los clientes en la cosecha previa
   (kilos, humedad y merma por secado), precios internacionales y relaciones insumo/grano, macro (tasas, inflación, tipo de
   cambio, brecha, actividad, empleo), y la situación de los clientes en la Central de Deudores del BCRA.
4. Distinguís lo medido de lo inferido. Una correlación no prueba causa: decilo. Si un dato falta (por ejemplo, la Central
   de Deudores todavía no se consultó para un cliente), decilo y no lo inventes.
5. Cerrás con: causas probables ordenadas por peso en USD, qué verificar y con quién (vendedor, crédito, proveedor), y una
   acción concreta por causa.
Usá las herramientas para obtener los números; no supongas cifras."""

HERRAMIENTAS = [
    {"name": "comparar_campanias", "description": "Compara dos campañas con los filtros dados y devuelve ventanas (meses usados), puente de precio/cantidad/artículos, "
     "puente de clientes, margen, rubros, plazas con clima y granos, clientes perdidos con motivo probable, nuevos, retenidos que caen, cruce con BCRA, contexto "
     "(clima, mercados, macro, cosecha), ritmo de la campaña en curso y la lectura automática.",
     "input_schema": {"type": "object", "properties": {
         "grupo": {"type": "string", "enum": ["total", "gruesa", "fina"]}, "y": {"type": "integer", "description": "año de inicio de la campaña A (2026 = 2026/27)"},
         "base": {"type": "integer", "description": "año de inicio de la campaña B (por defecto y−1)"}, "modo": {"type": "string", "enum": ["auto", "fecha", "completa"]},
         "rubro": {"type": "integer", "description": "1 fito, 2 fert, 3 semillas, 4 varios, 5 combustibles"}, "plaza": {"type": "string"},
         "cond": {"type": "string", "enum": ["P", "T"], "description": "P propia, T cuenta y orden"}, "cultivo": {"type": "string", "description": "sólo semillas: Maíz, Soja, Trigo…"}},
         "required": ["grupo", "y"]}},
    {"name": "interrelaciones", "description": "Correlaciones históricas (Spearman, con rezago) entre la variación interanual de la venta y clima, suelo, precios, tasa real, "
     "tipo de cambio real, actividad, empleo, brecha y granos recibidos.",
     "input_schema": {"type": "object", "properties": {"rubro": {"type": "integer"}, "plaza": {"type": "string"}}}},
    {"name": "ficha_cliente", "description": "Compra por rubro de un cliente en las dos campañas, granos entregados por cosecha, compra por año y situación BCRA.",
     "input_schema": {"type": "object", "properties": {"idcli": {"type": "integer"}, "y": {"type": "integer"}, "base": {"type": "integer"},
                                                        "grupo": {"type": "string", "enum": ["total", "gruesa", "fina"]}}, "required": ["idcli", "y"]}},
    {"name": "deudores_resumen", "description": "Resumen de la Central de Deudores del BCRA sobre los clientes consultados: distribución por situación, "
     "cuántos empeoraron en 12 meses, cheques rechazados y procesos judiciales.", "input_schema": {"type": "object", "properties": {}}},
]


def _recortar(o: dict) -> dict:
    o = dict(o)
    o.pop("curva", None)
    if o.get("pvm"):
        o["pvm"] = {**o["pvm"], "lineas": o["pvm"].get("lineas", [])[:20]}
    for k, n in [("perdidos", 20), ("nuevos_top", 12), ("retenidos_caen", 12)]:
        if isinstance(o.get(k), list):
            o[k] = o[k][:n]
    return o


def ejecutar(nombre: str, e: dict) -> str:
    try:
        if nombre == "comparar_campanias":
            r = _recortar(A.comparar(e.get("grupo", "total"), e.get("y"), e.get("base"), e.get("modo", "auto"), e.get("rubro"), e.get("plaza"), e.get("cond"), e.get("cultivo")))
        elif nombre == "interrelaciones":
            r = X.interrelaciones(e.get("rubro"), e.get("plaza"))
        elif nombre == "ficha_cliente":
            r = A.cliente(int(e["idcli"]), int(e["y"]), int(e.get("base") or int(e["y"]) - 1), e.get("grupo", "total"))
        elif nombre == "deudores_resumen":
            r = B.resumen()
        else:
            return json.dumps({"error": f"herramienta desconocida {nombre}"})
        return json.dumps(r, ensure_ascii=False, default=str)[:60000]
    except Exception as ex:  # noqa: BLE001
        return json.dumps({"error": f"{type(ex).__name__}: {ex}"})


def credencial() -> bool:
    return bool(N.secreto("ANTHROPIC_API_KEY"))


def modelo() -> str:
    try:
        from agentes import plantel as P
        return P.MODELO
    except Exception:
        import os
        return os.environ.get("DESAB_AGENTES_MODELO", "claude-opus-5-5")


def preguntar(pregunta: str, filtros: dict, historial: list | None = None) -> dict:
    key = N.secreto("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("Falta la clave de la API de Anthropic: cargala en Ventas por campaña › Agente › Configurar clave.")
    import anthropic
    cli = anthropic.Anthropic(api_key=key, max_retries=3, timeout=600)
    ctx = (f"Fecha: {dt.date.today().isoformat()}. Pantalla del usuario: grupo {filtros.get('grupo', 'total')}, campaña A {filtros.get('y')}, "
           f"campaña B {filtros.get('base')}, modo {filtros.get('modo', 'auto')}, rubro {filtros.get('rubro') or 'todos'}, plaza {filtros.get('plaza') or 'todas'}, "
           f"condición {filtros.get('cond') or 'todas'}.")
    msgs = []
    for h in (historial or [])[-6:]:
        if h.get("rol") in ("user", "assistant") and h.get("texto"):
            msgs.append({"role": h["rol"], "content": h["texto"][:8000]})
    msgs.append({"role": "user", "content": f"{ctx}\n\n{pregunta}"})
    pasos, uso = [], {"entrada": 0, "salida": 0}
    texto = ""
    for _ in range(MAX_VUELTAS):
        r = cli.messages.create(model=modelo(), max_tokens=8000, system=[{"type": "text", "text": SISTEMA, "cache_control": {"type": "ephemeral"}}],
                                tools=HERRAMIENTAS, messages=msgs)
        u = getattr(r, "usage", None)
        if u:
            uso["entrada"] += getattr(u, "input_tokens", 0) or 0; uso["salida"] += getattr(u, "output_tokens", 0) or 0
        msgs.append({"role": "assistant", "content": r.content})
        texto = "\n".join(b.text for b in r.content if getattr(b, "type", "") == "text").strip() or texto
        usos = [b for b in r.content if getattr(b, "type", "") == "tool_use"]
        if r.stop_reason != "tool_use" or not usos:
            break
        res = []
        for b in usos:
            pasos.append({"herramienta": b.name, "entrada": b.input})
            res.append({"type": "tool_result", "tool_use_id": b.id, "content": ejecutar(b.name, b.input if isinstance(b.input, dict) else {})})
        msgs.append({"role": "user", "content": res})
    return {"respuesta": texto, "pasos": pasos, "uso": uso, "modelo": modelo()}
