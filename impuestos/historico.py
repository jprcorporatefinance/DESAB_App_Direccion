"""Impuestos · histórico: lee las planillas y los TXT que el Departamento de Impuestos ya presentó y arma la serie mensual.

Sirve para dos cosas: (1) calibrar el motor (lo que calcula la plataforma tiene que dar lo mismo que la planilla presentada)
y (2) alimentar el optimizador con 2024–2026 sin esperar a que haya meses nuevos.

Lee carpetas o .zip con la estructura que entregó Administración (AAAA/AAAA-MM/archivo):
  6. Desab. IIBB AAAA-MM.xlsx            liquidación del Convenio por jurisdicción, deducciones, saldos y prorrateo
  7. Asientos tasas Municipales …xlsx     tasas por municipio y vencimiento
  DESAB - DDJ IVA AAAA-MM….xlsx           posición de IVA (débito, crédito, retenciones, saldo de libre disponibilidad)
  30685146335C?MMAAAA….txt               importación de deducciones en SIFERE (R, P, B, A, T, D)

    python -m impuestos.historico "C:\\…\\DESAB - Información\\P 02" "C:\\…\\P01  P04"

El resultado queda en DESAB_DIR_TRABAJO/impuestos/historico.json (un registro por mes, con la fuente de cada dato).
"""
from __future__ import annotations

import io
import json
import pathlib
import re
import sys
import warnings
import zipfile

import pandas as pd

import nucleo as N

warnings.filterwarnings("ignore")
DIR = N.TRABAJO / "impuestos"
ARCHIVO = DIR / "historico.json"
JURS = ["902", "904", "911", "919", "921"]
_NOMBRE_JUR = {"BUENOS AIRES": "902", "CORDOBA": "904", "CÓRDOBA": "904", "LA PAMPA": "911", "SAN LUIS": "919", "SANTA FE": "921"}


def _num(x):
    try:
        v = float(x)
        return 0.0 if v != v else v
    except Exception:
        return None


def _periodo(ruta: str) -> str | None:
    m = re.findall(r"(20\d\d)-(\d\d)", ruta)
    return f"{m[-1][0]}-{m[-1][1]}" if m else None


def _iter_archivos(rutas):
    """(nombre, bytes) de cada archivo de las carpetas o zips dados."""
    for r in rutas:
        p = pathlib.Path(r)
        if p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.is_file() and f.suffix.lower() == ".zip":
                    yield from _iter_archivos([f])
                elif f.is_file():
                    yield str(f.relative_to(p)), f.read_bytes
        elif p.suffix.lower() == ".zip":
            z = zipfile.ZipFile(p)
            for n in z.namelist():
                if not n.endswith("/"):
                    yield n, (lambda n=n, z=z: z.read(n))
        elif p.is_file():
            yield p.name, p.read_bytes


# ------------------------------------------------------------------ 6. Desab. IIBB
def _fila(df, prefijo):
    for i in range(len(df)):
        v = str(df.iat[i, 0]).strip().upper()
        if v.startswith(prefijo):
            return i
    return None


def leer_iibb(contenido: bytes) -> dict:
    try:
        x = pd.read_excel(io.BytesIO(contenido), sheet_name=["PROVISION", "PRORRATEOS"], header=None)
    except ValueError:
        x = pd.read_excel(io.BytesIO(contenido), sheet_name=None, header=None)
    P = x.get("PROVISION")
    if P is None:
        raise ValueError("sin hoja PROVISION")
    # encabezado: la fila que tiene «BUENOS AIRES (902)»
    h = next(i for i in range(min(len(P), 40)) if any("(902)" in str(v) for v in P.iloc[i]))
    col = {}
    for c, v in enumerate(P.iloc[h]):
        m = re.search(r"\((\d{3})\)", str(v))
        if m and m.group(1) in JURS:
            col[m.group(1)] = c
    coef = {j: _num(P.iat[h + 1, c + 3]) for j, c in col.items()}
    out = {"coef": coef, "jur": {j: {} for j in col}, "actividades": {}}
    fin = _fila(P, "IMPUESTO DETERMI")
    for i in range(h + 3, fin or len(P)):
        a = str(P.iat[i, 0]).strip()
        m = re.match(r"^(\d{6})", a)
        if not m:
            continue
        cod = m.group(1)
        reg = str(P.iat[i, 1]).upper().replace(" ", "").replace(".", "")
        act = out["actividades"].setdefault(cod, {"nombre": a, "regimen": "art11" if "ART11" in reg else "art2", "base": {}, "alic": {}, "impuesto": {}})
        for j, c in col.items():
            b, al, im = _num(P.iat[i, c]), _num(P.iat[i, c + 2]), _num(P.iat[i, c + 3])
            act["base"][j] = act["base"].get(j, 0) + (b or 0)
            act["impuesto"][j] = act["impuesto"].get(j, 0) + (im or 0)
            if al:
                act["alic"][j] = al
    etiquetas = {"impuesto": "IMPUESTO DETERMI", "saf_anterior": "SALDO A FAVOR PE", "ret": "RETENCIONES SUFR", "perc": "PERCEPCIONES SUF",
                 "aduana": "PERCEPCIONES ADU", "banc": "RECAUDACION BANC", "sirtac": "SIRTAC", "saldo_favor": "SALDO A FAVOR DE",
                 "a_pagar": "SALDO A PAGAR"}
    for k, et in etiquetas.items():
        i = _fila(P, et)
        for j, c in col.items():
            out["jur"][j][k] = (_num(P.iat[i, c + 3]) or 0.0) if i is not None else None
    # impuesto por negocio (arriba a la derecha de PROVISION) y prorrateo por sucursal
    neg = {}
    for i in range(0, 8):
        for c in range(P.shape[1] - 1):
            v = str(P.iat[i, c]).strip().upper()
            if v in ("AGRONOMIA", "GRANOS", "COMBUSTIBLES"):
                neg[v.lower()] = _num(P.iat[i, c + 1])
    out["negocio"] = neg
    R = x.get("PRORRATEOS")
    if R is not None:
        tc = None
        for c in range(R.shape[1] - 1):
            if "TC CIERRE" in str(R.iat[1, c]).upper():
                tc = _num(R.iat[1, c + 1])
        suc = {}
        for i in range(2, len(R)):
            n = str(R.iat[i, 1]).strip()
            if n.upper().startswith("IMPUESTO") or n.upper().startswith("TOTAL"):
                break
            if n and n != "nan":
                suc[n] = {"ars": _num(R.iat[i, 0]) or 0.0, "usd": _num(R.iat[i, 2]) or 0.0, "impuesto": _num(R.iat[i, 4]) or 0.0}
        out["prorrateo"] = {"tc": tc, "sucursales": suc}
    return out


