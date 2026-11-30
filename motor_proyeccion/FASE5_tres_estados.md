# Motor de proyección integrada · Fase 5: tres estados integrados

JPR Consulting · DESAB S.A. · 23/11/2026 · documento de trabajo

## 1. Conclusión

Los tres estados quedan armados desde el mayor y proyectados con relaciones aprendidas de la historia: resultados por mes, situación patrimonial por mes y caja por día y por cuenta. Cierran entre sí al centavo.

- **Pruebas de cierre de la proyección:**
  - activo = pasivo + patrimonio en cada mes: diferencia máxima de 3 × 10⁻⁸ USD;
  - puente resultado → caja: 0,01 USD;
  - caja diaria contra el balance: 4 × 10⁻⁸ USD.
- **Circularidad del financiamiento** (deuda → intereses → resultado → caja → deuda): converge en 5 iteraciones; en la última la deuda cambió 0,11 USD.
- **La historia reproduce los balances firmados:** en EJ24, EJ25 y EJ26 los rubros principales difieren entre 0 % y 4 %, y las ventas y el resultado antes de impuestos coinciden.

**EJ27 en el escenario base** (julio a octubre de 2026 real; noviembre de 2026 a junio de 2027 proyectado):
- **Resultado del ejercicio:** −0,04 M USD, contra +0,3 M en EJ26 (corrida del 29/11, con el costo de granos completo y la tasa bancaria medida de la sección 5.3). La ganancia bruta baja de 14,7 a 12,4 M USD, porque crece la parte de la venta que es por cuenta y orden (sólo deja la comisión) y bajan los otros resultados por ventas.
- **Caja:** el disponible (sin cartera de cheques ni remesas) se mantiene en la caja mínima de tesorería, 2,95 M USD; la caja total del balance va de 5,5 a 7,8 M.
- **Deuda:** el pico es 16,8 M USD en marzo de 2027 (19,0 M antes de la 5.3), cuando las cuentas por cobrar llegan a 51,5 M USD por la campaña. En junio de 2027 baja a 3,9 M. Unos 3,2 M del pico son el financiamiento que el año pasado tomó DESAB en sus cuentas comitentes (Wetpampean y Facimex en pesos, −2,5 M en abril de 2026); el base ya no lo copia y lo cubre con deuda.
- **Lectura:** «pierdo plata y la caja no baja», porque los proveedores financian 5,2 M USD.
- **Motor contra multiescala:** comparados de igual a igual (antes del capital de la deuda y con lo real de noviembre), la diferencia es de 5,4 M USD, no de 9,6 M. El motor reproduce el año anterior (3,1 contra 2,3 M reales); la multiescala queda 4,6 M abajo, sobre todo por una cosecha prudente en mayo–junio. Después de corregir el motor (sección 5.2), la diferencia comparable es de 4,6 M y el motor da lo mismo que el año pasado: 2,33 contra 2,32 M.

## 2. Decisiones de medición (hallazgos del mayor)

| Hallazgo | Medido | Cómo se resolvió |
|---|---|---|
| DESAB cierra todas las cuentas el 30/6 y las reabre el 1/7 | Saldos en cero al cierre | Se excluyen los asientos de apertura y cierre; el resultado acumulado queda en «Resultados no asignados» |
| El «dólar histórico» del mayor no sirve para las cuentas monetarias | Junio-2026: créditos 118,8 M USD históricos contra 34,4 M al dólar de cierre | Patrimonio = pesos del mayor ÷ dólar del último día del mes (el mayor ya trae la diferencia de cambio y la reexpresión) |
| El `debe_usd` del mayor subvalúa los resultados | Ventas EJ26: 109,5 M USD contra 146 M (pesos firmados ÷ dólar del día) | Resultados = pesos de cada asiento ÷ dólar de ese día |
| La venta de operaciones no es la «venta neta» del balance | EJ26: de 144 M vendidos, 62,5 van a venta de insumos, 41,2 a granos, 30,4 a comisiones de cuenta y orden, 4,2 a resultados financieros y 2,5 a logística | Se aprende el reparto por renglón cruzando cada operación con su asiento (12 meses) |
| Las cuentas de amortización acumulada y el aumento de bienes de uso traen la reexpresión | Amortización: 1,49 M contra 0,87 M de gasto. Inversión: 3,3 M/año contra 0,2–0,4 M de facturas | Amortización desde las cuentas de gasto; inversión desde las facturas imputadas a bienes de uso |
| Asientos partidos entre dos meses | 88 meses históricos no cierran por hasta 41.627 USD (feb-2026); el acumulado vuelve a cero | Es el hallazgo de partida doble de la Fase 3; la proyección cierra exacto |

