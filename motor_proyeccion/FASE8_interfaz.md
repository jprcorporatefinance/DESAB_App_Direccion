# Motor de proyección integrada · Fase 8: interfaz dentro de la aplicación

*30/11/2026 · Equipo JPR · cifras en USD; EJ = julio a junio; datos reales hasta octubre de 2026*

## 1. Conclusión

- **El motor ya se usa desde el Tablero de la Dirección.**
  - Es una sección nueva, «Motor de proyección», dentro de «3 · Qué prevemos», con cuatro pantallas.
  - Las cuatro comparten un mismo escenario: lo que se cambia en una se ve en las demás.
- **Todo editable en vivo.**
  - Doble clic en una celda proyectada para cambiarla.
  - El cambio se reparte, se propaga por los tres estados y actualiza en el momento el panel de EVA, ROIC, WACC, margen, rotación, ciclo de caja, ventas y Z″.
  - Cada propagación tarda 0,3 segundos.
- **Drill-down hasta la operación.** Una celda real lleva a la factura o al asiento de Clarion, en estos dos recorridos:
  - venta: celda → composición → facturas y liquidaciones → comprobante con sus renglones;
  - estados y caja: renglón → cuentas → asientos con contraparte y comprobante.
- **Real, proyectado y editado se distinguen a simple vista.**
  - Real en tinta sobre blanco.
  - Proyectado en azul con fondo.
  - Editado en verde.
- **La base nunca se pisa.** Un escenario es una lista de cambios que se puede quitar uno por uno, grabar con autor y fecha, abrir, comparar y borrar.

## 2. Las cuatro pantallas

| Pantalla | Qué muestra | Qué se puede hacer |
|---|---|---|
| **Presupuesto de venta editable** (`#/motor-venta`) | Grilla de venta. Filas: rubro → plaza, plaza → rubro, familia o cliente. Columnas: mes, trimestre o ejercicio, desde jul-2025. Gráficos: venta mensual con la banda p10–p90 del pronóstico, y EVA de 12 meses de la base y del escenario. | Editar cualquier celda proyectada de total, rubro, plaza o plaza × rubro, en un mes, un trimestre o un ejercicio. Elegir cómo se reparte un total: según la proyección, en partes iguales o según el año anterior. Drill a la composición y a las facturas. |
| **Estados proyectados** (`#/motor-estados`) | Estado de resultados por renglón. Situación patrimonial por sección → rubro → subrubro. Control activo − pasivo − patrimonio = 0 en cada columna. | Editar venta, costo, gastos de comercialización, administración y logística, y los saldos de clientes, inventario y proveedores. Cada valor pedido se traduce en el impulsor que lo mueve, y se confirma antes de sumarlo. Drill a cuentas y asientos. |
| **Caja proyectada** (`#/motor-caja`) | Flujo por concepto (método directo): operativo, inversiones y capital de la deuda; disponible y deuda al cierre. Saldo por banco y cuenta: día, semana, mes, trimestre o ejercicio. Cascada del puente económico–financiero del EJ27. Disponible y deuda, base y escenario. | Drill de un saldo real de banco a sus asientos del mes. Fórmula de cada concepto. |
| **Palancas y escenarios** (`#/motor-escenarios`) | Ocho palancas con su rango histórico. Tornado del EVA del EJ27. Mapa de valor (margen NOPAT × rotación, con la curva ROIC = WACC). Precio, cantidad y mezcla, real contra real y proyectado contra la v5. Escenarios grabados, lado a lado. | Mover una palanca, o tocar una barra del tornado para llevarla a ese extremo. Grabar, abrir, comparar y borrar escenarios. |

En cada pantalla:
- **Barra del escenario:** los cambios vigentes, cada uno con su «×»; «Volver a la base»; «Guardar escenario»; «Abrir un escenario grabado»; y los avisos de lo que queda fuera del rango histórico (se calcula igual).
- **Panel en vivo:** ocho indicadores del EJ27 con su diferencia contra la base. La fórmula de cada uno aparece al pasar el mouse.
- **Trazado del impacto:** se muestra cuando hay cambios. Ejemplo, con Fitosanitarios de marzo de 2027 llevado a 9,5 M:
  > +7,10 M de ventas → +1,01 M de cuentas por cobrar → +0,37 M de inventario → +2,06 M de proveedores → +1,54 M de deuda en el pico → +0,43 M de resultado → +0,44 pp de ROIC → +0,26 M de EVA

## 3. Cómo está armado

```
Tablero (8790, Python de la plataforma)            Motor (motor_proyeccion/.venv: DuckDB, pandas, modelos)
┌───────────────────────────────┐   JSON por línea   ┌────────────────────────────────────────┐
│ pentagono/web/motor.js        │ ── stdin/stdout ──▶│ motor_proyeccion/servicio.py           │
│ (4 pantallas, grilla, drill)  │                    │  contexto de la Fase 7 en memoria      │
│ /api/pentagono/motor/<método> │ ◀───────────────── │  caché de los últimos 8 escenarios     │
│ pentagono/motor_proy.py       │                    │  escenarios.py · indicadores.py        │
└───────────────────────────────┘                    └────────────────────────────────────────┘
        │ drill a asientos y facturas: rutas que ya existían (/api/pentagono/asientos, /api/drill/operacion) → réplica MySQL
```

