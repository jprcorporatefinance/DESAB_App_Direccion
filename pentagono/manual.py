"""Manual de la Dirección · motor de datos.

Reúne, por capítulo, las cifras que el manual explica. Reusa lo que la plataforma ya calcula (métricas de Clarion en desab_bi,
serie del Pentágono, Rentabilidad, cierre RT 54, mercado y A3) y agrega lo que faltaba:

  C1 macro      series mensuales largas de cada variable y su resumen por ejercicio (devaluación, inflación local y de EE. UU.,
                tipo de cambio real, tasas en pesos TNA → TEA, tasa en USD, EMBI, REM, dólar futuro, Brasil).
  C3 remedicion la remedición en pesos por pieza contable, mes, sucursal, proveedor y cliente para todos los ejercicios (Clarion),
                con la tenencia y la remedición en dólares por el método temporal (cierre RT 54) al lado.
  C4 cobertura  backtest del dólar futuro por ejercicio: teórico (A3500/TC de cierre y BADLAR o TAMAR) desde EJ15 y real con los
                ajustes de A3 desde oct-24; renovación mensual contra una sola posición larga; REM contra tasa implícita.

Cada capítulo queda en pentagono/datos/manual/<capitulo>.json. Se regenera con
    python -m pentagono.manual [--capitulo X] [--sin-base] [--auto]
(--sin-base: no consulta Clarion y reusa la extracción guardada). Las series de FRED y del BCRA se bajan sin clave.
"""
from __future__ import annotations

import datetime as dt
import io
import json
import math
import pathlib
import sqlite3
import sys

import numpy as np
import pandas as pd

AQUI = pathlib.Path(__file__).resolve().parent
DIR = AQUI / "datos" / "manual"
CAPITULOS = ("macro", "remedicion", "cobertura", "balance", "capital", "roic", "dinamica", "granos", "otras", "riesgo")
EJ0 = 2011


def ej_de(ym: str) -> int:
    return int(ym[:4]) + (int(ym[5:7]) >= 7)


def _f(x, d=6):
    try:
        x = float(x)
        return None if math.isnan(x) or math.isinf(x) else round(x, d)
    except Exception:
        return None


def _bi():
    from . import motor as M
    return M.BI


def _guardar(nombre: str, d: dict):
    DIR.mkdir(parents=True, exist_ok=True)
    d["generado"] = dt.datetime.now().isoformat(timespec="seconds")
    p = DIR / f"{nombre}.json"
    t = p.with_suffix(".tmp")
    t.write_text(json.dumps(d, ensure_ascii=False, default=lambda o: None, allow_nan=False), encoding="utf-8")
    t.replace(p)
    return d


def leer(nombre: str) -> dict:
    p = DIR / f"{nombre}.json"
    if not p.exists():
        raise FileNotFoundError(f"El capítulo «{nombre}» todavía no se generó: tocá «Recalcular».")
    return json.loads(p.read_text(encoding="utf-8"))


# ====================================================================== fuentes externas (con caché local)
def _http(url: str, binario=False, timeout=90):
    from mercado import fuentes as F
    return F.http(url, binario=binario, timeout=timeout)


def _fred(sid: str) -> pd.Series:
    """Serie de FRED (Reserva Federal de St. Louis) por su CSV público, mensualizada con el promedio del mes.
    Caché en datos/manual/fred_<id>.csv: si FRED no responde se usa lo último bajado."""
    cache = DIR / f"fred_{sid}.csv"
    try:
        txt = _http(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", timeout=60)
        DIR.mkdir(parents=True, exist_ok=True)
        cache.write_text(txt, encoding="utf-8")
    except Exception:
        if not cache.exists():
            return pd.Series(dtype=float)
        txt = cache.read_text(encoding="utf-8")
    d = pd.read_csv(io.StringIO(txt))
    d.columns = ["fecha", "v"]
    d["v"] = pd.to_numeric(d["v"], errors="coerce")
    d = d.dropna()
    d["ym"] = d["fecha"].astype(str).str[:7]
    return d.groupby("ym")["v"].mean()


def _itcr_largo() -> pd.DataFrame:
    """ITCRM, bilateral con Brasil y con EE. UU. del BCRA (base 17-12-15 = 100), toda la historia, último dato de cada mes."""
    cache = DIR / "itcrm.csv"
    try:
        b = _http("https://www.bcra.gob.ar/Pdfs/PublicacionesEstadisticas/ITCRMSerie.xlsx", binario=True, timeout=180)
        d = pd.read_excel(io.BytesIO(b), sheet_name=0, header=1)
        d = d.rename(columns={d.columns[0]: "fecha"})
        d = d[pd.to_datetime(d["fecha"], errors="coerce").notna()].copy()
        d["ym"] = pd.to_datetime(d["fecha"]).dt.strftime("%Y-%m")
        col = [c for c in d.columns if str(c).strip().upper() == "ITCRM"][0]
        bra = [c for c in d.columns if "Brasil" in str(c)][0]
        usa = [c for c in d.columns if "Estados Unidos" in str(c)][0]
        out = d.groupby("ym").last()[[col, bra, usa]]
        out.columns = ["itcrm", "itcrb_brasil", "itcrb_eeuu"]
        out = out.apply(pd.to_numeric, errors="coerce")
        DIR.mkdir(parents=True, exist_ok=True)
        out.to_csv(cache)
        return out
    except Exception:
        return pd.read_csv(cache, index_col=0) if cache.exists() else pd.DataFrame()


def _mercado(sid: str) -> pd.Series:
    from mercado import fuentes as F
    pts = F.serie(sid)
    if not pts:
        return pd.Series(dtype=float)
    s = pd.Series({f: v for f, v in pts}, dtype=float)
    s.index = pd.Index([str(i)[:7] for i in s.index])
    return s


def _dlr_implicita() -> pd.DataFrame:
    """Tasa implícita (TNA) del dólar futuro de A3 a ~6 y ~12 meses, último día de cada mes. Fuente: ajustes de A3 en granos.sqlite."""
    import nucleo as N
    p = N.TRABAJO / "granos.sqlite"
    if not p.exists():
        return pd.DataFrame()
    with sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True) as c:
        d = pd.read_sql("SELECT fecha, simbolo, ajuste, tasa_implicita FROM ajustes WHERE segmento='Monedas' AND tipo='FUT' "
                        "AND simbolo GLOB 'DLR[0-9]*'", c)
    if d.empty:
        return d
    d["venc"] = pd.to_datetime(d.simbolo.str[3:5] + "/01/" + d.simbolo.str[5:9]) + pd.offsets.MonthEnd(0)
    d["dias"] = (d.venc - pd.to_datetime(d.fecha)).dt.days
    d["ym"] = d.fecha.str[:7]
    ult = d.groupby("ym").fecha.max()
    d = d[d.fecha.isin(ult.values) & d.tasa_implicita.notna() & (d.dias > 20)]
    out = {}
    for ym, g in d.groupby("ym"):
        r = {}
        for k, objetivo in (("tna_6m", 182), ("tna_12m", 365)):
            x = g.iloc[(g.dias - objetivo).abs().argsort()[:1]]
            r[k] = float(x.tasa_implicita.iloc[0]) / 100
            r[k + "_dias"] = int(x.dias.iloc[0])
        out[ym] = r
    return pd.DataFrame(out).T


# ====================================================================== C1 · macro
TEA = lambda tna, dias=30: (1 + tna * dias / 365) ** (365 / dias) - 1 if tna is not None and not pd.isna(tna) else None


