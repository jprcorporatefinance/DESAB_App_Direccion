# Motor de proyección integrada · Fase 7: presupuesto, escenarios y palancas de valor

*29/11/2026 · Equipo JPR · cifras en USD; EJ = julio a junio; datos reales hasta octubre de 2026; base = motor recalibrado del 29/11*

## 1. Conclusión

- **El motor de escenarios funciona sobre la base de la Fase 5.**
  - Cualquier cambio se reparte hacia abajo o se recompone hacia arriba y se propaga por las relaciones.
  - Cada cambio devuelve el trazado de impacto y los indicadores en 0,4 segundos.
  - La base nunca se pisa: un escenario es una lista de cambios que se vuelve a propagar cada vez.
- **La palanca más grande del EJ27 es la estructura.** Si vuelve al nivel de los últimos 5 ejercicios en lugar del de EJ26, resta 1,46 M de EVA.
- **Por unidad, la palanca más potente es el margen:** 473 mil USD de EVA por punto. Pero la historia repetible sólo le da un rango de −0,65 a +0,85 pp.
- **Le siguen los días de cobro** (14 mil USD de EVA por día) **y de inventario** (10 mil por día).
- **Estirar a los proveedores no crea valor.** La parte con costo cobra su tasa dentro del precio, y el escenario ahora lo carga en el costo.
- **Contra el presupuesto v5, el resto del ejercicio vende más pero gana menos.**
  - Ventas de noviembre a junio: 100,1 M proyectado contra 92,9 M presupuestado.
  - Margen bruto: 9,2 M contra 11,9 M. El volumen (+0,9) y la mezcla de plazas (+0,5) suman; la tasa de margen resta 4,2 M.
  - Esos 4,2 M son las palancas de margen del plan (kardex +2,4 pp, bonificaciones), que la base no tiene.

## 2. Qué se puede hacer (`motor_proyeccion/escenarios.py`)

| Pedido | Cómo está resuelto |
|---|---|
| Tocar cualquier celda, en cualquier nivel y agregación | Cambio de venta sobre `Total`, `Rubro: X`, `Plaza: X` o la celda `Plaza \| Rubro`, en un mes (`2027-03`), un trimestre (`2027-T1`), un ejercicio (`EJ27`) o todo el horizonte. Modos: % (`pct`), diferencia (`delta`) o valor objetivo (`valor`). |
| Un agregado se reparte hacia abajo con una regla que se puede cambiar | Tres reglas: `proyectado` (según la proyección base; es la de por defecto), `igual` (partes iguales) e `historia` (según los mismos meses del año anterior). Probado: Fitosanitarios del 1.er trimestre de 2027 llevado a 9,0 M con la regla de la historia; las demás celdas no se movieron. |
| Un detalle se recompone hacia arriba | Los totales siempre son la suma de las 44 celdas plaza × rubro. `grilla(cambios, nivel, agregacion)` devuelve base, escenario y diferencia por total, rubro, plaza o celda, y por mes, trimestre o ejercicio. |
| Impulsores además de la venta | Días de cobro, de inventario y de proveedores; margen bruto (pp); estructura (%); inversión en bienes de uso (%); tasa bancaria; caja mínima. Cada uno por mes, trimestre, ejercicio o todo el horizonte. |
| Propagación con trazado de impacto | `propagar(cambios)` recorre la cadena ventas → cuentas por cobrar → inventario → proveedores → necesidad de financiamiento → intereses → resultado → ROIC → EVA, y la devuelve en texto y en cifras. |
| Escenarios grabados | `guardar(nombre, autor, cambios, nota)` graba en `datos/fase7/escenarios.sqlite` el nombre, el autor, la fecha, el último mes real de la base, su huella y la lista de cambios. `listar()`, `borrar(id)` y `comparar([ids])` (indicadores lado a lado, cada escenario vuelto a propagar sobre la base vigente). |
| Rango factible según la historia | `rangos()`: cada impulsor con su mínimo y su máximo medidos (detalle en la sección 4). Un cambio fuera de rango no se bloquea, pero vuelve con aviso. Ejemplo: 15 días más de cobro dan 136 días en diciembre, cuando el máximo de ese mes en 5 ejercicios fue 130. |
| Indicadores en vivo | Cada propagación vuelve a calcular el tablero de la Fase 6 (ROIC abierto, EVA, WACC, margen, rotación, ciclo de caja, Z″…) con la misma función. La pantalla es de la Fase 8. |

