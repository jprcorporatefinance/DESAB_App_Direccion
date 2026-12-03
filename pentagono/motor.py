"""Motor del Pentágono del Valor para DESAB: serie mensual (doce meses móviles) y anual, con el ROIC abierto en repetible y no repetible.

Fuente del método: «El Pentágono del Valor» (J. P. Rossi), especificación en pentagono/ESPEC_LIBRO.md. Base de datos: métricas mensuales de
desab_bi (las mismas que suman al centavo a las anuales de rentabilidad/roic_descompuesto.py) y el margen a costo de reposición por renglón.

Convenciones (las de la plataforma desde el 09/11/2026, para que el EVA de este tablero sea el mismo de Rentabilidad):
  K (capital bruto)   = deudores + inventario + bienes de uso + un mes de estructura (caja operativa). Los proveedores son fuente, no se restan.
  NOPAT               = (resultado operativo informado + interés implícito de proveedores) × (1 − t), t = 35 %.
  ROIC repetible      = Σ causas repetibles × (1 − t) ÷ K  ·  ROIC no repetible = Σ rentas macro × (1 − t) ÷ K.
  WACC                = todas las fuentes (patrimonio, bancos, proveedores con interés a su costo efectivo medido (financiamiento/medir.py), proveedores sin costo), revisado por trimestre
                        con el riesgo país promedio de los últimos seis meses (Ec. 15.1, nota: «no recalcular el WACC cada mes»).
Mensual: NOPAT de doce meses sobre capital promedio de doce meses (Ec. 15.1 y 14.1). Nunca un mes × 12.
Provisión de rebates al cierre (25/11/2026): los renglones sin proveedor de la cuenta 4.1.06.01 (rebates provisionados el último día del
mes y revertidos el primero del siguiente) salen de «Servicios y bonificaciones» y son una renta NO repetible: en 12 meses suman la
provisión de hoy menos la de hace un año (calendario). Desde jun-2018, primera provisión con reversión; antes son ajustes de cierre.
"""
from __future__ import annotations

import json
import math
import os
import pathlib
from statistics import NormalDist

import numpy as np
import pandas as pd

AQUI = pathlib.Path(__file__).parent
BI = pathlib.Path(os.environ.get("DESAB_BI_DATOS", r"C:/Users/j_p_r/jpr/desab-clarion-mcp/desab_bi/datos"))
SALIDA = AQUI / "datos" / "serie.json"
CACHE_REPO = AQUI / "datos" / "margen_reposicion_mensual.csv"

T = 0.35
BU_BETA, R2 = 0.80, 0.30
SPREAD_BANCO = 0.028
TASA_PROV = 0.111303
COSTO_FIN_PROV_EJ26 = 3.012687
DE_MAX = 3.0
INFL_EEUU = 0.025
EJ_IPC = 2017
CCE_SECTOR = 69.0            # días de venta, «Distribuidores mayoristas» (Anexo 12-A / 15-A)
RF = {2011: .0308, 2012: .0208, 2013: .0182, 2014: .0271, 2015: .0223, 2016: .0202, 2017: .0210, 2018: .0257,
      2019: .0274, 2020: .0133, 2021: .0111, 2022: .0193, 2023: .0354, 2024: .0430, 2025: .0426, 2026: .0420}
ERP = {2011: .0520, 2012: .0601, 2013: .0578, 2014: .0496, 2015: .0578, 2016: .0612, 2017: .0569, 2018: .0508,
       2019: .0596, 2020: .0520, 2021: .0472, 2022: .0424, 2023: .0594, 2024: .0460, 2025: .0433, 2026: .0420}

REP = ["Margen insumos a reposición", "Margen granos", "Servicios y bonificaciones", "Estructura (TC real de EJ26)", "Financiación de proveedores"]
K_PROV = "Provisión de rebates al cierre"
PROV_DESDE = "2018-06"   # primera provisión con su reversión (PREV BONIF DOW); antes los renglones sin proveedor son ajustes de cierre
NOREP = ["Tenencia de stock", "Remedición en pesos", "Intereses en pesos", "Licuación de estructura", K_PROV]
SQL_PROV = ("SELECT DATE_FORMAT(a.Fecha,'%Y-%m') m, ROUND(SUM(i.ImporteM2CR-i.ImporteM2DB),2) usd FROM asientos a "
            "JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta "
            "WHERE a.IdStatus IN (2,4) AND a.Tipo<>'0' AND p.CodCuenta LIKE '4.1.06.01%' AND IFNULL(i.IdProveedor,0)=0 GROUP BY 1")
CACHE_PROV = AQUI / "datos" / "manual" / "provision_rebates.json"
# de cada causa a los conceptos contables que la forman (drill: causa → cuentas → asientos → comprobante)
CONCEPTO_DE = {"Margen insumos a reposición": ["ventas_insumos", "costo_insumos"], "Margen granos": ["granos"],
               "Servicios y bonificaciones": ["servicios_y_bonif"], "Estructura (TC real de EJ26)": ["estructura"],
               "Financiación de proveedores": ["proveedores"], "Tenencia de stock": ["costo_insumos"], K_PROV: ["servicios_y_bonif"],
               "Remedición en pesos": ["financieros"], "Intereses en pesos": ["financieros"], "Licuación de estructura": ["estructura"]}
EXPLICA = {
    "Margen insumos a reposición": "Ventas de insumos menos su costo a valor de reposición (el costo en USD del momento de la venta). Es el margen que se repite si el peso no se mueve.",
    "Margen granos": "Ventas de granos menos su costo. Negocio de comisión: margen chico y estable.",
    "Servicios y bonificaciones": "Servicios cobrados y bonificaciones de proveedores (rebates). Dependen del volumen y de la negociación anual.",
    "Estructura (TC real de EJ26)": "Gastos de estructura llevados al tipo de cambio real promedio de EJ26: lo que costaría hoy la misma estructura.",
    "Financiación de proveedores": "Interés implícito de los proveedores CON costo, a la tasa medida plan por plan: son una fuente de financiamiento del capital empleado y su costo va al WACC; por eso se suma al resultado operativo.",
    "Tenencia de stock": "Diferencia entre el margen contable y el margen a reposición: el costo en pesos que quedó viejo cuando el peso se devaluó entre la compra y la venta.",
    "Remedición en pesos": "Diferencias de cambio del capital de trabajo en pesos (clientes y proveedores en pesos remedidos en dólares).",
    "Intereses en pesos": "Intereses cobrados a clientes netos del costo financiero comercial: renta de la financiación en pesos con alta inflación.",
    "Licuación de estructura": "Gastos en pesos que en dólares bajan cuando el tipo de cambio real sube (contra el TC real de EJ26).",
    K_PROV: ("Rebates de proveedores provisionados a fin de mes y revertidos al mes siguiente. En 12 meses suman la provisión de hoy menos "
             "la de hace un año: es calendario, no un rebate ganado de nuevo (EJ23 +2,05 M; EJ26 −1,09 M)."),
}


