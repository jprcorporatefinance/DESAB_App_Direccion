"""Venta por familia: del ejercicio (día, semana, mes, trimestre) y de todos los ejercicios, con su apertura hasta el comprobante.

Familias (pedido de JPR del 03/12/2026):
  com   Insumos propios de comercialización   renglones de factura y NC con condición propia (P) de artículos que DESAB compra y revende
  prod  Insumos propios de producción         condición propia de artículos que DESAB fabrica (Es_Produccion = 1: mezclas, urea,
                                              fosfato y sulfatos de la planta CPyD)
  cyo   Insumos por cuenta y orden            condición T (Corteva y otros): el renglón trae el precio facturado al cliente
  ins   Total de insumos                      com + prod + cyo
  comb  Combustibles                          rubro 5 (gasoil y lubricantes)
  gra   Granos                                cuentas 4.1.02.01 (venta de commodities por cereal) y 4.1.02.02 (comisiones,
                                              recuperos de fletes y secadas, bonificaciones y rebajas), del mayor de Clarion
  serv  Servicios                             recuperos y servicios cobrados con la misma regla del Tablero (punto_equilibrio.
                                              clasificar: clase serv_ing, sin los recuperos de combustibles): cuentas 41 de categoría
                                              GV u OI (base.categoria), que incluyen recuperos dentro de la 4101 (4.1.01.05 a
                                              4.1.01.13, sobre todo fletes 4.1.01.06), la 4103, la 4105 sin cargos internos (CI),
                                              4.1.06.03 a 07 y 4.1.08.02. Quedan afuera 4.1.01.04 (intereses, comisiones y coberturas),
                                              4.1.01.10 (diferencia de cambio), 4.1.06.01 (bonificaciones de proveedores) y 4.1.06.02
                                              (diferencia de cambio, exposición a la inflación, tenencia, UTE). Van FUERA de la venta,
                                              como en el Tablero; su % se mide sobre la venta.
Venta = ins + comb + gra = facturas de las cuentas 4.1.01.01 a 4.1.01.03 + mayor de 4.1.02.01 y 4.1.02.02.
Período en curso: cada familia se compara con el año anterior hasta su propio último dato (granos y servicios salen del mayor,
que suele llegar unos días después que las facturas).

Fuentes: insumos y combustibles por renglón de factura (cbtesitems, la foto de datos/costo/raw que deja el recálculo del costo
más lo cargado después, que se lee de Clarion en el momento); granos y servicios por renglón de asiento (asientos_items), sin
asientos de cierre ni de ajuste por inflación. Los asientos del 01/07 que el resto de la app trata como apertura se cuentan
en las cuentas 41: hasta 2016 son la reversión de lo devengado el 30/06, que sí se cuenta (verificador de cifras, 03/12/2026). Todo en USD. Se relee de Clarion cada 15 minutos (sólo lo nuevo).
"""
from __future__ import annotations

import datetime as dt
import json
import threading
import time
import warnings

import numpy as np
import pandas as pd

import nucleo as N

from . import datos as D

warnings.filterwarnings("ignore", message=".*pandas only supports SQLAlchemy.*")

OUT = D.OUT
FAM = [("com", "Insumos propios · comercialización"), ("prod", "Insumos propios · producción"), ("cyo", "Insumos por cuenta y orden"),
       ("ins", "Total de insumos"), ("comb", "Combustibles"), ("gra", "Granos"), ("serv", "Servicios (fuera de la venta)")]
HOJAS = ["com", "prod", "cyo", "comb", "gra", "serv"]
EN_VENTA = ["com", "prod", "cyo", "comb", "gra"]
NIVELES = {"com": ["Rubro", "Tipo", "Subtipo", "Producto", "Artículo"], "prod": ["Rubro", "Tipo", "Subtipo", "Producto", "Artículo"],
           "cyo": ["Rubro", "Tipo", "Subtipo", "Producto", "Artículo"], "comb": ["Tipo", "Subtipo", "Producto", "Artículo"],
           "gra": ["Grupo", "Subgrupo", "Cuenta"], "serv": ["Grupo", "Subgrupo", "Cuenta"]}
