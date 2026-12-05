"""ROIC bruto descompuesto en repetible y no repetible, contra el WACC de todas las fuentes, por ejercicio (EJ11 a hoy).

Parámetros únicos desde el 29/11/2026 (regla M1): el Ke sale de parametros_capital.py, la misma tabla que la valuación y la
vara del costo de capital (βu 0,465, R² 0,48, βpaís 1,24, primas de tamaño 3 pp e iliquidez 2 pp en la tasa; antes βu 0,80 y
R² 0,30 sin βpaís ni primas). Rf, ERP y EMBI siguen siendo el promedio de cada ejercicio.
Metodología vigente desde el 20/11/2026: costo EFECTIVO de cada fuente medido en el ERP (financiamiento/medir.py).
  · Bancos: tasa ponderada de la cartera real de préstamos (pbi_deuda_financiera), con los préstamos a tasa 0 subsidiados por
    proveedores (Corteva vía Industrial y Nación, Atanor, Inzira) adentro. Sin cartera (antes de jun-2025): Rf + spread medido en EJ26.
  · Proveedores: cada plan de compra a su tasa (pares precio financiado/contado), Z42 a tasa cero, cuenta corriente de Corteva a 0 %,
    días pagados tarde sin interés. Antes de EJ22, el promedio medido EJ22–EJ26.
Metodología del 09/11/2026 (reemplazó la «regla de la casa» con primas de tamaño e iliquidez y riesgo país × 1,52):
  Fuentes (saldos promedio sin junio del ejercicio, M USD):
    patrimonio neto · deuda bancaria · proveedores que cobran interés dentro del precio · proveedores sin costo.
    Proveedores con interés = costo financiero implícito ÷ tasa implícita (EJ26: 3,01 M ÷ 11,13 % = 27,07 M, 53,9 % del saldo);
    en los demás ejercicios se aplica la misma proporción y la misma tasa (supuesto declarado: la tasa sólo se midió en EJ26).
  Costos:
    Ke = Rf + βL·(1 − R²)·ERP + EMBI          (riesgo país una sola vez, sin multiplicador ni primas de tamaño/iliquidez)
    βL = βu·(1 + (1 − t)·bancos ÷ patrimonio)  (βu 0,80; D/E acotado a [0; 3])
    Kd bancos = Rf + 2,8 pp                    (spread de hoy: 7,0 % de mercado − 4,2 % de Rf; DESAB toma dólares debajo del soberano)
    Proveedores con interés = 11,13 % (tasa implícita medida en el ERP) · proveedores sin costo = 0 %
  WACC = Σ peso × costo × (1 − t si es deuda).   WACC de fuentes con costo = el mismo numerador ÷ (PN + bancos + proveedores con interés).
  Capital bruto K = deudores + inventario + bienes de uso + un mes de estructura (caja operativa): los proveedores son fuente, no se restan.
  ROIC = (resultado + interés implícito de proveedores) × (1 − t) ÷ K;  EVA = NOPAT − WACC × K.  (Ya no hay «subsidio»: cada proveedor está a su costo.)
Provisión de rebates al cierre (25/11/2026): los renglones sin proveedor de 4.1.06.01 (provisión de fin de mes que se revierte el
mes siguiente) salen de «Servicios y bonificaciones» y van a lo no repetible (calendario), desde jun-2018. La misma regla que el motor
del Pentágono (pentagono/motor.py, provision_mensual), para que el ROIC repetible anual y el de 12 meses a junio coincidan.
Riesgo país: EMBI Argentina mensual (ArgentinaDatos, la misma serie que usa el motor de BI; la API del BCRA no publica riesgo país), promedio julio–junio.
"""
import json, os, pathlib
import pandas as pd

D = os.environ.get("DESAB_BI_DATOS") or str(pathlib.Path(__file__).resolve().parents[1].parent / "desab-clarion-mcp" / "desab_bi" / "datos")
OUT = os.environ.get("ROIC_SALIDA") or str(pathlib.Path(__file__).parent / "roic_descompuesto.json")
import sys as _s
_s.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import parametros_capital as PC
PAR = PC.valores()
T, BU, R2 = PAR["T"], PAR["beta_u"], PAR["r2"]
SPREAD_BANCO = 0.028          # 7,0 % de mercado (09/11/2026) − Rf de EJ26
TASA_PROV_ANTERIOR = 0.111303  # regresión precio vs días del 30/10/2026 (inestable: sus variantes daban 30 % y 46 %); ya no se usa
DE_MAX = 3.0
FIN = json.load(open(pathlib.Path(__file__).resolve().parents[1] / "financiamiento" / "datos" / "costo_financiamiento.json", encoding="utf-8"))
BANCO_MED = {int(e): b for e, b in FIN["bancos"].items() if b.get("meses", 0) >= 12}
PROV_MED = {int(e): p for e, p in FIN["proveedores"].items() if p.get("saldo_balance")}

