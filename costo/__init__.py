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
GET  /api/costo/control                       control cruzado: kardex corregido frente a contable y sistema, brecha explicada,
                                              correcciones aplicadas y excepciones a verificar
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
 WHEN a.Concepto LIKE '%nflaci%' OR a.Concepto LIKE 'RECPA%' THEN 'AXI' WHEN a.Concepto LIKE 'AJUSTE POR REEXPRESION%' THEN 'REEXPRESION' ELSE 'NORMAL' END"""

CONSULTAS = {
    "articulos": """SELECT a.Codigo art, TRIM(a.Descripcion) articulo, a.Medida medida, a.Relacion relacion, a.Modo modo, a.CodigoProducto idprod, TRIM(p.Descripcion) producto,
        p.CodigoSubTipo idsub, TRIM(s.Descripcion) subtipo, s.CodigoTipo idtipo, TRIM(t.Descripcion) tipo, t.CodigoRubro idrubro, TRIM(r.Descripcion) rubro,
        a.Codigo_MPrima mp, a.Es_Produccion es_prod, a.CodigoCompania idcia, TRIM(co.Descripcion) compania
        FROM articulos a LEFT JOIN producto p ON p.Codigo=a.CodigoProducto LEFT JOIN subtipo s ON s.Codigo=p.CodigoSubTipo LEFT JOIN tipo t ON t.Codigo=s.CodigoTipo
        LEFT JOIN rubros r ON r.Codigo=t.CodigoRubro LEFT JOIN companias co ON co.Codigo=a.CodigoCompania""",
    "compras": """SELECT ci.IdTransaccion idtr, ci.NroRenglon ren, DATE(ci.Fecha) fecha, ci.Tipo_Cbte tipo, c.cyo, c.IdProveedor idprov, TRIM(pr.Descripcion) proveedor,
        c.Letra_Cbte letra, c.GrupoCbte pv, c.NroCbte nro, c.IdMoneda moneda, c.CotizacionM2 tc, ci.IdProducto art, ci.Cantidad cant, ci.Importe_NetoM2 usd, ci.Importe_Neto ars, ci.IdSucursal suc
        FROM comprasitems ci JOIN compras c ON c.idtransaccion=ci.IdTransaccion LEFT JOIN proveedores pr ON pr.IdProveedor=c.IdProveedor
        WHERE c.IdStatus<>0 AND ci.IdProducto>0""",
    "ventas": """SELECT i.IdTransaccion idtr, i.NroRenglon ren, DATE(i.Fecha) fecha, c.TipoCbte tipo, i.Condicion cond, i.IdArticulo art, i.Cantidad cant,
        CASE WHEN c.IdMoneda=2 THEN i.Cantidad*i.ImporteUnitarioM2 ELSE IF(i.ImporteNeto<>0,i.ImporteNeto,i.Cantidad*i.ImporteUnitario)/NULLIF(i.CotizacionM2,0) END usd,
        i.Cantidad*CASE WHEN c.IdMoneda=2 THEN i.Costo ELSE i.Costo/NULLIF(i.CotizacionM2,0) END costo_erp, i.PrecioCyO precio_cyo, c.IdSucursal suc, c.IdCliente idcli, c.Letra_Cbte letra, c.NroCbte nro,
        c.IdVendedor idvend, c.IdZona idzona, c.IdCondVta idcv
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
    # v4: notas de crédito y débito de proveedores sin artículo (precio, planes, canje, conceptos no inventariables)
    "nc_sin_art": """SELECT ci.IdTransaccion idtr, ci.NroRenglon ren, DATE(ci.Fecha) fecha, ci.Tipo_Cbte tipo, c.cyo, c.IdProveedor idprov, TRIM(pr.Descripcion) proveedor,
        c.Letra_Cbte letra, c.GrupoCbte pv, c.NroCbte nro, c.IdMoneda moneda, c.CotizacionM2 tc, TRIM(ci.Descripcion) descr, TRIM(c.Descripcion) descr_cab,
        ci.Importe_NetoM2 usd, ci.Importe_Neto ars, ci.IdCuenta cuenta, ci.IdSucursal suc
        FROM comprasitems ci JOIN compras c ON c.idtransaccion=ci.IdTransaccion LEFT JOIN proveedores pr ON pr.IdProveedor=c.IdProveedor
        WHERE c.IdStatus<>0 AND (ci.IdProducto IS NULL OR ci.IdProducto=0) AND ci.Tipo_Cbte IN ('NC','ND') AND ci.Fecha>='2019-07-01'""",
    # v4: cierre mensual del sistema (físico y pendientes por artículo) para el cierre del costo de cada mes
    "cierre_mes": """SELECT Anio anio, Mes mes, IdArticulo art, SUM(FisicoPropio) fis_p, SUM(NVPtePropio) nv_p, SUM(OCPingPropio) oc_p, SUM(ODPPendPropio) odp_p,
        SUM(ORPingPropio) orp_ing, SUM(ORPDespPropio) orp_desp, SUM(FisicoCyO) fis_t, AVG(CostoM2) costo FROM cierremitems WHERE IdStatus<>0 AND Anio>=2024 GROUP BY 1,2,3""",
    # v4: nombres para el margen por entidad
    "sucursales": "SELECT IdSucursal id, MIN(TRIM(Descripcion)) n FROM sucursales GROUP BY IdSucursal",
    "vendedores": "SELECT IdVendedor id, TRIM(Descripcion) n FROM vendedores",
    "zonas": "SELECT IdZona id, TRIM(Descripcion) n FROM zonas",
    "condvta": "SELECT IdCondVta id, TRIM(Descripcion) n FROM cond_vta",
    # venta y costo contable por rubro (dígitos 7 a 9 de la cuenta: 001 fito, 002 semillas, 003 fertilizantes, 004 varios, 005 combustibles):
    # es el control cruzado del margen kardex por tipo de bien en el tablero de Dirección
    "contable_rubro": f"""SELECT DATE_FORMAT(i.Fecha,'%Y-%m') mes, LEFT(CAST(i.IdCuenta AS CHAR),9) cta9, SUM(i.ImporteM2DB - i.ImporteM2CR) usd
        FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento
        WHERE a.IdStatus<>0 AND i.Fecha>='2012-07-01' AND ({CLASE_ASIENTO}) NOT IN ('CIERRE','APERTURA','AXI')
          AND LEFT(CAST(i.IdCuenta AS CHAR),6) IN {CTA_COSTO + CTA_VENTA}
        GROUP BY 1,2""",
}


