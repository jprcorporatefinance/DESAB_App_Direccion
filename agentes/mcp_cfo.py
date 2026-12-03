"""CFO digital de DESAB dentro de Claude Code (plan Team de JPR, sin API): servidor MCP con las herramientas del mellizo.

Razona Claude Code (los subagentes cfo-* de .claude/agents, con el modelo que elige /cfo según la dificultad); este servidor
sólo da los datos y lleva el mismo registro de auditoría que el motor por API (SQLite «agentes»: corridas, pasos, propuestas).

    claude mcp: definido en DESAB_plataforma/.mcp.json como «desab-cfo»
    a mano:     python -X utf8 agentes/mcp_cfo.py   (stdio)

Herramientas:
  cfo_plantel      puestos del CFO con su nivel, jefe, subordinados y herramientas (para rutear)
  cfo_abrir        abre la corrida de un puesto y devuelve su instrucción y sus herramientas con el esquema
  cfo_herramienta  ejecuta una herramienta del puesto (controla que sea suya y que su perfil vea el módulo) y la registra
  cfo_nota         registra un razonamiento o una consulta pendiente en la corrida
  cfo_cerrar       cierra la corrida con el resultado
  cfo_entregar     el puesto entrega su respuesta como nota editorial (JSON validado por agentes/nota.py) y cierra la corrida
  cfo_corrida      pasos de una corrida (resumidos), para ver qué se consultó
  cfo_buscar       busca cifras o textos en las salidas de las herramientas de la corrida, para verificar (con signo; queda registrada)
  cfo_veredicto    guarda el veredicto del verificador en la corrida (auditoría)
"""
from __future__ import annotations

import contextlib
import json
import os
import pathlib
import re
import sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
os.chdir(RAIZ)
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from mcp.server.fastmcp import FastMCP  # noqa: E402

USUARIO = os.environ.get("DESAB_CFO_USUARIO", "jpr")
ETIQUETA = "claude-code (plan Team)"
mcp = FastMCP("desab-cfo")
if os.environ.get("DESAB_CFO_DEBUG"):
    import faulthandler
    faulthandler.dump_traceback_later(int(os.environ["DESAB_CFO_DEBUG"]), repeat=False, file=sys.stderr)


@contextlib.contextmanager
def _callado():
    """Lo que impriman los módulos de la plataforma va a stderr: stdout es el canal del protocolo MCP."""
    with contextlib.redirect_stdout(sys.stderr):
        yield


def _mods():
    from agentes import almacen as A
    from agentes import herramientas as H
    from agentes import plantel as P
    import organizacion
    return A, H, P, organizacion


def _ctx(cid: int) -> dict:
    A, H, P, org = _mods()
    c = A.filas("SELECT agente, usuario, modelo FROM corridas WHERE id=?", (cid,))
    if not c:
        raise ValueError(f"No existe la corrida {cid}.")
    c = c[0]
    doa = org.doa()
    plan = P.plantel(doa)

    def delegar(sub, t):
        hija = A.nueva_corrida(sub, t, c["usuario"], cid, c["modelo"])
        A.paso(hija, "tarea", sub, t)
        return {"agente": sub, "corrida_hija": hija, "puesto": plan[sub]["puesto"],
                "estado": "pendiente: el CFO (/cfo) corre al subordinado con esta corrida y te trae su resumen. "
                          "Terminá tu parte con lo que ya tengas y dejá anotado qué esperás de él."}

    return {"agente": plan[c["agente"]], "plantel": plan, "doa": doa, "corrida": cid, "usuario": c["usuario"], "delegar": delegar}


@mcp.tool()
def cfo_plantel() -> str:
    """Puestos del CFO digital: id, puesto, nivel (1 Directorio … 6 asistente), tipo, jefe, subordinados, misión y herramientas."""
    with _callado():
        _, H, P, _ = _mods()
        plan = P.plantel()
        out = [{"id": k, "puesto": a["puesto"], "nivel": a["nivel"], "nivel_nombre": a["nivel_nombre"], "tipo": a["tipo"],
                "jefe": a.get("jefe"), "subordinados": a.get("subordinados"), "mision": a.get("mision"),
                "herramientas": H.permitidas(a)} for k, a in plan.items()]
    return json.dumps(out, ensure_ascii=False)


