"""Bonificaciones obtenidas de proveedores (4.1.06.01): por proveedor y por concepto.

Cada renglón contable de la cuenta se une con el comprobante de compra que lo originó (nota de crédito del
proveedor, por IdTransaccion) y se clasifica por el texto del comprobante. Los renglones sin proveedor son
los devengamientos de fin de mes (se registran el último día y se revierten el primero del mes siguiente):
su saldo neto en un ejercicio es la diferencia entre lo devengado al cierre y lo que se revirtió del cierre
anterior, es decir, un efecto de calendario.
"""
CONCEPTO = (
    "CASE WHEN IFNULL(i.IdProveedor,0)=0 THEN 'Devengamientos de cierre (provisión − reversión)' "
    "WHEN ci.d LIKE '%%SELL%%OUT%%' OR ci.d LIKE '%%SEEL%%OUT%%' THEN 'Sell out (por volumen vendido)' "
    "WHEN ci.d LIKE '%%BILLETERA%%' THEN 'Billetera' "
    "WHEN ci.d LIKE '%%COBRANZA%%' THEN 'Asistencia de cobranza' "
    "WHEN ci.d LIKE '%%REBATE%%' OR ci.d LIKE '%%CLAUSURA%%' THEN 'Rebate anual y cierre de campaña' "
    "WHEN ci.d LIKE '%%PLAN%%' OR ci.d LIKE '%%PROGRAMA%%' THEN 'Planes comerciales y programas' "
    "WHEN ci.d LIKE '%%CROSS%%' THEN 'Cross selling' "
    "WHEN ci.d LIKE '%%DISTRIBUCI%%' THEN 'Distribución de resultados' "
    "WHEN ci.d LIKE '%%EMERGENCIA%%' THEN 'Emergencia agropecuaria' "
    "ELSE 'Otras bonificaciones' END")

SQL = (
    "WITH ci AS (SELECT IdTransaccion, MAX(UPPER(Descripcion)) d FROM comprasitems GROUP BY 1) "
    f"SELECT a.IdEjercicio ej, IFNULL(i.IdProveedor,0) prv, IFNULL(pr.Descripcion,'') nom, {CONCEPTO} k, "
    "ROUND(SUM(i.ImporteM2CR-i.ImporteM2DB),2) usd, ROUND(SUM(i.Haber-i.Debe),2) ars, COUNT(*) n "
    "FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta "
    "LEFT JOIN ci ON ci.IdTransaccion=i.IdTransaccion LEFT JOIN proveedores pr ON pr.IdProveedor=i.IdProveedor "
    "WHERE a.IdStatus IN (2,4) AND a.Tipo<>'0' AND p.CodCuenta LIKE '4.1.06.01%%' GROUP BY 1,2,3,4")


def leer(q):
    r = q(SQL.replace('%%', '%'))
    out = []
    for ej, prv, nom, k, usd, ars, n in r['filas']:
        if abs(float(usd or 0)) < 1 and abs(float(ars or 0)) < 1:
            continue
        out.append([int(ej), int(prv or 0), str(nom or '').strip(), k, round(float(usd or 0), 2), round(float(ars or 0), 2), int(n)])
    return out
