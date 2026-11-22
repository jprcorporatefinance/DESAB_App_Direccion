# ESPEC_LIBRO — Especificación del Pentágono del Valor para el tablero DESAB

Fuente: *El Pentágono del Valor* (E:\LECTURA OBLIGADA\El_Pentagono_del_Valor.docx). Texto extraído en C:\Users\j_p_r\AppData\Local\Temp\claude\pentagono_texto.txt (los números de línea "L" refieren a ese archivo). Fórmulas citadas textualmente con su número de ecuación. Caso del libro: Distribuidora Andina S.A. (distribuidora argentina de insumos agro, muy similar a DESAB); los valores de Andina sirven como **casos de prueba** (test fixtures).

Convenciones generales del libro (L66-67, L293):
- Todo porcentaje indica base y período; todo monto indica si es flujo del período o saldo a una fecha.
- Spread en **puntos porcentuales anuales**; EVA en moneda; capital al **inicio** del período o **promedio** (nunca cierre) — Nota CFO, L101.
- Unidad oficial del tablero: **USD nominales** (Sistema A, Anexo 8-C). Control: USD reales.

---

## 0. Cálculo mensual (aplica a todo) — Cap. 15 y precauciones Cap. 1/4/7

**Ec. 15.1 · pentágono de doce meses móviles**
```
NOPAT12m,t = Σj=0..11 NOPATt−j     ·     CI12m,t = (1/12) Σj=0..11 CIt−j
Spreadt = NOPAT12m,t / CI12m,t − WACCt     ·     Momentumt = (EVA12m,t − EVA12m,t−12) / Ventas12m,t−12
```
Reglas:
- "En tableros mensuales, use NOPAT de los últimos doce meses sobre CI promedio de los últimos doce meses; nunca multiplique un mes por doce en negocios estacionales" (L294). Ídem momentum: "No anualizar trimestres en negocios estacionales: usar doce meses móviles" (L2144).
- Agro/estacional — **Ec. 14.1 · capital invertido estacional**: `CI promedio = Activos fijos + (1/12) × Σmeses Capital de trabajomes`. El ROIC de cierre exagera (ejemplo: 11,4% vs 9,8%).
- Saldos para días: promedios, no cierre, en negocios estacionales (L3414, L4364).
- WACC: **no recalcular cada mes**. Riesgo país = promedio de los últimos 3 a 6 meses; revisión trimestral (L302, L1619, L1629).
- Consistencia: misma lente contable y de WACC en t y t−1; si cambia un criterio, recalcular toda la serie histórica (L990, L1031, L2139, L6689).
- Banda de control del spread mensual: ±2σ de los cambios mensuales (Problema 15: "σ de los cambios mensuales 0,4 pp → ±0,8 pp alrededor de la tendencia", L6713).

---

## 1. Vértice ① Spread ROIC − WACC y EVA (Cap. 1)

**Definición:** `s = ROIC − WACC`, del mismo período y en la misma moneda.

- **Ec. 1.1 · forma residual:** `EVAt = NOPATt − WACC × CIt−1`
- **Ec. 1.2 · forma spread:** `EVAt = (ROICt − WACC) × CIt−1`
- **Ec. 1.3 · forma operativa:** `EVAt = Ventast × [ margen NOPAT − WACC / rotación del CI ]`, con margen NOPAT = NOPAT/Ventas y rotación = Ventas/CI.
- **Margen mínimo exigido:** `m* = WACC / (Ventas/CI)` (por línea de producto: precio mínimo para vendedores, L286).
- **Ec. 1.4:** `NOPAT = EBIT × (1 − toperativa)` — EBIT normalizado, sin extraordinarios ni financieros; t = tasa que pagaría sin deuda.
- **Ec. 1.5:** `CI = (Cuentas por cobrar + Bienes de cambio − Proveedores) + Bienes de uso` — excluye caja excedente y deuda financiera (incluye sólo caja operativa mínima).
- **Ec. 1.6 · DuPont operativo:** `ROIC = NOPAT/Ventas × Ventas/CI` (Andina: 7,31% × 1,714 = 12,54%).
- **Doble lente (Tabla 1.1):** mostrar ROIC sobre CI contable y sobre CI a valor de mercado de bienes de uso. **Brecha de revaluación** = EVA contable − EVA mercado (Andina 0,94 M).
- **Ec. 1.9:** `Valor operativo0 = CI0 + Σt=1..∞ EVAt / (1 + WACC)t` (MVA sintético).
- **Ec. 1.10:** `Valor = NOPAT1 × (1 − g / RONIC) / (WACC − g)`.
- **Ec. 1.11 · vida media del spread:** `st = s0 · e−κ t ⇒ t½ = ln 2 / κ`; κ emergente mediana 0,20–0,40.
- **Ec. 1.12 · valor de la ventaja competitiva:** `VVC = CI0 · s0 / (WACC − g + κ)`.
- **Ec. 3.1:** `∂EVA / ∂WACC = −CI` (1 pp de WACC = 1 pp de ROIC = CI × 1%).
- Fixture Andina 2025: NOPAT 3,51; CI 28,0; ROIC 12,54%; WACC 16,82%; s −4,28 pp; EVA −1,20 M.

