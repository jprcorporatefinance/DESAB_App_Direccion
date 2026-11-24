# Motor de proyección integrada · Fase 1: reconocimiento

JPR Consulting · DESAB S.A. · 23/11/2026 · documento de trabajo (sin código de producción)

## 1. Conclusión

La mitad del pedido ya está construida y probada. Repartida en dos piezas:

- `desab_bi`: capa de métricas, protocolo de pronóstico y estados proyectados.
- `DESAB_plataforma`: la aplicación, la caja diaria editable, las versiones, el pentágono y el plan de valor.

Lo que falta es **unir esas piezas en un solo motor**. Hay tres faltantes:

1. **La capa de operaciones.** Hoy la historia se guarda agregada por mes en archivos CSV. Hace falta guardarla movimiento por movimiento.
2. **La propagación con trazado de impacto.** Que un cambio en ventas muestre, paso a paso, qué movió en capital, financiamiento, ROIC y EVA.
3. **El estado de situación patrimonial proyectado**, conciliado contra los bancos.

Los modelos fundacionales (Chronos-2 y TimesFM 2.5) se suman como **escalón 4** del protocolo que ya existe. Se adoptan sólo si le ganan al modelo vigente.

**Evidencia de este mismo proyecto:**

- La red con datos de mercado (22/11) erró 26–36 % en el total anual. Los métodos ganadores erraron 5 %.
- La LSTM del escalón 3 (18/10) no superó al boosting.

Por eso la regla de adopción se mantiene estricta.

## 2. Qué existe y qué falta, por sección del pedido

| Pedido | Qué existe hoy | Dónde | Qué falta |
|---|---|---|---|
| Lectura de la base | Extracción de sólo lectura con caché incremental (9 consultas mensuales) y el MCP de Clarion | `desab_bi/desab_metrics/extract.py`, `desab-clarion-mcp` | Bajar al nivel de cada operación, en DuckDB o Parquet |
| Panel de entrenamiento | Panel por SKU y mes (323 SKU), por familia × sucursal × mes, y covariables macro sin fuga | `ingenieria_datos.py` (tarea 3.1) | Panel diario de caja por concepto y por banco |
| Protocolo de escalones | Escalones 0 a 3 con orígenes móviles, MASE, CRPS, SHAP y una regla de adopción congelada con huella SHA-256. Adoptados: boosting para unidades, lineal para ingreso | `protocolo.py`, `escalon1-3.py`, `comparacion.json` | Escalón 4 (Chronos-2 y TimesFM 2.5), métrica WAPE y cobertura real p10–p90 |
| Caja derivada de drivers | Caja diaria desde documentos con patrón real de cobro y pago, cheques, deuda y granos. Método por familia elegido en una prueba de 155 cierres de mes | `tesoreria/caja_causal.py`, `plan_valor/backtest_caja.py` | Patrón de cobro por cliente o segmento con probabilidad de mora (LightGBM; TabPFN-2 sólo si la licencia se confirma) |
| Real + estimado y versiones | Lo registrado más lo estimado, celdas futuras editables con motivo, versiones con historia, real contra cada versión | `plan_valor/caja_editable.py`, `versiones.py` | Reparto hacia abajo y recomposición hacia arriba en cualquier nivel |
| Estados integrados | Resultados, balance y flujo a 60 meses que cierran entre sí, y Monte Carlo de 10.000 trayectorias con cópula | `estados_proyectados.py`, `montecarlo.py` | Pasar a frecuencia diaria la caja y mensual el patrimonio, con la circularidad del financiamiento informada |
| Indicadores de valor | Pentágono mensual (ROIC repetible, WACC por fuente, EVA, momentum, RONIC, ciclo, P(EVA<0)), Z″, Merton, Donaldson, punto de equilibrio | `pentagono/`, `valuacion/`, `equilibrio/` | Las tres versiones (real, presupuestado y proyectado) en un mismo tablero |
| Presupuesto contra real | Presupuesto por organigrama, óptimo, modelo, versiones y gráficos IBCS de desvío | `pentagono/resultados.py`, `web/plan.js` | Apertura del desvío en precio, cantidad y mezcla |
| Palancas | Palancas con EVA, factibilidad y responsable, y el puente al EVA positivo | `plan_valor/eva_positivo.py`, `pentagono/palancas.py` | Tornado en vivo con el rango factible según la historia |
| Interfaz | Diseño editorial con gráficos ECharts (cascada, barras, cintas, dispersión, drill-down hasta el comprobante) | `pentagono/web/`, `drill/` | Una grilla única de caja y presupuesto con dimensiones intercambiables |
| Servidor | Starlette en los puertos 8790 y 8796, Dockerfile, Caddy y guía de instalación | `servidor.py`, `Dockerfile`, `LEEME_INSTALACION.md` | Re-entrenamiento programado y registro de versiones de modelos |

