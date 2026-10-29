"""Rentabilidad sobre el capital: ROIC repetible y no repetible, WACC del año y EVA, de EJ11 a hoy, con apertura hasta los asientos.

La serie anual sale de roic_descompuesto.py (métricas contables de desab_bi, resultado repetible y riesgo país; método:
proveedores con costo tratados como deuda, WACC por año con el riesgo país, subsidio de proveedores aparte). Cada concepto
se abre en sus cuentas contables y cada cuenta en sus asientos, leídos de la base en el momento.

GET  /api/rentabilidad/serie                 serie anual: estado de resultados, ROIC por causa, WACC, capital y EVA
GET  /api/rentabilidad/cuentas?ej&concepto   cuentas que forman un concepto en el ejercicio (resultados: movimiento; capital: saldo al 30/6)
GET  /api/rentabilidad/asientos?ej&cuenta    asientos de una cuenta (12 dígitos o prefijo) en el ejercicio
POST /api/rentabilidad/regenerar             recalcula la serie desde desab_bi
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

import pandas as pd

import nucleo as N

TITULO = "Rentabilidad: ROIC repetible y no repetible"
AQUI = pathlib.Path(__file__).parent
BI = pathlib.Path(os.environ.get("DESAB_BI_DATOS", r"C:/Users/j_p_r/jpr/desab-clarion-mcp/desab_bi/datos"))
T = 0.35
_cache: dict = {}

CLASE_ASIENTO = """CASE WHEN a.Tipo = '0' THEN 'CIERRE' WHEN DATE_FORMAT(a.Fecha,'%m-%d') = '07-01' AND (a.Concepto LIKE 'APERTURA%' OR a.Concepto LIKE '--0000-00008563%') THEN 'APERTURA'
 WHEN a.Concepto LIKE '%nflaci%' THEN 'AXI' WHEN a.Concepto LIKE 'AJUSTE POR REEXPRESION%' THEN 'REEXPRESION' ELSE 'NORMAL' END"""

# conceptos → cuentas (las mismas listas que usa desab_metrics/config.py para armar las métricas)
CONCEPTOS = {
    "ventas_insumos": {"t": "Ventas de insumos", "inc": ["410101", "410102", "410103"], "signo": -1},
    "costo_insumos": {"t": "Costo de insumos (contable)", "inc": ["510101", "510102", "510103", "510104", "510112", "510910"], "signo": 1},
    "granos": {"t": "Granos: ventas y costo", "inc": ["410201", "410202", "510201", "510202"], "signo": -1},
    "servicios_y_bonif": {"t": "Servicios y bonificaciones de proveedores", "inc": ["410105", "410107", "410113", "410301", "410802", "410106", "410501", "410502",
                                                                                     "410504", "410601", "410108", "410109", "410111"], "signo": -1},
    "estructura": {"t": "Gastos de estructura", "inc": ["5103", "5104", "5105", "5106", "5107", "5108", "5109", "510105", "510106", "510107", "510108",
                                                       "510109", "510110", "510111", "510113", "510114", "510115", "510116", "510117", "510118", "510119"],
                   "exc": ["510603", "510910"], "signo": 1},
    "financieros": {"t": "Resultados financieros y por tenencia (base de las rentas macro)", "inc": ["510603", "410104", "410110", "410503", "410602"], "signo": -1},
    "deudores": {"t": "Deudores por ventas", "inc": ["110301"], "saldo": True, "metrica": "deudores", "signo": 1},
    "inventario": {"t": "Inventario", "inc": ["1104"], "saldo": True, "metrica": "inventario", "signo": 1},
    "proveedores": {"t": "Proveedores", "inc": ["210101"], "saldo": True, "metrica": "proveedores", "signo": -1},
    "bienes_uso": {"t": "Bienes de uso", "inc": ["1201", "1202", "1203", "1204"], "saldo": True, "metrica": "bienes_uso", "signo": 1},
    "deuda_bancaria": {"t": "Deuda bancaria", "inc": ["210104", "2201"], "saldo": True, "metrica": "deuda_bancaria", "signo": -1},
}


def _f(x):
    try:
        return None if x is None or x != x else float(x)
    except Exception:
        return None


SIGMA_ACTIVOS = 0.245     # volatilidad anual de los activos: la misma de la valuación (valuacion/motor_apv.py)


def _balances_junio() -> dict:
    """Balance al 30/6 de cada ejercicio (M USD) de las métricas mensuales de la base de BI; {} si no están."""
    p = BI / "metricas" / "metricas_mensuales.csv"
    if not p.exists():
        return {}
    m = pd.read_csv(p, sep=";")
    m = m[m.mes.str[5:7] == "06"]
    return {int(r.mes[:4]): {"A": float(r.activo_total), "P": float(r.pasivo_total), "PN": float(r.patrimonio), "BU": float(r.bienes_uso)}
            for r in m.itertuples() if r.activo_total and r.activo_total > 1}


def _solvencia(f: dict, b: dict | None):
    """Altman Z″ (emergentes, con la constante 3,25) descompuesto y Merton a 1 y 5 años con el balance de junio."""
    from statistics import NormalDist
    from math import log, sqrt
    if not b or f.get("ebit") is None:
        return
    A, P, PN = b["A"], b["P"], b["PN"]
    x = {"X1": (A - b["BU"] - P) / A, "X2": PN / A, "X3": f["ebit"] / A, "X4": PN / P if P > 0 else None}
    if x["X4"] is None:
        return
    pesos = {"X1": 6.56, "X2": 3.26, "X3": 6.72, "X4": 1.05}
    f["altman"] = {"x": x, "aporte": {k: pesos[k] * v for k, v in x.items()}, "const": 3.25}
    f["z"] = 3.25 + sum(f["altman"]["aporte"].values())
    f["z_zona"] = "segura" if f["z"] >= 5.85 else "gris" if f["z"] >= 4.35 else "crítica"
    s, mu = SIGMA_ACTIVOS, f.get("rf") or 0.04
    for T_, k in ((1, "pd1"), (5, "pd5")):
        dd = (log(A / P) + (mu - s * s / 2) * T_) / (s * sqrt(T_))
        f[k] = NormalDist().cdf(-dd)
        if T_ == 1:
            f["dd"] = dd
    f["merton"] = {"V": A, "D": P, "sigma": s, "mu": mu}
    f["balance_junio"] = b


def _comparables(filas: list[dict]):
    """ROE contra Ke, RONIC, margen EVA y EVA momentum, con la misma base de la serie (M USD)."""
    for i, f in enumerate(filas):
        E, ant = f.get("patrimonio"), (filas[i - 1] if i else None)
        D = (f.get("Dprov") or 0) + (f.get("banco") or 0)
        ok = E is not None and E > 0.5
        f["roe"] = f["resultado_neto"] / E if ok and f.get("resultado_neto") is not None else None
        f["de"] = D / E if ok else None
        f["ke"] = f["ku"] + (f["ku"] - f["kd"]) * D / E if ok and f.get("ku") is not None and f.get("kd") is not None else None
        f["spread"] = f["roic"] - f["wacc"] if f.get("roic") is not None and f.get("wacc") is not None else None
        f["spread_eq"] = f["roe"] - f["ke"] if f["roe"] is not None and f["ke"] is not None else None
        f["eva_margen"] = f["eva"] / f["ventas"] if f.get("ventas") else None
        f["eva_momentum"] = (f["eva"] - ant["eva"]) / ant["ventas"] if ant and ant.get("ventas") else None
        for n, k in ((1, "ronic"), (3, "ronic3")):
            a = filas[i - n] if i >= n else None
            dk = f["K"] - a["K"] if a else None
            f[k] = (f["nopat"] - a["nopat"]) / dk if a and f["K"] > 0.5 and a["K"] > 0.5 and abs(dk) > 0.05 * f["K"] else None
            f["dK" if n == 1 else "dK3"] = dk
        # reinversión y crecimiento: cuánto del NOPAT se volvió capital nuevo y a qué crecimiento lleva
        # a 3 años, como el RONIC: con NOPAT chico la tasa de un solo año no significa nada
        t3 = filas[i - 2:i + 1] if i >= 3 else []
        sn = sum(x["nopat"] for x in t3)
        f["reinversion"] = f["dK3"] / sn if t3 and sn > 0.5 and filas[i - 3]["K"] > 0.5 else None
        r3 = [x["roic"] for x in t3 if x.get("roic") is not None]
        f["g_fund"] = f["reinversion"] * sum(r3) / len(r3) if f["reinversion"] is not None and len(r3) == 3 else None
        f["g_ventas"] = f["ventas"] / ant["ventas"] - 1 if ant and ant.get("ventas") else None
        f["g_nopat"] = f["nopat"] / ant["nopat"] - 1 if ant and ant["nopat"] > 0.1 else None
    BJ = _balances_junio()
    for f in filas:
        _solvencia(f, BJ.get(f["ej"]))
        # dividendos: con RONIC < WACC crecer destruye valor y conviene devolver la caja; antes, a quien cobra más caro
        r, w, z = f.get("ronic3"), f.get("wacc"), f.get("z")
        if r is None or w is None:
            f["dividendos"] = None
        elif r >= w:
            f["dividendos"] = "retener"
        else:
            f["dividendos"] = "distribuir" if z is not None and z >= 5.85 else "desendeudar"


def serie() -> dict:
    p = AQUI / "roic_descompuesto.json"
    k = ("S", p.stat().st_mtime if p.exists() else 0)
    if k in _cache:
        return _cache[k]
    R = json.load(open(p, encoding="utf-8"))
    A = pd.read_csv(BI / "metricas" / "metricas_anuales.csv", sep=";", index_col=0) if (BI / "metricas" / "metricas_anuales.csv").exists() else None
    RR = {}
    rp = BI / "costo" / "resultado_repetible.json"
    if rp.exists():
        RR = {a["ej"]: a for a in json.load(open(rp, encoding="utf-8"))["anual"]}
    filas = []
    for x in R:
        ej = x["ej"]; K = x["K"]
        pre = (lambda v: v * K / (1 - T) if v is not None else None)           # de puntos de ROIC después de impuestos a M USD antes de impuestos
        a = A.loc[ej] if A is not None and ej in A.index else None
        fila = {"ej": ej, "ventas": x["ventas"], "K": K, "Dprov": x["Dprov"], "banco": x["banco"],
                "roic": x["roic"], "roic_rep": x["roic_rep"], "roic_norep": x["roic_norep"],
                "rep_pp": x["rep"], "norep_pp": x["norep"],
                "rep_musd": {k2: pre(v) for k2, v in x["rep"].items()}, "norep_musd": {k2: pre(v) for k2, v in x["norep"].items()},
                "wacc": x["wacc"], "ku": x["ku"], "kd": x["kd"], "rf": x["rf"], "erp": x["erp"], "embi": x["embi"], "crp": x["crp"], "i_prov": x["i_prov"],
                "w_prov": x["w_prov"], "w_banco": x["w_banco"], "w_eq": x["w_eq"], "cargo": x["cargo"], "subsidio": x["subsidio"],
                "costo_neto": (x["wacc"] - x["subsidio"] / K) if x["wacc"] is not None and K > 0.5 else None,
                "nopat": x["nopat_aj"], "nopat_rep": x["nopat_rep_aj"], "eva": x["eva"], "eva_rep": x["eva_rep"], "dias": x["dias"], "rotacion": x["rotacion"]}
        if a is not None:
            for c in ("ventas_insumos", "costo_insumos", "ventas_granos", "costo_granos", "servicios_y_bonif", "bonificaciones", "gastos_estructura", "ebit",
                      "deudores", "inventario", "proveedores", "bienes_uso", "capital_empleado", "deuda_bancaria", "patrimonio", "resultado_neto"):
                fila[c] = _f(a.get(c))
        if ej in RR:
            fila["rentas"] = {k2: _f(RR[ej].get(k2)) for k2 in ("tenencia", "remedicion", "intereses", "licuacion", "brecha")}
            fila["tcr"] = _f(RR[ej].get("tcr"))
        filas.append(fila)
    _comparables(filas)
    out = N.limpio({"filas": filas, "t": T, "metodo": {
        "nopat": "Resultado antes de impuestos × (1 − 35 %), con el interés implícito de proveedores fuera del costo de mercadería",
        "capital": "Deudores + inventario + bienes de uso − crédito sin costo de proveedores (el crédito con costo es deuda)",
        "wacc": "ku = Rf + 0,8·(1 − 0,3)·ERP + riesgo país × 1,52 + 5 % (tamaño e iliquidez); kd = Rf + riesgo país + 3 %; WACC = ku − 35 %·kd·D/K",
        "subsidio": "(kd − tasa del proveedor) × (1 − 35 %) × deuda con proveedores",
        "eva": "NOPAT − WACC × capital + subsidio de proveedores",
        "repetible": "Margen de insumos a reposición + granos + servicios y bonificaciones − estructura a dólar real de EJ26 + interés implícito de proveedores (reclasificado)",
        "no_repetible": "Tenencia de stock + remedición de saldos en pesos + intereses en pesos + licuación de la estructura",
        "roe": "Resultado neto ÷ patrimonio neto al cierre (sin dato con patrimonio negativo, EJ12–15 y EJ17)",
        "ke": "ku + (ku − kd) × D/E, con D = deuda con costo (proveedores con costo + bancos) y E = patrimonio neto: el mismo supuesto del WACC (ku − 35 %·kd·D/K)",
        "ronic": "Δ NOPAT ÷ Δ capital: lo que rindió el capital agregado. Anual y a 3 años; sin dato si el capital casi no cambió (menos del 5 %)",
        "eva_margen": "EVA ÷ ventas: cuántos centavos de valor por dólar vendido",
        "eva_momentum": "(EVA del año − EVA del año anterior) ÷ ventas del año anterior: cuánto mejoró el valor, en proporción a la venta",
        "reinversion": "Tasa de reinversión a 3 años = Δ capital invertido en 3 años ÷ NOPAT de esos 3 años: qué parte de lo ganado volvió al negocio como capital nuevo (más de 100 %: se invirtió más de lo que se ganó, con deuda)",
        "crecimiento": "Crecimiento fundamental = tasa de reinversión × ROIC promedio de los 3 años: lo que puede crecer el NOPAT por lo que se reinvierte; se compara con el crecimiento real de las ventas y del NOPAT",
        "dividendos": "Con RONIC a 3 años ≥ WACC conviene retener y reinvertir; si es menor, crecer destruye valor y la caja se devuelve: primero se cancela deuda con costo si el Altman no está en zona segura, después dividendos",
        "altman": "Z″ = 3,25 + 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4, con X1 = capital de trabajo ÷ activo, X2 = patrimonio ÷ activo (en lugar de resultados acumulados, que el balance de BI no separa), X3 = EBIT ÷ activo, X4 = patrimonio ÷ pasivo; balance al 30/6. Segura ≥ 5,85; gris 4,35–5,85; crítica < 4,35",
        "merton": "Distancia al default = [ln(V/D) + (μ − σ²/2)·T] ÷ (σ·√T) y probabilidad = N(−distancia), con V = activo al 30/6, D = pasivo total (casi todo de corto plazo), σ = 24,5 % (la de la valuación) y μ = tasa libre de riesgo; a 1 y 5 años. V es contable: un piso de lo que valen los activos"}})
    _cache.clear(); _cache[k] = out
    return out


def _filtro_sql(c: dict) -> str:
    inc = " OR ".join(f"CAST(i.IdCuenta AS CHAR) LIKE '{p}%'" for p in c["inc"])
    exc = " AND ".join(f"CAST(i.IdCuenta AS CHAR) NOT LIKE '{p}%'" for p in c.get("exc", []))
    return f"({inc})" + (f" AND {exc}" if exc else "")


def cuentas(ej: int, concepto: str) -> dict:
    from db import Sesion
    c = CONCEPTOS.get(concepto)
    if not c:
        raise ValueError("Concepto desconocido.")
    if c.get("saldo"):
        sql = f"""SELECT CAST(i.IdCuenta AS CHAR) cta, MAX(TRIM(p.Descripcion)) cuenta, SUM(i.Debe - i.Haber) ars
            FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
            WHERE a.IdStatus<>0 AND i.Fecha<='{ej}-06-30' AND {_filtro_sql(c)} AND ({CLASE_ASIENTO}) NOT IN ('CIERRE','APERTURA')
            GROUP BY i.IdCuenta HAVING ABS(SUM(i.Debe - i.Haber)) > 1"""
    else:
        sql = f"""SELECT CAST(i.IdCuenta AS CHAR) cta, MAX(TRIM(p.Descripcion)) cuenta, SUM(i.Debe - i.Haber) ars, SUM(i.ImporteM2DB - i.ImporteM2CR) usd, COUNT(*) n
            FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
            WHERE a.IdStatus<>0 AND i.Fecha>='{ej - 1}-07-01' AND i.Fecha<'{ej}-07-01' AND {_filtro_sql(c)} AND ({CLASE_ASIENTO}) NOT IN ('CIERRE','APERTURA','AXI')
            GROUP BY i.IdCuenta HAVING ABS(SUM(i.Debe - i.Haber)) > 1"""
    with Sesion() as s:
        filas = s.filas(sql)
    sg = c.get("signo", 1)
    for f in filas:
        f["ars"] = float(f["ars"] or 0) * sg
        if "usd" in f:
            f["usd"] = float(f["usd"] or 0) * sg
    if c.get("saldo"):
        S = serie(); m = next((x for x in S["filas"] if x["ej"] == ej), {})
        tot_usd = m.get(c["metrica"]); tot_ars = sum(f["ars"] for f in filas)
        tc = (tot_ars / (tot_usd * 1e6)) if tot_usd and tot_ars else None          # tipo de cambio implícito del cierre (el de las métricas)
        for f in filas:
            f["usd"] = f["ars"] / tc if tc else None
        aviso = "Saldo al 30/6 en pesos (con ajuste por inflación) convertido al tipo de cambio del cierre que usan las métricas."
    else:
        aviso = "Movimiento del ejercicio (sin cierre, apertura ni ajuste por inflación); USD según el importe en dólares de cada renglón."
    filas.sort(key=lambda f: -abs(f.get("usd") or f["ars"]))
    return N.limpio({"concepto": concepto, "titulo": c["t"], "filas": filas, "total_usd": sum((f.get("usd") or 0) for f in filas),
                     "total_ars": sum(f["ars"] for f in filas), "aviso": aviso, "saldo": bool(c.get("saldo"))})


def asientos(ej: int, cuenta: str, saldo: bool = False) -> dict:
    from db import Sesion
    if not cuenta.isdigit():
        raise ValueError("Cuenta inválida.")
    desde = f"{ej - 1}-07-01"
    sql = f"""SELECT a.Id idasiento, a.NroAsiento nro, DATE_FORMAT(i.Fecha,'%Y-%m-%d') fecha, CAST(i.IdCuenta AS CHAR) cta, TRIM(p.Descripcion) cuenta,
        COALESCE(NULLIF(TRIM(i.Concepto),''), a.Concepto) concepto, (i.ImporteM2DB - i.ImporteM2CR) usd, (i.Debe - i.Haber) ars, i.CotizacionM2 tc,
        COALESCE(NULLIF(i.Tipo_Cbte,''), a.Tipo_Cbte) tipo_cbte, COALESCE(NULLIF(i.NroCbte,0), a.NroCbte) nro_cbte, pr.Descripcion proveedor, cl.Razon_Social cliente,
        a.Aud_Usuario usuario, a.IdTransaccion idtr
        FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
        LEFT JOIN proveedores pr ON pr.IdProveedor = COALESCE(NULLIF(i.IdProveedor,0), a.IdProveedor)
        LEFT JOIN clientes cl ON cl.IdCliente = COALESCE(NULLIF(i.IdCliente,0), a.IdCliente)
        WHERE a.IdStatus<>0 AND i.Fecha>='{desde}' AND i.Fecha<'{ej}-07-01' AND CAST(i.IdCuenta AS CHAR) LIKE '{cuenta}%'
          AND ({CLASE_ASIENTO}) NOT IN ('CIERRE','APERTURA','AXI')
        ORDER BY ABS(i.Debe - i.Haber) DESC LIMIT 1500"""
    with Sesion() as s:
        filas = s.filas(sql)
    for f in filas:
        f["usd"] = float(f["usd"] or 0); f["ars"] = float(f["ars"] or 0)
        f["contraparte"] = f.get("proveedor") or f.get("cliente") or ""
    return N.limpio({"filas": filas, "n": len(filas), "limite": len(filas) >= 1500, "total_usd": sum(f["usd"] for f in filas),
                     "aviso": "Movimientos del ejercicio de la cuenta (para un saldo, son los que lo movieron en el año)." if saldo else ""})


def regenerar():
    env = dict(os.environ, DESAB_BI_DATOS=str(BI))
    r = subprocess.run([sys.executable, str(AQUI / "roic_descompuesto.py")], env=env, capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-800:])
    _cache.clear()
    return {"ok": True}


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route

    def q(r, k, d=None):
        v = r.query_params.get(k)
        return v if v not in (None, "", "null", "undefined") else d

    def envolver(fn, codigo=500):
        async def h(r):
            try:
                return N.ok(await run_in_threadpool(fn, r))
            except Exception as e:
                return N.err(e, codigo)
        return h

    async def api_regenerar(r):
        if not N.edita(r):
            return N.solo_lectura()
        try:
            return N.ok(await run_in_threadpool(regenerar))
        except Exception as e:
            return N.err(e)

    return [
        Route("/api/rentabilidad/serie", envolver(lambda r: serie())),
        Route("/api/rentabilidad/cuentas", envolver(lambda r: cuentas(int(q(r, "ej")), q(r, "concepto")), 503)),
        Route("/api/rentabilidad/asientos", envolver(lambda r: asientos(int(q(r, "ej")), q(r, "cuenta"), q(r, "saldo") == "1"), 503)),
        Route("/api/rentabilidad/regenerar", api_regenerar, methods=["POST"]),
    ]
