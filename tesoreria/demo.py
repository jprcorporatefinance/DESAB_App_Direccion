"""Foto de demostración: misma forma que la de fuentes.py, con números inventados.

Sirve para probar la app sin VPN (DESAB_DEMO=1). La pantalla lo marca como DEMO.
"""
from __future__ import annotations

import datetime as dt
import random

CLIENTES = ["Agro Los Robles SA", "Establecimiento La Pampa", "Hnos. Ferrari", "Cooperativa Unión",
            "El Ombú SRL", "Don Tito Agro", "La Esperanza SA", "Campos del Sur", "Agrícola Santa Fe",
            "Productores Unidos", "Siembras del Oeste", "Estancia San José"]
PROVEEDORES = ["Corteva Agriscience", "Syngenta Agro", "Bayer CropScience", "YPF Agro", "Profertil",
               "Bunge Fertilizantes", "Transporte Ruta 5", "Nidera Semillas"]
SUCURSALES = {"1": "Rufino", "2": "Villegas", "3": "Venado Tuerto", "4": "Piedritas", "5": "Teodelina", "6": "Canals"}
PESO_SUC = {"1": 0.24, "2": 0.22, "3": 0.18, "4": 0.14, "5": 0.12, "6": 0.10}
BANCOS = [("1.1.01.02.001.003", "BANCO NACION VILLEGAS", 0.45), ("1.1.01.02.001.004", "BANCO GALICIA VILLEGAS", 0.25),
          ("1.1.01.02.001.005", "BANCO SANTANDER RIO CAPITAL", 0.15), ("1.1.01.02.001.019", "BANCO MACRO", 0.10),
          ("1.1.01.01.001.001", "EFECTIVO $", 0.05)]
PLAN = {
    "1.1.01.01.001.001": "EFECTIVO $", "1.1.01.01.002.001": "VALORES EN CARTERA $", "1.1.01.01.002.002": "VALORES EN CARTERA U$S",
    "1.1.01.01.002.003": "TARJETAS VS.", "1.1.01.01.002.004": "VALORES TRANSFERENCIAS", "1.1.03.01.001.001": "CUENTAS A COBRAR U$S",
    "1.1.03.01.001.002": "CUENTAS A COBRAR GRANOS U$S", "1.1.03.01.001.003": "CUENTAS A COBRAR GRANOS $",
    "1.1.03.01.001.009": "CUENTAS A COBRAR PESOS", "2.1.01.01.001.001": "CUENTAS A PAGAR $", "2.1.01.01.001.002": "CUENTAS A PAGAR U$S",
    "2.1.01.01.004.005": "AJUSTE VALORES POSDATADOS", "2.1.01.04.001": "PRÉSTAMOS BANCARIOS", "2.1.01.03.001": "SUELDOS A PAGAR",
    "2.1.01.03.002": "CARGAS SOCIALES A PAGAR", "2.1.01.02.001": "IVA A PAGAR", "2.1.01.02.003": "INGRESOS BRUTOS A PAGAR",
    "2.1.01.02.004": "GANANCIAS ANTICIPOS", "5.1.03.01.001": "FLETES Y ACARREOS", "5.1.03.02.001": "ALQUILERES",
    "5.1.03.03.001": "ENERGIA Y SERVICIOS", "5.1.03.04.001": "MANTENIMIENTO", "5.1.03.05.001": "COMBUSTIBLES Y LUBRICANTES",
    "5.1.03.06.001": "SEGUROS", "5.1": "GASTOS (VARIAS CUENTAS)", "1.1.01.02.002.001": "BANCO NACION U$S",
}
for c, n, _ in BANCOS:
    PLAN[c] = n