## 3. La base `gestion`

El inventario guardado es del **13/10/2026**. El de hoy no se pudo correr: la VPN está caída y `mysql.desab.noc` no resuelve.

**Tamaño:** 759 tablas, 536 con filas, unos 38,6 millones de filas y 51,9 GB.

| Entidad del modelo | Tablas | Filas aprox. | Notas medidas en sesiones anteriores |
|---|---|---|---|
| Comprobantes de venta | `cbtes`, `cbtesitems` | 1,07 M / 1,39 M | En las NC, `Cantidad` es negativa y el importe positivo, así que ya restan. `Iva21` e `Iva10` vienen vacíos en la cabecera; el IVA está en `cbtesitems.Iva_Insc` |
| Compras | `compras`, `comprasitems` | 0,23 M / 0,38 M | `IdRubro` siempre en 0, así que el rubro sale del producto. `Importe_UnitarioM2` es el costo en USD |
| Cobros | `valores`, `valores_mov` | 0,32 M / 0,52 M | Filtro `IdCliente>0 AND IdStatus<>0`. NC y AJU no son medios de cobro. Desde EJ22 falta `ImporteM2` (13 % en EJ26) |
| Pagos | `op_valores`, `ctacte_prov` | 0,31 M / 0,45 M | Planes Z de Corteva a tasa 0 |
| Bancos | `ban_ctas_mov` | 0,27 M | Saldo de bancos reconstruido desde comprobantes (caja causal, 07/11) |
| Cuenta corriente | `ctacte` | 0,89 M | Sólo partidas abiertas: no sirve para la historia de pago |
| Contabilidad | `asientos`, `asientos_items` | 1,76 M / 5,69 M | Base del cierre RT 54 y de los estados por mes |
| Stock | `remitos`, `remitositems`, `stock_afectacion` | 0,76 M / 1,42 M / 0,58 M | Kardex ya armado en la plataforma |
| Precios y costos | `productos_precio`, `costos` | 0,54 M | La lista vigente se elige por la fecha del nombre |
| Granos | `fijaciones`, `cereal_aplica_cporte` | 0,25 M / 0,22 M | Canje y cosecha medidos EJ24–26 |

**Primer entregable de la Fase 3:** el diccionario completo, tabla → campo → significado → entidad, generado desde `information_schema` con la VPN arriba.

## 4. Perfil de la historia

Lo que ya se sabe:

- **Cobertura:** de EJ11 (julio de 2010) a hoy, 16 ejercicios. Las métricas mensuales cierran contra los ejercicios anuales (control máximo 0,0002).
- **Quiebres medidos:**
  - el plazo de los cheques pasó de 190–210 días (EJ18–21) a 25 días (EJ26);
  - faltan dólares en los cobros desde EJ22;
  - devaluaciones de 2014, 2018–19 y 2023, y cepo de 2019–2025;
  - cambio de WACC por la fuente de financiación.
  - Los quiebres se marcan con variables indicadoras (Hampel y BIC en la tarea 3.1); no se borran.
- **Moneda:** la plataforma entrena y proyecta en **USD**, convirtiendo cada mes al tipo de cambio del mes. Hay series en pesos constantes de la tarea F0.21.

Lo que falta: completitud por año y por tabla a nivel operación, y los cambios del plan de cuentas. Se mide con la VPN arriba.

## 5. Hardware de esta PC

| Componente | Detalle | Implicancia |
|---|---|---|
| Placa de video | Intel Arc B580 | Sirve PyTorch con el índice `xpu`. Hoy el entorno tiene `torch 2.14.1+cpu` y no usa la placa |
| Procesador | AMD Ryzen 7 5700G, 8 núcleos | Alcanza para LightGBM y para Chronos-2 en su versión chica |
| Memoria | 31,3 GB | Alcanza para el panel de operaciones en DuckDB |
| Python | 3.12.5 en `desab-clarion-mcp/.venv` (torch y LightGBM instalados); 3.14 por defecto | Entorno propio en 3.12 para el motor |

En el servidor del cliente, si no hay placa de video, la inferencia corre en CPU. Lo que se entrena es liviano y los pronósticos quedan precalculados.

## 6. Arquitectura propuesta

