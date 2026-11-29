"""Consulta del grafo al estilo Logic-LM: pregunta → consulta formal → validador → grafo → respuesta con traza y verificador.

El modelo de lenguaje (si está) sólo traduce; el grafo calcula; el verificador rechaza toda cifra que no salió del cálculo.
Sin modelo, traduce un traductor determinístico por palabras clave. Dos dominios unidos: costo de capital y solvencia (Altman y Merton).

    from grafo_conocimiento import consulta
    consulta.preguntar("¿Cuánto da el Ku si el riesgo país sube a 1.070 pb?")
    consulta.preguntar("¿Qué probabilidad de default da Merton si la volatilidad es 35 %?")
"""
from __future__ import annotations

import re
from datetime import datetime

from .desab import datos_resto


def datos_solvencia():
    """Datos de los tres dominios (costo de capital, solvencia y valor)."""
    d, f, *_ = datos_resto()
    return d, f
from .motor import Grafo, control_magnitud

DOMS = ["costo_capital", "solvencia", "valor", "cfroi", "deuda", "manipulacion", "finanzas"]
CLAVES_MAN = ("beneish", "m-score", "m score", "mscore", "manipul", "dsri", "devengamiento", "devengado")
CLAVES_FIN = ("asquith", "ciclo de caja", "ciclo de conversión", "colateral", "garantía", "cobertura de intereses", "ebit/intereses", "sostenible según asquith", "roe × retención")
CLAVES_DEUDA = ("donaldson", "recesión", "recesion", "capacidad de deuda", "techo de deuda", "frederikslust", "discriminante", "bayes", "a posteriori", "prestar", "préstamo", "prestamo", "valor crítico", "caja mínima")
CLAVES_CFROI = ("cfroi", "madden", "holt", "fade", "% future", "porcentaje futuro", "crecimiento sostenible", "activos brutos", "flujo bruto")
CLAVES_VAL = ("eva", "roic", "ronic", "nopat", "beneficio económico", "beneficio economico", "valor terminal", "valor de continuidad", "reinversión", "reinversion",
              "koller", "mckinsey", "cuánto vale", "cuanto vale", "crear valor", "crea valor", "destruye valor", "capital invertido", "cargo por capital")
CLAVES_CC = ("costo de capital", "costo del capital", "wacc", "costo del equity", "costo de la deuda", "riesgo país", "riesgo pais",
             "embi", "beta", "lambda", "λ", "damodaran", "pereiro", "tasa de descuento", "prima de tamaño", "iliquidez", "dlom", "rating sintético", "r²", "r2")
CLAVES_SOLV = ("altman", "z″", "z''", "z-score", "zscore", "puntaje z", "merton", "quiebra", "default", "solvencia", "distancia al default", "probabilidad de",
               "calificación equivalente", "grado equivalente", "bre", "mortalidad", "kmv", "insolvencia")
NODOS_RESP = {"ku": "Ku (costo del capital desapalancado)", "ke": "Ke (costo del capital propio)", "wacc": "WACC de valuación (bancos)", "kd_sintetico": "Kd sintético",
              "beta_l": "βL", "ku_real": "Ku real en USD", "crp_damodaran": "prima de riesgo país de Damodaran",
              "z2": "Z″ de Altman", "z2_rep": "Z″ repetible", "bre": "grado equivalente de Altman", "pd1_altman": "PD a un año por el grado de Altman",
              "pd5_altman": "PD a cinco años por el grado de Altman", "dd_merton": "distancia al default de Merton", "pd_merton": "PD de Merton a un año",
              "spread_merton": "spread de crédito de Merton", "kd_merton": "Kd de Merton", "kd_altman": "Kd por el grado de Altman",
              "eva": "EVA (beneficio económico con el costo efectivo)", "eva_rep": "EVA repetible", "eva_ku": "EVA al Ku", "roic": "ROIC", "roic_rep": "ROIC repetible",
              "vt": "valor de continuidad (fórmula de los impulsores)", "vt_vp": "valor presente del valor de continuidad", "reinversion": "tasa de reinversión g/RONIC",
              "cfroi": "CFROI (TIR real sobre activos brutos)", "spread_cfroi": "diferencial CFROI − Ku real", "valor_creado": "valor creado en el año según Madden",
              "cfroi_futuro": "CFROI pronosticado con fade", "pct_future": "% Future", "g_sostenible": "crecimiento sostenible de los activos",
              "caja_recesion": "caja al final de la recesión (Donaldson)", "techo_deuda": "techo de deuda sin renovación", "servicio_recesion": "servicio de la deuda en la recesión",
              "y_vf": "puntaje discriminante de van Frederikslust", "pd_posterior": "probabilidad de fracaso a posteriori (Bayes)", "critico_vf": "valor crítico de la regla de préstamo",
              "m_score": "M-Score de Beneish", "prob_manipulacion": "probabilidad de manipulación de Beneish", "ciclo_caja": "ciclo de caja",
              "g_sost_aw": "crecimiento sostenible (ROE × retención)", "cobertura_aw": "cobertura de intereses (EBIT / intereses)", "colateral_aw": "colateral de liquidación",
              "cob_colateral_banco": "colateral sobre deuda bancaria", "cob_colateral_total": "colateral sobre pasivo total"}
