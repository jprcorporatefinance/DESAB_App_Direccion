"""Tesorería · historia de pagos por proveedor: a quién ya se le pagó tarde, cuánto, y si hubo consecuencias.

Con esto las áreas (y el plan de caja) distinguen lo postergable de lo importante sin adivinar. Sale del ERP (sólo
lectura): cada factura, nota de débito o liquidación pagada con una orden de pago en los últimos 24 meses
(cbtes_aplica_val: la OP, su fecha y la factura que cancela, con su vencimiento). La fecha de la OP se toma como fecha de
pago: casi todo se paga con cheques de terceros, transferencia o tarjeta; los cheques propios diferidos son menos del 4 %.

Por proveedor:
* atraso: días entre el vencimiento y la OP; «tarde» = más de 5 días.
* episodios: órdenes de pago con algo pagado tarde.
* siguió vendiendo: de los episodios, en cuántos el proveedor volvió a facturar dentro de 60 días, comparado con lo que
  hace después de cualquier pago (a un proveedor al que se le compra poco no factura seguido, y eso no es una consecuencia).
* por adelantado: parte de lo pagado antes de la fecha de la factura, en los últimos 6 meses y antes.

Clase:
* tolera: 3 o más episodios, al menos el 20 % del monto pagado tarde, siguió vendiendo como siempre y no pasó a pedir
  anticipo. `dias_tolerados` = el atraso mediano de sus pagos tarde: lo que ya aceptó.
* sensible: después de los atrasos volvió a facturar bastante menos que de costumbre, o pasó a cobrar por adelantado.
* adelantado: más de la mitad de lo último se le pagó antes de la factura (correr el pago es perder o demorar la compra).
* puntual: se le paga a término; no hay cómo saber si toleraría un atraso.
* sin historia: menos de 4 órdenes de pago en 24 meses.
Lo que no mide: si el atraso tuvo un costo (intereses o peor precio); las notas de débito del proveedor no dicen el motivo.
"""
from __future__ import annotations

import bisect
import datetime as dt
import re
import statistics
from collections import defaultdict

TARDE = 5             # días: más que esto es pago tarde
VENTANA = 60          # días para ver si siguió facturando
MIN_OPS = 4
CLASES = ("tolera", "sensible", "adelantado", "puntual", "sin historia")


def _d(x):
    return dt.date.fromisoformat(str(x)[:10])


def calcular(filas, facturas, hoy=None) -> dict:
    """filas: historia_pagos_proveedores; facturas: facturas_proveedores_dias. Devuelve {proveedor: resumen}."""
    hoy = hoy or dt.date.today()
    hace6 = (hoy - dt.timedelta(days=182)).isoformat()
    pagos = defaultdict(list)
    for r in filas:
        u = float(r.get("usd") or 0)
        if u > 0 and r.get("fv") and str(r["fv"]) > "1990" and r.get("fp"):
            pagos[str(int(r["prv"]))].append({"op": r["op"], "fp": str(r["fp"]), "ff": str(r["ff"]), "fv": str(r["fv"]), "usd": u})
    fac = defaultdict(list)
    for r in facturas:
        fac[str(int(r["prv"]))].append(str(r["f"]))
    for v in fac.values():
        v.sort()

    def vuelve(prv, fp):
        lst = fac.get(prv, [])
        i = bisect.bisect_right(lst, fp)
        return i < len(lst) and (_d(lst[i]) - _d(fp)).days <= VENTANA

    def adelantado(sel):
        t = sum(r["usd"] for r in sel)
        return round(sum(r["usd"] for r in sel if r["fp"] < r["ff"]) / t, 3) if t else None

    out = {}
    for prv, rs in pagos.items():
        usd = sum(r["usd"] for r in rs)
        if usd < 1000:
            continue
        ops = {}
        for r in rs:
            ops.setdefault(r["op"], r["fp"])
        tarde = [((_d(r["fp"]) - _d(r["fv"])).days, r) for r in rs]
        tarde = [(a, r) for a, r in tarde if a > TARDE]
        eps = {}
        for _, r in tarde:
            eps.setdefault(r["op"], r["fp"])
        siempre = sum(vuelve(prv, f) for f in ops.values()) / len(ops)
        siguio = sum(vuelve(prv, f) for f in eps.values()) / len(eps) if eps else None
        ats = sorted(a for a, _ in tarde)
        x = {"usd_pagado": round(usd), "ordenes": len(ops), "episodios_tarde": len(eps),
             "pct_tarde": round(sum(r["usd"] for _, r in tarde) / usd, 3),
             "atraso_mediano": int(statistics.median(ats)) if ats else 0,
             "atraso_p75": int(ats[int(0.75 * (len(ats) - 1))]) if ats else 0,
             "atraso_max": int(ats[-1]) if ats else 0,
             "ultimo_tarde": max(eps.values()) if eps else None,
             "siguio_vendiendo": round(siguio, 2) if siguio is not None else None, "vuelve_siempre": round(siempre, 2),
             "adelantado_reciente": adelantado([r for r in rs if r["fp"] >= hace6]),
             "adelantado_antes": adelantado([r for r in rs if r["fp"] < hace6])}
        x["clase"], x["por_que"] = _clase(x)
        x["dias_tolerados"] = x["atraso_mediano"] if x["clase"] == "tolera" else 0
        out[prv] = x
    return out


