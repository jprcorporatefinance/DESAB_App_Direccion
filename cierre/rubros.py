"""Del plan de cuentas de DESAB a los rubros y líneas de sus estados contables según la RT 54, con los nombres y el orden que usa DESAB.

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

# Rubros y líneas con los nombres y el orden de los estados contables que firma DESAB (RT 54, primera aplicación en el EJ26).
# Mapeo cotejado contra los estados legalizados al 30/06/2024, 30/06/2025 y 30/06/2026 (ver datos/cotejo_balances.md).
# rubro, sección, prefijos de cuenta, monetario. Gana el prefijo más largo, así una cuenta puntual puede ir a otro rubro que su
# grupo (p. ej. los anticipos de honorarios a directores se exponen netos de los honorarios a pagar, dentro de proveedores).
ESP = [
    ("Caja y bancos", "AC", ("1.1.01",), True),
    ("Inversiones financieras", "AC", ("1.1.02", "1.1.03.03.005", "1.1.03.03.008", "1.2.05.00.000.003", "1.2.05.01.001"), True),
    ("Cuentas por cobrar a clientes en moneda", "AC", ("1.1.03.01",), True),
    ("Créditos impositivos", "AC", ("1.1.03.02",), True),
    ("Otras cuentas por cobrar en moneda", "AC", ("1.1.03.03", "1.1.03.04", "1.1.03.05", "1.1.05", "1.1.04.03.000.004", "1.1.04.05.002",
                                                    "1.2.05.00.000.004"), True),
    ("Bienes de cambio", "AC", ("1.1.04",), False),
    ("Otras cuentas por cobrar no corrientes", "ANC", ("1.2.06",), True),
    # valor patrimonial proporcional: medido a la fecha de cierre, no se reexpresa desde el origen (se trata como monetaria)
    ("Participaciones en subsidiarias, asociadas y negocios conjuntos", "ANC", ("1.2.05", "2.1.01.05.999.007"), True),
    ("Bienes de uso", "ANC", ("1.2.01", "1.2.02"), False),
    ("Activos intangibles", "ANC", ("1.2.03", "1.2.04"), False),
    ("Proveedores de bienes y servicios", "PC", ("2.1.01.01", "2.1.01.05.001", "2.1.01.05.002", "2.1.01.05.999.001", "2.1.01.05.999.002",
                                                 "1.1.03.03.002", "1.2.06.01.000.002"), True),
    ("Préstamos y otros pasivos financieros", "PC", ("2.1.01.04", "2.1.01.01.004.005", "2.1.01.05.999.006"), True),
    ("Deudas fiscales", "PC", ("2.1.01.02",), True),
    ("Deudas laborales y previsionales", "PC", ("2.1.01.03", "2.1.01.02.004"), True),
    ("Otras deudas", "PC", ("2.1.01.05", "2.1.02"), True),
    ("Préstamos y otros pasivos financieros no corrientes", "PNC", ("2.2.01",), True),
    ("Deudas fiscales no corrientes", "PNC", ("2.1.01.02.002.010", "2.2.04"), True),
    ("Otras deudas no corrientes", "PNC", ("2.2.02", "2.2.03"), True),
    ("Capital suscripto", "PN", ("3.1.01",), False),
    ("Ajuste de capital", "PN", ("3.1.04",), False),
    ("Reserva legal", "PN", ("3.2.01",), False),
    ("Reserva voluntaria", "PN", ("3.2.02",), False),
    ("Resultados no asignados", "PN", ("3.3",), False),
]
SECCIONES = {"AC": "Activo corriente", "ANC": "Activo no corriente", "PC": "Pasivo corriente", "PNC": "Pasivo no corriente",
             "PN": "Patrimonio neto"}
# Respuestas de DESAB (31/10/2026): P08 · impuesto a las ganancias en 5.1.06.04.000.003, diferido en 4.1.07.00.000.001 y
# anticipos en 1.1.03.02.002.004. P27 · el rubro 110405 con saldo acreedor es la regularizadora de la siembra conjunta, que
# se ajusta contra la inversión: por eso los convenios van a otras cuentas por cobrar. P23 · el costo de combustibles
# (510910) incluye bonificaciones de plan y ajustes de fin de campaña. P54 · el inventario final del balance lo fija la
# Dirección en cada cierre: la diferencia de costo de venta entre el balance y los libros es un ajuste de cierre.
# capital según el estatuto (acciones clase A y B suscriptas e integradas): el ERP lo lleva junto con el ajuste de capital
CAPITAL_SUSCRIPTO = 397_000.0

# estado de resultados por función, como lo presenta DESAB
V = "Ventas netas de bienes y servicios"
CV = "Costo de bienes vendidos y servicios prestados"
CYO = "Comisiones por operaciones de cuenta y orden"
RBV = "Resultado bruto de ventas y servicios"
ORV = "Otros resultados por ventas de bienes y servicios"
GB = "Ganancia bruta"
GC, GA, GL = "Gastos de comercialización", "Gastos de administración", "Gastos de logística"
PS = "Resultado por participaciones en subsidiarias, asociadas y negocios conjuntos"
RFT = "Resultados financieros y por tenencia (incluido el RECPAM)"
OIE = "Otros ingresos y egresos"
RAI = "Resultado antes de impuestos"
IG = "Impuesto a las ganancias"
RN = "Resultado del ejercicio"
ER = [V, CV, CYO, RBV, ORV, GB, GC, GA, GL, PS, RFT, OIE, RAI, IG, RN]
SUBTOTALES = (RBV, GB, RAI, RN)
GASTOS = (GC, GA, GL)
SUB_FIN = ["Diferencias de cambio", "Intereses", "Resultado por tenencia", "RECPAM y reexpresión registrados", "Otros resultados financieros"]

# línea del estado de resultados por prefijo del plan de DESAB (gana el más largo); lo que no está acá sigue las reglas por
# categoría y nombre de linea_er. Los ingresos de la sección 4.1.05 (recuperos de fletes, servicios de gestión, MKT) se
# exponen netos dentro del gasto que recuperan, como en el anexo de gastos de los balances.
ER_PREFIJOS = {
    "4.1.01.01": V, "4.1.02": V,
    "5.1.01.01": CV, "5.1.01.04": CV, "5.1.01.12": CV, "5.1.02.01": CV, "5.1.09.10": CV,
    "4.1.01.02": CYO, "5.1.01.02": CYO, "5.1.01.03": CYO,
    "4.1.06.01": ORV, "4.1.01.05": ORV, "4.1.01.06": ORV, "4.1.01.08": ORV, "4.1.01.09": ORV, "4.1.01.11": ORV, "4.1.01.12": ORV,
    "4.1.01.13": ORV, "4.1.03": ORV,
    "4.1.01.08.005": OIE, "4.1.06.03": OIE, "4.1.06.04": OIE,
    "4.1.01.10.009": PS, "4.1.01.10.009.001": RFT,   # el rendimiento del fondo de riesgo SGR es financiero, no una participación
    "4.1.01.04": RFT, "4.1.01.10": RFT, "4.1.05.03": RFT, "4.1.06.02": RFT, "5.1.02.02": RFT, "5.1.06.03": RFT,
    "5.1.06.04.000.003": IG,
    # función de los gastos
    "5.1.01.06": GC, "5.1.01.09": GC, "5.1.01.10": GC, "5.1.01.11": GC, "5.1.01.15": GC, "5.1.01.18": GC, "4.1.05.04": GC,
    "5.1.04.02": GC, "5.1.04.03": GC, "5.1.05.00.002": GC, "5.1.05.00.008": GC, "5.1.05.00.014": GC, "5.1.06.02": GC,
    "5.1.06.04": GC, "5.1.07": GC, "5.1.09.02": GC, "5.1.09.04": GC,
    "5.1.04.01": GA, "5.1.04.04": GA, "5.1.05.00": GA, "5.1.06": GA, "5.1.01.17": GA, "5.1.01.19": GA, "5.1.09.01": GA,
    "5.1.01.08": GL, "5.1.08": GL, "5.1.09.03": GL, "5.1.05.00.004": GL, "5.1.05.00.010": GL, "5.1.05.00.011": GL,
    "4.1.05.01": GL, "4.1.05.02": GL, "4.1.08": GL,
}

# nombres de versiones anteriores del módulo (mapeos y ajustes ya guardados siguen valiendo)
ANTERIORES = {"Inversiones": "Inversiones financieras", "Créditos por ventas": "Cuentas por cobrar a clientes en moneda",
              "Otros créditos": "Otras cuentas por cobrar en moneda", "Otros créditos no corrientes": "Otras cuentas por cobrar no corrientes",
              "Inversiones no corrientes": "Participaciones en subsidiarias, asociadas y negocios conjuntos",
              "Deudas comerciales": "Proveedores de bienes y servicios", "Préstamos": "Préstamos y otros pasivos financieros",
              "Remuneraciones y cargas sociales": "Deudas laborales y previsionales", "Cargas fiscales": "Deudas fiscales",
              "Préstamos no corrientes": "Préstamos y otros pasivos financieros no corrientes", "Otras reservas": "Reserva voluntaria",
              "Ventas netas": V, "Costo de ventas": CV, "Resultado bruto": RBV, "Resultados financieros y por tenencia": RFT}


def actual(nombre: str | None) -> str | None:
    """Nombre vigente de un rubro o línea (traduce los de versiones anteriores)."""
    return ANTERIORES.get(nombre, nombre) if nombre else nombre


def _prefijo(cta: str, tabla) -> str | None:
    best = None
    for p in tabla:
        if cta.startswith(p) and (best is None or len(p) > len(best)):
            best = p
    return best


_ESP_PREF = {p: r for r in ESP for p in r[2]}


def totalizar(L: dict) -> dict:
    """Subtotales del estado de resultados (las líneas de detalle con signo: ingresos +, egresos −)."""
    for k in ER:
        L.setdefault(k, 0.0)
    L[RBV] = L[V] + L[CV] + L[CYO]
    L[GB] = L[RBV] + L[ORV]
    L[RAI] = L[GB] + L[GC] + L[GA] + L[GL] + L[PS] + L[RFT] + L[OIE]
    L[RN] = L[RAI] + L[IG]
    return L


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
    for v in out.values():
        if isinstance(v, dict):
            for k in ("esp", "er"):
                if v.get(k):
                    v[k] = actual(v[k])
    return out


def _ajustes() -> dict:
    return _leer(firma_mapeo())


def reasignar(cta: str, esp: str | None, er: str | None, sub: str | None, quien: str) -> dict:
    """Reasigna una cuenta a un rubro (patrimoniales) o a una línea del estado de resultados; vacío vuelve a la regla."""
    esp, er = actual(esp), actual(er)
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
        m[cta] = {k: v for k, v in (("esp", esp), ("er", er), ("sub", sub if er == RFT else None)) if v}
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
        r = next((x for x in ESP if x[0] == aj["esp"]), None)
        if r:
            return r[0], r[1], r[3]
    p = _prefijo(cta, _ESP_PREF)
    if p:
        r = _ESP_PREF[p]
        return r[0], r[1], r[3]
    if cta.startswith("1.1"):
        return "Otras cuentas por cobrar en moneda", "AC", True
    if cta.startswith("1.2"):
        return "Otras cuentas por cobrar no corrientes", "ANC", True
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


def _sub_fin(n: str) -> str:
    if es_ajuste(n):
        return "RECPAM y reexpresión registrados"
    if _KW_CAMBIO.search(n):
        return "Diferencias de cambio"
    if _KW_TENENCIA.search(n):
        return "Resultado por tenencia"
    if _KW_INTERES.search(n):
        return "Intereses"
    return "Otros resultados financieros"


def linea_er(cta: str, nombre: str, categoria: str | None) -> tuple[str, str | None]:
    """(línea del estado de resultados, subrubro financiero o None): reasignación manual, cuentas de reexpresión, plan de
    DESAB por prefijo y, para cuentas nuevas fuera del plan conocido, la categoría del ERP y el nombre."""
    aj = _ajustes().get(cta)
    if aj and aj.get("er"):
        return aj["er"], (aj.get("sub") if aj["er"] == RFT else None)
    n = nombre or ""
    if es_ajuste(n):
        return RFT, "RECPAM y reexpresión registrados"
    p = _prefijo(cta, ER_PREFIJOS)
    if p:
        lin = ER_PREFIJOS[p]
        return lin, (_sub_fin(n) if lin == RFT else None)
    if _KW_CAMBIO.search(n):
        return RFT, "Diferencias de cambio"
    if categoria == "RF" or (_KW_INTERES.search(n) and categoria not in ("V", "CV")):
        return RFT, _sub_fin(n)
    if categoria == "IG" or cta.startswith("4.1.07") or "GANANCIAS" in n.upper() and "IMP" in n.upper():
        return IG, None
    if categoria == "V":
        return V, None
    if categoria == "CV":
        return CV, None
    if categoria == "OI":
        return OIE, None
    if cta.startswith(("5.1.05", "5.1.06")):
        return GA, None
    if cta.startswith("5"):
        return GC, None
    if categoria in ("GV", "CI", "GF", "GO", "AM"):
        return GC, None
    return OIE, None


def categorias() -> dict:
    try:
        return json.loads(CATEGORIAS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
