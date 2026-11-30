"""Módulo Estados financieros y Tablero Dirección.

La página (estados/web/estados.html) muestra resultados, flujos de fondos, situación patrimonial, ROIC y el Tablero
Dirección (réplica del tablero que Desab lleva a la Dirección, mes a mes desde 2010). Se sirve en /estados/ dentro de la
plataforma, con el mismo ingreso y los mismos permisos.

    GET  /estados/                 la página
    POST /estados/api/consultar    consultas de lectura que pide la página (sólo cuatro tablas contables)
    GET  /estados/api/snapshot     última foto de los estados (la arma «Actualizar todo» o el botón de la página)
    POST /estados/api/snapshot     «Guardar para todos» desde la página
    GET  /estados/api/direccion    serie mensual del Tablero Dirección
"""
from __future__ import annotations

import base64
import gzip
import json
import pathlib
import time

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from starlette.routing import Route

import nucleo as N
from . import erp, sqlguard

TITULO = "Estados financieros"
AQUI = pathlib.Path(__file__).resolve().parent
DIR = N.TRABAJO / "estados"
SNAP = DIR / "snapshot.b64"
DIRJ = DIR / "direccion.json"
MAX_FILAS = 500

SKELETON = ('<!doctype html><html lang="es"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<style>:root{color-scheme:light;padding-top:env(safe-area-inset-top);padding-bottom:env(safe-area-inset-bottom)}'
            'body{margin:0;font:14px system-ui,sans-serif}img{max-width:100%}[hidden]{display:none!important}</style></head><body>')


def reconstruir(log=print):
    """Foto completa de los estados y serie del Tablero Dirección (la usa «Actualizar todo»)."""
    from . import direccion_hist, rebuild
    a = rebuild.main(log=log)
    b = direccion_hist.construir(log=log)
    return {**a, **b}


# Estilo editorial del Tablero (papel blanco, tinta negra, azules para los datos, una marca roja), aplicado sobre los
# tokens de la página cuando se ve embebida (?embed=1). Va después del estilo propio, así que lo pisa. Suelta conserva su diseño.
EDITORIAL = """<style id="editorial">
:root,:root[data-theme="dark"]{color-scheme:light;
 --bosqueD:#0D0D0D;--bosque:#006BA2;--bosqueM:#1E4E79;--bosqueL:#758D99;--bosqueP:#EEF4F8;
 --papel:#FFFFFF;--arena:#F7F5F0;--blanco:#FFFFFF;--linea:#E6E3DD;
 --tinta:#0D0D0D;--tinta2:#333333;--salvia:#666666;--salvia2:#949494;
 --broncD:#333333;--bronce:#C8102E;--bronceL:#B4BDC2;
 --rojo:#C8102E;--rojoD:#9E0C24;--ambar:#B87A00;--azulIn:#006BA2;
 --hdr:#FFFFFF;--hdrTx:#0D0D0D;--hdrSub:#333333;--hdrMark:#C8102E;--r:2px;--rL:2px}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){color-scheme:light;
 --bosqueD:#0D0D0D;--bosque:#006BA2;--bosqueM:#1E4E79;--bosqueL:#758D99;--bosqueP:#EEF4F8;
 --papel:#FFFFFF;--arena:#F7F5F0;--blanco:#FFFFFF;--linea:#E6E3DD;
 --tinta:#0D0D0D;--tinta2:#333333;--salvia:#666666;--salvia2:#949494;
 --broncD:#333333;--bronce:#C8102E;--bronceL:#B4BDC2;
 --rojo:#C8102E;--rojoD:#9E0C24;--ambar:#B87A00;--azulIn:#006BA2;
 --hdr:#FFFFFF;--hdrTx:#0D0D0D;--hdrSub:#333333;--hdrMark:#C8102E}}
body{background:#FFFFFF}
header.mast{border-bottom:1px solid #0D0D0D}
header.mast h1{font-weight:400}
.tab[aria-selected="true"],:root[data-theme="dark"] .tab[aria-selected="true"]{background:#0D0D0D!important;border-color:#0D0D0D!important;color:#FFFFFF!important}
*{box-shadow:none!important}
</style>
"""


async def pagina(request: Request):
    if request.url.path == "/estados":
        return RedirectResponse("/estados/", status_code=302)
    html = (AQUI / "web" / "estados.html").read_text(encoding="utf-8")
    inj = '<script>window.DESAB_API="/estados/api";window.DESAB_SIN_TESO=1;</script>\n<script id="main">'
    html = html.replace('<script id="main">', inj, 1)
    if request.query_params.get("embed") == "1":      # dentro del Tablero de la Dirección: gramática editorial
        html = html.replace('<script>window.DESAB_API=', EDITORIAL + '<script>window.DESAB_API=', 1)
    return HTMLResponse(SKELETON + html + "</body></html>", headers={"Cache-Control": "no-store"})


async def api_consultar(request: Request):
    b = await request.json()
    n = max(1, min(int(b.get("max_filas", MAX_FILAS) or MAX_FILAS), MAX_FILAS))
    try:
        sql = sqlguard.validar(b.get("sql", ""))
    except sqlguard.ConsultaRechazada as e:
        return JSONResponse({"detail": str(e)}, status_code=400)
    t0 = time.time()
    try:
        res = await run_in_threadpool(erp.consultar, sql, n)
    except Exception as e:
        return JSONResponse({"detail": f"Error de la base de datos: {e}"}, status_code=502)
    N.historial(N.usuario(request), "estados", "consulta", f"{round(time.time() - t0, 1)} s · {res['n_filas_devueltas']} filas")
    return JSONResponse(res)


async def api_snapshot(request: Request):
    if request.method == "GET":
        if not SNAP.exists():
            return PlainTextResponse("Todavía no hay una foto: tocá «Actualizar todo».", status_code=404)
        return PlainTextResponse(SNAP.read_text(), headers={"Cache-Control": "no-store"})
    if not N.edita(request):
        return N.solo_lectura()
    raw = (await request.body()).decode("ascii", "ignore").strip()
    if len(raw) > 60_000_000:
        return JSONResponse({"detail": "Foto demasiado grande"}, status_code=413)
    try:
        obj = json.loads(gzip.decompress(base64.b64decode(raw)))
        assert isinstance(obj.get("mov"), dict) and isinstance(obj.get("acc"), dict)
    except Exception:
        return JSONResponse({"detail": "La foto no tiene el formato esperado"}, status_code=400)
    DIR.mkdir(parents=True, exist_ok=True)
    tmp = SNAP.with_suffix(".tmp")
    tmp.write_text(raw)
    tmp.replace(SNAP)
    N.historial(N.usuario(request), "estados", "guardar foto", obj.get("generado") or "")
    return JSONResponse({"ok": True, "generado": obj.get("generado")})


async def api_direccion(request: Request):
    if not DIRJ.exists():
        return JSONResponse({"error": "Todavía no se armó la serie: tocá «Actualizar todo»."}, status_code=404)
    return Response(DIRJ.read_bytes(), media_type="application/json", headers={"Cache-Control": "no-store"})


def rutas():
    return [Route("/estados", pagina), Route("/estados/", pagina), Route("/estados/api/consultar", api_consultar, methods=["POST"]),
            Route("/estados/api/snapshot", api_snapshot, methods=["GET", "POST"]), Route("/estados/api/direccion", api_direccion)]