def foto_demo(hoy=None, semilla=7):
    rnd = random.Random(semilla)
    hoy = hoy or dt.date.today()
    tc = 1450.0
    suc = lambda: rnd.choices(list(PESO_SUC), weights=list(PESO_SUC.values()))[0]
    total = 180_000_000.0
    disponible = [{"id": f"cta:{c}", "nombre": n, "cuenta": c, "saldo": round(total * w, 2), "moneda": "ARS", "capa": "CB",
                   "sucursal": "0"} for c, n, w in BANCOS]
    disponible.append({"id": "cta:usd", "nombre": "BANCO NACION U$S", "cuenta": "1.1.01.02.002.001", "saldo": 42_000 * tc,
                       "saldo_usd": 42_000, "moneda": "USD", "capa": "CB", "sucursal": "0"})
    partidas = []

    def add(key, concepto, fecha, importe, **kw):
        partidas.append({"key": key, "concepto": concepto, "fecha": fecha.isoformat(), "importe": round(importe, 2),
                         "origen": "sistema", **kw})

    for i in range(70):
        f = hoy + dt.timedelta(days=rnd.randint(-3, 150))
        add(f"valor:CH3:{1000 + i}:1", "cheques_cartera", f, rnd.uniform(2, 45) * 1e6, contraparte=rnd.choice(CLIENTES),
            detalle=f"Cheque diferido N° {80000 + i}", cuenta="1.1.01.01.002.001", tabla="valores", sucursal=suc())
    for i in range(10):
        f = hoy + dt.timedelta(days=rnd.randint(1, 25))
        add(f"valor:TAR:{3000 + i}", "tarjetas_transf", f, rnd.uniform(0.5, 4) * 1e6, contraparte=rnd.choice(CLIENTES),
            detalle="Tarjeta agro a acreditar", cuenta="1.1.01.01.002.003", tabla="valores", sucursal=suc())
    for i in range(160):
        f = hoy + dt.timedelta(days=rnd.randint(-60, 200))
        usd = rnd.uniform(3_000, 90_000)
        granos = rnd.random() < 0.15
        if rnd.random() < 0.8:
            add(f"cxc:{5000 + i}:1", "cobranza_clientes", f, usd * tc, importe_usd=round(usd, 2), moneda="USD",
                contraparte=rnd.choice(CLIENTES), detalle=f"FC {5000 + i}" + (" · granos" if granos else ""),
                cuenta="1.1.03.01.001.002" if granos else "1.1.03.01.001.001", tabla="ctacte", sucursal=suc())
        else:
            add(f"cxc:{5000 + i}:1", "cobranza_clientes", f, usd * tc * 0.3, contraparte=rnd.choice(CLIENTES),
                detalle=f"FC combustibles {5000 + i}", cuenta="1.1.03.01.001.009", tabla="ctacte", sucursal=suc())
    for i in range(65):
        f = hoy + dt.timedelta(days=rnd.randint(-10, 180))
        prov = rnd.choice(PROVEEDORES)
        if "Transporte" in prov:
            add(f"cxp:{7000 + i}:FC:{f}", "proveedores", f, -rnd.uniform(3, 25) * 1e6, contraparte=prov,
                detalle=f"FC {7000 + i}", cuenta="2.1.01.01.001.001", tabla="ctacte_prov", sucursal=suc())
            continue
        usd = rnd.uniform(15_000, 120_000) * (1.8 if "Corteva" in prov else 1)
        add(f"cxp:{7000 + i}:FC:{f}", "proveedores", f, -usd * tc, importe_usd=round(-usd, 2), moneda="USD", contraparte=prov,
            detalle=f"FC {7000 + i}", cuenta="2.1.01.01.001.002", tabla="ctacte_prov", sucursal=suc())
    for i in range(40):
        f = hoy + dt.timedelta(days=rnd.randint(0, 120))
        add(f"chp:11:1:{9000 + i}", "cheques_propios", f, -rnd.uniform(3, 22) * 1e6, contraparte=rnd.choice(PROVEEDORES),
            detalle=f"E-cheq propio N° {9000 + i}", cuenta="2.1.01.01.004.005", tabla="op_valores", sucursal="0")
    for m in range(7):
        f = (hoy.replace(day=1) + dt.timedelta(days=32 * m)).replace(day=15)
        if f >= hoy:
            add(f"deuda:11:prendario:{f}:{m}", "deuda_financiera", f, -38e6, contraparte="Banco Nación",
                detalle="Cuota préstamo prendario", cuenta="2.1.01.04.001", tabla="pbi_deuda_financiera", sucursal="0")
    for w in range(0, 180, 9):
        f = hoy + dt.timedelta(days=w + 3)
        add(f"cor:{f}:1:2", "venta_granos", f, rnd.uniform(10, 60) * 1e6, contraparte="Corredores y exportadores",
            detalle="Liquidaciones a cobrar", cuenta="1.1.03.01.001.003", tabla="ctacte_corredor", sucursal="0")

    granos = [
        {"grano": "Soja", "tn": 1850.0, "contratos": 23, "detalle": "Contratos abiertos con entrega vencida", "cuenta": "contratos"},
        {"grano": "Maíz", "tn": 2400.0, "contratos": 17, "detalle": "Contratos abiertos con entrega vencida", "cuenta": "contratos"},
        {"grano": "Trigo", "tn": 600.0, "contratos": 5, "detalle": "Contratos abiertos con entrega vencida", "cuenta": "contratos"},
    ]
    granos_a_recibir = [
        {"grano": "Trigo", "tn": 3200.0, "fecha": (hoy + dt.timedelta(days=45)).isoformat(), "detalle": "Canje trigo cosecha fina"},
        {"grano": "Soja", "tn": 900.0, "fecha": (hoy + dt.timedelta(days=10)).isoformat(), "detalle": "Canje soja pendiente de entrega"},
        {"grano": "Soja", "tn": -1200.0, "fecha": (hoy + dt.timedelta(days=95)).isoformat(), "detalle": "Venta contratada a exportador"},
    ]

    def suma(c):
        return sum(p["importe"] for p in partidas if p["concepto"] == c)

    saldos = [
        {"rubro": "Caja y bancos", "cuentas": "1.1.01.01.001 / 1.1.01.02", "contable": sum(d["saldo"] for d in disponible) + 1_250_000,
         "detalle": sum(d["saldo"] for d in disponible), "concepto": "disponible"},
        {"rubro": "Cheques de terceros en cartera", "cuentas": "1.1.01.01.002", "contable": suma("cheques_cartera") + suma("tarjetas_transf"),
         "detalle": suma("cheques_cartera") + suma("tarjetas_transf"), "concepto": "cheques_cartera"},
        {"rubro": "Deudores por ventas", "cuentas": "1.1.03.01", "contable": suma("cobranza_clientes") * 1.012,
         "detalle": suma("cobranza_clientes"), "concepto": "cobranza_clientes"},
        {"rubro": "Proveedores", "cuentas": "2.1.01.01.001", "contable": suma("proveedores"), "detalle": suma("proveedores"), "concepto": "proveedores"},
        {"rubro": "Cheques propios diferidos", "cuentas": "2.1.01.01.004.005", "contable": suma("cheques_propios") - 4_300_000,
         "detalle": suma("cheques_propios"), "concepto": "cheques_propios"},
        {"rubro": "Préstamos bancarios", "cuentas": "2.1.01.04", "contable": -420_000_000.0, "detalle": suma("deuda_financiera"),
         "concepto": "deuda_financiera", "nota": "El mayor incluye capital que vence después del horizonte."},
    ]
    rep = lambda: {k: round(v * rnd.uniform(0.8, 1.2), 3) for k, v in PESO_SUC.items()}
    cuentas_hist = [
        {"cod": "2.1.01.03.001", "des": "SUELDOS A PAGAR", "clase": "sueldos", "mensual": 165_000_000.0, "reparto": {**rep(), "0": 0.3}},
        {"cod": "2.1.01.03.002", "des": "CARGAS SOCIALES A PAGAR", "clase": "sueldos", "mensual": 46_000_000.0, "reparto": {**rep(), "0": 0.3}},
        {"cod": "2.1.01.02.001", "des": "IVA A PAGAR", "clase": "impuestos", "mensual": 95_000_000.0, "reparto": {"0": 1}},
        {"cod": "2.1.01.02.003", "des": "INGRESOS BRUTOS A PAGAR", "clase": "impuestos", "mensual": 28_000_000.0, "reparto": {"0": 1}},
        {"cod": "2.1.01.02.004", "des": "GANANCIAS ANTICIPOS", "clase": "impuestos", "mensual": 40_000_000.0, "reparto": {"0": 1}},
        {"cod": "5.1.03.01.001", "des": "FLETES Y ACARREOS", "clase": "gastos", "mensual": 52_000_000.0, "reparto": rep()},
        {"cod": "5.1.03.02.001", "des": "ALQUILERES", "clase": "gastos", "mensual": 21_000_000.0, "reparto": rep()},
        {"cod": "5.1.03.03.001", "des": "ENERGIA Y SERVICIOS", "clase": "gastos", "mensual": 14_000_000.0, "reparto": rep()},
        {"cod": "5.1.03.04.001", "des": "MANTENIMIENTO", "clase": "gastos", "mensual": 18_000_000.0, "reparto": rep()},
        {"cod": "5.1.03.05.001", "des": "COMBUSTIBLES Y LUBRICANTES", "clase": "gastos", "mensual": 24_000_000.0, "reparto": rep()},
        {"cod": "5.1.03.06.001", "des": "SEGUROS", "clase": "gastos", "mensual": 9_000_000.0, "reparto": {"0": 1}},
    ]
    historico = {"meses": ["demo"], "cuentas": cuentas_hist, "ventas_contado_diario": 9_000_000.0}
    return {"fecha": hoy.isoformat(), "tc": tc, "demo": True, "disponible": disponible, "partidas": partidas,
            "granos": granos, "granos_a_recibir": granos_a_recibir, "saldos": saldos, "historico": historico,
            "sucursales": SUCURSALES, "plan": PLAN,
            "generada": dt.datetime.now().isoformat(timespec="seconds"), "avisos": ["Datos de demostración: no son de DESAB."]}
