# Motor de proyección integrada · Nota metodológica

JPR Consulting · DESAB S.A. · 30/11/2026 · documento de referencia

Esta nota explica cada modelo, cada relación y cada fórmula del motor. Dice de dónde sale cada concepto y en qué archivo está.

**Reglas de la nota:**
- Sólo dice lo que hacen el código y los informes de fase.
- Cada cifra lleva fecha y fuente.
- Moneda: USD salvo aclaración. EJ = ejercicio de julio a junio (EJ27 = jul-2026 a jun-2027).
- Datos reales hasta oct-2026 en todas las corridas citadas.

**Formato de cada concepto:**
- **Fórmula:** tal como está en el código.
- **Base y período:** con qué datos y qué ventana se estima.
- **Lectura:** qué significa en el negocio, en una o dos oraciones.
- **Fuente:** el archivo que lo calcula.

---

## 1. Vista general

```
┌────────────────────────────────────────────────┐
│ MySQL «gestion» de Clarion (sólo lectura)       │
└───────────────────────┬────────────────────────┘
                        │ extraer.py · monedas.py · pruebas.py
                        ▼
┌────────────────────────────────────────────────┐
│ 1. DATOS · DuckDB local, grano = operación      │
│    ventas, compras, cobros, pagos, asientos,    │
│    granos, stock · tipo de cambio diario · USD  │
└───────────────────────┬────────────────────────┘
                        │ series.py
                        ▼
┌────────────────────────────────────────────────┐
│ 2. MODELOS (Fase 4)                             │
│  venta: 65 nodos → escalones 0…4 → regla de     │
│  adopción → LightGBM + MinT → Monte Carlo       │
│  cobros · mora · pagos · compras                │
│  familias y clientes anclados a la jerarquía    │
└───────────────────────┬────────────────────────┘
                        │ fase5.py · estados_proy.py
                        ▼
┌────────────────────────────────────────────────┐
│ 3. TRES ESTADOS (Fase 5)                        │
│  resultados (mes) ⇄ situación patrimonial (mes) │
│        ⇄ caja (mes, y día por banco)            │
│  deuda = variable de cierre · iteración         │
└───────────────────────┬────────────────────────┘
                        │ indicadores.py · parametros_capital.py
                        ▼
┌────────────────────────────────────────────────┐
│ 4. INDICADORES (Fase 6)                         │
│  NOPAT, K, ROIC, WACC, EVA, DuPont, ciclo,      │
│  equilibrio, Z″ · real, presupuesto, proyectado │
└───────────────────────┬────────────────────────┘
                        │ escenarios.py
                        ▼
┌────────────────────────────────────────────────┐
│ 5. ESCENARIOS (Fase 7)                          │
│  lista de cambios → se vuelve a propagar todo   │
│  trazado de impacto · tornado · PVM             │
└────────────────────────────────────────────────┘
```

**Cómo se lee:** cada caja usa sólo lo que sale de la anterior. Un escenario no pisa la base: cambia entradas y vuelve a correr las cajas 3 y 4 (`escenarios.simular`).

---

## 2. Capa de datos (Fase 3)

### 2.1 Grano

- **Fórmula:** una fila por renglón de operación. No hay agregados guardados.
- **Base y período:** DuckDB local `datos/motor.duckdb` (318 MB). Ventas, compras, cobros, pagos y libro banco desde jul-2009. Asientos desde mar-2010. Los modelos usan EJ11 (jul-2010) en adelante.
- **Tamaño (FASE3, 23/11/2026):** 9 millones de renglones. Ventas 1.334.208 · compras 404.984 · cobros 304.423 · pagos 318.227 · libro banco 309.679 · asientos 6.302.851 · granos por corredor 123.766 · liquidaciones secundarias 3.391 · compras de granos 53.681 · kardex 1.464.592.
- **Lectura:** se guarda cada operación para poder abrir cualquier cifra hasta el comprobante y para recalcular cualquier agregado.
- **Fuente:** `extraer.py` (extracción incremental; re-baja los últimos 3 meses porque Clarion corrige con fecha pasada), `FASE3_capa_de_datos.md`.

### 2.2 Moneda: USD al tipo de cambio del día

- **Tipo de cambio diario:** mediana de las cotizaciones que usó el propio ERP ese día. Si un día no tiene dato, toma el último disponible. 5.332 de 6.355 días tienen dato (FASE3).
- **Ventas:** factura en dólares = cantidad × precio en USD. Factura en pesos = cantidad × precio en pesos ÷ cotización de la factura (si falta, la del día).
- **Cobros, pagos y compras:** importe en USD del ERP; si falta o es cero, pesos ÷ tipo de cambio del día.
- **Granos:** pesos asentados en la cuenta 4102 de la transacción, repartidos entre renglones según el documento, ÷ cotización.
- **Pesos constantes (control):** pesos ÷ índice de precios del mes. **Dólares constantes:** USD × 1,025^años.
- **Lectura:** el dólar es la moneda de entrenamiento y de proyección. Los pesos constantes sólo son control, porque el INDEC de 2007–2015 subestima la inflación.
- **Fuente:** `monedas.py` (vistas `v_ventas`, `v_cobros`, `v_pagos`, `v_compras`, `v_granos_venta`, `v_granos_compra`).

### 2.3 Medición en USD de los estados (Fase 5)

- **Saldos patrimoniales:** saldo en pesos del mayor ÷ dólar del último día del mes.
- **Resultados:** pesos de cada asiento ÷ dólar del día del asiento (unión «as-of» con `tc_diario`).
- **Diferencia de conversión:** variación del patrimonio neto en USD − resultado en USD. Va como renglón propio del puente.
- **Se excluyen:** los asientos de apertura y cierre, y el asiento de reexpresión del 30/6 (más de 300 líneas, sólo cuentas 4 y 5).
- **Lectura:** el «dólar histórico» del mayor arrastra devaluaciones desde 2009 y el `debe_usd` subvalúa los resultados; por eso se recalcula todo desde los pesos.
- **Fuente:** `estados_hist.py` (`movimientos`, `tc_fin_de_mes`, `REEXPRESION_SQL`).

### 2.4 Hallazgos del ERP que cambian la medición

| Hallazgo | Medido | Cómo lo trata el motor | Fuente |
|---|---|---|---|
| La posición de cada banco sale de la contabilidad, no del libro banco | Contra la contabilidad cuadra el 66 % de los meses-cuenta; Galicia 303-0, Provincia y Nación no cuadran con ninguna regla (FASE3) | Saldos de caja desde las cuentas 1.1.01 del mayor | FASE3 §1, §3 |
| En facturas en pesos, el precio en USD a veces trae pesos | Abr-26 sumaba 3.662 M «USD» (FASE3) | USD = pesos ÷ cotización de la factura | `monedas.py` |
| La venta de granos entra por tres vías | EJ26: 44,4 M USD contables; unos 27 M por corredores, unos 14 M por liquidaciones secundarias, el resto por facturas (FASE3) | `v_granos_venta` junta corredores y LSG; la factura común ya está en `v_ventas` | FASE3 §1 |
| La compra al productor tiene liquidación parcial (P) y final (F) con los mismos kilos | EJ26: P 135 mil t / 32,1 M; F 138 mil t / −1,3 M (FASE4) | USD del asiento 5102; toneladas sólo de P y T | FASE4 §2 |
| En las NC de venta la cantidad es negativa y el importe positivo | (FASE1) | Ya restan en `v_ventas` | FASE1 §3 |
| Cobros sin importe en USD desde EJ22 | 5,8 % en EJ22 a 32,3 % en EJ27 (FASE3) | Pesos ÷ tipo de cambio del día | FASE3 §6 |
| En las compras lo aplicado está en la moneda de la factura | (FASE4, 23/11) | Se mide la fracción cancelada y se valoriza al USD de la factura | `pagos.py` |
| Las NC de compra traen importe positivo y cantidad negativa | (FASE4) | `v_compras.usd_firmado` resta NC y LC | `monedas.py` |
| Combustibles (sucursal 54) no tiene aplicaciones de cobro | EJ25: 3.211 facturas, 12,2 M USD, ninguna aplicada (FASE4) | Fuera de la curva de cobro | `cobros.py` |
| La amortización acumulada y el aumento de bienes de uso traen la reexpresión | 12 meses a oct-2026: 1,49 M contra 0,87 M de gasto (FASE5) | Amortización desde las cuentas de gasto; inversión desde facturas | `estados_proy.py` |
| 5,63 M de costo de granos están en «otros resultados financieros» | Cuentas 5.1.02.02, EJ26 (FASE5 §5.3, 29/11) | El motor los pasa a costo de ventas | `estados_hist.COSTO_GRANOS_EN_FINANCIEROS` |
| Asientos partidos entre dos meses | 51 asientos de a pares, neto $ 19,68; 88 meses no cierran por hasta 41.627 USD (feb-2026); el acumulado vuelve a cero | Se informa; la proyección cierra exacto | `pruebas.py`, `datos/fase5/pruebas.json` |

