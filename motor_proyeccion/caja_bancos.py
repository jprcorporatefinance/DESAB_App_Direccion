"""Fase 5 · caja diaria por banco: forma diaria de la caja multiescala, total del motor, reparto por concepto y pases internos.

1. Alcance. Caja y bancos del balance = DISPONIBLE (las cuentas de la caja multiescala: bancos, caja, cajas de seguridad, fondos a
   rendir, comitentes y FCI) + OTROS VALORES (cartera de cheques de terceros, certificados, remesas de granos, tarjetas). Los otros
   valores se proyectan con el mismo mes del año anterior × (venta del mes / venta del mismo mes del año anterior).
2. Forma diaria. Los flujos por concepto de la caja multiescala (tesoreria/caja_multiescala.py: cobros por negocio, proveedores, sueldos,
   cargas, impuestos con sus vencimientos, deuda con su cronograma, …), sin la diferencia de cambio (el base no tiene devaluación).
   Donde la multiescala no llega (después de jun-2027) se usa lo real del mismo mes del año anterior que ella misma registra.
3. Total. La multiescala no toma deuda nueva (muestra la necesidad); el motor sí (Fase 5, circularidad). La diferencia de cada mes entre
   el disponible del motor y el de la multiescala se reparte entre los días hábiles como «financiamiento y ajuste del motor» y se informa.
4. Reparto por banco. Cada concepto se reparte entre las cuentas según su parte en ese tipo de movimiento en el mayor (12 meses): la
   contrapartida del asiento dice el tipo (clientes → cobros, proveedores → pagos, deudas laborales → sueldos, fiscales → impuestos,
   préstamos → deuda). Entradas con la parte en los débitos; salidas con la parte en los créditos.
5. Pases internos. Si una cuenta queda negativa, se cubre con pases desde las cuentas con más saldo ese día, de mayor a menor (lo que
   hace tesorería); los pases no cambian el total y quedan registrados. Las cuentas con menos del 1 % de un concepto no reciben reparto.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import config as C

CUENTAS_DISPONIBLE = ("1.1.01.01.001", "1.1.01.01.007", "1.1.01.02.001", "1.1.01.02.002", "1.1.01.03", "1.1.01.02.003", "1.1.01.02.004")
GRUPO_FILA = {"cob_insumos": "cobros", "cob_combustibles": "cobros", "cob_servicios": "cobros", "cob_granos": "cobros", "chq_terceros": "cobros",
              "prov_corteva": "proveedores", "prov_otros": "proveedores", "prov_cheques": "proveedores", "gra_pagar": "proveedores",
              "sueldos": "sueldos", "cargas": "sueldos", "imp_iva": "impuestos", "imp_ganancias": "impuestos", "imp_iibb_cm": "impuestos",
              "imp_iibb_agente": "impuestos", "imp_otros": "impuestos", "gastos": "otros", "fin_capital": "deuda", "fin_capital_tasa0": "deuda",
              "fin_intereses": "deuda", "coberturas_a3": "inversiones", "rend_fci": "inversiones", "inversiones": "inversiones",
              "otros": "otros", "internos": "otros"}


def _disp(cod: str) -> bool:
    return cod.startswith(CUENTAS_DISPONIBLE)


def _tipo_contrapartida(cod: str) -> str:
    if cod.startswith("1.1.03.01"):
        return "cobros"
    if cod.startswith("2.1.01.01") or cod.startswith("1.1.04"):
        return "proveedores"
    if cod.startswith("2.1.01.03") or cod.startswith("2.1.01.02.004"):
        return "sueldos"
    if cod.startswith(("2.1.01.02", "1.1.03.02")):
        return "impuestos"
    if cod.startswith(("2.1.01.04", "2.2.01")) or cod.startswith("5.1.02.02"):
        return "deuda"
    if cod.startswith(("1.1.02", "1.2.05", "1.1.03.03.005", "1.1.03.03.008")):
        return "inversiones"
    if cod.startswith("1.1.01"):
        return "interno"
    return "otros"


def partes_por_concepto(hasta: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Parte de cada cuenta de disponible en los débitos y créditos de cada tipo de movimiento (12 meses).
    El tipo sale de la contrapartida principal del asiento (la de mayor importe que no es caja)."""
    d0 = (pd.Period(hasta, "M") - 11).start_time.strftime("%Y-%m-%d")
    d1 = pd.Period(hasta, "M").end_time.strftime("%Y-%m-%d")
    con = C.duck(lectura=True)
    a = con.execute("""SELECT a.asiento, k.codigo, a.debe - a.haber ars FROM asientos a JOIN cat_cuentas k ON k.cuenta = a.cuenta
                       WHERE a.status <> 0 AND a.fecha BETWEEN ? AND ? AND a.asiento NOT IN (SELECT asiento FROM cat_apertura_cierre)""",
                    [d0, d1]).df()
    con.close()
    a["caja"] = a.codigo.str.startswith("1.1.01")
    contra = a[~a.caja].assign(abs_=lambda x: x.ars.abs()).sort_values("abs_").groupby("asiento").codigo.last().map(_tipo_contrapartida)
    c = a[a.caja & a.codigo.map(_disp)].copy()
    c["tipo"] = c.asiento.map(contra).fillna("interno")
    deb = c[c.ars > 0].groupby(["tipo", "codigo"]).ars.sum()
    cre = (-c[c.ars < 0].ars).groupby([c[c.ars < 0].tipo, c[c.ars < 0].codigo]).sum()
    norm = lambda s: (s / s.groupby(level=0).transform("sum")).unstack(fill_value=0.0)
    return norm(deb), norm(cre)