- **Mapeo de rubros:** es el de `cierre/rubros.py`, cotejado contra los EECC firmados, con los mismos nombres y el mismo orden que el balance de DESAB. Si el contador reasigna una cuenta en la pantalla de estados, el motor la toma.
- **Granularidad del patrimonio:** sección → rubro → subrubro (grupo de 4.º nivel del plan) → cuenta.

## 3. Relaciones aprendidas (se recalculan en cada corrida)

| Relación | Cómo se estima | Valor actual |
|---|---|---|
| Operaciones → renglones de resultados | Cada operación de 12 meses cruzada con su asiento | Insumos: 62,2 % venta, 28,9 % comisión de cuenta y orden, 3,5 % recargos, 2,8 % logística. Granos: 99,7 % venta |
| Costo de ventas | Costo / ventas del mayor, 12 meses, con el costo de granos completo (5.3) | 0,940 |
| Otros resultados por ventas | % de la venta de operaciones, 12 meses | 2,9 % |
| Gastos de estructura | Mismo mes del año anterior × (1 + β · crecimiento de la venta); β por regresión EJ15–EJ26 | β = 0,50: por cada 10 % de venta la estructura sube 5,0 % |
| Ventas → cuentas por cobrar | Días de cobro × venta de 12 meses / 365, por mes del año (mediana de 3 ejercicios) | 74 días en julio a 125 en febrero |
| Costo → bienes de cambio | Días de inventario × costo de 12 meses / 365, por mes del año | 51 días en mayo a 82 en septiembre |
| Compras → proveedores | Días de proveedores × compras de 12 meses / 365, por mes del año | 192 días en agosto a 251 en diciembre |
| Bienes de uso | Inversión: promedio de 36 meses de facturas. Amortización: tasa de 12 meses sobre el saldo | 28,7 mil USD/mes; 1,97 % mensual |
| Financiamiento | Caja mínima operativa de tesorería sobre el disponible (la misma de la caja multiescala; sin ella, percentil 25 de caja / venta). Tasa = costo efectivo medido de la deuda bancaria, sólo sobre préstamos (5.3) | 2,95 M USD de disponible; 6,53 % anual |
| Impuesto a las ganancias | Tasa efectiva de EJ24–EJ26 sobre el resultado antes de impuestos positivo | 5,9 % |

**Sobre la no linealidad:**
- Los días cambian con el mes del año: la campaña estira el cobro a 125 días en febrero y lo acorta a 74 en julio.
- La estructura responde a la venta con elasticidad menor que 1.
- La deuda se activa sólo cuando la caja cruza el mínimo.
- La relación días → saldo es lineal dentro de cada mes. Sumar el segmento de cliente (ya medido en la Fase 4) es una mejora posible.

**Proveedores a más de 190 días:** es mucho, y se explica porque el saldo incluye la deuda con productores por granos y los planes Z de Corteva, mientras que la base son sólo las compras de insumos. La relación es estable y se aprendió así; no es un error de signo.

## 4. Puente económico-financiero

Del resultado a la variación de caja, partida por partida, en M USD:

| Partida | EJ26 real | EJ27 (4 real + 8 proyectado) |
|---|---:|---:|
| Resultado del período | 0,30 | −1,57 |
| + Amortizaciones (no mueven caja) | 0,87 | 0,76 |
| − Aumento de cuentas por cobrar | −3,70 | −2,22 |
| − Aumento de bienes de cambio | −0,08 | −1,19 |
| + Aumento de proveedores (financiamiento espontáneo) | 7,85 | 5,20 |
| ± Otros créditos y deudas operativas | 0,53 | 0,00 |
| ± Inversiones financieras y participaciones | −1,34 | 0,00 |
| − Inversión en bienes de uso | −0,83 | −0,28 |
| ± Préstamos | −1,27 | −0,11 |
| ± Patrimonio y diferencia de conversión | 0,59 | −0,57 |
| **= Variación de caja** | **2,92** | **0,02** |

