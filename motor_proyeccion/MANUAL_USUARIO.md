# Motor de proyección · Manual de uso

*Para la Dirección y la gerencia de DESAB · 30/11/2026*
*Cifras en dólares (USD). EJ = ejercicio de julio a junio. Datos reales hasta octubre de 2026.*

---

## 1. Dónde está y para qué sirve

Lo encontrás en el Tablero de la Dirección, en el menú **«3 · Qué prevemos › Motor de proyección»**.

Tiene cuatro pantallas.

Las cuatro comparten el mismo escenario. Lo que cambiás en una se ve en las otras tres.

### Presupuesto de venta editable

Es la grilla de ventas, mes a mes, desde julio de 2025.

Podés ver las filas de cuatro maneras: rubro → plaza, plaza → rubro, familia o cliente.

Podés ver las columnas por mes, por trimestre o por ejercicio.

Abajo tenés dos gráficos. Uno muestra la venta mensual con la banda de lo probable del pronóstico. El otro muestra el EVA de 12 meses, el de la base y el de tu escenario.

**Para qué sirve:** para preguntar «¿y si vendemos tanto en tal rubro o en tal plaza?» y ver en el momento qué le pasa al valor.

### Estados proyectados

Es el estado de resultados y la situación patrimonial, renglón por renglón.

En cada columna, el balance cierra: activo menos pasivo menos patrimonio da cero.

**Para qué sirve:** para ver cómo queda el resultado y el balance con tu escenario, y para cambiar un gasto o un saldo directamente.

### Caja proyectada

Es el flujo de fondos por concepto: lo operativo, las inversiones y el pago de deuda.

Muestra el disponible y la deuda al cierre de cada período.

Abajo tenés el saldo de cada banco y cuenta, del día al ejercicio.

También tenés el puente del EJ27: cuánto del resultado se queda en capital de trabajo o en deuda.

**Para qué sirve:** para saber cuánta caja va a haber y cuánta deuda hace falta. Esta pantalla no se edita: se mueve sola con lo que cambiás en las otras.

### Palancas y escenarios

Son ocho palancas, cada una con el rango que DESAB ya logró en los últimos cinco ejercicios.

Abajo tenés el tornado del EVA del EJ27, el mapa de valor y la comparación de escenarios grabados.

**Para qué sirve:** para ver qué palanca mueve más el valor, y para grabar y comparar escenarios.

---

## 2. Cómo se lee

### Los colores de las celdas

- **En tinta, sobre blanco:** lo real. Sale del sistema de gestión.
- **En azul, con fondo celeste:** lo proyectado. Sale de los modelos.
- **En verde:** lo que vos editaste en el escenario.

Un trimestre o un ejercicio que mezcla meses reales y proyectados se marca como «real y proyectado».

Arriba de cada grilla hay una leyenda que te lo recuerda.

### El panel en vivo

Arriba de cada pantalla hay ocho indicadores del EJ27:

- EVA
- ROIC abierto
- WACC
- Margen NOPAT
- Rotación
- Ciclo de caja
- Ventas
- Z″ de Altman

Sin cambios, debajo de cada uno ves su valor de base.

Con cambios, ves la diferencia contra la base. En verde si mejora, en rojo si empeora.

Si pasás el mouse por un indicador, aparece su fórmula.

El EJ27 suma lo real de julio a octubre de 2026 y lo proyectado de noviembre en adelante.

Para que tengas la referencia: al 29/11/2026, la base del EJ27 da un EVA de −1,72 M, con un ROIC de 2,9 % contra un WACC de 5,6 %.

### El trazado del impacto

Cuando hay cambios, debajo del panel aparece el **trazado del impacto**.

Es una cadena que te cuenta, paso a paso, por dónde viajó tu cambio:

ventas → cuentas por cobrar → inventario → proveedores → deuda → resultado → ROIC → EVA.

Sirve para entender *por qué* el EVA se movió lo que se movió.

En el ejemplo 1 (sección 7) tenés uno completo.

---

## 3. Cómo se edita

### Cambiar una celda de venta

Hacé **doble clic** en una celda proyectada (azul).

Escribí el nuevo valor, **en millones de USD**, y apretá Enter.

Escape o hacer clic afuera cancela.

Las celdas reales no se editan. Tampoco las columnas que mezclan meses reales y proyectados.

Un clic simple no edita: abre el detalle (ver sección 4).

Podés editar el total, un rubro, una plaza o una plaza dentro de un rubro.

Podés hacerlo en un mes, en un trimestre o en un ejercicio.

El cambio tarda menos de un segundo en recorrer los tres estados y el panel.

### Cómo se reparte un total

Si cambiás un total (por ejemplo, un rubro en un trimestre), el motor lo reparte hacia abajo.

Vos elegís la regla, arriba de la grilla, en «Reparto de un total»:

