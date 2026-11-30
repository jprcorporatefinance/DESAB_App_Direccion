"""Tablero de la Dirección · motor de proyección integrada (Fase 8, 30/11/2026): rutas /api/pentagono/motor/<método>.

El motor corre en su propio entorno (motor_proyeccion/.venv: DuckDB, pandas, modelos), no en el Python del servidor. Este módulo lo
arranca la primera vez que se lo pide como proceso hijo (`python -m motor_proyeccion.servicio`) y le pasa cada pedido por la entrada
estándar, un JSON por línea; la respuesta vuelve por la salida estándar. No abre puertos ni expone nada nuevo: las rutas viven detrás del
ingreso del Tablero como cualquier otra. Si el proceso se cae, el pedido siguiente lo vuelve a arrancar.
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import threading

from starlette.requests import Request
from starlette.routing import Route

import nucleo as N

RAIZ = pathlib.Path(__file__).resolve().parent.parent
PY = RAIZ / "motor_proyeccion" / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
METODOS_GET = {"estado", "venta", "ops_venta", "estados", "cuentas", "caja", "listar", "comparar", "mapa"}
METODOS_POST = {"propagar", "convertir", "guardar", "borrar"} | METODOS_GET
LOG = RAIZ / "motor_proyeccion" / "datos" / "servicio.log"


class _Servicio:
    def __init__(self):
        self.p: subprocess.Popen | None = None
        self.lock = threading.Lock()
        self.n = 0

    def _arrancar(self):
        if not PY.exists():
            raise RuntimeError("Falta el entorno del motor (motor_proyeccion/.venv). Ver motor_proyeccion/INSTALACION.md.")
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        self.p = subprocess.Popen([str(PY), "-X", "utf8", "-m", "motor_proyeccion.servicio"], cwd=str(RAIZ), env=env,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open(LOG, "a", encoding="utf-8"),
                                  text=True, encoding="utf-8", bufsize=1,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        lista = self.p.stdout.readline()            # el servicio avisa cuando tiene el contexto en memoria
        if not lista:
            raise RuntimeError("El motor no arrancó: ver motor_proyeccion/datos/servicio.log.")

    def pedir(self, metodo: str, params: dict) -> dict:
        with self.lock:
            for intento in range(2):
                if self.p is None or self.p.poll() is not None:
                    self._arrancar()
                self.n += 1
                try:
                    self.p.stdin.write(json.dumps({"id": self.n, "metodo": metodo, "params": params}, ensure_ascii=False) + "\n")
                    self.p.stdin.flush()
                    linea = self.p.stdout.readline()
                except (BrokenPipeError, OSError):
                    linea = ""
                if linea:
                    r = json.loads(linea)
                    if not r.get("ok"):
                        raise RuntimeError(r.get("error") or "error del motor")
                    return r["r"]
                self.p = None                       # se cayó: se rearranca una vez
            raise RuntimeError("El motor no respondió: ver motor_proyeccion/datos/servicio.log.")


SERVICIO = _Servicio()


async def api(r: Request):
    metodo = r.path_params["metodo"]
    try:
        if r.method == "POST":
            if metodo not in METODOS_POST:
                raise ValueError("método desconocido")
            params = await r.json()
        else:
            if metodo not in METODOS_GET:
                raise ValueError("método desconocido")
            q = dict(r.query_params)
            params = {k: (json.loads(v) if k in ("cambios", "ids") else v) for k, v in q.items()}
        if metodo == "guardar":
            params["autor"] = getattr(r.state, "usuario", None) or params.get("autor") or os.environ.get("DESAB_USUARIO_LOCAL", "")
        from starlette.concurrency import run_in_threadpool
        return N.ok(**(await run_in_threadpool(SERVICIO.pedir, metodo, params)))
    except Exception as e:  # noqa: BLE001
        return N.err(e)


def rutas() -> list[Route]:
    return [Route("/api/pentagono/motor/{metodo}", api, methods=["GET", "POST"])]
