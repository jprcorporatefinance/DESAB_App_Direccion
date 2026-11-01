"""Costo de ventas por kardex (gestión) frente al costo contable, para toda la historia.

El costo de cada venta es la cantidad vendida por el costo promedio ponderado móvil del producto en ese momento, armado con
todas las compras, liquidaciones de cuenta y orden, notas de crédito, producción de la planta y ajustes de stock registrados en
el ERP (ver motor.py). Se compara con el costo contable (asientos de las cuentas de costo) y con el costo que grabó el sistema
en cada factura (costo de reposición de la lista).

GET  /api/costo/resumen                       por ejercicio: ventas, costo kardex por línea, costo del sistema, costo contable, stocks
GET  /api/costo/nivel?ej&nivel&rubro&tipo&subtipo&producto    apertura rubro → tipo → subtipo → producto → artículo
GET  /api/costo/operaciones?ej&art            ventas de un artículo con el costo unitario del kardex en cada una
GET  /api/costo/kardex?clave|art&ej           el kardex: cada compra, venta, ajuste y producción con stock, valor y promedio
GET  /api/costo/linea?ej&linea                operaciones de una línea de ajuste (venta anticipada, mermas, devoluciones…)
GET  /api/costo/contable?ej&cuenta            cuentas contables del costo y sus asientos
GET  /api/costo/compra?id                     ficha de una compra (cabecera y renglones)
GET  /api/costo/calidad                       excepciones de datos: stock negativo, ventas sin compra, rendimientos, agrupaciones
POST /api/costo/recalcular                    vuelve a leer el ERP y recalcula el kardex (en segundo plano)
"""
from __future__ import annotations

import threading
import time
import traceback

import numpy as np
import pandas as pd

import nucleo as N

TITULO = "Costo de ventas (kardex)"
D = N.TRABAJO / "costo"
RAW = D / "raw"
CTA_COSTO = ("510101", "510102", "510103", "510104", "510112", "510910")       # costo de insumos en la contabilidad
CTA_VENTA = ("410101", "410102", "410103")
CTA_GRANOS = ("410201", "410202", "510201", "510202")        # granos: no tienen kardex, entran por la contabilidad
NIVELES = ["rubro", "tipo", "subtipo", "producto", "articulo"]
_cache: dict = {}
_estado = {"corriendo": False, "paso": "", "error": None, "fin": None}
_lock = threading.Lock()

CLASE_ASIENTO = """CASE WHEN a.Tipo = '0' THEN 'CIERRE' WHEN DATE_FORMAT(a.Fecha,'%m-%d') = '07-01' AND (a.Concepto LIKE 'APERTURA%' OR a.Concepto LIKE '--0000-00008563%') THEN 'APERTURA'
 WHEN a.Concepto LIKE '%nflaci%' THEN 'AXI' WHEN a.Concepto LIKE 'AJUSTE POR REEXPRESION%' THEN 'REEXPRESION' ELSE 'NORMAL' END"""

