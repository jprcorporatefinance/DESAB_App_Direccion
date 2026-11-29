"""Valor por región, plaza, localidad y cliente (Tablero de la Dirección, #/territorio), 29/11/2026.

    GET /api/pentagono/territorio?periodo=ej|ltm&ej=AAAA&mes=AAAA-MM      mapa: regiones, plazas, localidades, modelo y conciliación
    GET /api/pentagono/territorio/ficha?nivel=empresa|region|plaza|localidad|cliente&id=...   ficha completa de una entidad

Criterio (sin cifras propias: abre la fuente única del EVA por plaza, rentabilidad.plazas_meses):
  * Región = la del ERP (tablas `regiones` y `region_suc`). Cada plaza va a la región donde vende la mayor parte de sus sucursales;
    Combustibles, Granos y las plazas sin sucursal en una región quedan en «Negocios centrales». Σ regiones + centrales = Σ plazas.
  * Cliente dentro de su plaza: cada renglón del estado de resultados y cada componente del capital de la plaza se reparte con su
    impulsor, de modo que Σ clientes = plaza al centavo:
        venta, gastos directos, estructura central y bienes de uso / caja: por venta de factura
        margen bruto: el propio de sus facturas + la diferencia de la plaza por venta
        bonificaciones, financiación de proveedores, stock y subsidio: por costo de lo vendido
        deudores: saldo propio de cuenta corriente (promedio de los cierres de mes del período), repartido entre plazas por venta
  * Localidad = la del código postal del cliente (datos/mapa_region.json); su EVA es Σ de sus clientes en las plazas de la región.
  * Capa simbólica: reglas con umbral, dueño y fuente (las de pentagono/datos/reglas_finanzas.json más las del territorio).
    Capa estadística: regresión ponderada por venta del margen EVA de cada localidad sobre las características de sus clientes y un
    árbol de decisión de tres niveles (reglas «si … entonces …»). Capa de explicación: puente exacto contra la referencia y frase.
"""
from __future__ import annotations

import json
import math
import threading

import numpy as np
import pandas as pd

import config as C
import nucleo as N

AQUI = N.AQUI / "pentagono"
F_REG = AQUI / "datos" / "territorio_regiones.json"
F_REGLAS = AQUI / "datos" / "reglas_finanzas.json"
F_BU = N.AQUI.parent / "DESAB_cierre" / "config" / "bienes_uso" / "registro_2026-06.json"
CENTRAL = "C"
CENTRAL_N = "Negocios centrales"
CHICO = 1000.0                     # factura chica: menos de USD 1.000
DIST_MAX = 60.0                    # km
# copia del ERP del 29/11/2026 (regiones + region_suc): se usa si no hay conexión
REG_FIJO = {"nombres": {"1": "Región I", "2": "Región II", "3": "Región III", "4": "Región IV"},
            "suc": {"1": 1, "3": 1, "17": 1, "38": 1, "40": 1, "41": 1, "42": 1, "43": 1, "45": 1, "48": 1, "49": 1, "50": 1, "51": 1, "52": 1,
                    "53": 1, "58": 1, "2": 2, "5": 2, "7": 2, "11": 2, "12": 2, "36": 2, "39": 2, "44": 2, "55": 2, "4": 3, "6": 3, "46": 3,
                    "47": 3, "60": 3, "57": 4, "59": 4},
            "fuente": "copia del ERP (tablas regiones y region_suc) del 29/11/2026"}
_cache: dict = {}
_lock = threading.Lock()


# ---------------------------------------------------------------- regiones del ERP
def regiones_erp(refrescar: bool = False) -> dict:
    if F_REG.exists() and not refrescar:
        return json.loads(F_REG.read_text(encoding="utf-8"))
    try:
        import datetime as dt
        import db
        cn = db.conectar()
        with cn.cursor() as cu:
            cu.execute("SELECT IdRegion, Descripcion FROM regiones WHERE IdStatus<>0")
            nom = {str(int(a)): str(b).strip().replace("Region", "Región") for a, b in cu.fetchall()}
            cu.execute("SELECT IdSucursal, IdRegion FROM region_suc WHERE IdStatus<>0")
            suc = {str(int(a)): int(b) for a, b in cu.fetchall()}
        cn.close()
        o = {"nombres": nom, "suc": suc, "fuente": f"ERP (tablas regiones y region_suc), leído el {dt.date.today():%d/%m/%Y}"}
    except Exception:
        o = REG_FIJO
    F_REG.parent.mkdir(exist_ok=True)
    F_REG.write_text(json.dumps(o, ensure_ascii=False, indent=1), encoding="utf-8")
    return o


# ---------------------------------------------------------------- utilidades
def _meses(periodo: str, ej: int | None, mes: str | None, ultimo: str) -> tuple[list[str], str]:
    from mercado import region as RG
    if periodo == "ltm":
        m = min(mes or ultimo, ultimo)
        return RG._meses(m, "ltm"), f"12 meses a {m}"
    ej = int(ej or (C.ejercicio(ultimo) if ultimo[5:7] == "06" else C.ejercicio(ultimo) - 1))
    M = [x for x in C.meses_ej(ej) if x <= ultimo]
    return M, f"EJ{str(ej)[2:]}" + (f" (jul a {M[-1]}, en curso)" if len(M) < 12 else "")


def _km(a, b):
    if not a or not b or a.get("lat") is None or b.get("lat") is None:
        return None
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    dl, dp = math.radians(b["lon"] - a["lon"]), p2 - p1
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def _div(a, b):
    return a / b if b else None


LINEAS = ["ventas", "mb", "bonif", "gastos", "central", "otros", "ebit", "fin", "nopat", "deudores", "stock", "bienes_uso", "caja_op",
          "capital", "proveedores", "proveedores_con_costo", "cargo", "subsidio", "eva"]
CRUDAS = ["v_raw", "c_raw", "mb_raw", "nfact", "v_chico", "v_fito", "v_fert", "v_sem", "v_otros", "c_corteva", "canje", "cobros"]


