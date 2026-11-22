# Tesorería · registro de estimaciones y aprendizaje

Cada estimación de caja se congela antes de conocer lo real (`est_*.json`: diario por concepto, método, parámetros y
código). Cuando llega lo real, `python -m tesoreria.contraste <id>` mide el error por semana y por concepto. Cada desvío se
explica con una de las hipótesis de abajo: se confirma, se corrige el método (parámetro o código) y se anota acá qué
cambió. **No se corrige un número a mano sin decir qué hipótesis falló.**

Las estimaciones congeladas (`est_*.json`) y los contrastes (`*.contraste.json`) están en
`datos/tesoreria_estimaciones/`, fuera del repositorio porque son datos de la empresa. Este registro es la única versión
y se versiona con el código.

---

## est_20261107_nov · hecha el 07/11/2026 sobre la foto del 26/10 (TC 1.528)

**Resultado:** saldo inicial 9,81 M USD. **Al 30/11: −9,38** (≈ −14,4 si se confirma H3). Mínimo del horizonte −10,45
(01/03/2027).

| Semana | Cobranza | Cheques de terceros | Granos | Proveedores | Cheques propios | Impuestos | Sueldos | Gastos | Neto | Saldo |
|---|---|---|---|---|---|---|---|---|---|---|
| 26/10 – 01/11 | 0,27 | 0,94 | 0,41 | −6,19 | −0,65 | — | — | −0,14 | −5,36 | 4,45 |
| 02/11 – 08/11 | 1,13 | 0,32 | 0,08 | −12,83 | −0,01 | — | −0,24 | −0,14 | −11,70 | −7,25 |
| 09/11 – 15/11 | 4,54 | 0,14 | — | −0,45 | — | −0,12 | — | −0,14 | +3,96 | −3,29 |
| 16/11 – 22/11 | 1,00 | 0,14 | — | −2,22 | −0,12 | −2,91 | — | −0,14 | −4,25 | −7,54 |
| 23/11 – 29/11 | 1,05 | 0,09 | — | −2,95 | — | — | — | −0,11 | −1,92 | −9,46 |
| 30/11 | 0,42 | 0,02 | — | −0,34 | — | — | — | −0,03 | +0,08 | −9,38 |
| **Total** | **8,40** | **1,64** | **0,49** | **−24,98** | **−0,78** | **−3,03** | **−0,25** | **−0,69** | **−19,19** | |

**Cambios de método respecto de la proyección anterior (−79,8):**
- calendario de proveedores;
- operación nueva del presupuesto v5;
- vencimientos de deuda en miles;
- consulta `saldos` sin aperturas (sólo rige desde la próxima foto).

### Hipótesis a contrastar

