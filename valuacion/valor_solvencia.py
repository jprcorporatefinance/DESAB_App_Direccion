"""Fase 5 del plan de creación de valor: valuación y solvencia de DESAB (EJ11–EJ26, EJ27 en curso y proyección óptima).

Dos tasas que no se mezclan:
  · Costo efectivo de las fuentes (WACC 4,97 % EJ26, serie de Rentabilidad): lo que DESAB efectivamente paga, con el crédito de
    proveedores a tasa 0. Mide el EVA del ejercicio.
  · Costo de oportunidad de mercado (Ku): lo que un inversor en USD exige por un activo con el riesgo operativo de DESAB.
    Rf + EMBI + βpaís·βu·(1 − R²)·ERP + tamaño + iliquidez (Pereiro, CAPM híbrido ajustado; primas en la tasa, sin DLOM).
    βpaís y R² medidos con datos de hoy en valuacion/beta_pais.py (R² = parte de la volatilidad de la bolsa argentina que explica
    el riesgo país, no el R² del Merval contra el S&P 500).
    Valúa. El beneficio del crédito barato de proveedores entra como componente separado del APV (subsidio de Myers).

Secciones (cada cifra lleva fórmula y fuente en el JSON):
  tasas · damodaran (FCFF histórico y proyectado, betas bottom-up, contable y total) · cfroi (Madden: histórico, fade, óptimo)
  apv (Vu + escudo + subsidio − dificultades) · calidad (devengado/caja, repetible/macro, conversión) · altman (Z″ por ejercicio,
  calibración propia, BRE y PD) · merton · donaldson (flujo de recesión, techo de deuda, margen) · decisiones (qué sube el valor
  sin empeorar la solvencia).

Uso: python -X utf8 -m valuacion.valor_solvencia      (desde DESAB_plataforma; escribe valuacion/datos/valor_solvencia.json)
Montos en millones de USD nominales salvo aclaración. Ejercicio julio–junio; «EJ26» = 1/7/2025–30/6/2026.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import pathlib
import statistics as st
from math import erf, exp, log, sqrt

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DATOS = AQUI / "datos"
SALIDA = DATOS / "valor_solvencia.json"
try:
    import config as _C
    CAJA_MIN = _C.CAJA_MINIMA / 1e6     # M USD: reserva mínima de caja del plan de financiamiento (la misma de Tesorería y Dirección)
except Exception:  # noqa: BLE001
    CAJA_MIN = 2.95
SNAP = DATOS / "insumos_bi.json"          # copia de lo que se usa del BI, para correr sin la carpeta desab-clarion-mcp
BI = RAIZ.parent / "desab-clarion-mcp" / "desab_bi" / "datos"
T = 0.35
N_ = lambda x: 0.5 * (1 + erf(x / sqrt(2)))

F = {   # fuentes, citadas por clave en cada cifra
    "serie": "rentabilidad/roic_descompuesto.json (método costo_efectivo_medido_20261120): ventas, K, fuentes, NOPAT, WACC por ejercicio",
    "costo": "financiamiento/datos/costo_financiamiento.json (medir.py, 20/11/2026): préstamos reales y proveedores plan por plan",
    "metricas": "desab_bi/datos/metricas/metricas_mensuales.csv (réplica Clarion, leído 30/10/2026): balances mensuales en USD a TC de cierre",
    "repetible": "desab_bi/datos/costo/resultado_repetible.json (analisis_resultado_repetible.py, 20/10/2026)",
    "ltm": "pentagono/datos/serie.json, mes 2026-10 (12 meses móviles a oct-26, generado 20/11/2026)",
    "riesgo_pais": "desab_bi/datos/macro/riesgo_pais.csv (EMBI Argentina, JP Morgan, promedio mensual)",
    "web": "valuacion/datos/comparables_web.json (datos de mercado bajados el 22/11/2026, URL por fila)",
    "pereiro": "Pereiro, Valuation of Companies in Emerging Markets (2002), ec. 3.10 (CAPM híbrido ajustado) y cap. 4 (beta total)",
    "beta_pais": "valuacion/beta_pais.py → valuacion/datos/beta_pais.json: ARGT y S&P 500 mensuales en USD (Yahoo) y EMBI del BI",
    "altman_bre": "Altman, Hotchkiss y Wang (2019), cap. 9: medianas de Z″ por calificación (94 presentaciones 2010–2013)",
    "altman_pd": "Altman, Hotchkiss y Wang (2019), cap. 8: tasas de mortalidad acumuladas 1971–2017, años 1 y 5",
    "altman_costos": "Altman, Hotchkiss y Wang (2019), cap. 4: costos indirectos 10–20 %, directos hasta 43 % en pymes liquidadas",
    "plan": "valuacion/motor_apv.py DEF: plan «Quince campañas» (margen operativo después de impuestos y capital sobre ventas)",
    "apv_previo": "valuacion/motor_apv.py DEF: σ de los activos 24,5 % («Cuánto vale»)",
    "estudio_41": "desab_bi/datos/valuacion/costo_capital.json (estudio 4.1, 30/10/2026)",
    "jpr": "Decisión de JPR (13/10/2026): primas de tamaño 3 pp e iliquidez 2 pp en la tasa, sin DLOM aparte",
    "donaldson": "Donaldson (1961), Corporate Debt Capacity, caps. 5–6: flujo de recesión, límites adversos más probable y máximo",
}

# Altman: medianas de Z″ por calificación (de mayor a menor) y PD acumulada (1 año, 5 años) por grado
BRE = [("AAA/AA+", 8.80), ("AA/AA-", 8.40), ("A+", 8.22), ("A", 6.94), ("A-", 6.12), ("BBB+", 5.80), ("BBB", 5.75), ("BBB-", 5.70),
       ("BB+", 5.65), ("BB", 5.52), ("BB-", 5.07), ("B+", 4.81), ("B", 4.03), ("B-", 3.74), ("CCC+", 2.84), ("CCC", 2.57),
       ("CCC-", 1.72), ("CC/D", 0.05)]
PD_GRADO = {"BBB": (0.0031, 0.0523), "BB": (0.0091, 0.1067), "B": (0.0285, 0.2799), "CCC": (0.0809, 0.4720)}


# ------------------------------------------------------------------------------------------------------------------ insumos
def _f(x):
    try:
        return float(x) if x not in (None, "") else None
    except ValueError:
        return None


def _leer_bi() -> dict:
    """Lee del BI lo que hace falta y deja una copia en valuacion/datos/insumos_bi.json."""
    m = {}
    with open(BI / "metricas" / "metricas_mensuales.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            m[r["mes"]] = {k: _f(v) for k, v in r.items() if k != "mes"}
    rep = json.load(open(BI / "costo" / "resultado_repetible.json", encoding="utf-8"))
    emb = {}
    with open(BI / "macro" / "riesgo_pais.csv", encoding="utf-8") as fh:
        for r in csv.reader(fh):
            if r and r[0][:2] in ("19", "20") and _f(r[1]) is not None:
                emb[r[0]] = _f(r[1])
    cols = ["caja", "deudores", "inventario", "bienes_uso", "proveedores", "deuda_bancaria", "patrimonio", "activo_total", "pasivo_total",
            "capital_trabajo_operativo", "deuda_corteva_usd", "dias_cobro", "dias_inventario", "dias_proveedores", "costo_ventas_12m_usd",
            "facturacion_12m_usd", "compras_12m_usd", "ebit_operativo", "nopat", "nopat_12m", "ventas_12m", "res_ventas_totales", "tc_cierre"]
    s = {"leido": dt.datetime.now().isoformat(timespec="minutes"), "metricas": {k: {c: v.get(c) for c in cols} for k, v in m.items()},
         "repetible": {"anual": rep["anual"], "generado": rep.get("generado")}, "embi": emb}
    DATOS.mkdir(exist_ok=True)
    SNAP.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
    return s


def insumos() -> dict:
    R = {x["ej"]: x for x in json.load(open(RAIZ / "rentabilidad" / "roic_descompuesto.json", encoding="utf-8"))}
    CF = json.load(open(RAIZ / "financiamiento" / "datos" / "costo_financiamiento.json", encoding="utf-8"))
    bi = _leer_bi() if (BI / "metricas" / "metricas_mensuales.csv").exists() else json.load(open(SNAP, encoding="utf-8"))
    ltm = None
    p = RAIZ / "pentagono" / "datos" / "serie.json"
    if p.exists():
        ltm = json.load(open(p, encoding="utf-8"))["meses"][-1]
    web = {}
    p = DATOS / "comparables_web.json"
    if p.exists():
        web = json.load(open(p, encoding="utf-8"))
    return dict(R=R, CF=CF, bi=bi, ltm=ltm, web=web)


def _mercado_anual():
    p = DATOS / "mercado_anual.json"
    return json.load(open(p, encoding="utf-8")) if p.exists() else None


def tasa_real_anual(tz_full) -> list:
    """Tasa real de mercado de cada ejercicio, con el mismo armado que el Ku vigente: Rf, ERP y EMBI promedio del ejercicio,
    βu y (1 − R²) y primas de tamaño e iliquidez una sola vez; a real con el break-even de EE.UU. del ejercicio."""
    MA = _mercado_anual()
    if not MA:
        return []
    m = tz_full["mercado"]
    bu, r2, pr = m["beta_u"]["valor"], m["r2"]["valor"], m["tamano"]["valor"] + m["iliquidez"]["valor"]
    bp = m["beta_pais"]["valor"]
    out = []
    for f_ in MA["anual"]:
        if None in (f_["rf"], f_["erp"], f_["embi"], f_["pi_esperada"]):
            continue
        ku = f_["rf"] + f_["embi"] + bp * bu * (1 - r2) * f_["erp"] + pr
        col = "/".join(f_["erp_columna"])
        out.append(dict(ej=f_["ej"], tasa_real=(1 + ku) / (1 + f_["pi_esperada"]) - 1, ku_nominal=ku, rf=f_["rf"], erp=f_["erp"], embi=f_["embi"],
                        pi_esperada=f_["pi_esperada"], en_curso=f_["en_curso"], n=f_["n"],
                        fuente=f"Rf: FRED DGS10; ERP: Damodaran ERPbymonth ({col}); EMBI: riesgo_pais.csv; π: FRED T10YIE; promedios julio–junio"
                               + (" (EJ27: jul-26 a la fecha)" if f_["en_curso"] else "")))
    return out


def _cifra(v, formula, fuente, **k):
    return dict(valor=v, formula=formula, fuente=fuente, **k)


# ------------------------------------------------------------------------------------------------------------------ tasas
def _mercado(I) -> dict:
    """Rf, ERP y EMBI vigentes: los de la web si están; si no, el último EMBI del BI y Rf/ERP del estudio 4.1."""
    web, emb = I["web"], I["bi"]["embi"]
    mk = web.get("mercado", {})
    dm = web.get("damodaran", {})
    rf = mk.get("rf_10y", {})
    rf_v = _f(rf.get("valor")) if isinstance(rf, dict) else None
    if rf_v and rf_v > 1:
        rf_v /= 100
    em = mk.get("embi_ar", {})
    em_v = _f(em.get("valor")) if isinstance(em, dict) else None
    if em_v and em_v > 1:
        em_v = em_v / 10000 if em_v > 50 else em_v / 100
    ult = max(emb)
    x = dm.get("erp_implicita_eeuu") or {}
    erp_v = _f(x.get("erp_t12m_payout_ajustado")); erp_src = f"{x.get('url_serie') or x.get('url')} (al {x.get('fecha')}, flujo de 12 meses con payout ajustado)" if erp_v else None
    return dict(
        rf=_cifra(rf_v or 0.0524, "Rendimiento del Treasury de EE.UU. a 10 años",
                  (f"{rf.get('url')} ({rf.get('fecha')})" if rf_v else "estudio 4.1: Treasury 10Y al 01/10/2026 (" + F["estudio_41"] + ")")),
        erp=_cifra(erp_v or 0.042, "Prima de riesgo de mercado implícita de EE.UU. (Damodaran)",
                   erp_src or "estudio 4.1: Damodaran implied ERP 01/10/2026 (" + F["estudio_41"] + ")"),
        # base: promedio mensual confirmado (mismo criterio que la serie de Rentabilidad); el dato diario de la web va como sensibilidad
        embi=_cifra(emb[ult] / 10000, "Spread del EMBI Argentina, promedio del último mes cerrado (en tanto por uno)",
                    f"{F['riesgo_pais']}, {ult}: {emb[ult]:.0f} pb",
                    nota=(f"Dato diario {em.get('fecha')}: {em.get('valor')} pb ({em.get('url')}); {em.get('nota')} Va como sensibilidad, no como base, hasta confirmarlo." if em_v else None)),
        embi_spot=em_v,
        embi_bi=dict(mes=ult, pb=emb[ult]),
    )


def _comparables(I) -> dict:
    web = I["web"]
    filas, out = [], []
    for c in web.get("comparables", []):
        bl, mc, d, ca, t = (_f(c.get(k)) for k in ("beta_l", "market_cap_musd", "deuda_musd", "caja_musd", "tasa_t"))
        de = _f(c.get("de_mercado"))
        if de is None and mc and d is not None:
            de = d / mc
        t = (t / 100 if t and t > 1 else t) if t is not None else 0.25
        nota = (c.get("nota") or "").lower() + " " + (c.get("empresa") or "").lower()
        motivo = None
        if bl is None or de is None:
            motivo = "sin datos"
        elif "judicial" in nota or "descart" in nota or de > 5:
            motivo = "en reestructuración o recuperación judicial"
        elif bl < 0.35:
            motivo = "beta no informativa (< 0,35 o negativa; la fuente no dice contra qué índice)"
        excl = motivo is not None
        bu = bl / (1 + (1 - t) * de) if not excl else None
        buc = (bu / (1 - ca / (mc + (d or 0))) if (bu is not None and ca is not None and mc) else bu)
        filas.append(dict(empresa=c.get("empresa"), ticker=c.get("ticker"), bolsa=c.get("bolsa"), pais=c.get("pais"), segmento=c.get("segmento"),
                          beta_l=bl, de=de, t=t, beta_u=bu, beta_u_caja=buc, usado=not excl, motivo_exclusion=motivo, url=c.get("url"), metodo=c.get("metodo_beta"), nota=c.get("nota")))
        if not excl and buc is not None:
            out.append(buc)
    seg = {}
    for f_ in filas:
        if f_["usado"] and f_["beta_u_caja"] is not None:
            seg.setdefault(f_["segmento"] or "otro", []).append(f_["beta_u_caja"])
    med = st.median(out) if out else None
    return dict(filas=filas, n=len(out), mediana=med, por_segmento={k: dict(n=len(v), mediana=st.median(v)) for k, v in seg.items()},
                formula="βu = βL / [1 + (1 − t)·D/E] (Hamada, D/E de mercado); corregida por caja: βu / (1 − caja / (E + D)); mediana del panel",
                fuente=F["web"], damodaran=web.get("damodaran"))


def beta_contable(I) -> dict:
    """ROIC de DESAB por ejercicio contra el rendimiento del mercado julio–junio (S&P 500 con dividendos, y MSCI EM si está)."""
    R = I["R"]; idx = I["web"].get("indices", {})
    res = {}
    for nom, serie in idx.items():
        if not isinstance(serie, dict):
            continue
        niv = {int(k[:4]): _f(v) for k, v in serie.items() if k[:4].isdigit() and _f(v)}
        xs, ys, ej = [], [], []
        for e in sorted(R):
            if e in niv and e - 1 in niv and R[e]["roic"] is not None:
                xs.append(niv[e] / niv[e - 1] - 1); ys.append(R[e]["roic"]); ej.append(e)
        if len(xs) < 6:
            continue
        n = len(xs); mx, my = sum(xs) / n, sum(ys) / n
        sxx = sum((x - mx) ** 2 for x in xs); sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        b = sxy / sxx; a = my - b * mx
        sse = sum((y - a - b * x) ** 2 for x, y in zip(xs, ys))
        se = sqrt(sse / (n - 2) / sxx); r2 = 1 - sse / sum((y - my) ** 2 for y in ys)
        res[nom] = dict(beta=b, se=se, t=b / se if se else None, r2=r2, n=n, ejercicios=ej, url=serie.get("url"),
                        significativa=abs(b / se) > 2.1 if se else False)
    return dict(resultado=res, formula="ROIC_EJ = a + β·R_mercado(julio–junio) + e, MCO; ROIC de la serie (operativo, sin deuda) ⇒ β contable desapalancada",
                fuente=F["serie"] + "; índices: " + F["web"],
                lectura="Con 16 ejercicios y un ROIC dominado por la macro argentina, la β contable sirve sólo de control: si no es significativa no reemplaza a la bottom-up.")


def tasas(I) -> dict:
    R = I["R"]; x = R[max(R)]; CF = I["CF"]
    mk = _mercado(I); cp = _comparables(I)
    rf, erp, embi = mk["rf"]["valor"], mk["erp"]["valor"], mk["embi"]["valor"]
    from valuacion import beta_pais as BP
    bpj = BP.leer()
    r2, bp = bpj["r2"], bpj["beta_pais"]
    bp_src = bpj.get("fuente") or F["pereiro"]
    tam, ili = 0.03, 0.02
    bu = cp["mediana"]; bu_src = "mediana de comparables cotizantes (" + F["web"] + ")"
    if bu is None:
        bu = 0.80; bu_src = "Damodaran ene-2026, Retail (Distributors), βu 0,80 (" + F["estudio_41"] + ")"
    # correlación para la beta total: del MISMO universo que la βu (panel global de agro; su mediana ≈ βu Global Farming de
    # Damodaran 0,465). Dividir una βu global por la ρ de EE.UU. mezcla dos universos.
    rho, rho_src = None, None
    dm = I["web"].get("damodaran") or {}
    for univ in ("Global", "EEUU"):
        try:
            tb = dm["beta_total"][univ]
            rho = _f(tb["Farming/Agriculture"]["correlacion_mercado"])
            rho_src = (f"Damodaran {tb['url'].rsplit('/', 1)[-1]} ene-2026, Farming/Agriculture {univ} "
                       f"(n {tb['Farming/Agriculture'].get('n_empresas')}, βu {tb['Farming/Agriculture'].get('beta_u')}): mismo universo que la βu del panel")
            break
        except (KeyError, TypeError):
            continue
    if rho is None:
        rho = 1.0235 / 3.4117; rho_src = "implícita en el estudio 4.1: β 1,0235 / β total 3,4117 (" + F["estudio_41"] + ")"
    ban = CF["bancos"]["2026"]
    kd_costo = ban["tasa"] / (1 - ban["peso_tasa_cero"])
    Db, E, Dp = max(x["banco"], 0), x["patrimonio_fuente"], x["Dprov"] + x["prov_sin"]
    de = Db / E
    ku = rf + embi + bp * bu * (1 - r2) * erp + tam + ili
    bl = bu * (1 + (1 - T) * de)
    ke = rf + embi + bp * bl * (1 - r2) * erp + tam + ili
    wacc_b = ke * E / (E + Db) + kd_costo * (1 - T) * Db / (E + Db)
    V = E + Db + Dp
    wacc_todas = ke * E / V + kd_costo * (1 - T) * (Db + Dp) / V
    btot = bu / rho; btot_l = btot * (1 + (1 - T) * de)
    # Pereiro (cap. 4): la β total armada con comparables grandes y cotizados sólo corrige iliquidez → se deja el tamaño, se saca la iliquidez
    ke_dueno = rf + embi + bp * btot_l * (1 - r2) * erp + tam
    # Damodaran (cap. 24): la β total ya captura todo el riesgo propio → sin tamaño ni (1 − R²) ni βpaís; la iliquidez va aparte
    ke_dueno_dam = rf + embi + btot_l * erp
    prov = CF["proveedores"]["2026"]
    ip_ef = prov["tasa_efectiva"]
    MA = _mercado_anual()
    if MA:
        pi_f, pi_v = MA["vigente"]["pi_esperada"]; MA_F = MA["fuentes"]["pi"]
    else:
        pi_v, pi_f, MA_F = 0.023, "supuesto de motor_cfroi", "valuacion/motor_cfroi.py DEF pi_e"
    return dict(
        efectivo=dict(
            wacc=_cifra(x["wacc"], "Σ wᵢ·costoᵢ después de impuestos sobre todas las fuentes: PN a Ke, bancos a 6,53 %, proveedores con interés a 6,31 %, proveedores sin costo a 0", F["serie"]),
            wacc_con_costo=_cifra(x["wacc_cc"], "mismo cálculo sólo sobre las fuentes con costo", F["serie"]),
            ke=_cifra(x["ke"], "tabla única (parametros_capital.py, 29/11/2026): Rf + EMBI + βpaís·βL·(1 − R²)·ERP + tamaño + iliquidez, con Rf, ERP y EMBI promedio del ejercicio (βL con D = bancos)", F["serie"]),
            ku=_cifra(x["ku"], "la misma fórmula con βu (tabla única), promedio del ejercicio", F["serie"]),
            kd_bancos=_cifra(x["kd"], "interés devengado ÷ saldo promedio de la cartera real de préstamos EJ26 (14 % del saldo a tasa 0)", F["costo"]),
            i_proveedores=_cifra(ip_ef, "interés de los planes de compra ÷ saldo equivalente de proveedores EJ26 (2,16 M sobre 50,2 M)", F["costo"]),
            pesos=dict(patrimonio=x["w_eq"], bancos=x["w_banco"], prov_con_costo=x["w_prov_con"], prov_sin_costo=x["w_prov_sin"]),
            uso="Medir el EVA del ejercicio: EVA = NOPAT − WACC efectivo × K. Es el costo que DESAB pagó.",
        ),
        mercado=dict(
            rf=mk["rf"], erp=mk["erp"], embi=mk["embi"],
            r2=_cifra(r2, "R² = parte de la volatilidad de la bolsa argentina en USD que explica el riesgo país (retornos de ARGT contra la variación del EMBI). (1 − R²) escala la prima de mercado, no el riesgo país: evita contar dos veces el riesgo argentino", bp_src,
                      nota="No es el R² del Merval contra el S&P 500. El libro (1994–2000) daba 0,44. La serie de Rentabilidad (EVA) usa 0,70 = (1 − R² 0,30) y no se toca."),
            beta_pais=_cifra(bp, "βpaís = pendiente de los retornos mensuales en USD de la bolsa argentina (ARGT) contra el S&P 500", bp_src,
                             nota="Lleva la βu de comparables globales al mercado argentino (Pereiro ec. 3.10). El MSCI Argentina pesa mucho MercadoLibre: puede sobrestimar la relación con el S&P 500."),
            beta_u=_cifra(bu, "βu bottom-up", bu_src),
            tamano=_cifra(tam, "prima por tamaño en la tasa", F["jpr"]),
            iliquidez=_cifra(ili, "prima por iliquidez en la tasa (por eso no hay DLOM)", F["jpr"]),
            ku=_cifra(ku, "Ku = Rf + EMBI + βpaís·βu·(1 − R²)·ERP + tamaño + iliquidez", "Pereiro (CAPM híbrido ajustado) con las cifras de arriba"),
            ku_real=_cifra((1 + ku) / (1 + pi_v) - 1, f"(1 + Ku) / (1 + π esperada de EE.UU.) − 1, π = break-even a 10 años {pi_v:.2%} ({pi_f})", MA_F),
            kd=_cifra(kd_costo, "tasa de los préstamos bancarios con costo EJ26 = 6,53 % ÷ (1 − 13,5 % del saldo a tasa 0)", F["costo"],
                      nota="Es el costo de reemplazo observado de una deuda en USD. El subsidio de los proveedores se mide contra esta tasa."),
            de=_cifra(de, "D/E con D = bancos (5,56) y E = patrimonio fuente (12,93) EJ26; los proveedores van por el APV", F["serie"]),
            beta_l=_cifra(bl, "βL = βu·[1 + (1 − T)·D/E], T = 35 %", "Hamada"),
            ke=_cifra(ke, "Ke = Rf + EMBI + βpaís·βL·(1 − R²)·ERP + tamaño + iliquidez", "Pereiro"),
            wacc_bancos=_cifra(wacc_b, "Ke·E/(E + Db) + kd·(1 − T)·Db/(E + Db), proveedores fuera (van como subsidio en el APV)", "cálculo propio"),
            wacc_todas=_cifra(wacc_todas, "Ke·E/V + kd·(1 − T)·(Db + Dprov)/V: todas las fuentes valuadas a su costo de oportunidad", "cálculo propio"),
        ),
        beta_total=dict(
            rho=_cifra(rho, "correlación de los comparables con el mercado", rho_src),
            beta_total_u=_cifra(btot, "β total = βu / ρ (Damodaran, dueño no diversificado)", "Damodaran, Investment Valuation cap. 24"),
            beta_total_l=_cifra(btot_l, "β total reapalancada con D/E bancario", "Hamada"),
            ke_dueno=_cifra(ke_dueno, "Rf + EMBI + βpaís·β total L·(1 − R²)·ERP + tamaño. La β total reemplaza la prima de iliquidez; el tamaño queda porque los comparables son grandes y cotizados", "Pereiro cap. 4 (método del Ku: no se mezcla con Damodaran)"),
            ke_dueno_damodaran=_cifra(ke_dueno_dam, "Rf + EMBI + β total L·ERP, sin tamaño ni (1 − R²) ni βpaís; la iliquidez se descuenta aparte del valor", "Damodaran, Investment Valuation cap. 24",
                                      nota="Sólo como contraste: la β total con la prima de tamaño, o con tamaño e iliquidez, cuenta dos veces el mismo riesgo."),
            lectura="Es el retorno que pediría un dueño con todo su patrimonio en DESAB. Sirve para decidir dividendos y venta, no para el EVA.",
        ),
        comparables=cp,
        contable=beta_contable(I),
        por_que_no_se_mezclan=[
            f"El WACC efectivo ({x['wacc']:.2%}) pondera un 23 % de proveedores sin costo y otro 50 % a {x['i_prov']:.2%}: es el precio de las fuentes que DESAB consiguió, no el retorno que un inversor exige por el riesgo del negocio.",
            f"Descontar el flujo a {x['wacc']:.2%} capitaliza a perpetuidad el crédito barato de Corteva como si fuera tan seguro como el negocio y a la vez le pone al negocio un costo menor que el Rf + EMBI ({rf + embi:.2%}). Ninguna tasa en USD de riesgo argentino puede estar debajo de ese piso.",
            f"Para valuar se descuenta el flujo operativo al Ku de mercado ({ku:.2%}) y el beneficio de los proveedores se suma aparte como subsidio: (kd {kd_costo:.2%} − i {ip_ef:.2%}) × (1 − T) × saldo. Así se ve cuánto del valor depende de esa relación.",
            "El EVA con el WACC efectivo responde «¿cubrió el negocio lo que pagó por su financiamiento?». El APV con Ku responde «¿cuánto vale?». Son preguntas distintas y las dos cifras se informan juntas.",
        ],
    )


# ------------------------------------------------------------------------------------------------------------------ Altman / Merton
def bre(z: float) -> str:
    for nom, med in BRE:
        if z >= med:
            return nom
    return "CC/D"


def pd_bre(z: float) -> tuple[float | None, float | None, str]:
    """PD acumulada a 1 y 5 años por el grado del BRE. Sobre BBB el libro no da tasas a 1 y 5 años: se informa la de BBB como techo."""
    g = bre(z)
    for k in ("CCC", "BBB", "BB", "B"):
        if g.startswith(k) and not (k == "B" and g.startswith("BB")) and not (k == "BB" and g.startswith("BBB")):
            return (*PD_GRADO[k], g)
    if g == "CC/D":
        return (None, None, g)
    return (*PD_GRADO["BBB"], g + " (techo BBB)")


def zpp(TA, PN, BU, EBIT):
    TL = max(TA - PN, 1e-9)
    x1, x2, x3, x4 = (PN - BU) / TA, PN / TA, EBIT / TA, PN / TL
    return dict(x1=x1, x2=x2, x3=x3, x4=x4, z=3.25 + 6.56 * x1 + 3.26 * x2 + 6.72 * x3 + 1.05 * x4)


def merton(V, D, sigma=0.245, r=0.042, Tm=1.0):
    if V <= 0 or D <= 0:
        return dict(dd=None, pd=None, call=max(V - D, 0))
    d1 = (log(V / D) + (r + sigma * sigma / 2) * Tm) / (sigma * sqrt(Tm)); d2 = d1 - sigma * sqrt(Tm)
    return dict(dd=d2, pd=N_(-d2), call=V * N_(d1) - D * exp(-r * Tm) * N_(d2))


def _ej(mes):
    y, m = int(mes[:4]), int(mes[5:7])
    return y + (m >= 7)


def altman_merton(I) -> dict:
    M = I["bi"]["metricas"]; rep = {a["ej"]: a for a in I["bi"]["repetible"]["anual"]}
    ebit = {}; ebit_rep = {}
    for mes, v in M.items():
        ebit[_ej(mes)] = ebit.get(_ej(mes), 0) + (v["ebit_operativo"] or 0)
    filas = []
    for e in range(2011, 2027):
        b = M.get(f"{e}-06")
        if not b:
            continue
        TA, PN, BU, PAS = b["activo_total"], b["patrimonio"], b["bienes_uso"], b["pasivo_total"]
        z = zpp(TA, PN, BU, ebit[e])
        er = rep.get(e, {}).get("repetible")
        zr = zpp(TA, PN, BU, er) if er is not None else None
        p1, p5, g = pd_bre(z["z"])
        mt = merton(TA, PAS)
        filas.append(dict(ej=e, TA=TA, PN=PN, BU=BU, pasivo=PAS, ebit=ebit[e], ebit_repetible=er, **{k: z[k] for k in ("x1", "x2", "x3", "x4")},
                          z=z["z"], z_repetible=zr["z"] if zr else None, bre=g, pd1=p1, pd5=p5, bre_repetible=bre(zr["z"]) if zr else None,
                          merton_dd=mt["dd"], merton_pd=mt["pd"], balance_confiable=e >= 2016))
    conf = [f_["z"] for f_ in filas if f_["balance_confiable"]]
    confr = [f_["z_repetible"] for f_ in filas if f_["balance_confiable"] and f_["z_repetible"] is not None]
    # serie mensual para la banda propia (EBIT de 12 meses móviles)
    meses = sorted(M); zm = []
    for i, mes in enumerate(meses):
        if i < 11 or int(mes[:4]) < 2016:
            continue
        b = M[mes]; e12 = sum((M[meses[j]]["ebit_operativo"] or 0) for j in range(i - 11, i + 1))
        if b["activo_total"] and b["activo_total"] > 1:
            zm.append(dict(mes=mes, z=zpp(b["activo_total"], b["patrimonio"], b["bienes_uso"], e12)["z"]))
    zs = sorted(x["z"] for x in zm)
    pct = lambda q: zs[min(len(zs) - 1, max(0, round(q * (len(zs) - 1))))]
    ult = zm[-1]
    sig = [0.15, 0.245, 0.35]
    b26 = M["2026-06"]
    sens = [dict(sigma=s, **merton(b26["activo_total"], b26["pasivo_total"], s)) for s in sig]
    return dict(
        anual=filas,
        formula="Z″ = 3,25 + 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4; X1 = (PN − bienes de uso)/activo (capital de trabajo: activo corriente − pasivo, todo el pasivo es corriente); "
                "X2 = PN/activo (el BI no separa resultados acumulados); X3 = EBIT/activo; X4 = PN/pasivo (libro). BRE por medianas; PD por mortalidad acumulada del grado.",
        adaptacion=["Balances en USD a TC de cierre (sin inflación argentina).",
                    "Z″ repetible: X3 con el EBIT repetible (sin tenencia, remedición, intereses en pesos ni licuación) para no premiar rentas de la macro.",
                    "EJ11–EJ15 se muestran pero no se usan: el balance reconstruido desde movimientos da patrimonio negativo y deudores negativos (sin saldos iniciales en el ERP).",
                    "Calibración propia: DESAB no tuvo un default, así que la historia no permite estimar la PD; fija la banda de alerta con los percentiles mensuales jul-2016–oct-2026."],
        calibracion=dict(n_meses=len(zs), p10=pct(0.10), p25=pct(0.25), mediana=pct(0.5), p75=pct(0.75), minimo=zs[0], min_mes=min(zm, key=lambda x: x["z"])["mes"],
                         ultimo=ult, media_anual=st.mean(conf), media_anual_repetible=st.mean(confr) if confr else None,
                         alerta=f"Alerta propia: Z″ < {pct(0.10):.2f} (percentil 10 de DESAB). Alerta de Altman: BRE B o peor (Z″ < 4,81).",
                         fuente=F["metricas"]),
        merton=dict(formula="DD = [ln(V/D) + (r − σ²/2)·T]/(σ√T), PD = N(−DD); V = activo contable, D = pasivo total (todo vence en el año), r = Rf 4,2 %, T = 1",
                    sigma_fuente=F["apv_previo"], sensibilidad_ej26=sens, fuente=F["metricas"]),
        zonas=dict(bre=BRE, pd=PD_GRADO, fuente_bre=F["altman_bre"], fuente_pd=F["altman_pd"]),
    )


# ------------------------------------------------------------------------------------------------------------------ calidad
def calidad(I) -> dict:
    R = I["R"]; rep = {a["ej"]: a for a in I["bi"]["repetible"]["anual"]}
    filas, prev = [], None
    for e in sorted(R):
        x = R[e]
        dk = (x["K"] - prev["K"]) if prev else None
        fcff = (x["nopat_aj"] - dk) if dk is not None else None
        fcff_r = (x["nopat_rep_aj"] - dk) if dk is not None else None
        kav = (x["K"] + prev["K"]) / 2 if prev else None
        a = rep.get(e, {})
        filas.append(dict(ej=e, nopat=x["nopat_aj"], nopat_repetible=x["nopat_rep_aj"], dK=dk, fcff=fcff, fcff_repetible=fcff_r,
                          conversion=(fcff / x["nopat_aj"]) if (fcff is not None and x["nopat_aj"] > 0) else None,
                          devengados_sobre_capital=(dk / kav) if (dk is not None and kav and kav > 5) else None,
                          informado=a.get("informado"), repetible=a.get("repetible"), tenencia=a.get("tenencia"), remedicion=a.get("remedicion"),
                          intereses=a.get("intereses"), licuacion=a.get("licuacion"), rentas=a.get("rentas")))
        prev = x
    sel = [f_ for f_ in filas if 2019 <= f_["ej"] <= 2026]
    tot = {k: sum((f_[k] or 0) for f_ in sel) for k in ("informado", "repetible", "tenencia", "remedicion", "intereses", "licuacion", "nopat", "fcff", "dK")}
    # persistencia del ROIC repetible: ROIC_t = a + φ·ROIC_{t−1}
    rr = [(R[e - 1]["roic_rep"], R[e]["roic_rep"]) for e in sorted(R) if e - 1 in R and R[e]["roic_rep"] is not None and R[e - 1]["roic_rep"] is not None and e >= 2015]
    xs, ys = zip(*rr); mx, my = st.mean(xs), st.mean(ys)
    phi = sum((a - mx) * (b - my) for a, b in rr) / sum((a - mx) ** 2 for a in xs)
    return dict(
        anual=filas, ej19_26=tot,
        persistencia=dict(phi=phi, n=len(rr), formula="ROIC repetible_t = a + φ·ROIC repetible_(t−1), EJ15–EJ26; φ cerca de 0 = poco persistente (fade rápido)"),
        formulas=dict(fcff="FCFF = NOPAT ajustado − ΔK (K = capital operativo bruto: deudores + stock + bienes de uso + caja operativa)",
                      devengados="Devengados = NOPAT − flujo operativo = ΔK; ratio de Sloan = ΔK / K promedio",
                      conversion="Conversión en caja = FCFF / NOPAT (sólo con NOPAT positivo)",
                      repetible="Informado = repetible + tenencia + remedición + intereses en pesos + licuación + brecha (brecha = 0, no significativa)"),
        fuentes=[F["serie"], F["repetible"]],
    )


# ------------------------------------------------------------------------------------------------------------------ Donaldson
def _pctl(v, q):
    v = sorted(x for x in v if x is not None)
    return v[min(len(v) - 1, max(0, round(q * (len(v) - 1))))] if v else None


def donaldson(I, cb0=None, db0=None) -> dict:
    """Flujo de recesión de 12 meses desde el Período Cero (30/6/2026). Límites adversos de la historia mensual jul-2016–oct-2026."""
    M = I["bi"]["metricas"]; meses = [m for m in sorted(M) if m >= "2016-07"]
    b = M["2026-06"]
    S0 = b["facturacion_12m_usd"]; cv0 = b["costo_ventas_12m_usd"]; co0 = b["compras_12m_usd"]
    caja0 = b["caja"] if cb0 is None else cb0
    Db = b["deuda_bancaria"] if db0 is None else db0
    R = I["R"]; x = R[2026]
    m0 = x["nopat_rep_aj"] / x["ventas"]
    cobro0, inv0, prov0 = b["dias_cobro"], b["dias_inventario"], b["dias_proveedores"]
    # límites de la historia: cambios a 12 meses (Donaldson mide el desvío desde el Período Cero, no el nivel de otra época).
    # El capital de trabajo se toma neto (deudores + stock − proveedores, en días de venta) porque sus partes se mueven juntas:
    # cuando suben los deudores sube también el crédito de Corteva. Tomar cada parte en su peor percentil a la vez contaría un
    # escenario que la historia no muestra.
    rep = {a["ej"]: a for a in I["bi"]["repetible"]["anual"]}
    var, dnw = [], []
    nwd = lambda c: c["capital_trabajo_operativo"] / c["facturacion_12m_usd"] * 365
    for m in meses:
        y, mm = int(m[:4]), m[5:]
        a, c = M.get(f"{y - 1}-{mm}"), M[m]
        if not a:
            continue
        if a["facturacion_12m_usd"] and c["facturacion_12m_usd"]:
            var.append(c["facturacion_12m_usd"] / a["facturacion_12m_usd"] - 1)
            if a["capital_trabajo_operativo"] is not None and c["capital_trabajo_operativo"] is not None:
                dnw.append(nwd(c) - nwd(a))
    dmg = [rep[e]["margen_rep_ventas"] - rep[e - 1]["margen_rep_ventas"] for e in range(2012, 2027) if e in rep and e - 1 in rep
           and rep[e].get("margen_rep_ventas") is not None and rep[e - 1].get("margen_rep_ventas") is not None]
    nw0 = nwd(b)
    lim = dict(
        ventas=dict(mpa=_pctl(var, 0.10), mal=min(var), unidad="variación a 12 meses de la facturación de 12 meses, jul-2016–oct-2026 (percentil 10 y mínimo)"),
        margen=dict(mpa=m0 + _pctl(dmg, 0.10), mal=m0 + min(dmg), unidad="margen repetible EJ26 + caída anual del margen repetible EJ12–EJ26 (percentil 10 y mínima)"),
        capital_trabajo_dias=dict(base=nw0, mpa=nw0 + _pctl(dnw, 0.90), mal=nw0 + max(dnw), unidad="(deudores + stock − proveedores)/ventas × 365; suba a 12 meses (percentil 90 y máxima)"),
        dias_partes=dict(cobro=cobro0, inventario=inv0, proveedores=prov0, nota="sólo informativo: las partes no se estresan por separado"),
    )
    capex = 0.6677   # amortización EJ26 en USD como reposición mínima (valuacion/base.py SEMILLA amort_usd)
    i_b = I["CF"]["bancos"]["2026"]["tasa"]

    def flujo(fv, fd, ff, D):
        sv = S0 * (1 + (lim["ventas"][fv] if fv != "base" else 0.0))
        m = lim["margen"][fv] if fv != "base" else m0
        nw1 = sv * lim["capital_trabajo_dias"][fd] / 365
        nwc0 = b["capital_trabajo_operativo"]
        nop = sv * m
        serv = D * i_b + (D if ff == "no_renueva" else 0.0)
        ncf = nop - (nw1 - nwc0) - capex
        return dict(ventas=sv, margen=m, nopat=nop, d_capital_trabajo=nw1 - nwc0, capex=capex, ncf_sin_deuda=ncf, servicio=serv, cb_r=caja0 + ncf - serv)

    esc = []
    for fv in ("base", "mpa", "mal"):
        for fd in ("mpa", "mal"):
            for ff in ("renueva", "no_renueva"):
                r = flujo(fv, fd, ff, Db)
                cmin = CAJA_MIN   # auditoría 24/11/2026: la caja mínima de la plataforma (config.CAJA_MINIMA, 2,95 M), no 1,43 escrita a mano
                # techo: D tal que CB_r = caja mínima
                unit = i_b + (1.0 if ff == "no_renueva" else 0.0)
                techo = (caja0 + r["ncf_sin_deuda"] - cmin) / unit
                esc.append(dict(ventas_margen=fv, capital_trabajo=fd, financiamiento=ff, **r, insolvente=r["cb_r"] <= 0, inadecuado=r["cb_r"] < cmin,
                                techo_deuda=techo if ff == "no_renueva" else None, margen_deuda=(techo - Db) if ff == "no_renueva" else None,
                                reserva_faltante=max(0.0, cmin - r["cb_r"])))
    mpa = next(e for e in esc if e["ventas_margen"] == "mpa" and e["capital_trabajo"] == "mpa" and e["financiamiento"] == "renueva")
    mpa_nr = next(e for e in esc if e["ventas_margen"] == "mpa" and e["capital_trabajo"] == "mpa" and e["financiamiento"] == "no_renueva")
    mal = next(e for e in esc if e["ventas_margen"] == "mal" and e["capital_trabajo"] == "mal" and e["financiamiento"] == "no_renueva")
    return dict(
        periodo_cero=dict(fecha="2026-06-30", caja=caja0, deuda_bancaria=Db, ventas_12m=S0, costo_ventas_12m=cv0, compras_12m=co0, dias=dict(cobro=cobro0, inventario=inv0, proveedores=prov0),
                          margen_repetible=m0, fuente=F["metricas"]),
        limites=lim, escenarios=esc,
        techo=dict(mas_probable_sin_renovacion=mpa_nr["techo_deuda"], maximo_adverso=mal["techo_deuda"], deuda_actual=Db,
                   margen_sin_renovacion=mpa_nr["margen_deuda"], reserva_faltante_mas_probable=mpa["reserva_faltante"], reserva_faltante_sin_renovacion=mpa_nr["reserva_faltante"],
                   reserva_faltante_maximo=mal["reserva_faltante"], caja_minima=CAJA_MIN,
                   lectura="Techo = deuda bancaria que se puede servir si los bancos no renuevan (amortización + interés en el año de recesión). Con renovación sólo pesa el interés; "
                           "ahí lo que mide el riesgo es la reserva líquida que falta para no quedar debajo de la caja mínima."),
        n_insolvencia=sum(e["insolvente"] for e in esc), n_inadecuacion=sum(e["inadecuado"] for e in esc),
        formula="CB_r = CB_0 + NOPAT_r − Δcapital de trabajo_r − reposición − servicio de deuda; capital de trabajo neto = ventas_r × días netos_r / 365; "
                "techo de deuda D* = (CB_0 + NCF_r − caja mínima)/(i + fracción que no se renueva). Límite más probable = percentil 10 (o 90) de jul-2016–oct-2026; máximo adverso = el peor mes.",
        fuente=[F["donaldson"], F["metricas"], F["costo"]],
    )


# ------------------------------------------------------------------------------------------------------------------ proyección y APV
def base_proy(I) -> dict:
    R = I["R"]; x = R[2026]; M = I["bi"]["metricas"]; b = M["2026-06"]; CF = I["CF"]
    Dp = x["Dprov"] + x["prov_sin"]; Db = max(x["banco"], 0)
    caja_exc = x["patrimonio_fuente"] + Dp + Db - x["K"]
    return dict(S0=x["ventas"], K0=x["K"], Dp0=Dp, Db0=Db, PN0=x["patrimonio_fuente"], exc0=caja_exc, m0=x["nopat_rep_aj"] / x["ventas"], ks0=x["K"] / x["ventas"],
                dps0=Dp / x["ventas"], sp0=Dp / x["K"], ip=CF["proveedores"]["2026"]["tasa_efectiva"], ib=CF["bancos"]["2026"]["tasa"],
                TA0=b["activo_total"], PAS0=b["pasivo_total"], PNb0=b["patrimonio"], BU0=b["bienes_uso"])


def proyectar(B0: dict, tz: dict, p: dict) -> dict:
    """5 ejercicios (EJ27–EJ31) + perpetuidad. p: g, margen[5], ks[5], dps (proveedores/ventas), payout, g_term, phi, sigma."""
    ku, kd = tz["ku"], tz["kd"]
    S, Kp, PN, Db, exc = B0["S0"], B0["K0"], B0["PN0"], B0["Db0"], B0["exc0"]
    filas = []
    for t in range(1, 6):
        S *= 1 + p["g"]
        m, ks = p["margen"][t - 1], p["ks"][t - 1]
        NOP, K = S * m, S * ks
        Dp = min(S * p["dps"], p.get("sp_max", B0["sp0"]) * K)   # crédito de compras, sin superar la parte del capital que hoy financia
        ip = p.get("ip", B0["ip"])
        Int = ip * Dp + B0["ib"] * Db
        RN = NOP - Int * (1 - T)
        if p["payout"] == "excedente":       # se reparte la caja que sobra después de cancelar los bancos
            gap0 = K - Dp - (PN + RN)
            Div = max(0.0, -gap0 - p.get("caja_reserva", 0.0))
        else:
            Div = max(RN, 0) * p["payout"]
        PN = PN + RN - Div
        gap = K - Dp - PN                    # lo que falta financiar con bancos (o sobra como caja)
        Db_n = max(gap, p.get("db_min", 0.0)); exc = Db_n - gap
        Db = Db_n
        FCFF = NOP - (K - Kp)
        TA = B0["TA0"] + (K - B0["K0"]) + (exc - B0["exc0"])
        PNb = B0["PNb0"] + (PN - B0["PN0"])
        BU = B0["BU0"] * S / B0["S0"]
        z = zpp(TA, PNb, BU, NOP / (1 - T))
        p1, p5, g_ = pd_bre(z["z"])
        mt = merton(TA, TA - PNb, p.get("sigma", 0.245))
        filas.append(dict(t=t, ej=2026 + t, S=S, NOP=NOP, K=K, roic=NOP / Kp, Dp=Dp, Db=Db, exceso_caja=exc, Int=Int, RN=RN, dividendos=Div, PN=PN,
                          FCFF=FCFF, TS=T * min(Int, max(NOP / (1 - T), 0.0)), SUB=(kd - ip) * (1 - T) * Dp, TA=TA, z=z["z"], bre=g_, pd1=p1 or 0.0, merton_pd=mt["pd"], EBIT=NOP / (1 - T)))
        Kp = K
    u = filas[-1]; g = p["g_term"]
    ronic = u["roic"]
    nop6 = u["NOP"] * (1 + g)
    tv = nop6 * (1 - g / ronic) / (ku - g) if ronic > 0 else nop6 / (ku - g)
    disc = lambda t: (1 + ku) ** t
    Vu = sum(f_["FCFF"] / disc(f_["t"]) for f_ in filas) + tv / disc(5)
    TS = sum(f_["TS"] / disc(f_["t"]) for f_ in filas) + u["TS"] * (1 + g) / (ku - g) / disc(5)
    SUB = sum(f_["SUB"] / disc(f_["t"]) for f_ in filas) + u["SUB"] * (1 + g) / (ku - g) / disc(5)
    Vpre = Vu + TS + SUB
    surv, CFD = 1.0, 0.0
    for f_ in filas:
        pd_ = max(f_["pd1"], f_["merton_pd"] or 0) if p.get("pd_merton") else f_["pd1"]
        CFD += surv * pd_ * p["phi"] * Vpre / disc(f_["t"]); surv *= 1 - pd_
    pdT = max(u["pd1"], u["merton_pd"] or 0) if p.get("pd_merton") else u["pd1"]
    CFD += surv * pdT * p["phi"] * Vpre / (ku + pdT - g) / disc(5) if (ku + pdT - g) > 0 else 0
    APV = Vpre - CFD
    D0 = B0["Db0"] + B0["Dp0"]
    E = APV + B0["exc0"] - D0
    mt = merton(APV + B0["exc0"], D0, p.get("sigma", 0.245))
    return dict(filas=filas, Vu=Vu, pv_tv=tv / disc(5), TS=TS, SUB=SUB, CFD=CFD, APV=APV, caja_exceso=B0["exc0"], deuda=D0, E=E,
                E_opcion=mt["call"], E_valor=E if E > 0 else mt["call"], ronic=ronic, dividendos_5a=sum(f_["dividendos"] for f_ in filas),
                z_min=min(f_["z"] for f_ in filas), pd_max=max(f_["merton_pd"] or 0 for f_ in filas), db_max=max(f_["Db"] for f_ in filas),
                dependencia_subsidio=SUB / APV if APV > 0 else None)


def _rampa(a, b, n=3):
    return [a + (b - a) * min(t, n) / n for t in range(1, 6)]


def caminos(B0, tz, techo_db, z0, pdm0):
    import itertools
    from . import motor_apv as MA
    pm, pc = MA.DEF["plan_margen"], MA.DEF["plan_capital"]
    comun = dict(dps=B0["dps0"], g_term=0.02, phi=0.25, sigma=0.245)
    sq = dict(comun, g=0.03, margen=[B0["m0"]] * 5, ks=[B0["ks0"]] * 5, payout=0.0)
    plan = dict(comun, g=0.03, margen=pm, ks=pc, payout=0.0)
    res = {"status_quo": proyectar(B0, tz, sq), "plan": proyectar(B0, tz, plan)}
    # óptimo: margen del plan (meta de gestión) y se eligen crecimiento, capital sobre ventas, proveedores y reparto
    grid, mejor = [], None
    pc3 = pc
    for g, ksf, payout, dpsf in itertools.product((0.0, 0.02, 0.03, 0.05), (B0["ks0"], 0.40, 0.35, pc[-1]),
                                                  (0.0, 0.25, 0.5, 1.0, "excedente"), (B0["dps0"], B0["dps0"] * 0.9)):
        q = dict(comun, g=g, margen=pm, ks=_rampa(B0["ks0"], ksf), payout=payout, dps=dpsf)
        r = proyectar(B0, tz, q)
        ok = r["z_min"] >= z0 and r["pd_max"] <= pdm0 and r["db_max"] <= max(techo_db, B0["Db0"])
        fila = dict(g=g, ks_final=ksf, payout=payout, dps=dpsf, E=r["E"], E_opcion=r["E_valor"], APV=r["APV"], z_min=r["z_min"], pd_max=r["pd_max"], db_max=r["db_max"],
                    dividendos_5a=r["dividendos_5a"], cumple=ok)
        grid.append((fila, q))
    # se maximiza el valor en marcha lineal (la opción de Merton premiaría el riesgo); entre los caminos a menos de 0,25 M del máximo
    # se elige el que más caja devuelve a los dueños en 5 años
    oks = [(f_, q) for f_, q in grid if f_["cumple"]]
    if oks:
        emax = max(f_["E"] for f_, _ in oks)
        f_, q = max((x for x in oks if x[0]["E"] >= emax - 0.25), key=lambda x: (x[0]["dividendos_5a"], x[0]["E"]))
        mejor = (f_["E"], f_, q)
    grid = [f_ for f_, _ in grid]
    if mejor:
        res["optimo"] = proyectar(B0, tz, mejor[2]); res["optimo"]["eleccion"] = mejor[1]
    # óptimo sin mejora de margen (sólo capital, crecimiento y reparto)
    m2 = None
    for g, ksf, payout in itertools.product((0.0, 0.02, 0.03, 0.05), (B0["ks0"], 0.40, 0.35, pc[-1]), (0.0, 0.25, 0.5, "excedente")):
        q = dict(comun, g=g, margen=[B0["m0"]] * 5, ks=_rampa(B0["ks0"], ksf), payout=payout)
        r = proyectar(B0, tz, q)
        if r["z_min"] >= z0 and r["pd_max"] <= pdm0 and r["db_max"] <= max(techo_db, B0["Db0"]) and (m2 is None or r["E"] > m2[0] + 0.10 or (r["E"] > m2[0] - 0.10 and r["dividendos_5a"] > m2[3] + 0.05)):
            m2 = (r["E"], dict(g=g, ks_final=ksf, payout=payout), q, r["dividendos_5a"])
    if m2:
        res["optimo_sin_margen"] = proyectar(B0, tz, m2[2]); res["optimo_sin_margen"]["eleccion"] = m2[1]
    res["restricciones"] = dict(z_min=z0, pd_merton_max=pdm0, deuda_bancaria_max=max(techo_db, B0["Db0"]),
                                texto="Cada año: Z″ ≥ Z″ de EJ26, PD de Merton ≤ la de EJ26 y deuda bancaria ≤ techo de Donaldson (más probable, sin renovación). Margen del plan «Quince campañas». "
                                      "Crecimiento hasta 5 % anual (las ventas en USD crecieron 4,3 % anual compuesto entre EJ11 y EJ26); capital/ventas hasta la meta del plan (0,3135).")
    # piso: liquidación ordenada (cobrar, vender el stock, pagar proveedores y bancos). Las quitas son supuestos, no datos: se muestran como grilla.
    M = None
    liq = []
    for h in (0.0, 0.05, 0.10, 0.15, 0.20, 0.30):
        liq.append(dict(quita=h, patrimonio=B0["PN0"] - h * B0["K0"]))
    res["liquidacion"] = dict(grilla=liq, formula="E_liq = patrimonio fuente (12,93) − quita × K (63,2): cobrar deudores, vender stock y bienes de uso con una quita y cancelar proveedores y bancos",
                              quita_de_equilibrio={k: (B0["PN0"] - res[k]["E"]) / B0["K0"] for k in ("status_quo", "plan", "optimo", "optimo_sin_margen") if k in res},
                              lectura="Si el valor en marcha queda por debajo del de liquidación con una quita razonable, seguir igual destruye valor: la opción de achicar el capital vale más que el negocio tal como está.")
    res["grilla"] = sorted(grid, key=lambda f_: -f_["E"])[:40]
    # Ku de equilibrio: el que hace E = 0 y E = patrimonio de libros en cada camino
    def ku_eq(q, obj):
        lo, hi = 0.06, 0.40
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if proyectar(B0, dict(ku=mid, kd=tz["kd"]), q)["E"] > obj else (lo, mid)
        return (lo + hi) / 2
    res["ku_equilibrio"] = {k: dict(E_cero=ku_eq(q, 0.0), E_libros=ku_eq(q, B0["PN0"])) for k, q in (("status_quo", sq), ("plan", plan), ("optimo", mejor[2] if mejor else None)) if q}
    # crecimiento sobre el plan: ¿cuánto agrega crecer, con el margen y el capital del plan?
    res["crecimiento_sobre_plan"] = [dict(g=g, E=proyectar(B0, tz, {**plan, "g": g})["E"], z_min=proyectar(B0, tz, {**plan, "g": g})["z_min"]) for g in (0.0, 0.03, 0.05, 0.08)]
    return res, (sq, plan, mejor[2] if mejor else None)


def decisiones(B0, tz, z0, pdm0, techo) -> list:
    comun = dict(dps=B0["dps0"], g_term=0.02, phi=0.25, sigma=0.245, g=0.03, margen=[B0["m0"]] * 5, ks=[B0["ks0"]] * 5, payout=0.0)
    base = proyectar(B0, tz, comun)
    cvs = 121.4989 / 133.5179   # costo / ventas, 12 meses a oct-26 (pentagono/datos/serie.json)
    opciones = [
        ("Cobrar 10 días antes", dict(ks=_rampa(B0["ks0"], B0["ks0"] - 10 / 365))),
        ("10 días menos de stock", dict(ks=_rampa(B0["ks0"], B0["ks0"] - 10 / 365 * cvs))),
        ("Margen repetible +0,5 pp de ventas", dict(margen=_rampa(B0["m0"], B0["m0"] + 0.005))),
        ("Margen del plan «Quince campañas»", dict(margen=__import__("valuacion.motor_apv", fromlist=["DEF"]).DEF["plan_margen"])),
        ("Crecer 8 % anual con el margen actual", dict(g=0.08)),
        ("Crecer 8 % anual con el margen del plan", dict(g=0.08, margen=__import__("valuacion.motor_apv", fromlist=["DEF"]).DEF["plan_margen"])),
        ("Perder la tasa 0 de Corteva (proveedores a 6,31 %)", dict(ip=0.0631)),
        ("Pagar a proveedores 10 % antes (menos crédito)", dict(dps=B0["dps0"] * 0.9)),
        ("Repartir el 50 % del resultado", dict(payout=0.5)),
        ("Repartir el 100 % del resultado", dict(payout=1.0)),
        ("Repartir la caja excedente cada año", dict(payout="excedente")),
    ]
    out = []
    for nom, cambio in opciones:
        r = proyectar(B0, tz, {**comun, **cambio})
        out.append(dict(decision=nom, dE=r["E"] - base["E"], dAPV=r["APV"] - base["APV"], z1=r["filas"][0]["z"], z_min=r["z_min"], dz_min=r["z_min"] - base["z_min"],
                        pd_max=r["pd_max"], db_max=r["db_max"], dividendos_5a=r["dividendos_5a"],
                        sube_valor=r["E"] > base["E"] + 1e-6, no_empeora_solvencia=(r["z_min"] >= base["z_min"] - 1e-6 and r["pd_max"] <= base["pd_max"] + 1e-6 and r["db_max"] <= max(techo, B0["Db0"]))))
    return out


# ------------------------------------------------------------------------------------------------------------------ CFROI
def cfroi(I, tz, sendas) -> dict:
    from . import base as B, motor_cfroi as MC
    b = B.base(); R = B.serie_rentabilidad()
    sq, plan, opt = sendas
    B0 = base_proy(I)

    def camino(q):
        filas, S, Db = [], B0["S0"], B0["Db0"]
        r = proyectar(B0, tz, q)
        for f_ in r["filas"]:
            filas.append(dict(t=f_["t"], S=f_["S"], NOP=f_["NOP"], K=f_["K"], Dp=f_["Dp"], Db=f_["Db"], Int=f_["Int"], EBIT=f_["EBIT"]))
        return filas, r["SUB"]
    a, sa = camino(sq); bp, sb = camino(plan)
    out = {}
    tasa = tz["ku_real"]
    out["plan"] = MC.valuar(R, b, {"igual": a, "plan": bp}, {"igual": sa, "plan": sb}, {"tasa": tasa})
    if opt:
        c, sc = camino(opt)
        out["optimo"] = MC.valuar(R, b, {"igual": a, "plan": c}, {"igual": sa, "plan": sc}, {"tasa": tasa})
    H = out["plan"]["hist"]
    TRA = tz.get("tasa_real_anual") or []
    ta = {x["ej"]: x["tasa_real"] for x in TRA}
    # fade del spread contra la tasa de cada año: (CFROI − tasa)_(t+1) = f·(CFROI − tasa)_t
    sp = [(h["cfroi"] - ta[h["ej"]], k["cfroi"] - ta[k["ej"]]) for h, k in zip(H, H[1:])
          if h["cfroi"] is not None and k["cfroi"] is not None and h["ej"] in ta and k["ej"] in ta]
    f_sp = sum(a * b for a, b in sp) / sum(a * a for a, _ in sp) if sp else None
    # fade propio: (CFROI_t+1 − 6 %) = f·(CFROI_t − 6 %)
    pares = [(h["cfroi"], k["cfroi"]) for h, k in zip(H, H[1:]) if h["cfroi"] is not None and k["cfroi"] is not None]
    xs = [p_[0] - 0.06 for p_ in pares]; ys = [p_[1] - 0.06 for p_ in pares]
    f = sum(x * y for x, y in zip(xs, ys)) / sum(x * x for x in xs) if xs else None
    res = dict(tasa_real=tasa, tasa_fuente="Tasa real vigente (nov-2026) para descontar la proyección: Ku de mercado de hoy pasado a real con el break-even de hoy "
                                           "(sin escudo fiscal: Madden lo deja en el flujo). La historia se compara con la tasa real de cada ejercicio (tasa_real_anual).",
               tasa_real_anual=TRA,
               vida=out["plan"]["L"],
               hist=[dict(ej=h["ej"], cfroi=h["cfroi"], cfroi_base=h["cfroi_base"], A=h["A"], gcf=h["gcf"], g_real=h["g_real"], tasa_real=ta.get(h["ej"]),
                          spread=(h["cfroi"] - ta[h["ej"]]) if (h["cfroi"] is not None and h["ej"] in ta) else None,
                          valor_creado=((h["cfroi"] - ta[h["ej"]]) * h["A"]) if (h["cfroi"] is not None and h["ej"] in ta) else None) for h in H],
               fade_spread=dict(coef=f_sp, n=len(sp), formula="(CFROI − tasa real del año)_(t+1) = f·(CFROI − tasa real del año)_t, sin constante"),
               fade_propio=dict(coef=f, retiene=f, elimina=(1 - f) if f is not None else None, n=len(pares),
                                formula="(CFROI_(t+1) − 6 %) = f·(CFROI_t − 6 %), sin constante; HOLT supone que se elimina el 10 % del spread por año"),
               casos={k: dict(equity=v["equity"], firma=v["firma"], pv_existentes=v["pv_ex"], pv_futuras=v["pv_fut"], pct_future=v["pct_future"])
                      for k, v in out["plan"]["res"].items()},
               linea=out["plan"]["linea"], sostenible=out["plan"]["sostenible"],
               metodo="valuacion/motor_cfroi.py (Madden: CFROI = TIR real sobre activos brutos; existentes + futuras; fade HOLT 10 % hacia 6 %)")
    if "optimo" in out:
        o = out["optimo"]["res"]["plan"]
        res["casos"]["optimo"] = dict(equity=o["equity"], firma=o["firma"], pv_existentes=o["pv_ex"], pv_futuras=o["pv_fut"], pct_future=o["pct_future"])
        res["trayectoria_optimo"] = [dict(y, tasa_real=tasa, spread=(y["c"] - tasa) if y["c"] is not None else None) for y in out["optimo"]["trayectorias"]["plan"]]
    res["trayectoria_plan"] = [dict(y, tasa_real=tasa, spread=(y["c"] - tasa) if y["c"] is not None else None) for y in out["plan"]["trayectorias"]["plan"]]
    res["trayectoria_igual"] = [dict(y, tasa_real=tasa, spread=(y["c"] - tasa) if y["c"] is not None else None) for y in out["plan"]["trayectorias"]["igual"]]
    res["tasa_proyeccion"] = dict(valor=tasa, criterio="La proyección (EJ27–EJ31 y perpetuidad) se descuenta a la tasa vigente al 22/11/2026 y no a la del último ejercicio cerrado: "
                                                        "se valúa hoy con el mercado de hoy. Las del EJ26 y del EJ27 en curso quedan en tasa_real_anual para comparar.")
    return res


# ------------------------------------------------------------------------------------------------------------------ todo
def fcff_hist(I) -> list:
    R = I["R"]; out, prev = [], None
    for e in sorted(R):
        x = R[e]
        if prev:
            dk = x["K"] - prev["K"]
            out.append(dict(ej=e, nopat=x["nopat_aj"], nopat_repetible=x["nopat_rep_aj"], K=x["K"], dK=dk, fcff=x["nopat_aj"] - dk, fcff_repetible=x["nopat_rep_aj"] - dk,
                            roic=x["roic"], wacc_efectivo=x["wacc"], eva=x["eva"]))
        prev = x
    return out


def _mes_c(ym: str) -> str:
    return ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"][int(ym[5:7]) - 1] + "-" + ym[2:4]


def calcular() -> dict:
    I = insumos()
    tz_full = tasas(I)
    tz = dict(ku=tz_full["mercado"]["ku"]["valor"], kd=tz_full["mercado"]["kd"]["valor"], ku_real=tz_full["mercado"]["ku_real"]["valor"], tasa_real_anual=tasa_real_anual(tz_full))
    AM = altman_merton(I)
    DN = donaldson(I)
    B0 = base_proy(I)
    a26 = next(f_ for f_ in AM["anual"] if f_["ej"] == 2026)
    z0, pdm0 = a26["z"], a26["merton_pd"]
    techo = DN["techo"]["mas_probable_sin_renovacion"]
    CAM, sendas = caminos(B0, tz, techo, z0, pdm0)
    DEC = decisiones(B0, tz, z0, pdm0, techo)
    CQ = calidad(I)
    CR = cfroi(I, tz, sendas)
    ltm = I["ltm"]
    ej27 = None
    if ltm:
        ej27 = dict(mes=ltm["ym"], ventas_12m=ltm["ventas"], nopat_12m=ltm["nopat"], nopat_rep_12m=ltm["nopat_rep"], K_prom=ltm["K_p"], roic=ltm["roic"], roic_rep=ltm["roic_rep"],
                    wacc_efectivo=ltm["wacc"], eva_12m=ltm["eva"], eva_rep_12m=ltm["eva_rep"],
                    lectura=f"EJ{int(ltm['ej']) % 100:02d} en curso: 12 meses móviles a {_mes_c(ltm['ym'])} (incluye jul–{_mes_c(ltm['ym'])[:3]} del EJ{int(ltm['ej']) % 100:02d}). El EBIT de un cuatrimestre agro no se anualiza.",
                    fuente=f"pentagono/datos/serie.json, mes {ltm['ym']} (12 meses móviles a {_mes_c(ltm['ym'])}, último mes completo de la serie)")
    SEN = sensibilidad(I, tz_full, B0, sendas)
    lectura = _lectura(tz_full, CAM, DEC, DN, AM, CQ, CR)
    out = dict(generado=dt.datetime.now().isoformat(timespec="minutes"), unidad="M USD nominales", t=T, tasas=tz_full,
               damodaran=dict(fcff_historico=fcff_hist(I), ej27_en_curso=ej27, proyeccion={k: v for k, v in CAM.items()}, base=B0,
                              formulas=dict(fcff="FCFF = NOPAT − ΔK", tv="VT = NOPAT_(N+1)·(1 − g/RONIC)/(Ku − g), g = 2 % nominal (≤ Rf), RONIC = ROIC del último año",
                                            apv="APV = Vu + VP escudo (T·intereses, a Ku por deuda proporcional al negocio) + VP subsidio ((kd − i)·(1 − T)·proveedores, a Ku) − VP dificultades (Σ supervivencia·PD·25 %·valor, a Ku)",
                                            patrimonio="E = APV + caja en exceso − bancos − proveedores; si es negativo vale como opción de compra (Merton)")),
               apv={k: {kk: vv for kk, vv in v.items() if kk not in ("filas",)} for k, v in CAM.items() if isinstance(v, dict) and "APV" in v},
               cfroi=CR, calidad=CQ, altman=AM, donaldson=DN, decisiones=DEC, sensibilidad=SEN, lectura=lectura, fuentes=F)
    DATOS.mkdir(exist_ok=True)
    SALIDA.write_text(json.dumps(_limpio(out), ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def sensibilidad(I, tz_full, B0, sendas) -> list:
    """Patrimonio en marcha (status quo, plan, óptimo) ante otro EMBI, otro R², el método anterior o sin las primas de tamaño e iliquidez."""
    m = tz_full["mercado"]
    rf, erp, embi, bu = m["rf"]["valor"], m["erp"]["valor"], m["embi"]["valor"], m["beta_u"]["valor"]
    kd = m["kd"]["valor"]
    r2v, bpv = m["r2"]["valor"], (m.get("beta_pais") or {}).get("valor", 1.0)
    # (nombre, EMBI, R², primas, βu, βpaís): mismo armado que el Ku vigente salvo lo que cambia el caso
    casos = [("Base", embi, r2v, 0.05, bu, bpv)]
    sp = _mercado(I).get("embi_spot")
    if sp:
        casos.append((f"EMBI diario {sp * 10000:.0f} pb (20/11, a confirmar)", sp, r2v, 0.05, bu, bpv))
    casos += [("EMBI 931 pb (19/11)", 0.0931, r2v, 0.05, bu, bpv), ("R² 0,30 (el de la serie)", embi, 0.30, 0.05, bu, bpv),
              ("Método anterior: R² 0,44 del libro y sin βpaís", embi, 0.44, 0.05, bu, 1.0),
              ("βu 0,846 (Damodaran Farming/Agriculture EE.UU.)", embi, r2v, 0.05, 0.846, bpv), ("Sin primas de tamaño ni iliquidez", embi, r2v, 0.0, bu, bpv),
              ("Ku al WACC efectivo 4,97 % (error: mezcla las tasas)", None, None, None, None, None)]
    out = []
    fila = dict(caso="Dificultades con la PD de Merton (no la del BRE de Altman)", ku=m["ku"]["valor"])
    for k, q in zip(("status_quo", "plan", "optimo"), sendas):
        if q:
            fila[k] = proyectar(B0, dict(ku=m["ku"]["valor"], kd=kd), {**q, "pd_merton": True})["E"]
    out.append(fila)
    for nom, e, r2, pr, b, bp in casos:
        ku = (rf + e + bp * b * (1 - r2) * erp + pr) if e is not None else I["R"][2026]["wacc"]
        tz = dict(ku=ku, kd=kd)
        fila = dict(caso=nom, ku=ku)
        for k, q in zip(("status_quo", "plan", "optimo"), sendas):
            if q:
                r = proyectar(B0, tz, q) if ku > 0.03 else None
                fila[k] = r["E"] if r else None
        out.append(fila)
    return out


def _lectura(tz, CAM, DEC, DN, AM, CQ, CR) -> list:
    m = tz["mercado"]; e = tz["efectivo"]
    L = [f"Dos tasas: el costo efectivo de las fuentes es {e['wacc']['valor']:.2%} (mide el EVA); el costo de oportunidad del negocio es Ku {m['ku']['valor']:.2%} (valúa). "
         f"La diferencia es el crédito de proveedores a 0–6 %: las dos tasas usan los mismos parámetros (tabla única desde el 29/11/2026) y el EVA ya carga las primas en el Ke."]
    sq, pl = CAM["status_quo"], CAM["plan"]; ke = CAM["ku_equilibrio"]; lq = CAM["liquidacion"]["quita_de_equilibrio"]
    L.append(f"Status quo: APV {sq['APV']:.1f} M (Vu {sq['Vu']:.1f} + escudo {sq['TS']:.1f} + subsidio de proveedores {sq['SUB']:.1f} − dificultades {sq['CFD']:.1f}) contra "
             f"{sq['deuda']:.1f} M de proveedores y bancos: el patrimonio en marcha es {sq['E']:.1f} M (como opción de Merton, {sq['E_opcion']:.1f}). "
             f"Con un ROIC de 2,7 % contra un Ku de {m['ku']['valor']:.1%}, seguir igual vale menos que liquidar ordenadamente salvo con quitas de más de {lq['status_quo']:.0%}.")
    L.append(f"Plan «Quince campañas» (margen 3,7 %, capital/ventas 0,31): patrimonio en marcha {pl['E']:.1f} M. El plan deja el patrimonio en cero con Ku {ke['plan']['E_cero']:.1%} "
             f"y en el valor de libros con Ku {ke['plan']['E_libros']:.1%}: con el Ku de mercado ({m['ku']['valor']:.1%}) su ROIC de 11,8 % todavía no alcanza.")
    if "optimo" in CAM:
        o = CAM["optimo"]; c = o["eleccion"]
        L.append(f"Óptimo con las restricciones de solvencia: margen del plan, crecer {c['g']:.0%} anual, capital/ventas {c['ks_final']:.2f} y "
                 f"{'repartir la caja excedente' if c['payout'] == 'excedente' else 'repartir ' + format(c['payout'], '.0%') + ' del resultado'} → "
                 f"patrimonio en marcha {o['E']:.1f} M (a 0,25 M del máximo) y {o['dividendos_5a']:.1f} M para los dueños en 5 años, con Z″ mínimo {o['z_min']:.2f} (EJ26 {CAM['restricciones']['z_min']:.2f}) "
                 f"y sin deuda bancaria. Crecer con el margen del plan no agrega valor mientras el ROIC (11,8 %) esté debajo del Ku: el valor sale del margen y de liberar capital.")
    sube = [d["decision"] for d in DEC if d["sube_valor"] and d["no_empeora_solvencia"]]
    baja = [d["decision"] for d in DEC if d["dE"] < -0.05]
    L.append("Suben el valor sin empeorar la solvencia: " + "; ".join(sube) + ".")
    L.append("Bajan el valor: " + "; ".join(baja) + ".")
    t = DN["techo"]
    L.append(f"Donaldson: con la recesión más probable y bancos que no renuevan, el techo de deuda bancaria es {t['mas_probable_sin_renovacion']:.1f} M contra {t['deuda_actual']:.2f} M al 30/6/2026 "
             f"(margen {t['margen_sin_renovacion']:.1f} M). Aun con renovación faltan {t['reserva_faltante_mas_probable']:.1f} M de reserva líquida; en el máximo adverso, {t['reserva_faltante_maximo']:.1f} M. "
             f"Insolvencia en {DN['n_insolvencia']} de 12 escenarios, inadecuación en {DN['n_inadecuacion']}: el colchón lo da el crédito de proveedores, no la caja.")
    c = AM["calibracion"]
    a26 = next(f_ for f_ in AM["anual"] if f_["ej"] == 2026)
    L.append(f"Altman Z″ EJ26 {a26['z']:.2f} ({a26['bre']}), repetible {a26['z_repetible']:.2f}; banda propia: mediana {c['mediana']:.2f}, percentil 10 {c['p10']:.2f}. Merton: PD a un año {a26['merton_pd']:.1%}.")
    return L


def _limpio(o):
    if isinstance(o, float):
        return None if o != o or o in (float("inf"), float("-inf")) else round(o, 6)
    if isinstance(o, dict):
        return {str(k): _limpio(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_limpio(v) for v in o]
    return o


def cargar() -> dict:
    if not SALIDA.exists():
        return calcular()
    return json.loads(SALIDA.read_text(encoding="utf-8"))


if __name__ == "__main__":
    r = calcular()
    for x in r["lectura"]:
        print("·", x)
