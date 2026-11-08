"""Impuestos · lectura del ERP (Clarion, MySQL réplica de sólo lectura) para armar la base del mes y los controles.

Dos caminos, en este orden:
  1. En línea (VPN): consultas de lectura sobre asientos, asientos_items y plan_cuentas (mismo esquema que cierre/extraer.py).
  2. Sin VPN: la foto de la contabilidad que ya guardó el módulo Cierre (DESAB_DIR_TRABAJO/cierre/raw/mov_AAAA.pkl), que
     trae el neto por cuenta y por mes. Alcanza para los ingresos; para deducciones e IVA hace falta el detalle en línea.

Nunca escribe en el ERP: los asientos que arma el módulo son propuestas que se cargan a mano en Clarion.
"""
from __future__ import annotations

import calendar
import datetime as dt
import re

import pandas as pd

from . import reglas as RG

PATRON_PROVISION_IIBB = "%PROVISION%BRUTOS%"


def _limites(ym: str) -> tuple[str, str]:
    y, m = int(ym[:4]), int(ym[5:7])
    return f"{ym}-01", f"{ym}-{calendar.monthrange(y, m)[1]:02d}"


def _df(sql: str) -> pd.DataFrame:
    from cierre.extraer import _df as leer   # misma conexión de sólo lectura (SET SESSION TRANSACTION READ ONLY)
    return leer(sql)


def en_linea() -> bool:
    try:
        _df("SELECT 1 x")
        return True
    except Exception:
        return False


def _in(ctas) -> str:
    return ",".join("'" + re.sub(r"[^0-9.]", "", c) + "'" for c in ctas)


# ------------------------------------------------------------------ consultas en línea
def mayor_mes(ym: str, prefijos: list[str], excluir_concepto: str | None = None) -> pd.DataFrame:
    d0, d1 = _limites(ym)
    filtro = " OR ".join(f"p.CodCuenta LIKE '{re.sub(r'[^0-9.]', '', x)}%'" for x in prefijos)
    exc = f"AND a.Concepto NOT LIKE '{excluir_concepto}'" if excluir_concepto else ""
    return _df(f"""SELECT TRIM(p.CodCuenta) cta, MAX(p.Descripcion) descripcion, SUM(i.Debe) debe, SUM(i.Haber) haber,
        SUM(i.ImporteM2DB) usd_db, SUM(i.ImporteM2CR) usd_cr, COUNT(*) n
      FROM asientos a JOIN asientos_items i ON i.IdAsiento = a.Id JOIN plan_cuentas p ON p.IdCuenta = i.IdCuenta
      WHERE a.IdStatus <> 0 AND a.Fecha BETWEEN '{d0}' AND '{d1}' AND ({filtro}) {exc}
      GROUP BY 1""")


def detalle_cuentas(ym: str, ctas: list[str]) -> pd.DataFrame:
    d0, d1 = _limites(ym)
    return _df(f"""SELECT DATE_FORMAT(a.Fecha,'%Y-%m-%d') fecha, a.NroAsiento nro, LEFT(a.Concepto,120) concepto, TRIM(p.CodCuenta) cta,
        i.Debe debe, i.Haber haber, i.ImporteM2DB usd_db, i.ImporteM2CR usd_cr
      FROM asientos a JOIN asientos_items i ON i.IdAsiento = a.Id JOIN plan_cuentas p ON p.IdCuenta = i.IdCuenta
      WHERE a.IdStatus <> 0 AND a.Fecha BETWEEN '{d0}' AND '{d1}' AND TRIM(p.CodCuenta) IN ({_in(ctas)})
      ORDER BY a.Fecha, a.NroAsiento""")


def saldos_al(fecha: str, ctas: list[str]) -> pd.DataFrame:
    return _df(f"""SELECT TRIM(p.CodCuenta) cta, SUM(i.Debe - i.Haber) ars, SUM(i.ImporteM2DB - i.ImporteM2CR) usd
      FROM asientos a JOIN asientos_items i ON i.IdAsiento = a.Id JOIN plan_cuentas p ON p.IdCuenta = i.IdCuenta
      WHERE a.IdStatus <> 0 AND a.Fecha <= '{fecha}' AND TRIM(p.CodCuenta) IN ({_in(ctas)}) GROUP BY 1""")


# ------------------------------------------------------------------ foto guardada por Cierre (sin VPN)
def _foto(ym: str) -> pd.DataFrame | None:
    try:
        from cierre import extraer as X
        m = X.movimientos()
        p = X.plan()
    except Exception:
        return None
    d = m[(m.ym == ym) & (m.clase == "NORMAL")].groupby("cta")[["ars", "usd"]].sum().reset_index()
    if d.empty:
        return None
    desc = dict(zip(p.CodCuenta.str.strip(), p.Descripcion.str.strip()))
    d["descripcion"] = d.cta.map(desc)
    return d


