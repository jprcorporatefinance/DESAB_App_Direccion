# Motor de proyección · instalación

El motor corre en su propio entorno de Python 3.12 dentro de `DESAB_plataforma/motor_proyeccion/.venv`. La plataforma (Starlette) lo llama por rutas `/api/motor/*`, así que no hay un segundo servidor.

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

## 3. Licencias de los modelos

| Modelo | Versión fijada | Licencia | Estado |
|---|---|---|---|
| Chronos-2 (`amazon/chronos-2`) | chronos-forecasting 2.3.2 | Apache 2.0 | Apto |
| TimesFM 2.5 (`google/timesfm-2.5-200m-pytorch`) | timesfm 2.0.2 | Apache 2.0 | Apto. **No usar TimesFM 3** (pesos no comerciales) |
| TabPFN-2 | tabpfn 2.0.9 (pesos v2) | Prior Labs License: Apache 2.0 más el párrafo 10, que obliga a mostrar «Built with TabPFN» en la interfaz y a entregar la licencia | Apto si se acepta la leyenda. **No actualizar a 2.5 o posterior** |
| TabICL | tabicl 2.2.0 | Código BSD-3; falta verificar los pesos | No se usa hasta verificar |
| LightGBM, statsmodels, scikit-learn, PyTorch, hierarchicalforecast | ver `requirements.txt` | MIT / BSD / Apache 2.0 | Aptos |
