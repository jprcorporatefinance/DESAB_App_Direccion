# DESAB · solvencia desde el grafo (Altman y Merton)

Generado 2026-11-28T22:43:16 por `desab.py` con `valuacion/datos/valor_solvencia.json` (EJ26).

## ¿Reproduce la app?

| Nodo | App | Grafo | OK |
|---|---|---|---|
| x1 | 0.119420 | 0.119420 | sí |
| x2 | 0.187367 | 0.187367 | sí |
| x3 | 0.037473 | 0.037473 | sí |
| x4 | 0.230568 | 0.230568 | sí |
| z2 | 5.138127 | 5.138127 | sí |
| z2_rep | 4.940924 | 4.940924 | sí |
| bre | BB- | BB- | sí |
| bre_rep | B+ | B+ | sí |
| pd1_altman | 0.009100 | 0.009100 | sí |
| pd5_altman | 0.106700 | 0.106700 | sí |
| dd_merton | 0.895769 | 0.895769 | sí |
| pd_merton | 0.185188 | 0.185188 | sí |

Sensibilidad a σ (la de la app):

| σ | DD app | DD grafo | PD app | PD grafo | spread | Kd Merton |
|---|---|---|---|---|---|---|
| 0.150 | 1.5882 | 1.5882 | 5,61 % | 5,61 % | 0,34 % | 5,26 % |
| 0.245 | 0.8958 | 0.8958 | 18,52 % | 18,52 % | 2,25 % | 7,17 % |
| 0.350 | 0.5378 | 0.5378 | 29,54 % | 29,54 % | 5,65 % | 10,57 % |

## Cuatro vías para el Kd

| Vía | Kd | Detalle |
|---|---|---|
| Observado (préstamos reales, regla JPR.kd) | 7,55 % | 6,53 % ÷ (1 − 13,5 % a tasa 0) |
| Rating sintético por cobertura (Damodaran) | 16,89 % | cobertura 1,73 → B-, spread 6,00 % + país 5,97 % |
| Grado de Altman (Z″ → BRE → spread de Damodaran) | 14,14 % | Z″ 5,14 → BB- → B+ 3,25 % + país 5,97 % |
| Merton (spread estructural) | 7,17 % | Rf 4,92 % + spread 2,25 % (DD 0,90, σ 24,5 %) |

Merton con el Rf del costo de capital (4,92 %) en vez del 4,20 % de la app: DD 0.9252, PD 17,74 %, spread 2,13 %.

## Restricciones

| Restricción | Tipo | ¿Se viola? | Mensaje |
|---|---|---|---|
| Piso Rf + EMBI para tasas de valuación | error | no |  |
| El WACC efectivo no sirve para descontar | advertencia | sí | El WACC efectivo queda debajo del piso Rf + EMBI: mide el EVA (¿cubrió lo que pagó?), no el valor. Para valuar se usa el Ku y el subsidio de proveedores va aparte en el APV. |
| Kd debajo del soberano | advertencia | sí | La empresa se financia por debajo de lo que paga el país. Damodaran lo admite sólo si tiene ingresos en dólares o es más segura que el soberano; hay que poder explicarlo. |
| Iliquidez contada dos veces | error | no |  |
| Riesgo país sin el depresor (1 − R²) | error | no |  |
| Prima de tamaño: Damodaran no la admite | escuela | sí | Damodaran rechaza la prima por tamaño (error estándar ≈ 2 pp, desaparece desde 1981); la regla JPR la mantiene en 3 pp. Se informa, no bloquea. |
| R² entre 0 y 1 | error | no |  |
| Lambda razonable | advertencia | no |  |
| Los pesos suman 1 | advertencia | no |  |
| Ke mayor que Kd | error | no |  |
| Kd observado lejos del sintético | advertencia | sí | El costo de los préstamos reales difiere más de 2 pp del que daría el rating sintético; el sintético es una cota, no reemplaza al observado. |
| Cobertura en zona de default | advertencia | no |  |
| Z″ en grado B o peor | advertencia | no |  |
| El Z″ repetible cae de grado | advertencia | sí | Sin las rentas de la macro (EBIT repetible), el grado equivalente baja: parte de la solvencia informada no es repetible. |
| Merton con el activo contable | escuela | sí | Merton pide el valor de mercado de los activos y su volatilidad, despejados de la acción; DESAB no cotiza y la app usa el activo contable con σ supuesta 24,5 %. La PD es una referencia, no una EDF calibrada. |
| PD de Merton mayor a 10 % | advertencia | sí | La probabilidad de default neutral al riesgo a un año supera 10 %: los activos están a menos de 1,3 desvíos de la deuda. |
| Dos tasas libres de riesgo | advertencia | sí | Merton usa una tasa libre de riesgo distinta de la del costo de capital: al unir los grafos aparecen dos Rf. Conviene que sea un solo nodo. |
| Altman y Merton muy distintos | advertencia | sí | La PD a un año de Merton y la de Altman (por el grado) difieren en más de 5 pp: una mira el balance, la otra la volatilidad; hay que explicar cuál se usa para qué. |
| Kd de Merton contra el observado | advertencia | no |  |

## Recálculo incremental

ebit 2.5187 → 0.5463 (el repetible): recalculados 11 nodos (icr, x3, spread_firma, z2, kd_sintetico, bre, bre_cercano, pd1_altman, pd5_altman, spread_altman, kd_altman).

- ebit: 2.518700 → 0.546259
- icr: 1.732733 → 0.375797
- x3: 0.037473 → 0.008127
- spread_firma: 0.060000 → 0.200000
- z2: 5.138127 → 4.940924
- kd_sintetico: 0.168902 → 0.308902
- bre: BB- → B+
- pd1_altman: 0.009100 → 0.028500
- pd5_altman: 0.106700 → 0.279900

## Expresiones compuestas

- `dd_merton = (plazo*(r_merton - sigma**2/2) + log(ta/pasivo))/(sqrt(plazo)*sigma)`
- `pd_merton = 1/2 - erf(sqrt(2)*(plazo*(r_merton - sigma**2/2) + log(ta/pasivo))/(2*sqrt(plazo)*sigma))/2`
- `z2 = 6.72*ebit/ta + 3.26*pn/ta + 3.25 + 6.56*(-bu + pn)/ta + 1.05*pn/pasivo`
