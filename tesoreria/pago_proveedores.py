"""Tesorería · ¿Se pagó bien o se pagó mal? Efecto financiero y económico de cada pago a proveedores (27/11/2026).

Pedido del dueño: los proveedores son la salida de caja más grande (EJ26: unos 79 M USD contra 91 M de cobranzas). La
herramienta dice, pago por pago, si la forma de pagar rindió, fue neutra o restó, y liga ese efecto financiero con el
económico de lo que se compró.

Unidad: la aplicación de una orden de pago (OP) a una factura, liquidación o nota de débito del proveedor
(cbtes_aplica_val, TipoCbte='OP'). Fecha de pago = fecha de la OP (Fecha_O): los cheques de terceros endosados, las
transferencias y la caja salen ese día; los cheques propios diferidos (≈ 6 % de lo pagado) salen después y acá se toman
en la fecha de la OP. Vencimiento pactado = ctacte_prov.Fecha_Vence de la factura; plan = compras.IdCondCpra.

Efecto financiero de cada pago, contra pagar justo al vencimiento (todo en USD):
  * anticipar d días cuesta el rendimiento de la caja: importe × tasa_caja × d / 365 (tasa de colocación en USD de la
    posición financiera, tesoreria/posicion_optima.py PARAM usd_invertido_tasa);
  * anticipar gana el descuento por pronto pago (NC del proveedor «pronto pago / contado» medidas en el ERP, repartidas
    entre los pagos anticipados de ese proveedor y ejercicio) y, en los planes precancelables de Corteva (Z35, Z43), la
    tasa del plan por los días precancelados (supuesto: la precancelación se reconoce a la tasa del plan);
  * pagar tarde ahorra caja (importe × tasa_caja × días / 365) pero paga los intereses punitorios que el proveedor haya
    facturado (ND «intereses / mora») y, en Corteva, pierde el rebate condicionado al pago en término (asistencia de
    cobranza y billetera; supuesto calibrado: lo cobrado por esos conceptos en EJ25 ÷ lo pagado en término a Corteva en
    EJ25; editable);
  * el plan elegido: financiar a la tasa del plan (financiamiento/medir.py: pares contado contra financiado) contra la
    tasa alternativa de los bancos por los días pactados: importe × (tasa_alternativa − tasa_plan) × plazo / 365.
  valor creado por la decisión de pago = la suma de lo anterior.
  Clase: «rinde» si supera +banda × importe, «resta» si queda debajo de −banda × importe, «neutro» en el medio.

Efecto económico de lo que se compró con cada factura:
  * margen = importe × margen sobre costo de los artículos de la factura cuando se vendieron (kardex de la plataforma,
    datos/costo/libro.pkl: ventas y costo del artículo en los 12 meses que siguen a la compra; si no se vendió, toda su
    historia; si no, su rubro); facturas sin mercadería (servicios, gasoil, fletes) quedan sin margen;
  * rebates = importe × bonificaciones del proveedor en el ejercicio (4.1.06.01, estados/bonif.py, sin devengamientos de
    cierre) ÷ compras del proveedor en el ejercicio; EJ27 usa la tasa de EJ26 (los rebates se acreditan en marzo);
  * costo financiero del plazo = interés implícito del plan (importe × tasa_plan × plazo / 365);
  valor de la compra = margen a precio de contado + rebates − costo financiero del plazo (= margen del kardex + rebates).

Validación: lo pagado en el período se concilia contra el flujo directo de tesorería (tesoreria/directo.py, tabla
directo_real3, familias PRO y CPR) por los medios de cada OP (endosos, bancos, caja, cheques propios, retenciones).

Datos: réplica de Clarion (estados/erp.py, sólo lectura) → datos/pagos_proveedores/base.json (`extraer()`).
Supuestos editables: datos/pagos_proveedores/supuestos.json.
API: GET /api/pentagono/pagos-proveedores?desde=AAAA-MM&hasta=AAAA-MM[&prov=Id][&plan=cond][&op=Id]
     POST /api/pentagono/pagos-proveedores/actualizar   (vuelve a leer el ERP en segundo plano)
     POST /api/pentagono/pagos-proveedores/supuestos    (guarda supuestos)
Uso: python -m tesoreria.pago_proveedores --extraer
"""
from __future__ import annotations

import bisect
import collections
import datetime as dt
import json
import pathlib
import threading
import time
import traceback

RAIZ = pathlib.Path(__file__).resolve().parent.parent
DIR = RAIZ / "datos" / "pagos_proveedores"
BASE = DIR / "base.json"
SUP = DIR / "supuestos.json"
DESDE_EXTRACCION = "2024-07-01"
CORTEVA = (1, 37, 7678)
PRECANCELABLES = {30, 36}            # Z35 y Z43 precancelables (financiamiento/medir.py COND_NOMBRE)
DEVENGAMIENTO = "Devengamientos de cierre (provisión − reversión)"
COND_REBATE = ("Asistencia de cobranza", "Billetera")
PLANES_COMERCIALES = "Planes comerciales y programas"

_estado = {"corriendo": False, "paso": "", "inicio": None, "fin": None, "error": None}
_cache: dict = {}
_lock = threading.Lock()


# ------------------------------------------------------------------ utilidades
def _d(s):
    return dt.date.fromisoformat(str(s)[:10]) if s and str(s)[:4] > "1990" else None


def _ej(fecha: str) -> int:
    return int(fecha[:4]) + (int(fecha[5:7]) >= 7)


def _suma_mes(ym: str, n: int) -> str:
    y, m = int(ym[:4]), int(ym[5:7]) - 1 + n
    return f"{y + m // 12}-{m % 12 + 1:02d}"


def _q(sql: str) -> list[dict]:
    from estados import erp
    r = erp.consultar(sql)
    return [dict(zip(r["columnas"], f)) for f in r["filas"]]


# ------------------------------------------------------------------ extracción (ERP + kardex → base.json)
SQL_APLIC = f"""
SELECT a.IdTrans_Origen op, a.IdTrans_Destino fac, a.IdProveedor prv, DATE_FORMAT(a.Fecha_O,'%Y-%m-%d') fp,
       DATE_FORMAT(f.Fecha,'%Y-%m-%d') ff, DATE_FORMAT(f.Fecha_Vence,'%Y-%m-%d') fv, DATE_FORMAT(f.Vto_Original,'%Y-%m-%d') fvo,
       a.TipoCbte_D t, f.IdMoneda mon, CONCAT(f.LetraCbte,' ',f.GrupoCbte,'-',f.NroCbte) nro, COALESCE(c.IdCondCpra,0) cond,
       LEFT(TRIM(COALESCE(c.Concepto,'')),60) con,
       ROUND(CASE WHEN f.IdMoneda=2 THEN a.Importe ELSE a.Importe/NULLIF(a.CotizacionM2,0) END,2) usd
FROM cbtes_aplica_val a JOIN ctacte_prov f ON f.idtransaccion=a.IdTrans_Destino AND f.NroRenglon=1
LEFT JOIN compras c ON c.idtransaccion=f.idtransaccion
WHERE a.IdStatus<>0 AND a.IdProveedor>0 AND a.TipoCbte='OP' AND f.IdStatus<>0 AND a.Fecha_O>='{DESDE_EXTRACCION}'"""

