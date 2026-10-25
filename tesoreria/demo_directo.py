"""Historia de demostración del cash flow directo (DESAB_DEMO=1): tres bancos, la caja y la cartera de valores, con
clientes y proveedores inventados, cheques recibidos, endosados y depositados uno por uno."""
from __future__ import annotations

import datetime as dt
import random

from . import directo as D

BANCOS = ["1.1.01.02.001.004", "1.1.01.02.001.001", "1.1.01.02.001.003"]
PESO = [0.55, 0.30, 0.15]
CAJA = "1.1.01.01.001.001"
CH, TRF, TAR = "1.1.01.01.002.001", "1.1.01.01.002.004", "1.1.01.01.002.003"
PLAN = {"1.1.01.02.001.004": "Banco Galicia Villegas 303-0", "1.1.01.02.001.001": "Banco Pcia 6600-1690/0",
        "1.1.01.02.001.003": "Banco Nacion Villegas 11194-80", CAJA: "Efectivo $", CH: "Valores en cartera $", TRF: "Valores transferencias",
        TAR: "Tarjetas vs.", "2.1.01.03.001": "Sueldos a pagar", "2.1.01.03.002": "Cargas sociales a pagar", "2.1.01.02.001": "IVA a pagar",
        "2.1.01.02.003": "Ingresos brutos a pagar", "5.1.03.03.001": "Energía y servicios", "5.1.03.01.001": "Fletes y acarreos"}
CLIENTES = {str(i + 1): n for i, n in enumerate(["Agro Los Robles SA", "Establecimiento La Pampa", "Hnos. Ferrari", "Cooperativa Unión",
            "El Ombú SRL", "Don Tito Agro", "La Esperanza SA", "Campos del Sur", "Agrícola Santa Fe", "Productores Unidos"])}
PROVEEDORES = {str(i + 1): n for i, n in enumerate(["Corteva Agriscience", "Syngenta Agro", "Bayer CropScience", "YPF Agro", "Profertil",
               "Bunge Fertilizantes", "Transporte Ruta 5", "Nidera Semillas"])}


