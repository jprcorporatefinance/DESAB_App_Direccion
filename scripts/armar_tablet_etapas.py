# -*- coding: utf-8 -*-
"""Paquete de la presentación «Cuatro preguntas» (etapas.html) para tablet y para llevar:

    python scripts/armar_tablet_etapas.py [URL_BASE]

Corre con la plataforma levantada (por defecto http://127.0.0.1:8790, la instancia de la PC de JPR: lee las mismas cifras en vivo
que la presentación). Deja en dist/Presentacion_4_etapas_AAAAMMDD/:
  DESAB_Cuatro_preguntas_sin_conexion.html   un solo archivo; abre con Chrome sin internet ni plataforma (las láminas «en vivo» usan las cifras guardadas)
  DESAB_Cuatro_preguntas_laminas.pdf         una lámina por página, 16:9
  laminas_png/NN_id.png                      una imagen por lámina (para insertar en Word o PowerPoint)
  LEEME.txt
Chrome sin ventana saca las capturas: hace falta Chrome instalado."""
from __future__ import annotations

import datetime as dt
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

AQUI = pathlib.Path(__file__).resolve().parent.parent
PRES = AQUI / "static" / "presentacion"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8790").rstrip("/")


def main():
    hoy = dt.date.today()
    html = (PRES / "etapas.html").read_text(encoding="utf-8")
    secciones = re.findall(r'<section class="sl[^"]*" data-id="([^"]+)"[^>]*data-t="([^"]*)"', html)
    if not secciones:
        sys.exit("no encontré láminas en etapas.html")
    out = AQUI / "dist" / f"Presentacion_4_etapas_{hoy:%Y%m%d}"
    shutil.rmtree(out, ignore_errors=True)
    (out / "laminas_png").mkdir(parents=True)

    # 1) HTML sin conexión: es un solo archivo; los pedidos a /api fallan y cada lámina «en vivo» usa sus cifras guardadas
    sin = html.replace("</title>", " · sin conexión</title>", 1)
    (out / "DESAB_Cuatro_preguntas_sin_conexion.html").write_text(sin, encoding="utf-8")

    # 2) una captura por lámina, con las cifras en vivo
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="desab_etapas_"))
    pngs = []
    for i, (lid, tit) in enumerate(secciones, 1):
        dest = out / "laminas_png" / f"{i:02d}_{lid}.png"
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp / 'perfil'}", "--window-size=1600,900",
                        "--virtual-time-budget=20000", f"--screenshot={dest}", f"{BASE}/static/presentacion/etapas.html?pdf={i}#{lid}"],
                       capture_output=True, timeout=180)
        if dest.exists():
            pngs.append(dest)
            print("lámina", i, lid, flush=True)
        else:
            print("SIN CAPTURA", i, lid, flush=True)

    # 3) PDF: cada captura en su página de 16:9
    if pngs:
        css = "@page{size:1200px 675px;margin:0} body{margin:0} img{display:block;width:1200px;height:675px;break-after:page}"
        cuerpo = "".join(f'<img src="{p.as_uri()}">' for p in pngs)
        (tmp / "laminas.html").write_text(f"<!doctype html><html><head><meta charset='utf-8'><style>{css}</style></head><body>{cuerpo}</body></html>", encoding="utf-8")
        f_pdf = out / "DESAB_Cuatro_preguntas_laminas.pdf"
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", f"--user-data-dir={tmp / 'perfil2'}", "--no-pdf-header-footer",
                        f"--print-to-pdf={f_pdf}", (tmp / "laminas.html").as_uri()], capture_output=True, timeout=300)
        print("pdf", f_pdf.stat().st_size // 1024, "KB,", len(pngs), "láminas")
    shutil.rmtree(tmp, ignore_errors=True)

    (out / "LEEME.txt").write_text(
        f"DESAB - Presentación «Qué pasó, por qué pasó, qué es probable que pase y qué proponemos»\n"
        f"{len(pngs)} láminas · cifras del ERP al {hoy:%d/%m/%Y}\n\n"
        "1. DESAB_Cuatro_preguntas_sin_conexion.html\n"
        "   La presentación completa en un solo archivo. No necesita internet ni la plataforma.\n"
        "   En la tablet: copiarlo a Descargas, abrirlo desde «Archivos» y elegir Chrome. Se ve mejor en horizontal.\n"
        "   Teclas / toques: flechas para avanzar, N muestra las notas del orador, I el índice, F pantalla completa.\n"
        "   Las láminas «en vivo» muestran las cifras guardadas del 31/10 y los botones «APP» necesitan la plataforma.\n\n"
        "2. DESAB_Cuatro_preguntas_laminas.pdf\n"
        "   Las mismas láminas en PDF, una por página, con las cifras del día en que se armó el paquete.\n\n"
        "3. laminas_png/\n"
        "   Una imagen por lámina (1600×900), para insertar en Word o PowerPoint.\n\n"
        "Para ver la presentación CONECTADA a la plataforma (gráficos en vivo y botones «APP») usar el link de la plataforma seguido de\n"
        "/static/presentacion/etapas.html, con usuario y clave. Anda en cualquier navegador, también en la tablet.\n\n"
        "Los archivos tienen cifras de la empresa: no compartirlos.\n", encoding="utf-8")
    print("listo:", out)


if __name__ == "__main__":
    sys.exit(main())