| # | Hipótesis | Qué predice | Cómo se mide | Si falla, qué se corrige |
|---|---|---|---|---|
| H1 | Las vencidas «a revisar» (39,9 M; 29,8 pagos no aplicados + 10,1 de granos) **no salen por caja** | En nov los pagos a esos proveedores ≈ su ritmo habitual, no el vencido | Real nov por proveedor (banco + endosos) contra `proveedores[*].a_revisar_usd`; con ERP: FC/LI/ND − cbtes_aplica_val | `vencida_margen_dias` / `vencida_min_dias`, o pasar todos los proveedores a la fuente «aplicaciones» |
| H2 | Las vencidas «razonables» (6,75 M) se pagan en 10 días hábiles desde la foto | Concentración el 26/10–06/11 | Real por día de PRO + endosos | `recupero_vencidos.proveedores` (días y %) |
| H3 | El saldo inicial de bancos está inflado ≈ 5 M por duplicar aperturas | Saldo real de bancos al 26/10 ≈ 4,8, no 9,81 | Foto nueva con la consulta corregida; comparar con Bancos (apertura + ejercicio) | Si no hay diferencia, revertir la explicación y buscar otra |
| H4 | Lo que vencía el 31/10 y el 1/11 (8,2 M) se paga el 2/11 | Pico de pagos el 2/11 | Real del 02/11 | Correr por atraso habitual (`dias_tolerados`) también los no tolerantes |
| H5 | Cobranza de nov = 8,4 M, todo del stock (modelo de cobranza), sin aporte del presupuesto | 8,4 ± banda del modelo (−3/+16 % a 13 semanas) | CLI + depósitos de valores del mes | Calibración del modelo de cobranza o del atraso de clientes |
| H6 | Impuestos 3,03 M/mes por regla promedio jul–sep, concentrados del 13 al 20 | 2,9 en la semana del 16/11 | Familia FIS real | Reglas de impuestos (base y día) |
| H7 | Sueldos 0,25 M/mes netos (cargas dentro de impuestos) | 0,24 el 5/11 | Familia SUE | Regla de sueldos; **sospechosamente bajo para ~120 personas** |
| H8 | Gastos 0,69 M/mes | ~0,14/semana | Familia GAS | Reglas diarias de gastos; **puede ser bajo** |
| H9 | Deuda financiera sin movimiento en nov | 0 | Familia FIN | Escala o vigencia de `pbi_deuda_financiera`; renovaciones |
| H10 | Cheques de terceros: 1,64 M acreditados en el período | Depósitos | VAL / endosos | `prob_cheques`, clearing |

### Mapeo concepto → real (historia de caja de la plataforma)

- **Cobranza:** CLI.
- **Cheques de terceros:** VAL, más los endosos a proveedores (`directo_valores` ev='end').
- **Proveedores:** PRO, menos esos endosos. Un cheque endosado nunca pasa por el banco: la proyección lo cuenta como
  depósito y pago, y en el neto da igual.
- **Cheques propios:** CPR. **Impuestos:** FIS. **Sueldos:** SUE. **Gastos:** GAS. **Deuda:** FIN.
- **INV** (movimientos con inversiones) no cambia la liquidez.

### Resultado del contraste

**Contraste del 07/11/2026** (foto nueva con VPN; real del 26/10 al 06/11, 9 días hábiles; M USD):

| Concepto | v1 | v2 | Real | Lectura |
|---|---|---|---|---|
| Cobranza + cheques de terceros | 2,66 | 2,66 | 3,09 | Bien en el total (+16 %). La partición falla: los clientes pagan con cheques (CLI 0,20 · cheques 2,89) |
| Proveedores (banco + endosos) | −19,02 | −10,55 | **−2,82** | **El error principal**: 6,7 veces lo real en la v1 y 3,7 en la v2 |
| Cheques propios | −0,66 | −0,66 | −0,06 | Cheques ya debitados con el estado sin actualizar |
| Impuestos | 0,00 | 0,00 | −0,04 | Bien |
| Sueldos | −0,24 | −0,24 | −0,25 | Bien |
| Gastos | −0,28 | −0,28 | −0,03 | Doble conteo con proveedores (H8) |
| **Neto** | **−17,06** | **−8,59** | **−0,04** | La caja real quedó plana |
| **Saldo inicial al 26/10** | 9,81 | 9,81 | **2,17** | Aperturas duplicadas (H3) |

**Hipótesis:**
- **H1 confirmada.** A los proveedores «a revisar» se les pagó a su ritmo habitual, no el vencido: Pan American 0,89 contra 7,44 vencidos; Cargill, Bunge y COFCO, 0.
- **H2 refutada.** Las vencidas «razonables» no se pagaron en 10 días.
- **H3 confirmada, y más grande de lo estimado.** El saldo inicial real era 2,17, no 9,81 (+7,6, no +5). El método de Bancos (apertura del ejercicio + ejercicio) tampoco sirve hoy: la apertura de EJ2027 y el cierre de EJ2026 están con IdStatus 0.
- **H4 refutada.** No hubo pico de pagos el 2/11.
- **H5 bien en el total**, mal en la partición clientes / cheques.
- **H6, H7 y H9 bien.**
- **H8 confirmada.**
- **H11 confirmada.** Hace falta un tope agregado.
- **Préstamos:** en el mayor anclado dan 5,3–5,5 M, no 3,24 como en `pbi_deuda_financiera`. La tabla de vencimientos está incompleta o vieja (sigue abierta).

