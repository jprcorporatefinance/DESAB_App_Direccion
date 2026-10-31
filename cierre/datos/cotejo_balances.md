# Cotejo del módulo de cierre contra los EECC firmados (EJ24, EJ25, EJ26)

Fuente: estados contables legalizados al 30/06/2024, 30/06/2025 y 30/06/2026 (este último, primera aplicación de la RT 54).
Detalle completo, cuenta por cuenta: `entregables/06_Transversales/Cotejo_cierre_RT54_EJ24-EJ26.xlsx`.
Datos del cotejo (saldos por cuenta y resultados de la app): `cotejo_balances.json`.

## Estructura adoptada (rubros.py)
ESP y ER con los nombres y el orden de los EECC de DESAB. El mapeo es por prefijo de cuenta y gana el más largo.

Reclasificaciones de exposición que hace el balance y que el mapeo ya reproduce:
- 1.1.03.03.002 anticipos de honorarios a directores: netos dentro de Proveedores (contra 2.1.01.05.002 honorarios a pagar).
- 2.1.01.05.001 dividendos a pagar y 2.1.01.05.999.001/002 otras deudas RB/NS: Proveedores.
- 2.1.01.01.004.005 ajuste valores posdatados pesos: Préstamos («Obligaciones a pagar»). 2.1.01.05.999.006: Préstamos.
- 2.1.01.05.999.007 UTE a cuenta de resultado: neta de 1.2.05.01.002 inversión en la UTE (Participaciones).
- 1.2.06.01.000.002 Inzira: neta contra Proveedores (EJ26).
- 1.1.04.03.000.004 y 1.1.04.05.002 convenios de siembra, 1.2.05.00.000.004 aportes: Otras cuentas por cobrar.
- 1.1.03.03.005/.008, 1.2.05.00.000.003, 1.2.05.01.001 (FCI, bonos, fondo de riesgo SGR): Inversiones financieras.
- 2.1.01.02.004 (931, gremiales): Deudas laborales y previsionales. 2.1.01.02.002.010 impuesto diferido: Deudas fiscales no corrientes.
- Capital suscripto $397.000 (estatuto); el ERP no lo separa del ajuste de capital.
- ER: comisiones CyO = 4.1.01.02 − 5.1.01.02; otros resultados por ventas = bonificaciones obtenidas, Desat, recuperos, semillero,
  emprendimientos; ingresos 4.1.05 netos dentro de su gasto; 4.1.01.10.009.004 UTE en Participaciones; fondo de riesgo SGR en financieros.

## Resultado del cotejo (app ahora − balance, millones)
- ESP: coinciden caja ±15,9, inversiones, impositivos, bienes de cambio, bienes de uso, intangibles, participaciones,
  préstamos, deudas fiscales, laborales, impuesto diferido y PN (salvo EJ26). Las diferencias chicas son fijas en los tres
  años (cuentas inactivas con saldo).
- Clientes ↔ Proveedores: el balance agranda ambos en 2.001 / 2.416 / 805 (EJ24/25/26): reclasificación por saldo de
  cliente/proveedor que no surge de las cuentas. Va como ajuste de exposición.
- ER: el resultado antes de impuestos coincide en los tres años. EJ26: el ER firmado tiene 12,84 M menos de impuesto que el
  ERP (la Memoria usa la cifra del ERP). Costo, gastos por función, participaciones y financieros difieren por ajustes del
  contador fuera de libros (valuación de inventario y su RECPAM, VPP de la UTE, apertura por función).
- EJ24: los libros no tienen el ajuste por inflación cuenta por cuenta; el ER de «libros» queda en pesos nominales.

## Respuestas de DESAB (31/10/2026)
- P54: el inventario final lo define la Dirección en cada cierre; explica la diferencia de costo de venta (EJ25 +3.076, EJ26 +1.192 M ARS). Cargarla como ajuste de cierre.
- P27: el rubro 110405 acreedor es la regularizadora de la siembra conjunta; confirma exponer convenios en otras cuentas por cobrar.
- P08: cuentas de impuesto a las ganancias confirmadas. P12: caja + inversiones al 30/06/2026 = 8.602 miles USD, igual al balance.