def ingresos_mes(ym: str) -> tuple[pd.DataFrame, str]:
    """Neto por cuenta de resultado (ingresos 4.* y costo CyO), ARS y USD; positivo = ingreso."""
    try:
        d = mayor_mes(ym, ["4.", "5.1.01.0"])
        d["ars"] = (d.haber - d.debe).astype(float)
        d["usd"] = (d.usd_cr - d.usd_db).astype(float)
        return d[["cta", "descripcion", "ars", "usd"]], "ERP en línea"
    except Exception:
        f = _foto(ym)
        if f is None:
            raise RuntimeError(f"Sin VPN y sin foto de la contabilidad de {ym}: conectá la VPN o corré «Actualizar» en Cierre")
        f = f[f.cta.str.startswith(("4.", "5.1.01.0"))].copy()
        f["ars"], f["usd"] = -f.ars, -f.usd
        return f[["cta", "descripcion", "ars", "usd"]], "foto de la contabilidad (módulo Cierre)"


# ------------------------------------------------------------------ base del mes desde la contabilidad
def base_mes(R: dict, ym: str) -> dict:
    d, origen = ingresos_mes(ym)
    suc = RG.sucursal_por_sufijo(R)
    reglas = sorted(R["cuentas_ingreso"], key=lambda x: -len(x["prefijo"]))
    art2, art11, no_grav, conceptos = {}, {}, {}, []
    ingresos_suc = {}
    costo_cyo = d[d.cta.str.startswith(R["costo_cyo"]) & d.descripcion.fillna("").str.upper().str.contains("CYO")]
    costo_por_rubro_suc = {}
    for r in costo_cyo.itertuples():
        partes = r.cta.split(".")
        costo_por_rubro_suc[(partes[4] if len(partes) > 4 else "", partes[-1])] = costo_por_rubro_suc.get((partes[4], partes[-1]), 0.0) - r.ars
    for r in d[d.cta.str.startswith("4.")].itertuples():
        regla = next((x for x in reglas if r.cta.startswith(x["prefijo"])), None)
        s = (suc.get("cmb") if r.cta.startswith("4.1.01.01.005") else suc.get(r.cta.split(".")[-1])) if r.cta.startswith("4.1.01.") else None
        if s and not (regla or {}).get("excluir"):
            x = ingresos_suc.setdefault(s["nombre"], {"ars": 0.0, "usd": 0.0})
            x["ars"] += r.ars; x["usd"] += r.usd
        if not regla:
            conceptos.append({"cta": r.cta, "descripcion": r.descripcion, "ars": r.ars, "actividad": None, "trato": "sin regla"})
            continue
        monto = r.ars
        if regla.get("cyo"):   # la base es la comisión: venta CyO − costo CyO del mismo rubro y sucursal
            partes = r.cta.split(".")
            monto = r.ars - costo_por_rubro_suc.get((partes[4], partes[-1]), 0.0)
        cod = regla["actividad"]
        if regla.get("excluir"):
            no_grav[regla["concepto"]] = no_grav.get(regla["concepto"], 0.0) + monto
            trato = "excluida"
        else:
            act = RG.actividad(R, cod) or {"regimen": "art2"}
            if act["regimen"] == "art11":
                j = (s or {}).get("jur") or "902"
                art11.setdefault(cod, {})
                art11[cod][j] = art11[cod].get(j, 0.0) + monto
            else:
                art2[cod] = art2.get(cod, 0.0) + monto
            trato = act["regimen"]
        conceptos.append({"cta": r.cta, "descripcion": r.descripcion, "ars": monto, "actividad": cod, "trato": trato})
    return {"periodo": ym, "art2": art2, "art11": art11, "no_gravada": no_grav, "conceptos": conceptos,
            "ingresos_sucursal": ingresos_suc, "origen": origen}


def deducciones_mes(R: dict, ym: str) -> dict:
    """Retenciones, percepciones y bancarias de IIBB del mes por jurisdicción (debe de cada cuenta, sin el asiento de
    provisión que las cancela)."""
    ctas = {}
    for tipo, d in R["cuentas_deduccion"].items():
        for j, c in d.items():
            ctas[c] = (tipo, j)
    extra = {R["cuentas"]["iibb_sircreb"][0]: ("banc", "*"), R["cuentas"]["iibb_sirtac"][0]: ("sirtac", "*")}
    ctas.update(extra)
    m = mayor_mes(ym, list(ctas), excluir_concepto=PATRON_PROVISION_IIBB)
    out = {}
    for r in m.itertuples():
        tipo, j = ctas.get(r.cta, (None, None))
        if not tipo:
            continue
        x = out.setdefault(j, {})
        x[tipo] = x.get(tipo, 0.0) + float(r.debe) - float(r.haber)
    return out