# ---------------------------------------------------------------- base: cliente × plaza con su parte de la plaza
def _base(periodo: str, ej: int | None, mes: str | None) -> dict:
    import rentabilidad
    from mercado import region as RG
    from mercado import fuentes as FU
    v = pd.read_pickle(RG.RAW / "ventas.pkl")
    v["ym"] = v.fecha.astype(str).str[:7]
    hoy = pd.Timestamp.today().strftime("%Y-%m")
    ultimo = max(x for x in v.ym.unique() if x < hoy)
    anios = sorted({C.ejercicio(m) for m in v.ym.unique() if "2012-07" <= m <= ultimo})
    periodo = periodo if periodo in ("ej", "ltm") else "ej"
    M, etq = _meses(periodo, ej, mes, ultimo)
    ctacte = rentabilidad.BI / "raw" / "costo" / "ctacte_movs.csv.gz"
    clave = (tuple(M), (RG.RAW / "ventas.pkl").stat().st_mtime, RG.ARCH.stat().st_mtime if RG.ARCH.exists() else 0,
             ctacte.stat().st_mtime if ctacte.exists() else 0, F_REG.stat().st_mtime if F_REG.exists() else 0)
    if clave in _cache:
        return _cache[clave]
    n = len(M)
    k = n / 12
    R = rentabilidad.plazas_meses(M)
    EV = {p["entidad"]: p for p in R["plazas"]}
    w, t = R["wacc"], R["tasa"]

    # primera compra de cada cliente (antigüedad y clientes nuevos)
    v["cli"] = v.idcli.astype(str)
    primera = v.groupby("cli").fecha.min().astype(str)
    v = v[v.ym.isin(M)].copy()
    v["plaza"] = v.suc.astype(int).map(lambda s: "Combustibles" if s == C.SUC_COMBUSTIBLES else C.S2P.get(s))
    v = v[v.plaza.notna()]
    a = pd.read_pickle(RG.RAW / "articulos.pkl")[["art", "rubro", "compania"]]
    v = v.merge(a, on="art", how="left")
    v["costo"] = v.costo_erp.fillna(0.0)
    v["mb"] = v.usd - v.costo
    fv = v.groupby("idtr").usd.transform("sum")
    v["v_chico"] = np.where((fv > 0) & (fv < CHICO), v.usd, 0.0)
    rub = v.rubro.fillna("")
    v["v_fito"] = np.where(rub == "FITOSANITARIOS", v.usd, 0.0)
    v["v_fert"] = np.where(rub == "FERTILIZANTES", v.usd, 0.0)
    v["v_sem"] = np.where(rub == "SEMILLAS", v.usd, 0.0)
    v["v_otros"] = v.usd - v.v_fito - v.v_fert - v.v_sem
    v["c_corteva"] = np.where(v.compania.fillna("").str.contains("CORTEVA"), v.costo, 0.0)
    v["compania"] = v.compania.fillna("Sin proveedor").str.strip().str.title()

    # región de cada plaza: la de sus sucursales con más venta en el período
    RE = regiones_erp()
    rsuc = {int(s): str(r) for s, r in RE["suc"].items()}
    vs = v.groupby(["plaza", "suc"]).usd.sum().reset_index()
    vs["reg"] = vs.suc.astype(int).map(rsuc)
    reg_plaza, cruces = {}, []
    for p in EV:
        x = vs[(vs.plaza == p) & vs.reg.notna()]
        if p in ("Combustibles", "Granos") or not len(x):
            reg_plaza[p] = CENTRAL
            continue
        g = x.groupby("reg").usd.sum()
        reg_plaza[p] = g.idxmax()
        for r_, s in g.items():
            if r_ != reg_plaza[p] and s > 0:
                cruces.append({"plaza": p, "region": RE["nombres"].get(r_, r_), "venta": float(s),
                               "sucursales": sorted(int(z) for z in x[x.reg == r_].suc.unique())})
    nom_reg = {**RE["nombres"], CENTRAL: CENTRAL_N}

    # deudores por cliente: saldo de cuenta corriente de insumos a cada cierre de mes, promedio del período
    deu_cli, canje_cli, cobro_cli = pd.Series(dtype=float), pd.Series(dtype=float), pd.Series(dtype=float)
    if ctacte.exists():
        m = pd.read_csv(ctacte, sep=";", usecols=["f_mov", "id_cliente", "imp_usd", "es_granos", "es_canje_granos"])
        m = m[m.es_granos == 0]
        m["ym"] = m.f_mov.str[:7]
        p_ = m.pivot_table(index="ym", columns="id_cliente", values="imp_usd", aggfunc="sum").fillna(0.0).sort_index()
        p_ = p_.reindex(pd.period_range(p_.index.min(), max(p_.index.max(), M[-1]), freq="M").astype(str)).fillna(0.0).cumsum()
        deu_cli = p_.reindex(M).fillna(0.0).mean().clip(lower=0.0)
        deu_cli.index = deu_cli.index.astype(int).astype(str)
        mm = m[m.ym.isin(M) & (m.imp_usd < 0)]
        cobro_cli = (-mm.groupby("id_cliente").imp_usd.sum())
        canje_cli = (-mm[mm.es_canje_granos == 1].groupby("id_cliente").imp_usd.sum())
        cobro_cli.index = cobro_cli.index.astype(int).astype(str)
        canje_cli.index = canje_cli.index.astype(int).astype(str)

    cp = v.groupby(["plaza", "cli"]).agg(v_raw=("usd", "sum"), c_raw=("costo", "sum"), mb_raw=("mb", "sum"), nfact=("idtr", "nunique"),
                                        v_chico=("v_chico", "sum"), v_fito=("v_fito", "sum"), v_fert=("v_fert", "sum"), v_sem=("v_sem", "sum"),
                                        v_otros=("v_otros", "sum"), c_corteva=("c_corteva", "sum")).reset_index()
    vc = cp.groupby("cli").v_raw.transform("sum")
    sh = np.where(vc > 0, cp.v_raw.clip(lower=0) / vc.where(vc > 0, 1), 0.0)
    cp["deu_raw"] = cp.cli.map(deu_cli).fillna(0.0).values * sh
    cp["canje"] = cp.cli.map(canje_cli).fillna(0.0).values * sh
    cp["cobros"] = cp.cli.map(cobro_cli).fillna(0.0).values * sh
    # clientes con saldo y sin compras en el período: van a su plaza principal histórica (no se pierde su capital)
    sin = deu_cli[(deu_cli > 1) & ~deu_cli.index.isin(cp.cli.unique())]
    if len(sin):
        vh = pd.read_pickle(RG.RAW / "ventas.pkl")[["idcli", "suc", "usd"]]
        vh["plaza"] = vh.suc.astype(int).map(C.S2P)
        pp = vh.dropna().groupby(["idcli", "plaza"]).usd.sum().reset_index().sort_values("usd").groupby("idcli").plaza.last()
        pp.index = pp.index.astype(str)
        extra = pd.DataFrame({"plaza": sin.index.map(pp), "cli": sin.index, "deu_raw": sin.values})
        extra = extra[extra.plaza.notna()]
        cp = pd.concat([cp, extra], ignore_index=True).fillna(0.0)

    # reparto de cada plaza en sus clientes (Σ = plaza)
    partes = []
    for p, x in cp.groupby("plaza"):
        P = EV.get(p)
        if P is None:
            continue
        x = x.copy()
        sv, sc_, sm, sd = x.v_raw.sum(), x.c_raw.clip(lower=0).sum(), x.mb_raw.sum(), x.deu_raw.sum()
        fv_ = x.v_raw / sv if sv else 1 / len(x)
        fc_ = x.c_raw.clip(lower=0) / sc_ if sc_ else fv_
        fd_ = x.deu_raw / sd if sd > 0 else fv_
        x["ventas"] = P["ventas"] * fv_
        x["mb"] = x.mb_raw + (P["mb"] - sm) * fv_
        x["bonif"] = P["bonif"] * fc_
        x["gastos"] = P["gastos"] * fv_
        x["central"] = P["central"] * fv_
        otros = P["ebit"] - P["mb"] - P["bonif"] - P["gastos"] - P["central"]
        x["otros"] = otros * fv_
        x["ebit"] = x.mb + x.bonif + x.gastos + x.central + x.otros
        x["fin"] = P["intereses"] * fc_
        x["nopat"] = (x.ebit + x.fin) * (1 - t)
        x["deudores"] = P["deudores"] * fd_
        x["stock"] = P.get("stock", 0.0) * fc_
        x["bienes_uso"] = P.get("bienes_uso", 0.0) * fv_
        x["caja_op"] = P.get("caja_op", 0.0) * fv_
        x["capital"] = x.deudores + x.stock + x.bienes_uso + x.caja_op
        x["proveedores"] = P.get("proveedores", 0.0) * fc_
        x["proveedores_con_costo"] = P.get("proveedores_con_costo", 0.0) * fc_
        x["cargo"] = w * x.capital * k
        x["subsidio"] = P["subsidio"] * fc_
        x["eva"] = x.nopat - x.cargo + x.subsidio
        partes.append(x)
    cp = pd.concat(partes, ignore_index=True)
    cp["region"] = cp.plaza.map(reg_plaza)

    # localidad de cada cliente
    O = RG._leer()
    loc_cli, nombres, co = O.get("clientes") or {}, O.get("nombres") or {}, O.get("coord") or {}
    cp["loc"] = cp.cli.map(lambda c: loc_cli.get(c) or None)
    cp["primera"] = cp.cli.map(primera)
    geo = FU.PLAZAS_GEO
    cp["km"] = [(_km(co.get(l), geo.get(p)) if isinstance(l, str) else None) for l, p in zip(cp["loc"], cp.plaza)]

    # proveedores de lo vendido (costo por compañía del artículo) por cliente × plaza
    cpc = v.groupby(["plaza", "cli", "compania"]).costo.sum().reset_index()

    nmin = M[0]
    out = {"M": M, "etq": etq, "periodo": periodo, "ej": C.ejercicio(M[-1]) if periodo == "ej" else None, "ultimo": ultimo, "anios": anios,
           "n": n, "k": k, "w": w, "t": t, "R": R, "EV": EV, "reg_plaza": reg_plaza, "nom_reg": nom_reg, "cruces": cruces, "RE": RE,
           "cp": cp, "cpc": cpc, "nombres": nombres, "co": co, "nmin": nmin, "geo": geo}
    if len(_cache) > 6:
        _cache.clear()
    _cache[clave] = out
    return out


