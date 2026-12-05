"""Equilibrio financiero: liquidez, rentabilidad, solvencia y riesgo con su meta, mes a mes.

Dieciocho indicadores con la meta propuesta por JPR Consulting en «Quince campañas» (25/10/2026), a aprobar por el
Directorio. Los saldos son promedios de 12 meses o saldos de fin de mes de la foto de lo real (base.cargar); los
resultados, sumas de 12 meses móviles. ROIC, WACC y EVA salen de la serie de Rentabilidad (misma metodología que el
resto de la plataforma). La antigüedad de la cartera, las refinanciaciones y la concentración de proveedores se leen
de la base del ERP (sólo lectura); sin VPN esos indicadores quedan «sin dato» y el resto se calcula igual.

GET /api/equilibrio/tablero    indicadores con valor, meta, estado y serie de 24 meses
"""
from __future__ import annotations

import datetime as dt
import re
import threading
import time
import traceback

import pandas as pd

import config as C
import nucleo as N

TITULO = "Equilibrio financiero"
FUENTE_METAS = "Metas propuestas por JPR Consulting en «Quince campañas» (25/10/2026); las aprueba el Directorio."
MESES = 24
_cache: dict = {}
_lock = threading.Lock()

# id, dimensión, nombre, unidad, sentido, meta, umbral «cerca», fórmula, lectura
IND = [
    ("liq", "Liquidez", "Liquidez corriente", "x", ">=", 1.30, 1.15, "Activo corriente ÷ pasivo corriente (fin de mes)",
     "Cuántos dólares de activo de corto plazo hay por cada dólar que vence en el corto plazo."),
    ("acida", "Liquidez", "Prueba ácida", "x", ">=", 0.95, 0.80, "(Activo corriente − bienes de cambio) ÷ pasivo corriente",
     "Lo mismo sin contar el stock, que no se convierte en caja de un día para otro."),
    ("caja_dias", "Liquidez", "Caja en días de egresos", "d", ">=", 15, 10, "Disponibilidades ÷ (costo de ventas + estructura de 12 meses ÷ 365)",
     "Cuántos días de pagos cubre la caja del fin de mes."),
    ("ebit_pct", "Rentabilidad", "EBIT sobre ventas", "%", ">=", 0.045, 0.03, "EBIT de 12 meses ÷ ventas de 12 meses",
     "Lo que deja la operación por cada dólar vendido."),
    ("spread", "Rentabilidad", "ROIC − WACC", "pp", ">=", 0.0, -0.03, "ROIC − WACC del ejercicio (serie de Rentabilidad)",
     "Si es positivo, la operación paga el costo de todo el capital que usa."),
    ("eva", "Rentabilidad", "EVA del ejercicio (M USD)", "M", ">=", 0.0, -2.0, "NOPAT − WACC × capital + subsidio de proveedores (serie de Rentabilidad)",
     "Valor que se crea (o se destruye) por año después de pagar el capital."),
    ("int_cartera", "Rentabilidad", "Interés cobrado sobre la cartera", "%", ">=", 0.08, 0.05, "Intereses cobrados a clientes (4.1.01.04) de 12 meses ÷ créditos por ventas promedio",
     "Cuánto se cobra por financiar al productor; tiene que cubrir el costo del fondeo y la mora esperada."),
    ("rf_ventas", "Rentabilidad", "Resultado financiero sobre ventas", "%", ">=", -0.008, -0.015, "Resultados financieros de 12 meses ÷ ventas de 12 meses",
     "Cuánto se pierde en cambio, inflación e intereses: mide la exposición de la tesorería."),
    ("pn_activo", "Solvencia", "Patrimonio sobre activo", "%", ">=", 0.28, 0.22, "Patrimonio neto ÷ activo (fin de mes)",
     "Qué parte del activo es de los accionistas."),
    ("prov_activo", "Solvencia", "Proveedores sobre activo", "%", "<=", 0.55, 0.62, "Deudas comerciales ÷ activo (fin de mes)",
     "Qué parte del activo financian los proveedores: el fondeo que se retira primero."),
    ("prov_top1", "Solvencia", "Proveedor principal sobre la deuda comercial", "%", "<=", 0.35, 0.40, "Mayor saldo de un proveedor ÷ deuda con proveedores en USD (antigüedad de saldos)",
     "Concentración del fondeo comercial en un solo acreedor."),
    ("deuda_ebitda", "Solvencia", "Deuda financiera sobre EBITDA", "x", "<=", 2.0, 3.0, "Deudas financieras (fin de mes) ÷ EBITDA de 12 meses",
     "Años de EBITDA que hacen falta para pagar la deuda bancaria."),
    ("z2", "Solvencia", "Altman Z″ emergentes", "x", ">=", 5.85, 4.35, "3,25 + 6,56·(AC 1.1 − PC)/A + 3,26·PN/A + 6,72·EBIT operativo 12m/A + 1,05·PN/Pasivo (altman.py v1.0, 30/11/2026)",
     "Riesgo de quiebra: debajo de 4,35 zona crítica, entre 4,35 y 5,85 zona gris."),
    ("dso", "Riesgo", "Días de cobro: cuenta corriente", "d", "<=", 80, 95, "Créditos por ventas (cuenta corriente, sin cheques por vencer) promedio de 12 meses ÷ ventas de 12 meses × 365, al último mes con datos",
     "Días de venta financiados en cuenta corriente. No es la cifra oficial de días de crédito a clientes: esa suma los cheques por vencer (regla M16, /api/pentagono/cifras · d_cobro, Pentágono ③)."),
    ("vencido", "Riesgo", "Cartera vencida", "%", "<=", 0.04, 0.06, "Deuda de clientes en USD con vencimiento anterior a la fecha ÷ deuda total (antigüedad de saldos)",
     "Qué parte de la cartera ya no se pagó en término."),
    ("prevision", "Riesgo", "Previsión sobre lo vencido", "%", ">=", 0.60, 0.40, "Previsión de incobrables (1.1.03.01.005) ÷ cartera vencida",
     "Cuánto de lo vencido ya está reconocido como posible pérdida."),
    ("refin", "Riesgo", "Refinanciado en 12 meses sobre la cartera", "%", "<=", 0.50, 0.75, "Saldos refinanciados en 12 meses (USD) ÷ créditos por ventas promedio",
     "Cuánto de la cartera necesitó estirar el plazo en el último año."),
    ("top10", "Riesgo", "Diez mayores deudores", "%", "<=", 0.25, 0.30, "Saldo de los 10 mayores deudores ÷ deuda total de clientes",
     "Concentración del riesgo de crédito en pocos clientes."),
]
DIM = ["Liquidez", "Rentabilidad", "Solvencia", "Riesgo"]

