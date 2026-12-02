"""Guía de exposición a la Dirección · Tablero de la Dirección (Pentágono del Valor) · DESAB.

Arma, cada mes, la guía que sigue el expositor junto a cada gráfico del tablero (/pentagono/). Tiene un capítulo por gráfico, en el
orden de exposición. Cada capítulo trae qué muestra, la cifra con su fórmula, período y base, la lectura económica, la causa, qué
decirle a la Dirección y qué decisión pide. Después vienen el análisis integral (valor, liquidez–rentabilidad–solvencia, riesgo,
gobierno) y el procedimiento de cierre mensual del reporting.

Uso (desde la carpeta de la plataforma):
    python -m pentagono.guia                      # mes de referencia automático (último con costo propio cargado)
    python -m pentagono.guia --mes 2026-09        # mes de referencia elegido
    python -m pentagono.guia --base http://127.0.0.1:8796   # además lee la caja diaria de una instancia que esté corriendo
    python -m pentagono.guia --sin-pdf

Fuentes (sólo lectura): pentagono/datos/serie.json · rentabilidad.serie() y unidades() · pentagono.resultados.leer() ·
pentagono.estado_cierre() · estados RT 54 de la app de cierre (proxy _cierre_get) · /api/tesoreria/directo (opcional).
Salida: pentagono/informes/guia_exposicion_AAAA-MM.html (+ .pdf con Chrome o Edge).
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import os
import pathlib
import shutil
import subprocess
import sys
import urllib.request

AQUI = pathlib.Path(__file__).parent
RAIZ = AQUI.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

# Cifras de análisis puntuales que no salen de la serie mensual. Cada una con su fecha de medición y su fuente: si se rehace el
# análisis de origen, se actualiza acá (y la guía lo dice).
SUPUESTOS = {
    "corteva_compras": (0.29, "29 % de las compras EJ26 (FC + LI + ND − NC del grupo Corteva, 31,7 M USD), medido el 21/10/2026"),
    "caja_minima": (2.95, "caja mínima operativa 2,95 M USD (Tesorería, foto del 07/11/2026)"),
    "disponible_foto": (2.01, "disponible en bancos 2,01 M USD en la foto del 07/11/2026 (Tesorería, método causal v3)"),
    "techo_deuda": (3.2, "techo de deuda bancaria 3,2 M USD para calificación BB+ (D/V 20 %), corrida oficial del 30/10/2026"),
    "granos_equilibrio": (9.1, "comisión de equilibrio de Granos con las t de EJ26: 9,1 USD/t con su estructura completa (1,03 M) y 6,6 con lo evitable (0,69 M); hoy 3,4 (causas, 27/11/2026)"),
    "recargo_plazo": ("WACC × días ÷ 365 + mora × 23 %", "recargo por plazo del cotizador (22/10/2026)"),
}

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
MES3 = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

# paleta del tablero (regla 13: blanco, grises esfumados, azules que resaltan, verde para lo especial; sin dorado ni celeste)
AZUL, AZUL2, AZUL3, GRIS, GRIS2, VERDE, ROJO, TINTA = "#1F4E79", "#2E6DA4", "#8FAFCF", "#9AA0A6", "#D5D9DE", "#2E7D4F", "#B3261E", "#1D2329"


# ------------------------------------------------------------------ formato
def esc(s) -> str:
    return html.escape(str(s), quote=True)


def _n(v: float, d: int = 2) -> str:
    s = f"{abs(v):,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return ("−" if v < 0 and round(abs(v), d) != 0 else "") + s


def mu(v, d=2) -> str:          # millones de USD
    return "s/d" if v is None else _n(v, d) + " M USD"


def pc(v, d=1) -> str:          # porcentaje
    return "s/d" if v is None else _n(v * 100, d) + " %"


def pp(v, d=2) -> str:          # puntos porcentuales
    return "s/d" if v is None else ("+" if v > 0 else "") + _n(v * 100, d) + " pp"


def dias(v, d=1) -> str:
    return "s/d" if v is None else _n(v, d) + " días"


def x_(v, d=2) -> str:
    return "s/d" if v is None else _n(v, d)


def mes_l(ym: str) -> str:
    return f"{MESES[int(ym[5:7]) - 1]} de {ym[:4]}"


def Mes_l(ym: str) -> str:
    t = mes_l(ym)
    return t[:1].upper() + t[1:]


def mes_c(ym: str) -> str:
    return f"{MES3[int(ym[5:7]) - 1]}-{ym[2:4]}"


def suma_mes(ym: str, k: int) -> str:
    y, m = int(ym[:4]), int(ym[5:7]) - 1 + k
    return f"{y + m // 12}-{m % 12 + 1:02d}"


def ej_de(ym: str) -> int:
    return int(ym[:4]) + (1 if int(ym[5:7]) >= 7 else 0)


def ej_l(e: int) -> str:
    return f"EJ{str(e)[2:]} (julio {e - 1} – junio {e})"


def sg(v, pos="sube", neg="baja"):
    return pos if (v or 0) >= 0 else neg


# ------------------------------------------------------------------ gráficos SVG chicos (para que la guía se lea sola en PDF)
def _escala(vals, pad=0.08, cero=True):
    v = [x for x in vals if x is not None]
    lo, hi = (min(v), max(v)) if v else (0, 1)
    if cero:
        lo, hi = min(lo, 0), max(hi, 0)
    if hi == lo:
        hi = lo + 1
    r = hi - lo
    return lo - r * pad, hi + r * pad


def svg_lineas(xs, series, fmt=lambda v: _n(v, 1), alto=210, ancho=640, cero=True, etiq_cada=None, umbral=None):
    """series: [(nombre, valores, color, punteada)]"""
    L, R, T, B = 46, 92, 12, 26
    w, h = ancho - L - R, alto - T - B
    todos = [v for _, s, _, _ in series for v in s] + ([umbral[0]] if umbral else [])
    lo, hi = _escala(todos, cero=cero)
    X = lambda i: L + (w * i / max(1, len(xs) - 1))
    Y = lambda v: T + h - (v - lo) / (hi - lo) * h
    o = [f'<svg viewBox="0 0 {ancho} {alto}" class="g" role="img">']
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        o.append(f'<line x1="{L}" x2="{L + w}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="gr"/><text x="{L - 6}" y="{Y(v) + 3:.1f}" class="ax" text-anchor="end">{esc(fmt(v))}</text>')
    if lo < 0 < hi:
        o.append(f'<line x1="{L}" x2="{L + w}" y1="{Y(0):.1f}" y2="{Y(0):.1f}" class="cero"/>')
    if umbral:
        o.append(f'<line x1="{L}" x2="{L + w}" y1="{Y(umbral[0]):.1f}" y2="{Y(umbral[0]):.1f}" stroke="{GRIS}" stroke-dasharray="4 3"/><text x="{L + w + 4}" y="{Y(umbral[0]) + 3:.1f}" class="ax">{esc(umbral[1])}</text>')
    paso = etiq_cada or max(1, len(xs) // 8)
    for i, xl in enumerate(xs):
        if i % paso == 0 or (i == len(xs) - 1 and i % paso >= paso / 2):
            o.append(f'<text x="{X(i):.1f}" y="{alto - 8}" class="ax" text-anchor="middle">{esc(xl)}</text>')
    finales = []
    for n, s, col, pun in series:
        pts, seg = [], []
        for i, v in enumerate(s):
            if v is None:
                if seg: pts.append(seg); seg = []
                continue
            seg.append(f"{X(i):.1f},{Y(v):.1f}")
        if seg: pts.append(seg)
        for sgm in pts:
            raya = 'stroke-dasharray="5 4"' if pun else ""
            o.append(f'<polyline points="{" ".join(sgm)}" fill="none" stroke="{col}" stroke-width="{1.6 if pun else 2.2}" {raya}/>')
        ult = next(((i, v) for i, v in reversed(list(enumerate(s))) if v is not None), None)
        if ult:
            o.append(f'<circle cx="{X(ult[0]):.1f}" cy="{Y(ult[1]):.1f}" r="2.8" fill="{col}"/>')
            finales.append([Y(ult[1]) + 3, X(ult[0]) + 6, col, f"{n} {fmt(ult[1])}"])
    finales.sort()
    for k in range(1, len(finales)):          # etiquetas finales sin pisarse
        finales[k][0] = max(finales[k][0], finales[k - 1][0] + 12)
    for y_, x0, col, t in finales:
        o.append(f'<text x="{x0:.1f}" y="{y_:.1f}" class="lb" fill="{col}">{esc(t)}</text>')
    o.append("</svg>")
    return "".join(o)


def svg_barras(cats, series, linea=None, fmt=lambda v: _n(v, 1), alto=220, ancho=640):
    """barras apiladas (positivas y negativas por separado). series: [(nombre, valores, color)]; linea: (nombre, valores, color)"""
    L, R, T, B = 46, 14, 12, 28
    w, h = ancho - L - R, alto - T - B
    pos = [sum(max(0, s[i] or 0) for _, s, _ in series) for i in range(len(cats))]
    neg = [sum(min(0, s[i] or 0) for _, s, _ in series) for i in range(len(cats))]
    lo, hi = _escala(pos + neg + (list(linea[1]) if linea else []))
    Y = lambda v: T + h - (v - lo) / (hi - lo) * h
    bw = w / len(cats)
    o = [f'<svg viewBox="0 0 {ancho} {alto}" class="g" role="img">']
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        o.append(f'<line x1="{L}" x2="{L + w}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="gr"/><text x="{L - 6}" y="{Y(v) + 3:.1f}" class="ax" text-anchor="end">{esc(fmt(v))}</text>')
    for i, c in enumerate(cats):
        x0 = L + bw * i + bw * 0.18
        up, dn = 0.0, 0.0
        for n, s, col in series:
            v = s[i] or 0
            if v >= 0:
                o.append(f'<rect x="{x0:.1f}" y="{Y(up + v):.1f}" width="{bw * 0.64:.1f}" height="{max(0.5, Y(up) - Y(up + v)):.1f}" fill="{col}"/>'); up += v
            else:
                o.append(f'<rect x="{x0:.1f}" y="{Y(dn):.1f}" width="{bw * 0.64:.1f}" height="{max(0.5, Y(dn + v) - Y(dn)):.1f}" fill="{col}"/>'); dn += v
        o.append(f'<text x="{L + bw * (i + 0.5):.1f}" y="{alto - 9}" class="ax" text-anchor="middle">{esc(c)}</text>')
    o.append(f'<line x1="{L}" x2="{L + w}" y1="{Y(0):.1f}" y2="{Y(0):.1f}" class="cero"/>')
    if linea:
        n, s, col = linea
        p = " ".join(f"{L + bw * (i + 0.5):.1f},{Y(v):.1f}" for i, v in enumerate(s) if v is not None)
        o.append(f'<polyline points="{p}" fill="none" stroke="{col}" stroke-width="1.8" stroke-dasharray="5 4"/>')
    o.append("</svg>")
    return "".join(o)


def svg_cascada(pasos, fmt=lambda v: _n(v, 2), alto=240, ancho=640, llaves=None):
    """pasos: [(etiqueta, valor, es_total)]; llaves: [(desde, hasta, texto, sub)] llave punteada sobre un tramo de escalones, con su rótulo"""
    llaves = [x for x in (llaves or []) if x]
    L, R, T, B = 46, 10, 16 + (44 if llaves else 0), 58
    alto += 44 if llaves else 0
    w, h = ancho - L - R, alto - T - B
    acum, rangos = 0.0, []
    for n, v, tot in pasos:
        if tot:
            rangos.append((0, v)); acum = v
        else:
            rangos.append((acum, acum + v)); acum += v
    lo, hi = _escala([a for r in rangos for a in r])
    Y = lambda v: T + h - (v - lo) / (hi - lo) * h
    bw = w / len(pasos)
    o = [f'<svg viewBox="0 0 {ancho} {alto}" class="g" role="img">']
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        o.append(f'<line x1="{L}" x2="{L + w}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="gr"/><text x="{L - 6}" y="{Y(v) + 3:.1f}" class="ax" text-anchor="end">{esc(fmt(v))}</text>')
    for i, ((n, v, tot), (a, b)) in enumerate(zip(pasos, rangos)):
        col = (AZUL if v >= 0 else ROJO) if tot else (AZUL3 if v >= 0 else "#E8A29C")
        x0 = L + bw * i + bw * 0.14
        y1, y2 = Y(max(a, b)), Y(min(a, b))
        o.append(f'<rect x="{x0:.1f}" y="{y1:.1f}" width="{bw * 0.72:.1f}" height="{max(0.8, y2 - y1):.1f}" fill="{col}"/>')
        o.append(f'<text x="{L + bw * (i + .5):.1f}" y="{(y1 - 3) if v >= 0 else (y2 + 10):.1f}" class="lb" text-anchor="middle">{esc(fmt(v))}</text>')
        palabras, lin, cur = n.split(), [], ""
        for p_ in palabras:
            if len(cur) + len(p_) > 9 and cur:
                lin.append(cur); cur = p_
            else:
                cur = (cur + " " + p_).strip()
        lin.append(cur)
        for j, t in enumerate(lin[:3]):
            o.append(f'<text x="{L + bw * (i + .5):.1f}" y="{alto - B + 14 + j * 11}" class="ax" text-anchor="middle">{esc(t)}</text>')
    o.append(f'<line x1="{L}" x2="{L + w}" y1="{Y(0):.1f}" y2="{Y(0):.1f}" class="cero"/>')
    for d, hst, txt, sub in llaves:
        x0, x1 = L + bw * d + bw * 0.14, L + bw * hst + bw * 0.86
        xm = (x0 + x1) / 2
        tope = min(Y(max(a, b)) for a, b in rangos[d:hst + 1])
        y = max(T - 8, tope - 20)
        o.append(f'<polyline points="{x0:.1f},{y + 6:.1f} {x0:.1f},{y:.1f} {xm - 6:.1f},{y:.1f} {xm:.1f},{y - 6:.1f} {xm + 6:.1f},{y:.1f} {x1:.1f},{y:.1f} {x1:.1f},{y + 6:.1f}" '
                 f'fill="none" stroke="{TINTA}" stroke-width="1.2" stroke-dasharray="3 3"/>')
        o.append(f'<text x="{xm:.1f}" y="{y - 10:.1f}" class="lb" text-anchor="middle" style="font-size:11.5px">{esc(txt)}</text>')
        if sub:
            o.append(f'<text x="{xm:.1f}" y="{y - 24:.1f}" class="ax" text-anchor="middle" style="font-size:10.5px">{esc(sub)}</text>')
    o.append("</svg>")
    return "".join(o)


def leyenda(items):
    return '<div class="ley">' + "".join(f'<span><i style="background:{c}"></i>{esc(n)}</span>' for n, c in items) + "</div>"


# ------------------------------------------------------------------ datos
def _supuestos_vivos() -> None:
    """Auditoría 24/11/2026: las cifras de SUPUESTOS que la plataforma ya calcula se leen del cálculo en cada corrida de la guía
    (caja mínima de config.py, disponible de Tesorería, techo de deuda de Donaldson en valuacion/valor_solvencia.json); las demás son
    análisis puntuales fechados y quedan con su rótulo."""
    import datetime as _dt
    try:
        import config as C
        SUPUESTOS["caja_minima"] = (C.CAJA_MINIMA / 1e6, f"caja mínima {_n(C.CAJA_MINIMA / 1e6)} M USD (config.CAJA_MINIMA, la misma de Tesorería, Dirección y el plan)")
    except Exception as e:  # noqa: BLE001
        print("caja mínima:", e)
        v0, r0 = SUPUESTOS["caja_minima"]; SUPUESTOS["caja_minima"] = (v0, "<b style='color:#B3261E'>SIN LECTURA EN VIVO</b> (" + str(e)[:80] + "): valor escrito a mano · " + r0)
    try:
        import tesoreria
        t = tesoreria.resumen()
        if t.get("disponible") is not None:
            SUPUESTOS["disponible_foto"] = (t["disponible"] / 1e6, f"disponible en bancos {_n(t['disponible'] / 1e6)} M USD en la foto del {t.get('fecha_foto')} (Tesorería)")
    except Exception as e:  # noqa: BLE001
        print("disponible (Tesorería):", e)
        if "disponible_foto" in SUPUESTOS:
            v0, r0 = SUPUESTOS["disponible_foto"]; SUPUESTOS["disponible_foto"] = (v0, "<b style='color:#B3261E'>SIN LECTURA EN VIVO</b> (" + str(e)[:80] + "): valor escrito a mano · " + r0)
    try:
        vs = json.load(open(AQUI.parent / "valuacion" / "datos" / "valor_solvencia.json", encoding="utf-8"))
        te = vs["donaldson"]["techo"]
        SUPUESTOS["techo_deuda"] = (te["mas_probable_sin_renovacion"], f"techo de deuda bancaria de Donaldson {_n(te['mas_probable_sin_renovacion'], 1)} M USD "
                                    f"(recesión más probable, bancos que no renuevan; valuacion/valor_solvencia.py, {vs.get('generado', '')[:10]})")
    except Exception as e:  # noqa: BLE001
        print("techo de deuda:", e)
        v0, r0 = SUPUESTOS["techo_deuda"]; SUPUESTOS["techo_deuda"] = (v0, "<b style='color:#B3261E'>SIN LECTURA EN VIVO</b> (" + str(e)[:80] + "): valor escrito a mano · " + r0)


def leer_datos(mes: str | None, base: str | None) -> dict:
    import pentagono as P
    import rentabilidad as R
    from pentagono import resultados as RS

    S = json.load(open(AQUI / "datos" / "serie.json", encoding="utf-8"))
    M = {x["ym"]: x for x in S["meses"]}
    cierre = P.estado_cierre()
    CM = {m["mes"]: m for m in cierre.get("meses", [])}

    def sin_costo(ym):
        c = CM.get(ym) or {}
        return any(p["id"] == "kardex" and "falta Costo propio" in (p.get("resumen") or "") for p in c.get("pasos", []))

    ult = S.get("ultimo_presentable") or S["ultimo"]   # mes presentable (estado_mes): lo posterior es avance
    if not mes:
        mes = ult
        while sin_costo(mes) and mes in M and suma_mes(mes, -1) in M:
            mes = suma_mes(mes, -1)
    D = dict(S=S, M=M, ref=mes, f=M[mes], a=M.get(suma_mes(mes, -12)), ult=ult, fu=M[ult], cierre=cierre, CM=CM,
             sin_costo=[m for m in sorted(CM) if sin_costo(m)])
    D["rent"] = R.serie()
    D["filas"] = {x["ej"]: x for x in D["rent"]["filas"]}
    D["ej_cerrado"] = max(e for e in D["filas"] if f"{e}-06" <= cierre.get("cerrado_hasta", "0000"))
    try:
        D["unid"] = {e["ej"]: e for e in R.unidades()["ejercicios"]}
    except Exception as e:
        D["unid"] = {}; print("unidades:", e)
    D["res"] = RS.leer()
    # estados RT 54: ejercicio cerrado y trimestre del mes de referencia (si es fin de trimestre) o el último fin de trimestre
    D["eecc_ej"] = D["eecc_tri"] = None
    try:
        D["eecc_ej"] = P._cierre_get("/api/eecc", {"h": f"{D['ej_cerrado']}-06", "alcance": "ejercicio"})
        tri = mes
        while int(tri[5:7]) not in (3, 6, 9, 12):
            tri = suma_mes(tri, -1)
        D["eecc_tri"] = P._cierre_get("/api/eecc", {"h": tri, "alcance": "trimestre"})
    except Exception as e:
        print("estados RT 54 (app de cierre):", e)
    _supuestos_vivos()
    D["caja"] = {}
    if base:
        for m in (mes, ult):
            try:
                with urllib.request.urlopen(f"{base.rstrip('/')}/api/tesoreria/directo?mes={m}", timeout=240) as r:
                    D["caja"][m] = json.load(r)
            except Exception as e:
                print("caja", m, e)
    return D


def alertas_de(f) -> list[tuple]:
    return [("① Spread", "Spread negativo", "s < 0", f["spread"] < 0, "Gerente general", pp(f["spread"])),
            ("② Momentum", "Momentum negativo", "ΔEVA ÷ ventas < 0", (f["momentum"] or 0) < 0, "Gerente general", pp(f["momentum"])),
            ("③ Ciclo", "Ciclo alejado del sector", "CCEv sin plazo gratuito > 69 + 30 días", (f.get("ccev_libre") or f["ccev"] or 0) > 99, "Comercial y compras", dias(f.get("ccev_libre") or f["ccev"])),
            ("④ RONIC", "Capital nuevo destruye valor", "RONIC 3 años < WACC", f["ronic3"] is not None and f["ronic3"] < f["wacc"], "Comité de inversiones", pc(f["ronic3"])),
            ("⑤ Probabilidad", "Destrucción probable", "P(EVA < 0) > 50 % (Monte Carlo)", (f.get("p_eva_neg_mc") or f["p_eva_neg"]) > 0.5, "Directorio", pc((f.get("p_eva_neg_mc") or f["p_eva_neg"]))),
            ("Índice", "Pentágono desequilibrado", "IP < 0,25", f["ip"] < 0.25, "Directorio", x_(f["ip"]))]


def suma_res(R, desde, hasta):
    idx = [i for i, m in enumerate(R["meses"]) if desde <= m <= hasta]
    return {l: sum((R["real"][l][i] or 0) for i in idx) / 1e6 for l in R["lineas"]}


# ------------------------------------------------------------------ bloques de capítulo
def cap(id_, sobre, titulo, grafico, bloques: list[tuple], fig: str = "") -> str:
    o = [f'<section class="cap" id="{id_}"><div class="sobre">{esc(sobre)}</div><h2>{esc(titulo)}</h2>']
    if grafico:
        o.append(f'<p class="donde"><b>En el tablero:</b> {grafico}</p>')
    if fig:
        o.append(f'<figure>{fig}</figure>')
    for k, txt in bloques:
        clase = {"Qué decir": "decir", "Decisión que pide": "decide", "Si preguntan": "preg"}.get(k, "")
        o.append(f'<div class="bl {clase}"><h3>{esc(k)}</h3>{txt}</div>')
    o.append("</section>")
    return "".join(o)


def tabla(cab, filas, clase="t") -> str:
    return (f'<table class="{clase}"><thead><tr>' + "".join(f"<th>{esc(c)}</th>" for c in cab) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(f"<td>{_lt(c)}</td>" for c in f) + "</tr>" for f in filas) + "</tbody></table>")


def _lt(c) -> str:
    return str(c).replace(" < ", " &lt; ").replace("(EVA < 0)", "(EVA &lt; 0)")


# ------------------------------------------------------------------ armado
def armar(D: dict) -> str:
    S, M, f, a, ref, ult, fu = D["S"], D["M"], D["f"], D["a"], D["ref"], D["ult"], D["fu"]
    T = S["t"]; MC = S["montecarlo"]; REP, NOREP = S["rep"], S["norep"]
    E = D["filas"]; ejc = D["ej_cerrado"]; e26 = E[ejc]; e25 = E.get(ejc - 1)
    ejr = ej_de(ref)
    hoy = dt.date.today()
    wd = S["wacc_detalle"].get(ref) or S["wacc_detalle"].get(ult) or {}
    al = alertas_de(f)
    activas = [x for x in al if x[3]]
    secciones, indice = [], []

    def add(id_, titulo, html_):
        indice.append((id_, titulo)); secciones.append(html_)

    # ---------- cifras derivadas
    K = f["K_p"]; c12 = f["causas12"]
    aporte = {k: (c12.get(k, 0) or 0) * (1 - T) / K for k in REP + NOREP}
    rep_pp, norep_pp = sum(aporte[k] for k in REP), sum(aporte[k] for k in NOREP)
    nopat_norep = f["nopat"] - f["nopat_rep"]
    a_norep = (a["nopat"] - a["nopat_rep"]) if a else None
    hist = [x for x in S["meses"] if x["ym"] >= "2016-06"]
    n_pos = sum(1 for x in hist if x["spread"] > 0); n_rep = sum(1 for x in hist if (x["spread_rep"] or -1) > 0)
    ejs = [E[e] for e in sorted(E) if e >= 2013]
    r1926 = [E[e] for e in range(2019, ejc + 1) if e in E]
    rent_tot = {k: sum((x["rentas"] or {}).get(k) or 0 for x in r1926) for k in ("tenencia", "remedicion", "intereses", "licuacion")}
    eva_tot = sum(x["eva"] for x in r1926); eva_rep_tot = sum(x["eva_rep"] for x in r1926)
    dia_cobro = f["ventas"] / 365
    d_norep = nopat_norep - (a_norep or 0); d_rep = f["nopat_rep"] - (a["nopat_rep"] if a else 0)
    sh_norep = d_norep / (d_norep + d_rep) if a and (d_norep + d_rep) < 0 and d_norep < 0 else None
    n_ej_ok = sum(1 for x in ejs if x["ej"] <= 2024 and x["roic"] > x["wacc"]); n_ej = sum(1 for x in ejs if x["ej"] <= 2024)
    # resultados: tramo julio → mes de referencia, este ejercicio y el anterior
    R = D["res"]
    ini = f"{ejr - 1}-07"
    rr = suma_res(R, ini, ref); ra = suma_res(R, suma_mes(ini, -12), suma_mes(ref, -12))
    ejres = {e: suma_res(R, f"{e - 1}-07", f"{e}-06") for e in range(2019, ejc + 1)}
    # liquidez y solvencia del balance firmado
    EJ = D["eecc_ej"]; TR = D["eecc_tri"]
    liq = None
    if EJ:
        t_, s_ = EJ["tot"], EJ["esp"]
        liq = dict(corr=t_["Activo corriente"] / t_["Pasivo corriente"],
                   acida=(t_["Activo corriente"] - s_.get("Bienes de cambio", 0)) / t_["Pasivo corriente"],
                   caja=(s_.get("Caja y bancos", 0) + s_.get("Inversiones financieras", 0)) / t_["Pasivo corriente"],
                   pas_pn=t_["Pasivo"] / t_["Patrimonio neto"], pn_act=t_["Patrimonio neto"] / t_["Activo"],
                   prov_pas=s_.get("Proveedores de bienes y servicios", 0) / t_["Pasivo"],
                   prest=s_.get("Préstamos y otros pasivos financieros", 0) / t_["Pasivo"])
        ta, sa = EJ["tot_ant"], EJ["esp_ant"]
        liq["corr_a"] = ta["Activo corriente"] / ta["Pasivo corriente"]
        liq["acida_a"] = (ta["Activo corriente"] - sa.get("Bienes de cambio", 0)) / ta["Pasivo corriente"]
        liq["pas_pn_a"] = ta["Pasivo"] / ta["Patrimonio neto"]
    cob_int = e26["ebit"] / (e26["kd"] * e26["deuda_bancaria"]) if e26.get("deuda_bancaria") else None

    prov = f"{mes_l(ref)}" + (" (cifras provisorias: el mes no está cerrado)" if (D["CM"].get(ref) or {}).get("estado") != "cerrado" and ref > D["cierre"].get("cerrado_hasta", "") else "")

    # ================================================================ PORTADA Y TESIS
    tesis_items = [
        f"<b>DESAB vende {mu(f['ventas'], 1)} en doce meses y no cubre el costo de su capital.</b> El ROIC de los doce meses a {mes_l(ref)} es {pc(f['roic'])} contra un WACC de {pc(f['wacc'])}: el spread es {pp(f['spread'])} y el EVA, {mu(f['EVA'] if 'EVA' in f else f['eva'])}.",
        f"<b>Lo que depende de DESAB rinde {pc(f['roic_rep'])}, debajo del WACC.</b> Desde junio de 2016, el spread total fue positivo {n_pos} de {len(hist)} meses; el repetible, sólo {n_rep}. La macro (licuación, tenencia, intereses en pesos) tapó durante años un margen fino: entre EJ19 y EJ{str(ejc)[2:]} el EVA informado suma {mu(eva_tot, 1)} y el repetible {mu(eva_rep_tot, 1)}.",
        f"<b>El margen de la venta no paga la estructura.</b> En los doce meses, la estructura a dólar real cuesta {mu(-c12['Estructura (TC real de EJ26)'] / 1, 1)} antes de impuestos y el margen de insumos a reposición deja {mu(c12['Margen insumos a reposición'], 1)}: hacen falta servicios, bonificaciones y la financiación de proveedores para acercarse a cero.",
        f"<b>El capital es grande para lo que rinde.</b> Capital promedio {mu(K, 1)} (rotación {x_(f['rotacion'])} veces); se cobra a {dias(f['d_cobro'], 0)} y se paga a {dias(f['d_prov'], 0)}. El ciclo neto es corto ({dias(f['ccev'], 0)} de venta) porque los proveedores financian casi todo: es eficiente en caja, pero concentra el riesgo en pocos proveedores.",
        f"<b>La salud financiera está en zona gris y depende del crédito comercial.</b> Altman Z″ {x_(e26['z'])} ({e26['z_zona']}), probabilidad de default de Merton {pc(e26['pd1'])} a un año, liquidez corriente {x_(liq['corr']) if liq else 's/d'}; la regla de dividendos del ejercicio dice «{e26.get('dividendos') or 's/d'}».",
        f"<b>La decisión que se pide:</b> un plan de margen a reposición, estructura y capital que lleve el spread repetible a cero en tres años, con un comité de inversiones que no apruebe capital nuevo con RONIC menor que el WACC y límites de riesgo explícitos.",
    ]
    estado_ref = (D["CM"].get(ref) or {}).get("estado", "abierto")
    portada = f"""<header class="portada"><div class="marca">DESAB S.A. · Tablero de la Dirección</div>
      <h1>Guía de exposición a la Dirección</h1>
      <p class="bajada">El tablero contado gráfico por gráfico: qué muestra, cuánto da y por qué, qué decir y qué decisión pedir. Mes de referencia: <b>{mes_l(ref)}</b>, doce meses móviles. Último mes con datos: {mes_l(ult)}.</p>
      <div class="meta"><div><span>Emitida</span>{hoy.strftime('%d/%m/%Y')}</div><div><span>Mes de referencia</span>{mes_l(ref)} · {esc(estado_ref.replace('_', ' '))}</div><div><span>Último ejercicio cerrado</span>{ej_l(ejc)}</div><div><span>Unidad</span>M USD nominales al dólar BNA, salvo aclaración</div></div>
      <div class="aviso"><b>Cómo usarla.</b> Abrí el tablero en <code>/pentagono/</code>, elegí {mes_l(ref)} arriba a la derecha y seguí los capítulos en orden: cada uno nombra la vista y el gráfico. Los recuadros azules son el guion; los verdes, la decisión que se pide; los grises, las preguntas que pueden venir. Las cifras con «M USD» son millones de dólares; los porcentajes dicen su base y su período.</div>
      {('<div class="aviso alerta"><b>Cierre.</b> El último mes cerrado es ' + mes_l(D['cierre'].get('cerrado_hasta', '')) + '. ' + ((('Los meses ' + ', '.join(mes_l(m) for m in D['sin_costo']) + ' no tienen') if len(D['sin_costo']) > 1 else (Mes_l(D['sin_costo'][0]) + ' no tiene')) + ' el costo propio cargado: sus márgenes no son definitivos y por eso la referencia es ' + mes_l(ref) + '.' if D['sin_costo'] else '') + ' Las cifras de los meses en cierre son provisorias y pueden cambiar cuando se aprueben costo, provisiones y diferencia de cambio.</div>') if ref > D['cierre'].get('cerrado_hasta', '') else ''}
    </header>
    <section class="cap tesis" id="tesis"><div class="sobre">En una página</div><h2>La historia que cuenta el tablero</h2><ol>{''.join('<li>' + t + '</li>' for t in tesis_items)}</ol>
      <p class="nota">Orden sugerido para una reunión de 60 minutos: tesis (5′) · mapa y pentágono (15′) · ROIC repetible y causas (10′) · resultados, presupuesto y caja (10′) · estados RT 54 y salud financiera (8′) · riesgo y gobierno (7′) · decisiones (5′).</p></section>"""
    indice.append(("tesis", "La historia que cuenta el tablero"))

    # ================================================================ CÓMO LEER LOS GRÁFICOS
    llave_demo = svg_cascada([("ROIC", 3.6, True), ("Patrimonio neto", -2.2, False), ("Bancos", -0.3, False), ("Proveedores con interés", -2.9, False), ("Spread", -1.8, True)],
                             fmt=lambda v: _n(v, 1), ancho=520, alto=200, llaves=[(1, 3, "WACC 5,4 %", "lo que cuesta todo el capital")])
    add("leer", "Cómo leer los gráficos", f"""<section class="cap" id="leer"><div class="sobre">Antes de empezar</div><h2>Cómo leer los gráficos del tablero</h2>