ALIAS_DATO = {"embi": "embi", "riesgo país": "embi", "riesgo pais": "embi", "rf": "rf", "tasa libre": "rf", "erp": "erp", "prima de mercado": "erp",
              "r2": "r2", "r²": "r2", "beta país": "beta_pais", "beta pais": "beta_pais", "beta desapalancada": "beta_u", "βu": "beta_u",
              "tamaño": "tam", "iliquidez": "ili", "lambda": "lam", "λ": "lam", "d/e": "de", "deuda/capital": "de", "kd": "kd", "spread": "spread_pais",
              "volatilidad": "sigma", "σ": "sigma", "sigma": "sigma", "nopat": "nopat", "capital invertido": "ic", "ronic": "ronic_term",
              "crecimiento": "g_term", "costo efectivo": "wacc_efectivo", "wacc efectivo": "wacc_efectivo",
              "flujo bruto": "flujo_bruto", "caja inicial": "caja_0", "deuda bancaria": "deuda_banc", "caja mínima": "caja_min", "activos brutos": "activos_brutos", "vida": "vida", "fade": "fade_holt", "ebit": "ebit", "activo": "ta", "pasivo": "pasivo", "patrimonio": "pn", "bienes de uso": "bu"}
EN_PUNTOS = ("rf", "erp", "tam", "ili", "kd", "embi", "spread_pais", "sigma", "g_term", "ronic_term", "wacc_efectivo", "fade_holt")


def es_de_costo_capital(preg: str) -> bool:
    """¿Lo puede contestar el grafo? (costo de capital o solvencia)."""
    t = f" {preg.lower()} "
    return any(k in t for k in CLAVES_CC + CLAVES_SOLV + CLAVES_VAL + CLAVES_CFROI + CLAVES_DEUDA + CLAVES_MAN + CLAVES_FIN) or bool(re.search(r"\bk[eud]\b|\bz\b|\bpd\b|\bdd\b", t))


def _num(s):
    return float(s.replace(".", "").replace(",", ".")) if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", s) else float(s.replace(",", "."))


