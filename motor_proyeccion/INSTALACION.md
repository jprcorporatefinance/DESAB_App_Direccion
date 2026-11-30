# Motor de proyección · instalación

El motor corre en su propio entorno de Python 3.12 dentro de `DESAB_plataforma/motor_proyeccion/.venv`. La plataforma (Starlette) lo arranca como proceso aparte (`pentagono/motor_proy.py`) y le habla por las rutas `/api/pentagono/motor/<método>`, así que no hay un segundo servidor ni un puerto nuevo.

## 1. En la PC de desarrollo (Windows, Intel Arc B580)

```powershell
cd C:\Users\j_p_r\jpr\DESAB_plataforma
py -3.12 -m venv motor_proyeccion\.venv
motor_proyeccion\.venv\Scripts\python.exe -m pip install --upgrade pip
# PyTorch con la placa Intel Arc (XPU)
motor_proyeccion\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/xpu
# el resto, con las versiones fijadas
motor_proyeccion\.venv\Scripts\python.exe -m pip install -r motor_proyeccion\requirements.txt
# verificación: acelerador y una corrida de cada modelo con una serie real de DESAB
motor_proyeccion\.venv\Scripts\python.exe -X utf8 motor_proyeccion\verificar_entorno.py
```

Los pesos de Chronos-2 y TimesFM 2.5 se descargan de Hugging Face la primera vez (unos 0,5 GB y 0,9 GB) y quedan en `motor_proyeccion/modelos_hf/` (fuera de git).

**Estado de la placa (23/11/2026):** PyTorch 2.15.0+xpu ve la Intel Arc B580 (un dispositivo), pero aborta al calcular. El controlador instalado es el 32.0.101.6252, de septiembre de 2024, y PyTorch XPU pide uno más nuevo. Hasta actualizarlo desde la página de Intel (Arc Graphics Driver), el motor usa `MOTOR_DISPOSITIVO=cpu`. Con la serie mensual alcanza: el modelo más lento tardó 8 segundos.

## 2. En el servidor del cliente

| Caso | Índice de PyTorch | Qué cambia |
|---|---|---|
| Placa NVIDIA | el de CUDA que indique pytorch.org | `MOTOR_DISPOSITIVO=cuda` en `.env` |
| Placa Intel Arc | `https://download.pytorch.org/whl/xpu` | `MOTOR_DISPOSITIVO=xpu` |
| Sin placa de video | `https://download.pytorch.org/whl/cpu` | `MOTOR_DISPOSITIVO=cpu` |

**Sin placa de video el motor funciona igual.** LightGBM y los modelos lineales corren en CPU. Chronos-2 y TimesFM 2.5 tardan más, pero sólo corren en el re-entrenamiento programado (de noche): la app lee pronósticos precalculados.

**Mínimo recomendado:** 8 núcleos, 16 GB de memoria y 20 GB de disco para la capa de operaciones y los modelos.

**Configuración:** todo va por `.env`, que no se versiona:
- conexión a la base: `DESAB_DB_HOST`, `DESAB_DB_USER`, `DESAB_DB_PASSWORD`;
- ruta de datos: `MOTOR_DATOS`;
- dispositivo: `MOTOR_DISPOSITIVO`.

La conexión a `gestion` es de sólo lectura.

## 2 bis. En el servidor del cliente con Docker (Fase 9, recomendado)

**Por qué Docker y no un servicio de Windows.** El servidor de la plataforma es un EC2 con Ubuntu 24.04 en la misma VPC que Clarion, y
la plataforma ya se instala con `docker compose` (Caddy delante, volumen `./trabajo`). El motor entra en la misma imagen, con su propio
entorno en `motor_proyeccion/.venv` (como en la PC de desarrollo), y suma un servicio `motor-noche` que corre todas las noches.
Ventajas: misma versión de Python y de cada paquete en todas las instalaciones (requisitos fijados), se actualiza con la imagen y
no depende de nada instalado a mano en el servidor. Un servicio de Windows sólo conviene si el cliente exige un servidor Windows; el
motor corre igual allí con `iniciar_compartido.bat` y una tarea programada que llame a `motor_proyeccion.noche --una-vez`.

### Pasos

1. Copiar la carpeta de la versión en el servidor y completar `.env` desde `env.example` (sección «Motor de proyección integrada»).
   La conexión a Clarion es la de la plataforma (`DESAB_DB_*`), con el usuario de sólo lectura.
2. Copiar las series de desab_bi en `./bi` (métricas mensuales, macro). **Mientras el proceso de BI no corra en el servidor, esta
   carpeta hay que actualizarla a mano**: si falta, el Tablero lo avisa en rojo (revisión del 30/11/2026, punto 12).
