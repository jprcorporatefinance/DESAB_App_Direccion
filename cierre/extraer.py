r"""Cierre contable · extracción del ERP (sólo lectura), ejercicio por ejercicio, con reintentos.

Trae cada movimiento contable agrupado por ejercicio, cuenta, mes, clase de asiento y estado, en pesos y en dólares:
  clase = NORMAL · AXI (ajuste por inflación) · REEXPRESION · APERTURA · CIERRE · REFUNDICION (asiento de resultado del ejercicio)
Así el módulo puede armar la contabilidad nominal, la contabilidad con el ajuste que registró la empresa y la reexpresión propia.

  cd C:\Users\j_p_r\jpr\DESAB_plataforma
  python -m cierre.extraer              # sólo lo que falta y los ejercicios abiertos
  python -m cierre.extraer --todo       # todo de nuevo
  python -m cierre.extraer 2026 2027    # sólo esos ejercicios

Cada ejercicio queda en DESAB_DIR_TRABAJO/cierre/raw/mov_AAAA.pkl apenas llega: si la conexión se corta (la VPN), se
reintenta y se sigue desde donde quedó.
"""
from __future__ import annotations

import datetime as dt
import pickle
import sys
import time

import pandas as pd

import nucleo as N

RAW = N.TRABAJO / "cierre" / "raw"
DESDE_EJ = 2010

CLASE = """CASE WHEN a.Tipo = '0' THEN 'CIERRE'
  WHEN DATE_FORMAT(a.Fecha,'%m-%d') = '07-01' AND (a.Concepto LIKE 'APERTURA%' OR a.Concepto LIKE '--0000-00008563%') THEN 'APERTURA'
  WHEN e.IdEjercicio IS NOT NULL THEN 'REFUNDICION'
  WHEN a.Concepto LIKE '%nflaci%' OR a.Concepto LIKE 'RECPA%' THEN 'AXI'   -- en EJ26 el ajuste del patrimonio es «RECPAN 25.26»
  WHEN a.Concepto LIKE 'AJUSTE POR REEXPRESION%' THEN 'REEXPRESION'
  ELSE 'NORMAL' END"""

SQL_MOV = f"""SELECT a.IdEjercicio ej, p.CodCuenta cta, DATE_FORMAT(COALESCE(i.Fecha, a.Fecha),'%Y-%m') ym, {CLASE} clase, a.IdStatus st,
  SUM(i.Debe - i.Haber) ars, SUM(i.ImporteM2DB - i.ImporteM2CR) usd, COUNT(*) n
FROM asientos a JOIN asientos_items i ON i.IdAsiento = a.Id JOIN plan_cuentas p ON p.IdCuenta = i.IdCuenta
LEFT JOIN ejercicios e ON e.IdEjercicio = a.IdEjercicio AND e.NroResultado = a.NroAsiento
WHERE a.IdStatus <> 0 AND a.IdEjercicio = {{ej}}
GROUP BY 1, 2, 3, 4, 5"""

SQL_AXI = """SELECT a.IdEjercicio ej, DATE_FORMAT(a.Fecha,'%Y-%m-%d') f, a.NroAsiento na, LEFT(a.Concepto, 80) concepto, COUNT(*) n,
  SUM(ABS(i.Debe - i.Haber)) / 2 ars
FROM asientos a JOIN asientos_items i ON i.IdAsiento = a.Id
WHERE a.IdStatus <> 0 AND (a.Concepto LIKE '%nflaci%' OR a.Concepto LIKE '%REEXPRES%' OR a.Concepto LIKE '%RECPAM%')
GROUP BY 1, 2, 3, 4"""


def _con_reintentos(fn, intentos=60, espera=20, log=print):
    for k in range(1, intentos + 1):
        try:
            return fn()
        except Exception as e:  # la VPN se corta: esperar y volver a probar
            log(f"  intento {k}/{intentos} falló ({type(e).__name__}: {str(e)[:90]}); reintento en {espera} s")
            time.sleep(espera)
    raise RuntimeError("No se pudo leer el ERP después de varios intentos")


def _df(sql: str) -> pd.DataFrame:
    import db
    con = db.conectar()
    try:
        with con.cursor() as cur:
            cur.execute("SET SESSION TRANSACTION READ ONLY")
            cur.execute("START TRANSACTION READ ONLY")
            cur.execute(sql)
            cols = [d[0] for d in cur.description]
            filas = cur.fetchall()
        con.rollback()
    finally:
        con.close()
    return pd.DataFrame(filas, columns=cols)


def _guardar(nombre: str, obj):
    RAW.mkdir(parents=True, exist_ok=True)
    tmp = RAW / (nombre + ".tmp")
    with open(tmp, "wb") as fh:
        pickle.dump(obj, fh)
    tmp.replace(RAW / (nombre + ".pkl"))


def extraer(todo: bool = False, log=print, solo: list[int] | None = None) -> dict:
    t0 = time.time()
    log("Cierre: plan de cuentas y ejercicios…")
    plan = _con_reintentos(lambda: _df("SELECT * FROM plan_cuentas"), log=log)
    ejs = _con_reintentos(lambda: _df("SELECT * FROM ejercicios ORDER BY IdEjercicio"), log=log)
    _guardar("plan", plan)
    _guardar("ejercicios", ejs)
    abiertos = {int(r.IdEjercicio) for r in ejs.itertuples() if str(getattr(r, "Estado", "")) != "C"}
    hoy = dt.date.today()
    lista = [int(e) for e in ejs.IdEjercicio if DESDE_EJ <= int(e) <= hoy.year + 1]
    hechos = []
    for ej in lista:
        f = RAW / f"mov_{ej}.pkl"
        if solo is not None and ej not in solo:
            continue
        if f.exists() and not todo and solo is None and ej not in abiertos and ej < hoy.year:
            continue
        log(f"Cierre: movimientos del ejercicio {ej}…")
        d = _con_reintentos(lambda: _df(SQL_MOV.format(ej=ej)), log=log)
        for c in ("ars", "usd"):
            d[c] = d[c].astype(float)
        d["cta"] = d.cta.str.strip()
        _guardar(f"mov_{ej}", d)
        hechos.append(ej)
        log(f"  {ej}: {len(d):,} filas")
    log("Cierre: asientos de ajuste por inflación…")
    _guardar("axi", _con_reintentos(lambda: _df(SQL_AXI), log=log))
    _guardar("meta", {"generado": dt.datetime.now().isoformat(timespec="seconds"), "ejercicios": lista, "abiertos": sorted(abiertos)})
    log(f"Cierre: extracción lista en {time.time() - t0:.0f} s ({len(hechos)} ejercicios leídos)")
    return {"ejercicios": hechos}


def movimientos() -> pd.DataFrame:
    """Todos los movimientos guardados (ejercicio, cuenta, mes, clase, estado, ARS, USD)."""
    fs = sorted(RAW.glob("mov_*.pkl"))
    if not fs:
        raise FileNotFoundError("Todavía no se extrajo la contabilidad: python -m cierre.extraer")
    return pd.concat([pd.read_pickle(f) for f in fs], ignore_index=True)


def plan() -> pd.DataFrame:
    return pd.read_pickle(RAW / "plan.pkl")


if __name__ == "__main__":
    nums = [int(x) for x in sys.argv[1:] if x.isdigit()]
    extraer(todo="--todo" in sys.argv, solo=nums or None)
