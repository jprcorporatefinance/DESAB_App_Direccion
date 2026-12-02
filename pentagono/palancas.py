"""Método de las palancas del ROIC repetible: por qué hubo ejercicios que crearon valor sin la macro y cómo repetirlo.

Uso:
    python -m pentagono.palancas                     # mes de referencia = último de la serie del pentágono
    python -m pentagono.palancas --mes 2026-10
    python -m pentagono.palancas --refrescar-cheques # vuelve a medir los cheques diferidos en la réplica (sólo SELECT)
    python -m pentagono.palancas --sin-pdf

Salida: pentagono/datos/palancas.json y pentagono/informes/metodo_palancas_AAAA-MM.html (+ .pdf).

Método (cada paso con su fórmula; el documento lo explica para la Dirección):
  1. Capital: el empleado oficial (capital_empleado.py). Desde el 01/12/2026 los plazos salen de pentagono/credito_clientes.py (crédito a
     clientes con cheques por vencer; «caja» = caja operativa y otros, neto de proveedores sin costo y cheques endosados). Antes Ke = K + cheques.
     Hasta EJ21 el productor pagaba con cheques diferidos a 190–210 días: ese crédito no está en «deudores» y, sin
     sumarlo, el capital de esos años queda subestimado y su ROIC inflado.
  2. ROIC repetible = margen repetible × rotación.
     margen = (1 − t) × Σ causa repetible ÷ ventas; rotación = ventas ÷ Ke = 365 ÷ días de capital.
     días de capital = días de crédito económico + días de stock + días de bienes de uso + días de caja operativa (sobre ventas).
  3. Atribución exacta entre dos períodos (punto medio, sin residuo):
     ΔROIC = Δmargen × rotación media + margen medio × Δrotación;
     Δmargen se abre por causa: (1 − t) × Δ(causa ÷ ventas); Δrotación por plazo: −365 × Δdías ÷ (D0 × D1).
  4. Meta por palanca = el cuartil favorable de la propia historia EJ14–EJ26 (lo que DESAB ya hizo en, al menos, un
     ejercicio de cada cuatro), nunca peor que hoy. Camino: la mitad de la brecha en EJ27 y la totalidad en EJ28, con
     las ventas de los 12 meses de referencia (el crecimiento es otra decisión: sólo si el RONIC supera al WACC).
  5. Valor de cada palanca: ΔEVA = ΔNOPAT − WACC × ΔKe, con el WACC del mes de referencia.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys

import numpy as np
import pandas as pd

AQUI = pathlib.Path(__file__).parent
RAIZ = AQUI.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from pentagono import guia as G  # noqa: E402  (formato, gráficos SVG y PDF compartidos con la guía de exposición)
from pentagono.motor import BI  # noqa: E402

SERIE = AQUI / "datos" / "serie.json"
CHEQUES = AQUI / "datos" / "cheques_cartera.csv"
SALIDA_JSON = AQUI / "datos" / "palancas.json"
EJ_DESDE, EJ_HASTA = 2014, 2026          # ejercicios completos con capital confiable (base desde jun-13)
CUARTIL = 0.25                            # la meta es lo que DESAB logró en uno de cada cuatro ejercicios

CAUSAS = ["Margen insumos a reposición", "Margen granos", "Servicios y bonificaciones", "Estructura (TC real de EJ26)", "Financiación de proveedores"]
CORTO = {"Margen insumos a reposición": "Margen de insumos", "Margen granos": "Margen de granos", "Servicios y bonificaciones": "Servicios y bonificaciones",
         "Estructura (TC real de EJ26)": "Estructura", "Financiación de proveedores": "Financiación de proveedores"}
PLAZOS = ["credito", "stock", "bienes_uso", "caja"]
PLAZO_N = {"credito": "Días de crédito al cliente", "stock": "Días de stock", "bienes_uso": "Días de bienes de uso", "caja": "Días de caja y otros, neto de proveedores sin costo"}
AREA = {"Margen insumos a reposición": "Comercial y precios (cotizador con piso a reposición)",
        "Margen granos": "Granos (comisión y servicios de acopio)",
        "Servicios y bonificaciones": "Compras (rebates y planes con proveedores) y servicios cobrados",
        "Estructura (TC real de EJ26)": "Administración y Dirección (estructura y automatización)",
        "Financiación de proveedores": "Compras y Tesorería (plazo con proveedores)",
        "credito": "Créditos y cobranzas (plazo, cheques y mora)",
        "stock": "Compras y logística (reposición por campaña)",
        "bienes_uso": "Dirección (inversiones)", "caja": "Tesorería"}
# plazos que una política mueve; la caja operativa es un mes de estructura y los bienes de uso, inversiones aprobadas aparte
PLAZO_PALANCA = {"credito": True, "stock": True, "bienes_uso": False, "caja": False}

SQL_CHEQUES = """WITH RECURSIVE c(f) AS (SELECT DATE('2012-06-30') UNION ALL SELECT LAST_DAY(DATE_ADD(f, INTERVAL 1 MONTH)) FROM c WHERE f < '{hasta}')
SELECT DATE_FORMAT(c.f,'%Y-%m') ym, SUM(CASE WHEN v.ImporteM2>0 THEN v.ImporteM2 ELSE 0 END)/1e6 usd, SUM(CASE WHEN v.ImporteM2>0 THEN 0 ELSE v.ImporteM1 END)/1e6 ars
FROM c LEFT JOIN valores v ON v.IdFormaDePago='CH3' AND v.IdCliente>0 AND v.IdStatus<>0 AND v.Fecha_Alta<=c.f AND v.Fecha_Vence>c.f
  AND v.Fecha_Alta>=DATE_SUB(c.f, INTERVAL 2 YEAR)