# ---------------------------------------------------------------- métricas de una entidad (un grupo de renglones cliente × plaza)
def _metricas(x: pd.DataFrame, B: dict, canon: dict | None = None) -> dict:
    k, w = B["k"], B["w"]
    o = {c: float(x[c].sum()) for c in LINEAS + CRUDAS if c in x}
    if canon:                                      # la plaza / Granos sin clientes: sus cifras canónicas
        for c in LINEAS:
            if c in canon:
                o[c] = float(canon[c])
        o["mb"] = float(canon.get("mb", o.get("mb", 0)))
        o["fin"] = float(canon.get("intereses", o.get("fin", 0)))
        o["otros"] = o["ebit"] - o["mb"] - o["bonif"] - o["gastos"] - o["central"]
        o["capital"] = o.get("deudores", 0) + o.get("stock", 0) + o.get("bienes_uso", 0) + o.get("caja_op", 0) or float(canon.get("capital", 0))
    V = o.get("ventas", 0.0)
    Va = V / k if k else V
    o["costo"] = V - o.get("mb", 0.0)
    o["impuesto"] = o.get("nopat", 0.0) - o.get("ebit", 0.0) - o.get("fin", 0.0)
    o["roic"] = _div(o.get("nopat", 0) / k, o.get("capital", 0)) if o.get("capital", 0) > 1 else None
    o["spread"] = o["roic"] - w if o["roic"] is not None else None
    o["margen_nopat"] = _div(o.get("nopat", 0), V)
    o["rotacion"] = _div(Va, o.get("capital", 0)) if o.get("capital", 0) > 1 else None
    o["dias_cobro"] = _div(o.get("deudores", 0), Va) * 365 if Va > 0 else None
    o["dias_stock"] = _div(o.get("stock", 0), o["costo"] / k) * 365 if o["costo"] > 0 else None
    o["bu_venta"] = _div(o.get("bienes_uso", 0) + o.get("caja_op", 0), Va)
    o["prov_capital"] = _div(o.get("proveedores", 0), o.get("capital", 0))
    # características de los clientes
    if "cli" in x and len(x):
        cv = x.groupby("cli").agg(v=("v_raw", "sum"), eva=("eva", "sum"), primera=("primera", "first"))
        act = cv[cv.v > 0]
        vr = o.get("v_raw", 0.0)
        o["clientes"] = int(len(act))
        o["venta_cliente"] = _div(V, len(act))
        o["venta_mediana"] = float(act.v.median()) if len(act) else None
        o["mb_factura"] = _div(o.get("mb_raw", 0), vr)
        o["ticket"] = _div(vr, o.get("nfact", 0))
        o["facturas_cliente"] = _div(o.get("nfact", 0), len(act))
        o["chicos"] = _div(o.get("v_chico", 0), vr)
        o["fito"], o["fert"], o["sem"], o["otros_rubros"] = (_div(o.get(c, 0), vr) for c in ("v_fito", "v_fert", "v_sem", "v_otros"))
        o["corteva"] = _div(o.get("c_corteva", 0), o.get("c_raw", 0))
        o["canje"] = _div(o.get("canje", 0), o.get("cobros", 0))
        o["top3"] = _div(float(act.v.sort_values(ascending=False).head(3).sum()), vr) if vr else None
        o["destruyen_venta"] = _div(float(act[act.eva < 0].v.sum()), vr) if vr else None
        o["crean"], o["destruyen"] = int((cv.eva > 0).sum()), int((cv.eva < 0).sum())
        prim = pd.to_datetime(act.primera, errors="coerce")
        fin = pd.Timestamp(B["M"][-1] + "-28")
        o["antiguedad"] = float(((fin - prim).dt.days / 365.25).median()) if len(prim.dropna()) else None
        o["nuevos"] = _div(float(act[act.primera.astype(str) >= B["nmin"] + "-01"].v.sum()), vr) if vr else None
        kk = x[x.km.notna() & (x.v_raw > 0)]
        o["km"] = float(np.average(kk.km, weights=kk.v_raw)) if len(kk) and kk.v_raw.sum() > 0 else None
    return o


CARAC = [  # clave, nombre, unidad, «mejor si»
    ("dias_cobro", "Días de cobro", "d", "bajo"), ("mb_factura", "Margen de factura", "p", "alto"), ("venta_cliente", "Venta por cliente", "usd", "alto"),
    ("ticket", "Factura promedio", "usd", "alto"), ("chicos", "Venta en facturas chicas", "p", "bajo"), ("fito", "Fitosanitarios", "p", None),
    ("fert", "Fertilizantes", "p", None), ("sem", "Semillas", "p", None), ("corteva", "Costo Corteva", "p", None), ("canje", "Cobrado en granos", "p", None),
    ("top3", "Peso de los 3 mayores", "p", "bajo"), ("destruyen_venta", "Venta de clientes que destruyen", "p", "bajo"),
    ("antiguedad", "Antigüedad mediana", "a", "alto"), ("nuevos", "Venta de clientes nuevos", "p", None), ("km", "Distancia a la plaza", "km", "bajo"),
    ("facturas_cliente", "Facturas por cliente", "x", "alto"), ("dias_stock", "Días de stock", "d", "bajo"), ("bu_venta", "Bienes de uso y caja por venta", "p", "bajo")]
MODELO_X = ["dias_cobro", "mb_factura", "venta_cliente", "chicos", "fito", "fert", "sem", "corteva", "canje", "top3", "antiguedad", "km", "facturas_cliente"]