### 2.5 Pruebas de integridad

Las siete pasan (FASE3, 23/11/2026): partida doble, activo = pasivo + PN en el acumulado, caja contra bancos (31 cuentas, 174 cuenta-ejercicios), jerarquía de ventas, ventas contra la capa de métricas, granos contra la contabilidad (98 % a 100 % en EJ19–EJ26) y transferencias del kardex. Fuente: `pruebas.py`.

---

## 3. Predicción (Fase 4)

### 3.1 Qué se proyecta: la jerarquía de ventas

- **Fórmula:** Y = W · S′. W = venta mensual de las celdas de abajo (plaza × rubro). S = matriz de agregación: cada nodo es suma de celdas.
- **Nodos:** Total, 7 rubros, 13 plazas, 44 celdas plaza × rubro = 65 nodos.
- **Regla de agrupado:** una celda con menos de 250.000 USD en los últimos 12 meses se suma a «Otras plazas | rubro».
- **Base y período:** `v_ventas` + `v_granos_venta`, jul-2010 a oct-2026 (196 meses). Granos es una «plaza» propia (negocio).
- **Lectura:** se modela abajo, donde se decide (plaza y rubro). Los totales salen de sumar.
- **Fuente:** `series.py` (`panel`).

### 3.2 Validación: orígenes móviles

- **Fórmula:** 5 orígenes, cada uno 6 meses después del anterior; 12 meses de prueba cada uno. Orígenes = fin − 12 − 6·(4 − k), k = 0…4.
- **Base y período:** orígenes oct-23, abr-24, oct-24, abr-25 y oct-25. El último termina en oct-26.
- **Lectura:** cada modelo se prueba como si se hubiera usado en el pasado, sin ver el futuro.
- **Fuente:** `escalones.origenes`, `escalones.validar`.

### 3.3 Métricas

| Métrica | Fórmula | Lectura |
|---|---|---|
| Escala de cada serie | e = media de \|y(t) − y(t−12)\| en los últimos 60 meses de entrenamiento | Error del ingenuo estacional dentro de la muestra |
| MASE | media de \|y − p50\| ÷ e, ponderada por la venta absoluta de los últimos 12 meses de cada serie | < 1 = mejor que el ingenuo |
| WAPE | Σ \|y − p50\| ÷ Σ \|y\| | Error en % de la venta |
| Cobertura p10–p90 | parte de los meses reales dentro de [p10, p90] | Lo correcto es 80 % |
| Pinball escalada | media de los 9 deciles de max(τ·(y − qτ), (τ − 1)·(y − qτ)), ÷ e | Aproxima el CRPS |
| Error del total de 12 meses | Σ p50 ÷ Σ real − 1, sólo en el nodo Total | Error del año |

Fuente: `escalones.metricas`, `escalones.tabla_metricas`.

### 3.4 Modelos candidatos

Todos devuelven los nueve deciles (p10 … p90) de cada nodo y mes. Los deciles se ordenan para que no se crucen.

**Escalón 0 · ingenuo estacional**
- **Fórmula:** q_τ(t + h) = y(mismo mes del último año) + cuantil τ de las diferencias y(t) − y(t − 12) de los últimos 48 meses.
- **Lectura:** el año que viene es igual al último, con la dispersión histórica. Es el piso a superar.
- **Fuente:** `escalones.ingenuo`.

**Escalón 1 · ETS amortiguado**
- **Fórmula:** error aditivo, tendencia aditiva amortiguada, estacionalidad aditiva de 12 meses (statsmodels `ETSModel`). Cuantiles de 400 simulaciones. Series con menos de 36 meses o que no convergen quedan con el ingenuo.
- **Lectura:** nivel, tendencia que se apaga y estacionalidad propia de cada serie.
- **Fuente:** `escalones.ets`.

**Escalón 2 · LightGBM global**
- **Fórmula:** un modelo para todas las series, pronóstico directo a h = 1…12. Una fila por (serie, ancla t, horizonte h), desde t = 24.
  - nivel = media de \|y\| de los 12 meses hasta t + 1; nivel previo = la de los 12 meses anteriores + 1.
  - variables: h, mes objetivo, y(t+h−12)/nivel, y(t+h−24)/nivel, y(t)/nivel, media de 3 meses/nivel, nivel/nivel previo, log(nivel), nivel de jerarquía, rubro, plaza.
  - objetivo: y(t+h)/nivel. Rezagos relativos acotados a [−5, 5]; crecimiento a [0, 5] (corrección del 23/11 por series que nacen o se apagan).
  - un regresor por decil con pérdida cuantil (500 árboles, tasa 0,04, 31 hojas, mínimo 40 por hoja).
  - pronóstico = predicción × nivel de los últimos 12 meses.
- **Lectura:** aprende de todas las plazas y rubros a la vez qué pesa: el mismo mes del año anterior, la plaza y el rubro.
- **Fuente:** `escalones._tabla`, `escalones.lightgbm`.

**Escalón 3 · red neuronal**
- **Fórmula:** perceptrón multicapa (128 → 64 → 9 salidas, ReLU, dropout 0,1), AdamW con tasa 0,002, 40 épocas, lotes de 1.024, pérdida pinball sobre los 9 deciles. Misma tabla que el escalón 2, con mes y categorías en one-hot.
- **Lectura:** prueba si una red capta algo que el boosting no ve.
- **Fuente:** `escalones.red`.

**Escalón 4 · Chronos-2**
- **Fórmula:** modelo fundacional `amazon/chronos-2` sin entrenamiento propio. Devuelve los 9 deciles. Variante con covariables pasadas (log del tipo de cambio mensual e inflación mensual) y aprendizaje cruzado entre series.
- **Lectura:** un modelo preentrenado en millones de series, usado tal cual.
- **Fuente:** `escalones.chronos2`, `escalones._covariables`.

**Escalón 4 · TimesFM 2.5**
- **Fórmula:** `google/timesfm-2.5-200m-pytorch`, contexto 512, cabeza continua de cuantiles, corrección de cruce de cuantiles. Sin covariables (en PyTorch requieren JAX).
- **Fuente:** `escalones.timesfm25`.

**E · ensamble**
- **Fórmula:** promedio de los deciles de LightGBM, Chronos-2 y TimesFM 2.5; se reordenan.
- **Fuente:** `escalones.ENSAMBLE`, `escalones.validar`.

### 3.5 Regla de adopción

- **Fórmula:** se recorren los escalones en orden; el ensamble compite al final. Un candidato reemplaza al vigente si cumple las tres:
  1. mejora el MASE medio en al menos 2 % (1 − MASE candidato ÷ MASE vigente ≥ 0,02);
  2. no empeora la pinball (pinball candidato ≤ pinball vigente × 1,0001);
  3. gana en al menos 3 de los 5 orígenes.
- **Base y período:** nivel de abajo (plaza × rubro), promedio de los 5 orígenes.
- **Lectura:** un modelo nuevo entra sólo si le gana claramente al vigente, donde se decide. Se mantiene estricta porque la red con datos de mercado (22/11) erró 26–36 % en el total anual (FASE1).
- **Fuente:** `escalones.adopcion`.

