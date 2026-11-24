"""Cierre y reporting mensual: lista de control del cierre y reportes de contabilidad, caja y bancos, sucursales, gestión y
operaciones de un mes, con comparación contra el mes anterior, el mismo mes del ejercicio anterior y el presupuesto.

GET /api/reporting/cierre?mes=AAAA-MM            lista de control con semáforo
GET /api/reporting/{seccion}?mes=AAAA-MM&version= contabilidad | caja | sucursales | gestion | operaciones
GET /api/reporting/excel?mes=..                   todo el paquete del mes en Excel
GET /reporting/informe?mes=..                     informe mensual imprimible (HTML; el navegador lo guarda como PDF)
"""
from __future__ import annotations

import copy
import datetime as dt
import html
import io

import numpy as np
import pandas as pd
from starlette.concurrency import run_in_threadpool
from starlette.responses import HTMLResponse, Response
from starlette.routing import Route

import base
import config as C
import extraer
import motor
import nucleo as N
import ppto_servicio as PS
from formato import es

TITULO = "Cierre y reporting"
_cache: dict = {}


# ---------------------------------------------------------------- utilidades de período
def _mes_ant(ym: str, n: int = 1) -> str:
    y, m = int(ym[:4]), int(ym[5:7]) - n
    while m < 1:
        y, m = y - 1, m + 12
    return f"{y}-{m:02d}"


def _acum(ym: str) -> list[str]:
    """Meses del ejercicio hasta ym inclusive."""
    return [m for m in C.meses_ej(C.ejercicio(ym)) if m <= ym]


def _version(vid=None) -> dict | None:
    if vid:
        return PS._version(int(vid))
    with PS._con() as c:
        r = c.execute("SELECT id FROM versiones ORDER BY (estado='aprobado') DESC, (optimizacion IS NOT NULL) DESC, id DESC LIMIT 1").fetchone()
    return PS._version(r[0]) if r else None


def _ppto(vid, ej: int):
    """Presupuesto del ejercicio (o None si la versión es de otro ejercicio)."""
    v = _version(vid)
    if not v or v["supuestos"]["ej"] != ej:
        return None, v
    k = ("o", v["id"], v["modificado"])
    if k not in _cache:
        _cache[k] = motor.calcular(copy.deepcopy(v["supuestos"]))
    return _cache[k], v


def _crudo():
    k = ("crudo", PS.real()["generado"])
    if k not in _cache:
        _cache[k] = extraer.leer()
    return _cache[k]


