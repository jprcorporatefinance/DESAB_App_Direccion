"""Adaptador Clarion → modelo normalizado JPR (grano = OPERACIÓN), en DuckDB local.

Cada tabla de hechos guarda un renglón por operación con: fecha, comprobante, contraparte, sucursal, artículo o cuenta, importe en
pesos y en dólares (cuando el ERP lo trae) y moneda. Es el átomo del drill-down: cualquier celda proyectada o real se abre hasta acá.

Extracción incremental: la primera vez baja toda la historia en tandas (por trimestre; los asientos, por mes) y después sólo la
ventana móvil de los últimos MOTOR_REEXTRAER_MESES meses, porque Clarion registra cierres y correcciones con fecha pasada. En esa
ventana se borra lo local y se vuelve a bajar: la base del cliente nunca se toca (sólo SELECT, transacción READ ONLY).

    python -X utf8 -m motor_proyeccion.extraer [--completo] [--tabla ventas,...]
"""
from __future__ import annotations

import argparse
import datetime as dt
import time

import pandas as pd

from . import config as C

# tabla local → (consulta con {desde} y {hasta}, columna de fecha local, tanda)
HECHOS = {
    "ventas": ("""SELECT c.IdTransaccion id_trans, i.NroRenglon renglon, c.Fecha fecha, c.TipoCbte tipo, c.Letra_Cbte letra, c.NroCbte nro,
        c.IdSucursal sucursal, c.IdCliente cliente, c.IdVendedor vendedor, c.IdCondVta cond_vta, c.FecVenc vence, c.IdMoneda moneda,
        c.CotizacionM2 tc, i.IdArticulo articulo, i.Rubro rubro, i.SubRubro subrubro, i.Cantidad cantidad,
        i.ImporteUnitario unit_ars, i.ImporteUnitarioM2 unit_usd, i.ImporteNeto neto_ars, i.Iva_Insc iva_ars, i.Costo costo_unit, i.IdTasaIva tasa_iva
        FROM cbtes c JOIN cbtesitems i ON i.IdTransaccion = c.IdTransaccion
        WHERE c.IDStatus <> 0 AND c.TipoCbte IN ('FC','NC','ND') AND c.Fecha >= '{desde}' AND c.Fecha < '{hasta}'""", "fecha", "trimestre"),
    "compras": ("""SELECT c.idtransaccion id_trans, i.NroRenglon renglon, c.Fecha fecha, c.TipoCbte tipo, c.Letra_Cbte letra, c.NroCbte nro,
        c.IdSucursal sucursal, c.IdProveedor proveedor, c.Fecha_Vto vence, c.Fecha_Pago_Est pago_est, c.IdMoneda moneda, c.CotizacionM2 tc,
        i.IdProducto articulo, i.IdCuenta cuenta, i.Cantidad cantidad, i.Importe_Unitario unit_ars, i.Importe_UnitarioM2 unit_usd,
        i.Importe_Neto neto_ars, i.Importe_NetoM2 neto_usd, i.IVA_Inscripto iva_ars
        FROM compras c JOIN comprasitems i ON i.IdTransaccion = c.idtransaccion
        WHERE c.IdStatus <> 0 AND c.Fecha >= '{desde}' AND c.Fecha < '{hasta}'""", "fecha", "trimestre"),
    "cobros": ("""SELECT v.IdTransaccion id_trans, v.IdItem item, v.Fecha_Alta fecha, v.Fecha_Vence vence, v.Fecha_Valor fecha_valor,
        v.Fecha_Caja fecha_caja, v.IdCliente cliente, v.IdSucursal sucursal, v.IdFormaDePago forma, v.CbteTipo cbte_tipo, v.IdBanco banco,
        v.IdBan_Cta ban_cta, v.IdMoneda moneda, v.Importe importe, v.ImporteM1 importe_ars, v.ImporteM2 importe_usd, v.CotizacionM2 tc,
        v.IdStatus status, v.Fecha_Rechazo rechazo, v.Echeq echeq
        FROM valores v WHERE v.IdCliente > 0 AND v.IdStatus <> 0 AND v.Fecha_Alta >= '{desde}' AND v.Fecha_Alta < '{hasta}'""", "fecha", "anio"),
    "pagos": ("""SELECT o.idtransaccion id_trans, o.IdItem item, o.Fecha_Alta fecha, o.Fecha_Vence vence, o.Fecha_Valor fecha_valor,
        o.Fecha_Caja fecha_caja, o.IdProveedor proveedor, o.IdSucursal sucursal, o.IdFormaDePago forma, o.IdBanco banco, o.IdBan_Cta ban_cta,
        o.IdMoneda moneda, o.Importe importe, o.importeM1 importe_ars, o.importeM2 importe_usd, o.cotizacionM2 tc, o.IdStatus status,
        o.Es_Diferido diferido, o.IdCuentaContable cuenta
        FROM op_valores o WHERE o.IdStatus <> 0 AND o.Fecha_Alta >= '{desde}' AND o.Fecha_Alta < '{hasta}'""", "fecha", "anio"),
    "banco_mov": ("""SELECT m.IdTransaccion id_trans, m.IdItem item, m.Fecha fecha, m.Fecha_Acred fecha_acred, m.Fecha_Conciliacion fecha_conc,
        m.IdBanco banco, m.IdBan_Cta ban_cta, m.IdSucursal sucursal, m.TipoCbte tipo, m.Tipo_Movim tipo_mov, m.Forma forma, m.Tipo tipo2,
        m.IdStatus status, m.Concepto concepto, m.IdCta_Gasto cuenta_gasto, m.IdMoneda moneda, m.Importe importe, m.ImporteM2 importe_usd,
        m.CotizacionM2 tc, m.IdTransaccion_orig id_orig, m.IdProveedor proveedor
        FROM ban_ctas_mov m WHERE m.Fecha >= '{desde}' AND m.Fecha < '{hasta}'""", "fecha", "anio"),
    "asientos": ("""SELECT ai.IdAsiento asiento, ai.NroItem item, ai.Fecha fecha, a.IdStatus status, a.Tipo tipo_asiento, a.IdEjercicio ejercicio,
        ai.IdCuenta cuenta, ai.IdCentro_Costo centro, ai.IdSucursal sucursal, ai.Debe debe, ai.Haber haber, ai.ImporteM2DB debe_usd,
        ai.ImporteM2CR haber_usd, ai.CotizacionM2 tc, ai.Tipo_Cbte tipo_cbte, ai.NroCbte nro, ai.IdCliente cliente, ai.IdProveedor proveedor,
        ai.IdBanco banco, ai.IdBan_Cta ban_cta, ai.IdTransaccion id_trans, ai.IdUneg uneg
        FROM asientos_items ai JOIN asientos a ON a.Id = ai.IdAsiento
        WHERE ai.Fecha >= '{desde}' AND ai.Fecha < '{hasta}'""", "fecha", "mes"),
}
# asientos_items no tiene IdSucursal: se toma de la cabecera
HECHOS["asientos"] = (HECHOS["asientos"][0].replace("ai.IdSucursal sucursal", "a.IdSucursal sucursal"), "fecha", "mes")

