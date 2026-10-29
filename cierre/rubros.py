"""Del plan de cuentas de DESAB a los rubros de los estados contables (RT 54 · presentación de la RT 8/9 que mantiene).

Cada rubro del estado de situación patrimonial dice si es monetario (no se reexpresa: su pérdida de poder adquisitivo es el
RECPAM) o no monetario (se reexpresa desde el mes de origen). El estado de resultados se arma por función: las categorías del
ERP son de comportamiento (fijo, variable, financiero), así que la función sale del área del plan de cuentas y del nombre.
El mapeo es una propuesta para revisar con el contador que firma: cada cuenta se reasigna desde la pantalla de estados
(pestaña «Mapeo de cuentas») y queda en DESAB_DIR_TRABAJO/cierre/mapeo_cuentas.json; datos/mapeo_ajustes.json es el de fábrica.
"""
from __future__ import annotations

import datetime as dt
import functools
import json
import pathlib
import re

import nucleo as N

AQUI = pathlib.Path(__file__).resolve().parent
AJUSTES = AQUI / "datos" / "mapeo_ajustes.json"           # de fábrica (viaja con el código)
MAPEO = N.TRABAJO / "cierre" / "mapeo_cuentas.json"         # el que edita el contador (queda en el servidor)
CATEGORIAS = AQUI.parents[0] / "datos" / "categoria_cuentas.json"

# rubro, sección, prefijos, monetario
ESP = [
    ("Caja y bancos", "AC", ("1.1.01",), True),
    ("Inversiones", "AC", ("1.1.02",), True),
    ("Créditos por ventas", "AC", ("1.1.03.01",), True),
    ("Otros créditos", "AC", ("1.1.03.02", "1.1.03.03", "1.1.03.04", "1.1.03.05", "1.1.05"), True),
    ("Bienes de cambio", "AC", ("1.1.04",), False),
    ("Otros créditos no corrientes", "ANC", ("1.2.06",), True),
    ("Inversiones no corrientes", "ANC", ("1.2.05",), True),
    ("Bienes de uso", "ANC", ("1.2.01", "1.2.02"), False),
    ("Activos intangibles", "ANC", ("1.2.03", "1.2.04"), False),
    ("Deudas comerciales", "PC", ("2.1.01.01",), True),
    ("Préstamos", "PC", ("2.1.01.04",), True),
    ("Remuneraciones y cargas sociales", "PC", ("2.1.01.03",), True),
    ("Cargas fiscales", "PC", ("2.1.01.02",), True),
    ("Otras deudas", "PC", ("2.1.01.05", "2.1.02"), True),
    ("Préstamos no corrientes", "PNC", ("2.2.01",), True),
    ("Otras deudas no corrientes", "PNC", ("2.2.02", "2.2.03"), True),
    ("Capital suscripto", "PN", ("3.1.01",), False),
    ("Ajuste de capital", "PN", ("3.1.04",), False),
    ("Reserva legal", "PN", ("3.2.01",), False),
    ("Otras reservas", "PN", ("3.2.02",), False),
    ("Resultados no asignados", "PN", ("3.3",), False),
]
SECCIONES = {"AC": "Activo corriente", "ANC": "Activo no corriente", "PC": "Pasivo corriente", "PNC": "Pasivo no corriente",
             "PN": "Patrimonio neto"}
ER = ["Ventas netas", "Costo de ventas", "Resultado bruto", "Gastos de comercialización", "Gastos de administración",
      "Otros ingresos y egresos", "Resultados financieros y por tenencia", "Resultado antes de impuestos",
      "Impuesto a las ganancias", "Resultado del ejercicio"]
SUB_FIN = ["Diferencias de cambio", "Intereses", "Resultado por tenencia", "RECPAM y reexpresión registrados", "Otros resultados financieros"]

_KW_AJUSTE = re.compile(r"RECPAM|R\.E\.C\.P\.A\.M|REEXP|EXPOSIC|INFLACI|A\.X\.I", re.I)
_KW_CAMBIO = re.compile(r"DIF(ERENCIA|\.)?\s*(DE\s*)?CAMBIO", re.I)
_KW_INTERES = re.compile(r"INTERES", re.I)
_KW_TENENCIA = re.compile(r"TENENCIA", re.I)
_KW_ME = re.compile(r"U\$S|USD|DOLAR|D[OÓ]LARES|MONEDA EXTRANJERA", re.I)


def _mtime(p: pathlib.Path) -> float | None:
    return p.stat().st_mtime if p.exists() else None


def firma_mapeo() -> tuple:
    return (_mtime(AJUSTES), _mtime(MAPEO))


