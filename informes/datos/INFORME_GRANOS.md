# Granos: posiciones, cobertura y rentabilidad

**Para:** el Directorio de DESAB.
**Período:** ejercicios EJ13 a EJ26 (de julio a junio), más EJ27 desde julio hasta octubre de 2026.
**Fuente:** todas las cifras salen de la réplica del sistema de gestión. Se leyó en modo de sólo consulta. Cada número tiene su script y su consulta SQL en la carpeta `granos/` (ver el índice al final).

## 1. Conclusiones

1. **Las posiciones con precio están calzadas. Joaquín tiene razón.** En cada cosecha cerrada, de la 15/16 a la 24/25, las compras con precio a productores y las ventas con precio a exportadores terminan casi iguales.
   - **Desvío:** 2,1 % del volumen en soja, maíz y trigo, ponderado por toneladas.
   - **Calce en el tiempo:** las fijaciones de compra y de venta se compensan dentro de la semana.
2. **La rentabilidad de granos es prácticamente nula. Los informes también tienen razón.**
   - **Peso en la venta:** granos fue el 30 % de las ventas en EJ13–26, con 466 M USD.
   - **Resultado:** dejó apenas **+0,48 M USD en 14 años**, contando su propio personal, los fletes y los servicios. Son **1,5 USD por tonelada** vendida con precio (1,6 millones de t en EJ16–26).
3. **Las dos cosas son ciertas a la vez, y por el mismo motivo: DESAB opera granos en consignación.**
   - **Cómo se liquida:** de EJ17 a EJ26, el 100 % de las liquidaciones primarias (LPG) son de tipo 2, consignación. En EJ15 eran todas de compraventa (tipo 1), EJ16 fue mixto, y EJ27 vuelve a tener 11,8 mil t de compraventa.
   - **Cómo se contabiliza:** la venta va como «Ventas commodities … en consignación» y el costo es lo que se le liquida al productor.
   - **Qué gana DESAB:** la comisión y los servicios, no el diferencial de precio. El precio lo pone el productor cuando fija, y DESAB vende ese mismo día al exportador.
   - **Consecuencia:** casi no hay riesgo de precio, pero tampoco margen. El 30 % de la venta es en realidad volumen que pasa sin quedarse.
4. **DESAB no cubre con futuros, y hoy no lo necesita para lo que hace.**
   - **Lo que hubo:** coberturas chicas con Allaria entre febrero de 2022 y junio de 2023, con un resultado neto de unos −76 mil USD; un NDF en mayo de 2025 (−8 mil USD); un asiento en Rofex en 2016 (2 mil USD).
   - **Hoy:** no hay posición en el mercado.
   - **Dónde está el riesgo:** el riesgo de precio del canje lo absorbe el productor, porque el canje se pacta en dólares. A DESAB le queda riesgo de crédito.
5. **Guardar grano cubierto con futuros no habría superado el costo del capital en ningún año.** Se probaron 49 casos reales entre 2020 y 2026 (soja, maíz y trigo, de 2 a 6 meses de guarda), con las curvas de A3. Ninguno dio positivo después de financiar al WACC del año, pagar almacenaje y pagar los costos del futuro. El promedio fue −21,7 USD/t.
6. **Hay que cambiar la pregunta.** No alcanza con preguntar si granos gana más que el costo del capital: granos usa muy poco capital propio. Lo que hay que preguntar es cuánto cobra DESAB por el servicio y por el canje. La plata se pierde en tres lugares:
   - una comisión baja;
   - servicios que se recuperan al costo;
   - el recargo financiero que no se cobra en las ventas a cosecha y canje: 7,9 M en EJ24–26, unos 2,6 M por año (medición previa en `cosecha_canje.json`).

## 2. Lo que dijo Joaquín, contra los números

