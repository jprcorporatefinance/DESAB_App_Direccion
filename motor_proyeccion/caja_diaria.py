"""Fase 5 · caja diaria por cuenta (banco, valores en cartera, comitentes, efectivo, remesas), coherente con el flujo mensual proyectado.

Todo aprendido del mayor (cuentas 1.1.01, últimos 12 / 24 meses; sin asientos de apertura ni cierre):
  · Entradas del mes = venta de operaciones del mes × (entradas a caja / venta) de los 12 meses previos. Entrada = débito a una cuenta
    1.1.01 en un asiento que no es un pase entre cuentas de caja (los depósitos de cheques de la cartera al banco no son entradas).
  · Salidas del mes = entradas − variación de caja del estado proyectado. Así la suma de los días da exactamente la caja del balance.
  · Perfil dentro del mes: parte de las entradas (y de las salidas) de cada día hábil según su orden en el mes (1.º, 2.º, … hábil),
    mediana de los últimos 24 meses. Días hábiles = lunes a viernes (los feriados no están modelados).
  · Reparto por cuenta: parte de cada cuenta en los débitos y en los créditos de las cuentas de caja (pases internos incluidos), 12 meses.
    Con los pases incluidos, la plata recorre las cuentas como en la historia: entra a valores en cartera y sale hacia los bancos.
Posición inicial de cada cuenta: saldo en pesos del mayor al último día cerrado ÷ dólar de ese día.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C


def _movs(desde: str, hasta: str) -> pd.DataFrame:
    con = C.duck(lectura=True)
    d = con.execute("""WITH t AS (SELECT CAST(fecha AS DATE) f, tc FROM tc_diario WHERE tc > 0),
        a AS (SELECT a.asiento, CAST(a.fecha AS DATE) f, k.codigo, k.descripcion, a.debe, a.haber
              FROM asientos a JOIN cat_cuentas k ON k.cuenta = a.cuenta
              WHERE a.status <> 0 AND a.asiento NOT IN (SELECT asiento FROM cat_apertura_cierre) AND a.fecha BETWEEN ? AND ?),
        m AS (SELECT asiento, bool_and(codigo LIKE '1.1.01%') interno FROM a GROUP BY 1)
        SELECT a.f, a.codigo, a.descripcion, m.interno, a.debe / t.tc deb, a.haber / t.tc hab
        FROM a JOIN m USING (asiento) ASOF LEFT JOIN t ON a.f >= t.f WHERE a.codigo LIKE '1.1.01%'""", [desde, hasta]).df()
    con.close()
    return d


def saldos(hasta_dia: str) -> pd.DataFrame:
    con = C.duck(lectura=True)
    s = con.execute("""SELECT k.codigo, any_value(k.descripcion) descripcion, sum(a.debe - a.haber) ars FROM asientos a JOIN cat_cuentas k ON k.cuenta = a.cuenta
                       WHERE a.status <> 0 AND k.codigo LIKE '1.1.01%' AND a.asiento NOT IN (SELECT asiento FROM cat_apertura_cierre)
                       AND a.fecha <= ? GROUP BY 1""", [hasta_dia]).df()
    tc = con.execute("SELECT tc FROM tc_diario WHERE tc > 0 AND fecha <= ? ORDER BY fecha DESC LIMIT 1", [hasta_dia]).fetchone()[0]
    con.close()
    s["usd"] = s.ars / tc
    return s


def _habiles(mes: str) -> list[pd.Timestamp]:
    p = pd.Period(mes, "M")
    return [d for d in pd.date_range(p.start_time, p.end_time, freq="D") if d.weekday() < 5]


def construir(hasta: str, puente_proy: pd.DataFrame, X: dict, log=print) -> dict:
    fin = pd.Period(hasta, "M").end_time.strftime("%Y-%m-%d")
    d24 = (pd.Period(hasta, "M") - 23).start_time.strftime("%Y-%m-%d")
    d12 = (pd.Period(hasta, "M") - 11).start_time.strftime("%Y-%m-%d")
    mv = _movs(d24, fin)
    mv["mes"] = pd.to_datetime(mv.f).dt.strftime("%Y-%m")
    ext = mv[~mv.interno]
    # relación entradas / venta (12 meses)
    from . import series
    venta = series.panel(hasta)["todos"]["Total"]
    e12 = ext[pd.to_datetime(ext.f) >= pd.Timestamp(d12)].deb.sum()
    k_in = float(e12 / venta.loc[str(pd.Period(hasta, "M") - 11):hasta].sum())
    # perfil por orden de día hábil
    def perfil(col):
        x = ext.assign(dia=pd.to_datetime(ext.f)).groupby(["mes", "dia"])[col].sum().reset_index()
        x = x[x.dia.dt.weekday < 5]
        x["orden"] = x.groupby("mes").dia.rank(method="first").astype(int)
        x["parte"] = x[col] / x.groupby("mes")[col].transform("sum")
        p = x.groupby("orden").parte.median()
        return p / p.sum()
    p_in, p_out = perfil("deb"), perfil("hab")
    # reparto por cuenta (pases internos incluidos)
    m12 = mv[pd.to_datetime(mv.f) >= pd.Timestamp(d12)]
    sh_in = m12.groupby("codigo").deb.sum() / m12.deb.sum()
    sh_out = m12.groupby("codigo").hab.sum() / m12.hab.sum()
    S0 = saldos(fin).set_index("codigo")
    cuentas = sorted(set(S0.index) | set(sh_in.index) | set(sh_out.index))
    pos = S0.usd.reindex(cuentas).fillna(0.0)
    desc = S0.descripcion.reindex(cuentas)
    desc = desc.fillna(m12.groupby("codigo").descripcion.first().reindex(cuentas))
    filas, ctrl = [], 0.0
    caja_ant = float(S0.usd.sum())
    for mes in puente_proy.index:
        dv = float(puente_proy.at[mes, "Variación de caja"])
        ent = k_in * float(X["_venta_mes"][mes]) if "_venta_mes" in X else 0.0
        sal = ent - dv
        dias = _habiles(mes)
        w_in = np.array([p_in.get(i + 1, 0.0) for i in range(len(dias))])
        w_out = np.array([p_out.get(i + 1, 0.0) for i in range(len(dias))])
        w_in, w_out = w_in / w_in.sum(), w_out / w_out.sum()
        for di, dia in enumerate(dias):
            fi, fo = ent * w_in[di], sal * w_out[di]
            pos = pos + sh_in.reindex(cuentas).fillna(0.0) * fi - sh_out.reindex(cuentas).fillna(0.0) * fo
            for c in cuentas:
                if abs(pos[c]) > 0.5 or sh_in.get(c, 0) > 0 or sh_out.get(c, 0) > 0:
                    filas.append((dia.date(), c, desc[c], float(pos[c])))
            filas.append((dia.date(), "TOTAL", "Caja y bancos (total)", float(pos.sum())))
        caja_ant += dv
        ctrl = max(ctrl, abs(pos.sum() - float(X["esp"].at[mes, "Caja y bancos"])))
    D = pd.DataFrame(filas, columns=["fecha", "cuenta", "descripcion", "saldo_usd"])
    log(f"caja diaria: {D.fecha.nunique()} días hábiles, {D.cuenta.nunique() - 1} cuentas; entradas = {k_in:.2f} × venta; "
        f"control contra el balance {ctrl:.2f} USD")
    return {"diaria": D, "k_entradas": k_in, "perfil_entradas": p_in, "perfil_salidas": p_out, "control_max_usd": float(ctrl),
            "saldos_iniciales": S0.reset_index()}