# Gobernanza corporativa y conexión operativa por indicador (responsable, regla DoA, pantalla vinculada y palanca)
GOB_IND = {
    "liq": {"puesto": "Resp. de Finanzas y Tesorería", "puesto_id": "fin_tes", "vista": "tes-flujo", "vista_lbl": "Tesorería · Flujo",
            "doa": "Calce de plazos corto/largo y comité semanal de capital de trabajo", "palanca": "Acelerar rotación de inventario y cobranza; reperfilar pasivos de corto plazo"},
    "acida": {"puesto": "Resp. de Finanzas y Tesorería", "puesto_id": "fin_tes", "vista": "planificador", "vista_lbl": "Planificador de caja",
              "doa": "Reserva de liquidez inmediata ≥ 0,80x pasivo exigible sin liquidar granos/insumos", "palanca": "Bajar días de stock inmovilizado y convertir cartera vencida en disponibilidades"},
    "caja_dias": {"puesto": "Resp. de Finanzas y Tesorería", "puesto_id": "fin_tes", "vista": "planificador", "vista_lbl": "Planificador de caja",
                  "doa": "Piso de caja mínima USD 1,50 M + línea comprometida disponible", "palanca": "Programar pagos semanales en Planificador y activar barrido de saldos bancarios"},
    "ebit_pct": {"puesto": "Gerencia General / Comercial", "puesto_id": "gg", "vista": "causas", "vista_lbl": "Causas y soluciones",
                 "doa": "Piso de margen comercial por lista y tope de estructura ≤ 11 % de la venta", "palanca": "Separar precio contado de tasa por plazo y alinear estructura fija por sucursal"},
    "spread": {"puesto": "Directorio / Gerencia General", "puesto_id": "dir", "vista": "rentabilidad", "vista_lbl": "Rentabilidad y EVA",
               "doa": "Toda inversión o plaza debe rendir ROIC ≥ WACC del año (EJ%d: %s USD sobre capital bruto; %s para capital nuevo financiado con fuentes con costo)" % (__import__("config").COSTO_CAPITAL["ej"] % 100, f"{100 * __import__('config').WACC:.2f}".replace(".", ",") + " %", f"{100 * __import__('config').WACC_CON_COSTO:.2f}".replace(".", ",") + " %"), "palanca": "Subir rotación del capital invertido y podar activos o unidades con EVA negativo crónico"},
    "eva": {"puesto": "Directorio / Gerencia General", "puesto_id": "dir", "vista": "valuacion", "vista_lbl": "Valuación CFROI · APV",
            "doa": "Meta de creación de valor neto (EVA ≥ 0) vinculada a bonos ejecutivos", "palanca": "Ejecutar las 5 palancas de Causas y Soluciones (precio/plazo, cobro, stock, compras, estructura)"},
    "int_cartera": {"puesto": "Gerencia Comercial / Créditos", "puesto_id": "com_ins", "vista": "com-cotizador", "vista_lbl": "Cotizador comercial",
                    "doa": "Financiación a clientes con tasa explícita separada del descuento comercial (DoA #2)", "palanca": "Facturar interés por plazo en cuenta 4.1.01.04 según tabla del Cotizador"},
    "rf_ventas": {"puesto": "Resp. de Finanzas y Tesorería", "puesto_id": "fin_tes", "vista": "bancos", "vista_lbl": "Bancos y tasas",
                  "doa": "Endeudamiento bancario nuevo o renovación de líneas con firma conjunta (DoA #6)", "palanca": "Sustituir descubierto caro y cubrir exposición cambiaria con futuros/canje"},
    "pn_activo": {"puesto": "Directorio (Socios)", "puesto_id": "dir", "vista": "valuacion", "vista_lbl": "Valuación y solvencia",
                  "doa": "Política de dividendos condicionada a mantener Patrimonio/Activo ≥ 28 %", "palanca": "Capitalizar resultados y reducir activo corriente inflado por mora o sobre-stock"},
    "prov_activo": {"puesto": "Jefe de Compras de Insumos", "puesto_id": "comp_ins", "vista": "causas", "vista_lbl": "Causas · Fondeo comercial",
                    "doa": "Compras > USD 500k requieren 3 cotizaciones y comparación contado vs. financiado (DoA #3)", "palanca": "Reemplazar crédito proveedor con sobreprecio implícito por pago contado con descuento"},
    "prov_top1": {"puesto": "Jefe de Compras de Insumos", "puesto_id": "comp_ins", "vista": "organizacion", "vista_lbl": "Gobernanza y DoA",
                  "doa": "Límite de concentración: ningún proveedor > 35 % de la deuda comercial total", "palanca": "Diversificar compras de agroquímicos/fertilizantes y abrir líneas alternativas"},
    "deuda_ebitda": {"puesto": "Gerencia de Adm. y Finanzas", "puesto_id": "gaf", "vista": "bancos", "vista_lbl": "Bancos y deuda",
                     "doa": "Tope de apalancamiento financiero neto ≤ 2,0x EBITDA de 12 meses", "palanca": "Amortizar líneas cortas con la liberación de capital de trabajo estacional"},
    "z2": {"puesto": "Directorio / CFO", "puesto_id": "gaf", "vista": "valuacion", "vista_lbl": "Valuación · Altman Z″",
           "doa": "Guardián de solvencia: Z″ ≥ 5,85 (zona segura); prohibido tomar deuda si Z″ < 4,35", "palanca": "Recomponer capital de trabajo neto (CT/Activo) y rentabilidad operativa (EBIT/Activo)"},
    "dso": {"puesto": "Resp. de Créditos y Cobranzas", "puesto_id": "cred_cob", "vista": "com-clientes", "vista_lbl": "Clientes y cartera",
            "doa": "Plazo máximo sin garantía 90 días; exceso requiere comité de crédito (DoA #2)", "palanca": "Instrumentar cobranza con cheques/canje de granos al momento del despacho"},
    "vencido": {"puesto": "Resp. de Créditos y Cobranzas", "puesto_id": "cred_cob", "vista": "com-clientes", "vista_lbl": "Clientes y mora",
                "doa": "Bloqueo automático de despacho con mora > 15 días; excepción sólo GG + GAF", "palanca": "Gestión activa de los mayores deudores vencidos y ejecución de garantías/canjes"},
    "prevision": {"puesto": "Jefe de Contabilidad y Control", "puesto_id": "cont_ctrl", "vista": "rep-cierre", "vista_lbl": "Control de cierre",
                  "doa": "Política contable de previsión automática por tramo de atraso (> 90 / 180 días)", "palanca": "Registrar ajuste de previsión en cuenta 1.1.03.01.005 antes de cerrar el ejercicio"},
    "refin": {"puesto": "Resp. de Créditos y Cobranzas", "puesto_id": "cred_cob", "vista": "agentes", "vista_lbl": "Bandeja de decisiones",
              "doa": "Toda refinanciación > USD 50k exige garantía real o prenda sobre cosecha y tasa punitoria", "palanca": "Limitar roll-over sin pago a cuenta de al menos 30 % del capital vencido"},
    "top10": {"puesto": "Resp. de Créditos y Cobranzas", "puesto_id": "cred_cob", "vista": "com-clientes", "vista_lbl": "Concentración de clientes",
              "doa": "Cupo individual máximo por grupo económico aprobado anualmente por Directorio", "palanca": "Atomizar riesgo comercial y exigir cesión de contratos de granos en el Top 10"},
}


