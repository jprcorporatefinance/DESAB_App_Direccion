"""Manual de exposición y speech para el Directorio · Tablero de la Dirección (Pentágono del Valor) · DESAB.

Arma dos piezas con el diseño editorial de JPR, leyendo TODAS las cifras por HTTP de una instancia de la plataforma sin login:
  1. Manual_exposicion_Directorio.html / .pdf: cada pantalla y cada cifra, con fórmula, período, fuente, lectura y preguntas.
  2. Speech_Directorio.html / .pdf / .docx: guion hablado de 25–35 minutos (lo que pasó → por qué → lo que prevemos → lo que
     prescribimos), con marcas [MOSTRAR #/ruta] y [PAUSA], la cifra exacta de cada bloque y «si preguntan…».
Además deja cifras_exposicion.json con cada número usado, su valor crudo y su fuente (para la auditoría de consistencia).

Uso (desde la carpeta de la plataforma, con una instancia corriendo sin login):
    python -X utf8 -m pentagono.exposicion                          # base http://127.0.0.1:8798, mes = último mes completo
    python -X utf8 -m pentagono.exposicion --mes 2026-10 --base http://127.0.0.1:8798
    python -X utf8 -m pentagono.exposicion --sin-pdf

Fuentes HTTP (sólo lectura): /api/pentagono/serie · /api/rentabilidad/serie · /api/rentabilidad/plazas · /api/causas/arbol ·
/api/pentagono/plan?parte=presupuesto|eva|valor|portada · /api/pentagono/resultados · /api/pentagono/cierre ·
/api/pentagono/eecc · /api/comercial/resumen · /api/valor/datos · /api/tesoreria/pronostico · /api/pentagono/trilema · /api/metas.
Las funciones de formato y el PDF se reutilizan de pentagono/guia.py. El diseño (CSS + gráficos) sale de la skill jpr-diseno-editorial.
"""
from __future__ import annotations

import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent))
import altman as _AL  # noqa: E402
import argparse
import datetime as dt
import importlib.util
import json
import os
import pathlib
import sys
import urllib.parse
import urllib.request

AQUI = pathlib.Path(__file__).parent
RAIZ = AQUI.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from pentagono.guia import esc, _n, mu, pc, pp, dias, x_, mes_l, Mes_l, mes_c, suma_mes, ej_de, alertas_de, pdf  # noqa: E402

SALIDA = RAIZ / "entregables" / "exposicion_directorio"
SKILL = pathlib.Path(os.environ.get("USERPROFILE", str(pathlib.Path.home()))) / ".claude" / "skills" / "jpr-diseno-editorial" / "assets"

# Análisis puntuales que no expone ninguna API: van con fecha y fuente, y el documento los marca como tales.
PUNTUALES = {
    "pareto_clientes": "análisis «mejores clientes» del 14/10/2026 (EVA EJ26 por cliente, réplica de Clarion): el 2,2 % de los clientes "
                       "(top 50) da 29,2 % del EVA positivo con 20,8 % de las ventas; el 80 % del EVA sale de 473 clientes; el patrón es "
                       "capital (cobro 55 contra 108 días), no margen",
}

# Biblioteca RAG de JPR (E:\LECTURA OBLIGADA\_rag_jpr): libro, autor, DOC y página PDF de donde sale cada idea. Paráfrasis.
CITAS = [
    ("Valor = ROIC por encima del costo de capital",
     "Una empresa crea valor sólo cuando el retorno sobre el capital invertido supera su costo de capital; crecer con ROIC menor que el WACC destruye valor.",
     "Koller, Goedhart y Wessels (McKinsey), <i>Valuation: Measuring and Managing the Value of Companies</i>, cap. 2, resumen (DOC 571, p. PDF 73); fórmula de los impulsores de valor en el apéndice A de la 5.ª ed. (DOC 34, p. PDF 782)."),
    ("EVA como medida de exceso de retorno",
     "El EVA es el producto del capital invertido por la diferencia entre el retorno sobre el capital y el costo de capital: liga directamente la contabilidad con el valor.",
     "Damodaran, <i>Investment Valuation</i>, cap. 19, matriz valor–libros y retornos en exceso (DOC 19, p. PDF 732)."),
    ("Riesgo país, tamaño e iliquidez en la tasa",
     "En empresas cerradas de mercados emergentes, el riesgo no sistemático (tamaño, control, iliquidez) pesa tanto como el sistemático; Pereiro lo mide para Argentina.",
     "Pereiro, <i>Valuation of Companies in Emerging Markets</i>, cap. 4, Exhibit 4.6 (DOC 40, p. PDF 231)."),
    ("Ciclo de vida y fade",
     "El nivel del retorno revela la habilidad de la gerencia; su variabilidad y su convergencia hacia el costo de capital (fade) revelan la presión competitiva.",
     "Madden, <i>CFROI Valuation</i>, cap. 6, resumen (DOC 27, p. PDF 180)."),
    ("Separar lo operativo de lo financiero",
     "Para valuar hay que reformular los estados y separar la renta del negocio de la renta financiera; así se ve qué parte de la ganancia es operativa.",
     "Penman, <i>Accounting for Value</i>, cap. 6 (DOC 2826, p. PDF 121)."),
    ("Exposición operativa al tipo de cambio",
     "La exposición operativa es el cambio en el valor por movimientos inesperados del tipo de cambio; se diferencia de la exposición por transacciones ya pactadas.",
     "Moffett, Stonehill y Eiteman, <i>Fundamentals of Multinational Finance</i>, caps. 9–10 (DOC 128, p. PDF 244 y 286)."),
    ("Z″ para emergentes",
     "El Z original se calibró con manufactureras que cotizan; para no manufactureras y emergentes Altman propone el Z″, que se mapea a una calificación equivalente.",
     "Altman, Hotchkiss y Wang, <i>Corporate Financial Distress, Restructuring and Bankruptcy</i>, caps. 10 y 12 (DOC 1, p. PDF 213 y 272)."),
    ("Probabilidad de default",
     "La probabilidad de default se puede inferir de la calificación (sintética, por cobertura de intereses) y de su tasa histórica acumulada.",
     "Damodaran, <i>The Dark Side of Valuation</i>, 2.ª ed., caps. 2 y 12 (DOC 20, p. PDF 47 y 402)."),
    ("Capacidad de deuda por flujo de recesión",
     "El riesgo de la deuda es quedarse sin caja: la capacidad de endeudamiento se fija simulando el flujo de fondos en una recesión, no con ratios de cobertura.",
     "Donaldson, <i>Corporate Debt Capacity</i>, cap. 9 (DOC 38, p. PDF 243)."),
]


# ------------------------------------------------------------------ lectura por HTTP
def _get(base: str, ruta: str, timeout=480):
    try:
        with urllib.request.urlopen(base.rstrip("/") + ruta, timeout=timeout) as r:
            j = json.load(r)
        if isinstance(j, dict) and j.get("error"):
            raise RuntimeError(j["error"])
        return j
    except Exception as e:  # noqa: BLE001
        print(f"  ! {ruta}: {e}")
        return None


def leer(base: str, mes: str | None) -> dict:
    print("Leyendo la plataforma en", base)
    q = lambda ruta: _get(base, ruta)
    D = {"base": base, "faltan": []}
    for k, ruta in [("S", "/api/pentagono/serie"), ("RS", "/api/rentabilidad/serie"), ("arbol", "/api/causas/arbol"),
                    ("ppres", "/api/pentagono/plan?parte=presupuesto"), ("peva", "/api/pentagono/plan?parte=eva"),
                    ("pval", "/api/pentagono/plan?parte=valor"), ("pport", "/api/pentagono/plan?parte=portada"),
                    ("res", "/api/pentagono/resultados"), ("cierre", "/api/pentagono/cierre"), ("plazas", "/api/rentabilidad/plazas"),
                    ("com", "/api/comercial/resumen"), ("vdat", "/api/valor/datos"), ("pron", "/api/tesoreria/pronostico"),
                    ("tri", "/api/pentagono/trilema"), ("metas", "/api/metas")]:
        D[k] = q(ruta)
        if D[k] is None:
            D["faltan"].append(ruta)
    if not D["S"] or not D["RS"]:
        sys.exit("Sin la serie del pentágono o la de rentabilidad no se puede armar la exposición.")
    S = D["S"]
    D["M"] = M = {x["ym"]: x for x in S["meses"]}
    if not mes:     # último mes completo: el anterior al mes calendario en curso, sin pasar el último con datos
        hoy = dt.date.today()
        mes = min(S.get("ultimo_presentable") or S["ultimo"], suma_mes(f"{hoy.year}-{hoy.month:02d}", -1))
    if mes not in M:
        sys.exit(f"El mes {mes} no está en la serie (último: {S['ultimo']}).")
    D["ref"], D["f"], D["a"] = mes, M[mes], M.get(suma_mes(mes, -12))
    D["E"] = {x["ej"]: x for x in D["RS"]["filas"]}
    D["ejc"] = max(e for e, x in D["E"].items() if x.get("roic") is not None)
    D["ejr"] = ej_de(mes)
    # estados RT 54: ejercicio cerrado, último trimestre terminado y el mes de referencia
    tri = mes
    while int(tri[5:7]) not in (3, 6, 9, 12):
        tri = suma_mes(tri, -1)
    D["tri_h"] = tri
    for k, h, al in [("ee_ej", f"{D['ejc']}-06", "ejercicio"), ("ee_tri", tri, "trimestre"), ("ee_mes", mes, "mes")]:
        D[k] = q("/api/pentagono/eecc?" + urllib.parse.urlencode({"h": h, "alcance": al}))
        if D[k] is None:
            D["faltan"].append(f"/api/pentagono/eecc ({al} {h})")
    return D


# ------------------------------------------------------------------ cifras derivadas (todas con fuente)
def derivar(D: dict) -> dict:
    S, f, a, E, ejc, ref = D["S"], D["f"], D["a"], D["E"], D["ejc"], D["ref"]
    e = E[ejc]
    C = {}

    def put(k, v, txt, fuente, periodo):
        C[k] = {"valor": v, "texto": txt, "fuente": fuente, "periodo": periodo}
        return txt

    p12 = f"12 meses a {mes_l(ref)}"
    put("ventas_12m", f["ventas"], mu(f["ventas"], 1), "/api/pentagono/serie", p12)
    put("roic_12m", f["roic"], pc(f["roic"]), "/api/pentagono/serie", p12)
    put("wacc_12m", f["wacc"], pc(f["wacc"], 2), "/api/pentagono/serie", p12)
    put("spread_12m", f["spread"], pp(f["spread"]), "/api/pentagono/serie", p12)
    put("eva_12m", f["eva"], mu(f["eva"]), "/api/pentagono/serie", p12)
    put("roic_rep_12m", f["roic_rep"], pc(f["roic_rep"]), "/api/pentagono/serie", p12)
    put("eva_rep_12m", f["eva_rep"], mu(f["eva_rep"]), "/api/pentagono/serie", p12)
    put("p_eva_neg_12m", (f.get("p_eva_neg_mc") or f["p_eva_neg"]), pc((f.get("p_eva_neg_mc") or f["p_eva_neg"]), 0), "/api/pentagono/serie (Monte Carlo, 10.000 corridas)", p12)
    pe = f"EJ{str(ejc)[2:]} (jul-{str(ejc - 1)[2:]} a jun-{str(ejc)[2:]})"
    put("ventas_ej", e["ventas"], mu(e["ventas"], 1), "/api/rentabilidad/serie", pe)
    put("roic_ej", e["roic"], pc(e["roic"], 2), "/api/rentabilidad/serie", pe)
    put("wacc_ej", e["wacc"], pc(e["wacc"], 2), "/api/rentabilidad/serie (costo efectivo medido)", pe)
    put("eva_ej", e["eva"], mu(e["eva"]), "/api/rentabilidad/serie", pe)
    put("eva_rep_ej", e["eva_rep"], mu(e["eva_rep"]), "/api/rentabilidad/serie", pe)
    put("K_ej", e["K"], mu(e["K"], 1), "/api/rentabilidad/serie", pe)
    A = D["arbol"] or {}
    cz = {c["id"]: c for c in A.get("causas", [])}
    if "macro" in cz:
        m = cz["macro"]["cifras"]
        put("pct_macro", m["pct_macro"], pc(m["pct_macro"], 0), "/api/causas/arbol", "EJ13–EJ26")
        put("eva_acum", m["eva_acum"], mu(m["eva_acum"], 1), "/api/causas/arbol", "EJ13–EJ26")
        put("eva_rep_acum", m["eva_rep_acum"], mu(m["eva_rep_acum"], 1), "/api/causas/arbol", "EJ13–EJ26")
    pv = (D["pval"] or {}).get("valor", D["pval"] or {})
    alt = {x["ej"]: x for x in (pv.get("altman") or {}).get("anual", [])}
    if ejc in alt:
        put("z2_ej", alt[ejc]["z"], x_(alt[ejc]["z"]), "/api/pentagono/plan?parte=valor (Altman Z″)", pe)
        put("pd_merton_ej", alt[ejc]["merton_pd"], pc(alt[ejc]["merton_pd"]), "/api/pentagono/plan?parte=valor (Merton)", pe)
    don = (pv.get("donaldson") or {}).get("techo") or {}
    if don:
        put("techo_donaldson", don["mas_probable_sin_renovacion"], mu(don["mas_probable_sin_renovacion"], 1),
            "/api/pentagono/plan?parte=valor (Donaldson)", "recesión más probable desde el 30/6/2026")
    mc = S.get("montecarlo") or {}
    if mc:
        put("p_eva_neg_mc", mc["p_eva_neg"], pc(mc["p_eva_neg"], 0), "/api/pentagono/serie (Monte Carlo, 10.000 corridas)", "próximos 12 meses")
    pr = (D["ppres"] or {}).get("presupuesto", D["ppres"] or {})
    cj = pr.get("caja") or {}
    if cj:
        b = cj["base"]
        put("caja_min_base", b["minimo"]["usd_m"], mu(b["minimo"]["usd_m"]), "/api/pentagono/plan?parte=presupuesto (caja diaria base)", f"EJ27, el {b['minimo']['fecha']}")
        put("dias_bajo_min", b["dias_bajo_minimo"], f"{b['dias_bajo_minimo']} días", "/api/pentagono/plan?parte=presupuesto", "EJ27")
        put("faltante_caja", b["faltante_max_vs_minimo"], mu(b["faltante_max_vs_minimo"]), "/api/pentagono/plan?parte=presupuesto", "EJ27")
    ev = (D["peva"] or {}).get("eva") or {}
    if ev:
        put("eva_rep_puente", ev["empresa"]["eva_rep"], mu(ev["empresa"]["eva_rep"]), "/api/pentagono/plan?parte=eva", f"12 meses a {mes_l(ev['ventana'])}")
        put("eva_con_palancas", ev["eva_con_palancas"], mu(ev["eva_con_palancas"]), "/api/pentagono/plan?parte=eva", "régimen pleno")
        cap = sum(c["capital_fin_musd"] for c in ev.get("capital", []))
        put("capital_liberado", -cap, mu(-cap, 1), "/api/pentagono/plan?parte=eva", "a junio de 2027")
    return C