# ---------------------------------------------------------------- lista de control del cierre
def cierre(mes: str, vid=None) -> dict:
    X = PS.real()
    items = []
    add = lambda area, item, estado, detalle, quien: items.append({"area": area, "item": item, "estado": estado, "detalle": detalle, "responsable": quien})
    cerrado = mes <= X["cerrado"]
    add("Contabilidad", "Mes cerrado (asientos del cierre cargados)", "ok" if cerrado else "av",
        f"El mes se considera cerrado después del día {base.DIA_CIERRE} del mes siguiente. Último mes cerrado: {X['cerrado']}." + ("" if cerrado else " Este mes todavía está abierto: las cifras son provisorias."), "Administración")
    B = X["balance"]
    if mes in B.index:
        dif = float(B.loc[mes, "Diferencia"])
        add("Contabilidad", "El balance cuadra (activo = pasivo + patrimonio)", "ok" if abs(dif) < 1000 else "av" if abs(dif) < 100_000 else "no",
            es(f"Diferencia {dif:,.0f} USD.") + ("" if abs(dif) < 1000 else " Hay asientos que no balancean en pesos o cuentas fuera del plan (clase 6+): pedir el listado a Administración."), "Administración")
    df = X["resultados"]
    dcc = float(df[(df.entidad == "Diferencia de costo contable") & (df.ym == mes)].usd.sum())
    add("Contabilidad", "Costo de lo vendido asignado (contabilidad = facturas)", "ok" if abs(dcc) < 150_000 else "av",
        es(f"La contabilidad y las facturas difieren en {dcc / 1e6:+.2f} M USD de margen en el mes.") + (" Revisar el costo asignado tarde o las notas de crédito sin artículo." if abs(dcc) >= 150_000 else ""), "Administración")
    for e in ("Granos", "Combustibles"):
        v = float(df[(df.entidad == e) & (df.ym == mes) & (df.linea == "Ventas")].usd.sum())
        c = float(df[(df.entidad == e) & (df.ym == mes) & (df.linea == "Costo de ventas")].usd.sum())
        if v > 0:
            m = 1 + c / v
            add("Contabilidad", f"Margen de {e.lower()} dentro de la banda histórica (0–15 %)", "ok" if 0 <= m <= 0.15 else "av",
                es(f"Margen {m * 100:.1f} %.") + ("" if 0 <= m <= 0.15 else " Probable costo cargado en otro mes."), "Administración")
    F = X["flujo"]
    if mes in F.index:
        rem = float(F.loc[mes, "Remedición y conversión"])
        add("Contabilidad", "Remedición de saldos en pesos explicada", "ok" if abs(rem) < 500_000 else "av",
            es(f"La variación de caja que no explican el resultado y las variaciones de saldos es {rem / 1e6:+.2f} M USD (efecto del tipo de cambio y del ajuste por inflación)."), "Administración")
    # módulos integrados
    for mod, area, item, quien in (("bancos", "Bancos", "Conciliación bancaria del mes", "Tesorería"),
                                    ("tesoreria", "Caja", "Posición de tesorería y proyección actualizadas", "Tesorería"),
                                    ("granos", "Granos", "Posiciones de granos valuadas a mercado y coberturas", "Comercial granos")):
        try:
            r = __import__(mod).resumen()
            est = "av" if r.get("demo") or r.get("ok") is False else r.get("estado_cierre", "ok")
            add(area, item, est, r.get("texto_cierre") or r.get("error") or _texto_resumen(mod, r), quien)
        except ModuleNotFoundError:
            add(area, item, "neu", "Módulo no instalado.", quien)
        except Exception as e:  # noqa: BLE001
            add(area, item, "av", f"No se pudo leer el módulo: {e}", quien)
    o, v = _ppto(vid, C.ejercicio(mes))
    add("Gestión", "Control del presupuesto generado", "ok" if o is not None else "av",
        f"Versión {v['id']} · {v['nombre']} ({v['estado']})." if o is not None else "No hay una versión de presupuesto de este ejercicio.", "Finanzas")
    if v and v["estado"] != "aprobado":
        add("Gestión", "Presupuesto aprobado", "av", "La versión que se controla todavía es un borrador: aprobarla en Presupuesto › Versiones.", "Dirección")
    n_ok = sum(i["estado"] == "ok" for i in items)
    return {"mes": mes, "cerrado": cerrado, "items": items, "ok": n_ok, "total": len(items), "foto": X["generado"], "hasta": X["hasta"]}


def _texto_resumen(mod: str, r: dict) -> str:
    try:
        if mod == "bancos":
            if r.get("demo"):
                return "Modo demo: no hay extractos reales cargados ni conexión con Interbanking; la conciliación del mes no se puede cerrar."
            return f"Modo {r.get('modo')}; diferencias abiertas: {r.get('diferencias_abiertas', {}).get('cantidad', '–')}."
        if mod == "tesoreria":
            return f"Foto del {r.get('fecha')}; posición neta {float(r.get('posicion_neta', 0)) / 1e6:,.2f} M USD.".replace(",", "X").replace(".", ",").replace("X", ".")
        if mod == "granos":
            return f"Ajuste A3 del {r.get('fecha_ajuste')}; cubierto {float(r.get('pct_cubierto', 0)) * 100:.0f} %."
    except Exception:  # noqa: BLE001
        pass
    return "Disponible."


# ---------------------------------------------------------------- contabilidad
ER_LINEAS = ["Ventas", "Costo de ventas", "Margen bruto", "Bonificaciones y recuperos", "Otros ingresos operativos", "Gastos: fijo",
             "Gastos: semifijo y no recurrente", "Gastos: variable", "Estructura", "EBITDA", "Amortizaciones", "EBIT", "Resultados financieros",
             "Resultado antes de impuestos", "Impuesto a las ganancias", "Resultado neto", "Sueldos y cargas"]