def _estado(v, sentido, meta, cerca):
    if v is None or v != v:
        return "nd"
    if (v >= meta) if sentido == ">=" else (v <= meta):
        return "ok"
    if (v >= cerca) if sentido == ">=" else (v <= cerca):
        return "av"
    return "no"


def _div(a, b):
    try:
        return None if b is None or abs(b) < 1e-9 or a is None else a / b
    except Exception:
        return None


def _z2_mes(m, A, pas, pn, nc_foto, ebit, ZM):
    """Z″ del mes con la fórmula única (altman.py): balance de BI + activo no corriente 1.2 y EBIT operativo de 12 meses. Si el mes no está
    en la capa BI, el balance de la foto con bienes de uso, inversiones y los créditos no corrientes del último cierre."""
    import altman as AL
    if m in ZM:
        return ZM[m]["z"]
    if not A or not pas or ebit is None or ebit != ebit:
        return None
    return AL.desde_balance(A, pas, pn, nc_foto + AL.creditos_no_corrientes(m) * 1e6, ebit)["z"]


# ---------------------------------------------------------------- lo que sale de la foto de lo real
def _desde_foto(X: dict, R: dict | None) -> tuple[dict, list]:
    B, E = X["balance"], X["er"]
    cerrado = X["cerrado"]
    meses = [m for m in B.index if m <= cerrado]
    df = X["resultados"]
    intc = df[df.cuenta.astype(str).str.startswith("4.1.01.04")].groupby("ym").usd.sum()
    Er = E.reindex(sorted(set(E.index) | set(B.index))).fillna(0.0)
    r12 = lambda c: Er[c].rolling(12, min_periods=12).sum()
    V, EBIT, EBITDA, RF = r12("Ventas"), r12("EBIT"), r12("EBITDA"), r12("Resultados financieros")
    EGR = -(Er["Costo de ventas"].rolling(12, min_periods=12).sum() + Er["Estructura"].rolling(12, min_periods=12).sum())
    INT = intc.reindex(Er.index).fillna(0.0).rolling(12, min_periods=12).sum()
    CV12 = B["Créditos por ventas"].rolling(12, min_periods=12).mean()
    AC = B["Disponibilidades"] + B["Créditos por ventas"] + B["Otros créditos"] + B["Bienes de cambio"]
    PC = B["Pasivo"]
    prev = None
    if R is not None:
        P = R["patrimonial"]
        pv = P[P.cta.astype(str).str.startswith("1.1.03.01.005")].groupby("ym").ars.sum().sort_index().cumsum()
        prev = (-pv.reindex(B.index).ffill() / X["tc"].cierre.reindex(B.index).ffill())
    import altman as AL
    try:
        ZM = AL.mensual()
    except Exception:
        ZM = {}
    out = {}
    for m in meses:
        A = B.at[m, "Activo"]
        pn, pas = B.at[m, "Patrimonio neto"], B.at[m, "Pasivo"]
        ebit = EBIT.get(m)
        out[m] = {
            "liq": _div(AC[m], PC[m]), "acida": _div(AC[m] - B.at[m, "Bienes de cambio"], PC[m]),
            "caja_dias": _div(B.at[m, "Disponibilidades"], (EGR.get(m) or 0) / 365) if EGR.get(m) == EGR.get(m) else None,
            "ebit_pct": _div(ebit, V.get(m)), "int_cartera": _div(INT.get(m), CV12.get(m)), "rf_ventas": _div(RF.get(m), V.get(m)),
            "pn_activo": _div(pn, A), "prov_activo": _div(B.at[m, "Deudas comerciales"], A),
            "deuda_ebitda": (_div(B.at[m, "Deudas financieras"], EBITDA.get(m)) if (EBITDA.get(m) or 0) > 0 else None),
            "z2": _z2_mes(m, A, pas, pn, B.at[m, "Bienes de uso netos"] + B.at[m, "Inversiones"], ebit, ZM),
            "dso": (_div(CV12.get(m), V.get(m)) or 0) * 365 if _div(CV12.get(m), V.get(m)) is not None else None,
            "_prev_usd": float(prev[m]) if prev is not None and prev.get(m) == prev.get(m) else None,
            "_cartera_prom": CV12.get(m),
        }
    return out, meses


