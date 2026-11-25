"""El mellizo del Tablero con el abono de JPR (Claude Code, plan Team), sin API.

Se activa con DESAB_MELLIZO_MODO=abono (pentagono/dev_8796.bat) y SÓLO si la plataforma escucha en esta computadora
(DESAB_APP_HOST = 127.0.0.1 / localhost): el abono es el asiento personal de JPR y no se ofrece a otras personas por un
servidor compartido; ahí el mellizo sigue por la API.

«Preguntale al mellizo» y «Encargar una tarea» abren la corrida de siempre (la que la pantalla sigue) y, en un hilo, corren
`claude -p "/cfo …"` en DESAB_plataforma con el login del plan (sin claves de API en el entorno). El /cfo abre las corridas
de los puestos como hijas de esa corrida (padre) y el resultado final se guarda en ella. Mismo registro, mismas herramientas.
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import threading

from . import almacen as A

RAIZ = pathlib.Path(__file__).resolve().parent.parent
HERRAMIENTAS = ",".join(["mcp__desab-cfo__" + n for n in ("cfo_plantel", "cfo_abrir", "cfo_herramienta", "cfo_nota", "cfo_cerrar", "cfo_corrida", "cfo_buscar")]
                        + ["Agent", "Skill", "SendMessage"])
ETIQUETA = "claude-code (plan Team) · /cfo"


def activo() -> bool:
    return (os.environ.get("DESAB_MELLIZO_MODO", "").lower() == "abono"
            and os.environ.get("DESAB_APP_HOST", "127.0.0.1") in ("127.0.0.1", "localhost", "::1"))


def _claude() -> str | None:
    return shutil.which("claude") or next((str(p) for p in (pathlib.Path.home() / ".local" / "bin" / "claude.exe",
                                                             pathlib.Path.home() / ".local" / "bin" / "claude") if p.exists()), None)


def disponible() -> bool:
    return activo() and _claude() is not None


def _entorno() -> dict:
    env = dict(os.environ)
    for k in list(env):          # que use el login del plan, no una clave ni un gateway
        if k in ("ANTHROPIC_API_KEY", "ANTHROPIC_API_KEY_FILE", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "ANTHROPIC_MODEL") or k.startswith("ANTHROPIC_DEFAULT_"):
            env.pop(k)
    return env


def correr(cid: int, consulta: str, puesto: str | None = None) -> None:
    exe = _claude()
    if not exe:
        A.cerrar_corrida(cid, "error", "", "No encuentro Claude Code (claude) en esta computadora.")
        return
    pedido = (f"/cfo {consulta}\n\nPregunta hecha desde el Tablero. Al abrir las corridas de los puestos con cfo_abrir usá padre={cid}"
              + (f"; el Tablero sugiere el puesto «{puesto}»." if puesto else "."))
    A.paso(cid, "texto", "abono", None, "Atiende el CFO digital con el plan Team (Claude Code /cfo): recepción, puesto por dificultad y verificador.")
    try:
        r = subprocess.run([exe, "-p", pedido, "--model", "claude-sonnet-5-5", "--mcp-config", str(RAIZ / ".mcp.json"), "--strict-mcp-config",
                            "--allowedTools", HERRAMIENTAS, "--output-format", "json"],
                           cwd=RAIZ, env=_entorno(), capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=1500, stdin=subprocess.DEVNULL)
        d = None
        for linea in reversed((r.stdout or "").strip().splitlines()):
            try:
                d = json.loads(linea)
                break
            except ValueError:
                continue
        if not d:
            A.cerrar_corrida(cid, "error", "", ((r.stderr or r.stdout or "Claude Code no devolvió respuesta.")[-600:]))
            return
        texto = d.get("result") or ""
        if d.get("is_error"):
            A.cerrar_corrida(cid, "error", texto, texto[:600])
            return
        A.paso(cid, "texto", "respuesta", None, texto)
        A.cerrar_corrida(cid, "terminada", texto)
    except subprocess.TimeoutExpired:
        A.cerrar_corrida(cid, "error", "", "El CFO digital tardó más de 25 minutos; se cortó.")
    except Exception as e:  # noqa: BLE001
        A.cerrar_corrida(cid, "error", "", f"{type(e).__name__}: {e}")


def lanzar(aid: str, tarea: str, usuario: str) -> int:
    cid = A.nueva_corrida(aid, tarea, usuario, None, ETIQUETA)
    A.paso(cid, "tarea", aid, tarea)
    threading.Thread(target=correr, args=(cid, tarea, aid), daemon=True, name=f"abono-{cid}").start()
    return cid