@mcp.tool()
def cfo_abrir(agente: str, tarea: str, modelo: str, padre: int = 0, corrida: int = 0) -> str:
    """Abre la corrida de un puesto (o retoma una corrida hija ya creada por «delegar», pasando su número en corrida).
    modelo: haiku, sonnet u opus (el que está usando el subagente). Devuelve la instrucción del puesto y sus herramientas."""
    with _callado():
        A, H, P, org = _mods()
        doa = org.doa()
        plan = P.plantel(doa)
        if agente not in plan:
            return json.dumps({"error": f"Puesto desconocido: {agente}. Puestos: {', '.join(plan)}"}, ensure_ascii=False)
        a = plan[agente]
        etiqueta = f"{ETIQUETA} · {modelo}"
        encargo = None
        if corrida:
            cid = int(corrida)
            with A.con() as c:
                c.execute("UPDATE corridas SET modelo=? WHERE id=?", (etiqueta, cid))
            # al retomar una corrida hija, el encargo verdadero es el que escribió el jefe al delegar
            f = A.filas("SELECT c.tarea, c.padre, p.agente jefe FROM corridas c LEFT JOIN corridas p ON p.id=c.padre WHERE c.id=?", (cid,))
            if f:
                encargo = {"tarea": f[0]["tarea"], "corrida_padre": f[0]["padre"], "encargada_por": f[0]["jefe"]}
        else:
            cid = A.nueva_corrida(agente, tarea, USUARIO, padre or None, etiqueta)
            A.paso(cid, "tarea", agente, tarea)
        esq = [{"nombre": e["name"], "descripcion": e["description"], "entrada": e["input_schema"]} for e in H.esquemas(a, plan, doa)]
    return json.dumps({"corrida": cid, "agente": agente, "puesto": a["puesto"], "nivel": a["nivel"], "jefe": a.get("jefe"),
                       "encargo_de_la_corrida": encargo,
                       "subordinados": a.get("subordinados"), "conceptos_que_autoriza": a.get("conceptos"),
                       "instruccion": a["sistema"], "herramientas": esq}, ensure_ascii=False)


# herramientas que escriben o dependen de la corrida: nunca se cachean
NO_CACHE = {"registrar_propuesta", "dictaminar", "delegar", "proponer_plan_caja", "clasificar_compromisos", "guardar_temario", "pantalla_tablero"}
_CACHE: dict = {}
CACHE_SEG = 900


@mcp.tool()
def cfo_herramienta(corrida: int, nombre: str, entrada: dict | None = None) -> str:
    """Ejecuta una herramienta del puesto dueño de la corrida, con la entrada según su esquema, y la registra en la auditoría.
    Las de lectura se cachean 15 minutos (misma herramienta y misma entrada)."""
    import time
    with _callado():
        A, H, _, _ = _mods()
        ctx = _ctx(int(corrida))
        A.paso(corrida, "herramienta", nombre, entrada or {})
        clave = (nombre, json.dumps(entrada or {}, sort_keys=True, ensure_ascii=False))
        hit = _CACHE.get(clave) if nombre not in NO_CACHE else None
        if hit and time.time() - hit[0] < CACHE_SEG and nombre in H.permitidas(ctx["agente"]):
            salida, err = hit[1], hit[2]
        else:
            salida, err = H.ejecutar(ctx, nombre, entrada or {})
            if not err and nombre not in NO_CACHE:
                _CACHE[clave] = (time.time(), salida, err)
        A.paso(corrida, "resultado", nombre, None, salida)
    return ("ERROR " if err else "") + salida


@mcp.tool()
def cfo_nota(corrida: int, texto: str) -> str:
    """Registra en la corrida un razonamiento, un supuesto o lo que queda pendiente."""
    with _callado():
        A, *_ = _mods()
        A.paso(int(corrida), "texto", "", None, texto)
    return "ok"


@mcp.tool()
def cfo_cerrar(corrida: int, resultado: str, estado: str = "terminada") -> str:
    """Cierra la corrida con el resultado (estado: terminada o error). Si el resultado empieza con «@corrida:N», se copia la respuesta
    completa de la corrida N y se le agrega el resto del texto (así /cfo no reescribe una respuesta larga)."""
    import re
    with _callado():
        A, *_ = _mods()
        m = re.match(r"\s*@corrida:(\d+)\s*", resultado or "")
        if m:
            f = A.filas("SELECT resultado FROM corridas WHERE id=?", (int(m.group(1)),))
            base = (f[0]["resultado"] if f else "") or f"[No encontré la respuesta de la corrida {m.group(1)}.]"
            resto = (resultado or "")[m.end():].strip()
            resultado = base + (("\n\n---\n" + resto) if resto else "")
        A.cerrar_corrida(int(corrida), estado, resultado)
    return "ok"