### 3.6 Resultados del backtest

Verificado contra `datos/fase4/metricas.csv` (corrida del 23/11/2026, datos hasta oct-2026). Nivel de abajo, promedio de los 5 orígenes:

| Modelo | MASE | WAPE | Cobertura p10–p90 | Pinball | Paso de adopción (`adopcion.json`) |
|---|---:|---:|---:|---:|---|
| 0 Ingenuo estacional | 1,010 | 52,4 % | 78,0 % | 0,422 | piso |
| 1 ETS amortiguado | 0,851 | 44,6 % | 80,4 % | 0,351 | −15,8 % contra el 0, gana 5 de 5: entra |
| 2 LightGBM global | 0,741 | 38,6 % | 77,6 % | 0,294 | −13,0 % contra el 1, gana 5 de 5: **entra** |
| 3 Red neuronal | 0,773 | 40,6 % | 69,3 % | 0,313 | +4,4 %: no |
| 4 Chronos-2 | 0,753 | 38,3 % | 81,1 % | 0,302 | +1,7 %, gana 2: no |
| 4 Chronos-2 con covariables | 0,740 | 37,6 % | 77,5 % | 0,297 | mejora 0,1 %, gana 2: no |
| 4 TimesFM 2.5 | 0,845 | 41,6 % | 83,1 % | 0,341 | +14,0 %: no |
| E Ensamble | 0,738 | 37,5 % | 84,7 % | 0,297 | mejora 0,35 %, gana 4: no (exige 2 %) |
| **2 LightGBM + MinT (adoptado)** | **0,733** | **38,4 %** | **79,7 %** | **0,293** | coherente en todos los niveles |

Nodo Total:

| Modelo | MASE | WAPE | Error medio absoluto del total de 12 meses |
|---|---:|---:|---:|
| Ingenuo estacional | 0,616 | 15,9 % | 3,2 % |
| LightGBM sin reconciliar | 0,504 | 13,0 % | 5,4 % |
| **LightGBM + MinT** | **0,460** | **11,9 %** | **2,9 %** |
| Chronos-2 | 0,438 | 11,3 % | 1,8 % |
| Ensamble | 0,420 | 10,9 % | 2,2 % |

- **Cómo sale el 2,9 %:** es la media del error absoluto de los 5 orígenes (+7,2 %, −5,4 %, −0,05 %, −1,3 %, −0,6 %). `metricas.csv` guarda el error con signo; su media es −0,02 %.
- **Lectura:** en el total, Chronos-2 erra 1,1 puntos menos. Pero un total que no se abre por plaza y rubro no sirve para la caja ni el presupuesto. Chronos-2 queda como control del total.

### 3.7 Reconciliación MinT

- **Fórmula:** ỹ = S · G · ŷ, con G = (S′ W⁻¹ S)⁻¹ S′ W⁻¹ (seudoinversa de W).
  - ŷ = pronósticos base de los 65 nodos.
  - W = covarianza de los errores del ingenuo estacional, y(t) − y(t − 12), de los últimos 60 meses.
  - Contracción de Schäfer y Strimmer hacia la diagonal: R* = (1 − λ)·R fuera de la diagonal, λ = Σ var(r_ij) ÷ Σ r_ij², acotado a [0, 1]. W = R* ⊙ (σ σ′).
- **Base y período:** 60 meses hasta el último cerrado (en el backtest, hasta cada origen). λ = 0,37 (`resumen.json`, 23/11).
- **Lectura:** los nodos que se pronostican mejor pesan más y cada nivel suma exacto al de arriba. Diferencia medida entre el Total y la suma de las 44 celdas: 6 × 10⁻⁸ USD (FASE4).
- **Coherencia temporal:** el modelo es mensual; trimestre, ejercicio y año son sumas de meses de cada trayectoria.
- **Fuente:** `reconciliar.py` (`errores_base`, `W_contraida`, `proyector`). Método de Wickramasuriya, Athanasopoulos y Hyndman (2019).

### 3.8 Incertidumbre: Monte Carlo

- **Fórmula:**
  1. Cópula gaussiana: R = correlación de los puntajes normales de los rangos de los errores entre nodos; ρ = autocorrelación media de orden 1 entre meses.
  2. Z(t) = ρ·Z(t − 1) + √(1 − ρ²)·ε·L′, con L = Cholesky(R). U = Φ(Z).
  3. Cada U pasa por la función de cuantiles del modelo, lineal entre deciles; en las colas se prolonga la pendiente del tramo vecino.
  4. Cada trayectoria se reconcilia con S·G.
  5. Parada: lotes de 10.000 hasta que 1,96 · σ ÷ √n ÷ \|media\| del total de 12 meses < 0,2 % (máximo 100.000).
- **Base y período:** corrida del 23/11/2026: 10.000 iteraciones, semiancho 0,10 %, ρ = 0,14.
- **Resultado:** noviembre 2026 a octubre 2027, p10 147,0 · p50 156,6 · p90 166,5 M USD. EJ27 (4 meses reales + 8 proyectados): p10 146,4 · p50 154,1 · p90 162,1 M USD (`resumen.json`).
- **Lectura:** no se supone una normal; se usa la distribución que da el modelo. La cifra que suma en la app es la **media**; el p50 de cada nodo es su mediana y las medianas no suman.
- **Fuente:** `reconciliar.montecarlo`, `reconciliar.cuantil_inverso`.

### 3.9 Interpretabilidad (SHAP)

- **Fórmula:** contribución de cada variable al p50 del LightGBM (`pred_contrib`) × nivel de la serie = USD por variable, nodo y mes.
- **Lectura:** total de 12 meses (FASE4): promedio del modelo 117,3 M; plaza +27,1; rubro +17,1; mismo mes del año anterior +14,6; de hace dos años +4,2; tamaño de la serie −29,0. Explica el pronóstico base; MinT sube el total de 152,8 a 156,6 M.
- **Fuente:** `fase4._shap` → `shap.parquet`.

### 3.10 Curvas de cobro

- **Fórmula:** curva(segmento, medio, tramo) = USD aplicado a facturas de la cohorte en ese medio y tramo ÷ USD facturado de la cohorte. Sin cancelar = 1 − Σ curva.
  - Aplicación: `cbtes_aplica_val` (qué recibo canceló qué factura y cuándo). USD = fracción cancelada × USD de la factura.
  - Medio: proporción de cada valor del recibo (CH3 cheque, CER/COM canje, DEP/EFE transferencia o efectivo, TAR tarjeta, NC/AJU nota de crédito).
  - Tramos (días desde la factura): mismo día, 1–30, 31–60, 61–90, 91–120, 121–180, 181–270, 271–365, más de 365.
  - Segmento: moneda × tamaño del cliente (A = 80 % de la facturación del ejercicio anterior, B = siguiente 15 %, C = resto, «C (nuevo)» sin historia).
- **Base y período:** cohorte EJ25 (jul-2024 a jun-2025, 16 meses o más de observación): 111,4 M USD, 33.875 facturas. Sin la sucursal 54.
- **Resultado (FASE4):** cheque 27,7 %, canje 24,0 %, transferencia o efectivo 17,3 %, nota de crédito 16,5 %, tarjeta 12,8 %, sin cancelar 1,9 %.
- **Lectura:** el 45 % se cancela en 30 días, pero 12 puntos son notas de crédito, que bajan la venta y no son caja. El canje es el cobro largo: casi la mitad entra entre 181 y 365 días.
- **Fuente:** `cobros.facturas_aplicadas`, `cobros.segmentos`, `cobros.curvas` → `curvas_cobro_ej25.csv`.

### 3.11 Probabilidad de mora

- **Fórmula:** mora = 1 si lo cobrado hasta 30 días después del vencimiento (sin NC ni AJU) < 95 % de la factura. Clasificador LightGBM (400 árboles, tasa 0,03).
  - Variables: mora previa del cliente (sólo facturas ya observadas a esa fecha), facturas previas, plazo, log del importe, mes, moneda, sucursal.