<p class="lead">Todos los gráficos siguen la misma gramática (estándar IBCS), así que una vez aprendida se lee cualquiera sin explicación.</p>
<div class="dos"><div><h3 class="h3b">La forma dice qué se compara</h3><ul>
<li><b>Cascada</b>: cómo se compone un total, escalón por escalón (del ROIC al spread, del resultado al EVA).</li>
<li><b>Barras</b>: comparaciones entre ejercicios, causas o unidades.</li>
<li><b>Líneas</b>: series en el tiempo (ROIC, WACC, plazos, KTNO).</li>
<li><b>Dispersión</b>: relaciones entre dos indicadores (margen de EVA contra momentum).</li></ul></div>
<div><h3 class="h3b">El color dice qué es</h3><ul>
<li><b>Negro o azul oscuro lleno</b>: lo real. <b>Contorno sin relleno</b>: el presupuesto. <b>Gris</b>: el año anterior o la referencia.</li>
<li><b>Verde</b>: lo que suma o crea valor. <b>Rojo</b>: lo que resta o destruye valor.</li>
<li><b>Línea roja punteada</b>: el WACC, la valla que el ROIC tiene que superar.</li></ul></div></div>
<h3 class="h3b">La llave punteada agrupa lo que se quiere medir</h3>
<figure>{llave_demo}</figure>
<p>Cuando varios escalones forman juntos un concepto, una llave punteada los abraza y dice cuánto suman y qué son. En «La foto del mes» la llave dice que patrimonio, bancos y proveedores con interés, juntos, son el WACC; en el ROIC repetible separa lo que depende de DESAB de lo que puso la macro; en el KTNO, lo que inmoviliza la operación; en las palancas, cuánto de la brecha es margen y cuánto es capital.</p>
<h3 class="h3b">Cada gráfico dice qué mide, en qué unidad y de qué período</h3>
<p>Debajo del título, una línea gris dice la medida, la unidad y el período («ROIC − costo de cada fuente = spread · % · 12 meses a oct 26»), y las referencias nombran cada serie. Las cifras van sobre las marcas con un tamaño fijo: si no entran, quedan en el recuadro que aparece al pasar el mouse, que además muestra la operación (por ejemplo, «resultado ÷ ventas = % de las ventas»).</p>
<h3 class="h3b">Arriba a la derecha se elige qué mirar</h3><ul>
<li><b>Mes</b>: el mes que se está cerrando o cualquiera anterior. Todos los indicadores de doce meses se recalculan a ese mes.</li>
<li><b>Ver</b>: el horizonte de las series: toda la historia desde jun-13, el ejercicio en curso, el anterior y el actual, o los últimos 36 meses. Con mucha historia, los gráficos pasan a un punto por ejercicio para que se lean.</li>
<li>La etiqueta del cierre dice si el mes está <b>cerrado</b>, <b>en cierre</b> o <b>abierto</b>; con un mes no cerrado, las cifras son provisorias.</li></ul>
<h3 class="h3b">Todo se abre hasta el comprobante</h3>
<p>Tocando una barra, un escalón o una celda se abre el detalle: la causa, sus cuentas contables, los asientos, el cliente o proveedor y el comprobante. Así cada número del tablero se puede justificar en la reunión.</p></section>""")

    # ================================================================ 0 · MAPA
    serie_eva = [x for x in S["meses"] if "2016-06" <= x["ym"] <= ref]
    fig_eva = svg_lineas([mes_c(x["ym"]) for x in serie_eva], [("EVA", [x["eva"] for x in serie_eva], TINTA, False), ("EVA repetible", [x["eva_rep"] for x in serie_eva], AZUL2, False)],
                         fmt=lambda v: _n(v, 1), etiq_cada=12) + leyenda([("EVA (12 meses)", TINTA), ("EVA repetible", AZUL2)])
    kp = tabla(["Vértice", "Valor", "Fórmula", "Alerta"], [
        ["① Spread ROIC − WACC", pp(f["spread"]), "NOPAT 12 m ÷ capital promedio 12 m − WACC (Ec. 1.2 y 15.1)", "activa" if al[0][3] else "—"],
        ["② EVA Momentum", pp(f["momentum"]), "(EVA 12 m − EVA de hace 12 meses) ÷ ventas de hace 12 meses (Ec. 4.1)", "activa" if al[1][3] else "—"],
        ["③ Ciclo de conversión", dias(f["ccev"]), "cobro + (stock − proveedores) × CMV ÷ ventas, en días de venta (Ec. 7.2); sector 69", "activa" if al[2][3] else "—"],
        ["④ RONIC de 3 años", pc(f["ronic3"]), "ΔNOPAT ÷ Δcapital en 36 meses (Ec. 5.3)", "activa" if al[3][3] else "—"],
        ["⑤ P(EVA < 0)", pc((f.get("p_eva_neg_mc") or f["p_eva_neg"])), "Monte Carlo de 10.000 iteraciones de los próximos 12 meses (Tabla 9.1); referencia histórica Φ(−spread ÷ σ) " + pc(f["p_eva_neg"]), "activa" if al[4][3] else "—"]])
    pts = f.get("puntajes") or [0] * 5
    radar = tabla(["Vértice", "Puntaje hoy", "Hace 12 meses"], [[n, x_(v), x_((a or {}).get("puntajes", [None] * 5)[i]) if a and a.get("puntajes") else "s/d"] for i, (n, v) in enumerate(zip(["① Spread", "② Momentum", "③ Ciclo", "④ RONIC", "⑤ Probabilidad"], pts))])
    debil = ["el spread", "el momentum", "el ciclo", "el RONIC", "la probabilidad de EVA negativo"][min(range(5), key=lambda i: pts[i])]
    add("mapa", "Mapa: los cinco indicadores, tres gráficos y una decisión", cap("mapa", "Vista 0 · Mapa", "Los cinco indicadores, tres gráficos y una decisión",
        "pestaña <b>Mapa</b>: las cinco tarjetas de arriba, «El pentágono» (radar), «Evolución del EVA» y «Por qué cambió el EVA»; abajo, la decisión, las alertas y el flujograma.",
        [("Qué muestra", "<p>La regla 5-3-1: cinco indicadores, tres gráficos y una decisión. Todo se calcula con doce meses móviles: NOPAT de doce meses sobre el capital promedio de doce meses. Nunca un mes por doce, porque DESAB es estacional (la venta de un mes va de 5 a 32 M USD).</p>" + kp),
         ("La cifra", f"<p><b>EVA de los doce meses a {mes_l(ref)}: {mu(f['eva'])}</b> = NOPAT {mu(f['nopat'])} − WACC {pc(f['wacc'], 2)} × capital promedio {mu(K, 1)} (cargo por el capital {mu(f['wacc'] * K)}). Hace doce meses era {mu(a['eva']) if a else 's/d'}. El repetible es {mu(f['eva_rep'])}: es el EVA sin las rentas de la macro.</p>"
          f"<p><b>Radar.</b> Cada vértice se lleva a una escala de 0 a 1 con una logística sobre escalas fijas (spread ÷ 4 pp, momentum ÷ 1,5 %, −(ciclo − 69) ÷ 30 días, (RONIC − WACC) ÷ 6 pp). El índice del pentágono es {x_(f['ip'])} (neutral 0,25; hace un año {x_(a['ip']) if a else 's/d'}). El vértice más corto es {debil}: ahí está la prioridad.</p>" + radar),
         ("Lectura económica", f"<p>El EVA es lo que queda después de pagarle a todos los que pusieron capital, incluidos los accionistas y los proveedores que cobran interés dentro del precio. Negativo quiere decir que la operación, en estos doce meses, rindió menos de lo que cuesta el dinero que usa. La línea del EVA repetible saca de la cuenta lo que puso la macro, y es la que dice si el negocio, solo, crea valor.</p>"),
         ("Por qué", f"<p>En la cascada «Por qué cambió el EVA», el efecto del capital nuevo es {mu(f['d_eva_ronic'])} y el del WACC {mu(f['d_eva_wacc'])} (identidad del pentágono: ΔEVA = (RONIC − WACC)·ΔCI − ΔWACC·CI). Como el capital casi no cambió ({mu(a['K_p'] if a else None, 1)} → {mu(K, 1)}), el escalón del «capital nuevo» es, en los hechos, la caída del NOPAT: el NOPAT de rentas pasó de {mu(a_norep)} a {mu(nopat_norep)} y el repetible de {mu(a['nopat_rep'] if a else None)} a {mu(f['nopat_rep'])}. El WACC bajó un poco ({pc(a['wacc'] if a else None, 2)} → {pc(f['wacc'], 2)}) y eso ayudó: es «momentum prestado», no mérito de la operación.</p>"),
         ("Qué decir", f"<p>«En los últimos doce meses DESAB vendió {mu(f['ventas'], 1)} y ganó, después del impuesto operativo, {mu(f['nopat'])}. El capital que usa cuesta {mu(f['wacc'] * K)} por año. La diferencia, {mu(f['eva'])}, es valor que no se creó. Lo importante es que, sin las ganancias que dio la macro, el resultado es {mu(f['eva_rep'])}: el negocio, solo, no llega a cubrir su costo de capital. Hay {len(activas)} alertas encendidas de 6.»</p>"),
         ("Decisión que pide", f"<p>{esc(S['narrativa']['decision'])} La primera alerta activa fija quién responde: {esc(activas[0][4]) if activas else 'ninguna'}.</p>"),
         ("Si preguntan", "<p><b>¿Por qué no usamos el resultado contable?</b> Porque no cobra el capital. Una empresa puede ganar plata y destruir valor si gana menos de lo que cuesta el capital que inmoviliza. <b>¿El EVA es igual en todas las pantallas?</b> Sí: desde el 09/11/2026 todas usan el WACC de todas las fuentes y el mismo capital (deudores + inventario + bienes de uso + un mes de estructura).</p>")],
        fig_eva))

    # ================================================================ 1 · CIERRE
    CM = D["CM"]
    filas_c = []
    for m in sorted(CM)[-6:]:
        c = CM[m]; r_ = c.get("resumen") or {}
        filas_c.append([mes_l(m), esc(c["estado"].replace("_", " ")), f"{r_.get('ok', '–')}/{r_.get('pasos', '–')}" if r_ else "–",
                        f"{r_.get('controles_ok', '–')}/{r_.get('controles', '–')}" if r_ else "–", str(r_.get("alertas", "–")) if r_ else "–"])
    cref = CM.get(ref) or {}
    pend = [p for p in cref.get("pasos", []) if p.get("estado") != "ok"]
    pend_html = "<ul>" + "".join(f"<li><b>{esc(p['id'].replace('_', ' '))}</b>: {esc((p.get('resumen') or '')[:170])}</li>" for p in pend[:12]) + "</ul>" if pend else "<p>Sin pasos pendientes.</p>"
    add("cierre", "Cierre del mes", cap("cierre", "Vista 1 · Cierre del mes", "¿Las cifras están cerradas?",
        "pestaña <b>Cierre del mes</b>: tarjetas de cada mes (cerrado, en cierre, abierto), «Pasos del cierre» y «Lo que hay que pagar este mes».",
        [("Qué muestra", "<p>El estado del cierre contable e impositivo de cada mes, tal como lo informa la app de cierre: los pasos en orden de dependencias, los controles cruzados que cuadran y los que no, los asientos propuestos, las obligaciones a pagar y los archivos para ARCA, ARBA, API y COMARB. Un mes es <b>cerrado</b> cuando no quedan alertas ni controles pendientes o cuando se firma el cierre formal; <b>en cierre</b>, cuando la app corrió y quedan cosas por resolver; <b>abierto</b>, cuando todavía no corrió.</p>" + tabla(["Mes", "Estado", "Pasos ok", "Controles que cuadran", "Alertas"], filas_c)),
         ("La cifra", f"<p>Último mes cerrado: <b>{mes_l(D['cierre'].get('cerrado_hasta', ''))}</b> (balance anual {ejc} firmado). {Mes_l(ref)}: {esc(cref.get('estado', 'abierto').replace('_', ' '))}. Pendientes de {mes_l(ref)}:</p>" + pend_html),
         ("Lectura económica", "<p>Mientras el mes no está cerrado, tres cosas mueven el resultado: el costo propio (sin él, el margen del mes está inflado o vacío), la diferencia de cambio del mes y las provisiones. DESAB registra el costo propio y la cuenta y orden pendiente de liquidar a fin de mes y los revierte el día 1: un mes sin esos asientos se lee como provisorio en todo el tablero.</p>"),
         ("Qué decir", f"<p>«Antes de mirar resultados, el estado del cierre: el último mes cerrado es {mes_l(D['cierre'].get('cerrado_hasta', ''))}. {Mes_l(ref)} está {esc(cref.get('estado', 'abierto').replace('_', ' '))}; lo que les muestro de ese mes puede cambiar cuando se aprueben costo, provisiones y diferencia de cambio. La meta es que el mes quede cerrado alrededor del día {D['cierre'].get('dia_cierre', 21)} del mes siguiente.»</p>"),
         ("Decisión que pide", "<p>Fijar el calendario de cierre como compromiso de la Gerencia de Administración (mes cerrado al día 21 del mes siguiente) y que la reunión de Dirección se haga con el mes cerrado: un tablero con cifras provisorias invita a discutir números en vez de decisiones.</p>"),
         ("Si preguntan", "<p><b>¿Por qué tarda?</b> Los pasos que más demoran son la conciliación bancaria, el costo propio (kardex) y las provisiones. El tablero los muestra en ámbar con la diferencia que no cuadra; tocando cada paso se ve el control.</p>")]))

    # ================================================================ 2 · PENTÁGONO
    # ① spread
    ap = wd.get("aporte") or {}; pe = wd.get("pesos") or {}
    foto = tabla(["Fuente", "Peso", "Costo después de impuestos", "Aporte al WACC"],
                 [[k, pc(pe.get(k), 1), ("Ke " + pc(wd.get("ke"), 1)) if k == "Patrimonio neto" else ("Kd " + pc(wd.get("kd"), 1) + " × (1 − 35 %)") if k == "Bancos" else ("11,13 % × (1 − 35 %)" if "con interés" in k else "0 %"), pc(v, 2)] for k, v in ap.items()]
                 + [["<b>WACC</b>", "100 %", "", f"<b>{pc(wd.get('wacc'), 2)}</b>"]])
    xs12 = [x for x in S["meses"] if suma_mes(ref, -59) <= x["ym"] <= ref]
    fig_cinta = svg_lineas([mes_c(x["ym"]) for x in xs12], [("ROIC", [x["roic"] * 100 for x in xs12], TINTA, False), ("Repetible", [x["roic_rep"] * 100 for x in xs12], AZUL2, False), ("WACC", [x["wacc"] * 100 for x in xs12], ROJO, True)],
                           fmt=lambda v: _n(v, 1) + " %", etiq_cada=6) + leyenda([("ROIC 12 m", TINTA), ("ROIC repetible", AZUL2), ("WACC", ROJO)])
    sec_p = [cap("p1", "Vista 2 · Pentágono · ① vértice", f"Spread ROIC − WACC: {pp(f['spread'])}",
        "pestaña <b>Pentágono</b>, «Cuánto falta para crear valor» (cinta ROIC contra WACC, verde crea y rojo destruye) y «La foto del mes» (cascada del ROIC al spread).",
        [("Qué muestra", "<p>La cinta compara el ROIC de doce meses con el WACC, mes a mes; el área verde es creación de valor y la roja, destrucción. La línea azul es el ROIC repetible. La foto del mes baja del ROIC al spread restando el costo de cada fuente de financiamiento (peso × tasa).</p>"),
         ("La cifra", f"<p><b>ROIC {pc(f['roic'], 2)}</b> = NOPAT 12 m {mu(f['nopat'])} ÷ capital promedio 12 m {mu(K, 1)}; repetible {pc(f['roic_rep'], 2)} y rentas {pc(f['roic_norep'], 2)}. <b>WACC {pc(f['wacc'], 2)}</b> (de todas las fuentes, revisado por trimestre con el EMBI de seis meses; última revisión {esc(wd.get('revisado', 's/d'))}). Spread {pp(f['spread'])}; repetible {pp(f['spread_rep'])}.</p>"
          f"<p><b>Margen mínimo exigido</b> = WACC ÷ rotación del capital = {pc(f['wacc'], 2)} ÷ {x_(f['rotacion'])} = {pc(f['m_min'], 2)} de la venta, contra un margen NOPAT de {pc(f['margen_nopat'], 2)} (Ec. 1.3). Cada dólar vendido tiene que dejar {_n(f['m_min'] * 100, 2)} centavos después del impuesto operativo, y hoy deja {_n(f['margen_nopat'] * 100, 2)}.</p>" + foto),
         ("Lectura económica", f"<p>El WACC de DESAB es bajo ({pc(f['wacc'], 2)}) porque el {pc((pe.get('Proveedores con interés', 0) + pe.get('Proveedores sin costo', 0)), 0)} del capital lo financian los proveedores, y de eso una parte no cobra interés. Sobre las fuentes que sí cuestan, el costo es {pc(e26.get('wacc_cc'), 2)} (EJ{str(ejc)[2:]}). El patrimonio, que es el capital de riesgo, cuesta {pc(wd.get('ke'), 1)} y pesa {pc(pe.get('Patrimonio neto'), 1)}. Aun con un WACC tan bajo, el ROIC no lo alcanza: el problema está en el rendimiento, no en el costo del capital.</p>"),
         ("Por qué", f"<p>En la cinta se ven dos épocas. Hasta EJ24 el ROIC total superó al WACC en {n_ej_ok} de {n_ej} ejercicios, pero con rentas: en EJ24 el ROIC fue {pc(E[2024]['roic'])} y el repetible {pc(E[2024]['roic_rep'])}. Desde EJ25 las rentas se apagaron (EJ{str(ejc)[2:]}: no repetible {pp(e26['roic_norep'])}) y el ROIC quedó en su nivel repetible, debajo del WACC.</p>"),
         ("Qué decir", f"<p>«De cada 100 dólares de capital, DESAB gana {_n(f['roic'] * 100, 1)} y el capital cuesta {_n(f['wacc'] * 100, 1)}. El costo del capital ya es bajo porque los proveedores nos financian: no hay mucho más para ganar por ese lado. La brecha se cierra subiendo el margen o bajando el capital que necesitamos para vender lo mismo.»</p>"),
         ("Decisión que pide", f"<p>Adoptar el margen mínimo exigido ({pc(f['m_min'], 2)} de NOPAT sobre la venta, ≈ {pc(f['m_min'] / (1 - T), 2)} antes de impuestos) como piso de precio por línea, y el recargo por plazo ({esc(SUPUESTOS['recargo_plazo'][0])}) para la venta financiada.</p>"),
         ("Si preguntan", f"<p><b>¿Por qué el WACC no es 15 o 18 %?</b> Porque se pondera cada fuente a su costo real: los proveedores que financian con interés dentro del precio entran al 11,13 % y los que no cobran, a 0 %. Si sólo se mira el patrimonio, el costo es {pc(wd.get('ke'), 1)}; la medición oficial es la de todas las fuentes (09/11/2026), consistente con Modigliani–Miller.</p>")],
        fig_cinta)]
    # ② momentum
    jun = [x for x in S["meses"] if (x["ym"][5:] == "06" and x["ym"] >= "2016-06") or x["ym"] == ref]
    jun = [x for x in jun if x["ym"] <= ref and x["momentum"] is not None]

    def cuadr(x):
        return ("Líder" if x["momentum"] >= 0 else "En erosión") if x["margen_eva"] >= 0 else ("En recuperación" if x["momentum"] >= 0 else "Rezagado")
    tcu = tabla(["Punto", "Margen de EVA", "Momentum", "Cuadrante"], [[("EJ" + x["ym"][2:4]) if x["ym"][5:] == "06" and x["ym"] != ref else mes_c(x["ym"]), pc(x["margen_eva"], 2), pp(x["momentum"]), cuadr(x)] for x in jun[-8:]])
    sec_p.append(cap("p2", "Vista 2 · Pentágono · ② vértice", f"EVA Momentum: {pp(f['momentum'])} de las ventas",
        "pestaña <b>Pentágono</b>, «Momentum de calidad y prestado» (barras apiladas con la línea del momentum) y «Dónde está DESAB» (margen de EVA contra momentum, un punto por ejercicio).",
        [("Qué muestra", "<p>Cuánto mejoró o empeoró el EVA en doce meses, como porcentaje de las ventas de hace doce meses. Se abre en <b>calidad</b> (lo que explica el capital nuevo frente al WACC: mérito de la operación) y <b>prestado</b> (lo que explica el cambio del WACC: viento de la macro). El mapa de cuadrantes ubica cada ejercicio por margen de EVA y momentum.</p>"),
         ("La cifra", f"<p><b>Momentum {pp(f['momentum'])}</b> = (EVA {mu(f['eva'])} − EVA de hace 12 meses {mu(a['eva'] if a else None)}) ÷ ventas de hace 12 meses {mu(a['ventas'] if a else None, 1)}. Prestado {pp(f['mom_prestado'])}; calidad {pp(f['mom_calidad']) if f['mom_calidad'] is not None else 'sin dato (el capital cambió menos de 5 %: se lee en la cascada del mapa)'}. Stewart: productividad {pp(f['mom_productividad'])} y crecimiento rentable {pp(f['mom_crecimiento'])}. Aceleración {pp(f['aceleracion'])}. El momentum repetible es {pp(f['momentum_rep'])}.</p>" + tcu),
         ("Lectura económica", f"<p>Con margen de EVA negativo ({pc(f['margen_eva'], 2)}), crecer en ventas resta valor: cada dólar vendido de más trae capital que no se paga. Por eso el crecimiento rentable de Stewart es casi cero y la mejora sólo puede venir de la productividad (margen y capital por dólar vendido). El momentum repetible de {pp(f['momentum_rep'])} dice que, sin la macro, el negocio está {'mejorando' if (f['momentum_rep'] or 0) > 0.001 else 'estancado' if abs(f['momentum_rep'] or 0) <= 0.001 else 'empeorando'}.</p>"),
         ("Por qué", f"<p>{'La caída del EVA frente a hace un año viene sobre todo de las rentas (' + pc(sh_norep, 0) + ' de la caída del NOPAT)' if sh_norep and sh_norep >= 0.5 else 'La variación del EVA frente a hace un año se reparte entre la operación y las rentas'}: el NOPAT no repetible pasó de {mu(a_norep)} a {mu(nopat_norep)} y el repetible de {mu(a['nopat_rep'] if a else None)} a {mu(f['nopat_rep'])}. El cuadrante de {mes_c(ref)} es «{cuadr(f) if f['momentum'] is not None else 's/d'}». Para salir de «Rezagado» hace falta un momentum de ≈ {pp(-f['margen_eva'] / 3)} por año durante tres años (Ec. 4.7: −margen de EVA ÷ 3).</p>"),
         ("Qué decir", f"<p>«El valor viene {'cayendo' if (f['momentum'] or 0) < 0 else 'mejorando'}{', sobre todo porque se terminaron las rentas de la macro' if sh_norep and sh_norep >= 0.5 else ''}. La operación, sola, {'mejora apenas' if (f['momentum_rep'] or 0) > 0.001 else 'está quieta' if abs(f['momentum_rep'] or 0) <= 0.001 else 'también empeoró'}. Para volver a crear valor en tres años necesitamos mejorar el EVA en {_n(-f['margen_eva'] / 3 * 100, 2)} centavos por dólar vendido cada año.»</p>"),
         ("Decisión que pide", f"<p>Fijar la meta de momentum repetible de {pp(-f['margen_eva'] / 3)} por año y revisarla en cada cierre trimestral, con el responsable de la alerta (Gerente general).</p>")]))
    # ③ ciclo: KTNO en USD y sus tramos negativos (el proveedor financia todo el ciclo)
    kx = [x for x in S["meses"] if "2013-06" <= x["ym"] <= ref and x.get("credito_clientes_p") is not None]
    for x in kx:
        x["_ktno"] = x["credito_clientes_p"] + x["inventario_p"] - x["proveedores_ef_p"]
    tramos, cur = [], None
    for x in kx:
        if x["_ktno"] < 0:
            cur = cur or {"d": x["ym"], "min": 0}
            cur["h"] = x["ym"]; cur["min"] = min(cur["min"], x["_ktno"]); cur["n"] = cur.get("n", 0) + 1
        elif cur:
            tramos.append(cur); cur = None
    if cur:
        tramos.append(cur)
    kj = [x for x in kx if x["ym"][5:] == "06" or x["ym"] == ref]
    fig_k = svg_lineas([("EJ" + x["ym"][2:4]) if x["ym"][5:] == "06" else mes_c(x["ym"]) for x in kj],
                       [("Crédito a clientes", [x["credito_clientes_p"] for x in kj], AZUL, False), ("Inventario", [x["inventario_p"] for x in kj], AZUL3, False),
                        ("Proveedores", [x["proveedores_ef_p"] for x in kj], GRIS, False), ("KTNO", [x["_ktno"] for x in kj], ROJO, False)], fmt=lambda v: _n(v, 0), etiq_cada=2)
    kt = f["credito_clientes_p"] + f["inventario_p"] - f["proveedores_ef_p"]
    kmax = max(kx, key=lambda x: x["_ktno"])
    ktno_txt = (f"<p><b>KTNO = crédito a clientes + inventario − proveedores</b> (crédito = cuenta corriente + cheques de clientes por vencer; proveedores con los cheques endosados) = {mu(f['credito_clientes_p'], 1)} + {mu(f['inventario_p'], 1)} − {mu(f['proveedores_ef_p'], 1)} = <b>{mu(kt, 2)}</b> (saldos promedio de 12 meses a {mes_l(ref)}). "
                f"Su costo anual es KTNO × WACC = {mu(kt * f['wacc'], 2)}. En el gráfico, la llave sobre crédito a clientes e inventario muestra lo que inmoviliza la operación ({mu(f['credito_clientes_p'] + f['inventario_p'], 1)}); los proveedores financian casi todo.</p>"
                f"<figure>{fig_k}{leyenda([('Deudores', AZUL), ('Inventario', AZUL3), ('Proveedores', GRIS), ('KTNO', ROJO)])}<figcaption class='pie'>M USD, saldos promedio de 12 meses al cierre de cada ejercicio y al mes de referencia.</figcaption></figure>"
                f"<p><b>Qué significa un KTNO negativo.</b> Que los proveedores financian más que todo el ciclo: DESAB cobra y vende antes de pagar, y le sobra crédito comercial. No es un error de cálculo, y ninguno de los plazos es negativo; lo negativo es la resta. "
                + ("Pasó en " + "; ".join(f"{mes_c(t['d'])} a {mes_c(t['h'])} ({t['n']} meses, hasta {mu(t['min'], 1)})" for t in tramos) + ". " if tramos else "")
                + f"Desde entonces el KTNO es positivo (máximo {mu(kmax['_ktno'], 1)} en {mes_c(kmax['ym'])}): el ciclo lo financia, en parte, DESAB con su capital. Que sea negativo es bueno para la caja, pero frágil: depende de que el proveedor siga dando plazo.</p>")
    sec_p.append(cap("p3", "Vista 2 · Pentágono · ③ vértice", f"Ciclo de conversión: {dias(f['ccev'])} de venta",
        "pestaña <b>Pentágono</b>, vértice ③: «El ciclo de conversión de efectivo» (línea de tiempo de la compra al cobro: qué parte financia el proveedor y qué parte DESAB), «Capital de trabajo neto operativo» (cascada en USD con la llave de la operación), «Capital de trabajo en el tiempo» (KTNO positivo en rojo, negativo en verde), «Los tres plazos» (líneas con la referencia del sector, 69 días) y la cascada de días de costo a días de venta.",
        [("Qué muestra", "<p>Cuántos días de venta tarda en volver a caja cada dólar invertido en el ciclo comercial: días de cobro más días de stock menos días de proveedores. Con saldos promedio de doce meses, porque los saldos de cierre de un negocio estacional engañan.</p>"),
         ("La cifra", f"<p>Cobro {dias(f['d_cobro'])} (crédito a clientes promedio, cuenta corriente y cheques por vencer, {mu(f['credito_clientes_p'], 1)} ÷ ventas {mu(f['ventas'], 1)} × 365) + stock {dias(f['d_inv'])} (inventario {mu(f['inventario_p'], 1)} ÷ CMV {mu(f['cmv'], 1)} × 365) − proveedores {dias(f['d_prov'])} (proveedores {mu(f['proveedores_ef_p'], 1)} ÷ CMV × 365) = CCE {dias(f['cce'])}; en días de venta (Ec. 7.2) <b>{dias(f['ccev'])}</b>. Hace doce meses: {dias(a['ccev'] if a else None)}. Sector: 69 días.</p>"
          f"<p>Un día de cobro inmoviliza {mu(dia_cobro)} (ventas ÷ 365) y cuesta {_n(f['wacc'] * dia_cobro * 1000, 0)} mil USD de EVA por año (WACC × capital de un día, Ec. 7.3). Diez días menos de cobro liberan {mu(dia_cobro * 10, 1)} de caja una vez y suman {_n(f['wacc'] * dia_cobro * 10 * 1000, 0)} mil USD de EVA por año.</p>"),
         ("Lectura económica", f"<p>El ciclo neto es mucho mejor que el del sector, pero por una razón frágil: DESAB financia a sus clientes a {dias(f['d_cobro'], 0)} con el crédito de sus proveedores a {dias(f['d_prov'], 0)}. Si un proveedor grande acorta el plazo (el grupo Corteva es {pc(SUPUESTOS['corteva_compras'][0], 0)} de las compras), el ciclo se alarga de golpe y la caja lo siente al día siguiente. El costo del plazo al cliente se paga igual: los {mu(f['credito_clientes_p'], 1)} de deudores son capital que cobra el WACC.</p>"),
         ("Por qué", f"<p>El plazo de cobro subió de ≈ 70 días (EJ23–24: {dias(E[2023]['dias']['cobro'] if isinstance(E[2023].get('dias'), dict) and 'cobro' in E[2023]['dias'] else 71.6, 0)}) a más de 100 desde EJ25, con la venta financiada a cosecha y canje; los proveedores acompañaron con plazo. La alerta de este vértice {'está encendida' if al[2][3] else 'no está encendida'} porque se mide el ciclo neto, no los plazos brutos.</p>"),
         ("Qué decir", f"<p>«Cobramos a {_n(f['d_cobro'], 0)} días y pagamos a {_n(f['d_prov'], 0)}. Eso hace que la caja aguante, pero cada día de cobro nos cuesta {_n(f['wacc'] * dia_cobro * 1000, 0)} mil dólares de valor por año, y dependemos de que los proveedores sigan financiando. Bajar el plazo de cobro es la palanca de valor más rápida que tenemos.»</p>"),
         ("El capital de trabajo (KTNO)", ktno_txt),
         ("Decisión que pide", f"<p>Meta de días de cobro por plaza y cobrar el plazo en la lista de precios ({esc(SUPUESTOS['recargo_plazo'][0])}). Un límite al peso de un solo proveedor en el financiamiento.</p>")]))
    # ④ RONIC
    sec_p.append(cap("p4", "Vista 2 · Pentágono · ④ vértice", f"RONIC de tres años: {pc(f['ronic3'])}",
        "pestaña <b>Pentágono</b>, «RONIC contra WACC» (tres años móviles, total y repetible) e «Índice del pentágono» (índice y coherencia, neutral 0,25).",
        [("Qué muestra", "<p>Lo que rindió cada dólar de capital nuevo en los últimos tres años: el cambio del NOPAT dividido por el cambio del capital. Es el indicador que dice si crecer crea o destruye valor. El libro pide el de tres años, nunca el anual solo. Se calcula sólo cuando tiene sentido: la base de hace 36 meses es un capital promedio completo (desde jun-13), hubo capital nuevo material (más de 20 % del de partida) y el capital creció. Si el capital bajó, es desinversión y el RONIC queda vacío.</p>"),
         ("La cifra", f"<p><b>RONIC 3 años {pc(f['ronic3'])}</b> = (NOPAT 12 m a {mes_c(ref)} − NOPAT 12 m a {mes_c(suma_mes(ref, -36))}) ÷ (capital promedio a {mes_c(ref)} − capital promedio a {mes_c(suma_mes(ref, -36))}); repetible {pc(f['ronic_rep3'])}; WACC {pc(f['wacc'], 2)}. Del lado anual (Rentabilidad, EJ{str(ejc)[2:]}): RONIC 3 años {pc(e26['ronic3'])}, tasa de reinversión {pc(e26['reinversion'], 0)} del NOPAT de tres años, crecimiento de ventas {pc(e26['g_ventas'])} y del NOPAT {pc(e26['g_nopat'])}.</p>"
          f"<p>Índice del pentágono {x_(f['ip'])} y coherencia {x_(f['coherencia'])} (cuánto se parecen entre sí los cinco vértices).</p>"),
         ("Lectura económica", f"<p>Desde EJ{str(ejc - 2)[2:]} el capital creció {mu(e26['dK3'], 1)} y el NOPAT no lo acompañó: se invirtió {pc(e26['reinversion'], 0)} de lo ganado (más de lo que se ganó, con crédito de proveedores y bancos) para obtener menos resultado. El capital nuevo fue, sobre todo, deudores y stock. Con RONIC debajo del WACC, la regla es no crecer en capital hasta corregir el rendimiento.</p>"),
         ("Qué decir", "<p>«En los últimos tres años pusimos mucho más capital en la calle —más crédito a clientes y más stock— y el resultado no subió. Ese capital nuevo rinde menos que su costo. Antes de financiar más crecimiento, tenemos que hacer rendir el que ya pusimos.»</p>"),
         ("Si preguntan", "<p><b>¿Por qué antes daba valores tan altos?</b> Porque se calculaba contra bases de 2011–2012 con capital incompleto y con aumentos de capital chicos: un cociente sobre un denominador chico da cualquier cosa (en oct-16, 2,8 M de capital nuevo con el NOPAT cayendo 7,3 M daba −265 %). Con la regla corregida, el repetible queda entre −34 % y +63 %. Los picos que quedan en el total (ene–mar 2024) son rentas de la macro, como la licuación de la devaluación de dic-23, que suben el NOPAT sin capital nuevo detrás.</p>"),
         ("Decisión que pide", "<p>Crear el <b>Comité de inversiones</b> (responde la alerta ④): ningún aumento de capital —una plaza nueva, una línea de crédito a clientes, un stock de campaña— se aprueba sin su RONIC esperado frente al WACC, y se revisa a 1, 2 y 3 años contra el real (registro de inversiones).</p>")]))
    # ⑤ probabilidad
    ct = sorted(MC["contribucion"].items(), key=lambda t: -t[1])
    sec_p.append(cap("p5", "Vista 2 · Pentágono · ⑤ vértice", f"Probabilidad de EVA negativo: {pc(f.get('p_eva_neg_mc') or MC['p_eva_neg'])}",
        "pestaña <b>Pentágono</b>, «La probabilidad en el tiempo», «Monte Carlo: los 10.000 EVA posibles» (histograma, en rojo la destrucción) y «Qué mueve el riesgo» (tornado).",
        [("Qué muestra", "<p>La probabilidad de que el EVA de doce meses sea negativo: la analítica, con la historia, y la del Monte Carlo de los próximos doce meses, que simula 10.000 años posibles con las correlaciones entre margen, ciclo y riesgo país.</p>"),
         ("La cifra", f"<p><b>Cifra oficial: la del Monte Carlo.</b> Referencia histórica: analítica {pc(f['p_eva_neg'])} = Φ(−spread ÷ σ), con σ = {_n(f['sigma_tot'] * 100, 2)} pp (variaciones de doce meses más el error de medición). <b>Monte Carlo (calculado con el último mes, {mes_l(ult)}):</b> P(EVA &lt; 0) {pc(MC['p_eva_neg'])}; EVA esperado {mu(MC['media'])}; P5 {mu(MC['p5'])}, P95 {mu(MC['p95'])}; EVA en riesgo {mu(MC['ear'])}; CVaR {mu(MC['cvar'])}. Calificación de valor <b>{esc(MC['calificacion'])}</b>. {_n(MC['n'], 0)} iteraciones, semilla {esc(MC['semilla'])}, correlaciones por Cholesky y riesgo país con una t de Student de 4 grados de libertad.</p>"
          + tabla(["Motor", "Cuánto baja el desvío del EVA al fijarlo"], [[esc(k), mu(v)] for k, v in ct])),
         ("Lectura económica", f"<p>El riesgo de DESAB es operativo, no macro: fijar el margen NOPAT baja el desvío del EVA en {mu(ct[0][1])}, mientras que fijar el riesgo país lo baja en {mu(MC['contribucion'].get('Riesgo país', 0))}. El riesgo país cambia el monto del EVA, no su signo. Lo que decide si DESAB crea valor es el margen.</p>"),
         ("Qué decir", f"<p>«Si los próximos doce meses se parecen a los últimos, hay {_n(MC['p_eva_neg'] * 100, 0)} chances en 100 de seguir destruyendo valor. Lo que más mueve esa probabilidad no es el dólar ni el riesgo país: es nuestro margen. Por eso el plan se concentra en el margen.»</p>"),
         ("Decisión que pide", "<p>Incluir P(EVA &lt; 0) entre los límites de apetito de riesgo del Directorio (alerta por encima de 50 %) y revisar el Monte Carlo en cada cierre trimestral.</p>")]))
    add("pentagono", "Pentágono del valor (cinco vértices)", "".join(sec_p))

    # ================================================================ 3 · ROIC REPETIBLE
    CORTO = {"Margen insumos a reposición": "Margen insumos", "Margen granos": "Granos", "Servicios y bonificaciones": "Servicios y bonif.",
             "Estructura (TC real de EJ26)": "Estructura", "Financiación de proveedores": "Financ. proveed.", "Tenencia de stock": "Tenencia",
             "Remedición en pesos": "Remedición", "Intereses en pesos": "Intereses en $", "Licuación de estructura": "Licuación"}
    pasos = [(CORTO.get(k, k), aporte[k] * 100, False) for k in REP] + [("ROIC repetible", rep_pp * 100, True)] + \
            [(CORTO.get(k, k), aporte[k] * 100, False) for k in NOREP] +[("ROIC", (rep_pp + norep_pp) * 100, True), ("WACC", -f["wacc"] * 100, False), ("Spread", (rep_pp + norep_pp - f["wacc"]) * 100, True)]
    fig_casc = svg_cascada(pasos, fmt=lambda v: _n(v, 1), ancho=700, alto=260,
                           llaves=[(0, len(REP) - 1, f"Repetible {pc(rep_pp)}", "depende de DESAB"), (len(REP) + 1, len(REP) + len(NOREP), f"Macro {pc(norep_pp)}", "no se repite")])
    tcau = tabla(["Causa", "Resultado 12 m (antes de impuesto)", "Aporte al ROIC", "Qué es"],
                 [[("● " if k in REP else "○ ") + esc(k), mu(c12.get(k)), pp(aporte[k]), esc(S["explica"].get(k, ""))] for k in REP + NOREP])
    mm = [m for m in sorted(M) if f"{ejr - 2}-07" <= m <= ref]
    fig_mes = svg_barras([mes_c(m) for m in mm], [("rep", [sum(M[m]["mes"]["causas"].get(k, 0) for k in REP) for m in mm], AZUL2), ("norep", [sum(M[m]["mes"]["causas"].get(k, 0) for k in NOREP) for m in mm], GRIS)],
                         linea=("EVA del mes", [M[m]["mes"]["eva"] for m in mm], TINTA), fmt=lambda v: _n(v, 1)) + leyenda([("Repetible (resultado del mes)", AZUL2), ("No repetible", GRIS), ("EVA del mes (línea)", TINTA)])
    fig_hist = svg_barras(["EJ" + str(x["ej"])[2:] for x in ejs], [("Repetible", [x["roic_rep"] * 100 for x in ejs], AZUL2), ("No repetible", [x["roic_norep"] * 100 for x in ejs], GRIS)],
                          linea=("WACC", [x["wacc"] * 100 for x in ejs], ROJO), fmt=lambda v: _n(v, 0) + " %") + leyenda([("ROIC repetible", AZUL2), ("ROIC no repetible (macro)", GRIS), ("WACC (línea)", ROJO)])
    meses_ej = [m for m in sorted(M) if f"{ejr - 1}-07" <= m <= ult]
    tmes = tabla(["Mes", "Ventas", "NOPAT del mes", "repetible", "Cargo por capital", "EVA del mes", "Estado"],
                 [[mes_c(m), mu(M[m]["mes"]["ventas"], 1), mu(M[m]["mes"]["nopat"]), mu(M[m]["mes"]["nopat_rep"]), mu(M[m]["mes"]["cargo"]), mu(M[m]["mes"]["eva"]),
                   esc((D["CM"].get(m) or {}).get("estado", "cerrado" if m <= D["cierre"].get("cerrado_hasta", "") else "abierto").replace("_", " ")) + (" · sin costo propio" if m in D["sin_costo"] else "")] for m in meses_ej])
    thist = tabla(["Ejercicio", "Ventas", "Capital", "ROIC", "repetible", "WACC", "EVA", "EVA repetible"],
                  [["EJ" + str(x["ej"])[2:], mu(x["ventas"], 1), mu(x["K"], 1), pc(x["roic"]), pc(x["roic_rep"]), pc(x["wacc"]), mu(x["eva"]), mu(x["eva_rep"])] for x in ejs])
    add("roic", "ROIC repetible y no repetible", cap("roic", "Vista 3 · ROIC repetible y no repetible", "Cuánto fue mérito y cuánto macro",
        "pestaña <b>ROIC repetible</b>: «Del ROIC repetible al spread» (cascada por causa, con selector 12 meses / sólo el mes / ejercicio), «Las causas de cada mes» (barras apiladas con la línea del EVA del mes y la tabla) y «Quince ejercicios» (barras por ejercicio contra el WACC).",
        [("Qué muestra", "<p>El ROIC separado en lo que depende de DESAB (margen de insumos a costo de reposición, granos, servicios y bonificaciones, estructura llevada al dólar real de EJ26, financiación de proveedores) y lo que puso la macro (tenencia de stock, remedición de saldos en pesos, intereses en pesos, licuación de la estructura). Cada escalón se abre en cuentas, asientos, cliente o proveedor y comprobante.</p>" + tcau),
         ("La cifra", f"<p>Doce meses a {mes_l(ref)}: <b>ROIC repetible {pc(rep_pp, 2)}</b> + no repetible {pp(norep_pp)} = ROIC {pc(rep_pp + norep_pp, 2)}; menos WACC {pc(f['wacc'], 2)} = spread {pp(rep_pp + norep_pp - f['wacc'])}. Aporte de cada causa = resultado antes de impuesto × (1 − 35 %) ÷ capital promedio {mu(K, 1)}.</p>"
          f"<p>Ejercicio cerrado EJ{str(ejc)[2:]}: ROIC {pc(e26['roic'])} (repetible {pc(e26['roic_rep'])}), WACC {pc(e26['wacc'], 2)}, EVA {mu(e26['eva'])} (repetible {mu(e26['eva_rep'])}). Cifras oficiales de Rentabilidad, conciliadas con la serie mensual (diferencia máxima {_n(S.get('control_max', 0), 4)} M USD).</p>"),
         ("Lectura económica", f"<p>La estructura es la causa que más resta: {mu(c12['Estructura (TC real de EJ26)'], 1)} en doce meses, {pc(-c12['Estructura (TC real de EJ26)'] / f['ventas'])} de la venta. El margen de insumos a reposición ({mu(c12['Margen insumos a reposición'], 1)}) y servicios y bonificaciones ({mu(c12['Servicios y bonificaciones'], 1)}) no alcanzan para pagarla y además cubrir el capital. Servicios y bonificaciones {'cayeron' if a and c12['Servicios y bonificaciones'] < a['causas12']['Servicios y bonificaciones'] else 'subieron'} frente a hace un año ({mu(a['causas12']['Servicios y bonificaciones'] if a else None, 1)} → {mu(c12['Servicios y bonificaciones'], 1)}): depende de la negociación anual con los proveedores y de cómo se registran los rebates.</p>"),
         ("Por qué", f"<p>Quince ejercicios cuentan la misma historia: desde junio de 2016, el spread total fue positivo {n_pos} de {len(hist)} meses, pero el repetible sólo {n_rep}. Entre EJ19 y EJ{str(ejc)[2:]}, las rentas sumaron: licuación de la estructura {mu(rent_tot['licuacion'], 1)}, intereses en pesos {mu(rent_tot['intereses'], 1)}, remedición {mu(rent_tot['remedicion'], 1)} y tenencia {mu(rent_tot['tenencia'], 1)} (antes de impuestos). El margen sin rentas siempre fue fino y la caída reciente es el fin de las rentas.</p>" + thist),
         ("Qué decir", f"<p>«Durante años, la inflación y el dólar nos dieron ganancias que no dependían de nosotros: el peso licuaba los gastos y el stock se revalorizaba. Eso se terminó. Hoy lo que depende de nosotros rinde {_n(rep_pp * 100, 1)} % sobre el capital y el capital cuesta {_n(f['wacc'] * 100, 1)} %. La causa número uno es que la estructura es grande para el margen que dejamos.»</p>"),
         ("Decisión que pide", "<p>Que el presupuesto y las metas se fijen sobre el resultado repetible, sin rentas (el plan ya usa rentas = 0), y que la estructura tenga un tope en dólares reales atado al margen de la venta.</p>"),
         ("Si preguntan", f"<p><b>¿Por qué un mes da EVA positivo y el año negativo?</b> Porque en un mes el capital se cobra por un doceavo y la venta es estacional; además, los meses sin costo propio cargado inflan el margen. Mes a mes, ejercicio en curso:</p>" + tmes)],
        fig_casc + leyenda([("Repetible", AZUL3), ("Total", AZUL), ("Resta", ROJO)]) + "<p class='pie'>Cascada del ROIC de doce meses, en puntos porcentuales sobre el capital promedio.</p>" + fig_mes + "<p class='pie'>Resultado de cada mes por causa (M USD, antes de impuestos) y EVA del mes, desde julio de " + str(ejr - 2) + ".</p>" + fig_hist + "<p class='pie'>ROIC por ejercicio contra el WACC de cada ejercicio.</p>"))

    # ================================================================ 3b · PALANCAS DEL ROIC REPETIBLE
    from pentagono import palancas as PLM
    PR = PLM.calcular(ref)
    ph, prb, pP, pS = PR["hoy"], PR["ref_buenos"], PR["plan"], PR["sensibilidad"]
    pbt = " y ".join("EJ" + str(e)[2:] for e in PR["buenos"]) or "ninguno"
    pfil = PR["ejercicios"] + [ph]
    pcats = ["EJ" + str(e["ej"])[2:] for e in PR["ejercicios"]] + ["12m " + mes_c(ref)]
    fig_p1 = svg_lineas(pcats, [("ROIC rep.", [x["roic_rep"] * 100 for x in pfil], AZUL, False), ("contable", [x["roic_rep_contable"] * 100 for x in pfil], GRIS, True),
                                ("WACC", [x["wacc"] * 100 for x in pfil], ROJO, True)], fmt=lambda v: _n(v, 1) + " %", etiq_cada=2)
    pg = PR["brecha"]
    pks = [k for k in PLM.CAUSAS + PLM.PLAZOS if abs(pg[k]) > 0.0005]
    pnm = sum(1 for k in pks if k in PLM.CAUSAS)
    pnom = lambda k: PLM.CORTO.get(k, PLM.PLAZO_N.get(k, k))
    psM, psK = sum(pg[k] for k in PLM.CAUSAS), sum(pg[k] for k in PLM.PLAZOS)
    fig_p2 = svg_cascada([("ROIC rep. hoy", ph["roic_rep"] * 100, True)] + [(pnom(k), pg[k] * 100, False) for k in pks] + [("ROIC rep. " + pbt, prb["roic_rep"] * 100, True)],
                         fmt=lambda v: _n(v, 1), ancho=700, alto=250,
                         llaves=[pnm and (1, pnm, f"Margen {pp(psM)}", "se compensa" if abs(psM) < 0.005 else ("falta margen" if psM > 0 else "sobra margen")),
                                 len(pks) > pnm and (pnm + 1, len(pks), f"Capital {pp(psK)}", "acá está la brecha" if psK > 0 else "el capital no es el problema")])
    pV = [v for v in PR["valor"] if (v["tipo"] == "margen" or v.get("mueve")) and abs(v["d_eva"]) > 0.005]
    pne = sum(1 for v in pV if v["tipo"] == "margen")
    fig_p3 = svg_cascada([("EVA rep. hoy", ph["eva_rep"], True)] + [(v["nombre"].replace("Días de ", "").capitalize(), v["d_eva"], False) for v in pV] + [("EVA rep. meta EJ28", pP["EJ28"]["eva_rep"], True)],
                         fmt=lambda v: _n(v, 2), ancho=700, alto=250,
                         llaves=[pne and (1, pne, f"Margen {mu(sum(v['d_eva'] for v in pV if v['tipo'] == 'margen'))}", "sostenerlo sin granos"),
                                 len(pV) > pne and (pne + 1, len(pV), f"Capital {mu(sum(v['d_eva'] for v in pV if v['tipo'] == 'plazo'))}", f"libera {mu(-sum(v['d_Ke'] for v in pV), 1)} de capital")])
    tmeta = tabla(["Palanca", "Área que la mueve", "Hoy", "Meta EJ27", "Meta EJ28", "ΔEVA (M USD/año)", "Responsable"],
                  [[esc(v["nombre"]), esc(v["area"]), (pc(v["hoy"], 2) if v["tipo"] == "margen" else dias(v["hoy"], 0)),
                    (pc(pP["EJ27"]["margen"][v["palanca"]], 2) if v["tipo"] == "margen" else dias(pP["EJ27"]["dias"][v["palanca"]], 0)),
                    (pc(v["meta"], 2) if v["tipo"] == "margen" else dias(v["meta"], 0)), _n(v["d_eva"], 2), "Cliente"] for v in PR["valor"] if v["tipo"] == "margen" or v.get("mueve")])
    tplan = tabla(["Indicador", f"12 m a {mes_c(ref)}", "Promedio " + pbt, "Meta EJ27", "Meta EJ28"], [
        ["Margen repetible (después de impuesto)", pc(ph["margen_rep"], 2), pc(prb["margen_rep"], 2), pc(pP["EJ27"]["margen_rep"], 2), pc(pP["EJ28"]["margen_rep"], 2)],
        ["Días de capital", dias(ph["dias_K"], 0), dias(prb["dias_K"], 0), dias(pP["EJ27"]["dias_K"], 0), dias(pP["EJ28"]["dias_K"], 0)],
        ["Rotación (veces por año)", x_(ph["rotacion"]), x_(prb["rotacion"]), x_(pP["EJ27"]["rotacion"]), x_(pP["EJ28"]["rotacion"])],
        ["Capital económico", mu(ph["Ke"], 1), "–", mu(pP["EJ27"]["Ke"], 1), mu(pP["EJ28"]["Ke"], 1)],
        ["ROIC repetible", pc(ph["roic_rep"]), pc(prb["roic_rep"]), pc(pP["EJ27"]["roic_rep"]), pc(pP["EJ28"]["roic_rep"])],
        ["WACC", pc(ph["wacc"]), pc(prb["wacc"]), pc(pP["EJ27"]["wacc"]), pc(pP["EJ28"]["wacc"])],
        ["EVA repetible (M USD por año)", _n(ph["eva_rep"], 2), "–", _n(pP["EJ27"]["eva_rep"], 2), _n(pP["EJ28"]["eva_rep"], 2)]])
    add("palancas", "Palancas del ROIC repetible", cap("palancas", "Vista 3b · Palancas del ROIC repetible", "Qué hizo DESAB cuando creó valor sin la macro, y cómo repetirlo",
        "pestaña <b>Palancas del ROIC</b>: seis indicadores arriba, «ROIC repetible contra WACC», «De hoy a los ejercicios buenos» (cascada con las llaves de margen y de capital), «Margen repetible por causa», «Días de capital», la tabla de metas por palanca, «EVA repetible: hoy → meta EJ28» y el documento del método (al pie, para imprimir).",
        [("Qué muestra", f"<p>Por qué hubo ejercicios en los que el negocio repetible —sin rentas de la macro— rindió más que el WACC, qué palancas lo explicaron y cuánto vale repetirlas. Usa el <b>capital económico</b>: el capital del pentágono más los cheques de clientes no vencidos. Hasta EJ21 el productor pagaba con cheques diferidos a 190–210 días; ese crédito salía de «deudores» y el capital de esos años quedaba subestimado.</p>"
          f"<figure>{fig_p1}{leyenda([('ROIC repetible, capital económico', AZUL), ('ROIC repetible, capital contable', GRIS), ('WACC', ROJO)])}<figcaption class='pie'>% anual · 12 meses al cierre de cada ejercicio (junio) y 12 meses a {mes_l(ref)}.</figcaption></figure>"),
         ("La cifra", f"<p><b>ROIC repetible = margen repetible × rotación.</b> Hoy: {pc(ph['margen_rep'], 2)} × {x_(ph['rotacion'])} = <b>{pc(ph['roic_rep'])}</b>, contra un WACC de {pc(ph['wacc'])} (spread {pp(ph['spread'])}, EVA repetible {mu(ph['eva_rep'])}). "
          f"Sólo <b>{pbt}</b> superaron el WACC con el negocio repetible; su promedio fue {pc(prb['margen_rep'], 2)} × {x_(prb['rotacion'])} = {pc(prb['roic_rep'])}.</p>"
          f"<figure>{fig_p2}<figcaption class='pie'>Puente del ROIC repetible de hoy al promedio de {pbt}, en puntos de ROIC. Atribución exacta: Δmargen × rotación media + margen medio × Δrotación (control {pp(pg['_control'], 4)}).</figcaption></figure>"),
         ("Lectura económica", (f"<p><b>La diferencia no está en el margen, está en el capital.</b> El margen repetible de hoy ({pc(ph['margen_rep'], 2)}) ya es el de los ejercicios buenos ({pc(prb['margen_rep'], 2)}); lo que cambió es cuánto capital hace falta para vender: " if ph['margen_rep'] >= prb['margen_rep'] * 0.97 else
           f"<p><b>Falta margen y sobra capital.</b> El margen repetible de hoy es {pc(ph['margen_rep'], 2)} contra {pc(prb['margen_rep'], 2)} en los ejercicios buenos ({pp(psM)} de ROIC){', pero la mayor parte de la brecha es capital' if psK > psM else ', y además sobra capital'} ({pp(psK)}): ") + f"{dias(ph['dias_K'], 0)} de ventas inmovilizadas contra {dias(prb['dias_K'], 0)}, casi todo crédito al cliente ({dias(ph['dias']['credito'], 0)} contra {dias(prb['dias']['credito'], 0)}). "
          f"Con el margen de hoy, {dias(pS['dias_equilibrio'], 0)} de capital igualan el WACC. Un punto de margen vale lo que {_n(pS['dias_equivalentes_a_un_punto'], 0)} días de capital; diez días menos liberan {mu(pS['diez_dias_K'], 2)} y suman {mu(pS['diez_dias_eva'], 2)} de EVA por año.</p>"),
         ("Por qué", f"<p>El margen se compone distinto: los ejercicios buenos tenían más margen de insumos ({pc(prb['margen']['Margen insumos a reposición'], 1)} de las ventas antes de impuesto; hoy {pc(ph['margen']['Margen insumos a reposición'], 1)}) y más servicios y bonificaciones ({pc(prb['margen']['Servicios y bonificaciones'], 1)}; hoy {pc(ph['margen']['Servicios y bonificaciones'], 1)}), con una estructura más pesada. Hoy la estructura pesa {pc(-ph['margen']['Estructura (TC real de EJ26)'], 1)} de las ventas{', la más liviana de la serie' if -ph['margen']['Estructura (TC real de EJ26)'] <= min(-e['margen']['Estructura (TC real de EJ26)'] for e in PR['ejercicios']) else ''}." + (f" El margen se apoya en granos ({pc(ph['margen']['Margen granos'], 1)} de las ventas, cuando su mediana es {pc(PR['mediana']['margen']['Margen granos'], 1)}): si vuelve a lo normal, insumos y servicios tienen que cubrirlo." if ph['margen']['Margen granos'] > PR['mediana']['margen']['Margen granos'] + 0.005 else "") + "</p>"),
         ("Metas", f"<p>Cada palanca va a lo que DESAB ya logró en uno de cada cuatro ejercicios (cuartil favorable de EJ14–EJ26), nunca peor que hoy; el margen total se sostiene sin contar con granos; EJ27 cierra la mitad del camino y EJ28 todo, con las ventas de hoy. ΔEVA = ΔNOPAT − WACC × Δcapital.</p>"
          + tmeta + f"<figure>{fig_p3}<figcaption class='pie'>Puente del EVA repetible de hoy a la meta EJ28, M USD por año.</figcaption></figure>" + tplan),
         ("Qué decir", f"<p>«DESAB creó valor sin la macro cuando vendía con {'el mismo margen que hoy' if ph['margen_rep'] >= prb['margen_rep'] * 0.97 else 'un margen algo mejor que el de hoy'} pero con mucho menos capital: cobraba en {_n(prb['dias']['credito'], 0)} días y no en {_n(ph['dias']['credito'], 0)}. Si {'sostenemos' if ph['margen_rep'] >= prb['margen_rep'] * 0.97 else 'recuperamos'} el margen sin depender de granos y volvemos a los plazos que ya tuvimos, el ROIC repetible pasa a {pc(pP['EJ28']['roic_rep'])} en EJ28 y liberamos {mu(ph['Ke'] - pP['EJ28']['Ke'], 1)} de capital.»</p>"),
         ("Decisión que pide", "<p>Aprobar las metas por palanca como compromiso de gestión de EJ27 y EJ28, con un responsable por área y seguimiento mensual en el tablero. Crecer en ventas sólo si el capital nuevo rinde más que el WACC.</p>"),
         ("Si preguntan", f"<p><b>¿Bajar los días de crédito no baja el precio?</b> El cotizador cobra el plazo a WACC × días ÷ 365: acortar el plazo baja el recargo en la misma medida que el costo del capital. El riesgo real es comercial —perder clientes que buscan financiación—; por eso EJ27 pide sólo la mitad del camino.<br><b>¿Por qué no copiar el mejor año?</b> Porque un año récord suele tener una causa irrepetible (EJ16 tuvo un margen de granos excepcional).</p>")]))

    # ================================================================ 4 · RESULTADOS Y PRESUPUESTO
    lin = ["Ventas", "Margen bruto", "Bonificaciones y otros ingresos", "Contribución marginal", "Gastos fijos", "EBITDA", "EBIT", "Resultados financieros", "Resultado neto"]
    tres = tabla(["Línea (M USD)"] + ["EJ" + str(e)[2:] for e in sorted(ejres)] + [f"jul–{MES3[int(ref[5:7]) - 1]} EJ{str(ejr - 1)[2:]}", f"jul–{MES3[int(ref[5:7]) - 1]} EJ{str(ejr)[2:]}"],
                 [[l] + [_n(ejres[e][l], 2) for e in sorted(ejres)] + [_n(ra[l], 2), _n(rr[l], 2)] for l in lin]
                 + [["Margen bruto % venta"] + [pc(ejres[e]["Margen bruto"] / ejres[e]["Ventas"]) for e in sorted(ejres)] + [pc(ra["Margen bruto"] / ra["Ventas"]), pc(rr["Margen bruto"] / rr["Ventas"])],
                    ["EBITDA % venta"] + [pc(ejres[e]["EBITDA"] / ejres[e]["Ventas"]) for e in sorted(ejres)] + [pc(ra["EBITDA"] / ra["Ventas"]), pc(rr["EBITDA"] / rr["Ventas"])]])
    # presupuesto EJ en curso contra real en el tramo
    pr_rows = []
    for p in R["presupuestos"]:
        if p.get("ej") != ejr or not p.get("meses"):
            continue
        mm_ = [m for m in p["meses"] if ini <= m <= ref]
        if not mm_:
            continue
        g = lambda l: sum((p["lineas"].get(l) or [0] * len(p["meses"]))[p["meses"].index(m)] or 0 for m in mm_) / 1e6
        if abs(g("Ventas") - rr["Ventas"]) < 0.05 or any(abs(float(r_[1].replace(".", "").replace(",", ".").replace("−", "-")) - g("Ventas")) < 1e-6 and abs(float(r_[2].replace(".", "").replace(",", ".").replace("−", "-")) - g("EBITDA")) < 0.005 for r_ in pr_rows):
            continue        # reforecast que ya trae lo real del tramo, o versión idéntica a otra ya listada
        pr_rows.append([esc(p["id"]) + " · " + esc(p["nombre"][:90]), _n(g("Ventas"), 1), _n(g("EBITDA"), 2), _n(rr["Ventas"] - g("Ventas"), 1), _n(rr["EBITDA"] - g("EBITDA"), 2)])
    tpr = (tabla(["Versión", "Ventas ppto", "EBITDA ppto", "Desvío ventas (real − ppto)", "Desvío EBITDA"], pr_rows) + "<p class='nota'>M USD. No se listan las versiones de reforecast, que ya traen lo real del tramo, ni las idénticas a otra.</p>") if pr_rows else "<p>Sin presupuesto cargado para el tramo.</p>"
    # creación de valor real por ejercicio (pestaña Resultados): ROIC = NOPAT ÷ capital promedio, WACC = cargo ÷ capital, EVA = NOPAT − cargo
    RR = D["res"]
    vfil = []
    for e in list(range(ejc - 4, ejc + 1)) + [ejr]:
        mm = [i for i, m in enumerate(RR["meses"]) if f"{e - 1}-07" <= m <= min(f"{e}-06", ref)]
        if not mm:
            continue
        g_ = lambda l: [RR["real"].get(l, [None] * len(RR["meses"]))[i] for i in mm]
        nop, kap, car = g_("NOPAT"), g_("Capital"), g_("Cargo por capital")
        if any(v is None for v in nop + kap + car):
            continue
        kp_ = sum(kap) / len(kap); n_ = len(mm)
        vfil.append(["EJ" + str(e)[2:] + ("" if n_ == 12 else f" (jul–{MES3[int(ref[5:7]) - 1]})"), _n(sum(nop) / 1e6, 2), _n(kp_ / 1e6, 1), pc(sum(nop) / kp_ * 12 / n_), pc(sum(car) / kp_ * 12 / n_), _n((sum(nop) - sum(car)) / 1e6, 2)])
    valor_txt = ("<p>En <b>Resultados</b>, la sección «Creación de valor» pone el ROIC contra el WACC de cada ejercicio (barras verdes cuando lo supera, rojas cuando no; la línea punteada es el WACC) y el EVA real contra el presupuesto. "
                 "Fórmulas: ROIC = NOPAT ÷ capital promedio (anualizado si el período es parcial); WACC = cargo por capital ÷ capital promedio; EVA = NOPAT − cargo.</p>"
                 + (tabla(["Ejercicio", "NOPAT (M USD)", "Capital promedio (M USD)", "ROIC", "WACC", "EVA (M USD)"], vfil) if vfil else "")
                 + "<p class='nota'>El ROIC presupuestado todavía no es comparable con el real: el motor del presupuesto usa un capital (≈ 37 M USD por mes) menor que el de la plataforma (≈ 62 M USD). Se alinea antes de fijar metas de EVA en el presupuesto.</p>")
    add("resultados", "Resultados, presupuesto y palancas", cap("resultados", "Vista 4 · Resultados y presupuesto", "De la venta al resultado, contra el presupuesto",
        "pestañas <b>Resultados</b> («Márgenes sobre la venta» y las barras por ejercicio, con el selector de líneas, ejercicios y período) y <b>Presupuesto</b> («Mes a mes», «Del presupuesto a lo real», «Qué mueve el EVA, y cuánto», «Tipo de cambio e inflación previstos» y «EJ27: presupuesto por organigrama contra real»).",
        [("Qué muestra", "<p>El estado de resultados de gestión en dólares: ventas, margen bruto, bonificaciones, contribución marginal, gastos fijos y semifijos, EBITDA, EBIT, financieros y resultado neto. Se compara siempre lo comparable: el mismo tramo del ejercicio (julio a la fecha), el ejercicio completo, mes a mes o un mismo mes de cada año. El presupuesto se muestra con notación IBCS: real sólido, presupuesto con contorno, desvío favorable verde y desfavorable rojo.</p>" + tres),
         ("La cifra", f"<p>Julio a {MESES[int(ref[5:7]) - 1]} de {ref[:4]} contra el mismo tramo del ejercicio anterior: ventas {mu(rr['Ventas'], 1)} contra {mu(ra['Ventas'], 1)} ({pc(rr['Ventas'] / ra['Ventas'] - 1)}); margen bruto {pc(rr['Margen bruto'] / rr['Ventas'])} contra {pc(ra['Margen bruto'] / ra['Ventas'])} de la venta; bonificaciones y otros ingresos {mu(rr['Bonificaciones y otros ingresos'])} contra {mu(ra['Bonificaciones y otros ingresos'])}; EBITDA {mu(rr['EBITDA'])} contra {mu(ra['EBITDA'])}. Presupuestos del ejercicio en el mismo tramo:</p>" + tpr),
         ("Lectura económica", f"<p>El EBITDA de un ejercicio completo de DESAB es chico frente a la venta (EJ{str(ejc)[2:]}: {pc(ejres[ejc]['EBITDA'] / ejres[ejc]['Ventas'])}): cualquier punto de margen o de bonificación se nota entero en el resultado. El primer trimestre del ejercicio es estacionalmente débil; la comparación válida es contra el mismo tramo del año anterior, no contra el promedio.</p>"),
         ("Por qué", f"<p>Las bonificaciones y otros ingresos del tramo {'cayeron' if rr['Bonificaciones y otros ingresos'] < ra['Bonificaciones y otros ingresos'] else 'subieron'} ({mu(ra['Bonificaciones y otros ingresos'])} → {mu(rr['Bonificaciones y otros ingresos'])}) y los gastos variables {'subieron' if rr['Gastos variables'] < ra['Gastos variables'] else 'bajaron'} ({mu(-ra['Gastos variables'])} → {mu(-rr['Gastos variables'])}). Parte de las bonificaciones de proveedores pasaron a notas de crédito con artículo y se ven en el margen bruto, no en esta línea: hay que leer margen bruto y bonificaciones juntos (contribución marginal).</p>"),
         ("Qué decir", f"<p>«En el primer tramo del ejercicio vendimos {_n((rr['Ventas'] / ra['Ventas'] - 1) * 100, 1)} % {'más' if rr['Ventas'] >= ra['Ventas'] else 'menos'} que el año pasado, pero la contribución marginal fue {mu(rr['Contribución marginal'])} contra {mu(ra['Contribución marginal'])}. Crecer en venta no alcanza: lo que define el año es la contribución por dólar vendido y la estructura.»</p>"),
         ("Creación de valor", valor_txt),
         ("Decisión que pide", "<p>Aprobar las palancas del simulador como compromisos con responsable: medio punto de margen, diez días menos de cobro, cinco de stock y 5 % menos de estructura (valores iniciales del simulador), y revisar el desvío por organigrama todos los meses.</p>")]))

    # ================================================================ 5 · CAJA
    caja_txt = ""
    for m in (ref, ult):
        c = D["caja"].get(m)
        if not c or not c.get("vista"):
            continue
        v = c["vista"]; con = [k for k in c["conceptos"] if k["id"] in v["filas"]]
        tot = {(k["grupo"], k["n"]): sum(x or 0 for x in v["filas"][k["id"]]) / 1e6 for k in con}
        I = sum(x for (g_, _), x in tot.items() if g_ == "ingresos"); Eg = sum(x for (g_, _), x in tot.items() if g_ == "egresos")
        top = sorted([(n, x) for (g_, n), x in tot.items() if g_ != "internos"], key=lambda t: -abs(t[1]))[:6]
        caja_txt += f"<p><b>{Mes_l(m)}</b>: saldo inicial {mu(v['saldo_inicial'] / 1e6)}, ingresos {mu(I)}, egresos {mu(-Eg)}, saldo final {mu(v['saldo'][-1] / 1e6)} (mínimo del mes {mu(min(v['saldo']) / 1e6)}). Lo más grande: " + "; ".join(f"{esc(n)} {mu(x)}" for n, x in top) + ".</p>"
    caja_flag = ""
    cr_ = D["caja"].get(ref)
    if cr_ and cr_.get("vista") and cr_["vista"]["saldo"][-1] < cr_["vista"]["saldo_inicial"]:
        caja_flag = ", como en " + mes_l(ref)
    if not caja_txt:
        caja_txt = "<p>Leé en el tablero el saldo inicial, ingresos, egresos, saldo final y mínimo del mes (la guía se generó sin conexión a Tesorería).</p>"
    add("caja", "Caja diaria", cap("caja", "Vista 5 · Caja diaria", "La caja, día por día",
        "pestaña <b>Caja diaria</b>: «El saldo» (línea al cierre de cada día) y «Lo que entra y lo que sale» (barras diarias por concepto), con la tabla de conceptos.",
        [("Qué muestra", "<p>El flujo de fondos directo del mes: cobranzas, cheques, tarjetas agro, granos y préstamos que entran; proveedores, productores, sueldos, impuestos y deuda que salen; y los movimientos entre cuentas propias. Todo en dólares (las cuentas en pesos al tipo de cambio de la foto). El saldo incluye la cartera de cheques de terceros.</p>"),
         ("La cifra", caja_txt + f"<p>Disponible en bancos, sin cartera: {mu(SUPUESTOS['disponible_foto'][0])} contra una caja mínima de {mu(SUPUESTOS['caja_minima'][0])} ({esc(SUPUESTOS['disponible_foto'][1])}).</p>"),
         ("Lectura económica", "<p>La mitad de lo que se paga a proveedores se paga endosando cheques de clientes: la caja de DESAB es la cartera. Eso hace que la caja dependa del calendario de cobro de la cartera y de la cadena de pagos de los clientes. Un mes con más egresos que ingresos se financia bajando cartera o tomando préstamos de corto plazo.</p>"),
         ("Qué decir", "<p>«La caja se sostiene con la cartera de cheques y el crédito de los proveedores. Cuando los egresos superan a los ingresos{caja_flag}, la diferencia sale de la cartera. Necesitamos una caja mínima con un límite y un plan de financiamiento antes de la campaña, no durante.»</p>"),
         ("Decisión que pide", "<p>Aprobar la caja mínima como límite de apetito de riesgo y una línea comprometida para los meses de pozo (la proyección causal de Tesorería se contrasta todos los meses contra lo real).</p>")]))

    # ================================================================ 6 · ESTADOS RT 54
    eecc_txt = "<p>La app de cierre no respondió al generar la guía: leé las cifras en la pestaña.</p>"
    if TR:
        er, ea, fi, fa = TR["er"], TR["er_ant"], TR["financieros"], TR["financieros_ant"]
        g = lambda d_, k: d_.get(k, 0) / 1e9
        op = lambda d_: g(d_, "Ganancia bruta") + g(d_, "Gastos de comercialización") + g(d_, "Gastos de administración") + g(d_, "Gastos de logística")
        eecc_txt = (f"<p><b>{esc(TR['titulo'])}</b> (miles de millones de pesos de {esc(TR['col'])}; comparativo reexpresado al {esc(TR['col_ant_er'])}): ventas netas {_n(g(er, 'Ventas netas de bienes y servicios'))} contra {_n(g(ea, 'Ventas netas de bienes y servicios'))}; ganancia bruta {_n(g(er, 'Ganancia bruta'))} contra {_n(g(ea, 'Ganancia bruta'))}; "
                    f"resultado operativo (ganancia bruta − comercialización − administración − logística) {_n(op(er))} contra {_n(op(ea))}; resultados financieros y por tenencia, incluido el RECPAM, {_n(g(er, 'Resultados financieros y por tenencia (incluido el RECPAM)'))} contra {_n(g(ea, 'Resultados financieros y por tenencia (incluido el RECPAM)'))}; resultado del período {_n(g(er, 'Resultado del ejercicio'))} contra {_n(g(ea, 'Resultado del ejercicio'))}. Inflación de los últimos doce meses (FACPCE): {pc(TR['contexto'].get('inflacion_anual'))}.</p>")
        eecc_lect = (f"<p>El resultado contable del trimestre {'es positivo' if g(er, 'Resultado del ejercicio') > 0 else 'es negativo'} pero la operación da {_n(op(er))}: lo que lo {'sostiene' if g(er, 'Resultado del ejercicio') > op(er) else 'hunde'} son los resultados financieros, sobre todo el RECPAM ({_n(fi.get('RECPAM y reexpresión registrados', 0) / 1e9)}). "
                     "El RECPAM no es caja ni es repetible: es la ganancia contable de tener más pasivos que activos monetarios mientras hay inflación. Es la versión contable de las rentas que el ROIC repetible saca de la cuenta.</p>")
    else:
        eecc_lect = ""
    tl = tabla(["Indicador (balance firmado)", f"30/6/{ejc}", f"30/6/{ejc - 1}", "Fórmula"], [
        ["Liquidez corriente", x_(liq["corr"]), x_(liq["corr_a"]), "activo corriente ÷ pasivo corriente"],
        ["Prueba ácida", x_(liq["acida"]), x_(liq["acida_a"]), "(activo corriente − bienes de cambio) ÷ pasivo corriente"],
        ["Caja e inversiones sobre pasivo corriente", x_(liq["caja"]), "", "(caja y bancos + inversiones) ÷ pasivo corriente"],
        ["Pasivo sobre patrimonio", x_(liq["pas_pn"]), x_(liq["pas_pn_a"]), "pasivo ÷ patrimonio neto"],
        ["Patrimonio sobre activo", pc(liq["pn_act"]), "", "patrimonio neto ÷ activo"],
        ["Proveedores en el pasivo", pc(liq["prov_pas"]), "", "proveedores ÷ pasivo"],
        ["Préstamos en el pasivo", pc(liq["prest"]), "", "préstamos ÷ pasivo"]]) if liq else ""
    add("eecc", "Estados contables RT 54", cap("eecc", "Vista 6 · Estados contables RT 54", "Lo que dicen los estados contables, en moneda homogénea",
        "pestaña <b>Estados RT 54</b>: «Estado de resultados» (cascada) y «Contra el mismo período del año anterior», con la situación patrimonial. En la app de cierre (<code>/eecc</code>), pestaña «Serie mensual y trimestral».",
        [("Qué muestra", "<p>Los estados contables con el formato de los balances de DESAB, por mes, trimestre y ejercicio. El estado de resultados se compara con el mismo período del año anterior reexpresado a la moneda del cierre; la situación patrimonial, con el cierre del ejercicio anterior, como pide la RT 54. Los ejercicios 2024, 2025 y 2026 son iguales al balance firmado. Cada línea abre sus cuentas, los renglones nominales y reexpresados y el asiento.</p>"),
         ("La cifra", eecc_txt + tl),
         ("Lectura económica", eecc_lect + (f"<p>La liquidez corriente de {x_(liq['corr'])} y la prueba ácida de {x_(liq['acida'])} dicen que DESAB cubre su pasivo de corto plazo con lo que tiene que cobrar, no con caja: la caja e inversiones cubren {pc(liq['caja'], 0)} del pasivo corriente. El pasivo es {x_(liq['pas_pn'])} veces el patrimonio y {pc(liq['prov_pas'], 0)} de ese pasivo son proveedores. La solvencia de DESAB es, en los hechos, la confianza de sus proveedores.</p>" if liq else "")),
         ("Qué decir", "<p>«El balance muestra ganancia, pero miren de dónde viene: la operación del trimestre no gana; gana el ajuste por inflación. Ese resultado no se cobra y no se repite. Para decidir usamos el resultado sin rentas, que es el del pentágono.»</p>"),
         ("Decisión que pide", "<p>Que el cierre mensual de los estados RT 54 sea parte del paquete de la reunión de Dirección y que la política de dividendos se decida sobre el resultado repetible y la regla de solvencia, no sobre el resultado contable con RECPAM.</p>")]))

    # ================================================================ 7 · TABLERO TRADICIONAL, 8 · BIENES, 9 · ORGANIZACIÓN
    add("tradicional", "Tablero tradicional", cap("tradicional", "Vista 7 · Tablero tradicional", "Los indicadores que la Dirección ya mira",
        "pestaña <b>Tablero tradicional</b>: «De las ventas a la utilidad» (cascada), «Ventas por rubro» (24 meses) y «Margen bruto y EBITDA» (12 meses móviles).",
        [("Qué muestra", "<p>El tablero que DESAB ya llevaba a la Dirección, mes, trimestre y ejercicio contra el mismo período anterior, con el drill de cada línea hasta el centro de costo, la sucursal, la cuenta, las operaciones y el comprobante.</p>"),
         ("Cómo usarlo", "<p>Mostralo después del pentágono, como puente con lo conocido: los mismos números que la Dirección ya entiende, ordenados de la venta a la utilidad. Si alguien pregunta por una sucursal o un rubro, se baja desde acá. La diferencia con el pentágono es que este tablero no cobra el capital: una sucursal con buen margen y mucho plazo puede verse bien acá y destruir valor en el pentágono.</p>"),
         ("Qué decir", "<p>«Estos son los indicadores de siempre. Lo que agrega el tablero nuevo es el costo del capital: el margen hay que leerlo junto con el plazo y el stock que necesita.»</p>")]))
    BU = None
    try:
        from . import bienes_uso as BUm
        BU = BUm.mes(ref) if hasattr(BUm, "mes") else None
    except Exception:
        BU = None
    add("bienes", "Bienes de uso", cap("bienes", "Vista 8 · Bienes de uso", "Amortización del mes y su asiento",
        "pestaña <b>Bienes de uso</b>: «Por tipo de bien», «Por sucursal» y «Mes a mes», con el asiento del mes para exportar a Excel.",
        [("Qué muestra", f"<p>La amortización mensual por bien, sucursal y responsable, reproduciendo la planilla de DESAB: valor contable reexpresado con el índice FACPCE ÷ vida útil, con el año de alta completo, y en dólares sobre el costo de adquisición. Los bienes de uso son {pc(e26['bienes_uso'] / e26['K'])} del capital (EJ{str(ejc)[2:]}: {mu(e26['bienes_uso'], 1)} de {mu(e26['K'], 1)}).</p>"),
         ("Lectura económica", "<p>DESAB es un negocio de capital de trabajo, no de activos fijos: el valor se juega en deudores y stock. Los bienes de uso importan por dos cosas: el asiento del mes (que tiene que estar para cerrar) y el valor de mercado de los inmuebles y rodados, que puede cambiar el capital a mercado.</p>"),
         ("Decisión que pide", "<p>Que Administración complete las cuentas «NO TIENE» de la planilla y cargue las altas antes de cada cierre; y una tasación de los inmuebles para el capital a valor de mercado.</p>")]))
    owners = tabla(["Alerta", "Umbral", "Estado en " + mes_c(ref), "Valor", "Responde"], [[esc(x[0] + " · " + x[1]), esc(x[2]), "activa" if x[3] else "—", esc(x[5]), esc(x[4])] for x in al])
    add("organizacion", "Organización y gobierno de los indicadores", cap("organizacion", "Vista 9 · Organización", "Quién responde por cada indicador",
        "pestaña <b>Organización</b>: «Organigrama», «Gobierno de los indicadores» y «Dotación por nivel».",
        [("Qué muestra", "<p>El organigrama vivo con la escala de seis niveles y el manual de puestos (misión, funciones, objetivos con meta y frecuencia, y lo que cada puesto autoriza). Cada alerta del pentágono tiene un responsable marcado.</p>" + owners),
         ("Qué decir", f"<p>«Cada alerta tiene dueño. Hoy hay {len(activas)} encendidas: {', '.join(esc(x[0]) for x in activas) or 'ninguna'}. Les pido que cada responsable traiga, en la próxima reunión, su plan con fecha y su efecto en el EVA.»</p>"),
         ("Decisión que pide", "<p>Aprobar la tabla de responsables y que la agenda de la reunión mensual se arme con las alertas activas, en ese orden.</p>")]))

    # ================================================================ PARTE B · ANÁLISIS INTEGRAL
    un = D["unid"].get(ejc) or {}
    tun = tabla(["Unidad", "Ventas", "Capital", "ROIC", "EVA"], [[esc(x["unidad"]), mu(x["ventas"] / 1e6, 1), mu(x["capital"] / 1e6, 1), pc(x.get("roic")), mu(x["eva"] / 1e6)] for x in un.get("unidades", [])]) if un else ""
    tsolv = tabla(["Indicador", f"EJ{str(ejc - 1)[2:]}", f"EJ{str(ejc)[2:]}", "Fórmula y lectura"], [
        ["ROE contra Ke", f"{pc(e25['roe'])} / {pc(e25['ke'])}" if e25 else "", f"{pc(e26['roe'])} / {pc(e26['ke'])}", "resultado neto ÷ patrimonio contra Ke = Rf + βL·(1 − R²)·ERP + EMBI: lo que gana el accionista contra lo que exige"],
        ["Deuda bancaria sobre patrimonio", x_(e25["de"]) if e25 else "", x_(e26["de"]), "bancos ÷ patrimonio (con proveedores con interés: " + x_(e26["de_con_prov"]) + ")"],
        ["Cobertura de intereses bancarios", "", x_(cob_int) + " veces" if cob_int else "s/d", "EBIT ÷ (Kd × deuda bancaria) = " + mu(e26["ebit"]) + " ÷ (" + pc(e26["kd"]) + " × " + mu(e26["deuda_bancaria"]) + ")"],
        ["Altman Z″ (emergentes)", x_(e25["z"]) if e25 else "", f"{x_(e26['z'])} ({esc(e26['z_zona'])})", "3,25 + 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4, sin X5; segura ≥ 5,85, gris 4,35–5,85"],
        ["Probabilidad de default (Merton) a 1 y 5 años", f"{pc(e25['pd1'])} / {pc(e25['pd5'])}" if e25 else "", f"{pc(e26['pd1'])} / {pc(e26['pd5'])}", "N(−distancia al default), activo contable, σ 24,5 %"],
        ["Regla de dividendos", esc(e25.get("dividendos") or "") if e25 else "", esc(e26.get("dividendos") or ""), "RONIC₃ ≥ WACC: retener; < WACC y Z″ ≥ 5,85: distribuir; < WACC y Z″ < 5,85: desendeudar"]])
    integral = f"""<section class="cap parte" id="integral"><div class="sobre">Parte B</div><h2>Análisis integral: valor, salud financiera, riesgo y gobierno</h2>
      <p class="lead">Esta parte no corresponde a un solo gráfico: junta lo que dicen todas las vistas para responder las cuatro preguntas que importan a la Dirección. Se expone al final, después del recorrido.</p>
      <h3 class="h3b">1. Qué crea y qué destruye valor en DESAB</h3>
      <div class="dos"><div><h4>Crea valor</h4><ul>
        <li><b>Margen de insumos a costo de reposición</b>: {mu(c12['Margen insumos a reposición'], 1)} en doce meses ({pc(c12['Margen insumos a reposición'] / f['ventas'])} de la venta total).</li>
        <li><b>Servicios y bonificaciones</b>: {mu(c12['Servicios y bonificaciones'], 1)}; dependen del volumen y de la negociación anual.</li>
        <li><b>Financiación de proveedores</b>: {mu(c12['Financiación de proveedores'], 1)} de interés implícito reclasificado; es el costo que el WACC ya cobra.</li>
        <li><b>Insumos agrícolas</b> es la única unidad con EVA {'positivo' if un and any(x['unidad'].startswith('Insumos') and x['eva'] > 0 for x in un.get('unidades', [])) else 'cercano a cero'} en EJ{str(ejc)[2:]}.</li></ul></div>
      <div><h4>Destruye valor</h4><ul>
        <li><b>Estructura</b>: {mu(c12['Estructura (TC real de EJ26)'], 1)} a dólar real; {pc(-c12['Estructura (TC real de EJ26)'] / f['ventas'])} de la venta.</li>
        <li><b>Capital inmovilizado</b>: {mu(f['credito_clientes_p'], 1)} de crédito a clientes ({dias(f['d_cobro'], 0)}) y {mu(f['inventario_p'], 1)} de stock; el cargo por capital es {mu(f['wacc'] * K)} por año.</li>
        <li><b>Granos</b>: ROIC {pc(next((x.get('roic') for x in un.get('unidades', []) if x['unidad'] == 'Granos'), None))} en EJ{str(ejc)[2:]}; con toda su estructura (1,03 M, no 1,96) necesita ≈ {_n(SUPUESTOS['granos_equilibrio'][0], 1)} USD/t de comisión para el equilibrio, y 6,6 si se mira sólo lo que se puede evitar. La salida no es el porcentaje: es un cargo fijo por liquidación y más toneladas por liquidación.</li>
        <li><b>Rentas que ya no están</b>: licuación, tenencia e intereses en pesos tapaban un margen fino; desde EJ25 restan o son cero.</li></ul></div></div>
      {tun}
      <h3 class="h3b">2. El equilibrio entre rentabilidad, liquidez y solvencia</h3>
      <p>Las tres miradas tienen que leerse juntas, porque en DESAB se compensan entre sí:</p>
      <ul><li><b>Rentabilidad</b>: ROIC {pc(f['roic'])} contra WACC {pc(f['wacc'], 2)}; ROE {pc(e26['roe'])} contra Ke {pc(e26['ke'])} (EJ{str(ejc)[2:]}). Las dos miradas fueron positivas a la vez sólo en EJ16.</li>
      <li><b>Liquidez</b>: liquidez corriente {x_(liq['corr']) if liq else 's/d'}, ácida {x_(liq['acida']) if liq else 's/d'}; ciclo neto {dias(f['ccev'], 0)} de venta porque los proveedores financian el plazo de los clientes. La liquidez existe mientras exista el crédito comercial.</li>
      <li><b>Solvencia</b>: pasivo {x_(liq['pas_pn']) if liq else 's/d'} veces el patrimonio; Z″ {x_(e26['z'])} en zona {esc(e26['z_zona'])}; default de Merton {pc(e26['pd1'])} a un año.</li></ul>
      <p><b>Lectura.</b> DESAB eligió liquidez a costa de rentabilidad: financia a sus clientes y se financia con sus proveedores. Mientras el margen no pague el capital, crecer empeora las tres miradas a la vez: más deudores (baja la rentabilidad), más pasivo con proveedores (baja la solvencia) y más dependencia de un proveedor (sube el riesgo de liquidez). El orden para recuperar el equilibrio es: primero margen y estructura (rentabilidad), después plazo de cobro (libera caja y baja el capital), y con esa caja, desendeudar antes de distribuir.</p>
      {tsolv}
      <h3 class="h3b">3. Riesgo: qué puede salir mal y cuánto cuesta</h3>
      {tabla(['Riesgo', 'Dónde se ve', 'Medida', 'Límite propuesto'], [
          ['Margen (precio, mix, costo de reposición)', 'ROIC repetible, tornado del Monte Carlo', f"baja el desvío del EVA en {mu(ct[0][1])}", 'margen NOPAT ≥ ' + pc(f['m_min'], 2) + ' de la venta'],
          ['Concentración en proveedores', 'Foto del WACC, ciclo, estados RT 54', f"{pc(SUPUESTOS['corteva_compras'][0], 0)} de las compras en un grupo; proveedores {pc(liq['prov_pas'], 0) if liq else 's/d'} del pasivo", 'ningún grupo &gt; 30 % de las compras sin plan de contingencia'],
          ['Crédito a clientes (mora)', 'Ciclo, cobro, cartera', f"{mu(f['credito_clientes_p'], 1)} de crédito a clientes a {dias(f['d_cobro'], 0)}", 'días de cobro por plaza con meta; mora &gt; 90 días previsionada'],
          ['Liquidez', 'Caja diaria, proyección causal', f"disponible {mu(SUPUESTOS['disponible_foto'][0])} contra caja mínima {mu(SUPUESTOS['caja_minima'][0])}", 'caja mínima ' + mu(SUPUESTOS['caja_minima'][0]) + '; línea comprometida para el pozo'],
          ['Endeudamiento bancario', 'Solvencia, foto del WACC', f"deuda bancaria {mu(e26['deuda_bancaria'])} (EJ{str(ejc)[2:]})", 'techo de Donaldson ' + mu(SUPUESTOS['techo_deuda'][0], 1)],
          ['Macro (dólar, riesgo país, inflación)', 'ROIC no repetible, WACC', f"riesgo país baja el desvío del EVA {mu(MC['contribucion'].get('Riesgo país', 0))}", 'no presupuestar rentas; WACC revisado por trimestre'],
          ['Probabilidad de destruir valor', 'Vértice ⑤', f"P(EVA &lt; 0) {pc(MC['p_eva_neg'])} a doce meses", 'alerta por encima de 50 %']])}
      <h3 class="h3b">4. Un gobierno corporativo que agregue valor y lo haga durar</h3>
      <ol><li><b>Una sola medida de valor.</b> El EVA oficial (WACC de todas las fuentes, capital bruto) en todas las pantallas, metas y bonos. Si cambia el criterio, se recalcula toda la serie.</li>
      <li><b>Reunión mensual de Dirección con el mes cerrado</b>, agenda por alertas activas y registro de decisiones con responsable, fecha y efecto esperado en el EVA; la meta del mes queda congelada y se compara contra lo real (módulo de metas).</li>
      <li><b>Comité de inversiones</b>: aprueba todo capital nuevo (plaza, crédito, stock de campaña) con RONIC esperado ≥ WACC, y revisa a 1, 2 y 3 años.</li>
      <li><b>Comité de crédito y riesgo</b>: límites de apetito de riesgo (margen mínimo, concentración de proveedores, días de cobro, caja mínima, techo de deuda, P(EVA &lt; 0)) revisados por trimestre.</li>
      <li><b>Política de dividendos atada a la regla</b>: con RONIC de tres años menor que el WACC y Z″ en zona gris, la caja va primero a desendeudar.</li>
      <li><b>Presupuesto sin rentas</b>: metas sobre el resultado repetible; la macro se informa aparte, como renta, nunca como mérito.</li>
      <li><b>Incentivos</b>: atar el variable de la gerencia al EVA repetible y al momentum, no a la venta.</li></ol>
      <h3 class="h3b">5. Las decisiones que se le piden a la Dirección</h3>
      {tabla(['Decisión', 'Por qué (cifra)', 'Responde'], [
          ['Plan de margen a reposición y estructura que lleve el spread repetible a cero en tres años', f"spread repetible {pp(f['spread_rep'])}; estructura {mu(c12['Estructura (TC real de EJ26)'], 1)}", 'Gerente general'],
          ['Meta de días de cobro y lista de precios con recargo por plazo', f"un día de cobro = {mu(dia_cobro)} de capital y {_n(f['wacc'] * dia_cobro * 1000, 0)} mil USD de EVA por año", 'Comercial y créditos'],
          ['Comité de inversiones con regla RONIC ≥ WACC', f"RONIC 3 años {pc(f['ronic3'])}", 'Directorio'],
          ['Límites de apetito de riesgo', f"P(EVA &lt; 0) {pc(MC['p_eva_neg'])}; Z″ {x_(e26['z'])}", 'Directorio'],
          ['Dividendos: desendeudar primero', f"regla de dividendos EJ{str(ejc)[2:]}: {esc(e26.get('dividendos') or 's/d')}", 'Directorio'],
          ['Granos: comisión de equilibrio o estructura atribuible menor', f"ROIC de Granos EJ{str(ejc)[2:]} {pc(next((x.get('roic') for x in un.get('unidades', []) if x['unidad'] == 'Granos'), None))}", 'Gerente de Granos']])}
      <p class="nota">Cifras de análisis puntuales usadas en esta parte (no salen de la serie mensual): {'; '.join(esc(v[1]) for v in SUPUESTOS.values())}.</p>
    </section>"""
    indice.append(("integral", "Análisis integral: valor, salud financiera, riesgo y gobierno")); secciones.append(integral)

    # ================================================================ PARTE C · CIERRE MENSUAL
    cierre_html = f"""<section class="cap parte" id="proceso"><div class="sobre">Parte C</div><h2>El cierre mensual del sistema de reporting</h2>
      <p class="lead">Lo que se corre cada mes, en qué orden y qué produce para la Dirección. El objetivo es que el día de la reunión el mes esté cerrado, el tablero recalculado y esta guía regenerada con las cifras del mes.</p>
      {tabla(['Cuándo', 'Paso', 'Qué produce', 'Responsable', 'Control para seguir'], [
        ['Día hábil 1 a 3', 'Registrar el costo propio, la cuenta y orden pendiente de liquidar, los sueldos y las provisiones del mes; cargar el dólar BNA de cierre y, cuando se publique, el índice FACPCE', 'Libros completos del mes', 'Cliente', 'el mes deja de figurar «sin costo propio»'],
        ['Día hábil 2 a 10', 'Correr la app de cierre contable e impositivo y resolver sus alertas: conciliación bancaria, kardex, provisiones, diferencia de cambio, Ley 25.413, IIBB, libros de ARCA, SIFERE', 'Asientos propuestos, obligaciones a pagar y archivos para ARCA, ARBA, API y COMARB', 'Cliente, con el Equipo JPR', 'controles cruzados que cuadran = total; cero errores'],
        ['Día hábil 10 a 12', 'Firmar el cierre formal del mes', 'Mes «cerrado» en todo el tablero', 'Cliente', 'la vista Cierre del mes lo muestra en verde'],
        ['Día hábil 12', 'Estados RT 54 del mes en /eecc, pestaña «Serie mensual y trimestral»: verificar que el mes no esté marcado provisorio, revisar contra el mismo período del año anterior y exportar Excel y PDF', 'Estado de resultados y situación patrimonial del mes, trimestre y acumulado', 'Equipo JPR', 'la suma de los meses = acumulado; ejercicios firmados iguales al balance'],
        ['Día hábil 12', 'Recalcular Rentabilidad y el Pentágono (botón Regenerar o POST /api/rentabilidad/regenerar y /api/pentagono/regenerar); en marzo, junio, septiembre y diciembre, revisar el WACC con el EMBI de seis meses', 'Serie de doce meses móviles, causas del ROIC, alertas, Monte Carlo', 'Equipo JPR', 'diferencia entre la serie mensual y el anual oficial ≤ 0,001 M USD'],
        ['Día hábil 13', 'Presupuesto contra real por organigrama, control de metas (meta congelada contra real), punto de equilibrio, contraste de la proyección de caja contra lo real', 'Desvíos con responsable; proyección de caja corregida', 'Equipo JPR, con cada responsable', 'EVA igual en Pentágono, Reporting, Dirección y Punto de equilibrio'],
        ['Día hábil 13', 'Regenerar esta guía: python -m pentagono.guia --mes AAAA-MM', 'Guía de exposición del mes (HTML y PDF)', 'Equipo JPR', 'la portada dice «cerrado» para el mes de referencia'],
        ['Día hábil 15', 'Reunión de Dirección con el tablero y la guía; registrar decisiones', 'Registro de decisiones con responsable, fecha y efecto en el EVA', 'Cliente (Directorio)', 'cada alerta activa tiene plan y dueño']])}
      <h3 class="h3b">Qué recibe la Dirección cada mes</h3>
      <ul><li>El tablero de la Dirección recalculado con el mes cerrado (cinco indicadores, tres gráficos y una decisión).</li>
      <li>Los estados contables RT 54 del mes y del trimestre, comparados con el mismo período del año anterior reexpresado.</li>
      <li>Esta guía, con el análisis narrado de cada gráfico y la lista de decisiones.</li>
      <li>El registro de decisiones del mes anterior con su avance.</li></ul>
      <h3 class="h3b">Controles de consistencia antes de exponer</h3>
      <ol><li>El EVA de doce meses es el mismo en el Pentágono, el Reporting, la Dirección y el Punto de equilibrio.</li>
      <li>Los ejercicios firmados en /eecc son iguales al balance firmado, rubro por rubro.</li>
      <li>Ningún mes del tramo que se expone figura «sin costo propio».</li>
      <li>El WACC del trimestre es el revisado (fecha de revisión en la foto del WACC).</li>
      <li>Los supuestos de análisis puntual de la Parte B tienen fecha de medición vigente; si se rehízo el análisis, actualizar <code>SUPUESTOS</code> en <code>pentagono/guia.py</code>.</li></ol>
    </section>"""
    indice.append(("proceso", "El cierre mensual del sistema de reporting")); secciones.append(cierre_html)

    gloss = tabla(["Concepto", "Fórmula", "Interpretación"], [
        ["NOPAT", "(resultado antes de impuestos + interés implícito de proveedores) × (1 − 35 %)", "lo que gana la operación después del impuesto, antes de pagar al capital"],
        ["Capital invertido (bruto)", "deudores + inventario + bienes de uso + un mes de estructura", "lo que la operación tiene inmovilizado; los proveedores son fuente, no se restan"],
        ["WACC de todas las fuentes", "Σ peso × costo después de impuestos de patrimonio, bancos, proveedores con interés (11,13 %) y sin costo (0 %)", "lo que cuesta, en promedio, cada dólar del capital"],
        ["Ke", "Rf + βL·(1 − R²)·ERP + EMBI", "lo que exige el accionista; Pereiro: (1 − R²) escala la prima de mercado, no el riesgo país"],
        ["EVA", "NOPAT − WACC × capital", "valor creado (positivo) o destruido (negativo) en el período"],
        ["ROIC repetible", "(margen a reposición + granos + servicios y bonificaciones − estructura a dólar real + financiación de proveedores) × (1 − t) ÷ capital", "lo que rinde el negocio sin la macro"],
        ["Momentum", "(EVA − EVA de hace 12 meses) ÷ ventas de hace 12 meses", "cuánto mejora el valor por dólar vendido"],
        ["RONIC de 3 años", "ΔNOPAT ÷ Δcapital en 36 meses", "lo que rinde el capital nuevo; debajo del WACC, crecer destruye valor"],
        ["CCEv", "cobro + (stock − proveedores) × CMV ÷ ventas", "días de venta que tarda en volver la caja"],
        ["P(EVA < 0)", "Φ(−spread ÷ σ); Monte Carlo de 10.000 iteraciones", "probabilidad de destruir valor"],
        ["Altman Z″", "3,25 + 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4 (sin X5)", "distancia a la zona de quiebra para empresas de mercados emergentes"]])
    indice.append(("glosario", "Glosario de fórmulas"))
    secciones.append(f'<section class="cap" id="glosario"><div class="sobre">Anexo</div><h2>Glosario de fórmulas</h2>{gloss}<p class="nota">Unidades: M USD nominales convertidos al dólar del Banco Nación; los estados RT 54 en pesos de la fecha de cierre (índice FACPCE). Todo indicador de doce meses es móvil: suma de doce meses de flujo sobre el promedio de doce meses de saldo.</p></section>')

    toc = '<nav class="toc"><h2>Contenido</h2><ol>' + "".join(f'<li><a href="#{i}">{esc(t)}</a></li>' for i, t in indice) + "</ol></nav>"
    return PAGINA.replace("{{TITULO}}", f"Guía de exposición · {mes_l(ref)}").replace("{{CUERPO}}", portada + toc + "".join(secciones))


PAGINA = """<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DESAB · {{TITULO}}</title>
<style>
:root{--fondo:#FFFFFF;--panel:#F4F6F8;--panel2:#EEF2F6;--linea:#D5D9DE;--tinta:#1D2329;--suave:#5F6B76;--azul:#1F4E79;--azul2:#2E6DA4;--azul3:#8FAFCF;--verde:#2E7D4F;--rojo:#B3261E;
  --f:'Segoe UI',system-ui,-apple-system,Roboto,Arial,sans-serif;--m:'Cascadia Mono',Consolas,ui-monospace,monospace}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--fondo:#14181C;--panel:#1C2228;--panel2:#202830;--linea:#323B44;--tinta:#E6E9EC;--suave:#A3ADB7;--azul:#8DB6E0;--azul2:#7FA9D6;--azul3:#4D6E8F;--verde:#6CC08F;--rojo:#EF8A80}}
