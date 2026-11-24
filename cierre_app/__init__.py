"""Proceso de cierre contable e impositivo dentro de la plataforma (proxy inverso a la app de cierre, DESAB_cierre).

La app de cierre (pasos del cierre, IIBB, agentes, IVA, Ganancias, Sellos, consistencia, deducciones ARCA, impuestos
provinciales, bases y drill-down, diferencias, asientos y estados RT 54 /eecc) sigue siendo una app aparte (puerto 8795).
Este módulo la sirve bajo /cierre-app/… para que se navegue desde el Tablero de la Dirección con un solo ingreso:

* El navegador nunca ve la clave de la app de cierre. El servidor de la plataforma ingresa a 8795 con su clave
  (variable DESAB_CIERRE_CLAVE o el .env de DESAB_cierre), guarda la cookie de sesión «cierre» de su lado y la agrega a
  cada pedido reenviado. Las cookies del navegador (la sesión de la plataforma) no se reenvían.
* Pasa sólo quien tiene permiso en el módulo «cierre» (acceso/: prefijo /cierre-app → cierre). Con permiso de consulta
  (L) se puede mirar y descargar, pero no correr el cierre ni subir archivos (el middleware de acceso corta los POST).
* Si la app de cierre no está corriendo, se responde un aviso claro con cómo iniciarla (HTML) o un 503 en JSON (API).

Rutas:
  GET/POST /cierre-app/{ruta}     reenvía a DESAB_CIERRE_URL/{ruta} (default http://127.0.0.1:8795)
  GET      /api/cierre/app-salud  ¿está corriendo la app de cierre? (la usa pentagono/web/cierre_app.js)

La interfaz de la app de cierre se adapta sola al prefijo (calcula la base desde la URL) y con ?embed=1 oculta su
encabezado propio para verse dentro de un iframe del Pentágono.
"""
from __future__ import annotations

import asyncio
import html
import json
import os
import pathlib

import httpx
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from starlette.routing import Route

TITULO = "Cierre contable e impositivo (app de cierre integrada)"
PREFIJO = "/cierre-app"
AQUI = pathlib.Path(__file__).parent
CIERRE_DIR = pathlib.Path(os.environ.get("DESAB_CIERRE_DIR", str(AQUI.parent.parent / "DESAB_cierre")))
CIERRE_URL = os.environ.get("DESAB_CIERRE_URL", "http://127.0.0.1:8795").rstrip("/")

# encabezados del navegador que se reenvían (nada de cookies, autorización ni X-Forwarded-*: la app de cierre confía en
# los pedidos locales sin X-Forwarded-For y en su propia cookie, que pone este servidor)
_PASAN_PEDIDO = ("content-type", "accept", "accept-language", "range", "if-none-match", "if-modified-since")
_PASAN_RESPUESTA = ("content-type", "content-disposition", "cache-control", "etag", "last-modified", "accept-ranges", "content-range")

_cookie: dict = {"v": ""}
_clientes: dict = {}   # un cliente por bucle de eventos (uvicorn usa uno solo; las pruebas, varios)


def _clave() -> str:
    v = os.environ.get("DESAB_CIERRE_CLAVE", "")
    if v:
        return v
    env = CIERRE_DIR / ".env"
    if env.exists():
        for ln in env.read_text(encoding="utf-8").splitlines():
            if ln.strip().startswith("DESAB_CIERRE_CLAVE="):
                return ln.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def _http() -> httpx.AsyncClient:
    bucle = id(asyncio.get_running_loop())
    if bucle not in _clientes:
        _clientes.clear()
        _clientes[bucle] = httpx.AsyncClient(base_url=CIERRE_URL, follow_redirects=False,
                                             timeout=httpx.Timeout(900.0, connect=4.0))
    return _clientes[bucle]


async def _ingresar() -> None:
    """Ingresa a la app de cierre con su clave y guarda la cookie de sesión del lado del servidor."""
    r = await _http().post("/api/ingresar", json={"clave": _clave()})
    if r.status_code >= 400:
        raise PermissionError(f"La app de cierre ({CIERRE_URL}) rechazó la clave configurada (DESAB_CIERRE_CLAVE): HTTP {r.status_code}.")
    _cookie["v"] = r.cookies.get("cierre", "") or _cookie["v"]


def _pide_ingreso(r: httpx.Response) -> bool:
    if r.status_code == 401:
        return True
    return r.status_code in (302, 303) and "ingresar=1" in r.headers.get("location", "")


def _no_corre(r: Request, e: Exception) -> Response:
    msg = (f"La app de cierre no está corriendo en {CIERRE_URL}. Para iniciarla: en la PC del servidor, abrí la carpeta "
           f"DESAB_cierre y ejecutá iniciar.bat (o, desde una consola en esa carpeta, «source .env» y "
           f"«python -X utf8 servidor.py»). Después recargá esta página.")
    if "/api/" in r.url.path or "application/json" in r.headers.get("accept", ""):
        return JSONResponse({"error": msg, "no_corre": True, "url": CIERRE_URL}, status_code=503)
    return HTMLResponse(_AVISO.format(msg=html.escape(msg), det=html.escape(f"{type(e).__name__}: {e}")), status_code=503,
                        headers={"Cache-Control": "no-store"})


