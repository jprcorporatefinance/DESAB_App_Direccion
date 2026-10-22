-- Consultas de la foto del día del flujo de fondos (sólo lectura sobre `gestion`).
-- Cada bloque empieza con "-- name: <nombre>". Sistemas puede ajustarlas sin tocar el código:
-- montar un consultas.sql propio y apuntar DESAB_CONSULTAS a ese archivo.
-- Reglas que vienen validadas de la app de Estados y Tesorería (erp.py) y del kit DESAB:
--   * asientos válidos: IdStatus IN (2,4) y Tipo<>'0' (sin el asiento de cierre)
--   * cheques de terceros en cartera: valores CH3 con IdStatus=1
--   * cheques propios pendientes de débito: op_valores CHE con IdStatus=2
--   * excluir IdStatus=0 (anulados) y fechas anteriores a 1990
--   * alias: nunca `mes`, `ano` ni `fecha`

-- name: saldos
-- Saldo del mayor por cuenta a hoy, para la posición y para conciliar. usd = columnas M2.
SELECT p.CodCuenta cod, MAX(p.Descripcion) des, ROUND(SUM(i.Debe-i.Haber),2) ars,
       ROUND(SUM(i.ImporteM2DB-i.ImporteM2CR),2) usd
FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
WHERE a.IdStatus IN (2,4) AND a.Tipo<>'0' AND i.Fecha>='1990-01-01' AND i.Fecha<=CURDATE()
  AND (p.CodCuenta LIKE '1.1.01%' OR p.CodCuenta LIKE '1.1.02%' OR p.CodCuenta LIKE '1.1.03.01%'
       OR p.CodCuenta LIKE '1.1.03.03.008%' OR p.CodCuenta LIKE '2.1.01.01%' OR p.CodCuenta LIKE '2.1.01.02%'
       OR p.CodCuenta LIKE '2.1.01.03%' OR p.CodCuenta LIKE '2.1.01.04%' OR p.CodCuenta LIKE '2.2.01%')
GROUP BY p.CodCuenta

-- name: tc
-- Cotización vendedora del dólar: se usa la mediana de las últimas 7 cargas (robusta a errores de carga).
SELECT DATE_FORMAT(Fecha_Cotiza,'%Y-%m-%d') f, Cotizacion tc FROM monedas_cotiza
WHERE IdMoneda=2 AND Cotizacion>0 AND Fecha_Cotiza<=CURDATE() ORDER BY Fecha_Cotiza DESC LIMIT 7

-- name: cheques_cartera
SELECT v.IdTransaccion id, v.IdItem it, v.NroValor nro, DATE_FORMAT(v.Fecha_Vence,'%Y-%m-%d') f,
       DATE_FORMAT(v.Fecha_Alta,'%Y-%m-%d') alta, v.IdMoneda m, ROUND(v.Importe,2) imp, v.IdCliente cli,
       c.Razon_Social nom, v.IdBanco banco, v.Echeq echeq, v.IdSucursal suc
FROM valores v LEFT JOIN clientes c ON c.IdCliente=v.IdCliente
WHERE v.IdFormaDePago='CH3' AND v.IdStatus=1
  AND v.Fecha_Vence BETWEEN DATE_SUB(CURDATE(),INTERVAL 60 DAY) AND DATE_ADD(CURDATE(),INTERVAL 730 DAY)

-- name: cheques_propios
SELECT o.NroValor nro, DATE_FORMAT(o.Fecha_Vence,'%Y-%m-%d') f, DATE_FORMAT(o.Fecha_Alta,'%Y-%m-%d') alta,
       o.IdMoneda m, ROUND(o.Importe,2) imp, o.IdProveedor prv, pr.Descripcion nom, o.IdBanco banco, o.IdBan_Cta cta,
       p.CodCuenta cod_banco