# Cada OP con su asiento, abierta por medio: qué se debitó a proveedores y con qué se pagó.
SQL_OPS = f"""
SELECT o.idtransaccion op, o.IdProveedor prv, DATE_FORMAT(o.Fecha,'%Y-%m-%d') f, CONCAT(o.GrupoCbte,'-',o.NroCbte) nro, a.Id ida,
  CASE WHEN p.CodCuenta LIKE '1.1.01.01.002%' THEN 'endosos' WHEN p.CodCuenta LIKE '1.1.01.01.001%' THEN 'caja'
       WHEN p.CodCuenta LIKE '1.1.01.02%' THEN 'bancos' WHEN p.CodCuenta LIKE '1.1.01%' THEN 'otras_disponibilidades'
       WHEN p.CodCuenta LIKE '2.1.01.01.004.005%' THEN 'cheques_propios' WHEN p.CodCuenta LIKE '2.1.01.02%' THEN 'retenciones'
       WHEN p.CodCuenta LIKE '2.1.01.01.001.003%' OR p.CodCuenta LIKE '2.1.01.01.001.006%' OR p.CodCuenta LIKE '2.1.01.01.004.002%' THEN 'prov_granos'
       WHEN p.CodCuenta LIKE '2.1.01.01%' THEN 'proveedores' ELSE 'otros' END k,
  ROUND(SUM(i.ImporteM2DB-i.ImporteM2CR),2) usd, ROUND(SUM(i.Debe-i.Haber),2) ars
FROM ctacte_prov o JOIN asientos a ON a.IdTransaccion=o.idtransaccion AND a.Tipo_Cbte='OP' AND a.IdStatus IN (2,4)
JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
WHERE o.NroRenglon=1 AND o.IdStatus<>0 AND o.TipoCbte='OP' AND o.Fecha>='{DESDE_EXTRACCION}'
GROUP BY o.idtransaccion, o.IdProveedor, o.Fecha, o.GrupoCbte, o.NroCbte, a.Id, k"""

SQL_ASIENTO_FAC = f"""
SELECT a.IdTransaccion fac, MIN(a.Id) ida FROM asientos a
JOIN (SELECT DISTINCT IdTrans_Destino id FROM cbtes_aplica_val WHERE TipoCbte='OP' AND IdStatus<>0 AND Fecha_O>='{DESDE_EXTRACCION}') x ON x.id=a.IdTransaccion
WHERE a.IdStatus IN (2,4) GROUP BY a.IdTransaccion"""

# NC por pronto pago o contado (descuento ganado) y ND por intereses o mora (punitorios), por proveedor y fecha.
SQL_NOTAS = """
WITH ci AS (SELECT IdTransaccion, MAX(UPPER(Descripcion)) d FROM comprasitems GROUP BY 1)
SELECT c.idtransaccion id, c.IdProveedor prv, c.TipoCbte t, DATE_FORMAT(c.Fecha,'%Y-%m-%d') f, ROUND(ABS(c.ImporteTotalM2),2) usd,
       LEFT(CONCAT(UPPER(TRIM(c.Concepto)),' | ',COALESCE(ci.d,'')),90) txt
FROM compras c LEFT JOIN ci ON ci.IdTransaccion=c.idtransaccion
WHERE c.IdStatus<>0 AND c.Fecha>='2021-07-01' AND c.ImporteTotalM2<>0 AND (
  (c.TipoCbte IN ('NC','LC') AND CONCAT(UPPER(c.Concepto),' ',COALESCE(ci.d,'')) REGEXP 'PRONTO PAGO|PAGO CONTADO|DESCUENTO CONTADO|DESC\\\\. CONTADO|^CONTADO'
     AND CONCAT(UPPER(c.Concepto),' ',COALESCE(ci.d,'')) NOT REGEXP 'PRESTAMO|PRÉSTAMO')
  OR (c.TipoCbte IN ('ND','LD') AND CONCAT(UPPER(c.Concepto),' ',COALESCE(ci.d,'')) REGEXP 'INTERES|MORA|PUNITORIO'
     AND CONCAT(UPPER(c.Concepto),' ',COALESCE(ci.d,'')) NOT REGEXP 'PESIFIC|PRESTAMO|PRÉSTAMO'))"""

SQL_COMPRAS = """
SELECT IdProveedor prv, YEAR(Fecha)+(MONTH(Fecha)>=7) ej, ROUND(SUM(ImporteTotalM2),2) usd FROM compras
WHERE IdStatus<>0 AND TipoCbte IN ('FC','LI') AND ImporteTotalM2>0 AND Fecha>='2021-07-01' GROUP BY 1,2"""


def _margenes(facs: set) -> dict:
    """Margen sobre costo de lo comprado en cada factura, cuando se vendió (kardex de la plataforma)."""
    import pandas as pd
    p = RAIZ / "datos" / "costo" / "libro.pkl"
    if not p.exists():
        return {"facturas": {}, "fuente": "sin kardex (datos/costo/libro.pkl)"}
    L = pd.read_pickle(p)
    try:
        A = pd.read_pickle(RAIZ / "datos" / "costo" / "raw" / "articulos.pkl").set_index("art")
        rub = L.art.map(A["rubro"]).fillna("(sin clasificar)")
    except Exception:  # noqa: BLE001
        rub = pd.Series("(sin clasificar)", index=L.index)
    L = L.assign(rubro=rub, m=L.fecha.dt.year * 12 + L.fecha.dt.month - 1)
    V = L[L.clase == "venta"]

    def acum(keycol):
        g = V.groupby([keycol, "m"])[["valor", "costo"]].sum().reset_index()
        out = {}
        for k, x in g.groupby(keycol):
            ms = list(x.m); cv = list(x.valor.cumsum()); cc = list(x.costo.cumsum())
            out[k] = (ms, cv, cc)
        return out
    AC, AR = acum("clave"), acum("rubro")

    def ventana(t, k, m0, n=12):
        x = t.get(k)
        if not x:
            return None
        ms, cv, cc = x
        i0 = bisect.bisect_left(ms, m0); i1 = bisect.bisect_right(ms, m0 + n - 1) - 1
        if i1 < i0:
            return None
        v = cv[i1] - (cv[i0 - 1] if i0 else 0); c = cc[i1] - (cc[i0 - 1] if i0 else 0)
        return (v - c) / c if c > 1 else None

    def todo(t, k):
        x = t.get(k)
        return (x[1][-1] - x[2][-1]) / x[2][-1] if x and x[2][-1] > 1 else None

    C = L[(L.clase == "compra") & (L.valor > 0) & L.idtr.isin(list(facs))]
    out = {}
    for idtr, g in C.groupby("idtr"):
        tot = sum_mk = cub = 0.0
        fuentes = collections.Counter(); rubros = collections.Counter()
        for r in g.itertuples(index=False):
            mk, fu = ventana(AC, r.clave, r.m), "artículo, 12 meses"
            if mk is None:
                mk, fu = todo(AC, r.clave), "artículo, toda la historia"
            if mk is None:
                mk, fu = ventana(AR, r.rubro, r.m), "rubro, 12 meses"
            tot += r.valor; rubros[r.rubro] += r.valor
            if mk is not None:
                mk = max(min(mk, 1.5), -0.6)          # topes contra errores de carga del kardex
                sum_mk += r.valor * mk; cub += r.valor; fuentes[fu] += r.valor
        if cub > 0:
            out[str(int(idtr))] = {"mk": round(sum_mk / cub, 4), "cub": round(cub / tot, 3), "rubro": rubros.most_common(1)[0][0],
                                   "fuente": fuentes.most_common(1)[0][0]}
    return {"facturas": out, "fuente": f"kardex de la plataforma (datos/costo/libro.pkl, hasta {L.fecha.max().date()})"}