def provision_mensual() -> dict:
    """Provisión neta de rebates por mes (USD; + = se provisionó más de lo que se revirtió). Base si responde; si no, la caché."""
    try:
        from estados import erp
        r = erp.consultar(SQL_PROV)
        d = {str(m): float(u or 0) for m, u in r["filas"]}
        if not d:
            raise ValueError("sin filas")
        CACHE_PROV.parent.mkdir(parents=True, exist_ok=True)
        CACHE_PROV.write_text(json.dumps({"medido": pd.Timestamp.now().isoformat(timespec="seconds"), "meses": d}, ensure_ascii=False), encoding="utf-8")
        return d
    except Exception:
        if CACHE_PROV.exists():
            return json.loads(CACHE_PROV.read_text(encoding="utf-8"))["meses"]
        return {}


def _explica(prov_de, ej_ult: int) -> dict:
    """EXPLICA con la tasa y el peso de los proveedores con costo del costo efectivo medido (no los 11,13 % / 53,9 % del 09/11)."""
    e = dict(EXPLICA)
    ej_c = ej_ult - 1                       # último ejercicio cerrado
    peso, tasa = prov_de(ej_c)
    f = lambda x: f"{x * 100:.2f}".replace(".", ",")
    e["Financiación de proveedores"] = (f"Interés implícito que los proveedores cobran dentro del precio (EJ{ej_c % 100:02d}: {f(tasa)} % sobre el "
                                        f"{f(peso).rstrip('0').rstrip(',')} % del saldo que tiene costo, medido plan por plan en el ERP). "
                                        "Se suma porque el WACC ya lo cuenta como costo.")
    return e


def ej_de(ym: str) -> int:
    return int(ym[:4]) + (int(ym[5:7]) >= 7)


def _f(x):
    try:
        x = float(x)
        return None if math.isnan(x) or math.isinf(x) else x
    except Exception:
        return None


# ------------------------------------------------------------------ insumos
def margen_reposicion_mensual() -> pd.DataFrame:
    """Margen sobre ventas de insumos a costo de reposición por mes (pu − costo grabado en USD), cacheado."""
    src = BI / "costo" / "metodos_renglon.csv.gz"
    if CACHE_REPO.exists() and (not src.exists() or CACHE_REPO.stat().st_mtime >= src.stat().st_mtime):
        return pd.read_csv(CACHE_REPO, index_col=0)
    m = pd.read_csv(src, sep=";", usecols=["f_mov", "clase", "cant", "pu_usd", "grabado_usd"])
    m = m[(m.clase == "venta") & (m.cant > 0) & m.pu_usd.notna() & m.grabado_usd.notna()]
    m["v"] = m.cant * m.pu_usd
    m["mg"] = m.cant * (m.pu_usd - m.grabado_usd)
    m["mes"] = m.f_mov.str[:7]
    g = m.groupby("mes")[["v", "mg"]].sum()
    g["pct"] = g.mg / g.v
    CACHE_REPO.parent.mkdir(exist_ok=True)
    g.to_csv(CACHE_REPO)
    return g


def tcr_mensual() -> pd.Series:
    inf = pd.read_csv(BI / "macro" / "inflacion_largo.csv").set_index("mes").valor / 100
    ipc = (1 + inf).cumprod()
    tc = pd.read_csv(BI / "macro" / "bna_largo.csv").set_index("mes").valor
    mes = tc.index.intersection(ipc.index)
    us = pd.Series((1 + INFL_EEUU) ** (np.arange(len(mes)) / 12), index=mes)
    r = tc[mes] * us / ipc[mes]
    base = r[[m for m in r.index if ej_de(m) == 2026]].mean()
    return r / base


def embi_mensual() -> pd.Series:
    e = pd.read_csv(BI / "macro" / "riesgo_pais_largo.csv").set_index("mes").valor / 1e4
    return e


def costo_medido() -> tuple[dict, dict]:
    """Costo efectivo medido (financiamiento/medir.py, 20/11/2026): por ejercicio, (peso de los proveedores con costo, su tasa) y la tasa
    real de la cartera de préstamos. Reemplaza los supuestos del 09/11 (11,13 % sobre 3,01 M) en el NOPAT mensual y en el WACC del
    ejercicio abierto, para que la serie mensual hable el mismo idioma que el anual oficial."""
    p = AQUI.parent / "financiamiento" / "datos" / "costo_financiamiento.json"
    try:
        c = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}, {}
    prov = {int(k): (float(v["peso_con_costo"]), float(v["tasa_con_costo"])) for k, v in (c.get("proveedores") or {}).items()
            if v.get("peso_con_costo") is not None and v.get("tasa_con_costo") is not None}
    banc = {int(k): float(v["tasa"]) for k, v in (c.get("bancos") or {}).items() if v.get("tasa") is not None and (v.get("meses") or 0) >= 3}
    return prov, banc


def peso_tasa_cero() -> dict:
    """Parte del saldo bancario que son préstamos a tasa 0 (líneas atadas a Corteva, Atanor, Inzira), por ejercicio (financiamiento/medir.py)."""
    p = AQUI.parent / "financiamiento" / "datos" / "costo_financiamiento.json"
    try:
        c = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return {int(k): float(v.get("peso_tasa_cero") or 0.0) for k, v in (c.get("bancos") or {}).items() if (v.get("meses") or 0) >= 3}


def separar_tasa_cero(v: dict, p0: float) -> dict:
    """Muestra los préstamos bancarios a tasa 0 como una fuente propia (26/11/2026, pedido de JPR): «Bancos» queda con su tasa real
    (kd ÷ (1 − p0)) y los préstamos a tasa 0 con costo 0. El WACC y el EVA no cambian: peso × costo suma exactamente lo mismo."""
    if not v or not p0 or p0 <= 0 or p0 >= 1 or "Préstamos a tasa 0" in (v.get("pesos") or {}):
        return v
    pe = dict(v.get("pesos") or {}); wb = pe.get("Bancos")
    if wb is None:
        return v
    nuevo = {}
    for k, x in pe.items():
        if k == "Bancos":
            nuevo["Bancos"] = wb * (1 - p0)
            nuevo["Préstamos a tasa 0"] = wb * p0
        else:
            nuevo[k] = x
    ap = dict(v.get("aporte") or {}); orden = {}
    for k, x in ap.items():
        orden[k] = x
        if k == "Bancos":
            orden["Préstamos a tasa 0"] = 0.0
    out = dict(v, pesos=nuevo, aporte=orden, kd_promedio=v.get("kd"), peso_tasa_cero=p0)
    if v.get("kd") is not None:
        out["kd"] = v["kd"] / (1 - p0)
    return out


