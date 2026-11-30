"""Drill-down del WACC por categorías (27/11/2026), sólo lectura.

  /api/pentagono/wacc/prestamos?mes=AAAA-MM[&cero=1]
      Cartera de préstamos a fin de ese mes (pbi_deuda_financiera, financiamiento/datos/prestamos.json): por banco, con cada préstamo
      y las cuentas contables del banco (intereses 5.1.06.03.006.* y capital 2.1.01.04.001.*) para seguir a los asientos.
      cero=1: sólo los préstamos a tasa 0.
  /api/pentagono/wacc/proveedores?desde=AAAA-MM&hasta=AAAA-MM[&con=1|0][&prov=Id][&cond=Id]
      Compras del período (FC y LI en USD) por proveedor y plan de pago, con el saldo que financia cada plan (importe × días ÷ 365),
      la tasa medida del plan (financiamiento/medir.py) y el interés implícito. Con prov y cond: las facturas, con su asiento.
"""
from __future__ import annotations

import json
import pathlib

from starlette.concurrency import run_in_threadpool
from starlette.routing import Route

import nucleo as N

AQUI = pathlib.Path(__file__).resolve().parent
FIN = AQUI.parent / "financiamiento" / "datos"
CTA_INTERES = 510603006          # INTERESES PRESTAMOS <BANCO>
CTA_PRESTAMO = 210104001         # PRESTAMO BANCO <BANCO> U$S
ALIAS = {"SANTANDER": ("RIO",), "RIO": ("SANTANDER",), "FRANCES": ("BBVA",), "BBVA": ("FRANCES",), "PROVINCIA": ("BAPRO",)}


def _ym(v: str | None) -> str | None:
    return v if v and len(v) == 7 and v[4] == "-" and v.replace("-", "").isdigit() else None


def _cuentas_banco() -> list[dict]:
    from db import Sesion
    with Sesion() as s:
        return s.filas(f"""SELECT CAST(IdCuenta AS CHAR) cta, TRIM(Descripcion) cuenta FROM plan_cuentas
            WHERE IdCuenta BETWEEN {CTA_INTERES}000 AND {CTA_INTERES}999 OR IdCuenta BETWEEN {CTA_PRESTAMO}000 AND {CTA_PRESTAMO}999""")


def _cuenta_de(acreedor: str, instrumento: str, cuentas: list[dict], prefijo: int) -> dict | None:
    pal = [w for w in str(acreedor or "").upper().replace(".", " ").split() if len(w) >= 3 and w not in ("BANCO", "BCO", "S.A", "SA")]
    pal += [a for w in pal for a in ALIAS.get(w, ())]
    # primero las cuentas en dólares (los préstamos de la cartera son en U$S)
    cand = sorted([c for c in cuentas if c["cta"].startswith(str(prefijo))], key=lambda c: "U$S" not in c["cuenta"].upper())
    for c in cand:
        if any(w in c["cuenta"].upper() for w in pal):
            return c
    if "PAGAR" in str(instrumento or "").upper():
        return next((c for c in cand if "PAGAR" in c["cuenta"].upper()), None)
    return None