- **Base y período:** entrena con facturas hasta jun-2024 (EJ24); prueba con EJ25.
- **Resultado (`mora.json`):** AUC 0,647 contra 0,553 de la mora histórica del cliente; Brier 0,144 contra 0,172. Mora real EJ25: 18,1 % de las facturas y 29,6 % del USD. Más peso: sucursal 31 %, mora previa 18 %, plazo 16 %.
- **Lectura:** ordena mejor que la historia del cliente, con capacidad moderada. Sobrestima unos 5 puntos en los deciles bajos; se recalibra en cada corrida.
- **TabPFN:** el pedido lo nombraba; **no se usa**. Su licencia exige mostrar «Built with TabPFN» y esa decisión es del cliente (FASE4 §8). El modelo de mora es LightGBM.
- **Fuente:** `cobros.dataset_mora`, `cobros.modelo_mora`.

### 3.12 Curva de pago a proveedores

- **Fórmula:** el mismo método que el cobro: factura de compra ← aplicación de la orden de pago ← medios de la orden. Bonificación = min(resto sin cancelar, NC no aplicadas del período ÷ comprado). Días medios ponderados = Σ días · USD ÷ Σ USD.
- **Base y período:** cohorte EJ25: 115,4 M USD, 11.758 facturas. Los 10 proveedores más grandes del año anterior van por separado; el resto en A, B y C.
- **Resultado (FASE4):** 117 días ponderados (116,7 en `resumen.json`). Cheque de terceros endosado 23,1 %, compensación 19,4 %, transferencia 18,8 %, NC aplicada 13,1 %, bonificación 10,5 %, tarjeta 8,4 %, cheque propio 3,8 %, retenciones 2,9 %.
- **Lectura:** el cheque de terceros endosado es el puente entre cobro y pago: no pasa por el banco. Las bonificaciones de Corteva y BASF son precio de compra diferido, no caja.
- **Fuente:** `pagos.py` → `curvas_pago_ej25.csv`.

### 3.13 Compras de insumos

- **Fórmula:** compras(m) = Σₖ wₖ · costo(m + k), k = −1 … 6, wₖ ≥ 0 por mínimos cuadrados no negativos, por rubro.
  - relación compras/costo = Σ wₖ;
  - anticipación media = Σ k·wₖ ÷ Σ wₖ × 30,4 días;
  - variación de stock = compras − Σ wₖ × costo;
  - costo proyectado = venta proyectada del rubro × (costo ÷ venta de los últimos 12 meses).
- **Base y período:** historia mensual desde jul-2016. Validación: ajuste hasta jun-2025, prueba jul-2025 a abr-2026.
- **Resultado (FASE4):** relación 1,05 / 0,95 / 0,95 / 0,77 / 1,05 y anticipación 26 / 17 / 7 / −8 / 11 días en Fitosanitarios, Fertilizantes, Semillas, Combustibles y Varios.
- **Lectura:** se compra hoy parte del costo de los próximos meses. Combustibles compra el 77 % de su costo, estable; falta confirmar si el costo unitario incluye impuestos.
- **Uso en la Fase 5:** la compra proyectada alimenta la base de los días de proveedores.
- **Fuente:** `compras.py` → `compras_proyeccion.parquet`.

### 3.14 Familias y clientes anclados

- **Fórmula:** dos jerarquías con el mismo protocolo (ingenuo, LightGBM, Chronos-2; regla de adopción; MinT; Monte Carlo). Después, cada mes:
  - factor = objetivo de la jerarquía principal ÷ media de la jerarquía complementaria;
  - familias: Total = Total − Granos; cada rubro = su rubro de la principal;
  - clientes: Total = Total − Granos − Combustibles Rufino;
  - media, p10 y p90 del nodo y de todo lo que cuelga × factor.
- **Base y período:** 69 familias con más de 250 mil USD en 12 meses + «Otras familias»; 40 clientes de mayor venta de insumos en 12 meses + resto (27 % de la venta de insumos).
- **Resultado (FASE4):** familias LightGBM + MinT (MASE 1,000, WAPE 50 %); clientes ensamble + MinT (MASE 0,569). Diferencia contra los totales < 10⁻⁷ USD. Factor de anclaje de familias entre 0,78 y 1,94.
- **Lectura:** familias y clientes suman exacto a rubros y total. El error por familia es alto: sirve para la mezcla, no para comprar un producto.
- **Fuente:** `series.panel_familias`, `series.panel_clientes`, `fase4.complementaria`.

### 3.15 Registro

Cada corrida agrega una línea a `datos/modelos/registro.jsonl`: versión, datos hasta, huella SHA-256 de los datos (16 caracteres), modelo, MASE y cobertura de abajo, iteraciones. Fuente: `fase4.correr`.

---

## 4. Tres estados integrados (Fase 5)

### 4.1 Estructura de los estados

- **Resultados:** Ventas netas (V) + Costo (CV) + Comisiones de cuenta y orden (CYO) = Resultado bruto (RBV). RBV + Otros resultados por ventas (ORV) = Ganancia bruta (GB). GB + Comercialización + Administración + Logística + Participaciones + Financieros + Otros ingresos y egresos = Resultado antes de impuestos (RAI). RAI + Impuesto = Resultado del ejercicio (RN).
- **Patrimonio:** sección → rubro → subrubro → cuenta, con el mapeo de `cierre/rubros.py` (RT 54, cotejado con los EECC firmados). Convención del mayor: activo +, pasivo y PN −.
- **Fuente:** `estados_hist.totalizar_er`, `estados_hist.mapa_cuentas`.

Las relaciones de 4.2 a 4.9 se recalculan en cada corrida (`estados_proy.relaciones`). Los valores citados son de `datos/fase5/relaciones.json`, corrida del 29/11/2026.

### 4.2 Venta de operaciones → renglones del estado de resultados

- **Fórmula del reparto:** parte(o, renglón) = Σ USD asentado en ese renglón por las operaciones del grupo o ÷ venta de operaciones del grupo, con o ∈ {insumos, granos}. Cada operación se cruza con su asiento por `id_trans`.
- **Base y período:** 12 meses hasta oct-2026.
- **Valores (29/11):**

  | Renglón | Insumos | Granos |
  |---|---:|---:|
  | Ventas netas | 62,19 % | 99,73 % |
  | Comisiones de cuenta y orden | 28,89 % | 0 % |
  | Resultados financieros (recargos) | 3,65 % | ≈ 0 % |
  | Logística | 2,83 % | 0 % |
  | Otros resultados por ventas | 0,59 % | −0,02 % |

- **Cómo se usa en `proyectar`:**
  - Ventas netas(m) = insumos(m) × 0,6219 + granos(m) × 0,9973;
  - recargos(m) = insumos(m) × 0,0365, dentro de financieros;
  - CYO(m) = insumos(m) × (CYO de 12 meses ÷ venta de insumos de 12 meses), del estado de resultados;
  - ORV(m) = venta total de operaciones(m) × 2,66 % (ORV de 12 meses ÷ venta de operaciones de 12 meses);
  - la parte de logística no se usa: la logística se proyecta como estructura (4.4).
- **Por qué +1 M de venta da unos +0,73 M de ventas netas en marzo de 2027:** un cambio proporcional en todas las celdas respeta la mezcla del mes. En marzo de 2027 la proyección base tiene 8,37 M de insumos y 3,24 M de granos (`pronostico.parquet`). Ventas netas por dólar = (8,37 × 0,6219 + 3,24 × 0,9973) ÷ 11,61 = 0,727. El resto del dólar de insumos va a comisiones de cuenta y orden y a recargos. Si el millón es sólo de insumos, da +0,62 M; si es sólo de granos, +1,00 M.
- **Lectura:** la venta que factura DESAB no es la venta neta del balance. En EJ26, de 144 M vendidos, 62,5 fueron a venta de insumos, 41,2 a granos, 30,4 a comisiones de cuenta y orden, 4,2 a financieros y 2,5 a logística (FASE5 §2).
- **Fuente:** `estados_proy.reparto_renglones`, `estados_proy.proyectar`.

