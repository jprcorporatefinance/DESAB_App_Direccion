# Granos y cobertura

Módulo de la plataforma DESAB. Cubre el mercado de A3 Mercados (ex Matba Rofex), la posición de granos del ERP, el canje que se va a cobrar en granos, el registro de coberturas con su resultado diario y la propuesta de cobertura según las reglas de la consultoría.

## Archivos

| Archivo | Para qué |
|---|---|
| `__init__.py` | `TITULO`, `rutas()` y `resumen()` |
| `mercado.py` | Baja los ajustes de A3: futuros agro, dólar y opciones. Los guarda en `granos.sqlite`, tabla `ajustes`. También arma curvas, posición de cosecha, DLR con tasa implícita y el programador diario |
| `posiciones.py` | Lee el ERP en sólo lectura: contratos, entregas, compras con precio, certificados, pizarra BCR, deuda de clientes, cobros en granos y cuentas de granos en pesos. Arma contratos, libro de acopio, canje esperado y pesos. Tiene caché de 15 minutos y foto de respaldo |
| `cobertura.py` | Calcula exposición y valuación. Tiene el registro de coberturas (alta, cambio y baja con historial), el MTM, la propuesta, el carry, el dólar y el resumen. Los parámetros se pueden editar |
| `primary.py` | Conector de sólo lectura a la API Primary: token, precios en tiempo real y posiciones de la cuenta. Rechaza cualquier ruta de órdenes |
| `prueba.py` | `python -m granos.prueba` prueba sin red ni base: Primary contra un servidor simulado, la paginación de A3 y los símbolos |
| `../static/vistas/granos.js` | Pantallas Mercado, Posiciones, Coberturas y Canje y cosecha |

## Rutas (`/api/granos/...`)

| Ruta | Qué devuelve |
|---|---|
| `resumen` | El resumen para Dirección y el cierre |
| `mercado` | Curvas de hoy, de hace una semana y de hace un mes. Posición de cosecha, DLR, ajustes, tamaño de contrato, carry y estado |
| `mercado/actualizar` (POST) | El botón: baja de A3 en segundo plano |
| `mercado/estado` | Estado de la bajada |
| `serie?simbolo=` | Historia de un símbolo |
| `opciones?subyacente=` | Opciones de un subyacente |
| `posiciones` | Exposición por cereal y mes, valuación, libro de acopio, base, contratos y propuesta |
| `contratos` | Contratos de venta abiertos (`?todos=1` trae también los cerrados) |
| `canje` | Canje por tramo, cliente y plaza, con las posiciones de cosecha |
| `coberturas` | GET: operaciones con MTM. POST: alta |
| `coberturas/{id}` (POST) | Cambio o cierre: `{datos, motivo}`. Baja: `{accion:"baja", motivo}` |
| `propuesta?agrupar=campaña\|posición` | Propuesta de granos, carry y dólar |
| `dolar` | Pesos de granos, DLR y propuesta |
| `parametros` | GET o POST |
| `tiempo-real` | Primary, si está configurado; si no, el aviso |
| `historial` | Historial del módulo |

Agregá `?refrescar=1` para releer la base sin esperar la caché.

## A3: API pública y paginación

`GET https://apicem.matbarofex.com.ar/api/v2/closing-prices?segment=Agropecuario|Monedas&type=FUT|OPT&excludeEmptyVol=false&from=&to=&page=&pageSize=`

- La respuesta trae `{data, page, pageSize, totalEntries}`.
- Por defecto pagina de a 100. Acepta `pageSize=5000`: se pide de a 5000 y se recorren las páginas hasta cubrir `totalEntries`.
- Se baja un mes por pedido.
- Las opciones van con `type=OPT`; `OPC` no devuelve nada.

Cómo se guarda y se actualiza:

- Futuros: unos dos años.
- Opciones: las de los últimos 45 días.
- Al arrancar, completa lo que falte.
- Después baja sola los días hábiles pasadas las 17:30 (el ajuste de soja y maíz se fija a las 17:00). También se puede bajar con el botón.

