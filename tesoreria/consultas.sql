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
-- Anclado en la ÚLTIMA APERTURA REGISTRADA (IdStatus 2/4) más todos los movimientos posteriores, sin cierres (Tipo '0')
-- ni otras aperturas. Historia (07/11/2026):
--   * sumar toda la historia con aperturas duplicaba cada 1/7 (préstamos 18,3 M USD contra ≈ 5,4; disponible 9,81 contra 2,17);
--   * sumar toda la historia sin aperturas tampoco cierra: el sistema arrancó en 2010 sin apertura (EFECTIVO U$S negativo);
--   * «apertura del ejercicio + ejercicio» (bancos/erp.py) falla mientras la apertura del ejercicio en curso esté sin
--     registrar: la de EJ2027 (1/7/2026) y el cierre de EJ2026 están con IdStatus 0.
-- Tipo 'O' NO identifica aperturas: también lo llevan asientos comunes (p. ej. cobranzas del 1/7).
SELECT p.CodCuenta cod, MAX(p.Descripcion) des, ROUND(SUM(i.Debe-i.Haber),2) ars,
       ROUND(SUM(i.ImporteM2DB-i.ImporteM2CR),2) usd
FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
JOIN (SELECT MAX(Fecha) fa FROM asientos WHERE Concepto LIKE 'APERTURA EJERCICIO%' AND IdStatus IN (2,4)
        AND DATE_FORMAT(Fecha,'%m-%d')='07-01') ap
WHERE a.IdStatus IN (2,4) AND i.Fecha<=CURDATE()
  AND ((a.Concepto LIKE 'APERTURA EJERCICIO%' AND a.Fecha=ap.fa)
       OR (i.Fecha>=ap.fa AND a.Tipo<>'0'
           AND NOT (DATE_FORMAT(a.Fecha,'%m-%d')='07-01' AND (a.Concepto LIKE 'APERTURA%' OR a.Concepto LIKE '--0000-00008563%'))))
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

-- name: cheques_cuit
-- Opcional (si falla, la foto sigue): CUIT del cliente que entregó cada cheque en cartera, para la Central de Deudores
-- del BCRA (bcra.py). Alias neutro «nid»: el conector enmascara columnas con «cuit» en el nombre.
SELECT v.IdTransaccion id, v.IdItem it, c.Nro_CUIT nid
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

-- name: proveedores_aplicaciones
-- Partidas abiertas de los proveedores en que Importe_saldo no sirve (parámetro proveedores_por_aplicaciones; {prv} se
-- reemplaza por la lista): cada factura, liquidación o nota de débito en dólares menos lo que tiene aplicado. En Corteva
-- (1, 37, 7678) cierra exacto contra el saldo de la cuenta corriente (−Σ ImporteM2) al 26/10/2026.
SELECT f.idtransaccion id, f.TipoCbte tcb, DATE_FORMAT(f.Fecha_Vence,'%Y-%m-%d') f, DATE_FORMAT(f.Fecha,'%Y-%m-%d') fe,
       f.IdProveedor prv, p.Descripcion nom, f.Es_Granos gr, f.IdSucursal suc, TRIM(f.Concepto) con,
       ROUND(ABS(f.ImporteM2) - COALESCE(SUM(CASE WHEN f.IdMoneda=2 THEN a.Importe ELSE a.Importe/NULLIF(a.CotizacionM2,0) END),0),2) usd
FROM ctacte_prov f LEFT JOIN proveedores p ON p.IdProveedor=f.IdProveedor
LEFT JOIN cbtes_aplica_val a ON a.IdTrans_Destino=f.idtransaccion AND a.IdStatus<>0
WHERE f.NroRenglon=1 AND f.IdStatus<>0 AND f.IdProveedor IN ({prv}) AND f.TipoCbte IN ('FC','LI','ND')
  AND f.ImporteM2<>0 AND f.Fecha>=DATE_SUB(CURDATE(),INTERVAL 36 MONTH)
