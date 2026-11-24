# Motor de proyección integrada · Fase 6: indicadores de valor

*24/11/2026 · Equipo JPR · cifras en USD; EJ = julio a junio; datos reales hasta octubre de 2026*

## 1. Conclusión

- **Sin palancas, el EJ27 destruye 2,8 M USD de valor; el presupuesto v5 promete +2,9 M.** La brecha es de 5,7 M de EVA y sale casi toda de noviembre a junio. En esos meses el presupuesto gana 7,4 M de EBIT y el motor, sin las palancas del plan, −0,2 M.
- **El ROIC proyectado del EJ27 es 0,5 %, contra un WACC de 5,0 %.** En EJ26 fue 4,9 %. La rotación mejora un poco (2,27 → 2,37). El margen NOPAT se va a cero (2,1 % → 0,2 %).
- **El motor reproduce la medición oficial.** De EJ20 a EJ26, el ROIC difiere en 0,1 a 1,4 pp y el EVA en 0,04 a 0,21 M. EJ26: NOPAT 3,01 contra 3,04 M; EVA −0,06 contra −0,10 M.
- **Hallazgo que cambia la Fase 5.** El motor aprendió su margen del mayor, y el EBIT del mayor no es económico. En EJ26 da 7,5 M contra 2,5 M del EBIT económico (costo de reposición). Medido con el mismo criterio que lo real y el presupuesto, el EBIT proyectado de noviembre a junio baja 5,4 M.

## 2. Decisiones de medición (24/11, aprobadas)

| Tema | Decisión | Por qué |
|---|---|---|
| ROIC y EVA | **La medición oficial de la plataforma:** capital bruto K = deudores + bienes de cambio + bienes de uso + un mes de estructura; los proveedores son fuente. NOPAT = (EBIT + interés implícito de los proveedores con costo) × (1 − 35 %). WACC = costo efectivo de todas las fuentes. | Es la que usan la Dirección, el mellizo y el presupuesto. La del pedido (capital neto de proveedores × WACC de mercado de 13,97 %) va como referencia, en la última fila del tablero. |
| EBIT real | **El económico de la plataforma** (capa BI, `ebit_operativo`): margen a costo de reposición, tenencia, servicios y bonificaciones, menos estructura. | Es el mismo criterio del presupuesto y de la medición oficial. |
| Presupuestado | **Versión 5**, la presentada a la Dirección el 3/11. | — |

**Ajuste del motor a EBIT económico** (va en `calibracion_proyectado` de `indicadores.json`):
- *Fórmula:* EBIT económico proyectado = EBIT del motor − g × ventas.
- *Cálculo de g:* g = (EBIT del mayor − EBIT económico) ÷ ventas de EJ26 = (7,51 − 2,52) ÷ 144,1 = **3,47 % de las ventas**.
- *Por qué:* en USD, el mayor deja el costo en pesos históricos ÷ dólar del día. Cuando el peso se deprecia, el costo queda bajo y el margen alto; la contrapartida cae en resultados financieros. El base no tiene devaluación, así que esa ganancia no se repite. Además, la estructura del mayor es 4,1 M menor que la de la plataforma.
- *Inestable:* g fue de 4,2 % (EJ26) a 25,4 % (EJ24), según la inflación del año. Se usa la de EJ26, el ejercicio cerrado más parecido a un año sin devaluación.
- *Pendiente:* la corrección de fondo es recalibrar en la Fase 5 el costo sobre ventas del motor con el costo kardex. Hoy el ajuste vive sólo en los indicadores.

**La cifra oficial de EJ26 cambió hoy.** `rentabilidad/roic_descompuesto.json` se regeneró a las 10:05, fuera de esta sesión. El EVA oficial de EJ26 pasó de −1,44 M (la cifra que te di en la pregunta) a −0,10 M, y el ROIC de 2,7 % a 4,8 %. El motor lee el archivo vigente.

## 3. Tablero del ejercicio

Flujos del ejercicio; capital y activo como promedio de los 13 cierres. El proyectado EJ27 suma lo real de julio a octubre y el motor de noviembre a junio.

| Indicador | Real EJ26 | Presupuesto EJ27 (v5) | Proyectado EJ27 | Proy. − ppto. |
|---|---:|---:|---:|---:|
| Ventas (M) | 140,4 | 145,9 | 150,6 | +4,7 |
| EBIT (M) | 2,52 | 6,58 | −1,68 | −8,26 |
| NOPAT (M) | 3,01 | 5,51 | 0,35 | −5,17 |
| Capital empleado K (M) | 61,9 | 53,1 | 63,4 | +10,3 |
| Margen NOPAT | 2,1 % | 3,8 % | 0,2 % | −3,5 pp |
| Rotación (veces) | 2,27 | 2,75 | 2,37 | −0,37 |
| **ROIC abierto** | **4,9 %** | **10,4 %** | **0,5 %** | **−9,8 pp** |
| WACC | 5,0 % | 5,0 % | 5,0 % | — |
| **EVA (M)** | **−0,06** | **+2,87** | **−2,80** | **−5,68** |
| EVA Margin | −0,0 % | 2,0 % | −1,9 % | −3,8 pp |
| EVA Momentum | +0,3 % | — | −2,0 % | — |
| ROE | 19,3 % | 32,3 % | −30,3 % | — |
| DuPont: RN/EBT · EBT/EBIT · EBIT/ventas | 0,87 · 1,13 · 1,8 % | 0,61 · 1,14 · 4,5 % | 1,20 · 1,72 · −1,1 % | — |
| DuPont: ventas/activo · activo/PN | 2,05 · 5,34 | 2,35 · 4,38 | 2,08 · 6,31 | — |
| GAO · GAF · GAT | 4,4 · 0,88 · 3,9 | 2,1 · 0,88 · 1,9 | n/s (EBIT negativo) | — |
| Días de inventario · cobro · proveedores | 53 · 82 · 165 | 45 · 65 · 137 | 71 · 83 · 185 | +26 · +17 · +48 |
| Ciclo de conversión (días) | −31 | −27 | −31 | −4 |
| Margen de contribución | 7,9 % | 9,6 % | 3,8 % | −5,8 pp |
| Equilibrio económico · financiero · caja (M/año) | 109 · 104 · 117 | 78 · 68 · 99 | 194 · 226 · 248 | — |
| Venta que cubre las obligaciones del mes (M) | 9,8 | 8,2 | 20,7 | — |
| Z″ de Altman (sin X5) | 5,14 | 6,53 | 4,65 | −1,88 |
| *Referencia del pedido: EVA con capital neto y WACC de 13,97 % (M)* | *+0,08* | *+3,22* | *−2,56* | *−5,79* |