# Granos y stock (sumados el 23/11/2026, aprobado). Relevado contra la contabilidad (cuentas 4102 «ventas commodities»):
# - La venta de granos entra por dos vías: facturas FC comunes (ya están en `ventas`, asiento tipo FCV) y liquidaciones secundarias
#   LSG (más sus ajustes LSA y LSC). Las LSG figuran en cbtes pero SIN renglones: el detalle (cereal, kilos, precio) está en
#   lsg_liquidaciones. Cubre desde jul-2015.
# - La compra de granos a productores (y el canje) es el certificado de liquidación CEC (CEB en 2014–2016): certificados_c.
#   lpg_liquidaciones es la copia informada a ARCA de esas mismas compras (control fiscal, no se baja).
# - Stock: el libro de movimientos es remitositems (cbtesitems no mueve stock), cabecera remitos.IdStatus <> 0.
HECHOS["granos_venta"] = ("""SELECT l.IdTransaccion id_trans, l.TipoCbte tipo, l.FechaLiquidacion fecha, l.Fecha_Vence vence, l.IdSucursal sucursal,
        l.IdComprador comprador, l.IdCorredor corredor, l.IdCereal cereal, l.IdPuerto puerto, l.KilosLiquidados kilos,
        l.PrecioOperacionTn precio_tn_ars, l.PrecioRefTn precio_ref_tn_ars, l.CotizacionM2 tc, l.Subtotal subtotal_ars, l.Iva iva_ars,
        l.TotalDeducciones deducciones_ars, l.TotalPercepciones percepciones_ars, l.NetoLiquidacion neto_ars, l.Es_Canje es_canje,
        l.EsContradocumento contradoc, l.IdTransContrato contrato, l.IdStatus status,
        l.AD_Subtotal ad_subtotal_ars, l.AC_Subtotal ac_subtotal_ars, l.SubtotalDebCre debcre_ars, l.SubtotalGeneral subtotal_general_ars
        FROM lsg_liquidaciones l WHERE l.IdStatus <> 0 AND l.FechaLiquidacion >= '{desde}' AND l.FechaLiquidacion < '{hasta}'""", "fecha", "anio")