# ------------------------------------------------------------------ 7. Asientos tasas Municipales
def leer_tasas(contenido: bytes) -> dict:
    x = pd.read_excel(io.BytesIO(contenido), sheet_name=None, header=None)
    C = x.get("CALCULO")
    out = {"municipios": {}, "descuentos": {}, "cmb_rufino": None}
    if C is None:
        return out
    for i in range(min(len(C), 8)):
        for c in range(C.shape[1] - 1):
            if "COMBU RUFINO" in str(C.iat[i, c]).upper():
                out["cmb_rufino"] = _num(C.iat[i, c + 1])
    h = next((i for i in range(len(C)) if str(C.iat[i, 1]).strip().upper() == "LOCALIDAD"), None)
    if h is None:
        return out
    for i in range(h + 1, len(C)):
        n = str(C.iat[i, 1]).strip()
        if not n or n == "nan":
            if str(C.iat[i, 2]) != "nan":
                break
            continue
        if n.upper().startswith("DTO"):
            out["descuentos"][n] = _num(C.iat[i, 2]) or 0.0
            continue
        v = _num(C.iat[i, 2])
        if v is not None:
            vto = C.iat[i, 3]
            out["municipios"][n.title()] = {"monto": v, "vto": str(vto)[:10] if str(vto) != "nan" else None}
    return out


# ------------------------------------------------------------------ DESAB - DDJ IVA
def leer_iva(contenido: bytes) -> dict:
    try:
        L = pd.read_excel(io.BytesIO(contenido), sheet_name="LIQUIDACION", header=None)
    except ValueError:
        raise ValueError("sin hoja LIQUIDACION")
    def primero(et, salto=0):
        for i in range(len(L)):
            fila = [str(v) for v in L.iloc[i]]
            if any(s.strip().upper().startswith(et) for s in fila):
                nums = [_num(v) for v in L.iloc[i] if _num(v) is not None and not isinstance(v, str)]
                nums = [n for n in nums if n != 0] or nums
                return nums[salto] if len(nums) > salto else None
        return None
    return {"df": primero("VENTAS PROPIAS"), "cf": primero("COMPRAS"), "ret": primero("RETENCIONES SUFRIDAS"),
            "perc": primero("PERCEPCIONES SUFRIDAS"), "saldo_tecnico_fisco": primero("SALDO TÉCNICO A FAVOR DE AFIP") or primero("SALDO TECNICO A FAVOR DE AFIP"),
            "sld_inicio": primero("SALDO LIBRE DISPONIBILIDAD A F"), "sld_cierre": primero("SALDO LIBRE DISP. A FAVOR DE D"),
            "credito_814": primero("CRÉDITO FISCAL DECRETO 814") or primero("CREDITO FISCAL DECRETO 814"),
            "devoluciones": abs(primero("DEVOLUCION PERCEPCIONES") or 0.0)}


# ------------------------------------------------------------------ TXT de SIFERE y SIRCAR
_TIPO_SIFERE = {"R": "ret", "P": "perc", "B": "banc", "A": "aduana", "T": "sirtac", "D": "devoluciones"}