# ------------------------------------------------------------------ helpers de texto
def ej2(e):
    return f"EJ{str(e)[2:]}"


def signo_val(v, pos, neg):
    return pos if (v or 0) >= 0 else neg


def tabla(cab, filas, clase="", destacada=None):
    h = '<div class="tabla"><table><thead><tr>' + "".join(f"<th>{c}</th>" for c in cab) + "</tr></thead><tbody>"
    for i, fl in enumerate(filas):
        h += f'<tr{" class=destacada" if destacada is not None and i == destacada else ""}>' + "".join(f"<td>{c}</td>" for c in fl) + "</tr>"
    return h + "</tbody></table></div>"


def suma_res(R, desde, hasta, linea):
    idx = [i for i, m in enumerate(R["meses"]) if desde <= m <= hasta]
    return sum((R["real"][linea][i] or 0) for i in idx) / 1e6


def pres(R, pid):
    return next((p for p in R.get("presupuestos", []) if p["id"] == pid), None)


def pres_suma(p, linea, desde=None, hasta=None):
    if not p or linea not in p["lineas"]:
        return None
    return sum((v or 0) for m, v in zip(p["meses"], p["lineas"][linea]) if (not desde or m >= desde) and (not hasta or m <= hasta)) / 1e6


def ars(v):     # pesos en millones
    return "s/d" if v is None else _n(v / 1e6, 0) + " M$"


# ------------------------------------------------------------------ contenido común (lo calculan manual y speech)
def contexto(D: dict) -> dict:
    S, M, f, a, E, ejc, ref = D["S"], D["M"], D["f"], D["a"], D["E"], D["ejc"], D["ref"]
    e = E[ejc]
    X = {}
    X["hoy"] = dt.date.today()
    X["e"] = e
    X["ej_hist"] = [E[k] for k in sorted(E) if k >= 2013 and E[k].get("roic") is not None]
    X["n_ok"] = sum(1 for x in X["ej_hist"] if x["roic"] > x["wacc"])
    X["n_rep_ok"] = sum(1 for x in X["ej_hist"] if x["roic_rep"] > x["wacc"])
    X["crea"] = f["spread"] >= 0
    X["crea_rep"] = f["spread_rep"] >= 0
    X["verbo"] = "crea valor" if X["crea"] else "destruye valor"
    X["verbo_rep"] = "crea valor" if X["crea_rep"] else "no cubre el costo de su capital"
    X["mejora"] = a is not None and f["eva"] > a["eva"]
    c12 = f.get("causas12") or {}
    X["c12"] = c12
    X["rentas12"] = sum(c12.get(k, 0) or 0 for k in S["norep"])
    A = D["arbol"] or {}
    X["cz"] = {c["id"]: c for c in A.get("causas", [])}
    X["sol"] = A.get("soluciones", [])
    X["granos"] = A.get("granos") or {}
    X["fuera"] = A.get("fuera", [])
    # resultados: ejercicio en curso a la fecha contra el presupuesto base y el estadístico
    R = D["res"] or {"meses": [], "real": {}, "presupuestos": []}
    ini = f"{D['ejr'] - 1}-07"
    X["ytd"] = {l: suma_res(R, ini, ref, l) for l in ("Ventas", "Margen bruto", "EBIT", "Resultado neto")} if R["meses"] else {}
    X["ytd_ant"] = {l: suma_res(R, suma_mes(ini, -12), suma_mes(ref, -12), l) for l in ("Ventas", "EBIT")} if R["meses"] else {}
    X["p_org"], X["p_opt"], X["p_mod"] = pres(R, "org"), pres(R, "plan_optimo"), pres(R, "modelo")
    X["ppto_ytd"] = {k: {l: pres_suma(p, l, ini, ref) for l in ("Ventas", "EBIT")} for k, p in (("org", X["p_org"]), ("opt", X["p_opt"]), ("mod", X["p_mod"]))}
    X["ppto_ej"] = {k: {l: pres_suma(p, l) for l in ("Ventas", "EBITDA", "EBIT", "Resultado neto", "Gastos de estructura")} for k, p in (("org", X["p_org"]), ("opt", X["p_opt"]), ("mod", X["p_mod"]))}
    X["real_hasta"] = (X["p_org"] or {}).get("real_hasta")
    rh = X["real_hasta"] or ini
    X["ytd_hasta_rh"] = suma_res(R, ini, min(rh, ref), "EBIT") if R["meses"] else None
    X["post_rh"] = {"real": suma_res(R, suma_mes(rh, 1), ref, "EBIT") if R["meses"] and rh < ref else 0.0,
                    "org": pres_suma(X["p_org"], "EBIT", suma_mes(rh, 1), ref) if rh < ref else 0.0,
                    "meses": [m for m in R["meses"] if rh < m <= ref]}
    pr = (D["ppres"] or {}).get("presupuesto", D["ppres"] or {})
    X["pr"] = pr
    X["caja"] = pr.get("caja") or {}
    X["solv"] = pr.get("solvencia") or {}
    ev = (D["peva"] or {}).get("eva") or {}
    X["ev"] = ev
    pv = (D["pval"] or {}).get("valor", D["pval"] or {})
    X["pv"] = pv
    X["alt"] = {x["ej"]: x for x in (pv.get("altman") or {}).get("anual", [])}
    X["don"] = pv.get("donaldson") or {}
    X["apv"] = pv.get("apv") or {}
    X["tasas"] = pv.get("tasas") or {}
    import re as _re
    _l = next((l for l in pv.get("lectura", []) if "Ku" in l), "")
    _m = _re.search(r"Ku ([0-9]+(?:\.[0-9]+)?)\s*%", _l)
    X["ku"] = float(_m.group(1)) / 100 if _m else None
    X["mc"] = S.get("montecarlo") or {}
    X["al"] = alertas_de(f)
    X["activas"] = [x for x in X["al"] if x[3]]
    # cierre
    C = D["cierre"] or {"meses": []}
    X["CM"] = {m["mes"]: m for m in C.get("meses", [])}
    X["cerrado_hasta"] = C.get("cerrado_hasta", "")
    X["estado_ref"] = (X["CM"].get(ref) or {}).get("estado", "cerrado" if ref <= X["cerrado_hasta"] else "abierto")
    X["provisorio"] = ref > X["cerrado_hasta"]
    # plazas
    pl = (D["plazas"] or {}).get("plazas", [])
    X["plazas"] = sorted(pl, key=lambda p: p["eva"])
    # proveedores
    vp = ((D["vdat"] or {}).get("prov") or {})
    X["prov_serie"] = {x["ej"]: x for x in vp.get("serie", [])}
    X["prov_top"] = vp.get("prov", [])
    tot = sum(p.get("compras", 0) for p in X["prov_top"]) or None
    X["corteva_hist"] = (sum(p["compras"] for p in X["prov_top"] if "CORTEVA" in p["prov"].upper()) / tot) if tot else None
    X["pae_hist"] = (sum(p["compras"] for p in X["prov_top"] if "PAN AMERICAN" in p["prov"].upper()) / tot) if tot else None
    X["corteva_pct"] = (X["cz"].get("fragil") or {}).get("cifras", {}).get("corteva_pct")
    # comercial
    com = D["com"] or {}
    X["com_tot"] = com.get("totales", {})
    X["com_flujos"] = [x for x in com.get("flujos", []) if x.get("plaza") == "Total"]
    # pronóstico de caja
    pron = D["pron"] or {}
    X["pron_err30"] = ((pron.get("errores") or {}).get("30") or {}).get("final")
    # metas
    X["metas"] = (D["metas"] or {}).get("metas", [])
    X["meta_ppal"] = next((m for m in X["metas"] if m.get("principal")), X["metas"][0] if X["metas"] else None)
    # trilema
    X["tri"] = (D["tri"] or {}).get("triangulo") or {}
    X["tri_res"] = (D["tri"] or {}).get("resumen_actual") or {}
    return X


# ------------------------------------------------------------------ gráficos (ED.*) con la operación en cada marca
def graficos(D, X) -> list[tuple[str, str, dict]]:
    E, S, f = D["E"], D["S"], D["f"]
    G = []
    h = X["ej_hist"]
    G.append(("g_roic", "lineas", {
        "x": [ej2(x["ej"]) for x in h], "dec": 1, "unidad": " %",
        "series": [
            {"nombre": "ROIC", "valores": [round(x["roic"] * 100, 2) for x in h], "color": "--dato",
             "ops": [f"NOPAT {_n(x['nopat'])} ÷ capital promedio {_n(x['K'], 1)} M USD" for x in h]},
            {"nombre": "ROIC repetible", "valores": [round(x["roic_rep"] * 100, 2) for x in h], "color": "--dato-2",
             "ops": [f"NOPAT repetible {_n(x['nopat_rep'])} ÷ capital {_n(x['K'], 1)} M USD" for x in h]},
            {"nombre": "WACC", "valores": [round(x["wacc"] * 100, 2) for x in h], "color": "--tinta-2",
             "ops": ["Σ peso × costo de cada fuente (PN, bancos, proveedores con y sin costo)" for x in h]}]}))
    G.append(("g_eva", "barras", {
        "categorias": [ej2(x["ej"]) for x in h], "dec": 1, "unidad": " M",
        "series": [
            {"nombre": "EVA informado", "valores": [round(x["eva"], 2) for x in h], "color": "--dato",
             "ops": [f"NOPAT {_n(x['nopat'])} − WACC {_n(x['wacc'] * 100)} % × K {_n(x['K'], 1)}" for x in h]},
            {"nombre": "EVA repetible", "valores": [round(x["eva_rep"], 2) for x in h], "color": "--dato-3",
             "ops": [f"NOPAT repetible {_n(x['nopat_rep'])} − cargo {_n(x['wacc'] * x['K'])}" for x in h]}]}))
    e = X["e"]
    corto = {"Margen insumos a reposición": "Margen insumos", "Servicios y bonificaciones": "Servicios y bonif.", "Estructura (TC real de EJ26)": "Estructura",
             "Financiación de proveedores": "Financ. proveedores", "Tenencia de stock": "Tenencia", "Remedición en pesos": "Remedición $",
             "Intereses en pesos": "Intereses $", "Licuación de estructura": "Licuación"}
    pasos = [{"nombre": corto.get(k, k), "valor": round(v, 3), "op": f"{k}: resultado antes de impuestos, {ej2(D['ejc'])}"} for k, v in e["rep_musd"].items()]
    rep = sum(e["rep_musd"].values())
    pasos.append({"nombre": "Repetible", "valor": round(rep, 3), "total": True, "op": "Σ de las cinco causas repetibles"})
    pasos += [{"nombre": corto.get(k, k), "valor": round(v, 3), "op": f"{k}: renta macro, no repetible"} for k, v in e["norep_musd"].items() if abs(v) > 0.0005]
    tot = rep + sum(e["norep_musd"].values())
    pasos.append({"nombre": "Res. operativo", "valor": round(tot, 3), "total": True, "op": "repetible + rentas macro"})
    pasos.append({"nombre": "Impuesto 35 %", "valor": round(-tot * S["t"], 3), "op": f"− {_n(tot)} × 35 %"})
    pasos.append({"nombre": "NOPAT", "valor": round(e["nopat"], 3), "total": True, "op": "resultado operativo × (1 − 35 %)"})
    pasos.append({"nombre": "Cargo por capital", "valor": round(-e["cargo"], 3), "op": f"− WACC {_n(e['wacc'] * 100)} % × K {_n(e['K'], 1)}"})
    pasos.append({"nombre": "EVA", "valor": round(e["eva"], 3), "total": True, "op": "NOPAT − cargo por capital"})
    G.append(("g_cascada", "cascada", {"pasos": pasos, "dec": 2, "unidad": " M", "alto": 380}))
    pl = X["plazas"]
    if pl:
        G.append(("g_plazas", "barras", {
            "categorias": [ABREV.get(p["entidad"], p["entidad"]) for p in pl],
            "dec": 2, "decEje": 1, "unidad": " M", "etiquetas": True,
            "series": [{"nombre": "EVA", "valores": [round(p["eva"] / 1e6, 3) for p in pl],
                        "colores": ["--negativo" if p["eva"] < 0 else "--dato" for p in pl],
                        "ops": [f"NOPAT {_n(p['nopat'] / 1e6)} − cargo {_n(p['cargo'] / 1e6)} (WACC × capital {_n(p['capital'] / 1e6, 1)})" for p in pl]}]}))
    pe = X["ppto_ej"]
    if pe["org"]["EBIT"] is not None:
        cats = ["Base (organigrama)", "Estimación estadística", "Óptimo (base + palancas)"]
        ks = ["org", "mod", "opt"]
        G.append(("g_ppto", "barras", {
            "categorias": cats, "dec": 2, "unidad": " M",
            "series": [{"nombre": "EBIT EJ27", "valores": [round(pe[k]["EBIT"], 2) for k in ks], "colores": ["--dato", "--dato-2", "--especial"],
                        "ops": [f"Σ EBIT jul-26 a jun-27 (real hasta {X['real_hasta'] or 's/d'})" for _ in ks]},
                       {"nombre": "Resultado neto EJ27", "valores": [round(pe[k]["Resultado neto"], 2) for k in ks], "colores": ["--dato-3", "--dato-3", "--especial"],
                        "ops": ["EBIT + resultados financieros − impuesto" for _ in ks]}]}))
    cj = X["caja"]
    if cj.get("diario"):
        di = cj["diario"]
        idx = list(range(0, len(di["dias"]), 7)) + ([len(di["dias"]) - 1] if (len(di["dias"]) - 1) % 7 else [])
        xs = [di["dias"][i][8:10] + "/" + di["dias"][i][5:7] for i in idx]
        G.append(("g_caja", "lineas", {
            "x": xs, "dec": 2, "unidad": " M", "decEje": 0,
            "series": [{"nombre": "Base", "valores": [round(di["base"][i], 2) for i in idx], "color": "--negativo",
                        "ops": [f"saldo proyectado sin palancas ni deuda nueva, {di['dias'][i]}" for i in idx]},
                       {"nombre": "Óptimo", "valores": [round(di["optimo"][i], 2) for i in idx], "color": "--especial",
                        "ops": [f"base + caja de las palancas + renovación de vencimientos, {di['dias'][i]}" for i in idx]},
                       {"nombre": "Mitad", "valores": [round(di["mitad"][i], 2) for i in idx], "color": "--dato-2",
                        "ops": [f"base + la mitad de las palancas, {di['dias'][i]}" for i in idx]},
                       {"nombre": "Caja mínima", "valores": [cj["caja_minima"]] * len(idx), "color": "--gris",
                        "ops": ["reserva operativa definida por Tesorería" for _ in idx]}]}))
    ev = X["ev"]
    if ev.get("puente"):
        G.append(("g_puente", "cascada", {"dec": 2, "unidad": " M", "pasos": [
            {"nombre": p["t"].split(" (")[0].replace("EVA repetible 12 meses a ", "EVA rep. ")[:34], "valor": round(p["usd_m"], 3), "total": bool(p.get("total")),
             "especial": p.get("total") and p is ev["puente"][-1],
             "op": ("punto de partida medido" if p.get("total") and p is ev["puente"][0] else
                    "suma de las palancas sin doble conteo" if p.get("total") else f"palanca {p.get('palanca')}, factibilidad {p.get('factibilidad')}")} for p in ev["puente"]]}))
    alt = X["alt"]
    if alt:
        ks = [k for k in sorted(alt) if k >= 2016]
        G.append(("g_z", "barras", {"categorias": [ej2(k) for k in ks], "dec": 2, "series": [
            {"nombre": "Z″", "valores": [round(alt[k]["z"], 2) for k in ks], "colores": ["--dato" if alt[k]["z"] >= _AL.SEGURA else "--dato-2" if alt[k]["z"] >= _AL.CRITICA else "--negativo" for k in ks],
             "ops": [f"3,25 + 6,56·{_n(alt[k]['x1'], 3)} + 3,26·{_n(alt[k]['x2'], 3)} + 6,72·{_n(alt[k]['x3'], 3)} + 1,05·{_n(alt[k]['x4'], 3)} · {alt[k]['bre']}" for k in ks]}]}))
    return G


