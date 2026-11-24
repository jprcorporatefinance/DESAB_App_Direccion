# Tesorería (módulo de la plataforma)

Integra la app de flujo de fondos (`DESAB_cashflow_app`, puerto 8780) y reemplaza la tesorería anterior (`desab-estados/app/teso`). Muestra:

- la posición del día;
- la proyección diaria a 6 meses, consolidada y por sucursal;
- la conciliación con el mayor;
- la planificación editable.

La base del ERP se lee en modo READ ONLY (`db.py` de la raíz). Lo que se edita va a `DESAB_DIR_TRABAJO/tesoreria.sqlite`:

- fotos y versiones;
- ajustes, partidas a mano y reglas;
- parámetros e historial.

Cada cambio queda en dos lugares: en el historial propio (con valor anterior y nuevo) y en el historial común de la plataforma.

## Archivos

| Archivo | Para qué |
|---|---|
| `__init__.py` | `TITULO`, `rutas()` y `resumen()`. La primera vez que se cargan las rutas, migra el SQLite viejo. |
| `api.py` | Rutas bajo `/api/tesoreria/...` |
| `servicio.py` | Almacén y migración, foto del día, proyección, sucursales, resumen y actualización automática |
| `calculo.py` | Motor de la app original con un solo cambio: una vencida repartida en cuotas queda como una partida con `cuotas`, y no como una copia por cuota. Los números son los mismos. |
| `fuentes.py` y `consultas.sql` | Foto del día. Agrega las capas de la tesorería anterior: granos a cobrar y granos a pagar a productores. |
| `demo.py` | Foto de demostración, con `DESAB_DEMO=1` |
| `historia.py` | Historia diaria de caja y banco por familia de contrapartida (SQLite del módulo). Se carga sola con cada foto |
| `prediccion.py` | Riesgo de caja: banda P10-P90 por remuestreo de bloques reales, calibración, ritmo por calendario, ventanas de faltante y escalera de inversión (funciones puras) |
| `planificador.py` | Arma la respuesta del Planificador de caja |
| `directo.py` | Cash flow directo por banco y por caja: lo real del mayor por día y contrapartida, la proyección por medio de pago, las ediciones |
| `demo_directo.py` | Historia de demostración del cash flow directo (`DESAB_DEMO=1`) |
| `../static/vistas/tesoreria.js` | Las seis vistas y la grilla portada |
| `../static/vistas/planificador.js` | Planificador de caja |
| `../static/vistas/directo.js` | Cash flow directo (grilla por banco y caja, editable hacia adelante) |

## Rutas

**Lectura:**

- `GET estado`, `flujo` (con `?fecha=` para una foto anterior), `sucursales`, `resumen`, `parametros`, `historial` (con `?clave=`), `versiones`;
- `GET csv/diario` y `GET csv/partidas`.

**Escritura** (sólo con acceso de edición; con la clave de lectura devuelven 403):

- `POST actualizar`, `ajuste`, `manual`, `regla`, `parametros`.

## De dónde sale cada número

- **Posición del día (capas):** es el saldo del mayor a hoy, por cuenta. Las cuentas en dólares se valúan a `usd × TC de la foto`.
  - Bancos y caja: 1.1.01.01.001/007, 1.1.01.02.001/002, 1.1.01.03.
  - Inversiones: 1.1.01.02.003/004, 1.1.02, 1.1.03.03.008.
  - Cheques de terceros: 1.1.01.01.002.
  - Granos a cobrar: 1.1.03.01.001.002/003/007.
  - Granos a pagar: 2.1.01.01.001.003/006 y 2.1.01.01.004.002.
  - Cheques propios: 2.1.01.01.004.005.
  - **Posición neta** = suma de las seis capas.
