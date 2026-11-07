"""
Cálculo del flujo de fondos (motor de DESAB_cashflow_app, renombrado dentro del módulo Tesorería)
=================================================================================================
Cambio respecto del original, sin cambiar ningún número: una partida vencida que se reparte en cuotas queda como
UNA partida con `cuotas` (las fechas hábiles en que entra) e `importe` por cuota, en lugar de una copia por cuota.
Con la base real había ~45.000 vencidas × 30 cuotas = 1,4 millones de copias.

No toca la base: recibe la foto del día (saldos y partidas con fecha que trae
fuentes.py), las reglas recurrentes, las partidas cargadas a mano y los ajustes
que el equipo hizo sobre cada partida, y devuelve la posición de cada día.

Reglas del cálculo
  * Horizonte: desde la fecha de la foto hasta completar `horizonte_meses` (6 por defecto).
  * Los movimientos sólo caen en días hábiles: si una partida vence sábado,
    domingo o feriado, se corre al hábil siguiente (los feriados son editables).
  * Partidas vencidas (fecha < hoy): se reparten según el parámetro de recupero
    de cada concepto (% que se cobra/paga y en cuántos días hábiles).
  * Cobros de clientes: fecha = vencimiento + atraso habitual del concepto.
  * Cada partida se pondera por su probabilidad (1 = segura).
  * Necesidad del día = lo que falta para llegar al colchón mínimo de caja.
  * Cierre: saldo inicial + ingresos − egresos = saldo final, por día y por concepto.
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict

from . import cobranza_modelo

HORIZONTE_MESES = 6

# Conceptos del flujo. "cuentas" son los códigos del plan de cuentas que lo
# respaldan (se completan desde parametros/conceptos en la app y se usan en la
# conciliación). signo: +1 ingreso, -1 egreso.
CONCEPTOS = [
    # id,                 nombre,                                  signo, grupo
    ("cobranza_clientes", "Cobranza de clientes (cta. cte.)",         +1, "Operativo"),
    ("cheques_cartera",   "Cheques de terceros en cartera",           +1, "Operativo"),
    ("cheques_depositados", "Cheques depositados a acreditar",        +1, "Operativo"),
    ("tarjetas_transf",   "Tarjetas y transferencias a acreditar",    +1, "Operativo"),
    ("venta_granos",      "Venta de granos (canje / certificados)",   +1, "Operativo"),
    ("ventas_contado",    "Ventas de contado previstas",              +1, "Operativo"),
    ("otros_ingresos",    "Otros ingresos",                           +1, "Operativo"),
    ("proveedores",       "Pago a proveedores",                       -1, "Operativo"),
    ("cheques_propios",   "Cheques propios y e-cheq emitidos",        -1, "Operativo"),
    ("sueldos",           "Sueldos y cargas sociales",                -1, "Operativo"),
    ("impuestos",         "Impuestos y tasas",                        -1, "Operativo"),
    ("gastos_operativos", "Gastos operativos y servicios",            -1, "Operativo"),
    ("prestamos_ingreso", "Préstamos y descuentos tomados",           +1, "Financiero"),
    ("deuda_financiera",  "Cuotas e intereses de deuda financiera",   -1, "Financiero"),
    ("inversiones",       "Inversiones y bienes de uso",              -1, "Inversión"),
    ("retiros",           "Dividendos y retiros",                     -1, "Financiero"),
]
CONCEPTO = {c[0]: {"id": c[0], "nombre": c[1], "signo": c[2], "grupo": c[3]} for c in CONCEPTOS}

# Filas de la grilla: rubro → subfamilia → conceptos (debajo van cuenta contable y operación)
JERARQUIA = [
    ("Ingresos operativos", [("Cobranzas de clientes", ["cobranza_clientes", "ventas_contado"]),
                             ("Valores a acreditar", ["cheques_cartera", "cheques_depositados", "tarjetas_transf"]),
                             ("Granos", ["venta_granos"]),
                             ("Otros ingresos", ["otros_ingresos"])]),
    ("Egresos operativos", [("Proveedores", ["proveedores", "cheques_propios"]),
                            ("Personal", ["sueldos"]),
                            ("Fiscales", ["impuestos"]),
                            ("Gastos de estructura", ["gastos_operativos"])]),
    ("Financiamiento", [("Bancos", ["prestamos_ingreso", "deuda_financiera"]),
                        ("Socios", ["retiros"])]),
    ("Inversión", [("Bienes de uso", ["inversiones"])]),
]

# Cuenta contable por defecto de cada concepto (si la partida no trae una propia)
CUENTA_DEFECTO = {
    "cobranza_clientes": "1.1.03.01.001.001", "cheques_cartera": "1.1.01.01.002.001", "cheques_depositados": "1.1.01.01.002.001",
    "tarjetas_transf": "1.1.01.01.002.003", "venta_granos": "1.1.03.01.001.002", "ventas_contado": "1.1.01.01.001.001",
    "otros_ingresos": "4", "proveedores": "2.1.01.01.001.001", "cheques_propios": "2.1.01.01.004.005", "sueldos": "2.1.01.03",
    "impuestos": "2.1.01.02", "gastos_operativos": "5.1", "prestamos_ingreso": "2.1.01.04", "deuda_financiera": "2.1.01.04",
    "inversiones": "1.2.01", "retiros": "3",
}
SUCURSAL_CENTRAL = "0"  # bancos, impuestos y deuda: administración central

# Feriados nacionales (Argentina) dentro del horizonte habitual. Editables desde
# Parámetros; el gobierno suele mover los trasladables.
FERIADOS_BASE = [
    "2026-01-01", "2026-02-16", "2026-02-17", "2026-03-23", "2026-03-24", "2026-04-02",
    "2026-04-03", "2026-05-01", "2026-05-25", "2026-06-15", "2026-06-20", "2026-07-09",
    "2026-07-10", "2026-08-17", "2026-10-12", "2026-11-23", "2026-12-07", "2026-12-08",
    "2026-12-25", "2027-01-01", "2027-02-08", "2027-02-09", "2027-03-24", "2027-03-25",
    "2027-03-26", "2027-04-02", "2027-05-01", "2027-05-25", "2027-06-17", "2027-06-20",
    "2027-07-09", "2027-08-16", "2027-10-11", "2027-11-22", "2027-12-08", "2027-12-25",
]

PARAMETROS_BASE = {
    "colchon_minimo": 0.0,               # caja mínima operativa (ARS)
    "linea_credito": 0.0,                # acuerdos en descubierto + descuento de cheques disponibles (ARS)
    "tc": 1450.0,                        # ARS por USD (se pisa con la cotización del día si la base la trae)
    "moneda_vista": "ARS",
    "atraso_clientes_dias": 18,          # atraso habitual sobre el vencimiento
    "recupero_vencidos": {               # concepto -> [% que entra, días hábiles en que se reparte]
        "cobranza_clientes": [0.55, 30],
        "proveedores": [1.0, 10],
        "cheques_propios": [1.0, 1],
        "cheques_cartera": [0.9, 3],
        "venta_granos": [1.0, 5],
    },
    "horizonte_meses": HORIZONTE_MESES,
    "fuente_clientes": "ctacte",         # ctacte | aplicaciones (FC/ND menos cbtes_aplica_val)
    "proveedores_por_aplicaciones": [1, 37, 7678],  # su Importe_saldo no sirve: partidas abiertas = FC/LI/ND − aplicado (grupo Corteva)
    "proveedores_pago_banco": [1, 37, 7678],         # se les paga todo por banco en la proyección (prudente), no con su mezcla de medios
    # Calendario de proveedores (07/11/2026): con la historia de pagos de cada proveedor (historia_pagos.py)
    # * una vencida de la cuenta de granos (2.1.01.01.001.003) no sale por caja: se cancela con granos o liquidaciones;
    # * una vencida más vieja que el atraso habitual del proveedor (p75 + margen, mínimo `vencida_min_dias`) a un proveedor
    #   que se paga a término o por adelantado es, casi seguro, un pago no aplicado en ctacte_prov: queda «a revisar»,
    #   fuera de la caja, hasta validarla contra el ERP;
    # * una por vencer de un proveedor que «tolera» atraso se corre sus `dias_tolerados`.
    "calendario_proveedores": True,
    "vencida_margen_dias": 15,
    "vencida_min_dias": 30,
    "ritmo_proveedores": True,            # tope mensual por proveedor = máximo pagado en un mes de los últimos 12
    "ritmo_factor": 1.0,
    "ritmo_total": True,                  # tope del total mensual pagado a proveedores (promedio de 12 meses)
    "ritmo_total_factor": 1.0,
    "cheques_propios_vencidos_dias": 3,   # cheque propio vencido hace más días hábiles: ya debitado (el estado no se actualiza)
    "deuda_pbi_escala": 1000,             # pbi_deuda_financiera está en miles (fotos anteriores al 07/11/2026 sin escalar)
    "incluir_inversiones": True,         # FCI, comitentes y plazos fijos dentro del disponible
    "dias_clearing": 1,                  # días de acreditación de un cheque después de su vencimiento
    "prob_cheques": 0.98,                # 1 − tasa de rechazo
    "prob_clientes": 0.95,
    "modelo_cobranza": True,             # FC/ND por vencer: fechas y porción en caja del modelo (prediccion/cobranza_produccion.py)
    "prob_corredores": 1.0,
    "granos_signo_operacion": {"1": 1, "2": -1, "3": 1},  # TipoOperacion de contratos: +1 suma toneladas, −1 resta
    "precios_granos_usd_tn": {"Soja": 300.0, "Maíz": 175.0, "Trigo": 205.0, "Girasol": 320.0, "Sorgo": 160.0},
    "feriados": FERIADOS_BASE,
}


def _d(s):
    return s if isinstance(s, dt.date) else dt.date.fromisoformat(str(s)[:10])


class Calendario:
    def __init__(self, feriados):
        self.feriados = {_d(f) for f in feriados or []}

    def habil(self, d):
        return d.weekday() < 5 and d not in self.feriados

    def proximo_habil(self, d):
        while not self.habil(d):
            d += dt.timedelta(days=1)
        return d

    def habiles_desde(self, d, n):
        out, x = [], d
        while len(out) < n:
            if self.habil(x):
                out.append(x)
            x += dt.timedelta(days=1)
        return out

    def n_habil_del_mes(self, anio, mes, n):
        d = dt.date(anio, mes, 1)
        k = 0
        while True:
            if self.habil(d):
                k += 1
                if k == n:
                    return d
            d += dt.timedelta(days=1)
            if d.month != mes:
                return self.proximo_habil(d)


# ------------------------------------------------------------------ reglas recurrentes
def expandir_regla(regla, desde, hasta, cal):
    """Genera las partidas de una regla recurrente dentro del horizonte.

    regla: {id, concepto, nombre, tipo: mensual|quincenal|semanal|diaria|unica,
            dia (día del mes) | dia_habil (n-ésimo hábil) | dia_semana (0=lunes),
            importe (ARS, positivo), moneda, prob, desde, hasta, meses (lista opcional)}
    """
    if regla.get("activo") is False:
        return []
    tipo = regla.get("tipo", "mensual")
    imp = abs(float(regla.get("importe") or 0))
    r_desde = max(desde, _d(regla["desde"])) if regla.get("desde") else desde
    r_hasta = min(hasta, _d(regla["hasta"])) if regla.get("hasta") else hasta
    fechas = []
    if tipo == "unica":
        f = _d(regla["fecha"])
        if r_desde <= f <= r_hasta:
            fechas.append(f)
    elif tipo == "diaria":
        d = r_desde
        while d <= r_hasta:
            if cal.habil(d):
                fechas.append(d)
            d += dt.timedelta(days=1)
    elif tipo == "semanal":
        ds = int(regla.get("dia_semana", 0))
        d = r_desde
        while d <= r_hasta:
            if d.weekday() == ds:
                fechas.append(cal.proximo_habil(d))
            d += dt.timedelta(days=1)
    else:  # mensual / quincenal
        meses = regla.get("meses")
        a, m = r_desde.year, r_desde.month
        while dt.date(a, m, 1) <= r_hasta:
            if not meses or m in meses:
                dias = []
                if regla.get("dia_habil"):
                    dias.append(cal.n_habil_del_mes(a, m, int(regla["dia_habil"])))
                else:
                    dia = int(regla.get("dia", 10))
                    ult = (dt.date(a + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)).day
                    dias.append(cal.proximo_habil(dt.date(a, m, min(dia, ult))))
                    if tipo == "quincenal":
                        dias.append(cal.proximo_habil(dt.date(a, m, min(dia + 15, ult))))
                fechas += [f for f in dias if r_desde <= f <= r_hasta]
            a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    signo = CONCEPTO.get(regla["concepto"], {}).get("signo", -1)
    reparto = {str(k): float(v) for k, v in (regla.get("reparto") or {}).items() if float(v or 0) > 0}
    tot = sum(reparto.values())
    reparto = {k: v / tot for k, v in reparto.items()} if tot else {str(regla.get("sucursal") or SUCURSAL_CENTRAL): 1.0}
    prob = float(regla["prob"]) if regla.get("prob") not in (None, "") else 1.0
    out = []
    for f in fechas:
        for suc, w in reparto.items():
            out.append({
                "key": f"regla:{regla['id']}:{f.isoformat()}" + (f":{suc}" if len(reparto) > 1 else ""),
                "concepto": regla["concepto"], "fecha": f.isoformat(), "importe": signo * imp * w, "prob": prob,
                "contraparte": regla.get("contraparte", ""), "detalle": regla.get("nombre", "Regla recurrente"),
                "origen": "regla", "regla_id": regla["id"], "sucursal": suc,
                "cuenta": regla.get("cuenta") or CUENTA_DEFECTO.get(regla["concepto"]),
                "parte": f"{w:.0%} de la regla" if len(reparto) > 1 else None,
            })
    return out


# ------------------------------------------------------------------ proyección
def sumar_meses(d, n):
    a, m = divmod(d.month - 1 + n, 12)
    a, m = d.year + a, m + 1
    ult = (dt.date(a + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)).day
    return dt.date(a, m, min(d.day, ult))


def proyectar(foto, reglas=(), manuales=(), ajustes=None, parametros=None, horizonte=None):
    P = {**PARAMETROS_BASE, **(parametros or {})}
    ajustes = ajustes or {}
    cal = Calendario(P.get("feriados"))
    hoy = _d(foto["fecha"])
    if horizonte is None:
        horizonte = (sumar_meses(hoy, int(P.get("horizonte_meses") or HORIZONTE_MESES)) - hoy).days
    fin = hoy + dt.timedelta(days=horizonte - 1)
    tc = float(foto.get("tc") or P["tc"])
    atraso = int(P.get("atraso_clientes_dias", 0))
    recupero = P.get("recupero_vencidos", {})
    usar_modelo = bool(P.get("modelo_cobranza", True))
    uso_modelo = defaultdict(lambda: [0, 0.0])

    # 1. Juntar todas las partidas con su clave estable
    crudas = [dict(p, origen=p.get("origen", "sistema")) for p in foto.get("partidas", [])]
    for r in reglas:
        crudas += expandir_regla(r, hoy, fin, cal)
    for m in manuales:
        if m.get("activo", True):
            crudas.append(dict(m, key=f"manual:{m['id']}", origen="manual"))

    partidas, fuera, anuladas, revisar = [], [], [], []
    cal_prov = bool(P.get("calendario_proveedores", True))
    hist_prov = P.get("_historia_proveedores") or {}
    cuotas_cache = {}
    for p in crudas:
        p = dict(p)
        aj = ajustes.get(p["key"])
        p["sucursal"] = str(p.get("sucursal") or SUCURSAL_CENTRAL)
        p["cuenta"] = str(p.get("cuenta") or CUENTA_DEFECTO.get(p["concepto"], ""))
        p["importe_sistema"] = p.get("importe")
        p["fecha_sistema"] = p.get("fecha")
        if aj:
            if aj.get("anulado"):
                anuladas.append({**p, "ajuste": aj})
                continue
            for k in ("fecha", "importe", "prob", "nota"):
                if aj.get(k) not in (None, ""):
                    p[k] = aj[k]
            p["ajustado"] = True
            p["ajuste"] = aj
        if p.get("tabla") == "pbi_deuda_financiera" and "escala" not in p:   # foto vieja: la tabla está en miles
            esc = float(P.get("deuda_pbi_escala") or 1000)
            p["escala"] = esc
            for k in ("importe", "importe_usd"):
                if p.get(k) is not None:
                    p[k] = float(p[k]) * esc
        imp = float(p.get("importe") or 0)  # el signo viene de la fuente: una nota de crédito resta
        if p.get("moneda") == "USD" and p.get("importe_usd") is not None and not (aj and aj.get("importe") not in (None, "")):
            imp = float(p["importe_usd"]) * tc
        p["importe"] = imp
        p["prob"] = float(p["prob"]) if p.get("prob") not in (None, "") else 1.0
        f = _d(p["fecha"])
        if p["concepto"] == "cobranza_clientes" and p.get("origen") == "sistema" and not p.get("ajustado"):
            m = cobranza_modelo.fechas(p, f, hoy) if usar_modelo and f >= hoy else None
            if m:   # 10 fechas de igual peso; la probabilidad es la porción que el cliente cobra en caja
                fs = [cal.proximo_habil(x).isoformat() for x in m[0]]
                q = dict(p, fecha=fs[0], importe=imp / len(fs), prob=m[1], cuotas=fs, cuotas_de=len(fs), vencida=False,
                         modelo=m[2])
                (partidas if fs[0] <= fin.isoformat() else fuera).append(q)
                uso_modelo[m[2]][0] += 1
                uso_modelo[m[2]][1] += imp
                continue
            f = f + dt.timedelta(days=atraso)
        if (p["concepto"] == "proveedores" and cal_prov and p.get("origen") == "sistema" and not p.get("ajustado")):
            if f < hoy:
                h = hist_prov.get(str(p.get("tercero") or ""))
                lim = max(int(P.get("vencida_min_dias", 30)), (h or {}).get("atraso_p75", 0) + int(P.get("vencida_margen_dias", 15)))
                motivo = None
                if str(p.get("cuenta", "")).startswith("2.1.01.01.001.003"):
                    motivo = "cuenta de granos: se cancela con granos o liquidaciones, no por caja"
                elif h and h.get("clase") != "sin historia" and (hoy - f).days > lim:
                    motivo = (f"vencida hace {(hoy - f).days} días; al proveedor se le paga con atraso p75 de "
                              f"{h.get('atraso_p75', 0)} días ({h.get('clase')}): probable pago no aplicado")
                if motivo:
                    revisar.append(dict(p, vencida=True, motivo=motivo, dias_vencida=(hoy - f).days))
                    continue
            else:
                h = hist_prov.get(str(p.get("tercero") or ""))
                if h and h.get("dias_tolerados"):
                    f = f + dt.timedelta(days=int(h["dias_tolerados"]))
                    p["corrida_dias"] = int(h["dias_tolerados"])
        if (p["concepto"] == "cheques_propios" and p.get("origen") == "sistema" and not p.get("ajustado") and f < hoy
                and len([x for x in cal.habiles_desde(f, 40) if x < hoy]) > int(P.get("cheques_propios_vencidos_dias", 3))):
            revisar.append(dict(p, vencida=True, dias_vencida=(hoy - f).days,
                                motivo="cheque propio vencido: ya debitado (el ERP no actualizó el estado)"))
            continue
        p["vencida"] = f < hoy
        if f < hoy:
            pct, dias = recupero.get(p["concepto"], [1.0, 1])
            dias = max(1, int(dias))
            if dias not in cuotas_cache:
                cuotas_cache[dias] = [fh.isoformat() for fh in cal.habiles_desde(hoy, dias) if fh <= fin]
            cs = cuotas_cache[dias]
            if cs:
                partidas.append(dict(p, fecha=cs[0], importe=imp * pct / dias, cuotas=cs, cuotas_de=dias,
                                     reparto=f"vencida: {len(cs)} cuotas de {dias}"))
            continue
        f = cal.proximo_habil(f)
        p["fecha"] = f.isoformat()
        (partidas if f <= fin else fuera).append(p)

    # 1b. Ritmo observado de pago por proveedor (07/11/2026): a ningún proveedor se le paga en un mes más que el máximo
    #     mensual que se le pagó en los últimos 12 meses (banco + cheques propios + endosos; servicio._ritmo_proveedores).
    #     Lo que excede pasa al mes siguiente (sigue siendo deuda). El mes de la foto se prorratea por los días hábiles que
    #     quedan. Proveedores sin historia: sin tope. Motivo: la cuenta corriente vence en bloque (campaña, saldos no
    #     aplicados) y la proyección pagaba en 5 semanas 3,7 veces lo que se paga por mes.
    ritmo = P.get("_ritmo_proveedores") or {}
    ritmo_info = {"aplicado": bool(ritmo) and bool(P.get("ritmo_proveedores", True)), "diferido_usd": {}}
    if ritmo_info["aplicado"]:
        fac = float(P.get("ritmo_factor", 1.0))
        flujo = defaultdict(lambda: defaultdict(float))   # tercero -> fecha -> importe (ARS, negativo)
        modelo = {}
        resto = []
        for p in partidas:
            t = str(p.get("tercero") or "")
            if p["concepto"] == "proveedores" and p.get("origen") == "sistema" and not p.get("ajustado") and t in ritmo:
                for f in p.get("cuotas") or (p["fecha"],):
                    flujo[t][f] += p["importe"] * p["prob"]
                if t not in modelo or abs(p["importe"]) > abs(modelo[t]["importe"]):
                    modelo[t] = p
            else:
                resto.append(p)
        habiles_mes = {}

        def hab(ym):
            if ym not in habiles_mes:
                a, m = int(ym[:4]), int(ym[5:7])
                d0 = dt.date(a, m, 1)
                d1 = dt.date(a + (m == 12), m % 12 + 1, 1)
                habiles_mes[ym] = [d0 + dt.timedelta(days=i) for i in range((d1 - d0).days) if cal.habil(d0 + dt.timedelta(days=i))]
            return habiles_mes[ym]
        ym0 = hoy.isoformat()[:7]
        frac0 = len([d for d in hab(ym0) if d >= hoy]) / max(1, len(hab(ym0)))
        for t, serie in flujo.items():
            tope = float(ritmo[t]) * fac * tc
            por_mes = defaultdict(dict)
            for f, v in serie.items():
                por_mes[f[:7]][f] = v
            meses = sorted(por_mes)
            carry, ym, nuevo, dif = 0.0, meses[0], defaultdict(float), {}
            while ym <= fin.isoformat()[:7] and (ym <= meses[-1] or carry < -1):
                t_mes = tope * (frac0 if ym == ym0 else 1.0)
                propio = por_mes.get(ym, {})
                total = sum(propio.values()) + carry
                if total >= -t_mes - 1:          # entra en el tope: se paga lo propio y lo arrastrado
                    for f, v in propio.items():
                        nuevo[f] += v
                    if carry:
                        ds = [d.isoformat() for d in hab(ym) if hoy <= d <= fin] or [max(propio) if propio else None]
                        for f in ds:
                            if f:
                                nuevo[f] += carry / len(ds)
                    carry = 0.0
                else:                            # se paga hasta el tope, en proporción a lo que vence cada día
                    k = -t_mes / total
                    for f, v in propio.items():
                        nuevo[f] += v * k
                    if carry:
                        ds = [d.isoformat() for d in hab(ym) if hoy <= d <= fin]
                        for f in ds:
                            nuevo[f] += carry * k / len(ds)
                    carry = total * (1 - k)
                    dif[ym] = carry
                a, m = int(ym[:4]), int(ym[5:7])
                ym = f"{a + (m == 12)}-{m % 12 + 1:02d}"
            if dif:
                ritmo_info["diferido_usd"][t] = {"nombre": modelo[t].get("contraparte"), "tope_mes_usd": float(ritmo[t]) * fac,
                                                 "diferido_por_mes_usd": {k: v / tc for k, v in dif.items()},
                                                 "fuera_horizonte_usd": carry / tc}
            if carry < -1:
                fuera.append(dict(modelo[t], key=f"ritmo:{t}:resto", fecha=fin.isoformat(), importe=carry, prob=1.0, cuotas=None))
            base_p = modelo[t]
            for f, v in nuevo.items():
                if abs(v) > 0.5 and f <= fin.isoformat():
                    resto.append(dict(base_p, key=f"ritmo:{t}:{f}", fecha=f, importe=v, prob=1.0, cuotas=None, cuotas_de=None,
                                      vencida=False, detalle=f"Pagos a {base_p.get('contraparte')} al ritmo observado "
                                                             f"(tope {float(ritmo[t]) * fac / 1e6:.2f} M USD/mes)",
                                      reparto="ritmo observado"))
        partidas = resto

    # 1c. Ritmo TOTAL de pago a proveedores (07/11/2026, contraste de est_20261107_nov): entre el 26/10 y el 6/11 se pagaron
    #     2,82 M USD y la v2 estimaba 10,55 aun con el tope por proveedor (los máximos de cada uno no coinciden en el mismo
    #     mes). El total mensual (banco + endosos) no supera `_ritmo_total_usd_mes` (promedio de 12 meses,
    #     servicio._ritmo_total); el exceso pasa al mes siguiente, a prorrata de cada proveedor, y se vuelve a topear.
    tot_mes = float(P.get("_ritmo_total_usd_mes") or 0) * float(P.get("ritmo_total_factor", 1.0))
    ritmo_info["total"] = {"aplicado": bool(tot_mes) and bool(P.get("ritmo_total", True)), "tope_usd_mes": tot_mes,
                           "diferido_usd": {}}
    if ritmo_info["total"]["aplicado"]:
        atom = defaultdict(lambda: defaultdict(float))     # tercero -> fecha -> importe
        modelo2, resto = {}, []
        for p in partidas:
            if p["concepto"] == "proveedores" and p.get("origen") == "sistema" and not p.get("ajustado"):
                t = str(p.get("tercero") or p.get("contraparte") or "")
                for f in p.get("cuotas") or (p["fecha"],):
                    atom[t][f] += p["importe"] * p["prob"]
                if t not in modelo2 or abs(p["importe"]) > abs(modelo2[t]["importe"]):
                    modelo2[t] = p
            else:
                resto.append(p)
        hab_m = {}

        def habm(ym):
            if ym not in hab_m:
                a, m = int(ym[:4]), int(ym[5:7])
                d0 = dt.date(a, m, 1)
                d1 = dt.date(a + (m == 12), m % 12 + 1, 1)
                hab_m[ym] = [x.isoformat() for x in (d0 + dt.timedelta(days=i) for i in range((d1 - d0).days))
                             if cal.habil(x) and hoy <= x <= fin]
            return hab_m[ym]
        ym0 = hoy.isoformat()[:7]
        a0, m0 = int(ym0[:4]), int(ym0[5:7])
        d0_ = dt.date(a0, m0, 1)
        d1_ = dt.date(a0 + (m0 == 12), m0 % 12 + 1, 1)
        todos0 = [d0_ + dt.timedelta(days=i) for i in range((d1_ - d0_).days) if cal.habil(d0_ + dt.timedelta(days=i))]
        frac0 = len(habm(ym0)) / max(1, len(todos0))
        meses = sorted({f[:7] for s_ in atom.values() for f in s_})
        nuevo = defaultdict(lambda: defaultdict(float))
        carry = defaultdict(float)                        # tercero -> deuda que pasa al mes siguiente
        ym = meses[0] if meses else ym0
        ult = fin.isoformat()[:7]
        while ym <= ult:
            ds = habm(ym)
            propio = {t: {f: v for f, v in s_.items() if f[:7] == ym} for t, s_ in atom.items()}
            total = sum(sum(x.values()) for x in propio.values()) + sum(carry.values())
            tope = tot_mes * tc * (frac0 if ym == ym0 else 1.0)
            k = 1.0 if total >= -tope - 1 else -tope / total
            nuevo_carry = defaultdict(float)
            for t in set(propio) | set(carry):
                for f, v in propio.get(t, {}).items():
                    nuevo[t][f] += v * k
                c = carry.get(t, 0.0)
                if c and ds:
                    for f in ds:
                        nuevo[t][f] += c * k / len(ds)
                resto_t = (sum(propio.get(t, {}).values()) + c) * (1 - k)
                if resto_t < -0.5:
                    nuevo_carry[t] = resto_t
            if k < 1:
                ritmo_info["total"]["diferido_usd"][ym] = sum(nuevo_carry.values()) / tc
            carry = nuevo_carry
            a, m = int(ym[:4]), int(ym[5:7])
            ym = f"{a + (m == 12)}-{m % 12 + 1:02d}"
        ritmo_info["total"]["fuera_horizonte_usd"] = sum(carry.values()) / tc
        for t, c in carry.items():
            fuera.append(dict(modelo2[t], key=f"ritmo_total:{t}:resto", fecha=fin.isoformat(), importe=c, prob=1.0, cuotas=None))
        for t, serie in nuevo.items():
            b = modelo2[t]
            for f, v in serie.items():
                if abs(v) > 0.5 and f <= fin.isoformat():
                    resto.append(dict(b, key=f"pago:{t}:{f}", fecha=f, importe=v, prob=1.0, cuotas=None, cuotas_de=None,
                                      vencida=False, reparto="ritmo observado",
                                      detalle=f"Pagos a {b.get('contraparte')} al ritmo observado (por proveedor y total)"))
        partidas = resto

    # 2. Serie diaria
    saldo0 = sum(float(x.get("saldo") or 0) for x in foto.get("disponible", []))
    colchon = float(P["colchon_minimo"])
    linea = float(P["linea_credito"])
    por_dia = defaultdict(list)
    for p in partidas:
        for f in p.get("cuotas") or (p["fecha"],):
            por_dia[f].append(p)

    dias, saldo, minimo = [], saldo0, None
    acum_conc = defaultdict(float)
    for i in range(horizonte):
        d = hoy + dt.timedelta(days=i)
        ds = d.isoformat()
        conc = defaultdict(float)
        for p in por_dia.get(ds, []):
            conc[p["concepto"]] += p["importe"] * p["prob"]
        ing = sum(v for v in conc.values() if v > 0)
        egr = -sum(v for v in conc.values() if v < 0)
        ini = saldo
        saldo = ini + ing - egr
        for k, v in conc.items():
            acum_conc[k] += v
        necesidad = max(0.0, colchon - saldo)
        dia = {
            "fecha": ds, "habil": cal.habil(d), "semana": i // 7 + 1,
            "saldo_inicial": ini, "ingresos": ing, "egresos": egr, "neto": ing - egr,
            "saldo_final": saldo, "conceptos": dict(conc), "n_partidas": len(por_dia.get(ds, [])),
            "necesidad": necesidad, "excedente": max(0.0, saldo - colchon),
            "con_linea": saldo + linea,
            "estado": "ok" if saldo >= colchon else ("linea" if saldo + linea >= colchon else "deficit"),
        }
        dias.append(dia)
        if minimo is None or saldo < minimo["saldo_final"]:
            minimo = dia

    semanas = []
    for w in range(horizonte // 7 + (1 if horizonte % 7 else 0)):
        ds_ = dias[w * 7:(w + 1) * 7]
        if not ds_:
            break
        conc = defaultdict(float)
        for x in ds_:
            for k, v in x["conceptos"].items():
                conc[k] += v
        semanas.append({
            "semana": w + 1, "desde": ds_[0]["fecha"], "hasta": ds_[-1]["fecha"],
            "saldo_inicial": ds_[0]["saldo_inicial"], "saldo_final": ds_[-1]["saldo_final"],
            "ingresos": sum(x["ingresos"] for x in ds_), "egresos": sum(x["egresos"] for x in ds_),
            "conceptos": dict(conc), "saldo_minimo": min(x["saldo_final"] for x in ds_),
            "necesidad_max": max(x["necesidad"] for x in ds_),
        })

    # 3. Cierre (debe dar cero) y cascada
    total_flujo = sum(acum_conc.values())
    cierre = {
        "saldo_inicial": saldo0, "flujo": total_flujo, "saldo_final": saldo,
        "diferencia": round(saldo0 + total_flujo - saldo, 2),
        "por_concepto": {k: acum_conc.get(k, 0.0) for k in CONCEPTO},
    }

    # 4. Granos: posición diaria en toneladas y valor
    granos = posicion_granos(foto, partidas, P, hoy, horizonte, tc)

    # 5. Posición financiera ampliada del día 0
    pendientes = defaultdict(float)
    for p in partidas + fuera:
        pendientes[p["concepto"]] += p["importe"] * p["prob"] * len(p.get("cuotas") or (1,))
    posicion = {
        "disponible": saldo0,
        "cheques_cartera": pendientes["cheques_cartera"] + pendientes["cheques_depositados"],
        "cobranza_clientes": pendientes["cobranza_clientes"],
        "granos_valorizados": granos["valor_hoy_ars"],
        "cheques_propios": pendientes["cheques_propios"],
        "proveedores": pendientes["proveedores"],
        "deuda_financiera": pendientes["deuda_financiera"],
    }
    posicion["neta"] = sum(posicion.values())

    return {
        "fecha": hoy.isoformat(), "hasta": fin.isoformat(), "tc": tc,
        "parametros": {"colchon_minimo": colchon, "linea_credito": linea, "atraso_clientes_dias": atraso},
        "dias": dias, "semanas": semanas, "cierre": cierre, "minimo": minimo,
        "dias_deficit": [x["fecha"] for x in dias if x["estado"] == "deficit"],
        "dias_bajo_colchon": [x["fecha"] for x in dias if x["saldo_final"] < colchon],
        "habiles": [h.isoformat() for h in cal.habiles_desde(hoy, max([30] + list(cuotas_cache)))],
        "necesidad_maxima": max((x["necesidad"] for x in dias), default=0.0),
        "partidas": sorted(partidas, key=lambda p: (p["fecha"], p["concepto"])),
        "fuera_horizonte": len(fuera), "anuladas": anuladas,
        "ritmo_proveedores": dict(ritmo_info, fuera_horizonte_usd=sum(x["fuera_horizonte_usd"] for x in ritmo_info["diferido_usd"].values())),
        "proveedores_revisar": {"aplicado": cal_prov and bool(hist_prov), "n": len(revisar),
                                "importe": sum(x["importe"] for x in revisar),
                                "partidas": sorted(revisar, key=lambda x: x["importe"])},
        "granos": granos, "posicion": posicion,
        "modelo_cobranza": dict(cobranza_modelo.info() or {}, aplicado=usar_modelo,
                                uso={k: {"n": v[0], "importe": v[1]} for k, v in uso_modelo.items()}) if usar_modelo else None,
        "conceptos": CONCEPTOS, "jerarquia": JERARQUIA, "horizonte_dias": horizonte,
        "sucursales": {SUCURSAL_CENTRAL: "Administración central", **{str(k): v for k, v in (foto.get("sucursales") or {}).items()}},
        "plan": foto.get("plan") or {},
    }


def posicion_granos(foto, partidas, P, hoy, horizonte, tc):
    precios = dict(P.get("precios_granos_usd_tn", {}))
    fuente_precio = {g: "parámetro" for g in precios}
    for g, v in (foto.get("precios_pizarra") or {}).items():  # pizarra de la base, sólo si está al día
        precios[g] = v["usd_tn"]
        fuente_precio[g] = f"pizarra {v.get('fecha')}"
    fijo_ars = sum(float(g.get("valor_ars") or 0) for g in foto.get("granos", []))
    stock = defaultdict(float)
    for g in foto.get("granos", []):
        stock[g["grano"]] += float(g.get("tn") or 0)
    mov = defaultdict(lambda: defaultdict(float))  # fecha -> grano -> tn
    for p in partidas:
        if p.get("grano") and p.get("tn"):
            tn = float(p["tn"])
            # venta de granos: sale stock; entrega de canje a recibir: entra stock (como el original: una vez por cuota)
            for f in p.get("cuotas") or (p["fecha"],):
                mov[f][p["grano"]] += -abs(tn) if p["concepto"] == "venta_granos" else abs(tn)
    for g in foto.get("granos_a_recibir", []):
        f = max(_d(g["fecha"]), hoy).isoformat()
        mov[f][g["grano"]] += float(g.get("tn") or 0)
    granos = sorted(set(stock) | {g for m in mov.values() for g in m} | set(precios))
    serie, cur = [], dict(stock)
    for i in range(horizonte):
        ds = (hoy + dt.timedelta(days=i)).isoformat()
        for g, tn in mov.get(ds, {}).items():
            cur[g] = cur.get(g, 0.0) + tn
        valor = sum(cur.get(g, 0) * float(precios.get(g, 0)) for g in granos) + fijo_ars / tc
        serie.append({"fecha": ds, "tn": {g: cur.get(g, 0.0) for g in granos}, "valor_usd": valor, "valor_ars": valor * tc})
    valor_hoy = sum(stock.get(g, 0) * float(precios.get(g, 0)) for g in granos) + fijo_ars / tc
    return {
        "granos": granos, "precios": precios, "fuente_precio": fuente_precio, "valor_fijo_ars": fijo_ars, "stock_hoy": dict(stock),
        "valor_hoy_usd": valor_hoy, "valor_hoy_ars": valor_hoy * tc, "serie": serie,
        "detalle": foto.get("granos", []),
    }