ABREV = {"General Villegas": "G. Villegas", "Marcos Juárez": "M. Juárez", "Venado Tuerto": "V. Tuerto", "Villa Dolores": "V. Dolores",
         "Comercios Centro": "Com. Centro", "Neg. Especiales": "Neg. esp.", "Combustibles": "Combust.", "Teodelina": "Teodel."}


def script_graficos(G) -> str:
    return "<script>\n" + "\n".join(f'ED.{t}(document.getElementById("{i}"), {json.dumps(o, ensure_ascii=False)});' for i, t, o in G) + "\n</script>"


def fig(id_, titulo, sub, fuente, ruta=None):
    r = f' · en la app: <b>{esc(ruta)}</b>' if ruta else ""
    return (f'<figure><figcaption class="t">{titulo}</figcaption><figcaption class="s">{sub}</figcaption><div id="{id_}"></div>'
            f'<figcaption class="f">Fuente: {fuente}{r}</figcaption></figure>')


# ------------------------------------------------------------------ MANUAL
CSS_EXTRA = """
.pantalla{font-family:var(--rotulo);font-size:13px;letter-spacing:.05em;text-transform:uppercase;color:var(--gris);margin-top:44px}
.pantalla code{font-family:var(--rotulo);color:var(--dato);text-transform:none;letter-spacing:0;font-size:15px}
.indice{columns:2;column-gap:32px;font-family:var(--rotulo);font-size:15px}.indice li{break-inside:avoid}
.nota{font-family:var(--rotulo);font-size:13px;color:var(--gris)}
.cita-t{border-left:1px solid var(--tinta);padding-left:14px;margin:14px 0}
.cita-t b{font-family:var(--rotulo)}
.preg dt{font-weight:600;margin-top:16px}.preg dd{margin:4px 0 0 0}
@media print{body{font-size:12.5pt}.ed{max-width:none}figure,table,.recuadro,.cifras,.preg dt,.preg dd{break-inside:avoid}h2{break-after:avoid}
  .salto{break-before:page}.globo{display:none!important}@page{size:A4;margin:16mm 14mm}
  .tabla{overflow:visible}table{min-width:0;font-size:10.5pt}thead th{font-size:9pt}tbody td{padding:5px 6px}}
.col .tabla table{min-width:0}
"""