CONSULTAS = {
    "articulos": """SELECT a.Codigo art, TRIM(a.Descripcion) articulo, a.Medida medida, a.Relacion relacion, a.Modo modo, a.CodigoProducto idprod, TRIM(p.Descripcion) producto,
        p.CodigoSubTipo idsub, TRIM(s.Descripcion) subtipo, s.CodigoTipo idtipo, TRIM(t.Descripcion) tipo, t.CodigoRubro idrubro, TRIM(r.Descripcion) rubro,
        a.Codigo_MPrima mp, a.Es_Produccion es_prod
        FROM articulos a LEFT JOIN producto p ON p.Codigo=a.CodigoProducto LEFT JOIN subtipo s ON s.Codigo=p.CodigoSubTipo LEFT JOIN tipo t ON t.Codigo=s.CodigoTipo
        LEFT JOIN rubros r ON r.Codigo=t.CodigoRubro""",
    "compras": """SELECT ci.IdTransaccion idtr, ci.NroRenglon ren, DATE(ci.Fecha) fecha, ci.Tipo_Cbte tipo, c.cyo, c.IdProveedor idprov, TRIM(pr.Descripcion) proveedor,
        c.Letra_Cbte letra, c.GrupoCbte pv, c.NroCbte nro, c.IdMoneda moneda, c.CotizacionM2 tc, ci.IdProducto art, ci.Cantidad cant, ci.Importe_NetoM2 usd, ci.Importe_Neto ars, ci.IdSucursal suc
        FROM comprasitems ci JOIN compras c ON c.idtransaccion=ci.IdTransaccion LEFT JOIN proveedores pr ON pr.IdProveedor=c.IdProveedor
        WHERE c.IdStatus<>0 AND ci.IdProducto>0""",
    "ventas": """SELECT i.IdTransaccion idtr, i.NroRenglon ren, DATE(i.Fecha) fecha, c.TipoCbte tipo, i.Condicion cond, i.IdArticulo art, i.Cantidad cant,
        CASE WHEN c.IdMoneda=2 THEN i.Cantidad*i.ImporteUnitarioM2 ELSE IF(i.ImporteNeto<>0,i.ImporteNeto,i.Cantidad*i.ImporteUnitario)/NULLIF(i.CotizacionM2,0) END usd,
        i.Cantidad*CASE WHEN c.IdMoneda=2 THEN i.Costo ELSE i.Costo/NULLIF(i.CotizacionM2,0) END costo_erp, i.PrecioCyO precio_cyo, c.IdSucursal suc, c.IdCliente idcli, c.Letra_Cbte letra, c.NroCbte nro
        FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
        WHERE c.IDStatus IN (2,4) AND i.IdArticulo>0 AND c.TipoCbte IN ('FC','FCE','NC','NCE','ND','NDE','LCV') AND i.Fecha>='{d}' AND i.Fecha<'{h}'""",
    "ajustes": """SELECT i.IdTransaccion idtr, i.Renglon ren, DATE(i.Fecha) fecha, r.Tipo_Cbte tipo, i.Condicion cond, i.IdArticulo art, i.Cantidad_Fisico cant, r.Observaciones obs, r.IdSucursal suc
        FROM remitositems i JOIN remitos r ON r.IdTransaccion=i.IdTransaccion WHERE r.IdStatus<>0 AND r.Tipo_Cbte IN ('AS+','AS-','AJ+','AJ-') AND i.IdArticulo>0""",
    "produccion": """SELECT o.IdOrdenfab orden, o.IdArticulo art, o.Cantidad cant, o.Rechazado rech, o.Mes mes, o.Anio anio, DATE(o.Aud_Fecha) fecha, o.IdSucursal suc FROM oproduccion o WHERE o.Idstatus<>0""",
    "produccion_items": """SELECT i.IdOrdenfab orden, i.Renglon ren, i.Codigo_MPrima mp, i.IdArticulo art, i.cantidad cant, i.Cantidad_Original cant_orig, i.cantidad_Formula formula, i.Condicion cond
        FROM oproduccionitems i WHERE i.Idstatus<>0""",
    "cierre_det": """SELECT Anio anio, IdArticulo art, SUM(FisicoPropio) fis_p, SUM(DispPropio) disp_p, SUM(NVPtePropio) nv_p, SUM(OCPingPropio) oc_p,
        SUM(FisicoCyO) fis_t, SUM(TotalPropio) total_p, AVG(CostoM2) costo FROM cierremitems WHERE IdStatus<>0 AND Mes=6 GROUP BY 1,2""",
    "cierre": """SELECT Anio anio, Mes mes, IdArticulo art, SUM(TotalPropio) total_p, SUM(FisicoPropio) fis_p, SUM(TotalCyO) total_t, SUM(FisicoCyO) fis_t, AVG(CostoM2) costo, SUM(TotalM2) total_usd
        FROM cierremitems WHERE IdStatus<>0 AND Mes=6 GROUP BY 1,2,3""",
    "contable": f"""SELECT DATE_FORMAT(i.Fecha,'%Y-%m') mes, LEFT(CAST(i.IdCuenta AS CHAR),6) cta6, SUM(i.ImporteM2DB - i.ImporteM2CR) usd, SUM(i.Debe - i.Haber) ars
        FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento
        WHERE a.IdStatus<>0 AND i.Fecha>='2012-07-01' AND ({CLASE_ASIENTO}) NOT IN ('CIERRE','APERTURA','AXI')
          AND (LEFT(CAST(i.IdCuenta AS CHAR),6) IN {CTA_COSTO + CTA_VENTA + CTA_GRANOS} OR LEFT(CAST(i.IdCuenta AS CHAR),4)='1104')
        GROUP BY 1,2""",
}


