"""Índice del buscador del Tablero: qué trae cada pantalla, para buscar por contenido y no sólo por el nombre del menú.

    python -m pentagono.indice_busqueda     -> pentagono/web/indice_busqueda.json

Para cada ruta junta los textos visibles que están en el código: título y bajada del encabezado (encab), títulos y subtítulos de
cada gráfico (graf / G.*), títulos h1–h3 y los «sobre» de sección. La ruta se asocia a la función que la dibuja:
  · app.js: RUTAS = [['id', 'Título', vX]] → cuerpo de la función vX;
  · módulos (RUTAS_EXTRA): si el archivo registra una sola ruta, todo el archivo; si registra varias, el cuerpo de su función;
  · window.PV.vPlan, window.SP.vSpread, …: la función con ese nombre en cualquier módulo.
El navegador suma, además, lo que ve en cada pantalla que se abre (se aprende al usarla). Volver a correrlo tras agregar pantallas.
"""
from __future__ import annotations

import json
import pathlib
import re

WEB = pathlib.Path(__file__).parent / "web"
SALIDA = WEB / "indice_busqueda.json"
OMITIR = {"graf.js", "nota.js"}

RE_RUTA = re.compile(r"\[\s*'([\w/-]*)'\s*,\s*'([^']+)'\s*,\s*(?:\(?app(?:\s*,\s*ctx)?\)?\s*=>\s*)?([\w.]+)")
RE_FUN = re.compile(r"^([ \t]*)(?:async\s+)?function\s+(\w+)\s*\(", re.M)
STR = r"('(?:[^'\\]|\\.)*'|`(?:[^`\\]|\\.)*`|\"(?:[^\"\\]|\\.)*\")"
RE_GRAF = re.compile(r"graf\(\s*" + STR + r"\s*,\s*" + STR + r"(?:\s*,\s*" + STR + r")?")
RE_ENCAB = re.compile(r"encab\(\s*" + STR + r"\s*,\s*" + STR + r"(?:\s*,\s*" + STR + r")?")
RE_H = re.compile(r"<h[1-3][^>]*>(.*?)</h[1-3]>", re.S)
RE_SOBRE = re.compile(r"class=\"(?:sobre|tit2|ed-sec|sec)\"[^>]*>([^<]{4,120})<")
RE_MEDIDA = re.compile(r"medida:\s*" + STR)


def limpiar(s: str) -> str:
    s = s.strip()
    if s[:1] in "'\"`":
        s = s[1:-1]
    for _ in range(6):                                   # ${…} anidados, de adentro hacia afuera
        s2 = re.sub(r"\$\{[^{}]*\}", " ", s)
        if s2 == s:
            break
        s = s2
    s = re.sub(r"<[^>]+>", " ", s)
    s = s.replace("&amp;", "&").replace("&nbsp;", " ").replace("\\'", "'").replace("\\n", " ")
    s = re.sub(r"\s+", " ", s).strip(" ·:–-,;")
    return s


def textos(cuerpo: str) -> list[str]:
    out = []
    for rx, grupos in ((RE_ENCAB, (2, 3)), (RE_GRAF, (2, 3)), (RE_MEDIDA, (1,))):
        for m in rx.finditer(cuerpo):
            for g in grupos:
                if m.group(g):
                    out.append(limpiar(m.group(g)))
    out += [limpiar(m.group(1)) for m in RE_H.finditer(cuerpo)]
    out += [limpiar(m.group(1)) for m in RE_SOBRE.finditer(cuerpo)]
    vistos, res = set(), []
    for t in out:
        k = t.lower()
        if len(t) < 4 or k in vistos or not re.search(r"[A-Za-zÁÉÍÓÚáéíóúñÑ]{3}", t):
            continue
        vistos.add(k)
        res.append(t[:220])
    return res[:80]


def funciones(src: str) -> dict[str, str]:
    """nombre → cuerpo (hasta la próxima función con la misma sangría o menos)."""
    ms = list(RE_FUN.finditer(src))
    out = {}
    for i, m in enumerate(ms):
        ind = len(m.group(1).expandtabs(2))
        fin = len(src)
        for n in ms[i + 1:]:
            if len(n.group(1).expandtabs(2)) <= ind:
                fin = n.start()
                break
        out.setdefault(m.group(2), src[m.start():fin])
    return out


def generar() -> dict:
    fuentes = {p.name: p.read_text(encoding="utf-8", errors="replace") for p in sorted(WEB.glob("*.js")) if p.name not in OMITIR}
    funs = {}
    for src in fuentes.values():
        for k, v in funciones(src).items():
            funs.setdefault(k, v)
    idx = {}
    for nombre, src in fuentes.items():
        locales = funciones(src)
        propias = [m for m in RE_RUTA.finditer(src) if re.fullmatch(r"(|[a-z][a-z0-9/-]{2,})", m.group(1))]
        unica = nombre != "app.js" and len({m.group(1) for m in propias}) == 1
        for m in propias:
            rid, tit, fn = m.group(1), m.group(2), m.group(3).split(".")[-1]
            if rid.startswith("m/"):
                continue
            cuerpo = src if unica else (locales.get(fn) or funs.get(fn, ""))
            t = textos(cuerpo) if cuerpo else []
            if t or rid not in idx:
                prev = idx.get(rid, {"t": tit, "c": []})
                prev["c"] = list(dict.fromkeys(prev["c"] + t))[:80]
                idx[rid] = prev
    d = {"generado": __import__("datetime").datetime.now().isoformat(timespec="seconds"), "rutas": idx}
    SALIDA.write_text(json.dumps(d, ensure_ascii=False, indent=0), encoding="utf-8")
    return d


if __name__ == "__main__":
    d = generar()
    con = sum(1 for v in d["rutas"].values() if v["c"])
    print(f"{len(d['rutas'])} rutas, {con} con contenido, {sum(len(v['c']) for v in d['rutas'].values())} textos → {SALIDA}")
