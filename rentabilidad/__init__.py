"""Rentabilidad sobre el capital: ROIC repetible y no repetible, WACC del año (todas las fuentes, desde 09/11/2026) y EVA, de EJ11 a hoy, con apertura hasta los asientos.

La serie anual sale de roic_descompuesto.py (métricas contables de desab_bi, resultado repetible y riesgo país; método:
WACC de todas las fuentes por año: patrimonio, bancos, proveedores con interés y proveedores sin costo, con el riesgo país del año). Cada concepto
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
 WHEN a.Concepto LIKE '%nflaci%' OR a.Concepto LIKE 'RECPA%' THEN 'AXI' WHEN a.Concepto LIKE 'AJUSTE POR REEXPRESION%' THEN 'REEXPRESION' ELSE 'NORMAL' END"""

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
        # Ke del dueño con la deuda FINANCIERA (bancos). El crédito de proveedores es financiación operativa: su costo y su
        # ventaja ya están en el WACC y en el subsidio; sumarlo a D/E con un patrimonio de libros chico hace explotar el Ke
        # (EJ26: 54 % con proveedores, 91 % si además se toma el patrimonio residual del capital invertido).
        D = f.get("banco") or 0
        Dt = D + (f.get("Dprov") or 0)
        ok = E is not None and E > 0.5
        hay = ok and f.get("ku") is not None and f.get("kd") is not None
        f["roe"] = f["resultado_neto"] / E if ok and f.get("resultado_neto") is not None else None
        f["de"] = D / E if ok else None
        f["de_con_prov"] = Dt / E if ok else None
        f["ke"] = f.get("ke_serie") if f.get("ke_serie") is not None else (f["ku"] + (f["ku"] - f["kd"]) * D / E if hay else None)
        f["ke_con_prov"] = f["ku"] + (f["ku"] - f["kd"]) * Dt / E if hay else None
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
                "ke_serie": x.get("ke"), "beta": x.get("beta"), "wacc_cc": x.get("wacc_cc"), "w_prov_con": x.get("w_prov_con"), "w_prov_sin": x.get("w_prov_sin"),
                "prov_con": x.get("prov_con"), "prov_sin": x.get("prov_sin"), "aporte_wacc": x.get("aporte"), "eva_norep": x.get("eva_norep"), "caja_op": x.get("caja_op"),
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
        "capital": "Capital bruto = deudores + inventario + bienes de uso + un mes de estructura como caja operativa. Los proveedores son fuente de financiamiento (con y sin costo) y no se restan",
        "wacc": "WACC de todas las fuentes (desde 09/11/2026): Σ peso × costo después de impuestos de patrimonio (Ke = Rf + βL·0,7·ERP + EMBI, riesgo país una sola vez y sin primas), bancos (Rf + 2,8 pp), proveedores que cobran interés en el precio (11,13 %, 53,9 % del saldo) y proveedores sin costo (0 %). EMBI de ArgentinaDatos, promedio julio–junio",
        "wacc_cc": "WACC de las fuentes con costo (sin los proveedores gratuitos): la vara para poner precio al plazo que se da al cliente",
        "subsidio": "Sin uso desde 09/11/2026: cada proveedor entra al WACC a su costo real",
        "eva": "NOPAT − WACC × capital bruto",
        "repetible": "Margen de insumos a reposición + granos + servicios y bonificaciones − estructura a dólar real de EJ26 + interés implícito de proveedores (reclasificado)",
        "no_repetible": "Tenencia de stock + remedición de saldos en pesos + intereses en pesos + licuación de la estructura",
        "roe": "Resultado neto ÷ patrimonio neto al cierre (sin dato con patrimonio negativo, EJ12–15 y EJ17)",
        "ke": "Rf + βL·(1 − R²)·ERP + EMBI, con βL = 0,80·(1 + 0,65·bancos ÷ patrimonio) (D/E acotado a 3). Rango de control: deuda + 5 pp (piso) y la beta apalancada también con los proveedores con interés (techo)",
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