GROUP BY c.f ORDER BY c.f"""


# ------------------------------------------------------------------ datos
def ej_de(ym: str) -> int:
    return int(ym[:4]) + (1 if int(ym[5:7]) >= 7 else 0)


def cheques(refrescar: bool, hasta: str) -> pd.Series:
    """Stock de cheques de clientes no vencidos al cierre de cada mes, en M USD (los cheques en pesos al dólar BNA del mes)."""
    if refrescar or not CHEQUES.exists():
        from estados import erp
        r = erp.consultar(SQL_CHEQUES.format(hasta=hasta + "-01"))
        C = pd.DataFrame(r["filas"], columns=r["columnas"]).astype({"usd": float, "ars": float})
        M = pd.read_csv(BI / "metricas" / "metricas_mensuales.csv", sep=";").set_index("mes")
        C["tc"] = C.ym.map(M.tc_referencia)
        C["ch"] = C.usd + (C.ars / C.tc).fillna(0)
        C.to_csv(CHEQUES, index=False)
    C = pd.read_csv(CHEQUES).set_index("ym")
    return C.ch


def fila(m: dict, ch12: float, t: float) -> dict:
    """Un período de 12 meses (cierre de ejercicio o mes de referencia) con margen, plazos y ROIC repetible sobre capital económico."""
    S, c = m["ventas"], m["causas12"]
    # 01/12/2026: el capital es el empleado oficial (K usos, que ya trae los cheques en cartera); antes se le sumaban otra vez todos los
    # cheques por vencer (cartera contada dos veces y los endosados sin su contrapartida en proveedores). Las partes salen de
    # pentagono/credito_clientes.py: crédito comparable (cuenta corriente + cheques por vencer), y el resto neto de lo que financian
    # proveedores sin costo y cheques endosados. ch12 queda como dato: cheques endosados o descontados por vencer (fuera de balance).
    from pentagono import credito_clientes as CC
    pc = CC.promedio12(m["ym"])
    Ke = m["K_p"]
    if pc is None:
        d = {"credito": m["deudores_p"] / S * 365, "stock": m["inventario_p"] / S * 365, "bienes_uso": m["bienes_uso_p"] / S * 365}
    else:
        ch12 = pc["fuera_balance"]
        d = {"credito": pc["credito"] / S * 365, "stock": pc["inventario"] / S * 365, "bienes_uso": pc["bienes_uso"] / S * 365}
    d["caja"] = Ke / S * 365 - sum(d.values())
    marg = {k: c[k] / S for k in CAUSAS}
    nopat = sum(c[k] for k in CAUSAS) * (1 - t)
    return {"ym": m["ym"], "ej": m["ej"], "ventas": S, "cmv": m["cmv"], "K": m["K_p"], "cheques": ch12, "Ke": Ke, "causas": {k: c[k] for k in CAUSAS},
            "margen": marg, "margen_rep": sum(marg.values()) * (1 - t), "dias": d, "dias_K": sum(d.values()), "stock_cmv": m["inventario_p"] / m["cmv"] * 365,
            "rotacion": S / Ke, "nopat_rep": nopat, "roic_rep": nopat / Ke, "roic_rep_contable": m["roic_rep"], "wacc": m["wacc"],
            "eva_rep": nopat - m["wacc"] * Ke, "spread": nopat / Ke - m["wacc"]}


def atribuir(a: dict, b: dict, t: float) -> dict:
    """ΔROIC repetible de a → b, exacto: margen por causa y rotación por plazo (punto medio)."""
    r0, r1, m0, m1 = a["rotacion"], b["rotacion"], a["margen_rep"], b["margen_rep"]
    D0, D1 = a["dias_K"], b["dias_K"]
    out = {k: (1 - t) * (b["margen"][k] - a["margen"][k]) * (r0 + r1) / 2 for k in CAUSAS}
    out.update({p: (m0 + m1) / 2 * (-365 * (b["dias"][p] - a["dias"][p]) / (D0 * D1)) for p in PLAZOS})
    out["_control"] = b["roic_rep"] - a["roic_rep"] - sum(out.values())
    return out


def calcular(ref: str | None = None, refrescar: bool = False) -> dict:
    d = json.loads(SERIE.read_text(encoding="utf-8"))
    t = d["t"]
    meses = {m["ym"]: m for m in d["meses"]}
    ref = ref or d.get("ultimo_presentable") or d["ultimo"]   # 01/12/2026: último mes presentable, como las cifras oficiales
    ch = cheques(refrescar, d["ultimo"]).reindex(list(meses)).fillna(0.0).rolling(12).mean()
    ejs = [fila(meses[f"{e}-06"], float(ch[f"{e}-06"]), t) for e in range(EJ_DESDE, EJ_HASTA + 1)]
    hoy = fila(meses[ref], float(ch[ref]), t)
    buenos = [e for e in ejs if e["spread"] > 0]
    # referencia de los ejercicios buenos: promedio simple de sus márgenes y plazos (cada ejercicio pesa igual)
    prom = lambda xs, f: float(np.mean([f(x) for x in xs]))
    if buenos:
        ref_b = {"margen": {k: prom(buenos, lambda x: x["margen"][k]) for k in CAUSAS}, "dias": {p: prom(buenos, lambda x: x["dias"][p]) for p in PLAZOS}}
        ref_b["margen_rep"] = sum(ref_b["margen"].values()) * (1 - t)
        ref_b["dias_K"] = sum(ref_b["dias"].values())
        ref_b["rotacion"] = 365 / ref_b["dias_K"]
        ref_b["roic_rep"] = ref_b["margen_rep"] * ref_b["rotacion"]
        ref_b["wacc"] = prom(buenos, lambda x: x["wacc"])
        gap = atribuir(hoy, ref_b, t)
    else:
        ref_b, gap = None, {}
    por_bueno = {e["ej"]: atribuir(hoy, e, t) for e in buenos}

    # metas de margen: el TOTAL va al cuartil favorable de la historia (nunca peor que hoy). Las causas no se eligen por
    # separado (combinar el mejor año de cada una da un margen que DESAB nunca tuvo): granos no se cuenta por encima de su
    # mediana, estructura y financiación de proveedores quedan como hoy, y lo que falte lo cubren insumos y servicios en
    # proporción a lo que cada una está debajo de su propia mediana (nunca por encima de su cuartil favorable).
    tot = lambda f: sum(f["margen"].values())
    med = {k: float(np.median([e["margen"][k] for e in ejs])) for k in CAUSAS}
    q75 = {k: float(np.quantile([e["margen"][k] for e in ejs], 1 - CUARTIL)) for k in CAUSAS}
    meta_tot = max(tot(hoy), float(np.quantile([tot(e) for e in ejs], 1 - CUARTIL)))
    meta_m = dict(hoy["margen"])
    meta_m["Margen granos"] = min(hoy["margen"]["Margen granos"], med["Margen granos"])
    falta = meta_tot - sum(meta_m.values())
    llenan = ["Margen insumos a reposición", "Servicios y bonificaciones"]
    hueco = {k: max(0.0, med[k] - hoy["margen"][k]) for k in llenan}
    if falta > 0:
        base = sum(hueco.values()) or len(llenan)
        for k in llenan:
            meta_m[k] = min(q75[k], hoy["margen"][k] + falta * ((hueco[k] / base) if sum(hueco.values()) else 1 / len(llenan)))
    meta_d = {}
    for p in PLAZOS:
        if PLAZO_PALANCA[p]:
            q = float(np.quantile([e["dias"][p] for e in ejs], CUARTIL))
            meta_d[p] = min(q, hoy["dias"][p])
        else:
            meta_d[p] = hoy["dias"][p]
    S, W = hoy["ventas"], hoy["wacc"]

    def escenario(frac: float) -> dict:
        mg = {k: hoy["margen"][k] + frac * (meta_m[k] - hoy["margen"][k]) for k in CAUSAS}
        di = {p: hoy["dias"][p] + frac * (meta_d[p] - hoy["dias"][p]) for p in PLAZOS}
        nop = sum(mg.values()) * S * (1 - t)
        Ke = sum(di.values()) * S / 365
        return {"margen": mg, "dias": di, "margen_rep": sum(mg.values()) * (1 - t), "dias_K": sum(di.values()), "rotacion": S / Ke, "nopat_rep": nop, "Ke": Ke,
                "roic_rep": nop / Ke, "wacc": W, "eva_rep": nop - W * Ke, "spread": nop / Ke - W, "ventas": S}

    plan = {"EJ27": escenario(0.5), "EJ28": escenario(1.0)}
    # valor de cada palanca por separado, llevada a su meta y con el resto como hoy (ΔEVA = ΔNOPAT − WACC × ΔKe)
    valor = []
    for k in CAUSAS:
        dn = (meta_m[k] - hoy["margen"][k]) * S * (1 - t)
        valor.append({"palanca": k, "nombre": CORTO[k], "tipo": "margen", "hoy": hoy["margen"][k], "meta": meta_m[k], "d_nopat": dn, "d_Ke": 0.0, "d_eva": dn, "area": AREA[k]})
    for p in PLAZOS:
        dK = (meta_d[p] - hoy["dias"][p]) * S / 365
        valor.append({"palanca": p, "nombre": PLAZO_N[p], "tipo": "plazo", "hoy": hoy["dias"][p], "meta": meta_d[p], "d_nopat": 0.0, "d_Ke": dK, "d_eva": -W * dK, "area": AREA[p],
                      "mueve": PLAZO_PALANCA[p]})
    # sensibilidades unitarias: un punto de margen sobre ventas y diez días de capital
    sens = {"punto_margen": 0.01 * S * (1 - t), "diez_dias_K": 10 * S / 365, "diez_dias_eva": W * 10 * S / 365}
    sens["dias_equivalentes_a_un_punto"] = sens["punto_margen"] / (W * S / 365)
    # con el margen de hoy, cuántos días de capital igualan el WACC (ROIC = margen × 365 ÷ días)
    sens["dias_equilibrio"] = hoy["margen_rep"] * 365 / W if W > 0 else None

    return {"mediana": {"margen": med, "dias": {p: float(np.median([e["dias"][p] for e in ejs])) for p in PLAZOS}}, "meta_margen_total": meta_tot,"generado": dt.datetime.now().isoformat(timespec="seconds"), "ref": ref, "t": t, "unidad": "M USD", "cuartil": CUARTIL,
            "ejercicios": ejs, "hoy": hoy, "buenos": [e["ej"] for e in buenos], "ref_buenos": ref_b, "brecha": gap, "brecha_por_ejercicio": por_bueno,
            "metas": {"margen": meta_m, "dias": meta_d}, "plan": plan, "valor": valor, "sensibilidad": sens}


# ------------------------------------------------------------------ documento
mu, pc, pp, esc = G.mu, G.pc, G.pp, G.esc
AZUL, AZUL2, AZUL3, GRIS, GRIS2, VERDE, ROJO = G.AZUL, G.AZUL2, G.AZUL3, G.GRIS, G.GRIS2, G.VERDE, G.ROJO
COL_C = {"Margen insumos a reposición": AZUL, "Margen granos": AZUL3, "Servicios y bonificaciones": AZUL2, "Estructura (TC real de EJ26)": GRIS, "Financiación de proveedores": VERDE}
COL_P = {"credito": AZUL, "stock": AZUL2, "bienes_uso": AZUL3, "caja": GRIS2}


def dd(v, d=0):
    return G._n(v, d) + " días"


def ejl(e: int) -> str:
    return "EJ" + str(e)[2:]


def armar(R: dict) -> str:
    t, h, E = R["t"], R["hoy"], R["ejercicios"]
    refl = G.mes_l(R["ref"])
    per = f"12 meses a {refl}"
    buenos = R["buenos"]
    bt = " y ".join(ejl(e) for e in buenos) if buenos else "ninguno"
    rb, P = R["ref_buenos"], R["plan"]
    cats = [ejl(e["ej"]) for e in E] + ["12m " + G.mes_c(R["ref"])]
    filas = E + [h]
    sec = []

    # 0. tesis
    by = {e["ej"]: e for e in E}
    gap = R["brecha"]
    top = sorted(((k, v) for k, v in gap.items() if not k.startswith("_")), key=lambda x: -abs(x[1]))[:3]
    nom = lambda k: CORTO.get(k, PLAZO_N.get(k, k))
    tesis = f"""<section class="cap tesis"><div class="sobre">En una página</div><h2>Qué hizo DESAB cuando creó valor sin ayuda de la macro</h2><ol>