- **Posición ampliada:** es la de la app original. Suma el disponible más las partidas con fecha (clientes, cheques, granos valorizados, proveedores y deuda), ponderadas por probabilidad.
- **Proyección:** sale de la foto del día (`consultas.sql`) más las reglas recurrentes, las partidas a mano y los ajustes. Funciona igual que en la app original: días hábiles, recupero de vencidas y probabilidad. Ver el `LEEME.md` de `DESAB_cashflow_app`.
- **Caja mínima:** por defecto es la de la plataforma, 2,95 M USD (`config.CAJA_MINIMA`) por el TC de la foto. Si en Parámetros se carga un colchón en pesos mayor que 0, se usa ése.
- **Necesidad de financiamiento:** es lo que falta para llegar a la caja mínima en el peor día del horizonte.
- **Sucursales:** el saldo propio de cada una es el disponible asignado más su flujo acumulado. Si queda negativo en el peor día, eso es lo que la central le financia. Bancos, impuestos, deuda, cheques propios y corredores son de la central.
- **Montos:** el cálculo corre en pesos. Las vistas muestran USD por defecto, al TC de la foto, y se pueden pasar a pesos con el filtro «Moneda».

## `resumen()` (para Dirección y el cierre)

Devuelve un dict en USD con estos datos:

- fecha de la foto;
- `disponible` (bancos y caja), `inversiones`, `cheques_terceros`, `cheques_propios`, granos a cobrar y a pagar;
- `posicion_neta`;
- `saldo_minimo` y `fecha_saldo_minimo` (6 meses);
- `necesidad_financiamiento`;
- `top_sucursales`: las 3 que más necesitan, sin contar la central.

No va a la base: queda guardado en la tabla `resumen` y se recalcula sólo si cambió la foto o algo editado. Con la base real, el recálculo tarda unos 6 s; si no cambió nada, devuelve el guardado en milisegundos.

## Planificador de caja

Pantalla **Tesorería › Planificador de caja**: la caja día por día a 4, 6 u 8 semanas, con tres respuestas arriba (¿cuándo busco fondos?, ¿cuánto puedo invertir?, ¿qué tan confiable es?), la franja de riesgo, las ventanas de faltante con su costo, la escalera de inversión a 1-28 días y la tabla diaria. Todo en USD al TC de la foto. Ruta: `GET /api/tesoreria/planificador` (parámetros: `dias`, `criterio=prudente|esperado`, `centro=mixto|historia|partidas`, `caja_min`, `tna_inv`, `tna_fin`, `eventos`).

- **Historia:** consulta `caja_diaria` (consultas.sql). Neto diario de caja y bancos desde 2022, partido en familias según la otra cuenta del asiento: cobranzas, valores depositados, proveedores, cheques propios, impuestos, sueldos, deuda, inversiones, gastos y otras. Primera carga: unos 12 s (9.581 filas con la base real). Después sólo se relee la última semana. Se actualiza sola al final de cada foto (con `DESAB_ACTUALIZAR_TODO_HORA` o `DESAB_ACTUALIZAR_HORA` queda cargado el día anterior cada mañana). Los movimientos caja ⇄ inversiones no cambian la liquidez y no cuentan.
- **Qué mostró la prueba con los datos reales (1.413 días):** el neto diario no tiene patrón útil. Promedio cercano a cero, desvío de unas 390 mil USD por día. Ni el ritmo por día de la semana y parte del mes ni el promedio de 90 días le ganaron a «cero» al predecir el acumulado a 7, 14 y 28 días (error medio 203 contra 179 mil USD a 7 días). Las entradas y las salidas de DESAB se compensan. Por eso la historia se usa para medir el riesgo, no para adivinar el nivel.
- **Franja de riesgo (P10-P90):** remuestreo de bloques de días hábiles reales, escalados por la intensidad del mes (junio y julio mueven unas 3 veces más que noviembre). El largo del bloque (5, 10, 15 o 20 días) se elige probando los últimos 12 meses. Cobertura medida con el último cierre (objetivo 80 %): 77 % a 7 días, 73 % a 14 y 81 % a 28. Es conservadora porque incluye todo el movimiento aunque una parte ya esté en las partidas; `escala_riesgo` en Parámetros la achica o la agranda.
- **Línea esperada:** `mixto` (recomendado) toma de Tesorería lo firme (cheques propios, deuda y préstamos, y las reglas de sueldos, impuestos y gastos), los cheques de terceros de la cartera sin bajar del ritmo habitual, y del ritmo histórico lo variable (cobranzas, proveedores, otros). `historia` usa sólo el ritmo histórico. `partidas` usa sólo la proyección de Tesorería, que sigue en revisión (ver Pendiente).
- **Decisiones:** `prudente` decide con el borde bajo de la franja (P10) y `esperado` con la línea central. Faltante = caja mínima menos el camino. Costo = faltante diario por la TNA de financiamiento. Invertible = lo que el camino deja por encima de la caja mínima durante todo el plazo, con tope en lo que hay en caja y bancos (lo ya invertido no se vuelve a invertir). Las TNA de inversión (30 %) y de financiamiento (45 %) son **supuestos**: cargar las vigentes en la pantalla («Guardar como estándar») o en Parámetros (`tna_inversion`, `tna_financiamiento`).
- **Probar un movimiento:** suma un ingreso o egreso puntual al camino y recalcula al instante. No se guarda.
- **Seguimiento:** compara el saldo proyectado el día anterior con el real de cada foto (tabla `versiones`). Aparece cuando hay fotos de dos días seguidos.