### 4.3 Costo de ventas

- **Fórmula:** CV(m) = −Ventas netas(m) × c(m). c = −CV de 12 meses ÷ V de 12 meses del mayor. En un escenario, c(m) puede cambiar por mes.
- **Base y período:** 12 meses hasta oct-2026, con las cuentas 5.1.02.02 (costo de granos) dentro del costo. c = 0,9395 (29/11).
- **Lectura:** el margen bruto es 6 centavos por dólar de venta neta, más las comisiones. Antes de la recalibración del 29/11 c era 0,887, porque 5,63 M de costo de granos estaban en financieros.
- **Fuente:** `estados_proy.relaciones` (`costo_sobre_ventas`), `estados_hist.COSTO_GRANOS_EN_FINANCIEROS`.

### 4.4 Gastos de estructura con β

- **Fórmula:** gasto_k(m) = gasto_k(m − 12) × (1 + β · (V_ops(m) ÷ V_ops(m − 12) − 1)) × multiplicador de escenario(m), para comercialización, administración y logística.
  - β = pendiente de la regresión de Δ log(estructura anual) contra Δ log(venta de operaciones anual), acotada a [0; 1,5].
  - Si el mes de hace 12 meses ya es proyectado, se usa el proyectado.
- **Base y período:** ejercicios EJ15 a EJ26. β = 0,4975 (29/11).
- **Participaciones y otros ingresos y egresos:** media de los últimos 12 meses.
- **Lectura:** por cada 10 % más de venta, la estructura sube 5 %. Copia la estacionalidad del mismo mes del año anterior, incluida la amortización.
- **Fuente:** `estados_proy.relaciones` (`beta_estructura`), `estados_proy.proyectar`.

### 4.5 Capital de trabajo por días y empalme

- **Fórmula del saldo:** saldo(m) = signo × d(m) × base de 12 meses(m) ÷ 365.

  | Partida | Base de 12 meses | Días por mes del año (29/11) |
  |---|---|---|
  | Cuentas por cobrar | venta de operaciones | 74 (jul) a 125 (feb) |
  | Bienes de cambio | costo de ventas | 52 (nov) a 82 (sep) |
  | Proveedores | compras de insumos | 192 (ago) a 251 (dic) |

- **Días estacionales:** d_est(mes) = mediana de saldo ÷ base de 12 meses × 365 del mismo mes del año, en los últimos 36 meses.
- **Empalme:**
  - f0 = días reales del mes de partida ÷ días estacionales de ese mes;
  - d(m) = d_est(mes de m) × (1 + (f0 − 1) × peso_k) + Δ días de escenario;
  - peso_k = max(0; 1 − k ÷ 3), k = 1, 2, 3… meses desde la partida: 2/3, 1/3, 0.
- **f0 a oct-2026 (29/11):** cuentas por cobrar 0,96; bienes de cambio 0,56; proveedores 0,83.
- **Partidas estacionales** (créditos impositivos, otras cuentas por cobrar, deudas fiscales, laborales y otras, participaciones, intangibles, no corrientes): saldo(m) = saldo(m − 12) + (saldo real de partida − saldo de 12 meses antes de la partida) × peso_k.
- **Inversiones financieras:** quedan en el saldo de partida (decisión de tesorería, no relación operativa).
- **Capital, ajuste y reservas:** constantes.
- **Lectura:** la campaña estira el cobro a 125 días en febrero. El empalme evita que el primer mes salte del saldo real a los días habituales (el 24/11 ese salto daba +6,5 M de inventario en un mes). Proveedores a más de 190 días incluyen la deuda con productores y los planes Z de Corteva, contra una base que sólo son compras de insumos (FASE5 §3).
- **Fuente:** `estados_proy.relaciones` (`dias`), `estados_proy.proyectar` (`MESES_EMPALME = 3`).

### 4.6 Bienes de uso

- **Fórmula:** BU(m) = BU(m − 1) + inversión × multiplicador − a × BU(m − 1).
  - inversión = promedio de 36 meses de facturas de compra imputadas a 1.2.01 y 1.2.03 (negativos en cero);
  - a = amortización de 12 meses (cuentas de gasto «amortiz…») ÷ 12 ÷ BU promedio de 12 meses.
- **Valores (29/11):** inversión 28.699 USD/mes; a = 1,52 % mensual.
- **Lectura:** la amortización ya está dentro de la estructura copiada del año anterior; se informa aparte sólo para el puente.
- **Fuente:** `estados_proy.relaciones`, `estados_proy.amortizacion_hist`.

### 4.7 Caja mínima y deuda como variable de cierre

- **Fórmula (cada mes, convención del mayor):**
  - resto = suma de todas las partidas del balance salvo caja, préstamos y PN;
  - caja sin tocar la deuda: c0 = −(resto + deuda(m − 1) + PN(m));
  - mínimo = otros valores(m) + caja mínima del disponible;
  - si c0 < mínimo: se toma deuda por (mínimo − c0);
  - si c0 ≥ mínimo y hay deuda: se cancela min(c0 − mínimo, deuda);
  - si no hay deuda: la caja sobrante queda en caja;
  - caja(m) = −(resto + deuda(m) + PN(m)).
- **Otros valores** (cartera de cheques, certificados, remesas, tarjetas): OV(m) = OV(m − 12) × V_ops(m) ÷ V_ops(m − 12).
- **Caja mínima del disponible:** 2,95 M USD, la que configura tesorería para la caja multiescala (`caja_multiescala.json`). Sin ese dato, respaldo: percentil 25 de caja ÷ venta del mes en 36 meses (0,27 × venta del mes, 29/11).
- **Circularidad:** deuda → interés → resultado → PN → caja → deuda. Se itera hasta que la deuda de cada mes cambia menos de 1 USD (máximo 100 vueltas).
- **Resultado (29/11, `pruebas.json`):** 5 iteraciones; último cambio 0,27 USD. Deuda pico 16,75 M en marzo de 2027; 3,85 M en junio de 2027 (`esp_mensual.parquet`).
- **Lectura:** la deuda cierra el balance. El disponible se queda en la caja mínima; si sobra, primero se cancela deuda.
- **Fuente:** `estados_proy.proyectar`, `caja_bancos.otros_valores_proy`, `caja_bancos.caja_minima_tesoreria`.

### 4.8 Intereses e impuesto

- **Intereses:** interés(m) = −kd ÷ 12 × \|deuda(m) de la vuelta anterior + deuda(m − 1)\| ÷ 2. Financieros(m) = recargos(m) + interés(m).
  - kd = costo efectivo medido de la cartera real de préstamos bancarios (tasa 0 de proveedores incluida): 6,53 % anual en EJ26 (`rentabilidad/roic_descompuesto.json`).
  - Sólo sobre deuda bancaria. El interés de los proveedores ya está en el precio de compra: cobrarlo aparte lo contaba dos veces (FASE5 §5.3).
- **Impuesto:** IG(m) = −t × max(RAI(m); 0). t = −IG ÷ RAI de EJ24–EJ26, acotada a [0; 35 %]: 5,9 % (29/11).
- **Lectura:** con la tasa medida, el financiamiento bancario cuesta poco; el resultado financiero proyectado es positivo por los recargos a clientes.
- **Fuente:** `estados_proy.relaciones` (`kd_bancos_anual`, `tasa_impuesto`), `estados_proy.proyectar`.

### 4.9 Puente económico-financiero

- **Fórmula (método indirecto, por mes):**
  - Δ caja = resultado + amortización − Δ cuentas por cobrar − Δ bienes de cambio + Δ proveedores ± Δ otros créditos y deudas ± Δ inversiones y participaciones − (Δ bienes de uso e intangibles + amortización) ± Δ préstamos ± (Δ PN − resultado);
  - cada término es −Δ del saldo con la convención del mayor (un activo que sube resta caja; un pasivo que sube suma);
  - el último término es la diferencia de conversión y otros movimientos de patrimonio;
  - control = suma de partidas − Δ caja.
