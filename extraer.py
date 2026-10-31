"""Extracción de lo real desde la réplica `gestion` (sólo lectura) para el presupuesto y su control.

Todo sale en USD y por mes. Se guarda una foto en datos/real.pkl; el botón «Actualizar» de la app vuelve a correr esto.
Los SQL son los mismos que validó la consultoría (gastos_mensuales_v2, suc_ventas_hist, snap_deuda_clientes), abiertos por mes.
"""
from __future__ import annotations

import datetime as dt
import pathlib
import pickle

import pandas as pd

from db import Sesion

DIR = pathlib.Path(__file__).parent / "datos"
DESDE = "2022-07-01"   # tres ejercicios completos de historia para estacionalidad y tasas
DESDE_CLIENTES = "2024-07-01"   # venta por cliente: dos ejercicios completos y el en curso (presupuesto por organigrama)

# Misma regla que desab_metrics.config.SQL_CLASE_ASIENTO: la apertura se reconoce por el concepto del 1/7, no por el tipo.
# Los saldos patrimoniales excluyen cierre y apertura (si no, se duplican cada 1/7) e incluyen AXI y reexpresión.
SIN_CIERRE_NI_APERTURA = """a.Tipo<>'0' AND NOT (DATE_FORMAT(a.Fecha,'%m-%d')='07-01'
    AND (a.Concepto LIKE 'APERTURA%' OR a.Concepto LIKE '--0000-00008563%'))"""

