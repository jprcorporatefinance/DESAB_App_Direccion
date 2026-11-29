"""Mapa visual del grafo: nodos (datos, fórmulas y elecciones), flechas, capas y estado de verificación.

Lo consume la pantalla #/logic-lm para dibujar el grafo con ECharts. Cada nodo lleva su valor con los datos de DESAB,
la fórmula, la cita del libro y el estado de verificación de la fórmula; cada flecha va de una entrada a la salida.
"""
from __future__ import annotations

import json

from .motor import AQUI, DOMINIOS, Grafo

ESTADO_PRIORIDAD = ["a revisar", "sin ejemplo", "OK en cadena", "OK"]


def _estados(dominio: str) -> dict:
    n = "tabla_verificacion.json" if dominio == "costo_capital" else f"tabla_verificacion_{dominio}.json"
    p = AQUI / "salidas" / n
    if not p.exists():
        return {}
    out = {}
    for f in json.loads(p.read_text(encoding="utf-8"))["filas"]:
        e = f["estado"]
        if e == "paso intermedio":
            e = "OK"
        prev = out.get(f["formula"])
        out[f["formula"]] = e if prev is None else min(prev, e, key=lambda x: ESTADO_PRIORIDAD.index(x) if x in ESTADO_PRIORIDAD else 0)
    return out


def _dominio_de(nombres) -> dict:
    """Nodo → dominio que lo define (el primero que lo produce; los datos, el primero que los nombra)."""
    out = {}
    for n in nombres:
        _, fg = DOMINIOS[n]
        g = json.loads((AQUI / "fichas" / fg).read_text(encoding="utf-8"))
        for a in g["aplicaciones"]:
            out.setdefault(a["id"], n)
        for k in g["nodos_dato"]:
            out.setdefault(k, n)
    return out


def mapa(dominios, datos: dict, fuentes: dict | None = None, fijar: dict | None = None) -> dict:
    g = Grafo(dominios=list(dominios))
    g.cargar(datos, fuentes or {})
    g.calcular()
    base_val = dict(g.valor)
    recalc = set()
    for k, x in (fijar or {}).items():
        if k in g.spec["nodos_dato"] and isinstance(x, (int, float)):
            recalc |= set(g.fijar(k, float(x))["recalculados"]) | {k}
    dom = _dominio_de(dominios)
    est = {}
    for d in dominios:
        est |= {k: v for k, v in _estados(d).items() if k not in est}
    usados = set()
    for a in g.spec["aplicaciones"]:
        usados.add(a["id"]); usados |= g.deps[a["id"]]
    # capa = camino más largo desde un dato
    capa = {}
    for n in g.orden:
        capa[n] = 0 if n not in g.apl else 1 + max((capa.get(d, 0) for d in g.deps[n]), default=0)
    # descendientes (para resaltar qué recalcula un dato)
    nodos, flechas = [], []
    for n in g.orden:
        if n not in usados:
            continue
        v = g.valor.get(n)
        base = {"id": n, "capa": capa[n], "dominio": dom.get(n), "unidad": g.unidad.get(n),
                "valor": v if isinstance(v, (int, float, str)) else None,
                "valor_base": base_val.get(n) if isinstance(base_val.get(n), (int, float, str)) else None, "cambio": n in recalc}
        if n not in g.apl:
            meta = g.spec["nodos_dato"].get(n, {})
            nodos.append(base | {"tipo": "dato", "concepto": meta.get("concepto"), "fuente": g.fuente.get(n) or (fuentes or {}).get(n)})
            continue
        a = g.apl[n]
        if "eleccion" in a:
            r = g.reglas[a["eleccion"]]
            elegido = g.eleccion[a["eleccion"]]
            nodos.append(base | {"tipo": "eleccion", "regla": r["id"], "texto": r["texto"], "fuente": r.get("fuente"), "elegido": elegido,
                                 "opciones": a["opciones"]})
            for var, origen in a["opciones"].items():
                flechas.append({"de": origen, "a": n, "var": var, "activa": var == elegido})
        else:
            f = g.F[a["formula"]]
            nodos.append(base | {"tipo": "formula", "formula": f.id, "nombre": f.ficha.get("nombre"), "autor": f.ficha.get("autor"),
                                 "expresion": f.texto(), "cita": f.ficha.get("cita", []), "estado": est.get(f.id, "sin ejemplo"),
                                 "extra": g.extra.get(n) or None})
            for var, origen in a["enlaces"].items():
                flechas.append({"de": origen, "a": n, "var": var, "activa": True})
    # restricciones violadas, por nodo
    viol = {}
    for r in g.restricciones():
        if r["viola"]:
            for k in r.get("valores", {}):
                viol.setdefault(k, []).append(r["nombre"])
    for x in nodos:
        if x["id"] in viol:
            x["avisos"] = viol[x["id"]]
    return {"nodos": nodos, "flechas": flechas, "capas": max(capa.values()) if capa else 0, "dominios": list(dominios),
            "conteo": {"datos": sum(1 for x in nodos if x["tipo"] == "dato"), "formulas": sum(1 for x in nodos if x["tipo"] == "formula"),
                       "elecciones": sum(1 for x in nodos if x["tipo"] == "eleccion"), "flechas": len(flechas)}}


def mapa_desab(fijar: dict | None = None) -> dict:
    from .desab import datos_resto
    datos, fuentes, *_ = datos_resto()
    return mapa(list(DOMINIOS), datos, fuentes, fijar)


if __name__ == "__main__":
    m = mapa_desab()
    print(m["conteo"], m["capas"])
