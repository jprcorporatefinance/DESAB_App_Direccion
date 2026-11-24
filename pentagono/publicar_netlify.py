"""Versión web cifrada del Tablero de la Dirección y del Manual (Netlify).

Arma un sitio estático con la misma interfaz del Pentágono (/pentagono/) y una foto de las respuestas de la API que usan sus
secciones. Esa foto y el código de las vistas se cifran en esta PC con AES-256-GCM y una clave derivada de la contraseña (PBKDF2-SHA256, 600.000
iteraciones): a Netlify sólo llega el texto cifrado. El navegador pide la contraseña, descifra y sirve la foto a la interfaz.
Lo que no está en la foto (drill a asientos y comprobantes, recálculos) responde «disponible en la plataforma».

    python -m pentagono.publicar_netlify --base http://127.0.0.1:8796 --urls urls.json --clave-archivo clave.txt --sitio <nombre> [--sin-subir]

La base es una instancia local sin ingreso (DESAB_SIN_LOGIN=1, sólo 127.0.0.1) de la que se leen las respuestas.
El token de Netlify sale del ingreso de la CLI de Netlify de esta PC (%APPDATA%/netlify/Config/config.json) o de NETLIFY_AUTH_TOKEN.
"""
from __future__ import annotations

import base64
import gzip
import hashlib
import io
import json
import os
import re
import secrets
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
ITERACIONES = 600_000
EXCLUIR = ("/api/pentagono/rag", "/api/organizacion", "/api/pentagono/manual/recalcular")   # búsqueda en la biblioteca, datos del personal, acciones


def cifrar(texto: str, clave: str) -> dict:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    sal, iv = secrets.token_bytes(16), secrets.token_bytes(12)
    k = hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), sal, ITERACIONES, dklen=32)
    ct = AESGCM(k).encrypt(iv, gzip.compress(texto.encode("utf-8"), compresslevel=9, mtime=0), None)
    b = lambda x: base64.b64encode(x).decode()  # noqa: E731
    return {"v": 1, "kdf": "PBKDF2-SHA256", "it": ITERACIONES, "sal": b(sal), "iv": b(iv), "ct": b(ct)}


def clave_url(u: str) -> str:
    """Clave de la foto: ruta + parámetros ordenados (el orden en que la interfaz los arma no importa)."""
    p = urllib.parse.urlsplit(u)
    q = sorted(urllib.parse.parse_qsl(p.query, keep_blank_values=True))
    return p.path + ("?" + urllib.parse.urlencode(q) if q else "")


def capturar(base: str, urls: list[str], log=print) -> dict:
    foto = {}
    for u in sorted(set(urls)):
        k = clave_url(u)
        if any(k.startswith(x) for x in EXCLUIR) or not k.startswith("/api/"):
            continue
        try:
            with urllib.request.urlopen(base.rstrip("/") + k, timeout=600) as r:
                t = r.read().decode("utf-8")
            json.loads(t)
            foto[k] = t
        except Exception as e:  # noqa: BLE001
            log(f"  sin capturar {k}: {e}")
    log(f"  {len(foto)} respuestas capturadas")
    return foto


