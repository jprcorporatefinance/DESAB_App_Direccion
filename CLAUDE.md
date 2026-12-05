# DESAB · Gestión integral — guía para quien continúa el desarrollo

Plataforma Python (Starlette) que lee en **sólo lectura** la réplica MySQL del ERP Clarion (`gestion`, usuario
`business.intelligence`) y guarda lo editable en SQLite propios en `DESAB_DIR_TRABAJO`. Versión: `VERSION`.
Instalación y operación: `LEEME_INSTALACION.md`. Historia de versiones: `LEEME.md`.

## Arquitectura
- `servidor.py` arma la app; cada módulo (carpeta con `__init__.py` y `rutas()`) suma sus rutas `/api/<modulo>/...`.
- **Tablero de la Dirección** = cáscara de toda la app: `/pentagono/`, menú en `pentagono/web/app.js` (`GRUPOS`).
  Pantallas propias en `pentagono/web/*.js`; las de la plataforma clásica (`static/vistas/*.js`) entran como `#/m/<id>`
  (iframe `/?embed=1`). El cierre contable e impositivo (app aparte DESAB_cierre, 8795) entra por el proxy `cierre_app/`.
- `acceso/`: usuarios, perfiles y permisos por módulo, controlados en el servidor (middleware `Acceso`).
- Datos externos al repo en un solo lugar: `rutas_datos.py` (`DESAB_BI_DATOS` = series de desab_bi, legislación, etc.).
  **Nunca** escribir rutas absolutas (`C:\Users\...`, `E:\...`): agregar la carpeta a `rutas_datos.py` con su variable.
- Motor de proyección: `motor_proyeccion/` (venv propio, corrida nocturna `motor_proyeccion.noche`, servicio `motor-noche`).

## Fuente única de cifras
- `GET /api/pentagono/cifras` (`pentagono/cifras.py`): EVA, ROIC, WACC, días, Z″, Merton, P(EVA<0). Toda pantalla,
  informe o lámina cita de ahí. Costo de capital: tabla única `parametros_capital.py` → `config.COSTO_CAPITAL`.
  Caja: `pentagono/parametros_caja.py` y `pentagono/posicion_oficial.py`. Altman: `altman.py`. Supuestos de palancas
  que no salen del ERP: `plan_valor/supuestos_palancas.py`.
- Mes oficial = `ultimo_presentable` de la serie (cerrado o cerrado por calendario, `estado_mes.py`); los meses
  posteriores son «avance». P(EVA<0) oficial = Monte Carlo. Días de cobro oficiales = comparables (M16, `d_cobro`).

## Cadena de recálculo
«Actualizar todo» (`servidor._pasos_todo`, botón o `DESAB_ACTUALIZAR_TODO_HORA`): estados → presupuesto/análisis →
tesorería → cierre → clientes → `pentagono/cadena.py` (serie, unidades, plan de valor, causas, EVA positivo,
valor y solvencia, presupuesto EJ27, «Cómo agrega valor») → manual → equilibrio. Ciclo diario 07:15 de
`pentagono/presupuesto_vivo.py`: foto de tesorería, caja multiescala y posición oficial. Si agregás un JSON derivado,
sumalo a la cadena: nada se arma a mano.

## Reglas de medición (verificacion/reglas_medicion.json, M1–M16)
Una sola tabla de parámetros (M1); ROIC/RONIC contra el costo del capital empleado, nunca contra el Ku (M2); vara
anclada en lo que cobran bancos y proveedores (M3); primas en la tasa, sin DLOM aparte (M4); Σ unidades = empresa (M5);
conclusión por zona sólo si el signo resiste el reparto (M6/M7); contrastar con el sector (M8); informar rango (M9);
planillas de terceros se verifican (M11); Z″ único `altman.py` (M15); crédito a clientes comparable (M16).

## Agregar una pantalla
1. Backend: función en el módulo + `Route` en su `rutas()`; lee de la cadena o de `cifras.py`, no recalcula cifras oficiales.
2. Frontend: `pentagono/web/<pantalla>.js` que se registra con `window.RUTAS_EXTRA` y `window.MENU_EXTRA`; script en
   `pentagono/web/index.html` con `?v=AAAAMMDDx`. Si escribe en el DOM después de un `await`, comprobar que el elemento exista.
3. Permiso: el prefijo de la API tiene que mapear a un módulo en `acceso._PREFIJOS`.

## Antes de publicar (obligatorio)
```
python -m compileall -q .                     # sin errores
python -X utf8 -m verificacion.verificador    # M1–M16
motor_proyeccion\.venv\Scripts\python -X utf8 -m motor_proyeccion.pruebas_fase9   # 6/6
set DESAB_SIN_LOGIN=1 && python -m pytest -q bancos/pruebas
python -X utf8 scripts/auditoria_consistencia.py --base http://127.0.0.1:<puerto>  # 0 difieren
```
Recorrer el menú del Tablero sin errores de consola ni 4xx/5xx. Paquete: `git -c core.autocrlf=false archive` del
commit (sin `.claude` ni `.codex`); los `.sh` con LF y +x (`.gitattributes`).

## Convenciones editoriales
Castellano rioplatense; cifras en M USD con coma decimal; cada gráfico con fuente, unidad y referencia; proyección
punteada; titulares neutros; drill hasta el comprobante. Estilo: semanario de economía (papel blanco, Caslon, una sola marca roja).

## Prohibido
- Publicar o compartir una instancia con `DESAB_SIN_LOGIN=1` (el código lo ignora fuera de 127.0.0.1 y de Docker).
- Escribir en el ERP; subir `.env`, `secretos/`, `datos/` (nombres de clientes: `datos/mapa_region.json`, cachés), pickles o
  entregables al repositorio. Claves sólo en `.env` o `DESAB_SECRETOS`.
- Constantes escritas a mano que deberían salir de la base; cifras que no salgan de `cifras.py` en pantallas o informes.
