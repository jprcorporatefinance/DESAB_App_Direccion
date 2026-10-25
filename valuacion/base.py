"""Datos de entrada de la valuación (CFROI y APV).

Dos fuentes, las mismas de los informes «El mapa de Madden» y «Cuánto vale»:
  1. La serie del módulo Rentabilidad (rentabilidad/roic_descompuesto.json): ventas, capital invertido, proveedores con costo y su
     tasa, deuda bancaria, NOPAT repetible y no repetible, Rf, ERP, EMBI, Ku, WACC y EVA por ejercicio (julio–junio).
  2. La base del ERP (Clarion, sólo lectura): saldos del asiento de cierre al 30/6 (bienes de uso, intangibles, caja, activo,
     pasivo y patrimonio), altas netas de bienes de uso en dólares del día, amortizaciones y alquileres en dólares por renglón,
     y la vida de los activos (bruto ÷ amortización del año en pesos de la misma base).
La lectura del ERP se guarda en DESAB_DIR_TRABAJO/valuacion_base.json. Sin VPN se usa esa copia; si no existe, la semilla de
abajo (lectura del 25/10/2026), y la pantalla lo avisa.
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib

import nucleo as N

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
CACHE = N.TRABAJO / "valuacion_base.json"

SEMILLA = {
    "leido": "2026-10-25 (semilla de la plataforma)",
    "origen": "semilla",
    # ej: [1201 bruto, 1202 amort. acum., 1203 intangibles, 1204 amort. acum. intangibles, 1101 caja y bancos, 1205, 1206]  (M ARS homogéneos al 30/6)
    "cierre": {2011: [6.930, -3.683, 0.113, -0.040, 10.165, 0, 0], 2012: [11.606, -4.129, 0.113, -0.051, 10.676, 0, 0],
               2013: [19.296, -4.791, 0.240, -0.061, 10.492, 2.729, 0], 2014: [21.746, -6.234, 0.331, -0.094, 20.893, 7.085, 0],
               2015: [22.872, -7.975, 0.366, -0.133, 12.099, 7.636, 0], 2016: [23.012, -8.954, 0.335, -0.160, 14.973, 9.818, 0],
               2017: [23.720, -9.007, 0.335, -0.193, 43.508, 4.305, 0], 2018: [73.008, -15.409, 0.325, -0.215, 47.606, 4.305, 0],
               2019: [148.305, -54.007, 9.206, -4.510, 198.306, 0.121, 2.135], 2020: [188.759, -67.234, 2.271, -1.967, 619.492, 160.0, 5.494],
               2021: [351.949, -104.115, 3.410, -3.107, 883.778, 395.16, 5.494], 2022: [685.007, -215.880, 5.593, -5.344, 1332.557, 930.15, 22.064],
               2023: [1637.323, -527.808, 26.521, -19.289, 1716.929, 930.65, 22.064], 2024: [6243.515, -2378.764, 103.683, -55.116, 3253.022, 577.083, 0],
               2025: [9118.127, -3891.797, 329.197, -113.042, 5086.54, 323.097, 0], 2026: [12176.463, -6127.233, 1159.322, -461.039, 10680.362, 759.689, 2918.409]},
    # balance del último cierre (M ARS): activo corriente (11), activo no corriente (12), pasivo (2), capital (31), resultados (32)
    "balance": {"ej": 2026, "ac": 88964.9, "anc": 10425.6, "pas": 80803.0, "capital": 665.7, "resultados": 17830.4},
    "altas_usd": {2012: .4617, 2013: 1.582, 2014: .193, 2015: .0815, 2016: -.14, 2017: -.3625, 2018: -.3865, 2019: .3133, 2020: -.8704,
                  2021: .5819, 2022: .776, 2023: .6684, 2024: .2079, 2025: .5161, 2026: .4619},
    "amort_usd": {2011: .1777, 2012: .2223, 2013: .199, 2014: .3044, 2015: .3768, 2016: .3329, 2017: .3223, 2018: .3331, 2019: .3382, 2020: .7427,
                  2021: .1917, 2022: .355, 2023: .4041, 2024: .4537, 2025: .5209, 2026: .6677},
    "alq_usd": {2011: .2115, 2012: .2196, 2013: .2206, 2014: .2325, 2015: .2222, 2016: .1528, 2017: .2279, 2018: .2028, 2019: .2116, 2020: .1879,
                2021: .2317, 2022: .2126, 2023: .3144, 2024: .3207, 2025: .4000, 2026: .4214},
    "vida_obs": {2023: [61.294, 690.6], 2024: [137.147, 1663.8], 2025: [570.847, 6347.2], 2026: [778.8, 9447.3]},
    "especiales": {"revaluo_2018_ars": [47.433, -6.409], "amort_acelerada_2020_ars": 21.329},
    "tc_junio": {2011: 4.10, 2012: 4.51, 2013: 5.36, 2014: 8.13, 2015: 9.07, 2016: 14.85, 2017: 16.34, 2018: 27.12, 2019: 42.73, 2020: 70.04,
                 2021: 95.60, 2022: 123.13, 2023: 251.68, 2024: 908.02, 2025: 1174.57, 2026: 1477.28},
}
# Inflación de EE.UU. (CPI-U, promedio interanual julio–junio), aproximada; el último ejercicio es estimado
PI_US = {2011: .020, 2012: .029, 2013: .017, 2014: .016, 2015: .006, 2016: .008, 2017: .019, 2018: .022, 2019: .021, 2020: .017,
         2021: .026, 2022: .074, 2023: .060, 2024: .033, 2025: .027, 2026: .028}

_EXCL = ("a.IdStatus<>0 AND a.Tipo<>'0' AND NOT (DATE_FORMAT(a.Fecha,'%m-%d')='07-01' AND (a.Concepto LIKE 'APERTURA%' OR a.Concepto LIKE '--0000-00008563%')) "
         "AND a.Concepto NOT LIKE '%nflaci%' AND a.Concepto NOT LIKE 'AJUSTE POR REEXPRESION%' AND a.Concepto NOT LIKE 'RECPAN%' AND a.Concepto NOT LIKE 'AJUSTE POR INFLA%'")
_EJ = "CASE WHEN MONTH(i.Fecha)>=7 THEN YEAR(i.Fecha)+1 ELSE YEAR(i.Fecha) END"


def _ints(d):
    return {int(k): v for k, v in d.items()}


def _normal(b: dict) -> dict:
    for k in ("cierre", "altas_usd", "amort_usd", "alq_usd", "vida_obs", "tc_junio"):
        b[k] = _ints(b[k])
    return b


def serie_rentabilidad() -> dict[int, dict]:
    p = RAIZ / "rentabilidad" / "roic_descompuesto.json"
    return {x["ej"]: x for x in json.load(open(p, encoding="utf-8"))}


def leer_erp(log=print) -> dict:
    """Relee la base del ERP (2 a 3 minutos). Requiere VPN. Guarda la copia en el directorio de trabajo."""
    from db import Sesion
    b = json.loads(json.dumps(SEMILLA)); b = _normal(b)
    with Sesion() as s:
        log("Saldos de cierre de bienes de uso y caja")
        f = s.filas("SELECT YEAR(a.Fecha) ej, LEFT(CAST(i.IdCuenta AS CHAR),4) g, -SUM(i.Debe-i.Haber)/1e6 v FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento "
                    "WHERE a.IdStatus<>0 AND a.Tipo='0' AND DATE_FORMAT(a.Fecha,'%m-%d')='06-30' AND (CAST(i.IdCuenta AS CHAR) LIKE '12%' OR CAST(i.IdCuenta AS CHAR) LIKE '1101%') GROUP BY ej, g")
        orden = ["1201", "1202", "1203", "1204", "1101", "1205", "1206"]
        cierre = {}
        for r in f:
            if r["g"] in orden:
                cierre.setdefault(int(r["ej"]), [0.0] * 7)[orden.index(r["g"])] = float(r["v"] or 0)
        b["cierre"] = {e: v for e, v in cierre.items() if e >= 2011}
        ult = max(b["cierre"])
        log("Balance del último cierre")
        f = s.filas(f"SELECT LEFT(CAST(i.IdCuenta AS CHAR),2) g, -SUM(i.Debe-i.Haber)/1e6 v FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento "
                    f"WHERE a.IdStatus<>0 AND a.Tipo='0' AND a.Fecha='{ult}-06-30' AND LEFT(CAST(i.IdCuenta AS CHAR),1) IN ('1','2','3') GROUP BY g")
        g = {r["g"]: float(r["v"] or 0) for r in f}
        b["balance"] = {"ej": ult, "ac": g.get("11", 0), "anc": g.get("12", 0), "pas": -sum(v for k, v in g.items() if k[0] == "2"),
                        "capital": -g.get("31", 0), "resultados": -sum(v for k, v in g.items() if k in ("32", "33"))}
        log("Altas netas de bienes de uso en dólares del día")
        f = s.filas(f"SELECT {_EJ} ej, SUM(i.ImporteM2DB-i.ImporteM2CR)/1e6 v FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento "
                    f"WHERE {_EXCL} AND a.Concepto NOT LIKE 'REVALUACION%' AND (CAST(i.IdCuenta AS CHAR) LIKE '1201%' OR CAST(i.IdCuenta AS CHAR) LIKE '1203%') GROUP BY ej")
        b["altas_usd"] = {int(r["ej"]): float(r["v"] or 0) for r in f if 2012 <= int(r["ej"]) <= ult}
        log("Amortizaciones y alquileres")
        f = s.filas(f"SELECT {_EJ} ej, CASE WHEN p.Descripcion LIKE '%AMORTIZ%' THEN 'A' ELSE 'L' END g, SUM(i.ImporteM2DB-i.ImporteM2CR)/1e6 v, SUM(CASE WHEN a.Concepto LIKE '%ROCK%' OR a.Concepto LIKE '%ACELERADA%' THEN 0 ELSE i.Debe-i.Haber END)/1e6 ars "
                    f"FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta "
                    f"WHERE {_EXCL} AND CAST(i.IdCuenta AS CHAR) LIKE '5%' AND (p.Descripcion LIKE '%AMORTIZ%' OR p.Descripcion LIKE 'ALQUILER%') GROUP BY ej, g")
        b["amort_usd"] = {int(r["ej"]): float(r["v"] or 0) for r in f if r["g"] == "A" and 2011 <= int(r["ej"]) <= ult}
        b["alq_usd"] = {int(r["ej"]): float(r["v"] or 0) for r in f if r["g"] == "L" and 2011 <= int(r["ej"]) <= ult}
        amars = {int(r["ej"]): float(r["ars"] or 0) for r in f if r["g"] == "A"}
        # vida: amortización ordinaria del año (sin ROCK ni acelerada) sobre el bruto de apertura, en pesos de la misma base
        b["vida_obs"] = {e: [amars[e], b["cierre"][e - 1][0] + b["cierre"][e - 1][2]] for e in range(ult - 3, ult + 1) if e in amars and e - 1 in b["cierre"]}
    b["leido"] = dt.datetime.now().isoformat(timespec="minutes"); b["origen"] = "erp"
    CACHE.write_text(json.dumps(b, ensure_ascii=False, indent=1), encoding="utf-8")
    return b


def base() -> dict:
    if CACHE.exists():
        try:
            return _normal(json.loads(CACHE.read_text(encoding="utf-8")))
        except Exception:
            pass
    return _normal(json.loads(json.dumps(SEMILLA)))
