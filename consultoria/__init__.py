"""Consultoría JPR dentro de la plataforma: todos los entregables del proyecto, ordenados por etapa y por tarea.

El contenido NO va dentro de la imagen de Docker: es la carpeta «entregables» del servidor (copia ordenada de
DESAB_ENTREGA_INTEGRAL que arma scripts/armar_consultoria.ps1), montada como sólo lectura en /consultoria.
Para sumar un informe nuevo alcanza con copiarlo en esa carpeta: la plataforma la vuelve a leer sola.

Qué ve cada uno
* El módulo «consultoria» del perfil abre o cierra la sección completa (por defecto, sólo Dirección).
* Dentro, cada carpeta (Gobierno, Etapa 1…4, Transversales, Expedientes, Simuladores, Capacitación…) tiene su lista de
  perfiles que la ven. Dirección ve todo siempre. Quien tiene el módulo en «C» cambia esa lista desde la pantalla.
* Los archivos se sirven sólo si la carpeta es visible para el perfil; los HTML se abren aislados (sandbox) para que
  no puedan usar la sesión de la plataforma.

    GET  /consultoria/api/catalogo          secciones visibles con sus tareas y archivos
    GET  /consultoria/api/texto?ruta=…      conclusiones y notas (.md, .txt, .csv) como texto
    POST /consultoria/api/visibilidad       {seccion, perfiles:[...]}  (módulo en C)
    GET  /consultoria/archivo/<ruta>        el archivo
"""
from __future__ import annotations

import csv
import io
import json
import mimetypes
import os
import pathlib
import re
import time

from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, PlainTextResponse
from starlette.routing import Route

import nucleo as N

TITULO = "Consultoría JPR"
RAIZ = pathlib.Path(os.environ.get("DESAB_CONSULTORIA") or (N.TRABAJO / "consultoria"))
EXT = {".html", ".htm", ".pdf", ".xlsx", ".xlsm", ".csv", ".md", ".txt", ".json", ".docx", ".pptx", ".png", ".jpg", ".svg"}

# Secciones conocidas: carpeta -> (título, bajada, perfiles que la ven por defecto además de Dirección)
SECCIONES = {
    "_raiz": ("Para el Directorio", "Memo de decisión, una página, memoria razonada y qué cambió.", []),
    "01_Gobierno": ("Gobierno del proyecto", "Manual de procedimiento, plan de 4 etapas y 50 tareas, estado, guías del director y pedido de información.", []),
    "02_Etapa1_Descriptivo": ("Etapa 1 · Descriptivo", "¿Qué pasó? Admisibilidad de la información, batería descriptiva, control interno y Reunión N.º 1.", []),
    "03_Etapa2_Diagnostico": ("Etapa 2 · Diagnóstico", "¿Por qué pasó? Rentabilidad, valor, solvencia, organización, fiscal y Reunión N.º 2.", []),
    "04_Etapa3_Predictivo": ("Etapa 3 · Predictivo", "¿Qué es muy probable que pase? Modelos, Monte Carlo, estados proyectados y Reunión N.º 3.", []),
    "05_Etapa4_Prescriptivo": ("Etapa 4 · Prescriptivo", "¿Qué proponemos? Costo de capital, valuación, decisiones, hoja de ruta, informe integral y Reunión N.º 4.", []),
    "06_Transversales": ("Trabajos transversales", "Resultado repetible, motor de mix, lista de precios por plazo, presupuesto EJ27, reporting mensual y otros.", []),
    "07_Expedientes": ("Expedientes y conclusiones", "Los cuatro expedientes y las conclusiones aprobadas de cada tarea.", []),
    "08_Simuladores": ("Simuladores", "Scoring de clientes, simulador de precios e ICV, tablero de familias.", []),
    "10_Capacitacion": ("Capacitación", "Programa de Dirección Financiera para el dueño.", []),
    "11_Biblioteca_y_Normativa": ("Biblioteca y normativa", "Fichas de fundamento por tarea y normativa BCRA y CNV.", []),
    "12_Accesos_y_Seguridad": ("Accesos y seguridad", "Matriz de accesos por gerencia y procedimiento de altas y bajas.", ["SIS"]),
}
ETAPA_DE = {"02_Etapa1_Descriptivo": 1, "03_Etapa2_Diagnostico": 2, "04_Etapa3_Predictivo": 3, "05_Etapa4_Prescriptivo": 4}
_TID = re.compile(r"^(\d{1,2}\.\d{1,2})[_ ]")