GROUP BY f.idtransaccion, f.TipoCbte, f.Fecha_Vence, f.Fecha, f.IdProveedor, p.Descripcion, f.Es_Granos, f.IdSucursal, f.Concepto, f.ImporteM2
HAVING usd>1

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

-- name: caja_diaria
-- Movimiento neto por día de las cuentas de bancos y caja (CB), partido por familia de la contrapartida: es la historia con
-- la que se calibra el planificador de caja. {desde} se reemplaza por la fecha de inicio (AAAA-MM-DD).
-- Cada asiento que toca CB reparte su neto CB entre las familias de sus otras cuentas, en proporción al importe de cada una
-- (el total por día coincide con el neto CB del día, sin las transferencias entre cuentas propias).
-- Familias: CLI cobranzas de clientes (1.1.03.01) · VAL valores y tarjetas depositados (1.1.01.01.002/003) ·
-- CPR cheques propios que se debitan (2.1.01.01.004.005) · PRO proveedores (2.1.01.01) · FIS impuestos (2.1.01.02) ·
-- SUE sueldos y cargas (2.1.01.03) · FIN préstamos y deuda (2.1.01.04, 2.2.01) · INV inversiones (movimientos entre CB e
-- inversiones: no cambian la liquidez) · GAS gastos (5) · VTA ventas de contado (4) · OTR otras.
WITH cb AS (
  SELECT i.IdAsiento ida, i.Fecha f, SUM(i.Debe-i.Haber) n, SUM(i.ImporteM2DB-i.ImporteM2CR) nu
  FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
  WHERE a.IdStatus IN (2,4) AND a.Tipo<>'0' AND i.Fecha>='{desde}' AND i.Fecha<=CURDATE()
    AND (p.CodCuenta LIKE '1.1.01.01.001%' OR p.CodCuenta LIKE '1.1.01.02.001%' OR p.CodCuenta LIKE '1.1.01.02.002%' OR p.CodCuenta LIKE '1.1.01.03%')
  GROUP BY i.IdAsiento, i.Fecha),
ot AS (
  SELECT i.IdAsiento ida,
         CASE WHEN p.CodCuenta LIKE '1.1.03.01%' THEN 'CLI'
              WHEN p.CodCuenta LIKE '1.1.01.01.002%' OR p.CodCuenta LIKE '1.1.01.01.003%' THEN 'VAL'
              WHEN p.CodCuenta LIKE '2.1.01.01.004.005%' THEN 'CPR'
              WHEN p.CodCuenta LIKE '2.1.01.01%' THEN 'PRO'
              WHEN p.CodCuenta LIKE '2.1.01.02%' THEN 'FIS'
              WHEN p.CodCuenta LIKE '2.1.01.03%' THEN 'SUE'
              WHEN p.CodCuenta LIKE '2.1.01.04%' OR p.CodCuenta LIKE '2.2.01%' THEN 'FIN'
              WHEN p.CodCuenta LIKE '1.1.01.02.003%' OR p.CodCuenta LIKE '1.1.01.02.004%' OR p.CodCuenta LIKE '1.1.02%' OR p.CodCuenta LIKE '1.1.03.03.008%' THEN 'INV'
              WHEN p.CodCuenta LIKE '5.%' THEN 'GAS'
              WHEN p.CodCuenta LIKE '4.%' THEN 'VTA'
              ELSE 'OTR' END fam,
         SUM(ABS(i.Debe-i.Haber)) w
  FROM asientos_items i JOIN cb ON cb.ida=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
  WHERE NOT (p.CodCuenta LIKE '1.1.01.01.001%' OR p.CodCuenta LIKE '1.1.01.02.001%' OR p.CodCuenta LIKE '1.1.01.02.002%' OR p.CodCuenta LIKE '1.1.01.03%')
  GROUP BY i.IdAsiento, fam),