# UST 10 años, promedio del ejercicio julio–junio (FRED DGS10); EJ26 estimado
RF = {2011: .0308, 2012: .0208, 2013: .0182, 2014: .0271, 2015: .0223, 2016: .0202, 2017: .0210, 2018: .0257,
      2019: .0274, 2020: .0133, 2021: .0111, 2022: .0193, 2023: .0354, 2024: .0430, 2025: .0426, 2026: .0420}
# Damodaran, ERP implícita al 1 de enero dentro del ejercicio
ERP = {2011: .0520, 2012: .0601, 2013: .0578, 2014: .0496, 2015: .0578, 2016: .0612, 2017: .0569, 2018: .0508,
       2019: .0596, 2020: .0520, 2021: .0472, 2022: .0424, 2023: .0594, 2024: .0460, 2025: .0433, 2026: .0420}

A = pd.read_csv(D + "/metricas/metricas_anuales.csv", sep=";", index_col=0).loc[2011:2026]
R = {a["ej"]: a for a in json.load(open(D + "/costo/resultado_repetible.json", encoding="utf-8"))["anual"]}
emb = pd.read_csv(D + "/macro/riesgo_pais_largo.csv")
emb["ej"] = emb.mes.str[:4].astype(int) + (emb.mes.str[5:7].astype(int) >= 7)
EMBI = (emb.groupby("ej").valor.mean() / 1e4).to_dict()

SPREAD_MED = {e: b["tasa"] - RF[e] for e, b in BANCO_MED.items()}
SPREAD_BANCO_MED = SPREAD_MED.get(2026, SPREAD_BANCO)
_pm = [PROV_MED[e] for e in sorted(PROV_MED) if 2022 <= e <= 2026]
PESO_CON_PROM = sum(p["peso_con_costo"] for p in _pm) / len(_pm)
TASA_CON_PROM = sum(p["tasa_con_costo"] for p in _pm) / len(_pm)


def costo_bancos(ej, rf):
    if ej in BANCO_MED:
        return BANCO_MED[ej]["tasa"], "cartera real de préstamos"
    return rf + SPREAD_BANCO_MED, "Rf + spread medido en EJ26"


def costo_proveedores(ej):
    if ej in PROV_MED:
        p = PROV_MED[ej]
        return p["peso_con_costo"], p["tasa_con_costo"], "planes de compra del ejercicio"
    return PESO_CON_PROM, TASA_CON_PROM, "promedio medido EJ22–EJ26"

import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from pentagono import motor as _PM
_PV = _PM.provision_mensual()
K_PROV = _PM.K_PROV


def provision_ej(e):
    """Provisión neta de rebates del ejercicio (M USD), julio a junio, desde PROV_DESDE."""
    ms = [f"{e - 1}-{m:02d}" for m in range(7, 13)] + [f"{e}-{m:02d}" for m in range(1, 7)]
    return sum(_PV.get(m, 0.0) for m in ms if m >= _PM.PROV_DESDE) / 1e6


# 30/11/2026 (JPR, «pasalo a oficial»): capital EMPLEADO = usos = fuentes (capital_empleado.py), promedio de 12 meses a junio.
#   usos = caja operativa (un mes de estructura) + cheques en cartera + clientes + bienes de cambio + bienes de uso + otros créditos + posición de IVA
#          − proveedores (todos, también los con costo) − deudas fiscales y del giro − préstamos a tasa 0
#   fuentes = patrimonio + deuda financiera con costo − activos no operativos (excedente de caja, comitente, sociedades, UTE)
#   NOPAT = resultado operativo × (1 − t), SIN sumar el interés implícito de proveedores (queda dentro del costo: los proveedores son operativos).
#   WACC = (PN × Ke + deuda financiera × Kd medido × (1 − t)) ÷ (PN + deuda con costo): el interés de la cartera lo pagan los préstamos con costo.
# El capital bruto anterior (deudores + inventario + bienes de uso + un mes de estructura, proveedores dentro del WACC) queda como «_bruto».
import capital_empleado as _CE
_CEm = _CE.mensual()
_KE12 = _CEm["K usos"].rolling(12, min_periods=12).mean()
_T012 = (-_CEm["Préstamos a tasa 0"]).rolling(12, min_periods=12).mean()
# 01/12/2026 (JPR, «corregilo»): una sola fecha y una sola deuda. Bancos, proveedores con costo y patrimonio salen del MISMO promedio
# de 12 meses que el capital (antes: capital promedio con deuda y patrimonio de metricas_anuales) y el Ke se apalanca con bancos con
# costo + proveedores con costo sobre el PN operativo (antes: sólo bancos sobre el PN contable). Ver parametros_capital.costo_coherente.
_R12 = lambda c: _CEm[c].rolling(12, min_periods=12).mean()
_BC12, _PC12, _BT12 = _R12("Deudas financieras con costo"), _R12("Proveedores con costo"), _R12("Deudas financieras")
_PN12, _AF12 = _R12("Patrimonio neto"), -_R12("Activos no operativos")