# ---------------------------------------------------------------- extracción y cálculo
def extraer():
    from db import conectar
    RAW.mkdir(parents=True, exist_ok=True)
    cn = conectar()
    try:
        for k, sql in CONSULTAS.items():
            _estado["paso"] = f"leyendo {k}"
            if k == "ventas":
                partes = [pd.read_sql(sql.format(d=f"{y}-07-01", h=f"{y + 1}-07-01"), cn) for y in range(2012, pd.Timestamp.today().year + 1)]
                pd.concat(partes, ignore_index=True).to_pickle(RAW / "ventas.pkl")
            else:
                pd.read_sql(sql, cn).to_pickle(RAW / f"{k}.pkl")
    finally:
        cn.close()


def _calcular():
    from . import motor as K
    _estado["paso"] = "calculando el kardex"
    L = K.libro()
    L.to_pickle(D / "libro.pkl")
    _cache.clear()


def recalcular(leer_erp: bool = True):
    if _estado["corriendo"]:
        return
    def tarea():
        _estado.update(corriendo=True, error=None, paso="inicio")
        t = time.time()
        try:
            if leer_erp:
                extraer()
            _calcular()
            _estado["fin"] = time.strftime("%Y-%m-%d %H:%M"); _estado["segundos"] = round(time.time() - t)
        except Exception as e:
            traceback.print_exc(); _estado["error"] = f"{type(e).__name__}: {e}"
        finally:
            _estado.update(corriendo=False, paso="")
    threading.Thread(target=tarea, daemon=True, name="costo-kardex").start()


def _cargar():
    """Libro del kardex enriquecido con la jerarquía del artículo (en memoria; se recarga si cambia el archivo)."""
    p = D / "libro.pkl"
    if not p.exists():
        if (RAW / "compras.pkl").exists():
            with _lock:
                if not p.exists():
                    _calcular()
        else:
            raise RuntimeError("Todavía no se calculó el kardex: tocá «Recalcular desde el ERP».")
    k = ("L", p.stat().st_mtime)
    if k not in _cache:
        L = pd.read_pickle(p)
        A = pd.read_pickle(RAW / "articulos.pkl").set_index("art")
        L["cbte"] = L["tipo"]
        for c in ("rubro", "tipo", "subtipo", "producto", "articulo"):
            L[c] = L.art.map(A[c]).fillna("(sin clasificar)" if c != "articulo" else "")
        L.loc[L.clase.isin(["consumo", "produccion"]) & (L.rubro == "(sin clasificar)"), "rubro"] = "FERTILIZANTES"
        L["articulo"] = np.where(L.articulo == "", "Art. " + L.art.astype("Int64").astype(str), L.articulo)
        L["costo_total"] = L.costo + L.ajuste
        _cache.clear(); _cache[k] = L
    return _cache[k]


def _contable() -> pd.DataFrame:
    k = ("C", (RAW / "contable.pkl").stat().st_mtime if (RAW / "contable.pkl").exists() else 0)
    if k not in _cache:
        if not (RAW / "contable.pkl").exists():
            return pd.DataFrame(columns=["mes", "cta6", "usd", "ej"])
        C = pd.read_pickle(RAW / "contable.pkl")
        C["usd"] = C.usd.astype(float); C["ars"] = C.ars.astype(float)
        C["ej"] = C.mes.str[:4].astype(int) + (C.mes.str[5:7].astype(int) >= 7)
        _cache[k] = C
    return _cache[k]


# ---------------------------------------------------------------- consultas
LINEAS = ["Costo de ventas", "Devoluciones de clientes", "Ajuste por venta anticipada", "Diferencia en devoluciones a proveedor",
          "Ajuste de precio de compra (al costo)", "Mermas y ajustes de stock", "Diferencias de inventario al cierre"]


