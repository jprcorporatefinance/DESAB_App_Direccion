"""Paquete para la tablet: la presentación a la Dirección sin conexión (un solo HTML con los datos adentro) y en PDF.

Corre en la PC de JPR con la plataforma levantada en el puerto 8790 (lee los mismos datos que la presentación en vivo).

    python scripts/armar_tablet.py

Deja en dist/Tablet_DESAB_AAAAMMDD/:
  DESAB_Presentacion_sin_conexion.html  se abre con Chrome en la tablet; gráficos, ayudas y aperturas guardadas
  DESAB_Presentacion_laminas.pdf        una lámina por página
  Memoria razonada y guía de conceptos (PDF)
Las aperturas que no se guardaron (por ejemplo, las operaciones del ERP) avisan que necesitan la plataforma.
"""
from __future__ import annotations

import datetime as dt
import io
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request

from PIL import Image

AQUI = pathlib.Path(__file__).resolve().parent.parent
PRES = AQUI / "static" / "presentacion"
BASE = "http://localhost:8790"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
ESTRUCTURA = "Sueldos y cargas|Gastos fijos|Gastos semifijos y no recurrentes|Gastos variables|Amortizaciones"


def leer(u: str):
    with urllib.request.urlopen(BASE + u, timeout=300) as r:
        return json.loads(r.read().decode("utf-8"))


def enc(v: str) -> str:            # igual que encodeURIComponent
    return urllib.parse.quote(str(v), safe="-_.!~*'()")


def q(**o) -> str:                 # igual que q() del explorador de directorio.js (mismo orden de claves)
    o = {"grupos": o.get("grupos") or ESTRUCTURA, "fuente": "real", **{k: o.get(k) for k in ("desde", "hasta", "gcc", "entidad", "cuenta", "rubro")}}
    return "&".join(f"{k}={enc(v)}" for k, v in o.items() if v not in (None, ""))


