# Tabla de verificación · finanzas · fórmulas contra los ejemplos de los libros

Generada 2026-11-28T22:41:45 por `verificar.py`. 9 fórmulas, todas con control de unidades aprobado.

Resumen: OK: 13 · OK en cadena: 0 · a revisar: 0 · sin ejemplo: 0

| Fórmula | Autor | Ejemplo del libro | Esperado | Resultado | Estado | Cita |
|---|---|---|---|---|---|---|
| `a_ciclo_caja` | Asquith y Weiss | pipes_ccc | 79,0000 | 79,0000 | **OK** | Weiss, Lessons in Corporate Finance · DOC 8 p. 42 · PIPES: 90 + 35 − 46 = 79 días |
| `a_g_sostenible` | Asquith y Weiss | g_20_50 | 0,1000 | 0,1000 | **OK** | Weiss, Lessons in Corporate Finance · DOC 8 p. 101 · 20 % × 50 % = 10 % |
| `a_g_sostenible` | Asquith y Weiss | att_g | 0,0498 | 0,0498 | **OK** | Weiss, Lessons in Corporate Finance · DOC 8 p. 188 · AT&T: 13,1 % × (1 − 0,62) = 4,98 % |
| `a_cobertura` | Asquith y Weiss | att_cobertura | 5,6900 | 5,6907 | **OK** | Weiss, Lessons in Corporate Finance · DOC 8 p. 216 · AT&T 1984: 5,69 veces |
| `a_cobertura` | Asquith y Weiss | pipes_tie | 4,7400 | 4,7353 | **OK** | Weiss, Lessons in Corporate Finance · DOC 8 p. 36 · PIPES: TIE 474 % |
| `a_colateral` | Asquith y Weiss | pipes_colateral | 874,0000 | 873,8000 | **OK** | Weiss, Lessons in Corporate Finance · DOC 8 p. 63 · PIPES 2013: 874 |
| `a_cobertura_colateral` | Asquith y Weiss | pipes_col_prestamo | 1,5700 | 1,5688 | **OK** | Weiss, Lessons in Corporate Finance · DOC 8 p. 63 · colateral / préstamo 157 % |
| `a_cobertura_colateral` | Asquith y Weiss | pipes_col_deuda | 1,3500 | 1,3505 | **OK** | Weiss, Lessons in Corporate Finance · DOC 8 p. 63 · colateral / deuda total 135 % |
| `a_saldo_dias` | Asquith y Weiss | pipes_creditos | 211,0000 | 211,0011 | **OK** | Weiss, Lessons in Corporate Finance · DOC 8 p. 39 · 211 / (2.200 / 365) = 35,01 días |
| `a_beta_u` | Asquith y Weiss | sungreen_bu1 | 1,1000 | 1,1040 | **OK** | Weiss, Lessons in Corporate Finance · DOC 8 p. 347 · 1,38 × 3,2/4 = 1,10 |
| `a_beta_u` | Asquith y Weiss | sungreen_bu2 | 1,1600 | 1,1625 | **OK** | Weiss, Lessons in Corporate Finance · DOC 8 p. 347 · 1,16 |
| `a_ke` | Asquith y Weiss | sungreen_ke | 12,64 % | 12,640 % | **OK** | Weiss, Lessons in Corporate Finance · DOC 8 p. 350 · 3,88 % + 1,46 × 6 % = 12,64 % |
| `a_wacc` | Asquith y Weiss | sungreen_wacc | 10,69 % | 10,688 % | **OK** | Weiss, Lessons in Corporate Finance · DOC 8 p. 351 · 10,69 % |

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
