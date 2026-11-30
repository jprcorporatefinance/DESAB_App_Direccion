"""Consultas de la Dirección al CFO digital: la bandeja que responde JPR.

En la instancia con ingreso (la de Andrés) el botón «Analizar con el CFO» NO ejecuta nada: guarda la consulta (quién, cuándo, la
ruta, el contexto, los datos del gráfico o la conclusión y la foto si la hay) en esta cola. JPR, en su PC con el abono y sin
ingreso, la ve en «Consultas de la Dirección», la corre con el CFO (recepción, puesto por dificultad y verificador), revisa y
edita la respuesta y la aprueba y envía, o la rechaza con una nota. Nada le llega a la Dirección sin la acción de JPR.

Mismo SQLite «agentes» (las dos instancias comparten datos/), contexto en datos/agentes/consultas/<id>.json, historial en el
registro de acceso (nucleo.historial).
"""
from __future__ import annotations

import base64
import json
import pathlib

import nucleo as N

from . import almacen as A

RAIZ = pathlib.Path(__file__).resolve().parent.parent
CARPETA = RAIZ / "datos" / "agentes" / "consultas"
ESTADOS = ("pendiente", "en análisis", "respondida", "rechazada")
ESQUEMA = """CREATE TABLE IF NOT EXISTS consultas(id INTEGER PRIMARY KEY AUTOINCREMENT, usuario TEXT, fecha TEXT, tipo TEXT, ruta TEXT,
    titulo TEXT, pregunta TEXT, imagen TEXT, estado TEXT, hilo INTEGER, corrida INTEGER, borrador TEXT, respuesta TEXT, nota TEXT,
    respondio TEXT, fecha_respuesta TEXT, leida INTEGER DEFAULT 0)"""


def _con():
    c = A.con()
    c.execute(ESQUEMA)
    return c


def _filas(sql: str, args=()) -> list[dict]:
    with _con() as c:
        cur = c.execute(sql, args)
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def crear(b: dict, usuario: str) -> int:
    from .abono import MAX_JSON, _datos_imagen
    tipo = b.get("tipo") if b.get("tipo") in ("grafico", "tabla", "foto", "conclusion", "pregunta", "posicion", "seleccion") else "pregunta"
    pan = b.get("pantalla") or {}
    if not isinstance(pan, dict) or len(json.dumps(pan, ensure_ascii=False)) > MAX_JSON:
        raise ValueError("El contexto de la consulta es inválido o demasiado grande.")
    pregunta = str(b.get("pregunta") or "").strip()[:2000]
    hilo = int(b.get("hilo") or 0) or None
    if hilo:
        h = leer(hilo, usuario)
        if not h:
            raise ValueError("No existe la consulta que querés seguir.")
        if not pregunta:
            raise ValueError("Escribí la repregunta.")
    if tipo in ("pregunta", "conclusion") and not pregunta and not pan.get("texto"):
        raise ValueError("Escribí la pregunta.")
    im = _datos_imagen(b.get("imagen") or "") if b.get("imagen") else None
    if tipo == "foto" and not im:
        raise ValueError("Falta la imagen (PNG, JPG o WEBP).")
    titulo = str(pan.get("grafico") or pan.get("titulo") or "Pregunta libre").strip()[:160]
    with _con() as c:
        cid = c.execute("INSERT INTO consultas(usuario, fecha, tipo, ruta, titulo, pregunta, estado, hilo) VALUES(?,?,?,?,?,?,?,?)",
                        (usuario, A._ahora(), tipo, str(pan.get("ruta") or "")[:80], titulo, pregunta, "pendiente", hilo)).lastrowid
        CARPETA.mkdir(parents=True, exist_ok=True)
        if im:
            f = CARPETA / f"{cid}.{im[1]}"
            f.write_bytes(im[0])
            c.execute("UPDATE consultas SET imagen=? WHERE id=?", (f.name, cid))
    (CARPETA / f"{cid}.json").write_text(json.dumps(pan, ensure_ascii=False, indent=1), encoding="utf-8")
    N.historial(usuario, "agentes", "consulta al CFO", f"#{cid} {tipo} · {titulo} · #/{pan.get('ruta') or ''}", cid)
    return cid