- **Según la proyección:** cada celda recibe en proporción a lo que ya tenía proyectado. Es la regla de siempre.
- **Partes iguales:** todas las celdas y meses reciben lo mismo.
- **Según el año anterior:** se reparte como se vendió en los mismos meses del año pasado.

Las celdas que no tocaste no se mueven.

Los totales siempre son la suma de sus partes.

### Cambiar un renglón de los estados

En los estados proyectados podés editar:

- venta, costo y gastos de comercialización, administración y logística;
- los saldos de clientes, inventario y proveedores (estos, sólo mes a mes).

Acá el motor no pisa el número. Lo traduce en la **palanca que lo mueve**.

Por ejemplo, si bajás un gasto, el motor lo convierte en un cambio de la estructura de ese mes. Si cambiás el saldo de clientes, lo convierte en días de cobro.

Antes de sumarlo, te pregunta. El mensaje dice algo así: «Para llevar tal renglón de tanto a tanto, el motor aplica tal cambio. ¿Lo sumo al escenario?».

Si decís que no, no pasa nada.

Así, todo lo que editás queda conectado con el resto de los estados y con la caja.

### Mover una palanca

En «Palancas y escenarios», corré la barra de la palanca que te interese.

Las palancas son: volumen de venta, margen bruto, gastos de estructura, días de cobro, días de inventario, días de proveedores, tasa de la deuda bancaria e inversión en bienes de uso.

También podés tocar una barra del tornado: la palanca se lleva a ese extremo.

---

## 4. Ir al detalle (drill-down)

Con un **clic** en cualquier celda abrís su detalle.

### En la venta

Celda → **composición** (qué rubros o plazas la forman) → **facturas y liquidaciones** → **comprobante**, con sus renglones y su asiento.

En una celda proyectada, el detalle te muestra el valor de base, cuánto lo editaste y qué cambios del escenario la mueven.

Un control hecho el 30/11/2026: Fitosanitarios de octubre de 2026 da 6,46 M en la grilla, y la suma de sus 3.039 comprobantes da 6,46 M.

### En los estados y en la caja

Renglón → **cuentas** → **asientos**, con su contraparte y su comprobante.

Al lado de cada renglón proyectado hay una explicación de cómo se calcula.

Un saldo real de banco te lleva a los asientos de ese mes.

---

## 5. Escenarios

Un escenario es una **lista de cambios** sobre la base.

La base nunca se pisa.

### La barra del escenario

Está arriba de las cuatro pantallas.

Muestra cada cambio vigente como una etiqueta verde, con una **«×»** para sacarlo.

Si sacás uno, los demás quedan.

**«Volver a la base»** saca todos los cambios de una vez.

Los cambios sin grabar quedan en tu navegador. Para no perderlos ni compartirlos, grabalos.

### Grabar

Tocá **«Guardar escenario»**.

Te pide un nombre y, si querés, una nota.

Queda grabado con tu usuario, la fecha y hasta qué mes había datos reales.

Grabar y borrar piden permiso de edición en el Tablero. Con permiso de lectura podés simular todo, pero no grabar.

### Abrir

En la barra, elegí uno en **«Abrir un escenario grabado»**.

Cada opción muestra el nombre, el autor y la fecha.

### Comparar

En «Palancas y escenarios», abajo, ves todos los escenarios grabados lado a lado, con la base.

Cada escenario se vuelve a calcular sobre la base vigente. Si entró un mes real nuevo, sus cifras se actualizan.

### Borrar

En la misma tabla, tocá **«Borrar»** debajo del escenario.

Te pide confirmación. No se puede deshacer, pero la base no se toca.

---

## 6. Avisos de rango

Cada palanca tiene un **rango histórico**: lo mínimo y lo máximo que DESAB logró en los últimos cinco ejercicios, sin las ganancias o pérdidas que trajo la macro.

Si pedís algo fuera de ese rango, el motor **lo calcula igual**.

Pero te avisa, en la barra del escenario, con un triángulo y la leyenda «fuera del rango histórico: se calcula igual».

En las palancas, el valor fuera de rango se pinta en rojo.

**Qué significa:** que estás pidiendo algo que DESAB nunca hizo en cinco años. No es imposible, pero es una apuesta nueva, no algo ya probado.

Un ejemplo del 29/11/2026: 15 días más de cobro dan 136 días en diciembre, cuando el máximo de ese mes en cinco ejercicios fue 130.

Otro caso: en gastos de estructura, el EJ26 ya fue el mejor año. Bajarla más es una decisión nueva.

En la venta, el aviso sale sólo cuando tocás el **total**, contra la banda de lo probable de 12 meses. Un cambio grande en una celda suelta se calcula sin aviso.

---

## 7. Tres ejemplos resueltos

Las cifras son de los controles del 30/11/2026, sobre la base del 29/11/2026.

### Ejemplo 1 · Más Fitosanitarios en marzo de 2027

