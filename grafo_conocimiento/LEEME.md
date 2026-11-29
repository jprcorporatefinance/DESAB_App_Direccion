# Grafo de conocimiento ejecutable · piloto costo de capital

28/11/2026. Piloto del paso del RAG plano a un grafo que calcula, sobre Damodaran y Pereiro. Ninguna fórmula entra sin cita (libro, DOC del RAG y página), y ninguna queda como «OK» sin reproducir el ejemplo numérico de su libro.

## Las cinco capas y dónde está cada una

| Capa | Qué hace | Archivo |
|---|---|---|
| 1. Corpus y RAG | Fuente de todo: `E:\LECTURA OBLIGADA\_rag_jpr\buscar.py` (BM25 sobre `biblioteca2.db`). Cada ficha cita DOC y página PDF. | (RAG, no se tocó) |
| 2. Fichas tipadas | 24 conceptos, 26 fórmulas, 10 parámetros, 12 restricciones, 29 relaciones y 2 reglas de elección | `fichas/costo_capital.json` |
| 3. Unificación de escuelas | Un concepto `riesgo_pais` con dos variantes con autor (`riesgo_pais.pereiro`, `riesgo_pais.damodaran`) y la regla de elección `JPR.riesgo_pais` | `fichas/costo_capital.json` → `conceptos`, `relaciones`, `reglas_eleccion` |
| 4. Capa ejecutable | Cada fórmula es una expresión SymPy compilada a función (las tablas, como el rating sintético, son funciones de Python). El grafo arma el orden solo, recalcula sólo lo que depende de un dato y evalúa las restricciones. Control de unidades por álgebra de dimensiones. | `motor.py`, `fichas/grafo_wacc.json` |
| 5. Agente tipo Logic-LM | Pregunta → consulta formal → validador → grafo → respuesta con traza, citas y verificador de cifras | `consulta.py`, `puente_logic_lm.py` |

Pruebas: `verificar.py` (contra los libros y del control de unidades) y `desab.py` (contra la app).

## Cómo se corre

Desde `DESAB_plataforma`:

```powershell
python -m grafo_conocimiento.verificar
```

```powershell
python -m grafo_conocimiento.desab
```

```powershell
python -m grafo_conocimiento.consulta "¿Cuánto da el Ku si el riesgo país sube a 1.070 pb?"
```

Salidas en `salidas/`: `tabla_verificacion.md/.json` y `desab_costo_capital.md/.json`. Necesita `sympy` (instalado hoy con pip, versión 1.14).

## Resultado 1 · verificación contra los libros

51 filas: **45 OK, 1 OK en cadena, 3 a revisar y 2 sin ejemplo**. El control de unidades pasa 9 de 9 pruebas: rechaza tasa + veces, monto + días, días sin pasar a años, una cobertura declarada como tasa y un Ku cargado como 17,72 en vez de 0,1772.

Los que no dan con los números impresos:

- **Embraer, pesos con deuda neta** (Damodaran, *Investment Valuation*, DOC 551 p. 325): 12.729 / 11.307 = 1,125763. El libro imprime 112,57 % y −12,57 %: trunca en vez de redondear. Quedan «a revisar» aunque la diferencia sea de redondeo.
- **Embraer, WACC con deuda neta** (p. 325): con el Ke redondeado del libro (7,57 %) da 7,92 %. Con el Ke sin redondear que sale del paso anterior en el grafo (7,568 %) da 7,91 %, como el libro: **OK en cadena**.
- **Microsoft, WACC** (p. 324): 10,89 % × 0,9693 + 3,82 % × 0,0307 = 10,67 %, y el libro dice 10,65 %. Falta leer la Illustration 8.9, de donde viene el Ke, para ver si hay un error tipográfico.
- Sin ejemplo: la ec. 3.16 de Pereiro (el Exhibit 3.34 da resultados sin entradas) y las primas en la tasa (es la regla de JPR; se verifica con DESAB).

## Resultado 2 · DESAB: el grafo reproduce la app

