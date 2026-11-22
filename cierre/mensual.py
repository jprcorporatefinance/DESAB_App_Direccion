"""Cierre mensual automático: lo que hoy hace la «planilla ancha», hecho por la plataforma con los datos del ERP.

Un botón «Procesar» corre, para el mes elegido:
  1. Lectura del ERP (comprobantes, compras, notas, cierre de stock del sistema y contabilidad del ejercicio abierto).
  2. Kardex: costo de cada venta y stock valuado (promedio ponderado móvil, notas de crédito y planes imputados al artículo).
  3. Controles cruzados de la planilla ancha, con semáforo y alarma cuando no cruzan:
       ventas comerciales contra contables, costo kardex contra contable, costo por diferencia de inventario del sistema (hoja PA),
       existencias kardex contra el físico y contra la contabilidad (control por artículo), valuación contra el precio de venta
       (análisis de valuación), artículos sin venta que cambian de valor, comprobantes cargados al costo a mano, cuenta y orden
       pendiente de liquidar contra su provisión, diferencia de cambio registrada, saldos con signo cambiado y balance que cuadra.
  4. Devengamientos y asientos propuestos, con el mismo formato que hoy se cargan a mano en Clarion:
       COSTO PROPIO (costo del mes por rubro contra compras y existencias), COSTO CMB (combustibles), PEND DE LIQUIDAR CYO
       (provisión de cuenta y orden, con su reverso el día 1), bonificaciones de planes a cobrar, intereses implícitos de las
       compras a plazo y desvalorización a valor neto de realización. Cada propuesta se compara con lo ya registrado en el mes.
  5. Estados del mes (resultado y situación patrimonial) en las dos bases, y el RECPAM estimado por la posición monetaria.
Circuito de cada asiento: propuesto → aprobado (cuatro ojos) → cargado en Clarion. El mes se cierra con todo resuelto o con
las alarmas justificadas. La plataforma no escribe en el ERP: los asientos se bajan a Excel para cargarlos.
"""
from __future__ import annotations

import datetime as dt
import io
import json
import re
import threading
import time
import traceback

import numpy as np
import pandas as pd

import nucleo as N
from . import motor as CM
from . import periodos as PE
from . import rubros as RB

RUBROS = {"FITOSANITARIOS": "001", "SEMILLAS": "002", "FERTILIZANTES": "003", "VARIOS": "004"}
CTA = {
    "costo": "5.1.01.01.{r}.001", "costo_cyo": "5.1.01.01.{r}.002", "compras": "5.1.01.04.{r}.001", "existencia": "1.1.04.01.{r}.001",
    "costo_cmb": "5.1.09.10.001.001", "compras_cmb": "5.1.01.04.005.001", "existencia_cmb": "1.1.04.06.001.001",
    "prov_cyo": "2.1.01.01.004.007", "prov_pend_entrega": "2.1.01.01.004.006", "bonif_obtenidas": "4.1.06.01.001.001",
    "bonif_a_cobrar": "1.1.03.03.006.002", "tenencia": "4.1.06.02.003.002", "intereses": "5.1.05.00.004.062",
    "intereses_a_devengar": "A CREAR · Intereses a devengar a proveedores (regularizadora)",
}
TOL = {"ventas": (0.005, 0.02), "costo": (0.02, 0.05), "stock": (0.03, 0.08), "pa": (0.02, 0.05), "cyo": (0.05, 0.15), "fisico": (0.80, 0.50)}
TASA_IMPLICITA = 0.08          # tasa anual en dólares para el interés implícito cuando la compra no trae precio de contado (a definir por Finanzas)
VENTANA_CYO = 365
ESTADO = {"corriendo": False, "paso": "", "error": None, "mes": None, "inicio": None, "fin": None, "pasos": []}
_lock = threading.Lock()


