# Tabla de verificación · deuda · fórmulas contra los ejemplos de los libros

Generada 2026-11-28T22:35:24 por `verificar.py`. 15 fórmulas, todas con control de unidades aprobado.

Resumen: OK: 15 · OK en cadena: 0 · a revisar: 0 · sin ejemplo: 5

| Fórmula | Autor | Ejemplo del libro | Esperado | Resultado | Estado | Cita |
|---|---|---|---|---|---|---|
| `d_servicio_anual` | Donaldson | d01_10a | 140000,0000 | 140000,0000 | **OK** | Donaldson, Corporate Debt Capacity · DOC 38 p. 127 · 140.000 a 10 años |
| `d_servicio_anual` | Donaldson | d01_20a | 90000,0000 | 90000,0000 | **OK** | Donaldson, Corporate Debt Capacity · DOC 38 p. 128 · 90.000 a 20 años |
| `d_covenant` | Donaldson | d02 | 0,3600 | 0,3636 | **OK** | Donaldson, Corporate Debt Capacity · DOC 38 p. 137 · 275 % equivale a 36 % |
| `d_caja_recesion` | Donaldson | compania_a_fila1 | -3,4700 | -3,4700 | **OK** | Donaldson, Corporate Debt Capacity · DOC 38 p. 217 · Exhibit 8, Compañía «A», fila 1: −3,47 |
| `d_caja_recesion` | Donaldson | compania_a_fila10 | 22,0000 | 22,0000 | **OK** | Donaldson, Corporate Debt Capacity · DOC 38 p. 217 · Exhibit 8, fila 10: 22,00 |
| `v_bayes` | van Frederikslust | bayes_z2 | 0,4540 | 0,4552 | **OK** | Frederikslust, Predictability of Corporate Failure · DOC 39 p. 87 · Tabla 7.4, puntaje bajo el corte: 0,454 |
| `v_bayes` | van Frederikslust | bayes_z1 | 0,0070 | 0,0062 | **OK** | Frederikslust, Predictability of Corporate Failure · DOC 39 p. 87 · Tabla 7.4, puntaje sobre el corte: 0,007 |
| `v_razon_verosimilitud` | van Frederikslust | lr_z2 | 16,0000 | 15,8750 | **OK** | Frederikslust, Predictability of Corporate Failure · DOC 39 p. 92 · razón de verosimilitud 16 |
| `v_valor_critico` | van Frederikslust | critico_5 | 3,8000 | 3,8000 | **OK** | Frederikslust, Predictability of Corporate Failure · DOC 39 p. 92 · 95/5 × 1/5 = 3,8 |
| `v_valor_critico` | van Frederikslust | critico_2 | 9,8000 | 9,8000 | **OK** | Frederikslust, Predictability of Corporate Failure · DOC 39 p. 92 · Tabla 7.7: 9,8 |
| `v_valor_critico` | van Frederikslust | critico_1 | 19,8000 | 19,8000 | **OK** | Frederikslust, Predictability of Corporate Failure · DOC 39 p. 92 · Tabla 7.7: 19,8 |
| `v_razon_perdidas` | van Frederikslust | perdidas_ej | 0,0185 | 0,0185 | **OK** | Frederikslust, Predictability of Corporate Failure · DOC 39 p. 98 · C21 = 2.000 y C12 = 108.000 |
| `v_perdida_sin_info` | van Frederikslust | sin_info | 1,9000 | 1,9000 | **OK** | Frederikslust, Predictability of Corporate Failure · DOC 39 p. 99 · 1,9 mil |
| `v_perdida_modelo` | van Frederikslust | con_modelo | 0,7540 | 0,7540 | **OK** | Frederikslust, Predictability of Corporate Failure · DOC 39 p. 99 · E(L_D) = 0,754 mil |
| `v_valor_info` | van Frederikslust | voi | 1,1500 | 1,1460 | **OK** | Frederikslust, Predictability of Corporate Failure · DOC 39 p. 99 · 1,9 − 0,754 = 1,15 mil |
| `d_servicio_recesion` | Donaldson (app) | — | — | — | sin ejemplo | Donaldson, Corporate Debt Capacity · DOC 38 p. 245 |
| `d_techo` | Donaldson (app) | — | — | — | sin ejemplo | Donaldson, Corporate Debt Capacity · DOC 38 p. 245 |
| `v_discriminante` | van Frederikslust | — | — | — | sin ejemplo | Frederikslust, Predictability of Corporate Failure · DOC 39 p. 57 · ec. 4.5 y Tabla 4.3 |
| `v_cobertura_interna` | van Frederikslust | — | — | — | sin ejemplo | Frederikslust, Predictability of Corporate Failure · DOC 39 p. 46 |
| `v_rent_patrimonio` | van Frederikslust | — | — | — | sin ejemplo | Frederikslust, Predictability of Corporate Failure · DOC 39 p. 50 |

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