def anual_oficial() -> dict:
    p = AQUI.parent / "rentabilidad" / "roic_descompuesto.json"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return {int(f["ej"]): f for f in (d["filas"] if isinstance(d, dict) else d)}
    except Exception:
        return {}


# ------------------------------------------------------------------ cálculo
def calcular() -> dict:
    M = pd.read_csv(BI / "metricas" / "metricas_mensuales.csv", sep=";")
    M = M[M.mes >= "2010-07"].set_index("mes").sort_index()
    rep_ann = json.loads((BI / "costo" / "resultado_repetible.json").read_text(encoding="utf-8"))
    RA = {a["ej"]: a for a in rep_ann["anual"]}
    MR = margen_reposicion_mensual()
    TCR = tcr_mensual()
    EMBI = embi_mensual()
    A = pd.read_csv(BI / "metricas" / "metricas_anuales.csv", sep=";", index_col=0)
    PROV_M, BANC_M = costo_medido()
    P0 = peso_tasa_cero()
    prop_con = COSTO_FIN_PROV_EJ26 / TASA_PROV / float(A.loc[2026].proveedores)
    defecto = (float(np.mean([v[0] for v in PROV_M.values()])), float(np.mean([v[1] for v in PROV_M.values()]))) if PROV_M else (prop_con, TASA_PROV)
    prov_de = lambda e: PROV_M.get(e, defecto)
    OF = anual_oficial()

    meses = list(M.index)
    ej = pd.Series([ej_de(m) for m in meses], index=meses)
    vi = M.res_ventas_insumos.fillna(0.0)
    ci = M.res_costo_insumos.fillna(0.0)
    mc = (vi - ci) / vi.replace(0, np.nan)
    mr = MR.pct.reindex(meses)
    ten = ((mc - mr) * vi).fillna(0.0)
    est = M.res_gastos_estructura.fillna(0.0)
    lic = pd.Series([est[m] * (TCR.get(m, np.nan) - 1) if ej_de(m) >= EJ_IPC and m in TCR.index else 0.0 for m in meses], index=meses).fillna(0.0)
    # conciliación con el anual oficial (resultado_repetible.json): el ajuste se reparte por ventas de insumos (tenencia) o por estructura
    for e, a in RA.items():
        mm = [m for m in meses if ej[m] == e]
        if len(mm) < 12:
            continue
        sv, se = vi[mm].sum(), est[mm].sum()
        if sv:
            ten[mm] += (a["tenencia"] - ten[mm].sum()) * vi[mm] / sv
        if a.get("licuacion") is not None and se:
            lic[mm] += (a["licuacion"] - lic[mm].sum()) * est[mm] / se
    prov = M.proveedores.clip(lower=0).fillna(0.0)
    I = pd.Series([prov[m] * prov_de(ej_de(m))[0] * prov_de(ej_de(m))[1] / 12 for m in meses], index=meses)
    R = pd.DataFrame(index=meses)
    R["Margen insumos a reposición"] = (vi - ci) - ten
    R["Margen granos"] = M.res_ventas_granos.fillna(0) - M.res_costo_granos.fillna(0)
    PV = provision_mensual()
    pv = pd.Series([PV.get(m, 0.0) / 1e6 if m >= PROV_DESDE else 0.0 for m in meses], index=meses)
    R["Servicios y bonificaciones"] = M.res_servicios_y_bonif.fillna(0) - pv
    R["Estructura (TC real de EJ26)"] = -(est + lic)
    R["Financiación de proveedores"] = I           # proveedores con costo = fuente (capital empleado, 30/11/2026): su interés va al WACC
    R["interes_implicito_prov"] = I
    R["Tenencia de stock"] = ten
    R["Remedición en pesos"] = M.fin_fx_capital_trabajo.fillna(0)
    R["Intereses en pesos"] = M.fin_interes_clientes.fillna(0) + M.fin_costo_fin_comercial.fillna(0)
    R["Licuación de estructura"] = lic
    R[K_PROV] = pv
    R["ventas"] = M.res_ventas_totales.fillna(0)
    R["cmv"] = ci + M.res_costo_granos.fillna(0)
    R["ebit_inf"] = M.ebit_operativo.fillna(0)
    for c in ("deudores", "inventario", "bienes_uso", "proveedores", "deuda_bancaria", "patrimonio", "caja"):
        R[c] = M[c].fillna(0.0)
    R["estructura"] = est
    R["K"] = R.deudores + R.inventario + R.bienes_uso + est.rolling(12, min_periods=1).mean()
    # control: repetible + no repetible = resultado informado + interés implícito
    R["control"] = R[REP + NOREP].sum(axis=1) - R.ebit_inf - I

    # ---- doce meses móviles
    roll = lambda s: s.rolling(12).sum()
    avg = lambda s: s.rolling(12).mean()
    X = pd.DataFrame(index=meses)
    for c in REP + NOREP + ["ventas", "cmv", "ebit_inf"]:
        X[c] = roll(R[c])
    for c in ("deudores", "inventario", "bienes_uso", "proveedores", "deuda_bancaria", "patrimonio", "K", "caja"):
        X[c + "_p"] = avg(R[c])
    X["rep"] = X[REP].sum(axis=1)
    X["norep"] = X[NOREP].sum(axis=1)
    X["nopat"] = (X.rep + X.norep) * (1 - T)
    X["nopat_rep"] = X.rep * (1 - T)
    # 30/11/2026 (JPR, «pasalo a oficial»): capital EMPLEADO (capital_empleado.py, usos = fuentes), promedio de 12 meses. El bruto queda aparte.
    X["K_bruto"] = X.K_p.copy()
    try:
        import capital_empleado as _CE
        _CEm = _CE.mensual()
        _ke = _CEm["K usos"].rolling(12, min_periods=12).mean().reindex(meses)
        _t0 = (-_CEm["Préstamos a tasa 0"]).rolling(12, min_periods=12).mean().reindex(meses).fillna(0.0)
        X["K_p"] = _ke.where(_ke.notna(), X.K_p)
        X["tasa0_p"] = _t0
        R["K_empleado"] = _CEm["K usos"].reindex(meses)
    except Exception:
        import traceback; traceback.print_exc()
        X["tasa0_p"] = 0.0
        R["K_empleado"] = R.K
    X["roic"] = X.nopat / X.K_p
    X["roic_rep"] = X.nopat_rep / X.K_p
    X["roic_norep"] = X.norep * (1 - T) / X.K_p
    # WACC de todas las fuentes, revisado al cierre de cada trimestre (sep, dic, mar, jun) con el EMBI promedio de seis meses
    import parametros_capital as PC
    PCV = PC.valores()
    w = {}
    vigente = None
    for m in meses:
        if X.K_p.isna()[m]:
            continue
        e = ej_de(m)
        o = OF.get(e)
        if o and o.get("wacc") is not None and e < ej_de(meses[-1]):
            # ejercicio cerrado: el WACC oficial de Rentabilidad (una sola cifra por ejercicio para toda la plataforma)
            ap = {k: float(v) for k, v in (o.get("aporte") or {}).items()}
            vigente = {"wacc": float(o["wacc"]), "ke": o.get("ke"), "kd": o.get("kd"), "embi": o.get("embi"), "rf": o.get("rf"), "erp": o.get("erp"),
                       "de": o.get("de"), "aporte": ap, "pesos": {"Patrimonio neto": o.get("w_eq"), "Bancos": o.get("w_banco"),
                       "Proveedores con interés": o.get("w_prov_con"), "Proveedores sin costo": o.get("w_prov_sin")}, "revisado": f"EJ{e % 100:02d} oficial"}
            vigente = separar_tasa_cero(vigente, P0.get(e, 0.0))
            w[m] = vigente
            continue
        if vigente is None or str(vigente.get("revisado", "")).startswith("EJ") or int(m[5:7]) in (3, 6, 9, 12):
            # revisión del 30/11/2026 (punto 6, regla M1): la misma tabla y fórmula que el EVA oficial (parametros_capital: βpaís, R²,
            # primas de tamaño e iliquidez). El ejercicio en curso toma Rf y ERP de la tabla, con su fuente y fecha.
            if e in RF:
                rf, erp = RF[e], ERP[e]
            else:
                rf, erp = PCV["rf"], PCV["erp"]
            idx = [x for x in EMBI.index if x <= m][-6:]
            embi = float(EMBI[idx].mean()) if idx else 0.06
            pv = max(X.proveedores_p[m], 0.0)
            pp_, tp_ = prov_de(e)
            pc, ps = pv * pp_, pv * (1 - pp_)
            banco = max(X.deuda_bancaria_p[m], 0.0)
            pn = X.patrimonio_p[m]
            de = min(max(banco / pn, 0.0), DE_MAX) if pn > 0.5 else DE_MAX
            ke = PC.ke(rf, erp, embi, de, PCV)
            kd = BANC_M.get(e, BANC_M.get(e - 1, rf + SPREAD_BANCO))
            pnw = max(pn, 0.0)
            tot = pnw + banco + pc + ps
            ap = {"Patrimonio neto": pnw * ke / tot, "Bancos": banco * kd * (1 - T) / tot,
                  "Proveedores con interés": pc * tp_ * (1 - T) / tot, "Proveedores sin costo": 0.0}
            vigente = {"wacc": sum(ap.values()), "ke": ke, "kd": kd, "i_prov": tp_, "embi": embi, "rf": rf, "erp": erp, "de": de, "aporte": ap,
                       "pesos": {"Patrimonio neto": pnw / tot, "Bancos": banco / tot, "Proveedores con interés": pc / tot, "Proveedores sin costo": ps / tot},
                       "revisado": m}
            vigente = separar_tasa_cero(vigente, P0.get(e, P0.get(e - 1, 0.0)))
        w[m] = vigente
    X["wacc_bruto"] = pd.Series({m: v["wacc"] for m, v in w.items()})
    def _wacc_emp(m, v):
        ke, kd = v.get("ke"), (v.get("kd_promedio") if v.get("kd_promedio") is not None else v.get("kd"))   # kd de toda la cartera (con tasa 0)
        pn, b, t0 = max(float(X.patrimonio_p[m]), 0.0), max(float(X.deuda_bancaria_p[m]), 0.0), float(X.tasa0_p.get(m, 0.0) or 0.0)
        bc = max(b - t0, 0.0)
        pp_, tp_ = prov_de(ej_de(m))
        pc = max(float(X.proveedores_p[m]), 0.0) * pp_
        if ke is None or kd is None or pn + bc + pc < 0.5:
            return v["wacc"]
        return (pn * ke + b * kd * (1 - T) + pc * tp_ * (1 - T)) / (pn + bc + pc)
    # 01/12/2026 (JPR, «corregilo»): una sola fecha y una sola deuda, igual que rentabilidad/roic_descompuesto.py. Bancos, proveedores
    # con costo y patrimonio operativo del MISMO promedio de 12 meses que el capital; Ke apalancado con bancos con costo + proveedores
    # con costo sobre el PN operativo (parametros_capital.costo_coherente). Los pesos/aportes de «w» siguen siendo los brutos (pantalla).
    try:
        _r12 = lambda c: _CEm[c].rolling(12, min_periods=12).mean().reindex(meses)
        _bc12, _pc12, _bt12 = _r12("Deudas financieras con costo"), _r12("Proveedores con costo"), _r12("Deudas financieras")
    except Exception:  # noqa: BLE001
        _bc12 = None

    def _wacc_coh(m, v):
        if _bc12 is None or pd.isna(_bc12.get(m)) or pd.isna(X.K_p.get(m)) or v.get("rf") is None or v.get("erp") is None:
            return None
        kd = v.get("kd_promedio") if v.get("kd_promedio") is not None else v.get("kd")
        ip = v.get("i_prov") if v.get("i_prov") is not None else prov_de(ej_de(m))[1]
        return PC.costo_coherente(float(X.K_p[m]), float(_bc12[m]), float(_pc12[m]), float(_bt12[m]), float(kd), float(ip),
                                  float(v["rf"]), float(v["erp"]), float(v["embi"]), PCV)

    wc = {}
    for m, v in list(w.items()):
        c = _wacc_coh(m, v)
        if c is not None:
            wc[m] = c["wacc"]
            w[m] = dict(v, ke=c["ke"], de=c["de"], de_raw=c["de_raw"], tope_de=c["tope"], pn_op=c["pnop"], coherente=True,
                       i_prov=v.get("i_prov") if v.get("i_prov") is not None else prov_de(ej_de(m))[1])
    X["wacc"] = pd.Series({m: (wc[m] if m in wc else _wacc_emp(m, v)) for m, v in w.items()})
    X["spread"] = X.roic - X.wacc
    X["spread_rep"] = X.roic_rep - X.wacc
    X["eva"] = X.nopat - X.wacc * X.K_p
    X["eva_rep"] = X.nopat_rep - X.wacc * X.K_p
    X["margen_nopat"] = X.nopat / X.ventas
    X["rotacion"] = X.ventas / X.K_p
    X["m_min"] = X.wacc / X.rotacion
    # ③ ciclo de conversión (días; saldos promedio de 12 meses, Ec. 7.1 y 7.2)
    # 01/12/2026 (JPR: «todas las cifras comparables de un período a otro»): el crédito a clientes suma los cheques de clientes por
    # vencer (en cartera y endosados o descontados, pentagono/credito_clientes.py). Hasta EJ21 el crédito se daba con cheques que salían
    # del balance; desde EJ24, en cuenta corriente: sólo con 1.1.03.01 EJ16 daba 10 días contra 100 de hoy (comparable: 33 contra 109).
    # Lo que financian los cheques endosados se suma a los proveedores: el ciclo y el capital no cambian por la forma de dar crédito.
    X["d_cobro_ctacte"] = X.deudores_p / X.ventas * 365
    X["credito_clientes_p"] = X.deudores_p
    X["cheques_fuera_balance_p"] = 0.0
    X["cheques_cartera_p"] = 0.0
    try:
        from pentagono import credito_clientes as _CC
        _cc = _CC.serie12().reindex(meses)
        _ok = _cc.credito.notna()
        X.loc[_ok, "credito_clientes_p"] = _cc.credito[_ok]
        X.loc[_ok, "cheques_fuera_balance_p"] = _cc.fuera_balance[_ok]
        X.loc[_ok, "cheques_cartera_p"] = _cc.cartera[_ok]
    except Exception:
        import traceback; traceback.print_exc()
    X["proveedores_ef_p"] = X.proveedores_p + X.cheques_fuera_balance_p
    X["d_cobro"] = X.credito_clientes_p / X.ventas * 365
    X["d_inv"] = X.inventario_p / X.cmv * 365
    X["d_prov"] = X.proveedores_ef_p / X.cmv * 365
    X["cce"] = X.d_cobro + X.d_inv - X.d_prov
    X["ccev"] = X.d_cobro + (X.d_inv - X.d_prov) * X.cmv / X.ventas
    # revisión del 30/11/2026 (punto 4): ciclo «sin plazo gratuito». Sólo resta la parte del plazo de proveedores que no cuesta
    # (proveedores sin costo y préstamos a tasa 0); el crédito de proveedores con interés es deuda, no ciclo. Peso de cada fuente: el WACC del mes.
    fr = {}
    for m, v in w.items():
        P_ = v.get("pesos") or {}
        gratis = (P_.get("Proveedores sin costo") or 0) + (P_.get("Préstamos a tasa 0") or 0)
        tot_p = gratis + (P_.get("Proveedores con interés") or 0)
        fr[m] = gratis / tot_p if tot_p else 1.0
    X["prov_gratis"] = pd.Series(fr)
    # 03/12/2026 (JPR, «corregí el ciclo sin plazo gratuito»): desde el capital empleado v2 (30/11) los pesos del WACC de los ejercicios
    # cerrados traen «Proveedores sin costo» = 0 (ya restan en el capital), así que el cociente de arriba daba 0 y el ciclo libre restaba
    # nada de proveedores (EJ16 107 días en lugar de 63). Ahora sale de los saldos: promedio de 12 meses de capital_empleado.py.
    #   gratis = proveedores sin costo + cheques de clientes endosados + préstamos a tasa 0 (no cobran interés)
    #   ciclo libre (días de venta) = (crédito a clientes + stock − gratis) ÷ venta × 365
    #   prov_gratis = gratis ÷ (proveedores con los endosados + tasa 0): la parte del plazo de terceros que no cuesta
    _gratis = None
    try:
        _r12g = lambda c: _CEm[c].rolling(12, min_periods=12).mean().reindex(meses)
        _ps12 = -_r12g("Proveedores sin costo")
        _t012 = (-_r12g("Préstamos a tasa 0")).fillna(0.0)
        _gratis = _ps12 + X.cheques_fuera_balance_p + _t012
        _okg = _gratis.notna()
        X.loc[_okg, "prov_gratis"] = (_gratis / (X.proveedores_ef_p + _t012)).where(_okg)
    except Exception:  # noqa: BLE001
        import traceback; traceback.print_exc()
    # revisión del 30/11/2026 (punto 5): doble serie, capital neto de las fuentes sin costo (propuesta al Directorio; la oficial sigue bruta).
    # K neto = K × (1 − peso de las fuentes a costo cero); vara neta = WACC ÷ (1 − ese peso). El cargo por capital no cambia: mismo EVA.
    wl = {}
    for m, v in w.items():
        P_ = v.get("pesos") or {}
        wl[m] = (P_.get("Proveedores sin costo") or 0) + (P_.get("Préstamos a tasa 0") or 0)
    X["peso_sin_costo"] = pd.Series(wl)
    # 03/12/2026: el capital oficial (capital empleado v2, 30/11) ya está neto de las fuentes sin costo. Restarlas de nuevo contaba dos
    # veces (desde jul-26 K neto 36,7 contra 49,2). La doble serie queda igual a la oficial: peso sin costo = 0.
    X["peso_sin_costo"] = 0.0
    X["K_neto"] = X.K_p * (1 - X.peso_sin_costo)
    X["wacc_neto"] = X.wacc / (1 - X.peso_sin_costo)
    X["roic_neto"] = X.nopat / X.K_neto
    X["roic_rep_neto"] = X.nopat_rep / X.K_neto
    X["spread_neto"] = X.roic_neto - X.wacc_neto
    X["spread_rep_neto"] = X.roic_rep_neto - X.wacc_neto
    X["eva_neto"] = X.nopat - X.wacc_neto * X.K_neto
    X["ccev_libre"] = X.d_cobro + (X.d_inv - X.d_prov * X.prov_gratis) * X.cmv / X.ventas
    if _gratis is not None:                                    # directo de los saldos (03/12/2026); fuera de la serie del capital, queda la fórmula
        _lib = (X.credito_clientes_p + X.inventario_p - _gratis) / X.ventas * 365
        X.loc[_lib.notna(), "ccev_libre"] = _lib[_lib.notna()]
    # ② momentum (Ec. 4.1 sobre 12 m móviles, 4.2 Stewart, 4.4 calidad / prestado)
    s12 = lambda c: X[c].shift(12)
    X["momentum"] = (X.eva - s12("eva")) / s12("ventas")
    X["momentum_rep"] = (X.eva_rep - s12("eva_rep")) / s12("ventas")
    X["mom_productividad"] = X.eva / X.ventas - s12("eva") / s12("ventas")
    X["mom_crecimiento"] = X.eva / X.ventas * (X.ventas / s12("ventas") - 1)
    dK = X.K_p - s12("K_p")
    X["ronic"] = np.where(dK.abs() > 0.05 * X.K_p, (X.nopat - s12("nopat")) / dK, np.nan)
    # RONIC de 3 años (Ec. 5.3) sólo cuando es interpretable:
    #  · la base (t − 36) tiene que ser un promedio de 12 meses completo (antes el capital promedio está a medio armar y da cualquier cosa);
    #  · tiene que haber capital nuevo material: ΔK > 20 % del capital de partida. Con ΔK chico el cociente explota (±300 %),
    #    y con ΔK negativo (desinversión) una caída del NOPAT daría un RONIC positivo engañoso. En esos meses queda vacío.
    K36 = X.K_p.shift(36)
    dK3 = X.K_p - K36
    # la serie publicada arranca en jun-12 (antes los saldos patrimoniales no son confiables): el primer capital promedio completo es jun-13
    base_ok = pd.Series(X.index, index=X.index).shift(36).fillna("") >= "2013-06"
    ok3 = base_ok & (dK3 > 0.20 * K36.abs())
    X["ronic3"] = np.where(ok3, (X.nopat - X.nopat.shift(36)) / dK3, np.nan)
    X["ronic_rep3"] = np.where(ok3, (X.nopat_rep - X.nopat_rep.shift(36)) / dK3, np.nan)
    X["mom_calidad"] = (X.ronic - X.wacc) * dK / s12("ventas")
    X["mom_prestado"] = -(X.wacc - s12("wacc")) * s12("K_p") / s12("ventas")
    X["aceleracion"] = X.momentum - X.momentum.shift(12)
    X["margen_eva"] = X.eva / X.ventas
    # identidad del pentágono (Ec. 1.13): ΔEVA = (RONIC − WACC_t)·ΔCI − ΔWACC·CI_{t−1}
    X["d_eva"] = X.eva - s12("eva")
    X["d_eva_ronic"] = (X.nopat - s12("nopat")) - X.wacc * dK            # (RONIC − WACC)·ΔCI
    X["d_eva_wacc"] = -(X.wacc - s12("wacc")) * s12("K_p")
    # ⑤ probabilidad (Ec. 9.1): σ de las variaciones de 12 meses del spread en los últimos 5 años + σ de medición (Ec. 2.8)
    ds = (X.spread - X.spread.shift(12))
    X["sigma_s"] = ds.rolling(60, min_periods=24).std()
    sig_med = (X.roic - X.roic_rep).abs().rolling(36, min_periods=12).mean() / 4
    X["sigma_tot"] = np.sqrt(X.sigma_s ** 2 + sig_med ** 2)
    X["p_eva_neg"] = [NormalDist().cdf(-s / sg) if pd.notna(s) and pd.notna(sg) and sg > 0 else np.nan for s, sg in zip(X.spread, X.sigma_tot)]
    X["dez"] = X.spread / X.sigma_tot
    # índice del pentágono (Ec. 11.3)
    L = lambda x: 1 / (1 + math.exp(-x))
    ip, coh, pts = [], [], []
    for m in meses:
        s, mo, cc, rn, w_, p = (X.at[m, k] for k in ("spread", "momentum", "ccev", "ronic3", "wacc", "p_eva_neg"))
        if any(pd.isna(v) for v in (s, mo, cc, w_, p)):
            ip.append(np.nan); coh.append(np.nan); pts.append(None); continue
        rr = (rn - w_) * 100 if pd.notna(rn) else 0.0
        q = [L(s * 100 / 4), L(mo * 100 / 1.5), L(-(cc - CCE_SECTOR) / 30), L(rr / 6), 1 - p]
        ip.append(sum(q[i] * q[(i + 1) % 5] for i in range(5)) / 5)
        coh.append(1 - float(np.std(q)) / 0.5)
        pts.append(q)
    X["ip"] = ip
    X["coherencia"] = coh

    # ---- mensual (el mes solo, para la apertura del último ejercicio)
    Mx = pd.DataFrame(index=meses)
    for c in REP + NOREP + ["ventas", "cmv", "ebit_inf"]:
        Mx[c] = R[c]
    Mx["K"] = R.K_empleado
    Mx["wacc"] = X.wacc
    Mx["nopat"] = (R[REP].sum(axis=1) + R[NOREP].sum(axis=1)) * (1 - T)
    Mx["nopat_rep"] = R[REP].sum(axis=1) * (1 - T)
    Mx["cargo"] = X.wacc * R.K / 12
    Mx["eva"] = Mx.nopat - Mx.cargo
    Mx["eva_rep"] = Mx.nopat_rep - Mx.cargo
    Mx["roic_anualizado"] = np.nan    # nunca un mes × 12: queda vacío a propósito

    # auditoría 24/11/2026: el mes calendario en curso está incompleto (p. ej. nov-26 al día 21: 6,15 M de venta contra 9,89 M de
    # nov-25) y metido en 12 meses móviles distorsiona ventas, ROIC y EVA. La serie termina en el último mes completo, el mismo
    # «cerrado» que usan Dirección, Equilibrio y Reporting. DESAB_PENTAGONO_MES_ABIERTO=1 lo vuelve a incluir (rotulado «parcial»).
    hoy_ym = pd.Timestamp.now().strftime("%Y-%m")
    abierto = os.environ.get("DESAB_PENTAGONO_MES_ABIERTO") == "1"
    ultimo = [m for m in meses if pd.notna(X.at[m, "roic"]) and (abierto or m < hoy_ym)][-1]
    # revisión del 30/11/2026 (punto 1): el titular, las alertas, la decisión y el Monte Carlo salen del último mes presentable
    # (cerrado o cerrado por calendario, estado_mes); los meses posteriores van como «avance», sin titular ni decisión.
    try:
        import estado_mes
        EM = estado_mes.estados()
        presentable = min(EM["ultimo_presentable"] or ultimo, ultimo)
        est_mes = {x["mes"]: x["estado"] for x in EM["meses"]}
    except Exception:
        import traceback; traceback.print_exc()
        presentable, est_mes = ultimo, {}
    out = {"generado": pd.Timestamp.now().isoformat(timespec="seconds"), "unidad": "M USD", "t": T, "cce_sector": CCE_SECTOR,
           "ultimo": ultimo, "ultimo_presentable": presentable, "rep": REP, "norep": NOREP, "explica": _explica(prov_de, ej_de(ultimo)), "concepto_de": CONCEPTO_DE,
           "control_max": float(R.control.abs().max()),
           "meses": [], "ejercicios": [], "wacc_detalle": {m: w[m] for m in meses if m in w and m >= "2015-07"}}
    cols_x = ["ventas", "cmv", "rep", "norep", "nopat", "nopat_rep", "K_p", "deudores_p", "inventario_p", "bienes_uso_p", "proveedores_p",
              "credito_clientes_p", "cheques_fuera_balance_p", "cheques_cartera_p", "proveedores_ef_p", "d_cobro_ctacte",
              "roic", "roic_rep", "roic_norep", "wacc", "wacc_bruto", "K_bruto", "spread", "spread_rep", "eva", "eva_rep", "margen_nopat", "rotacion", "m_min",
              "d_cobro", "d_inv", "d_prov", "cce", "ccev", "ccev_libre", "prov_gratis", "peso_sin_costo", "K_neto", "wacc_neto", "roic_neto",
              "roic_rep_neto", "spread_neto", "spread_rep_neto", "eva_neto", "momentum", "momentum_rep", "mom_productividad", "mom_crecimiento", "mom_calidad",
              "mom_prestado", "aceleracion", "margen_eva", "ronic", "ronic3", "ronic_rep3", "d_eva", "d_eva_ronic", "d_eva_wacc",
              "sigma_s", "sigma_tot", "p_eva_neg", "dez", "ip", "coherencia"]
    for i, m in enumerate(meses):
        if m < "2012-06" or m > ultimo:
            continue
        f = {"ym": m, "ej": ej_de(m)}
        if m >= hoy_ym:
            f["parcial"] = True
        if m > presentable:
            f["avance"] = True
        f["estado_mes"] = est_mes.get(m, "cerrado" if m <= presentable else "en_cierre")
        f.update({c: _f(X.at[m, c]) for c in cols_x})
        f["causas12"] = {c: _f(X.at[m, c]) for c in REP + NOREP}
        f["puntajes"] = pts[i]
        f["mes"] = {c: _f(Mx.at[m, c]) for c in ["ventas", "cmv", "ebit_inf", "K", "nopat", "nopat_rep", "cargo", "eva", "eva_rep"]}
        f["mes"]["causas"] = {c: _f(Mx.at[m, c]) for c in REP + NOREP}
        out["meses"].append(f)
    for e in sorted(set(ej)):
        o = OF.get(e)
        if not o or o.get("roic") is None:
            continue
        out["ejercicios"].append({k: o.get(k) for k in ("ej", "ventas", "K", "roic", "roic_rep", "roic_norep", "wacc", "wacc_cc", "ke", "kd", "embi",
                                                        "eva", "eva_rep", "eva_norep", "rep", "norep", "aporte", "dias", "rotacion", "margen_rep",
                                                        "w_eq", "w_banco", "w_prov_con", "w_prov_sin")})
    base_mc = [f for f in out["meses"] if f["ym"] <= presentable]
    out["montecarlo"] = montecarlo(base_mc, w.get(presentable))
    out["montecarlo"]["mes"] = presentable
    # punto 2 de la revisión: una sola probabilidad de EVA negativo, la del Monte Carlo de 10.000 iteraciones sobre el mes presentable.
    # La analítica Φ(−spread ÷ σ) queda en la serie como referencia histórica (permite comparar meses viejos), no como cifra oficial.
    out["p_eva_neg_oficial"] = {"valor": out["montecarlo"]["p_eva_neg"], "mes": presentable, "metodo": "Monte Carlo de 10.000 iteraciones, semilla 2026",
                                "historica": base_mc[-1]["p_eva_neg"], "metodo_historica": "Φ(−spread ÷ σ), referencia histórica"}
    base_mc[-1]["p_eva_neg_mc"] = out["montecarlo"]["p_eva_neg"]      # la fila del mes presentable lleva la cifra oficial
    out["alertas"], out["narrativa"] = alertas(base_mc[-1], out["montecarlo"]["p_eva_neg"])
    out["narrativa"]["mes"] = presentable
    return out


