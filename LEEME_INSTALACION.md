# DESAB · Gestión integral — instalación, usuarios y versiones

Guía para Sistemas de Desab. Preparada por JPR Consulting · Juan Pablo Rossi. Versión 1.6.0 (01/11/2026).

La plataforma reúne en una sola dirección web:

- la Dirección y los estados financieros con el Tablero Dirección (mes a mes desde 2010);
- **Comercial**: Clientes (cartera y Pareto por EVA, ficha integral, costos y precios, Nosis) y el **Cotizador**;
- el presupuesto, el análisis por entidad, la tesorería, los bancos, los granos y el cierre mensual;
- **Consultoría JPR**: todos los entregables del proyecto, por etapa y por tarea, con la conclusión de cada una;
- **Organización**: organigrama (también dibujado como esquema, con costo laboral por rama), manual de puestos, escala de
  autorizaciones, remuneraciones (confidencial) y presupuesto por responsable;
- **Mercado y entorno** (fuentes públicas: BCRA, INDEC, A3, Banco Mundial, clima, MAGyP) y **Comercial** (vendedores,
  clientes ganados y perdidos por zona);
- la **presentación a la Dirección** en vivo (`/static/presentacion/directorio.html`) y la **Guía de conceptos** en PDF
  (`/static/presentacion/docs/Guia_conceptos_Direccion_DESAB.pdf`).

Se entra **desde la red de Desab o conectado a la VPN**, o con un **link web con HTTPS** (punto 8) para quien no tiene VPN.
En los dos casos cada persona entra con su usuario y su clave. Lee el ERP en modo de sólo lectura: no puede modificar nada
del sistema de gestión.

Qué hace cada módulo y a quién conviene darlo: `GUIA_DE_ACCESOS.md` (para la Dirección), con la planilla de personas.

## 0. El camino completo en 10 pasos (link web con HTTPS)

Es el camino recomendado para que los interesados entren con un link desde cualquier navegador. Cada paso remite al punto
de esta guía que lo explica.

| # | Quién | Qué | Dónde |
|---|---|---|---|
| 1 | Sistemas / AWS | Crear la instancia Ubuntu 24.04 (t3.large, 40 GB) en la misma VPC que el ERP, con Elastic IP | 8.1 |
| 2 | Sistemas / AWS | Grupos de seguridad: 80 y 443 abiertos; 22 sólo desde la VPN; 3306 del MySQL abierto a la instancia nueva | 8.1 |
| 3 | Sistemas | Usuario de MySQL de sólo lectura (`scripts/crear_usuario_mysql.sql`) | 1 |
| 4 | Sistemas / dominio | Registro DNS tipo A (por ejemplo `gestion.desab.com.ar` o `desab.jprconsulting.io`) → Elastic IP | 8.2 |
| 5 | Sistemas | Instalar Docker: `curl -fsSL https://get.docker.com \| sh` | 8.1 |
| 6 | Sistemas | Copiar y descomprimir `desab-gestion-1.6.0.zip` en `/opt/desab` y el zip de la consultoría en `entregables` | 2 |
| 7 | Sistemas | `./instalar.sh` (crea `.env`), completar `.env` con la base, el administrador y el bloque del link público | 2 y 8.3 |
| 8 | Sistemas | `./instalar.sh` otra vez: arranca, saca el certificado HTTPS y hace la primera lectura del ERP (10 a 20 min) | 2 |
| 9 | Sistemas | Probar: `curl -I https://<dominio>/entrar` da 200 y `/api/plataforma` da 401 | 8.4 |
| 10 | Dirección + Sistemas | Entra el administrador, cambia su clave y se cargan todos los usuarios con la planilla de accesos | 4.1 |

Después: respaldo diario (punto 10) y actualización de versiones (punto 9).

## 1. Qué hace falta

