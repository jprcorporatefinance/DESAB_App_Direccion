# Motor de proyección · Fase 3: capa de datos

JPR Consulting · DESAB S.A. · 23/11/2026

## 1. Conclusión

La historia completa de DESAB ya está en un almacén propio, operación por operación: 9 millones de renglones de jul-2009 a nov-2026, en DuckDB local (318 MB). De la base del cliente sólo se leyó, con transacción READ ONLY.

Las siete pruebas de integridad pasan. En el camino aparecieron tres hechos del ERP que cambian cómo se arma la caja y cómo se pasa a dólares:

1. **La posición de cada banco sale de la contabilidad, no del libro banco del ERP.** En las cuentas principales (Galicia 303-0, Provincia y Nación), el registro contable viene de los extractos que importa Tesorería y no coincide con el libro banco (`ban_ctas_mov`). La cadena contable de saldos cierra en el 100 % de los casos.
2. **En las facturas en pesos, el campo de precio en dólares a veces trae pesos.** Es un error de carga del ERP: sólo en abr-26 sumaba 3.662 M «USD». La regla correcta para esas facturas es precio en pesos ÷ cotización de la factura.
3. **La venta de granos entra por tres vías, y la principal es el corredor.** En EJ26 fueron 44,4 M USD contables:
   - unos 27 M por liquidaciones de corredores (`ctacte_corredor`);
   - unos 14 M por liquidaciones secundarias (`lsg_liquidaciones`);
   - el resto por facturas comunes.

   *Corrección al primer borrador:* `lpg_liquidaciones` no es la venta sino la copia informada a ARCA de las **compras** a productores, cuyo documento en el ERP es el certificado CEC.

```
MySQL gestion (sólo lectura)          DuckDB local motor.duckdb (grano = operación)
  cbtes + cbtesitems        ──────►   ventas      1.334.208 renglones   jul-09 → nov-26
  compras + comprasitems    ──────►   compras       404.984
  valores                   ──────►   cobros        304.423
  op_valores                ──────►   pagos         318.227
  ban_ctas_mov              ──────►   banco_mov     309.679
  asientos + asientos_items ──────►   asientos    6.302.851             mar-10 → nov-26
  ctacte_corredor           ──────►   granos_corredor 123.766           venta de granos por corredor
  lsg_liquidaciones         ──────►   granos_venta      3.391           venta de granos, liquidación secundaria (desde jul-15)
  certificados_c            ──────►   granos_compra    53.681           compra de granos al productor (CEC/CEB, con canje)
  remitos + remitositems    ──────►   stock_mov     1.464.592           kardex físico
  costos                    ──────►   cat_costos + costos_fotos         tabla de costos (foto diaria: el ERP sólo guarda 12 meses)
  catálogos (11)            ──────►   cat_*  (artículos, rubros, cuentas, bancos, sucursales, clientes, proveedores, apertura/cierre, cereales, depósitos, costos)
                                         │
                                         ▼
                              tc_diario · ipc_mensual · vistas v_ventas, v_cobros, v_pagos, v_compras, v_banco,
                              v_granos_venta, v_granos_compra, v_stock
                              (dólares, pesos constantes, dólares constantes)
```

## 2. Qué se construyó

| Archivo | Qué hace |
|---|---|
| `config.py` | Rutas, dispositivo y cuentas de caja, todo por variables de entorno. Usa la conexión de sólo lectura de la plataforma (`db.py`) |
| `extraer.py` | Extracción incremental a DuckDB. La primera vez baja toda la historia en tandas: 27 minutos. Después re-baja los últimos 3 meses, porque Clarion registra correcciones con fecha pasada |
| `diccionario.py` | Inventario vivo de la base (767 tablas, 540 con filas, unos 37,3 millones de filas, 53,4 GB) y el mapeo de los 162 campos extraídos a su origen en Clarion → `datos/diccionario/DICCIONARIO.md` |
| `monedas.py` | Tipo de cambio diario, índice de precios y las vistas en dólares, pesos constantes y dólares constantes |
| `pruebas.py` | Las siete pruebas de integridad → `datos/pruebas_integridad.json` |