# ------------------------------------------------------------------ alertas y narrativa (Tabla 12.3 y §12)
def alertas(f: dict, p_mc: float | None = None):
    A = [
        ("① Spread", "Spread negativo", "s < 0", f["spread"] is not None and f["spread"] < 0, "Gerente general", f["spread"]),
        ("② Momentum", "Momentum negativo", "ΔEVA ÷ ventas < 0", f["momentum"] is not None and f["momentum"] < 0, "Gerente general", f["momentum"]),
        ("③ Ciclo", "Ciclo alejado del sector", f"CCEv sin plazo gratuito > {CCE_SECTOR:.0f} + 30 días",
         (f.get("ccev_libre") if f.get("ccev_libre") is not None else f["ccev"] or 0) > CCE_SECTOR + 30, "Comercial y compras",
         f.get("ccev_libre") if f.get("ccev_libre") is not None else f["ccev"]),
        ("④ RONIC", "Capital nuevo destruye valor", "RONIC 3 años < WACC", f["ronic3"] is not None and f["wacc"] is not None and f["ronic3"] < f["wacc"], "Comité de inversiones", f["ronic3"]),
        ("⑤ Probabilidad", "Destrucción probable", "P(EVA < 0) > 50 % (Monte Carlo)", (p_mc if p_mc is not None else f["p_eva_neg"] or 0) > 0.5, "Directorio",
         p_mc if p_mc is not None else f["p_eva_neg"]),
        ("Índice", "Pentágono desequilibrado", "IP < 0,25", f["ip"] is not None and f["ip"] < 0.25, "Directorio", f["ip"]),
    ]
    al = [{"indicador": a[0], "alerta": a[1], "umbral": a[2], "activa": bool(a[3]), "responde": a[4], "valor": a[5]} for a in A]
    s, mo = f["spread"] or 0, f["momentum"] or 0
    tit = ("Crea valor y acelera" if s >= 0 and mo >= 0 else "Crea valor, pero la ventaja se erosiona" if s >= 0 else
           "Destruye valor, pero se recupera" if mo >= 0 else "Destruye valor y empeora")
    cal = f.get("mom_calidad"); pre = f.get("mom_prestado")
    porque = ("El cambio del EVA es de calidad: el capital nuevo rinde más que el WACC." if cal is not None and pre is not None and abs(cal) >= abs(pre) and cal > 0
              else "El cambio del EVA es prestado: lo explica el movimiento del costo del capital, no la operación." if pre is not None and cal is not None and abs(pre) > abs(cal)
              else "El capital nuevo rinde menos que el WACC: crecer, hoy, resta valor.")
    prim = next((a for a in al if a["activa"]), None)
    accion = f"Primera alerta activa: {prim['alerta'].lower()} ({prim['indicador']}). Responde: {prim['responde']}." if prim else "Sin alertas activas."
    decision = {"① Spread": "aprobar el plan de margen a reposición y estructura que lleve el spread repetible a cero en tres años",
                "② Momentum": "fijar la meta de momentum de calidad del ejercicio y atar el bono a ese número",
                "③ Ciclo": "aprobar la política de plazo por grado de riesgo y el tope de días de inventario",
                "④ RONIC": "frenar el crecimiento que no rinde el WACC y revisar el registro de inversiones",
                "⑤ Probabilidad": "definir el apetito de riesgo: hasta qué probabilidad de EVA negativo se acepta",
                "Índice": "equilibrar el pentágono atacando su vértice más corto"}.get(prim["indicador"] if prim else "", "sostener el plan vigente")
    return al, {"titular": tit, "porque": porque, "accion": accion, "decision": f"Decisión que se pide al directorio: {decision}."}


