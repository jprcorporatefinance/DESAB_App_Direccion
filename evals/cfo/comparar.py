"""Compara corridas del agente CFO entre sí (variación con los mismos datos), sin API.

    python evals/cfo/comparar.py 21 31 38

* Clasificación: para cada compromiso que clasificaron dos corridas (mismo concepto, cuenta y día), si coinciden la prioridad
  y la firmeza; y el reparto de cada corrida.
* Propuesta: cuántas acciones y de qué tipo, el monto y cuántas acciones comparten las corridas.
* Cifras sin respaldo y uso de tokens (agente.py).
"""
from __future__ import annotations

import itertools
import json
import pathlib
import sys
from collections import Counter

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent.parent))
sys.path.insert(0, str(AQUI))


def clasificaciones(cid: int) -> dict:
    from agentes import almacen as A
    ids = A.arbol_ids(cid)
    out = {}
    for p in A.filas(f"SELECT corrida, entrada FROM pasos WHERE tipo='herramienta' AND nombre='clasificar_compromisos' AND corrida IN ({','.join('?' * len(ids))}) ORDER BY id", ids):
        for x in json.loads(p["entrada"] or "{}").get("compromisos", []):
            out[f"{x.get('concepto')}|{x.get('cuenta')}|{x.get('fecha')}"] = (x.get("prioridad"), x.get("firmeza"))
    return out


def acciones(cid: int) -> list[str]:
    from agentes import almacen as A
    ids = A.arbol_ids(cid)
    out = []
    for p in A.filas(f"SELECT datos FROM propuestas WHERE corrida IN ({','.join('?' * len(ids))})", ids):
        out += json.loads(p["datos"] or "{}").get("claves", [])
    return out


def main(cids: list[int]):
    import agente as G
    C = {c: clasificaciones(c) for c in cids}
    Ac = {c: set(acciones(c)) for c in cids}
    L = ["# Variación del agente CFO entre corridas", ""]
    L += ["| Corrida | Clasificados | Urgente | Importante | Postergable | Firme | Acciones propuestas | Cifras sin respaldo | Tokens entrada / salida |",
          "|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for c in cids:
        g = G.controlar(c)
        pr = Counter(v[0] for v in C[c].values())
        fi = Counter(v[1] for v in C[c].values())
        L.append(f"| {c} | {len(C[c])} | {pr['urgente']} | {pr['importante']} | {pr['postergable']} | {fi['firme']} | {len(Ac[c])} | "
                 f"{g['cifras']['sin_respaldo']} de {g['cifras']['en_resumen']} | {g['uso']['tokens_in']:,} / {g['uso']['tokens_out']:,} |")
    L += ["", "| Par | Compromisos en común | Misma prioridad | Misma firmeza | Acciones en común |", "|---|---:|---:|---:|---:|"]
    for a, b in itertools.combinations(cids, 2):
        com = set(C[a]) & set(C[b])
        mp = sum(1 for k in com if C[a][k][0] == C[b][k][0])
        mf = sum(1 for k in com if C[a][k][1] == C[b][k][1])
        u = Ac[a] | Ac[b]
        L.append(f"| {a}–{b} | {len(com)} | {mp} ({100 * mp / len(com):.0f} %) | {mf} ({100 * mf / len(com):.0f} %) | "
                 f"{len(Ac[a] & Ac[b])} de {len(u)} |" if com else f"| {a}–{b} | 0 | – | – | {len(Ac[a] & Ac[b])} de {len(u)} |")
    txt = "\n".join(L) + "\n"
    (AQUI / "variacion.md").write_text(txt, encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    main([int(x) for x in sys.argv[1:]])
