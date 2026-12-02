"""Punto de equilibrio económico, financiero y de caja, mes a mes y por familia de negocio, en dólares y en unidades.

Tres umbrales por mes, con la mezcla de venta de ese mes:
  económico   la contribución paga la estructura (fijos, semifijos, cargos internos y amortizaciones): EBIT = 0
  financiero  además paga el resultado financiero del mes (intereses, gastos bancarios, exposición y diferencia de
              cambio, neto de los intereses cobrados a los clientes): resultado antes de impuestos = 0
  caja        paga todas las obligaciones del mes que no dependen de lo que se vende en el mes: estructura erogable (sin
              amortizaciones), intereses y gastos bancarios, cancelación neta de deuda bancaria, impuesto a las ganancias,
              inversiones y dividendos. Lo que vence con los proveedores se muestra aparte, contra la cobranza del mes.
Referencia: EVA = 0 (además paga el costo del capital operativo del mes, con el WACC de la versión del presupuesto).

Siete familias: Fitosanitarios (litros o kilos de producto), Fertilizantes (toneladas), Semillas (bolsas), Varios
(unidades), Combustibles (m³), Granos (toneladas) y Fletes y servicios (en USD: no tienen unidad física en el ERP). La
contribución de cada familia = venta − costo − gastos variables propios (ingresos brutos e incobrables por la palabra de la
cuenta y, si no la tiene, por la venta de insumos) + bonificaciones de proveedores a la tasa del ejercicio (fito y
semillas: el proveedor las liquida en bloque y el mes en que llegan no dice nada del volumen; en el ejercicio en curso, la
de 12 meses). Fletes y servicios = lo que se cobra al cliente por fletes (recuperos de fertilizantes, fito, semillas y
combustibles), DESAT, drones y otros servicios, menos los fletes que se pagan; Granos conserva su logística (fletes,
secada y comisiones de commodities) dentro de su propia venta. Las cantidades salen del kardex (cant del renglón ya está en litro, kilo, tonelada o
bolsa); granos, con el precio medio por tonelada del ejercicio del informe de granos.

Los meses cerrados salen de la foto de lo real; los siguientes, de la versión del presupuesto (motor.calcular). Todo
concilia con el EBIT del estado de resultados: contribución − estructura + ajuste de costo contable + diferencia de
calendario de las bonificaciones = EBIT.

GET /api/punto_equilibrio/datos?vid=N   meses (real y presupuesto) con cada familia, los fijos de los tres umbrales,
                                        las obligaciones del mes y la conciliación; el gráfico y la mezcla óptima se
                                        calculan en la pantalla
"""
from __future__ import annotations

import copy
import json
import pathlib
import threading
import traceback

import numpy as np
import pandas as pd

import config as C
import nucleo as N

TITULO = "Punto de equilibrio: económico, financiero y de caja"
AQUI = pathlib.Path(__file__).parent
DESDE = "2022-07"            # primer mes con venta por factura en la foto de lo real
_cache: dict = {}
_lock = threading.Lock()

