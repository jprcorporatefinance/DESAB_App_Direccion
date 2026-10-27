# Módulo Bancos — posición bancaria (Interbanking) y conciliación contra libros

Pantallas (grupo **Bancos** del menú): **Posición bancaria**, **Movimientos**, **Conciliación** y **Conexión y configuración**.
Rutas bajo `/api/bancos/...`. Datos propios en `DESAB_DIR_TRABAJO/bancos.sqlite`. La base del ERP se lee sólo en modo READ ONLY.

## Los tres modos (se muestran siempre en pantalla)

| Modo | Cuándo | De dónde salen los movimientos del banco |
|---|---|---|
| **API** | Están las cuatro credenciales de Interbanking | API de Interbanking: saldos, proyectado 24/48 h y movimientos (del día, anteriores y diferidos), con actualización programada y botón «Actualizar ahora». |
| **archivo** | Sin credenciales, con extractos importados | Archivos exportados de Interbanking o del home banking (CSV, TXT, XLSX, XLS, JSON de la API) y/o los extractos que Tesorería ya carga en el ERP (`ban_movexcel`). |
| **demo** | Sin credenciales ni extractos | Extractos sintéticos armados a partir de los libros reales de los últimos 75 días. Todo marcado DEMO; nunca se mezcla con datos reales. |

En **Conexión y configuración › Frecuencia y parámetros › Fijar modo** se puede forzar `demo` o `archivo` (por ejemplo, para capacitar).

## Cómo pedir las credenciales a Interbanking (pasar a modo API)

1. **Contratar el plan «Información Financiera»** de la API de Interbanking para el abonado de DESAB (lo gestiona el administrador
   de Interbanking de la empresa con su ejecutivo de Interbanking). Sin ese plan la API responde **403**.
2. Entrar al **portal de desarrolladores** (`https://developers.interbanking.com.ar`) con el usuario administrador, crear una
   **aplicación** y suscribirla al plan «Información Financiera».
3. Al crear la aplicación, registrar una **Redirect URL** con `https://` (por ejemplo `https://desab.com.ar/interbanking`).
   No hace falta que exista: se usa como header `service` al pedir el token y tiene que ser **idéntica**, con `https://`
   (si no, el token falla con `invalid_grant`).
4. Copiar el **Client ID** (API key) y el **Client Secret** de la aplicación.
5. El **customer-id** es el **código de abonado** de Interbanking web (formato tipo `E12345A`). Se ve en Interbanking web, en
   **Administración › Bancos y cuentas** (o en los datos del abonado).
6. Verificar en Interbanking web que las cuentas a consultar estén **habilitadas para Información Financiera** en cada banco.

## Cómo configurarlas

**Desde la pantalla (lo más simple):** **Bancos › Conexión y configuración › Cargar o cambiar las credenciales de Interbanking**.
Se completan los cuatro campos y «Guardar y probar» las guarda y pide un token y los saldos. Sólo un usuario con permiso de
administración (`usuarios` = C) puede hacerlo: la ruta `POST /api/bancos/credenciales` se controla como «usuarios».
Cada credencial queda en un archivo propio dentro de la carpeta de secretos (`DESAB_SECRETOS`; por defecto
`~/.desab/secretos`, y `/secretos` en Docker con el volumen `./secretos`). Esa carpeta está fuera de la base y de
`DESAB_DIR_TRABAJO`, así que no viaja en los respaldos de datos. La pantalla nunca vuelve a mostrar los valores, el historial
registra sólo qué credencial se guardó o borró, y un campo vacío deja la credencial como estaba. Al completar las cuatro, el modo
pasa a API y arranca la actualización programada sin reiniciar.

La API usa *client credentials* (Client ID + Client Secret + Redirect URL + código de abonado). **No** usa el usuario ni la clave
de una persona en Interbanking web: con esos datos el administrador sólo entra al portal para crear la aplicación.

