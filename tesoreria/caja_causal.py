"""Tesorería · Caja por causa (07/11/2026).

Proyecta el SALDO DE BANCOS día por día desde los documentos de cada módulo y el comportamiento REAL de cada
contraparte, no desde saldos contables, promedios ni el presupuesto tomado al pie de la letra.

Lo que mostró el ERP (12 a 30 meses) y por qué la v1–v3 se equivocaban:
  · De lo facturado por los proveedores, sólo la mitad se cancela con órdenes de pago; la otra mitad con notas de
    crédito, anticipos ya pagados y ajustes. Y dentro de las órdenes de pago, el 41 % son cheques y cupones de clientes
    endosados y el 35 % NC, compensaciones y canje: sólo ≈ 24 % sale del banco (transferencia o cheque propio).
  · Los clientes pagan con cheques (34 %, a 25 días), cupones de tarjeta agro (16 %) y granos (18 %): casi todo eso se
    endosa a proveedores. Al banco llega la transferencia (19 %) y los cheques que no se endosan.
  · Una factura de cliente vencida hace más de 30 días casi no se cobra (3 % de lo facturado se cobra después);
    una de proveedor vencida hace más de 30 días casi no se paga por orden de pago.
Por eso el modelo trabaja con dos bolsas, BANCO y CARTERA (cheques y cupones de terceros), y con la curva real de
cobro o pago de cada contraparte respecto del vencimiento, condicionada a que el comprobante hoy sigue abierto.

Capas, de más a menos cierta:
  CIERTO        instrumento con fecha: cheques propios emitidos (subdiario de bancos, fecha de débito), cheques de
                terceros en cartera que se depositan, deuda financiera, liquidaciones de granos.
  COMPROMETIDO  facturas abiertas (cuentas corrientes) × curva real de su cliente o proveedor × cómo paga o cobra
                (transferencia, cheque a N días, cupón, granos, endoso, sin caja). Los pagos van en las CORRIDAS DE
                PAGO (dos días por semana, editables).
  ESTIMADO      lo que todavía no tiene documento: caja real del mismo mes del año anterior (clientes, proveedores,
                sueldos, impuestos, gastos) × crecimiento (presupuesto × cumplimiento real, o la tendencia de los
                últimos 3 meses), menos lo que ya explica la capa COMPROMETIDO.

Liquidez: si el saldo cae bajo la caja mínima, se corren los cheques de los proveedores que ya aceptaron atrasos
(historia_pagos «tolera») y se informa lo que falta y cómo cubrirlo.

    actualizar()          corre caja_causal.sql (≈ 40 s) y guarda el comportamiento
    calcular(par, fecha)  la proyección (USD) para la vista «Caja por causa»; `fecha` = otra foto (backtest)
    congelar(id, par)     guarda la proyección en datos/tesoreria_estimaciones/causal_<id>.json
    contrastar(id)        la compara con el movimiento real de los bancos (directo_real3)
"""
from __future__ import annotations

import datetime as dt
import heapq
import json
import pathlib
from collections import defaultdict

from . import calculo, servicio as S

RAIZ = pathlib.Path(__file__).resolve().parents[1]
SQL = pathlib.Path(__file__).resolve().parent / "caja_causal.sql"
DIR_EST = RAIZ / "datos" / "tesoreria_estimaciones"

PAGO = {"CHE": "cheque", "CH3": "cartera", "TAR": "cartera", "DEP": "banco", "MB": "banco", "EFE": "banco", "TRF": "banco"}
COBRO = {"CH3": "cheque", "TAR": "tarjeta", "DEP": "banco", "TRF": "banco", "EFE": "banco", "MB": "banco", "CER": "granos"}
# tramos de días respecto del vencimiento (− antes, + después) para las curvas reales de cobro y pago
TRAMOS = [(-400, -30), (-30, -15), (-15, -5), (-5, 5), (5, 15), (15, 30), (30, 60), (60, 90), (90, 120), (120, 180),
          (180, 270), (270, 365), (365, 540)]

DEF = {
    "horizonte_dias": 182,
    "dias_pago": [1, 3],            # corridas de pago: martes y jueves (0 = lunes)
    "modo_pagos": "realidad",       # realidad (como se viene pagando) | politica (todo en la corrida previa al vencimiento)
    "cheque_al_vencimiento": False, # pagar con cheque propio fechado al vencimiento lo que hoy va por transferencia
    "plan_vencidas_semanas": 6,     # en «política»: lo vencido dentro de la tolerancia se reparte en estas semanas
    "caja_minima_usd": None,        # None: la de Tesorería › Parámetros
    "incluir_caja": False,          # sumar efectivo, caja de seguridad y fondos a rendir al saldo de bancos
    "cumplimiento": None,           # None: automático (facturado / presupuesto, últimos 3 meses cerrados)
    "presupuesto_version": 5,
    "crecimiento": "historia",      # historia: ½ (mismo mes del año anterior × tendencia de 12 meses) + ½ (promedio de los
                                    # últimos 3 meses): el de menor error en la prueba contra 22 meses de caja real (APRENDIZAJE H17)
                                    # | presupuesto: presupuesto × cumplimiento contra lo facturado y comprado el año anterior
    "estimado": True,
    "ajustar_liquidez": True,
    "tolerancia_max": 30,
    "acreditacion_dias": 1,
    "rampa_ventas_dias": 30,        # la cobranza de ventas nuevas arranca en 0 el día de la foto y llega al ritmo normal en
                                    # estos días (una factura que todavía no existe no se cobra mañana). Prueba 22/10 y 26/10.
    "saldos_banco": {},             # {cuenta: USD} saldo del homebanking (reemplaza al contable)
    "min_hist_usd": 30000,          # menos historia que esto: curva y mezcla de toda la empresa (con mezcla ponderada)
    "puntual_min_usd": 500000,      # pago puntual: un proveedor, un mes, por banco, ≥ este monto y ≥ «puntual_veces» × su
    "puntual_veces": 4,             # mediana mensual (26 meses). Su exceso sobre la mediana sale de la base del pronóstico
                                    # (ej.: Corteva oct-26 2,14 M por transferencia, cuando siempre paga con endosos o canje)
}

CONCEPTOS = [
    ("chp", "cierto", "Cheques propios ya emitidos (se debitan)", True),
    ("deuda", "cierto", "Deuda financiera: vencimientos", True),
    ("cartera_dep", "cierto", "Cheques de terceros en cartera que se depositan", True),
    ("granos", "cierto", "Liquidaciones de granos a cobrar (corredores)", True),
    ("cob_banco", "comprometido", "Clientes: transferencias de facturas emitidas", True),
    ("cob_cheque_dep", "comprometido", "Clientes: cheques a recibir que se depositan", True),
    ("prov_transf", "comprometido", "Proveedores: transferencias en las corridas", True),
    ("prov_cheque", "comprometido", "Proveedores: cheques propios de las corridas (débito a su fecha)", True),
    ("vta_nueva", "estimado", "Clientes: transferencias de ventas nuevas", True),
    ("vta_nueva_chq", "estimado", "Clientes: cheques y cupones de ventas nuevas que se depositan", True),
    ("cpra_nueva", "estimado", "Proveedores: transferencias de compras nuevas y anticipos", True),
    ("cpra_nueva_chp", "estimado", "Proveedores: cheques propios de compras nuevas (débito)", True),
    ("sue", "estimado", "Sueldos y cargas sociales", True),
    ("fis", "estimado", "Impuestos", True),
    ("gas", "estimado", "Gastos pagados por caja y banco", True),
    ("otr", "estimado", "Otros movimientos", True),
    ("m_cartera_in", "memo", "Entran a cartera: cheques de clientes", False),
    ("m_cupon_in", "memo", "Entran a cartera: cupones de tarjeta agro", False),
    ("m_endoso", "memo", "Endosos a facturas de proveedores (en las corridas)", False),
    ("m_endoso_nuevas", "memo", "Endosos a compras que todavía no tienen factura", False),
    ("m_endoso_aplicado", "memo", "Endosos aplicados a mano (cheque → factura)", False),
    ("m_deposito", "memo", "Salen de cartera al banco (depósitos)", False),
    ("m_sincaja", "memo", "Proveedores: dentro de la orden de pago, sin caja (NC, compensación, canje)", False),
    ("m_granos", "memo", "Clientes que pagan con granos (certificados)", False),
    ("m_faltante_cartera", "memo", "Endosos que no alcanzó la cartera (pasan a cheque propio)", False),
]
CARTERA_POOL = ("m_cartera_in", "m_cupon_in", "m_endoso", "m_endoso_nuevas", "m_endoso_aplicado", "m_deposito")
# concepto → familia real de la contrapartida en el mayor de bancos (directo_real3), para el contraste
FAM_REAL = {"cob_banco": "CLI", "vta_nueva": "CLI", "granos": "CLI", "cob_cheque_dep": "VAL", "cartera_dep": "VAL",
            "vta_nueva_chq": "VAL", "prov_transf": "PRO", "cpra_nueva": "PRO", "chp": "CPR", "prov_cheque": "CPR",
            "cpra_nueva_chp": "CPR", "deuda": "FIN", "sue": "SUE", "fis": "FIS", "gas": "GAS", "otr": "OTR"}
FAM_REAL_DE = {"VALC": "VAL", "VALR": "VAL", "VALT": "CLI", "VTA": "CLI", "GC": "CLI", "CER": "CLI", "GP": "PRO"}
FAM_NOMBRE = {"CLI": "Clientes: transferencias (directas y por recibo) y granos", "VAL": "Cheques y cupones de terceros depositados",
              "PRO": "Proveedores: transferencias", "CPR": "Cheques propios debitados", "FIN": "Préstamos y deuda financiera",
              "SUE": "Sueldos y cargas", "FIS": "Impuestos", "GAS": "Gastos", "OTR": "Otros",
              "INV": "Movimientos con inversiones (no se estiman)"}
NOMBRE = {c[0]: c[2] for c in CONCEPTOS}
CAPA = {c[0]: c[1] for c in CONCEPTOS}
EN_BANCO = {c[0]: c[3] for c in CONCEPTOS}
FAM = {"sue": "SUE", "fis": "FIS", "gas": "GAS", "otr": "OTR"}
DIA = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def _D():
    from . import directo
    return directo


def _d(s) -> dt.date:
    return s if isinstance(s, dt.date) else dt.date.fromisoformat(str(s)[:10])


def _ym_mas(ym: str, k: int) -> str:
    a, m = int(ym[:4]), int(ym[5:7]) - 1 + k
    return f"{a + m // 12}-{m % 12 + 1:02d}"


def _fd(s) -> str:
    return f"{str(s)[8:10]}/{str(s)[5:7]}"


def _pct(x) -> str:
    return f"{round(100 * x):d} %"


def _musd(x) -> str:
    x = abs(x)
    return f"{x / 1e6:.2f} M USD".replace(".", ",") if x >= 1e6 else f"{x / 1e3:.0f} mil USD"


def _tramo(d: int):
    for i, (lo, hi) in enumerate(TRAMOS):
        if d < hi:
            return i
    return None