Con `valuacion/datos/valor_solvencia.json`, el grafo da los cinco valores de la app al sexto decimal: Ku **17,72 %**, Ke **18,09 %**, βL 0,5946, WACC de valuación 14,13 % y Ku real 15,25 %.

| Variante | Ku | Ke | WACC |
|---|---|---|---|
| **JPR: Pereiro (1 − R²) + tamaño 3 pp + iliquidez 2 pp** | **17,72 %** | **18,09 %** | **14,13 %** |
| Damodaran λ = 1 con las mismas primas (sólo cambia la ruta del riesgo país) | 21,25 % (+3,53 pp) | 21,82 % (+3,73 pp) | 16,74 % |
| Damodaran puro: λ = 1, sin primas | 16,25 % (−1,47 pp) | 16,82 % | 13,24 % |
| Damodaran puro con el EMBI como spread | 17,04 % | 17,62 % | 13,80 % |
| Damodaran λ = β, sin primas | — | 13,06 % | — |

**De dónde sale la diferencia.** Las dos rutas comparten Rf (4,92 %) y βu·ERP (2,05 %). Pereiro suma el EMBI entero (6,48 %) y achica la prima de mercado en un 35 % (βpaís 1,24 × (1 − R² 0,48) − 1): el riesgo país neto es **5,75 %**. Damodaran suma λ × spread × σ acciones / σ bono = 1 × 5,97 % × 1,554 = **9,28 %**: 3,53 pp más. Con λ = 1, Damodaran trata a DESAB como cualquier empresa argentina. Su libro admite una λ menor sólo si la empresa vende afuera, y DESAB vende todo en el país.

Las restricciones que se encienden con los datos de DESAB, todas como aviso:

- **El WACC efectivo (4,97 %) no sirve para descontar**: queda debajo del piso Rf + EMBI (11,40 %). Sirve para el EVA; para valuar se usa el Ku. Es lo que ya dice `tasas.por_que_no_se_mezclan`, ahora como regla.
- **Kd debajo del soberano**: DESAB toma préstamos al 7,55 % y el país paga 4,92 % + 5,97 %. Damodaran (DOC 551 p. 317) lo admite sólo con ingresos en dólares. En DESAB lo explican el negocio dolarizado del agro y la tasa 0 de los planes de proveedores.
- **Kd observado contra el sintético**: con la cobertura EJ26 (EBIT 2,52 / intereses 1,45 = 1,73) el rating sintético es B− y el Kd sintético da 16,89 %. El grafo usa el observado (regla `JPR.kd`, que sigue a Damodaran ACF p. 195: sin rating, primero la historia de préstamos) y deja el sintético como control.
- **Escuela**: Damodaran no admite la prima de tamaño (DOC 551 p. 312). La regla JPR la mantiene en 3 pp. Se informa y no bloquea.

Recálculo incremental: con el EMBI diario del 20/11 (1.070 pb) se recalculan 8 nodos (Ku 17,72 → 21,94 %, Ke 18,09 → 22,31 %, WACC 14,13 → 17,08 %). No se tocan los 14 que no dependen del EMBI, entre ellos βL, Kd y toda la ruta de Damodaran. SymPy da además las derivadas: ∂Ku/∂EMBI = 1 en Pereiro y 0 en Damodaran, porque Damodaran usa el spread de su rating y no el EMBI; ∂Ku/∂R² = −0,025 y ∂Ku/∂ERP = 0,30 en Pereiro contra 0,46 en Damodaran.

## Resultado 3 · consultable desde el motor tipo Logic-LM