**Uso diario:**

```bash
motor_proyeccion/.venv/Scripts/python.exe -X utf8 -m motor_proyeccion.extraer
```

```bash
motor_proyeccion/.venv/Scripts/python.exe -X utf8 -m motor_proyeccion.monedas
```

```bash
motor_proyeccion/.venv/Scripts/python.exe -X utf8 -m motor_proyeccion.pruebas
```

## 3. Pruebas de integridad

| Prueba | Resultado | Lectura |
|---|---|---|
| Partida doble (debe = haber en cada asiento) | **Cumple** | De 1.917.821 asientos, 51 vienen descuadrados, pero de a pares que se compensan (por ejemplo, +1.000 M y −1.000 M el mismo día). El neto de los 51 es $ 19,68 |
| Activo = Pasivo + PN | **Cumple** en el acumulado | En 9 de 200 meses la suma no da cero porque un par de asientos quedó partido entre dos meses. El caso más grande es feb-26 (+58 M de pesos), que vuelve a cero en mar-26. El acumulado final es cero |
| Caja contra bancos | **Cumple** | 31 cuentas de caja y 174 cuenta-ejercicios: apertura siguiente = apertura + movimientos del ejercicio en el 100 % |
| Jerarquía de ventas | **Cumple** | En los 209 meses, rubros, sucursales y días suman el total. Los 1.334.208 renglones tienen importe en dólares |
| Ventas contra la capa de métricas | **Cumple** | La facturación con IVA de `desab_bi` queda entre 15,5 % y 23,3 % sobre el neto extraído en cada ejercicio EJ11–EJ26. Es la alícuota media de IVA (21 % y 10,5 %): la extracción es completa y estable |
| Granos contra la contabilidad | **Cumple** | De lo asentado en las cuentas 4102 (ventas commodities), entre 98 % y 100 % se abre hasta una operación del almacén en cada ejercicio EJ19–EJ26, medido en dólares |
| Kardex: transferencias | **Cumple** | Lo que sale de un depósito entra en otro: por artículo y día, el neto es cero en 99,9 % de las transferencias y de los remitos de origen desde EJ20 |

**Sobre el libro banco:** contra la contabilidad cuadra el 66 % de los meses-cuenta. En las cuentas chicas cuadra en más del 90 % (por ejemplo, Itaú 93 %). En Galicia 303-0, Provincia y Nación no cuadra con ninguna regla de fechas ni de estado: su registro contable viene de los extractos bancarios. Queda como detalle de cheques emitidos y transferencias, no como fuente del saldo.

## 4. Granos y stock

**Venta de granos.** La vista `v_granos_venta` junta corredores y liquidaciones secundarias. Cada renglón lleva dos importes:
- **contable:** lo que DESAB asentó en 4102 por esa transacción. Así la venta cierra con los estados contables;
- **del documento:** lo que dice la liquidación.

No se elige uno por regla porque no hay una sola. En las LSG el asiento sigue el precio de referencia × kilos en el 90 % de los casos, pero no en todos.

| Ejercicio | Venta contable (M USD) | Toneladas (miles) | Compra al productor, asiento 5102 (M USD) | Toneladas (miles) | Canje en la compra |
|---|---:|---:|---:|---:|---:|
| EJ20 | 44,6 | 232 | 40,7 | 213 | 76 % |
| EJ22 | 50,6 | 180 | 38,5 | 146 | 71 % |
| EJ24 | 36,6 | 147 | 30,5 | 124 | 73 % |
| EJ25 | 41,6 | 180 | 37,2 | 162 | 73 % |
| EJ26 | 41,3 | 175 | 31,0 | 136 | 79 % |

La venta no incluye la parte que entra por facturas comunes, que ya está en `v_ventas`.

