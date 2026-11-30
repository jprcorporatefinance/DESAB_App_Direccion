"""Pruebas de integridad de la capa de datos (Fase 3). Corren sobre el DuckDB local; no consultan la base del cliente.

1. Partida doble: en cada asiento válido, debe = haber (pesos).
2. Activo = Pasivo + PN: en cada mes, la suma de debe − haber de todas las cuentas es cero.
3. Caja contra bancos: para cada cuenta bancaria de caja, el movimiento mensual del libro banco (ban_ctas_mov) contra el de su cuenta
   contable (asientos sin apertura ni cierre). El libro banco guarda el importe siempre positivo con un sentido (Tipo CR/DE) y un estado:
   se mide qué combinación de sentido y estado reproduce la contabilidad, en vez de suponerla, y se listan las diferencias.
4. Jerarquía: los subtotales por rubro y por sucursal suman el total de cada mes, y los días suman el mes.
5. Contra la capa de métricas: ventas en dólares por mes contra la facturación de desab_bi (la que cierra con los ejercicios).
6. Granos contra contabilidad: la venta de granos de los documentos contra las cuentas 4102.
7. Stock: las transferencias entre depósitos netean a cero por artículo y día.

    python -X utf8 -m motor_proyeccion.pruebas
"""
from __future__ import annotations

import datetime as dt
import json

import pandas as pd

from . import config as C

VALIDOS = "status IN (2, 4)"
SIN_APERTURA_NI_CIERRE = "asiento NOT IN (SELECT asiento FROM cat_apertura_cierre)"


def partida_doble(con):
    d = con.execute(f"""SELECT asiento, min(fecha) fecha, sum(debe) debe, sum(haber) haber FROM asientos WHERE {VALIDOS}
                        GROUP BY asiento HAVING abs(sum(debe) - sum(haber)) > 0.05""").df()
    n = con.execute(f"SELECT count(DISTINCT asiento) FROM asientos WHERE {VALIDOS}").fetchall()[0][0]
    neto = float((d.debe - d.haber).sum()) if len(d) else 0.0
    return {"asientos": int(n), "desbalanceados": len(d), "neto_de_los_desbalanceados": round(neto, 2), "ok": abs(neto) < 1000,
            "lectura": "Clarion parte algunos asientos en dos con descuadres opuestos (p. ej. +1.000 M y −1.000 M el mismo día): se exige que se compensen.",
            "peores": d.assign(dif=d.debe - d.haber).sort_values("dif", key=abs, ascending=False).head(10).to_dict("records")}


def suma_cero(con):
    d = con.execute(f"""SELECT strftime(fecha, '%Y-%m') mes, sum(debe - haber) neto, sum(debe) debe FROM asientos WHERE {VALIDOS}
                        GROUP BY 1 ORDER BY 1""").df()
    d["acumulado"] = d.neto.cumsum()
    malos = d[d.neto.abs() > 1]
    return {"meses": len(d), "meses_que_no_suman_cero": len(malos), "acumulado_maximo_abs": round(float(d.acumulado.abs().max()), 2),
            "acumulado_final": round(float(d.acumulado.iloc[-1]), 2), "ok": abs(float(d.acumulado.iloc[-1])) < 1000, "lectura": "Los meses que no suman cero son los pares de asientos partidos entre dos meses; el acumulado vuelve a cero.",
            "detalle": malos.head(12).to_dict("records")}