tot AS (SELECT ida, SUM(w) tw FROM ot GROUP BY ida)
SELECT DATE_FORMAT(cb.f,'%Y-%m-%d') f, ot.fam, ROUND(SUM(cb.n*ot.w/tot.tw),2) neto_ars, ROUND(SUM(cb.nu*ot.w/tot.tw),2) neto_usd
FROM cb JOIN ot ON ot.ida=cb.ida JOIN tot ON tot.ida=cb.ida WHERE tot.tw>0
GROUP BY 1,2 ORDER BY 1,2

-- ============================================================ Cash flow directo (por banco y por caja)
-- name: directo_real
-- Movimiento real de cada cuenta propia (caja, bancos, cartera de valores 1.1.01.01.002, cajas de seguridad, fondos a rendir)
-- por día, sucursal, familia de la contrapartida y sub-concepto. Cada renglón propio se reparte entre las otras cuentas del
-- asiento en proporción a su importe; los otros renglones propios cuentan como INT (movimiento interno) o, si son de la
-- cartera de valores, VALT (transferencias en tránsito), VALR (cupones de tarjeta) o VALC (cheques). Suma exactamente
-- el mayor de las cuentas propias.
-- sub: A<cuenta> para impuestos, sueldos, gastos, deuda, inversiones, internos y otros; para clientes, proveedores y granos,
-- el tercero del comprobante: C<cliente> P<proveedor o productor> K<corredor> E<exportador> (de caja, del subdiario de
-- bancos y del cheque depositado, o del asiento), M<tipo de movimiento bancario>, Q<número de e-cheq> en las cobranzas «sin
-- especificar» (se cruza con el cheque para saber el cliente), T<concepto del asiento> si no hay otro.
-- {desde} y {hasta}: fechas (AAAA-MM-DD).
WITH cbl AS (
  SELECT i.IdAsiento ida, i.Fecha f, p.CodCuenta cod, a.IdSucursal suc, (i.Debe-i.Haber) n,
         (i.ImporteM2DB-i.ImporteM2CR) nu, ABS(i.Debe-i.Haber) w
  FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
  WHERE a.IdStatus IN (2,4) AND a.Tipo<>'0' AND i.Fecha>='{desde}' AND i.Fecha<='{hasta}' AND (p.CodCuenta LIKE '1.1.01.01.001%' OR p.CodCuenta LIKE '1.1.01.01.002%' OR p.CodCuenta LIKE '1.1.01.01.007%' OR p.CodCuenta LIKE '1.1.01.02.001%' OR p.CodCuenta LIKE '1.1.01.02.002%' OR p.CodCuenta LIKE '1.1.01.03%')),
ids AS (SELECT DISTINCT ida FROM cbl),
ot0 AS (
  SELECT i.IdAsiento ida, p.CodCuenta cta,
         CASE WHEN p.CodCuenta LIKE '1.1.01.01.002.004%' THEN 'VALT'
              WHEN p.CodCuenta LIKE '1.1.01.01.002.003%' THEN 'VALR'
              WHEN p.CodCuenta LIKE '1.1.01.01.002%' THEN 'VALC'
              WHEN (p.CodCuenta LIKE '1.1.01.01.001%' OR p.CodCuenta LIKE '1.1.01.01.002%' OR p.CodCuenta LIKE '1.1.01.01.007%' OR p.CodCuenta LIKE '1.1.01.02.001%' OR p.CodCuenta LIKE '1.1.01.02.002%' OR p.CodCuenta LIKE '1.1.01.03%') THEN 'INT'
              WHEN p.CodCuenta LIKE '1.1.01.01.003%' THEN 'CER'
              WHEN p.CodCuenta LIKE '1.1.03.01.001.002%' OR p.CodCuenta LIKE '1.1.03.01.001.003%' OR p.CodCuenta LIKE '1.1.03.01.001.007%' THEN 'GC'
              WHEN p.CodCuenta LIKE '1.1.03.01%' THEN 'CLI'
              WHEN p.CodCuenta LIKE '2.1.01.01.004.005%' THEN 'CPR'
              WHEN p.CodCuenta LIKE '2.1.01.01.001.003%' OR p.CodCuenta LIKE '2.1.01.01.001.006%' OR p.CodCuenta LIKE '2.1.01.01.004.002%' THEN 'GP'
              WHEN p.CodCuenta LIKE '2.1.01.01%' THEN 'PRO'
              WHEN p.CodCuenta LIKE '2.1.01.02%' THEN 'FIS'
              WHEN p.CodCuenta LIKE '2.1.01.03%' THEN 'SUE'
              WHEN p.CodCuenta LIKE '2.1.01.04%' OR p.CodCuenta LIKE '2.2.01%' THEN 'FIN'
              WHEN p.CodCuenta LIKE '1.1.01.02.003%' OR p.CodCuenta LIKE '1.1.01.02.004%' OR p.CodCuenta LIKE '1.1.02%' OR p.CodCuenta LIKE '1.1.03.03.008%' THEN 'INV'
              WHEN p.CodCuenta LIKE '5.%' THEN 'GAS'
              WHEN p.CodCuenta LIKE '4.%' THEN 'VTA'
              ELSE 'OTR' END fam,
         ABS(i.Debe-i.Haber) w
  FROM asientos_items i JOIN ids ON ids.ida=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta),
