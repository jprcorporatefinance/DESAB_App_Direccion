"""Corrida nocturna del motor de proyección (Fase 9): extrae, re-entrena, re-proyecta y prueba.

Orden (cada paso usa lo que dejó el anterior):
  1. extraer       operaciones nuevas de Clarion (ventana móvil de MOTOR_REEXTRAER_MESES) → DuckDB      (sólo lectura sobre la base)
  2. monedas       tipo de cambio diario, IPC y vistas en USD con los días nuevos (monedas.py)
  3. integridad    pruebas de la capa de datos (pruebas.py; informa, no corta)
  4. fase4         series, modelos y pronóstico (LightGBM + MinT, curvas de cobro, pago y compras)
  5. fase5         tres estados, puente y caja diaria por banco
  6. fase6         indicadores de valor (indicadores.py)
  7. fase7         contexto de escenarios, tornado y precio-cantidad-mezcla
  8. pruebas       las seis pruebas de la Fase 9

Si un paso falla, la corrida se corta: las fases que ya terminaron dejaron sus archivos nuevos y las que no corrieron conservan los
de la noche anterior (por ejemplo, pronóstico nuevo con estados viejos si falla la Fase 5). El paso que falló queda en datos/noche.json.
Las pruebas de la Fase 9 corren al final: si fallan, las fases 4 a 7 ya escribieron y la app muestra la corrida nueva, marcada «con
errores» en noche.json; hay que revisarla antes de usarla para decidir.

Uso:
  python -X utf8 -m motor_proyeccion.noche --una-vez          (una corrida ahora; código de salida 1 si algo falla)
  python -X utf8 -m motor_proyeccion.noche --hora 02:00       (servicio: corre todos los días a esa hora; lo usa docker-compose)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
import time

from . import config as C

PASOS = [("extraer", ["-m", "motor_proyeccion.extraer"]), ("monedas", ["-m", "motor_proyeccion.monedas"]), ("integridad", ["-m", "motor_proyeccion.pruebas"]),
         ("fase4", ["-m", "motor_proyeccion.fase4"]), ("fase5", ["-m", "motor_proyeccion.fase5"]),
         ("fase6", ["-m", "motor_proyeccion.indicadores"]), ("fase7", ["-c", "from motor_proyeccion import escenarios as E; E.correr()"]),
         ("pruebas", ["-m", "motor_proyeccion.pruebas_fase9"])]
ESTADO = C.DATOS / "noche.json"
LOG = C.DATOS / "noche.log"


def una_vez() -> bool:
    t0 = time.time()
    res = {"inicio": dt.datetime.now().isoformat(timespec="seconds"), "pasos": [], "ok": True}
    with open(LOG, "a", encoding="utf-8") as log:
        log.write(f"\n===== {res['inicio']} =====\n")
        for nom, args in PASOS:
            t = time.time()
            log.write(f"--- {nom}\n"); log.flush()
            p = subprocess.run([sys.executable, "-X", "utf8", *args], cwd=str(C.RAIZ), stdout=log, stderr=subprocess.STDOUT)
            paso = {"paso": nom, "ok": p.returncode == 0, "segundos": round(time.time() - t, 1)}
            res["pasos"].append(paso)
            if p.returncode != 0:
                res["ok"] = False
                res["fallo"] = nom
                break
    res["fin"] = dt.datetime.now().isoformat(timespec="seconds")
    res["segundos"] = round(time.time() - t0, 1)
    ESTADO.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False))
    return res["ok"]


def servicio(hora: str) -> None:
    hh, mm = (int(x) for x in hora.split(":"))
    while True:
        ahora = dt.datetime.now()
        prox = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if prox <= ahora:
            prox += dt.timedelta(days=1)
        print(f"próxima corrida: {prox:%d/%m/%Y %H:%M}", flush=True)
        time.sleep((prox - ahora).total_seconds())
        try:
            una_vez()
        except Exception as e:  # noqa: BLE001 — el servicio no se cae por una corrida
            print("corrida fallida:", e, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--una-vez", action="store_true")
    ap.add_argument("--hora", default="02:00")
    a = ap.parse_args()
    if a.una_vez:
        sys.exit(0 if una_vez() else 1)
    servicio(a.hora)