# ------------------------------------------------------------------------------------------- comportamiento (ERP)
def _curvas(facturas, aplic):
    """Parte de lo facturado que se cobró (pagó) en cada tramo de días respecto del vencimiento, por contraparte y total."""
    fac = {int(x["id"]): x for x in facturas}
    tot, n = defaultdict(float), defaultdict(int)
    col = defaultdict(lambda: [0.0] * len(TRAMOS))
    for x in facturas:
        u = float(x["usd"] or 0.0)
        tot[str(x["k"])] += u
        tot["_todos"] += u
        n[str(x["k"])] += 1
        n["_todos"] += 1
    for a in aplic:
        f = fac.get(int(a["id"]))
        if not f or not a["f"]:
            continue
        i = _tramo((_d(a["f"]) - _d(f["fv"])).days)
        if i is None:
            continue
        col[str(f["k"])][i] += float(a["usd"] or 0.0)
        col["_todos"][i] += float(a["usd"] or 0.0)
    out = {}
    for k, c in col.items():
        t = tot.get(k, 0.0)
        if t <= 0:
            continue
        p = [max(0.0, v / t) for v in c]
        s = sum(p)
        if s > 1:
            p = [v / s for v in p]
        out[k] = {"p": [round(v, 5) for v in p], "usd": round(t), "n": n[k]}
    return out


def _pago_banco_mes(filas, a_usd) -> dict:
    """{proveedor: {ym: USD pagado por banco}} desde las órdenes de pago."""
    out = defaultdict(lambda: defaultdict(float))
    for x in filas:
        out[str(x["prv"])][x["ym"]] += float(x["usd"] or 0.0) + a_usd(float(x["ars"] or 0.0), x["ym"])
    return {k: {m: round(v) for m, v in d.items()} for k, d in out.items()}


