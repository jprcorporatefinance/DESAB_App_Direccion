# Motor de proyección integrada · Fase 4: motor de predicción

JPR Consulting · DESAB S.A. · 23/11/2026 · documento de trabajo

## 1. Conclusión

La venta se proyecta con **LightGBM global reconciliado con MinT**: es el único escalón que pasa la regla del protocolo en el nivel de abajo (plaza × rubro), y MinT lo mejora en los cuatro niveles de la jerarquía.

- **Ejercicio 27 (julio de 2026 a junio de 2027):** 154,0 M USD en el p50, contra 144,1 M USD del EJ26 (+6,9 %). El intervalo p10–p90 va de 146,4 a 162,1 M USD. Ya están registrados julio a octubre, con 54,0 M USD.
- **Precisión:** en la validación de origen móvil (5 orígenes × 12 meses) el error del total de 12 meses fue de 2,9 % en promedio, con un WAPE mensual de 11,9 %.
- **Intervalos:** el intervalo p10–p90 contuvo el 79,7 % de los meses reales en el nivel de abajo. Lo correcto es 80 %, así que la incertidumbre está bien medida.
- **Modelos fundacionales:** Chronos-2 es el mejor modelo **sólo para el total** (MASE 0,438), pero en el nivel de abajo no supera al LightGBM. La regla exige mejorar al menos 2 % y Chronos-2 empeora 1,7 %. Queda medido y no se adopta. TimesFM 2.5 queda último entre los modelos que aprenden.
- **Cobro:** el patrón ya no es supuesto. De cada dólar facturado en EJ25, 24 centavos se cancelaron con grano (canje, entre 121 y 365 días), 28 con cheque, 17 con transferencia o efectivo, 13 con tarjeta agropecuaria y 16 con notas de crédito; quedó sin cancelar el 1,9 %.
- **Pagos, compras, familias y clientes (sección 10):**
  - DESAB paga a 117 días ponderados, y un 23 % con cheques de sus clientes;
  - las compras siguen al costo con 7 a 26 días de anticipación según el rubro;
  - familias y clientes se proyectan con el mismo protocolo y suman exacto a los rubros y al total.

## 2. Corrección previa: la brecha de toneladas no existía

La Fase 3 dejó abierta una brecha de 100 mil t en EJ26 (275 mil compradas contra 175 mil vendidas). No existía: era un doble conteo.

- Cada compra al productor tiene una liquidación **parcial** (P), que lleva el asiento, y una **final** (F) con los mismos kilos, que sólo asienta la diferencia de precio.
- En EJ26: P 135 mil t / 32,1 M USD asentados; F 138 mil t / −1,3 M USD asentados.
- **Arreglo:** `v_granos_compra` toma el USD del asiento 5102 y las toneladas sólo de P y T.
- **Cómo queda:** compra EJ26 de 136 mil t / 31,0 M USD contra venta de 175 mil t / 41,3 M USD. En EJ15–21 compra y venta coinciden dentro de ±10 %.
- **Lo que queda abierto:** en EJ22–26 se vendieron entre 20 y 38 mil t por año más de lo comprado (producción propia y grano de la campaña anterior). Se mide con el stock de granos en la Fase 5.

## 3. Qué se proyecta

**Venta mensual en USD**: 65 nodos, 44 de ellos en el nivel de abajo.

```
Total
├── 7 rubros   (Fitosanitarios, Granos, Combustibles, Semillas, Fertilizantes, Servicios y recuperos, Varios)
├── 13 plazas  (las de la plataforma; Granos y Combustibles Rufino como negocios)
└── 44 celdas plaza × rubro  ← se modela acá y en todos los nodos de arriba
```

- Las celdas con menos de 250 mil USD en 12 meses (28 celdas) se juntan en «Otras plazas» de su rubro.
- Granos es la venta contable (asiento 4102) de corredores y liquidaciones secundarias.
- Historia: julio de 2010 a octubre de 2026 (196 meses).

## 4. Protocolo de escalones: resultados

**Cómo se validó:**
- 5 orígenes (oct-23, abr-24, oct-24, abr-25 y oct-25), cada uno con 12 meses de prueba; el último termina en oct-26.
- **MASE:** error medio dividido por el error del ingenuo estacional dentro de la muestra, ponderado por la venta de cada serie.
- **WAPE:** error absoluto sobre venta absoluta.
- **Cobertura:** parte de los meses reales que cae dentro del intervalo p10–p90; lo correcto es 80 %.
- **Pinball:** pérdida media de los nueve deciles, escalada como el MASE. Aproxima el CRPS.

