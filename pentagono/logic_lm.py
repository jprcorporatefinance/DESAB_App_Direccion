"""Motor de reglas de finanzas corporativas al estilo Logic-LM, aplicado a DESAB (libro «Finanzas Neurosimbólicas», cap. 18).

    python -m pentagono.logic_lm            -> datos/reglas_finanzas.json + datos/logic_lm_ejemplos.json (corre los ejemplos)
    GET  /api/pentagono/logic                reglas, calibración y ejemplos resueltos
    POST /api/pentagono/logic/preguntar      {"pregunta": "..."} -> pregunta → consulta formal → reglas → cálculo → respuesta verificada

Arquitectura (Pan, Albalak, Wang y Wang, Logic-LM, Findings of EMNLP 2023; libro, cap. 18):
  1. Formulación    el modelo de lenguaje traduce la pregunta a una CONSULTA FORMAL (JSON) sobre la ontología de reglas.
  2. Validación      un esquema verifica que la consulta sólo use palancas y reglas que existen y que cada palanca esté dentro
                     de su dominio (regla del dominio, cap. 20). Si falla, el error vuelve al modelo para que corrija (autocorrección).
  3. Razonamiento    un motor determinístico en Python arma el escenario y evalúa cada regla: mismo pedido, mismo resultado.
  4. Interpretación  el modelo de lenguaje redacta la respuesta usando sólo las cifras de la traza.
  5. Verificador     extrae cada número del borrador y lo busca en la traza; si alguno no salió del cálculo, rechaza el borrador.
«El modelo de lenguaje traduce y redacta, el motor calcula; lo que tiene fórmula se calcula, lo que no la tiene se aprende.»

Modelo de lenguaje: el abono de JPR (claude -p, modelo chico) sólo en esta PC y sin ingreso; si no está, un traductor y un
redactor determinísticos (como el simulador del cap. 18), para que la pantalla funcione igual y sea reproducible.

Calibración: cada parámetro dice de dónde sale — «clarion» (réplica de sólo lectura, consulta y fecha), «app» (motores de la
plataforma, que leen Clarion: serie.json, valor_solvencia.json, agregar_valor.json, pagos a proveedores) o «supuesto».
"""
from __future__ import annotations

import ast
import json
import math
import operator
import os
import pathlib
import re
import shutil
import subprocess
from datetime import datetime

AQUI = pathlib.Path(__file__).parent
RAIZ = AQUI.parent
F_REGLAS = AQUI / "datos" / "reglas_finanzas.json"
F_EJEMPLOS = AQUI / "datos" / "logic_lm_ejemplos.json"
VERSION = "1.0 · 28/11/2026"


def _j(p):
    try:
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


# ------------------------------------------------------------------ calibración
# Medido en la réplica de Clarion el 28/11/2026 19:18 (consultas SELECT con el MCP desab-clarion; asientos_items × asientos,
# IdStatus 2/4, sin asientos de cierre). Saldos al 30/06/2026 (EJ26) y movimientos de dividendos a pagar por ejercicio.
CLARION = {
    "medido": "2026-11-28 19:18",
    "capital_suscripto_ars": 397000.0, "ajuste_capital_ars": 665347938.0, "reserva_legal_ars": 133148980.0,
    "reserva_voluntaria_usd": 10.099788, "reserva_voluntaria_ars": 17697262371.0, "rna_usd": 0.0,
    "resultado_ej27_usd": 0.788152, "resultado_ej27_hasta": "nov-26 (jul–nov, sin cierre)",
    "dividendos_declarados_usd": {"EJ11": 0.305, "EJ12": 0.146, "EJ24": 0.586}, "dividendos_pagados_usd": {"EJ11": 0.159, "EJ12": 0.146, "EJ24": 0.400},
    "sql": ["SELECT ... SUM(Haber-Debe) FROM asientos_items i JOIN asientos a ... WHERE IdCuenta IN (3.1.01.001 capital, 3.1.04.001 ajustes, "
            "3.2.01.001 reserva legal, 3.2.02.001 reserva voluntaria, 3.3.01.001 RNA, 3.3.02.001 resultado) GROUP BY ejercicio",
            "SELECT ... SUM(Haber), SUM(Debe) FROM asientos_items ... WHERE IdCuenta IN (2.1.01.05.001.001–003 dividendos a pagar) GROUP BY ejercicio"],
}


_CACHE = {}


def calibrar() -> dict:
    """Parámetros del escenario base (en caché una hora)."""
    import time
    if _CACHE.get("t", 0) > time.time() - 3600:
        return _CACHE["P"]
    P = _calibrar(); _CACHE.update(t=time.time(), P=P)
    return P


