# Tabla de verificación · manipulacion · fórmulas contra los ejemplos de los libros

Generada 2026-11-28T22:41:45 por `verificar.py`. 8 fórmulas, todas con control de unidades aprobado.

Resumen: OK: 4 · OK en cadena: 0 · a revisar: 0 · sin ejemplo: 6

| Fórmula | Autor | Ejemplo del libro | Esperado | Resultado | Estado | Cita |
|---|---|---|---|---|---|---|
| `b_probabilidad` | Beneish | corte_178 | 0,0376 | 0,0375 | **OK** | Journal), The Detection of Earnings Manipulation · DOC 2 p. 10 · 0,0376 ↔ −1,78 |
| `b_probabilidad` | Beneish | corte_149 | 0,0685 | 0,0681 | **OK** | Journal), The Detection of Earnings Manipulation · DOC 2 p. 10 · 0,0685 ↔ −1,49 |
| `b_prior` | Beneish | prior_wesml | 0,0069 | 0,0069 | **OK** | Journal), The Detection of Earnings Manipulation · DOC 2 p. 4 · 50/7.231 = 0,0069 |
| `b_prior` | Beneish | prior_probit | 0,0284 | 0,0284 | **OK** | Journal), The Detection of Earnings Manipulation · DOC 2 p. 8 · 50/1.758 |
| `b_cociente_dias` | Beneish | — | — | — | sin ejemplo | Journal), The Detection of Earnings Manipulation · DOC 2 p. 4 |
| `b_gmi` | Beneish | — | — | — | sin ejemplo | Journal), The Detection of Earnings Manipulation · DOC 2 p. 4 |
| `b_cociente` | Beneish | — | — | — | sin ejemplo | Journal), The Detection of Earnings Manipulation · DOC 2 p. 5 |
| `b_sgi` | Beneish | — | — | — | sin ejemplo | Journal), The Detection of Earnings Manipulation · DOC 2 p. 5 |
| `b_tasa` | Beneish | — | — | — | sin ejemplo | Journal), The Detection of Earnings Manipulation · DOC 2 p. 5 |
| `b_mscore` | Beneish | — | — | — | sin ejemplo | Journal), The Detection of Earnings Manipulation · DOC 2 p. 7 · Tabla 3, panel A |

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