Gráficos (Tabla 1.3): Foto = waterfall ROIC → componentes ponderados del WACC → spread; Película = **cinta ROIC vs WACC con área verde/roja**; Disruptivo = **Mekko de EVA** (ancho = CI, alto = ROIC, línea WACC; área = EVA por unidad de negocio). También burbujas por unidad (x WACC, y ROIC, tamaño CI, diagonal ROIC=WACC) (Fig. 1.6).

---

## 2. Medir el ROIC donde la contabilidad miente (Cap. 2) y puente del ROIC

**Ec. 2.1 · dos caminos, un mismo capital**
```
Por el uso:    CI = CTO + Bienes de uso + Intangibles operativos + Otros activos operativos netos
Por la fuente: CI = Deuda financiera + Equivalentes de deuda + Patrimonio + Equivalentes de patrimonio − Activos no operativos
```
Si no coinciden, falta reclasificar (validación automática del motor).

**NOPAT normalizado — ocho ajustes (Tabla 2.1)**: a. remuneración de mercado de socios; b. alquiler de mercado de inmuebles de socios; c. depreciación a valor de reposición; d. CMV a valor de reposición (elimina resultado por tenencia); e. previsión por incobrables (>180 días no previsionados); f. gastos personales de socios (+); **g. resultado extraordinario (se elimina del EBIT; ej. venta de rodados)**; h. componente financiero del leasing (+cuota − amortización derecho de uso). Regla: "alquiler o capital, nunca ambos" (L880).

- **Ec. 2.2 · arrendamientos:** `CIajustado = CI + VP(cuotas futuras) · EBITajustado = EBIT + Cuota − Amortización del derecho de uso` (VP al Kd).
- **Ec. 2.3 · ROIC en moneda constante:** `ROICreal = [ NOPAT − (Depreposición − Dephistórica) − Resultado por tenencia ] / CIreexpresado` ; `(1 + ROICnominal) = (1 + ROICreal) × (1 + π)`. No ajustar impuestos por la depreciación reexpresada.
- **Ec. 2.4 · intangibles (vida n):** `Activo I+Dt = Σj=0..n−1 I+Dt−j × (1 − j/n)` ; `NOPATajustado = NOPAT + I+Dt − Σj=1..n I+Dt−j / n`.
- **Ec. 2.5 · calidad del NOPAT:** `Conversión = (NOPAT + Depreciación − ΔCTO) / (NOPAT + Depreciación)` ; `Devengamientos = (NOPAT − Flujo operativo después de impuestos) / CI promedio`. Revisión trimestral (Andina 58,8%). Complemento: M-score de Beneish como alarma.
- **Ec. 2.6 · atribución de Shapley del puente:** `φi = ΣS ⊆ N∖{i} [ |S|! (n − |S| − 1)! / n! ] × [ ROIC(S ∪ {i}) − ROIC(S) ]` ; `Σ φi = ROIC económico − ROIC reportado`. Grupos (Tabla 2.3): Normalización operativa (a,b,f,g); Inflación/reposición (c,d, inventario, revaluación); Capital invisible/leasing (h); Calidad de cartera (e). Con 4 grupos = 24 órdenes; computar exacto.
- **Ec. 2.7 · Índice de ilusión contable:** `IIC = ROICreportado / ROICeconómico` (1 = fiel; >1 exagera; <1 conservador). Calcular también por unidad de negocio.
- **Ec. 2.8 · error de medición:** `σtotal2 = σspread, operativo2 + σmedición2 ⇒ P(EVA < 0) = Φ( −s / σtotal )`, con `σmedición ≈ (ROICmáx − ROICmín) / 4` recalculando con valores mín/máx razonables de cada ajuste.
- **Ec. B.1 (Anexo 2-B) · lentes sucesivas:** L0 base NOPAT/CI promedio; L1 + arrendamientos (CI + derecho de uso · NOPAT + interés implícito × (1 − t)); L2 + I+D; L3 sin plusvalía (CI − goodwill promedio).

Tablero (§2.10-2.11): **informe con dos columnas** ROIC reportado y ROIC económico, lado a lado con el IIC; la económica decide. Gráficos: waterfall del EBIT (Fig. 2.1), **iceberg del capital** (Fig. 2.2: visible 20,4 vs oculto +7,6; rojo = capital inflado), **waterfall de Shapley** = "Puente del ROIC" (Fig. 2.3), líneas reportado vs económico vs WACC (Fig. 2.4). Informar rango del ROIC económico.