**Ejemplo de trazado** (+10 % de venta en Piedritas en el EJ27):

> +1,09 M de ventas (EJ27) → +0,18 M de cuentas por cobrar promedio (días de cobro 83) → +0,06 M de inventario promedio (días 62) → +0,31 M de proveedores promedio (días 185) → −0,07 M de deuda en el pico → +0,09 M de resultado del ejercicio → +0,09 pp de ROIC (3,0 % contra WACC 5,6 %) → +0,05 M de EVA

Esa venta extra deja poco porque el margen de contribución de la base es de 5,3 %.

## 3. Palancas de valor: tornado del EVA del EJ27

Cada impulsor se lleva a sus dos extremos factibles; el resto queda en la base. EVA base: −1,72 M; ROIC base: 2,9 %.

| # | Palanca | Rango factible (historia) | EVA en el extremo bajo | EVA en el extremo alto | Sensibilidad |
|---:|---|---|---:|---:|---|
| 1 | Volumen de venta | −18,8 % a +19,4 % (banda p10–p90 del pronóstico) | −0,74 | +0,76 | 39 mil USD por 1 % |
| 2 | Gastos de estructura | 0 % a +22,7 % (EJ26 fue el mejor de EJ22–EJ26, a tipo de cambio real) | 0,00 | −1,46 | −64 mil USD por 1 % |
| 3 | Margen bruto | −0,65 a +0,85 pp (margen a reposición EJ22–EJ26) | −0,31 | +0,40 | 473 mil USD por punto |
| 4 | Días de cobro | −38 a +9 días (mínimo y máximo de cada mes, 5 ejercicios) | +0,55 | −0,12 | −14 mil USD por día |
| 5 | Días de inventario | −27 a +17 días | +0,28 | −0,18 | −10 mil USD por día |
| 6 | Días de proveedores | −95 a +40 días | +0,04 | −0,01 | ≈ 0 de EVA; resultado neto −0,28 a +0,09 |
| 7 | Tasa de la deuda bancaria | 4,26 % a 6,63 % (EJ22–EJ26) | 0,00 | 0,00 | no mueve el EVA (la deuda va en el WACC); resultado neto +0,15 a −0,01 |

**Cómo leerlo:**
- **Las sensibilidades valen para lo que queda del EJ27.** Las palancas empiezan en noviembre, así que mueven 8 de los 12 meses y 8 de los 13 cierres del capital promedio. La plataforma da 19 mil USD por día de cobro en un año completo; acá son 14 mil.
- **Rangos sin rentas de la macro.** Margen y estructura usan la medición de lo repetible. El margen del mayor y la estructura en dólares corrientes darían +8 pp de margen y −25 % de estructura en EJ22–EJ26, y eso es inflación, no palancas.
- **Para la estructura la historia no muestra mejora posible:** EJ26 fue su mejor año. Bajarla más (la v5 propone fijos −15 %) es una decisión nueva, no algo que DESAB ya haya logrado.

Salida: `datos/fase7/palancas.csv`.

## 4. Real contra presupuesto contra proyectado

**a) Real de julio a octubre de 2026 contra el mismo período de 2025**, artículo por artículo (sin granos, que no tienen artículo). Los dos controles dan cero.

