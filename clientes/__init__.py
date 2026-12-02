"""Clientes y Cotizador dentro de la plataforma (antes era la app aparte del puerto 8770).

Dos módulos con permisos propios:

* «clientes»  → /clientes/   cartera y Pareto por EVA, ficha integral del cliente, costos y precios, Nosis.
* «cotizador» → /cotizador/  cotizador con presupuesto numerado DSB-año-número.

Quién ve qué:
* El usuario que tiene cargado un NÚMERO DE VENDEDOR (perfil VEN) ve sólo su cartera: sus clientes, sus presupuestos,
  los análisis del cotizador y nada más; no puede consultar la base libremente ni leer Nosis de otros clientes.
* El resto (Dirección, gerencia comercial, créditos) ve todas las carteras y puede elegir un vendedor.
* Ver o editar lo decide el perfil (C/L/-) como en el resto de la plataforma.

Las claves de los vendedores ya no se generan acá: cada vendedor es un usuario de la plataforma (perfil VEN con su
número). El panel «Accesos» del cotizador crea esos usuarios y muestra la clave provisoria.

Lo que se guarda (presupuestos, parámetros, Nosis, caché de análisis) va a TRABAJO/clientes/app_clientes.sqlite;
los PDF de Nosis y nosis_scores.csv, a TRABAJO/clientes/.
"""
from __future__ import annotations

import base64
import datetime as dt
import json
import pathlib
import re
import sqlite3
import threading
import time
import uuid

import pymysql
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse
from starlette.routing import Route

import db
import nucleo as N
import os

from . import analisis, nosis, vendedores

TITULO = "Clientes y Cotizador"
AQUI = pathlib.Path(__file__).resolve().parent
DIR = N.TRABAJO / "clientes"
DIR.mkdir(parents=True, exist_ok=True)
DBF = DIR / "app_clientes.sqlite"
MAX_FILAS = int(os.environ.get("DESAB_APP_MAX_FILAS", "5000"))
IA_KEY = os.environ.get("ANTHROPIC_API_KEY") or None
IA_MODELO = os.environ.get("DESAB_IA_MODELO", "claude-sonnet-4-5")


# ------------------------------------------------------------------ base del ERP (sólo lectura)
def ejecutar(sql, max_filas, interno=False):
    sql_ok = db.validar_sql(sql)
    tope = max(1, min(int(max_filas or 500), 300000 if interno else MAX_FILAS))
    t0 = time.time()
    con = db.conectar()
    try:
        with con.cursor() as cur:
            cur.execute("SET SESSION TRANSACTION READ ONLY")
            try:
                cur.execute(f"SET SESSION max_execution_time = {db.CFG['timeout_s'] * 1000}")
            except Exception:
                pass
            cur.execute("START TRANSACTION READ ONLY")
            cur.execute(sql_ok)
            cols = [d[0] for d in (cur.description or [])]
            filas = cur.fetchmany(tope + 1)
        con.rollback()
    finally:
        con.close()
    trunc = len(filas) > tope
    return {"columnas": cols, "filas": [[db._jsonable(v) for v in r] for r in filas[:tope]], "truncado": trunc,
            "segundos": round(time.time() - t0, 2)}


_ej_int = lambda sql, n: ejecutar(sql, n, interno=True)  # noqa: E731


# ------------------------------------------------------------------ almacén propio
_lock = threading.Lock()


def _db():
    c = sqlite3.connect(DBF, check_same_thread=False, timeout=30)
    c.execute("CREATE TABLE IF NOT EXISTS docs(col TEXT, id TEXT, data TEXT, t TEXT, PRIMARY KEY(col,id))")
    return c


def db_get(col, id_):
    with _lock:
        c = _db()
        r = c.execute("SELECT data FROM docs WHERE col=? AND id=?", (col, id_)).fetchone()
        c.close()
    return json.loads(r[0]) if r else None


def db_set(col, id_, data):
    with _lock:
        c = _db()
        c.execute("INSERT OR REPLACE INTO docs VALUES(?,?,?,?)", (col, id_, json.dumps(data, ensure_ascii=False), dt.datetime.now().isoformat()))
        c.commit()
        c.close()


