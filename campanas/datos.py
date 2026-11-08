"""Datos de base del análisis por campaña: ventas por artículo (las que deja el recálculo en datos/costo/raw), clientes
(razón social, CUIT, sucursal) y granos recibidos por productor y cosecha (tickets de planta), leídos de Clarion y guardados
en datos/campanas. Todo se cachea por fecha de archivo para que las pantallas respondan rápido."""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import warnings

import numpy as np
import pandas as pd

import config as C
import nucleo as N

warnings.filterwarnings("ignore", message=".*pandas only supports SQLAlchemy.*")

RAW = N.TRABAJO / "costo" / "raw"
OUT = N.TRABAJO / "campanas"
OUT.mkdir(parents=True, exist_ok=True)
RUBROS = {1: "Fitosanitarios", 2: "Fertilizantes", 3: "Semillas", 4: "Varios", 5: "Combustibles"}
# especie de la semilla -> (cultivo, grupo de campaña)
ESPECIES = [("MZ", "Maíz", "gruesa"), ("SOJA", "Soja", "gruesa"), ("GIR", "Girasol", "gruesa"), ("HIBRIDOS", "Girasol", "gruesa"),
            ("SORGO", "Sorgo", "gruesa"), ("TRIGO", "Trigo", "fina"), ("CEBADA", "Cebada", "fina"), ("ALFALFA", "Pasturas", None)]
CEREALES = {19: "Maíz", 23: "Soja", 2300: "Soja", 2302: "Soja", 15: "Trigo", 1: "Girasol", 2: "Girasol", 22: "Sorgo", 11: "Cebada", 17: "Cebada"}
PARAM_DEF = {"fina_ini": 3, "gruesa_ini": 8, "fin": 2, "ajuste": True, "max_corrimiento": 1, "umbral_dias": 30}
_cache: dict = {}


def param() -> dict:
    p = OUT / "param.json"
    try:
        return {**PARAM_DEF, **json.loads(p.read_text(encoding="utf-8"))}
    except Exception:
        return dict(PARAM_DEF)


def guardar_param(b: dict) -> dict:
    p = param()
    for k in ("fina_ini", "gruesa_ini", "fin", "max_corrimiento", "umbral_dias"):
        if k in b:
            p[k] = int(b[k])
    if "ajuste" in b:
        p["ajuste"] = bool(b["ajuste"])
    if not (1 <= p["fina_ini"] < p["gruesa_ini"] <= 12 and 1 <= p["fin"] <= 12 and 0 <= p["max_corrimiento"] <= 2):
        raise ValueError("Ventanas inválidas: inicio de fina < inicio de gruesa ≤ 12; fin de gruesa entre 1 y 12.")
    (OUT / "param.json").write_text(json.dumps(p), encoding="utf-8")
    return p


def _mt(*ps):
    return tuple(p.stat().st_mtime if p.exists() else 0 for p in ps)


def ventas() -> pd.DataFrame:
    """Una fila por renglón de factura o nota de crédito de insumos, con rubro, línea de producto, especie y plaza."""
    fv, fa = RAW / "ventas.pkl", RAW / "articulos.pkl"
    k = _mt(fv, fa)
    if _cache.get("v_k") != k:
        v = pd.read_pickle(fv)[["fecha", "art", "cant", "usd", "costo_erp", "cond", "suc", "idcli"]].copy()
        a = pd.read_pickle(fa).drop_duplicates("art").set_index("art")
        v["rub"] = v.art.map(a.idrubro).fillna(0).astype(int)
        v = v[v.rub.isin(list(RUBROS))]
        v["fecha"] = pd.to_datetime(v.fecha)
        v["prod"] = v.art.map(a.producto).fillna("Sin línea").str.strip()
        v["articulo"] = v.art.map(a.articulo).fillna("").str.strip()
        v["costo"] = v.costo_erp.fillna(0)
        v["plaza"] = v.suc.map(C.S2P).fillna("Sin plaza asignada")
        v["cultivo"] = None; v["grupo_sem"] = None
        sem = v.rub == 3
        for pref, cult, gr in ESPECIES:
            m = sem & v["prod"].str.upper().str.startswith(pref) & v.cultivo.isna()
            v.loc[m, "cultivo"] = cult; v.loc[m, "grupo_sem"] = gr
        v.loc[sem & v.cultivo.isna(), "cultivo"] = "Otras semillas"
        v["cond"] = v.cond.where(v.cond.isin(["P", "T"]), "P")
        _cache["v"] = v.drop(columns=["costo_erp"]).reset_index(drop=True); _cache["v_k"] = k
    return _cache["v"]


def corte() -> pd.Timestamp:
    """Último día con ventas cargadas (la «fecha de hoy» del análisis)."""
    return ventas().fecha.max().normalize()