- **Resultado (29/11):** control máximo de la proyección 0,01 USD (`pruebas.json`).
- **EJ27 completo, base del 29/11 (`puente.parquet`, M USD):** resultado −0,04; amortización +0,63; cuentas por cobrar −2,22; bienes de cambio −2,02; proveedores +5,20; inversiones +0,68; bienes de uso −0,28; préstamos −1,36; patrimonio y conversión −0,57; variación de caja +0,02.
- **Lectura:** «pierdo plata y la caja no baja», porque los proveedores financian 5,2 M.
- **Fuente:** `fase5.puente`.

### 4.10 Caja diaria por banco

- **Fórmula:**
  1. Disponible del motor(m) = caja del balance(m) − otros valores(m).
  2. Forma diaria: flujos por concepto de la caja multiescala (cobros, proveedores, sueldos, impuestos, deuda, inversiones, otros). Mes en curso: real hasta el último día real y proyectado después. Después de jun-2027: lo real del mismo mes del año anterior.
  3. Sólo días hábiles (lunes a viernes). Los flujos de sábado y domingo pasan al hábil siguiente. Los feriados no están modelados.
  4. Ajuste del motor(m) = disponible del motor(m) − disponible de partida − Σ flujos de la multiescala del mes. Se reparte en partes iguales entre los días hábiles, en el concepto «deuda» («financiamiento y ajuste del motor»).
  5. Reparto por cuenta: parte de cada cuenta en los débitos (entradas) o créditos (salidas) de cada concepto en 12 meses del mayor. El concepto sale de la contrapartida principal del asiento: clientes → cobros, proveedores → pagos, deudas laborales → sueldos, fiscales → impuestos, préstamos → deuda. Cuentas con menos del 1 % de un concepto no reciben reparto.
  6. Pases internos: si una cuenta queda negativa, se cubre desde las cuentas con más saldo, de mayor a menor.
  7. Posición inicial: saldo en pesos de cada cuenta 1.1.01 al último día cerrado ÷ dólar de ese día.
- **Resultado (29/11, `pruebas.json`):** control contra el balance 3 × 10⁻⁹ USD; ningún saldo negativo. FASE5 §5.3 informa 1.238 pases internos.
- **Lectura:** el total es el del motor; la forma diaria es la de tesorería. Lo que el motor toma o cancela de deuda aparece como un renglón propio, a la vista.
- **Respaldo:** sin caja multiescala, `caja_diaria.py` reparte con un perfil por orden de día hábil (mediana de 24 meses) y la parte de cada cuenta en débitos y créditos (12 meses).
- **Fuente:** `caja_bancos.py` (método aprobado el 23/11), `caja_diaria.py`.

---

## 5. Indicadores (Fase 6)

### 5.1 Base de cálculo

- **Ventana:** al cierre de cada mes, flujos de 12 meses móviles; balances promedio de 13 cierres.
- **Una sola función:** `indicadores.calcular` recibe real, presupuesto y proyectado con los mismos campos. Una diferencia es de negocio, no de fórmula.
- **Real:** capa BI (`metricas_mensuales.csv`, costo kardex); EBIT = `ebit_operativo`.
- **Proyectado:** real hasta oct-2026 + motor después. EBIT operativo = EBIT del motor + recargos a clientes.
- **Presupuesto:** versión 5 (`motor.calcular` de la plataforma).
- **Fuente:** `indicadores.py`.

### 5.2 Ratio k de ventas

- **Fórmula:** k = venta de la plataforma (capa BI) del último ejercicio cerrado ÷ venta de operaciones del motor del mismo ejercicio. Ventas proyectadas para indicadores = venta de operaciones × k.
- **Valor:** 0,9746 (EJ26; `indicadores.json`, corrida del 30/11/2026).
- **Lectura:** lleva la venta de operaciones del motor a la base de la medición oficial, para que margen y rotación sean comparables con lo real.
- **Fuente:** `indicadores.campos_proyectado`.

### 5.3 Fórmulas

| Indicador | Fórmula | Lectura |
|---|---|---|
| Caja operativa | promedio de 12 meses de la estructura mensual (un mes de estructura) | La caja que el negocio necesita |
| Capital empleado K | promedio de 13 cierres de (cuentas por cobrar + bienes de cambio + bienes de uso + caja operativa) | Capital bruto: los proveedores son fuente, no se restan |
| Interés implícito de proveedores | proveedores promedio × φ × i_p | φ = parte de proveedores con costo; i_p = su tasa |
| NOPAT | (EBIT de 12 meses + interés implícito de proveedores) × (1 − 35 %) | Resultado operativo después de impuestos |
| Margen | NOPAT ÷ ventas | Cuánto queda por dólar vendido |
| Rotación | ventas ÷ K | Cuántas veces vuelve el capital por año |
| ROIC | margen × rotación = NOPAT ÷ K | Rendimiento del capital |
| EVA | NOPAT − WACC × K = (ROIC − WACC) × K | Valor creado o destruido |
| EVA Margin | EVA ÷ ventas | |
| EVA Momentum | (EVA − EVA de 12 meses antes) ÷ ventas de 12 meses antes | |
| ROE y DuPont | RN/EBT × EBT/EBIT × EBIT/ventas × ventas/activo × activo/PN | Activo y PN promedio de 13 cierres |
| Costos fijos | estructura − β × estructura (real y motor β = 0,50; presupuesto: su gasto variable) | |
| Contribución | EBIT + costos fijos | Identidad del punto de equilibrio |
| GAO · GAF · GAT | contribución ÷ EBIT · EBIT ÷ EBT · contribución ÷ EBT | Apalancamiento operativo, financiero y total |
| Días de inventario | bienes de cambio ÷ costo de 12 meses × 365 | |
| Días de cobro | cuentas por cobrar ÷ ventas de 12 meses × 365 | |
| Días de proveedores | proveedores ÷ compras de 12 meses × 365 | |
| Ciclo de conversión | días de inventario + días de cobro − días de proveedores | Negativo = los proveedores financian el ciclo |
| Equilibrio económico | fijos ÷ margen de contribución | Venta con EBIT = 0 |
| Equilibrio financiero | (fijos − financieros) ÷ margen de contribución | Venta con EBT = 0 |
| Equilibrio de caja | (fijos − amortización − financieros + impuesto + inversión) ÷ margen de contribución | Venta que cubre todas las obligaciones |
| Referencia del pedido | EVA = EBIT × (1 − t) − WACC de mercado × CE, CE = CxC + BC − proveedores + BU | Capital neto con tasa de mercado |

### 5.4 Z″ de Altman

- **Fórmula:** Z″ = 3,25 + 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4 (Altman, Hartzell y Peck 1995, sin X5).
  - X1 = (activo − activo no corriente − pasivo) ÷ activo;
  - X2 = PN ÷ activo; X3 = EBIT de 12 meses ÷ activo; X4 = PN ÷ pasivo;
  - activo no corriente: cuentas 1.2 del mayor en los meses reales; bienes de uso + otros no corrientes del último cierre en los proyectados.
- **Zonas:** segura ≥ 5,85; gris 4,35–5,85; crítica < 4,35.
- **Valores (`tablero_ejercicio.csv`, 30/11/2026):** real EJ26 4,90; presupuesto EJ27 6,39; proyectado EJ27 4,74.
- **Fuente:** `altman.py` v1.0 (fórmula única desde el 30/11), llamado desde `indicadores.calcular`.

### 5.5 WACC desde la tabla única