def manual(D, X) -> str:
    S, M, f, a, E, ejc, ref = D["S"], D["M"], D["f"], D["a"], D["E"], D["ejc"], D["ref"]
    e = X["e"]
    c12, cz = X["c12"], X["cz"]
    ejr = D["ejr"]
    hoy = X["hoy"]
    o = []
    add = o.append
    prov_txt = (f' <b>{Mes_l(ref)} está {esc(X["estado_ref"].replace("_", " "))}</b>: el último mes cerrado es {mes_l(X["cerrado_hasta"])}; las cifras de los meses posteriores son provisorias.'
                if X["provisorio"] else "")
    # ---------- portada
    titular = (f"DESAB vende {mu(f['ventas'], 0)} y {X['verbo']}: el problema es el capital y una estructura que el margen no paga"
               if not X["crea"] else f"DESAB vende {mu(f['ventas'], 0)} y crea valor; el desafío es sostenerlo sin la macro")
    add(f"""<div class="cabezal"><b>DESAB S.A. · Directorio</b><span>{hoy.strftime('%d/%m/%Y')}</span><span>Equipo JPR</span></div>
<header class="apertura col"><div class="seccion">Manual de exposición <i>· Tablero de la Dirección · Pentágono del Valor</i></div>
<h1>{titular}</h1>
<p class="bajada">En los doce meses a {mes_l(ref)} el ROIC fue {pc(f['roic'])} contra un costo de capital de {pc(f['wacc'], 2)}: el EVA es {mu(f['eva'])}. Sin las rentas de la macro, {mu(f['eva_rep'])}.</p>
<div class="firma">Equipo JPR · guía para exponer cada pantalla y cada cifra · M USD salvo los estados RT 54, en pesos</div></header>""")
    # ---------- tesis (Minto)
    m1 = (f"<b>Lo que pasó: {X['verbo']}.</b> En {ej2(ejc)} el ROIC fue {pc(e['roic'], 2)} contra un WACC de {pc(e['wacc'], 2)} (costo efectivo medido de todas las fuentes): EVA {mu(e['eva'])}. "
          f"En los doce meses a {mes_l(ref)}, {mu(f['eva'])}{' y empeora' if not X['mejora'] else ' y mejora'} (hace un año, {mu(a['eva']) if a else 's/d'}).")
    mac = cz.get("macro", {}).get("cifras", {})
    m2 = (f"<b>Por qué: el margen no paga la estructura y el capital es grande.</b> Entre EJ13 y {ej2(ejc)}, {pc(mac.get('pct_macro'), 0)} del NOPAT vino de la macro; sin ella el EVA acumulado es {mu(mac.get('eva_rep_acum'), 1)} contra {mu(mac.get('eva_acum'), 1)} informado. "
          f"Se cobra a {dias(e['dias']['cobro'], 0)} y los proveedores financian {pc(e['w_prov'], 0)} del capital.")
    cj = X["caja"]
    m3 = (f"<b>Lo que prevemos y prescribimos: sin cambios, la caja no alcanza.</b> La caja diaria base del EJ27 toca {mu(cj['base']['minimo']['usd_m'])} el {dt.date.fromisoformat(cj['base']['minimo']['fecha']).strftime('%d/%m/%Y')} y pasa {cj['base']['dias_bajo_minimo']} días debajo de la caja mínima de {mu(cj['caja_minima'])}. "
          f"Ocho palancas llevan el EVA repetible de {mu(X['ev']['empresa']['eva_rep'])} a {mu(X['ev']['eva_con_palancas'])} y liberan {mu(-sum(c['capital_fin_musd'] for c in X['ev']['capital']), 1)} de capital.") if cj and X["ev"] else ""
    add(f"""<div class="col"><h2>La respuesta primero</h2>
<div class="cifras"><div><b>{pp(f['spread'])}</b><span>spread ROIC − WACC, {p12(ref)}</span></div><div><b>{mu(f['eva'], 1)}</b><span>EVA, {p12(ref)}</span></div>
<div><b>{mu(f['eva_rep'], 1)}</b><span>EVA repetible (sin rentas macro), {p12(ref)}</span></div>
<div class="esp"><b>{mu(X['ev'].get('eva_con_palancas'), 1) if X['ev'] else 's/d'}</b><span>EVA repetible con las palancas (régimen pleno)</span></div></div>
<ol><li>{m1}</li><li>{m2}</li><li>{m3}</li></ol>
<div class="recuadro especial"><h3>La decisión que se pide</h3><p>{esc(S['narrativa']['decision'])} Con tres reglas: ninguna inversión con RONIC menor que el WACC, caja diaria nunca debajo de la mínima sin financiamiento acordado y sin alargar el plazo de Corteva.</p></div>
<p class="nota">{prov_txt} Orden de la reunión: tesis (3′) · qué pasó (8′) · por qué (8′) · qué prevemos (7′) · qué prescribimos (6′) · decisiones (3′).</p>
<h3>Contenido</h3><ol class="indice"><li>Cómo leer el tablero</li><li>Síntesis: portada y pentágono</li><li>Qué pasó</li><li>Por qué pasó</li><li>Qué prevemos: presupuesto y caja diaria</li><li>Qué prevemos: riesgo y solvencia</li><li>Qué prescribimos</li><li>Control y cierre</li><li>Gobierno y Manual de la Dirección</li><li>Fundamento teórico</li><li>Glosario</li><li>Preguntas difíciles</li><li>Fuentes y cifras</li></ol></div>""")
    # ---------- cómo leer
    add(f"""<div class="col salto"><h2>Todo el tablero se lee con una sola gramática</h2>
<p class="capitular">Cascada para componer un total, barras para comparar, líneas para series y dispersión para relaciones. Azul es lo real; verde, la propuesta o la meta; rojo, lo que resta. Al pasar el mouse por cualquier marca aparece la operación que la produce, y al tocarla se abre hasta el asiento y el comprobante.</p>
<p>Arriba a la derecha se elige el <b>mes</b>: todos los indicadores de doce meses se recalculan a ese mes. La etiqueta del cierre dice si el mes está cerrado, en cierre o abierto; con un mes no cerrado, las cifras son provisorias. Todo monto está en millones de dólares (M USD) al dólar BNA, salvo los estados RT 54, que van en pesos de cierre.</p>
<div class="recuadro"><h3>Las dos varas</h3><p>El EVA se mide con el <b>costo efectivo</b> de las fuentes ({pc(e['wacc'], 2)} en {ej2(ejc)}: patrimonio, bancos y proveedores con y sin interés, muchos a tasa cero). La valuación usa el <b>costo de oportunidad</b> del negocio, Ku{(' = ' + pc(X['ku'], 2)) if X['ku'] else ''}, que suma las primas de riesgo país, tamaño e iliquidez. No se mezclan: una mide si el negocio paga lo que usa; la otra, cuánto vale.</p></div></div>""")
    # ---------- síntesis
    al = X["al"]
    add(f"""<div class="col salto"><div class="pantalla">Pantallas <code>#/</code> y <code>#/pentagono</code></div>
<h2>Cinco vértices, {len(X['activas'])} alertas encendidas de {len(al)}</h2>
<p class="capitular">La portada (<b>#/</b>) dice la tesis en una frase: «{esc(S['narrativa']['titular'])}». {esc(S['narrativa']['porque'])} El pentágono (<b>#/pentagono</b>) resume la salud en cinco vértices, todos con doce meses móviles: nunca un mes por doce, porque DESAB es estacional.</p>
{tabla(['Vértice', 'Valor ' + mes_c(ref), 'Fórmula', 'Alerta'], [[esc(x[0]), x[5], esc(x[2]), 'encendida' if x[3] else '—'] for x in al])}
<p>El índice del pentágono es {x_(f['ip'])} (neutral 0,25; hace un año {x_(a['ip']) if a else 's/d'}). La probabilidad de que el EVA de los próximos doce meses sea negativo, según el Monte Carlo de 10.000 escenarios, es {pc(f.get('p_eva_neg_mc') or f['p_eva_neg'], 0)}.</p>
<div class="recuadro"><h3>Qué decir</h3><p>«El tablero tiene cinco luces. Hoy {len(X['activas'])} están encendidas. La primera, el spread: {pp(f['spread'])}. Quiere decir que cada dólar que usa la empresa rinde menos de lo que cuesta.»</p></div>
<div class="recuadro alerta"><h3>Si preguntan por qué el «momentum» es negativo</h3><p>Es el cambio del EVA en un año sobre las ventas de hace un año: {pp(f['momentum'])}. De eso, {pp(f['mom_prestado'])} es «momentum prestado» por la baja del WACC, no mérito de la operación.</p></div></div>""")
    # ---------- 1 · qué pasó
    h = X["ej_hist"]
    eje = [x for x in h if x["ej"] >= 2019]
    add(f"""<div class="col salto"><div class="pantalla">1 · Qué pasó · <code>#/spread</code> <code>#/roic</code> <code>#/resultados</code> <code>#/flujos</code> <code>#/tradicional</code> <code>#/bienes</code></div>
<h2>{"En " + str(X['n_ok']) + " de " + str(len(h)) + " ejercicios el ROIC superó al WACC; sin la macro, en " + str(X['n_rep_ok'])}</h2>
<p class="capitular">DESAB vendió {mu(e['ventas'], 1)} en {ej2(ejc)} con un capital promedio de {mu(e['K'], 1)} (rotación {x_(e['rotacion'])} veces). Ganó, después del impuesto operativo, {mu(e['nopat'])}: un ROIC de {pc(e['roic'], 2)}. El capital cuesta {pc(e['wacc'], 2)}, es decir {mu(e['cargo'])} por año. La diferencia, {mu(e['eva'])}, es el EVA: valor que {signo_val(e['eva'], 'se creó', 'no se creó')}.</p></div>
{fig('g_roic', 'ROIC, ROIC repetible y WACC por ejercicio', '% sobre el capital promedio, EJ13–' + ej2(ejc), 'Rentabilidad (/api/rentabilidad/serie), réplica de Clarion; WACC = costo efectivo medido de todas las fuentes.', '#/roic')}
{fig('g_eva', 'EVA informado y EVA repetible', 'M USD por ejercicio, EJ13–' + ej2(ejc), 'Rentabilidad (/api/rentabilidad/serie). Repetible = sin tenencia, remedición, intereses en pesos ni licuación.', '#/spread')}
<div class="col"><h3>Las rentas macro, ejercicio por ejercicio</h3>
{tabla(['Ejercicio', 'Ventas', 'ROIC', 'WACC', 'EVA', 'EVA repetible', 'Licuación', 'Remedición', 'Tenencia', 'Intereses $'],
       [[ej2(x['ej']), _n(x['ventas'], 1), pc(x['roic']), pc(x['wacc']), _n(x['eva']), _n(x['eva_rep']), _n((x['rentas'] or {}).get('licuacion') or 0), _n((x['rentas'] or {}).get('remedicion') or 0), _n((x['rentas'] or {}).get('tenencia') or 0), _n((x['rentas'] or {}).get('intereses') or 0)] for x in eje])}
<p class="nota">M USD salvo %, antes de impuestos en las rentas. Fuente: /api/rentabilidad/serie.</p>
<h3>El ejercicio en curso</h3>
<p>Desde julio a {mes_l(ref)} ({ej2(ejr)}) la venta es {mu(X['ytd'].get('Ventas'), 1)} ({signo_val((X['ytd'].get('Ventas') or 0) - (X['ytd_ant'].get('Ventas') or 0), '+', '')}{_n(((X['ytd'].get('Ventas') or 0) / (X['ytd_ant'].get('Ventas') or 1) - 1) * 100, 1)} % contra el mismo tramo del ejercicio anterior) y el EBIT de gestión {mu(X['ytd'].get('EBIT'))}. Pero en los doce meses a {mes_l(ref)} las rentas macro {signo_val(X['rentas12'], 'suman', 'restan')} {mu(abs(X['rentas12']), 1)} antes de impuestos (la remedición en pesos, {mu(c12.get('Remedición en pesos'), 1)}): por eso el ROIC total ({pc(f['roic'])}) queda debajo del repetible ({pc(f['roic_rep'])}).</p>
<div class="recuadro"><h3>Qué decir</h3><p>«Durante años la macro tapó un margen fino: la licuación de la estructura y los intereses en pesos sumaban. Hoy la macro resta. Lo que queda, el negocio solo, rinde {pc(f['roic_rep'])} contra {pc(f['wacc'], 2)}.»</p></div>
<div class="recuadro alerta"><h3>Si preguntan por qué el EBIT del ejercicio es positivo y el EVA negativo</h3><p>El EBIT de julio a {mes_l(ref)} ({mu(X['ytd'].get('EBIT'))}) es de gestión, en dólares y antes del cargo por capital; el EVA de doce meses incluye la remedición en pesos y descuenta {mu(f['wacc'] * f['K_p'])} de costo del capital promedio ({mu(f['K_p'], 1)}). {'Además, ' + mes_l(ref) + ' no tiene todavía el costo propio cargado: el margen del mes es provisorio.' if X['provisorio'] else ''}</p></div>
<p><b>Otras pantallas del bloque.</b> <b>#/flujos</b>: FCFF {mu(X['tri_res'].get('fcff_ej'))}, FCFE {mu(X['tri_res'].get('fcfe_ej'))} y FCFD {mu(X['tri_res'].get('fcfd_ej'))} del último ejercicio (flujo a la firma, al accionista y a los acreedores). <b>#/tradicional</b>: los ratios clásicos (liquidez, endeudamiento, rotaciones) del balance. <b>#/bienes</b>: bienes de uso por rubro y su amortización.</p></div>""")
    # cascada
    add(fig("g_cascada", f"Del margen al EVA, {ej2(ejc)}", "M USD, ejercicio cerrado; causas antes de impuestos", "Rentabilidad (/api/rentabilidad/serie): causas repetibles y rentas macro; impuesto operativo 35 %.", "#/roic"))
    # ---------- 2 · por qué
    mg, capz, frag = cz.get("margen", {}), cz.get("capital", {}), cz.get("fragil", {})
    plz = X["plazas"]
    neg = [p for p in plz if p["eva"] < 0]
    flu = X["com_flujos"][-1] if X["com_flujos"] else {}
    gr = X["granos"]
    ps = X["prov_serie"].get(ejc, {})
    add(f"""<div class="col salto"><div class="pantalla">2 · Por qué pasó · <code>#/plan-eva</code> <code>#/plan-unidades</code> <code>#/mapa</code> y módulos comerciales</div>
<h2>Cuatro causas: margen, capital, macro y fragilidad</h2>
<p class="capitular">El árbol de causas (en <b>#/plan-eva</b> baja hasta la cuenta, la plaza y el cliente) ordena el problema en cuatro ramas. Las dos primeras explican la pérdida; la tercera explica por qué no se vio antes; la cuarta, el riesgo.</p>
<ol class="pasos">
<li><div><b>{esc(mg.get('titulo', 'Margen'))}.</b> {esc(mg.get('tesis', ''))}<span class="resp">margen insumos {pc(mg.get('cifras', {}).get('margen_insumos_pct'))} · estructura {pc(mg.get('cifras', {}).get('estructura_pct'))} de la venta · {ej2(ejc)}</span></div></li>
<li><div><b>{esc(capz.get('titulo', 'Capital'))}.</b> {esc(capz.get('tesis', ''))}<span class="resp">cobro {dias(capz.get('cifras', {}).get('dias_cobro'), 0)} · stock {dias(capz.get('cifras', {}).get('dias_stock'), 0)} · cargo {mu(capz.get('cifras', {}).get('cargo'))}</span></div></li>
<li><div><b>{esc(cz.get('macro', {}).get('titulo', 'Macro'))}.</b> {esc(cz.get('macro', {}).get('tesis', ''))}<span class="resp">EJ13–{ej2(ejc)}</span></div></li>
<li><div><b>{esc(frag.get('titulo', 'Fragilidad'))}.</b> {esc(frag.get('tesis', ''))}<span class="resp">proveedores {pc(frag.get('cifras', {}).get('w_prov'), 0)} del capital · bancos {pc(frag.get('cifras', {}).get('w_banco'), 0)} · patrimonio {pc(frag.get('cifras', {}).get('w_eq'), 0)}</span></div></li></ol>
<h3>Unidades de negocio (#/plan-unidades)</h3>
{tabla(['Unidad', 'EVA 12 m', 'EVA repetible', 'ROIC repetible', 'Palancas (EVA)', 'Caja de palancas'],
       [[esc((D['pport'] or {}).get('unidades', {}).get('nombres', {}).get(k, k)), _n(u['eva_unidad_12m']), _n(u['eva_rep_12m']), pc(u['roic_rep_12m']), _n(u['eva_palancas_sin_doble_conteo']), _n(u['caja_palancas'])]
        for k, u in ((D['pport'] or {}).get('unidades', {}).get('optimos', {}) or {}).items()])}
<p class="nota">M USD, doce meses a {mes_l(((D['pport'] or {}).get('unidades', {}).get('ultima_ventana') or {}).get('ym', ref))}. Fuente: /api/pentagono/plan?parte=portada (EVA oficial de cada unidad, Σ = DESAB).</p></div>
{fig('g_plazas', f'EVA por plaza y negocio, {ej2(ejc)}', 'M USD; rojo = destruye valor', 'Rentabilidad por plaza (/api/rentabilidad/plazas): resultado directo, estructura central repartida y capital de cada plaza.', '#/mapa')}
<div class="col"><p>{len(neg)} de {len(plz)} entidades destruyen valor; las que más: {', '.join(esc(p['entidad']) + ' (' + _n(p['eva'] / 1e6) + ')' for p in neg[:4])}. Las que más crean: {', '.join(esc(p['entidad']) + ' (' + _n(p['eva'] / 1e6) + ')' for p in sorted(plz, key=lambda p: -p['eva'])[:3])}.</p>
<h3>Clientes</h3>
<p>La cartera de insumos tuvo {_n(X['com_tot'].get('ej26', {}).get('activos', 0), 0)} clientes activos en {ej2(ejc)}, con una venta de {mu((X['com_tot'].get('ej26', {}).get('venta') or 0) / 1e6, 1)}. {'En ' + esc(flu.get('etq', '')) + ' se perdieron ' + _n(flu.get('perdidos', 0), 0) + ' clientes (' + mu((flu.get('venta_perdida') or 0) / 1e6, 1) + ') y entraron ' + _n(flu.get('nuevos', 0), 0) + '; la retención neta de la venta fue ' + pc(flu.get('nrr'), 0) + '.' if flu else ''} Pareto: {esc(PUNTUALES['pareto_clientes'])}.</p>
<h3>Proveedores</h3>
<p>Las compras de {ej2(ejc)} fueron {mu((ps.get('compras') or 0) / 1e6, 1)}; los cinco primeros proveedores concentran {pc(ps.get('top5'), 0)} (HHI {_n(ps.get('hhi') or 0, 0)}). El grupo Corteva es {pc(X['corteva_pct'], 0)} de las compras del ejercicio{' y ' + pc(X['corteva_hist'], 0) + ' de las compras acumuladas de los principales proveedores' if X['corteva_hist'] else ''}; Pan American, en combustibles, {pc(X['pae_hist'], 0) if X['pae_hist'] else 's/d'} de ese acumulado. Si Corteva acorta el plazo, la caja no tiene respaldo: es la fragilidad, no la causa de la pérdida.</p>
<h3>Granos</h3>
<p>Granos movió {_n(gr.get('t') or 0, 0)} t en {ej2(gr.get('ej', ejc))} con ventas de {mu(gr.get('ventas'), 1)} y un resultado de {mu(gr.get('resultado'))}, contra una estructura propia de {mu(gr.get('estructura'))}. {esc(next((x['d'] for x in X['fuera'] if x['t'].startswith('Granos')), ''))}</p>
<div class="recuadro"><h3>Qué decir</h3><p>«No es un problema de precios: es de capital y estructura. Cobramos a {dias(e['dias']['cobro'], 0)}, y lo que nos salva es que pagamos a los proveedores más tarde todavía. Eso funciona mientras Corteva lo permita.»</p></div></div>""")
    # ---------- 3 · qué prevemos: presupuesto y caja
    pe, py = X["ppto_ej"], X["ppto_ytd"]
    b, op, mi = cj.get("base", {}), cj.get("optimo", {}), cj.get("optimo_mitad", {})
    fmt_f = lambda s: dt.date.fromisoformat(s).strftime("%d/%m/%Y") if s else "s/d"
    err = X["pron_err30"] or {}
    add(f"""<div class="col salto"><div class="pantalla">3 · Qué prevemos · <code>#/plan-presupuesto</code> <code>#/caja</code> <code>#/plan-caja</code> <code>#/trilema</code></div>
<h2>{'El presupuesto base apenas empata y la caja base se queda corta' if (pe['org']['Resultado neto'] or 0) < 0.5 else 'El presupuesto base gana, pero la caja base se queda corta'}</h2>
<p class="capitular">El EJ27 se presupuesta de tres maneras en <b>#/plan-presupuesto</b>: la <b>base</b> por organigrama (partida por partida, con lo real hasta {mes_l(X['real_hasta']) if X['real_hasta'] else 's/d'}), la <b>estimación estadística</b> (el método que mejor pronosticó cada línea en la prueba EJ14–EJ26) y el <b>óptimo</b> (base más las palancas, sin doble conteo y sin subir precios donde la demanda es elástica).</p>
{tabla(['EJ27, M USD', 'Ventas', 'EBITDA', 'EBIT', 'Resultado neto'], [[n, _n(pe[k]['Ventas'], 1), _n(pe[k]['EBITDA']), _n(pe[k]['EBIT']), _n(pe[k]['Resultado neto'])] for n, k in (('Base (organigrama)', 'org'), ('Estimación estadística', 'mod'), ('Óptimo', 'opt'))], destacada=2)}</div>
{fig('g_ppto', 'EBIT y resultado neto del EJ27 según el presupuesto', 'M USD, julio 2026 – junio 2027', 'Estado de resultados de gestión y versiones del presupuesto (/api/pentagono/resultados).', '#/plan-presupuesto')}
<div class="col"><h3>Real contra presupuesto, julio a {mes_l(ref)}</h3>
{tabla(['Julio a ' + mes_c(ref), 'Ventas', 'EBIT'], [['Real', _n(X['ytd'].get('Ventas'), 2), _n(X['ytd'].get('EBIT'))], ['Base', _n(py['org']['Ventas'] or 0, 2), _n(py['org']['EBIT'] or 0)], ['Estimación estadística', _n(py['mod']['Ventas'] or 0, 2), _n(py['mod']['EBIT'] or 0)]])}
<p>La base y la estimación estadística incorporan lo real hasta {mes_l(X['real_hasta']) if X['real_hasta'] else 's/d'}. {('El desvío está en ' + ', '.join(mes_l(m) for m in X['post_rh']['meses']) + ': EBIT real ' + mu(X['post_rh']['real']) + ' contra ' + mu(X['post_rh']['org']) + ' de la base. ' + ('Ese tramo está en cierre y sin el costo propio cargado: el margen puede bajar cuando se cierre, así que no hay que presentarlo como un logro todavía.' if X['provisorio'] else '')) if X['post_rh']['meses'] else ''}</p>
<h3>Caja diaria (#/caja y #/plan-caja)</h3>
<p>La caja diaria parte del flujo directo real (cobranzas, pagos, cheques, sueldos, impuestos) hasta el {fmt_f(cj.get('ultimo_real'))} y proyecta día por día sin financiamiento nuevo. La <b>base</b> toca su mínimo de {mu(b.get('minimo', {}).get('usd_m'))} el {fmt_f(b.get('minimo', {}).get('fecha'))}, pasa {b.get('dias_bajo_minimo')} días debajo de la caja mínima de {mu(cj.get('caja_minima'))} y necesita, en el peor día, {mu(b.get('faltante_max_vs_minimo'))} para volver a la mínima: ésa es la deuda pico que habría que financiar. Con las palancas (<b>óptimo</b>), el mínimo es {mu(op.get('minimo', {}).get('usd_m'))} el {fmt_f(op.get('minimo', {}).get('fecha'))} y los días debajo de la mínima bajan a {op.get('dias_bajo_minimo')}; con la mitad de las palancas, {mi.get('dias_bajo_minimo')}.</p></div>
{fig('g_caja', 'Caja diaria proyectada del EJ27', 'M USD, saldo cada siete días; la línea gris es la caja mínima', 'Caja multiescala validada (/api/pentagono/plan?parte=presupuesto): real hasta el último día y proyección sin deuda nueva.', '#/plan-caja')}
<div class="col"><p>¿Qué tan confiable es? El pronóstico de caja con red neuronal (<b>#/caja</b>) se probó hacia atrás en {err.get('n', 's/d')} cortes: a 30 días se equivoca en promedio {mu(err.get('mae'))} (sesgo {mu(err.get('sesgo'))}). Sirve para anticipar el mes, no para el día exacto.</p>
<p><b>#/trilema</b> pone rentabilidad, liquidez y solvencia en una misma escala de 0 a 100: hoy {_n(X['tri'].get('rentabilidad') or 0, 0)}, {_n(X['tri'].get('liquidez') or 0, 0)} y {_n(X['tri'].get('solvencia') or 0, 0)} (equilibrio {_n(X['tri'].get('equilibrio') or 0, 0)}); el simulador mueve cobro, stock, margen y deuda y muestra cómo se reparte el efecto entre los tres.</p>
<div class="recuadro alerta"><h3>Qué decir</h3><p>«Si no hacemos nada, entre {mes_l(min((k for k, v in b.get('mensual', {}).items() if v['min'] < 0), default=ref)) if b.get('mensual') else 's/d'} y junio la caja es negativa. No es un pronóstico pesimista: es el flujo real de hoy proyectado con el presupuesto base.»</p></div></div>""")
    # ---------- 3b · riesgo y solvencia
    al26 = X["alt"].get(ejc, {})
    tch = X["don"].get("techo") or {}
    mc = X["mc"]
    zr = e.get("z")
    nota_z = (f" La serie de Rentabilidad informa {x_(zr)} para el mismo ejercicio con otro corte de balance; la diferencia no cambia la zona." if zr and al26 and abs(zr - al26["z"]) > 0.05 else "")
    add(f"""<div class="col salto"><div class="pantalla">3 · Qué prevemos · <code>#/merton</code> <code>#/plan-valor</code></div>
<h2>{'La solvencia contable aguanta' if al26.get('z', 0) >= _AL.SEGURA else 'La solvencia contable está en zona gris' if al26.get('z', 0) >= _AL.CRITICA else 'La solvencia contable está en zona de riesgo'}{'; la probabilidad de default no es chica' if (al26.get('merton_pd') or 0) > 0.05 else ''}</h2>
<div class="cifras"><div><b>{pc(mc.get('p_eva_neg'), 0)}</b><span>P(EVA &lt; 0) próximos 12 meses, Monte Carlo de {_n(mc.get('n', 0), 0)} corridas</span></div>
<div><b>{x_(al26.get('z'))}</b><span>Altman Z″ {ej2(ejc)} · equivalente {esc(al26.get('bre', 's/d'))}</span></div>
<div><b>{pc(al26.get('merton_pd'))}</b><span>probabilidad de default de Merton a un año, {ej2(ejc)}</span></div>
<div><b>{mu(tch.get('mas_probable_sin_renovacion'), 1)}</b><span>techo de deuda bancaria de Donaldson (recesión más probable, sin renovación)</span></div></div>
<p class="capitular">El Monte Carlo sortea los impulsores del EVA con su volatilidad histórica: la mediana de los próximos doce meses es {mu(mc.get('p50'))}, con un 5 % de casos peores que {mu(mc.get('p5'))} y un 5 % mejores que {mu(mc.get('p95'))}. El Z″ de Altman para emergentes da {x_(al26.get('z'))}: zona {'segura' if al26.get('z', 0) > 5.85 else 'gris' if al26.get('z', 0) > 4.15 else 'de riesgo'}.{nota_z} Merton mira otra cosa: con activos de {mu((e.get('merton') or {}).get('V'), 1)}, deuda de {mu((e.get('merton') or {}).get('D'), 1)} y volatilidad de {pc((e.get('merton') or {}).get('sigma'), 0)}, la distancia al default es {x_(al26.get('merton_dd'))} desvíos: {pc(al26.get('merton_pd'))} de probabilidad a un año.</p>
<p>Donaldson responde la pregunta más práctica: ¿cuánta deuda bancaria se puede servir en una recesión? Con la recesión más probable y bancos que no renuevan, el techo es {mu(tch.get('mas_probable_sin_renovacion'), 1)} contra {mu(tch.get('deuda_actual'), 2)} de deuda al 30/6/{ejc}: {'no hay capacidad para deuda nueva' if (tch.get('mas_probable_sin_renovacion') or 0) < 0 else 'hay margen acotado'}. Insolvencia en {X['don'].get('n_insolvencia', 's/d')} de 12 escenarios. El colchón lo da el crédito de proveedores, no la caja.</p></div>
{fig('g_z', 'Altman Z″ por ejercicio', 'puntaje; azul oscuro = zona segura (≥ 5,85), azul claro = gris (4,35–5,85), rojo = crítica (&lt; 4,35) · ' + _AL.ETIQUETA, 'Valor y solvencia (/api/pentagono/plan?parte=valor), balances en USD de la réplica de Clarion.', '#/plan-valor')}
<div class="col"><h3>Cuánto vale (APV)</h3>
{tabla(['Escenario', 'Vu', 'Escudo fiscal', 'Subsidio proveedores', 'APV', 'Patrimonio en marcha', 'Z″ mínimo'], [[n, _n(X['apv'][k]['Vu'], 1), _n(X['apv'][k]['TS'], 1), _n(X['apv'][k]['SUB'], 1), _n(X['apv'][k]['APV'], 1), _n(X['apv'][k]['E'], 1), x_(X['apv'][k]['z_min'])] for n, k in (('Status quo', 'status_quo'), ('Plan', 'plan'), ('Óptimo con restricciones', 'optimo')) if k in X['apv']], destacada=2)}
<p class="nota">M USD. APV = valor sin deuda (a Ku) + escudo fiscal + subsidio de la tasa 0 de proveedores − costos de dificultades. Fuente: /api/pentagono/plan?parte=valor.</p>
<div class="recuadro alerta"><h3>Si preguntan si conviene tomar deuda</h3><p>No para financiar capital de trabajo: el techo de Donaldson es negativo. Sí una línea comprometida de respaldo, que no suma EVA pero baja el riesgo de que el plazo de un proveedor se corte.</p></div></div>""")
    # ---------- 4 · qué prescribimos
    ev = X["ev"]
    pal = X["pr"].get("palancas", [])
    capd = {c["palanca"]: c for c in ev.get("capital", [])}
    resp = {}
    for p in ev.get("partidas", []):
        resp.setdefault(p["palanca"], {}).setdefault(p["responsable"], 0)
        resp[p["palanca"]][p["responsable"]] += p.get("regimen") or 0
    fact = {p.get("palanca"): p.get("factibilidad") for p in ev.get("puente", []) if p.get("palanca")}
    filas = []
    for p in pal:
        rs = sorted(resp.get(p["id"], {}).items(), key=lambda x: -x[1])
        nv = sum(1 for r, _ in rs if str(r).startswith("v:"))
        rs = [(r, v) for r, v in rs if not str(r).startswith("v:")]
        quien = capd.get(p["id"], {}).get("area") or ", ".join(
            [r for r, _ in rs[:2]] + ([f"{len(rs) - 2} más"] if len(rs) > 2 else []) + ([f"{nv} vendedores"] if nv else [])) or "Dirección"
        mes_ini = next((X["pr"]["meses"][i] for i, v in enumerate(p.get("pl_mes") or []) if v), None) or next((X["pr"]["meses"][i] for i, v in enumerate(p.get("capital_mes") or []) if v), None)
        filas.append([esc(p["t"]), _n(p.get("eva_ej27") or 0), _n(-(p.get("capital_fin") or 0), 1), esc(fact.get(p["id"], capd.get(p["id"], {}).get("factibilidad", "s/d"))), esc(quien), mes_c(mes_ini) if mes_ini else "–"])
    esc_ = ev.get("escenarios", {})
    add(f"""<div class="col salto"><div class="pantalla">4 · Qué prescribimos · <code>#/plan</code> <code>#/plan-eva</code> <code>#/plan-valor</code></div>
<h2>Ocho palancas llevan el EVA repetible de {mu(ev.get('empresa', {}).get('eva_rep'), 1)} a {mu(ev.get('eva_con_palancas'), 1)}</h2>
<p class="capitular">Cada palanca está llevada a las partidas del presupuesto por organigrama donde actúa, con su área, su responsable, su efecto mes a mes y su factibilidad (alta = decisión interna con evidencia medida; media = depende de clientes o terceros; baja = decisión estructural del Directorio). Nada sube precios donde la demanda es elástica, nada toma deuda bancaria nueva, nada depende de alargar el plazo de Corteva. Lo no repetible no se presupuesta como palanca.</p>
{tabla(['Palanca', 'EVA EJ27', 'Capital liberado', 'Factibilidad', 'Responsable', 'Desde'], filas)}
<p class="nota">M USD. EVA de las palancas en el EJ27: {mu(X['pr'].get('eva_palancas_ej27'))}; en régimen pleno: {mu(X['pr'].get('eva_palancas_anual_pleno'))} por año. Fuente: /api/pentagono/plan?parte=presupuesto y parte=eva.</p></div>
{fig('g_puente', 'Puente del EVA repetible con las palancas', f"M USD por año; parte de los 12 meses a {mes_l(ev.get('ventana', ref))} (WACC {pc(ev.get('wacc'), 2)})", 'Presupuesto con EVA positivo (/api/pentagono/plan?parte=eva).', '#/plan-eva')}
<div class="col"><h3>¿Y si sale a medias?</h3>
{tabla(['Escenario', 'NOPAT', 'Capital', 'ROIC', 'EVA'], [[n, _n(esc_[k]['nopat']), _n(esc_[k]['K'], 1), pc(esc_[k]['roic']), _n(esc_[k]['eva'])] for n, k in (('Sólo las de factibilidad alta', 'solo_alta'), ('Alta y media', 'alta_y_media'), ('Todas', 'todo'), ('Todas a la mitad', 'todo_a_la_mitad')) if k in esc_])}
<p>{'Con todas las palancas a la mitad el EVA queda en ' + mu(esc_['todo_a_la_mitad']['eva']) + ': el plan necesita más de la mitad de ejecución para cruzar el cero.' if 'todo_a_la_mitad' in esc_ else ''}</p>
<h3>Decisiones que se le piden al Directorio</h3>
<ol class="pasos">
<li><div>Aprobar el presupuesto EJ27 óptimo como meta y congelarlo en la app (plan contra real mes a mes).<span class="resp">Directorio · Equipo JPR</span></div></li>
<li><div>Aprobar la política de crédito: plazo por calificación del cliente y plan de cobro de {dias(e['dias']['cobro'], 0)} a 85 días a junio de 2027; recargo por plazo = WACC × días ÷ 365 + mora esperada.<span class="resp">Créditos y cobranzas</span></div></li>
<li><div>Aprobar metas de stock por rubro al cuartil favorable y compras contra pedido.<span class="resp">Compras y logística</span></div></li>
<li><div>Pedido mínimo y atención por segmento; renegociar los productos debajo del margen mínimo.<span class="resp">Comercial</span></div></li>
<li><div>Convertir Marcos Juárez, General Villegas y Teodelina a estructura liviana (decisión estructural, factibilidad baja).<span class="resp">Directorio</span></div></li>
<li><div>Comité de inversiones: ningún capital nuevo con RONIC menor que el WACC; dividendos según la regla del ejercicio («{esc(e.get('dividendos') or 's/d')}»).<span class="resp">Directorio</span></div></li>
<li><div>Línea bancaria comprometida de respaldo frente a la concentración en Corteva, sin usarla para capital de trabajo.<span class="resp">Finanzas · Directorio</span></div></li></ol></div>""")
    # ---------- 5 · control y cierre
    CM = X["CM"]
    filas_c = []
    for m in sorted(CM)[-6:]:
        r_ = CM[m].get("resumen") or {}
        filas_c.append([mes_l(m), esc(CM[m]["estado"].replace("_", " ")), f"{r_.get('ok', '–')}/{r_.get('pasos', '–')}", f"{r_.get('controles_ok', '–')}/{r_.get('controles', '–')}", str(r_.get("alertas", "–"))])
    ee = []
    for k, n in (("ee_ej", "Ejercicio " + ej2(ejc)), ("ee_tri", "Trimestre a " + mes_c(D["tri_h"])), ("ee_mes", Mes_l(ref))):
        x = D.get(k)
        if x and x.get("er"):
            er = x["er"]
            ee.append([n, ars(er.get("Ventas netas de bienes y servicios")), ars(er.get("Ganancia bruta")), ars(er.get("Resultados financieros y por tenencia (incluido el RECPAM)")), ars(er.get("Resultado del ejercicio")), "balance firmado" if "firmado" in (x.get("base_texto") or "") else "Clarion reexpresado (FACPCE)"])
    mp = X["meta_ppal"]
    add(f"""<div class="col salto"><div class="pantalla">5 · Control y cierre · <code>#/m/metas</code> <code>#/cierre</code> <code>#/eecc</code> <code>#/proceso</code> <code>#/proceso-iibb</code></div>
<h2>Lo que se aprueba se mide: meta congelada, cierre mensual y estados RT 54</h2>
<p class="capitular">La meta principal congelada es «{esc(mp['nombre']) if mp else 's/d'}», con el EVA reexpresado a la medición oficial. Hay {len(X['metas'])} metas guardadas. Cada mes la app compara lo real contra esa vara, sin que nadie la pueda mover.</p>
<h3>Cierre mensual (#/cierre)</h3>
{tabla(['Mes', 'Estado', 'Pasos ok', 'Controles ok', 'Alertas'], filas_c)}
<p>Regla: {esc((D['cierre'] or {}).get('regla', ''))} El cierre se corre el día {(D['cierre'] or {}).get('dia_cierre', 21)} del mes siguiente. Último mes cerrado: {mes_l(X['cerrado_hasta']) if X['cerrado_hasta'] else 's/d'}.</p>
<h3>El proceso de cierre contable e impositivo (#/proceso)</h3>
<p>El cierre que se trabajó con el área contable corre dentro del Tablero: <b>Control y cierre › Cierre contable</b> muestra el esquema de pasos y tareas, las posiciones a pagar, las diferencias con «qué hacer», los controles cruzados, la consistencia contable (partida doble, ventas y compras por rubro, cuentas a pagar en dólares), los asientos propuestos para importar en Clarion y las bases con su drill-down. <b>Control y cierre › Impuestos</b> abre Ingresos Brutos y tasas (Convenio Multilateral), agentes de retención, IVA, Ganancias, Sellos, impuestos provinciales y las deducciones según ARCA. Cada control está en rojo sólo si no cuadra; en naranja si falta cargar el asiento; en azul si queda una tarea de otra área.</p>
<h3>Estados contables RT 54 (#/eecc), en millones de pesos de cierre</h3>
{tabla(['Período', 'Ventas netas', 'Ganancia bruta', 'Res. financieros y RECPAM', 'Resultado', 'Base'], ee) if ee else '<p>Los estados RT 54 no estuvieron disponibles al generar este manual (la app de cierre no respondió).</p>'}
<p class="nota">El ejercicio sale del balance firmado; el trimestre y el mes, de los movimientos de Clarion reexpresados con el índice FACPCE. {'El mes de ' + mes_l(ref) + ' está en cierre: su margen bruto no es definitivo hasta cargar el costo propio.' if X['provisorio'] else ''}</p>
<h3>Calendario de cierre contable e impositivo</h3>
{tabla(['Momento', 'Qué se hace', 'Responsable'], [['Días 1 a 5', 'Ventas, compras, tesorería y bancos conciliados; IVA débito y crédito contra el mayor', 'Contaduría (Antonella)'], ['Días 5 a 12', 'Costo propio en el kardex, provisiones, diferencia de cambio y granos', 'Contaduría · Equipo JPR'], ['Según vencimientos de ARCA', 'DDJJ de IVA, retenciones y percepciones, anticipos de ganancias', 'Contaduría (Antonella)'], ['Según Convenio Multilateral y padrones', 'Ingresos brutos (Buenos Aires, Santa Fe, Córdoba) y tasas municipales', 'Contaduría (Antonella)'], [f'Día {(D["cierre"] or {}).get("dia_cierre", 21)}', 'Corrida de la app de cierre: controles, asientos, balances y estados RT 54', 'Equipo JPR · Contaduría'], ['Día hábil siguiente', 'Recalcular Rentabilidad y el Pentágono; tablero del mes para la Dirección', 'Equipo JPR']])}</div>""")
    # ---------- gobierno y manual
    add(f"""<div class="col"><div class="pantalla">Gobierno · <code>#/organizacion</code> <code>#/manual</code></div>
<h2>Las fórmulas están escritas: el Manual de la Dirección</h2>
<p><b>#/organizacion</b> muestra el organigrama, el manual de funciones y el presupuesto por área: cada palanca tiene dueño. <b>#/manual</b> es el Manual de la Dirección en doce capítulos más la portada: variables macro, balance y monedas, remedición en pesos, cobertura, granos y canje, capital (IVA y bienes de uso), ROIC/WACC/Ke/ROE, RONIC/EVA/momentum, historia por ejercicio, riesgo y óptimo, otras variables y el tablero de fórmulas. Si alguien pregunta «¿de dónde sale este número?», la respuesta está ahí, con la fórmula y el drill hasta el comprobante.</p></div>""")
    # ---------- teoría
    add('<div class="col salto"><h2>El fundamento: lo que dicen los libros</h2><p class="capitular">El tablero no inventa conceptos. Cada vara tiene una fuente reconocida; acá va la idea, parafraseada, y dónde leerla (biblioteca JPR).</p>'
        + "".join(f'<div class="cita-t"><b>{esc(t)}.</b> {esc(txt)}<br><span class="nota">{ref_}</span></div>' for t, txt, ref_ in CITAS) + "</div>")
    # ---------- glosario
    glos = [("ROIC", "NOPAT de doce meses ÷ capital promedio de doce meses (deudores + inventario + bienes de uso + un mes de estructura)."),
            ("WACC (costo efectivo)", "Σ peso × costo de cada fuente: patrimonio a Ke, bancos a su tasa, proveedores con interés a la tasa implícita, proveedores sin costo a cero."),
            ("Spread", "ROIC − WACC. Positivo: crea valor; negativo: destruye."),
            ("EVA", "NOPAT − WACC × capital. En M USD por año."),
            ("EVA repetible", "El EVA sin rentas macro: lo que el negocio genera por sí mismo."),
            ("Rentas macro", "Licuación de la estructura en pesos, remedición de saldos en pesos, tenencia de stock e intereses en pesos. No dependen de la gestión."),
            ("NOPAT", "Resultado operativo después del impuesto operativo del 35 %."),
            ("Ciclo de conversión (CCEv)", "Días de cobro + (días de stock − días de proveedores) × costo ÷ ventas, en días de venta. Sector: 69."),
            ("RONIC", "Retorno del capital nuevo: ΔNOPAT ÷ Δcapital en 36 meses."),
            ("EVA momentum", "(EVA de 12 meses − EVA de hace 12 meses) ÷ ventas de hace 12 meses."),
            ("P(EVA < 0)", "Probabilidad de EVA negativo con la volatilidad medida del spread."),
            ("Altman Z″", "3,25 + 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4, versión para emergentes y no manufactureras."),
            ("Merton", "La empresa como opción: distancia y probabilidad de default según activos, deuda y volatilidad."),
            ("Techo de Donaldson", "Deuda bancaria que se puede servir con el flujo de una recesión si los bancos no renuevan."),
            ("APV y Ku", "Valor sin deuda descontado al costo de oportunidad del negocio (Ku) más escudo fiscal y subsidios, menos costos de dificultades."),
            ("Caja mínima", f"Reserva operativa de {mu(cj.get('caja_minima'))} definida por Tesorería."),
            ("RT 54 y RECPAM", "Norma contable argentina de reexpresión; el RECPAM es el resultado por exposición a la inflación.")]
    add('<div class="col"><h2>Glosario</h2><dl class="preg">' + "".join(f"<dt>{esc(t)}</dt><dd>{esc(d_)}</dd>" for t, d_ in glos) + "</dl></div>")
    # ---------- preguntas difíciles
    add('<div class="col salto"><h2>Preguntas difíciles, con su respuesta</h2><dl class="preg">' + "".join(f"<dt>{q}</dt><dd>{r}</dd>" for q, r in preguntas(D, X)) + "</dl></div>")
    # ---------- fuentes
    C = D["C"]
    add('<div class="col"><h2>Fuentes de cada cifra</h2>' + tabla(["Cifra", "Valor", "Período", "Fuente"], [[esc(k), v["texto"], esc(v["periodo"]), esc(v["fuente"])] for k, v in C.items()])
        + f'<p class="nota">Leído de {esc(D["base"])} el {hoy.strftime("%d/%m/%Y")}. ' + (("No respondieron: " + esc(", ".join(D["faltan"])) + ". ") if D["faltan"] else "")
        + 'Análisis puntual sin API: ' + esc(PUNTUALES["pareto_clientes"]) + '.</p>'
        + '<div class="pie">Responsables: Equipo JPR · Cliente. Montos en USD al dólar del Banco Nación salvo los estados RT 54, en pesos de cierre. Documento regenerable: cambia cuando cambian los números.</div></div>')
    return "\n".join(o)