# ---------------------------------------------------------------- reparto por causa (29/11/2026, regla M7 del verificador)
# Las bonificaciones de proveedores (4.1.06.01) se registraban en la sucursal donde se carga la nota de crédito: de −0,6 % a 8,6 %
# de la venta según la plaza. Ahora se reparten entre las plazas por lo que cada una vendió (a costo) de cada proveedor que las paga
# (Corteva ≈ 87 %, BASF ≈ 10 %); lo que el mayor no imputa a un proveedor (provisiones y reversos) sigue la misma proporción.
# En la estructura central, Dirección y administración (antes por margen) y Tesorería (antes por venta) pasan a la actividad que
# las consume: cantidad de facturas. Los demás centros ya tenían criterio causal (costo, deudores, sueldos, fertilizantes) y la
# Planta de fertilizantes devuelve su margen a quien vende fertilizantes. Los pozos de Combustibles y Granos no cambian.
# El total de la empresa no cambia: sólo se mueve qué plaza lleva cada parte.
F_BONIF = AQUI / "bonif_proveedor.json"
GRUPOS_BONIF = ("CORTEVA", "BASF")
AREAS_ACTIVIDAD = {"Dirección y administración": "facturas", "Tesorería y servicios de SFC": "facturas"}


def _grupo_prov(nombre: str) -> str:
    n = (nombre or "").upper()
    return next((g for g in GRUPOS_BONIF if g in n), "OTROS")


def bonif_proveedor(refrescar: bool = False) -> dict:
    """Bonificaciones de proveedores (cuenta 4.1.06.01) por mes y grupo de proveedor, del mayor (copia en rentabilidad/bonif_proveedor.json)."""
    if F_BONIF.exists() and not refrescar:
        return json.loads(F_BONIF.read_text(encoding="utf-8"))
    try:
        from db import Sesion
        sql = """SELECT DATE_FORMAT(i.Fecha,'%Y-%m') ym, COALESCE(pr.Descripcion,'') prov, SUM(i.ImporteM2CR - i.ImporteM2DB) usd
            FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento
            LEFT JOIN proveedores pr ON pr.IdProveedor = COALESCE(NULLIF(i.IdProveedor,0), a.IdProveedor)
            WHERE a.IdStatus<>0 AND a.Tipo<>'0' AND i.Fecha>='2012-07-01' AND CAST(i.IdCuenta AS CHAR) LIKE '410601%'
            GROUP BY ym, prov"""
        with Sesion() as s:
            filas = s.filas(sql)
        o: dict = {}
        for f in filas:
            g = _grupo_prov(f["prov"]) if f["prov"] else "SIN"
            o.setdefault(f["ym"], {}).setdefault(g, 0.0)
            o[f["ym"]][g] += float(f["usd"] or 0)
        import datetime as dt
        d = {"meses": o, "fuente": f"mayor de Clarion, cuenta 4.1.06.01 por proveedor, leído el {dt.date.today():%d/%m/%Y}"}
        F_BONIF.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        return d
    except Exception:
        return json.loads(F_BONIF.read_text(encoding="utf-8")) if F_BONIF.exists() else {"meses": {}, "fuente": "sin datos"}


def _actividad_plazas(M: list[str]) -> dict:
    """Por plaza, en los meses M: costo de lo vendido por grupo de proveedor y cantidad de facturas (ventas del ERP)."""
    import config as C
    import numpy as np
    from mercado import region as RG
    k = ("A", tuple(M), (RG.RAW / "ventas.pkl").stat().st_mtime)
    if k in _cache:
        return _cache[k]
    v = pd.read_pickle(RG.RAW / "ventas.pkl")
    v = v[v.fecha.astype(str).str[:7].isin(M)]
    v = v.assign(plaza=v.suc.astype(int).map(C.S2P)).dropna(subset=["plaza"])
    a = pd.read_pickle(RG.RAW / "articulos.pkl")[["art", "compania"]]
    v = v.merge(a, on="art", how="left")
    v["grupo"] = v.compania.fillna("").map(_grupo_prov)
    v["costo"] = v.costo_erp.fillna(0.0)
    cg = v.groupby(["plaza", "grupo"]).costo.sum().unstack().fillna(0.0)
    cg["TOTAL"] = cg.sum(axis=1)
    o = {"costo": cg.clip(lower=0), "facturas": v.groupby("plaza").idtr.nunique().astype(float)}
    _cache[k] = o
    return o