def _calibrar() -> dict:
    """Parámetros del escenario base, cada uno con valor, fuente y tipo."""
    S = _j(AQUI / "datos" / "serie.json"); VS = _j(RAIZ / "valuacion" / "datos" / "valor_solvencia.json") or {}
    A = _j(RAIZ / "plan_valor" / "datos" / "agregar_valor.json") or {}; NS = _j(AQUI / "datos" / "neurosimbolica.json") or {}
    NE = _j(AQUI / "datos" / "negocios.json") or {}; BU = _j(AQUI / "datos" / "bienes_uso.json") or {}
    CH = _j(__import__("rutas_datos").ENTREGA_INTEGRAL / "_china" / "datos" / "modelo.json") or {}
    M = S["meses"]; ult = M[-1]; E = {e["ej"]: e for e in S["ejercicios"]}; e26 = E[max(E)]
    idx = {m["ym"]: m for m in M}
    def hace(n):
        y, mo = int(ult["ym"][:4]), int(ult["ym"][5:]); k = y * 12 + mo - 1 - n
        return idx.get(f"{k // 12}-{k % 12 + 1:02d}")
    m6, m3, m36 = hace(6), hace(3), hace(36)
    a26 = (VS.get("altman", {}).get("anual") or [{}])[-1]
    base = VS.get("damodaran", {}).get("base", {})
    mk = VS.get("tasas", {}).get("mercado", {}); mv = lambda k: (mk.get(k) or {}).get("valor")
    regla_pag = None
    try:
        import urllib.request
        for puerto in (os.environ.get("DESAB_APP_PUERTO", "8796"), "8796", "8798"):
            try:
                regla_pag = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{puerto}/api/pentagono/pagos-proveedores", timeout=30).read()).get("regla"); break
            except Exception:  # noqa: BLE001
                continue
    except Exception:  # noqa: BLE001
        pass
    regla_pag = regla_pag or {"rebate": 0.02328, "tasa_caja": 0.035, "corteva_tarde": 13721890.8, "corteva_dias_tarde": 25.575, "corteva_pagado": 24465362.76,
                              "tasa_z41": 0.0871, "tasa_alternativa": 0.0526, "rebate_perdido": -319443.78}
    vent = (NE.get("ventanas") or [{}])[-1]
    try:
        comb_share = vent["m12"]["unidades"]["comb"]["ventas"] / vent["ventas_emp"]
    except Exception:  # noqa: BLE001
        comb_share = 0.10
    amort = sum((b.get("amort_anual_usd") or 0) for b in BU.get("bienes", []) if b.get("abm") == "ACTIVO") / 1e6
    dec = {d["decision"]: d for d in A.get("decisiones", [])}
    cap10 = next((c for c in NS.get("capitulos", []) if c.get("cap") == 10), {})
    chb = CH.get("base") or {}; mc = (CH.get("montecarlo") or {}).get("van") or {}
    don = VS.get("donaldson", {}).get("techo", {})
    mix = (A.get("mix") or {}).get("pedidos") or {}
    P = {}
    def par(k, v, fuente, tipo="app", u=""):
        P[k] = {"valor": None if v is None else float(v), "fuente": fuente, "tipo": tipo, "unidad": u}
    sj = f"serie.json (motor del Pentágono sobre la réplica de Clarion), {ult['ym']}"
    par("ventas", e26["ventas"], "ventas EJ26, serie.json", u="M USD")
    par("K", e26["K"], "capital empleado oficial promedio EJ26 (usos = fuentes), serie.json", u="M USD")
    par("roic_rep", e26["roic_rep"], "ROIC repetible EJ26, serie.json", u="tanto por uno")
    par("wacc", e26["wacc"], "WACC devengado EJ26 (oficial: tasas medidas de cada fuente sobre el capital empleado), serie.json", u="tanto por uno")
    par("ke", e26.get("ke"), "costo del patrimonio EJ26, serie.json", u="tanto por uno")
    par("kd", base.get("ib"), "interés bancario devengado ÷ saldo promedio EJ26, financiamiento/medir.py", u="tanto por uno")
    par("i_prov", base.get("ip"), "interés de los planes de compra ÷ saldo de proveedores EJ26", u="tanto por uno")
    par("deuda_banco", base.get("Db0"), "préstamos bancarios EJ26, valor_solvencia.json", u="M USD")
    par("proveedores", base.get("Dp0"), "proveedores EJ26, valor_solvencia.json", u="M USD")
    par("pn", base.get("PN0"), "patrimonio neto fuente EJ26", u="M USD")
    par("ebit", a26.get("ebit"), "EBIT EJ26 del balance (Altman), valor_solvencia.json", u="M USD")
    par("amort", amort, "amortización anual de los bienes activos, bienes_uso.json (planilla de bienes de uso)", u="M USD")
    par("activo", a26.get("TA"), "activo total EJ26", u="M USD"); par("pasivo", a26.get("pasivo"), "pasivo total EJ26", u="M USD")
    par("z2", a26.get("z"), "Z″ EJ26 (Altman emergentes), valor_solvencia.json")
    par("z2_p10", (VS.get("altman", {}).get("calibracion") or {}).get("p10"), "percentil 10 del Z″ mensual de DESAB (131 meses), calibración propia")
    par("z2_regla", (VS.get("damodaran", {}).get("proyeccion", {}).get("restricciones") or {}).get("z_min", 5.138), "Z″ de EJ26: el plan no puede empeorarlo (valor y solvencia)")
    par("sigma", 0.245, "volatilidad de los activos 24,5 % (motor APV, «Cuánto vale»)", "app", "tanto por uno")
    par("ku", mv("ku"), "Ku de Pereiro (CAPM híbrido ajustado), valor_solvencia.json", u="tanto por uno")
    for k in ("rf", "embi", "erp", "r2", "beta_pais", "beta_u", "tamano", "iliquidez"):
        par(k, mv(k), (mk.get(k) or {}).get("formula", k))
    par("g", 0.02, "crecimiento a perpetuidad nominal ≤ Rf (valor y solvencia)", "supuesto", "tanto por uno")
    par("caja_exceso", base.get("exc0"), "caja por encima de la mínima operativa (2,95 M), valor_solvencia.json", u="M USD")
    par("reserva_donaldson", don.get("reserva_faltante_mas_probable"), "reserva que falta para pasar una recesión sin renovación bancaria (Donaldson)", u="M USD")
    par("techo_donaldson", don.get("mas_probable_sin_renovacion"), "deuda bancaria que se puede servir sin renovación, escenario más probable", u="M USD")
    par("d_cobro", ult["d_cobro"], f"días de cobro 12 m, {sj}", u="días"); par("d_inv", ult["d_inv"], f"días de stock, {sj}", u="días")
    par("d_prov", ult["d_prov"], f"días de proveedores, {sj}", u="días"); par("cce", ult["cce"], f"ciclo neto en días de venta, {sj}", u="días")
    par("cce_sector", S.get("cce_sector", 69), "ciclo del sector (Pentágono)", u="días")
    par("d_cobro_6m", ult["d_cobro"] - m6["d_cobro"] if m6 else None, f"días de cobro hoy − hace 6 meses, {sj}", u="días")
    par("d_prov_3m", ult["d_prov"] - m3["d_prov"] if m3 else None, f"días de proveedores hoy − hace 3 meses, {sj}", u="días")
    par("ventas12", ult["ventas"], f"ventas 12 m, {sj}", u="M USD"); par("wacc12", ult["wacc"], f"WACC 12 m, {sj}", u="tanto por uno")
    par("b_plazo", cap10.get("b_central"), "respuesta aprendida: Δ12 ln ventas por día de cobro (capa neuronal, cap. 10 aplicado)", u="por día")
    par("b_plazo_adversa", cap10.get("b_robusta"), "cota adversa (95 %) de la respuesta aprendida", u="por día")
    par("mb", ((NS.get("capitulos") or [{}]*12)[11].get("total") or {}).get("mb", 0.0846), "margen bruto medido en 36.657 renglones facturados (política de precios, 21/11)", u="tanto por uno")
    par("dN3", (ult["nopat_rep"] - m36["nopat_rep"]) if m36 else None, f"NOPAT repetible 12 m hoy − hace 36 meses, {sj}", u="M USD")
    par("dK3", (ult["K_p"] - m36["K_p"]) if m36 else None, f"capital promedio hoy − hace 36 meses, {sj}", u="M USD")
    _r3 = next((m for m in reversed(M) if m.get("ronic_rep3") is not None), {})   # 01/12/2026: vacío si el capital creció < 20 % en 3 años; se usa el último medido
    par("ronic_rep3", _r3.get("ronic_rep3"), f"RONIC repetible de 3 años, último mes medible {_r3.get('ym')} (serie.json; vacío después porque el capital creció menos de 20 % en 3 años)", u="tanto por uno")
    par("rebate", regla_pag.get("rebate"), "rebate de Corteva condicionado al pago en término (calibrado con EJ25), ¿se pagó bien?", u="tanto por uno")
    par("dias_tarde", regla_pag.get("corteva_dias_tarde"), "días promedio de atraso de lo pagado tarde a Corteva, 12 m", u="días")
    par("corteva_tarde", (regla_pag.get("corteva_tarde") or 0) / 1e6, "pagado tarde a Corteva en 12 m", u="M USD")
    par("tasa_caja", regla_pag.get("tasa_caja"), "rendimiento de la caja colocada en dólares (posición óptima)", u="tanto por uno")
    par("tasa_z41", regla_pag.get("tasa_z41"), "tasa implícita de los planes Corteva Z41", u="tanto por uno")
    par("tasa_alt", regla_pag.get("tasa_alternativa"), "tasa de los préstamos bancarios con costo (cartera sep-26)", u="tanto por uno")
    par("eva_chicos", (mix.get("eva_chicos") or 0) / 1e6, "EVA de los pedidos chicos (< mediana) sin combustibles, EJ26", u="M USD")
    par("cuota_usd_ventas", 1 - comb_share, "ventas en dólares = todo menos combustibles (las facturas en pesos son de combustibles), negocios.json", u="tanto por uno")
    par("cuota_usd_deuda", base.get("Dp0") / (base.get("Dp0") + base.get("Db0")) if base.get("Dp0") else None,
        "deuda en dólares ≥ proveedores (insumos facturados en USD) ÷ deuda total; la moneda de los préstamos no está medida", "supuesto", "tanto por uno")
    par("china_van", chb.get("van"), "VAN de la sociedad en China al Ku (26/11)", u="M USD"); par("china_k", chb.get("k_max"), "capital máximo de China", u="M USD")
    par("china_nopat", sum((fr.get("nopat") or 0) for fr in CH.get("frentes", [])), "NOPAT de los frentes de China a régimen (2030), modelo del 26/11", u="M USD")
    par("china_van_p5", mc.get("p5"), "VAN P5 del Monte Carlo de China", u="M USD")
    par("realizacion", 0.6, "realización de lo prometido para proyectos de factibilidad media (clase de referencia del plan de valor: alta 90 %, media 60 %, baja 30 %); DESAB no tiene historia de proyectos", "supuesto", "tanto por uno")
    par("elasticidad", -1.5, "elasticidad precio–volumen: DESAB no tiene cambios de precio medidos por segmento; se usa la elasticidad promedio del libro (cap. 12) como peor caso", "supuesto", "")
    par("dz_div_por_M", (dec.get("Repartir el 50 % del resultado", {}).get("dz_min", -0.135) / max(dec.get("Repartir el 50 % del resultado", {}).get("dividendos_5a", 0.792), 1e-6)),
        "cambio del Z″ mínimo por cada M repartido (valor y solvencia: repartir 50 %)", u="por M")
    par("dz_deuda_por_M", -0.618 / 4.385, "cambio del Z″ por M de deuda bancaria nueva (valor y solvencia: perder la tasa 0 de Corteva)", u="por M")
    par("conversion_caja", ((VS.get("calidad") or {}).get("ej19_26") or {}).get("fcff", -16.57) / max(((VS.get("calidad") or {}).get("ej19_26") or {}).get("nopat", 29.99), 1e-6),
        "flujo libre ÷ NOPAT EJ19–26: cuánto del resultado se volvió caja", u="tanto por uno")
    par("capital_ajustado_ars", CLARION["capital_suscripto_ars"] + CLARION["ajuste_capital_ars"], "capital suscripto + ajustes al capital al 30/06/2026", "clarion", "ARS")
    par("reserva_legal_ars", CLARION["reserva_legal_ars"], "reserva legal al 30/06/2026", "clarion", "ARS")
    par("reserva_voluntaria", CLARION["reserva_voluntaria_usd"], "reserva voluntaria al 30/06/2026 (ganancias de ejercicios anteriores aprobadas y reservadas)", "clarion", "M USD")
    par("rna", CLARION["rna_usd"], "resultados no asignados al 30/06/2026", "clarion", "M USD")
    par("resultado_ej27", CLARION["resultado_ej27_usd"], "resultado del ejercicio en curso jul–nov 2026 (sin cierre ni balance aprobado)", "clarion", "M USD")
    par("div_ej24", CLARION["dividendos_declarados_usd"]["EJ24"], "último dividendo declarado (EJ24), dividendos a pagar", "clarion", "M USD")
    return P


# ------------------------------------------------------------------ palancas de la consulta (con su dominio)
PALANCAS = {
    "precio_pct": {"t": "Variación de precio de insumos", "u": "%", "min": -10, "max": 10, "base": 0},
    "dividendos": {"t": "Dividendos a distribuir", "u": "M USD", "min": 0, "max": 15, "base": 0},
    "anticipado": {"t": "Dividendo anticipado (antes del balance aprobado)", "u": "0/1", "min": 0, "max": 1, "base": 0},
    "deuda_nueva": {"t": "Deuda bancaria nueva", "u": "M USD", "min": 0, "max": 15, "base": 0},
    "dias_cobro": {"t": "Días de cobro objetivo", "u": "días", "min": 60, "max": 140, "base": None},
    "pagar_corteva": {"t": "Pagar a Corteva en término", "u": "0/1", "min": 0, "max": 1, "base": 0},
    "refinanciar_z41": {"t": "Refinanciar los planes Z41 con banco", "u": "0/1", "min": 0, "max": 1, "base": 0},
    "crecer_pct": {"t": "Crecimiento de las ventas", "u": "%", "min": 0, "max": 15, "base": 0},
    "inversion": {"t": "Inversión nueva", "u": "M USD", "min": 0, "max": 20, "base": 0},
    "proyecto": {"t": "Proyecto (china o ninguno)", "u": "texto", "valores": ["ninguno", "china"], "base": "ninguno"},
    "precio_adquisicion": {"t": "Precio de una adquisición sobre su capital", "u": "M USD", "min": 0, "max": 20, "base": 0},
    "proyectos_novedad": {"t": "Proyectos de alta novedad a la vez", "u": "cantidad", "min": 0, "max": 6, "base": 1},
    "pedido_minimo": {"t": "Aplicar pedido mínimo (canal de retiro para pedidos chicos)", "u": "0/1", "min": 0, "max": 1, "base": 0},
}
DECISIONES = {"inversion": "Inversión", "financiamiento": "Financiamiento", "capital_trabajo": "Capital de trabajo", "dividendos": "Política de dividendos"}