### 2.1 Recurrente / no recurrente (búsqueda exhaustiva: no aparecen "repetible" ni "no recurrente"; sí "NOPAT recurrente", "extraordinario", "NOPAT económico", "no operativo")
El libro separa **tres capas** (Anexo 8-C, Tabla C.1 paso 3, Tabla C.5, C.7):
1. **NOPAT recurrente** = "Ventas − CMV a costo de reposición − gastos − depreciación económica − impuesto operativo. Sin intereses, sin diferencia de cambio ni RECPAM de la deuda" (L3992). Incluye RECPAM/diferencia de cambio **del ciclo operativo** (clientes, proveedores, IVA, cargas sociales, caja mínima) y el resultado monetario del ciclo (Ec. 8.1). **Es el que alimenta "el spread estructural, el RONIC y el momentum"** (L4321).
2. **NOPAT económico** = recurrente + **resultado por tenencia real** de bienes de cambio y bienes de uso ("forma parte del NOPAT económico del año, pero no del NOPAT recurrente", L4321; Tabla C.5: "NOPAT económico; fuera del NOPAT recurrente").
3. **Fuera del ROIC operativo**: resultados extraordinarios (ajuste g, eliminados del EBIT normalizado), caja excedente e inversiones financieras y sus resultados, inmuebles no afectados; intereses, diferencia de cambio y RECPAM de deuda financiera → van al **Kd**, nunca al NOPAT.
Además, el momentum de 3 años filtra "un resultado extraordinario o una cosecha mala" (L2112).
**Implementación sugerida:** ROIC_recurrente = NOPAT_recurrente/CI (vértice ①, RONIC, momentum); ROIC_económico = (NOPAT_recurrente + tenencia real)/CI (tooltip); partidas extraordinarias listadas aparte.

---

## 3. WACC de una empresa que no cotiza (Cap. 3 y Anexo 8-C)

- **Ec. 1.7:** `WACC = E/V · Ke + D/V · Kd · (1 − t)` — pesos de **estructura objetivo a mercado**, no contables.
- **Ec. 1.8 · CAPM híbrido:** `Ke = Rf + βL · (1 − R²) · ERP + CRP + Primatamaño + Primailiquidez`.
- **Ec. 3.6 · CRP y exposición:** `CRP = Default spreadsoberano × σacciones / σbonos` ; `Ke = Rf + β·(1 − R²)·ERP + λ·CRP + Primatamaño + Primailiquidez` (λ ≈ ingresos locales; mercado interno puro λ = 1).
- **Ec. 3.2 · Hamada:** `βL = βU × [ 1 + (1 − t) × D/E ]`.
- **Ec. 3.7 · Kd marginal:** `Kd = Rf + DSpaís + Spreadempresa` (spread por calificación sintética con cobertura EBIT/intereses). Tasas subsidiadas no bajan el WACC.
- **Ec. 3.4 · beta total:** `βtotal = βmercado / ρempresa, mercado` → **WACC del dueño** (beta total, sin prima de tamaño).
- **Ec. 3.5 · costo de la concentración:** `CC = (WACCdueño − WACCmercado) × CI`.
- **Ec. 3.3 / C.3 · conversiones:** `WACCARS = (1 + WACCUSD) × (1 + πAR) / (1 + πEE.UU.) − 1` ; `WACC real USD = (1 + WACCUSD) / (1 + πEE.UU.) − 1` ; `WACC real en pesos = (1 + WACCpesos) / (1 + πAR) − 1`. Usar inflación **esperada** (REM-BCRA).
- **Ec. C.4 · Kd efectivo implícito:** `Kd efectivo = −(Intereses + Dif. cambio deuda + RECPAM deuda) / Deuda promedio` (prueba de consistencia mensual).
- **Ec. C.6 · Kd en USD de deuda en pesos:** antes de imp. `Kd = (1 + i$) / (1 + d) − 1`; con ajuste por inflación impositivo `Kd = [1 + i$ − t × (i$ − π)] / (1 + d) − 1`; sin ajuste `Kd = [1 + i$ × (1 − t)] / (1 + d) − 1`.
- **Ec. C.7 · deuda en USD:** `Kd después de impuestos = iUSD − t × [(1 + iUSD) − (1 + π)/(1 + d)]` (si d = π: iUSD × (1 − t)).
- **Banda:** Monte Carlo con insumos **triangulares independientes**; informar **P5–P50–P95** + tornado (L1573-1578). **Ec. 3.8:** `P(spread < 0 | ROIC) = P(WACC > ROIC)`.
- Fixture Andina: Rf 4,20; βL 1,12 (βU 0,876, D/E 43%); ERP 4,23; R² 0,25; CRP 9,71; tamaño 2,0; iliquidez 1,5 → Ke 20,96%; Kd 11,0% → 7,15%; E/V 70% → WACC 16,82%; WACC dueño 19,15%; banda P95 18,6%.
Gráficos: waterfall de capas (peso × tasa), tornado, histograma/banda, líneas WACC vs riesgo país, ROIC vs los dos WACC.

---

## 4. Vértice ② EVA Momentum (Cap. 4)

