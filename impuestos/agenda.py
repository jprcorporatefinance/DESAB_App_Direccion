"""Impuestos · agenda de vencimientos: obligaciones de DESAB con su regla, importadas de Errepar y fechadas mes a mes.

Fuentes que acepta:
  1. «Obligaciones personalizadas Errepar.xlsx» (una hoja por año: obligación · regla · norma). Se toma la hoja más nueva.
  2. Cualquier exportación con fechas (Errepar, calendario de ARCA o del Estudio) en xlsx/csv con columnas de fecha y
     descripción, o un .ics. Las fechas importadas pisan a la regla de la obligación que coincide por palabras clave.
Las reglas en texto («25 CADA MES», «JUEVES CADA SEMANA», «2° DIA HABIL MES», «20 DEL MES DE MARZO», «EL 20 CADA 3
MESES»…) se convierten en fechas. Lo que dice «Ver Vto SIRCAR» o «Ver en página API» queda «a confirmar» hasta importar
la fecha. Los días hábiles descuentan sábados, domingos y feriados (lista editable en agenda.json).
"""
from __future__ import annotations

import calendar
import datetime as dt
import io
import json
import re

import pandas as pd

import nucleo as N

ARCHIVO = N.TRABAJO / "impuestos" / "agenda.json"
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9,
         "octubre": 10, "noviembre": 11, "diciembre": 12}
DIAS = {"lunes": 0, "martes": 1, "miercoles": 2, "miércoles": 2, "jueves": 3, "viernes": 4}
FERIADOS_FIJOS = ["01-01", "03-24", "04-02", "05-01", "05-25", "06-20", "07-09", "12-08", "12-25"]


def leer() -> dict:
    try:
        return json.loads(ARCHIVO.read_text(encoding="utf-8"))
    except Exception:
        return {"obligaciones": [], "fechas": [], "feriados": [], "fuente": None}


def guardar(A: dict):
    ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
    ARCHIVO.write_text(json.dumps(N.limpio(A), ensure_ascii=False, indent=1), encoding="utf-8")


def _habil(d: dt.date, fer: set) -> bool:
    return d.weekday() < 5 and d.strftime("%m-%d") not in fer and d.isoformat() not in fer


def _nesimo_habil(y, m, n, fer):
    d, k = dt.date(y, m, 1), 0
    while True:
        if _habil(d, fer):
            k += 1
            if k == n:
                return d
        d += dt.timedelta(days=1)


def fechas_de_regla(regla: str, y: int, m: int, fer: set) -> tuple[list[dt.date], str]:
    """Fechas del mes y/m para una regla en texto. Devuelve (fechas, tipo) con tipo «regla», «anual» o «a confirmar»."""
    r = str(regla or "").strip().lower()
    ult = calendar.monthrange(y, m)[1]
    if not r or r == "nan":
        return [], "sin regla"
    if r.startswith("ver ") or "verificar" in r or "ver si" in r:
        return [], "a confirmar"
    for nom, wd in DIAS.items():
        if nom in r and "semana" in r:
            return [dt.date(y, m, d) for d in range(1, ult + 1) if dt.date(y, m, d).weekday() == wd], "regla"
    mm = re.search(r"(\d+)\s*°?\s*d[ií]a\s+h[aá]bil", r)
    if mm:
        return [_nesimo_habil(y, m, int(mm.group(1)), fer)], "regla"
    if "ultimo dia" in r or "último día" in r or "ultimo día" in r:
        d = dt.date(y, m, ult)
        if "habil" in r or "hábil" in r:
            while not _habil(d, fer):
                d -= dt.timedelta(days=1)
        return [d], "regla"
    mm = re.search(r"(\d{1,2})\s+(?:del?\s+mes\s+de\s+|de\s+)?(" + "|".join(MESES) + r")", r)
    if mm and "cada" not in r:
        return ([dt.date(y, m, min(int(mm.group(1)), ult))] if MESES[mm.group(2)] == m else []), "anual"
    mm = re.search(r"cada\s+(\d+)\s+meses", r)
    if mm:
        dia = int((re.search(r"(\d{1,2})", r) or [0, 20])[1])
        return ([dt.date(y, m, min(dia, ult))] if m % int(mm.group(1)) == 0 else []), "regla"
    mm = re.search(r"(\d{1,2})\s*(?:de\s+)?cada\s+mes|^el\s+(\d{1,2})|(\d{1,2})\s+de\s+cada", r)
    if mm:
        dia = int(next(g for g in mm.groups() if g))
        return [dt.date(y, m, min(dia, ult))], "regla"
    if any(x in r for x in MESES) and not re.search(r"\d", r):
        return ([dt.date(y, m, 15 if "mediados" in r else 1)] if any(MESES[x] == m for x in MESES if x in r) else []), "anual"
    return [], "a confirmar"