# id, nombre, unidad corta, unidad larga, qué es
FAMILIAS = [
    ("fito", "Fitosanitarios", "L o kg", "litros o kilos de producto formulado", "Herbicidas, insecticidas, fungicidas y coadyuvantes"),
    ("fert", "Fertilizantes", "t", "toneladas", "Granel y embolsado, mezclas de la planta CPyD incluidas"),
    ("sem", "Semillas", "bolsas", "bolsas (maíz, girasol); soja, trigo y alfalfa en bolsas equivalentes", "Semillas híbridas y autógamas"),
    ("var", "Varios", "unid.", "unidades", "Repuestos, silobolsas y otros"),
    ("comb", "Combustibles", "m³", "metros cúbicos (mil litros)", "Gasoil y lubricantes de la estación de Piedritas (sucursal 54)"),
    ("gra", "Granos", "t", "toneladas comercializadas", "Compraventa y consignación de granos, con sus servicios (fletes, secada)"),
    ("serv", "Fletes y servicios", "USD", "dólares facturados (no tienen unidad física en el ERP)",
     "Fletes cobrados al cliente (fertilizantes, fito, semillas y combustibles) menos los fletes pagados; DESAT, drones, asesoramiento y otros recuperos"),
]
FAM_ID = {n: i for i, n, *_ in FAMILIAS}
RUBRO_FAM = {"Fitosanitarios": "fito", "Fertilizantes": "fert", "Semillas": "sem", "Varios": "var"}
INSUMOS = ["fito", "fert", "sem", "var"]
PALABRA_FAM = [("FERTILIZ", "fert"), ("FITOSANIT", "fito"), ("SEMILLA", "sem"), ("COMBUSTIB", "comb")]
# unidad de medida del kardex → (familia, factor a la unidad de la familia); el resto se valoriza al precio medio
MEDIDA = {(1, "Lts."): 1.0, (1, "Kgs."): 1.0, (2, "Tn."): 1.0, (2, "Kgs."): 0.001, (3, "Bls."): 1.0, (4, "Unid."): 1.0,
          (5, "Lts."): 0.001}
RUBRO_KARDEX = {1: "fito", 2: "fert", 3: "sem", 4: "var", 5: "comb"}


# ---------------------------------------------------------------- criterio de DESAB para fijos y variables
# Respuesta de DESAB al pedido P45 (cuestionario consolidado, 31/10/2026): son VARIABLES las comisiones pagadas, los
# combustibles y lubricantes, los viáticos, los impuestos y tasas y los ingresos brutos; son FIJOS papelería y útiles,
# donaciones, seguros, alojamiento y comida, servicios públicos, gastos varios, sellados, seguridad y EPP, promoción y
# publicidad, telefonía, tecnología, mantenimiento, alquileres y leasing, amortizaciones, cargas sociales, honorarios y
# sueldos. Se aplica por la naturaleza de la cuenta (no por la unidad de negocio: «SUELDOS ... COMBUSTIBLES» es sueldo) y
# sólo a esas naturalezas; lo que DESAB no clasificó (fletes, costos directos de granos, bonificaciones otorgadas,
# incobrables) conserva el criterio anterior de la plataforma. Con CRITERIO_P45 = False vuelve el criterio anterior.
CRITERIO_P45 = True
P45 = [  # (patrón sobre el nombre de la cuenta, clase); gana el primero que coincide
    (r"SUELDO|JORNAL|CONTRIBUCIONES SOC|CARGAS SOC|AGUINALDO|INDEMNIZ", "fijo"),
    (r"HONORAR", "fijo"),
    (r"SELLAD|SELLOS", "fijo"),
    (r"VIATIC|MOVILIDAD", "var"),
    (r"T\.I\.C|\bTIC\b|TECNOLOG|SOFTWARE|SISTEMA", "fijo"),
    (r"COMISION", "var"),
    (r"COMBUSTIB|LUBRIC", "var"),
    (r"IMPUEST|\bIMP\.|TASA|INGRESOS BRUTOS|ING\. ?BRUTOS|IIBB|LEY 25413|DEBITOS", "var"),
    (r"ALQUIL|LEASING|MANTEN|REPARAC|SEGURO|PAPEL|UTILES|DONACI|COLABORAC|ALOJAM|COMIDA|SERVICIOS BASICOS|ENERG|ELECT|"
     r"\bAGUA\b|SEGURIDAD|EPP|INDUMENT|PROMOC|PUBLICID|TELEF|GASTOS VARIOS|AMORTIZ", "fijo"),
]
_P45 = [(__import__("re").compile(pat), cl) for pat, cl in P45]


def clase_p45(detalle: str) -> str | None:
    """Fijo o variable según la respuesta de DESAB a P45; None si la naturaleza no está en su lista."""
    u = (detalle or "").upper()
    return next((cl for rx, cl in _P45 if rx.search(u)), None)


