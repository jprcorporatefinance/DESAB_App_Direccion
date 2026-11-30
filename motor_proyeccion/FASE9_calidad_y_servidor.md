# Motor de proyección integrada · Fase 9: calidad, documentación y pase al servidor

*30/11/2026 · Equipo JPR · cifras en USD; EJ = julio a junio; datos reales hasta octubre de 2026*

## 1. Conclusión

- **Las seis pruebas automáticas pasan** (`pruebas_fase9.py`, corrida del 30/11/2026, 6 de 6). Cubren la identidad contable, la caja contra los bancos, las sumas jerárquicas, la coherencia temporal, la propagación de un cambio y el backtest.
- **Las pruebas encontraron un error real en la grilla de saldos por banco, y quedó corregido.**
  - Una cuenta que queda en cero no tiene renglón ese día.
  - La grilla tomaba el último renglón que esa cuenta tenía en el período, con un saldo ya viejo.
  - Resultado: julio de 2027 mostraba 4,17 M en bancos cuando el disponible del flujo era 2,95 M.
  - Ahora coinciden a la misma fecha, con una diferencia máxima de 0,18 USD.
- **Documentación entregada:**
  - manual técnico;
  - manual de usuario;
  - nota metodológica, con cada modelo, relación y fórmula;
  - guía de instalación en el servidor (`INSTALACION.md`, §2 bis).
- **Empaquetado: Docker, en la misma imagen de la plataforma.** El motor lleva su propio entorno y se suma un servicio `motor-noche` que corre todas las noches. Toda la configuración va por `.env`.
- **Hay cuatro cosas que todavía no están probadas en el servidor del cliente** (sección 5).

## 2. Pruebas automáticas

Se corren con `motor_proyeccion\.venv\Scripts\python.exe -X utf8 -m motor_proyeccion.pruebas_fase9`. El programa sale con código 1 si alguna falla. El detalle queda en `datos/pruebas_fase9.json`. Corren solas cada noche, al final de `noche.py`.

| # | Prueba | Regla | Resultado (30/11/2026) |
|---|---|---|---|
| 1 | Identidad contable | Activo − pasivo − patrimonio = 0 en cada mes proyectado, con tolerancia de 1 USD, en la base y en un escenario (venta y días de cobro). En lo real se acepta un residuo menor a 50.000 USD: son asientos que Clarion parte entre dos meses y el acumulado vuelve a cero (Fase 3). | Proyectado: 0 USD. Real: máximo 41.627 USD. 28 meses. **Pasa** |
| 2 | Caja contra bancos | El disponible del flujo y la suma de los saldos por banco tienen que coincidir a la misma fecha, con tolerancia de 5.000 USD. En lo real se comparan los meses que terminan en día hábil; en lo proyectado, todos. | 22 meses comparados, diferencia máxima 0,18 USD. **Pasa** (después de la corrección de la sección 3) |
| 3 | Sumas jerárquicas | El total tiene que ser igual a la suma de los rubros, de las plazas y de las celdas plaza × rubro, con tolerancia de 1 USD. Se controla en el pronóstico (media reconciliada por MinT) y en la grilla editable, en la base y en un escenario. | Pronóstico: 0,00000007 USD. Grilla: 0,02 USD. **Pasa** |
| 4 | Coherencia temporal | Los meses proyectados no tienen huecos y empiezan en el mes siguiente al último real. La variación del disponible es igual al flujo del mes. El control del puente económico-financiero da 0. | Proyección de nov-26 a oct-27, contigua. Diferencia máxima 0,01 USD; puente 0,01 USD. **Pasa** |
| 5 | Propagación | Se suma 1 M USD de venta en marzo de 2027. Las hojas tienen que subir exactamente 1 M. El estado de resultados del mes tiene que moverse lo que dice el reparto de la Fase 5. El trazado tiene que dar 1 M × el cociente de ventas de la plataforma. Ningún otro mes puede cambiar, y la variación del EVA y del resultado en el trazado tiene que ser igual a la de los estados. | Hojas +1.000.000. Ventas netas del ER +726.728 contra 726.728 esperados. Cociente de ventas 0,9746. Otros meses: 0. EVA +25.480 en el trazado y en los estados; resultado +43.118 en ambos. **Pasa** |
| 6 | Backtest | Modelo adoptado (LightGBM + MinT): MASE de abajo ≤ 1 y menor que el ingenuo estacional; cobertura p10–p90 entre 70 % y 90 %; error del total a 12 meses ≤ 5 %. | MASE 0,733 contra 1,010 del ingenuo; cobertura 79,7 %; error del total 2,9 %. 5 orígenes. **Pasa** |

**Por qué el estado de resultados no sube 1 M cuando la venta sube 1 M.**
- La venta de operaciones se reparte entre varios renglones, en la proporción de los últimos 12 meses:
  - ventas netas;
  - comisiones de cuenta y orden;
  - recargos financieros;
  - otros ingresos.