REFRESCO_S = 900
# cuentas 41 que no se leen del mayor: venta de insumos (facturas), intereses cobrados (RF) y bonificaciones de proveedores
SERV_FUERA = ["410101", "410102", "410103", "410104", "410110", "410601", "410602"]
CLASE_ASIENTO = """CASE WHEN a.Tipo = '0' THEN 'CIERRE' WHEN DATE_FORMAT(a.Fecha,'%m-%d') = '07-01' AND (a.Concepto LIKE 'APERTURA%' OR a.Concepto LIKE '--0000-00008563%') THEN 'APERTURA'
 WHEN a.Concepto LIKE '%nflaci%' OR a.Concepto LIKE 'RECPA%' THEN 'AXI' WHEN a.Concepto LIKE 'AJUSTE POR REEXPRESION%' THEN 'REEXPRESION' ELSE 'NORMAL' END"""
SQL_VTA = """SELECT i.IdTransaccion idtr, i.NroRenglon ren, DATE(i.Fecha) fecha, c.TipoCbte tipo, i.Condicion cond, i.IdArticulo art, i.Cantidad cant,
    CASE WHEN c.IdMoneda=2 THEN i.Cantidad*i.ImporteUnitarioM2 ELSE IF(i.ImporteNeto<>0,i.ImporteNeto,i.Cantidad*i.ImporteUnitario)/NULLIF(i.CotizacionM2,0) END usd,
    c.IdSucursal suc, c.IdCliente idcli, c.Letra_Cbte letra, c.NroCbte nro
    FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
    WHERE c.IDStatus IN (2,4) AND i.IdArticulo>0 AND c.TipoCbte IN ('FC','FCE','NC','NCE','ND','NDE','LCV') AND i.Fecha>='{d}'"""
SQL_ART = """SELECT a.Codigo art, TRIM(a.Descripcion) articulo, TRIM(p.Descripcion) producto, TRIM(s.Descripcion) subtipo, TRIM(t.Descripcion) tipo,
    t.CodigoRubro idrubro, TRIM(r.Descripcion) rubro, a.Es_Produccion es_prod
    FROM articulos a LEFT JOIN producto p ON p.Codigo=a.CodigoProducto LEFT JOIN subtipo s ON s.Codigo=p.CodigoSubTipo LEFT JOIN tipo t ON t.Codigo=s.CodigoTipo
    LEFT JOIN rubros r ON r.Codigo=t.CodigoRubro"""
SQL_CTA = "SELECT IdCuenta cta, TRIM(CodCuenta) cod, TRIM(Descripcion) nombre FROM plan_cuentas WHERE LEFT(CAST(IdCuenta AS CHAR),2)='41'"


def _filtro_ctas() -> str:
    """Granos (4102) y todas las demás cuentas 41 que no son venta de insumos, intereses ni bonificaciones de proveedores;
    cuáles son servicios lo decide después base.categoria (GV u OI), igual que el Tablero."""
    fuera = ",".join(f"'{x}'" for x in SERV_FUERA)
    return f"(LEFT(CAST(i.IdCuenta AS CHAR),2)='41' AND LEFT(CAST(i.IdCuenta AS CHAR),6) NOT IN ({fuera}))"


SQL_AS = """SELECT DATE(i.Fecha) fecha, i.IdCuenta cta, i.IdAsiento idas, a.NroAsiento nroas, a.Tipo_Cbte tipo, a.Letra_Cbte letra, a.Suc_Cbte suc, a.NroCbte nro,
    COALESCE(NULLIF(a.IdCliente,0), NULLIF(a.IdClienteGranos,0), NULLIF(a.IdProductor,0), 0) idcli, a.IdTransaccion idtr, TRIM(MIN(i.Concepto)) concepto,
    SUM(i.ImporteM2CR - i.ImporteM2DB) usd
    FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento
    WHERE a.IdStatus<>0 AND i.Fecha>='{d}' AND ({clase}) NOT IN ('CIERRE','AXI') AND {ctas}
    GROUP BY 1,2,3,4,5,6,7,8,9,10"""