FROM op_valores o
LEFT JOIN ban_ctas b ON b.IdBanco=o.IdBanco AND b.IdBan_Cta=GREATEST(o.IdBan_Cta,1)
LEFT JOIN plan_cuentas p ON p.IdCuenta=b.IdCuentaDebitos
LEFT JOIN proveedores pr ON pr.IdProveedor=o.IdProveedor
WHERE o.IdFormaDePago='CHE' AND o.IdStatus=2
  AND o.Fecha_Vence BETWEEN DATE_SUB(CURDATE(),INTERVAL 30 DAY) AND DATE_ADD(CURDATE(),INTERVAL 730 DAY)

-- name: clientes_ctacte
-- Partidas abiertas de clientes por vencimiento (misma regla que la agenda de Tesorería).
SELECT t.IdTransaccion id, t.NroRenglon ren, t.TipoCbte tcb, DATE_FORMAT(t.Fecha_Vence,'%Y-%m-%d') f,
       t.IdMoneda m, ROUND(t.Saldo,2) saldo, ROUND(t.Importe,2) imp, ROUND(t.ImporteM2,2) imp_m2,
       t.CotizacionM2 cot, t.IdCliente cli, c.Razon_Social nom, t.Es_Granos gr, t.IdSucursal suc
FROM ctacte t LEFT JOIN clientes c ON c.IdCliente=t.IdCliente
WHERE t.IdStatus=2 AND t.Saldo<>0
  AND t.Fecha_Vence BETWEEN DATE_SUB(CURDATE(),INTERVAL 180 DAY) AND DATE_ADD(CURDATE(),INTERVAL 730 DAY)

-- name: clientes_aplicaciones
-- Alternativa (parámetro fuente_clientes = aplicaciones): FC y ND en USD menos lo aplicado en cbtes_aplica_val.
SELECT cb.IdTransaccion id, cb.TipoCbte tcb, cb.IdCliente cli, MAX(c.Razon_Social) nom,
       DATE_FORMAT(cb.FecVenc,'%Y-%m-%d') f, ROUND(cb.ImporteTotalM2,2) total_usd,
       ROUND(COALESCE(SUM(v.Importe),0),2) aplicado_usd, cb.IdSucursal suc
FROM cbtes cb LEFT JOIN cbtes_aplica_val v ON v.IdTrans_Destino=cb.IdTransaccion AND v.IdStatus<>0
LEFT JOIN clientes c ON c.IdCliente=cb.IdCliente
WHERE cb.TipoCbte IN ('FC','ND') AND cb.IDStatus<>0 AND cb.IdCliente>0
  AND cb.Fecha>=DATE_SUB(CURDATE(),INTERVAL 24 MONTH)
GROUP BY cb.IdTransaccion, cb.TipoCbte, cb.IdCliente, cb.FecVenc, cb.ImporteTotalM2, cb.IdSucursal
HAVING total_usd-aplicado_usd>1

-- name: proveedores
SELECT t.idtransaccion id, t.TipoCbte tcb, DATE_FORMAT(t.Fecha_Vence,'%Y-%m-%d') f, t.IdMoneda m,
       ROUND(t.Importe_saldo,2) saldo, t.IdProveedor prv, p.Descripcion nom, t.Es_Granos gr, t.IdSucursal suc
FROM ctacte_prov t LEFT JOIN proveedores p ON p.IdProveedor=t.IdProveedor
WHERE t.IdStatus IN (2,4) AND t.Importe_saldo<>0
  AND t.Fecha_Vence BETWEEN DATE_SUB(CURDATE(),INTERVAL 180 DAY) AND DATE_ADD(CURDATE(),INTERVAL 730 DAY)

-- name: corredores
-- Granos vendidos pendientes de cobro a corredores y exportadores, por vencimiento.
SELECT DATE_FORMAT(Fecha_Vence,'%Y-%m-%d') f, IdMoneda m, IdStatus st, ROUND(SUM(Importe_saldo),2) imp, COUNT(*) n
FROM ctacte_corredor WHERE Importe_saldo<>0 AND IdStatus IN (2,4)
  AND Fecha_Vence>=DATE_SUB(CURDATE(),INTERVAL 180 DAY) GROUP BY 1,2,3