def traducir_determinista(preg: str) -> dict:
    t = preg.lower()
    solv = any(k in t for k in CLAVES_SOLV) or bool(re.search(r"\bz\b|\bpd\b|\bdd\b", t))
    mn = any(k in t for k in CLAVES_MAN)
    fn = not mn and any(k in t for k in CLAVES_FIN)
    de = not mn and not fn and any(k in t for k in CLAVES_DEUDA)
    if mn or fn:
        solv = False
    solv = solv and not de
    cf = not solv and not de and any(k in t for k in CLAVES_CFROI)
    val = not solv and not cf and any(k in t for k in CLAVES_VAL)
    nodo = "ku"
    if mn:
        nodo = "prob_manipulacion" if re.search(r"probabilidad", t) else "m_score"
    elif fn:
        if "ciclo" in t:
            nodo = "ciclo_caja"
        elif re.search(r"colateral|garant", t):
            nodo = "cob_colateral_total" if re.search(r"pasivo|total", t) else "cob_colateral_banco"
        elif "cobertura" in t:
            nodo = "cobertura_aw"
        else:
            nodo = "g_sost_aw"
    elif de:
        if re.search(r"techo|capacidad", t):
            nodo = "techo_deuda"
        elif re.search(r"posteriori|bayes|probabilidad", t):
            nodo = "pd_posterior"
        elif re.search(r"discriminante|puntaje", t):
            nodo = "y_vf"
        elif re.search(r"prestar|préstamo|prestamo|crítico|critico", t):
            nodo = "critico_vf"
        else:
            nodo = "caja_recesion"
    elif cf:
        if re.search(r"% future|porcentaje futuro", t):
            nodo = "pct_future"
        elif "sostenible" in t:
            nodo = "g_sostenible"
        elif re.search(r"fade|dentro de|en \d+ años|futuro|pronostic", t):
            nodo = "cfroi_futuro"
        elif re.search(r"valor cre|cre[oó] valor|crea valor|destru", t):
            nodo = "valor_creado"
        else:
            nodo = "cfroi"
    elif val:
        if re.search(r"valor (terminal|de continuidad)|cuánto vale|cuanto vale", t):
            nodo = "vt_vp" if re.search(r"presente|hoy|vp", t) else "vt"
        elif re.search(r"reinver", t):
            nodo = "reinversion"
        elif re.search(r"roic", t) and not re.search(r"eva|beneficio", t):
            nodo = "roic_rep" if "repetible" in t else "roic"
        else:
            nodo = "eva_ku" if re.search(r"al ku|con el ku", t) else ("eva_rep" if "repetible" in t else "eva")
    elif solv:
        if re.search(r"merton|distancia", t):
            nodo = "kd_merton" if re.search(r"\bkd\b|costo de la deuda|spread", t) else ("dd_merton" if "distancia" in t else "pd_merton")
        elif re.search(r"grado|calificaci|bre\b|rating", t):
            nodo = "bre"
        elif re.search(r"probabilidad|default|quiebra|\bpd\b|mortalidad", t):
            nodo = "pd5_altman" if re.search(r"cinco|5 años", t) else ("pd_merton" if "merton" in t else "pd1_altman")
        elif "repetible" in t:
            nodo = "z2_rep"
        else:
            nodo = "z2"
    elif re.search(r"\bwacc\b|costo promedio", t):
        nodo = "wacc"
    elif re.search(r"\bke\b|costo del (capital propio|equity|accionista)", t):
        nodo = "ke"
    elif re.search(r"\bkd\b|costo de la deuda|rating", t):
        nodo = "kd_sintetico"
    elif re.search(r"beta apalancada|\bβl\b", t):
        nodo = "beta_l"
    fijar = {}
    for alias, dato in ALIAS_DATO.items():
        m = re.search(re.escape(alias) + r"[^0-9\-]{0,40}?(-?\d[\d.,]*)\s*(pb|bp|puntos básicos|%|pp|m\b|millones)?", t)
        if not m or dato in fijar:
            continue
        x, u = _num(m.group(1)), (m.group(2) or "")
        if u in ("pb", "bp", "puntos básicos") or (dato in ("embi", "spread_pais") and x > 30):
            x = x / 10000
        elif u in ("%", "pp") or (dato in EN_PUNTOS and x >= 1):
            x = x / 100
        elif dato == "r2" and x > 1:
            x = x / 100
        fijar[dato] = x
    m = re.search(r"(\d+)\s*años", t)
    if m and cf:
        fijar["n_fade"] = float(m.group(1))
    if re.search(r"ebit repetible|con el repetible|sin rentas", t):
        fijar["ebit"] = None      # se completa con el EBIT repetible en ejecutar()
    if re.search(r"sin primas|sin (la )?prima", t):
        fijar |= {"tam": 0.0, "ili": 0.0}
    variante = None if ("damodaran" in t and "pereiro" in t) else ("riesgo_pais.damodaran" if "damodaran" in t else ("riesgo_pais.pereiro" if "pereiro" in t else None))
    comparar = (bool(re.search(r"compar|diferencia|cuánto cambia|cuanto cambia|versus|contra", t)) or ("damodaran" in t and "pereiro" in t)) and not solv
    if comparar or solv:
        variante = None     # se compara contra la regla JPR: la principal es la elegida, la otra va al lado
    if val or cf or de or mn or fn:
        comparar, variante = False, None
    if de and re.search(r"m[aá]xima adversa|peor", t):
        variante = None
        fijar["ncf_mpa"] = None   # se completa con la recesión máxima adversa en ejecutar()
    return {"tipo": "manipulacion" if mn else ("finanzas" if fn else ("solvencia" if solv else ("deuda" if de else ("cfroi" if cf else ("valor" if val else "costo_capital"))))), "nodo": nodo, "fijar": fijar, "variante": variante, "comparar": comparar}