def _fam_var(ent: str, det: str) -> str:
    """Familia a la que se carga un gasto variable."""
    if ent in ("Combustibles", "Granos"):
        return "comb" if ent == "Combustibles" else "gra"
    u = det.upper()
    hit = next((f for p, f in PALABRA_FAM if p in u), None)
    if "FLETE" in u:
        return "serv"                     # el flete pagado es el costo del flete que se cobra (Fletes y servicios)
    if "INGRESOS BRUTOS" in u and ent != "Impuestos sobre ventas y débitos bancarios":
        return "*insumos"                 # 30/11/2026: el IIBB de cada plaza grava su venta de insumos; Combustibles y Granos tienen el suyo
    if hit:
        return hit
    if ent == "Impuestos sobre ventas y débitos bancarios" or clase_p45(det) == "var" and _P45[7][0].search(u):
        return "*todas"                   # impuestos sobre ventas y débitos bancarios: todas las familias
    return "*insumos"


# ---------------------------------------------------------------- clasificación de cada renglón de resultados
def _fin_tipo(cuenta: str, detalle: str) -> str:
    """Resultado financiero: «cobrado» (intereses a clientes), «bancario» (intereses y gastos que salen de caja) o
    «exposicion» (diferencia de cambio, reexpresión y exposición a la inflación: no salen de caja)."""
    d = (detalle or "").upper()
    if str(cuenta).startswith("4") or "COBRADOS A CLIENTES" in d:
        return "cobrado"
    if any(p in d for p in ("REEXP", "EXPOSICION", "EXPOSICIÓN", "CAMBIO", "CONVERSION", "TENENCIA")):
        return "exposicion"
    return "bancario"


def clasificar(df: pd.DataFrame) -> pd.DataFrame:
    """Agrega a cada renglón: `clase` (venta, costo, bonif, serv_ing, var, fijo, amort, ajuste, fin, imp) y `fam`."""
    d = df.copy()
    d["cuenta"] = d.cuenta.fillna("").astype(str)
    d["detalle"] = d.detalle.fillna("").astype(str)
    clase = np.full(len(d), "fijo", dtype=object)
    fam = np.full(len(d), "", dtype=object)
    for i, (ent, ln, det, cta, capa) in enumerate(zip(d.entidad, d.linea, d.detalle, d.cuenta, d.capa)):
        if ent == "Diferencia de costo contable":
            clase[i] = "ajuste"; continue
        if ln in ("Ventas", "Costo de ventas"):
            clase[i] = "venta" if ln == "Ventas" else "costo"
            fam[i] = "comb" if ent == "Combustibles" else "gra" if ent == "Granos" else RUBRO_FAM.get(det, "var")
            continue
        if ln == "Bonificaciones y recuperos":
            if det == "Bonificaciones de proveedores":
                clase[i] = "bonif"
            else:
                clase[i] = "serv_ing"; fam[i] = "serv"
            continue
        if ln == "Resultados financieros":
            clase[i] = "fin"; fam[i] = _fin_tipo(cta, det); continue
        if ln == "Impuesto a las ganancias":
            clase[i] = "imp"; continue
        # Gastos
        if capa == "AM":
            clase[i] = "amort"; continue
        if cta.startswith("4") and capa in ("GV", "OI"):      # ingresos por servicios que hoy netean la estructura
            clase[i] = "serv_ing"; fam[i] = "serv"; continue
        c45 = clase_p45(det) if CRITERIO_P45 else None
        if c45 == "var" or (c45 is None and capa == "GV"):
            clase[i] = "var"
            fam[i] = _fam_var(ent, det)
            continue
        clase[i] = "fijo"
    d["clase"] = clase
    d["fam"] = fam
    return d