OPCIONALES = {"nc_sin_art", "cierre_mes", "sucursales", "vendedores", "zonas", "condvta"}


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
            elif k in OPCIONALES:          # v4: si una de estas falla, el kardex se calcula igual sin esa apertura
                try:
                    pd.read_sql(sql, cn).to_pickle(RAW / f"{k}.pkl")
                except Exception:
                    traceback.print_exc()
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


# ---------------------------------------------------------------- control cruzado
TOL_VERDE, TOL_AMARILLO = 0.02, 0.05            # brecha de costo tolerada contra el contable (sobre el costo contable)


def _semaforo(x):
    if x is None or x != x:
        return "gris"
    x = abs(x)
    return "verde" if x <= TOL_VERDE else ("amarillo" if x <= TOL_AMARILLO else "rojo")


def _stock_al(L: pd.DataFrame, hasta: pd.Timestamp) -> pd.DataFrame:
    """Última posición de cada clave a una fecha, con la fecha de la última salida (venta, consumo o traspaso)."""
    x = L[L.fecha <= hasta]
    ult = x.groupby("clave").tail(1).set_index("clave")[["art", "stock", "valor_stock", "promedio", "producto", "rubro"]]
    sal = x[x.clase.isin(["venta", "consumo"]) | ((x.clase == "traspaso") & (x.cant < 0))].groupby("clave").fecha.max()
    ent = x[x.clase.isin(["compra", "produccion", "inicial"])].groupby("clave").fecha.max()
    return ult.join(sal.rename("ult_salida")).join(ent.rename("ult_entrada"))