# ---------------------------------------------------------------- lo que sale de la base del ERP
_RANGO = re.compile(r"(\d{1,2})/(\d{2})/(\d{2})\s*-\s*(\d{1,2})/(\d{2})/(\d{2})")


def _fecha(d, mo, y):
    if y == 0:
        return dt.date(2100, 1, 1)
    try:
        return dt.date(2000 + y, mo, d)
    except ValueError:
        return dt.date(2000 + y, mo, 28)


def _rango(lbl: str):
    """(desde, hasta) de un rango «d/mm/aa-d/mm/aa» de la antigüedad de saldos."""
    m = _RANGO.search(lbl or "")
    if not m:
        return None
    g = [int(x) for x in m.groups()]
    return _fecha(g[0], g[1], g[2]), _fecha(g[3], g[4], g[5])


def _desde_erp() -> dict:
    import db
    res = {"clientes": {}, "proveedores": {}, "refin": {}, "error": None}
    with db.Sesion() as s:
        cab = s.filas("""SELECT c.IdAsiento, c.FechaHasta, c.Rango1, c.Rango2, c.Rango3, c.Rango4, c.Rango5, c.Rango6, c.Rango7
                         FROM pbi_deuda_clie_cab c JOIN (SELECT MAX(IdAsiento) id FROM pbi_deuda_clie_cab WHERE IdStatus=4
                         GROUP BY DATE_FORMAT(FechaHasta,'%Y-%m')) u ON u.id=c.IdAsiento""")
        for c in cab:
            it = s.filas(f"""SELECT Anterior a, Rango1 r1, Rango2 r2, Rango3 r3, Rango4 r4, Rango5 r5, Rango6 r6, Rango7 r7, Sub_Total t
                            FROM pbi_deuda_clie_item WHERE IdAsiento={int(c['IdAsiento'])} AND Tipo LIKE 'Deuda u%'""")
            if len(it) < 50:
                continue
            fh = dt.date.fromisoformat(str(c["FechaHasta"])[:10])
            rg = [_rango(c[f"Rango{i}"]) for i in range(1, 8)]
            venc = [bool(r) and r[1] < fh for r in rg]
            # cortes viejos con un rango que empieza más de un mes antes de la fecha y termina después: no se puede separar lo vencido
            mezcla = any(r and r[0] < fh - dt.timedelta(days=31) and r[1] >= fh for r in rg)
            tot = sum(float(r["t"] or 0) for r in it)
            v = sum(float(r["a"] or 0) + sum(float(r[f"r{i}"] or 0) for i in range(1, 8) if venc[i - 1]) for r in it)
            tops = sorted((float(r["t"] or 0) for r in it), reverse=True)
            res["clientes"][fh.strftime("%Y-%m")] = {"fecha": fh.isoformat(), "total": tot, "vencido": None if mezcla else v, "top10": sum(tops[:10]),
                                                    "deudores": sum(1 for x in tops if x > 0)}
        cabp = s.filas("""SELECT c.IdAsiento, c.FechaHasta FROM pbi_deuda_prov_cab c JOIN (SELECT MAX(IdAsiento) id FROM pbi_deuda_prov_cab
                          WHERE IdStatus=4 GROUP BY DATE_FORMAT(FechaHasta,'%Y-%m')) u ON u.id=c.IdAsiento""")
        for c in cabp:
            it = s.filas(f"SELECT Sub_Total t FROM pbi_deuda_prov_item WHERE IdAsiento={int(c['IdAsiento'])} AND Tipo LIKE 'Deuda%' AND Tipo NOT LIKE 'Deuda $%'")
            tops = sorted((float(r["t"] or 0) for r in it), reverse=True)
            tot = sum(tops)
            if tot > 1e6:
                fh = str(c["FechaHasta"])[:7]
                res["proveedores"][fh] = {"total": tot, "top1": tops[0], "top3": sum(tops[:3]), "n": sum(1 for x in tops if x > 0)}
        for r in s.filas("""SELECT DATE_FORMAT(Fecha,'%Y-%m') ym, SUM(SaldoM2) usd, SUM(SaldoM2*Tasa)/NULLIF(SUM(CASE WHEN Tasa>0 THEN SaldoM2 END),0) tasa
                            FROM cbtes_aplica_refinancia WHERE IdStatus<>2 AND Fecha>=DATE_SUB(CURDATE(), INTERVAL 40 MONTH) GROUP BY ym"""):
            res["refin"][r["ym"]] = {"usd": float(r["usd"] or 0), "tasa": float(r["tasa"]) if r["tasa"] is not None else None}
    return res