# ---------------------------------------------------------------- de los renglones a los meses
def _meses(d: pd.DataFrame, meses: list[str], tasa_bonif: dict[str, float]) -> dict[str, dict]:
    """Por mes: familias (venta, costo, variables, bonificaciones a tasa normal, contribución), estructura y financieros."""
    out = {}
    g = d[d.ym.isin(meses)]
    for ym, x in g.groupby("ym"):
        fam = {f: {"venta": 0.0, "costo": 0.0, "variable": 0.0, "bonif": 0.0} for f, *_ in FAMILIAS}
        for (cl, f), v in x[x.clase.isin(["venta", "costo", "serv_ing"])].groupby(["clase", "fam"]).usd.sum().items():
            fam[f]["venta" if cl in ("venta", "serv_ing") else "costo"] += float(v)
        vt = {f: max(fam[f]["venta"], 0.0) for f in fam}
        tot_all = sum(vt.values()) or 1.0
        tot_ins = sum(vt[f] for f in INSUMOS) or 1.0
        for f, v in x[x.clase == "var"].groupby("fam").usd.sum().items():
            if f == "*todas":
                for k in fam:
                    fam[k]["variable"] += float(v) * vt[k] / tot_all
            elif f == "*insumos":
                for k in INSUMOS:
                    fam[k]["variable"] += float(v) * vt[k] / tot_ins
            else:
                fam[f]["variable"] += float(v)
        tb = tasa_bonif.get(ym, 0.0)
        for k in ("fito", "sem"):
            fam[k]["bonif"] = tb * vt[k]
        for k in fam:
            fam[k]["contrib"] = fam[k]["venta"] + fam[k]["costo"] + fam[k]["variable"] + fam[k]["bonif"]
        s = lambda m: float(x[m].usd.sum())
        fijo = x[x.clase == "fijo"]
        out[ym] = {
            "fam": fam,
            "estructura": -float(fijo.usd.sum()),                        # positivo = costo
            "sueldos": -float(fijo[fijo.sueldo.astype(bool)].usd.sum()) if "sueldo" in fijo else 0.0,
            "amort": -s(x.clase == "amort"),
            "fin_bancario": -s((x.clase == "fin") & (x.fam == "bancario")),
            "fin_exposicion": -s((x.clase == "fin") & (x.fam == "exposicion")),
            "fin_cobrado": s((x.clase == "fin") & (x.fam == "cobrado")),
            "impuesto_devengado": -s(x.clase == "imp"),
            "bonif_real": s(x.clase == "bonif"),
            "ajuste_contable": s(x.clase == "ajuste"),
        }
    return out


def _tasa_bonif_real(d: pd.DataFrame, cerrado: str) -> dict[str, float]:
    """Bonificaciones ÷ venta de fito y semillas del ejercicio (la del mes es de calendario, no de volumen); en el ejercicio
    en curso, las de 12 meses móviles. Así, en cada ejercicio cerrado, la suma de los meses da lo que liquidó el proveedor."""
    b = d[d.clase == "bonif"].groupby("ym").usd.sum()
    fs = d[(d.clase == "venta") & d.fam.isin(["fito", "sem"])].groupby("ym").usd.sum()
    idx = sorted(set(b.index) | set(fs.index))
    b, fs = b.reindex(idx).fillna(0.0), fs.reindex(idx).fillna(0.0)
    r = (b.rolling(12, min_periods=6).sum() / fs.rolling(12, min_periods=6).sum()).replace([np.inf, -np.inf], np.nan)
    r = r.fillna(b.sum() / fs.sum() if fs.sum() else 0.0)
    ej = pd.Series([C.ejercicio(m) for m in idx], index=idx)
    ej_curso = C.ejercicio(cerrado) if cerrado[5:7] != "06" else C.ejercicio(cerrado) + 1
    por_ej = (b.groupby(ej).sum() / fs.groupby(ej).sum()).replace([np.inf, -np.inf], np.nan)
    return {m: float(por_ej[ej[m]]) if ej[m] < ej_curso and por_ej.get(ej[m]) == por_ej.get(ej[m]) else float(r[m]) for m in idx}


