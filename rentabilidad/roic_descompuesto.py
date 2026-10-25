"""ROIC (proveedores como deuda) descompuesto en repetible y no repetible, con WACC variable por ejercicio.

WACC de cada ejercicio con la regla de la casa (costo_capital.py):
  Ke = Rf + βL·(1 − R²)·ERP + EMBI·1,52 + 3 % tamaño + 2 % iliquidez;  Kd banco = Rf + EMBI + 3 %;  proveedores = tasa implícita de la grilla.
  Pesos: el capital invertido K se financia primero con proveedores con costo, después con deuda bancaria y el resto con patrimonio.
  βL = βu·(1 + (1 − t)·D/E) con D = proveedores con costo + banco (ambos son deuda con costo).
"""
import json, os
import pandas as pd

D = os.environ.get("DESAB_BI_DATOS", r"C:/Users/j_p_r/jpr/desab-clarion-mcp/desab_bi/datos")
import os, pathlib
OUT = os.environ.get("ROIC_SALIDA") or str(pathlib.Path(__file__).parent / "roic_descompuesto.json")
T, BU, R2, LAMBDA_VOL, PRIMAS, SPREAD_PYME = 0.35, 0.80, 0.30, 1.52, 0.05, 0.03

# UST 10 años, promedio del ejercicio julio–junio (FRED DGS10); EJ26 estimado
RF = {2011: .0308, 2012: .0208, 2013: .0182, 2014: .0271, 2015: .0223, 2016: .0202, 2017: .0210, 2018: .0257,
      2019: .0274, 2020: .0133, 2021: .0111, 2022: .0193, 2023: .0354, 2024: .0430, 2025: .0426, 2026: .0420}
# Damodaran, ERP implícita al 1 de enero dentro del ejercicio; EJ26 = la de la 4.1
ERP = {2011: .0520, 2012: .0601, 2013: .0578, 2014: .0496, 2015: .0578, 2016: .0612, 2017: .0569, 2018: .0508,
       2019: .0596, 2020: .0520, 2021: .0472, 2022: .0424, 2023: .0594, 2024: .0460, 2025: .0433, 2026: .0420}

A = pd.read_csv(D + "/metricas/metricas_anuales.csv", sep=";", index_col=0).loc[2011:2026]
R = {a["ej"]: a for a in json.load(open(D + "/costo/resultado_repetible.json", encoding="utf-8"))["anual"]}
M = pd.read_csv(D + "/metricas/metricas_mensuales.csv", sep=";")
M["ej"] = M.mes.str[:4].astype(int) + (M.mes.str[5:7].astype(int) >= 7)
M["mm"] = M.mes.str[5:7].astype(int)
cor_d = M[(M.mm != 6) & (M.mes >= "2024-07")].groupby("ej").deuda_corteva_usd.mean()
cor_c = M[M.mes >= "2024-07"].groupby("ej").compras_corteva_usd.sum()
emb = pd.read_csv(D + "/macro/riesgo_pais_largo.csv")
emb["ej"] = emb.mes.str[:4].astype(int) + (emb.mes.str[5:7].astype(int) >= 7)
EMBI = (emb.groupby("ej").valor.mean() / 1e4).to_dict()

