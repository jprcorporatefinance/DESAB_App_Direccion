"""Costo de capital de DESAB: una sola tabla de parámetros, tres preguntas, tres tasas, y por qué rinde poco el capital (por unidad).

Pedido de JPR (29/11/2026) tras la observación del Directorio: la dispersión 4,97 % / 8 % (intuición de un dueño) / 17,7–22 % no
puede quedar sin explicar. Este módulo:
1. Unifica los parámetros (los del grafo de conocimiento, medidos el 25/11) y recalcula cada tasa con ellos.
2. Concilia las tasas en un puente: qué paso agrega cuántos puntos y por qué.
3. Las contrasta con lo que el mercado efectivamente le cobra a DESAB (préstamos reales, planes de proveedores) y con el soberano.
4. Dice qué tasa se compara con el ROIC, con el RONIC y con un proyecto, y cuál sólo sirve para valuar.
5. Baja por unidad de negocio: ROIC repetible contra la tasa, causa por causa, margen mínimo, días que faltan, palancas y presupuesto.

Salida: pentagono/datos/costo_capital.json · GET /api/pentagono/costo-capital (?rehacer=1)
"""
from __future__ import annotations

import json
import sys
import pathlib
from datetime import datetime

RAIZ = pathlib.Path(__file__).resolve().parents[1]
SAL = RAIZ / "pentagono" / "datos" / "costo_capital.json"
T = 0.35
# medición oficial ANTERIOR al 29/11/2026 (βu 0,80, R² 0,30, sin βpaís ni primas): se conserva sólo para el puente (regla M12)
ANTERIOR = {"wacc": 0.049679011453000146, "ke": 0.13732472669518292, "eva": -0.1007959316778708, "eva_rep": -0.6746271343628708}


def _j(p):
    return json.loads((RAIZ / p).read_text(encoding="utf-8"))


