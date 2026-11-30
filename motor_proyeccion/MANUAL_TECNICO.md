# Motor de proyección integrada · manual técnico

DESAB S.A. · Fase 9 · 30/11/2026 · para Sistemas o quien mantenga el motor

Este manual explica cómo está armado el motor, qué archivo hace qué, cómo se corre, cómo se prueba y qué hacer cuando algo falla. Las rutas son relativas a la raíz del repositorio `DESAB_plataforma/`. Las cifras citadas llevan su fecha y su fuente.

La instalación (entorno de Python, Docker, hardware) está en `motor_proyeccion/INSTALACION.md`. La metodología de cada modelo y cada fórmula está en `motor_proyeccion/NOTA_METODOLOGICA.md`.

---

## 1. Arquitectura

El motor lee Clarion en sólo lectura, guarda cada operación en un DuckDB local y arma, en este orden, el pronóstico, los tres estados, los indicadores y los escenarios. La pantalla le habla a un proceso aparte por la entrada y la salida estándar.

```
┌──────────────────────────────┐
│ Clarion · MySQL `gestion`    │  réplica, SÓLO LECTURA (db.py: SET SESSION / START TRANSACTION READ ONLY)
└──────────────┬───────────────┘
               │ extraer.py   incremental: re-baja los últimos MOTOR_REEXTRAER_MESES meses
               ▼
┌──────────────────────────────┐
│ DuckDB  datos/motor.duckdb   │  grano = operación (ventas, compras, cobros, pagos, banco, asientos, granos, stock, aplicaciones)
│ + monedas.py                 │  tc_diario, ipc_mensual, vistas v_* en USD, pesos constantes y USD constantes
└──────────────┬───────────────┘
               │ series.py → escalones.py → reconciliar.py   (+ cobros.py, pagos.py, compras.py)
               ▼
┌──────────────────────────────┐
│ Fase 4 · series y modelos    │  fase4.py → datos/fase4/  (LightGBM + MinT, Monte Carlo, curvas)
└──────────────┬───────────────┘
               │ estados_hist.py → estados_proy.py → caja_bancos.py
               ▼
┌──────────────────────────────┐
│ Fase 5 · tres estados        │  fase5.py → datos/fase5/  (ER y ESP mensual, puente, caja diaria por banco)
└──────────────┬───────────────┘
               │ indicadores.py
               ▼
┌──────────────────────────────┐
│ Fase 6 · indicadores         │  datos/fase6/  (ROIC, WACC, EVA, Z″, ciclo; real · presupuesto · proyectado)
└──────────────┬───────────────┘
               │ escenarios.py
               ▼
┌──────────────────────────────┐
│ Fase 7 · escenarios          │  datos/fase7/  (contexto.pkl, palancas, PVM, escenarios.sqlite)
└──────────────┬───────────────┘
               │ importa escenarios.py e indicadores.py; contexto en memoria
               ▼
┌──────────────────────────────┐   un JSON por línea    ┌──────────────────────────────────┐
│ servicio.py (worker)         │ ◀── stdin / stdout ──▶ │ pentagono/motor_proy.py          │
│ motor_proyeccion/.venv       │                        │ rutas /api/pentagono/motor/<met> │
└──────────────────────────────┘                        └────────────────┬─────────────────┘
                                                                         │ HTTP (detrás del ingreso)
                                                                         ▼
                                                        ┌──────────────────────────────────┐
                                                        │ Tablero · pentagono/web/motor.js │
                                                        │ «3 · Qué prevemos › Motor de     │
                                                        │  proyección» (4 pantallas)       │
                                                        └──────────────────────────────────┘
```

**Dos Python.** El servidor de la plataforma corre con su propio Python, sin DuckDB. El motor corre en `motor_proyeccion/.venv` (Python 3.12, pandas 2.3.3, DuckDB 2.0.1). Por eso `servicio.py` es un proceso hijo y no un módulo importado.

**Arranque del worker.** `pentagono/motor_proy.py` lanza `python -X utf8 -m motor_proyeccion.servicio` la primera vez que se lo pide. Espera la línea `{"listo": true}`, que el worker escribe cuando terminó de cargar el contexto de la Fase 7. Si el proceso se cayó, el pedido siguiente lo vuelve a arrancar (un reintento).

**Protocolo.** Pedido: `{"id": n, "metodo": "...", "params": {...}}`. Respuesta: `{"id": n, "ok": true, "r": {...}}` o `{"id": n, "ok": false, "error": "..."}`. No se abre ningún puerto.

**Métodos.** `estado`, `propagar`, `venta`, `ops_venta`, `estados`, `cuentas`, `convertir`, `caja`, `guardar`, `borrar`, `listar`, `comparar`, `mapa` (`servicio.METODOS`).