def p12(ref):
    return f"12 meses a {mes_c(ref)}"


def preguntas(D, X):
    f, e, ejc, ref = D["f"], X["e"], D["ejc"], D["ref"]
    tch = X["don"].get("techo") or {}
    al26 = X["alt"].get(ejc, {})
    err = X["pron_err30"] or {}
    ku = next((l for l in X["pv"].get("lectura", []) if l.startswith("Dos tasas")), "")
    return [
        ("¿Cómo puede ser que el EBIT del ejercicio sea positivo y el EVA negativo?",
         f"Son cosas distintas. El EBIT de julio a {mes_l(ref)} ({mu(X['ytd'].get('EBIT'))}) es de gestión y no cobra el capital. El EVA de doce meses ({mu(f['eva'])}) incluye la remedición en pesos y descuenta el costo del capital promedio ({mu(f['wacc'] * f['K_p'])} por año)."),
        ("¿Por qué el WACC es tan bajo si el riesgo país es alto?",
         f"Porque mide lo que efectivamente cuesta cada fuente: {pc(e['w_prov'], 0)} del capital lo ponen proveedores, buena parte a tasa cero. Para valuar se usa otra tasa, el costo de oportunidad del negocio (Ku{' = ' + pc(X['ku'], 2) if X['ku'] else ''}), que suma riesgo país, tamaño e iliquidez. Una mide si el negocio paga lo que usa; la otra, cuánto vale."),
        ("¿No es todo culpa de la macro?",
         f"No. Sin las rentas macro, el EVA repetible de {ej2(ejc)} es {mu(e['eva_rep'])} y el de los doce meses a {mes_l(ref)}, {mu(f['eva_rep'])}. La macro explica por qué no se vio antes, no la pérdida."),
        ("¿Los números del último mes son definitivos?",
         f"{'No. ' + Mes_l(ref) + ' está en cierre; falta el costo propio y la diferencia de cambio. Las cifras de ese mes pueden moverse; las del ejercicio cerrado, no.' if X['provisorio'] else 'Sí: el mes está cerrado en la app de cierre.'}"),
        ("¿Qué pasa si Corteva acorta el plazo?",
         f"Corteva es {pc(X['corteva_pct'], 0)} de las compras. Los proveedores financian {pc(e['w_prov'], 0)} del capital; un corte de plazo se traduce en caja que hoy no existe. Por eso se pide una línea comprometida de respaldo y ninguna palanca depende de alargar ese plazo."),
        ("¿Por qué no tomamos deuda bancaria para el capital de trabajo?",
         f"Porque el techo de Donaldson, con la recesión más probable, es {mu(tch.get('mas_probable_sin_renovacion'), 1)}: la empresa no puede servir más deuda bancaria en una recesión. La deuda no arregla un ROIC menor que su costo."),
        ("¿Cerramos plazas?",
         "No de entrada. Se propone convertir Marcos Juárez, General Villegas y Teodelina a estructura liviana atendida desde la plaza vecina; cerrar sólo si se retiene el 80 % de los clientes. Es la palanca de factibilidad más baja: requiere decisión del Directorio y tiempo."),
        ("¿Granos gana o pierde?",
         f"En {ej2(X['granos'].get('ej', ejc))} dejó {mu(X['granos'].get('resultado'))} de resultado contra una estructura propia de {mu(X['granos'].get('estructura'))}. La palanca es la cuota de cosecha de los clientes de insumos, que usa la estructura que ya existe."),
        ("¿Qué tan confiable es la proyección de caja?",
         f"A 30 días el error medio es {mu(err.get('mae'))}, medido en {err.get('n', 's/d')} cortes hacia atrás. Alcanza para ver el faltante de {mu((X['caja'].get('base') or {}).get('faltante_max_vs_minimo'))}; no para el saldo de un día puntual."),
        ("¿El presupuesto base no es pesimista?",
         f"La estimación estadística, que no sabe nada del organigrama, da un EBIT de {mu(X['ppto_ej']['mod']['EBIT'])} para el EJ27 contra {mu(X['ppto_ej']['org']['EBIT'])} de la base: si algo, la base es optimista."),
        ("¿Por qué el Z″ dice zona gris o segura y Merton da una probabilidad alta?",
         f"Miden cosas distintas. El Z″ ({x_(al26.get('z'))}) es contable y premia el capital de trabajo; Merton ({pc(al26.get('merton_pd'))}) mira la volatilidad del valor de los activos contra toda la deuda, incluidos los proveedores."),
        ("¿Se pueden repartir dividendos?",
         f"La regla del ejercicio dice «{esc(e.get('dividendos') or 's/d')}». Repartir el 100 % del resultado baja el valor (escenario de la app). Primero desendeudar y liberar capital."),
        ("¿Cuánto vale la empresa hoy?",
         f"Con el Ku de mercado, el APV del status quo es {mu((X['apv'].get('status_quo') or {}).get('APV'), 1)} contra {mu((X['apv'].get('status_quo') or {}).get('deuda'), 1)} de proveedores y bancos. Con el plan, {mu((X['apv'].get('plan') or {}).get('APV'), 1)}. El valor sale del margen y de liberar capital, no de crecer."),
        ("¿Qué pasa si las palancas salen a medias?",
         f"Con todas a la mitad el EVA repetible queda en {mu((X['ev'].get('escenarios') or {}).get('todo_a_la_mitad', {}).get('eva'))} y la caja pasa {(X['caja'].get('optimo_mitad') or {}).get('dias_bajo_minimo', 's/d')} días debajo de la mínima. Por eso el seguimiento es mensual contra la meta congelada."),
    ]


