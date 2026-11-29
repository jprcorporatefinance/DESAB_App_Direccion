# Tabla de verificación · costo capital · fórmulas contra los ejemplos de los libros

Generada 2026-11-28T22:00:22 por `verificar.py`. 26 fórmulas, todas con control de unidades aprobado.

Resumen: OK: 45 · OK en cadena: 1 · a revisar: 3 · sin ejemplo: 2

| Fórmula | Autor | Ejemplo del libro | Esperado | Resultado | Estado | Cita |
|---|---|---|---|---|---|---|
| `hamada_reapalancar` | Pereiro y Damodaran | pereiro_ej34_relever | 0,6600 | 0,6560 | **OK** | Pereiro, Valuation of Companies in Emerging Markets · DOC 40 p. 147 · Ejemplo 3.4: 0,40 × [1 + (1 − 0,36) × 1] = 0,66 |
| `hamada_reapalancar` | Pereiro y Damodaran | pereiro_ej35_relever | 0,6400 | 0,6427 | **OK** | Pereiro, Valuation of Companies in Emerging Markets · DOC 40 p. 148 · Ejemplo 3.5: 0,3919 × 1,64 = 0,64 |
| `hamada_reapalancar` | Pereiro y Damodaran | embraer_bL | 0,8800 | 0,8829 | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 311 · Illustration 8.10: Embraer 0,75 × [1 + 0,66 × 0,2684] = 0,88 |
| `hamada_reapalancar` | Pereiro y Damodaran | embraer_bL_deuda_neta | 0,6950 | 0,6947 | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 324 · Illustration 8.18: deuda neta negativa, 0,695 |
| `hamada_desapalancar` | Pereiro y Damodaran | pereiro_ej34_unlever | 0,4000 | 0,3994 | **OK** | Pereiro, Valuation of Companies in Emerging Markets · DOC 40 p. 147 · Ejemplo 3.4: Molinos 0,55 / [1 + 0,65 × 0,58] = 0,40 |
| `beta_ponderada_capitalizacion` | Pereiro | pereiro_ej35_sector | 0,3919 | 0,3919 | **OK** | Pereiro, Valuation of Companies in Emerging Markets · DOC 40 p. 148 · Ejemplo 3.5: sector alimentos, 0,3919 |
| `capm_global` | Pereiro | qds_ke_global | 8,2 % | 8,24 % | **OK** | Pereiro, Valuation of Companies in Emerging Markets · DOC 40 p. 242 · Químicos del Sur: 8,2 % |
| `capm_local` | Pereiro | qds_ke_local | 17,8 % | 17,80 % | **OK** | Pereiro, Valuation of Companies in Emerging Markets · DOC 40 p. 242 · Químicos del Sur: 17,8 % |
| `capm_local_ajustado` | Pereiro | qds_ke_local_aj | 16,0 % | 15,98 % | **OK** | Pereiro, Valuation of Companies in Emerging Markets · DOC 40 p. 242 · Químicos del Sur: (1 − R²) empresa 0,67 → 16,0 % |
| `capm_hibrido_ajustado` | Pereiro | qds_ke_hibrido | 13,5 % | 13,50 % | **OK** | Pereiro, Valuation of Companies in Emerging Markets · DOC 40 p. 242 · Químicos del Sur: 6,6 + 5,7 + 0,91 × 0,59 × 4,0 × 0,56 = 13,5 % |
| `capm_con_prima_tamano` | Damodaran (la describe y la rechaza) | dam_small_cap | 12,7 % | 12,70 % | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 312 · 4,5 % + 1,2 × 4,25 % + 3,1 % = 12,7 % |
| `ajuste_no_sistematico_multiplicativo` | Pereiro | pereiro_spam_044 | 0,4400 | 0,4397 | **OK** | Pereiro, Valuation of Companies in Emerging Markets · DOC 40 p. 158 · (1 − 34,9 %)(1 + 38,7 %)(1 − 51,3 %) = 44 % |
| `multiplicador_volatilidad` | Damodaran | brasil_2024_mult | 1,2170 | 1,2170 | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 264 |
| `crp_spread_volatilidad` | Damodaran | brasil_2024_crp | 3,99 % | 3,992 % | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 264 · 3,28 % × 16,21/13,32 = 3,99 % |
| `crp_spread_volatilidad` | Damodaran | brasil_2008_crp | 4,43 % | 4,425 % | **OK** | Damodaran, The Dark Side of Valuation (2.ª ed.) · DOC 20 p. 190 · 2,15 % × 25,83/12,55 = 4,43 % |
| `crp_spread_volatilidad` | Damodaran | embraer_crp | 3,66 % | 3,660 % | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 311 · 2,00 % × 1,83 = 3,66 % |
| `erp_volatilidad_relativa` | Damodaran | brasil_2008_erp_rel | 8,10 % | 8,103 % | **OK** | Damodaran, The Dark Side of Valuation (2.ª ed.) · DOC 20 p. 190 · 4,79 % × 25,83/15,27 = 8,10 % |
| `crp_por_diferencia` | Damodaran | brasil_2008_crp_dif | 3,31 % | 3,313 % | **OK** | Damodaran, The Dark Side of Valuation (2.ª ed.) · DOC 20 p. 190 · 8,10 % − 4,79 % = 3,31 % |
| `ke_damodaran_lambda` | Damodaran | embraer_ke_lambda | 8,31 % | 8,308 % | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 311 · 3,8 % + 0,88 × 4 % + 0,27 × 3,66 % = 8,31 % |
| `ke_damodaran_lambda` | Damodaran | embraer_ke_lambda_reales | 12,51 % | 12,508 % | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 312 · Rf en reales 8 % → 12,51 % |
| `ke_damodaran_lambda` | Damodaran | embraer_ke_lambda_real | 6,01 % | 6,008 % | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 312 · TIPS 1,5 % → 6,01 % |
| `ke_damodaran_lambda` | Damodaran | petrobras_ke_lambda | 9,68 % | 9,675 % | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 266 · 4 % + 0,80 × 4,60 % + 0,50 × 3,99 % = 9,68 % |
| `ke_damodaran_lambda` | Damodaran | embraer_ke_deuda_neta | 7,57 % | 7,567 % | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 325 · 3,8 % + 0,695 × 4 % + 0,27 × 3,66 % = 7,57 % |
| `ke_damodaran_beta` | Damodaran | embraer_ke_beta | 10,54 % | 10,541 % | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 311 · 3,8 % + 0,88 × (4,00 % + 3,66 %) = 10,54 % |
| `ke_damodaran_beta` | Damodaran | petrobras_ke_beta | 10,87 % | 10,872 % | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 265 · 4 % + 0,80 × (4,60 % + 3,99 %) = 10,87 % |
| `ke_damodaran_igual` | Damodaran | petrobras_ke_igual | 11,67 % | 11,670 % | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 265 · 4 % + 0,80 × 4,60 % + 3,99 % = 11,67 % |
| `lambda_ingresos` | Damodaran | embraer_lambda_ingresos | 0,1500 | 0,1500 | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 308 · 0,09 / 0,60 = 0,15 |
| `fisher_moneda` | Damodaran | petrobras_ke_reales | 16,05 % | 16,049 % | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 265 · 1,1167 × 1,06/1,02 − 1 = 16,05 % |
| `fisher_moneda` | Damodaran | embraer_ke_reales_fisher | 12,56 % | 12,556 % | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 311 · 1,083 × 1,06/1,02 − 1 = 12,56 % |
| `peso_capital` | Damodaran | embraer_we | 0,8137 | 0,8137 | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 324 |
| `peso_capital` | Damodaran | embraer_wd | 0,1863 | 0,1863 | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 324 |
| `wacc` | Damodaran y Pereiro | embraer_wacc | 7,66 % | 7,660 % | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 324 · Illustration 8.18: 7,66 % |
| `fisher_moneda` | Damodaran | embraer_wacc_reales | 11,88 % | 11,882 % | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 324 · 1,0766 × 1,06/1,02 − 1 = 11,88 % |
| `cobertura_intereses` | Damodaran | embraer_icr | 2,9900 | 2,9943 | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 317 · 527 / 176 = 2,99 |
| `cobertura_intereses` | Damodaran | acf_privada_icr | 3,3300 | 3,3333 | **OK** | Damodaran, Applied Corporate Finance: A User's Manual · DOC 1289 p. 196 · 10 / 3 = 3,33 |
| `rating_sintetico` | Damodaran | acf_privada_rating | 2,50 % BB | 2,500 % BB | **OK** | Damodaran, Applied Corporate Finance: A User's Manual · DOC 1289 p. 196 · cobertura 3,33 → BB, 2,50 % |
| `rating_sintetico` | Damodaran | embraer_rating |  BBB | 1,470 % BBB | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 317 · cobertura 2,99 → BBB |
| `kd_damodaran` | Damodaran | embraer_kd | 7,30 % | 7,300 % | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 317 · 3,8 % + 2,00 % + 1,50 % = 7,30 % |
| `kd_despues_impuestos` | Damodaran y Pereiro | embraer_kdt | 4,82 % | 4,818 % | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 317 · 7,30 % × 0,66 = 4,82 % |
| `kd_despues_impuestos` | Damodaran y Pereiro | microsoft_kdt | 3,82 % | 3,817 % | **OK** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 316 · 5,09 % × 0,75 = 3,82 % |
| `kd_despues_impuestos` | Damodaran y Pereiro | qds_kdt | 7,8 % | 7,80 % | **OK** | Pereiro, Valuation of Companies in Emerging Markets · DOC 40 p. 242 |
| `peso_capital` | Damodaran | embraer_we_neta | 1,1257 | 1,1258 | **a revisar** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 325 · 112,57 % |
| `peso_capital` | Damodaran | embraer_wd_neta | -0,1257 | -0,1258 | **a revisar** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 325 · −12,57 % |
| `wacc` | Damodaran y Pereiro | embraer_wacc_deuda_neta | 7,91 % | 7,916 % (en cadena 7,913 %) | **OK en cadena** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 325 · 7,57 % × 1,1257 + 4,82 % × (−0,1257) = 7,91 % |
| `wacc` | Damodaran y Pereiro | microsoft_wacc | 10,65 % | 10,673 % | **a revisar** | Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 324 · Illustration 8.17: 10,89 % × 0,9693 + 3,82 % × 0,0307 = 10,65 % |
| `wacc` | Damodaran y Pereiro | qds_wacc_hibrido | 10,5 % | 10,46 % | **OK** | Pereiro, Valuation of Companies in Emerging Markets · DOC 40 p. 242 · Exhibit 4.21: 10,5 % |
| `wacc` | Damodaran y Pereiro | qds_wacc_global | 7,3 % | 7,31 % | **OK** | Pereiro, Valuation of Companies in Emerging Markets · DOC 40 p. 242 · Exhibit 4.21: 7,3 % |
| `wacc` | Damodaran y Pereiro | qds_wacc_local | 13,0 % | 13,02 % | **OK** | Pereiro, Valuation of Companies in Emerging Markets · DOC 40 p. 242 · Exhibit 4.21: 13,0 % |
| `wacc` | Damodaran y Pereiro | qds_wacc_local_aj | 11,9 % | 11,94 % | **OK** | Pereiro, Valuation of Companies in Emerging Markets · DOC 40 p. 242 · Exhibit 4.21: 11,9 % |
| `primas_en_tasa` | JPR sobre Pereiro (SPAM) | — | — | — | sin ejemplo | Pereiro, Valuation of Companies in Emerging Markets · DOC 40 p. 158 · SPAM: tamaño e iliquidez como riesgo no sistemático |
| `pereiro_spread_soberano` | Pereiro | — | — | — | sin ejemplo | Pereiro, Valuation of Companies in Emerging Markets · DOC 40 p. 143 · ec. 3.15 y 3.16 |