def contabilidad(mes: str, vid=None) -> dict:
    X = PS.real(); E = X["er"]; B = X["balance"]; F = X["flujo"]
    ej = C.ejercicio(mes); ac = _acum(mes); ly = _mes_ant(mes, 12); acly = _acum(ly)
    o, v = _ppto(vid, ej)
    Ep = o["er"] if o is not None else None
    col = lambda serie, meses: float(serie.reindex(meses).fillna(0).sum())
    filas = []
    for ln in ER_LINEAS:
        s = E[ln] if ln in E else pd.Series(dtype=float)
        f = {"linea": ln, "mes": col(s, [mes]), "mes_ant": col(s, [_mes_ant(mes)]), "mes_ly": col(s, [ly]),
             "acum": col(s, ac), "acum_ly": col(s, acly)}
        if Ep is not None and ln in Ep:
            f["mes_ppto"] = col(Ep[ln], [mes]); f["acum_ppto"] = col(Ep[ln], ac)
        filas.append(f)
    bl = []
    cie_ant = C.meses_ej(ej - 1)[-1]
    for ln in C.ACTIVO + ["Activo"] + C.PASIVO + ["Pasivo", "Patrimonio neto"]:
        f = {"linea": ln, "mes": float(B.loc[mes, ln]) if mes in B.index else None, "mes_ant": float(B.loc[_mes_ant(mes), ln]) if _mes_ant(mes) in B.index else None,
             "cierre_ej_ant": float(B.loc[cie_ant, ln]) if cie_ant in B.index else None, "mes_ly": float(B.loc[ly, ln]) if ly in B.index else None}
        if o is not None and mes in o["balance"].index:
            f["ppto"] = float(o["balance"].loc[mes, ln])
        bl.append(f)
    fl = []
    for ln in [c for c in F.columns if c != "Caja al cierre"]:
        f = {"linea": ln, "mes": col(F[ln], [mes]), "acum": col(F[ln], ac), "acum_ly": col(F[ln], acly)}
        if o is not None:
            f["acum_ppto"] = col(o["flujo"][ln], ac) if ln in o["flujo"] else None
        fl.append(f)
    # cuentas que más cambiaron contra el mes anterior y contra el presupuesto
    df = X["resultados"]
    g = lambda m: df[(df.ym == m) & (df.cuenta != "")].groupby(["cuenta", "detalle", "entidad"]).usd.sum()
    a, b = g(mes), g(_mes_ant(mes))
    cm = pd.DataFrame({"mes": a, "mes_ant": b}).fillna(0.0)
    cm["var"] = cm.mes - cm.mes_ant
    cm = cm.reindex(cm["var"].abs().sort_values(ascending=False).index).head(30).reset_index()
    serie = {k: N.num(E[k].reindex(sorted(set(C.meses_ej(ej - 1)) | set(ac))).values) for k in ("Ventas", "Margen bruto", "EBIT", "Resultado neto", "Estructura total")}
    return {"mes": mes, "acum_meses": ac, "er": filas, "balance": bl, "flujo": fl, "cuentas": N.registros(cm),
            "serie_meses": sorted(set(C.meses_ej(ej - 1)) | set(ac)), "serie": serie, "version": v and {"id": v["id"], "nombre": v["nombre"]},
            "con_ppto": o is not None}


# ---------------------------------------------------------------- caja y bancos
def caja(mes: str, vid=None) -> dict:
    X = PS.real(); B = X["balance"]; F = X["flujo"]
    ult = [m for m in B.index if m <= mes][-13:]
    out = {"mes": mes, "meses": ult, "caja": N.num(B["Disponibilidades"].reindex(ult).values),
           "deuda": N.num(B["Deudas financieras"].reindex(ult).values), "deuda_neta": N.num((B["Deudas financieras"] - B["Disponibilidades"]).reindex(ult).values),
           "flujo_mes": {k: float(F.loc[mes, k]) for k in F.columns} if mes in F.index else None,
           "flujo_acum": {k: float(F[k].reindex(_acum(mes)).fillna(0).sum()) for k in F.columns if k != "Caja al cierre"}}
    o, _ = _ppto(vid, C.ejercicio(mes))
    if o is not None and mes in o["balance"].index:
        out["ppto"] = {"caja": float(o["balance"].loc[mes, "Disponibilidades"]), "deuda": float(o["balance"].loc[mes, "Deudas financieras"])}
    for mod in ("tesoreria", "bancos"):
        try:
            out[mod] = N.limpio(__import__(mod).resumen())
        except Exception as e:  # noqa: BLE001
            out[mod] = {"error": str(e)}
    return out


