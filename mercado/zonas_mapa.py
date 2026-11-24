"""Mapa por zonas del Tablero de la Dirección: venta, margen, EVA y clientes por zona comercial, departamento y provincia.

GET /api/mercado/zonas?periodo=ej|ltm&ej=AAAA&mes=AAAA-MM   cifras por zona, departamento y provincia (pentagono/web/mapa_zonas.js)
GET /api/mercado/provincias                               provincias del IGN (GeoJSON simplificado, guardado en mercado/geo/)

Criterio (el mismo de region.py, sin cifras propias):
  * Zona comercial = plaza. Venta, margen, EBIT, capital, ROIC y EVA salen de `rentabilidad.plazas_meses`, la fuente única del EVA
    por plaza, que cierra con el EVA de la empresa en cada ejercicio cerrado.
  * Departamento y provincia: venta y margen bruto de las facturas de cada cliente (datos/costo/raw/ventas.pkl), ubicadas por la
    localidad del código postal del cliente (datos/mapa_region.json). El EVA de un cliente es la aproximación de region.py, que suma
    exacto al EVA de cada plaza: venta_cli ÷ venta_plaza × EVA_plaza + (MB_cli − venta_cli × MB%_plaza).
  * La zona de un departamento es la plaza que más le vende en el período.
"""
from __future__ import annotations

import json
import threading

import numpy as np

import nucleo as N
import config as C
from . import fuentes as F
from . import region as RG

GEO_PROV = N.AQUI / "mercado" / "geo" / "provincias.geojson"
_cache: dict = {}
_lock = threading.Lock()


# ---------------------------------------------------------------- geometría de las provincias (IGN, una vez)
def construir_provincias(eps: float = 0.01) -> dict:
    from .zonas import _rdp
    url = ("https://wms.ign.gob.ar/geoserver/ign/ows?service=WFS&version=1.0.0&request=GetFeature&typeName=ign:provincia"
           "&outputFormat=application/json")
    j = F.http_json(url, timeout=300)
    feats = []
    for f in j["features"]:
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        nuevos = []
        for poly in polys:
            ext = np.array(poly[0], float)
            if ext[:, 0].min() < -75 or ext[:, 1].min() < -56.5:      # sin Antártida ni islas del Atlántico Sur lejanas
                if ext[:, 1].max() < -56.5 or ext[:, 0].max() < -74:
                    continue
            r = _rdp(ext, eps)
            if len(r) >= 4 and (r[:, 0].max() - r[:, 0].min()) * (r[:, 1].max() - r[:, 1].min()) > 0.002:
                nuevos.append([[[round(x, 3), round(y, 3)] for x, y in r]])
        if not nuevos:
            continue
        p = f["properties"]
        feats.append({"type": "Feature", "properties": {"id": p.get("in1"), "nombre": p.get("nam")},
                      "geometry": {"type": "MultiPolygon", "coordinates": nuevos}})
    out = {"type": "FeatureCollection", "fuente": "IGN · capa ign:provincia (WFS wms.ign.gob.ar), simplificada", "features": feats}
    GEO_PROV.parent.mkdir(exist_ok=True)
    GEO_PROV.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return out


def provincias() -> dict:
    if not GEO_PROV.exists():
        with _lock:
            if not GEO_PROV.exists():
                construir_provincias()
    g = json.loads(GEO_PROV.read_text(encoding="utf-8"))
    for f in g["features"]:      # clave = la misma normalización que las provincias de los clientes
        f["properties"]["clave"] = _norm_prov(f["properties"]["nombre"])
    return g


def _norm_prov(s: str | None) -> str:
    s = RG._norm(s or "")
    return {"CIUDAD AUTONOMA DE BUENOS AIRES": "CABA", "CAPITAL FEDERAL": "CABA", "TIERRA DEL FUEGO, ANTARTIDA E ISLAS DEL ATLANTICO SUR": "TIERRA DEL FUEGO"}.get(s, s)