def _reparto_por_causa(filas: list[dict], d: pd.DataFrame, M: list[str], t: float, w: float, k_: float):
    """Corrige en el lugar bonificaciones y estructura de las plazas (tipo «plaza») y deja el puente contra el registro anterior."""
    import config as C
    pl = [f for f in filas if f["tipo"] == "plaza"]
    if not pl:
        return None
    A = _actividad_plazas(M)
    cg, fa = A["costo"], A["facturas"]
    nom = [f["entidad"] for f in pl]
    # 1) bonificaciones de proveedores: el pozo de las plazas, por lo vendido de cada proveedor
    b = d[(d.linea == "Bonificaciones y recuperos") & (d.detalle == "Bonificaciones de proveedores")].groupby("entidad").usd.sum()
    reg = {e: float(b.get(e, 0.0)) for e in nom}
    pozo = sum(reg.values())
    BP = bonif_proveedor()["meses"]
    pg = {g: sum((BP.get(m) or {}).get(g, 0.0) for m in M) for g in GRUPOS_BONIF + ("OTROS",)}
    pos = {g: max(x, 0.0) for g, x in pg.items()}
    sp = sum(pos.values())
    peso = {g: x / sp for g, x in pos.items()} if sp > 0 else {"OTROS": 1.0}
    nueva = {e: 0.0 for e in nom}
    for g, wg in peso.items():
        col = g if g in cg.columns else "TOTAL"
        base = {e: float(cg.at[e, col]) if e in cg.index else 0.0 for e in nom}
        if sum(base.values()) <= 0:
            base = {e: float(cg.at[e, "TOTAL"]) if e in cg.index else 0.0 for e in nom}
        sb = sum(base.values()) or 1
        for e in nom:
            nueva[e] += pozo * wg * base[e] / sb
    # 2) estructura central: Dirección y Tesorería por facturas, dentro del pozo que ya llevaban las plazas
    op = d[~d.linea.isin(["Resultados financieros", "Impuesto a las ganancias"])]
    res = op.groupby(["entidad", "linea"]).usd.sum().unstack().fillna(0.0)
    neg = [f["entidad"] for f in filas]
    ven = {f["entidad"]: f["ventas"] for f in filas}
    mar = {f["entidad"]: f["margen_bruto"] for f in filas}
    drv_old = {"margen": mar, "ventas": ven}
    dc = {e: 0.0 for e in nom}
    for a, crit in AREAS_ACTIVIDAD.items():
        if a not in res.index:
            continue
        x = float(res.loc[a].sum())
        old = drv_old[C.AREAS[a]] if C.AREAS.get(a) in drv_old else ven
        so = sum(max(v, 0) for v in old.values()) or 1
        car_old = {e: x * max(old[e], 0) / so for e in neg}
        pz = sum(car_old[e] for e in nom)
        sf = sum(float(fa.get(e, 0.0)) for e in nom) or 1
        for e in nom:
            dc[e] += pz * float(fa.get(e, 0.0)) / sf - car_old[e]
    for f in pl:
        e = f["entidad"]
        db_, dc_ = nueva[e] - reg[e], dc[e]
        eva0 = f["eva"]
        f["bonif_registro"], f["central_criterio_anterior"], f["eva_registro"] = f["bonif"], f["central"], eva0
        f["bonif"] += db_
        f["central"] += dc_
        f["estructura_central"] = f["central"]
        f["ebit"] += db_ + dc_
        f["nopat"] = (f["ebit"] + f["intereses"]) * (1 - t)
        f["eva"] = f["nopat"] - w * f["capital"] * k_ + f["subsidio"]
        f["roic"] = f["nopat"] / k_ / f["capital"] if f["capital"] > 0 else None
        f["facturas"] = float(fa.get(e, 0.0))
        f["puente"] = {"eva_registro": eva0, "bonificaciones": db_ * (1 - t), "estructura": dc_ * (1 - t), "eva": f["eva"]}
    return {"pesos_proveedor": peso, "bonif_por_grupo": pg, "pozo_bonif": pozo, "fuente_bonif": bonif_proveedor().get("fuente"),
            "areas_actividad": AREAS_ACTIVIDAD}