# ---------------------------------------------------------------- sucursales
def sucursales(mes: str, vid=None) -> dict:
    X = PS.real(); df = X["resultados"]; R = _crudo()
    ej = C.ejercicio(mes); ac = _acum(mes); ly = _mes_ant(mes, 12); acly = _acum(ly)
    o, _ = _ppto(vid, ej)
    P = o["resultados"] if o is not None else None
    V = R["ventas"].copy(); V["ent"] = V.suc.map(C.S2P)
    filas = []
    for e in list(C.PLAZAS) + ["Combustibles", "Granos"]:
        d = df[df.entidad == e]
        sm = lambda lin, meses: float(d[(d.linea == lin) & d.ym.isin(meses)].usd.sum())
        prop = lambda meses: float(d[d.ym.isin(meses) & ~d.linea.isin(["Resultados financieros", "Impuesto a las ganancias"])].usd.sum())
        f = {"entidad": e, "venta_mes": sm("Ventas", [mes]), "venta_acum": sm("Ventas", ac), "venta_acum_ly": sm("Ventas", acly),
             "margen_acum": sm("Ventas", ac) + sm("Costo de ventas", ac), "contribucion_acum": prop(ac), "contribucion_acum_ly": prop(acly),
             "gastos_acum": -float(d[(d.linea == "Gastos") & d.ym.isin(ac)].usd.sum())}
        if P is not None:
            pp = P[P.entidad == e]
            f["venta_acum_ppto"] = float(pp[(pp.linea == "Ventas") & pp.ym.isin(ac)].usd.sum())
            f["contribucion_acum_ppto"] = float(pp[pp.ym.isin(ac) & ~pp.linea.isin(["Resultados financieros", "Impuesto a las ganancias"])].usd.sum())
        if e in X["deudores"].columns and mes in X["deudores"].index:
            f["deudores"] = float(X["deudores"].loc[mes, e])
            v12 = float(df[(df.entidad == e) & (df.linea == "Ventas") & df.ym.isin([_mes_ant(mes, i) for i in range(12)])].usd.sum())
            f["dias_cobro"] = f["deudores"] / v12 * 365 if v12 > 0 else None
        vv = V[(V.ent == e) & (V.ym == mes) & V.rub.isin([1, 2, 3, 4])]
        f["clientes_mes"] = int(vv.cli.sum()) if len(vv) else None     # suma por sucursal y rubro (aproximación: un cliente puede repetirse entre rubros)
        f["facturas_mes"] = int(vv.fac.sum()) if len(vv) else None
        f["margen_pct"] = f["margen_acum"] / f["venta_acum"] if f["venta_acum"] else None
        filas.append(f)
    meses13 = [_mes_ant(mes, i) for i in range(12, -1, -1)]
    vm = df[(df.linea == "Ventas") & df.entidad.isin(list(C.PLAZAS))].groupby(["entidad", "ym"]).usd.sum().unstack().reindex(columns=meses13).fillna(0)
    return {"mes": mes, "filas": filas, "meses13": meses13, "venta13": {e: N.num(vm.loc[e].values) for e in vm.index if vm.loc[e].sum() > 0},
            "con_ppto": P is not None}


# ---------------------------------------------------------------- gestión
def _pentagono_12m(ym: str) -> dict | None:
    """EVA/ROIC/WACC de 12 meses móviles del Pentágono (M USD y fracciones); None si no está disponible."""
    try:
        from pentagono import cifras
        return cifras.doce_meses(ym)
    except Exception:  # noqa: BLE001
        return None


