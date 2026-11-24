"""Moneda homogénea: tipo de cambio diario, índice de precios y las series en dólares y en pesos constantes.

Dieciséis años de inflación alta destruyen las series en pesos nominales. Por eso:
- **Dólares (serie principal, decisión aprobada el 23/11/2026).** Si el ERP trae el importe en dólares, se usa ese (es el que DESAB registra).
  Si no, pesos ÷ tipo de cambio del día. El tipo de cambio del día es la mediana de las cotizaciones que el propio ERP usó ese día
  (ventas, banco, asientos, cobros); los días sin operaciones toman el último dato. Control: dólar BNA mensual (desab_bi/macro).
- **Pesos constantes (control).** Pesos × IPC base ÷ IPC del mes, con la inflación mensual del BCRA (desab_bi/macro/inflacion_largo.csv).
  Advertencia: 2007–2015 es el período del INDEC intervenido; la inflación oficial de 2009–2013 (≈10 % anual) subestima la real, así que
  las series en pesos constantes de esos años sobreestiman el crecimiento real. Es un motivo más para entrenar en dólares.
- **Dólares constantes.** Dólares ÷ (1 + inflación de EE.UU.)^años, con el 2,5 % anual que usa el pentágono (motor.py, INFL_EEUU).

    python -X utf8 -m motor_proyeccion.monedas
"""
from __future__ import annotations

import pandas as pd

from . import config as C

INFL_EEUU = 0.025


def tc_diario(con) -> pd.DataFrame:
    q = """WITH t AS (
        SELECT CAST(fecha AS DATE) d, tc FROM ventas WHERE tc > 1 UNION ALL
        SELECT CAST(fecha AS DATE), tc FROM banco_mov WHERE tc > 1 UNION ALL
        SELECT CAST(fecha AS DATE), tc FROM cobros WHERE tc > 1 UNION ALL
        SELECT CAST(fecha AS DATE), tc FROM asientos WHERE tc > 1)
        SELECT d, median(tc) tc, count(*) n FROM t GROUP BY d ORDER BY d"""
    d = con.execute(q).df()
    d["d"] = pd.to_datetime(d.d)
    idx = pd.date_range(d.d.min(), pd.Timestamp.today().normalize(), freq="D")
    s = d.set_index("d").reindex(idx)
    s["fuente"] = s.tc.notna().map({True: "mediana del ERP", False: "último dato"})
    s["tc"] = s.tc.ffill()
    s["n"] = s.n.fillna(0).astype(int)
    return s.rename_axis("fecha").reset_index()


def ipc_mensual() -> pd.DataFrame:
    i = pd.read_csv(C.BI_DATOS / "macro" / "inflacion_largo.csv")
    i["indice"] = (1 + i.valor / 100).cumprod()
    i["indice"] = i.indice / i.indice.iloc[-1]                      # base = último mes publicado
    return i.rename(columns={"valor": "inflacion_pct"})


