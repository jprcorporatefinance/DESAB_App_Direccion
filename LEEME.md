# DESAB · Gestión integral

Una sola plataforma para gestionar DESAB: la Dirección, los estados financieros, Comercial (clientes y cotizador), el presupuesto, el análisis por entidad, la tesorería, los bancos, los granos y la cobertura, el cierre y reporting mensual, y la biblioteca de entregables de la consultoría. Tiene un servidor, un acceso, un diseño y una sola foto de lo real.

Reemplaza a tres herramientas sueltas, que quedan retiradas:

| Herramienta anterior | Dónde quedó |
|---|---|
| Presupuesto (`DESAB_presupuesto_app`) | Módulos Presupuesto y Análisis |
| Flujo de fondos (`DESAB_cashflow_app`, puerto 8780) | Módulo Tesorería |
| Estados y tesorería (`desab-estados`) | Cierre y reporting, y Tesorería |
| Clientes y cotizador (`DESAB_clientes_app`, puerto 8770) | Grupo Comercial: Clientes (`/clientes/`) y Cotizador (`/cotizador/`) |

Los vendedores entran con su usuario (perfil VEN y su número de vendedor) y ven sólo el cotizador con su cartera.
Se entra desde la red de Desab o con la VPN, en una dirección fija (`http://gestion.desab.local`).

Preparado por JPR Consulting · Juan Pablo Rossi.

## Módulos