**Permisos.** Las rutas viven bajo `/api/pentagono/`, así que piden el permiso del Tablero. `acceso/__init__.py` (`POST_DE_LECTURA`) deja hacer `propagar` y `convertir` por POST con permiso de lectura. `guardar` y `borrar` piden permiso de edición. El autor de un escenario grabado es el usuario de la sesión (`r.state.usuario`); sin sesión, `DESAB_USUARIO_LOCAL`.

**Cachés del worker.** La base sale del caché de `escenarios.base()`. Los últimos 8 escenarios distintos quedan en `servicio._CACHE`. Cuando cambian los archivos de las fases 4 y 5 (corrida nocturna), `servicio._vigente()` detecta la nueva huella y vacía los cachés; no hace falta reiniciar.

---

## 2. Módulos

| Archivo | Fase | Qué hace |
|---|---|---|
| `config.py` | 3 | Rutas, dispositivo, ventana de re-extracción y cuentas de caja, todo por variables de entorno. `sesion()` abre la conexión de sólo lectura de la plataforma (`db.py`); `duck()` abre el DuckDB local |
| `extraer.py` | 3 | Extracción a DuckDB. La primera vez (`--completo`) baja toda la historia por tandas (trimestre, año o mes según la tabla). Después borra y vuelve a bajar los últimos `MOTOR_REEXTRAER_MESES` meses. Guarda una foto diaria de la tabla de costos en `costos_fotos` |
| `diccionario.py` | 3 | Inventario de la base desde `information_schema` y mapeo campo → entidad. Necesita la VPN |
| `monedas.py` | 3 | `tc_diario` (mediana de las cotizaciones que usó el ERP cada día), `ipc_mensual` y las vistas `v_ventas`, `v_cobros`, `v_pagos`, `v_compras`, `v_banco`, `v_granos_venta`, `v_granos_compra`, `v_stock` |
| `pruebas.py` | 3 | Siete pruebas de integridad de la capa de datos (sección 6.1) |
| `series.py` | 4 | Jerarquía de venta mensual en USD: total, 7 rubros, 13 plazas y 44 celdas plaza × rubro. Celdas con menos de 250.000 USD en 12 meses van a «Otras plazas» de su rubro. También los paneles de familias y de los 40 clientes principales |
| `escalones.py` | 4 | Protocolo de escalones: ingenuo estacional, ETS amortiguado, LightGBM global, red neuronal, Chronos-2 (con y sin covariables), TimesFM 2.5 y ensamble. Validación con 5 orígenes móviles, métricas (MASE, WAPE, cobertura, pinball) y regla de adopción |
| `reconciliar.py` | 4 | MinT con contracción, cópula gaussiana y Monte Carlo con parada por tolerancia |
| `cobros.py` | 4 | Curvas de cobro por medio y tramo de días, por segmento (moneda × tamaño de cliente), y modelo LightGBM de probabilidad de mora |
| `pagos.py` | 4 | Curvas de pago a proveedores, con los 10 proveedores más grandes por separado |
| `compras.py` | 4 | Regla compras = Σ wₖ · costo(m + k) por rubro (mínimos cuadrados no negativos), validación y proyección |
| `fase4.py` | 4 | Corrida completa de la Fase 4: validación, adopción, MinT, Monte Carlo, SHAP, jerarquías complementarias, curvas y registro de la versión |
| `estados_hist.py` | 5 | Historia mensual de los tres estados desde el mayor, con el mapeo de `cierre/rubros.py`. Excluye apertura, cierre y la reexpresión del 30/6 (`REEXPRESION_SQL`). Lleva las cuentas 5.1.02.02 a costo (`COSTO_GRANOS_EN_FINANCIEROS`) |
| `estados_proy.py` | 5 | Relaciones aprendidas y proyección de ER y ESP con la circularidad del financiamiento |
| `caja_bancos.py` | 5 | Caja diaria por banco: forma diaria de la caja multiescala, total del motor, reparto por concepto y pases internos. Lee la caja mínima de `datos/tesoreria_multiescala/caja_multiescala.json` |
| `caja_diaria.py` | 5 | Respaldo de la caja diaria (reparto proporcional) cuando no está la caja multiescala |
| `caja_conceptos.py` | 5 | Motor contra caja multiescala por concepto (método directo) → `datos/fase5/caja_por_concepto.csv` |
| `fase5.py` | 5 | Corrida de la Fase 5: historia, relaciones, proyección, puente, caja diaria y pruebas de cierre |
| `indicadores.py` | 6 | Una sola función `calcular()` para real, presupuesto y proyectado: ROIC, WACC, EVA, DuPont, apalancamientos, ciclo, puntos de equilibrio, Z″ |
| `escenarios.py` | 7 | Contexto, cambios (venta e impulsores), propagación, trazado de impacto, rangos factibles, tornado, precio-cantidad-mezcla y escenarios grabados en SQLite |
| `servicio.py` | 8 | Worker de la interfaz (stdin/stdout). `--prueba` hace una pasada por cada método |
| `pruebas_fase9.py` | 9 | Seis pruebas automáticas del motor tal como lo usa la app (sección 6.2) |
| `noche.py` | 9 | Corrida nocturna: extraer → integridad → Fase 4 → 5 → 6 → 7 → pruebas de la Fase 9 |
| `verificar_entorno.py` | 2 | Verifica el acelerador y corre cada modelo con una serie real |
| `../pentagono/motor_proy.py` | 8 | Rutas `/api/pentagono/motor/<método>` del servidor; arranca y atiende al worker |
| `../pentagono/web/motor.js` | 8 | Las cuatro pantallas, la grilla editable, el panel en vivo, el drill-down y las palancas |