**Lectura:**
- En EJ26 DESAB ganó 0,3 M y la caja subió 2,9 M porque los proveedores financiaron 7,9 M.
- En EJ27 el base gana 0,2 M y la caja queda igual. El aumento de proveedores (5,2 M) y la amortización (0,6 M) cubren el mayor capital en cuentas por cobrar (2,2 M) y en bienes de cambio (4,2 M); la deuda de fin de ejercicio baja 0,6 M.
- La diferencia de conversión (los saldos en pesos pierden dólares cuando sube el tipo de cambio) está en la historia. En la proyección base es cero, porque se proyecta sin devaluación; la devaluación es un escenario de la Fase 7.

## 5. Caja diaria hasta cada banco

**Método aprobado el 23/11:** forma diaria de la caja multiescala, total del motor, reparto por concepto y pases internos.

1. **Caja y bancos se separa en dos partes:**
   - **disponible:** bancos, caja, cajas de seguridad, fondos a rendir, comitentes y FCI; son las mismas cuentas de la caja multiescala;
   - **otros valores:** cartera de cheques de terceros, certificados y remesas de granos. Se proyectan con el mismo mes del año anterior × crecimiento de la venta.
2. **Forma diaria:** los flujos por concepto de la caja multiescala, con su calendario real (día de sueldos, vencimientos de impuestos, cronograma de deuda, cobros por negocio, proveedores, Corteva). Después de junio de 2027 se usa lo real del mismo mes de 2026.
3. **Total:** la diferencia de cada mes entre el disponible del motor y la multiescala se reparte entre los días hábiles como «financiamiento y ajuste del motor».
4. **Banco por banco:** cada concepto se reparte entre las cuentas según su parte en ese tipo de movimiento en el mayor de 12 meses. La contrapartida del asiento dice el tipo: clientes → cobros, proveedores → pagos, deudas laborales → sueldos, fiscales → impuestos, préstamos → deuda. Las cuentas con menos del 1 % de un concepto no reciben reparto.
5. **Pases internos:** si una cuenta queda negativa, se cubre desde las de más saldo, como hace tesorería.

**Resultado:**
- 260 días hábiles y 66 cuentas con saldo, sin ningún saldo negativo.
- 1.259 pases internos (mediana 308 USD; 23,6 M USD en el año, sobre todo desde Banco Provincia 6600-1690 y Nación Granos).
- La caja total cierra contra el balance al centavo.
- **Por qué el disponible termina siempre en 2,95 M:** el motor toma o cancela deuda hasta la caja mínima de tesorería. Antes la caja mínima se aplicaba al total, que incluye la cartera de cheques (2,6 a 4,9 M USD), y el disponible quedaba negativo; eso se corrigió.
- **Ejemplo al 31/03/2027** (M USD):

  | Concepto | Saldo |
  |---|---:|
  | Caja total | 7,60 |
  | Cartera, certificados y remesas | 4,65 |
  | Disponible | 2,95 |
  | Provincia 6600-1690 | 0,44 |
  | Santander Venado | 0,40 |
  | Francés Venado | 0,37 |
  | Nación Villegas | 0,32 |
  | Galicia USD | 0,32 |

### 5.1 Motor contra caja multiescala, concepto por concepto (24/11)

*Las cifras del motor en esta sección son anteriores a las correcciones; las corregidas están en la 5.2.*

`caja_conceptos.py` pasa el motor a método directo (renglones del resultado + variaciones del balance) y lo pone al lado de la multiescala y del **mismo período del año anterior medido con el mismo método sobre el mayor**. Salida: `datos/fase5/caja_por_concepto.csv`.

**De 9,6 a 5,4 M USD.** Dos partes de la diferencia original no eran diferencia:

| Parte | M USD |
|---|---:|
| Diferencia informada el 23/11 | 9,56 |
| Noviembre: la multiescala usaba una proyección vieja del 1 al 21/11; ahora toma lo real hasta el último día real (corregido en `caja_bancos.py`) | −1,39 |
| Capital de la deuda: la multiescala paga 2,83 M de cuotas según el cronograma y no renueva; el motor trata la deuda como un saldo que toma o cancela. Se compara antes del capital en los dos | −2,83 |
| **Diferencia comparable (antes del capital de la deuda)** | **5,34** |

**Tres miradas, noviembre 2026 a junio 2027** (M USD; el año anterior es nov-25 a jun-26):