def validar(q: dict, g: Grafo) -> list[str]:
    err = []
    if q.get("tipo") not in DOMS:
        err.append(f"tipo debe ser uno de {DOMS}.")
    if q.get("nodo") not in g.unidad:
        err.append(f"nodo desconocido «{q.get('nodo')}».")
    for k, x in (q.get("fijar") or {}).items():
        if k not in g.spec["nodos_dato"]:
            err.append(f"«{k}» no es un dato del grafo.")
            continue
        m = control_magnitud(k, x, g.unidad[k]) if x is not None else None
        if m:
            err.append(m)
        if k == "sigma" and x is not None and not (0.01 <= x <= 1.5):
            err.append(f"σ = {x}: fuera del rango razonable de volatilidad de activos (1 % a 150 %).")
    if q.get("variante") not in (None, "riesgo_pais.pereiro", "riesgo_pais.damodaran"):
        err.append("variante debe ser riesgo_pais.pereiro o riesgo_pais.damodaran.")
    return err


def fmt(x, u):
    if isinstance(x, str):
        return x
    if u in ("tasa", "prop"):
        return f"{x*100:.2f} %".replace(".", ",")
    if u == "monto":
        return f"{x:.2f} M USD".replace(".", ",")
    if u == "dias":
        return f"{x:.1f} días".replace(".", ",")
    if u == "flujo":
        return f"{x:.2f} M USD por año".replace(".", ",")
    return f"{x:.2f}".replace(".", ",")


def _nodos_traza(g: Grafo, n: str) -> set:
    """Nodos de los que depende n, siguiendo en cada regla de elección sólo la variante elegida (para que no aparezcan avisos de la otra)."""
    out, pila = set(), [n]
    while pila:
        x = pila.pop()
        if x in out:
            continue
        out.add(x)
        a = g.apl.get(x)
        if not a:
            continue
        pila += [a["opciones"][g.eleccion[a["eleccion"]]]] if "eleccion" in a else list(a["enlaces"].values())
    return out

def ejecutar(q: dict) -> dict:
    datos, fuentes, *_ = datos_solvencia()
    g = Grafo(dominios=DOMS); g.cargar(datos, fuentes); g.calcular()
    base = dict(g.valor)
    fij = {k: (datos["ebit_rep"] if (k == "ebit" and x is None) else (datos["ncf_mal"] if (k == "ncf_mpa" and x is None) else x)) for k, x in (q.get("fijar") or {}).items()}
    cambios = {k: g.fijar(k, x) for k, x in fij.items()}
    if q.get("variante"):
        g.elegir("JPR.riesgo_pais", q["variante"])
    n = q["nodo"]
    ex = g.extra.get(n) or {}
    out = {"consulta": {**q, "fijar": fij}, "nodo": n, "unidad": g.unidad[n], "valor": g.valor[n], "valor_base": base[n], "variante": g.eleccion["JPR.riesgo_pais"],
           "recalculados": sorted({r for c in cambios.values() for r in c["recalculados"]}), "traza": g.traza(n),
           "cambios": {k: {"antes": base.get(k), "despues": g.valor.get(k), "unidad": g.unidad.get(k)} for c in cambios.values() for k in c["cambios"]
                       if isinstance(base.get(k), (int, float)) and isinstance(g.valor.get(k), (int, float))},
           "restricciones_violadas": [r for r in g.restricciones() if r["viola"] and (r["tipo"] == "error" or set(r["valores"]) <= _nodos_traza(g, n))],
           "extra": ex if ex.get("rating") or ex.get("rating_damodaran") else None}
    out["sin_efecto"] = [k for k in fij if base.get(k) != g.valor.get(k)] if fij and g.valor[n] == base[n] else None  # el dato cambió y el resultado no
    if n == "critico_vf":
        out["decision"] = {"lr": g.valor["lr_vf"], "critico": g.valor["critico_vf"], "posterior": g.valor["pd_posterior"]}
    if n == "bre":
        out["pd"] = {"pd1": g.valor["pd1_altman"], "pd5": g.valor["pd5_altman"], "z2": g.valor["z2"]}
    if q.get("comparar") and q.get("tipo") == "costo_capital":  # la variante Pereiro/Damodaran es del costo de capital
        alt = "riesgo_pais.damodaran" if g.eleccion["JPR.riesgo_pais"] == "riesgo_pais.pereiro" else "riesgo_pais.pereiro"
        g.elegir("JPR.riesgo_pais", alt)
        out["comparacion"] = {"variante": alt, "valor": g.valor[n]}
    return out


