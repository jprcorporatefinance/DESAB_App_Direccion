"""Presupuesto de DESAB (planilla «TABLA DE PRESUPUESTO», ejercicio 2025/26) contra lo real, con las clasificaciones de DESAB.

La planilla la armó DESAB (creada 31/05/2025, modificada 27/10/2025, variables al 30/06/2025): ejercicio julio 2025 – junio 2026 (EJ26).
Cada renglón de gasto trae Dirección, Localidad, Bien, Tipo de bien, Departamento, División/sucursal, Rubro/tipo, Concepto, Clasificación
(fijo / variable / semifijo), Responsable, doce meses en USD y la cuenta contable (por su descripción). Las ventas salen de «PPTO de VENTAS»
(responsable × división × mes). Lo real se toma de la foto de la plataforma (datos/real.pkl: cuenta × mes en USD) y se clasifica con las mismas
dimensiones: primero por los renglones del presupuesto que usan esa cuenta y, si la cuenta no está presupuestada, por el plan de cuentas de la planilla.
"""
from __future__ import annotations

import json
import pathlib
import re
import unicodedata
import warnings

import pandas as pd

AQUI = pathlib.Path(__file__).parent
XLSX = AQUI / "datos" / "presupuesto_desab.xlsx"
CACHE = AQUI / "datos" / "presupuesto_desab.json"
EJ = 2026
MESES_EJ = [f"{2025 + (i >= 6)}-{(i + 6) % 12 + 1:02d}" for i in range(12)]     # 2025-07 … 2026-06
ESTRUCTURA = ("5103", "5104", "5105", "5106", "5107", "5108", "5109", "510105", "510106", "510107", "510108", "510109", "510110",
              "510111", "510113", "510114", "510115", "510116", "510117", "510118", "510119")
DIMS = ["Dirección", "Departamento", "División/sucursal", "Localidad", "Rubro/tipo", "Concepto", "Clasificación", "Responsable", "Tipo de bien", "Cuenta"]


def _n(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9]", "", s)


def _txt(x) -> str:
    return re.sub(r"\s+", " ", str(x)).strip() if x not in (None, "") else ""