# ---------------------------------------------------------------- unidades físicas (kardex)
def _unidades() -> pd.DataFrame:
    """Cantidad en la unidad de la familia y dólares de esa cantidad, por mes y familia (sólo los renglones medibles)."""
    raw = N.TRABAJO / "costo" / "raw"
    if not (raw / "ventas.pkl").exists():
        return pd.DataFrame(columns=["ym", "fam", "q", "usd"])
    V = pd.read_pickle(raw / "ventas.pkl")[["fecha", "art", "cant", "usd"]]
    A = pd.read_pickle(raw / "articulos.pkl")[["art", "medida", "idrubro"]]
    V = V.merge(A, on="art", how="left")
    V["ym"] = V.fecha.astype(str).str[:7]
    V = V[V.ym >= "2021-07"]
    fac = np.array([MEDIDA.get((r, m), np.nan) for r, m in zip(V.idrubro, V.medida)])
    V["q"] = V.cant * fac
    V["fam"] = V.idrubro.map(RUBRO_KARDEX)
    V = V[V.fam.notna() & np.isfinite(fac)]
    return V.groupby(["ym", "fam"])[["q", "usd"]].sum().reset_index()


def _precio_granos() -> dict[int, float]:
    """USD por tonelada de cada ejercicio: venta de granos ÷ toneladas vendidas con precio (informe de granos)."""
    p = AQUI.parent / "informes" / "datos" / "granos.json"
    if not p.exists():
        return {}
    g = json.load(open(p, encoding="utf-8"))
    out = {}
    for r in g.get("series_por_ej", []):
        v, t = r.get("ventas_granos_M"), r.get("t_vendidas_con_precio")
        if v and t and t == t and t > 1000:
            out[int(r["ej"])] = v * 1e6 / t
    return out


def _precios(U: pd.DataFrame, meses: list[str], cerrado: str) -> dict[str, dict]:
    """Precio por unidad de cada familia y mes. En los meses reales, el del mes (si hay volumen) o el de 12 meses; en los
    del presupuesto, el del mismo mes del último año real (la mezcla de cada mes cambia con la campaña)."""
    pg = _precio_granos()
    piv_q = U.pivot_table(index="ym", columns="fam", values="q", aggfunc="sum").fillna(0.0)
    piv_u = U.pivot_table(index="ym", columns="fam", values="usd", aggfunc="sum").fillna(0.0)
    out = {}
    todos = sorted(set(piv_q.index) | set(meses))
    piv_q, piv_u = piv_q.reindex(todos).fillna(0.0), piv_u.reindex(todos).fillna(0.0)
    q12, u12 = piv_q.rolling(12, min_periods=1).sum(), piv_u.rolling(12, min_periods=1).sum()
    for ym in meses:
        ref = ym
        if ym > cerrado:                                  # presupuesto: mismo mes calendario del último año real
            a, m = int(ym[:4]), ym[5:]
            while f"{a}-{m}" > cerrado:
                a -= 1
            ref = f"{a}-{m}"
        p, q = {}, {}
        for f in RUBRO_KARDEX.values():
            qm = piv_q.at[ref, f] if (ref in piv_q.index and f in piv_q) else 0.0
            um = piv_u.at[ref, f] if (ref in piv_u.index and f in piv_u) else 0.0
            q_ref = q12.at[ref, f] if (ref in q12.index and f in q12) else 0.0
            u_ref = u12.at[ref, f] if (ref in u12.index and f in u12) else 0.0
            pm = um / qm if qm > 0 and um > 0 else None
            p12 = u_ref / q_ref if q_ref > 0 and u_ref > 0 else None
            # el precio del mes sólo si el mes tiene al menos un 3 % del volumen del año (si no, una devolución lo distorsiona)
            p[f] = pm if (pm and q_ref and qm >= 0.03 * q_ref) else p12
            q[f] = float(qm) if ym <= cerrado else None
        ej = C.ejercicio(ym)
        p["gra"] = pg.get(ej) or pg.get(max([e for e in pg if e <= ej], default=0)) or (max(pg.values()) if pg else None)
        p["serv"] = 1.0
        out[ym] = {"precio": p, "q_real": q}
    return out