- **Costo del patrimonio (Ke):** Ke = Rf + EMBI + βpaís · βL · (1 − R²) · ERP + prima de tamaño + prima de iliquidez.
- **Beta apalancada:** βL = βu · (1 + (1 − T) · D/E), D/E = deuda bancaria ÷ patrimonio, acotado a [0; 3].
- **Ku:** el mismo Ke con βu (sin deuda).
- **WACC oficial (EVA):** WACC = [PN·Ke + bancos·kd·(1 − T) + proveedores con costo·i_p·(1 − T) + proveedores sin costo·0] ÷ (PN + bancos + proveedores con costo + proveedores sin costo).
- **Parámetros estructurales** (`parametros_capital._FIJO`, copia de la medición del 26/11/2026; se leen de `valuacion/datos/valor_solvencia.json`): βu 0,4648 · R² 0,4774 · βpaís 1,2358 · tamaño 3 pp · iliquidez 2 pp · T 35 %.
- **Parámetros de mercado:** Rf, ERP y EMBI. El EVA de cada ejercicio usa el promedio de ese ejercicio; la vara de hoy, el último dato.
- **Valores EJ26 (`indicadores.json`, 30/11/2026):** WACC 5,65 %; Ke 17,34 %; kd 6,53 %; φ 0,680; i_p 6,31 %.
- **WACC de mercado (sólo referencia del pedido):** Ke 18,09 %, kd 7,55 %, WACC 14,13 % (Rf 4,92 %, ERP 4,41 %, EMBI 6,48 %, D/E 0,43).
- **Lectura:** el EVA usa el costo efectivo de todas las fuentes. Los proveedores sin costo bajan el WACC; por eso el capital no les resta. Ku se usa sólo para valuar, no en el EVA.
- **Fuente:** `parametros_capital.py`, `rentabilidad/roic_descompuesto.py`, `indicadores.tasas`.

### 5.6 Control y tablero

- **Control contra la medición oficial (EJ26, `indicadores.json`):** K 61,86 contra 63,20 M (el oficial promedia sin junio); NOPAT 3,01 contra 3,04 M; EVA −0,48 contra −0,53 M.
- **Tablero (`tablero_ejercicio.csv`, 30/11/2026):**

  | | Real EJ26 | Presupuesto EJ27 v5 | Proyectado EJ27 |
  |---|---:|---:|---:|
  | Ventas (M) | 140,4 | 145,9 | 150,6 |
  | EBIT (M) | 2,52 | 6,58 | 0,59 |
  | NOPAT (M) | 3,01 | 5,51 | 1,82 |
  | K (M) | 61,9 | 53,1 | 62,8 |
  | ROIC | 4,9 % | 10,4 % | 2,9 % |
  | WACC | 5,6 % | 5,6 % | 5,6 % |
  | EVA (M) | −0,48 | +2,51 | −1,72 |
  | Ciclo de conversión (días) | −31 | −27 | −40 |

---

## 6. Escenarios (Fase 7)

### 6.1 Cómo se propaga un cambio

- **Principio:** la base nunca se pisa. Un escenario es una lista de cambios. `simular` los aplica en orden y vuelve a correr todo.
- **Cadena:**
  1. cambios de venta → 44 celdas plaza × rubro por mes;
  2. venta por rubro → compras (`compras.proyectar`); si cambia el margen, compras × c(m) ÷ c base;
  3. otros valores con la venta nueva;
  4. `estados_proy.proyectar` con las relaciones modificadas: resultados, patrimonio, deuda e intereses con circularidad;
  5. si cambian los días de proveedores: c(m) += i_p × φ ÷ 12 × Δ proveedores(m) ÷ ventas netas(m), y se vuelve a proyectar;
  6. puente → campos → `indicadores.calcular`.
- **Lectura:** más días de proveedor no son gratis: la parte con costo cobra su tasa dentro del precio. Sin ese paso, la medición oficial premiaba estirar a los proveedores.
- **Fuente:** `escenarios.simular`.

### 6.2 Cambios de venta y reparto

- **Nodo:** `Total`, `Rubro: X`, `Plaza: X` o la celda `Plaza | Rubro`.
- **Período:** mes (`2027-03`), trimestre (`2027-T1`), ejercicio (`EJ27`) o todo.
- **Modo:** objetivo = actual × (1 + v) (`pct`), actual + v (`delta`) o v (`valor`).
- **Reparto hacia abajo:** celda-mes = base + (objetivo − actual) × w, con:
  - `proyectado`: w = parte en la proyección base (por defecto; en `pct` equivale a multiplicar cada celda por 1 + v);
  - `igual`: partes iguales;
  - `historia`: parte de cada celda en el mismo mes del año anterior (real).
- **Recomposición hacia arriba:** los totales siempre son la suma de las celdas.
- **Fuente:** `escenarios._aplicar_venta`, `escenarios.grilla`.

### 6.3 Impulsores y rangos factibles

| Impulsor | Cómo cambia | Rango factible | Valor del rango (`fase7.json`, 29/11) |
|---|---|---|---|
| Venta | cambio de venta en `Total` | banda p10–p90 del pronóstico reconciliado de 12 meses ÷ media − 1 | −18,8 % a +19,4 % |
| Días de cobro, inventario, proveedores | se suman días al mes | mínimo y máximo de cada mes del año, jul-2021 a jun-2026 | cobro −38 a +9; inventario −27 a +17; proveedores −95 a +40 días (promedio de los meses) |
| Margen bruto | c(m) = c − Δpp ÷ 100 | margen a reposición de insumos EJ22–EJ26 menos el de EJ26, × peso de insumos | −0,65 a +0,85 pp (8,25 % a 10,43 %; EJ26 9,20 %; peso 69 %) |
| Estructura | multiplicador × (1 + v) | (estructura + licuación) ÷ venta EJ22–EJ26 contra EJ26 | 0 % a +22,7 % (EJ26 fue el mejor año) |
| Inversión en bienes de uso | multiplicador | sin rango confiable | ±100 % de 28.699 USD/mes |
| Tasa bancaria kd | tasa mensual = v ÷ 12 | kd EJ22–EJ26 | 4,26 % a 6,63 % |
| Caja mínima | valor en USD | — | — |

- **Lectura:** margen y estructura usan lo repetible (sin rentas de la macro). En dólares corrientes darían +8 pp de margen y −25 % de estructura en EJ22–EJ26, y eso es inflación (FASE7 §3).
- **Aviso:** un cambio fuera de rango no se bloquea; vuelve con aviso.
- **Fuente:** `escenarios._rangos`, `escenarios._aplicar_impulsor`.

### 6.4 Tornado

- **Fórmula:** cada impulsor va a sus dos extremos factibles, con el resto en la base. Se mide EVA, ROIC y resultado de EJ27.
  - amplitud = \|EVA alto − EVA bajo\|; orden de mayor a menor;
  - sensibilidad = (EVA alto − EVA bajo) ÷ (x alto − x bajo) × unidad (1 día, 1 punto o 1 %).
- **Resultado (`palancas.csv`, 29/11; EVA base −1,72 M, ROIC 2,9 %):**

  | # | Palanca | EVA bajo (M) | EVA alto (M) | Sensibilidad |
  |---:|---|---:|---:|---|
  | 1 | Volumen de venta | −0,74 | +0,76 | 39 mil USD por 1 % |
  | 2 | Estructura | 0,00 | −1,46 | −64 mil USD por 1 % |
  | 3 | Margen bruto | −0,31 | +0,40 | 473 mil USD por punto |
  | 4 | Días de cobro | +0,55 | −0,12 | −14 mil USD por día |
  | 5 | Días de inventario | +0,28 | −0,18 | −10 mil USD por día |
  | 6 | Días de proveedores | +0,04 | −0,01 | ≈ 0 |
  | 7 | Tasa bancaria | 0,00 | 0,00 | no mueve el EVA |

- **Lectura:** las palancas empiezan en noviembre: mueven 8 de los 12 meses y 8 de los 13 cierres del capital. La tasa bancaria no mueve el EVA porque la deuda va en el WACC, no en el NOPAT.
- **Fuente:** `escenarios.palancas`.

### 6.5 Precio, cantidad y mezcla (PVM)

