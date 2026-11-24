"""Mapa de la región para el Tablero de la Dirección: plazas, clientes, proveedores y vendedores sobre un mismo mapa.

GET  /api/mercado/region?mes=AAAA-MM&periodo=ltm|ej   todo lo que dibuja pentagono/web/mapa.js
POST /api/mercado/region/ubicar                       relee del ERP el código postal de clientes y proveedores y ubica sus
                                                      localidades (en segundo plano)

Criterio:
  * Plazas: EVA, EBIT, capital y ROIC salen de `rentabilidad.plazas_meses` (la fuente única del EVA por plaza, la misma que
    cierra con el EVA de la empresa), para los 12 meses a `mes` («ltm») o el ejercicio en curso hasta `mes` («ej»).
  * Clientes: venta y margen bruto de cada cliente salen de las facturas (datos/costo/raw/ventas.pkl); la localidad, del
    código postal del cliente en el ERP (clientes.IdCodPostal → codpostales). El EVA de una localidad es una aproximación que
    suma exacto al EVA de cada plaza: EVA_loc = Σ plazas [venta_loc ÷ venta_plaza × EVA_plaza + (MB_loc − venta_loc × MB%_plaza)].
    Es decir, la parte proporcional de la plaza más lo que el margen de esos clientes se aparta del margen de la plaza.
  * Proveedores: compras de mercadería (datos/costo/raw/compras.pkl: facturas, liquidaciones y notas) por localidad del
    proveedor (proveedores.IdCodPostal).
  * Ubicación de las localidades: georef (apis.datos.gob.ar, servicio público del Estado). Sólo viajan nombres de localidad y
    provincia; nunca nombres ni datos de clientes o proveedores. Queda guardado en datos/mapa_region.json.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import threading
import unicodedata

import nucleo as N
import config as C

ARCH = N.TRABAJO / "mapa_region.json"
RAW = N.AQUI / "datos" / "costo" / "raw"
COM = N.AQUI / "datos" / "comercial" / "raw"
_estado = {"corriendo": False, "error": None, "fin": None}
_cache: dict = {}


# ---------------------------------------------------------------- ERP → códigos postales y localidades (sólo lectura)
def _norm(s: str) -> str:
    s = re.sub(r"^Z{3,}[\s.\-]*NO\s*USAR[\s.\-]*", "", str(s or "").strip(), flags=re.I).strip()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper()
    return re.sub(r"\s+", " ", s)


def extraer() -> dict:
    import db
    with db.Sesion() as s:
        cli = s.filas("SELECT IdCliente id, TRIM(IFNULL(IdCodPostal,'')) cp, TRIM(Razon_Social) n FROM clientes")
        prv = s.filas("SELECT IdProveedor id, TRIM(IFNULL(IdCodPostal,'')) cp FROM proveedores")
        cps = s.filas("SELECT TRIM(c.IdCodPostal) cp, TRIM(c.Descripcion) loc, TRIM(p.Descripcion) prov FROM codpostales c "
                      "LEFT JOIN provincias p ON p.IdProvincia=c.IdProvincia")
    cpd = {}
    for r in cps:
        loc = _norm(r["loc"])
        if loc:
            cpd[str(r["cp"])] = f"{loc}|{_norm(r['prov'])}"
    o = _leer()
    o.update(generado=dt.datetime.now().isoformat(timespec="seconds"),
             clientes={str(r["id"]): cpd.get(str(r["cp"])) for r in cli},
             nombres={str(r["id"]): r["n"] for r in cli},
             proveedores={str(r["id"]): cpd.get(str(r["cp"])) for r in prv})
    o.setdefault("coord", {})
    _guardar(o)
    return o


def _leer() -> dict:
    try:
        return json.loads(ARCH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _guardar(o: dict):
    ARCH.write_text(json.dumps(o, ensure_ascii=False), encoding="utf-8")


PROV_GEOREF = {"CAPITAL FEDERAL": "CABA", "CIUDAD AUTONOMA DE BUENOS AIRES": "CABA"}


def geocodificar(claves: list[str]) -> int:
    """Ubica localidades con georef (sólo nombre de localidad y provincia). Devuelve cuántas nuevas ubicó."""
    import urllib.request
    o = _leer()
    co = o.setdefault("coord", {})
    falta = [k for k in claves if k and co.get(k) is None and not k.startswith("ZZZ")]
    nuevos = 0
    for i in range(0, len(falta), 200):
        lote = falta[i:i + 200]
        q = []
        for k in lote:
            loc, prov = (k.split("|") + [""])[:2]
            loc = re.sub(r"\s*\((BA|CBA|SF|ER|LP)\)$|\s+STA FE$", "", loc).replace("VICUNA MAKENA", "VICUNA MACKENNA")
            if "AUTONOMA" in loc or "ATUONOMA" in loc or loc == "CAPITAL FEDERAL" or prov == "CAPITAL FEDERAL":
                loc, prov = "CIUDAD AUTONOMA DE BUENOS AIRES", "CABA"
            x = {"nombre": loc, "max": 1, "campos": "centroide,nombre,provincia.nombre,departamento.id,departamento.nombre", "aplanar": True}
            if prov:
                x["provincia"] = PROV_GEOREF.get(prov, prov)
            q.append(x)
        req = urllib.request.Request("https://apis.datos.gob.ar/georef/api/localidades", data=json.dumps({"localidades": q}).encode(),
                                     headers={"Content-Type": "application/json", "User-Agent": "plataforma-desab"})
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.loads(r.read().decode())["resultados"]
        for k, rr in zip(lote, res):
            ls = rr.get("localidades") or []
            if ls:
                L = ls[0]
                co[k] = {"lat": L["centroide_lat"], "lon": L["centroide_lon"], "n": L["nombre"], "prov": L.get("provincia_nombre"),
                         "depto": L.get("departamento_id"), "depto_n": L.get("departamento_nombre")}
                nuevos += 1
            elif q[lote.index(k)].get("provincia") == "CABA":     # georef no lista la Ciudad como localidad
                co[k] = {"lat": -34.6037, "lon": -58.3816, "n": "Ciudad Autónoma de Buenos Aires", "prov": "Ciudad Autónoma de Buenos Aires",
                         "depto": None, "depto_n": None}
                nuevos += 1
            else:
                co[k] = None
    _guardar(o)
    return nuevos


def ubicar():
    """Extracción + ubicación de las localidades con venta o compras desde 2023."""
    _estado.update(corriendo=True, error=None)
    try:
        import pandas as pd
        o = extraer()
        v = pd.read_pickle(RAW / "ventas.pkl")
        c = pd.read_pickle(RAW / "compras.pkl")
        desde = dt.date(2022, 7, 1)
        cl = {str(x) for x in v[v.fecha >= desde].idcli.unique()}
        pr = {str(x) for x in c[c.fecha >= desde].idprov.unique()}
        claves = sorted(({o["clientes"].get(k) for k in cl} | {o["proveedores"].get(k) for k in pr}) - {None})
        n = geocodificar(claves)
        _estado.update(fin=dt.datetime.now().isoformat(timespec="seconds"), nuevas=n, localidades=len(claves))
    except Exception as e:
        _estado["error"] = f"{type(e).__name__}: {e}"
    finally:
        _estado["corriendo"] = False
        _cache.clear()


# ---------------------------------------------------------------- todo junto
def _meses(mes: str, periodo: str) -> list[str]:
    a, m = int(mes[:4]), int(mes[5:7])
    if periodo == "ej":
        ej = C.ejercicio(mes)
        return [x for x in C.meses_ej(ej) if x <= mes]
    out = []
    for _ in range(12):
        out.append(f"{a}-{m:02d}")
        m -= 1
        if m == 0:
            a, m = a - 1, 12
    return sorted(out)


def region(mes: str | None, periodo: str = "ltm") -> dict:
    import pandas as pd
    import rentabilidad
    from . import fuentes as F
    v = pd.read_pickle(RAW / "ventas.pkl")
    v["ym"] = v.fecha.astype(str).str[:7]
    mes = mes or max(v.ym)
    periodo = periodo if periodo in ("ltm", "ej") else "ltm"
    clave = (mes, periodo, (RAW / "ventas.pkl").stat().st_mtime, ARCH.stat().st_mtime if ARCH.exists() else 0)
    if clave in _cache:
        return _cache[clave]
    M = _meses(mes, periodo)
    # 1) plazas: fuente única del EVA por plaza
    R = rentabilidad.plazas_meses(M)
    w, n_m = R["wacc"], R["n_meses"]
    # 2) clientes
    v = v[v.ym.isin(M)].copy()
    v["plaza"] = v.suc.astype(int).map(lambda s: "Combustibles" if s == C.SUC_COMBUSTIBLES else C.S2P.get(s))
    v["mb"] = v.usd - v.costo_erp.fillna(0.0)
    O = _leer()
    loc_cli, nombres, co = O.get("clientes") or {}, O.get("nombres") or {}, O.get("coord") or {}
    if not nombres:
        try:
            nombres = {str(r.cli): r.nombre for r in pd.read_pickle(COM / "clientes.pkl").itertuples()}
        except Exception:
            nombres = {}
    v["cli"] = v.idcli.astype(str)
    v["loc"] = v.cli.map(lambda k: loc_cli.get(k))
    cp = v.groupby(["plaza", "cli"]).agg(venta=("usd", "sum"), mb=("mb", "sum")).reset_index()
    pz = v.groupby("plaza").agg(venta=("usd", "sum"), mb=("mb", "sum"))
    EV = {p["entidad"]: p for p in R["plazas"]}
    def eva_aprox(row):
        p = EV.get(row.plaza)
        if p is None or row.plaza not in pz.index or not pz.at[row.plaza, "venta"]:
            return None
        vp, mp = pz.at[row.plaza, "venta"], pz.at[row.plaza, "mb"]
        return row.venta / vp * p["eva"] + (row.mb - row.venta * mp / vp)
    cp["eva"] = cp.apply(eva_aprox, axis=1)
    cp["loc"] = cp.cli.map(lambda k: loc_cli.get(k))
    # top de clientes y vendedores por plaza
    try:
        vn = {int(r.vend): r.nombre for r in pd.read_pickle(COM / "vendedores.pkl").itertuples()}
    except Exception:
        vn = {}
    plazas = []
    geo = {**F.PLAZAS_GEO}
    for p in R["plazas"]:
        e = p["entidad"]
        g = geo.get(e)
        x = cp[cp.plaza == e].sort_values("venta", ascending=False)
        vv = v[v.plaza == e]
        ven = vv.groupby("idvend").agg(venta=("usd", "sum"), mb=("mb", "sum"), clientes=("cli", "nunique")).sort_values("venta", ascending=False)
        plazas.append({**p, "lat": g["lat"] if g else None, "lon": g["lon"] if g else None, "mb_fact": float(pz.at[e, "mb"]) if e in pz.index else None,
                       "venta_fact": float(pz.at[e, "venta"]) if e in pz.index else None, "clientes": int(x.cli.nunique()),
                       "sucursales": [s for s, q in C.S2P.items() if q == e] if e in C.PLAZAS else ([C.SUC_COMBUSTIBLES] if e == "Combustibles" else []),
                       "top_clientes": [{"id": r.cli, "n": nombres.get(r.cli) or f"Cliente {r.cli}", "venta": r.venta, "mb": r.mb, "eva": r.eva}
                                        for r in x.head(10).itertuples()],
                       "crean": int((x.eva > 0).sum()), "destruyen": int((x.eva < 0).sum()),
                       "vendedores": [{"id": int(k), "n": vn.get(int(k)) or f"Vendedor {k}", "venta": float(r.venta), "mb": float(r.mb), "clientes": int(r.clientes)}
                                      for k, r in ven.head(12).iterrows() if k is not None and str(k) not in ("nan", "None")]})
    # localidades de clientes
    loc = cp.groupby("loc").agg(venta=("venta", "sum"), mb=("mb", "sum"), eva=("eva", "sum"), clientes=("cli", "nunique")).reset_index()
    pl_loc = cp.groupby(["loc", "plaza"]).venta.sum().reset_index().sort_values("venta", ascending=False).drop_duplicates("loc").set_index("loc").plaza
    L, sin_cli = [], {"venta": 0.0, "clientes": 0, "eva": 0.0}
    for r in loc.itertuples():
        g = co.get(r.loc)
        if not g:
            sin_cli["venta"] += r.venta; sin_cli["clientes"] += r.clientes; sin_cli["eva"] += r.eva or 0
            continue
        L.append({"k": r.loc, "n": g["n"], "prov": g.get("prov"), "depto": g.get("depto_n"), "lat": g["lat"], "lon": g["lon"], "venta": r.venta,
                  "mb": r.mb, "eva": r.eva, "clientes": int(r.clientes), "plaza": pl_loc.get(r.loc)})
    sl = cp[cp["loc"].isna()]
    sin_cli["venta"] += float(sl.venta.sum()); sin_cli["clientes"] += int(sl.cli.nunique()); sin_cli["eva"] += float(sl.eva.fillna(0).sum())
    # 3) proveedores
    c = pd.read_pickle(RAW / "compras.pkl")
    c["ym"] = c.fecha.astype(str).str[:7]
    c = c[c.ym.isin(M) & (c.tipo != "OC")].copy()
    c["usd"] = c.usd.where(c.tipo != "NC", -c.usd)
    loc_prv = O.get("proveedores") or {}
    c["loc"] = c.idprov.astype(str).map(lambda k: loc_prv.get(k))
    P, sin_prv = [], {"usd": 0.0, "proveedores": 0}
    for k, g0 in c.groupby("loc", dropna=False):
        g = co.get(k) if isinstance(k, str) else None
        tp = g0.groupby("proveedor").usd.sum().sort_values(ascending=False)
        if not g:
            sin_prv["usd"] += float(g0.usd.sum()); sin_prv["proveedores"] += int(g0.idprov.nunique())
            continue
        P.append({"k": k, "n": g["n"], "prov": g.get("prov"), "lat": g["lat"], "lon": g["lon"], "usd": float(g0.usd.sum()),
                  "proveedores": int(g0.idprov.nunique()), "top": [{"n": n, "usd": float(u)} for n, u in tp.head(6).items()]})
    out = N.limpio({"mes": mes, "periodo": periodo, "meses": [M[0], M[-1]], "n_meses": n_m, "wacc": w, "tasa": R["tasa"], "ej_ref": R["ej_ref"],
                    "plazas": plazas, "localidades": sorted(L, key=lambda x: -x["venta"]), "sin_ubicar_clientes": sin_cli,
                    "proveedores": sorted(P, key=lambda x: -x["usd"]), "sin_ubicar_proveedores": sin_prv,
                    "compras_total": float(c.usd.sum()), "venta_total": float(v.usd.sum()),
                    "ubicacion": {"generado": O.get("generado"), "localidades": len([1 for x in co.values() if x])},
                    "metodo": R["metodo"], "criterio": __doc__})
    _cache.clear()
    _cache[clave] = out
    return out


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route

    async def h(r):
        try:
            q = r.query_params
            return N.ok(await run_in_threadpool(region, q.get("mes") or None, q.get("periodo") or "ltm"))
        except Exception as e:
            return N.err(e)

    async def h_ubicar(r):
        if not N.edita(r):
            return N.solo_lectura()
        if not _estado["corriendo"]:
            threading.Thread(target=ubicar, daemon=True, name="mapa-ubicar").start()
        return N.ok(**_estado)

    return [Route("/api/mercado/region", h), Route("/api/mercado/region/ubicar", h_ubicar, methods=["POST"])]