ot AS (SELECT ida, fam, CASE WHEN fam IN ('CLI','PRO','CPR','GP','GC') THEN '' ELSE cta END cta, SUM(w) w FROM ot0 GROUP BY 1,2,3),
tot AS (SELECT ida, SUM(w) tw FROM ot GROUP BY ida),
ter AS (
  SELECT a.Id ida,
         CASE WHEN COALESCE(c.IdCliente,0)>0 THEN CONCAT('C',c.IdCliente)
              WHEN a.IdCliente>0 THEN CONCAT('C',a.IdCliente)
              WHEN COALESCE(vv.IdCliente,0)>0 THEN CONCAT('C',vv.IdCliente)
              WHEN COALESCE(c.IdProveedor,0)>0 THEN CONCAT('P',c.IdProveedor)
              WHEN a.IdProveedor>0 THEN CONCAT('P',a.IdProveedor)
              WHEN a.IdProductor>0 THEN CONCAT('P',a.IdProductor)
              WHEN a.IdCorredor>0 THEN CONCAT('K',a.IdCorredor)
              WHEN a.IdExportador>0 THEN CONCAT('E',a.IdExportador)
              WHEN m.Tipo_Movim IS NOT NULL THEN CONCAT('M',m.Tipo_Movim)
              WHEN a.Concepto LIKE '%ECHEQ-%' THEN CONCAT('Q', LEFT(TRIM(SUBSTRING_INDEX(a.Concepto,'ECHEQ-',-1)),20))
              ELSE CONCAT('T', LEFT(SUBSTRING_INDEX(a.Concepto,' - ',1),40)) END t
  FROM ids JOIN asientos a ON a.Id=ids.ida
  LEFT JOIN caja c ON c.IdTransaccion=a.IdTransaccion AND a.IdTransaccion>0 AND a.Tipo_Cbte<>'MB'
  LEFT JOIN ban_ctas_mov m ON m.IdTransaccion=a.IdTransaccion AND a.Tipo_Cbte='MB'
  LEFT JOIN valores vv ON vv.IdTransaccion=m.IdTrans_valor AND vv.IdItem=m.IdItem AND m.IdTrans_valor>0)
SELECT DATE_FORMAT(cbl.f,'%Y-%m-%d') f, cbl.cod, cbl.suc, ot.fam,
       CASE WHEN ot.fam LIKE 'VAL%' THEN ter.t WHEN ot.cta<>'' THEN CONCAT('A',ot.cta) ELSE ter.t END sub,
       ROUND(SUM(cbl.n * (ot.w - CASE WHEN (ot.fam='INT' OR ot.fam LIKE 'VAL%') AND ot.cta=cbl.cod THEN cbl.w ELSE 0 END) / (tot.tw - cbl.w)),2) neto_ars,
       ROUND(SUM(cbl.nu * (ot.w - CASE WHEN (ot.fam='INT' OR ot.fam LIKE 'VAL%') AND ot.cta=cbl.cod THEN cbl.w ELSE 0 END) / (tot.tw - cbl.w)),2) neto_usd
