"""Estructura separada en gastos variables y fijos, y margen de contribución por ejercicio (pedido de JPR del 03/12/2026).

Hasta ahora «Estructura (TC real de EJ26)» del EVA oficial juntaba todo: sueldos y alquileres con IIBB, fletes y comisiones, que se mueven
con la venta. Este módulo los separa cuenta por cuenta.

Fuentes:
  · mayor de Clarion por cuenta de 12 dígitos y ejercicio (jul–jun), asientos NORMAL (sin cierre, apertura ni AXI), USD del ERP
    (ImporteM2): extracción del 03/12/2026 copiada en rentabilidad/datos/estructura_cuentas_ej.csv. Mismas cuentas que gastos_estructura
    de desab_bi (5103–5109 y 510105–510119, sin 510603 ni 510910). Control: la suma reproduce gastos_estructura ±3 %.
  · concepto de cada cuenta: DESAB_cierre/config/gestion/asignaciones.csv (columna contab); las cuentas viejas sin asignación toman el
    concepto más frecuente de su grupo de 9 dígitos y, si no, de 6.
  · margen bruto, servicios y bonificaciones y la estructura a tipo de cambio real: rentabilidad/roic_descompuesto.json (EVA oficial).

Clasificación (concepto → tipo):
  variable: fletes y manipuleos, IIBB, servicio de logística, bonificaciones otorgadas, impuestos y tasas (seguridad e higiene, ley 25.413),
            comisiones pagadas, incobrables, sellados, gastos bancarios, interés por pronto pago, ajustes de stock, combustibles;
  fijo:     el resto (sueldos y cargas, honorarios, servicios internos de gestión, amortizaciones, alquileres, mantenimiento, TIC, etc.);
  otros:    diferencia de cambio, impuesto a las ganancias y cuentas sin concepto (se suman a los fijos y se informan aparte).
Los variables se toman en USD del ejercicio (se mueven con la venta); los fijos son la estructura del EVA oficial a tipo de cambio real
de EJ26 menos los variables, así la suma no cambia y el NOPAT repetible es el mismo.

Uso: python -X utf8 rentabilidad/estructura_variable.py  → rentabilidad/estructura_variable.json
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd

AQUI = pathlib.Path(__file__).resolve().parent
F_MAYOR = AQUI / "datos" / "estructura_cuentas_ej.csv"
F_ASIG = AQUI.parents[1] / "DESAB_cierre" / "config" / "gestion" / "asignaciones.csv"
F_ROIC = AQUI / "roic_descompuesto.json"
SALIDA = AQUI / "estructura_variable.json"
T = 0.35

VARIABLES = {"FLETES Y MANIPULEOS", "IIBB", "SERVICIO LOGISTICA - GESTION", "BONIF. OTORGADAS", "IMPUESTOS Y TASAS", "COMISIONES PAGADAS",
             "INCOBRABLES", "SELLADOS", "GASTOS BANCARIOS", "INTERES PRONTO PAGO", "AJUSTES DE STOCK", "COMBUSTIBLES Y LUBRICANTES"}
OTROS = {"DIFERENCIA DE CAMBIO", "IMP A LAS GANANCIAS", "SIN MAPEO"}


def _conceptos() -> dict:
    a = pd.read_csv(F_ASIG, dtype=str)
    a["c12"] = a.cod.str.replace(".", "", regex=False)
    a = a[a.contab.notna() & (a.contab.str.strip() != "")]
    m12 = a.set_index("c12").contab.to_dict()
    may = lambda k: a.assign(p=a.c12.str[:k]).groupby("p").contab.agg(lambda s: s.value_counts().index[0]).to_dict()
    return {"12": m12, "9": may(9), "6": may(6)}


def calcular() -> dict:
    d = pd.read_csv(F_MAYOR, sep=";", dtype={"cuenta": str})
    d = d[d.clase_as == "NORMAL"].copy()
    M = _conceptos()
    d["concepto"] = d.cuenta.map(lambda c: M["12"].get(c) or M["9"].get(c[:9]) or M["6"].get(c[:6]) or "SIN MAPEO")
    d["tipo"] = np.where(d.concepto.isin(VARIABLES), "variable", np.where(d.concepto.isin(OTROS), "otros", "fijo"))
    R = {r["ej"]: r for r in json.loads(F_ROIC.read_text(encoding="utf-8"))}
    filas = []
    for ej, g in d.groupby("ej"):
        if ej not in R or ej < 2013:
            continue
        r = R[ej]; K = r["K"]; V = float(r["ventas"])
        pre = lambda k, grp="rep": (r[grp].get(k) or 0.0) * K / (1 - T)
        est_mod = -pre("Estructura (TC real de EJ26)")
        var = float(g[g.tipo == "variable"].mov_usd.sum()) / 1e6
        otr = float(g[g.tipo == "otros"].mov_usd.sum()) / 1e6
        fij_nom = float(g[g.tipo == "fijo"].mov_usd.sum()) / 1e6
        fijo = est_mod - var                                   # fijos a tipo de cambio real de EJ26 (incluye «otros»)
        mb_ins, mb_gra, serv, fin = pre("Margen insumos a reposición"), pre("Margen granos"), pre("Servicios y bonificaciones"), pre("Financiación de proveedores")
        contrib = mb_ins + mb_gra + serv - var
        por_conc = g.groupby(["tipo", "concepto"]).mov_usd.sum().div(1e6).round(4)
        filas.append({
            "ej": int(ej), "ventas": V, "margen_insumos": mb_ins, "margen_granos": mb_gra, "servicios_bonif": serv,
            "variables": var, "fijos": fijo, "fijos_nominal": fij_nom, "otros_nominal": otr, "estructura_modelo": est_mod,
            "control_mayor_vs_modelo_nominal": var + fij_nom + otr,
            "contribucion": contrib, "margen_contribucion": contrib / V, "variables_pct": var / V, "fijos_pct": fijo / V,
            "financiacion_proveedores": fin, "repetible_antes_imp": contrib - fijo + fin,
            "nopat_rep_control": (contrib - fijo + fin) * (1 - T), "nopat_rep_oficial": r["nopat_rep_aj"],
            "conceptos": {f"{t}|{c}": v for (t, c), v in por_conc.items()},
        })
    S = pd.DataFrame(filas)
    reg = {}
    for c in ("variables", "fijos"):
        b, a = np.polyfit(S.ventas, S[c], 1)
        reg[c] = {"fijo": float(a), "por_usd_venta": float(b), "r": float(np.corrcoef(S.ventas, S[c])[0, 1]), "n": int(len(S))}
    out = {"serie": filas, "regresion": reg, "clasificacion": {"variables": sorted(VARIABLES), "otros": sorted(OTROS)},
           "fuente": "mayor de Clarion por cuenta (03/12/2026), asignaciones de gestión y EVA oficial", "control_nopat_max": float((S.nopat_rep_control - S.nopat_rep_oficial).abs().max())}
    SALIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    o = calcular()
    for x in o["serie"]:
        print(f"EJ{x['ej'] % 100} venta {x['ventas']:6.1f} contrib {x['contribucion']:5.2f} ({x['margen_contribucion'] * 100:4.1f}%) "
              f"variables {x['variables']:5.2f} ({x['variables_pct'] * 100:4.1f}%) fijos {x['fijos']:5.2f} ({x['fijos_pct'] * 100:4.1f}%) "
              f"NOPAT rep {x['nopat_rep_control']:5.2f} = oficial {x['nopat_rep_oficial']:5.2f}")
    print("regresiones", {k: {kk: round(vv, 4) for kk, vv in v.items()} for k, v in o["regresion"].items()}, "control", round(o["control_nopat_max"], 6))