---

## est_20261107_nov_v2 · misma foto, revisada contra la historia de caja (07/11/2026)

**Por qué hay una v2:** al comparar la v1 con los últimos 12 meses reales aparecieron dos errores. Se encontraron **antes**
de tener lo real, así que la v2 se mide aparte. Si la v2 no le gana a la v1, la revisión estuvo mal.

| Concepto | v1 (26/10 – 30/11) | Historia (prom. 12 m por mes) | v2 | Qué se cambió |
|---|---|---|---|---|
| Proveedores + cheques propios | −25,76 | −6,95 (máx. 11,4) | −18,27 | Ritmo observado: tope mensual por proveedor = máximo pagado en un mes en 12 m; el exceso pasa al mes siguiente (7,5 M de nov → dic–abr) |
| Impuestos | −3,03 | −0,64 | −0,73 | Sale la regla de IVA débito fiscal **bruto** (2,3 M/mes): se paga el IVA neto |
| Cobranza (clientes + cheques + endosos) | 10,04 | ≈ 7,8 | 10,04 | Sin cambio |
| Sueldos | −0,25 | −0,21 | −0,25 | Sin cambio |
| Gastos | −0,69 | −0,08 por caja (el resto se paga como proveedor) | −0,69 | Sin cambio; probable doble conteo con proveedores el primer mes (H8) |

**Resultado v2:** saldo al 30/11 **+0,41** y mínimo +0,28 el 27/11, sin corregir el saldo inicial de bancos. Con H3
(≈ −5 M de saldo inicial), cerca de **−4,6**.

**Hipótesis nuevas:**
- **H11.** Aun con el tope por proveedor, proveedores (18,3 en 5 semanas) supera el máximo mensual agregado de la
  historia (11,4). Los máximos de cada proveedor no coinciden en el mismo mes. Si lo real queda cerca de 7 a 11, falta
  un **tope agregado**.
- **H12.** Fedea (Rindes y Cultivos DAS) tiene 14 M por vencer y un máximo de 2,8 M/mes. Es el proveedor que más se
  difiere (6,2 M en nov). Verificar si se cancela por canje o con notas de crédito (como Corteva) o si hay plan de pagos.
- **H13.** El TC de la foto (1.528, mediana de monedas_cotiza) está 0,8 % por debajo del oficial del BCRA (1.541 el
  26/10). Afecta sólo la conversión de las partidas en pesos.

## Errores aprendidos (método)

1. **Una cuenta de pasivo no es un flujo de caja.** El promedio contable de la cuenta de IVA débito fiscal es lo
   facturado, no lo pagado. Las reglas de impuestos se calibran con lo pagado (familia FIS) o con la posición neta.
2. **El saldo de la cuenta corriente no es un calendario de pagos.** Vence en bloque y tiene pagos sin aplicar. Toda
   proyección de proveedores se coteja con el ritmo pagado por proveedor y en total.
3. **Toda la historia sin cierre pero con apertura duplica saldos.** Se excluyen las dos, o se suma desde el 1/7 con la
   apertura.
4. **Unidades de las tablas auxiliares:** `pbi_deuda_financiera` está en miles. Toda tabla nueva se coteja con el mayor
   antes de usarla.
5. **Antes de dar un número, compararlo contra la historia.** Si un concepto da más de 1,5 veces el máximo histórico
   mensual, se explica o se corrige.

---

## 07/11/2026 · conexión con el BCRA (`tesoreria/bcra.py`)