| Lo que dijo | Veredicto | Evidencia |
|---|---|---|
| «Todos los negocios a precio están calzados en nuestra posición» | **Cierto** | Cierre por cosecha: soja −0,0 % a −6 %, maíz −4 % a +1 %, trigo −5 % a +6 % (`g05_cierre_cosecha.csv`). Las fijaciones de compra (C) y de venta (V) se compensan en una ventana de 7 días; la diferencia media es de 200 a 560 t en soja (`g08_calce_fijaciones.csv`) |
| «Lo que puede quedar abierto son los negocios a fijar» | **Cierto, y sin riesgo de precio para DESAB** | En consignación, el precio a fijar lo pone el productor. Las fijaciones de venta y de compra van al mismo precio, con una diferencia de −3 a +3 USD/t la mayoría de los años |
| «Hoy no tomamos posición en ROFEX» | **Cierto** | Las únicas coberturas registradas son las de Allaria de 2022–23, el NDF de 2025 y el asiento de Rofex de 2016 (`g11_evidencia.json`). No hay futuros ni opciones abiertos |
| «Hicimos 136.000 t y fue el año récord de ganancias» | **El volumen es cierto; el récord de ganancia no lo es** | En EJ26 hubo 136.248 t liquidadas en LPG, pero el resultado contable de granos fue de +0,35 M. Fue más alto en EJ16 (+2,43 M) y en EJ23 (+0,58 M). EJ27 lleva +1,57 M en cuatro meses, pero puede ser un desfase entre la venta y la liquidación al productor (a confirmar) |
| «Logré que la contabilidad sea igual a la gestión» | **Coherente** | Compras y ventas con precio cierran por cosecha con un desvío del 2 %. Las cuentas propias de granos en el balance (110301001002/3, 210101001003/4) están casi quietas desde 2012: el circuito pasa por las cuentas corrientes generales |
| Vicentín: «aceptamos la propuesta para recuperar» | **Riesgo vigente, no medido** | Hay 21 contratos abiertos con Vicentín, de abril de 2026, a fijar: 6.949 t de soja 25/26. Desde julio de 2025 se le entregaron 5.303 t (`g11_evidencia.json`). Hay que confirmar el cobro: es una contraparte reestructurada |

## 3. Rentabilidad por ejercicio (`g09_granos_por_ej.csv`)

| Ejercicio | Ventas de granos (M USD) | % de la venta total | Resultado (M USD) | t vendidas con precio | USD/t | WACC | EVA, capital de 5 a 15 días de venta |
|---|---|---|---|---|---|---|---|
| EJ16 | 26,2 | 29 % | +2,43 | 101.538 | 23,9 | 15,2 % | +2,4 / +2,3 |
| EJ17 | 28,9 | 34 % | −0,85 | 82.793 | −10,2 | 13,8 % | −0,9 / −1,0 |
| EJ18 | 27,5 | 30 % | −0,23 | 116.785 | −2,0 | 13,4 % | −0,3 / −0,4 |
| EJ19 | 27,1 | 29 % | +0,21 | 169.386 | 1,2 | 18,2 % | +0,1 / 0,0 |
| EJ20 | 43,5 | 34 % | +0,10 | 201.582 | 0,5 | 35,6 % | −0,1 / −0,5 |
| EJ21 | 34,4 | 29 % | −0,23 | 174.074 | −1,3 | 26,0 % | −0,4 / −0,6 |
| EJ22 | 51,0 | 33 % | +0,15 | 161.398 | 0,9 | 28,5 % | −0,1 / −0,5 |
| EJ23 | 37,0 | 28 % | +0,58 | 100.711 | 5,8 | 36,8 % | +0,4 / 0,0 |
| EJ24 | 35,3 | 29 % | −0,10 | 137.239 | −0,7 | 31,6 % | −0,2 / −0,6 |
| EJ25 | 40,5 | 32 % | −0,04 | 181.485 | −0,2 | 20,3 % | −0,1 / −0,4 |
| EJ26 | 40,8 | 29 % | +0,35 | 177.480 | 2,0 | 17,1 % | +0,3 / +0,1 |

- **Cómo se arma el resultado:** ventas (4102) − costo y compra (5102 01/02/03) + servicios cobrados (410202) − egresos propios (510202004-7: fletes, secadas, paritarias, sueldos y TIC de commodities) − bonificaciones otorgadas en granos.
- **ESTIMACIÓN del capital:** las cuentas patrimoniales de granos no sirven para medirlo. Se supuso un capital propio de 5 a 15 días de venta, que es el cobro al exportador. Con cualquier valor razonable, el EVA queda entre −0,6 y +0,4 M por año.

## 4. Posición y cobertura

- **Medida bruta (`g07_exposicion_ej.csv`):** la posición calculada con la fecha de liquidación del certificado da siempre vendido, de 8 a 50 mil t. Es un desfase de registro: DESAB vende al exportador cuando el productor fija y liquida el certificado días o semanas después. No se toma como riesgo real. La medida buena son las fijaciones con fecha de precio de los dos lados (`g08_calce_fijaciones.csv`).
- **Exposiciones que sí existen:**
  - **Crédito sobre el canje:** cobros en granos de 25 a 33 M por año, el 27 % de lo cobrado. Si el grano cae, el productor tiene que entregar más kilos.
  - **Concentración en exportadores:** el caso es Vicentín.
  - **Pesos:** cuentas de granos en pesos y ventas en pesos con precio sin entregar (ver el módulo de granos de la plataforma).

