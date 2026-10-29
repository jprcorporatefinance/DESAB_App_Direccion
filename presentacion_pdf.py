"""Imprime static/presentacion/direccion.html en dos PDF, con la plataforma corriendo en el puerto 8790.

  python presentacion_pdf.py

- docs/direccion_diapositivas.pdf: una lámina por página (16:9); cada lámina se achica hasta entrar y
  el anexo de preguntas sale con las respuestas abiertas. Sin los botones ▶ (en un PDF no abren nada).
- docs/direccion_guion.pdf: A4 apaisado, cada lámina con su guion (qué decir, qué mostrar, si preguntan).
"""
import pathlib
import subprocess
import tempfile

AQUI = pathlib.Path(__file__).resolve().parent
PRES = AQUI / "static" / "presentacion"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
BASE = '<base href="http://localhost:8790/static/presentacion/">'

CSS = """<style>
@page{size:%(pagina)s;margin:%(margen)s}
body.imp{overflow:visible;background:#fff}
body.imp .top,body.imp .pie,body.imp .prog,body.imp .bt-hoja,body.imp .app-velo{display:none!important}
body.imp .deck{position:static}
body.imp section.sl{position:relative!important;inset:auto!important;opacity:1!important;transform:none!important;transition:none!important;overflow:visible!important;padding:10px 14px!important;box-sizing:border-box;break-after:page;page-break-after:always;break-inside:%(corte)s}
body.imp section.sl:last-of-type{break-after:auto}
body.imp .pruebas{display:none!important}
body.imp section.sl svg{max-height:300px;width:auto;max-width:100%%;display:block;margin:0 auto}
body.imp #s-preguntas{break-inside:auto}
%(notas)s
</style></head>"""

GUION = ("body.imp .notas{display:grid!important;grid-template-columns:1fr 1fr 1fr;gap:10px 18px;position:static!important;"
         "margin-top:12px;padding:10px 12px;border-top:2px solid #0d6b4f;font-size:11.5px;background:#f6f8f7;break-inside:avoid}")

# después de dibujar los gráficos: modo impresión, respuestas abiertas y cada lámina achicada hasta entrar
JS = """<script>
window.addEventListener("load",()=>setTimeout(()=>{
  document.body.classList.add("imp"); document.querySelectorAll("details").forEach(d=>d.open=true);
  const W=%(ancho)d,H=%(alto)d;
  document.querySelectorAll("section.sl:not(#s-preguntas)").forEach(s=>{
    let z=1;
    for(let k=0;k<8;k++){ s.style.zoom=z; s.style.width=(W/z)+"px"; const h=s.scrollHeight*z; if(h<=H) break; z=z*H/h*0.985; }
  });
},1500));
</script></body>"""

VARIANTES = {
    "direccion_diapositivas": dict(pagina="338.7mm 190.5mm", margen="6mm", notas="body.imp .notas{display:none!important}", corte="avoid", ancho=1235, alto=600),
    "direccion_guion": dict(pagina="A4 landscape", margen="9mm", notas=GUION, corte="auto", ancho=1040, alto=99999),
}


def main():
    html = (PRES / "direccion.html").read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        for nombre, v in VARIANTES.items():
            s = html.replace("<head>", "<head>" + BASE, 1).replace("</head>", CSS % v, 1)
            i = s.rfind("</body>")
            s = s[:i] + JS % v + s[i + 7:]
            fuente = pathlib.Path(tmp) / (nombre + ".html")
            fuente.write_text(s, encoding="utf-8")
            salida = PRES / "docs" / (nombre + ".pdf")
            subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--virtual-time-budget=25000",
                            f"--print-to-pdf={salida}", fuente.as_uri()], check=True, capture_output=True)
            print(salida)


if __name__ == "__main__":
    main()