def _puntuales(C: dict, P: dict, ym0: str) -> dict:
    """Pagos puntuales a proveedores por banco: {ym: {"usd": exceso total, "det": [(proveedor, monto, mediana)]}}.
    Puntual = un proveedor en un mes cerrado paga por banco ≥ puntual_min_usd y ≥ puntual_veces × su mediana mensual."""
    pbm = C.get("pago_banco_mes") or {}
    meses = sorted({m for d in pbm.values() for m in d if m < ym0})
    out = {}
    if not meses:
        return out
    nom = C.get("nombres_prov") or {}
    for prv, d in pbm.items():
        xs = sorted(d.get(m, 0.0) for m in meses)
        med = xs[len(xs) // 2]
        for m in meses:
            v = d.get(m, 0.0)
            if v >= float(P["puntual_min_usd"]) and v >= float(P["puntual_veces"]) * med:
                o = out.setdefault(m, {"usd": 0.0, "det": []})
                o["usd"] += v - med
                o["det"].append((nom.get(prv, prv), round(v), round(med)))
    return out


def actualizar() -> dict:
    import db
    from . import fuentes
    Q = fuentes.leer_consultas(str(SQL))
    t0 = dt.datetime.now()
    with db.Sesion() as s:
        r = {k: s.filas(sql) for k, sql in Q.items()}
    tcm = {x["ym"]: float(x["tc"]) for x in r["cc_tc_mes"]}
    tc_ult = tcm[max(tcm)] if tcm else 1.0
    a_usd = lambda ars, ym: (ars or 0.0) / tcm.get(ym, tc_ult)

    pm, pz = defaultdict(lambda: defaultdict(float)), defaultdict(lambda: [0.0, 0.0])
    for x in r["cc_pago_mix"]:
        cat = PAGO.get(x["fp"], "sin_caja")
        v = abs(x["usd"] or 0.0) + abs(a_usd(x["ars"], x["ym"]))
        for k in (str(x["prv"]), "_todos"):
            pm[k][cat] += v
            if x["fp"] == "CHE" and x["imp_che"]:
                pz[k][0] += x["dias_x_imp"] or 0.0
                pz[k][1] += x["imp_che"] or 0.0
    prov = {}
    for k, m in pm.items():
        tot = sum(m.values())
        if tot > 0:
            prov[k] = {"usd": round(tot), "mix": {c: round(v / tot, 4) for c, v in m.items()},
                       "plazo_cheque": round(pz[k][0] / pz[k][1]) if pz[k][1] else None}
    cm, cz = defaultdict(lambda: defaultdict(float)), defaultdict(lambda: [0.0, 0.0])
    for x in r["cc_cobro_mix"]:
        cat = COBRO.get(x["fp"], "sin_caja")
        v = abs(a_usd(x["ars"], x["ym"]))
        for k in (str(x["cli"]), "_todos"):
            cm[k][cat] += v
            if x["fp"] == "CH3":
                cz[k][0] += a_usd(x["dias_x_imp"], x["ym"])
                cz[k][1] += v
    cli = {}
    for k, m in cm.items():
        tot = sum(m.values())
        if tot > 0:
            cli[k] = {"usd": round(tot), "mix": {c: round(v / tot, 4) for c, v in m.items()},
                      "plazo_cheque": round(cz[k][0] / cz[k][1]) if cz[k][1] else None}
    fac = defaultdict(lambda: {"bruto": 0.0, "neto": 0.0})
    for x in r["cc_facturado"]:
        u = abs(x["usd"] or 0.0)
        if x["t"] in ("FC", "ND"):
            fac[x["ym"]]["bruto"] += u
            fac[x["ym"]]["neto"] += u
        else:
            fac[x["ym"]]["neto"] -= u
    datos = {
        "calculado": t0.isoformat(timespec="seconds"), "segundos": round((dt.datetime.now() - t0).total_seconds(), 1),
        "prov": prov, "cli": cli,
        "curva_cli": _curvas(r["cc_cli_facturas"], r["cc_cli_aplic"]),
        "curva_prv": _curvas(r["cc_prv_facturas"], r["cc_prv_aplic"]),
        "facturado": {k: {"bruto": round(v["bruto"]), "neto": round(v["neto"])} for k, v in fac.items()},
        "comprado": {x["ym"]: round(float(x["usd"] or 0.0)) for x in r["cc_comprado"]},
        "chp": r["cc_chp_banco"], "tc_mes": tcm,
        "pago_banco_mes": _pago_banco_mes(r.get("cc_pago_banco_mes") or [], a_usd),
        "nombres_prov": {str(x["prv"]): x["nom"] for x in r["cc_nombres_prov"]},
    }
    _D()._tabla("causal_comportamiento", datos)
    return {"ok": True, "calculado": datos["calculado"], "segundos": datos["segundos"], "proveedores": len(prov),
            "clientes": len(cli), "cheques_propios": len(datos["chp"]),
            "curva_clientes": datos["curva_cli"].get("_todos"), "curva_proveedores": datos["curva_prv"].get("_todos")}


def comportamiento() -> dict | None:
    return _D()._tabla("causal_comportamiento")


def parametros_guardados() -> dict:
    return _D()._tabla("causal_parametros") or {}


def guardar_parametros(b: dict) -> dict:
    P = dict(parametros_guardados())
    for k, v in (b or {}).items():
        if k in DEF:
            P[k] = v
    _D()._tabla("causal_parametros", P)
    return P


_memo_ppto = {}


def _presupuesto(vid: int):
    try:
        import motor
        import ppto_servicio as PS
        v = PS._version(vid)
        if not v:
            return None
        clave = (vid, v.get("modificado"))
        if clave not in _memo_ppto:
            o = motor.calcular(v["supuestos"])
            _memo_ppto.clear()
            _memo_ppto[clave] = {"nombre": v["nombre"], "meses": list(o["meses"]),
                                 "ventas": [float(x) for x in o["ventas"]], "compras": [float(x) for x in o["compras"]]}
        return _memo_ppto[clave]
    except Exception:
        return None


# --------------------------------------------------------------------------------------------------- cálculo
class _Libro:
    """Movimientos con su causa (concepto → contraparte → comprobante), por día hábil. USD: + entra, − sale."""

    def __init__(self, dias):
        self.dias = dias
        self.idx = {d: i for i, d in enumerate(dias)}
        self.m = {}
        self.fuera = defaultdict(float)

    def dia(self, f):
        f = f if isinstance(f, str) else f.isoformat()
        if f <= self.dias[0]:
            return self.dias[0]
        if f in self.idx:
            return f
        for d in self.dias:
            if d >= f:
                return d
        return None

    def add(self, con, grupo, doc, fecha, usd, porque="", extra=None):
        if not usd or abs(usd) < 0.5:
            return None
        d = self.dia(fecha)
        if d is None:
            self.fuera[con] += usd
            return None
        k = (con, str(grupo or "—"), str(doc or ""), d)
        m = self.m.get(k)
        if m is None:
            m = self.m[k] = {"c": con, "g": k[1], "doc": k[2], "f": d, "v": 0.0, "p": porque}
            if extra:
                m.update(extra)
        m["v"] += usd
        return m


def _cond(p, edad):
    """Curva condicionada a que el comprobante sigue abierto a `edad` días del vencimiento: [(lo, hi, peso)], nunca."""
    rem = []
    for i, (lo, hi) in enumerate(TRAMOS):
        if hi <= edad:
            continue
        fr = 1.0 if lo >= edad else (hi - edad) / (hi - lo)
        if p[i] * fr > 0:
            rem.append((max(lo, edad), hi, p[i] * fr))
    nunca = max(0.0, 1.0 - sum(p))
    den = sum(w for *_, w in rem) + nunca
    if den <= 0:
        return [], 1.0
    return [(lo, hi, w / den) for lo, hi, w in rem], nunca / den


def _puntos(lo, hi):
    """Un tramo ancho se reparte en tres fechas para no amontonar todo en un día."""
    if hi - lo <= 12:
        return [((lo + hi) / 2, 1.0)]
    w = (hi - lo) / 3
    return [(lo + w / 2, 1 / 3), (lo + 1.5 * w, 1 / 3), (lo + 2.5 * w, 1 / 3)]


_memo_calc = {}


def calcular_memo() -> dict:
    """La proyección con los parámetros guardados, recalculada sólo si cambió la foto, el comportamiento o los parámetros
    (la usan el resumen de Dirección y el planificador: un solo número de caja)."""
    clave = json.dumps([list(S.fecha_ultima_foto() or []), (comportamiento() or {}).get("calculado"), parametros_guardados(),
                        endosos()],
                       sort_keys=True, default=str)
    if _memo_calc.get("k") != clave:
        _memo_calc.update(k=clave, r=calcular())
    return _memo_calc["r"]


def calcular(par: dict | None = None, fecha: str | None = None) -> dict:
    P = {**DEF, **parametros_guardados(), **{k: v for k, v in (par or {}).items() if k in DEF}}
    C = comportamiento()
    foto = S.foto_de(fecha) if fecha else S.ultima_foto()
    if not foto:
        return {"vacio": True, "mensaje": "Todavía no hay una foto de Tesorería."}
    SP = S.parametros()
    tc = float(foto["tc"])
    hoy = _d(foto["fecha"])
    fin = hoy + dt.timedelta(days=int(P["horizonte_dias"]))
    cal = calculo.Calendario(SP.get("feriados"))
    dias = [d.isoformat() for d in (hoy + dt.timedelta(days=i) for i in range((fin - hoy).days + 1)) if cal.habil(d)]
    L = _Libro(dias)
    avisos = []
    if not C or "curva_cli" not in C:
        return {"vacio": True, "mensaje": "Falta medir el comportamiento de clientes y proveedores: tocá «Actualizar comportamiento» (≈ 40 s, con VPN)."}
    minimo = float(P["min_hist_usd"])
    from . import historia_pagos
    HP = historia_pagos.leer() or {}
    nom_prv = C.get("nombres_prov", {})

    def curva(tipo, k):
        cs = C["curva_cli" if tipo == "cli" else "curva_prv"]
        g, x = cs.get("_todos"), cs.get(str(k))
        if not x or not g:
            return (x or g)["p"], 0.0, (x or g)
        w = x["usd"] / (x["usd"] + minimo)
        return [w * a + (1 - w) * b for a, b in zip(x["p"], g["p"])], w, x

    def mezcla(tipo, k, cats):
        base = C["cli" if tipo == "cli" else "prov"]
        g, x = base.get("_todos") or {"mix": {}, "plazo_cheque": 30}, base.get(str(k))
        w = x["usd"] / (x["usd"] + minimo) if x else 0.0
        m = {c: w * (x["mix"].get(c, 0.0) if x else 0.0) + (1 - w) * g["mix"].get(c, 0.0) for c in cats}
        t = sum(m.values()) or 1.0
        pl = (x or {}).get("plazo_cheque") if x and w >= 0.5 else None
        return {c: v / t for c, v in m.items()}, int(pl or g.get("plazo_cheque") or 30), w

    # ------------------------------------------------------------------ saldo inicial de bancos
    bancos, caja, inversiones = [], 0.0, 0.0
    sob = {str(k): float(v) for k, v in (P.get("saldos_banco") or {}).items() if v not in (None, "")} if not fecha else {}
    for x in foto.get("disponible", []):
        cod = str(x.get("cuenta") or "")
        usd = float(x["saldo"]) / tc
        if cod.startswith("1.1.01.02.001") or cod.startswith("1.1.01.02.002"):
            bancos.append({"cuenta": cod, "nombre": x.get("nombre"), "moneda": x.get("moneda"), "contable_usd": round(usd),
                           "usd": round(sob.get(cod, usd)), "editado": cod in sob})
        elif x.get("capa") == "IN" or cod.startswith("1.1.01.02.003") or cod.startswith("1.1.01.02.004") or cod.startswith("1.1.03"):
            inversiones += usd
        else:
            caja += usd
    bancos.sort(key=lambda b: -abs(b["usd"]))
    saldo0 = sum(b["usd"] for b in bancos) + (caja if P["incluir_caja"] else 0.0)
    caja_min = float(P["caja_minima_usd"]) if P.get("caja_minima_usd") not in (None, "") else         (float(SP.get("colchon_minimo") or 0.0) / tc or float(SP.get("colchon_minimo_usd") or 0.0))

    revisar = []
    # ------------------------------------------------------------------ CIERTO
    for x in (C.get("chp", []) if not fecha else []):
        f = _d(x["f"])
        usd = float(x["usd"]) if x.get("mon") == 2 and x.get("usd") else float(x["imp"]) / tc
        prv = str(x.get("prv") or 0)
        nom = nom_prv.get(prv) or ("Cuenta granos (productores)" if str(x["cod"]).endswith(".021") else f"Proveedor {prv}")
        if f < hoy and len([d for d in cal.habiles_desde(f, 40) if d < hoy]) > 3:
            revisar.append({"tipo": "Cheque propio vencido sin conciliar", "contraparte": nom, "doc": f"Cheque N° {x['nro']}",
                            "fecha": x["f"], "usd": -usd, "motivo": f"Se debitaba el {_fd(x['f'])} y no figura conciliado: ya se "
                            "debitó (falta conciliar) o se anuló. No se cuenta."})
            continue
        L.add("chp", nom, f"Cheque N° {x['nro']}", max(f, hoy), -usd,
              f"Cheque propio N° {x['nro']} emitido el {_fd(x['emi'])} contra la cuenta {x['cod']}: se debita el {_fd(x['f'])} "
              "(subdiario de bancos, fecha de acreditación; todavía no figura conciliado).")
    if fecha:   # backtest: los cheques propios de la foto (op_valores)
        for p in foto.get("partidas", []):
            if p["concepto"] == "cheques_propios" and _d(p["fecha"]) >= hoy:
                L.add("chp", p.get("contraparte"), p.get("detalle"), p["fecha"], float(p["importe"]) / tc, p.get("detalle") or "")
    cartera = []    # ítems: recibido, vence, usd, prob, capa, contraparte, doc, tipo, porque, usado

    for p in foto.get("partidas", []):
        f = _d(p.get("fecha"))
        usd = float(p["importe"]) / tc
        c = p["concepto"]
        if c == "deuda_financiera" and f >= hoy:
            L.add("deuda", p.get("contraparte") or "Deuda", p.get("detalle"), f, usd,
                  f"{p.get('detalle')}: vence el {_fd(p['fecha'])} (pbi_deuda_financiera). Ojo: el mayor muestra más préstamos "
                  "que esta tabla (5,3 M contra 3,2 M).")
        elif c == "venta_granos":
            if f < hoy - dt.timedelta(days=5):
                revisar.append({"tipo": "Granos a cobrar vencidos", "contraparte": p.get("contraparte"), "doc": p.get("detalle"),
                                "fecha": p["fecha"], "usd": usd, "motivo": "Liquidación de corredores vencida: confirmar si se cobró."})
            else:
                L.add("granos", p.get("contraparte"), p.get("detalle"), f, usd, f"{p.get('detalle')}, vence el {_fd(p['fecha'])} (ctacte_corredor).")
        elif c == "cheques_cartera":
            ve = _d(p.get("vence") or p["fecha"])
            if ve < hoy - dt.timedelta(days=5):
                revisar.append({"tipo": "Cheque de tercero vencido en cartera", "contraparte": p.get("contraparte"),
                                "doc": p.get("detalle"), "fecha": ve.isoformat(), "usd": usd,
                                "motivo": "Vencido hace más de 5 días y sigue en cartera: rechazado o movido sin registrar."})
            else:
                cartera.append({"key": p.get("key"), "vence_real": ve.isoformat(),
                                "recibido": dias[0], "vence": max(ve, hoy).isoformat(), "usd": usd, "prob": float(p.get("prob") or 1.0),
                                "capa": "cierto", "contraparte": p.get("contraparte"), "doc": p.get("detalle"), "tipo": "cheque",
                                "porque": f"{p.get('detalle')} en cartera hoy", "usado": 0.0})

    # ------------------------------------------------------------------ COMPROMETIDO: clientes
    cxc0 = defaultdict(list)
    for p in foto.get("partidas", []):
        if p["concepto"] == "cobranza_clientes" and p.get("origen", "sistema") == "sistema":
            cxc0[str(p.get("tercero") or p.get("contraparte"))].append(p)
    cxc, credito_cli = {}, 0.0
    for k, ps in cxc0.items():
        ab, sobra = _neto_fifo(ps, 1, tc)
        credito_cli += sobra
        if ab:
            cxc[k] = ab
    orden = sorted(cxc, key=lambda k: -sum(u for _, u in cxc[k]))
    detalle_cli = set(orden[:150])
    nunca_cli, tot_cli, cob_cli = 0.0, 0.0, defaultdict(float)
    for k in orden:
        ps = sorted(cxc[k], key=lambda x: -x[1])
        quien = ps[0][0].get("contraparte") or f"Cliente {k}"
        pc, wc, xc = curva("cli", k)
        mx, plazo, wm = mezcla("cli", k, ("banco", "cheque", "tarjeta", "granos"))
        hist = (f"Historia de {quien}: {xc['n']} facturas vencidas entre 18 y 30 meses atrás ({_musd(xc['usd'])}); "
                if wc >= 0.5 else "Poca historia propia: curva de toda la empresa; ")
        medios = ", ".join(f"{a} {_pct(b)}" for a, b in sorted(mx.items(), key=lambda z: -z[1]) if b >= 0.01)
        for j, (p, usd) in enumerate(ps):
            v = _d(p.get("vence") or p["fecha"])
            edad = (hoy - v).days
            tramos, nunca = _cond(pc, edad)
            tot_cli += usd
            nunca_cli += usd * nunca
            doc = p.get("detalle") if (k in detalle_cli and j < 8) else f"Otras {len(ps) - 8} facturas" if k in detalle_cli else "Facturas"
            grupo = quien if k in detalle_cli else "Otros clientes"
            por = (f"{p.get('detalle')}: vence{'ó' if edad > 0 else ''} el {_fd(v.isoformat())}"
                   f"{f' (hace {edad} días)' if edad > 0 else ''}. {hist}de lo que sigue abierto a esta altura se cobra el "
                   f"{_pct(1 - nunca)} (el resto no se cobra en 18 meses). Paga con: {medios}.") if doc == p.get("detalle") else \
                f"{hist}cobro según la curva real; paga con: {medios}."
            for lo, hi, w in tramos:
                for off, ww in _puntos(lo, hi):
                    f = v + dt.timedelta(days=round(off))
                    if f < hoy:
                        f = hoy
                    u = usd * w * ww
                    cob_cli[f.isoformat()[:7]] += u
                    for med, s in mx.items():
                        us = u * s
                        if us < 1:
                            continue
                        if med == "banco":
                            L.add("cob_banco", grupo, doc, f, us, por)
                        elif med == "cheque":
                            ve = f + dt.timedelta(days=plazo)
                            cartera.append({"recibido": L.dia(f) or "9999", "vence": ve.isoformat(), "usd": us, "prob": 0.97,
                                            "capa": "comprometido", "contraparte": grupo, "doc": doc, "tipo": "cheque",
                                            "porque": por + f" Cheque a {plazo} días: vence el {_fd(ve.isoformat())}.", "usado": 0.0})
                            L.add("m_cartera_in", grupo, doc, f, us, por + " Entra un cheque a cartera.")
                        elif med == "tarjeta":
                            cartera.append({"recibido": L.dia(f) or "9999", "vence": f.isoformat(), "usd": us, "prob": 1.0,
                                            "capa": "comprometido", "contraparte": grupo, "doc": doc, "tipo": "cupón",
                                            "porque": por + " Cupón de tarjeta agro.", "usado": 0.0})
                            L.add("m_cupon_in", grupo, doc, f, us, por + " Entra un cupón de tarjeta.")
                        else:
                            L.add("m_granos", grupo, doc, f, us, por + " Paga con granos.")

    # ------------------------------------------------------------------ COMPROMETIDO: proveedores → pagos a corridas
    dp = sorted({int(x) for x in (P.get("dias_pago") or [1, 3]) if 0 <= int(x) <= 4}) or [1, 3]
    corridas_d = [d for d in dias if _d(d).weekday() in dp] or dias[:1]

    def corrida_desde(f: str):
        for d in corridas_d:
            if d >= f:
                return d
        return None

    def corrida_antes(f: str):
        prev = [d for d in corridas_d if d <= f]
        return prev[-1] if prev else corridas_d[0]

    pagos = []
    nunca_prv, tot_prv = 0.0, 0.0
    cxp0 = defaultdict(list)
    for p in foto.get("partidas", []):
        if p["concepto"] == "proveedores":
            cxp0[str(p.get("tercero") or "")].append(p)
    cxp, credito_prv = {}, 0.0
    for k, ps in cxp0.items():
        ab, sobra = _neto_fifo(ps, -1, tc)
        credito_prv += sobra
        if ab:
            cxp[k] = ab
    cartera_ini = sum(it["usd"] for it in cartera if it["capa"] == "cierto")

    # ------------------------------------------------------------------ ENDOSOS APLICADOS A MANO (cheque de cartera → factura)
    # El cheque sale de la cartera el día del endoso (corrida previa al vencimiento de la factura, nunca antes de hoy) y la
    # factura baja en lo aplicado: ni el cheque se deposita ni la factura se paga por banco. Si el ERP ya registró la
    # orden de pago (el cheque no está en cartera o la factura ya no está abierta), la aplicación queda «cumplida».
    end_estado = []
    if not fecha:
        car_k = {it["key"]: it for it in cartera if it.get("key")}
        fac_id = {id(p): [prv, p, u] for prv, ps in cxp.items() for p, u in ps}
        fac_k = {x[1].get("key"): x for x in fac_id.values() if x[1].get("key")}
        for a in endosos():
            it, fx = car_k.get(a.get("cheque")), fac_k.get(a.get("factura"))
            if it is None or fx is None:
                end_estado.append({**a, "estado": "cumplida o vencida",
                                   "motivo": "El cheque ya no está en cartera" if it is None else "La factura ya no está abierta"})
                continue
            u = min(float(a["usd"]), it["usd"], fx[2])
            if u < 1:
                end_estado.append({**a, "estado": "sin saldo", "motivo": "El cheque o la factura ya no tienen saldo para aplicar"})
                continue
            it["usd"] -= u
            fx[2] -= u
            prvn = fx[1].get("contraparte") or nom_prv.get(fx[0]) or f"Proveedor {fx[0]}"
            vf = _d(fx[1].get("vence") or fx[1]["fecha"])
            prev = [d for d in dias if _d(d).weekday() in (P.get("dias_pago") or [1, 3]) and d <= vf.isoformat()]
            fe = prev[-1] if prev else dias[0]
            L.add("m_endoso_aplicado", prvn, it["doc"], fe, -u,
                  f"Aplicado a mano: {it['doc']} de {it['contraparte']} (vence el {_fd(it['vence_real'])}) a {fx[1].get('detalle')} "
                  f"de {prvn} (vence el {_fd(vf.isoformat())}). Sale de la cartera en la corrida del {_fd(fe)}; ni el cheque se "
                  "deposita ni esa parte de la factura se paga por banco.", {"prv": fx[0]})
            end_estado.append({**a, "estado": "activa", "usd_aplicado": round(u), "fecha_endoso": fe})
        for prv in list(cxp):
            cxp[prv] = [(p, fac_id[id(p)][2]) for p, _ in cxp[prv] if fac_id[id(p)][2] > 0.5]
            if not cxp[prv]:
                del cxp[prv]
        cartera = [it for it in cartera if it["usd"] > 0.5]
    modo = P["modo_pagos"]
    sem = int(P["plan_vencidas_semanas"])
    for prv, ps in cxp.items():
        nombre = ps[0][0].get("contraparte") or nom_prv.get(prv) or f"Proveedor {prv}"
        pc, wc, xc = curva("prv", prv)
        h = HP.get(prv) or {}
        tol = max(30, int(h.get("atraso_p75") or 0) + 15)
        hist = (f"Historia con {nombre}: {xc['n']} comprobantes vencidos entre 18 y 30 meses atrás ({_musd(xc['usd'])})"
                if wc >= 0.5 else "Poca historia propia: curva de toda la empresa")
        for p, usd in sorted(ps, key=lambda x: -x[1]):
            v = _d(p.get("vence") or p["fecha"])
            edad = (hoy - v).days
            tot_prv += usd
            tramos, nunca = _cond(pc, edad)
            p_op = 1 - nunca
            if modo == "politica":
                if p.get("cuenta", "").startswith("2.1.01.01.001.003") or edad > tol:
                    revisar.append({"tipo": "Proveedor vencido: negociar", "contraparte": nombre, "doc": p.get("detalle"),
                                    "fecha": v.isoformat(), "usd": -usd * p_op, "prv": prv,
                                    "motivo": f"Vencido hace {edad} días, más de lo que este proveedor suele esperar ({tol} días) "
                                    "o cuenta de granos/anticipos: se negocia y se carga a mano."})
                    nunca_prv += usd * nunca
                    continue
                nunca_prv += usd * nunca
                base = (f"{p.get('detalle')} de {nombre}, vence el {_fd(v.isoformat())}. Política: se paga en la corrida previa "
                        f"al vencimiento. {hist}: por orden de pago se cancela el {_pct(p_op)} (el resto con NC, anticipos o ajustes).")
                if edad > 0:
                    rs = [d for d in corridas_d[:max(1, 2 * sem)]]
                    for d in rs:
                        pagos.append({"corrida": d, "prv": prv, "nombre": nombre, "venc": v.isoformat(), "usd": usd * p_op / len(rs),
                                      "doc": p.get("detalle"), "vencida": True, "porque": base + f" Vencida: se regulariza en {len(rs)} corridas."})
                else:
                    pagos.append({"corrida": corrida_antes(v.isoformat()), "prv": prv, "nombre": nombre, "venc": v.isoformat(),
                                  "usd": usd * p_op, "doc": p.get("detalle"), "vencida": False, "porque": base})
                continue
            nunca_prv += usd * nunca
            base = (f"{p.get('detalle')} de {nombre}: vence{'ó' if edad > 0 else ''} el {_fd(v.isoformat())}"
                    f"{f' (hace {edad} días)' if edad > 0 else ''}. {hist}: de lo que sigue abierto a esta altura se paga por "
                    f"orden de pago el {_pct(p_op)}; el resto se cancela con NC, anticipos ya pagados o ajustes.")
            for lo, hi, w in tramos:
                for off, ww in _puntos(lo, hi):
                    f = max(hoy, v + dt.timedelta(days=round(off)))
                    r = corrida_desde(L.dia(f) or "9999")
                    u = usd * w * ww
                    if r is None:
                        L.fuera["prov"] += -u
                        continue
                    pagos.append({"corrida": r, "prv": prv, "nombre": nombre, "venc": v.isoformat(), "usd": u, "doc": p.get("detalle"),
                                  "vencida": edad > 0, "porque": base + f" Tramo {lo:+d} a {hi:+d} días del vencimiento: {_pct(w)}."})

    # ------------------------------------------------------------------ corridas: instrumentos y consumo de la cartera
    pagos.sort(key=lambda x: x["corrida"])
    cartera.sort(key=lambda x: x["recibido"])
    acr = int(P["acreditacion_dias"])
    corr = {}
    banco_mov = []
    heap, ic = [], 0      # cartera disponible por vencimiento

    def consumir(fecha, monto):
        nonlocal ic
        while ic < len(cartera) and cartera[ic]["recibido"] <= fecha:
            heapq.heappush(heap, (cartera[ic]["vence"], ic))
            ic += 1
        falta = monto
        while heap and falta > 0.5:
            ve, j = heap[0]
            it = cartera[j]
            if ve < fecha or it["usd"] - it["usado"] <= 0.5:
                heapq.heappop(heap)
                continue
            t = min(it["usd"] - it["usado"], falta)
            it["usado"] += t
            falta -= t
        return monto - falta

    detalle_prv = defaultdict(set)
    for pg in pagos:
        if len(detalle_prv[pg["prv"]]) < 10:
            detalle_prv[pg["prv"]].add(pg["doc"])
    for pg in pagos:
        r = pg["corrida"]
        mx, plazo, wm = mezcla("prv", pg["prv"], ("banco", "cheque", "cartera", "sin_caja"))
        b, ch, ca, sc = mx["banco"], mx["cheque"], mx["cartera"], mx["sin_caja"]
        if P["cheque_al_vencimiento"]:
            ch, b = ch + b, 0.0
        u = pg["usd"]
        cr = corr.setdefault(r, {"total": 0.0, "banco": 0.0, "cheque": 0.0, "cartera": 0.0, "sin_caja": 0.0, "faltante_cartera": 0.0,
                                 "vencidas": 0.0, "prov": defaultdict(lambda: defaultdict(float))})
        cr["total"] += u
        cr["vencidas"] += u if pg["vencida"] else 0.0
        pp = cr["prov"][(pg["prv"], pg["nombre"])]
        pp["total"] += u
        doc = pg["doc"] if pg["doc"] in detalle_prv[pg["prv"]] else "Otros comprobantes"
        hist = (f" Cómo se le paga (12 meses): transferencia {_pct(mx['banco'])}, cheque propio {_pct(mx['cheque'])} a {plazo} días, "
                f"endosos {_pct(mx['cartera'])}, sin caja {_pct(mx['sin_caja'])}" + ("." if wm >= 0.5 else " (mezcla de la empresa: poca historia)."))
        por = pg["porque"] + f" Corrida del {DIA[_d(r).weekday()]} {_fd(r)}." + hist
        ex = {"prv": pg["prv"]}
        if sc * u >= 1:
            L.add("m_sincaja", pg["nombre"], doc, r, -sc * u, por, ex)
            cr["sin_caja"] += sc * u
            pp["sin_caja"] += sc * u
        if ca * u >= 1:
            usado = consumir(r, ca * u)
            if usado >= 1:
                L.add("m_endoso", pg["nombre"], doc, r, -usado, por, ex)
                cr["cartera"] += usado
                pp["cartera"] += usado
            falta = ca * u - usado
            if falta >= 1:
                L.add("m_faltante_cartera", pg["nombre"], doc, r, -falta, por + " No había valores en cartera para endosar.", ex)
                cr["faltante_cartera"] += falta
                ch += falta / u
        if ch * u >= 1:
            if P["cheque_al_vencimiento"] or modo == "politica":
                fch = max(_d(pg["venc"]), _d(r))
                como = f"fechado al vencimiento ({_fd(fch.isoformat())})"
            else:
                fch = _d(r) + dt.timedelta(days=plazo)
                como = f"a {plazo} días de la corrida ({_fd(fch.isoformat())}), como se le viene pagando"
            mv = L.add("prov_cheque", pg["nombre"], doc, fch, -ch * u, por + f" Cheque propio {como}.", ex)
            if mv is not None and mv not in banco_mov:
                banco_mov.append(mv)
            cr["cheque"] += ch * u
            pp["cheque"] += ch * u
        if b * u >= 1:
            mv = L.add("prov_transf", pg["nombre"], doc, r, -b * u, por + " Transferencia en la corrida.", ex)
            if mv is not None and mv not in banco_mov:
                banco_mov.append(mv)
            cr["banco"] += b * u
            pp["banco"] += b * u

    # De la cartera sólo se deposita la parte que históricamente se deposita (directo_valores, 12 meses): el resto se
    # endosa también a compras que todavía no tienen comprobante (su pago de banco ya está en la capa ESTIMADO).
    dep = {"cheque": [0.0, 0.0], "cupón": [0.0, 0.0]}
    for fp, ev, ars in S.q("SELECT fp, ev, SUM(ars) FROM directo_valores WHERE fecha>=? AND fecha<? AND ev IN ('rec','dep') "
                           "AND fp IN ('CH3','TAR') GROUP BY fp, ev", ((hoy - dt.timedelta(days=365)).isoformat(), hoy.isoformat())):
        dep["cheque" if fp == "CH3" else "cupón"][0 if ev == "rec" else 1] += ars or 0.0
    cuota_dep = {k: (v[1] / v[0] if v[0] > 0 else 0.15) for k, v in dep.items()}
    for tipo in ("cheque", "cupón"):
        its = [it for it in cartera if it["tipo"] == tipo and it["recibido"] != "9999"]
        tot = sum(it["usd"] for it in its)
        libre = sum(it["usd"] - it["usado"] for it in its)
        r_ = min(1.0, cuota_dep[tipo] * tot / libre) if libre > 0 else 0.0
        for it in its:
            it["deposita"] = r_
    cartera_info = {"cuota_deposito": {k: round(v, 3) for k, v in cuota_dep.items()}}
    for it in cartera:
        libre = it["usd"] - it["usado"]
        if libre < 1 or it["recibido"] == "9999":
            continue
        r_ = it.get("deposita", 1.0)
        if libre * (1 - r_) >= 1:
            L.add("m_endoso_nuevas", "Compras sin comprobante todavía", it["contraparte"], it["recibido"], -libre * (1 - r_),
                  it["porque"] + f" En 12 meses se depositó sólo el {_pct(cuota_dep[it['tipo']])} de los {it['tipo']}s recibidos; "
                  "el resto se endosó a proveedores: esta parte va a pagos de compras nuevas.")
        libre *= r_
        if libre < 1:
            continue
        ve = cal.proximo_habil(_d(it["vence"]))
        fa = cal.habiles_desde(ve + dt.timedelta(days=1), acr)[-1] if acr else ve
        con = "cartera_dep" if it["capa"] == "cierto" else "cob_cheque_dep"
        txt = (it["porque"] + f" No se endosó: se deposita y se acredita el {_fd(fa.isoformat())}"
               + (f" (probabilidad de cobro {_pct(it['prob'])})." if it["prob"] < 1 else "."))
        L.add(con, it["contraparte"], it["doc"], fa, libre * it["prob"], txt)
        L.add("m_deposito", it["contraparte"], it["doc"], ve, -libre, txt)

    # ------------------------------------------------------------------ ESTIMADO
    ym0 = hoy.isoformat()[:7]
    hist = _historia_familias(hoy, cal)
    cump_info = {"auto": None, "usado": None, "meses": []}
    g_vta, g_cpr, expl_g = {}, {}, {}
    ppto = _presupuesto(int(P["presupuesto_version"])) if P["estimado"] and int(P["presupuesto_version"] or 0) else None
    tend = _tendencia(C["facturado"], ym0)
    if ppto:
        pv = dict(zip(ppto["meses"], ppto["ventas"]))
        pcm = dict(zip(ppto["meses"], ppto["compras"]))
        cerrados = [ym for ym in sorted(pv) if ym < ym0 and ym in C["facturado"]][-3:]
        for ym in cerrados:
            cump_info["meses"].append({"mes": ym, "presupuesto": round(pv[ym]), "facturado": C["facturado"][ym]["neto"],
                                       "cumplimiento": round(C["facturado"][ym]["neto"] / pv[ym], 3) if pv[ym] else None})
        sp_ = sum(pv[ym] for ym in cerrados)
        auto = max(0.2, min(1.5, sum(C["facturado"][ym]["neto"] for ym in cerrados) / sp_)) if sp_ > 0 else 1.0
        cump = float(P["cumplimiento"]) if P.get("cumplimiento") not in (None, "") else auto
        cump_info.update(auto=round(auto, 3), usado=round(cump, 3),
                         mes_en_curso={"mes": ym0, "presupuesto": round(pv.get(ym0, 0.0)),
                                       "facturado_a_hoy": round((C["facturado"].get(ym0) or {}).get("bruto", 0.0))})
    cump_info["tendencia"] = round(tend, 3)
    for ym in sorted({d[:7] for d in dias}):
        ly = _ym_mas(ym, -12)
        fly = (C["facturado"].get(ly) or {}).get("neto") or 0.0
        cly = C["comprado"].get(ly) or 0.0
        if P["crecimiento"] == "presupuesto" and ppto and pv.get(ym) and fly > 0:
            g_vta[ym] = max(0.3, min(2.5, pv[ym] * cump / fly))
            g_cpr[ym] = max(0.3, min(2.5, pcm.get(ym, 0.0) * cump / cly)) if cly > 0 and pcm.get(ym) else g_vta[ym]
            expl_g[ym] = (f"presupuesto v{P['presupuesto_version']} de {ym} {_musd(pv[ym])} × cumplimiento {_pct(cump)} contra lo "
                          f"facturado en {ly} {_musd(fly)} = {g_vta[ym]:.2f}")
        else:
            g_vta[ym] = g_cpr[ym] = tend
            expl_g[ym] = f"tendencia: facturado de los últimos 3 meses contra los mismos del año anterior = {tend:.2f}"
    banco_mes = defaultdict(lambda: defaultdict(float))     # lo que la capa COMPROMETIDO ya pone en cada mes
    for m in L.m.values():
        if CAPA[m["c"]] == "comprometido":
            banco_mes["cli" if m["c"].startswith("cob") else "prv"][m["f"][:7]] += m["v"]
    tend_fam = {}
    for fams in (("CLI", "VAL"), ("PRO", "CPR")):
        a = sum(hist.get(f, {}).get("mes", {}).get(_ym_mas(ym0, -k), 0.0) for f in fams for k in (1, 2, 3))
        b = sum(hist.get(f, {}).get("mes", {}).get(_ym_mas(ym0, -k - 12), 0.0) for f in fams for k in (1, 2, 3))
        tend_fam[fams] = (max(0.5, min(2.0, a / b)) if a * b > 0 else 1.0, a, b)
    cump_info["tendencia_caja"] = {"clientes": round(tend_fam[("CLI", "VAL")][0], 3), "proveedores": round(tend_fam[("PRO", "CPR")][0], 3)}
    if P["estimado"]:
        for con, fam, signo, g, compo in (("vta_nueva", ("CLI", "VAL"), 1, g_vta, "cli"), ("cpra_nueva", ("PRO", "CPR"), -1, g_cpr, "prv")):
            serie_f = defaultdict(float)
            for f in fam:
                for k_, v_ in hist.get(f, {}).get("mes", {}).items():
                    serie_f[k_] += v_
            nota_p, serie_a3 = "", None
            if signo < 0:     # el promedio de 3 meses sin los pagos puntuales a proveedores
                pun = _puntuales(C, P, ym0)
                serie_a3 = dict(serie_f)
                for m_, o_ in pun.items():
                    if m_ in serie_a3:
                        serie_a3[m_] = min(0.0, serie_a3[m_] + o_["usd"])
                usados = [(m_, o_) for m_, o_ in sorted(pun.items()) if m_ >= _ym_mas(ym0, -3)]
                if usados:
                    nota_p = (" El promedio de 3 meses va sin pagos puntuales por banco: " + "; ".join(
                        f"{m_} " + ", ".join(f"{n} {_musd(v)} (habitual {_musd(md)})" for n, v, md in o_["det"])
                        for m_, o_ in usados) + ".")
                cump_info["pagos_puntuales"] = {m_: round(o_["usd"]) for m_, o_ in pun.items()}
            for ym in sorted({d[:7] for d in dias}):
                ly = _ym_mas(ym, -12)
                real_ly = serie_f.get(ly, 0.0)
                if P["crecimiento"] == "presupuesto" and ppto:
                    total = real_ly * g[ym]
                    expl_t = (f"caja real de {ly} con {'clientes' if signo > 0 else 'proveedores'} {_musd(real_ly)} × crecimiento "
                              f"{g[ym]:.2f} ({expl_g[ym]}) = {_musd(total)}")
                else:
                    met, txt_met = _metodo_prueba(con)
                    total, expl_t = _pronostico(serie_f, ym, ym0, serie_a3, met)
                    expl_t += txt_met
                expl_t += nota_p
                ya = banco_mes[compo][ym]
                if ym == ym0:
                    hecho = sum(hist.get(f, {}).get("mes", {}).get(ym0, 0.0) for f in fam)
                    resto = total - hecho - ya
                else:
                    hecho, resto = 0.0, total - ya
                if resto * signo <= 0:
                    continue
                ds = [d for d in dias if d[:7] == ym]
                perfil = _perfil(hist, fam)
                pesos, st_mes = _pesos_mes(perfil, _habiles_mes(cal, ym), ds, 1e-6)
                st = (sum(pesos.values()) if ym == ym0 else st_mes) or 1.0
                quien = "clientes (transferencias y cheques depositados)" if signo > 0 else "proveedores (transferencias y cheques propios)"
                por = (f"Total esperado del mes con {quien}: {expl_t}. Menos lo que ya explican los comprobantes abiertos "
                       f"({_musd(ya)}){f' y lo que ya entró o salió este mes ({_musd(hecho)})' if ym == ym0 else ''}: "
                       f"quedan {_musd(resto)} de operaciones que todavía no tienen comprobante.")
                rampa = int(P["rampa_ventas_dias"]) if signo > 0 else 0
                # por medio: transferencia (CLI / PRO) contra cheque (VAL depositado / CPR cheque propio debitado), según
                # cuánto pesó cada familia en la caja real de los últimos 12 meses cerrados
                c2 = con + ("_chq" if signo > 0 else "_chp")
                if signo > 0:   # clientes: del mayor de bancos (12 meses), cheques VALC + cupones VALR contra transferencias CLI + VALT
                    z = dict(S.q("SELECT fam, SUM(usd) FROM directo_real3 WHERE fecha>=? AND fecha<? AND (cod LIKE '1.1.01.02.001%' "
                                 "OR cod LIKE '1.1.01.02.002%') AND fam IN ('CLI','VALT','VALC','VALR') GROUP BY fam",
                                 ((hoy - dt.timedelta(days=365)).isoformat(), hoy.isoformat())))
                    a12 = [max(0.0, (z.get("CLI") or 0) + (z.get("VALT") or 0)), max(0.0, (z.get("VALC") or 0) + (z.get("VALR") or 0))]
                else:           # proveedores: transferencias PRO contra débito de cheques propios CPR (caja real, 12 meses)
                    a12 = [abs(sum(hist.get(f, {}).get("mes", {}).get(_ym_mas(ym0, -k_), 0.0) for k_ in range(1, 13))) for f in fam]
                sh = a12[1] / sum(a12) if sum(a12) > 0 else 0.0
                medio = (f" De lo que entró al banco de clientes en 12 meses, el {_pct(1 - sh)} fue transferencia (directa o por "
                         f"recibo) y el {_pct(sh)} cheques y cupones depositados." if signo > 0 else
                         f" De lo que sale del banco a proveedores, en 12 meses el {_pct(1 - sh)} fue transferencia y el {_pct(sh)} "
                         "débito de cheques propios.")
                for d, w in pesos.items():
                    k = min(1.0, ((_d(d) - hoy).days + 1) / rampa) if rampa else 1.0
                    txt = por + medio + (" Se reparte como se movió en los últimos 6 meses" + (
                        f"; a {(_d(d) - hoy).days} días de la foto se toma el {_pct(k)} (las ventas nuevas tardan en cobrarse)."
                        if k < 1 else "."))
                    L.add(con, f"Mes {ym}", ym, d, resto * w / st * k * (1 - sh), txt)
                    L.add(c2, f"Mes {ym}", ym, d, resto * w / st * k * sh, txt)
        for con, fam in FAM.items():
            h = hist.get(fam)
            if not h:
                continue
            for ym in sorted({d[:7] for d in dias}):
                monto, por = _monto_mes(h, ym, ym0, con)
                if not monto:
                    continue
                ds = [d for d in dias if d[:7] == ym]
                perfil = h["perfil"]
                hab = _habiles_mes(cal, ym)
                idx = {x.isoformat(): i for i, x in enumerate(hab)}
                pesos, st_mes = _pesos_mes(perfil, hab, ds)
                st = (sum(pesos.values()) if ym == ym0 else st_mes) or 1.0
                for d, w in pesos.items():
                    if w > 0:
                        L.add(con, NOMBRE[con], ym, d, monto * w / st,
                              por + f" Día hábil {idx.get(d, 0) + 1} del mes: {_pct(w / (sum(perfil.values()) or 1))} (perfil de 6 meses).")

    # ------------------------------------------------------------------ saldo y liquidez
    def serie():
        flu = defaultdict(float)
        for m in L.m.values():
            if EN_BANCO[m["c"]]:
                flu[m["f"]] += m["v"]
        s, out = saldo0, {}
        for d in dias:
            s += flu[d]
            out[d] = s
        return out

    acciones = []
    sal = serie()
    if P["ajustar_liquidez"] and caja_min > 0:
        tolm = int(P["tolerancia_max"])
        for _ in range(6):
            bajo = [d for d in dias if sal[d] < caja_min]
            if not bajo:
                break
            d0, movidos = bajo[0], 0.0
            for mv in list(banco_mov):
                if mv["f"] > d0 or mv.get("corrido") or mv["c"] not in ("prov_cheque", "prov_transf"):
                    continue
                h = HP.get(str(mv.get("prv")))
                if not h or h.get("clase") != "tolera" or not h.get("dias_tolerados"):
                    continue
                dd = min(int(h["dias_tolerados"]), tolm)
                nf = L.dia(cal.proximo_habil(_d(mv["f"]) + dt.timedelta(days=dd)))
                if not nf:
                    continue
                acciones.append({"tipo": "correr", "contraparte": mv["g"], "doc": mv["doc"], "de": mv["f"], "a": nf, "usd": round(mv["v"]),
                                 "por_que": f"El saldo cae bajo la caja mínima el {_fd(d0)}. {mv['g']} ya aceptó atrasos "
                                 f"({h.get('por_que')}): se corre {dd} días con un cheque propio."})
                mv["p"] += f" · CORRIDO {dd} días por liquidez (del {_fd(mv['f'])} al {_fd(nf)}): este proveedor tolera atrasos."
                mv["f"], mv["corrido"], mv["c"] = nf, True, "prov_cheque"
                movidos += -mv["v"]
            if movidos <= 0:
                break
            sal = serie()

    flu_c, flu_cc = defaultdict(float), defaultdict(float)
    for m in L.m.values():
        if EN_BANCO[m["c"]] and CAPA[m["c"]] == "cierto":
            flu_c[m["f"]] += m["v"]
        if EN_BANCO[m["c"]] and CAPA[m["c"]] in ("cierto", "comprometido"):
            flu_cc[m["f"]] += m["v"]
    saldo_c, saldo_cc, s1, s2 = {}, {}, saldo0, saldo0
    for d in dias:
        s1 += flu_c[d]
        s2 += flu_cc[d]
        saldo_c[d], saldo_cc[d] = round(s1), round(s2)
    dmin = min(dias, key=lambda d: sal[d])
    bajo = [d for d in dias if sal[d] < caja_min]
    falta_max = max([caja_min - sal[d] for d in dias] + [0.0])
    descontables = sum((it["usd"] - it["usado"]) * it["prob"] for it in cartera
                       if it["capa"] == "cierto" and it["vence"] > dmin and it["usd"] - it["usado"] > 1)
    tasas = SP.get("_tasas_fuente") or {}
    tna_doc = (tasas.get("documentos") or {}).get("tna") or SP.get("tna_financiamiento")
    cobertura = []
    if falta_max > 0:
        cobertura = [{"opcion": "Rescatar inversiones (comitentes y colocaciones)", "usd": round(inversiones),
                      "nota": "Disponible en 24/48 h según el instrumento."},
                     {"opcion": f"Descontar cheques de cartera que vencen después del {_fd(dmin)}", "usd": round(descontables),
                      "nota": f"Descuento de documentos (BCRA): {tna_doc * (100 if tna_doc < 1 else 1):.1f} % TNA" if tna_doc else "Tasa a confirmar con el banco."}]
    corridas = []
    for r, cr in sorted(corr.items()):
        provs = sorted(({"prv": k[0], "nombre": k[1], **{a: round(b) for a, b in v.items()}} for k, v in cr["prov"].items()),
                       key=lambda x: -x["total"])
        corridas.append({"fecha": r, "dia": DIA[_d(r).weekday()], "total": round(cr["total"]), "banco": round(cr["banco"]),
                         "cheque": round(cr["cheque"]), "cartera": round(cr["cartera"]), "sin_caja": round(cr["sin_caja"]),
                         "faltante_cartera": round(cr["faltante_cartera"]), "vencidas": round(cr["vencidas"]),
                         "proveedores": provs[:60], "n_proveedores": len(provs)})
    car_hoy = [it for it in cartera if it["capa"] == "cierto"]
    flu_car = defaultdict(float)
    for m in L.m.values():
        if m["c"] in CARTERA_POOL:
            flu_car[m["f"]] += m["v"]
    saldo_car, s3 = {}, cartera_ini
    for d in dias:
        s3 += flu_car[d]
        saldo_car[d] = round(s3)
    # puente histórico: los últimos 12 meses cerrados de caja real por familia (para comparar con la proyección)
    yh = [_ym_mas(ym0, -k) for k in range(12, 0, -1)]
    meses_h = sorted({y for h in hist.values() for y in (h.get("mes") or {})})
    puente_hist = {"desde": yh[0], "hasta": yh[-1], "mes_en_curso": ym0, "foto": hoy.isoformat(),
                   "fam": {fam: round(sum((h.get("mes") or {}).get(y, 0.0) for y in yh)) for fam, h in hist.items()},
                   "meses": {y: {fam: round((h.get("mes") or {}).get(y, 0.0)) for fam, h in hist.items()} for y in meses_h}}
    return {
        "puente_hist": puente_hist,
        "cartera_saldo": saldo_car, "cartera_saldo_inicial": round(cartera_ini), "endosos": end_estado,
        "fecha": foto["fecha"], "tc": tc, "hasta": dias[-1], "dias": dias, "parametros": {**P, "caja_minima_usd": caja_min},
        "comportamiento": {"calculado": C.get("calculado"), "prov_global": C["prov"].get("_todos"), "cli_global": C["cli"].get("_todos"),
                           "curva_clientes": C["curva_cli"].get("_todos"), "curva_proveedores": C["curva_prv"].get("_todos"),
                           "tramos": TRAMOS, "proveedores": len(C["prov"]), "clientes": len(C["cli"])},
        "saldo_inicial": {"bancos": bancos, "total_bancos": round(sum(b["usd"] for b in bancos)), "caja": round(caja),
                          "inversiones": round(inversiones), "usado": round(saldo0)},
        "saldo": {d: round(v) for d, v in sal.items()}, "saldo_cierto": saldo_c, "saldo_comprometido": saldo_cc,
        "minimo": {"fecha": dmin, "usd": round(sal[dmin])}, "caja_minima": round(caja_min), "dias_bajo_minimo": len(bajo),
        "primer_dia_bajo": bajo[0] if bajo else None, "faltante_max": round(falta_max), "cobertura": cobertura,
        "acciones": acciones[:80], "filas": _arbol(L), "corridas": corridas,
        "negociacion": _negociacion(pagos, revisar, C, HP, cxp, tc, hoy, curva),
        "revisar": sorted(revisar, key=lambda x: x["usd"])[:300], "revisar_total": round(sum(x["usd"] for x in revisar)),
        "abiertos": {"clientes_usd": round(tot_cli), "clientes_no_se_cobra_usd": round(nunca_cli),
                     "clientes_credito_sin_aplicar_usd": round(credito_cli), "proveedores_credito_sin_aplicar_usd": round(credito_prv),
                     "proveedores_usd": round(tot_prv), "proveedores_sin_orden_de_pago_usd": round(nunca_prv)},
        "cartera": {**cartera_info, "hoy_usd": round(sum(it["usd"] for it in car_hoy)), "hoy_n": len(car_hoy),
                    "entra_usd": round(sum(it["usd"] for it in cartera if it["capa"] != "cierto" and it["recibido"] <= dias[-1])),
                    "endosado_usd": round(sum(it["usado"] for it in cartera)),
                    "depositado_usd": round(sum(m["v"] for m in L.m.values() if m["c"] in ("cartera_dep", "cob_cheque_dep")))},
        "cumplimiento": cump_info, "crecimiento": {ym: round(g_vta[ym], 3) for ym in g_vta},
        "fuera_horizonte": {k: round(v) for k, v in L.fuera.items()}, "avisos": avisos,
    }



def _neto_fifo(ps, signo, tc):
    """Imputa los créditos sin aplicar (cobros a cuenta, anticipos, NC: importes de signo contrario) a los comprobantes más
    viejos de la misma contraparte. Devuelve [(partida, USD que sigue abierto)] y el crédito que sobra (USD)."""
    pos = sorted([p for p in ps if signo * float(p["importe"]) > 0], key=lambda p: str(p.get("vence") or p["fecha"]))
    cred = sum(-signo * float(p["importe"]) for p in ps if signo * float(p["importe"]) < 0) / tc
    out = []
    for p in pos:
        u = signo * float(p["importe"]) / tc
        t = min(u, cred)
        cred -= t
        if u - t > 0.5:
            out.append((p, u - t))
    return out, cred

def _tendencia(fac, ym0):
    a = sum((fac.get(_ym_mas(ym0, -k)) or {}).get("neto", 0.0) for k in (1, 2, 3))
    b = sum((fac.get(_ym_mas(ym0, -k - 12)) or {}).get("neto", 0.0) for k in (1, 2, 3))
    return max(0.5, min(2.0, a / b)) if a > 0 and b > 0 else 1.0


def _habiles_mes(cal, ym):
    a, m = int(ym[:4]), int(ym[5:7])
    d, out = dt.date(a, m, 1), []
    while d.month == m:
        if cal.habil(d):
            out.append(d)
        d += dt.timedelta(days=1)
    return out


def _historia_familias(hoy: dt.date, cal) -> dict:
    """Caja real por familia (caja_hist_fam, USD): monto de cada mes y en qué día hábil del mes se mueve (6 meses)."""
    desde = dt.date(hoy.year - 2, hoy.month, 1).isoformat()
    porfam = defaultdict(list)
    for f, fam, u in S.q("SELECT fecha, fam, neto_usd FROM caja_hist_fam WHERE fecha>=? AND fecha<=?", (desde, hoy.isoformat())):
        porfam[fam].append((f, u or 0.0))
    ym_hoy = hoy.isoformat()[:7]
    out = {}
    for fam, xs in porfam.items():
        mes = defaultdict(float)
        for f, u in xs:
            mes[f[:7]] += u
        ult6 = sorted({f[:7] for f, _ in xs if f[:7] < ym_hoy})[-6:]
        perfil, cache = defaultdict(float), {}
        for f, u in xs:
            ym = f[:7]
            if ym not in ult6:
                continue
            if ym not in cache:
                cache[ym] = {d.isoformat(): i for i, d in enumerate(_habiles_mes(cal, ym))}
            i = cache[ym].get(f)
            if i is None:
                i = min((v for k, v in cache[ym].items() if k > f), default=len(cache[ym]) - 1)
            perfil[str(min(i, 22))] += abs(u)
        out[fam] = {"mes": dict(mes), "perfil": dict(perfil)}
    return out


def _pesos_mes(perfil: dict, habiles: list, ds: list, eps: float = 0.0):
    """Peso de cada día hábil del mes según el perfil de 6 meses (índice de día hábil 0..22). Lo que el perfil tiene en días
    hábiles que este mes no tiene (meses cortos) va al último día hábil: antes se perdía (p. ej. sueldos del día hábil 21 en
    febrero). Devuelve (pesos de los días pedidos, suma de todo el mes)."""
    full = {x.isoformat(): perfil.get(str(i), 0.0) + eps if i <= 22 else eps for i, x in enumerate(habiles)}
    if habiles:
        full[habiles[-1].isoformat()] += sum(v for k, v in perfil.items() if int(k) >= len(habiles))
    return {d: full.get(d, eps) for d in ds}, sum(full.values())


def _perfil(hist, fams):
    p = defaultdict(float)
    for f in fams:
        for k, v in (hist.get(f) or {}).get("perfil", {}).items():
            p[k] += v
    return p


# método de la capa estimada por familia: el ganador de la prueba sobre los cierres de mes desde 2013 (plan_valor/backtest_caja.py,
# criterio: error del acumulado de 6 meses). Si la prueba no está, se usa la regla anterior («vigente»).
FAM_PRUEBA = {"vta_nueva": "clientes", "cpra_nueva": "proveedores", "sue": "sueldos", "fis": "impuestos", "gas": "gastos", "otr": "otros"}


def _metodo_prueba(con: str) -> tuple[str, str]:
    import json as _json
    p = pathlib.Path(__file__).resolve().parents[1] / "plan_valor" / "datos" / "backtest_caja.json"
    try:
        J = _json.loads(p.read_text(encoding="utf-8"))
        fam = FAM_PRUEBA.get(con)
        v = J["familias"][fam]
        m = {r["metodo"]: r for r in v["metodos"]}
        g = v["ganador"]
        if g == "holt_winters":            # no se usa en vivo: se toma el mejor de los demás
            g = next(r["metodo"] for r in v["metodos"] if r["metodo"] != "holt_winters")
        return g, (f" Método: {NOM_METODO.get(g, g)}, el de menor error en la prueba sobre {J['cortes']} cierres de mes "
                   f"({m[g]['error_6m_mediano_musd']:.2f} M de error mediano en 6 meses, contra {m['vigente']['error_6m_mediano_musd']:.2f} M de la regla anterior).")
    except Exception:
        return "vigente", ""


NOM_METODO = {"vigente": "½ año anterior × tendencia + ½ promedio de 3 meses", "anio_anterior": "mismo mes del año anterior",
              "tendencia": "año anterior × tendencia de 12 meses", "media3": "promedio de 3 meses", "media12": "promedio de 12 meses",
              "perfil3": "nivel de 12 meses × perfil estacional de 3 años", "mezcla": "promedio de tendencia, perfil estacional y promedio de 3 meses"}


def _pronostico(serie, ym, ym0, serie_a3=None, metodo: str = "vigente"):
    if metodo and metodo != "vigente":
        ob = lambda y: serie.get(y, 0.0)                       # noqa: E731
        u12 = sum(ob(_ym_mas(ym0, -k)) for k in range(1, 13))
        l12 = sum(ob(_ym_mas(ym0, -k - 12)) for k in range(1, 13))
        tr = max(0.5, min(2.0, u12 / l12)) if u12 * l12 > 0 else 1.0
        ly = ob(_ym_mas(ym, -12))
        s3 = serie_a3 if serie_a3 is not None else serie
        a3 = sum(s3.get(_ym_mas(ym0, -k), 0.0) for k in (1, 2, 3)) / 3

        def perfil3():
            tot = [sum(ob(_ym_mas(ym0, -k - 12 * q)) for k in range(1, 13)) for q in range(3)]
            sh = [ob(_ym_mas(ym, -12 * (q + 1))) / tot[q] for q in range(3) if tot[q]]
            return u12 * (sum(sh) / len(sh) if sh else 1 / 12)
        if metodo == "anio_anterior":
            v, txt = ly, f"{_ym_mas(ym, -12)} {_musd(ly)}"
        elif metodo == "tendencia":
            v, txt = ly * tr, f"{_ym_mas(ym, -12)} {_musd(ly)} × tendencia de 12 meses {tr:.2f}"
        elif metodo == "media3":
            v, txt = a3, f"promedio de los últimos 3 meses {_musd(a3)}"
        elif metodo == "media12":
            v, txt = u12 / 12, f"promedio de los últimos 12 meses {_musd(u12 / 12)}"
        elif metodo == "perfil3":
            v = perfil3()
            txt = f"últimos 12 meses {_musd(u12)} × peso de {ym[5:]} en los últimos 3 años = {_musd(v)}"
        elif metodo == "mezcla":
            p3 = perfil3()
            v = (ly * tr + p3 + a3) / 3
            txt = f"(año anterior × tendencia {_musd(ly * tr)} + perfil estacional {_musd(p3)} + promedio de 3 meses {_musd(a3)}) ÷ 3"
        else:
            return _pronostico(serie, ym, ym0, serie_a3)
        return v, txt + f" = {_musd(v)}"
    return _pronostico_vigente(serie, ym, ym0, serie_a3)


def _pronostico_vigente(serie, ym, ym0, serie_a3=None):
    """Monto esperado de un mes para una serie mensual de caja real (USD, con signo), con datos hasta el mes anterior a ym0:
    ½ · (mismo mes del año anterior × tendencia de 12 meses) + ½ · (promedio de los últimos 3 meses cerrados).
    Prueba del 07/11/2026 sobre ene-25..oct-26, 1 a 6 meses adelante (APRENDIZAJE H17): error del acumulado de 6 meses
    2,15 M contra 4,77 del «año anterior × tendencia de 3 meses» y 2,32 del año anterior solo."""
    ob = lambda y: serie.get(y, 0.0)
    u12 = sum(ob(_ym_mas(ym0, -k)) for k in range(1, 13))
    l12 = sum(ob(_ym_mas(ym0, -k - 12)) for k in range(1, 13))
    tr = max(0.5, min(2.0, u12 / l12)) if u12 * l12 > 0 else 1.0
    ly = ob(_ym_mas(ym, -12))
    # el promedio de 3 meses reparte un pago puntual en TODOS los meses proyectados: va sin puntuales (serie_a3). El mismo mes
    # del año anterior lo repite sólo en su mes (estacionalidad, p. ej. semillas en abril): va con la serie completa.
    s3 = serie_a3 if serie_a3 is not None else serie
    a3 = sum(s3.get(_ym_mas(ym0, -k), 0.0) for k in (1, 2, 3)) / 3
    v = 0.5 * ly * tr + 0.5 * a3
    return v, (f"½ × ({_ym_mas(ym, -12)} {_musd(ly)} × tendencia de 12 meses {tr:.2f}) + ½ × promedio de los últimos 3 meses "
               f"{_musd(a3)} = {_musd(v)}")


def _monto_mes(h, ym, ym0, con: str | None = None):
    met, txt_met = _metodo_prueba(con) if con else ("vigente", "")
    base, por = _pronostico(h["mes"], ym, ym0, None, met)
    por += txt_met
    por = "Esperado del mes: " + por + "."
    if ym == ym0:
        ya = h["mes"].get(ym0, 0.0)
        base = min(0.0, base - ya)
        por += f" Ya se movieron {_musd(ya)} este mes: quedan {_musd(base)}."
    return (base if base < 0 else 0.0), por


def _arbol(L: _Libro) -> list:
    con = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for m in L.m.values():
        con[m["c"]][m["g"]][m["doc"]].append(m)
    out = []
    for cid, nombre in NOMBRE.items():
        if cid not in con:
            continue
        grupos = []
        for g, docs in con[cid].items():
            dg, hijos = defaultdict(float), []
            for doc, ms in docs.items():
                dd = defaultdict(float)
                for m in ms:
                    dd[m["f"]] += m["v"]
                    dg[m["f"]] += m["v"]
                hijos.append({"nombre": doc, "total": round(sum(dd.values())), "dias": {k: round(v) for k, v in dd.items() if abs(v) >= 1},
                              "porque": max(ms, key=lambda m: abs(m["v"]))["p"]})
            hijos.sort(key=lambda x: -abs(x["total"]))
            if len(hijos) > 25:
                resto, hijos = hijos[25:], hijos[:25]
                dr = defaultdict(float)
                for h in resto:
                    for k, v in h["dias"].items():
                        dr[k] += v
                hijos.append({"nombre": f"Otros {len(resto)}", "total": round(sum(h["total"] for h in resto)),
                              "dias": {k: round(v) for k, v in dr.items()}, "porque": "Suma de los más chicos."})
            grupos.append({"nombre": g, "total": round(sum(dg.values())), "dias": {k: round(v) for k, v in dg.items() if abs(v) >= 1},
                           "hijos": hijos})
        grupos.sort(key=lambda x: -abs(x["total"]))
        if len(grupos) > 60:
            resto, grupos = grupos[60:], grupos[:60]
            dr = defaultdict(float)
            for g in resto:
                for k, v in g["dias"].items():
                    dr[k] += v
            grupos.append({"nombre": f"Otros {len(resto)}", "total": round(sum(g["total"] for g in resto)),
                           "dias": {k: round(v) for k, v in dr.items()}, "hijos": []})
        dc = defaultdict(float)
        for g in grupos:
            for k, v in g["dias"].items():
                dc[k] += v
        out.append({"id": cid, "capa": CAPA[cid], "nombre": nombre, "banco": EN_BANCO[cid], "total": round(sum(dc.values())),
                    "dias": {k: round(v) for k, v in dc.items()}, "hijos": grupos})
    return out


def _negociacion(pagos, revisar, C, HP, cxp, tc, hoy, curva) -> list:
    t = defaultdict(lambda: {"a_pagar": 0.0, "vencido_abierto": 0.0, "abierto": 0.0, "en_negociacion": 0.0, "nombre": ""})
    for prv, ps in cxp.items():
        x = t[prv]
        x["nombre"] = ps[0][0].get("contraparte") or prv
        for p, u in ps:
            x["abierto"] += u
            if _d(p.get("vence") or p["fecha"]) < hoy:
                x["vencido_abierto"] += u
    for p in pagos:
        t[p["prv"]]["a_pagar"] += p["usd"]
    for r in revisar:
        if r.get("prv"):
            t[r["prv"]]["en_negociacion"] += -r["usd"]
    out = []
    for prv, x in t.items():
        if x["abierto"] < 1000:
            continue
        mx = C["prov"].get(prv) or {}
        h = HP.get(prv) or {}
        m = mx.get("mix") or {}
        pc, wc, xc = curva("prv", prv)
        sug = []
        if h.get("clase") == "tolera":
            sug.append(f"Aceptó atrasos de {h.get('dias_tolerados')} días sin dejar de vender: se pueden fechar más largos los cheques si falta caja.")
        elif h.get("clase") in ("sensible", "adelantado"):
            sug.append("Pagar a término: después de los atrasos vendió menos o pasó a pedir anticipo.")
        if m.get("sin_caja", 0) >= 0.25:
            sug.append(f"El {_pct(m['sin_caja'])} de lo pagado por orden de pago fue sin caja (NC, bonificaciones, compensaciones): "
                       "confirmar las bonificaciones por metas antes de pagar.")
        if m.get("cartera", 0) >= 0.4:
            sug.append(f"Acepta cheques y cupones de clientes ({_pct(m['cartera'])}): priorizar endosos y cuidar el banco.")
        if m.get("banco", 0) >= 0.6:
            sug.append(f"Se le paga mayormente por transferencia ({_pct(m['banco'])}): proponer cheque a la fecha de vencimiento.")
        if x["vencido_abierto"] > 0.3 * x["abierto"] and x["vencido_abierto"] > 50000:
            sug.append(f"Tiene {_musd(x['vencido_abierto'])} vencidos: confirmar si son deuda real o NC/ajustes sin aplicar en el ERP.")
        out.append({"prv": prv, "nombre": x["nombre"], "abierto": round(x["abierto"]), "vencido": round(x["vencido_abierto"]),
                    "a_pagar_horizonte": round(x["a_pagar"]), "en_negociacion": round(x["en_negociacion"]),
                    "op_historico": round(sum(pc), 3), "mix": m, "plazo_cheque": mx.get("plazo_cheque"), "usd_12m": mx.get("usd"),
                    "clase": h.get("clase", "sin historia"), "dias_tolerados": h.get("dias_tolerados", 0),
                    "atraso_p75": h.get("atraso_p75"), "sugerencias": sug})
    out.sort(key=lambda x: -x["abierto"])
    return out[:150]


# ------------------------------------------------------------------------------------------ registro y contraste
def congelar(eid: str, par: dict | None = None) -> dict:
    r = calcular(par)
    DIR_EST.mkdir(parents=True, exist_ok=True)
    est = {"id": eid, "metodo": "caja_causal", "hecha": dt.datetime.now().isoformat(timespec="seconds"), "foto": r["fecha"],
           "tc": r["tc"], "parametros": r["parametros"], "saldo_inicial": r["saldo_inicial"], "saldo": r["saldo"],
           "saldo_cierto": r["saldo_cierto"], "saldo_comprometido": r["saldo_comprometido"],
           "filas": [{k: f[k] for k in ("id", "capa", "nombre", "banco", "total", "dias")} for f in r["filas"]],
           "corridas": [{k: c[k] for k in ("fecha", "total", "banco", "cheque", "cartera", "sin_caja")} for c in r["corridas"]],
           "cumplimiento": r["cumplimiento"], "abiertos": r["abiertos"], "cartera_saldo": r.get("cartera_saldo"),
           "endosos": r.get("endosos")}
    p = DIR_EST / f"causal_{eid}.json"
    p.write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"ok": True, "archivo": str(p)}