def importar_errepar(contenido: bytes, nombre: str) -> dict:
    """Obligaciones personalizadas de Errepar (hoja por año) o una exportación con fechas."""
    A = leer()
    if nombre.lower().endswith(".ics"):
        A["fechas"] = _ics(contenido.decode("utf-8", errors="ignore")) + [f for f in A["fechas"] if f.get("fuente") != nombre]
        for f in A["fechas"]:
            f.setdefault("fuente", nombre)
        guardar(A)
        return {"fechas": len(A["fechas"])}
    hojas = pd.read_excel(io.BytesIO(contenido), sheet_name=None, header=None) if not nombre.lower().endswith(".csv") else \
        {"csv": pd.read_csv(io.BytesIO(contenido), sep=None, engine="python", header=None, dtype=str, encoding="latin-1")}
    anios = sorted([s for s in hojas if re.fullmatch(r"20\d\d", str(s).strip())])
    if anios:
        h = hojas[anios[-1]].dropna(how="all")
        obl = []
        for r in h.itertuples(index=False):
            vals = list(r) + [None] * 4
            nom = str(vals[1] or "").strip()
            if not nom or nom == "nan":
                continue
            regla, norma = vals[2], vals[3]
            if isinstance(regla, (dt.datetime, pd.Timestamp)):
                regla = f"{regla.day} de {list(MESES)[regla.month - 1]}"
            nom = re.sub(r"\s+semana\s+\d+.*$", "", nom, flags=re.I)
            nom = re.sub(r"\s+20\d\d\b", "", nom).strip()
            if any(o["obligacion"] == nom for o in obl):
                continue
            obl.append({"obligacion": nom, "regla": "" if str(regla) == "nan" else str(regla), "norma": "" if str(norma) == "nan" else str(norma)})
        A["obligaciones"], A["fuente"] = obl, f"{nombre} (hoja {anios[-1]})"
        A["importado"] = dt.datetime.now().isoformat(timespec="seconds")
        guardar(A)
        return {"obligaciones": len(obl), "hoja": anios[-1]}
    # exportación con fechas: busca una columna de fecha y una de texto
    nuevas = []
    for s, h in hojas.items():
        h = h.dropna(how="all")
        if h.empty:
            continue
        cf = max(range(h.shape[1]), key=lambda c: pd.to_datetime(h.iloc[:, c], errors="coerce", dayfirst=True).notna().sum())
        ct = max((c for c in range(h.shape[1]) if c != cf), key=lambda c: h.iloc[:, c].astype(str).str.len().mean(), default=None)
        if ct is None:
            continue
        for _, r in h.iterrows():
            f = pd.to_datetime(r.iloc[cf], errors="coerce", dayfirst=True)
            if pd.notna(f) and str(r.iloc[ct]).strip() not in ("", "nan"):
                nuevas.append({"fecha": f.date().isoformat(), "obligacion": str(r.iloc[ct]).strip(), "fuente": nombre})
    A["fechas"] = [f for f in A["fechas"] if f.get("fuente") != nombre] + nuevas
    guardar(A)
    return {"fechas": len(nuevas)}


def _ics(texto: str) -> list[dict]:
    out, ev = [], {}
    for l in texto.splitlines():
        if l.startswith("BEGIN:VEVENT"):
            ev = {}
        elif l.startswith("DTSTART"):
            v = l.split(":")[-1].strip()[:8]
            ev["fecha"] = f"{v[:4]}-{v[4:6]}-{v[6:8]}"
        elif l.startswith("SUMMARY"):
            ev["obligacion"] = l.split(":", 1)[-1].strip()
        elif l.startswith("END:VEVENT") and ev.get("fecha"):
            out.append(ev)
    return out


def _palabras(s: str) -> set:
    return {w for w in re.findall(r"[a-záéíóúñ0-9]{4,}", s.lower()) if w not in {"cada", "semana", "anual", "ag", "para"}}


def mes(y: int, m: int) -> list[dict]:
    A = leer()
    fer = set(FERIADOS_FIJOS) | set(A.get("feriados") or [])
    fechadas = [f for f in A.get("fechas", []) if f["fecha"][:7] == f"{y}-{m:02d}"]
    out = []
    for o in A.get("obligaciones", []):
        fs, tipo = fechas_de_regla(o["regla"], y, m, fer)
        if not fs and tipo == "a confirmar" and re.search(r"\d+\s+cada\s+mes", str(o.get("norma", "")), re.I):
            fs, tipo = fechas_de_regla(o["norma"], y, m, fer)
        p = _palabras(o["obligacion"])
        imp = [f for f in fechadas if len(p & _palabras(f["obligacion"])) >= 2]
        if imp:
            fs, tipo = [dt.date.fromisoformat(f["fecha"]) for f in imp], "importada"
        if fs:
            out += [{"fecha": d.isoformat(), "obligacion": o["obligacion"], "regla": o["regla"], "norma": o["norma"], "origen": tipo} for d in fs]
        elif tipo == "a confirmar":
            out.append({"fecha": None, "obligacion": o["obligacion"], "regla": o["regla"], "norma": o["norma"], "origen": "a confirmar"})
    usadas = {(x["fecha"], x["obligacion"]) for x in out}
    for f in fechadas:
        if not any(len(_palabras(f["obligacion"]) & _palabras(o["obligacion"])) >= 2 for o in A.get("obligaciones", [])):
            out.append({"fecha": f["fecha"], "obligacion": f["obligacion"], "regla": "", "norma": "", "origen": "importada"})
    return sorted(out, key=lambda x: (x["fecha"] or "9999", x["obligacion"]))