def _flujos_multiescala(meses: list[str]) -> tuple[pd.DataFrame, dict]:
    """Flujo diario por grupo (USD) para los meses pedidos: proyectado de la multiescala; si falta, real del mismo mes del año anterior."""
    J = json.loads((C.RAIZ / "datos" / "tesoreria_multiescala" / "caja_multiescala.json").read_text(encoding="utf-8"))
    pr, re_ = J["proyectado"], J["real"]
    ult = J["ultimo_real"]
    filas = []
    usados = {}
    for mes in meses:
        src, desplaz = pr, 0
        dias_pr = {d for f in pr.values() for d in f if d.startswith(mes)}
        if not dias_pr:
            src, desplaz = re_, 12
        ref = str(pd.Period(mes, "M") - desplaz)
        usados[mes] = "multiescala proyectada" if desplaz == 0 else f"multiescala real de {ref}"
        # mes en curso: lo real hasta el último día real y lo proyectado después (no la proyección congelada de días ya pasados)
        fuentes = [(src, lambda d: True)] if desplaz else [(re_, lambda d: d <= ult), (pr, lambda d: d > ult)]
        if desplaz == 0 and any(d.startswith(mes) and d <= ult for f in re_.values() for d in f):
            usados[mes] = f"multiescala real hasta {ult} y proyectada después"
        for src_, cond in fuentes:
            for fila, dd in src_.items():
                g = GRUPO_FILA.get(fila)
                if not g:
                    continue
                for dia, cent in dd.items():
                    if dia.startswith(ref) and cond(dia):
                        fd = (pd.Timestamp(dia) + pd.DateOffset(months=desplaz)) if desplaz else pd.Timestamp(dia)
                        if fd.strftime("%Y-%m") == mes:
                            filas.append((fd.normalize(), g, cent / 100.0))
    F = pd.DataFrame(filas, columns=["fecha", "grupo", "usd"]).groupby(["fecha", "grupo"]).usd.sum().unstack(fill_value=0.0)
    return F, usados