@functools.lru_cache(maxsize=4)
def _leer(firma: tuple) -> dict:
    out = {}
    for p in (AJUSTES, MAPEO):
        try:
            out.update(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    return out


def _ajustes() -> dict:
    return _leer(firma_mapeo())


def reasignar(cta: str, esp: str | None, er: str | None, sub: str | None, quien: str) -> dict:
    """Reasigna una cuenta a un rubro (patrimoniales) o a una línea del estado de resultados; vacío vuelve a la regla."""
    if esp and esp not in {x[0] for x in ESP}:
        raise ValueError("Rubro inválido")
    if er and er not in ER:
        raise ValueError("Línea inválida")
    if sub and sub not in SUB_FIN:
        raise ValueError("Subrubro financiero inválido")
    try:
        m = json.loads(MAPEO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        m = {}
    if esp or er:
        m[cta] = {k: v for k, v in (("esp", esp), ("er", er), ("sub", sub if er == "Resultados financieros y por tenencia" else None)) if v}
        m[cta].update(por=quien, fecha=dt.datetime.now().isoformat(timespec="seconds"))
    else:
        m.pop(cta, None)
    MAPEO.parent.mkdir(parents=True, exist_ok=True)
    tmp = MAPEO.with_suffix(".tmp")
    tmp.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(MAPEO)
    N.historial(quien, "cierre", "mapeo de cuenta", f"{cta} → {esp or er or 'regla de fábrica'}{' / ' + sub if sub else ''}")
    return {"cta": cta, "manual": bool(esp or er)}


def manual(cta: str) -> dict | None:
    return _ajustes().get(cta)


def rubro_esp(cta: str) -> tuple[str, str, bool] | None:
    """(rubro, sección, monetario) de una cuenta patrimonial; las cuentas fuera del mapa van a otros créditos / otras deudas."""
    aj = _ajustes().get(cta)
    if aj and aj.get("esp"):
        r = next(x for x in ESP if x[0] == aj["esp"])
        return r[0], r[1], r[3]
    for r, sec, prefs, mon in ESP:
        if cta.startswith(prefs):
            return r, sec, mon
    if cta.startswith("1.1"):
        return "Otros créditos", "AC", True
    if cta.startswith("1.2"):
        return "Otros créditos no corrientes", "ANC", True
    if cta.startswith("2.1"):
        return "Otras deudas", "PC", True
    if cta.startswith("2.2"):
        return "Otras deudas no corrientes", "PNC", True
    if cta.startswith("3"):
        return "Resultados no asignados", "PN", False
    return None


def es_ajuste(nombre: str) -> bool:
    """Cuenta de reexpresión o RECPAM registrada por la empresa (se separa de lo nominal)."""
    return bool(_KW_AJUSTE.search(nombre or ""))


def moneda_extranjera(nombre: str) -> bool:
    return bool(_KW_ME.search(nombre or ""))


def linea_er(cta: str, nombre: str, categoria: str | None) -> tuple[str, str | None]:
    """(línea del estado de resultados, subrubro financiero o None)."""
    aj = _ajustes().get(cta)
    if aj and aj.get("er"):
        return aj["er"], aj.get("sub")
    n = nombre or ""
    if es_ajuste(n):
        return "Resultados financieros y por tenencia", "RECPAM y reexpresión registrados"
    if _KW_CAMBIO.search(n):
        return "Resultados financieros y por tenencia", "Diferencias de cambio"
    if categoria == "RF" or (_KW_INTERES.search(n) and categoria not in ("V", "CV")):
        if _KW_TENENCIA.search(n):
            return "Resultados financieros y por tenencia", "Resultado por tenencia"
        return "Resultados financieros y por tenencia", ("Intereses" if _KW_INTERES.search(n) else "Otros resultados financieros")
    if categoria == "IG" or cta.startswith("4.1.07") or "GANANCIAS" in n.upper() and "IMP" in n.upper():
        return "Impuesto a las ganancias", None
    if categoria == "V":
        return "Ventas netas", None
    if categoria == "CV":
        return "Costo de ventas", None
    if categoria == "OI":
        return "Otros ingresos y egresos", None
    if cta.startswith(("5.1.05", "5.1.06")):
        return "Gastos de administración", None
    if cta.startswith("5"):
        return "Gastos de comercialización", None
    if categoria in ("GV", "CI", "GF", "GO", "AM"):
        return "Gastos de comercialización", None
    return "Otros ingresos y egresos", None


def categorias() -> dict:
    try:
        return json.loads(CATEGORIAS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