- **H13, resuelta en el método.** El TC de la foto (1.528) era el A3500 del **23/10**: el ERP no tenía cargado el del
  26/10 (1.540,48). Desde ahora el TC de la foto es el A3500 del BCRA de ese día (`tc_fuente` = 'bcra'). Las cuentas en
  dólares del disponible se revalúan con ese TC.
  - Efecto en la v2: saldo inicial 9,81 → 9,76; 30/11 +0,41 → +0,31; mínimo +0,28 → +0,18 (27/11). Es sólo
    conversión: no cambia la v2 congelada.
- **Tasas.** Financiarse 45 % → adelantos en cuenta corriente a empresas del BCRA (25,66 % al 04/11); colocar 30 % →
  plazo fijo en pesos de personas jurídicas (22,24 %). Las usan el planificador, el CFO y la proyección. Una tasa cargada
  a mano en Parámetros tiene prioridad.
- **H14 (nueva).** Probabilidad de cobro de cada cheque según la Central de Deudores de quien lo entregó:
  - 0,98 en situación 1 o sin dato;
  - 0,93 en situación 2;
  - 0,85 en situación 3 o peor;
  - 0,80 si tiene cheques rechazados sin fondos impagos.

  Son supuestos: se calibran con los rechazos reales del período. Ojo: el CUIT es el del cliente que entregó el cheque,
  que no siempre es el librador. Rige desde la próxima foto (la consulta `cheques_cuit` trae el CUIT con alias neutro
  `nid`).
- **Error de método aprendido (6).** Los parámetros fijos de mercado (tasas, TC) envejecen solos. Siempre que exista
  una fuente oficial, el parámetro sale de ella, con su fecha, y lo fijo queda sólo como respaldo.

---

## 07/11/2026 · la grilla no mostraba la estimación (error de presentación, no de cálculo)

- **Síntoma.** La grilla dinámica daba ≈ 37 M USD al 30/11; el cálculo (y la v2) daba +0,31.
- **Causa.** `api._liviana` mandaba al navegador las cuotas como cantidad («los primeros N hábiles desde la foto») salvo
  en el modelo de cobranza. Las partidas de la operación nueva del presupuesto v5 (cobranza dic–abr 38,6 M; pagos 1,8 M)
  tienen su propio calendario, y la grilla las ponía a partir del 26/10.
- **Corrección.** Toda partida cuyo calendario no sea exactamente los primeros N hábiles viaja con sus fechas
  (`cuotas_f`). Verificado: grilla y cálculo coinciden concepto por concepto al 30/11 (`trabajo_dev/diag_grilla.py`).
- **Error de método aprendido (7).** Lo que ve el usuario se coteja contra el cálculo del servidor con el mismo corte.
  Un resumen que coincide no prueba que la grilla coincida.

---

## est_20261107_nov_v3 · foto del 07/11 con VPN (TC 1.545,40, BCRA)

**Cambios de método que salen del contraste:**
- **Consulta `saldos`** anclada en la última apertura registrada (1/7/2025) más los movimientos posteriores, sin cierres
  ni otras aperturas. Tipo 'O' no sirve para reconocer aperturas: lo llevan también asientos comunes.
- **Tope total de pagos a proveedores:** 6,55 M USD/mes (promedio de 12 meses de transferencias + endosos). El exceso pasa
  al mes siguiente, a prorrata de cada proveedor.
- **Cheques propios vencidos hace más de 3 días hábiles:** fuera de la caja (ya debitados).

**Prueba sobre la foto del 26/10** (no es una prueba limpia: el método se ajustó mirando este período). Neto del 26/10
al 6/11: −1,90 contra −0,04 real. Proveedores −4,48 contra −2,82.

**Resultado:**
- Saldo inicial **2,01**; ya está por debajo de la caja mínima (2,95).
- 30/11: **3,50**.
- Diciembre cierra en 10,4, si se cumple la cobranza nueva del presupuesto v5 (42,2 M en el horizonte).