Dependencias de fuera del motor que el motor lee: `cierre/rubros.py` (mapeo de rubros), `rentabilidad/roic_descompuesto.json` (WACC, kd, φ e interés de proveedores por ejercicio), `valuacion/datos/valor_solvencia.json` (tasas de mercado), `altman.py` (Z″), `motor.py` y `ppto_servicio.py` (presupuesto), `tesoreria/caja_multiescala.py` y su JSON, y la capa BI de desab_bi (`metricas/metricas_mensuales.csv`, `costo/resultado_repetible.json`).

---

## 3. Archivos de datos en `datos/`

`datos/` es `MOTOR_DATOS`. En Docker es `/trabajo/motor`, dentro del volumen `./trabajo`.

| Fase | Archivo | Contenido |
|---|---|---|
| 3 | `motor.duckdb` | Capa de operaciones (318 MB el 23/11/2026, 9 millones de renglones) y la tabla `_control` con la marca de extracción por tabla |
| 3 | `diccionario/DICCIONARIO.md`, `inventario_tablas.csv`, `columnas_nucleo.csv`, `mapeo_campos.csv` | Diccionario de datos |
| 3 | `pruebas_integridad.json` | Resultado de `pruebas.py` |
| 4 | `fase4/pronostico.parquet` | p10, p50, p90, media y pronóstico base por nodo y mes (65 nodos × 12 meses) |
| 4 | `fase4/metricas.csv`, `adopcion.json`, `resumen.json`, `validacion.pkl` | Backtest por modelo, origen y nivel; decisión de adopción; validación guardada para `--sin-validar` |
| 4 | `fase4/shap.parquet` | Contribución de cada variable al p50 del LightGBM |
| 4 | `fase4/curvas_cobro_ej24.csv`, `curvas_cobro_ej25.csv`, `mora.json` | Curvas de cobro y modelo de mora |
| 4 | `fase4/curvas_pago_ej25.csv` | Curvas de pago |
| 4 | `fase4/compras_validacion.csv`, `compras_proyeccion.parquet` | Regla de compras |
| 4 | `fase4/pronostico_familias_clientes.parquet`, `metricas_familias_clientes.csv` | Jerarquías complementarias |
| 4 | `modelos/registro.jsonl`, `modelos/mora_lightgbm.pkl` | Una línea por corrida de la Fase 4; modelo de mora |
| 5 | `fase5/er_mensual.parquet`, `esp_mensual.parquet` | Historia desde jul-2010 y proyección, con la columna `tipo` |
| 5 | `fase5/puente.parquet` | Puente resultado → caja por mes |
| 5 | `fase5/caja_diaria.parquet`, `pases_internos.parquet` | Saldo diario por cuenta y pases internos |
| 5 | `fase5/caja_motor_vs_multiescala.csv`, `caja_por_concepto.csv` | Comparaciones con la caja multiescala |
| 5 | `fase5/recargos_proyectados.parquet` | Intereses cobrados a clientes (para el EBIT operativo) |
| 5 | `fase5/relaciones.json`, `pruebas.json` | Relaciones aprendidas y pruebas de cierre |
| 6 | `fase6/indicadores_real.parquet`, `indicadores_proyectado.parquet`, `indicadores_presupuesto_v5.parquet` | Indicadores por mes |
| 6 | `fase6/tablero_ejercicio.csv`, `indicadores.json` | Tablero del ejercicio, fórmulas, tasas y control contra la medición oficial |
| 7 | `fase7/contexto.pkl` | Contexto de escenarios (se rehace solo si cambia la huella de `relaciones.json`, `pronostico.parquet` o `er_mensual.parquet`) |
| 7 | `fase7/escenarios.sqlite` | Escenarios grabados: nombre, autor, fecha, datos hasta, huella de la base, cambios, resumen, nota |
| 7 | `fase7/palancas.csv`, `fase7.json` | Tornado, rangos y precio-cantidad-mezcla |
| 9 | `pruebas_fase9.json` | Resultado de `pruebas_fase9.py` |
| 9 | `noche.json`, `noche.log` | Estado y detalle de la última corrida nocturna |
| — | `servicio.log` | Errores del worker (ver sección 7) |