<li><b>Sólo dos ejercicios crearon valor con el negocio repetible: {bt}.</b> Medido sobre el capital económico (incluye los cheques diferidos de clientes), el ROIC repetible fue {", ".join(f"{pc(by[e]['roic_rep'])} en {ejl(e)} contra un WACC de {pc(by[e]['wacc'])}" for e in buenos)}. En los {len(E) - len(buenos)} ejercicios restantes de EJ14 a EJ26, el resultado repetible no alcanzó a pagar el capital.</li>
<li><b>Hoy ({per}) el ROIC repetible es {pc(h['roic_rep'])} contra un WACC de {pc(h['wacc'])}</b>: spread {pp(h['spread'])}, EVA repetible {mu(h['eva_rep'])}. La brecha contra los ejercicios buenos es de {pp(rb['roic_rep'] - h['roic_rep'])} de ROIC.</li>
<li><b>La diferencia no está en el margen, está en el capital.</b> El margen repetible de hoy ({pc(h['margen_rep'], 2)} de las ventas, después de impuesto) ya es el de los ejercicios buenos ({pc(rb['margen_rep'], 2)}). Lo que cambió es cuánto capital hace falta para vender: ellos inmovilizaban {dd(rb['dias_K'])} de ventas y el capital giraba {G._n(rb['rotacion'], 2)} veces por año; hoy son {dd(h['dias_K'])} y {G._n(h['rotacion'], 2)} veces. Casi todo es crédito al cliente: {dd(rb['dias']['credito'])} entonces, {dd(h['dias']['credito'])} hoy.</li>
<li><b>El margen se compone distinto y tiene un riesgo.</b> Los ejercicios buenos tenían más margen de insumos ({pc(rb['margen']['Margen insumos a reposición'], 1)} de las ventas antes de impuesto; hoy {pc(h['margen']['Margen insumos a reposición'], 1)}) y más servicios y bonificaciones ({pc(rb['margen']['Servicios y bonificaciones'], 1)}; hoy {pc(h['margen']['Servicios y bonificaciones'], 1)}), con una estructura más pesada. Hoy la estructura es la más liviana de la serie ({pc(-h['margen']['Estructura (TC real de EJ26)'], 1)}), pero el margen se sostiene con granos en {pc(h['margen']['Margen granos'], 1)} de las ventas, cuando su mediana es {pc(R['mediana']['margen']['Margen granos'], 1)}. Si granos vuelve a lo normal, insumos y servicios tienen que recuperar lo que falte.</li>
<li><b>Con el margen de hoy, {dd(R['sensibilidad']['dias_equilibrio'])} de capital igualan el WACC</b>: {dd(h['dias_K'] - R['sensibilidad']['dias_equilibrio'])} menos que hoy. Un punto de margen vale lo que {G._n(R['sensibilidad']['dias_equivalentes_a_un_punto'], 0)} días de capital; diez días menos liberan {mu(R['sensibilidad']['diez_dias_K'])} de capital y suman {mu(R['sensibilidad']['diez_dias_eva'])} de EVA por año.</li>
<li><b>Meta:</b> sostener el margen sin depender de granos y llevar crédito y stock al cuartil favorable de la propia historia (lo que DESAB ya logró en uno de cada cuatro ejercicios). Con las ventas de hoy, el ROIC repetible pasa a {pc(P['EJ27']['roic_rep'])} en EJ27 y a {pc(P['EJ28']['roic_rep'])} en EJ28, y el EVA repetible a {mu(P['EJ27']['eva_rep'])} y {mu(P['EJ28']['eva_rep'])} por año. Se liberan {mu(h['Ke'] - P['EJ28']['Ke'], 1)} de capital.</li>
</ol><p class="nota">Montos en M USD al dólar BNA; flujos de 12 meses al cierre de cada ejercicio (junio) y saldos promedio de esos 12 meses. Tasa de impuesto {pc(t, 0)}. Fuente: serie del pentágono del valor (réplica del ERP) y cheques de clientes de la réplica, a {G.mes_l(R['ref'])}.</p></section>"""
    sec.append(("tesis", "En una página", tesis))

    # 1. corrección del capital
    tabla_k = G.tabla(["Ejercicio", "Capital contable", "Cheques de clientes", "Capital económico", "ROIC rep. contable", "ROIC rep. económico", "WACC"],
                      [[ejl(e["ej"]), G._n(e["K"], 1), G._n(e["cheques"], 1), G._n(e["Ke"], 1), pc(e["roic_rep_contable"]), pc(e["roic_rep"]), pc(e["wacc"])] for e in E] +
                      [["12m " + G.mes_c(R["ref"]), G._n(h["K"], 1), G._n(h["cheques"], 1), G._n(h["Ke"], 1), pc(h["roic_rep_contable"]), pc(h["roic_rep"]), pc(h["wacc"])]])
    g1 = G.svg_lineas(cats, [("ROIC rep. económico", [f["roic_rep"] * 100 for f in filas], AZUL, False), ("ROIC rep. contable", [f["roic_rep_contable"] * 100 for f in filas], GRIS, True),
                             ("WACC", [f["wacc"] * 100 for f in filas], ROJO, True)], fmt=lambda v: G._n(v, 1) + " %", etiq_cada=2)
    sec.append(("capital", "Paso 1 · El capital correcto", f"""<section class="cap" id="capital"><div class="sobre">Paso 1 · Medir bien</div><h2>El capital tiene que incluir el crédito en cheques</h2>
