"""Corre el agente CFO varias veces con los mismos datos para medir cuánto varía (usa la API de Claude).

    python evals/cfo/variacion.py 2

Cada corrida arranca sin clasificación previa (si no, la segunda ve lo que marcó la primera). Al final se deja la
clasificación que había y las propuestas de estas corridas salen de la bandeja con estado «medición» (no se aprueban).
Guarda en evals/cfo/corridas/ la clasificación y los controles de cada corrida (agente.py).
"""
from __future__ import annotations

import json
import pathlib
import sys

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent.parent))
sys.path.insert(0, str(AQUI))


def main(n: int):
    import agente as G
    from agentes import almacen as A, motor as M, plantel as P
    from tesoreria import directo as D
    salida = AQUI / "corridas"
    salida.mkdir(exist_ok=True)
    original = D._tabla("cfo_clasificacion") or {}
    hechas = []
    try:
        for _ in range(n):
            D._tabla("cfo_clasificacion", {})
            cid = A.nueva_corrida("dir_ayf", "Agente CFO: posición de caja a 4 semanas (medición de variación)", "medicion", None, P.plantel()["dir_ayf"]["modelo"])
            M.correr_cfo("medicion", cid)
            ids = A.arbol_ids(cid)
            for p in A.filas(f"SELECT id FROM propuestas WHERE corrida IN ({','.join('?' * len(ids))})", ids):
                A.actualizar_propuesta(p["id"], estado="medición", pendiente_de=None)
            r = G.controlar(cid)
            r["clasificacion_cargada"] = D._tabla("cfo_clasificacion") or {}
            r["resultado"] = A.filas("SELECT resultado FROM corridas WHERE id=?", (cid,))[0]["resultado"]
            r["propuestas"] = A.filas(f"SELECT id, titulo, monto, concepto, datos FROM propuestas WHERE corrida IN ({','.join('?' * len(ids))})", ids)
            (salida / f"{cid}.json").write_text(json.dumps(r, ensure_ascii=False, default=str), encoding="utf-8")
            hechas.append(cid)
            print("corrida", cid, r["estado"], "cifras sin respaldo", r["cifras"]["sin_respaldo"], "importante", r["importante_pct"], flush=True)
    finally:
        D._tabla("cfo_clasificacion", original)
    print("listo", hechas)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2)