def macro() -> dict:
    BI = _bi()
    M = pd.read_csv(BI / "metricas" / "metricas_mensuales.csv", sep=";").set_index("mes")
    meses = [m for m in M.index if m >= "2010-01"]
    inf = pd.read_csv(BI / "macro" / "inflacion_largo.csv").set_index("mes").valor / 100
    bad = pd.read_csv(BI / "macro" / "badlar_largo.csv").set_index("mes").valor / 100
    emb = pd.read_csv(BI / "macro" / "riesgo_pais_largo.csv").set_index("mes").valor
    blue = pd.read_csv(BI / "macro" / "blue_largo.csv").set_index("mes").valor
    tamar = _mercado("bcra_tamar").groupby(level=0).mean() / 100
    a3500 = _mercado("bcra_tc_mayorista").groupby(level=0).last()
    rem_tc = _mercado("rem_tc_12m").groupby(level=0).last()
    rem_inf = _mercado("bcra_rem_inflacion_12m").groupby(level=0).last() / 100
    cpi = _fred("CPIAUCSL")
    tb3 = _fred("DTB3") / 100
    ust10 = _fred("DGS10") / 100
    brl = _fred("DEXBZUS")
    itcr = _itcr_largo()
    dlr = _dlr_implicita()
    pi_us = (cpi / cpi.shift(1) - 1)

    filas = []
    for m in meses:
        tcc = M.tc_cierre.get(m)
        r = {"ym": m, "ej": ej_de(m),
             "tc_cierre": _f(tcc, 4), "tc_ref": _f(M.tc_referencia.get(m), 4), "a3500": _f(a3500.get(m), 4), "blue": _f(blue.get(m), 2),
             "infl_ar": _f(inf.get(m)), "infl_us": _f(pi_us.get(m)),
             "badlar_tna": _f(bad.get(m)), "tamar_tna": _f(tamar.get(m)), "tb3": _f(tb3.get(m)), "ust10": _f(ust10.get(m)),
             "embi_pb": _f(emb.get(m), 1), "rem_tc_12m": _f(rem_tc.get(m), 2), "rem_infl_12m": _f(rem_inf.get(m)),
             "brl_usd": _f(brl.get(m), 4)}
        if not itcr.empty and m in itcr.index:
            r.update({k: _f(itcr.loc[m, k], 3) for k in ("itcrm", "itcrb_brasil", "itcrb_eeuu")})
        if not dlr.empty and m in dlr.index:
            r.update({k: _f(dlr.loc[m, k]) for k in ("tna_6m", "tna_12m")})
        tasa = r["tamar_tna"] if r["tamar_tna"] is not None else r["badlar_tna"]
        r["tasa_pesos_tna"], r["tasa_pesos_fuente"] = tasa, ("TAMAR" if r["tamar_tna"] is not None else "BADLAR" if tasa is not None else None)
        r["tasa_pesos_tea"] = _f(TEA(tasa)) if tasa is not None else None
        base = r["a3500"] or tcc
        r["rem_dev_12m"] = _f(r["rem_tc_12m"] / base - 1) if r["rem_tc_12m"] and base else None
        filas.append(r)
    D = pd.DataFrame(filas).set_index("ym")
    # índice de tipo de cambio real propio: TC de cierre × precios de EE. UU. ÷ precios de Argentina (base jun-2026 = 1)
    ipc_ar = (1 + D.infl_ar.astype(float).fillna(0)).cumprod()
    ipc_us = (1 + D.infl_us.astype(float).fillna(0)).cumprod()
    tcr = D.tc_cierre * ipc_us / ipc_ar
    if "2026-06" in tcr.index:
        tcr = tcr / tcr["2026-06"]
    D["tcr"] = tcr
    for i, m in enumerate(D.index):
        filas[i]["tcr"] = _f(D.tcr.get(m))

    # ---- resumen por ejercicio
    ejs = []
    for e in sorted(D.ej.unique()):
        x = D[D.ej == e]
        if len(x) < 2 or e < EJ0:
            continue
        ini = f"{e - 1}-06"
        e0 = D.tc_cierre.get(ini)
        fin = x.index[-1]
        e1 = D.tc_cierre.get(fin)
        n = len(x)
        d = e1 / e0 - 1 if e0 and e1 else None
        pa = float((1 + x.infl_ar.dropna()).prod() - 1) if x.infl_ar.notna().any() else None
        pu = float((1 + x.infl_us.dropna()).prod() - 1) if x.infl_us.notna().any() else None
        dq = (1 + d) * (1 + pu) / (1 + pa) - 1 if None not in (d, pa, pu) else None
        tasa_m = x.tasa_pesos_tna.dropna()
        i_ars = float(np.prod(1 + tasa_m * 30 / 365) ** (len(x) / len(tasa_m)) - 1) if len(tasa_m) else None   # capitaliza mes a mes
        rf = float(x.tb3.dropna().mean()) if x.tb3.notna().any() else None
        embi = float(x.embi_pb.dropna().mean()) / 1e4 if x.embi_pb.notna().any() else None
        carry = (1 + i_ars) / (1 + d) - 1 if i_ars is not None and d is not None else None
        rem0 = D.rem_dev_12m.get(ini)
        r_real = (1 + i_ars) / (1 + pa) - 1 if i_ars is not None and pa is not None else None
        ejs.append({"ej": int(e), "meses": n, "hasta": fin, "tc_ini": _f(e0, 4), "tc_fin": _f(e1, 4), "devaluacion": _f(d), "infl_ar": _f(pa), "infl_us": _f(pu),
                    "tcr_var": _f(dq), "tasa_pesos": _f(i_ars), "tasa_pesos_fuente": x.tasa_pesos_fuente.dropna().iloc[-1] if x.tasa_pesos_fuente.notna().any() else None,
                    "tasa_real_pesos": _f(r_real), "rf_usd": _f(rf), "embi": _f(embi), "tasa_usd_arg": _f((rf or 0) + (embi or 0)) if rf is not None and embi is not None else None,
                    "carry_pesos_usd": _f(carry), "rem_dev_esperada": _f(rem0), "rem_vs_real": _f(d - rem0) if d is not None and rem0 is not None else None,
                    "itcrb_brasil_var": _f(x.itcrb_brasil.dropna().iloc[-1] / D.itcrb_brasil.get(ini) - 1) if "itcrb_brasil" in x and x.itcrb_brasil.notna().any() and D.itcrb_brasil.get(ini) else None,
                    "brl_var": _f(x.brl_usd.dropna().iloc[-1] / D.brl_usd.get(ini) - 1) if x.brl_usd.notna().any() and D.brl_usd.get(ini) else None,
                    "brecha_fin": _f(x.blue.dropna().iloc[-1] / e1 - 1) if x.blue.notna().any() and e1 else None})
    fuentes = {
        "tc_cierre": "DESAB: mediana de los últimos 7 días del mes de las cotizaciones de Clarion (regla 5); sigue al BNA/A3500.",
        "a3500": "BCRA, Comunicación A 3500 (dólar mayorista de referencia), API de estadísticas v4.0, variable 5.",
        "infl_ar": "IPC nacional nivel general (INDEC), variación mensual; vía BCRA (variable 27). Para la contabilidad RT 54: índice FACPCE (IPC empalmado con IPIM).",
        "infl_us": "CPI-U de EE. UU. (BLS), serie CPIAUCSL de FRED (desestacionalizada; la suma de 12 meses coincide con la interanual).",
        "badlar_tna": "BADLAR bancos privados, TNA de plazo fijo de más de 1 M$ a 30–35 días (BCRA, variable 7). Nominal.",
        "tamar_tna": "TAMAR bancos privados, TNA de plazo fijo mayorista de más de 1.000 M$ a 30–35 días (BCRA, variable 44, desde oct-24). Nominal.",
        "tb3": "Letra del Tesoro de EE. UU. a 3 meses (FRED DTB3), base de descuento anual: tasa libre de riesgo de corto plazo.",
        "ust10": "Bono del Tesoro de EE. UU. a 10 años (FRED DGS10): Rf del WACC.",
        "embi_pb": "EMBI Argentina (JP Morgan), puntos básicos sobre el Tesoro de EE. UU.: es un sobretasa en DÓLARES.",
        "rem_tc_12m": "REM del BCRA: mediana del dólar mayorista esperado a 12 meses (Excel histórico de la encuesta, no está en la API).",
        "tna_6m": "A3 Mercados: tasa implícita (TNA) del dólar futuro DLR al vencimiento más cercano a 6 y 12 meses, ajuste del último día del mes.",
        "itcrm": "BCRA: índice de tipo de cambio real multilateral y bilateral con Brasil y con EE. UU. (base 17-12-15 = 100).",
        "brl_usd": "Reales por dólar (FRED DEXBZUS).",
        "blue": "Dólar libre (venta), ArgentinaDatos.",
    }
    return _guardar("macro", {"meses": filas, "ejercicios": ejs, "fuentes": fuentes,
                              "nota": "TNA = tasa nominal anual que publica el BCRA para el plazo de 30–35 días. TEA = (1 + TNA × 30/365)^(365/30) − 1."})


# ====================================================================== C3 · remedición en pesos
CTAS_REM = ["410110001", "410110002", "410110003", "510603005", "410602003"]


def pieza(cta: str, concepto: str = "") -> str:
    c = (concepto or "").upper()
    if cta.startswith("510603005005") or "RECPA" in c:
        return "RECPAM"
    if cta.startswith("510603005003") or cta.startswith("510603005004") or "REEXPRES" in c:
        return "Saldos en USD llevados al cambio de cierre"
    if cta.startswith("510603005"):
        return "Diferencia de cambio de compras (proveedores)"
    if cta.startswith("410110001") or cta.startswith("410110002"):
        return "Diferencia de cambio de ventas (clientes)"
    if cta.startswith("410110003"):
        return "Exposición de valores cobrados"
    if cta.startswith("410602003"):
        return "Exposición de mercadería y combustible"
    return "Otras"


PIEZAS = ["Diferencia de cambio de compras (proveedores)", "Diferencia de cambio de ventas (clientes)", "Saldos en USD llevados al cambio de cierre",
          "RECPAM", "Exposición de mercadería y combustible", "Exposición de valores cobrados", "Otras"]
FORMULA = {
    "Diferencia de cambio de compras (proveedores)": "−Σ factura USD × (1 − E_factura ÷ E_pago): nota de débito del proveedor por la suba del dólar entre la factura y el pago.",
    "Diferencia de cambio de ventas (clientes)": "+Σ factura USD × (1 − E_factura ÷ E_cobro): nota de débito al cliente por la suba del dólar entre la factura y el cobro.",
    "Saldos en USD llevados al cambio de cierre": "−(deuda USD − créditos USD) × (1 − E_libros ÷ E_cierre): los saldos abiertos al 30/06 al dólar de cierre.",
    "RECPAM": "−N × π_AR ÷ E: pérdida de poder adquisitivo de la posición monetaria neta en pesos N (ajuste por inflación anual).",
    "Exposición de mercadería y combustible": "Provisión de costo a fin de mes que se revierte el día 1: en el año casi se compensa.",
    "Exposición de valores cobrados": "Resultado por exposición de los valores en cartera.",
}


def _extraer_remedicion() -> dict:
    from db import Sesion
    import rentabilidad as RT
    from . import _cta_sql
    sel = f"""FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento
        WHERE a.IdStatus<>0 AND i.Fecha>='2010-07-01' AND {_cta_sql(CTAS_REM)} AND ({RT.CLASE_ASIENTO}) NOT IN ('CIERRE','APERTURA','AXI')"""
    with Sesion() as s:
        base = pd.DataFrame(s.filas(f"""SELECT DATE_FORMAT(i.Fecha,'%Y-%m') ym, CAST(i.IdCuenta AS CHAR) cta, MAX(LEFT(a.Concepto,40)) concepto,
            SUM(i.Debe-i.Haber) ars, COUNT(*) n {sel} GROUP BY ym, cta, (a.Concepto LIKE 'RECPA%')"""))
        suc = pd.DataFrame(s.filas(f"""SELECT DATE_FORMAT(i.Fecha,'%Y-%m') ym, LEFT(CAST(i.IdCuenta AS CHAR),9) c9, a.IdSucursal suc, SUM(i.Debe-i.Haber) ars {sel}
            GROUP BY ym, c9, suc"""))
        prov = pd.DataFrame(s.filas(f"""SELECT DATE_FORMAT(i.Fecha,'%Y-%m') ym, COALESCE(NULLIF(i.IdProveedor,0), a.IdProveedor) prov, SUM(i.Debe-i.Haber) ars {sel}
            AND i.IdCuenta BETWEEN 510603005000 AND 510603005002 GROUP BY ym, prov"""))
        cli = pd.DataFrame(s.filas(f"""SELECT DATE_FORMAT(i.Fecha,'%Y-%m') ym, COALESCE(NULLIF(i.IdCliente,0), a.IdCliente) cli, SUM(i.Debe-i.Haber) ars {sel}
            AND i.IdCuenta BETWEEN 410110001000 AND 410110002999 GROUP BY ym, cli"""))
        nom_cta = {r["c"]: r["d"] for r in s.filas(f"SELECT CAST(IdCuenta AS CHAR) c, TRIM(Descripcion) d FROM plan_cuentas i WHERE {_cta_sql(CTAS_REM)}")}
        nom_suc = {int(r["i"]): r["d"] for r in s.filas("SELECT IdSucursal i, TRIM(Descripcion) d FROM sucursales")}
        ids_p = [int(x) for x in prov.prov.dropna().unique() if x] or [0]
        nom_prov = {int(r["i"]): r["d"] for r in s.filas(f"SELECT IdProveedor i, TRIM(Descripcion) d FROM proveedores WHERE IdProveedor IN ({','.join(map(str, ids_p))})")}
        ids_c = [int(x) for x in cli.cli.dropna().unique() if x] or [0]
        nom_cli = {}
        for k in range(0, len(ids_c), 2000):
            lote = ids_c[k:k + 2000]
            nom_cli.update({int(r["i"]): r["d"] for r in s.filas(f"SELECT IdCliente i, TRIM(Razon_Social) d FROM clientes WHERE IdCliente IN ({','.join(map(str, lote))})")})
    DIR.mkdir(parents=True, exist_ok=True)
    raw = {"base": base, "suc": suc, "prov": prov, "cli": cli}
    for k, v in raw.items():
        v.to_csv(DIR / f"rem_{k}.csv.gz", index=False)
    (DIR / "rem_nombres.json").write_text(json.dumps({"cta": nom_cta, "suc": nom_suc, "prov": nom_prov, "cli": nom_cli}, ensure_ascii=False), encoding="utf-8")
    return raw