def gestion(mes: str, vid=None) -> dict:
    X = PS.real(); E = X["er"]; B = X["balance"]; df = X["resultados"]
    meses13 = [_mes_ant(mes, i) for i in range(12, -1, -1)]
    import motor
    PO = motor.oficial()                 # medición oficial de EVA (la de Rentabilidad y del presupuesto)
    w, t = PO["w"], C.TASA_IMPUESTO
    ind = {k: [] for k in ("dias_cobro", "dias_inventario", "dias_proveedores", "ciclo", "margen_pct", "estructura_venta", "ebit_12m", "roic_12m",
                           "eva_12m", "costo_capital_12m", "liq_acida", "pct_proveedores", "apalancamiento", "deuda_neta", "patrimonio")}
    icli = df[(df.linea == "Resultados financieros") & df.cuenta.astype(str).str.startswith(("4.1.01.04", "4.1.01.10", "4.1.05.03"))].groupby("ym").usd.sum()
    ci = -df[(df.linea == "Costo de ventas") & (df.entidad != "Granos")].groupby("ym").usd.sum()
    ct = -df[df.linea == "Costo de ventas"].groupby("ym").usd.sum()
    for m in meses13:
        u12 = [_mes_ant(m, i) for i in range(12)]
        v12 = float(E.Ventas.reindex(u12).fillna(0).sum()); c12i = float(ci.reindex(u12).fillna(0).sum()); c12t = float(ct.reindex(u12).fillna(0).sum())
        b = B.loc[m] if m in B.index else None
        if b is None or v12 <= 0:
            for k in ind:
                ind[k].append(None)
            continue
        dc, di, dp = b["Créditos por ventas"] / v12 * 365, b["Bienes de cambio"] / c12i * 365 if c12i else None, b["Deudas comerciales"] / c12t * 365 if c12t else None
        ebit = float(E.EBIT.reindex(u12).fillna(0).sum())
        cap = float((B["Créditos por ventas"] + B["Bienes de cambio"] + B["Otros créditos"] + B["Bienes de uso netos"] + B["Inversiones"]
                     - B["Deudas comerciales"] - B["Deudas fiscales"] - B["Otras deudas"]).reindex(u12).mean())
        ind["dias_cobro"].append(dc); ind["dias_inventario"].append(di); ind["dias_proveedores"].append(dp)
        ind["ciclo"].append(dc + (di or 0) - (dp or 0))
        ind["margen_pct"].append(float(E["Margen bruto"].reindex(u12).sum()) / v12)
        ind["estructura_venta"].append(-float(E["Estructura total"].reindex(u12).sum()) / v12)
        # el crédito de proveedores con costo es financiación: entra al capital, su interés sale del costo y su menor tasa es un subsidio
        dprov = PO["phi"] * float(B["Deudas comerciales"].reindex(u12).mean())
        nop = (ebit + float(icli.reindex(u12).fillna(0).sum()) + PO["ip"] * dprov) * (1 - t)
        capo = cap + dprov
        cargo = PO.get("wcc", w) * capo           # 09/11/2026: capital operativo + proveedores con costo → WACC de las fuentes con costo, sin subsidio
        # 24/11/2026 (auditoría de consistencia): EVA, ROIC y WACC de 12 meses son los del Pentágono (pentagono/cifras.doce_meses), los
        # mismos del tablero de la Dirección. El cálculo propio de arriba (capital neto de deudas fiscales y otras, WACC con costo)
        # daba otra cifra (oct-26: EVA +2,62 M contra −4,84 M del Pentágono) y queda sólo como respaldo si la serie no llega al mes.
        pz = _pentagono_12m(m)
        if pz and pz.get("eva") is not None:
            ind["ebit_12m"].append(ebit); ind["roic_12m"].append(pz["roic"]); ind["eva_12m"].append(pz["eva"] * 1e6)
            ind["costo_capital_12m"].append(pz["wacc"])
        else:
            ind["ebit_12m"].append(ebit); ind["roic_12m"].append(nop / capo if capo > 0 else None); ind["eva_12m"].append(nop - cargo)
            ind["costo_capital_12m"].append(cargo / capo if capo > 0 else None)
        ind["liq_acida"].append((b["Disponibilidades"] + b["Créditos por ventas"]) / (b["Deudas comerciales"] + b["Deudas financieras"]))
        ind["pct_proveedores"].append(b["Deudas comerciales"] / (b["Deudas comerciales"] + b["Deudas financieras"] + b["Patrimonio neto"]))
        ind["apalancamiento"].append((b["Deudas comerciales"] + b["Deudas financieras"]) / b["Patrimonio neto"])
        ind["deuda_neta"].append(b["Deudas financieras"] - b["Disponibilidades"]); ind["patrimonio"].append(b["Patrimonio neto"])
    meta = {"dias_cobro": ("Días de cobro", "d", None, "menor es mejor"), "dias_inventario": ("Días de inventario", "d", None, "menor es mejor"),
            "dias_proveedores": ("Días de proveedores", "d", None, "mayor libera caja"), "ciclo": ("Ciclo de conversión de caja (días)", "d", None, "menor es mejor"),
            "margen_pct": ("Margen bruto (12 meses)", "%", None, ""), "estructura_venta": ("Estructura / venta (12 meses)", "%", 0.11, "tope 11 %"),
            "ebit_12m": ("EBIT de 12 meses", "M", None, ""), "roic_12m": ("ROIC de 12 meses (Pentágono)", "%", None, "tiene que superar el WACC"),
            "eva_12m": ("EVA de 12 meses (Pentágono)", "M", 0, "positivo crea valor"), "costo_capital_12m": ("WACC de todas las fuentes (Pentágono, 12 meses)", "%", None, "la vara del ROIC"), "liq_acida": ("Liquidez ácida", "x", 0.8, "mínimo 0,80"),
            "pct_proveedores": ("Proveedores / financiamiento total", "%", 0.75, "máximo 75 %"), "apalancamiento": ("(Proveedores + bancos) / patrimonio", "x", 4.5, "máximo 4,5"),
            "deuda_neta": ("Deuda financiera neta de caja", "M", None, ""), "patrimonio": ("Patrimonio neto", "M", None, "")}
    return {"mes": mes, "meses": meses13, "indicadores": {k: {"titulo": meta[k][0], "unidad": meta[k][1], "limite": meta[k][2], "nota": meta[k][3],
                                                                "valores": N.num(np.array(v, dtype=float))} for k, v in ind.items()}}