-- name: certificados
-- Certificados de granos (CER) recibidos en cobranza y todavía en cartera.
SELECT v.IdTransaccion id, v.IdItem it, DATE_FORMAT(v.Fecha_Vence,'%Y-%m-%d') f, DATE_FORMAT(v.Fecha_Alta,'%Y-%m-%d') alta,
       v.IdMoneda m, ROUND(v.Importe,2) imp, v.IdCliente cli, c.Razon_Social nom, v.IdSucursal suc
FROM valores v LEFT JOIN clientes c ON c.IdCliente=v.IdCliente
WHERE v.IdFormaDePago='CER' AND v.IdStatus=1

-- name: contratos
-- Contratos de granos abiertos (kilos pendientes por cereal y fecha de entrega).
SELECT c.IdTransaccion id, c.TipoOperacion op, c.Tipo_Contrato tc, c.IdMoneda m, c.Cod_Cereal cer,
       DATE_FORMAT(c.Fecha,'%Y-%m-%d') f, DATE_FORMAT(c.FecVto_Entrega_H,'%Y-%m-%d') fe,
       DATE_FORMAT(c.FecVto,'%Y-%m-%d') fv, c.Kilos kg, c.Precio_Venta pr
FROM contratos c WHERE c.idStatus_Contrato=1

-- name: cereales
SELECT * FROM cereal

-- name: pizarra
SELECT p.IdCereal cer, DATE_FORMAT(p.Fecha,'%Y-%m-%d') f, ROUND(AVG(p.Precio),2) pr FROM pizarra_cereal p
WHERE p.Precio>0 AND p.Fecha=(SELECT MAX(Fecha) FROM pizarra_cereal p2 WHERE p2.IdCereal=p.IdCereal AND p2.Precio>0)
GROUP BY 1,2

-- name: deuda_financiera
-- Última foto de deuda financiera por vencimiento (tabla que alimenta Power BI).
SELECT d.Instrumento ins, d.Moneda mon, d.IdMoneda m, ROUND(d.Importe,2) imp, d.Tasa tasa,
       DATE_FORMAT(d.FechaVto,'%Y-%m-%d') f, d.IdBanco banco, DATE_FORMAT(d.Fecha_hasta,'%Y-%m-%d') foto
FROM pbi_deuda_financiera d
WHERE d.Fecha_hasta=(SELECT MAX(Fecha_hasta) FROM pbi_deuda_financiera) AND d.FechaVto>=DATE_SUB(CURDATE(),INTERVAL 30 DAY)

-- name: historico
-- Movimientos de los últimos 3 meses cerrados, por cuenta y sucursal, para las reglas de sueldos, impuestos y gastos.
SELECT p.CodCuenta cod, MAX(p.Descripcion) des, DATE_FORMAT(i.Fecha,'%Y-%m') ym, a.IdSucursal suc,
       ROUND(SUM(i.Debe),2) debe, ROUND(SUM(i.Haber),2) haber
FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
WHERE a.IdStatus IN (2,4) AND a.Tipo<>'0' AND NOT a.Tipo_Cbte IN ('AC','AD','AJR')
  AND i.Fecha>=DATE_SUB(DATE_FORMAT(CURDATE(),'%Y-%m-01'),INTERVAL 3 MONTH) AND i.Fecha<DATE_FORMAT(CURDATE(),'%Y-%m-01')
  AND (p.CodCuenta LIKE '5.1%' OR p.CodCuenta LIKE '2.1.01.02%' OR p.CodCuenta LIKE '2.1.01.03%')
GROUP BY p.CodCuenta, DATE_FORMAT(i.Fecha,'%Y-%m'), a.IdSucursal

-- name: sucursales
SELECT IdSucursal id, TRIM(Descripcion) des FROM sucursales WHERE IdEmpresa=(SELECT MIN(IdEmpresa) FROM sucursales)

-- name: plan
-- Descripción de cada cuenta, para el nivel «cuenta contable» de la grilla.
SELECT CodCuenta cod, TRIM(Descripcion) des FROM plan_cuentas