def resumen() -> dict:
    L = _cargar(); C = _contable()
    ejs = sorted(e for e in L.ej.unique() if e >= 2013)
    V = L[L.clase == "venta"]
    filas = []
    cierre = pd.read_pickle(RAW / "cierre.pkl")
    sis = cierre.groupby("anio").total_p.sum() / 1e6
    for e in ejs:
        x = L[L.ej == e]; v = V[V.ej == e]; c = C[C.ej == e]
        lin = {n: float(x[x.linea == n].costo_total.sum()) / 1e6 for n in LINEAS}
        lin["Residuos al vaciar el stock"] = float(x[~x.linea.isin(LINEAS)].ajuste.sum()) / 1e6
        ventas = float(v.valor.sum()) / 1e6
        ck = sum(lin.values())
        cerp = float(v.costo_erp.fillna(0).sum()) / 1e6
        cc = float(c[c.cta6.isin(CTA_COSTO)].usd.sum()) / 1e6
        vc = -float(c[c.cta6.isin(CTA_VENTA)].usd.sum()) / 1e6
        g = c.groupby("cta6").usd.sum() / 1e6
        gr = None       # granos: venta (410201) contra su costo (510201); el ajuste de precio (410202 / 510202) va aparte y no entra en la venta neta
        if abs(g.get("410201", 0)) > 0:
            gr = {"venta": -float(g.get("410201", 0)), "costo": float(g.get("510201", 0)), "ajuste_precio": -float(g.get("410202", 0)) - float(g.get("510202", 0))}
        rub = []
        for nom, r in v.groupby("rubro"):
            tip = [{"n": t, "ventas": float(q.valor.sum()) / 1e6, "costo": float(q.costo.sum()) / 1e6, "costo_erp": float(q.costo_erp.fillna(0).sum()) / 1e6}
                   for t, q in r.groupby("tipo")] if len(r.tipo.unique()) > 1 else []
            rub.append({"n": nom, "ventas": float(r.valor.sum()) / 1e6, "costo": float(r.costo.sum()) / 1e6, "costo_erp": float(r.costo_erp.fillna(0).sum()) / 1e6,
                        "tipos": sorted(tip, key=lambda z: -z["ventas"])})
        rub.sort(key=lambda z: -z["ventas"])
        hasta = pd.Timestamp(f"{e}-06-30")
        st = L[L.fecha <= hasta].groupby("clave").tail(1)
        inv = float(C[(C.cta6.str[:4] == "1104") & (C.ej <= e)].usd.sum()) / 1e6 if len(C) else None
        filas.append({"ej": int(e), "ventas_kardex": ventas, "costo_kardex": ck, "lineas": lin, "costo_sistema": cerp, "ventas_contables": vc, "rubros": rub, "granos": gr, "costo_contable": cc,
                      "margen_kardex": 1 - ck / ventas if ventas else None, "margen_sistema": 1 - cerp / ventas if ventas else None,
                      "margen_contable": 1 - cc / vc if vc else None, "diferencia": ck - cc,
                      "stock_kardex": float(st.valor_stock.sum()) / 1e6, "stock_kardex_positivo": float(st.valor_stock.clip(lower=0).sum()) / 1e6,
                      "claves_negativas": int((st.stock < -1).sum()),
                      "regularizado_acum": float(L[L.fecha <= hasta + pd.Timedelta(days=1)].regulariza_v.sum()) / 1e6,
                      "regularizado_ej": float(x.regulariza_v.sum()) / 1e6, "stock_sistema": float(sis.get(e)) if e in sis.index else None,
                      "inventario_contable_usd": inv,
                      "abierto": e > int(L.fecha.max().year + (L.fecha.max().month >= 7)) - 1})
    for f in filas:   # unidades vendidas con un código y compradas con otro: su costo ya se reconoció en la venta
        f["stock_kardex_ajustado"] = f["stock_kardex"] - f["regularizado_acum"]
    return N.limpio({"filas": filas, "estado": _estado, "hasta": str(L.fecha.max().date()), "eventos": len(L)})


def _filtro(L, f: dict):
    for c in NIVELES[:-1]:
        if f.get(c):
            L = L[L[c] == f[c]]
    return L


