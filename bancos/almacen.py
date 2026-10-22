"""SQLite `bancos` (DESAB_DIR_TRABAJO/bancos.sqlite): cuentas, posición y saldos diarios, movimientos del banco, caché de libros,
mapeo cuenta bancaria ↔ cuenta contable, conciliaciones, emparejamientos, reglas, lotes de importación y configuración.
Nunca guarda credenciales ni el token de Interbanking."""
from __future__ import annotations

import datetime as dt
import json
import threading

import nucleo as N

_lock = threading.RLock()
_listo = False

ESQUEMA = """
CREATE TABLE IF NOT EXISTS cuentas(id TEXT PRIMARY KEY, banco TEXT, banco_nombre TEXT, tipo TEXT, moneda TEXT, numero TEXT,
  cbu TEXT, nombre TEXT, origen TEXT, erp_id TEXT, alta TEXT, actualizado TEXT);
CREATE TABLE IF NOT EXISTS posicion(cuenta TEXT, origen TEXT, contable REAL, operativo_ini REAL, operativo REAL, proy24 REAL,
  proy48 REAL, fecha TEXT, leido TEXT, PRIMARY KEY(cuenta, origen));
CREATE TABLE IF NOT EXISTS saldos(cuenta TEXT, fecha TEXT, origen TEXT, saldo REAL, debitos REAL, creditos REAL, leido TEXT,
  PRIMARY KEY(cuenta, fecha, origen));
CREATE TABLE IF NOT EXISTS movimientos(uid TEXT PRIMARY KEY, cuenta TEXT, fecha TEXT, fecha_valor TEXT, importe REAL, tipo TEXT,
  descripcion TEXT, desc_banco TEXT, cod_ib TEXT, cod_banco TEXT, cuit TEXT, depositante TEXT, comprobante TEXT, cbu TEXT,
  origen TEXT, lote INTEGER, alta TEXT);
CREATE INDEX IF NOT EXISTS mov_cf ON movimientos(cuenta, fecha);
CREATE TABLE IF NOT EXISTS libros(idcuenta INTEGER, clave TEXT, fecha TEXT, ars REAL, usd REAL, concepto TEXT, asiento TEXT,
  tipo_cbte TEXT, comprobante TEXT, manual INTEGER, cuit TEXT, nombre TEXT, leido TEXT, PRIMARY KEY(idcuenta, clave));
CREATE INDEX IF NOT EXISTS lib_cf ON libros(idcuenta, fecha);
CREATE TABLE IF NOT EXISTS libros_leidos(idcuenta INTEGER, desde TEXT, hasta TEXT, leido TEXT, PRIMARY KEY(idcuenta));
CREATE TABLE IF NOT EXISTS libros_saldos(idcuenta INTEGER, fecha TEXT, ars REAL, usd REAL, leido TEXT, PRIMARY KEY(idcuenta, fecha));
CREATE TABLE IF NOT EXISTS mapeo(cuenta TEXT PRIMARY KEY, idcuenta INTEGER, cod TEXT, cuenta_desc TEXT, erp_id TEXT,
  confirmado INTEGER, usuario TEXT, fecha TEXT);
CREATE TABLE IF NOT EXISTS concil(cuenta TEXT, mes TEXT, estado TEXT, saldo_banco REAL, saldo_libros REAL, saldo_banco_manual REAL,
  resumen TEXT, calculado TEXT, cerrada_por TEXT, cerrada_en TEXT, PRIMARY KEY(cuenta, mes));
CREATE TABLE IF NOT EXISTS pares(id INTEGER PRIMARY KEY AUTOINCREMENT, cuenta TEXT, banco TEXT, libros TEXT, tipo TEXT, estado TEXT,
  score REAL, motivo TEXT, asiento TEXT, usuario TEXT, fecha TEXT);
CREATE INDEX IF NOT EXISTS pares_c ON pares(cuenta, estado);
CREATE TABLE IF NOT EXISTS reglas(id INTEGER PRIMARY KEY AUTOINCREMENT, patron TEXT, categoria TEXT, cod TEXT, descripcion TEXT,
  activa INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS lotes(id INTEGER PRIMARY KEY AUTOINCREMENT, fecha TEXT, archivo TEXT, formato TEXT, cuenta TEXT,
  origen TEXT, filas INTEGER, nuevas INTEGER, duplicadas INTEGER, desde TEXT, hasta TEXT, usuario TEXT);
CREATE TABLE IF NOT EXISTS config(k TEXT PRIMARY KEY, v TEXT);
"""