_cache: dict = {}
_lock = threading.Lock()
_estado = {"leido": None, "error": None, "corriendo": False}


# ------------------------------------------------------------------ lectura de Clarion (incremental)
def _leer(sql: str) -> pd.DataFrame:
    from db import conectar
    cn = conectar()
    try:
        with cn.cursor() as cur:
            cur.execute("SET SESSION TRANSACTION READ ONLY")
        return pd.read_sql(sql, cn)
    finally:
        cn.close()


def _foto_insumos() -> pd.DataFrame:
    v = pd.read_pickle(D.RAW / "ventas.pkl")[["idtr", "ren", "fecha", "tipo", "cond", "art", "cant", "usd", "suc", "idcli", "letra", "nro"]].copy()
    v["fecha"] = pd.to_datetime(v.fecha)
    return v


def refrescar(forzar: bool = False) -> dict:
    """Trae de Clarion lo cargado después de la foto (insumos) y el mayor de granos y servicios. Sin VPN sigue con lo guardado."""
    p_ins, p_as, p_art, p_cta = OUT / "fam_ins_nuevo.pkl", OUT / "fam_asientos.pkl", OUT / "fam_articulos.pkl", OUT / "fam_cuentas.pkl"
    if not forzar and _estado["leido"] and time.time() - _estado["leido"] < REFRESCO_S and p_as.exists():
        return dict(_estado)
    if not _lock.acquire(blocking=False):
        return dict(_estado)
    try:
        _estado["corriendo"] = True
        foto_max = _foto_insumos().fecha.max()
        d_ins = (foto_max - pd.Timedelta(days=7)).date().isoformat()
        nuevo = _leer(SQL_VTA.format(d=d_ins))
        nuevo["fecha"] = pd.to_datetime(nuevo.fecha)
        nuevo.to_pickle(p_ins)
        _leer(SQL_ART).drop_duplicates("art").to_pickle(p_art)
        _leer(SQL_CTA).to_pickle(p_cta)
        prev = pd.read_pickle(p_as) if p_as.exists() and not forzar else None
        desde = "2012-07-01" if prev is None or prev.empty else (prev.fecha.max() - pd.Timedelta(days=75)).date().isoformat()
        a = _leer(SQL_AS.format(d=desde, clase=CLASE_ASIENTO, ctas=_filtro_ctas()))
        a["fecha"] = pd.to_datetime(a.fecha)
        if prev is not None and not prev.empty:
            a = pd.concat([prev[prev.fecha < pd.Timestamp(desde)], a], ignore_index=True)
        a.to_pickle(p_as)
        _estado.update(leido=time.time(), error=None, leido_iso=dt.datetime.now().isoformat(timespec="seconds"))
        _cache.pop("L_k", None)
    except Exception as e:  # noqa: BLE001 — sin VPN: se sigue con lo guardado
        _estado.update(error=str(e)[:300], leido=time.time())
    finally:
        _estado["corriendo"] = False
        _lock.release()
    return dict(_estado)


# ------------------------------------------------------------------ líneas unificadas
def _art() -> pd.DataFrame:
    a = pd.read_pickle(D.RAW / "articulos.pkl")[["art", "articulo", "producto", "subtipo", "tipo", "idrubro", "rubro", "es_prod"]]
    p = OUT / "fam_articulos.pkl"
    if p.exists():
        a = pd.concat([pd.read_pickle(p), a], ignore_index=True)
    return a.drop_duplicates("art").set_index("art")


