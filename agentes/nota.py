"""La respuesta del CFO digital como nota editorial (estilo The Economist) con razonamiento por partes.

El puesto no escribe prosa libre: entrega un JSON («nota») que el código valida y el Tablero dibuja (pentagono/web/nota.js):

    titular        afirma la conclusión («Granos destruye valor porque cada liquidación cuesta más de lo que deja»)
    bajada         1–2 oraciones con la cifra clave y su período
    piezas         la pregunta partida en preguntas chicas: cada una con dato, fórmula con valores y lectura
    composicion    cómo se componen las piezas en la respuesta general
    graficos       ≥ 3 (≥ 1 en un dato puntual): tipo, porqué, datos y «op» por marca; «hijo» abre el detalle (drill)
    propuestas     evitar (qué se debió hacer para no quedar negativo) y potenciar (qué se debió potenciar)
    conclusiones   cortas y claras

El modelo trae los datos con las herramientas; el formato lo controla validar(): si algo falta o una cascada no cierra,
devuelve la lista de errores y el puesto corrige y vuelve a entregar (sin reescribir la prosa en el chat).
"""
from __future__ import annotations

import json
import re

TIPOS = ("barras", "cascada", "lineas", "dispersion", "flujograma", "infografia", "cintas")
VERSION = 1
FALTA = re.compile(r"no (tengo|tenemos|hay|está|esta|figura|encontr\w*) (el |los |la |las |ese |este )?(dato|datos|informaci)|falta(n)? (el |los )?dato|sin (el )?dato|dato no disponible")

# lo que lee el modelo (una sola vez, en la instrucción del puesto): corto a propósito
INSTRUCCION = """## Formato de la respuesta: una NOTA (JSON) que el Tablero dibuja como una nota de The Economist
No escribas la respuesta en prosa: entregala con `{entregar}` como un objeto JSON con estas claves (castellano rioplatense):
- `titular`: AFIRMA la conclusión con su cifra, en 120 caracteres como máximo («La caja no alcanza en marzo porque los cobros llegan 40 días después de los pagos»), nunca «Análisis de…».
- `bajada`: 1–2 oraciones con la cifra clave y su período. `seccion`: el área (Granos, Caja, Comercial…).
- `piezas`: la pregunta partida en 3 a 6 preguntas chicas, en orden de razonamiento. Cada una:
  `{{"pregunta","dato","formula","lectura","fuente","grafico"}}`: `dato` = cifras con unidad y período (de una herramienta); `fuente` = de dónde
  sale (herramienta, o tabla de Clarion y período, o cuenta del mayor, o libro y página); `formula` = la cuenta
  CON LOS VALORES («12,4 M ÷ 365 × 105 días = 3,57 M»); `lectura` = qué significa, en una o dos oraciones; `grafico` = id del gráfico que la muestra (opcional).
- `composicion`: un párrafo que compone las piezas en la respuesta general (cómo la pieza 1 + la 2 + … llevan a la conclusión).
- `graficos`: AL MENOS 3 de nivel superior (1 si es un dato puntual), y al menos uno con drill. Cada uno:
  `{{"id","tipo","titulo","sub","porque","fuente", …datos}}`. `sub` = unidad y período («M USD, 12 meses a oct-26»); `porque` = UNA oración:
  por qué se muestra y cómo justifica la respuesta. Elegí el tipo por lo que querés mostrar:
  · `cascada` (composición o puente): `"pasos":[{{"nombre","valor","op","total":true|false,"hijo"}}]` — los totales deben cerrar con la suma de los pasos.
  · `barras` (comparar): `"categorias":[…],"series":[{{"nombre","valores":[…],"ops":[…],"hijos":[…]}}]`.
  · `lineas` (serie en el tiempo): `"x":[…],"series":[{{"nombre","valores":[…],"ops":[…]}}],"hijos":[…]` (hijos por punto de x).
  · `dispersion` (relación): `"puntos":[{{"x","y","nombre","op","hijo","especial"}}],"ejeX","ejeY"`.
  · `flujograma` (cómo se llega a un número): `"nodos":[{{"id","texto","valor","op","clase":"dato|calculo|resultado","hijo"}}],"enlaces":[{{"de","a","texto"}}]`.
  · `infografia` (pocas cifras grandes, una proporción): `"cifras":[{{"valor","unidad","texto","op","hijo","especial"}}]`.
  · `cintas` (de dónde viene y a dónde va un monto): `"flujos":[{{"de","a","valor","op","hijo"}}]`.
  Una marca puede llevar su propia `"fuente"` (se ve en el globo) si no es la del gráfico.
  Comunes: `"unidad"` (« M», « USD/t», « %»), `"dec"`. **Cada marca lleva `op`** = la cuenta que muestra el globo («3,57 M × 4,97 % = 0,18 M»).
  `hijo` = id de otro gráfico de la lista con el detalle de esa marca (drill-down; el hijo no cuenta entre los 3). `"especial": true` = la propuesta o la meta (verde).
- `propuestas`: `{{"evitar":[…],"potenciar":[…]}}`, cada una `{{"accion","quien","cuando","efecto","op"}}` con el efecto en EVA o caja y su cuenta.
  `evitar` = qué se debería haber hecho para no tener una posición negativa; `potenciar` = qué se debería haber potenciado para que fuera aún más positiva.
- `conclusiones`: 3 a 5 frases cortas. `fuentes`: herramientas, libro y página, normas.
- `busquedas` (obligatoria si algo falta): `[{{"donde","que","resultado"}}]`, dónde buscaste un dato que no apareció (tablas de Clarion, herramientas, RAG).
**Búsqueda obligatoria**: si a una pieza le falta un dato, BUSCALO antes de responder, en este orden: 1) tus herramientas; 2) Clarion completo
(`clarion_buscar` → `clarion_describir` → `clarion_consultar`; ahí están todas las aplicaciones del ERP: comprobantes, mayor, stock, granos,
cheques, certificados); 3) la base de conocimiento (`conocimiento_jpr`, `legislacion_*`, `api_tablero` con los informes de la plataforma).
Sólo después de buscar podés decir que no está, y entonces va en `busquedas` con dónde buscaste y qué haría falta. Nunca inventes.
Reglas: toda cifra sale de una herramienta o de una cuenta mostrada; cifras con unidad y período; sin markdown dentro de los textos salvo
links [pantalla](#/ruta). No repitas la nota en tu mensaje final: si `{entregar}` devuelve errores, corregí sólo eso y volvé a entregar."""