def calcular() -> dict:
    rd = {r["ej"]: r for r in _j("rentabilidad/roic_descompuesto.json")}
    e26 = rd[2026]
    un = _j("plan_valor/datos/unidades.json")
    pres = _j("plan_valor/datos/presupuesto.json")
    cf = _j("financiamiento/datos/costo_financiamiento.json")
    from grafo_conocimiento.desab import datos_resto
    from grafo_conocimiento.motor import DOMINIOS, Grafo
    datos, fuentes, *_ = datos_resto()
    g = Grafo(dominios=list(DOMINIOS)); g.cargar(datos, fuentes); g.calcular()
    v = g.valor

    # ---------------------------------------------------------------- 1 · parámetros únicos (los del grafo)
    P = {"rf": v["rf"], "erp": v["erp"], "embi": v["embi"], "beta_u": v["beta_u"], "r2": v["r2"], "beta_pais": v["beta_pais"], "tam": v["tam"], "ili": v["ili"],
         "T": T, "de": v["de"], "beta_l": v["beta_l"], "kd_banco": e26["kd"], "i_prov": e26["i_prov"], "ke_dueno": 0.258}
    param_fuente = {"rf": "UST 10 años (grafo; misma fuente que la valuación)", "erp": "Damodaran, prima de mercado implícita", "embi": "EMBI Argentina (JP Morgan) del 20/11/2026",
                    "beta_u": "mediana de comparables NTR/ANDE/BG/ADM, desapalancada", "r2": "ARGT contra ΔEMBI, abr-2011 a oct-2026 (Pereiro: parte del riesgo de la bolsa que ya es riesgo país)",
                    "beta_pais": "ARGT contra S&P 500", "tam": "regla JPR del 13/10/2026 (Damodaran no la admite)", "ili": "regla JPR del 13/10/2026: en la tasa, sin descuento aparte",
                    "T": "impuesto a las ganancias", "de": "deuda bancaria ÷ patrimonio EJ26", "beta_l": "βu reapalancada con D/E bancaria: βu·(1 + (1 − T)·D/E)", "kd_banco": "préstamos reales EJ26: interés ÷ saldo promedio (Clarion)",
                    "i_prov": "planes de proveedores con interés: pares precio financiado contra contado (Clarion)", "ke_dueno": "Ke de riesgo total del dueño no diversificado (valuación 25/11)"}
    W = {"patrimonio": e26["w_eq"], "bancos": e26["w_banco"], "prov_interes": e26["w_prov_con"], "prov_sin_costo": e26["w_prov_sin"]}
    K = e26["K"]
    ke_base = P["rf"] + P["embi"] + P["beta_pais"] * P["beta_l"] * (1 - P["r2"]) * P["erp"]      # Pereiro, sin primas
    ke_jpr = ke_base + P["tam"] + P["ili"]                                                       # regla JPR
    ku_base = P["rf"] + P["embi"] + P["beta_pais"] * P["beta_u"] * (1 - P["r2"]) * P["erp"]
    ku_jpr = ku_base + P["tam"] + P["ili"]
    ku_dam = v["ku_damodaran"]
    kdt, kpt = P["kd_banco"] * (1 - T), P["i_prov"] * (1 - T)

    def wacc(ke, prov_sin=0.0):
        return W["patrimonio"] * ke + W["bancos"] * kdt + W["prov_interes"] * kpt + W["prov_sin_costo"] * prov_sin

    MG = None
    try:                                        # 01/12/2026: el WACC marginal sale de una sola fuente (capital_empleado.vista)
        sys.path.insert(0, str(RAIZ))
        import capital_empleado as _CE
        MG = _CE.vista().get("marginal")
    except Exception:  # noqa: BLE001
        MG = None
    def _estres(ke):                            # 01/12/2026: sobre la estructura del WACC marginal, los proveedores sin costo pasan a fuente con la tasa de los con costo
        ps = MG.get("prov_sin") or 0.0
        tot = MG["pn"] + MG["banco"] + MG["prov_con"] + ps
        return (MG["pn"] * ke + MG["banco"] * MG["kd"] * (1 - T) + (MG["prov_con"] + ps) * MG["i_prov"] * (1 - T)) / tot

    wi = (e26["patrimonio_fuente"] * ke_jpr + e26["banco"] * kdt) / (e26["patrimonio_fuente"] + e26["banco"])   # WACC del inversor (patrimonio + bancos)
    E = [
        {"id": "anterior", "tasa": ANTERIOR["wacc"], "nombre": "Costo efectivo oficial anterior (hasta el 29/11/2026)", "pregunta": "¿El negocio cubrió lo que costó su capital?",
         "compara": "ROIC (capital empleado bruto)", "como": f"patrimonio a Ke {ANTERIOR['ke']*100:.2f} % (βu 0,80, R² 0,30, sin βpaís ni primas)",
         "estado": "reemplazada el 29/11/2026: usaba parámetros distintos de la valuación"},
        {"id": "oficial", "tasa": e26["wacc"], "nombre": "WACC devengado EJ26 (oficial, para MEDIR)", "pregunta": "¿El negocio cubrió lo que costó su capital en EJ26?",
         "compara": "ROIC, RONIC y EVA del ejercicio", "como": f"todas las fuentes con su costo; patrimonio a Ke {e26['ke']*100:.2f} % con la tabla única y Rf, ERP y EMBI promedio del ejercicio",
         "estado": "vigente desde el 29/11/2026"},
        {"id": "unif_sin", "tasa": wacc(ke_base), "nombre": "Costo efectivo, parámetros únicos, sin primas", "pregunta": "Igual, con los parámetros de mercado medidos el 25/11",
         "compara": "ROIC", "como": f"patrimonio a Ke {ke_base*100:.2f} % (Pereiro: βpaís·βL·(1 − R²)·ERP + Rf + EMBI)", "estado": "contraste"},
        {"id": "recomendada", "tasa": (MG or {}).get("wacc") or wacc(ke_jpr), "nombre": "WACC marginal de hoy (para DECIDIR)", "pregunta": "¿El próximo dólar de capital rinde lo que cuesta hoy?",
         "compara": "RONIC, crecer, financiar, simuladores", "como": (f"estructura del cierre {MG['mes']} (patrimonio {MG['pn']:.1f}, bancos con costo {MG['banco']:.1f}, proveedores con costo {MG['prov_con']:.1f} M); "
                                                                   f"Ke de hoy {MG['ke']*100:.2f} %, kd de la cartera con costo {MG['kd']*100:.2f} %, proveedores {MG['i_prov']*100:.2f} %, × (1 − 35 %) en la deuda") if MG else "sin dato de capital empleado",
         "estado": "vigente desde el 01/12/2026: misma cifra que #/capital-empleado. Reemplaza la vara 5,79 % del 29/11, que volvía a sumar como fuente gratis a los proveedores sin costo ya restados en el capital empleado"},
        {"id": "conservadora", "tasa": _estres(MG["ke"]) if MG else wacc(ke_jpr, kpt), "nombre": "Ídem, con los proveedores «sin costo» a su costo de oportunidad", "pregunta": "¿Y si el crédito gratuito dejara de serlo?",
         "compara": "ROIC (prueba de estrés)", "como": "a los planes sin interés se les imputa la tasa de los planes con interés", "estado": "estrés"},
        {"id": "dueno", "tasa": _estres(P["ke_dueno"]) if MG else W["patrimonio"] * P["ke_dueno"] + W["bancos"] * kdt + W["prov_interes"] * kpt + W["prov_sin_costo"] * kpt,
         "nombre": "Ídem, con el Ke del dueño no diversificado", "pregunta": "¿Cuánto le exige al capital un dueño que tiene todo su patrimonio en DESAB?",
         "compara": "ROIC (techo del rango)", "como": f"patrimonio a {P['ke_dueno']*100:.1f} % y proveedores sin costo a su costo de oportunidad", "estado": "techo del rango (≈ la intuición de 8 %)"},
        {"id": "inversor", "tasa": wi, "nombre": "WACC del inversor (sólo patrimonio y bancos)", "pregunta": "¿Conviene un proyecto que se paga con plata de los dueños y de los bancos?",
         "compara": "TIR de un proyecto sin financiación de proveedores (sociedad en China, una planta)", "como": "patrimonio y bancos, sin proveedores", "estado": "para proyectos"},
        {"id": "ku", "tasa": ku_jpr, "nombre": "Ku de mercado (valuación)", "pregunta": "¿Cuánto vale la empresa entera para un comprador?",
         "compara": "flujos libres sin deuda (APV); el subsidio de proveedores se suma aparte", "como": "toda la empresa como si fuera 100 % capital propio, con primas", "estado": "sólo para valuar"},
        {"id": "dam", "tasa": ku_dam, "nombre": "Ku con la ruta de Damodaran (λ = 1)", "pregunta": "Contraste de escuela", "compara": "valuación (contraste)", "como": "riesgo país por λ·CRP + primas", "estado": "contraste"},
    ]
    tasa = {x["id"]: x["tasa"] for x in E}  # 01/12/2026: «recomendada» = WACC marginal único (capital_empleado.vista)
    rec = tasa["recomendada"]

    # ---------------------------------------------------------------- 2 · puente oficial → Ku Damodaran
    pasos = [
        ("Costo efectivo anterior", ANTERIOR["wacc"], True, f"patrimonio a Ke {ANTERIOR['ke']*100:.2f} % con parámetros viejos (hasta el 29/11)"),
        ("Parámetros únicos y primas (βu, R², βpaís medidos; 5 pp)", tasa["oficial"] - ANTERIOR["wacc"], False, f"Ke {ANTERIOR['ke']*100:.2f} % → {e26['ke']*100:.2f} % × peso del patrimonio {W['patrimonio']*100:.1f} %"),
        ("Oficial EJ26", tasa["oficial"], True, "tabla única, mercado promedio del ejercicio"),
        ("Mercado y estructura de hoy", tasa["recomendada"] - tasa["oficial"], False, "Ke, kd y proveedores a tasas de hoy, con la estructura del último cierre"),
        ("WACC marginal (para decidir)", tasa["recomendada"], True, "misma cifra que #/capital-empleado"),
        ("Proveedores sin costo a su costo de oportunidad", tasa["conservadora"] - tasa["recomendada"], False, (f"proveedores sin costo {MG.get('prov_sin', 0):.1f} M pasan a fuente al {MG['i_prov']*100:.2f} % × (1 − 35 %), cierre {MG['mes']}: el % baja porque el capital sube {MG.get('prov_sin', 0):.1f} M, pero el cargo sube {MG.get('prov_sin', 0) * MG['i_prov'] * (1 - T):.2f} M USD por año" if MG else f"{W['prov_sin_costo']*100:.1f} % del capital × {P['i_prov']*100:.2f} % × (1 − 35 %)")),
        ("Ke del dueño no diversificado", tasa["dueno"] - tasa["conservadora"], False, (f"Ke {MG['ke']*100:.2f} % → {P['ke_dueno']*100:.1f} % sobre el patrimonio, cierre {MG['mes']}" if MG else f"Ke {ke_jpr*100:.2f} % → {P['ke_dueno']*100:.1f} % × {W['patrimonio']*100:.1f} %")),
        ("Techo del rango (≈ 8 %)", tasa["dueno"], True, "lo más exigente que admite la estructura real"),
        ("Se ignora a los proveedores: 100 % capital propio", tasa["ku"] - tasa["dueno"], False, "pasa a Ku: los activos como si los pagaran sólo los dueños, con primas"),
        ("Ku de mercado (valuación)", tasa["ku"], True, "sirve para valuar con APV, no como vara del ROIC"),
        ("Ruta de Damodaran para el riesgo país", tasa["dam"] - tasa["ku"], False, "λ·CRP en lugar de Pereiro"),
        ("Ku Damodaran", tasa["dam"], True, "contraste de escuela"),
    ]
    puente = [{"nombre": n, "valor": x, "total": t, "op": o} for n, x, t, o in pasos]

    # ---------------------------------------------------------------- 3 · lo que el mercado le cobra a DESAB
    cart = cf["cartera_hoy"]
    prest = [p for p in cart["prestamos"] if p["saldo"] > 0]
    mercado = [
        {"fuente": "Préstamos bancarios con tasa (cartera a " + cart["mes"] + ")", "tasa": (sum(p["tasa"] * p["saldo"] for p in prest if p["tasa"] > 0) / max(1e-9, sum(p["saldo"] for p in prest if p["tasa"] > 0))),
         "detalle": "; ".join(f"{p['acreedor'].title()} {p['tasa']*100:.2f} %" for p in prest if p["tasa"] > 0), "tipo": "observado"},
        {"fuente": "Bancos EJ26 (incluye préstamos a tasa 0)", "tasa": P["kd_banco"], "detalle": "interés pagado ÷ saldo promedio", "tipo": "observado"},
        {"fuente": "Proveedores con interés (planes)", "tasa": P["i_prov"], "detalle": "pares precio financiado contra contado", "tipo": "observado"},
        {"fuente": "Corteva, planes financiados", "tasa": cf["tasas_plan"].get("corteva|financiado", {}).get("tasa"), "detalle": f"{cf['tasas_plan'].get('corteva|financiado', {}).get('pares')} pares", "tipo": "observado"},
        {"fuente": "Tasa libre de riesgo (EE. UU.)", "tasa": P["rf"], "detalle": "UST 10 años", "tipo": "referencia"},
        {"fuente": "Soberano argentino en USD (Rf + EMBI)", "tasa": P["rf"] + P["embi"], "detalle": "piso razonable para el capital propio en USD", "tipo": "referencia"},
        {"fuente": "Ke sin primas (Pereiro)", "tasa": ke_base, "detalle": "capital propio diversificado", "tipo": "modelo"},
        {"fuente": "Ke con primas (regla JPR)", "tasa": ke_jpr, "detalle": "capital propio de una pyme cerrada", "tipo": "modelo"},
    ]

    # ---------------------------------------------------------------- 4 · ROIC, RONIC y EVA contra cada tasa
    rr26, r26 = e26["roic_rep"], e26["roic"]
    ven = {w["ym"]: w for w in un["unidad_12m"]["ventanas"]}
    w12 = ven[max(ven)]
    rr12, K12 = w12["empresa"]["roic_rep"], w12["empresa"]["K"]
    sens = [{"tasa": t / 1000, "eva_rep_ej26": (rr26 - t / 1000) * K, "eva_rep_12m": (rr12 - t / 1000) * K12} for t in range(20, 231, 5)]
    ronic = _ronic(rd)
    serie = [{"ej": e, "roic_rep": rd[e]["roic_rep"], "roic": rd[e]["roic"], "wacc_oficial": rd[e]["wacc"], "K": rd[e]["K"]} for e in sorted(rd) if e >= 2013 and rd[e]["K"] > 0]

    # ---------------------------------------------------------------- 5 · por unidad de negocio
    nombres = un["nombres"]
    arbol = {a["rubro"]: a for a in pres.get("arbol", [])}
    rub = {"fito": "Fitosanitarios", "sem": "Semillas", "fert": "Fertilizantes", "comb": "Combustibles", "var": "Varios"}
    comp = un["composicion"].get("EJ26", {})
    unidades = []
    ins = w12["unidades"].get("ins") or {}
    for u, x in w12["unidades"].items():
        if u == "ins":
            continue
        op = un["optimos"].get(u, {})
        ven_u, K_u = x["ventas"], x["K"]
        nec = rec * K_u                                           # NOPAT necesario para cubrir el capital a la tasa recomendada
        brecha = x["nopat_rep"] - nec
        cobro_dia = ven_u / 365
        dias_faltan = (-brecha / (rec * cobro_dia)) if brecha < 0 and cobro_dia > 0 and x["roic_rep"] > 0 else None   # días de capital que habría que liberar si todo saliera por capital
        margen_nec = nec / ven_u if ven_u else None
        causas = x.get("causas", {})
        rep_keys = ["Margen insumos a reposición", "Margen granos", "Servicios y bonificaciones", "Estructura (TC real de EJ26)", "Financiación de proveedores"]
        peor = min(((k, causas.get(k, 0)) for k in rep_keys), key=lambda z: z[1])
        a = arbol.get(rub.get(u, ""), {})
        c = comp.get(u, {})
        unidades.append({
            "id": u, "nombre": nombres.get(u, u), "ventas": ven_u, "K": K_u, "nopat_rep": x["nopat_rep"], "roic_rep": x["roic_rep"], "margen_rep": x["margen_rep"], "rotacion": x["rotacion"],
            "margen_falta": (nec / ven_u - x["margen_rep"]) if ven_u else None, "eva_rep_oficial": x["eva_rep"], "eva_rep_rec": brecha, "eva_rep_ku": x["nopat_rep"] - ku_jpr * K_u, "margen_necesario": margen_nec, "dias_faltan": dias_faltan,
            "dias": x.get("dias", {}), "causas": {k: causas.get(k, 0) for k in rep_keys}, "raiz": x.get("raiz", {}), "peor_causa": peor[0],
            "palancas": [{"t": p.get("t"), "eva": p.get("eva"), "caja": p.get("caja"), "riesgo": p.get("riesgo"), "evidencia": p.get("evidencia")} for p in op.get("palancas", [])],
            "eva_palancas": op.get("eva_palancas_sin_doble_conteo"), "lectura": op.get("lectura"),
            "presupuesto": {"rubro": a.get("rubro"), "ventas": a.get("ventas"), "margen": a.get("margen"), "margen_pct": (a["margen"] / a["ventas"]) if a.get("ventas") else None},
            "productos": {k: c.get("productos", {}).get(k) for k in ("n", "pico_n", "pico_eva", "destruyen_n", "destruyen_eva")} if c else None,
            "clientes": {k: c.get("clientes", {}).get(k) for k in ("n", "pico_n", "pico_eva", "destruyen_n", "destruyen_eva")} if c else None,
            "clientes_destructores": c.get("clientes_destructores") if c else None,
            "productos_top": (c.get("productos_top") or [])[:12] if c else [],
        })
    unidades.sort(key=lambda z: z["eva_rep_rec"])

    # ---------------------------------------------------------------- 6 · cuentas del presupuesto EJ27 que mueven cada causa
    ctas = {}
    for cat, lst in pres.get("cuentas", {}).items():
        top = sorted(lst, key=lambda z: -abs(z.get("total") or 0))[:8]
        ctas[cat] = [{"cuenta": z["cuenta"], "total": z["total"]} for z in top]
    causa_a_cuentas = {"Margen insumos a reposición": ["Ventas", "Costo de ventas"], "Servicios y bonificaciones": ["Bonificaciones y recuperos", "Otros ingresos operativos"],
                       "Estructura (TC real de EJ26)": ["Gastos: fijo", "Gastos: variable", "Gastos: semifijo y no recurrente", "Amortizaciones"],
                       "Financiación de proveedores": ["Resultados financieros"], "Margen granos": ["Ventas", "Costo de ventas"]}

    # ---------------------------------------------------------------- 7 · ¿por qué subsiste con EVA negativo? (por ejercicio, a la tasa recomendada)
    subsiste = []
    for e in sorted(rd):
        x = rd[e]
        if e < 2013 or x["K"] <= 0:
            continue
        prov = x["Dprov"] + x["prov_sin"]
        subsiste.append({"ej": e, "K": x["K"], "nopat": x["roic"] * x["K"], "nopat_rep": x["roic_rep"] * x["K"], "eva": (x["roic"] - rec) * x["K"], "eva_rep": (x["roic_rep"] - rec) * x["K"],
                         "macro": (x["roic"] - x["roic_rep"]) * x["K"], "proveedores": prov, "patrimonio": x["patrimonio_fuente"], "banco": x["banco"], "pct_prov": prov / x["K"]})
    primero, ultimo = subsiste[0], subsiste[-1]
    crec = {"desde": primero["ej"], "hasta": ultimo["ej"], "dK": ultimo["K"] - primero["K"], "d_prov": ultimo["proveedores"] - primero["proveedores"],
            "d_patrimonio": ultimo["patrimonio"] - primero["patrimonio"], "d_banco": ultimo["banco"] - primero["banco"],
            "nopat_acum": sum(z["nopat"] for z in subsiste), "nopat_rep_acum": sum(z["nopat_rep"] for z in subsiste), "macro_acum": sum(z["macro"] for z in subsiste),
            "eva_acum": sum(z["eva"] for z in subsiste), "eva_rep_acum": sum(z["eva_rep"] for z in subsiste), "tasa_acum": rec,
            # la serie oficial usa el WACC de cada ejercicio; los acumulados de arriba, la tasa marginal de hoy para todos (QA 2.0.0)
            "eva_acum_oficial": sum(rd[z["ej"]].get("eva") or 0 for z in subsiste), "eva_rep_acum_oficial": sum(rd[z["ej"]].get("eva_rep") or 0 for z in subsiste), "anios_nopat_pos": sum(1 for z in subsiste if z["nopat"] > 0), "n": len(subsiste)}

    # ---------------------------------------------------------------- 8 · la vara: sector (Damodaran, EE. UU., ene-2026), mejor año propio y hoy
    DAM = "Damodaran, NYU Stern, datos de enero de 2026 (EVA.html, margin.html, wcdata.html), empresas de EE. UU."
    sector = [
        {"quien": "Sector agro (Farming/Agriculture, 35 empresas)", "roic": 0.0728, "wacc": 0.0727, "margen_op_dt": 0.0510, "cap_trabajo_ventas": 0.1727, "deudores_ventas": 0.0811, "stock_ventas": 0.1666, "proveedores_ventas": 0.0714, "fuente": DAM},
        {"quien": "Distribuidores (Retail Distributors, 62 empresas)", "roic": 0.1611, "wacc": 0.0722, "margen_op_dt": 0.0862, "cap_trabajo_ventas": 0.1743, "deudores_ventas": 0.1283, "stock_ventas": 0.1667, "proveedores_ventas": 0.1051, "fuente": DAM},
        {"quien": "Química básica (29 empresas)", "roic": 0.0372, "wacc": 0.0622, "margen_op_dt": 0.0247, "cap_trabajo_ventas": 0.1621, "deudores_ventas": 0.1115, "stock_ventas": 0.1565, "proveedores_ventas": 0.1109, "fuente": DAM},
        {"quien": "Mercado total sin financieras (4.822 empresas)", "roic": 0.1507, "wacc": 0.0772, "margen_op_dt": 0.1220, "cap_trabajo_ventas": 0.0930, "deudores_ventas": 0.1239, "stock_ventas": 0.0899, "proveedores_ventas": 0.1130, "fuente": DAM},
    ]
    def propio(e, quien):
        x = rd[e]; d = x["dias"]
        return {"quien": quien, "roic": x["roic_rep"], "wacc": rec, "margen_op_dt": x["margen_rep"] * (1 - T) if False else x["margen_rep"], "cap_trabajo_ventas": x["K"] / x["ventas"],
                "deudores_ventas": d["cobro"] / 365, "stock_ventas": d["stock"] / 365, "proveedores_ventas": -d["prov_libre"] / 365, "fuente": "roic_descompuesto.json (repetible)"}
    vara = {"filas": [propio(2016, "DESAB EJ16 (su mejor año)"), propio(2026, "DESAB EJ26")] + sector,
            "nota": "ROIC de DESAB = repetible (sin rentas de la macro); margen = NOPAT repetible ÷ ventas; capital ÷ ventas = capital empleado bruto (incluye lo que financian proveedores). Los del sector son de EE. UU.: sirven de vara de forma, no de nivel."}

    return {
        "subsiste": subsiste, "crecimiento": crec, "vara": vara,
        "generado": datetime.now().isoformat(timespec="seconds"), "mes_12m": w12["ym"], "unidad": "tasas anuales en USD; montos en M USD",
        "parametros": {k: {"valor": P[k], "fuente": param_fuente[k]} for k in P}, "pesos_ej26": W, "K_ej26": K,
        "ke": {"anterior": ANTERIOR["ke"], "oficial": e26["ke"], "base": ke_base, "jpr": ke_jpr, "dueno": P["ke_dueno"]}, "ku": {"base": ku_base, "jpr": ku_jpr, "damodaran": ku_dam},
        "escenarios": E, "recomendada": rec, "puente": puente, "mercado": mercado,
        "roic": {"rep_ej26": rr26, "ej26": r26, "rep_12m": rr12, "K_12m": K12, "ronic": ronic, "serie": serie}, "sensibilidad": sens,
        "unidades": unidades, "presupuesto": {"eerr_base": pres["eerr"]["base"]["total"], "eerr_optimo": pres["eerr"]["optimo"]["total"], "cuentas": ctas, "causa_a_cuentas": causa_a_cuentas,
                                              "palancas": [{"t": p["t"], "eva_ej27": p.get("eva_ej27"), "capital_fin": p.get("capital_fin")} for p in pres.get("palancas", [])]},
    }