def extraer(log=print) -> dict:
    """Lee la réplica de Clarion y el kardex y deja datos/pagos_proveedores/base.json."""
    t0 = time.time()
    DIR.mkdir(parents=True, exist_ok=True)
    log("aplicaciones de órdenes de pago…")
    ap = _q(SQL_APLIC)
    log(f"  {len(ap)} aplicaciones; órdenes de pago y sus medios…")
    ops = _q(SQL_OPS)
    log(f"  {len(ops)} renglones de OP; asientos de las facturas…")
    afac = {str(r["fac"]): int(r["ida"]) for r in _q(SQL_ASIENTO_FAC)}
    log("  notas de pronto pago e intereses…")
    notas = _q(SQL_NOTAS)
    log("  compras por proveedor y bonificaciones…")
    compras = _q(SQL_COMPRAS)
    from estados import erp, bonif
    bon = bonif.leer(erp.consultar)
    prvs = sorted({int(r["prv"]) for r in ap} | {int(r["prv"]) for r in ops})
    nom = {}
    for i in range(0, len(prvs), 800):
        lote = ",".join(str(x) for x in prvs[i:i + 800])
        for r in _q(f"SELECT IdProveedor prv, TRIM(Descripcion) n FROM proveedores WHERE IdProveedor IN ({lote})"):
            nom[str(int(r["prv"]))] = r["n"]
    log("  margen de lo comprado (kardex)…")
    mg = _margenes({int(r["fac"]) for r in ap})
    cols = ["op", "fac", "prv", "fp", "ff", "fv", "fvo", "t", "mon", "nro", "cond", "con", "usd"]
    base = {"generado": dt.datetime.now().isoformat(timespec="seconds"), "desde": DESDE_EXTRACCION,
            "aplic_cols": cols, "aplic": [[r[c] for c in cols] for r in ap],
            "ops": [[int(r["op"]), int(r["prv"]), r["f"], r["nro"], int(r["ida"]), r["k"], float(r["usd"] or 0), float(r["ars"] or 0)] for r in ops],
            "asiento_factura": afac, "notas": notas, "compras": compras, "bonif": bon, "nombres": nom, "margenes": mg,
            "segundos": round(time.time() - t0)}
    tmp = BASE.with_suffix(".tmp")
    tmp.write_text(json.dumps(base, ensure_ascii=False, default=str), encoding="utf-8")
    tmp.replace(BASE)
    _cache.clear()
    log(f"listo en {base['segundos']} s: {len(ap)} aplicaciones, {len(mg['facturas'])} facturas con margen")
    return {"aplicaciones": len(ap), "ops": len(ops), "segundos": base["segundos"]}


def actualizar_en_segundo_plano() -> dict:
    if _estado["corriendo"]:
        return dict(_estado)

    def tarea():
        _estado.update(corriendo=True, inicio=dt.datetime.now().isoformat(timespec="seconds"), error=None)
        try:
            extraer(log=lambda t: _estado.update(paso=t))
            _estado["fin"] = dt.datetime.now().isoformat(timespec="seconds")
        except Exception as e:  # noqa: BLE001
            traceback.print_exc(); _estado["error"] = f"{type(e).__name__}: {e}"
        finally:
            _estado.update(corriendo=False, paso="")
    threading.Thread(target=tarea, daemon=True, name="pagos-proveedores").start()
    return dict(_estado)


def _base() -> dict:
    if not BASE.exists():
        raise RuntimeError("Todavía no se extrajeron los pagos: tocá «Actualizar desde el ERP» (o python -m tesoreria.pago_proveedores --extraer).")
    k = ("B", BASE.stat().st_mtime)
    if k not in _cache:
        with _lock:
            if k not in _cache:
                _cache.clear()
                _cache[k] = json.loads(BASE.read_text(encoding="utf-8"))
    return _cache[k]


# ------------------------------------------------------------------ supuestos y tasas
def _tasas_plan():
    from financiamiento import medir
    try:
        T = medir.tasas_por_plan()
    except Exception:  # noqa: BLE001 — sin precios.json: las tasas ya medidas del json
        d = json.loads((RAIZ / "financiamiento" / "datos" / "costo_financiamiento.json").read_text(encoding="utf-8"))
        T = {}
        for k, v in d.get("tasas_plan", {}).items():
            g, c = k.split("|")
            T[(g, int(c) if c.isdigit() else c)] = v
    return T, medir


def _tasa_bancos() -> tuple[float, str]:
    """Tasa de los préstamos bancarios con costo (sin los de tasa 0 de Corteva, Atanor e Inzira), cartera vigente."""
    try:
        d = json.loads((RAIZ / "financiamiento" / "datos" / "costo_financiamiento.json").read_text(encoding="utf-8"))
        c = d["cartera_hoy"]; P = [p for p in c["prestamos"] if (p.get("tasa") or 0) > 0]
        s = sum(p["saldo"] for p in P)
        if s > 0:
            return sum(p["saldo"] * p["tasa"] for p in P) / s, f"préstamos bancarios con costo, cartera de {c['mes']} (financiamiento/medir.py)"
    except Exception:  # noqa: BLE001
        pass
    return 0.059, "referencia: préstamos con costo cerca de 5,9 %"


def _tasa_caja() -> tuple[float, str]:
    try:
        from tesoreria.posicion_optima import PARAM
        return float(PARAM["usd_invertido_tasa"]), "colocación de la caja en dólares (FCI de T-bills u ON cortas), tesoreria/posicion_optima.py"
    except Exception:  # noqa: BLE001
        return 0.035, "colocación de la caja en dólares, referencia de la posición financiera"


def supuestos(over: dict | None = None) -> dict:
    """Supuestos con su valor, de dónde salen y si los tocó alguien. over: cambios para simular (no se guardan)."""
    tc, ftc = _tasa_caja()
    tb, ftb = _tasa_bancos()
    S = {
        "tasa_caja": {"v": tc, "n": "Rendimiento de la caja (anticipar o atrasar un pago)", "u": "p", "fuente": ftc},
        "tasa_alternativa": {"v": tb, "n": "Tasa alternativa al plan del proveedor (bancos)", "u": "p", "fuente": ftb},
        "rebate_cobranza": {"v": None, "n": "Rebate de Corteva condicionado al pago en término", "u": "p",
                            "fuente": "calibrado: asistencia de cobranza + billetera de EJ25 ÷ lo pagado en término a Corteva en EJ25"},
        "planes_condicionados": {"v": 0.0, "n": "Parte de los planes comerciales de Corteva condicionada al pago en término", "u": "p",
                                 "fuente": "supuesto: sin contratos no se sabe; 0 % = sólo cobranza y billetera"},
        "rebate_otros": {"v": 0.0, "n": "Rebate condicionado al pago en término de los demás proveedores", "u": "p",
                         "fuente": "supuesto: no hay bonificaciones por pago en término fuera de Corteva en 4.1.06.01"},
        "banda": {"v": 0.0025, "n": "Banda de «neutro» (± del importe pagado)", "u": "p", "fuente": "pedido del dueño: ±0,25 % del monto"},
        "tolerancia_dias": {"v": 5, "n": "Días de tolerancia para «en término»", "u": "d", "fuente": "tesoreria/historia_pagos.py: tarde = más de 5 días"},
        "tope_dias": {"v": 365, "n": "Tope de días para el rendimiento de la caja", "u": "d",
                      "fuente": "supuesto: facturas de años anteriores pagadas tarde (canjes, saldos viejos) no se cuentan como un año y medio de caja"},
    }
    guard = {}
    try:
        guard = json.loads(SUP.read_text(encoding="utf-8")) if SUP.exists() else {}
    except Exception:  # noqa: BLE001
        guard = {}
    for src, marca in ((guard, "guardado"), (over or {}, "simulado")):
        for k, v in (src or {}).items():
            if k in S and v is not None and v != "":
                try:
                    S[k]["v"] = float(v); S[k]["editado"] = marca
                except (TypeError, ValueError):
                    pass
    return S