class NotaInvalida(ValueError):
    pass


def _txt(x) -> str:
    return str(x).strip() if x is not None else ""


def _num(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    if isinstance(x, str):
        try:
            return float(x.replace("−", "-").replace(",", "."))
        except ValueError:
            return None
    return None


def marcas(g: dict) -> list[tuple[str, dict]]:
    """Cada marca del gráfico como (etiqueta, {op, hijo}) para controlar op y drill."""
    t, out = g.get("tipo"), []
    if t == "cascada":
        out = [(_txt(p.get("nombre")), p) for p in g.get("pasos") or []]
    elif t == "barras":
        for s in g.get("series") or []:
            ops, hijos = s.get("ops") or [], s.get("hijos") or []
            for i, c in enumerate(g.get("categorias") or []):
                out.append((f"{c} · {s.get('nombre', '')}", {"op": ops[i] if i < len(ops) else None, "hijo": hijos[i] if i < len(hijos) else None}))
    elif t == "lineas":
        hijos = g.get("hijos") or []
        for s in g.get("series") or []:
            ops = s.get("ops") or []
            for i, x in enumerate(g.get("x") or []):
                if i < len(s.get("valores") or []) and (s["valores"][i] is not None):
                    out.append((f"{s.get('nombre', '')} · {x}", {"op": ops[i] if i < len(ops) else None, "hijo": hijos[i] if i < len(hijos) else None}))
    elif t == "dispersion":
        out = [(_txt(p.get("nombre")), p) for p in g.get("puntos") or []]
    elif t == "flujograma":
        out = [(_txt(n.get("texto") or n.get("id")), n) for n in g.get("nodos") or []]
    elif t == "infografia":
        out = [(_txt(c.get("texto")), c) for c in g.get("cifras") or []]
    elif t == "cintas":
        out = [(f"{f.get('de')} → {f.get('a')}", f) for f in g.get("flujos") or []]
    return out


def _datos(g: dict, err: list, gid: str):
    t = g.get("tipo")
    if t == "cascada":
        pasos = g.get("pasos") or []
        if len(pasos) < 2:
            err.append(f"{gid}: la cascada necesita al menos 2 pasos.")
        acc, hubo = 0.0, False
        for p in pasos:
            v = _num(p.get("valor"))
            if v is None:
                err.append(f"{gid}: el paso «{p.get('nombre')}» no tiene valor numérico.")
                continue
            p["valor"] = v
            if p.get("total"):
                if hubo and abs(v - acc) > max(0.011 * max(abs(acc), abs(v)), 0.006):
                    err.append(f"{gid}: el total «{p.get('nombre')}» = {v:g} no cierra con la suma de los pasos = {acc:g}.")
                acc = v
            else:
                acc += v
            hubo = True
    elif t == "barras":
        cats = g.get("categorias") or []
        if not cats or not g.get("series"):
            err.append(f"{gid}: barras sin categorías o sin series.")
        for s in g.get("series") or []:
            vals = s.get("valores") or []
            if len(vals) != len(cats):
                err.append(f"{gid}: la serie «{s.get('nombre')}» tiene {len(vals)} valores para {len(cats)} categorías.")
            s["valores"] = [_num(v) for v in vals]
    elif t == "lineas":
        xs = g.get("x") or []
        if len(xs) < 2 or not g.get("series"):
            err.append(f"{gid}: líneas necesita al menos 2 puntos en x y una serie.")
        for s in g.get("series") or []:
            if len(s.get("valores") or []) != len(xs):
                err.append(f"{gid}: la serie «{s.get('nombre')}» no tiene un valor por cada x.")
            s["valores"] = [_num(v) for v in s.get("valores") or []]
    elif t == "dispersion":
        for p in g.get("puntos") or []:
            p["x"], p["y"] = _num(p.get("x")), _num(p.get("y"))
            if p["x"] is None or p["y"] is None:
                err.append(f"{gid}: el punto «{p.get('nombre')}» no tiene x e y numéricos.")
        if len(g.get("puntos") or []) < 3:
            err.append(f"{gid}: la dispersión necesita al menos 3 puntos.")
    elif t == "flujograma":
        ids = {n.get("id") for n in g.get("nodos") or []}
        if len(ids) < 2:
            err.append(f"{gid}: el flujograma necesita al menos 2 nodos con id.")
        for e in g.get("enlaces") or []:
            if e.get("de") not in ids or e.get("a") not in ids:
                err.append(f"{gid}: el enlace {e.get('de')} → {e.get('a')} apunta a un nodo que no existe.")
    elif t == "infografia":
        if not g.get("cifras"):
            err.append(f"{gid}: la infografía no tiene cifras.")
    elif t == "cintas":
        for f in g.get("flujos") or []:
            f["valor"] = _num(f.get("valor"))
            if f["valor"] is None or f["valor"] < 0:
                err.append(f"{gid}: el flujo {f.get('de')} → {f.get('a')} necesita un valor positivo.")
        if len(g.get("flujos") or []) < 2:
            err.append(f"{gid}: las cintas necesitan al menos 2 flujos.")


def validar(n, dificultad: int = 5) -> tuple[dict, list[str]]:
    """→ (nota normalizada, errores). Sin errores la nota se puede entregar."""
    if isinstance(n, str):
        try:
            n = json.loads(n)
        except ValueError as e:
            return {}, [f"La nota no es JSON válido: {e}"]
    if not isinstance(n, dict):
        return {}, ["La nota tiene que ser un objeto JSON."]
    err: list[str] = []
    for k in ("titular", "bajada", "composicion"):
        if not _txt(n.get(k)):
            err.append(f"Falta «{k}».")
    if len(_txt(n.get("titular"))) > 120:
        err.append(f"El titular tiene {len(_txt(n.get('titular')))} caracteres: dejalo en 120 como máximo (la cifra clave va en la bajada).")
    if re.match(r"^(an[aá]lisis|informe|respuesta|resumen)\b", _txt(n.get("titular")), re.I):
        err.append("El titular tiene que afirmar la conclusión, no nombrar el tema.")
    piezas = n.get("piezas") or []
    minp = 1 if dificultad <= 2 else 2
    if len(piezas) < minp:
        err.append(f"Hacen falta al menos {minp} piezas de razonamiento.")
    for i, p in enumerate(piezas, 1):
        for k in ("pregunta", "dato", "formula", "lectura", "fuente"):
            if not _txt(p.get(k)):
                err.append(f"Pieza {i}: falta «{k}».")
    gs = n.get("graficos") or []
    ids = [g.get("id") for g in gs]
    if len(set(ids)) != len(ids) or any(not i for i in ids):
        err.append("Cada gráfico necesita un «id» único.")
    por_id = {g.get("id"): g for g in gs}
    hijos = set()
    for g in gs:
        gid = g.get("id") or "?"
        if g.get("tipo") not in TIPOS:
            err.append(f"{gid}: tipo «{g.get('tipo')}» desconocido (usá {', '.join(TIPOS)}).")
            continue
        for k in ("titulo", "sub", "porque"):
            if not _txt(g.get(k)):
                err.append(f"{gid}: falta «{k}».")
        _datos(g, err, gid)
        ms = marcas(g)
        sin_op = [e for e, m in ms if not _txt(m.get("op"))]
        if sin_op:
            err.append(f"{gid}: {len(sin_op)} marca(s) sin «op» (la cuenta del globo): {', '.join(sin_op[:4])}.")
        for e, m in ms:
            h = m.get("hijo")
            if h:
                if h not in por_id:
                    err.append(f"{gid}: la marca «{e}» abre «{h}», que no está en graficos.")
                elif h == gid:
                    err.append(f"{gid}: la marca «{e}» se abre a sí misma.")
                hijos.add(h)
    en_piezas = {p.get("grafico") for p in piezas if p.get("grafico")}
    raiz = [g for g in gs if g.get("id") not in hijos or g.get("id") in en_piezas]   # un gráfico citado por una pieza va en el cuerpo aunque otro lo abra
    ming = 1 if dificultad <= 2 else 3
    if len(raiz) < ming:
        err.append(f"Hacen falta al menos {ming} gráficos de nivel superior (sin contar los del drill); hay {len(raiz)}.")
    if dificultad > 2 and not hijos:
        err.append("Ningún gráfico tiene drill: poné «hijo» en al menos una marca, apuntando a un gráfico con el detalle.")
    for p in piezas:
        if p.get("grafico") and p["grafico"] not in por_id:
            err.append(f"La pieza «{_txt(p.get('pregunta'))[:40]}» apunta al gráfico «{p['grafico']}», que no existe.")
    pr = n.get("propuestas") or {}
    for k, nombre in (("evitar", "qué se debió hacer para no quedar negativo"), ("potenciar", "qué se debió potenciar")):
        lst = pr.get(k) or []
        if not lst:
            err.append(f"Faltan propuestas «{k}» ({nombre}).")
        for i, x in enumerate(lst, 1):
            if not _txt(x.get("accion")) or not _txt(x.get("efecto")):
                err.append(f"Propuesta {k} {i}: falta «accion» o «efecto».")
    todo = json.dumps({k: v for k, v in n.items() if k != "busquedas"}, ensure_ascii=False).lower()
    if FALTA.search(todo) and not [b for b in n.get("busquedas") or [] if _txt((b or {}).get("donde"))]:
        err.append("La nota dice que falta un dato pero no trae «busquedas» (dónde lo buscaste: tablas de Clarion, herramientas, RAG). "
                   "Buscalo con clarion_buscar / clarion_consultar / conocimiento_jpr y, si de verdad no está, anotá dónde buscaste.")
    if not [c for c in n.get("conclusiones") or [] if _txt(c)]:
        err.append("Faltan «conclusiones».")
    n["nota"] = VERSION
    return n, err


VALLA = "```nota"


def a_texto(n: dict) -> str:
    """Cómo se guarda en la corrida: el JSON en un bloque ```nota (el Tablero lo detecta y lo dibuja)."""
    return f"{VALLA}\n{json.dumps(n, ensure_ascii=False, separators=(',', ':'))}\n```"


def extraer(texto: str) -> tuple[dict | None, str]:
    """De un resultado guardado → (nota, resto del texto). Acepta el bloque ```nota o un JSON suelto con «titular» y «piezas»."""
    t = texto or ""
    m = re.search(r"```nota\s*\n(.*?)\n```", t, re.S)
    if m:
        try:
            return json.loads(m.group(1)), (t[:m.start()] + t[m.end():]).strip()
        except ValueError:
            return None, t
    s = t.strip()
    if s.startswith("{") and '"titular"' in s:
        try:
            return json.loads(s), ""
        except ValueError:
            pass
    return None, t


def a_markdown(n: dict) -> str:
    """Versión en texto (para quien no tenga el Tablero: correo, terminal, PDF)."""
    L = [f"## {n.get('titular', '')}", f"*{n.get('bajada', '')}*", ""]
    for i, p in enumerate(n.get("piezas") or [], 1):
        L += [f"**{i}. {p.get('pregunta', '')}**", f"- Dato: {p.get('dato', '')}", f"- Cuenta: {p.get('formula', '')}", f"- Lectura: {p.get('lectura', '')}", ""]
    L += [n.get("composicion", ""), ""]
    pr = n.get("propuestas") or {}
    for k, t in (("evitar", "Qué se debería haber hecho para no quedar negativo"), ("potenciar", "Qué se debería haber potenciado")):
        L += [f"**{t}**"] + [f"- {x.get('accion', '')} ({x.get('quien', '')}, {x.get('cuando', '')}): {x.get('efecto', '')}" for x in pr.get(k) or []] + [""]
    L += ["**Conclusiones**"] + [f"- {c}" for c in n.get("conclusiones") or []]
    return "\n".join(L)
