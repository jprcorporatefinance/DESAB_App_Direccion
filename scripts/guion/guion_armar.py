# -*- coding: utf-8 -*-
"""Arma el guion de la exposición en Word (identidad JPR v2.0). Uso: python guion_armar.py <salida.docx>"""
import sys
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

import guion_datos as G

BOSQUE, BOSQUED, BRONCE, SALVIA, TINTA, TINTA2 = "14463A", "0D3229", "9A6E3A", "6E7A73", "14201B", "3C4741"
ARENA, BOSQUEP, LINEA, PAPEL = "F1ECE1", "D9E5DE", "E0D9C9", "FBF9F4"
DISP, SERIF, MONO = "Newsreader", "Source Serif 4", "IBM Plex Mono"

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(2.2)
sec.top_margin, sec.bottom_margin = Cm(2), Cm(2)


def fuente(run, nombre, tam=None, color=None, neg=None, cur=None):
    run.font.name = nombre
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts"); rpr.append(rf)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(a), nombre)
    if tam: run.font.size = Pt(tam)
    if color: run.font.color.rgb = RGBColor.from_string(color)
    if neg is not None: run.bold = neg
    if cur is not None: run.italic = cur
    return run


def sombra(p, color, borde_izq=None):
    ppr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), color); ppr.append(shd)
    if borde_izq:
        b = OxmlElement("w:pBdr"); l = OxmlElement("w:left")
        for k, v in (("w:val", "single"), ("w:sz", "18"), ("w:space", "8"), ("w:color", borde_izq)):
            l.set(qn(k), v)
        b.append(l); ppr.append(b)


def borde_inf(p, color=LINEA):
    ppr = p._p.get_or_add_pPr(); b = OxmlElement("w:pBdr"); d = OxmlElement("w:bottom")
    for k, v in (("w:val", "single"), ("w:sz", "6"), ("w:space", "4"), ("w:color", color)):
        d.set(qn(k), v)
    b.append(d); ppr.append(b)


def par(texto="", nombre=SERIF, tam=11, color=TINTA, neg=False, cur=False, antes=0, despues=6, alin=None, interl=1.3, sangria=None):
    p = doc.add_paragraph()
    pf = p.paragraph_format; pf.space_before = Pt(antes); pf.space_after = Pt(despues); pf.line_spacing = interl
    if alin: p.alignment = alin
    if sangria is not None: pf.left_indent = Cm(sangria)
    if texto:
        fuente(p.add_run(texto), nombre, tam, color, neg, cur)
    return p


def ceja(texto, color=BRONCE, antes=10):
    return par(texto.upper(), MONO, 8.5, color, antes=antes, despues=3)


def titulo(texto, tam=20, color=BOSQUE, antes=4, despues=6):
    p = par(texto, DISP, tam, color, antes=antes, despues=despues, interl=1.1)
    p.paragraph_format.keep_with_next = True
    return p


def acciones(texto, p=None, tam=11, color=TINTA):
    """Escribe un texto donde lo que va entre corchetes es una acción (mono, bronce) y no se dice."""
    p = p or par(tam=tam)
    import re
    for trozo in re.split(r"(\[[^\]]*\])", texto):
        if not trozo:
            continue
        if trozo.startswith("["):
            fuente(p.add_run(trozo), MONO, tam - 2, BRONCE)
        else:
            fuente(p.add_run(trozo), SERIF, tam, color)
    return p


def vinetas(items, numerado=False, tam=10.5, color=TINTA2):
    for k, t in enumerate(items, 1):
        p = par(tam=tam, despues=3, sangria=0.6)
        p.paragraph_format.first_line_indent = Cm(-0.5)
        fuente(p.add_run(f"{k}.  " if numerado else "–  "), MONO, tam - 1.5, BRONCE)
        acciones(t, p, tam, color)


def tabla(filas, anchos, cab=None, tam=9.5):
    t = doc.add_table(rows=0, cols=len(anchos)); t.alignment = WD_TABLE_ALIGNMENT.LEFT
    t.style = doc.styles["Table Grid"]
    def fila(vals, enc=False):
        cells = t.add_row().cells
        for c, v, w in zip(cells, vals, anchos):
            c.width = Cm(w)
            p = c.paragraphs[0]; p.paragraph_format.space_after = Pt(2)
            fuente(p.add_run(str(v)), MONO if enc else SERIF, tam - (1 if enc else 0), SALVIA if enc else TINTA, enc)
            if enc:
                tcpr = c._tc.get_or_add_tcPr(); shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:fill"), ARENA); tcpr.append(shd)
    if cab: fila([x.upper() for x in cab], True)
    for f in filas: fila(f)
    # bordes finos color línea
    tblpr = t._tbl.tblPr; bd = OxmlElement("w:tblBorders")
    for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{lado}"); e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4"); e.set(qn("w:color"), LINEA); bd.append(e)
    tblpr.append(bd)
    par(despues=4)
    return t


def salto():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# ---------------------------------------------------------------- portada
p = par(antes=0, despues=0); sombra(p, BOSQUED)
fuente(p.add_run("JPR CONSULTING · DESAB S.A."), MONO, 9, "C79A5E")
p = par(antes=0, despues=0, interl=1.05); sombra(p, BOSQUED)
fuente(p.add_run(G.TITULO), DISP, 30, "F1ECE1")
p = par(antes=0, despues=0); sombra(p, BOSQUED)
fuente(p.add_run(G.SUB), SERIF, 13, "D9E5DE")
p = par(antes=0, despues=18); sombra(p, BOSQUED)
fuente(p.add_run("Presentación: /static/presentacion/etapas.html · 37 láminas · 80 a 95 minutos · noviembre de 2026"), MONO, 8.5, "C79A5E")

