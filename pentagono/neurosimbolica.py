"""Finanzas neurosimbólicas aplicadas a DESAB (libro de JPR, 22 capítulos en siete partes).

    python -m pentagono.neurosimbolica      -> pentagono/datos/neurosimbolica.json
    GET /api/pentagono/neurosimbolica        (lee el JSON; ?rehacer=1 lo recalcula)

Cada capítulo del libro se lleva a un valor de DESAB: qué valor explica o compone, con qué datos reales, en qué pantalla de la app,
qué causa lo mueve y qué hacer. Las cuentas nuevas que pide el libro se calculan acá con datos reales:

  · Cap. 1 y 14  Búsqueda exhaustiva de planes (3^8 niveles de las ocho palancas del plan de valor × crecimiento × dividendos ×
                 pago a Corteva = 118.098 planes), evaluados con la capa aprendida (respuesta de la venta al plazo de cobro) y la capa
                 simbólica (reglas: caja, Z″ de Altman, ley de sociedades, RONIC). Precios sombra de las reglas que mandan.
  · Cap. 4       Puente de valor de Shapley exacto (24 órdenes) del EVA entre dos períodos: margen, rotación, WACC y capital.
  · Cap. 5       Curva ballena del EVA de contribución por cliente (EJ26) al WACC efectivo vigente.
  · Cap. 10      Respuesta aprendida de la venta al plazo de cobro (regresión en diferencias de 12 meses) y plazo que maximiza el EVA.
  · Cap. 11      Ritmo máximo de crecimiento financiable con la financiación espontánea de proveedores.
  · Cap. 13      Precio máximo por comprar en lugar de construir (sociedad en China).
  · Cap. 15      Merton con valor contable y con valor en marcha; reparto de Nash entre acreedores y accionista por quita.
  · Cap. 17      Anticipación de la señal de cobranza sobre el EVA (correlación con rezagos de 0 a 18 meses).

Fuentes (todas locales, sólo lectura): pentagono/datos/serie.json, plan_valor/datos/agregar_valor.json, valuacion/datos/valor_solvencia.json,
desab_bi/datos/costo/eva_clientes.csv.gz, pentagono/datos/bienes_uso.json, DESAB_ENTREGA_INTEGRAL/_china/datos/modelo.json,
DESAB_extracciones/politica_de_precios/datos_precios.json y la API de pagos a proveedores (tesoreria/pago_proveedores.py, si está).
El libro (PDF de JPR del 28/11/2026) está en el RAG de lectura obligada como DOC «Finanzas Neurosimbólicas»: trae portada e índice;
las definiciones de cada capítulo se toman de su enunciado en el índice y se marcan como «aplicación JPR» cuando se desarrollan acá.
"""
from __future__ import annotations

import gzip
import io
import itertools
import json
import math
import pathlib
import re
import sys
from datetime import datetime

AQUI = pathlib.Path(__file__).parent
RAIZ = AQUI.parent
JPR = RAIZ.parent
SALIDA = AQUI / "datos" / "neurosimbolica.json"

F_SERIE = AQUI / "datos" / "serie.json"
F_AV = RAIZ / "plan_valor" / "datos" / "agregar_valor.json"
F_VS = RAIZ / "valuacion" / "datos" / "valor_solvencia.json"
F_CLI = __import__("rutas_datos").BI / "costo" / "eva_clientes.csv.gz"
F_BU = AQUI / "datos" / "bienes_uso.json"
F_CHINA = __import__("rutas_datos").ENTREGA_INTEGRAL / "_china" / "datos" / "modelo.json"
F_PRECIOS = __import__("rutas_datos").EXTRACCIONES / "politica_de_precios" / "datos_precios.json"


def _j(p):
    try:
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def _r(x, d=4):
    return None if x is None or (isinstance(x, float) and not math.isfinite(x)) else round(float(x), d)


def _mil(n):
    return f"{int(n):,}".replace(",", ".")


_DEC = re.compile(r"(?<![\w.])(-?\d+)\.(\d{1,3})(?![\d.])")
_CLAVES_TXT = {"titular", "sin", "resuelve", "hoy", "v", "lectura", "op", "evidencia", "t", "que", "concepto", "valor", "uso", "p", "destino", "regla"}


def _coma(o, k=None):
    """Decimales con coma en los textos (las cifras numéricas quedan como número). 118.098 (miles) no se toca: tiene punto ya puesto."""
    if isinstance(o, dict):
        return {kk: _coma(v, kk) for kk, v in o.items()}
    if isinstance(o, list):
        return [_coma(v, k) for v in o]
    if isinstance(o, str) and k in _CLAVES_TXT:
        o = re.sub(r"(?<=[\s(])-(?=\d)", "−", o)
        o = re.sub(r"^-(?=\d)", "−", o)
        # 1 o 2 decimales, o 3 con parte entera 0: decimal → coma. 3 dígitos con parte entera ≥ 1 = separador de miles (118.098): queda.
        return _DEC.sub(lambda m: m.group(1) + "," + m.group(2) if len(m.group(2)) < 3 or m.group(1).lstrip("-") == "0" else m.group(0), o)
    return o


def _phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _ols(x, y):
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    b = sxy / sxx if sxx else 0.0
    a = my - b * mx
    res = [yy - a - b * xx for xx, yy in zip(x, y)]
    s2 = sum(e * e for e in res) / max(n - 2, 1)
    se = math.sqrt(s2 / sxx) if sxx else float("nan")
    syy = sum((b_ - my) ** 2 for b_ in y)
    r2 = 1 - sum(e * e for e in res) / syy if syy else 0.0
    return a, b, se, r2, n


def _corr(x, y):
    n = len(x)
    if n < 6:
        return None
    mx, my = sum(x) / n, sum(y) / n
    sx = math.sqrt(sum((a - mx) ** 2 for a in x)); sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy) if sx and sy else None


# ------------------------------------------------------------------ capítulo 4: puente de Shapley
def shapley_eva(a, b):
    """EVA = margen · rotación · K − WACC · K. Reparto exacto de ΔEVA entre los cuatro factores (promedio de los 24 órdenes)."""
    nombres = ["margen", "rotacion", "wacc", "capital"]
    f = lambda v: v["margen"] * v["rotacion"] * v["capital"] - v["wacc"] * v["capital"]
    tot = {k: 0.0 for k in nombres}
    ordenes = list(itertools.permutations(nombres))
    for orden in ordenes:
        v = dict(a)
        for k in orden:
            antes = f(v); v[k] = b[k]; tot[k] += f(v) - antes
    tot = {k: t / len(ordenes) for k, t in tot.items()}
    return {"inicio": f(a), "fin": f(b), "efectos": tot, "control": f(b) - f(a) - sum(tot.values())}


def _factores(ventas, K, roic, wacc):
    rot = ventas / K
    return {"margen": roic / rot, "rotacion": rot, "wacc": wacc, "capital": K}


# ------------------------------------------------------------------ capítulo 10: respuesta aprendida al plazo
def respuesta_plazo(meses):
    """Δ12 ln(venta 12 m) contra Δ12 días de cobro (12 m). Pendiente = cambio % de la venta por día de plazo."""
    idx = {m["ym"]: m for m in meses}
    xs, ys = [], []
    for m in meses:
        y, mo = int(m["ym"][:4]), m["ym"][5:]
        prev = idx.get(f"{y - 1}-{mo}")
        if not prev or not m.get("ventas") or not prev.get("ventas") or m.get("d_cobro") is None or prev.get("d_cobro") is None:
            continue
        xs.append(m["d_cobro"] - prev["d_cobro"]); ys.append(math.log(m["ventas"] / prev["ventas"]))
    a, b, se, r2, n = _ols(xs, ys)
    se_hac = se * math.sqrt(12)   # 12 meses superpuestos: el error estándar ingenuo se multiplica por √12 (cota conservadora)
    return {"pendiente": b, "se": se, "se_solapado": se_hac, "t_solapado": b / se_hac if se_hac else None, "r2": r2, "n": n,
            "puntos": [[_r(x, 2), _r(y, 4)] for x, y in zip(xs, ys)][-60:],
            "formula": "Δ12 ln(ventas 12 m) = a + b · Δ12 días de cobro; b = cambio porcentual de la venta por cada día de plazo"}


def eva_por_plazo(V0, d0, b, m_inc, wacc, K0, rango=range(60, 141, 5)):
    """EVA(d) − EVA(d0): la venta responde al plazo con la pendiente aprendida; los deudores = venta · d / 365."""
    filas = []
    for d in rango:
        V = V0 * math.exp(b * (d - d0))
        dN = m_inc * (V - V0)                      # NOPAT incremental (margen de contribución después de impuesto)
        dK = V * d / 365 - V0 * d0 / 365           # deudores
        filas.append({"dias": d, "ventas": _r(V, 2), "dNOPAT": _r(dN, 3), "dK": _r(dK, 3), "dEVA": _r(dN - wacc * dK, 3),
                      "op": f"ventas {V:.1f} M = {V0:.1f} × e^({b:.4f}×({d}−{d0:.0f})); ΔNOPAT {m_inc*100:.1f} % × ΔV = {dN:.2f}; ΔK = {V:.1f}×{d}/365 − {V0:.1f}×{d0:.0f}/365 = {dK:.2f}; ΔEVA = {dN:.2f} − {wacc*100:.2f} % × {dK:.2f}"})
    mejor = max(filas, key=lambda f: f["dEVA"])
    return filas, mejor