# ---------------------------------------------------------------- precio, cantidad e inflación del dólar
def _ventas_art() -> pd.DataFrame | None:
    """Ventas por artículo y mes (datos/costo/raw, las que lee el recálculo). Cacheado por fecha de archivo."""
    raiz = N.TRABAJO / "costo" / "raw"
    fv, fa = raiz / "ventas.pkl", raiz / "articulos.pkl"
    if not (fv.exists() and fa.exists()):
        return None
    clave = (fv.stat().st_mtime, fa.stat().st_mtime)
    if _cache.get("vart_k") != clave:
        v = pd.read_pickle(fv)[["fecha", "art", "cant", "usd"]]
        a = pd.read_pickle(fa)[["art", "idrubro"]].drop_duplicates("art")
        v["ym"] = v.fecha.astype(str).str[:7]
        v = v.merge(a, on="art", how="left")
        _cache["vart"] = v.groupby(["idrubro", "art", "ym"], as_index=False)[["cant", "usd"]].sum()
        _cache["vart_k"] = clave
    return _cache["vart"]


def _cpi_medio(meses: list[str]) -> float | None:
    """CPI-U promedio de los meses; si falta un mes reciente usa el último publicado."""
    try:
        import mercado.fuentes as F
        s = dict((str(f)[:7], float(v)) for f, v in F.serie("cpi_usa", "2010-01-01"))
    except Exception:  # noqa: BLE001
        return None
    if not s:
        return None
    ult = max(s)
    vals = [s.get(m, s[ult] if m > ult else None) for m in meses]
    vals = [x for x in vals if x]
    return float(np.mean(vals)) if vals else None


def _precio_cantidad(rub: int, meses1: list[str], meses0: list[str]) -> dict:
    """Índices sobre los artículos vendidos en ambos períodos (cantidad neta > 0):
    cantidad (Laspeyres) = Σq1·p0 / Σq0·p0 − 1 ; precio (Paasche) = Σq1·p1 / Σq1·p0 − 1.
    (1+cantidad)·(1+precio) = venta1/venta0 de esos artículos. cobertura = peso de esos artículos en la venta actual."""
    va = _ventas_art()
    if va is None:
        return {}
    d = va[va.idrubro == rub]
    g1 = d[d.ym.isin(meses1)].groupby("art")[["cant", "usd"]].sum()
    g0 = d[d.ym.isin(meses0)].groupby("art")[["cant", "usd"]].sum()
    j = g1.join(g0, lsuffix="1", rsuffix="0", how="inner")
    j = j[(j.cant1 > 0) & (j.cant0 > 0) & (j.usd1 > 0) & (j.usd0 > 0)]
    if j.empty or g1.usd.sum() <= 0:
        return {}
    p0 = j.usd0 / j.cant0
    q1p0 = float((j.cant1 * p0).sum())
    return {"v_cant": q1p0 / float(j.usd0.sum()) - 1, "v_precio": float(j.usd1.sum()) / q1p0 - 1,
            "cobertura": float(j.usd1.sum()) / float(g1.usd.sum())}


# ---------------------------------------------------------------- operaciones
def operaciones(mes: str, vid=None) -> dict:
    X = PS.real(); R = _crudo(); df = X["resultados"]
    ej = C.ejercicio(mes); ac = _acum(mes); ly = _mes_ant(mes, 12); acly = _acum(ly)
    V = R["ventas"].copy()
    V = V[V.rub.isin([1, 2, 3, 4, 5])]
    meses13 = [_mes_ant(mes, i) for i in range(12, -1, -1)]
    rub = V.groupby(["rub", "ym"]).usd.sum().unstack().reindex(columns=meses13).fillna(0)
    rubros13 = {C.RUBROS.get(int(r), str(r)): N.num(rub.loc[r].values) for r in rub.index}
    fac = V[V.ym.isin(meses13)].groupby("ym")[["fac", "cli", "usd"]].sum().reindex(meses13).fillna(0)
    vend = X["vendedores"].reindex(meses13).sum(axis=1) if len(X["vendedores"]) else pd.Series(0, index=meses13)
    gran = df[df.entidad == "Granos"]
    comp = []
    c1, c0 = _cpi_medio(ac), _cpi_medio(acly)
    infl = c1 / c0 - 1 if c1 and c0 else None          # inflación del dólar entre los dos acumulados

    def real(x):
        if infl is None or not x.get("acum_ly"):
            return None
        return (x["acum"] / x["acum_ly"]) / (1 + infl) - 1
    for r_, nom in C.RUBROS.items():
        if r_ == 9:
            continue
        s = lambda meses: float(V[(V.rub == r_) & V.ym.isin(meses)].usd.sum())
        x = {"rubro": nom, "mes": s([mes]), "acum": s(ac), "acum_ly": s(acly)}
        try:
            x.update(_precio_cantidad(r_, ac, acly))
        except Exception:  # noqa: BLE001
            pass
        x["v_real"] = real(x)
        comp.append(x)
    x = {"rubro": "Granos (contable)", "mes": float(gran[(gran.linea == "Ventas") & (gran.ym == mes)].usd.sum()),
         "acum": float(gran[(gran.linea == "Ventas") & gran.ym.isin(ac)].usd.sum()), "acum_ly": float(gran[(gran.linea == "Ventas") & gran.ym.isin(acly)].usd.sum())}
    x["v_real"] = real(x)
    comp.append(x)
    out = {"mes": mes, "meses13": meses13, "rubros13": rubros13, "rubros": comp, "inflacion_usd": infl,
           "facturas13": N.num(fac.fac.values), "clientes13": N.num(fac.cli.values), "ticket13": N.num((fac.usd / fac.fac.replace(0, np.nan)).values),
           "vendedores13": N.num(vend.values)}
    try:
        out["granos"] = N.limpio(__import__("granos").resumen())
    except Exception as e:  # noqa: BLE001
        out["granos"] = {"error": str(e)}
    return out


