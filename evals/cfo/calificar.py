"""Califica las fotos del plan de caja contra lo que pasó (sin juez y sin API): lo proyectado el día de la foto contra lo
real del mayor en los días que ya pasaron.

    python evals/cfo/calificar.py [--salida evals/cfo/calificacion.md]

Mide, por foto:
* Saldo por cuenta: error absoluto medio del saldo proyectado sin el plan contra el real (USD), por cuenta y consolidado en
  pesos, y como % del saldo consolidado (el objetivo del manual para el planificador es ± 10 %).
* Descubierto: días-cuenta que la proyección dijo en descubierto contra los que lo estuvieron (matriz de confusión).
* Por concepto: lo proyectado contra lo real sumando los días con dato (todas las cuentas). Los terceros no se comparan uno
  por uno: lo proyectado lleva el nombre de la partida de la foto o «al ritmo real» y lo real, el del comprobante.
* Compromisos clasificados por las áreas: si el concepto tuvo movimiento real ese día o ± 3 días (firme/estimado,
  urgente/importante/postergable).
Hay que releer lo real antes (Actualizar o «Releer lo real» en el cash flow directo).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
sys.path.insert(0, str(RAIZ))
FOTOS = AQUI / "fotos"
GRANDE = 20000.0
TOL = 500.0


def _real(desde: str, hasta: str):
    from tesoreria import directo as D
    h = dt.date.fromisoformat(hasta)
    base = D.periodo(desde, hasta, h + dt.timedelta(days=1), "consolidado", True, crudo=True)
    nom = base["nom"]
    flujos = {}
    for e, t in base["todo"].items():
        for c, d in t["conceptos"].items():
            for sub, v in d["subs"].items():
                n = D.nombre_sub(sub, nom).strip().lower()
                for i, x in enumerate(v):
                    if abs(x) >= 0.5:
                        k = (c, n, base["fechas"][i])
                        flujos[k] = flujos.get(k, 0.0) + x
    return base, flujos, nom


def calificar_foto(f: dict, hasta_real: str) -> dict | None:
    from tesoreria import directo as D
    dias = [x for x in f["fechas"] if x <= hasta_real]
    if not dias:
        return None
    base, real_fl, nom = _real(dias[0], dias[-1])
    idx = {x: i for i, x in enumerate(f["fechas"])}
    filas, conf = [], {"vp": 0, "fp": 0, "fn": 0, "vn": 0}
    cons_p = [0.0] * len(dias)
    cons_r = [0.0] * len(dias)
    for c in f["cuentas"]:
        r = base["todo"].get(c["id"])
        if not r:
            continue
        p = [c["antes"][idx[x]] for x in dias]
        rr = r["saldo"][:len(dias)]
        if c["moneda"] == "ARS":
            cons_p = [a + b for a, b in zip(cons_p, p)]
            cons_r = [a + b for a, b in zip(cons_r, rr)]
        err = [abs(a - b) for a, b in zip(p, rr)]
        for a, b in zip(p, rr):
            conf[("v" if (a < -TOL) == (b < -TOL) else "f") + ("p" if a < -TOL else "n")] += 1
        if max(max(abs(x) for x in p), max(abs(x) for x in rr)) > 1000:
            filas.append({"cuenta": c["nombre"], "mae": sum(err) / len(err), "ultimo_proy": p[-1], "ultimo_real": rr[-1]})
    err_cons = [abs(a - b) for a, b in zip(cons_p, cons_r)]
    # partidas grandes: ¿pasaron?
    partidas = []
    for k, x in f["flujos"].items():
        c, sub, fe = k.split("|", 2)
        if fe > hasta_real or abs(x) < GRANDE or c in ("int_movimientos", "int_inversiones", "dep_bancos") or c.startswith("acr_"):
            continue
        n = D.nombre_sub(sub, nom).strip().lower()
        if not f["clasificacion"].get(k):
            continue
        porc = lambda d0: sum(v for (cc, _, ff), v in real_fl.items() if cc == c and ff == d0)  # noqa: E731
        mismo = porc(fe)
        cerca = sum(porc((dt.date.fromisoformat(fe) + dt.timedelta(days=d)).isoformat()) for d in range(-3, 4))
        estado = "ese día" if abs(mismo) >= 0.5 * abs(x) else "± 3 días" if abs(cerca) >= 0.5 * abs(x) else "no pasó"
        cl = f["clasificacion"].get(k) or {}
        partidas.append({"concepto": c, "cuenta": n[:40], "fecha": fe, "proyectado": x, "real_dia": mismo, "real_7d": cerca, "estado": estado,
                         "firmeza": cl.get("firmeza"), "prioridad": cl.get("prioridad")})
    proy_c, real_c = {}, {}
    for k, x in f["flujos"].items():
        c, _, fe = k.split("|", 2)
        if fe <= dias[-1]:
            proy_c[c] = proy_c.get(c, 0.0) + x
    for (c, _, fe), x in real_fl.items():
        real_c[c] = real_c.get(c, 0.0) + x
    conceptos = sorted(({"concepto": c, "proyectado": proy_c.get(c, 0.0), "real": real_c.get(c, 0.0)} for c in set(proy_c) | set(real_c)),
                       key=lambda z: -abs(z["proyectado"] - z["real"]))
    return {"hoy": f["hoy"], "dias": dias, "cuentas": sorted(filas, key=lambda z: -z["mae"]), "descubierto": conf, "conceptos": conceptos,
            "consolidado": {"mae": sum(err_cons) / len(err_cons), "saldo_real_medio": sum(cons_r) / len(cons_r),
                            "por_dia": [{"fecha": d, "proy": a, "real": b} for d, a, b in zip(dias, cons_p, cons_r)]},
            "partidas": partidas}


def informe(rs: list[dict]) -> str:
    m = lambda v: f"{v:,.0f}".replace(",", ".")  # noqa: E731
    L = ["# Calificación del plan de caja contra lo que pasó", ""]
    for r in rs:
        c = r["consolidado"]
        pct = c["mae"] / abs(c["saldo_real_medio"]) * 100 if c["saldo_real_medio"] else float("nan")
        L += [f"## Foto del {r['hoy']} · {len(r['dias'])} días con dato real ({r['dias'][0]} a {r['dias'][-1]})", "",
              f"**Saldo consolidado en pesos**: error medio {m(c['mae'])} USD, {pct:.1f} % del saldo real medio ({m(c['saldo_real_medio'])} USD). Objetivo: ± 10 %.", "",
              "| Día | Proyectado | Real | Diferencia |", "|---|---:|---:|---:|"]
        L += [f"| {d['fecha']} | {m(d['proy'])} | {m(d['real'])} | {m(d['real'] - d['proy'])} |" for d in c["por_dia"]]
        d = r["descubierto"]
        L += ["", f"**Descubierto (días-cuenta, más de {m(TOL)} USD)**: anticipado y pasó {d['vp']}, anticipado y no pasó {d['fp']}, "
              f"no anticipado y pasó {d['fn']}, ni uno ni otro {d['vn']}.", "", "**Cuentas con más error** (error medio del saldo, USD):", "",
              "| Cuenta | Error medio | Último proyectado | Último real |", "|---|---:|---:|---:|"]
        L += [f"| {x['cuenta']} | {m(x['mae'])} | {m(x['ultimo_proy'])} | {m(x['ultimo_real'])} |" for x in r["cuentas"][:10]]
        L += ["", "**Por concepto** (suma de los días con dato, todas las cuentas; ordenado por la diferencia):", "",
              "| Concepto | Proyectado | Real | Diferencia |", "|---|---:|---:|---:|"]
        L += [f"| {x['concepto']} | {m(x['proyectado'])} | {m(x['real'])} | {m(x['real'] - x['proyectado'])} |" for x in r["conceptos"] if abs(x["proyectado"]) + abs(x["real"]) > 1000]
        P = [p for p in r["partidas"] if p["prioridad"]]
        if P:
            from collections import Counter
            cnt = Counter(p["estado"] for p in P)
            L += ["", f"**Compromisos clasificados con dato real** ({len(P)}): " + ", ".join(f"{k}: {v}" for k, v in cnt.most_common()) + ".", ""]
            cl = [p for p in P if p["prioridad"]]
            if cl:
                L += ["Por clasificación de las áreas:", ""] + [f"- {k}: " + ", ".join(f"{e} {n}" for e, n in Counter(p["estado"] for p in cl if (p["firmeza"], p["prioridad"]) == k).items())
                                                               for k in sorted({(p["firmeza"], p["prioridad"]) for p in cl})]
            L += ["", "| Concepto | Cuenta | Día | Proyectado | Real ese día | Real ± 3 días | Pasó |", "|---|---|---|---:|---:|---:|---|"]
            L += [f"| {p['concepto']} | {p['cuenta']} | {p['fecha']} | {m(p['proyectado'])} | {m(p['real_dia'])} | {m(p['real_7d'])} | {p['estado']} |"
                  for p in sorted(P, key=lambda z: -abs(z["proyectado"]))[:25]]
        L += [""]
    return "\n".join(L)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(AQUI / "calificacion.md"))
    a = ap.parse_args()
    from tesoreria import directo as D
    hasta = D.estado()["hasta"]
    rs = []
    for p in sorted(FOTOS.glob("*.json")):
        f = json.loads(p.read_text(encoding="utf-8"))
        r = calificar_foto(f, hasta)
        if r:
            rs.append(r)
    pathlib.Path(a.salida).write_text(informe(rs), encoding="utf-8")
    (AQUI / "calificacion.json").write_text(json.dumps(rs, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"{len(rs)} fotos calificadas (real hasta {hasta}): {a.salida}")