def lineas() -> pd.DataFrame:
    """Una fila por renglón de factura (insumos, combustibles) o por cuenta de asiento (granos, servicios)."""
    ps = [D.RAW / "ventas.pkl", OUT / "fam_ins_nuevo.pkl", OUT / "fam_asientos.pkl", OUT / "fam_articulos.pkl", OUT / "fam_cuentas.pkl"]
    k = D._mt(*ps)
    if _cache.get("L_k") == k:
        return _cache["L"]
    v = _foto_insumos()
    pn = OUT / "fam_ins_nuevo.pkl"
    if pn.exists():
        nv = pd.read_pickle(pn)
        if not nv.empty:
            v = pd.concat([v[v.fecha < nv.fecha.min()], nv], ignore_index=True)
    a = _art()
    rub = v.art.map(a.idrubro).fillna(0).astype(int)
    esp = v.art.map(a.es_prod).fillna(0).astype(int)
    cond = v.cond.where(v.cond.isin(["P", "T"]), "P")
    fam = np.where(rub == 5, "comb", np.where(cond == "T", "cyo", np.where(esp == 1, "prod", "com")))
    tx = lambda s: s.fillna("(sin dato)").astype(str).str.strip().replace("", "(sin dato)")
    I = pd.DataFrame({"fecha": v.fecha.values, "fam": fam, "usd": v.usd.fillna(0.0).astype(float).values,
                      "n1": tx(v.art.map(a.rubro)).str.capitalize().values, "n2": tx(v.art.map(a.tipo)).values, "n3": tx(v.art.map(a.subtipo)).values,
                      "n4": tx(v.art.map(a.producto)).values, "n5": (v.art.astype(int).astype(str) + " · " + tx(v.art.map(a.articulo))).values,
                      "doc": (v.tipo.astype(str).str.strip() + " " + v.letra.fillna("").astype(str).str.strip() + " " + v.suc.fillna(0).astype(int).astype(str).str.zfill(4) + "-" + v.nro.fillna(0).astype(int).astype(str).str.zfill(8)).values,
                      "idcli": v.idcli.fillna(0).astype(int).values, "ficha": "factura", "fid": v.idtr.astype(int).values, "cant": v.cant.astype(float).values, "desc": ""})
    # combustibles: sin el nivel «rubro» (todos son rubro 5)
    m = I.fam == "comb"
    I.loc[m, ["n1", "n2", "n3", "n4"]] = I.loc[m, ["n2", "n3", "n4", "n5"]].values
    I.loc[m, "n5"] = ""
    pa = OUT / "fam_asientos.pkl"
    if pa.exists():
        A = pd.read_pickle(pa)
        ct = pd.read_pickle(OUT / "fam_cuentas.pkl").drop_duplicates("cta").set_index("cta")
        c = A.cta.astype("int64").astype(str)
        g6, g9 = c.str[:6], c.str[:9]
        nom = A.cta.map(ct.nombre).fillna("").astype(str)
        es_gra = g6.isin(["410201", "410202"])
        import base as B
        cat = A.cta.map(ct.cod).fillna("").map(lambda z: B.categoria(z) if z else "")
        es_serv = ~es_gra & cat.isin(["GV", "OI"]) & ~nom.str.upper().str.contains("COMBUSTIBLE")
        A = A[es_gra | es_serv].copy(); c, g6, g9, nom, es_gra = c[A.index], g6[A.index], g9[A.index], nom[A.index], es_gra[A.index]
        # grupo y subgrupo: los títulos del plan de cuentas (4.1.05.02.000.000 y 4.1.05.02.003.000)
        tit = ct.reset_index().set_index("cod").nombre
        cod = A.cta.map(ct.cod).fillna("").astype(str)
        tt = lambda k: (k.map(tit).fillna("").astype(str).str.strip().str.capitalize() + " (" + k + ")").str.strip()
        n1 = tt(cod.str[:9] + ".000.000")
        n2 = tt(cod.str[:13] + ".000")
        X = pd.DataFrame({"fecha": A.fecha.values, "fam": np.where(es_gra, "gra", "serv"), "usd": A.usd.astype(float).values,
                          "n1": n1.values, "n2": n2.values, "n3": (cod.where(cod != "", c) + " · " + nom.str.capitalize()).values, "n4": "", "n5": "",
                          "doc": (A.tipo.fillna("").astype(str).str.strip() + " " + A.letra.fillna("").astype(str).str.strip() + " " + A.suc.fillna(0).astype(int).astype(str).str.zfill(4)
                                  + "-" + A.nro.fillna(0).astype(int).astype(str).str.zfill(8) + " · asiento " + A.nroas.astype(int).astype(str)).values,
                          "idcli": A.idcli.fillna(0).astype(int).values, "ficha": "asiento", "fid": A.idas.astype(int).values, "cant": np.nan,
                          "desc": A.concepto.fillna("").astype(str).str.strip().values})
        I = pd.concat([I, X], ignore_index=True)
    I["fecha"] = pd.to_datetime(I.fecha)
    I = I[I.usd.abs() > 1e-9].reset_index(drop=True)
    _cache["L"] = I; _cache["L_k"] = k
    return I


