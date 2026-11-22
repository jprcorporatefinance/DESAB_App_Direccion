"""Estimación estadística del EJ27 (USD): lo real de Clarion hasta el último mes cargado y, para los meses que faltan, cada línea con
el método que ganó la prueba sobre los ejercicios pasados (plan_valor/backtest.py, criterio: menor error del total del ejercicio).

Es la estimación «sin opinión»: no lleva palancas ni ajustes de la gente. Sirve de referencia contra la base por organigrama, el
óptimo del plan y cada versión guardada, y se compara mes a mes contra lo real a medida que se cierra.

    python -X utf8 -m plan_valor.modelo      -> plan_valor/datos/modelo_ej27.json
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib

import numpy as np

from . import backtest as B

AQUI = pathlib.Path(__file__).parent
DAT = AQUI / "datos"


def generar(real_hasta: str | None = None) -> dict:
    from pentagono import resultados as RS
    import presupuesto_org as PO
    d = RS.leer()
    if real_hasta is None:
        r = PO._calc()
        real_hasta = r[0]["meta"]["cerrado"] if r else d["cerrado"]
    meses = d["meses"]
    t = meses.index(real_hasta)
    y = {k: np.array([v if v is not None else 0.0 for v in d["real"][k]], float)[: t + 1] for k in B.LINEAS}
    BT = json.load(open(DAT / "backtest_presupuesto.json", encoding="utf-8"))
    gan = {k: BT["lineas"][k]["ganador"] for k in B.LINEAS}
    P = B.pronosticar(y, t)                                     # 12 meses desde real_hasta + 1
    ej_meses = [f"{2026 + (i >= 6)}-{(i + 6) % 12 + 1:02d}" for i in range(12)]
    out_l = {}
    for k in B.LINEAS:
        a = []
        for m in ej_meses:
            if m <= real_hasta:
                a.append(float(y[k][meses.index(m)]))
            else:
                h = (int(m[:4]) - int(real_hasta[:4])) * 12 + int(m[5:7]) - int(real_hasta[5:7])
                a.append(float(P[gan[k]][k][h - 1]))
        out_l[k] = a
    out = {"generado": dt.datetime.now().isoformat(timespec="seconds"), "moneda": "USD", "meses": ej_meses, "real_hasta": real_hasta,
           "ganadores": gan, "lineas": out_l,
           "error_esperado": {k: BT["lineas"][k]["metodos"][0].get("error_anual_mediano") for k in B.LINEAS},
           "metodo": __doc__}
    DAT.mkdir(exist_ok=True)
    (DAT / "modelo_ej27.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    o = generar()
    print("real hasta", o["real_hasta"], o["ganadores"])
    print({k: round(sum(v) / 1e6, 2) for k, v in o["lineas"].items()})