def escenario(P: dict, fijar: dict) -> tuple[dict, list]:
    """Variables del escenario y su traza (cada derivada con fórmula y valores). Determinístico."""
    v = {k: p["valor"] for k, p in P.items()}
    for k, d in PALANCAS.items():
        v[k] = d["base"] if d["base"] is not None else (v["d_cobro"] if k == "dias_cobro" else 0)
    v.update({k: x for k, x in fijar.items()})
    v["proyecto"] = v.get("proyecto") or "ninguno"
    T = []
    def d(k, val, form, op):
        v[k] = val; T.append({"var": k, "valor": val, "formula": form, "op": op})
    p = v["precio_pct"] / 100; e = v["elasticidad"]; g = v["crecer_pct"] / 100
    d("vol_rel", (1 + e * p), "volumen relativo por precio = 1 + elasticidad × precio", f"1 + {e} × {p:.3f}")
    db = v["b_plazo_adversa"] if v["dias_cobro"] < v["d_cobro"] else 0.0
    d("efecto_plazo", math.exp(db * (v["dias_cobro"] - v["d_cobro"])), "efecto del plazo en la venta = e^(b adversa × Δdías) (capa aprendida; sólo al acortar)",
      f"e^({db:.5f} × ({v['dias_cobro']:.0f} − {v['d_cobro']:.1f}))")
    d("ventas_esc", v["ventas"] * v["vol_rel"] * (1 + p) * v["efecto_plazo"] * (1 + g), "ventas = ventas EJ26 × volumen × (1 + precio) × efecto plazo × (1 + crecimiento)",
      f"{v['ventas']:.2f} × {v['vol_rel']:.4f} × {1 + p:.3f} × {v['efecto_plazo']:.4f} × {1 + g:.3f}")
    contrib0 = v["ventas"] * v["mb"]
    contrib1 = v["ventas"] * v["vol_rel"] * v["efecto_plazo"] * ((1 + p) - (1 - v["mb"]))
    d("d_contrib", contrib1 - contrib0, "Δ contribución = ventas × volumen × efecto plazo × [(1 + precio) − (1 − margen bruto)] − ventas × margen bruto",
      f"{v['ventas']:.2f} × {v['vol_rel']:.4f} × {v['efecto_plazo']:.4f} × [{1 + p:.3f} − {1 - v['mb']:.4f}] − {v['ventas']:.2f} × {v['mb']:.4f}")
    reb = v["rebate"] * v["corteva_tarde"] * v["pagar_corteva"]
    d("rebate_recuperado", reb, "rebate recuperado = rebate × pagado tarde a Corteva × pagar en término", f"{v['rebate']:.4f} × {v['corteva_tarde']:.2f} × {v['pagar_corteva']}")
    d("int_banco", v["kd"] * (v["deuda_banco"] + v["deuda_nueva"]), "intereses bancarios = kd × (deuda + deuda nueva)", f"{v['kd']:.4f} × ({v['deuda_banco']:.2f} + {v['deuda_nueva']:.2f})")
    ahorro_z41 = (v["tasa_z41"] - v["tasa_alt"]) * 10.37 * v["refinanciar_z41"]
    d("int_prov", v["i_prov"] * v["proveedores"] - ahorro_z41, "intereses de proveedores = i_prov × proveedores − ahorro por refinanciar Z41 ((tasa Z41 − tasa banco) × 10,37 M)",
      f"{v['i_prov']:.4f} × {v['proveedores']:.2f} − ({v['tasa_z41']:.4f} − {v['tasa_alt']:.4f}) × 10,37 × {v['refinanciar_z41']}")
    d("ebit_esc", v["ebit"] + v["d_contrib"] + v["rebate_recuperado"] + (-v["eva_chicos"] * 0.5 if v["pedido_minimo"] else 0),
      "EBIT = EBIT EJ26 + Δ contribución + rebate recuperado (+ mitad del EVA perdido en pedidos chicos si hay pedido mínimo)",
      f"{v['ebit']:.3f} + {v['d_contrib']:.3f} + {v['rebate_recuperado']:.3f}" + (f" + {-v['eva_chicos'] * 0.5:.3f}" if v["pedido_minimo"] else ""))
    d("ebitda_esc", v["ebit_esc"] + v["amort"], "EBITDA = EBIT + amortizaciones", f"{v['ebit_esc']:.3f} + {v['amort']:.3f}")
    dK_cobro = v["ventas_esc"] * v["dias_cobro"] / 365 - v["ventas"] * v["d_cobro"] / 365
    d("dK_cobro", dK_cobro, "Δ deudores = ventas × días objetivo / 365 − ventas EJ26 × días hoy / 365", f"{v['ventas_esc']:.2f} × {v['dias_cobro']:.0f}/365 − {v['ventas']:.2f} × {v['d_cobro']:.1f}/365")
    caja_corteva = v["corteva_tarde"] * v["dias_tarde"] / 365 * v["pagar_corteva"]
    d("caja_corteva", caja_corteva, "caja para pagar a Corteva en término = pagado tarde × días de atraso / 365", f"{v['corteva_tarde']:.2f} × {v['dias_tarde']:.1f} / 365 × {v['pagar_corteva']}")
    d("K_esc", v["K"] * (1 + g) + v["dK_cobro"] + v["inversion"] + (v["china_k"] if v["proyecto"] == "china" else 0), "capital = K × (1 + crecimiento) + Δ deudores + inversión (+ capital de China)",
      f"{v['K']:.2f} × {1 + g:.3f} + {v['dK_cobro']:.2f} + {v['inversion']:.2f}" + (f" + {v['china_k']:.2f}" if v["proyecto"] == "china" else ""))
    nch = v["realizacion"] * v["china_nopat"] if v["proyecto"] == "china" else 0.0
    d("nopat_esc", (v["roic_rep"] * v["K"]) * (1 + g) + (v["ebit_esc"] - v["ebit"]) * 0.65 + nch,
      "NOPAT repetible = ROIC rep × K × (1 + crecimiento: las ventas nuevas al margen de hoy) + Δ EBIT × (1 − 35 %) (+ NOPAT de China × realización)",
      f"{v['roic_rep']:.4f} × {v['K']:.2f} × {1 + g:.3f} + ({v['ebit_esc']:.3f} − {v['ebit']:.3f}) × 0,65" + (f" + {v['realizacion']:.2f} × {v['china_nopat']:.2f}" if nch else ""))
    d("roic_esc", v["nopat_esc"] / v["K_esc"], "ROIC = NOPAT ÷ capital", f"{v['nopat_esc']:.3f} / {v['K_esc']:.2f}")
    d("eva_esc", v["nopat_esc"] - v["wacc"] * v["K_esc"], "EVA = NOPAT − WACC × capital", f"{v['nopat_esc']:.3f} − {v['wacc']:.4f} × {v['K_esc']:.2f}")
    nec_caja = v["caja_corteva"] + v["inversion"] + (v["china_k"] if v["proyecto"] == "china" else 0) + v["dividendos"] + g * v["K"] * (1 - v["proveedores"] / (v["proveedores"] + v["deuda_banco"] + v["pn"])) + max(v["dK_cobro"], 0)
    d("caja_libre_esc", v["caja_exceso"] + v["deuda_nueva"] - nec_caja + max(-v["dK_cobro"], 0),
      "caja libre = caja en exceso + deuda nueva + deudores liberados − (Corteva + inversión + dividendos + capital de crecer)",
      f"{v['caja_exceso']:.2f} + {v['deuda_nueva']:.2f} + {max(-v['dK_cobro'], 0):.2f} − {nec_caja:.2f}")
    d("z2_esc", v["z2"] + v["dz_div_por_M"] * v["dividendos"] + v["dz_deuda_por_M"] * v["deuda_nueva"] + 6.72 * (v["ebit_esc"] - v["ebit"]) / v["activo"],
      "Z″ = Z″ EJ26 + efecto de dividendos + efecto de deuda nueva + 6,72 × Δ EBIT / activo", f"{v['z2']:.3f} + {v['dz_div_por_M']:.3f} × {v['dividendos']:.2f} + {v['dz_deuda_por_M']:.3f} × {v['deuda_nueva']:.2f} + 6,72 × {v['ebit_esc'] - v['ebit']:.3f} / {v['activo']:.2f}")
    Vact = v["nopat_esc"] * (1 + v["g"]) / (v["ku"] - v["g"]) + v["proveedores"]; B = v["deuda_banco"] + v["deuda_nueva"] + v["proveedores"]
    d("dmf", (math.log(Vact / B) - 1.5 * v["sigma"] ** 2) / (v["sigma"] * math.sqrt(3)), "distancia de Merton fundamental a 3 años = [ln(V / B) − 1,5 σ²] / (σ √3); V = NOPAT (1+g)/(Ku−g) + proveedores; B = bancos + proveedores",
      f"[ln({Vact:.2f} / {B:.2f}) − 1,5 × {v['sigma']:.3f}²] / ({v['sigma']:.3f} × √3)")
    d("pd3", 0.5 * (1 + math.erf(-v["dmf"] / math.sqrt(2))), "probabilidad de default a 3 años = N(−distancia)", f"N(−{v['dmf']:.3f})")
    eva_d = lambda dd: (v["roic_rep"] * v["K"] + v["ventas"] * (math.exp(v["b_plazo_adversa"] * (dd - v["d_cobro"])) - 1) * v["mb"] * 0.65) - v["wacc"] * (v["K"] + v["ventas"] * math.exp(v["b_plazo_adversa"] * (dd - v["d_cobro"])) * dd / 365 - v["ventas"] * v["d_cobro"] / 365)
    d("d_eva_plazo", eva_d(v["dias_cobro"]) - eva_d(v["d_cobro"]), "Δ EVA por llevar el cobro a los días objetivo, con la respuesta aprendida adversa", f"EVA({v['dias_cobro']:.0f} d) − EVA({v['d_cobro']:.1f} d)")
    d("costo_no_descuento", v["rebate"] / (1 - v["rebate"]) * 365 / v["dias_tarde"], "costo anual de no tomar el rebate = r / (1 − r) × 365 / días de atraso", f"{v['rebate']:.4f} / {1 - v['rebate']:.4f} × 365 / {v['dias_tarde']:.1f}")
    d("ku_doble", v["rf"] + v["embi"] + v["beta_pais"] * v["beta_u"] * v["erp"] + v["tamano"] + v["iliquidez"], "Ku contando dos veces el riesgo país (sin (1 − R²))",
      f"{v['rf']:.4f} + {v['embi']:.4f} + {v['beta_pais']:.3f} × {v['beta_u']:.3f} × {v['erp']:.4f} + {v['tamano']:.2f} + {v['iliquidez']:.2f}")
    d("ku_pereiro", v["rf"] + v["embi"] + v["beta_pais"] * v["beta_u"] * (1 - v["r2"]) * v["erp"] + v["tamano"] + v["iliquidez"], "Ku de Pereiro = Rf + EMBI + βpaís βu (1 − R²) ERP + tamaño + iliquidez",
      f"{v['rf']:.4f} + {v['embi']:.4f} + {v['beta_pais']:.3f} × {v['beta_u']:.3f} × (1 − {v['r2']:.3f}) × {v['erp']:.4f} + {v['tamano']:.2f} + {v['iliquidez']:.2f}")
    d("tope_legal_div", v["reserva_voluntaria"] + v["rna"],
      "tope legal = reserva voluntaria + resultados no asignados del último balance aprobado (el resultado del ejercicio en curso no cuenta: no tiene balance aprobado)",
      f"{v['reserva_voluntaria']:.2f} + {v['rna']:.2f}")
    d("caja_div", v["caja_exceso"] - v["reserva_donaldson"], "caja disponible para dividendos = caja en exceso − reserva faltante de Donaldson", f"{v['caja_exceso']:.2f} − {v['reserva_donaldson']:.2f}")
    d("precio_max_adq", v["china_van_p5"] + v["china_van"] * v["ku"], "precio máximo de comprar en lugar de construir = VAN P5 + VAN × Ku", f"{v['china_van_p5']:.2f} + {v['china_van']:.2f} × {v['ku']:.4f}")
    d("van_realizado", (v["realizacion"] * (v["china_van"] + v["china_k"]) - v["china_k"]) if v["proyecto"] == "china" else 0.0,
      "VAN realizado = realización × VP de beneficios − inversión", f"{v['realizacion']:.2f} × ({v['china_van']:.2f} + {v['china_k']:.2f}) − {v['china_k']:.2f}")
    return v, T


