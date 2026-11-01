# DESAB · Gestión integral — requisitos para la presentación y el trabajo con Sistemas

Preparada por JPR Consulting · Juan Pablo Rossi. Versión 1.6.0 (01/11/2026).

Para la jornada en Desab: exposición del trabajo a la Dirección, instalación con el equipo de Sistemas y taller para que
puedan modificar y adecuar la plataforma.

## 1. La sala de la presentación

| Qué | Detalle |
|---|---|
| Pantalla | Proyector o TV con entrada **HDMI** (llevar adaptador USB-C → HDMI). Resolución 1920 × 1080 |
| Internet | Wi-Fi o cable estable para la sala. Respaldo: datos del celular compartidos |
| Corriente | Toma cerca de la notebook y una zapatilla |
| Opcional | Segundo monitor o TV para mostrar la app mientras se proyecta la presentación |

La presentación (`directorio.html`) y la app funcionan con los datos ya leídos aunque se corte la VPN o internet; sólo
el botón «Actualizar» necesita llegar al ERP.

## 2. La máquina para trabajar con el equipo de Sistemas

Una por persona que vaya a tocar la plataforma (o una compartida, conectada al proyector).

### Hardware

| Recurso | Mínimo | Recomendado |
|---|---|---|
| Procesador | 4 núcleos | 8 núcleos |
| Memoria | 8 GB | **16 GB** (Docker más el navegador más el editor) |
| Disco libre | 30 GB | 60 GB SSD |
| Sistema | Windows 10/11 **Pro** (por WSL2 y Docker), macOS 13+ o Ubuntu 22.04/24.04 | Windows 11 Pro o Ubuntu 24.04 |

### Software a instalar antes del martes

| Programa | Para qué | Dónde |
|---|---|---|
| **Docker Desktop** (Windows/macOS, con WSL2 en Windows) o **Docker Engine 24+ con `docker compose`** (Linux) | Armar y correr la plataforma igual que en el servidor | docker.com |
| **Git** | Bajar, versionar y comparar el código | git-scm.com |
| **Python 3.12** (con `pip`) | Correr la plataforma sin Docker para desarrollar, y los scripts (`admin.py`, planilla de accesos) | python.org |
| **Visual Studio Code** con las extensiones Python, Pylance y Docker | Editar el código (Python y JavaScript) | code.visualstudio.com |
| **Google Chrome** (o Edge) | Usar la app, la presentación y las herramientas de desarrollador; imprimir los PDF | google.com/chrome |
| **Node.js 20 LTS** (opcional) | Revisar la sintaxis de las vistas: `node --check static/vistas/x.js` | nodejs.org |
| **DBeaver** o **MySQL Workbench** | Explorar la réplica del ERP con el usuario de sólo lectura | dbeaver.io |
| **Cliente de la VPN de Desab** | Llegar al MySQL del ERP desde la notebook | Sistemas de Desab |
| **Cliente SSH** (incluido en Windows 10/11, macOS y Linux) | Entrar a la instancia de AWS | — |
| **7-Zip** (opcional) | Abrir los zip y verificar su huella SHA-256 | 7-zip.org |
| **Claude Code** (opcional) | Seguir desarrollando con asistencia de IA, como se hizo en el proyecto (requiere cuenta de Anthropic) | claude.com |

Prueba rápida de que todo quedó instalado (en una terminal):

```bash
docker --version && docker compose version && git --version && python --version && code --version
```

### Paquetes de Python (si se corre sin Docker)

```bash
cd desab-gestion
python -m venv .venv && .venv\Scripts\activate        # en Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt                          # starlette, uvicorn, pymysql, pandas, numpy, scipy, openpyxl, httpx, pypdf, anthropic
```

## 3. Accesos y credenciales que tienen que estar el martes

| Qué | Quién lo da | Para qué |
|---|---|---|
| Usuario de MySQL de **sólo lectura** y su clave (`scripts/crear_usuario_mysql.sql`) | DBA / Sistemas | Que la plataforma lea el ERP |
| Acceso a la **VPN** para las notebooks | Sistemas | Desarrollar y probar contra el ERP |
| Cuenta de **AWS** con permiso sobre EC2 y grupos de seguridad (o la persona que la administra presente) | Sistemas / proveedor de AWS | Crear el servidor (guía, punto 8.1) |
| Acceso al **DNS** del dominio elegido | Quien administra el dominio | El link (guía, punto 8.2) |
| Un **correo** para los avisos del certificado HTTPS | Sistemas | Let's Encrypt |
| La planilla **accesos_desab.xlsx** completada por la Dirección | Dirección | Cargar todos los usuarios de una vez (guía, punto 4.1) |
| Opcionales: credenciales de **Interbanking** y de **Primary/A3**, clave de la **API de Anthropic** | Tesorería, Granos, Dirección | Bancos, mercado en tiempo real, IA |