def _con():
    c = N.sqlite("consultoria")
    c.execute("CREATE TABLE IF NOT EXISTS visibilidad(seccion TEXT PRIMARY KEY, perfiles TEXT, modificado TEXT, por TEXT)")
    return c


def _visibilidad() -> dict:
    with _con() as c:
        guard = {r[0]: json.loads(r[1] or "[]") for r in c.execute("SELECT seccion, perfiles FROM visibilidad")}
    return {s: guard.get(s, SECCIONES.get(s, ("", "", []))[2]) for s in _secciones_presentes()} | guard


def _perfil(request) -> str:
    f = getattr(request.state, "fila", None) or {}
    return f.get("perfil") or ("DIR" if getattr(request.state, "permisos", {}).get("usuarios") == "C" else "")


def _ve(request, seccion, vis=None) -> bool:
    p = _perfil(request)
    if p == "DIR" or (getattr(request.state, "fila", None) is None):   # Dirección y la PC de desarrollo ven todo
        return True
    return p in (vis or _visibilidad()).get(seccion, [])


def _secciones_presentes():
    if not RAIZ.exists():
        return []
    out = [d.name for d in sorted(RAIZ.iterdir()) if d.is_dir() and not d.name.startswith((".", "_"))]
    if any(f.is_file() and f.suffix.lower() in EXT for f in RAIZ.iterdir()):
        out.insert(0, "_raiz")
    return out


def _seccion_de(rel: pathlib.PurePosixPath) -> str:
    return rel.parts[0] if len(rel.parts) > 1 else "_raiz"


# ------------------------------------------------------------------ catálogo (se rearma si cambia la carpeta)
_cache = {"t": 0.0, "firma": None, "cat": None}


def _firma():
    try:
        return tuple((d.name, d.stat().st_mtime) for d in RAIZ.iterdir())
    except FileNotFoundError:
        return None


def _tareas() -> dict:
    p = RAIZ / "01_Gobierno" / "plan_y_registro" / "tareas.json"
    est = RAIZ / "01_Gobierno" / "plan_y_registro" / "estado_tareas.csv"
    out = {}
    try:
        for t in json.loads(p.read_text(encoding="utf-8")):
            out[t["id"]] = {"id": t["id"], "etapa": t.get("etapa"), "nombre": t.get("nombre"), "entregable": t.get("entregable"),
                            "objetivo": t.get("objetivo")}
    except Exception:
        pass
    try:
        for r in csv.DictReader(io.StringIO(est.read_text(encoding="utf-8-sig")), delimiter=";"):
            out.setdefault(r["tarea"], {"id": r["tarea"], "nombre": r.get("nombre")}).update(estado=r.get("estado"), fecha_estado=r.get("fecha_estado"))
    except Exception:
        pass
    return out


def _titulo_archivo(f: pathlib.Path) -> str:
    n = _TID.sub("", f.stem).replace("_", " ").strip()
    return (n[:1].upper() + n[1:]) if n else f.stem


def _catalogo():
    firma = _firma()
    if _cache["cat"] is not None and firma == _cache["firma"] and time.time() - _cache["t"] < 300:
        return _cache["cat"]
    tareas = _tareas()
    concl = {}
    cdir = RAIZ / "07_Expedientes" / "conclusiones_por_tarea"
    if cdir.exists():
        concl = {f.stem: f.relative_to(RAIZ).as_posix() for f in cdir.glob("*.md") if _TID.match(f.stem + "_")}
    secciones = []
    for s in _secciones_presentes():
        base = RAIZ if s == "_raiz" else RAIZ / s
        it = base.iterdir() if s == "_raiz" else base.rglob("*")
        archivos = []
        for f in sorted(it):
            if not f.is_file() or f.suffix.lower() not in EXT or f.name.startswith(("~$", ".")) or "__pycache__" in f.parts:
                continue
            rel = f.relative_to(RAIZ).as_posix()
            sub = f.parent.relative_to(base).as_posix() if s != "_raiz" else ""
            m = _TID.match(f.name)
            archivos.append({"ruta": rel, "nombre": f.name, "titulo": _titulo_archivo(f), "ext": f.suffix.lower()[1:],
                             "kb": round(f.stat().st_size / 1024), "carpeta": "" if sub == "." else sub, "tarea": m.group(1) if m else None})
        tit, baj, _ = SECCIONES.get(s, (s.replace("_", " "), "", []))
        sec = {"id": s, "titulo": tit, "bajada": baj, "archivos": archivos}
        if s in ETAPA_DE:
            e = ETAPA_DE[s]
            ids = sorted({a["tarea"] for a in archivos if a["tarea"]} | {k for k, t in tareas.items() if t.get("etapa") == e},
                         key=lambda x: tuple(int(p) for p in x.split(".")))
            sec["tareas"] = [{**tareas.get(i, {"id": i, "nombre": ""}), "conclusion": concl.get(i),
                              "archivos": [a["ruta"] for a in archivos if a["tarea"] == i]} for i in ids if i.split(".")[0] == str(e)]
        secciones.append(sec)
    _cache.update(t=time.time(), firma=firma, cat=secciones)
    return secciones