- En insumos, 62,2 % va a ventas netas y 28,9 % a comisiones de cuenta y orden. En granos, 99,7 % va a ventas netas.
- El trazado mide la venta con la base de la plataforma: venta de operaciones × 0,9746, el cociente medido en el último ejercicio cerrado.
- Ninguna de las dos cosas es un error: la prueba controla que se cumpla exactamente esa regla.

## 3. Error encontrado y corregido

**Saldos por banco.** Lo encontró la prueba 2. El código está en `servicio.caja`.
- **Antes:** la grilla tomaba, para cada cuenta, el último renglón del período. En la caja diaria proyectada, una cuenta que se vacía deja de tener renglones. Entonces arrastraba el saldo del día anterior a vaciarse.
- **Ahora:** se arma la matriz día × cuenta, con cero donde no hay renglón, y se toma el último día de cada período.
- **Efecto:** en los meses proyectados la diferencia entre el disponible y los bancos llegaba a 1,22 M (jul-27); ahora es de 0,18 USD. Los meses reales no cambian.

Además, en el servicio del motor:
- **Cachés que se refrescan solos.** Después de la corrida nocturna, el proceso del motor vacía sus cachés (escenarios y lecturas) cuando cambian los archivos de las fases 4 y 5 (`servicio._vigente`). El Tablero muestra los datos nuevos sin reiniciar.
- **Navegación en el Tablero.** Una pantalla que todavía estaba cargando cuando se abrió otra ya no escribe sobre la nueva: cada pantalla lleva un número de navegación (`pentagono/web/app.js`). Era el error «Cannot set properties of null» que apareció en «Consultas al CFO».

### Diferencias entre el código y la documentación

Las encontró el manual técnico (§9). En esta fase se corrigieron siete:
- **Ruta de desab_bi en los rangos de escenarios** (`escenarios._rangos`): ahora usa `DESAB_BI_DATOS`. Antes, en Docker no la encontraba.
- **Corrida nocturna:** suma el paso `monedas` (tipo de cambio e IPC de los días nuevos).
- **Leyenda «Built with TabPFN»:** se quitó. TabPFN no se usa (`cobros.py`); los cobros van con LightGBM.
- **Globos de la pantalla de estados:** logística, otros ingresos y otros resultados por ventas ahora dicen lo que hace el código.
- **Ruta de la API en `INSTALACION.md`:** `/api/pentagono/motor/<método>`.
- **Docstring de `pruebas.py`:** ahora enumera las siete pruebas.
- **Duración de la Fase 4:** unos 8 minutos, según FASE4.

Los de `indicadores.py` los corrigió la sesión del Z″, que tiene ese archivo abierto, y van en su commit:
- la ruta de desab_bi de la Fase 6, que ahora usa `DESAB_BI_DATOS`;
- el texto de la fórmula del WACC en el globo, que ahora sigue la tabla única;
- el X1 del Z″, con la fórmula única de `altman.py`.

También se corrigió en FASE8 la nota sobre la leyenda de TabPFN.

Además, los informes FASE4 y FASE5 tienen cifras de corridas anteriores:
- relaciones de la Fase 5 (amortización 1,97 % contra 1,52 % vigente);
- puente del EJ27 en la tabla de FASE5;
- líneas del registro de versiones.

Los manuales y la nota metodológica citan las cifras vigentes.

## 4. Empaquetado: por qué Docker

| | Docker (elegido) | Servicio de Windows |
|---|---|---|
| Servidor del cliente | EC2 con Ubuntu 24.04 en la misma VPC que Clarion; la plataforma ya se instala con `docker compose` | Habría que sumar un servidor Windows |
| Reproducibilidad | Misma versión de Python y de cada paquete en todas las instalaciones (`requirements-servidor.txt`, fijados el 23/11/2026) | Depende de lo instalado a mano |
| Actualización | Se actualiza junto con la imagen de la plataforma | Instalación aparte |
| Corrida nocturna | Servicio `motor-noche` dentro del mismo compose | Tarea programada de Windows |