def db_list(col, campo=None, valor=None, n=500):
    with _lock:
        c = _db()
        rows = c.execute("SELECT id,data FROM docs WHERE col=? ORDER BY t DESC", (col,)).fetchall()
        c.close()
    out = []
    for i, d in rows:
        o = json.loads(d)
        if campo and str(o.get(campo)) != str(valor):
            continue
        out.append({"id": i, "data": o})
        if len(out) >= n:
            break
    return out


def _cache(clave, horas, fn):
    with _lock:
        c = _db()
        c.execute("CREATE TABLE IF NOT EXISTS cache(k TEXT PRIMARY KEY, data TEXT, t REAL)")
        r = c.execute("SELECT data,t FROM cache WHERE k=?", (clave,)).fetchone()
        c.close()
    if r and time.time() - r[1] < horas * 3600:
        return json.loads(r[0])
    d = fn()
    with _lock:
        c = _db()
        c.execute("INSERT OR REPLACE INTO cache VALUES(?,?,?)", (clave, json.dumps(d, default=str), time.time()))
        c.commit()
        c.close()
    return d


def _nuevo_codigo():
    anio = dt.date.today().year
    with _lock:
        c = _db()
        c.execute("CREATE TABLE IF NOT EXISTS numerador(anio INTEGER PRIMARY KEY, n INTEGER)")
        r = c.execute("SELECT n FROM numerador WHERE anio=?", (anio,)).fetchone()
        n = (r[0] if r else 0) + 1
        c.execute("INSERT OR REPLACE INTO numerador VALUES(?,?)", (anio, n))
        c.commit()
        c.close()
    return f"DSB-{anio}-{n:05d}"


def actualizar(log=print):
    """«Actualizar todo»: vacía el caché de análisis para que la próxima consulta lea el ERP, y precalienta lo pesado."""
    with _lock:
        c = _db()
        c.execute("CREATE TABLE IF NOT EXISTS cache(k TEXT PRIMARY KEY, data TEXT, t REAL)")
        c.execute("DELETE FROM cache")
        c.commit()
        c.close()
    log("Clientes: caché de análisis vaciado; leyendo proveedores, maestro de costos y lista de vendedores…")
    pv = _cache("prov:24", 24, lambda: analisis.proveedores(_ej_int, 24))
    _cache("costos:v1", 6, lambda: analisis.maestro_costos(_ej_int, pv))
    _cache("vend:lista", 6, lambda: vendedores.lista(_ej_int))
    _mios.clear()
    return {"clientes": "ok"}


# ------------------------------------------------------------------ quién pide
_mios: dict = {}
VEND_ANALISIS = {"costos", "estructura", "proveedores", "habituales", "pendientes"}


def _vid(request):
    return getattr(request.state, "vendedor", None)


def _rol(request):
    return "vendedor" if _vid(request) else "admin"


async def _es_mio(request, cli):
    if _rol(request) != "vendedor":
        return True
    try:
        cli = int(cli)
    except (TypeError, ValueError):
        return False
    vid = _vid(request)
    c = _mios.get(vid)
    if not c or time.time() - c[0] > 6 * 3600:
        ids = await run_in_threadpool(vendedores.clientes_de, _ej_int, vid)
        c = _mios[vid] = (time.time(), ids)
    return cli in c[1]


def _no_vendedor(request):
    if _rol(request) == "vendedor":
        return JSONResponse({"error": "Tu acceso es al cotizador con tu cartera."}, status_code=403)
    return None


def _err(e):
    if isinstance(e, pymysql.err.OperationalError):
        return JSONResponse({"error": f"No se pudo conectar a la base del sistema: {e}", "codigo": "sin_base"}, status_code=503)
    if isinstance(e, ValueError):
        return JSONResponse({"error": str(e), "codigo": "sql_rechazado"}, status_code=400)
    return JSONResponse({"error": f"{type(e).__name__}: {e}", "codigo": "error_sql"}, status_code=500)


# ------------------------------------------------------------------ páginas
def _pagina(archivo, prefijo):
    html = (AQUI / "web" / archivo).read_text(encoding="utf-8")
    html = html.replace('"/api/', f'"{prefijo}/api/').replace("`/api/", f"`{prefijo}/api/").replace("'/api/", f"'{prefijo}/api/")
    html = html.replace('"/cotizador"', '"/cotizador/"').replace("}/cotizador<", "}/cotizador/<")
    html = html.replace("¿está abierto iniciar.bat?", "¿estás en la red de DESAB o conectado a la VPN?")
    html = html.replace("<head>", "<head>" + _EMBED, 1)  # al principio: el resto de la hoja no lo pisa (los selectores embed son más específicos)
    return HTMLResponse(html, headers={"Cache-Control": "no-store"})


