"""Impuestos · conciliación de retenciones y percepciones sufridas: lo que informa el agente (Mis Retenciones de ARCA,
padrones de ARBA, API Santa Fe, DGR Córdoba, SIRCREB, SIRTAC) contra lo que está en el mayor de cada cuenta.

Reemplaza las planillas «Desab. Composición cuentas retenciones / percepciones IIBB», «Control ret-perc tomadas» y
«Conciliación Retenciones SUSS». El mayor se lee del ERP en línea o se sube el «MAYOR DE CUENTA» exportado de Clarion.

Resultado: conciliados, «informado y no registrado» (pedir la registración a la sucursal), «registrado y no informado»
(reclamar al agente o revisar), y las reimputaciones cuando el importe está registrado en la cuenta de otra jurisdicción.
"""
from __future__ import annotations

import io
import re

import pandas as pd


def _tabla(contenido: bytes, nombre: str, clave: str) -> pd.DataFrame:
    """Lee xls/xlsx/csv y ubica la fila de encabezado que contiene «clave»."""
    if nombre.lower().endswith((".csv", ".txt")):
        texto = contenido.decode("utf-8", errors="ignore") if b"\xc3" in contenido[:4000] else contenido.decode("latin-1")
        sep = ";" if texto.count(";") > texto.count(",") else ","
        crudo = pd.read_csv(io.StringIO(texto), sep=sep, header=None, dtype=str)
    else:
        crudo = pd.read_excel(io.BytesIO(contenido), header=None, dtype=str)
    h = next((i for i in range(min(len(crudo), 30)) if any(clave.lower() in str(v).lower() for v in crudo.iloc[i])), 0)
    df = crudo.iloc[h + 1:].copy()
    df.columns = [str(c).strip() for c in crudo.iloc[h]]
    return df.dropna(how="all")


def _num(s) -> float:
    s = str(s).strip()
    if not s or s.lower() == "nan":
        return 0.0
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def _col(df, *nombres):
    for n in nombres:
        for c in df.columns:
            if n.lower() in c.lower():
                return c
    return None


def leer_externo(contenido: bytes, nombre: str) -> pd.DataFrame:
    """Mis Retenciones (ARCA) o un padrón provincial: CUIT del agente, fecha, certificado, importe, impuesto o régimen."""
    df = _tabla(contenido, nombre, "CUIT")
    c_cuit = _col(df, "CUIT Agente", "CUIT")
    c_den = _col(df, "Denominación", "Razón", "Agente")
    c_fecha = _col(df, "Fecha Ret", "Fecha")
    c_cert = _col(df, "Número Certificado", "Certificado", "Comprobante", "Constancia")
    c_imp = _col(df, "Importe Ret", "Importe", "Monto")
    c_reg = _col(df, "Descripción Régimen", "Régimen", "Regimen", "Impuesto")
    c_op = _col(df, "Descripción Operación", "Operación", "Tipo")
    out = pd.DataFrame({
        "cuit": df[c_cuit].astype(str).str.replace(r"\D", "", regex=True) if c_cuit else "",
        "agente": df[c_den] if c_den else "",
        "fecha": pd.to_datetime(df[c_fecha], dayfirst=True, errors="coerce") if c_fecha else pd.NaT,
        "certificado": df[c_cert].astype(str).str.replace(r"\D", "", regex=True).str.lstrip("0") if c_cert else "",
        "importe": df[c_imp].map(_num) if c_imp else 0.0,
        "regimen": df[c_reg] if c_reg else "",
        "operacion": df[c_op] if c_op else "",
    })
    return out[out.importe != 0].reset_index(drop=True)