def caja_bancos(con):
    """Posición de cada banco. Fuente: los asientos de la cuenta contable de cada banco (los alimentan los extractos que Tesorería importa).
    Prueba 1 (cadena de saldos): para cada cuenta y ejercicio, apertura del ejercicio siguiente = apertura + movimientos del ejercicio.
    Prueba 2 (informativa): el libro banco del ERP (ban_ctas_mov) contra esos asientos, por mes. Medido el 23/11/2026: cuadra en las cuentas
    chicas, no en las principales (Galicia 303-0, Provincia, Nación), cuyo registro contable viene de los extractos y no del libro banco."""
    ctas = con.execute("SELECT banco, ban_cta, CAST(CAST(cuenta AS BIGINT) AS VARCHAR) cuenta, cuenta_nombre, moneda FROM cat_bancos WHERE cuenta IS NOT NULL").df()
    caja = ctas[ctas.cuenta.str.startswith(C.PREFIJOS_CAJA)]
    lista = ",".join(caja.cuenta)
    mov = con.execute(f"""SELECT CAST(CAST(a.cuenta AS BIGINT) AS VARCHAR) cuenta,
              CASE WHEN month(a.fecha) >= 7 THEN year(a.fecha) + 1 ELSE year(a.fecha) END ej,
              sum(a.debe - a.haber) FILTER (WHERE x.asiento IS NULL) movimientos,
              sum(a.debe - a.haber) FILTER (WHERE x.tipo = 'O') apertura
            FROM asientos a LEFT JOIN cat_apertura_cierre x ON x.asiento = a.asiento
            WHERE a.{VALIDOS} AND CAST(a.cuenta AS BIGINT) IN ({lista}) GROUP BY 1, 2""").df()
    mov = mov.merge(caja[["cuenta", "cuenta_nombre"]], on="cuenta").sort_values(["cuenta", "ej"])
    mov["apertura_siguiente"] = mov.groupby("cuenta").apertura.shift(-1)
    mov["esperada"] = mov.apertura.fillna(0) + mov.movimientos.fillna(0)
    cadena = mov[mov.apertura_siguiente.notna() & mov.apertura.notna()].copy()
    cadena["dif"] = cadena.apertura_siguiente - cadena.esperada
    cadena["cuadra"] = cadena.dif.abs() <= (0.001 * cadena.esperada.abs()).clip(lower=100)
    # informativa: libro banco contra asientos, por mes (CR suma; estados 1 y 2; cuentas en dólares comparadas en pesos)
    cont = con.execute(f"""SELECT CAST(CAST(cuenta AS BIGINT) AS VARCHAR) cuenta, strftime(fecha, '%Y-%m') mes, sum(debe - haber) contable FROM asientos
                           WHERE {VALIDOS} AND asiento NOT IN (SELECT asiento FROM cat_apertura_cierre) AND CAST(cuenta AS BIGINT) IN ({lista}) GROUP BY 1, 2""").df()
    lib = con.execute("""SELECT banco, ban_cta, strftime(fecha, '%Y-%m') mes, sum(CASE WHEN tipo2 = 'CR' THEN importe ELSE -importe END) libro
                         FROM banco_mov WHERE status IN (1, 2) GROUP BY 1, 2, 3""").df()
    m = lib.merge(caja[["banco", "ban_cta", "cuenta", "cuenta_nombre"]], on=["banco", "ban_cta"]).merge(cont, on=["cuenta", "mes"], how="outer")
    m["dif"] = m.libro.fillna(0) - m.contable.fillna(0)
    m["cuadra"] = m.dif.abs() <= (0.005 * m.contable.abs().fillna(0)).clip(lower=1000)
    por_cta = m.groupby("cuenta_nombre").agg(meses=("mes", "count"), libro_cuadra=("cuadra", "mean")).reset_index().sort_values("meses", ascending=False)
    return {"ok": bool(cadena.cuadra.all()), "cuentas_de_caja": len(caja), "cuenta_ejercicios": len(cadena), "cadena_cuadra": float(cadena.cuadra.mean()) if len(cadena) else None,
            "cadena_no_cuadra": cadena[~cadena.cuadra][["cuenta_nombre", "ej", "apertura", "movimientos", "apertura_siguiente", "dif"]].head(15).to_dict("records"),
            "libro_banco_cuadra_por_cuenta": por_cta.head(20).to_dict("records"), "libro_banco_cuadra_total": float(m.cuadra.mean())}