1. Entrá a «Presupuesto de venta editable».
2. Dejá las columnas por mes.
3. Buscá la fila Fitosanitarios y la columna marzo de 2027.
4. Doble clic, escribí **9,5** y Enter.

La venta del EJ27 sube **7,10 M** y el EVA, **0,26 M**.

El trazado del impacto dice:

> +7,10 M de ventas → +1,01 M de cuentas por cobrar → +0,37 M de inventario → +2,06 M de proveedores → +1,54 M de deuda en el pico → +0,43 M de resultado → +0,44 pp de ROIC → +0,26 M de EVA

**Cómo se lee:** vender más obliga a financiar clientes e inventario. Parte lo ponen los proveedores y parte la deuda. Lo que queda, después de pagar todo eso, es el EVA.

### Ejemplo 2 · Menos gastos de comercialización en marzo de 2027

1. Entrá a «Estados proyectados».
2. Buscá el renglón «Gastos de comercialización», columna marzo de 2027.
3. Doble clic. Está en **1,45 M**. Escribí **0,50** y Enter.
4. El motor te pregunta si aplica la estructura **−44,8 %** en ese mes. Aceptá.

El resultado sube **0,90 M**. El ahorro es de 0,95 M.

**Cómo se lee:** el motor no pisa el gasto, mueve la palanca de estructura. Así el cambio llega también a la caja y a los indicadores.

### Ejemplo 3 · Medio punto más de margen bruto

1. Entrá a «Palancas y escenarios».
2. Corré la palanca «Margen bruto» a **+0,50 pp**.

El EVA sube **0,24 M**.

Coincide con el tornado: cada punto de margen vale **473 mil USD** de EVA. Medio punto, unos 237 mil.

**Cómo se lee:** el margen es la palanca más potente por unidad. Pero la historia repetible sólo le da un rango de −0,65 a +0,85 pp (al 29/11/2026).

---

## 8. Límites

**Día y semana, sólo en la caja por banco.**
La venta y los estados se proyectan mes a mes. Por eso esas grillas van por mes, trimestre o ejercicio.

**Familia y cliente se ven, pero no se editan.**
El escenario se edita por rubro y por plaza. Familia y cliente acompañan esos cambios.

**El reparto por banco es el de la base.**
Con tu escenario cambian el flujo, el disponible y la deuda. Pero el saldo de cada banco sigue siendo el de la base.

**La cartera de cheques, certificados y remesas va como un solo total.**
En la caja diaria no se abre. Su detalle real está en el balance.

**Proveedor y operación no son filas de la grilla.**
El motor no proyecta la venta por proveedor. Las operaciones se ven en el detalle (drill-down). Sucursal equivale a plaza.

**Los subrubros del balance se ven sólo en los meses reales.**
La proyección del balance va por rubro.

**La base no tiene devaluación.**
Proyecta con el tipo de cambio constante. Una devaluación se arma como escenario.

**Para los próximos tres meses de caja, mirá también la caja de Tesorería.**
La caja multiescala parte de los documentos abiertos y ya tiene lo real del mes. El motor rinde más para el resto del ejercicio, porque ve la cosecha nueva.

**La base no incluye las decisiones del plan.**
El motor proyecta el negocio como viene. Las mejoras del presupuesto (margen, gastos, cobro, inventario) las agregás vos como escenario.

---

## 9. Glosario de indicadores

**EVA (valor económico agregado).**
Lo que queda después de pagar el costo de todo el capital. Si es positivo, se crea valor; si es negativo, se destruye.
EVA = (ROIC − WACC) × capital empleado.

**ROIC abierto.**
Cuánto rinde, por año, cada dólar puesto en el negocio. Capital: clientes, inventario, bienes de uso y un mes de gastos.
ROIC = margen NOPAT × rotación.

**WACC.**
Lo que le cuesta a DESAB el capital que usa, sumando todas sus fuentes. Es la vara que el ROIC tiene que superar.

**Margen NOPAT.**
La ganancia operativa después de impuestos, por cada dólar vendido.

**Rotación.**
Cuántas veces por año las ventas «dan vuelta» el capital empleado.

**Ciclo de caja.**
Días de inventario más días de cobro menos días de proveedores. Si es negativo, los proveedores financian más de lo que la empresa inmoviliza.

**Ventas.**
Las ventas del EJ27: real de julio a octubre de 2026 y proyectado después.

**Z″ de Altman.**
Un puntaje de solidez financiera. Cuanto más alto, más lejos de una crisis. Baja si cae la rentabilidad o si sube la deuda.

**Días de cobro, de inventario y de proveedores.**
Cuántos días tarda en cobrarse una venta, cuántos días está la mercadería en depósito y cuántos días se tarda en pagar.

**Banda de lo probable (p10–p90).**
El rango donde el pronóstico espera la venta en 8 de cada 10 casos.

**Base.**
La proyección de los modelos, sin ningún cambio tuyo.

**Escenario.**
La base más la lista de cambios que hiciste.