def guardar_supuestos(cambios: dict) -> dict:
    DIR.mkdir(parents=True, exist_ok=True)
    g = json.loads(SUP.read_text(encoding="utf-8")) if SUP.exists() else {}
    for k, v in (cambios or {}).items():
        if v is None or v == "":
            g.pop(k, None)
        else:
            g[k] = float(v)
    SUP.write_text(json.dumps(g, ensure_ascii=False, indent=1), encoding="utf-8")
    _cache.pop("filasd", None)
    return supuestos()


# ------------------------------------------------------------------ cálculo renglón por renglón
def _filas(S: dict) -> tuple[list[dict], dict]:
    """Todas las aplicaciones con su efecto financiero y económico (cacheado por supuestos y base)."""
    B = _base()
    clave = ("filas", BASE.stat().st_mtime, json.dumps({k: v["v"] for k, v in S.items()}, sort_keys=True))
    FC = _cache.setdefault("filasd", {})
    if clave in FC:
        S["rebate_cobranza"]["v"] = FC[clave][1]["rebate_tasa"]
        return FC[clave]
    T, medir = _tasas_plan()
    rc, rb, tol, banda = S["tasa_caja"]["v"], S["tasa_alternativa"]["v"], int(S["tolerancia_dias"]["v"]), S["banda"]["v"]
    tope = int(S["tope_dias"]["v"])
    cols = B["aplic_cols"]
    filas = []
    for x in B["aplic"]:
        r = dict(zip(cols, x))
        A = float(r["usd"] or 0)
        if A <= 0.5 or not r["fp"]:
            continue
        fp, ff = _d(r["fp"]), _d(r["ff"]) or _d(r["fp"])
        fv = _d(r["fv"]) or ff
        prv, cond = int(r["prv"]), int(r["cond"] or 0)
        grp = "corteva" if prv in CORTEVA else "resto"
        if r["t"] in ("FC", "LI", "ND"):
            tp, ftp = medir.tasa_plan(T, grp, cond if cond else 2)
        else:
            tp, ftp = 0.0, "sin plan (anticipo o comprobante interno)"
        d = (fv - fp).days                       # > 0: antes del vencimiento; < 0: después
        plazo = max(0, min((fv - ff).days, 400))
        est = "anticipado" if d > tol else "tarde" if d < -tol else "en término"
        f = {"op": int(r["op"]), "fac": int(r["fac"]), "prv": prv, "grp": grp, "fp": r["fp"], "ff": r["ff"], "fv": fv.isoformat(), "fvo": r["fvo"],
             "t": r["t"], "nro": r["nro"], "cond": cond, "con": r["con"], "usd": A, "d": d, "plazo": plazo, "estado": est,
             "tp": tp, "ftp": ftp, "ej": _ej(r["fp"]), "ej_fac": _ej(r["ff"] or r["fp"]), "antes_factura": fp < ff}
        f["dc"] = max(-tope, min(d, tope))
        f["costo_anticipo"] = -A * rc * min(d, tope) / 365 if d > 0 else 0.0
        f["ahorro_atraso"] = A * rc * min(-d, tope) / 365 if d < 0 else 0.0
        f["precancelacion"] = A * tp * min(d, plazo) / 365 if (d > 0 and cond in PRECANCELABLES) else 0.0
        f["plan"] = A * (rb - tp) * plazo / 365
        f["interes_plan"] = A * tp * plazo / 365
        f["pronto_pago"] = f["punitorios"] = f["rebate_perdido"] = f["rebate_ganado"] = 0.0
        filas.append(f)
    # rebate condicionado de Corteva: calibración con EJ25
    bon = collections.defaultdict(float)
    for ej, prv, nomb, k, usd, ars, n in B["bonif"]:
        if prv and k != DEVENGAMIENTO:
            bon[(int(prv), int(ej), k)] += float(usd)
    rho = S["rebate_cobranza"]["v"]
    calib = {}
    if rho is None:
        cond_ej25 = sum(v for (p, e, k), v in bon.items() if p in CORTEVA and e == 2025 and k in COND_REBATE)
        plan_ej25 = sum(v for (p, e, k), v in bon.items() if p in CORTEVA and e == 2025 and k == PLANES_COMERCIALES)
        en_t = sum(f["usd"] for f in filas if f["grp"] == "corteva" and f["ej"] == 2025 and f["estado"] != "tarde")
        num = cond_ej25 + S["planes_condicionados"]["v"] * plan_ej25
        rho = num / en_t if en_t else 0.0
        calib = {"rebate_condicionado_ej25": cond_ej25, "planes_comerciales_ej25": plan_ej25, "pagado_en_termino_ej25": en_t}
        S["rebate_cobranza"]["v"] = rho
    else:
        calib = {"manual": True}
    ro = S["rebate_otros"]["v"]
    for f in filas:
        rr = rho if f["grp"] == "corteva" else ro
        if f["estado"] == "tarde":
            f["rebate_perdido"] = -f["usd"] * rr
        else:
            f["rebate_ganado"] = f["usd"] * rr
    # pronto pago y punitorios medidos: repartidos por proveedor y ejercicio
    por = collections.defaultdict(list)
    for f in filas:
        por[(f["prv"], f["ej"])].append(f)
    notas_det = collections.defaultdict(lambda: {"pronto": 0.0, "interes": 0.0, "n": 0})
    for n in B["notas"]:
        e = _ej(n["f"]); tipo = "pronto" if n["t"] in ("NC", "LC") else "interes"
        notas_det[(int(n["prv"]), e)][tipo] += float(n["usd"] or 0); notas_det[(int(n["prv"]), e)]["n"] += 1
    sin_destino = {"pronto": 0.0, "interes": 0.0}
    for k, v in notas_det.items():
        L = por.get(k, [])
        for tipo, campo, sel, peso in (("pronto", "pronto_pago", lambda f: f["d"] > tol, lambda f: f["usd"]),
                                       ("interes", "punitorios", lambda f: f["d"] < -tol, lambda f: f["usd"] * -f["dc"])):
            m = v[tipo]
            if not m:
                continue
            Ls = [f for f in L if sel(f)] or L
            w = sum(peso(f) for f in Ls) or sum(f["usd"] for f in Ls)
            if not Ls or not w:
                sin_destino[tipo] += m; continue
            for f in Ls:
                f[campo] += (m if tipo == "pronto" else -m) * ((peso(f) or f["usd"]) / w)
    # efecto económico de lo comprado
    comp = {(int(r["prv"]), int(r["ej"])): float(r["usd"] or 0) for r in B["compras"]}
    tot_bon = collections.defaultdict(float)
    for (p, e, k), v in bon.items():
        tot_bon[(p, e)] += v
    MG = B["margenes"]["facturas"]
    for f in filas:
        e = min(f["ej_fac"], 2026)
        c = comp.get((f["prv"], e)) or 0
        f["tasa_rebate"] = tot_bon.get((f["prv"], e), 0.0) / c if c > 1000 else 0.0
        f["rebates"] = f["usd"] * f["tasa_rebate"]
        m = MG.get(str(f["fac"]))
        f["mk"] = m["mk"] if m else None
        f["rubro"] = m["rubro"] if m else None
        f["margen"] = f["usd"] * m["mk"] if m else None      # lo pagado es el costo: venta − costo = costo × margen sobre costo
        f["valor_compra"] = (f["margen"] + f["rebates"]) if m else None
        f["momento"] = f["costo_anticipo"] + f["ahorro_atraso"] + f["precancelacion"] + f["pronto_pago"] + f["punitorios"] + f["rebate_perdido"]
        f["valor_decision"] = f["momento"] + f["plan"]
    meta = {"rebate_tasa": rho, "calibracion": calib, "sin_destino": sin_destino, "tasas": {"caja": rc, "alternativa": rb},
            "tolerancia": tol, "banda": banda}
    FC[clave] = (filas, meta)
    while len(FC) > 4:
        FC.pop(next(iter(FC)))
    return filas, meta


