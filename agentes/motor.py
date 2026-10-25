"""Motor de los agentes: bucle de herramientas con la API de Claude (SDK oficial de Python), delegación en los
subordinados y registro de cada paso.

- La instrucción del agente (puesto, procedimientos, escala y gobierno) es estable y va en caché.
- El historial se arma sólo agregando: cada respuesta del modelo se devuelve completa en el turno siguiente.
- Delegar abre la corrida del subordinado (hija de la actual) y devuelve su resumen; como máximo tres niveles.
- Si el modelo declina un pedido, el servidor lo reintenta con su modelo de respaldo (fallbacks «default»).
"""
from __future__ import annotations

import datetime as dt
import json
import threading

import nucleo as N

from . import almacen as A
from . import herramientas as H
from . import plantel as P

MAX_VUELTAS = 24
MAX_PROFUNDIDAD = 3
_hilos: dict[int, threading.Thread] = {}


def credencial() -> str | None:
    return N.secreto("ANTHROPIC_API_KEY")


def _cliente():
    import anthropic
    return anthropic.Anthropic(api_key=credencial(), max_retries=3, timeout=600)


def _texto(contenido) -> str:
    return "\n".join(getattr(b, "text", "") for b in contenido if getattr(b, "type", "") == "text").strip()


def correr(aid: str, tarea: str, usuario: str, padre: int | None = None, profundidad: int = 0, cliente=None, cid: int | None = None) -> dict:
    """Corre un agente hasta que termina. → {"corrida", "estado", "resultado", "propuestas"}."""
    doa = __import__("organizacion").doa()
    plan = P.plantel(doa)
    a = plan[aid]
    cid = cid or A.nueva_corrida(aid, tarea, usuario, padre, a["modelo"])
    cliente = cliente or _cliente()

    def delegar(sub: str, t: str) -> dict:
        if profundidad + 1 >= MAX_PROFUNDIDAD:
            return {"error": "Se alcanzó la profundidad máxima de delegación."}
        r = correr(sub, t, usuario, cid, profundidad + 1, cliente)
        return {"agente": sub, "estado": r["estado"], "resumen": r["resultado"], "propuestas": r["propuestas"]}

    ctx = {"agente": a, "plantel": plan, "doa": doa, "corrida": cid, "usuario": usuario, "delegar": delegar}
    herramientas = H.esquemas(a, plan, doa)
    sistema = [{"type": "text", "text": a["sistema"], "cache_control": {"type": "ephemeral"}}]
    hoy = dt.date.today().isoformat()
    mensajes = [{"role": "user", "content": f"Fecha: {hoy}. Te lo encarga: {'tu jefe (agente)' if padre else 'una persona de DESAB'}.\n\nTarea: {tarea}"}]
    A.paso(cid, "tarea", aid, tarea)
    try:
        for _ in range(MAX_VUELTAS):
            r = cliente.beta.messages.create(
                model=a["modelo"], max_tokens=16000, system=sistema, tools=herramientas, messages=mensajes,
                betas=["server-side-fallback-2026-07-01"],
                extra_body={"output_config": {"effort": a["esfuerzo"]}, "fallbacks": "default"})
            A.sumar_uso(cid, getattr(r, "usage", None))
            mensajes.append({"role": "assistant", "content": r.content})
            txt = _texto(r.content)
            if txt:
                A.paso(cid, "texto", "", None, txt)
            if r.stop_reason == "refusal":
                det = getattr(r, "stop_details", None)
                A.cerrar_corrida(cid, "declinada", txt, f"El modelo declinó el pedido ({getattr(det, 'category', '') or 'sin categoría'}).")
                break
            if r.stop_reason == "pause_turn":
                continue
            usos = [b for b in r.content if getattr(b, "type", "") == "tool_use"]
            if r.stop_reason != "tool_use" or not usos:
                A.cerrar_corrida(cid, "truncada" if r.stop_reason == "max_tokens" else "terminada", txt)
                break
            resultados = []
            for b in usos:
                entrada = b.input if isinstance(b.input, dict) else json.loads(b.input or "{}")
                A.paso(cid, "herramienta", b.name, entrada)
                salida, error = H.ejecutar(ctx, b.name, entrada)
                A.paso(cid, "resultado", b.name, None, salida)
                resultados.append({"type": "tool_result", "tool_use_id": b.id, "content": salida, **({"is_error": True} if error else {})})
            mensajes.append({"role": "user", "content": resultados})     # todos los resultados juntos, en un solo mensaje
        else:
            A.cerrar_corrida(cid, "truncada", "", f"Se alcanzó el máximo de {MAX_VUELTAS} vueltas.")
    except Exception as e:
        A.paso(cid, "error", type(e).__name__, None, str(e))
        A.cerrar_corrida(cid, "error", "", f"{type(e).__name__}: {e}")
    c = A.filas("SELECT estado, resultado FROM corridas WHERE id=?", (cid,))[0]
    props = A.filas("SELECT id, titulo, estado, aprueba FROM propuestas WHERE corrida=?", (cid,))
    return {"corrida": cid, "estado": c["estado"], "resultado": c["resultado"], "propuestas": props}