<p class="lead">Hasta EJ21 el productor pagaba con cheques diferidos a 190–210 días. Al recibir el cheque se cancela la cuenta corriente, así que ese crédito sale de «deudores» aunque DESAB lo siga financiando (en cartera, endosado al proveedor o descontado en el banco). Sin sumarlo, el capital de esos años queda subestimado y su ROIC, inflado: por eso las cuentas viejas mostraban 8 a 13 días de cobro.</p>
<p><b>Fórmula.</b> Capital económico = deudores + cheques de clientes no vencidos + inventario + bienes de uso + un mes de estructura (promedios de 12 meses). <b>Interpretación:</b> todo el dinero que DESAB tiene puesto en la operación, lo financie quien lo financie.</p>
<figure>{g1}{G.leyenda([("ROIC repetible sobre capital económico", AZUL), ("ROIC repetible sobre capital contable", GRIS), ("WACC", ROJO)])}<figcaption class="pie">ROIC repetible y WACC · % anual · 12 meses al cierre de cada ejercicio (junio) y 12 meses a {refl}.</figcaption></figure>
{tabla_k}<p class="nota">M USD, promedio de 12 meses. Cheques medidos en la réplica (tabla de valores, forma de pago cheque, no vencidos al cierre de cada mes); los cheques en pesos, al dólar BNA del mes. Con el capital económico, el ROIC repetible supera al WACC sólo en {bt}.</p></section>"""))

    # 2. descomposición
    g2 = G.svg_barras(cats, [(CORTO[k], [f["margen"][k] * 100 for f in filas], COL_C[k]) for k in CAUSAS], linea=("Margen repetible antes de impuesto", [sum(f["margen"].values()) * 100 for f in filas], ROJO),
                      fmt=lambda v: G._n(v, 1) + " %")
    g3 = G.svg_barras(cats, [(PLAZO_N[p], [f["dias"][p] for f in filas], COL_P[p]) for p in PLAZOS], fmt=lambda v: G._n(v, 0))
    tab_m = G.tabla(["Ejercicio"] + [CORTO[k] for k in CAUSAS] + ["Margen rep. (después de imp.)", "Rotación", "ROIC rep."],
                    [[ejl(f["ej"]) if f is not h else "12m " + G.mes_c(R["ref"])] + [pc(f["margen"][k], 2) for k in CAUSAS] + [pc(f["margen_rep"], 2), G._n(f["rotacion"], 2), pc(f["roic_rep"])] for f in filas])
    tab_d = G.tabla(["Ejercicio"] + [PLAZO_N[p] for p in PLAZOS] + ["Días de capital", "Stock (días de CMV)"],
                    [[ejl(f["ej"]) if f is not h else "12m " + G.mes_c(R["ref"])] + [G._n(f["dias"][p], 0) for p in PLAZOS] + [G._n(f["dias_K"], 0), G._n(f["stock_cmv"], 0)] for f in filas])
    sec.append(("descomp", "Paso 2 · Margen por rotación", f"""<section class="cap" id="descomp"><div class="sobre">Paso 2 · Descomponer</div><h2>ROIC repetible = margen repetible × rotación del capital</h2>