**Nivel de abajo (plaza × rubro), promedio de los 5 orígenes:**

| Escalón | MASE | WAPE | Cobertura p10–p90 | Pinball | ¿Se adopta? |
|---|---:|---:|---:|---:|---|
| 0 Ingenuo estacional | 1,010 | 52,4 % | 78,0 % | 0,422 | piso |
| 1 ETS amortiguado | 0,851 | 44,6 % | 80,4 % | 0,351 | sí: −15,8 %, gana 5 de 5 |
| 2 LightGBM global | 0,741 | 38,6 % | 77,6 % | 0,294 | **sí: −13,0 %, gana 5 de 5** |
| 3 Red neuronal | 0,773 | 40,6 % | 69,3 % | 0,313 | no: +4,4 % |
| 4 Chronos-2 | 0,753 | 38,3 % | 81,1 % | 0,302 | no: +1,7 % |
| 4 Chronos-2 con covariables | 0,740 | 37,6 % | 77,5 % | 0,297 | no: mejora 0,1 % (exige 2 %) |
| 4 TimesFM 2.5 | 0,845 | 41,6 % | 83,1 % | 0,341 | no: +14 % |
| E Ensamble (2 + Chronos-2 + TimesFM) | 0,738 | 37,5 % | 84,7 % | 0,296 | no: mejora 0,3 % |
| **2 LightGBM + MinT** (adoptado) | **0,733** | **38,4 %** | **79,7 %** | **0,293** | coherente en todos los niveles |

**Total de la empresa:**

| Modelo | MASE | WAPE | Error del total de 12 meses | Cobertura |
|---|---:|---:|---:|---:|
| Ingenuo estacional | 0,616 | 15,9 % | 3,2 % | 91,7 % |
| LightGBM sin reconciliar | 0,504 | 13,0 % | 5,4 % | 93,3 % |
| **LightGBM + MinT** | **0,460** | **11,9 %** | **2,9 %** | 91,7 % |
| Chronos-2 | 0,438 | 11,3 % | 1,8 % | 91,7 % |
| Ensamble | 0,420 | 10,9 % | 2,2 % | 96,7 % |

**Cómo leerlo:**
- En el total, Chronos-2 y el ensamble erran algo menos que el adoptado. Pero un pronóstico del total que no se abre por plaza y rubro no sirve para la caja ni para el presupuesto.
- La regla se aplica donde se decide: en el nivel de abajo.
- La diferencia en el total entre LightGBM + MinT y Chronos-2 es de 1,1 puntos de error anual.

**Qué se corrigió en el camino:** en la primera corrida el LightGBM dio cuantiles absurdos (p90 de miles de M USD) en series que nacen o se apagan, como Villa Dolores. La variable de crecimiento divide por el nivel del año anterior, que era casi cero. Se acotó igual que en la red y se volvió a correr todo; el ranking cambió (antes ganaba Chronos-2).

## 5. Coherencia jerárquica y temporal

**Jerárquica: MinT con contracción.**

ỹ = S · G · ŷ, con G = (S′W⁻¹S)⁻¹ S′W⁻¹

- **S:** cada nodo como suma de las celdas de abajo.
- **ŷ:** los pronósticos de los 65 nodos.
- **W:** la covarianza de los errores, estimada con los errores del ingenuo estacional de los últimos 60 meses y contraída hacia su diagonal (λ = 0,37, Schäfer y Strimmer).
- **Efecto:** los nodos que se pronostican mejor pesan más, y cada nivel suma exacto al de arriba. Diferencia medida entre el total y la suma de las 44 celdas: 6 × 10⁻⁸ USD.

**Temporal.** El modelo es mensual. Trimestre, ejercicio y año salen de sumar los meses de cada trayectoria del Monte Carlo, así que cierran por construcción. La caja diaria (Fase 5) reparte cada mes con el perfil diario que ya usa la caja causal, que suma al mes.

## 6. Incertidumbre: Monte Carlo