SHIM = r"""
<style>
#gate{position:fixed;inset:0;background:#fff;z-index:9999;display:flex;align-items:center;justify-content:center;font-family:'IBM Plex Sans',Arial,sans-serif}
#gate .caja{max-width:420px;width:92%;border-top:4px solid #E3120B;padding:26px 0}
#gate h1{font-family:Newsreader,Georgia,serif;font-size:30px;margin:0 0 6px}#gate p{color:#555;font-size:14px;margin:0 0 18px}
#gate input{width:100%;font-size:16px;padding:10px;border:1px solid #121212;box-sizing:border-box}
#gate button{margin-top:10px;width:100%;padding:10px;background:#121212;color:#fff;border:0;font-size:15px;cursor:pointer}
#gate .err{color:#C8102E;font-size:13px;min-height:18px;margin-top:8px}
</style>
<div id="gate"><div class="caja"><h1>DESAB · Dirección</h1><p>Tablero de la Dirección y Manual. Ingresá la clave para ver la información.</p>
<form id="gate-f"><input id="gate-k" type="password" autocomplete="current-password" placeholder="Clave" autofocus><button>Ingresar</button><div class="err" id="gate-e"></div></form></div></div>
<script>
(function () {
  const b64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  async function abrir(clave) {
    const P = await (await fetch('datos.cifrados.json', { cache: 'no-store' })).json();
    const km = await crypto.subtle.importKey('raw', new TextEncoder().encode(clave), 'PBKDF2', false, ['deriveKey']);
    const k = await crypto.subtle.deriveKey({ name: 'PBKDF2', salt: b64(P.sal), iterations: P.it, hash: 'SHA-256' }, km, { name: 'AES-GCM', length: 256 }, false, ['decrypt']);
    const gz = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: b64(P.iv) }, k, b64(P.ct));
    const txt = await new Response(new Blob([gz]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
    return JSON.parse(txt);
  }
  const ordenar = u => { const x = new URL(u, location.origin); const q = [...x.searchParams.entries()].sort((a, b) => a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : (a[1] < b[1] ? -1 : 1)); return x.pathname + (q.length ? '?' + new URLSearchParams(q).toString() : ''); };
  function instalar(F) {
    const orig = window.fetch.bind(window);
    window.fetch = async (u, opt) => {
      const s = typeof u === 'string' ? u : u.url;
      if (s.includes('/api/')) {
        let k = ordenar(s);
        if (k in F && !(opt && opt.method && opt.method !== 'GET')) return new Response(F[k], { status: 200, headers: { 'Content-Type': 'application/json' } });
        return new Response(JSON.stringify({ error: 'Disponible sólo en la plataforma de DESAB (consulta en vivo o recálculo). Esta es la versión web de consulta.' }), { status: 200, headers: { 'Content-Type': 'application/json' } });
      }
      return orig(u, opt);
    };
  }
  function cargar(srcs, i = 0) { if (i >= srcs.length) return; const s = document.createElement('script'); s.src = srcs[i]; s.onload = () => cargar(srcs, i + 1); document.body.appendChild(s); }
  document.getElementById('gate-f').onsubmit = async ev => {
    ev.preventDefault();
    const e = document.getElementById('gate-e'); e.textContent = 'Abriendo…';
    try {
      const B = await abrir(document.getElementById('gate-k').value);
      instalar(B.api);
      document.getElementById('gate').remove();
      cargar(__SCRIPTS__.map(p => URL.createObjectURL(new Blob([B.js[p]], { type: 'text/javascript' }))));
    } catch (x) { e.textContent = 'Clave incorrecta.'; }
  };
})();
</script>
"""


def armar(foto: dict, clave: str, carpeta: Path, log=print) -> Path:
    import shutil
    if carpeta.exists():
        shutil.rmtree(carpeta)
    (carpeta / "pentagono" / "web").mkdir(parents=True)
    (carpeta / "static").mkdir()
    web = AQUI / "web"
    html = (web / "index.html").read_text(encoding="utf-8")
    scripts = re.findall(r'<script src="(/pentagono/web/[^"]+)"></script>', html)
    for s in scripts:
        html = html.replace(f'<script src="{s}"></script>', "")
    shutil.copy(web / "estilo.css", carpeta / "pentagono" / "web" / "estilo.css")
    codigo = {sc: (web / sc.split("/")[-1].split("?")[0]).read_text(encoding="utf-8") for sc in scripts}
    shutil.copy(RAIZ / "static" / "echarts.min.js", carpeta / "static" / "echarts.min.js")
    html = html.replace("</body>", SHIM.replace("__SCRIPTS__", json.dumps(scripts)) + "</body>")
    html = html.replace("<title>", '<meta name="robots" content="noindex,nofollow"><title>')
    (carpeta / "index.html").write_text(html, encoding="utf-8")
    (carpeta / "pentagono" / "index.html").write_text(html, encoding="utf-8")
    (carpeta / "datos.cifrados.json").write_text(json.dumps(cifrar(json.dumps({"api": foto, "js": codigo}, ensure_ascii=False), clave)), encoding="utf-8")
    (carpeta / "pentagono" / "datos.cifrados.json").write_text((carpeta / "datos.cifrados.json").read_text(encoding="utf-8"), encoding="utf-8")
    (carpeta / "_headers").write_text("/*\n  X-Robots-Tag: noindex, nofollow\n  Cache-Control: no-cache\n  Referrer-Policy: no-referrer\n", encoding="utf-8")
    log(f"  sitio armado en {carpeta} ({sum(f.stat().st_size for f in carpeta.rglob('*') if f.is_file()) / 1e6:.1f} MB)")
    return carpeta