# ------------------------------------------------------------------ agregados, frases y niveles
COMP = [("costo_anticipo", "Costo de pagar antes del vencimiento"), ("pronto_pago", "Descuentos por pronto pago"),
        ("precancelacion", "Precancelación de planes"), ("ahorro_atraso", "Rendimiento de la caja por pagar tarde"),
        ("punitorios", "Intereses punitorios"), ("rebate_perdido", "Rebates perdidos por pagar tarde"),
        ("plan_pos", "Planes más baratos que los bancos"), ("plan_neg", "Planes más caros que los bancos")]


def _nombre_plan(cond: int, grp: str) -> str:
    from financiamiento.medir import COND_NOMBRE
    n = COND_NOMBRE.get(cond, f"Condición {cond}" if cond else "Sin plan (anticipo o interno)")
    return n


def _agg(L: list[dict]) -> dict:
    A = sum(f["usd"] for f in L)
    o = {"usd": A, "n": len(L)}
    for k in ("costo_anticipo", "ahorro_atraso", "precancelacion", "pronto_pago", "punitorios", "rebate_perdido", "rebate_ganado", "plan",
              "interes_plan", "momento", "valor_decision", "rebates"):
        o[k] = sum(f[k] for f in L)
    o["plan_pos"] = sum(f["plan"] for f in L if f["plan"] > 0)
    o["plan_neg"] = sum(f["plan"] for f in L if f["plan"] < 0)
    con_m = [f for f in L if f["margen"] is not None]
    o["usd_con_margen"] = sum(f["usd"] for f in con_m)
    o["margen"] = sum(f["margen"] for f in con_m)
    o["valor_compra"] = sum(f["valor_compra"] for f in con_m)
    o["rebates_con_margen"] = sum(f["rebates"] for f in con_m)
    for e in ("anticipado", "en término", "tarde"):
        s = [f for f in L if f["estado"] == e]
        u = sum(f["usd"] for f in s)
        o[e] = {"usd": u, "pct": u / A if A else 0, "dias": (sum(f["usd"] * abs(f["dc"]) for f in s) / u) if u else 0}
    o["dias_vs_vto"] = sum(f["usd"] * -f["dc"] for f in L) / A if A else 0      # + tarde, − antes
    o["plazo"] = sum(f["usd"] * f["plazo"] for f in L) / A if A else 0
    o["tasa_plan"] = sum(f["usd"] * f["tp"] * f["plazo"] for f in L) / sum(f["usd"] * f["plazo"] for f in L) if sum(f["usd"] * f["plazo"] for f in L) else 0
    o["pct_valor"] = o["valor_decision"] / A if A else 0
    pm = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])          # usd, usd·plazo, usd·tasa·plazo, valor del plan
    for f in L:
        x = pm[_nombre_plan(f["cond"], f["grp"])]
        x[0] += f["usd"]; x[1] += f["usd"] * f["plazo"]; x[2] += f["usd"] * f["tp"] * f["plazo"]; x[3] += f["plan"]
    o["por_plan"] = {k: {"usd": v[0], "plazo": v[1] / v[0] if v[0] else 0, "tasa": v[2] / v[1] if v[1] else 0, "valor": v[3]} for k, v in pm.items()}
    o["plan_principal"] = max(pm, key=lambda k: pm[k][1]) if pm else None
    return o


def _clase(v: float, A: float, banda: float) -> str:
    return "rinde" if v > banda * A else "resta" if v < -banda * A else "neutro"


def _pct(x, d=1):
    return f"{x * 100:,.{d}f} %".replace(",", "X").replace(".", ",").replace("X", ".")


def _usd(x):
    a = abs(x)
    s = f"{a / 1e6:,.2f} M" if a >= 1e6 else f"{a / 1e3:,.1f} mil" if a >= 1e3 else f"{a:,.0f}"
    s = s.replace(",", "X").replace(".", ",").replace("X", ".")
    return ("−" if x < 0 else "") + "USD " + s


def _frase(g: dict, S: dict, planes: list[str]) -> str:
    """Por qué rinde, es neutro o resta: el componente que manda, con sus cifras."""
    rc, rb = S["tasa_caja"]["v"], S["tasa_alternativa"]["v"]
    A = g["usd"]; d = g["dias_vs_vto"]
    partes = []
    cand = [("costo_anticipo", g["costo_anticipo"]), ("ahorro_atraso", g["ahorro_atraso"]), ("precancelacion", g["precancelacion"]),
            ("pronto_pago", g["pronto_pago"]), ("punitorios", g["punitorios"]), ("rebate_perdido", g["rebate_perdido"]), ("plan", g["plan"])]
    cand = sorted([c for c in cand if abs(c[1]) >= 1], key=lambda c: -abs(c[1]))
    cand = [c for i, c in enumerate(cand) if i == 0 or abs(c[1]) >= 0.25 * abs(cand[0][1])]     # el segundo, sólo si pesa
    pl = (g.get("plan_principal") or (planes[0] if planes else "el plan"))
    for k, v in cand[:2]:
        if k == "costo_anticipo":
            partes.append(f"se pagó {g['anticipado']['dias']:.0f} días antes del vencimiento{' sin descuento' if g['pronto_pago'] < 1 and g['precancelacion'] < 1 else ''}"
                          f"{' (el ' + _pct(g['anticipado']['pct'], 0) + ' del monto)' if g['anticipado']['pct'] < 0.95 else ''}: "
                          f"la caja dejó de rendir {_usd(-v)} al {_pct(rc)}")
        elif k == "ahorro_atraso":
            partes.append(f"se pagó {g['tarde']['dias']:.0f} días después del vencimiento{' sin punitorios' if g['punitorios'] > -1 else ''}"
                          f"{' (el ' + _pct(g['tarde']['pct'], 0) + ' del monto)' if g['tarde']['pct'] < 0.95 else ''}: la caja rindió {_usd(v)} al {_pct(rc)}")
        elif k == "precancelacion":
            partes.append(f"se precanceló {pl}: ganó la tasa del plan por los días anticipados ({_usd(v)})")
        elif k == "pronto_pago":
            partes.append(f"el proveedor dio descuento por pronto pago ({_usd(v)})")
        elif k == "punitorios":
            partes.append(f"el proveedor cobró intereses por mora ({_usd(v)})")
        elif k == "rebate_perdido":
            partes.append(f"se pagó {_usd(g['tarde']['usd'])} con {g['tarde']['dias']:.0f} días de atraso y se perdió el rebate de cobranza de Corteva ({_usd(v)})")
        elif k == "plan":
            pp = g.get("por_plan") or {}
            nm = (min if v < 0 else max)(pp, key=lambda z: pp[z]["valor"]) if pp else pl
            x = pp.get(nm) or {"tasa": g["tasa_plan"], "plazo": g["plazo"], "valor": v}
            if v < 0:
                partes.append(f"se usó {nm} al {_pct(x['tasa'])} habiendo bancos al {_pct(rb)}: {_usd(x['valor'])} por {x['plazo']:.0f} días")
            else:
                partes.append(f"{nm} financió {x['plazo']:.0f} días al {_pct(x['tasa'])} contra {_pct(rb)} de los bancos: {_usd(x['valor'])}")
    if not partes:
        return "se pagó al vencimiento y sin plazo financiado: no movió la aguja"
    s = "; ".join(partes)
    return s[0].upper() + s[1:]