def remedicion(sin_base: bool = False) -> dict:
    BI = _bi()
    if sin_base and (DIR / "rem_base.csv.gz").exists():
        raw = {k: pd.read_csv(DIR / f"rem_{k}.csv.gz", dtype={"cta": str, "c9": str}) for k in ("base", "suc", "prov", "cli")}
    else:
        raw = _extraer_remedicion()
    nom = json.loads((DIR / "rem_nombres.json").read_text(encoding="utf-8"))
    M = pd.read_csv(BI / "metricas" / "metricas_mensuales.csv", sep=";").set_index("mes")
    tc = M.tc_referencia

    def usd(df):
        df = df.copy()
        df["ars"] = -pd.to_numeric(df["ars"], errors="coerce").fillna(0)       # resultado: haber positivo
        df["usd"] = df["ars"] / df["ym"].map(tc) / 1e6                        # M USD al TC de referencia del mes, como la métrica
        df["ej"] = df["ym"].map(ej_de)
        return df[df.usd.notna()]

    b = usd(raw["base"])
    b["cta"] = b["cta"].astype(str)
    b["pieza"] = [pieza(c, k) for c, k in zip(b.cta, b.concepto.fillna(""))]
    b["recpan_texto"] = b.concepto.fillna("").str.upper().str.startswith("RECPA")
    # mes × pieza
    mp = b.pivot_table(index="ym", columns="pieza", values="usd", aggfunc="sum").fillna(0)
    mensual = [{"ym": ym, "total": _f(r.sum()), **{p: _f(r.get(p, 0)) for p in PIEZAS if p in mp.columns}} for ym, r in mp.iterrows()]
    # ejercicio × pieza y cuentas
    rr = json.loads((BI / "costo" / "resultado_repetible.json").read_text(encoding="utf-8"))
    RA = {a["ej"]: a for a in rr["anual"]}
    try:
        from cierre import _historia, _firma
        HC = {h["ej"]: h for h in _historia(_firma()) if "error" not in h}
    except Exception:
        HC = {}
    ejs = []
    for e, g in b.groupby("ej"):
        if e < EJ0:
            continue
        pz = g.groupby("pieza").usd.sum()
        ct = g.groupby("cta").agg(usd=("usd", "sum"), ars=("ars", "sum"), n=("n", "sum")).sort_values("usd")
        a = RA.get(int(e), {})
        h = HC.get(int(e), {})
        ejs.append({"ej": int(e), "total": _f(g.usd.sum()), "piezas": {p: _f(pz.get(p, 0)) for p in PIEZAS if abs(pz.get(p, 0)) > 1e-6},
                    "recpan_en_remedicion": _f(g[g.recpan_texto].usd.sum()),
                    "cuentas": [{"cta": c, "cuenta": nom["cta"].get(c, c), "pieza": pieza(c), "usd": _f(r.usd), "ars": _f(r.ars, 0), "n": int(r.n)}
                                for c, r in pd.concat([ct.head(12), ct.tail(12)]).drop_duplicates().iterrows()],
                    "oficial": {"remedicion": _f(a.get("remedicion")), "tenencia": _f(a.get("tenencia")), "intereses": _f(a.get("intereses")),
                                "licuacion": _f(a.get("licuacion")), "informado": _f(a.get("informado")), "repetible": _f(a.get("repetible"))},
                    "dolares_temporal": _f((h.get("remedicion_usd") or 0) / 1e6) if h.get("remedicion_usd") is not None else None,
                    "recpam_libros_ars": _f(h.get("recpam_registrado"), 0), "inflacion": _f(h.get("inflacion"))})
    # aperturas por ejercicio
    def abrir(df, clave, nombres, top=25):
        df = usd(df)
        df = df[df.ej >= EJ0]
        out = {}
        for e, g in df.groupby("ej"):
            s = g.groupby(clave).usd.sum().sort_values()
            s = s[s.abs() > 0.0005]
            sel = pd.concat([s.head(top), s.tail(top)])
            sel = sel[~sel.index.duplicated()]
            resto = s.sum() - sel.sum()
            filas = [{"id": str(int(k)) if str(k).replace(".0", "").isdigit() else str(k), "n": nombres.get(str(int(k)), nombres.get(int(k), f"#{int(k)}")) if str(k).replace(".0", "").isdigit() else str(k),
                      "usd": _f(v)} for k, v in sel.sort_values().items()]
            if abs(resto) > 0.0005:
                filas.append({"id": "resto", "n": f"Resto ({len(s) - len(sel)})", "usd": _f(resto)})
            out[int(e)] = {"total": _f(s.sum()), "filas": filas}
        return out
    suc = usd(raw["suc"])
    suc["pieza"] = [pieza(str(c)) for c in suc.c9.astype(str)]
    suc_ej = {}
    for e, g in suc[suc.ej >= EJ0].groupby("ej"):
        t = g.pivot_table(index="suc", columns="pieza", values="usd", aggfunc="sum").fillna(0)
        t["total"] = t.sum(axis=1)
        t = t.sort_values("total")
        suc_ej[int(e)] = [{"id": str(int(k)), "n": nom["suc"].get(str(int(k)), f"Sucursal {int(k)}"), "total": _f(r["total"]),
                           **{p: _f(r[p]) for p in t.columns if p != "total" and abs(r[p]) > 1e-6}} for k, r in t.iterrows() if abs(r["total"]) > 0.0005]
    cli = raw["cli"].copy()
    prov = raw["prov"].copy()
    return _guardar("remedicion", {
        "piezas": PIEZAS, "formula": FORMULA, "mensual": mensual, "ejercicios": ejs,
        "sucursales": suc_ej, "proveedores": abrir(prov, "prov", nom["prov"]), "clientes": abrir(cli, "cli", nom["cli"], 20),
        "metodo": "Cuentas 410110001/002/003, 510603005 y 410602003 (las mismas que la métrica fin_fx_capital_trabajo), sin asientos de cierre, "
                  "apertura ni ajuste por inflación; resultado en pesos ÷ TC de referencia del mes. El RECPAM anual («RECPAN») no tiene «inflación» en el "
                  "concepto y por eso entra en la remedición: se informa aparte."})


# ====================================================================== C4 · cobertura con dólar futuro
def _a3_dlr() -> pd.DataFrame:
    import nucleo as N
    p = N.TRABAJO / "granos.sqlite"
    if not p.exists():
        return pd.DataFrame()
    with sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True) as c:
        return pd.read_sql("SELECT fecha, simbolo, ajuste, tasa_implicita FROM ajustes WHERE segmento='Monedas' AND tipo='FUT' AND simbolo GLOB 'DLR[0-9]*'", c)


def cobertura() -> dict:
    mac = leer("macro")
    D = pd.DataFrame(mac["meses"]).set_index("ym")
    S = D.a3500.fillna(D.tc_cierre)                         # dólar de liquidación: A3500 del último día (desde 2019) o TC de cierre de DESAB
    tna = D.tasa_pesos_tna
    rf = D.tb3.fillna(0.04)
    teorico = []
    meses = list(D.index)
    # renovación mensual teórica: cada fin de mes se compra el mes siguiente a F = S × (1 + TNA·dias/365) ÷ (1 + rf·dias/360)
    for m0, m1 in zip(meses[:-1], meses[1:]):
        if pd.isna(S.get(m0)) or pd.isna(S.get(m1)) or pd.isna(tna.get(m0)):
            continue
        F = S[m0] * (1 + tna[m0] * 30 / 365) / (1 + rf[m0] * 30 / 360)
        teorico.append({"ym": m1, "compra": _f(F, 2), "liquida": _f(S[m1], 2), "res": _f((S[m1] - F) / S[m1])})
    T = pd.DataFrame(teorico).set_index("ym") if teorico else pd.DataFrame()
    ejs = []
    for e in sorted(set(D.ej)):
        ini, fin = f"{e - 1}-06", f"{e}-06"
        if ini not in S.index or pd.isna(S.get(ini)) or pd.isna(tna.get(ini)):
            continue
        hasta = fin if fin in S.index and not pd.isna(S.get(fin)) else S.dropna().index[-1]
        n = (pd.Period(hasta, "M") - pd.Period(ini, "M")).n
        if n < 3:
            continue
        tea12 = TEA(tna[ini]) or 0
        F12 = S[ini] * (1 + tea12) ** (n / 12) / (1 + rf[ini]) ** (n / 12)
        rol = T[(T.index > ini) & (T.index <= hasta)].res.sum() if len(T) else None
        ejs.append({"ej": int(e), "hasta": hasta, "meses": n, "tipo": "teórico", "spot_ini": _f(S[ini], 2), "tasa_pesos_ini": _f(tna[ini]), "fuente_tasa": D.tasa_pesos_fuente.get(ini),
                    "futuro_largo": _f(F12, 2), "liquida": _f(S[hasta], 2), "res_largo": _f((S[hasta] - F12) / S[hasta]), "res_rollo": _f(rol),
                    "dev_real": _f(S[hasta] / S[ini] - 1), "dev_implicita": _f(F12 / S[ini] - 1), "rem_esperada": _f(D.rem_dev_12m.get(ini))})
    # ---- real con A3
    A = _a3_dlr()
    real = {}
    if not A.empty:
        fin = A.sort_values("fecha").groupby("simbolo").last()
        P = A.set_index(["fecha", "simbolo"]).ajuste
        fechas = sorted(A.fecha.unique())
        hoy = fechas[-1]
        uh = lambda ym: max([f for f in fechas if f[:7] == ym], default=None)
        sym = lambda ym: f"DLR{ym[5:7]}{ym[:4]}"

        def rollo(ini, hasta):
            filas, m = [], pd.Period(ini, "M")
            while str(m + 1) <= hasta:
                m1 = m + 1
                f0, s = uh(str(m)), sym(str(m1))
                if f0 is None or (f0, s) not in P.index:
                    m = m1; continue
                F = float(P[(f0, s)]); L = float(fin.loc[s, "ajuste"]); abierto = fin.loc[s, "fecha"] >= hoy and str(m1) >= hoy[:7]
                filas.append({"mes": str(m1), "compra_dia": f0, "contrato": s, "compra": _f(F, 2), "liquida": _f(L, 2), "res": _f((L - F) / L), "abierto": bool(abierto),
                              "tna": _f(A[(A.fecha == f0) & (A.simbolo == s)].tasa_implicita.iloc[0] / 100) if len(A[(A.fecha == f0) & (A.simbolo == s)]) else None})
                m = m1
            return filas
        for e in (2025, 2026, 2027):
            ini = f"{e - 1}-06" if e > 2025 else "2024-10"
            hasta = min(f"{e}-06", hoy[:7])
            f0 = uh(ini)
            if not f0:
                continue
            filas = rollo(ini, hasta)
            # posición larga: el contrato más largo que había ese día dentro del ejercicio
            cand = A[(A.fecha == f0)].copy()
            cand["v"] = pd.to_datetime(cand.simbolo.str[3:5] + "/01/" + cand.simbolo.str[5:9])
            cand = cand[cand.v <= pd.Timestamp(f"{e}-06-01")].sort_values("v")
            largo = None
            if len(cand):
                s = cand.simbolo.iloc[-1]; F = float(cand.ajuste.iloc[-1])
                L = float(fin.loc[s, "ajuste"]); abierto = fin.loc[s, "fecha"] >= hoy
                largo = {"contrato": s, "compra_dia": f0, "compra": _f(F, 2), "liquida": _f(L, 2), "fecha_liq": fin.loc[s, "fecha"], "abierto": bool(abierto),
                         "res": _f((L - F) / L), "tna": _f(cand.tasa_implicita.iloc[-1] / 100) if pd.notna(cand.tasa_implicita.iloc[-1]) else None}
            real[e] = {"desde": f0, "rollo": filas, "res_rollo": _f(sum(x["res"] for x in filas)), "largo": largo}
        curva = A[A.fecha == hoy].copy()
        curva["v"] = pd.to_datetime(curva.simbolo.str[3:5] + "/01/" + curva.simbolo.str[5:9]) + pd.offsets.MonthEnd(0)
        curva = [{"contrato": r.simbolo, "vence": r.v.strftime("%Y-%m-%d"), "ajuste": _f(r.ajuste, 2), "tna": _f(r.tasa_implicita / 100) if pd.notna(r.tasa_implicita) else None}
                 for r in curva.sort_values("v").itertuples()]
    else:
        hoy, curva = None, []
    u = D.dropna(subset=["rem_tc_12m"]).iloc[-1] if D.rem_tc_12m.notna().any() else None
    hoy_reg = None
    if u is not None and curva:
        doce = min(curva, key=lambda c: abs((pd.Timestamp(c["vence"]) - pd.Timestamp(hoy)).days - 365))
        spot = D.a3500.dropna().iloc[-1]
        hoy_reg = {"rem_fecha": u.name, "rem_tc_12m": _f(u.rem_tc_12m, 2), "rem_dev": _f(u.rem_dev_12m), "futuro_12m": doce, "spot": _f(spot, 2),
                   "dev_implicita_futuro": _f(doce["ajuste"] / spot - 1), "tasa_pesos_tea": _f(D.tasa_pesos_tea.dropna().iloc[-1]),
                   "lectura": None}
        di, de = hoy_reg["dev_implicita_futuro"], hoy_reg["rem_dev"]
        if di is not None and de is not None:
            hoy_reg["lectura"] = ("El futuro cuesta más que la devaluación que espera el REM: cubrirse es caro, los pesos a tasa rinden más." if di > de + 0.02 else
                                  "El futuro cuesta menos que la devaluación esperada: cubrirse es barato contra lo que espera el mercado." if di < de - 0.02 else
                                  "El costo del futuro es parecido a la devaluación esperada: cubrirse cuesta lo que se espera perder.")
    return _guardar("cobertura", {"teorico_mensual": teorico, "ejercicios": ejs, "real": real, "curva": curva, "curva_fecha": hoy, "hoy": hoy_reg,
                                  "metodo": "Teórico: F = S × (1 + TNA × días/365) ÷ (1 + rf × días/360), con S el A3500 de fin de mes (desde 2019) o el TC de cierre de DESAB, "
                                            "TNA de BADLAR (TAMAR desde oct-24) y rf la letra del Tesoro a 3 meses. Real: ajustes de A3 (DLR), liquidación = último ajuste del contrato "
                                            "(A3500 del último día hábil). Resultado por USD cubierto = (liquidación − precio de compra) ÷ liquidación."})