def construir(log=print) -> dict:
    con = C.duck()
    tc = tc_diario(con)
    ipc = ipc_mensual()
    con.register("_tc", tc)
    con.execute("CREATE OR REPLACE TABLE tc_diario AS SELECT * FROM _tc").fetchall()
    con.register("_ipc", ipc)
    con.execute("CREATE OR REPLACE TABLE ipc_mensual AS SELECT * FROM _ipc").fetchall()
    # vistas en dólares: el importe en dólares del ERP si existe; si no, pesos ÷ tipo de cambio del día
    # Ventas en dólares. Regla medida el 23/11/2026: en las facturas en pesos (moneda 1) el campo ImporteUnitarioM2 a veces trae el mismo
    # número en pesos (error de carga del ERP; 3.662 M «USD» sólo en abr-26). Por eso: moneda 2 → cantidad × precio en dólares;
    # moneda 1 → cantidad × precio en pesos ÷ cotización de la factura (o del día si falta). La cantidad ya es negativa en las NC.
    con.execute(f"""CREATE OR REPLACE VIEW v_ventas AS
        WITH b AS (
          SELECT v.*, strftime(v.fecha, '%Y-%m') mes, coalesce(nullif(v.tc, 0), t.tc) tc_usado, i.indice,
                 CASE WHEN v.moneda = 2 THEN v.cantidad * v.unit_usd
                      ELSE v.cantidad * v.unit_ars / coalesce(nullif(v.tc, 0), t.tc) END AS usd,
                 CASE WHEN v.moneda = 2 THEN 'ERP en dólares' ELSE 'pesos ÷ cotización de la factura' END AS usd_fuente,
                 CASE WHEN v.moneda = 2 THEN v.cantidad * v.unit_usd * coalesce(nullif(v.tc, 0), t.tc) ELSE v.cantidad * v.unit_ars END AS ars
          FROM ventas v LEFT JOIN tc_diario t ON t.fecha = CAST(v.fecha AS DATE)
          LEFT JOIN ipc_mensual i ON i.mes = strftime(v.fecha, '%Y-%m'))
        SELECT *, ars / indice AS ars_constantes,
               usd * pow(1 + {INFL_EEUU}, date_diff('day', fecha, current_date) / 365.25) AS usd_constantes FROM b""").fetchall()
    con.execute("""CREATE OR REPLACE VIEW v_cobros AS
        SELECT c.*, strftime(c.fecha, '%Y-%m') mes,
               CASE WHEN c.importe_usd IS NOT NULL AND c.importe_usd <> 0 THEN c.importe_usd ELSE c.importe_ars / t.tc END AS usd,
               CASE WHEN c.importe_usd IS NOT NULL AND c.importe_usd <> 0 THEN 'ERP' ELSE 'pesos ÷ TC del día' END AS usd_fuente
        FROM cobros c LEFT JOIN tc_diario t ON t.fecha = CAST(c.fecha AS DATE)""").fetchall()
    con.execute("""CREATE OR REPLACE VIEW v_pagos AS
        SELECT p.*, strftime(p.fecha, '%Y-%m') mes,
               CASE WHEN p.importe_usd IS NOT NULL AND p.importe_usd <> 0 THEN p.importe_usd ELSE p.importe_ars / t.tc END AS usd
        FROM pagos p LEFT JOIN tc_diario t ON t.fecha = CAST(p.fecha AS DATE)""").fetchall()
    con.execute("""CREATE OR REPLACE VIEW v_banco AS
        SELECT m.*, strftime(m.fecha, '%Y-%m') mes, CASE WHEN m.moneda = 2 THEN m.importe ELSE m.importe / t.tc END AS usd_abs
        FROM banco_mov m LEFT JOIN tc_diario t ON t.fecha = CAST(m.fecha AS DATE)""").fetchall()
    con.execute("""CREATE OR REPLACE VIEW v_compras AS
        SELECT c.*, strftime(c.fecha, '%Y-%m') mes,
               CASE WHEN c.neto_usd IS NOT NULL AND c.neto_usd <> 0 THEN c.neto_usd ELSE c.neto_ars / t.tc END AS usd,
               -- Medido el 23/11/2026: en compras las NC y LC traen la cantidad negativa pero el importe POSITIVO (al revés que en
               -- ventas). `usd_firmado` resta las NC/LC; `usd` queda como estaba (lo usan las pruebas de la Fase 3).
               CASE WHEN c.tipo IN ('NC', 'LC') THEN -1 ELSE 1 END
                 * CASE WHEN c.neto_usd IS NOT NULL AND c.neto_usd <> 0 THEN c.neto_usd ELSE c.neto_ars / t.tc END AS usd_firmado
        FROM compras c LEFT JOIN tc_diario t ON t.fecha = CAST(c.fecha AS DATE)""").fetchall()
    # Granos (23/11/2026). La venta de granos entra por tres vías, todas asentadas en las cuentas 4102 (ventas commodities):
    #   1. corredores (ctacte_corredor: LPC y demás; la principal),  2. liquidaciones secundarias (lsg_liquidaciones: LSG, LSA, LSC),
    #   3. facturas FC comunes (ya en v_ventas).
    # El importe del documento no siempre es lo que asienta DESAB (en las LSG el asiento sigue el precio de referencia en el 90 % de los
    # casos, no en todos; en los corredores, NetoGravadoV). Para no suponer una regla, v_granos_venta lleva por renglón:
    #   `ars` = lo asentado en 4102 por esa transacción (repartido entre sus renglones en proporción al importe del documento; 0 si la
    #           transacción no toca 4102, p. ej. comisiones o retenciones del corredor) → cierra con los estados contables;
    #   `ars_documento` = el importe del documento (Subtotal de la LSG; NetoGravadoV + exento + no gravado del corredor).
    # Compra: certificados CEC/CEB (precio al productor, incluido el canje).
    tablas = {r[0] for r in con.execute("SELECT table_name FROM information_schema.tables").fetchall()}
    if {"granos_venta", "granos_corredor"} <= tablas:
        con.execute("""CREATE OR REPLACE VIEW v_granos_venta AS
            WITH d AS (
                SELECT 'liquidación secundaria' origen, id_trans, 0 renglon, tipo, fecha, sucursal, comprador contraparte, corredor, cereal,
                       kilos, precio_tn_ars, tc, subtotal_ars ars_documento, es_canje FROM granos_venta
                UNION ALL
                SELECT 'corredor', id_trans, renglon, tipo, coalesce(fecha_contable, fecha), sucursal, exportador, corredor, cereal,
                       kilos, precio_tn_ars, tc, coalesce(neto_venta_ars, 0) + coalesce(exento_venta_ars, 0) + coalesce(no_gravado_venta_ars, 0), es_canje
                FROM granos_corredor),
            a AS (SELECT id_trans, sum(haber - debe) ars_contable FROM asientos
                  WHERE status IN (2, 4) AND CAST(CAST(cuenta AS BIGINT) AS VARCHAR) LIKE '4102%' AND id_trans IN (SELECT id_trans FROM d)
                  GROUP BY 1),
            b AS (SELECT d.*, strftime(d.fecha, '%Y-%m') mes, coalesce(nullif(d.tc, 0), t.tc) tc_usado,
                         sum(d.ars_documento) OVER (PARTITION BY d.id_trans) doc_trans, count(*) OVER (PARTITION BY d.id_trans) n_trans, a.ars_contable
                  FROM d LEFT JOIN a USING (id_trans) LEFT JOIN tc_diario t ON t.fecha = CAST(d.fecha AS DATE))
            SELECT * EXCLUDE (doc_trans, n_trans, ars_contable),
                   CASE WHEN ars_contable IS NULL THEN 0 WHEN doc_trans <> 0 THEN ars_contable * ars_documento / doc_trans
                        ELSE ars_contable / n_trans END ars,
                   CASE WHEN ars_contable IS NULL THEN 'sin asiento en 4102' ELSE 'asiento 4102 de la transacción' END ars_fuente,
                   (CASE WHEN ars_contable IS NULL THEN 0 WHEN doc_trans <> 0 THEN ars_contable * ars_documento / doc_trans
                         ELSE ars_contable / n_trans END) / tc_usado usd,
                   ars_documento / tc_usado usd_documento,
                   CASE WHEN ars_contable IS NOT NULL THEN kilos / 1000.0 ELSE 0 END toneladas
            FROM b""").fetchall()
    if "granos_compra" in tablas:
        # Medido el 23/11/2026: la liquidación final (tipo_liq F) repite los kilos de la parcial (P) y sólo asienta la diferencia de precio
        # (neto ≈ 0). La compra real es P + T. `usd` = asiento 5102 (compra de commodities) de la transacción; `usd_documento` = bruto/TC;
        # `toneladas` sólo en P y T, para no contar dos veces el mismo grano.
        con.execute("""CREATE OR REPLACE VIEW v_granos_compra AS
            WITH a AS (SELECT id_trans, sum(debe_usd - haber_usd) usd_5102, sum(debe - haber) ars_5102 FROM asientos
                       WHERE CAST(cuenta AS VARCHAR) LIKE '5102%' AND id_trans <> 0 GROUP BY 1)
            SELECT g.*, strftime(g.fecha, '%Y-%m') mes, coalesce(nullif(g.tc, 0), t.tc) tc_usado,
                   coalesce(a.usd_5102, 0) usd, coalesce(a.ars_5102, 0) ars,
                   CASE WHEN a.id_trans IS NULL THEN 'sin asiento en 5102' ELSE 'asiento 5102 de la transacción' END usd_fuente,
                   g.bruto_ars / coalesce(nullif(g.tc, 0), t.tc) usd_documento,
                   CASE WHEN g.tipo_liq IN ('P', 'T') THEN g.kilos / 1000.0 ELSE 0 END toneladas
            FROM granos_compra g LEFT JOIN tc_diario t ON t.fecha = CAST(g.fecha AS DATE)
            LEFT JOIN a ON a.id_trans = g.id_trans""").fetchall()
    if "stock_mov" in tablas:
        con.execute("""CREATE OR REPLACE VIEW v_stock AS
            SELECT s.*, strftime(s.fecha, '%Y-%m') mes,
                   -- Sentido medido el 23/11/2026: I = ingreso, E = egreso; vacío = no mueve stock (el ERP lo deja en blanco)
                   CASE WHEN s.sentido = 'I' THEN s.cantidad WHEN s.sentido = 'E' THEN -s.cantidad ELSE 0 END cantidad_firmada
            FROM stock_mov s""").fetchall()
    # control del tipo de cambio contra el BNA mensual
    bna = pd.read_csv(C.BI_DATOS / "macro" / "bna_largo.csv")
    m = tc.assign(mes=tc.fecha.dt.strftime("%Y-%m")).groupby("mes").tc.mean().reset_index().merge(bna, on="mes", how="inner")
    m["dif"] = m.tc / m.valor - 1
    con.close()
    out = {"dias": len(tc), "dias_con_dato": int((tc.fuente == "mediana del ERP").sum()), "desde": str(tc.fecha.min().date()),
           "tc_vs_bna_mediana_abs": float(m.dif.abs().median()), "tc_vs_bna_p95_abs": float(m.dif.abs().quantile(0.95)),
           "meses_bna": len(m), "ipc_meses": len(ipc)}
    log(out)
    return out


if __name__ == "__main__":
    construir()