def plazas_meses(meses: list[str], ej_ref: int | None = None, reparto: str = "causa") -> dict:
    """EVA REAL por plaza y negocio en cualquier período (meses AAAA-MM), con la MISMA definición que el EVA de la empresa:
    EBIT de cada plaza con la estructura central repartida por su criterio (motor.eva_entidades); el capital invertido de la
    empresa (serie de rentabilidad del ejercicio de referencia) repartido: deudores propios del período; stock por costo de
    insumos; bienes de uso y caja operativa por venta (capital bruto: los proveedores son fuente del WACC, no se restan).
    NOPAT = (EBIT + financiación de proveedores por costo) × (1 − t); EVA = NOPAT − WACC de todas las fuentes × capital × meses/12.
    Es la única fuente del EVA por plaza de la plataforma (presentación, Mercado, Comercial y Dirección)."""
    import numpy as np
    import config as C
    import motor
    import ppto_servicio as PS
    X = PS.real()
    df = X["resultados"]
    M = sorted(set(meses))
    n = len(M) or 12
    d = df[df.ym.isin(M)].copy()
    filas_serie = serie()["filas"]
    cerrados = [f for f in filas_serie if f.get("K") and f.get("wacc")]
    ej_ref = ej_ref or C.ejercicio(M[-1])
    f = next((x for x in cerrados if x["ej"] == ej_ref), None) or (cerrados[-1] if cerrados else {})
    w = f.get("wacc") or C.WACC
    t = 0.35
    neg = [e for e in C.NEGOCIOS if d[(d.entidad == e) & (d.linea == "Ventas")].usd.sum() > 0]
    serie_m = lambda q: {e: q[q.entidad == e].groupby("ym").usd.sum().reindex(M).fillna(0.0).values for e in neg + list(C.AREAS)}
    V, G = d[d.linea == "Ventas"], d[d.linea == "Gastos"]
    o = {"resultados": d, "ventas_ent": serie_m(V), "costo_ent": serie_m(d[d.linea == "Costo de ventas"]),
         "fs_ent": serie_m(V[V.detalle.isin(["Fitosanitarios", "Semillas"])]), "fert_ent": serie_m(V[V.detalle == "Fertilizantes"]),
         "sueldos_ent": serie_m(G[G.sueldo]), "gastos_ent": serie_m(G), "fijo_ent": serie_m(G[G.capa == "GF"]), "variable_ent": serie_m(G[G.capa == "GV"]),
         "deudores_ent": {e: (X["deudores"][e].reindex(M).fillna(0.0).values if e in X["deudores"].columns else np.zeros(n)) for e in neg},
         "int_cli": np.zeros(n), "balance": X["balance"].reindex(M), "dotacion": {}}
    sup = {"finanzas": {"tasa_impuesto": t, "wacc": w}, "negocios": {e: {"tipo": C.TIPO[e]} for e in neg}}
    E = motor.eva_entidades(o, sup)
    E = E[E.tipo != "area"].set_index("entidad")
    res = d[~d.linea.isin(["Resultados financieros", "Impuesto a las ganancias"])].groupby(["entidad", "linea"]).usd.sum().unstack().fillna(0.0)
    g = lambda e, l: float(res.loc[e, l]) if e in res.index and l in res.columns else 0.0
    deu = {e: float(np.mean(o["deudores_ent"][e])) for e in neg}
    sd = sum(max(v, 0) for v in deu.values()) or 1
    ci = {e: (-float(np.sum(o["costo_ent"][e])) if e != "Granos" else 0.0) for e in neg}
    sc = sum(ci.values()) or 1
    ve = {e: float(np.sum(o["ventas_ent"][e])) for e in neg}
    sv = sum(ve.values()) or 1
    k_ = n / 12
    # desde 09/11/2026 el capital es bruto: todos los proveedores son fuente (con y sin costo) y entran al WACC; no se restan
    libres = 0.0 if f.get("prov_sin") is not None else f.get("proveedores", 0) - f.get("Dprov", 0)
    caja_op = f.get("caja_op") or 0.0
    fin = (f.get("rep_musd") or {}).get("Financiación de proveedores", 0.0) * 1e6 * k_
    sub_tot = f.get("subsidio", 0) * 1e6 * k_
    filas = []
    for e in neg:
        cap = (f.get("deudores", 0) * max(deu[e], 0) / sd + (f.get("inventario", 0) - libres) * ci[e] / sc + (f.get("bienes_uso", 0) + caja_op) * ve[e] / sv) * 1e6
        fin_e = fin * ci[e] / sc
        ebit = float(E.at[e, "ebit"])
        nop = (ebit + fin_e) * (1 - t)
        sub = sub_tot * ci[e] / sc
        filas.append({"entidad": e, "tipo": E.at[e, "tipo"], "ventas": float(E.at[e, "ventas"]), "margen_bruto": float(E.at[e, "margen_bruto"]),
                      "mb": float(E.at[e, "margen_bruto"]), "bonif": g(e, "Bonificaciones y recuperos"), "gastos": g(e, "Gastos"),
                      "central": float(E.at[e, "estructura_central"]), "estructura_central": float(E.at[e, "estructura_central"]),
                      "intereses": fin_e, "ebit": ebit, "nopat": nop, "capital": cap, "deudores": f.get("deudores", 0) * 1e6 * max(deu[e], 0) / sd,
                      "subsidio": sub, "cargo": w * cap * k_, "roic": nop / k_ / cap if cap > 0 else None, "eva": nop - w * cap * k_ + sub,
                      # apertura del mismo capital (29/11/2026, pentagono/territorio.py): stock neto + bienes de uso + caja operativa;
                      # los proveedores no se restan (son fuente del WACC): se informan como la parte del capital que financian
                      "stock": (f.get("inventario", 0) - libres) * ci[e] / sc * 1e6, "bienes_uso": f.get("bienes_uso", 0) * ve[e] / sv * 1e6,
                      "caja_op": caja_op * ve[e] / sv * 1e6, "proveedores": f.get("proveedores", 0) * ci[e] / sc * 1e6,
                      "proveedores_con_costo": f.get("Dprov", 0) * ci[e] / sc * 1e6})
    rc = None
    if reparto == "causa":
        try:
            rc = _reparto_por_causa(filas, d, M, t, w, k_)
        except Exception as ex:  # noqa: BLE001  sin ventas del ERP o sin mayor: queda el registro, y se avisa
            rc = {"error": f"reparto por causa no aplicado: {ex}"}
    return {"meses": [M[0], M[-1]], "n_meses": n, "ej_ref": f.get("ej"), "wacc": w, "tasa": t, "plazas": N.limpio(filas),
            "reparto": reparto, "reparto_causa": N.limpio(rc),
            "metodo": "EBIT real de cada plaza con la estructura central repartida por su criterio; desde 29/11/2026 las bonificaciones de "
                      "proveedores van a la plaza que vendió lo de cada proveedor (no a la que cargó la nota de crédito) y Dirección y Tesorería "
                      "se reparten por facturas; capital invertido de la empresa repartido "
                      "(deudores propios; stock por costo de insumos; bienes de uso y caja operativa por venta: capital bruto); NOPAT = (EBIT + "
                      "financiación de proveedores) × (1 − t); EVA = NOPAT − WACC de todas las fuentes × capital. Cierra con el EVA de la empresa "
                      "en cada ejercicio cerrado; la diferencia (rentas de la macro) queda sin asignar."}


