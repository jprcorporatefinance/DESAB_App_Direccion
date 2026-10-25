# DESAB · Carga operativa y dotación administrativa

Borrador para el directorio · 24/10/2026 · Base del sistema de gestión (réplica de sólo lectura), últimos 12 meses cerrados (octubre 2025 a septiembre 2026) y serie EJ22–EJ27.

## Resumen

1. **El volumen creció un tercio en cuatro años.** Las operaciones administrativas pasaron de 190.000 en EJ22 a 253.000 en EJ26 (+33 %). Las que más crecieron: facturas de venta +63 %, cheques recibidos +113 %, depósitos y transferencias +101 %, recepciones de mercadería +68 % y ajustes de stock ×3,2.
2. **La parte administrativa no está desbordada en promedio, pero sí concentrada.** Hay 23 personas con dedicación relevante a tareas administrativas: administración de sucursales, cobranzas, tesorería, cuentas a pagar, contabilidad, administración de granos y compras. El trabajo que hoy procesan justifica unas **12 personas de tiempo completo**, con un rango de 9 a 15 según los supuestos. La ocupación media es cercana al 50 %. En cinco áreas, una sola persona hace entre el 59 % y el 100 % del trabajo, y el cierre contable depende de dos personas.
3. **Contabilidad es la excepción: está corta.** Dos personas cargan el 98 % de los asientos manuales. El cierre se completa recién el día 21 del mes siguiente y no hay responsable de impuestos ni asistentes; eran cuatro según la entrevista. Ahí hace falta sumar capacidad, no recortar.
4. **Con la automatización en marcha, el procesamiento baja a unas 6 personas** (rango 4,7 a 7,9). Las herramientas son la plataforma de reporting con drill-down, la importación de comprobantes de ARCA, los extractos de Interbanking, el alta automática de e-cheqs, los asientos recurrentes generados y el costo por kardex. La dotación objetivo, con reemplazo en cada puesto, separación de funciones, un analista de datos y contabilidad reforzada, es **16 personas**.
5. **El ahorro depende de una decisión: centralizar el back office de las sucursales.**
   - **Si se centraliza** la facturación y la cobranza, se liberan 7 puestos: unos **237.000 USD por año**, o **180.000 netos** de herramientas y del analista nuevo.
   - **Si cada plaza mantiene una administrativa** para la atención presencial, el ahorro es nulo. El beneficio pasa a ser calidad, continuidad y tiempo liberado para cobranza preventiva y crédito.

> La logística y los combustibles (20 personas) no se dimensionan con este método. Su trabajo principal es físico (preparar, cargar, despachar), y eso no queda en el sistema. Sólo se midió su parte administrativa: unas 5,7 personas de tiempo completo.

## 1. Qué se midió y cómo

| Dato | Fuente | Medido o estimado |
|---|---|---|
| Operaciones por mes, tipo, usuario y sucursal (EJ22–EJ27) | Tablas de comprobantes de venta y cobranza, compras, remitos, valores, asientos, bancos, caja, cuentas de proveedores, contratos y liquidaciones de granos, órdenes de compra | **Medido** (`personal/sql/*.sql`) |
| Quién hace cada tarea y en qué área | Usuario que cargó cada operación + grupos de seguridad del sistema | **Medido**; la asignación de cada persona a un área es criterio nuestro, con evidencia (`areas.py`) |
| Tiempo en el sistema por persona | Marcas de hora de cada operación. Si el intervalo con la operación anterior del mismo usuario es de 45 minutos o menos, cuenta como sesión continua (método de la tarea 2.6) | **Medido, como piso**: no ve el trabajo fuera del sistema |
| Tiempo estándar por proceso (minutos por comprobante y por renglón) | Criterio profesional, contrastado con el piso medido | **Supuesto** (tabla en `analisis.py`) |
| Horas fijas: cierre, impuestos, reporting, conciliaciones, posición de granos | Medición del cierre (2.6) y entrevistas | **Supuesto** |
| Sueldos y cargas EJ26 por centro de costo: 4,88 M USD | Cuentas de sueldos y contribuciones del plan de cuentas | **Medido** |
| Costo por puesto de tiempo completo: 33.900 USD por año | Sueldos EJ26 ÷ 144 personas (dotación estimada del presupuesto EJ27) | **Estimado**: falta la nómina con legajos |
| Horas productivas por año: 1.700 | 2.080 nominales menos vacaciones, feriados y ausencias | **Supuesto** |