SECCIONES = {"contabilidad": contabilidad, "caja": caja, "sucursales": sucursales, "gestion": gestion, "operaciones": operaciones}


# ---------------------------------------------------------------- Excel e informe
def excel(mes: str, vid=None) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb = Workbook(); wb.remove(wb.active)
    def hoja(nombre, filas):
        ws = wb.create_sheet(nombre[:31])
        if not filas:
            return
        cols = list(filas[0].keys())
        for j, c in enumerate(cols, 1):
            x = ws.cell(1, j, c); x.font = Font(bold=True, color="FFFFFF"); x.fill = PatternFill("solid", fgColor="1C5CAB")
        for i, f in enumerate(filas, 2):
            for j, c in enumerate(cols, 1):
                v = f.get(c)
                ws.cell(i, j, v if not isinstance(v, (list, dict)) else str(v)).number_format = "#,##0;[Red]-#,##0"
        ws.column_dimensions["A"].width = 44
    ci = cierre(mes, vid); hoja("Cierre", ci["items"])
    co = contabilidad(mes, vid); hoja("Resultados", co["er"]); hoja("Situación patrimonial", co["balance"]); hoja("Flujo", co["flujo"]); hoja("Cuentas que cambiaron", co["cuentas"])
    hoja("Sucursales", sucursales(mes, vid)["filas"])
    g = gestion(mes, vid); hoja("Gestión", [{"indicador": v["titulo"], **{m: x for m, x in zip(g["meses"], v["valores"])}} for v in g["indicadores"].values()])
    hoja("Operaciones", operaciones(mes, vid)["rubros"])
    bio = io.BytesIO(); wb.save(bio)
    return bio.getvalue()