def plazas(ej: int | None = None) -> dict:
    """EVA real por plaza de un ejercicio cerrado, reconciliado con el EVA de la empresa (fila «sin asignar»)."""
    import config as C
    import ppto_servicio as PS
    X = PS.real()
    ej = int(ej or max(e for e in X["resultados"].ej.unique() if C.meses_ej(e)[-1] <= X["cerrado"]))
    r = plazas_meses(C.meses_ej(ej), ej)
    f = next((x for x in serie()["filas"] if x["ej"] == ej), None) or {}
    resto = None
    if f:
        resto = {"entidad": "Sin asignar (rentas de la macro y diferencias)", "nopat": f["nopat"] * 1e6 - sum(x["nopat"] for x in r["plazas"]),
                 "capital": f["K"] * 1e6 - sum(x["capital"] for x in r["plazas"]), "eva": f["eva"] * 1e6 - sum(x["eva"] for x in r["plazas"])}
    return {"ej": ej, "wacc": r["wacc"], "plazas": r["plazas"], "sin_asignar": N.limpio(resto), "eva_empresa": (f.get("eva") or 0) * 1e6, "metodo": r["metodo"]}


UNIDAD = {"plaza": "Insumos agrícolas", "Combustibles": "Combustibles", "Granos": "Granos"}