# ---------------------------------------------------------------- caja: obligaciones y cobranza
def _caja_real(X: dict, meses: list[str]) -> dict[str, dict]:
    B, E, F = X["balance"], X["er"], X["flujo"]
    out = {}
    for ym in meses:
        if ym not in B.index or ym not in E.index:
            continue
        i = list(B.index).index(ym)
        if i == 0:
            continue
        b0, b1 = B.iloc[i - 1], B.iloc[i]
        d = lambda k: float(b1[k] - b0[k])
        compras = -float(E.at[ym, "Costo de ventas"]) + d("Bienes de cambio")
        cap = lambda b: float(b["Créditos por ventas"] + b["Bienes de cambio"] + b["Otros créditos"] + b["Bienes de uso netos"]
                             + b["Inversiones"] - b["Deudas comerciales"] - b["Deudas fiscales"] - b["Otras deudas"])
        out[ym] = {
            "cobranza": float(E.at[ym, "Ventas"]) - d("Créditos por ventas"),
            "pago_proveedores": compras - d("Deudas comerciales"),
            "deuda_cancelada": max(0.0, -d("Deudas financieras")),
            "inversiones": max(0.0, -float(F.at[ym, "Inversiones en bienes de uso"])) if ym in F.index else 0.0,
            "dividendos": 0.0,
            "impuesto_pagado": max(0.0, -float(E.at[ym, "Impuesto a las ganancias"])),
            "capital": cap(b0), "proveedores": float(b0["Deudas comerciales"]),
            "caja_inicial": float(b0["Disponibilidades"]),
            "deuda_bancaria": float(b1["Deudas financieras"]),
        }
    return out


def _cargo_ebit(c: dict, t: float) -> float:
    """EBIT del mes que paga el capital con la medición oficial: WACC sobre el capital con el crédito de proveedores con costo,
    menos su interés implícito (que ya no es costo). Desde 09/11/2026: WACC de las fuentes con costo y sin subsidio."""
    import motor
    PO = motor.oficial()
    dprov = PO["phi"] * float(c.get("proveedores", 0.0) or 0.0)
    cargo = PO.get("wcc", PO["w"]) * (float(c.get("capital", 0.0) or 0.0) + dprov)
    return (cargo - PO["ip"] * (1 - t) * dprov) / (1 - t) / 12


def _caja_ppto(o: dict, sup: dict, meses: list[str]) -> dict[str, dict]:
    M = o["meses"]
    Bal = o["balance"]
    out = {}
    ap = sup["apertura"]
    deuda_prev = np.r_[ap["Deudas financieras"], o["deuda"][:-1]]
    caja_prev = np.r_[ap["Disponibilidades"], o["caja"][:-1]]
    capf = lambda b: float(b["Créditos por ventas"] + b["Bienes de cambio"] + b["Otros créditos"] + b["Bienes de uso netos"]
                          + b["Inversiones"] - b["Deudas comerciales"] - b["Deudas fiscales"] - b["Otras deudas"])
    div = sup["finanzas"].get("dividendos", 0.0) / 12
    for i, ym in enumerate(M):
        if ym not in meses:
            continue
        out[ym] = {
            "cobranza": float(o["cobranzas"][i]),
            "pago_proveedores": float(o["pagos_proveedores"][i]),
            "deuda_cancelada": max(0.0, float(deuda_prev[i] - o["deuda"][i])),
            "inversiones": max(0.0, float(o["capex"][i])),
            "dividendos": float(div),
            "impuesto_pagado": max(0.0, float(o["impuesto_pagado"][i])),
            "capital": capf(Bal.iloc[i - 1]) if i > 0 else capf(pd.Series(ap)),
            "proveedores": float(Bal.iloc[i - 1]["Deudas comerciales"]) if i > 0 else float(ap["Deudas comerciales"]),
            "caja_inicial": float(caja_prev[i]),
            "deuda_bancaria": float(o["deuda"][i]),
        }
    return out