| Recurso | Mínimo |
|---|---|
| Servidor | Linux (Ubuntu 22.04 o 24.04, recomendado) o Windows Server con Docker. 2 núcleos, 6 GB de memoria, 30 GB de disco. El ERP de Desab corre en AWS: lo natural es una instancia nueva en la misma VPC (punto 8) |
| Docker | Docker Engine 24 o más nuevo con el plugin `docker compose` |
| Red | El servidor llega al MySQL del ERP (`mysql.desab.noc:3306`). Las PC de la oficina y la VPN llegan al servidor por el puerto 80 (o 443 con HTTPS). Salida a internet por 443: para bajar versiones e imágenes (`get.docker.com`, `ghcr.io`, Docker Hub, PyPI) y para las fuentes públicas del módulo Mercado (`api.bcra.gob.ar`, `www.bcra.gob.ar`, `apis.datos.gob.ar`, `api.argentinadatos.com`, `apicem.matbarofex.com.ar`, `www.worldbank.org`, `api.open-meteo.com`, `archive-api.open-meteo.com`, `datos.magyp.gob.ar`, `wms.ign.gob.ar`). Opcionales: `api.anthropic.com` (IA), Interbanking y Primary/A3 cuando estén las credenciales |
| Base | Un usuario de MySQL con permiso **sólo SELECT** (`scripts/crear_usuario_mysql.sql`) |
| DNS | Un nombre interno fijo apuntando a la IP del servidor, por ejemplo `gestion.desab.local` (lo da de alta Sistemas en el DNS de la red o en el router) |

## 2. Instalar (una sola vez, 30 minutos)

```bash
# en el servidor, por ejemplo en /opt/desab
unzip desab-gestion-1.6.0.zip && mv desab-gestion /opt/desab && cd /opt/desab
./instalar.sh            # la primera vez crea .env y lo abre para completar
./instalar.sh            # con .env completo: arranca y hace la primera lectura del ERP (10 a 20 minutos)
unzip -o desab-consultoria-AAAAMMDD.zip -d entregables     # los entregables de la consultoría (zip aparte)
```

En Windows: clic derecho sobre `instalar.ps1` → Ejecutar con PowerShell (dos veces, igual que arriba); el zip de la
consultoría se descomprime dentro de la carpeta `entregables`.

### Qué completar en `.env`

| Variable | Qué poner |
|---|---|
| `DESAB_DB_HOST`, `DESAB_DB_PORT`, `DESAB_DB_NAME` | El MySQL del ERP (por defecto `mysql.desab.noc`, `3306`, `gestion`) |
| `DESAB_DB_USER`, `DESAB_DB_PASSWORD` | El usuario de sólo lectura y su clave |
| `DESAB_ADMIN_USUARIO`, `DESAB_ADMIN_NOMBRE`, `DESAB_ADMIN_CLAVE` | El primer administrador (Andrés). La clave es provisoria: al entrar la cambia |
| `DESAB_ACTUALIZAR_TODO_HORA` | Hora de la lectura automática del ERP, de lunes a viernes (por ejemplo `06:30`). Vacío: sólo con el botón |
| `DESAB_PUERTO`, `DESAB_ESCUCHA` | `80` y `0.0.0.0`: se entra con `http://gestion.desab.local` sin escribir puerto |
| `DESAB_REDES_PERMITIDAS` | La red de la oficina y el rango de la VPN, por ejemplo `192.168.0.0/16,10.8.0.0/24`. Cualquier otra dirección recibe «sólo desde la red de Desab o la VPN». Vacío: sin control (queda el firewall). En Windows con Docker Desktop, dejarlo vacío |
| `DESAB_DOMINIO`, `DESAB_HTTPS` | El nombre interno y, si se quiere HTTPS, `DESAB_HTTPS=1` (punto 7) |
| `ANTHROPIC_API_KEY` | Opcional: lee con IA el PDF de Nosis y la foto de un presupuesto. Sin clave, Nosis se lee igual del PDF digital |
| `DESAB_IMAGEN`, `DESAB_VERSION` | Los da JPR Consulting si las versiones se bajan de GitHub (punto 8). Vacío: se arma con el código de la carpeta |
| `IB_*`, `PRIMARY_*` | Interbanking y A3 Mercados, cuando estén las credenciales |

El `.env` tiene claves: queda sólo en el servidor, con permisos `chmod 600 .env`.

## 3. Entrar

Desde cualquier PC de la oficina, o desde afuera **con la VPN conectada**: `http://gestion.desab.local` (o
`http://<ip-del-servidor>` mientras no esté el nombre en el DNS). El enlace no cambia nunca: el servidor queda prendido y
el contenedor arranca solo si se reinicia.

Cada persona entra con su usuario y su clave. La primera vez el sistema le pide cambiar la clave provisoria (10
caracteres o más, con mayúsculas, minúsculas y números). La sesión dura 12 horas sin actividad. En el celular funciona
igual, con la VPN del teléfono.