`modelos_hf/` guarda los pesos de Chronos-2 y TimesFM 2.5. En Docker la ruta es `HF_HOME=/trabajo/motor/modelos_hf`.

---

## 4. Variables de entorno

Todas salen del código. La configuración va en `.env` (no se versiona); `config.py` carga además `motor_proyeccion/.env` si existe.

| Variable | Dónde se lee | Por defecto | Para qué |
|---|---|---|---|
| `MOTOR_DATOS` | `config.py` | `motor_proyeccion/datos` | Carpeta de datos del motor (DuckDB, salidas, escenarios) |
| `MOTOR_DISPOSITIVO` | `config.py`, `verificar_entorno.py` | `cpu` | `cpu`, `cuda` o `xpu`; lo usa Chronos-2 (`device_map`) |
| `MOTOR_INICIO` | `config.py` | `2009-07-01` | Primera fecha que se extrae (EJ10) |
| `MOTOR_REEXTRAER_MESES` | `config.py` | `3` | Meses que se borran y se vuelven a bajar en cada extracción |
| `DESAB_BI_DATOS` | `config.py` (`BI_DATOS`), `verificar_entorno.py`, `altman.py`, `rentabilidad/roic_descompuesto.py` | `../desab-clarion-mcp/desab_bi/datos` | Series de desab_bi. Ver la advertencia de la sección 9 |
| `HF_HOME` | `escalones.py`, `verificar_entorno.py` (`setdefault`) | `motor_proyeccion/modelos_hf` | Caché de pesos de Hugging Face |
| `DESAB_DB_HOST`, `DESAB_DB_PORT`, `DESAB_DB_NAME`, `DESAB_DB_USER`, `DESAB_DB_PASSWORD`, `DESAB_TIMEOUT_S` | `db.py` de la plataforma | puerto `3306`, base `gestion`, timeout `180` | Conexión a Clarion, siempre de sólo lectura |
| `DESAB_USUARIO_LOCAL` | `pentagono/motor_proy.py` | vacío | Autor de un escenario cuando no hay sesión (instancia local sin ingreso) |
| `PYTHONIOENCODING` | `pentagono/motor_proy.py` | se fija en `utf-8` | Entorno del worker |
| `MOTOR_HORA` | `docker-compose.yml` (se pasa como `--hora` a `noche.py`) | `02:00` | Hora de la corrida nocturna |

En la imagen Docker el `Dockerfile` fija `MOTOR_DATOS=/trabajo/motor`, `MOTOR_DISPOSITIVO=cpu`, `HF_HOME=/trabajo/motor/modelos_hf` y `DESAB_BI_DATOS=/bi`.

---

## 5. Cómo correr cada fase

Desde la raíz del repositorio, con el Python del motor:

```bash
PY=motor_proyeccion/.venv/Scripts/python.exe   # Windows; en Linux: motor_proyeccion/.venv/bin/python
```