- `pentagono/logic_lm.py` tiene dos agregados chicos, envueltos en try/except. Si la pregunta es de Ku, Ke, WACC, Kd, beta o riesgo país, `preguntar()` agrega `grafo` a la respuesta. `rutas()` suma `GET /api/pentagono/grafo` (fichas, verificación y DESAB) y `POST /api/pentagono/grafo/preguntar`.
- Se probó en una instancia aparte, el 8799 (configuración `desab-grafo-8799`). El 8798 corría con el código anterior, lo había levantado otra sesión y no se reinició. El 8790 tampoco se tocó: no tiene recarga automática.
- La pantalla `#/logic-lm` (`pentagono/web/logic_lm.js`) tiene la sección «Grafo de conocimiento · costo de capital», antes de «Calibración». Muestra:
  - cuatro cifras: ejemplos reproducidos, Ku JPR, Ku de Damodaran y restricciones;
  - la regla de elección;
  - el Ku según la escuela y de qué está hecho en cada ruta (un clic abre la traza con la fuente de cada paso y las derivadas de SymPy);
  - una caja propia para preguntarle al grafo;
  - la tabla de verificación, las restricciones y el recálculo con el EMBI de 1.070 pb.
  
  Además, cuando una pregunta de «Preguntar ahora» es de costo de capital, debajo de la respuesta del motor de reglas aparece el bloque G del grafo. No se tocó `web/app.js`.

**Traductor con el abono, sin API.** La caja de preguntas del grafo traduce con el modelo chico del plan de Claude Code (`claude -p`, Haiku, sin herramientas), con la misma función `_claude` que usa el motor de reglas. Sólo funciona en esta PC y en un servidor sin ingreso; si no, o si `DESAB_LOGIC_SIN_LLM=1`, traduce el determinístico por palabras clave.
- El modelo sólo traduce la pregunta a la consulta formal. Recibe la lista de datos con su valor de hoy, para que «300 pb más» sume sobre el EMBI actual.
- Si lo que traduce no pasa el validador, se usa el traductor determinístico.
- Las cifras las calcula siempre el grafo y las controla el verificador.
- Si el dato que se cambió no entra en la ruta elegida (por ejemplo, el spread soberano de Damodaran cuando rige la regla de Pereiro), la respuesta lo avisa.
- Tarda unos 30 segundos por pregunta.

## Resultado 4 · segundo dominio: solvencia (Altman y Merton)

Mismo método, sin tocar la receta. Archivos: `fichas/solvencia.json` (10 conceptos, 21 fórmulas, 4 parámetros, 7 restricciones, 16 relaciones y 2 reglas de elección) y `fichas/grafo_solvencia.json`.

**Fuentes:**
- Altman, Hotchkiss y Wang, DOC 1: Z, Z′ y Z″ (págs. 203, 214 y 215), medianas del Z″ por grado (Fig. 10.15, p. 216), mortalidad por calificación (Figs. 10.9 y 10.10, págs. 210–211) y la Fig. 10.19 (p. 222).
- Jorion, *FRM Handbook*, DOC 1096: ejemplo completo de Merton (p. 534) y DD de KMV (p. 620).
- Saunders y Cornett, DOC 2846: ejemplo 10-8 (págs. 346–347).
- Christoffersen, DOC 1091: fórmulas (págs. 282–285).

**Motor:** soporta varios dominios (`Grafo(dominios=["costo_capital", "solvencia"])`). Al juntarlos, los nodos con el mismo nombre (`rf`, `spread_pais`, `tabla_rating`, `kd`) son uno solo. El control de unidades suma años y volatilidad: r·T y σ²·T tienen que dar adimensionales, y `log`, `exp` y `erf` sólo aceptan argumentos sin unidad.

**Verificación:** 25 OK, 6 a revisar y 10 fórmulas sin ejemplo.
- La mortalidad acumulada reproduce las 5 cifras de la Fig. 10.10.
- Merton reproduce N(d1), N(d2), S = 13,59, B = 86,41, EDF 33,47 % y el spread de 4,07 % de Jorion, y h1, h2 y φ = 1,33 % de Saunders.
- El valor del préstamo de Saunders da 93.866,42 contra 93.866,18 impreso: el libro redondea 1/d a 1,1111.
- En la Fig. 10.19, ninguna de las dos reglas para leer la tabla de medianas reproduce los seis grados. La de umbral, que usa la app, acierta 4; la de la mediana más cercana, 3. Las dos quedan como variantes, y la regla `JPR.bre` elige la de umbral.
- Ni Altman ni los libros de Merton traen un Z″ calculado con sus cocientes: el Z″ se verifica contra la app.