| | Motor | Multiescala | Real del año anterior |
|---|---:|---:|---:|
| Operativo (cobros − proveedores − impuestos − estructura − intereses) | 3,83 | −2,46 | 4,64 |
| Inversiones | −0,74 | 0,18 | −2,32 |
| **Antes del capital de la deuda** | **3,09** | **−2,28** | **2,33** |
| Capital de la deuda | −1,25 | −2,83 | −0,27 |
| Variación del disponible | 1,82 | −5,10 | 2,07 |

**Por mes, antes del capital de la deuda** (M USD):

| Mes | Motor | Multiescala | Diferencia | Real del año anterior |
|---|---:|---:|---:|---:|
| nov-26 | −1,71 | 1,15 | −2,86 | −0,70 |
| dic-26 | −1,66 | −0,89 | −0,77 | 0,81 |
| ene-27 | 1,09 | −0,07 | 1,16 | −1,08 |
| feb-27 | 2,11 | 0,64 | 1,47 | 0,79 |
| mar-27 | −6,03 | −0,41 | −5,62 | −0,17 |
| abr-27 | 6,11 | −1,33 | 7,44 | 0,14 |
| may-27 | 3,33 | −0,11 | 3,44 | 2,15 |
| jun-27 | −0,15 | −1,26 | 1,11 | 0,39 |
| **Total** | **3,09** | **−2,28** | **5,37** | **2,33** |

**Lectura:**
- **Los renglones brutos no se comparan.** El motor cobra 81 M y paga 65 M; la multiescala cobra 33 y paga 28. El motor cuenta los canjes y los cheques endosados, que cancelan una cuenta por cobrar contra una por pagar sin pasar por el banco; la multiescala sólo ve el banco. Además la multiescala lleva el IVA dentro de cobros y pagos, y el motor no. Lo firme es el neto operativo.
- **El motor reproduce el año anterior; la multiescala queda 4,6 M abajo.** Antes del capital de la deuda: motor 3,1, real del año pasado 2,3, multiescala −2,3.
- **Noviembre (−2,9).** La multiescala ya tiene lo real hasta el 21/11. El motor, en su primer mes, salta de los saldos reales de octubre a los días estacionales aprendidos: cuentas por cobrar +6,7 M, bienes de cambio +6,5 M y proveedores +10,7 M en un mes. Corrección propuesta: converger a los días estacionales en 3 meses, desde los días reales de partida.
- **Marzo–abril (−5,6 y +7,4; neto +1,8): calendario del motor.** En marzo paga 13,4 M a proveedores (el saldo baja 3,6 M) y en abril libera 5,5 M de cuentas por cobrar. El año pasado, real, marzo–abril dio −0,03. El neto de los dos meses es lo que cuenta.
- **Mayo–junio (+4,6): la cosecha.** La multiescala cobra 10,9 M en el banco en mayo–junio contra 12,4 M reales del año pasado, y paga 10,0 M a proveedores contra 9,0 M. Es una proyección prudente de la cosecha, no un error.
- **Error del motor en junio: −3,5 M que no son caja.** DESAB asienta en junio la reexpresión de los gastos del año (los gastos de comercialización de junio de 2026 fueron 2,84 M, contra 0,5 M en un mes común). Lo real compensa ese asiento contra el patrimonio. El motor copia el gasto de junio del año anterior, no copia la compensación, y lo trata como pago. Corregido en la 5.2.
- **Mayo: inversiones −3,3 M copiadas del año anterior.** En mayo de 2026 las inversiones financieras subieron 3,26 M. El motor lo repite por estacionalidad; la multiescala no planea ninguna inversión. Es una decisión de tesorería, no una relación: conviene sacarla del base.

**Qué guía usar:**
- Próximos 3 meses: la multiescala, que parte de documentos abiertos y ya tiene lo real del mes.
- De marzo en adelante: el motor, una vez corregidos el empalme de noviembre y la reexpresión de junio. La multiescala no ve cosecha nueva más allá de los documentos que ya existen.

### 5.2 Tres correcciones del motor (24/11)