def main():
    D = {}
    fijas = ["/api/rentabilidad/serie", "/api/direccion", "/api/causas/arbol", "/api/equilibrio/tablero", "/api/organizacion/ppto/arbol",
             "/api/organizacion/ppto/supuestos", "/api/granos/mercado", "/api/valuacion/apv", "/api/rentabilidad/plazas",
             "/api/rentabilidad/unidades", "/api/causas/camino", "/api/mercado/tablero", "/api/mercado/geo", "/api/mercado/mapa", "/api/comercial/resumen"]
    for u in fijas:
        try:
            D[u] = leer(u); print("ok ", u)
        except Exception as e:
            print("no ", u, e)
    ej = max(f["ej"] for f in D["/api/rentabilidad/serie"]["filas"] if f.get("roic") is not None)
    try:
        D[f"/api/cierre/puente?ej={ej}"] = leer(f"/api/cierre/puente?ej={ej}")
    except Exception as e:
        print("no  cierre", e)
    # aperturas de la estructura: el ejercicio y cada plaza o negocio
    d, h = f"{ej - 1}-07", f"{ej}-06"
    ents = [None] + [p["entidad"] for p in D["/api/rentabilidad/plazas"]["plazas"]]
    for e in ents:
        u = "/api/drill/nivel?" + q(desde=d, hasta=h, entidad=e)
        try:
            D[u] = leer(u)
        except Exception as ex:
            print("no  drill", e, ex)
    # primer nivel de cada grupo del ejercicio (grupo de centros de costo → centros)
    top = D.get("/api/drill/nivel?" + q(desde=d, hasta=h)) or {}
    for it in top.get("items", []):
        if it.get("abre") == "entidad":
            u = "/api/drill/nivel?" + q(desde=d, hasta=h, gcc=it.get("clave"))
            try:
                D[u] = leer(u)
            except Exception:
                pass
    print(len(D), "fuentes guardadas")

    js = (PRES / "directorio.js").read_text(encoding="utf-8")
    viejo = '''  async function api(p) {
    const r = await fetch(p, { credentials: "same-origin" });
    if (!r.ok) throw new Error(`${p}: ${r.status}`);
    return r.json();
  }'''
    nuevo = '''  async function api(p) {            // versión sin conexión: los datos vienen guardados en la página
    const G = window.__DATOS || {};
    if (Object.prototype.hasOwnProperty.call(G, p)) return JSON.parse(JSON.stringify(G[p]));
    throw new Error("Esta apertura necesita la plataforma conectada; en la versión para la tablet no está guardada");
  }'''
    assert js.count(viejo) == 1, "cambió api() en directorio.js"
    js = js.replace(viejo, nuevo)
    html = (PRES / "directorio.html").read_text(encoding="utf-8")
    html = re.sub(r'<link rel="preconnect"[^>]*>\s*', "", html)
    html = re.sub(r'<link href="https://fonts.googleapis.com[^>]*>\s*', "", html)
    hoy = dt.date.today()
    datos = json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    ech = (AQUI / "static" / "echarts.min.js").read_text(encoding="utf-8")
    extra = f"""<style>[data-app],#app-ir{{display:none!important}}
body.pdf #controles{{display:none!important}} body.pdf *{{transition:none!important;animation:none!important}}</style>
<script>window.__DATOS={datos};if(location.search.indexOf("pdf")>=0)document.addEventListener("DOMContentLoaded",()=>document.body.classList.add("pdf"));</script>"""
    html = html.replace('<script src="/static/echarts.min.js"></script>', extra + "\n<script>" + ech + "</script>")
    html = html.replace('<script src="/static/presentacion/directorio.js"></script>', "<script>" + js.replace("</script", "<\\/script") + "</script>")
    html = html.replace("Datos en vivo de la plataforma", f"Datos del ERP al {hoy:%d/%m/%Y} · sin conexión")
    out = AQUI / "dist" / f"Tablet_DESAB_{hoy:%Y%m%d}"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True, exist_ok=True)
    f_html = out / "DESAB_Presentacion_sin_conexion.html"
    f_html.write_text(html, encoding="utf-8")
    print("html", f_html.stat().st_size // 1024, "KB")

    # PDF: una captura por lámina (sin índice ni barras), recortada al contenido
    ids = re.findall(r'^\s*L\((\d), "([^"]+)", "([^"]+)"', js, flags=re.M)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="desab_tablet_"))
    url = f_html.as_uri()
    pags = []
    for i, (_, lid, tit) in enumerate(ids):
        png = tmp / f"{i:02d}.png"
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp / 'perfil'}", "--window-size=1500,2600",
                        "--virtual-time-budget=20000", f"--screenshot={png}", f"{url}?pdf#{lid}"], capture_output=True, timeout=180)
        if not png.exists():
            print("sin captura", lid); continue
        im = Image.open(png).convert("RGB")
        fondo = im.getpixel((im.width - 5, im.height - 5))
        px = im.load()
        y = im.height - 1
        while y > 200 and all(abs(px[x, y][0] - fondo[0]) < 6 for x in range(300, im.width, 25)):
            y -= 4
        c = im.crop((272, 58, im.width, min(im.height, y + 30)))     # sin el índice de la izquierda ni la barra de arriba
        c.save(tmp / f"p{i:02d}.png", optimize=True)
        pags.append((tmp / f"p{i:02d}.png", c.size))
        print("lámina", i + 1, lid)
    if pags:   # cada captura en su página, del alto de la captura (Chrome imprime el PDF)
        f_pdf = out / "DESAB_Presentacion_laminas.pdf"
        css = "".join(f"@page p{j}{{size:{w * 0.75:.0f}px {hh * 0.75:.0f}px;margin:0}} .p{j}{{page:p{j}}}" for j, (_, (w, hh)) in enumerate(pags))
        cuerpo = "".join(f'<img class="p{j}" src="{f.name}" style="display:block;width:{w * 0.75:.0f}px;height:{hh * 0.75:.0f}px;break-after:page">' for j, (f, (w, hh)) in enumerate(pags))
        (tmp / "laminas.html").write_text(f"<!doctype html><html><head><meta charset='utf-8'><style>body{{margin:0}}{css}</style></head><body>{cuerpo}</body></html>", encoding="utf-8")
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", f"--user-data-dir={tmp / 'perfil2'}", "--no-pdf-header-footer", f"--print-to-pdf={f_pdf}",
                        (tmp / "laminas.html").as_uri()], capture_output=True, timeout=300)
        print("pdf", f_pdf.stat().st_size // 1024, "KB,", len(pags), "páginas")
    shutil.rmtree(tmp, ignore_errors=True)
    for src in [PRES / "docs" / "Guia_conceptos_Direccion_DESAB.pdf", AQUI / "entregables" / "MEMORIA_RAZONADA_PROYECTO_DESAB.pdf"]:
        if src.exists():
            shutil.copy2(src, out / src.name)
    print("listo:", out)


if __name__ == "__main__":
    sys.exit(main())
