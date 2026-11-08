"""Impuestos · exportables: los archivos que piden ARCA, COMARB y las provincias, generados y validados en la plataforma.

* Libro IVA Digital (RG 4597): comprobantes y alícuotas de ventas y compras. Se escribe con el formato exacto (se
  verifica reconstruyendo byte por byte los TXT ya presentados) y se puede corregir antes de presentar: por ejemplo,
  la moneda informada distinta de la del CAE (control K18).
* Retenciones con formato SIRCAR/SIFERE de 79 posiciones (agente Santa Fe y San Luis, retenciones SIRTAC): se generan
  desde las filas (CUIT, fecha, constancia, comprobante, importe).
* Validación previa de cualquier TXT de SIFERE, SIRCAR, ARBA o SICORE: largo de línea, CUIT válido, fechas, importes,
  duplicados y totales por jurisdicción, para cruzar contra el mayor y la liquidación antes de subirlo.
La lectura directa desde Clarion (comprobantes y órdenes de pago) se agrega en erp.py cuando se valida el esquema en línea.
"""
from __future__ import annotations

import io
import re

import pandas as pd

from .controles import _C_ALIC, _C_CBTE, _V_ALIC, _V_CBTE, _ancho

_V_CBTE_W = _V_CBTE   # 266 posiciones
_C_CBTE_W = _C_CBTE + [("cuit_corredor", 11), ("denom_corredor", 30), ("iva_comision", 15)]   # 325 posiciones
_NUM = {"total", "no_gravado", "perc_no_cat", "exentas", "perc_nac", "perc_iibb", "perc_mun", "internos", "otros", "perc_iva",
        "cf_computable", "neto", "iva", "iva_comision"}
_ENTEROS = {"tipo", "pv", "nro", "nro_hasta"}


def _campo(n, w, v) -> str:
    if n in _NUM:
        return f"{int(round(float(v or 0) * 100)):0{w}d}"[-w:] if float(v or 0) >= 0 else "-" + f"{int(round(-float(v) * 100)):0{w - 1}d}"
    if n in _ENTEROS:
        return f"{int(v or 0):0{w}d}"
    if n == "tc":
        return f"{int(round(float(v or 1) * 1e6)):0{w}d}"
    s = "" if v is None or (isinstance(v, float) and v != v) else str(v)
    if n in ("cod_doc", "doc", "fecha", "vto", "cuit_corredor") and s.isdigit():
        return s.rjust(w, "0")[:w]
    return s.ljust(w)[:w]


def escribir(df: pd.DataFrame, campos) -> bytes:
    lineas = ["".join(_campo(n, w, r.get(n)) for n, w in campos) for r in df.to_dict("records")]
    return ("\r\n".join(lineas) + "\r\n").encode("latin-1", errors="replace")


def leer_crudo(contenido: bytes, campos) -> pd.DataFrame:
    return _ancho(contenido, campos)


def layout(nombre: str, lado: str):
    n = nombre.upper()
    if "ALICUOTAS" in n:
        return _V_ALIC if lado == "ventas" else _C_ALIC
    return _V_CBTE_W if lado == "ventas" else _C_CBTE_W


def ida_y_vuelta(contenido: bytes, nombre: str) -> dict:
    """Lee un TXT del Libro IVA Digital y lo vuelve a escribir: si sale idéntico, el formato está bien entendido."""
    lado = "ventas" if "VENTAS" in nombre.upper() else "compras"
    c = layout(nombre, lado)
    d = leer_crudo(contenido, c)
    out = escribir(d, c)
    orig = [l for l in contenido.decode("latin-1").splitlines() if l.strip()]
    nuevo = out.decode("latin-1").splitlines()
    distintas = [i for i, (a, b) in enumerate(zip(orig, nuevo)) if a.rstrip() != b.rstrip()]
    return {"lineas": len(orig), "identicas": len(orig) - len(distintas), "distintas": distintas[:20], "largo": sum(w for _, w in c)}


