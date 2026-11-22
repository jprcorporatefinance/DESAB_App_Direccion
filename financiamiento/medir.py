"""Costo EFECTIVO de cada fuente de financiamiento de DESAB, medido en el ERP (20/11/2026).

Reemplaza dos supuestos del WACC del 09/11/2026:
  · bancos a «Rf + 2,8 pp» (7,0 %)           → tasa ponderada de la cartera real de préstamos (pbi_deuda_financiera),
                                                 con los préstamos a tasa 0 adentro (Industrial, Patagonia y otros).
  · proveedores: 53,9 % del saldo al 11,13 %  → tasa de cada plan de compra × saldo que financia cada plan; la tasa 11,13 % salía
                                                 de una regresión de precio contra días inestable (sus variantes daban 30 % y 46 %).

Proveedores, por plan (compras.IdCondCpra) y grupo (Corteva = proveedores 1, 37 y 7678):
  saldo equivalente del plan = Σ importe USD × días pactados ÷ 365   (lo que el plan financia en promedio en el ejercicio)
  tasa del plan               = mediana ponderada de los pares «mismo artículo, mismo proveedor, mismo mes»: precio financiado
                                contra precio de contado (≤ 40 días), anualizada; con menos de 10 pares se usa la del grupo.
  Tasa cero por contrato: Z42 (Corteva «FIN TASA CERO»). Sin financiación: contado, tarjetas, cheques, compensación.
  Los días que DESAB paga TARDE sobre lo pactado no tienen interés (no hay ND de intereses en el ERP): son saldo a 0 %.
  Costo efectivo de proveedores = Σ saldo equivalente × tasa ÷ saldo promedio de proveedores del balance.

Bancos: saldo y tasa por mes de la cartera; tasa efectiva del ejercicio = Σ saldo × tasa ÷ Σ saldo (julio–junio).
Ejercicios sin cartera (antes de jun-2025): Rf del ejercicio + el spread medido en EJ26 sobre Rf.

Uso: python -m financiamiento.medir [--extraer]   → financiamiento/datos/costo_financiamiento.json
"""
from __future__ import annotations

import collections
import json
import pathlib
import sys

AQUI = pathlib.Path(__file__).resolve().parent
DAT = AQUI / "datos"
CORTEVA = (1, 37, 7678)
COND_TASA_CERO = {33}                         # Z42 - FIN TASA CERO
COND_SIN_FINANCIACION = {1, 3, 4, 5, 13, 17, 18, 19, 20, 24, 28, 29, 11}   # contado, 7–15 días, tarjetas, cheques, compensación, dif. cambio
COND_NOMBRE = {1: "Contado", 2: "Cuenta corriente USD", 3: "Cta. cte. 7 días", 11: "Diferencia de cambio", 12: "Z05 Financiación Corteva",
               13: "Z11 Contado 30 días", 14: "Canje disponible", 15: "FW (canje futuro)", 17: "Compensación insumos", 18: "Tarjetas de terceros",
               20: "Cheques pesificados", 23: "Z01 FW futuro", 25: "30 días fecha de factura", 30: "Z35 Precancelable", 31: "Z07 Granos Plus",
               33: "Z42 Financiación tasa cero", 34: "Z30 Granos disponible 120", 36: "Z43 Precancelable", 37: "Z30 Granos disponible 90",
               38: "Z17 NERA (línea Galicia)", 39: "Z41 Financiación Corteva", 40: "Factoring"}
MIN_PARES = 10


def extraer():
    sys.path.insert(0, str(AQUI.parent))
    import clientes as C
    from clientes.analisis import _rows
    DAT.mkdir(exist_ok=True)
    q = {
        "prestamos": "SELECT DATE(Fecha_hasta) fh, Acreedor, Instrumento, Moneda, Tasa, Importe, FechaVto, Destino, IdProveedor FROM pbi_deuda_financiera",
        "precios": f"""
SELECT CASE WHEN c.IdProveedor IN {CORTEVA} THEN 'corteva' ELSE 'resto' END grp, c.IdProveedor prov, i.IdProducto art,
       DATE_FORMAT(c.Fecha,'%Y-%m') mes, YEAR(c.Fecha)+(MONTH(c.Fecha)>=7) ej, c.IdCondCpra cond,
       ROUND(GREATEST(DATEDIFF(c.Fecha_Vto,c.Fecha),0)/10)*10 dias, SUM(i.Cantidad) cant, SUM(i.Cantidad*i.Importe_UnitarioM2) usd
FROM comprasitems i JOIN compras c ON c.IdTransaccion=i.IdTransaccion
WHERE c.IdStatus<>0 AND c.TipoCbte='FC' AND c.IdMoneda=2 AND c.Fecha>='2021-07-01' AND i.Cantidad>0 AND i.Importe_UnitarioM2>0
GROUP BY grp, prov, art, mes, ej, cond, dias""",
        "flujo": f"""
SELECT YEAR(c.Fecha)+(MONTH(c.Fecha)>=7) ej, CASE WHEN c.IdProveedor IN {CORTEVA} THEN 'corteva' ELSE 'resto' END grp, c.IdCondCpra cond,
       SUM(c.ImporteTotalM2) usd, SUM(c.ImporteTotalM2*GREATEST(DATEDIFF(c.Fecha_Vto,c.Fecha),0)) usd_dias
FROM compras c WHERE c.IdStatus<>0 AND c.TipoCbte IN ('FC','LI') AND c.ImporteTotalM2>0 AND c.Fecha>='2021-07-01'
GROUP BY ej, grp, cond""",
    }
    for k, s in q.items():
        json.dump(_rows(C._ej_int, s, 300000), open(DAT / f"{k}.json", "w", encoding="utf-8"), ensure_ascii=False, default=str)