# dentro del Tablero (?embed=1): sin cabecera propia, la gramática del Tablero y la altura avisada al marco que la contiene
_EMBED = """<script>(function(){if(!/[?&]embed=1\\b/.test(location.search))return;var h=document.documentElement;
h.classList.add("embed");h.setAttribute("data-sub","clientes");h.setAttribute("data-theme","light");
var l=document.createElement("link");l.rel="stylesheet";l.href="/static/embed_subapp.css?v=20261201d";document.head.appendChild(l);
var f=document.createElement("link");f.rel="stylesheet";f.href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=Newsreader:opsz,wght@6..72,400;6..72,600;6..72,700&display=swap";document.head.appendChild(f);
var av=function(){try{parent.postMessage({desab:"subapp",altura:Math.ceil(document.documentElement.scrollHeight)},location.origin)}catch(e){}};
addEventListener("load",function(){av();if(window.ResizeObserver)new ResizeObserver(av).observe(document.body)});})();</script>
"""


async def pag_clientes(request):
    if request.url.path == "/clientes":
        return RedirectResponse("/clientes/", status_code=302)
    if _rol(request) == "vendedor":
        return RedirectResponse("/cotizador/", status_code=302)
    return _pagina("index.html", "/clientes")


async def pag_cotizador(request):
    if request.url.path == "/cotizador":
        q = request.url.query
        return RedirectResponse("/cotizador/" + ("?" + q if q else ""), status_code=302)
    return _pagina("cotizador.html", "/cotizador")


async def pag_guia(request):
    return HTMLResponse((AQUI / "web" / "guia.html").read_text(encoding="utf-8"))


# ------------------------------------------------------------------ API
async def estado(request):
    return JSONResponse({"ok": True, "base": db.CFG["database"], "host": db.CFG["host"], "ia": bool(IA_KEY), "almacen": "plataforma"})


async def consultar(request):
    if (r := _no_vendedor(request)):
        return r
    b = await request.json()
    try:
        res = await run_in_threadpool(ejecutar, b.get("sql", ""), b.get("max_filas", 500))
    except Exception as e:
        return _err(e)
    N.historial(N.usuario(request), "clientes", "consulta", f"{res['segundos']} s · {len(res['filas'])} filas")
    return JSONResponse(res)


async def db_doc(request):
    if (r := _no_vendedor(request)):
        return r
    col, id_ = request.path_params["col"], request.path_params["id"]
    if request.method == "GET":
        d = await run_in_threadpool(db_get, col, id_)
        return JSONResponse({"exists": d is not None, "data": d})
    await run_in_threadpool(db_set, col, id_, await request.json())
    return JSONResponse({"ok": True})


async def db_col(request):
    if (r := _no_vendedor(request)):
        return r
    col = request.path_params["col"]
    if request.method == "POST":
        id_ = uuid.uuid4().hex[:20]
        await run_in_threadpool(db_set, col, id_, await request.json())
        return JSONResponse({"id": id_})
    qp = request.query_params
    return JSONResponse({"docs": await run_in_threadpool(db_list, col, qp.get("campo"), qp.get("valor"), int(qp.get("n", "500")))})


def _ia_json(prompt, imagenes):
    import httpx

    cont = [{"type": "image", "source": {"type": "base64", "media_type": im.get("tipo", "image/jpeg"), "data": im["b64"]}} for im in imagenes or []]
    cont.append({"type": "text", "text": prompt + "\n\nRespondé únicamente con el JSON, sin texto adicional."})
    r = httpx.post("https://api.anthropic.com/v1/messages", timeout=180,
                   headers={"x-api-key": IA_KEY, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                   json={"model": IA_MODELO, "max_tokens": 4000, "messages": [{"role": "user", "content": cont}]})
    r.raise_for_status()
    txt = "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")
    m = re.search(r"\{.*\}|\[.*\]", txt, re.S)
    if not m:
        raise ValueError("La respuesta no trajo JSON")
    return json.loads(m.group(0))