def _ronic(rd):
    """RONIC de 3 años: ΔNOPAT repetible ÷ ΔK, sobre ejercicios cerrados."""
    out = []
    eje = sorted(e for e in rd if rd[e]["K"] > 0)
    for e in eje:
        b = e - 3
        if b in rd and rd[b]["K"] > 0:
            dk = rd[e]["K"] - rd[b]["K"]
            dn = rd[e]["roic_rep"] * rd[e]["K"] - rd[b]["roic_rep"] * rd[b]["K"]
            out.append({"ej": e, "dK": dk, "dNOPAT_rep": dn, "ronic": dn / dk if abs(dk) > 1 else None})
    return out


def leer(rehacer=False) -> dict:
    if rehacer or not SAL.exists():
        d = calcular()
        SAL.write_text(json.dumps(d, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
        return d
    return json.loads(SAL.read_text(encoding="utf-8"))


def rutas():
    import asyncio

    from starlette.requests import Request
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    async def api(r: Request):
        try:
            return JSONResponse({"ok": True, **(await asyncio.to_thread(leer, r.query_params.get("rehacer") == "1"))})
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)
    return [Route("/api/pentagono/costo-capital", api)]


if __name__ == "__main__":
    d = leer(True)
    for x in d["escenarios"]:
        print(f"{x['tasa']*100:6.2f} %  {x['nombre']}")
    print("ROIC rep EJ26", round(d["roic"]["rep_ej26"] * 100, 2), "12m", round(d["roic"]["rep_12m"] * 100, 2))
    for u in d["unidades"]:
        print(f"{u['nombre']:15s} ROIC rep {u['roic_rep']*100:7.2f} %  EVA rec {u['eva_rep_rec']:6.2f}  margen falta {u['margen_falta']*100:5.2f} pp  días {u['dias_faltan']}")
    print([ (r['ej'], round(r['ronic']*100,1) if r['ronic'] is not None else None) for r in d["roic"]["ronic"]])
    print(d["crecimiento"])