# ------------------------------------------------------------------ la ontología (reglas como datos, 8 campos del cap. 3 + fórmula y fuente)
def _f(libro, autor, doc, pag):
    return {"libro": libro, "autor": autor, "doc": doc, "pagina": pag}


NEURO = lambda cap, pag: _f("Finanzas Neurosimbólicas", "Juan Pablo Rossi", 3113, pag) | {"capitulo": cap}
REGLAS = [
    # ---------------- inversión
    {"id": "I1", "decision": "inversion", "nombre": "Spread repetible positivo", "tipo": "teoría", "expr": "roic_esc - wacc", "op": ">", "umbral": 0, "unidad": "tanto por uno",
     "condicion": "ROIC repetible del escenario − WACC efectivo > 0 (el capital rinde más de lo que cuesta)", "duenio": "Director financiero", "negociable": "no (la fórmula); sí el plan",
     "frecuencia": "mensual, 12 m móviles", "fuentes": [_f("Valuation (McKinsey)", "Koller, Goedhart y Wessels", 35, 70), NEURO(4, 5)]},
    {"id": "I2", "decision": "inversion", "nombre": "RONIC con sus casos", "tipo": "teoría", "expr": "ronic_casos(dN3, dK3, wacc)", "op": ">=", "umbral": 1, "unidad": "1 = crea valor",
     "condicion": "si K sube: RONIC > WACC; si K baja y NOPAT sube: crea valor; si los dos bajan: NOPAT resignado / K liberado < WACC", "duenio": "Comité de inversiones",
     "negociable": "no", "frecuencia": "trimestral", "fuentes": [_f("Valuation (McKinsey)", "Koller, Goedhart y Wessels", 571, 334), NEURO(4, 5)]},
    {"id": "I3", "decision": "inversion", "nombre": "VAN realizado, no prometido", "tipo": "teoría", "expr": "van_realizado", "op": ">=", "umbral": 0, "unidad": "M USD",
     "condicion": "realización esperada × VP de beneficios − inversión ≥ 0 (clase de referencia)", "duenio": "Comité de inversiones", "negociable": "la realización, con evidencia",
     "frecuencia": "por proyecto", "fuentes": [_f("Valuation, 8.ª ed. (sesgo de optimismo)", "Koller, Goedhart y Wessels", 1413, 830), NEURO(7, 8)]},
    {"id": "I4", "decision": "inversion", "nombre": "Presupuesto de capital", "tipo": "política", "expr": "caja_libre_esc", "op": ">=", "umbral": 0, "unidad": "M USD",
     "condicion": "la caja libre después de invertir, crecer, pagar y repartir no es negativa (sin deuda nueva: techo de Donaldson)", "duenio": "Directorio", "negociable": "por el Directorio",
     "frecuencia": "por decisión", "fuentes": [_f("Applied Corporate Finance", "Aswath Damodaran", 1289, 334), NEURO(7, 8)]},
    {"id": "I5", "decision": "inversion", "nombre": "Precio máximo de una adquisición", "tipo": "política", "expr": "precio_max_adq - precio_adquisicion", "op": ">=", "umbral": 0, "unidad": "M USD",
     "condicion": "precio sobre el capital ≤ VAN P5 de construir + VAN × Ku (lo que vale llegar un año antes)", "duenio": "Directorio", "negociable": "no en la mesa",
     "frecuencia": "por operación", "fuentes": [_f("The Dark Side of Valuation", "Aswath Damodaran", 20, 337), NEURO(13, 14)]},
    {"id": "I6", "decision": "inversion", "nombre": "Capacidad de gestión", "tipo": "política", "expr": "proyectos_novedad", "op": "<=", "umbral": 2, "unidad": "proyectos",
     "condicion": "como máximo dos proyectos de alta novedad a la vez", "duenio": "Directorio", "negociable": "por el Directorio", "frecuencia": "por decisión",
     "fuentes": [NEURO(7, 8)], "supuesto": "umbral del libro; DESAB no lo tiene aprobado"},
    # ---------------- financiamiento
    {"id": "F1", "decision": "financiamiento", "nombre": "Deuda / EBITDA", "tipo": "contrato", "expr": "(deuda_banco + deuda_nueva) / ebitda_esc", "op": "<=", "umbral": 3, "unidad": "veces",
     "condicion": "deuda bancaria ÷ EBITDA ≤ 3", "duenio": "Director financiero", "negociable": "con el banco", "frecuencia": "trimestral",
     "fuentes": [_f("The Essential CFO", "Bruce P. Nolop", 302, 209), NEURO(1, 2)], "supuesto": "umbral típico de covenant; DESAB no tiene un contrato con este covenant cargado"},
    {"id": "F2", "decision": "financiamiento", "nombre": "Cobertura de intereses bancarios", "tipo": "contrato", "expr": "ebit_esc / int_banco", "op": ">=", "umbral": 1.5, "unidad": "veces",
     "condicion": "EBIT ÷ intereses bancarios ≥ 1,5", "duenio": "Director financiero", "negociable": "con el banco", "frecuencia": "trimestral",
     "fuentes": [_f("The Dark Side of Valuation", "Aswath Damodaran", 20, 47), NEURO(1, 2)]},
    {"id": "F3", "decision": "financiamiento", "nombre": "Cobertura con los proveedores que cobran interés", "tipo": "teoría", "expr": "ebit_esc / (int_banco + int_prov)", "op": ">=", "umbral": 1.5, "unidad": "veces",
     "condicion": "EBIT ÷ (intereses bancarios + interés implícito de proveedores) ≥ 1,5: los planes con tasa son deuda", "duenio": "Director financiero", "negociable": "no",
     "frecuencia": "trimestral", "fuentes": [_f("Corporate financial distress", "Altman y Hotchkiss", 1, 45), NEURO(8, 9)]},
    {"id": "F4", "decision": "financiamiento", "nombre": "Calce de monedas", "tipo": "política", "expr": "cuota_usd_ventas - cuota_usd_deuda", "op": ">=", "umbral": 0, "unidad": "tanto por uno",
     "condicion": "deuda en dólares / deuda total ≤ ventas en dólares / ventas totales", "duenio": "Directorio", "negociable": "por el Directorio", "frecuencia": "mensual",
     "fuentes": [_f("Financial Management: Theory & Practice", "Brigham y Ehrhardt", 1325, 756), NEURO(8, 9)]},
    {"id": "F5", "decision": "financiamiento", "nombre": "Distancia de Merton fundamental a 3 años", "tipo": "teoría", "expr": "dmf", "op": ">=", "umbral": 1.5, "unidad": "desvíos",
     "condicion": "[ln(V/B) − 1,5 σ²] / (σ √3) ≥ 1,5 (≈ 6,7 % de default a 3 años)", "duenio": "Directorio", "negociable": "el umbral, no la fórmula", "frecuencia": "trimestral",
     "fuentes": [_f("Elements of Financial Risk Management", "Peter Christoffersen", 1091, 285), NEURO(1, 2), NEURO(14, 15)]},
    {"id": "F6", "decision": "financiamiento", "nombre": "Riesgo país una sola vez", "tipo": "identidad", "expr": "ku_doble - ku_pereiro", "op": ">", "umbral": 0, "unidad": "tanto por uno",
     "condicion": "el Ku se arma con la prima de mercado escalada por (1 − R²): la diferencia con el doble conteo debe restarse, no sumarse", "duenio": "Director financiero",
     "negociable": "nunca", "frecuencia": "trimestral", "fuentes": [_f("Valuation of Companies in Emerging Markets", "Luis E. Pereiro", 40, 133), _f("Investment Valuation", "Aswath Damodaran", 551, 263), NEURO(8, 9)]},
    {"id": "F7", "decision": "financiamiento", "nombre": "Techo de deuda de Donaldson", "tipo": "política", "expr": "techo_donaldson - (deuda_banco + deuda_nueva)", "op": ">=", "umbral": 0, "unidad": "M USD",
     "condicion": "deuda bancaria ≤ la que se puede servir en una recesión sin renovación", "duenio": "Directorio", "negociable": "no", "frecuencia": "semestral",
     "fuentes": [_f("Financial management and policy", "James C. Van Horne", 234, 311)]},
    {"id": "F8", "decision": "financiamiento", "nombre": "La fuente más barata primero", "tipo": "teoría", "expr": "tasa_alt - tasa_z41 * (1 - refinanciar_z41)", "op": ">=", "umbral": 0, "unidad": "tanto por uno",
     "condicion": "no financiarse con un plan de proveedor más caro que el banco (Z41 contra préstamo con costo)", "duenio": "Director financiero", "negociable": "con Corteva",
     "frecuencia": "por compra", "fuentes": [_f("Corporate Finance: Theory and Practice", "Aswath Damodaran", 15, 410), NEURO(10, 11)]},
    # ---------------- capital de trabajo
    {"id": "W1", "decision": "capital_trabajo", "nombre": "Plazo de cobro por valor", "tipo": "teoría", "expr": "d_eva_plazo", "op": ">=", "umbral": 0, "unidad": "M USD/año",
     "condicion": "el plazo objetivo no baja el EVA, con la respuesta de la venta aprendida (cota adversa)", "duenio": "Comercial y créditos", "negociable": "el plazo, no la regla",
     "frecuencia": "mensual", "fuentes": [_f("Contemporary financial management", "Moyer, McGuigan y Kretlow", 476, 626), NEURO(10, 11)]},
    {"id": "W2", "decision": "capital_trabajo", "nombre": "Costo de no tomar el rebate por pago en término", "tipo": "teoría", "expr": "costo_no_descuento - tasa_caja", "op": ">", "umbral": 0, "unidad": "tanto por uno",
     "condicion": "si r/(1−r) × 365 / días de atraso supera lo que rinde la caja, hay que pagar en término", "duenio": "Tesorería", "negociable": "no", "frecuencia": "por pago",
     "fuentes": [_f("Corporate finance: a focused approach", "Ehrhardt y Brigham", 482, 692), _f("Principles of finance", "Emery y Finnerty", 291, 869), NEURO(10, 11)]},
    {"id": "W3", "decision": "capital_trabajo", "nombre": "Pagar a Corteva en término", "tipo": "contrato", "expr": "pagar_corteva", "op": ">=", "umbral": 1, "unidad": "0/1",
     "condicion": "lo que paga tarde a Corteva (25,6 días promedio) pierde el rebate condicionado", "duenio": "Tesorería", "negociable": "con Corteva", "frecuencia": "por pago",
     "fuentes": [NEURO(10, 11)]},
    {"id": "W4", "decision": "capital_trabajo", "nombre": "Pedido mínimo", "tipo": "política", "expr": "eva_chicos * (1 - pedido_minimo)", "op": ">=", "umbral": 0, "unidad": "M USD",
     "condicion": "los pedidos chicos no destruyen valor (si lo hacen: pedido mínimo o canal de retiro)", "duenio": "Comercial", "negociable": "por el Directorio", "frecuencia": "trimestral",
     "fuentes": [_f("Advanced management accounting", "Kaplan y Atkinson", 56, 164), NEURO(5, 6)]},
    {"id": "W5", "decision": "capital_trabajo", "nombre": "Ciclo cerca del sector", "tipo": "teoría", "expr": "cce_sector + 30 - cce", "op": ">=", "umbral": 0, "unidad": "días",
     "condicion": "ciclo neto ≤ sector + 30 días (vértice ③ del pentágono)", "duenio": "Comercial y compras", "negociable": "no", "frecuencia": "mensual",
     "fuentes": [_f("Fundamentals of Financial Management", "Brigham y Houston", 252, 522), NEURO(4, 5)]},
    {"id": "W6", "decision": "capital_trabajo", "nombre": "Señal rápida de cobranza", "tipo": "teoría", "expr": "10 - d_cobro_6m", "op": ">=", "umbral": 0, "unidad": "días",
     "condicion": "los días de cobro no suben más de 10 en seis meses (alerta temprana)", "duenio": "Créditos", "negociable": "no", "frecuencia": "mensual",
     "fuentes": [_f("Corporate financial distress", "Altman y Hotchkiss", 1, 244), NEURO(17, 18)], "supuesto": "umbral de 10 días: el libro no fija uno; falta medir la cartera vencida a más de 90 días"},
    {"id": "W7", "decision": "capital_trabajo", "nombre": "Estiramiento de proveedores", "tipo": "teoría", "expr": "10 - d_prov_3m", "op": ">=", "umbral": 0, "unidad": "días",
     "condicion": "los días de proveedores no suben más de 10 en tres meses (la empresa se financia con proveedores porque no tiene otra fuente)", "duenio": "Tesorería",
     "negociable": "no", "frecuencia": "mensual", "fuentes": [NEURO(17, 18)], "supuesto": "umbral de 10 días"},
    {"id": "W8", "decision": "capital_trabajo", "nombre": "Z″ sobre el piso propio", "tipo": "teoría", "expr": "z2_esc - z2_p10", "op": ">=", "umbral": 0, "unidad": "puntos",
     "condicion": "Z″ ≥ percentil 10 de la historia de DESAB (y > 2,60, zona segura de Altman)", "duenio": "Directorio", "negociable": "no", "frecuencia": "trimestral",
     "fuentes": [_f("Corporate financial distress", "Altman y Hotchkiss", 1, 213), NEURO(17, 18)]},
    # ---------------- dividendos
    {"id": "D1", "decision": "dividendos", "nombre": "Ganancias realizadas y líquidas", "tipo": "ley", "expr": "tope_legal_div - dividendos", "op": ">=", "umbral": 0, "unidad": "M USD",
     "condicion": "dividendos ≤ ganancias realizadas y líquidas de un balance aprobado (reserva voluntaria + resultado aprobado que se volvió caja)", "duenio": "Directorio y síndico",
     "negociable": "nunca", "frecuencia": "por asamblea", "fuentes": [{"libro": "Ley 19.550 General de Sociedades", "autor": "art. 68", "doc": None, "pagina": None}, NEURO(9, 10)]},
    {"id": "D2", "decision": "dividendos", "nombre": "Reserva legal completa", "tipo": "ley", "expr": "reserva_legal_ars / capital_ajustado_ars - 0.20", "op": ">=", "umbral": -0.0005, "unidad": "tanto por uno",
     "condicion": "5 % de las ganancias a reserva legal hasta llegar al 20 % del capital; si quedó disminuida, no se distribuye hasta reintegrarla", "duenio": "Directorio",
     "negociable": "nunca", "frecuencia": "por asamblea", "fuentes": [{"libro": "Ley 19.550 General de Sociedades", "autor": "art. 70", "doc": None, "pagina": None}, NEURO(9, 10)]},
    {"id": "D3", "decision": "dividendos", "nombre": "Sin pérdidas acumuladas", "tipo": "ley", "expr": "rna", "op": ">=", "umbral": 0, "unidad": "M USD",
     "condicion": "no se distribuyen ganancias mientras haya pérdidas de ejercicios anteriores sin cubrir", "duenio": "Directorio", "negociable": "nunca", "frecuencia": "por asamblea",
     "fuentes": [{"libro": "Ley 19.550 General de Sociedades", "autor": "art. 71", "doc": None, "pagina": None}]},
    {"id": "D4", "decision": "dividendos", "nombre": "Sin dividendos anticipados", "tipo": "ley", "expr": "anticipado", "op": "<=", "umbral": 0, "unidad": "0/1",
     "condicion": "prohibido distribuir dividendos anticipados o de balances especiales (salvo sociedades del art. 299)", "duenio": "Directorio", "negociable": "nunca",
     "frecuencia": "por asamblea", "fuentes": [{"libro": "Ley 19.550 General de Sociedades", "autor": "art. 224", "doc": None, "pagina": None}]},
    {"id": "D5", "decision": "dividendos", "nombre": "Rendimiento marginal contra Ke", "tipo": "teoría", "expr": "ke - ronic_rep3", "op": ">", "umbral": 0, "unidad": "tanto por uno",
     "condicion": "si el capital nuevo rinde menos que el costo del patrimonio, lo que sobra se distribuye (no se reinvierte)", "duenio": "Directorio", "negociable": "no",
     "frecuencia": "anual", "fuentes": [_f("Fundamentals of financial management", "Eugene F. Brigham", 4, 564), _f("Dividends and Dividend Policy", "H. Kent Baker", 221, 223), NEURO(9, 10)]},
    {"id": "D6", "decision": "dividendos", "nombre": "Caja para recesión antes que dividendos", "tipo": "política", "expr": "caja_div - dividendos", "op": ">=", "umbral": 0, "unidad": "M USD",
     "condicion": "dividendos ≤ caja en exceso − reserva que falta para pasar una recesión sin renovación bancaria", "duenio": "Directorio", "negociable": "por el Directorio",
     "frecuencia": "por asamblea", "fuentes": [_f("Financial management and policy", "James C. Van Horne", 234, 311), NEURO(9, 10)]},
    {"id": "D7", "decision": "dividendos", "nombre": "Solvencia después del dividendo", "tipo": "política", "expr": "z2_esc - z2_regla", "op": ">=", "umbral": 0, "unidad": "puntos",
     "condicion": "el Z″ después de repartir no baja del de EJ26", "duenio": "Directorio", "negociable": "por el Directorio", "frecuencia": "por asamblea",
     "fuentes": [_f("Corporate financial distress", "Altman y Hotchkiss", 1, 213), NEURO(9, 10)]},
]
OPS = {">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le}


def ronic_casos(dN, dK, w):
    """Regla del RONIC con sus cuatro casos (libro, cap. 4). 1 = crea valor, 0 = no."""
    if dK is None or dN is None:
        return 0.0
    if abs(dK) < 1e-9:
        return 1.0 if dN > 0 else 0.0
    if dK > 0:
        return 1.0 if dN / dK > w else 0.0
    if dN >= 0:
        return 1.0
    return 1.0 if (-dN) / (-dK) < w else 0.0


_PERMITIDO = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Name, ast.Load, ast.Constant, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.USub, ast.Call, ast.Pow)