# Venta de granos por corredores (medido el 23/11/2026: es la vía principal, unos 38 M USD en EJ26; asiento tipo FCV en 4102).
# ctacte_corredor guarda cada liquidación del corredor (LPC parcial, finales, comisiones, retenciones) con cereal, kilos y precio.
# El asiento coincide con NetoGravadoV del renglón (ej.: LPC 3310-08828271, 41,4 M de pesos).
HECHOS["granos_corredor"] = ("""SELECT k.idtransaccion id_trans, k.NroRenglon renglon, k.TipoCbte tipo, k.Clasif clasif, k.Fecha fecha, k.Fecha_Vence vence,
        k.Fecha_Contable fecha_contable, k.IdSucursal sucursal, k.IdCorredor corredor, k.IdExportador exportador, k.IdCereal cereal,
        k.Cantidad kilos, k.Precio_Venta precio_tn_ars, k.IdMoneda moneda, k.CotizacionM2 tc, k.Importe importe_ars, k.ImporteM2 importe_usd,
        k.NetoGravadoV neto_venta_ars, k.ExentoV exento_venta_ars, k.NoGravadoV no_gravado_venta_ars, k.AforoPesos aforo_ars, k.Iva iva_ars,
        k.Es_Granos es_granos, k.Es_Comision es_comision, k.Es_Canje es_canje, k.Es_Propia es_propia, k.Es_Contra es_contra,
        k.NroContrato contrato, k.IdTRans_Contrato id_contrato, k.IdStatus status
        FROM ctacte_corredor k WHERE k.IdStatus <> 0 AND k.Fecha >= '{desde}' AND k.Fecha < '{hasta}'""", "fecha", "anio")
HECHOS["granos_compra"] = ("""SELECT c.IdTransaccion id_trans, c.TipoCbte tipo, c.Fecha fecha, c.Fecha_Vto vence, c.IdSucursal sucursal,
        c.IdProductor productor, c.IdCorredor corredor, c.Cod_Cereal cereal, c.Kilos_Liquidados kilos, c.Precio_Operacion precio_tn_ars,
        c.Precio_Refer precio_ref_tn_ars, c.CotizacionM2 tc, c.Importe_Bruto bruto_ars, c.Importe_IVA iva_ars,
        c.Importe_Tot_Deducciones deducciones_ars, c.Total_Retenciones retenciones_ars, c.Neto_A_Pagar neto_ars, c.EsCanje es_canje,
        c.TipoLiquidacion tipo_liq, c.EsContradocumento contradoc, c.IdTrans_Compra id_compra, c.IdStatus status
        FROM certificados_c c WHERE c.IdStatus <> 0 AND c.Fecha >= '{desde}' AND c.Fecha < '{hasta}'""", "fecha", "anio")