| Dirección | Qué es |
|---|---|
| `/` | La plataforma completa: cada uno ve en el menú sólo lo que su perfil permite |
| `/cotizador/` | El cotizador directo (cómodo para que el vendedor lo guarde como acceso en el celular) |
| `/clientes/` | Cartera, ficha, costos y Nosis directo |

## 4. Usuarios y niveles de acceso

Se administran en **Configuración → Usuarios y accesos** (la Dirección y Sistemas).

**Alta:** «Nuevo usuario» → usuario (por ejemplo `marcos.perez`), nombre, correo, perfil y, si corresponde, fecha hasta
la que tiene acceso. Al crear, la pantalla muestra una clave provisoria una sola vez: pasala por un canal privado.

**Perfiles** (pestaña «Perfiles por gerencia»): dicen, módulo por módulo, si la persona ve y edita (C), sólo ve (L) o no
ve (–). Vienen cargados según la matriz de accesos propuesta; la Dirección los aprueba y los cambia desde la misma pantalla.

| Perfil | Ve y edita | Sólo ve |
|---|---|---|
| DIR Dirección | Todo, incluidos usuarios y la Consultoría | — |
| AYF Administración y Finanzas | Estados, presupuesto, análisis, tesorería, bancos, cierre, explorador, actualizar | Dirección, granos, clientes, cotizador |
| CON Contable / Impuestos | Estados, cierre, explorador, actualizar | Dirección, presupuesto, análisis, tesorería, bancos |
| CYC Créditos y Cobranzas | Clientes (ficha, Nosis) | Tesorería, granos, cotizador |
| GRA Granos | Granos | Tesorería |
| COM Gerencia comercial | Clientes y cotizador (todas las carteras; da de alta a los vendedores) | — |
| VEN Vendedor | Cotizador **con su cartera solamente** | — |
| SIS Sistemas | Usuarios, actualizar | — |
| AUD Auditor externo | — | Dirección, estados, presupuesto, análisis, cierre, explorador |

### 4.1 Cargar a todos los usuarios por niveles y autorizaciones (paso a paso)

La plataforma ya trae cargadas las 119 personas del organigrama con su puesto, su nivel jerárquico (N1 Directorio a N6
operativo) y el perfil que corresponde a su puesto. La carga se hace en cuatro pasos:

1. **La Dirección decide quién entra.** JPR entrega `accesos_desab.xlsx` (hoja «Personas»: nombre, puesto, área, a quién
   reporta, perfil sugerido y usuario sugerido). Para cada persona se completa:
   - **¿Accede?**: Sí o No.
   - **Perfil final**: sólo si cambia el sugerido (lista desplegable con los 16 perfiles del punto 4).
   - **Excepciones**: secciones puntuales distintas del perfil, separadas por `;`, por ejemplo
     `Tesorería: L; Explorador: –` (C = ve y edita, L = sólo ve, – = no ve). Los nombres de las secciones están en la
     hoja «Perfiles».
   - **Acceso hasta**: fecha de vencimiento (recomendado para la prueba y para externos), `31/12/2026` o fecha de Excel.
   - **Observaciones**: para vendedores, `vendedor 89` (su número del ERP: sin él no se crea).
2. **Sistemas prueba la planilla sin cambiar nada:**
   ```bash
   cp accesos_desab.xlsx /opt/desab/trabajo/ && sudo chown 1001:1001 /opt/desab/trabajo/accesos_desab.xlsx
   docker compose exec desab-gestion python admin.py importar /trabajo/accesos_desab.xlsx
   ```
   Muestra fila por fila qué usuario crearía, con qué perfil, excepciones y vencimiento, y los errores (perfil
   inexistente, vendedor sin número, sección mal escrita). Se corrige la planilla y se repite hasta que no haya errores.
3. **Sistemas aplica:**
   ```bash
   docker compose exec desab-gestion python admin.py importar /trabajo/accesos_desab.xlsx --aplicar
   ```
   Crea los usuarios (o actualiza los que ya existían, sin tocar su clave), los vincula con su persona del organigrama
   («Mi puesto», presupuesto por responsable) y deja las claves provisorias en
   `/opt/desab/trabajo/claves_provisorias_AAAAMMDD_HHMM.csv`. Ese archivo se reparte **por un canal privado** (cada
   persona la suya) y **se borra**. Cada uno cambia la clave al primer ingreso.