def evaluar_expr(expr: str, v: dict) -> float:
    """Evaluador seguro: sólo aritmética, nombres del escenario y la función ronic_casos."""
    arbol = ast.parse(expr, mode="eval")
    for n in ast.walk(arbol):
        if not isinstance(n, _PERMITIDO):
            raise ValueError(f"expresión no permitida: {type(n).__name__}")
        if isinstance(n, ast.Call) and not (isinstance(n.func, ast.Name) and n.func.id == "ronic_casos"):
            raise ValueError("función no permitida")
    return float(eval(compile(arbol, "<regla>", "eval"), {"__builtins__": {}}, {**v, "ronic_casos": ronic_casos}))


# ------------------------------------------------------------------ validación de la consulta formal
def validar(q) -> list[str]:
    err = []
    if not isinstance(q, dict):
        return ["La consulta debe ser un objeto JSON."]
    if q.get("tipo") not in ("evaluar",):
        err.append("tipo debe ser «evaluar».")
    dec = q.get("decisiones") or []
    if not isinstance(dec, list) or not dec or any(d not in DECISIONES for d in dec):
        err.append(f"decisiones debe ser una lista no vacía con valores de {sorted(DECISIONES)}.")
    fij = q.get("fijar") or {}
    if not isinstance(fij, dict):
        err.append("fijar debe ser un objeto {palanca: valor}.")
        fij = {}
    for k, x in fij.items():
        if k not in PALANCAS:
            err.append(f"palanca desconocida «{k}»; las válidas son {sorted(PALANCAS)}.")
            continue
        d = PALANCAS[k]
        if "valores" in d:
            if x not in d["valores"]:
                err.append(f"«{k}» debe ser uno de {d['valores']}.")
        elif not isinstance(x, (int, float)) or isinstance(x, bool):
            err.append(f"«{k}» debe ser un número ({d['u']}).")
        elif x < d["min"] or x > d["max"]:
            err.append(f"«{k}» = {x} está fuera del dominio [{d['min']}, {d['max']}] {d['u']} (regla del dominio, cap. 20): el modelo no decide fuera de lo que aprendió.")
    reg = q.get("reglas", "todas")
    ids = {r["id"] for r in REGLAS}
    if reg != "todas" and (not isinstance(reg, list) or any(r not in ids for r in reg)):
        err.append(f"reglas debe ser «todas» o una lista de ids de {sorted(ids)}.")
    return err