def _publica(x: dict, para_jpr: bool) -> dict:
    """Lo que ve quien preguntó: el borrador y la nota interna nunca; la respuesta sólo si JPR la aprobó."""
    if para_jpr:
        return x
    out = {k: x[k] for k in ("id", "usuario", "fecha", "tipo", "ruta", "titulo", "pregunta", "estado", "hilo", "fecha_respuesta", "leida")}
    out["reloj"] = x.get("reloj")
    out["respuesta"] = x["respuesta"] if x["estado"] == "respondida" else None
    out["nota"] = x["nota"] if x["estado"] == "rechazada" else None
    out["validada_por"] = "JPR" if x["estado"] == "respondida" else None
    return out


def _al_dia(x: dict) -> dict:
    """Si la corrida del CFO terminó, su resultado pasa al borrador (JPR lo revisa antes de enviarlo)."""
    if x["estado"] == "en análisis" and x["corrida"] and not x["borrador"]:
        c = A.filas("SELECT estado, resultado, error FROM corridas WHERE id=?", (x["corrida"],))
        if c and c[0]["estado"] != "corriendo":
            txt = c[0]["resultado"] or ("[El CFO no pudo terminar: " + (c[0]["error"] or "sin detalle") + "]")
            with _con() as k:
                k.execute("UPDATE consultas SET borrador=? WHERE id=?", (txt, x["id"]))
            x["borrador"] = txt
    if x["corrida"]:
        c = A.filas("SELECT estado, inicio, fin FROM corridas WHERE id=?", (x["corrida"],))
        x["corrida_estado"] = c[0]["estado"] if c else None
        if c:
            from .abono import estimacion_de
            pasos = A.filas("SELECT tipo, salida FROM pasos WHERE corrida=? AND tipo='estimado'", (x["corrida"],))
            x["reloj"] = {"inicio": c[0]["inicio"], "fin": c[0]["fin"], "estado": c[0]["estado"],
                          "estimacion": estimacion_de({"pasos": pasos, "tarea": "", "inicio": c[0]["inicio"], "fin": c[0]["fin"]})}
    return x


def listar(usuario: str | None = None, para_jpr: bool = False) -> list[dict]:
    q = "SELECT * FROM consultas" + ("" if para_jpr else " WHERE usuario=?") + " ORDER BY id DESC LIMIT 200"
    return [_publica(_al_dia(x), para_jpr) for x in _filas(q, () if para_jpr else (usuario,))]


def leer(cid: int, usuario: str | None = None, para_jpr: bool = False) -> dict | None:
    f = _filas("SELECT * FROM consultas WHERE id=?", (cid,))
    if not f or (not para_jpr and f[0]["usuario"] != usuario):
        return None
    x = _al_dia(f[0])
    p = CARPETA / f"{cid}.json"
    if para_jpr:
        x["pantalla"] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        x["hilo_previo"] = _conversacion(x["hilo"]) if x["hilo"] else []
    else:
        if x["usuario"] == usuario and x["estado"] == "respondida" and not x["leida"]:
            with _con() as k:
                k.execute("UPDATE consultas SET leida=1 WHERE id=?", (cid,))
        x["hilo_previo"] = [{"pregunta": h["pregunta"], "respuesta": h["respuesta"]} for h in _conversacion(x["hilo"])] if x["hilo"] else []
    return _publica(x, para_jpr) | {"hilo_previo": x["hilo_previo"], **({"pantalla": x["pantalla"]} if para_jpr else {})}