# ---------------------------------------------------------------- armado
def _umbral(m: dict, c: dict) -> dict:
    """Montos fijos que tiene que cubrir la contribución en cada umbral, con su apertura (USD, positivo = hay que cubrirlo)."""
    est, am = m["estructura"], m["amort"]
    fin_neto = m["fin_bancario"] + m["fin_exposicion"] - m["fin_cobrado"]
    oblig = {
        "Sueldos y cargas": m["sueldos"],
        "Otros gastos de estructura (sin amortizaciones)": est - m["sueldos"],
        "Intereses y gastos bancarios": m["fin_bancario"],
        "Intereses cobrados a clientes": -m["fin_cobrado"],
        "Impuesto a las ganancias": c.get("impuesto_pagado", 0.0),
        "Inversiones en bienes de uso": c.get("inversiones", 0.0),
        "Dividendos": c.get("dividendos", 0.0),
    }
    return {
        "economico": {"total": est + am, "partes": {"Estructura (fijos, semifijos y cargos internos)": est, "Amortizaciones": am}},
        "financiero": {"total": est + am + fin_neto, "partes": {"Estructura y amortizaciones": est + am,
                                                                "Intereses y gastos bancarios": m["fin_bancario"],
                                                                "Exposición, diferencia de cambio y reexpresión": m["fin_exposicion"],
                                                                "Intereses cobrados a clientes": -m["fin_cobrado"]}},
        "caja": {"total": sum(oblig.values()), "partes": oblig,
                 # la deuda bancaria es casi toda renovable (línea, pagarés, descubierto) y en lo real su baja en dólares incluye
                 # la licuación de la deuda en pesos: se informa aparte y la pantalla la suma sólo si se pide
                 "opcional": {"Cancelación neta de deuda bancaria": c.get("deuda_cancelada", 0.0)}},
    }