## 2. Volumen de operaciones

| Proceso | EJ22 | EJ26 | Variación |
|---|---:|---:|---:|
| Facturas de venta | 19.826 | 32.300 | +63 % |
| Remitos de entrega a clientes | 16.760 | 22.315 | +33 % |
| Recibos de aplicación | 17.191 | 17.939 | +4 % |
| Recibos de cobranza | 12.831 | 15.884 | +24 % |
| Cheques recibidos | 5.289 | 11.253 | +113 % |
| Facturas de proveedores | 9.151 | 9.706 | +6 % |
| Notas de débito (intereses y recargos) | 8.453 | 9.459 | +12 % |
| Órdenes de pago | 7.608 | 8.681 | +14 % |
| Notas de crédito a clientes | 5.476 | 7.780 | +42 % |
| Depósitos y transferencias | 3.093 | 6.223 | +101 % |
| Recepciones de mercadería | 2.973 | 4.988 | +68 % |
| Ajustes y movimientos de stock | 1.366 | 4.317 | ×3,2 |
| Devoluciones a proveedores | 1.065 | 3.915 | ×3,7 |
| Liquidaciones primarias de granos | 2.397 | 2.261 | −6 % |
| **Total de operaciones administrativas** | **190.167** | **252.751** | **+33 %** |

Los movimientos bancarios se registran en el sistema recién desde EJ25 (14.015 en EJ26).

**Estacionalidad.** El mes más cargado de cada área supera a su promedio en:

- **Granos (×2,1):** cosecha.
- **Depósitos (×1,9).**
- **Contabilidad (×1,8):** cierres y balance.
- **Tesorería (×1,7).**
- **Resto de las áreas (×1,3 a ×1,6).**

Los picos se cubren con capacitación cruzada, no con más personal fijo.

## 3. Dotación justificada hoy y con automatización

Para cada área hay dos estimaciones independientes, y manda la mayor:

- **Estimación A:** volumen por tiempo estándar de cada proceso, más las tareas fijas.
- **Estimación B:** horas medidas en el sistema por 1,6, para sumar el trabajo fuera de él (controles, planillas, teléfono, archivo).

| Área | Personas hoy* | Horas de sistema por mes (medidas) | Justificado hoy | Ocupación | Reducción por automatización | Con automatización | Objetivo** |
|---|---:|---:|---:|---:|---:|---:|---:|
| Administración de sucursales (facturación, caja, cobranza local) | 10 | 435 | 4,9 | 49 % | 46 % | 2,9 | 3 (centralizado) / 9 (presencia por plaza) |
| Créditos, cobranzas e imputaciones | 1 | 60 | 1,2 | 120 % | 56 % | 0,6 | 2 |
| Tesorería y bancos | 2 | 32 | 1,0 | 49 % | 73 % | 0,3 | 2 |
| Cuentas a pagar | 2 | 80 | 0,9 | 45 % | 66 % | 0,3 | 1 |
| Contabilidad, impuestos y reporting | 2 | 4 (el resto, fuera del sistema) | 1,7 | 86 % | 61 % | 0,7 | 3 |
| Administración de granos | 3 | 44 | 1,4 | 46 % | 58 % | 0,6 | 2 |
| Compras y abastecimiento | 3 | 39 | 0,9 | 29 % | 25 % | 0,7 | 2 |
| Analista de datos y plataforma (nuevo) | 0 | – | – | – | – | – | 1 |
| **Subtotal administrativo** | **23** | | **12,0** | **52 %** | | **6,2** | **16** |
| Logística y depósitos (parte administrativa) | 14 | 415 | 4,7 | – | 26 % | 3,8 | no se evalúa |
| Combustibles (parte administrativa) | 6 | 86 | 1,0 | – | 25 % | 0,8 | no se evalúa |