def real_bancos(desde: str, hasta: str) -> dict:
    """Movimiento real de las cuentas de bancos (1.1.01.02.001/002) por día y familia de la contrapartida (USD),
    desde el cash flow directo (directo_real3, que suma exactamente el mayor de cada cuenta). Sin movimientos entre bancos."""
    out = defaultdict(lambda: defaultdict(float))
    for f, fam, usd in S.q("SELECT fecha, fam, SUM(usd) FROM directo_real3 WHERE fecha>=? AND fecha<=? AND "
                           "(cod LIKE '1.1.01.02.001%' OR cod LIKE '1.1.01.02.002%') GROUP BY fecha, fam", (desde, hasta)):
        if fam != "INT":
            out[f][fam] += usd or 0.0
    return out


# ------------------------------------------------------------------------------------------ endosos a mano
def endosos() -> list:
    """Aplicaciones guardadas: [{id, cheque, factura, prv, usd, ...}] (cheque de cartera → factura de proveedor)."""
    return _D()._tabla("causal_endosos") or []


def _endosable(vence_cheque: str, vence_factura: str) -> bool:
    """Regla de Tesorería: el cheque se puede endosar a una factura si vence (+1 día, acreditación) a más tardar el día
    en que vence la factura; si no, el proveedor no cobra a término."""
    return _d(vence_cheque) + dt.timedelta(days=1) <= _d(vence_factura)