def _token() -> str:
    t = os.environ.get("NETLIFY_AUTH_TOKEN")
    if t:
        return t
    p = Path(os.environ["APPDATA"]) / "netlify" / "Config" / "config.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    return d["users"][d["userId"]]["auth"]["token"]


def _api(metodo: str, ruta: str, token: str, datos: bytes | None = None, tipo: str | None = None):
    h = {"Authorization": f"Bearer {token}"}
    if tipo:
        h["Content-Type"] = tipo
    req = urllib.request.Request(f"https://api.netlify.com/api/v1{ruta}", data=datos, method=metodo, headers=h)
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read().decode("utf-8") or "{}")


def subir(carpeta: Path, nombre: str, log=print) -> dict:
    token = _token()
    sitios = _api("GET", "/sites?per_page=100", token)
    s = next((x for x in sitios if x.get("name") == nombre), None)
    if not s:
        s = _api("POST", "/sites", token, json.dumps({"name": nombre}).encode(), "application/json")
        log(f"  sitio creado: {s.get('ssl_url') or s.get('url')}")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in carpeta.rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(carpeta).as_posix())
    d = _api("POST", f"/sites/{s['id']}/deploys", token, buf.getvalue(), "application/zip")
    log(f"  deploy {d.get('id')} · estado {d.get('state')}")
    return {"sitio": s.get("id"), "url": s.get("ssl_url") or s.get("url"), "deploy": d.get("id")}


def limpiar_deploys(sitio: str, actual: str, log=print) -> int:
    """Borra los deploys anteriores: cada uno queda accesible en <id>--sitio.netlify.app con la foto (y la clave) de su día."""
    token = _token()
    n = 0
    for d in _api("GET", f"/sites/{sitio}/deploys?per_page=100", token):
        if d.get("id") != actual:
            try:
                _api("DELETE", f"/deploys/{d['id']}", token)
                n += 1
            except Exception:  # noqa: BLE001
                pass
    log(f"  {n} deploys anteriores borrados")
    return n


# ---------------------------------------------------------------- publicación automática (la llama el programador del manual)
SITIO = os.environ.get("DESAB_WEB_SITIO", "desab-direccion")
PUERTO_CAPTURA = int(os.environ.get("DESAB_WEB_PUERTO_CAPTURA", "8796"))
CLAVE = AQUI / "datos" / "web" / "clave.txt"          # fuera de git (pentagono/datos/ está ignorado); o DESAB_WEB_CLAVE / DESAB_WEB_CLAVE_FILE
ESTADO_WEB = AQUI / "datos" / "web" / "estado.json"


def _clave() -> str:
    v = os.environ.get("DESAB_WEB_CLAVE")
    if v:
        return v
    f = Path(os.environ.get("DESAB_WEB_CLAVE_FILE") or CLAVE)
    if not f.is_file():
        raise RuntimeError(f"Falta la clave de la versión web ({f}).")
    return f.read_text(encoding="utf-8").rstrip("\r\n")