def nivel(ej: int | None, niv: str, f: dict) -> dict:
    L = _cargar()
    V = L[(L.clase == "venta")]
    if ej:
        V = V[V.ej == ej]
    V = _filtro(V, f)
    g = V.groupby(niv).agg(ventas=("valor", "sum"), costo=("costo", "sum"), costo_erp=("costo_erp", "sum"), cant=("cant", "sum"), ops=("idtr", "nunique"),
                           art=("art", "first"), clave=("clave", "first"))
    g = g[(g.ventas.abs() > 1) | (g.costo.abs() > 1)].sort_values("ventas", ascending=False)
    items = [{"n": k, "ventas": float(r.ventas), "costo": float(r.costo), "costo_erp": float(r.costo_erp or 0), "margen": float(r.ventas - r.costo),
              "margen_pct": float(1 - r.costo / r.ventas) if r.ventas else None, "margen_erp_pct": float(1 - (r.costo_erp or 0) / r.ventas) if r.ventas else None,
              "cant": float(r.cant), "ops": int(r.ops), "art": int(r.art) if niv == "articulo" else None, "clave": r.clave if niv == "articulo" else None}
             for k, r in g.iterrows()]
    tv = float(V.valor.sum()); tc = float(V.costo.sum())
    return N.limpio({"nivel": niv, "items": items, "ventas": tv, "costo": tc, "costo_erp": float(V.costo_erp.fillna(0).sum()),
                     "margen_pct": 1 - tc / tv if tv else None, "siguiente": NIVELES[NIVELES.index(niv) + 1] if niv != "articulo" else "operaciones"})


def _nombres_clientes(ids) -> dict:
    ids = sorted({int(i) for i in ids if i and i == i})
    if not ids:
        return {}
    from db import Sesion
    out = {}
    with Sesion() as s:
        for i in range(0, len(ids), 800):
            lote = ",".join(str(x) for x in ids[i:i + 800])
            for r in s.filas(f"SELECT IdCliente id, Razon_Social n FROM clientes WHERE IdCliente IN ({lote})"):
                out[int(r["id"])] = r["n"]
    return out


def operaciones(ej: int | None, art: int) -> dict:
    L = _cargar()
    V = L[(L.clase == "venta") & (L.art == art)]
    if ej:
        V = V[V.ej == ej]
    V = V.sort_values("fecha")
    try:
        nom = _nombres_clientes(V.idcli.dropna().unique())
    except Exception:
        nom = {}
    filas = [{"fecha": str(r.fecha.date()), "comprobante": f"{r.cbte} {r.letra if isinstance(r.letra, str) else ''} {int(r.suc or 0):04d}-{int(r.nro or 0):08d}" if "letra" in V else r.cbte,
              "idtr": int(r.idtr), "cliente": nom.get(int(r.idcli), "") if r.idcli == r.idcli and r.idcli else "", "condicion": "Cuenta y orden" if r.cond_orig == "T" else "Propia",
              "cant": float(r.cant), "precio": float(r.valor / r.cant) if r.cant else None, "venta": float(r.valor),
              "costo_unit": float(r.costo / r.cant) if r.cant else None, "costo": float(r.costo), "costo_erp": float(r.costo_erp or 0),
              "margen": float(r.valor - r.costo), "sin_base": bool(r.sin_base)} for r in V.itertuples()]
    a = V.iloc[0] if len(V) else None
    return N.limpio({"filas": filas, "n": len(filas), "venta": float(V.valor.sum()), "costo": float(V.costo.sum()), "costo_erp": float(V.costo_erp.fillna(0).sum()),
                     "articulo": a.articulo if a is not None else "", "clave": a.clave if a is not None else None})