**DESAB EJ26:** reproduce los 12 números de solvencia de la app: X1–X4, Z″ 5,14 (BB−), Z″ repetible 4,94 (B+), PD del grado 0,91 % a 1 año y 10,67 % a 5, DD de Merton 0,90 y PD 18,52 %. Reproduce también la sensibilidad a σ de 15 %, 24,5 % y 35 %.

Cuatro vías para el Kd en el mismo grafo:

| Vía | Kd |
|---|---|
| Observado (regla `JPR.kd`) | 7,55 % |
| Rating sintético por cobertura (1,73 → B−) | 16,89 % |
| Grado de Altman (BB− → B+ en la tabla de Damodaran) | 14,14 % |
| Merton (Rf + spread estructural 2,25 %) | 7,17 % |

Avisos nuevos:
- El Z″ repetible baja de grado.
- Merton se calcula con el activo contable y una σ supuesta: es una referencia, no una EDF calibrada.
- La PD de Merton supera el 10 %.
- La PD de Altman y la de Merton difieren en más de 5 pp.
- **Hay dos Rf**: Merton usa 4,20 % y el costo de capital 4,92 %. Con el mismo Rf, la PD de Merton baja a 17,7 % y el spread a 2,13 %.

En la pantalla `#/logic-lm`, la sección «Grafo de conocimiento · solvencia (Altman y Merton)» va debajo de la del costo de capital. Muestra:
- de qué está hecho el Z″, en cascada;
- el Kd según la vía;
- la PD de Merton según σ, junto a la mortalidad del grado de Altman;
- preguntas de ejemplo que van a la misma caja de preguntas;
- la tabla de verificación y las restricciones.

La consulta tipo Logic-LM entiende las dos materias; por ejemplo, «¿qué PD da Merton si la volatilidad es 35 %?» responde 29,54 %.

## Resultado 5 · tercer dominio: valor y EVA (McKinsey, Koller)

- **Fuente.** Koller, Goedhart y Wessels, *Valuation*, 7.ª ed., DOC 571. El inventario de ejemplos está en las notas compartidas de la sesión (`koller_inventario.md`).
- **Fichas.** `fichas/valor.json` tiene 14 fórmulas: ROIC, RONIC, tasa de inversión, flujo con 1 − g/RONIC, beneficio económico por las dos vías, fórmula de los impulsores, perpetuidad, valor = IC + VP(EP), valor de continuidad por EP, valor presente, puente al capital y WACC. También tiene 7 restricciones de ocho campos y dos reglas de elección: `JPR.tasa_eva` (el EVA con el costo efectivo) y `JPR.tasa_valor` (valuar con el Ku).
- **Grafo.** `fichas/grafo_valor.json` toma el `ku` del grafo de costo de capital.
- **Unidad nueva.** `flujo` (M USD por año). Con ella, flujo / tasa = monto y monto × tasa = flujo.
- **Verificación:** 33 OK, 2 a revisar y 1 sin ejemplo. Los dos a revisar son redondeos que el libro declara (GlobalCo: EP del año 3 y valor de continuidad por EP). Las erratas del texto se resolvieron con el Exhibit y quedaron anotadas: Value Inc. al 8 % con ROIC 20 % y no 25 %.
- **DESAB.** Reproduce al sexto decimal el ROIC (4,81 %), el ROIC repetible, el EVA (−0,10), el EVA repetible (−0,67), el cargo por capital y el VP del valor de continuidad del status quo (1,7619, con RONIC = NOPAT EJ31 / K EJ30).
  - El EVA de cada ejercicio, recalculado con el mismo grafo, da igual que la app en 14 de 16.
  - EJ11 y EJ12 tienen capital negativo: ahí la app toma EVA = NOPAT. Quedó la restricción «capital negativo».
- **Hallazgos.**
  - El RONIC terminal es 2,86 % contra un Ku de 17,72 %, así que crecer destruye valor: un peso reinvertido vale 0,16.
  - Si se valuara con el costo efectivo, el valor de continuidad pasaría de 3,98 a 21,1 M USD. Ese aumento sale de un subsidio de los proveedores.
  - El EVA al Ku sería −8,16.