def cargar(hoy):
    if D.q("SELECT 1 FROM directo_real3 LIMIT 1"):
        return
    rnd = random.Random(5)
    desde = dt.date.fromisoformat(D.DESDE_DEFECTO)
    filas, vals, d, nro = [], [], desde, 50000
    cli = lambda: "C" + rnd.choice(list(CLIENTES))
    prv = lambda: "P" + rnd.choice(list(PROVEEDORES))

    def mov(f, cod, fam, sub, usd):
        filas.append((f, cod, "0", fam, sub, round(usd * 1450, 2), round(usd, 2)))

    while d < hoy:
        if d.weekday() < 5:
            f = d.isoformat()
            vol = {4: 1.3, 5: 1.2, 6: 2.0, 7: 1.9, 11: .7}.get(d.month, 1.0)
            # cheques recibidos: el 84 % se endosa a proveedores, el resto se deposita
            for _ in range(rnd.randint(2, 5)):
                c, v = cli(), rnd.uniform(5e3, 40e3) * vol
                nro += 1
                mov(f, CH, "CLI", c, v)
                vals.append((f, "rec", "CH3", str(nro), 1, c[1:], "0", "", (d + dt.timedelta(days=15)).isoformat(), v * 1450, v))
                if rnd.random() < 0.84:
                    p = prv()
                    mov(f, CH, "PRO", p, -v)
                    mov(f, "2.1.01.01.001.001", "PRO", p, 0)
                    vals.append((f, "end", "CH3", str(nro), 1, c[1:], p[1:], "", (d + dt.timedelta(days=15)).isoformat(), v * 1450, v))
                else:
                    b = rnd.choices(BANCOS, PESO)[0]
                    mov(f, CH, "INT", "A" + b, -v)
                    mov(f, b, "VALC", c, v)
                    vals.append((f, "dep", "CH3", str(nro), 1, c[1:], "0", b, (d + dt.timedelta(days=15)).isoformat(), v * 1450, v))
            # transferencias de clientes: pasan por la cartera y se acreditan el mismo día
            for _ in range(rnd.randint(2, 6)):
                c, v, b = cli(), rnd.uniform(5e3, 60e3) * vol, rnd.choices(BANCOS, PESO)[0]
                mov(f, TRF, "CLI", c, v)
                mov(f, TRF, "INT", "A" + b, -v)
                mov(f, b, "VALT", c, v)
            # pagos a proveedores por transferencia y cheques propios que se debitan
            for _ in range(rnd.randint(1, 4)):
                mov(f, rnd.choices(BANCOS, PESO)[0], "PRO", prv(), -rnd.uniform(10e3, 70e3) * vol)
            if rnd.random() < 0.6:
                mov(f, BANCOS[0], "CPR", prv(), -rnd.uniform(5e3, 30e3))
            if d.day in (4, 5, 18):
                mov(f, BANCOS[0], "SUE", "A2.1.01.03.001", -rnd.uniform(40e3, 60e3))
                mov(f, BANCOS[0], "SUE", "A2.1.01.03.002", -rnd.uniform(15e3, 25e3))
            if d.day in (10, 13, 15, 20):
                mov(f, BANCOS[1], "FIS", "A2.1.01.02.001", -rnd.uniform(20e3, 50e3))
                mov(f, BANCOS[0], "FIS", "A2.1.01.02.003", -rnd.uniform(5e3, 15e3))
            mov(f, BANCOS[0], "GAS", "A5.1.03.03.001", -rnd.uniform(1e3, 4e3))
            # caja: cobranzas en efectivo, gastos y depósito al banco
            ef = 0.0
            for _ in range(rnd.randint(1, 4)):
                v = rnd.uniform(1e3, 8e3)
                ef += v
                mov(f, CAJA, "CLI", cli(), v)
            mov(f, CAJA, "GAS", "A5.1.03.01.001", -rnd.uniform(300, 1500))
            mov(f, CAJA, "INT", "A" + BANCOS[0], -ef * 0.9)
            mov(f, BANCOS[0], "INT", "A" + CAJA, ef * 0.9)
        d += dt.timedelta(days=1)
    filas = [x for x in D._sumar_claves(filas) if abs(x[6]) > 0.001]
    D._muchos("INSERT OR REPLACE INTO directo_real3 VALUES(?,?,?,?,?,?,?)", filas)
    D._muchos("INSERT INTO directo_valores VALUES(?,?,?,?,?,?,?,?,?,?,?)", vals)
    D._muchos("INSERT OR REPLACE INTO directo_apertura VALUES(?,?,?,?,?)",
              [(b, "0", 1.2e6 * 1450, 1.2e6, D.DESDE_DEFECTO) for b in BANCOS] + [(CAJA, "0", 60e3 * 1450, 60e3, D.DESDE_DEFECTO),
                                                                                (CH, "0", 900e3 * 1450, 900e3, D.DESDE_DEFECTO)])
    D._tabla("nombres", {"plan": PLAN, "sucursales": {"1": "Rufino", "2": "Villegas", "3": "Venado Tuerto"}, "clientes": CLIENTES,
                         "proveedores": PROVEEDORES, "tipos_mov": {}, "corredores": {}, "exportadores": {}})
    D._tabla("depositos_banco", [{"cod": BANCOS[0], "forma": "EFE", "imp": 70}, {"cod": BANCOS[1], "forma": "EFE", "imp": 30},
                                 {"cod": BANCOS[0], "forma": "CH3", "imp": 80}, {"cod": BANCOS[2], "forma": "CH3", "imp": 20},
                                 {"cod": BANCOS[0], "forma": "TAR", "imp": 100}])
    D._tabla("cheques_destino", [{"fp": "CH3", "destino": "endosado", "echeq": "1", "imp": 84}, {"fp": "CH3", "destino": "depositado", "echeq": "1", "imp": 16},
                                 {"fp": "CH3", "destino": "endosado", "echeq": "0", "imp": 80}, {"fp": "CH3", "destino": "depositado", "echeq": "0", "imp": 20},
                                 {"fp": "TAR", "destino": "endosado", "echeq": "0", "imp": 75}, {"fp": "TAR", "destino": "depositado", "echeq": "0", "imp": 25}])
    D._tabla("version", D.VERSION_DATOS)
