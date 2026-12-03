"""El mellizo del Tablero con el abono de JPR (Claude Code, plan Team), sin API.

Se activa con DESAB_MELLIZO_MODO=abono (pentagono/dev_8796.bat) y SÓLO si la plataforma escucha en esta computadora
(DESAB_APP_HOST = 127.0.0.1 / localhost): el abono es el asiento personal de JPR y no se ofrece a otras personas por un
servidor compartido; ahí el mellizo sigue por la API.

«Preguntale al mellizo» y «Encargar una tarea» abren la corrida de siempre (la que la pantalla sigue) y, en un hilo, corren
`claude -p "/cfo …"` en DESAB_plataforma con el login del plan (sin claves de API en el entorno). El /cfo abre las corridas
de los puestos como hijas de esa corrida (padre) y el resultado final se guarda en ella. Mismo registro, mismas herramientas.
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import threading

from . import almacen as A

RAIZ = pathlib.Path(__file__).resolve().parent.parent
HERRAMIENTAS = ",".join(["mcp__desab-cfo__" + n for n in ("cfo_plantel", "cfo_abrir", "cfo_herramienta", "cfo_nota", "cfo_entregar", "cfo_cerrar", "cfo_corrida", "cfo_buscar", "cfo_veredicto")]
                        + ["Agent", "Skill", "SendMessage"])
ETIQUETA = "claude-code (plan Team) · /cfo"


def activo() -> bool:
    return (os.environ.get("DESAB_MELLIZO_MODO", "").lower() == "abono"
            and os.environ.get("DESAB_APP_HOST", "127.0.0.1") in ("127.0.0.1", "localhost", "::1"))


def _claude() -> str | None:
    return shutil.which("claude") or next((str(p) for p in (pathlib.Path.home() / ".local" / "bin" / "claude.exe",
                                                             pathlib.Path.home() / ".local" / "bin" / "claude") if p.exists()), None)


def disponible() -> bool:
    return activo() and _claude() is not None


def _entorno() -> dict:
    env = dict(os.environ)
    for k in list(env):          # que use el login del plan, no una clave ni un gateway
        if k in ("ANTHROPIC_API_KEY", "ANTHROPIC_API_KEY_FILE", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "ANTHROPIC_MODEL") or k.startswith("ANTHROPIC_DEFAULT_"):
            env.pop(k)
    return env


def cfo_local(r=None) -> bool:
    """¿Se ofrece el CFO en las pantallas? Sólo con el abono, en esta computadora, SIN ingreso (la copia con usuario y clave —la de
    Andrés— nunca lo tiene) y con el pedido hecho desde el navegador de esta PC (ni túnel ni proxy)."""
    if not disponible() or os.environ.get("DESAB_SIN_LOGIN") != "1":
        return False
    if r is None:
        return True
    if (r.client.host if r.client else "") not in ("127.0.0.1", "::1", "localhost"):
        return False
    h = r.headers
    if any(k in h for k in ("x-forwarded-for", "x-forwarded-host", "x-real-ip", "forwarded", "cf-connecting-ip", "tailscale-user-login", "x-tailscale-user")):
        return False
    host = (h.get("host") or "").rsplit(":", 1)[0].strip("[]").lower()
    return host in ("127.0.0.1", "localhost", "::1")


def _ya_cerrada(cid: int) -> bool:
    f = A.filas("SELECT estado FROM corridas WHERE id=?", (cid,))
    return bool(f) and f[0]["estado"] == "terminada"


# ------------------------------------------------------------------ cola con prioridad: a lo sumo 2 corridas del abono a la vez y la
# de JPR desde la pantalla siempre antes que una batería o una tarea de fondo
import heapq as _heapq
import itertools as _it

MAX_A_LA_VEZ = int(os.environ.get("DESAB_CFO_PARALELO", "2"))
_cola: list = []
_cv = threading.Condition()
_vivas = [0]
_orden = _it.count()
# dificultad que el Tablero ya conoce por el tipo de pedido (camino rápido: /cfo saltea la recepción)
DIFICULTAD = {"pregunta": 5, "grafico": 6, "tabla": 6, "conclusion": 5, "foto": 6, "repregunta": 5, "seleccion": 7, "posicion": 8}   # selección en sonnet: con opus tardó 402 s (meta ≤ 5 min)


def _trabajador():
    while True:
        with _cv:
            while not _cola or _vivas[0] >= MAX_A_LA_VEZ:
                _cv.wait()
            _, _, args = _heapq.heappop(_cola)
            _vivas[0] += 1
        try:
            correr(*args)
        finally:
            with _cv:
                _vivas[0] -= 1
                _cv.notify_all()


for _i in range(MAX_A_LA_VEZ):
    threading.Thread(target=_trabajador, daemon=True, name=f"abono-trabajador-{_i}").start()


_PROC: dict = {}          # corrida → proceso de claude -p en curso (para anularla)


def _matar(pid: int) -> None:
    """Mata el proceso y todo su árbol (subagentes y el servidor MCP)."""
    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)


def _anulada(cid: int) -> bool:
    f = A.filas("SELECT estado FROM corridas WHERE id=?", (cid,))
    return bool(f) and f[0]["estado"] == "anulada"


def anular(cid: int, usuario: str) -> dict:
    """Anula una corrida del CFO: la saca de la cola o mata su proceso (con subagentes y MCP) y la marca anulada, con sus hijas."""
    f = A.filas("SELECT estado FROM corridas WHERE id=? AND padre IS NULL", (cid,))
    if not f:
        raise ValueError("No existe esa corrida (o es una corrida hija: anulá la madre).")
    if f[0]["estado"] != "corriendo":
        raise ValueError(f"La corrida ya está «{f[0]['estado']}».")
    with _cv:
        antes = len(_cola)
        _cola[:] = [x for x in _cola if x[2][0] != cid]
        _heapq.heapify(_cola)
        sacada = len(_cola) < antes
    ids = [cid] + [r["id"] for r in A.filas("SELECT id FROM corridas WHERE padre=? AND estado='corriendo'", (cid,))]
    for i in ids:
        A.cerrar_corrida(i, "anulada", "", f"Anulada por {usuario}.")
    pr = _PROC.get(cid)
    if pr and pr.poll() is None:
        _matar(pr.pid)
    A.paso(cid, "texto", "anulada", None, f"Anulada por {usuario}" + (" (estaba en cola)." if sacada else "."))
    return {"anulada": cid, "en_cola": sacada, "proceso": bool(pr)}


def encolar(cid: int, args: tuple, prioridad: int = 0) -> None:
    """prioridad 0 = JPR desde la pantalla; 9 = batería o tareas de fondo."""
    with _cv:
        espera = len(_cola) + _vivas[0] >= MAX_A_LA_VEZ
        _heapq.heappush(_cola, (prioridad, next(_orden), args))
        _cv.notify_all()
    if espera:
        A.paso(cid, "texto", "cola", None, f"En cola: hay {_vivas[0]} corrida(s) del CFO en curso; arranca apenas se libere un lugar"
               + (" (tiene prioridad)." if prioridad == 0 else "."))


def correr(cid: int, consulta: str, puesto: str | None = None, imagen: str | None = None, dificultad: int | None = None) -> None:
    exe = _claude()
    if not exe:
        A.cerrar_corrida(cid, "error", "", "No encuentro Claude Code (claude) en esta computadora.")
        return
    rapido = f"\npuesto={puesto} dificultad={dificultad} (camino rápido del Tablero: sin recepción)." if puesto and dificultad is not None else ""
    pedido = (f"/cfo {consulta}\n\nPregunta hecha desde el Tablero. Al abrir las corridas de los puestos con cfo_abrir usá padre={cid}"
              + (f"; el Tablero sugiere el puesto «{puesto}»." if puesto else ".") + rapido)
    A.paso(cid, "texto", "abono", None, "Atiende el CFO digital con el plan Team (Claude Code /cfo): "
           + (f"puesto {puesto}, dificultad {dificultad}, y verificador." if rapido else "recepción, puesto por dificultad y verificador."))
    permitidas = HERRAMIENTAS + (",Read(./datos/agentes/pantallas/**)" if imagen else "")
    try:
        pr = subprocess.Popen([exe, "-p", pedido, "--model", "claude-sonnet-5-5", "--mcp-config", str(RAIZ / ".mcp.json"), "--strict-mcp-config",
                               "--setting-sources", "project,local",      # sin los plugins del usuario: arranca más liviano
                               "--allowedTools", permitidas, "--output-format", "json"],
                              cwd=RAIZ, env=_entorno(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                              errors="replace", stdin=subprocess.DEVNULL)
        _PROC[cid] = pr
        try:
            out, err = pr.communicate(timeout=1500)
        except subprocess.TimeoutExpired:
            _matar(pr.pid)
            raise
        finally:
            _PROC.pop(cid, None)
        if _anulada(cid):
            return
        r = subprocess.CompletedProcess(pr.args, pr.returncode, out, err)
        d = None
        for linea in reversed((r.stdout or "").strip().splitlines()):
            try:
                d = json.loads(linea)
                break
            except ValueError:
                continue
        if not d:
            if not _ya_cerrada(cid):               # /cfo ya pudo haberla cerrado con cfo_cerrar
                A.cerrar_corrida(cid, "error", "", ((r.stderr or r.stdout or "Claude Code no devolvió respuesta.")[-600:]))
            return
        texto = d.get("result") or ""
        if d.get("is_error"):
            if not _ya_cerrada(cid):
                A.cerrar_corrida(cid, "error", texto, texto[:600])
            return
        if _ya_cerrada(cid):                       # /cfo ya dejó la respuesta completa con cfo_cerrar(@corrida): no se pisa
            A.paso(cid, "texto", "entrega", None, texto)
        else:
            A.paso(cid, "texto", "respuesta", None, texto)
            A.cerrar_corrida(cid, "terminada", texto)
    except subprocess.TimeoutExpired:
        A.cerrar_corrida(cid, "error", "", "El CFO digital tardó más de 25 minutos; se cortó.")
    except Exception as e:  # noqa: BLE001
        A.cerrar_corrida(cid, "error", "", f"{type(e).__name__}: {e}")


def lanzar(aid: str, tarea: str, usuario: str) -> int:
    cid = A.nueva_corrida(aid, tarea, usuario, None, ETIQUETA)
    A.paso(cid, "tarea", aid, tarea)
    guardar_estimado(cid, tarea)
    encolar(cid, (cid, tarea, aid), 0)
    return cid


# ------------------------------------------------------------------ «Analizar con el CFO»: un gráfico, una tabla, una foto o la posición financiera
PANTALLAS = RAIZ / "datos" / "agentes" / "pantallas"
MAX_JSON = 400_000
MAX_IMAGEN = 8_000_000

ACCION = 'DIAGNÓSTICO Y ACCIÓN, no descripción: lo que muestra va en una línea como máximo. Si es negativo o empeora: 1) la causa raíz con su composición en cifras (sumas que cierran); 2) las palancas concretas para revertirlo: qué hacer, quién (puesto del organigrama), desde cuándo y cuánto mueve en EVA, caja y ROIC, con el cálculo, tomando las palancas YA cuantificadas de la app (plan de valor, palancas del ROIC repetible, causas y soluciones, política de precios, bonificaciones, Corteva, posición financiera) sin inventar efectos; 3) el orden y lo que cuesta o arriesga cada una; 4) la meta medible con fecha y el indicador para seguirla en la app ([pantalla](#/ruta)); 5) qué pasa si no se hace nada (tendencia). Si es positivo: cómo sostenerlo o ampliarlo y qué lo amenaza. Siempre: historia comparable desde EJ13, prospectivo con rango, interrelación (margen, capital, caja, riesgo, valor) y qué faltaría para estar seguro. Si un dato no está, decí «falta el dato X» en vez de suponerlo.'

PEDIDO = {
    "grafico": ("Análisis de un GRÁFICO del Tablero de la Dirección. Llamá primero a pantalla_tablero: trae la ruta, el título, el subtítulo "
                "(medida · unidad · período), la serie que dibuja y el contexto de la pantalla. Analizá ESE gráfico, en este orden: "
                "1) qué muestra, en una línea; 2) la cifra clave con su período y fuente; 3) la composición (api_tablero con las rutas de la "
                "pantalla; sumas que cierren); 4) las causas; 5) la interrelación con otros conceptos (historia_ejercicios, porque_roic, "
                "macro_historia, mercado y macro de hoy, costo de capital, normativa con cita si aplica, conocimiento_jpr con libro y página); "
                "6) la recomendación con su efecto en EVA y caja; 7) los riesgos. Si de ahí sale una acción concreta, registrala como propuesta."),
    "tabla": ("Análisis de una TABLA del Tablero de la Dirección. Llamá primero a pantalla_tablero (encabezados y filas de la tabla, ruta y "
              "contexto). Analizala igual que un gráfico: qué muestra, cifra clave con período, composición, causas, interrelación con otros "
              "conceptos (historia, macro, mercado, costo de capital, normativa, biblioteca de JPR), recomendación con efecto en EVA y caja, y riesgos."),
    "foto": ("Análisis de una FOTO de un gráfico pegada en el Tablero. La imagen está en {imagen}: mirala con Read SÓLO para identificar a qué "
             "pantalla y gráfico de la app corresponde (título, medida, período) usando la lista de pantallas que trae pantalla_tablero; NO leas "
             "ni cites números de la imagen. Anotá con cfo_nota en la corrida {cid} la pantalla identificada y pasale al puesto la consulta "
             "completa más «La foto corresponde a #/<ruta>: <gráfico>». El puesto responde con los datos de la app (pantalla_tablero, "
             "api_tablero y sus herramientas), con la misma estructura que el análisis de un gráfico."),
    "conclusion": ("Pregunta sobre una CONCLUSIÓN del Tablero de la Dirección (una lectura, un recuadro, una alerta, un KPI o un texto de "
                   "conclusión). Llamá primero a pantalla_tablero: trae el texto de la conclusión con sus cifras, la pantalla y sus pedidos a la "
                   "API. Decí si la conclusión se sostiene con los datos de la app (api_tablero), de dónde sale cada cifra, qué la explica (historia "
                   "de DESAB, macro, mercado, costo de capital, normativa, biblioteca de JPR), qué implica y qué conviene hacer, con sus riesgos."),
    "pregunta": ("PREGUNTA LIBRE hecha desde una pantalla del Tablero de la Dirección. Llamá primero a pantalla_tablero (la pantalla, sus cifras "
                 "y pedidos a la API, y la lista de pantallas de la app) y respondé con los datos de la app y de tus herramientas."),
    "repregunta": ("REPREGUNTA sobre un análisis anterior del CFO en el Tablero. pantalla_tablero trae el gráfico o la conclusión original, "
                   "su contexto y la «conversacion» (preguntas y respuestas anteriores). Respondé la repregunta nueva sin repetir lo ya dicho, "
                   "con los datos de la app y tus herramientas; si contradice algo anterior, decilo y explicá por qué."),
    "seleccion": ("VARIOS ELEMENTOS elegidos en el Tablero (gráficos, tablas, KPIs o conclusiones, de una o varias pantallas). Llamá primero a "
                  "pantalla_tablero: «elementos» trae cada uno con su pantalla, título, período y datos. Respondé INTERRELACIONÁNDOLOS: qué relación "
                  "hay entre ellos con cifras, la causa común, cómo se mueven juntos (historia mensual o por ejercicio), y qué palanca los cambia a "
                  "la vez y cuánto mueve el EVA y la caja. Citá cada elemento con su pantalla [título](#/ruta)."),
    "posicion": ("Determinación de la POSICIÓN FINANCIERA ÓPTIMA de DESAB (pesos, dólares, FCI, plazo fijo, futuro, alternativas operativas). "
                 "Intervení en la decisión como CFO, no como lector: 1) traé posicion_financiera con parte optimo, modelo, cambiaria, backtest y "
                 "seguimiento, más caja_real, mercado_dolar, macro_hoy y proyecciones(tipo=caja); 2) explicá qué propone el modelo y por qué "
                 "(devaluación esperada y su rango, probabilidad de salto, pesos que se necesitan y colchón, costos); 3) DISCUTÍ el modelo: qué "
                 "supuestos pesan (aversión al riesgo λ, costos de PARAM a confirmar con banco/ALyC, pesos de las fuentes, error medido en el "
                 "seguimiento y el backtest), dónde puede estar equivocado y qué cambiaría la decisión, con la biblioteca de JPR "
                 "(conocimiento_jpr: cobertura cambiaria, gestión de caja en emergentes) y la normativa cambiaria vigente con cita; "
                 "4) proponé la posición concreta (montos por instrumento y moneda, cuándo, con qué cobertura) con su fundamento y su efecto en "
                 "EVA y caja, y registrala con registrar_propuesta (concepto financiamiento) para que la apruebe la persona; 5) riesgos y qué "
                 "mirar cada semana. Si hay una propuesta parecida abierta (listar_propuestas), decí si la mantenés, la corregís o la reemplazás."),
}


def _datos_imagen(s: str):
    import base64
    import re
    m = re.match(r"^data:image/(png|jpeg|jpg|webp|gif);base64,(.+)$", s or "", re.S)
    if not m:
        return None
    b = base64.b64decode(m.group(2), validate=False)
    if len(b) > MAX_IMAGEN:
        raise ValueError("La imagen pesa más de 8 MB.")
    return b, ("jpg" if m.group(1) in ("jpeg", "jpg") else m.group(1))


def lanzar_analisis(b: dict, usuario: str) -> int:
    """b = {tipo: grafico|tabla|foto|posicion, puesto?, pregunta?, pantalla: {...}, imagen?: dataURL}. Guarda lo que se mandó (lo lee la
    herramienta pantalla_tablero), abre la corrida madre y corre /cfo en un hilo."""
    from . import plantel as P
    tipo = b.get("tipo") if b.get("tipo") in PEDIDO else "grafico"
    pan = b.get("pantalla") or {}
    if not isinstance(pan, dict):
        raise ValueError("Pantalla inválida.")
    if b.get("anterior"):                      # repregunta en el panel: hereda el contexto y suma la conversación
        ant = int(b["anterior"])
        f = PANTALLAS / f"{ant}.json"
        if not f.exists():
            raise ValueError("No encuentro el análisis anterior.")
        previo = json.loads(f.read_text(encoding="utf-8"))
        r = A.filas("SELECT resultado FROM corridas WHERE id=?", (ant,))
        conv = list(previo.get("conversacion") or []) + [{"corrida": ant, "pregunta": previo.get("pregunta") or previo.get("grafico") or "",
                                                          "respuesta": (r[0]["resultado"] if r else "") or ""}]
        pan = {**{k: v for k, v in previo.items() if k not in ("tipo", "pregunta", "imagen", "conversacion")}, "conversacion": conv}
        tipo = "repregunta"
    if len(json.dumps(pan, ensure_ascii=False)) > MAX_JSON:
        raise ValueError("Lo que se mandó es demasiado grande para analizarlo de una vez.")
    puesto = b.get("puesto") if b.get("puesto") in P.PILOTO else "dir_ayf"
    if tipo == "posicion":
        puesto = "dir_ayf"
    pregunta = str(b.get("pregunta") or "").strip()[:1500]
    titulo = str(pan.get("grafico") or pan.get("titulo") or "").strip()[:160]
    ruta = str(pan.get("ruta") or "").strip()[:80]
    visible = {"grafico": "Analizar con el CFO · gráfico", "tabla": "Analizar con el CFO · tabla", "foto": "Analizar con el CFO · foto de un gráfico",
               "conclusion": "Preguntale al CFO · conclusión", "pregunta": "Preguntale al CFO", "repregunta": "Repregunta al CFO",
               "seleccion": "Preguntale al CFO · selección",
               "posicion": "El CFO determina la posición financiera óptima"}[tipo]
    if pan.get("consulta_de"):
        visible = f"Consulta #{pan['consulta_de'].get('consulta')} de {pan['consulta_de'].get('usuario')} · " + visible
    tarea = f"{visible}: «{titulo}» (#/{ruta})" + (f". Pregunta: {pregunta}" if pregunta else "")
    im = _datos_imagen(b.get("imagen") or "") if b.get("imagen") else None
    if tipo == "foto" and not im:
        raise ValueError("Falta la imagen (PNG, JPG o WEBP).")
    cid = A.nueva_corrida(puesto, tarea, usuario, None, ETIQUETA)
    A.paso(cid, "tarea", puesto, tarea)
    PANTALLAS.mkdir(parents=True, exist_ok=True)
    img_rel = None
    if im:
        f = PANTALLAS / f"{cid}.{im[1]}"
        f.write_bytes(im[0])
        img_rel = f"datos/agentes/pantallas/{f.name}"
    (PANTALLAS / f"{cid}.json").write_text(json.dumps({"tipo": tipo, "pregunta": pregunta, "imagen": img_rel, **pan}, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
    n = len(pan.get("serie") or pan.get("filas") or [])
    A.paso(cid, "texto", "pantalla", None, f"Contexto guardado para pantalla_tablero: {tipo} · «{titulo}» · #/{ruta}"
           + (f" · {n} series o filas" if n else "") + (f" · imagen {img_rel}" if img_rel else ""))
    consulta = (PEDIDO[tipo].format(imagen=img_rel or "", cid=cid) + ("\n" + ACCION if tipo != "posicion" else "") + f"\n\nPantalla: «{pan.get('titulo') or ''}» (#/{ruta})."
                + (f" Gráfico: «{titulo}» · {pan.get('subtitulo') or ''}." if tipo in ("grafico", "tabla") else "")
                + (f"\nPregunta de JPR: {pregunta}" if pregunta else "")
                + "\nCada cosa que cites de la app va con la pantalla donde se ve, como link markdown [título de la pantalla](#/ruta) (rutas en "
                  "pantalla_tablero → pantallas); relacioná lo que ves con las otras pantallas de la app (sus APIs están en apis_conocidas)."
                + "\nAl puesto pasale esta consulta COMPLETA, sin resumirla (pantalla_tablero y api_tablero ya leen el contexto guardado).")
    guardar_estimado(cid, tarea, len(pan.get("elementos") or []) or 1)
    encolar(cid, (cid, consulta, puesto, img_rel, DIFICULTAD.get(tipo)), 9 if pan.get("bateria") else 0)
    return cid


# ------------------------------------------------------------------ cuánto va a tardar: medianas de la historia por tipo, por etapa y con la cola
import statistics as _st

DESDE_OPTIMIZADO = 111          # corridas con el camino rápido (26/11): las anteriores tardaban otra cosa


def tipo_de(tarea: str) -> str:
    t = (tarea or "")
    for clave, tipo in (("· gráfico", "grafico"), ("· tabla", "tabla"), ("· foto", "foto"), ("· conclusión", "conclusion"), ("· selección", "seleccion"),
                        ("Repregunta", "repregunta"), ("El CFO determina", "posicion"), ("Preguntale al CFO", "pregunta")):
        if clave in t:
            return tipo
    return "tarea"


def _historia(desde: int = DESDE_OPTIMIZADO) -> list[dict]:
    import datetime as dt
    f = dt.datetime.fromisoformat
    out = []
    for m in A.filas("SELECT id, tarea, inicio, fin FROM corridas WHERE padre IS NULL AND estado='terminada' AND id>=? AND fin IS NOT NULL", (desde,)):
        h = A.filas("SELECT inicio, fin FROM corridas WHERE padre=? ORDER BY id", (m["id"],))
        if not h or not h[-1]["fin"]:
            continue
        a, b, c = (f(h[0]["inicio"]) - f(m["inicio"])).total_seconds(), (f(h[-1]["fin"]) - f(h[0]["inicio"])).total_seconds(), (f(m["fin"]) - f(h[-1]["fin"])).total_seconds()
        if min(a, b, c) < 0 or a + b + c > 3600:
            continue
        out.append({"tipo": tipo_de(m["tarea"]), "preparar": a, "puesto": b, "cierre": c, "total": a + b + c})
    return out


BASE = {"preparar": 20, "puesto": 120, "cierre": 60}   # si todavía no hay historia


def estimar(tipo: str, elementos: int = 1) -> dict:
    """Medianas de cada etapa para ese tipo de pedido (o de todos si hay menos de 3), en segundos."""
    H = _historia()
    propios = [x for x in H if x["tipo"] == tipo]
    base = propios if len(propios) >= 3 else (H if len(H) >= 3 else [])
    fases = {k: (round(_st.median([x[k] for x in base])) if base else v) for k, v in BASE.items()}
    if tipo == "seleccion" and elementos > 2:
        fases["puesto"] = round(fases["puesto"] * (1 + 0.12 * (elementos - 2)))
    return {"tipo": tipo, "fases": fases, "total": sum(fases.values()), "muestra": len(base), "propias": len(propios) >= 3}


def _restante_cola() -> int:
    """Lo que les falta a las corridas que van antes (en curso + en cola)."""
    import datetime as dt
    vivas = A.filas("SELECT id, tarea, inicio FROM corridas WHERE padre IS NULL AND estado='corriendo' AND id>=?", (DESDE_OPTIMIZADO,))
    falta = 0
    for v in vivas:
        e = estimar(tipo_de(v["tarea"]))["total"]
        falta += max(30, e - (dt.datetime.now() - dt.datetime.fromisoformat(v["inicio"])).total_seconds())
    return int(falta / max(1, MAX_A_LA_VEZ)) if len(vivas) >= MAX_A_LA_VEZ else 0


def guardar_estimado(cid: int, tarea: str, elementos: int = 1) -> dict:
    t = tipo_de(tarea)
    e = estimar("conclusion" if t == "seleccion" and elementos <= 1 else t, elementos)   # 1 elemento elegido ≈ una conclusión
    e["cola"] = _restante_cola()
    A.paso(cid, "estimado", "reloj", None, json.dumps(e, ensure_ascii=False))
    return e


def estimacion_de(c: dict) -> dict | None:
    """La estimación guardada al lanzar (o una calculada ahora) y, si terminó, el real contra el estimado."""
    import datetime as dt
    e = next((json.loads(p["salida"]) for p in (c.get("pasos") or []) if p.get("tipo") == "estimado" and p.get("salida")), None)
    if e is None:
        e = estimar(tipo_de(c.get("tarea") or ""))
        e["cola"] = 0
        e["calculada_ahora"] = True
    if c.get("fin") and c.get("inicio"):
        e["real"] = round((dt.datetime.fromisoformat(c["fin"]) - dt.datetime.fromisoformat(c["inicio"])).total_seconds())
    return e