## Cash flow directo (por banco, caja y cartera de valores, con drill-down)

Pantalla **Tesorería › Cash flow directo**: grilla conceptos × días para el consolidado, cada banco, la Caja y la **Cartera de valores**. Se elige un mes cualquiera o las próximas 4 semanas. Los días pasados vienen del sistema y no se editan. Los futuros se proyectan y se editan, por concepto o por sub-concepto, en una cuenta (el consolidado suma). Todo en USD: las cuentas en pesos al TC de la foto, las de dólares en dólares.

Rutas:

- `GET /api/tesoreria/directo?mes=AAAA-MM|semanas=4|desde=&hasta=&ent=<cuenta|consolidado>&cartera=0|1`
- `POST /api/tesoreria/directo/editar {entidad, fecha, concepto, sub, importe, nota}`. `sub` vacío fija el total del concepto; `importe` nulo borra la edición.
- `POST /api/tesoreria/directo/restablecer {entidad?, desde?, hasta?}`: borra las ediciones desde hoy (o desde `desde` si es posterior) y vuelve a lo que estima el sistema. Sin `entidad`, todas las cuentas. Queda en el historial qué se borró. En pantalla: «⟲ Restablecer (N cambios)», con alcance este período / esta cuenta / todas.
- Meses: cualquiera desde la apertura (`directo_desde`, julio 2024), con ‹ › o el selector. Lo pasado se arma solo con el sistema; las ediciones quedan guardadas en `directo_ediciones2`.
- `GET /api/tesoreria/directo/cheques?fecha=&concepto=&ent=&sub=` (los cheques de una celda)
- `POST /api/tesoreria/directo/actualizar`

### Cartera de valores y endosos

Las cuentas 1.1.01.01.002 (cheques de terceros, cupones de tarjeta agro y transferencias en tránsito) son una cuenta más, incluida en el consolidado (se puede sacar con la casilla).

- **Recibido:** el cheque entra como ingreso («Cheques de terceros recibidos») el día que se recibe del cliente.
- **Endosado:** sale como egreso («Proveedores pagados con cheques de terceros») el día del endoso.
- **Depositado:** pasa al banco y queda como movimiento interno («Valores depositados» en la cartera, «Cheques depositados acreditados» en el banco).

Así se ve todo bruto y se netea solo. El saldo de la cartera es lo que hay en cheques.

### Lo real

Consulta `directo_real`:

- **Reparto:** cada renglón de una cuenta propia se reparte entre las otras cuentas del asiento.
- **Sub-concepto:** se identifica con el tercero del comprobante. Primero se busca en caja, después en el subdiario de bancos (cliente del cheque depositado) y por último en el asiento. Impuestos, sueldos, gastos, deuda y movimientos internos usan la cuenta contable.
- **Cuadre:** suma exactamente el mayor de las cuentas propias. En sep–oct 2026 dio −3.230.346.837 ARS, igual que la contabilidad.
- **Carga:** se guarda desde `directo_desde` (2024-07-01) en tramos de 61 días. La primera carga tarda unos 70 s con la base real; después sólo se releen los últimos 10 días.
- **Nivel 3:** la consulta `directo_valores` guarda cada cheque y cupón: recibido (cliente), endosado (proveedor), depositado (banco) y cheques propios debitados.