# ------------------------------------------------------------------ persistencia
def _db():
    c = N.sqlite("cierre_mensual")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS corridas(id INTEGER PRIMARY KEY AUTOINCREMENT, mes TEXT, fecha TEXT, usuario TEXT, segundos REAL, resultado TEXT);
    CREATE TABLE IF NOT EXISTS asientos(id INTEGER PRIMARY KEY AUTOINCREMENT, mes TEXT, corrida INTEGER, tipo TEXT, fecha TEXT, concepto TEXT,
        estado TEXT, usd REAL, tc REAL, calculo TEXT, lineas TEXT, registrado TEXT, creado TEXT, resuelto TEXT, resuelto_por TEXT, nota TEXT);
    CREATE TABLE IF NOT EXISTS cierres(mes TEXT PRIMARY KEY, usuario TEXT, fecha TEXT, notas TEXT, alarmas TEXT, resumen TEXT);
    """)
    return c


def _fin_mes(mes: str) -> str:
    return str(pd.Period(mes, "M").end_time.date())


def _l(cta, nombre, usd, nota=""):
    """Renglón en dólares: positivo = debe, negativo = haber."""
    return {"cuenta": cta, "nombre": nombre, "debe": round(max(usd, 0.0), 2), "haber": round(max(-usd, 0.0), 2), "nota": nota}


def _neto(lineas):
    acc = {}
    for x in lineas:
        a = acc.setdefault((x["cuenta"], x["nombre"], x.get("nota", "")), 0.0)
        acc[(x["cuenta"], x["nombre"], x.get("nota", ""))] = a + x["debe"] - x["haber"]
    out = [_l(c, n, v, nt) for (c, n, nt), v in acc.items() if abs(v) >= 0.5]
    return sorted(out, key=lambda x: (x["haber"] > 0, x["cuenta"]))


def _asiento(tipo, concepto, fecha, lineas, calculo, registrado=None):
    ln = _neto(lineas)
    d = round(sum(x["debe"] for x in ln), 2); h = round(sum(x["haber"] for x in ln), 2)
    return {"tipo": tipo, "concepto": concepto, "fecha": fecha, "lineas": ln, "usd": d, "balancea": abs(d - h) < 1.0,
            "calculo": calculo, "registrado": registrado}


def _sem(x, verde, amarillo, mayor_mejor=False):
    if x is None or x != x:
        return "gris"
    if mayor_mejor:
        return "verde" if x >= verde else ("amarillo" if x >= amarillo else "rojo")
    x = abs(x)
    return "verde" if x <= verde else ("amarillo" if x <= amarillo else "rojo")


def _ctl(id_, grupo, n, hoja, valor, estado, detalle, fmt="usd", filas=None, umbral=None):
    return {"id": id_, "grupo": grupo, "n": n, "hoja": hoja, "valor": valor, "fmt": fmt, "estado": estado, "detalle": detalle,
            "filas": filas or [], "umbral": umbral}


# ------------------------------------------------------------------ datos del mes
def _registrado(mes: str) -> pd.DataFrame:
    """Asientos manuales del mes (sin comprobante de origen) en las cuentas de costo, existencias y provisiones, con el tipo
    que les da el concepto: así se compara lo propuesto con lo que la planilla ancha ya hizo cargar."""
    from db import Sesion
    d = f"{mes}-01"; h = (pd.Period(mes, "M") + 1).strftime("%Y-%m") + "-01"
    sql = f"""SELECT CASE WHEN a.Concepto LIKE 'REVERSO%' THEN 'reverso'
                WHEN a.Concepto LIKE '%PEND%LIQ%' THEN 'cyo' WHEN a.Concepto LIKE '%CMB%' THEN 'cmb'
                WHEN a.Concepto LIKE '%COSTO PROPIO%' THEN 'costo_propio' WHEN a.Concepto LIKE '%AJUSTE DE ES%' THEN 'ajuste_stock' ELSE 'otro' END tipo,
              TRIM(p.CodCuenta) cta, TRIM(p.Descripcion) nombre, LEFT(MIN(a.Concepto), 60) concepto, COUNT(DISTINCT a.Id) asientos,
              SUM(i.ImporteM2DB - i.ImporteM2CR) usd, SUM(i.Debe - i.Haber) ars
        FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
        WHERE a.IdStatus<>0 AND a.Tipo<>'0' AND i.Fecha>='{d}' AND i.Fecha<'{h}' AND (a.IdTransaccion IS NULL OR a.IdTransaccion=0)
          AND (TRIM(p.CodCuenta) LIKE '5.1.01.0%' OR TRIM(p.CodCuenta) LIKE '5.1.01.12%' OR TRIM(p.CodCuenta) LIKE '5.1.09.10%'
               OR TRIM(p.CodCuenta) LIKE '1.1.04.0%' OR TRIM(p.CodCuenta) LIKE '2.1.01.01.004%' OR TRIM(p.CodCuenta) LIKE '4.1.06%'
               OR TRIM(p.CodCuenta) LIKE '4.1.08.02%' OR TRIM(p.CodCuenta) LIKE '5.1.09.04%')
        GROUP BY 1, 2, 3"""
    with Sesion() as s:
        f = s.filas(sql)
    R = pd.DataFrame(f, columns=["tipo", "cta", "nombre", "concepto", "asientos", "usd", "ars"])
    for c in ("usd", "ars"):
        R[c] = R[c].astype(float)
    return R


def _compras_plazo(mes: str) -> pd.DataFrame:
    """Compras de insumos con vencimiento posterior a la fecha (financiadas por el proveedor) vivas en el mes."""
    from db import Sesion
    fin = _fin_mes(mes); d = (pd.Timestamp(fin) - pd.Timedelta(days=400)).date()
    sql = f"""SELECT c.idtransaccion idtr, DATE(c.Fecha) fecha, DATE(c.Fecha_Vto) vto, c.IdProveedor idprov, TRIM(pr.Descripcion) proveedor,
            c.ImporteTotalM2 usd
        FROM compras c LEFT JOIN proveedores pr ON pr.IdProveedor=c.IdProveedor
        WHERE c.IdStatus<>0 AND c.cyo=0 AND c.TipoCbte IN ('FC','FCE') AND c.Fecha>='{d}' AND c.Fecha<='{fin}' AND c.Fecha_Vto>c.Fecha
          AND DATEDIFF(c.Fecha_Vto, c.Fecha) BETWEEN 15 AND 400 AND c.ImporteTotalM2>0
          AND EXISTS (SELECT 1 FROM comprasitems ci WHERE ci.IdTransaccion=c.idtransaccion AND ci.IdProducto>0)"""
    with Sesion() as s:
        f = s.filas(sql)
    X = pd.DataFrame(f, columns=["idtr", "fecha", "vto", "idprov", "proveedor", "usd"])
    if len(X):
        X["fecha"] = pd.to_datetime(X.fecha); X["vto"] = pd.to_datetime(X.vto); X["usd"] = X.usd.astype(float)
    return X


def _tc(mes: str) -> float | None:
    t = CM.base()["tc"]
    if not len(t):
        return None
    t = t[t.index <= mes]
    return float(t.iloc[-1]) if len(t) else None


def _rubro4(r: str) -> str:
    return r if r in RUBROS else "VARIOS"


def _cyo_pendiente(mes: str, L: pd.DataFrame) -> pd.DataFrame:
    """Cuenta y orden vendida y todavía no liquidada por el proveedor al cierre del mes, por artículo, valuada con la última
    liquidación del artículo (o el costo autorizado de la venta, o el promedio del kardex)."""
    import costo as CO
    fin = pd.Timestamp(_fin_mes(mes)); ini = fin - pd.Timedelta(days=VENTANA_CYO)
    V = pd.read_pickle(CO.RAW / "ventas.pkl"); C = pd.read_pickle(CO.RAW / "compras.pkl")
    V["fecha"] = pd.to_datetime(V.fecha); C["fecha"] = pd.to_datetime(C.fecha)
    v = V[(V.cond == "T") & (V.fecha >= ini) & (V.fecha <= fin)]
    c = C[(C.cyo.astype(str).isin(["1", "True", "S"])) & (C.fecha >= ini) & (C.fecha <= fin)]
    vq = v.groupby("art").cant.sum().astype(float)
    cq = c.groupby("art").cant.sum().astype(float)
    pend = (vq - cq.reindex(vq.index).fillna(0.0)).clip(lower=0.0)
    pend = pend[pend > 0.01]
    ult = C[(C.cyo.astype(str).isin(["1", "True", "S"])) & (C.fecha <= fin) & (C.cant.astype(float) > 0)].sort_values("fecha").groupby("art").tail(1)
    pu_liq = (ult.set_index("art").usd.astype(float) / ult.set_index("art").cant.astype(float))
    st = L[L.fecha <= fin].groupby("art").tail(1).set_index("art")
    out = pd.DataFrame({"cant": pend})
    out["pu"] = pu_liq.reindex(out.index)
    out["origen"] = np.where(out.pu.notna(), "última liquidación", None)
    pk = st.promedio.reindex(out.index)
    out["origen"] = out.origen.where(out.pu.notna(), np.where(pk.notna(), "promedio del kardex", "sin precio"))
    out["pu"] = out.pu.fillna(pk).fillna(0.0)
    out["usd"] = out.cant * out.pu
    out["articulo"] = st.articulo.reindex(out.index).fillna("")
    out["rubro"] = st.rubro.reindex(out.index).fillna("VARIOS").map(_rubro4)
    return out.reset_index().rename(columns={"index": "art"})


# ------------------------------------------------------------------ evaluación del mes
def ultimo_mes() -> str:
    import costo as CO
    h = CO._cargar().fecha.max()
    return (h.replace(day=1) - pd.Timedelta(days=1)).strftime("%Y-%m")


def _margen_rubro(K: dict, mes: str) -> list[dict]:
    """Hoja «Margen por Rubro»: del mes, acumulado del ejercicio y mismo acumulado del ejercicio anterior, propio y CyO."""
    c = K["costo"].copy()
    c["rub"] = c.rubro.where(c.rubro.isin(list(RUBROS) + ["COMBUSTIBLES"]), "VARIOS")
    e = PE.ej_de(mes)
    ini = f"{e - 1}-07"; ini_a = f"{e - 2}-07"; mes_a = f"{int(mes[:4]) - 1}{mes[4:]}"
    out = []
    for cyo, nom in ((False, "Propio"), (True, "Cuenta y orden")):
        x = c[c.cyo == cyo]
        for r in list(RUBROS) + ["COMBUSTIBLES"]:
            y = x[x.rub == r]
            def tot(a, b):
                z = y[(y.ym >= a) & (y.ym <= b)]
                v, k = float(z.venta.sum()), float(z.c.sum())
                return {"venta": v, "costo": k, "margen": v - k, "pct": (v - k) / v if v else None}
            fila = {"cond": nom, "rubro": r.title(), "mes": tot(mes, mes), "acum": tot(ini, mes), "anterior": tot(ini_a, mes_a)}
            if any(abs(fila[p]["venta"]) > 1 or abs(fila[p]["costo"]) > 1 for p in ("mes", "acum", "anterior")):
                out.append(fila)
    return out


def evaluar(mes: str | None = None, log=print) -> dict:
    import costo as CO
    from costo import gestion as G
    t0 = time.time()
    L = CO._cargar()
    mes = mes or ultimo_mes()
    if not re.match(r"^\d{4}-\d{2}$", mes):
        raise ValueError("Mes inválido.")
    f = PE.firma(); K = PE.kardex_mensual(f)
    fin = _fin_mes(mes); fin_ts = pd.Timestamp(fin); ini_ts = pd.Timestamp(f"{mes}-01")
    sig = (pd.Period(mes, "M") + 1).strftime("%Y-%m") + "-01"
    tc = _tc(mes)
    B = CM.base(); M = B["M"]
    Mm = M[M.ym == mes].groupby("cta").usd.sum()
    nom = PE._nombres(f)
    ctl, asientos, info = [], [], {}
    def seguro(nombre, fn):
        try:
            fn()
        except Exception as e:
            traceback.print_exc()
            ctl.append(_ctl("err-" + nombre, "Sistema", f"{nombre}: no se pudo calcular", "", None, "gris", f"{type(e).__name__}: {e}", "txt"))
    log("Controles: balance y estados del mes")
    # ---- 1. balance que cuadra (pesos y dólares)
    def c_balance():
        for col in ("ars", "usd"):
            E = PE.estados_mensuales(col, "contable", f)["ESP"]
            if mes not in E.columns:
                continue
            s = E.index.get_level_values("sec")
            d = float(E.loc[s.isin(["AC", "ANC"]), mes].sum() - E.loc[~s.isin(["AC", "ANC"]), mes].sum())
            ref = float(E.loc[s.isin(["AC", "ANC"]), mes].sum()) or 1.0
            ctl.append(_ctl(f"balance_{col}", "Estados", f"Activo = pasivo + patrimonio ({'pesos' if col == 'ars' else 'dólares'})", "Balance", d,
                            _sem(abs(d) / abs(ref), 1e-6, 1e-4), "diferencia entre el activo y el pasivo más el patrimonio al cierre del mes" +
                            (" (en dólares se muestra aparte como «Diferencias de conversión a dólares»)" if col == "usd" else ""), col))
        mm = M[M.ym == mes]
        d = float(mm.ars.sum())
        ctl.append(_ctl("asientos_ars", "Estados", "Asientos del mes balanceados en pesos", "Balance", d, _sem(abs(d), 1.0, 100.0),
                        "suma de debe menos haber de todos los asientos del mes", "ars"))
    seguro("balance", c_balance)
    # ---- 2. ventas comerciales contra contables; costo kardex contra contable
    H = PE.costo_historia()
    hm = next((x for x in H["mensual"] if x["mes"] == mes), None)
    def c_ventas_costo():
        vk = hm["ventas"]; vc = hm["ventas_contables"]
        p = (vk - vc) / vc if vc else None
        ctl.append(_ctl("ventas", "Ventas y costo", "Ventas facturadas (comercial) contra ventas contables", "CONTROLES", vk - vc, _sem(p, *TOL["ventas"]),
                        f"comercial {vk:,.0f} · contable {vc:,.0f} USD ({'' if p is None else f'{p:+.2%}'}); cuentas 4.1.01.01/02/03 contra la facturación de insumos y combustibles"))
        ck = hm["costo_kardex"]; cc = hm["costo_contable_neto_bonif"]
        p = (ck - cc) / cc if cc else None
        ctl.append(_ctl("costo", "Ventas y costo", "Costo por kardex contra costo contable del mes", "CONTROLES", ck - cc, _sem(p, *TOL["costo"]),
                        f"kardex {ck:,.0f} · contable neto de bonificaciones de planes {cc:,.0f} USD ({'' if p is None else f'{p:+.2%}'})"))
        info["costo_mes"] = hm
    if hm:
        seguro("ventas y costo", c_ventas_costo)
    # ---- 3. costo por diferencia de inventario del sistema (hoja PA)
    def c_pa():
        cm = CO.RAW / "cierre_mes.pkl"
        if not cm.exists():
            return
        S = pd.read_pickle(cm)
        p_ant = pd.Period(mes, "M") - 1
        def ef(per):
            s = S[(S.anio == per.year) & (S.mes == per.month)]
            return float((s.fis_p.astype(float) * s.costo.astype(float).fillna(0)).sum()) if len(s) else None
        e1, e0 = ef(pd.Period(mes, "M")), ef(p_ant)
        if e1 is None or e0 is None:
            ctl.append(_ctl("pa", "Ventas y costo", "Costo por diferencia de inventario del sistema (hoja PA)", "PA", None, "gris",
                            "el sistema todavía no generó el cierre de stock de ese mes o del anterior", "usd"))
            return
        x = K["costo"]; x = x[(x.ym == mes) & ~x.cyo & (x.rubro != "COMBUSTIBLES")]
        compras = float(x.compra.sum()); ck = float(x.c.sum())
        pa = e0 + compras - e1
        p = (ck - pa) / pa if pa else None
        ctl.append(_ctl("pa", "Ventas y costo", "Costo por diferencia de inventario del sistema (hoja PA) contra kardex", "PA", ck - pa, _sem(p, *TOL["pa"]),
                        f"inicial {e0:,.0f} + compras {compras:,.0f} − final {e1:,.0f} = {pa:,.0f} USD; kardex {ck:,.0f} USD. "
                        "La diferencia es la valuación del sistema (costo de lista del cierre) contra el promedio ponderado del kardex"))
    seguro("hoja PA", c_pa)
    # ---- 4. existencias kardex contra contabilidad
    def c_stock():
        sk, sc = hm["stock_kardex"], hm["stock_contable"]
        p = (sk - sc) / sc if sc else None
        ctl.append(_ctl("stock", "Existencias", "Existencias del kardex contra el inventario contable (insumos y combustibles)", "CONTROL POR ARTICULO",
                        sk - sc, _sem(p, *TOL["stock"]), f"kardex {sk:,.0f} · contable 1.1.04.01 + 1.1.04.06 {sc:,.0f} USD"))
    if hm:
        seguro("existencias", c_stock)
    return _evaluar_2(mes, L, K, f, M, Mm, nom, tc, fin, fin_ts, ini_ts, sig, ctl, asientos, info, seguro, log, t0)


def _evaluar_2(mes, L, K, f, M, Mm, nom, tc, fin, fin_ts, ini_ts, sig, ctl, asientos, info, seguro, log, t0):
    import costo as CO
    from costo import gestion as G
    log("Controles: kardex, físico, notas y planes")
    # ---- 5. controles del kardex (físico, negativos, ventas bajo costo, lista del sistema, notas, ventas sin compra, planes)
    gc = {}
    def c_kardex():
        gc.update(G.cierre(mes))
        hoja = {"Kardex contra el físico del sistema": "CONTROL POR ARTICULO", "Existencias negativas al cierre": "PA",
                "Ventas debajo del costo": "TOTALES FACTURACION AGRONOMIA", "Costo de lista del sistema contra el kardex": "Del mes",
                "Notas de proveedores sin clasificar": "Comprobantes Cargados al costo", "Ventas sin compra previa en su código": "PA",
                "Planes de proveedores: recibido contra estimado": "Detalle Bonificaciones"}
        for c in gc.get("controles", []):
            if c["n"].startswith("Kardex contra el costo contable"):
                continue
            ctl.append(_ctl("k_" + re.sub(r"\W+", "_", c["n"].lower())[:30], "Existencias" if "físico" in c["n"] or "negativ" in c["n"] else "Ventas y costo",
                            c["n"], hoja.get(c["n"], ""), c.get("valor"), c.get("estado", "gris"), c.get("detalle", ""), "pct" if c.get("pct") else "n",
                            filas=gc.get("ventas_bajo_costo")[:25] if c["n"].startswith("Ventas debajo") else None))
    seguro("kardex", c_kardex)
    st = L[L.fecha <= fin_ts].groupby("clave").tail(1)
    # ---- 6. valuación contra el precio de venta (hoja ANALISIS VALUACION) → desvalorización
    vnr = pd.DataFrame()
    def c_vnr():
        nonlocal vnr
        V = L[(L.clase == "venta") & (L.fecha > fin_ts - pd.Timedelta(days=90)) & (L.fecha <= fin_ts) & (L.cant > 0) & ~L.cond_orig.eq("T")]
        pv = V.groupby("clave").apply(lambda x: float(x.valor.sum() / x.cant.sum()) if x.cant.sum() else np.nan)
        s = st[(st.stock > 0.5) & (st.valor_stock > 1)].set_index("clave")
        s = s.assign(pv=pv.reindex(s.index))
        s = s[s.pv.notna() & (s.pv < s.promedio * 0.999)]
        s = s.assign(desv=(s.promedio - s.pv) * s.stock).sort_values("desv", ascending=False)
        vnr = s
        tot = float(s.desv.sum())
        ctl.append(_ctl("vnr", "Existencias", "Existencias valuadas por encima del precio de venta (valor neto de realización)", "ANALISIS VALUACION",
                        tot, "verde" if tot < 1000 else ("amarillo" if tot < 50000 else "rojo"),
                        f"{len(s)} artículos con el promedio por encima del precio de venta de los últimos 90 días: desvalorización propuesta {tot:,.0f} USD",
                        filas=[{"articulo": r.articulo, "rubro": r.rubro, "stock": float(r.stock), "promedio": float(r.promedio), "precio_venta": float(r.pv),
                                "desvalorizacion": float(r.desv)} for r in s.head(40).itertuples()]))
    seguro("valuación", c_vnr)
    # ---- 7. artículos sin venta que cambiaron de valor (hoja «Vcion en Valor de art sin vta»)
    def c_sin_venta():
        x = L[(L.fecha >= ini_ts) & (L.fecha <= fin_ts)]
        con_venta = set(x[x.clase.isin(["venta", "consumo"])].clave)
        ant = L[L.fecha < ini_ts].groupby("clave").tail(1).set_index("clave")
        fin_ = st.set_index("clave")
        cl = [c for c in set(x.clave) - con_venta if c in ant.index and c in fin_.index]
        d = pd.DataFrame({"q0": ant.stock.reindex(cl), "v0": ant.valor_stock.reindex(cl), "q1": fin_.stock.reindex(cl), "v1": fin_.valor_stock.reindex(cl),
                          "articulo": fin_.articulo.reindex(cl), "rubro": fin_.rubro.reindex(cl)})
        comp = x[x.clase == "compra"].groupby("clave").valor.sum().reindex(cl).fillna(0.0)
        d["var"] = d.v1 - d.v0 - comp
        d = d[d["var"].abs() > 1].sort_values("var", key=abs, ascending=False)
        ctl.append(_ctl("sin_venta", "Existencias", "Artículos sin venta que cambiaron de valor", "Vcion en Valor de art sin vta", float(d["var"].sum()),
                        "verde" if d["var"].abs().sum() < 500 else "amarillo", f"{len(d)} artículos: notas de crédito o ajustes de precio sobre stock sin movimiento de venta",
                        filas=[{"articulo": r.articulo, "rubro": r.rubro, "stock": float(r.q1), "valor_inicial": float(r.v0), "valor_final": float(r.v1),
                                "variacion": float(r.var)} for r in d.head(30).itertuples()]))
    seguro("artículos sin venta", c_sin_venta)
    # ---- 8. asientos manuales en cuentas de costo (hoja «Comprobantes Cargados al costo») y lo ya registrado por la planilla
    R = pd.DataFrame(columns=["tipo", "cta", "nombre", "concepto", "asientos", "usd", "ars"])
    def c_manual():
        nonlocal R
        R = _registrado(mes)
        otros = R[(R.tipo == "otro") & R.cta.str.startswith(("5.1.01.0", "5.1.01.12", "5.1.09.10"))]
        tot = float(otros.usd.sum())
        ctl.append(_ctl("manuales", "Ventas y costo", "Asientos manuales cargados al costo (provisiones por artículo y otros)", "Comprobantes Cargados al costo", tot,
                        "verde" if abs(tot) < 1000 else "amarillo",
                        "se respetan como hoy: quedan en el costo además del kardex (p. ej. la nota de débito de alfalfa)",
                        filas=[{"cuenta": r.cta, "nombre": r.nombre, "concepto": r.concepto, "asientos": int(r.asientos), "usd": float(r.usd)} for r in otros.itertuples()]))
        info["registrado"] = R.to_dict("records")
    seguro("asientos manuales", c_manual)
    return _evaluar_3(mes, L, K, f, M, Mm, nom, tc, fin, fin_ts, ini_ts, sig, ctl, asientos, info, seguro, log, t0, st, vnr, R, gc)


def _reg(R: pd.DataFrame, tipos, pref=None) -> list[dict]:
    x = R[R.tipo.isin(tipos)]
    if pref:
        x = x[x.cta.str.startswith(pref)]
    g = x.groupby(["cta", "nombre"]).usd.sum()
    return [{"cuenta": c, "nombre": n, "usd": float(v)} for (c, n), v in g.items() if abs(v) >= 0.5]


def _evaluar_3(mes, L, K, f, M, Mm, nom, tc, fin, fin_ts, ini_ts, sig, ctl, asientos, info, seguro, log, t0, st, vnr, R, gc):
    log("Controles: cuenta y orden, cambio, saldos y margen")
    nm = lambda c: nom.get(c, c)
    # ---- 9. cuenta y orden pendiente de liquidar (hojas Resumen CYO / ContableCYO) → provisión
    pend = pd.DataFrame()
    def c_cyo():
        nonlocal pend
        pend = _cyo_pendiente(mes, L)
        tot = float(pend.usd.sum())
        reg = -float(R[(R.tipo == "cyo") & (R.cta == CTA["prov_cyo"])].usd.sum())
        p = (tot - reg) / reg if reg else None
        ctl.append(_ctl("cyo", "Cuenta y orden", "Cuenta y orden vendida pendiente de liquidar: provisión calculada contra la registrada", "Resumen CYO", tot - reg,
                        _sem(p, *TOL["cyo"]) if reg else ("amarillo" if tot > 1000 else "verde"),
                        f"calculada {tot:,.0f} USD ({len(pend)} artículos; ventana de {VENTANA_CYO} días) · registrada en el mes {reg:,.0f} USD",
                        filas=[{"articulo": r.articulo, "rubro": r.rubro, "cant": float(r.cant), "precio": float(r.pu), "origen": r.origen, "usd": float(r.usd)}
                               for r in pend.sort_values("usd", ascending=False).head(40).itertuples()]))
        sp = pend[pend.origen == "sin precio"]
        if len(sp):
            ctl.append(_ctl("cyo_sin_precio", "Cuenta y orden", "Cuenta y orden pendiente sin precio para provisionar", "CYO prom", int(len(sp)), "amarillo",
                            "artículos vendidos por cuenta y orden sin liquidación previa ni promedio: cargar el costo autorizado en la nota de venta", "n"))
    seguro("cuenta y orden", c_cyo)
    # ---- 10. diferencia de cambio registrada en el mes (partidas en dólares)
    def c_cambio():
        # el ERP actualiza al cambio de cierre las cuentas con moneda patrón dólar sólo en junio (asiento «AJUSTE POR REEXPRESION»
        # contra 5.1.06.03.005.003). Lo pendiente al mes = saldo en dólares × cambio del mes − (saldo de junio × cambio de junio
        # + movimientos en pesos desde julio). Se propone cada mes y se revierte el día 1, como las demás provisiones.
        e = PE.ej_de(mes); jun = f"{e - 1}-06"
        T = CM.base()["tc"]
        tj = float(T[T.index <= jun].iloc[-1]) if len(T[T.index <= jun]) else None
        me = M[M.me.fillna(False) & M.cl.isin(["1", "2"]) & ~M.axi]
        bal = me[me.ym <= mes].groupby("cta").usd.sum(); bj = me[me.ym <= jun].groupby("cta").usd.sum()
        fl = me[(me.ym > jun) & (me.ym <= mes) & (me.clase != "REEXPRESION")].groupby("cta").ars.sum()
        gap = (bal * tc - bj.reindex(bal.index).fillna(0.0) * tj - fl.reindex(bal.index).fillna(0.0)) if (tc and tj) else pd.Series(dtype=float)
        gap = gap[gap.abs() > 1000]
        tot = float(gap.sum()) / tc if tc and len(gap) else 0.0
        reg = M[(M.ym > jun) & (M.ym <= mes) & (M.clase == "REEXPRESION")]
        ctl.append(_ctl("cambio", "Resultados financieros", "Diferencia de cambio de las partidas en dólares pendiente de registrar", "Balance",
                        tot, "verde" if abs(tot) < 5000 else "amarillo",
                        f"cambio de junio {tj:,.2f} → cambio de cierre del mes {tc:,.2f}: actualización pendiente {tot:,.0f} USD equivalentes "
                        f"({len(gap)} cuentas; {'hay' if len(reg) else 'no hay'} actualización registrada desde julio). Se propone el asiento.",
                        filas=[{"cuenta": c, "nombre": nm(c), "ars": float(v), "usd": float(v) / tc} for c, v in gap.sort_values(key=abs, ascending=False).head(25).items()]))
        if len(gap) and not len(reg):
            ln = [{"cuenta": c, "nombre": nm(c), "debe": round(max(v / tc, 0), 2), "haber": round(max(-v / tc, 0), 2), "nota": f"$ {v:,.0f}"} for c, v in gap.items()]
            tot_ars = float(gap.sum())
            k = "5.1.06.03.005.003"
            ln.append({"cuenta": k, "nombre": nm(k), "debe": round(max(-tot_ars / tc, 0), 2), "haber": round(max(tot_ars / tc, 0), 2), "nota": f"$ {-tot_ars:,.0f}"})
            info["asiento_cambio"] = ln
    seguro("diferencia de cambio", c_cambio)
    # ---- 11. saldos con signo contrario a su naturaleza
    def c_signo():
        x = M[M.cl.isin(["1", "2"]) & (M.ym <= mes)].groupby("cta").ars.sum()
        act = x[x.index.str.startswith("1") & (x < 0)]; pas = x[x.index.str.startswith("2") & (x > 0)]
        lim = 5000 * (tc or 1)
        mal = pd.concat([act[act.abs() > lim], pas[pas.abs() > lim]]).sort_values(key=abs, ascending=False)
        ctl.append(_ctl("signo", "Estados", "Cuentas con saldo de signo contrario a su naturaleza (más de 5.000 USD)", "Balance", int(len(mal)),
                        "verde" if len(mal) == 0 else ("amarillo" if len(mal) < 50 else "rojo"),
                        "activos con saldo acreedor o pasivos con saldo deudor al cierre: imputaciones a revisar o regularizadoras mal expuestas", "n",
                        filas=[{"cuenta": c, "nombre": nm(c), "saldo_ars": float(v), "saldo_usd": float(v) / tc if tc else None} for c, v in mal.head(30).items()]))
    seguro("saldos", c_signo)
    # ---- 12. margen del mes contra los doce anteriores
    def c_margen():
        c = K["costo"][~K["costo"].cyo]
        g = c.groupby("ym")[["venta", "c"]].sum()
        g = g[g.venta > 1]
        mg = (1 - g.c / g.venta)
        if mes not in mg.index:
            return
        prev = mg[mg.index < mes].tail(12)
        d = float(mg[mes] - prev.mean()) if len(prev) else None
        ctl.append(_ctl("margen", "Ventas y costo", "Margen bruto propio del mes contra el promedio de los doce anteriores", "Margen por Rubro", d,
                        _sem(d, 0.03, 0.06), f"margen del mes {mg[mes]:.1%} · promedio de los 12 meses anteriores {prev.mean():.1%}", "pct"))
    seguro("margen", c_margen)
    for x in gc.get("integraciones", []):
        # la telemetría de planta es un proyecto, no un error del mes: avisa en amarillo y no bloquea el cierre
        ctl.append(_ctl("int_" + re.sub(r"\W+", "_", x["n"].lower())[:30], "Integraciones de planta", x["n"], "", x.get("valor"),
                        "amarillo" if x.get("estado") == "rojo" else x.get("estado", "gris"),
                        x.get("que", ""), "pct" if x.get("pct") else "n"))
    return _asientos(mes, L, K, f, M, Mm, nom, tc, fin, fin_ts, ini_ts, sig, ctl, asientos, info, seguro, log, t0, st, vnr, R, pend)


def _asientos(mes, L, K, f, M, Mm, nom, tc, fin, fin_ts, ini_ts, sig, ctl, asientos, info, seguro, log, t0, st, vnr, R, pend):
    from . import indices as I
    log("Asientos propuestos y devengamientos")
    nm = lambda c: nom.get(c, c)
    c = K["costo"]; cm = c[(c.ym == mes) & ~c.cyo].copy()
    cm["rub"] = cm.rubro.where(cm.rubro.isin(list(RUBROS) + ["COMBUSTIBLES"]), "VARIOS")
    S = K["stock"]
    p_ant = (pd.Period(mes, "M") - 1).strftime("%Y-%m")
    def dstock(r):
        if mes not in S.columns:
            return None
        rub = S.index.get_level_values(0)
        m = rub.isin(list(RUBROS) + ["COMBUSTIBLES"])
        sel = (rub == r) if r != "VARIOS" else ((rub == "VARIOS") | ~m)
        return float(S.loc[sel, mes].sum() - (S.loc[sel, p_ant].sum() if p_ant in S.columns else 0.0))
    manual = R.groupby("cta").usd.sum() if len(R) else pd.Series(dtype=float)
    def no_manual(pref):
        x = Mm[Mm.index.str.startswith(pref)]
        return float(x.sum() - manual[manual.index.str.startswith(pref)].sum())
    # ---- COSTO PROPIO
    def a_costo():
        ln, calc = [], []
        for r, cod in RUBROS.items():
            ck = float(cm[cm.rub == r].c.sum()); compras = no_manual(f"5.1.01.04.{cod}")
            if abs(ck) < 0.5 and abs(compras) < 0.5:
                continue
            cc, cp, ce = CTA["costo"].format(r=cod), CTA["compras"].format(r=cod), CTA["existencia"].format(r=cod)
            ln += [_l(cc, nm(cc), ck, "costo del kardex"), _l(cp, nm(cp), -compras, "cancela las compras del mes"),
                   _l(ce, nm(ce), compras - ck, "variación de existencias = compras − costo")]
            ds = dstock(r)
            calc.append(f"{r.title()}: costo kardex {ck:,.0f} · compras contables del mes {compras:,.0f} · variación de existencias {compras - ck:,.0f}"
                        + (f" (kardex {ds:,.0f}; diferencia {compras - ck - ds:,.0f} a conciliar)" if ds is not None else ""))
        if ln:
            asientos.append(_asiento("costo_propio", "COSTO PROPIO", fin, ln, "\n".join(calc), _reg(R, ["costo_propio", "ajuste_stock"])))
    seguro("asiento costo propio", a_costo)
    # ---- COSTO CMB
    def a_cmb():
        ck = float(cm[cm.rub == "COMBUSTIBLES"].c.sum()); compras = no_manual("5.1.01.04.005")
        if abs(ck) < 0.5 and abs(compras) < 0.5:
            return
        ln = [_l(CTA["costo_cmb"], nm(CTA["costo_cmb"]), ck, "costo del kardex (litros)"), _l(CTA["compras_cmb"], nm(CTA["compras_cmb"]), -compras, "cancela las compras"),
              _l(CTA["existencia_cmb"], nm(CTA["existencia_cmb"]), compras - ck, "variación de existencias")]
        ds = dstock("COMBUSTIBLES")
        asientos.append(_asiento("cmb", "COSTO CMB", fin, ln, f"Costo kardex {ck:,.0f} · compras del mes {compras:,.0f}" +
                                 (f" · variación de stock del kardex {ds:,.0f}" if ds is not None else "") +
                                 ". ITC e IDC (recuperos y egresos) siguen como hoy: se cargan aparte con su liquidación.", _reg(R, ["cmb"])))
    seguro("asiento combustibles", a_cmb)
    # ---- PEND DE LIQUIDAR CYO y su reverso
    def a_cyo():
        if not len(pend):
            return
        g = pend.groupby("rubro").usd.sum()
        ln = [_l(CTA["costo_cyo"].format(r=RUBROS.get(r, "004")), nm(CTA["costo_cyo"].format(r=RUBROS.get(r, "004"))), float(v), "vendido sin liquidar")
              for r, v in g.items()]
        ln.append(_l(CTA["prov_cyo"], nm(CTA["prov_cyo"]), -float(g.sum())))
        calc = "Por artículo: cantidad vendida por cuenta y orden en los últimos 365 días − cantidad liquidada por el proveedor, valuada con la " \
               "última liquidación (o el promedio del kardex). " + ", ".join(f"{k} {v:,.0f}" for k, v in pend.groupby("origen").usd.sum().items())
        asientos.append(_asiento("cyo", "PEND DE LIQUIDAR CYO", fin, ln, calc, _reg(R, ["cyo"])))
        asientos.append(_asiento("cyo_reverso", "REVERSO PEND DE LIQUIDAR", sig, [{**x, "debe": x["haber"], "haber": x["debe"]} for x in ln],
                                 "Reverso el primer día del mes siguiente: la liquidación del proveedor reemplaza la provisión.", _reg(R, ["reverso"], "5.1.01.02")))
    seguro("asiento cuenta y orden", a_cyo)
    # ---- bonificaciones de planes devengadas
    def a_bonif():
        amt = -float(c[c.ym == mes].plan_est.sum())
        if abs(amt) < 0.5:
            return
        ln = [_l(CTA["bonif_a_cobrar"], nm(CTA["bonif_a_cobrar"]) + " (bonificaciones de planes a cobrar)", amt),
              _l(CTA["bonif_obtenidas"], nm(CTA["bonif_obtenidas"]), -amt)]
        asientos.append(_asiento("bonif", "BONIFICACIONES DE PLANES DEVENGADAS", fin, ln,
                                 f"Estimado del mes de los planes cargados (compras del período × bonificación pactada): {amt:,.0f} USD. Se revierte cuando llega la nota "
                                 "de crédito. Contrapartida según la política vigente (ingreso 4.1.06.01); si la Dirección decide tratarlas como menor costo, va contra el costo."))
    seguro("asiento bonificaciones", a_bonif)
    # ---- intereses implícitos de las compras a plazo
    def a_interes():
        X = _compras_plazo(mes)
        if not len(X):
            return
        X["dias"] = (X.vto - X.fecha).dt.days.clip(lower=1)
        X["interes"] = X.usd * (1 - 1 / (1 + TASA_IMPLICITA * X.dias / 365))
        a, b = ini_ts, fin_ts + pd.Timedelta(days=1)
        X["dentro"] = (X.vto.clip(upper=b) - X.fecha.clip(lower=a)).dt.days.clip(lower=0)
        X["devengado"] = X.interes * X.dentro / X.dias
        nuevas = X[(X.fecha >= a) & (X.fecha < b)]
        seg, dev = float(nuevas.interes.sum()), float(X.devengado.sum())
        mix = cm[cm.rub.isin(RUBROS)].groupby("rub").compra.sum()
        mix = mix[mix > 0]
        mix = (mix / mix.sum()) if len(mix) else pd.Series({"FITOSANITARIOS": 1.0})
        ln = [_l(CTA["intereses_a_devengar"], CTA["intereses_a_devengar"], seg)]
        ln += [_l(CTA["compras"].format(r=RUBROS[r]), nm(CTA["compras"].format(r=RUBROS[r])), -seg * w, "el stock entra a precio de contado") for r, w in mix.items()]
        ln += [_l(CTA["intereses"], nm(CTA["intereses"]), dev, "interés del mes"), _l(CTA["intereses_a_devengar"], CTA["intereses_a_devengar"], -dev)]
        asientos.append(_asiento("intereses", "INTERESES IMPLICITOS COMPRAS A PLAZO", fin, ln,
                                 f"{len(nuevas)} compras del mes con plazo (promedio {nuevas.dias.mean() if len(nuevas) else 0:,.0f} días): interés implícito {seg:,.0f} USD a una tasa de "
                                 f"{TASA_IMPLICITA:.0%} anual en dólares. Devengado en el mes de todas las compras vivas ({len(X)}): {dev:,.0f} USD. "
                                 "La cuenta regularizadora hay que crearla; la tasa la define Finanzas (cuando la orden de compra trae precio de contado se usa ese)."))
        info["compras_plazo"] = {"n": int(len(X)), "nuevas": int(len(nuevas)), "segregado": seg, "devengado": dev}
    seguro("asiento intereses", a_interes)
    # ---- desvalorización a valor neto de realización
    def a_vnr():
        if not len(vnr):
            return
        g = vnr.assign(rub=vnr.rubro.where(vnr.rubro.isin(list(RUBROS) + ["COMBUSTIBLES"]), "VARIOS")).groupby("rub").desv.sum()
        g = g[g > 0.5]
        if not len(g):
            return
        ln = []
        for r, v in g.items():
            cc = CTA["costo_cmb"] if r == "COMBUSTIBLES" else CTA["costo"].format(r=RUBROS[r])
            ce = CTA["existencia_cmb"] if r == "COMBUSTIBLES" else CTA["existencia"].format(r=RUBROS[r])
            ln += [_l(cc, nm(cc), float(v), "desvalorización a VNR"), _l(ce, nm(ce), -float(v))]
        asientos.append(_asiento("vnr", "DESVALORIZACION A VALOR NETO DE REALIZACION", fin, ln,
                                 f"{len(vnr)} artículos con el costo promedio por encima del precio de venta neto de los últimos 90 días (detalle en el control de valuación)."))
    seguro("asiento VNR", a_vnr)
    # ---- diferencia de cambio de las cuentas en dólares (sólo pesos: el lado en dólares ya está bien) y su reverso
    if info.get("asiento_cambio"):
        ln = info["asiento_cambio"]
        txt = ("Actualización al cambio de cierre del mes de las cuentas con moneda patrón dólar, acumulada desde junio. En Clarion va sólo en "
               "pesos (columna en dólares en cero): acá se muestra en dólares al cambio de cierre para que balancee igual; el importe en pesos de cada "
               "renglón está en la nota. Se revierte el día 1 y en junio la reemplaza el ajuste anual que ya hace el sistema.")
        asientos.append(_asiento("cambio", "DIFERENCIA DE CAMBIO CUENTAS U$S", fin, ln, txt))
        asientos.append(_asiento("cambio_reverso", "REVERSO DIFERENCIA DE CAMBIO CUENTAS U$S", sig,
                                 [{**x, "debe": x["haber"], "haber": x["debe"]} for x in ln], "Reverso el primer día del mes siguiente."))
    # ---- RECPAM estimado del mes (informativo: el registro formal es la reexpresión del cierre de ejercicio)
    recpam = None
    def c_recpam():
        nonlocal recpam
        idx = I.indice()[0]
        if mes not in idx.index or p_ant not in idx.index:
            return
        inf = float(idx[mes] / idx[p_ant] - 1)
        cu = CM.base()["cuentas"].set_index("cta")
        mon = [x for x in cu.index if bool(cu.monetaria.get(x)) and not bool(cu.me.get(x))]
        pos = float(M[M.cta.isin(mon) & (M.ym <= p_ant) & ~M.axi].ars.sum())
        r_ = -pos * inf
        recpam = {"inflacion": inf, "posicion_ars": pos, "recpam_ars": r_, "recpam_usd": r_ / tc if tc else None}
    seguro("RECPAM", c_recpam)
    return _cerrar_resultado(mes, f, ctl, asientos, info, recpam, tc, t0, log)


def _cerrar_resultado(mes, f, ctl, asientos, info, recpam, tc, t0, log):
    log("Estados del mes")
    est = {}
    for base in ("contable", "kardex"):
        try:
            r = PE.consultar("er", "mes", mes, mes, "usd", base)
            est[base] = [{"n": x["n"], "v": x["v"][0], "total": x.get("total")} for x in r["filas"]]
        except Exception as e:
            est[base] = [{"n": f"No se pudo armar: {e}", "v": None}]
    orden = {"rojo": 0, "amarillo": 1, "gris": 2, "verde": 3}
    ctl.sort(key=lambda x: (orden.get(x["estado"], 2), x["grupo"]))
    alarmas = [x for x in ctl if x["estado"] == "rojo"]
    cm = info.get("costo_mes") or {}
    return N.limpio({"mes": mes, "generado": dt.datetime.now().isoformat(timespec="seconds"), "segundos": round(time.time() - t0, 1), "tc": tc,
                     "resumen": {"ventas": cm.get("ventas"), "costo_kardex": cm.get("costo_kardex"), "costo_contable": cm.get("costo_contable_neto_bonif"),
                                 "margen_kardex": cm.get("margen_kardex"), "margen_contable": cm.get("margen_contable"),
                                 "stock_kardex": cm.get("stock_kardex"), "stock_contable": cm.get("stock_contable"),
                                 "alarmas": len(alarmas), "advertencias": sum(1 for x in ctl if x["estado"] == "amarillo"),
                                 "ok": sum(1 for x in ctl if x["estado"] == "verde"), "asientos": len(asientos)},
                     "margen_rubro": _margen_rubro(PE.kardex_mensual(f), mes), "controles": ctl, "asientos": asientos, "estados": est,
                     "recpam": recpam, "compras_plazo": info.get("compras_plazo"), "registrado": info.get("registrado", [])})


# ------------------------------------------------------------------ proceso completo (botón «Procesar»)
def _paso(t):
    ESTADO["paso"] = t
    ESTADO["pasos"].append({"t": t, "hora": dt.datetime.now().strftime("%H:%M:%S")})


def procesar(mes: str | None, usuario: str, leer_erp: bool = True) -> dict:
    with _lock:
        if ESTADO["corriendo"]:
            raise RuntimeError("Ya hay un proceso de cierre corriendo.")
        ESTADO.update(corriendo=True, error=None, mes=mes, inicio=dt.datetime.now().isoformat(timespec="seconds"), fin=None, pasos=[], paso="inicio")
    def tarea():
        t = time.time()
        try:
            import costo as CO
            if leer_erp:
                _paso("Leyendo comprobantes, compras, notas y stock del ERP")
                CO.extraer()
                _paso("Leyendo la contabilidad del ejercicio abierto")
                from . import extraer as X
                X.extraer(solo=[PE.ej_de(mes or ultimo_mes())], log=lambda s: None)
            _paso("Recalculando el kardex (costo de cada venta y stock valuado)")
            CO._calcular()
            m = mes or ultimo_mes()
            ESTADO["mes"] = m
            R = evaluar(m, log=_paso)
            _guardar(m, R, usuario, time.time() - t)
            ESTADO["fin"] = dt.datetime.now().isoformat(timespec="seconds")
            _paso(f"Listo: {R['resumen']['alarmas']} alarmas, {R['resumen']['advertencias']} advertencias, {len(R['asientos'])} asientos propuestos")
            N.historial(usuario, "cierre", "procesar cierre mensual", m)
        except Exception as e:
            traceback.print_exc(); ESTADO["error"] = f"{type(e).__name__}: {e}"
        finally:
            ESTADO["corriendo"] = False
    threading.Thread(target=tarea, daemon=True, name="cierre-mensual").start()
    return {"ok": True, "estado": ESTADO}


def _guardar(mes: str, R: dict, usuario: str, seg: float):
    ahora = dt.datetime.now().isoformat(timespec="seconds")
    with _db() as c:
        cur = c.execute("INSERT INTO corridas(mes, fecha, usuario, segundos, resultado) VALUES(?,?,?,?,?)",
                        (mes, ahora, usuario, seg, json.dumps(R, ensure_ascii=False, default=str)))
        cid = cur.lastrowid
        c.execute("DELETE FROM asientos WHERE mes=? AND estado='propuesto'", (mes,))
        tomados = {r[0] for r in c.execute("SELECT tipo FROM asientos WHERE mes=? AND estado IN ('aprobado','cargado')", (mes,))}
        for a in R["asientos"]:
            if a["tipo"] in tomados:
                continue                     # ya aprobado o cargado: la nueva corrida no lo pisa (se ve la diferencia en el control)
            c.execute("""INSERT INTO asientos(mes, corrida, tipo, fecha, concepto, estado, usd, tc, calculo, lineas, registrado, creado)
                         VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                      (mes, cid, a["tipo"], a["fecha"], a["concepto"], "propuesto", a["usd"], R.get("tc"), a["calculo"],
                       json.dumps(a["lineas"], ensure_ascii=False), json.dumps(a.get("registrado") or [], ensure_ascii=False), ahora))