- **Ec. 4.1:** `Momentumt = (EVAt − EVAt−1) / Ventast−1` (denominador: ventas del año anterior, moneda constante).
- **Ec. 4.2 · Stewart (productividad + crecimiento rentable):** `Momentum = Δ(EVA / Ventas) + (EVAt / Ventast) × gventas`. Con margen de EVA negativo, crecer resta.
- **Ec. 4.3 · pentágono:** `ΔEVA = (RONIC − WACCt) × ΔCI − ΔWACC × CIt−1`.
- **Ec. 4.4 · calidad:** `Momentum de calidad = (RONIC − WACCt) × ΔCI / Ventast−1` ; `Momentum prestado = −ΔWACC × CIt−1 / Ventast−1` ; `Índice de calidad = Momentum de calidad / Momentum total` (≈1 genuino; ≈0 o negativo macro).
- **Ec. 4.5 · margen de EVA:** `Margen de EVA = EVA / Ventas = margen NOPAT − WACC / rotación del CI`.
- **Momentum de 3 años:** `(EVAt − EVAt−3) / (3 × Ventast−3)`. **Orgánico:** restar el EVA previo de adquiridas.
- **Ec. 4.6 · aceleración:** `Aceleraciónt = Momentumt − Momentumt−1` (negativa con momentum positivo = mejora que se agota).
- **Ec. 4.7 · meta:** `Momentum requerido ≈ −Margen de EVAt / n` (n = 3–5 años).
- **Cuadrantes (Tabla 4.1)** por margen de EVA × momentum: Líder (+,+) proteger y crecer; En recuperación (−,+) sostener, vigilar calidad; En erosión (+,−) alerta de desvanecimiento κ; Rezagado (−,−) reestructurar/desinvertir.
- Fixture Andina 2025: momentum +0,72%; Stewart 1,07 − 0,36; calidad 0,25 pp, prestado 0,46 pp, índice 0,36; aceleración −0,65 pp; margen EVA −2,50%; meta 3 años +0,83%.
Gráficos: waterfall ΔEVA (efecto RONIC / efecto WACC); barras anuales calidad (azul) vs prestado (dorado) + tendencia móvil; trayectoria en el mapa de cuadrantes (dispersión, un punto por año/unidad).

---

## 5. Vértice ④ RONIC (Cap. 5, 6)

- **Ec. 5.1:** `RONICt = ΔNOPATt / ΔCIt = (NOPATt − NOPATt−1) / (CIt − CIt−1)`.
- **Ec. 5.2:** `ROICt = ROICt−1 × (CIt−1/CIt) + RONICt × (ΔCIt/CIt)`.
- **Ec. 5.3 · acumulado n años:** `RONICn = (NOPATt − NOPATt−n) / (CIt − CIt−n)` (n = 3; ciclo largo 5).
- **Ec. 5.4 · maduración por cohorte:** `RONICk(cohorte t) = (NOPATt+k − NOPATt−1) / ΔCIt, k = 0, 1, 2, …` → RONIC de régimen (asíntota) y período de maduración (año en que cruza el WACC).
- **Ec. 5.5:** `Valor del crecimiento = NOPAT1 × g × (RONIC − WACC) / [RONIC × WACC × (WACC − g)]`.
- **Ec. 6.1:** `g = Tasa de reinversión × RONIC` ; `Tasa de reinversión = ΔCI / NOPAT` ; `FCFF = NOPAT − ΔCI`.
- **Ec. 6.2:** `ROE = ROIC + (ROIC − Kd(1 − t)) × D/E` ; `g* = ROE × (1 − tasa de distribución)`. **Ec. 6.3:** `Brecha anual = (g − g*) / RONIC × NOPAT`.
- Reglas (§5.9): no usar RONIC anual si ΔCI < 5% del CI; desinversiones aparte; moneda constante; tablero = **RONIC de 3 años y RONIC de régimen, nunca el anual solo**. Registro de inversiones (monto, fecha, unidad, NOPAT esperado, NOPAT real) con revisión a 1, 2, 3 años; incluye aumentos de capital de trabajo.
- Signo: RONIC > WACC crecer crea; = indiferente; < destruye.
Gráficos: barras RONIC vs ROIC vs WACC; líneas RONIC 1 año (gris) y 3 años (azul) con banda WACC; curvas de maduración por cohorte; burbujas del registro (tamaño ΔCI, y RONIC); escalera de reinversión g vs RONIC.

---

## 6. Vértice ③ Ciclo de conversión de efectivo (Cap. 7)

