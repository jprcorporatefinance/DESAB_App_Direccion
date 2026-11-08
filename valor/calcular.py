"""Recalcula todas las palancas de valor de punta a punta (doble clic en recalcular_valor.bat, o
`python -m valor.calcular` desde la carpeta de la plataforma).

Pasos:
  1. Lee Clarion (con la VPN): ventas, compras, cierres de inventario y artículos, y rehace el kardex (módulo costo).
  2. Lee la cuenta corriente de clientes desde 2012 (lotes por cliente, mes y condición) para la cobranza FIFO.
  3. Corre los análisis: historia del margen, elasticidades, cobranza, proveedores, stock y entorno.
  4. Vuelve a leer las bonificaciones de proveedores (cuenta 4.1.06.01).
Si Clarion no responde (sin VPN o con la clave de la plataforma rechazada), avisa y sigue con los últimos datos
guardados: nunca deja los resultados a medias. Todo queda anotado en datos/valor/recalculo.log.
"""
import datetime as dt
import pathlib
import runpy
import sys
import time
import traceback
import warnings

# pandas avisa que prefiere SQLAlchemy; con la conexión directa a MySQL funciona igual: el aviso no es un error
warnings.filterwarnings("ignore", message=".*pandas only supports SQLAlchemy.*")

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
OUT = RAIZ / "datos" / "valor"
OUT.mkdir(parents=True, exist_ok=True)
LOG = OUT / "recalculo.log"
A = pathlib.Path(__file__).resolve().parent / "analisis"

SQL_CTACTE = """SELECT IdCliente cli, DATE_FORMAT(Fecha,'%Y-%m') per,
  CASE WHEN ImporteM2<0 THEN 'C' WHEN DATEDIFF(Fecha_Vence,Fecha)<=7 THEN 'ctdo' WHEN DATEDIFF(Fecha_Vence,Fecha)<=45 THEN 'p30'
       WHEN DATEDIFF(Fecha_Vence,Fecha)<=120 THEN 'p90' ELSE 'cos' END b,
  ROUND(SUM(ABS(ImporteM2)),2) imp,
  SUM(ABS(ImporteM2)*CASE WHEN ImporteM2<0 THEN 0 ELSE GREATEST(DATEDIFF(Fecha_Vence,Fecha),0) END)/NULLIF(SUM(ABS(ImporteM2)),0) plazo,
  SUM(ABS(ImporteM2)*DAY(Fecha))/NULLIF(SUM(ABS(ImporteM2)),0) dia
FROM ctacte WHERE IdStatus<>0 AND IdCliente>0 AND ImporteM2<>0 AND Fecha>='{d}' AND Fecha<'{h}' GROUP BY 1,2,3"""


def log(t):
    linea = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S}  {t}"
    print(linea, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(linea + "\n")


def paso(nombre, fn):
    t = time.time()
    log(f"> {nombre}...")
    try:
        fn()
        log(f"  OK {nombre} ({time.time() - t:.0f} s)")
        return True
    except Exception as e:
        log(f"  ERROR {nombre}: {type(e).__name__}: {e}")
        with open(LOG, "a", encoding="utf-8") as f:
            traceback.print_exc(file=f)
        return False


def leer_erp():
    import costo
    costo.extraer()          # ventas, compras, cierres, artículos (datos/costo/raw)
    costo._calcular()        # kardex (datos/costo/libro.pkl)


def leer_ctacte():
    import pandas as pd
    from db import conectar
    cn = conectar()
    try:
        partes = [pd.read_sql(SQL_CTACTE.format(d=f"{y}-01-01", h=f"{y + 1}-01-01"), cn) for y in range(2012, dt.date.today().year + 1)]
    finally:
        cn.close()
    c = pd.concat(partes, ignore_index=True)
    c.to_csv(OUT / "ctacte_lotes.csv", sep=";", index=False, encoding="utf-8-sig")
    log(f"    cuenta corriente: {len(c):,} lotes, {c.imp.sum() / 1e6:,.1f} M USD")


def analisis():
    for p in ("ventas_base.pkl", "ventas_k.pkl", "cobro_lotes.pkl"):   # nada viejo: se rehacen desde los datos leídos
        (OUT / p).unlink(missing_ok=True)
    for s in ["a_pvm", "a_elast", "a_cobro", "a_cobro2", "a_prov", "a_stock", "a_entorno"]:
        if not paso(f"análisis {s[2:]}", lambda s=s: runpy.run_path(str(A / f"{s}.py"), run_name="__main__")):
            raise RuntimeError(f"falló el análisis {s}")


def bonificaciones():
    import valor
    valor.bonificaciones()


if __name__ == "__main__":
    log("=" * 60)
    log("Recálculo de las palancas de valor")
    erp = paso("1/4 Leer Clarion y rehacer el kardex", leer_erp)
    cc = paso("2/4 Leer la cuenta corriente de clientes", leer_ctacte) if erp else False
    if not erp:
        log("  AVISO: Sin conexión a Clarion: se usan las últimas ventas, compras y cuenta corriente guardadas.")
    ok = paso("3/4 Correr los análisis", analisis)
    if erp:
        paso("4/4 Leer las bonificaciones de proveedores", bonificaciones)
    else:
        log("  AVISO: Bonificaciones sin actualizar (necesitan Clarion).")
    log("Listo: recargá la página de la plataforma para ver los resultados." if ok else "Terminó con errores: mirá datos/valor/recalculo.log.")

