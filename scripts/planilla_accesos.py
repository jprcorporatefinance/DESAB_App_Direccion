r"""Planilla de accesos para la Dirección: personas del organigrama con su perfil sugerido, la matriz de perfiles y el
resumen de cada sección (tomado de GUIA_DE_ACCESOS.md).

  cd C:\Users\j_p_r\jpr\DESAB_plataforma
  python scripts\planilla_accesos.py            ->  dist\accesos_desab.xlsx

Tiene nombres y puestos: no va a git (dist/ está ignorado) y se manda sólo a la Dirección.
"""
from __future__ import annotations

import pathlib
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
import acceso as A  # noqa: E402
import organizacion as O  # noqa: E402

SALIDA = RAIZ / "dist" / "accesos_desab.xlsx"
CAB = Font(bold=True, color="FFFFFF")
FONDO = PatternFill("solid", fgColor="1F3A5F")
EDITABLE = PatternFill("solid", fgColor="FFF7D6")
COLOR = {"C": "C6EFCE", "L": "DDEBF7", "-": "F2F2F2"}


def secciones() -> list[list[str]]:
    """Filas de la tabla «Qué hace cada sección» de la guía."""
    txt = (RAIZ / "GUIA_DE_ACCESOS.md").read_text(encoding="utf-8")
    bloque = txt.split("## 2.")[1].split("## 3.")[0]
    filas = [l.strip().strip("|").split("|") for l in bloque.splitlines() if l.startswith("| **")]
    return [[c.strip().replace("**", "") for c in f] for f in filas]


def cabecera(ws, cols, anchos):
    ws.append(cols)
    for i, w in enumerate(anchos, 1):
        c = ws.cell(row=1, column=i)
        c.font, c.fill, c.alignment = CAB, FONDO, Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "B2"


def main():
    wb = Workbook()
    perfiles = A.PERFILES_BASE

    ws = wb.active
    ws.title = "Personas"
    cols = ["Nombre", "Puesto", "Área", "Reporta a", "Perfil sugerido", "Usuario sugerido", "¿Accede? (Sí/No)",
            "Perfil final (si cambia)", "Excepciones (sección: C / L / –)", "Acceso hasta", "Observaciones"]
    cabecera(ws, cols, [30, 38, 30, 28, 26, 16, 12, 16, 34, 13, 30])
    ps = [p for p in O.personas() if not p["vacante"]]
    nombre = {p["id"]: p["nombre"] for p in ps}
    usados: set = set()
    for p in sorted(ps, key=lambda x: (x["nivel"], x["departamento"], x["nombre"])):
        u = O._usuario_sugerido(p["nombre"], usados)
        usados.add(u)
        ws.append([p["nombre"], p["puesto"], p["departamento"], nombre.get(p["reporta_a"], ""),
                   f'{p["perfil"]} · {perfiles[p["perfil"]][0]}', u, "", "", "", "", ""])
    n = ws.max_row
    for r in range(2, n + 1):
        for c in range(7, 12):
            ws.cell(row=r, column=c).fill = EDITABLE
    si = DataValidation(type="list", formula1='"Sí,No"', allow_blank=True)
    pf = DataValidation(type="list", formula1='"' + ",".join(perfiles) + '"', allow_blank=True)
    ws.add_data_validation(si); ws.add_data_validation(pf)
    si.add(f"G2:G{n}"); pf.add(f"H2:H{n}")
    ws.auto_filter.ref = f"A1:K{n}"

    ws = wb.create_sheet("Perfiles")
    cabecera(ws, ["Sección"] + [f"{k}\n{v[0]}" for k, v in perfiles.items()], [46] + [12] * len(perfiles))
    ws.row_dimensions[1].height = 48
    for m, desc in A.MODULOS.items():
        ws.append([desc] + [perfiles[k][1][m] for k in perfiles])
        for i, k in enumerate(perfiles, 2):
            c = ws.cell(row=ws.max_row, column=i)
            c.fill, c.alignment = PatternFill("solid", fgColor=COLOR[c.value]), Alignment(horizontal="center")
    ws.append([])
    ws.append(["C = ve y edita · L = sólo ve · – = no ve"])

    ws = wb.create_sheet("Secciones")
    cabecera(ws, ["Sección", "Qué muestra y qué permite", "Cuidado", "Para quién"], [30, 60, 45, 45])
    for f in secciones():
        ws.append(f)
        for c in ws[ws.max_row]:
            c.alignment = Alignment(wrap_text=True, vertical="top")

    SALIDA.parent.mkdir(exist_ok=True)
    wb.save(SALIDA)
    print(f"{SALIDA} · {len(ps)} personas, {len(perfiles)} perfiles, {len(A.MODULOS)} secciones")


if __name__ == "__main__":
    main()