- **Sorteos:** cada sorteo pasa un uniforme por la función de cuantiles **del modelo**, interpolada entre sus nueve deciles. No hay normal supuesta.
- **Dependencia:** cópula gaussiana estimada con los errores reales. La correlación de rangos entre nodos marca, por ejemplo, que las plazas se mueven juntas; entre meses la autocorrelación es ρ = 0,14.
- **Reconciliación:** cada trayectoria se reconcilia con MinT.
- **Parada:** 10.000 iteraciones como mínimo, en lotes, hasta que el semiancho del IC 95 % de la media del total de 12 meses quede bajo 0,2 %. Alcanzó con 10.000 (semiancho 0,10 %).
- **Próximos 12 meses (noviembre de 2026 a octubre de 2027):** p10 147,0 · p50 156,6 · p90 166,5 M USD. Los últimos 12 meses reales fueron 146,4.
- **Cómo leer el p50 por nodo:** el p50 de cada nodo es la mediana de sus trayectorias y las medianas no suman. La cifra que suma en la app es la **media**; el p50 se informa como centro del intervalo.

**EJ27 por rubro:** real de julio a octubre más el p50 de noviembre a junio.

| Rubro | EJ26 real (M USD) | EJ27 p50 (M USD) | Variación |
|---|---:|---:|---:|
| Fitosanitarios | 42,4 | 43,4 | +2,5 % |
| Granos | 41,3 | 42,5 | +2,8 % |
| Combustibles | 17,5 | 25,3 | +44,7 % |
| Semillas | 20,3 | 20,2 | −0,5 % |
| Fertilizantes | 16,0 | 17,1 | +6,8 % |
| Servicios y recuperos | 4,9 | 3,0 | −38,4 % |
| Varios | 1,6 | 1,8 | +12,8 % |
| **Total** | **144,1** | **154,0** | **+6,9 %** |

**Para revisar con el cliente:**
- **Combustibles:** la venta se duplicó en marzo–junio de 2026 contra 2025 y sigue +65 % interanual en julio–octubre. El modelo extrapola esa tendencia. Si el salto fue puntual (un cliente grande, un contrato), hay que decirlo y entra como escenario en la Fase 7.
- **Servicios y recuperos:** cae porque julio–octubre de 2026 viene bajo (1,0 M USD).
- **Villa Dolores:** +79 %, porque es una plaza nueva en crecimiento.

## 7. Interpretabilidad (SHAP)

- **Qué se guarda:** para cada nodo y mes, la contribución de cada variable al p50 del LightGBM, en USD (`shap.parquet`). Es lo que la app muestra en el globo «por qué el modelo proyecta esto».
- **Total de 12 meses:**
  - el promedio del modelo aporta 117,3 M USD;
  - la plaza, +27,1 M;
  - el rubro, +17,1 M;
  - el mismo mes del año anterior, +14,6 M;
  - el de hace dos años, +4,2 M;
  - el tamaño de la serie corrige −29,0 M.
- **Lectura:** pesan la estacionalidad (el mismo mes del año anterior y de hace dos años) y la identidad de la plaza y del rubro.
- **Alcance:** el SHAP explica el pronóstico **base**. En el total de 12 meses MinT lo sube de 152,8 a 156,6 M USD (+2,5 %), porque las celdas de abajo, sumadas, pronostican más que el modelo del total. El globo muestra las dos cifras.

## 8. Patrón de cobro y probabilidad de mora

**Fuente.** Las aplicaciones del ERP (`cbtes_aplica_val`, 1,12 millones de renglones bajados de sólo lectura) dicen qué recibo canceló qué factura y cuándo. El medio sale de los valores de cada recibo: CH3 cheque, CER cereal (canje), DEP y EFE transferencia o efectivo, TAR tarjeta, NC y AJU nota de crédito o ajuste.

**Curva EJ25** (111,4 M USD facturados, 33.875 facturas, observadas 16 meses o más): parte del USD facturado cancelada en cada tramo de días desde la factura.