\* Personas con 300 operaciones o más en 12 meses. \*\* El objetivo redondea la dotación con automatización y fija mínimos: nadie sin reemplazo en Cobranzas, Tesorería, Granos y Compras; Contabilidad con tres personas (contabilidad, impuestos y respaldo).

**Sensibilidad.** Con tiempos estándar entre −30 % y +30 %, y con trabajo fuera del sistema entre 30 % y 100 %:

- **Justificado hoy:** entre 9,0 y 15,3 personas.
- **Con automatización:** entre 4,7 y 7,9 personas.

En todos los casos, el trabajo administrativo actual cabe en menos personas que las 23 que lo hacen.

**Lectura por área**

- **Sucursales.** Las administrativas más cargadas pasan entre el 42 % y el 57 % de su jornada sólo cargando en el sistema: Mariela Marello, Romina Bombaggi, Marcela Palenzona, Corina Villar, Lucía Pereyra y Mariel Rena. Con la atención al cliente, están razonablemente ocupadas. Otras tres personas del área (Ramiro Pasqual, Gerardo Arilla, Romina Arigoni) usan poco el sistema porque cumplen funciones de gerencia de plaza. El trabajo que más se automatiza es repetitivo:
  - **Notas de débito por intereses:** 10.000 por año.
  - **Recibos y aplicaciones:** 30.000 por año.
  - **Registro de cheques y depósitos.**
- **Cobranzas.** Una persona, Alejandro Eberbach, hace el 100 % de las imputaciones centrales y está al 120 % de su capacidad estándar. Es el mayor riesgo de continuidad después de Contabilidad.
- **Tesorería.** Natalia Tonetti concentra el 87 % de los registros. Con extractos automáticos y conciliación en la plataforma, el área cabe en una persona, pero se dejan dos para tener reemplazo y separar funciones.
- **Contabilidad.** Casi todo el trabajo queda fuera del sistema: planillas, conciliaciones y liquidaciones de impuestos. El estándar ya le da 86 % de ocupación con dos personas, y eso sin contar el pendiente de impuestos. Hay que reforzarla.
- **Granos (parte administrativa).** Lorena Gutierrez hace el 71 % del trabajo. Las liquidaciones primarias y los certificados se pueden bajar de ARCA, que es el 70 % de ese trabajo. La mesa de ventas y la originación son comerciales y no entran en este análisis.
- **Compras.** El trabajo administrativo (órdenes de compra y liquidaciones de cuenta y orden) es chico. Lo que pesa es la negociación con los laboratorios, y eso no se automatiza.

**Dotación según la nómina.** Por costo, los centros de costo administrativos equivalen a unos 39 puestos de tiempo completo, al costo medio estimado:

| Centro de costo | Puestos equivalentes |
|---|---:|
| Créditos y cobranzas | 14,6 |
| Administración de granos | 10,9 |
| Compras | 7,3 |
| Tesorería | 3,5 |
| Administración central | 2,5 |
| **Total** | **≈ 39** |

En el sistema hay evidencia de 23 personas con dedicación administrativa. La diferencia puede deberse a tres cosas:

- personas que trabajan sin cargar en el sistema (ejecutivas de cuenta, mesa de granos);
- sueldos más altos que el promedio;
- personal imputado a un centro que no es el suyo.

**Hay que cruzarlo con la nómina con legajos y puestos** antes de decidir.

## 4. Calidad de la información: lo que muestran los datos