def estado() -> dict:
    return {"estado": ESTADO}


def corrida(mes: str | None) -> dict:
    mes = mes or ultimo_mes()
    with _db() as c:
        r = c.execute("SELECT id, fecha, usuario, segundos, resultado FROM corridas WHERE mes=? ORDER BY id DESC LIMIT 1", (mes,)).fetchone()
        hist = c.execute("SELECT mes, MAX(fecha), COUNT(*) FROM corridas GROUP BY mes ORDER BY mes DESC LIMIT 24").fetchall()
        A = c.execute("SELECT id, tipo, fecha, concepto, estado, usd, tc, calculo, lineas, registrado, creado, resuelto, resuelto_por, nota FROM asientos WHERE mes=? ORDER BY id", (mes,)).fetchall()
        ci = c.execute("SELECT usuario, fecha, notas, alarmas FROM cierres WHERE mes=?", (mes,)).fetchone()
    cols = ["id", "tipo", "fecha", "concepto", "estado", "usd", "tc", "calculo", "lineas", "registrado", "creado", "resuelto", "resuelto_por", "nota"]
    asi = []
    for x in A:
        d = dict(zip(cols, x)); d["lineas"] = json.loads(d["lineas"] or "[]"); d["registrado"] = json.loads(d["registrado"] or "[]")
        asi.append(d)
    out = {"mes": mes, "ultimo_mes": ultimo_mes(), "historia": [{"mes": h[0], "fecha": h[1], "corridas": h[2]} for h in hist], "estado": ESTADO,
           "corrida": None, "asientos": asi, "cerrado": dict(zip(["usuario", "fecha", "notas", "alarmas"], ci)) if ci else None}
    if r:
        out["corrida"] = {"id": r[0], "fecha": r[1], "usuario": r[2], "segundos": r[3], **json.loads(r[4])}
    return N.limpio(out)