4. **Se revisa en la pantalla:** Configuración → Usuarios y accesos (lista, perfil, «ajustado» si tiene excepciones,
   vencimiento) y el historial de accesos.

Otras formas de dar de alta: desde **Organización → Organigrama** se marcan varias personas y «Crear usuarios» (toma el
perfil de su puesto y muestra cada clave una sola vez); de a uno, en Configuración → Usuarios y accesos; los vendedores,
desde Cotizador → Accesos.

**Niveles y autorizaciones.** Además de qué pantallas ve cada uno (el perfil), la plataforma tiene la **escala de
autorizaciones** por nivel jerárquico (hasta qué monto aprueba cada nivel: descuentos, crédito, compras, pagos, altas de
personal): está en **Organización → Autorizaciones y accesos**, la editan RRHH y la Dirección, y cada cambio queda
registrado. En **Organización** cada persona ve según su nivel: el director toda su dirección, el gerente su gerencia, el
operativo sólo su puesto. **Remuneraciones** (sueldos, costo laboral y monotributistas) es confidencial: sólo Dirección
y RRHH, o un jefe con «sólo ve» para su equipo.

**A una persona puntual** se le puede dar o sacar un módulo sin cambiar su perfil: en «Editar», cada módulo tiene «Como
el perfil», «Ve y edita», «Sólo ve» o «No ve». Queda marcado como «ajustado».

### Vendedores

Un vendedor es un usuario con perfil **VEN** y su **número de vendedor del sistema** cargado. Con ese número, el
servidor le muestra sólo sus clientes, sus presupuestos y los análisis que necesita para cotizar; no puede ver la cartera
de otro ni abrir la ficha completa, Nosis o la consulta libre. Dos formas de darlo de alta:

- **Configuración → Usuarios y accesos → Nuevo usuario**, perfil «Vendedor», N.º de vendedor (por ejemplo `89`).
- Desde el **Cotizador → Accesos** (la gerencia comercial): elige el vendedor de la lista y «Generar acceso». Crea el
  usuario `v89` con perfil VEN y muestra la clave provisoria. «Revocar» lo da de baja.

Las claves que se generaban en la app anterior de Clientes (puerto 8770) ya no sirven: cada vendedor recibe su usuario nuevo.

### Consultoría JPR

El módulo se abre por perfil (de fábrica, sólo Dirección). Adentro, cada carpeta (Para el Directorio, Gobierno,
Etapa 1 a 4, Transversales, Expedientes, Simuladores, Capacitación, Biblioteca, Accesos) tiene la lista de perfiles que
la ven: la Dirección la cambia al pie de cada carpeta («Quién ve esta carpeta»). Para que, por ejemplo, el auditor vea
sólo la Etapa 4: se le da el módulo «Consultoría JPR» en «Sólo ve» y se marca AUD en esa carpeta.

**Baja:** «Dar de baja» corta el acceso en el momento y cierra sus sesiones. **Olvido de clave:** «Blanquear clave» da
una provisoria nueva. **Historial de accesos:** ingresos, intentos rechazados, altas, bajas, cambios, presupuestos
emitidos y cada modificación hecha en la plataforma, con usuario y fecha.

Lo que no tiene permiso no aparece en el menú y el servidor lo rechaza aunque se escriba la dirección a mano.

Si nadie puede entrar (por ejemplo, se perdió la clave del único administrador):

```bash
docker compose exec desab-gestion python admin.py clave andres          # muestra una clave provisoria nueva
docker compose exec desab-gestion python admin.py crear sistemas --perfil SIS --nombre "Sistemas"
docker compose exec desab-gestion python admin.py crear v89 --perfil VEN --vendedor 89 --nombre "Juan Pérez"
docker compose exec desab-gestion python admin.py listar
docker compose exec desab-gestion python admin.py importar /trabajo/accesos_desab.xlsx --aplicar   # alta en tanda (4.1)
```

**Usuario del consultor (JPR Consulting).** El perfil DIR da todos los módulos, incluida «Consultoría JPR»:

```bash
docker compose exec desab-gestion python admin.py crear jpr --perfil DIR --nombre "Juan Pablo Rossi"   # muestra la clave provisoria
```

