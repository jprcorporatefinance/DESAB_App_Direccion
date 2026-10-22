"""Lectura READ ONLY del ERP para bancos: cuentas bancarias, saldos y movimientos de libros, extractos ya cargados.

Cómo está guardado (relevado el 22/10/2026 en la réplica `gestion`):
  * `ban_ctas` (34 cuentas): IdBanco (código INTERNO del ERP, no el BCRA) + IdBan_Cta, NroCuenta, IdMoneda (1 $, 2 U$S) e
    IdCuentaDebitos = cuenta contable del banco (IdCuenta numérico, p. ej. 110102001004 = 1.1.01.02.001.004).
  * `bancos`: nombre de cada IdBanco (codigo_banco viene en 0: el código BCRA lo propone este módulo y se puede corregir).
  * Libros: `asientos_items` de la cuenta contable. Pesos en Debe/Haber; dólares en ImporteM2DB/ImporteM2CR.
    Asientos válidos IdStatus IN (2,4); se excluye el cierre (Tipo='0', 30/6). Desde 2017 la apertura del 1/7 es un asiento
    Tipo 'O' con concepto «APERTURA EJERCICIO …»: el saldo a una fecha es la suma desde el 1/7 del ejercicio (apertura incluida).
    Sumar toda la historia sin cierre duplica las aperturas (error que conviene evitar en otras apps).
  * `ban_movexcel`: extractos bancarios que Tesorería importa al ERP (línea por línea, desde 2024; GUID = concepto del banco).
    `ban_movexag` es la misma información agrupada por día y concepto, que es como el ERP la contabiliza.
  * `ban_ctas_mov`: libro banco del ERP (con Fecha_Conciliacion); `ban_ctas_conc` no trae saldos utilizables (Saldo=0, fechas 2200).
Nada de este archivo escribe en la base: todo pasa por db.Sesion (READ ONLY, sólo SELECT/WITH).
"""
from __future__ import annotations

import datetime as dt
import statistics

FILT = "a.IdStatus IN (2,4) AND a.Tipo<>'0'"
APERTURA = "(a.Tipo='O' AND a.Concepto LIKE 'APERTURA%')"

# Código BCRA propuesto para cada IdBanco interno del ERP (verificar con Tesorería; se puede corregir en el mapeo)
BCRA_POR_IDBANCO = {1: "014", 2: "011", 3: "007", 5: "072", 7: "093", 10: "017", 11: "150", 14: "034", 16: "299", 20: "285",
                    22: "016", 25: "330", 28: "020", 40: "027", 52: "044", 55: "338", 61: "322", 64: "015", 65: "007",
                    76: "285", 80: "191", 84: "007", 89: "254", 93: "319"}


def sesion():
    import db  # db.py de la plataforma (READ ONLY)
    return db.Sesion()


def id_a_cod(idc) -> str:
    s = str(int(float(idc))).zfill(12)
    return f"{s[0]}.{s[1]}.{s[2:4]}.{s[4:6]}.{s[6:9]}.{s[9:12]}"


def cod_a_id(cod: str) -> int:
    return int(str(cod).replace(".", ""))


def inicio_ej(fecha: dt.date) -> dt.date:
    return dt.date(fecha.year if fecha.month >= 7 else fecha.year - 1, 7, 1)


def _f(x) -> dt.date:
    return x if isinstance(x, dt.date) else dt.date.fromisoformat(str(x)[:10])