def _base_previa(L: pd.DataFrame, corte: pd.Timestamp) -> pd.DataFrame:
    """Base de comparación «a la misma fecha»: del año anterior se sacan, para cada familia, los días que en el año actual todavía
    no tienen dato (entre su último dato y el corte general, un año antes). Así granos, que llega del mayor unos días después que
    las facturas, no se compara contra días del año anterior que este año aún no se cargaron."""
    out = L
    for h, d in L[L.fam.isin(["gra", "serv"])].groupby("fam").fecha.max().items():   # las facturas comparten el corte general
        if d < corte:
            a, b = d - pd.DateOffset(years=1), corte - pd.DateOffset(years=1)
            out = out[~((out.fam == h) & (out.fecha > a) & (out.fecha <= b))]
    return out


# ------------------------------------------------------------------ períodos
def _ej(f: pd.Series) -> pd.Series:
    return f.dt.year + (f.dt.month >= 7).astype(int)


def _ini_ej(ej: int) -> pd.Timestamp:
    return pd.Timestamp(ej - 1, 7, 1)


def _claves(f: pd.Series, per: str) -> pd.Series:
    """Clave del período dentro del ejercicio (comparable con el mismo período del ejercicio anterior)."""
    ej = _ej(f)
    if per == "anio":
        return ej.astype(str)
    if per == "trim":
        return ej.astype(str) + "-T" + (((f.dt.month - 7) % 12) // 3 + 1).astype(str)
    if per == "mes":
        return f.dt.strftime("%Y-%m")
    if per == "semana":
        ini = pd.to_datetime((ej - 1).astype(str) + "-07-01")
        return ej.astype(str) + "-S" + ((f - ini).dt.days // 7 + 1).clip(upper=53).astype(str).str.zfill(2)
    return f.dt.strftime("%Y-%m-%d")


def _clave_prev(k: str, per: str) -> str | None:
    if per == "anio":
        return str(int(k) - 1)
    if per in ("trim", "semana"):
        return f"{int(k[:4]) - 1}{k[4:]}"
    if per == "mes":
        return f"{int(k[:4]) - 1}{k[4:]}"
    try:
        d = dt.date.fromisoformat(k)
        return d.replace(year=d.year - 1).isoformat()
    except ValueError:                       # 29 de febrero
        return None


MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def _etiqueta(k: str, per: str) -> str:
    if per == "anio":
        return f"EJ{int(k) % 100:02d}"
    if per == "trim":
        return f"T{k[-1]} EJ{int(k[:4]) % 100:02d}"
    if per == "mes":
        return f"{MESES[int(k[5:7]) - 1]}-{k[2:4]}"
    if per == "semana":
        ini = _ini_ej(int(k[:4])) + pd.Timedelta(days=7 * (int(k[-2:]) - 1))
        return f"S{int(k[-2:])} · {ini.day:02d}/{ini.month:02d}"
    return f"{k[8:10]}/{k[5:7]}"


def _rango(k: str, per: str) -> tuple[str, str]:
    if per == "anio":
        a = _ini_ej(int(k)); b = pd.Timestamp(int(k), 6, 30)
    elif per == "trim":
        a = _ini_ej(int(k[:4])) + pd.DateOffset(months=3 * (int(k[-1]) - 1)); b = a + pd.DateOffset(months=3) - pd.Timedelta(days=1)
    elif per == "mes":
        a = pd.Timestamp(k + "-01"); b = a + pd.offsets.MonthEnd(0)
    elif per == "semana":
        a = _ini_ej(int(k[:4])) + pd.Timedelta(days=7 * (int(k[-2:]) - 1)); b = min(a + pd.Timedelta(days=6), pd.Timestamp(int(k[:4]), 6, 30))
    else:
        a = b = pd.Timestamp(k)
    return a.date().isoformat(), b.date().isoformat()


def _vec(x: pd.DataFrame) -> dict:
    s = x.groupby("fam").usd.sum()
    o = {h: float(s.get(h, 0.0)) for h in HOJAS}
    o["ins"] = o["com"] + o["prod"] + o["cyo"]
    o["venta"] = o["ins"] + o["comb"] + o["gra"]
    return o


def serie(per: str = "mes", ej: int | None = None) -> dict:
    """Venta por familia en cada período, con el mismo período del ejercicio anterior. per: dia|semana|mes|trim|anio."""
    if (OUT / "fam_asientos.pkl").exists():          # con datos guardados, la relectura de Clarion va en segundo plano
        if not _estado["corriendo"] and not (_estado["leido"] and time.time() - _estado["leido"] < REFRESCO_S):
            threading.Thread(target=refrescar, daemon=True).start()
    else:
        refrescar()
    if per not in ("dia", "semana", "mes", "trim", "anio"):
        raise ValueError("Período: dia, semana, mes, trim o anio.")
    L = lineas()
    corte_ins = L[L.fam.isin(["com", "prod", "cyo", "comb"])].fecha.max()
    corte_as = L[L.fam == "gra"].fecha.max() if (L.fam == "gra").any() else None
    corte = corte_ins
    L = L[L.fecha <= corte]
    Lp = _base_previa(L, corte)
    cortes = {h: (L[L.fam == h].fecha.max() if h in ("gra", "serv") else corte) for h in HOJAS if (L.fam == h).any()}
    ej_act = int(_ej(pd.Series([corte])).iloc[0])
    ej = int(ej or ej_act)
    def _G(X):
        X = X.assign(k=_claves(X.fecha, per))
        g = X.groupby(["k", "fam"]).usd.sum().unstack(fill_value=0.0)
        for h in HOJAS:
            if h not in g:
                g[h] = 0.0
        g["ins"] = g["com"] + g["prod"] + g["cyo"]
        g["venta"] = g["ins"] + g["comb"] + g["gra"]
        return g
    G, Gp = _G(L), _G(Lp)
    if per == "anio":
        ks = sorted(G.index)
    else:
        ej_k = lambda k: int(k[:4]) + (int(k[5:7]) >= 7) if per in ("mes", "dia") else int(k[:4])
        ks = sorted(k for k in G.index if ej_k(k) == ej)
        if per == "dia":                   # todos los días del ejercicio hasta el corte (los sin venta en cero)
            fin = min(corte, pd.Timestamp(ej, 6, 30))
            ks = [d.date().isoformat() for d in pd.date_range(_ini_ej(ej), fin)] if fin >= _ini_ej(ej) else []
    # el período abierto (el del corte) se compara con el anterior a la misma fecha
    fecha_prev = (corte - pd.DateOffset(years=1))
    k_corte = _claves(pd.Series([corte]), per).iloc[0]
    Lp_abierto = None
    if per != "dia":
        a0, _ = _rango(k_corte, per)
        kp = _clave_prev(k_corte, per)
        a_prev, _ = _rango(kp, per) if kp else (None, None)
        if a_prev:
            Lp_abierto = _vec(Lp[(Lp.fecha >= pd.Timestamp(a_prev)) & (Lp.fecha <= fecha_prev)])
    filas = []
    cols = HOJAS + ["ins", "venta"]
    for k in ks:
        v = {c: float(G.at[k, c]) if k in G.index else 0.0 for c in cols}
        kp = _clave_prev(k, per)
        abierto = k == k_corte and per != "dia"
        if abierto and Lp_abierto is not None:
            p = Lp_abierto
        else:
            p = {c: float(Gp.at[kp, c]) if kp in Gp.index else None for c in cols}
            if per == "anio" and kp is not None and int(kp) < int(min(G.index)):
                p = {c: None for c in cols}
        d0, d1 = _rango(k, per)
        filas.append({"k": k, "et": _etiqueta(k, per), "desde": d0, "hasta": min(d1, corte.date().isoformat()), "abierto": abierto,
                      "v": v, "p": p, "comparado_a": (fecha_prev.date().isoformat() if abierto else None)})
    ejs = sorted({int(x) for x in _ej(L.fecha).unique()})
    return N.limpio({"per": per, "ej": ej, "ej_actual": ej_act, "ejercicios": ejs, "corte": corte.date().isoformat(),
                     "corte_asientos": corte_as.date().isoformat() if corte_as is not None else None,
                     "cortes": {h: d.date().isoformat() for h, d in cortes.items()},
                     "familias": [{"k": k, "n": n, "en_venta": k in EN_VENTA or k == "ins"} for k, n in FAM], "filas": filas,
                     "lectura": {k: _estado.get(k) for k in ("leido_iso", "error")}, "metodo": __doc__})


# ------------------------------------------------------------------ apertura (drill-down)
def _sel(L: pd.DataFrame, fam: str, ruta: list[str]) -> pd.DataFrame:
    x = L[L.fam.isin(["com", "prod", "cyo"])] if fam == "ins" else L[L.fam == fam]
    for i, val in enumerate(ruta):
        x = x[x[f"n{i + 1}"] == val]
    return x


def apertura(fam: str, desde: str, hasta: str, ruta: list[str] | None = None) -> dict:
    """Siguiente nivel de una familia en un período, con el mismo período un año antes; al final, los comprobantes."""
    if fam not in HOJAS + ["ins"]:
        raise ValueError("Familia desconocida")
    ruta = list(ruta or [])
    L = lineas()
    a, b = pd.Timestamp(desde), pd.Timestamp(hasta)
    ap, bp = a - pd.DateOffset(years=1), b - pd.DateOffset(years=1)
    niv = (["Familia"] if fam == "ins" else []) + NIVELES["com" if fam == "ins" else fam]
    act, prv = _sel(L, fam, []), _sel(L, fam, [])
    if fam == "ins":                       # en el total de insumos el primer nivel es la familia; después el árbol del artículo
        fam_r = ruta[:1]
        if fam_r:
            act = act[act.fam == fam_r[0]]
        ruta_art = ruta[1:]
    else:
        ruta_art = ruta
    for i, val in enumerate(ruta_art):
        act = act[act[f"n{i + 1}"] == val]
    corte = L[L.fam.isin(["com", "prod", "cyo", "comb"])].fecha.max()
    Lb = _base_previa(L[L.fecha <= corte], corte)
    prv = act.loc[act.index.intersection(Lb.index)]
    X = act[(act.fecha >= a) & (act.fecha <= b)]
    P = prv[(prv.fecha >= ap) & (prv.fecha <= bp)]
    venta_tot = float(L[L.fam.isin(EN_VENTA) & (L.fecha >= a) & (L.fecha <= b)].usd.sum())
    venta_tot_p = float(Lb[Lb.fam.isin(EN_VENTA) & (Lb.fecha >= ap) & (Lb.fecha <= bp)].usd.sum())
    total, total_p = float(X.usd.sum()), float(P.usd.sum())
    base = {"fam": fam, "ruta": ruta, "niveles": niv, "desde": desde, "hasta": hasta, "desde_prev": ap.date().isoformat(), "hasta_prev": bp.date().isoformat(),
            "total": total, "total_p": total_p, "venta": venta_tot, "venta_p": venta_tot_p}
    nivel = len(ruta)
    if fam == "ins" and nivel == 0:
        g, gp = X.groupby("fam").usd.sum(), P.groupby("fam").usd.sum()
        nombres = dict(FAM)
        filas = [{"n": k, "et": nombres[k], "v": float(g.get(k, 0.0)), "p": float(gp.get(k, 0.0))} for k in ["com", "prod", "cyo"]]
        return N.limpio({**base, "nivel": niv[0], "filas": filas, "ultimo": False})
    col_i = len(ruta_art) + 1
    n_art = len(NIVELES["com" if fam == "ins" else fam])
    if col_i <= n_art:
        col = f"n{col_i}"
        g = X.groupby(col).usd.sum(); gp = P.groupby(col).usd.sum()
        nm = sorted(set(g.index) | set(gp.index), key=lambda z: -abs(float(g.get(z, 0.0))) - abs(float(gp.get(z, 0.0))) * 1e-6)
        filas = [{"n": z, "et": z, "v": float(g.get(z, 0.0)), "p": float(gp.get(z, 0.0))} for z in nm
                 if z != "" and (abs(float(g.get(z, 0.0))) >= 0.5 or abs(float(gp.get(z, 0.0))) >= 0.5)]
        cnt = X.groupby(col).fid.nunique()
        for f_ in filas:
            f_["ops"] = int(cnt.get(f_["n"], 0))
        return N.limpio({**base, "nivel": niv[len(ruta)], "filas": filas, "ultimo": False})
    # último nivel: los comprobantes del período
    cl = D.clientes()
    ops = X.groupby(["ficha", "fid", "doc"], as_index=False).agg(fecha=("fecha", "min"), usd=("usd", "sum"), cant=("cant", "sum"), idcli=("idcli", "first"), desc=("desc", "first"))
    ops["cliente"] = ops.idcli.map(cl.nombre if "nombre" in cl else {}).fillna("")
    ops["cliente"] = ops.cliente.where(ops.cliente != "", ops.desc.fillna(""))
    ops = ops.sort_values("fecha", ascending=False)
    filas = [{"ficha": r.ficha, "id": int(r.fid), "doc": r.doc, "fecha": r.fecha.date().isoformat(), "usd": float(r.usd),
              "cant": None if pd.isna(r.cant) else float(r.cant), "idcli": int(r.idcli), "cliente": r.cliente} for r in ops.head(3000).itertuples()]
    return N.limpio({**base, "nivel": "Comprobante", "ops": filas, "n_ops": int(len(ops)), "ultimo": True})


def conciliacion() -> dict:
    """Control: venta por ejercicio de esta pantalla contra el mayor (4101 + 4102) y contra la curva de la campaña (rubros 1–5)."""
    L = lineas()
    L = L.assign(ej=_ej(L.fecha))
    t = L.groupby(["ej", "fam"]).usd.sum().unstack(fill_value=0.0)
    out = {}
    pc = D.RAW / "contable_rubro.pkl"
    foto_may = pd.Timestamp(dt.date.fromtimestamp(pc.stat().st_mtime)) if pc.exists() else None
    try:
        cr = pd.read_pickle(D.RAW / "contable_rubro.pkl")
        cr = cr[cr.cta9.str[:4] == "4101"]
        cr["ej"] = cr.mes.str[:4].astype(int) + (cr.mes.str[5:7].astype(int) >= 7)
        may = (-cr.groupby("ej").usd.sum()).to_dict()
    except Exception:
        may = {}
    for ej, r in t.iterrows():
        ins_comb = float(r.get("com", 0) + r.get("prod", 0) + r.get("cyo", 0) + r.get("comb", 0))
        m = may.get(int(ej))
        nota = None
        if foto_may is not None and int(ej) >= int(_ej(pd.Series([foto_may])).iloc[0]):
            nota = f"ejercicio incompleto en la foto del mayor (contable_rubro.pkl del {foto_may.date().isoformat()}): no comparable"
        elif int(ej) == 2013:
            nota = ("junio de 2013: asiento manual del 30/06/2013 (concepto --0000-00008563) por -3,04 M en la 4101, revertido el "
                    "01/07/2013 por +4,035 M; queda cerca de 1 M sin identificar")
        out[int(ej)] = {"insumos_y_comb_facturas": ins_comb, "insumos_y_comb_mayor_4101": m, "dif_pct": (ins_comb / m - 1) if m else None,
                        "nota": nota, "granos_mayor_4102": float(r.get("gra", 0)), "servicios": float(r.get("serv", 0))}
    return N.limpio(out)
