# Tabla de verificación · cfroi · fórmulas contra los ejemplos de los libros

Generada 2026-11-28T22:29:18 por `verificar.py`. 9 fórmulas, todas con control de unidades aprobado.

Resumen: OK: 16 · OK en cadena: 0 · a revisar: 1 · sin ejemplo: 3

| Fórmula | Autor | Ejemplo del libro | Esperado | Resultado | Estado | Cita |
|---|---|---|---|---|---|---|
| `m_cfroi_tir` | Madden | firma_modelo_proyecto | 20 % | 20,0 % | **OK** | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 530 p. 8 · Fig. 3.6: proyecto de 100 con flujos de 42 → 20 % |
| `m_cfroi_tir` | Madden | firma_modelo_anio4 | 20,0 % | 19,98 % | **OK** | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 530 p. 16 · Fig. 3.15: CFROI de la firma, año 4 = 20,0 % |
| `m_cfroi_tir` | Madden | hershey_1993 | 9,2 % | 9,20 % | **OK** | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 130 · Hershey 1993: 9,2 % |
| `m_cfroi_tir` | Madden | donaldson_c1 | 10,7 % | 10,72 % | **OK** | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 197 · Fig. 7.10: C+1 = 10,7 % |
| `m_cfroi_tir` | Madden | donaldson_c2 | 10,2 % | 10,19 % | **OK** | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 197 · Fig. 7.10: C+2 = 10,2 % |
| `m_cfroi_tir` | Madden | donaldson_c3 | 9,7 % | 9,73 % | **OK** | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 197 · Fig. 7.10: C+3 = 9,7 % |
| `m_cfroi_tir` | Madden | donaldson_c3_boy | 11,0 % | 11,04 % | **OK** | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 197 · Fig. 7.10: C+3 con activos al inicio del año = 11,0 % |
| `m_vida` | Madden | hershey_vida | 18,2000 | 18,2024 | **OK** | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 133 · Fig. 5.5: 18,20 → 18 años |
| `m_fade_n` | Madden | fade_empirico | 9 % | 9,0 % | **OK** | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 111 · de 11 % pierde 40 % del diferencial en cuatro años: 9 % |
| `m_fade_n` | Madden | fade_holt_c6 | 8,5 % | 8,47 % | **OK** | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 199 · Fig. 7.12: C+6 = 8,5 % |
| `m_fade_n` | Madden | fade_holt_c8 | 8,0 % | 8,00 % | **OK** | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 199 · Fig. 7.12: C+8 = 8,0 % |
| `m_suma_valor` | Madden | donaldson_valor | 1092,0000 | 1092,0000 | **OK** | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 200 · Fig. 7.13: 642 + 450 = 1.092 |
| `m_pct_future` | Madden | agregado_usa_2000 | 0,3500 | 0,3468 | **OK** | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 166 · agregado EE.UU.: 35 % |
| `m_pct_future` | Madden | maquinaria | 0,1700 | 0,1690 | **OK** | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 170 · maquinaria: 17 % |
| `m_pct_future` | Madden | donaldson_pct | 0,4500 | 0,4509 | **OK** | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 264 · nota 7: Donaldson 45 % |
| `m_pct_future` | Madden | dover_pct | 0,4800 | 0,4878 | **a revisar** | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 165 · Fig. 6.1: Dover 48 % |
| `m_deuda_sostenible` | Madden | sostenible_ej | 0,0750 | 0,0750 | **OK** | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 190 · ΔD = 0,25 × 0,30 = 0,075 |
| `m_g_sostenible` | Madden | — | — | — | sin ejemplo | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 189 · Fig. 7.6 |
| `m_spread` | Madden | — | — | — | sin ejemplo | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 110 |
| `m_valor_creado` | Madden | — | — | — | sin ejemplo | (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 237 · cap. 8: ingreso residual con CFROI |

## Casos que no dan con los datos impresos

- **dover_pct** (a revisar): el libro dice 0,4800, la fórmula da 0,4878. (HOLT), CFROI Valuation: A Total System Approach to Valuing the Firm · DOC 27 p. 165 · Fig. 6.1: Dover 48 %.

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