**Corrección del 23/11 (Fase 4):** la primera versión de esta tabla contaba dos veces la compra. Cada compra al productor tiene una liquidación **parcial** (P), que lleva el asiento, y una **final** (F) con los mismos kilos, que sólo asienta la diferencia de precio (neto ≈ 0). En EJ26: P 135 mil t / 32,1 M USD asentados; F 138 mil t / −1,3 M USD asentados. `v_granos_compra` ahora toma el USD del asiento 5102 y las toneladas sólo de P y T. Con eso la brecha de 100 mil t desaparece.

**Lo que queda abierto en granos:**
- **Venta mayor que la compra en EJ22–26:** se vendieron entre 20 y 38 mil t por año más de lo comprado (EJ26: 175 contra 136). Una parte es producción propia (7 mil t marcadas «P.Producción» en EJ26) y otra, grano de la campaña anterior. Se mide con el stock de granos en la Fase 5.
- **Años sin detalle:** hasta EJ14 la venta de granos se asentaba sin comprobante, y en EJ15–EJ18 una parte (20 % a 37 %) todavía. Esos años el motor usa el total mensual contable.

**Stock.**
- `stock_mov` es el kardex físico: 1,46 millones de renglones de remitos. El sentido es I (ingreso) o E (egreso); el renglón vacío no mueve stock.
- La tabla de costos del ERP sólo guarda los últimos 12 meses y se reescribe. Desde hoy se guarda una foto por día (`costos_fotos`), así que la historia se arma de acá en adelante.

## 5. Moneda homogénea

| Serie | Regla | Para qué |
|---|---|---|
| **Dólares** (principal) | Factura en dólares: cantidad × precio en dólares. Factura en pesos: cantidad × precio en pesos ÷ cotización de la factura. Cobros y pagos: importe en dólares del ERP; si falta, pesos ÷ tipo de cambio del día | Entrenar y proyectar |
| **Pesos constantes** (control) | Pesos × índice base ÷ índice del mes, con la inflación mensual del BCRA | Control |
| **Dólares constantes** | Dólares × 1,025^años, con la inflación de EE.UU. que usa el pentágono | Comparar ejercicios en términos reales |

**Tipo de cambio diario:** es la mediana de las cotizaciones que usó el propio ERP cada día.
- 5.332 de 6.355 días tienen dato; los demás toman el último disponible.
- Contra el dólar BNA mensual, la diferencia mediana es 4,6 % y el percentil 95 es 10,6 %. Es esperable: el BNA es un promedio del mes y el ERP usa la cotización de cada operación.

**Advertencia sobre los pesos constantes.** De 2007 a 2015 el INDEC estuvo intervenido. La inflación oficial de 2009–2013 ronda 10 % anual, cuando la real era bastante mayor, así que la serie en pesos constantes sobreestima el crecimiento real de esos años. Por eso los modelos se entrenan en dólares.

## 6. Perfil de la historia

- **Cobertura:**
  - ventas, compras, cobros, pagos y libro banco, desde jul-2009;
  - asientos, desde **mar-2010**: el EJ10 contable está incompleto;
  - los modelos usan EJ11 en adelante.
- **Peso de las facturas en pesos:** entre 24 % y 45 % de los renglones de venta desde EJ12, sobre todo combustibles. Esas facturas se convierten con la cotización de la factura.
- **Cobros sin importe en dólares:** casi 0 % hasta EJ21; después 5,8 % en EJ22, 17,2 % en EJ24, 25,5 % en EJ26 y 32,3 % en EJ27. Se convierten con el tipo de cambio del día. El quiebre ya estaba medido en sesiones anteriores.
- **Datos raros:** facturación negativa en feb-2013 (las notas de crédito superaron a las facturas) y 51 asientos partidos de a pares.

## 7. Decisiones

Aprobadas el 23/11/2026:
- la posición bancaria sale de la contabilidad;
- entran las 31 cuentas de caja, sin comitentes;
- se completa la capa con granos, stock y costos (hecho).

Queda pendiente programar la extracción nocturna a las 2:00 en el servidor. Se hace al instalar el motor allá, porque es un cambio en el servidor del cliente.