:root[data-theme="dark"]{--fondo:#14181C;--panel:#1C2228;--panel2:#202830;--linea:#323B44;--tinta:#E6E9EC;--suave:#A3ADB7;--azul:#8DB6E0;--azul2:#7FA9D6;--azul3:#4D6E8F;--verde:#6CC08F;--rojo:#EF8A80}
*{box-sizing:border-box}body{margin:0;background:var(--fondo);color:var(--tinta);font:15px/1.55 var(--f)}
main{max-width:920px;margin:0 auto;padding:28px 16px 60px}
.portada{border-bottom:3px solid var(--azul);padding-bottom:18px;margin-bottom:18px}.marca{font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--azul);font-weight:700}
h1{font-size:30px;line-height:1.15;margin:6px 0 8px}.bajada{font-size:16px;color:var(--suave);margin:0 0 14px}
.meta{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:8px;margin:12px 0}.meta div{background:var(--panel);border-radius:8px;padding:8px 10px;font-size:13px}.meta span{display:block;color:var(--suave);font-size:11px;text-transform:uppercase;letter-spacing:.06em}
.aviso{background:var(--panel2);border-left:4px solid var(--azul2);padding:10px 12px;border-radius:6px;margin:10px 0;font-size:14px}.aviso.alerta{border-left-color:var(--rojo)}
.toc{background:var(--panel);border-radius:10px;padding:12px 18px;margin:18px 0}.toc h2{font-size:15px;margin:4px 0}.toc ol{margin:6px 0;padding-left:20px;columns:2;column-gap:30px;font-size:13.5px}.toc a{color:var(--azul);text-decoration:none}
.cap{padding:18px 0 8px;border-top:1px solid var(--linea);margin-top:16px}.sobre{font-size:11.5px;letter-spacing:.1em;text-transform:uppercase;color:var(--azul2);font-weight:700}
h2{font-size:22px;margin:4px 0 8px;line-height:1.25}h3{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--suave);margin:0 0 4px}.h3b{font-size:17px;text-transform:none;letter-spacing:0;color:var(--tinta);margin:18px 0 6px}h4{margin:4px 0}
.donde{background:var(--panel);border-radius:8px;padding:8px 12px;font-size:14px}
.bl{margin:10px 0}.bl p{margin:4px 0 8px}.bl.decir{background:var(--panel2);border-left:4px solid var(--azul);padding:8px 12px;border-radius:6px}.bl.decide{border-left:4px solid var(--verde);padding:8px 12px;background:var(--panel);border-radius:6px}.bl.preg{border-left:4px solid var(--linea);padding:6px 12px;font-size:14px;color:var(--suave)}
.bl.decir h3{color:var(--azul)}.bl.decide h3{color:var(--verde)}
table{border-collapse:collapse;width:100%;font-size:12.8px;margin:8px 0 10px}th{background:var(--panel);text-align:left;font-weight:600;padding:5px 7px;border-bottom:1px solid var(--linea)}td{padding:4px 7px;border-bottom:1px solid var(--linea);vertical-align:top}
td:not(:first-child){font-variant-numeric:tabular-nums}
figure{margin:10px 0;overflow-x:auto}svg.g{width:100%;height:auto;max-width:720px;display:block}svg .gr{stroke:var(--linea);stroke-width:.6}svg .cero{stroke:var(--suave);stroke-width:1}svg .ax{font:10px var(--f);fill:var(--suave)}svg .lb{font:10.5px var(--f);font-weight:600;fill:var(--tinta)}
.ley{display:flex;flex-wrap:wrap;gap:14px;font-size:12px;color:var(--suave);margin:2px 0 6px}.ley i{display:inline-block;width:12px;height:12px;border-radius:2px;margin-right:5px;vertical-align:-2px}
.pie{font-size:12px;color:var(--suave);margin:0 0 12px}.nota{font-size:12.5px;color:var(--suave)}.lead{font-size:15.5px}
.dos{display:grid;grid-template-columns:1fr 1fr;gap:16px}.dos ul{padding-left:18px;margin:4px 0}
.tesis ol{padding-left:20px}.tesis li{margin:0 0 8px}code{font-family:var(--m);font-size:12.5px;background:var(--panel);padding:1px 4px;border-radius:4px}
@media (max-width:640px){.dos{grid-template-columns:1fr}.toc ol{columns:1}h1{font-size:25px}table{font-size:12px;display:block;overflow-x:auto}}
@media print{@page{size:A4;margin:14mm 13mm 16mm}body{font-size:10.6pt}main{max-width:none;padding:0}.cap{break-before:page;border-top:none}.cap.tesis{break-before:auto}.bl.decir,.bl.decide,svg.g,tr{break-inside:avoid}figure{break-inside:auto}.toc{break-inside:avoid}a{color:inherit}}
</style></head><body><main>{{CUERPO}}</main></body></html>"""


def pdf(html_path: pathlib.Path) -> pathlib.Path | None:
    nav = next((p for p in (shutil.which("chrome"), r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe") if p and os.path.exists(p)), None)
    if not nav:
        print("Sin Chrome ni Edge: no se generó el PDF."); return None
    out = html_path.with_suffix(".pdf")
    subprocess.run([nav, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={out}", "--virtual-time-budget=15000", html_path.resolve().as_uri()],
                   check=False, capture_output=True, timeout=180)
    return out if out.exists() else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mes", help="mes de referencia AAAA-MM (por defecto, el último con costo propio cargado)")
    ap.add_argument("--base", help="URL de una instancia de la plataforma para leer la caja diaria (opcional)")
    ap.add_argument("--sin-pdf", action="store_true")
    ap.add_argument("--salida", help="carpeta de salida (por defecto pentagono/informes)")
    a = ap.parse_args(argv)
    D = leer_datos(a.mes, a.base)
    carpeta = pathlib.Path(a.salida) if a.salida else AQUI / "informes"
    carpeta.mkdir(parents=True, exist_ok=True)
    p = carpeta / f"guia_exposicion_{D['ref']}.html"
    p.write_text(armar(D), encoding="utf-8")
    print("HTML:", p)
    if not a.sin_pdf:
        print("PDF:", pdf(p))


if __name__ == "__main__":
    main()