def _clase(x):
    if x["ordenes"] < MIN_OPS:
        return "sin historia", f"{x['ordenes']} órdenes de pago en 24 meses"
    ar, ap = x["adelantado_reciente"], x["adelantado_antes"]
    if (ar or 0) >= 0.5:
        return "adelantado", f"el {ar:.0%} de lo pagado en los últimos 6 meses se pagó antes de la factura"
    if x["episodios_tarde"] >= 1 and ar is not None and ap is not None and ar - ap >= 0.3:
        return "sensible", f"pasó de cobrar el {ap:.0%} por adelantado al {ar:.0%} en los últimos 6 meses"
    if x["episodios_tarde"] >= 3 and x["siguio_vendiendo"] is not None and x["siguio_vendiendo"] < x["vuelve_siempre"] - 0.3:
        return "sensible", (f"después de {x['episodios_tarde']} pagos tarde volvió a facturar en el {x['siguio_vendiendo']:.0%} de los casos "
                            f"(después de cualquier pago, en el {x['vuelve_siempre']:.0%})")
    if x["episodios_tarde"] >= 3 and x["pct_tarde"] >= 0.2:
        return "tolera", (f"{x['episodios_tarde']} pagos tarde en 24 meses ({x['pct_tarde']:.0%} del monto), atraso mediano "
                          f"{x['atraso_mediano']} días, y siguió vendiendo como siempre")
    return "puntual", f"se le pagó a término (tarde el {x['pct_tarde']:.0%} del monto)"


def actualizar(sesion, Q, hoy=None) -> dict:
    from . import directo as D
    h = calcular(sesion.filas(Q["historia_pagos_proveedores"]), sesion.filas(Q["facturas_proveedores_dias"]), hoy)
    D._tabla("historia_pagos_prov", {"calculado": (hoy or dt.date.today()).isoformat(), "proveedores": h})
    return h


def leer() -> dict:
    from . import directo as D
    return (D._tabla("historia_pagos_prov") or {}).get("proveedores", {})


def _norm(s):
    return re.sub(r"[^A-Z0-9]", "", str(s).upper())


_por_nombre = {"clave": None, "idx": {}}


def de_sub(sub, hist=None):
    """Historia del proveedor de un sub-concepto del cash flow directo, o None. «P123» es el proveedor 123; las partidas
    proyectadas de la cuenta corriente llegan por nombre («T<razón social>»): se busca el proveedor con ese nombre (si hay
    varios, el de más pagos)."""
    if not sub:
        return None
    hist = hist if hist is not None else leer()
    sub = str(sub)
    if sub.startswith("P"):
        return hist.get(sub[1:])
    if not sub.startswith("T"):
        return None
    if _por_nombre["clave"] is not hist:
        from . import directo as D
        idx = {}
        for i, n in ((D._tabla("nombres") or {}).get("proveedores") or {}).items():
            if i in hist and (_norm(n) not in idx or hist[i]["usd_pagado"] > hist[idx[_norm(n)]]["usd_pagado"]):
                idx[_norm(n)] = i
        _por_nombre.update(clave=hist, idx=idx)
    i = _por_nombre["idx"].get(_norm(sub[1:]))
    return hist.get(i) if i else None


def resumen(hist=None) -> dict:
    hist = hist if hist is not None else leer()
    r = {c: {"proveedores": 0, "usd_pagado": 0} for c in CLASES}
    for x in hist.values():
        r[x["clase"]]["proveedores"] += 1
        r[x["clase"]]["usd_pagado"] += x["usd_pagado"]
    return r
