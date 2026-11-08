-- Tesorería · Caja por causa (caja_causal.py). Consultas de sólo lectura sobre la réplica `gestion`.
-- Cada una sale de la tabla del módulo que origina el movimiento (órdenes de pago, valores, recibos, subdiario de bancos),
-- no de los saldos contables. Se corren con «Actualizar comportamiento» (≈ 30 s) y se guardan en el SQLite del módulo.

-- name: cc_pago_mix
-- Con qué paga DESAB a cada proveedor (12 meses): cada instrumento de las órdenes de pago, por mes, en la moneda del
-- instrumento. CHE = cheque propio (plazo = fecha del cheque − emisión), CH3/TAR = cheques y cupones de clientes que se
-- endosan, DEP/MB/EFE = transferencia o efectivo, NC/COM/AC/LC/CER = se cancela sin caja, I.B/GAN/IVA/SUS = retenciones.
SELECT o.IdProveedor prv, o.IdFormaDePago fp, DATE_FORMAT(o.Fecha_Alta,'%Y-%m') ym, COUNT(*) n,
       ROUND(SUM(CASE WHEN o.IdMoneda=2 THEN o.Importe ELSE 0 END),2) usd,
       ROUND(SUM(CASE WHEN o.IdMoneda<>2 THEN o.Importe ELSE 0 END),2) ars,
       ROUND(SUM(CASE WHEN o.IdFormaDePago='CHE' THEN GREATEST(DATEDIFF(o.Fecha_Vence,o.Fecha_Alta),0)*ABS(o.Importe) ELSE 0 END),2) dias_x_imp,
       ROUND(SUM(CASE WHEN o.IdFormaDePago='CHE' THEN ABS(o.Importe) ELSE 0 END),2) imp_che
FROM op_valores o
WHERE o.IdStatus=2 AND o.IdProveedor>0 AND o.Fecha_Alta>=DATE_SUB(CURDATE(),INTERVAL 12 MONTH) AND o.Fecha_Alta<=CURDATE()
GROUP BY o.IdProveedor, o.IdFormaDePago, DATE_FORMAT(o.Fecha_Alta,'%Y-%m')

-- name: cc_cobro_mix
-- Con qué paga cada cliente (12 meses): valores de los recibos por medio (CH3 cheque, TAR cupón, DEP/TRF transferencia,
-- EFE efectivo, CER certificado de granos, NC/AJU/AC sin caja). Plazo del cheque = vencimiento − recepción (los
-- recibidos ya vencidos cuentan 0).
SELECT v.IdCliente cli, v.IdFormaDePago fp, DATE_FORMAT(v.Fecha_Alta,'%Y-%m') ym, COUNT(*) n,
       ROUND(SUM(COALESCE(NULLIF(v.ImporteM1,0), v.Importe)),2) ars,
       ROUND(SUM(CASE WHEN v.IdFormaDePago='CH3' THEN GREATEST(DATEDIFF(v.Fecha_Vence,v.Fecha_Alta),0)*ABS(COALESCE(NULLIF(v.ImporteM1,0),v.Importe)) ELSE 0 END),2) dias_x_imp
FROM valores v
WHERE v.IdCliente>0 AND v.IdStatus<>0 AND v.Fecha_Alta>=DATE_SUB(CURDATE(),INTERVAL 12 MONTH) AND v.Fecha_Alta<=CURDATE()
GROUP BY v.IdCliente, v.IdFormaDePago, DATE_FORMAT(v.Fecha_Alta,'%Y-%m')

-- name: cc_cobro_curva
-- Cuándo se cobra lo que se factura: facturas de clientes de los últimos 26 meses por mes de emisión y mes del recibo que
-- las cancela (cbtes_aplica_val, TipoCbte RA). USD.
SELECT DATE_FORMAT(cb.Fecha,'%Y-%m') ym_f, DATE_FORMAT(a.Fecha_O,'%Y-%m') ym_c,
       ROUND(SUM(CASE WHEN cb.IdMoneda=2 THEN a.Importe ELSE a.Importe/NULLIF(a.CotizacionM2,0) END),2) usd
FROM cbtes_aplica_val a JOIN cbtes cb ON cb.IdTransaccion=a.IdTrans_Destino
WHERE a.IdStatus<>0 AND a.TipoCbte='RA' AND a.TipoCbte_D IN ('FC','ND') AND cb.IdCliente>0 AND cb.IDStatus<>0
  AND cb.Fecha>=DATE_SUB(DATE_FORMAT(CURDATE(),'%Y-%m-01'),INTERVAL 26 MONTH)
GROUP BY 1,2