Q = {
    # venta y costo de facturas por sucursal, rubro y condición (igual que suc_ventas_hist, por mes)
    "ventas": f"""
        SELECT c.IdSucursal suc, DATE_FORMAT(i.Fecha,'%Y-%m') ym, i.Condicion cond, i.Rubro rub,
               SUM(CASE WHEN c.IdMoneda=2 THEN i.Cantidad*i.ImporteUnitarioM2
                        ELSE IF(i.ImporteNeto<>0,i.ImporteNeto,i.Cantidad*i.ImporteUnitario)/NULLIF(i.CotizacionM2,0) END) usd,
               SUM(i.Cantidad*CASE WHEN c.IdMoneda=2 THEN i.Costo ELSE i.Costo/NULLIF(i.CotizacionM2,0) END) costo,
               COUNT(DISTINCT c.IdCliente) cli, COUNT(DISTINCT c.IdTransaccion) fac
        FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
        WHERE c.TipoCbte IN ('FC','NC','LCV') AND c.IDStatus IN (2,4) AND i.Fecha>='{DESDE}'
        GROUP BY 1,2,3,4""",
    # resultados por cuenta y mes, sin asientos de cierre/apertura (igual que gastos_mensuales_v2)
    "resultados": f"""
        SELECT p.CodCuenta cta, p.Descripcion des, p.IdTipoGasto tg, DATE_FORMAT(i.Fecha,'%Y-%m') ym,
               SUM(i.Debe-i.Haber) ars, SUM(i.ImporteM2DB-i.ImporteM2CR) usd
        FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
        LEFT JOIN ejercicios e ON e.IdEjercicio=a.IdEjercicio AND e.NroResultado=a.NroAsiento
        WHERE (p.CodCuenta LIKE '5%' OR p.CodCuenta LIKE '4%') AND e.IdEjercicio IS NULL AND a.IdStatus IN (2,4)
          AND a.Tipo<>'0' AND i.Fecha>='{DESDE}'
        GROUP BY 1,2,3,4""",
    # movimientos patrimoniales por cuenta y mes desde el origen (el saldo es el acumulado)
    "patrimonial": f"""
        SELECT p.CodCuenta cta, p.Descripcion des, DATE_FORMAT(i.Fecha,'%Y-%m') ym,
               SUM(i.Debe-i.Haber) ars, SUM(i.ImporteM2DB-i.ImporteM2CR) usd
        FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
        WHERE (p.CodCuenta LIKE '1%' OR p.CodCuenta LIKE '2%' OR p.CodCuenta LIKE '3%') AND a.IdStatus<>0
          AND i.Fecha>='1990-01-02' AND {SIN_CIERRE_NI_APERTURA}
        GROUP BY 1,2,3""",
    # resultados acumulados antes de DESDE (para el patrimonio: 3 + 4 + 5, como el motor)
    "resultados_previos": f"""
        SELECT LEFT(p.CodCuenta,1) cl, SUM(i.Debe-i.Haber) ars
        FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
        WHERE (p.CodCuenta LIKE '5%' OR p.CodCuenta LIKE '4%') AND a.IdStatus<>0 AND i.Fecha>='1990-01-02'
          AND {SIN_CIERRE_NI_APERTURA} AND i.Fecha<'{DESDE}'
        GROUP BY 1""",
    # resultados desde DESDE con la misma regla que los saldos (para el patrimonio; el ER usa «resultados»)
    "resultados_patrimonio": f"""
        SELECT DATE_FORMAT(i.Fecha,'%Y-%m') ym, SUM(i.Debe-i.Haber) ars
        FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
        WHERE (p.CodCuenta LIKE '5%' OR p.CodCuenta LIKE '4%') AND a.IdStatus<>0 AND {SIN_CIERRE_NI_APERTURA}
          AND i.Fecha>='{DESDE}'
        GROUP BY 1""",
    # TC para saldos (facturas en USD de los últimos 7 días del mes) y TC de referencia (todo el mes), como el motor
    "tc": """
        SELECT DATE_FORMAT(Fecha,'%Y-%m') ym, IF(DAY(Fecha) > DAY(LAST_DAY(Fecha)) - 7,1,0) fin_mes,
               ROUND(CotizacionM2,2) cot, SUM(ABS(ImporteTotalM2)) peso
        FROM cbtes WHERE IDStatus<>0 AND IdMoneda=2 AND TipoCbte='FC' AND CotizacionM2>0 AND Fecha>='2009-07-01'
        GROUP BY 1,2,3""",
    # deuda de clientes en USD por sucursal al cierre de cada mes (pbi_deuda_clie)
    "deuda_clientes": f"""
        SELECT cab.FechaHasta fecha, i.IdSuc suc, i.Tipo tipo, SUM(i.Sub_Total) sub_total
        FROM pbi_deuda_clie_item i JOIN (SELECT FechaHasta, MAX(IdAsiento) IdAsiento FROM pbi_deuda_clie_cab
             WHERE (FechaHasta=LAST_DAY(FechaHasta) OR FechaHasta=(SELECT MAX(FechaHasta) FROM pbi_deuda_clie_cab))
               AND FechaHasta>='{DESDE}' GROUP BY FechaHasta) cab ON cab.IdAsiento=i.IdAsiento
        WHERE i.Tipo IN ('Deuda u$s','P.Imputar u$s')
        GROUP BY 1,2,3""",
    # venta y costo por cliente, vendedor, sucursal y rubro (presupuesto por organigrama: la unidad mínima de la venta)
    "ventas_cliente": f"""
        SELECT c.IdSucursal suc, DATE_FORMAT(i.Fecha,'%Y-%m') ym, c.IdVendedor vend, c.IdCliente cli, i.Rubro rub,
               SUM(CASE WHEN c.IdMoneda=2 THEN i.Cantidad*i.ImporteUnitarioM2
                        ELSE IF(i.ImporteNeto<>0,i.ImporteNeto,i.Cantidad*i.ImporteUnitario)/NULLIF(i.CotizacionM2,0) END) usd,
               SUM(i.Cantidad*CASE WHEN c.IdMoneda=2 THEN i.Costo ELSE i.Costo/NULLIF(i.CotizacionM2,0) END) costo,
               SUM((CASE WHEN c.IdMoneda=2 THEN i.Cantidad*i.ImporteUnitarioM2
                         ELSE IF(i.ImporteNeto<>0,i.ImporteNeto,i.Cantidad*i.ImporteUnitario)/NULLIF(i.CotizacionM2,0) END)
                   * LEAST(GREATEST(DATEDIFF(c.FecVenc,c.Fecha),0),400)) pl
        FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
        WHERE c.TipoCbte IN ('FC','NC','LCV') AND c.IDStatus IN (2,4) AND i.Fecha>='{DESDE_CLIENTES}' AND i.Rubro IN (1,2,3,4)
        GROUP BY 1,2,3,4,5""",
    "clientes_nom": f"""
        SELECT cl.IdCliente cli, cl.Razon_Social nombre, cl.IdVendedor vend_asignado FROM clientes cl
        WHERE cl.IdCliente IN (SELECT DISTINCT IdCliente FROM cbtes WHERE TipoCbte='FC' AND IDStatus IN (2,4) AND Fecha>='{DESDE_CLIENTES}')""",
    "vendedores_nom": "SELECT IdVendedor vend, Descripcion nombre FROM vendedores",
    "sucursales": "SELECT IdSucursal suc, Descripcion des FROM sucursales",
    # vendedores que facturaron por sucursal y mes (la base no tiene legajos: es la única dotación medible)
    "vendedores": f"""
        SELECT c.IdSucursal suc, DATE_FORMAT(c.Fecha,'%Y-%m') ym, COUNT(DISTINCT c.IdVendedor) vend
        FROM cbtes c WHERE c.TipoCbte='FC' AND c.IDStatus IN (2,4) AND c.Fecha>='{DESDE}' AND c.IdVendedor>0
        GROUP BY 1,2""",
}


