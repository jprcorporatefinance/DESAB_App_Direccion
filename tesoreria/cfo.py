"""Tesorería · plan de caja del CFO: la posición cubierta y eficiente de cada banco y de la caja, día por día, a 4 semanas.

Parte del cash flow directo (directo.periodo): el saldo proyectado al cierre de cada día en cada cuenta propia, con las
ediciones y reasignaciones ya grabadas. Sobre eso arma, sin costo de API y siempre igual para los mismos datos, un plan en
cuatro pasos, día por día:

1. Cubrir entre cuentas propias. Si un banco (o la caja) queda por debajo de su mínimo, se transfiere desde la cuenta de la
   misma moneda que más fondos libres tiene. «Libre» es lo que sobra sobre el mínimo en el peor día que viene, así una
   transferencia nunca deja descubierta a la cuenta que la da.
2. Reprogramar. Si con todo lo propio no alcanza, se corren pagos que se pueden mover (por defecto proveedores, productores
   y gastos; nunca sueldos, impuestos, deuda, cheques propios ya emitidos ni los proveedores críticos) al primer día hábil
   en que la cuenta ya no queda corta, dentro del plazo máximo. Primero los que menos cuesta mover y los más cercanos.
   Manda lo que dijo el área (urgente, importante, postergable); si no dijo nada, la historia de pagos del proveedor
   (historia_pagos.py): al que ya aceptó atrasos sin consecuencias se le corre como máximo su atraso mediano; al que se le
   paga por adelantado o reaccionó mal a un atraso, no se le corre.
3. Si aun así falta, es descubierto: se informa cuánto, cuándo y lo que cuesta. El plan nunca lo propone como solución.
4. Colocar el excedente. Lo que sobra sobre el mínimo en todo un plazo (28, 21, 14 o 7 días) se coloca a ese plazo; al
   vencer vuelve con el rendimiento y se puede volver a colocar.

Nada se ejecuta solo: el plan es una propuesta. Al aplicar una acción se graba como ajuste del cash flow directo (con
`ref` = «plan …»), se ve en la grilla y se deshace como cualquier reasignación.
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict

from . import directo as D, historia_pagos, servicio as S

DIAS = 28
REPROGRAMABLES = ("pago_prov_transf", "pago_prov_efectivo", "gastos", "pago_productores")   # en este orden: primero lo que menos cuesta mover
NUNCA = ("sueldos", "impuestos", "deuda", "pago_cheques_propios", "pago_prov_valores", "otros_egresos")
PLAZOS = (28, 21, 14, 7)
NO_NODOS = ("cartera", "cajaseg", "fondos", "otros_bancos")    # cuentas que el plan no mueve
TARDE_HIST = 2             # días: un proveedor que «tolera» menos que esto no da margen para correr nada
TOLERANCIA = 500.0         # USD: un saldo negativo más chico no cuenta como descubierto (redondeos de la proyección)


def _defectos():
    P = S.parametros()
    return {"minimos": {}, "acuerdos": {}, "tna_colocacion": float(P.get("tna_inversion") or 0.30),
            "tna_colocacion_usd": 0.03, "tna_descubierto": float(P.get("tna_financiamiento") or 0.45),
            "reprogramables": list(REPROGRAMABLES), "dias_max": 10, "criticos": [], "monto_min": 5000.0,
            "colocar": True, "usar_historia": True, "caja_minima_usd": float(P.get("colchon_minimo_usd") or 0)}


def parametros():
    P = _defectos()
    P.update({k: v for k, v in (D._tabla("cfo_parametros") or {}).items() if k in P})
    return P


def guardar_parametros(cambios, usuario):
    antes = D._tabla("cfo_parametros") or {}
    nuevo = dict(antes)
    base = _defectos()
    for k, v in (cambios or {}).items():
        if k not in base:
            continue
        if k in ("minimos", "acuerdos"):
            nuevo[k] = {str(e): max(0.0, float(x)) for e, x in (v or {}).items() if x not in (None, "")}
        elif k == "reprogramables":
            nuevo[k] = [c for c in v if c in D.CONCEPTO and c not in NUNCA]
        elif k == "criticos":
            nuevo[k] = [str(x).strip() for x in v if str(x).strip()][:200]
        elif k in ("colocar", "usar_historia"):
            nuevo[k] = bool(v)
        elif k == "dias_max":
            nuevo[k] = max(1, min(int(v), 27))
        else:
            nuevo[k] = max(0.0, float(v))
    D._tabla("cfo_parametros", nuevo)
    S.historial(usuario, "directo", "cfo|parametros", antes, nuevo, "Parámetros del plan de caja")
    return parametros()


# ------------------------------------------------------------------ clasificación de los compromisos (la cargan los subagentes)
#   Cada área dice de sus compromisos de las próximas semanas si son firmes o estimados, si son urgentes (no se mueven),
#   importantes (se mueven sólo si no queda otra) o postergables (lo primero que se corre), hasta qué fecha se pueden correr
#   y cuánto cuesta moverlos. El plan lo respeta. Clave: concepto|cuenta|día (vale para cualquier banco).
FIRMEZA = ("firme", "estimado")
PRIORIDAD = ("urgente", "importante", "postergable")


def clasificacion():
    return D._tabla("cfo_clasificacion") or {}


def clasificar(items, quien, usuario, hoy=None):
    hoy = hoy or dt.date.today()
    cl = dict(clasificacion())
    for k in [k for k, v in cl.items() if v.get("fecha", "") < hoy.isoformat()]:
        cl.pop(k)                                   # lo que ya pasó no se guarda
    n, malos = 0, []
    for x in items or []:
        try:
            c, sub, f = str(x["concepto"]), str(x["cuenta"]), D._d(x["fecha"]).isoformat()
        except Exception:
            malos.append(x)
            continue
        if c not in D.CONCEPTO or x.get("prioridad") not in PRIORIDAD or x.get("firmeza") not in FIRMEZA:
            malos.append(x)
            continue
        lim = x.get("fecha_limite") or None
        cl[f"{c}|{sub}|{f}"] = {"concepto": c, "sub": sub, "fecha": f, "firmeza": x["firmeza"], "prioridad": x["prioridad"],
                                "fecha_limite": D._d(lim).isoformat() if lim else None, "costo_mover": str(x.get("costo_mover") or "")[:200],
                                "nota": str(x.get("nota") or "")[:300], "quien": quien, "usuario": usuario, "t": S._ahora()}
        n += 1
    D._tabla("cfo_clasificacion", cl)
    return {"clasificados": n, "rechazados": len(malos), "ejemplo_rechazado": malos[:2]}


# ------------------------------------------------------------------ el plan
def _moneda(e):
    return "USD" if e.get("usd") else "ARS"


def _por_que(k):
    """Por qué se puede correr ese pago, para el motivo de la acción."""
    if not k:
        return ""
    if k.get("historia"):
        h = k["historia"]
        if k["prioridad"] == "a_termino":
            return (" Sin clasificación del área; a este proveedor siempre se le pagó a término (no se sabe si tolera un atraso): "
                    "se corre porque no quedaba otro pago para mover.")
        return (f" Sin clasificación del área; la historia de pagos dice que este proveedor ya aceptó atrasos: {h['episodios_tarde']} pagos "
                f"tarde en 24 meses, atraso mediano {h['atraso_mediano']} días, y siguió vendiendo. Se corre como máximo {h['dias_tolerados']} días.")
    return f" {k['quien']} lo marcó {k['prioridad']}{', costo de moverlo: ' + k['costo_mover'] if k.get('costo_mover') else ''}."


def _es_critico(sub, nombre, criticos):
    n = nombre.strip().lower()
    for c in criticos:
        c = c.strip().lower()
        if c and (c == sub.lower() or c in n):
            return True
    return False


def calcular(hoy=None, dias=DIAS, params=None):
    hoy = hoy or dt.date.today()
    P = parametros()
    P.update(params or {})
    base = D.periodo(hoy, hoy + dt.timedelta(days=dias - 1), hoy, "consolidado", True, crudo=True)
    if base.get("vacio"):
        return base
    todo, fechas, habil, nom = base["todo"], base["fechas"], base["habil"], base["nom"]
    n = len(fechas)
    ents = [e for e in base["entidades"] if e["id"] not in NO_NODOS and e["tipo"] in ("banco", "caja")]
    nombre = {e["id"]: e["nombre"] for e in base["entidades"]}
    ids = [e["id"] for e in ents]
    mon = {e["id"]: _moneda(e) for e in ents}

    # mínimo por cuenta: el que se cargó; si no, la caja mínima de la plataforma repartida según los pagos de cada banco
    pagos = {e: -sum(min(0.0, x) for c, d in todo[e]["conceptos"].items() if D.CONCEPTO[c]["grupo"] == "egresos"
                      for v in d["subs"].values() for x in v) for e in ids}
    tot_pagos = sum(p for e, p in pagos.items() if mon[e] == "ARS" and e != "caja") or 1.0
    minimo = {}
    for e in ids:
        if e in P["minimos"]:
            minimo[e] = float(P["minimos"][e])
        elif mon[e] == "ARS" and e != "caja":
            minimo[e] = round(P["caja_minima_usd"] * pagos[e] / tot_pagos, -3)
        else:
            minimo[e] = 0.0
    acuerdo = {e: float(P["acuerdos"].get(e, 0.0)) for e in ids}
    saldo0 = {e: list(todo[e]["saldo"]) for e in ids}
    delta = {e: [0.0] * n for e in ids}

    def cierre(e, i):
        return saldo0[e][i] + delta[e][i]

    def holgura(e, i, hasta=n):
        return min(cierre(e, k) for k in range(i, hasta)) - minimo[e] if i < hasta else 0.0

    def mover(e, i, x):
        for k in range(i, n):
            delta[e][k] += x

    def dia_habil_antes(i):
        for k in range(i, -1, -1):
            if habil[k]:
                return k
        return next((k for k in range(i, n) if habil[k]), i)     # hoy no es hábil: el primer día hábil que viene

    acciones = []

    def accion(tipo, filas, **kw):
        acciones.append({"n": len(acciones) + 1, "tipo": tipo, "filas": [(e, fechas[i] if isinstance(i, int) else i, c, s, round(v, 2)) for e, i, c, s, v in filas], **kw})

    # pagos que se pueden correr: {(cuenta, concepto, sub, día): importe (negativo)}
    reprog = [c for c in P["reprogramables"] if c not in NUNCA]
    cl = clasificacion()
    # sin clasificación del área, manda la historia de pagos del proveedor: al que ya aceptó atrasos se le corre hasta lo que
    # aceptó; al que cobra por adelantado o reaccionó mal a un atraso, no se le corre
    hist = historia_pagos.leer() if P["usar_historia"] else {}
    por_historia = {"tolera": 0, "no_mover": 0}
    pend, clase = {}, {}
    for e in ids:
        for c in reprog:
            for sub, v in todo[e]["conceptos"].get(c, {}).get("subs", {}).items():
                if sub in ("Rotros", "Rajuste", "") or _es_critico(sub, D.nombre_sub(sub, nom), P["criticos"]):
                    continue
                h = historia_pagos.de_sub(sub, hist)
                for i, x in enumerate(v):
                    k = cl.get(f"{c}|{sub}|{fechas[i]}")
                    if not k and h and x < -0.5:
                        if h["clase"] in ("sensible", "adelantado"):
                            por_historia["no_mover"] += 1
                            continue
                        if h["clase"] == "tolera" and h["dias_tolerados"] > TARDE_HIST:
                            k = {"prioridad": "postergable", "quien": "historia de pagos", "dias_tolerados": h["dias_tolerados"], "historia": h}
                            por_historia["tolera"] += 1
                        elif h["clase"] == "puntual":         # siempre se le pagó a término: se corre sólo si no queda otra
                            k = {"prioridad": "a_termino", "quien": "historia de pagos", "historia": h}
                    if x < -0.5 and not (k and k["prioridad"] == "urgente"):          # lo urgente no se mueve
                        pend[(e, c, sub, i)] = x
                        clase[(e, c, sub, i)] = k
    prioridad = {c: k for k, c in enumerate(reprog)}
    orden_cl = {"postergable": 0, None: 1, "a_termino": 1.5, "importante": 2}

    def limite(t):
        """Último día al que se puede correr el pago: el plazo máximo, la fecha límite que dio el área o los días de atraso
        que el proveedor ya aceptó."""
        tope = min(n - 1, t[3] + int(P["dias_max"]))
        k = clase.get(t)
        if k and k.get("fecha_limite") and k["fecha_limite"] in fechas:
            tope = min(tope, fechas.index(k["fecha_limite"]))
        if k and k.get("dias_tolerados"):
            tope = min(tope, t[3] + int(k["dias_tolerados"]))
        return tope
    minimo_accion = float(P["monto_min"])
    pago_min = max(500.0, minimo_accion / 5)       # pagos más chicos no se corren: no cambian nada y llenan el plan
    faltantes = []

    # --- 1 a 3: cubrir día por día
    for i in range(n):
        for m in ("ARS", "USD"):
            grupo = [e for e in ids if mon[e] == m]
            sin_salida = set()
            for _ in range(200):
                # primero los descubiertos (bajo cero) y, dentro de cada clase, los faltantes más chicos: se cubren enteros los que se pueden
                cortas = sorted(((cierre(e, i) >= 0, minimo[e] - cierre(e, i), e) for e in grupo if e not in sin_salida and cierre(e, i) < minimo[e] - 0.5))
                if not cortas:
                    break
                _, falta, e = cortas[0]
                # 1. transferencia desde la cuenta con más fondos libres (el día hábil anterior si el día no es hábil)
                d0 = dia_habil_antes(i)
                fuentes = sorted(((holgura(x, d0), x) for x in grupo if x != e), reverse=True) if d0 <= i else []   # hoy no hábil: no se cubre hoy
                if fuentes and fuentes[0][0] >= min(falta, minimo_accion) - 0.5:
                    libre, x = fuentes[0]
                    imp = min(max(falta, minimo_accion), libre)          # nunca transferencias chicas: al menos el monto mínimo si alcanza
                    imp = min(libre, -(-imp // 1000) * 1000) if libre >= 1000 else round(imp + 0.49, 0)
                    mover(x, d0, -imp)
                    mover(e, d0, imp)
                    accion("transferencia", [(x, d0, "int_movimientos", "A" + _cod(e), -imp), (e, d0, "int_movimientos", "A" + _cod(x), imp)],
                           fecha=fechas[d0], entidad=x, a_entidad=e, importe=imp,
                           motivo=f"{nombre[e]} queda {_fm(falta)} por debajo de su mínimo el {_fd(fechas[i])}; {nombre[x]} tiene {_fm(libre)} libres.")
                    continue
                # 2. reprogramar un pago movible: primero de la cuenta corta, después de las otras (y luego se transfiere)
                hecho = False
                cands = sorted(((y, c, sub, d) for (y, c, sub, d), v in pend.items() if y in grupo and d <= i and v <= -pago_min),
                               key=lambda t: (t[0] != e, orden_cl[(clase.get(t) or {}).get("prioridad")], prioridad[t[1]], -t[3], pend[t]))
                # la cuenta corta se recupera desde `rec`: correr un pago a antes de ese día sólo empuja el problema
                rec = next((k for k in range(i + 1, n) if holgura(e, k) >= -0.5), None) if d0 <= i else None
                for y, c, sub, d in cands:
                    if rec is None:
                        break
                    tope = limite((y, c, sub, d))
                    j = next((k for k in range(max(i + 1, rec), tope + 1) if habil[k] and holgura(y, k) >= -0.5), None)
                    if j is None:
                        continue
                    imp = min(-pend[(y, c, sub, d)], falta if y == e else max(falta, minimo_accion))
                    imp = min(-pend[(y, c, sub, d)], round(imp + 0.49, 0))
                    antes = holgura(y, d0)
                    mover(y, d, imp)
                    mover(y, j, -imp)
                    if y != e and holgura(y, d0) - antes < 1:       # en otra cuenta sólo sirve si libera fondos para transferir
                        mover(y, d, -imp)
                        mover(y, j, imp)
                        continue
                    pend[(y, c, sub, d)] += imp
                    pend[(y, c, sub, j)] = pend.get((y, c, sub, j), 0.0)      # lo corrido no se vuelve a correr
                    accion("reprogramar", [(y, d, c, sub, imp), (y, j, c, sub, -imp)], fecha=fechas[d], a_fecha=fechas[j], entidad=y, a_entidad=y,
                           concepto=c, sub=sub, cuenta=D.nombre_sub(sub, nom), importe=imp,
                           motivo=f"Para que {nombre[e]} no quede {'en descubierto' if cierre(e, i) < 0 else 'por debajo de su mínimo'} el {_fd(fechas[i])}: se corre del {_fd(fechas[d])} al {_fd(fechas[j])} ({(dt.date.fromisoformat(fechas[j]) - dt.date.fromisoformat(fechas[d])).days} días)."
                           + _por_que(clase.get((y, c, sub, d))))
                    hecho = True
                    break
                if hecho:
                    continue
                # 3. no hay con qué: descubierto
                faltantes.append({"fecha": fechas[i], "entidad": e, "nombre": nombre[e], "importe": round(falta, 2),
                                  "bajo_cero": round(max(0.0, -cierre(e, i)), 2), "acuerdo": acuerdo[e]})
                sin_salida.add(e)

    # --- 4: colocar el excedente (bancos), el plazo más largo primero
    colocado = rendimiento = 0.0
    if P["colocar"]:
        for e in ids:
            if e == "caja":
                continue
            tna = P["tna_colocacion_usd"] if mon[e] == "USD" else P["tna_colocacion"]
            for s in range(n):
                if not habil[s]:
                    continue
                for p in PLAZOS:
                    hasta = min(n, s + p)
                    x = holgura(e, s, hasta)
                    x = (x // 1000) * 1000
                    if x < max(minimo_accion, 1000):
                        continue
                    if s + p < n:
                        r = s + p
                        while r < n - 1 and not habil[r]:
                            r += 1
                        if s + p < n and r < n and holgura(e, r) < -0.5:
                            continue
                    else:
                        r = None
                    dias_ = (r - s) if r is not None else p
                    vuelta = r if r is not None else (dt.date.fromisoformat(fechas[s]) + dt.timedelta(days=p)).isoformat()
                    # si otra cuenta de la misma moneda está en descubierto en esos días, se le presta antes de colocar:
                    # cancelar descubierto (TNA de descubierto) rinde más que colocar
                    rojas = sorted((min(cierre(y, k) for k in range(s, hasta)), y) for y in ids if y != e and mon[y] == mon[e])
                    if rojas and rojas[0][0] < -TOLERANCIA:
                        peor, o = rojas[0]
                        prest = min(x, -(peor // 1000) * 1000)
                        ahorro = round(prest * P["tna_descubierto"] * dias_ / 365, 2)
                        mover(e, s, -prest)
                        mover(o, s, prest)
                        if r is not None:
                            mover(o, r, -prest)
                            mover(e, r, prest)
                        accion("transferencia", [(e, s, "int_movimientos", "A" + _cod(o), -prest), (o, s, "int_movimientos", "A" + _cod(e), prest),
                                                 (o, vuelta, "int_movimientos", "A" + _cod(e), -prest), (e, vuelta, "int_movimientos", "A" + _cod(o), prest)],
                               fecha=fechas[s], a_fecha=fechas[r] if r is not None else vuelta, entidad=e, a_entidad=o, importe=prest, ahorro=ahorro, plazo=dias_,
                               motivo=f"Préstamo entre cuentas por {dias_} días: {nombre[e]} tiene {_fm(x)} libres y {nombre[o]} está en descubierto; "
                                      f"cancelarlo ahorra {_fm(ahorro)} (descubierto al {P['tna_descubierto'] * 100:.0f} %) en vez de colocar. Vuelve el {_fd(fechas[r]) if r is not None else _fd(vuelta)}.")
                        x -= prest
                        if x < max(minimo_accion, 1000):
                            continue
                    gan = round(x * tna * dias_ / 365, 2)
                    mover(e, s, -x)
                    filas = [(e, s, "int_inversiones", f"TColocación a {dias_} días", -x)]
                    if r is not None:
                        mover(e, r, x + gan)
                        filas.append((e, r, "int_inversiones", f"TColocación a {dias_} días", x + gan))
                    else:
                        filas.append((e, (dt.date.fromisoformat(fechas[s]) + dt.timedelta(days=p)).isoformat(), "int_inversiones", f"TColocación a {dias_} días", x + gan))
                    accion("colocacion", filas, fecha=fechas[s], a_fecha=fechas[r] if r is not None else vuelta, entidad=e, importe=x, rendimiento=gan, plazo=dias_,
                           motivo=f"Sobran {_fm(x)} sobre el mínimo de {nombre[e]} durante {dias_} días: se colocan al {tna * 100:.0f} % anual.")
                    colocado += x
                    rendimiento += gan          # sigue con el plazo siguiente: lo que sobra menos tiempo va a un plazo más corto

    # --- resumen
    def serie(e, con):
        return [round(saldo0[e][i] + (delta[e][i] if con else 0.0), 2) for i in range(n)]

    cuentas = []
    for e in ents:
        eid = e["id"]
        a, b = serie(eid, False), serie(eid, True)
        cuentas.append({"id": eid, "nombre": e["nombre"], "tipo": e["tipo"], "moneda": mon[eid], "minimo": minimo[eid],
                        "minimo_cargado": eid in P["minimos"], "acuerdo": acuerdo[eid], "saldo_inicial": todo[eid]["saldo_inicial"],
                        "antes": a, "despues": b, "min_antes": min(a), "min_despues": min(b),
                        "dias_bajo_min_antes": sum(1 for x in a if x < minimo[eid] - 0.5), "dias_bajo_min_despues": sum(1 for x in b if x < minimo[eid] - 0.5),
                        "dias_descubierto_antes": sum(1 for x in a if x < -TOLERANCIA), "dias_descubierto_despues": sum(1 for x in b if x < -TOLERANCIA)})
    cons_a = [round(sum(c["antes"][i] for c in cuentas if c["moneda"] == "ARS"), 2) for i in range(n)]
    cons_b = [round(sum(c["despues"][i] for c in cuentas if c["moneda"] == "ARS"), 2) for i in range(n)]
    cons_usd_a = [round(sum(c["antes"][i] for c in cuentas if c["moneda"] == "USD"), 2) for i in range(n)]
    cons_usd_b = [round(sum(c["despues"][i] for c in cuentas if c["moneda"] == "USD"), 2) for i in range(n)]
    descub_antes = sum(-min(0.0, x) for c in cuentas for x in c["antes"])
    descub_despues = sum(-min(0.0, x) for c in cuentas for x in c["despues"])
    costo = round(descub_despues * P["tna_descubierto"] / 365, 2)
    costo_antes = round(descub_antes * P["tna_descubierto"] / 365, 2)
    for a in acciones:
        a["nombre_entidad"] = nombre.get(a["entidad"], a["entidad"])
        if a.get("a_entidad"):
            a["nombre_a_entidad"] = nombre.get(a["a_entidad"], a["a_entidad"])
        a["clave"] = _clave(a)
    return {
        "vacio": False, "hoy": hoy.isoformat(), "fechas": fechas, "habil": habil, "foto": base.get("foto"), "tc": base["tc"],
        "parametros": P, "cuentas": cuentas, "acciones": acciones, "faltantes": faltantes, "chp_a_conciliar": base.get("chp_a_conciliar", 0.0),
        "consolidado": {"ARS": {"antes": cons_a, "despues": cons_b}, "USD": {"antes": cons_usd_a, "despues": cons_usd_b}},
        "conceptos_reprogramables": [{"id": c, "n": D.CONCEPTO[c]["nombre"], "nunca": c in NUNCA} for c in REPROGRAMABLES + NUNCA],
        "aplicados": aplicados(hoy), "historia": {"usada": bool(hist), "pagos_tolerados": por_historia["tolera"], "pagos_no_mover": por_historia["no_mover"], "resumen": historia_pagos.resumen(hist) if hist else None},
        "clasificados": sum(1 for v in cl.values() if v["fecha"] >= fechas[0]),
        "kpis": {"transferencias": sum(1 for a in acciones if a["tipo"] == "transferencia"),
                 "transferido": round(sum(a["importe"] for a in acciones if a["tipo"] == "transferencia"), 2),
                 "reprogramaciones": sum(1 for a in acciones if a["tipo"] == "reprogramar"),
                 "reprogramado": round(sum(a["importe"] for a in acciones if a["tipo"] == "reprogramar"), 2),
                 "colocaciones": sum(1 for a in acciones if a["tipo"] == "colocacion"), "colocado": round(colocado, 2), "rendimiento": round(rendimiento, 2),
                 "dias_descubierto_antes": sum(c["dias_descubierto_antes"] for c in cuentas), "dias_descubierto_despues": sum(c["dias_descubierto_despues"] for c in cuentas),
                 "descubierto_max_antes": round(max([0.0] + [-min(c["antes"]) for c in cuentas]), 2),
                 "descubierto_max_despues": round(max([0.0] + [-min(c["despues"]) for c in cuentas]), 2),
                 "costo_descubierto_antes": costo_antes, "costo_descubierto_despues": costo,
                 "minimo_consolidado": round(min(cons_b), 2), "minimo_consolidado_fecha": fechas[cons_b.index(min(cons_b))]},
    }


def _cod(e):
    return "1.1.01.01.001" if e == "caja" else e


def _clave(a):
    """Identifica una acción por lo que mueve (no por su número): sirve para aplicar lo que se vio aunque el plan se recalcule."""
    return "|".join(f"{e}:{f}:{c}:{s}:{v:.0f}" for e, f, c, s, v in a["filas"])


def _fm(x):
    x = abs(x)
    if x >= 1e6:
        return f"{x / 1e6:.2f} M USD".replace(".", ",")
    return f"{x / 1e3:.0f} mil USD" if x >= 1e4 else f"{x:,.0f} USD".replace(",", ".")


def _fd(f):
    return f"{f[8:10]}/{f[5:7]}"


# ------------------------------------------------------------------ aplicar y deshacer
REF = "plan de caja"


def aplicar(claves, usuario, hoy=None, ref=None):
    """Graba como ajustes las acciones del plan cuyas claves se piden. Devuelve cuántas se aplicaron y cuáles no estaban."""
    plan = calcular(hoy)
    por = {a["clave"]: a for a in plan.get("acciones", [])}
    hechas, faltan = [], []
    for k in claves or []:
        a = por.get(k)
        if not a:
            faltan.append(k)
            continue
        g = D.ajustar(a["filas"], a["tipo"], a["motivo"], usuario, ref=ref or f"{REF} {plan['hoy']}", hoy=hoy)
        hechas.append(g)
    return {"aplicadas": len(hechas), "grupos": hechas, "no_estaban": len(faltan)}


def aplicados(hoy=None):
    hoy = hoy or dt.date.today()
    filas = D.q("SELECT grupo, tipo, MIN(fecha), MAX(fecha), MAX(ABS(importe)), MIN(nota), MIN(usuario), MIN(t), MIN(ref) FROM directo_ajustes "
                "WHERE ref IS NOT NULL AND ref<>'' AND fecha>=? GROUP BY grupo, tipo ORDER BY MIN(t) DESC", (hoy.isoformat(),))
    return [{"grupo": g, "tipo": t, "desde": a, "hasta": b, "importe": i, "nota": n, "usuario": u, "t": tt, "ref": r}
            for g, t, a, b, i, n, u, tt, r in filas]


def deshacer(usuario, hoy=None):
    """Quita todos los ajustes que vinieron del plan de caja o de propuestas aprobadas (los que llevan `ref`)."""
    n = 0
    for a in aplicados(hoy):
        n += D.quitar_ajuste(a["grupo"], usuario, "Deshacer el plan de caja")
    return n


# ------------------------------------------------------------------ seguimiento de la calidad (evals/cfo)
def seguimiento():
    """Después de cada Actualizar: guarda la foto del plan del día y recalifica las anteriores contra lo real
    (evals/cfo/foto.py y calificar.py). En segundo plano y sin API; si falla, no molesta a nadie."""
    import importlib.util
    import pathlib
    import threading
    import traceback

    def run():
        try:
            base = pathlib.Path(__file__).resolve().parent.parent / "evals" / "cfo"
            mods = {}
            for n in ("foto", "calificar"):
                spec = importlib.util.spec_from_file_location(f"evals_cfo_{n}", base / f"{n}.py")
                mods[n] = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mods[n])
            mods["foto"].sacar(dt.date.today())
            K = mods["calificar"]
            hasta = D.estado()["hasta"]
            rs = [r for r in (K.calificar_foto(__import__("json").loads(f.read_text(encoding="utf-8")), hasta) for f in sorted(K.FOTOS.glob("*.json"))) if r]
            (base / "calificacion.md").write_text(K.informe(rs), encoding="utf-8")
        except Exception:
            traceback.print_exc()
    threading.Thread(target=run, daemon=True, name="cfo-seguimiento").start()