<p><b>Fórmula.</b> ROIC repetible = [(1 − t) × Σ causas repetibles ÷ ventas] × [ventas ÷ capital económico]. La rotación es 365 ÷ días de capital, y los días de capital son la suma de crédito, stock, bienes de uso y caja operativa, todos sobre ventas. <b>Interpretación:</b> cuánto queda de cada dólar vendido y cuántas veces por año da la vuelta cada dólar invertido.</p>
<h3 class="h3b">Margen repetible por causa (% de las ventas, antes de impuesto)</h3>
<figure>{g2}{G.leyenda([(CORTO[k], COL_C[k]) for k in CAUSAS] + [("Margen repetible total", ROJO)])}<figcaption class="pie">% de las ventas de 12 meses al cierre de cada ejercicio. La estructura resta (va hacia abajo); la línea punteada es la suma.</figcaption></figure>
{tab_m}
<h3 class="h3b">Días de capital (sobre ventas)</h3>
<figure>{g3}{G.leyenda([(PLAZO_N[p], COL_P[p]) for p in PLAZOS])}<figcaption class="pie">Días de ventas inmovilizados en cada componente del capital económico · promedio de 12 meses.</figcaption></figure>
{tab_d}<p class="nota">Días de crédito = (deudores + cheques no vencidos) ÷ ventas × 365. Días de stock sobre ventas para que sumen con el resto; la última columna los muestra sobre CMV, como los lee Compras.</p></section>"""))

    # 3. palancas de los ejercicios buenos
    if rb:
        pasos = [("ROIC rep. hoy", h["roic_rep"] * 100, True)] + [(nom(k), v * 100, False) for k, v in gap.items() if not k.startswith("_") and abs(v) > 0.0005] + \
                [("ROIC rep. ejercicios buenos", rb["roic_rep"] * 100, True)]
        ks = [k for k, v in gap.items() if not k.startswith("_") and abs(v) > 0.0005]
        nm = sum(1 for k in ks if k in CAUSAS)
        sM, sK = sum(gap[k] for k in CAUSAS), sum(gap[k] for k in PLAZOS)
        g4 = G.svg_cascada(pasos, fmt=lambda v: G._n(v, 1), llaves=[
            nm and (1, nm, f"Margen {pp(sM)}", "se compensa" if abs(sM) < 0.005 else ("falta margen" if sM > 0 else "sobra margen")),
            len(ks) > nm and (nm + 1, len(ks), f"Capital {pp(sK)}", "acá está la brecha" if sK > 0 else "el capital no es el problema")])
        filas_g = []
        for k in CAUSAS + PLAZOS:
            es_m = k in CAUSAS
            hv = h["margen"][k] if es_m else h["dias"][k]
            bv = [by[e]["margen"][k] if es_m else by[e]["dias"][k] for e in buenos]
            filas_g.append([nom(k), pc(hv, 2) if es_m else G._n(hv, 0)] + [pc(v, 2) if es_m else G._n(v, 0) for v in bv] +
                           [pp(gap[k])] + [pp(R["brecha_por_ejercicio"][e][k]) for e in buenos])
        tab_g = G.tabla(["Palanca", f"Hoy ({G.mes_c(R['ref'])})"] + [ejl(e) for e in buenos] + ["Aporte a la brecha (prom.)"] + [f"Aporte vs {ejl(e)}" for e in buenos], filas_g)
        lectura = []
        for e in buenos:
            x = by[e]
            fuertes = sorted(CAUSAS, key=lambda k: -(x["margen"][k] - np.median([y["margen"][k] for y in E])))[:2]
            lectura.append(f"<li><b>{ejl(e)}</b>: ROIC repetible {pc(x['roic_rep'])} = margen {pc(x['margen_rep'], 2)} × rotación {G._n(x['rotacion'], 2)}. "
                           f"Lo que lo distinguió de la mediana histórica: {', '.join(f'{CORTO[k].lower()} {pc(x['margen'][k], 2)} (mediana {pc(float(np.median([y['margen'][k] for y in E])), 2)})' for k in fuertes)}; "
                           f"{dd(x['dias_K'])} de capital (mediana {dd(float(np.median([y['dias_K'] for y in E])))}), con {dd(x['dias']['credito'])} de crédito y {dd(x['dias']['stock'])} de stock.</li>")
        sec.append(("palancas", "Paso 3 · Las palancas de los ejercicios buenos", f"""<section class="cap" id="palancas"><div class="sobre">Paso 3 · Atribuir</div><h2>Qué separó a {bt} de hoy</h2>
