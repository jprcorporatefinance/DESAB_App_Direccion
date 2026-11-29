"""Sensibilidad en el grafo: cómo se mueve una cifra (Y) cuando se mueve un dato (X), y opcionalmente un segundo dato (Z).

Cada punto es un `fijar` del grafo: se recalcula sólo lo que depende del dato, con las mismas fórmulas, reglas de elección
y restricciones que la cifra oficial. Además del recorrido devuelve:
- la elasticidad en el valor de hoy: (ΔY/Y) ÷ (ΔX/X), por diferencia central;
- los umbrales: en qué valor de X se enciende o se apaga cada restricción;
- para dos datos, la grilla X × Z de la cifra Y (mapa de calor).

  python -X utf8 -m grafo_conocimiento.sensibilidad embi ku
"""
from __future__ import annotations

import math

from .desab import datos_resto
from .mapa import mapa
from .motor import DOMINIOS, Grafo

_META = None


def meta() -> dict:
    """Nombre, unidad, tipo y dominio de cada nodo (los mismos rótulos que el mapa)."""
    global _META
    if _META is None:
        datos, fuentes, *_ = datos_resto()
        m = mapa(list(DOMINIOS), datos, fuentes)
        _META = {n["id"]: {k: n.get(k) for k in ("nombre", "unidad", "tipo", "dominio", "valor")} for n in m["nodos"]}
    return _META


def _grafo():
    datos, fuentes, *_ = datos_resto()
    g = Grafo(dominios=list(DOMINIOS))
    g.cargar(datos, fuentes)
    g.calcular()
    return g, datos


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _rango(x0, desde, hasta, n):
    if desde is None or hasta is None:
        if x0 == 0:
            desde, hasta = (0.0, 1.0) if desde is None and hasta is None else (desde or 0.0, hasta or 1.0)
        else:
            a, b = sorted((x0 * 0.5, x0 * 1.5))
            desde, hasta = (a if desde is None else desde), (b if hasta is None else hasta)
    n = max(5, min(int(n), 41))
    xs = [desde + (hasta - desde) * i / (n - 1) for i in range(n)]
    if x0 is not None and desde <= x0 <= hasta and all(abs(x - x0) > 1e-12 for x in xs):
        xs = sorted(xs + [x0])
    return xs


def opciones(x: str) -> dict:
    """Qué cifras dependen del dato x (las que tiene sentido mirar)."""
    g, datos = _grafo()
    M = meta()
    if x not in datos:
        raise ValueError(f"«{x}» no es un dato del grafo.")
    afect = sorted(n for n in g.descendientes(x) if _num(g.valor.get(n)))
    return {"x": x, "x0": datos[x], "afectados": [{"id": n, **M.get(n, {})} for n in afect]}


def sensibilidad(x: str, ys: list[str], desde=None, hasta=None, n=21, z: str | None = None, z_desde=None, z_hasta=None, nz=11) -> dict:
    g, datos = _grafo()
    M = meta()
    if x not in datos:
        raise ValueError(f"«{x}» no es un dato del grafo.")
    desc = g.descendientes(x)
    ys = [y for y in ys if y in desc and _num(g.valor.get(y))][:4]
    if not ys:
        raise ValueError(f"Ninguna de las cifras pedidas depende de «{x}».")
    x0 = float(datos[x])
    base = {y: g.valor[y] for y in ys}
    xs = _rango(x0, desde, hasta, n)
    serie = {y: [] for y in ys}
    encendidas = []
    for xi in xs:
        r = g.fijar(x, xi)
        for y in ys:
            serie[y].append(g.valor[y] if _num(g.valor.get(y)) else None)
        encendidas.append({q["id"] for q in r["restricciones"] if q["viola"]})
    g.fijar(x, x0)
    nombres_r = {q["id"]: q["nombre"] for q in g.restricciones()}
    hoy = {q["id"] for q in g.restricciones() if q["viola"]}
    # umbrales: dónde cambia el estado de cada restricción a lo largo del recorrido
    umbrales = []
    for i in range(1, len(xs)):
        for rid in encendidas[i] ^ encendidas[i - 1]:
            umbrales.append({"id": rid, "nombre": nombres_r.get(rid, rid), "x": (xs[i] + xs[i - 1]) / 2,
                             "se": "enciende" if rid in encendidas[i] else "apaga", "hoy": rid in hoy})
    # elasticidad en x0
    h = abs(x0) * 0.01 or 0.001
    g.fijar(x, x0 + h)
    up = {y: g.valor[y] for y in ys}
    g.fijar(x, x0 - h)
    dn = {y: g.valor[y] for y in ys}
    g.fijar(x, x0)
    pend = {y: (up[y] - dn[y]) / (2 * h) for y in ys if _num(up[y]) and _num(dn[y])}
    elas = {y: (pend[y] * x0 / base[y]) if y in pend and base[y] not in (0, None) and x0 != 0 else None for y in ys}
    out = {"x": {"id": x, "x0": x0, **M.get(x, {})}, "xs": xs,
           "ys": [{"id": y, "y0": base[y], "valores": serie[y], "pendiente": pend.get(y), "elasticidad": elas[y], **M.get(y, {})} for y in ys],
           "umbrales": umbrales, "traza": g.traza(ys[0])}
    if z:
        if z not in datos or z == x:
            raise ValueError(f"«{z}» no sirve como segundo dato.")
        z0 = float(datos[z])
        zs = _rango(z0, z_desde, z_hasta, nz)
        xg = _rango(x0, desde, hasta, min(n, 21))
        y = ys[0]
        grilla = []
        for zj in zs:
            g.fijar(z, zj)
            fila = []
            for xi in xg:
                g.fijar(x, xi)
                fila.append(g.valor[y] if _num(g.valor.get(y)) else None)
            g.fijar(x, x0)
            grilla.append(fila)
        g.fijar(z, z0)
        out["mapa"] = {"z": {"id": z, "z0": z0, **M.get(z, {})}, "zs": zs, "xs": xg, "y": y, "grilla": grilla}
    return out


if __name__ == "__main__":
    import sys
    import time
    t = time.time()
    r = sensibilidad(sys.argv[1] if len(sys.argv) > 1 else "embi", sys.argv[2:] or ["ku"], z="beta_pais")
    print(round(time.time() - t, 2), "s")
    print([round(v, 4) for v in r["ys"][0]["valores"]], r["ys"][0]["elasticidad"], r["umbrales"][:3])