def candidatos_endoso() -> dict:
    """Cheques de terceros en cartera hoy y facturas abiertas de proveedores (netas de anticipos y NC), con lo ya aplicado
    descontado. Lee la última foto (no recalcula la proyección)."""
    foto = S.ultima_foto()
    if not foto:
        return {"vacio": True, "mensaje": "Todavía no hay una foto de Tesorería."}
    tc = float(foto["tc"])
    hoy = _d(foto["fecha"])
    C = comportamiento() or {}
    nom_prv = C.get("nombres_prov", {})
    apl = endosos()
    usado_ch, usado_fc = defaultdict(float), defaultdict(float)
    for a in apl:
        usado_ch[a["cheque"]] += float(a["usd"])
        usado_fc[a["factura"]] += float(a["usd"])
    cheques = []
    for p in foto.get("partidas", []):
        if p["concepto"] != "cheques_cartera" or not p.get("key"):
            continue
        ve = _d(p.get("vence") or p["fecha"])
        if ve < hoy - dt.timedelta(days=5):
            continue
        usd = float(p["importe"]) / tc
        cheques.append({"key": p["key"], "doc": p.get("detalle"), "librador": p.get("contraparte"), "vence": ve.isoformat(),
                        "usd": round(usd), "aplicado": round(usado_ch[p["key"]]),
                        "libre": round(max(0.0, usd - usado_ch[p["key"]])), "echeq": bool(p.get("echeq"))})
    cxp0 = defaultdict(list)
    for p in foto.get("partidas", []):
        if p["concepto"] == "proveedores":
            cxp0[str(p.get("tercero") or "")].append(p)
    facturas = []
    for prv, ps in cxp0.items():
        ab, _ = _neto_fifo(ps, -1, tc)
        mx = ((C.get("prov") or {}).get(prv) or {}).get("mix") or {}
        for p, u in ab:
            if not p.get("key"):
                continue
            ve = str(p.get("vence") or p["fecha"])[:10]
            facturas.append({"key": p["key"], "prv": prv, "proveedor": p.get("contraparte") or nom_prv.get(prv) or f"Proveedor {prv}",
                             "doc": p.get("detalle"), "vence": ve, "usd": round(u), "aplicado": round(usado_fc[p["key"]]),
                             "libre": round(max(0.0, u - usado_fc[p["key"]])), "acepta_endosos": round(mx.get("cartera", 0.0), 3),
                             "vencida": _d(ve) < hoy})
    cheques.sort(key=lambda x: x["vence"])
    facturas.sort(key=lambda x: (x["vence"], -x["libre"]))
    return {"fecha": foto["fecha"], "tc": tc, "cheques": cheques, "facturas": facturas, "aplicados": apl,
            "regla": "vencimiento del cheque + 1 día ≤ vencimiento de la factura"}


