"""Diccionario de datos: inventario vivo de la base `gestion` (information_schema, sólo lectura) y mapeo campo → entidad del modelo
normalizado JPR. Genera datos/diccionario/inventario_tablas.csv, columnas_nucleo.csv y DICCIONARIO.md.

    python -X utf8 -m motor_proyeccion.diccionario
"""
from __future__ import annotations

import datetime as dt
import re

import pandas as pd

from . import config as C
from .extraer import CATALOGOS, HECHOS

SALIDA = C.DATOS / "diccionario"
ENTIDAD = {"ventas": "Venta (renglón de comprobante FC/NC/ND)", "compras": "Compra (renglón de comprobante de proveedor)",
           "cobros": "Cobro (valor recibido de un cliente)", "pagos": "Pago (valor entregado a un proveedor)",
           "banco_mov": "Movimiento bancario (libro banco del ERP)", "asientos": "Asiento contable (renglón)",
           "granos_venta": "Venta de granos por liquidación secundaria (LSG, LSA, LSC)", "granos_corredor": "Venta de granos por corredor (renglón de su liquidación)",
           "granos_compra": "Compra de granos al productor (certificado CEC/CEB, incluido canje)", "stock_mov": "Movimiento de stock (renglón de remito: kardex)",
           "aplicaciones": "Aplicación de un comprobante a otro (recibo u orden de pago que cancela una factura)",
           "facturas": "Cabecera de comprobante de cliente (FC, ND, NC) con total en pesos y en USD"}
SIGNIFICADO = {
    "id_trans": "Identificador de la transacción en Clarion (clave del comprobante)", "renglon": "Número de renglón dentro del comprobante",
    "item": "Número de ítem dentro de la transacción", "fecha": "Fecha de la operación", "tipo": "Tipo de comprobante (FC, NC, ND, OP…)",
    "letra": "Letra del comprobante", "nro": "Número del comprobante", "sucursal": "Sucursal (cat_sucursales)", "cliente": "Cliente (cat_clientes)",
    "proveedor": "Proveedor (cat_proveedores)", "vendedor": "Vendedor", "cond_vta": "Condición de venta (plazo)", "vence": "Fecha de vencimiento",
    "moneda": "Moneda del comprobante (1 pesos, 2 dólares)", "tc": "Cotización del dólar usada por el ERP en la operación",
    "articulo": "Artículo o producto (cat_articulos)", "rubro": "Rubro del artículo", "subrubro": "Subrubro del artículo",
    "cantidad": "Cantidad (negativa en notas de crédito: el importe ya resta)", "unit_ars": "Precio unitario en pesos", "unit_usd": "Precio unitario en dólares",
    "neto_ars": "Importe neto de IVA en pesos", "neto_usd": "Importe neto en dólares", "iva_ars": "IVA en pesos", "costo_unit": "Costo unitario registrado",
    "tasa_iva": "Alícuota de IVA (1 = 21 %, 2 = 10,5 %)", "pago_est": "Fecha de pago estimada", "cuenta": "Cuenta contable (cat_cuentas)",
    "fecha_valor": "Fecha valor del medio de pago", "fecha_caja": "Fecha de ingreso o egreso en caja", "forma": "Forma de pago (CH3 cheque, DEP, TAR, CER granos…)",
    "cbte_tipo": "Tipo del comprobante que originó el valor (NC y AJU no son medios de cobro)", "banco": "Banco interno del ERP (cat_bancos)",
    "ban_cta": "Cuenta bancaria dentro del banco", "importe": "Importe en la moneda del valor", "importe_ars": "Importe en pesos", "importe_usd": "Importe en dólares (falta en parte de los cobros desde EJ22)",
    "status": "Estado del registro en el ERP", "rechazo": "Fecha de rechazo del cheque", "echeq": "Marca de cheque electrónico", "diferido": "Pago diferido",
    "fecha_acred": "Fecha de acreditación en el banco", "fecha_conc": "Fecha de conciliación", "tipo_mov": "Tipo de movimiento bancario",
    "tipo2": "Clase del movimiento", "concepto": "Concepto del movimiento", "cuenta_gasto": "Cuenta contable del gasto bancario", "id_orig": "Transacción de origen",
    "asiento": "Número interno del asiento", "tipo_asiento": "Tipo de asiento (O apertura, 0 cierre)", "ejercicio": "Ejercicio contable",
    "centro": "Centro de costo", "debe": "Debe en pesos", "haber": "Haber en pesos", "debe_usd": "Debe en dólares", "haber_usd": "Haber en dólares",
    "tipo_cbte": "Tipo del comprobante que originó el asiento", "uneg": "Unidad de negocio",
}


