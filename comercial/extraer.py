r"""Comercial · consulta del ERP con el vendedor de cada comprobante (sólo lectura, con reintentos).

Hoy el vendedor de cada cliente sale de la propuesta del presupuesto por organigrama, que sólo tiene EJ26 y EJ27 (el vendedor
que más le vendió). Con esta extracción se reconstruye la historia de vendedores desde 2022/23 comprobante por comprobante:
quién facturó cada venta, el plazo pactado (vencimiento − fecha) y el vendedor asignado en el maestro de clientes. Cuando los
archivos existen, el análisis de vendedores los usa en lugar de la propuesta (fuente «erp») y puede atribuir también a los
clientes que se perdieron antes de EJ26.

  cd C:\Users\j_p_r\jpr\DESAB_plataforma
  python -m comercial.extraer              # lo que falta y el ejercicio abierto
  python -m comercial.extraer --todo       # todo de nuevo
  python -m comercial.extraer 2026 2027    # sólo esos ejercicios

Cada ejercicio queda en DESAB_DIR_TRABAJO/comercial/raw/cbtes_AAAA.pkl apenas llega: si la VPN se corta, se reintenta y se
sigue desde donde quedó. Nada se escribe en el ERP: la sesión se abre READ ONLY y se cierra con rollback.
"""
from __future__ import annotations

import datetime as dt
import pickle
import sys
import time

import pandas as pd

import nucleo as N

RAW = N.TRABAJO / "comercial" / "raw"
DESDE_EJ = 2023          # 2022/23: la misma historia que la venta por sucursal de la foto de lo real

_USD = """CASE WHEN c.IdMoneda=2 THEN i.Cantidad*i.ImporteUnitarioM2
               ELSE IF(i.ImporteNeto<>0,i.ImporteNeto,i.Cantidad*i.ImporteUnitario)/NULLIF(i.CotizacionM2,0) END"""
_COSTO = "i.Cantidad*CASE WHEN c.IdMoneda=2 THEN i.Costo ELSE i.Costo/NULLIF(i.CotizacionM2,0) END"

# un renglón por comprobante: quién lo facturó, a quién, dónde, con qué plazo y cuánto de insumos (rubros 1 a 4)
SQL_CBTES = f"""SELECT c.IdTransaccion idtr, DATE(c.Fecha) fecha, c.TipoCbte tipo, c.IdSucursal suc, c.IdCliente cli,
  c.IdVendedor vend, LEAST(GREATEST(DATEDIFF(c.FecVenc, c.Fecha), 0), 400) dias,
  SUM({_USD}) usd, SUM({_COSTO}) costo
FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion = i.IdTransaccion
WHERE c.TipoCbte IN ('FC','NC','LCV') AND c.IDStatus IN (2,4) AND i.Rubro IN (1,2,3,4)
  AND i.Fecha >= '{{d}}' AND i.Fecha < '{{h}}'
GROUP BY 1, 2, 3, 4, 5, 6, 7"""

SQL_VENDEDORES = """SELECT v.IdVendedor vend, TRIM(v.Descripcion) nombre, v.idregion region, v.IdStatus st, v.es_cmb cmb
FROM vendedores v"""

SQL_CLIENTES = f"""SELECT cl.IdCliente cli, TRIM(cl.Razon_Social) nombre, cl.IdVendedor asignado, DATE(cl.Fecha_Alta) alta,
  cl.IdStatus st, cl.Categ_Crediticia cat
FROM clientes cl
WHERE cl.IdCliente IN (SELECT DISTINCT IdCliente FROM cbtes WHERE TipoCbte='FC' AND IDStatus IN (2,4) AND Fecha >= '{DESDE_EJ - 1}-07-01')"""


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


def _ej_actual() -> int:
    h = dt.date.today()
    return h.year + 1 if h.month >= 7 else h.year


def extraer(ejercicios=None, todo=False, log=print) -> dict:
    """Trae los comprobantes con vendedor por ejercicio (los cerrados una sola vez; el abierto siempre) y los maestros."""
    hoy = _ej_actual()
    ejs = ejercicios or list(range(DESDE_EJ, hoy + 1))
    hechos = []
    for ej in ejs:
        p = RAW / f"cbtes_{ej}.pkl"
        if p.exists() and not todo and ej < hoy:
            continue
        sql = SQL_CBTES.format(d=f"{ej - 1}-07-01", h=f"{ej}-07-01")
        t0 = time.time()
        df = _con_reintentos(lambda: _df(sql), log=log)
        for k in ("usd", "costo", "dias"):
            df[k] = pd.to_numeric(df[k], errors="coerce").fillna(0.0)
        _guardar(f"cbtes_{ej}", df)
        hechos.append(ej)
        log(f"  EJ{ej % 100}: {len(df):,} comprobantes en {time.time() - t0:.0f} s")
    for nombre, sql in (("vendedores", SQL_VENDEDORES), ("clientes", SQL_CLIENTES)):
        _guardar(nombre, _con_reintentos(lambda: _df(sql), log=log))
        log(f"  {nombre}: listo")
    _guardar("meta", {"generado": dt.datetime.now().isoformat(timespec="seconds"), "ejercicios": ejs})
    return {"ejercicios": hechos}


def leer() -> dict | None:
    """Lo extraído (o None si todavía no se corrió): {cbtes, vendedores, clientes, meta}."""
    ps = sorted(RAW.glob("cbtes_*.pkl")) if RAW.exists() else []
    if not ps:
        return None
    out = {"cbtes": pd.concat([pd.read_pickle(p) for p in ps], ignore_index=True)}
    for k in ("vendedores", "clientes", "meta"):
        p = RAW / f"{k}.pkl"
        out[k] = pd.read_pickle(p) if p.exists() else None
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    extraer([int(a) for a in args] or None, todo="--todo" in sys.argv)