| Paso | Comando | Duración típica | Fuente de la duración |
|---|---|---|---|
| Extracción inicial | `$PY -X utf8 -m motor_proyeccion.extraer --completo` | 27 min en la PC de desarrollo; 30 a 60 min en el servidor | FASE3 (23/11); INSTALACION |
| Extracción diaria | `$PY -X utf8 -m motor_proyeccion.extraer` (opcional `--tabla ventas,cobros`) | no medida en los informes | — |
| Monedas y vistas | `$PY -X utf8 -m motor_proyeccion.monedas` | no medida | — |
| Diccionario | `$PY -X utf8 -m motor_proyeccion.diccionario` | no medida; necesita la VPN | — |
| Integridad de datos | `$PY -X utf8 -m motor_proyeccion.pruebas` | no medida | — |
| Fase 4 completa | `$PY -X utf8 -m motor_proyeccion.fase4` | unos 8 min en CPU | FASE4 (23/11) |
| Fase 4 sin validar | `$PY -X utf8 -m motor_proyeccion.fase4 --sin-validar` | unos 3 min (183 s en `datos/fase4.log`) | FASE4 (23/11) |
| Fase 5 | `$PY -X utf8 -m motor_proyeccion.fase5` | unos 2 min | FASE5 |
| Motor contra multiescala | `$PY -X utf8 -m motor_proyeccion.caja_conceptos` | no medida | — |
| Fase 6 | `$PY -X utf8 -m motor_proyeccion.indicadores [--version 5]` | unos 40 s | FASE6 |
| Fase 7 (corrida) | `$PY -X utf8 -c "from motor_proyeccion import escenarios as E; E.correr()"` | tornado completo: 8 s; cada escenario: 0,3 a 0,4 s | FASE7, FASE8 |
| Fase 7 (prueba punta a punta) | `$PY -X utf8 -m motor_proyeccion.escenarios` | base y un escenario | — |
| Worker | `$PY -X utf8 -m motor_proyeccion.servicio` | primer pedido unos 5 s; después menos de 1 s | FASE8 |
| Prueba del worker | `$PY -X utf8 -m motor_proyeccion.servicio --prueba` | 13 métodos, entre 0,0 y 1,1 s cada uno | FASE8 |
| Pruebas de la Fase 9 | `$PY -X utf8 -m motor_proyeccion.pruebas_fase9` | 4 s de pruebas el 30/11 (más la carga del contexto) | `datos/pruebas_fase9.json` |
| Corrida nocturna, una vez | `$PY -X utf8 -m motor_proyeccion.noche --una-vez` | suma de los pasos | — |

`python -m motor_proyeccion.escenarios` no ejecuta `correr()`: hace una prueba (base y +10 % de venta en Piedritas). La corrida de la Fase 7 que escribe `palancas.csv` y `fase7.json` se llama con `-c`, como hace `noche.py`.

La Fase 4 corre en CPU. La placa Intel Arc de la PC de desarrollo no calcula con el controlador instalado (INSTALACION, 23/11). El modelo adoptado (LightGBM + MinT) no usa la placa.

---

## 6. Secuencia nocturna y pruebas

### 6.0 Secuencia nocturna (`noche.py`)

| Orden | Paso | Comando que lanza |
|---:|---|---|
| 1 | extraer | `-m motor_proyeccion.extraer` |
| 2 | integridad | `-m motor_proyeccion.pruebas` |
| 3 | fase4 | `-m motor_proyeccion.fase4` (con validación completa) |
| 4 | fase5 | `-m motor_proyeccion.fase5` |
| 5 | fase6 | `-m motor_proyeccion.indicadores` |
| 6 | fase7 | `-c "from motor_proyeccion import escenarios as E; E.correr()"` |
| 7 | pruebas | `-m motor_proyeccion.pruebas_fase9` |

- Cada paso corre en un subproceso. Si uno sale con código distinto de cero, la corrida se corta y queda `"fallo": "<paso>"` en `noche.json`.
- Cada fase escribe al terminar, así que si una falla quedan los archivos de la corrida anterior.
- La salida completa va a `noche.log`.
- `noche.py --hora 02:00` queda esperando y corre todos los días a esa hora. Es lo que usa el servicio `motor-noche` de `docker-compose.yml`.
- El Tablero toma los archivos nuevos solo: el worker detecta la huella nueva y vacía sus cachés.

**Fuera de la secuencia:** `monedas.py` no está en `PASOS`. Ver la sección 9.

### 6.1 Integridad de la capa de datos (`pruebas.py`)

Corre sobre el DuckDB local; no consulta Clarion. Deja `datos/pruebas_integridad.json`. El último resultado guardado es del 23/11/2026 15:58 y las siete pasan.

| Prueba | Qué verifica | Tolerancia |
|---|---|---|
| Partida doble | En cada asiento válido (`status IN (2, 4)`), debe = haber | Asiento descuadrado si la diferencia supera 0,05 pesos. La prueba pasa si el neto de los descuadrados es menor a 1.000 pesos (se compensan de a pares) |
| Activo = pasivo + PN | Suma de debe − haber de todas las cuentas por mes | Mes que no cierra: más de 1 peso. Pasa si el acumulado final es menor a 1.000 pesos |
| Caja contra bancos | Cadena de saldos por cuenta de caja y ejercicio: apertura siguiente = apertura + movimientos. El libro banco contra la contabilidad es sólo informativo | Cuadra si la diferencia es ≤ 0,1 % de lo esperado, con piso de 100 pesos. Pasa si cuadran todas. Libro banco: 0,5 % con piso de 1.000 |
| Jerarquía de ventas | Rubros, sucursales y días suman el total de cada mes | Diferencia de más de 1 USD en algún mes = falla |
| Ventas contra la capa de métricas | Facturación de desab_bi ÷ neto extraído − 1 por ejercicio (alícuota media de IVA) | Entre 0,14 y 0,24 en todos los ejercicios completos |
| Granos contra la contabilidad | Parte de lo asentado en 4102 que se abre hasta una operación | ≥ 95 % en cada ejercicio EJ19–EJ26 |
| Kardex: transferencias | Por artículo y día, lo que sale de un depósito entra en otro (TRA y ORG desde jul-2019) | Neto ≤ 0,001 + 1 % del bruto en ≥ 99 % de los casos |