- **Pantalla.** La sección «valor y EVA» de `#/logic-lm` tiene cuatro gráficos:
  - de qué está hecho el ROIC (repetible y no repetible), contra el costo efectivo;
  - el EVA por ejercicio, recalculado por el grafo;
  - el cuadro de Koller (múltiplo del NOPAT según RONIC y g, con DESAB marcado);
  - qué cambia según la tasa.

## Resultado 6 · cuatro dominios más: CFROI, capacidad de deuda, calidad contable y finanzas operativas (28/11)

Mismo método en cada uno: inventario de ejemplos por un subagente (notas compartidas: `madden_inventario.md`, `donaldson_vf_inventario.md`, `beneish_aw_inventario.md`), fichas con los ocho campos en restricciones y reglas, verificación contra el libro y prueba con DESAB. El grafo completo tiene 7 dominios y 200 nodos.

| Dominio | Libros (DOC) | Verificación | Reproduce la app | Lo que dice de DESAB |
|---|---|---|---|---|
| `cfroi` | Madden (27, 530) | 16 OK, 1 a revisar (Dover, redondeo por acción) | CFROI de los 14 ejercicios, % Future, valor, crecimiento sostenible | CFROI 4,40 % contra Ku real 15,25 %: −7,93 M por año; con fade HOLT, 5,06 % en cinco años |
| `deuda` | Donaldson (38), van Frederikslust (39) | 15 OK | caja de la recesión (−3,97), servicio, techo (−6,27) y los 12 escenarios | Donaldson: insolvente en la recesión más probable. Van Frederikslust con la PD de Altman de a priori: presta (PD a posteriori 0,11 %) |
| `manipulacion` | Beneish (2) | 4 OK, 6 definiciones sin ejemplo (el artículo no calcula ninguna empresa) | cifra nueva: la app no tenía M-Score | M −3,09 (corte −1,78), probabilidad 0,10 % |
| `finanzas` | Asquith y Weiss (8) | 13 OK | ciclo de caja a jun-26 (12,1 días) | cobertura de intereses 1,73; colateral 12,7 veces la deuda bancaria pero 87 % del pasivo |

- El motor suma la TIR de Madden (`cfroi_tir`) como función de Python.
- Los dominios se enganchan por nodo:
  - el CFROI se compara con el `ku_real`;
  - el a priori del banco es la `pd1_altman`;
  - el colateral usa la `caja_0` de Donaldson;
  - la cobertura usa el `ebit` de solvencia;
  - el crecimiento sostenible usa el ROE del grafo de deuda.
- Aproximaciones declaradas:
  - en Beneish, AQI = 1 por la regla del artículo (denominador 0) y TATA ≈ ΔK / activo;
  - en van Frederikslust, la caja de jun-26 y las ganancias retenidas = ΔPN.
- El puente usa `dominio(nombre)`, genérico, para los dominios nuevos. El mapa tiene un botón por dominio, y su altura crece con la columna más larga.
- Fuera: Pratt (escaneado, necesita OCR).

## Mapa visual y ontología de ocho campos

- `mapa.py` arma el grafo entero (datos, fórmulas, reglas y flechas) con el valor de DESAB y el estado de verificación de cada fórmula. Rutas: `GET /api/pentagono/grafo` (campo `mapa`) y `POST /api/pentagono/grafo/mapa` con `{"fijar": {dato: valor}}` para recalcular.
- En pantalla, la sección «el mapa entero»:
  - dibuja el grafo por columnas, desenredadas por baricentro;
  - un clic en un nodo abre su ficha;
  - se puede mover un dato y ver en verde qué se recalcula;
  - arriba, la escalera simbólica → búsqueda → neuronal → traza.
- Cada restricción y regla de elección tiene ocho campos: id, nombre, clase, condición (en palabras y en fórmula), umbral y unidad, fuente, dueño, negociable y frecuencia. Dueño, negociable y frecuencia son una propuesta de JPR del 28/11/2026, a firmar. En pantalla se ven como tarjetas.