def _periodo(desde: str | None, hasta: str | None, B: dict) -> tuple[str, str]:
    ult = max(x[3] for x in B["aplic"] if x[3])[:7]
    h = hasta if hasta and len(hasta) == 7 else ult
    h = min(h, ult)
    d = desde if desde and len(desde) == 7 else _suma_mes(h, -11)
    return max(d, B["desde"][:7]), h


def _en(L, desde, hasta, prov=None):
    return [f for f in L if desde <= f["fp"][:7] <= hasta and (prov is None or f["prv"] == prov)]


def _pagos(L: list[dict], S: dict, B: dict, banda: float) -> list[dict]:
    """Agrupa por orden de pago (o por OP dentro de un plan)."""
    g = collections.defaultdict(list)
    for f in L:
        g[f["op"]].append(f)
    ops_f = {}
    for op, prv, f, nro, ida, k, usd, ars in B["ops"]:
        ops_f.setdefault(op, {"f": f, "nro": nro, "ida": ida})
    out = []
    for op, xs in g.items():
        a = _agg(xs)
        planes = sorted({_nombre_plan(x["cond"], x["grp"]) for x in xs})
        o = ops_f.get(op, {})
        out.append({"op": op, "nro": o.get("nro"), "ida": o.get("ida"), "fecha": xs[0]["fp"], "prv": xs[0]["prv"],
                    "proveedor": B["nombres"].get(str(xs[0]["prv"]), f"Proveedor {xs[0]['prv']}"), "planes": planes, "facturas": len({x["fac"] for x in xs}),
                    "usd": a["usd"], "dias_vs_vto": a["dias_vs_vto"], "plazo": a["plazo"], "tasa_plan": a["tasa_plan"],
                    "momento": a["momento"], "plan": a["plan"], "valor_decision": a["valor_decision"], "rebate_perdido": a["rebate_perdido"],
                    "costo_anticipo": a["costo_anticipo"], "ahorro_atraso": a["ahorro_atraso"], "pronto_pago": a["pronto_pago"], "punitorios": a["punitorios"],
                    "precancelacion": a["precancelacion"], "margen": a["margen"], "rebates": a["rebates"], "valor_compra": a["valor_compra"],
                    "estado": max(("anticipado", "en término", "tarde"), key=lambda e: a[e]["usd"]),
                    "clase": _clase(a["valor_decision"], a["usd"], banda), "por_que": _frase(a, S, planes)})
    return out


def _conciliacion(B: dict, L: list[dict], desde: str, hasta: str) -> dict:
    """Lo pagado (aplicaciones) contra el flujo directo de tesorería (PRO + CPR), por los medios de cada OP.
    El flujo directo reparte cada salida de caja entre todas las otras cuentas del asiento en proporción a su importe: en una OP
    con retenciones, una parte de lo que salió del banco queda en Impuestos (FIS); en una OP a una cuenta de granos, en
    productores (GP). Se rehace ese reparto OP por OP para llegar a la familia PRO."""
    med = collections.defaultdict(float)
    por_op = collections.defaultdict(lambda: collections.defaultdict(float))
    for op, prv, f, nro, ida, k, usd, ars in B["ops"]:
        if desde <= f[:7] <= hasta:
            med[k] += usd; por_op[op][k] += usd
    rep = collections.defaultdict(float)
    for m in por_op.values():
        caja = -(m["endosos"] + m["bancos"] + m["caja"] + m["otras_disponibilidades"])
        W = sum(abs(m[k]) for k in ("proveedores", "prov_granos", "retenciones", "cheques_propios", "otros"))
        if W > 0:
            for k in ("proveedores", "prov_granos", "retenciones", "cheques_propios", "otros"):
                rep[k] += caja * abs(m[k]) / W
    ap = sum(f["usd"] for f in L)
    deb = med["proveedores"] + med["prov_granos"]
    caja_op = -(med["endosos"] + med["bancos"] + med["caja"] + med["otras_disponibilidades"])
    out = {"aplicado": ap, "op_debito": deb, "sin_aplicar": deb - ap, "op_granos": med["prov_granos"], "caja_op": caja_op,
           "medios": {"endosos": -med["endosos"], "bancos": -med["bancos"], "caja": -med["caja"], "cheques_propios": -med["cheques_propios"],
                      "retenciones": -med["retenciones"]},
           "cheques_propios_emitidos": -med["cheques_propios"], "retenciones": -med["retenciones"], "reparto": dict(rep)}
    try:
        from tesoreria import directo as D
        h1 = _suma_mes(hasta, 1) + "-01"
        r = D.q("SELECT fam, SUM(CASE WHEN usd<0 THEN -usd ELSE 0 END), SUM(CASE WHEN usd>0 THEN usd ELSE 0 END) FROM directo_real3 "
                "WHERE fam IN ('PRO','CPR') AND fecha>=? AND fecha<? GROUP BY fam", (desde + "-01", h1))
        dd = {fam: {"salidas": s_ or 0, "entradas": e_ or 0} for fam, s_, e_ in r}
        rg = D.q("SELECT MIN(fecha), MAX(fecha) FROM directo_real3", uno=True)
        pro, cpr = dd.get("PRO", {"salidas": 0, "entradas": 0}), dd.get("CPR", {"salidas": 0, "entradas": 0})
        out["directo"] = {"pro_salidas": pro["salidas"], "pro_entradas": pro["entradas"], "cpr_salidas": cpr["salidas"], "cpr_entradas": cpr["entradas"],
                          "salidas": pro["salidas"] + cpr["salidas"], "neto": pro["salidas"] + cpr["salidas"] - pro["entradas"] - cpr["entradas"],
                          "rango": list(rg)}
        sin_op = pro["salidas"] - rep["proveedores"]
        otros_op = caja_op - rep["proveedores"] - rep["prov_granos"] - rep["retenciones"]
        out["sin_op"] = sin_op
        out["diferencia"] = out["directo"]["salidas"] - ap
        out["lineas"] = [
            ["Pagado a facturas (base de esta herramienta)", ap, "aplicaciones de órdenes de pago a facturas, liquidaciones y notas de débito"],
            ["+ Órdenes de pago sin aplicar y diferencias de cambio", deb - ap, "anticipos y pagos a cuenta todavía sin factura; en facturas en pesos, la diferencia de cambio"],
            ["= Débito de las órdenes de pago a proveedores", deb, f"asientos de las OP del período (incluye {_usd(med['prov_granos'])} a cuentas de granos)"],
            ["− Retenciones practicadas", -out["retenciones"], "no salen de la caja: van a Impuestos (Ganancias, IIBB, IVA)"],
            ["− Cheques propios emitidos", -out["cheques_propios_emitidos"], "salen el día que se debitan: el flujo directo los cuenta aparte (CPR)"],
            ["= Salió de la caja el día de la OP", caja_op, f"cheques de terceros endosados {_usd(-med['endosos'])}, bancos {_usd(-med['bancos'])}, caja {_usd(-med['caja'])}"],
            ["− Parte que el flujo directo lleva a Impuestos", -rep["retenciones"], "el flujo reparte cada salida de caja entre todas las cuentas del asiento: en una OP con retenciones, una parte queda en FIS"],
            ["− Parte que el flujo directo lleva a productores de granos", -rep["prov_granos"], "OP a cuentas de granos (2.1.01.01.001.003 y .006, 2.1.01.01.004.002): familia GP"],
            ["± Otros renglones de las OP", -otros_op, "redondeos y cuentas no habituales"],
            ["= Órdenes de pago en la familia Proveedores del flujo (rehecho)", rep["proveedores"], "reparto proporcional rehecho OP por OP"],
            ["+ Pagos a proveedores sin orden de pago", sin_op, "fondos fijos, débitos directos y reversos que el flujo cuenta en Proveedores (diferencia sin explicar uno por uno)"],
            ["= Flujo directo: Proveedores (PRO, salidas)", pro["salidas"], f"tesoreria/directo.py, directo_real3 {desde} a {hasta}"],
            ["+ Cheques propios debitados (CPR)", cpr["salidas"], "del flujo directo"],
            ["= Flujo directo de tesorería: proveedores (PRO + CPR)", out["directo"]["salidas"],
             f"neto de entradas (devoluciones y reversos) {_usd(out['directo']['neto'])}"],
        ]
    except Exception as e:  # noqa: BLE001
        out["aviso"] = f"No se pudo leer el flujo directo: {e}"
    return out


