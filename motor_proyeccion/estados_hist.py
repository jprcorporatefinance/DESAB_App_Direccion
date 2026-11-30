"""Fase 5 · historia mensual de los tres estados desde el mayor (DuckDB), con el mapeo de rubros de la plataforma.

Mapeo: cierre/rubros.py (rubros y líneas de los EECC firmados de DESAB, RT 54, cotejado contra EJ24–EJ26; el contador puede
reasignar cuentas desde la pantalla de estados y el motor toma esa reasignación).
    ESP: sección → rubro → subrubro (grupo de 4.º nivel del plan) → cuenta.   ER: línea por función (y subrubro financiero).
Medición en USD (decisión de la Fase 1: la moneda de trabajo es el dólar):
    · Saldos patrimoniales = saldo en pesos del mayor ÷ dólar del último día del mes. El mayor en pesos ya incluye las diferencias de
      cambio y la reexpresión que asienta DESAB. El «dólar histórico» del mayor no sirve para las cuentas monetarias: arrastra las
      devaluaciones desde 2009 (junio-2026: créditos 118,8 M USD históricos contra 34,4 M al dólar de cierre).
    · Resultados = movimiento en pesos de cada asiento ÷ dólar de ese día (no el debe_usd del mayor, que subvalúa: ver movimientos()).
    · La diferencia entre la variación del patrimonio neto en USD y el resultado en USD es la DIFERENCIA DE CONVERSIÓN (los saldos
      en pesos pierden dólares cuando sube el tipo de cambio). Se informa como renglón propio del puente; no se esconde.
Asientos de apertura y cierre: se excluyen (DESAB cierra todas las cuentas al 30/6 y las reabre el 1/7); el resultado acumulado de
los ejercicios queda en «Resultados no asignados».
Asiento de reexpresión del cierre: también se excluye (hallazgo del 24/11/2026). Cada 30/6 DESAB reexpresa a moneda de cierre todas
las cuentas de resultado del año en un solo asiento (unas 1.500 líneas, sólo cuentas 4 y 5, neto cero, contrapartida en el RECPAM;
EJ26: asiento 1916180, +21,2 MM ARS de ventas, +20,7 MM de costo, +2,7 MM de gastos de estructura). En pesos corrige la inflación;
medido en USD del día es un movimiento sin contenido que infla los renglones de junio (los gastos de comercialización de junio de 2026
pasaban de 0,5 a 2,8 M USD) y el motor, que proyecta cada renglón con su propio impulsor, lo copiaba como gasto. El resultado total
no cambia. En 2024 la reexpresión viene dentro del asiento de cierre, que ya se excluye.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C


def _rubros():
    from cierre import rubros as R                       # módulo de la plataforma
    return R


# Costo de granos que cierre/rubros.py lleva a «Otros resultados financieros» (hallazgo del 29/11/2026). Son costos operativos de
# Granos (5.1.02.02: compras en consignación, fletes, secadas, comisiones, sueldos y gastos de commodities): EJ26 5,63 M USD. La capa
# económica de la plataforma (desab_metrics, costo_granos = 5102) los cuenta como costo; el motor también, para que el margen proyectado
# escale con la venta de granos y no con la deuda (antes entraban a la tasa financiera). El módulo de cierre no se toca: es su mapeo RT 54.
COSTO_GRANOS_EN_FINANCIEROS = ("5.1.02.02",)

# asientos de reexpresión del cierre: 30/6, más de 300 líneas, ninguna cuenta patrimonial, fuera de apertura y cierre
REEXPRESION_SQL = """(SELECT a.asiento FROM asientos a JOIN cat_cuentas k ON k.cuenta = a.cuenta
                      WHERE a.status <> 0 AND strftime(a.fecha, '%m-%d') = '06-30'
                      AND a.asiento NOT IN (SELECT asiento FROM cat_apertura_cierre)
                      GROUP BY a.asiento HAVING count(*) > 300 AND sum(CASE WHEN left(k.codigo, 1) IN ('4', '5') THEN 0 ELSE 1 END) = 0)"""


def asientos_reexpresion() -> pd.DataFrame:
    con = C.duck(lectura=True)
    x = con.execute(f"""SELECT a.asiento, CAST(min(a.fecha) AS DATE) fecha, count(*) lineas, sum(abs(a.debe - a.haber)) / 2 volumen_ars
                        FROM asientos a WHERE a.asiento IN {REEXPRESION_SQL} GROUP BY 1 ORDER BY 2""").df()
    con.close()
    return x


def mapa_cuentas() -> pd.DataFrame:
    R = _rubros()
    con = C.duck(lectura=True)
    k = con.execute("SELECT cuenta, codigo, descripcion FROM cat_cuentas").df()
    con.close()
    cat = R.categorias()
    grupo = {c[:12]: d for c, d in zip(k.codigo, k.descripcion) if c.endswith(".000.000")}
    filas = []
    for cta, cod, desc in zip(k.cuenta, k.codigo, k.descripcion):
        if cod[0] in "123":
            r = R.rubro_esp(cod)
            if r:
                filas.append((cta, cod, desc, "ESP", r[1], r[0], grupo.get(cod[:12], cod[:12]), bool(r[2]), None))
        elif cod[0] in "45":
            lin, sub = R.linea_er(cod, desc, cat.get(cod))
            lin = R.actual(lin)
            if cod.startswith(COSTO_GRANOS_EN_FINANCIEROS):
                lin, sub = R.CV, "Costo de granos (en financieros en cierre/rubros)"
            filas.append((cta, cod, desc, "ER", None, lin, sub, None, None))
    return pd.DataFrame(filas, columns=["cuenta", "codigo", "descripcion", "estado", "seccion", "rubro", "subrubro", "monetario", "x"]).drop(columns="x")


def movimientos(hasta: str) -> pd.DataFrame:
    """Movimiento mensual por cuenta, en pesos y en USD del día, sin apertura ni cierre."""
    con = C.duck(lectura=True)
    # USD del día = pesos ÷ dólar del día del asiento (tc_diario, el último disponible a esa fecha). El debe_usd del mayor NO se usa:
    # medido el 23/11/2026, da 109,5 M USD de ventas en EJ26 contra 146 M (175 MM ARS firmados ÷ dólar del día).
    m = con.execute(f"""WITH t AS (SELECT CAST(fecha AS DATE) f, tc FROM tc_diario WHERE tc > 0),
                       a AS (SELECT CAST(fecha AS DATE) f, cuenta, debe - haber ars FROM asientos
                             WHERE status <> 0 AND asiento NOT IN (SELECT asiento FROM cat_apertura_cierre)
                             AND asiento NOT IN {REEXPRESION_SQL} AND strftime(fecha, '%Y-%m') <= ?)
                       SELECT strftime(a.f, '%Y-%m') mes, a.cuenta, sum(a.ars) ars, sum(a.ars / t.tc) usd
                       FROM a ASOF LEFT JOIN t ON a.f >= t.f GROUP BY ALL""", [hasta]).df()
    con.close()
    return m


def tc_fin_de_mes() -> pd.Series:
    con = C.duck(lectura=True)
    t = con.execute("""SELECT strftime(fecha, '%Y-%m') mes, arg_max(tc, fecha) tc FROM tc_diario WHERE tc > 0 GROUP BY 1""").df()
    con.close()
    return t.set_index("mes").tc.sort_index()


def construir(hasta: str, desde: str = "2010-07") -> dict:
    M = mapa_cuentas()
    mv = movimientos(hasta).merge(M, on="cuenta", how="left")
    meses = pd.period_range(desde, hasta, freq="M").astype(str)
    tc = tc_fin_de_mes().reindex(meses).ffill()
    # ESP: saldo acumulado en pesos por rubro / subrubro (todo el mayor desde 2009, para tener el saldo de arranque)
    e = mv[mv.estado == "ESP"].groupby(["mes", "seccion", "rubro", "subrubro"]).ars.sum().unstack(["seccion", "rubro", "subrubro"]).fillna(0.0)
    todos = pd.period_range(min(e.index.min(), desde), hasta, freq="M").astype(str)
    e = e.reindex(todos).fillna(0.0).cumsum().loc[desde:]
    res = mv[mv.estado == "ER"].groupby("mes").ars.sum().reindex(todos).fillna(0.0).cumsum().loc[desde:]
    e[("PN", "Resultados no asignados", "Resultados acumulados (cuentas 4 y 5 sin cerrar)")] = res.values
    sin_mapa = mv[mv.estado.isna()].ars.abs().sum()
    esp_ars = e
    esp_usd = e.div(tc.values, axis=0)
    # ER: USD del día por línea y subrubro financiero
    er = mv[(mv.estado == "ER") & (mv.mes >= desde)]
    er_usd = er.groupby(["mes", "rubro"]).usd.sum().unstack().reindex(meses).fillna(0.0) * -1      # ingresos +, egresos −
    er_ars = er.groupby(["mes", "rubro"]).ars.sum().unstack().reindex(meses).fillna(0.0) * -1
    fin = er[er.rubro == _rubros().RFT].groupby(["mes", "subrubro"]).usd.sum().unstack().reindex(meses).fillna(0.0) * -1
    return {"mapa": M, "esp_ars": esp_ars, "esp_usd": esp_usd, "er_usd": er_usd, "er_ars": er_ars, "financieros_usd": fin, "tc": tc,
            "sin_mapa_ars": float(sin_mapa), "hasta": hasta}


def resumen_esp(esp: pd.DataFrame, nivel: str = "rubro") -> pd.DataFrame:
    return esp.T.groupby(level=["seccion", nivel] if nivel == "rubro" else ["seccion"]).sum().T


def totalizar_er(er: pd.DataFrame) -> pd.DataFrame:
    R = _rubros()
    out = er.copy()
    for k in R.ER:
        if k not in out:
            out[k] = 0.0
    out[R.RBV] = out[R.V] + out[R.CV] + out[R.CYO]
    out[R.GB] = out[R.RBV] + out[R.ORV]
    out[R.RAI] = out[R.GB] + out[R.GC] + out[R.GA] + out[R.GL] + out[R.PS] + out[R.RFT] + out[R.OIE]
    out[R.RN] = out[R.RAI] + out[R.IG]
    return out[R.ER]
