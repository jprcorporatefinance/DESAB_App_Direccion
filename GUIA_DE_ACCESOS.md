# DESAB · Gestión integral — guía de accesos para la Dirección

Para Andrés. Preparada por JPR Consulting · Juan Pablo Rossi. Versión 1.5.0 (31/10/2026).

Esta guía sirve para decidir **quién entra a qué**. Explica qué muestra cada parte de la plataforma, qué riesgo tiene darla
y qué perfil conviene a cada puesto. Va acompañada de la planilla `accesos_desab.xlsx`: tiene las 119 personas del
organigrama, cada una con el perfil sugerido según su puesto, para que marques a quién das acceso y qué cambiás.

## 1. Cómo funciona el acceso

- Cada persona entra con **su usuario y su clave**. Nadie comparte usuario. La primera vez, la plataforma le pide cambiar
  la clave provisoria.
- Cada usuario tiene un **perfil**: el de su gerencia o su puesto. El perfil dice, para cada una de las 26 secciones, si la
  persona **ve y edita** (C), **sólo ve** (L) o **no ve** (–).
- Si a alguien hay que darle o sacarle una sección puntual, se cambia sólo para esa persona, sin tocar su perfil. Queda
  marcado como «ajustado».
- Lo que una persona no tiene permitido no le aparece en el menú, y el servidor lo rechaza aunque escriba la dirección.
- Queda registrado cada ingreso, cada intento rechazado, cada alta o baja y cada cambio que alguien hace.
- **Acceso hasta:** al dar de alta se puede poner una fecha de vencimiento. Es lo recomendado para el equipo de prueba y
  para auditores o asesores externos.

Dónde se hace: **Configuración → Usuarios y accesos**. Los perfiles se cambian en la pestaña «Perfiles por gerencia».
Desde **Organización → Organigrama** se pueden marcar varias personas y crear sus usuarios de una vez, con el perfil que
corresponde a su puesto. La plataforma muestra la clave provisoria de cada una una sola vez: hay que pasarla por un canal
privado.

## 2. Qué hace cada sección y a quién darla

La columna «Cuidado» resume qué expone la sección si se da de más.