async def ia(request):
    if not IA_KEY:
        return JSONResponse({"error": "La lectura con IA no está habilitada (falta ANTHROPIC_API_KEY).", "codigo": "sin_ia"}, status_code=501)
    b = await request.json()
    try:
        return JSONResponse({"data": await run_in_threadpool(_ia_json, b.get("prompt", ""), b.get("imagenes"))})
    except Exception as e:
        return JSONResponse({"error": str(e), "codigo": "ia_error"}, status_code=502)


async def api_nosis(request):
    if (r := _no_vendedor(request)):
        return r
    cli = re.sub(r"\D", "", request.path_params["id"])
    if not cli:
        return JSONResponse({"error": "Falta el número de cliente."}, status_code=400)
    b = await request.json()
    if b.get("accion") == "confirmar":
        n = nosis.limpiar({**(b.get("datos") or {}), "revisado": True})
        await run_in_threadpool(db_set, "nosis", cli, n)
        await run_in_threadpool(nosis.actualizar_csv, DIR, cli, n)
        N.historial(N.usuario(request), "clientes", "Nosis confirmado", "", cli)
        return JSONResponse({"ok": True, "data": n})
    texto = b.get("texto") or ""
    pdf = base64.b64decode(b["pdf_b64"]) if b.get("pdf_b64") else None
    if pdf:
        try:
            t2 = await run_in_threadpool(nosis.texto_pdf, pdf)
            if len(t2.strip()) > len(texto.strip()):
                texto = t2
        except BaseException:
            pass
    if len(re.sub(r"\s", "", texto)) < 200:
        return JSONResponse({"error": "El PDF no tiene texto seleccionable (parece escaneado). Pedí a Nosis la versión digital, "
                                      "o cargá los datos a mano en el formulario.", "codigo": "sin_texto"}, status_code=422)
    d = nosis.extraer(texto)
    if pdf:
        d["archivo"] = (await run_in_threadpool(nosis.guardar_pdf, DIR, cli, pdf, d.get("fecha_informe"))).name
    return JSONResponse({"data": d, "campos": nosis.CAMPOS})


async def api_analisis(request):
    que, qp = request.path_params["que"], request.query_params
    fresco = qp.get("fresco") == "1"
    if _rol(request) == "vendedor":
        fresco = False
        if que not in VEND_ANALISIS:
            return JSONResponse({"error": "Este análisis no está disponible en el cotizador del vendedor."}, status_code=403)
        if que in ("habituales", "pendientes") and not await _es_mio(request, qp.get("cliente")):
            return JSONResponse({"error": "El cliente no es de tu cartera."}, status_code=403)
    h = lambda x: 0 if fresco else x  # noqa: E731
    try:
        if que == "estructura":
            d0, d1 = qp.get("desde"), qp.get("hasta")
            res = await run_in_threadpool(_cache, f"est:{d0}:{d1}", h(6), lambda: analisis.estructura(_ej_int, d0, d1))
        elif que == "proveedores":
            m = int(qp.get("meses", "24"))
            res = await run_in_threadpool(_cache, f"prov:{m}", h(24), lambda: analisis.proveedores(_ej_int, m))
        elif que == "productos":
            n = int(qp.get("n", "60"))
            res = await run_in_threadpool(_cache, f"prod:{n}", h(6), lambda: analisis.productos(_ej_int, n))
        elif que == "producto":
            ids = [int(x) for x in qp.get("ids", "").split(",") if x.strip().isdigit()][:50]
            res = await run_in_threadpool(_cache, "art:" + ",".join(map(str, ids)), h(6), lambda: analisis.productos(_ej_int, 50, ids))
        elif que == "cartera":
            m = int(qp.get("meses", "12"))

            def _aj():
                pv = _cache("prov:24", 24, lambda: analisis.proveedores(_ej_int, 24))
                return analisis.cartera_ajustes(_ej_int, m, pv)
            res = await run_in_threadpool(_cache, f"cart:{m}", h(6), _aj)
        elif que == "costos":
            def _mc():
                pv = _cache("prov:24", 24, lambda: analisis.proveedores(_ej_int, 24))
                return analisis.maestro_costos(_ej_int, pv)
            res = await run_in_threadpool(_cache, "costos:v1", h(6), _mc)
        elif que == "habituales":
            cli = int(qp.get("cliente", "0"))
            res = await run_in_threadpool(_cache, f"hab:{cli}", h(6), lambda: analisis.habituales(_ej_int, cli))
        elif que == "pendientes":
            cli = qp.get("cliente")
            res = await run_in_threadpool(analisis.pendientes, _ej_int, int(cli) if cli else None)
        else:
            return JSONResponse({"error": "análisis desconocido"}, status_code=404)
        return JSONResponse(json.loads(json.dumps(res, default=str)))
    except Exception as e:
        return _err(e)