| Grupo | Pantallas | Qué resuelve |
|---|---|---|
| **Tablero de la Dirección** (`/pentagono/`) | Mapa, Cierre del mes, Pentágono, ROIC repetible, Presupuesto y palancas, Caja diaria, Estados RT 54, Tablero tradicional, Bienes de uso, Organización | La presentación para el Directorio según «El Pentágono del Valor»: flujograma de la máxima agregación al comprobante, estado del cierre del mes, los cinco indicadores en 12 meses móviles con alertas y Monte Carlo, ROIC repetible y no repetible mes a mes, presupuesto de DESAB contra real por sus clasificaciones, simulador de palancas, caja diaria, RT 54 contra el mismo período anterior reexpresado y el asiento de amortizaciones. Ver `pentagono/LEEME.md`. |
| **Dirección** | Resumen para la Dirección | Una pantalla con el titular del mes, seis números con semáforo, lo mejor, lo peor y el riesgo, las decisiones pendientes y cinco gráficos con «cómo leerlo». |
| **Presupuesto** | Resumen, Estados, Por entidad, Reglas de decisión, Riesgo, Supuestos, Versiones | Presupuesto integral mes a mes por entidad: resultados, situación patrimonial y flujo. Está optimizado por EVA dentro del apetito de riesgo, con topes de estructura, dotación, piso de precio y Monte Carlo. |
| **Análisis** | Análisis por entidad | Consolidado o cualquier plaza, negocio o área: cascada hasta el EVA, a dónde va cada dólar (flujo), tres años de historia, cintas de ranking, composición del gasto, rubros, deudores y comparación entre entidades. |
| **Tesorería** | Posición del día, Proyección, Sucursales, Conciliación, Planificación, Proyectado vs real | Posición por capas al saldo del mayor y proyección diaria a 6 meses, con la grilla plegable y la edición de partidas. **La proyección está en revisión** (ver más abajo). |
| **Bancos** | Posición bancaria, Movimientos, Conciliación, Conexión y configuración | Saldos y movimientos por Interbanking (API), por extractos o por los extractos que Tesorería ya importa al ERP. Conciliación contra los libros con puente, sugerencias y asientos propuestos. |
| **Granos y cobertura** | Mercado, Posiciones, Coberturas, Canje y cosecha | Ajustes de A3 Mercados (futuros, opciones y dólar futuro), posiciones del ERP valuadas a mercado, exposición, registro de coberturas, propuesta de cobertura y quintales de canje. |
| **Equilibrio financiero** (Dirección) | Equilibrio financiero | 18 indicadores de liquidez, rentabilidad, solvencia y riesgo con su meta (informe «Quince campañas», a aprobar por el Directorio), el estado de hoy, el de hace 12 meses y la serie de 24 meses. Saldos de la foto de lo real, resultados en 12 meses móviles, ROIC/WACC/EVA de Rentabilidad; cartera vencida, concentración, previsión, refinanciaciones y proveedor principal de la base del ERP (sin VPN quedan «sin dato»). |
| **Valuación** (Análisis) | Valor por CFROI (Madden), Valor presente ajustado (APV) | Dos métodos que se controlan entre sí. CFROI: retorno real sobre activos brutos en dólares corrientes contra la tasa real (mercado + riesgo país + tamaño + apalancamiento), ciclo de vida desde EJ13, mapa de Madden (existentes + inversiones futuras + no operativos − deuda), fade HOLT a 40 años, «fijar la línea» (CFROI necesario al año 5), sensibilidad y fuentes y usos de fondos (figura 3.2) por ejercicio. APV: operación sin deuda a Ku, escudo fiscal riesgoso, subsidio de tasa del proveedor, costos de dificultades (Altman Z'' y liquidez), patrimonio como opción (Merton) y descuento por iliquidez (Finnerty), caminos «sigue igual» y «plan». Los parámetros se cambian en pantalla; la base es la serie de Rentabilidad y la base del ERP («Releer el ERP», con VPN). |
| **Organización** | Organigrama, Mi puesto, Autorizaciones y accesos, Manual de organización, Remuneraciones y costo laboral, Presupuesto integral por responsable | El organigrama vivo (119 personas, alta/baja/cambios con historial) con escala jerárquica de 6 niveles, la matriz de autorizaciones por nivel, el perfil de la plataforma de cada puesto (y la creación de usuarios desde el organigrama), el manual de puestos (misión, funciones, derechos, obligaciones, objetivos), 12 procedimientos y el gobierno corporativo. Remuneraciones (confidencial): bruto, neto, lo que percibe cada persona por todo concepto y el costo laboral total para DESAB, con subtotales por dirección, departamento y sector, conciliado contra la contabilidad. Presupuesto integral: qué dato aporta cada responsable, en qué semana, quién lo aprueba, y la vista integrada con los números de la versión del presupuesto. |
| **Presupuesto por organigrama** (Presupuesto) | El plan, Organigrama, Estado de resultados, Hallazgos aplicados, Control contra lo real, Cómo se construye | Reformulación del ejercicio 2026/27 construida desde la unidad mínima (cliente × rubro × mes y cuenta contable × mes) hasta el estado de resultados contable de la empresa, persona por persona del organigrama, con drill-down. Real hasta el último cierre y presupuesto después; los hallazgos de los análisis de JPR (precio del plazo por grado, grado 5, previsión, estructura, pedido mínimo, tres plazas, línea comprometida, fideicomiso, posición en pesos, fiscal) entran cada uno con su responsable. Cada responsable ajusta sus partidas y las envía; su cadena de mando aprueba. Con «Actualizar», lo real de cada partida se compara con la misma clave. |
| **Impuestos y cierre mensual** | Tablero fiscal, Ingresos Brutos y tasas del mes, Asientos del cierre (propuestos), Conciliación de retenciones y percepciones, Optimizador impositivo, Calendario del cierre, Reglas e histórico | Convenio Multilateral por jurisdicción y actividad (reproduce al peso las 33 liquidaciones presentadas 01/2024–09/2026), prorrateo por sucursal, tasas de 8 municipios y posición de IVA. Propone los asientos de provisión de IIBB, tasas, IVA, reversos y reimputaciones con cuatro ojos y los baja a Excel para cargarlos en Clarion (el usuario de la base es de sólo lectura). Concilia Mis Retenciones y padrones contra el mayor. El optimizador valúa los saldos a favor inmovilizados, el saldo de libre disponibilidad de IVA, la base de tasas y el CM05. Código en `impuestos/`; histórico con `python -m impuestos.historico <carpetas o zips>`. |
| **Cierre y reporting** | Cierre del mes, Control del presupuesto, Contabilidad, Caja y bancos, Sucursales y negocios, Indicadores de gestión, Operaciones | Lista de control del cierre con semáforo y reportes del mes contra el mes anterior, el año anterior y el presupuesto. Se exporta a Excel y como informe imprimible (`/reporting/informe?mes=AAAA-MM`). |

