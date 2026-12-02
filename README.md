# DESAB · Tablero de la Dirección

Aplicación de gestión y creación de valor de DESAB S.A. El Tablero de la Dirección (`pentagono/`) es la cáscara única: integra la plataforma de presupuesto, tesorería y rentabilidad, el cierre contable RT 54 (por proxy a `DESAB_cierre`) y el motor de proyección.

**Repositorio privado.** No contiene datos de la empresa: se leen de la réplica del ERP (Clarion/MySQL) y se regeneran con los comandos de cada módulo. Las claves van en `.env` o `secretos/`, nunca en el código.

## Menú

Síntesis · 1 Qué pasó · 2 Por qué pasó · 3 Qué prevemos · 4 Qué prescribimos · 5 Control y cierre · 6 Gobierno · Manual

## Dónde está cada cosa

| Carpeta | Qué hace |
|---|---|
| `pentagono/` | Tablero de la Dirección: EVA, ROIC, WACC, formación del valor, caja, palancas, manual y exposición |
| `motor_proyeccion/` | Proyección integrada de los tres estados, escenarios y tornado |
| `valuacion/`, `plan_valor/` | APV, valor y solvencia, plan de creación de valor |
| `rentabilidad/`, `costo/`, `clientes/`, `mercado/` | Rentabilidad por cliente, plaza, región y producto |
| `tesoreria/`, `bancos/`, `financiamiento/` | Caja, posición financiera y financiamiento |
| `cierre/`, `cierre_app/`, `impuestos/` | Cierre RT 54 y proceso contable e impositivo |
| `grafo_conocimiento/`, `verificacion/` | Reglas con cita y verificador de cifras |
| `agentes/`, `consejo_cfo/` | Mellizo digital y CFO |
| `static/` | Plataforma web original y presentaciones |

## Correr

- Windows: `iniciar_compartido.bat` (con ingreso). No usar `iniciar.bat` para compartir: no pide clave.
- Servidor: `docker-compose.yml`, guía en [LEEME_INSTALACION.md](LEEME_INSTALACION.md).
- Detalle funcional: [LEEME.md](LEEME.md). Accesos: [GUIA_DE_ACCESOS.md](GUIA_DE_ACCESOS.md).

Versión: ver `VERSION`.