# ------------------------------------------------------------------ SPEECH
CSS_SPEECH = """
body{font-size:24px;line-height:1.55}.col{max-width:58ch}
.bloque{margin:40px 0 0;padding-top:16px;border-top:1px solid var(--tinta)}
.bloque .min{font-family:var(--rotulo);font-size:15px;color:var(--gris);letter-spacing:.05em;text-transform:uppercase}
.mostrar{display:inline-block;font-family:var(--rotulo);font-size:18px;font-weight:600;color:var(--dato);border:1px solid var(--dato);padding:2px 10px;margin:8px 0}
.pausa{font-family:var(--rotulo);font-size:16px;color:var(--gris);letter-spacing:.1em}
.cifra{font-family:var(--rotulo);font-size:18px;color:var(--tinta-2);border-left:3px solid var(--especial);padding-left:12px;margin:12px 0}
.siq{font-size:19px;color:var(--tinta-2);border-top:1px solid var(--filete);padding-top:8px;margin-top:14px}
.siq b{font-family:var(--rotulo)}
@media print{body{font-size:17pt}.bloque{break-inside:auto}.mostrar,.cifra{break-inside:avoid}.salto{break-before:page}@page{size:A4;margin:16mm 16mm}}
"""


def bloques_speech(D, X):
    """Bloques del speech: (título, ruta, frases, cifra exacta, si preguntan). Los minutos se calculan con el largo del texto."""
    S, f, a, e, ejc, ref = D["S"], D["f"], D["a"], X["e"], D["ejc"], D["ref"]
    cz, c12, cj, ev = X["cz"], X["c12"], X["caja"], X["ev"]
    mac = cz.get("macro", {}).get("cifras", {})
    b = cj.get("base", {})
    op = cj.get("optimo", {})
    mi = cj.get("optimo_mitad", {})
    al26 = X["alt"].get(ejc, {})
    tch = X["don"].get("techo") or {}
    pe = X["ppto_ej"]
    mc = X["mc"]

    def fl(s):
        if not s:
            return "s/d"
        d = dt.date.fromisoformat(s)
        return f"{d.day} de {MESES_L[d.month - 1]} de {d.year}"

    capl = -sum(c["capital_fin_musd"] for c in ev.get("capital", []))
    mens = b.get("mensual", {})
    neg_m = [k for k, v in mens.items() if v["fin"] < 0]
    ren = cj.get("renovaciones", [])
    ren_tot = sum(r["usd_m"] for r in ren)
    ren_abr_jun = sum(r["usd_m"] for r in ren if "2027-04" <= r["vto"][:7] <= "2027-06")
    fpm = cj.get("flujo_palancas_mes", {})
    fp_desde = next((k for k, v in fpm.items() if v), None)
    fp_prom = (sum(v for v in fpm.values() if v) / max(1, sum(1 for v in fpm.values() if v))) if fpm else None
    ctz = e["rep_musd"]
    margenes = sum(v for k, v in ctz.items() if "Estructura" not in k and "Financiación" not in k)
    estructura = -ctz.get("Estructura (TC real de EJ26)", 0)
    pl = X["plazas"]
    neg = [p for p in pl if p["eva"] < 0]
    esc_ = ev.get("escenarios") or {}
    B = []
    B.append(("Apertura · la respuesta primero", "#/", [
        "Buenas tardes. Gracias por el tiempo. Voy a hacer lo que se hace en una buena reunión de Directorio: empezar por la conclusión y después demostrarla con los números de la propia empresa.",
        f"DESAB vende {mu(f['ventas'], 0)} por año. Es una distribuidora grande, con varias plazas, cuatro rubros de insumos, granos y combustibles. Y hoy {X['verbo']}: en los doce meses a {mes_l(ref)}, el retorno sobre el capital fue {pc(f['roic'])} y el capital cuesta {pc(f['wacc'], 2)}.",
        "[PAUSA]",
        "Les traigo tres mensajes.",
        "Uno: el negocio, sin la ayuda de la macro, no cubre el costo de su capital. Durante años la inflación y el tipo de cambio taparon esa realidad; hoy ya no la tapan.",
        "Dos: la causa no es el precio. Es el capital —cobramos tarde y tenemos mucho stock— y una estructura que el margen no alcanza a pagar.",
        f"Tres: hay un plan de ocho palancas, con dueño, mes y factibilidad, que lleva el EVA repetible a {mu(ev.get('eva_con_palancas'), 1)} por año y libera {mu(capl, 1)} de capital. Sin deuda nueva y sin subir precios de lista.",
        "Lo voy a contar en cuatro tiempos: lo que pasó, por qué pasó, lo que prevemos —con el presupuesto y con la caja día por día— y lo que prescribimos. Al final les voy a pedir siete decisiones."],
        f"EVA 12 meses a {mes_c(ref)}: {mu(f['eva'])} · spread {pp(f['spread'])} · EVA repetible {mu(f['eva_rep'])}",
        "«¿Por qué empezar por el EVA y no por el resultado?» Porque el resultado contable no cobra el capital que se usa: una empresa puede ganar plata y, al mismo tiempo, destruir valor."))
    B.append(("El pentágono: cinco luces", "#/pentagono", [
        f"Esta es la síntesis. El tablero resume la salud de la empresa en cinco luces, todas medidas con doce meses móviles, porque DESAB es muy estacional: un mes multiplicado por doce no dice nada. Hoy hay {len(X['activas'])} alertas encendidas de {len(X['al'])}.",
        f"La primera es el spread, la diferencia entre lo que rinde el capital y lo que cuesta: {pp(f['spread'])}. Dicho en castellano: cada dólar que usa la empresa rinde menos de lo que cuesta conseguirlo.",
        f"La segunda es el momentum: cuánto cambió el EVA en un año, sobre las ventas. Está en {pp(f['momentum'])}. El EVA {'empeoró' if not X['mejora'] else 'mejoró'} respecto de hace un año.",
        f"La tercera, el ciclo de conversión, está en {dias(f['ccev'], 0)} de venta: corto, pero no por mérito propio, sino porque los proveedores financian casi todo. La cuarta, el retorno del capital nuevo de los últimos tres años, es {pc(f['ronic3'], 0)}: lo que se invirtió no rindió.",
        f"Y la quinta: con la volatilidad que medimos, la probabilidad de que el EVA de los próximos doce meses sea negativo es {pc(f.get('p_eva_neg_mc') or f['p_eva_neg'], 0)}.",
        "[PAUSA]",
        "El resto de la presentación explica estas luces y cómo apagarlas."],
        f"Índice del pentágono {x_(f['ip'])} (neutral 0,25) · P(EVA &lt; 0) {pc(f.get('p_eva_neg_mc') or f['p_eva_neg'], 0)} · RONIC 3 años {pc(f['ronic3'], 0)}",
        "«¿Por qué doce meses móviles?» Porque la venta de un mes va de unos pocos millones a más de treinta; el año móvil saca la estacionalidad y se puede comparar cualquier mes con el mismo mes del año anterior."))
    B.append(("Lo que pasó · dieciséis años en una línea", "#/roic", [
        f"Miremos la historia completa. Esta línea es el ROIC de cada ejercicio; la gris, el costo del capital. De EJ13 a {ej2(ejc)}, el ROIC superó al costo del capital en {X['n_ok']} de {len(X['ej_hist'])} ejercicios. Parece una empresa que crea valor.",
        f"Pero la segunda línea es el ROIC repetible: el que queda cuando sacamos lo que puso la macro —la licuación de la estructura en pesos, los intereses ganados en pesos, la ganancia por tenencia de stock. Ese ROIC superó al costo del capital sólo en {X['n_rep_ok']} ejercicios.",
        f"En plata: el EVA informado de esos años suma {mu(mac.get('eva_acum'), 1)}; el repetible, {mu(mac.get('eva_rep_acum'), 1)}. {pc(mac.get('pct_macro'), 0)} de la ganancia operativa después de impuestos vino de la macro.",
        "[PAUSA]",
        "La macro tapó, durante años, un margen fino. No es una crítica a la gestión de esos años: era racional aprovechar la inflación. El problema es que esa renta se terminó, y lo que queda a la vista es el negocio."],
        f"EJ13–{ej2(ejc)}: EVA informado {mu(mac.get('eva_acum'), 1)} · repetible {mu(mac.get('eva_rep_acum'), 1)} · {pc(mac.get('pct_macro'), 0)} del NOPAT por la macro",
        "«¿Cómo separan lo repetible?» Cuenta por cuenta, desde el mayor: lo que viene de mover pesos y del tipo de cambio va a rentas; el margen a costo de reposición, los servicios y la estructura a dólar real van a repetible. Está en el Manual de la Dirección, capítulo 3."))
    B.append(("Lo que pasó · el último ejercicio y el que corre", "#/spread", [
        f"Ahora el último ejercicio cerrado. En {ej2(ejc)} vendimos {mu(e['ventas'], 1)}. Ganamos, después del impuesto operativo, {mu(e['nopat'])}: un ROIC de {pc(e['roic'], 2)}.",
        f"El capital promedio fue {mu(e['K'], 1)}: deudores, inventario, bienes de uso y un mes de estructura. Ese capital cuesta {pc(e['wacc'], 2)}, es decir {mu(e['cargo'])} por año.",
        f"La diferencia, {mu(e['eva'])}, es el EVA del ejercicio: valor que {signo_val(e['eva'], 'se creó', 'no se creó')}.",
        f"¿Y el ejercicio en curso? De julio a {mes_l(ref)} la venta es {mu(X['ytd'].get('Ventas'), 1)} y el EBIT de gestión, {mu(X['ytd'].get('EBIT'))}. "
        + (f"Pero cuidado con esa cifra: hasta {mes_l(X['real_hasta'])} el EBIT acumulado era {mu(X['ytd_hasta_rh'])}; el resto, {mu(X['post_rh']['real'])}, es de {', '.join(mes_l(m) for m in X['post_rh']['meses'])}, que todavía no tiene el costo propio cargado. Hasta que cierre, no lo cuento como logro." if X['provisorio'] and X['post_rh']['meses'] else "Es una buena noticia operativa."),
        f"A doce meses, además, la macro ya no suma: las rentas macro dan {mu(X['rentas12'], 1)} antes de impuestos{', casi todo por la remedición de saldos en pesos' if (c12.get('Remedición en pesos') or 0) < 0 else ''}. Por eso el ROIC total de los doce meses, {pc(f['roic'])}, queda debajo del repetible, {pc(f['roic_rep'])}."],
        f"{ej2(ejc)}: ROIC {pc(e['roic'], 2)} · WACC {pc(e['wacc'], 2)} · EVA {mu(e['eva'])} · repetible {mu(e['eva_rep'])} · EBIT jul–{mes_c(ref)} {mu(X['ytd'].get('EBIT'))}",
        f"«¿Por qué el WACC es tan bajo si el riesgo país es alto?» Porque es el costo efectivo de cada fuente: {pc(e['w_prov'], 0)} del capital lo ponen los proveedores, mucho a tasa cero. Para valuar la empresa usamos otra tasa, el costo de oportunidad del negocio."))
    B.append(("Por qué pasó · margen contra estructura y capital", "#/plan-eva", [
        "Vamos a las causas. Esta pantalla baja desde el ROIC negativo hasta la cuenta contable, la plaza y el cliente.",
        f"Primera causa, el margen. Los márgenes de insumos, granos y servicios suman {mu(margenes, 1)} por año; la estructura cuesta {mu(estructura, 1)}. Es decir: el margen apenas paga la estructura, y no deja nada para pagar el capital.",
        f"Segunda causa, la más grande: el capital. Tenemos {mu(e['deudores'], 1)} en deudores —{dias(e['dias']['cobro'], 0)} de venta— y {mu(e['inventario'], 1)} en inventario. Cada diez días de cobro son {mu(e['ventas'] / 365 * 10, 1)} de capital inmovilizado; al costo del capital, plata que se pierde todos los años.",
        "[PAUSA]",
        "No es un problema de precios. Es un problema de capital y de estructura. Y eso es una buena noticia, porque el capital y la estructura dependen de decisiones internas; el precio, del mercado."],
        f"Márgenes {mu(margenes, 1)} contra estructura {mu(estructura, 1)} · deudores {mu(e['deudores'], 1)} ({dias(e['dias']['cobro'], 0)}) · stock {dias(e['dias']['stock'], 0)}",
        "«¿Y si subimos precios?» Las elasticidades medidas son mayores que uno en valor absoluto en los rubros principales: subir la lista pierde volumen. El plan no sube precios de lista; cobra el plazo que se da."))
    B.append(("Por qué pasó · plazas, clientes, proveedores y granos", "#/plan-unidades", [
        f"Bajemos a la unidad. {len(neg)} de {len(pl)} plazas y negocios destruyen valor; las que más: {', '.join(p['entidad'] for p in neg[:3])}. Las que más crean: {', '.join(p['entidad'] for p in sorted(pl, key=lambda p: -p['eva'])[:3])}. La diferencia no es el margen: es cuánto capital usa cada plaza para vender lo mismo.",
        "En clientes pasa lo mismo. Los mejores clientes no son los de mayor margen: son los que pagan rápido y compran todos los meses. Un puñado de clientes explica casi todo el valor que se crea.",
        f"En proveedores está la fragilidad. El grupo Corteva es {pc(X['corteva_pct'], 0)} de las compras, y los proveedores, en conjunto, financian {pc(e['w_prov'], 0)} del capital. Funciona mientras Corteva lo permita; si acorta el plazo, la caja no tiene respaldo.",
        f"Y Granos: en {ej2(X['granos'].get('ej', ejc))} dejó {mu(X['granos'].get('resultado'))} de margen contra una estructura propia de {mu(X['granos'].get('estructura'))}. Necesita más toneladas, y las más baratas de conseguir son las de nuestros propios clientes de insumos."],
        f"Corteva {pc(X['corteva_pct'], 0)} de compras · proveedores {pc(e['w_prov'], 0)} del capital · Granos {mu(X['granos'].get('resultado'))} contra estructura {mu(X['granos'].get('estructura'))}",
        "«¿Cerramos plazas?» Primero convertir a estructura liviana atendida desde la plaza vecina; cerrar sólo si se retiene el 80 % de los clientes."))
    B.append(("Lo que prevemos · el presupuesto EJ27", "#/plan-presupuesto", [
        "Ahora, hacia adelante. Presupuestamos el EJ27 de tres maneras, para no depender de una sola mirada.",
        f"La base es el presupuesto por organigrama, partida por partida, con lo real hasta {mes_l(X['real_hasta']) if X['real_hasta'] else 's/d'}: ventas {mu(pe['org']['Ventas'], 1)}, EBIT {mu(pe['org']['EBIT'])} y resultado neto {mu(pe['org']['Resultado neto'])}. Apenas empata.",
        f"La estimación estadística no sabe nada del organigrama: usa, para cada línea, el método que mejor pronosticó en los últimos trece ejercicios. Da un EBIT de {mu(pe['mod']['EBIT'])}. Si algo, la base es optimista.",
        f"Y el óptimo es la base más las palancas, sin doble conteo: EBIT {mu(pe['opt']['EBIT'])} y resultado neto {mu(pe['opt']['Resultado neto'])}.",
        "[PAUSA]",
        "Lo importante: el presupuesto de resultados no muestra el problema completo. El EBIT puede ser positivo y, aun así, la caja no alcanzar. Por eso el paso siguiente es la caja, día por día."],
        f"EJ27 · EBIT base {mu(pe['org']['EBIT'])} · estadístico {mu(pe['mod']['EBIT'])} · óptimo {mu(pe['opt']['EBIT'])}",
        "«¿Contra qué se mide cada mes?» Contra la meta congelada en la app: lo que se aprueba hoy queda fijo y cada cierre muestra el desvío."))
    B.append(("Lo que prevemos · la caja día por día", "#/caja", [
        f"Lo más importante de hoy es la caja. Esta pantalla toma el flujo directo real —cobranzas, pagos a proveedores, cheques, sueldos, impuestos— hasta el {fl(cj.get('ultimo_real'))} y lo proyecta día por día, sin deuda nueva.",
        f"Con el presupuesto base, la caja toca {mu(b.get('minimo', {}).get('usd_m'))} el {fl(b.get('minimo', {}).get('fecha'))}.",
        f"Pasa {b.get('dias_bajo_minimo')} días del ejercicio debajo de la caja mínima de {mu(cj.get('caja_minima'))}, que es la reserva que Tesorería necesita para operar. En el peor día faltan {mu(b.get('faltante_max_vs_minimo'))}: ésa es la deuda pico que habría que conseguir si no hacemos nada.",
        "[PAUSA]",
        f"¿Qué tan confiable es? Probamos el pronóstico hacia atrás: a treinta días se equivoca, en promedio, en {mu((X['pron_err30'] or {}).get('mae'))}. El faltante es varias veces ese error; no es ruido."],
        f"Base: mínimo {mu(b.get('minimo', {}).get('usd_m'))} el {fl(b.get('minimo', {}).get('fecha'))} · {b.get('dias_bajo_minimo')} días bajo {mu(cj.get('caja_minima'))} · faltante {mu(b.get('faltante_max_vs_minimo'))}",
        "«¿Por qué la caja no coincide con el saldo de bancos de hoy?» Porque es la caja disponible para operar, sin los cheques en cartera ni las colocaciones comprometidas; el detalle está en el flujo directo de cada día."))
    B.append(("Lo que prevemos · por qué cae la caja", "#/plan-caja", [
        f"¿Por qué cae, si el EBIT es positivo? Por tres razones que se ven mes a mes en la caja multiescala.",
        f"Primera, la estacionalidad: la campaña se compra antes de cobrarse. {'Desde ' + mes_l(neg_m[0]) + ' el saldo de fin de mes es negativo' if neg_m else 'El saldo de fin de mes se acerca a cero'} porque se pagan las compras de la campaña mientras la cobranza llega con la cosecha.",
        f"Segunda, los vencimientos bancarios: {mu(ren_tot, 2)} vencen en el ejercicio, {mu(ren_abr_jun, 2)} entre abril y junio, justo en el pozo.",
        f"Tercera, el capital de trabajo: con {dias(e['dias']['cobro'], 0)} de cobro, cada dólar que se vende se cobra un trimestre y medio después.",
        "[PAUSA]",
        f"Con las palancas, la caja cambia de forma: desde {mes_l(fp_desde) if fp_desde else 's/d'} entran unos {mu(fp_prom, 1)} por mes por las palancas (cobro más rápido, menos stock y mejor resultado), y renovando los vencimientos sin deuda nueva el mínimo sube a {mu(op.get('minimo', {}).get('usd_m'))} y los días debajo de la mínima bajan de {b.get('dias_bajo_minimo')} a {op.get('dias_bajo_minimo')}. Con la mitad de las palancas, {mi.get('dias_bajo_minimo')} días."],
        f"Vencimientos EJ27 {mu(ren_tot, 2)} (abr–jun {mu(ren_abr_jun, 2)}) · palancas ≈ {mu(fp_prom, 1)}/mes desde {mes_c(fp_desde) if fp_desde else 's/d'} · óptimo: {op.get('dias_bajo_minimo')} días bajo la mínima",
        "«¿Por qué no alcanza con renovar los préstamos?» Renovar evita el pozo de abril a junio, pero no cambia el problema de fondo: sin cobrar antes y comprar mejor, la caja vuelve a caer en la campaña siguiente."))
    B.append(("Lo que prevemos · riesgo y solvencia", "#/merton", [
        f"Tres medidas de riesgo, de libro. El Monte Carlo sortea diez mil años posibles: en {pc(mc.get('p_eva_neg'), 0)} de los casos el EVA de los próximos doce meses es negativo; la mediana es {mu(mc.get('p50'))}.",
        f"El Z″ de Altman, la versión para mercados emergentes: {x_(al26.get('z'))}, equivalente a una calificación {al26.get('bre', 's/d')}. {'Contablemente, la empresa aguanta.' if al26.get('z', 0) >= _AL.SEGURA else 'Contablemente está en zona gris: ni segura ni en riesgo.' if al26.get('z', 0) >= _AL.CRITICA else 'Contablemente está en zona de riesgo.'}",
        f"Merton mira el valor de los activos contra toda la deuda, proveedores incluidos: {pc(al26.get('merton_pd'))} de probabilidad de default a un año. No es chica.",
        f"Y Donaldson, la pregunta práctica: en una recesión, con bancos que no renuevan, ¿cuánta deuda bancaria podemos servir? {mu(tch.get('mas_probable_sin_renovacion'), 1)}. {'Es negativo: no hay lugar para deuda nueva.' if (tch.get('mas_probable_sin_renovacion') or 0) < 0 else 'Hay un margen acotado.'}",
        "[PAUSA]",
        "Conclusión: el problema no se arregla con deuda. Se arregla liberando capital y haciendo que el margen pague la estructura."],
        f"Monte Carlo P(EVA &lt; 0) {pc(mc.get('p_eva_neg'), 0)} · Z″ {x_(al26.get('z'))} ({al26.get('bre', 's/d')}) · Merton PD {pc(al26.get('merton_pd'))} · techo Donaldson {mu(tch.get('mas_probable_sin_renovacion'), 1)}",
        "«¿Por qué Z″ y Merton no coinciden?» Miden cosas distintas: el Z″ es contable y premia el capital de trabajo; Merton mira la volatilidad de los activos contra toda la deuda."))
    B.append(("Lo que prescribimos · las palancas", "#/plan-eva", [
        "El plan. Ocho palancas. Cada una está llevada a la partida del presupuesto donde actúa, con el responsable del organigrama, el mes en que empieza y su factibilidad.",
        f"Dos son de capital: metas de stock por rubro al cuartil favorable, y un plan de cobro de {dias(e['dias']['cobro'], 0)} a 85 días a junio de 2027. Juntas liberan {mu(capl, 1)}. Son las de factibilidad más alta, porque dependen de nosotros.",
        "Las otras seis son de margen y estructura: atención por segmento con pedido mínimo, renegociar los productos que se venden debajo del margen mínimo, la cuota de cosecha de los clientes de insumos para Granos, un punto menos de tasa con Corteva, centralizar el back office de las sucursales y convertir tres plazas a estructura liviana.",
        f"El resultado: el EVA repetible pasa de {mu(ev.get('empresa', {}).get('eva_rep'))} a {mu(ev.get('eva_con_palancas'))} por año. En el EJ27, por los tiempos de implementación, las palancas aportan {mu(X['pr'].get('eva_palancas_ej27'))}; en régimen pleno, {mu(X['pr'].get('eva_palancas_anual_pleno'))} por año.",
        "[PAUSA]",
        "Tres reglas que cumple todo el plan: ninguna palanca sube precios de lista, ninguna toma deuda bancaria nueva y ninguna depende de alargar el plazo de Corteva."],
        f"EVA repetible {mu(ev.get('empresa', {}).get('eva_rep'))} → {mu(ev.get('eva_con_palancas'))} · capital liberado {mu(capl, 1)} · EVA de las palancas EJ27 {mu(X['pr'].get('eva_palancas_ej27'))}",
        f"«¿Y si sale a medias?» Con todas las palancas a la mitad, el EVA repetible queda en {mu(esc_.get('todo_a_la_mitad', {}).get('eva'))}: hace falta más de la mitad de ejecución para cruzar el cero. Por eso el seguimiento es mensual."))
    B.append(("Lo que prescribimos · cuánto vale hacerlo", "#/plan-valor", [
        f"¿Cuánto vale todo esto? Valuamos la empresa por APV, al costo de oportunidad del negocio. Seguir como estamos vale {mu((X['apv'].get('status_quo') or {}).get('APV'), 1)}, contra {mu((X['apv'].get('status_quo') or {}).get('deuda'), 1)} de deuda con proveedores y bancos.",
        f"Con el plan, el APV pasa a {mu((X['apv'].get('plan') or {}).get('APV'), 1)}. El valor no sale de crecer: sale de que el margen pague la estructura y de liberar capital.",
        "Y la solvencia mejora en el camino: el plan respeta el piso de caja, no supera el techo de deuda y mejora el Z″ cada ejercicio."],
        f"APV status quo {mu((X['apv'].get('status_quo') or {}).get('APV'), 1)} · con el plan {mu((X['apv'].get('plan') or {}).get('APV'), 1)} · deuda total {mu((X['apv'].get('status_quo') or {}).get('deuda'), 1)}",
        "«¿Conviene crecer?» Con el ROIC actual, crecer resta valor: cada dólar nuevo de capital rinde menos de lo que cuesta. Primero el margen y el capital; después el crecimiento."))
    B.append(("Control · cómo lo vamos a seguir", "#/cierre", [
        f"Lo que se aprueba se mide. El cierre mensual corre el día {(D['cierre'] or {}).get('dia_cierre', 21)} del mes siguiente con controles automáticos; el último mes cerrado es {mes_l(X['cerrado_hasta']) if X['cerrado_hasta'] else 's/d'}.",
        "Los estados contables RT 54 salen por mes, por trimestre y por ejercicio, cuadrados contra el balance firmado, y el cierre impositivo se coordina con Antonella en Contaduría.",
        "Cada mes, la Dirección ve lo real contra la meta congelada, palanca por palanca y responsable por responsable."],
        f"Último mes cerrado: {mes_l(X['cerrado_hasta']) if X['cerrado_hasta'] else 's/d'} · meta: {esc((X['meta_ppal'] or {}).get('nombre', 's/d'))}",
        "«¿Quién responde por cada palanca?» El responsable del organigrama que figura en cada partida; el Equipo JPR prepara el seguimiento y la alerta."))
    B.append(("Cierre · lo que les pedimos", "#/plan", [
        "Para terminar, siete decisiones.",
        "Uno: aprobar el presupuesto óptimo como meta del EJ27 y congelarlo.",
        f"Dos: la política de crédito por calificación del cliente y el plan de cobro a 85 días; el recargo por plazo se cobra a costo de capital.",
        "Tres: metas de stock por rubro y compras contra pedido.",
        "Cuatro: pedido mínimo y renegociación de los productos debajo del margen mínimo.",
        "Cinco: convertir Marcos Juárez, General Villegas y Teodelina a estructura liviana.",
        "Seis: un comité de inversiones que no apruebe capital nuevo con retorno menor que su costo.",
        "Siete: una línea bancaria comprometida de respaldo frente a la concentración en Corteva, que no se usa para capital de trabajo.",
        "[PAUSA]",
        "La empresa no necesita vender más. Necesita que cada dólar que usa rinda más de lo que cuesta. Muchas gracias; quedo a disposición para las preguntas."],
        esc(S["narrativa"]["decision"]),
        "«¿Por qué ahora?» Porque la caja base cae debajo de la mínima en el próximo otoño: las decisiones de cobro y stock tardan meses en verse en la caja."))
    return B