# ====================================================================== C2 · balance en partida doble, por moneda
def balance() -> dict:
    """Estado de situación en USD por el método temporal (cierre RT 54: monetarias en pesos al dólar de cierre, no monetarias al
    dólar histórico) abierto por moneda (ARS, USD, no monetario), con la posición monetaria neta, la caja operativa contra la
    excedente y los movimientos con los dueños de cada ejercicio."""
    from cierre import motor as MO, rubros as RB
    B = MO.base()
    M, cu, tc = B["M"], B["cuentas"], B["tc"]
    ci = cu.set_index("cta")
    R = {f["ej"]: f for f in (lambda d: d["filas"] if isinstance(d, dict) else d)(json.loads((AQUI.parent / "rentabilidad" / "roic_descompuesto.json").read_text(encoding="utf-8")))}
    try:
        from cierre import _historia, _firma
        HC = {h["ej"]: h for h in _historia(_firma()) if "error" not in h}
    except Exception:
        HC = {}
    N0 = M[~M.axi & M.cl.isin(["1", "2", "3"])]
    # posición monetaria mes a mes: saldos acumulados de las cuentas monetarias, en pesos, al dólar de cierre de cada mes
    mon = N0[N0.monetaria.fillna(False).astype(bool) & N0.cl.isin(["1", "2"])]
    piv = mon.pivot_table(index="ym", columns="cta", values="ars", aggfunc="sum").fillna(0).sort_index().cumsum()
    me = ci.me.reindex(piv.columns).fillna(False).astype(bool)
    pos_mes = []
    for ym, fila in piv.iterrows():
        t = tc.get(ym)
        if not t or ym < "2010-07":
            continue
        ars = float(fila[~me.values].sum()) / t / 1e6
        usd = float(fila[me.values].sum()) / t / 1e6
        pos_mes.append({"ym": ym, "n_pesos": _f(ars), "n_dolares": _f(usd)})
    ejs = []
    for e in sorted(B["ejs"]):
        if e < EJ0:
            continue
        try:
            d, h = MO.meses_ej(e)
            r = MO.dolares(e)
        except Exception:
            continue
        if "error" in r:
            continue
        t = float(r["tc_cierre"])
        s = N0[N0.ym <= h].groupby("cta").agg(ars=("ars", "sum"), usd=("usd", "sum"))
        s = s[s.ars.abs() + s.usd.abs() > 1]
        filas = []
        for cta, x in s.iterrows():
            if cta not in ci.index or not ci.at[cta, "rubro"]:
                continue
            sec, monet = ci.at[cta, "seccion"], bool(ci.at[cta, "monetaria"])
            v = x.ars / t if monet else x.usd
            v = v if sec in ("AC", "ANC") else -v
            moneda = ("USD" if bool(ci.at[cta, "me"]) else "ARS") if monet else "no monetaria"
            filas.append({"cta": cta, "cuenta": ci.at[cta, "nombre"], "rubro": ci.at[cta, "rubro"], "seccion": sec, "moneda": moneda, "usd": v / 1e6})
        F = pd.DataFrame(filas)
        rubros = []
        for rub, sec, _, monet in RB.ESP:
            oficial = (r["esp"] or {}).get(rub)
            g = F[F.rubro == rub] if len(F) else F
            por = g.groupby("moneda").usd.sum().to_dict() if len(g) else {}
            top = g.reindex(g.usd.abs().sort_values(ascending=False).index).head(15) if len(g) else g
            rubros.append({"rubro": rub, "seccion": sec, "monetario": monet, "usd": _f((oficial or 0) / 1e6) if oficial is not None else _f(g.usd.sum() if len(g) else 0),
                           "ars_usd": _f(por.get("ARS", 0)), "usd_usd": _f(por.get("USD", 0)), "no_mon": _f(por.get("no monetaria", 0)),
                           "cuentas": [{"cta": z.cta, "cuenta": z.cuenta, "moneda": z.moneda, "usd": _f(z.usd)} for z in top.itertuples()]})
        res_ej = (r["esp"] or {}).get("Resultado del ejercicio")
        tot = r.get("tot") or {}
        act = F[F.seccion.isin(["AC", "ANC"])] if len(F) else F
        pas = F[F.seccion.isin(["PC", "PNC"])] if len(F) else F
        pos = {"activo_pesos": _f(act[act.moneda == "ARS"].usd.sum()), "pasivo_pesos": _f(pas[pas.moneda == "ARS"].usd.sum()),
               "activo_dolares": _f(act[act.moneda == "USD"].usd.sum()), "pasivo_dolares": _f(pas[pas.moneda == "USD"].usd.sum()),
               "activo_no_monetario": _f(act[act.moneda == "no monetaria"].usd.sum())}
        pos["n_pesos"] = _f((pos["activo_pesos"] or 0) - (pos["pasivo_pesos"] or 0))
        pos["n_dolares"] = _f((pos["activo_dolares"] or 0) - (pos["pasivo_dolares"] or 0))
        # caja: operativa = un mes de estructura (la regla del capital empleado) y el resto es excedente
        caja = F[F.rubro.isin(["Caja y bancos", "Inversiones financieras"])] if len(F) else F
        caja_ars, caja_usd = float(caja[caja.moneda == "ARS"].usd.sum()) if len(caja) else 0, float(caja[caja.moneda == "USD"].usd.sum()) if len(caja) else 0
        op = (R.get(e) or {}).get("caja_op")
        # movimientos con los dueños dentro del ejercicio: cuentas 3.* (dividendos, aportes, honorarios a directores asignados)
        du = N0[(N0.ym >= d) & (N0.ym <= h) & N0.cta.str.startswith("3")]
        du_usd = float((du.ars / du.ym.map(tc)).sum()) / 1e6 if len(du) else 0.0
        h_ = HC.get(e, {})
        ejs.append({"ej": int(e), "cierre": h, "tc_cierre": _f(t, 2), "rubros": rubros, "posicion": pos,
                    "totales": {k: _f(v / 1e6) for k, v in tot.items()} if tot else {}, "resultado_ejercicio": _f((res_ej or 0) / 1e6),
                    "caja": {"pesos": _f(caja_ars), "dolares": _f(caja_usd), "operativa": _f(op), "excedente": _f(caja_ars + caja_usd - (op or 0)) if op is not None else None},
                    "duenos": {"usd": _f(du_usd), "ars": _f(float(du.ars.sum()) if len(du) else 0, 0), "lectura": "positivo = distribución a los dueños (dividendos, retiros); negativo = aporte"},
                    "recpam": {"reexpresado_ars": _f(h_.get("recpam"), 0), "registrado_ars": _f(h_.get("recpam_registrado"), 0), "remedicion_usd": _f((h_.get("remedicion_usd") or 0) / 1e6) if h_.get("remedicion_usd") is not None else None,
                               "inflacion": _f(h_.get("inflacion"))},
                    "patrimonio": _f(sum(x["usd"] or 0 for x in rubros if x["seccion"] == "PN") + ((res_ej or 0) / 1e6))})
    return _guardar("balance", {"ejercicios": ejs, "posicion_mensual": pos_mes, "secciones": RB.SECCIONES,
                                "metodo": "Método temporal (Moffett, cap. 11; RT 54 en dólares): monetarias = saldo en pesos ÷ dólar de cierre; no monetarias = dólar "
                                          "histórico. Moneda de cada cuenta: moneda patrón del plan de cuentas o «U$S/dólar» en el nombre. Caja operativa = un mes de "
                                          "gastos de estructura (regla del capital empleado de la plataforma)."})


# ====================================================================== C6 · capital empleado, IVA y bienes de uso
PARAM_BU = {
    "categorias": {
        "PLANTA FERTILIZANTES": {"clase": "planta", "vida": 30, "piso": 0.30}, "PLANTA COMBUSTIBLE RUFINO": {"clase": "planta", "vida": 30, "piso": 0.30},
        "PLANTA COMBUSTIBLE VILLEGAS": {"clase": "planta", "vida": 30, "piso": 0.30}, "OFICINA VILLEGAS": {"clase": "edificio", "vida": 50, "piso": 0.40},
        "RODADO PROPIO": {"clase": "rodado", "tasa": 0.15, "piso": 0.10}, "MAQUINAS Y HERRAMIENTAS": {"clase": "maquina", "vida": 15, "piso": 0.10},
        "INSTALACIONES": {"clase": "maquina", "vida": 20, "piso": 0.10}, "MUEBLES Y UTILES": {"clase": "maquina", "vida": 10, "piso": 0.05},
        "INVESTIGACIÓN Y DESARROLLO": {"clase": "intangible"}, "DESARROLLO RRHH": {"clase": "intangible"}},
    "nota": "Estimación, no tasación. Costo de reposición = valor de origen en USD × (CPI de EE. UU. hoy ÷ CPI del mes de alta). Plantas, edificios, máquinas: "
            "menos depreciación económica lineal por la vida indicada, con un piso. Rodados: valor de usado = reposición × (1 − tasa)^edad, con piso. "
            "Intangibles (investigación y desarrollo, desarrollo de RR. HH.): sin valor de reventa. Los terrenos no están en el registro de bienes: pedir tasación.",
}


def _param_bu() -> dict:
    p = DIR / "parametros_bienes_uso.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    DIR.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(PARAM_BU, ensure_ascii=False, indent=1), encoding="utf-8")
    return PARAM_BU