def resolver_asiento(ident: int, nuevo: str, nota: str, usuario: str) -> dict:
    if nuevo not in ("aprobado", "rechazado", "cargado", "propuesto"):
        raise ValueError("Estado inválido.")
    with _db() as c:
        r = c.execute("SELECT mes, estado, creado FROM asientos WHERE id=?", (ident,)).fetchone()
        if not r:
            raise ValueError("No existe el asiento.")
        if nuevo == "aprobado":
            prop = c.execute("SELECT usuario FROM corridas WHERE mes=? ORDER BY id DESC LIMIT 1", (r[0],)).fetchone()
            if prop and prop[0] == usuario and usuario not in ("admin", "jpr"):
                raise ValueError("Lo aprueba otra persona que la que procesó el mes (cuatro ojos).")
        c.execute("UPDATE asientos SET estado=?, resuelto=?, resuelto_por=?, nota=? WHERE id=?",
                  (nuevo, dt.datetime.now().isoformat(timespec="seconds"), usuario, nota or "", ident))
    N.historial(usuario, "cierre", f"asiento {nuevo}", f"{r[0]} #{ident}")
    return {"ok": True}


def cerrar_mes(mes: str, usuario: str, notas: str = "") -> dict:
    C = corrida(mes)
    if not C.get("corrida"):
        raise ValueError("Primero hay que procesar el mes.")
    rojos = [x["n"] for x in C["corrida"]["controles"] if x["estado"] == "rojo"]
    if rojos and len((notas or "").strip()) < 20:
        raise ValueError(f"Hay {len(rojos)} alarmas en rojo: para cerrar igual, escribí la justificación (al menos 20 caracteres).")
    pend = [a for a in C["asientos"] if a["estado"] == "propuesto"]
    if pend:
        raise ValueError(f"Quedan {len(pend)} asientos propuestos sin resolver (aprobar, rechazar o marcar como cargados).")
    with _db() as c:
        c.execute("INSERT OR REPLACE INTO cierres VALUES(?,?,?,?,?,?)", (mes, usuario, dt.datetime.now().isoformat(timespec="seconds"), notas,
                                                                     json.dumps(rojos, ensure_ascii=False), json.dumps(C["corrida"]["resumen"])))
    try:
        from costo import gestion as G
        G.congelar(mes, usuario, notas)
    except Exception:
        traceback.print_exc()
    N.historial(usuario, "cierre", "cerrar mes", mes)
    return {"ok": True}