# ---------------------------------------------------------------- cifras
def _meses(periodo: str, ej: int | None, mes: str | None, ultimo: str) -> tuple[list[str], str]:
    if periodo == "ltm":
        m = min(mes or ultimo, ultimo)
        return RG._meses(m, "ltm"), f"12 meses a {m}"
    # sin ejercicio pedido: el último cerrado (el que termina en junio)
    ej = int(ej or (C.ejercicio(ultimo) if ultimo[5:7] == "06" else C.ejercicio(ultimo) - 1))
    M = [x for x in C.meses_ej(ej) if x <= ultimo]
    parcial = len(M) < 12
    return M, f"EJ{str(ej)[2:]}" + (f" (jul a {M[-1]}, en curso)" if parcial else "")


def zonas(periodo: str = "ej", ej: int | None = None, mes: str | None = None) -> dict:
    import pandas as pd
    import rentabilidad
    v = pd.read_pickle(RG.RAW / "ventas.pkl")
    v["ym"] = v.fecha.astype(str).str[:7]
    # último mes cerrado con ventas (el mes en curso no entra)
    hoy = pd.Timestamp.today().strftime("%Y-%m")
    ultimo = max(x for x in v.ym.unique() if x < hoy)
    anios = sorted({C.ejercicio(m) for m in v.ym.unique() if "2012-07" <= m <= ultimo})
    periodo = periodo if periodo in ("ej", "ltm") else "ej"
    M, etq = _meses(periodo, ej, mes, ultimo)
    clave = (tuple(M), (RG.RAW / "ventas.pkl").stat().st_mtime, RG.ARCH.stat().st_mtime if RG.ARCH.exists() else 0)
    if clave in _cache:
        return _cache[clave]
    R = rentabilidad.plazas_meses(M)
    EV = {p["entidad"]: p for p in R["plazas"]}
    v = v[v.ym.isin(M)].copy()
    v["plaza"] = v.suc.astype(int).map(lambda s: "Combustibles" if s == C.SUC_COMBUSTIBLES else C.S2P.get(s))
    v["mb"] = v.usd - v.costo_erp.fillna(0.0)
    v["cli"] = v.idcli.astype(str)
    O = RG._leer()
    loc_cli, nombres, co = O.get("clientes") or {}, O.get("nombres") or {}, O.get("coord") or {}
    try:
        vn = {int(r.vend): r.nombre for r in pd.read_pickle(RG.COM / "vendedores.pkl").itertuples()}
    except Exception:
        vn = {}

    # cliente × plaza con su EVA aproximado (suma exacto al EVA de cada plaza)
    cp = v.groupby(["plaza", "cli"]).agg(venta=("usd", "sum"), mb=("mb", "sum")).reset_index()
    pz = v.groupby("plaza").agg(venta=("usd", "sum"), mb=("mb", "sum"))
    def eva_aprox(r):
        p = EV.get(r.plaza)
        if p is None or r.plaza not in pz.index or not pz.at[r.plaza, "venta"]:
            return 0.0
        vp, mp = pz.at[r.plaza, "venta"], pz.at[r.plaza, "mb"]
        return r.venta / vp * p["eva"] + (r.mb - r.venta * mp / vp)
    cp["eva"] = cp.apply(eva_aprox, axis=1) if len(cp) else []
    cp["loc"] = cp.cli.map(lambda k: loc_cli.get(k))
    cp["depto"] = cp["loc"].map(lambda k: (co.get(k) or {}).get("depto") if isinstance(k, str) else None)
    cp["prov"] = cp["loc"].map(lambda k: _norm_prov((co.get(k) or {}).get("prov")) if isinstance(k, str) and co.get(k) else None)
    cp["depto_n"] = cp["loc"].map(lambda k: (co.get(k) or {}).get("depto_n") if isinstance(k, str) else None)
    cp["prov_n"] = cp["loc"].map(lambda k: (co.get(k) or {}).get("prov") if isinstance(k, str) else None)
    vm = v.merge(cp[["plaza", "cli", "depto", "prov"]], on=["plaza", "cli"], how="left")

    def top_cli(x, n=10):
        g = x.groupby("cli").agg(venta=("venta", "sum"), mb=("mb", "sum"), eva=("eva", "sum")).sort_values("venta", ascending=False).head(n)
        return [{"n": nombres.get(k) or f"Cliente {k}", "venta": r.venta, "mb": r.mb, "eva": r.eva} for k, r in g.iterrows()]

    def ficha(x, filas):
        venta, mb, eva = float(x.venta.sum()), float(x.mb.sum()), float(x.eva.sum())
        cli = int(x.cli.nunique())
        men = filas.groupby("ym").usd.sum()
        ven = filas.groupby("idvend").agg(venta=("usd", "sum"), mb=("mb", "sum"), clientes=("cli", "nunique")).sort_values("venta", ascending=False).head(8)
        return {"venta": venta, "mb": mb, "mb_pct": mb / venta if venta else None, "eva": eva, "clientes": cli,
                "venta_cliente": venta / cli if cli else None, "crean": int((x.eva > 0).sum()), "destruyen": int((x.eva < 0).sum()),
                "mensual": [[m, float(men.get(m, 0.0))] for m in M],
                "plazas": [{"n": k, "venta": float(s)} for k, s in x.groupby("plaza").venta.sum().sort_values(ascending=False).items() if s],
                "top_clientes": top_cli(x),
                "vendedores": [{"n": vn.get(int(k)) or f"Vendedor {k}", "venta": float(r.venta), "mb": float(r.mb), "clientes": int(r.clientes)}
                               for k, r in ven.iterrows() if str(k) not in ("nan", "None")]}

    # departamentos y provincias
    deptos = {}
    for d, x in cp[cp.depto.notna()].groupby("depto"):
        f = ficha(x, vm[vm.depto == d])
        f.update(nombre=x.depto_n.iloc[0], provincia=x.prov_n.iloc[0], zona=f["plazas"][0]["n"] if f["plazas"] else None)
        deptos[d] = f
    provs = {}
    for p, x in cp[cp.prov.notna()].groupby("prov"):
        f = ficha(x, vm[vm.prov == p])
        f.update(nombre=x.prov_n.iloc[0], deptos=int(x.depto.nunique()))
        provs[p] = f
    # zonas comerciales = plazas, con las cifras canónicas
    zz = {}
    geo = F.PLAZAS_GEO
    for e, p in EV.items():
        x = cp[cp.plaza == e]
        f = ficha(x, vm[vm.plaza == e]) if len(x) else {"mensual": [], "plazas": [], "top_clientes": [], "vendedores": [], "clientes": 0}
        g = geo.get(e) or {}
        f.update(venta=p["ventas"], mb=p["mb"], mb_pct=p["mb"] / p["ventas"] if p["ventas"] else None, eva=p["eva"], ebit=p["ebit"], nopat=p["nopat"],
                 capital=p["capital"], roic=p["roic"], intereses=p.get("intereses"), tipo=p["tipo"], lat=g.get("lat"), lon=g.get("lon"),
                 venta_cliente=p["ventas"] / f["clientes"] if f.get("clientes") else None,
                 deptos=sorted([d for d, z in deptos.items() if z["zona"] == e], key=lambda d: -deptos[d]["venta"]))
        zz[e] = f
    sin = cp[cp.depto.isna()]
    tot = {"venta": float(cp.venta.sum()), "mb": float(cp.mb.sum()), "eva_plazas": float(sum(p["eva"] for p in EV.values())), "clientes": int(cp.cli.nunique()),
           "sin_ubicar": {"venta": float(sin.venta.sum()), "clientes": int(sin.cli.nunique()), "eva": float(sin.eva.sum())}}
    out = N.limpio({"periodo": periodo, "ej": C.ejercicio(M[-1]) if periodo == "ej" else None, "etiqueta": etq, "meses": [M[0], M[-1]], "n_meses": len(M), "ultimo": ultimo, "wacc": R["wacc"], "tasa": R["tasa"],
                    "ejercicios": [a for a in anios if a >= 2013], "zonas": zz, "deptos": deptos, "provincias": provs, "total": tot,
                    "metodo": R["metodo"], "criterio": __doc__})
    if len(_cache) > 12:
        _cache.clear()
    _cache[clave] = out
    return out


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route

    async def h(r):
        try:
            q = r.query_params
            ej = q.get("ej")
            return N.ok(await run_in_threadpool(zonas, q.get("periodo") or "ej", int(ej) if ej and ej.isdigit() else None, q.get("mes") or None))
        except Exception as e:
            return N.err(e)

    async def h_prov(r):
        try:
            from starlette.responses import JSONResponse
            return JSONResponse(await run_in_threadpool(provincias))
        except Exception as e:
            return N.err(e)

    return [Route("/api/mercado/zonas", h), Route("/api/mercado/provincias", h_prov)]