1. **Reexpresión del cierre fuera del resultado en USD** (`estados_hist.REEXPRESION_SQL`). Cada 30/6 DESAB reexpresa todas las cuentas de resultado del año en un solo asiento: unas 1.500 líneas, sólo cuentas 4 y 5, neto cero, contrapartida en el RECPAM. Hay uno por año de 2019 a 2026; en 2024 viene dentro del asiento de cierre, que ya se excluía. En pesos corrige la inflación; medido en USD del día no tiene contenido. Inflaba las ventas, el costo y los gastos de junio: los gastos de comercialización de junio de 2026 bajan de 2,84 a 1,90 M. El resto del pico de junio es real: previsión de incobrables (0,37 M), honorarios devengados (0,31 M) y aguinaldo. El resultado total de cada ejercicio no cambia.
2. **Empalme del primer trimestre.** El saldo real de partida ya no salta en el primer mes a los días estacionales: el desvío se va en 3 meses. A octubre de 2026 el inventario estaba en la mitad de sus días habituales (f0 = 0,50), los proveedores en 0,83 y las cuentas por cobrar en 0,96.
3. **Inversiones financieras fijas en el base.** Son decisiones de tesorería, no una relación con la operación; la Fase 7 las mueve como escenario. El año pasado las cuentas comitentes en pesos (Wetpampean −2,30 M y Facimex −0,23 M a abril de 2026) funcionaron como financiamiento de corto plazo, y en mayo se compraron 3,26 M. El motor copiaba los dos movimientos.

**Después de las correcciones** (noviembre 2026 a junio 2027, M USD):

| | Motor antes | Motor corregido | Multiescala | Real del año anterior |
|---|---:|---:|---:|---:|
| Operativo | 3,83 | 2,41 | −2,46 | 4,44 |
| Inversiones | −0,74 | −0,08 | 0,18 | −2,12 |
| **Antes del capital de la deuda** | **3,09** | **2,33** | **−2,28** | **2,32** |

- El motor corregido da lo mismo que el año pasado. La diferencia comparable con la multiescala baja de 5,4 a 4,6 M.
- Noviembre no cambió (−2,63 M de operativo): el empalme suavizó el salto del inventario y el de proveedores, que se compensaban entre sí. La diferencia de noviembre viene de las cuentas por cobrar: el motor las sube 5,5 M en el mes y en noviembre de 2025 subieron 3,6 M. Lo real del mes completo lo va a confirmar.
- Resultado EJ27: de −1,6 a +0,2 M. Pico de deuda: de 14,4 a 19,0 M en marzo, sobre todo porque el financiamiento de las comitentes ya no se copia y pasa a deuda.

### 5.3 Recalibración con el costo económico (29/11)

**Lo que se encontró.** Cuenta por cuenta, el mayor de EJ26 coincide con la capa económica de la plataforma: ventas de insumos 96,1 contra 96,3 M; costo de insumos 86,2 contra 86,4; granos 44,2/43,8 contra 44,1/43,8; estructura 17,2 contra 17,2. La diferencia de 6 M de EBIT que vimos en la Fase 6 no era tenencia: **5,63 M de costo de granos estaban asentados en «otros resultados financieros»**. Son las cuentas 5.1.02.02, que `cierre/rubros.py` mapea ahí: compras de commodities en consignación (2,41 M), fletes (1,57 M), secadas, rebajas, comisiones, sueldos y gastos de commodities. Esto cierra el pendiente de los «−0,22 USD de financieros por dólar de granos».

**Qué cambió en el motor:**
1. **Costo de granos completo** (`estados_hist.COSTO_GRANOS_EN_FINANCIEROS`). Las cuentas 5.1.02.02 van a costo de ventas en el motor. El costo sobre ventas pasa de 0,887 a 0,940, y el margen proyectado ahora escala con la venta de granos y no con la deuda. El módulo de cierre no se tocó, porque es su mapeo RT 54.
2. **Tasa financiera medida.** La tasa aprendida (0,75 % mensual sobre deuda + proveedores) sólo era alta porque incluía esos costos de granos; sin ellos daba cero. Ahora es el costo efectivo medido de la deuda bancaria, 6,53 % anual (cartera real de préstamos EJ26), y se aplica sólo sobre la deuda bancaria. El interés de los proveedores ya está en el precio de compra: cobrarlo aparte lo contaba dos veces.
3. **Recargos a clientes.** Se guardan aparte (`recargos_proyectados.parquet`), para sumarlos al EBIT operativo como hace la medición oficial.

