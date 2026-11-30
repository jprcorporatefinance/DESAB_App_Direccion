# Motor de proyección integrada · Fase 6: indicadores de valor

*24/11/2026, actualizado el 29/11 con el motor recalibrado · Equipo JPR · cifras en USD; EJ = julio a junio; datos reales hasta octubre de 2026*

## 1. Conclusión

- **Sin palancas, el EJ27 destruye 1,7 M USD de valor; el presupuesto v5 promete +2,5 M.** La brecha es de 4,2 M de EVA y sale de noviembre a junio. En esos meses el motor ve el negocio como viene y el presupuesto incluye las palancas del plan.
- **El ROIC proyectado del EJ27 es 2,9 %, contra un WACC de 5,6 %.** En EJ26 fue 4,9 %. El margen NOPAT baja de 2,1 % a 1,2 % y la rotación mejora un poco (2,27 → 2,40).
- **El signo no depende de la tasa.** Con el costo del capital entre 4,85 % y 8,20 % (la banda de la tabla única de parámetros), el EVA proyectado va de −1,2 a −3,3 M y el del presupuesto, de +2,9 a +1,2 M.
- **El motor reproduce la medición oficial.**
  - EJ20 a EJ26: la diferencia es de 0,1 a 1,4 pp de ROIC y de 0,04 a 0,21 M de EVA.
  - EJ26: NOPAT 3,01 contra 3,04 M y EVA −0,48 contra −0,53 M, con el WACC unificado de 5,65 %.
- **Ya no hay ajuste aparte.** El 24/11 el EBIT proyectado necesitaba un ajuste g de 3,47 % de las ventas. El 29/11 se encontró la causa y se corrigió en la Fase 5: 5,63 M de costo de granos estaban asentados en resultados financieros. Ver la sección 5.3 de `FASE5_tres_estados.md`.

## 2. Decisiones de medición (24/11, aprobadas)

| Tema | Decisión | Por qué |
|---|---|---|
| ROIC y EVA | **La medición oficial de la plataforma.**<br>· K = deudores + bienes de cambio + bienes de uso + un mes de estructura; los proveedores son fuente.<br>· NOPAT = (EBIT + interés implícito de los proveedores con costo) × (1 − 35 %).<br>· WACC = costo efectivo de todas las fuentes, de la tabla única `parametros_capital.py` (EJ26: 5,65 %). | Es la que usan la Dirección, el mellizo y el presupuesto. La del pedido (capital neto de proveedores × WACC de mercado) va como referencia, en la última fila del tablero. |
| EBIT real | **El económico de la plataforma** (capa BI, `ebit_operativo`). | Es el mismo criterio del presupuesto y de la medición oficial. |
| EBIT proyectado | EBIT del motor recalibrado + recargos cobrados a clientes. | Es el equivalente del `ebit_operativo`. En el base no hay devaluación, así que la tenencia y la remedición valen cero. |
| Presupuestado | **Versión 5**, la presentada a la Dirección el 3/11. | — |

## 3. Tablero del ejercicio

Flujos del ejercicio; capital y activo como promedio de los 13 cierres. El proyectado EJ27 suma lo real de julio a octubre y el motor de noviembre a junio.

| Indicador | Real EJ26 | Presupuesto EJ27 (v5) | Proyectado EJ27 | Proy. − ppto. |
|---|---:|---:|---:|---:|
| Ventas (M) | 140,4 | 145,9 | 150,6 | +4,7 |
| EBIT (M) | 2,52 | 6,58 | 0,59 | −5,99 |
| NOPAT (M) | 3,01 | 5,51 | 1,82 | −3,69 |
| Capital empleado K (M) | 61,9 | 53,1 | 62,8 | +9,7 |
| Margen NOPAT | 2,1 % | 3,8 % | 1,2 % | −2,6 pp |
| Rotación (veces) | 2,27 | 2,75 | 2,40 | −0,35 |
| **ROIC abierto** | **4,9 %** | **10,4 %** | **2,9 %** | **−7,5 pp** |
| WACC | 5,6 % | 5,6 % | 5,6 % | — |
| **EVA (M)** | **−0,48** | **+2,51** | **−1,72** | **−4,24** |
| EVA Margin | −0,3 % | 1,7 % | −1,1 % | −2,9 pp |
| EVA Momentum | +0,2 % | — | −0,9 % | — |
| ROE | 19,3 % | 32,3 % | −1,9 % | — |
| DuPont: RN/EBT · EBT/EBIT · EBIT/ventas | 0,87 · 1,13 · 1,8 % | 0,61 · 1,14 · 4,5 % | −0,63 · 0,59 · 0,4 % | — |
| DuPont: ventas/activo · activo/PN | 2,05 · 5,34 | 2,35 · 4,38 | 2,10 · 6,25 | — |
| GAO · GAF · GAT | 4,4 · 0,88 · 3,9 | 2,1 · 0,88 · 1,9 | 13,7 · 1,70 · 23,2 | — |
| Días de inventario · cobro · proveedores | 53 · 82 · 165 | 45 · 65 · 137 | 62 · 83 · 185 | +17 · +17 · +48 |
| Ciclo de conversión (días) | −31 | −27 | −40 | −13 |
| Margen de contribución | 7,9 % | 9,6 % | 5,3 % | −4,3 pp |
| Equilibrio económico · financiero · caja (M/año) | 109 · 104 · 117 | 78 · 68 · 99 | 140 · 144 · 160 | — |
| Venta que cubre las obligaciones del mes (M) | 9,8 | 8,2 | 13,3 | — |
| Z″ de Altman (sin X5) | 5,14 | 6,53 | 4,88 | −1,65 |
| *Referencia del pedido: EVA con capital neto y WACC de mercado (M)* | *+0,06* | *+3,21* | *−1,01* | *−4,23* |