# ------------------------------------------------------------------ catálogos
def cuentas_erp(s) -> list[dict]:
    """Cuentas bancarias del ERP con su cuenta contable."""
    filas = s.filas(
        "SELECT b.IdBanco ib, b.IdBan_Cta ic, TRIM(b.NroCuenta) nro, b.Tipo_Cta tipo, b.IdMoneda m, TRIM(b.Descripcion) des, "
        "b.IdCuentaDebitos idc, TRIM(k.Descripcion) banco, TRIM(p.Descripcion) cdes "
        "FROM ban_ctas b LEFT JOIN bancos k ON k.IdBanco=b.IdBanco LEFT JOIN plan_cuentas p ON p.IdCuenta=b.IdCuentaDebitos "
        "ORDER BY b.IdBanco, b.IdBan_Cta")
    out = []
    for r in filas:
        idc = int(float(r["idc"] or 0))
        out.append({"erp_id": f"{r['ib']}-{r['ic']}", "id_banco": int(r["ib"]), "id_cta": int(r["ic"]), "numero": r["nro"] or "",
                    "moneda": "USD" if int(r["m"] or 1) == 2 else "ARS", "descripcion": r["des"] or "", "banco_erp": r["banco"] or "",
                    "bcra": BCRA_POR_IDBANCO.get(int(r["ib"])), "idcuenta": idc or None, "cod": id_a_cod(idc) if idc else None,
                    "cuenta_desc": r["cdes"] or ""})
    return out


def cuentas_contables(s) -> list[dict]:
    filas = s.filas("SELECT IdCuenta idc, CodCuenta cod, TRIM(Descripcion) des FROM plan_cuentas "
                    "WHERE (CodCuenta LIKE '1.1.01.02%' OR CodCuenta LIKE '1.1.03.03.008%') AND Nivel=6 ORDER BY CodCuenta")
    return [{"idcuenta": int(float(r["idc"])), "cod": r["cod"], "descripcion": r["des"],
             "moneda": "USD" if r["cod"].startswith(("1.1.01.02.002", "1.1.01.02.004")) else "ARS"} for r in filas]


def cuentas_por_id(s, ids) -> dict:
    ids = sorted({int(i) for i in ids if i})
    if not ids:
        return {}
    filas = s.filas(f"SELECT IdCuenta idc, CodCuenta cod, TRIM(Descripcion) des FROM plan_cuentas WHERE IdCuenta IN ({','.join(map(str, ids))})")
    return {int(float(r["idc"])): {"cod": r["cod"], "descripcion": r["des"]} for r in filas}


# ------------------------------------------------------------------ saldos de libros
def saldos_libros(s, ids, fecha) -> dict:
    """{IdCuenta: {'ARS': x, 'USD': y}} al cierre del día `fecha` (apertura del ejercicio + movimientos del ejercicio)."""
    ids = sorted({int(i) for i in ids if i})
    if not ids:
        return {}
    f = _f(fecha)
    filas = s.filas(
        f"SELECT i.IdCuenta idc, ROUND(SUM(i.Debe-i.Haber),2) ars, ROUND(SUM(i.ImporteM2DB-i.ImporteM2CR),2) usd "
        f"FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento WHERE i.IdCuenta IN ({','.join(map(str, ids))}) "
        f"AND i.Fecha BETWEEN '{inicio_ej(f)}' AND '{f}' AND {FILT} GROUP BY i.IdCuenta")
    out = {i: {"ARS": 0.0, "USD": 0.0} for i in ids}
    for r in filas:
        out[int(float(r["idc"]))] = {"ARS": float(r["ars"] or 0), "USD": float(r["usd"] or 0)}
    return out


def saldos_diarios_libros(s, idc: int, desde, hasta, moneda="ARS") -> list[dict]:
    """Saldo de libros al cierre de cada día con movimiento entre desde y hasta (y el saldo inicial)."""
    d0, d1 = _f(desde), _f(hasta)
    col = "i.ImporteM2DB-i.ImporteM2CR" if moneda == "USD" else "i.Debe-i.Haber"
    ini = saldos_libros(s, [idc], d0 - dt.timedelta(days=1)).get(int(idc), {}).get(moneda, 0.0)
    filas = s.filas(
        f"SELECT DATE_FORMAT(i.Fecha,'%Y-%m-%d') f, ROUND(SUM({col}),2) v FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento "
        f"WHERE i.IdCuenta={int(idc)} AND i.Fecha BETWEEN '{d0}' AND '{d1}' AND {FILT} GROUP BY i.Fecha ORDER BY i.Fecha")
    out, acc = [], ini
    # un cruce de ejercicio dentro del rango: la apertura ya está en el asiento del 1/7 y el cierre (Tipo 0) se excluyó
    for r in filas:
        f = r["f"]
        if f.endswith("-07-01"):
            acc = 0.0  # al 1/7 el saldo arranca de la apertura (incluida en la suma de ese día)
        acc += float(r["v"] or 0)
        out.append({"fecha": f, "saldo": round(acc, 2), "neto": float(r["v"] or 0)})
    return [{"fecha": (d0 - dt.timedelta(days=1)).isoformat(), "saldo": round(ini, 2), "neto": 0.0}] + out


