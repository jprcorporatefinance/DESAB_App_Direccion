"""Tesorería · operación nueva del presupuesto (07/11/2026).

La proyección de Tesorería sale de la foto del día: cobra lo que ya está facturado y paga lo que ya se debe. No ve la
venta ni la compra que todavía no ocurrió, y por eso a los pocos meses sólo hay egresos. Esta capa agrega lo que falta,
tomado de una versión del presupuesto (motor.calcular):

* cobranza nueva = cobranza del presupuesto − cobranza de clientes que ya proyecta Tesorería;
* pagos nuevos   = pagos a proveedores del presupuesto − (proveedores + cheques propios que ya proyecta Tesorería).

Se mide ACUMULADO desde el primer mes completo después de la foto, y sólo se agrega lo que el acumulado del
presupuesto supera al de Tesorería. Mes por mes no sirve: el stock abierto se paga o se cobra antes o después que en el
presupuesto (en nov-2026 Tesorería paga 18,9 M de saldos abiertos y el presupuesto 5,8), y restar mes a mes inventaría
cobranzas negativas. Cada mes se reparte en partes iguales por día hábil. El último mes del horizonte se prorratea
por los días que entran.

Parámetro `presupuesto_version` (por defecto 5; 0 apaga la capa).
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict

_memo = {}


def _ppto(vid: int):
    import motor
    import ppto_servicio as PS
    v = PS._version(vid)
    if not v:
        return None
    clave = (vid, v.get("modificado"))
    if clave not in _memo:
        o = motor.calcular(v["supuestos"])
        _memo.clear()
        _memo[clave] = {"nombre": v["nombre"], "meses": list(o["meses"]),
                        "cobranza_clientes": [float(x) for x in o["cobranzas"]],
                        "proveedores": [float(x) for x in o["pagos_proveedores"]]}
    return _memo[clave]


def _mes_sig(ym: str) -> str:
    a, m = int(ym[:4]), int(ym[5:7])
    return f"{a + (m == 12)}-{m % 12 + 1:02d}"


def partidas(res: dict, vid: int, cal) -> tuple[list, dict]:
    """res: proyección de Tesorería sin esta capa. Devuelve (partidas en ARS, resumen en USD)."""
    p = _ppto(vid)
    if not p:
        return [], {"aplicado": False, "motivo": f"no existe la versión {vid} del presupuesto"}
    tc = float(res["tc"])
    hoy, fin = res["fecha"], res["hasta"]
    desde = _mes_sig(hoy[:7])                       # el mes de la foto ya está en curso: no se completa
    teso = defaultdict(lambda: defaultdict(float))  # mes -> concepto -> USD (positivo = cobro o pago)
    for d in res["dias"]:
        c = d["conceptos"]
        teso[d["fecha"][:7]]["cobranza_clientes"] += c.get("cobranza_clientes", 0.0) / tc
        teso[d["fecha"][:7]]["proveedores"] -= (c.get("proveedores", 0.0) + c.get("cheques_propios", 0.0)) / tc
    out, filas = [], []
    acum = {"cobranza_clientes": [0.0, 0.0, 0.0], "proveedores": [0.0, 0.0, 0.0]}   # presupuesto, tesorería, ya agregado
    for i, ym in enumerate(p["meses"]):
        if ym < desde or ym > fin[:7]:
            continue
        a, m = int(ym[:4]), int(ym[5:7])
        ult = (dt.date(a + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1))
        dias = [d for d in (dt.date(a, m, k) for k in range(1, ult.day + 1)) if cal.habil(d)]
        dentro = [d for d in dias if d.isoformat() <= fin]
        frac = len(dentro) / len(dias) if dias else 0.0
        fila = {"mes": ym, "fraccion": round(frac, 3)}
        for con, signo in (("cobranza_clientes", 1), ("proveedores", -1)):
            A = acum[con]
            A[0] += p[con][i] * frac
            A[1] += teso[ym][con]
            falta = max(0.0, A[0] - A[1] - A[2])
            A[2] += falta
            fila[con] = {"presupuesto": p[con][i] * frac, "tesoreria": teso[ym][con], "agregado": falta}
            if falta > 0 and dentro:
                cuota = signo * falta * tc / len(dentro)
                fs = [d.isoformat() for d in dentro]
                out.append({"key": f"ppto:{vid}:{con}:{ym}", "concepto": con, "fecha": fs[0], "cuotas": fs,
                            "importe": cuota, "cuotas_de": len(fs), "moneda": "ARS",   # importe por cuota, como las vencidas "prob": 1.0, "origen": "presupuesto",
                            "contraparte": "Operación nueva del presupuesto",
                            "detalle": (f"{'Cobranza de ventas' if signo > 0 else 'Pago de compras'} nuevas de {ym} "
                                        f"(v{vid}): presupuesto acumulado menos lo que ya proyecta Tesorería")})
        filas.append(fila)
    tot = {c: sum(f[c]["agregado"] for f in filas) for c in ("cobranza_clientes", "proveedores")}
    return out, {"aplicado": True, "version": vid, "nombre": p["nombre"], "desde": desde, "meses": filas,
                 "cobranza_nueva_usd": tot["cobranza_clientes"], "pagos_nuevos_usd": tot["proveedores"]}