## Cómo se repite con Altman, Merton, McKinsey y el resto de las carpetas

La receta es la misma. Cambian la ficha y el grafo; el motor no se toca.

1. **Inventario por RAG.** Por libro, `buscar.py "<fórmula en inglés>" --libro <autor>` y `--leer DOC PAG` en las páginas con «Example», «Illustration» o «Exhibit». Hay que anotar la fórmula, las entradas impresas y el resultado impreso.
2. **Fichas.** Se crea `fichas/<dominio>.json` con el mismo esquema. La regla de admisión: una fórmula entra como «OK» sólo si `verificar.py` reproduce su ejemplo. Si no, queda «a revisar» con la nota de por qué.
3. **Unificar sin aplanar.** Cuando dos autores miden lo mismo distinto, va un concepto con variantes con autor y una regla de elección JPR con su fecha y fuente.
4. **Grafo.** Se crea `fichas/grafo_<dominio>.json` con nodos de dato y aplicaciones. Los grafos se conectan por nodos con el mismo nombre (`wacc`, `ku`, `ebit`, `intereses`).
5. **Prueba contra la app.** Hay que reproducir la cifra que hoy muestra el Pentágono antes de proponer cambios.

Lo que cambia en cada carpeta:

- **Altman (Z, Z′, Z″).** Los coeficientes van como parámetros por versión y mercado. Las zonas (Z″ < 1,1 / 1,1–2,6 / > 2,6) y el mapeo a rating son restricciones y tablas. Se engancha con este grafo: Damodaran (DOC 551 p. 315) propone usar el Z para el rating sintético, y queda como variante del nodo `spread_firma`. El ejemplo de control es el Z″ de la app (4,94 repetible EJ26).
- **Merton.** DD y PD con `sympy.erf` para la normal. La σ de los activos es un parámetro con fuente (hoy 24,5 %, `motor_apv.py`). Restricciones: σ > 0 y valor de los activos > deuda. Alimenta `kd` como tercera variante, junto al observado y al sintético.
- **McKinsey (Koller y otros).** Hecho el 28/11 (resultado 5). NOPAT, capital invertido, ROIC, RONIC y la fórmula del valor por los impulsores, valor = NOPAT·(1 − g/RONIC)/(WACC − g), con sus ejemplos. Restricciones: g < WACC y reinversión = g/RONIC. El nodo `wacc` sale de este grafo. Ahí se ve la regla «el EVA usa el efectivo y el valor usa el Ku».
- **Madden (CFROI), Donaldson y van Frederikslust, Beneish y Asquith-Weiss.** Hechos el 28/11 (resultado 6). El mismo patrón. Las reglas de Logic-LM que hoy citan esos libros (`reglas_finanzas.json`) pasan a apuntar a fichas en vez de a páginas sueltas.
- **Pratt (Capital Cost).** Está escaneado y necesita OCR antes de entrar.

El tiempo de este piloto fue en buena parte leer las páginas de ejemplos. Para escalar conviene un paso semiautomático: un modelo propone la ficha desde la página y `verificar.py` decide si entra. Es el mismo patrón que el verificador de Logic-LM: el modelo traduce y redacta, el cálculo manda.

## Supuestos y límites

- λ de DESAB = 1 (primera vía de Damodaran). Por ingresos daría más de 1, porque DESAB vende todo en el país; no se usó por falta del dato de la empresa argentina promedio.
- El spread y el multiplicador de volatilidad de Argentina son los de Damodaran de julio 2026 (`tasas.comparables`). La variante con el EMBI va como sensibilidad.
- La tabla de rating para empresas chicas es de 2000 (ACF p. 196). Sirve para clasificar, no como spread vigente. La de grandes es de 2024.
- E = 12,93 M USD y D = E × D/E, para respetar el D/E con seis decimales de la app (bancos 5,56 M).
- Fuera del piloto: Pratt, la Illustration 8.9 de Damodaran y la pantalla del grafo en el Pentágono.