| Semana | Cobranza | Cheques de terceros | Granos | Proveedores | Cheques propios | Impuestos | Gastos | Neto | Saldo |
|---|---|---|---|---|---|---|---|---|---|
| 09/11 – 15/11 | 4,49 | 0,48 | 0,50 | −2,12 | −0,05 | −0,12 | −0,14 | +3,05 | 5,06 |
| 16/11 – 22/11 | 1,05 | 0,21 | — | −2,30 | −0,11 | −0,60 | −0,14 | −1,89 | 3,17 |
| 23/11 – 29/11 | 0,32 | 0,17 | — | −0,42 | — | — | −0,11 | −0,02 | 3,15 |
| 30/11 | 0,41 | 0,05 | — | −0,08 | — | — | −0,03 | +0,35 | 3,50 |

**Hipótesis abiertas:**
- **H15.** Al ritmo histórico, la deuda con proveedores que se va difiriendo crece hasta unos 23 M en enero. O vencen
  cosas que no se pagan por caja (canje, notas de crédito, pagos sin aplicar más allá de los «a revisar»), o DESAB está
  estirando proveedores. Validar la cuenta corriente por aplicaciones (FC/LI/ND − cbtes_aplica_val) para todos los
  proveedores, no sólo Corteva.
- **H16.** El salto de caja de dic–abr depende de la cobranza nueva del presupuesto v5. Si la venta o el cobro se atrasan,
  desaparece. Contrastar en diciembre.
- **H8 sigue sin corregir:** gastos 0,41 en lo que queda de noviembre; la caja real paga cerca de 0,08/mes como gasto
  directo.

**Errores de método aprendidos:**

7. **El total importa más que las partes.** Topear cada proveedor no alcanza: hay que topear el total contra el ritmo
   histórico de la empresa.
8. **El estado de un registro en el ERP no prueba que esté pendiente** (cheques propios «abiertos» ya debitados).
   Cotejar con el movimiento de banco.
9. **El saldo inicial se valida antes de proyectar.** Se compara contra al menos dos métodos. Una caja negativa o un
   salto sin flujos que lo expliquen es un error de método, no un dato.

## 07/11/2026 (noche) · Caja por causa (`caja_causal.py`, vista «Caja por causa»)

Cambio de enfoque pedido por JPR: proyectar el **saldo de bancos** desde los comprobantes de cada módulo y el
comportamiento real de cada contraparte, no desde saldos contables, ritmos promedio ni presupuesto lineal.

Hallazgos del ERP que explican los errores de v1–v3:
- **H15 resuelta en parte:** de lo facturado por proveedores (vencido entre 18 y 30 meses atrás), sólo el 53 % se canceló
  con órdenes de pago; el resto con NC, anticipos aplicados y ajustes (aplicaciones sin OP: 46 M). Dentro de las OP:
  endosos 41 %, sin caja 35 %, transferencia 21 %, cheque propio 3 %.
- Cheques de clientes: se endosa el 86 % y se deposita el 14 %; cupones: 92 % y 8 % (directo_valores, 12 meses).
  **La cartera es un medio de pago, no un ingreso del banco.**
- Clientes: se cobra el 97 % de lo facturado; 34 % más de 30 días antes del vencimiento; después de 30 días de atraso
  casi nada (3 %). Proveedores: después de 30 días de atraso casi nada se paga por OP.
- **Error de método 10:** la foto trae 148 M de facturas de clientes abiertas y −103 M de créditos sin aplicar (neto 44,9).
  Sin imputar los créditos (FIFO por contraparte) se proyectaba cobrar plata que ya entró.
- Saldo de bancos hoy (contable, 1.1.01.02.001/002): 0,91 M; los 2,01 M incluían inversiones (0,97) y caja (0,14).
- Órdenes de compra (`ordencompra`) no sirven como fuente: todas abiertas, repetidas. Notas de pedido casi vacías.