- **Ec. 7.1:** `CCE = Días de cobro + Días de inventario − Días de proveedores`; cobro = CxC/Ventas × 365; inventario = Inventario/CMV × 365; proveedores = Proveedores/CMV × 365.
- **Ec. 7.2 · días de venta:** `CCEv = Días de cobro + (Días de inventario − Días de proveedores) × CMV/Ventas` ; `CTO = Ventas / 365 × CCEv`. **El vértice se reporta en CCEv.**
- **Ec. 7.3:** capital de un día de cobro = Ventas/365; de inventario/proveedores = CMV/365; `EVA de un día = WACC × capital del día`.
- **Ec. 7.4:** `∂ROIC/∂(día de cobro) = −ROIC × (Ventas/365) / CI`.
- Equivalencia: VP de la mejora perpetua del EVA = caja liberada.
- **Ec. 7.5:** `CV = σdemanda / μdemanda` (X < 0,25; Y 0,25–0,50; Z > 0,50); `Stock de seguridad = z × σdemanda × √(plazo de reposición)` (z 1,65 = 95%). Matriz ABC/XYZ (celda AZ = capital ocioso).
- **Matriz de vencimiento y reclamo (Tabla 7.1):** Al día (<15 d vencido); Vencida gestionada (≥15 d, último reclamo <15 d); **Vencida olvidada** (≥15 d y ≥15 d sin reclamo → gestión inmediata); Crítica (>90 d → previsión/legal).
- Precauciones: saldos promedio; si CxC incluye IVA, días sobre ventas con IVA (`Saldo con IVA / (flujo × 1,21) × 365`); inventario a reposición; excluir anticipos financieros.
- Benchmark sector "Distribuidores mayoristas": ciclo 69 días de venta (Anexo 12-A / 15-A).
Gráficos: waterfall de días; líneas de los 3 componentes; **reloj de caja radial**/Sankey; heatmap ABC/XYZ; matriz de cartera.

---

## 7. Capital de trabajo bajo inflación y devaluación (Cap. 8 + Anexo 8-C)

Clasificar el CTO por moneda (Tabla 8.1): CxC en pesos (monetario), inventario nacional (pesos real), inventario importado (dólar-linked), proveedores locales (pesos monetario), proveedores exterior (USD).
- **Ec. 8.1 · resultado monetario del ciclo (USD, anual):** `RM = − CxC$ × [1 − (1 + ic)/(1 + d)] + Prov$ × [1 − (1 + ip)/(1 + d)] + Invnac × [(1 + π)/(1 + d) − 1]` — **operativo, se suma al NOPAT**.
- **Ec. 8.2 · tasa de plazo de equilibrio:** `ic* = (1 + de) × (1 + WACCUSD) − 1`. Regla: ningún plazo en pesos con tasa implícita < ic*.
- **Ec. 8.3:** `EVAcrédito = CxC$ × [(1 + ic)/(1 + d) − (1 + WACCUSD)]`.
- **Ec. 8.4:** `PD = Invimportado + CxCUSD − ProvUSD` ; `Cobertura natural = ProvUSD / Invimportado`.
- **Ec. 8.5 · caja mínima:** `Caja mín = z × σflujo diario × √H + Gastos fijos diarios × H` (fuera de los días del ciclo; costo de mantenerla en pesos = π × caja mínima).
- Tablero de monedas (L3812): posición en pesos, posición dolarizada, cobertura natural, RM del mes; **prueba de estrés mensual con d = 30% y 60%**; tasa implícita revisada mensualmente.
- **Anexo 8-C, método de comparación homogénea — Ec. C.1:** `Rendimiento total nominal = NOPAT/CI + Tenencia nominal/CI` ; `spread real = spread nominal / (1 + π)`. **Ec. C.2:** `ROICN = (NOPAT + πe × NM) / CI` ; `ROICR = [NOPAT − π × M + (πe − π) × NM] / [CI × (1 + π)]`; M = CxC − proveedores − otros pasivos operativos monetarios; NM = inventario + bienes de uso + intangibles. Control: EVA real × (1 + π) = EVA nominal. **Regla del tablero (L4092): publicar el spread homogéneo nominal en USD como cifra oficial; spread real en tooltip.** (Andina: conservador −4,28 pp; homogéneo −2,18 pp.)
- **Ec. C.5** (por 1 M de saldo): crédito en pesos en USD `−saldo × [1 − 1/(1 + d)]`; crédito en USD resultado real `saldo × (d − π)/(1 + π)`.
- **Ec. C.8 · ganancia ficticia del PPP:** `Rezago = (1 + πmensual)^(DIO/2/30) − 1` ; `Margen inflado = CMV × rezago`.
- **Ec. C.9:** `VRD = Costo de reposición a nuevo × (1 − edad / vida útil) × (1 − obsolescencia)` (tasación anual, índice mensual; depreciación económica sobre ese valor).
- **Ec. C.10 · IVA:** `ΔCI = IVA en cuentas por cobrar − IVA en proveedores − IVA a pagar + saldos fiscales a favor` (ventas/CMV netos de IVA; CxC y proveedores con IVA; saldos de libre disponibilidad, retenciones y percepciones = activo operativo).
- Clasificación RFyT por origen (Tabla C.5): deuda financiera → Kd; ciclo (clientes/proveedores/IVA/caja mínima) → NOPAT; tenencia → NOPAT económico; caja excedente → fuera.
- Bimonetario (Tabla C.10): tipo de cambio documentado y constante (mayorista A 3500); flujos a TC del día/promedio mensual; saldos a TC de cierre; control `PNUSD inicio + resultadoUSD − dividendosUSD = PNUSD cierre`.
- **C.12 Rutina mensual:** cerrar bimonetario; abrir RFyT y Kd implícito; CMV a reposición y separar tenencia; actualizar bienes de uso por índice; incluir IVA y saldos fiscales; ROIC sistema A y B; publicar spread homogéneo.

