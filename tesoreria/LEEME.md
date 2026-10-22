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
| `../static/vistas/tesoreria.js` | Las seis vistas y la grilla portada |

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
