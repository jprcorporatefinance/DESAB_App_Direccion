# Tablero de la Dirección · El Pentágono del Valor (DESAB)

Página para el Directorio en `/pentagono/` dentro de la plataforma (`http://localhost:8790/pentagono/`, o la dirección del servidor). Se
navega como un flujograma, de la máxima agregación al comprobante. El estilo es editorial, inspirado en la gráfica de The Economist, con
notación IBCS: real sólido, presupuesto con contorno, año anterior en gris, desvío favorable verde y desfavorable rojo.

| # | Vista | Qué muestra | Fuente |
|---|---|---|---|
| 0 | Mapa | Regla 5-3-1 del libro: titular por reglas, los 5 vértices con semáforo, 3 gráficos (radar, EVA, identidad del ΔEVA), 1 decisión y el flujograma | `motor.py` |
| 1 | Cierre del mes | Cerrado / en cierre / abierto, pasos y controles cruzados que no cuadran, obligaciones del mes | app de cierre (`DESAB_cierre/trabajo/AAAA-MM/resultado.json`) y cierre formal (`cierre_mensual.sqlite`) |
| 2 | Pentágono | Spread (cinta ROIC/WACC y foto del WACC), momentum (calidad/prestado, cuadrantes), ciclo (días y cascada), RONIC 3 años, índice IP, P(EVA<0) analítica y Monte Carlo | `motor.py` |
| 3 | ROIC repetible | Cascada repetible → no repetible → WACC → spread; el último ejercicio y el actual mes a mes por causa; quince ejercicios | `motor.py` + `rentabilidad/roic_descompuesto.json` |
| 3b | ROIC por negocio (`#/negocios`) | El ROIC repetible y no repetible abierto en Insumos agrícolas (fito, fert, semillas, varios), Combustibles, Granos y Servicios; matriz causa × negocio; margen × rotación contra la curva del WACC (negocios, rubros, plazas); árbol de causa raíz contra el cuartil favorable propio y brecha al equilibrio; simulador de palancas **sin tocar el precio de venta**; historia de 12 meses móviles desde jun-23. Σ negocios = DESAB, causa por causa (control en el motor) | `negocios.py` → `datos/negocios.json` (se regenera con la serie; `python -m pentagono.negocios`) |
| 4 | Presupuesto y palancas | Presupuesto de DESAB EJ26 contra real por cualquiera de sus clasificaciones; simulador de palancas del EVA; EJ27 por organigrama | `presupuesto.py` (planilla de DESAB) y `presupuesto_org` |
| 5 | Caja diaria | Flujo directo día por día por concepto, saldo y apertura | `/api/tesoreria/directo` |
| 6 | Estados RT 54 | Mes, trimestre y ejercicio contra el mismo período del año anterior reexpresado, con el formato de DESAB | app de cierre `/api/eecc` (proxy) |
| 7 | Tablero tradicional | El tablero que DESAB lleva a la Dirección, mes / trimestre / ejercicio contra el mismo período anterior | `/estados/api/direccion` |
| 8 | Bienes de uso | Amortización del mes por bien, sucursal y responsable; asiento exportable a Excel | `bienes_uso.py` (planilla de DESAB) |
| 9 | Organización | Organigrama, manual de puestos (misión, funciones, objetivos) y responsable de cada alerta | `/api/organizacion/*` |

**Drill hasta el comprobante.** Sigue tres caminos:

- **Causa del ROIC** → cuentas contables → asientos (agrupables por cliente o proveedor) → ficha del asiento y su factura o compra de origen.
- **Línea del tablero tradicional** → centro de costo → sucursal → cuenta → operaciones → comprobante (explorador de la plataforma).
- **Línea de los estados RT 54** → cuentas → renglones nominales y reexpresados → asiento.

## Método (libro «El Pentágono del Valor», ver `ESPEC_LIBRO.md`)

- **Todo en doce meses móviles (Ec. 15.1).** NOPAT de 12 meses sobre el capital promedio de 12 meses. Nunca un mes por doce.
- **Capital, NOPAT y WACC de la plataforma** (método de Rentabilidad del 09/11/2026), para que el EVA sea el mismo en todas las pantallas:
  - K = deudores + inventario + bienes de uso + un mes de estructura.
  - NOPAT = (resultado + interés implícito de proveedores) × 0,65.
  - El WACC es el de todas las fuentes. En los ejercicios cerrados se usa el oficial; en el ejercicio abierto se revisa por trimestre con el EMBI de seis meses.