def _iva_medido() -> dict:
    """IVA ÷ total facturado de ventas y de compras por ejercicio (Clarion): la parte de un saldo con IVA que es impuesto."""
    from db import Sesion
    out = {}
    with Sesion() as s:
        for k, sql in (("ventas", """SELECT YEAR(Fecha)+(MONTH(Fecha)>=7) e, SUM(IFNULL(Iva21,0)+IFNULL(Iva10,0)) iva, SUM(ImporteNeto) neto, SUM(ImporteTotal) tot
                          FROM cbtes WHERE IDStatus<>0 AND Fecha>='2010-07-01' AND TipoCbte IN ('FC','ND') GROUP BY e"""),
                       ("compras", """SELECT YEAR(Fecha)+(MONTH(Fecha)>=7) e, SUM(IFNULL(IVA,0)+IFNULL(IVA_2,0)+IFNULL(IVA_3,0)) iva, SUM(ImporteGravado) neto, SUM(ImporteTotal) tot
                          FROM compras WHERE IdStatus<>0 AND Fecha>='2010-07-01' AND TipoCbte IN ('FC','ND') GROUP BY e""")):
            for x in s.filas(sql):
                o = out.setdefault(int(x["e"]), {})
                tot, neto, iva = float(x["tot"] or 0), float(x["neto"] or 0), float(x["iva"] or 0)
                o[k] = {"sobre_total": _f(iva / tot if tot else None), "sobre_neto": _f(iva / neto if neto else None)}
    (DIR / "iva_medido.json").write_text(json.dumps(out), encoding="utf-8")
    return out


def capital(sin_base: bool = False) -> dict:
    from cierre import motor as MO
    BI = _bi()
    filas = (lambda d: d["filas"] if isinstance(d, dict) else d)(json.loads((AQUI.parent / "rentabilidad" / "roic_descompuesto.json").read_text(encoding="utf-8")))
    CF = json.loads((AQUI.parent / "financiamiento" / "datos" / "costo_financiamiento.json").read_text(encoding="utf-8"))
    A = pd.read_csv(BI / "metricas" / "metricas_anuales.csv", sep=";", index_col=0)
    iva = {int(k): v for k, v in json.loads((DIR / "iva_medido.json").read_text(encoding="utf-8")).items()} if sin_base and (DIR / "iva_medido.json").exists() else _iva_medido()
    B = MO.base()
    M, tc = B["M"], B["tc"]
    N0 = M[~M.axi]
    ejs = []
    for f in filas:
        e = int(f["ej"])
        if e < EJ0:
            continue
        h = f"{e}-06"
        a = A.loc[e] if e in A.index else None
        deud = float(a.deudores) if a is not None and "deudores" in a else None
        prov = float(a.proveedores) if a is not None and "proveedores" in a else None
        inv = float(a.inventario) if a is not None and "inventario" in a else None
        bu = float(a.bienes_uso) if a is not None and "bienes_uso" in a else None
        iv = iva.get(e, {})
        sv, sc = (iv.get("ventas") or {}).get("sobre_total"), (iv.get("compras") or {}).get("sobre_total")
        t = tc.get(h)
        fisc = None
        if t:
            x = N0[(N0.ym <= h)]
            cred = float(x[x.cta.str.startswith("1.1.03.02.001")].ars.sum()) / t / 1e6
            deb = -float(x[x.cta.str.startswith("2.1.01.02.001")].ars.sum()) / t / 1e6
            fisc = {"creditos": _f(cred), "debitos": _f(deb), "neto": _f(cred - deb)}
        iva_deu = deud * sv if deud is not None and sv else None
        iva_prov = prov * sc if prov is not None and sc else None
        K = f.get("K")
        pos_iva = (iva_deu or 0) - (iva_prov or 0) + ((fisc or {}).get("neto") or 0)
        K_sin = K - (iva_deu or 0) if K is not None else None
        K_neto = K_sin + max(pos_iva, 0) if K_sin is not None else None
        nopat = f.get("nopat_aj")
        cargo = f.get("cargo")
        pv = (CF.get("proveedores") or {}).get(str(e)) or {}
        bk = (CF.get("bancos") or {}).get(str(e)) or {}
        planes = [{"grupo": p.get("grupo"), "plan": p.get("plan"), "compras": _f(p.get("compras")), "dias": _f(p.get("dias"), 1), "saldo": _f(p.get("saldo_equivalente")),
                   "tasa": _f(p.get("tasa")), "interes": _f(p.get("interes")), "fuente": p.get("fuente_tasa")} for p in (pv.get("planes") or [])]
        ejs.append({"ej": e, "ventas": _f(f.get("ventas")), "K": _f(K), "caja_op": _f(f.get("caja_op")), "deudores": _f(deud), "inventario": _f(inv), "bienes_uso": _f(bu), "proveedores": _f(prov),
                    "dias": {k: _f(v, 1) for k, v in (f.get("dias") or {}).items()}, "rotacion": _f(f.get("rotacion")), "roic": _f(f.get("roic")), "wacc": _f(f.get("wacc")), "wacc_cc": _f(f.get("wacc_cc")),
                    "nopat": _f(nopat), "cargo": _f(cargo), "eva": _f(f.get("eva")),
                    "fuentes": {"prov_con": _f(f.get("prov_con")), "prov_sin": _f(f.get("prov_sin")), "banco": _f(f.get("banco")), "patrimonio": _f(f.get("patrimonio_fuente")),
                                "w": {"prov_con": _f(f.get("w_prov_con")), "prov_sin": _f(f.get("w_prov_sin")), "banco": _f(f.get("w_banco")), "patrimonio": _f(f.get("w_eq"))},
                                "ke": _f(f.get("ke")), "kd": _f(f.get("kd")), "i_prov": _f(f.get("i_prov")), "fuente_kd": f.get("fuente_kd"), "fuente_prov": f.get("fuente_prov")},
                    "proveedores_planes": planes, "corteva": {"saldo": _f(pv.get("corteva_saldo")), "interes": _f(pv.get("corteva_interes")), "tasa": _f(pv.get("corteva_tasa"))},
                    "dias_tarde_sin_costo": _f(pv.get("dias_tarde_sin_costo"), 1),
                    "bancos": {"saldo_promedio": _f(bk.get("saldo_promedio")), "tasa": _f(bk.get("tasa")), "peso_tasa_cero": _f(bk.get("peso_tasa_cero"))} if bk else None,
                    "iva": {"tasa_ventas": _f(sv), "tasa_compras": _f(sc), "en_deudores": _f(iva_deu), "en_proveedores": _f(iva_prov), "fiscal": fisc, "posicion_neta": _f(pos_iva),
                            "K_con_iva": _f(K), "K_sin_iva": _f(K_sin), "K_iva_neto": _f(K_neto),
                            "roic_con_iva": _f(nopat / K) if nopat is not None and K else None, "roic_sin_iva": _f(nopat / K_neto) if nopat is not None and K_neto else None,
                            "wacc_con_iva": _f(cargo / K) if cargo is not None and K else None, "wacc_sin_iva": _f(cargo / K_neto) if cargo is not None and K_neto else None}})
    # bienes de uso: valor contable del registro (Holistor) contra el de mercado estimado por categoría
    P = _param_bu()
    bu = json.loads((AQUI / "datos" / "bienes_uso.json").read_text(encoding="utf-8"))
    cpi = _fred("CPIAUCSL")
    cpi_hoy = float(cpi.dropna().iloc[-1]) if len(cpi) else None
    hoy = dt.date.today()
    cats = {}
    for b in bu.get("bienes", []):
        if (b.get("abm") or "ACTIVO") != "ACTIVO":
            continue
        tipo = b.get("tipo") or "OTROS"
        pc = P["categorias"].get(tipo) or P["categorias"].get(tipo.replace("Ó", "O")) or next((v for k, v in P["categorias"].items() if k.replace("Ó", "O") == tipo.replace("Ó", "O").replace("�", "O")), {"clase": "maquina", "vida": 15, "piso": 0.10})
        adq = float(b.get("adq_usd") or 0)
        ym = f"{int(b.get('anio_alta') or hoy.year)}-{int(b.get('mes_alta') or 1):02d}"
        edad = max(0.0, (hoy.year - int(b.get("anio_alta") or hoy.year)) + (hoy.month - int(b.get("mes_alta") or 1)) / 12)
        fac = cpi_hoy / float(cpi.get(ym)) if cpi_hoy and cpi.get(ym) else 1.0
        rep = adq * fac
        cl = pc.get("clase")
        if cl == "intangible":
            mk = 0.0
        elif cl == "rodado":
            mk = rep * max(pc.get("piso", 0.1), (1 - pc.get("tasa", 0.15)) ** edad)
        else:
            mk = rep * max(pc.get("piso", 0.1), 1 - edad / pc.get("vida", 15))
        c = cats.setdefault(tipo, {"categoria": tipo, "clase": cl, "n": 0, "origen": 0.0, "reposicion": 0.0, "contable": 0.0, "mercado": 0.0, "edad_suma": 0.0, "items": []})
        c["n"] += 1; c["origen"] += adq; c["reposicion"] += rep; c["contable"] += float(b.get("residual_usd") or 0); c["mercado"] += mk; c["edad_suma"] += edad * adq
        c["items"].append({"bien": b.get("bien"), "desc": b.get("desc"), "alta": ym, "origen": _f(adq / 1e6), "contable": _f(float(b.get("residual_usd") or 0) / 1e6), "mercado": _f(mk / 1e6), "edad": _f(edad, 1)})
    bu_cat = []
    for c in sorted(cats.values(), key=lambda z: -z["mercado"]):
        c["items"] = sorted(c["items"], key=lambda z: -(z["mercado"] or 0))[:25]
        bu_cat.append({**{k: (_f(v / 1e6) if k in ("origen", "reposicion", "contable", "mercado") else v) for k, v in c.items() if k != "edad_suma"}, "edad_media": _f(c["edad_suma"] / c["origen"], 1) if c["origen"] else None})
    return _guardar("capital", {"ejercicios": ejs, "bienes_uso": {"categorias": bu_cat, "parametros": P, "cpi_hoy": _f(cpi_hoy, 3), "fuente": bu.get("fuente")},
                                "metodo": "Capital K = deudores + inventario + bienes de uso + un mes de estructura (bruto: los proveedores son una fuente de financiación en el WACC). "
                                          "IVA en un saldo = saldo × IVA ÷ total facturado del ejercicio (Clarion). Posición neta de IVA = IVA en deudores − IVA en proveedores "
                                          "+ créditos fiscales − débitos fiscales (cuentas 1.1.03.02.001 y 2.1.01.02.001)."})


# ====================================================================== C7 · ROIC, WACC, Ke, Kd, ROE  ·  C8 · RONIC, EVA y momentum
REP_C = ["Margen insumos a reposición", "Margen granos", "Servicios y bonificaciones", "Estructura (TC real de EJ26)", "Financiación de proveedores"]
NOREP_C = ["Tenencia de stock", "Remedición en pesos", "Intereses en pesos", "Licuación de estructura"]


def _serie_rent() -> list:
    import rentabilidad as RT
    s = RT.serie()
    return s["filas"] if isinstance(s, dict) else s