HECHOS["stock_mov"] = ("""SELECT i.IdTransaccion id_trans, i.Renglon renglon, i.Fecha fecha, r.Tipo_Cbte tipo, i.Sentido sentido,
        i.IdDeposito deposito, i.IdDepositoRela deposito_rela, i.IdSucursal sucursal, i.IdArticulo articulo, i.IdRubro rubro,
        i.Cantidad cantidad, i.Relacion relacion, i.IdCliente cliente, i.IdProveedor proveedor, i.IdTransaccionOrig id_orig,
        i.ImporteUnitario unit, i.IdMoneda moneda, i.CotizacionM2 tc, i.CMB_Costo cmb_costo, r.Consignacion consignacion, i.IdStatus status_item
        FROM remitositems i JOIN remitos r ON r.IdTransaccion = i.IdTransaccion
        WHERE r.IdStatus <> 0 AND i.IdArticulo <> 0 AND i.Fecha >= '{desde}' AND i.Fecha < '{hasta}'""", "fecha", "trimestre")
# Aplicaciones de comprobantes: qué recibo (RA), orden de pago (OP), liquidación de granos (COM/LSG) o nota canceló qué factura y cuándo.
# Es el vínculo factura → cobro que usa la caja causal; la Fase 4 aprende de acá los días reales entre factura y cobro.
HECHOS["aplicaciones"] = ("""SELECT a.IdAplicabilidad id_aplic, a.IdTrans_Origen id_origen, a.TipoCbte tipo_origen, a.IdTrans_Destino id_destino,
        a.TipoCbte_D tipo_destino, a.IdCliente cliente, a.IdProveedor proveedor, a.IdSucursal sucursal, a.Fecha fecha, a.Fecha_O fecha_origen,
        a.Fecha_D fecha_destino, a.Fecha_Vto vence, a.FechaVtoDeuda vence_deuda, a.Importe importe, a.ImporteM2 importe_m2,
        a.CotizacionM2 tc, a.CotizacionDeuda tc_deuda, a.Es_Granos es_granos, a.IdFPago forma, a.IdStatus status
        FROM cbtes_aplica_val a WHERE a.IdStatus <> 0 AND a.Fecha >= '{desde}' AND a.Fecha < '{hasta}'""", "fecha", "anio")
# Cabecera de comprobantes de clientes (total con IVA en la moneda del comprobante y en USD), para el patrón de cobro.
HECHOS["facturas"] = ("""SELECT c.IdTransaccion id_trans, c.TipoCbte tipo, c.Fecha fecha, c.FecVenc vence, c.IdCliente cliente, c.IdSucursal sucursal,
        c.IdCondVta cond_vta, c.IdMoneda moneda, c.CotizacionM2 tc, c.ImporteTotalM2 total_usd, c.ImporteTotal total_ars
        FROM cbtes c WHERE c.IDStatus <> 0 AND c.IdCliente > 0 AND c.TipoCbte IN ('FC', 'ND', 'NC')
        AND c.Fecha >= '{desde}' AND c.Fecha < '{hasta}'""", "fecha", "anio")