@mcp.tool()
def cfo_entregar(corrida: int, nota: dict | str, dificultad: int = 5) -> str:
    """Entrega la respuesta del puesto como NOTA editorial (JSON: titular, bajada, piezas, composicion, graficos, propuestas,
    conclusiones, fuentes). El servidor la valida: si está bien, cierra la corrida con la nota (el Tablero la dibuja); si no,
    devuelve la lista de errores y NO cierra: corregí sólo eso y volvé a llamar. dificultad: la de la consulta (0–2 = dato puntual)."""
    with _callado():
        A, *_ = _mods()
        from agentes import nota as NT
        n, err = NT.validar(nota, int(dificultad))
        if err:
            A.paso(int(corrida), "texto", "nota", None, "Nota rechazada por el validador: " + "; ".join(err[:12]))
            return "ERROR la nota no pasa el control (corregí y volvé a entregar):\n- " + "\n- ".join(err)
        A.cerrar_corrida(int(corrida), "terminada", NT.a_texto(n))
        gs = n.get("graficos") or []
    return json.dumps({"ok": True, "corrida": int(corrida), "titular": n.get("titular"), "piezas": len(n.get("piezas") or []),
                       "graficos": len(gs)}, ensure_ascii=False)


@mcp.tool()
def cfo_corrida(corrida: int, incluir_hijas: bool = True) -> str:
    """Tarea, modelo, resultado y pasos de una corrida (y de sus hijas): lo que devolvió cada herramienta, para verificar una respuesta."""
    with _callado():
        A, *_ = _mods()
        ids = [int(corrida)]
        if incluir_hijas:
            ids += [r["id"] for r in A.filas("SELECT id FROM corridas WHERE padre=?", (int(corrida),))]
        out = []
        for i in ids:
            c = A.filas("SELECT id, padre, agente, tarea, modelo, estado, resultado FROM corridas WHERE id=?", (i,))
            pasos = A.filas("SELECT tipo, nombre, substr(entrada, 1, 400) entrada, substr(salida, 1, 1500) salida FROM pasos WHERE corrida=? ORDER BY id", (i,))
            if c:
                out.append({**c[0], "pasos": pasos})
    from agentes.herramientas import a_json_acotado      # JSON siempre válido (antes se cortaba a la mitad)
    if len(json.dumps(out, ensure_ascii=False)) > 40000:
        for c in out:                                     # primero se achican las salidas de las herramientas, no la respuesta
            for p in c["pasos"]:
                p["salida"] = (p.get("salida") or "")[:300]
        out = {"_aviso": "Salidas de herramientas acortadas a 300 caracteres: para controlar cifras usá cfo_buscar.", "corridas": out}
    return a_json_acotado(out, 40000)


def _candidatos(v: str) -> list[tuple[float, float]]:
    """Valores numéricos que puede significar una cifra escrita en castellano: «2.783.790», «2,78 M», «17,8 mil», «4,97 %», «−1,44»."""
    import re
    t = str(v).lower().replace("−", "-").replace("u$s", "").replace("usd", "").replace("$", "").strip()
    m = re.search(r"-?\d[\d.,]*", t)
    if not m:
        return []
    n = m.group(0).rstrip(".,")
    if "." in n and "," in n:
        n = n.replace(".", "").replace(",", ".") if n.rfind(",") > n.rfind(".") else n.replace(",", "")
    elif "," in n:
        n = n.replace(",", "") if re.fullmatch(r"-?\d{1,3}(,\d{3})+", n) else n.replace(",", ".")
    elif "." in n and re.fullmatch(r"-?\d{1,3}(\.\d{3})+", n):
        n = n.replace(".", "")
    try:
        x = float(n)
    except ValueError:
        return []
    dec = len(n.split(".")[1]) if "." in n else 0
    tol = 0.5 * 10 ** -dec + 1e-9                     # media unidad del último dígito escrito
    resto = t[m.end():]
    c = [(x, tol)]
    if re.match(r"\s*(m\b|mill|mm\b)", resto):
        c.append((x * 1e6, tol * 1e6))
    if re.match(r"\s*mil\b", resto):
        c.append((x * 1e3, tol * 1e3))
    if re.match(r"\s*(%|pp|puntos)", resto):
        c.append((x / 100, tol / 100))
    return c