# ------------------------------------------------------------------ Monte Carlo (Tabla 9.1, Ec. 9.2), calibrado con la historia de DESAB
def montecarlo(meses: list[dict], wv: dict | None, n: int = 10_000, semilla: int = 2026) -> dict:
    ult = meses[-1]
    jun = [f for f in meses if f["ym"][5:7] == "06" and f["ventas"]]
    g_hist = [jun[i]["ventas"] / jun[i - 1]["ventas"] - 1 for i in range(1, len(jun))][-8:]
    mg_hist = [f["margen_nopat"] for f in jun if f["margen_nopat"] is not None][-8:]
    V0, K0 = ult["ventas"], ult["K_p"]
    dc, di = ult["d_cobro"], ult["d_inv"]
    cmv_v = ult["cmv"] / ult["ventas"]
    bu = ult["K_p"] - ult["credito_clientes_p"] - ult["inventario_p"]      # el resto del capital (no se mueve con la venta en la simulación)
    w0 = ult["wacc"]
    sens_rp = (wv or {}).get("pesos", {}).get("Patrimonio neto", 0.19)
    mu = np.array([float(np.median(g_hist)), float(ult["margen_nopat"]), dc + di * cmv_v, 0.0, 0.0])   # base «sigue igual»: margen de hoy
    sd = np.array([max(float(np.std(g_hist)), 0.06), max(float(np.std(mg_hist)), 0.012), 10.0, 0.025, 0.004])
    C = np.eye(5)
    for (i, j), r in {(1, 3): -0.5, (1, 2): -0.3, (2, 3): 0.4}.items():
        C[i, j] = C[j, i] = r
    Lc = np.linalg.cholesky(C)
    rng = np.random.default_rng(semilla)
    Z = rng.standard_normal((n, 5))
    t4 = rng.standard_t(4, n) / math.sqrt(2.0)          # t de Student 4 g.l. reescalada a varianza 1
    Z[:, 3] = t4
    Y = Z @ Lc.T * sd + mu
    g, mg, dias, rp, rf = Y.T
    V1 = V0 * (1 + g)
    K1 = bu + V1 * dias / 365
    W = w0 + sens_rp * rp + rf
    eva = V1 * mg - W * (K0 + K1) / 2
    roic = V1 * mg / ((K0 + K1) / 2)
    p5, p50, p95 = np.percentile(eva, [5, 50, 95])
    media = float(eva.mean())
    cola = eva[eva <= p5]
    s_esp = float(np.mean(roic - W)); s_sd = float(np.std(roic - W))
    dez = s_esp / s_sd if s_sd else None
    # escala de valor (distancia al EVA cero), con prefijo «V-» para no confundirla con la calificación crediticia de Merton (revisión 30/11, punto 4)
    cal = "V-AAA" if dez >= 2 else "V-A" if dez >= 1 else "V-BBB" if dez >= 0 else "V-BB" if dez >= -1 else "V-C"
    hist, bordes = np.histogram(eva, bins=60)
    contrib = {}
    nombres = ["Crecimiento de ventas", "Margen NOPAT", "Ciclo (días)", "Riesgo país", "Tasa libre de riesgo"]
    for k in range(5):
        Yk = Y.copy(); Yk[:, k] = mu[k]
        gk, mk, dk, rpk, rfk = Yk.T
        V1k = V0 * (1 + gk); K1k = bu + V1k * dk / 365
        ek = V1k * mk - (w0 + sens_rp * rpk + rfk) * (K0 + K1k) / 2
        contrib[nombres[k]] = float(eva.std() - ek.std())
    exc = np.linspace(eva.min(), eva.max(), 50)
    return {"n": n, "semilla": semilla, "p_eva_neg": float((eva < 0).mean()), "media": media, "p5": float(p5), "p50": float(p50), "p95": float(p95),
            "ear": media - float(p5), "cvar": float(cola.mean()), "dez": dez, "calificacion": cal,
            "hist": {"n": hist.tolist(), "bordes": bordes.tolist()}, "excedencia": {"x": exc.tolist(), "p": [float((eva < x).mean()) for x in exc]},
            "contribucion": contrib,
            "supuestos": [{"motor": nombres[i], "media": float(mu[i]), "desvio": float(sd[i]),
                           "dist": "t de Student 4 g.l." if i == 3 else "Normal"} for i in range(5)],
            "correlaciones": "Margen −0,5 con riesgo país y −0,3 con el ciclo; ciclo +0,4 con riesgo país (Tabla 9.1). Cholesky.",
            "base": {"ventas": V0, "K": K0, "wacc": w0, "sens_riesgo_pais": sens_rp}}