def kardex(clave: str, ej: int | None) -> dict:
    L = _cargar()
    K = L[L.clave == clave].sort_values(["fecha", "o"], kind="mergesort")
    if not len(K):
        raise ValueError("No hay movimientos para esa clave.")
    ini = None
    if ej:
        antes = K[K.fecha < pd.Timestamp(f"{ej - 1}-07-01")]
        ini = {"stock": float(antes.stock.iloc[-1]), "valor": float(antes.valor_stock.iloc[-1]), "promedio": float(antes.promedio.iloc[-1])} if len(antes) else {"stock": 0, "valor": 0, "promedio": None}
        K = K[K.ej == ej]
    filas = []
    for r in K.itertuples():
        entra = r.clase in ("compra", "produccion", "inicial") or (r.clase == "ajuste" and r.cant > 0) or (r.clase == "venta" and r.cant < 0)
        q = abs(r.cant)
        filas.append({"fecha": str(r.fecha.date()), "clase": r.clase, "linea": r.linea, "tipo": r.cbte, "idtr": int(r.idtr) if r.idtr == r.idtr else None,
                      "articulo": r.articulo, "contraparte": r.contraparte if isinstance(r.contraparte, str) else "",
                      "condicion": "CyO" if r.cond_orig == "T" else "Propia",
                      "entrada": q if entra else None, "salida": None if entra else q,
                      "valor_entrada": float(r.valor) if r.clase in ("compra", "produccion", "inicial") else (float(-r.costo) if entra else None),
                      "precio": float(r.valor / r.cant) if r.clase in ("compra", "produccion", "inicial") and r.cant else None,
                      "costo": float(r.costo) if not entra else None, "ajuste": float(r.ajuste) or None,
                      "stock": float(r.stock), "valor_stock": float(r.valor_stock), "promedio": float(r.promedio) if r.promedio == r.promedio else None,
                      "rendimiento": float(r.rendimiento) if getattr(r, "rendimiento", 1) not in (1, None) else None})
    arts = sorted(set(K.articulo))
    return N.limpio({"clave": clave, "articulos": arts, "inicial": ini, "filas": filas[-4000:], "n": len(filas), "recortado": len(filas) > 4000,
                     "rubro": K.rubro.iloc[0], "producto": K.producto.iloc[0]})


def linea(ej: int, nombre: str) -> dict:
    L = _cargar()
    X = L[(L.ej == ej) & (L.linea == nombre)].copy()
    X = X.reindex(X.costo_total.abs().sort_values(ascending=False).index).head(1500)
    filas = [{"fecha": str(r.fecha.date()), "tipo": r.cbte, "idtr": int(r.idtr) if r.idtr == r.idtr else None, "clase": r.clase, "clave": r.clave, "articulo": r.articulo,
              "producto": r.producto, "contraparte": r.contraparte if isinstance(r.contraparte, str) else "", "cant": float(r.cant), "importe": float(r.costo_total)} for r in X.itertuples()]
    return N.limpio({"filas": filas, "total": float(L[(L.ej == ej) & (L.linea == nombre)].costo_total.sum()), "n": len(filas)})


def contable(ej: int, cuenta: str | None) -> dict:
    from db import Sesion
    if not cuenta:
        C = _contable(); C = C[(C.ej == ej) & C.cta6.isin(CTA_COSTO)]
        g = C.groupby("cta6").usd.sum()
        with Sesion() as s:
            nom = {r["c"]: r["n"] for r in s.filas("SELECT LEFT(CAST(IdCuenta AS CHAR),6) c, TRIM(Descripcion) n FROM plan_cuentas WHERE CAST(IdCuenta AS CHAR) LIKE '51%000000'")}
        return N.limpio({"items": [{"cuenta": k, "n": f"{k} · {nom.get(k, '')}", "usd": float(v)} for k, v in g.items()], "total": float(g.sum())})
    if not (cuenta.isdigit() and len(cuenta) == 6):
        raise ValueError("Cuenta inválida.")
    d, h = f"{ej - 1}-07-01", f"{ej}-07-01"
    sql = f"""SELECT a.Id idasiento, a.NroAsiento nro, DATE_FORMAT(i.Fecha,'%Y-%m-%d') fecha, CAST(i.IdCuenta AS CHAR) cta, TRIM(p.Descripcion) cuenta,
        COALESCE(NULLIF(TRIM(i.Concepto),''), a.Concepto) concepto, (i.ImporteM2DB - i.ImporteM2CR) usd, (i.Debe - i.Haber) ars, a.Aud_Usuario usuario, a.IdTransaccion idtr
        FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
        WHERE a.IdStatus<>0 AND i.Fecha>='{d}' AND i.Fecha<'{h}' AND LEFT(CAST(i.IdCuenta AS CHAR),6)='{cuenta}' AND ({CLASE_ASIENTO}) NOT IN ('CIERRE','APERTURA','AXI')
        ORDER BY ABS(i.ImporteM2DB - i.ImporteM2CR) DESC LIMIT 1500"""
    with Sesion() as s:
        filas = s.filas(sql)
    for x in filas:
        x["usd"] = float(x["usd"] or 0); x["ars"] = float(x["ars"] or 0)
    return N.limpio({"filas": filas, "n": len(filas), "total": sum(x["usd"] for x in filas), "limite": len(filas) >= 1500})