def leer_txt_sifere(nombre: str, contenido: bytes) -> tuple[str, str, dict] | None:
    m = re.search(r"30685146335C([A-Z])(\d{1,2})(20\d\d)", pathlib.Path(nombre).name)
    if not m:
        return None
    tipo = _TIPO_SIFERE.get(m.group(1), m.group(1))
    periodo = f"{m.group(3)}-{int(m.group(2)):02d}"
    tot = {}
    for linea in contenido.decode("latin-1").splitlines():
        linea = linea.rstrip()
        j = re.match(r"^(?:\d{2})?(9\d\d)\d{2}-\d{8}-\d", linea)
        if not j or len(linea) < 20:
            continue
        imp = linea[-11:].replace(",", ".")
        try:
            v = float(imp)
        except ValueError:
            continue
        tot[j.group(1)] = tot.get(j.group(1), 0.0) + v
    return periodo, tipo, tot


# ------------------------------------------------------------------ armado
def importar(rutas, log=print) -> dict:
    H = leer_todo()
    n = 0
    for nombre, leer in _iter_archivos(rutas):
        base = pathlib.Path(nombre).name
        per = _periodo(nombre)
        try:
            if re.match(r"^6\. Desab\. IIBB", base) and base.lower().endswith(".xlsx") and per:
                d = leer_iibb(leer())
                reg = H.setdefault(per, {})
                if "rect" in base.lower() or "iibb" not in reg:
                    reg["iibb"] = d; reg.setdefault("fuentes", {})["iibb"] = nombre; n += 1
            elif re.match(r"^7\. Asientos tasas", base) and per and base.lower().endswith((".xlsx", ".xls")):
                H.setdefault(per, {})["tasas"] = leer_tasas(leer()); H[per].setdefault("fuentes", {})["tasas"] = nombre; n += 1
            elif base.upper().startswith("DESAB - DDJ IVA") and base.lower().endswith(".xlsx") and per:
                prioridad = 2 if re.search(r"ddjj|def", base, re.I) else 0 if re.search(r"estim|provi|copia", base, re.I) else 1
                reg = H.setdefault(per, {})
                if prioridad >= reg.get("_prio_iva", -1):
                    reg["iva"] = leer_iva(leer()); reg["_prio_iva"] = prioridad
                    reg.setdefault("fuentes", {})["iva"] = nombre; n += 1
            elif base.upper().startswith("LIBRO_IVA_DIGITAL_") and base.upper().endswith("ALICUOTAS.TXT") and per:
                from .controles import _ancho, _V_ALIC, _C_ALIC
                lado = "ventas" if "VENTAS" in base.upper() else "compras"
                a = _ancho(leer(), _V_ALIC if lado == "ventas" else _C_ALIC)
                if lado == "ventas":   # las notas de crédito restan
                    a.loc[a.tipo.isin([3, 8, 13, 53, 203, 208, 213]), "iva"] *= -1
                else:
                    a.loc[a.tipo.isin([3, 8, 13, 53, 203, 208, 213]), "iva"] *= -1
                H.setdefault(per, {}).setdefault("libro_iva", {})[f"{lado}_iva"] = float(a.iva.sum())
                H[per].setdefault("fuentes", {})[f"libro_{lado}"] = nombre; n += 1
            elif base.upper().startswith("30685146335C") and base.lower().endswith(".txt"):
                r = leer_txt_sifere(base, leer())
                if r:
                    per2, tipo, tot = r
                    H.setdefault(per2, {}).setdefault("sifere", {})[tipo] = tot
                    H[per2].setdefault("fuentes", {})[f"sifere_{tipo}"] = nombre; n += 1
        except Exception as e:  # una planilla con otro formato no frena el resto
            log(f"  no se pudo leer {nombre}: {type(e).__name__}: {e}")
    guardar(H)
    log(f"Histórico: {n} archivos leídos, {len(H)} meses")
    return H


def leer_todo() -> dict:
    try:
        return json.loads(ARCHIVO.read_text(encoding="utf-8"))
    except Exception:
        return {}


def guardar(H: dict):
    DIR.mkdir(parents=True, exist_ok=True)
    ARCHIVO.write_text(json.dumps(N.limpio(dict(sorted(H.items()))), ensure_ascii=False), encoding="utf-8")


def serie() -> list[dict]:
    """Una fila por mes con lo esencial para pantallas y optimizador."""
    out = []
    for per, r in sorted(leer_todo().items()):
        f = {"periodo": per}
        if "iibb" in r:
            J = r["iibb"]["jur"]
            for k in ("impuesto", "ret", "perc", "banc", "sirtac", "aduana", "saldo_favor", "a_pagar", "saf_anterior"):
                f[f"iibb_{k}"] = sum((J[j].get(k) or 0) for j in J)
            f["iibb_jur"] = J
            f["coef"] = r["iibb"].get("coef")
            f["tc"] = (r["iibb"].get("prorrateo") or {}).get("tc")
        if "iva" in r:
            for k, v in r["iva"].items():
                f[f"iva_{k}"] = v
        if "tasas" in r:
            f["tasas_total"] = sum(m["monto"] for m in r["tasas"]["municipios"].values())
            f["tasas"] = r["tasas"]["municipios"]
        if "sifere" in r:
            f["sifere"] = r["sifere"]
        out.append(f)
    return out


if __name__ == "__main__":
    importar(sys.argv[1:] or ["."])