def importar() -> dict:
    import openpyxl
    warnings.filterwarnings("ignore")
    wb = openpyxl.load_workbook(XLSX, data_only=True, read_only=True)
    # plan de cuentas de la planilla: código, descripción y dimensiones
    plan, por_desc = {}, {}
    for r in wb["PLAN DE CUENTAS"].iter_rows(min_row=10, values_only=True):
        cod = _txt(r[4])
        if not re.match(r"^\d\.\d\.\d\d\.\d\d\.\d{3}\.\d{3}$", cod):
            continue
        d = {"cta": cod, "des": _txt(r[5]), "División/sucursal": _txt(r[12]), "Concepto": _txt(r[14]), "Dirección": _txt(r[16]),
             "Departamento": _txt(r[22])}
        plan[cod] = d
        por_desc.setdefault(_n(r[5]), cod)
    clasif = {}
    for r in wb["CONCEPTOS"].iter_rows(min_row=2, values_only=True):
        if r[1]:
            clasif[_n(r[1])] = _txt(r[2]) or "Sin clasificar"
    meses = MESES_EJ
    filas = []
    for r in wb["TABLA"].iter_rows(min_row=11, values_only=True):
        if not r[16] and not r[23]:
            continue
        v = [float(x or 0) for x in r[26:38]]
        if not any(v):
            continue
        cta_des = _txt(r[39])
        cod = por_desc.get(_n(cta_des), "")
        filas.append({"tipo": "gasto", "Dirección": _txt(r[16]), "Localidad": _txt(r[17]), "Bien": _txt(r[18]), "Tipo de bien": _txt(r[19]),
                      "Departamento": _txt(r[20]), "División/sucursal": _txt(r[21]), "Rubro/tipo": _txt(r[22]), "Concepto": _txt(r[23]),
                      "Clasificación": _txt(r[24]) or clasif.get(_n(r[23]), "Sin clasificar"), "Responsable": _txt(r[25]),
                      "Cuenta": cod, "cuenta_des": cta_des, "v": v})
    # ventas por responsable y división
    dep_dir = {}
    for f in filas:
        dep_dir.setdefault(f["Departamento"], f["Dirección"])
    ventas = []
    for r in wb["PPTO de VENTAS"].iter_rows(min_row=3, values_only=True):
        if not r[1] or not isinstance(r[5], (int, float)):
            continue
        v = [float(x or 0) for x in r[5:17]]
        if not any(v):
            continue
        ventas.append({"tipo": "venta", "Responsable": _txt(r[1]), "Departamento": _txt(r[2]), "División/sucursal": _txt(r[3]),
                       "Dirección": dep_dir.get(_txt(r[2]), "COMERCIALIZACION, MKT, LOG, CMB"), "Concepto": "VENTAS", "Rubro/tipo": "VENTAS",
                       "Clasificación": "VARIABLE", "Localidad": "", "Tipo de bien": "", "Cuenta": "", "cuenta_des": "", "v": v,
                       "iibb": float(r[18] or 0), "tasas": float(r[19] or 0)})
    # palancas del presupuesto (hoja VARIABLES): tipo de cambio, inflación, aumentos, recupero de flete
    var = {}
    for r in wb["VARIABLES"].iter_rows(values_only=True):
        if r and isinstance(r[0], str) and r[0].strip() in ("TC", "INFLACION INDICE", "Variacion TC", "acumulado", "ACum.inflacion"):
            var[r[0].strip()] = [float(x) if isinstance(x, (int, float)) else None for x in r[1:13]]
    out = {"ej": EJ, "meses": meses, "gastos": filas, "ventas": ventas, "plan": plan, "variables": var,
           "fuente": "TABLA DE PRESUPUESTO.xlsx (DESAB), creada 31/05/2025, modificada 27/10/2025"}
    CACHE.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def leer() -> dict:
    if CACHE.exists() and CACHE.stat().st_mtime >= XLSX.stat().st_mtime and CACHE.stat().st_mtime >= pathlib.Path(__file__).stat().st_mtime:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    return importar()


def _real_por_cuenta(meses: list[str]) -> pd.DataFrame:
    import ppto_servicio as PS
    X = PS.real_crudo() if hasattr(PS, "real_crudo") else None
    if X is None:
        import pickle
        X = pickle.load(open(AQUI.parent / "datos" / "real.pkl", "rb"))
    r = X["resultados"]
    r = r[r.ym.isin(meses)]
    return r.groupby(["cta", "des", "ym"]).usd.sum().reset_index()


LOCALIDADES = ("ARIAS", "GENERAL VILLEGAS", "MARCOS JUAREZ", "PIEDRITAS", "RUFINO", "TEODELINA", "VENADO TUERTO", "VILLA DOLORES")


_REGLAS_LOC = [(r"\bCMB\b|COMBUSTIBLE", "COMBUSTIBLES"), (r"COMMODIT|COMODIT|\bGRANOS?\b|ACOPIO", "GRANOS"), (r"\bNE\b|NEG\.? ESPECIALES", "NEG. ESPECIALES"), (r"VILLEGAS", "GENERAL VILLEGAS"),
               (r"PIEDRITAS|\bPTAS?\b", "PIEDRITAS"), (r"RUFINO", "RUFINO"), (r"TEODELINA", "TEODELINA"), (r"\bARIAS\b", "ARIAS"),
               (r"DOLORES", "VILLA DOLORES"), (r"VENADO", "VENADO TUERTO"), (r"JUAREZ", "MARCOS JUAREZ"), (r"\bC\.? ?F\b\.?", "C. F."),
               (r"COMERCIOS? (CENTRO|CTRO)", "COMERCIOS CENTRO"), (r"SERRANO", "SERRANO"), (r"CANARIAS", "CANARIAS")]