def _numeros(s: str) -> list[float]:
    import re
    return [float(z) for z in re.findall(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", s or "")]


@mcp.tool()
def cfo_buscar(corrida: int, valores: list[str]) -> str:
    """Verifica cifras contra lo que devolvieron las herramientas de la corrida (y sus hijas). Cada valor se interpreta como lo
    escribe la respuesta («2.783.790», «2,78 M», «17,8 mil», «4,97 %») y se acepta si alguna salida trae ese número con
    la precisión con que está escrito (media unidad del último dígito: «2,78 M» acepta de 2.775.000 a 2.785.000). Los valores sin número se buscan como texto. Devuelve, por valor, si aparece y dónde."""
    with _callado():
        A, *_ = _mods()
        ids = [int(corrida)] + [r["id"] for r in A.filas("SELECT id FROM corridas WHERE padre=?", (int(corrida),))]
        pasos = []
        for i in ids:
            pasos += A.filas("SELECT corrida, nombre, salida FROM pasos WHERE corrida=? AND tipo='resultado'", (i,))
    nums = [(p, _numeros(p["salida"])) for p in pasos]
    out = []
    for v in valores:
        cand, hits, signo_opuesto, n_coinc = _candidatos(v), [], [], 0
        negativa = bool(re.match(r"\s*[-−–]\s*\d", str(v)))
        for p, ns in nums:
            if cand:
                for o in ns:
                    for c, tl in cand:
                        if abs(abs(o) - abs(c)) > tl:
                            continue
                        n_coinc += 1
                        # una cifra escrita en negativo sólo vale contra un negativo; una positiva contra un negativo queda marcada
                        # (puede ser un egreso dicho en positivo, o un resultado negativo presentado como positivo: lo decide el verificador)
                        if negativa and o >= 0:
                            continue
                        dest = signo_opuesto if (not negativa and o < 0) else hits
                        if len(dest) < 2:
                            dest.append({"corrida": p["corrida"], "herramienta": p["nombre"], "valor_en_salida": o})
                        break
            elif str(v).lower() in (p["salida"] or "").lower():
                hits.append({"corrida": p["corrida"], "herramienta": p["nombre"]})
        sig = _significativos(v)
        fila = {"valor": v, "aparece": bool(hits or signo_opuesto), "donde": hits or signo_opuesto}
        if not hits and signo_opuesto:
            fila["signo_en_salida"] = "negativo"
            fila["control"] = ("Sólo aparece en negativo: válida si el texto lo presenta como egreso, pago, pérdida o caída; "
                               "falta si presenta un resultado, EVA, ROIC, margen o saldo negativo como positivo.")
        if cand and sig <= 2 and n_coinc > 3:
            fila["debil"] = True
            fila["control"] = (fila.get("control", "") + " Coincidencia débil (pocos dígitos y muchas coincidencias): "
                               "aceptala sólo si sale de la herramienta que la pieza cita como fuente.").strip()
        out.append(fila)
    txt = json.dumps(out, ensure_ascii=False)
    with _callado():
        A.paso(int(corrida), "verificacion", "cfo_buscar", {"valores": valores}, txt)     # queda en la auditoría
    return txt


def _significativos(v: str) -> int:
    """Dígitos significativos con que está escrita la cifra («5 %» → 1, «2,78 M» → 3, «2.783.790» → 7)."""
    m = re.search(r"\d[\d.,]*", str(v))
    if not m:
        return 99
    d = re.sub(r"\D", "", m.group(0)).lstrip("0")
    return len(d.rstrip("0")) if "," not in m.group(0) and "." not in m.group(0) else len(d)


@mcp.tool()
def cfo_veredicto(corrida: int, veredicto: dict | str) -> str:
    """Guarda el veredicto del verificador en la corrida del puesto (auditoría). veredicto = el mismo JSON que devolvés:
    {sustentada, cifras_controladas, faltas, observaciones, nota}."""
    if isinstance(veredicto, str):
        try:
            veredicto = json.loads(veredicto)
        except ValueError:
            return "ERROR el veredicto tiene que ser JSON."
    if not isinstance(veredicto, dict) or not isinstance(veredicto.get("sustentada"), bool):
        return "ERROR falta «sustentada» (true o false)."
    veredicto = {"sustentada": veredicto["sustentada"], "cifras_controladas": int(veredicto.get("cifras_controladas") or 0),
                 "faltas": list(veredicto.get("faltas") or []), "observaciones": list(veredicto.get("observaciones") or []),
                 "nota": str(veredicto.get("nota") or "")}
    with _callado():
        A, *_ = _mods()
        A.paso(int(corrida), "veredicto", "cfo-verificador", None, json.dumps(veredicto, ensure_ascii=False))
    return "ok"


if __name__ == "__main__":
    # Cargar la plataforma (numpy, pandas, organización) en el hilo principal ANTES de atender pedidos: en Windows,
    # importar numpy por primera vez dentro de un pedido del servidor MCP queda colgado.
    with _callado():
        import numpy  # noqa: F401
        import pandas  # noqa: F401
        _mods()[2].plantel()
    mcp.run()