Arriba están los **filtros globales**: versión del presupuesto, entidad o consolidado, escenario de venta (central, P10 o P90) y mes. Todos los gráficos tienen un solo eje y explican su composición al pasar el mouse. Hay modo claro y modo oscuro.

### Explorador: de cualquier monto a la operación

Tocá una barra, un escalón o un punto de cualquier gráfico de Dirección, Presupuesto, Análisis o Cierre. Se abre en el mismo lugar una cascada con la composición, siempre con el monto y el % de la venta. Los niveles son:

1. grupo de centros de costo;
2. sucursal o área;
3. cuenta;
4. tabla de operaciones (asientos o facturas) con buscador y descarga CSV;
5. ficha de la operación, con el asiento completo, la compra o factura de origen y sus renglones.

Se puede ver lo real, el presupuesto (que muestra su fórmula) o la diferencia, y volver con las migas. Tesorería, Bancos y Granos tienen su propio detalle.

## Cómo se actualiza

- **«Actualizar»** (Presupuesto, Análisis y Cierre): trae lo real de la base del ERP. Es de sólo lectura y tarda 3 a 5 minutos. El mes se da por cerrado alrededor del día 21 del mes siguiente; los meses abiertos se muestran como provisorios.
- **Tesorería**: tiene su propio «Actualizar», la foto del día, que tarda alrededor de 1,5 minutos.
- **Bancos**: con credenciales de Interbanking lee cada 30 minutos en horario bancario. Sin credenciales, importa extractos o usa los que están en el ERP.
- **Granos**: los ajustes de A3 se bajan solos los días hábiles después de las 17:30, y también con su botón.

## Instalación, usuarios y versiones

Todo está en **`LEEME_INSTALACION.md`**: requisitos, `.env`, `instalar.sh`, usuarios y perfiles por gerencia, botón
«Actualizar todo», red interna, VPN y HTTPS, versiones nuevas (GitHub o zip) y respaldo.

- **Ingreso:** cada persona con su usuario y su clave (módulo `acceso/`). Los perfiles por gerencia dicen qué módulo ve y
  edita cada uno; el servidor rechaza lo que no corresponde. Administración en Configuración → Usuarios y accesos, o por
  consola con `admin.py`.
- **Estados financieros y Tablero Dirección** (módulo `estados/`): la página de estados (resultados, flujos, patrimonio,
  ROIC) con la réplica del tablero que Desab lleva a la Dirección, mes a mes desde 2010. Se recalcula con «Actualizar todo».
- **Comercial** (módulo `clientes/`): Clientes (cartera y Pareto por EVA, ficha, costos y precios, Nosis) y Cotizador con
  presupuesto numerado. El usuario con número de vendedor ve sólo su cartera; la gerencia comercial ve todas y da de alta
  a los vendedores desde el cotizador.
- **Consultoría JPR** (módulo `consultoria/`): entregables por etapa y tarea con su conclusión; cada carpeta se habilita
  por perfil (de fábrica, sólo Dirección). El contenido es la carpeta `entregables` del servidor (`scripts/armar_consultoria.ps1`).
- **«Actualizar todo»:** relee el ERP para estados, Tablero Dirección, presupuesto, análisis, cierre, tesorería y clientes
  (`python servidor.py --actualizar-todo` por consola; `DESAB_ACTUALIZAR_TODO_HORA` para que corra solo).
- **PC de JPR:** `iniciar.bat` arranca sin ingreso (`DESAB_SIN_LOGIN=1`) y con la VPN. Ese modo nunca se publica.
- **Publicar una versión:** `publicar_version.ps1 -Version X.Y.Z` (imagen en GitHub y zip en `dist/`).

## Qué falta validar antes de usarlo para decidir

1. **Proyección de tesorería.** Es la primera corrida real y da un saldo mínimo de −97 M USD, lo que no es razonable. Las causas son cinco:
   - los proveedores vencidos se suponen pagados al 100 % en 10 días;
   - deudores: 40,6 M en el detalle contra 111,7 M en el mayor;
   - certificados de granos: 290 M en el detalle contra 0 en el mayor;
   - cheques de terceros: 3,3 M contra 12,1 M;
   - préstamos: el detalle trae 3 vencimientos contra 18,4 M en el mayor.

   Además, la suma de saldos de `consultas.sql` toma toda la historia y duplicaría las aperturas desde 2017 (hallazgo del módulo Bancos). La posición del día sí es confiable. Se marca validada con `proyeccion_validada` en Parámetros.