def _saldos_cuentas(dia: str) -> pd.DataFrame:
    con = C.duck(lectura=True)
    s = con.execute("""SELECT k.codigo, any_value(k.descripcion) descripcion, sum(a.debe - a.haber) ars FROM asientos a JOIN cat_cuentas k ON k.cuenta = a.cuenta
                       WHERE a.status <> 0 AND k.codigo LIKE '1.1.01%' AND a.asiento NOT IN (SELECT asiento FROM cat_apertura_cierre)
                       AND a.fecha <= ? GROUP BY 1""", [dia]).df()
    tc = con.execute("SELECT tc FROM tc_diario WHERE tc > 0 AND fecha <= ? ORDER BY fecha DESC LIMIT 1", [dia]).fetchone()[0]
    con.close()
    s["usd"] = s.ars / tc
    return s


def otros_valores_hist(hasta: str) -> pd.Series:
    """Saldo mensual (USD, fin de mes) de los otros valores de caja: cartera, certificados, remesas, tarjetas (1.1.01 que no es disponible)."""
    con = C.duck(lectura=True)
    m = con.execute("""SELECT strftime(a.fecha, '%Y-%m') mes, k.codigo, sum(a.debe - a.haber) ars FROM asientos a JOIN cat_cuentas k ON k.cuenta = a.cuenta
                       WHERE a.status <> 0 AND k.codigo LIKE '1.1.01%' AND a.asiento NOT IN (SELECT asiento FROM cat_apertura_cierre)
                       GROUP BY ALL""").df()
    tc = con.execute("SELECT strftime(fecha, '%Y-%m') mes, arg_max(tc, fecha) tc FROM tc_diario WHERE tc > 0 GROUP BY 1").df().set_index("mes").tc
    con.close()
    m = m[~m.codigo.map(_disp)].groupby("mes").ars.sum().sort_index().cumsum()
    m = m.loc[:hasta]
    return (m / tc.reindex(m.index).ffill()).rename("otros_valores")


def otros_valores_proy(hasta: str, venta_hist: pd.Series, venta_proy: pd.Series) -> pd.Series:
    ov_h = otros_valores_hist(hasta)
    venta = pd.concat([venta_hist.loc[:hasta], venta_proy])
    ov = {}
    for m in venta_proy.index:
        ma = str(pd.Period(m, "M") - 12)
        ov[m] = float(ov_h.get(ma, ov_h.iloc[-1]) * (venta[m] / venta[ma] if venta.get(ma) else 1.0))
    return pd.Series(ov)


def caja_minima_tesoreria() -> float | None:
    """Caja mínima operativa configurada en la plataforma (la que usa la caja multiescala), en USD."""
    try:
        J = json.loads((C.RAIZ / "datos" / "tesoreria_multiescala" / "caja_multiescala.json").read_text(encoding="utf-8"))
        return J["caja_minima_cent"] / 100.0
    except (OSError, KeyError, ValueError):
        return None


