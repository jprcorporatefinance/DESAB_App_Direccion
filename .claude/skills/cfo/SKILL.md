---
name: cfo
description: Preguntale al CFO digital de DESAB (los 18 puestos del mellizo) desde Claude Code con el plan Team, sin API. Recepción en Haiku elige puesto y dificultad (o el Tablero los manda ya elegidos), el puesto responde con Haiku, Sonnet u Opus según la dificultad, y un verificador en Haiku controla que cada cifra salga de los datos. Usar cuando JPR escriba /cfo o pida consultar al CFO digital, al mellizo o a un puesto de DESAB.
---

# /cfo — CFO digital de DESAB en el abono

Consulta: `$ARGUMENTS`

Los datos los da el servidor MCP `desab-cfo` (`agentes/mcp_cfo.py`); razonan los subagentes `cfo-*`. Todo queda en el registro
de corridas del mellizo (SQLite «agentes»), con el modelo usado. Este modo es para que lo use JPR en su propia sesión: no se
expone a otras personas por la cuenta de JPR.

**Rapidez**: JPR espera en la pantalla. Metas: dato puntual ≤ 90 s, un gráfico ≤ 3 min, varios elementos ≤ 5 min. No repitas
texto largo: la respuesta completa la escribe el puesto UNA vez (en su `cfo_cerrar`) y vos la referenciás.

## Pasos

0. **Camino rápido del Tablero.** Si la consulta trae `puesto=<id> dificultad=<d>` (la manda el Tablero), **no llames a la
   recepción**: usá ese puesto y esa dificultad. Al puesto se le pasa la consulta **completa**, sin resumir.
   Si trae una **foto** (ruta a una imagen en `datos/agentes/pantallas/`), mirala con Read **sólo para identificar** la pantalla y el
   gráfico (título, medida, período): no leas ni transcribas cifras de la imagen; anotá con `cfo_nota` en la corrida madre «La foto
   corresponde a #/<ruta>: <gráfico>» y sumá esa línea a la consulta del puesto. Los números salen de la app.

1. **Recepción** (sólo si no vino el camino rápido). Llamá al subagente `cfo-recepcion` con la consulta tal cual. Devuelve JSON:
   `agente`, `tipo`, `dificultad`, `motivo`, `tarea`. Si JPR nombró un puesto, usá ese puesto y quedate sólo con la dificultad.

2. **Modelo según la dificultad.**
   | Dificultad | Modelo |
   |---|---|
   | 0–3 | haiku |
   | 4–7 | sonnet |
   | 8–10 | opus |

3. **Responde el puesto.** Llamá al subagente **`cfo-<agente>-<modelo>`** (por ejemplo `cfo-resp_tes-sonnet`), **sin** pasar el
   parámetro `model`, con este prompt: `Tarea: <tarea>. (padre=<n>) dificultad=<d>.` Con dificultad < 8: «camino rápido: hasta 10
   herramientas, en paralelo, sin delegar». El puesto entrega su respuesta como **nota editorial** (JSON validado por el código con
   `cfo_entregar`: titular que afirma, piezas con dato · fórmula · lectura, ≥ 3 gráficos con globo y drill, propuestas «evitar» y
   «potenciar», conclusiones); el Tablero la dibuja. Te devuelve el número y el titular.
   Si deja **corridas hijas pendientes** (delegó, sólo con dificultad ≥ 8), corré cada subordinado `cfo-<sub>-<modelo>` con
   `Tarea: retomá la corrida <n> (corrida=<n>).`, un modelo un escalón abajo, y mandale al puesto los resúmenes con SendMessage.

4. **Verificación.** Llamá a `cfo-verificador` sólo con el **número de corrida del puesto** (lee la respuesta de ahí).
   - `sustentada: true` → entregá.
   - `sustentada: false` → si viene del Tablero (`padre=`) y hay **2 faltas o menos**, entregá marcándolas; si hay más, una sola
     corrección: el mismo puesto (o un modelo arriba si era haiku) con «corregí esto: <faltas>». Fuera del Tablero, hasta dos escaladas.
   - **Toda corrección se vuelve a verificar** (otra pasada de `cfo-verificador` con la corrida corregida). La línea de control dice
     el resultado de la ÚLTIMA verificación; si siguen faltas, se entregan marcadas una por una. Nunca «corregida sin verificar».

5. **Entrega.**
   - **Del Tablero (`padre=<n>`)**: llamá `cfo_cerrar(corrida=<n>, resultado="@corrida:<corrida del puesto>\n\n<observaciones del
     verificador, faltas marcadas y la línea de control>")`. El servidor copia la respuesta completa del puesto y le suma lo tuyo:
     NO la vuelvas a escribir. Tu mensaje final es corto: «Entregada en la corrida <n>» más la línea de control.
   - **En la terminal (sin padre)**: la nota del puesto en texto (leela con `cfo_corrida`: titular, bajada, cada pieza con dato,
     fórmula y lectura, composición, propuestas y conclusiones; los gráficos se ven en el Tablero), más las observaciones, la línea
     de control y lo pendiente.
   - Línea de control: `Puesto <puesto> · dificultad <d> · <modelo> (escalado desde <m> si hubo) · verificada sí/no · corrida <n>`.

## Reglas
- No respondas vos con datos propios: toda cifra viene de la corrida.
- Las propuestas que registra un puesto quedan en la bandeja para que una persona las apruebe; no las des por aprobadas.
- Si el servidor `desab-cfo` no aparece, decile a JPR que abra la sesión en `DESAB_plataforma` y apruebe el servidor del proyecto
  (`.mcp.json`). Si cambió el plantel, regenerar con `python -X utf8 agentes/generar_claude_code.py`.