def leer_mayor(contenido: bytes, nombre: str) -> pd.DataFrame:
    """«MAYOR DE CUENTA» exportado de Clarion (Fecha, Nº Asiento, Cbte., Descripción, Debe $, Haber $)."""
    df = _tabla(contenido, nombre, "Debe")
    c_desc = _col(df, "Descripci", "Concepto")
    out = pd.DataFrame({
        "fecha": pd.to_datetime(df[_col(df, "Fecha")], dayfirst=True, errors="coerce"),
        "nro": df[_col(df, "Asiento")] if _col(df, "Asiento") else "",
        "concepto": df[c_desc].astype(str) if c_desc else "",
        "debe": df[_col(df, "Debe $", "Debe")].map(_num),
        "haber": df[_col(df, "Haber $", "Haber")].map(_num),
        "cta": "",
    })
    out = out[~out.concepto.str.upper().str.startswith("SALDO ANTERIOR")]
    return out[(out.debe != 0) | (out.haber != 0)].reset_index(drop=True)


def conciliar(externo: pd.DataFrame, mayor: pd.DataFrame, tolerancia: float = 1.0, dias: int = 45) -> dict:
    """Empareja primero por número de certificado dentro del concepto del asiento, después por importe y fecha cercana."""
    M = mayor.copy()
    M["neto"] = M.debe - M.haber
    M["usado"] = False
    E = externo.copy()
    E["match"] = None
    conceptos = M.concepto.fillna("").str.replace(r"\D", " ", regex=True)
    for i, e in E.iterrows():
        cert = str(e.certificado or "")
        cand = M.index[~M.usado & (cert != "") & (len(cert) >= 4) & conceptos.str.contains(rf"\b0*{re.escape(cert)}\b", regex=True)] if cert else []
        cand = [k for k in cand if abs(M.at[k, "neto"] - e.importe) <= tolerancia]
        if not cand:
            cerca = M.index[~M.usado & ((M.neto - e.importe).abs() <= tolerancia)]
            if pd.notna(e.fecha):
                cerca = [k for k in cerca if pd.isna(M.at[k, "fecha"]) or abs((M.at[k, "fecha"] - e.fecha).days) <= dias]
            cand = list(cerca)
        if cand:
            k = cand[0]
            M.at[k, "usado"] = True
            E.at[i, "match"] = k
    solo_ext = E[E.match.isna()]
    solo_may = M[~M.usado]
    return {
        "resumen": {"informado": float(E.importe.sum()), "registrado": float(M.neto.sum()), "conciliados": int(E.match.notna().sum()),
                    "informado_no_registrado": float(solo_ext.importe.sum()), "n_informado_no_registrado": int(len(solo_ext)),
                    "registrado_no_informado": float(solo_may.neto.sum()), "n_registrado_no_informado": int(len(solo_may)),
                    "diferencia": float(E.importe.sum() - M.neto.sum())},
        "informado_no_registrado": solo_ext.drop(columns=["match"]).assign(fecha=lambda d: d.fecha.astype(str).str[:10]).to_dict("records"),
        "registrado_no_informado": solo_may.drop(columns=["usado"]).assign(fecha=lambda d: d.fecha.astype(str).str[:10]).to_dict("records"),
    }


def reimputaciones(resultados: dict, nombres: dict | None = None) -> list[dict]:
    """Cruza lo «informado y no registrado» de una cuenta con lo «registrado y no informado» de otra por el mismo importe:
    es un comprobante cargado en la jurisdicción equivocada. resultados = {cuenta: conciliar(...)}"""
    movs, usados = [], set()
    for cta_ok, r in resultados.items():
        for e in r["informado_no_registrado"]:
            for cta_mal, r2 in resultados.items():
                if cta_mal == cta_ok:
                    continue
                for k, m in enumerate(r2["registrado_no_informado"]):
                    if (cta_mal, k) in usados or abs(m["neto"] - e["importe"]) > 1.0:
                        continue
                    usados.add((cta_mal, k))
                    movs.append({"cuenta_correcta": cta_ok, "cuenta_actual": cta_mal, "importe": e["importe"],
                                 "nombre_correcta": (nombres or {}).get(cta_ok, ""), "nombre_actual": (nombres or {}).get(cta_mal, ""),
                                 "detalle": f"{e.get('agente', '')} cert. {e.get('certificado', '')} del {e.get('fecha', '')}"})
                    break
                else:
                    continue
                break
    return movs