def calcular(desde: str | None = None, hasta: str | None = None, prov: int | None = None, plan: int | None = None,
             op: int | None = None, over: dict | None = None) -> dict:
    B = _base()
    S = supuestos(over)
    filas, meta = _filas(S)
    desde, hasta = _periodo(desde, hasta, B)
    banda = S["banda"]["v"]
    L = _en(filas, desde, hasta, prov)
    if plan is not None and prov is None and op is None:      # resumen de un solo plan (drill plan → proveedores)
        L = [f for f in L if f["cond"] == plan]
    nom = lambda p: B["nombres"].get(str(p), f"Proveedor {p}")
    base = {"desde": desde, "hasta": hasta, "generado": B["generado"], "supuestos": S, "meta": meta,
            "tasas": {"caja": S["tasa_caja"]["v"], "alternativa": S["tasa_alternativa"]["v"], "rebate_cobranza": meta["rebate_tasa"]},
            "estado_extraccion": dict(_estado)}
    if op is not None:                       # nivel 4: las facturas de una OP, con su asiento
        xs = [f for f in filas if f["op"] == op and (plan is None or f["cond"] == plan)]
        ops = [o for o in B["ops"] if o[0] == op]
        med = collections.defaultdict(float)
        for o in ops:
            med[o[5]] += o[6]
        fac = [{**{k: f[k] for k in ("fac", "nro", "t", "ff", "fv", "fvo", "fp", "d", "plazo", "estado", "usd", "tp", "ftp", "costo_anticipo", "ahorro_atraso",
                                       "precancelacion", "pronto_pago", "punitorios", "rebate_perdido", "plan", "valor_decision", "margen", "mk", "rubro",
                                       "rebates", "tasa_rebate", "valor_compra", "con", "cond")},
                "plan_n": _nombre_plan(f["cond"], f["grp"]), "ida": B["asiento_factura"].get(str(f["fac"])),
                "clase": _clase(f["valor_decision"], f["usd"], banda)} for f in xs]
        a = _agg(xs) if xs else None
        return {**base, "nivel": "op", "op": op, "prv": xs[0]["prv"] if xs else None, "proveedor": nom(xs[0]["prv"]) if xs else None,
                "asiento_op": ops[0][4] if ops else None, "nro": ops[0][3] if ops else None, "fecha": ops[0][2] if ops else None,
                "medios": {k: v for k, v in med.items()}, "facturas": sorted(fac, key=lambda z: -z["usd"]), "total": a,
                "por_que": _frase(a, S, sorted({x["plan_n"] for x in fac})) if a else ""}
    if prov is not None:                     # nivel 2 y 3: planes del proveedor y sus pagos
        Lp = [f for f in L if plan is None or f["cond"] == plan]
        planes = collections.defaultdict(list)
        for f in L:
            planes[f["cond"]].append(f)
        pl = []
        for c, xs in planes.items():
            a = _agg(xs); n = _nombre_plan(c, xs[0]["grp"])
            pl.append({"cond": c, "plan_n": n, **{k: a[k] for k in ("usd", "n", "valor_decision", "momento", "plan", "rebate_perdido", "dias_vs_vto", "plazo",
                                                                 "tasa_plan", "margen", "rebates", "valor_compra", "usd_con_margen")},
                       "clase": _clase(a["valor_decision"], a["usd"], banda), "por_que": _frase(a, S, [n])})
        pagos = _pagos(Lp, S, B, banda)
        a = _agg(L) if L else None
        from tesoreria import historia_pagos as HP
        try:
            hist = HP.leer().get(str(prov))
        except Exception:  # noqa: BLE001
            hist = None
        return {**base, "nivel": "proveedor", "prv": prov, "proveedor": nom(prov), "plan": plan, "total": a,
                "planes": sorted(pl, key=lambda z: -z["usd"]), "pagos": sorted(pagos, key=lambda z: z["valor_decision"]),
                "historia": hist, "por_que": _frase(a, S, []) if a else ""}
    # nivel 1: resumen del período
    if not L:
        return {**base, "nivel": "resumen", "plan": plan, "total": None, "aviso": "Sin pagos en el período."}
    tot = _agg(L)
    tot["clases"] = {}
    pagos = _pagos(L, S, B, banda)
    for c in ("rinde", "neutro", "resta"):
        s = [p for p in pagos if p["clase"] == c]
        tot["clases"][c] = {"n": len(s), "usd": sum(p["usd"] for p in s), "valor": sum(p["valor_decision"] for p in s)}
    # por proveedor
    pp = collections.defaultdict(list)
    for f in L:
        pp[f["prv"]].append(f)
    provs = []
    for p, xs in pp.items():
        a = _agg(xs)
        provs.append({"prv": p, "proveedor": nom(p), "grupo": "Corteva" if p in CORTEVA else "", **{k: a[k] for k in (
            "usd", "n", "valor_decision", "momento", "plan", "plan_pos", "plan_neg", "rebate_perdido", "costo_anticipo", "ahorro_atraso", "pronto_pago",
            "punitorios", "precancelacion", "dias_vs_vto", "plazo", "tasa_plan", "margen", "rebates", "valor_compra", "usd_con_margen", "pct_valor")},
            "pct_tarde": a["tarde"]["pct"], "pct_anticipado": a["anticipado"]["pct"], "clase": _clase(a["valor_decision"], a["usd"], banda),
            "por_que": _frase(a, S, sorted({_nombre_plan(x["cond"], x["grp"]) for x in xs}))})
    provs.sort(key=lambda z: -z["usd"])
    # por plan (grupo Corteva / resto)
    pg = collections.defaultdict(list)
    for f in L:
        pg[(f["grp"], f["cond"])].append(f)
    planes = []
    for (g, c), xs in pg.items():
        a = _agg(xs)
        planes.append({"grupo": "Corteva" if g == "corteva" else "Resto", "cond": c, "plan_n": _nombre_plan(c, g), "tasa_fuente": xs[0]["ftp"], **{k: a[k] for k in (
            "usd", "n", "valor_decision", "momento", "plan", "rebate_perdido", "dias_vs_vto", "plazo", "tasa_plan", "margen", "rebates", "valor_compra")},
            "clase": _clase(a["valor_decision"], a["usd"], banda)})
    planes.sort(key=lambda z: -z["usd"])
    # serie mensual
    pm = collections.defaultdict(list)
    for f in L:
        pm[f["fp"][:7]].append(f)
    meses = []
    for m in sorted(pm):
        a = _agg(pm[m])
        meses.append({"mes": m, "usd": a["usd"], "anticipado": a["anticipado"]["usd"], "en_termino": a["en término"]["usd"], "tarde": a["tarde"]["usd"],
                      "momento": a["momento"], "plan": a["plan"], "valor_decision": a["valor_decision"], "rebate_perdido": a["rebate_perdido"]})
    # casos para auditar: 5 de cada clase (los de mayor efecto, OP de al menos 5 mil USD)
    casos = {}
    for c in ("rinde", "neutro", "resta"):
        s = [p for p in pagos if p["clase"] == c and p["usd"] >= 5000]
        if c == "neutro":       # primero los neutros «limpios» (ningún efecto grande que se compense con otro), los más grandes
            s.sort(key=lambda p: (abs(p["momento"]) + abs(p["plan"]) > 2 * banda * p["usd"], -p["usd"]))
        else:
            s.sort(key=lambda p: -abs(p["valor_decision"]))
        casos[c] = s[:5]
    # regla de decisión Corteva
    rc, rho = S["tasa_caja"]["v"], meta["rebate_tasa"]
    cv = [f for f in L if f["grp"] == "corteva"]
    ct = [f for f in cv if f["estado"] == "tarde"]
    ut = sum(f["usd"] for f in ct)
    regla = {"rebate": rho, "tasa_caja": rc, "dias_equilibrio": (rho * 365 / rc) if rc else None,
             "corteva_pagado": sum(f["usd"] for f in cv), "corteva_tarde": ut,
             "corteva_dias_tarde": (sum(f["usd"] * -f["dc"] for f in ct) / ut) if ut else 0,
             "ahorro_caja_tarde": sum(f["ahorro_atraso"] for f in ct), "rebate_perdido": sum(f["rebate_perdido"] for f in ct),
             "punitorios_tarde": sum(f["punitorios"] for f in ct),
             "z41_usd": sum(f["usd"] for f in cv if f["cond"] in (39, 12)), "z41_plan": sum(f["plan"] for f in cv if f["cond"] in (39, 12)),
             "tasa_z41": next((f["tp"] for f in cv if f["cond"] == 39), None), "tasa_alternativa": S["tasa_alternativa"]["v"]}
    # sensibilidad: con la tasa de los bancos como rendimiento de la caja
    sens = None
    if over is None or "tasa_caja" not in (over or {}):
        try:
            S2 = supuestos({**(over or {}), "tasa_caja": S["tasa_alternativa"]["v"]})
            f2, m2 = _filas(S2)
            L2 = _en(f2, desde, hasta, prov)
            if plan is not None:
                L2 = [f for f in L2 if f["cond"] == plan]
            sens = {"tasa_caja": S2["tasa_caja"]["v"], "valor_decision": sum(f["valor_decision"] for f in L2), "momento": sum(f["momento"] for f in L2)}
        except Exception:  # noqa: BLE001
            traceback.print_exc()
    # ejercicios completos para comparar
    ejs = []
    for e in sorted({f["ej"] for f in filas}):
        xs = [f for f in filas if f["ej"] == e and (prov is None or f["prv"] == prov)]
        if xs:
            a = _agg(xs)
            ejs.append({"ej": e, "usd": a["usd"], "valor_decision": a["valor_decision"], "momento": a["momento"], "plan": a["plan"],
                        "rebate_perdido": a["rebate_perdido"], "pct_tarde": a["tarde"]["pct"], "pct_anticipado": a["anticipado"]["pct"],
                        "pct_termino": a["en término"]["pct"], "dias_tarde": a["tarde"]["dias"], "dias_anticipado": a["anticipado"]["dias"],
                        "margen": a["margen"], "rebates": a["rebates"], "valor_compra": a["valor_compra"], "usd_con_margen": a["usd_con_margen"],
                        "parcial": e == max(f["ej"] for f in filas)})
    return {**base, "nivel": "resumen", "plan": plan, "total": tot, "proveedores": provs[:400], "n_proveedores": len(provs), "planes": planes, "meses": meses,
            "casos": casos, "regla": regla, "sensibilidad": sens, "ejercicios": ejs, "conciliacion": _conciliacion(B, L, desde, hasta),
            "fuentes": {"pagos": "cbtes_aplica_val (OP → FC/LI/ND), ctacte_prov y compras de la réplica de Clarion",
                        "tasas_plan": "financiamiento/medir.py (pares contado contra financiado)", "margen": B["margenes"]["fuente"],
                        "rebates": "4.1.06.01 por proveedor (estados/bonif.py) ÷ compras del proveedor en el ejercicio",
                        "notas": "NC de pronto pago o contado y ND de intereses o mora del proveedor (compras)"}}


