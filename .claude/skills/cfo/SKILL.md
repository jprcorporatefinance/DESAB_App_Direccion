---
name: cfo
description: Preguntale al CFO digital de DESAB (los 18 puestos del mellizo) desde Claude Code con el plan Team, sin API. Recepción en Haiku elige puesto y dificultad, el puesto responde con Haiku, Sonnet u Opus según la dificultad, y un verificador en Haiku controla que cada cifra salga de los datos; si no, se escala. Usar cuando JPR escriba /cfo o pida consultar al CFO digital, al mellizo o a un puesto de DESAB.
---

# /cfo — CFO digital de DESAB en el abono

Consulta: `$ARGUMENTS`

Los datos los da el servidor MCP `desab-cfo` (`agentes/mcp_cfo.py`); razonan los subagentes `cfo-*`. Todo queda en el registro
de corridas del mellizo (SQLite «agentes»), con el modelo usado. Este modo es para que lo use JPR en su propia sesión: no se
expone a otras personas por la cuenta de JPR (para eso está el motor por API).

## Pasos

1. **Recepción.** Llamá al subagente `cfo-recepcion` con la consulta tal cual. Devuelve JSON: `agente`, `tipo`, `dificultad`, `motivo`, `tarea`.
   Si JPR nombró un puesto («que lo vea Tesorería»), usá ese puesto y quedate sólo con la dificultad.

2. **Modelo según la dificultad.**
   | Dificultad | Modelo |
   |---|---|
   | 0–2 | haiku |
   | 3–6 | sonnet |
   | 7–10 | opus |

3. **Responde el puesto.** Llamá al subagente **`cfo-<agente>-<modelo>`** (por ejemplo `cfo-resp_tes-haiku`), **sin** pasar el
   parámetro `model` (cada variante ya tiene su modelo fijo), con este prompt: `Tarea: <tarea>.` (más `padre` o `corrida` si corresponde).
   Si su respuesta deja **corridas hijas pendientes** (delegó), corré cada subordinado `cfo-<sub>-<modelo>` con
   `Tarea: retomá la corrida <n> (corrida=<n>).`, con un modelo un escalón abajo (mínimo haiku), y
   después mandale al puesto que delegó los resúmenes con SendMessage para que cierre su respuesta.

4. **Verificación.** Llamá a `cfo-verificador` con la respuesta y el número de corrida. Si el puesto hizo cuentas propias
   (sumas, restas, supuestos de escenario), pedile que las muestre con sus datos para que el verificador las pueda controlar.
   - `sustentada: true` → entregá.
   - `sustentada: false` con `faltas` → **escalá un modelo** (variante `-haiku` → `-sonnet` → `-opus`) y volvé a correr el puesto con la tarea y las `faltas` del
     verificador («corregí esto: …»). Máximo dos escaladas. Si con opus sigue sin sustento, entregá igual marcando cada falta.

5. **Entrega a JPR**: la **respuesta completa del puesto, sin resumirla ni recortarla**, con su estructura (respuesta en una línea,
   composición, determinístico, historia, prospectivo, interrelación, recomendación, riesgos y fuentes). No la reescribas con
   menos contenido: JPR la necesita compuesta y explicada. Al final:
   - Las `observaciones` del verificador, si las hay (no son faltas).
   - Una línea de control: `Puesto <puesto> · dificultad <d> · <modelo> (escalado desde <m> si hubo) · verificada sí/no · corrida <n>`.
   - Lo pendiente (propuestas registradas, corridas hijas, datos que faltaron y dónde conseguirlos).

## Reglas
- No respondas vos con datos propios: toda cifra viene de la corrida.
- Las propuestas que registra un puesto quedan en la bandeja de la plataforma para que una persona las apruebe; no las des por aprobadas.
- Si el servidor `desab-cfo` no aparece, decile a JPR que abra la sesión en `DESAB_plataforma` y apruebe el servidor del proyecto
  (`.mcp.json`). Si cambió el plantel, regenerar con `python -X utf8 agentes/generar_claude_code.py`.
