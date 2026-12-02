# DESAB · costo de capital desde el grafo

Generado 2026-11-30T06:40:49 por `desab.py` con `valuacion/datos/valor_solvencia.json`.

## ¿Reproduce la app?

| Nodo | App | Grafo | Diferencia | OK |
|---|---|---|---|---|
| ku | 0.177237 | 0.177237 | +4.4e-07 | sí |
| ke | 0.180936 | 0.180936 | -6.7e-08 | sí |
| beta_l | 0.594643 | 0.594643 | -2.1e-07 | sí |
| wacc | 0.141304 | 0.141304 | +3.6e-07 | sí |
| ku_real | 0.152460 | 0.152460 | -4.4e-07 | sí |

Regla de elección aplicada: **Riesgo país por la ruta de Pereiro, sin doble conteo; primas de tamaño 3 pp e iliquidez 2 pp en la tasa, sin DLOM aparte.** (Decisión de JPR (13/10/2026), repetida en valuacion/datos/valor_solvencia.json · tasas.mercado.tamano/iliquidez).

## Las dos variantes del riesgo país

| Variante | Ku | Δ Ku | Ke | Δ Ke | WACC | Nota |
|---|---|---|---|---|---|---|
| JPR · Pereiro (1 − R²) + tamaño 3 pp + iliquidez 2 pp | 17,72 % | +0,00 pp | 18,09 % | +0,00 pp | 14,13 % | regla de elección: es la oficial de la app |
| Pereiro sin primas | 12,72 % | -5,00 pp | 13,09 % | -5,00 pp | — | sólo el CAPM híbrido ajustado |
| Damodaran λ = 1 + las mismas primas | 21,25 % | +3,53 pp | 21,82 % | +3,73 pp | 16,74 % | cambia sólo la ruta del riesgo país |
| Damodaran puro: λ = 1, sin primas | 16,25 % | -1,47 pp | 16,82 % | -1,27 pp | 13,24 % | Damodaran no admite la prima de tamaño; la iliquidez la llevaría a un DLOM en el valor (no calculado) |
| Damodaran λ = β (riesgo país proporcional a la beta), sin primas | — | — | 13,06 % | -5,03 pp | — | segunda vía del libro |
| Damodaran puro con el EMBI como spread (648 pb × 1,55) | 17,04 % | -0,68 pp | 17,62 % | -0,48 pp | 13,80 % | mismo spread que usa Pereiro |

**De dónde sale la diferencia.** Ku sin primas = Rf 4,92 % + βu·ERP 2,05 % + riesgo país. Pereiro carga EMBI 6,48 % y corrige la prima por βpaís·(1 − R²) − 1 = -35,4 %: neto 5,75 %. Damodaran carga λ·spread·σ/σ = 1 × 5,97 % × 1,554 = 9,28 %. Diferencia +3,53 pp.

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

Rating sintético: cobertura EBIT/intereses EJ26 = 1,73 → B- (tabla chicas_2000), spread 6,00 %; Kd sintético = Rf + spread país + spread firma = 16,89 % contra el observado 7,55 %.

## Recálculo incremental

embi 0,0648 → 0,107 (dato diario del 20/11/2026, Ámbito; la app lo deja como sensibilidad).

Recalculados (8): ku_pereiro_base, ke_pereiro_base, ku_pereiro, ke_pereiro, ku, ke, ku_real, wacc.

Sin tocar (14): beta_l, crp_damodaran, icr, kdt, we, wd, ku_damodaran_base, ke_damodaran_base, ke_damodaran_beta, spread_firma, ku_damodaran, ke_damodaran, wacc_damodaran, kd_sintetico.

- ku: 17,72 % → 21,94 %
- ke: 18,09 % → 22,31 %
- wacc: 14,13 % → 17,08 %

## Sensibilidad (derivada simbólica de SymPy, en los valores de DESAB)

| Dato | ∂Ku/∂dato | ∂Ke/∂dato | ∂Ku Damodaran/∂dato |
|---|---|---|---|
| T | +0.0000 | -0.0057 | +0.0000 |
| beta_pais | +0.0107 | +0.0137 | +0.0000 |
| beta_u | +0.0285 | +0.0364 | +0.0441 |
| de | +0.0000 | +0.0086 | +0.0000 |
| embi | +1.0000 | +1.0000 | +0.0000 |
| erp | +0.3002 | +0.3840 | +0.4648 |
| ili | +1.0000 | +1.0000 | +0.0000 |
| lam | +0.0000 | +0.0000 | +0.0928 |
| mult_vol | +0.0000 | +0.0000 | +0.0597 |
| r2 | -0.0253 | -0.0324 | +0.0000 |
| rf | +1.0000 | +1.0000 | +1.0000 |
| spread_pais | +0.0000 | +0.0000 | +1.5545 |
| tam | +1.0000 | +1.0000 | +0.0000 |

## Expresiones compuestas

- `ku = beta_pais*beta_u*erp*(1 - r2) + embi + ili + rf + tam`
- `ke = beta_pais*beta_u*erp*(1 - r2)*(de*(1 - T) + 1) + embi + ili + rf + tam`
- `ku_damodaran_base = beta_u*erp + lam*mult_vol*spread_pais + rf`
- `wacc = D*kd*(1 - T)/(D + E) + E*(beta_pais*beta_u*erp*(1 - r2)*(de*(1 - T) + 1) + embi + ili + rf + tam)/(D + E)`

## Traza del Ku

- **crp_damodaran** = `spread*m` (Damodaran) con spread=0.059702, m=1.5545 → 0.092807 · DOC 551 p. 264; DOC 20 p. 190
- **ku_damodaran_base** = `rf + bL*erp + lam*crp` (Damodaran) con rf=0.0492, bL=0.464784, erp=0.0441, lam=1, crp=0.0928065 → 0.162503 · DOC 551 p. 266; DOC 551 p. 311
- **ku_damodaran** = `kb + tam + ili` (JPR sobre Pereiro (SPAM)) con kb=0.162503, tam=0.03, ili=0.02 → 0.212503 · DOC 40 p. 158; Decisión de JPR (13/10/2026): 3 pp + 2 pp en la tasa, sin DLOM aparte
- **ku_pereiro_base** = `rf + rc + bc*bg*erp*(1 - r2)` (Pereiro) con rf=0.0492, rc=0.0648, bc=1.23575, bg=0.464784, erp=0.0441, r2=0.477384 → 0.127237 · DOC 40 p. 134
- **ku_pereiro** = `kb + tam + ili` (JPR sobre Pereiro (SPAM)) con kb=0.127237, tam=0.03, ili=0.02 → 0.177237 · DOC 40 p. 158; Decisión de JPR (13/10/2026): 3 pp + 2 pp en la tasa, sin DLOM aparte
- **ku** = ku_pereiro por la regla JPR.riesgo_pais → 17,7237 %