def roic() -> dict:
    F = _serie_rent()
    T = 0.35
    CF = json.loads((AQUI.parent / "financiamiento" / "datos" / "costo_financiamiento.json").read_text(encoding="utf-8"))
    try:
        VS = json.loads((AQUI.parent / "valuacion" / "datos" / "valor_solvencia.json").read_text(encoding="utf-8")).get("tasas") or {}
    except Exception:
        VS = {}
    ejs = []
    for f in F:
        e = int(f["ej"])
        if e < EJ0 or not f.get("K") or f["K"] <= 1:
            continue
        K, V = f["K"], f.get("ventas")
        rep = f.get("rep_musd") or {}
        norep = f.get("norep_musd") or {}
        aporte = {k: _f((v or 0) * (1 - T) / K) for k, v in {**rep, **norep}.items()} if K and K > 1 else {}
        w = {"Patrimonio": f.get("w_eq"), "Bancos": f.get("w_banco"), "Proveedores con costo": f.get("w_prov_con"), "Proveedores sin costo": f.get("w_prov_sin")}
        costo = {"Patrimonio": f.get("ke"), "Bancos": (f.get("kd") or 0) * (1 - T), "Proveedores con costo": (f.get("i_prov") or 0) * (1 - T), "Proveedores sin costo": 0.0}
        ejs.append({"ej": e, "ventas": _f(V), "nopat": _f(f.get("nopat")), "K": _f(K), "roic": _f(f.get("roic")), "roic_rep": _f(f.get("roic_rep")), "roic_norep": _f(f.get("roic_norep")),
                    "margen": _f(f["nopat"] / V) if V and f.get("nopat") is not None else None, "rotacion": _f(f.get("rotacion")),
                    "aporte": aporte, "wacc": _f(f.get("wacc")), "wacc_cc": _f(f.get("wacc_cc")), "pesos": {k: _f(v) for k, v in w.items()}, "costos": {k: _f(v) for k, v in costo.items()},
                    "aporte_wacc": {k: _f((w[k] or 0) * (costo[k] or 0)) for k in w}, "rf": _f(f.get("rf")), "erp": _f(f.get("erp")), "embi": _f(f.get("embi")), "beta": _f(f.get("beta")), "de": _f(f.get("de")),
                    "ke": _f(f.get("ke")), "ku": _f(f.get("ku")), "kd": _f(f.get("kd")), "i_prov": _f(f.get("i_prov")), "roe": _f(f.get("roe")), "spread": _f(f.get("spread")), "spread_eq": _f(f.get("spread_eq")),
                    "resultado_neto": _f(f.get("resultado_neto")), "patrimonio": _f(f.get("patrimonio")), "banco": _f(f.get("banco")), "cargo": _f(f.get("cargo")), "eva": _f(f.get("eva")),
                    "eva_rep": _f(f.get("eva_rep")), "eva_norep": _f(f.get("eva_norep"))})
    # escalera de fuentes para el próximo dólar (WACC marginal): tasa después de impuestos de cada fuente disponible hoy
    tp = CF.get("tasas_plan") or {}
    ult = ejs[-1] if ejs else {}
    esc = [{"fuente": "Proveedores sin costo (cuenta corriente de Corteva, Z42)", "tasa": 0.0, "neta": 0.0, "limite": "lo que el proveedor otorgue a plazo libre"},
           {"fuente": "Préstamos bancarios a tasa 0 por convenio con Corteva", "tasa": 0.0, "neta": 0.0, "limite": "cupo del convenio"}]
    for p in (CF.get("cartera_hoy") or {}).get("prestamos") or []:
        if p.get("tasa") and (p.get("saldo") or 0) >= 0.05:
            esc.append({"fuente": f"{p['acreedor'].title()} · {p['instrumento'].lower()} (vence {p['vence']})", "tasa": _f(p["tasa"]), "neta": _f(p["tasa"] * (1 - T)), "limite": f"saldo actual USD {p['saldo']:.2f} M"})
    for k, n in (("resto|financiado", "Proveedores financiados (resto)"), ("corteva|financiado", "Corteva financiado (Z41 y planes)")):
        if (tp.get(k) or {}).get("tasa") is not None:
            esc.append({"fuente": n, "tasa": _f(tp[k]["tasa"]), "neta": _f(tp[k]["tasa"] * (1 - T)), "limite": f"tasa implícita medida en {tp[k].get('pares')} pares"})
    esc.append({"fuente": "Patrimonio (Ke)", "tasa": ult.get("ke"), "neta": ult.get("ke"), "limite": "resultados retenidos o aportes"})
    esc = sorted([x for x in esc if x["neta"] is not None], key=lambda x: x["neta"])
    tasas = {k: {"valor": v.get("valor"), "formula": v.get("formula")} for k, v in ((VS.get("efectivo") or {}).items()) if isinstance(v, dict)}
    merc = {k: {"valor": v.get("valor"), "formula": v.get("formula")} for k, v in ((VS.get("mercado") or {}).items()) if isinstance(v, dict)}
    return _guardar("roic", {"ejercicios": ejs, "escalera": esc, "tasas_efectivas": tasas, "tasas_mercado": merc, "rep": REP_C, "norep": NOREP_C,
                             "metodo": "Rentabilidad (costo efectivo medido el 20/11/2026): NOPAT = (resultado + interés implícito de proveedores) × (1 − 35 %); K bruto; "
                                       "aporte de cada causa al ROIC = monto antes de impuesto × (1 − 35 %) ÷ K."})


def dinamica() -> dict:
    F = {int(f["ej"]): f for f in _serie_rent() if f.get("K")}
    ser = json.loads((AQUI / "datos" / "serie.json").read_text(encoding="utf-8"))
    mens = [{k: m.get(k) for k in ("ym", "ej", "eva", "margen_eva", "momentum", "mom_productividad", "mom_crecimiento", "mom_calidad", "mom_prestado", "aceleracion", "ronic3", "d_eva_ronic", "d_eva_wacc", "roic", "wacc")}
            for m in ser["meses"] if m.get("ym", "") >= "2013-06"]
    ejs = []
    for e in sorted(F):
        f, a = F[e], F.get(e - 1)
        if e < EJ0:
            continue
        r = {"ej": e, "ventas": _f(f.get("ventas")), "nopat": _f(f.get("nopat")), "K": _f(f.get("K")), "roic": _f(f.get("roic")), "wacc": _f(f.get("wacc")), "eva": _f(f.get("eva")),
             "eva_rep": _f(f.get("eva_rep")), "eva_norep": _f(f.get("eva_norep")), "eva_margen": _f(f.get("eva_margen")), "eva_momentum": _f(f.get("eva_momentum")),
             "ronic": _f(f.get("ronic")), "ronic3": _f(f.get("ronic3")), "dK": _f(f.get("dK")), "dK3": _f(f.get("dK3")), "reinversion": _f(f.get("reinversion")), "g_fund": _f(f.get("g_fund")),
             "g_ventas": _f(f.get("g_ventas")), "g_nopat": _f(f.get("g_nopat")), "dividendos": f.get("dividendos"), "z": _f(f.get("z")), "z_zona": f.get("z_zona"), "pd1": _f(f.get("pd1"))}
        if a and a.get("ventas") and f.get("ventas"):
            m0, m1 = a["eva"] / a["ventas"], f["eva"] / f["ventas"]
            g = f["ventas"] / a["ventas"] - 1
            dE = f["eva"] - a["eva"]
            r["momentum_calc"] = _f(dE / a["ventas"])
            r["mom_productividad"] = _f(m1 - m0)
            r["mom_crecimiento"] = _f(m1 * g)
            # sin WACC (patrimonio negativo y K < 0, p. ej. EJ12) no se puede separar el efecto tasa
            efw = -(f["wacc"] - a["wacc"]) * a["K"] if f.get("wacc") is not None and a.get("wacc") is not None else None
            r["dEVA"] = _f(dE)
            r["dEVA_wacc"] = _f(efw)
            r["dEVA_macro"] = _f((f.get("eva_norep") or 0) - (a.get("eva_norep") or 0))
            r["dEVA_calidad"] = _f(dE - efw - r["dEVA_macro"]) if efw is not None else None
            dN, dKk, dV = f["nopat"] - a["nopat"], f["K"] - a["K"], f["ventas"] - a["ventas"]
            r["ronic_margen"] = _f(dN / dV) if abs(dV) > 0.5 else None
            r["ronic_rotacion"] = _f(dV / dKk) if abs(dKk) > 0.5 else None
        b = F.get(e - 3)
        if b and b.get("ventas"):
            dN, dKk, dV = f["nopat"] - b["nopat"], f["K"] - b["K"], f["ventas"] - b["ventas"]
            r["ronic3_margen"] = _f(dN / dV) if abs(dV) > 0.5 else None
            r["ronic3_rotacion"] = _f(dV / dKk) if abs(dKk) > 0.5 else None
            r["ronic3_calc"] = _f(dN / dKk) if abs(dKk) > 0.5 else None
        ejs.append(r)
    try:
        RA = json.loads((AQUI.parent / "rentabilidad" / "ronic_abierto.json").read_text(encoding="utf-8"))
    except Exception:
        RA = None
    return _guardar("dinamica", {"ejercicios": ejs, "mensual": mens, "ronic_abierto": RA,
                                 "metodo": "Momentum = ΔEVA ÷ ventas del año anterior = Δ(EVA ÷ ventas) + (EVA ÷ ventas) × g. ΔEVA = calidad (EVA repetible sin el cambio "
                                           "del WACC) + macro (EVA no repetible) − ΔWACC × K del año anterior. RONIC = ΔNOPAT ÷ ΔK = (ΔNOPAT ÷ Δventas) × (Δventas ÷ ΔK)."})


# ====================================================================== C5 · granos, canje y cosecha  ·  C11 · otras variables
DEDUCCIONES_CANJE = 0.047      # comisión 0,8 % + deducciones 3,9 %, medido en 7.361 certificados de canje EJ25–26