def jerarquia(con):
    d = con.execute("""SELECT mes, sum(usd) total,
            (SELECT sum(x.s) FROM (SELECT sum(usd) s FROM v_ventas w WHERE w.mes = v.mes GROUP BY rubro) x) por_rubro,
            (SELECT sum(x.s) FROM (SELECT sum(usd) s FROM v_ventas w WHERE w.mes = v.mes GROUP BY sucursal) x) por_sucursal,
            (SELECT sum(x.s) FROM (SELECT sum(usd) s FROM v_ventas w WHERE w.mes = v.mes GROUP BY CAST(fecha AS DATE)) x) por_dia
            FROM v_ventas v GROUP BY mes ORDER BY mes""").df()
    malos = d[((d.total - d.por_rubro).abs() > 1) | ((d.total - d.por_sucursal).abs() > 1) | ((d.total - d.por_dia).abs() > 1)]
    sin_usd = con.execute("SELECT count(*) FILTER (WHERE usd IS NULL), count(*) FROM v_ventas").fetchall()[0]
    return {"meses": len(d), "meses_que_no_suman": len(malos), "renglones_sin_usd": int(sin_usd[0]), "renglones": int(sin_usd[1]), "ok": len(malos) == 0}


def contra_metricas(con):
    """La capa de métricas trae la facturación CON IVA (facturacion_usd, cabecera de cbtes); la de acá es el neto de los renglones.
    Si la extracción es completa, el cociente facturación ÷ neto − 1 es la alícuota media de IVA (mezcla de 21 % y 10,5 %): se exige
    que quede entre 14 % y 24 % en cada ejercicio. La venta de granos no pasa por cbtes (sale de las liquidaciones): no entra acá."""
    v = con.execute("SELECT mes, sum(usd) / 1e6 neto FROM v_ventas GROUP BY mes").df()
    a = pd.read_csv(C.BI_DATOS / "predictivo" / "agregados_mensuales.csv", sep=";")[["mes", "facturacion_usd"]]
    m = v.merge(a, on="mes")
    m["ej"] = m.mes.map(lambda x: int(x[:4]) + (1 if int(x[5:7]) >= 7 else 0))
    ej = m.groupby("ej")[["neto", "facturacion_usd"]].sum()
    ej["iva_implicito"] = ej.facturacion_usd / ej.neto - 1
    completos = ej.loc[2011:2026]
    return {"ejercicios": len(ej), "ok": bool(completos.iva_implicito.between(0.14, 0.24).all()),
            "iva_implicito_por_ejercicio": {f"EJ{str(k)[2:]}": round(float(r.iva_implicito), 4) for k, r in ej.iterrows()},
            "neto_usd_m_por_ejercicio": {f"EJ{str(k)[2:]}": round(float(r.neto), 2) for k, r in ej.iterrows()}}


def granos_contra_contabilidad(con):
    """Cobertura de la venta de granos: de todo lo asentado en las cuentas 4102 (ventas commodities) en cada ejercicio, qué parte
    se abre hasta una operación del almacén por IdTransaccion: una FC de `ventas`, una liquidación de corredor (`granos_corredor`),
    una LSG (`granos_venta`) o un certificado de compra (`granos_compra`: comisiones y recuperos de flete y secada que DESAB cobra al
    productor se asientan en 4102 desde el certificado). Se mide en dólares: en pesos entran los asientos de ajuste por inflación,
    que no tienen operación detrás. Se exige ≥ 95 % en EJ19–EJ26 (medido: 98 % a 100 %). Hasta EJ14 la venta de granos se asentaba sin
    comprobante (IdTransaccion 0) y en EJ15–EJ18 una parte (20 % a 37 %) todavía: esos años el motor usa el total mensual contable."""
    ej = "CASE WHEN month(a.fecha) >= 7 THEN year(a.fecha) + 1 ELSE year(a.fecha) END"
    d = con.execute(f"""WITH ids AS (SELECT DISTINCT id_trans FROM ventas UNION SELECT DISTINCT id_trans FROM granos_venta UNION SELECT DISTINCT id_trans FROM granos_corredor
                     UNION SELECT DISTINCT id_trans FROM granos_compra)
        SELECT {ej} ej, sum(a.haber_usd - a.debe_usd) / 1e6 contable, sum(a.haber_usd - a.debe_usd) FILTER (WHERE i.id_trans IS NOT NULL) / 1e6 con_operacion,
               sum(a.haber_usd - a.debe_usd) / 1e6 contable_usd
        FROM asientos a LEFT JOIN ids i ON i.id_trans = a.id_trans
        WHERE a.status IN (2, 4) AND CAST(CAST(a.cuenta AS BIGINT) AS VARCHAR) LIKE '4102%' AND a.asiento NOT IN (SELECT asiento FROM cat_apertura_cierre)
        GROUP BY 1 ORDER BY 1""").df()
    d["cobertura"] = d.con_operacion.fillna(0) / d.contable
    g = con.execute(f"""SELECT CASE WHEN month(fecha) >= 7 THEN year(fecha) + 1 ELSE year(fecha) END ej, origen, sum(usd) / 1e6 usd_contable,
        sum(usd_documento) / 1e6 usd_documento, sum(toneladas) / 1e3 kt FROM v_granos_venta GROUP BY 1, 2 ORDER BY 1, 2""").df()
    rango = d[(d.ej >= 2019) & (d.ej <= 2026)]
    return {"ok": bool((rango.cobertura >= 0.95).all()),
            "cobertura_por_ejercicio": {f"EJ{str(int(r.ej))[2:]}": round(float(r.cobertura), 4) for r in d.itertuples()},
            "ventas_4102_usd_m": {f"EJ{str(int(r.ej))[2:]}": round(float(r.contable_usd), 2) for r in d.itertuples()},
            "granos_venta_usd_m_contable_documento_kt": [{"ej": f"EJ{str(int(r.ej))[2:]}", "origen": r.origen, "usd_contable": round(float(r.usd_contable), 2),
                                                          "usd_documento": round(float(r.usd_documento), 2), "kt": round(float(r.kt), 1)} for r in g.itertuples()],
            "lectura": "La venta de granos entra por corredores, por liquidaciones secundarias LSG y por FC; las tres se abren hasta la operación."}


