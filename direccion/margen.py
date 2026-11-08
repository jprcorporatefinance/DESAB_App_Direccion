"""Margen bruto por tipo de bien para la Dirección: kardex contra sistema (y contra la contabilidad), con drill-down
tipo de bien (rubro) → familia (tipo) → subfamilia (subtipo) → producto → artículo → facturas → kardex.

El costo por kardex es el promedio ponderado de lo que se compró o produjo, salida por salida. El «costo del sistema» es el que
graba el ERP en cada renglón de la factura (cbtesitems.Costo). La contabilidad es el control independiente: venta y costo por
cuenta, abiertos por rubro con los dígitos 7 a 9 de la cuenta (necesita la extracción «contable_rubro» del costo).
Todo sale del mismo libro del kardex que usa la pantalla de Costo de ventas: no hay cifras propias.
"""
from __future__ import annotations

import pandas as pd

import costo as K
import nucleo as N
from formato import es

NIVELES = K.NIVELES                      # rubro, tipo, subtipo, producto, articulo
NOMBRE = {"rubro": "Tipo de bien", "tipo": "Familia", "subtipo": "Subfamilia", "producto": "Producto", "articulo": "Artículo"}
RUBRO_CTA = {"001": "FITOSANITARIOS", "002": "SEMILLAS", "003": "FERTILIZANTES", "004": "VARIOS", "005": "COMBUSTIBLES"}
VALUACION = {"001": "SEMILLAS", "002": "SEMILLAS", "003": "SEMILLAS", "005": "FERTILIZANTES"}   # 5.1.01.12: alfalfas, convenios, semillero, CPyD
TOL_OK, TOL_AV = 0.02, 0.05              # brecha sistema − kardex sobre la venta: verde < 2 %, ámbar < 5 %, rojo desde 5 %


def _ejs(L) -> tuple[list[int], int]:
    hoy = L.fecha.max()
    abierto = int(hoy.year + (hoy.month >= 7))
    ejs = sorted(int(e) for e in L.ej.dropna().unique() if 2013 <= e <= abierto)
    return ejs, abierto


def _rubro_cta(c9: str) -> str:
    c6, r = c9[:6], c9[6:9]
    if c6 == "510910":
        return "COMBUSTIBLES"
    if c6 == "510112":
        return VALUACION.get(r, "Otros costos contables")
    return RUBRO_CTA.get(r, "Sin rubro en la cuenta")


def contable_rubros(ej: int) -> dict | None:
    """Venta y costo contable del ejercicio por rubro; None si todavía no se extrajo el detalle por cuenta."""
    p = K.RAW / "contable_rubro.pkl"
    if not p.exists():
        return None
    C = pd.read_pickle(p)
    C["usd"] = C.usd.astype(float)
    C["ej"] = C.mes.str[:4].astype(int) + (C.mes.str[5:7].astype(int) >= 7)
    C = C[C.ej == ej].copy()
    C["rubro"] = C.cta9.map(_rubro_cta)
    C["clase"] = C.cta9.str[:6].map(lambda c: "venta" if c in K.CTA_VENTA else "costo")
    g = C.groupby(["rubro", "clase"]).usd.sum().unstack(fill_value=0.0)
    out = {}
    for r, x in g.iterrows():
        v, c = -float(x.get("venta", 0)), float(x.get("costo", 0))
        out[r] = {"venta": v, "costo": c, "margen_pct": 1 - c / v if v else None}
    return out


def _totales(L, ej: int) -> dict:
    x = L[L.ej == ej]
    v = x[x.clase == "venta"]
    ventas = float(v.valor.sum())
    ck_ventas = float(v.costo.sum())
    ck = float(x[x.linea.isin(K.LINEAS)].costo_total.sum() + x[~x.linea.isin(K.LINEAS)].ajuste.sum())
    cs = float(v.costo_erp.fillna(0).sum())
    C = K._contable(); c = C[C.ej == ej]
    vc = -float(c[c.cta6.isin(K.CTA_VENTA)].usd.sum()); cc = float(c[c.cta6.isin(K.CTA_COSTO)].usd.sum())
    return {"ventas": ventas, "costo_kardex_ventas": ck_ventas, "ajustes_kardex": ck - ck_ventas, "costo_kardex": ck, "costo_sistema": cs,
            "ventas_contables": vc, "costo_contable": cc,
            "margen_kardex": 1 - ck / ventas if ventas else None, "margen_sistema": 1 - cs / ventas if ventas else None,
            "margen_contable": 1 - cc / vc if vc else None}