---

## 8. Vértice ⑤ Probabilidad de EVA negativo (Cap. 9)

- **Ec. 9.1 (= Ec. 1.14 parte 2):** `P(EVA < 0) = Φ( −E[ROIC − WACC] / σs )` ; `σs2 = σROIC2 + σWACC2 − 2ρ σROIC σWACC`. σ histórico Andina 5,11 pp (desvío del spread). Usar desvíos de **variaciones** si hay tendencia (L4669). Agregar σmedición (Ec. 2.8).
- **Monte Carlo (Tabla 9.1)** — 10.000 iteraciones, **semilla fija 2026**:

| Motor | Media | Desvío | Distribución | Correlación |
|---|---|---|---|---|
| Crecimiento de ventas | 8,0% | 6,0 pp | Normal | — |
| Margen NOPAT | 7,31% | 1,2 pp | Normal | −0,5 con riesgo país; −0,3 con ciclo |
| Ciclo (días de venta) | 112,6 | 10 días | Normal | +0,4 con riesgo país |
| Shock riesgo país | 0 | 2,5 pp | t de Student 4 g.l. (reescalada a misma varianza) | ver arriba |
| Tasa libre de riesgo | 0 | 0,4 pp | Normal | — |

`WACC = 16,82% + 0,70 × shock de riesgo país + shock de tasa libre` (0,70 = E/V).
- **Ec. 9.2:** `Ventas = 48,0 × (1 + g) · CI2026 = 13,2 × (1 + g) + Ventas × CCEv/365` ; `EVA = Ventas × margen − WACC × (CI2025 + CI2026)/2` (13,2 = bienes de uso). Correlaciones por **Cholesky**; estimarlas en **años de crisis**.
- Salidas (Tabla 9.2): P(EVA<0) = #iter EVA<0 / 10.000; EVA esperado (media); P5; **EVA en riesgo 95% = media − P5**; **CVaR 5% = E[EVA | EVA ≤ P5]**; P95. Contribución de cada motor: cuánto baja el desvío del EVA al fijar el motor en su media (Fig. 9.4).
- **Ec. 9.3 · distancia al EVA cero:** `DEZ = E[ROIC − WACC] / σs`.
- **Calificación de valor (Tabla 9.3):** DEZ ≥ 2,0 **AAA** (P ≤ 2%); 1,0–2,0 **A** (2–16%); 0–1,0 **BBB** (16–50%, valor frágil); −1,0–0 **BB** (50–84%); < −1,0 **C** (> 84%, destrucción estructural).
- Con media negativa mirar CVaR además de P. Prueba de estrés ρ = −0,8; validación hacia atrás (frecuencia de EVA real fuera de P5–P95). Calificación trimestral.
- Fixture Andina 2026: P 87,0%; media −1,12; P5 −2,78; EaR 1,66; CVaR −3,27; P95 +0,55; DEZ −1,10 → C.
Gráficos: histograma/densidad con cola roja; nube ROIC vs WACC (dispersión con diagonal); fan chart de percentiles; **curva de excedencia** (P(EVA < x)) plan vs base; tornado de contribución.

---

## 9. Interrelaciones (Cap. 1.8 y Cap. 11)