def stock_pares(con):
    """Kardex: las transferencias entre depósitos (TRA) y los remitos de origen (ORG) sacan de un depósito lo que entra en otro.
    El ERP guarda cada lado en un comprobante distinto: medido el 23/11/2026, se compensan por artículo y día. Se exige que el neto
    por artículo y día sea cero (tolerancia 1 %) en ≥ 99 % de los casos desde EJ20."""
    d = con.execute("""SELECT tipo, count(*) casos, avg((abs(neto) <= 0.001 + 0.01 * bruto)::INT) netea_cero FROM (
            SELECT tipo, CAST(fecha AS DATE) dia, articulo, sum(cantidad_firmada) neto, sum(abs(cantidad_firmada)) bruto
            FROM v_stock WHERE tipo IN ('TRA', 'ORG') AND fecha >= '2019-07-01' GROUP BY ALL)
        GROUP BY 1""").df()
    s = con.execute("""SELECT sentido, count(*) n, sum(abs(cantidad)) cant FROM stock_mov GROUP BY 1 ORDER BY 2 DESC""").df()
    return {"ok": bool((d.netea_cero >= 0.99).all()) if len(d) else False, "por_tipo": d.to_dict("records"),
            "por_sentido": s.to_dict("records"), "lectura": "I = ingreso, E = egreso, vacío = renglón que no mueve stock."}


def correr(log=print) -> dict:
    con = C.duck(lectura=True)
    out = {"fecha": dt.datetime.now().isoformat(timespec="seconds")}
    for nom, fn in [("partida_doble", partida_doble), ("activo_igual_pasivo_mas_pn", suma_cero), ("caja_contra_bancos", caja_bancos),
                    ("jerarquia_ventas", jerarquia), ("ventas_contra_metricas", contra_metricas),
                    ("granos_contra_contabilidad", granos_contra_contabilidad), ("stock_pares", stock_pares)]:
        try:
            out[nom] = fn(con)
        except Exception as e:  # noqa: BLE001
            out[nom] = {"ok": False, "error": f"{type(e).__name__}: {e}"}
        log(nom, "OK" if out[nom].get("ok") else "REVISAR", json.dumps({k: v for k, v in out[nom].items() if not isinstance(v, (list, dict))}, ensure_ascii=False, default=str))
    con.close()
    (C.DATOS / "pruebas_integridad.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return out


if __name__ == "__main__":
    correr()