# ------------------------------------------------------------------ rutas
def _ruta_segura(rel: str) -> pathlib.Path | None:
    try:
        p = (RAIZ / rel).resolve()
        p.relative_to(RAIZ.resolve())
    except Exception:
        return None
    return p if p.is_file() else None


async def api_catalogo(request: Request):
    if not RAIZ.exists():
        return N.ok(secciones=[], vacio=True, carpeta=str(RAIZ), puede_editar=N.edita(request))
    vis = _visibilidad()
    cat = [s for s in _catalogo() if _ve(request, s["id"], vis)]
    puede = N.edita(request)
    from acceso import perfiles
    return N.ok(secciones=cat, visibilidad=vis if puede else None, perfiles={k: v["nombre"] for k, v in perfiles().items()} if puede else None,
                puede_editar=puede)


async def api_texto(request: Request):
    rel = request.query_params.get("ruta") or ""
    p = _ruta_segura(rel)
    if not p or p.suffix.lower() not in (".md", ".txt", ".csv", ".json"):
        return JSONResponse({"error": "No existe ese archivo."}, status_code=404)
    if not _ve(request, _seccion_de(pathlib.PurePosixPath(rel))):
        return JSONResponse({"error": "Esta carpeta no está habilitada para tu perfil."}, status_code=403)
    return PlainTextResponse(p.read_text(encoding="utf-8", errors="replace")[:400_000])


async def api_visibilidad(request: Request):
    if not N.edita(request):
        return N.solo_lectura()
    b = await request.json()
    s = b.get("seccion")
    if s not in _secciones_presentes():
        return JSONResponse({"error": "Sección inexistente."}, status_code=400)
    from acceso import perfiles
    pf = [p for p in (b.get("perfiles") or []) if p in perfiles() and p != "DIR"]
    with _con() as c:
        c.execute("INSERT OR REPLACE INTO visibilidad VALUES(?,?,datetime('now','localtime'),?)", (s, json.dumps(pf), N.usuario(request)))
    N.historial(N.usuario(request), "consultoria", "visibilidad", ", ".join(pf) or "sólo Dirección", s)
    return N.ok(seccion=s, perfiles=pf)


async def archivo(request: Request):
    rel = request.path_params["ruta"]
    p = _ruta_segura(rel)
    if not p:
        return JSONResponse({"error": "No existe ese archivo."}, status_code=404)
    if not _ve(request, _seccion_de(pathlib.PurePosixPath(rel))):
        return JSONResponse({"error": "Esta carpeta no está habilitada para tu perfil."}, status_code=403)
    tipo = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
    h = {"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff"}
    if p.suffix.lower() in (".html", ".htm", ".svg"):
        # aislado: el informe corre en un origen propio y no puede usar la sesión de la plataforma
        h["Content-Security-Policy"] = "sandbox allow-scripts allow-popups allow-popups-to-escape-sandbox allow-modals allow-downloads allow-forms"
    disp = "inline" if p.suffix.lower() in (".html", ".htm", ".pdf", ".png", ".jpg", ".svg", ".txt", ".md", ".csv", ".json") else "attachment"
    return FileResponse(p, media_type=tipo, headers=h, content_disposition_type=disp, filename=p.name)


def rutas():
    _con().close()
    return [Route("/consultoria/api/catalogo", api_catalogo), Route("/consultoria/api/texto", api_texto),
            Route("/consultoria/api/visibilidad", api_visibilidad, methods=["POST"]),
            Route("/consultoria/archivo/{ruta:path}", archivo)]