2. **Bancos.** Faltan las credenciales de Interbanking. Hay que confirmar con Tesorería la tabla de códigos de banco del ERP contra los del BCRA, las cuentas de contrapartida de las reglas y el saldo de Supervielle (−3.202 M de pesos), que puede ser un préstamo o un descubierto mal imputado.
3. **Granos.** Con el área de Granos hay que confirmar tres cosas:
   - qué documentos cuentan como compra con precio (la posición del acopio está calibrada con la cosecha 24/25, con un desvío de 1 % a 4,5 %);
   - los tipos de operación 1, 2 y 3;
   - si el canje se pacta en kilos fijos o en USD.

   El tiempo real necesita el usuario Primary del agente.
4. **Presupuesto.** RR.HH. tiene que cargar la dotación real (la base no tiene legajos) y Legales tiene que validar las indemnizaciones (10 sueldos por persona).
5. **Organización y remuneraciones.** Mientras RRHH no cargue la liquidación (Remuneraciones → Importar), el sueldo de cada persona es una estimación: el costo real de su centro de costo en la contabilidad repartido por nivel, con tope. El total siempre cuadra con la contabilidad (septiembre 2026: 623,6 M de pesos) y lo no asignable queda a la vista. Validar con el liquidador el tope de aportes y la escala de Ganancias (Parámetros), revisar la imputación de cada persona a su centro de costo, y revisar las contribuciones de los depósitos (50 % a 70 % del sueldo, contra 26 % a 28 % del resto). La matriz de autorizaciones y los perfiles son una propuesta para que la apruebe el Directorio.
6. **Presupuesto por organigrama.** Las carteras se asignan a cada RTAC por el nombre del vendedor del ERP (hace falta un «Actualizar» para traer la venta por cliente y los nombres); los vendedores sin coincidencia quedan como «Cartera del vendedor ERP n» bajo el líder de la plaza hasta asignarlos (`POST /api/organizacion/ppto/asignar`). El grado de riesgo de cada cliente sale del modelo de mora de «El precio del plazo» (`presupuesto_org/datos/grados_clientes.json`, 1.058 clientes, campaña 2025/26): se recalibra al cierre de cada campaña. Los responsables de cada entidad son una propuesta (`presupuesto_org/reglas.py`).
7. **Contabilidad.** Desde julio de 2026 el balance tiene una diferencia de 15.111 USD: hay asientos que no balancean o cuentas fuera del plan. Hay que pedir el listado a Administración.

## Archivos