def construir(hasta: str, X: dict, venta_hist: pd.Series, log=print) -> dict:
    meses = list(X["esp"].index)
    caja_motor = X["esp"]["Caja y bancos"].astype(float)
    ov = otros_valores_proy(hasta, venta_hist, X["_venta_mes"])
    disp_motor = caja_motor - ov
    pdeb, pcre = partes_por_concepto(hasta)
    S0 = _saldos_cuentas(pd.Period(hasta, "M").end_time.strftime("%Y-%m-%d"))
    S0 = S0[S0.codigo.map(_disp)].set_index("codigo")
    cuentas = sorted(set(S0.index) | set(pdeb.columns) | set(pcre.columns))
    desc = S0.descripcion.reindex(cuentas)
    pos = S0.usd.reindex(cuentas).fillna(0.0)
    F, usados = _flujos_multiescala(meses)
    grupos = ["cobros", "proveedores", "sueldos", "impuestos", "deuda", "inversiones", "otros"]
    filas, pases, recon = [], [], []
    saldo = float(pos.sum())
    for m in meses:
        dias = [d for d in pd.date_range(pd.Period(m, "M").start_time, pd.Period(m, "M").end_time, freq="D") if d.weekday() < 5]
        Fm = F.reindex(dias).fillna(0.0).reindex(columns=grupos, fill_value=0.0)
        # flujos de fin de semana de la multiescala al hábil siguiente
        fines = F[(F.index >= pd.Period(m, "M").start_time) & (F.index <= pd.Period(m, "M").end_time) & (F.index.weekday >= 5)]
        for d, fila in fines.iterrows():
            sig = next((x for x in dias if x > d), dias[-1])
            Fm.loc[sig] += fila.reindex(grupos, fill_value=0.0).values
        multi = float(Fm.values.sum())
        ajuste = float(disp_motor[m] - saldo - multi)
        recon.append({"mes": m, "fuente_forma": usados[m], "flujo_multiescala": multi, "ajuste_motor": ajuste,
                      "disponible_motor_fin": float(disp_motor[m]), "otros_valores_fin": float(ov[m])})
        Fm["deuda"] += ajuste / len(dias)
        for d in dias:
            for g in grupos:
                v = Fm.at[d, g]
                if not v:
                    continue
                sh = (pdeb if v > 0 else pcre)
                w = sh.loc[g] if g in sh.index else (pdeb if v > 0 else pcre).sum() / len(sh.index)
                w = w.reindex(cuentas).fillna(0.0)
                w = w.where(w >= 0.01, 0.0)                  # cuentas con menos del 1 % del concepto no reciben reparto (evita pases mínimos)
                w = w / w.sum() if w.sum() else pd.Series(1.0 / len(cuentas), index=cuentas)
                pos = pos + w * v
            # pases internos: cubrir negativos desde la cuenta con más saldo
            for c in pos.index[pos < -0.5]:
                falta = -pos[c]
                for origen in pos.drop(c).sort_values(ascending=False).index:      # de la cuenta con más saldo hacia abajo
                    if falta <= 0.5 or pos[origen] <= 0.5:
                        break
                    monto = min(falta, pos[origen])
                    pos[c] += monto
                    pos[origen] -= monto
                    falta -= monto
                    pases.append((d.date(), origen, c, monto))
            saldo = float(pos.sum())
            for c in cuentas:
                if abs(pos[c]) > 0.5:
                    filas.append((d.date(), c, desc.get(c) if isinstance(desc.get(c), str) else c, float(pos[c])))
            filas.append((d.date(), "DISPONIBLE", "Disponible (total)", saldo))
            filas.append((d.date(), "OTROS VALORES", "Cartera de cheques, certificados y remesas", float(ov[m])))
            filas.append((d.date(), "TOTAL", "Caja y bancos (total del balance)", saldo + float(ov[m])))
    D = pd.DataFrame(filas, columns=["fecha", "cuenta", "descripcion", "saldo_usd"])
    P = pd.DataFrame(pases, columns=["fecha", "desde", "hacia", "usd"])
    Rc = pd.DataFrame(recon)
    fin_mes = D[D.cuenta == "TOTAL"].assign(mes=lambda x: pd.to_datetime(x.fecha).dt.strftime("%Y-%m")).groupby("mes").saldo_usd.last()
    ctrl = float((fin_mes - caja_motor.reindex(fin_mes.index)).abs().max())
    neg = int((D[~D.cuenta.isin(["DISPONIBLE", "OTROS VALORES", "TOTAL"])].saldo_usd < -0.5).sum())
    log(f"caja por banco: {D.fecha.nunique()} días, {len(cuentas)} cuentas de disponible; {len(P)} pases internos; saldos negativos {neg}; "
        f"control contra el balance {ctrl:.2f} USD")
    return {"diaria": D, "pases": P, "reconciliacion": Rc, "control_max_usd": ctrl, "negativos": neg,
            "partes_debitos": pdeb, "partes_creditos": pcre}