La provisoria se cambia en el primer ingreso. Para cortar el acceso al terminar la consultoría: `admin.py baja jpr`
(o «Dar de baja» en Usuarios y accesos), o darle una fecha de vencimiento con `--vence AAAA-MM-DD`.

## 5. Actualizar los datos desde el ERP

- **Botón «Actualizar todo»** (arriba a la derecha, para quien tiene el permiso): relee el ERP y recalcula, en este
  orden, estados financieros y Tablero Dirección; presupuesto con análisis y cierre; tesorería; y clientes, costos y
  cotizador (cartera, maestro de costos, financiación de proveedores). Tarda 5 a 20 minutos y avisa al terminar. Los
  demás siguen usando la plataforma mientras tanto.
- **Automático:** con `DESAB_ACTUALIZAR_TODO_HORA=06:30` corre solo de lunes a viernes.
- **En Clientes y en el Cotizador** los análisis se guardan 6 horas; cada pantalla tiene su botón para releer en el momento.
- **Por consola:** `docker compose exec desab-gestion python servidor.py --actualizar-todo`
- **Qué recalcula además** (desde la 1.9): la cadena del Tablero de la Dirección (`pentagono/cadena.py`: serie del
  Pentágono, unidades, plan de valor, causas del ROIC, EVA positivo, valor y solvencia, presupuesto óptimo EJ27 y la página
  «Cómo DESAB agrega valor»), los capítulos vencidos del Manual de la Dirección y el plan de equilibrio. Las cifras
  oficiales quedan en `/api/pentagono/cifras`; `python scripts/auditoria_consistencia.py --base <url>` compara cada
  pantalla contra ellas.
- **Motor de proyección:** el servicio `motor-noche` (docker-compose) extrae, re-entrena, re-proyecta y corre las pruebas
  de la Fase 9 todos los días a `MOTOR_HORA` (02:00). El Tablero lee los resultados sin reiniciar.
- **Series de desab_bi (`./bi` → `/bi`, `DESAB_BI_DATOS`):** el Pentágono, Rentabilidad, Causas, el plan de valor y el
  motor leen las métricas mensuales y la macro de esa carpeta. La plataforma NO la regenera: la produce el proceso
  desab_bi (repositorio desab-clarion-mcp, `desab_bi/actualizar.bat`), que hoy corre en la PC del consultor. Hasta que
  Sistemas instale ese proceso en el servidor, la carpeta `bi/` se actualiza copiándola (una vez por mes, después del
  cierre). Sin ella el Tablero avisa en rojo.
- **Otras carpetas externas (opcionales):** `DESAB_LEGISLACION_DIR` (RAG de legislación para cierre e impuestos),
  `DESAB_EXTRACCIONES`, `DESAB_ENTREGA_INTEGRAL`, `DESAB_DOCS` y `JPR_RAG_DIR` (biblioteca del consultor). Están
  centralizadas en `rutas_datos.py`; si faltan, las pantallas que las usan siguen sin ese dato.

## 6. Pasar los datos de la app anterior de Clientes

Los presupuestos emitidos (con su numeración), los parámetros del cotizador y los Nosis cargados estaban en
`app_clientes.sqlite` de la app del puerto 8770. Para conservarlos, una sola vez y antes de que se emitan presupuestos nuevos:

```bash
mkdir -p trabajo/clientes && cp /ruta/de/la/app/anterior/app_clientes.sqlite trabajo/clientes/
cp /ruta/de/la/app/anterior/nosis_scores.csv trabajo/clientes/ 2>/dev/null; cp -r /ruta/anterior/nosis trabajo/clientes/ 2>/dev/null
sudo chown -R 1001:1001 trabajo && docker compose restart desab-gestion
```

Después se apaga la app anterior.

## 7. Red interna, VPN y HTTPS

- **Nombre fijo:** en el DNS interno (o el router), un registro `gestion.desab.local` → IP fija del servidor. Si los
  usuarios de VPN no resuelven nombres internos, que la VPN entregue el DNS de la oficina (en OpenVPN:
  `push "dhcp-option DNS <ip-del-dns>"`); si no, se usa la IP.