def _ej(fecha: str) -> int:
    return int(fecha[:4]) + (int(fecha[5:7]) >= 7)


def _mediana_pond(xs):
    xs = sorted(xs, key=lambda p: p["tasa"])
    tot, a = sum(p["w"] for p in xs), 0.0
    for p in xs:
        a += p["w"]
        if a >= tot / 2:
            return p["tasa"]
    return None


def tasas_por_plan() -> dict:
    """Pares precio financiado / precio contado → tasa anual por (grupo, plan), con la del grupo como respaldo."""
    P = json.load(open(DAT / "precios.json", encoding="utf-8"))
    g = collections.defaultdict(list)
    for r in P:
        r["pu"] = float(r["usd"]) / float(r["cant"])
        r["dias"] = float(r["dias"])
        g[(r["grp"], r["prov"], r["art"], r["mes"])].append(r)
    pares = []
    for k, L in g.items():
        ref = [x for x in L if x["dias"] <= 40]
        if not ref:
            continue
        c = min(ref, key=lambda x: x["dias"])
        for f in L:
            d = f["dias"] - c["dias"]
            if d < 60:
                continue
            ratio = f["pu"] / c["pu"]
            if 0.8 <= ratio <= 1.6:            # fuera de eso son cambios de lista o errores de carga, no plazo
                pares.append({"grp": k[0], "cond": int(f["cond"]), "tasa": ratio ** (365 / d) - 1, "w": float(f["usd"]) * d})
    out = {}
    for grp in ("corteva", "resto"):
        base = [p for p in pares if p["grp"] == grp]
        fin = [p for p in base if p["cond"] != 2] if grp == "corteva" else base
        out[(grp, "grupo")] = {"tasa": _mediana_pond(base), "pares": len(base)}
        out[(grp, "financiado")] = {"tasa": _mediana_pond(fin), "pares": len(fin)}
        for cond in sorted({p["cond"] for p in base}):
            xs = [p for p in base if p["cond"] == cond]
            out[(grp, cond)] = {"tasa": _mediana_pond(xs), "pares": len(xs)}
    return out


def tasa_plan(T: dict, grp: str, cond: int) -> tuple[float, str]:
    if cond in COND_TASA_CERO:
        return 0.0, "tasa cero por contrato"
    if cond in COND_SIN_FINANCIACION:
        return 0.0, "sin financiación"
    x = T.get((grp, cond))
    if x and x["pares"] >= MIN_PARES and x["tasa"] is not None:
        return max(x["tasa"], 0.0), f"{x['pares']} pares del plan"
    if grp == "corteva" and cond != 2:
        y = T[(grp, "financiado")]
        return max(y["tasa"], 0.0), f"planes financiados de Corteva ({y['pares']} pares; el plan tiene {x['pares'] if x else 0})"
    y = T[(grp, "grupo")]
    return max(y["tasa"], 0.0), f"todo el grupo ({y['pares']} pares)"


