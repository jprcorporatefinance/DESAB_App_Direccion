"""
Informe Nosis en PDF -> datos del cliente, sin API
==================================================
Lee el texto de un informe comercial Nosis (el que extrae pdf.js en el navegador o pypdf acá) y
saca los datos que usa la calificación de la app: score, situación en la Central de Deudores del
BCRA, cheques rechazados, juicios, concursos, inhibiciones, deuda bancaria y actividad.

La lectura es por reglas de texto: no llama a ninguna API. Cada dato vuelve con la frase de la que
salió (`_origen`) y la lista de lo que no se encontró (`_faltan`), porque el formato del informe
cambia según el producto de Nosis; por eso la app muestra un formulario para revisar antes de
guardar. Calibrar las reglas con el primer informe real (ver `prueba_nosis.py`).

Uso por consola (por ejemplo, cuando el PDF llega por el chat):
    python nosis.py informe.pdf                      # muestra lo que leyó
    python nosis.py informe.pdf --cliente 3000144 --guardar
El texto se saca con pypdf (pip install pypdf). Guardar escribe en el mismo SQLite de la app
(colección "nosis"), copia el PDF a <DESAB_DIR_TRABAJO>/nosis_pdf/ y actualiza nosis_scores.csv,
que lee el simulador de precios con scoring.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
import pathlib
import re
import sqlite3
import sys
import unicodedata

CAMPOS = [  # (clave, etiqueta para el formulario, tipo)
    ("razon_social", "Razón social", "texto"),
    ("cuit", "CUIT", "texto"),
    ("fecha_informe", "Fecha del informe", "fecha"),
    ("score_nosis", "Score Nosis (1–999)", "entero"),
    ("situacion_bcra_actual", "Situación BCRA actual (1–6)", "entero"),
    ("situacion_bcra_peor_12m", "Peor situación BCRA, 12 meses (1–6)", "entero"),
    ("entidades_bancarias", "Entidades con deuda", "entero"),
    ("deuda_bancaria_total", "Deuda en el sistema financiero (como figura)", "texto"),
    ("deuda_bancaria_ars", "Deuda en el sistema financiero, en pesos", "numero"),
    ("cheques_rechazados_12m", "Cheques rechazados, 12 meses", "entero"),
    ("cheques_sin_fondo_12m", "Cheques rechazados sin fondos, 12 meses", "entero"),
    ("cheques_sin_fondo_impagos", "Cheques sin fondos todavía impagos", "entero"),
    ("monto_cheques_rechazados", "Monto de cheques rechazados (como figura)", "texto"),
    ("juicios", "Juicios", "entero"),
    ("concursos_quiebras", "Concurso o quiebra", "bool"),
    ("embargos_inhibiciones", "Embargos o inhibiciones", "entero"),
    ("actividad", "Actividad", "texto"),
]
CLAVES = [c[0] for c in CAMPOS]


# ------------------------------------------------------------------ texto
def _c1(ch: str) -> str:
    b = "".join(c for c in unicodedata.normalize("NFD", ch.lower()) if unicodedata.category(c) != "Mn")
    return b if len(b) == 1 else (ch if len(ch.lower()) != 1 else ch.lower())


def _plano(s: str) -> str:
    """Minúsculas y sin acentos, para buscar. Carácter por carácter: los índices coinciden con el original."""
    return "".join(_c1(ch) for ch in s)


def texto_pdf(ruta_o_bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as e:  # pragma: no cover
        raise SystemExit("Falta pypdf: pip install pypdf") from e
    import io
    src = io.BytesIO(ruta_o_bytes) if isinstance(ruta_o_bytes, (bytes, bytearray)) else str(ruta_o_bytes)
    r = PdfReader(src)
    return "\n".join(f"--- página {i + 1} ---\n" + (p.extract_text() or "") for i, p in enumerate(r.pages[:30]))


def _num_ar(s: str) -> float | None:
    """'1.234.567,89' o '1234567.89' o '1,234,567' -> float."""
    s = s.strip().replace(" ", "")
    if not re.search(r"\d", s):
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".") if re.search(r",\d{1,2}$", s) else s.replace(",", "")
    elif s.count(".") > 1 or re.search(r"\.\d{3}$", s):
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


def _fecha(s: str) -> str | None:
    m = re.search(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})", s)
    if not m:
        return None
    d, mth, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    y += 2000 if y < 100 else 0
    try:
        return dt.date(y, mth, d).isoformat()
    except ValueError:
        return None


NADA = r"(?:no\s+registra|no\s+posee|no\s+se\s+registran?|no\s+presenta|sin\s+registros?|sin\s+datos|no\s+existen|no\s+hay|no\s+informa|0\s+registros)"


# ------------------------------------------------------------------ extracción
def extraer(texto: str) -> dict:
    T = re.sub(r"[ \t ]+", " ", texto or "")
    P = _plano(T)
    out: dict = {k: None for k in CLAVES}
    origen: dict = {}

    def poner(clave, valor, m):
        if valor is None or out.get(clave) is not None:
            return
        out[clave] = valor
        a, b = max(0, m.start() - 20), min(len(T), m.end() + 20)
        origen[clave] = " ".join(T[a:b].split())

    def buscar(pat, flags=0):
        return re.search(pat, P, flags)

    # CUIT y razón social
    m = re.search(r"\b(20|23|24|27|30|33|34)-?(\d{8})-?(\d)\b", T)
    if m:
        poner("cuit", f"{m.group(1)}-{m.group(2)}-{m.group(3)}", m)
    m = buscar(r"(?:razon social|denominacion|nombre(?: y apellido)?|titular)\s*[:\-]\s*([^\n|]{3,80}?)(?=\s{2,}|\s+(?:cuit|cuil|domicilio|actividad|fecha)\b|\n|$)")
    if m:
        poner("razon_social", T[m.start(1):m.end(1)].strip(" ,;-"), m)

    # Fecha del informe: la rotulada; si no, la primera fecha del documento
    m = buscar(r"(?:fecha(?: del informe| de emision| de consulta| de impresion)?|emitido el|consultado el)\s*[:\-]?\s*(\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4})")
    if not m:
        m = re.search(r"(\d{1,2}[/\-.]\d{1,2}[/\-.]\d{4})", P)
    if m:
        poner("fecha_informe", _fecha(m.group(1)), m)

    # Score Nosis
    m = buscar(r"score(?:\s+nosis)?(?:\s+de\s+riesgo)?\s*[:\-]?\s*(\d{1,3})\b(?!\s*%)")
    if m and 1 <= int(m.group(1)) <= 999:
        poner("score_nosis", int(m.group(1)), m)

    # Central de Deudores del BCRA
    m = buscar(r"peor\s+situaci[oó]n(?:\s*\([^)]*\))?[^0-9]{0,50}?\b([1-6])\b(?!\s*meses)")
    if m:
        poner("situacion_bcra_peor_12m", int(m.group(1)), m)
    m = buscar(r"situaci[oó]n(?:\s+(?:actual|bcra|en\s+el\s+sistema(?:\s+financiero)?|crediticia))+\s*[:\-]?\s*(?:\(?\s*)?([1-6])\b")
    if m:
        poner("situacion_bcra_actual", int(m.group(1)), m)
    if out["situacion_bcra_actual"] is None or out["situacion_bcra_peor_12m"] is None:
        # tabla mensual: "Situación 1 1 1 2 1 ..." -> actual = primera, peor = máxima
        m = buscar(r"situaci[oó]n\s*[:\-]?\s*((?:[1-6]\s+){3,23}[1-6])\b")
        if m:
            sits = [int(x) for x in m.group(1).split()]
            poner("situacion_bcra_actual", sits[0], m)
            poner("situacion_bcra_peor_12m", max(sits[:12]), m)
    m = buscar(r"(?:central de deudores|sistema financiero|deudas? bancarias?)[^.]{0,40}?" + NADA)
    if m and out["situacion_bcra_actual"] is None:
        poner("situacion_bcra_actual", 1, m)
        poner("situacion_bcra_peor_12m", 1, m)
        poner("entidades_bancarias", 0, m)
        poner("deuda_bancaria_ars", 0.0, m)
    m = buscar(r"(\d{1,3})\s+entidad(?:es)?(?:\s+financieras?)?") or buscar(r"(?:cantidad de )?entidades?\s*[:\-]\s*(\d{1,3})\b")
    if m:
        poner("entidades_bancarias", int(m.group(1)), m)
    m = buscar(r"(?:deuda|total adeudado|monto adeudado|endeudamiento)(?:\s+total)?(?:\s+en\s+el\s+sistema(?:\s+financiero)?)?(?:\s*\((en\s+miles[^)]*)\))?\s*[:\-]?\s*(u\$s|usd|\$)?\s*([\d][\d.,]*)")
    if m:
        bruto = T[m.start():m.end()].split(":")[-1].strip()
        v = _num_ar(m.group(3))
        miles = bool(m.group(1)) or bool(re.search(r"en\s+miles", P[max(0, m.start() - 120):m.end() + 40]))
        if v is not None:
            poner("deuda_bancaria_total", bruto + (" (en miles)" if miles else ""), m)
            if (m.group(2) or "$").startswith("$"):
                poner("deuda_bancaria_ars", v * (1000 if miles else 1), m)

    # Cheques rechazados
    m = buscar(r"cheques?\s+rechazados?[^.]{0,40}?" + NADA) or buscar(NADA + r"[^.]{0,30}cheques?\s+rechazados?")
    if m:
        for k in ("cheques_rechazados_12m", "cheques_sin_fondo_12m", "cheques_sin_fondo_impagos"):
            poner(k, 0, m)
    m = (buscar(r"cheques?\s+rechazados?(?:\s*\([^)]*\))?(?:\s+(?:en\s+)?(?:los\s+)?ultimos\s+\d+\s+meses)?\s*[:\-]\s*(\d{1,4})\b")
         or buscar(r"cheques?\s+rechazados?[^0-9]{0,60}?(\d{1,4})\b(?!\s*meses)"))
    if m:
        poner("cheques_rechazados_12m", int(m.group(1)), m)
    m = buscar(r"sin\s+fondos?[^0-9]{0,40}?(\d{1,4})\b")
    if m:
        poner("cheques_sin_fondo_12m", int(m.group(1)), m)
    m = buscar(r"(?:impagos?|no\s+pagados?|pendientes?\s+de\s+pago|sin\s+cancelar)[^0-9]{0,30}?(\d{1,4})\b")
    if m:
        poner("cheques_sin_fondo_impagos", int(m.group(1)), m)
    m = buscar(r"(?:monto|importe)\s+(?:total\s+)?(?:de\s+)?(?:los\s+)?cheques?\s+rechazados?\s*[:\-]?\s*((?:u\$s|usd|\$)\s*[\d][\d.,]*)")
    if m:
        poner("monto_cheques_rechazados", T[m.start(1):m.end(1)], m)

    # Juicios, concursos, embargos e inhibiciones
    m = buscar(r"juicios?[^.]{0,30}?" + NADA) or buscar(NADA + r"[^.]{0,20}juicios?")
    if m:
        poner("juicios", 0, m)
    m = buscar(r"juicios?(?:\s+(?:como\s+demandado|en\s+tramite|vigentes?))?\s*[:\-]?\s*(\d{1,3})\b") or buscar(r"(\d{1,3})\s+juicios?")
    if m:
        poner("juicios", int(m.group(1)), m)
    m = buscar(r"(?:concursos?|quiebras?)[^.]{0,30}?" + NADA) or buscar(NADA + r"[^.]{0,30}(?:concursos?|quiebras?)")
    if m:
        poner("concursos_quiebras", False, m)
    m = buscar(r"(?:concurso\s+preventivo|quiebra|pedido\s+de\s+quiebra)(?![^.]{0,30}" + NADA + r")\s*[:\-]?\s*(si|vigente|abierto|decretad[ao]|en\s+tramite|\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4})")
    if m:
        poner("concursos_quiebras", True, m)
    m = buscar(r"(?:embargos?|inhibiciones?)[^.]{0,30}?" + NADA)
    if m:
        poner("embargos_inhibiciones", 0, m)
    m = buscar(r"(?:embargos?|inhibiciones?)\s*[:\-]?\s*(\d{1,3})\b")
    if m:
        poner("embargos_inhibiciones", int(m.group(1)), m)

    # Actividad
    m = buscar(r"actividad(?:\s+principal)?(?:\s+\(?afip\)?)?\s*[:\-]\s*([^\n]{4,90}?)(?=\s{2,}|\s+(?:fecha|inicio|domicilio|cuit|empleados)\b|\n|$)")
    if m:
        poner("actividad", T[m.start(1):m.end(1)].strip(" .,-"), m)

    out["_origen"] = origen
    out["_faltan"] = [k for k in CLAVES if out[k] is None]
    out["_alertas"] = alertas(out)
    out["fuente"] = "lectura automática del PDF (sin API)"
    return out


def alertas(n: dict) -> list[str]:
    a = []
    sp, sa = n.get("situacion_bcra_peor_12m"), n.get("situacion_bcra_actual")
    if sp and sp >= 3:
        a.append(f"Peor situación BCRA de 12 meses: {sp} (con problemas o peor).")
    elif sp == 2:
        a.append("Situación BCRA 2 en los últimos 12 meses (seguimiento especial).")
    if sa and sp and sa < sp:
        a.append(f"Hoy está en situación {sa}: se normalizó después de estar en {sp}.")
    if n.get("cheques_sin_fondo_impagos"):
        a.append(f"{n['cheques_sin_fondo_impagos']} cheque(s) sin fondos todavía impagos.")
    elif n.get("cheques_sin_fondo_12m"):
        a.append(f"{n['cheques_sin_fondo_12m']} cheque(s) rechazados sin fondos en 12 meses.")
    if n.get("concursos_quiebras"):
        a.append("Registra concurso preventivo o quiebra.")
    if n.get("juicios"):
        a.append(f"{n['juicios']} juicio(s).")
    if n.get("embargos_inhibiciones"):
        a.append(f"{n['embargos_inhibiciones']} embargo(s) o inhibición(es).")
    if n.get("score_nosis") and n["score_nosis"] < 400:
        a.append(f"Score Nosis bajo: {n['score_nosis']}.")
    f = n.get("fecha_informe")
    if f:
        try:
            dias = (dt.date.today() - dt.date.fromisoformat(f)).days
            if dias > 90:
                a.append(f"El informe tiene {dias} días: conviene pedir uno nuevo antes de decidir crédito.")
        except ValueError:
            pass
    return a


# ------------------------------------------------------------------ guardar (mismo SQLite que la app)
def dir_trabajo() -> pathlib.Path:
    v = os.environ.get("DESAB_DIR_TRABAJO")
    if not v:
        try:
            cfg = json.loads((pathlib.Path(os.environ.get("APPDATA", "")) / "Claude" / "claude_desktop_config.json").read_text(encoding="utf-8"))
            v = cfg.get("mcpServers", {}).get("desab-clarion", {}).get("env", {}).get("DESAB_DIR_TRABAJO")
        except Exception:
            v = None
    d = pathlib.Path(v or pathlib.Path.home() / "DESAB_extracciones")
    d.mkdir(parents=True, exist_ok=True)
    return d


def guardar_pdf(dirt: pathlib.Path, cliente: str, pdf: bytes, fecha: str | None) -> pathlib.Path:
    d = dirt / "nosis_pdf"
    d.mkdir(exist_ok=True)
    f = d / f"{re.sub(r'[^0-9A-Za-z]', '', str(cliente))}_{fecha or dt.date.today().isoformat()}.pdf"
    f.write_bytes(pdf)
    return f


def actualizar_csv(dirt: pathlib.Path, cliente: str, n: dict) -> pathlib.Path:
    """nosis_scores.csv para el simulador de precios con scoring (una fila por cliente, la última carga)."""
    f = dirt / "nosis_scores.csv"
    filas = {}
    if f.exists():
        with open(f, encoding="utf-8-sig", newline="") as h:
            for r in csv.DictReader(h, delimiter=";"):
                filas[r["id_cliente"]] = r
    filas[str(cliente)] = {"id_cliente": str(cliente), "cuit": n.get("cuit") or "", "score": n.get("score_nosis") or "",
                           "situacion_bcra": n.get("situacion_bcra_peor_12m") or "", "cheques_rechazados": n.get("cheques_rechazados_12m") if n.get("cheques_rechazados_12m") is not None else "",
                           "fecha": n.get("fecha_informe") or ""}
    with open(f, "w", encoding="utf-8-sig", newline="") as h:
        w = csv.DictWriter(h, fieldnames=["id_cliente", "cuit", "score", "situacion_bcra", "cheques_rechazados", "fecha"], delimiter=";")
        w.writeheader()
        w.writerows(filas.values())
    return f


def guardar(dirt: pathlib.Path, cliente: str, n: dict) -> None:
    """Escribe en la colección 'nosis' del SQLite de la app (misma tabla docs que usa servidor.py)."""
    c = sqlite3.connect(dirt / "app_clientes.sqlite")
    c.execute("CREATE TABLE IF NOT EXISTS docs(col TEXT, id TEXT, data TEXT, t TEXT, PRIMARY KEY(col,id))")
    c.execute("INSERT OR REPLACE INTO docs VALUES(?,?,?,?)", ("nosis", str(cliente), json.dumps(n, ensure_ascii=False), dt.datetime.now().isoformat()))
    c.commit()
    c.close()
    actualizar_csv(dirt, cliente, n)


def _tipar(v, tipo):
    """El formulario manda texto: lo vuelve al tipo del campo; vacío -> None."""
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if tipo == "entero":
        x = _num_ar(str(v))
        return int(round(x)) if x is not None else None
    if tipo == "numero":
        return v if isinstance(v, (int, float)) else _num_ar(str(v))
    if tipo == "bool":
        return v if isinstance(v, bool) else str(v).strip().lower() in ("si", "sí", "true", "1", "s")
    if tipo == "fecha":
        return v if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v)) else _fecha(str(v))
    return str(v).strip()


def limpiar(n: dict) -> dict:
    """Lo que se guarda: los campos del formulario con su tipo, las alertas recalculadas y la marca de carga."""
    o = {k: _tipar(n.get(k), t) for k, _, t in CAMPOS}
    o["alertas"] = alertas(o)
    o["fuente"] = n.get("fuente") or "lectura automática del PDF (sin API)"
    o["revisado"] = bool(n.get("revisado"))
    o["archivo"] = n.get("archivo")
    o["cargado"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    return o


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Lee un informe Nosis en PDF (sin API) y opcionalmente lo carga en la app de clientes.")
    ap.add_argument("pdf")
    ap.add_argument("--cliente", help="número de cliente de DESAB")
    ap.add_argument("--guardar", action="store_true", help="guardar en la app (requiere --cliente)")
    ap.add_argument("--texto", action="store_true", help="mostrar el texto extraído")
    a = ap.parse_args()
    raw = pathlib.Path(a.pdf).read_bytes()
    txt = texto_pdf(raw)
    if a.texto:
        print(txt)
    d = extraer(txt)
    print(json.dumps({k: d[k] for k in CLAVES}, ensure_ascii=False, indent=1))
    print("\nNo encontrados:", ", ".join(d["_faltan"]) or "ninguno")
    print("Alertas:", *d["_alertas"] or ["ninguna"], sep="\n  · ")
    if a.guardar:
        if not a.cliente:
            sys.exit("Para guardar hace falta --cliente")
        dirt = dir_trabajo()
        n = limpiar(d)
        n["archivo"] = guardar_pdf(dirt, a.cliente, raw, n.get("fecha_informe")).name
        guardar(dirt, a.cliente, n)
        print(f"\nGuardado para el cliente {a.cliente} en {dirt / 'app_clientes.sqlite'} y nosis_scores.csv")