- **Por qué un proceso aparte.**
  - El servidor de la plataforma corre con otro Python, que no tiene DuckDB.
  - El motor necesita su entorno (pandas 2.3, DuckDB, los modelos).
  - El servidor lo arranca la primera vez que se lo pide y le habla por la entrada y la salida estándar, sin abrir puertos.
  - Si el proceso se cae, el pedido siguiente lo vuelve a arrancar.
  - El primer pedido tarda unos 5 segundos, porque carga el contexto; los siguientes, menos de un segundo.
- **Permisos.**
  - Las rutas viven bajo `/api/pentagono/`, así que piden el mismo permiso del Tablero.
  - Simular (`propagar`, `convertir`) se permite con permiso de lectura.
  - Grabar y borrar escenarios piden permiso de edición.
- **Métodos del servicio:** `estado`, `propagar`, `venta`, `ops_venta`, `estados`, `cuentas`, `convertir`, `caja`, `guardar`, `borrar`, `listar`, `comparar`, `mapa`.
  - Prueba: `python -X utf8 -m motor_proyeccion.servicio --prueba`.
  - Resultado: los 13 métodos responden; cada uno tarda entre 0,0 y 1,1 segundos.
- **Diseño:** los tokens y componentes editoriales del Tablero (`estilo.css`, `graf.js`), con la gramática del proyecto:
  - cascada para composición y para el puente;
  - barras para comparar (tornado);
  - líneas para series (venta con banda p10–p90, EVA de 12 meses, disponible y deuda);
  - dispersión para relación (mapa de valor).
  - Cada marca tiene su globo con la operación o el detalle.
- **Licencia:** TabPFN no se usa (el modelo de mora es LightGBM, `cobros.py`), así que no corresponde la leyenda «Built with TabPFN». La pantalla de venta la mostraba por error hasta la Fase 9; ahora dice qué modelos se usan.

## 4. Controles hechos

| Control | Resultado |
|---|---|
| Celda real contra sus operaciones | Fitosanitarios oct-2026: la grilla dice 6,46 M; la suma de los 3.039 comprobantes da 6,46 M |
| Cuenta contra sus asientos | 5.1.09.03.002.003 (mantenimiento de vehículos de logística), oct-2026: 58,0 mil en la lista de cuentas y en los 19 asientos |
| Balance | Activo − pasivo − patrimonio = 0,00 en cada columna, real y proyectada, base y escenario |
| Caja | El disponible al cierre del flujo coincide con la suma de los saldos por banco, salvo por centavos (cierre de mes contra último día hábil) |
| Edición del ER | Gastos de comercialización de marzo de 2027 de 1,45 a 0,50 M → estructura −44,8 % ese mes; el resultado sube 0,90 M (ahorro de 0,95 M) |
| Palanca contra tornado | Margen +0,50 pp → EVA +0,24 M; el tornado da 473 mil por punto |
| Escenario grabado | Se grabó, se comparó lado a lado con la base, se volvió a abrir y se borró |
| Pantalla angosta | A 375 px no hay desborde horizontal de la página; las grillas se desplazan dentro de su marco |
| Consola del navegador | Sin errores |

## 5. Límites

- **Día y semana sólo en la caja por banco.**
  - El motor proyecta venta, resultado y balance mes a mes, así que la grilla de venta y los estados van por mes, trimestre y ejercicio.
  - La caja por banco sí es diaria: es la forma diaria de la caja multiescala, con el total del motor (Fase 5).
- **Familia y cliente se ven, pero no se editan.**
  - Son jerarquías complementarias de la Fase 4, ancladas a la principal.
  - El escenario se edita en rubro y plaza, que es lo que el motor propaga.
- **Proveedor y operación no son filas de la grilla.**
  - El motor no proyecta la venta por proveedor.
  - La operación está en el drill-down, no como dimensión.
  - Sucursal equivale a plaza (Combustibles es la sucursal 54).
- **Subrubros del balance sólo en meses reales.** El motor proyecta por rubro.
- **El reparto por banco no se rehace por escenario.**
  - El saldo por banco es el de la base.
  - El flujo por concepto, el disponible y la deuda sí se mueven con el escenario.
- **La cartera de cheques, certificados y remesas va en conjunto** en la caja diaria. Se proyecta así, y su apertura real está en el balance.
- **Avisos de rango.** Los avisos de venta salen sólo cuando se toca el total, contra la banda p10–p90 de 12 meses. Un cambio grande en una celda puntual se calcula sin aviso. Se puede sumar en la Fase 9.
- **8790 sigue con la versión anterior.**
  - Lo probé en una instancia aparte (8803, sólo esta PC, sin ingreso).
  - Para que lo vea la Dirección hay que reiniciar 8790 con su ingreso habitual.

## 6. Decisiones que necesitan tu aprobación

1. **Reiniciar 8790** para publicar las pantallas detrás del ingreso, el mismo que usa el link de Andrés.
2. **Avisos de rango por celda** (venta de una plaza o un rubro contra su propia banda p10–p90): ¿los sumamos?
3. **Pasar a la Fase 9:** pruebas automáticas, manuales técnico y de usuario, nota metodológica, empaquetado para el servidor y commits por fase.
