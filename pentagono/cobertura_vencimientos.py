"""¿Alcanzan los fondos? Vencimiento a vencimiento, mes por mes (30/11/2026, pedido de JPR). Todo en USD.

Pregunta: con la caja operativa, los cheques de clientes que vencen y lo que se cobra de clientes, ¿se cubren las facturas de
proveedores que vencen más los sueldos, honorarios, servicios e impuestos del mes? Lo pasado es real; lo que viene, proyección.

FONDOS de cada mes
  Caja operativa      un mes de estructura (capital_empleado.py): en lo real, la caja operativa al cierre del mes anterior
                      (bancos y efectivo con tope en un mes de estructura); en la proyección, «meses de caja» × un mes de estructura.
  Valores en cartera  cheques, e-cheq y cupones de tarjeta de clientes (valores CH3/TAR) por su VENCIMIENTO. Pasado: todos los
                      recibidos que vencieron en el mes (también los endosados). Futuro: los que hoy siguen en cartera (IdStatus 1).
  Cobros de clientes  Pasado: lo cobrado de verdad sin cheque (transferencia, depósito, efectivo) por fecha del recibo, y lo
                      cobrado en granos (certificados CER) por fecha de recepción. Futuro: facturas y ND abiertas (lo facturado
                      menos lo aplicado) cobradas a N días de la factura (supuesto de JPR: 60) o a su vencimiento.
  Granos a cobrar     liquidaciones pendientes de corredores y exportadores (opcional; no entra en la regla de JPR).

OBLIGACIONES de cada mes
  Proveedores         facturas, liquidaciones y ND por su VENCIMIENTO. Pasado: todas las que vencieron (bruto), con las NC de
                      proveedores restando en su vencimiento. Futuro: lo facturado menos lo aplicado (abierto) — la regla que
                      cierra con Corteva; la cuenta corriente de Clarion (Importe_saldo) duplica partidas.
  Obligaciones del    estructura del mayor (gastos fijos, semifijos y variables, sin amortizaciones) SIN la parte que ya llega por
  mes                 factura de proveedor (medida cuenta por cuenta con los asientos de las facturas) y sin lo que no es caja
                      (incobrables, previsiones, rebajas y bonificaciones otorgadas). Queda: sueldos y cargas, impuestos y tasas,
                      y honorarios, servicios y gastos que no pasan por la cuenta corriente. Pasado: mayor de Clarion; desde el mes
                      en curso: presupuesto base EJ27 (plan_valor). Se pagan «desfase» meses después del devengo (sueldos e IIBB: 1).

Sólo lectura sobre Clarion (db.py). `generar()` lee y guarda pentagono/datos/cobertura_vencimientos.json; la pantalla aplica los
supuestos (días de cobro, meses de caja, desfase, vencidos) y el detalle se pide por mes y componente.
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
import threading
from collections import defaultdict

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
SAL = AQUI / "datos" / "cobertura_vencimientos.json"
DESDE = "2025-07-01"                 # inicio del EJ26: un año real completo antes del ejercicio en curso
FIN = "2027-06-30"
_lock = threading.Lock()
_mem: dict = {}

NO_CAJA = re.compile(r"INCOBRABLE|PREVISI|REBAJA|BONIFICACI|AMORTIZ|DIFERENCIA DE CAMBIO|DESVALORIZ", re.I)
IMPUESTO = re.compile(r"INGRESOS BRUTOS|IIBB|I\.B\.|IMPUEST|25413|TASA|SELLAD|SELLOS|\bITC\b|MUNICIPAL|DREI|HIGIENE|CONVENIO MULTI", re.I)
CAT_EST = {"sue": "Sueldos y cargas sociales", "imp": "Impuestos y tasas", "otr": "Honorarios, servicios y otros gastos sin factura de proveedor"}
FP_BANCO = ("DEP", "TRF", "EFE", "MB")


def _ym(s: str) -> str:
    return str(s)[:7]


def _f(x) -> float:
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


# ------------------------------------------------------------------ lectura de Clarion (sólo lectura)
def _leer_clarion(hoy: dt.date) -> dict:
    import db
    h = hoy.isoformat()
    tc0 = (dt.date.fromisoformat(DESDE) - dt.timedelta(days=60)).isoformat()
    q = {
        "tc": f"SELECT DATE_FORMAT(Fecha_Cotiza,'%Y-%m-%d') f, Cotizacion tc FROM monedas_cotiza WHERE IdMoneda=2 AND Cotizacion>0 "
              f"AND Fecha_Cotiza>='{tc0}' AND Fecha_Cotiza<='{h}' ORDER BY Fecha_Cotiza",
        # valores recibidos de clientes que vencieron (CH3/TAR) o entraron (transferencia, depósito, efectivo, granos) antes de hoy
        "valores_pasado": "SELECT v.IdFormaDePago fp, DATE_FORMAT(CASE WHEN v.IdFormaDePago IN ('CH3','TAR') THEN v.Fecha_Vence ELSE v.Fecha_Alta END,'%Y-%m-%d') f, "
                          "DATE_FORMAT(v.Fecha_Alta,'%Y-%m-%d') alta, CAST(v.NroValor AS CHAR) nro, v.Echeq eq, "
                          "ROUND(COALESCE(NULLIF(v.ImporteM1,0),v.Importe),2) ars, TRIM(c.Razon_Social) nom, v.IdCliente cli "
                          "FROM valores v LEFT JOIN clientes c ON c.IdCliente=v.IdCliente "
                          "WHERE v.IdCliente>0 AND v.IdStatus<>0 AND v.IdFormaDePago IN ('CH3','TAR','DEP','TRF','EFE','MB','CER') "
                          f"AND v.Fecha_Alta>=DATE_SUB('{DESDE}',INTERVAL 400 DAY) "
                          f"AND (CASE WHEN v.IdFormaDePago IN ('CH3','TAR') THEN v.Fecha_Vence ELSE v.Fecha_Alta END) BETWEEN '{DESDE}' AND DATE_SUB('{h}',INTERVAL 1 DAY)",
        # cheques y cupones que hoy siguen en cartera (los vencidos sin depositar ya están en su mes del pasado)
        "cartera": "SELECT v.IdFormaDePago fp, DATE_FORMAT(v.Fecha_Vence,'%Y-%m-%d') f, DATE_FORMAT(v.Fecha_Alta,'%Y-%m-%d') alta, "
                   "CAST(v.NroValor AS CHAR) nro, v.Echeq eq, ROUND(COALESCE(NULLIF(v.ImporteM1,0),v.Importe),2) ars, TRIM(c.Razon_Social) nom, v.IdCliente cli "
                   "FROM valores v LEFT JOIN clientes c ON c.IdCliente=v.IdCliente "
                   f"WHERE v.IdFormaDePago IN ('CH3','TAR') AND v.IdStatus=1 AND v.Fecha_Vence>='{h}' AND v.Fecha_Vence<=DATE_ADD('{h}',INTERVAL 730 DAY)",
        # partidas abiertas de clientes (cuenta corriente, la misma regla que la foto de Tesorería y que cierra con el mayor): fecha
        # de la factura y vencimiento. «Lo facturado menos lo aplicado» de cbtes duplica (78 M contra 38 M del mayor al 30/11/2026).
        "clientes": "SELECT t.IdTransaccion id, t.TipoCbte tcb, CAST(t.NroCbte AS CHAR) nro, t.IdCliente cli, TRIM(c.Razon_Social) nom, "
                    "DATE_FORMAT(t.Fecha,'%Y-%m-%d') fe, DATE_FORMAT(t.Fecha_Vence,'%Y-%m-%d') fv, t.IdMoneda m, ROUND(t.Saldo,2) saldo, "
                    "ROUND(t.Importe,2) imp, ROUND(t.ImporteM2,2) imp_m2 FROM ctacte t LEFT JOIN clientes c ON c.IdCliente=t.IdCliente "
                    f"WHERE t.IdStatus=2 AND t.Saldo<>0 AND t.Fecha_Vence BETWEEN DATE_SUB('{h}',INTERVAL 180 DAY) AND DATE_ADD('{h}',INTERVAL 730 DAY)",
        # facturas, liquidaciones, ND y NC de proveedores que vencieron antes de hoy (bruto)
        "prov_pasado": "SELECT f.TipoCbte tcb, CAST(f.NroCbte AS CHAR) nro, DATE_FORMAT(f.Fecha_Vence,'%Y-%m-%d') f, DATE_FORMAT(f.Fecha,'%Y-%m-%d') fe, "
                       "f.IdProveedor prv, TRIM(p.Descripcion) nom, ROUND(-f.ImporteM2,2) usd, f.es_plan pl "
                       "FROM ctacte_prov f LEFT JOIN proveedores p ON p.IdProveedor=f.IdProveedor "
                       "WHERE f.NroRenglon=1 AND f.TipoCbte IN ('FC','LI','ND','NC') AND f.IdStatus IN (2,4) AND f.IdProveedor>0 AND f.ImporteM2<>0 "
                       f"AND f.Fecha_Vence BETWEEN '{DESDE}' AND DATE_SUB('{h}',INTERVAL 1 DAY)",
        # lo abierto de proveedores: facturado menos aplicado (la regla que cierra con Corteva; 36 meses)
        "prov_abierto": "SELECT f.idtransaccion id, f.TipoCbte tcb, CAST(f.NroCbte AS CHAR) nro, DATE_FORMAT(f.Fecha_Vence,'%Y-%m-%d') f, DATE_FORMAT(f.Fecha,'%Y-%m-%d') fe, "
                        "f.IdProveedor prv, MAX(TRIM(p.Descripcion)) nom, f.es_plan pl, "
                        "ROUND(ABS(f.ImporteM2) - COALESCE(SUM(CASE WHEN f.IdMoneda=2 THEN a.Importe ELSE a.Importe/NULLIF(a.CotizacionM2,0) END),0),2) usd "
                        "FROM ctacte_prov f LEFT JOIN proveedores p ON p.IdProveedor=f.IdProveedor "
                        "LEFT JOIN cbtes_aplica_val a ON a.IdTrans_Destino=f.idtransaccion AND a.IdStatus<>0 "
                        "WHERE f.NroRenglon=1 AND f.IdStatus<>0 AND f.IdProveedor>0 AND f.TipoCbte IN ('FC','LI','ND') AND f.ImporteM2<>0 "
                        f"AND f.Fecha>=DATE_SUB('{h}',INTERVAL 36 MONTH) "
                        "GROUP BY f.idtransaccion, f.TipoCbte, f.NroCbte, f.Fecha_Vence, f.Fecha, f.IdProveedor, f.es_plan, f.ImporteM2 HAVING usd>1",
        "corredores": "SELECT DATE_FORMAT(Fecha_Vence,'%Y-%m-%d') f, IdMoneda m, ROUND(SUM(Importe_saldo),2) imp, COUNT(*) n FROM ctacte_corredor "
                      "WHERE Importe_saldo<>0 AND IdStatus IN (2,4) AND Fecha_Vence>=DATE_SUB(CURDATE(),INTERVAL 180 DAY) GROUP BY 1,2",
        # 12 meses cerrados de facturación a clientes y de compras, con el plazo (mes de la factura → mes del vencimiento): miden cuánto
        # de la venta y del costo del presupuesto se factura (IVA, granos, variación de stock) y a qué plazo vence lo que se compre
        "plazo_cli": "SELECT DATE_FORMAT(Fecha,'%Y-%m') ymf, DATE_FORMAT(FecVenc,'%Y-%m') ymv, "
                     "ROUND(SUM(CASE WHEN TipoCbte='NC' THEN -ImporteTotalM2 ELSE ImporteTotalM2 END),2) usd FROM cbtes "
                     "WHERE TipoCbte IN ('FC','ND','NC') AND IDStatus<>0 AND IdCliente>0 "
                     f"AND Fecha>=DATE_SUB(DATE_FORMAT('{h}','%Y-%m-01'),INTERVAL 12 MONTH) AND Fecha<DATE_FORMAT('{h}','%Y-%m-01') GROUP BY 1,2",
        "plazo_prv": "SELECT TipoCbte tcb, DATE_FORMAT(Fecha,'%Y-%m') ymf, DATE_FORMAT(Fecha_Vence,'%Y-%m') ymv, ROUND(SUM(-ImporteM2),2) usd "
                     "FROM ctacte_prov WHERE NroRenglon=1 AND TipoCbte IN ('FC','LI','ND','NC') AND IdStatus IN (2,4) AND IdProveedor>0 "
                     f"AND Fecha>=DATE_SUB(DATE_FORMAT('{h}','%Y-%m-01'),INTERVAL 12 MONTH) AND Fecha<DATE_FORMAT('{h}','%Y-%m-01') GROUP BY 1,2,3",
        # parte de cada cuenta de gastos que llega por factura de proveedor (asientos de las facturas, USD)
        "gasto_por_factura": "SELECT p.CodCuenta cta, ROUND(SUM(i.ImporteM2DB-i.ImporteM2CR),2) usd FROM ctacte_prov f "
                             "JOIN asientos_items i ON i.IdTransaccion=f.idtransaccion JOIN asientos a ON a.Id=i.IdAsiento "
                             "JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta WHERE f.NroRenglon=1 AND f.TipoCbte IN ('FC','LI','ND','NC') "
                             f"AND f.IdStatus IN (2,4) AND f.IdProveedor>0 AND f.Fecha>='{DESDE}' AND f.Fecha<'{h}' AND a.IdStatus IN (2,4) "
                             "AND p.CodCuenta LIKE '5%' GROUP BY 1",
    }
    out = {}
    with db.Sesion() as s:
        for k, sql in q.items():
            out[k] = s.filas(sql)
    out["leido"] = dt.datetime.now().isoformat(timespec="seconds")
    return out


# ------------------------------------------------------------------ estructura: mayor y presupuesto
def _estructura(hoy: dt.date, gasto_fact: list) -> dict:
    """Obligaciones del mes que no llegan por factura de proveedor, por mes de devengo: {ym: {cat: usd}} y sus cuentas."""
    import base
    import extraer
    df = base.resultados(extraer.leer())
    ym_hoy = hoy.isoformat()[:7]
    g = df[(df.linea == "Gastos") & df.capa.isin(["GF", "GO", "GV"]) & (df.ym >= DESDE[:7])].copy()
    g["cod"] = g.cuenta.astype(str).str.strip()
    # parte facturada por proveedor de cada cuenta, medida en el mismo período
    led = (-g[g.ym < ym_hoy].groupby("cod").usd.sum())
    fac = {str(r["cta"]).strip(): _f(r["usd"]) for r in gasto_fact}
    parte = {c: max(0.0, min(1.0, fac.get(c, 0.0) / v)) if v > 1 else (1.0 if fac.get(c, 0.0) > 0 else 0.0) for c, v in led.items()}

    def cat(cod: str, des: str) -> str | None:
        if NO_CAJA.search(des or ""):
            return None
        if base.es_sueldo(cod, des):
            return "sue"
        if IMPUESTO.search(des or ""):
            return "imp"
        return "otr"
    real = g[g.ym < ym_hoy]
    meses: dict = defaultdict(lambda: defaultdict(float))
    cuentas: dict = defaultdict(lambda: defaultdict(float))
    excl = defaultdict(float)
    fact = defaultdict(float)
    for r in real.groupby(["ym", "cod", "detalle"]).usd.sum().reset_index().itertuples(index=False):
        v = -float(r.usd)
        k = cat(r.cod, r.detalle)
        if k is None:
            excl[r.ym] += v
            continue
        p = parte.get(r.cod, 0.0)
        fact[r.ym] += v * p
        meses[r.ym][k] += v * (1 - p)
        cuentas[r.ym][f"{k}|{r.cod} {r.detalle}"] += v * (1 - p)
    # parte media por categoría (para cuentas del presupuesto que no tienen historia)
    pc = defaultdict(lambda: [0.0, 0.0])
    for r in real.groupby(["cod", "detalle"]).usd.sum().reset_index().itertuples(index=False):
        k = cat(r.cod, r.detalle)
        if k:
            pc[k][0] += -float(r.usd) * parte.get(r.cod, 0.0)
            pc[k][1] += -float(r.usd)
    parte_cat = {k: (a / b if b > 0 else 0.0) for k, (a, b) in pc.items()}
    # presupuesto base EJ27 (miles de USD por mes): desde el mes en curso
    P = json.loads((RAIZ / "plan_valor" / "datos" / "presupuesto.json").read_text(encoding="utf-8"))
    pm = P["meses"]
    for capa in ("Gastos: fijo", "Gastos: semifijo y no recurrente", "Gastos: variable"):
        for x in P["cuentas"].get(capa) or []:
            cod, _, des = str(x["cuenta"]).partition(" ")
            k = cat(cod, des)
            for ym, v in zip(pm, x["mes"]):
                if ym < ym_hoy or v is None:
                    continue
                v = -float(v) * 1000
                if k is None:
                    excl[ym] += v
                    continue
                p = parte.get(cod, parte_cat.get(k, 0.0))
                fact[ym] += v * p
                meses[ym][k] += v * (1 - p)
                cuentas[ym][f"{k}|{cod} {des}"] += v * (1 - p)
    return {"meses": {m: dict(v) for m, v in meses.items()},
            "cuentas": {m: sorted(([k.split("|", 1)[0], k.split("|", 1)[1], round(v, 2)] for k, v in d.items() if abs(v) >= 1), key=lambda z: -z[2])
                        for m, d in cuentas.items()},
            "excluido": dict(excl), "por_factura": dict(fact), "parte_categoria": parte_cat,
            "fuente_real": "mayor de Clarion (base.resultados, gastos fijos, semifijos y variables)",
            "fuente_proy": f"presupuesto base EJ27 (plan_valor/datos/presupuesto.json, generado {P.get('generado', '')[:10]})"}


# ------------------------------------------------------------------ ventas y compras del presupuesto que todavía no tienen factura
def _lag(a: str, b: str) -> int:
    return (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7])


def _nuevas(hoy: dt.date, L: dict) -> dict:
    """Capa estimada: venta y costo del presupuesto base EJ27 de los meses posteriores al mes en curso, pasados a lo que se factura
    con la relación medida en los últimos 12 meses cerrados (facturado ÷ mayor), y el plazo real de las compras (distribución del mes
    de la factura al mes del vencimiento, ponderada por importe). Las ventas se cobran con la misma regla que lo abierto (N días o
    plazo medido de los clientes)."""
    import base
    import extraer
    ym_hoy = hoy.isoformat()[:7]
    df = base.resultados(extraer.leer())
    meses12 = sorted({r["ymf"] for r in L["plazo_cli"]} | {r["ymf"] for r in L["plazo_prv"]})
    v_led = df[(df.linea == "Ventas") & df.ym.isin(meses12)].usd.sum()
    c_led = -df[(df.linea == "Costo de ventas") & df.ym.isin(meses12)].usd.sum()
    fac_cli = sum(_f(r["usd"]) for r in L["plazo_cli"])
    fac_prv = sum(_f(r["usd"]) for r in L["plazo_prv"])
    rv = fac_cli / v_led if v_led > 0 else None
    rc = fac_prv / c_led if c_led > 0 else None
    lag_p, lag_c = defaultdict(float), defaultdict(float)
    for r in L["plazo_prv"]:
        if r["tcb"] != "NC" and r["ymv"]:
            lag_p[max(0, _lag(r["ymf"], r["ymv"]))] += _f(r["usd"])
    for r in L["plazo_cli"]:
        if r["ymv"]:
            lag_c[max(0, _lag(r["ymf"], r["ymv"]))] += max(_f(r["usd"]), 0.0)
    tp, tcl = sum(lag_p.values()), sum(lag_c.values())
    dist_p = {k: v / tp for k, v in sorted(lag_p.items())} if tp else {0: 1.0}
    dist_c = {k: v / tcl for k, v in sorted(lag_c.items())} if tcl else {0: 1.0}
    P = json.loads((RAIZ / "plan_valor" / "datos" / "presupuesto.json").read_text(encoding="utf-8"))
    pm, e = P["meses"], P["eerr"]["base"]["mes"]
    filas = []
    for i, ym in enumerate(pm):
        if ym <= ym_hoy:
            continue
        vta, cto = float(e["Ventas"][i]) * 1e6, -float(e["Costo de ventas"][i]) * 1e6
        filas.append({"ym": ym, "ventas_ppto": round(vta, 2), "costo_ppto": round(cto, 2),
                      "facturado_cli": round(vta * (rv or 0), 2), "facturado_prv": round(cto * (rc or 0), 2)})
    vto_prv = defaultdict(float)
    for f in filas:
        for k, w in dist_p.items():
            vto_prv[_mas_meses(f["ym"], k)] += f["facturado_prv"] * w
    return {"meses": filas, "relacion_ventas": rv, "relacion_compras": rc, "meses_medidos": [meses12[0], meses12[-1]] if meses12 else None,
            "ventas_mayor_12m": round(v_led, 2), "facturado_cli_12m": round(fac_cli, 2), "costo_mayor_12m": round(c_led, 2), "facturado_prv_12m": round(fac_prv, 2),
            "plazo_proveedores": {str(k): round(v, 4) for k, v in dist_p.items()}, "plazo_clientes": {str(k): round(v, 4) for k, v in dist_c.items()},
            "vto_proveedores": {k: round(v, 2) for k, v in sorted(vto_prv.items())},
            "fuente": f"presupuesto base EJ27 (plan_valor, generado {P.get('generado', '')[:10]}) × facturado ÷ mayor de 12 meses cerrados; "
                      "plazo real de las facturas de proveedores y clientes de esos 12 meses (Clarion)"}


# ------------------------------------------------------------------ armado
def generar() -> dict:
    import capital_empleado as CE
    import estado_mes
    hoy = dt.date.today()
    h = hoy.isoformat()
    L = _leer_clarion(hoy)
    tcd = {r["f"]: _f(r["tc"]) for r in L["tc"] if _f(r["tc"]) > 0}
    dias = sorted(tcd)
    tc_hoy = tcd[dias[-1]]

    def tc(f: str) -> float:                 # dólar del día (o el último cargado antes)
        if f in tcd:
            return tcd[f]
        import bisect
        i = bisect.bisect_right(dias, f) - 1
        return tcd[dias[max(i, 0)]]

    it: dict = defaultdict(list)             # comp -> [fecha, usd, contraparte, documento, sub]
    for r in L["valores_pasado"]:
        fp, f = r["fp"], r["f"]
        usd = _f(r["ars"]) / tc(f)
        if abs(usd) < 0.5:
            continue
        nom = r.get("nom") or f"Cliente {r.get('cli')}"
        if fp in ("CH3", "TAR"):
            sub = "cupon" if fp == "TAR" else ("echeq" if str(r.get("eq")) == "1" else "cheque")
            it["valores"].append([f, round(usd, 2), nom, f"{'Cupón' if fp == 'TAR' else 'E-cheq' if sub == 'echeq' else 'Cheque'} N° {r.get('nro')} · recibido {r.get('alta')}", sub])
        elif fp == "CER":
            it["granos_cer"].append([f, round(usd, 2), nom, f"Certificado de granos N° {r.get('nro')}", "cer"])
        else:
            it["cobros_banco"].append([f, round(usd, 2), nom, {"DEP": "Depósito", "TRF": "Transferencia", "EFE": "Efectivo", "MB": "Movimiento bancario"}[fp], fp.lower()])
    for r in L["cartera"]:
        fp = r["fp"]
        usd = _f(r["ars"]) / tc_hoy
        sub = "cupon" if fp == "TAR" else ("echeq" if str(r.get("eq")) == "1" else "cheque")
        it["valores"].append([r["f"], round(usd, 2), r.get("nom") or f"Cliente {r.get('cli')}",
                              f"{'Cupón' if fp == 'TAR' else 'E-cheq' if sub == 'echeq' else 'Cheque'} N° {r.get('nro')} · en cartera, recibido {r.get('alta')}", sub])
    cli = []                                 # [emisión, vencimiento, usd, cliente, documento]
    for r in L["clientes"]:
        imp, m2 = _f(r["imp"]), _f(r.get("imp_m2"))
        en_usd = str(r.get("m")) == "2" and m2 and abs(imp - m2) <= 0.01 * abs(imp or 1)    # importes guardados en dólares
        v = _f(r["saldo"]) / (1 if en_usd else tc_hoy)
        if abs(v) >= 1:
            fe = r["fe"] or r["fv"]
            cli.append([fe, r["fv"] or fe, round(v, 2), r.get("nom") or f"Cliente {r.get('cli')}", f"{r['tcb']} {r.get('nro')} del {fe}"])
    if sum(x[2] for x in cli) < 0:          # el saldo puede venir con signo contable invertido
        for x in cli:
            x[2] = -x[2]
    for r in L["prov_pasado"]:
        usd = _f(r["usd"])
        comp = "nc_prov" if r["tcb"] == "NC" else "proveedores"
        it[comp].append([r["f"], round(usd, 2), r.get("nom") or f"Proveedor {r.get('prv')}",
                         f"{r['tcb']} {r.get('nro')} del {r['fe']}" + (" · plan" if str(r.get("pl")) == "1" else ""), r["tcb"].lower()])
    prov_vencido = []
    for r in L["prov_abierto"]:
        fila = [r["f"], round(_f(r["usd"]), 2), r.get("nom") or f"Proveedor {r.get('prv')}",
                f"{r['tcb']} {r.get('nro')} del {r['fe']} · abierta" + (" · plan" if str(r.get("pl")) == "1" else ""), r["tcb"].lower()]
        (it["proveedores"] if r["f"] >= h else prov_vencido).append(fila)
    sg = -1 if sum(_f(r["imp"]) for r in L["corredores"]) < 0 else 1
    for r in L["corredores"]:
        if r["f"] < h:
            continue
        v = sg * _f(r["imp"]) / (1 if str(r.get("m")) == "2" else tc_hoy)
        it["corredores"].append([r["f"], round(v, 2), "Corredores y exportadores", f"Liquidaciones a cobrar ({r.get('n')} comprobantes)", "cor"])

    E = _estructura(hoy, L["gasto_por_factura"])
    N = _nuevas(hoy, L)
    # caja operativa (capital_empleado.py): real al cierre del mes anterior; un mes de estructura (último medido)
    CEd = CE.leer()
    ce = {m["ym"]: m["cierre"] for m in CEd["meses"]}
    ult_ce = max(m for m in ce if m < h[:7]) if ce else None
    un_mes = (ce[ult_ce].get("Un mes de estructura") if ult_ce else None)
    m_ctl = h[:7] if h[:7] in ce else ult_ce          # control de saldos: el mayor del mes en curso contra lo abierto de hoy

    # meses
    def ymas(ym: str, k: int) -> str:
        y, m = int(ym[:4]), int(ym[5:7]) + k
        while m > 12:
            y, m = y + 1, m - 12
        while m < 1:
            y, m = y - 1, m + 12
        return f"{y}-{m:02d}"
    meses, m = [], DESDE[:7]
    while m <= FIN[:7]:
        meses.append(m)
        m = ymas(m, 1)
    pres = estado_mes.ultimo_presentable()
    ym_hoy = h[:7]

    def estado(ym: str) -> str:
        return "real" if ym <= pres else "avance" if ym < ym_hoy else "en_curso" if ym == ym_hoy else "proyectado"
    agg: dict = {}
    for comp, filas in it.items():
        a = defaultdict(float)
        for x in filas:
            if DESDE <= x[0] <= FIN:
                a[x[0][:7]] += x[1]
        agg[comp] = {k: round(v, 2) for k, v in a.items()}
    caja = {}
    for ym in meses:
        ant = ymas(ym, -1)
        if ym <= ym_hoy and ant in ce:
            caja[ym] = round(ce[ant]["Caja operativa"] * 1e6, 2)
    # clientes abiertos por día (para mover el supuesto en la pantalla sin volver a leer)
    por_em, por_vt = defaultdict(float), defaultdict(float)
    for x in cli:
        por_em[x[0]] += x[2]
        por_vt[x[1]] += x[2]
    out = {
        "generado": dt.datetime.now().isoformat(timespec="seconds"), "leido": L["leido"], "hoy": h, "tc_hoy": tc_hoy,
        "ultimo_presentable": pres, "meses": [{"ym": ym, "estado": estado(ym)} for ym in meses],
        "agregado": agg, "caja_real": caja, "un_mes_estructura": round((un_mes or 0) * 1e6, 2), "un_mes_ym": ult_ce,
        "clientes_por_emision": sorted([k, round(v, 2)] for k, v in por_em.items()),
        "clientes_por_vencimiento": sorted([k, round(v, 2)] for k, v in por_vt.items()),
        "clientes_total": round(sum(x[2] for x in cli), 2),
        "prov_vencido_total": round(sum(x[1] for x in prov_vencido), 2), "prov_abierto_total": round(sum(x[1] for x in it["proveedores"] if x[0] >= h) + sum(x[1] for x in prov_vencido), 2),
        "cartera_total": round(sum(x[1] for x in it["valores"] if x[0] >= h), 2),
        "estructura": {k: v for k, v in E.items() if k != "cuentas"}, "categorias_estructura": CAT_EST, "nuevas": N,
        "control": {
            "proveedores_mayor": round(-(ce.get(m_ctl, {}).get("Proveedores") or 0) * 1e6, 2) if m_ctl else None,
            "clientes_mayor": round((ce.get(m_ctl, {}).get("Clientes") or 0) * 1e6, 2) if m_ctl else None,
            "cartera_mayor": round((ce.get(m_ctl, {}).get("Cheques de clientes en cartera") or 0) * 1e6, 2) if m_ctl else None,
            "mes_mayor": m_ctl},
        "fuentes": {
            "valores": "Clarion · valores CH3 (cheques y e-cheq) y TAR (cupones) de clientes, por vencimiento; en pesos (ImporteM1) al dólar del día",
            "cobros_banco": "Clarion · valores DEP, TRF, EFE y MB de los recibos de clientes, por fecha del recibo",
            "granos_cer": "Clarion · certificados de granos (CER) recibidos en cobranza, por fecha de recepción",
            "clientes": "Clarion · facturas y ND de clientes (cbtes) menos lo aplicado (cbtes_aplica_val), 24 meses",
            "proveedores": "Clarion · ctacte_prov FC, LI y ND por vencimiento; lo abierto = facturado menos aplicado (cbtes_aplica_val)",
            "nc_prov": "Clarion · notas de crédito de proveedores (ctacte_prov NC) por vencimiento",
            "corredores": "Clarion · ctacte_corredor, saldo pendiente por vencimiento",
            "estructura": E["fuente_real"] + "; " + E["fuente_proy"],
            "caja": "capital_empleado.py: caja operativa = bancos y efectivo con tope en un mes de estructura (12 meses ÷ 12)"},
    }
    detalle = {"items": {k: v for k, v in it.items()}, "clientes": cli, "prov_vencido": prov_vencido, "estructura_cuentas": E["cuentas"]}
    SAL.parent.mkdir(exist_ok=True)
    SAL.write_text(json.dumps({"resumen": out, "detalle": detalle}, ensure_ascii=False), encoding="utf-8")
    with _lock:
        _mem.clear()
        _mem.update(resumen=out, detalle=detalle, mtime=SAL.stat().st_mtime)
    return out


def _cargar() -> dict:
    with _lock:
        if _mem and SAL.exists() and _mem.get("mtime") == SAL.stat().st_mtime:
            return _mem
    if not SAL.exists():
        generar()
        return _mem
    d = json.loads(SAL.read_text(encoding="utf-8"))
    with _lock:
        _mem.clear()
        _mem.update(resumen=d["resumen"], detalle=d["detalle"], mtime=SAL.stat().st_mtime)
    return _mem


def _diario(M: dict) -> dict:
    """Comprobantes con fecha desde hoy, sumados por día (para la posición vencimiento a vencimiento) y la caja real de partida."""
    R, D = M["resumen"], M["detalle"]
    h = R["hoy"]
    out = {}
    for comp in ("valores", "proveedores", "nc_prov", "corredores"):
        a = defaultdict(float)
        for x in D["items"].get(comp, []):
            if h <= x[0] <= FIN:
                a[x[0]] += x[1]
        out[comp] = sorted([k, round(v, 2)] for k, v in a.items())
    disp = None
    try:                                     # bancos y efectivo reales (sin comitente) al último cierre del capital empleado
        import capital_empleado as CE
        ce = {m["ym"]: m["cierre"] for m in CE.leer()["meses"]}
        ult = max(m for m in ce if m < h[:7])
        disp = {"mes": ult, "usd": round((ce[ult].get("Disponibilidades sin comitente") or 0) * 1e6, 2)}
    except Exception:  # noqa: BLE001
        pass
    return {"diario": out, "disponible_real": disp}


def leer(rehacer: bool = False) -> dict:
    if rehacer:
        generar()
    M = _cargar()
    if "extra" not in M:
        M["extra"] = _diario(M)
    return {**M["resumen"], **M["extra"]}


def _mas_dias(f: str, n: int) -> str:
    return (dt.date.fromisoformat(f) + dt.timedelta(days=n)).isoformat()


def _mas_meses(ym: str, k: int) -> str:
    y, m = int(ym[:4]), int(ym[5:7]) + k
    while m > 12:
        y, m = y + 1, m - 12
    while m < 1:
        y, m = y - 1, m + 12
    return f"{y}-{m:02d}"


def detalle(mes: str, comp: str, dias: int = 60, modo: str = "dias", desfase: int = 1, vencidos: bool = False, dia: str = "") -> dict:
    """Comprobantes de un componente en un mes (o en un día, si viene «dia»): por contraparte y documento por documento (los 400 más grandes)."""
    if dia:
        mes = dia[:7]
    M = _cargar()
    R, D = M["resumen"], M["detalle"]
    h = R["hoy"]
    filas = []
    if comp == "clientes":
        for e, v, usd, nom, doc in D["clientes"]:
            f = _mas_dias(e, dias) if modo == "dias" else v
            if f < h:
                if not vencidos:
                    continue
                f = h
            if f[:7] == mes:
                filas.append([f, usd, nom, doc + (f" · vence {v}" if modo == "dias" else f" · factura del {e}")])
    elif comp == "prov_vencido":
        filas = [[x[0], x[1], x[2], x[3]] for x in D["prov_vencido"]] if mes == h[:7] else []
    elif comp in ("sue", "imp", "otr"):
        dev = _mas_meses(mes, -desfase)
        filas = [[dev, v, nom, CAT_EST[k] + f" · devengado en {dev}"] for k, nom, v in D["estructura_cuentas"].get(dev, []) if k == comp]
    else:
        filas = [[x[0], x[1], x[2], x[3]] for x in D["items"].get(comp, []) if x[0][:7] == mes]
    if dia and comp not in ("sue", "imp", "otr"):
        filas = [x for x in filas if x[0] == dia]
    por = defaultdict(lambda: [0.0, 0])
    for x in filas:
        por[x[2]][0] += x[1]
        por[x[2]][1] += 1
    filas.sort(key=lambda x: -abs(x[1]))
    return {"mes": mes, "comp": comp, "total": round(sum(x[1] for x in filas), 2), "n": len(filas),
            "por_contraparte": sorted(([k, round(v[0], 2), v[1]] for k, v in por.items()), key=lambda z: -abs(z[1]))[:60],
            "documentos": [[x[0], round(x[1], 2), x[2], x[3]] for x in filas[:400]],
            "fuente": (R["fuentes"].get(comp) or R["fuentes"]["estructura"] if comp in ("sue", "imp", "otr") else R["fuentes"].get(comp, ""))}


def rutas():
    import asyncio

    from starlette.requests import Request
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    def _j(d):
        return JSONResponse(json.loads(json.dumps({"ok": True, **d}, default=float)))

    async def api(r: Request):
        try:
            return _j(await asyncio.to_thread(leer, r.query_params.get("rehacer") == "1"))
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "error": f"{type(e).__name__}: {e}"}, status_code=500)

    async def api_det(r: Request):
        p = r.query_params
        try:
            d = await asyncio.to_thread(detalle, p.get("mes", ""), p.get("comp", ""), int(p.get("dias", 60)), p.get("modo", "dias"),
                                        int(p.get("desfase", 1)), p.get("vencidos") == "1", p.get("dia", ""))
            return _j(d)
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "error": f"{type(e).__name__}: {e}"}, status_code=500)
    return [Route("/api/pentagono/cobertura-vencimientos", api), Route("/api/pentagono/cobertura-vencimientos/detalle", api_det)]


if __name__ == "__main__":
    d = generar()
    A = d["agregado"]
    print("hoy", d["hoy"], "tc", d["tc_hoy"], "presentable", d["ultimo_presentable"], "un mes", d["un_mes_estructura"])
    print("control", d["control"], "clientes abiertos", d["clientes_total"], "prov abierto", d["prov_abierto_total"], "vencido", d["prov_vencido_total"],
          "cartera", d["cartera_total"])
    E = d["estructura"]["meses"]
    for m in d["meses"]:
        ym = m["ym"]
        g = lambda c: A.get(c, {}).get(ym, 0) / 1e6
        print(ym, m["estado"][:4], f"caja {d['caja_real'].get(ym, 0)/1e6:5.2f} val {g('valores'):5.2f} ban {g('cobros_banco'):5.2f} cer {g('granos_cer'):5.2f} "
              f"| prov {g('proveedores'):6.2f} nc {g('nc_prov'):6.2f} est " + " ".join(f"{k}:{E.get(ym, {}).get(k, 0)/1e6:4.2f}" for k in ("sue", "imp", "otr")))