- **Firewall:** abrir el puerto 80 (o 443) del servidor sólo hacia la LAN y el rango de la VPN. Nada hacia internet.
- **Control propio:** `DESAB_REDES_PERMITIDAS` repite ese control dentro de la plataforma.
- **HTTPS (recomendado si se entra por VPN desde redes ajenas):** `DESAB_HTTPS=1`, `DESAB_ESCUCHA=127.0.0.1`,
  `DESAB_PUERTO=8790` en `.env` y `./actualizar.sh`. Arranca un HTTPS interno (Caddy) en `https://gestion.desab.local`.
  Si Sistemas tiene certificado de la empresa, se deja en `certs/` y se ajusta `Caddyfile`; si no, Caddy crea uno propio
  y hay que instalar su raíz (`trabajo/caddy/caddy/pki/authorities/local/root.crt`) como confiable en las PC, por GPO.

Para entrar sin VPN, ver el punto 8.

## 8. Link web público (sin VPN)

Para que Andrés y el equipo entren desde cualquier navegador, sin VPN, con una dirección del tipo
`https://desab.jprconsulting.io` (prueba) y después `https://gestion.desab.com.ar` (definitiva). Los datos no salen de
Desab: el servidor está en la misma red de AWS que el ERP y sólo expone la pantalla de ingreso, con HTTPS.

### 8.1 El servidor en AWS (quien administra la cuenta de AWS de Desab)

El MySQL del ERP corre en una instancia EC2 de la región **us-east-1** (Virginia), red privada `10.3.x.x`.