FROM cbl JOIN ot ON ot.ida=cbl.ida JOIN tot ON tot.ida=cbl.ida JOIN ter ON ter.ida=cbl.ida
WHERE tot.tw - cbl.w > 0 AND (ot.w - CASE WHEN (ot.fam='INT' OR ot.fam LIKE 'VAL%') AND ot.cta=cbl.cod THEN cbl.w ELSE 0 END) > 0
GROUP BY cbl.f, cbl.cod, cbl.suc, ot.fam, CASE WHEN ot.fam LIKE 'VAL%' THEN ter.t WHEN ot.cta<>'' THEN CONCAT('A',ot.cta) ELSE ter.t END

-- name: directo_apertura
-- Saldo de cada cuenta propia (por sucursal) al cierre del día anterior a {desde}.
SELECT p.CodCuenta cod, a.IdSucursal suc, ROUND(SUM(i.Debe-i.Haber),2) ars, ROUND(SUM(i.ImporteM2DB-i.ImporteM2CR),2) usd
FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
WHERE a.IdStatus IN (2,4) AND a.Tipo<>'0' AND i.Fecha>='1990-01-01' AND i.Fecha<'{desde}'
  AND (p.CodCuenta LIKE '1.1.01.01.001%' OR p.CodCuenta LIKE '1.1.01.01.002%' OR p.CodCuenta LIKE '1.1.01.01.007%' OR p.CodCuenta LIKE '1.1.01.02.001%'
         OR p.CodCuenta LIKE '1.1.01.02.002%' OR p.CodCuenta LIKE '1.1.01.03%')
GROUP BY p.CodCuenta, a.IdSucursal

-- name: directo_valores
-- Cheques de terceros y cupones de tarjeta, uno por uno: cuándo se recibieron (rec, de qué cliente), cuándo se endosaron
-- (end, a qué proveedor) y cuándo se depositaron (dep, en qué banco); y los cheques propios debitados (chp). {desde} {hasta}.
SELECT DATE_FORMAT(v.Fecha_Alta,'%Y-%m-%d') f, 'rec' ev, v.IdFormaDePago fp, CAST(v.NroValor AS CHAR) nro, v.Echeq echeq, v.IdCliente cli,
       0 prv, '' cod, DATE_FORMAT(v.Fecha_Vence,'%Y-%m-%d') vence, ROUND(COALESCE(v.ImporteM1,v.Importe),2) ars, ROUND(COALESCE(v.ImporteM2,0),2) usd
FROM valores v WHERE v.IdFormaDePago IN ('CH3','TAR') AND v.IdStatus<>0 AND v.Fecha_Alta BETWEEN '{desde}' AND '{hasta}'
UNION ALL
SELECT DATE_FORMAT(c.Fecha,'%Y-%m-%d'), 'end', v.IdFormaDePago, CAST(v.NroValor AS CHAR), v.Echeq, v.IdCliente,
       COALESCE((SELECT MAX(o.IdProveedor) FROM op_valores o WHERE o.idtransaccion=v.IdTransaccion_OP),0), '',
       DATE_FORMAT(v.Fecha_Vence,'%Y-%m-%d'), ROUND(COALESCE(v.ImporteM1,v.Importe),2), ROUND(COALESCE(v.ImporteM2,0),2)
FROM valores v JOIN caja c ON c.IdTransaccion=v.IdTransaccion_OP
WHERE v.IdTransaccion_OP>0 AND v.IdFormaDePago IN ('CH3','TAR') AND v.IdStatus<>0 AND c.Fecha BETWEEN '{desde}' AND '{hasta}'
UNION ALL
SELECT DATE_FORMAT(m.Fecha,'%Y-%m-%d'), 'dep', v.IdFormaDePago, CAST(v.NroValor AS CHAR), v.Echeq, v.IdCliente, 0, p.CodCuenta,
       DATE_FORMAT(v.Fecha_Vence,'%Y-%m-%d'), ROUND(COALESCE(v.ImporteM1,v.Importe),2), ROUND(COALESCE(v.ImporteM2,0),2)