# ------------------------------------------------------------------ movimientos de libros
def movimientos_libros(s, idc: int, desde, hasta, desglose: bool = True) -> list[dict]:
    """Renglones de la cuenta contable del banco (sin aperturas ni cierres), con importes en $ y U$S."""
    d0, d1 = _f(desde), _f(hasta)
    filas = s.filas(
        "SELECT i.IdAsiento ida, i.NroItem it, DATE_FORMAT(i.Fecha,'%Y-%m-%d') f, TRIM(i.Concepto) ci, TRIM(a.Concepto) ca, a.IdTransaccion idt, "
        "TRIM(a.Tipo_Cbte) tc, a.NroCbte nc, a.Suc_Cbte sc, a.Tipo_Asiento ta, i.IdCliente cli, i.IdProveedor prv, "
        "ROUND(i.Debe-i.Haber,2) ars, ROUND(i.ImporteM2DB-i.ImporteM2CR,2) usd, c.Nro_CUIT ncli, p.Nro_CUIT nprv, "
        "TRIM(c.Razon_Social) rcli, TRIM(p.Descripcion) rprv "
        "FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento "
        "LEFT JOIN clientes c ON c.IdCliente=i.IdCliente AND i.IdCliente>0 "
        "LEFT JOIN proveedores p ON p.IdProveedor=i.IdProveedor AND i.IdProveedor>0 "
        f"WHERE i.IdCuenta={int(idc)} AND i.Fecha BETWEEN '{d0}' AND '{d1}' AND {FILT} AND NOT {APERTURA} "
        "ORDER BY i.Fecha, i.IdAsiento, i.NroItem")
    out = []
    for r in filas:
        nid = r["ncli"] or r["nprv"] or 0
        try:
            nid = str(int(float(nid))) if nid and float(nid) > 0 else ""
        except Exception:
            nid = ""
        nro = ""
        if r["tc"] and r["nc"] and int(r["nc"] or 0) > 1:
            nro = f"{r['tc']}-{int(r['sc'] or 0):04d}-{int(r['nc']):08d}"
        out.append({"clave": f"{r['ida']}-{r['it']}", "ida": int(r["ida"]), "item": int(r["it"]), "fecha": r["f"],
                    "concepto": r["ci"] or r["ca"] or "", "asiento": r["ca"] or "", "tipo_cbte": r["tc"] or "", "comprobante": nro,
                    "manual": (r["ta"] or "") == "M", "ars": float(r["ars"] or 0), "usd": float(r["usd"] or 0), "cuit": nid,
                    "nombre": r["rcli"] or r["rprv"] or "", "idt": int(r["idt"] or 0)})
    return desglosar_depositos(s, idc, out) if desglose else out