| Paso | Qué hacer |
|---|---|
| Instancia | EC2 **Ubuntu 24.04 LTS**, tipo **t3.large** (2 vCPU, 8 GB), disco **gp3 de 40 GB**, en la **misma VPC** que el ERP y en una subred pública (con salida a internet) |
| IP fija | Una **Elastic IP** asociada a la instancia. Es la dirección a la que apunta el DNS |
| Grupo de seguridad de la instancia nueva | Entrada: **443** y **80** desde `0.0.0.0/0` (el 80 sólo lo usa Let's Encrypt para el certificado y redirige a 443); **22** (SSH) sólo desde el rango de la VPN o la IP del administrador. Nada más |
| Grupo de seguridad del MySQL | Agregar entrada **3306 desde el grupo de seguridad de la instancia nueva** (no desde internet) |
| Nombre del ERP | Desde la instancia: `getent hosts mysql.desab.noc`. Si no resuelve, en `.env` va la IP privada del MySQL en `DESAB_DB_HOST` |
| Respaldo | Una política de snapshots diarios del disco (AWS Backup o Data Lifecycle Manager), además de `respaldo.sh` |

En la instancia: `curl -fsSL https://get.docker.com | sh`, copiar el zip a `/opt/desab` e instalar como en el punto 2.

### 8.2 El nombre (DNS)

- **Prueba, con el dominio de JPR:** en Netlify → *Domains* → `jprconsulting.io` → *DNS settings* → *Add new record*:
  tipo **A**, nombre **desab**, valor **la Elastic IP**. A los pocos minutos `desab.jprconsulting.io` apunta al servidor.
  La web de JPR en Netlify no se toca.
- **Definitivo, con el dominio de Desab:** quien administra el dominio agrega el mismo registro A (por ejemplo
  `gestion` → la Elastic IP). Se cambia `DESAB_DOMINIO` en `.env` y `docker compose --profile https up -d https`.
  Usuarios, datos y versiones siguen igual. Después se borra el registro de prueba en Netlify.

### 8.3 El `.env` para el link público

```
DESAB_DOMINIO=desab.jprconsulting.io
DESAB_HTTPS=1
DESAB_TLS=<correo para avisos del certificado>
DESAB_ESCUCHA=127.0.0.1
DESAB_PUERTO=8790
DESAB_REDES_PERMITIDAS=
```

`./instalar.sh` (o `./actualizar.sh` si ya estaba instalada) arranca la plataforma y el HTTPS. El certificado de
Let's Encrypt se pide solo la primera vez que alguien entra y se renueva solo. La plataforma queda escuchando sólo dentro
del servidor: desde afuera se llega únicamente por el 443.

### 8.4 Probar

```bash
curl -I https://desab.jprconsulting.io/entrar      # 200, con certificado válido
curl -s https://desab.jprconsulting.io/api/plataforma        # 401: sin sesión no devuelve datos
```

Desde el navegador: entra Andrés con `DESAB_ADMIN_USUARIO` y la clave provisoria, elige su clave y da de alta al resto.

### 8.5 Qué protege la entrada pública

- Cada persona con su usuario y su clave (10 caracteres o más, con mayúsculas, minúsculas y números); la provisoria se
  cambia al entrar.
- Bloqueo de 15 minutos tras 6 intentos fallidos sobre un usuario o 10 desde una misma dirección.
- Sesión con cookie segura (HttpOnly, sólo HTTPS) que vence a las 12 horas sin actividad.
- Permisos por módulo controlados en el servidor; el historial registra cada ingreso, cada rechazo y cada cambio.
- Usuarios de prueba con fecha de vencimiento («Acceso hasta» en el alta) y baja inmediata.
- Si se quiere una segunda puerta (un código por correo antes de la pantalla de ingreso), se puede poner Cloudflare Access
  delante sin tocar la plataforma; requiere que el dominio esté en Cloudflare.

**Nunca** se publica una instalación arrancada con `DESAB_SIN_LOGIN=1` (el modo de la PC de desarrollo).
Desde la 2.0.0 la plataforma lo impide: `DESAB_SIN_LOGIN=1` se ignora si el servidor escucha en la red
(`DESAB_APP_HOST` distinto de 127.0.0.1) o corre dentro de Docker (la imagen fija `DESAB_EN_CONTENEDOR=1`), y en la PC
de desarrollo rechaza todo pedido que llegue por un proxy o túnel (cabeceras X-Forwarded-For, Forwarded, Tailscale).

## 9. Versiones nuevas

JPR Consulting publica cada versión con un número (1.2.0, 1.3.0…). Hay dos formas de recibirlas; la primera es la recomendada:

**A. Automática desde GitHub (recomendada).** Una sola vez:
```bash
docker login ghcr.io -u <usuario que da JPR> -p <token de sólo lectura que da JPR>
# en .env:  DESAB_IMAGEN=ghcr.io/<cuenta>/desab-gestion   y   DESAB_VERSION=estable
```
Desde ahí, `./actualizar.sh` baja la última versión, respalda la carpeta `trabajo` y reinicia en menos de un minuto.
Para que sea automático todas las noches:
```bash
crontab -e
15 3 * * * cd /opt/desab && ./actualizar.sh >> respaldos/actualizar.log 2>&1
0 2 * * *  cd /opt/desab && ./respaldo.sh
```
Para fijar una versión puntual (o volver a la anterior): `DESAB_VERSION=1.2.0` en `.env` y `./actualizar.sh`.

**B. Por zip.** JPR envía `desab-gestion-X.Y.Z.zip` (con su huella SHA-256). Se descomprime **encima** de la carpeta
(el `.env`, `trabajo`, `entregables` y los respaldos no vienen en el zip y no se pisan) y se corre `./actualizar.sh`.

**Entregables nuevos de la consultoría:** llegan en `desab-consultoria-AAAAMMDD.zip`; se descomprimen con
`unzip -o … -d entregables`. No hace falta reiniciar: la plataforma los ve a los pocos minutos.

Ninguna actualización borra datos: usuarios, presupuestos, cotizaciones, Nosis, tesorería, bancos, granos, fotos del ERP
e historial viven en `trabajo`, fuera de la imagen.

## 10. Respaldo

Todo lo que la gente carga y el historial está en `/opt/desab/trabajo`. `./respaldo.sh` deja una copia comprimida por
día en `respaldos/` (guarda las últimas 30). Conviene copiar esa carpeta al respaldo general de Desab.

## 11. Diagnóstico

```bash
docker compose ps                         # estado
docker compose logs -f desab-gestion      # registro
curl http://127.0.0.1/salud               # responde {"ok": true}  (con HTTPS: curl http://127.0.0.1:8790/salud)
docker compose restart desab-gestion      # reiniciar
```

| Síntoma | Causa probable |
|---|---|
| «Esta plataforma sólo se abre desde la red de DESAB o conectado a la VPN» | La IP de esa PC no está en `DESAB_REDES_PERMITIDAS` (sumar el rango de la VPN) |
| No abre `gestion.desab.local` pero sí la IP | Falta el registro en el DNS, o la VPN no entrega el DNS interno |
| Clientes o Cotizador dicen «No se pudo conectar a la base del sistema» | El servidor no llega al MySQL del ERP o cambió la clave del usuario de sólo lectura |
| La Consultoría dice «Todavía no hay entregables» | Falta descomprimir `desab-consultoria-*.zip` en la carpeta `entregables` |