# ---------------------------------------------------------------- entidades del mapa
def _entidades(B: dict) -> dict:
    cp, EV = B["cp"], B["EV"]
    plazas = {}
    for p, P in EV.items():
        x = cp[cp.plaza == p]
        o = _metricas(x, B, canon=P)
        o.update(nombre=p, region=B["reg_plaza"][p], tipo=P["tipo"], lat=(B["geo"].get(p) or {}).get("lat"), lon=(B["geo"].get(p) or {}).get("lon"))
        plazas[p] = o
    regiones = {}
    for r in sorted(set(B["reg_plaza"].values()), key=lambda r: (r == CENTRAL, r)):
        ps = [p for p, rr in B["reg_plaza"].items() if rr == r]
        x = cp[cp.region == r]
        o = _metricas(x, B)
        for c in LINEAS:                           # Σ plazas canónicas (incluye Granos, que no tiene clientes)
            o[c] = sum(plazas[p].get(c, 0.0) for p in ps)
        o.update({kk: vv for kk, vv in _metricas(pd.DataFrame([{c: o[c] for c in LINEAS}]), B).items() if kk in ("costo", "impuesto", "roic", "spread", "margen_nopat", "rotacion", "dias_cobro", "dias_stock", "bu_venta", "prov_capital")})
        o.update(id=r, nombre=B["nom_reg"].get(r, r), plazas=sorted(ps, key=lambda p: -plazas[p]["ventas"]))
        regiones[r] = o
    locs = {}
    xl = cp[cp["loc"].notna()]
    for (r, l), x in xl.groupby(["region", "loc"]):
        o = _metricas(x, B)
        c = B["co"].get(l) or {}
        pz = x.groupby("plaza").ventas.sum().sort_values(ascending=False)
        o.update(id=f"{r}|{l}", region=r, nombre=c.get("n") or l.split("|")[0].title(), provincia=c.get("prov"), depto=c.get("depto"),
                 depto_n=c.get("depto_n"), lat=c.get("lat"), lon=c.get("lon"), plaza=pz.index[0] if len(pz) else None,
                 plazas=[{"n": a, "ventas": float(b)} for a, b in pz.items()])
        locs[o["id"]] = o
    sin = cp[cp["loc"].isna()]
    sin_ubicar = {r: {"eva": float(x.eva.sum()), "ventas": float(x.ventas.sum()), "clientes": int(x[x.v_raw > 0].cli.nunique())} for r, x in sin.groupby("region")}
    emp = _metricas(cp, B)
    for c in LINEAS:
        emp[c] = sum(p.get(c, 0.0) for p in plazas.values())
    emp.update({kk: vv for kk, vv in _metricas(pd.DataFrame([{c: emp[c] for c in LINEAS}]), B).items() if kk in ("costo", "impuesto", "roic", "spread", "margen_nopat", "rotacion", "dias_cobro", "dias_stock", "bu_venta", "prov_capital")})
    emp.update(id="empresa", nombre="DESAB (plazas y negocios)")
    rs = [r for r in regiones if r != CENTRAL]
    ins = _metricas(cp[cp.region.isin(rs)], B)
    for c in LINEAS:
        ins[c] = sum(regiones[r].get(c, 0.0) for r in rs)
    ins.update({kk: vv for kk, vv in _metricas(pd.DataFrame([{c: ins[c] for c in LINEAS}]), B).items() if kk in ("costo", "impuesto", "roic", "spread", "margen_nopat", "rotacion", "dias_cobro", "dias_stock", "bu_venta", "prov_capital")})
    ins.update(id="insumos", nombre="las cuatro regiones")
    return {"plazas": plazas, "regiones": regiones, "localidades": locs, "sin_ubicar": sin_ubicar, "empresa": emp, "insumos": ins}