def excel(mes: str) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    C = corrida(mes)
    wb = Workbook(); ws = wb.active; ws.title = "Asientos"
    ws.append([f"DESAB S.A. · Asientos propuestos del cierre de {mes} (USD; pesos al tipo de cambio de cierre)"]); ws["A1"].font = Font(bold=True, size=12)
    ws.append([])
    for a in C["asientos"]:
        if a["estado"] == "rechazado":
            continue
        ws.append([f"{a['concepto']} · {a['fecha']} · {a['estado']}"]); ws.cell(ws.max_row, 1).font = Font(bold=True)
        ws.append(["Cuenta", "Nombre", "Debe USD", "Haber USD", "Debe $", "Haber $", "Nota"])
        for c in ws[ws.max_row]:
            c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="14463A")
        tc = a.get("tc") or 0
        for l in a["lineas"]:
            ws.append([l["cuenta"], l["nombre"], l["debe"] or None, l["haber"] or None, round(l["debe"] * tc, 2) or None, round(l["haber"] * tc, 2) or None, l.get("nota", "")])
        ws.append(["", "Totales", sum(l["debe"] for l in a["lineas"]), sum(l["haber"] for l in a["lineas"])])
        ws.append([a["calculo"]]); ws.append([])
    for col, w in zip("ABCDEFG", (22, 46, 14, 14, 18, 18, 40)):
        ws.column_dimensions[col].width = w
    if C.get("corrida"):
        w2 = wb.create_sheet("Controles")
        w2.append(["Estado", "Grupo", "Control", "Hoja de la planilla ancha", "Valor", "Detalle"])
        for x in C["corrida"]["controles"]:
            w2.append([x["estado"], x["grupo"], x["n"], x["hoja"], x["valor"] if isinstance(x["valor"], (int, float)) else None, x["detalle"]])
        for col, w in zip("ABCDEF", (10, 22, 60, 28, 16, 100)):
            w2.column_dimensions[col].width = w
    b = io.BytesIO(); wb.save(b)
    return b.getvalue()
