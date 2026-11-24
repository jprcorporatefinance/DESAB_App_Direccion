"""Configuración del motor de proyección. Todo sale de variables de entorno (.env en el servidor); nada de credenciales en el código.

La conexión a la base `gestion` es la de la plataforma (db.py): sólo lectura, sólo SELECT/WITH, transacción READ ONLY.
Lo que el motor escribe (operaciones extraídas, series, modelos, escenarios) va a un DuckDB propio y local, nunca a la base del cliente.
"""
from __future__ import annotations

import os
import pathlib
import sys

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent                                     # DESAB_plataforma
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

try:                                                   # .env del motor (servidor); en la PC de JPR la conexión ya la arma db.py
    from dotenv import load_dotenv
    load_dotenv(AQUI / ".env")
except Exception:
    pass

DATOS = pathlib.Path(os.environ.get("MOTOR_DATOS", str(AQUI / "datos")))
DATOS.mkdir(parents=True, exist_ok=True)
DUCKDB = DATOS / "motor.duckdb"
DISPOSITIVO = os.environ.get("MOTOR_DISPOSITIVO", "cpu")
INICIO = os.environ.get("MOTOR_INICIO", "2009-07-01")          # primer ejercicio con datos (EJ10); los modelos usan EJ11 en adelante
REEXTRAER_MESES = int(os.environ.get("MOTOR_REEXTRAER_MESES", "3"))   # ventana móvil: los cierres y correcciones se registran con fecha pasada
BI_DATOS = pathlib.Path(os.environ.get("DESAB_BI_DATOS", r"C:/Users/j_p_r/jpr/desab-clarion-mcp/desab_bi/datos"))

# Cuentas bancarias (propuesta del 23/11/2026, a confirmar por el cliente):
# caja operativa = cuentas corrientes en pesos (1.1.01.02.001) y en dólares (1.1.01.02.002);
# las comitentes (1.1.01.02.003) y ROAGRO (1.1.03.03.008) son inversiones: quedan fuera de la posición de caja.
PREFIJOS_CAJA = ("110102001", "110102002")
PREFIJOS_EXCLUIDOS = ("110102003", "110303008")


def sesion():
    import db                                          # db.py de la plataforma (READ ONLY)
    return db.Sesion()


def duck(lectura: bool = False):
    import duckdb
    return duckdb.connect(str(DUCKDB), read_only=lectura)