FROM ban_ctas_mov m JOIN valores v ON v.IdTransaccion=m.IdTrans_valor AND v.IdItem=m.IdItem
JOIN ban_ctas b ON b.IdBanco=m.IdBanco AND b.IdBan_Cta=m.IdBan_Cta JOIN plan_cuentas p ON p.IdCuenta=b.IdCuentaDebitos
WHERE m.Tipo_Movim IN (2,33) AND m.IdStatus IN (1,2) AND v.IdFormaDePago IN ('CH3','TAR') AND m.Fecha BETWEEN '{desde}' AND '{hasta}'
UNION ALL
SELECT DATE_FORMAT(m.Fecha_Acred,'%Y-%m-%d'), 'chp', 'CHE', CAST(m.NroCheque_Emitido AS CHAR), 0, 0,
       COALESCE((SELECT MAX(o.IdProveedor) FROM op_valores o WHERE o.idtransaccion=m.IdTransacion_OP AND m.IdTransacion_OP>0),0), p.CodCuenta,
       DATE_FORMAT(m.Fecha_Acred,'%Y-%m-%d'), ROUND(m.Importe,2), ROUND(COALESCE(m.ImporteM2,0),2)
FROM ban_ctas_mov m JOIN ban_ctas b ON b.IdBanco=m.IdBanco AND b.IdBan_Cta=m.IdBan_Cta JOIN plan_cuentas p ON p.IdCuenta=b.IdCuentaDebitos
WHERE m.Tipo_Movim=1 AND m.IdStatus IN (1,2) AND m.Fecha_Acred BETWEEN '{desde}' AND '{hasta}' AND m.Fecha_Acred<=CURDATE()

-- name: nombres_clientes
SELECT IdCliente id, TRIM(Razon_Social) des FROM clientes

-- name: nombres_proveedores
SELECT IdProveedor id, TRIM(Descripcion) des FROM proveedores

-- name: nombres_exportadores
SELECT IdExportador id, TRIM(Razon_Social) des FROM exportadores

-- name: nombres_corredores
SELECT IdCorredor id, TRIM(Razon_Social) des FROM corredores

-- name: nombres_tipos_mov
SELECT Tipo_Movim id, TRIM(Descripcion) des FROM ban_tipos_mov

-- name: directo_medios_clientes
-- Con qué paga cada cliente (últimos 12 meses): importe por forma de pago y plazo promedio de sus cheques.
SELECT v.IdCliente cli, v.IdFormaDePago fp, ROUND(SUM(v.Importe),2) imp, COUNT(*) n,
       ROUND(AVG(CASE WHEN v.IdFormaDePago='CH3' THEN DATEDIFF(v.Fecha_Vence, v.Fecha_Alta) END),1) plazo
FROM valores v
WHERE v.IdCliente>0 AND v.IdStatus<>0 AND v.Fecha_Alta>=DATE_SUB(CURDATE(),INTERVAL 12 MONTH)
  AND v.IdFormaDePago IN ('EFE','CH3','DEP','TAR','CER')
GROUP BY v.IdCliente, v.IdFormaDePago

-- name: directo_medios_proveedores
-- Con qué se le paga a cada proveedor (últimos 12 meses): CH3 = cheques de terceros endosados (no pasa por caja),
-- COM/AC/NC/retenciones = compensaciones (no pasa por caja), DEP transferencia, CHE cheque propio, EFE efectivo.
SELECT o.IdProveedor prv, o.IdFormaDePago fp, ROUND(SUM(o.Importe),2) imp, COUNT(*) n,
       ROUND(AVG(CASE WHEN o.IdFormaDePago='CHE' THEN DATEDIFF(o.Fecha_Vence, o.Fecha_Alta) END),1) plazo