def control() -> dict:
    """Control cruzado del costo de ventas y del stock, por ejercicio cerrado.

    Brecha de costo = costo kardex − costo contable. Como en los dos costo = compras − variación de stock,
    brecha = (compras kardex − compras contables) − (variación de stock kardex − variación del inventario contable).
      · por compras: reexpresión por inflación pasada a dólares al oficial, diferencias de cambio y compras que una base registra
        y la otra no;
      · por stock: diferencias físicas que el recuento contable absorbe en el costo, stock que el kardex no puede ver salir y
        diferencias de valuación del inventario.
    Las compras de cada base se deducen de su propio costo y su propio stock (compras = costo + stock final − stock inicial)."""
    ck_ = ("CTRL", (D / "libro.pkl").stat().st_mtime)
    if ck_ in _cache:
        return _cache[ck_]
    L = _cargar(); R = resumen(); F = [f for f in R["filas"]]
    cierre = pd.read_pickle(RAW / "cierre.pkl") if (RAW / "cierre.pkl").exists() else None
    from . import motor as K
    hoy = L.fecha.max()
    ejs = []
    prev = None
    for f in F:
        e = f["ej"]; h = pd.Timestamp(f"{e}-06-30")
        st = _stock_al(L, h)
        pos = st[st.valor_stock > 0]
        viva = pos[pos.ult_salida >= h - pd.Timedelta(days=365)]
        reg = float(L[L.ej == e].regulariza_v.sum()) / 1e6
        neto = float(st.valor_stock.sum()) / 1e6
        fila = {"ej": e, "abierto": f["abierto"], "costo_kardex": f["costo_kardex"], "costo_contable": f["costo_contable"], "costo_sistema": f["costo_sistema"],
                "ventas": f["ventas_kardex"], "brecha": f["costo_kardex"] - f["costo_contable"],
                "brecha_pct": (f["costo_kardex"] - f["costo_contable"]) / f["costo_contable"] if f["costo_contable"] else None,
                "brecha_sistema_pct": (f["costo_sistema"] - f["costo_kardex"]) / f["costo_kardex"] if f["costo_kardex"] else None,
                "stock_kardex": float(pos.valor_stock.sum()) / 1e6, "stock_kardex_neto": neto, "stock_con_salida": float(viva.valor_stock.sum()) / 1e6,
                "stock_sin_salida": float(pos.valor_stock.sum() - viva.valor_stock.sum()) / 1e6,
                "inventario_contable": f["inventario_contable_usd"], "stock_sistema": f["stock_sistema"], "regularizado": reg}
        if cierre is not None and not f["abierto"]:
            s = cierre[cierre.anio == e]
            if len(s):
                kk = K.claves()
                fq = s.assign(clave=s.art.map(kk)).groupby("clave").fis_p.sum().astype(float)
                t = st[["stock", "promedio"]].join(fq.rename("fis"), how="outer").fillna({"stock": 0.0, "fis": 0.0})
                p = t.promedio.where(t.promedio > 0).fillna(0.0)
                d = t.stock - t.fis
                ok = d.abs() <= np.maximum(1.0, 0.02 * t.fis.abs())
                fila["fisico_sistema_valuado"] = float((t.fis.clip(lower=0) * p).sum()) / 1e6
                fila["claves_que_coinciden"] = float(ok.mean()) if len(t) else None
                fila["dif_cantidades_valuada"] = float((d * p).abs().sum()) / 1e6
        if prev is not None:
            dk = neto - prev["stock_kardex_neto"]
            dc = (f["inventario_contable_usd"] or 0) - (prev["inventario_contable"] or 0)
            ck = f["costo_kardex"] + dk - reg          # compras implícitas del kardex (lo regularizado entra sin costo)
            cc = f["costo_contable"] + dc
            fila.update(compras_kardex=ck, compras_contables=cc, brecha_compras=ck - cc, brecha_stock=-(dk - dc), var_stock_kardex=dk, var_inventario_contable=dc)
        # v4: las bonificaciones de planes de proveedores bajan el costo en el kardex (NIC 2 / RT 54) pero la contabilidad las registra
        # como ingreso (410601): la brecha comparable las saca para que el control siga midiendo lo mismo
        bon = 0.0
        if "origen_nc" in L:
            bon = float(L[(L.ej == e) & (L.clase == "compra") & (L.cant == 0) & L.origen_nc.isin(["plan", "plan_est"])].valor.sum()) / 1e6
        fila["bonif_planes"] = bon
        fila["brecha_comparable"] = fila["brecha"] - bon
        fila["brecha_comparable_pct"] = fila["brecha_comparable"] / f["costo_contable"] if f["costo_contable"] else None
        fila["semaforo"] = _semaforo(fila["brecha_comparable_pct"]) if not f["abierto"] else "gris"
        ejs.append(fila); prev = fila

    # correcciones aplicadas por el motor v2
    tr = L[L.clase == "traspaso"]
    ent = tr[tr.cant > 0]
    tipo = ent.grupo.fillna("").str[0].map({"C": "Cambio de código con observación", "P": "Cambio de código en par AS+/AS− sin observación", "D": "Desarme de pack al cierre"})
    corr = []
    for nom, g in ent.groupby(tipo):
        por = g.groupby("ej").valor.sum() / 1e6
        corr.append({"n": nom, "casos": int(g.grupo.nunique()), "renglones": int(len(g)), "valor": float(g.valor.sum()) / 1e6, "por_ej": {int(k): float(v) for k, v in por.items()},
                     "que": "lo que entra lleva el costo de lo que sale (antes entraba al promedio del destino)" if nom.startswith("Cambio") else "el pack sale a su promedio y los componentes entran con ese costo"})
    if "corr_tc" in L:
        c = L[L.corr_tc.fillna(0) != 0]
        corr.append({"n": "Compra en pesos con cotización fuera de rango (±20 % de la del día)", "casos": int(c.idtr.nunique()), "renglones": int(len(c)), "valor": float(c.corr_tc.sum()) / 1e6,
                     "por_ej": {int(k): float(v) for k, v in (c.groupby("ej").corr_tc.sum() / 1e6).items()}, "que": "se reconvierte a la cotización de referencia del día (o del mes)"})
    if "corr_unidad" in L:
        c = L[L.corr_unidad.astype("boolean").fillna(False).astype(bool)]
        for cl, g in c.groupby("clase"):
            corr.append({"n": f"{'Compra' if cl == 'compra' else 'Venta'} cargada en envases y no en la unidad base", "casos": int(g.idtr.nunique()), "renglones": int(len(g)), "valor": float(g.valor.abs().sum()) / 1e6,
                         "por_ej": {int(k): float(v) for k, v in (g.groupby("ej").valor.apply(lambda v: v.abs().sum()) / 1e6).items()},
                         "que": "la cantidad se multiplica por la relación del envase (el importe no cambia; «valor» es el importe de los renglones corregidos)"})
    cl = K.claves(True)
    reglas = cl[cl.regla.str.startswith("v2")].groupby("regla").agg(articulos=("art", "size"), claves=("clave", "nunique")).reset_index()

    # antes y después (si se guardó la foto del kardex anterior a las correcciones)
    antes = None
    p1 = D / "libro_v1.pkl"
    if p1.exists():
        k = ("V1", p1.stat().st_mtime)
        if k not in _cache:
            A = pd.read_pickle(p1); A["ct"] = A.costo + A.ajuste
            ca = A[A.linea.isin(LINEAS)].groupby("ej").ct.sum().add(A[~A.linea.isin(LINEAS)].groupby("ej").ajuste.sum(), fill_value=0) / 1e6
            sa = {e: float(A[A.fecha <= pd.Timestamp(f"{e}-06-30")].groupby("clave").tail(1).valor_stock.clip(lower=0).sum()) / 1e6 for e in ca.index}
            _cache[k] = (ca, sa)
        ca, sa = _cache[k]
        antes = [{"ej": int(x["ej"]), "costo_antes": float(ca.get(x["ej"], np.nan)), "costo_despues": x["costo_kardex"], "stock_antes": sa.get(x["ej"]), "stock_despues": x["stock_kardex"]} for x in ejs]

    # excepciones a verificar al último cierre
    ult = [x for x in ejs if not x["abierto"]][-1]["ej"]
    h = pd.Timestamp(f"{ult}-06-30"); st = _stock_al(L, h)
    pos = st[st.valor_stock > 1000].copy()
    sin = pos[(pos.ult_salida.isna()) | (pos.ult_salida < h - pd.Timedelta(days=365))].sort_values("valor_stock", ascending=False)
    nunca = sin[sin.ult_salida.isna()]
    cmv = L[(L.fecha > h - pd.Timedelta(days=365)) & (L.fecha <= h) & L.clase.isin(["venta", "consumo"])].groupby("clave").costo.sum()
    viva = pos.join(cmv.rename("cmv12")); viva = viva[viva.cmv12 > 0]; viva["dias"] = viva.valor_stock / viva.cmv12 * 365
    larga = viva[viva.dias > 365].sort_values("valor_stock", ascending=False)
    def lista(df, n=40):
        return [{"clave": c, "producto": r.producto, "rubro": r.rubro, "stock": float(r.stock), "valor": float(r.valor_stock),
                 "ult_salida": None if pd.isna(r.ult_salida) else str(r.ult_salida.date()), "ult_entrada": None if pd.isna(r.ult_entrada) else str(r.ult_entrada.date()),
                 "dias": float(getattr(r, "dias", np.nan)) if hasattr(r, "dias") else None} for c, r in df.head(n).iterrows()]
    sb = L[(L.sin_base) & (L.clase == "venta")].groupby("ej").costo.sum() / 1e6
    _cache[ck_] = out = N.limpio({"ejercicios": ejs, "tolerancias": {"verde": TOL_VERDE, "amarillo": TOL_AMARILLO}, "correcciones": corr,
                     "reglas_claves": reglas, "antes_despues": antes, "ultimo_cierre": ult, "hasta": str(hoy.date()),
                     "sin_salida": lista(sin), "nunca_salio": {"n": int(len(nunca)), "valor": float(nunca.valor_stock.sum()) / 1e6},
                     "cobertura_larga": lista(larga), "sin_base": {int(k): float(v) for k, v in sb.items()},
                     "pendientes": [
                         "Semilla de producción propia (MAÍZ FLINT MILL 522): el ERP no registra el costo de la multiplicación; sale a la última compra conocida y queda como «vendido sin compra». Cargar el costo de producción por campaña.",
                         "Urea y fosfato importados 2019–2021 (UREA GRANULADA IMPORTADA, FOSFATO MONOAMONICO IMPORTADO): compras sin ninguna venta ni consumo. Confirmar con logística si pasaron por la planta o se vendieron con otro código.",
                         "Recuento físico: el stock sin salida en el último año no se puede validar con el sistema; contarlo y dar de baja lo que no exista (remito AJ− con motivo).",
                         "Materias primas de la planta (MP 1, MP 3, MP 8): el kardex conserva stock porque hay mezclas vendidas sin orden de producción que las consuma; cargar las órdenes faltantes o confirmar el físico."]})
    return out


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
        Route("/api/costo/control", envolver(lambda r: control())),
        Route("/api/costo/estado", envolver(lambda r: {"estado": _estado})),
        Route("/api/costo/recalcular", api_recalcular, methods=["POST"]),
    ] + _rutas_gestion()


def _rutas_gestion():
    """v4: margen por entidad, notas de crédito y planes de proveedores, stock y rotación, cierre mensual del costo (gestion.py)."""
    try:
        from . import gestion as GE
        return GE.rutas()
    except Exception:
        traceback.print_exc()
        return []