**Por variables de entorno** (mandan sobre la pantalla; la pantalla no las puede pisar). Variables de entorno (o, para Docker/secretos, la misma variable con sufijo `_FILE` apuntando a un archivo con el valor):

```
IB_CLIENT_ID=...          # Client ID / API key de la aplicación
IB_CLIENT_SECRET=...      # Client Secret
IB_CUSTOMER_ID=E12345A    # código de abonado
IB_SERVICE_URL=https://...# Redirect URL registrada, idéntica y con https://
# opcionales (por defecto, producción):
IB_TOKEN_URL=https://auth.interbanking.com.ar/cas/oidc/accessToken
IB_API_BASE_URL=https://api-gw.interbanking.com.ar/api/prod/v1
```

Las credenciales se leen con `N.secreto(...)`: **nunca** se guardan en SQLite, no se loguean ni se muestran (la pantalla sólo dice
«presente / falta»). El token dura 7200 s: vive sólo en memoria y se renueva un minuto antes de vencer.

Al reiniciar la plataforma con las cuatro variables:
* el modo pasa a **API** solo;
* arranca el hilo de **actualización programada** (por defecto cada 30 minutos, de 8 a 19 h, días hábiles; se cambia en pantalla);
* **Probar conexión** pide un token y los saldos y muestra cuántas cuentas ve;
* la primera lectura baja 60 días de movimientos por cuenta (parámetro «Historia inicial»), en tramos de 60 días y todas las páginas.

Después: **Conexión y configuración › Cuentas bancarias y cuenta contable** → «Proponer mapeo automáticamente» y confirmar (o
elegir) la cuenta contable de cada cuenta que devolvió Interbanking (el número de cuenta de Interbanking puede venir con ceros
y dígitos verificadores distintos a los del ERP).

### Trampas de la API (verificadas en el servidor simulado de las pruebas)

* El token se pide con `POST` y los parámetros OAuth **en la query string** (no en el cuerpo).
* Header `service` = Redirect URL exacta con `https://`.
* En cada llamada: `Authorization: Bearer …`, header **`client_id`** (si falta: 401 «Client id missing») y **`customer-id` como
  parámetro de la query** (si falta: 400).
* Movimientos: base **sin** `/v1` + `/v1/accounts/{cuenta}/movements/{dia|anteriores|diferidos}` (si no: `/v1/v1` → 404); banco,
  tipo de cuenta y moneda como query (`bank-number`, `account-type`, `currency`); paginación `limit` (máx. 1000) y `page`.
* Rango máximo 64 días: se parte en tramos de 60.
* Los parámetros de fecha son `date-since` / `date-until` (repo de referencia). Si Interbanking los cambia, se ajustan en
  **Frecuencia y parámetros** sin tocar código.

## Importar extractos (modo archivo)

**Conexión y configuración › Importar extractos**: elegir la cuenta y el archivo. Detecta codificación, separador, fila de
encabezados y formato (Interbanking, Galicia Office Banking, Nación, Provincia, genérico), importes argentinos (`1.234,56`, con
signo, entre paréntesis o en columnas de débito y crédito) y, si está, el **saldo** de cada día. El mapeo de columnas se puede
corregir y guardar como formato propio. Cada línea queda con un **id único estable**: reimportar el mismo extracto (o uno que se
superpone) no duplica; dos líneas idénticas del mismo día dentro de un archivo cuentan como dos.

Ejemplos en `bancos/ejemplos/` (se regeneran con las pruebas): `extracto_galicia_ejemplo.csv`, `interbanking_movimientos_ejemplo.xlsx`.

**Extractos ya cargados en el ERP**: Tesorería importa los extractos al ERP (tabla `ban_movexcel`, desde 2024). «Traer del ERP»
los copia al módulo como fuente «extracto ERP» y permite conciliar real contra real sin esperar a Interbanking. Esas líneas no
traen saldo: el saldo según banco se toma del extracto informado a mano en la pantalla de conciliación o, si no hay, se **supone**
igual al de libros al comienzo de la ventana (la pantalla lo avisa).