def desglosar_depositos(s, idc: int, movs: list[dict]) -> list[dict]:
    """Una boleta de depósito (BD) se contabiliza en un solo renglón, pero el banco acredita cada cheque por separado.
    El libro banco del ERP (ban_ctas_mov) guarda un renglón por cheque con IdTransaccion_orig = la transacción de la BD:
    se reemplaza el renglón de la BD por sus cheques (clave «ida-item#k») cuando la suma coincide con el renglón."""
    ctas = s.filas(f"SELECT IdBanco ib, IdBan_Cta ic FROM ban_ctas WHERE IdCuentaDebitos={int(idc)}")
    cands = [m for m in movs if m["idt"] and m["ars"] > 0]
    if not ctas or not cands:
        return movs
    ids = sorted({m["idt"] for m in cands})
    filtro = " OR ".join(f"(IdBanco={int(c['ib'])} AND IdBan_Cta={int(c['ic'])})" for c in ctas)
    comp = {}
    for i in range(0, len(ids), 800):
        lote = ids[i:i + 800]
        for r in s.filas(f"SELECT IdTransaccion_orig o, IdTransaccion t, TRIM(Concepto) c, ROUND(Importe,2) imp FROM ban_ctas_mov "
                         f"WHERE IdTransaccion_orig IN ({','.join(map(str, lote))}) AND IdStatus>0 AND ({filtro}) ORDER BY IdTransaccion"):
            comp.setdefault(int(r["o"]), []).append(r)
    out = []
    for m in movs:
        cs = comp.get(m["idt"]) if m["idt"] and m["ars"] > 0 else None
        if not cs or len(cs) < 2 or abs(sum(float(c["imp"] or 0) for c in cs) - m["ars"]) > 0.05:
            out.append(m)
            continue
        for k, c in enumerate(cs, 1):
            imp = float(c["imp"] or 0)
            out.append({**m, "clave": f"{m['clave']}#{k}", "concepto": f"{c['c']} (BD {m['comprobante'] or m['asiento']})",
                        "ars": imp, "usd": round(m["usd"] * imp / m["ars"], 2) if m["ars"] else 0.0, "padre": m["clave"]})
    return out


# ------------------------------------------------------------------ extractos ya cargados en el ERP
def extracto_erp(s, id_banco: int, id_cta: int, desde, hasta) -> list[dict]:
    """Líneas del extracto bancario que Tesorería importó al ERP (ban_movexcel)."""
    d0, d1 = _f(desde), _f(hasta)
    filas = s.filas(
        "SELECT IdExcel ide, DATE_FORMAT(Fecha,'%Y-%m-%d') f, TRIM(Concepto) c, ROUND(Importe,2) imp, Nro_CUIT n, IdStatus st, "
        f"TRIM(GUID) g FROM ban_movexcel WHERE IdBanco={int(id_banco)} AND IdBan_Cta={int(id_cta)} "
        f"AND Fecha BETWEEN '{d0}' AND '{d1}' ORDER BY Fecha, IdExcel")
    out = []
    for r in filas:
        try:
            n = str(int(float(r["n"]))) if r["n"] and float(r["n"]) > 0 else ""
        except Exception:
            n = ""
        out.append({"id_erp": int(r["ide"]), "fecha": r["f"], "concepto": r["c"] or "", "importe": float(r["imp"] or 0),
                    "cuit": n, "estado_erp": int(r["st"] or 0), "codigo": r["g"] or ""})
    return out


def resumen_extractos_erp(s) -> list[dict]:
    return s.filas("SELECT IdBanco ib, IdBan_Cta ic, COUNT(*) n, DATE_FORMAT(MIN(Fecha),'%Y-%m-%d') desde, "
                   "DATE_FORMAT(MAX(Fecha),'%Y-%m-%d') hasta FROM ban_movexcel GROUP BY IdBanco, IdBan_Cta")


def tipo_cambio(s) -> float | None:
    """Mediana de las últimas 7 cotizaciones del dólar cargadas (mismo criterio que el flujo de fondos)."""
    try:
        r = s.filas("SELECT Cotizacion tc FROM monedas_cotiza WHERE IdMoneda=2 AND Cotizacion>0 AND Fecha_Cotiza<=CURDATE() "
                    "ORDER BY Fecha_Cotiza DESC LIMIT 7")
        v = [float(x["tc"]) for x in r if x["tc"]]
        return statistics.median(v) if v else None
    except Exception:
        return None