**Cómo leerlo:**
- **El EVA proyectado es la suma de dos tramos.**
  - *Julio a octubre:* lo real ya restó. El EBIT económico fue −1,5 M, contra −0,8 M del presupuesto en los mismos meses (el presupuesto tiene lo real hasta septiembre, medido con otro corte del kardex).
  - *Noviembre a junio:* el motor da −0,2 M de EBIT; el presupuesto, +7,4 M. La v5 lleva margen kardex +2,4 pp, fijos −15 %, variables −10 % y las palancas A, B y C. El motor proyecta el negocio como viene, sin esas decisiones. La diferencia es lo que el plan tiene que conseguir.
- **El capital del presupuesto es 10 M menor.** Supone 45 días de inventario y 65 de cobro; el motor, los de los últimos 3 años (71 y 83).
- **Los puntos de equilibrio se disparan** porque el margen de contribución proyectado cae a 3,8 %. Con un margen tan chico cualquier cambio de costo fijo los mueve mucho: hay que leerlos junto con el margen.
- **Z″ de 4,65** baja de zona segura (B+ en EJ26) hacia la gris, pero no entra en distress. Está en el mismo nivel que EJ22–EJ23 (4,6–4,7).

## 4. Qué se calcula y dónde

- **Módulo:** `motor_proyeccion/indicadores.py`. Una sola función (`calcular`) recibe las tres fuentes llevadas a los mismos campos, así que la diferencia entre real, presupuesto y proyección es de negocio, no de fórmula.
- **Por mes:** cada indicador se calcula al cierre de cada mes, con flujos de 12 meses móviles y balances promedio de 13 cierres.
  - Lo real arranca en jul-2011.
  - El proyectado llega a oct-2027.
  - El presupuesto da sólo el cierre del ejercicio, porque tiene 12 meses.
- **Salidas en `datos/fase6/`:**
  - `indicadores_real.parquet`, `indicadores_proyectado.parquet` e `indicadores_presupuesto_v5.parquet`;
  - `tablero_ejercicio.csv` (real anterior, presupuesto, proyectado y variaciones);
  - `indicadores.json`, con la fórmula de cada indicador (el texto del tooltip), las tasas por ejercicio, la calibración y el control contra la medición oficial.
- **Fuentes:**
  - real: capa BI `metricas_mensuales.csv`, con amortización e inversión del mayor;
  - proyectado: Fase 5 más el ajuste de la sección 2;
  - presupuesto: `motor.calcular` de la plataforma;
  - tasas: `rentabilidad/roic_descompuesto.json` (oficial, por ejercicio) y `valuacion/datos/valor_solvencia.json` (mercado).
- **Corrida:** `python -m motor_proyeccion.indicadores [--version 5]`, unos 40 segundos.
- **«En vivo»:** la API y los tooltips en la pantalla son de la Fase 8. Los escenarios que recalculan los indicadores al tocar un supuesto son de la Fase 7. La función ya recibe cualquier conjunto de estados, así que un escenario sólo tiene que volver a llamarla.

## 5. Límites

- **Capital promedio:** la oficial promedia los saldos sin junio; el motor, los 13 cierres. En EJ26, K da 61,9 contra 63,2 M.
- **Parte variable de la estructura:** en lo real y en el motor es β = 0,50 (elasticidad estimada). El presupuesto usa sus renglones de gasto variable. GAO y puntos de equilibrio dependen de esa división.
- **Dos medidas «económicas» del real en la plataforma.** La v5 trae su propio real de julio a septiembre (kardex del presupuesto: EBIT −1,19 M). La capa BI da +1,55 M para los mismos meses. Conviene unificarlas.
- **Ajuste g:** es un solo número de un año. Mientras no se recalibre la Fase 5 con el costo kardex, conviene leer el proyectado con una banda: con g entre 2 % y 5 %, el EVA del EJ27 va de −1,9 a −3,8 M y el resultado neto, de −2,0 a −5,0 M.

## 6. Decisiones que necesitan tu aprobación

1. **Recalibrar la Fase 5 con el costo kardex** (costo sobre ventas y estructura de la capa BI), para que los estados proyectados queden en la misma medida que los indicadores y no haga falta el ajuste g. Cambia el resultado del EJ27 del motor: hoy da +0,2 M en la medida del mayor y −3,5 M en la económica (con el ajuste g).
2. **Unificar el real económico** del presupuesto y de la capa BI.
3. **Pasar a la Fase 7:** presupuesto contra real contra proyectado con precio, cantidad y mezcla; escenarios editables con trazado de impacto; y palancas con tornado.
