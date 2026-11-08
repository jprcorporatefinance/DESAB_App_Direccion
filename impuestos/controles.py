"""Impuestos · controles de consistencia: que lo que sale de Clarion, lo que ve ARCA y lo que se presenta digan lo mismo.

1. Libro IVA Digital (los TXT que genera Clarion) contra «Mis Comprobantes» de ARCA, comprobante por comprobante:
   lo emitido que no está en el libro, lo que está en el libro y ARCA no tiene, y las diferencias de importe.
2. Libro IVA contra la DDJJ: el IVA de las alícuotas del libro contra el débito y el crédito declarados, mes a mes.
3. SIFERE contra la liquidación: lo importado como deducción en el Convenio contra las retenciones, percepciones y
   bancarias de la planilla (o del mayor).
Formato de los TXT: RG 4597 (Libro de IVA Digital), importes con 13 enteros y 2 decimales sin separador.
"""
from __future__ import annotations

import io

import pandas as pd

from . import historico as H

_V_CBTE = [("fecha", 8), ("tipo", 3), ("pv", 5), ("nro", 20), ("nro_hasta", 20), ("cod_doc", 2), ("doc", 20), ("nombre", 30), ("total", 15),
           ("no_gravado", 15), ("perc_no_cat", 15), ("exentas", 15), ("perc_nac", 15), ("perc_iibb", 15), ("perc_mun", 15), ("internos", 15),
           ("moneda", 3), ("tc", 10), ("cant_alic", 1), ("cod_op", 1), ("otros", 15), ("vto", 8)]
_C_CBTE = [("fecha", 8), ("tipo", 3), ("pv", 5), ("nro", 20), ("despacho", 16), ("cod_doc", 2), ("doc", 20), ("nombre", 30), ("total", 15),
           ("no_gravado", 15), ("exentas", 15), ("perc_iva", 15), ("perc_nac", 15), ("perc_iibb", 15), ("perc_mun", 15), ("internos", 15),
           ("moneda", 3), ("tc", 10), ("cant_alic", 1), ("cod_op", 1), ("cf_computable", 15), ("otros", 15)]
_V_ALIC = [("tipo", 3), ("pv", 5), ("nro", 20), ("neto", 15), ("alic", 4), ("iva", 15)]
_C_ALIC = [("tipo", 3), ("pv", 5), ("nro", 20), ("cod_doc", 2), ("doc", 20), ("neto", 15), ("alic", 4), ("iva", 15)]
_IMPORTES = {"total", "no_gravado", "perc_no_cat", "exentas", "perc_nac", "perc_iibb", "perc_mun", "internos", "otros", "perc_iva", "cf_computable", "neto", "iva"}
_NC = {3, 8, 13, 53, 203, 208, 213, 112, 113, 114}   # notas de crédito: restan


def _ancho(contenido: bytes, campos) -> pd.DataFrame:
    filas = []
    for linea in contenido.decode("latin-1").splitlines():
        if len(linea.strip()) < 30:
            continue
        r, p = {}, 0
        for n, w in campos:
            r[n] = linea[p:p + w]; p += w
        filas.append(r)
    df = pd.DataFrame(filas)
    for c in df.columns:
        if c in _IMPORTES:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0) / 100
        elif c in ("tipo", "pv", "nro", "nro_hasta"):
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)
        elif c == "tc":
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0) / 1e6
        elif c in ("nombre", "denom_corredor"):
            df[c] = df[c].str.rstrip()   # se respeta un espacio inicial para poder reescribir el TXT idéntico
        else:
            df[c] = df[c].str.strip()
    return df


def leer_libro(cbte: bytes, alicuotas: bytes | None, lado: str) -> pd.DataFrame:
    """lado: «ventas» o «compras». Devuelve un comprobante por fila con su total y su IVA (en pesos)."""
    d = _ancho(cbte, _V_CBTE if lado == "ventas" else _C_CBTE)
    d["iva"] = 0.0
    if alicuotas:
        a = _ancho(alicuotas, _V_ALIC if lado == "ventas" else _C_ALIC)
        iva = a.groupby(["tipo", "pv", "nro"]).iva.sum()
        d = d.join(iva.rename("iva_a"), on=["tipo", "pv", "nro"])
        d["iva"] = d.iva_a.fillna(0); d = d.drop(columns="iva_a")
    return d   # importes tal como están en el TXT (la moneda y el tipo de cambio quedan en columnas aparte)


