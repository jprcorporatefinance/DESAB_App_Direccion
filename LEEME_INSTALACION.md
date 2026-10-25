# DESAB · Gestión integral — instalación, usuarios y versiones

Guía para Sistemas de Desab. Preparada por JPR Consulting · Juan Pablo Rossi. Versión 1.2.0.

La plataforma reúne en una sola dirección web:

- la Dirección y los estados financieros con el Tablero Dirección (mes a mes desde 2010);
- **Comercial**: Clientes (cartera y Pareto por EVA, ficha integral, costos y precios, Nosis) y el **Cotizador**;
- el presupuesto, el análisis por entidad, la tesorería, los bancos, los granos y el cierre mensual;
- **Consultoría JPR**: todos los entregables del proyecto, por etapa y por tarea, con la conclusión de cada una.

Se entra **desde la red de Desab o conectado a la VPN**: no queda nada publicado en internet. Lee el ERP en modo de sólo
lectura: no puede modificar nada del sistema de gestión.

## 1. Qué hace falta

| Recurso | Mínimo |
|---|---|
| Servidor | Linux (Ubuntu 22.04 o 24.04, recomendado) o Windows Server con Docker. 2 núcleos, 6 GB de memoria, 30 GB de disco |
| Docker | Docker Engine 24 o más nuevo con el plugin `docker compose` |
| Red | El servidor llega al MySQL del ERP (`mysql.desab.noc:3306`). Las PC de la oficina y la VPN llegan al servidor por el puerto 80 (o 443 con HTTPS). Salida a internet por 443 sólo para bajar versiones nuevas |
| Base | Un usuario de MySQL con permiso **sólo SELECT** (`scripts/crear_usuario_mysql.sql`) |
| DNS | Un nombre interno fijo apuntando a la IP del servidor, por ejemplo `gestion.desab.local` (lo da de alta Sistemas en el DNS de la red o en el router) |

## 2. Instalar (una sola vez, 30 minutos)

```bash
# en el servidor, por ejemplo en /opt/desab
unzip desab-gestion-1.2.0.zip && mv desab-gestion /opt/desab && cd /opt/desab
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
```

## 5. Actualizar los datos desde el ERP

- **Botón «Actualizar todo»** (arriba a la derecha, para quien tiene el permiso): relee el ERP y recalcula, en este
  orden, estados financieros y Tablero Dirección; presupuesto con análisis y cierre; tesorería; y clientes, costos y
  cotizador (cartera, maestro de costos, financiación de proveedores). Tarda 5 a 20 minutos y avisa al terminar. Los
  demás siguen usando la plataforma mientras tanto.
- **Automático:** con `DESAB_ACTUALIZAR_TODO_HORA=06:30` corre solo de lunes a viernes.
- **En Clientes y en el Cotizador** los análisis se guardan 6 horas; cada pantalla tiene su botón para releer en el momento.
- **Por consola:** `docker compose exec desab-gestion python servidor.py --actualizar-todo`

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

Si algún día se quiere entrar sin VPN, se puede sumar un túnel de Cloudflare con acceso por correo; hoy no hace falta.

## 8. Versiones nuevas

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

## 9. Respaldo

Todo lo que la gente carga y el historial está en `/opt/desab/trabajo`. `./respaldo.sh` deja una copia comprimida por
día en `respaldos/` (guarda las últimas 30). Conviene copiar esa carpeta al respaldo general de Desab.

## 10. Diagnóstico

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