def urls_actuales(base: str) -> list[str]:
    """Las consultas que piden las secciones del tablero y del manual, con el último mes y los ejercicios con apertura por unidad."""
    with urllib.request.urlopen(base + "/api/pentagono/serie", timeout=600) as r:
        mes = json.loads(r.read().decode("utf-8")).get("ultimo")
    e = int(mes[:4]) + (int(mes[5:7]) >= 7)
    fijas = ["/api/pentagono/serie", "/api/pentagono/cierre", "/api/pentagono/trilema", "/api/pentagono/resultados", "/api/pentagono/plan/versiones",
             "/api/pentagono/plan/caja/historial", "/api/rentabilidad/serie", "/estados/api/direccion", "/api/pentagono/manual/estado",
             "/api/pentagono/presupuesto?dim=Departamento&filtros=%7B%7D", "/api/tesoreria/pronostico?agr=mes"]
    fijas += [f"/api/pentagono/plan?parte={p}" for p in ("portada", "unidades", "presupuesto", "backtest", "backtest_caja", "valor", "eva", "supuestos")]
    fijas += [f"/api/pentagono/plan/caja?escala={x}" for x in ("dia", "semana", "mes", "trimestre")]
    fijas += [f"/api/pentagono/manual/{c}" for c in ("macro", "remedicion", "cobertura", "balance", "capital", "roic", "dinamica", "granos", "otras", "riesgo")]
    fijas += [f"/api/rentabilidad/unidades?ej={x}" for x in range(2023, e + 1)]
    fijas += [f"/api/pentagono/negocios?mes={mes}", f"/api/pentagono/palancas?mes={mes}", f"/api/tesoreria/directo?mes={mes}",
              f"/api/pentagono/eecc?h={mes}&alcance=mes", f"/api/pentagono/bienes?mes={mes}", f"/api/pentagono/bienes/serie?desde={e - 1}-07&hasta={e}-06"]
    return fijas


def _leer_estado() -> dict:
    try:
        return json.loads(ESTADO_WEB.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def publicar(log=print, motivo: str = "manual") -> dict:
    """Levanta una copia local sin ingreso sólo en 127.0.0.1 (no se expone), captura las respuestas, la apaga, cifra y sube a Netlify.
    Borra los deploys anteriores para que no queden fotos viejas accesibles."""
    import datetime as dt
    import subprocess
    import time
    clave = _clave()
    base = f"http://127.0.0.1:{PUERTO_CAPTURA}"
    env = {**os.environ, "DESAB_SIN_LOGIN": "1", "DESAB_APP_PUERTO": str(PUERTO_CAPTURA), "DESAB_APP_HOST": "127.0.0.1",
           "DESAB_MANUAL_SIN_PROGRAMADOR": "1", "DESAB_MERCADO_SIN_PROGRAMADOR": "1", "DESAB_ACTUALIZAR_TODO_HORA": "", "PYTHONIOENCODING": "utf-8"}
    proc = subprocess.Popen([sys.executable, str(RAIZ / "servidor.py")], cwd=str(RAIZ), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        for _ in range(90):
            try:
                urllib.request.urlopen(base + "/api/pentagono/cierre", timeout=10).read()
                break
            except Exception:  # noqa: BLE001
                time.sleep(2)
        else:
            raise RuntimeError("La copia local de captura no arrancó.")
        foto = capturar(base, urls_actuales(base), log=log)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except Exception:  # noqa: BLE001
            proc.kill()
    if len(foto) < 20:
        raise RuntimeError(f"Sólo se capturaron {len(foto)} respuestas: no se publica una versión incompleta.")
    carpeta = armar(foto, clave, AQUI / "datos" / "web_netlify", log=log)
    r = subir(carpeta, SITIO, log=log)
    try:
        limpiar_deploys(r["sitio"], r["deploy"], log=log)
    except Exception as e:  # noqa: BLE001
        log(f"  no se pudieron borrar los deploys anteriores: {e}")
    est = {"publicado": dt.datetime.now().isoformat(timespec="seconds"), "url": r["url"], "respuestas": len(foto), "motivo": motivo, "deploy": r["deploy"]}
    ESTADO_WEB.parent.mkdir(parents=True, exist_ok=True)
    ESTADO_WEB.write_text(json.dumps(est, ensure_ascii=False), encoding="utf-8")
    return est


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    a = sys.argv[1:]
    arg = lambda k, d=None: a[a.index(k) + 1] if k in a else d  # noqa: E731
    if "--urls" not in a:                       # uso normal: todo automático (captura, cifrado, subida y limpieza)
        print(publicar(motivo="consola"))
    else:
        urls = json.loads(Path(arg("--urls")).read_text(encoding="utf-8"))
        clave = Path(arg("--clave-archivo")).read_text(encoding="utf-8").rstrip("\r\n")
        foto = capturar(arg("--base", "http://127.0.0.1:8796"), urls)
        carpeta = armar(foto, clave, Path(arg("--carpeta", str(AQUI / "datos" / "web_netlify"))))
        if "--sin-subir" not in a:
            print(subir(carpeta, arg("--sitio")))