**Cómo leerlo:**
- **La brecha con el presupuesto es lo que el plan tiene que conseguir.** La v5 lleva margen kardex +2,4 pp, fijos −15 %, variables −10 % y las palancas A, B y C (inventario, cobro y pronto pago a Corteva). El motor proyecta el negocio sin esas decisiones.
- **El capital del presupuesto es 10 M menor.** Supone 45 días de inventario y 65 de cobro; el motor, los de los últimos 3 años (62 y 83).
- **GAO de 13,7:** con un EBIT de 0,6 M, cada 1 % de venta mueve el EBIT 13,7 %. El negocio está cerca de su punto de equilibrio, que es lo mismo que dice el equilibrio económico de 140 M contra 151 M de venta.
- **Z″ de 4,88** baja hacia la zona gris, pero no entra en distress. Está en el mismo nivel que EJ22–EJ23 (4,6–4,7).

## 4. Qué se calcula y dónde

- **Módulo:** `motor_proyeccion/indicadores.py`. Una sola función (`calcular`) recibe las tres fuentes llevadas a los mismos campos, así que la diferencia entre real, presupuesto y proyección es de negocio, no de fórmula.
- **Por mes:** cada indicador se calcula al cierre de cada mes, con flujos de 12 meses móviles y balances promedio de 13 cierres.
  - Lo real arranca en jul-2011.
  - El proyectado llega a oct-2027.
  - El presupuesto da sólo el cierre del ejercicio, porque tiene 12 meses.
- **Salidas en `datos/fase6/`:**
  - `indicadores_real.parquet`, `indicadores_proyectado.parquet` e `indicadores_presupuesto_v5.parquet`;
  - `tablero_ejercicio.csv`;
  - `indicadores.json`, con la fórmula de cada indicador (el texto del tooltip), las tasas por ejercicio y el control contra la medición oficial.
- **Fuentes:**
  - real: capa BI `metricas_mensuales.csv`;
  - proyectado: Fase 5;
  - presupuesto: `motor.calcular` de la plataforma;
  - tasas: `rentabilidad/roic_descompuesto.json` (oficial) y `valuacion/datos/valor_solvencia.json` (mercado).
- **Corrida:** `python -m motor_proyeccion.indicadores [--version 5]`, unos 40 segundos, después de `python -m motor_proyeccion.fase5`.
- **«En vivo»:** la API y los tooltips en pantalla son de la Fase 8; los escenarios, de la Fase 7. La función ya recibe cualquier conjunto de estados.

## 5. Límites

- **Capital promedio:** la oficial promedia sin junio; el motor, los 13 cierres. En EJ26, K da 61,9 contra 63,2 M.
- **Parte variable de la estructura:** en lo real y en el motor es β = 0,50; el presupuesto usa su gasto variable. GAO y puntos de equilibrio dependen de esa división.
- **Dos medidas del real económico en la plataforma.** Para julio a septiembre, la v5 trae su propio real con un EBIT de −1,19 M y la capa BI uno de +1,55 M. Conviene unificarlas.
- **Recargos a clientes:** el motor los proyecta con la parte de la venta de insumos que los trae (2,6 M en noviembre a junio). La medición de lo repetible los cuenta como renta de la macro cuando son intereses en pesos. Si se los saca, el EVA proyectado baja hasta −3,4 M.

## 6. Decisiones que necesitan tu aprobación

1. **Mapeo de los estados RT 54:** `cierre/rubros.py` lleva las cuentas 5.1.02.02 (costo de commodities) a resultados financieros. ¿Se corrige ahí también? Cambia la exposición del costo y de los financieros en los estados contables, no el resultado.
2. **Unificar el real económico** del presupuesto y de la capa BI.
3. **Pasar a la Fase 7:** presupuesto contra real contra proyectado, con precio, cantidad y mezcla; escenarios editables con trazado de impacto; y palancas con tornado.
