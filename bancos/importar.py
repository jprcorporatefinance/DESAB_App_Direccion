"""Importación de extractos: exportaciones de Interbanking o del home banking (CSV, TXT, XLSX/XLS, JSON de la API).

  * Detecta codificación, separador, la fila de encabezados y el formato (Interbanking, Galicia, Nación, Provincia, genérico).
  * Mapeo de columnas configurable: el detectado se puede corregir desde la pantalla y guardar como formato propio.
  * Importes en formato argentino (1.234,56), con signo, entre paréntesis o con débito y crédito en columnas separadas.
  * Cada movimiento queda con un id único estable (hash de cuenta, fecha, importe, texto, comprobante y n.º de repetición
    dentro del archivo): reimportar el mismo extracto, o uno que se superpone, no duplica.
  * Si el extracto trae la columna de saldo, se guarda el saldo de cierre de cada día.
"""
from __future__ import annotations

import base64
import csv
import datetime as dt
import hashlib
import io
import json
import re
import unicodedata

from . import almacen as A

CAMPOS = ("fecha", "fecha_valor", "descripcion", "importe", "debito", "credito", "saldo", "comprobante", "cuit", "codigo", "depositante")

SINONIMOS = {
    "fecha": ["fecha", "fecha movimiento", "fecha mov", "fecha de movimiento", "fecha operacion", "fecha de operacion", "movement_date",
              "fecha contable", "fec mov", "date"],
    "fecha_valor": ["fecha valor", "value_date", "fecha de valor", "fecha acreditacion", "process_date", "fecha proceso"],
    "descripcion": ["descripcion", "concepto", "detalle", "descripcion ib", "code_description_ib", "movimiento", "descripcion movimiento",
                    "leyenda", "observaciones", "description", "concepto ib"],
    "importe": ["importe", "monto", "amount", "importe $", "importe u$s", "valor"],
    "debito": ["debito", "debitos", "debe", "debitos $", "importe debito", "egresos"],
    "credito": ["credito", "creditos", "haber", "creditos $", "importe credito", "ingresos"],
    "saldo": ["saldo", "saldo $", "saldo parcial", "saldo contable", "saldo del dia", "balance"],
    "comprobante": ["comprobante", "nro comprobante", "numero de comprobante", "n comprobante", "voucher_number", "nro cheque",
                    "numero de cheque", "cheque", "referencia", "nro de referencia"],
    "cuit": ["cuit", "customer_cuit", "cuit originante", "cuit ordenante", "cuit contraparte", "cuit/cuil"],
    "codigo": ["codigo", "cod operacion", "codigo de operacion", "operation_code_ib", "cod", "grupo de conceptos", "cod. operacion"],
    "depositante": ["depositante", "depositor_description", "ordenante", "originante", "nombre", "titular"],
}

# firma (columnas que tienen que estar) → nombre del formato
FORMATOS = [
    ("Interbanking (API exportada)", {"movement_date", "amount"}),
    ("Interbanking", {"descripcion ib"}),
    ("Interbanking", {"cod operacion", "fecha valor"}),
    ("Galicia (Office Banking)", {"grupo de conceptos", "debitos", "creditos"}),
    ("Galicia (Office Banking)", {"numero de terminal"}),
    ("Nación (Empresas)", {"comprobante", "concepto", "importe", "saldo"}),
    ("Provincia (Empresas)", {"descripcion", "importe", "saldo"}),
]


def norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[\._:\-/\(\)#º°]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


# ------------------------------------------------------------------ lectura
def _decodificar(b: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("latin-1", "replace")


def leer_tabla(nombre: str, contenido: bytes) -> list[list[str]]:
    """Archivo → lista de filas (texto). XLSX/XLS con pandas; CSV/TXT detectando separador; JSON de la API."""
    ext = (nombre or "").lower().rsplit(".", 1)[-1]
    if ext in ("xlsx", "xlsm", "xls"):
        import pandas as pd
        df = pd.read_excel(io.BytesIO(contenido), header=None, dtype=object, engine=None if ext != "xls" else "xlrd")
        out = []
        for fila in df.itertuples(index=False):
            out.append(["" if (v is None or (isinstance(v, float) and v != v)) else
                        (v.date().isoformat() if hasattr(v, "date") and isinstance(v, dt.datetime) else str(v)) for v in fila])
        return out
    texto = _decodificar(contenido)
    if ext == "json" or texto.lstrip().startswith(("{", "[")):
        j = json.loads(texto)
        movs = j.get("movements_detail") if isinstance(j, dict) else j
        if not isinstance(movs, list) or not movs:
            raise ValueError("El JSON no trae movements_detail.")
        cols = sorted({k for m in movs for k in m})
        return [cols] + [[str(m.get(c, "") if m.get(c) is not None else "") for c in cols] for m in movs]
    lineas = [l for l in texto.splitlines() if l.strip()]
    muestra = "\n".join(lineas[:40])
    try:
        sep = csv.Sniffer().sniff(muestra, delimiters=";,\t|").delimiter
    except csv.Error:
        sep = max(";,\t|", key=lambda d: sum(l.count(d) for l in lineas[:40]))
    return [[c.strip() for c in fila] for fila in csv.reader(io.StringIO("\n".join(lineas)), delimiter=sep)]


_SIN_N = {k: [norm(x) for x in v] for k, v in SINONIMOS.items()}


def _campo_de(col: str) -> str | None:
    n = norm(col)
    if not n:
        return None
    for campo, sins in _SIN_N.items():
        if n in sins:
            return campo
    for campo, sins in _SIN_N.items():  # coincidencia parcial («Importe en pesos», «Fecha de Mov.»)
        if any(n.startswith(s + " ") for s in sins if len(s) > 3):
            return campo
    return None


def detectar(tabla: list[list[str]]) -> dict:
    """Fila de encabezado, formato y mapeo propuesto {campo: índice de columna}."""
    mejor, fila_h = 0, 0
    for i, fila in enumerate(tabla[:40]):
        n = sum(1 for c in fila if _campo_de(c))
        if n > mejor:
            mejor, fila_h = n, i
    if mejor < 2:
        raise ValueError("No se reconocen los encabezados (fecha, descripción, importe…). Indicá el mapeo de columnas.")
    enc = tabla[fila_h]
    mapeo = {}
    for j, c in enumerate(enc):
        campo = _campo_de(c)
        if campo and campo not in mapeo:
            mapeo[campo] = j
    nombres = {norm(c) for c in enc}
    try:
        for p in A.config().get("formatos_propios") or []:
            if [norm(c) for c in enc] == p["columnas"]:
                return {"fila_encabezado": fila_h, "columnas": enc, "mapeo": {k: int(v) for k, v in p["mapeo"].items()}, "formato": p["nombre"]}
    except Exception:
        pass
    formato = "Genérico"
    for nom, firma in FORMATOS:
        if {norm(x) for x in firma} <= nombres:
            formato = nom
            break
    return {"fila_encabezado": fila_h, "columnas": enc, "mapeo": mapeo, "formato": formato}


# ------------------------------------------------------------------ conversión de valores
def numero(x) -> float | None:
    """'1.234,56' · '-1234.56' · '(1.234,56)' · '$ 1.234,56' · '1234,56-' · 'USD 1,234.56' → float."""
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().replace(" ", "").replace(" ", "")
    if not s or s in ("-", "--"):
        return None
    neg = s.startswith("(") and s.endswith(")") or s.endswith("-") or s.startswith("-")
    s = re.sub(r"[^\d,\.]", "", s)
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        partes = s.split(",")
        s = s.replace(",", ".") if len(partes) == 2 and len(partes[1]) != 3 else s.replace(",", "")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if neg else v


def fecha(x) -> str | None:
    if x is None:
        return None
    s = str(x).strip()
    if not s:
        return None
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return f"{m[1]}-{m[2]}-{m[3]}"
    m = re.match(r"^(\d{1,2})[/\-\.](\d{1,2})[/\-\.](\d{2,4})", s)
    if m:
        d, mm, a = int(m[1]), int(m[2]), int(m[3])
        a = a + 2000 if a < 100 else a
        try:
            return dt.date(a, mm, d).isoformat()
        except ValueError:
            return None
    try:  # serial de Excel
        v = float(s)
        if 30000 < v < 80000:
            return (dt.date(1899, 12, 30) + dt.timedelta(days=int(v))).isoformat()
    except ValueError:
        pass
    return None


def uid(cuenta: str, f: str, imp: float, desc: str, comp: str, n: int, prefijo: str = "arch") -> str:
    base = f"{cuenta}|{f}|{imp:.2f}|{norm(desc)}|{norm(comp)}|{n}"
    return f"{prefijo}:" + hashlib.sha1(base.encode()).hexdigest()[:20]


# ------------------------------------------------------------------ interpretación
def interpretar(tabla, det: dict, cuenta: str, invertir: bool = False) -> dict:
    mp = {k: int(v) for k, v in det["mapeo"].items() if v is not None and str(v) != ""}
    if "fecha" not in mp:
        raise ValueError("Falta indicar la columna de fecha.")
    if "importe" not in mp and not ({"debito", "credito"} & set(mp)):
        raise ValueError("Falta indicar la columna de importe (o las de débito y crédito).")
    movs, errores, repetidos = [], [], {}
    for i, fila in enumerate(tabla[det["fila_encabezado"] + 1:], start=det["fila_encabezado"] + 2):
        g = lambda k: fila[mp[k]] if k in mp and mp[k] < len(fila) else None  # noqa: E731
        f = fecha(g("fecha"))
        if not f:
            if any(str(c).strip() for c in fila) and i - det["fila_encabezado"] < len(tabla):
                if numero(g("importe")) is not None or numero(g("debito")) is not None:
                    errores.append(f"Fila {i}: fecha ilegible «{g('fecha')}»")
            continue  # totales, subtítulos, líneas en blanco
        if "importe" in mp:
            imp = numero(g("importe"))
        else:
            d, c = numero(g("debito")) or 0.0, numero(g("credito")) or 0.0
            imp = c - abs(d) if d else c
        if imp is None:
            errores.append(f"Fila {i}: importe ilegible")
            continue
        if invertir:
            imp = -imp
        desc = str(g("descripcion") or "").strip()
        comp = str(g("comprobante") or "").strip()
        comp = "" if comp in ("0", "0.0") else comp.removesuffix(".0")
        clave = (f, round(imp, 2), norm(desc), norm(comp))
        n = repetidos.get(clave, 0)
        repetidos[clave] = n + 1
        cuit = re.sub(r"\D", "", str(g("cuit") or ""))
        movs.append({"uid": uid(cuenta, f, imp, desc, comp, n), "fila": i, "fecha": f, "fecha_valor": fecha(g("fecha_valor")) or f,
                     "importe": round(imp, 2), "descripcion": desc, "comprobante": comp, "cuit": cuit if len(cuit) == 11 else "",
                     "codigo": str(g("codigo") or "").strip(), "depositante": str(g("depositante") or "").strip(),
                     "saldo": numero(g("saldo")) if "saldo" in mp else None})
    saldos = saldos_del_extracto(movs)
    return {"movimientos": movs, "errores": errores, "saldos": saldos}


def saldos_del_extracto(movs: list[dict]) -> dict:
    """Saldo de cierre de cada día. Detecta si el extracto viene en orden ascendente o descendente comprobando
    saldo[i] = saldo[i-1] + importe[i] (ascendente) o saldo[i-1] = saldo[i] + importe[i-1] (descendente)."""
    con_s = [m for m in movs if m.get("saldo") is not None]
    if len(con_s) < 2:
        return {m["fecha"]: m["saldo"] for m in con_s}
    asc = sum(1 for a, b in zip(con_s, con_s[1:]) if abs(a["saldo"] + b["importe"] - b["saldo"]) < 0.02)
    desc = sum(1 for a, b in zip(con_s, con_s[1:]) if abs(b["saldo"] + a["importe"] - a["saldo"]) < 0.02)
    orden = con_s if asc >= desc else list(reversed(con_s))
    out = {}
    for m in orden:  # el último del día en orden cronológico es el saldo de cierre
        out[m["fecha"]] = m["saldo"]
    return out


# ------------------------------------------------------------------ previa y grabación
def _tabla_de(nombre, contenido_b64):
    try:
        contenido = base64.b64decode(contenido_b64)
    except Exception:
        raise ValueError("El archivo no llegó bien (base64 inválido).") from None
    if len(contenido) > 25_000_000:
        raise ValueError("El archivo supera 25 MB.")
    return leer_tabla(nombre, contenido)


def previa(nombre: str, contenido_b64: str, cuenta: str = "", mapeo: dict | None = None, fila_encabezado: int | None = None,
           invertir: bool = False) -> dict:
    tabla = _tabla_de(nombre, contenido_b64)
    det = detectar(tabla) if not (mapeo and fila_encabezado is not None) else {
        "fila_encabezado": int(fila_encabezado), "columnas": tabla[int(fila_encabezado)], "mapeo": mapeo, "formato": "Mapeo manual"}
    if mapeo:
        det["mapeo"] = {k: v for k, v in mapeo.items() if v not in (None, "")}
    r = interpretar(tabla, det, cuenta or "?", invertir)
    movs = r["movimientos"]
    existentes = set()
    if cuenta and movs:
        ids = [m["uid"] for m in movs]
        for i in range(0, len(ids), 900):
            lote = ids[i:i + 900]
            existentes |= {x["uid"] for x in A.filas(f"SELECT uid FROM movimientos WHERE uid IN ({','.join('?' * len(lote))})", lote)}
    return {"formato": det["formato"], "fila_encabezado": det["fila_encabezado"], "columnas": det["columnas"], "mapeo": det["mapeo"],
            "campos": list(CAMPOS), "filas": len(movs), "nuevas": sum(1 for m in movs if m["uid"] not in existentes),
            "duplicadas": sum(1 for m in movs if m["uid"] in existentes), "errores": r["errores"][:30],
            "desde": min((m["fecha"] for m in movs), default=None), "hasta": max((m["fecha"] for m in movs), default=None),
            "creditos": round(sum(m["importe"] for m in movs if m["importe"] > 0), 2),
            "debitos": round(sum(m["importe"] for m in movs if m["importe"] < 0), 2),
            "saldos_dias": len(r["saldos"]), "muestra": movs[:15]}


def grabar(cuenta: str, movs: list[dict], saldos: dict, origen: str, archivo: str, formato: str, usuario: str) -> dict:
    ahora = A.ahora()
    ids = [m["uid"] for m in movs]
    existentes = set()
    for i in range(0, len(ids), 900):
        lote_ids = ids[i:i + 900]
        existentes |= {x["uid"] for x in A.filas(f"SELECT uid FROM movimientos WHERE uid IN ({','.join('?' * len(lote_ids))})", lote_ids)}
    nuevos = [m for m in movs if m["uid"] not in existentes]
    with A._lock, A.con() as c:
        cur = c.execute("INSERT INTO lotes(fecha, archivo, formato, cuenta, origen, filas, nuevas, duplicadas, desde, hasta, usuario) "
                        "VALUES(?,?,?,?,?,?,?,?,?,?,?)", (ahora, archivo, formato, cuenta, origen, len(movs), len(nuevos), len(movs) - len(nuevos),
                                                          min((m["fecha"] for m in movs), default=None),
                                                          max((m["fecha"] for m in movs), default=None), usuario))
        lote = cur.lastrowid
        c.executemany("INSERT OR IGNORE INTO movimientos(uid, cuenta, fecha, fecha_valor, importe, tipo, descripcion, desc_banco, cod_ib, "
                      "cod_banco, cuit, depositante, comprobante, cbu, origen, lote, alta) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      [(m["uid"], cuenta, m["fecha"], m.get("fecha_valor") or m["fecha"], m["importe"], m.get("tipo", "anteriores"),
                        m["descripcion"], m.get("desc_banco", ""), m.get("codigo", ""), "", m.get("cuit", ""), m.get("depositante", ""),
                        m.get("comprobante", ""), "", origen, lote, ahora) for m in nuevos])
        c.executemany("INSERT OR REPLACE INTO saldos(cuenta, fecha, origen, saldo, debitos, creditos, leido) VALUES(?,?,?,?,NULL,NULL,?)",
                      [(cuenta, f, origen, s, ahora) for f, s in saldos.items() if s is not None])
        if saldos:
            ult = max(saldos)
            c.execute("INSERT OR REPLACE INTO posicion VALUES(?,?,?,?,?,?,?,?,?)",
                      (cuenta, origen, saldos[ult], saldos[ult], saldos[ult], None, None, ult, ahora))
    return {"lote": lote, "filas": len(movs), "nuevas": len(nuevos), "duplicadas": len(movs) - len(nuevos), "saldos_dias": len(saldos)}