def _v12(s, ej):
    v = s.get(f"{ej}-06")
    return float(v) if v is not None and pd.notna(v) else None

filas = []
for ej, a in A.iterrows():
    r = R[ej]
    prov = max(float(a.proveedores), 0.0)
    peso_con, tasa_prov, fuente_prov = costo_proveedores(ej)
    prov_con, prov_sin = prov * peso_con, prov * (1 - peso_con)
    coh = _v12(_PC12, ej) is not None and _v12(_KE12, ej) is not None
    if coh:                                                    # mismo promedio de 12 meses que el capital
        prov_con = _v12(_PC12, ej)
    I = prov_con * tasa_prov                                  # interés implícito dentro del costo de mercadería
    banco = max(float(a.deuda_bancaria), 0.0)
    pn = float(a.patrimonio)
    caja_op = float(a.gastos_estructura) / 12
    K_bruto = float(a.deudores) + float(a.inventario) + float(a.bienes_uso) + caja_op
    _k = _KE12.get(f"{ej}-06")
    K = float(_k) if _k is not None and pd.notna(_k) else K_bruto
    t0 = float(_T012.get(f"{ej}-06")) if pd.notna(_T012.get(f"{ej}-06", float("nan"))) else 0.0

    lic = r["licuacion"] or 0.0
    rep = {"Margen insumos a reposición": (a.ventas_insumos - a.costo_insumos) - r["tenencia"],
           "Margen granos": a.ventas_granos - a.costo_granos,
           "Servicios y bonificaciones": a.servicios_y_bonif - provision_ej(ej),
           "Estructura (TC real de EJ26)": -(a.gastos_estructura + lic),
           "Financiación de proveedores": I}        # proveedores con costo = fuente: su interés implícito sale del costo y va al WACC
    norep = {"Tenencia de stock": r["tenencia"], "Remedición en pesos": r["remedicion"],
             "Intereses en pesos": r["intereses"], "Licuación de estructura": lic, K_PROV: provision_ej(ej)}
    assert abs(sum(rep.values()) + norep[K_PROV] - I - r["repetible"]) < 1e-3, ej

    rf, erp, embi = RF[ej], ERP[ej], EMBI[ej]
    de = min(max(banco / pn, 0.0), DE_MAX) if pn > 0.5 else DE_MAX
    bl = PC.beta_l(de, PAR)
    ke = PC.ke(rf, erp, embi, de, PAR)
    ku = PC.ku(rf, erp, embi, PAR)
    kd, fuente_kd = costo_bancos(ej, rf)
    pn_w = max(pn, 0.0)
    # bruto (anterior), para comparar
    tot_b = pn_w + banco + prov_con + prov_sin
    num_b = pn_w * ke + banco * kd * (1 - T) + prov_con * tasa_prov * (1 - T)
    wacc_bruto = num_b / tot_b if tot_b > 0.5 else None
    # empleado (oficial): patrimonio + deuda financiera con costo
    bc = max(banco - t0, 0.0)
    tot = pn_w + bc + prov_con
    num = pn_w * ke + banco * kd * (1 - T) + prov_con * tasa_prov * (1 - T)
    wacc = num / tot if tot > 0.5 else None
    pn_contable, af = pn, None
    if coh:                                                    # oficial desde el 01/12/2026: una fecha, una deuda
        banco, bc = _v12(_BT12, ej), _v12(_BC12, ej)
        pn_contable, af = _v12(_PN12, ej), _v12(_AF12, ej)
        c = PC.costo_coherente(K, bc, prov_con, banco, kd, tasa_prov, rf, erp, embi, PAR)
        pn, pn_w = c["pnop"], max(c["pnop"], 0.0)
        de, ke, bl, wacc, tot = c["de"], c["ke"], c["beta_l"], c["wacc"], K
    wacc_cc = wacc
    ok = K > 0.5 and wacc is not None
    cargo = wacc * K if ok else 0.0

    nop_rep = sum(rep.values()) * (1 - T)
    nop_norep = sum(norep.values()) * (1 - T)
    pp = (lambda x: x * (1 - T) / K) if K > 0.5 else (lambda x: None)
    w = (lambda x: x / tot) if tot > 0.5 else (lambda x: None)
    nop_b = (sum(rep.values()) + sum(norep.values())) * (1 - T)
    filas.append(dict(ej=ej, ventas=a.ventas_totales, K=K, caja_op=caja_op, Dprov=prov_con, prov_con=prov_con, prov_sin=prov_sin, banco=banco, patrimonio_fuente=pn, pn_op=pn if coh else None, pn_contable=pn_contable, activos_no_op=af, coherente=coh,
                      rep={k: pp(v) for k, v in rep.items()}, norep={k: pp(v) for k, v in norep.items()},
                      roic_rep=pp(sum(rep.values())), roic_norep=pp(sum(norep.values())),
                      roic=pp(sum(rep.values()) + sum(norep.values())),
                      margen_rep=nop_rep / a.ventas_totales, rotacion=a.ventas_totales / K if K > 0.5 else None,
                      dias=dict(cobro=a.deudores / a.ventas_totales * 365, stock=a.inventario / a.ventas_totales * 365,
                                bu=a.bienes_uso / a.ventas_totales * 365, prov_libre=-prov_sin / a.ventas_totales * 365),
                      rf=rf, erp=erp, embi=embi, crp=embi, beta=bl, de=de, ke=ke, ku=ku, kd=kd, i_prov=tasa_prov, fuente_kd=fuente_kd, fuente_prov=fuente_prov, peso_prov_con=peso_con,
                      w_prov=w(prov_con), w_prov_con=w(prov_con), w_prov_sin=0.0, w_banco=w(bc), w_eq=w(pn_w), tasa0=t0, banco_con_costo=bc,
                      aporte={"Patrimonio neto": (w(pn_w) * ke if ke is not None else 0.0) if tot > 0.5 else None, "Bancos": banco * kd * (1 - T) / tot if tot > 0.5 else None,
                              "Proveedores con interés": w(prov_con) * tasa_prov * (1 - T) if tot > 0.5 else None, "Proveedores sin costo": 0.0},
                      wacc=wacc, wacc_cc=wacc_cc, cargo=cargo, dk=bc / tot if tot > 0.5 else None, subsidio=0.0,
                      capital="empleado", K_bruto=K_bruto, wacc_bruto=wacc_bruto, nopat_bruto=nop_b,
                      roic_bruto=nop_b / K_bruto if K_bruto > 0.5 else None, eva_bruto=nop_b - (wacc_bruto or 0) * K_bruto,
                      interes_implicito_prov=I,
                      nopat_aj=nop_rep + nop_norep, nopat_rep_aj=nop_rep,
                      eva=nop_rep + nop_norep - cargo, eva_rep=nop_rep - cargo, eva_norep=nop_norep, eva_sin_sub=nop_rep + nop_norep - cargo,
                      metodo=("una_fecha_una_deuda_20261201+" if coh else "") + "capital_empleado_20261130+costo_efectivo_medido_20261120+parametros_unicos_20261129",
                      parametros={k: PAR[k] for k in ("beta_u", "r2", "beta_pais", "tam", "ili", "T")}, formula_ke=PC.FORMULA))

json.dump(filas, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)

if __name__ == "__main__":
    f = lambda x, n=1: "n/c" if x is None else f"{100 * x:.{n}f}"
    print("EJ   EMBI   Rf   Ke    Kd   WACC  WACCcc | pesos PN/banco/provC/provS | ROIC  rep  norep |  EVA   rep")
    for x in filas:
        print(f"EJ{x['ej'] % 100} {x['embi']*1e4:5.0f} {f(x['rf'])} {f(x['ke'])} {f(x['kd'])} {f(x['wacc'],2)} {f(x['wacc_cc'],2)} | {f(x['w_eq'],0)}/{f(x['w_banco'],0)}/{f(x['w_prov_con'],0)}/{f(x['w_prov_sin'],0)} | {f(x['roic'])} {f(x['roic_rep'])} {f(x['roic_norep'])} | {x['eva']:6.2f} {x['eva_rep']:6.2f}")