def _permitido(r: Request) -> bool:
    p = getattr(r.state, "permisos", None)
    return p is None or p.get("cierre", "-") != "-"


async def proxy(r: Request) -> Response:
    if not _permitido(r):
        return JSONResponse({"error": "Tu usuario no tiene acceso al cierre contable. Pedíselo a la Dirección."}, status_code=403)
    ruta = r.path_params.get("ruta", "")
    if r.url.path == PREFIJO:   # sin barra final: las rutas relativas de la página necesitan la barra
        return RedirectResponse(PREFIJO + "/" + (("?" + r.url.query) if r.url.query else ""), status_code=307)
    destino = "/" + ruta
    cab = {k: v for k, v in r.headers.items() if k.lower() in _PASAN_PEDIDO}
    cuerpo = await r.body() if r.method not in ("GET", "HEAD") else None
    try:
        if not _cookie["v"]:
            await _ingresar()
        for intento in (0, 1):
            resp = await _http().request(r.method, destino, params=list(r.query_params.multi_items()), content=cuerpo,
                                         headers={**cab, "Cookie": f"cierre={_cookie['v']}"})
            if _pide_ingreso(resp) and intento == 0:
                await _ingresar()
                continue
            break
    except (httpx.ConnectError, httpx.ConnectTimeout) as e:
        return _no_corre(r, e)
    except PermissionError as e:
        return JSONResponse({"error": str(e)}, status_code=502)
    except httpx.HTTPError as e:
        return JSONResponse({"error": f"App de cierre ({CIERRE_URL}): {type(e).__name__}: {e}"}, status_code=502)
    sal = {k: v for k, v in resp.headers.items() if k.lower() in _PASAN_RESPUESTA}
    loc = resp.headers.get("location")
    if loc:
        sal["location"] = PREFIJO + loc if loc.startswith("/") and not loc.startswith("//") else loc
    return Response(resp.content, status_code=resp.status_code, headers=sal)


async def salud(r: Request) -> Response:
    if not _permitido(r):
        return JSONResponse({"ok": False, "error": "Sin permiso de cierre"}, status_code=403)
    try:
        x = await _http().get("/api/sesion", timeout=4.0)
        return JSONResponse({"ok": True, "corre": x.status_code < 500, "url": CIERRE_URL, "prefijo": PREFIJO})
    except httpx.HTTPError as e:
        return JSONResponse({"ok": True, "corre": False, "url": CIERRE_URL, "prefijo": PREFIJO,
                             "aviso": (f"La app de cierre no está corriendo en {CIERRE_URL}. Para iniciarla: en la carpeta DESAB_cierre "
                                       f"ejecutá iniciar.bat (o «source .env» y «python -X utf8 servidor.py»)."),
                             "detalle": f"{type(e).__name__}"})


_METODOS = ["GET", "HEAD", "POST", "PUT", "DELETE"]


def rutas():
    return [Route("/api/cierre/app-salud", salud),
            Route(PREFIJO, proxy, methods=_METODOS), Route(PREFIJO + "/{ruta:path}", proxy, methods=_METODOS)]


_AVISO = """<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cierre sin conexión</title>
<link href="https://fonts.googleapis.com/css2?family=Libre+Caslon+Display&family=Source+Serif+4:ital@0;1&family=IBM+Plex+Sans+Condensed:wght@400;600&display=swap" rel="stylesheet">
<style>body{{margin:0;background:#fff;color:#121212;font:16px/1.6 "Source Serif 4",Georgia,serif}}
main{{max-width:680px;margin:0 auto;padding:40px 16px}}
.sec{{font:600 11px "IBM Plex Sans Condensed",sans-serif;text-transform:uppercase;letter-spacing:.08em;color:#6b6b6b}}
.sec:before{{content:"";display:block;width:22px;height:9px;background:#e3120b;margin-bottom:8px}}
h1{{font:400 32px/1.15 "Libre Caslon Display",Georgia,serif;margin:6px 0 10px}}
p{{margin:0 0 14px}} .baj{{font-style:italic;color:#3b3b3b}} code{{font:13px "IBM Plex Sans Condensed",monospace;color:#6b6b6b}}
.r{{border-top:1px solid #121212;border-bottom:1px solid #121212;padding:10px 0}}</style></head>
<body><main><div class="sec">Cierre contable e impositivo</div><h1>La app de cierre no está corriendo</h1>
<p class="baj">El tablero muestra el proceso de cierre y los estados RT 54 desde la app de cierre; mientras esté apagada, sólo queda a la vista el estado de los cierres ya corridos.</p>
<p class="r">{msg}</p><p><code>{det}</code></p></main></body></html>"""