CATALOGOS = {
    "cat_articulos": "SELECT Codigo articulo, TRIM(Descripcion) descripcion, Jerarquia jerarquia, CodigoProducto producto, CodigoIva iva, Es_Servicio3 servicio FROM articulos",
    # asientos de apertura y de cierre: en DESAB el Tipo 'O' es el de los asientos normales; la apertura es Tipo 'O' con concepto
    # «APERTURA EJERCICIO…» y el cierre es Tipo '0' (relevado en bancos/erp.py). Se excluyen al medir movimientos del período.
    "cat_apertura_cierre": "SELECT Id asiento, Fecha fecha, Tipo tipo, TRIM(Concepto) concepto FROM asientos WHERE Tipo = '0' OR (Tipo = 'O' AND Concepto LIKE 'APERTURA%')",
    "cat_rubros": "SELECT Codigo rubro, TRIM(Descripcion) descripcion, Jerarquia jerarquia FROM rubros",
    "cat_cuentas": "SELECT IdCuenta cuenta, CodCuenta codigo, TRIM(Descripcion) descripcion, IdCuenta_Padre padre, Nivel nivel, EsImputable imputable, Tipo_Saldo tipo_saldo, Clase clase FROM plan_cuentas",
    "cat_bancos": "SELECT b.IdBanco banco, b.IdBan_Cta ban_cta, TRIM(k.Descripcion) banco_nombre, TRIM(b.Descripcion) descripcion, b.IdMoneda moneda, b.IdCuentaDebitos cuenta, TRIM(p.Descripcion) cuenta_nombre FROM ban_ctas b LEFT JOIN bancos k ON k.IdBanco=b.IdBanco LEFT JOIN plan_cuentas p ON p.IdCuenta=b.IdCuentaDebitos",
    "cat_sucursales": "SELECT IdSucursal sucursal, TRIM(Descripcion) descripcion FROM sucursales",
    "cat_clientes": "SELECT IdCliente cliente, TRIM(Razon_Social) nombre, IdTipo_Cliente tipo, IdVendedor vendedor, IdZona zona, IdSucursal sucursal, Fecha_Alta alta FROM clientes",
    "cat_proveedores": "SELECT IdProveedor proveedor, TRIM(Descripcion) nombre, IdTipo_Prov tipo, IdProv_Clasif clasif FROM proveedores",
    "cat_cereales": "SELECT Cod_Cereal cereal, MAX(TRIM(Descripcion)) nombre FROM cereal GROUP BY Cod_Cereal",
    "cat_depositos": "SELECT IdDeposito deposito, MIN(IdSucursal) sucursal, MIN(TRIM(Descripcion)) nombre FROM depositos GROUP BY IdDeposito",
    # Tabla de costos del ERP: fila = mes (IdMes), columnas Enero…Diciembre; el ERP la reescribe y sólo guarda los últimos 12 meses.
    # Se baja entera cada día y además se agrega una foto fechada a costos_fotos, para que la historia quede de acá en adelante.
    "cat_costos": """SELECT CodArt articulo, IdSucursal sucursal, OrigenCosto origen, IdMes fila, Enero c01, Febrero c02, Marzo c03, Abril c04,
        Mayo c05, Junio c06, Julio c07, Agosto c08, Septiembre c09, Octubre c10, Noviembre c11, Diciembre c12 FROM costos""",
}