FROM op_valores o
WHERE o.IdProveedor>0 AND o.IdStatus<>0 AND o.Fecha_Alta>=DATE_SUB(CURDATE(),INTERVAL 12 MONTH)
GROUP BY o.IdProveedor, o.IdFormaDePago

-- name: directo_cheques_destino
-- Qué parte de los cheques de terceros y de los cupones de tarjeta agro recibidos se endosa a proveedores (no pasa por el
-- banco) y qué parte se deposita (últimos 12 meses).
SELECT v.IdFormaDePago fp, CASE WHEN v.IdTransaccion_OP>0 THEN 'endosado' WHEN v.NroMovimiento>0 OR v.IdStatus=2 THEN 'depositado' ELSE 'otro' END destino,
       v.Echeq echeq, COUNT(*) n, ROUND(SUM(v.Importe),2) imp
FROM valores v
WHERE v.IdFormaDePago IN ('CH3','TAR') AND v.IdStatus<>0 AND v.Fecha_Alta BETWEEN DATE_SUB(CURDATE(),INTERVAL 13 MONTH) AND DATE_SUB(CURDATE(),INTERVAL 1 MONTH)
GROUP BY 1,2,3

-- name: directo_depositos_banco
-- En qué cuenta bancaria se deposita cada medio (efectivo, cheques, tarjetas), últimos 6 meses, desde el subdiario de bancos.
SELECT p.CodCuenta cod, m.Forma forma, COUNT(*) n, ROUND(SUM(m.Importe),2) imp
FROM ban_ctas_mov m JOIN ban_ctas b ON b.IdBanco=m.IdBanco AND b.IdBan_Cta=m.IdBan_Cta
JOIN plan_cuentas p ON p.IdCuenta=b.IdCuentaDebitos
WHERE m.Tipo_Movim=2 AND m.IdStatus IN (1,2) AND m.Fecha>=DATE_SUB(CURDATE(),INTERVAL 6 MONTH)
GROUP BY p.CodCuenta, m.Forma

-- name: historia_pagos_proveedores
-- Cada factura, nota de débito o liquidación de proveedor pagada con una orden de pago en los últimos 24 meses: cuándo se
-- pagó (fecha de la OP: Fecha_O de la aplicación), cuándo vencía y cuánto se aplicó en USD (la aplicación guarda el
-- importe en la moneda de la factura). Sirve para saber a qué proveedores ya se les pagó tarde y cuánto.
SELECT a.IdProveedor prv, a.IdTrans_Origen op, DATE_FORMAT(a.Fecha_O,'%Y-%m-%d') fp, DATE_FORMAT(f.Fecha,'%Y-%m-%d') ff,
       DATE_FORMAT(f.Fecha_Vence,'%Y-%m-%d') fv, a.TipoCbte_D t,
       ROUND(CASE WHEN f.IdMoneda=2 THEN a.Importe ELSE a.Importe/NULLIF(a.CotizacionM2,0) END,2) usd
FROM cbtes_aplica_val a JOIN ctacte_prov f ON f.idtransaccion=a.IdTrans_Destino AND f.NroRenglon=1
WHERE a.IdStatus<>0 AND a.IdProveedor>0 AND a.TipoCbte='OP' AND a.TipoCbte_D IN ('FC','ND','LI') AND f.IdStatus IN (2,4)
  AND a.Fecha_O>=DATE_SUB(CURDATE(),INTERVAL 24 MONTH)

-- name: facturas_proveedores_dias
-- Días con factura o liquidación de cada proveedor (26 meses): para ver si siguió vendiendo después de un pago tarde.
SELECT IdProveedor prv, DATE_FORMAT(Fecha,'%Y-%m-%d') f FROM ctacte_prov
WHERE TipoCbte IN ('FC','LI') AND IdStatus IN (2,4) AND Fecha>=DATE_SUB(CURDATE(),INTERVAL 26 MONTH)
GROUP BY IdProveedor, Fecha