| Ventas (M) | | Margen bruto (M) | |
|---|---:|---|---:|
| Jul–oct 2025 | 35,76 | Jul–oct 2025 | 3,17 |
| Precio | +3,15 | Volumen (cantidad −5,9 %) | −0,17 |
| Cantidad | −1,97 | Mezcla | +0,01 |
| Altas y bajas de artículos | +1,83 | Precio | +3,15 |
| | | Costo unitario | −3,26 |
| | | Altas y bajas | +0,14 |
| **Jul–oct 2026** | **38,77** | **Jul–oct 2026** | **3,04** |

- **Fórmulas:**
  - precio = Σ (p₁ − p₀) · q₁;
  - cantidad = Σ (q₁ − q₀) · p₀;
  - volumen = margen base × (índice de cantidad − 1);
  - mezcla = Σ q₁ · margen unitario₀ − margen base × índice de cantidad.
- **Lectura:** se vendió 5,9 % menos cantidad a precios más altos, y el costo subió lo mismo que el precio. Combustibles explica casi todo: +2,32 M de precio y −2,11 M de costo.

**b) Presupuesto v5 contra real (meses cerrados) y contra proyectado (resto del ejercicio)**, por plaza y en USD. El presupuesto no tiene cantidades, así que no hay efecto precio.

| | Real jul–oct contra v5 | Proyectado nov–jun contra v5 |
|---|---:|---:|
| Ventas presupuestadas | 49,8 | 92,9 |
| Ventas real o proyectadas | 54,0 | 100,1 |
| Margen bruto presupuestado | 4,42 | 11,87 |
| Margen bruto real o proyectado | 2,80 | 9,17 |
| Efecto volumen | +0,37 | +0,92 |
| Efecto mezcla de plazas | +0,08 | +0,54 |
| Efecto tasa de margen | −2,07 | −4,16 |

- **Fórmulas:** volumen = ΔV × margen % del presupuesto; mezcla = Σ V₁ · margen %₀ de cada plaza − V₁ · margen %₀ total; tasa = el resto.
- **Plazas que más se apartan en noviembre a junio:**
  - más venta: Combustibles +8,2 M (el salto del pronóstico de Combustibles sigue en revisión desde la Fase 4), Villa Dolores +1,6 M;
  - menos venta: Granos −4,9 M, Comercios Centro −1,7 M.
- **Cuidado con la columna de meses cerrados.** La v5 ya trae lo real hasta septiembre, pero su apertura por plaza no coincide con el real del panel (Combustibles 3,3 contra 6,8 M). Esa columna no se informa como conclusión hasta revisar cómo abre la v5 los meses reales.

Salida: `datos/fase7/fase7.json` (rangos, PVM y tornado).

## 5. Límites

- **Precio, cantidad y mezcla sólo donde hay cantidades.** El real contra real va por artículo. El presupuesto y la proyección van en USD por plaza: volumen, mezcla y tasa de margen, sin precio.
- **El motor no proyecta margen por plaza.** La tasa de margen de la proyección es la del total.
- **Recargos a clientes:** la venta extra de un escenario trae los recargos de la base (parte de la venta de insumos). Es lo aprendido, no una decisión de crédito.
- **Interfaz:** la grilla editable, el panel de trazado y el tornado en pantalla son de la Fase 8. Las funciones ya responden en menos de un segundo por escenario (8 segundos el tornado completo).

## 6. Decisiones que necesitan tu aprobación

1. **Rangos factibles** de margen y estructura tomados de lo repetible (sin macro) y de días como mínimo y máximo de cada mes en 5 ejercicios. ¿Los dejamos así o preferís percentiles 10–90?
2. **Revisar cómo abre la v5 los meses reales por plaza** antes de usar el real contra presupuesto por plaza.
3. **Pasar a la Fase 8:** la interfaz dentro de la app (grilla de caja y presupuesto con drill-down, EERR, ESP, celdas editables, gráficos con tooltip y drill).