### 6.2 Pruebas del motor (`pruebas_fase9.py`)

Corren sobre el motor tal como lo usa la app (`servicio.py` y `escenarios.py`), con la base y con un escenario de prueba:

- venta de Fitosanitarios en mar-27 llevada a 9,5 M USD, reparto según la proyección;
- días de cobro −10 en el EJ27.

Salen con código 1 si alguna falla. El detalle queda en `datos/pruebas_fase9.json`. **Resultado del 30/11/2026 06:36: 6 de 6 pasan.**

| # | Prueba | Qué verifica | Tolerancia | Resultado del 30/11 |
|---:|---|---|---|---|
| 1 | Identidad contable | Activo − pasivo − patrimonio = 0 en cada mes de la pantalla de estados, base y escenario | Proyectado < 1 USD. Real < 50.000 USD (asientos que Clarion parte entre dos meses) | Proyectado 0; real máximo 41.626,83 USD; 28 meses |
| 2 | Caja contra bancos | Disponible del flujo al cierre de cada mes contra la suma de saldos por banco a la misma fecha | < 5.000 USD. Real: sólo meses que terminan en día hábil. Proyectado: todos | 22 meses; máximo 0,18 USD (nov-26) |
| 3 | Sumas jerárquicas | En `pronostico.parquet` (columna `media`): total = Σ 44 celdas = Σ rubros = Σ plazas. En la grilla editable, base y escenario: total = Σ rubros y rubro = Σ celdas | < 1 USD | Pronóstico: 6 × 10⁻⁸ a 7 × 10⁻⁸ USD; grilla: 0,01 y 0,02 USD |
| 4 | Coherencia temporal | Meses proyectados sin huecos desde el mes siguiente al último real; Δ disponible = flujo del mes; control del puente = 0 | < 1 USD | nov-26 a oct-27 contiguos; 0,01 USD |
| 5 | Propagación | +1.000.000 USD de venta total en mar-27: las hojas suben exactamente eso; las ventas netas del ER del mes suben lo que dice el reparto de la Fase 5; ningún otro mes cambia; la venta del trazado es la de las hojas × el cociente de ventas de la plataforma (entre 0,9 y 1,1); ΔEVA y Δresultado del trazado = los de los estados | < 1 USD en cada igualdad | Hojas +1.000.000; ER del mes +726.728,17 contra 726.728,17 esperado; cociente 0,9746; ΔEVA 25.480,28 en los dos lados |
| 6 | Backtest | Métricas del modelo adoptado (`2 LightGBM global + MinT`) en `fase4/metricas.csv` | MASE abajo ≤ 1 y menor que el ingenuo; cobertura p10–p90 entre 70 % y 90 %; error del total a 12 meses ≤ 5 % | 5 orígenes; MASE 0,733 (ingenuo 1,010); cobertura 79,7 %; error 2,9 % |

La prueba 1 se toma de `servicio.estados`, la 2 y la 4 de `servicio.caja`, la 3 de `pronostico.parquet` y `servicio.venta`, la 5 de `escenarios.simular` y `escenarios.trazado`, la 6 de los archivos de la Fase 4.

### 6.3 Pruebas de cierre de la Fase 5

`fase5.py` deja además `datos/fase5/pruebas.json`. Valores guardados: activo = pasivo + PN proyectado 2 × 10⁻⁸ USD; puente 0,011 USD; caja diaria contra mensual 3 × 10⁻⁹ USD; 0 saldos negativos; 5 iteraciones de la circularidad, último cambio 0,27 USD.

---

## 7. Registros y qué hacer cuando algo falla

