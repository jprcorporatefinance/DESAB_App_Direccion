"""Guarda la foto del plan de caja de un día para calificarla después contra lo que pasó (evals/cfo/calificar.py).

    python evals/cfo/foto.py                   # foto de hoy (se corre una vez por día hábil, después de Actualizar)
    python evals/cfo/foto.py --hoy 2026-10-22  # foto de un día pasado con la foto de Tesorería de ese día (si existe)

Guarda, por cuenta y día: el saldo proyectado sin el plan (lo que se compara con lo real: el plan no se ejecuta solo) y
con el plan, los flujos proyectados por concepto y cuenta (para ver si llegaron los cobros firmes y se pagó lo urgente),
la clasificación que cargaron las áreas y las acciones propuestas. No usa la API.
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


def sacar(hoy: dt.date) -> pathlib.Path:
    from tesoreria import cfo, directo as D, servicio as S
    res = S.proyeccion() or {}
    if res.get("fecha") and res["fecha"] > hoy.isoformat():
        raise SystemExit(f"La foto de Tesorería es del {res['fecha']}: no se puede armar el plan del {hoy} sin mirar el futuro.")
    plan = cfo.calcular(hoy)
    base = D.periodo(hoy, hoy + dt.timedelta(days=27), hoy, "consolidado", True, crudo=True)
    flujos = {}
    for e, t in base["todo"].items():
        for c, d in t["conceptos"].items():
            for sub, v in d["subs"].items():
                for i, x in enumerate(v):
                    if abs(x) >= 500:
                        flujos.setdefault(f"{c}|{sub}|{base['fechas'][i]}", 0.0)
                        flujos[f"{c}|{sub}|{base['fechas'][i]}"] += round(x, 2)
    out = {"hoy": hoy.isoformat(), "foto_tesoreria": res.get("fecha"), "sacada": dt.datetime.now().isoformat(timespec="seconds"),
           "fechas": plan["fechas"], "cuentas": [{k: c[k] for k in ("id", "nombre", "moneda", "minimo", "antes", "despues")} for c in plan["cuentas"]],
           "kpis": plan["kpis"], "acciones": [{k: a.get(k) for k in ("tipo", "fecha", "a_fecha", "entidad", "a_entidad", "importe", "clave")} for a in plan["acciones"]],
           "clasificacion": cfo.clasificacion(), "flujos": flujos}
    FOTOS.mkdir(exist_ok=True)
    p = FOTOS / f"{hoy.isoformat()}.json"
    p.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return p


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--hoy")
    a = ap.parse_args()
    print(sacar(dt.date.fromisoformat(a.hoy) if a.hoy else dt.date.today()))
