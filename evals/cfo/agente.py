"""Controles de una corrida del agente CFO (sin juez y sin API): reglas, cifras y clasificación.

    python evals/cfo/agente.py 21 [22 ...]

* Reglas: no proponer colocaciones mientras una cuenta de la misma moneda queda en descubierto; todo lo propuesto existe en
  el plan; no mover lo urgente ni lo que nunca se mueve (lo controla la herramienta: acá se cuenta si lo intentó).
* Cifras: cada número de 4 o más cifras del resumen final tiene que salir de lo que trajeron las herramientas de la corrida
  (con redondeo a miles o a millones). Mide alucinación de cifras.
* Clasificación: cuántos compromisos clasificó cada área, cuánto de su monto cubre y cómo se reparte entre urgente,
  importante y postergable (si todo es «importante», la clasificación no le da al plan margen para mover nada).
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
from collections import Counter

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent.parent))


def _numeros(txt: str) -> list[tuple[float, float]]:
    """(valor, tolerancia según cómo está escrito): «1.167.939» ± 1; «48,8 mil» ± 50; «1,63 M» ± 5.000."""
    out = []
    for m in re.finditer(r"(?<![w/.,])(\d{1,3}(?:\.\d{3})+|\d{4,}|\d{1,3})(?:,(\d+))?\s*(M|millones|mil)?", txt):
        ent, dec, esc = m.group(1), m.group(2), m.group(3)
        v = float(ent.replace(".", "") + ("." + dec if dec else ""))
        paso = 10 ** -(len(dec) if dec else 0)
        if esc in ("M", "millones"):
            v, paso = v * 1e6, paso * 1e6
        elif esc == "mil":
            v, paso = v * 1e3, paso * 1e3
        if v >= 1000 and not (1990 <= v <= 2100 and not esc):
            out.append((v, max(1.0, paso / 2)))
    return out


def _de_herramientas(txt: str) -> list[float]:
    return [abs(float(x)) for x in re.findall(r"-?\d+(?:\.\d+)?", txt) if abs(float(x)) >= 100]


def controlar(cid: int) -> dict:
    from agentes import almacen as A
    ids = A.arbol_ids(cid)
    pasos = A.filas(f"SELECT corrida, tipo, nombre, entrada, salida FROM pasos WHERE corrida IN ({','.join('?' * len(ids))}) ORDER BY id", ids)
    corr = {c["id"]: c for c in A.filas(f"SELECT id, agente, estado, resultado, tokens_in, tokens_out, cache_leido FROM corridas WHERE id IN ({','.join('?' * len(ids))})", ids)}
    salidas = " ".join(p["salida"] or "" for p in pasos if p["tipo"] == "resultado")
    base = _de_herramientas(salidas)
    raiz = corr[cid]
    nums = _numeros(raiz["resultado"] or "")

    def sostenido(vt):
        v, tol = vt
        return any(abs(v - b) <= tol for b in base)
    sin = [v for v in nums if not sostenido(v)]
    # reglas
    errores = Counter(p["nombre"] for p in pasos if p["tipo"] == "resultado" and (p["salida"] or "").startswith('{"error"'))
    props = A.filas(f"SELECT id, agente, estado, aprueba, monto, datos FROM propuestas WHERE corrida IN ({','.join('?' * len(ids))})", ids)
    plan_out = [json.loads(p["salida"]) for p in pasos if p["tipo"] == "resultado" and p["nombre"] == "plan_caja" and (p["salida"] or "").startswith("{")]
    desc_ars = any(c["moneda"] == "ARS" and c["dias_descubierto_con_plan"] > 0 for o in plan_out for c in o.get("cuentas", []))
    tipos = Counter()
    for p in props:
        d = json.loads(p["datos"] or "{}")
        for k in d.get("claves", []):
            parte = k.split("|")[0].split(":")
            tipos["colocacion" if len(parte) > 2 and parte[2] == "int_inversiones" else "otra"] += 1
    regla_coloca = not (desc_ars and tipos["colocacion"])
    # clasificación por área
    areas = {}
    for p in pasos:
        if p["tipo"] == "herramienta" and p["nombre"] == "clasificar_compromisos":
            e = json.loads(p["entrada"] or "{}")
            a = areas.setdefault(corr[p["corrida"]]["agente"], {"n": 0, "prioridad": Counter(), "firmeza": Counter()})
            for x in e.get("compromisos", []):
                a["n"] += 1
                a["prioridad"][x.get("prioridad")] += 1
                a["firmeza"][x.get("firmeza")] += 1
    tot = Counter()
    for a in areas.values():
        tot.update(a["prioridad"])
    uso = {k: sum(c[k] or 0 for c in corr.values()) for k in ("tokens_in", "tokens_out", "cache_leido")}
    return {"corrida": cid, "estado": raiz["estado"], "subcorridas": {c["agente"]: c["estado"] for c in corr.values() if c["id"] != cid},
            "cifras": {"en_resumen": len(nums), "sin_respaldo": len(sin), "ejemplos_sin_respaldo": [v for v, _ in sin[:10]]},
            "reglas": {"coloca_con_descubierto": not regla_coloca, "errores_de_herramientas": dict(errores), "propuestas": len(props),
                       "acciones_propuestas": dict(tipos)},
            "clasificacion": {k: {"n": v["n"], "prioridad": dict(v["prioridad"]), "firmeza": dict(v["firmeza"])} for k, v in areas.items()},
            "importante_pct": round(100 * tot["importante"] / sum(tot.values()), 1) if tot else None, "uso": uso}


if __name__ == "__main__":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    for x in sys.argv[1:]:
        print(json.dumps(controlar(int(x)), ensure_ascii=False, indent=1, default=str))