def generar() -> dict:
    d = calcular()
    SALIDA.parent.mkdir(exist_ok=True)
    SALIDA.write_text(json.dumps(d, ensure_ascii=False, allow_nan=False, default=lambda o: None), encoding="utf-8")
    return d


def leer() -> dict:
    fuentes = [BI / "metricas" / "metricas_mensuales.csv", AQUI.parent / "rentabilidad" / "roic_descompuesto.json", pathlib.Path(__file__)]
    faltan = [str(p) for p in fuentes if not p.exists()]
    if not faltan and (not SALIDA.exists() or any(p.stat().st_mtime > SALIDA.stat().st_mtime for p in fuentes)):
        return generar()
    d = json.loads(SALIDA.read_text(encoding="utf-8"))
    if faltan:
        # revisión del 30/11/2026 (punto 12): sin la carpeta de datos no se sirve la serie anterior en silencio
        d["aviso_datos"] = ("No se encuentran los datos de origen (" + "; ".join(faltan) + "). La serie que se muestra es la generada el "
                            + str(d.get("generado", "?"))[:16].replace("T", " ") + " y puede estar desactualizada. Fijar DESAB_BI_DATOS en el servidor.")
    return d


if __name__ == "__main__":
    d = generar()
    u = d["meses"][-1]
    print("último", d["ultimo"], "control", round(d["control_max"], 6))
    for k in ("roic", "roic_rep", "roic_norep", "wacc", "spread", "eva", "momentum", "ronic3", "ccev", "p_eva_neg", "ip"):
        print(k, u[k])
    jun = next(f for f in d["meses"] if f["ym"] == "2026-06")
    print("EJ26 TTM jun:", {k: round(jun[k], 4) for k in ("roic", "roic_rep", "roic_norep", "wacc", "eva")})
    print("EJ26 oficial:", {k: round(d["ejercicios"][-1][k], 4) for k in ("roic", "roic_rep", "roic_norep", "wacc", "eva")})
    print("MC", {k: d["montecarlo"][k] for k in ("p_eva_neg", "media", "p5", "p95", "calificacion")})
    print(d["narrativa"])