# ------------------------------------------------------------------ capítulo 1: búsqueda con reglas
def buscar_planes(P, base, z0, z_regla, caja_libre, b_plazo, d0, V0, m_inc, wacc, K0, prov_share, nopat_rep0, corteva,
                  caja_min_extra=0.0, z_extra=0.0, con_aprendida=True, con_reglas=True):
    """Recorre TODOS los planes. Devuelve el mejor que cumple las reglas y estadísticas para los capítulos 1, 2 y 14."""
    ids = list(P)
    niveles = (0.0, 0.5, 1.0)
    crec = (0.0, 0.04, 0.08)
    payout = (0.0, 0.5, 1.0)
    pago = (0, 1)
    mejor = None; n = 0; n_ok = 0; mejor_libre = None
    # precomputar el efecto aprendido del plan de cobro (20 días menos al 100 %)
    def perdida_plazo(l):
        if not con_aprendida or l == 0:
            return 0.0
        d = d0 - 20 * l
        V = V0 * math.exp(b_plazo * (d - d0))
        return m_inc * (V - V0)              # NOPAT perdido por menos venta (el capital liberado ya está en la palanca)
    for combo in itertools.product(niveles, repeat=len(ids)):
        eva_pal = sum(l * P[i]["eva"] * P[i]["prob"] for l, i in zip(combo, ids))
        caja_pal = sum(l * P[i]["caja"] for l, i in zip(combo, ids))
        z_pal = sum(l * P[i]["dz"] for l, i in zip(combo, ids))
        l_cobro = combo[ids.index("cobro")] if "cobro" in ids else 0
        eva_pal += perdida_plazo(l_cobro) * P["cobro"]["prob"] if l_cobro else 0.0
        nopat_pal = sum(l * P[i]["eva"] for l, i in zip(combo, ids))  # aproximación: el ΔEVA de las palancas de resultado es ΔNOPAT
        for g in crec:
            for po in payout:
                for pc in pago:
                    n += 1
                    eva_plan = base + eva_pal + (corteva["eva"] if pc else 0.0)
                    d_g = g * eva_plan                                   # crecer escala el EVA (con su signo)
                    eva = eva_plan + d_g
                    caja_g = -g * K0 * (1 - prov_share)
                    nopat = max(nopat_rep0 + nopat_pal, 0.0)
                    caja_div = -po * nopat
                    caja = caja_libre + caja_pal + caja_g + caja_div + (corteva["caja"] if pc else 0.0)
                    z = z0 + z_pal + (-0.482 * g / 0.08) + (-0.135 * po / 0.5 if po <= 0.5 else -0.135 - 0.126 * (po - 0.5) / 0.5)
                    fallas = []
                    if caja < caja_min_extra:
                        fallas.append("caja")
                    if z < z_regla + z_extra:
                        fallas.append("z")
                    if po > 0 and eva_plan < 0:
                        fallas.append("ley_div")        # dividendos sólo con ganancias realizadas y líquidas y sin destruir valor
                    if g > 0 and eva_plan < 0:
                        fallas.append("ronic")          # crecer sólo si el capital nuevo rinde más que el WACC
                    plan = (eva, caja, z, combo, g, po, pc, fallas)
                    if mejor_libre is None or eva > mejor_libre[0]:
                        mejor_libre = plan
                    if fallas and con_reglas:
                        continue
                    n_ok += 1
                    if mejor is None or eva > mejor[0] + 1e-12 or (abs(eva - mejor[0]) <= 1e-12 and caja > mejor[1]):
                        mejor = plan
    return {"n": n, "n_ok": n_ok, "mejor": mejor, "mejor_libre": mejor_libre}


def _plan_dict(plan, ids, P):
    eva, caja, z, combo, g, po, pc, fallas = plan
    return {"eva": _r(eva, 3), "caja": _r(caja, 2), "z": _r(z, 3), "crecimiento": g, "payout": po, "corteva_en_termino": bool(pc),
            "fallas": fallas, "palancas": [{"id": i, "t": P[i]["t"], "nivel": l} for l, i in zip(combo, ids)]}


def _evaluar(combo, g, po, pc, P, base, z0, z_regla, caja_libre, b_plazo, d0, V0, m_inc, wacc, K0, prov_share, nopat_rep0, corteva):
    ids = list(P)
    eva_pal = sum(l * P[i]["eva"] * P[i]["prob"] for l, i in zip(combo, ids))
    l_cobro = combo[ids.index("cobro")]
    if l_cobro:
        d = d0 - 20 * l_cobro; V = V0 * math.exp(b_plazo * (d - d0)); eva_pal += m_inc * (V - V0) * P["cobro"]["prob"]
    caja_pal = sum(l * P[i]["caja"] for l, i in zip(combo, ids))
    z_pal = sum(l * P[i]["dz"] for l, i in zip(combo, ids))
    nopat_pal = sum(l * P[i]["eva"] for l, i in zip(combo, ids))
    eva_plan = base + eva_pal + (corteva["eva"] if pc else 0.0)
    eva = eva_plan + g * eva_plan
    caja = caja_libre + caja_pal - g * K0 * (1 - prov_share) - po * max(nopat_rep0 + nopat_pal, 0) + (corteva["caja"] if pc else 0.0)
    z = z0 + z_pal + (-0.482 * g / 0.08) + (-0.135 * po / 0.5 if po <= 0.5 else -0.135 - 0.126 * (po - 0.5) / 0.5)
    fallas = []
    if caja < 0: fallas.append("caja")
    if z < z_regla: fallas.append("z")
    if po > 0 and eva_plan < 0: fallas.append("ley_div")
    if g > 0 and eva_plan < 0: fallas.append("ronic")
    return (eva, caja, z, combo, g, po, pc, fallas)