```
MySQL gestion (sólo lectura, VPN)
   │  extracción incremental por marca de agua (fecha / IdTransaccion), de noche
   ▼
Capa de operaciones ── DuckDB + Parquet locales (grano = operación)
   │  cbtes · compras · valores · op_valores · ban_ctas_mov · asientos · remitos
   ▼
Motor de predicción (protocolo existente + escalón 4)
   │  escalón 0 ingenuo · 1 lineal · 2 LightGBM · 3 LSTM · 4 Chronos-2 / TimesFM 2.5
   │  reconciliación jerárquica y temporal (MinT) · Monte Carlo con los errores propios
   ▼
Tres estados integrados ── resultados (mes) ⇄ patrimonio (mes) ⇄ caja (día, por banco)
   │  relaciones aprendidas: días de cobro, stock y proveedores; financiamiento con iteración
   ▼
Indicadores de valor (pentágono) ── real · presupuestado · proyectado
   ▼
DESAB_plataforma (Starlette) ── rutas /api/motor/* ── pantallas editoriales existentes
```

**Recomendación:** integrar el motor en el servidor Starlette que ya existe, como un módulo `motor_proyeccion/` con sus rutas, en lugar de levantar un FastAPI paralelo. Las razones:

- Starlette es la misma base que FastAPI.
- La app ya tiene acceso, sesiones, caché e instalación en el servidor.
- Un segundo servidor duplicaría el login y el despliegue.

## 7. Licencias

| Modelo | Licencia | Uso |
|---|---|---|
| Chronos-2 | Apache 2.0 | Apto |
| TimesFM 2.5 | Apache 2.0 | Apto. No se usa TimesFM 3 |
| TabPFN-2 | Pesos comerciales sólo en la versión 2 | Fijar esa versión de los pesos; se verifica al instalar |
| TabICLv2 | A verificar el archivo LICENSE | No se usa hasta verificar |
| LightGBM, statsmodels, scikit-learn, PyTorch | MIT / BSD | Aptos |

## 8. Plan por fases, adaptado

| Fase | Qué se hace | Qué se reutiliza |
|---|---|---|
| 2 · Entorno | Python 3.12 propio, PyTorch para la Arc B580, paquetes fijados, prueba de cada modelo con una serie real, guía para PC y servidor | `.venv` actual como referencia |
| 3 · Datos | Capa de operaciones en DuckDB, diccionario completo, USD y pesos constantes, pruebas de cierre contra cada banco y de partida doble | `extract.py`, caja causal, reglas de `desab-base-hallazgos` |
| 4 · Predicción | Escalón 4 dentro del protocolo, WAPE y cobertura p10–p90, cobro por segmento, reconciliación MinT, re-entrenamiento semanal | Protocolo, escalones 0–3 y la prueba de caja de 155 cierres |
| 5 · Estados | Resultados, patrimonio y caja diaria por banco, puente económico-financiero, circularidad del financiamiento | `estados_proyectados.py`, `caja_multiescala`, cierre RT 54 |
| 6 · Indicadores | Real, presupuestado y proyectado en un mismo tablero | Pentágono y `valuacion/` |
| 7 · Escenarios | Reparto hacia abajo y hacia arriba, trazado de impacto, tornado con rango factible | Versiones, caja editable, palancas |
| 8 · Interfaz | Grilla única con dimensiones intercambiables y celdas reales, proyectadas y editadas diferenciadas | `pentagono/web`, `graf.js`, drill-down |
| 9 · Calidad | Pruebas automáticas, manuales y empaquetado | Dockerfile, Caddy, `LEEME_INSTALACION.md` |

## 9. Decisiones que necesitan tu aprobación

1. **Definición de capital.** El pedido define capital = deudores + bienes de cambio − proveedores + bienes de uso. La plataforma usa el capital **bruto**: los proveedores son una fuente con su tasa implícita dentro del WACC (11,13 % con interés, 0 % sin costo). Las dos definiciones dan el mismo EVA sólo si el WACC se ajusta en consecuencia. **Propuesta:** mantener la oficial y mostrar la neta como control.
2. **Moneda de entrenamiento.** **Propuesta:** USD como serie principal, que es la que hoy cierra contra los ejercicios, y pesos constantes por IPC como control. La proyección en pesos nominales sale con un escenario de inflación editable.
3. **Backend.** Integrar en Starlette, no crear un FastAPI paralelo.
4. **Cuentas bancarias.** Necesito la lista de qué cuenta de `ban_ctas_mov` es de qué banco, y cuáles se excluyen (fondos a rendir, caja de seguridad).
5. **VPN.** Para cerrar la Fase 1 con el inventario y el perfil de hoy, levantá la VPN. Corro las consultas en unos minutos, todas de lectura con `LIMIT` y agregados.