| Archivo o carpeta | Para qué |
|---|---|
| `acceso/`, `admin.py` | Ingreso con usuario y clave, perfiles, permisos por módulo, historial de accesos y administración por consola |
| `clientes/` | Clientes y Cotizador (antes app aparte): páginas, análisis de costos, carteras de vendedores, Nosis |
| `consultoria/`, `scripts/armar_consultoria.ps1` | Biblioteca de entregables por etapa y tarea, con visibilidad por perfil |
| `docker-compose.yml`, `Caddyfile` | Servidor; HTTPS interno opcional (perfil `https`) |
| `estados/` | Estados financieros y Tablero Dirección: página, foto completa del ERP (`rebuild.py`) y serie mensual (`direccion_hist.py`) |
| `instalar.sh`, `actualizar.sh`, `respaldo.sh`, `*.ps1` | Instalación, versiones y respaldo en el servidor; `publicar_version.ps1` en la PC de JPR |
| `servidor.py` | Arma la app: núcleo, rutas del presupuesto y módulos instalados (un módulo que falla no tumba la plataforma) |
| `nucleo.py` | Configuración, acceso, SQLite por módulo, historial común y serialización |
| `db.py` | Conexión READ ONLY con filtro de consultas |
| `extraer.py`, `base.py` | Foto de lo real y estados por entidad (concilian con el motor de la consultoría) |
| `motor.py`, `optimizar.py`, `control.py`, `ppto_servicio.py` | Presupuesto, optimizador y reglas, control contra lo real y servicio de versiones |
| `analisis/`, `direccion/`, `reporting/` | Módulos de análisis, Dirección y cierre |
| `drill/`, `static/drill.js` | Explorador: niveles, operaciones y ficha (sólo lectura) |
| `equilibrio/`, `static/vistas/equilibrio.js` | Equilibrio financiero: indicadores, metas y umbrales (`IND`), cálculo mensual y lectura de la base (`GET /api/equilibrio/tablero`) |
| `presupuesto_org/`, `static/vistas/ppto_org.js` | Presupuesto por organigrama: reglas (responsables, hallazgos, tareas, método), cálculo de partidas y estado de resultados (`calculo.py`), API (`/api/organizacion/ppto/...`), grados de riesgo por cliente (`datos/`) |
| `organizacion/` | Organigrama, escala y autorizaciones (`catalogo.py`: niveles, matriz, perfiles, puestos, procedimientos, gobierno, paquetes del presupuesto), remuneraciones y costo laboral (`remuneraciones.py`), semilla del organigrama y del costo contable (`datos/`) |
| `tesoreria/`, `bancos/`, `granos/` | Módulos operativos (cada uno con su LEEME) |
| `static/ui.js`, `static/app.css` | Librería común de pantalla y gráficos (cascada, barras, líneas con banda, dispersión, cintas, flujo y mapa) y sistema de diseño |
| `static/vistas/*.js` | Pantallas de cada módulo |
| `exportar.py`, `informe.py` | Excel del presupuesto e informe del entregable |

## 1.8.0 (08/11/2026)
- Menú reordenado por el objetivo del plan: Dirección y gobierno, Rentabilidad y valor, Liquidez y caja, Bancos, Clientes y comercial, Compras stock y proveedores, Granos y cobertura, Mercado y entorno, Presupuesto, Cierre contable y reporting, Impuestos, Organización, Configuración. Los títulos repetidos se renombraron y la «Proyección anterior (v3)» salió del menú (sigue abriendo por su dirección). La reubicación está en static/ui.js (REUBICAR); cada pantalla conserva su permiso.
- Módulo nuevo valor/: Plan y verificaciones (las verificaciones independientes de cada responsable, guardadas con usuario y hora), Palancas de valor con simulador de EVA, Historia del margen (precio, costo, volumen, mezcla), Precio y elasticidades, Cobranza real contra condición, Bonificaciones de proveedores (cuenta 4.1.06.01, lectura en vivo de Clarion), Proveedores y Stock y rotación. Análisis en valor/analisis; se recalculan con python -m valor.calcular.


## 1.9.0 · Ventas por campaña (módulo campanas/)
Cosecha contra cosecha por cultivo (fina, gruesa o completa), con corrimiento de la siembra y comparación a la fecha. Puentes de precio, cantidad, artículos nuevos y discontinuados, clientes nuevos, recuperados, perdidos (con motivo probable) y retenidos; plazas con mapa (OpenStreetMap), lluvia y humedad del suelo (Open-Meteo, fuente nueva «suelo»), granos recibidos y secado (tickets de Clarion), mercados, macro (se agregaron empleo privado, desocupación y remuneración de INDEC), Central de Deudores del BCRA y agente de ventas (Claude, clave ANTHROPIC_API_KEY).

## 2.0.0 · Entrega definitiva (05/12/2026)
QA de release: todas las rutas del Tablero recorridas sin errores; auditoría de consistencia 53/53; pruebas de Fase 9 6/6;
bancos 30/30. Cambios: rutas externas configurables en `rutas_datos.py` (no más `C:\Users\...`); supuestos de palancas en
`plan_valor/supuestos_palancas.py`; `DESAB_SIN_LOGIN` ignorado fuera de 127.0.0.1 y en Docker (y rechaza pedidos por proxy);
Unidades de negocio en el mes presentable; días de cobro oficiales comparables en `/api/pentagono/cifras` (`ej_cerrado.d_cobro`);
tasa de descubierto de la posición oficial con la BCRA del día; flujo de bancos guardado (respuesta inmediata);
pantalla «Equilibrio contra obligaciones». Detalle en el informe de QA de la entrega. Guía para continuar: `CLAUDE.md`.