3. Armar la imagen y levantar los servicios:
   ```bash
   docker compose build                       # CPU. Con NVIDIA: --build-arg TORCH_INDEX=https://download.pytorch.org/whl/cu128
   docker compose up -d
   ```
4. Primera carga del motor (una sola vez; 30 a 60 minutos: extrae 9 M de operaciones desde jul-2009):
   ```bash
   docker compose run --rm motor-noche /app/motor_proyeccion/.venv/bin/python -X utf8 -m motor_proyeccion.extraer --completo
   docker compose run --rm motor-noche /app/motor_proyeccion/.venv/bin/python -X utf8 -m motor_proyeccion.noche --una-vez
   ```
   La segunda línea re-entrena, proyecta y corre las seis pruebas de la Fase 9. Tiene que terminar con «6 de 6 pruebas pasan».
5. Verificar en el Tablero: «3 · Qué prevemos › Motor de proyección». El primer pedido tarda unos 5 segundos (carga el contexto).

### Hardware

| | Mínimo | Recomendado | Por qué |
|---|---|---|---|
| Núcleos | 2 | 4 u 8 | la app y el proceso del motor andan con 2; LightGBM y la red neuronal re-entrenan de noche más rápido con más |
| Memoria | 8 GB | 16 GB | proceso del motor medido el 30/11/2026: 210 MB en uso, pico de 360 MB (contexto, una propagación, caja y estados). **El pico de la corrida nocturna no se midió**: la Fase 4 tarda unos 8 minutos en la PC de desarrollo (FASE4), que tiene 34 GB |
| Disco | 15 GB | 30 GB | medido el 30/11/2026: DuckDB 402 MB (crece con cada mes), datos del motor 407 MB en total, pesos de Chronos-2 y TimesFM 1.338 MB, entorno de Python del motor 4,5 GB (con PyTorch para Intel; el de CPU es más chico) |
| Placa de video | no hace falta | — | ver abajo |

El t3.large actual (2 núcleos, 8 GB) alcanza para la app y el proceso del motor. Para la corrida nocturna no hay medición: hay que
mirar `docker stats` durante la primera corrida (paso 4). Si se queda sin memoria, subir a un t3.xlarge (4 núcleos, 16 GB) o correr la
noche en otra instancia que escriba en el mismo volumen. El `mem_limit` de `motor-noche` en docker-compose (12 GB) es un tope, no una
reserva: en una máquina de 8 GB manda la memoria real.

### Sin placa de video

El motor funciona igual. En la app nada cambia: las pantallas leen pronósticos y estados precalculados, y cada escenario se propaga
en 0,3 segundos con CPU. Lo único que tarda más es la corrida nocturna: Chronos-2 y TimesFM 2.5 corren en CPU (en la PC de desarrollo,
sin la placa, la corrida completa de la Fase 4 tarda unos 8 minutos, según FASE4). TimesFM y Chronos-2 sólo se usan como candidatos de la regla de
adopción: el modelo adoptado (LightGBM + MinT) no usa la placa.

### Qué hace la corrida nocturna (`motor_proyeccion/noche.py`)

extraer → monedas (tipo de cambio e IPC) → pruebas de integridad → Fase 4 (modelos y pronóstico) → Fase 5 (tres estados y caja
diaria) → Fase 6 (indicadores) → Fase 7 (escenarios, tornado) → pruebas de la Fase 9. Si un paso falla, se corta: lo que ya corrió queda
nuevo y lo demás conserva lo de la noche anterior. Si fallan las pruebas finales, la corrida nueva ya está a la vista, marcada «con
errores». El resultado queda en
`trabajo/motor/noche.json` y el detalle en `trabajo/motor/noche.log`. El Tablero toma los datos nuevos solo (no hay que reiniciar).

## 3. Licencias de los modelos

| Modelo | Versión fijada | Licencia | Estado |
|---|---|---|---|
| Chronos-2 (`amazon/chronos-2`) | chronos-forecasting 2.3.2 | Apache 2.0 | Apto |
| TimesFM 2.5 (`google/timesfm-2.5-200m-pytorch`) | timesfm 2.0.2 | Apache 2.0 | Apto. **No usar TimesFM 3** (pesos no comerciales) |
| TabPFN-2 | tabpfn 2.0.9 (pesos v2) | Prior Labs License: Apache 2.0 más el párrafo 10, que obliga a mostrar «Built with TabPFN» en la interfaz y a entregar la licencia | Apto si se acepta la leyenda. **No actualizar a 2.5 o posterior** |
| TabICL | tabicl 2.2.0 | Código BSD-3; falta verificar los pesos | No se usa hasta verificar |
| LightGBM, statsmodels, scikit-learn, PyTorch, hierarchicalforecast | ver `requirements.txt` | MIT / BSD / Apache 2.0 | Aptos |