**Control:** el EBIT del motor sobre EJ26 queda en 1,88 M, contra 1,52 M de la capa económica. La diferencia es impuesto (0,25) y participaciones (0,14), que la capa económica clasifica distinto. Los tres estados siguen cerrando al centavo y la caja por banco queda sin saldos negativos (1.238 pases).

**Cifras nuevas del EJ27 base** (medida del mayor reclasificado):

| | 24/11 | 29/11 |
|---|---:|---:|
| Costo / ventas | 0,887 | 0,940 |
| Ganancia bruta EJ27 | 17,8 M | 12,4 M |
| Resultados financieros EJ27 | −0,3 M | +1,8 M (recargos 2,6 M en nov–jun, intereses −0,45 M) |
| Resultado del ejercicio | +0,2 M | −0,04 M |
| Pico de deuda (marzo de 2027) | 19,0 M | 16,8 M |
| Deuda a junio de 2027 | 5,8 M | 3,9 M |

El resultado casi no cambia, porque el costo de granos ya estaba en el resultado, sólo que dentro de financieros. Lo que cambia es dónde está y qué lo mueve: el EBIT baja y los financieros suben. La deuda pico baja 2,2 M porque se deja de cobrar interés sobre los proveedores.

## 6. Archivos y corrida

- **Corrida:** `python -m motor_proyeccion.fase5` (unos 2 minutos). Usa el pronóstico precalculado de la Fase 4.
- **Salidas en `datos/fase5/`:**
  - `er_mensual.parquet`, `esp_mensual.parquet` (historia desde jul-2010 y proyección, con la columna `tipo` real o proyectado);
  - `puente.parquet`, `caja_diaria.parquet`, `pases_internos.parquet`, `caja_motor_vs_multiescala.csv`, `caja_por_concepto.csv`;
  - `relaciones.json`, `pruebas.json`.
- **Agregación temporal:** trimestre y año salen de sumar meses (resultados y flujo); el patrimonio se toma a fin de período. La caja diaria se agrega a semana y mes desde la tabla diaria.

## 7. Lo que queda abierto

| Punto | Estado |
|---|---|
| Motor contra multiescala | Abierta y corregida el 24/11: quedan 4,6 M comparables, que son la cosecha prudente de la multiescala y el calendario de marzo–abril del motor. Noviembre sigue 3,6 M abajo de lo real: el motor sube las cuentas por cobrar 5,5 M en el mes contra 3,6 M en noviembre de 2025 |
| Resultados financieros de granos | Resuelto el 29/11: eran 5,63 M de costo de granos (cuentas 5.1.02.02) que `cierre/rubros.py` mapea a financieros. El motor los lleva a costo. Falta decidir si se corrige el mapeo de los estados RT 54 |
| Ganancia bruta del mayor contra el balance | El mayor da más ganancia bruta que el balance (EJ26: 27,2 contra 26,0 MM ARS), porque el inventario final lo fija la Dirección. El resultado antes de impuestos coincide; la proyección usa el mayor |
| Combustibles | Siguen abiertas las preguntas de la Fase 4 (salto de 2026, cobro de la sucursal 54, costo mayor que la compra) |
| Partidas de calendario | Sueldos, impuestos y cuotas quedan dentro del perfil diario aprendido; para fechas exactas (día 5 hábil, vencimientos de AFIP) hay que conectar el calendario de la caja causal |

## 8. Decisiones que necesitan tu aprobación

1. **Base de medición en USD:**
   - patrimonio = pesos del mayor ÷ dólar del último día del mes;
   - resultados = pesos de cada asiento ÷ dólar de ese día;
   - la diferencia de conversión va como renglón propio del puente.
2. **Caja mínima sobre el disponible** con el valor de tesorería (2,95 M USD), no sobre la caja total.
3. **Tres correcciones del motor (hechas el 24/11, sección 5.2):** reexpresión de cierre fuera del resultado en USD, empalme del primer trimestre e inversiones financieras fijas en el base. ¿Las aprobás?
4. **EJ27 base con +0,2 M USD de resultado y pico de deuda de 19,0 M:** sale de las relaciones de los últimos 12 meses (más cuenta y orden, menos otros resultados por ventas). ¿Lo dejamos como base o lo revisás con la Dirección?
5. **Pasar a la Fase 6:** indicadores de valor en vivo sobre estos estados real, presupuestado y proyectado.