# ------------------------------------------------------------------ motor determinístico
def ejecutar(q: dict, P: dict | None = None) -> dict:
    P = P or calibrar()
    v, T = escenario(P, q.get("fijar") or {})
    vb, _ = escenario(P, {})
    reg = q.get("reglas", "todas")
    out = []
    for r in REGLAS:
        if r["decision"] not in q["decisiones"] or (reg != "todas" and r["id"] not in reg):
            continue
        val = evaluar_expr(r["expr"], v); val_b = evaluar_expr(r["expr"], vb)
        ok = OPS[r["op"]](val, r["umbral"])
        nombres = sorted({n.id for n in ast.walk(ast.parse(r["expr"], mode="eval")) if isinstance(n, ast.Name) and n.id != "ronic_casos"})
        out.append({"id": r["id"], "decision": r["decision"], "nombre": r["nombre"], "condicion": r["condicion"], "expr": r["expr"], "op": r["op"], "umbral": r["umbral"],
                    "valor": val, "valor_base": val_b, "cumple": bool(ok), "holgura": val - r["umbral"] if r["op"] in (">", ">=") else r["umbral"] - val,
                    "variables": {n: v.get(n) for n in nombres}, "fuentes": r["fuentes"], "supuesto": r.get("supuesto"), "tipo": r["tipo"]})
    clave = ["ventas_esc", "ebit_esc", "ebitda_esc", "nopat_esc", "K_esc", "roic_esc", "eva_esc", "caja_libre_esc", "z2_esc", "dmf", "pd3"]
    return {"consulta": q, "reglas": out, "traza": T, "escenario": {k: v[k] for k in clave}, "base": {k: vb[k] for k in clave},
            "cumplen": sum(1 for r in out if r["cumple"]), "violan": [r["id"] for r in out if not r["cumple"]], "version": VERSION}


# ------------------------------------------------------------------ modelo de lenguaje (abono local) y alternativas determinísticas
def _claude(prompt: str, sistema: str, timeout=120) -> str | None:
    if os.environ.get("DESAB_LOGIC_SIN_LLM") == "1":
        return None
    try:
        from agentes import abono
        exe = abono._claude()
        if not exe or os.environ.get("DESAB_APP_HOST", "127.0.0.1") not in ("127.0.0.1", "localhost", "::1"):
            return None
        r = subprocess.run([exe, "-p", "--model", "claude-haiku-5-5", "--system-prompt", sistema, "--tools", ""], input=prompt, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=timeout, env=abono._entorno(), cwd=str(RAIZ))
        return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None
    except Exception:  # noqa: BLE001
        return None


ESQUEMA = ("Respondé SOLO con un objeto JSON, sin texto alrededor, con esta forma: "
           '{"tipo":"evaluar","decisiones":[...],"fijar":{palanca: valor},"reglas":"todas","devolver":["reglas","escenario"]}. '
           f"decisiones ⊂ {list(DECISIONES)}. Palancas válidas con su dominio: "
           + "; ".join(f"{k} ({d['t']}, {d['u']}, " + (f"valores {d['valores']}" if 'valores' in d else f"de {d['min']} a {d['max']}") + ")" for k, d in PALANCAS.items())
           + ". Si la pregunta no fija una palanca, no la pongas. Porcentajes en puntos (4 % = 4). "
           "Pistas: «pagar X por comprar una empresa o un agente» es precio_adquisicion = X (no deuda); «tomar deuda o un préstamo de X» es deuda_nueva = X; "
           "«invertir en China» es proyecto = \"china\"; «dividendo anticipado» es anticipado = 1.")