def numeros_permitidos(res: dict) -> set:
    u = res["unidad"]
    vals = [res["valor"], res["valor_base"]] + ([res["comparacion"]["valor"]] if res.get("comparacion") else [])
    vals += [x for x in (res["consulta"].get("fijar") or {}).values()]
    if res.get("pd"):
        vals += list(res["pd"].values())
    if res.get("decision"):
        vals += list(res["decision"].values())
    if res.get("comparacion"):
        vals.append(res["comparacion"]["valor"] - res["valor"])
    if not isinstance(res["valor"], str):
        vals.append(res["valor"] - res["valor_base"])
    s = set()
    for v in vals:
        if not isinstance(v, (int, float)):
            continue
        for d in (2, 1, 0):
            s.add(f"{abs(v)*100:.{d}f}".replace(".", ","))
            s.add(f"{abs(v):.{d}f}".replace(".", ","))
            s.add(f"{abs(v)*10000:.0f}")
    return s


def verificar(texto: str, res: dict) -> dict:
    texto = texto.split(" Avisos: ")[0]          # los nombres de las restricciones son texto fijo, no cifras del cálculo
    sin_grados = re.sub(r"\b[ABCD]{1,3}[+\-]?(/[A-D]{1,3}[+\-]?)?\b", " ", texto)      # los grados (BB−, B+) no son cifras
    nums = re.findall(r"\d+(?:[.,]\d+)?", sin_grados.replace("Z″", "Z"))
    perm = numeros_permitidos(res) | {"1", "2", "0", "5"}
    fuera = [x for x in nums if x.replace(".", ",") not in perm]
    return {"ok": not fuera, "cifras_fuera_del_calculo": fuera, "cifras": [{"cifra": x, "ok": x.replace(".", ",") in perm} for x in nums]}


def redactar(preg: str, res: dict) -> str:
    n, u, var = res["nodo"], res["unidad"], "Pereiro (regla JPR)" if res["variante"] == "riesgo_pais.pereiro" else "Damodaran (λ·CRP)"
    t = f"{NODOS_RESP.get(n, n)}" + (f" por la ruta de {var}" if n in ("ku", "ke", "wacc", "ku_real") else "") + f": {fmt(res['valor'], u)}"
    if res["consulta"].get("fijar") and res["valor"] != res["valor_base"]:
        if isinstance(res["valor"], str):
            t += f" (sin el cambio era {res['valor_base']})"
        else:
            dif = res["valor"] - res["valor_base"]
            d = f"{dif*100:+.2f} pp" if u in ("tasa", "prop") else f"{dif:+.2f}" + (" M USD" if u in ("monto", "flujo") else "")
            t += f" (sin el cambio daba {fmt(res['valor_base'], u)}; diferencia {d.replace('.', ',')})"
    t += "."
    if res.get("pd"):
        t += f" Con Z″ {fmt(res['pd']['z2'], 'puntaje')}, la mortalidad del grado da {fmt(res['pd']['pd1'], 'prop')} a un año y {fmt(res['pd']['pd5'], 'prop')} a cinco."
    if res.get("decision"):
        dd = res["decision"]
        t += (f" La razón de verosimilitud es {fmt(dd['lr'], 'veces')}, {'menor' if dd['lr'] < dd['critico'] else 'mayor'} que el valor crítico:"
              f" {'conviene prestar' if dd['lr'] < dd['critico'] else 'conviene no prestar'} (probabilidad de fracaso a posteriori {fmt(dd['posterior'], 'prop')}).")
    if res.get("comparacion"):
        c = res["comparacion"]
        otra = "Damodaran" if c["variante"] == "riesgo_pais.damodaran" else "Pereiro"
        t += f" Por la ruta de {otra} da {fmt(c['valor'], u)} ({(c['valor']-res['valor'])*100:+.2f} pp)".replace(".", ",") + "."
    if res.get("extra") and n in ("kd_sintetico", "kd_altman"):
        t += f" Rating {res['extra'].get('rating') or res['extra'].get('rating_damodaran')}."
    if res.get("sin_efecto"):
        t += f" Ojo: {', '.join(res['sin_efecto'])} no entra en este cálculo por la ruta elegida, así que no lo mueve."
    if res["restricciones_violadas"]:
        t += " Avisos: " + "; ".join(r["nombre"] for r in res["restricciones_violadas"]) + "."
    return t