-- name: cc_facturado
-- Facturación a clientes por mes (USD): FC y ND suman, NC resta. Base del cumplimiento contra el presupuesto.
SELECT DATE_FORMAT(Fecha,'%Y-%m') ym, TipoCbte t, ROUND(SUM(ImporteTotalM2),2) usd, COUNT(*) n
FROM cbtes WHERE TipoCbte IN ('FC','ND','NC') AND IDStatus<>0 AND IdCliente>0
  AND Fecha>=DATE_SUB(DATE_FORMAT(CURDATE(),'%Y-%m-01'),INTERVAL 26 MONTH)
GROUP BY 1,2

-- name: cc_pago_curva
-- Cuándo se paga lo que se compra: facturas, liquidaciones y ND de proveedores de los últimos 26 meses por mes de la
-- factura y mes de la orden de pago que las cancela (USD).
SELECT DATE_FORMAT(f.Fecha,'%Y-%m') ym_f, DATE_FORMAT(a.Fecha_O,'%Y-%m') ym_c,
       ROUND(SUM(CASE WHEN f.IdMoneda=2 THEN a.Importe ELSE a.Importe/NULLIF(a.CotizacionM2,0) END),2) usd
FROM cbtes_aplica_val a JOIN ctacte_prov f ON f.idtransaccion=a.IdTrans_Destino AND f.NroRenglon=1
WHERE a.IdStatus<>0 AND a.IdProveedor>0 AND a.TipoCbte='OP' AND a.TipoCbte_D IN ('FC','ND','LI') AND f.IdStatus IN (2,4)
  AND f.Fecha>=DATE_SUB(DATE_FORMAT(CURDATE(),'%Y-%m-01'),INTERVAL 26 MONTH)
GROUP BY 1,2

-- name: cc_pago_banco_mes
-- Lo que se pagó a cada proveedor por banco (transferencia, depósito, efectivo) cada mes, 26 meses: para detectar pagos
-- puntuales (un solo proveedor, un solo mes, muy por encima de lo habitual) y sacarlos de la base del pronóstico.
SELECT o.IdProveedor prv, DATE_FORMAT(o.Fecha_Alta,'%Y-%m') ym,
       ROUND(SUM(CASE WHEN o.IdMoneda=2 THEN ABS(o.Importe) ELSE 0 END),2) usd,
       ROUND(SUM(CASE WHEN o.IdMoneda<>2 THEN ABS(o.Importe) ELSE 0 END),2) ars
FROM op_valores o
WHERE o.IdStatus=2 AND o.IdProveedor>0 AND o.IdFormaDePago IN ('DEP','MB','EFE','TRF')
  AND o.Fecha_Alta>=DATE_SUB(DATE_FORMAT(CURDATE(),'%Y-%m-01'),INTERVAL 26 MONTH) AND o.Fecha_Alta<=CURDATE()
GROUP BY 1,2

-- name: cc_comprado
-- Compras por mes (USD, primer renglón de FC/LI/ND de proveedores): base de la curva de pago.
SELECT DATE_FORMAT(Fecha,'%Y-%m') ym, ROUND(SUM(ABS(ImporteM2)),2) usd
FROM ctacte_prov WHERE NroRenglon=1 AND TipoCbte IN ('FC','LI','ND') AND IdStatus IN (2,4) AND IdProveedor>0
  AND Fecha>=DATE_SUB(DATE_FORMAT(CURDATE(),'%Y-%m-01'),INTERVAL 26 MONTH)
GROUP BY 1

-- name: cc_chp_banco
-- Cheques propios emitidos, desde el subdiario de bancos: fecha en que se debitan (Fecha_Acred) y si ya aparecieron en
-- el extracto (Fecha_Conciliacion). Los conciliados ya se debitaron.
SELECT m.IdBanco b, m.IdBan_Cta c, p.CodCuenta cod, CAST(m.NroCheque_Emitido AS CHAR) nro,
       DATE_FORMAT(m.Fecha,'%Y-%m-%d') emi, DATE_FORMAT(m.Fecha_Acred,'%Y-%m-%d') f, m.IdMoneda mon,
       ROUND(m.Importe,2) imp, ROUND(COALESCE(m.ImporteM2,0),2) usd, DATE_FORMAT(m.Fecha_Conciliacion,'%Y-%m-%d') fcon,
       COALESCE((SELECT MAX(o.IdProveedor) FROM op_valores o WHERE o.idtransaccion=m.IdTransacion_OP AND m.IdTransacion_OP>0),0) prv
