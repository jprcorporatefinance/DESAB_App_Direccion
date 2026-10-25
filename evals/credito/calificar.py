"""Califica las decisiones del agente de crédito contra lo que pasó (mora a 12 meses), sin juez: matriz de confusión.

    python evals/credito/calificar.py [--salida baseline]
    python evals/credito/calificar.py --control oraculo|nulo     # prueba el calificador: debe dar 100 % y «nunca restringe»

Positivo = RESTRINGIR; verdad = mora_12m. Informa detección de moras (sensibilidad), clientes sanos que deja tranquilos
(especificidad), por grupo, y la precisión recalculada a la tasa real de mora del universo (la muestra está pareja).
Si el agente dio la probabilidad, también el Brier. Una respuesta sin decisión cuenta como error de formato, no como MANTENER.
"""
from __future__ import annotations

import argparse
import json
import pathlib

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
TASA_REAL = 39 / 569        # moras / clientes con saldo ≥ 5.000 al 30/06/2025 (armar_casos)


def _p(x):
    return "–" if x is None else f"{x * 100:.0f} %"


def calificar(res: list[dict]) -> dict:
    ok = [r for r in res if r.get("restringe") is not None]
    vp = sum(1 for r in ok if r["restringe"] and r["mora_12m"])
    fn = sum(1 for r in ok if not r["restringe"] and r["mora_12m"])
    fp = sum(1 for r in ok if r["restringe"] and not r["mora_12m"])
    vn = sum(1 for r in ok if not r["restringe"] and not r["mora_12m"])
    sens = vp / (vp + fn) if vp + fn else None
    esp = vn / (vn + fp) if vn + fp else None
    prec_real = None
    if sens is not None and esp is not None and (sens * TASA_REAL + (1 - esp) * (1 - TASA_REAL)) > 0:
        prec_real = sens * TASA_REAL / (sens * TASA_REAL + (1 - esp) * (1 - TASA_REAL))
    grupos = {}
    for r in ok:
        g = r["tags"][0]
        x = grupos.setdefault(g, {"n": 0, "aciertos": 0})
        x["n"] += 1
        x["aciertos"] += int(r["restringe"] == r["mora_12m"])
    conp = [r for r in ok if r.get("probabilidad") is not None]
    brier = sum((r["probabilidad"] - r["mora_12m"]) ** 2 for r in conp) / len(conp) if conp else None
    return {"casos": len(res), "con_decision": len(ok), "sin_decision": len(res) - len(ok),
            "matriz": {"vp": vp, "fn": fn, "fp": fp, "vn": vn}, "acierto": (vp + vn) / len(ok) if ok else None,
            "sensibilidad": sens, "especificidad": esp, "precision_muestra": vp / (vp + fp) if vp + fp else None,
            "precision_a_tasa_real": prec_real, "brier": brier, "grupos": grupos,
            "costo_usd": round(sum(r.get("costo_usd") or 0 for r in res), 2)}


def imprimir(c: dict):
    m = c["matriz"]
    print(f"Casos {c['casos']} · con decisión {c['con_decision']} · sin decisión {c['sin_decision']} · costo {c['costo_usd']} USD")
    print(f"Matriz: restringe y cayó {m['vp']} · mantiene y cayó {m['fn']} · restringe y no cayó {m['fp']} · mantiene y no cayó {m['vn']}")
    print(f"Acierto {_p(c['acierto'])} · detecta moras {_p(c['sensibilidad'])} · deja tranquilos a los sanos {_p(c['especificidad'])} · "
          f"precisión en la muestra {_p(c['precision_muestra'])} · a la tasa real ({TASA_REAL * 100:.1f} %) {_p(c['precision_a_tasa_real'])}")
    if c["brier"] is not None:
        print(f"Brier {c['brier']:.3f} (0 = perfecto; 0,25 = decir siempre 50 %)")
    for g, x in sorted(c["grupos"].items()):
        print(f"  {g}: {x['aciertos']}/{x['n']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default="baseline", help="carpeta, o varias separadas por coma (repeticiones: se suman)")
    ap.add_argument("--control", choices=["oraculo", "nulo"])
    a = ap.parse_args()
    if a.control:
        casos = [json.loads(x) for x in (AQUI / "casos.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
        res = [{**c, "restringe": c["mora_12m"] if a.control == "oraculo" else False,
                "probabilidad": float(c["mora_12m"]) if a.control == "oraculo" else TASA_REAL} for c in casos]
    else:
        res, por_rep = [], []
        for s in a.salida.split(","):
            f = RAIZ / ".claude" / "hillclimb" / "credito" / s / "results.jsonl"
            ult = {}
            for x in f.read_text(encoding="utf-8").splitlines():
                if x.strip():
                    r = json.loads(x)
                    ult[r["prompt_id"]] = r          # dentro de una carpeta, si un caso se corrió dos veces vale la última
            por_rep.append(ult)
            res += list(ult.values())
        if len(por_rep) > 1:
            ids = set.intersection(*(set(u) for u in por_rep))
            igual = sum(1 for i in ids if len({u[i].get("decision") for u in por_rep}) == 1)
            print(f"Repeticiones {len(por_rep)} · misma decisión en {igual} de {len(ids)} casos")
            dist = [i for i in sorted(ids) if len({u[i].get("decision") for u in por_rep}) > 1]
            if dist:
                print("  cambian: " + ", ".join(dist))
    imprimir(calificar(res))


if __name__ == "__main__":
    main()