El tamaño de contrato se verifica con A3 dividiendo las unidades de interés abierto por los contratos: soja, maíz, trigo y girasol dan 100 t.

## Cómo calcula

**Contratos.** En `contratos` sólo hay ventas a exportadores (CVT).

- Una familia es el contrato base más sus hijos de fijación. Lo fijado es la suma de los hijos.
- Lo entregado se toma de las cartas de porte aplicadas (CVT o CCV) al base y a los hijos.
- Tipos 1, 2 y 4 son precio hecho. Tipos 3, 5 y 8 son a fijar.

**Posición con precio** (por cereal y cosecha) = compras con precio − ventas con precio.

- Compras con precio: certificados CEC liquidados (F/T) más compras directas LPC, FCC y LFC.
- Las ventas y las compras a fijar se compensan entre sí.

**Canje esperado.**

- Parte de la deuda en USD de cada cliente por tramo de vencimiento (`pbi_deuda_clie_item`, «Deuda u$s», última foto).
- Se multiplica por la parte que el cliente pagó con certificados CER en 24 meses.
- Se reparte según su mezcla de cereales (certificados de 24 meses).
- Cada tramo va a su mes de cosecha.
- Toneladas = USD ÷ (futuro × (1 − gastos)).

**Exposición** por cereal y mes = físico con precio + canje − ventas con precio sin entregar + coberturas (las ventas de futuros restan).

- Se valúa con el futuro del mes o el siguiente que cotice.
- Se muestra la sensibilidad a ±10 USD/t.

**Propuesta.** Contratos de 100 t por cereal y posición, con la exposición neteada por símbolo.

- «Por campaña» (el modo por defecto) lleva cada mes a su posición de cosecha. Lo disponible va a la posición más cercana con interés abierto.
- Costo = comisión × nocional + garantía × WACC × días/365.

**Pesos.**

- Se toman las cuentas de granos en pesos: 1.1.03.01.001.003 y .007, 2.1.01.01.001.003 y .006.
- Se suman las ventas en pesos con precio sin entregar.
- El neto se compara con la curva de DLR: tasa implícita contra la devaluación esperada, que es un parámetro.

## Supuestos a validar (marcados en pantalla)

1. **Libro de acopio.** El método se calibró con la cosecha 24/25, que está cerrada. Da −4,5 % en soja, −1,0 % en maíz, −3,8 % en trigo y −0,1 % en girasol. Ese desvío es el error de medición. Hay que confirmar con el área de Granos que las compras con precio sean CEC F/T + LPC/FCC/LFC.
2. **TipoOperacion 1/2/3.** Se toman las tres como ventas. Las 2 y 3 tienen proveedor (venta cedida a Bunge u otro proveedor, o venta de otra sucursal).
3. **Canje en kilos fijos.** El canje esperado se trata como pactado en kilos fijos y por eso se cubre. Si el canje se pacta en USD al precio del día del cobro, no hay riesgo de precio.
4. **Gastos del canje.** Se usa 6 % del futuro (flete corto, comisión y secada).
5. **Comisión y garantía.** Comisión 0,2 % del nocional y garantía 8 %. Hay que cargar la garantía real en cada operación.
6. **Cebada.** Se valúa con el trigo. Sorgo y cebada no tienen futuro líquido: se cubren con forward.
7. **Devaluación esperada.** Está sin cargar; va en Parámetros.

## Tiempo real (Primary)

Hacen falta `PRIMARY_USER`, `PRIMARY_PASSWORD`, `PRIMARY_ACCOUNT` y `PRIMARY_ENTORNO` (`prueba` o `produccion`). Se cargan como variable de entorno o como archivo `*_FILE`. Los da el agente (ALyC).

El conector está probado contra un servidor simulado. Falta probarlo contra Primary real.

No envía órdenes.