def minutos(frases) -> float:
    """Duración hablada: 120 palabras por minuto, 3 segundos por [PAUSA] y 36 segundos para cambiar de pantalla, señalar el gráfico y abrir un detalle."""
    import re
    pal = sum(len(re.sub(r"<[^>]+>", "", fr).split()) for fr in frases if fr != "[PAUSA]")
    return pal / 120 + 0.05 * sum(1 for fr in frases if fr == "[PAUSA]") + 0.6


MESES_L = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def speech(D, X) -> str:
    B = bloques_speech(D, X)
    tot = round(sum(minutos(b[2]) for b in B))
    hoy = X["hoy"]
    o = [f"""<div class="cabezal"><b>DESAB S.A. · Directorio</b><span>{hoy.strftime('%d/%m/%Y')}</span><span>Equipo JPR</span></div>
<header class="apertura col"><div class="seccion">Speech <i>· guion hablado de {tot} minutos</i></div>
<h1>Lo que pasó, por qué, lo que prevemos y lo que prescribimos</h1>
<p class="bajada">DESAB {X['verbo']}: EVA {mu(D['f']['eva'])} en los doce meses a {mes_l(D['ref'])}. El plan lo lleva a {mu(X['ev'].get('eva_con_palancas'), 1)} por año sin deuda nueva.</p>
<div class="firma">Marcas: [MOSTRAR #/ruta] = pantalla de la app · [PAUSA] = silencio de dos segundos · tiempos a 120 palabras por minuto más el cambio de pantalla · el recuadro verde es la cifra exacta</div></header>"""]
    acum = 0.0
    for i, (tit, ruta, frases, cifra, siq) in enumerate(B, 1):
        mins = minutos(frases)
        acum += mins
        o.append(f'<section class="bloque col"><div class="min">Bloque {i} · {_n(mins, 1)}′ · minuto {_n(acum - mins, 0)}–{_n(acum, 0)}</div><h2>{esc(tit)}</h2>'
                 f'<div class="mostrar">[MOSTRAR {esc(ruta)}]</div>'
                 + "".join('<p class="pausa">[PAUSA]</p>' if fr == "[PAUSA]" else f"<p>{fr}</p>" for fr in frases)
                 + f'<div class="cifra">{cifra}</div><div class="siq"><b>Si preguntan…</b> {siq}</div></section>')
    o.append('<div class="pie col">Responsables: Equipo JPR · Cliente. Cifras leídas de la plataforma al ' + hoy.strftime("%d/%m/%Y") + '; M USD al dólar BNA. Regenerable con los números del mes.</div>')
    return "\n".join(o), B


