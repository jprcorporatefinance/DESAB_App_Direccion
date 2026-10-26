"""Prueba del plan de caja con la historia de pagos por proveedor (sin ERP ni API): un banco que queda corto unos días por
pagos a proveedores y se recupera con una cobranza.

    python evals/cfo/prueba_historia.py
"""
import io, pathlib, sys, datetime as dt
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
from tesoreria import cfo, directo as D, historia_pagos as H

hoy = dt.date(2026, 11, 2)   # lunes
n = 12
fechas = [(hoy + dt.timedelta(days=i)).isoformat() for i in range(n)]
habil = [dt.date.fromisoformat(f).weekday() < 5 for f in fechas]


def caso(pagos, cobro_dia=5):
    """pagos: {sub: (día, importe)}; saldo inicial 100k; cobranza de 200k el día cobro_dia."""
    subs = {}
    for s, (d, x) in pagos.items():
        v = [0.0] * n
        v[d] = -x
        subs[s] = v
    cob = [0.0] * n
    cob[cobro_dia] = 200000.0
    saldo, s = [], 100000.0
    for i in range(n):
        s += cob[i] + sum(v[i] for v in subs.values())
        saldo.append(s)
    todo = {"b1": {"conceptos": {"pago_prov_transf": {"subs": subs}, "cob_efectivo": {"subs": {"C1": cob}}},
                   "saldo": saldo, "saldo_inicial": 100000.0}}
    return {"vacio": False, "todo": todo, "fechas": fechas, "habil": habil, "nom": {},
            "entidades": [{"id": "b1", "nombre": "Banco 1", "tipo": "banco", "usd": False}], "tc": 1500, "foto": None}


hist = {
    "1": {"clase": "tolera", "dias_tolerados": 27, "episodios_tarde": 228, "atraso_mediano": 27, "usd_pagado": 1},
    "2": {"clase": "tolera", "dias_tolerados": 3, "episodios_tarde": 10, "atraso_mediano": 3, "usd_pagado": 1},
    "3": {"clase": "puntual", "dias_tolerados": 0, "usd_pagado": 1},
    "4": {"clase": "adelantado", "dias_tolerados": 0, "usd_pagado": 1},
}
cfo.clasificacion = lambda: {}
cfo.aplicados = lambda hoy=None: []
H.leer = lambda: hist
P0 = {"minimos": {"b1": 0.0}, "colocar": False, "monto_min": 5000.0}


def correr(pagos, cobro_dia=5, **kw):
    D.periodo = lambda *a, **k: caso(pagos, cobro_dia)
    r = cfo.calcular(hoy, dias=n, params={**P0, **kw})
    return [(a["sub"], a["fecha"][5:], a["a_fecha"][5:], round(a["importe"])) for a in r["acciones"] if a["tipo"] == "reprogramar"], len(r["faltantes"])


def ok(cond, txt):
    print("OK " if cond else "MAL", txt)
    assert cond, txt


# 1. dos pagos el mismo día, falta 120k: primero el que tolera (P1), antes que el puntual (P3), aunque P3 sea más chico
acc, f = correr({"P3": (1, 130000), "P1": (1, 90000)})
print(acc, f)
ok(acc and acc[0][0] == "P1", "se corre primero el proveedor que tolera atrasos")
# 2. el adelantado no se corre nunca, aunque sea el único
acc, f = correr({"P4": (1, 150000)})
print(acc, f)
ok(not acc and f > 0, "al que se le paga por adelantado no se le corre: queda el faltante")
# 3. el que tolera 3 días no se corre a un día más lejano (la cuenta se recupera el día 7)
acc, f = correr({"P2": (1, 150000)}, cobro_dia=7)
print(acc, f)
ok(not acc, "no se corre más allá de los días que el proveedor ya aceptó")
acc, f = correr({"P2": (1, 150000)}, cobro_dia=4)
print(acc, f)
ok(acc and acc[0][2] == fechas[4][5:], "dentro de lo que aceptó sí se corre")
# 4. sin historia: queda como antes (se puede correr)
acc, f = correr({"P9": (1, 150000)})
print(acc, f)
ok(bool(acc), "sin historia se corre como antes")
# 5. con usar_historia=False el adelantado vuelve a ser movible (la opción apaga todo)
acc, f = correr({"P4": (1, 150000)}, usar_historia=False)
print(acc, f)
ok(bool(acc), "sin usar la historia, el plan es el de antes")
print("todo bien")
