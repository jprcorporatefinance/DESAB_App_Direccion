"""Central de Deudores del BCRA (API pública v1.0, sin clave): situación de cada cliente en el sistema financiero.

Por CUIT se consulta /Deudas (último período, por entidad: situación 1 a 6, monto en miles de $, días de atraso,
refinanciaciones, proceso judicial), /Deudas/Historicas (24 meses) y /Deudas/ChequesRechazados. Un 404 significa «sin
datos» (sin deuda o sin cheques). Se guarda en datos/campanas/deudores.sqlite y se refresca cada 30 días.
Situación: 1 normal · 2 riesgo bajo / seguimiento especial · 3 riesgo medio / con problemas · 4 riesgo alto / alto riesgo de
insolvencia · 5 irrecuperable · 6 irrecuperable por disposición técnica.
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
import threading
import time
import urllib.error

import pandas as pd

from . import datos as D

DB = D.OUT / "deudores.sqlite"
API = "https://api.bcra.gob.ar/centraldedeudores/v1.0"
ESTADO = {"corriendo": False, "hechos": 0, "total": 0, "errores": 0, "inicio": None, "fin": None, "ultimo_error": None}
SIT = {1: "Normal", 2: "Riesgo bajo", 3: "Riesgo medio", 4: "Riesgo alto", 5: "Irrecuperable", 6: "Irrecuperable (técnica)"}


def _db():
    c = sqlite3.connect(DB)
    c.execute("""CREATE TABLE IF NOT EXISTS deudor(cuit TEXT PRIMARY KEY, idcli INTEGER, denominacion TEXT, consultado TEXT,
                 periodo TEXT, sit_max INTEGER, monto REAL, entidades INTEGER, dias_atraso INTEGER, refinanciado INTEGER,
                 judicial INTEGER, peor_entidad TEXT, sit_max_12m INTEGER, sit_hace_12m INTEGER, monto_hace_12m REAL,
                 cheques_n INTEGER, cheques_monto REAL, cheques_impagos INTEGER, historia TEXT, error TEXT)""")
    return c


def _get(ruta: str):
    """GET a la API; 404 = sin datos (no se reintenta). Otros errores se reintentan dos veces."""
    import urllib.request
    import mercado.fuentes as F
    ult = None
    for i in range(3):
        try:
            req = urllib.request.Request(f"{API}/{ruta}", headers={"User-Agent": F.UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=40, context=F._CTX) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return None
            ult = e
        except Exception as e:  # noqa: BLE001
            ult = e
        time.sleep(2 * (i + 1))
    raise ult


def consultar(cuit: str, idcli: int | None = None) -> dict:
    r = {"cuit": cuit, "idcli": idcli, "consultado": dt.datetime.now().isoformat(timespec="seconds")}
    d = _get(f"Deudas/{cuit}")
    res = (d or {}).get("results") or {}
    r["denominacion"] = res.get("denominacion")
    per = (res.get("periodos") or [{}])[0] if res.get("periodos") else {}
    ents = per.get("entidades") or []
    r["periodo"] = per.get("periodo")
    r["sit_max"] = max((e.get("situacion") or 1 for e in ents), default=None)
    r["monto"] = sum(float(e.get("monto") or 0) for e in ents) if ents else 0.0
    r["entidades"] = len(ents)
    r["dias_atraso"] = max((int(e.get("diasAtrasoPago") or 0) for e in ents), default=0)
    r["refinanciado"] = int(any(e.get("refinanciaciones") for e in ents))
    r["judicial"] = int(any(e.get("procesoJud") or e.get("situacionJuridica") for e in ents))
    peor = max(ents, key=lambda e: (e.get("situacion") or 0, e.get("monto") or 0), default=None)
    r["peor_entidad"] = peor.get("entidad") if peor else None
    h = _get(f"Deudas/Historicas/{cuit}")
    hist = {}
    for p in ((h or {}).get("results") or {}).get("periodos") or []:
        es = p.get("entidades") or []
        hist[p["periodo"]] = {"sit": max((e.get("situacion") or 1 for e in es), default=None), "monto": sum(float(e.get("monto") or 0) for e in es)}
    ks = sorted(hist)
    r["historia"] = json.dumps(hist)
    r["sit_max_12m"] = max((hist[k]["sit"] or 0 for k in ks[-12:]), default=None) if ks else None
    r["sit_hace_12m"] = hist[ks[-13]]["sit"] if len(ks) >= 13 else None
    r["monto_hace_12m"] = hist[ks[-13]]["monto"] if len(ks) >= 13 else None
    ch = _get(f"Deudas/ChequesRechazados/{cuit}")
    n = m = imp = 0
    for cau in ((ch or {}).get("results") or {}).get("causales") or []:
        for ent in cau.get("entidades") or []:
            for d_ in ent.get("detalle") or []:
                n += 1; m += float(d_.get("monto") or 0)
                if not d_.get("fechaPago"):
                    imp += 1
    r.update({"cheques_n": n, "cheques_monto": m, "cheques_impagos": imp, "error": None})
    return r


def _guardar(r: dict):
    c = _db()
    cols = ["cuit", "idcli", "denominacion", "consultado", "periodo", "sit_max", "monto", "entidades", "dias_atraso", "refinanciado",
            "judicial", "peor_entidad", "sit_max_12m", "sit_hace_12m", "monto_hace_12m", "cheques_n", "cheques_monto", "cheques_impagos", "historia", "error"]
    c.execute(f"INSERT OR REPLACE INTO deudor({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", [r.get(k) for k in cols])
    c.commit(); c.close()


def candidatos(n: int = 600) -> pd.DataFrame:
    """Clientes a consultar: los n de mayor compra en las últimas tres campañas más todos los que compraron más de 10 mil USD."""
    v = D.ventas(); cli = D.clientes()
    if cli.empty:
        raise RuntimeError("Primero hay que leer los clientes de Clarion (botón «Releer Clarion»).")
    desde = D.corte() - pd.DateOffset(years=3)
    s = v[v.fecha >= desde].groupby("idcli").usd.sum().sort_values(ascending=False)
    ids = list(s.head(n).index) + list(s[s >= 10000].index)
    x = cli.reindex(pd.Index(ids).unique())
    x = x[x.cuit.astype(str).str.fullmatch(r"\d{11}")]
    return x.assign(compra_3a=s.reindex(x.index))


def actualizar(n: int = 600, dias: int = 30):
    if ESTADO["corriendo"]:
        return ESTADO
    x = candidatos(n)
    c = _db(); hechos = {r[0]: r[1] for r in c.execute("SELECT cuit, consultado FROM deudor WHERE error IS NULL")}; c.close()
    lim = (dt.datetime.now() - dt.timedelta(days=dias)).isoformat()
    pend = [(i, r.cuit) for i, r in x.iterrows() if hechos.get(r.cuit, "") < lim]
    ESTADO.update({"corriendo": True, "hechos": 0, "total": len(pend), "errores": 0, "inicio": dt.datetime.now().isoformat(timespec="seconds"),
                   "fin": None, "ultimo_error": None})

    def run():
        try:
            for idcli, cuit in pend:
                try:
                    _guardar(consultar(cuit, int(idcli)))
                except Exception as e:  # noqa: BLE001
                    ESTADO["errores"] += 1; ESTADO["ultimo_error"] = f"{type(e).__name__}: {str(e)[:150]}"
                    _guardar({"cuit": cuit, "idcli": int(idcli), "consultado": dt.datetime.now().isoformat(timespec="seconds"), "error": ESTADO["ultimo_error"]})
                ESTADO["hechos"] += 1
                time.sleep(0.35)          # cortesía con la API pública
        finally:
            ESTADO["corriendo"] = False; ESTADO["fin"] = dt.datetime.now().isoformat(timespec="seconds")
    threading.Thread(target=run, daemon=True).start()
    return ESTADO


def tabla() -> pd.DataFrame:
    if not DB.exists():
        return pd.DataFrame()
    c = _db()
    d = pd.read_sql("SELECT * FROM deudor WHERE error IS NULL", c)
    c.close()
    return d


def por_cliente() -> pd.DataFrame:
    d = tabla()
    if d.empty:
        return d
    return d.drop_duplicates("idcli").set_index("idcli")


def resumen() -> dict:
    d = tabla()
    if d.empty:
        return {"consultados": 0, "estado": ESTADO}
    d["sit"] = d.sit_max.fillna(0).astype(int)
    dist = d.groupby("sit").agg(n=("cuit", "size"), monto=("monto", "sum")).reset_index()
    emp = d[(d.sit_hace_12m.fillna(0) > 0) & (d.sit > d.sit_hace_12m.fillna(0))]
    return {"consultados": int(len(d)), "ultima": d.consultado.max(), "estado": ESTADO,
            "distribucion": [{"situacion": int(r.sit), "nombre": SIT.get(int(r.sit), "Sin deuda"), "clientes": int(r.n), "monto_miles": float(r.monto)} for r in dist.itertuples()],
            "empeoraron_12m": int(len(emp)), "con_cheques_rechazados": int((d.cheques_n.fillna(0) > 0).sum()),
            "con_cheques_impagos": int((d.cheques_impagos.fillna(0) > 0).sum()), "en_proceso_judicial": int(d.judicial.fillna(0).sum())}