- **ROIC repetible y no repetible mensual**, con la misma metodología del anual (`analisis_resultado_repetible.py`). La tenencia y la licuación se concilian al centavo con el anual de cada ejercicio cerrado.
- **Momentum.** Se calcula con la Ec. 4.1 y se abre en calidad y prestado (Ec. 4.4) y en Stewart (Ec. 4.2). Cumple la identidad del pentágono (Ec. 1.13).
- **RONIC de 3 años** (Ec. 5.3). Se deja vacío cuando el capital cambió menos de 5 %.
- **Ciclo en días de venta** (Ec. 7.2). Se compara con el sector, de 69 días.
- **P(EVA<0).** La versión analítica es Φ(−s/σ), con σ de las variaciones de 12 meses más el error de medición. El Monte Carlo usa 10.000 iteraciones, semilla 2026, Cholesky y una t de Student con 4 grados de libertad para el riesgo país (Tabla 9.1). Da una calificación de AAA a C.
- **Índice del pentágono, alertas y narrativa** (Ec. 11.3 y Tabla 12.3). La primera alerta activa fija la decisión que se pide al Directorio.

## Cierre del mes

| Estado | Cuándo |
|---|---|
| **Cerrado** | Está el cierre formal firmado en la plataforma, o la corrida de la app de cierre no tiene errores, alertas ni controles pendientes, o el mes pertenece a un ejercicio con balance anual emitido (hasta junio de `DESAB_EJ_BALANCE`, hoy 2026). |
| **En cierre** | La app corrió y quedan alertas o controles por resolver. |
| **Abierto** | La app todavía no corrió. |

Cuando el mes elegido no está cerrado, las vistas muestran «Cifras provisorias» con lo pendiente (kardex, provisiones, diferencia de cambio…).

## Datos que hay que mantener

- `datos/presupuesto_desab.xlsx`: planilla «TABLA DE PRESUPUESTO» de DESAB (EJ26). Si se reemplaza por la nueva versión, el cache se regenera solo.
- `datos/bienes_uso_axi.xls`: planilla de bienes de uso (base Holistor). Hay que cargar las altas y completar las cuentas «NO TIENE» de la hoja Contabilidad.
- Para los estados RT 54 la app de cierre tiene que estar corriendo (`DESAB_CIERRE_URL`, por defecto `http://127.0.0.1:8795`). El proxy ingresa con `DESAB_CIERRE_CLAVE` o con el `.env` de esa app.
- La serie se recalcula sola cuando cambian las métricas de desab_bi o la serie de Rentabilidad. A mano: `POST /api/pentagono/regenerar` o `python pentagono/motor.py`.

## Guía de exposición mensual

`python -m pentagono.guia [--mes AAAA-MM] [--base http://127.0.0.1:8796] [--sin-pdf]` arma `informes/guia_exposicion_AAAA-MM.html` y el `.pdf` (Chrome o Edge).
- Tiene un capítulo por gráfico del tablero, en orden de exposición. Cada uno trae qué muestra, la cifra con su fórmula, la lectura económica, la causa, el guion y la decisión.
- Le siguen el análisis integral (valor, liquidez–rentabilidad–solvencia, riesgo, gobierno), el procedimiento de cierre mensual del reporting y el glosario.
- Si no se pasa `--mes`, toma el último mes con costo propio cargado.
- `--base` sólo hace falta para la caja diaria y tiene que ser una instancia sin ingreso.
- Las cifras de análisis puntuales que no salen de la serie mensual (Corteva, caja mínima, techo de deuda, Granos) están en `SUPUESTOS`, con su fecha de medición. Hay que actualizarlas cuando se rehace el análisis de origen.

## Desarrollo

`pentagono/dev_8796.bat` levanta una instancia sin ingreso en el puerto 8796, sólo para esta PC.

## Método de las palancas del ROIC repetible (19/11/2026)

`python -m pentagono.palancas [--mes AAAA-MM] [--refrescar-cheques] [--sin-pdf]` → `datos/palancas.json` e `informes/metodo_palancas_AAAA-MM.html/.pdf`.

1. Capital económico = K del pentágono + cheques de clientes no vencidos (`datos/cheques_cartera.csv`, medido en la réplica con SELECT sobre `valores`, forma CH3; en pesos al dólar BNA del mes).
2. ROIC repetible = margen repetible × rotación; días de capital = crédito + stock + bienes de uso + caja (sobre ventas).
3. Atribución exacta (punto medio) contra los ejercicios con spread repetible positivo.
4. Metas: margen total al cuartil favorable (granos no por encima de su mediana; insumos y servicios cubren); crédito y stock al cuartil favorable; EJ27 mitad, EJ28 total, ventas constantes.
5. ΔEVA = ΔNOPAT − WACC × ΔKe.