<ul>{''.join(lectura)}</ul>
<p><b>Fórmula de la atribución (exacta, sin residuo).</b> ΔROIC = Δmargen × rotación media + margen medio × Δrotación. El margen se abre por causa, (1 − t) × Δ(causa ÷ ventas), y la rotación por plazo, −365 × Δdías ÷ (días₀ × días₁). <b>Interpretación:</b> cuántos puntos de ROIC aporta cada palanca para pasar de hoy al nivel de los ejercicios buenos; la suma da exactamente la brecha (control {pp(gap['_control'], 4)}).</p>
<figure>{g4}<figcaption class="pie">Puente del ROIC repetible: hoy ({per}) → promedio de {bt} · puntos porcentuales de ROIC. Azul claro suma, rojo claro resta.</figcaption></figure>
{tab_g}<p class="nota">Márgenes en % de las ventas antes de impuesto; plazos en días de ventas. «Ejercicios buenos» = promedio simple de {bt}. Aporte en puntos de ROIC repetible: positivo es lo que hoy falta y esos ejercicios tenían.</p>
<div class="bl decir"><h3>Qué decir</h3><p>DESAB creó valor sin la macro cuando vendía con el mismo margen que hoy pero con mucho menos capital: cobraba en {dd(rb['dias']['credito'])} y no en {dd(h['dias']['credito'])}. Ninguno de esos ejercicios fue de grandes ventas: fue de plazos cortos, buen margen de insumos y servicios y bonificaciones cobrados.</p></div>
<div class="bl preg"><h3>Si preguntan</h3><p><b>¿EJ16 no fue un año de granos?</b> En parte: el margen de granos fue de {pc(by.get(2016, h)['margen']['Margen granos'], 2)} de las ventas, muy por encima de lo habitual. Por eso la meta no cuenta con granos por encima de su mediana: no se le pide que repita un año excepcional, y hoy está otra vez en un nivel así ({pc(h['margen']['Margen granos'], 2)}).<br><b>¿La estructura no era más liviana antes?</b> No: medida al dólar real de EJ26, hoy es de {pc(-h['margen']['Estructura (TC real de EJ26)'], 2)} de las ventas, la más baja de la serie. La diferencia no está en el gasto.</p></div></section>"""))

    # 4. metas y camino
    V = R["valor"]
    filas_v = [[v["nombre"], v["area"], (pc(v["hoy"], 2) if v["tipo"] == "margen" else G._n(v["hoy"], 0)), (pc(v["meta"], 2) if v["tipo"] == "margen" else G._n(v["meta"], 0)),
                G._n(v["d_nopat"], 2), G._n(v["d_Ke"], 1), G._n(v["d_eva"], 2), "Cliente"] for v in V if v["tipo"] == "margen" or v.get("mueve")]
    tab_v = G.tabla(["Palanca", "Área que la mueve", "Hoy", "Meta", "ΔNOPAT", "ΔCapital", "ΔEVA", "Responsable"], filas_v)
    pas = [("EVA rep. hoy", h["eva_rep"], True)] + [(v["nombre"], v["d_eva"], False) for v in V if abs(v["d_eva"]) > 0.005] + [("EVA rep. meta EJ28", P["EJ28"]["eva_rep"], True)]
    ve = [v for v in V if abs(v["d_eva"]) > 0.005]
    ne = sum(1 for v in ve if v["tipo"] == "margen")
    g5 = G.svg_cascada(pas, fmt=lambda v: G._n(v, 2), llaves=[
        ne and (1, ne, f"Margen {mu(sum(v['d_eva'] for v in ve if v['tipo'] == 'margen'))}", "sostenerlo sin granos"),
        len(ve) > ne and (ne + 1, len(ve), f"Capital {mu(sum(v['d_eva'] for v in ve if v['tipo'] == 'plazo'))}", f"libera {mu(-sum(v['d_Ke'] for v in ve), 1)} de capital")])
    tab_p = G.tabla(["Indicador", f"Hoy ({per})", "Meta EJ27", "Meta EJ28"], [
        ["Margen repetible (después de impuesto, % ventas)", pc(h["margen_rep"], 2), pc(P["EJ27"]["margen_rep"], 2), pc(P["EJ28"]["margen_rep"], 2)],
        ["Días de capital", G._n(h["dias_K"], 0), G._n(P["EJ27"]["dias_K"], 0), G._n(P["EJ28"]["dias_K"], 0)],
        ["Rotación (veces por año)", G._n(h["rotacion"], 2), G._n(P["EJ27"]["rotacion"], 2), G._n(P["EJ28"]["rotacion"], 2)],
        ["Capital económico (M USD)", G._n(h["Ke"], 1), G._n(P["EJ27"]["Ke"], 1), G._n(P["EJ28"]["Ke"], 1)],
        ["NOPAT repetible (M USD por año)", G._n(h["nopat_rep"], 2), G._n(P["EJ27"]["nopat_rep"], 2), G._n(P["EJ28"]["nopat_rep"], 2)],
        ["ROIC repetible", pc(h["roic_rep"]), pc(P["EJ27"]["roic_rep"]), pc(P["EJ28"]["roic_rep"])],
        ["WACC (el del mes de referencia)", pc(h["wacc"]), pc(P["EJ27"]["wacc"]), pc(P["EJ28"]["wacc"])],
        ["EVA repetible (M USD por año)", G._n(h["eva_rep"], 2), G._n(P["EJ27"]["eva_rep"], 2), G._n(P["EJ28"]["eva_rep"], 2)]])
    sens = R["sensibilidad"]
    sec.append(("metas", "Paso 4 · Metas y camino", f"""<section class="cap" id="metas"><div class="sobre">Paso 4 · Fijar la meta</div><h2>Repetir lo que ya se hizo: metas EJ27 y EJ28</h2>