def completar_pendientes(plan: dict | None = None):
    """Propuestas en dictamen anteriores a la columna «pendiente_de»: les toca el jefe del último que dictaminó (o del que propuso)."""
    filas = A.filas("SELECT id, agente, dictamenes FROM propuestas WHERE estado='en dictamen' AND pendiente_de IS NULL "
                    "AND (dictamenes IS NULL OR dictamenes='[]' OR dictamenes NOT LIKE '%\"recomendar_aprobar\"%')")
    if not filas:
        return
    plan = plan or P.plantel()
    for p in filas:
        d = json.loads(p["dictamenes"] or "[]")
        ult = d[-1]["agente"] if d else p["agente"]
        jefe = (plan.get(ult) or {}).get("jefe")
        if jefe:
            A.actualizar_propuesta(p["id"], pendiente_de=jefe)


def escalar(usuario: str, raiz: int | None = None, rondas: int = 4) -> list[int]:
    """Encarga a cada jefe las propuestas que esperan su dictamen («pendiente_de»). Si raiz, sólo las que salieron de esa
    tarea, y las corridas nuevas cuelgan de ella. Repite mientras alguien eleve (como máximo «rondas» veces)."""
    plan, hechas = P.plantel(), []
    completar_pendientes(plan)
    for _ in range(rondas):
        pend = A.filas("SELECT id, corrida, pendiente_de FROM propuestas WHERE estado='en dictamen' AND pendiente_de IS NOT NULL")
        if raiz is not None:
            ids = set(A.arbol_ids(raiz))
            pend = [p for p in pend if p["corrida"] in ids]
        por_jefe: dict[str, list[int]] = {}
        for p in pend:
            if p["pendiente_de"] in plan:
                por_jefe.setdefault(p["pendiente_de"], []).append(p["id"])
        if not por_jefe:
            break
        for jefe, ids_p in por_jefe.items():
            t = (f"Te elevaron para dictaminar las propuestas {', '.join(map(str, ids_p))}. Revisá cada una con las herramientas "
                 "(fundamento, cifras y escala) y dictaminala: recomendá aprobar si está en tu escala y la compartís, elevala con tu opinión si no, "
                 "o rechazala con el motivo.")
            r = correr(jefe, t, usuario, padre=raiz, profundidad=1 if raiz else 0)
            hechas.append(r["corrida"])
            for pid in ids_p:                                          # si no la tocó, no se le vuelve a encargar en esta tanda
                if A.filas("SELECT pendiente_de FROM propuestas WHERE id=?", (pid,))[0]["pendiente_de"] == jefe:
                    A.actualizar_propuesta(pid, pendiente_de=None)
    return hechas


def lanzar_escalamiento(usuario: str) -> bool:
    """Corre en segundo plano el escalamiento de todo lo pendiente (botón de la bandeja)."""
    threading.Thread(target=escalar, args=(usuario,), daemon=True, name="agentes-escalar").start()
    return True


def lanzar(aid: str, tarea: str, usuario: str) -> int:
    """Arranca la corrida en un hilo y devuelve su número; la vista la sigue con /api/agentes/corrida/{id}."""
    a = P.plantel()[aid]
    cid = A.nueva_corrida(aid, tarea, usuario, None, a["modelo"])

    def run():
        try:
            correr(aid, tarea, usuario, cid=cid)
            escalar(usuario, raiz=cid)                    # lo que quedó elevado sigue al jefe sin esperar a nadie
        except Exception as e:                     # correr ya registra sus errores; esto cubre lo que falle antes del bucle
            A.cerrar_corrida(cid, "error", "", f"{type(e).__name__}: {e}")

    t = threading.Thread(target=run, daemon=True, name=f"agente-{aid}-{cid}")
    t.start()
    _hilos[cid] = t
    return cid
