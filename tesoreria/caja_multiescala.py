"""Tesorería · Caja multiescala del EJ27 (fase 4 del plan de creación de valor, 22/11/2026).

El disponible de DESAB (bancos, caja, cajas de seguridad, fondos a rendir y fondos comunes de inversión —cuentas comitentes
y de FCI, desde el 23/11/2026—; sin la cartera de cheques de terceros, que es un medio de pago) día por día del 01/07/2026 al 30/06/2027, con los conceptos en las filas y cinco escalas de columnas: día, semana,
mes, trimestre y año del ejercicio. En cada período: lo real (mayor del ERP), lo proyectado y el desvío.

    python -X utf8 -m tesoreria.caja_multiescala            -> datos/tesoreria_multiescala/caja_multiescala.json
    GET /api/tesoreria/multiescala?escala=dia|semana|mes|trimestre|anio&desde=&hasta=

De dónde sale cada cosa
  LO REAL      el mayor de las cuentas de caja y bancos, renglón por renglón, repartido entre las otras cuentas del asiento (la
               misma consulta que el cash flow directo, `directo_real`, con dos cambios: sin la cartera de valores y SIN EL
               ASIENTO DE APERTURA, que el directo cuenta como movimiento del 01/07). Cuentas en pesos al dólar BNA divisa
               de Clarion del día (monedas_cotiza, IdMoneda 2, fila del día); cuentas en dólares a su importe en dólares.
               La revaluación de los saldos en pesos por el cambio del día queda en su propia fila, así el saldo real de
               cada día es exactamente el mayor valuado al BNA de ese día.
  PROYECTADO   la «Caja por causa» (caja_causal.calcular) de la foto del día, hasta el 30/06/2027, sin corrimientos por
               liquidez (muestra la necesidad; la fase 6 decide cómo cubrirla). La deuda bancaria NO sale de
               pbi_deuda_financiera (incompleta): sale del cronograma validado contra el mayor (`deuda_cronograma`).
               Los conceptos agregados de la caja por causa se abren con claves medidas en lo real (ver `reparto`).
  PROYECTADO DE UN DÍA PASADO   la última proyección congelada ANTES de ese día (`datos/tesoreria_multiescala/proy_*.json`,
               una por foto; la primera es la caja por causa congelada el 08/11 sobre la foto del 07/11). Antes no había
               proyección congelada: el desvío queda vacío, no se inventa.

Cuadre: todo se guarda en centavos enteros por día; las escalas suman los días, así cuadran al centavo por construcción. El
real se coteja contra el mayor de Clarion por cuenta y por mes (pesos y dólares) en `cuadre_mayor`.
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
from collections import defaultdict

RAIZ = pathlib.Path(__file__).resolve().parents[1]
DIR = RAIZ / "datos" / "tesoreria_multiescala"
SALIDA = DIR / "caja_multiescala.json"
DIR_EST = RAIZ / "datos" / "tesoreria_estimaciones"

EJ_INI, EJ_FIN = dt.date(2026, 7, 1), dt.date(2027, 6, 30)
HIST_INI = dt.date(2025, 7, 1)        # un ejercicio atrás: claves de reparto (mismo mes del año anterior)
CORTEVA = ("1", "37", "7678")         # financiamiento/medir.py
# disponible = caja, bancos, fondos a rendir y FCI. Los FCI se suscriben y rescatan por las cuentas comitentes
# (Galicia comitente 1.1.01.02.003.001: ≈ 24 M USD de movimiento jul–nov 2026); 1.1.02.01.000.001 es la cuenta de FCI del plan.
CUENTAS_FCI = ("1.1.01.02.003", "1.1.01.02.004", "1.1.02.01.000.001")
CUENTAS_CAJA = ("1.1.01.01.001", "1.1.01.01.007", "1.1.01.02.001", "1.1.01.02.002", "1.1.01.03") + CUENTAS_FCI

# ------------------------------------------------------------------ filas
FILAS = [
    # id, grupo, nombre
    ("cob_insumos", "Cobros", "Cobros de clientes · Insumos (fito, fertilizantes, semillas, varios)"),
    ("cob_combustibles", "Cobros", "Cobros de clientes · Combustibles"),
    ("cob_servicios", "Cobros", "Cobros de clientes · Servicios (fletes, DESAT, drones)"),
    ("cob_granos", "Cobros", "Granos a cobrar, neto (liquidaciones de corredores y certificados, menos aforos y ajustes)"),
    ("chq_terceros", "Cobros", "Cheques y cupones de terceros acreditados (depósitos)"),
    ("prov_corteva", "Proveedores", "Proveedores · Corteva (transferencias)"),
    ("prov_otros", "Proveedores", "Proveedores · resto (transferencias)"),
    ("prov_cheques", "Proveedores", "Cheques propios debitados"),
    ("gra_pagar", "Granos", "Granos · pagos a productores"),
    ("sueldos", "Estructura", "Sueldos"),
    ("cargas", "Estructura", "Cargas sociales y aportes (F.931, SUSS, gremiales)"),
    ("imp_iva", "Impuestos", "IVA"),
    ("imp_ganancias", "Impuestos", "Ganancias (anticipos, saldo y retenciones)"),
    ("imp_iibb_cm", "Impuestos", "Ingresos brutos · Convenio Multilateral"),
    ("imp_iibb_agente", "Impuestos", "Ingresos brutos · retenciones y percepciones como agente"),
    ("imp_otros", "Impuestos", "Otros impuestos (débitos y créditos, municipales, sellos, bienes personales)"),
    ("gastos", "Estructura", "Gastos pagados por caja y banco"),
    ("fin_capital", "Bancos", "Préstamos bancarios · capital (altas + / pagos −)"),
    ("fin_capital_tasa0", "Bancos", "Préstamos a tasa 0 · capital"),
    ("fin_intereses", "Bancos", "Préstamos bancarios · intereses y gastos de financiación"),
    ("coberturas_a3", "Inversiones", "Coberturas A3 (márgenes y garantías)"),
    ("rend_fci", "Inversiones", "Rendimiento de FCI y comitentes (resultado por tenencia y gastos)"),
    ("inversiones", "Inversiones", "Otras inversiones (Wetpampean, LS, plazos fijos, bonos)"),
    ("otros", "Otros", "Otros movimientos"),
    ("internos", "Otros", "Movimientos entre cuentas propias y compra/venta de dólares (neto)"),
    ("dif_cambio", "Otros", "Diferencia de cambio sobre los saldos en pesos (BNA del día)"),
]
IDS = [f[0] for f in FILAS]
NOMBRE = {f[0]: f[2] for f in FILAS}
GRUPO = {f[0]: f[1] for f in FILAS}
UN_COBRO = ("cob_insumos", "cob_combustibles", "cob_servicios")
IMPUESTOS = ("imp_iva", "imp_ganancias", "imp_iibb_cm", "imp_iibb_agente", "imp_otros", "cargas")


def _d(s) -> dt.date:
    return s if isinstance(s, dt.date) else dt.date.fromisoformat(str(s)[:10])


def _dias(a: dt.date, b: dt.date) -> list[str]:
    return [(a + dt.timedelta(days=i)).isoformat() for i in range((b - a).days + 1)]


def _cfg_caja_minima() -> float:
    try:
        import config
        return float(config.CAJA_MINIMA)
    except Exception:
        return 2_950_000.0


# ------------------------------------------------------------------ lo real (Clarion)
def _sql_real() -> str:
    from . import fuentes
    q = fuentes.leer_consultas()["directo_real"]
    a = "a.Tipo<>'0' AND i.Fecha>='{desde}'"
    b = "p.CodCuenta LIKE '1.1.01.01.002%' OR "
    if a not in q or b not in q:
        raise RuntimeError("La consulta directo_real cambió: revisar caja_multiescala._sql_real")
    q = q.replace(a, "a.Tipo<>'0' AND a.Concepto NOT LIKE 'APERTURA EJERCICIO%' AND i.Fecha>='{desde}'", 1)
    q = q.replace(b, "", 1)             # la primera aparición es la lista de cuentas propias (cbl): sin la cartera
    # los FCI (cuentas comitentes y de FCI) son disponible: cuentas propias y, como contrapartida, movimiento interno
    fci = "".join(f" OR p.CodCuenta LIKE '{c}%'" for c in CUENTAS_FCI)
    c1, c2 = "LIKE '1.1.01.03%')),", "LIKE '1.1.01.03%') THEN 'INT'"
    if c1 not in q or c2 not in q:
        raise RuntimeError("La consulta directo_real cambió: revisar caja_multiescala._sql_real (FCI)")
    q = q.replace(c1, "LIKE '1.1.01.03%'" + fci + ")),", 1)
    return q.replace(c2, "LIKE '1.1.01.03%'" + fci + ") THEN 'INT'", 1)


SQL_TC = "SELECT DATE_FORMAT(Fecha_Cotiza,'%Y-%m-%d') f, Cotizacion tc FROM monedas_cotiza WHERE IdMoneda=2 AND Fecha_Cotiza>='{desde}' AND Fecha_Cotiza<='{hasta}'"
SQL_PLAN_USD = "SELECT CodCuenta cod, Descripcion des FROM plan_cuentas WHERE CodCuenta LIKE '1.1.01%'"
SQL_INTERES = ("SELECT CodCuenta cod FROM plan_cuentas WHERE CodCuenta LIKE '5.%' AND (Descripcion LIKE '%INTERES%' OR CodCuenta LIKE '5.1.01.07%') "
               "AND Descripcion NOT LIKE '%COBRAD%'")
COND_CAJA = " OR ".join(f"p.CodCuenta LIKE '{c}%'" for c in CUENTAS_CAJA)
SQL_APERTURA = ("SELECT p.CodCuenta cod, SUM(i.Debe-i.Haber) ars, SUM(i.ImporteM2DB-i.ImporteM2CR) usd FROM asientos a JOIN asientos_items i "
                "ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta WHERE a.IdStatus IN (2,4) AND a.Concepto LIKE "
                "'APERTURA EJERCICIO {ej}%' AND (" + COND_CAJA + ") GROUP BY p.CodCuenta")
SQL_MAYOR_DIA = ("SELECT DATE_FORMAT(i.Fecha,'%Y-%m-%d') f, p.CodCuenta cod, SUM(i.Debe-i.Haber) ars, SUM(i.ImporteM2DB-i.ImporteM2CR) usd "
                 "FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta "
                 "WHERE a.IdStatus IN (2,4) AND a.Tipo<>'0' AND a.Concepto NOT LIKE 'APERTURA EJERCICIO%' AND i.Fecha>='{desde}' "
                 "AND i.Fecha<='{hasta}' AND (" + COND_CAJA + ") GROUP BY 1,2")
# lo que cada cliente compró en el ejercicio: clave para abrir sus cobros por unidad de negocio
SQL_MIX = """SELECT YEAR(c.Fecha)+(MONTH(c.Fecha)>=7) ej, c.IdCliente cli,
 SUM(CASE WHEN i.IdArticulo<>0 AND i.Rubro<>5 THEN i.Cantidad*CASE WHEN c.IdMoneda=2 THEN i.ImporteUnitarioM2 ELSE i.ImporteUnitario/NULLIF(i.CotizacionM2,0) END ELSE 0 END) ins,
 SUM(CASE WHEN i.IdArticulo<>0 AND i.Rubro=5 THEN i.Cantidad*CASE WHEN c.IdMoneda=2 THEN i.ImporteUnitarioM2 ELSE i.ImporteUnitario/NULLIF(i.CotizacionM2,0) END ELSE 0 END) comb,
 SUM(CASE WHEN i.IdArticulo=0 AND c.TipoCbte='FC' THEN i.Cantidad*CASE WHEN c.IdMoneda=2 THEN i.ImporteUnitarioM2 ELSE i.ImporteUnitario/NULLIF(i.CotizacionM2,0) END ELSE 0 END) serv
FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
WHERE c.IDStatus<>0 AND c.TipoCbte IN ('FC','NC') AND c.IdCliente>0 AND c.Fecha>='{desde}' GROUP BY 1,2"""
SQL_DEUDA_PBI = ("SELECT Acreedor acr, Importe imp, Instrumento ins, DATE_FORMAT(FechaVto,'%Y-%m-%d') vto, Tasa tasa, "
                 "DATE_FORMAT(Fecha_hasta,'%Y-%m-%d') corte FROM pbi_deuda_financiera WHERE Fecha_hasta=(SELECT MAX(Fecha_hasta) FROM pbi_deuda_financiera)")
SQL_DEUDA_MAYOR = ("SELECT p.CodCuenta cod, MAX(p.Descripcion) des, SUM(i.Debe-i.Haber) ars, SUM(i.ImporteM2DB-i.ImporteM2CR) usd FROM asientos a "
                   "JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta WHERE a.IdStatus IN (2,4) "
                   "AND a.Tipo<>'0' AND i.Fecha>='2026-07-01' AND (p.CodCuenta LIKE '2.1.01.04%' OR p.CodCuenta LIKE '2.2.01%') GROUP BY p.CodCuenta")
SQL_DEUDA_ALTAS = ("SELECT DATE_FORMAT(i.Fecha,'%Y-%m-%d') f, p.CodCuenta cod, SUM(i.ImporteM2DB-i.ImporteM2CR) usd, SUM(i.Debe-i.Haber) ars FROM asientos a "
                   "JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta WHERE a.IdStatus IN (2,4) "
                   "AND a.Tipo<>'0' AND a.Concepto NOT LIKE 'APERTURA EJERCICIO%' AND i.Fecha>='2025-07-01' AND p.CodCuenta LIKE '2.1.01.04.001%' GROUP BY 1,2")
# saldos del mayor de las partidas que la proyección vieja tenía «EN REVISIÓN» (anclados en la apertura del EJ27)
SQL_SALDOS_VALIDAR = """SELECT CASE
  WHEN p.CodCuenta LIKE '1.1.03.01.001.002%' OR p.CodCuenta LIKE '1.1.03.01.001.003%' OR p.CodCuenta LIKE '1.1.03.01.001.007%' THEN 'granos_cobrar'
  WHEN p.CodCuenta LIKE '1.1.03.01%' THEN 'deudores'
  WHEN p.CodCuenta LIKE '1.1.01.01.002%' THEN 'cheques_cartera'
  WHEN p.CodCuenta LIKE '1.1.01.01.003%' THEN 'cer'
  WHEN p.CodCuenta LIKE '2.1.01.01.004.005%' THEN 'cheques_propios'
  WHEN p.CodCuenta LIKE '2.1.01.01.001.003%' OR p.CodCuenta LIKE '2.1.01.01.001.006%' OR p.CodCuenta LIKE '2.1.01.01.004.002%' THEN 'granos_pagar'
  WHEN p.CodCuenta LIKE '2.1.01.01%' THEN 'proveedores'
  WHEN p.CodCuenta LIKE '2.1.01.04%' OR p.CodCuenta LIKE '2.2.01%' THEN 'prestamos'
  ELSE 'otro' END k, SUM(i.Debe-i.Haber) ars, SUM(i.ImporteM2DB-i.ImporteM2CR) usd
FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
WHERE a.IdStatus IN (2,4) AND a.Tipo<>'0' AND i.Fecha>='2026-07-01' AND i.Fecha<='{hasta}'
  AND (p.CodCuenta LIKE '1.1.03.01%' OR p.CodCuenta LIKE '1.1.01.01.002%' OR p.CodCuenta LIKE '1.1.01.01.003%' OR p.CodCuenta LIKE '2.1.01.01%'
       OR p.CodCuenta LIKE '2.1.01.04%' OR p.CodCuenta LIKE '2.2.01%') GROUP BY 1"""


def _es_usd(cod: str, plan: dict) -> bool:
    cod = str(cod)
    return cod.startswith("1.1.01.02.002") or any(k in str(plan.get(cod, "")).upper() for k in ("U$S", "U$D", "USD", "DOLAR", "DÓLAR"))


def _tc_por_dia(filas, a: dt.date, b: dt.date) -> dict:
    """Dólar BNA divisa de Clarion por día; si falta un día, el último disponible."""
    tc = {r["f"]: float(r["tc"]) for r in filas if r.get("tc")}
    out, ult = {}, None
    for f in sorted(tc):
        if f < a.isoformat():
            ult = tc[f]
    for d in _dias(a, b):
        ult = tc.get(d, ult)
        out[d] = ult
    return out


def leer_clarion(hasta: dt.date) -> dict:
    """Todo lo que el módulo necesita de Clarion (sólo SELECT), agregado en SQL."""
    import db
    q = _sql_real()
    real = []
    with db.Sesion() as s:
        ini = HIST_INI
        while ini <= hasta:
            fin = min(hasta, ini + dt.timedelta(days=60))
            real += s.filas(q.replace("{desde}", ini.isoformat()).replace("{hasta}", fin.isoformat()))
            ini = fin + dt.timedelta(days=1)
        r = {
            "real": [{"f": x["f"], "cod": x["cod"], "fam": x["fam"], "sub": str(x["sub"] or ""), "ars": float(x["neto_ars"] or 0),
                      "usd": float(x["neto_usd"] or 0)} for x in real],
            "tc": s.filas(SQL_TC.replace("{desde}", (HIST_INI - dt.timedelta(days=15)).isoformat()).replace("{hasta}", EJ_FIN.isoformat())),
            "plan": {x["cod"]: x["des"] for x in s.filas(SQL_PLAN_USD)},
            "interes": [x["cod"] for x in s.filas(SQL_INTERES)],
            "apertura": s.filas(SQL_APERTURA.replace("{ej}", "2027")),
            "apertura_ej26": s.filas(SQL_APERTURA.replace("{ej}", "2026")),
            "mayor_dia": s.filas(SQL_MAYOR_DIA.replace("{desde}", HIST_INI.isoformat()).replace("{hasta}", hasta.isoformat())),
            "mix": s.filas(SQL_MIX.replace("{desde}", "2024-07-01")),
            "deuda_pbi": s.filas(SQL_DEUDA_PBI),
            "deuda_mayor": s.filas(SQL_DEUDA_MAYOR),
            "deuda_altas": s.filas(SQL_DEUDA_ALTAS),
            "saldos_validar": s.filas(SQL_SALDOS_VALIDAR.replace("{hasta}", hasta.isoformat())),
        }
    for k in ("apertura", "apertura_ej26", "mayor_dia", "deuda_mayor", "deuda_altas", "saldos_validar"):
        for x in r[k]:
            for c in ("ars", "usd"):
                if c in x:
                    x[c] = float(x[c] or 0)
    for x in r["mix"]:
        for c in ("ins", "comb", "serv"):
            x[c] = float(x[c] or 0)
        x["ej"], x["cli"] = int(x["ej"]), str(int(x["cli"]))
    for x in r["deuda_pbi"]:
        x["imp"], x["tasa"] = float(x["imp"] or 0), float(x["tasa"] or 0)
    return r


# ------------------------------------------------------------------ clasificación de lo real
class Clave:
    """Claves de reparto medidas en el ERP."""

    def __init__(self, R: dict):
        self.interes = set(R["interes"])
        self.mix = defaultdict(dict)                    # ej -> cli -> (ins, comb, serv)
        glob = defaultdict(lambda: [0.0, 0.0, 0.0])
        for x in R["mix"]:
            v = [max(0.0, x["ins"]), max(0.0, x["comb"]), max(0.0, x["serv"])]
            if sum(v) > 0:
                self.mix[x["ej"]][x["cli"]] = v
                g = glob[x["ej"]]
                for i in range(3):
                    g[i] += v[i]
        self.glob = {ej: [a / (sum(v) or 1) for a in v] for ej, v in glob.items()}

    @staticmethod
    def ej(f: str) -> int:
        return int(f[:4]) + (int(f[5:7]) >= 7)

    def un_cliente(self, f: str, sub: str):
        ej = self.ej(f)
        g = self.glob.get(ej) or self.glob.get(ej - 1) or [1.0, 0.0, 0.0]
        if sub.startswith("C"):
            cli = sub[1:]
            v = self.mix.get(ej, {}).get(cli) or self.mix.get(ej - 1, {}).get(cli)
            if v and sum(v) > 0:
                t = sum(v)
                return [a / t for a in v], "cliente"
        return g, "global"

    def fila(self, fam: str, sub: str, cod_cta: str = "") -> str:
        a = sub[1:] if sub.startswith("A") else ""
        if fam in ("GC", "CER"):
            return "cob_granos"
        if fam in ("VALC", "VALR"):
            return "chq_terceros"
        if fam == "PRO":
            return "prov_corteva" if sub.startswith("P") and sub[1:] in CORTEVA else "prov_otros"
        if fam == "CPR":
            return "prov_cheques"
        if fam == "GP":
            return "gra_pagar"
        if fam == "SUE":
            return "sueldos"
        if fam == "FIS":
            if a.startswith("2.1.01.02.001"):
                return "imp_iva"
            if a.startswith("2.1.01.02.002"):
                return "imp_ganancias"
            if a.startswith("2.1.01.02.003.007"):
                return "imp_iibb_cm"
            if a.startswith("2.1.01.02.003"):
                return "imp_iibb_agente"
            if a.startswith("2.1.01.02.004") or a.startswith("2.1.01.02.007"):
                return "cargas"
            return "imp_otros"
        if fam == "FIN":
            return "fin_intereses" if a.startswith("2.1.01.04.004") else "fin_capital"
        if fam == "GAS":
            if a in self.interes:
                return "fin_intereses"
            if a.startswith("5.1.01.09.005"):
                return "imp_otros"           # impuesto a los débitos y créditos bancarios
            return "gastos"
        if fam == "INV":
            return "coberturas_a3" if a.startswith("1.1.02.01.000.004") else "inversiones"
        if fam == "OTR" and a.startswith("1.2.05"):
            return "coberturas_a3"           # garantía ROFEX/A3
        if fam == "INT":
            return "internos"
        if fam in ("CLI", "VALT", "VTA"):
            return "UN"
        return "otros"


def _tasa0_reales(R: dict, altas: list) -> set:
    """(fecha, cuenta) de los movimientos de préstamos que corresponden a instrumentos a tasa 0 de pbi_deuda_financiera:
    mismo importe (± 3 %) y alta un año antes del vencimiento (± 45 días) o pago el día del vencimiento (± 7 días)."""
    t0 = [x for x in R["deuda_pbi"] if x["tasa"] == 0 and x["imp"] >= 50]
    nombres = {m["cod"]: str(m["des"] or "").upper() for m in R["deuda_mayor"]}
    out = set()
    for m in altas:
        u = abs(m["usd"])
        for x in t0:
            acr = str(x["acr"] or "").upper().split()[0] if x.get("acr") else ""
            if not acr or acr not in nombres.get(m["cod"], ""):      # mismo banco (cuenta del préstamo)
                continue
            imp, v = x["imp"] * 1000, _d(x["vto"])
            if abs(u - imp) > 0.03 * imp:
                continue
            f = _d(m["f"])
            if abs((f - (v - dt.timedelta(days=365))).days) <= 45 or abs((f - v).days) <= 7:
                out.add((m["f"], m["cod"]))
    return out


def real_diario(R: dict, hasta: dt.date) -> dict:
    """Real por fila y día en centavos (USD al BNA divisa del día), desde HIST_INI hasta `hasta`, con la diferencia de cambio
    que hace que el saldo de cada día sea el mayor valuado al BNA de ese día."""
    K = Clave(R)
    tc = _tc_por_dia(R["tc"], HIST_INI - dt.timedelta(days=1), EJ_FIN)
    plan = R["plan"]
    t0 = _tasa0_reales(R, R["deuda_altas"])
    cent = defaultdict(lambda: defaultdict(float))
    con_un = {"cliente": 0.0, "global": 0.0}
    for x in R["real"]:
        f = x["f"]
        if f > hasta.isoformat():
            continue
        usd = x["usd"] if _es_usd(x["cod"], plan) else x["ars"] / tc[f]
        fila = K.fila(x["fam"], x["sub"])
        if x["cod"].startswith(CUENTAS_FCI) and x["fam"] in ("VTA", "GAS", "OTR"):
            fila = "rend_fci"                # un FCI contra resultados (tenencia, comisiones): su rendimiento
        if fila == "fin_capital" and (f, x["sub"][1:]) in t0:
            fila = "fin_capital_tasa0"
        if fila == "UN":
            w, como = K.un_cliente(f, x["sub"])
            con_un[como] += usd
            for i, fid in enumerate(UN_COBRO):
                cent[fid][f] += usd * w[i]
        else:
            cent[fila][f] += usd
    # saldos del mayor por día (pesos y dólares por cuenta), valuados al BNA del día
    def saldos(apertura, desde):
        ars_p, usd_u = 0.0, 0.0
        for a in apertura:
            if _es_usd(a["cod"], plan):
                usd_u += a["usd"]
            else:
                ars_p += a["ars"]
        mov = defaultdict(lambda: [0.0, 0.0])
        for m in R["mayor_dia"]:
            if m["f"] >= desde.isoformat():
                k = mov[m["f"]]
                if _es_usd(m["cod"], plan):
                    k[1] += m["usd"]
                else:
                    k[0] += m["ars"]
        return ars_p, usd_u, mov
    out = {fid: {} for fid in IDS}
    saldo = {}
    for apertura, desde, h in ((R["apertura_ej26"], HIST_INI, min(hasta, EJ_INI - dt.timedelta(days=1))), (R["apertura"], EJ_INI, hasta)):
        if desde > h:
            continue
        ars_p, usd_u, mov = saldos(apertura, desde)
        d0 = (desde - dt.timedelta(days=1)).isoformat()
        tc0 = tc.get(desde.isoformat())          # la fila del día 1 = cierre divisa del último día hábil (criterio de contabilidad)
        s_prev = round((ars_p / tc0 + usd_u) * 100)
        saldo[d0] = s_prev
        for d in _dias(desde, h):
            m = mov.get(d, [0.0, 0.0])
            ars_p += m[0]
            usd_u += m[1]
            objetivo = round((ars_p / tc[d] + usd_u) * 100)
            flu = 0
            for fid in IDS:
                if fid == "dif_cambio":
                    continue
                v = round(cent[fid].get(d, 0.0) * 100)
                if v:
                    out[fid][d] = v
                flu += v
            dc = objetivo - s_prev - flu
            if dc:
                out["dif_cambio"][d] = dc
            saldo[d] = objetivo
            s_prev = objetivo
    return {"filas": out, "saldo": saldo, "tc": tc, "un_cobros": {k: round(v) for k, v in con_un.items()},
            "tasa0_movimientos": sorted(f"{a} {b}" for a, b in t0)}


# ------------------------------------------------------------------ cuadre contra el mayor
def cuadre_mayor(R: dict, RD: dict, hasta: dt.date) -> dict:
    """Por mes: el real repartido (directo) contra el mayor de Clarion de las mismas cuentas, en pesos (cuentas en pesos) y en
    dólares (cuentas en dólares), y el saldo real valuado contra el mayor al BNA. Meses cerrados = anteriores al mes de hoy."""
    plan = R["plan"]
    rep = defaultdict(lambda: [0.0, 0.0])
    for x in R["real"]:
        if x["f"] < EJ_INI.isoformat() or x["f"] > hasta.isoformat():
            continue
        k = rep[x["f"][:7]]
        if _es_usd(x["cod"], plan):
            k[1] += x["usd"]
        else:
            k[0] += x["ars"]
    may = defaultdict(lambda: [0.0, 0.0])
    for m in R["mayor_dia"]:
        if m["f"] < EJ_INI.isoformat():
            continue
        k = may[m["f"][:7]]
        if _es_usd(m["cod"], plan):
            k[1] += m["usd"]
        else:
            k[0] += m["ars"]
    meses = []
    mes_hoy = hasta.isoformat()[:7]
    for ym in sorted(set(rep) | set(may)):
        fin_mes = min(hasta, (dt.date(int(ym[:4]) + (ym[5:7] == "12"), int(ym[5:7]) % 12 + 1, 1) - dt.timedelta(days=1)))
        meses.append({"mes": ym, "cerrado": ym < mes_hoy,
                      "directo_ars_cuentas_pesos": round(rep[ym][0], 2), "mayor_ars_cuentas_pesos": round(may[ym][0], 2),
                      "dif_ars": round(rep[ym][0] - may[ym][0], 2),
                      "directo_usd_cuentas_dolares": round(rep[ym][1], 2), "mayor_usd_cuentas_dolares": round(may[ym][1], 2),
                      "dif_usd": round(rep[ym][1] - may[ym][1], 2),
                      "saldo_real_fin_mes_usd": round(RD["saldo"].get(fin_mes.isoformat(), 0) / 100, 2)})
    return {"meses": meses, "criterio": "Asientos en estado 2 o 4, sin el de cierre (Tipo '0') ni el de apertura; cuentas "
            + ", ".join(CUENTAS_CAJA) + ". La diferencia esperada es sólo el redondeo a centavos de cada renglón repartido."}


# ------------------------------------------------------------------ deuda bancaria: cronograma validado
def deuda_cronograma(R: dict, foto: str) -> dict:
    """Cronograma de capital e intereses del EJ27 desde pbi_deuda_financiera (en miles: × 1000), costo_financiamiento.json y
    los préstamos del mayor que la tabla no tiene. Sin renovaciones (cada vencimiento sale de la caja)."""
    import config
    pbi = R["deuda_pbi"]
    corte = pbi[0]["corte"] if pbi else None
    inst, interes_dev = [], []
    for x in pbi:
        imp = x["imp"] * 1000
        if x["imp"] < 50:            # renglones chicos = interés devengado al corte (p. ej. 9,76 = 0,5 M × 7,75 % × 92 días)
            interes_dev.append({"acreedor": x["acr"], "usd": imp, "vto": x["vto"], "fuente": f"pbi_deuda_financiera al {corte}"})
        else:
            inst.append({"acreedor": x["acr"], "instrumento": x["ins"], "usd": imp, "tasa": x["tasa"] / 100, "vto": x["vto"],
                         "desde_interes": corte, "fuente": f"pbi_deuda_financiera al {corte}"})
    # préstamos del mayor posteriores al corte que la tabla no tiene (altas = haber en 2.1.01.04.001)
    nombres = {m["cod"]: m["des"] for m in R["deuda_mayor"]}
    faltan = []
    for m in R["deuda_altas"]:
        if corte and m["f"] > corte and m["usd"] < -50_000:
            faltan.append(m)
    sup = []
    for m in faltan:
        des = str(nombres.get(m["cod"], m["cod"]))
        usd = -m["usd"]
        if "SUPERVIELLE" in des.upper():
            v, t, nota = (_d(m["f"]) + dt.timedelta(days=365)).isoformat(), float(config.KD_BANCO), (
                "Vencimiento y tasa no cargados en la base: se supone 12 meses (como los dos préstamos Supervielle de jul-25) y la "
                f"tasa efectiva de la cartera ({config.KD_BANCO:.2%}).")
        else:
            v, t, nota = (_d(m["f"]) + dt.timedelta(days=180)).isoformat(), float(config.KD_BANCO), (
                "Vencimiento y tasa no cargados en la base: se supone 180 días y la tasa efectiva de la cartera.")
        inst.append({"acreedor": des.replace("PRESTAMO ", "").title(), "instrumento": "PRESTAMO", "usd": usd, "tasa": t, "vto": v,
                     "desde_interes": m["f"], "fuente": f"mayor {m['cod']} alta del {m['f']}", "supuesto": nota})
        sup.append(nota)
    mov = defaultdict(lambda: defaultdict(float))
    hoy = _d(foto)
    for x in inst:
        v = _d(x["vto"])
        dias_int = max(0, (v - _d(x["desde_interes"])).days)
        intr = x["usd"] * x["tasa"] * dias_int / 365
        x["interes_al_vto"] = round(intr, 2)
        if hoy <= v <= EJ_FIN:
            mov["fin_capital_tasa0" if x["tasa"] == 0 else "fin_capital"][v.isoformat()] -= x["usd"]
            if intr:
                mov["fin_intereses"][v.isoformat()] -= intr
    for x in interes_dev:
        v = _d(x["vto"])
        if hoy <= v <= EJ_FIN:
            mov["fin_intereses"][v.isoformat()] -= x["usd"]
    # control contra el mayor de préstamos (2.1.01.04.001, saldo desde la apertura del EJ27)
    saldo_mayor = -sum(m["usd"] for m in R["deuda_mayor"] if m["cod"].startswith("2.1.01.04.001"))
    total_inst = sum(x["usd"] for x in inst)
    return {"instrumentos": inst, "interes_devengado": interes_dev, "movimientos": {k: dict(v) for k, v in mov.items()},
            "control": {"saldo_mayor_usd": round(saldo_mayor, 2), "cronograma_usd": round(total_inst, 2),
                        "pbi_usd": round(sum(x["imp"] * 1000 for x in pbi if x["imp"] >= 50), 2),
                        "dif_cronograma_mayor_usd": round(total_inst - saldo_mayor, 2),
                        "por_cuenta": [{"cuenta": m["cod"], "nombre": m["des"], "usd": round(-m["usd"], 2)} for m in R["deuda_mayor"]
                                       if abs(m["usd"]) > 1000]},
            "supuestos": sup + ["Sin renovaciones: cada vencimiento de capital sale de la caja el día que vence.",
                                "Interés al vencimiento = interés devengado al corte de la tabla + saldo × tasa × días hasta el vencimiento / 365."]}


# ------------------------------------------------------------------ claves de reparto de la proyección
def claves_reparto(RD: dict, hoy: dt.date) -> dict:
    """Pesos medidos en lo real para abrir los conceptos agregados de la caja por causa. Por mes calendario: el mismo mes del
    ejercicio anterior; si no hay, los últimos 12 meses."""
    F = RD["filas"]

    def suma(ids, desde, hasta):
        return {i: sum(v for d, v in F[i].items() if desde <= d <= hasta) for i in ids}

    h12 = ((hoy - dt.timedelta(days=365)).isoformat(), (hoy - dt.timedelta(days=1)).isoformat())
    grupos = {"cobro_un": UN_COBRO, "cobro_nuevo": UN_COBRO + ("cob_granos",), "pago_nuevo": ("prov_corteva", "prov_otros", "gra_pagar"),
              "impuestos": IMPUESTOS}
    out = {}
    for g, ids in grupos.items():
        base = suma(ids, *h12)
        tb = sum(base.values())
        out[g] = {"12m": {i: (v / tb if tb else 1 / len(ids)) for i, v in base.items()}, "mes": {}}
        for m in range(1, 13):
            ym_ly = f"{2025 + (m >= 7)}-{m:02d}"           # mismo mes del EJ26
            fin = (dt.date(int(ym_ly[:4]) + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)).isoformat()
            s = suma(ids, ym_ly + "-01", fin)
            t = sum(s.values())
            if t and all(v * t >= 0 for v in s.values()):
                out[g]["mes"][f"{m:02d}"] = {i: v / t for i, v in s.items()}
    gas = sum(F["gastos"].get(d, 0) for d in F["gastos"] if h12[0] <= d <= h12[1])
    intr = sum(F["fin_intereses"].get(d, 0) for d in F["fin_intereses"] if h12[0] <= d <= h12[1])
    out["interes_en_gastos"] = (intr / (gas + intr)) if (gas + intr) else 0.0
    out["nota"] = ("cobro_un abre las transferencias de facturas emitidas; cobro_nuevo las de ventas nuevas (incluye granos); "
                   "pago_nuevo las compras nuevas (Corteva, resto, productores); impuestos el concepto impuestos + cargas. "
                   "interes_en_gastos: parte de los gastos históricos que eran intereses (se descuenta de gastos porque los "
                   "intereses salen del cronograma de deuda).")
    return out


def _pesos(cl: dict, grupo: str, d: str) -> dict:
    g = cl[grupo]
    return g["mes"].get(d[5:7]) or g["12m"]


def proyeccion_desde_causal(filas_causal: list, cl: dict, deuda: dict | None, desde: str, hasta: str, nombres_corteva=()) -> dict:
    """Abre la caja por causa (filas con id y dias) en las filas de este módulo. Devuelve {fila: {día: centavos}}."""
    out = defaultdict(lambda: defaultdict(float))
    ncor = {str(n).upper() for n in nombres_corteva}

    def poner(fid, d, v):
        if desde <= d <= hasta and v:
            out[fid][d] += v

    for f in filas_causal:
        cid = f["id"]
        if not f.get("banco", True):
            continue
        dias = f.get("dias") or {}
        if cid in ("cob_banco",):
            for d, v in dias.items():
                for fid, w in _pesos(cl, "cobro_un", d).items():
                    poner(fid, d, v * w)
        elif cid == "vta_nueva":
            for d, v in dias.items():
                for fid, w in _pesos(cl, "cobro_nuevo", d).items():
                    poner(fid, d, v * w)
        elif cid == "granos":
            for d, v in dias.items():
                poner("cob_granos", d, v)
        elif cid in ("cob_cheque_dep", "cartera_dep", "vta_nueva_chq"):
            for d, v in dias.items():
                poner("chq_terceros", d, v)
        elif cid == "prov_transf":
            hijos = f.get("hijos")
            if hijos:
                for g in hijos:
                    fid = "prov_corteva" if any(n in str(g.get("nombre", "")).upper() for n in ncor) or "CORTEVA" in str(g.get("nombre", "")).upper() else "prov_otros"
                    for d, v in (g.get("dias") or {}).items():
                        poner(fid, d, v)
            else:
                for d, v in dias.items():
                    poner("prov_otros", d, v)
        elif cid == "cpra_nueva":
            for d, v in dias.items():
                for fid, w in _pesos(cl, "pago_nuevo", d).items():
                    poner(fid, d, v * w)
        elif cid in ("prov_cheque", "chp", "cpra_nueva_chp"):
            for d, v in dias.items():
                poner("prov_cheques", d, v)
        elif cid == "deuda":
            if deuda is None:                      # proyección vieja: se muestra como se proyectó
                for d, v in dias.items():
                    poner("fin_capital", d, v)
        elif cid == "sue":
            for d, v in dias.items():
                poner("sueldos", d, v)
        elif cid == "fis":
            for d, v in dias.items():
                for fid, w in _pesos(cl, "impuestos", d).items():
                    poner(fid, d, v * w)
        elif cid == "gas":
            k = 1 - (cl.get("interes_en_gastos") or 0.0)
            for d, v in dias.items():
                poner("gastos", d, v * k)
        elif cid == "otr":
            for d, v in dias.items():
                poner("otros", d, v)
    if deuda:
        for fid, dd in deuda["movimientos"].items():
            for d, v in dd.items():
                poner(fid, d, v)
    return {fid: {d: round(v * 100) for d, v in dd.items() if round(v * 100)} for fid, dd in out.items()}


# ------------------------------------------------------------------ proyecciones congeladas
def _guardar_proy(foto: str, filas: dict, saldo_ini_cent: int, meta: dict):
    DIR.mkdir(parents=True, exist_ok=True)
    p = DIR / f"proy_{foto}.json"
    p.write_text(json.dumps({"foto": foto, "hecha": dt.datetime.now().isoformat(timespec="seconds"), "saldo_inicial_cent": saldo_ini_cent,
                             "filas": filas, **meta}, ensure_ascii=False), encoding="utf-8")


def _congeladas() -> list:
    out = []
    for p in sorted(DIR.glob("proy_*.json")):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            pass
    return sorted(out, key=lambda x: x["foto"])


def _importar_causal_congelada(cl: dict, RD: dict):
    """La caja por causa congelada el 08/11 (foto del 07/11, v3) es la primera proyección contra la que se mide lo real."""
    p = DIR_EST / "causal_20261108_a_jun27_v3.json"
    if not p.exists() or (DIR / "proy_2026-11-07.json").exists():
        return
    E = json.loads(p.read_text(encoding="utf-8"))
    filas = proyeccion_desde_causal(E["filas"], cl, None, E["foto"], EJ_FIN.isoformat())
    d0 = (_d(E["foto"]) - dt.timedelta(days=1)).isoformat()
    _guardar_proy(E["foto"], filas, RD["saldo"].get(d0, 0), {"origen": str(p.name), "deuda": "pbi_deuda_financiera (como se proyectó)"})


# ------------------------------------------------------------------ armado
def construir(clarion: dict | None = None, guardar: bool = True) -> dict:
    from . import caja_causal as CC, servicio as S
    foto = S.ultima_foto()
    if not foto:
        raise RuntimeError("No hay foto de Tesorería: tocá «Actualizar» en Tesorería.")
    hoy = _d(foto["fecha"])
    ult_real = hoy - dt.timedelta(days=1)
    R = clarion or leer_clarion(ult_real)
    RD = real_diario(R, ult_real)
    cl = claves_reparto(RD, hoy)
    deuda = deuda_cronograma(R, foto["fecha"])
    _importar_causal_congelada(cl, RD)
    # proyección de hoy
    horiz = (EJ_FIN - hoy).days
    C = CC.calcular({"horizonte_dias": horiz, "ajustar_liquidez": False, "incluir_caja": True})
    if C.get("vacio"):
        raise RuntimeError(C.get("mensaje"))
    nom_prv = (CC.comportamiento() or {}).get("nombres_prov", {})
    ncor = [nom_prv[k] for k in CORTEVA if k in nom_prv]
    proy = proyeccion_desde_causal(C["filas"], cl, deuda, hoy.isoformat(), EJ_FIN.isoformat(), ncor)
    s_ini = RD["saldo"][ult_real.isoformat()]
    if guardar:
        _guardar_proy(hoy.isoformat(), proy, s_ini, {"origen": "caja_causal.calcular", "deuda": "cronograma validado",
                                                     "parametros": {"horizonte_dias": horiz, "ajustar_liquidez": False}})
    cong = _congeladas()
    dias = _dias(EJ_INI, EJ_FIN)
    caja_min = round(_cfg_caja_minima() * 100)
    # proyectado de cada día: la última proyección congelada con foto <= día
    proy_dia = {fid: {} for fid in IDS}
    base_dia, saldo_proy = {}, {}
    porfoto = {c["foto"]: c for c in cong}
    fotos = sorted(porfoto)
    for d in dias:
        cand = [f for f in fotos if f <= d]
        if not cand:
            continue
        f = cand[-1]
        base_dia[d] = f
        for fid in IDS:
            v = porfoto[f]["filas"].get(fid, {}).get(d)
            if v:
                proy_dia[fid][d] = v
    # saldo proyectado: cada tramo arranca del saldo real del día anterior a su foto
    s, prev_base = None, None
    for d in dias:
        b = base_dia.get(d)
        if b is None:
            continue
        if b != prev_base:
            d0 = (_d(b) - dt.timedelta(days=1)).isoformat()
            s = RD["saldo"].get(d0, porfoto[b].get("saldo_inicial_cent", 0))
            prev_base = b
        s += sum(proy_dia[fid].get(d, 0) for fid in IDS)
        saldo_proy[d] = s
    real = {fid: {d: v for d, v in RD["filas"][fid].items() if EJ_INI.isoformat() <= d <= ult_real.isoformat()} for fid in IDS}
    saldo_real = {d: v for d, v in RD["saldo"].items() if (EJ_INI - dt.timedelta(days=1)).isoformat() <= d <= ult_real.isoformat()}
    # validación de lo que estaba EN REVISIÓN
    val = validar(R, foto, C, deuda, ult_real)
    out = {
        "generado": dt.datetime.now().isoformat(timespec="seconds"), "foto": foto["fecha"], "tc_foto": float(foto["tc"]),
        "ultimo_real": ult_real.isoformat(), "desde": EJ_INI.isoformat(), "hasta": EJ_FIN.isoformat(),
        "caja_minima_cent": caja_min, "cuentas": list(CUENTAS_CAJA),
        "filas_def": [{"id": f[0], "grupo": f[1], "nombre": f[2]} for f in FILAS],
        "real": real, "proyectado": proy_dia, "base_proyeccion": base_dia,
        "saldo_real": saldo_real, "saldo_proyectado": saldo_proy,
        "saldo_inicial_ej": RD["saldo"].get((EJ_INI - dt.timedelta(days=1)).isoformat()),
        "tc_bna": {d: v for d, v in RD["tc"].items() if d >= EJ_INI.isoformat()},
        "proyecciones_congeladas": [{"foto": c["foto"], "hecha": c.get("hecha"), "origen": c.get("origen"), "deuda": c.get("deuda")} for c in cong],
        "claves_reparto": cl, "deuda": deuda, "cuadre_mayor": cuadre_mayor(R, RD, ult_real), "validacion": val,
        "un_cobros_reales": RD["un_cobros"], "tasa0_movimientos": RD["tasa0_movimientos"],
        "causal": {"minimo": C.get("minimo"), "dias_bajo_minimo": C.get("dias_bajo_minimo"), "revisar_total": C.get("revisar_total"),
                   "abiertos": C.get("abiertos"), "saldo_inicial": C.get("saldo_inicial"), "fuera_horizonte": C.get("fuera_horizonte")},
        "metodo": __doc__,
    }
    if guardar:
        DIR.mkdir(parents=True, exist_ok=True)
        SALIDA.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


# ------------------------------------------------------------------ validación (paso 1)
def validar(R: dict, foto: dict, C: dict, deuda: dict, hasta: dt.date) -> list:
    """Cada partida que la proyección a 6 meses tenía «EN REVISIÓN», contra el mayor anclado en la apertura del EJ27."""
    tcb = _tc_por_dia(R["tc"], hasta - dt.timedelta(days=10), hasta)[hasta.isoformat()]
    may = {x["k"]: x for x in R["saldos_validar"]}

    def m_usd(k, signo=1):
        x = may.get(k) or {"ars": 0.0}
        return round(signo * x["ars"] / tcb)
    tc = float(foto["tc"])
    det = defaultdict(float)
    for p in foto.get("partidas", []):
        det[p["concepto"]] += float(p["importe"]) / tc
    ab = C.get("abiertos") or {}
    cap = {}
    for x in foto.get("disponible", []):
        cap[x.get("capa")] = cap.get(x.get("capa"), 0.0) + float(x["saldo"]) / tc
    filas = [
        {"partida": "Deudores (clientes)", "antes": "44.953 partidas vencidas: 40,6 M en el detalle contra 111,7 M en el mayor (22/10)",
         "detalle_usd": round(det["cobranza_clientes"]), "mayor_usd": m_usd("deudores"),
         "neto_fifo_usd": ab.get("clientes_usd"), "no_se_cobra_usd": ab.get("clientes_no_se_cobra_usd"),
         "lectura": "La caja por causa no usa el saldo: imputa los créditos sin aplicar contra las facturas (FIFO por cliente) y "
                    "cobra cada factura abierta con la curva real de su cliente. Lo que no se cobra en 18 meses queda fuera de la caja."},
        {"partida": "Proveedores vencidos", "antes": "−104 M en el horizonte: las vencidas se pagaban al 100 % en 10 días",
         "detalle_usd": round(det["proveedores"]), "mayor_usd": m_usd("proveedores"),
         "neto_fifo_usd": ab.get("proveedores_usd"), "sin_orden_de_pago_usd": ab.get("proveedores_sin_orden_de_pago_usd"),
         "lectura": "El saldo de ctacte_prov sigue sin reflejar pagos (≈ 2,6 veces el mayor). La caja por causa no lo paga en bloque: "
                    "aplica la curva real de pago de cada proveedor y deja fuera de la caja lo que en la historia no se cancela por "
                    "orden de pago (NC, canje, anticipos: «sin_orden_de_pago_usd»). Lo que queda para la caja es del orden del mayor."},
        {"partida": "Certificados CER", "antes": "290 M en el detalle contra 0 en el mayor (moneda mal leída)",
         "detalle_usd": round(det.get("cer", 0.0)), "mayor_usd": m_usd("cer"),
         "lectura": "La foto ya no trae partidas CER y la caja por causa no las usa (los clientes que pagan con granos son memo, "
                    "fuera del banco)."},
        {"partida": "Cheques de terceros en cartera", "antes": "3,3 M en el detalle contra 12,1 M en el mayor",
         "detalle_usd": round(det["cheques_cartera"]), "mayor_usd": m_usd("cheques_cartera"),
         "lectura": "La diferencia contra el mayor son cupones, transferencias en tránsito y cheques vencidos hace más de 5 días "
                    "(a revisar: rechazados o movidos sin registrar). En la caja sólo cuenta lo que se deposita (el 14 %); el resto se endosa."},
        {"partida": "Cheques propios pendientes de débito", "antes": "—",
         "detalle_usd": round(det["cheques_propios"]), "mayor_usd": m_usd("cheques_propios"),
         "lectura": "La caja por causa toma los cheques emitidos del subdiario de bancos; los vencidos hace más de 3 días hábiles "
                    "sin conciliar quedan a revisar (ya debitados)."},
        {"partida": "Préstamos bancarios", "antes": "pbi_deuda_financiera sólo trae 3 vencimientos contra 18,4 M en el mayor",
         "detalle_usd": round(-det["deuda_financiera"]), "mayor_usd": deuda["control"]["saldo_mayor_usd"],
         "cronograma_usd": deuda["control"]["cronograma_usd"],
         "lectura": "Los 18,4 M eran aperturas duplicadas (corregido el 07/11). La tabla está en miles y cortada al 30/09: le faltan "
                    "Supervielle (2,155 M, alta 09/10) y Provincia (0,104 M, alta 28/10). El cronograma de este módulo los agrega "
                    "desde el mayor; su vencimiento y tasa son supuestos (no están en la base)."},
    ]
    for f in filas:
        f["medido_al"] = hasta.isoformat()
    return filas


# ------------------------------------------------------------------ escalas
def _clave(d: str, escala: str) -> str:
    x = _d(d)
    if escala == "dia":
        return d
    if escala == "semana":
        return (x - dt.timedelta(days=x.weekday())).isoformat()          # lunes de la semana
    if escala == "mes":
        return d[:7]
    if escala == "trimestre":
        q = ((x.month - 7) % 12) // 3 + 1                               # trimestres del ejercicio: T1 = jul–sep
        return f"EJ{x.year + (x.month >= 7)}-T{q}"
    if escala == "anio":
        return f"EJ{x.year + (x.month >= 7)}"
    raise ValueError("escala: dia | semana | mes | trimestre | anio")


def agregar(J: dict, escala: str = "mes", desde: str | None = None, hasta: str | None = None) -> dict:
    desde = max(desde or J["desde"], J["desde"])
    hasta = min(hasta or J["hasta"], J["hasta"])
    dias = _dias(_d(desde), _d(hasta))
    ult = J["ultimo_real"]
    per = []
    for d in dias:
        k = _clave(d, escala)
        if not per or per[-1]["clave"] != k:
            per.append({"clave": k, "desde": d, "hasta": d, "dias": []})
        per[-1]["hasta"] = d
        per[-1]["dias"].append(d)
    cmin = J["caja_minima_cent"]
    filas = []
    for fd in J["filas_def"]:
        fid = fd["id"]
        r, p = J["real"].get(fid, {}), J["proyectado"].get(fid, {})
        celdas = []
        for P in per:
            dr = [d for d in P["dias"] if d <= ult]
            dp = [d for d in P["dias"] if d in J["base_proyeccion"]]
            real = sum(r.get(d, 0) for d in dr) if dr else None
            proy_pasado = sum(p.get(d, 0) for d in dr if d in J["base_proyeccion"]) if any(d in J["base_proyeccion"] for d in dr) else None
            proy = sum(p.get(d, 0) for d in dp) if dp else None
            mixto = sum(r.get(d, 0) for d in dr) + sum(p.get(d, 0) for d in P["dias"] if d > ult)
            celdas.append({"real": _usd(real), "proyectado": _usd(proy), "proyectado_dias_reales": _usd(proy_pasado),
                           "desvio": _usd(real - proy_pasado) if real is not None and proy_pasado is not None else None,
                           "valor": _usd(mixto)})
        filas.append({**fd, "celdas": celdas, "total": _usd(sum(c["valor"] * 100 for c in celdas) if celdas else 0)})
    # saldos: real hasta el último día real y proyectado desde ahí (valor), y cada uno por separado
    sr, sp = J["saldo_real"], J["saldo_proyectado"]
    d_ini = (_d(J["desde"]) - dt.timedelta(days=1)).isoformat()
    saldo_valor = {}
    s = sr.get(d_ini, J.get("saldo_inicial_ej") or 0)
    for d in _dias(_d(J["desde"]), _d(J["hasta"])):
        if d <= ult:
            s = sr.get(d, s)
        else:
            s += sum(J["proyectado"].get(fid, {}).get(d, 0) for fid in J["proyectado"]) if d in J["base_proyeccion"] else 0
        saldo_valor[d] = s
    saldos = []
    for P in per:
        d0 = (_d(P["desde"]) - dt.timedelta(days=1)).isoformat()
        ini = saldo_valor.get(d0, sr.get(d0, J.get("saldo_inicial_ej")))
        fin = saldo_valor[P["hasta"]]
        bajo = [d for d in P["dias"] if saldo_valor[d] < cmin]
        minimo = min(P["dias"], key=lambda d: saldo_valor[d])
        rr = [d for d in P["dias"] if d <= ult]
        saldos.append({"saldo_inicial": _usd(ini), "flujo_neto": _usd(fin - ini), "saldo_final": _usd(fin),
                       "saldo_final_real": _usd(sr.get(rr[-1])) if rr else None,
                       "saldo_final_proyectado": _usd(sp.get(P["hasta"])) if P["hasta"] in sp else None,
                       "desvio_saldo": _usd(sr[rr[-1]] - sp[rr[-1]]) if rr and rr[-1] in sp and rr[-1] in sr else None,
                       "saldo_minimo": _usd(saldo_valor[minimo]), "fecha_minimo": minimo,
                       "caja_minima": _usd(cmin), "dias_bajo_minimo": len(bajo), "faltante_max": _usd(max([cmin - saldo_valor[d] for d in P["dias"]] + [0]))})
    return {"escala": escala, "desde": desde, "hasta": hasta, "ultimo_real": ult, "foto": J["foto"],
            "periodos": [{"clave": P["clave"], "desde": P["desde"], "hasta": P["hasta"], "n_dias": len(P["dias"]),
                          "tipo": "real" if P["hasta"] <= ult else ("proyectado" if P["desde"] > ult else "mixto")} for P in per],
            "filas": filas, "saldos": saldos,
            "nota": "USD. «valor» = real hasta el último día con datos y proyectado desde ahí. «proyectado» = la última proyección "
                    "congelada antes de cada día; «desvio» = real − proyectado de los mismos días. Saldo = caja + bancos (sin cartera)."}


def _usd(c):
    return None if c is None else round(c / 100, 2)


def leer() -> dict:
    if not SALIDA.exists():
        raise FileNotFoundError("Todavía no se armó la caja multiescala (python -X utf8 -m tesoreria.caja_multiescala)")
    return json.loads(SALIDA.read_text(encoding="utf-8"))


def verificar(J: dict) -> dict:
    """Totales de cada escala contra la suma diaria, al centavo, para cada fila y columna (real, proyectado, valor)."""
    ref = agregar(J, "dia")
    tot = {f["id"]: {k: round(sum(c[k] or 0 for c in f["celdas"]) * 100) for k in ("real", "proyectado", "valor")} for f in ref["filas"]}
    dif = []
    for esc in ("semana", "mes", "trimestre", "anio"):
        A = agregar(J, esc)
        for f in A["filas"]:
            for k in ("real", "proyectado", "valor"):
                v = round(sum(c[k] or 0 for c in f["celdas"]) * 100)
                if v != tot[f["id"]][k]:
                    dif.append({"escala": esc, "fila": f["id"], "columna": k, "dif_cent": v - tot[f["id"]][k]})
        if A["saldos"][-1]["saldo_final"] != ref["saldos"][-1]["saldo_final"]:
            dif.append({"escala": esc, "fila": "saldo_final", "dif": A["saldos"][-1]["saldo_final"] - ref["saldos"][-1]["saldo_final"]})
    # identidad del saldo diario: saldo(d) = saldo(d−1) + Σ filas(d)
    ident = 0
    prev = J["saldo_real"].get((_d(J["desde"]) - dt.timedelta(days=1)).isoformat())
    for d in _dias(_d(J["desde"]), _d(J["ultimo_real"])):
        s = prev + sum(J["real"][fid].get(d, 0) for fid in J["real"])
        if s != J["saldo_real"][d]:
            ident += 1
        prev = J["saldo_real"][d]
    return {"ok": not dif and ident == 0, "diferencias": dif[:50], "dias_saldo_no_cuadra": ident}


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(RAIZ))
    J = construir()
    v = verificar(J)
    A = agregar(J, "mes")
    print("foto", J["foto"], "último real", J["ultimo_real"], "verificación", v["ok"], v["diferencias"][:3], v["dias_saldo_no_cuadra"])
    for P, s in zip(A["periodos"], A["saldos"]):
        print(P["clave"], P["tipo"], "fin", s["saldo_final"], "mín", s["saldo_minimo"], s["fecha_minimo"], "días bajo", s["dias_bajo_minimo"])
    for m in J["cuadre_mayor"]["meses"]:
        print("cuadre", m["mes"], m["dif_ars"], m["dif_usd"])