<p><b>Regla.</b> El margen repetible total va al cuartil favorable de su historia EJ14–EJ26, nunca peor que hoy ({pc(R['meta_margen_total'], 2)} de las ventas antes de impuesto). Las causas no se eligen por separado, porque juntar el mejor año de cada una daría un margen que DESAB nunca tuvo. Granos no se cuenta por encima de su mediana; estructura y financiación de proveedores quedan como hoy; lo que falte lo cubren margen de insumos y servicios y bonificaciones, en proporción a cuánto está cada una debajo de su mediana. Crédito y stock van a su cuartil favorable (el plazo que DESAB logró en uno de cada cuatro ejercicios), nunca peor que hoy. EJ27 cierra la mitad de la brecha y EJ28 la totalidad. Las ventas quedan en las de {per} ({mu(h['ventas'], 1)}): crecer es otra decisión y sólo conviene si el capital nuevo rinde más que el WACC (RONIC, vértice ④ del pentágono). Bienes de uso y caja operativa no se usan como palanca.</p>
<p><b>Valor de cada palanca.</b> ΔEVA = ΔNOPAT − WACC × ΔCapital, con el WACC de {refl} ({pc(h['wacc'])}). Un punto de margen sobre ventas suma {mu(sens['punto_margen'])} de NOPAT por año; diez días de capital son {mu(sens['diez_dias_K'])} de capital y {mu(sens['diez_dias_eva'])} de EVA: <b>un punto de margen equivale a {G._n(sens['dias_equivalentes_a_un_punto'], 0)} días de capital</b>.</p>
{tab_v}
<figure>{g5}<figcaption class="pie">Puente del EVA repetible: hoy ({per}) → meta EJ28 · M USD por año. Cada palanca llevada a su meta con el resto como hoy. La suma es exacta: el margen mueve el NOPAT y los plazos mueven el capital.</figcaption></figure>
{tab_p}
<div class="bl decide"><h3>Decisión que se pide</h3><p>Aprobar las metas por palanca como compromiso de gestión de EJ27 y EJ28, con un responsable por área y el seguimiento mensual en el tablero. La meta de EJ28 lleva el spread repetible a {pp(P['EJ28']['spread'])} y el EVA repetible a {mu(P['EJ28']['eva_rep'])} por año, sin depender de la macro.</p></div>
<div class="bl preg"><h3>Si preguntan</h3><p><b>¿Bajar los días de crédito no baja el precio?</b> El cotizador cobra el plazo a WACC × días ÷ 365: acortar el plazo baja el recargo en la misma medida en que baja el costo del capital, así que el EVA no se pierde por ahí. Lo que sí se gana es caja ({mu(-sum(v['d_Ke'] for v in V if v['tipo'] == 'plazo'), 1)} de capital liberado en EJ28). El riesgo real es comercial: perder clientes que se van a quien financia más. Por eso EJ27 pide sólo la mitad del camino y el comité mira cada mes la venta y los clientes perdidos junto con los días.<br><b>¿Por qué no el mejor año?</b> Porque un año récord suele tener una causa irrepetible; el cuartil favorable ya se logró varias veces.</p></div></section>"""))

    # 5. el método como rutina
    rutina = G.tabla(["Cuándo", "Qué", "Fórmula / regla", "Responsable"], [
        ["Cierre de cada mes", "Margen repetible por causa y días de capital, 12 meses móviles", "causa ÷ ventas; (deudores + cheques no vencidos) ÷ ventas × 365; stock ÷ ventas × 365", "Equipo JPR"],
        ["Cierre de cada mes", "Brecha contra la meta, palanca por palanca", "atribución exacta del Paso 3 entre el mes y la meta del ejercicio", "Equipo JPR"],
        ["Comité mensual", "Palancas en rojo: causa y acción", "rojo si la palanca empeora dos meses seguidos o queda a más de la mitad de la brecha del año", "Cliente"],
        ["Cierre de ejercicio (junio)", "Recalcular metas con el ejercicio cerrado", "cuartil favorable de la historia, nunca peor que el cierre", "Equipo JPR"],
        ["Antes de crecer", "Probar que el capital nuevo rinde", "RONIC de 3 años > WACC; si no, primero margen y plazos", "Cliente"],
        ["Cierre de cada mes", "Actualizar este documento", "mismas fórmulas con el mes cerrado y los cheques medidos al cierre", "Equipo JPR"]])
    sec.append(("rutina", "Paso 5 · El método como rutina", f"""<section class="cap" id="rutina"><div class="sobre">Paso 5 · Sostener</div><h2>El método como rutina mensual</h2>