| Medio | 0–30 días | 31–90 | 91–180 | 181–365 | Más de 365 | Total |
|---|---:|---:|---:|---:|---:|---:|
| Cheque | 14,0 % | 4,2 % | 3,3 % | 4,7 % | 1,5 % | 27,7 % |
| Canje en granos | 2,9 % | 2,2 % | 5,5 % | 11,3 % | 2,1 % | 24,0 % |
| Transferencia o efectivo | 8,0 % | 4,0 % | 1,8 % | 3,0 % | 0,5 % | 17,3 % |
| Nota de crédito o ajuste | 12,4 % | 2,0 % | 0,7 % | 1,0 % | 0,4 % | 16,5 % |
| Tarjeta agropecuaria | 8,1 % | 0,8 % | 0,6 % | 2,6 % | 0,7 % | 12,8 % |
| Sin cancelar | | | | | 1,9 % | 1,9 % |

**Lectura:**
- El 45 % de lo facturado se cancela en 30 días, pero 12 de esos 45 puntos son notas de crédito. Con cheque, transferencia y tarjeta se cancela el 30 % en 30 días (el cheque y la tarjeta se acreditan después, a su vencimiento).
- El canje es el cobro largo: casi la mitad del grano entra entre los 181 y los 365 días, con la cosecha.
- Las notas de crédito (16,5 %) **no son caja**: bajan la venta. En la caja de la Fase 5 se restan de lo facturado, no se cobran.

**Segmentos:**
- La curva se guarda por moneda de la factura y tamaño del cliente: A = 80 % de la facturación del ejercicio anterior, B = el siguiente 15 %, C = el resto, y «C (nuevo)» para los clientes sin historia.
- La condición de venta no separa: es la misma en todas las facturas.

**Probabilidad de mora** (LightGBM de clasificación). Mora = la factura no está cancelada en un 95 % a los 30 días del vencimiento.

| | Modelo | Referencia: mora histórica del cliente |
|---|---:|---:|
| AUC | 0,647 | 0,553 |
| Brier | 0,144 | 0,172 |

- **Validación:** se entrena con facturas hasta EJ24 y se prueba con EJ25 (33.266 facturas).
- **Mora real en EJ25:** 18,1 % de las facturas y 29,6 % del USD.
- **Cómo leerlo:** el modelo ordena mejor que la historia del cliente, pero la capacidad es moderada.
- **Calibración:** sobrestima unos 5 puntos en los deciles bajos (la mora de EJ25 fue menor que la de la historia de entrenamiento). Se recalibra en cada re-entrenamiento.
- **Variables que más pesan:** la sucursal (31 %), la mora previa del cliente (18 %) y el plazo (16 %).
- **TabPFN-2:** no se usa, porque su licencia exige mostrar «Built with TabPFN» en la interfaz y esa decisión es tuya.

## 9. Re-entrenamiento y registro

- **Corrida completa:** `python -m motor_proyeccion.fase4` tarda unos 8 minutos en CPU (unos 3 con --sin-validar, que reusa la validación guardada de la jerarquía principal). Escribe en `datos/fase4/`:
  - `pronostico.parquet` (p10, p50, p90, media y pronóstico base por nodo y mes);
  - `metricas.csv`, `adopcion.json`, `shap.parquet`;
  - las curvas de cobro y `mora.json`;
  - `pronostico_familias_clientes.parquet`, `metricas_familias_clientes.csv`;
  - `curvas_pago_ej25.csv`, `compras_validacion.csv`, `compras_proyeccion.parquet`.
- **Registro de versiones:** cada corrida agrega una línea a `datos/modelos/registro.jsonl` con la versión, los datos hasta, la huella de los datos, el modelo adoptado, el MASE, la cobertura y las iteraciones del Monte Carlo. Hoy hay dos líneas: la primera es la corrida con el error de los cuantiles, que quedó superada.
- **Frecuencia propuesta:** mensual, después del cierre del mes, detrás de la extracción nocturna. Se programa al instalar en el servidor, junto con la extracción de las 2:00.
- **Respuesta de la app:** las proyecciones quedan precalculadas, así que la app responde al instante.

## 10. Cierre de la Fase 4: pagos, compras, familias y clientes

### 10.1 Patrón de pago a proveedores

**Método.** Es el mismo que el del cobro, del lado de las compras: factura de compra ← aplicación de la orden de pago ← medios de la orden (`pagos.forma`).

**Dos hallazgos del ERP:**
- **En las compras lo aplicado está en la moneda de la factura,** a diferencia de las ventas, donde está siempre en dólares. Se mide la fracción cancelada.
- **Las notas de crédito de compra traen el importe positivo con la cantidad negativa.** Sumaban en vez de restar. `v_compras` ahora tiene `usd_firmado`; `usd` queda como estaba porque lo usan las pruebas de la Fase 3.