def prestamos(mes: str, cero: bool = False) -> dict:
    L = json.load(open(FIN / "prestamos.json", encoding="utf-8"))
    fechas = sorted({r["fh"][:7] for r in L})
    if not fechas:
        return {"mes": mes, "bancos": [], "aviso": "Sin cartera de préstamos registrada."}
    fh = max([f for f in fechas if f <= mes] or [fechas[0]])
    try:
        cuentas = _cuentas_banco()
    except Exception:          # sin base: igual se muestra la cartera
        cuentas = []
    por = {}
    for r in L:
        if r["fh"][:7] != fh:
            continue
        t = float(r.get("Tasa") or 0) / 100
        if cero and t != 0:
            continue
        i = float(r.get("Importe") or 0) / 1000          # la tabla viene en miles de USD → M USD
        b = por.setdefault(r["Acreedor"], {"acreedor": r["Acreedor"], "saldo": 0.0, "interes": 0.0, "n": 0, "prestamos": [], "instrumentos": set()})
        b["saldo"] += i; b["interes"] += i * t; b["n"] += 1; b["instrumentos"].add(r.get("Instrumento") or "")
        b["prestamos"].append({"instrumento": r.get("Instrumento"), "moneda": r.get("Moneda"), "tasa": t, "saldo": round(i, 4), "vence": r.get("FechaVto"),
                               "destino": r.get("Destino") or ""})
    out = []
    for b in por.values():
        ins = " ".join(sorted(b.pop("instrumentos")))
        b["tasa"] = b["interes"] / b["saldo"] if b["saldo"] else None
        b["cuenta_interes"] = _cuenta_de(b["acreedor"], ins, cuentas, CTA_INTERES)
        b["cuenta_prestamo"] = _cuenta_de(b["acreedor"], ins, cuentas, CTA_PRESTAMO)
        b["prestamos"].sort(key=lambda p: -p["saldo"])
        out.append(b)
    out.sort(key=lambda b: -b["saldo"])
    tot = sum(b["saldo"] for b in out)
    return N.limpio({"mes": mes, "foto": fh, "cero": cero, "saldo": tot, "tasa": (sum(b["interes"] for b in out) / tot) if tot else None, "bancos": out,
                     "fuente": "Cartera de deuda financiera del ERP (pbi_deuda_financiera) a fin de " + fh + "; importes en M USD."})


