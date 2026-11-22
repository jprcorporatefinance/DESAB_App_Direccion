"""Excelencia y reconversión: los quince artículos ganadores del premio McKinsey de la Harvard Business Review (1980-1994)
llevados a DESAB, cada uno con el inconveniente que plantea, cómo se ve en los números de DESAB, la solución y su efecto en
el EVA. El tablero suma las palancas una sola vez (cada palanca tiene un id; si dos casos la usan, cuenta en el primero).

Línea de base: EVA del último ejercicio de rentabilidad/roic_descompuesto.json. Efecto de cada palanca, como en
«Cinco medidas para crear valor»: EVA = ΔNOPAT − costo incremental del capital × Δcapital (8,75 %).

GET /api/excelencia/datos      línea de base, casos, palancas y cascada del EVA (antes y con la reconversión)
"""
from __future__ import annotations

import json
import pathlib

import nucleo as N

TITULO = "Excelencia y reconversión (casos McKinsey · HBR)"
AQUI = pathlib.Path(__file__).resolve().parent
K_INC = __import__("config").WACC_CON_COSTO   # costo del capital incremental (fuentes con costo; 8,75 % en la propuesta del 09/11, 6,48 % desde el 20/11)


def _j(n):
    return json.loads((AQUI / n).read_text(encoding="utf-8"))


def base():
    R = json.loads((AQUI.parent / "rentabilidad" / "roic_descompuesto.json").read_text(encoding="utf-8"))
    x = R[-1]
    serie = [{"ej": r["ej"], "eva": r["eva"], "eva_rep": r["eva_rep"], "nopat": r["nopat_aj"], "nopat_rep": r["nopat_rep_aj"], "K": r["K"],
              "ventas": r["ventas"], "roic": r["roic"], "wacc": r["wacc"]} for r in R if r["ej"] >= 2011]
    ult6 = [r for r in R if r["ej"] >= x["ej"] - 5]
    nop, rep = sum(r["nopat_aj"] for r in ult6), sum(r["nopat_rep_aj"] for r in ult6)
    return {"ej": x["ej"], "eva": x["eva"], "eva_rep": x["eva_rep"], "roic": x["roic"], "wacc": x["wacc"], "K": x["K"], "ventas": x["ventas"],
            "nopat": x["nopat_aj"], "dias": x["dias"], "serie": serie, "macro_pct_6ej": (nop - rep) / nop if nop else None,
            "nopat_6ej": nop, "nopat_rep_6ej": rep, "k_inc": K_INC}


def datos():
    B = base()
    C = _j("casos.json")
    P = {p["id"]: p for p in _j("palancas.json")}
    vistas, pasos, acc = set(), [{"n": f"EVA EJ{B['ej'] % 100}", "v": B["eva"], "total": True}], B["eva"]
    for p in P.values():
        p["eva"] = p.get("eva", (p.get("dnopat", 0) or 0) - K_INC * (p.get("dk", 0) or 0)) if p.get("estado") != "a medir" else 0.0
    for c in C:
        c["eva_caso"] = 0.0
        for pid in c.get("palancas", []):
            p = P.get(pid)
            if not p or pid in vistas:
                continue
            vistas.add(pid); c["eva_caso"] += p["eva"]
        if c["estado"] != "pendiente" and c["eva_caso"]:
            pasos.append({"n": f"{c['anio']} · {c['corto']}", "v": c["eva_caso"], "nota": c["titulo_es"]})
            acc += c["eva_caso"]
    pasos.append({"n": "EVA con la reconversión", "v": acc, "total": True})
    hechos = [c for c in C if c["estado"] != "pendiente"]
    return N.limpio({"base": B, "casos": C, "palancas": list(P.values()), "cascada": pasos, "eva_final": acc,
                     "avance": {"hechos": len(hechos), "total": len(C)}})


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route

    async def h(r):
        try:
            return N.ok(await run_in_threadpool(datos))
        except Exception as e:
            return N.err(e)
    return [Route("/api/excelencia/datos", h)]