def aplicar_endosos(pares: list, usuario: str = "") -> dict:
    """pares: [{cheque, factura, usd?}]. Valida la regla y los saldos libres; aplica min(libre del cheque, libre de la factura)."""
    import uuid
    cand = candidatos_endoso()
    if cand.get("vacio"):
        raise ValueError(cand["mensaje"])
    ch = {x["key"]: x for x in cand["cheques"]}
    fc = {x["key"]: x for x in cand["facturas"]}
    apl = list(cand["aplicados"])
    hechos, errores = [], []
    for par in pares or []:
        c, f = ch.get(par.get("cheque")), fc.get(par.get("factura"))
        if not c or not f:
            errores.append("El cheque o la factura ya no están en la foto")
            continue
        if not _endosable(c["vence"], f["vence"]):
            errores.append(f"{c['doc']} vence el {_fd(c['vence'])}: con 1 día más queda después del vencimiento de "
                           f"{f['doc']} ({_fd(f['vence'])}); el proveedor no cobraría a término")
            continue
        u = min(float(c["libre"]), float(f["libre"]), float(par.get("usd") or 1e18))
        if u < 1:
            errores.append(f"{c['doc']} → {f['doc']}: sin saldo libre")
            continue
        a = {"id": uuid.uuid4().hex[:10], "cheque": c["key"], "factura": f["key"], "prv": f["prv"], "usd": round(u, 2),
             "cheque_doc": c["doc"], "librador": c["librador"], "vence_cheque": c["vence"], "factura_doc": f["doc"],
             "proveedor": f["proveedor"], "vence_factura": f["vence"], "creado": dt.datetime.now().isoformat(timespec="seconds"),
             "usuario": usuario}
        apl.append(a)
        hechos.append(a)
        c["libre"] -= u
        f["libre"] -= u
    _D()._tabla("causal_endosos", apl)
    _memo_calc.clear()
    return {"ok": True, "aplicados": hechos, "errores": errores}