def leer_mis_comprobantes(contenido: bytes, nombre: str) -> pd.DataFrame:
    """Export de «Mis Comprobantes» (emitidos o recibidos) de ARCA, xlsx o csv."""
    if nombre.lower().endswith((".csv", ".txt")):
        crudo = pd.read_csv(io.BytesIO(contenido), sep=None, engine="python", header=None, dtype=str, encoding="latin-1")
    else:
        crudo = pd.read_excel(io.BytesIO(contenido), header=None, dtype=str)
    h = next(i for i in range(min(len(crudo), 15)) if any("Punto de Venta" in str(v) or "Punto de venta" in str(v) for v in crudo.iloc[i]))
    df = crudo.iloc[h + 1:].copy(); df.columns = [str(c).strip() for c in crudo.iloc[h]]
    col = lambda *n: next((c for c in df.columns for x in n if x.lower() in c.lower()), None)
    num = lambda s: pd.to_numeric(s.astype(str).str.replace(",", ".", regex=False), errors="coerce").fillna(0)
    tc = 1.0   # se comparan los importes tal como los informa ARCA
    out = pd.DataFrame({
        "fecha": pd.to_datetime(df[col("Fecha")], errors="coerce").dt.strftime("%Y-%m-%d"),
        "tipo": pd.to_numeric(df[col("Tipo")].astype(str).str.extract(r"^(\d+)")[0], errors="coerce"),
        "pv": pd.to_numeric(df[col("Punto de Venta")], errors="coerce"),
        "nro": pd.to_numeric(df[col("Número Desde", "Numero Desde", "Número")], errors="coerce"),
        "doc": df[col("Nro. Doc", "Doc. Receptor", "Doc. Emisor")].astype(str).str.replace(r"\D", "", regex=True) if col("Nro. Doc", "Doc. Receptor", "Doc. Emisor") else "",
        "nombre": df[col("Denominación", "Denominaci")] if col("Denominación", "Denominaci") else "",
        "total": num(df[col("Imp. Total")]) * tc,
        "iva": num(df[col("IVA", "Total IVA")]) * tc if col("IVA", "Total IVA") else 0.0,
        "moneda": df[col("Moneda")].astype(str).str.strip() if col("Moneda") else "",
    })
    out = out.dropna(subset=["tipo", "pv", "nro"])
    out[["tipo", "pv", "nro"]] = out[["tipo", "pv", "nro"]].astype(int)
    return out


def cruzar_libro(libro: pd.DataFrame, arca: pd.DataFrame, tolerancia: float = 1.0) -> dict:
    """Comprobante por comprobante (tipo, punto de venta, número). Sólo compara los puntos de venta que trae el archivo de ARCA."""
    pvs = set(arca.pv.unique())
    L = libro[libro.pv.isin(pvs)] if len(pvs) < 50 else libro
    k = ["tipo", "pv", "nro"]
    m = L.merge(arca, on=k, how="outer", suffixes=("_libro", "_arca"), indicator=True)
    solo_arca = m[m._merge == "right_only"]
    solo_libro = m[m._merge == "left_only"]
    ambos = m[m._merge == "both"].copy()
    ambos["dif_total"] = ambos.total_libro - ambos.total_arca
    difs = ambos[ambos.dif_total.abs() > tolerancia]
    if "moneda_libro" in ambos and "moneda_arca" in ambos:
        mon = ambos[(ambos.moneda_libro.isin(["DOL", "060"])) & (~ambos.moneda_arca.str.upper().isin(["DOL", "USD", "U$S", "060"]))]
    else:
        mon = ambos.iloc[0:0]
    def recs(d, cols):
        return d[[c for c in cols if c in d.columns]].head(500).to_dict("records")
    return {"resumen": {"puntos_de_venta": sorted(int(x) for x in pvs), "libro": int(len(L)), "arca": int(len(arca)), "coinciden": int(len(ambos) - len(difs)),
                        "con_diferencia": int(len(difs)), "solo_arca": int(len(solo_arca)), "solo_libro": int(len(solo_libro)),
                        "total_libro": float(L.total.sum()), "total_arca": float(arca.total.sum()),
                        "moneda_distinta": int(len(mon)),
                        "estado": "ok" if not len(difs) and not len(solo_arca) and not len(solo_libro) and not len(mon) else "diferencias"},
            "moneda_distinta": recs(mon, ["tipo", "pv", "nro", "nombre_libro", "moneda_libro", "tc", "moneda_arca", "total_libro", "total_arca"]),
            "solo_arca": recs(solo_arca, ["fecha_arca", "tipo", "pv", "nro", "nombre_arca", "total_arca"]),
            "solo_libro": recs(solo_libro, ["fecha_libro", "tipo", "pv", "nro", "nombre_libro", "total_libro"]),
            "con_diferencia": recs(difs, ["tipo", "pv", "nro", "nombre_libro", "total_libro", "total_arca", "dif_total"])}


def mensuales(tolerancia: float = 1000.0) -> list[dict]:
    """Controles que salen del histórico importado, mes a mes."""
    out = []
    for per, r in sorted(H.leer_todo().items()):
        iva, lib = r.get("iva") or {}, r.get("libro_iva") or {}
        if iva.get("df") is not None and lib.get("ventas_iva") is not None:
            d = lib["ventas_iva"] - iva["df"]
            out.append({"periodo": per, "control": "Libro IVA Ventas contra débito fiscal de la DDJJ", "a": lib["ventas_iva"], "b": iva["df"], "dif": d,
                        "estado": "ok" if abs(d) <= tolerancia else "diferencia", "nota": "el libro incluye la cuenta y orden, que la DDJJ resta" if abs(d) > tolerancia else ""})
        if iva.get("cf") is not None and lib.get("compras_iva") is not None:
            d = lib["compras_iva"] - iva["cf"]
            out.append({"periodo": per, "control": "Libro IVA Compras contra crédito fiscal de la DDJJ", "a": lib["compras_iva"], "b": iva["cf"], "dif": d,
                        "estado": "ok" if abs(d) <= tolerancia else "diferencia", "nota": ""})
        sif, ib = r.get("sifere") or {}, (r.get("iibb") or {}).get("jur") or {}
        for tipo, nom in (("ret", "retenciones"), ("perc", "percepciones"), ("banc", "bancarias")):
            for j, v in (sif.get(tipo) or {}).items():
                if j in ib:
                    p = ib[j].get(tipo) or 0.0
                    out.append({"periodo": per, "control": f"SIFERE {nom} {j} contra la liquidación", "a": v, "b": p, "dif": v - p,
                                "estado": "ok" if abs(v - p) <= tolerancia else "diferencia", "nota": ""})
    return out