def _conversacion(cid: int | None) -> list[dict]:
    """Preguntas y respuestas aprobadas anteriores del mismo hilo (la más vieja primero)."""
    out, vistos = [], set()
    while cid and cid not in vistos:
        vistos.add(cid)
        f = _filas("SELECT id, pregunta, respuesta, estado, hilo, titulo FROM consultas WHERE id=?", (cid,))
        if not f:
            break
        if f[0]["estado"] == "respondida":
            out.append({"consulta": f[0]["id"], "pregunta": f[0]["pregunta"] or f[0]["titulo"], "respuesta": f[0]["respuesta"]})
        cid = f[0]["hilo"]
    return list(reversed(out))


def correr(cid: int, usuario: str) -> int:
    """JPR corre la consulta con el CFO (abono). Lo llama sólo una ruta que exige cfo_local."""
    from . import abono as AB
    x = leer(cid, para_jpr=True)
    if not x:
        raise ValueError("No existe la consulta.")
    if x["estado"] in ("respondida", "rechazada"):
        raise ValueError(f"La consulta ya está {x['estado']}.")
    pan = dict(x.get("pantalla") or {})
    if x["hilo_previo"]:
        pan["conversacion"] = x["hilo_previo"]
    pan["consulta_de"] = {"usuario": x["usuario"], "fecha": x["fecha"], "consulta": cid}
    imagen = None
    if x["imagen"]:
        f = CARPETA / x["imagen"]
        ext = f.suffix.lstrip(".").replace("jpg", "jpeg")
        imagen = f"data:image/{ext};base64," + base64.b64encode(f.read_bytes()).decode()
    tipo = "repregunta" if x["hilo_previo"] else x["tipo"]
    corrida = AB.lanzar_analisis({"tipo": tipo, "pantalla": pan, "pregunta": x["pregunta"], "imagen": imagen,
                                  "puesto": None}, usuario)
    with _con() as c:
        c.execute("UPDATE consultas SET estado='en análisis', corrida=?, borrador=NULL WHERE id=?", (corrida, cid))
    N.historial(usuario, "agentes", "consulta al CFO: corrida", f"#{cid} → corrida {corrida}", cid)
    return corrida


def responder(cid: int, b: dict, usuario: str) -> dict:
    """aprobar (envía la respuesta editada), guardar (sólo el borrador) o rechazar (con nota)."""
    x = leer(cid, para_jpr=True)
    if not x:
        raise ValueError("No existe la consulta.")
    acc = b.get("accion")
    txt = str(b.get("respuesta") or "").strip()
    nota = str(b.get("nota") or "").strip()
    with _con() as c:
        if acc == "guardar":
            c.execute("UPDATE consultas SET borrador=? WHERE id=?", (txt, cid))
        elif acc == "aprobar":
            if not txt:
                raise ValueError("La respuesta está vacía.")
            c.execute("UPDATE consultas SET estado='respondida', respuesta=?, borrador=?, respondio=?, fecha_respuesta=?, leida=0 WHERE id=?",
                      (txt, txt, usuario, A._ahora(), cid))
        elif acc == "rechazar":
            if not nota:
                raise ValueError("Para rechazar hace falta una nota para quien preguntó.")
            c.execute("UPDATE consultas SET estado='rechazada', nota=?, respondio=?, fecha_respuesta=? WHERE id=?", (nota, usuario, A._ahora(), cid))
        else:
            raise ValueError("Acción inválida.")
    if acc != "guardar":
        N.historial(usuario, "agentes", f"consulta al CFO: {acc}", f"#{cid} · {x['titulo']}" + (f" · {nota}" if nota else ""), cid)
    return leer(cid, para_jpr=True)


def contador() -> dict:
    f = _filas("SELECT estado, COUNT(*) n FROM consultas GROUP BY estado")
    d = {r["estado"]: r["n"] for r in f}
    return {"pendiente": d.get("pendiente", 0), "en_analisis": d.get("en análisis", 0)}