**H17 (confirmada en prueba):** para lo que no tiene comprobante, el mejor pronóstico mensual de la caja real es
½ (mismo mes del año anterior × tendencia de 12 meses) + ½ (promedio de 3 meses). Error del acumulado de 6 meses
2,15 M contra 4,77 (año anterior × tendencia de 3 meses), 2,32 (año anterior) y 2,17 (promedio de 3 meses).
Prueba: ene-25..oct-26, 1 a 6 meses adelante, CLI+VAL, PRO+CPR, FIS, SUE.

**H18 (a probar):** la cobranza de ventas nuevas arranca en 0 el día de la foto y llega a su ritmo en 30 días.

Prueba contra lo real hasta el 06/11, neto de bancos: desde la foto del 22/10 −0,17 estimado contra −0,11 real;
desde la del 26/10 +0,45 contra +0,03 (v1: −17,1; v2: −8,6). **No es fuera de muestra:** la cuota de depósito y la
rampa se fijaron mirando este período. La prueba válida es congelar hoy y contrastar en 2 a 4 semanas.

Proyección del 07/11 (realidad, sin saldo de homebanking): bancos 0,91 → −0,16 al 30/11 → −1,3 en diciembre →
mínimo −5,7 el 30/04/2027. Coincide con lo que se ve desde septiembre: la caja de bancos pierde 1,3 a 1,8 M por mes
porque los pagos a proveedores por banco se duplicaron contra el año anterior y la cobranza creció 4 %.

## 08/11/2026 · Pagos puntuales a proveedores fuera del promedio de 3 meses (H19, confirmada)

- Hallazgo: las transferencias a proveedores de ago–oct 26 duplicaron las de 2025 (8,77 contra 4,13 M en órdenes de pago), pero +5,3 M fueron dos proveedores: Pan American (el combustible siempre va por transferencia; ago–oct 25 fue la excepción, con endosos) y Corteva (una transferencia grande por campaña: oct-24 2,62, jul-25 2,46, oct-26 2,14; el resto del año, endosos y canje). En 12 meses la transferencia pasó solo de 18 % a 21 % de lo pagado; lo que creció es el volumen (+14 % en órdenes de pago, +19 % en compras contra +12 % cobrado por banco).
- Error de método 11: el promedio de 3 meses del pronóstico reparte un pago puntual en todos los meses proyectados (Corteva oct-26 sumaba unos 0,35 M por mes).
- Corrección: `cc_pago_banco_mes` + `_puntuales()`. Un pago es puntual si un proveedor, en un mes, paga por banco ≥ 0,5 M y ≥ 4 × su mediana mensual de 26 meses. Su exceso sale **solo del promedio de 3 meses**; el mismo mes del año anterior queda con la serie completa, porque ahí un pago estacional se repite en su mes (semillas en abril).
- Prueba ene-25..oct-26: error del acumulado de 6 meses del neto 2,15 → 1,75 M; sesgo −0,78 → +0,29. El error mensual de proveedores queda casi igual (0,96 → 0,99).
- Efecto al 30/06/27: compras nuevas −23,58 → −20,81; saldo de bancos −7,33 → −4,67. Congelada como `causal_20261108_a_jun27_v2` (la v1 queda para comparar).

## 08/11/2026 · Proyección sin netear, endosos a mano y estimado contra real