def speech_docx(D, X, B, ruta: pathlib.Path):
    try:
        from docx import Document
        from docx.shared import Pt, RGBColor
    except Exception as e:  # noqa: BLE001
        print("Sin python-docx:", e)
        return None
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Georgia"
    st.font.size = Pt(14)
    doc.add_heading("DESAB · Speech al Directorio", 0)
    doc.add_paragraph(f"Lo que pasó → por qué → lo que prevemos → lo que prescribimos. {round(sum(minutos(b[2]) for b in B))} minutos. Cifras a {mes_l(D["ref"])}; leídas de la plataforma el {X['hoy'].strftime('%d/%m/%Y')}.").italic = True
    acum = 0.0
    for i, (tit, ruta_, frases, cifra, siq) in enumerate(B, 1):
        mins = minutos(frases)
        acum += mins
        doc.add_heading(f"{i}. {tit} ({_n(mins, 1)}′, minuto {_n(acum - mins, 0)}–{_n(acum, 0)})", 1)
        p = doc.add_paragraph()
        r = p.add_run(f"[MOSTRAR {ruta_}]")
        r.bold = True
        r.font.color.rgb = RGBColor(0x1F, 0x4F, 0xA8)
        for fr in frases:
            if fr == "[PAUSA]":
                pr = doc.add_paragraph().add_run("[PAUSA]")
                pr.font.color.rgb = RGBColor(0x6B, 0x6B, 0x6B)
            else:
                doc.add_paragraph(_plano(fr))
        pc_ = doc.add_paragraph()
        rc = pc_.add_run("Cifra: " + _plano(cifra))
        rc.font.size = Pt(12)
        rc.font.color.rgb = RGBColor(0x1E, 0x7A, 0x4C)
        ps = doc.add_paragraph()
        rs = ps.add_run("Si preguntan… ")
        rs.bold = True
        ps.add_run(_plano(siq)).font.size = Pt(12)
    doc.save(ruta)
    return ruta


def _plano(s: str) -> str:
    import html as H
    import re
    return H.unescape(re.sub(r"<[^>]+>", "", s))


# ------------------------------------------------------------------ armado editorial
def _armar_mod():
    spec = importlib.util.spec_from_file_location("armar_ed", SKILL / "armar.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def pagina(titulo: str, cuerpo: str, css_extra: str, script: str, fuente: pathlib.Path, salida: pathlib.Path):
    src = (f'<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
           f'<title>{esc(titulo)}</title>\n<meta name="claude:viewport-fit-sides" content="cover">\n<!--ED:CABEZA-->\n<style>{css_extra}</style></head>'
           f'<body><main class="ed">{cuerpo}</main>\n<!--ED:GRAFICOS-->\n{script}</body></html>')
    fuente.write_text(src, encoding="utf-8")
    _armar_mod().armar(str(fuente), str(salida))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mes", help="mes de referencia AAAA-MM (por defecto, el último mes completo)")
    ap.add_argument("--base", default="http://127.0.0.1:8798", help="instancia de la plataforma sin login")
    ap.add_argument("--sin-pdf", action="store_true")
    ap.add_argument("--salida", help="carpeta de salida (por defecto entregables/exposicion_directorio)")
    a = ap.parse_args(argv)
    D = leer(a.base, a.mes)
    D["C"] = derivar(D)
    X = contexto(D)
    out = pathlib.Path(a.salida) if a.salida else SALIDA
    (out / "_fuente").mkdir(parents=True, exist_ok=True)
    G = graficos(D, X)
    man = out / "Manual_exposicion_Directorio.html"
    pagina("Manual de exposición", manual(D, X), CSS_EXTRA, script_graficos(G), out / "_fuente" / "manual_fuente.html", man)
    cuerpo_sp, B = speech(D, X)
    sp = out / "Speech_Directorio.html"
    pagina("Speech al Directorio", cuerpo_sp, CSS_EXTRA + CSS_SPEECH, "", out / "_fuente" / "speech_fuente.html", sp)
    print("DOCX:", speech_docx(D, X, B, out / "Speech_Directorio.docx"))
    (out / "cifras_exposicion.json").write_text(json.dumps({"mes": D["ref"], "base": D["base"], "leido": dt.datetime.now().isoformat(timespec="seconds"),
                                                            "faltan": D["faltan"], "cifras": D["C"], "puntuales": PUNTUALES}, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("HTML:", man, sp)
    if not a.sin_pdf:
        for p in (man, sp):
            print("PDF:", pdf(p))


if __name__ == "__main__":
    main()