def proveedores(desde: str, hasta: str, con: str | None = None, prov: int | None = None, cond: int | None = None) -> dict:
    import sys
    sys.path.insert(0, str(AQUI.parent))
    from db import Sesion
    from financiamiento import medir as ME
    T = ME.tasas_por_plan()
    d0 = desde + "-01"
    y, m = int(hasta[:4]), int(hasta[5:7]) + 1
    d1 = f"{y + (m > 12)}-{(m - 1) % 12 + 1:02d}-01"
    cort = ",".join(str(x) for x in ME.CORTEVA)
    if prov is not None and cond is not None:
        sql = f"""SELECT c.IdTransaccion idtr, DATE_FORMAT(c.Fecha,'%Y-%m-%d') fecha, DATE_FORMAT(c.Fecha_Vto,'%Y-%m-%d') vence, c.TipoCbte tipo, c.Letra_Cbte letra, c.NroCbte nro,
            c.ImporteTotalM2 usd, GREATEST(DATEDIFF(c.Fecha_Vto,c.Fecha),0) dias, TRIM(pr.Descripcion) proveedor,
            (SELECT MIN(a.Id) FROM asientos a WHERE a.IdTransaccion=c.IdTransaccion AND a.IdStatus<>0) idasiento
            FROM compras c LEFT JOIN proveedores pr ON pr.IdProveedor=c.IdProveedor
            WHERE c.IdStatus<>0 AND c.TipoCbte IN ('FC','LI') AND c.ImporteTotalM2>0 AND c.Fecha>='{d0}' AND c.Fecha<'{d1}' AND c.IdProveedor={int(prov)} AND c.IdCondCpra={int(cond)}
            ORDER BY c.ImporteTotalM2 DESC LIMIT 800"""
        with Sesion() as s:
            ff = s.filas(sql)
        grp = "corteva" if int(prov) in ME.CORTEVA else "resto"
        t, fuente = ME.tasa_plan(T, grp, int(cond))
        for f in ff:
            f["usd"] = float(f["usd"] or 0)
            f["saldo_equivalente"] = f["usd"] * float(f["dias"] or 0) / 365
            f["interes"] = f["saldo_equivalente"] * t
        return N.limpio({"tipo": "facturas", "plan": ME.COND_NOMBRE.get(int(cond), f"cond {cond}"), "tasa": t, "fuente_tasa": fuente, "filas": ff, "n": len(ff)})
    sql = f"""SELECT c.IdProveedor prov, MAX(TRIM(pr.Descripcion)) proveedor, c.IdCondCpra cond, SUM(c.ImporteTotalM2) usd,
        SUM(c.ImporteTotalM2*GREATEST(DATEDIFF(c.Fecha_Vto,c.Fecha),0)) usd_dias, COUNT(*) n
        FROM compras c LEFT JOIN proveedores pr ON pr.IdProveedor=c.IdProveedor
        WHERE c.IdStatus<>0 AND c.TipoCbte IN ('FC','LI') AND c.ImporteTotalM2>0 AND c.Fecha>='{d0}' AND c.Fecha<'{d1}'
        {f"AND c.IdProveedor={int(prov)}" if prov is not None else ""}
        GROUP BY c.IdProveedor, c.IdCondCpra"""
    with Sesion() as s:
        ff = s.filas(sql)
    meses = (int(hasta[:4]) - int(desde[:4])) * 12 + int(hasta[5:7]) - int(desde[5:7]) + 1
    por = {}
    for f in ff:
        p, cd = int(f["prov"] or 0), int(f["cond"] or 0)
        grp = "corteva" if p in ME.CORTEVA else "resto"
        t, fuente = ME.tasa_plan(T, grp, cd)
        if con == "1" and t <= 0 or con == "0" and t > 0:
            continue
        usd = float(f["usd"] or 0) / 1e6
        # saldo equivalente del período: importe × días ÷ 365, llevado a un año (× 12 ÷ meses) para que sea un saldo promedio
        saldo = float(f["usd_dias"] or 0) / 365 / 1e6 * 12 / max(meses, 1)
        x = por.setdefault(p, {"prov": p, "proveedor": f["proveedor"] or f"Proveedor {p}", "grupo": grp, "compras": 0.0, "saldo": 0.0, "interes": 0.0, "n": 0, "planes": []})
        x["compras"] += usd; x["saldo"] += saldo; x["interes"] += saldo * t; x["n"] += int(f["n"] or 0)
        x["planes"].append({"cond": cd, "plan": ME.COND_NOMBRE.get(cd, f"cond {cd}"), "compras": usd, "dias": float(f["usd_dias"] or 0) / float(f["usd"]) if float(f["usd"] or 0) else 0,
                            "saldo": saldo, "tasa": t, "fuente_tasa": fuente, "interes": saldo * t, "n": int(f["n"] or 0)})
    out = sorted(por.values(), key=lambda x: -x["saldo"])
    for x in out:
        x["tasa"] = x["interes"] / x["saldo"] if x["saldo"] else 0.0
        x["planes"].sort(key=lambda z: -z["saldo"])
    return N.limpio({"tipo": "proveedores", "desde": desde, "hasta": hasta, "con": con, "filas": out[:200], "n": len(out),
                     "saldo": sum(x["saldo"] for x in out), "interes": sum(x["interes"] for x in out),
                     "metodo": "Saldo que financia cada plan = Σ importe USD × días pactados ÷ 365, anualizado al período; tasa del plan medida con pares "
                               "precio financiado contra contado (financiamiento/medir.py). Los días que DESAB paga tarde no tienen interés."})


async def api_prestamos(r):
    q = r.query_params
    try:
        mes = _ym(q.get("mes"))
        if not mes:
            raise ValueError("Mes inválido (AAAA-MM).")
        return N.ok(**(await run_in_threadpool(prestamos, mes, q.get("cero") == "1")))
    except Exception as e:
        return N.err(e)


async def api_proveedores(r):
    q = r.query_params
    try:
        d, h = _ym(q.get("desde")), _ym(q.get("hasta"))
        if not d or not h:
            raise ValueError("Período inválido (AAAA-MM).")
        prov = int(q["prov"]) if (q.get("prov") or "").isdigit() else None
        cond = int(q["cond"]) if (q.get("cond") or "").isdigit() else None
        return N.ok(**(await run_in_threadpool(proveedores, d, h, q.get("con"), prov, cond)))
    except Exception as e:
        return N.err(e, 503)


def rutas() -> list[Route]:
    return [Route("/api/pentagono/wacc/prestamos", api_prestamos), Route("/api/pentagono/wacc/proveedores", api_proveedores)]