| Sección | Qué muestra y qué permite | Cuidado | Para quién |
|---|---|---|---|
| **Dirección** | El resumen de la empresa: semáforos, indicadores y alertas del mes | Muestra el resultado de toda la empresa | Dirección; en sólo lectura, gerentes de AyF, Contable, Tesorería y auditor |
| **Estados financieros y Tablero Dirección** | Estado de resultados, balance y flujo mes a mes desde 2010 | Resultados, deuda y patrimonio completos | AyF y Contable editan; Dirección y auditor leen |
| **Presupuesto** | Las versiones del presupuesto, sus supuestos, Monte Carlo y la aprobación | Quien edita cambia el plan de la empresa | Edita AyF; las áreas lo leen para ver su parte |
| **Análisis por entidad** | Resultado y presupuesto por plaza, unidad de negocio y entidad | Rentabilidad de cada unidad | AyF edita; gerentes de área leen |
| **Tesorería** | Flujo de fondos proyectado a 13 semanas, posición del día, plan de pagos y cobranza | Saldos y compromisos de pago | Tesorería y AyF editan; Créditos, Granos y Contable leen |
| **Bancos** | Saldos y movimientos por banco, conciliación, conexión con Interbanking | Saldos bancarios reales | Tesorería y AyF |
| **Granos y cobertura** | Canje, cosecha, posiciones y cobertura en A3 | Posiciones abiertas | Granos edita; Tesorería, Créditos y AyF leen |
| **Cierre y reporting** | El cierre mensual y el control del presupuesto contra lo real | Desvíos por área | AyF y Contable editan; Dirección y auditor leen |
| **Explorador de operaciones** | Cada asiento y cada factura del ERP, con su detalle | **Es la sección más abierta**: muestra todo lo contable, de cualquier proveedor o cliente | Sólo AyF, Contable y auditor. No darla a áreas operativas sin motivo |
| **Rentabilidad** | ROIC repetible y no repetible, EVA por ejercicio, por cliente y por vendedor | Margen por cliente y por vendedor | Dirección y AyF |
| **Valuación** | Valor de la empresa por CFROI y APV, fuentes y usos de fondos | Lo que vale la empresa | **Sólo Dirección** (AyF en lectura) |
| **Costo de ventas por kardex** | El costo real de cada producto y cada venta | Márgenes por producto | AyF y Compras editan; Logística lee |
| **Informes** | Granos (cobertura y rentabilidad) y personal (carga y dotación) | Dotación por área | AyF, Marketing y RRHH leen |
| **Causas y soluciones** | Por qué la empresa destruye valor y qué lo corrige, con el EVA de cada solución | Diagnóstico estratégico | Dirección; AyF en lectura |
| **Equilibrio financiero** | Liquidez, rentabilidad, solvencia y riesgo, cada uno con su meta | Situación financiera completa | Dirección; AyF en lectura |
| **Mellizo digital** | Agentes de IA por puesto que preparan análisis y decisiones para la bandeja | Quien edita puede poner agentes a trabajar, y eso consume la cuenta de IA | Dirección y AyF |
| **Clientes** | Cartera, Pareto, ficha integral de cada cliente, costos y precios, Nosis | **Datos crediticios y personales de los clientes** | Créditos y Cobranzas y Gerencia comercial editan |
| **Cotizador** | Arma presupuestos a clientes. **El vendedor ve sólo su cartera** | Precios y condiciones | Vendedores, Comercial, Energía |
| **Comercial** | Ranking y eficiencia de vendedores, clientes ganados y perdidos por zona | Desempeño de cada vendedor | Gerencia comercial y Créditos editan; Dirección, AyF, Marketing, Compras, Energía y el vendedor (sólo lo suyo) leen |
| **Mercado y entorno** | Macro, precios de granos e insumos, clima, competencia y mapa de venta y EVA por zona, con fuentes públicas | Estrategia comercial y EVA por zona | Dirección y AyF editan; Granos y Comercial leen |
| **Consultoría JPR** | Los entregables de la consultoría, la presentación al Directorio y la memoria del proyecto | Diagnóstico completo de la empresa | De fábrica, **sólo Dirección**. Se puede abrir por carpeta (por ejemplo, la Etapa 4 al auditor) |
| **Cierre contable (RT 54)** | El puente entre gestión y contabilidad, los estados contables reexpresados con comparativo, anexos, notas y los ajustes de cierre (se proponen y los aprueba otra persona) | Prepara el balance que firma el contador: quien edita propone ajustes que cambian el resultado | AyF y Contable editan; auditor lee |
| **Botón «Actualizar»** | Vuelve a leer el ERP y recalcula todo (5 a 20 minutos) | No cambia datos del ERP, pero ocupa el servidor | AyF, Contable y Sistemas |
| **Usuarios y accesos** | Alta, baja, perfiles y el historial de accesos | **Quien la tiene puede darse cualquier permiso** | **Dos o tres personas como máximo**: Andrés y Sistemas |
| **Organización** | Organigrama, «mi puesto», manual de puestos, autorizaciones y el presupuesto por responsable | Cada uno ve según su nivel: el director toda la empresa, el operario sólo su puesto | Todos en lectura; RRHH edita |
| **Remuneraciones** | Sueldo, neto y costo laboral de cada persona | **Confidencial** | **Sólo Dirección y RRHH** |

## 3. Los perfiles propuestos

Vienen cargados así. Se aprueban o se cambian desde la pantalla, sin tocar nada técnico. «Organización» en sólo lectura
la tienen todos.

