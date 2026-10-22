# DESAB · Gestión integral

Una sola plataforma para gestionar DESAB: la Dirección, el presupuesto, el análisis por entidad, la tesorería, los bancos, los granos y la cobertura, y el cierre y reporting mensual. Tiene un servidor, un acceso, un diseño y una sola foto de lo real.

Reemplaza a tres herramientas sueltas, que quedan retiradas:

| Herramienta anterior | Dónde quedó |
|---|---|
| Presupuesto (`DESAB_presupuesto_app`) | Módulos Presupuesto y Análisis |
| Flujo de fondos (`DESAB_cashflow_app`, puerto 8780) | Módulo Tesorería |
| Estados y tesorería (`desab-estados`) | Cierre y reporting, y Tesorería |

La app de Clientes y cotizador sigue aparte, porque la usan los vendedores con su propio acceso.

Preparado por JPR Consulting · Juan Pablo Rossi.

## Módulos

| Grupo | Pantallas | Qué resuelve |
|---|---|---|
| **Dirección** | Resumen para la Dirección | Una pantalla con el titular del mes, seis números con semáforo, lo mejor, lo peor y el riesgo, las decisiones pendientes y cinco gráficos con «cómo leerlo». |
| **Presupuesto** | Resumen, Estados, Por entidad, Reglas de decisión, Riesgo, Supuestos, Versiones | Presupuesto integral mes a mes por entidad: resultados, situación patrimonial y flujo. Está optimizado por EVA dentro del apetito de riesgo, con topes de estructura, dotación, piso de precio y Monte Carlo. |
| **Análisis** | Análisis por entidad | Consolidado o cualquier plaza, negocio o área: cascada hasta el EVA, a dónde va cada dólar (flujo), tres años de historia, cintas de ranking, composición del gasto, rubros, deudores y comparación entre entidades. |
| **Tesorería** | Posición del día, Proyección, Sucursales, Conciliación, Planificación, Proyectado vs real | Posición por capas al saldo del mayor y proyección diaria a 6 meses, con la grilla plegable y la edición de partidas. **La proyección está en revisión** (ver más abajo). |
| **Bancos** | Posición bancaria, Movimientos, Conciliación, Conexión y configuración | Saldos y movimientos por Interbanking (API), por extractos o por los extractos que Tesorería ya importa al ERP. Conciliación contra los libros con puente, sugerencias y asientos propuestos. |
| **Granos y cobertura** | Mercado, Posiciones, Coberturas, Canje y cosecha | Ajustes de A3 Mercados (futuros, opciones y dólar futuro), posiciones del ERP valuadas a mercado, exposición, registro de coberturas, propuesta de cobertura y quintales de canje. |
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

## Instalación en el servidor de DESAB

```bash
cp env.example .env && nano .env          # base (usuario SÓLO SELECT), clave de la app y credenciales de integraciones
docker compose up -d --build              # http://servidor:8790
docker exec desab-gestion python servidor.py --actualizar   # primera foto de lo real
docker exec desab-gestion python servidor.py --preparar     # presupuesto base y optimizado del ejercicio en curso
```

Todo lo editado se guarda en `./trabajo`, que hay que incluir en el backup: versiones, ajustes de tesorería, mapeo y conciliaciones bancarias, coberturas, histórico de A3 y foto de lo real.

En la PC de JPR se arranca con `iniciar.bat`. Para «Actualizar» hace falta la VPN.

## Variables de entorno

| Variable | Para qué |
|---|---|
| `DESAB_DB_HOST`, `DESAB_DB_PORT`, `DESAB_DB_NAME`, `DESAB_DB_USER`, `DESAB_DB_PASSWORD` | Réplica MySQL `gestion`, sólo lectura |
| `DESAB_APP_CLAVE`, `DESAB_APP_CLAVE_LECTURA` | Acceso: cada persona entra con su nombre y la clave; la de lectura sirve sólo para consultar |
| `DESAB_DIR_TRABAJO` | Carpeta de datos (en Docker, `/trabajo`) |
| `IB_CLIENT_ID`, `IB_CLIENT_SECRET`, `IB_CUSTOMER_ID`, `IB_SERVICE_URL` | Interbanking, plan «Información Financiera» (ver `bancos/LEEME.md`) |
| `PRIMARY_USER`, `PRIMARY_PASSWORD`, `PRIMARY_ACCOUNT`, `PRIMARY_ENTORNO` | Tiempo real de A3 por la API Primary, con el usuario que da el agente ALyC (ver `granos/LEEME.md`) |
| `DESAB_ACTUALIZAR_HORA` | Foto automática de tesorería, por ejemplo `07:30` |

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
5. **Contabilidad.** Desde julio de 2026 el balance tiene una diferencia de 15.111 USD: hay asientos que no balancean o cuentas fuera del plan. Hay que pedir el listado a Administración.

## Archivos

| Archivo o carpeta | Para qué |
|---|---|
| `servidor.py` | Arma la app: núcleo, rutas del presupuesto y módulos instalados (un módulo que falla no tumba la plataforma) |
| `nucleo.py` | Configuración, acceso, SQLite por módulo, historial común y serialización |
| `db.py` | Conexión READ ONLY con filtro de consultas |
| `extraer.py`, `base.py` | Foto de lo real y estados por entidad (concilian con el motor de la consultoría) |
| `motor.py`, `optimizar.py`, `control.py`, `ppto_servicio.py` | Presupuesto, optimizador y reglas, control contra lo real y servicio de versiones |
| `analisis/`, `direccion/`, `reporting/` | Módulos de análisis, Dirección y cierre |
| `drill/`, `static/drill.js` | Explorador: niveles, operaciones y ficha (sólo lectura) |
| `tesoreria/`, `bancos/`, `granos/` | Módulos operativos (cada uno con su LEEME) |
| `static/ui.js`, `static/app.css` | Librería común de pantalla y gráficos (cascada, barras, líneas con banda, dispersión, cintas, flujo y mapa) y sistema de diseño |
| `static/vistas/*.js` | Pantallas de cada módulo |
| `exportar.py`, `informe.py` | Excel del presupuesto e informe del entregable |