## 5. Backtest con hechos

### A. Guardar grano con el futuro vendido (`g10_carry.csv`)

- **Método:** se compra el disponible 20 días antes del vencimiento de la posición de cosecha y se vende el futuro diferido, con los ajustes reales de A3 de 2020 a 2026.
- **Costos descontados:** financiación al WACC del ejercicio, almacenaje de 1 USD/t por mes, comisión de 0,2 % por punta y garantía del 8 % financiada.
- **Resultado:** 0 casos positivos de 49. El carry anualizado fue de 2 % a 38 % y el WACC de 17 % a 37 %. El mejor caso fue soja de mayo a julio de 2026: −2,4 USD/t.
- **Regla que confirma:** a la cosecha se vende. Sólo conviene guardar si el carry supera WACC × días/365 + almacenaje.

### B. Canje en kilos fijos (`g10_canje_kilos.csv`)

- **Qué pregunta:** qué habría pasado si el canje se pactara en quintales, como propone el instructivo, en lugar de en dólares.
- **Método:** cada mes, lo cobrado en granos se trata como kilos comprometidos 232 días antes, que es el plazo medio del canje en EJ24–26.
- **Sin cobertura:** el resultado va de +14 % a −28 % de lo cobrado según el año, con un desvío mensual de 21 %. En EJ16–26 suma −2,8 M.
- **Con el futuro vendido al pactar (desde 2021, cuando hay datos de A3):** el desvío mensual baja a 8 %, una reducción de 60 %. En nivel suma −5,4 M en EJ21–26, contra −2,3 M sin cobertura en el mismo período. La diferencia es casi toda EJ24–25: la pizarra en pesos convertida al oficial se separó del futuro por el «dólar blend» de exportación (dic-2023 a abr-2025). Es riesgo de base cambiaria, no de precio.
- **Lectura:**
  - **Hoy:** el canje en dólares le pasa el riesgo de precio al productor; DESAB no lo necesita cubrir.
  - **Si se pasa a quintales** para competir mejor: es obligatorio vender el futuro al firmar, y aun así queda un riesgo de base de unos 8 % mensual que hay que cobrar en el precio.

## 6. Cómo debería administrarse

**Política de posición**
- **Límites:** posición con precio neta por cereal de 1.000 t para soja y maíz y 500 t para trigo, fuera de coberturas. Todo lo que pase el límite se cubre en A3 en el día.
- **Responsables:** decide la Mesa de granos (Joaquín) y controla Finanzas.
- **Reporte diario:** posición con precio, a fijar, canje esperado, pesos y contrapartes (límite por exportador).
- **Ya construido:** el módulo de granos de la plataforma (`/api/granos/posiciones`) arma la exposición y la propuesta de contratos de 100 t con su costo. Falta cargar las coberturas reales y la garantía.

**Instrumentos**
- **Futuros de A3:** para el canje que se pacte en quintales, para los forwards con precio a productores que no se calcen en el día con un exportador, y para la diferencia de calidad o de plaza.
- **Puts comprados:** sólo si DESAB vende al productor un «precio mínimo». Es un producto comercial, y la prima tiene que ir en el precio.
- **Collar:** para canjes grandes con productores que pidan techo y piso.
- **Guarda:** ninguna sin el futuro vendido y sin carry mayor que el WACC.

**Para que granos gane más que su costo (estimaciones a validar)**
1. **Comisión de consignación.** Hoy es 0,46 M en cuentas (unos 3,4 USD/t sobre 136 mil t de LPG en EJ26). Llevarla a 1 % del valor (unos 3,3 USD/t más) sobre 136 a 180 mil t suma **0,4 a 0,6 M por año**.
2. **Servicios con margen.** Hoy se recuperan al costo: fletes 1,57 contra 1,56 M, más secada y paritarias. Un margen de 10 % suma **0,2 a 0,3 M por año**.
3. **Recargo del canje y de la cosecha.** Hoy se deja de cobrar unos **2,6 M por año** (medición de EJ24–26). Es la palanca más grande, y la comparten la Mesa y la fuerza comercial.
4. **Originación con futuros en vez de calzar contra el exportador.** Ofrecer al productor el futuro menos la base y un margen, cubrir en A3 y vender el físico al mejor exportador en la entrega. A 2–4 USD/t sobre 50 a 100 mil t serían **0,1 a 0,4 M por año** (ESTIMACIÓN: no hay datos históricos de las ofertas de los exportadores para probarlo).
5. **Contrapartes.** Poner un límite por exportador y una garantía para Vicentín.
6. **Medición.** Informar granos neto: comisión y servicios como ingreso, no 40 M de «venta». Si no, la venta total y todos los márgenes en % quedan distorsionados.