def granos() -> dict:
    import nucleo as N
    BI = _bi()
    cc = json.loads((BI / "costo" / "cosecha_canje.json").read_text(encoding="utf-8"))
    curvas, fecha = {}, None
    p = N.TRABAJO / "granos.sqlite"
    if p.exists():
        with sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True) as c:
            fecha = c.execute("SELECT MAX(fecha) FROM ajustes WHERE segmento='Agropecuario'").fetchone()[0]
            d = pd.read_sql("SELECT simbolo, ajuste FROM ajustes WHERE fecha=? AND tipo='FUT' AND segmento='Agropecuario' AND simbolo LIKE '%.ROS/%' "
                            "AND simbolo NOT LIKE '%.P/%' AND simbolo NOT LIKE '%/DIS%'", c, params=(fecha,))
            dl = pd.read_sql("SELECT simbolo, ajuste, tasa_implicita FROM ajustes WHERE fecha=(SELECT MAX(fecha) FROM ajustes WHERE segmento='Monedas') "
                             "AND segmento='Monedas' AND tipo='FUT' AND simbolo GLOB 'DLR[0-9]*'", c)
        MES = {"ENE": 1, "FEB": 2, "MAR": 3, "ABR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AGO": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DIC": 12}
        NOM = {"SOJ": "Soja", "MAI": "Maíz", "TRI": "Trigo", "GIR": "Girasol", "SOR": "Sorgo"}
        for r in d.itertuples():
            pr, pos = r.simbolo.split(".")[0], r.simbolo.split("/")[1]
            if pos[:3] in MES:
                ym = f"20{pos[3:5]}-{MES[pos[:3]]:02d}"
                curvas.setdefault(NOM.get(pr, pr), []).append({"posicion": pos, "ym": ym, "usd_t": _f(r.ajuste, 2)})
        for k in curvas:
            curvas[k] = sorted(curvas[k], key=lambda z: z["ym"])
        dolar = sorted([{"contrato": r.simbolo, "ym": f"{r.simbolo[5:9]}-{r.simbolo[3:5]}", "ajuste": _f(r.ajuste, 2), "tna": _f(r.tasa_implicita / 100) if pd.notna(r.tasa_implicita) else None}
                        for r in dl.itertuples()], key=lambda z: z["ym"])
    else:
        dolar = []
    R = {int(f["ej"]): f for f in _serie_rent() if f.get("K")}
    ult = R[max(R)]
    por_ej = {}
    for e, x in (cc.get("por_ej") or {}).items():
        por_ej[e] = {"tasa_implicita": x.get("tasa_implicita"), "total_bienes_usd": x.get("total_bienes_usd"),
                     **{k: {kk: x[k].get(kk) for kk in ("ventas_usd", "pct_ventas", "clientes", "plazo_pactado", "dias_cobro", "recargo_cobrado", "recargo_debido", "faltante", "eva_usd")}
                        for k in ("tramo", "cosecha", "canje", "ambos", "resto_plazo") if isinstance(x.get(k), dict)}}
    return _guardar("granos", {"medicion": {"wacc": cc.get("wacc"), "mora_grado": cc.get("mora_grado"), "lgd": cc.get("lgd"), "grado": cc.get("grado"),
                                            "tasa_implicita": cc.get("tasa_implicita_total"), "sobreprecio_canje": cc.get("sobreprecio_canje"), "definiciones": cc.get("definiciones"),
                                            "total": cc.get("total"), "por_ej": por_ej, "sensibilidad": cc.get("sensibilidad"), "granos": cc.get("granos"),
                                            "almacenaje": cc.get("almacenaje_supuesto"), "canje_abierto": cc.get("canje_abierto"), "a_fijar": cc.get("a_fijar")},
                               "curvas": curvas, "curvas_fecha": fecha, "dolar": dolar, "wacc_cc": _f(ult.get("wacc_cc")), "wacc": _f(ult.get("wacc")),
                               "deducciones": DEDUCCIONES_CANJE,
                               "metodo": "Medición de cosecha y canje EJ24–26 (Clarion): recargo debido = contado × [(1 + WACC con costo)^(días ÷ 365) − 1] + mora × LGD; "
                                         "quintales = (contado + recargo) ÷ [futuro de la posición de cosecha × (1 − 4,7 %)]. Curvas: ajustes de A3 del último día."})


def otras() -> dict:
    from mercado import analisis as A
    t = A.tablero(None)
    claves = ["soja_cosecha", "maiz_cosecha", "urea_maiz", "itcrm", "brecha", "tasa_real", "lluvia_90", "emae_agro", "riesgo_pais", "reservas", "rem_devaluacion_12m", "carry_pesos", "salario_usd", "wb_urea",
              # las siete que el capítulo listaba como «lo que falta medir» (mercado/fuentes_agro.py)
              "dex_soja", "dex_maiz", "dex_trigo", "arriendo_qq", "mb_soja", "mb_maiz", "sin_comprar_soja", "sin_comprar_maiz",
              "tasa_pyme_usd", "tasa_pyme_ars", "brl", "fob_brasil_soja", "china_glifosato", "china_atrazina"]
    try:
        ind = A.indicadores(None, con_series=True, ids=claves)
        series = {i["id"]: i.get("serie") or i.get("puntos_serie") for i in ind.get("indicadores", [])}
    except Exception:
        series = {}
    limpio = lambda i: {k: i.get(k) for k in ("id", "n", "g", "u", "s", "p", "como", "fuente", "ultimo", "fecha", "hace_mes", "hace_anio", "var_mes", "var_anio", "estado", "razon", "relaciones", "t")}
    grupos = {g: [limpio(i) for i in v] for g, v in (t.get("grupos") or {}).items()}
    return _guardar("otras", {"grupos": grupos, "claves": [limpio(i) for i in (t.get("claves") or [])], "balance": t.get("balance"), "puntos": t.get("puntos"), "lectura": t.get("lectura"),
                              "clima": t.get("clima"), "series": series, "presupuesto": t.get("presupuesto")})


# ====================================================================== C10 · riesgo macro: Monte Carlo sobre EVA y caja
def riesgo(n: int = 10000, semilla: int = 26) -> dict:
    """Efecto de la macro de los próximos 12 meses sobre el EVA y la caja de DESAB, con 10.000 simulaciones.
    Tres canales, con las exposiciones de hoy:
      pesos      N × [(1 + r_real)(1 + π_US) ÷ (1 + Δq) − 1]             posición monetaria neta en pesos (capítulo 2)
      licuación  estructura × ½ × [1 − 1 ÷ (1 + Δq)]                     gastos de estructura en pesos (la mitad del año en promedio)
      costo      −ΔEMBI × peso del patrimonio × K                         riesgo país dentro del Ke (capítulo 7)
    Dos juegos de escenarios: «historia» (remuestreo conjunto de lo que pasó en EJ16–EJ26) y «REM» (la misma dispersión centrada en
    lo que espera el REM). Con cobertura, la posición en pesos rinde lo que fija el futuro: (1 + TEA) ÷ (F ÷ S) − 1."""
    rng = np.random.default_rng(semilla)
    mac = leer("macro")
    bal = leer("balance")
    cob = leer("cobertura")
    E = [x for x in mac["ejercicios"] if x["ej"] >= 2016 and x.get("tcr_var") is not None and x.get("tasa_real_pesos") is not None and x["meses"] >= 12]
    emb = {x["ej"]: x.get("embi") for x in mac["ejercicios"]}
    H = pd.DataFrame([{"ej": x["ej"], "dq": x["tcr_var"], "r": x["tasa_real_pesos"], "pi_us": x.get("infl_us") or 0.025,
                       "dembi": (emb.get(x["ej"]) or 0) - (emb.get(x["ej"] - 1) or emb.get(x["ej"]) or 0)} for x in E])
    F = {int(f["ej"]): f for f in _serie_rent() if f.get("K")}
    u = F[max(F)]
    rr = json.loads((_bi() / "costo" / "resultado_repetible.json").read_text(encoding="utf-8"))
    estr = float([a for a in rr["anual"] if a["ej"] == max(F)][0].get("estructura") or 17.0)
    N_hoy = bal["posicion_mensual"][-1]["n_pesos"]
    N_cierre = [x for x in bal["ejercicios"] if x["ej"] == max(F)][0]["posicion"]["n_pesos"]
    K, w_eq, eva_rep, eva = u["K"], u.get("w_eq") or 0.19, u.get("eva_rep"), u.get("eva")
    hoy = cob.get("hoy") or {}
    M = pd.DataFrame(mac["meses"]).set_index("ym")
    tea = hoy.get("tasa_pesos_tea") or float(M.tasa_pesos_tea.dropna().iloc[-1])
    rem_inf = float(M.rem_infl_12m.dropna().iloc[-1]) if M.rem_infl_12m.notna().any() else 0.2
    rem_dev = hoy.get("rem_dev") or 0.25
    pi_us = 0.025
    dq_rem = (1 + rem_dev) * (1 + pi_us) / (1 + rem_inf) - 1
    r_hoy = (1 + tea) / (1 + rem_inf) - 1
    dev_fut = hoy.get("dev_implicita_futuro") or rem_dev
    pesos_cubierto = (1 + tea) / (1 + dev_fut) - 1

    def efectos(dq, r, pu, de, N):
        pesos = N * ((1 + r) * (1 + pu) / (1 + dq) - 1)
        lic = estr * 0.5 * (1 - 1 / (1 + dq))
        costo = -de * w_eq * K
        return pesos, lic, costo

    out = {}
    for nombre, centro in (("historia", None), ("rem", dq_rem)):
        idx = rng.integers(0, len(H), n)
        dq = H.dq.values[idx] + rng.normal(0, 0.02, n)
        if centro is not None:
            dq = dq - H.dq.mean() + centro
        r = H.r.values[idx] + rng.normal(0, 0.01, n)
        if centro is not None:
            r = r - H.r.mean() + r_hoy
        pu = H.pi_us.values[idx]
        de = H.dembi.values[idx] + rng.normal(0, 0.005, n)
        dq = np.maximum(dq, -0.6)
        p, l, c = efectos(dq, r, pu, de, N_hoy)
        pc_ = np.full(n, N_hoy * pesos_cubierto)
        ev, evc = eva_rep + p + l + c, eva_rep + pc_ + l + c
        caja, cajac = p + l, pc_ + l
        q = lambda a: {k: _f(np.percentile(a, v)) for k, v in (("p5", 5), ("p25", 25), ("p50", 50), ("p75", 75), ("p95", 95))}
        bins = np.linspace(min(ev.min(), evc.min()), max(ev.max(), evc.max()), 41)
        out[nombre] = {"eva": q(ev), "eva_cubierto": q(evc), "caja": q(caja), "caja_cubierta": q(cajac),
                       "p_eva_neg": _f((ev < 0).mean()), "p_eva_neg_cubierto": _f((evc < 0).mean()), "media": _f(ev.mean()), "media_cubierto": _f(evc.mean()),
                       "desvio": _f(ev.std()), "desvio_cubierto": _f(evc.std()),
                       "hist": {"bordes": [_f(b) for b in bins], "sin": np.histogram(ev, bins)[0].tolist(), "con": np.histogram(evc, bins)[0].tolist()},
                       "tornado": {k: {"p5": _f(np.percentile(v, 5)), "p95": _f(np.percentile(v, 95)), "media": _f(v.mean())} for k, v in (("Pesos", p), ("Licuación de estructura", l), ("Costo de capital", c))},
                       "dq": {"media": _f(dq.mean()), "p5": _f(np.percentile(dq, 5)), "p95": _f(np.percentile(dq, 95))}}
    escen = []
    for nom, dq, r, de, txt in (("Inflación mayor que devaluación", -0.10, 0.05, -0.01, "el peso se aprecia 10 % real, tasa real +5 %, EMBI −100 pb"),
                                ("Neutro", 0.0, 0.03, 0.0, "tipo de cambio real quieto, tasa real +3 %"),
                                ("Lo que espera el REM", dq_rem, r_hoy, 0.0, f"Δq {dq_rem:+.1%}, tasa real {r_hoy:+.1%}"),
                                ("Salto cambiario", 0.30, -0.10, 0.03, "el peso se deprecia 30 % real, tasa real −10 %, EMBI +300 pb")):
        p, l, c = efectos(dq, r, pi_us, de, N_hoy)
        pc_ = N_hoy * pesos_cubierto
        escen.append({"escenario": nom, "supuesto": txt, "dq": _f(dq), "pesos": _f(p), "licuacion": _f(l), "costo": _f(c), "eva": _f(eva_rep + p + l + c),
                      "eva_cubierto": _f(eva_rep + pc_ + l + c), "caja": _f(p + l), "caja_cubierta": _f(pc_ + l)})
    # posición en pesos que neutraliza el tipo de cambio real: d(pesos + licuación)/dΔq = 0  ⇒  N* ≈ ½ × estructura
    N_neutro = 0.5 * estr
    try:
        PAL = json.loads((AQUI / "datos" / "palancas.json").read_text(encoding="utf-8"))
        palancas = {"valor": PAL.get("valor"), "metas": PAL.get("metas"), "hoy": {k: (PAL.get("hoy") or {}).get(k) for k in ("dias", "margen", "K", "ventas")},
                    "sensibilidad": PAL.get("sensibilidad"), "plan": {k: {kk: v.get(kk) for kk in ("margen_rep", "dias_K", "rotacion", "roic_rep", "eva_rep", "nopat_rep") if kk in v} for k, v in (PAL.get("plan") or {}).items()}}
    except Exception:
        palancas = None
    return _guardar("riesgo", {"n": n, "exposiciones": {"N_hoy": _f(N_hoy), "N_cierre": _f(N_cierre), "estructura": _f(estr), "K": _f(K), "w_eq": _f(w_eq), "eva_rep": _f(eva_rep), "eva": _f(eva),
                                                         "tea": _f(tea), "rem_inf": _f(rem_inf), "rem_dev": _f(rem_dev), "dq_rem": _f(dq_rem), "r_hoy": _f(r_hoy), "dev_futuro": _f(dev_fut),
                                                         "pesos_cubierto": _f(pesos_cubierto), "N_neutro": _f(N_neutro), "ej_base": max(F)},
                               "historia": H.round(4).to_dict("records"), "sim": out, "escenarios": escen, "palancas": palancas,
                               "metodo": riesgo.__doc__})


# ====================================================================== orquestación, actualización automática y rutas
import threading
import time
import traceback

_lock = threading.Lock()
_estado = {"corriendo": False, "capitulo": None, "ultimo": None, "motivo": None}
ESTADO = DIR / "estado.json"
DIARIA_H = 20          # fuentes que cambian todos los días (mercado, A3): se recalcula como mucho cada 20 horas
CLARION = {"remedicion", "capital"}      # capítulos que consultan Clarion (necesitan la VPN)


def _fuentes(cap: str) -> list:
    """De qué archivos depende cada capítulo (y si la fuente es diaria). Cambia un archivo → el capítulo queda vencido."""
    import nucleo as N
    BI = _bi()
    R = AQUI.parent
    met = BI / "metricas" / "metricas_mensuales.csv"
    rd = R / "rentabilidad" / "roic_descompuesto.json"
    cf = R / "financiamiento" / "datos" / "costo_financiamiento.json"
    merc = N.TRABAJO / "mercado.sqlite"
    gra = N.TRABAJO / "granos.sqlite"
    man = lambda c: DIR / f"{c}.json"
    raw = sorted((N.TRABAJO / "cierre" / "raw").glob("mov_*.pkl"))
    d = {"macro": [(met, False), (BI / "macro" / "inflacion_largo.csv", False), (BI / "macro" / "badlar_largo.csv", False), (merc, True)],
         "remedicion": [(met, False), (BI / "costo" / "resultado_repetible.json", False)],
         "cobertura": [(man("macro"), False), (gra, True)],
         "balance": [(rd, False)] + [(x, False) for x in raw[-2:]],
         "capital": [(rd, False), (cf, False), (BI / "metricas" / "metricas_anuales.csv", False), (AQUI / "datos" / "bienes_uso.json", False),
                     (DIR / "parametros_bienes_uso.json", False)],
         "roic": [(rd, False), (cf, False), (R / "valuacion" / "datos" / "valor_solvencia.json", False)],
         "dinamica": [(rd, False), (AQUI / "datos" / "serie.json", False)],
         "granos": [(BI / "costo" / "cosecha_canje.json", False), (gra, True), (rd, False)],
         "otras": [(merc, True)],
         "riesgo": [(man("macro"), False), (man("balance"), False), (man("cobertura"), False), (rd, False), (AQUI / "datos" / "palancas.json", False)]}
    return d.get(cap, [])


def vencidos() -> list:
    """Capítulos cuyo JSON es más viejo que alguna de sus fuentes (las diarias, sólo si pasaron 20 horas)."""
    out = []
    for c in CAPITULOS:
        p = DIR / f"{c}.json"
        if not p.exists():
            out.append(c)
            continue
        t = p.stat().st_mtime
        edad_h = (time.time() - t) / 3600
        for f, diaria in _fuentes(c):
            if f.exists() and f.stat().st_mtime > t + 1 and (not diaria or edad_h > DIARIA_H):
                out.append(c)
                break
    return out


def _leer_estado() -> dict:
    try:
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _grabar_estado(**k):
    e = _leer_estado()
    e.update(k)
    DIR.mkdir(parents=True, exist_ok=True)
    ESTADO.write_text(json.dumps(e, ensure_ascii=False, default=str), encoding="utf-8")


def _ultimo_cerrado():
    try:
        from . import estado_cierre
        e = estado_cierre()
        ms = [m["mes"] for m in e["meses"] if m.get("estado") == "cerrado"] + ([e["cerrado_hasta"]] if e.get("cerrado_hasta") else [])
        return max(ms) if ms else None
    except Exception:
        return None


def generar(capitulos=None, sin_base=False, log=print, motivo: str = "manual") -> dict:
    """Recalcula los capítulos pedidos en el orden de CAPITULOS (los que leen a otros van después). Uno que falla no frena al resto;
    si un capítulo de Clarion no llega a la base, se rehace con la última extracción guardada."""
    if not _lock.acquire(timeout=1):
        return {"_": {"ok": False, "error": "Ya hay un recálculo del manual en curso."}}
    res = {}
    try:
        _estado.update(corriendo=True, motivo=motivo)
        pedidos = [c for c in CAPITULOS if c in (capitulos or CAPITULOS)]
        fns = {"macro": macro, "cobertura": cobertura, "balance": balance, "roic": roic, "dinamica": dinamica, "granos": granos, "otras": otras, "riesgo": riesgo}
        for k in pedidos:
            _estado["capitulo"] = k
            t = dt.datetime.now()
            try:
                if k in CLARION:
                    f = remedicion if k == "remedicion" else capital
                    try:
                        f(sin_base=sin_base)
                    except Exception as e1:  # sin VPN: con lo último extraído
                        if sin_base:
                            raise
                        log(f"  manual · {k}: sin la base ({type(e1).__name__}); se usa la última extracción")
                        f(sin_base=True)
                        res.setdefault("_avisos", []).append(f"{k}: sin acceso a Clarion, se usó la última extracción")
                else:
                    fns[k]()
                res[k] = {"ok": True, "segundos": (dt.datetime.now() - t).seconds}
            except Exception as e:  # noqa: BLE001
                traceback.print_exc()
                res[k] = {"ok": False, "error": f"{type(e).__name__}: {e}"}
            log(f"  manual · {k}: {res[k]}")
        _grabar_estado(ultima_corrida=dt.datetime.now().isoformat(timespec="seconds"), motivo=motivo, resultado=res)
        _estado.update(ultimo=dt.datetime.now().isoformat(timespec="seconds"))
        return res
    finally:
        _estado.update(corriendo=False, capitulo=None)
        _lock.release()


def automatico(log=print):
    """Lo que corre solo: (1) si hay un mes cerrado nuevo (app de cierre o cierre formal), recalcula todo el manual consultando Clarion;
    (2) si no, recalcula sólo los capítulos vencidos por sus fuentes, con la última extracción de Clarion."""
    cerrado = _ultimo_cerrado()
    previo = _leer_estado().get("cierre_procesado")
    if cerrado and previo is None:          # primera vez: se toma el último cierre como ya procesado (el manual se generó a mano)
        _grabar_estado(cierre_procesado=cerrado)
        previo = cerrado
    if cerrado and cerrado != previo:
        r = generar(None, motivo=f"cierre de {cerrado}", log=log)
        if all(v.get("ok") for k, v in r.items() if not k.startswith("_")):
            _grabar_estado(cierre_procesado=cerrado, web_pendiente=cerrado)
        else:
            return r
    pend = _leer_estado().get("web_pendiente")
    if pend:                                   # versión web cifrada (Netlify): se publica después de cada cierre; si falla, se reintenta
        try:
            from . import publicar_netlify as W
            w = W.publicar(log=log, motivo=f"cierre de {pend}")
            _grabar_estado(web_pendiente=None, web=w, web_error=None)
            return {"web": w}
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            _grabar_estado(web_error=f"{dt.datetime.now().isoformat(timespec='seconds')} · {type(e).__name__}: {e}")
            return {"web_error": str(e)}
    v = vencidos()
    if v:
        return generar(v, sin_base=True, motivo="fuentes actualizadas: " + ", ".join(v), log=log)
    return None


def programador():
    """Hilo del servidor: a los 5 minutos del arranque y después cada 30 minutos mira si hay un cierre nuevo o fuentes nuevas.
    DESAB_MANUAL_SIN_PROGRAMADOR=1 lo apaga."""
    time.sleep(300)
    while True:
        try:
            automatico(log=lambda t: None)
        except Exception:
            traceback.print_exc()
        time.sleep(1800)


def estado() -> dict:
    caps = {}
    for c in CAPITULOS:
        p = DIR / f"{c}.json"
        caps[c] = {"generado": dt.datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds") if p.exists() else None}
    v = vencidos()
    for c in v:
        caps[c]["vencido"] = True
    e = _leer_estado()
    return {"capitulos": caps, "vencidos": v, "corriendo": _estado["corriendo"], "capitulo": _estado["capitulo"], "motivo": _estado["motivo"],
            "ultima_corrida": e.get("ultima_corrida"), "ultimo_motivo": e.get("motivo"), "cierre_procesado": e.get("cierre_procesado"),
            "resultado": e.get("resultado"), "web": e.get("web"), "web_pendiente": e.get("web_pendiente"), "web_error": e.get("web_error"),
            "regla": "Se recalcula solo: todo el manual con cada mes cerrado (app de cierre o cierre formal) y, cada 30 minutos, los capítulos cuyas "
                     "fuentes cambiaron (las de mercado y A3, como mucho una vez por día). También corre con «Actualizar todo». Después de cada cierre se vuelve a publicar la versión web cifrada."}


_iniciado = {"ok": False}


def rutas():
    import os
    from starlette.routing import Route
    from starlette.responses import JSONResponse
    import nucleo as N

    if not _iniciado["ok"]:
        _iniciado["ok"] = True
        if os.environ.get("DESAB_MANUAL_SIN_PROGRAMADOR") != "1":
            threading.Thread(target=programador, daemon=True, name="manual-direccion").start()

    async def h_cap(r):
        cap = r.path_params["cap"]
        if cap == "estado":
            return N.ok(**estado())
        if cap not in CAPITULOS:
            return JSONResponse({"error": "Capítulo desconocido."}, status_code=404)
        try:
            return N.ok(**leer(cap))
        except FileNotFoundError as e:
            return JSONResponse({"error": str(e)}, status_code=404)

    async def h_recalcular(r):
        if not N.edita(r):
            return N.solo_lectura()
        try:
            b = await r.json()
        except Exception:
            b = {}
        if _estado["corriendo"]:
            return N.ok(ya=True, **estado())
        caps = [c for c in (b.get("capitulos") or CAPITULOS) if c in CAPITULOS]
        threading.Thread(target=generar, kwargs={"capitulos": caps, "sin_base": bool(b.get("sin_base")), "motivo": "pedido de " + str(N.usuario(r)),
                                                 "log": lambda t: None}, daemon=True).start()
        return N.ok(iniciado=True, capitulos=caps)

    return [Route("/api/pentagono/manual/recalcular", h_recalcular, methods=["POST"]),
            Route("/api/pentagono/manual/{cap}", h_cap)]


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    a = sys.argv[1:]
    if "--auto" in a:
        print(automatico())
    else:
        caps = [a[a.index("--capitulo") + 1]] if "--capitulo" in a else None
        generar(caps, sin_base="--sin-base" in a)