## Casos que no dan con los datos impresos

- **embraer_we_neta** (a revisar): el libro dice 1,1257, la fórmula da 1,1258. Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 325 · 112,57 %.
- **embraer_wd_neta** (a revisar): el libro dice -0,1257, la fórmula da -0,1258. Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 325 · −12,57 %.
- **embraer_wacc_deuda_neta** (OK en cadena): el libro dice 7,91 %, la fórmula da 7,916 % y en cadena 7,913 %. Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 325 · 7,57 % × 1,1257 + 4,82 % × (−0,1257) = 7,91 %.
- **microsoft_wacc** (a revisar): el libro dice 10,65 %, la fórmula da 10,673 %. Damodaran, Investment Valuation (4.ª ed.) · DOC 551 p. 324 · Illustration 8.17: 10,89 % × 0,9693 + 3,82 % × 0,0307 = 10,65 %.

## Control de unidades

| Prueba | Esperado | Resultado | OK | Mensaje |
|---|---|---|---|---|
| tasa + veces | rechazar | rechazó | sí | suma de unidades distintas: adimensional + tasa en «DE + ke» |
| monto + días | rechazar | rechazó | sí | suma de unidades distintas: dia + USD en «dias + ventas» |
| 1 + tasa sin declararlo factor | rechazar | rechazó | sí | número puro sumado a tasa en «k + 1» |
| salida declarada mal (cobertura como tasa) | rechazar | rechazó | sí | mala4: da adimensional y la ficha dice tasa (tasa) |
| capital de trabajo sin pasar días a años | rechazar | rechazó | sí | suma de unidades distintas: USD + dia·USD en «dias*ventas + stock» |
| capital de trabajo con días/365 | aceptar | aceptó | sí |  |
| Ku cargado en puntos | rechazar | rechazó | sí | «ku» = 17.72: una tasa en tanto por uno no pasa de 1; ¿se cargó en puntos (% como número)? |
| R² cargado en % | rechazar | rechazó | sí | «r2» = 47.7: una proporción va entre 0 y 1 |
| Ku en tanto por uno | aceptar | aceptó | sí |  |