async def api_presupuesto(request):
    vend = _rol(request) == "vendedor"
    if request.method == "POST":
        if not N.edita(request):
            return N.solo_lectura()
        b = await request.json()
        if vend:
            b["vendedor"] = _vid(request)
            if b.get("codigo"):
                prev = await run_in_threadpool(db_get, "presupuestos", b["codigo"])
                if prev and str(prev.get("vendedor")) != str(_vid(request)):
                    return JSONResponse({"error": "Ese presupuesto es de otro vendedor."}, status_code=403)
            if b.get("cliente") and not await _es_mio(request, b.get("cliente")):
                return JSONResponse({"error": "El cliente no es de tu cartera."}, status_code=403)
        cod = b.get("codigo") or await run_in_threadpool(_nuevo_codigo)
        b["codigo"] = cod
        b.setdefault("emitido", dt.datetime.now().isoformat(timespec="seconds"))
        b.setdefault("emitido_por", N.usuario(request))
        await run_in_threadpool(db_set, "presupuestos", cod, b)
        N.historial(N.usuario(request), "cotizador", "presupuesto", str(b.get("cliente") or ""), cod)
        return JSONResponse({"codigo": cod})
    cod = request.query_params.get("codigo")
    if cod:
        d = await run_in_threadpool(db_get, "presupuestos", cod)
        if d and vend and str(d.get("vendedor")) != str(_vid(request)):
            d = None
        return JSONResponse({"exists": d is not None, "data": d})
    cli = request.query_params.get("cliente")
    ven = str(_vid(request)) if vend else request.query_params.get("vendedor")
    if ven:
        docs = await run_in_threadpool(db_list, "presupuestos", "vendedor", ven, 500)
        if cli:
            docs = [d for d in docs if str(d["data"].get("cliente")) == str(cli)]
    else:
        docs = await run_in_threadpool(db_list, "presupuestos", "cliente" if cli else None, cli, 200)
    return JSONResponse({"docs": docs})


async def v_yo(request):
    rol, vid = _rol(request), _vid(request)
    f = getattr(request.state, "fila", None) or {}
    return JSONResponse({"rol": rol, "vendedor": vid, "nombre": f.get("nombre") or N.usuario(request), "ia": bool(IA_KEY),
                         "edita": N.edita(request)})


def _vid_pedido(request):
    if _rol(request) == "vendedor":
        return _vid(request)
    return int(request.query_params.get("v") or 0)


def _accesos_vendedores():
    import acceso as A
    return [{"vendedor": u["vendedor"], "usuario": u["usuario"], "nombre": u["nombre"], "activo": bool(u["activo"]),
             "creado": u.get("creado"), "ultimo_ingreso": u.get("ultimo_ingreso")} for u in A.listar() if u.get("vendedor")]


def _alta_vendedor(vid, nombre, quien):
    """Crea (o blanquea) el usuario de plataforma del vendedor: usuario v<número>, perfil VEN."""
    import acceso as A
    u = f"v{vid}"
    f = A.usuario_fila(u)
    if f:
        A.crear_o_cambiar({**f, "permisos_extra": json.loads(f["permisos"] or "{}"), "vendedor": vid, "activo": True,
                           "nombre": nombre or f["nombre"]}, quien)
        return u, A.blanquear(u, quien)
    r = A.crear_o_cambiar({"usuario": u, "nombre": nombre or u, "perfil": "VEN", "vendedor": vid,
                           "nota": f"alta desde el cotizador por {quien}"}, quien)
    return u, r["clave_temporal"]