| Indicador | Valor | Lectura |
|---|---|---|
| Día de cierre (95 % de los asientos manuales cargados) | día 21 del mes siguiente (IVA el día 17) | La información llega tarde para decidir |
| Concentración del cierre | 2 personas cargan el 98 % de los asientos manuales | Dependencia de personas; quien audita también cierra (tarea 2.6) |
| Ajustes de débito a clientes anulados | 10,4 % | Errores de carga o falta de criterio |
| Liquidaciones de cuenta y orden anuladas | 8,7 % | Error de carga o de conciliación con el proveedor |
| Notas de crédito de proveedores anuladas | 4,7 % | Error de carga o de conciliación con el proveedor |
| Ajustes de stock | de 1.366 a 4.317 por año (×3,2) | Contradice el «99 % de confiabilidad»; 1.437 ajustes negativos sin segregación (entrevistas) |
| Costos editados después de facturar | 3.831 (tarea 2.11) | El margen se corrige a mano |

## 5. Qué se automatiza y con qué

| Proceso | Volumen anual | Reducción | Herramienta |
|---|---:|---:|---|
| Notas de débito por intereses y recargos | 10.000 | 90 % | Cálculo y emisión automáticos por mora y plazo |
| Movimientos bancarios y conciliación | 14.000 + 480 h | 85 % | Extractos de Interbanking + conciliación en la plataforma |
| Reporting de gestión (dirección, bancos, presupuesto contra real) | 480 h | 90 % | Plataforma con drill-down hasta la operación |
| Costo de ventas y valuación de inventario | 240 h | 80 % | Kardex valorizado automático |
| Facturas de proveedores | 9.700 | 70 % | ARCA «Mis Comprobantes» + lectura automática + control a tres vías |
| Cheques recibidos | 11.300 | 70 % | Alta automática de e-cheqs desde el banco |
| Recibos de aplicación | 18.000 | 70 % | Aplicación automática por regla |
| Liquidaciones y certificados de granos | 6.600 | 70 % | Servicios web de ARCA |
| Asientos manuales | 940 | 70 % | Asientos recurrentes generados: reversos, prorrateos, costo, impuestos |
| Cierre mensual | 720 h | 60 % | Conciliaciones automáticas |
| Órdenes de pago | 8.700 | 60 % | Propuesta de pagos por vencimiento + pago por Interbanking |
| Impuestos | 840 h | 50 % | Liquidación desde libros y padrones |
| Recibos de cobranza | 15.900 | 50 % | Recibo propuesto desde transferencia o e-cheq identificado |
| Notas de crédito | 7.800 | 40 % | Flujo de autorización en la plataforma |
| Facturas de venta | 32.300 | 25 % | Factura desde la nota de venta y el cotizador |
| Ajustes de stock | 4.300 | 0 % | Se mantienen: cada ajuste es un control, con causa y autorización |

Sobre las horas que quedan se suma un 10 % de control de calidad (revisión de excepciones).

**Costo de las herramientas: unos 23.400 USD por año.**

| Concepto | USD por año |
|---|---:|
| Interbanking | 3.600 |
| Lectura automática de facturas | 600 |
| Servidor y respaldo | 1.200 |
| Mantenimiento externo (0,3 de un desarrollador) | 15.000 |
| Capacitación, anualizada | 3.000 |

Los servicios de ARCA no tienen costo.

## 6. Dotación objetivo y ahorro

| Escenario | Dotación administrativa objetivo | Puestos liberados | Ahorro bruto | Ahorro neto* |
|---|---:|---:|---:|---:|
| A. Back office de sucursales centralizado | 16 | 7 | 237.300 USD/año | 180.000 USD/año |
| B. Una administrativa por plaza (atención presencial) | 22 | 1 | 33.900 USD/año | −23.400 USD/año |

\* Neto de herramientas y del analista de datos nuevo. Al costo medio estimado; con la nómina real puede cambiar.

**Recomendación.** Ir hacia el escenario A en forma gradual: por bajas naturales y reasignaciones, no con despidos.

- **Reforzar:** sumar 1 persona a Contabilidad (impuestos) y crear el puesto de analista de datos.
- **Reasignar el tiempo liberado en sucursales a lo que hoy falta:**
  - cobranza preventiva y gestión de mora (el 58 % de lo vencido a más de 30 días no tiene acción documentada);
  - originación de granos (Joaquín dice que es su punto más débil);
  - control de stock.