| Registro | Qué guarda |
|---|---|
| `datos/noche.log`, `datos/noche.json` | Corrida nocturna: cada paso, su salida, su duración y el paso que falló |
| `datos/servicio.log` | Salida de error del worker: carga del contexto y trazas de cada pedido fallido. Lo abre `pentagono/motor_proy.py` en `motor_proyeccion/datos/servicio.log` (ruta fija, no `MOTOR_DATOS`) |
| `datos/fase4.log` | Última corrida de la Fase 4 escrita a archivo |
| `datos/carga_inicial.log`, `extraer_aplicaciones.log`, `extraer_granos.log` | Cargas iniciales de la extracción |
| `datos/modelos/registro.jsonl` | Versión, datos hasta, huella de los datos, modelo adoptado, MASE, cobertura e iteraciones del Monte Carlo de cada corrida de la Fase 4 |
| Tabla `_control` del DuckDB | Hasta qué fecha se extrajo cada tabla, filas y segundos |

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| El Tablero dice «Falta el entorno del motor» | No existe `motor_proyeccion/.venv` (o la imagen se armó con `MOTOR=0`) | Instalar según `INSTALACION.md` |
| «El motor no arrancó» o «El motor no respondió» | El worker no pudo cargar el contexto | Leer `servicio.log`. Correr `servicio --prueba` a mano para ver la traza |
| `noche.json` con `"fallo": "extraer"` | VPN caída, credenciales, o la réplica no responde | Probar la conexión con `db.py`. Volver a correr `extraer`. Nada se escribió en Clarion |
| `"fallo": "integridad"` | Una prueba de `pruebas.py` no pasa | Abrir `pruebas_integridad.json`: cada prueba trae su detalle (`peores`, `detalle`, `cadena_no_cuadra`). Revisar si es un asiento partido nuevo o un dato mal extraído; re-extraer la tabla con `--tabla` |
| `"fallo": "fase4"` | Falta un paquete, falta un peso de Hugging Face o una serie nueva sin historia | Leer `noche.log`. Correr `fase4 --sin-validar` para aislar. Si el fallo es de Chronos-2 o TimesFM, revisar `HF_HOME` |
| `"fallo": "fase5"` | Cambió el mapeo de `cierre/rubros.py`, falta la caja multiescala o `roic_descompuesto.json` | Sin caja multiescala el motor usa `caja_diaria.py` (aviso en el log). Sin `roic_descompuesto.json` no hay kd: regenerarlo |
| `"fallo": "fase6"` o `"fase7"` | No encuentra la capa BI o el presupuesto v5 | Revisar que existan `metricas/metricas_mensuales.csv` y `costo/resultado_repetible.json` en la ruta que el código espera (sección 9) |
| `"fallo": "pruebas"` | Una de las seis pruebas no pasa | Abrir `pruebas_fase9.json`: cada prueba trae su regla, sus cifras y, si hubo excepción, la traza. La app sigue mostrando lo último que se escribió |
| Un escenario grabado da cifras distintas que cuando se grabó | Normal: se vuelve a propagar sobre la base vigente | La fila guarda `datos_hasta` y `huella_base` de cuando se grabó |
| La pantalla tarda la primera vez | Carga del contexto (unos 5 s) | Nada. Si tarda más, ver `servicio.log` |

**Reiniciar el worker.** Basta con matar el proceso hijo `motor_proyeccion.servicio`; el pedido siguiente lo vuelve a arrancar. No hace falta reiniciar el servidor de la plataforma.

**Rehacer el contexto de escenarios.** Borrar `datos/fase7/contexto.pkl` o correr la Fase 7. Se rehace solo cuando cambian los archivos de las fases 4 y 5.

---

## 8. Restricciones

**Sólo lectura sobre la base del cliente.** El motor se conecta con `db.py` de la plataforma, que abre cada sesión con `SET SESSION TRANSACTION READ ONLY` y `START TRANSACTION READ ONLY`. `extraer.py` sólo hace `SELECT`. Todo lo que el motor escribe va al DuckDB local, a los archivos de `datos/` y a `escenarios.sqlite`.

**Credenciales sólo en `.env`.** Ni el código ni los archivos de datos guardan usuario o contraseña. `.env` no se versiona. La plantilla es `env.example`, sección «Motor de proyección integrada».

**Licencias de los modelos** (`INSTALACION.md`, sección 3):

| Modelo | Versión fijada | Condición |
|---|---|---|
| Chronos-2 | chronos-forecasting 2.3.2 | Apache 2.0 |
| TimesFM 2.5 | timesfm 2.0.2 | Apache 2.0. **No se usa TimesFM 3** (pesos no comerciales) |
| TabPFN-2 | tabpfn 2.0.9, pesos v2 | Licencia de Prior Labs: si se usa, la interfaz tiene que mostrar «Built with TabPFN» y entregarse la licencia. No actualizar a 2.5 o posterior |
| TabICL | tabicl 2.2.0 | No se usa hasta verificar la licencia de los pesos |
| LightGBM, statsmodels, scikit-learn, PyTorch | ver `requirements.txt` | MIT / BSD / Apache 2.0 |

TabPFN-2 está instalado pero ningún módulo del motor lo importa: el modelo de mora es LightGBM (`cobros.py`). Ver la sección 9.