def corregir_moneda(cbte: bytes, arca: pd.DataFrame) -> tuple[bytes, list]:
    """Pone moneda PES y tipo de cambio 1 en los comprobantes que ARCA tiene en pesos y el libro informa en dólares."""
    c = _V_CBTE_W
    d = leer_crudo(cbte, c)
    pesos = arca[~arca.moneda.astype(str).str.upper().isin(["DOL", "USD", "U$S", "060"])][["tipo", "pv", "nro"]]
    m = d.merge(pesos.assign(_ok=1), on=["tipo", "pv", "nro"], how="left")
    sel = (m._ok == 1) & (m.moneda.isin(["DOL", "060"]))
    cambios = m.loc[sel, ["tipo", "pv", "nro", "nombre", "moneda", "tc"]].to_dict("records")
    m.loc[sel, "moneda"] = "PES"
    m.loc[sel, "tc"] = 1.0
    return escribir(m.drop(columns="_ok"), c), cambios


# ------------------------------------------------------------------ retenciones de 79 posiciones (SIRCAR / SIFERE)
RET79 = [("jur", 3), ("cuit", 13), ("fecha", 10), ("sucursal", 4), ("constancia", 16), ("tipo_cbte", 1), ("letra", 1), ("cbte", 20), ("importe", 11)]


def ret79(filas: list[dict]) -> bytes:
    """filas: {jur, cuit (con guiones), fecha dd/mm/aaaa, sucursal, constancia, tipo_cbte (F, O…), letra, cbte, importe}."""
    out = []
    for r in filas:
        imp = f"{float(r['importe']):.2f}".replace(".", ",").rjust(11, "0")
        out.append(f"{str(r['jur'])[:3]}{str(r['cuit'])[:13]:13}{r['fecha']:10}{int(r.get('sucursal') or 0):04d}{int(r.get('constancia') or 0):016d}"
                   f"{str(r.get('tipo_cbte') or 'F')[:1]}{str(r.get('letra') or 'A')[:1]}{int(r.get('cbte') or 0):020d}{imp}")
    return ("\r\n".join(out) + "\r\n").encode("latin-1")


def leer_ret79(contenido: bytes) -> pd.DataFrame:
    filas = []
    for l in contenido.decode("latin-1").splitlines():
        if len(l.rstrip()) != 79:
            continue
        r, p = {}, 0
        for n, w in RET79:
            r[n] = l[p:p + w]; p += w
        r["importe"] = float(r["importe"].replace(",", "."))
        filas.append(r)
    return pd.DataFrame(filas)


# ------------------------------------------------------------------ validación previa de cualquier TXT
def _cuit_ok(c: str) -> bool:
    d = re.sub(r"\D", "", c)
    if len(d) != 11:
        return False
    s = sum(int(a) * b for a, b in zip(d[:10], [5, 4, 3, 2, 7, 6, 5, 4, 3, 2]))
    v = 11 - s % 11
    v = 0 if v == 11 else 9 if v == 10 else v
    return v == int(d[10])


def validar(contenido: bytes, nombre: str) -> dict:
    lineas = [l.rstrip("\r\n") for l in contenido.decode("latin-1").splitlines() if l.strip()]
    largos = pd.Series([len(l) for l in lineas]).value_counts().to_dict() if lineas else {}
    errores, tot_jur, vistos, dup = [], {}, set(), 0
    for i, l in enumerate(lineas, 1):
        cu = re.search(r"\d{2}-\d{8}-\d", l)
        if cu and not _cuit_ok(cu.group(0)):
            errores.append({"linea": i, "error": f"CUIT inválido {cu.group(0)}"})
        f = re.search(r"(\d{2})/(\d{2})/(20\d\d)", l)
        if f and not (1 <= int(f.group(1)) <= 31 and 1 <= int(f.group(2)) <= 12):
            errores.append({"linea": i, "error": f"Fecha inválida {f.group(0)}"})
        imp = re.search(r"(-?\d+,\d{2})\s*$", l)
        j = re.match(r"^(?:\d{2})?(9\d\d)\d{2}-\d{8}-\d", l)
        if imp and j:
            v = float(l.rstrip()[-11:].replace(",", ".")) if "," in l.rstrip()[-11:] else 0.0
            tot_jur[j.group(1)] = tot_jur.get(j.group(1), 0.0) + v
        if l in vistos:
            dup += 1
        vistos.add(l)
    return {"archivo": nombre, "lineas": len(lineas), "largos": largos, "largo_unico": len(largos) == 1, "errores": errores[:200],
            "duplicadas": dup, "totales_por_jurisdiccion": tot_jur, "estado": "ok" if len(largos) <= 1 and not errores and not dup else "revisar"}