**a) Real contra real del año anterior, por artículo**
- **Ventas:** Δ = precio Σ (p₁ − p₀)·q₁ + cantidad Σ (q₁ − q₀)·p₀ + altas y bajas (artículos en un solo período).
- **Margen:** Δ = volumen + mezcla + precio + costo + altas y bajas, con:
  - índice de cantidad = Σ q₁·p₀ ÷ Σ v₀;
  - volumen = margen base × (índice − 1);
  - mezcla = Σ q₁·(p₀ − u₀) − margen base × índice;
  - precio = Σ (p₁ − p₀)·q₁; costo = −Σ (u₁ − u₀)·q₁.
- **Resultado (jul–oct 2026 contra jul–oct 2025, `fase7.json`):** ventas 35,76 → 38,77 M (precio +3,15; cantidad −1,97; altas y bajas +1,83). Margen 3,17 → 3,04 M (volumen −0,17; mezcla +0,01; precio +3,15; costo −3,26; altas y bajas +0,14). Los controles dan 0.
- **Lectura:** se vendió 5,9 % menos cantidad a precios más altos, y el costo subió lo mismo que el precio.

**b) Contra el presupuesto, por plaza (sin cantidades)**
- **Fórmula:** volumen = ΔV × margen % total del presupuesto; mezcla = Σ V₁·margen %₀ de cada plaza − V₁·margen %₀ total; tasa = Δ margen − volumen − mezcla.
- **Resultado (FASE7, nov–jun):** ventas 100,1 contra 92,9 M; margen bruto 9,17 contra 11,87 M; volumen +0,92, mezcla +0,54, tasa −4,16 M.
- **Fuente:** `escenarios.pvm_real`, `escenarios.pvm_presupuesto`.

### 6.6 Trazado de impacto

- **Fórmula:** diferencia escenario − base, eslabón por eslabón, en EJ27: ventas → cuentas por cobrar promedio → inventario promedio → proveedores promedio → deuda pico y promedio → intereses bancarios → resultado neto → ROIC → EVA. Se muestran los eslabones que cambian más de 500 USD (ROIC: más de 0,01 pp).
- **Ejemplo (FASE7, +10 % de venta en Piedritas en EJ27):** +1,09 M de ventas → +0,18 M de cuentas por cobrar → +0,06 M de inventario → +0,31 M de proveedores → −0,07 M de deuda pico → +0,09 M de resultado → +0,09 pp de ROIC → +0,05 M de EVA.
- **Lectura:** la venta extra deja poco porque el margen de contribución de la base es 5,3 %.
- **Escenarios grabados:** `datos/fase7/escenarios.sqlite` con nombre, autor, fecha, datos hasta, huella de la base y lista de cambios. `comparar` vuelve a propagar cada uno sobre la base vigente.
- **Fuente:** `escenarios.trazado`, `escenarios.propagar`, `escenarios.guardar`.

---

## 7. Límites y pendientes

### 7.1 Según los informes de fase

| Tema | Estado | Fuente |
|---|---|---|
| Combustibles +45 % en EJ27 | ¿Salto estructural o puntual? Si es puntual, va como escenario | FASE4 §11, FASE7 §4 |
| Cobro de Combustibles (sucursal 54) | Sin aplicaciones en el ERP; falta saber cómo se cancela | FASE4 §10.4 |
| Costo de Combustibles mayor que su compra | Relación 0,77 estable; a confirmar si incluye impuestos | FASE4 §10.4 |
| Familias | WAPE 50 %: sirve para la mezcla, no para comprar | FASE4 §10.3 |
| Mora | Capacidad moderada (AUC 0,647); sobrestima ~5 puntos abajo | FASE4 §8 |
| Venta de granos mayor que la compra | 20 a 38 mil t por año en EJ22–26; producción propia y grano anterior | FASE3 §4, FASE4 §2 |
| Granos sin detalle | Hasta EJ14 sin comprobante; EJ15–EJ18 en parte | FASE3 §4 |
| Motor contra multiescala | 4,6 M comparables: cosecha prudente de la multiescala y calendario de marzo–abril del motor | FASE5 §7 |
| Mapeo RT 54 de 5.1.02.02 | El motor los lleva a costo; falta decidir si se corrige `cierre/rubros.py` | FASE5 §7, FASE6 §6 |
| Ganancia bruta del mayor contra el balance | El inventario final lo fija la Dirección; el resultado antes de impuestos coincide | FASE5 §7 |
| Partidas de calendario | Para fechas exactas falta conectar el calendario de la caja causal | FASE5 §7 |
| Feriados | No modelados en la caja diaria | `caja_bancos.py` |
| Capital promedio | Oficial sin junio; motor 13 cierres (EJ26: 63,2 contra 61,9 M) | FASE6 §5 |
| Dos reales económicos | v5 (EBIT jul–sep −1,19 M) contra capa BI (+1,55 M) | FASE6 §5 |
| Recargos a clientes | Sin ellos, el EVA proyectado baja hasta −3,4 M | FASE6 §5 |
| PVM | Precio sólo con cantidades; el motor no proyecta margen por plaza | FASE7 §5 |
| Apertura por plaza de la v5 | No coincide con el real (Combustibles 3,3 contra 6,8 M) | FASE7 §4 |
| Proyección base sin devaluación | Diferencia de conversión y tenencia valen cero; la devaluación es escenario | FASE5 §4 |
| Extracción y reentrenamiento programados | Se programan al instalar en el servidor del cliente | FASE3 §7, FASE4 §9 |

### 7.2 Diferencias entre código, salidas e informes (detectadas al redactar, 30/11/2026)

1. **Curvas de cobro y pago en la Fase 5.** FASE4 dice que las notas de crédito y los cheques endosados se tratan en la caja de la Fase 5. En el código de `estados_proy.py` las curvas no entran: el patrimonio usa días por partida. Sólo entra la compra proyectada.
2. **Reparto por renglón.** El docstring de `estados_proy.py` y FASE5 §3 presentan el reparto como regla de todos los renglones. El código lo usa sólo para ventas netas y recargos. Comisiones y otros resultados por ventas salen de cocientes de 12 meses del estado de resultados; logística, de la regla de estructura.
3. **Valores de FASE5 §3 contra `relaciones.json` del 29/11:** amortización 1,97 % contra 1,52 % mensual; otros resultados por ventas 2,9 % contra 2,66 %; recargos 3,5 % contra 3,65 %; inventario «51 días en mayo» contra 51,5 en noviembre (mayo 64,6); f0 de inventario 0,50 contra 0,56. La circularidad: FASE5 dice último cambio 0,11 USD; `pruebas.json`, 0,27 USD.
4. **Tabla del puente en FASE5 §4.** La columna EJ27 no se actualizó después de las correcciones: dice resultado −1,57 M, préstamos −0,11 y bienes de cambio −1,19. `puente.parquet` (29/11) da −0,04, −1,36 y −2,02. La lectura del mismo párrafo («gana 0,2 M») es la del 24/11.
5. **Texto del WACC en `indicadores.FORMULAS`.** Dice Ke = Rf + βL·(1 − R²)·ERP + EMBI. Le faltan βpaís y las primas de tamaño e iliquidez que aplica `parametros_capital.py`. La cifra está bien (viene de `roic_descompuesto.json`, que usa la tabla única); el texto del tooltip quedó viejo.
6. **WACC de mercado.** El docstring de `indicadores.py` dice 13,97 %; `indicadores.json` del 30/11 da 14,13 %.
7. **Z″.** FASE6 §3 informa 5,14 (real EJ26), 6,53 (presupuesto) y 4,88 (proyectado). `tablero_ejercicio.csv` del 30/11, con `altman.py` v1.0, da 4,90, 6,39 y 4,74.
8. **X1 de Altman.** `altman.py` lo define con el pasivo corriente (2.1); `indicadores.calcular` y `altman.z_vector` usan el pasivo total. `altman.py` dice que el pasivo no corriente es cero en EJ16–EJ27, así que hoy coinciden; en la proyección, los préstamos no corrientes copian el año anterior.
9. **Mora.** FASE4 dice 33.266 facturas de prueba; `mora.json` dice 33.796.
10. **Error del total de 12 meses.** El 2,9 % es error absoluto medio; `metricas.csv` lo guarda con signo (media −0,02 %). No es un error, pero hay que leerlo así.