---

## 9. Diferencias conocidas entre el código y la documentación (30/11/2026)

Encontradas al escribir este manual (30/11/2026). Estado al cierre de la Fase 9: corregidas 1, 2, 3, 4, 5, 7, 9, 10, 13 y 14 (ver FASE9_calidad_y_servidor.md); quedan 6, 8 y 11 (cifras viejas en los informes FASE4 y FASE5) y 12 (X1 del Z″ en la proyección, lo sigue `altman.py`).

1. **Ruta de la capa BI fija en Fase 6 y Fase 7.** `indicadores.py` (`BI = C.RAIZ.parent / "desab-clarion-mcp" / "desab_bi" / "datos"`) y `escenarios._rangos()` (lectura de `costo/resultado_repetible.json`) no usan `DESAB_BI_DATOS` ni `config.BI_DATOS`. En Docker la capa BI está en `/bi`, así que esos dos pasos no la encuentran. Conviene cambiar las dos rutas por `C.BI_DATOS`.
2. **`noche.py` no corre `monedas.py`.** `tc_diario`, `ipc_mensual` y las vistas no se rehacen de noche. Las vistas convierten con el último tipo de cambio disponible, así que los días nuevos quedan con la cotización del último día cargado.
3. **Leyenda de TabPFN.** `servicio.estado()` y la pantalla de venta (`motor.js`) dicen «Pronóstico de cobros construido con TabPFN (Built with TabPFN)». `cobros.py` dice que TabPFN-2 no se usa, y el modelo de cobros es LightGBM. La leyenda afirma algo que el código no hace.
4. **Fórmula del WACC en el globo.** `indicadores.FORMULAS["wacc"]` muestra Ke = Rf + βL·(1 − R²)·ERP + EMBI. La tabla única `parametros_capital.py` usa Ke = Rf + EMBI + βpaís·βL·(1 − R²)·ERP + tamaño + iliquidez. La cifra es la correcta (sale de `roic_descompuesto.json`, que usa la tabla única); el texto del globo quedó viejo.
5. **Textos de los globos de la pantalla de estados** (`motor.js`, `EXPLICA_ER` y `EXPLICA_ESP`):
   - logística dice «venta de insumos × 2,8 %», pero `estados_proy.proyectar` la proyecta como estructura (mismo mes del año anterior × (1 + β · crecimiento));
   - «Otros ingresos y egresos: mismo mes del año anterior», pero el código usa el promedio de los últimos 12 meses;
   - otros resultados por ventas dice 2,7 %; `relaciones.json` dice 2,66 % y FASE5 dice 2,9 %.
6. **Cifras de FASE5 contra `relaciones.json` vigente.** FASE5 informa amortización de 1,97 % mensual y f0 de inventario 0,50. El `relaciones.json` de la corrida vigente dice 1,52 % y 0,555. El globo de la pantalla dice 1,5 %.
7. **Ruta de la API en INSTALACION.** Dice que la plataforma llama al motor por `/api/motor/*`. La ruta real es `/api/pentagono/motor/<método>`.
8. **Registro de versiones.** FASE4 dice que `registro.jsonl` tiene dos líneas; hoy tiene cuatro, todas del 23/11/2026.
9. **Docstring de `pruebas.py`.** Enumera cinco pruebas; el código corre siete.
10. **Duración de la Fase 4.** FASE4 da unos 8 minutos la corrida completa; INSTALACION da unos 5.
11. **Puente del EJ27 en FASE5.** La tabla de la sección 4 de FASE5 trae el resultado del EJ27 en −1,57 M, de antes de las correcciones; la conclusión del mismo informe da −0,04 M (corrida del 29/11).
12. **X1 de Z″ en la proyección.** `indicadores.calcular` resta el pasivo total, no el corriente. `altman.py` lo justifica porque el pasivo no corriente es cero en EJ16–EJ27; en la proyección los rubros no corrientes copian el año anterior y podrían dejar de ser cero.
13. **Qué ve la app cuando fallan las pruebas nocturnas.** El docstring de `noche.py` dice que la app «sigue mostrando lo último que pasó». Las pruebas son el último paso: cuando fallan, las fases 4 a 7 ya escribieron sus archivos y el worker toma la base nueva. Si falla un paso intermedio (por ejemplo, la Fase 5), quedan archivos de la Fase 4 nuevos con los de la Fase 5 de la noche anterior.
14. **Modo `nivel`.** `pruebas_fase9.ESCENARIO` usa `"modo": "nivel"`, que no figura entre los modos de `escenarios.py` (`pct`, `delta`, `valor`). Funciona como `valor` porque cae en la rama por defecto.