ceja("Cómo usar este guion", antes=6)
for t in G.USO:
    par(t, tam=11, color=TINTA2)

ceja("Teclas y botones de la presentación")
tabla(G.TECLAS, [5, 11.6], ["Tecla o botón", "Qué hace"])

ceja("Antes de empezar")
vinetas(G.PREPARACION, numerado=True)

ceja("Agenda y tiempos")
tabla(G.AGENDA, [9.6, 3.2, 3.8], ["Bloque", "Láminas", "Tiempo"])

salto()
ceja("El hilo conductor", antes=0)
titulo("Una sola historia en cuatro capítulos")
p = par(tam=11.5, color=TINTA, despues=8); sombra(p, ARENA, BRONCE)
fuente(p.add_run(G.HILO[0]), SERIF, 11.5, TINTA)
par(G.HILO[1], tam=11, color=TINTA2)
vinetas(G.CADENA)
ceja("Cuidados al hablar")
for t, d in G.CUIDADOS:
    p = par(tam=10.5, despues=5)
    fuente(p.add_run(t + ". "), SERIF, 10.5, BOSQUE, True)
    fuente(p.add_run(d), SERIF, 10.5, TINTA2)

# ---------------------------------------------------------------- láminas
etapa_actual = None
for L in G.L:
    if L["etapa"] != etapa_actual:
        etapa_actual = L["etapa"]
        salto()
        p = par(antes=0, despues=0); sombra(p, BOSQUE)
        fuente(p.add_run(etapa_actual.upper()), MONO, 9, "C79A5E")
        p = par(antes=0, despues=10, interl=1.05); sombra(p, BOSQUE)
        nombres = {"Apertura": "Apertura: el encargo y la herramienta", "Etapa 1 · ¿Qué pasó?": "Etapa 1 · ¿Qué pasó? Análisis descriptivo",
                   "Etapa 2 · ¿Por qué pasó?": "Etapa 2 · ¿Por qué pasó? Diagnóstico", "Etapa 3 · ¿Qué es probable?": "Etapa 3 · ¿Qué es muy probable que pase? Análisis predictivo",
                   "Etapa 4 · ¿Qué proponemos?": "Etapa 4 · ¿Qué proponemos? Análisis prescriptivo", "Cierre": "Cierre: las decisiones"}
        fuente(p.add_run(nombres.get(etapa_actual, etapa_actual)), DISP, 22, "F1ECE1")
    # cabecera de la lámina
    p = par(antes=14, despues=2)
    fuente(p.add_run(f"LÁMINA {L['n']}"), MONO, 9, BRONCE, True)
    fuente(p.add_run(f"   ·   {L['dur']}   ·   #{L['id']}"), MONO, 8.5, SALVIA)
    p.paragraph_format.keep_with_next = True
    tt = titulo(L["titulo"], 18, BOSQUE, 0, 4); borde_inf(tt)
    p = par(tam=10.5, despues=8); sombra(p, BOSQUEP)
    fuente(p.add_run("Qué tiene que quedar: "), SERIF, 10.5, BOSQUED, True)
    fuente(p.add_run(L["objetivo"]), SERIF, 10.5, TINTA)
    ceja("Qué decir", BOSQUE, 4)
    for d in L["decir"]:
        acciones(d, par(tam=12, despues=7, interl=1.4), 12, TINTA)
    if L["mostrar"]:
        ceja("Qué mostrar en la lámina", BOSQUE, 6)
        vinetas(L["mostrar"])
    if L["app"]:
        ceja("En la app", BOSQUE, 6)
        vinetas(L["app"], numerado=True)
    if L["puente"]:
        p = par(tam=10.5, antes=4, despues=6)
        fuente(p.add_run("Puente a la siguiente → "), MONO, 8.5, BRONCE)
        fuente(p.add_run(L["puente"]), SERIF, 11, BOSQUE, cur=True)
    if L["preguntas"]:
        ceja("Si preguntan", BRONCE, 4)
        for q, r in L["preguntas"]:
            p = par(tam=10.5, despues=1, sangria=0.3)
            fuente(p.add_run(q), SERIF, 10.5, TINTA, True)
            acciones(r, par(tam=10.5, despues=6, sangria=0.3), 10.5, TINTA2)

# ---------------------------------------------------------------- anexos
salto()
ceja("Anexo A", antes=0)
titulo("Cifras clave para tener a mano")
tabla(G.CIFRAS, [6.2, 10.4], ["Concepto", "Cifra"], tam=10)
salto()
ceja("Anexo B", antes=0)
titulo("Glosario: concepto, fórmula y cifra de DESAB")
tabla(G.GLOSARIO, [2.8, 5.4, 4.6, 3.8], ["Concepto", "Qué es", "Fórmula", "DESAB"], tam=9)
ceja("Anexo C")
titulo("Preguntas difíciles")
for q, r in G.DIFICILES:
    p = par(tam=10.5, despues=1)
    fuente(p.add_run(q), SERIF, 10.5, TINTA, True)
    acciones(r, par(tam=10.5, despues=7), 10.5, TINTA2)

# pie de página
for s in doc.sections:
    f = s.footer.paragraphs[0]
    fuente(f.add_run("JPR Consulting · Guion de la exposición a la Dirección de DESAB · uso interno"), MONO, 7.5, SALVIA)

doc.save(sys.argv[1])
print("ok", sys.argv[1], len(G.L), "láminas")