def _erp_cache() -> dict:
    k = "erp"
    c = _cache.get(k)
    if c and time.time() - c[0] < 3600:
        return c[1]
    try:
        v = _desde_erp()
    except Exception as e:
        traceback.print_exc()
        v = (c[1] if c else {"clientes": {}, "proveedores": {}, "refin": {}})
        v = dict(v, error=f"Sin conexión a la base del ERP ({type(e).__name__}); antigüedad de saldos, refinanciaciones y proveedores quedan con el último dato leído o sin dato.")
    _cache[k] = (time.time(), v)
    return v


# ---------------------------------------------------------------- armado
def tablero() -> dict:
    import extraer
    import ppto_servicio
    import rentabilidad
    with _lock:
        X = ppto_servicio.real()
        clave = ("t", X["generado"])
        if clave in _cache and time.time() - _cache[clave][0] < 3600:
            return _cache[clave][1]
        try:
            R = extraer.leer()
        except Exception:
            R = None
        F, meses = _desde_foto(X, R)
        Q = _erp_cache()
        S = rentabilidad.serie()["filas"]
        ser = meses[-MESES:]

        # ERP: llevar a cada mes el último corte disponible
        def ult(d: dict, m: str):
            ks = [k for k in d if k <= m]
            return d[max(ks)] if ks else None
        for m in meses:
            cl, pr = ult(Q["clientes"], m), ult(Q["proveedores"], m)
            F[m]["vencido"] = _div(cl["vencido"], cl["total"]) if cl and cl["vencido"] is not None else None
            F[m]["top10"] = _div(cl["top10"], cl["total"]) if cl else None
            F[m]["prevision"] = _div(F[m]["_prev_usd"], cl["vencido"]) if cl and (cl["vencido"] or 0) > 0 else None
            F[m]["prov_top1"] = _div(pr["top1"], pr["total"]) if pr else None
            y, mo = int(m[:4]), int(m[5:])
            ult12 = [f"{y - (1 if mo - i <= 0 else 0)}-{((mo - i - 1) % 12) + 1:02d}" for i in range(12)]
            ref = sum(Q["refin"].get(x, {}).get("usd", 0) for x in ult12) if Q["refin"] else None
            F[m]["refin"] = _div(ref, F[m]["_cartera_prom"]) if ref else None

        anual = {x["ej"]: x for x in S}
        filas = []
        for (i, dim, nom, u, sen, meta, cerca, form, lect) in IND:
            if i in ("spread", "eva"):
                ejs = sorted(anual)[-8:]
                vals = [(anual[e]["roic"] - anual[e]["wacc"]) if i == "spread" and anual[e].get("wacc") is not None else anual[e].get("eva") for e in ejs]
                serie = {"x": [f"EJ{str(e)[2:]}" for e in ejs], "v": vals}
                hoy, antes, corte = vals[-1], (vals[-2] if len(vals) > 1 else None), f"EJ{str(ejs[-1])[2:]}"
                extra = {"roic": anual[ejs[-1]]["roic"], "wacc": anual[ejs[-1]]["wacc"]}
            else:
                vals = [F[m].get(i) for m in ser]
                serie = {"x": ser, "v": vals}
                hoy = vals[-1] if vals else None
                antes = vals[-13] if len(vals) >= 13 else None
                corte = ser[-1] if ser else None
                extra = {}
            if i == "prov_top1":
                pr = ult(Q["proveedores"], ser[-1]) if ser else None
                if pr:
                    extra = {"top3": _div(pr["top3"], pr["total"]), "proveedores": pr["n"], "deuda": pr["total"]}
            if i in ("vencido", "top10", "prevision"):
                cl = ult(Q["clientes"], ser[-1]) if ser else None
                if cl:
                    extra = {"fecha": cl["fecha"], "cartera": cl["total"], "vencido_usd": cl["vencido"], "deudores": cl["deudores"], "prevision_usd": F[ser[-1]].get("_prev_usd")}
            filas.append({"id": i, "dim": dim, "nombre": nom, "unidad": u, "sentido": sen, "meta": meta, "cerca": cerca, "formula": form, "lectura": lect,
                          "hoy": hoy, "hace12": antes, "corte": corte, "estado": _estado(hoy, sen, meta, cerca), "serie": serie, "extra": extra,
                          "gob": GOB_IND.get(i, {})})
        import altman as AL
        # Base contable real para el simulador interactivo de equilibrio (Liquidez ↔ Rentabilidad ↔ Solvencia ↔ Riesgo)
        m_ult = ser[-1] if ser else X["cerrado"]
        B, E = X["balance"], X["er"]
        Er12 = E.reindex(sorted(set(E.index) | set(B.index))).fillna(0.0).rolling(12, min_periods=12).sum()
        ej_ult = sorted(anual)[-1] if anual else None
        au = anual.get(ej_ult, {}) if ej_ult else {}
        base_sim = {
            "mes": m_ult,
            "ventas_12m": float(Er12.at[m_ult, "Ventas"]) if m_ult in Er12.index else 0.0,
            "costo_12m": float(-Er12.at[m_ult, "Costo de ventas"]) if m_ult in Er12.index else 0.0,
            "estructura_12m": float(-Er12.at[m_ult, "Estructura"]) if m_ult in Er12.index else 0.0,
            "ebit_12m": float(Er12.at[m_ult, "EBIT"]) if m_ult in Er12.index else 0.0,
            "ebitda_12m": float(Er12.at[m_ult, "EBITDA"]) if m_ult in Er12.index else 0.0,
            "activo": float(B.at[m_ult, "Activo"]) if m_ult in B.index else 0.0,
            "pasivo": float(B.at[m_ult, "Pasivo"]) if m_ult in B.index else 0.0,
            "pn": float(B.at[m_ult, "Patrimonio neto"]) if m_ult in B.index else 0.0,
            "caja": float(B.at[m_ult, "Disponibilidades"]) if m_ult in B.index else 0.0,
            "creditos": float(B.at[m_ult, "Créditos por ventas"]) if m_ult in B.index else 0.0,
            "otros_cred": float(B.at[m_ult, "Otros créditos"]) if m_ult in B.index else 0.0,
            # Altman: el Z″ oficial del mes (altman.py) y los créditos no corrientes (1.2.06) que no son capital de trabajo
            "creditos_nc": AL.creditos_no_corrientes(m_ult) * 1e6,
            "z2": F.get(m_ult, {}).get("z2"),
            "altman": AL.meta(),
            "stock": float(B.at[m_ult, "Bienes de cambio"]) if m_ult in B.index else 0.0,
            "proveedores": float(B.at[m_ult, "Deudas comerciales"]) if m_ult in B.index else 0.0,
            "deuda_fin": float(B.at[m_ult, "Deudas financieras"]) if m_ult in B.index else 0.0,
            "wacc": float(au.get("wacc") or C.WACC),
            "roic": float(au.get("roic") or 0.0),
            # la serie de Rentabilidad está en M USD; el simulador trabaja en USD como el resto de la base
            "eva": float(au.get("eva") or 0.0) * 1e6,
            "ej_eva": ej_ult,
            # capital de la serie (deudores + inventario + bienes de uso − crédito sin costo de proveedores) y el subsidio de
            # proveedores, para que ROIC, spread y EVA salgan del mismo capital y del mismo costo
            "capital_inv": float(au["K"]) * 1e6 if au.get("K") else
                           (float(B.at[m_ult, "Patrimonio neto"] + B.at[m_ult, "Deudas financieras"]) if m_ult in B.index else 0.0),
            "subsidio": float(au.get("subsidio") or 0.0) * 1e6,
        }
        res = {"cerrado": X["cerrado"], "foto": X["generado"], "dimensiones": DIM, "indicadores": filas,
               "resumen": {d: {e: sum(1 for f in filas if f["dim"] == d and f["estado"] == e) for e in ("ok", "av", "no", "nd")} for d in DIM},
               "base_simulador": base_sim,
               "aviso_erp": Q.get("error"), "fuente_metas": FUENTE_METAS,
               "metodo": "Saldos de fin de mes de la foto de lo real convertidos al dólar de cada cierre; resultados en 12 meses móviles; "
                         "ROIC, WACC y EVA de la serie de Rentabilidad; cartera vencida, concentración y refinanciaciones de la base del ERP (corte mensual más reciente)."}
        res = N.limpio(res)
        _cache[clave] = (time.time(), res)
        return res