- **Ec. 1.13 · identidad del pentágono (exacta):** `ΔEVAt = (RONICt − WACCt) · ΔCI − ΔWACC · CIt−1` (misma convención de CI en ambos años). **Test unitario del motor: la suma debe reproducir ΔEVA sin residuo.**
- **Ec. 1.14 · ecuación del pentágono:** `EVA Momentum = [ (RONIC − WACC) · ( Δ(Ventas · CCEv/365) + ΔBU ) − ΔWACC · CIt−1 ] / Ventast−1` ; `P(EVA < 0) = Φ( −E[ROIC − WACC] / σspread )`.
- **Ec. 11.1 · las cinco ecuaciones:** ① `s = NOPAT / CI − WACC` · ③ `CI = Bienes de uso + Ventas × CCEv / 365` · ④ `RONIC = ΔNOPAT / ΔCI` · ② `Momentum = ΔEVA / Ventast−1 = [(RONIC − WACCt) × ΔCI − ΔWACC × CIt−1] / Ventast−1` · ⑤ `P(EVA < 0) = Φ(−E[s] / σs)`.
- **Ec. 11.2 · modelo dinámico (simulador a 5 años):** `mt = mt−1 + λ(m* − mt−1) − 0,10 × máx(0, st−1)` ; `CCEt = CCEt−1 + λ(CCE* − CCEt−1) + 0,5 × (g − 8%)` ; `WACCt = WACCt−1 − 0,10 × EVAt−1 / CIt−1` ; λ = 0,5. Coeficientes = supuestos editables, calibrar con historia.
- **Ec. 11.3 · puntajes e índice del pentágono:**
```
p① = L(s/4) · p② = L(momentum/1,5) · p③ = L(−(CCE − CCEsector)/30) · p④ = L((RONIC − WACC)/6) · p⑤ = 1 − P(EVA < 0)
IP = (1/5) × Σi pi × pi+1      L(x) = 1/(1 + e−x)
```
(s, RONIC−WACC en pp; momentum en % de ventas; CCE en días de venta; índice cíclico p6 = p1). Neutral IP = 0,25; perfecto 1. **Coherencia = 1 − desvío de los puntajes / 0,5** (Tabla 11.1). Escalas fijas, no cambiarlas. Fixture Andina 2025: 0,26 / 0,62 / 0,19 / 0,64 / 0,20 → IP 0,116.
- Matriz de sensibilidades cruzadas 5 palancas × 5 indicadores (heatmap verde/rojo, efecto a 2 años vs inercia). Mapa causal: R1/R3 espiral del WACC; B1 crecer alarga ciclo y diluye RONIC; B2 competencia erosiona spread.
- Lecturas: spread − con momentum + = recuperación; spread + con momentum − = ventaja que se erosiona.

---

## 10. El tablero de la dirección (Cap. 12)

- **Regla 5-3-1:** 5 indicadores (pentágono), **3 gráficos: radar del pentágono, evolución del EVA, composición de su cambio (waterfall de la identidad)**, 1 decisión pedida. Todo lo demás, un nivel abajo.
- **Ec. 12.1:** `DA = números visibles en la primera pantalla / decisiones que se piden` ; meta **DA ≤ 8**.
- **Gramática (Tabla 12.1):** waterfall = composición (ΔEVA, puente del ROIC, ciclo); barras = comparación; líneas = evolución (spread, momentum, probabilidad); dispersión = relación (ROIC vs WACC); cinta = cuánto falta para cruzar (área entre curvas = spread); radar = sistema (área = índice; vértice corto = prioridad). Todo número con **tooltip: fórmula, período y base**; drill-down hasta el dato contable. Colores con significado (verde crea, rojo destruye).
- **Niveles (Tabla 12.2):** 1 Dirección (directorio): pentágono, índice, EVA y su puente, alertas, una decisión — **trimestral**. 2 Gerencia (GG y CFO): margen, rotación, días, componentes del WACC, registro de inversiones — **mensual**. 3 Operación (jefes): matriz de cobro por cliente, ABC/XYZ, proveedores, precios — **semanal**.
- **Alertas (Tabla 12.3, umbrales fijos, semáforo rojo si se cumple):**

| Indicador | Alerta | Umbral | Responde |
|---|---|---|---|
| ① Spread | Spread negativo | s < 0 | Gerente general |
| ② Momentum | Momentum negativo | ΔEVA/ventas < 0 | Gerente general |
| ③ Ciclo | Ciclo alejado del sector | CCE > sector + 30 días | Comercial y compras |
| ④ RONIC | Capital nuevo destruye valor | RONIC < WACC | Comité de inversiones |
| ⑤ Probabilidad | Destrucción probable | P(EVA < 0) > 50% | Directorio |
| Índice | Pentágono desequilibrado | IP < 0,25 | Directorio |

Prioridad = primera alerta activa en ese orden. Mapa de alertas año × indicador: alertas persistentes = estructurales.
- **Narrativa por reglas:** titular por signo de spread y momentum (p. ej. "Destruye valor, pero se recupera"; "Crea valor y acelera"); porqué según origen del momentum (calidad si RONIC > WACC / prestado); acción según primera alerta; cierra con "Decisión que se pide al directorio". Ejemplo literal en L5847/L5955.
- **Comparación con el sector (Anexo 12-A):** spread, ROIC, WACC, ciclo, crecimiento: empresa vs sector y diferencia ("peor/mejor que el sector").

---

## 11. Gobierno e incentivos (Cap. 13)