**Qué cambió:**
- **`Dockerfile`:** arma `motor_proyeccion/.venv` con PyTorch de CPU. Si el servidor tiene placa NVIDIA, se pasa `TORCH_INDEX` con el índice de CUDA. `MOTOR=0` arma la imagen sin el motor.
- **`docker-compose.yml`:** suma el servicio `motor-noche`, que usa la misma imagen y el volumen `./trabajo`, y el volumen `./bi` con las series de desab_bi.
- **`.dockerignore`:** el entorno, los datos y los pesos del motor no viajan en la imagen.
- **`env.example`:** nueva sección del motor (`MOTOR_DATOS`, `MOTOR_DISPOSITIVO`, `MOTOR_HORA`, `MOTOR_REEXTRAER_MESES`, `DESAB_BI_DATOS`).
- **`requirements-servidor.txt`:** los requisitos fijados, sin los paquetes de la placa Intel Arc de la PC de desarrollo.
- **`noche.py`:** el orden de la corrida es extraer → monedas → integridad → fase 4 → fase 5 → fase 6 → fase 7 → pruebas. Si un paso falla, se corta: lo que ya corrió queda nuevo y lo demás conserva lo de la noche anterior. El paso que falló queda en `noche.json` y el detalle en `noche.log`. Si fallan las pruebas finales, la corrida nueva ya está a la vista, marcada «con errores».

**Sin placa de video el motor funciona igual.**
- La app lee los pronósticos ya calculados, y cada escenario se propaga en 0,3 segundos con CPU.
- La placa sólo acelera la corrida nocturna de Chronos-2 y TimesFM, que son candidatos de la regla de adopción. El modelo adoptado, LightGBM + MinT, no la usa.

**Hardware medido el 30/11/2026:**
- **Proceso del motor:** 210 MB de memoria, con un pico de 360 MB.
- **Datos:** DuckDB 402 MB; datos del motor 407 MB en total; pesos de los modelos 1.338 MB.
- **Entorno de Python de la PC de desarrollo:** 4,5 GB, con PyTorch para Intel.

## 5. Límites

- **La caja diaria proyectada sólo tiene días hábiles.** No mueve fondos en fin de semana. Por eso un mes que termina sábado o domingo muestra en los bancos el saldo del viernes. En lo proyectado coincide con el fin de mes; en lo real puede diferir del saldo de fin de mes, hasta 0,14 M en mayo de 2026.
- **Las series de desab_bi tienen que generarse en el servidor.**
  - El motor y el Pentágono leen métricas y macro de `DESAB_BI_DATOS`. Hoy esas series se generan en la PC de JPR, y la ruta por defecto del código apunta ahí.
  - En el servidor se montan en `./bi`. Mientras el proceso de BI no corra allí, esa carpeta hay que actualizarla a mano.
  - Es el punto 12 de la revisión del Finance Council del 30/11/2026. Si la carpeta falta, el Tablero lo avisa en rojo.
- **No se midió la memoria de la corrida nocturna.** La Fase 4 tarda unos 8 minutos en la PC de desarrollo (FASE4), que tiene 34 GB. En el servidor hay que mirar `docker stats` en la primera corrida. El t3.large actual (8 GB) alcanza para la app y el proceso del motor. Si la noche se queda sin memoria, hay que subir a un t3.xlarge (16 GB).
- **Primera corrida en el servidor sin probar:** la imagen se armó y su entorno carga (sección 6), pero la primera carga contra Clarion y la corrida nocturna completa dentro del contenedor no se probaron.

## 6. Verificación de la imagen

El 30/11/2026 se armó la imagen en la PC de desarrollo con `docker build` (Docker 29.5.3, etiqueta de prueba `desab-gestion:fase9-prueba`).
- **Resultado:** la imagen terminó bien y pesa 3,61 GB.
- **Dentro del contenedor, el entorno del motor:**
  - importa PyTorch 2.15.0 para CPU (sin CUDA, como corresponde), DuckDB, LightGBM, pandas, hierarchicalforecast, Chronos y TabPFN;
  - carga el servicio con sus 13 métodos y la corrida nocturna con sus 7 pasos.
- **La plataforma encuentra el entorno:** dentro del contenedor, `pentagono/motor_proy.py` encuentra `motor_proyeccion/.venv/bin/python`.

**No se probó:**
- la primera carga completa contra Clarion dentro del contenedor, porque necesita la red de DESAB;
- una corrida nocturna completa dentro del contenedor.

Las dos se hacen en el servidor, en el paso 4 de `INSTALACION.md` §2 bis.

## 7. Control de versiones

Los commits van por fase, en la rama `valuacion-cfroi-apv` del repositorio de la plataforma:
- `d0b0b42`: fases 5 a 8, junto con la revisión del Finance Council;
- el commit de esta fase: pruebas, documentación y empaquetado.

El repositorio no tiene remoto: los commits quedan en la PC de JPR hasta que se arme la entrega.

## 8. Decisiones que necesitan tu aprobación

1. **Procesos de desab_bi en el servidor.** Hay que pasar al servidor de DESAB la generación de las series (métricas mensuales y macro). Sin eso, el motor depende de esta PC.
2. **Tamaño del servidor.** Medir la primera corrida nocturna y decidir si el t3.large alcanza o hay que pasar a un t3.xlarge.
3. **Entrega.** Armar el paquete 1.7.0 con la plataforma, el motor y los manuales para que Sistemas lo instale.
