"""Caja por unidad de negocio, revisión de la necesidad de financiamiento y plan para no tomarla (29/11/2026).

Pedido de JPR: abrir la evolución de la caja por unidad, decidir si hay que salir a financiar 9,1 M USD o si la cifra hay que
revisarla, armar un plan para generar caja sin tomar esa suma y seguir lo real contra lo estimado.

Todo en USD. Parte de la caja multiescala (tesoreria/caja_multiescala: real de Clarion hasta ayer + proyección causal a jun-27),
que es la proyección validada de la app, y le hace cuatro cosas:
  1. Validación: prueba uno por uno los cuatro reparos del CFO digital (corridas #170 y #171) con datos de la app y de Clarion.
  2. Proyección corregida: la base + lo que la validación muestra que hay que cambiar, con el monto por mes y el porqué.
  3. Flujo por unidad: fitosanitarios, fertilizantes, semillas, varios, combustibles, granos, servicios y central. Las filas de
     cobros y pagos de la caja se abren con claves medidas en el ERP (eva_renglones: fecha de cobro = factura + días de cobro
     reales; fecha de pago = factura − días de stock + días de proveedor), del mismo mes del ejercicio anterior.
  4. Plan sin financiamiento nuevo: palancas por unidad (plan_valor/datos/agregar_valor.json) con su caja mes a mes contra la
     caja mínima, al 50, 75 y 100 % de ejecución.
  5. Seguimiento: cada proyección congelada (la multiescala congela una por foto; la de referencia es la del viernes) contra
     lo real de los mismos días, por familia y por unidad. Un desvío mayor al 15 % (y a 50 mil USD) va a revisión.

    python -X utf8 -m pentagono.caja_unidades          -> datos/caja_unidades.json (y lo imprime)
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import pathlib
import threading
import time
from collections import defaultdict

RAIZ = pathlib.Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "datos" / "caja_unidades.json"
BI = pathlib.Path("C:/Users/j_p_r/jpr/desab-clarion-mcp/desab_bi/datos/costo/eva_renglones.csv.gz")
AGREGAR = RAIZ / "plan_valor" / "datos" / "agregar_valor.json"

UNIDADES = ["fito", "fert", "sem", "var", "comb", "gra", "serv", "central"]
NOMBRE_U = {"fito": "Fitosanitarios", "fert": "Fertilizantes", "sem": "Semillas", "var": "Varios", "comb": "Combustibles",
            "gra": "Granos", "serv": "Servicios", "central": "Central (estructura, impuestos, deuda e inversiones)"}
HOJA = {"FITOSANITARIOS": "fito", "SEMILLAS": "sem", "FERTILIZANTES": "fert", "VARIOS": "var", "COMBUSTIBLES": "comb"}
INSUMOS = ("fito", "fert", "sem", "var")

# familias del seguimiento (las del pedido) ← filas de la caja multiescala
FAMILIA = {"cob_insumos": "cobranzas", "cob_combustibles": "cobranzas", "cob_servicios": "cobranzas", "cob_granos": "granos",
           "chq_terceros": "valores", "prov_corteva": "proveedores", "prov_otros": "proveedores", "prov_cheques": "proveedores",
           "gra_pagar": "granos", "sueldos": "sueldos", "cargas": "sueldos", "imp_iva": "impuestos", "imp_ganancias": "impuestos",
           "imp_iibb_cm": "impuestos", "imp_iibb_agente": "impuestos", "imp_otros": "impuestos", "gastos": "gastos",
           "fin_capital": "deuda", "fin_capital_tasa0": "deuda", "fin_intereses": "deuda", "coberturas_a3": "inversiones",
           "rend_fci": "inversiones", "inversiones": "inversiones", "otros": "otros", "internos": "otros", "dif_cambio": "otros"}
NOMBRE_F = {"cobranzas": "Cobranzas de clientes", "valores": "Valores (cheques y cupones acreditados)",
            "proveedores": "Proveedores (transferencias y cheques propios)", "granos": "Granos (corredores y productores)",
            "sueldos": "Sueldos y cargas", "impuestos": "Impuestos", "gastos": "Gastos", "deuda": "Deuda financiera",
            "inversiones": "Inversiones", "otros": "Otros"}
# familias del mayor de bancos (puente histórico de la caja por causa) → grupos comparables con la proyección
GRUPO_HIST = {"CLI": "clientes", "VAL": "clientes", "PRO": "proveedores", "CPR": "proveedores", "SUE": "estructura",
              "FIS": "estructura", "GAS": "estructura", "OTR": "estructura", "VTA": "estructura", "FIN": "deuda", "INV": "inversiones"}
GRUPO_PROY = {"cob_insumos": "clientes", "cob_combustibles": "clientes", "cob_servicios": "clientes", "chq_terceros": "clientes",
              "cob_granos": "clientes", "prov_corteva": "proveedores", "prov_otros": "proveedores", "prov_cheques": "proveedores",
              "gra_pagar": "proveedores", "sueldos": "estructura", "cargas": "estructura", "imp_iva": "estructura",
              "imp_ganancias": "estructura", "imp_iibb_cm": "estructura", "imp_iibb_agente": "estructura", "imp_otros": "estructura",
              "gastos": "estructura", "otros": "estructura", "internos": "estructura", "dif_cambio": "estructura",
              "fin_capital": "deuda", "fin_capital_tasa0": "deuda", "fin_intereses": "deuda", "coberturas_a3": "inversiones",
              "rend_fci": "inversiones", "inversiones": "inversiones"}
NOMBRE_G = {"clientes": "Clientes (transferencias, valores y granos)", "proveedores": "Proveedores (incluye cheques propios y productores)",
            "estructura": "Sueldos, impuestos, gastos y otros", "deuda": "Deuda financiera", "inversiones": "Inversiones"}
# drill-down: fila de la multiescala → conceptos de la caja por causa (documento por documento)
CAUSAL_DE = {"cob_insumos": ("cob_banco", "vta_nueva"), "cob_combustibles": ("cob_banco", "vta_nueva"),
             "cob_servicios": ("cob_banco", "vta_nueva"), "chq_terceros": ("cob_cheque_dep", "cartera_dep", "vta_nueva_chq"),
             "cob_granos": ("granos",), "gra_pagar": ("granos",), "prov_corteva": ("prov_transf", "cpra_nueva"),
             "prov_otros": ("prov_transf", "cpra_nueva"), "prov_cheques": ("prov_cheque", "cpra_nueva_chp", "chp"),
             "sueldos": ("sue",), "cargas": ("sue",), "imp_iva": ("fis",), "imp_ganancias": ("fis",), "imp_iibb_cm": ("fis",),
             "imp_iibb_agente": ("fis",), "imp_otros": ("fis",), "gastos": ("gas",), "otros": ("otr",),
             "fin_capital": ("deuda",), "fin_capital_tasa0": ("deuda",), "fin_intereses": ("deuda",)}
FAM_REAL = {"cob_insumos": ("CLI", "VALT"), "cob_combustibles": ("CLI", "VALT"), "cob_servicios": ("CLI", "VALT"),
            "chq_terceros": ("VALC", "VALR"), "prov_corteva": ("PRO",), "prov_otros": ("PRO",), "prov_cheques": ("CPR",),
            "gra_pagar": ("GP", "PRO"), "cob_granos": ("GC", "CER"), "sueldos": ("SUE",), "cargas": ("SUE", "FIS"),
            "imp_iva": ("FIS",), "imp_ganancias": ("FIS",), "imp_iibb_cm": ("FIS",), "imp_iibb_agente": ("FIS",), "imp_otros": ("FIS",),
            "gastos": ("GAS",), "fin_capital": ("FIN",), "fin_capital_tasa0": ("FIN",), "fin_intereses": ("FIN",),
            "inversiones": ("INV",), "otros": ("OTR",)}

UMBRAL_DESVIO, PISO_DESVIO = 0.15, 50_000.0
RESPONSABLE = {
    "stock": "Gerente de Compras con el jefe de producto de cada unidad",
    "cobro": "Supervisor de Cuentas Corrientes (Créditos y cobranzas) con los comerciales de cada plaza",
    "inversiones": "Responsable de Tesorería",
    "corteva_termino": "Director de Administración y Finanzas con el Gerente de Compras",
    "corteva_tasa": "Director de Administración y Finanzas (negociación con Corteva)",
    "rebate": "Responsable de Tesorería (pago a término de Corteva)",
    "ociosos": "Responsable de Tesorería",
}

_lock = threading.Lock()
_memo: dict = {}


def _d(s) -> dt.date:
    return s if isinstance(s, dt.date) else dt.date.fromisoformat(str(s)[:10])


def _ym(d) -> str:
    return str(d)[:7]


def _ym_mas(ym: str, k: int) -> str:
    y, m = int(ym[:4]), int(ym[5:7]) - 1 + k
    return f"{y + m // 12}-{m % 12 + 1:02d}"


def _m(x) -> str:
    return f"{x / 1e6:,.2f} M".replace(",", "X").replace(".", ",").replace("X", ".")


def _habiles(ym: str, desde: str | None = None) -> list[str]:
    d = dt.date(int(ym[:4]), int(ym[5:7]), 1)
    out = []
    while d.month == int(ym[5:7]):
        if d.weekday() < 5 and (desde is None or d.isoformat() >= desde):
            out.append(d.isoformat())
        d += dt.timedelta(days=1)
    return out


# ------------------------------------------------------------------------------------------ base: caja multiescala
def _base(J: dict) -> dict:
    """Saldo diario (real hasta ayer, proyectado desde hoy) y flujo por fila y día, en USD."""
    from tesoreria import caja_multiescala as M
    ult = J["ultimo_real"]
    dias = M._dias(_d(J["desde"]), _d(J["hasta"]))
    sr = J["saldo_real"]
    flujo = defaultdict(dict)       # fila -> día -> usd (real o proyectado)
    for fd in J["filas_def"]:
        fid = fd["id"]
        r, p = J["real"].get(fid, {}), J["proyectado"].get(fid, {})
        for d in dias:
            v = r.get(d, 0) if d <= ult else (p.get(d, 0) if d in J["base_proyeccion"] else 0)
            if v:
                flujo[fid][d] = v / 100
    saldo, s = {}, (sr.get((_d(J["desde"]) - dt.timedelta(days=1)).isoformat(), J.get("saldo_inicial_ej") or 0)) / 100
    for d in dias:
        if d <= ult:
            s = sr.get(d, s * 100) / 100
        else:
            s += sum(flujo[f].get(d, 0) for f in flujo)
        saldo[d] = s
    return {"dias": dias, "ult": ult, "saldo": saldo, "flujo": flujo, "filas_def": J["filas_def"]}


def _resumen_saldo(saldo: dict, dias: list, desde: str, cmin: float) -> dict:
    ds = [d for d in dias if d > desde]
    dmin = min(ds, key=lambda d: saldo[d])
    meses = []
    for ym in sorted({d[:7] for d in dias}):
        dm = [d for d in dias if d[:7] == ym]
        mm = min(dm, key=lambda d: saldo[d])
        meses.append({"mes": ym, "fin": round(saldo[dm[-1]]), "min": round(saldo[mm]), "fecha_min": mm,
                      "dias_bajo": sum(1 for d in dm if saldo[d] < cmin)})
    prox = _ym_mas(desde[:7], 1) + "-01"
    dp = [d for d in ds if d >= prox]
    dmp = min(dp, key=lambda d: saldo[d]) if dp else dmin
    return {"minimo": round(saldo[dmin]), "fecha_minimo": dmin, "necesidad": round(max(0.0, cmin - saldo[dmin])),
            "desde_mes_proximo": {"desde": prox, "minimo": round(saldo[dmp]), "fecha_minimo": dmp,
                                  "necesidad": round(max(0.0, cmin - saldo[dmp])),
                                  "primer_mes_sobre_minima": next((m["mes"] for m in meses if m["mes"] >= prox[:7] and m["min"] >= cmin
                                                                   and all(z["min"] >= cmin for z in meses if z["mes"] >= m["mes"])), None)},
            "falta_hoy": round(max(0.0, cmin - saldo[desde])),
            "dias_bajo_minimo": sum(1 for d in ds if saldo[d] < cmin), "fin_junio": round(saldo[ds[-1]]), "meses": meses}


# ------------------------------------------------------------------------------------------ deuda desde Clarion
SQL_DEUDA_MES = ("SELECT DATE_FORMAT(i.Fecha,'%Y-%m') mes, SUM(CASE WHEN i.ImporteM2CR>i.ImporteM2DB THEN i.ImporteM2CR-i.ImporteM2DB "
                 "ELSE 0 END) altas, SUM(CASE WHEN i.ImporteM2DB>i.ImporteM2CR THEN i.ImporteM2DB-i.ImporteM2CR ELSE 0 END) pagos "
                 "FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta "
                 "WHERE a.IdStatus IN (2,4) AND a.Tipo<>'0' AND a.Concepto NOT LIKE 'APERTURA%' AND a.Concepto NOT LIKE 'CIERRE%' "
                 "AND i.Fecha>='{desde}' AND p.CodCuenta LIKE '2.1.01.04.001%' GROUP BY 1 ORDER BY 1")
SQL_SUC_RUBRO = ("SELECT c.IdSucursal suc, MAX(TRIM(s.Descripcion)) des, i.Rubro rub, SUM(CASE WHEN c.TipoCbte='NC' THEN -1 ELSE 1 END*"
                 "i.Cantidad*CASE WHEN c.IdMoneda=2 THEN i.ImporteUnitarioM2 ELSE i.ImporteUnitario/NULLIF(i.CotizacionM2,0) END) vta "
                 "FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion LEFT JOIN sucursales s ON s.IdSucursal=c.IdSucursal "
                 "AND s.IdEmpresa=(SELECT MIN(IdEmpresa) FROM sucursales) WHERE c.IDStatus<>0 AND c.TipoCbte IN ('FC','NC') "
                 "AND i.IdArticulo<>0 AND c.Fecha>='{desde}' AND c.Fecha<'{hasta}' GROUP BY 1,3")
RUBRO_U = {1: "fito", 2: "fert", 3: "sem", 4: "var", 5: "comb"}


def _clarion(hoy: dt.date) -> dict:
    import db
    desde = dt.date(hoy.year - 2, hoy.month, 1).isoformat()
    h12 = dt.date(hoy.year - 1, hoy.month, 1).isoformat()
    with db.Sesion() as s:
        mes = s.filas(SQL_DEUDA_MES.replace("{desde}", desde))
        suc = s.filas(SQL_SUC_RUBRO.replace("{desde}", h12).replace("{hasta}", dt.date(hoy.year, hoy.month, 1).isoformat()))
    return {"deuda_mes": [{"mes": x["mes"], "altas": float(x["altas"] or 0), "pagos": float(x["pagos"] or 0)} for x in mes],
            "suc_rubro": [{"suc": int(x["suc"]), "des": str(x["des"] or f"Sucursal {x['suc']}"), "rub": int(x["rub"] or 0),
                           "vta": float(x["vta"] or 0)} for x in suc], "desde_ventas": h12}


def mapeo_sucursales(C: dict) -> list:
    """Sucursal → unidad: participación de cada unidad en lo que vendió la sucursal en los últimos 12 meses cerrados (ERP)."""
    por = defaultdict(lambda: defaultdict(float))
    nom = {}
    for x in C["suc_rubro"]:
        u = RUBRO_U.get(x["rub"])
        if u and x["vta"]:
            por[x["suc"]][u] += x["vta"]
            nom[x["suc"]] = x["des"]
    out = []
    for s, v in por.items():
        t = sum(v.values())
        if t < 20_000:
            continue
        sh = {u: round(v.get(u, 0) / t, 4) for u in ("fito", "fert", "sem", "var", "comb")}
        dom = max(sh, key=sh.get)
        out.append({"suc": s, "sucursal": nom[s] if not nom[s].startswith("[") else f"Sucursal {s}", "ventas_12m": round(t),
                    "participacion": sh, "dominante": dom, "pura": sh[dom] >= 0.9})
    out.sort(key=lambda x: -x["ventas_12m"])
    return out


# ------------------------------------------------------------------------------------------ claves por unidad (ERP)
def claves_unidad(hoy: dt.date) -> dict:
    """Por mes calendario: cómo se reparte entre unidades lo que se cobra y lo que se paga, medido sobre las facturas reales.
    cobro: venta × (1 − parte cobrada en granos), en el mes de factura + días de cobro reales.
    pago: costo, en el mes de factura − días de stock + días de proveedor; Corteva (costo × pct_corteva) aparte."""
    import numpy as np
    import pandas as pd
    x = pd.read_csv(BI, sep=";", low_memory=False, usecols=["f_mov", "rubro_nombre", "venta_usd", "costo_usd", "dias_cobro",
                                                              "dias_stock", "dias_prov", "pct_corteva", "pct_granos"])
    x["u"] = x.rubro_nombre.map(HOJA)
    x = x[x.u.notna()]
    x["f"] = pd.to_datetime(x.f_mov, errors="coerce")
    x = x[x.f >= pd.Timestamp(hoy.year - 3, hoy.month, 1)].copy()
    for c, dflt in (("dias_cobro", None), ("dias_stock", None), ("dias_prov", None)):
        med = x.groupby("u")[c].transform("median")
        x[c] = x[c].fillna(med).fillna(0).clip(lower=0, upper=720)
    x["pct_granos"] = x.pct_granos.fillna(0).clip(0, 1)
    x["pct_corteva"] = x.pct_corteva.fillna(0).clip(0, 1)
    x["m_cobro"] = (x.f + pd.to_timedelta(x.dias_cobro, unit="D")).dt.strftime("%Y-%m")
    x["m_pago"] = (x.f - pd.to_timedelta(x.dias_stock, unit="D") + pd.to_timedelta(x.dias_prov, unit="D")).dt.strftime("%Y-%m")
    x["cob"] = x.venta_usd * (1 - x.pct_granos)
    x["pco"] = x.costo_usd * x.pct_corteva
    x["pot"] = x.costo_usd * (1 - x.pct_corteva)
    cob = x.groupby(["m_cobro", "u"]).cob.sum()
    pco = x.groupby(["m_pago", "u"]).pco.sum()
    pot = x.groupby(["m_pago", "u"]).pot.sum()

    def tabla(s):
        out = defaultdict(dict)
        for (m, u), v in s.items():
            if v > 0:
                out[m][u] = float(v)
        return out
    return {"cobro": tabla(cob), "corteva": tabla(pco), "otros": tabla(pot),
            "nota": "eva_renglones (desab_bi, factura por factura): cobro en la fecha de factura + días de cobro reales, neto de lo "
                    "que se cobra en granos; pago en la fecha de factura − días de stock + días de proveedor, Corteva por separado."}


def _pesos(K: dict, clave: str, ym: str, unidades) -> dict:
    """Pesos del mismo mes del año anterior; si falta, el promedio de los 12 meses anteriores."""
    t = K[clave]
    v = {u: t.get(_ym_mas(ym, -12), {}).get(u, 0.0) for u in unidades}
    if sum(v.values()) <= 0:
        v = {u: sum(t.get(_ym_mas(ym, -k), {}).get(u, 0.0) for k in range(12, 24)) for u in unidades}
    s = sum(v.values()) or 1.0
    return {u: w / s for u, w in v.items()}


def por_unidad(flujo: dict, dias: list, K: dict) -> dict:
    """{unidad: {fila: {mes: usd}}} — abre cada fila de la caja con su clave."""
    out = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
    meses = sorted({d[:7] for d in dias})
    pw = {}
    for ym in meses:
        pw[("ins", ym)] = _pesos(K, "cobro", ym, INSUMOS)
        pw[("val", ym)] = _pesos(K, "cobro", ym, INSUMOS + ("comb",))
        pw[("cor", ym)] = _pesos(K, "corteva", ym, INSUMOS)
        pw[("otr", ym)] = _pesos(K, "otros", ym, INSUMOS + ("comb",))
    regla = {"cob_insumos": "ins", "chq_terceros": "val", "prov_corteva": "cor", "prov_otros": "otr", "prov_cheques": "otr"}
    fijo = {"cob_combustibles": "comb", "cob_servicios": "serv", "cob_granos": "gra", "gra_pagar": "gra"}
    for fid, dd in flujo.items():
        mes = defaultdict(float)
        for d, v in dd.items():
            mes[d[:7]] += v
        for ym, v in mes.items():
            if fid in regla:
                for u, w in pw[(regla[fid], ym)].items():
                    out[u][fid][ym] += v * w
            else:
                out[fijo.get(fid, "central")][fid][ym] += v
    return out, {f"{k[0]}|{k[1]}": {u: round(w, 4) for u, w in v.items()} for k, v in pw.items()}


# ------------------------------------------------------------------------------------------ validación de los reparos
def validar(J: dict, B: dict, C: dict, causal: dict, hoy: str, cmin: float) -> tuple[list, dict]:
    deuda = J.get("deuda") or {}
    inst = deuda.get("instrumentos") or []
    stock = (deuda.get("control") or {}).get("saldo_mayor_usd") or sum(x["usd"] for x in inst)
    en_h = [x for x in inst if hoy < x["vto"] <= J["hasta"]]
    fuera = [x for x in inst if x["vto"] > J["hasta"]]
    cap_h = sum(x["usd"] for x in en_h)
    hist = C["deuda_mes"]
    ym_hoy = hoy[:7]
    u12 = [x for x in hist if _ym_mas(ym_hoy, -12) <= x["mes"] < ym_hoy]
    alt12, pag12 = sum(x["altas"] for x in u12), sum(x["pagos"] for x in u12)
    alt24, pag24 = sum(x["altas"] for x in hist if x["mes"] < ym_hoy), sum(x["pagos"] for x in hist if x["mes"] < ym_hoy)
    ratio12 = alt12 / pag12 if pag12 else 0.0
    ratio24 = alt24 / pag24 if pag24 else 0.0
    # renovables: préstamos bancarios con tasa (no el tasa 0 ni el pagaré comercial) que vencen dentro del horizonte
    renov = [x for x in en_h if x["instrumento"] == "PRESTAMO" and x["tasa"] > 0]
    r_usd = sum(x["usd"] for x in renov) * min(1.0, ratio12)
    v1 = {"id": "deuda", "reparo": "La deuda sale de un cronograma de 5,48 M sin renovaciones; si todo vence antes de junio explica 5,48 de los 6,19 M.",
          "prueba": (f"Saldo de préstamos en el mayor de Clarion {_m(stock)}, {len(inst)} instrumentos. Vencen antes del "
                     f"30/06/2027 {_m(cap_h)} de capital ({', '.join(x['acreedor'] + ' ' + _m(x['usd']) + ' el ' + x['vto'][8:] + '/' + x['vto'][5:7] for x in en_h)}); "
                     f"después {_m(sum(x['usd'] for x in fuera))} ({', '.join(x['acreedor'] + ' ' + _m(x['usd']) for x in fuera)}). "
                     f"En los últimos 12 meses entraron {_m(alt12)} de préstamos nuevos y se pagaron {_m(pag12)}: se renovó el "
                     f"{ratio12:.0%} de lo que venció (24 meses: {ratio24:.0%})."),
          "veredicto": "Parcial", "efecto": round(r_usd),
          "lectura": (f"La proyección no cancela los 5,48 M: cancela {_m(cap_h)} antes de junio. Pero sí los cancela sin renovar, y "
                      f"DESAB renovó todo lo que le venció en el último año. Corregido: se renuevan los préstamos bancarios con tasa "
                      f"({_m(sum(x['usd'] for x in renov))}); el tasa 0 y el pagaré comercial se pagan. Renovar no es deuda nueva: "
                      "la deuda queda en el mismo nivel de hoy."),
          "renovables": [{"acreedor": x["acreedor"], "usd": round(x["usd"]), "vto": x["vto"], "tasa": x["tasa"]} for x in renov]}
    # 2. proveedores: tendencia 1,987 y contraste con el mismo período del año anterior
    cpra = next((f for f in causal.get("filas", []) if f["id"] == "cpra_nueva"), None)
    metodo = ""
    if cpra:
        for h in cpra.get("hijos") or []:
            for hh in h.get("hijos") or []:
                if hh.get("porque"):
                    metodo = hh["porque"].split(" Menos lo que")[0]
                    break
            if metodo:
                break
    tend = (causal.get("cumplimiento") or {}).get("tendencia_caja") or {}
    v2 = {"id": "proveedores", "reparo": "La tendencia de pagos a proveedores (1,987) casi duplica la de cobro (1,038) y no está claro cómo entra.",
          "prueba": (f"Tendencias informadas por la caja por causa: clientes {tend.get('clientes')}, proveedores {tend.get('proveedores')} "
                     "(últimos 3 meses contra los mismos del año anterior). Las compras nuevas no las usan: salen de «" + metodo[:260] + "…»."),
          "veredicto": "No cambia la cifra", "efecto": 0,
          "lectura": "La 1,987 es un dato informativo: no multiplica ningún pago. Lo que pesa es el nivel de 12 meses por el perfil "
                     "estacional, y el contraste con el mismo período del año anterior (abajo) muestra que los pagos proyectados a "
                     "proveedores son del mismo orden que los reales de dic-25 a jun-26."}
    ab = causal.get("abiertos") or {}
    v3 = {"id": "no_se_cobra", "reparo": "5,73 M de clientes «no se cobra» y 1,89 M de crédito sin aplicar tienen que quedar fuera del cobro.",
          "prueba": (f"Clientes abiertos {_m(ab.get('clientes_usd', 0))}: «no se cobra en 18 meses» {_m(ab.get('clientes_no_se_cobra_usd', 0))} "
                     f"y crédito sin aplicar {_m(ab.get('clientes_credito_sin_aplicar_usd', 0))}. En la caja por causa cada factura se cobra "
                     "con su curva real y la parte que nunca se cobra no se proyecta (_cond); el crédito sin aplicar se netea por "
                     "cliente antes de proyectar (_neto_fifo)."),
          "veredicto": "Ya estaba bien", "efecto": 0,
          "lectura": "Ya quedan afuera: no inflan el cobro. Lo que sí queda a revisar es el saldo de clientes en sí (gestión de "
                     "incobrables), que no es caja de este semestre."}
    mn = causal.get("minimo") or {}
    nec_c = cmin - (mn.get("usd") or 0)
    v4 = {"id": "fotos", "reparo": "La necesidad cambió de 8,16 a 9,14 M entre dos fotos de la misma semana.",
          "prueba": (f"La caja por causa llega hasta el {causal.get('hasta')} (182 días) y da su mínimo el {mn.get('fecha')}: "
                     f"{_m(mn.get('usd') or 0)} → necesidad {_m(nec_c)}. La multiescala llega al 30/06/2027 y da el mínimo el "
                     f"{B['res']['fecha_minimo']}: {_m(B['res']['minimo'])} → {_m(B['res']['necesidad'])}."),
          "veredicto": "Es el horizonte, no los datos", "efecto": 0,
          "lectura": "No cambió la foto: una mira hasta fines de mayo y la otra hasta fin de junio, y junio agrega pagos. Para decidir "
                     "vale la de junio (cierra el ejercicio)."}
    sp0 = B["saldo"][B["ult"]]
    si = causal.get("saldo_inicial") or {}
    v5 = {"id": "fuente", "reparo": "¿De dónde sale el −6,19 M que leyó el CFO como «caja multiescala»?",
          "prueba": (f"La herramienta posicion_caja del CFO toma el mínimo de la caja por causa guardado dentro de la multiescala "
                     f"(causal.minimo = {_m((J.get('causal') or {}).get('minimo', {}).get('usd') or 0)}), que parte sólo de los bancos de la foto "
                     f"({_m(si.get('usado') or 0)}; caja {_m(si.get('caja') or 0)} e inversiones {_m(si.get('inversiones') or 0)} quedan afuera). "
                     f"El saldo validado de la multiescala (caja + bancos, real de Clarion hasta el {B['ult'][8:]}/{B['ult'][5:7]}) arranca en {_m(sp0)} "
                     f"y da el mínimo el {B['res']['fecha_minimo'][8:]}/{B['res']['fecha_minimo'][5:7]}: {_m(B['res']['minimo'])}."),
          "veredicto": "Corrige 0,86 M", "efecto": round(B["res"]["minimo"] - ((J.get("causal") or {}).get("minimo", {}).get("usd") or 0)),
          "lectura": "El 9,14 mezcla dos saldos: el mínimo de un motor que mira sólo bancos con la etiqueta de la caja validada. Con el "
                     "saldo validado la necesidad sin hacer nada es " + _m(B["res"]["necesidad"]) + ". Corregido en la herramienta del CFO."}
    return [v5, v1, v2, v3, v4], {"stock": round(stock), "en_horizonte": round(cap_h), "fuera": round(sum(x["usd"] for x in fuera)),
                              "instrumentos": inst, "renovables": v1["renovables"], "ratio12": round(ratio12, 3),
                              "ratio24": round(ratio24, 3), "altas12": round(alt12), "pagos12": round(pag12),
                              "historia": [{**x, "altas": round(x["altas"]), "pagos": round(x["pagos"])} for x in hist],
                              "control": deuda.get("control")}


def _anio_anterior(B: dict, causal: dict, hoy: str) -> dict:
    """Proyección de dic a jun por grupo contra lo real de los mismos meses del año anterior (mayor de bancos)."""
    M = (causal.get("puente_hist") or {}).get("meses") or {}
    meses = [m for m in sorted({d[:7] for d in B["dias"]}) if m > hoy[:7]]
    proy = defaultdict(lambda: defaultdict(float))
    for fid, dd in B["flujo"].items():
        g = GRUPO_PROY.get(fid, "estructura")
        for d, v in dd.items():
            if d[:7] in meses:
                proy[g][d[:7]] += v
    real = defaultdict(lambda: defaultdict(float))
    for m in meses:
        for fam, v in (M.get(_ym_mas(m, -12)) or {}).items():
            real[GRUPO_HIST.get(fam, "estructura")][m] += v
    filas = []
    for g in NOMBRE_G:
        filas.append({"grupo": g, "nombre": NOMBRE_G[g], "proy": {m: round(proy[g][m]) for m in meses},
                      "real_aa": {m: round(real[g][m]) for m in meses},
                      "proy_total": round(sum(proy[g].values())), "real_aa_total": round(sum(real[g].values()))})
    aj = [m for m in meses if m[5:7] in ("04", "05", "06")]
    op = lambda src, ms: sum(src[g][m] for g in ("clientes", "proveedores", "estructura") for m in ms)
    return {"meses": meses, "filas": filas,
            "abr_jun": {"proy_neto": round(sum(proy[g][m] for g in proy for m in aj)), "real_aa_neto": round(sum(real[g][m] for g in real for m in aj)),
                        "proy_operativo": round(op(proy, aj)), "real_aa_operativo": round(op(real, aj)),
                        "real_aa_deuda": round(sum(real["deuda"][m] for m in aj)), "real_aa_inversiones": round(sum(real["inversiones"][m] for m in aj)),
                        "proy_deuda": round(sum(proy["deuda"][m] for m in aj))},
            "nota": "Lo real del año anterior es el mayor de las cuentas de bancos por familia de la contrapartida (caja por causa, "
                    "puente histórico). Operativo = clientes + proveedores + estructura (sin deuda ni inversiones)."}


# ------------------------------------------------------------------------------------------ plan sin financiamiento nuevo
def _plan(B: dict, J: dict, hoy: str, AV: dict, causal: dict, tasas: dict) -> dict:
    U = AV.get("unidades") or {}
    meses = [m for m in sorted({d[:7] for d in B["dias"]}) if m > hoy[:7]]
    pal = []

    def dias_rampa(montos: dict) -> dict:
        out = defaultdict(float)
        for ym, v in montos.items():
            hs = _habiles(ym)
            for d in hs:
                out[d] += v / len(hs)
        return out
    try:                                        # 01/12/2026: respaldo = WACC devengado oficial del último ejercicio (fuente única), no una tasa escrita a mano
        _w0 = float(json.loads((RAIZ / "rentabilidad" / "roic_descompuesto.json").read_text(encoding="utf-8"))[-1]["wacc"])
    except Exception:  # noqa: BLE001
        _w0 = None
    wacc = float(AV.get("eva", {}).get("wacc") or _w0) if isinstance(AV.get("eva"), dict) else _w0
    for u in ("fito", "fert", "sem", "var", "comb"):
        x = U.get(u) or {}
        for p in x.get("palancas") or []:
            if p.get("grupo") == "stock" and p.get("caja"):
                total = float(p["caja"]) * 1e6
                a_junio = total * 2 / 3          # la compra de campaña se condiciona antes del 28/02; se paga en abr–jun
                mm = {"2027-04": a_junio * 0.30, "2027-05": a_junio * 0.35, "2027-06": a_junio * 0.35}
                pal.append({"id": f"stock_{u}", "tipo": "stock", "unidad": u, "nombre": f"{NOMBRE_U[u]}: stock al cuartil favorable",
                            "accion": p["t"] + ". Condicionar la compra de la campaña 26/27 antes del 28/02/2027.",
                            "responsable": RESPONSABLE["stock"], "fecha": "Compra condicionada antes del 28/02/2027; la caja llega en abr–jun",
                            "caja_anual": round(total), "caja_mes": mm, "eva": round(float(p["eva"]) * 1e6), "evidencia": p.get("evidencia"),
                            "supuesto": "2/3 del capital liberado cae antes de junio, en menos pagos de abril a junio (30/35/35 %): las "
                                        "compras que no se hacen en dic–feb se habrían pagado al vencer los planes."})
            if p.get("grupo") == "cobro" and p.get("caja"):
                total = float(p["caja"]) * 1e6
                n = len(meses)
                mm = {m: total / n for m in meses}
                pal.append({"id": f"cobro_{u}", "tipo": "cobro", "unidad": u, "nombre": f"{NOMBRE_U[u]}: cobro a la mediana en los clientes que destruyen valor",
                            "accion": p["t"] + f" ({p.get('evidencia')})", "responsable": RESPONSABLE["cobro"],
                            "fecha": "Desde el 01/12/2026, meta cumplida al 30/06/2027", "caja_anual": round(total), "caja_mes": mm,
                            "eva": round(float(p["eva"]) * 1e6), "evidencia": p.get("evidencia"),
                            "supuesto": "Rampa pareja de diciembre a junio: el capital liberado entra en partes iguales cada mes."})
    inv = float((causal.get("saldo_inicial") or {}).get("inversiones") or 0)
    # 29/11/2026 (posición oficial): desde el 23/11 la multiescala ya cuenta los FCI y comitentes en el disponible; rescatarlos es un
    # movimiento interno y sumarlos como palanca los contaba dos veces. Sólo vuelve si la multiescala deja de incluirlos.
    try:
        from tesoreria import caja_multiescala as _M
        if any(c.startswith("1.1.01.02.003") for c in _M.CUENTAS_FCI):
            inv = 0.0
    except Exception:  # noqa: BLE001
        pass
    if inv:
        pal.append({"id": "inversiones", "tipo": "liquidez", "unidad": "central", "nombre": "Rescatar las inversiones (comitentes y colocaciones)",
                    "accion": "Rescatar en diciembre lo invertido y dejarlo en el banco; volver a colocar sólo el excedente sobre la caja mínima.",
                    "responsable": RESPONSABLE["inversiones"], "fecha": "01/12/2026 (24/48 h)", "caja_anual": round(inv),
                    "caja_mes": {meses[0]: inv}, "eva": 0, "evidencia": "Inversiones de la foto de Tesorería (caja por causa, saldo inicial).",
                    "supuesto": "Es liquidez que ya existe fuera del banco: no crea valor, evita tomar deuda."})
    pun = (causal.get("cumplimiento") or {}).get("pagos_puntuales") or {}
    pun12 = sum(v for k, v in pun.items() if _ym_mas(hoy[:7], -12) <= k < hoy[:7])
    hist = (causal.get("puente_hist") or {}).get("meses") or {}
    prv = {m: -sum((hist.get(m) or {}).get(f, 0) for f in ("PRO", "CPR")) for m in hist}
    nivel = sum(prv.get(_ym_mas(hoy[:7], -k), 0) for k in range(1, 13)) or 1.0
    peso = sum(prv.get(_ym_mas(m, -12), 0) for m in meses) / nivel
    cort = pun12 * peso
    mm = {m: cort * prv.get(_ym_mas(m, -12), 0) / (sum(prv.get(_ym_mas(z, -12), 0) for z in meses) or 1) for m in meses}
    pal.append({"id": "corteva_termino", "tipo": "proveedores", "unidad": "fito", "nombre": "Corteva y grandes proveedores: pagar al vencimiento, ni antes ni después",
                "accion": "Usar al máximo los planes Corteva a tasa 0 (18,04 M) sin adelantar pagos ni alargar plazos. La proyección "
                          f"repite los pagos puntuales del último año ({_m(pun12)}, el mayor Corteva 2,13 M en oct-26) porque están en el nivel de 12 meses.",
                "responsable": RESPONSABLE["corteva_termino"], "fecha": "Desde el 01/12/2026: ningún pago antes del vencimiento sin aprobación del Director AyF",
                "caja_anual": round(pun12), "caja_mes": mm, "eva": round(cort * wacc * 0.5),
                "evidencia": f"Pagos puntuales detectados por la caja por causa en 12 meses: {_m(pun12)}; peso de dic–jun en el nivel de 12 meses {peso:.0%}.",
                "supuesto": "Lo que no se adelanta queda en caja hasta el vencimiento; si el vencimiento cae antes de junio, esta palanca se achica. "
                            "No entra en la captura: falta confirmar con Compras que los pagos puntuales del último año fueron adelantos.",
                "en_plan": False})
    tasa_c = 14.67e6 * 0.01
    pal.append({"id": "corteva_tasa", "tipo": "proveedores", "unidad": "fito", "nombre": "Corteva: un punto menos de tasa en los planes al 11,13 %",
                "accion": "Pedir a Corteva bajar la tasa de los planes al 11,13 % (14,67 M) un punto, sin pagar antes ni alargar plazos.",
                "responsable": RESPONSABLE["corteva_tasa"], "fecha": "Negociación en diciembre de 2026",
                "caja_anual": round(tasa_c), "caja_mes": {m: tasa_c / 12 for m in meses}, "eva": round(tasa_c * 0.65),
                "evidencia": "Planes Corteva medidos en el ERP (negociación del 26/10/2026).", "supuesto": "1 pp sobre 14,67 M = 0,15 M por año."})
    reb = 313_000.0
    pal.append({"id": "rebate", "tipo": "proveedores", "unidad": "fito", "nombre": "Pagar a Corteva en término: no perder el rebate de 2,33 %",
                "accion": "Pagar cada factura de Corteva en término: en 12 meses se perdieron 313 mil USD de rebates por pagar tarde.",
                "responsable": RESPONSABLE["rebate"], "fecha": "Desde el 01/12/2026", "caja_anual": round(reb),
                "caja_mes": {m: reb / 12 for m in meses}, "eva": round(reb * 0.65),
                "evidencia": "#/pagos-proveedores (27/11/2026): −313 mil USD de rebates Corteva por pagar tarde en 12 meses.",
                "supuesto": "El rebate llega como nota de crédito: baja los pagos del mes siguiente."})
    pal_dia = []
    for p in pal:
        if p["tipo"] == "liquidez":
            d0 = _habiles(meses[0])[0]
            dd = {d0: p["caja_mes"][meses[0]]}
        elif p["tipo"] == "stock":
            dd = dias_rampa(p["caja_mes"])
        else:
            dd = dias_rampa(p["caja_mes"])
        # acumulado: la caja liberada se queda (capital que no vuelve a inmovilizarse)
        p["caja_a_junio"] = round(sum(p["caja_mes"].values()))
        p["caja_mes"] = {m: round(v) for m, v in p["caja_mes"].items()}
        p.setdefault("en_plan", True)
        p["fijo"] = p["tipo"] == "liquidez"         # el rescate de inversiones no depende de la ejecución: entra entero
        pal_dia.append((p, dd))
    return {"palancas": pal, "_dias": pal_dia, "meses": meses}


def _aplicar(saldo: dict, dias: list, ult: str, deltas: list, pct: float = 1.0) -> dict:
    """deltas: [{día: usd}] o [({día: usd}, fijo)]; lo fijo entra entero, lo demás × pct."""
    out, acum = {}, 0.0
    flujo = defaultdict(float)
    for x in deltas:
        dd, fijo = (x if isinstance(x, tuple) else (x, False))
        for d, v in dd.items():
            flujo[d] += v * (1.0 if fijo else pct)
    for d in dias:
        if d > ult:
            acum += flujo.get(d, 0.0)
        out[d] = saldo[d] + acum
    return out


def calcular() -> dict:
    from tesoreria import caja_multiescala as M, caja_causal as CC, servicio as S
    t0 = time.time()
    J = M.leer()
    cmin = J["caja_minima_cent"] / 100
    B = _base(J)
    hoy = B["ult"]
    B["res"] = _resumen_saldo(B["saldo"], B["dias"], hoy, cmin)
    causal = CC.calcular_memo()
    C = _clarion(_d(J["foto"]))
    vals, deuda = validar(J, B, C, causal, hoy, cmin)
    # ------------------------------------------------ proyección corregida
    ren = defaultdict(float)
    # parte renovada: tabla única de parámetros de caja (pentagono/parametros_caja.py, 29/11/2026), igual en todas las pantallas
    try:
        from pentagono import parametros_caja as PC
        p_ren = float(PC.leer_calibracion().get("parte") or PC.RENOVACION["prestamo_con_tasa"]["parte"])
    except Exception:  # noqa: BLE001
        p_ren = min(1.0, deuda["ratio12"])
    for x in deuda["renovables"]:
        ren[x["vto"]] += x["usd"] * p_ren
    corr_saldo = _aplicar(B["saldo"], B["dias"], hoy, [ren])
    corr = _resumen_saldo(corr_saldo, B["dias"], hoy, cmin)
    cambios = [{"id": "deuda_renovada", "texto": f"Renovar los préstamos bancarios con tasa que vencen antes de junio, como se hizo en "
                f"los últimos 24 meses préstamo por préstamo ({p_ren:.0%}, parámetros de caja; altas ÷ cancelaciones de 12 meses {deuda['ratio12']:.0%})", "usd": round(sum(ren.values())),
                "por_mes": {m: round(sum(v for d, v in ren.items() if d[:7] == m)) for m in sorted({d[:7] for d in ren})}}]
    # ------------------------------------------------ por unidad
    try:
        K = claves_unidad(_d(hoy))
    except Exception as e:  # noqa: BLE001
        K = {"cobro": {}, "corteva": {}, "otros": {}, "nota": f"Sin eva_renglones: {e}"}
    PU, pesos = por_unidad(B["flujo"], B["dias"], K)
    meses_all = sorted({d[:7] for d in B["dias"]})
    unidades = []
    for u in UNIDADES:
        filas = PU.get(u, {})
        mes = {m: round(sum(filas[f].get(m, 0) for f in filas)) for m in meses_all}
        proy = [m for m in meses_all if m > hoy[:7]]
        unidades.append({"unidad": u, "nombre": NOMBRE_U[u], "mes": mes,
                         "filas": {f: {m: round(v) for m, v in dd.items()} for f, dd in filas.items()},
                         "real_ej27": round(sum(mes[m] for m in meses_all if m <= hoy[:7])),
                         "proy_a_junio": round(sum(mes[m] for m in proy)),
                         "acum": {m: round(sum(mes[z] for z in proy if z <= m)) for m in proy}})
    # mismo período del año anterior por unidad: lo real del mayor (clientes y proveedores) con las claves de ese año
    hist = (causal.get("puente_hist") or {}).get("meses") or {}
    aa = defaultdict(lambda: defaultdict(float))
    for m in [z for z in meses_all if z > hoy[:7]]:
        ly = _ym_mas(m, -12)
        h = hist.get(ly) or {}
        cli = (h.get("CLI") or 0) + (h.get("VAL") or 0)
        prv = (h.get("PRO") or 0) + (h.get("CPR") or 0)
        for u, w in _pesos(K, "cobro", ly, INSUMOS + ("comb",)).items():
            aa[u][m] += cli * w
        for u, w in _pesos(K, "otros", ly, INSUMOS + ("comb",)).items():
            aa[u][m] += prv * w
        aa["central"][m] += sum(v for f, v in h.items() if f not in ("CLI", "VAL", "PRO", "CPR"))
    for x in unidades:
        x["aa_mismo_periodo"] = round(sum(aa[x["unidad"]].values())) if x["unidad"] in aa else None
    # ------------------------------------------------ plan
    AV = json.loads(AGREGAR.read_text(encoding="utf-8")) if AGREGAR.exists() else {}
    tasas = (S.parametros() or {}).get("_tasas_fuente") or {}
    P = _plan(B, J, hoy, AV, causal, tasas)
    deltas = [(dd, p["fijo"]) for p, dd in P.pop("_dias") if p["en_plan"]]
    escen = {}
    for pct in (0.0, 0.5, 0.75, 1.0):
        dl = deltas if pct > 0 else []          # sin plan: ninguna palanca, tampoco el rescate de inversiones
        s_b = _aplicar(B["saldo"], B["dias"], hoy, dl, pct)
        s_c = _aplicar(corr_saldo, B["dias"], hoy, dl, pct)
        rb, rc = _resumen_saldo(s_b, B["dias"], hoy, cmin), _resumen_saldo(s_c, B["dias"], hoy, cmin)
        escen[str(int(pct * 100))] = {"sin_renovar": rb, "renovando": rc}
    tope = 8_100_000.0
    tna_desc = float((tasas.get("adelantos") or {}).get("tna") or 0.2569)
    tna_doc = float((tasas.get("documentos") or {}).get("tna") or 0.309)
    tna_usd = float((tasas.get("plazo_fijo_usd_pj") or {}).get("tna") or 0.0091)

    def costo(s):          # costo de cubrir lo que falta contra la caja mínima con descubierto, día por día
        return round(sum(max(0.0, cmin - s[d]) for d in B["dias"] if d > hoy) * tna_desc / 365)
    for k, e in escen.items():
        pct = int(k) / 100
        dl = deltas if pct > 0 else []
        e["sin_renovar"]["costo_descubierto"] = costo(_aplicar(B["saldo"], B["dias"], hoy, dl, pct))
        e["renovando"]["costo_descubierto"] = costo(_aplicar(corr_saldo, B["dias"], hoy, dl, pct))
    # serie diaria (semanal) para los gráficos
    serie = []
    sb100 = _aplicar(corr_saldo, B["dias"], hoy, deltas, 1.0)
    sb50 = _aplicar(corr_saldo, B["dias"], hoy, deltas, 0.5)
    sb75 = _aplicar(corr_saldo, B["dias"], hoy, deltas, 0.75)
    for i, d in enumerate(B["dias"]):
        if d[8:] in ("01", "08", "15", "22") or d == B["dias"][-1] or d in (B["res"]["fecha_minimo"], corr["fecha_minimo"]):
            serie.append({"d": d, "real": d <= hoy, "base": round(B["saldo"][d]), "corregida": round(corr_saldo[d]),
                          "plan50": round(sb50[d]), "plan75": round(sb75[d]), "plan100": round(sb100[d])})
    plan_mes = {}
    for p in [z for z in P["palancas"] if z["en_plan"]]:
        for m, v in p["caja_mes"].items():
            plan_mes[m] = plan_mes.get(m, 0) + v
    out = {
        "generado": dt.datetime.now().isoformat(timespec="seconds"), "segundos": None, "foto": J["foto"], "ultimo_real": hoy,
        "tc": J["tc_foto"], "caja_minima": cmin, "tope_nivel2": tope,
        "tasas": {"descubierto": tna_desc, "documentos": tna_doc, "plazo_fijo_usd": tna_usd,
                  "fuente": "Tesorería › Parámetros (BCRA): adelantos en cuenta, documentos y plazo fijo USD PJ"},
        "base": B["res"], "validacion": vals, "deuda": deuda, "corregida": {**corr, "cambios": cambios},
        "anio_anterior": _anio_anterior(B, causal, hoy),
        "unidades": unidades, "pesos": pesos, "claves_nota": K.get("nota"),
        "mapeo_sucursales": mapeo_sucursales(C), "mapeo_desde": C["desde_ventas"],
        "plan": {"palancas": P["palancas"], "meses": P["meses"], "escenarios": escen, "por_mes": {m: round(v) for m, v in plan_mes.items()},
                 "anual_stock_cobro": round(sum(p["caja_anual"] for p in P["palancas"] if p["tipo"] in ("stock", "cobro"))),
                 "a_junio_total": round(sum(p["caja_a_junio"] for p in P["palancas"] if p["en_plan"])),
                 "a_confirmar": round(sum(p["caja_a_junio"] for p in P["palancas"] if not p["en_plan"]))},
        "serie": serie,
        "filas_def": [{"id": f["id"], "grupo": f["grupo"], "nombre": f["nombre"]} for f in J["filas_def"]],
    }
    out["seguimiento"] = seguimiento(J, K)
    out["resumen"] = _resumen(out)
    out["segundos"] = round(time.time() - t0, 1)
    SALIDA.write_text(json.dumps(out, ensure_ascii=False, default=str), encoding="utf-8")
    return out


# ------------------------------------------------------------------------------------------ seguimiento real contra estimado
def seguimiento(J: dict, K: dict | None = None) -> dict:
    """Cada proyección congelada contra lo real de los días que ya pasaron. La de referencia es la última de un viernes."""
    from tesoreria import caja_multiescala as M
    ult = J["ultimo_real"]
    congs = [c for c in M._congeladas() if c["foto"] < ult]
    out = []
    for c in congs:
        dias = [d for d in M._dias(_d(c["foto"]) + dt.timedelta(days=1), _d(ult))]
        if not dias:
            continue
        fam_e, fam_r = defaultdict(float), defaultdict(float)
        fila_e, fila_r = defaultdict(lambda: defaultdict(float)), defaultdict(lambda: defaultdict(float))
        sem = defaultdict(lambda: {"est": 0.0, "real": 0.0})
        for fid, dd in c["filas"].items():
            for d, v in dd.items():
                if d in dias:
                    fam_e[FAMILIA.get(fid, "otros")] += v / 100
                    fila_e[fid][d[:7]] += v / 100
                    w = (_d(d) - dt.timedelta(days=_d(d).weekday())).isoformat()
                    sem[w]["est"] += v / 100
        for fid, dd in J["real"].items():
            for d, v in dd.items():
                if d in dias:
                    fam_r[FAMILIA.get(fid, "otros")] += v / 100
                    fila_r[fid][d[:7]] += v / 100
                    w = (_d(d) - dt.timedelta(days=_d(d).weekday())).isoformat()
                    sem[w]["real"] += v / 100
        fams = []
        for f in NOMBRE_F:
            e, r = fam_e.get(f, 0.0), fam_r.get(f, 0.0)
            dv = r - e
            rel = abs(dv) / abs(e) if abs(e) > 1 else (1.0 if abs(r) > 1 else 0.0)
            fams.append({"familia": f, "nombre": NOMBRE_F[f], "est": round(e), "real": round(r), "desvio": round(dv),
                         "desvio_pct": round(rel, 3) if abs(e) > 1 else None,
                         "revisar": abs(dv) > PISO_DESVIO and rel > UMBRAL_DESVIO})
        # por unidad: misma clave en lo estimado y en lo real (la diferencia es de monto, no de reparto)
        uni = []
        if K:
            ue, _ = por_unidad({f: {f"{m}-15": v for m, v in dd.items()} for f, dd in fila_e.items()}, [f"{m}-15" for m in {m for dd in fila_e.values() for m in dd}], K)
            ur, _ = por_unidad({f: {f"{m}-15": v for m, v in dd.items()} for f, dd in fila_r.items()}, [f"{m}-15" for m in {m for dd in fila_r.values() for m in dd}], K)
            for u in UNIDADES:
                e = sum(sum(x.values()) for x in ue.get(u, {}).values())
                r = sum(sum(x.values()) for x in ur.get(u, {}).values())
                rel = abs(r - e) / abs(e) if abs(e) > 1 else None
                uni.append({"unidad": u, "nombre": NOMBRE_U[u], "est": round(e), "real": round(r), "desvio": round(r - e),
                            "desvio_pct": round(rel, 3) if rel is not None else None,
                            "revisar": abs(r - e) > PISO_DESVIO and (rel or 0) > UMBRAL_DESVIO})
        te, tr = sum(fam_e.values()), sum(fam_r.values())
        out.append({"foto": c["foto"], "viernes": _d(c["foto"]).weekday() == 4, "hecha": c.get("hecha"), "origen": c.get("origen"),
                    "deuda": c.get("deuda"), "desde": dias[0], "hasta": dias[-1], "n_dias": len(dias),
                    "neto_est": round(te), "neto_real": round(tr), "desvio": round(tr - te), "familias": fams, "unidades": uni,
                    "semanas": [{"semana": w, "est": round(v["est"]), "real": round(v["real"])} for w, v in sorted(sem.items())],
                    "a_revisar": [f["nombre"] for f in fams if f["revisar"]]})
    ref = next((x for x in reversed(out) if x["viernes"]), out[-1] if out else None)
    viernes = [c["foto"] for c in M._congeladas() if _d(c["foto"]).weekday() == 4]
    return {"comparaciones": out, "referencia": ref["foto"] if ref else None, "congeladas_viernes": viernes,
            "regla": f"Cada viernes queda congelada la proyección de esa foto (la caja multiescala guarda una por foto). Se compara "
                     f"contra lo real de los mismos días, por familia y por unidad. Desvío mayor al {UMBRAL_DESVIO:.0%} y a "
                     f"{PISO_DESVIO / 1e3:.0f} mil USD → revisión."}


def _resumen(o: dict) -> dict:
    b, c = o["base"], o["corregida"]
    e = o["plan"]["escenarios"]
    nec_b, nec_c = b["necesidad"], c["necesidad"]
    t = []
    t.append(f"La necesidad de 9,14 M no se sostiene tal cual. Con la proyección validada y sin hacer nada, el peor día es el "
             f"{b['fecha_minimo'][8:]}/{b['fecha_minimo'][5:7]}/{b['fecha_minimo'][:4]} con {_m(b['minimo'])}: faltan {_m(nec_b)} "
             f"para la caja mínima de {_m(o['caja_minima'])}.")
    t.append(f"Corregida (renovando los préstamos bancarios que vencen, como DESAB hizo en el último año), el peor día queda en "
             f"{_m(c['minimo'])} y faltan {_m(nec_c)}. Esa es la cifra para decidir: no es deuda nueva, es mantener la de hoy.")
    t.append(f"Hoy la caja ya está {_m(c['falta_hoy'])} debajo de la mínima: eso no lo arregla ninguna palanca en diciembre.")
    for k in ("50", "75", "100"):
        x = e[k]["renovando"]
        y = x["desde_mes_proximo"]
        t.append(f"Con el plan al {k} % (renovando): desde diciembre el peor día es el {y['fecha_minimo'][8:]}/{y['fecha_minimo'][5:7]} con "
                 f"{_m(y['minimo'])}; {'faltan ' + _m(y['necesidad']) if y['necesidad'] > 0 else 'no falta nada'}"
                 f"{'' if not y['primer_mes_sobre_minima'] else ', y desde ' + y['primer_mes_sobre_minima'] + ' la caja queda siempre sobre la mínima'}. "
                 f"Costo de cubrir los días debajo con descubierto: {_m(x['costo_descubierto'])}.")
    sobra_tope = c["necesidad"] - o["tope_nivel2"]
    return {"texto": t, "necesidad_base": nec_b, "necesidad_corregida": nec_c,
            "supera_tope": sobra_tope > 0, "exceso_sobre_tope": round(max(0.0, sobra_tope))}


def leer(forzar: bool = False) -> dict:
    """Lo guardado si es de la misma foto de la multiescala; si no, recalcula (30–60 s)."""
    from tesoreria import caja_multiescala as M
    with _lock:
        firma = M.SALIDA.stat().st_mtime if M.SALIDA.exists() else None
        if not forzar and _memo.get("firma") == firma and _memo.get("J"):
            return _memo["J"]
        if not forzar and SALIDA.exists():
            o = json.loads(SALIDA.read_text(encoding="utf-8"))
            if o.get("foto") == M.leer().get("foto") and o.get("generado", "") >= dt.datetime.fromtimestamp(firma or 0).isoformat(timespec="seconds"):
                _memo.update(firma=firma, J=o)
                return o
        o = calcular()
        _memo.update(firma=firma, J=o)
        return o


# ------------------------------------------------------------------------------------------ drill-down hasta el comprobante
def detalle(fila: str, mes: str, unidad: str | None = None) -> dict:
    from tesoreria import caja_causal as CC, servicio as S
    o = leer()
    fila = str(fila or "")
    mes = str(mes or "")[:7]
    w = 1.0
    if unidad:
        regla = {"cob_insumos": "ins", "chq_terceros": "val", "prov_corteva": "cor", "prov_otros": "otr", "prov_cheques": "otr"}.get(fila)
        if regla:
            w = (o["pesos"].get(f"{regla}|{mes}") or {}).get(unidad, 0.0)
    mu = o["ultimo_real"][:7]
    tipo = "real" if mes < mu else ("mixto" if mes == mu else "proyectado")
    docs = []
    if tipo in ("real", "mixto"):
        fams = FAM_REAL.get(fila, ())
        if fams:
            ph = ",".join("?" * len(fams))
            for f, sub, usd, n in S.q(f"SELECT fecha, sub, SUM(usd), COUNT(*) FROM directo_real3 WHERE substr(fecha,1,7)=? AND fam IN ({ph}) "
                                      "AND (cod LIKE '1.1.01.02.001%' OR cod LIKE '1.1.01.02.002%' OR cod LIKE '1.1.01.01.001%') "
                                      "GROUP BY fecha, sub ORDER BY ABS(SUM(usd)) DESC LIMIT 60", (mes, *fams)):
                docs.append({"tipo": "real", "fecha": f, "doc": _sub(sub), "usd": round((usd or 0) * w), "n": n,
                             "porque": "Mayor de bancos (cash flow directo), por tercero del comprobante."})
    if tipo in ("proyectado", "mixto"):
        causal = CC.calcular_memo()
        ids = CAUSAL_DE.get(fila, ())
        es_cliente = fila.startswith("cob_") or fila == "chq_terceros"

        def hojas(n, camino):
            hs = n.get("hijos") or []
            if not hs:
                yield n, camino
            for h in hs:
                yield from hojas(h, camino + [h.get("nombre")])
        for f in causal.get("filas", []):
            if f["id"] not in ids:
                continue
            for h, cam in hojas(f, [f.get("nombre")]):
                v = sum(x for d, x in (h.get("dias") or {}).items() if d[:7] == mes)
                if abs(v) >= 1:
                    grupo = " › ".join(str(c) for c in cam[1:-1] if c)
                    porque = h.get("porque") or ""
                    if es_cliente:        # sin nombres de clientes en la página: código estable por cliente
                        for c in cam[1:-1]:
                            c = str(c or "")
                            if c and not c.startswith(("Mes ", "Otros", "Banco")):
                                cod = "Cliente " + hashlib.sha1(c.encode()).hexdigest()[:5].upper()
                                grupo = grupo.replace(c, cod)
                                porque = porque.replace(c, cod)
                        porque = re.sub(r"Historia de (?!Cliente [0-9A-F]{5}:)[^:]+:", "Historia del cliente:", porque)
                    docs.append({"tipo": "proyectado", "concepto": f.get("nombre"), "grupo": grupo,
                                 "doc": h.get("nombre"), "usd": round(v * w), "porque": porque[:600],
                                 "capa": f.get("capa")})
        docs.sort(key=lambda x: -abs(x["usd"]))
        docs = docs[:120]
    nota = None
    if unidad and w != 1.0:
        nota = f"Montos × {w:.1%}: la parte de {NOMBRE_U.get(unidad, unidad)} según la clave del mes (mismo mes del año anterior, ERP)."
    return {"fila": fila, "mes": mes, "unidad": unidad, "tipo": tipo, "peso": round(w, 4), "docs": docs, "nota": nota,
            "fuente": "Proyectado: caja por causa, comprobante por comprobante (factura, cheque o préstamo). Real: mayor de bancos."}


def _sub(s) -> str:
    s = str(s or "")
    if s[:1] in ("P", "C") and s[1:].isdigit():
        return ("Proveedor " if s[0] == "P" else "Cliente ") + s[1:]       # sin razón social en la página
    return s or "Sin tercero"


# ------------------------------------------------------------------------------------------ rutas
def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.responses import JSONResponse
    from starlette.routing import Route
    import nucleo as N

    async def api(r):
        try:
            o = await run_in_threadpool(leer, r.query_params.get("forzar") in ("1", "true"))
            return JSONResponse(N.limpio({"ok": True, **o}))
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    async def api_detalle(r):
        q = r.query_params
        try:
            return JSONResponse(N.limpio({"ok": True, **await run_in_threadpool(detalle, q.get("fila"), q.get("mes"), q.get("unidad") or None)}))
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    async def api_seg(r):
        try:
            from tesoreria import caja_multiescala as M
            o = await run_in_threadpool(leer)
            return JSONResponse(N.limpio({"ok": True, **o["seguimiento"]}))
        except Exception as e:  # noqa: BLE001
            return N.err(e)
    return [Route("/api/pentagono/caja-unidades", api), Route("/api/pentagono/caja-unidades/detalle", api_detalle),
            Route("/api/pentagono/caja-unidades/seguimiento", api_seg)]


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(RAIZ))
    o = calcular()
    print(json.dumps(o["resumen"], ensure_ascii=False, indent=1))
    print("segundos", o["segundos"])