def _localidad(nombre: str, propio: bool = True) -> str:
    """Localidad de una sucursal, división, entidad o cuenta, con los nombres de la planilla de DESAB (las cuentas de DESAB llevan la
    sucursal en la descripción: «VENTAS PROPIAS FITOSANITARIOS VENADO», «PTAS CENTRO», «M.JUAREZ»).
    Lo que no es una localidad (Granos, Combustibles, áreas centrales) queda con su propio nombre si propio=True; si no, vacío."""
    t = unicodedata.normalize("NFKD", str(nombre or "")).encode("ascii", "ignore").decode().upper().strip()
    if not t:
        return ""
    for rx, loc in _REGLAS_LOC:
        if re.search(rx, t):
            return loc
    return t if propio else ""


_LOC_CACHE: dict = {}


def _reparto_localidad(meses: list[str]) -> dict:
    """Peso de cada localidad en cada cuenta y mes, con la entidad (sucursal o área) de cada renglón real de la plataforma
    (ppto_servicio.real()). La contabilidad lleva la cuenta; la plataforma, además, dónde se generó el movimiento."""
    k = tuple(meses)
    if k in _LOC_CACHE:
        return _LOC_CACHE[k]
    out: dict = {}
    try:
        import ppto_servicio as PS
        r = PS.real()["resultados"]
        r = r[r.ym.isin(meses) & (r.cuenta != "")]
        r = r.assign(loc=r.entidad.map(_localidad))
        g = r.groupby(["cuenta", "ym", "loc"]).usd.sum()
        for (cta, ym, loc), v in g.items():
            out.setdefault(cta, {}).setdefault(ym, {})[loc] = v
        for cta, d in out.items():
            for ym, x in d.items():
                t = sum(x.values())
                d[ym] = {l: v / t for l, v in x.items()} if abs(t) > 1e-9 else {}
    except Exception:
        out = {}
    _LOC_CACHE[k] = out
    return out