def _agrupar(xs: list[dict], K: float, ventas: float) -> dict:
    s = lambda k: sum(x.get(k) or 0.0 for x in xs)
    o = {k: s(k) for k in ("ventas", "margen_bruto", "bonif", "gastos", "central", "estructura_central", "intereses", "ebit", "nopat", "capital", "deudores", "cargo", "subsidio", "eva")}
    o["roic"] = o["nopat"] / o["capital"] if o["capital"] > 1 else None
    o["margen_nopat"] = o["nopat"] / o["ventas"] if o["ventas"] else None
    o["rotacion"] = o["ventas"] / o["capital"] if o["capital"] > 1 else None
    o["aporte_roic"] = o["nopat"] / K if K else None              # puntos del ROIC de la empresa que pone esta unidad
    o["peso_capital"] = o["capital"] / K if K else None
    o["peso_ventas"] = o["ventas"] / ventas if ventas else None
    return o


def unidades(ej: int | None = None) -> dict:
    """ROIC por unidad de negocio (Insumos agrícolas = las plazas, Combustibles, Granos) y por plaza, de cada ejercicio cerrado
    con resultados por entidad, con la misma definición que el ROIC de la empresa (rentabilidad.plazas). Lo que no se asigna
    (rentas de la macro) queda como su propio aporte: Σ aportes = ROIC de la empresa."""
    import config as C
    import ppto_servicio as PS
    X = PS.real()
    k = ("U", X["cerrado"], (AQUI / "roic_descompuesto.json").stat().st_mtime)
    if k not in _cache:
        S = {x["ej"]: x for x in serie()["filas"]}
        out = []
        for e in sorted(int(v) for v in X["resultados"].ej.unique()):
            if not C.meses_ej(e) or C.meses_ej(e)[-1] > X["cerrado"] or e not in S:
                continue
            try:
                z = plazas(e)
            except Exception:
                continue
            f = S[e]; K = f["K"] * 1e6; Vt = sum(p["ventas"] for p in z["plazas"]) or 1
            hijos = {}
            for p in z["plazas"]:
                u = UNIDAD["plaza"] if p["tipo"] == "plaza" else UNIDAD.get(p["entidad"], p["entidad"])
                p = {**p, "unidad": u, "margen_nopat": p["nopat"] / p["ventas"] if p["ventas"] else None,
                     "rotacion": p["ventas"] / p["capital"] if p["capital"] > 1 else None, "aporte_roic": p["nopat"] / K,
                     "peso_capital": p["capital"] / K, "peso_ventas": p["ventas"] / Vt}
                hijos.setdefault(u, []).append(p)
            us = []
            for u in UNIDAD.values():
                if u in hijos:
                    us.append({"unidad": u, **_agrupar(hijos[u], K, Vt), "plazas": sorted(hijos[u], key=lambda p: -p["capital"])})
            sa = z.get("sin_asignar") or {}
            out.append({"ej": e, "wacc": z["wacc"], "roic": f["roic"], "K": K, "nopat": f["nopat"] * 1e6, "eva": z["eva_empresa"], "ventas": Vt,
                        "unidades": us, "sin_asignar": {"nopat": sa.get("nopat"), "eva": sa.get("eva"), "aporte_roic": (sa.get("nopat") or 0) / K}})
        _cache[k] = N.limpio({"ejercicios": out, "metodo": "ROIC = NOPAT ÷ capital invertido de cada unidad; aporte = NOPAT de la unidad ÷ capital "
                              "de la empresa, de modo que Σ aportes + lo no asignado = ROIC de la empresa. Insumos agrícolas suma las plazas; "
                              "el stock y los proveedores se reparten por costo de insumos, por eso Granos casi no lleva capital propio."})
    r = _cache[k]
    if ej:
        return {**r, "ejercicios": [x for x in r["ejercicios"] if x["ej"] == int(ej)]}
    return r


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
        Route("/api/rentabilidad/plazas", envolver(lambda r: plazas(q(r, "ej")))),
        Route("/api/rentabilidad/unidades", envolver(lambda r: unidades(q(r, "ej")))),
        Route("/api/rentabilidad/cuentas", envolver(lambda r: cuentas(int(q(r, "ej")), q(r, "concepto")), 503)),
        Route("/api/rentabilidad/asientos", envolver(lambda r: asientos(int(q(r, "ej")), q(r, "cuenta"), q(r, "saldo") == "1"), 503)),
        Route("/api/rentabilidad/regenerar", api_regenerar, methods=["POST"]),
    ]
