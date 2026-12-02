"""Fase 6 · indicadores de valor sobre los tres estados: real, proyectado y presupuestado, con la fórmula de cada uno (la del tooltip).

Decisiones del 24/11/2026 (JPR):
  · Medición de ROIC y EVA: la OFICIAL de la plataforma (rentabilidad/roic_descompuesto.py, costo efectivo medido el 20/11).
      K (capital bruto) = deudores + bienes de cambio + bienes de uso + caja operativa (un mes de estructura); los proveedores son fuente
      NOPAT = (EBIT + interés implícito de los proveedores con costo) × (1 − t), t = 35 %
      WACC = costo efectivo de todas las fuentes (PN a Ke, bancos y proveedores con costo a su tasa, proveedores sin costo a 0)
      EVA = NOPAT − WACC × K
    La medición del pedido (capital neto de proveedores × WACC de mercado Damodaran + Pereiro, 13,97 %) va como referencia.
  · EBIT de lo real: el ECONÓMICO de la plataforma (costo kardex, capa BI metricas_mensuales.csv), no el del mayor.
  · Presupuestado: versión 5 (la presentada a la Dirección el 3/11).

Fuentes, llevadas a los mismos campos y calculadas con la misma función (una diferencia es de negocio, no de fórmula):
  · real          capa BI mensual (economía de la plataforma) hasta el último mes cerrado; amortización e inversión del mayor
  · proyectado    real hasta el último mes cerrado + motor de la Fase 5 después. Desde el 29/11 el motor proyecta con el costo de
                  granos completo (estados_hist.COSTO_GRANOS_EN_FINANCIEROS) y la tasa bancaria medida, así que su EBIT ya está en la
                  base económica (EJ26: 1,87 M en el mayor reclasificado contra 1,52 M de la capa BI; la diferencia es impuesto y
                  participaciones). EBIT operativo proyectado = EBIT del motor + intereses cobrados a clientes (recargos), como el
                  ebit_operativo de lo real; tenencia y remedición valen cero en el base (sin devaluación).
  · presupuestado motor.py de la plataforma con la versión elegida (ya trabaja con costo kardex)
Flujos de 12 meses móviles; balances: promedio de los 13 cierres del período. Contribución = EBIT + costos fijos (la identidad del punto de
equilibrio); fijos = estructura − su parte variable (presupuesto: su gasto variable; real y motor: β · estructura, β = 0,50 estimado
EJ15–EJ26 en la Fase 5).

    motor_proyeccion/.venv/Scripts/python -X utf8 -m motor_proyeccion.indicadores [--version 5]
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd

from . import config as C
from . import series

F4, F5 = C.DATOS / "fase4", C.DATOS / "fase5"
SAL = C.DATOS / "fase6"
BI = C.BI_DATOS                                          # respeta DESAB_BI_DATOS (en Docker, /bi)
T = 0.35
VERSION_PRESUPUESTO = 5


def _ej(m: str) -> int:
    return int(m[:4]) + (1 if int(m[5:7]) >= 7 else 0)


# ------------------------------------------------------------------ tasas
def tasas() -> dict:
    """Oficial por ejercicio (roic_descompuesto.json) y de mercado (valor_solvencia.json, referencia del pedido)."""
    d = json.loads((C.RAIZ / "valuacion" / "datos" / "valor_solvencia.json").read_text(encoding="utf-8"))
    m = d["tasas"]["mercado"]
    v = lambda x: x["valor"] if isinstance(x, dict) else x
    ofi = {r["ej"]: {"wacc": r["wacc"], "phi": r["peso_prov_con"], "ip": r["i_prov"], "ke": r["ke"], "kd": r["kd"],
                     "K": r["K"], "nopat": r["nopat_aj"], "eva": r["eva"], "roic": r["roic"]}
           for r in json.loads((C.RAIZ / "rentabilidad" / "roic_descompuesto.json").read_text(encoding="utf-8")) if r.get("wacc")}
    merc = {k: v(m[k]) for k in ("rf", "erp", "embi", "r2", "beta_u", "beta_l", "de", "tamano", "iliquidez", "ke", "kd")}
    merc["wacc"] = v(m["wacc_bancos"])
    return {"oficial": ofi, "ultimo_ej": max(ofi), "mercado": merc}


def _tasa_mes(tz: dict, m: str) -> dict:
    return tz["oficial"].get(_ej(m), tz["oficial"][tz["ultimo_ej"]])


# ------------------------------------------------------------------ fuentes
def _mayor(F: dict | None = None) -> tuple[pd.DataFrame, str]:
    """Campos del mayor y del motor (Fase 5): EBIT del mayor, balances, amortización, inversión, compras, venta de operaciones.
    F (escenarios, Fase 7): er, es, pu, beta, hasta, venta (real + proyectada) y compras (real + proyectadas) ya en memoria."""
    if F is None:
        from . import compras as CO
        P = series.panel()
        hasta = P["hasta"]
        fc = pd.read_parquet(F4 / "pronostico.parquet")
        F = {"er": pd.read_parquet(F5 / "er_mensual.parquet"), "es": pd.read_parquet(F5 / "esp_mensual.parquet"),
             "pu": pd.read_parquet(F5 / "puente.parquet"),
             "beta": json.loads((F5 / "relaciones.json").read_text(encoding="utf-8"))["beta_estructura"], "hasta": hasta,
             "venta": pd.concat([P["todos"]["Total"].loc[:hasta], fc[fc.nodo == "Total"].set_index("mes").media]),
             "compras": pd.concat([CO.historia(hasta)["compra"].sum(1).loc[:hasta],
                                   pd.read_parquet(F4 / "compras_proyeccion.parquet").groupby("mes").compra_usd.sum()])}
    er, es, pu, hasta, venta, compras = F["er"], F["es"], F["pu"], F["hasta"], F["venta"], F["compras"]
    rel = {"beta_estructura": F["beta"]}
    idx = [m for m in er.index if m in es.index and m in venta.index]
    e, b = er.loc[idx], es.loc[idx]
    D = pd.DataFrame(index=idx)
    D["tipo"] = e["tipo"]
    D["ventas"] = venta.reindex(idx)
    D["costo"] = -e["Costo de bienes vendidos y servicios prestados"]
    D["estructura"] = -e[["Gastos de comercialización", "Gastos de administración", "Gastos de logística"]].sum(1)
    D["variable_estructura"] = rel["beta_estructura"] * D.estructura
    D["amortizacion"] = pu["Amortizaciones (no mueven caja)"].reindex(idx).fillna(0.0)
    D["financieros"] = e["Resultados financieros y por tenencia (incluido el RECPAM)"]
    D["ebt"] = e["Resultado antes de impuestos"]
    D["ebit"] = D.ebt - D.financieros
    D["impuesto"] = -e["Impuesto a las ganancias"]
    D["rn"] = e["Resultado del ejercicio"]
    D["capex"] = D.amortizacion - pu["Bienes de uso e intangibles (neto de amortización)"].reindex(idx).fillna(0.0)
    D["compras"] = compras.reindex(idx)
    D["cxc"] = b["Cuentas por cobrar a clientes en moneda"]
    D["bc"] = b["Bienes de cambio"]
    D["prov"] = -b["Proveedores de bienes y servicios"]
    D["bu"] = b["Bienes de uso"]
    D["caja"] = b["Caja y bancos"]
    D["deuda"] = -(b["Préstamos y otros pasivos financieros"] + b["Préstamos y otros pasivos financieros no corrientes"])
    num = b.drop(columns="tipo")
    D["activo"] = num.clip(lower=0).sum(1)
    D["pn"] = -num[["Capital suscripto", "Ajuste de capital", "Reserva legal", "Reserva voluntaria", "Resultados no asignados"]].sum(1)
    D["pasivo"] = D.activo - D.pn
    # activo no corriente propio del estado de situación (rubros RT 54): lo usa el Z″ de los meses proyectados (altman.py)
    D["nc_propio"] = num[[c for c in NO_CORRIENTES if c in num.columns]].clip(lower=0).sum(1)
    return D, hasta


def campos_real(M: pd.DataFrame, hasta: str) -> pd.DataFrame:
    """Lo real con la economía de la plataforma (capa BI, costo kardex), en USD; amortización e inversión del mayor."""
    b = pd.read_csv(BI / "metricas" / "metricas_mensuales.csv", sep=";", index_col=0)
    b = b.loc["2010-07":hasta] * 1e6
    D = pd.DataFrame(index=b.index)
    D["tipo"] = "real"
    D["ventas"] = b.res_ventas_totales
    D["costo"] = b.res_costo_insumos + b.res_costo_granos
    D["estructura"] = b.res_gastos_estructura
    D["variable_estructura"] = 0.50 * D.estructura
    # EBIT operativo de la capa BI: el que usa la medición oficial (margen a reposición + tenencia + servicios − estructura, con la
    # remedición y los intereses en pesos del capital de trabajo); EJ26 2,52 M = el resultado de roic_descompuesto sin el interés implícito
    D["ebit"] = b.ebit_operativo
    D["ebt"] = b.res_ebit + b[["fin_fx_capital_trabajo", "fin_interes_clientes", "fin_costo_fin_comercial", "fin_interes_financiero",
                               "fin_no_operativo"]].sum(1)
    D["financieros"] = D.ebt - D.ebit
    D["rn"] = b.res_resultado_neto
    D["impuesto"] = D.ebt - D.rn
    D["compras"] = b.compras_usd
    D["cxc"], D["bc"], D["prov"], D["bu"] = b.deudores, b.inventario, b.proveedores, b.bienes_uso
    D["caja"], D["deuda"], D["pn"], D["activo"], D["pasivo"] = b.caja, b.deuda_bancaria, b.patrimonio, b.activo_total, b.pasivo_total
    D["amortizacion"] = M.amortizacion.reindex(D.index).fillna(0.0)
    D["capex"] = M.capex.reindex(D.index).fillna(0.0)
    return D


NO_CORRIENTES = ["Bienes de uso", "Activos intangibles", "Participaciones en subsidiarias, asociadas y negocios conjuntos",
                 "Otras cuentas por cobrar no corrientes"]


def _nc_proyectado(P: pd.DataFrame, M: pd.DataFrame, hasta: str) -> pd.Series:
    """Activo no corriente de los meses proyectados para el X1 del Z″: los rubros no corrientes del estado de situación proyectado
    (que pueden moverse: bienes de uso, intangibles, participaciones, créditos no corrientes) más la diferencia de clasificación contra
    el Z″ oficial en el último mes real (altman.py: cuentas 1.2 del mayor; inversiones 1.2.05 y créditos 1.2.06 que el estado RT 54
    muestra como corrientes), fija. Así el X1 empalma con el oficial en `hasta` y se mueve sólo con lo que proyecta el motor."""
    import altman as AL
    try:
        ofi = AL._no_corriente()[hasta]["no_corriente"] * 1e6
        off = ofi - float(M.at[hasta, "nc_propio"])
    except Exception:  # noqa: BLE001
        off = AL.otros_no_corrientes() * 1e6
    return P["nc_propio"] + off


def campos_proyectado(M: pd.DataFrame, R: pd.DataFrame, hasta: str, rec: pd.Series | None = None) -> tuple[pd.DataFrame, dict]:
    """Real hasta `hasta` + motor después. EBIT operativo = EBIT del motor + recargos cobrados a clientes (que el mayor deja en
    financieros); las ventas se llevan de venta de operaciones a la base de la plataforma con el cociente del último ejercicio."""
    ej = _ej(hasta) - 1
    meses = [m for m in M.index if _ej(m) == ej]
    v_ops, v_bi = M.loc[meses, "ventas"].sum(), R.loc[meses, "ventas"].sum()
    k = float(v_bi / v_ops)
    if rec is None:
        rec = pd.read_parquet(F5 / "recargos_proyectados.parquet").recargos
    P = M.loc[M.index > hasta].copy()
    P["ebit"] += rec.reindex(P.index).fillna(0.0)
    P["financieros"] = P.ebt - P.ebit
    P["ventas"] *= k
    P["tipo"] = "proyectado"
    P["nc"] = _nc_proyectado(P, M, hasta)
    cal = {"k_ventas": k, "ejercicio_medido": ej, "ebit_mayor_reclasificado": float(M.loc[meses, "ebit"].sum()),
           "ebit_economico_bi": float(b.res_ebit.loc[meses].sum() * 1e6) if (b := pd.read_csv(BI / "metricas" / "metricas_mensuales.csv", sep=";", index_col=0)) is not None else None,
           "recargos_proyectados": float(rec.reindex(P.index).fillna(0.0).sum())}
    return pd.concat([R, P]), cal


def campos_presupuesto(version: int) -> tuple[pd.DataFrame, dict]:
    sys.path.insert(0, str(C.RAIZ))
    import motor as MO
    import ppto_servicio as PS
    v = PS._version(version)
    if not v:
        raise ValueError(f"no existe la versión {version} del presupuesto")
    o = MO.calcular(v["supuestos"])
    E, B = o["er"], o["balance"]
    D = pd.DataFrame(index=list(o["meses"]))
    D["tipo"] = "presupuesto"
    D["ventas"] = E["Ventas"].values
    D["costo"] = -E["Costo de ventas"].values
    D["estructura"] = -E["Estructura total"].values                                    # con amortización, como el mayor
    D["variable_estructura"] = -E["Gastos: variable"].values
    D["amortizacion"] = -E["Amortizaciones"].values
    D["ebit"] = E["EBIT"].values
    D["financieros"] = E["Resultados financieros"].values
    D["ebt"] = E["Resultado antes de impuestos"].values
    D["impuesto"] = -E["Impuesto a las ganancias"].values
    D["rn"] = E["Resultado neto"].values
    D["capex"] = np.asarray(o.get("capex", np.zeros(len(D))), dtype=float)
    D["compras"] = np.asarray(o.get("compras", np.full(len(D), np.nan)), dtype=float)
    D["cxc"] = B["Créditos por ventas"].values
    D["bc"] = B["Bienes de cambio"].values
    D["prov"] = B["Deudas comerciales"].values
    D["bu"] = B["Bienes de uso netos"].values
    D["caja"] = B["Disponibilidades"].values
    D["deuda"] = B["Deudas financieras"].values
    D["activo"] = B["Activo"].values
    D["pasivo"] = B["Pasivo"].values
    D["pn"] = B["Patrimonio neto"].values
    # presupuesto (motor de la plataforma): bienes de uso + inversiones del balance presupuestado + créditos no corrientes del último cierre
    import altman as AL
    D["nc"] = (B["Bienes de uso netos"] + B["Inversiones"]).values + AL.creditos_no_corrientes() * 1e6
    return D, {"id": version, "nombre": v["nombre"], "estado": v["estado"], "modificado": v["modificado"],
               "eva_plataforma": float(o["eva_anual"])}


# ------------------------------------------------------------------ cálculo
FORMULAS = {
    "K": "Capital empleado (K) = deudores + bienes de cambio + bienes de uso + un mes de estructura (caja operativa); promedio de 13 cierres. "
         "Los proveedores son fuente, no se restan",
    "nopat": "NOPAT = (EBIT + interés implícito de los proveedores con costo) × (1 − 35 %)",
    "margen": "Margen = NOPAT ÷ ventas",
    "rotacion": "Rotación = ventas ÷ K",
    "roic": "ROIC abierto = margen × rotación = NOPAT ÷ K",
    "wacc": "WACC = Σ peso × costo de cada fuente después de impuestos: PN a Ke = Rf + EMBI + βpaís·βL·(1 − R²)·ERP + prima de tamaño + prima de iliquidez (tabla única parametros_capital.py), bancos y proveedores con "
            "costo a su tasa medida, proveedores sin costo a 0",
    "eva": "EVA = NOPAT − WACC × K = (ROIC − WACC) × K",
    "eva_momentum": "EVA Momentum = (EVA − EVA de 12 meses antes) ÷ ventas de 12 meses antes",
    "eva_margen": "EVA Margin = EVA ÷ ventas",
    "eva_pedido": "Referencia del pedido: EBIT × (1 − t) − WACC de mercado × CE, CE = CxC + BC − proveedores + BU; WACC de mercado = "
                  "Ke·E/(E+D) + kd·(1 − t)·D/(E+D), Ke = Rf + EMBI + βL·(1 − R²)·ERP + tamaño + iliquidez",
    "dupont": "ROE = RN/EBT × EBT/EBIT × EBIT/ventas × ventas/activo × activo/PN (activo y PN promedio de 13 cierres)",
    "gao": "GAO = contribución ÷ EBIT",
    "gaf": "GAF = EBIT ÷ EBT",
    "gat": "GAT = GAO × GAF = contribución ÷ EBT",
    "ccc": "Ciclo de conversión = días de inventario (BC ÷ costo × 365) + días de cobro (CxC ÷ ventas × 365) − días de proveedores "
           "(proveedores ÷ compras × 365)",
    "pe_economico": "Punto de equilibrio económico (EBIT = 0) = costos fijos ÷ margen de contribución",
    "pe_financiero": "Punto de equilibrio financiero (EBT = 0) = (costos fijos − resultados financieros) ÷ margen de contribución",
    "pe_caja": "Venta que cubre todas las obligaciones = (fijos sin amortización − resultados financieros + impuesto + inversión en bienes "
               "de uso) ÷ margen de contribución",
    "z2": "Z″ de Altman (altman.py v1.0, 30/11/2026) = 3,25 + 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4; X1 = (activo corriente 1.1 − pasivo) ÷ activo, "
          "X2 = PN ÷ activo, X3 = EBIT de 12 meses ÷ activo, X4 = PN ÷ pasivo",
}
FLUJOS = ["ventas", "costo", "estructura", "variable_estructura", "amortizacion", "ebit", "financieros", "ebt", "impuesto", "rn", "capex",
          "compras"]
CLAVE = ["ventas", "ebit", "nopat", "K", "margen", "rotacion", "roic", "wacc", "eva", "eva_margen", "eva_momentum", "roe", "rn_ebt",
         "ebt_ebit", "ebit_ventas", "ventas_activo", "activo_pn", "gao", "gaf", "gat", "dias_inventario", "dias_cobro", "dias_proveedores",
         "ccc", "margen_contribucion", "pe_economico", "pe_financiero", "pe_caja", "pe_caja_mensual", "z2", "roic_pedido", "eva_pedido"]


def _div(a, b):
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(np.abs(b) > 1e-9, a / np.where(np.abs(b) > 1e-9, b, 1.0), np.nan)


def calcular(D: pd.DataFrame, tz: dict, ventana: int = 12) -> pd.DataFrame:
    """Indicadores al cierre de cada mes (flujos de `ventana` meses, balances promedio de ventana + 1 cierres)."""
    S = D[FLUJOS].rolling(ventana, min_periods=ventana).sum()
    prom = lambda s: s.rolling(ventana + 1, min_periods=ventana).mean()
    tm = pd.DataFrame([_tasa_mes(tz, m) for m in D.index], index=D.index)
    I = pd.DataFrame(index=D.index)
    I["tipo"] = D["tipo"]
    I["ventas"], I["ebit"] = S.ventas, S.ebit
    caja_op = D.estructura.rolling(ventana, min_periods=1).mean()                          # un mes de estructura
    I["K"] = prom(D.cxc + D.bc + D.bu + caja_op)
    I["prov_con_costo"] = prom(D.prov) * tm.phi
    I["interes_proveedores"] = I.prov_con_costo * tm.ip
    I["nopat"] = (S.ebit + I.interes_proveedores) * (1 - T)
    I["margen"] = _div(I.nopat, I.ventas)
    I["rotacion"] = _div(I.ventas, I.K)
    I["roic"] = I.margen * I.rotacion
    I["wacc"] = tm.wacc
    I["eva"] = I.nopat - I.wacc * I.K
    I["eva_margen"] = _div(I.eva, I.ventas)
    I["eva_momentum"] = _div(I.eva - I.eva.shift(ventana), I.ventas.shift(ventana))
    ce = prom(D.cxc + D.bc - D.prov + D.bu)
    I["ce_pedido"] = ce
    I["wacc_mercado"] = tz["mercado"]["wacc"]
    I["roic_pedido"] = _div(S.ebit * (1 - T), ce)
    I["eva_pedido"] = S.ebit * (1 - T) - I.wacc_mercado * ce
    act, pn = prom(D.activo), prom(D.pn)
    I["rn"], I["ebt"] = S.rn, S.ebt
    I["rn_ebt"] = _div(S.rn, S.ebt)
    I["ebt_ebit"] = _div(S.ebt, S.ebit)
    I["ebit_ventas"] = _div(S.ebit, S.ventas)
    I["ventas_activo"] = _div(S.ventas, act)
    I["activo_pn"] = _div(act, pn)
    I["roe"] = _div(S.rn, pn)
    fijos = S.estructura - S.variable_estructura                                        # estructura fija, con amortización
    contrib = S.ebit + fijos                                                              # EBIT = contribución − fijos (identidad)
    I["contribucion"], I["costos_fijos"] = contrib, fijos
    I["margen_contribucion"] = _div(contrib, S.ventas)
    I["gao"] = _div(contrib, S.ebit)
    I["gaf"] = _div(S.ebit, S.ebt)
    I["gat"] = _div(contrib, S.ebt)
    I["dias_inventario"] = _div(D.bc, S.costo) * 365
    I["dias_cobro"] = _div(D.cxc, S.ventas) * 365
    I["dias_proveedores"] = _div(D.prov, S.compras) * 365
    I["ccc"] = I.dias_inventario + I.dias_cobro - I.dias_proveedores
    mc = I.margen_contribucion
    I["pe_economico"] = _div(fijos, mc)
    I["pe_financiero"] = _div(fijos - S.financieros, mc)
    I["pe_caja"] = _div(fijos - S.amortizacion - S.financieros + S.impuesto + S.capex, mc)
    I["pe_caja_mensual"] = I.pe_caja / 12
    # fórmula única (altman.py, revisión 30/11/2026, punto 4): activo no corriente = cuentas 1.2 del mayor en los meses reales;
    # en los proyectados, bienes de uso + inversiones y créditos no corrientes del último cierre (fijos)
    sys.path.insert(0, str(C.RAIZ))
    import altman as AL
    try:
        NCm = {m: v["no_corriente"] for m, v in AL._no_corriente().items()}
        otros = AL.otros_no_corrientes()
    except Exception:
        NCm, otros = {}, 0.0
    esc = 1e6 if float(np.nanmax(np.abs(D.activo.values))) > 1e4 else 1.0             # campos_real en USD; el BI en M USD
    nc = pd.Series([NCm[m] * esc if (m in NCm and D.at[m, "tipo"] == "real") else np.nan for m in D.index], index=D.index)
    if "nc" in D:
        nc = nc.fillna(D["nc"])
    nc = nc.fillna(D.bu + otros * esc)
    I["x1"] = _div(D.activo - nc - D.pasivo, D.activo)
    I["x2"] = _div(D.pn, D.activo)
    I["x3"] = _div(S.ebit, D.activo)
    I["x4"] = _div(D.pn, D.pasivo)
    I["z2"] = AL.z(I.x1, I.x2, I.x3, I.x4)
    return I


def correr(version: int = VERSION_PRESUPUESTO, log=print) -> dict:
    SAL.mkdir(parents=True, exist_ok=True)
    tz = tasas()
    M, hasta = _mayor()
    R = campos_real(M, hasta)
    Pr, cal = campos_proyectado(M, R, hasta)
    Pp, info = campos_presupuesto(version)
    Ir, Ip, Iq = calcular(R, tz), calcular(Pr, tz), calcular(Pp, tz)
    ej = cal["ejercicio_medido"]
    fin = f"{ej}-06"
    o = tz["oficial"][ej]
    ctrl = {"ejercicio": ej, "K": [float(Ir.at[fin, "K"]), o["K"] * 1e6], "nopat": [float(Ir.at[fin, "nopat"]), o["nopat"] * 1e6],
            "eva": [float(Ir.at[fin, "eva"]), o["eva"] * 1e6], "roic": [float(Ir.at[fin, "roic"]), o["roic"]]}
    ej_c = ej + 1
    cierre = f"{ej_c}-06"
    tab = pd.DataFrame({f"real EJ{ej % 100}": Ir.loc[fin, CLAVE], f"presupuestado EJ{ej_c % 100}": Iq.loc[cierre, CLAVE],
                        f"proyectado EJ{ej_c % 100}": Ip.loc[cierre, CLAVE]}).astype(float)
    tab["proyectado − presupuestado"] = tab.iloc[:, 2] - tab.iloc[:, 1]
    tab["proyectado − real anterior"] = tab.iloc[:, 2] - tab.iloc[:, 0]
    Ir.to_parquet(SAL / "indicadores_real.parquet")
    Ip.to_parquet(SAL / "indicadores_proyectado.parquet")
    Iq.to_parquet(SAL / f"indicadores_presupuesto_v{version}.parquet")
    tab.to_csv(SAL / "tablero_ejercicio.csv", sep=";")
    res = {"tasas": tz, "formulas": FORMULAS, "presupuesto": info, "calibracion_proyectado": cal, "control_oficial": ctrl, "hasta": hasta}
    (SAL / "indicadores.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    log(f"control EJ{ej % 100} contra la medición oficial: K {ctrl['K'][0]/1e6:.2f} vs {ctrl['K'][1]/1e6:.2f}; NOPAT "
        f"{ctrl['nopat'][0]/1e6:.2f} vs {ctrl['nopat'][1]/1e6:.2f}; EVA {ctrl['eva'][0]/1e6:.2f} vs {ctrl['eva'][1]/1e6:.2f}")
    log(f"EJ{ej % 100}: EBIT del mayor reclasificado {cal['ebit_mayor_reclasificado']/1e6:.2f} M vs capa BI {cal['ebit_economico_bi']/1e6:.2f} M; "
        f"recargos proyectados {cal['recargos_proyectados']/1e6:.2f} M")
    return {"real": Ir, "proyectado": Ip, "presupuesto": Iq, "tablero": tab, "res": res}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", type=int, default=VERSION_PRESUPUESTO)
    r = correr(ap.parse_args().version)
    pd.set_option("display.width", 250)
    print(r["tablero"].map(lambda v: f"{v/1e6:,.2f} M" if abs(v) > 1e4 else f"{v:,.3f}").to_string())