- La vista por defecto de Proyección es «Todos los conceptos»: bancos (ingresos y egresos por tipo), cartera de cheques de terceros con su saldo (entran cheques, entran cupones, endosos a facturas, endosos a compras sin factura, endosos a mano, depósitos), pagos a proveedores por medio (transferencia, cheque propio, endoso, sin caja) y cobranzas por medio. «Banco por capas» es la vista anterior.
- Lo estimado de ventas y compras nuevas se parte por medio. Clientes: con el mayor de bancos de 12 meses, cheques (VALC) y cupones (VALR) suman el 22 % y las transferencias (CLI directas + VALT por recibo) el 78 %. Ojo: la familia VAL de `caja_hist_fam` junta cheques con transferencias por recibo, así que no sirve para partir. Proveedores: transferencias (PRO) contra débito de cheques propios (CPR) de la caja real de 12 meses.
- Endosos a mano (`causal_endosos`). Regla: vencimiento del cheque + 1 día ≤ vencimiento de la factura. El cheque sale de la cartera en la corrida previa al vencimiento de la factura, y la factura baja en lo aplicado. Cuando el ERP registra la orden de pago, la aplicación queda «cumplida o vencida». Efecto medido: el banco casi no cambia, porque el modelo ya supone que la cartera se endosa entera (en el horizonte queda en cero). Endosar a mano asegura a quién va cada cheque y cuándo; no crea caja.
- El endoso automático del modelo todavía usa la regla vieja: el cheque tiene que no estar vencido el día de la corrida. No aplica la de vencimiento + 1 ≤ factura.
- Estimado contra real (`contrastar`): estimación congelada contra el mayor de bancos (`directo_real3`), por familia de la contrapartida (VALT → transferencias, VALC/VALR → cheques y cupones, GC → clientes, GP → proveedores). Los sábados y feriados van al día hábil anterior. Fila de control: saldo contable de cada foto posterior y diferencia sin explicar.
- Hallazgo: las fotos del 22/10 y 26/10 tienen saldos de bancos incompatibles con el mayor (26/10: 5,31 M; 07/11: 0,91 M; mayor del período: +0,29 M; por ejemplo Galicia 303-0 6.385 → 255 M ARS con +228 M de movimientos). Los saldos del 07/11 están anclados; los contrastes valen desde esa foto.

## H20 · Reparto por día hábil perdía el fin de mes (08/11/2026)

El perfil de 6 meses reparte el monto del mes por índice de día hábil (0..22). En meses con menos días hábiles que el
índice, ese peso se perdía: sueldos (≈ 36 % el día hábil 21) caían a casi cero en febrero; compras y ventas nuevas también
quedaban cortas. `_pesos_mes` manda lo que excede al último día hábil del mes. Efecto a jun-27: bancos −4,67 → −6,36 M
(sueldos +0,84, compras nuevas +1,31, ventas nuevas +0,53). La estimación congelada v2 tiene el error.

Puente del saldo (tarjeta en Proyección): saldo inicial + cobros − proveedores − estructura − deuda = saldo final; el margen es
subtotal. Contra los mismos meses del año anterior (caja_hist_fam): margen 7,99 → 3,62 M; el año anterior el resultado sin
inversiones fue −1,51 M y se cubrió con 4,09 M de rescates de inversiones.

## 22/11/2026 · Caja multiescala (`caja_multiescala.py`) y primer contraste de la caja por causa

**Contraste de `causal_20261108_a_jun27_v3` (foto 07/11) contra el mayor del 07/11 al 21/11** (M USD, al BNA del día):
saldo real 1,88 contra 0,77 proyectado (+1,10).
- Cheques de terceros acreditados 1,51 contra 0,24 (+1,27): **la cuota de depósito del 14 % (12 meses) no rigió en noviembre**; H nueva (H21): la cuota de depósito sube cuando la caja de bancos está baja (se deposita en vez de endosar). Medir la cuota por mes contra el saldo de bancos.
- Cheques propios debitados −0,04 contra −0,37 (+0,33): otra vez el error de método 8 (cheques «emitidos» que no se debitan en la fecha del subdiario).
- Cobros por transferencia +0,40; granos −0,40 (se proyectó un cobro de corredores que no llegó); proveedores −0,39.
**Errores de método aprendidos:**
12. El cash flow directo (`directo_real3`) cuenta el asiento de apertura del 01/07 como movimiento de caja (+2,2 M en otros y proveedores el 01/07/2026). Toda serie de caja que cruce el 1/7 excluye `APERTURA EJERCICIO%`.
13. `pbi_deuda_financiera` es una foto mensual que se carga tarde (corte 30/09 al 22/11): los préstamos tomados después están sólo en el mayor (Supervielle 2,155, Provincia 0,104). El cronograma se arma con la tabla y se completa con las altas del mayor posteriores al corte.
