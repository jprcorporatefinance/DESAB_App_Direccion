"""Tesorería · contraste de una estimación congelada contra lo real.

    python -m tesoreria.contraste est_20261107_nov [--hasta 2026-11-30]

Lee `datos/tesoreria_estimaciones/<id>.json` y la historia real de caja del SQLite del módulo (caja_hist_fam, que se
recarga con cada foto, y directo_valores para los endosos). Muestra por semana y por concepto: estimado, real y error.
Además, por proveedor: lo proyectado para el período contra lo pagado (banco + endosos), lo que pone a prueba H1, H2 y H4
del registro (tesoreria/APRENDIZAJE.md).

Antes de correrlo hay que sacar una foto nueva con VPN (Tesorería › Actualizar). Si no, la historia termina el día de la
foto vieja.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import pathlib
import sqlite3

RAIZ = pathlib.Path(__file__).resolve().parent.parent
DIR = RAIZ / "datos" / "tesoreria_estimaciones"
FAM = {"cobranza_clientes": ["CLI"], "cheques_cartera": ["VAL"], "proveedores": ["PRO"], "cheques_propios": ["CPR"],
       "impuestos": ["FIS"], "sueldos": ["SUE"], "gastos_operativos": ["GAS"], "deuda_financiera": ["FIN"],
       "otros": ["OTR", "VTA"]}


def _semana(f: str) -> str:
    d = dt.date.fromisoformat(f)
    return (d - dt.timedelta(days=d.weekday())).isoformat()


def contrastar(eid: str, hasta: str | None = None) -> dict:
    est = json.loads((DIR / f"{eid}.json").read_text(encoding="utf-8"))
    desde = est["foto"]
    db = sqlite3.connect(f"file:{RAIZ / 'datos' / 'tesoreria.sqlite'}?mode=ro", uri=True)
    hasta = hasta or db.execute("SELECT MAX(fecha) FROM caja_hist_fam").fetchone()[0]
    if hasta <= desde:
        raise SystemExit(f"La historia real llega hasta {hasta}: no hay días después de la foto {desde}. Sacá una foto nueva.")
    # estimado
    e = collections.defaultdict(collections.Counter)
    for d in est["dias"]:
        if desde <= d["fecha"] <= hasta:
            for k, v in d["conceptos_usd"].items():
                e[_semana(d["fecha"])][k if k in FAM else "otros"] += v
    # real
    inv = {f: k for k, fs in FAM.items() for f in fs}
    r = collections.defaultdict(collections.Counter)
    for f, fam, usd in db.execute("SELECT fecha,fam,neto_usd FROM caja_hist_fam WHERE fecha>=? AND fecha<=?", (desde, hasta)):
        if fam in inv:
            r[_semana(f)][inv[fam]] += usd or 0.0
    endosos = collections.Counter()
    for f, prv, usd in db.execute("SELECT fecha,prv,usd FROM directo_valores WHERE ev='end' AND fecha>=? AND fecha<=?",
                                  (desde, hasta)):
        r[_semana(f)]["cheques_cartera"] += usd or 0.0     # el endoso es un cheque que «entró»...
        r[_semana(f)]["proveedores"] -= usd or 0.0         # ...y salió a un proveedor
        endosos[str(prv)] += usd or 0.0
    filas, tot_e, tot_r = [], collections.Counter(), collections.Counter()
    for s in sorted(set(e) | set(r)):
        tot_e.update(e[s]); tot_r.update(r[s])
        filas.append({"semana": s, "estimado": dict(e[s]), "real": dict(r[s]),
                      "neto_est": sum(e[s].values()), "neto_real": sum(r[s].values())})
    # por proveedor (H1/H2/H4)
    pag = collections.Counter(endosos)
    for sub, usd in db.execute("SELECT sub,SUM(usd) FROM directo_real3 WHERE fam='PRO' AND fecha>=? AND fecha<=? GROUP BY sub",
                               (desde, hasta)):
        if sub and sub[0] == "P":
            pag[sub[1:]] += -(usd or 0.0)
    prov = []
    for k, v in est["proveedores"].items():
        prov.append({"id": k, "nombre": v["nombre"], "proyectado": -v["proyectado_nov_usd"], "a_revisar": -v["a_revisar_usd"],
                     "pagado": pag.get(k, 0.0)})
    prov.sort(key=lambda x: -(abs(x["proyectado"]) + abs(x["a_revisar"])))
    return {"id": eid, "desde": desde, "hasta": hasta, "semanas": filas, "total_est": dict(tot_e), "total_real": dict(tot_r),
            "proveedores": prov}


def _imprimir(c: dict):
    M = lambda x: f"{x / 1e6:7.2f}"
    ks = ["cobranza_clientes", "cheques_cartera", "proveedores", "cheques_propios", "impuestos", "sueldos",
          "gastos_operativos", "deuda_financiera", "otros"]
    print(f"Contraste {c['id']} · real del {c['desde']} al {c['hasta']} (M USD; estimado / real / error)")
    for s in c["semanas"]:
        print(f"\nSemana del {s['semana']}: neto {M(s['neto_est'])} / {M(s['neto_real'])} / {M(s['neto_real'] - s['neto_est'])}")
        for k in ks:
            a, b = s["estimado"].get(k, 0.0), s["real"].get(k, 0.0)
            if abs(a) > 5e3 or abs(b) > 5e3:
                print(f"  {k:20s}{M(a)} {M(b)} {M(b - a)}")
    print("\nTOTAL por concepto:")
    for k in ks:
        a, b = c["total_est"].get(k, 0.0), c["total_real"].get(k, 0.0)
        print(f"  {k:20s}{M(a)} {M(b)} {M(b - a)}")
    print("\nProveedores (USD M): proyectado en el período / vencido «a revisar» / pagado real")
    for p in c["proveedores"][:25]:
        print(f"  {str(p['nombre'])[:38]:38s}{M(p['proyectado'])} {M(p['a_revisar'])} {M(p['pagado'])}")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("id")
    a.add_argument("--hasta")
    x = a.parse_args()
    c = contrastar(x.id, x.hasta)
    (DIR / f"{x.id}.contraste.json").write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    _imprimir(c)