def _tandas(desde: dt.date, hasta: dt.date, tanda: str):
    paso = {"mes": 1, "trimestre": 3, "anio": 12}[tanda]
    a = dt.date(desde.year, desde.month, 1)
    while a < hasta:
        m = a.month - 1 + paso
        b = dt.date(a.year + m // 12, m % 12 + 1, 1)
        yield a, min(b, hasta)
        a = b


def _x(con, sql, params=None):
    """Ejecuta una orden sin resultado útil y lo consume (DuckDB 2.0 no admite otra orden con un resultado pendiente)."""
    r = con.execute(sql, params) if params is not None else con.execute(sql)
    try:
        r.fetchall()
    except Exception:
        pass


def _control(con):
    _x(con, "CREATE TABLE IF NOT EXISTS _control (tabla VARCHAR PRIMARY KEY, extraido_hasta DATE, filas BIGINT, actualizado TIMESTAMP, segundos DOUBLE)")


def _guardar(con, tabla: str, df: pd.DataFrame, col_fecha: str | None, desde=None, hasta=None):
    existe = con.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_name = ?", [tabla]).fetchall()[0][0]
    con.register("_df", df)
    if not existe:
        _x(con, f"CREATE TABLE {tabla} AS SELECT * FROM _df")
    else:
        if col_fecha:
            _x(con, f"DELETE FROM {tabla} WHERE {col_fecha} >= ? AND {col_fecha} < ?", [desde, hasta])
        else:
            _x(con, f"DELETE FROM {tabla}")
        cols = [r[0] for r in con.execute(f"DESCRIBE {tabla}").fetchall()]
        _x(con, f"INSERT INTO {tabla} SELECT {', '.join(cols)} FROM _df")
    con.unregister("_df")


def _df(filas: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(filas)
    for c in df.columns:
        if c in ("fecha", "vence", "fecha_valor", "fecha_caja", "fecha_acred", "fecha_conc", "pago_est", "rechazo", "alta", "fecha_contable", "fecha_origen", "fecha_destino", "vence_deuda"):
            df[c] = pd.to_datetime(df[c], errors="coerce")
    return df


def extraer(completo: bool = False, tablas: list[str] | None = None, log=print) -> dict:
    hoy = dt.date.today()
    hasta = hoy + dt.timedelta(days=1)
    res = {}
    with C.sesion() as s:
        con = C.duck()
        _control(con)
        for t, sql in CATALOGOS.items():
            if tablas and t not in tablas and "catalogos" not in tablas:
                continue
            t0 = time.time()
            df = _df(s.filas(sql))
            _guardar(con, t, df, None)
            _x(con, "INSERT OR REPLACE INTO _control VALUES (?, ?, ?, now(), ?)", [t, hoy, len(df), time.time() - t0])
            res[t] = len(df)
            log(f"{t}: {len(df):,} filas")
            if t == "cat_costos" and len(df):
                _x(con, "CREATE TABLE IF NOT EXISTS costos_fotos AS SELECT CAST(NULL AS DATE) fecha_foto, * FROM cat_costos WHERE false")
                _x(con, "DELETE FROM costos_fotos WHERE fecha_foto = ?", [hoy])
                _x(con, "INSERT INTO costos_fotos SELECT CAST(? AS DATE), * FROM cat_costos", [hoy])
        for t, (sql, col, tanda) in HECHOS.items():
            if tablas and t not in tablas:
                continue
            t0 = time.time()
            ctl = (con.execute("SELECT extraido_hasta FROM _control WHERE tabla = ?", [t]).fetchall() or [None])[0]
            if completo or not ctl:
                desde = dt.date.fromisoformat(C.INICIO)
                if ctl:
                    _x(con, f"DROP TABLE IF EXISTS {t}")
            else:
                u = ctl[0]
                m = u.month - 1 - C.REEXTRAER_MESES
                desde = dt.date(u.year + m // 12, m % 12 + 1, 1)
            n = 0
            for a, b in _tandas(desde, hasta, tanda):
                df = _df(s.filas(sql.format(desde=a.isoformat(), hasta=b.isoformat())))
                if len(df):
                    _guardar(con, t, df, col, pd.Timestamp(a), pd.Timestamp(b))
                elif con.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_name = ?", [t]).fetchall()[0][0]:
                    _x(con, f"DELETE FROM {t} WHERE {col} >= ? AND {col} < ?", [pd.Timestamp(a), pd.Timestamp(b)])
                n += len(df)
                log(f"  {t} {a}…{b}: {len(df):,} filas ({s.ultimo_s} s)")
            total = con.execute(f"SELECT COUNT(*) FROM {t}").fetchall()[0][0]
            _x(con, "INSERT OR REPLACE INTO _control VALUES (?, ?, ?, now(), ?)", [t, hoy, total, time.time() - t0])
            res[t] = {"bajadas": n, "total_local": total, "desde": desde.isoformat(), "segundos": round(time.time() - t0)}
            log(f"{t}: {n:,} filas bajadas desde {desde}; {total:,} en el almacén local ({res[t]['segundos']} s)")
        con.close()
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--completo", action="store_true")
    ap.add_argument("--tabla", default="")
    a = ap.parse_args()
    extraer(a.completo, [x for x in a.tabla.split(",") if x] or None)