<p>El método son cinco pasos que se repiten: medir el capital completo, descomponer el ROIC en margen y rotación, atribuir la brecha a cada palanca, fijar la meta con la propia historia y seguirla todos los meses. No usa supuestos de mercado: todo sale del ERP y de lo que DESAB ya hizo.</p>
{rutina}
<h3 class="h3b">Límites del método</h3><ul>
<li>El resultado repetible separa lo que depende de DESAB de lo que puso la macro (tenencia, remedición, intereses en pesos, licuación). Si cambia esa separación, cambian las metas.</li>
<li>Los cheques en pesos se pasan al dólar BNA del mes de cierre, no al de su recepción: en meses de salto cambiario el capital en cheques queda algo subestimado.</li>
<li>La financiación de proveedores es repetible mientras se mantengan los plazos y el costo implícito (11,13 % anual); no se la usa como palanca porque estirar a proveedores tiene costo en la grilla de precios.</li>
<li>Las metas suponen las ventas de hoy. Con más volumen, servicios y bonificaciones suelen subir (rebates por escala) y la estructura pesa menos; con menos volumen, al revés.</li></ul></section>"""))

    toc = '<nav class="toc"><h2>Contenido</h2><ol>' + "".join(f'<li><a href="#{i}">{esc(n)}</a></li>' for i, n, _ in sec) + "</ol></nav>"
    portada = f"""<header class="portada"><div class="marca">DESAB S.A. · Dirección · Método</div><h1>Las palancas del ROIC repetible</h1>
<p class="bajada">Por qué algunos ejercicios crearon valor sin la macro, qué palancas lo explicaron y cómo repetirlo en EJ27 y EJ28.</p>
<div class="meta"><div><span>Período de referencia</span>{per}</div><div><span>Historia</span>EJ{str(EJ_DESDE)[2:]} a EJ{str(EJ_HASTA)[2:]} (cierres de junio)</div><div><span>Unidad</span>M USD al dólar BNA</div><div><span>Preparado por</span>Equipo JPR</div></div></header>"""
    return G.PAGINA.replace("{{TITULO}}", f"Palancas del ROIC repetible · {refl}").replace("{{CUERPO}}", portada + toc + "".join(s for _, _, s in sec))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mes", help="mes de referencia AAAA-MM (por defecto, el último de la serie)")
    ap.add_argument("--refrescar-cheques", action="store_true", help="vuelve a medir los cheques de clientes en la réplica (sólo SELECT)")
    ap.add_argument("--sin-pdf", action="store_true")
    a = ap.parse_args(argv)
    R = calcular(a.mes, a.refrescar_cheques)
    SALIDA_JSON.write_text(json.dumps(R, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    carpeta = AQUI / "informes"
    carpeta.mkdir(parents=True, exist_ok=True)
    p = carpeta / f"metodo_palancas_{R['ref']}.html"
    p.write_text(armar(R), encoding="utf-8")
    print("JSON:", SALIDA_JSON)
    print("HTML:", p)
    if not a.sin_pdf:
        print("PDF:", G.pdf(p))


if __name__ == "__main__":
    main()