# ------------------------------------------------------------------ API
def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route
    import nucleo as N

    def _i(v):
        try:
            return int(v) if v not in (None, "") else None
        except ValueError:
            return None

    async def api(r):
        try:
            q = r.query_params
            over = {k[2:]: v for k, v in q.items() if k.startswith("s_")} or None
            return N.ok(**N.limpio(await run_in_threadpool(calcular, q.get("desde"), q.get("hasta"), _i(q.get("prov")), _i(q.get("plan")), _i(q.get("op")), over)))
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    async def api_actualizar(r):
        try:
            return N.ok(estado=actualizar_en_segundo_plano())
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    async def api_estado(r):
        return N.ok(estado=dict(_estado), generado=(_base().get("generado") if BASE.exists() else None))

    async def api_supuestos(r):
        try:
            return N.ok(supuestos=await run_in_threadpool(guardar_supuestos, await r.json()))
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    return [Route("/api/pentagono/pagos-proveedores", api), Route("/api/pentagono/pagos-proveedores/actualizar", api_actualizar, methods=["POST"]),
            Route("/api/pentagono/pagos-proveedores/estado", api_estado),
            Route("/api/pentagono/pagos-proveedores/supuestos", api_supuestos, methods=["POST"])]


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(RAIZ))
    if "--extraer" in sys.argv:
        extraer()
    r = calcular(*(a for a in sys.argv[1:] if not a.startswith("--")))
    t = r.get("total") or {}
    print(json.dumps({"desde": r["desde"], "hasta": r["hasta"], "usd": t.get("usd"), "valor_decision": t.get("valor_decision")}, ensure_ascii=False))