# ------------------------------------------------------------------ Clarion: clientes y granos recibidos
SQL_CLI = """SELECT IdCliente idcli, TRIM(Razon_Social) nombre, REPLACE(REPLACE(Nro_CUIT,'-',''),' ','') cuit, IdSucursal suc,
  IdLocalidad idloc, IdStatus st FROM clientes"""
SQL_LOC = "SELECT IdLocalidad idloc, TRIM(Descripcion) localidad FROM localidades"
SQL_TK = """SELECT Productor idcli, Cosecha cosecha, Cod_Cereal cer, DATE_FORMAT(Fecha,'%Y-%m') ym, IdSucursal suc,
  SUM(Kilos_Liquidacion) kg, SUM(Kilos_MHumedad) kg_mh, SUM(Kilos_MZarandeo) kg_mz,
  SUM(CASE WHEN PHumedad BETWEEN 5 AND 40 THEN PHumedad*Kilos_Liquidacion ELSE 0 END) hk,
  SUM(CASE WHEN PHumedad BETWEEN 5 AND 40 THEN Kilos_Liquidacion ELSE 0 END) kh, COUNT(*) n
FROM tickets WHERE IdStatus<>0 AND Tipo_Cbte IN ('TD','TIC') AND Fecha>='2014-01-01' GROUP BY 1,2,3,4,5"""


def leer_clarion() -> dict:
    """Relee clientes y granos recibidos de Clarion (necesita la VPN). Devuelve cuántas filas trajo."""
    from db import conectar
    cn = conectar()
    try:
        cli = pd.read_sql(SQL_CLI, cn); loc = pd.read_sql(SQL_LOC, cn); tk = pd.read_sql(SQL_TK, cn)
    finally:
        cn.close()
    cli = cli.merge(loc, on="idloc", how="left")
    cli.to_pickle(OUT / "clientes.pkl")
    tk["cultivo"] = tk.cer.map(CEREALES).fillna("Otros")
    tk.to_pickle(OUT / "granos.pkl")
    (OUT / "clarion.json").write_text(json.dumps({"leido": dt.datetime.now().isoformat(timespec="seconds"), "clientes": len(cli),
                                                  "granos": len(tk)}), encoding="utf-8")
    _cache.pop("cli_k", None); _cache.pop("tk_k", None)
    return {"clientes": len(cli), "granos_filas": len(tk), "kilos": float(tk.kg.sum())}


def estado_clarion() -> dict:
    try:
        return json.loads((OUT / "clarion.json").read_text(encoding="utf-8"))
    except Exception:
        return {"leido": None}


def clientes() -> pd.DataFrame:
    p = OUT / "clientes.pkl"
    if not p.exists():
        return pd.DataFrame(columns=["idcli", "nombre", "cuit", "suc", "localidad", "st"]).set_index("idcli")
    k = _mt(p)
    if _cache.get("cli_k") != k:
        _cache["cli"] = pd.read_pickle(p).drop_duplicates("idcli").set_index("idcli"); _cache["cli_k"] = k
    return _cache["cli"]


def granos() -> pd.DataFrame:
    p = OUT / "granos.pkl"
    if not p.exists():
        return pd.DataFrame(columns=["idcli", "cosecha", "cer", "ym", "suc", "kg", "kg_mh", "kg_mz", "hk", "kh", "n", "cultivo"])
    k = _mt(p)
    if _cache.get("tk_k") != k:
        t = pd.read_pickle(p)
        t["plaza"] = t.suc.map(C.S2P).fillna("Otras")
        t["cosecha"] = t.cosecha.astype(str).str.strip()
        _cache["tk"] = t; _cache["tk_k"] = k
    return _cache["tk"]


def nombre_cosecha(y: int) -> str:
    """Código de cosecha de Clarion para la campaña que empieza en el año y (2025 -> «2526»)."""
    return f"{y % 100:02d}{(y + 1) % 100:02d}"


# ------------------------------------------------------------------ series de mercado
def serie(sid: str) -> pd.Series:
    import mercado.fuentes as F
    k = ("s", sid)
    hoy = dt.date.today().isoformat()
    if _cache.get(k + ("d",)) != hoy:
        try:
            d = F.serie(sid, "2001-01-01")
        except Exception:
            d = []
        s = pd.Series({pd.Timestamp(f): float(v) for f, v in d}, dtype=float).sort_index() if d else pd.Series(dtype=float)
        _cache[k] = s; _cache[k + ("d",)] = hoy
    return _cache[k]


def geo() -> dict:
    import mercado.fuentes as F
    return {p: {"lat": g["lat"], "lon": g["lon"]} for p, g in F.PLAZAS_GEO.items()}
