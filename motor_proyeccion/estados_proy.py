"""Fase 5 · tres estados proyectados e integrados: resultados (mes), situación patrimonial (mes) y flujo de fondos (mes y día por banco).

Orden de cálculo (pedido, punto 6): primero entrenar y predecir (Fase 4: venta por rubro, compras, curvas), después propagar.

Relaciones aprendidas de la historia (todas se recalculan en cada corrida y se informan en `relaciones`):
  1. Operaciones → renglones del estado de resultados. Cada dólar vendido se asienta en distintos renglones (EJ26: 62,5 M insumos en
     ventas, 41,2 M granos en ventas, 30,4 M de cuenta y orden en comisiones, 4,2 M de recargos en resultados financieros, 2,5 M de
     combustibles en logística). Se aprende la parte de cada renglón por grupo (insumos / granos) en los 12 meses previos, cruzando
     cada operación con su asiento.
  2. Costo de ventas = ventas netas × (costo / ventas del mayor, 12 meses). Comisiones netas y otros resultados por ventas: % de la venta.
  3. Gastos de estructura (comercialización, administración, logística) = mismo mes del año anterior × (1 + β · crecimiento de la venta),
     β = elasticidad estimada con los ejercicios EJ15–EJ26 (regresión de la variación logarítmica del gasto contra la de la venta).
  4. Patrimonio por días, con la estacionalidad de cada mes del año (mediana de los últimos 3 ejercicios del mismo mes):
        cuentas por cobrar = días de cobro × venta de 12 meses / 365 (venta de operaciones, la que factura al cliente)
        bienes de cambio   = días de inventario × costo de ventas de 12 meses / 365
        proveedores        = días de proveedores × compras de 12 meses / 365   (financiamiento espontáneo)
     Créditos impositivos, otras cuentas por cobrar, deudas fiscales, laborales y otras: mismo mes del año anterior (estacionalidad).
  5. Bienes de uso: inversión mensual = promedio de 36 meses de las facturas de compra imputadas a bienes de uso e intangibles; amortización = tasa mensual de 12 meses × saldo,
     con la amortización medida en las cuentas de gasto (las de amortización acumulada traen la reexpresión).
  6. Financiamiento con circularidad: si el DISPONIBLE (caja sin la cartera de cheques, certificados ni remesas) cae bajo la caja mínima
     operativa configurada en tesorería (la misma de la caja multiescala; si no está, percentil 25 de caja / venta, 36 meses), se toma
     deuda; si sobra, se cancela. Interés = costo efectivo medido de la deuda bancaria (kd, roic_descompuesto) × préstamos promedio; el de
     los proveedores ya está en el precio de compra (29/11).
     El interés baja el resultado, que baja la caja, que pide más deuda: se itera hasta que la deuda de cada mes cambia menos de 1 USD.
  7. Impuesto a las ganancias: tasa efectiva de los últimos 3 ejercicios sobre el resultado antes de impuestos (si es positivo).
Base de USD: los saldos en pesos se proyectan en USD constantes (escenario base sin devaluación ni rentas de régimen); la diferencia de
conversión y las diferencias de cambio son escenarios de la Fase 7.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C
from . import estados_hist as EH

PARTIDAS_DIAS = {"Cuentas por cobrar a clientes en moneda": "venta", "Bienes de cambio": "costo", "Proveedores de bienes y servicios": "compras"}
ESTACIONALES = ["Créditos impositivos", "Otras cuentas por cobrar en moneda", "Deudas fiscales", "Deudas laborales y previsionales", "Otras deudas",
                "Participaciones en subsidiarias, asociadas y negocios conjuntos", "Activos intangibles",
                "Otras cuentas por cobrar no corrientes", "Deudas fiscales no corrientes", "Otras deudas no corrientes",
                "Préstamos y otros pasivos financieros no corrientes"]
# inversiones financieras: decisión de tesorería (FCI, cauciones, coberturas), no una relación con la operación. En el base quedan en
# el saldo de partida; la Fase 7 las mueve como escenario (24/11: el motor copiaba la compra de 3,3 M de mayo de 2026)
CONSTANTES = ["Inversiones financieras"]
MESES_EMPALME = 3


def _ej(m: str) -> int:
    return int(m[:4]) + (1 if int(m[5:7]) >= 7 else 0)


def reparto_renglones(hasta: str) -> dict:
    """Parte de la venta de operaciones (insumos y granos) que cae en cada renglón del estado de resultados, 12 meses previos."""
    R = EH._rubros()
    M = EH.mapa_cuentas()
    d0 = str(pd.Period(hasta, "M") - 11) + "-01"
    d1 = (pd.Period(hasta, "M").end_time).strftime("%Y-%m-%d")
    con = C.duck(lectura=True)
    a = con.execute("""WITH t AS (SELECT CAST(fecha AS DATE) f, tc FROM tc_diario WHERE tc > 0),
        ids AS (SELECT DISTINCT id_trans, 'insumos' o FROM ventas WHERE fecha BETWEEN ? AND ?
                UNION SELECT DISTINCT id_trans, 'granos' FROM v_granos_venta WHERE fecha BETWEEN ? AND ?),
        x AS (SELECT CAST(a.fecha AS DATE) f, a.cuenta, a.debe - a.haber ars, ids.o FROM asientos a JOIN ids USING (id_trans) WHERE a.status <> 0)
        SELECT x.o, x.cuenta, sum(-x.ars / t.tc) usd FROM x ASOF LEFT JOIN t ON x.f >= t.f GROUP BY ALL""", [d0, d1, d0, d1]).df()
    vin = con.execute("SELECT sum(usd) FROM v_ventas WHERE fecha BETWEEN ? AND ?", [d0, d1]).fetchone()[0]
    vgr = con.execute("SELECT sum(usd) FROM v_granos_venta WHERE fecha BETWEEN ? AND ?", [d0, d1]).fetchone()[0]
    con.close()
    a = a.merge(M[["cuenta", "estado", "rubro"]], on="cuenta")
    a = a[(a.estado == "ER") & a.rubro.isin([R.V, R.CYO, R.RFT, R.GL, R.ORV])]
    piv = a.groupby(["o", "rubro"]).usd.sum().unstack().fillna(0.0)
    base = {"insumos": vin, "granos": vgr}
    return {o: (piv.loc[o] / base[o]).to_dict() for o in piv.index}, {"venta_insumos_12m": vin, "venta_granos_12m": vgr}


def amortizacion_hist() -> pd.Series:
    """Amortización mensual en USD desde las cuentas de GASTO (5.x «amortiz…»). Las cuentas de amortización acumulada (1.2.02, 1.2.04)
    no sirven: incluyen la reexpresión (12 meses a oct-2026: 1,49 M USD contra 0,87 M de gasto)."""
    con = C.duck(lectura=True)
    am = con.execute(f"""WITH t AS (SELECT CAST(fecha AS DATE) f, tc FROM tc_diario WHERE tc > 0),
        a AS (SELECT CAST(a.fecha AS DATE) f, a.debe - a.haber ars FROM asientos a JOIN cat_cuentas k ON k.cuenta = a.cuenta
              WHERE a.status <> 0 AND k.codigo LIKE '5%' AND k.descripcion ILIKE '%amortiz%'
              AND a.asiento NOT IN (SELECT asiento FROM cat_apertura_cierre) AND a.asiento NOT IN {EH.REEXPRESION_SQL})
        SELECT strftime(a.f, '%Y-%m') mes, sum(a.ars / t.tc) usd FROM a ASOF LEFT JOIN t ON a.f >= t.f GROUP BY 1""").df().set_index("mes").usd
    con.close()
    return am.sort_index()


def relaciones(H: dict, hasta: str, venta_ops: pd.Series, compras_ops: pd.Series) -> dict:
    """Relaciones de la historia. venta_ops / compras_ops: series mensuales en USD de operaciones (venta total y compras de insumos)."""
    R = EH._rubros()
    er = EH.totalizar_er(H["er_usd"])
    esp = EH.resumen_esp(H["esp_usd"])
    esp.columns = [b for a, b in esp.columns]
    esp = esp.T.groupby(level=0).sum().T
    u12 = er.loc[:hasta].tail(12).sum()
    rel = {"costo_sobre_ventas": float(-u12[R.CV] / u12[R.V]),
           "orv_sobre_venta_ops": float(u12[R.ORV] / venta_ops.loc[:hasta].tail(12).sum())}
    # elasticidad de la estructura (EJ15–EJ26)
    est = (er[R.GC] + er[R.GA] + er[R.GL]).groupby([_ej(m) for m in er.index]).sum()
    ven = venta_ops.groupby([_ej(m) for m in venta_ops.index]).sum()
    ejs = [e for e in range(2015, 2027) if e in est.index and e in ven.index]
    x, y = np.diff(np.log(ven.loc[ejs].values)), np.diff(np.log(-est.loc[ejs].values))
    beta = float(np.polyfit(x, y, 1)[0]) if len(x) > 2 else 0.5
    rel["beta_estructura"] = float(np.clip(beta, 0.0, 1.5))
    # días por mes del año (mediana de los últimos 3 ejercicios), con base de 12 meses móviles
    v12 = venta_ops.rolling(12).sum()
    c12 = (-er[R.CV]).rolling(12).sum()
    q12 = compras_ops.rolling(12).sum()
    bases = {"venta": v12, "costo": c12, "compras": q12}
    dias = {}
    for part, b in PARTIDAS_DIAS.items():
        s = esp[part].abs() if part in esp else pd.Series(0.0, index=esp.index)
        dd = (s / bases[b].reindex(s.index) * 365).loc[:hasta].dropna().tail(36)
        dias[part] = dd.groupby([int(m[5:7]) for m in dd.index]).median().to_dict()
    rel["dias"] = dias
    # bienes de uso
    bu = esp.get("Bienes de uso", pd.Series(0.0, index=esp.index)).loc[:hasta]
    con = C.duck(lectura=True)
    am = amortizacion_hist()
    # inversión = facturas de compra imputadas a bienes de uso e intangibles (1.2.01, 1.2.03). El aumento del rubro en el mayor no sirve:
    # incluye la reexpresión (36 meses a oct-2026: 3,3 M USD/año contra 0,2–0,4 M de facturas).
    bruto = con.execute("""SELECT v.mes, sum(v.usd_firmado) usd FROM v_compras v JOIN cat_cuentas k ON k.cuenta = v.cuenta
                           WHERE k.codigo LIKE '1.2.01%' OR k.codigo LIKE '1.2.03%' GROUP BY 1""").df().set_index("mes").usd
    con.close()
    meses36 = pd.period_range(pd.Period(hasta, "M") - 35, hasta, freq="M").astype(str)
    rel["capex_mensual"] = float(bruto.reindex(meses36).fillna(0).clip(lower=0).mean())
    rel["amortizacion_mensual_sobre_saldo"] = float(am.reindex(meses36[-12:]).fillna(0).sum() / 12 / max(bu.tail(12).mean(), 1.0))
    # financiamiento: tasa del costo financiero medido y caja mínima
    # Tasa (29/11): costo efectivo MEDIDO de la deuda bancaria (financiamiento/medir.py vía rentabilidad/roic_descompuesto.json, cartera
    # real de préstamos con los de tasa 0), sólo sobre la deuda bancaria. El interés de los proveedores ya está dentro del costo de la
    # mercadería (precio financiado): cobrarlo aparte lo contaba dos veces. Antes la tasa salía de «intereses + otros resultados
    # financieros ÷ (deuda + proveedores)», que incluía 5,6 M de costo de granos mal ubicado (ver estados_hist.COSTO_GRANOS_EN_FINANCIEROS).
    import json as _json
    ofi = [r for r in _json.loads((C.RAIZ / "rentabilidad" / "roic_descompuesto.json").read_text(encoding="utf-8")) if r.get("kd")]
    kd = float(ofi[-1]["kd"])
    rel["kd_bancos_anual"], rel["kd_fuente"] = kd, f"rentabilidad/roic_descompuesto.json EJ{ofi[-1]['ej'] % 100}: {ofi[-1].get('fuente_kd', '')}"
    rel["tasa_mensual_financiera"] = kd / 12
    caja = esp.get("Caja y bancos", pd.Series(0.0, index=esp.index)).loc[:hasta].tail(36)
    rel["caja_minima_sobre_venta_mes"] = float(np.percentile(caja.values / venta_ops.reindex(caja.index).values, 25))
    # impuesto: tasa efectiva de 3 ejercicios
    g = er.groupby([_ej(m) for m in er.index])[[R.RAI, R.IG]].sum()
    g = g.loc[[e for e in (2024, 2025, 2026) if e in g.index]]
    rel["tasa_impuesto"] = float(np.clip(-g[R.IG].sum() / g[R.RAI].sum(), 0, 0.35)) if g[R.RAI].sum() > 0 else 0.35
    return rel


def proyectar(H: dict, rel: dict, reparto: dict, venta: pd.DataFrame, compras: pd.Series, hasta: str, max_iter: int = 100,
              otros_valores: pd.Series | None = None, minimo_disponible: float | None = None) -> dict:
    """venta: meses futuros × {insumos, granos} (USD de operaciones, media reconciliada de la Fase 4); compras: compras de insumos."""
    R = EH._rubros()
    er_h = EH.totalizar_er(H["er_usd"]).loc[:hasta]
    esp_h = EH.resumen_esp(H["esp_usd"]).loc[:hasta]
    sec = {b: a for a, b in esp_h.columns}
    esp_h.columns = [b for a, b in esp_h.columns]
    esp_h = esp_h.T.groupby(level=0).sum().T
    meses = list(venta.index)
    vt_hist = H["_venta_ops"].loc[:hasta]
    q_hist = H["_compras_ops"].loc[:hasta]
    vt = pd.concat([vt_hist, venta.sum(1)])
    q = pd.concat([q_hist, compras])
    ER = pd.DataFrame(0.0, index=meses, columns=R.ER)
    ins, gra = venta["insumos"], venta["granos"]
    ri, rg = reparto.get("insumos", {}), reparto.get("granos", {})
    ER[R.V] = ins * ri.get(R.V, 0) + gra * rg.get(R.V, 0)
    ER[R.CYO] = 0.0
    # escenarios (Fase 7): costo / ventas y multiplicador de estructura por mes; sin ellos, las relaciones aprendidas
    cmes = pd.Series(rel.get("costo_mes", {}), dtype=float).reindex(meses).fillna(rel["costo_sobre_ventas"])
    ER[R.CV] = -ER[R.V] * cmes
    ER[R.ORV] = venta.sum(1) * rel["orv_sobre_venta_ops"]
    # comisiones netas de cuenta y orden y recargos: mismo margen que en los 12 meses previos
    u12 = er_h.tail(12).sum()
    ER[R.CYO] = ins * (u12[R.CYO] / H["_venta_ins_12m"])
    recargos = ins * ri.get(R.RFT, 0)
    # estructura
    for k in (R.GC, R.GA, R.GL):
        for m in meses:
            ma = str(pd.Period(m, "M") - 12)
            base = er_h[k].get(ma, ER.at[ma, k] if ma in ER.index else 0.0)
            crec = vt[m] / vt[ma] - 1 if vt.get(ma) else 0.0
            ER.at[m, k] = base * (1 + rel["beta_estructura"] * crec) * rel.get("estructura_mult", {}).get(m, 1.0)
    for k in (R.PS, R.OIE):
        ER[k] = er_h[k].tail(12).mean()
    # patrimonio
    v12 = vt.rolling(12).sum()
    q12 = q.rolling(12).sum()
    cv_all = pd.concat([-er_h[R.CV], -ER[R.CV]])
    c12 = cv_all.rolling(12).sum()
    B = pd.DataFrame(index=meses, columns=esp_h.columns, dtype=float)
    ult = esp_h.loc[hasta]
    # empalme (24/11): el saldo real de partida no está en sus días estacionales; el desvío se va en MESES_EMPALME meses en lugar de saltar
    # todo en el primer mes. Días: d(m) = días estacionales(m) × (1 + (f0 − 1) × peso), f0 = días reales / días estacionales del mes de
    # partida. Partidas que copian el año anterior: saldo(m) = año anterior(m) + (real − año anterior del mes de partida) × peso.
    bases = {"venta": v12, "costo": c12, "compras": q12}
    mh = int(hasta[5:7])
    f0 = {}
    for part, b in PARTIDAS_DIAS.items():
        d_real = abs(ult.get(part, 0.0)) * 365 / bases[b][hasta] if bases[b][hasta] else np.nan
        d_est = rel["dias"][part].get(mh, np.nan)
        f0[part] = float(d_real / d_est) if d_est and np.isfinite(d_real) else 1.0
    rel["empalme_f0"] = f0
    for k, m in enumerate(meses, start=1):
        mm = int(m[5:7])
        peso = max(0.0, 1.0 - k / MESES_EMPALME)
        for part, b in PARTIDAS_DIAS.items():
            d = rel["dias"][part].get(mm, np.nan) * (1 + (f0[part] - 1) * peso)
            d += rel.get("dias_delta", {}).get(part, {}).get(m, 0.0)          # escenarios (Fase 7): días más o menos en ese mes
            sgn = np.sign(ult.get(part, 1.0)) or 1.0
            B.at[m, part] = sgn * d * bases[b][m] / 365
        for part in ESTACIONALES:
            if part in esp_h:
                desvio = ult[part] - esp_h[part].get(str(pd.Period(hasta, "M") - 12), ult[part])
                B.at[m, part] = esp_h[part].get(str(pd.Period(m, "M") - 12), ult[part]) + desvio * peso
        for part in CONSTANTES:
            if part in esp_h:
                B.at[m, part] = ult[part]
    for part in ("Capital suscripto", "Ajuste de capital", "Reserva legal", "Reserva voluntaria"):
        if part in esp_h:
            B[part] = ult[part]
    bu_prev = ult.get("Bienes de uso", 0.0)
    amort, capex = [], []
    for m in meses:
        a = rel["amortizacion_mensual_sobre_saldo"] * bu_prev
        cx = rel["capex_mensual"] * rel.get("capex_mult", {}).get(m, 1.0)
        bu_prev = bu_prev + cx - a
        B.at[m, "Bienes de uso"] = bu_prev
        amort.append(a)
        capex.append(cx)
    # la amortización ya está dentro de los gastos de estructura proyectados (vienen del año anterior); se informa aparte para el puente
    amort = pd.Series(amort, index=meses)
    capex = pd.Series(capex, index=meses)
    # financiamiento con circularidad
    deuda0 = ult.get("Préstamos y otros pasivos financieros", 0.0)
    caja0 = ult.get("Caja y bancos", 0.0)
    pn0 = ult[[c for c in esp_h.columns if sec.get(c) == "PN"]].sum()
    tasa, tmin, timp = rel["tasa_mensual_financiera"], rel["caja_minima_sobre_venta_mes"], rel["tasa_impuesto"]
    deuda = pd.Series(deuda0, index=meses)
    PNs = [c for c in B.columns if sec.get(c) == "PN"]
    otros = [c for c in B.columns if c not in ("Caja y bancos", "Préstamos y otros pasivos financieros") and sec.get(c) != "PN"]
    prov = "Proveedores de bienes y servicios"
    log_conv = []
    for it in range(max_iter):
        prev = deuda.copy()
        deuda_ant, pn, prov_ant = deuda0, pn0, ult[prov]
        for m in meses:
            # convención del mayor: activo +, pasivo y PN −; caja + otros + deuda + PN = 0
            interes = -tasa * abs(prev[m] + deuda_ant) / 2                 # sólo deuda bancaria (los proveedores cobran en el precio)
            ER.at[m, R.RFT] = recargos[m] + interes
            ER.loc[m] = EH.totalizar_er(ER.loc[[m]]).iloc[0]
            ER.at[m, R.IG] = -timp * max(ER.at[m, R.RAI], 0.0)
            ER.at[m, R.RN] = ER.at[m, R.RAI] + ER.at[m, R.IG]
            pn = pn - ER.at[m, R.RN]
            resto = float(np.nansum(B.loc[m, otros].astype(float).values))
            c0 = -(resto + deuda_ant + pn)                  # caja si no se toma ni cancela deuda
            # mínimo sobre el DISPONIBLE (sin cartera de cheques ni remesas) cuando se conoce; si no, la relación aprendida sobre la caja total
            minimo = (float(otros_valores[m]) + minimo_disponible) if otros_valores is not None and minimo_disponible is not None else tmin * vt[m]
            if c0 < minimo:
                d = deuda_ant - (minimo - c0)
            elif deuda_ant < 0:
                d = deuda_ant + min(c0 - minimo, -deuda_ant)
            else:
                d = deuda_ant
            deuda[m] = d
            B.at[m, "Caja y bancos"] = -(resto + d + pn)
            B.at[m, "Préstamos y otros pasivos financieros"] = d
            B.at[m, "Resultados no asignados"] = pn - sum(float(B.at[m, p]) for p in PNs if p != "Resultados no asignados")
            deuda_ant, prov_ant = d, B.at[m, prov]
        cambio = float((deuda - prev).abs().max())
        log_conv.append(cambio)
        if cambio < 1.0:
            break
    B = B.fillna(0.0)
    return {"er": ER, "esp": B, "amortizacion": amort, "capex": capex, "convergencia": log_conv, "iteraciones": len(log_conv), "secciones": sec,
            "recargos": pd.Series(recargos, index=meses)}