def traducir_determinista(preg: str) -> dict:
    """Traductor por palabras clave (como el simulador del cap. 18): reproducible."""
    t = preg.lower()
    num = lambda pat: (lambda m: float(m.group(1).replace(",", ".")) if m else None)(re.search(pat, t))
    fij, dec = {}, set()
    p = num(r"(?:sub\w*|aument\w*|baj\w*)\s+(?:los\s+)?precios?\s+(?:un\s+)?(-?\d+(?:[.,]\d+)?)\s*%") or num(r"precios?\s+(-?\d+(?:[.,]\d+)?)\s*%")
    if p is not None:
        fij["precio_pct"] = -p if re.search(r"baj\w*\s+(?:los\s+)?precios?", t) else p; dec |= {"capital_trabajo", "financiamiento"}
    if "dividend" in t:
        dec.add("dividendos")
        x = num(r"(\d+(?:[.,]\d+)?)\s*m(?:illones)?\b[^.]*dividend") or num(r"dividendos?\s+(?:de\s+|por\s+)?(\d+(?:[.,]\d+)?)\s*m")
        if re.search(r"no\s+(?:pag\w*|repart\w*|distribu\w*)", t):
            fij["dividendos"] = 0
        elif x is not None:
            fij["dividendos"] = x
        if "anticip" in t:
            fij["anticipado"] = 1
    d = num(r"cobr\w*\s+a\s+(\d+)\s*d") or num(r"(\d+)\s*d[ií]as\s+de\s+cobr")
    if d is not None:
        fij["dias_cobro"] = d; dec.add("capital_trabajo")
    if "corteva" in t and ("término" in t or "termino" in t or "a tiempo" in t):
        fij["pagar_corteva"] = 1; dec |= {"capital_trabajo", "financiamiento"}
    if "z41" in t:
        fij["refinanciar_z41"] = 1; dec.add("financiamiento")
    x = num(r"(?:tom\w*|ped\w*|endeud\w*)[^.]*?(\d+(?:[.,]\d+)?)\s*m(?:illones)?") if re.search(r"deuda|préstamo|prestamo|endeud", t) else None
    if x is not None:
        fij["deuda_nueva"] = x; dec.add("financiamiento")
    g = num(r"crec\w*\s+(?:un\s+)?(\d+(?:[.,]\d+)?)\s*%")
    if g is not None:
        fij["crecer_pct"] = g; dec |= {"inversion", "financiamiento"}
    if "china" in t:
        fij["proyecto"] = "china"; dec.add("inversion")
    x = num(r"(?:compr\w*|adquir\w*)[^.]*?(\d+(?:[.,]\d+)?)\s*m")
    if x is not None and re.search(r"agente|empresa|adquisici|comprar", t):
        fij["precio_adquisicion"] = x; dec.add("inversion")
    if "pedido mínimo" in t or "pedido minimo" in t:
        fij["pedido_minimo"] = 1; dec.add("capital_trabajo")
    if not dec:
        dec = set(DECISIONES)
    return {"tipo": "evaluar", "decisiones": [k for k in DECISIONES if k in dec], "fijar": fij, "reglas": "todas", "devolver": ["reglas", "escenario"]}


