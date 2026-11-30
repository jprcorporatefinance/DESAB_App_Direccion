"""Enlace para compartir «Cómo DESAB agrega valor» (26/11/2026), igual que el cierre contable: un servidor chico con una clave de
ingreso, detrás del túnel de JPR y de un sitio de Netlify que sólo redirige.

- GET /            pantalla de ingreso (sin sesión) o la página (static/presentacion/agregar_valor.html) con la barra «Actualizar».
- POST /api/ingresar   {clave} → cookie firmada por 12 horas.
- GET  /api/estado     fecha de los datos y estado de la actualización.
- POST /api/actualizar corre «Actualizar todo» de la plataforma (ERP → estados → … → cadena del Pentágono → esta página) en otro
                       proceso; si falta la VPN, los pasos del ERP fallan solos y la página se rearma con las réplicas locales.

Variables: DESAB_VALOR_PUERTO (8812), DESAB_VALOR_CLAVE o DESAB_VALOR_CLAVE_FILE (%USERPROFILE%\\.desab\\valor_clave.txt).
Sin clave sólo atiende pedidos de esta PC.
    python -X utf8 -m plan_valor.servidor_valor        (iniciar_valor.bat)
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import html
import os
import pathlib
import secrets
import subprocess
import sys
import threading
import time

import uvicorn
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Route

RAIZ = pathlib.Path(__file__).resolve().parent.parent
PAGINA = RAIZ / "static" / "presentacion" / "agregar_valor.html"
LOG = RAIZ / "datos" / "actualizar_valor.log"


def _clave() -> str:
    c = os.environ.get("DESAB_VALOR_CLAVE", "").strip()
    if c:
        return c
    f = pathlib.Path(os.environ.get("DESAB_VALOR_CLAVE_FILE", pathlib.Path.home() / ".desab" / "valor_clave.txt"))
    return f.read_text(encoding="utf-8").strip() if f.exists() else ""


CLAVE = _clave()
SECRETO = hashlib.sha256(f"desab-valor|{CLAVE}".encode()).hexdigest() if CLAVE else secrets.token_hex(16)
DURA = 12 * 3600
ACT = {"corriendo": False, "inicio": None, "fin": None, "paso": None, "resultado": None}


def _firma(t: str) -> str:
    return hmac.new(SECRETO.encode(), t.encode(), hashlib.sha256).hexdigest()


def _sesion_ok(r: Request) -> bool:
    try:
        t, f = r.cookies.get("valor", "").split(".")
        return hmac.compare_digest(f, _firma(t)) and time.time() - int(t) < DURA
    except Exception:
        return False


def _local(r: Request) -> bool:
    return (r.client.host if r.client else "") in ("127.0.0.1", "::1") and "x-forwarded-for" not in r.headers


class Acceso(BaseHTTPMiddleware):
    async def dispatch(self, r, call_next):
        if r.url.path in ("/api/ingresar", "/favicon.ico") or (CLAVE and _sesion_ok(r)) or (not CLAVE and _local(r)):
            return await call_next(r)
        if r.url.path == "/" and r.method == "GET":
            return HTMLResponse(INGRESO, headers={"Cache-Control": "no-store"})
        return JSONResponse({"error": "Ingresá la clave", "login": True}, status_code=401)


INGRESO = """<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cómo DESAB agrega valor</title><meta name="robots" content="noindex">
<style>:root{--papel:#fff;--tinta:#121212;--gris:#6b6b6b;--marca:#e3120b;--dato:#1f4fa8;--neg:#a8322b}
@media (prefers-color-scheme:dark){:root{--papel:#141414;--tinta:#eeeeec;--gris:#9a9a96;--marca:#ff4136;--dato:#7fa6ee;--neg:#e2827b}}
body{margin:0;background:var(--papel);color:var(--tinta);font-family:Georgia,"Times New Roman",serif}
main{max-width:420px;margin:12vh auto 0;padding:0 max(16px,env(safe-area-inset-left,0px))}
.cab{border-top:4px solid var(--marca);border-bottom:1px solid var(--tinta);padding:8px 0;font:600 13px/1 "Arial Narrow",system-ui,sans-serif;letter-spacing:.06em;text-transform:uppercase}
h1{font-weight:400;font-size:34px;line-height:1.1;margin:28px 0 8px}p{color:var(--gris);font-style:italic;margin:0 0 24px}
label{font:600 13px "Arial Narrow",system-ui,sans-serif;letter-spacing:.04em;text-transform:uppercase}
input{display:block;width:100%;box-sizing:border-box;font:16px system-ui,sans-serif;padding:10px;margin:6px 0 14px;border:1px solid var(--tinta);background:var(--papel);color:var(--tinta)}
button{font:600 15px system-ui,sans-serif;padding:10px 18px;border:1px solid var(--tinta);background:var(--tinta);color:var(--papel);cursor:pointer}
#err{color:var(--neg);font:14px system-ui,sans-serif;min-height:1.4em}</style></head><body><main>
<div class="cab">DESAB · Plan de valor</div><h1>Cómo DESAB agrega valor</h1><p>Información reservada de DESAB. Ingresá la clave que te pasaron.</p>
<form id="f"><label for="c">Clave</label><input id="c" type="password" autocomplete="current-password" required><button>Entrar</button><div id="err"></div></form>
<script>document.getElementById("f").addEventListener("submit",async e=>{e.preventDefault();const r=await fetch("api/ingresar",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({clave:document.getElementById("c").value})});
if(r.ok)location.reload();else document.getElementById("err").textContent=(await r.json().catch(()=>({}))).error||"No se pudo entrar"});</script></main></body></html>"""

BARRA = """<div class="ed-act" id="ed-act"><span id="ed-act-t">Datos de la última actualización.</span>
<button type="button" id="ed-act-b">Actualizar con el último cierre</button></div>
<style>.ed-act{display:flex;flex-wrap:wrap;gap:6px 16px;align-items:center;justify-content:space-between;font-family:var(--rotulo);font-size:13px;color:var(--tinta-2);
border-bottom:1px solid var(--filete);padding:8px 0}.ed-act button{font:600 13px var(--rotulo);background:var(--papel);color:var(--dato);border:1px solid var(--dato);padding:6px 12px;cursor:pointer}
.ed-act button[disabled]{color:var(--gris);border-color:var(--filete);cursor:default}</style>
<script>(function(){const t=document.getElementById("ed-act-t"),b=document.getElementById("ed-act-b");let antes=null;
async function estado(){const r=await fetch("api/estado",{cache:"no-store"});if(!r.ok)return;const j=await r.json();
 if(antes===null)antes=j.datos;
 if(j.corriendo){b.disabled=true;b.textContent="Actualizando…";t.textContent="Actualizando desde el ERP: "+(j.paso||"empezando")+". Tarda varios minutos; podés seguir leyendo.";setTimeout(estado,8000);return;}
 b.disabled=false;b.textContent="Actualizar con el último cierre";
 t.textContent="Datos al "+(j.datos||"—")+(j.resultado?" · última actualización: "+j.resultado:"");
 if(antes&&j.datos&&j.datos!==antes)location.reload();}
b.addEventListener("click",async()=>{b.disabled=true;const r=await fetch("api/actualizar",{method:"POST"});if(r.ok)setTimeout(estado,1500);else{t.textContent="No se pudo iniciar la actualización.";b.disabled=false;}});
estado();})();</script>"""


def _datos_al() -> str | None:
    return dt.datetime.fromtimestamp(PAGINA.stat().st_mtime).strftime("%d/%m/%Y %H:%M") if PAGINA.exists() else None


async def inicio(r):
    if not PAGINA.exists():
        return HTMLResponse("<p>La página todavía no se armó: tocá Actualizar.</p>" + BARRA)
    h = PAGINA.read_text(encoding="utf-8").replace('<main class="ed">', '<main class="ed">' + BARRA, 1)
    return HTMLResponse(h, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex", "Referrer-Policy": "no-referrer"})


async def ingresar(r: Request):
    j = await r.json()
    if not CLAVE:
        return JSONResponse({"ok": _local(r)}, status_code=200 if _local(r) else 403)
    if not hmac.compare_digest(str(j.get("clave", "")), CLAVE):
        time.sleep(1)
        return JSONResponse({"error": "Clave incorrecta"}, status_code=401)
    t = str(int(time.time()))
    resp = JSONResponse({"ok": True})
    resp.set_cookie("valor", f"{t}.{_firma(t)}", max_age=DURA, httponly=True, samesite="lax", secure=r.headers.get("x-forwarded-proto") == "https")
    return resp


def _correr():
    """«Actualizar todo» de la plataforma en un proceso aparte (mismo código y datos que el Tablero)."""
    ACT.update(corriendo=True, inicio=dt.datetime.now().isoformat(timespec="seconds"), fin=None, paso="empezando", resultado=None)
    codigo = ("import servidor as S\n"
              "import json\n"
              "for n, fn in S._pasos_todo():\n"
              "    print('PASO', n, flush=True)\n"
              "    try:\n"
              "        fn('enlace valor'); print('OK', n, flush=True)\n"
              "    except Exception as e:\n"
              "        print('ERROR', n, type(e).__name__, e, flush=True)\n")
    ok = err = 0
    fallas: list[str] = []
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG, "w", encoding="utf-8") as lg:
            p = subprocess.Popen([sys.executable, "-X", "utf8", "-c", codigo], cwd=RAIZ, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 text=True, encoding="utf-8", errors="replace", env={**os.environ, "DESAB_SIN_LOGIN": ""})
            for linea in p.stdout:
                lg.write(linea); lg.flush()
                if linea.startswith("PASO "):
                    ACT["paso"] = linea[5:].strip()[:120]
                elif linea.startswith("OK "):
                    ok += 1
                elif linea.startswith("ERROR "):
                    err += 1
                    fallas.append(linea[6:].split(" OperationalError")[0].split(" Exception")[0].strip()[:60])
            p.wait()
        # la página se arma también aunque haya fallado algún paso del ERP (réplicas locales)
        if err or not PAGINA.exists():
            subprocess.run([sys.executable, "-X", "utf8", "-m", "plan_valor.agregar_valor"], cwd=RAIZ, capture_output=True)
        ACT["resultado"] = f"{dt.datetime.now():%d/%m/%Y %H:%M}, {ok} pasos bien" + (f" y {err} con error ({'; '.join(fallas)}); el resto se actualizó" if err else "")
    except Exception as e:  # noqa: BLE001
        ACT["resultado"] = f"error: {type(e).__name__}: {e}"
    finally:
        ACT.update(corriendo=False, fin=dt.datetime.now().isoformat(timespec="seconds"), paso=None)


async def actualizar(r):
    if not ACT["corriendo"]:
        threading.Thread(target=_correr, daemon=True).start()
    return JSONResponse({"ok": True})


async def estado(r):
    return JSONResponse({**ACT, "datos": _datos_al()})


async def favicon(r):
    return HTMLResponse("", status_code=204)


app = Starlette(routes=[Route("/", inicio), Route("/api/ingresar", ingresar, methods=["POST"]), Route("/api/estado", estado),
                        Route("/api/actualizar", actualizar, methods=["POST"]), Route("/favicon.ico", favicon)],
                middleware=[Middleware(Acceso)])

if __name__ == "__main__":
    puerto = int(os.environ.get("DESAB_VALOR_PUERTO", "8812"))
    print(f"Cómo DESAB agrega valor · http://127.0.0.1:{puerto}" + ("" if CLAVE else "  (sin clave: sólo desde esta PC)"))
    uvicorn.run(app, host="127.0.0.1", port=puerto, log_level="warning", proxy_headers=True, forwarded_allow_ips="127.0.0.1")