| Perfil | Para | Ve y edita | Sólo ve |
|---|---|---|---|
| **DIR** Dirección | Directores | Todo | — |
| **AYF** Administración y Finanzas | Gerente de Administración | Estados, presupuesto, análisis, tesorería, bancos, cierre, explorador, rentabilidad, costo, mellizo, actualizar | Dirección, granos, valuación, informes, causas, equilibrio, clientes, cotizador |
| **CON** Contable / Impuestos | Contaduría | Estados, cierre, explorador, actualizar | Dirección, presupuesto, análisis, tesorería, bancos |
| **TES** Tesorería | Tesorería | Tesorería, bancos | Dirección, cierre, explorador |
| **CYC** Créditos y Cobranzas | Cuentas corrientes, servicios financieros | Clientes | Tesorería, granos, cotizador |
| **GRA** Granos | Granos | Granos | Tesorería |
| **COM** Gerencia comercial | Gerente y líderes comerciales | Clientes, cotizador (todas las carteras; da de alta vendedores) | — |
| **VEN** Vendedor | RTAC y vendedores | Cotizador, **sólo su cartera** | — |
| **ENE** Energía | Combustibles | Cotizador | Presupuesto, análisis, clientes |
| **CPR** Compras | Compras y proveedores | Costo | Presupuesto, análisis, explorador, clientes |
| **LOG** Logística y depósitos | Logística, depósitos, distribución | — | Presupuesto, análisis, explorador, costo |
| **MKT** Marketing | Marketing | — | Presupuesto, análisis, informes, clientes |
| **RRH** Recursos Humanos | RRHH | Organización, remuneraciones | Presupuesto, informes |
| **SIS** Sistemas | TIC | Usuarios, actualizar | — |
| **AUD** Auditor / asesor externo | Externos, con fecha de vencimiento | — | Dirección, estados, presupuesto, análisis, cierre, explorador |
| **OPE** Operativo | Operarios, choferes, auxiliares | — | Sólo su puesto en Organización |

**Para revisar con atención:** Logística, Compras y Tesorería tienen el Explorador en lectura (Contable lo edita), y con él
ven todos los asientos y facturas. Si preferís que esas áreas no vean lo contable de toda la empresa, sacales el
Explorador del perfil.

## 4. Recomendaciones

1. **Empezar chico.** Para la etapa de prueba: Dirección, AyF, Tesorería, Contable, Créditos, Granos, la Gerencia
   comercial y dos o tres vendedores. Todos con «Acceso hasta» a 30 días. Después se suma el resto.
2. **Usuarios y accesos, a muy pocos.** Quien administra usuarios puede darse cualquier permiso.
3. **Remuneraciones, Valuación y Consultoría** quedan en la Dirección salvo decisión expresa.
4. **Vendedores** con su número de vendedor del ERP: así ven sólo sus clientes. Los da de alta la Gerencia comercial
   desde Cotizador → Accesos, o vos desde el organigrama.
5. **Bajas el mismo día** que alguien deja la empresa: «Dar de baja» corta el acceso y cierra sus sesiones.
6. **Revisar el historial** una vez por mes: ingresos rechazados, accesos fuera de horario, cambios de permisos.

## 5. Cómo usar la planilla

`accesos_desab.xlsx` tiene tres hojas:

- **Personas:** las 119 personas del organigrama, con su puesto, su área, el perfil sugerido y un usuario sugerido. Para
  cada una completás «¿Accede?» (Sí/No), y si querés otro perfil, «Perfil final», excepciones y fecha de «Acceso hasta».
- **Perfiles:** la matriz de los 16 perfiles por las 26 secciones (C / L / –). Si cambiás algo, Sistemas lo carga en la
  pestaña «Perfiles por gerencia».
- **Secciones:** el resumen de la tabla del punto 2.

Con la planilla completa, Sistemas crea todos los usuarios en una sola tanda (`admin.py importar`, punto 4.1 de
`LEEME_INSTALACION.md`), con el perfil final, las excepciones y la fecha de «Acceso hasta» que marcaste. Para un vendedor,
escribí «vendedor 89» (su número del ERP) en Observaciones.