CONFIG_DEFECTO = {
    "frecuencia_min": 30,          # actualización programada (modo API)
    "hora_desde": 8, "hora_hasta": 19, "solo_habiles": True,
    "dias_historia": 60,           # cuánta historia de movimientos se baja la primera vez
    "param_desde": "date-since", "param_hasta": "date-until",   # nombre de los parámetros de fecha de Interbanking
    "tolerancia": 0.05,            # diferencia de importe aceptada al emparejar (en la moneda de la cuenta)
    "ventana_dias": 5,             # diferencia de fechas aceptada (transferencias, depósitos, débitos)
    "ventana_cheques": 45,         # cheques propios: pueden debitarse semanas después
    "meses_arrastre": 3,           # cuántos meses hacia atrás se buscan partidas pendientes
    "umbral_sugerencia": 0.55,     # puntaje mínimo para sugerir un emparejamiento
    "modo_forzado": "",            # "", "demo" o "archivo": fija el modo aunque haya credenciales
    "ultima_lectura": None, "ultimo_error": None,
}

# Reglas automáticas: partidas que el banco debita/acredita solo y suelen faltar en libros → asiento propuesto.
# cod = cuenta contable de la contrapartida (de ban_tipos_mov del ERP).
REGLAS_DEFECTO = [
    (r"25\.?413|imp(uesto)?\.?\s*(deb|cre)\w*\.?\s*-?\s*ley|ley\s*25", "Impuesto ley 25.413", "5.1.06.04.000.002", "Impuesto a los débitos y créditos bancarios"),
    (r"sircreb|ing(resos)?\.?\s*brutos|i\.\s*brutos|\biibb\b|sirtac", "Ingresos brutos", "1.1.03.02.003.006", "Retenciones/percepciones de IIBB sobre acreditaciones"),
    (r"perc(ep)?\.?\s*(de\s*)?i\.?v\.?a|rg\s*2408|\biva\b", "IVA", "1.1.03.02.001.001", "IVA de gastos bancarios y percepciones"),
    (r"sellos", "Impuesto de sellos", "5.1.06.04.000.008", "Impuesto de sellos"),
    (r"inter[eé]s|intereses", "Intereses", "5.1.06.03.001.017", "Intereses bancarios (deudores o acreedores)"),
    (r"comisi[oó]n|com\.|mantenimiento|servicio de cuenta|datanet|gastos?\s*banc|cargo", "Comisiones y gastos", "5.1.06.03.004.005",
     "Comisiones y gastos bancarios"),
]


def con():
    global _listo
    c = N.sqlite("bancos")
    if not _listo:
        with _lock:
            c.executescript(ESQUEMA)
            if not c.execute("SELECT COUNT(*) FROM reglas").fetchone()[0]:
                c.executemany("INSERT INTO reglas(patron, categoria, cod, descripcion, activa) VALUES(?,?,?,?,1)", REGLAS_DEFECTO)
            c.commit()
            _listo = True
    return c


def ahora() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def config() -> dict:
    with con() as c:
        g = {k: json.loads(v) for k, v in c.execute("SELECT k, v FROM config")}
    return {**CONFIG_DEFECTO, **g}


def poner_config(**k):
    with _lock, con() as c:
        for a, b in k.items():
            c.execute("INSERT OR REPLACE INTO config VALUES(?,?)", (a, json.dumps(b)))


def filas(sql: str, args=()) -> list[dict]:
    with con() as c:
        cur = c.execute(sql, args)
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def ejecutar(sql: str, args=()):
    with _lock, con() as c:
        return c.execute(sql, args)


def muchos(sql: str, lista):
    with _lock, con() as c:
        c.executemany(sql, lista)