- **Ec. 13.1:** `Bono declaradot = (Bono objetivo + x × ΔEVAcalidad, t) × Mpentágono` ; `Bancot = Bancot−1 + Bono declaradot · Pagot = máx(0, Bancot) / 3` (saldo negativo se arrastra = malus).
- **Ec. 13.2:** `ΔEVAcalidad = ΔEVA − Efecto WACC = ΔEVA + ΔWACC × CIt−1 = (RONIC − WACCt) × ΔCI`.
- **Ec. 13.3:** `M = mín(1,5 ; máx(0,5 ; √(IP / 0,25)))`.
- **Ec. 13.4 · dividendos:** si RONIC > WACC: reinversión = g / RONIC, se distribuye el resto; si RONIC ≤ WACC: no reinvertir en crecer, distribuir el flujo libre sobre la caja mínima.
- **Indicador por nivel (Tabla 13.1):** Directorio: IP y P(EVA<0), 3 años; GG: ΔEVA de calidad con multiplicador, banco 3 años; Comercial: margen NOPAT y días de cobro, anual; Compras/logística: días de inventario y proveedores, anual; Finanzas: WACC dentro de la banda y caja mínima, anual; Comité de inversiones: RONIC del registro, por proyecto 3 años. Metodología fija 3 años; exclusión simétrica del momentum prestado.

---

## 12. Sistema operativo del valor (Cap. 15)

- **Modelo de datos (Tabla 15.1):** hechos de resultados (mes × cuenta); hechos de saldos (mes × cuenta, incl. IVA); **mapa de cuentas** (cuenta → operativo/financiero/fuera, según Anexo 8-C); hechos diarios (día × cliente/artículo: vencimientos, stock); mercado mensual (Rf, ERP, riesgo país, IPC, TC); inversiones (proyecto, monto, fecha, RONIC observado).
- **Ec. 15.2 · CUSUM:** `St = máx(0 ; St−1 + xt − μ0 − k)`; alerta si `St > h`. Andina días de cobro: μ0 = 71,5 (meta), k = 1, h = 5 (alertó en septiembre sin cruzar el umbral fijo de 76). k = mitad del cambio a detectar; calibrar k y h con historia.
- **Ec. A.1 (Anexo 15-A) · frecuencia:** `Pentágono: mensual si σvalor > 40%; trimestral si no` ; `Ciclo: semanal si capital de trabajo/ventas > 15%; mensual si no` ; `k del CUSUM ≈ 0,5 × (cambio a detectar) · cambio a detectar ≈ 5% de los días del ciclo`. Filas relevantes: **Distribuidores mayoristas** σ 33%, CT/V 17,4%, ciclo 69 d → pentágono trimestral, ciclo **semanal**, k 1,7; **Agro** σ 37%, 17,3%, 64 d → trimestral, semanal, k 1,6; Química básica 29%, 16,2%, 57 d → trimestral, semanal, k 1,4. (Con el sistema, el cap. 15 igualmente calcula los cinco indicadores todos los meses en 12m móviles.)
- **IA (Tabla 15.2):** narrativa, preguntas al tablero (drill-down), escenarios (Monte Carlo/modelo dinámico), anomalías, pronóstico; reglas: la IA lee, no calcula; toda respuesta cita cuenta, mes y fórmula; decisión humana.
- Hoja de ruta 12 semanas: datos → pentágono mensual de 24 meses validado contra balances → WACC/Monte Carlo/calificación → tablero/alertas/CUSUM → incentivos → IA.

---

## 13. Predicción con ML (Cap. 10, breve)

Objetivo: spread del año siguiente. Variables (Tabla 10.1): spread actual; Δ ciclo (días de venta); Δ margen NOPAT; Δ riesgo país; crecimiento de ventas; RONIC − WACC acotado ±30 pp. **Ec. 10.1:** `h1 = tanh(W1 x + b1)` (16) · `h2 = tanh(W2 h1 + b2)` (8) · `ŝt+1 = W3 h2 + b3`; 249 parámetros, L2 α = 0,001, early stopping 10%. Baseline obligatorio: persistencia; partición temporal; ML mejora ~19% RMSE; con una sola empresa y ~10 años, preferir regresión regularizada. **Ec. 10.2:** Shapley sobre el pronóstico `ŝ2026 = ŝ(x̄) + Σk φk`. Alerta: pronóstico < −2 pp → revisar plan; mostrar siempre con intervalo y junto al Monte Carlo. "La red en vivo" = simulador con pesos embebidos (waterfall Shapley + curva vs salto de riesgo país).

---

## 14. Notas de implementación para DESAB (derivadas del libro)

1. Motor mensual TTM (Ec. 15.1, 14.1); WACC trimestral con CRP promedio 3–6 meses; momentum 12m vs 12m previos.
2. Vértice ① con NOPAT recurrente (sin tenencia, sin extraordinarios); ROIC económico y reportado + IIC en tooltip/nivel 2.
3. Cifra oficial: spread homogéneo nominal USD (Ec. C.2); conservador y real como controles. Bimonetario con TC mayorista A 3500.
4. CI con IVA y saldos fiscales a favor (Ec. C.10); días con bases coherentes.
5. Tests: fixtures de Andina (spread −4,28; momentum +0,72%; RONIC 20,3% / 3 años −19,1%; CCE 126 / CCEv 112,6; P analítica 79,9%; MC 87,0%; IP 0,116; identidad Ec. 1.13 sin residuo).