def _senales(it: dict) -> list[str]:
    v, ck, cs = it["ventas"], it["costo"], it["costo_erp"]
    s = []
    if v <= 0:
        return s
    if cs <= 0 and ck > 0:
        s.append("El sistema no grabó costo en las facturas: su margen es 100 % y no sirve.")
    elif ck > 0:
        r = cs / ck
        if cs > v >= ck:
            s.append(es(f"El sistema muestra pérdida y el kardex no: el costo grabado en la factura ({r:.2f} veces el del kardex) supera al precio de venta."))
        elif r >= 1.25:
            s.append(es(f"El costo del sistema es {r:.2f} veces el del kardex: el ERP no graba el costo de lo comprado (incluye impuestos o un costo de reposición)."))
        elif r <= 0.8:
            s.append(es(f"El costo del sistema es {r:.2f} veces el del kardex: el costo grabado en la factura está desactualizado."))
    mk = 1 - ck / v
    if mk > 0.35:
        s.append(f"Margen kardex de {mk * 100:.0f} %: alto para el negocio; revisar en el kardex cómo se formó el promedio.")
    elif mk < 0:
        s.append("El kardex da pérdida: se vendió por debajo del costo promedio de lo comprado.")
    return s


def nivel(ej: int | None, niv: str, f: dict) -> dict:
    L = K._cargar()
    ejs, abierto = _ejs(L)
    ej = ej or abierto - 1
    if niv not in NIVELES:
        raise ValueError(f"Nivel desconocido: {niv}")
    r = K.nivel(ej, niv, f)
    unidades = niv in ("producto", "articulo")
    ult = {}
    if niv == "articulo" and r["items"]:      # último precio de compra del artículo hasta el fin del ejercicio, para leer el costo unitario
        arts = {x["art"] for x in r["items"]}
        Cm = L[(L.clase == "compra") & L.art.isin(arts) & (L.fecha <= pd.Timestamp(f"{ej}-06-30")) & (L.cant > 0)].sort_values("fecha")
        for a, q in Cm.groupby("art"):
            u = q.iloc[-1]; ult[int(a)] = {"precio": float(u.valor / u.cant), "fecha": str(u.fecha.date())}
    dif_tot = sum(x["costo_erp"] - x["costo"] for x in r["items"]) or 1.0
    for x in r["items"]:
        x["dif"] = x["costo_erp"] - x["costo"]
        x["dif_venta"] = x["dif"] / x["ventas"] if x["ventas"] else None
        x["dif_parte"] = x["dif"] / dif_tot
        d = abs(x["dif_venta"] or 0)
        x["estado"] = "ok" if d < TOL_OK else "av" if d < TOL_AV else "no"
        x["senales"] = _senales(x)
        if unidades and x["cant"]:
            x["u_venta"], x["u_kardex"], x["u_sistema"] = x["ventas"] / x["cant"], x["costo"] / x["cant"], x["costo_erp"] / x["cant"]
        if x.get("art") in ult:
            x["ult_compra"] = ult[x["art"]]["precio"]; x["ult_compra_fecha"] = ult[x["art"]]["fecha"]
    out = {**r, "ej": ej, "ejs": ejs, "abierto": abierto, "nombre": NOMBRE, "tolerancia": [TOL_OK, TOL_AV], "filtros": f}
    if niv == "rubro" and not any(f.values()):
        out["totales"] = _totales(L, ej)
        cr = contable_rubros(ej)
        out["contable_por_rubro"] = cr is not None
        if cr:
            for x in r["items"]:
                c = cr.get(x["n"])
                if c:
                    x["venta_contable"], x["costo_contable"], x["margen_contable_pct"] = c["venta"], c["costo"], c["margen_pct"]
                    x["dif_kardex_contable"] = x["costo"] - c["costo"]
            out["contable_sin_rubro"] = [{"n": k, **v} for k, v in cr.items() if k not in {x["n"] for x in r["items"]}]
    return N.limpio(out)


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route

    def q(r, k, d=None):
        v = r.query_params.get(k)
        return v if v not in (None, "", "null", "undefined") else d

    def ej(r):
        v = q(r, "ej")
        return int(v) if v else None

    def envolver(fn, codigo=500):
        async def h(r):
            try:
                return N.ok(await run_in_threadpool(fn, r))
            except Exception as e:  # noqa: BLE001
                return N.err(e, codigo)
        return h

    return [
        Route("/api/direccion/margen", envolver(lambda r: nivel(ej(r), q(r, "nivel", "rubro"), {c: q(r, c) for c in NIVELES[:-1]}))),
        Route("/api/direccion/margen/operaciones", envolver(lambda r: K.operaciones(ej(r), int(q(r, "art"))), 503)),
        Route("/api/direccion/margen/kardex", envolver(lambda r: K.kardex(q(r, "clave"), ej(r)))),
    ]