def compra(ident: int) -> dict:
    from db import Sesion
    ident = int(ident)
    with Sesion() as s:
        cab = s.filas(f"""SELECT c.idtransaccion idtr, c.TipoCbte tipo, c.Letra_Cbte letra, c.GrupoCbte pv, c.NroCbte nro, DATE_FORMAT(c.Fecha,'%Y-%m-%d') fecha, c.cyo,
            pr.Descripcion proveedor, c.IdMoneda moneda, c.CotizacionM2 tc, c.ImporteTotal total_ars, c.ImporteTotalM2 total_usd, DATE_FORMAT(c.Fecha_Vto,'%Y-%m-%d') vence,
            c.Descripcion descripcion, c.Aud_Usuario usuario FROM compras c LEFT JOIN proveedores pr ON pr.IdProveedor=c.IdProveedor WHERE c.idtransaccion={ident}""")
        ren = s.filas(f"""SELECT NroRenglon renglon, IdProducto articulo, Descripcion descripcion, Cantidad cantidad, Importe_Unitario precio_ars, Importe_UnitarioM2 precio_usd,
            Importe_Neto neto_ars, Importe_NetoM2 neto_usd FROM comprasitems WHERE IdTransaccion={ident} ORDER BY 1""")
        asi = s.filas(f"SELECT a.Id idasiento, a.NroAsiento nro, DATE_FORMAT(a.Fecha,'%Y-%m-%d') fecha, a.Concepto concepto FROM asientos a WHERE a.IdTransaccion={ident} LIMIT 5")
    return N.limpio({"cabecera": cab[0] if cab else {}, "renglones": ren, "asientos": asi})


def calidad() -> dict:
    L = _cargar()
    ult = L.groupby("clave").tail(1)
    neg = ult[ult.stock < -1].sort_values("valor_stock").head(60)
    sb = L[L.sin_base].groupby("ej").costo.sum() / 1e6
    alf = L[L.get("rendimiento", pd.Series(1.0, index=L.index)) > 1].groupby("clave").rendimiento.first()
    pools = L[L.clave.str.startswith("MP ")].groupby("clave").art.nunique()
    cyo = L[(L.clase == "venta")].groupby("ej").apply(lambda x: float(x[x.cond_orig == "T"].valor.sum() / x.valor.sum()) if x.valor.sum() else None)
    return N.limpio({
        "negativos": [{"clave": r.clave, "producto": r.producto, "rubro": r.rubro, "stock": float(r.stock), "valor": float(r.valor_stock)} for r in neg.itertuples()],
        "negativo_total": float(ult[ult.stock < -1].valor_stock.sum()), "positivo_total": float(ult[ult.stock > 1].valor_stock.sum()),
        "sin_base": {int(k): float(v) for k, v in sb.items()}, "rendimientos": {k: float(v) for k, v in alf.items()},
        "agrupaciones": {k: int(v) for k, v in pools.items()}, "cyo_share": {int(k): v for k, v in cyo.items()}})


# ---------------------------------------------------------------- rutas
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
            except Exception as e:
                return N.err(e, codigo)
        return h

    async def api_recalcular(r):
        if not N.edita(r):
            return N.solo_lectura()
        recalcular(leer_erp=q(r, "solo_calculo") != "1")
        return N.ok({"estado": _estado})

    return [
        Route("/api/costo/resumen", envolver(lambda r: resumen())),
        Route("/api/costo/nivel", envolver(lambda r: nivel(ej(r), q(r, "nivel", "rubro"), {c: q(r, c) for c in NIVELES[:-1]}))),
        Route("/api/costo/operaciones", envolver(lambda r: operaciones(ej(r), int(q(r, "art"))), 503)),
        Route("/api/costo/kardex", envolver(lambda r: kardex(q(r, "clave"), ej(r)))),
        Route("/api/costo/linea", envolver(lambda r: linea(ej(r), q(r, "linea")))),
        Route("/api/costo/contable", envolver(lambda r: contable(ej(r), q(r, "cuenta")), 503)),
        Route("/api/costo/compra", envolver(lambda r: compra(int(q(r, "id"))), 503)),
        Route("/api/costo/calidad", envolver(lambda r: calidad())),
        Route("/api/costo/estado", envolver(lambda r: {"estado": _estado})),
        Route("/api/costo/recalcular", api_recalcular, methods=["POST"]),
    ]