def generar(log=print) -> dict:
    SALIDA.mkdir(parents=True, exist_ok=True)
    with C.sesion() as s:
        inv = pd.DataFrame(s.filas("SELECT table_name tabla, table_rows filas_aprox, ROUND((data_length+index_length)/1e6,1) mb, "
                                   "create_time creada, update_time actualizada FROM information_schema.tables WHERE table_schema = DATABASE()"))
        cols = pd.DataFrame(s.filas("SELECT table_name tabla, column_name columna, data_type tipo, ordinal_position pos FROM information_schema.columns "
                                    "WHERE table_schema = DATABASE()"))
    inv["filas_aprox"] = pd.to_numeric(inv.filas_aprox, errors="coerce").fillna(0).astype(int)
    inv = inv.sort_values("filas_aprox", ascending=False)
    inv.to_csv(SALIDA / "inventario_tablas.csv", index=False, encoding="utf-8")
    # mapeo: cada columna extraída → su origen en Clarion (tabla.columna) y su significado
    filas = []
    for t, (sql, _, _) in HECHOS.items():
        for orig, alias in re.findall(r"(\w+\.\w+)\s+(\w+)\s*(?:,|\n|FROM)", sql.split("FROM")[0] + " FROM"):
            filas.append({"tabla_local": t, "entidad": ENTIDAD.get(t, t), "campo": alias, "origen_clarion": orig, "significado": SIGNIFICADO.get(alias, "")})
    for t, sql in CATALOGOS.items():
        for orig, alias in re.findall(r"((?:TRIM\()?\w+(?:\.\w+)?\)?)\s+(\w+)\s*(?:,|FROM)", sql.split("FROM")[0] + " FROM"):
            filas.append({"tabla_local": t, "entidad": "Catálogo", "campo": alias, "origen_clarion": orig, "significado": SIGNIFICADO.get(alias, "")})
    mapa = pd.DataFrame(filas)
    mapa.to_csv(SALIDA / "mapeo_campos.csv", index=False, encoding="utf-8")
    nucleo = ["cbtes", "cbtesitems", "compras", "comprasitems", "valores", "op_valores", "ban_ctas_mov", "ban_ctas", "asientos", "asientos_items",
              "plan_cuentas", "articulos", "rubros", "clientes", "proveedores", "sucursales", "remitos", "remitositems", "costos", "fijaciones"]
    cols[cols.tabla.isin(nucleo)].sort_values(["tabla", "pos"]).to_csv(SALIDA / "columnas_nucleo.csv", index=False, encoding="utf-8")
    md = [f"# Diccionario de datos · base `gestion` (réplica de Clarion)", "",
          f"Inventario vivo del {dt.date.today():%d/%m/%Y}: **{len(inv)} tablas**, {int((inv.filas_aprox > 0).sum())} con filas, "
          f"unos **{inv.filas_aprox.sum() / 1e6:,.1f} millones de filas** y {inv.mb.sum() / 1e3:,.1f} GB. Las filas son la estimación de "
          "`information_schema` (InnoDB): sirven para dimensionar, no para cuadrar.", "",
          "## Tablas más grandes", "", "| Tabla | Filas aprox. | MB |", "|---|---:|---:|"]
    md += [f"| `{r.tabla}` | {r.filas_aprox:,} | {r.mb:,.0f} |" for r in inv.head(30).itertuples()]
    md += ["", "## Mapeo al modelo normalizado (grano = operación)", ""]
    for t in list(HECHOS) + list(CATALOGOS):
        sub = mapa[mapa.tabla_local == t]
        md += [f"### `{t}` · {sub.entidad.iloc[0] if len(sub) else ''}", "", "| Campo | Origen en Clarion | Significado |", "|---|---|---|"]
        md += [f"| `{r.campo}` | `{r.origen_clarion}` | {r.significado} |" for r in sub.itertuples()]
        md.append("")
    (SALIDA / "DICCIONARIO.md").write_text("\n".join(md), encoding="utf-8")
    log(f"{len(inv)} tablas · {len(mapa)} campos mapeados → {SALIDA}")
    return {"tablas": len(inv), "filas": int(inv.filas_aprox.sum()), "campos": len(mapa)}


if __name__ == "__main__":
    generar()