FROM ban_ctas_mov m JOIN ban_ctas b ON b.IdBanco=m.IdBanco AND b.IdBan_Cta=m.IdBan_Cta
JOIN plan_cuentas p ON p.IdCuenta=b.IdCuentaDebitos
WHERE m.Tipo_Movim=1 AND m.IdStatus<>0 AND m.Fecha_Conciliacion IS NULL
  AND m.Fecha_Acred>=DATE_SUB(CURDATE(),INTERVAL 30 DAY) AND m.Fecha_Acred<=DATE_ADD(CURDATE(),INTERVAL 730 DAY)

-- name: cc_tc_mes
SELECT DATE_FORMAT(Fecha_Cotiza,'%Y-%m') ym, AVG(Cotizacion) tc FROM monedas_cotiza
WHERE IdMoneda=2 AND Cotizacion>0 AND Fecha_Cotiza>=DATE_SUB(CURDATE(),INTERVAL 28 MONTH) GROUP BY 1

-- name: cc_nombres_prov
SELECT IdProveedor prv, TRIM(Descripcion) nom FROM proveedores

-- name: cc_cli_facturas
-- Facturas y ND de clientes que vencieron entre 30 y 18 meses atrás (18 meses o más de observación): base de la curva
-- real de cobro de cada cliente respecto del vencimiento.
SELECT cb.IdTransaccion id, cb.IdCliente k, DATE_FORMAT(cb.FecVenc,'%Y-%m-%d') fv, ROUND(cb.ImporteTotalM2,2) usd
FROM cbtes cb WHERE cb.TipoCbte IN ('FC','ND') AND cb.IDStatus<>0 AND cb.IdCliente>0 AND cb.ImporteTotalM2>0
  AND cb.FecVenc>=DATE_SUB(CURDATE(),INTERVAL 30 MONTH) AND cb.FecVenc<DATE_SUB(CURDATE(),INTERVAL 18 MONTH)

-- name: cc_cli_aplic
-- Cuándo se cobró cada una (recibos aplicados, USD).
SELECT a.IdTrans_Destino id, DATE_FORMAT(a.Fecha_O,'%Y-%m-%d') f,
       ROUND(SUM(CASE WHEN cb.IdMoneda=2 THEN a.Importe ELSE a.Importe/NULLIF(a.CotizacionM2,0) END),2) usd
FROM cbtes_aplica_val a JOIN cbtes cb ON cb.IdTransaccion=a.IdTrans_Destino
WHERE a.IdStatus<>0 AND a.TipoCbte='RA' AND a.TipoCbte_D IN ('FC','ND') AND cb.IdCliente>0 AND cb.IDStatus<>0 AND cb.ImporteTotalM2>0
  AND cb.FecVenc>=DATE_SUB(CURDATE(),INTERVAL 30 MONTH) AND cb.FecVenc<DATE_SUB(CURDATE(),INTERVAL 18 MONTH)
GROUP BY 1,2

-- name: cc_prv_facturas
-- Facturas, liquidaciones y ND de proveedores que vencieron entre 30 y 18 meses atrás: curva real de pago.
SELECT f.idtransaccion id, f.IdProveedor k, DATE_FORMAT(f.Fecha_Vence,'%Y-%m-%d') fv, ROUND(ABS(f.ImporteM2),2) usd
FROM ctacte_prov f WHERE f.NroRenglon=1 AND f.TipoCbte IN ('FC','LI','ND') AND f.IdStatus IN (2,4) AND f.IdProveedor>0 AND f.ImporteM2<>0
  AND f.Fecha_Vence>=DATE_SUB(CURDATE(),INTERVAL 30 MONTH) AND f.Fecha_Vence<DATE_SUB(CURDATE(),INTERVAL 18 MONTH)

-- name: cc_prv_aplic
-- Cuándo se pagó cada una (órdenes de pago aplicadas, USD; incluye lo cancelado con NC o compensación dentro de la OP).
SELECT a.IdTrans_Destino id, DATE_FORMAT(a.Fecha_O,'%Y-%m-%d') f,
       ROUND(SUM(CASE WHEN f.IdMoneda=2 THEN a.Importe ELSE a.Importe/NULLIF(a.CotizacionM2,0) END),2) usd
FROM cbtes_aplica_val a JOIN ctacte_prov f ON f.idtransaccion=a.IdTrans_Destino AND f.NroRenglon=1
WHERE a.IdStatus<>0 AND a.IdProveedor>0 AND a.TipoCbte='OP' AND a.TipoCbte_D IN ('FC','ND','LI') AND f.IdStatus IN (2,4)
  AND f.Fecha_Vence>=DATE_SUB(CURDATE(),INTERVAL 30 MONTH) AND f.Fecha_Vence<DATE_SUB(CURDATE(),INTERVAL 18 MONTH)
GROUP BY 1,2