def quitar_endoso(aid: str | None = None, todos: bool = False) -> dict:
    apl = [] if todos else [a for a in endosos() if a.get("id") != aid]
    _D()._tabla("causal_endosos", apl)
    _memo_calc.clear()
    return {"ok": True, "quedan": len(apl)}


# ------------------------------------------------------------------------------------------ estimado contra real
def estimaciones() -> list:
    out = []
    for p in sorted(DIR_EST.glob("causal_*.json"), reverse=True):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        ds = sorted(d.get("saldo") or {})
        out.append({"id": d.get("id") or p.stem[7:], "hecha": d.get("hecha"), "foto": d.get("foto"),
                    "desde": ds[0] if ds else None, "hasta": ds[-1] if ds else None})
    return out


def contrastar(eid: str) -> dict:
    """Estimación congelada contra el movimiento real de los bancos, por día y familia de la contrapartida.
    Lo estimado se agrupa con FAM_REAL; lo real sale de directo_real3 (cuentas de bancos, sin movimientos entre bancos)."""
    eid = "".join(ch for ch in str(eid or "") if ch.isalnum() or ch in "_-")
    if not eid:                      # sin id (p. ej. el CFO o un enlace sin parámetro): la estimación congelada más reciente
        lst = estimaciones()
        if not lst:
            raise ValueError("Todavía no hay estimaciones congeladas para contrastar")
        eid = str(lst[0]["id"])
    p = DIR_EST / f"causal_{eid}.json"
    if not p.exists():
        raise ValueError(f"No existe la estimación {eid}")
    E = json.loads(p.read_text(encoding="utf-8"))
    dias = sorted(E["saldo"])
    ult = S.q("SELECT MAX(fecha) FROM directo_real3", uno=True)[0] or ""
    hasta_real = min(ult, dias[-1]) if dias else ult
    desde_real = (_d(E["foto"]) + dt.timedelta(days=1)).isoformat()     # lo real cuenta desde el día siguiente a la foto
    real = real_bancos(desde_real, hasta_real) if dias and hasta_real >= desde_real else {}
    fams = defaultdict(lambda: {"est": defaultdict(float), "real": defaultdict(float), "conceptos": []})
    for f in E["filas"]:
        if not f.get("banco"):
            continue
        x = fams[FAM_REAL.get(f["id"], "OTR")]
        for d, v in (f.get("dias") or {}).items():
            x["est"][d] += v
        x["conceptos"].append({"id": f["id"], "nombre": f["nombre"], "capa": f["capa"], "dias": f.get("dias") or {}})

    def al_dia(f):          # un sábado o feriado va al día hábil anterior de la estimación (si no hay, al siguiente)
        prev = [d for d in dias if d <= f]
        if prev:
            return prev[-1]
        for d in dias:
            if d >= f:
                return d
        return None
    for f, porfam in real.items():
        d = al_dia(f)
        if d is None:
            continue
        for fam, v in porfam.items():
            k = FAM_REAL_DE.get(fam, fam)
            fams[k if k in FAM_NOMBRE else "OTR"]["real"][d] += v
    s0 = float(E["saldo_inicial"]["usado"])
    saldo_real, s = {}, s0
    for d in dias:
        if d > hasta_real:
            break
        s += sum(x["real"].get(d, 0.0) for x in fams.values())
        saldo_real[d] = round(s)
    filas = [{"fam": k, "nombre": FAM_NOMBRE[k], "est": {d: round(v) for d, v in fams[k]["est"].items()},
              "real": {d: round(v) for d, v in fams[k]["real"].items()}, "conceptos": fams[k]["conceptos"]}
             for k in FAM_NOMBRE if k in fams]
    # control: saldo contable de bancos de cada foto posterior (si no coincide con el saldo que arma el mayor, hay
    # movimientos cargados con otra fecha o saldos mal tomados: se muestra la diferencia sin explicar en vez de esconderla)
    saldo_foto = {}
    for fe, data in S.q("SELECT fecha, data FROM fotos WHERE fecha>? AND fecha<=? ORDER BY fecha", (E["foto"], hasta_real)):
        fx = json.loads(data)
        tcx = float(fx["tc"])
        d = al_dia(fe)
        if d:
            saldo_foto[d] = round(sum(float(x["saldo"]) / tcx for x in fx.get("disponible", [])
                                      if str(x.get("cuenta") or "").startswith(("1.1.01.02.001", "1.1.01.02.002"))))
    return {"id": eid, "hecha": E.get("hecha"), "foto": E["foto"], "dias": dias, "hasta_real": hasta_real,
            "dias_reales": len(saldo_real), "saldo_inicial": s0, "saldo_est": E["saldo"], "saldo_real": saldo_real,
            "saldo_foto": saldo_foto,
            "caja_minima": (E.get("parametros") or {}).get("caja_minima_usd"), "filas": filas,
            "nota": "Lo real es el mayor de las cuentas de bancos por familia de la contrapartida. Las cobranzas de ventas "
                    "nuevas y de facturas ya emitidas llegan juntas al banco: se comparan sumadas por familia."}