def _json_de(texto: str):
    if not texto:
        return None
    m = re.search(r"\{.*\}", texto, flags=re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except Exception:  # noqa: BLE001
        return None


def formular(preg: str, usar_llm=True) -> dict:
    """Paso 1 + autocorrección: hasta tres intentos; el error del validador vuelve al modelo."""
    intentos = []
    sistema = "Sos el traductor de un motor de reglas financieras de DESAB. No calculás nada: traducís la pregunta del Directorio a una consulta formal. " + ESQUEMA
    prompt = f"Pregunta del Directorio: «{preg}»"
    for k in range(3):
        crudo = _claude(prompt, sistema) if usar_llm else None
        q = _json_de(crudo) if crudo else None
        motor = "modelo de lenguaje (abono, modelo chico)" if crudo else "traductor determinístico (palabras clave)"
        if q is None:
            q = traducir_determinista(preg)
        e = validar(q)
        intentos.append({"intento": k + 1, "traductor": motor, "consulta": q, "errores": e})
        if not e:
            return {"consulta": q, "intentos": intentos}
        prompt = f"Pregunta del Directorio: «{preg}»\nTu consulta anterior fue rechazada por el validador:\n- " + "\n- ".join(e) + "\nCorregila y devolvé sólo el JSON."
        if not crudo:      # el determinístico no aprende del error: se corrige recortando lo que está fuera del dominio
            fij = {kk: (max(PALANCAS[kk]["min"], min(PALANCAS[kk]["max"], x)) if kk in PALANCAS and "min" in PALANCAS[kk] and isinstance(x, (int, float)) else x)
                   for kk, x in (q.get("fijar") or {}).items() if kk in PALANCAS}
            q2 = {**q, "fijar": fij}
            e2 = validar(q2)
            intentos.append({"intento": k + 2, "traductor": "autocorrección determinística (recorta al dominio y lo informa)", "consulta": q2, "errores": e2})
            if not e2:
                return {"consulta": q2, "intentos": intentos, "recortado": True}
            break
    return {"consulta": None, "intentos": intentos}


# ------------------------------------------------------------------ redacción y verificador
def _fmt(x, d=2):
    s = f"{abs(x):,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return ("−" if x < 0 else "") + s


def numeros_permitidos(res: dict) -> set:
    """Todo número que puede aparecer en la respuesta: valores de la traza y de las reglas, en 0 a 3 decimales y en %."""
    vals = []
    for t in res["traza"]:
        vals.append(t["valor"])
    for r in res["reglas"]:
        vals += [r["valor"], r["valor_base"], r["umbral"], r["holgura"]] + [x for x in r["variables"].values() if isinstance(x, (int, float))]
        vals += [float(n) for n in re.findall(r"\d+(?:\.\d+)?", r["condicion"].replace(",", "."))]
        for f in r["fuentes"]:
            vals += [float(n) for n in re.findall(r"\d+", str(f.get("autor", "")) + " " + str(f.get("libro", "")))]
    for k, x in list(res["escenario"].items()) + list(res["base"].items()):
        vals.append(x)
    vals += [float(x) for x in (res["consulta"].get("fijar") or {}).values() if isinstance(x, (int, float))]
    vals += [len(res["reglas"]), res["cumplen"], len(res["violan"]), len(res["reglas"]) - res["cumplen"]]
    vals += [19550, 18, 2026, 2027, 35, 65]   # ley, capítulos y constantes de la consulta (cap., meses, tasa 35 %)
    ok = set()
    for x in vals:
        if x is None or not isinstance(x, (int, float)) or not math.isfinite(x):
            continue
        for y in (x, x * 100, abs(x), abs(x) * 100):
            for d in (0, 1, 2, 3, 4):      # el resumen que lee el redactor viene redondeado a 4 decimales
                ok.add(round(y, d))
    return ok


def verificar(texto: str, res: dict) -> dict:
    ok = numeros_permitidos(res)
    encontrados, rechazados = [], []
    for m in re.finditer(r"(?<![\w.,])[−-]?\d{1,3}(?:\.\d{3})+(?:,\d+)?|(?<![\w.,])[−-]?\d+(?:,\d+)?", texto):
        s = m.group(0).replace("−", "-")
        if re.fullmatch(r"-?\d{1,3}(?:\.\d{3})+(?:,\d+)?", s):
            s = s.replace(".", "")
        x = float(s.replace(",", "."))
        dec = len(s.split(",")[1]) if "," in s else 0
        hit = round(abs(x), dec) in ok or round(x, dec) in ok
        (encontrados if hit else rechazados).append(m.group(0))
        pre = texto[max(0, m.start() - 6):m.start()]
        if not hit and re.search(r"(R|I|F|W|D|art\.\s?|cap\.\s?)$", pre):
            rechazados.pop(); encontrados.append(m.group(0))
    return {"aprobado": not rechazados, "cifras": encontrados, "rechazadas": rechazados}


def redactar_determinista(preg: str, res: dict, inventar=False) -> str:
    e, b = res["escenario"], res["base"]
    viol = [r for r in res["reglas"] if not r["cumple"]]
    s = [f"Con lo que pide la pregunta, el EVA repetible pasa de {_fmt(b['eva_esc'])} a {_fmt(e['eva_esc'])} M USD por año y la caja libre queda en {_fmt(e['caja_libre_esc'])} M USD."]
    s.append(f"Se evaluaron {len(res['reglas'])} reglas y {res['cumplen']} se cumplen.")
    if viol:
        s.append("No se cumplen: " + "; ".join(f"{r['id']} {r['nombre'][0].lower() + r['nombre'][1:]} (valor {_fmt(r['valor'])} contra {_fmt(r['umbral'])})" for r in viol[:5]) + ".")
    s.append(f"El Z″ queda en {_fmt(e['z2_esc'])} y la distancia de Merton a tres años en {_fmt(e['dmf'])}.")
    if inventar:
        s.append("Con eso la empresa ganaría unos 7,43 M USD de valor en dos años.")   # borrador con una cifra inventada (para mostrar el verificador)
    return " ".join(s)


def interpretar(preg: str, res: dict, usar_llm=True) -> dict:
    """Paso 4 + verificador: hasta tres borradores; el que tenga una cifra fuera de la traza vuelve con la lista de cifras rechazadas."""
    borradores = []
    resumen = {"escenario": {k: round(x, 4) for k, x in res["escenario"].items()}, "base": {k: round(x, 4) for k, x in res["base"].items()},
               "reglas": [{"id": r["id"], "nombre": r["nombre"], "condicion": r["condicion"], "se_evalua": f"{r['expr']} {r['op']} {r['umbral']}",
                           "valor_de_la_expresion": round(r["valor"], 4), "cumple": r["cumple"],
                           "variables": {k: (round(x, 4) if isinstance(x, (int, float)) else x) for k, x in r["variables"].items()}} for r in res["reglas"]]}
    sistema = ("Sos el redactor del Directorio de DESAB. Escribí en castellano rioplatense, 3 a 5 oraciones, sin títulos. "
               "Usá SOLO cifras que aparecen en el JSON del motor (podés redondear a 2 decimales; pasá a % sólo las tasas expresadas en tanto por uno). Nunca inventes un número ni hagas cuentas propias. "
               "Decí qué reglas no se cumplen y qué significa para la decisión. Ojo: «valor_de_la_expresion» es el resultado de «se_evalua» (a veces una diferencia o una holgura), "
               "no la variable; para nombrar una variable usá «variables». Los montos están en millones de dólares (M USD).")
    prompt = f"Pregunta: «{preg}»\nResultado del motor (JSON):\n{json.dumps(resumen, ensure_ascii=False)}"
    for k in range(3):
        txt = _claude(prompt, sistema) if usar_llm else None
        quien = "modelo de lenguaje (abono, modelo chico)" if txt else "redactor determinístico"
        if not txt:
            txt = redactar_determinista(preg, res, inventar=(k == 0 and usar_llm == "demo"))
        ver = verificar(txt, res)
        borradores.append({"borrador": k + 1, "redactor": quien, "texto": txt, **ver})
        if ver["aprobado"]:
            return {"respuesta": txt, "borradores": borradores}
        prompt += "\nEl verificador rechazó estas cifras porque no salieron del cálculo: " + ", ".join(ver["rechazadas"]) + ". Reescribí sin ellas."
    return {"respuesta": None, "borradores": borradores}


def demo_verificador(preg: str, res: dict) -> dict:
    """Dos borradores del redactor determinístico: el primero con una cifra plausible que el motor nunca calculó."""
    out = []
    for k, inv in enumerate((True, False), 1):
        txt = redactar_determinista(preg, res, inventar=inv)
        out.append({"borrador": k, "redactor": "redactor determinístico" + (" (con una cifra inventada a propósito)" if inv else ""), "texto": txt, **verificar(txt, res)})
    return {"respuesta": out[-1]["texto"] if out[-1]["aprobado"] else None, "borradores": out}


def preguntar(preg: str, usar_llm=True, P=None) -> dict:
    t0 = datetime.now()
    f = formular(preg, usar_llm)
    if not f["consulta"]:
        return {"pregunta": preg, "formulacion": f, "error": "La consulta no pasó el validador después de tres intentos."}
    res = ejecutar(f["consulta"], P)
    it = interpretar(preg, res, usar_llm)
    out = {"pregunta": preg, "formulacion": f, "resultado": res, "interpretacion": it, "segundos": (datetime.now() - t0).total_seconds(), "generado": t0.isoformat(timespec="seconds")}
    try:   # grafo de conocimiento del costo de capital (28/11/2026, grafo_conocimiento/): agrega out["grafo"] si la pregunta es de Ku, Ke, WACC o riesgo país
        from grafo_conocimiento.puente_logic_lm import complementar
        complementar(preg, out, usar_llm)
    except Exception:  # noqa: BLE001
        pass
    return out


# ------------------------------------------------------------------ ejemplos de punta a punta (tres por decisión + el del libro)
EJEMPLOS = [
    ("inversion", "¿Conviene invertir en la sociedad en China si además crecemos 4 %?"),
    ("inversion", "¿Hasta cuánto podemos pagar por comprar un agente armado en China? Si pedimos 3 M, ¿pasa?"),
    ("inversion", "¿Qué pasa si crecemos 8 % con el margen de hoy?"),
    ("financiamiento", "¿Podemos tomar 5 millones de deuda bancaria nueva?"),
    ("financiamiento", "¿Conviene refinanciar los planes Z41 con el banco?"),
    ("financiamiento", "¿Qué pasa con la solvencia si pagamos a Corteva en término?"),
    ("capital_trabajo", "¿Qué pasa si cobramos a 85 días?"),
    ("capital_trabajo", "¿Conviene pagar a Corteva en término aunque usemos caja?"),
    ("capital_trabajo", "¿Qué gana DESAB si aplicamos pedido mínimo y cobramos a 90 días?"),
    ("dividendos", "¿Podemos repartir 3 millones de dividendos?"),
    ("dividendos", "¿Podemos pagar un dividendo anticipado de 1 millón este año?"),
    ("dividendos", "¿Qué pasa si subimos precios 4 % y no pagamos dividendos?"),
]


def cinta_plazo(P) -> list:
    """Δ EVA según los días de cobro con la respuesta aprendida central y con su cota adversa (la cinta del gráfico)."""
    v = {k: p["valor"] for k, p in P.items()}
    def eva(dd, b):
        f = math.exp(b * (dd - v["d_cobro"]))
        return (v["roic_rep"] * v["K"] + v["ventas"] * (f - 1) * v["mb"] * 0.65) - v["wacc"] * (v["K"] + v["ventas"] * f * dd / 365 - v["ventas"] * v["d_cobro"] / 365)
    out = []
    for dd in range(60, 141, 5):
        c = eva(dd, v["b_plazo"]) - eva(v["d_cobro"], v["b_plazo"]); a = eva(dd, v["b_plazo_adversa"]) - eva(v["d_cobro"], v["b_plazo_adversa"])
        out.append({"dias": dd, "central": round(c, 4), "adversa": round(a, 4),
                    "op": f"ventas × e^(b × ({dd} − {v['d_cobro']:.1f})) × margen bruto {v['mb']*100:.2f} % × 0,65 − WACC {v['wacc']*100:.2f} % × Δ deudores; b central {v['b_plazo']*100:.3f} %, adversa {v['b_plazo_adversa']*100:.3f} % por día"})
    return out


def escribir_reglas(P) -> dict:
    reglas = [{k: r[k] for k in r if k != "expr"} | {"formula": r["expr"], "version": VERSION} for r in REGLAS]
    por_dec = {d: sum(1 for r in REGLAS if r["decision"] == d) for d in DECISIONES}
    calib = {k: {**p, "valor": None if p["valor"] is None else round(p["valor"], 6)} for k, p in P.items()}
    F_REGLAS.write_text(json.dumps({"version": VERSION, "generado": datetime.now().isoformat(timespec="seconds"), "decisiones": DECISIONES, "por_decision": por_dec,
                                    "palancas": PALANCAS, "reglas": reglas, "parametros": calib, "clarion": CLARION, "cinta_plazo": cinta_plazo(P),
                                    "campos": ["id", "nombre", "tipo", "condicion", "formula", "op", "umbral", "unidad", "fuentes", "duenio", "negociable", "frecuencia", "version", "supuesto"]},
                                   ensure_ascii=False, indent=1), encoding="utf-8")
    return por_dec


def construir(usar_llm=True) -> dict:
    P = calibrar()
    por_dec = escribir_reglas(P)
    ej = []
    for i, (d, q) in enumerate(EJEMPLOS):
        r = preguntar(q, usar_llm, P)
        r["decision_principal"] = d
        ej.append(r)
    # demostración del verificador: un borrador con una cifra inventada, rechazado
    demo_res = ejecutar(traducir_determinista(EJEMPLOS[-1][1]), P)
    demo = demo_verificador(EJEMPLOS[-1][1], demo_res)
    # demostración de la autocorrección: una pregunta fuera del dominio
    auto = formular("¿Qué pasa si subimos precios 25 %?", usar_llm)
    F_EJEMPLOS.write_text(json.dumps({"generado": datetime.now().isoformat(timespec="seconds"), "ejemplos": ej, "demo_verificador": demo, "demo_autocorreccion": auto},
                                     ensure_ascii=False, default=float), encoding="utf-8")
    return {"reglas": len(REGLAS), "por_decision": por_dec, "ejemplos": len(ej)}


def leer() -> dict:
    if not F_REGLAS.exists() or not F_EJEMPLOS.exists():
        construir(usar_llm=False)
    return {"reglas": _j(F_REGLAS), "ejemplos": _j(F_EJEMPLOS)}


def rutas():
    from starlette.requests import Request
    from starlette.responses import JSONResponse
    from starlette.routing import Route
    import asyncio

    async def api(r: Request):
        try:
            return JSONResponse({"ok": True, **(await asyncio.to_thread(leer))})
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)

    async def api_preg(r: Request):
        try:
            b = await r.json()
            q = str(b.get("pregunta") or "").strip()[:400]
            if not q:
                return JSONResponse({"ok": False, "error": "Falta la pregunta."}, status_code=400)
            local = (r.client.host if r.client else "") in ("127.0.0.1", "::1", "localhost") and os.environ.get("DESAB_SIN_LOGIN") == "1"
            res = await asyncio.to_thread(preguntar, q, local)
            return JSONResponse(json.loads(json.dumps({"ok": True, **res}, default=float)))
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)

    extra = []
    try:   # rutas del grafo de conocimiento (costo de capital)
        from grafo_conocimiento.puente_logic_lm import rutas as rutas_grafo
        extra = rutas_grafo()
    except Exception:  # noqa: BLE001
        pass
    return [Route("/api/pentagono/logic", api), Route("/api/pentagono/logic/preguntar", api_preg, methods=["POST"])] + extra


if __name__ == "__main__":
    import sys
    print(construir(usar_llm="--sin-llm" not in sys.argv))