def medir(rf: dict | None = None, saldos: dict | None = None) -> dict:
    """rf: {ej: Rf}; saldos: {ej: {"proveedores": M USD, "deuda_bancaria": M USD}} (balance promedio de metricas_anuales)."""
    T = tasas_por_plan()
    F = json.load(open(DAT / "flujo.json", encoding="utf-8"))
    L = json.load(open(DAT / "prestamos.json", encoding="utf-8"))

    # bancos: cartera mes a mes
    mes = collections.defaultdict(lambda: {"saldo": 0.0, "interes": 0.0, "tasa0": 0.0, "detalle": []})
    for r in L:
        i, t = float(r["Importe"]) / 1000, float(r["Tasa"]) / 100       # la tabla viene en miles de USD
        m = mes[r["fh"][:7]]
        m["saldo"] += i
        m["interes"] += i * t
        m["tasa0"] += i if t == 0 else 0.0
        m["subsidiado"] = m.get("subsidiado", 0.0) + (i if t == 0 else 0.0)
        m["detalle"].append({"acreedor": r["Acreedor"], "instrumento": r["Instrumento"], "tasa": t, "saldo": round(i, 4), "vence": r["FechaVto"],
                             "destino": r.get("Destino") or "", "tasa_cero_corteva": t == 0 and "corteva" in (r.get("Destino") or "").lower()})
    bancos = {}
    for k, m in sorted(mes.items()):
        e = _ej(k + "-01")
        b = bancos.setdefault(e, {"meses": 0, "saldo": 0.0, "interes": 0.0, "tasa0": 0.0})
        b["meses"] += 1
        b["saldo"] += m["saldo"]
        b["interes"] += m["interes"]
        b["tasa0"] += m["tasa0"]
    ult = max(mes)
    for e, b in bancos.items():
        b["tasa"] = b["interes"] / b["saldo"] if b["saldo"] else None
        b["saldo_promedio"] = b["saldo"] / b["meses"]
        b["peso_tasa_cero"] = b["tasa0"] / b["saldo"] if b["saldo"] else None
    cartera_hoy = {"mes": ult, "saldo": round(mes[ult]["saldo"], 4), "tasa": mes[ult]["interes"] / mes[ult]["saldo"],
                   "tasa_cero": round(mes[ult]["tasa0"], 4), "prestamos": mes[ult]["detalle"]}

    # proveedores: plan por plan
    prov = {}
    for r in F:
        e, grp, cond = int(r["ej"]), r["grp"], int(r["cond"])
        t, fuente = tasa_plan(T, grp, cond)
        s = float(r["usd_dias"]) / 365 / 1e6
        p = prov.setdefault(e, {"planes": [], "saldo_pactado": 0.0, "interes": 0.0, "saldo_con_costo": 0.0, "corteva_saldo": 0.0, "corteva_interes": 0.0})
        p["planes"].append({"grupo": grp, "cond": cond, "plan": COND_NOMBRE.get(cond, f"cond {cond}"), "compras": float(r["usd"]) / 1e6,
                            "dias": float(r["usd_dias"]) / float(r["usd"]) if float(r["usd"]) else 0, "saldo_equivalente": s, "tasa": t, "fuente_tasa": fuente,
                            "interes": s * t})
        p["saldo_pactado"] += s
        p["interes"] += s * t
        p["saldo_con_costo"] += s if t > 0 else 0.0
        if grp == "corteva":
            p["corteva_saldo"] += s
            p["corteva_interes"] += s * t
    for e, p in prov.items():
        p["planes"].sort(key=lambda x: -x["saldo_equivalente"])
        sb = (saldos or {}).get(e, {}).get("proveedores")
        p["saldo_balance"] = sb
        base = max(sb or 0.0, p["saldo_pactado"])
        p["dias_tarde_sin_costo"] = max(base - p["saldo_pactado"], 0.0)
        p["tasa_efectiva"] = p["interes"] / base if base else None             # sobre TODO el saldo de proveedores
        p["tasa_con_costo"] = p["interes"] / p["saldo_con_costo"] if p["saldo_con_costo"] else None
        p["peso_con_costo"] = p["saldo_con_costo"] / base if base else None
        p["corteva_tasa"] = p["corteva_interes"] / p["corteva_saldo"] if p["corteva_saldo"] else None

    return {"bancos": bancos, "cartera_hoy": cartera_hoy, "proveedores": prov,
            "tasas_plan": {f"{k[0]}|{k[1]}": v for k, v in T.items()}}


if __name__ == "__main__":
    if "--extraer" in sys.argv:
        extraer()
    import pandas as pd
    A = pd.read_csv(r"C:/Users/j_p_r/jpr/desab-clarion-mcp/desab_bi/datos/metricas/metricas_anuales.csv", sep=";", index_col=0)
    S = {int(e): {"proveedores": float(a.proveedores), "deuda_bancaria": float(a.deuda_bancaria)} for e, a in A.iterrows()}
    R = medir(saldos=S)
    json.dump(R, open(DAT / "costo_financiamiento.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    for e, b in sorted(R["bancos"].items()):
        print(f"Bancos EJ{e % 100}: saldo prom {b['saldo_promedio']:.2f} M, tasa {b['tasa']:.2%}, tasa cero {b['peso_tasa_cero']:.0%} ({b['meses']} meses)")
    h = R["cartera_hoy"]
    print(f"Cartera {h['mes']}: {h['saldo']:.2f} M al {h['tasa']:.2%}, {h['tasa_cero']:.2f} M a tasa cero")
    for e, p in sorted(R["proveedores"].items()):
        print(f"Proveedores EJ{e % 100}: saldo balance {p['saldo_balance'] or 0:.2f}, pactado {p['saldo_pactado']:.2f}, interés {p['interes']:.2f} M → "
              f"efectiva {p['tasa_efectiva']:.2%}; con costo {p['saldo_con_costo']:.2f} M al {p['tasa_con_costo'] or 0:.2%}; Corteva {p['corteva_tasa'] or 0:.2%}")
    for k, v in R["tasas_plan"].items():
        print("  ", k, v)