def informe_html(mes: str, vid=None) -> str:
    ci = cierre(mes, vid); co = contabilidad(mes, vid); su = sucursales(mes, vid); g = gestion(mes, vid)
    M = lambda x: "–" if x is None else es(f"{x / 1e6:,.2f}")
    P = lambda x: "–" if x is None else es(f"{x * 100:.1f}") + " %"
    er = {f["linea"]: f for f in co["er"]}
    v, vly, va = er["Ventas"], er["Ventas"]["acum_ly"], er["Ventas"]["acum"]
    eb = er["EBIT"]
    msgs = [f"Venta del mes {M(v['mes'])} M USD ({P(v['mes'] / v['mes_ly'] - 1) if v['mes_ly'] else '–'} contra el mismo mes del año anterior); "
            f"acumulada {M(va)} M ({P(va / vly - 1) if vly else '–'})" + (f" contra {M(v.get('acum_ppto'))} M presupuestados." if v.get("acum_ppto") else "."),
            f"EBIT acumulado {M(eb['acum'])} M USD" + (f" contra {M(eb.get('acum_ppto'))} M presupuestados" if eb.get("acum_ppto") is not None else "") + f"; el año anterior a esta altura {M(eb['acum_ly'])} M.",
            f"Cierre: {ci['ok']} de {ci['total']} controles en verde."]
    fila = lambda cels, tag="td": "<tr>" + "".join(f"<{tag}>{c}</{tag}>" for c in cels) + "</tr>"
    t_er = "<table>" + fila(["", "Mes", "Mes año ant.", "Acumulado", "Acum. año ant.", "Acum. presupuesto"], "th") + "".join(
        fila([f["linea"], M(f["mes"]), M(f["mes_ly"]), M(f["acum"]), M(f["acum_ly"]), M(f.get("acum_ppto"))]) for f in co["er"]) + "</table>"
    t_b = "<table>" + fila(["", "Cierre del mes", "Mes anterior", "Cierre del ejercicio anterior", "Presupuesto"], "th") + "".join(
        fila([f["linea"], M(f["mes"]), M(f["mes_ant"]), M(f["cierre_ej_ant"]), M(f.get("ppto"))]) for f in co["balance"]) + "</table>"
    t_s = "<table>" + fila(["Plaza / negocio", "Venta acum.", "Año ant.", "Presupuesto", "Margen %", "Contribución", "Deudores", "Días de cobro"], "th") + "".join(
        fila([f["entidad"], M(f["venta_acum"]), M(f["venta_acum_ly"]), M(f.get("venta_acum_ppto")), P(f["margen_pct"]), M(f["contribucion_acum"]), M(f.get("deudores")),
              es(f"{f['dias_cobro']:.0f}") if f.get("dias_cobro") else "–"]) for f in su["filas"]) + "</table>"
    t_c = "<table class='txt'>" + fila(["Área", "Control", "Estado", "Detalle"], "th") + "".join(
        fila([i["area"], i["item"], {"ok": "✓", "av": "!", "no": "✕"}.get(i["estado"], "·"), html.escape(i["detalle"])]) for i in ci["items"]) + "</table>"
    ultimos = {k: x["valores"][-1] for k, x in g["indicadores"].items()}
    t_g = "<table>" + fila(["Indicador", "Hace 12 meses", "Este mes", "Referencia"], "th") + "".join(
        fila([x["titulo"], _fmt_u(x["valores"][0], x["unidad"]), _fmt_u(x["valores"][-1], x["unidad"]), x["nota"]]) for x in g["indicadores"].values()) + "</table>"
    css = ("@page{size:A4;margin:14mm}body{font:10.5px/1.45 'Segoe UI',system-ui,sans-serif;color:#101828}h1{font-size:22px;margin:0}h2{font-size:14px;color:#1c5cab;"
           "border-bottom:1px solid #e3e6eb;padding-bottom:3px;margin:16px 0 6px}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}"
           "th{background:#f6f7f9;text-align:right;padding:3px 6px;color:#475467}td{border-bottom:1px solid #e3e6eb;padding:3px 6px;text-align:right}"
           "th:first-child,td:first-child{text-align:left}table.txt td,table.txt th{text-align:left;vertical-align:top}.m{background:#f6f7f9;border-radius:8px;padding:8px 12px;margin:4px 0}.s{color:#475467}")
    return (f"<!doctype html><html lang='es'><head><meta charset='utf-8'><title>Informe mensual {mes} DESAB</title><style>{css}</style></head><body>"
            f"<div class='s'>JPR Consulting · DESAB S.A.</div><h1>Informe mensual de gestión · {mes}</h1>"
            f"<div class='s'>Cifras en millones de USD · real hasta {ci['hasta']} · foto {ci['foto'][:16].replace('T', ' ')}" + ("" if ci["cerrado"] else " · MES ABIERTO: cifras provisorias") + "</div>"
            "<h2>Lo principal</h2>" + "".join(f"<div class='m'>{html.escape(es(x))}</div>" for x in msgs) +
            "<h2>Cierre del mes</h2>" + t_c + "<h2>Estado de resultados</h2>" + t_er + "<h2>Situación patrimonial</h2>" + t_b +
            "<h2>Sucursales y negocios</h2>" + t_s + "<h2>Indicadores de gestión</h2>" + t_g + "</body></html>")


def _fmt_u(x, u):
    if x is None:
        return "–"
    if u == "%":
        return es(f"{x * 100:.1f}") + " %"
    if u == "M":
        return es(f"{x / 1e6:,.2f}") + " M"
    if u == "d":
        return es(f"{x:.0f}") + " días"
    return es(f"{x:.2f}")


# ---------------------------------------------------------------- rutas
def _mes(r):
    m = r.query_params.get("mes")
    return m or PS.real()["cerrado"]


async def api_cierre(r):
    try:
        return N.ok(await run_in_threadpool(cierre, _mes(r), r.query_params.get("version")))
    except Exception as e:
        return N.err(e)


async def api_seccion(r):
    s = r.path_params["seccion"]
    if s not in SECCIONES:
        return N.err(ValueError("Sección desconocida"), 404)
    try:
        return N.ok(await run_in_threadpool(SECCIONES[s], _mes(r), r.query_params.get("version")))
    except Exception as e:
        return N.err(e)


async def api_excel(r):
    try:
        m = _mes(r)
        data = await run_in_threadpool(excel, m, r.query_params.get("version"))
        return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="Reporting_DESAB_{m}.xlsx"'})
    except Exception as e:
        return N.err(e)


async def informe(r):
    try:
        return HTMLResponse(await run_in_threadpool(informe_html, _mes(r), r.query_params.get("version")))
    except Exception as e:
        return N.err(e)


def rutas():
    return [Route("/api/reporting/cierre", api_cierre), Route("/api/reporting/excel", api_excel),
            Route("/api/reporting/{seccion}", api_seccion), Route("/reporting/informe", informe)]