def pulso() -> dict:
    """Estado siempre conectado: equilibrio en los 4 pilares + gobernanza corporativa + conexión operativa en vivo."""
    T = tablero()
    ind_map = {x["id"]: x for x in T["indicadores"]}
    pilares = {}
    pesos_est = {"ok": 100.0, "av": 55.0, "no": 12.0}
    titulares_dim = {
        "Liquidez": ("acida", "Prueba ácida"),
        "Rentabilidad": ("eva", "EVA anual"),
        "Solvencia": ("z2", "Altman Z″"),
        "Riesgo": ("vencido", "Cartera vencida"),
    }
    for d in DIM:
        r = T["resumen"][d]
        con_dato = r["ok"] + r["av"] + r["no"]
        score = round((r["ok"] * pesos_est["ok"] + r["av"] * pesos_est["av"] + r["no"] * pesos_est["no"]) / con_dato) if con_dato else 50
        est = "ok" if r["no"] == 0 and r["av"] <= 1 else ("av" if r["no"] <= 1 else "no")
        id_tit, lbl_tit = titulares_dim[d]
        it = ind_map.get(id_tit, {})
        pilares[d] = {
            "score": score,
            "estado": est,
            "ok": r["ok"], "av": r["av"], "no": r["no"], "nd": r["nd"], "total": sum(r.values()),
            "foco_id": id_tit, "foco_lbl": lbl_tit, "foco_val": it.get("hoy"), "foco_meta": it.get("meta"), "foco_u": it.get("unidad"),
        }
    score_global = round(sum(pilares[d]["score"] for d in DIM) / len(DIM))
    # Gobernanza corporativa en vivo (Bandeja de decisiones del Mellizo, Cierre mensual, Presupuesto por responsable, Alertas operativas)
    gob = {"decisiones_aprobar": 0, "decisiones_dictamen": 0, "decisiones_ejecutadas": 0, "propuestas_top": [],
           "cierre_ok": 0, "cierre_total": 0, "ppto_aprobados": 0, "ppto_total": 0}
    try:
        with N.db("agentes") as c:
            rows = [dict(r) for r in c.execute("SELECT id, fecha, puesto, titulo, regla_doa, aprueba, monto_usd, impacto_eva_usd, estado FROM propuestas ORDER BY id DESC").fetchall()]
        gob["decisiones_aprobar"] = sum(1 for r in rows if r["estado"] == "para aprobar")
        gob["decisiones_dictamen"] = sum(1 for r in rows if r["estado"] == "en dictamen")
        gob["decisiones_ejecutadas"] = sum(1 for r in rows if r["estado"] in ("aprobada", "ejecutada"))
        gob["propuestas_top"] = [r for r in rows if r["estado"] in ("para aprobar", "en dictamen")][:5]
    except Exception:
        pass
    try:
        import reporting as RP
        ci = RP.cierre(T["cerrado"], None)
        gob["cierre_ok"] = ci.get("ok", 0)
        gob["cierre_total"] = ci.get("total", 0)
    except Exception:
        pass
    try:
        with N.db("organizacion") as c:
            prs = [dict(r) for r in c.execute("SELECT estado FROM paquetes_ppto").fetchall()]
        if prs:
            gob["ppto_total"] = len(prs)
            gob["ppto_aprobados"] = sum(1 for r in prs if r["estado"] == "aprobado")
    except Exception:
        pass
    # Conexión operativa en vivo (Tesorería, Bancos, Granos)
    oper = {}
    for mod in ("tesoreria", "bancos", "granos"):
        try:
            oper[mod] = N.limpio(__import__(mod).resumen())
        except Exception:
            oper[mod] = None
    # Alertas críticas priorizadas por impacto en gobierno y valor
    criticos = [
        {"id": f["id"], "dim": f["dim"], "nombre": f["nombre"], "hoy": f["hoy"], "meta": f["meta"], "unidad": f["unidad"],
         "sentido": f["sentido"], "estado": f["estado"], "gob": f.get("gob", {})}
        for f in T["indicadores"] if f["estado"] in ("no", "av")
    ]
    criticos.sort(key=lambda x: (0 if x["estado"] == "no" else 1, DIM.index(x["dim"])))
    return N.limpio({
        "cerrado": T["cerrado"],
        "foto": T["foto"],
        "score_global": score_global,
        "estado_global": "ok" if score_global >= 75 else ("av" if score_global >= 45 else "no"),
        "pilares": pilares,
        "gobernanza": gob,
        "operacion": oper,
        "criticos": criticos[:8],
        "base_simulador": T.get("base_simulador"),
    })


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route

    async def h_tablero(r):
        try:
            return N.ok(await run_in_threadpool(tablero))
        except Exception as e:
            return N.err(e)

    async def h_pulso(r):
        try:
            return N.ok(await run_in_threadpool(pulso))
        except Exception as e:
            return N.err(e)

    from . import servicio_plan as SP

    async def h_plan(r):
        try:
            return N.ok(await run_in_threadpool(SP.vista))
        except Exception as e:
            return N.err(e)

    async def h_plan_estado(r):
        return N.ok({"estado": SP._estado})

    async def h_plan_optimizar(r):
        if not N.edita(r):
            return N.solo_lectura()
        try:
            b = await r.json()
        except Exception:
            b = {}
        ok = SP.optimizar(N.usuario(r), b.get("version_base"), bool(b.get("rapido")))
        return N.ok({"iniciado": ok, "estado": SP._estado})

    async def h_plan_actualizar(r):
        if not N.edita(r):
            return N.solo_lectura()
        try:
            return N.ok(await run_in_threadpool(SP.actualizar, N.usuario(r)))
        except Exception as e:
            return N.err(e)

    return [
        Route("/api/equilibrio/tablero", h_tablero),
        Route("/api/equilibrio/pulso", h_pulso),
        Route("/api/equilibrio/plan", h_plan),
        Route("/api/equilibrio/plan/estado", h_plan_estado),
        Route("/api/equilibrio/plan/optimizar", h_plan_optimizar, methods=["POST"]),
        Route("/api/equilibrio/plan/actualizar", h_plan_actualizar, methods=["POST"]),
    ]
