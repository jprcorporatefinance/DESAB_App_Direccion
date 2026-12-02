# DESAB · valor y EVA desde el grafo (Koller)

Generado 2026-11-30T06:40:50 por `desab.py` (EJ26).

## ¿Reproduce la app?

| Nodo | App | Grafo | OK |
|---|---|---|---|
| roic | 0.048084 | 0.048084 | sí |
| roic_rep | 0.039005 | 0.039005 | sí |
| eva | -0.529386 | -0.529386 | sí |
| eva_rep | -1.103217 | -1.103217 | sí |
| cargo_capital | -0.529386 | -0.529386 | sí |
| vt_vp | 4.117301 | 4.117302 | sí |

EVA por ejercicio con el mismo grafo: 14 de 16 iguales a la app. Los que no: EJ11, EJ12, con capital invertido negativo (la app toma EVA = NOPAT, sin cargo por capital; el grafo lo marca con la restricción «capital negativo»).

Valor de continuidad: 9.3096 M USD con el Ku (17,72 %) y 40.1484 con el costo efectivo (5,65 %). VP al Ku: 4.1173.
Reinversión g/RONIC = 0.4978. Con RONIC = Ku el VP del valor de continuidad sería 7.2737; con RONIC 20 %, 7.3790.

## Restricciones

| Restricción | ¿Se enciende? | Mensaje |
|---|---|---|
| Piso Rf + EMBI para tasas de valuación | no |  |
| El WACC efectivo no sirve para descontar | sí | El WACC efectivo queda debajo del piso Rf + EMBI: mide el EVA (¿cubrió lo que pagó?), no el valor. Para valuar se usa el Ku y el subsidio de proveedores va aparte en el APV. |
| Kd debajo del soberano | sí | La empresa se financia por debajo de lo que paga el país. Damodaran lo admite sólo si tiene ingresos en dólares o es más segura que el soberano; hay que poder explicarlo. |
| Iliquidez contada dos veces | no |  |
| Riesgo país sin el depresor (1 − R²) | no |  |
| Prima de tamaño: Damodaran no la admite | sí | Damodaran rechaza la prima por tamaño (error estándar ≈ 2 pp, desaparece desde 1981); la regla JPR la mantiene en 3 pp. Se informa, no bloquea. |
| R² entre 0 y 1 | no |  |
| Lambda razonable | no |  |
| Los pesos suman 1 | no |  |
| Ke mayor que Kd | no |  |
| Kd observado lejos del sintético | sí | El costo de los préstamos reales difiere más de 2 pp del que daría el rating sintético; el sintético es una cota, no reemplaza al observado. |
| Cobertura en zona de default | no |  |
| Z″ en grado B o peor | no |  |
| El Z″ repetible cae de grado | sí | Sin las rentas de la macro (EBIT repetible), el grado equivalente baja: parte de la solvencia informada no es repetible. |
| Merton con el activo contable | sí | Merton pide el valor de mercado de los activos y su volatilidad, despejados de la acción; DESAB no cotiza y la app usa el activo contable con σ supuesta 24,5 %. La PD es una referencia, no una EDF calibrada. |
| PD de Merton mayor a 10 % | sí | La probabilidad de default neutral al riesgo a un año supera 10 %: los activos están a menos de 1,3 desvíos de la deuda. |
| Dos tasas libres de riesgo | sí | Merton usa una tasa libre de riesgo distinta de la del costo de capital: al unir los grafos aparecen dos Rf. Conviene que sea un solo nodo. |
| Altman y Merton muy distintos | sí | La PD a un año de Merton y la de Altman (por el grado) difieren en más de 5 pp: una mira el balance, la otra la volatilidad; hay que explicar cuál se usa para qué. |
| Kd de Merton contra el observado | no |  |
| g menor que la tasa | no |  |
| g no mayor que Rf | no |  |
| Crecer destruye valor | sí | Con RONIC menor que el costo del capital empleado, cada peso reinvertido para crecer rinde menos de lo que cuesta: crecer destruye valor. (Hasta el 29/11/2026 se comparaba con el Ku, que es la tasa para valuar, no la vara del RONIC: regla M2.) |
| Reinversión mayor al NOPAT | no |  |
| EVA negativo | sí | El ROIC no cubre el costo efectivo del capital: el año destruyó valor. |
| EVA repetible peor que el informado | sí | Sin las rentas de la macro (tenencia, remedición, intereses en pesos), el EVA es peor: parte del resultado no se repite. |
| Capital invertido negativo | no |  |
