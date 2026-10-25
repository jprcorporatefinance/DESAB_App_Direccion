"""Serie mensual del Tablero Dirección desde el ERP: saldos al cierre de cada mes y resultados del mes, desde 2010.

Réplica del «Panel resumen» que Desab lleva a la Dirección (caja, inversiones, cuentas a cobrar y a pagar en dólares
y en pesos, stock propio, deuda financiera, créditos y pasivos fiscales, bienes de uso) y de sus hojas de ventas,
gastos y EBITDA. La lee la pestaña «Tablero Dirección» de la página de Estados financieros.

Criterios (los mismos del cotejo del 23/10/2026 contra los tableros 25-26 y 26-27 de Desab):
* Saldo de cada mes = movimientos del ejercicio, incluido el asiento de apertura, hasta el último día del mes
  (sin asientos de cierre). Al 30 de junio coincide con los saldos de cierre de los estados.
* Cuentas en dólares y rubros no monetarios (stock, bienes de uso): columna en dólares del ERP. Cuentas en pesos:
  saldo en pesos ÷ tipo de cambio oficial del último día del mes (tabla monedas_cotiza).
* Stock propio = existencias de distribución y combustibles − provisión de mercadería vendida pendiente de entrega.
* Deuda financiera en pesos = cheques de pago diferido emitidos (ajuste valores posdatados), como la trata Desab.

    python -m estados.direccion_hist
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import pathlib
import re

import nucleo as N
from . import erp

AQUI = pathlib.Path(__file__).resolve().parent
SALIDA = N.TRABAJO / "estados" / "direccion.json"
FILT = "a.IdStatus IN (2,4) AND a.Tipo<>'0'"
CACARS = ('1.1.03.01.001.003', '1.1.03.01.001.007', '1.1.03.01.001.009', '1.1.03.01.001.008', '1.1.03.01.005.007')


def _meses(a, b):
    y, m = a
    out = []
    while (y, m) <= b:
        out.append(f"{y}-{m:02d}")
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def _fallback(code, d):
    d = (d or "").upper()
    if code[0] == "4":
        if re.match(r"^4\.1\.0[12]\.0[12]", code): return "V"
        if re.match(r"^4\.1\.0(1\.04|1\.10|5\.03)", code): return "RF"
        if code.startswith("4.1.05"): return "CI"
        return "OI"
    if re.match(r"^5\.1\.0(1\.0[1-4]|1\.1[24]|2\.01|9\.10)", code): return "CV"
    if "AMORTIZ" in d: return "AM"
    if re.search("INTERES|BANCARI|FINANC", d): return "RF"
    if "GANANCIAS" in d: return "IG"
    if re.search("FLETE|INGRESOS BRUTOS|BONIFIC|COMISION", d): return "GV"
    if re.search("SUELDO|CONTRIB|ALQUILER|SEGURO|HONORARIO", d): return "GF"
    return "GO"


def construir(log=print) -> dict:
    log("Tablero Dirección: plan de cuentas y tipo de cambio…")
    plan = {r[0].strip(): (r[1] or "") for r in erp.filas("SELECT CodCuenta, Descripcion FROM plan_cuentas")}
    acc = json.loads((AQUI / "datos" / "mapeo_cuentas.json").read_text(encoding="utf-8"))["acc"]
    cot = sorted((str(r[0])[:10], float(r[1])) for r in erp.filas(
        "SELECT Fecha_Cotiza, Cotizacion FROM monedas_cotiza WHERE IdMoneda=2 AND Cotizacion>0"))

    def isusd(c):
        d = (plan.get(c) or "").upper()
        return bool(re.search(r"U\$S|U\$D|USD|DOLAR|D[OÓ]LARES|MONEDA EXTRANJERA", d)) or c.startswith(("1.1.01.02.002", "1.1.01.01.007", "1.1.01.02.004"))

    def ispeso(c):
        return bool(re.search(r"PESOS|(?<!U)\$", (plan.get(c) or "").upper()))

    def cls(c):
        if c.startswith("1.1.01"): return "CAJA"
        if c.startswith(("1.1.02", "1.1.03.03.008", "1.1.03.03.007", "1.1.04.03", "1.1.04.04", "1.1.04.05")): return "INV_CTE"
        if c.startswith("1.1.03.01"):
            return "CAC_ARS" if c.startswith(CACARS) or (not isusd(c) and ispeso(c) and not c.startswith(("1.1.03.01.003", "1.1.03.01.004"))) else "CAC_USD"
        if c.startswith("1.1.03.02"): return "CRED_FISC"
        if c.startswith("1.1.03"): return "OTROS_ACT"
        if c.startswith("1.1.04"): return "STOCK"
        if c.startswith(("1.2.01", "1.2.02", "1.2.03", "1.2.04")): return "BU"
        if c.startswith(("1.2.05", "1.2.06")): return "INV_MP"
        if c.startswith("1."): return "OTROS_ACT"
        if c.startswith("2.1.01.01.004.005"): return "DF_ARS"
        if c.startswith("2.1.01.01.004.006"): return "STOCK"
        if c.startswith("2.1.01.01"):
            return "CAP_USD" if (isusd(c) or c.startswith(("2.1.01.01.002", "2.1.01.01.004"))) and not ispeso(c) else "CAP_ARS"
        if c.startswith(("2.1.01.04", "2.2")): return "DF_USD" if isusd(c) else "DF_ARS"
        if c.startswith(("2.1.01.02", "2.1.01.03")): return "PAS_FISC"
        if c.startswith("2."): return "OTROS_PAS"
        return None

    log("Tablero Dirección: movimientos por cuenta y mes (toda la historia)…")
    mv = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0.0]))
    for fy, ym, c, ars, usd in erp.filas(
            "SELECT a.IdEjercicio, DATE_FORMAT(i.Fecha,'%Y-%m'), p.CodCuenta, ROUND(SUM(i.Debe-i.Haber),2), ROUND(SUM(i.ImporteM2DB-i.ImporteM2CR),2) "
            "FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta "
            f"WHERE {FILT} AND a.IdEjercicio>=2010 AND i.Fecha IS NOT NULL GROUP BY 1,2,3"):
        if not ym or fy is None:       # renglones sin fecha (hay dos en EJ2023, por cero)
            continue
        v = mv[(int(fy), ym)][c.strip()]
        v[0] += float(ars or 0); v[1] += float(usd or 0)

    hoy = dt.date.today()
    ult = (hoy.replace(day=1) - dt.timedelta(days=1)).strftime("%Y-%m")       # último mes completo
    fys = sorted({k[0] for k in mv})
    P, R, meses, TC = collections.defaultdict(list), collections.defaultdict(list), [], []
    KEYS = ["CAJA", "INV_CTE", "CAC_USD", "CAC_ARS", "STOCK", "INV_MP", "CAP_USD", "CAP_ARS", "DF_ARS", "DF_USD", "CRED_FISC",
            "OTROS_ACT", "PAS_FISC", "OTROS_PAS", "BU"]
    RK = ["V", "CV", "OI", "CI", "GV", "GF", "GO", "AM", "RF", "IG", "ag", "cb", "gr", "cyo", "GE", "V_Fitosanitarios", "V_Fertilizantes",
          "V_Semillas", "V_Varios", "CV_Fitosanitarios", "CV_Fertilizantes", "CV_Semillas", "CV_Varios"]
    ci = 0
    for fy in fys:
        ms = [m for m in _meses((fy - 1, 7), (fy, 6)) if m <= ult]
        claves = sorted(k[1] for k in mv if k[0] == fy)
        if not claves or not ms:
            continue
        cum = collections.defaultdict(lambda: [0.0, 0.0])
        for j, ym in enumerate(ms):
            res = collections.defaultdict(float)
            for k in claves:
                dentro = k == ym or (j == 0 and k < ms[0]) or (ym == f"{fy}-06" and k > ym)
                if not dentro:
                    continue
                for c, (a, u) in mv[(fy, k)].items():
                    cum[c][0] += a; cum[c][1] += u
                    if c[0] in "45":
                        info = acc.get(c) or []
                        lin = info[1] if len(info) > 1 else _fallback(c, plan.get(c))
                        sub = info[2] if len(info) > 2 else None
                        x = -u
                        res[lin] += x
                        if lin == "V":
                            res["cb" if c.startswith("4.1.01.01.005") else "gr" if c.startswith("4.1.02") else "ag"] += x
                            if c.startswith("4.1.01.02"): res["cyo"] += x
                            res["V_" + (sub or "otros")] += x
                        if lin == "CV":
                            res["CV_" + (sub or "otros")] += x
                        if lin in ("GF", "GO", "AM") or (lin == "GV" and sub in ("Impuestos sobre ventas / transacciones", "Comisiones pagadas")):
                            res["GE"] += x
            if ym < "2010-04" or not any(cum.values()):
                continue
            while ci + 1 < len(cot) and cot[ci + 1][0][:7] <= ym:
                ci += 1
            tc = cot[ci][1] if cot and cot[ci][0][:7] <= ym else None
            if not tc:
                continue
            o, fis, pe = collections.defaultdict(float), 0.0, 0.0
            for c, (a, u) in cum.items():
                k = cls(c)
                if not k:
                    continue
                o[k] += (u if (isusd(c) or k in ("STOCK", "BU")) else a / tc) / 1e3
                if c.startswith("1.1.04.01"):
                    fis += u / 1e3
                if c.startswith("2.1.01.01.004.006"):
                    pe += u / 1e3
            meses.append(ym); TC.append(tc)
            for k in KEYS:
                P[k].append(round(o[k], 1))
            P["STOCK_FIS"].append(round(fis, 1)); P["PEND_ENT"].append(round(pe, 1))
            for k in RK:
                R[k].append(round(res.get(k, 0) / 1e3, 1))
    P["TC"] = TC
    out = {"m": meses, "p": dict(P), "r": dict(R), "generado": dt.datetime.now().astimezone().isoformat(timespec="seconds")}
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    tmp = SALIDA.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, separators=(",", ":")))
    tmp.replace(SALIDA)
    log(f"Tablero Dirección listo: {len(meses)} meses, de {meses[0]} a {meses[-1]}")
    return {"meses": len(meses)}


if __name__ == "__main__":
    construir()