**Cobranzas «sin especificar».** En DESAB el 55 % de los cheques y casi todas las transferencias entran como «COBRANZA SIN ESPECIFICAR», sin cliente.

- En los e-cheqs el cliente se recupera cruzando el número de cheque con `directo_valores`.
- Las transferencias quedan como «Cobranza sin especificar (cliente a imputar)».
- Los débitos de cheques propios diferidos («Proceso Diferidos») no traen proveedor. El cheque se ve en el nivel 3.

### La proyección, por medio de pago

- **Cheques en cartera:** la parte que históricamente se deposita va al vencimiento más el clearing (`dias_clearing`). El resto se endosa a los días habituales entre recibir y endosar, medidos con los cheques reales.
- **Cobranzas a vencer:** según con qué paga cada cliente.
  - Efectivo: a la Caja.
  - Transferencia: pasa por la cartera y se acredita el mismo día.
  - Cheque y tarjeta: entran a la cartera y después se depositan o se endosan como arriba.
- **Proveedores:**
  - Transferencia: el día.
  - Cheque propio: al plazo habitual.
  - Efectivo: de la Caja.
  - Parte con cheques de terceros: no se proyecta acá. Los endosos de la semana se asignan a esos proveedores, y si no hay ninguno quedan «a asignar».
- **Ritmo real:** lo vencido y las obligaciones mensuales (cobranzas, proveedores, sueldos, impuestos, gastos, productores) se proyectan con el promedio de los últimos 3 meses. Se descuenta lo ya hecho en el mes y lo que tiene fecha cierta, y el resto se reparte con el perfil por día del mes.
- **Sub-conceptos de las obligaciones:** las cuentas de las reglas de Tesorería.

### Ediciones y velocidad

- **Ediciones:** se guardan en la tabla `directo_ediciones2` (entidad, fecha, concepto, sub), con historial.
  - Editar un sub-concepto cambia sólo ese sub-concepto.
  - Editar el concepto fija el total; la diferencia queda como «Ajuste manual del total».
  - Valen hasta que el día pasa y lo real las reemplaza.
- **Velocidad:** un mes se arma en unos 9 s la primera vez (4 s son la proyección de Tesorería) y en unos 3 s después.

## Actualización

- **Botón «Actualizar»:** con la base real tarda unos 95 s, de los cuales 66 s son la consulta de saldos del mayor.
- **Actualización automática:** con `DESAB_ACTUALIZAR_HORA=07:30`, al arrancar toma la foto si no hay una del día, y después la toma de lunes a viernes a esa hora. Sin esa variable, la foto sólo se toma con el botón; la app original, en cambio, la tomaba siempre al arrancar.

## Migración

Al cargar las rutas se copia una sola vez lo que haya en `flujo_fondos.sqlite` de la app anterior, sin pisar nada:

- busca en `DESAB_FLUJO_SQLITE`, en `~/jpr/DESAB_extracciones/flujo/` y en `~/DESAB_extracciones/flujo/`;
- copia fotos, ajustes, partidas a mano, reglas, parámetros, historial y versiones;
- queda anotado en la tabla `migracion` y se ve en Planificación › Historial.

## Pendiente

- **Validar los supuestos de la app original contra la base real.** Esta integración es la primera corrida real, y la proyección todavía no sirve para decidir. Con la foto del 22/10/2026 da un saldo mínimo de −97 M USD:
  - **Proveedores:** −104 M USD en el horizonte. Las vencidas de `ctacte_prov` se pagan al 100 % en 10 días.
  - **Clientes:** 44.953 partidas vencidas, con un detalle de 40,6 M USD contra 111,7 M USD en el mayor. Revisar `ctacte.Saldo` o pasar a la fuente «aplicaciones».
  - **Certificados CER:** 290 M USD en el detalle contra 0 en el mayor (moneda o importe mal leído). Inflan la posición ampliada (granos valorizados 303 M USD); la posición por capas no los usa.
  - **Cheques de terceros:** 3,3 M USD en el detalle contra 12,1 M USD en el mayor.
  - **Préstamos:** `pbi_deuda_financiera` sólo trae 3 vencimientos, contra 18,4 M USD en el mayor.
  - **Pizarra de granos:** vencida desde 2025.
  - **`TipoOperacion` de contratos:** sin confirmar con Sistemas.