PARCIAL = DIR / "real_parcial.pkl"     # lo ya leído de una extracción cortada (la VPN se cae): se retoma desde ahí
INTENTOS, ESPERA_S = 8, 20


def _leer_consulta(k: str, sql: str, log) -> list:
    """Cada consulta con su propia conexión y reintentos: un corte de la VPN no tira abajo toda la extracción."""
    import time
    for i in range(1, INTENTOS + 1):
        try:
            with Sesion() as s:
                filas = s.filas(sql)
            log(f"  {k}: {len(filas):,} filas en {s.ultimo_s} s")
            return filas
        except Exception as e:      # conexión caída o cortada a mitad de la consulta: esperar y volver a probar
            if i == INTENTOS:
                raise
            log(f"  {k}: intento {i}/{INTENTOS} falló ({type(e).__name__}: {str(e)[:80]}); reintento en {ESPERA_S} s")
            time.sleep(ESPERA_S)


# Consultas que recorren toda la historia: se parten por fecha para que cada tramo entre en una ventana corta de la VPN
# (cada tramo se guarda apenas llega). Los tramos son disjuntos en fecha: se concatenan y, si hace falta, se vuelven a sumar.
def _tramos() -> list[tuple[str, str]]:
    hoy = dt.date.today()
    t = [("1990-01-01", "2015-01-01")] + [(f"{y}-01-01", f"{y + 1}-01-01") for y in range(2015, hoy.year + 1)]
    return t


TROZAR = {"patrimonial": None, "resultados_previos": ["cl"]}     # None: concatenar; lista: volver a sumar por esas columnas


def _con_tramo(sql: str, d: str, h: str) -> str:
    i = sql.rindex("GROUP BY")
    return sql[:i] + f" AND i.Fecha>='{d}' AND i.Fecha<'{h}' " + sql[i:]


def extraer(log=print) -> dict:
    t0 = dt.datetime.now()
    out = {}
    try:   # retomar una extracción cortada de las últimas 6 horas
        with open(PARCIAL, "rb") as f:
            prev = pickle.load(f)
        if (dt.datetime.now() - dt.datetime.fromisoformat(prev["_inicio"])).total_seconds() < 6 * 3600:
            out = {k: v for k, v in prev.items() if k in Q}
            if out:
                log(f"  retomo lo ya leído: {', '.join(out)}")
    except Exception:
        prev = None
    inicio = (prev or {}).get("_inicio") if out else t0.isoformat(timespec="seconds")
    trozos = {k: v for k, v in (prev or {}).items() if "#" in str(k)} if out else {}

    def guardar():
        DIR.mkdir(exist_ok=True)
        with open(PARCIAL, "wb") as f:
            pickle.dump({**out, **trozos, "_inicio": inicio}, f)

    for k, sql in Q.items():
        if k in out:
            continue
        if k in TROZAR:
            for d, h in _tramos():
                kk = f"{k}#{d}"
                if kk in trozos:
                    continue
                trozos[kk] = pd.DataFrame(_leer_consulta(f"{k} {d[:4]}", _con_tramo(sql, d, h), log))
                guardar()
            df = pd.concat([trozos[f"{k}#{d}"] for d, _ in _tramos() if len(trozos[f"{k}#{d}"])], ignore_index=True)
            if TROZAR[k] and len(df):
                num = [c for c in df.columns if c not in TROZAR[k]]
                df[num] = df[num].apply(pd.to_numeric, errors="coerce")
                df = df.groupby(TROZAR[k], as_index=False)[num].sum()
            out[k] = df
        else:
            out[k] = pd.DataFrame(_leer_consulta(k, sql, log))
        guardar()
    for k in ("usd", "costo", "ars", "sub_total", "cot", "peso", "pl"):
        for df in out.values():
            if k in df.columns:
                df[k] = pd.to_numeric(df[k], errors="coerce").fillna(0.0)
    out["generado"] = dt.datetime.now().isoformat(timespec="seconds")
    out["hasta"] = str(out["resultados"].ym.max())
    DIR.mkdir(exist_ok=True)
    tmp = DIR / "real.pkl.tmp"
    with open(tmp, "wb") as f:
        pickle.dump(out, f)
    tmp.replace(DIR / "real.pkl")
    PARCIAL.unlink(missing_ok=True)
    log(f"  foto de lo real hasta {out['hasta']} en datos/real.pkl ({(dt.datetime.now() - t0).total_seconds():.0f} s)")
    return out


def leer() -> dict | None:
    p = DIR / "real.pkl"
    if not p.exists():
        return None
    with open(p, "rb") as f:
        return pickle.load(f)


if __name__ == "__main__":
    extraer()