## 7. Hoja de ruta

| Plazo | Qué | Efecto |
|---|---|---|
| 0 a 3 meses | Extractos de Interbanking y conciliación en la plataforma. Notas de débito por intereses automáticas. Reporting mensual desde la plataforma. Asientos recurrentes generados. Contratar a quien se ocupe de impuestos. | Libera unas 1.900 h por año en Tesorería, Sucursales y Contabilidad; meta: cierre en menos de 10 días |
| 3 a 6 meses | Importación de comprobantes de ARCA con lectura automática y control a tres vías. Alta automática de e-cheqs y aplicación por regla. Kardex valorizado como costo de ventas. Analista de datos. | Libera unas 1.700 h por año en Cuentas a pagar y Cobranzas |
| 6 a 12 meses | Servicios web de granos de ARCA. Propuesta de pagos y de reposición. Flujo de autorización de notas de crédito. Centralización del back office de sucursales (piloto en 2 plazas). | Libera unas 1.500 h por año; dotación administrativa objetivo de 16 |
| Permanente | Capacitación cruzada: cada puesto con un reemplazo. Revisión trimestral de tiempos con el tablero de operaciones por usuario. | Continuidad y control |

## 8. Riesgos y controles

- **Dependencia de personas.** En cinco áreas, una persona hace entre el 59 % y el 100 % del trabajo: Cobranzas (Eberbach 100 %), Tesorería (Tonetti 87 %), Granos (Gutierrez 71 %), Compras (Menghini 69 %) y Contabilidad (Simondi 63 %). La automatización no lo resuelve sola: hace falta un reemplazo nombrado y entrenado en cada puesto.
- **Separación de funciones.** Quien audita también carga el cierre. Con menos personas, hay que separar quién carga, quién aprueba y quién concilia; la plataforma deja registrado quién hizo cada cosa.
- **Cambio.** Automatizar sin limpiar los datos traslada los errores más rápido. Primero conviene bajar las anulaciones y los ajustes de stock.
- **La medición es un piso.** El tiempo de sistema no ve el trabajo en planillas ni la atención al cliente. Por eso se usa el mayor de los dos métodos y se muestra la sensibilidad.

## 9. Pendientes para validar

1. **Nómina:** legajos con puesto, centro de costo y jornada, para reemplazar el costo medio estimado y explicar la diferencia entre 39 puestos por costo y 23 por evidencia en el sistema.
2. **Cronometraje en la visita de noviembre:** muestra en 2 sucursales, cobranzas y contabilidad, para ajustar los tiempos estándar (hoy son supuestos).
3. **Contabilidad:** confirmar la vacante de impuestos y la cantidad de asistentes.
4. **Granos:** separar la parte comercial de la administrativa en la nómina de «Administración commodities».
5. **Depósitos:** estudio de trabajo físico (toneladas y bultos por persona), que este análisis no cubre.

## Trazabilidad

Todos los archivos están en `C:\Users\j_p_r\AppData\Local\Temp\claude\C--Windows-system32\05bc79e9-ac1a-4bfd-b4af-1501cdcec5f0\scratchpad\personal\`.

| Archivo | Qué tiene |
|---|---|
| `extraer.py` | Consultas a la base; cada SQL queda en `sql/` y su resultado en `datos/` |
| `usuarios.py` | Usuarios activos y sus grupos (`usuarios_activos.csv`) |
| `areas.py` | Asignación de cada persona a un área |
| `uso_erp.py` | Tiempo de sistema medido por persona (`uso_erp_persona.csv`) |
| `analisis.py` | Volumen por tiempo estándar por proceso y área (`volumen_proceso_mes.csv`) |
| `final.py` | Dotación justificada, automatización, objetivo, sensibilidad y escenarios |
| `resumen.json` | Todas las series para los tableros |