async def v_api(request):
    que, qp = request.path_params["que"], request.query_params
    adm = _rol(request) != "vendedor"
    fresco = adm and qp.get("fresco") == "1"
    try:
        if que == "vendedores":
            if not adm:
                return JSONResponse({"error": "Sólo administración."}, status_code=403)
            res = await run_in_threadpool(_cache, "vend:lista", 0 if fresco else 6, lambda: vendedores.lista(_ej_int))
        elif que == "cartera":
            vid = _vid_pedido(request)
            if vid <= 0:
                return JSONResponse({"error": "Elegí un vendedor."}, status_code=400)
            res = await run_in_threadpool(_cache, f"vcart:{vid}", 0 if (fresco or qp.get("fresco") == "1") else 6,
                                          lambda: vendedores.cartera(_ej_int, vid))
            ids = {str(c["id"]) for c in res["clientes"]}
            ns = await run_in_threadpool(db_list, "nosis", None, None, 5000)
            res = {**res, "nosis": {d["id"]: d["data"] for d in ns if d["id"] in ids}}
            _mios[vid] = (time.time(), {int(i) for i in ids})
        elif que == "cliente":
            cli = int(qp.get("id") or 0)
            if not await _es_mio(request, cli):
                return JSONResponse({"error": "El cliente no es de tu cartera."}, status_code=403)
            res = await run_in_threadpool(_cache, f"vcli:{cli}", 0 if fresco else 1,
                                          lambda: vendedores.cartera(_ej_int, _vid_pedido(request) if not adm else 0, 12, cli))
            n = await run_in_threadpool(db_get, "nosis", str(cli))
            res = {**res, "nosis": {str(cli): n} if n else {}}
        elif que == "mercado":
            res = await run_in_threadpool(_cache, "vend:mercado", 0 if fresco else 1, lambda: vendedores.mercado(_ej_int))
        elif que == "parametros":
            res = {"parametros": await run_in_threadpool(db_get, "parametros", "vigente")}
        elif que == "cfg":
            vid = _vid_pedido(request)
            if request.method == "PUT":
                if not adm or not N.edita(request):
                    return JSONResponse({"error": "Sólo administración."}, status_code=403)
                await run_in_threadpool(db_set, "vendedores_cfg", str(vid), await request.json())
            res = {"vendedor": vid, "cfg": await run_in_threadpool(db_get, "vendedores_cfg", str(vid)) or {}}
        elif que == "accesos":
            if not adm:
                return JSONResponse({"error": "Sólo administración."}, status_code=403)
            if request.method == "POST":
                if not N.edita(request):
                    return N.solo_lectura()
                b = await request.json()
                vid = int(b.get("vendedor") or 0)
                if vid <= 0:
                    return JSONResponse({"error": "Falta el vendedor."}, status_code=400)
                _mios.pop(vid, None)
                if b.get("accion") == "revocar":
                    import acceso as A
                    f = A.usuario_fila(f"v{vid}")
                    if f:
                        await run_in_threadpool(A.crear_o_cambiar, {**f, "permisos_extra": json.loads(f["permisos"] or "{}"), "activo": False},
                                                N.usuario(request))
                    return JSONResponse({"ok": True})
                u, clave = await run_in_threadpool(_alta_vendedor, vid, b.get("nombre") or "", N.usuario(request))
                return JSONResponse({"vendedor": vid, "usuario": u, "clave": clave})
            res = {"accesos": await run_in_threadpool(_accesos_vendedores)}
        else:
            return JSONResponse({"error": "pedido desconocido"}, status_code=404)
        return JSONResponse(json.loads(json.dumps(res, default=str)))
    except Exception as e:
        return _err(e)


def rutas():
    comunes = [("/api/estado", estado, ["GET"]), ("/api/ia", ia, ["POST"]), ("/api/analisis/{que}", api_analisis, ["GET"]),
               ("/api/presupuesto", api_presupuesto, ["GET", "POST"]), ("/api/v/yo", v_yo, ["GET"]),
               ("/api/v/{que}", v_api, ["GET", "POST", "PUT"])]
    solo_clientes = [("/api/consultar", consultar, ["POST"]), ("/api/db/{col}/{id}", db_doc, ["GET", "PUT"]),
                     ("/api/db/{col}", db_col, ["GET", "POST"]), ("/api/nosis/{id}", api_nosis, ["POST"])]
    r = [Route("/clientes", pag_clientes), Route("/clientes/", pag_clientes), Route("/clientes/guia", pag_guia),
         Route("/cotizador", pag_cotizador), Route("/cotizador/", pag_cotizador)]
    r += [Route("/clientes" + p, f, methods=m) for p, f, m in comunes + solo_clientes]
    r += [Route("/cotizador" + p, f, methods=m) for p, f, m in comunes]
    return r