## 4. Qué lleva JPR

- `desab-gestion-1.6.0.zip` y su huella `desab-gestion-1.6.0.zip.sha256` (el código para instalar).
- `desab-consultoria-AAAAMMDD.zip` (los entregables de la consultoría para el módulo Consultoría JPR).
- `Paquete_Sistemas_DESAB_1.6.0.pdf` (esta guía, la de instalación y la de accesos, impresas).
- `Guia_conceptos_Direccion_DESAB.pdf` (para la Dirección) y `accesos_desab.xlsx` (la planilla de accesos).
- La notebook con la plataforma corriendo y los datos al día, como respaldo si el servidor todavía no está listo.

## 5. Agenda sugerida del día

| Bloque | Duración | Con quién |
|---|---|---|
| 1. Presentación del trabajo a la Dirección (`directorio.html` + la app en vivo) | 1 h 30 | Dirección |
| 2. Instalación del servidor y del link (guía, punto 0, pasos 1 a 9) | 1 h 30 | Sistemas |
| 3. Carga de usuarios por niveles con la planilla (guía, punto 4.1) | 30 min | Sistemas + Dirección |
| 4. Taller de la estructura del código y de cómo modificarla (punto 6 de esta guía) | 2 h | Sistemas |

## 6. Cómo está armada la plataforma (para modificarla)

Una sola aplicación web en Python (Starlette + Uvicorn) con las pantallas en JavaScript sin compilar: no hay
frameworks ni pasos de compilación. Lee el ERP (MySQL) **sólo en modo lectura** y guarda lo que la gente carga en SQLite
dentro de la carpeta de trabajo.

```
desab-gestion/
├─ servidor.py          arranque, registro de módulos, «Actualizar todo» y lectura programada
├─ nucleo.py            utilidades comunes: carpeta de trabajo, SQLite por módulo, historial, respuestas JSON
├─ db.py                conexión de sólo lectura al ERP (filtro de seguridad de las consultas)
├─ acceso/              usuarios, perfiles, permisos por módulo, sesiones y bloqueo de intentos
├─ admin.py             usuarios por consola (alta, clave, baja, importar la planilla)
├─ <módulo>/            uno por sección: estados, analisis, direccion, reporting, tesoreria, bancos, granos, rentabilidad,
│                       costo, informes, causas, equilibrio, agentes, organizacion, presupuesto_org, valuacion, cierre,
│                       mercado, comercial, clientes, consultoria. Cada uno expone rutas() → /api/<módulo>/...
├─ static/ui.js         el armazón de la pantalla: menú, permisos, tablas, tarjetas, gráficos (ECharts)
├─ static/vistas/*.js   una vista por pantalla; se registra con UI.vista({id, grupo, modulo, titulo, render})
├─ static/presentacion/ la presentación a la Dirección y los PDF
├─ index.html           carga las vistas de los módulos instalados
├─ Dockerfile, docker-compose.yml, Caddyfile, instalar.sh, actualizar.sh, respaldo.sh
└─ trabajo/ (volumen)   SQLite de cada módulo, fotos del ERP, historial: va en el respaldo, nunca en el código
```

**Para agregar o cambiar una pantalla:** la lógica y las consultas van en el módulo (Python, con `rutas()`); la pantalla,
en `static/vistas/<nombre>.js`; se registra en `index.html` y el permiso se asocia al módulo en `acceso/` (lista
`MODULOS` y perfiles). Toda consulta al ERP pasa por `db.py` y es de sólo lectura.

**Para desarrollar en una notebook:**

```bash
cp env.example .env               # completar la base (con la VPN conectada)
docker compose up -d --build      # o, sin Docker:  python servidor.py   →  http://localhost:8790
```

En una PC de desarrollo se puede arrancar sin ingreso con `DESAB_SIN_LOGIN=1`. **Nunca** en el servidor ni con un link
público.

**Para publicar una versión:** `publicar_version.ps1 -Version X.Y.Z` arma la imagen y el zip con su huella; en el
servidor se actualiza con `./actualizar.sh` (guía de instalación, punto 9). Ninguna actualización borra datos.