# ---------------------------------------------------------------- capa estadística: qué explica el EVA de una localidad
def _modelo(locs: dict, B: dict) -> dict:
    xs = [o for o in locs.values() if o["region"] != CENTRAL and o.get("ventas", 0) >= 25_000 and all(o.get(c) is not None for c in MODELO_X)]
    if len(xs) < 20:
        return {"n": len(xs), "aviso": "pocas localidades con datos completos"}
    X = np.array([[o[c] for c in MODELO_X] for o in xs], float)
    y = np.array([o["eva"] / o["ventas"] for o in xs])
    wv = np.array([o["ventas"] for o in xs])
    wn = wv / wv.sum()
    mu = wn @ X
    sd = np.sqrt(wn @ (X - mu) ** 2)
    sd[sd == 0] = 1
    Z = (X - mu) / sd
    ym = wn @ y
    lam = 0.05
    A = Z.T @ (Z * wn[:, None]) + lam * np.eye(Z.shape[1])
    beta = np.linalg.solve(A, Z.T @ (wn * (y - ym)))
    pred = ym + Z @ beta
    r2 = 1 - (wn @ (y - pred) ** 2) / (wn @ (y - ym) ** 2)
    def _corr(j):
        d = np.sqrt(np.cov(Z[:, j], aweights=wv) * np.cov(y, aweights=wv))
        return float(np.cov(Z[:, j], y, aweights=wv)[0, 1] / d) if d > 0 else None
    corr = [_corr(j) for j in range(Z.shape[1])]
    nom = dict((c[0], c[1]) for c in CARAC)
    uni = dict((c[0], c[2]) for c in CARAC)
    coef = sorted([{"x": c, "n": nom.get(c, c), "u": uni.get(c), "beta": float(beta[j]), "corr": corr[j], "media": float(mu[j]), "desvio": float(sd[j])}
                   for j, c in enumerate(MODELO_X)], key=lambda d: -abs(d["beta"]))
    # aporte de cada característica en cada localidad (exacto para el modelo lineal): β·z × venta
    aportes = {}
    for i, o in enumerate(xs):
        a = [{"x": c, "n": nom.get(c, c), "usd": float(beta[j] * Z[i, j] * o["ventas"]), "valor": float(X[i, j]), "media": float(mu[j])} for j, c in enumerate(MODELO_X)]
        aportes[o["id"]] = sorted(a, key=lambda d: d["usd"])
    # árbol de decisión de tres niveles: reglas «si … entonces …»
    reglas = []
    try:
        from sklearn.tree import DecisionTreeRegressor
        tr = DecisionTreeRegressor(max_depth=3, min_samples_leaf=max(6, len(xs) // 25), random_state=0).fit(X, y, sample_weight=wv)
        T = tr.tree_
        hojas = tr.apply(X)

        def camino(nodo, conds):
            if T.children_left[nodo] == -1:
                idx = np.where(hojas == nodo)[0]
                ev = float(sum(xs[i]["eva"] for i in idx))
                reglas.append({"si": conds, "margen_eva": float(np.average(y[idx], weights=wv[idx])) if len(idx) else None, "localidades": int(len(idx)),
                               "ventas": float(wv[idx].sum()), "eva": ev, "ejemplos": [xs[i]["nombre"] for i in sorted(idx, key=lambda i: -wv[i])[:4]]})
                return
            j, u = T.feature[nodo], float(T.threshold[nodo])
            c = MODELO_X[j]
            camino(T.children_left[nodo], conds + [{"x": c, "n": nom.get(c, c), "u": uni.get(c), "op": "≤", "valor": u}])
            camino(T.children_right[nodo], conds + [{"x": c, "n": nom.get(c, c), "u": uni.get(c), "op": ">", "valor": u}])
        camino(0, [])
        reglas.sort(key=lambda r: r["margen_eva"] if r["margen_eva"] is not None else 0)
    except Exception as e:                       # sin sklearn: sólo la regresión
        reglas = [{"aviso": str(e)}]
    return {"n": len(xs), "r2": float(r2), "y": "EVA ÷ venta de la localidad", "coef": coef, "reglas": reglas, "aportes": aportes,
            "metodo": "Regresión lineal ponderada por venta (ridge λ = 0,05) del EVA por cada USD vendido sobre las características "
                      "estandarizadas de sus clientes; aporte de cada característica = β × desvío estandarizado × venta (exacto para el "
                      "modelo lineal). Árbol de decisión de tres niveles con hoja mínima, ponderado por venta. Localidades con venta ≥ USD 25 mil."}


# ---------------------------------------------------------------- capa simbólica: reglas
def _fuentes_reglas() -> dict:
    try:
        return {r["id"]: r for r in json.loads(F_REGLAS.read_text(encoding="utf-8"))["reglas"]}
    except Exception:
        return {}


LIBRO = {"libro": "Finanzas Neurosimbólicas", "autor": "Juan Pablo Rossi", "doc": 3113}


def _reglas(o: dict, ref: dict, B: dict, puente: dict) -> list[dict]:
    FR = _fuentes_reglas()
    fu = lambda *ids: [f for i in ids for f in (FR.get(i) or {}).get("fuentes", [])][:3] or [dict(LIBRO, pagina=5, capitulo=4)]
    pz = {p["clave"]: p["usd"] for p in puente.get("piezas", [])}
    rr = []

    def R(id_, nombre, valor, op, umbral, u, impacto, duenio, accion, fuentes, base=None):
        if valor is None or umbral is None:
            return
        ok = valor > umbral if op == ">" else valor >= umbral if op == "≥" else valor <= umbral
        rr.append({"id": id_, "nombre": nombre, "valor": valor, "op": op, "umbral": umbral, "u": u, "cumple": bool(ok), "impacto": impacto,
                   "duenio": duenio, "accion": None if ok else accion, "fuentes": fuentes, "base": base})
    w, k = B["w"], B["k"]
    Va = o["ventas"] / k if k else 0
    R("T1", "El capital rinde más de lo que cuesta", o.get("roic"), ">", w, "p", o["eva"], "Director financiero",
      "Subir el margen o bajar el capital hasta que el ROIC supere el WACC.", fu("I1"), "ROIC contra WACC")
    R("T2", "El margen paga el costo de servir", o.get("ebit"), ">", 0, "usd", o.get("ebit"), "Gerente comercial de la región",
      "Revisar precios y gastos directos: el margen bruto más las bonificaciones no cubre los gastos de la plaza y su parte de la estructura.", fu("W4"), "EBIT")
    if ref.get("dias_cobro") is not None and o.get("dias_cobro") is not None:
        lib = max(0.0, (o["dias_cobro"] - ref["dias_cobro"]) / 365 * Va)
        R("T3", "Cobra en el plazo de la referencia (+15 días)", o["dias_cobro"], "≤", ref["dias_cobro"] + 15, "d", pz.get("deudores"), "Créditos y cobranzas",
          f"Llevar el cobro a {ref['dias_cobro']:.0f} días libera USD {lib / 1e3:,.0f} mil de capital (USD {w * lib * k / 1e3:,.0f} mil de EVA en el período).".replace(",", "."),
          fu("W1", "W5"), f"referencia {ref['dias_cobro']:.0f} días")
    R("T4", "Las facturas chicas pesan poco", o.get("chicos"), "≤", 0.10, "p", None, "Gerente comercial de la región",
      "Pedido mínimo o canal de retiro para las facturas de menos de USD 1.000.", fu("W4"), "≤ 10 % de la venta")
    R("T5", "La cartera no depende de pocos clientes", o.get("top3"), "≤", 0.40, "p", None, "Director comercial",
      "Diversificar: los tres mayores clientes pesan demasiado (riesgo de crédito y de negociación).", [dict(LIBRO, pagina=19, capitulo=18)], "≤ 40 % de la venta")
    R("T6", "Poca venta en clientes que destruyen valor", o.get("destruyen_venta"), "≤", 0.35, "p", None, "Gerente comercial de la región",
      "Recalificar a los clientes que destruyen valor: precio, plazo o forma de pago (cotizador con recargo WACC·d/365).", fu("W1"), "≤ 35 % de la venta")
    if ref.get("venta_cliente"):
        R("T7", "Escala por cliente suficiente", o.get("venta_cliente"), "≥", 0.6 * ref["venta_cliente"], "usd", None, "Gerente comercial de la región",
          "Cartera atomizada: el costo de servir es casi fijo por cliente; concentrar visitas o pasar los chicos a un canal más barato.", fu("W4"), "60 % de la referencia")
    R("T8", "Dependencia de Corteva acotada", o.get("corteva"), "≤", 0.50, "p", None, "Compras",
      "Más de la mitad del costo es Corteva: el rebate condicionado manda; pagar en término (regla W3).", fu("W3"), "≤ 50 % del costo")
    R("T9", "Clientes cerca de la plaza", o.get("km"), "≤", DIST_MAX, "km", None, "Logística",
      "Clientes lejos de la plaza: flete y visita caros; atender desde la plaza más cercana o cobrar el flete.", [dict(LIBRO, pagina=7, capitulo=6)], f"≤ {DIST_MAX:.0f} km")
    if ref.get("dias_stock") is not None and o.get("dias_stock") is not None:
        R("T10", "Stock en línea con la referencia (+15 días)", o["dias_stock"], "≤", ref["dias_stock"] + 15, "d", pz.get("stock"), "Logística de abastecimiento",
          "Bajar el stock al nivel de la referencia: comprar más cerca de la campaña.", fu("W5"), f"referencia {ref['dias_stock']:.0f} días")
    return rr


# ---------------------------------------------------------------- explicación: puente exacto contra la referencia
PIEZAS = [("mb", "Margen bruto"), ("bonif", "Bonificaciones y recuperos"), ("gastos", "Gastos directos"), ("central", "Estructura central"),
          ("otros", "Otros resultados"), ("fin", "Financiación de proveedores"), ("deudores", "Capital en clientes"), ("stock", "Capital en stock"),
          ("bienes_uso", "Capital en bienes de uso y caja"), ("subsidio", "Subsidio de tasa")]


def _puente(o: dict, ref: dict, B: dict) -> dict:
    """EVA = V·Σ(renglón ÷ V)·(1 − t) − WACC·k·V·Σ(capital ÷ V) + subsidio. Con la venta propia y los ratios de la referencia se obtiene
    el EVA «a ratios de la referencia»; la diferencia se reparte sin residuo en cada renglón (el modelo es lineal en cada ratio, así que
    el valor de Shapley de cada palanca es exactamente su término)."""
    V, Vr = o.get("ventas", 0.0), ref.get("ventas", 0.0)
    if not V or not Vr:
        return {"piezas": []}
    w, t, k = B["w"], B["t"], B["k"]
    piezas = []
    for c, n in PIEZAS:
        d = o.get(c, 0.0) / V - ref.get(c, 0.0) / Vr
        if c in ("deudores", "stock"):
            usd = -w * k * V * d
        elif c == "bienes_uso":
            d = (o.get("bienes_uso", 0) + o.get("caja_op", 0)) / V - (ref.get("bienes_uso", 0) + ref.get("caja_op", 0)) / Vr
            usd = -w * k * V * d
        elif c == "subsidio":
            usd = V * d
        else:
            usd = V * d * (1 - t)
        piezas.append({"clave": c, "n": n, "usd": usd, "ratio": o.get(c, 0.0) / V if c != "bienes_uso" else (o.get("bienes_uso", 0) + o.get("caja_op", 0)) / V,
                       "ratio_ref": ref.get(c, 0.0) / Vr if c != "bienes_uso" else (ref.get("bienes_uso", 0) + ref.get("caja_op", 0)) / Vr})
    eva_ref = ref["eva"] / Vr * V
    return {"eva": o["eva"], "eva_a_ref": eva_ref, "diferencia": o["eva"] - eva_ref, "piezas": piezas, "referencia": ref.get("nombre"),
            "cierre": o["eva"] - eva_ref - sum(p["usd"] for p in piezas)}


def _conclusion(o: dict, ref: dict, B: dict, puente: dict, reglas: list, aportes: list | None) -> dict:
    fu = lambda v: ("−" if v < 0 else "") + (f"{abs(v) / 1e6:,.2f} M" if abs(v) >= 1e6 else f"{abs(v) / 1e3:,.0f} mil").replace(",", "X").replace(".", ",").replace("X", ".")
    pc = lambda v: f"{v * 100:,.1f} %".replace(".", ",")
    crea = o["eva"] >= 0
    tit = f"{o['nombre']} {'crea' if crea else 'destruye'} USD {fu(abs(o['eva']))} de valor"
    sub = (f"ROIC {pc(o['roic'])} contra un WACC de {pc(B['w'])}" if o.get("roic") is not None else "sin capital asignado") + \
          (f"; con los ratios de {ref.get('nombre')} daría USD {fu(puente.get('eva_a_ref', 0))}." if puente.get("piezas") else ".")
    pz = sorted(puente.get("piezas", []), key=lambda p: p["usd"])
    malas = [p for p in pz if p["usd"] < -500][:3]
    buenas = [p for p in reversed(pz) if p["usd"] > 500][:3]
    porque = []
    for p in malas:
        porque.append({"signo": "-", "clave": p["clave"], "usd": p["usd"], "texto": f"{p['n']}: resta USD {fu(-p['usd'])} contra {ref.get('nombre')} "
                                             f"({pc(abs(p['ratio']))} de la venta contra {pc(abs(p['ratio_ref']))})."})
    for p in buenas:
        porque.append({"signo": "+", "clave": p["clave"], "usd": p["usd"], "texto": f"{p['n']}: suma USD {fu(p['usd'])} ({pc(abs(p['ratio']))} de la venta contra {pc(abs(p['ratio_ref']))})."})
    falla = [r for r in reglas if not r["cumple"]]
    modelo = []
    if aportes:
        for a in aportes[:2]:
            if a["usd"] < -500:
                modelo.append({"signo": "-", "texto": f"{a['n']} ({_fmt(a['valor'], a['x'])} contra {_fmt(a['media'], a['x'])} de las localidades) explica USD {fu(a['usd'])}."})
        for a in reversed(aportes[-2:]):
            if a["usd"] > 500:
                modelo.append({"signo": "+", "texto": f"{a['n']} ({_fmt(a['valor'], a['x'])} contra {_fmt(a['media'], a['x'])}) explica +USD {fu(a['usd'])}."})
    return {"titulo": tit, "bajada": sub, "porque": porque, "reglas_falladas": [{"id": r["id"], "nombre": r["nombre"], "accion": r["accion"]} for r in falla],
            "modelo": modelo, "crea": crea}


def _fmt(v, x):
    u = dict((c[0], c[2]) for c in CARAC).get(x)
    if v is None:
        return "–"
    if u == "p":
        return f"{v * 100:,.0f} %".replace(",", ".")
    if u == "d":
        return f"{v:,.0f} días".replace(",", ".")
    if u == "km":
        return f"{v:,.0f} km".replace(",", ".")
    if u == "a":
        return f"{v:,.1f} años".replace(".", ",")
    if u == "usd":
        return ("USD " + (f"{v / 1e3:,.0f} mil" if abs(v) >= 1e3 else f"{v:,.0f}")).replace(",", ".")
    return f"{v:,.1f}".replace(".", ",")


# ---------------------------------------------------------------- composición del capital
def _bienes_uso(B: dict) -> dict:
    """Registro de bienes de uso del cierre (Contabilidad) por plaza, según la sucursal asignada a cada bien."""
    if not F_BU.exists():
        return {}
    d = json.loads(F_BU.read_text(encoding="utf-8"))
    asig = d.get("asignacion") or {}
    tok = {p: [t_.strip() for t_ in ts] for p, ts in {**C.TOKENS}.items()}
    tok["General Villegas"] = tok["General Villegas"] + ["VILLEGAS", "GVI"]
    tok["Villa Dolores"] = tok["Villa Dolores"] + ["DOLORES"]

    def plaza_de(s):
        s = (s or "").upper()
        if "CMB" in s or "COMBUST" in s:
            return "Combustibles"
        if "GRANO" in s or "ACOPIO" in s:
            return "Granos"
        for p, ts in tok.items():
            if any(t_ and t_ in s for t_ in ts if len(t_) > 2):
                return p
        return "Central"
    filas = []
    for b in d.get("partidas", []):
        if b.get("abm") and b["abm"] != "ACTIVO":
            continue
        a = asig.get(b["bien"]) or [{"sucursal": "", "pct": 1.0}]
        for x in a:
            pc = float(x.get("pct") or 1.0)
            filas.append({"plaza": plaza_de(x.get("sucursal")), "sucursal": x.get("sucursal") or "sin asignar", "clase": (b.get("clase") or "").title(),
                          "bien": b["bien"], "desc": b.get("desc"), "anio": b.get("anio"), "vo": (b.get("vo") or 0) * pc,
                          "res": (b.get("res") or 0) * pc, "amort": (b.get("amort_ej") or 0) * pc, "vu": b.get("vu"), "transc": b.get("transc")})
    df = pd.DataFrame(filas)
    out = {}
    tot_bu = sum((p.get("bienes_uso") or 0) for p in B["EV"].values())
    fx = tot_bu / (df.res.sum() or 1)              # pesos reexpresados del cierre → USD del capital canónico
    for c_ in ("vo", "res", "amort"):
        df[c_] = df[c_] * fx
    tot_res = df.res.sum() or 1
    for p, x in df.groupby("plaza"):
        cl = x.groupby("clase").agg(n=("bien", "count"), vo=("vo", "sum"), res=("res", "sum"), amort=("amort", "sum")).sort_values("res", ascending=False)
        out[p] = {"n": int(len(x)), "vo": float(x.vo.sum()), "res": float(x.res.sum()), "amort": float(x.amort.sum()), "peso": float(x.res.sum() / tot_res),
                  "edad": float(np.average(2026 - x.anio.fillna(2026), weights=x.vo.clip(lower=1e-6) + 1e-9)),
                  "amortizados": float(x[x.res <= 0.01].vo.sum() / (x.vo.sum() or 1)),
                  "clases": [{"n": a, "bienes": int(r.n), "vo": float(r.vo), "res": float(r.res), "amort": float(r.amort)} for a, r in cl.iterrows()],
                  "mayores": [{"bien": r.bien, "desc": r.desc, "clase": r.clase, "anio": r.anio, "res": float(r.res), "vo": float(r.vo), "sucursal": r.sucursal}
                              for r in x.sort_values("res", ascending=False).head(8).itertuples()]}
    return {"plazas": out, "fuente": f"Registro de bienes de uso de Contabilidad ({d.get('fuente')}, cierre {d.get('cierre')}); pesos reexpresados del "
                                     f"cierre llevados a USD con el total de bienes de uso del capital (1 USD = {1 / fx:,.0f} $ de registro)".replace(",", "."),
            "total_res": float(tot_res)}


# ---------------------------------------------------------------- API
def mapa(periodo: str = "ej", ej: int | None = None, mes: str | None = None) -> dict:
    B = _base(periodo, ej, mes)
    clave = ("mapa", id(B))
    if clave in _cache:
        return _cache[clave]
    E = _entidades(B)
    MO = _modelo(E["localidades"], B)
    pick = ["ventas", "mb", "ebit", "nopat", "capital", "deudores", "stock", "bienes_uso", "caja_op", "proveedores", "eva", "roic", "spread", "margen_nopat",
            "rotacion", "dias_cobro", "dias_stock", "clientes", "venta_cliente", "mb_factura", "chicos", "top3", "destruyen_venta", "km", "canje", "corteva",
            "crean", "destruyen", "cargo", "subsidio", "fin"]
    sel = lambda o, extra=(): {kk: o.get(kk) for kk in list(pick) + list(extra)}
    emp_eva = None
    try:
        import rentabilidad
        f = next((x for x in rentabilidad.serie()["filas"] if x["ej"] == B["ej"]), None) if B["ej"] else None
        emp_eva = f["eva"] * 1e6 if f and len(B["M"]) == 12 else None
    except Exception:
        pass
    out = {"periodo": B["periodo"], "etiqueta": B["etq"], "meses": [B["M"][0], B["M"][-1]], "n_meses": B["n"], "ej": B["ej"], "ejercicios": [a for a in B["anios"] if a >= 2014],
           "wacc": B["w"], "tasa": B["t"], "fuente_regiones": B["RE"].get("fuente"), "cruces": B["cruces"],
           "empresa": sel(E["empresa"], ("nombre",)), "insumos": sel(E["insumos"], ("nombre",)),
           "regiones": [sel(o, ("id", "nombre", "plazas")) for o in E["regiones"].values()],
           "plazas": {p: sel(o, ("nombre", "region", "tipo", "lat", "lon")) for p, o in E["plazas"].items()},
           "localidades": [sel(o, ("id", "nombre", "region", "provincia", "depto", "depto_n", "lat", "lon", "plaza")) for o in E["localidades"].values()],
           "sin_ubicar": E["sin_ubicar"],
           "modelo": {kk: vv for kk, vv in MO.items() if kk != "aportes"},
           "conciliacion": {"regiones": sum(o["eva"] for o in E["regiones"].values()), "plazas": sum(o["eva"] for o in E["plazas"].values()),
                            "clientes": float(B["cp"].eva.sum()), "sin_clientes": sum(o["eva"] for p, o in E["plazas"].items() if not (B["cp"].plaza == p).any()),
                            "insumos": E["insumos"]["eva"], "empresa": emp_eva,
                            "sin_asignar": (emp_eva - sum(o["eva"] for o in E["plazas"].values())) if emp_eva is not None else None},
           "criterio": __doc__}
    out = N.limpio(out)
    _cache[clave] = out
    _cache[("E", id(B))] = (E, MO)
    return out


def ficha(nivel: str, id_: str, periodo: str = "ej", ej: int | None = None, mes: str | None = None) -> dict:
    B = _base(periodo, ej, mes)
    mapa(periodo, ej, mes)
    E, MO = _cache[("E", id(B))]
    cp = B["cp"]
    nivel = nivel or "empresa"
    hijos, x = [], cp
    if nivel == "empresa":
        o, ref = E["empresa"], E["empresa"]
        hijos = [("region", r["id"], r) for r in E["regiones"].values()]
    elif nivel == "region":
        o = E["regiones"][id_]
        ref = E["insumos"] if id_ != CENTRAL else E["empresa"]
        x = cp[cp.region == id_]
        hijos = [("plaza", p, E["plazas"][p]) for p in o["plazas"]] + \
                sorted([("localidad", l["id"], l) for l in E["localidades"].values() if l["region"] == id_], key=lambda h: h[2]["eva"])
    elif nivel == "plaza":
        o = E["plazas"][id_]
        ref = E["regiones"][o["region"]]
        x = cp[cp.plaza == id_]
        lids = {f"{o['region']}|{l}" for l in x["loc"].dropna().unique()}
        hijos = sorted([("localidad", l, E["localidades"][l]) for l in lids if l in E["localidades"]], key=lambda h: h[2]["eva"])
    elif nivel == "localidad":
        o = E["localidades"][id_]
        r, l = id_.split("|", 1)
        ref = E["regiones"][r]
        x = cp[(cp.region == r) & (cp["loc"] == l)]
    elif nivel == "cliente":
        x = cp[cp.cli == str(id_)]
        o = _metricas(x, B)
        o.update(id=str(id_), nombre=B["nombres"].get(str(id_)) or f"Cliente {id_}")
        p0 = x.sort_values("ventas", ascending=False).plaza.iloc[0] if len(x) else None
        ref = E["plazas"].get(p0) or E["empresa"]
        o["plazas"] = [{"n": a, "ventas": float(b)} for a, b in x.groupby("plaza").ventas.sum().sort_values(ascending=False).items()]
        lo = x["loc"].dropna()
        o["localidad"] = (B["co"].get(lo.iloc[0]) or {}).get("n") if len(lo) else None
    else:
        raise ValueError("nivel inválido")
    pu = _puente(o, ref, B) if o is not ref else {"piezas": []}
    rg = _reglas(o, ref, B, pu)
    ap = MO.get("aportes", {}).get(o.get("id")) if nivel == "localidad" else None
    co = _conclusion(o, ref, B, pu, rg, ap)
    if nivel == "empresa":                         # la empresa es su propia referencia: el porqué es lo que pone cada región
        pc_ = lambda v: f"{v * 100:,.1f} %".replace(".", ",") if v is not None else "–"
        co["porque"] = [{"signo": "+" if h[2]["eva"] >= 0 else "-", "texto": f"{h[2]['nombre']} ({' · '.join(h[2]['plazas'])}): "
                         f"{'crea' if h[2]['eva'] >= 0 else 'destruye'} USD {abs(h[2]['eva']) / 1e3:,.0f}".replace(",", ".") + f" mil con ROIC {pc_(h[2].get('roic'))}."}
                        for h in sorted(hijos, key=lambda h: h[2]["eva"])]

    # estado de resultados (por 100 USD de venta, contra la referencia)
    V, Vr = o.get("ventas") or 0, ref.get("ventas") or 0
    er_l = [("Ventas", "ventas", 1), ("Costo de lo vendido", "costo", -1), ("Margen bruto", "mb", 0), ("Bonificaciones y recuperos", "bonif", 1),
            ("Gastos directos de la plaza", "gastos", 1), ("Estructura central repartida", "central", 1), ("Otros resultados", "otros", 1),
            ("Resultado operativo (EBIT)", "ebit", 0), ("Financiación de proveedores", "fin", 1), ("Impuesto (35 %)", "impuesto", 1),
            ("NOPAT", "nopat", 0), ("Cargo por el capital (WACC × capital)", "cargo", -1), ("Subsidio de tasa", "subsidio", 1), ("EVA", "eva", 0)]
    er = []
    for n_, c, s in er_l:
        val = (o.get(c) or 0.0) * (-1 if c in ("costo", "cargo") else 1)
        rv = (ref.get(c) or 0.0) * (-1 if c in ("costo", "cargo") else 1)
        er.append({"n": n_, "c": c, "total": s == 0, "usd": val, "pv": _div(val, V), "pv_ref": _div(rv, Vr), "dif": (_div(val, V) or 0) - (_div(rv, Vr) or 0) if V and Vr else None})

    # capital: clientes, proveedores y bienes de uso que lo forman
    cl = x.groupby("cli").agg(ventas=("ventas", "sum"), deudores=("deudores", "sum"), eva=("eva", "sum"), nopat=("nopat", "sum"), capital=("capital", "sum"),
                              mb=("mb", "sum"), v_raw=("v_raw", "sum"), mb_raw=("mb_raw", "sum"), loc=("loc", "first")).reset_index()
    cl["nombre"] = cl.cli.map(lambda c: B["nombres"].get(c) or f"Cliente {c}")
    cl["dias"] = np.where(cl.ventas > 0, cl.deudores / (cl.ventas / B["k"]) * 365, np.nan)
    cl["roic"] = np.where(cl.capital > 1, cl.nopat / B["k"] / cl.capital, np.nan)
    cl["mbp"] = np.where(cl.v_raw > 0, cl.mb_raw / cl.v_raw, np.nan)
    cl["localidad"] = cl["loc"].map(lambda l: (B["co"].get(l) or {}).get("n") if isinstance(l, str) else None)
    fcl = lambda r: {"id": r.cli, "n": r.nombre, "ventas": r.ventas, "deudores": r.deudores, "dias": None if pd.isna(r.dias) else r.dias, "eva": r.eva,
                     "roic": None if pd.isna(r.roic) else r.roic, "mb": None if pd.isna(r.mbp) else r.mbp, "capital": r.capital, "localidad": r.localidad}
    deu_top = [fcl(r) for r in cl.sort_values("deudores", ascending=False).head(12).itertuples()]
    s_ = cl.sort_values("eva", ascending=False)
    ballena = {"acum": [float(v_) for v_ in s_.eva.cumsum().values[:: max(1, len(s_) // 300)]], "n": int(len(s_)), "max": float(s_.eva.cumsum().max()) if len(s_) else 0,
               "crean": float(s_[s_.eva > 0].eva.sum()), "destruyen": float(s_[s_.eva < 0].eva.sum())}
    clientes = [fcl(r) for r in pd.concat([s_.head(15), s_.tail(15)]).drop_duplicates("cli").itertuples()] if nivel != "cliente" else []
    pv = B["cpc"].merge(x[["plaza", "cli"]].drop_duplicates(), on=["plaza", "cli"])
    pv = pv.groupby("compania").costo.sum().sort_values(ascending=False)
    pvt = pv.clip(lower=0).sum() or 1
    prov = [{"n": a, "costo": float(b), "peso": float(max(b, 0) / pvt), "proveedores": float(o.get("proveedores", 0) * max(b, 0) / pvt)} for a, b in pv.head(10).items()]
    if len(pv) > 10:
        r_ = pv.iloc[10:].clip(lower=0).sum()
        prov.append({"n": f"Otros {len(pv) - 10}", "costo": float(r_), "peso": float(r_ / pvt), "proveedores": float(o.get("proveedores", 0) * r_ / pvt)})
    bu = {}
    BU = _bienes_uso(B)
    if BU and nivel in ("plaza", "region", "empresa"):
        ps = [id_] if nivel == "plaza" else (E["regiones"][id_]["plazas"] if nivel == "region" else list(E["plazas"]))
        reg = [BU["plazas"][p] for p in ps if p in BU["plazas"]]
        tot_bu = sum(p.get("bienes_uso", 0) for p in E["plazas"].values())
        res = sum(r["res"] for r in reg)
        por_ubic = tot_bu * res / BU["total_res"] if BU["total_res"] else None
        cl_ = {}
        for r in reg:
            for c_ in r["clases"]:
                z = cl_.setdefault(c_["n"], {"n": c_["n"], "bienes": 0, "vo": 0.0, "res": 0.0, "amort": 0.0})
                z["bienes"] += c_["bienes"]; z["vo"] += c_["vo"]; z["res"] += c_["res"]; z["amort"] += c_["amort"]
        may = sorted([m for r in reg for m in r["mayores"]], key=lambda m: -m["res"])[:10]
        bu = {"asignado": o.get("bienes_uso", 0), "por_ubicacion": por_ubic, "efecto_eva": -(por_ubic - o.get("bienes_uso", 0)) * B["w"] * B["k"] if por_ubic is not None else None,
              "n": sum(r["n"] for r in reg), "vo": sum(r["vo"] for r in reg), "res": res, "amort": sum(r["amort"] for r in reg),
              "edad": float(np.average([r["edad"] for r in reg], weights=[max(r["vo"], 1) for r in reg])) if reg else None,
              "amortizados": float(sum(r["amortizados"] * r["vo"] for r in reg) / (sum(r["vo"] for r in reg) or 1)) if reg else None,
              "central": (BU["plazas"].get("Central") or {}).get("res"), "clases": sorted(cl_.values(), key=lambda z: -z["res"]), "mayores": may, "fuente": BU["fuente"],
              "criterio": "El EVA canónico reparte los bienes de uso de la empresa por venta. «Por ubicación» reparte el mismo total según el valor residual "
                          "de los bienes asignados a las sucursales de la entidad en el registro de Contabilidad (los bienes centrales quedan afuera)."}
    carac = []
    for c_, n_, u_, mejor in CARAC:
        a_, b_ = o.get(c_), ref.get(c_)
        estado = None
        if mejor and a_ is not None and b_ is not None and b_:
            r_ = a_ / b_
            estado = "bien" if (r_ <= 0.9 if mejor == "bajo" else r_ >= 1.1) else "mal" if (r_ >= 1.1 if mejor == "bajo" else r_ <= 0.9) else "igual"
        carac.append({"c": c_, "n": n_, "u": u_, "valor": a_, "ref": b_, "mejor": mejor, "estado": estado})
    keep = [kk for kk in o if not isinstance(o[kk], (list, dict))]
    out = {"nivel": nivel, "id": id_, "entidad": {kk: o[kk] for kk in keep} | {"plazas": o.get("plazas")}, "referencia": {kk: ref.get(kk) for kk in keep if kk in ref},
           "wacc": B["w"], "k": B["k"], "etiqueta": B["etq"], "er": er, "puente": pu, "reglas": rg, "conclusion": co, "aportes_modelo": ap,
           "caracteristicas": carac, "capital": {"deudores_top": deu_top, "proveedores": prov, "bienes_uso": bu},
           "clientes": clientes, "ballena": ballena,
           "hijos": [{"nivel": a, "id": b, "nombre": h.get("nombre"), "ventas": h.get("ventas"), "eva": h.get("eva"), "roic": h.get("roic"), "capital": h.get("capital"),
                      "dias_cobro": h.get("dias_cobro"), "margen_nopat": h.get("margen_nopat"), "rotacion": h.get("rotacion"), "clientes": h.get("clientes")} for a, b, h in hijos]}
    return N.limpio(out)


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route

    def _p(q):
        ej = q.get("ej")
        return q.get("periodo") or "ej", int(ej) if ej and ej.isdigit() else None, q.get("mes") or None

    async def h(r):
        try:
            return N.ok(await run_in_threadpool(mapa, *_p(r.query_params)))
        except Exception as e:
            return N.err(e)

    async def h_ficha(r):
        try:
            q = r.query_params
            return N.ok(await run_in_threadpool(ficha, q.get("nivel") or "empresa", q.get("id") or "", *_p(q)))
        except Exception as e:
            return N.err(e)

    return [Route("/api/pentagono/territorio", h), Route("/api/pentagono/territorio/ficha", h_ficha)]