**Curva EJ25** (115,4 M USD comprados, 11.758 facturas; plazo medio ponderado de 117 días desde la factura):

| Medio | 0–30 días | 31–90 | 91–180 | 181–365 | Más de 365 | Total |
|---|---:|---:|---:|---:|---:|---:|
| Cheque de terceros endosado | 8,1 % | 3,7 % | 1,9 % | 9,2 % | 0,2 % | 23,1 % |
| Compensación | 4,3 % | 1,6 % | 1,1 % | 11,9 % | 0,5 % | 19,4 % |
| Transferencia o efectivo | 16,5 % | 0,7 % | 0,5 % | 1,0 % | 0,1 % | 18,8 % |
| Nota de crédito aplicada | 3,5 % | 5,7 % | 0,6 % | 3,1 % | 0,2 % | 13,1 % |
| Nota de crédito no aplicada (bonificación) | | | | | 10,5 % | 10,5 % |
| Tarjeta agropecuaria | 1,9 % | 0,8 % | 0,9 % | 4,8 % | 0,1 % | 8,4 % |
| Cheque propio diferido | 2,9 % | 0,7 % | 0,2 % | | | 3,8 % |
| Retenciones | 1,8 % | 0,3 % | 0,2 % | 0,6 % | | 2,9 % |

**Lectura:**
- **Bonificaciones:** las notas de crédito que no se aplican a una factura (10,5 %) son de Corteva y BASF, y se netean de la cuenta. Son precio de compra diferido, no caja.
- **Los cheques de clientes pagan proveedores:** el cheque de terceros endosado (23 %) es el puente entre el cobro y el pago. En la caja de la Fase 5 ese dinero no pasa por el banco.
- **Cuatro proveedores, cuatro conductas:**

  | Proveedor | Cómo paga DESAB |
  |---|---|
  | Corteva Agriscience | 63 % entre 181 y 365 días (planes Z) |
  | Corteva Seeds | 39 % en 90 días, 29 % entre 181 y 365 |
  | BASF | 55 % entre 181 y 365 días; 15 % sin cancelar |
  | Pan American (combustible) | 100 % en 90 días |

- **Segmentos guardados:** los 10 proveedores más grandes, cada uno con su curva, y el resto en A, B y C.

### 10.2 Compras de insumos consistentes con el costo de ventas

**Regla aprendida por rubro** (mínimos cuadrados no negativos, historia mensual desde EJ17):

compras(m) = Σₖ wₖ · costo(m + k),   k = −1 … 6

- Σ wₖ es la relación compras / costo de largo plazo.
- Σ k·wₖ / Σ wₖ × 30,4 es la anticipación media en días: los días de inventario implícitos de la compra.

**Validación** (ajuste hasta jun-2025, prueba jul-2025 a abr-2026). La referencia es el costo del mismo mes × la relación de los 12 meses previos.

| Rubro | Relación | Anticipación | WAPE mensual | Referencia | Error del total | Referencia |
|---|---:|---:|---:|---:|---:|---:|
| Fitosanitarios | 1,05 | 26 días | 45 % | 43 % | −1 % | −10 % |
| Fertilizantes | 0,95 | 17 días | 24 % | 27 % | −10 % | −2 % |
| Semillas | 0,95 | 7 días | 80 % | 70 % | +6 % | −26 % |
| Combustibles | 0,77 | −8 días | 7 % | 9 % | +2 % | 0 % |
| Varios | 1,05 | 11 días | 56 % | 47 % | +1 % | −14 % |

**Lectura:**
- La regla acierta el volumen del período mucho mejor que la referencia en Fitosanitarios (−1 % contra −10 %), Semillas (+6 % contra −26 %) y Varios (+1 % contra −14 %).
- En Fertilizantes y Combustibles la referencia simple erra menos.
- Mes a mes la regla erra igual o algo más: el momento de cada compra depende de ofertas y planes del proveedor, que la historia del costo no ve.
- Para la caja alcanza, porque el pago se reparte con la curva de 117 días.

**Combustibles compra el 77 % de su costo, de forma estable** (0,73 a 0,83 en EJ22–26). El costo unitario de la venta parece incluir algo que no se compra, probablemente impuestos. Por eso la variación de stock se mide contra el costo de reposición (relación × costo), y no contra el costo.