## Conciliación

Por cuenta y mes. Ventana: los últimos `meses_arrastre` meses (3) hasta fin de mes, para traer partidas pendientes viejas.

1. **Libros**: renglones de la cuenta contable del banco (`asientos_items`, pesos en Debe/Haber, dólares en ImporteM2DB/CR),
   asientos `IdStatus IN (2,4)`, sin el cierre (`Tipo='0'`) ni la apertura del 1/7. Las **boletas de depósito** se desglosan en
   sus cheques usando el libro banco del ERP (`ban_ctas_mov.IdTransaccion_orig`), porque el banco acredita cheque por cheque.
2. **Saldo según libros** = apertura del ejercicio + movimientos hasta la fecha (sumar toda la historia sin el cierre duplica las
   aperturas: no hacerlo).
3. **Motor**: compensaciones dentro de libros (asiento de conciliación y su reverso, cheque depositado y rechazado) y dentro del
   banco (débito y su anulación); 1-1 por importe (tolerancia), fechas (ventana; más larga para cheques), n.º de comprobante o
   cheque, CUIT y concepto; N-1 (varias líneas del banco del mismo día y concepto contra un renglón), 1-N (un asiento con varios
   renglones), N-M por día y categoría, y sumas exactas de 2 o 3 líneas. Todo queda como **sugerencia con puntaje y motivo**.
4. **Reglas automáticas** (editables): comisiones, ley 25.413, IIBB (SIRCREB), IVA, sellos e intereses → **asiento propuesto**
   (debe/haber). La plataforma **no escribe en el ERP**: se aceptan (quedan marcados) y se descargan en CSV para cargarlos.
5. **Emparejamiento manual** 1-1, 1-N y N-1 (con diferencia sólo con motivo, que queda en el historial). Deshacer disponible.
6. **Puente** (cascada): saldo según banco → partidas sólo en banco (por categoría) → partidas sólo en libros (cheques no
   debitados, depósitos en tránsito, asientos manuales, otros) → diferencias aceptadas → **sin explicar** → saldo según libros.
7. **Cerrar el mes**: sólo si el mes terminó, no quedan sugerencias y lo sin explicar es chico. Guarda la foto (resumen, puente y
   pendientes). Se puede reabrir.

## Para otros módulos

`bancos.resumen() -> dict`: modo activo, última lectura, saldo total por moneda (ARS/USD), por banco, proyectado 24/48 h,
diferencias de conciliación abiertas (cantidad, neto por moneda, sin explicar, la más antigua) y última conciliación cerrada por
cuenta. También en `GET /api/bancos/resumen`.

## Pruebas

Desde la carpeta de la plataforma (las pruebas usan una carpeta de trabajo temporal, no tocan `datos/`):

```
python -m unittest bancos.pruebas.test_interbanking bancos.pruebas.test_importar_conciliar -v   # sin base ni red
python -m unittest bancos.pruebas.test_rutas -v        # todas las rutas con TestClient, contra el ERP (READ ONLY)
```

`bancos/pruebas/mock_interbanking.py` es un Interbanking falso que reproduce respuestas y errores (token, 401, 400, 403, 404,
rango > 64 días, paginación).

## Pendientes conocidos

* Confirmar con Tesorería los **códigos BCRA** propuestos para cada banco del ERP (`erp.BCRA_POR_IDBANCO`) y las cuentas
  contables de contrapartida de las reglas (tomadas de `ban_tipos_mov`).
* Verificar con la primera respuesta real de Interbanking el formato de `account_number` y la paginación de movimientos.
* Supervielle 475342-001 (1.1.01.02.001.015) tiene saldo acreedor de unos −3.200 M$ en libros: confirmar si es un préstamo o un
  descubierto mal imputado.