def importar(nombre: str, contenido_b64: str, cuenta: str, usuario: str, mapeo: dict | None = None, fila_encabezado: int | None = None,
             invertir: bool = False) -> dict:
    if not cuenta:
        raise ValueError("Elegí la cuenta bancaria a la que corresponde el extracto.")
    if not A.filas("SELECT id FROM cuentas WHERE id=?", (cuenta,)):
        raise ValueError("La cuenta bancaria no existe: creala primero en Conexión y configuración.")
    tabla = _tabla_de(nombre, contenido_b64)
    det = detectar(tabla) if not (mapeo and fila_encabezado is not None) else {
        "fila_encabezado": int(fila_encabezado), "columnas": tabla[int(fila_encabezado)], "mapeo": mapeo, "formato": "Mapeo manual"}
    if mapeo:
        det["mapeo"] = {k: v for k, v in mapeo.items() if v not in (None, "")}
    r = interpretar(tabla, det, cuenta, invertir)
    if not r["movimientos"]:
        raise ValueError("No se encontraron movimientos en el archivo." + (" " + "; ".join(r["errores"][:3]) if r["errores"] else ""))
    res = grabar(cuenta, r["movimientos"], r["saldos"], "archivo", nombre, det["formato"], usuario)
    return {**res, "formato": det["formato"], "errores": r["errores"][:30]}


def guardar_formato(nombre: str, columnas: list[str], mapeo: dict):
    """Guarda un mapeo de columnas como formato propio (se reconoce la próxima vez por los encabezados)."""
    cfg = A.config()
    propios = cfg.get("formatos_propios") or []
    propios = [p for p in propios if p["nombre"] != nombre] + [{"nombre": nombre, "columnas": [norm(c) for c in columnas], "mapeo": mapeo}]
    A.poner_config(formatos_propios=propios)