- **Probar las ediciones desde el navegador.** Los diálogos se probaron por la API; en el navegador sólo se vio que abren.

## Modelo de cobranza (desde el 28/10/2026)

Las FC/ND de clientes **por vencer** ya no se proyectan con «vencimiento + `atraso_clientes_dias`» y probabilidad `prob_clientes`: usan el modelo de árboles (HistGradientBoosting) ganador del backtest de `prediccion/cobranza_red.py`.

- `prediccion/cobranza_produccion.py` lo entrena con toda la historia de etiqueta conocida y escribe `datos/prediccion/cobranza_modelo.json`: atraso esperado y porción en caja de cada factura abierta, más un respaldo por cliente (facturas posteriores a los datos) y uno global. Se vuelve a correr cuando llegan extractos nuevos (~1 min).
- `cobranza_modelo.py` reparte cada factura en 10 fechas de igual peso (atraso esperado + deciles del error en validación), descarta las anteriores a hoy y usa como probabilidad la porción que el cliente cobra en caja.
- Las vencidas siguen con `recupero_vencidos`. Una partida ajustada a mano deja de usar el modelo. Se apaga con el parámetro `modelo_cobranza = false`.
- Error fuera de tiempo: 25 % semana a semana, −3 % / +16 % a 13 semanas, sesgo +5,7 % (proyecta de más).

## Pronóstico de la caja con red neuronal (19/11/2026)

- `python -m tesoreria.pronostico_hist` — historia diaria desde 2010-07 (mayor de caja, bancos y cartera; cheques propios y de clientes), sólo SELECT, a `datos/tesoreria_pronostico/historia.sqlite` (≈ 3 min la primera vez; después incremental).
- `python -m tesoreria.pronostico_caja` — entrena y prueba walk-forward (≈ 13 min): red por causa + red del saldo (pronostico_neto.py), corrección por el error y combinación con la referencia estacional; guarda `pronostico.sqlite` y `resumen.json`.
- API `GET /api/tesoreria/pronostico?corte&desde&hasta&agr=dia|semana|mes|trimestre|anio` (pronostico_api.py). Vista: tablero /pentagono/ › Caja diaria › «La caja que viene, contra la que fue».
- Error medio del saldo fuera de muestra (185 cierres): 0,68 M a 7 días, 1,13 a 30, 1,54 a 90, 1,76 a 180, 2,43 a 365 (M USD).
- Correr los dos comandos después de cada cierre de mes.

## Caja multiescala del EJ27 (22/11/2026, fase 4 del plan de valor)

- `python -X utf8 -m tesoreria.caja_multiescala` (≈ 6 min con VPN, después de cada foto) → `datos/tesoreria_multiescala/caja_multiescala.json` y `proy_<foto>.json` (cada proyección congelada).
- API `GET /api/tesoreria/multiescala?escala=dia|semana|mes|trimestre|anio&desde=&hasta=&detalle=1&verificar=1` (`caja_multiescala_api.py`); `POST …/multiescala/actualizar` (edición).
- Disponible = caja + bancos + FCI (cuentas comitentes 1.1.01.02.003/004 y 1.1.02.01.000.001; desde el 23/11, pedido de JPR), sin cartera, del 01/07/2026 al 30/06/2027: real del mayor al BNA divisa del día (sin el asiento de apertura, con fila de diferencia de cambio), proyectado = caja por causa sin corrimientos + cronograma de deuda validado contra el mayor; el proyectado de un día pasado es la última proyección congelada antes de ese día.
- Cuadra al centavo entre escalas (`verificar`) y contra el mayor por mes (`cuadre_mayor`). Método y validación: `entregables/NOTA_CAJA_MULTIESCALA_20261122.md`.
- **La proyección a 6 meses quedó validada contra el mayor el 22/11** (deudores, proveedores, CER, cheques y préstamos: ver `validacion` del JSON). Lo de «Pendiente» de arriba es historia de la app original.