**Proyección noviembre de 2026 a junio de 2027:**

| Rubro | Costo (M USD) | Compras (M USD) |
|---|---:|---:|
| Fitosanitarios | 24,9 | 26,0 |
| Combustibles | 15,7 | 12,0 |
| Semillas | 12,3 | 11,6 |
| Fertilizantes | 9,4 | 9,0 |
| Varios | 1,1 | 1,1 |

- Costo = venta proyectada × costo / venta de los últimos 12 meses.
- Las compras de granos (canje) no salen de esta regla: se derivan del cobro en granos en la Fase 5.

### 10.3 Venta por familia y por cliente relevante

**Dos jerarquías complementarias con el mismo protocolo** (5 orígenes, regla de adopción y MinT). Cada una se **ancla** a la jerarquía principal: cada mes, las familias de un rubro se reparten proporcionalmente la media de ese rubro, y los clientes la del total de insumos. Así todo suma a los mismos totales: la diferencia medida es menor a 10⁻⁷ USD. Los p10 y p90 se escalan con el mismo factor.

**Familias** (`articulos.CodigoProducto`, la misma familia del panel de `desab_bi`; se nombra por su artículo más vendido). Son 69 familias con más de 250 mil USD en 12 meses, más «Otras familias» por rubro; sin granos.

| Modelo | MASE abajo | WAPE | Cobertura |
|---|---:|---:|---:|
| Ingenuo estacional | 1,286 | 64,5 % | 75,6 % |
| **LightGBM + MinT** (adoptado) | **1,000** | **50,0 %** | **77,9 %** |
| Chronos-2 | 1,108 | 53,0 % | 80,8 % |

- A nivel familia el error es alto (WAPE 50 %): la venta de un producto depende de qué lanza cada proveedor y de las campañas.
- Igual mejora 22 % al ingenuo. Úsese para la mezcla, no para decidir compras de un producto.
- El factor de anclaje va de 0,78 a 1,94 según el mes.

**Clientes relevantes:** los 40 de mayor venta de insumos de los últimos 12 meses, más el resto, sin granos ni Combustibles Rufino.

| Modelo | MASE abajo | WAPE | Cobertura |
|---|---:|---:|---:|
| Ingenuo estacional | 0,748 | 38,5 % | 71,6 % |
| LightGBM global | 0,592 | 30,7 % | 74,8 % |
| **Ensamble LightGBM + Chronos-2 + MinT** (adoptado: −3,7 %, gana 4 de 5) | **0,569** | **29,6 %** | **77,8 %** |

- Los 40 clientes son apenas el **27 %** de la venta de insumos: la cartera está muy atomizada. El resto se proyecta como un bloque.
- Los clientes con planes propios entran por la curva de cobro de su segmento.

### 10.4 Lo que queda abierto

| Punto | Estado |
|---|---|
| Cobro de Combustibles | Sus facturas en pesos (sucursal 54; EJ25: 3.211 facturas, 12,2 M USD) no tienen aplicaciones en el ERP. Falta saber cómo se cancelan |
| Costo de Combustibles mayor que su compra | Relación 0,77 estable; a confirmar si el costo unitario incluye impuestos |
| Partidas de calendario | Sueldos, cargas, impuestos, deuda y alquileres ya existen en la caja causal; se conectan en la Fase 5 |
| Covariables en TimesFM 2.5 | En PyTorch requieren JAX; se probaron covariables en Chronos-2 y no pasan la regla |

## 11. Decisiones que necesitan tu aprobación

1. **Modelos adoptados según la regla congelada:**
   - venta por plaza y rubro: LightGBM + MinT;
   - familias: LightGBM + MinT;
   - clientes: ensamble + MinT;
   - Chronos-2 queda como control del total.
2. **Combustibles +45 % en EJ27:** ¿el salto de 2026 es estructural o puntual? Si es puntual, lo bajo como escenario.
3. **Combustibles en el cobro y el costo:** ¿quién en DESAB puede contar cómo se cancelan las facturas de la sucursal 54, y qué incluye su costo unitario?
4. **Pasar a la Fase 5:** los tres estados integrados (resultados, patrimonio y caja diaria por banco), usando estos pronósticos, curvas y compras.