def calcular(vid: int | None = None) -> dict:
    import ppto_servicio as PS
    import motor
    X = PS.real()
    cerrado = X["cerrado"]
    if not vid:                                   # sin versión elegida: la última del presupuesto
        with PS._con() as cn:
            r = cn.execute("SELECT max(id) FROM versiones").fetchone()
        vid = r[0] if r and r[0] else None
    v = PS._version(vid) if vid else None
    if vid and not v:
        raise ValueError("No existe esa versión del presupuesto.")
    k = (X["generado"], vid, v and v.get("modificado"))
    with _lock:
        if k in _cache:
            return _cache[k]
    t = C.TASA_IMPUESTO
    wacc = motor.oficial().get("wcc", motor.oficial()["w"])   # WACC de las fuentes con costo (el que se aplica al capital con proveedores con costo)
    # ---- real
    dr = clasificar(X["resultados"])
    m_real = sorted(m for m in dr.ym.unique() if DESDE <= m <= cerrado)
    tb = _tasa_bonif_real(dr, cerrado)
    meses = _meses(dr, m_real, tb)
    caja = _caja_real(X, m_real)
    fuente = {m: "real" for m in m_real}
    ebit_er = {m: float(X["er"].at[m, "EBIT"]) for m in m_real if m in X["er"].index}
    # ---- presupuesto (los meses posteriores al último cerrado)
    meta = None
    if v:
        sup = copy.deepcopy(v["supuestos"])
        o = motor.calcular(sup)
        dp = clasificar(o["resultados"])
        m_pp = [m for m in o["meses"] if m > cerrado]
        bon = dp[dp.clase == "bonif"].usd.sum()
        fs = dp[(dp.clase == "venta") & dp.fam.isin(["fito", "sem"])].usd.sum()
        tbp = {m: float(bon / fs) if fs else 0.0 for m in m_pp}
        meses.update(_meses(dp, m_pp, tbp))
        caja.update(_caja_ppto(o, sup, m_pp))
        for m in m_pp:
            fuente[m] = "presupuesto"
            ebit_er[m] = float(o["er"].at[m, "EBIT"])
        t = float(sup["finanzas"].get("tasa_impuesto", t))
        meta = {"id": vid, "nombre": v["nombre"], "ej": v["ej"], "estado": v.get("estado")}
    todos = sorted(meses)
    precios = _precios(_unidades(), todos, cerrado)
    filas = []
    for ym in todos:
        m, c = meses[ym], caja.get(ym, {})
        P = precios.get(ym, {"precio": {}, "q_real": {}})
        fams = []
        for fid, nom, u, ul, que in FAMILIAS:
            x = m["fam"][fid]
            p = P["precio"].get(fid)
            # q_real: unidades equivalentes vendidas (venta ÷ precio medio), la misma vara que las unidades del punto;
            # q_fisico: sólo los renglones medidos en la unidad de la familia (bolsas, toneladas…), del kardex
            fams.append({"id": fid, "venta": x["venta"], "costo": x["costo"], "variable": x["variable"], "bonif": x["bonif"],
                         "contrib": x["contrib"], "precio": p,
                         "q_real": x["venta"] / p if (p and fuente[ym] == "real") else None,
                         "q_fisico": P["q_real"].get(fid) if fid not in ("gra", "serv") else None})
        U = _umbral(m, c)
        contrib = sum(f["contrib"] for f in fams)
        venta = sum(f["venta"] for f in fams)
        bonif_dif = m["bonif_real"] - sum(f["bonif"] for f in fams)
        ebit = contrib - m["estructura"] - m["amort"] + m["ajuste_contable"] + bonif_dif
        filas.append({
            "ym": ym, "fuente": fuente[ym], "familias": fams, "venta": venta, "contrib": contrib,
            "umbrales": U, "eva_cargo": _cargo_ebit(c, t),
            "capital": c.get("capital"),
            "conciliacion": {"contribucion": contrib, "estructura": -m["estructura"], "amortizaciones": -m["amort"],
                             "ajuste_costo_contable": m["ajuste_contable"], "bonificaciones_calendario": bonif_dif,
                             "ebit": ebit, "ebit_estado": ebit_er.get(ym)},
            "caja": {"cobranza": c.get("cobranza"), "pago_proveedores": c.get("pago_proveedores"),
                     "caja_inicial": c.get("caja_inicial"), "deuda_bancaria": c.get("deuda_bancaria")},
            "financiero": {"bancario": m["fin_bancario"], "exposicion": m["fin_exposicion"], "cobrado": m["fin_cobrado"],
                           "impuesto_devengado": m["impuesto_devengado"]},
        })
    res = {
        "familias": [{"id": i, "nombre": n, "unidad": u, "unidad_larga": ul, "que": q} for i, n, u, ul, q in FAMILIAS],
        "meses": filas, "cerrado": cerrado, "foto": X["generado"], "version": meta, "wacc": wacc, "tasa_impuesto": t,
        "metodo": __doc__.split("GET /api")[0].strip(),
    }
    res = N.limpio(res)
    with _lock:
        _cache.clear()
        _cache[k] = res
    return res


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route

    async def h(r):
        try:
            vid = r.query_params.get("vid")
            return N.ok(await run_in_threadpool(calcular, int(vid) if vid and vid.isdigit() else None))
        except Exception as e:
            traceback.print_exc()
            return N.err(e)
    return [Route("/api/punto_equilibrio/datos", h)]