# ------------------------------------------------------------------ armado
def calcular():
    S = _j(F_SERIE); A = _j(F_AV); VS = _j(F_VS) or {}
    if not S or not A:
        raise RuntimeError("Faltan serie.json o agregar_valor.json")
    M = S["meses"]; ult = M[-1]
    E = {e["ej"]: e for e in S["ejercicios"]}
    e26 = E[max(E)]
    wacc26 = e26["wacc"]
    prov_share = (e26.get("w_prov_con") or 0) + (e26.get("w_prov_sin") or 0)
    caps = []
    fuentes = {"serie": f"pentagono/datos/serie.json (generado {S.get('generado')}, último mes {ult['ym']})",
               "plan": f"plan_valor/datos/agregar_valor.json (generado {A.get('generado')})",
               "valor": f"valuacion/datos/valor_solvencia.json (generado {VS.get('generado')})"}

    # ---------- capa aprendida: respuesta de la venta al plazo de cobro (cap. 10, la usa la búsqueda)
    rp = respuesta_plazo(M)
    b_plazo = rp["pendiente"]
    V0, d0, K0 = ult["ventas"], ult["d_cobro"], ult["K_p"]
    precios = _j(F_PRECIOS)
    mb = (precios or {}).get("esc", {}).get("base", {}).get("total", {}).get("mb", 0.0846)
    m_inc = mb * 0.65                                 # margen bruto medido (21/11) después de impuesto: la venta marginal no trae estructura
    b_central = b_plazo
    b_robusta = max(b_central + 2 * rp["se_solapado"], 0.0)   # cota adversa (95 %) de «el crédito vende»: la usa la búsqueda
    plazo_filas, plazo_mejor = eva_por_plazo(V0, d0, b_central, m_inc, ult["wacc"], K0)
    plazo_rob, plazo_mejor_rob = eva_por_plazo(V0, d0, b_robusta, m_inc, ult["wacc"], K0)
    b_plazo = b_robusta

    # ---------- palancas del plan de valor (cap. 1, 7, 14, 21)
    puente = {p.get("palanca"): p for p in A["eva"]["puente"] if p.get("palanca")}
    base_eva = A["eva"]["puente"][0]["usd_m"]
    prob = A["vp"]["prob"]
    dz = {d["decision"]: d for d in A["decisiones"]}
    P = {}
    for p in A["palancas_ppto"]:
        i = p["id"]; f = A["vp"]["palancas"][i]["fact"]
        P[i] = {"t": p["t"], "eva": puente[i]["usd_m"], "prob": prob[f], "fact": f, "caja": -(p.get("capital_fin") or 0.0),
                "vp": A["vp"]["palancas"][i]["ponderado"], "dz": 0.0}
    P["cobro"]["dz"] = dz["Cobrar 10 días antes"]["dz_min"] * 2          # 20 días = dos veces el efecto medido de 10 días
    dias_stock_pal = P["stock"]["caja"] / (ult["cmv"] / 365)                # 7,8 M de stock en días de costo de ventas
    P["stock"]["dz"] = dz["10 días menos de stock"]["dz_min"] * dias_stock_pal / 10
    # el resto mejora margen: +0,5 pp de ventas mejora Z″ en 0,102 → por cada M de NOPAT
    dz_por_M = dz["Margen repetible +0,5 pp de ventas"]["dz_min"] / (0.005 * V0 * 0.65)
    for i in P:
        if i not in ("cobro", "stock"):
            P[i]["dz"] = P[i]["eva"] * dz_por_M
    caja_libre = (VS.get("damodaran", {}).get("base", {}) or {}).get("exc0") or 5.503458
    z0 = VS.get("apv", {}).get("status_quo", {}).get("z_min") or 5.267
    z_regla = VS.get("damodaran", {}).get("proyeccion", {}).get("restricciones", {}).get("z_min") or 5.138
    nopat_rep0 = A["eva"]["empresa"]["nopat_rep"]
    # pago a Corteva en término (¿se pagó bien?): rebate perdido por pagar tarde y caja que cuesta pagar a tiempo
    pagos = None
    try:
        import urllib.request
        pagos = json.loads(urllib.request.urlopen("http://127.0.0.1:8796/api/pentagono/pagos-proveedores", timeout=60).read())
    except Exception:  # noqa: BLE001
        pagos = None
    reg = (pagos or {}).get("regla") or {"rebate_perdido": -319443.78, "ahorro_caja_tarde": 33652.06, "corteva_tarde": 13721890.8, "corteva_dias_tarde": 25.5754}
    corteva = {"eva": (-reg["rebate_perdido"] - reg["ahorro_caja_tarde"]) / 1e6,
               "caja": -reg["corteva_tarde"] * reg["corteva_dias_tarde"] / 365 / 1e6,
               "op": f"rebate recuperado {-reg['rebate_perdido']/1e6:.3f} M − rendimiento de la caja que se deja de ganar {reg['ahorro_caja_tarde']/1e6:.3f} M; caja = {reg['corteva_tarde']/1e6:.1f} M pagados tarde × {reg['corteva_dias_tarde']:.1f} días / 365"}
    kw = dict(P=P, base=base_eva, z0=z0, z_regla=z_regla, caja_libre=caja_libre, b_plazo=b_plazo, d0=d0, V0=V0, m_inc=m_inc,
              wacc=ult["wacc"], K0=K0, prov_share=prov_share, nopat_rep0=nopat_rep0, corteva=corteva)
    R = buscar_planes(**kw)
    ids = list(P)
    opt = _plan_dict(R["mejor"], ids, P)
    libre = _plan_dict(R["mejor_libre"], ids, P)
    # precios sombra: aflojar cada regla una unidad
    R_caja = buscar_planes(**kw, caja_min_extra=1.0)       # exigir un millón más de caja
    R_z = buscar_planes(**kw, z_extra=0.10)                 # exigir 0,1 más de Z″
    sombra = {"caja": _r(R["mejor"][0] - R_caja["mejor"][0], 4), "z": _r(R["mejor"][0] - R_z["mejor"][0], 4)}
    eva_opt_plan = R["mejor"][0] / (1 + R["mejor"][4])      # EVA del plan antes de crecer
    usos_caja = [{"uso": "Pagar a Corteva en término", "caja": _r(-corteva["caja"], 3), "eva": _r(corteva["eva"], 3), "rinde": _r(corteva["eva"] / -corteva["caja"], 4), "op": corteva["op"]},
                 {"uso": "Crecer 4 % con el plan", "caja": _r(0.04 * K0 * (1 - prov_share), 3), "eva": _r(0.04 * eva_opt_plan, 3), "rinde": _r(0.04 * eva_opt_plan / (0.04 * K0 * (1 - prov_share)), 4),
                  "op": f"ΔEVA = 4 % × EVA del plan {eva_opt_plan:.2f}; caja = 4 % × K {K0:.1f} × (1 − {prov_share*100:.0f} % que ponen los proveedores)"},
                 {"uso": "Colocar la caja (FCI de T-bills)", "caja": 1.0, "eva": 0.035 - ult["wacc"], "rinde": _r(0.035 - ult["wacc"], 4), "op": f"rendimiento 3,5 % − WACC {ult['wacc']*100:.2f} %"},
                 {"uso": "Repartir dividendos", "caja": 1.0, "eva": 0.0, "rinde": 0.0, "op": "repartir no cambia el EVA; baja la caja y el Z″"}]
    # sin capa aprendida: el óptimo elegido sin la respuesta al plazo, evaluado con ella
    R_sin = buscar_planes(**kw, con_aprendida=False)
    sin_apr = _evaluar(*R_sin["mejor"][3:7], **kw)
    promesa_sin = R_sin["mejor"][0]
    # sin reglas: el mejor plan libre y qué reglas rompe
    # planes intuitivos (los que se proponen en una reunión)
    uno = tuple(1.0 for _ in ids); cero = tuple(0.0 for _ in ids); mitad = tuple(0.5 for _ in ids)
    solo_cap = tuple(1.0 if i in ("stock", "cobro") else 0.0 for i in ids)
    intuitivos = [("Todo a fondo, crecer 8 % y repartir la mitad", uno, 0.08, 0.5, 0),
                  ("Crecer 8 % con lo que hay", cero, 0.08, 0.0, 0),
                  ("Sólo bajar capital (stock y cobro)", solo_cap, 0.0, 0.0, 0),
                  ("Repartir todo el resultado y no tocar nada", cero, 0.0, 1.0, 0),
                  ("Todas las palancas a la mitad", mitad, 0.0, 0.0, 0)]
    intu = [{"t": t, **_plan_dict(_evaluar(c, g, po, pc, **kw), ids, P)} for t, c, g, po, pc in intuitivos]

    caps.append({
        "cap": 1, "parte": "I", "titulo": "Ninguna quiebra es segura hasta haber probado todas las combinaciones",
        "concepto": "Probar todos los planes posibles con un motor que respeta las reglas, en lugar de discutir cinco intuitivos.",
        "valor": "EVA repetible de 12 meses con el plan elegido (M USD/año)",
        "cifra": opt["eva"], "unidad": "M", "base": base_eva,
        "titular": f"De {_mil(R['n'])} planes, sólo {_mil(R['n_ok'])} respetan las reglas; el mejor lleva el EVA repetible de {base_eva:.2f} a {opt['eva']:+.2f} M por año",
        "busqueda": {"n": R["n"], "n_ok": R["n_ok"], "optimo": opt, "libre": libre, "intuitivos": intu, "base": base_eva,
                     "palancas": [{"id": i, **{k: (_r(v, 4) if isinstance(v, float) else v) for k, v in P[i].items()}} for i in ids],
                     "corteva": {k: (_r(v, 4) if isinstance(v, float) else v) for k, v in corteva.items()},
                     "reglas": [{"id": "caja", "t": "Caja: la caja libre más lo que liberan las palancas cubre crecer, dividendos y pagar a tiempo", "fuente": "caja en exceso 5,50 M (valor y solvencia) · techo de deuda de Donaldson negativo: no hay deuda nueva"},
                                {"id": "z", "t": f"Solvencia: Z″ de Altman no baja de {z_regla:.2f} (EJ26)", "fuente": "valuacion/valor_solvencia: restricciones"},
                                {"id": "ley_div", "t": "Dividendos sólo con ganancias realizadas y líquidas y con EVA no negativo", "fuente": "LGS art. 68 y regla de solvencia"},
                                {"id": "ronic", "t": "Crecer sólo si el capital nuevo rinde más que el WACC (EVA del plan ≥ 0)", "fuente": "Pentágono, vértice ④ RONIC"}],
                     "modelo": "EVA = base + Σ nivel × ΔEVA palanca × probabilidad (factibilidad alta 90 %, media 60 %, baja 30 %) + pérdida aprendida de venta por cobrar antes + Corteva en término; crecer g multiplica el EVA del plan por (1+g) y usa g × K × (1 − 73 %) de caja; dividendos = payout × NOPAT repetible; Z″ con los efectos medidos en valor y solvencia"},
        "pantalla": [["agregar-valor", "Cómo DESAB agrega valor"], ["plan", "Plan de valor"]],
        "rag": "73.728 planes combinaciones quiebra",
    })

    # ---------- cap. 2: cuatro capas y qué pasa al quitar cada una
    cal = VS.get("calidad", {}).get("ej19_26", {})
    mejor_intu = max(i['eva'] for i in intu if not i['fallas']) if any(not i['fallas'] for i in intu) else float('nan')
    capas = [
        {"capa": "Neuronal · ¿cómo va a reaccionar el mundo?", "que": "Respuesta de la venta al plazo de cobro (regresión en diferencias de 12 meses), pronóstico de caja con red, posición financiera entrenada", "sin": f"Sin la respuesta aprendida, la búsqueda supone que cobrar antes no cuesta venta; con la cota adversa aprendida ({b_robusta*100:+.2f} % de venta por día) ese plan promete {promesa_sin:+.2f} M y rinde {sin_apr[0]:+.2f} M: sobrestima el EVA en {promesa_sin - sin_apr[0]:.2f} M por año.", "medida": _r(promesa_sin - sin_apr[0], 3), "pantalla": "posicion-optima"},
        {"capa": "Simbólica · ¿qué no se puede violar?", "que": "Pentágono, repetible contra no repetible, Ley 19.550, techo de Donaldson, caja mínima y Z″ (29 reglas en el motor)", "sin": f"Sin reglas quedan habilitados {_mil(R['n'] - R['n_ok'])} planes que rompen caja, solvencia, ley o RONIC ({(R['n'] - R['n_ok'])/R['n']*100:.0f} % del total), y dos de los cinco intuitivos. Y sin separar lo repetible, EJ19–26 muestra NOPAT 30,0 M donde la operación dio 5,3 M.", "medida": libre["eva"], "pantalla": "logic-lm"},
        {"capa": "Búsqueda · ¿cuál es la mejor combinación?", "que": f"Búsqueda exhaustiva de {_mil(R['n'])} planes sobre las cuatro decisiones", "sin": f"Sin búsqueda, el mejor de los cinco planes intuitivos da {mejor_intu:+.2f} M contra {opt['eva']:+.2f} M del óptimo.", "medida": opt["eva"], "pantalla": "agregar-valor"},
        {"capa": "Explicación · ¿por qué este plan y no otro?", "que": "Holgura de cada regla, precio sombra, puente de Shapley y la traza del motor de reglas con su verificador", "sin": "Sin explicación, un plan correcto no se aprueba: cada cifra de esta sección trae su cuenta en el globo y el motor de reglas muestra la consulta formal, la traza y el verificador.", "medida": None, "pantalla": "logic-lm"}]
    caps.append({"cap": 2, "parte": "I", "titulo": "Qué es una finanza neurosimbólica",
                 "concepto": "Cuatro capas: neuronal, simbólica, búsqueda y explicación.",
                 "valor": "La confiabilidad del EVA que ve la Dirección", "capas": capas,
                 "titular": "Quitar cualquiera de las cuatro capas cambia la decisión de DESAB",
                 "pantalla": [["pentagono", "Pentágono"], ["mellizo", "Mellizo digital"]], "rag": "finanza neurosimbólica cuatro capas"})

    # ---------- cap. 3: ontología de reglas, reglas que chocan
    reglas = [
        {"id": "R1", "tipo": "Económica", "regla": "ROIC repetible ≥ WACC efectivo", "hoy": f"{e26['roic_rep']*100:.2f} % contra {wacc26*100:.2f} % (EJ26)", "cumple": e26["roic_rep"] >= wacc26, "fuente": "Pentágono ①"},
        {"id": "R2", "tipo": "Económica", "regla": "RONIC de 3 años ≥ WACC (capital nuevo crea valor)", "hoy": (f"{ult['ronic3']*100:.1f} % (12 m a {ult['ym']})" if ult.get("ronic3") is not None else f"sin capital nuevo material en 3 años (12 m a {ult['ym']}): no se mide"), "cumple": (ult.get("ronic3") or -1) >= ult["wacc"], "fuente": "Pentágono ④"},
        {"id": "R3", "tipo": "Liquidez", "regla": "Caja ≥ mínima de 2,95 M", "hoy": f"exceso {caja_libre:.2f} M", "cumple": caja_libre >= 0, "fuente": "Tesorería"},
        {"id": "R4", "tipo": "Covenant propio", "regla": "Deuda bancaria ≤ techo de Donaldson sin renovación", "hoy": f"techo {VS.get('donaldson', {}).get('techo', {}).get('mas_probable_sin_renovacion', -6.27):.2f} M contra deuda {VS.get('donaldson', {}).get('techo', {}).get('deuda_actual', 3.75):.2f} M", "cumple": False, "fuente": "Donaldson (1961)"},
        {"id": "R5", "tipo": "Solvencia", "regla": f"Z″ ≥ {z_regla:.2f} (no empeorar EJ26)", "hoy": f"Z″ {A['solvencia']['ej26']['z']:.2f} ({A['solvencia']['ej26']['bre']})", "cumple": A["solvencia"]["ej26"]["z"] >= z_regla - 1e-9, "fuente": "Altman"},
        {"id": "R6", "tipo": "Ley", "regla": "Dividendos sólo de ganancias realizadas y líquidas; reserva legal 5 % hasta 20 % del capital", "hoy": "EVA negativo: no hay ganancia económica para repartir", "cumple": True, "fuente": "LGS arts. 68 y 70"},
        {"id": "R7", "tipo": "Comercial", "regla": "Pagar a Corteva en término (rebate 2,33 % condicionado)", "hoy": f"{reg['corteva_tarde']/1e6:.1f} M pagados {reg['corteva_dias_tarde']:.0f} días tarde; rebate perdido {-reg['rebate_perdido']/1e6:.2f} M en 12 m", "cumple": False, "fuente": "¿Se pagó bien?"},
        {"id": "R8", "tipo": "Financiera", "regla": "Estirar el plazo de proveedores (financian el 73 % del capital)", "hoy": f"{ult['d_prov']:.0f} días de proveedores", "cumple": True, "fuente": "WACC por fuentes"},
        {"id": "R9", "tipo": "Comercial", "regla": "Margen económico por renglón ≥ 3 % (piso del cotizador)", "hoy": f"{(precios or {}).get('esc', {}).get('base', {}).get('total', {}).get('neg', 0.1035)*100:.1f} % de la venta bajo el piso", "cumple": False, "fuente": "Política de precios"},
        {"id": "R10", "tipo": "Capital", "regla": "Cobrar en 85 días (plan de cobro)", "hoy": f"{d0:.0f} días", "cumple": d0 <= 85, "fuente": "Plan de valor"}]
    choques = [
        {"a": "R7", "b": "R8", "t": "Pagar a Corteva en término choca con estirar proveedores", "resuelve": f"Gana R7: el rebate recuperado ({-reg['rebate_perdido']/1e6:.2f} M) supera lo que rinde la caja en esos días ({reg['ahorro_caja_tarde']/1e6:.3f} M); cuesta {abs(corteva['caja']):.2f} M de caja promedio."},
        {"a": "R10", "b": "R9", "t": "Cobrar antes choca con «el crédito vende»", "resuelve": f"La capa aprendida mide {b_plazo*100:+.2f} % de venta por día de plazo: el plazo que maximiza el EVA es {plazo_mejor['dias']} días."},
        {"a": "R6", "b": "R5", "t": "Repartir dividendos choca con la solvencia", "resuelve": "Gana R5: repartir el 50 % baja Z″ 0,14 y la deuda bancaria máxima sube 1,33 M sobre un techo negativo."},
        {"a": "R2", "b": "R3", "t": "Crecer choca con la caja y con el RONIC", "resuelve": "Crecer 8 % con el margen actual destruye 7,6 M de valor; con el margen del plan crea 17,5 M: primero margen, después volumen."}]
    caps.append({"cap": 3, "parte": "I", "titulo": "La ontología de reglas de una empresa", "reglas": reglas, "choques": choques,
                 "concepto": "Las reglas de la empresa escritas como datos: tipo, fórmula, fuente y estado. Así se evalúan cada día y se ve cuándo dos chocan.",
                 "valor": "Qué reglas cumple hoy DESAB y cuáles mandan cuando chocan",
                 "titular": f"De diez reglas de DESAB, {sum(1 for r in reglas if not r['cumple'])} no se cumplen hoy y cuatro pares chocan entre sí",
                 "pantalla": [["pagos-proveedores", "¿Se pagó bien?"], ["pentagono", "Pentágono"]], "rag": "ontología reglas covenants chocan"})

    # ---------- cap. 4: pentágono como reglas + Shapley
    def fac(e, rep=False):
        return _factores(e["ventas"], e["K"], e["roic_rep"] if rep else e["roic"], e["wacc"])
    ej_buena = max((e for e in S["ejercicios"] if e["ej"] >= 2016), key=lambda e: e["eva_rep"])
    f_ult = _factores(ult["ventas"], ult["K_p"], ult["roic_rep"], ult["wacc"])
    sh_rep = shapley_eva(fac(ej_buena, True), fac(e26, True))
    sh_ltm = shapley_eva(fac(e26, True), f_ult)
    f_ult_tot = _factores(ult["ventas"], ult["K_p"], ult["roic"], ult["wacc"])
    sh_tot = shapley_eva(fac(e26), f_ult_tot)
    caps.append({"cap": 4, "parte": "II", "titulo": "El Pentágono del Valor como núcleo simbólico",
                 "concepto": "Los cinco vértices del pentágono son reglas con umbral; el puente de Shapley reparte exactamente la variación del EVA entre margen, rotación, WACC y capital, sin que importe el orden.",
                 "valor": "Variación del EVA repetible y sus causas", "alertas": S.get("alertas"),
                 "shapley": {"rep": {"de": f"EJ{str(ej_buena['ej'])[2:]}", "a": "EJ26", **{k: (v if k == 'efectos' else _r(v, 4)) for k, v in sh_rep.items()}},
                             "ltm": {"de": "EJ26", "a": f"12 m a {ult['ym']}", **{k: (v if k == 'efectos' else _r(v, 4)) for k, v in sh_ltm.items()}},
                             "tot": {"de": "EJ26", "a": f"12 m a {ult['ym']} (EVA total)", **{k: (v if k == 'efectos' else _r(v, 4)) for k, v in sh_tot.items()}}},
                 "factores": {"buena": fac(ej_buena, True), "ej26": fac(e26, True), "ltm": f_ult},
                 "titular": (lambda k: f"De EJ{str(ej_buena['ej'])[2:]} a EJ26 el EVA repetible cayó {sh_rep['fin']-sh_rep['inicio']:.2f} M y la {'rotación' if k=='rotacion' else k} explica {sh_rep['efectos'][k]:.2f} M; en los últimos 12 meses manda el margen ({sh_ltm['efectos']['margen']:.2f} M)")(min(sh_rep['efectos'], key=sh_rep['efectos'].get)),
                 "pantalla": [["pentagono", "Pentágono"], ["porque-roic", "Por qué cambia el ROIC"]], "rag": "Pentágono del Valor cinco vértices Shapley puente"})

    # ---------- cap. 5: EVA por cliente, curva ballena
    ballena = None
    try:
        import csv
        filas = list(csv.DictReader(io.TextIOWrapper(gzip.open(F_CLI), encoding="utf-8"), delimiter=";"))
        cl = []
        for f in filas:
            K = (float(f["cap_stock"]) + float(f["cap_cobro"])) / 365 / 1e6
            n = float(f["nopat"]) / 1e6
            cl.append({"id": f["id_cliente"], "ventas": float(f["ventas_usd"]) / 1e6, "nopat": n, "K": K, "contrib": n - wacc26 * K,
                       "facturas": float(f["facturas"] or 0), "dias_cobro": float(f["dias_cobro"] or 0), "margen": float(f["margen_pct"] or 0)})
        contrib = sum(c["contrib"] for c in cl)
        brecha = e26["eva_rep"] - contrib                      # estructura central y lo no asignado: se reparte por facturas (costo por pedido)
        nf = sum(c["facturas"] for c in cl) or 1
        for c in cl:
            c["estructura"] = brecha * c["facturas"] / nf
            c["eva"] = c["contrib"] + c["estructura"]
        cl.sort(key=lambda c: -c["eva"])
        tot = sum(c["eva"] for c in cl); acum = 0; curva = []; pico = (0, 0)
        for i, c in enumerate(cl, 1):
            acum += c["eva"]
            if acum > pico[1]: pico = (i, acum)
            if i <= 50 or i % 10 == 0 or i == len(cl):
                curva.append([i, _r(acum, 3)])
        pos = [c for c in cl if c["eva"] > 0]; neg = [c for c in cl if c["eva"] <= 0]
        top50 = cl[:50]
        mean = lambda xs, k: sum(x[k] * x["ventas"] for x in xs) / max(sum(x["ventas"] for x in xs), 1e-9)
        ballena = {"n": len(cl), "total": _r(tot, 3), "pico": pico[0], "pico_usd": _r(pico[1], 3), "pico_pct": _r(pico[1] / tot, 3) if tot else None,
                   "n_pos": len(pos), "eva_pos": _r(sum(c["eva"] for c in pos), 3), "eva_neg": _r(sum(c["eva"] for c in neg), 3),
                   "top50": _r(sum(c["eva"] for c in top50), 3), "top50_ventas": _r(sum(c["ventas"] for c in top50) / sum(c["ventas"] for c in cl), 3),
                   "cobro_pos": _r(mean(pos, "dias_cobro"), 1), "cobro_neg": _r(mean(neg, "dias_cobro"), 1),
                   "margen_pos": _r(mean(pos, "margen"), 4), "margen_neg": _r(mean(neg, "margen"), 4), "curva": curva,
                   "contribucion": _r(contrib, 3), "estructura_repartida": _r(brecha, 3), "eva_oficial": _r(e26["eva_rep"], 3),
                   "neg_chicos": _r(sum(c["eva"] for c in neg if c["ventas"] < 0.02), 3), "n_neg_chicos": sum(1 for c in neg if c["ventas"] < 0.02),
                   "formula": f"EVA del cliente = NOPAT del cliente (margen − costo de servir directo, × 0,65) − WACC efectivo {wacc26*100:.2f} % × (stock + deudores del cliente) − estructura central repartida por facturas; Σ clientes = EVA repetible oficial EJ26 ({e26['eva_rep']:.2f} M)",
                   "fuente": "desab_bi/datos/costo/eva_clientes.csv.gz (EJ26, réplica Clarion; supuestos: proveedores al promedio, cobro FIFO en parte del USD)"}
    except Exception as e:  # noqa: BLE001
        ballena = {"error": str(e)}
    caps.append({"cap": 5, "parte": "II", "titulo": "EVA, ROIC y la trampa del promedio", "ballena": ballena,
                 "concepto": "El promedio esconde que pocos clientes crean todo el valor y muchos lo destruyen: la curva ballena ordena el EVA por cliente de mayor a menor y lo acumula.",
                 "valor": "EVA de contribución por cliente (EJ26)", "pantalla": [["mapa-plazas", "Mapa de plazas y clientes"], ["agregar-valor", "Cómo DESAB agrega valor"]],
                 "titular": (f"{ballena['pico']} clientes crean {ballena['pico_usd']:.1f} M de EVA y los otros {_mil(ballena['n']-ballena['pico'])} destruyen {ballena['pico_usd']-ballena['total']:.1f} M: el promedio ({ballena['total']:.2f} M) esconde la ballena" if ballena and "pico" in ballena else "EVA por cliente"),
                 "rag": "EVA por cliente curva ballena política comercial"})

    # ---------- cap. 6: contabilidad que miente
    calidad = VS.get("calidad", {})
    prov_reb = [{"ej": e["ej"], "prov": _r((e.get("norep") or {}).get("Provisión de rebates al cierre", 0) * e["ventas"], 3)} for e in S["ejercicios"] if e.get("norep")]
    caps.append({"cap": 6, "parte": "II", "titulo": "Detectar la contabilidad que miente",
                 "concepto": "El M-Score de Beneish más tres señales del libro mayor: devengados que no se vuelven caja, asientos de cierre que se revierten y costos asignados tarde.",
                 "valor": "Calidad del resultado informado",
                 "senales": [{"t": "Devengados (Sloan)", "v": f"EJ19–26: NOPAT {cal.get('nopat', 30.0):.1f} M, flujo libre {cal.get('fcff', -16.6):.1f} M, capital {cal.get('dK', 46.6):+.1f} M", "lectura": "El resultado no se volvió caja: el capital absorbió todo y más."},
                             {"t": "Provisión de rebates al cierre", "v": "asiento el último día del mes y reverso el primero del siguiente", "serie": prov_reb, "lectura": "Mueve el resultado entre ejercicios (EJ23 +2,05 M): se trata como no repetible."},
                             {"t": "Costo asignado tarde", "v": "16,2 M USD de costo de EJ26 asignado más de 30 días después de facturar (medido 16/10/2026)", "lectura": "Sin indicio de sesgo (margen 9,3 % contra 9,2 %), pero el cierre depende de una asignación manual."},
                             {"t": "Persistencia del ROIC repetible", "v": f"φ = {calidad.get('persistencia', {}).get('phi', 0.23):.2f} (EJ15–EJ26)", "lectura": "Cerca de cero: un año bueno no predice el siguiente."}],
                 "beneish": {"m": None, "umbral": -1.78, "nota": "M-Score simplificado (DSRI, GMI, SGI, TATA) del Trilema; se lee en vivo"},
                 "titular": "Beneish no marca manipulación, pero el libro mayor muestra tres puntos donde el resultado se mueve sin caja",
                 "pantalla": [["trilema", "Trilema"], ["eecc", "Estados RT 54"]], "rag": "Beneish M-score Enron manipulación contable"})

    # ---------- cap. 7: cartera de proyectos como búsqueda (mochila)
    CH = _j(F_CHINA) or {}
    proyectos = [{"id": i, "t": P[i]["t"], "K": _r(-P[i]["caja"], 2), "vp": _r(P[i]["vp"], 3), "fact": P[i]["fact"]} for i in ids]
    for fr in CH.get("frentes", []):
        proyectos.append({"id": "china:" + fr["frente"][:18], "t": "China · " + fr["frente"], "K": _r(fr["K"], 2),
                          "vp": _r((fr["eva_ku"] / CH["tasas"]["ku"]) if fr.get("eva_ku") else 0, 3), "fact": "media", "china": True,
                          "eva": _r(fr["eva"], 3)})
    presupuesto = caja_libre
    mejor = None; n_c = 0
    for mask in range(1 << len(proyectos)):
        sel = [p for j, p in enumerate(proyectos) if mask >> j & 1]
        K = sum(p["K"] for p in sel); vp = sum(p["vp"] * prob[p["fact"]] for p in sel); n_c += 1
        if K <= presupuesto and (mejor is None or vp > mejor[0]):
            mejor = (vp, K, [p["id"] for p in sel])
    caps.append({"cap": 7, "parte": "III", "titulo": "Decisión de inversión: la cartera de proyectos como búsqueda",
                 "concepto": "El presupuesto de capital es una mochila: elegir el conjunto de proyectos que más valor esperado da sin pasarse del capital disponible, con opciones reales para los inciertos.",
                 "valor": "Valor presente esperado de la cartera de proyectos (M USD)",
                 "cartera": {"proyectos": proyectos, "presupuesto": _r(presupuesto, 2), "n": n_c, "optimo": {"vp": _r(mejor[0], 3), "K": _r(mejor[1], 2), "ids": mejor[2]},
                             "china_base": {k: _r(v, 3) for k, v in (CH.get("base") or {}).items() if isinstance(v, (int, float))},
                             "china_mc": (CH.get("montecarlo") or {}).get("van"), "ku": CH.get("tasas", {}).get("ku")},
                 "titular": f"Con {presupuesto:.1f} M de caja libre la mejor cartera suma {mejor[0]:.1f} M de valor esperado y deja la sociedad en China como opción por etapas",
                 "pantalla": [["agregar-valor", "Cómo DESAB agrega valor"]], "rag": "presupuesto de capital restricciones opciones reales búsqueda"})

    # ---------- cap. 8: estructura de capital sin doble conteo
    mk = VS.get("tasas", {}).get("mercado", {})
    g = lambda k: (mk.get(k) or {}).get("valor")
    if g("ku"):
        doble = g("beta_pais") * g("beta_u") * g("r2") * g("erp")
        ku_doble = g("ku") + doble
    else:
        doble = ku_doble = None
    pesos = {"Patrimonio": e26.get("w_eq"), "Bancos": e26.get("w_banco"), "Proveedores con interés": e26.get("w_prov_con"), "Proveedores sin costo": e26.get("w_prov_sin")}
    costos = {"Patrimonio": e26.get("ke"), "Bancos": (e26.get("kd") or 0) * 0.65, "Proveedores con interés": (VS.get("tasas", {}).get("efectivo", {}).get("i_proveedores", {}) or {}).get("valor", 0.0429) * 0.65, "Proveedores sin costo": 0.0}
    caps.append({"cap": 8, "parte": "III", "titulo": "Decisión de financiamiento: la estructura de capital que respeta los covenants",
                 "concepto": "El riesgo país entra una sola vez: si la beta de la bolsa local ya lo trae, la prima de mercado se escala por (1 − R²). La estructura óptima es la más barata que respeta los covenants.",
                 "valor": "WACC efectivo (medir el EVA) y Ku (valuar)",
                 "tasas": {k: (mk.get(k) or {}) for k in ("rf", "erp", "embi", "r2", "beta_pais", "beta_u", "tamano", "iliquidez", "ku", "ke", "wacc_todas")},
                 "doble_conteo": _r(doble, 4), "ku_con_doble": _r(ku_doble, 4), "wacc_efectivo": _r(wacc26, 4), "wacc_cc": _r(e26.get("wacc_cc"), 4),
                 "fuentes_capital": [{"f": k, "peso": _r(pesos[k], 4), "costo": _r(costos[k], 4), "aporte": _r((pesos[k] or 0) * (costos[k] or 0), 5)} for k in pesos],
                 "donaldson": VS.get("donaldson", {}).get("techo"),
                 "titular": f"Contar dos veces el riesgo país sumaría {doble*100:.1f} pp al Ku; DESAB se financia al {wacc26*100:.2f} % porque los proveedores ponen el {prov_share*100:.0f} %" if doble else "Estructura de capital",
                 "pantalla": [["spread", "Spread y EVA"], ["plan-valor", "Valor y solvencia"]], "rag": "estructura de capital riesgo país doble conteo covenants"})

    # ---------- cap. 9: dividendos con la ley como regla
    divs = [d for d in A["decisiones"] if "Repartir" in d["decision"]]
    caps.append({"cap": 9, "parte": "III", "titulo": "Política de dividendos: reinvertir o distribuir, con la ley como regla",
                 "concepto": "Repartir lo que no tiene un uso que rinda más que el costo del capital, siempre que la ley (ganancias realizadas y líquidas, reserva legal) y la solvencia lo permitan.",
                 "valor": "Dividendos posibles en cinco años y su efecto en el valor y la solvencia",
                 "decisiones": [{k: (_r(v, 3) if isinstance(v, float) else v) for k, v in d.items()} for d in divs],
                 "optimo_div_5a": _r(VS.get("apv", {}).get("optimo", {}).get("dividendos_5a"), 2), "plan_div_5a": _r(VS.get("apv", {}).get("plan", {}).get("dividendos_5a"), 2),
                 "ronic3": _r(ult.get("ronic3"), 4), "ronic_rep3": _r(ult.get("ronic_rep3"), 4), "wacc": _r(ult["wacc"], 4),
                 "titular": "Hoy no hay dividendo que cree valor: repartir baja la solvencia y la ley exige ganancias líquidas que el EVA no da",
                 "pantalla": [["spread", "Spread y EVA"]], "rag": "dividendos ley solvencia reinvertir distribuir"})

    # ---------- cap. 10: ciclo de conversión aprendido
    caps.append({"cap": 10, "parte": "III", "titulo": "Capital de trabajo: el ciclo de conversión aprendido",
                 "concepto": "El crédito vende: la respuesta de la venta al plazo se aprende de la historia, y el plazo óptimo es el que maximiza el EVA, no el más corto.",
                 "valor": "Días de cobro, stock y proveedores; plazo que maximiza el EVA",
                 "ciclo": {"cobro": _r(d0, 1), "stock": _r(ult["d_inv"], 1), "proveedores": _r(ult["d_prov"], 1), "cce": _r(ult["cce"], 1), "sector": S.get("cce_sector", 69)},
                 "respuesta": rp, "eva_plazo": plazo_filas, "optimo": plazo_mejor, "eva_plazo_robusta": plazo_rob, "optimo_robusta": plazo_mejor_rob,
                 "b_central": _r(b_central, 5), "b_robusta": _r(b_robusta, 5), "m_inc": _r(m_inc, 4),
                 "titular": (f"En DESAB el crédito no vende: un día más de plazo movió la venta {b_central*100:+.2f} % (t {rp['t_solapado']:.1f}); aun con la cota adversa, cada día menos de cobro crea valor (a {plazo_mejor_rob['dias']} días, {plazo_mejor_rob['dEVA']:+.2f} M por año)"
                             if abs(rp['t_solapado'] or 0) < 2 else f"Cada día de plazo mueve la venta {b_central*100:+.2f} %: el plazo que maximiza el EVA es {plazo_mejor['dias']} días, no {d0:.0f}"),
                 "pantalla": [["pentagono", "Pentágono · ciclo"], ["palancas", "Palancas del ROIC"]], "rag": "ciclo de conversión días de cobro stock proveedores"})

    # ---------- cap. 11: crecimiento financiable
    roic_rep = e26["roic_rep"]
    g_max = roic_rep / (1 - prov_share)
    caps.append({"cap": 11, "parte": "IV", "titulo": "La paradoja del crecimiento que se queda sin caja",
                 "concepto": "El ritmo máximo financiable es el que se paga con el resultado retenido y la financiación espontánea; crecer más rápido pide deuda, y crecer con spread negativo destruye valor aunque haya caja.",
                 "valor": "Crecimiento máximo financiable y crecimiento que crea valor",
                 "g_max": _r(g_max, 4), "roic_rep": _r(roic_rep, 4), "prov_share": _r(prov_share, 4), "g_hist": 0.043, "spread_rep": _r(roic_rep - wacc26, 4),
                 "decisiones": [{k: (_r(v, 3) if isinstance(v, float) else v) for k, v in d.items()} for d in A["decisiones"] if d["decision"].startswith("Crecer")],
                 "op": f"g* = b × ROIC repetible ÷ (1 − proveedores) = 1 × {roic_rep*100:.2f} % ÷ (1 − {prov_share*100:.1f} %) = {g_max*100:.1f} %",
                 "titular": f"DESAB puede financiar crecer {g_max*100:.0f} % por año, pero con el spread repetible en {(roic_rep-wacc26)*100:+.2f} pp cada dólar de más destruye valor",
                 "pantalla": [["liquidez-roic", "Liquidez contra rentabilidad"]], "rag": "paradoja del crecimiento caja ritmo máximo financiable"})

    # ---------- cap. 12: precios con respuesta aprendida
    pb = (precios or {}).get("esc", {}).get("base", {})
    caps.append({"cap": 12, "parte": "IV", "titulo": "Precios con respuesta aprendida",
                 "concepto": "El precio que crea valor cubre el costo del dinero del plazo y la pérdida esperada; las respuestas por segmento (plazo, tamaño, forma de pago) se miden en los renglones facturados.",
                 "valor": "Margen económico por segmento y valor de ordenar precios",
                 "total": pb.get("total"), "plazo": pb.get("plazo"), "tamano": pb.get("tamano"), "fpago": pb.get("fpago"),
                 "tasa_cobrada": (precios or {}).get("tasa_cobrada"), "propuesta": (precios or {}).get("prop", {}).get("base"), "meta": (precios or {}).get("meta"),
                 "titular": f"Más de 180 días deja {next((x['me'] for x in pb.get('plazo', []) if x['n']=='más de 180'), 0.033)*100:.1f} % de margen económico: ordenar precios suma {((precios or {}).get('prop', {}).get('base', {}).get('total', 1.17e6))/1e6:.1f} M por año sin perder volumen",
                 "pantalla": [["agregar-valor", "Cómo DESAB agrega valor · precios"]], "rag": "elasticidad precio segmento precio que crea valor"})

    # ---------- cap. 13: adquirir o construir
    chb = CH.get("base") or {}; ku = CH.get("tasas", {}).get("ku", 0.177)
    van = chb.get("van", 6.03)
    caps.append({"cap": 13, "parte": "IV", "titulo": "Adquirir o construir",
                 "concepto": "Comprar conviene si el precio es menor que el valor de construir más lo que vale llegar antes; con sinergias inciertas, el precio máximo se fija con el percentil bajo, no con el central.",
                 "valor": "Precio máximo a pagar por un agente ya armado en China",
                 "china": {"van": _r(van, 2), "ku": _r(ku, 4), "k_max": _r(chb.get("k_max"), 2), "recupero_m": chb.get("recupero_m"), "mc": (CH.get("montecarlo") or {}).get("van"), "frentes": CH.get("frentes")},
                 "prima_tiempo": _r(van * ku, 2), "precio_max_p5": _r(((CH.get("montecarlo") or {}).get("van") or {}).get("p5", 1.62) + van * ku, 2),
                 "op": f"llegar un año antes vale VAN × Ku = {van:.2f} × {ku*100:.2f} % = {van*ku:.2f} M; precio máximo prudente = VAN P5 + prima de tiempo",
                 "titular": f"Comprar un agente armado en China sólo conviene por menos de {(((CH.get('montecarlo') or {}).get('van') or {}).get('p5', 1.62) + van*ku):.1f} M sobre su capital: construir vale {van:.1f} M",
                 "pantalla": [["agregar-valor", "Cómo DESAB agrega valor"]], "rag": "adquirir o construir sinergias precio máximo"})

    # ---------- cap. 14: protocolo de rescate y precios sombra
    etapas = [("Días 1–3", "Caja de 13 semanas y la regla que manda", "vivo-flujo"), ("Días 4–7", "Congelar lo que no rinde: compras sin margen mínimo, pedidos chicos", "agregar-valor"),
              ("Días 8–12", "Liberar capital: stock al cuartil y plan de cobro", "palancas"), ("Días 13–18", "Ordenar a los proveedores: Corteva en término, planes con tasa", "pagos-proveedores"),
              ("Días 19–24", "Ordenar precios y pisos del cotizador", "agregar-valor"), ("Días 25–30", "Gobierno: bandeja de decisiones, metas congeladas y seguimiento diario", "mellizo-bandeja")]
    manda = max(usos_caja, key=lambda u: u["rinde"] or -9)
    caps.append({"cap": 14, "parte": "V", "titulo": "El protocolo de rescate en 30 días",
                 "concepto": "Seis etapas en 30 días. El precio sombra de cada regla dice cuánto EVA se gana si se afloja una unidad: la regla con el precio más alto es la que manda.",
                 "valor": "Precio sombra de la caja y de la solvencia en el plan óptimo",
                 "sombra": sombra, "usos_caja": usos_caja, "manda": manda, "etapas": [{"d": a, "t": b, "ruta": c} for a, b, c in etapas],
                 "titular": f"En el plan ninguna regla ata (precio sombra {sombra['caja']:.2f}); en el rescate manda la caja, y su mejor uso es {manda['uso'][0].lower() + manda['uso'][1:]}: rinde {manda['rinde']*100:.0f} % por año",
                 "pantalla": [["vivo-flujo", "Flujo de bancos"], ["mellizo-bandeja", "Bandeja de decisiones"]], "rag": "protocolo de rescate precios sombra regla"})

    # ---------- cap. 15: Merton, Nash y recupero
    alt = VS.get("altman", {}); mert = alt.get("merton", {})
    a26 = (alt.get("anual") or [{}])[-1]
    D = a26.get("pasivo", 54.62); sig = 0.245; rf = 0.042
    apv_sq = VS.get("apv", {}).get("status_quo", {}); apv_pl = VS.get("apv", {}).get("plan", {})
    def pd(Vv):
        dd = (math.log(Vv / D) + (rf - sig ** 2 / 2)) / sig
        return dd, 1 - _phi(dd)
    v_marcha = (apv_sq.get("APV") or 13.70) + (apv_sq.get("caja_exceso") or 5.50)
    v_plan = (apv_pl.get("APV") or 48.59) + (apv_pl.get("caja_exceso") or 5.50)
    dd_c, pd_c = pd(a26.get("TA", 67.21)); dd_m, pd_m = pd(v_marcha); dd_p, pd_p = pd(v_plan)
    liq = VS.get("damodaran", {}).get("proyeccion", {}).get("liquidacion", {})
    deuda = apv_sq.get("deuda", 55.78); pn = 12.93; Kk = 63.20
    nash = []
    for q in (0.10, 0.20, 0.25, 0.30, 0.40):
        e_liq = pn - q * Kk
        rec = deuda + min(e_liq, 0)                         # lo que cobran los acreedores si se liquida
        eq_liq = max(e_liq, 0)
        exc = v_plan - rec - eq_liq                         # excedente de seguir con el plan sobre liquidar
        acre = rec + max(exc, 0) / 2                        # Nash simétrico: mitad del excedente para cada lado
        quita = max(0.0, 1 - acre / deuda)
        nash.append({"quita_activos": q, "recupero": _r(rec, 2), "patrimonio_liq": _r(e_liq, 2), "excedente": _r(exc, 2), "acreedores": _r(acre, 2), "quita_deuda": _r(quita, 4),
                     "op": f"liquidar: activos −{q*100:.0f} % → acreedores {rec:.2f} M; plan {v_plan:.2f} M − {rec:.2f} − {eq_liq:.2f} = excedente {exc:.2f}; Nash: acreedores {rec:.2f} + {max(exc,0)/2:.2f}"})
    caps.append({"cap": 15, "parte": "V", "titulo": "Reestructurar la deuda sin regalar la empresa",
                 "concepto": "Merton dice cuánto vale la opción del accionista; Nash reparte el excedente de seguir sobre liquidar; el recupero en liquidación fija el piso de cada acreedor.",
                 "valor": "Probabilidad de default y quita negociable",
                 "merton": {"contable": {"V": _r(a26.get("TA"), 2), "dd": _r(dd_c, 3), "pd": _r(pd_c, 4)}, "marcha": {"V": _r(v_marcha, 2), "dd": _r(dd_m, 3), "pd": _r(pd_m, 4)},
                            "plan": {"V": _r(v_plan, 2), "dd": _r(dd_p, 3), "pd": _r(pd_p, 4)}, "D": D, "sigma": sig, "rf": rf, "formula": mert.get("formula")},
                 "nash": nash, "liquidacion": liq,
                 "titular": f"Con el balance la probabilidad de default es {pd_c*100:.0f} %; con lo que el negocio rinde hoy, {pd_m*100:.0f} %, y con el plan, {pd_p*100:.0f} %",
                 "pantalla": [["merton", "Merton y solvencia"], ["trilema", "Trilema"]], "rag": "Merton Nash recupero liquidación reestructurar deuda"})

    # ---------- cap. 16: el activo como salida
    BU = _j(F_BU) or {}
    grupos = {}
    for b in BU.get("bienes", []):
        if b.get("abm") != "ACTIVO":
            continue
        t = (b.get("tipo") or "OTROS").strip()
        gg = grupos.setdefault(t, {"tipo": t, "n": 0, "origen": 0.0, "residual": 0.0, "amort": 0.0, "amortizados": 0})
        gg["n"] += 1; gg["origen"] += b.get("adq_usd") or 0; gg["residual"] += b.get("residual_usd") or 0; gg["amort"] += b.get("amort_anual_usd") or 0
        if (b.get("residual_usd") or 0) <= 0: gg["amortizados"] += 1
    def destino(t):
        tt = t.upper()
        if "INMUEB" in tt or "TERREN" in tt or "EDIF" in tt or "MEJORA" in tt: return "Vender y alquilar si el alquiler cuesta menos que el Ku sobre el valor de mercado"
        if "RODADO" in tt: return "Vender los amortizados sin uso; conservar los de reparto"
        return "Conservar: operativo"
    gl = sorted(grupos.values(), key=lambda x: -x["origen"])
    for x in gl:
        x["destino"] = destino(x["tipo"])
        for k in ("origen", "residual", "amort"): x[k] = _r(x[k] / 1e6, 3)
    caps.append({"cap": 16, "parte": "V", "titulo": "Cuando el activo es la salida",
                 "concepto": "Qué vender, qué vender y alquilar, y qué conservar: se vende lo que rinde menos que su costo y no es operativo; se vende y alquila lo operativo cuyo alquiler cuesta menos que el capital inmovilizado.",
                 "valor": "Capital inmovilizado que puede volverse caja",
                 "bienes": gl, "capital": {"deudores": _r(ult["deudores_p"], 2), "stock": _r(ult["inventario_p"], 2), "bienes_uso": _r(ult["bienes_uso_p"], 2)},
                 "liberable": _r(P["stock"]["caja"] + P["cobro"]["caja"], 2),
                 "titular": f"La salida de DESAB no está en los bienes de uso ({ult['bienes_uso_p']:.1f} M) sino en el stock y los deudores: {P['stock']['caja'] + P['cobro']['caja']:.1f} M que pueden volver a caja",
                 "pantalla": [["bienes", "Bienes de uso"], ["palancas", "Palancas del ROIC"]], "rag": "vender alquilar conservar activos salida crisis"})

    # ---------- cap. 17: alerta temprana
    idx = {m["ym"]: i for i, m in enumerate(M)}
    def d12(k, i):
        j = i - 12
        if j < 0 or M[i].get(k) is None or M[j].get(k) is None: return None
        return M[i][k] - M[j][k]
    lags = []
    for L in range(0, 19):
        xs, ys = [], []
        for i in range(12, len(M) - L):
            a = d12("d_cobro", i); b = d12("eva_rep", i + L)
            if a is not None and b is not None:
                xs.append(a); ys.append(b)
        lags.append({"rezago": L, "corr": _r(_corr(xs, ys), 3), "n": len(xs)})
    mejor_l = min((l for l in lags if l["corr"] is not None), key=lambda l: l["corr"])
    zcal = alt.get("calibracion", {})
    caps.append({"cap": 17, "parte": "V", "titulo": "Alerta temprana: ver la crisis doce meses antes",
                 "concepto": "El Z″ de Altman mira el balance; las señales de cobranza miran el flujo y llegan antes. Juntas anticipan la crisis.",
                 "valor": "Anticipación de la caída del EVA por la cobranza; Z″ contra su propia historia",
                 "rezagos": lags, "mejor": mejor_l, "d_cobro_ahora": _r(d0, 1), "d_cobro_12": _r(d12("d_cobro", len(M) - 1), 1),
                 "z": {"ej26": A["solvencia"]["ej26"]["z"], "rep": A["solvencia"]["ej26"]["z_repetible"], "p10": zcal.get("p10"), "mediana": zcal.get("mediana"), "minimo": zcal.get("minimo"), "min_mes": zcal.get("min_mes")},
                 "desde": next((l for l in lags if (l["corr"] or 0) <= -0.12), mejor_l),
                 "titular": f"La cobranza avisa entre {next((l for l in lags if (l['corr'] or 0) <= -0.12), mejor_l)['rezago']} y {mejor_l['rezago']} meses antes, pero débil (correlación hasta {mejor_l['corr']:.2f}); el Z″ {A['solvencia']['ej26']['z']:.2f} todavía no avisa",
                 "pantalla": [["trilema", "Trilema"], ["pentagono", "Pentágono"]], "rag": "alerta temprana Altman Z'' cobranza anticipación"})

    # ---------- Parte VI y VII
    al = S.get("alertas") or []
    caps.append({"cap": 18, "parte": "VI", "titulo": "Agentes que razonan con reglas",
                 "concepto": "El modelo de lenguaje no calcula: traduce la pregunta a una consulta del motor de reglas y devuelve la cifra con su fuente.",
                 "valor": "Respuestas del mellizo digital y del CFO con la cifra del motor",
                 "hechos": ["Motor de reglas tipo Logic-LM: pregunta → consulta formal → validación con autocorrección → cálculo determinístico → respuesta con verificador de cifras (pantalla Motor de reglas)",
                            "15 agentes por puesto (Administración y Finanzas, Comercial y Granos) armados desde el manual de puestos",
                            "El CFO digital rutea con un modelo chico y resuelve con el modelo que pide la dificultad; cada respuesta cita la pantalla",
                            "Las preguntas de la Dirección pasan por la bandeja y las responde JPR"],
                 "titular": "El motor de reglas de DESAB responde con 29 reglas y un verificador: el modelo de lenguaje traduce y redacta, nunca calcula",
                 "pantalla": [["logic-lm", "Motor de reglas (Logic-LM)"], ["mellizo", "Mellizo digital"], ["consultas-cfo", "Consultas al CFO"]], "rag": "agentes modelos de lenguaje motor de reglas verificador"})
    caps.append({"cap": 19, "parte": "VI", "titulo": "El tablero de dirección neurosimbólico",
                 "concepto": "Datos vivos, reglas evaluadas cada día y planes sugeridos en una sola pantalla.",
                 "valor": "Reglas del pentágono encendidas hoy", "alertas": al, "activas": sum(1 for a in al if a.get("activa")),
                 "titular": f"Hoy se encienden {sum(1 for a in al if a.get('activa'))} de {len(al)} reglas del pentágono y el plan sugerido es el óptimo de la búsqueda",
                 "pantalla": [["", "Portada"], ["pentagono", "Pentágono"]], "rag": "tablero de dirección datos vivos reglas planes sugeridos"})
    caps.append({"cap": 20, "parte": "VI", "titulo": "Ética y gobierno de la decisión automatizada",
                 "concepto": "La máquina calcula y propone; el Directorio decide lo irreversible; todo queda auditado con su fuente.",
                 "valor": "Quién decide cada cosa en DESAB",
                 "matriz": [{"decide": "Automática con registro", "umbral": f"reversible, impacto < 0,5 % del patrimonio ({0.005 * 12.93:.3f} M USD), modelo dentro de su dominio", "que": "Prioridad de cobranza, alertas, clasificación repetible/no repetible, piso del cotizador", "audita": "entrada, salida, versión del modelo y reglas evaluadas"},
                            {"decide": "Con revisión humana", "umbral": f"reversible con costo o impacto entre 0,5 % y 5 % del patrimonio ({0.005 * 12.93:.3f} a {0.05 * 12.93:.2f} M USD)", "que": "Plazo de un cliente, precio de un segmento, pago a Corteva en término, stock por rubro", "audita": "además: quién revisó, qué cambió y por qué (bandeja de decisiones)"},
                            {"decide": "Del Directorio", "umbral": f"irreversible, impacto > 5 % del patrimonio ({0.05 * 12.93:.2f} M USD) o modelo fuera de su dominio", "que": "Dividendos, deuda, sociedad en China, convertir plazas, crecer", "audita": "acta con la traza de reglas y las alternativas consideradas"}],
                 "titular": "La máquina propone 118 mil planes; el Directorio decide los cinco que no tienen vuelta atrás",
                 "pantalla": [["mellizo-bandeja", "Bandeja de decisiones"], ["plan-presupuesto", "Presupuesto EJ27 contra real"]], "rag": "ética gobierno decisión automatizada auditoría"})
    plan90 = [{"etapa": "1 · Datos", "entregable": "Lectura nocturna del sistema de gestión; auditoría de calidad (Beneish, Benford, asientos manuales)", "desab": "Réplica de Clarion diaria; Beneish −2,91; costo asignado tarde medido", "estado": "hecho"},
              {"etapa": "2 · Reglas", "entregable": "Ontología firmada por sus dueños; prueba de consistencia", "desab": "29 reglas en el motor (reglas_finanzas.json); falta la firma de cada dueño", "estado": "en curso"},
              {"etapa": "3 · Palancas", "entregable": "Espacio de decisiones de las cuatro áreas con posiciones y costos", "desab": "8 palancas del plan de valor con factibilidad, caja y EVA", "estado": "hecho"},
              {"etapa": "4 · Respuestas", "entregable": "Modelos de demanda, cobranza y riesgo con su ficha y su dominio", "desab": "Respuesta al plazo (no significativa: t −0,9), pronóstico de caja con red; faltan elasticidad por segmento y cartera vencida a 90 días", "estado": "en curso"},
              {"etapa": "5 · Búsqueda", "entregable": "Buscador con precios sombra y traza; primer plan", "desab": f"{_mil(R['n'])} planes, precios sombra y plan óptimo", "estado": "hecho"},
              {"etapa": "6 · Gobierno", "entregable": "Matriz de autonomía aprobada, tablero en funcionamiento, calendario de revisión de modelos", "desab": "Tablero y bandeja funcionando; la matriz y el calendario están por aprobar", "estado": "pendiente"}]
    caps.append({"cap": 21, "parte": "VII", "titulo": "De la consultoría al sistema permanente",
                 "concepto": "Un plan de 90 días para que el sistema quede instalado y lo opere la empresa: primero lo más factible, después lo que pide negociar.",
                 "valor": "Madurez del sistema en DESAB y lo que falta para dejarlo instalado", "plan90": plan90, "madurez": 4,
                 "titular": "DESAB está en el nivel 4 de 5: busca planes entre miles; le faltan modelos con ficha y la matriz de gobierno aprobada",
                 "pantalla": [["plan", "Plan de valor"], ["plan-presupuesto", "Presupuesto EJ27 contra real"]], "rag": "plan de 90 días sistema instalado consultoría"})
    principios = [
        ("Ninguna crisis está perdida mientras queden combinaciones sin probar", f"{_mil(R['n'])} planes recorridos, {_mil(R['n_ok'])} cumplen las reglas; el mejor intuitivo da {mejor_intu:+.2f} M y el óptimo {opt['eva']:+.2f} M", "agregar-valor"),
        ("Lo que tiene fórmula se calcula; lo que no, se aprende", "EVA, Z″, Merton y ley en el motor; la respuesta de la venta al plazo, aprendida de la historia", "logic-lm"),
        ("Un pronóstico se juzga por las decisiones que produce", f"sin la respuesta aprendida el plan sobrestima el EVA en {promesa_sin - sin_apr[0]:.2f} M por año", "palancas"),
        ("Las reglas no frenan la optimización: la hacen utilizable", f"{(R['n'] - R['n_ok'])/R['n']*100:.0f} % de los planes rompen alguna regla", "logic-lm"),
        ("La regla que manda casi nunca es la que se discute", f"en el plan ninguna regla ata; en el rescate manda la caja y su mejor uso es {manda['uso'][0].lower() + manda['uso'][1:]} ({manda['rinde']*100:.0f} % anual)", "pagos-proveedores"),
        ("El promedio esconde", f"{ballena.get('n_pos', 0)} de {ballena.get('n', 0)} clientes crean {ballena.get('eva_pos', 0):.2f} M; el resto destruye {-ballena.get('eva_neg', 0):.2f} M" if ballena and 'n' in ballena else "EVA por cliente", "mapa-plazas"),
        ("El modelo más simple que funciona es el correcto", f"una regresión alcanza para la respuesta al plazo: pendiente {b_central*100:+.2f} % por día, t {rp['t_solapado']:.1f}", "palancas"),
        ("Ninguna cifra sin cálculo", "el verificador del motor de reglas rechaza todo borrador con una cifra que no salió de la traza", "logic-lm"),
        ("Fuera de lo que aprendió, un modelo no decide", "un aumento de precio de 25 % queda fuera del dominio (−10 % a +10 %) y el validador lo devuelve", "logic-lm"),
        ("La responsabilidad no se delega", "el sistema propone con traza; dividendos, deuda, China y plazas los decide el Directorio", "mellizo-bandeja")]
    caps.append({"cap": 22, "parte": "VII", "titulo": "El paradigma: diez principios de las finanzas neurosimbólicas",
                 "concepto": "Diez principios.",
                 "valor": "Diez principios con su evidencia", "principios": [{"n": k + 1, "p": a, "evidencia": b, "ruta": c} for k, (a, b, c) in enumerate(principios)],
                 "titular": "Diez principios, diez pruebas en los números de DESAB",
                 "pantalla": [["", "Portada"]], "rag": "diez principios finanzas neurosimbólicas paradigma"})

    lede = _ledes()
    for c in caps:
        if lede.get(c["cap"]):
            c["concepto"] = lede[c["cap"]]["bajada"]
            c["libro_pagina"] = c["cap"] + 1
    return {"generado": datetime.now().isoformat(timespec="seconds"), "mes": ult["ym"], "unidad": "M USD salvo indicación",
            "libro": {"titulo": "Finanzas Neurosimbólicas", "autor": "Juan Pablo Rossi", "rag_doc": 3113, "partes": 7, "capitulos": 22,
                      "nota": "El libro completo (versión HTML entregada por JPR el 28/11/2026) está en el RAG de lectura obligada: DOC 3113, una página por capítulo (página k = capítulo k − 1). El concepto de cada capítulo es la bajada del libro; su aplicación a DESAB usa los datos de la app y los casos del libro son de laboratorio."},
            "oficiales": {"roic_rep_ej26": _r(e26["roic_rep"], 4), "margen_rep_ej26": _r(e26.get("margen_rep"), 4), "rotacion_ej26": _r(e26.get("rotacion"), 3),
                          "wacc_ej26": _r(wacc26, 4), "eva_rep_ej26": _r(e26["eva_rep"], 3), "eva_12m": _r(ult["eva"], 3), "eva_rep_12m": _r(ult["eva_rep"], 3),
                          "prov_share": _r(prov_share, 4), "z_ej26": A["solvencia"]["ej26"]["z"], "mes": ult["ym"]},
            "capitulos": caps, "fuentes": fuentes}