filas = []
for ej, a in A.iterrows():
    r = R[ej]
    # deuda con proveedores con costo (grilla: Corteva 60 días libres y 7,3 %; resto 6,2 % desde el día 0)
    cd = cor_d.get(ej, 0.0) if ej >= 2025 else 0.0
    Dc = cd - (min(cd, cor_c.get(ej, 0.0) * 60 / 365) if cd else 0.0)
    Do = a.proveedores - cd
    Dprov = Dc + Do
    I = 0.073 * Dc + 0.062 * Do
    i_prov = I / Dprov if Dprov else 0.0
    K = a.capital_empleado + Dprov

    # --- resultado, partido en causas (antes de impuestos, M USD)
    lic = r["licuacion"] or 0.0
    rep = {"Margen insumos a reposición": (a.ventas_insumos - a.costo_insumos) - r["tenencia"],
           "Margen granos": a.ventas_granos - a.costo_granos,
           "Servicios y bonificaciones": a.servicios_y_bonif,
           "Estructura (TC real de EJ26)": -(a.gastos_estructura + lic),
           "Financiación de proveedores": I}
    norep = {"Tenencia de stock": r["tenencia"], "Remedición en pesos": r["remedicion"],
             "Intereses en pesos": r["intereses"], "Licuación de estructura": lic}
    assert abs(sum(rep.values()) - I - r["repetible"]) < 1e-3, ej

    # --- WACC del ejercicio (Modigliani-Miller con deuda a tasa de mercado; la tasa baja del proveedor va aparte como subsidio)
    rf, erp, embi = RF[ej], ERP[ej], EMBI[ej]
    kd = rf + embi + SPREAD_PYME
    ku = rf + BU * (1 - R2) * erp + embi * LAMBDA_VOL + PRIMAS          # costo del negocio sin deuda
    if K > 0.5:
        d_prov = min(Dprov, K)
        d_banco = min(max(a.deuda_bancaria, 0), K - d_prov)
        e = K - d_prov - d_banco
    else:
        d_prov = d_banco = e = 0.0
    dk = (d_prov + d_banco) / K if K > 0.5 else None
    wacc = ku - T * kd * dk if K > 0.5 else None
    subsidio = (kd - i_prov) * (1 - T) * d_prov                          # lo que se ahorra frente a pedir esa deuda al mercado
    cargo = wacc * K if K > 0.5 else 0.0
    bl = ke = None

    nop_rep = sum(rep.values()) * (1 - T)
    nop_norep = sum(norep.values()) * (1 - T)
    pp = (lambda x: x * (1 - T) / K) if K > 0.5 else (lambda x: None)
    filas.append(dict(ej=ej, ventas=a.ventas_totales, K=K, Dprov=Dprov, banco=a.deuda_bancaria,
                      rep={k: pp(v) for k, v in rep.items()}, norep={k: pp(v) for k, v in norep.items()},
                      roic_rep=pp(sum(rep.values())), roic_norep=pp(sum(norep.values())),
                      roic=pp(sum(rep.values()) + sum(norep.values())),
                      margen_rep=nop_rep / a.ventas_totales, rotacion=a.ventas_totales / K if K > 0.5 else None,
                      dias=dict(cobro=a.deudores / a.ventas_totales * 365, stock=a.inventario / a.ventas_totales * 365,
                                bu=a.bienes_uso / a.ventas_totales * 365,
                                prov_libre=-(a.proveedores - Dprov) / a.ventas_totales * 365),
                      rf=rf, erp=erp, embi=embi, crp=embi * LAMBDA_VOL, beta=bl, ke=ke, kd=kd, i_prov=i_prov,
                      w_prov=d_prov / K if K > 0.5 else None, w_banco=d_banco / K if K > 0.5 else None,
                      w_eq=e / K if K > 0.5 else None, wacc=wacc, cargo=cargo, ku=ku, dk=dk, subsidio=subsidio,
                      nopat_aj=nop_rep + nop_norep, nopat_rep_aj=nop_rep,
                      eva=nop_rep + nop_norep - cargo + subsidio, eva_rep=nop_rep - cargo + subsidio, eva_sin_sub=nop_rep + nop_norep - cargo))

json.dump(filas, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)

f = lambda x, n=1: "n/c" if x is None else f"{100 * x:.{n}f}"
print("== ROIC = repetible + no repetible (%)")
for x in filas:
    print(f"EJ{x['ej'] % 100} K {x['K']:6.1f} | ROIC {f(x['roic'])} = rep {f(x['roic_rep'])} + norep {f(x['roic_norep'])} | margen rep {100 * x['margen_rep']:.2f} % rot {x['rotacion'] or 0:.2f}")
print("== repetible (pp)")
for x in filas:
    print(f"EJ{x['ej'] % 100} " + " | ".join(f"{k[:14]} {f(v)}" for k, v in x["rep"].items()))
print("== no repetible (pp)")
for x in filas:
    print(f"EJ{x['ej'] % 100} " + " | ".join(f"{k[:14]} {f(v)}" for k, v in x["norep"].items()))
print("== días sobre ventas")
for x in filas:
    print(f"EJ{x['ej'] % 100} " + " ".join(f"{k} {v:.0f}" for k, v in x["dias"].items()))
print("== WACC")
for x in filas:
    print(f"EJ{x['ej'] % 100} rf {f(x['rf'],2)} erp {f(x['erp'],2)} embi {x['embi']*1e4:.0f} crp {f(x['crp'])} ku {f(x['ku'])} kd {f(x['kd'])} iprov {f(x['i_prov'])} | prov {f(x['w_prov'],0)} banco {f(x['w_banco'],0)} eq {f(x['w_eq'],0)} | WACC {f(x['wacc'])} | ROIC {f(x['roic'])} rep {f(x['roic_rep'])} | cargo {x['cargo']:.2f} sub {x['subsidio']:.2f} | EVA {x['eva']:.2f} rep {x['eva_rep']:.2f} sinsub {x['eva_sin_sub']:.2f}")
print("sum EVA", round(sum(x["eva"] for x in filas), 2), "rep", round(sum(x["eva_rep"] for x in filas), 2))