**Con 1 + 2 + 3:** unos 3 a 3,5 M por año.
- **El negocio de granos (1 y 2):** 0,6 a 0,9 M que puede ganar por sí solo.
- **El canje (3):** lo que se deja de cobrar en el lado de insumos.

## 7. Supuestos y lo que no se pudo validar

- **Fecha de precio de las compras:** se usa la liquidación del certificado. Las fijaciones C se ubican por el documento AVT, mediante `cporte.IdTrans_Compra`. 44,5 mil t de fijaciones C quedaron sin cereal.
- **Precios spot:** pizarra de Rosario (`pizarra_cereal`, puerto 3) en pesos dividida por el dólar oficial del día, tomado de las facturas en dólares. La pizarra no tiene datos entre julio de 2017 y agosto de 2021; desde 2020 se usa el futuro más cercano de A3. Los años 2018–2019 no tienen precio, así que quedan afuera de los backtests.
- **A3:** la API pública devuelve datos desde enero de 2020.
- **Parámetros fijados por supuesto:**
  - **Canje:** mezcla de cereales 55/35/10 y plazo de 232 días para todos los años.
  - **Costos del futuro:** comisión de 0,2 % y garantía de 8 %.
  - **Almacenaje:** 1 USD/t por mes.
- **Liquidaciones:** el resultado de EJ27 (+1,57 M en cuatro meses) puede reflejar ventas registradas antes de la liquidación al productor.
- **Pendiente de confirmar:**
  - el estado de cobro de Vicentín;
  - si hay forwards con productores con precio registrados fuera de `contratos` (`contratos` sólo tiene ventas CVT);
  - el detalle de las coberturas de Allaria de 2022–23.

## 8. Operaciones que respaldan cada hallazgo (para el drill-down)

- **Calce por cosecha:** `g05_eventos_precio.csv`. Tiene el `id` de cada evento: contrato CVT (`contratos.IdTransaccion`), hijo de fijación y aplicación de certificado o compra directa (`cereal_aplica_parcial.IdAplicabilidad`).
- **Fijaciones C y V:** `g08_fijaciones.csv`. Campos `id` = `cereal_fijaciones.IdFijacion`, `base` y `fij` = contratos y documentos AVT.
- **Resultado contable:** `g01_contable_detalle.csv`, por cuenta y mes. Para bajar a los asientos se usa el explorador de la plataforma (cuentas 4102*, 5102*).
- **Coberturas registradas:**
  - Rofex 2016: asiento Id 625494.
  - Allaria 2022–23: asientos Id 1298661, 1317425, 1328340, 1342434, 1447695, 1449492, 1450230 y otros.
  - NDF 2025: asiento Id 1701508.
- **Vicentín:** contratos 130293980 a 130293989 y otros; la lista completa de 21 está en `g11_evidencia.json`.
- **Canje en kilos y carry:** `g10_canje_kilos.csv` (por mes y cereal) y `g10_carry.csv` (por caso).

## Índice de archivos

| Archivo | Qué hace |
|---|---|
| `g01_contable.py` / `.sql` | Resultado contable por cuenta y ejercicio |
| `g02_capital.py` / `.sql` | Saldos patrimoniales de granos (casi inmóviles; no se usan) |
| `g03_a3.py` | Baja los futuros de A3 a `a3_futuros.csv` y los une con el caché de la plataforma en `a3_futuros_todo.csv` |
| `g04_eventos.py` / `.sql` | Contratos, fijaciones, compras y pizarra |
| `g05_posicion.py` | Cierre por cosecha |
| `g06_tc_diario.py` | Dólar diario |
| `g07_exposicion.py` | Posición bruta diaria |
| `g08_fijaciones.py` | Calce de fijaciones |
| `g09_volumen_resultado.py` | Tabla por ejercicio |
| `g10_backtest.py` | Carry y canje en kilos |
| `g11_evidencia.json` | Identificadores de las operaciones citadas |
| `g12_resumen.py` → `resumen.json` | Series para los gráficos |