def comparar(dim: str = "Departamento", filtros: dict | None = None, meses: list[str] | None = None) -> dict:
    """Presupuesto contra real por la dimensión pedida (filas) y por mes (columnas), con los filtros aplicados.
    Signo de gestión: ventas en positivo, gastos en positivo; desvío favorable = verde (más venta, menos gasto)."""
    P = leer()
    meses = meses or P["meses"]
    idx = [P["meses"].index(m) for m in meses if m in P["meses"]]
    filtros = {k: v for k, v in (filtros or {}).items() if v}
    plan = P["plan"]
    # dimensiones de cada cuenta según el presupuesto (la combinación más usada) y, si no, según el plan
    dim_cta: dict[str, dict] = {}
    for f in P["gastos"]:
        if f["Cuenta"]:
            dim_cta.setdefault(f["Cuenta"], {k: f.get(k, "") for k in DIMS})
    R = _real_por_cuenta(meses)
    reparto = _reparto_localidad(meses)
    filas_real = []
    for (cta, des), g in R.groupby(["cta", "des"]):
        c = cta.replace(".", "")
        es_venta = c.startswith(("410101", "410102", "410103", "410201", "410202"))          # ventas de insumos y de granos
        es_gasto = c.startswith(ESTRUCTURA) and not c.startswith(("510603", "510910"))      # gastos de estructura (los mismos de Rentabilidad)
        if not (es_venta or es_gasto):
            continue
        d = dim_cta.get(cta) or {}
        p = plan.get(cta, {})
        dd = {k: d.get(k) or p.get(k) or "Sin clasificar" for k in DIMS}
        dd["Cuenta"] = cta
        if es_venta:
            dd.update({"Concepto": "VENTAS", "Rubro/tipo": "VENTAS", "Clasificación": "VARIABLE"})
        v = g.set_index("ym").usd.reindex(meses).fillna(0.0)
        v = (-v if es_venta else v).tolist()
        # localidad de lo real: la sucursal o el área donde se generó cada movimiento; sin ese dato, la del presupuesto de la cuenta
        partes: dict[str, list] = {}
        loc_des = _localidad(des, propio=False)
        for i, m in enumerate(meses):
            w = ({loc_des: 1.0} if loc_des else None) or reparto.get(cta, {}).get(m) or {("Sin clasificar" if es_venta else dd["Localidad"]): 1.0}
            for loc, sh in w.items():
                partes.setdefault(loc or "Sin clasificar", [0.0] * len(meses))[i] += v[i] * sh
        for loc, vv in partes.items():
            filas_real.append({"tipo": "venta" if es_venta else "gasto", **dd, "Localidad": loc, "cuenta_des": des, "v": vv})
    pres = [{**f, "v": [f["v"][i] for i in idx]} for f in P["gastos"] + P["ventas"]]
    for f in pres:                       # las ventas de la planilla no traen localidad: sale de su división o sucursal
        if f["tipo"] == "venta" and not f.get("Localidad"):
            f["Localidad"] = _localidad(f.get("División/sucursal", "")) or "Sin clasificar"

    def ok(f):
        return all(str(f.get(k, "")) == str(v) for k, v in filtros.items())

    def agrupar(lista):
        o = {}
        for f in lista:
            if not ok(f):
                continue
            k = (f["tipo"], f.get(dim) or "Sin clasificar")
            o.setdefault(k, [0.0] * len(meses))
            o[k] = [a + b for a, b in zip(o[k], f["v"])]
        return o
    A, B = agrupar(pres), agrupar(filas_real)
    filas = []
    for k in sorted(set(A) | set(B), key=lambda k: (k[0] != "venta", -sum(A.get(k, [0])))):
        p, r = A.get(k, [0.0] * len(meses)), B.get(k, [0.0] * len(meses))
        if not any(abs(x) > 0.5 for x in p + r):
            continue
        filas.append({"tipo": k[0], "n": k[1], "ppto": p, "real": r, "tot_ppto": sum(p), "tot_real": sum(r)})
    tot = {t: {"ppto": [sum(f["ppto"][i] for f in filas if f["tipo"] == t) for i in range(len(meses))],
               "real": [sum(f["real"][i] for f in filas if f["tipo"] == t) for i in range(len(meses))]} for t in ("venta", "gasto")}
    # valores posibles de cada dimensión (para los filtros de la pantalla)
    opciones = {k: sorted({str(f.get(k) or "") for f in pres + filas_real if f.get(k)}) for k in DIMS if k != "Cuenta"}
    return {"ej": P["ej"], "meses": meses, "dim": dim, "filtros": filtros, "filas": filas, "totales": tot, "opciones": opciones,
            "variables": P["variables"], "fuente": P["fuente"], "dims": DIMS,
            "nota": "Ventas: PPTO de VENTAS de DESAB contra ventas de insumos y granos (4.1.01 y 4.1.02). Gastos: renglones de TABLA contra "
                    "los gastos de estructura (las mismas cuentas de Rentabilidad: sin costo de mercadería ni resultados financieros). USD de cada renglón contable. Lo real se clasifica con las dimensiones del presupuesto "
                    "de la misma cuenta; si la cuenta no se presupuestó, con el plan de cuentas de la planilla. La localidad de lo real es la sucursal o el área "
                    "donde se generó cada movimiento (entidad de la plataforma); la de las ventas presupuestadas, la de su división."}


def renglones(filtros: dict, meses: list[str] | None = None) -> dict:
    """Detalle de una celda: renglones del presupuesto y cuentas reales que la forman (siguiente nivel del drill)."""
    P = leer()
    c = comparar("Cuenta", filtros, meses)
    pres = [f for f in P["gastos"] + P["ventas"] if all(str(f.get(k, "")) == str(v) for k, v in filtros.items() if v)]
    return {"cuentas": c["filas"], "renglones_ppto": pres[:400], "meses": c["meses"]}


if __name__ == "__main__":
    P = importar()
    print(len(P["gastos"]), "renglones de gasto,", len(P["ventas"]), "de venta; sin cuenta:", sum(1 for f in P["gastos"] if not f["Cuenta"]))
    print("total gastos", round(sum(sum(f["v"]) for f in P["gastos"])), "ventas", round(sum(sum(f["v"]) for f in P["ventas"])))
    import sys; sys.path.insert(0, str(AQUI.parent))
    c = comparar("Departamento")
    for f in c["filas"][:20]:
        print(f["tipo"], f["n"], round(f["tot_ppto"]), round(f["tot_real"]))