def formular(preg: str, usar_llm=False) -> dict:
    """Traductor: modelo chico del abono si se pide y está; si no, determinístico. El validador decide."""
    g = Grafo(dominios=DOMS)
    q, traductor = None, "traductor determinístico (palabras clave)"
    if usar_llm:
        try:
            from pentagono.logic_lm import _claude, _json_de
            datos, fuentes, *_ = datos_solvencia()
            g.cargar(datos, fuentes); g.calcular()
            nodos = "; ".join(f"{k} ({d.get('concepto', k).replace('_', ' ')}, {d.get('unidad')}, hoy {g.valor.get(k):.4g})" if isinstance(g.valor.get(k), (int, float))
                              else f"{k} ({d.get('concepto', k).replace('_', ' ')})" for k, d in sorted(g.spec["nodos_dato"].items()))
            crudo = _claude(f"Pregunta: «{preg}»", "Traducí la pregunta a JSON sin texto alrededor: "
                            '{"tipo":"costo_capital|solvencia|valor|cfroi|deuda|manipulacion|finanzas","nodo":"ku|ke|wacc|kd_sintetico|beta_l|ku_real|z2|z2_rep|bre|pd1_altman|pd5_altman|dd_merton|pd_merton|spread_merton|kd_merton|kd_altman|eva|eva_rep|eva_ku|roic|roic_rep|vt|vt_vp|reinversion|cfroi|spread_cfroi|valor_creado|cfroi_futuro|pct_future|g_sostenible|caja_recesion|techo_deuda|y_vf|pd_posterior|critico_vf|m_score|prob_manipulacion|ciclo_caja|g_sost_aw|cobertura_aw|cob_colateral_banco|cob_colateral_total",'
                            '"fijar":{dato: valor en tanto por uno},"variante":null|"riesgo_pais.pereiro"|"riesgo_pais.damodaran","comparar":true|false}. Datos válidos: '
                            + nodos + ". El riesgo país (EMBI, «spread de los bonos argentinos») es embi; spread_pais es sólo el spread soberano que usa Damodaran. "
                            "Si la pregunta dice «sube N pb» o «N puntos más», fijá el valor de hoy más N/10000; si da el nivel, ese nivel. "
                            "1.070 pb = 0.107; 3 % = 0.03; σ 35 % = 0.35; montos en M USD. comparar=true sólo si pide comparar Pereiro con Damodaran.")
            q = _json_de(crudo) if crudo else None
            traductor = "modelo de lenguaje (abono, modelo chico)" if q else traductor
        except Exception:  # noqa: BLE001
            q = None
    if q and validar(q, g):  # si lo que tradujo el modelo no pasa el validador, se cae al traductor determinístico
        q, traductor = None, "traductor determinístico (el modelo tradujo algo que no pasó el validador)"
    q = q or traducir_determinista(preg)
    return {"consulta": q, "errores": validar(q, g), "traductor": traductor}


def preguntar(preg: str, usar_llm=False) -> dict:
    t0 = datetime.now()
    f = formular(preg, usar_llm)
    if f["errores"]:
        return {"pregunta": preg, "formulacion": f, "error": "La consulta no pasó el validador: " + " ".join(f["errores"])}
    res = ejecutar(f["consulta"])
    texto = redactar(preg, res)
    ver = verificar(texto, res)
    return {"pregunta": preg, "formulacion": f, "resultado": res, "respuesta": texto if ver["ok"] else None, "verificador": ver,
            "segundos": (datetime.now() - t0).total_seconds(), "motor": f"grafo_conocimiento ({ {'solvencia': 'solvencia', 'valor': 'valor y EVA', 'cfroi': 'CFROI', 'deuda': 'capacidad de deuda', 'manipulacion': 'calidad contable', 'finanzas': 'finanzas operativas'}.get(f['consulta']['tipo'], 'costo de capital') })"}


if __name__ == "__main__":
    import sys
    for q in sys.argv[1:] or ["¿Cuánto es el Ku de DESAB?", "¿Y si el riesgo país sube a 1.070 pb?", "Compará el Ke por Pereiro y por Damodaran",
                              "¿Qué Z″ de Altman tiene DESAB?", "¿Qué grado equivalente da Altman con el EBIT repetible?",
                              "¿Qué probabilidad de default da Merton si la volatilidad es 35 %?", "¿Qué Kd implica Merton?", "¿Cuál es la distancia al default de Merton?"]:
        r = preguntar(q)
        print("·", q, "→", r.get("respuesta") or r.get("error"), "| verificador:", r.get("verificador", {}).get("ok"), r.get("verificador", {}).get("cifras_fuera_del_calculo") or "")