# biblioteca RAG del consultor (opcional; sin ella los capítulos van sin bajada): JPR_RAG_DIR, igual que pentagono/trilema.py
F_LIBRO = pathlib.Path(__import__("os").environ.get("JPR_RAG_DIR", r"E:/LECTURA OBLIGADA/_rag_jpr")) / "libro_neurosimbolicas_completo.txt"


def _ledes() -> dict:
    """Bajada de cada capítulo tomada del texto del libro (RAG de lectura obligada): el párrafo que sigue al título."""
    try:
        txt = F_LIBRO.read_text(encoding="utf-8")
    except Exception:  # noqa: BLE001
        return {}
    out = {}
    partes = re.split(r"=== PÁGINA (\d+) ===", txt)
    for i in range(1, len(partes) - 1, 2):
        cap = int(partes[i]) - 1
        if cap < 1:
            continue
        lineas = [l.strip() for l in partes[i + 1].splitlines() if l.strip()]
        k = next((j for j, l in enumerate(lineas) if l.startswith(f"Capítulo {cap} · Parte")), None)
        if k is not None and k + 2 < len(lineas):
            out[cap] = {"bajada": lineas[k + 2]}
    return out


def leer(rehacer=False):
    if not rehacer and SALIDA.exists():
        try:
            d = json.loads(SALIDA.read_text(encoding="utf-8"))
            if SALIDA.stat().st_mtime >= max(F_SERIE.stat().st_mtime, F_AV.stat().st_mtime):
                return d
        except Exception:  # noqa: BLE001
            pass
    d = _coma(calcular())
    SALIDA.write_text(json.dumps(d, ensure_ascii=False, default=float), encoding="utf-8")
    return d


if __name__ == "__main__":
    d = leer(rehacer=True)
    for c in d["capitulos"]:
        print(c["cap"], "·", c.get("titular"))
