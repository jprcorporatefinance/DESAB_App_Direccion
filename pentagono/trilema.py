"""Motor del Trilema de Valor Corporativo para DESAB S.A.

Integra en un único sistema acoplado los tres vértices de las finanzas corporativas de primer nivel
(McKinsey Valuation, Damodaran, Pereiro, Merton/KMV privado EM, Altman Z'', Asquith & Weiss, Madden CFROI,
Donaldson y «El Pentágono del Valor» / Manual JPR):

  1. RENTABILIDAD ECONÓMICA (EVA positivo):
     ROIC total, ROIC repetible vs no repetible, WACC emergente (todas las fuentes), Spread, EVA, RONIC y CFROI.

  2. LIQUIDEZ ESTRUCTURAL (Los Tres Flujos: FCFF = FCFE + FCFD):
     Reconciliación exacta histórica (EJ2012–EJ2026 + 12m móviles) y prospectiva:
       FCFF          = NOPAT − ΔK_operativo  (equivalente a NOPAT + D&A − CapEx − ΔCTO)
       FCFD_d_imp    = Intereses × (1 − t) − ΔDeuda_total
       FCFD_bruto    = Intereses − ΔDeuda_total
       Escudo_fiscal = Intereses × t
       FCFE          = FCFF − FCFD_d_imp
     Identidades exactas (Asquith & Weiss, p. 445; Manual JPR Tarea 2.5):
       FCFF = FCFE + FCFD_d_imp   y   FCFF + Escudo_fiscal = FCFE + FCFD_bruto
     Más: Conversión de caja (FCFF/NOPAT), Paradoja del crecimiento (g vs g* = ROE·(1−payout)), DSCR y CCEv.

  3. SOLVENCIA ESTRUCTURAL (Modelo de Merton adaptado a empresas no cotizadas en mercados emergentes):
     - Valor de activos V_A por doble lente (intrínseco operativo + múltiplo EV/EBITDA sectorial).
     - Volatilidad de activos σ_A calibrada empíricamente + superficie tamaño×industria EM ajustada por riesgo país.
     - Punto de default KMV en DOS LENTES clave para agroindustria argentina:
         * Lente Bancaria:      F_banco = Deuda financiera (CP + 0,5 LP)
         * Lente Agro-Integral: F_agro  = Deuda financiera + Proveedores con costo + 0,5 × Proveedores sin costo
           (refleja el riesgo real del fondeo comercial que se retira primero en crisis — casos Vicentin / Molinos Cañuelas).
     - Distance to Default (DD), Probabilidad de Default PD = N(−DD), Equity como opción Call (Merton),
       Put de Default (valor económico del riesgo de quiebra), Spread de crédito implícito, DLOM (Finnerty)
       y Calificación Sintética.
     - Merton Prospectivo a 5 años (Monte Carlo 5.000 trayectorias correlacionadas con Cholesky + t-Student EMBI):
       Curva de PD_t (marginal y acumulada) y abanico P10/P50/P90 de los 3 flujos: Inercial vs Plan de Equilibrio.
     - Triangulación con Altman Z'' Emergentes, Cobertura Damodaran y Calidad Contable (IIC + Beneish simplificado).

  4. INTERRELACIONES & RAG:
     - Simulador acoplado de 6 palancas ejecutivas sobre los 3 vértices simultáneamente.
     - Matriz de elasticidades cruzadas (6 palancas × 6 KPIs).
     - Consulta en tiempo real a la biblioteca RAG de JPR (e:\\LECTURA OBLIGADA\\_rag_jpr\\biblioteca2.db).
"""
from __future__ import annotations

import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent))
import altman as _AL  # noqa: E402
import json
import math
import os
import pathlib
import sys
from math import erf, exp, log, sqrt

import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
ROIC_JSON = RAIZ / "rentabilidad" / "roic_descompuesto.json"
SERIE_JSON = AQUI / "datos" / "serie.json"
CIERRE_DIR = pathlib.Path(os.environ.get("DESAB_CIERRE_DIR", str(RAIZ.parent / "DESAB_cierre")))
RAG_DIR = pathlib.Path(os.environ.get("JPR_RAG_DIR", r"E:\LECTURA OBLIGADA\_rag_jpr"))

T_IMP = 0.35
EV_EBITDA_COMP = 6.2          # Múltiplo EV/EBITDA comparable distribución agro LatAm (Damodaran / comparables)
SIGMA_IND_BASE = 0.22         # Volatilidad base de activos superficie tamaño×industria distribución agro
LAMBDA_EMBI = 1.15            # Sensibilidad de activos argentinos a shocks de riesgo país
SIGMA_EMBI_ANUAL = 0.032      # Desvío anualizado del EMBI (320 bps)
LGD = 0.30                    # Loss Given Default estimada agro-distribución argentina

_CACHE_TRILEMA: dict | None = None
_CACHE_MTIME: float = 0.0


def _N(x: float) -> float:
    return 0.5 * (1.0 + erf(x / sqrt(2.0)))


def _f(x, default=None):
    try:
        v = float(x)
        return default if (math.isnan(v) or math.isinf(v)) else v
    except Exception:
        return default


def _rating_pd(pd_1y: float) -> tuple[str, str]:
    """Mapeo de probabilidad de default a 1 año (Merton) a calificación sintética S&P/Moody's y zona."""
    if pd_1y <= 0.0005:
        return "AAA", "ok"
    if pd_1y <= 0.0020:
        return "AA", "ok"
    if pd_1y <= 0.0050:
        return "A", "ok"
    if pd_1y <= 0.0150:
        return "BBB", "ok"
    if pd_1y <= 0.0450:
        return "BB", "av"
    if pd_1y <= 0.1200:
        return "B", "av"
    if pd_1y <= 0.2500:
        return "CCC", "no"
    return "CC/D", "no"


def _finnerty_dlom(sigma: float, T_venta: float = 2.0) -> float:
    """Descuento por falta de liquidez (Finnerty 2012) para empresas privadas."""
    s = max(0.05, min(sigma, 1.2))
    v2 = s * s * T_venta + log(max(1e-9, 2.0 * (exp(s * s * T_venta) - s * s * T_venta - 1.0))) - 2.0 * log(max(1e-9, exp(s * s * T_venta) - 1.0))
    a = sqrt(max(v2, 0.0)) / 2.0
    return _N(a) - _N(-a)


def merton_estructural(
    V: float,
    F: float,
    sigma_A: float,
    rf: float,
    mu_A: float,
    T_hor: float = 1.0,
    lgd: float = LGD,
) -> dict:
    """Modelo de Merton estructural adaptado a empresa privada en mercado emergente.

    Retorna DD, PD = N(-DD), d1, d2, Equity Call (E0), Put de Default (valor del riesgo de quiebra),
    valor riesgoso de la deuda, spread de crédito implícito y calificación sintética.
    """
    V = max(V, 1e-4)
    F = max(F, 1e-4)
    s = max(0.08, min(sigma_A, 1.5))
    sqT = sqrt(max(T_hor, 0.25))

    # Distance to Default bajo medida física (mu_A) — KMV / Merton empírico
    dd = (log(V / F) + (mu_A - 0.5 * s * s) * T_hor) / (s * sqT)
    pd_val = _N(-dd)

    # Valuación de opciones bajo medida neutral al riesgo (rf)
    d1 = (log(V / F) + (rf + 0.5 * s * s) * T_hor) / (s * sqT)
    d2 = d1 - s * sqT
    disc_F = F * exp(-rf * T_hor)
    eq_call = max(0.0, V * _N(d1) - disc_F * _N(d2))
    put_def = max(0.0, disc_F * _N(-d2) - V * _N(-d1))
    deuda_val = max(0.0, V - eq_call)
    pd_rn = _N(-d2)
    spread_imp = -log(max(1e-6, 1.0 - lgd * pd_val)) / T_hor
    rating, sem = _rating_pd(pd_val)
    dlom = _finnerty_dlom(s, 2.0)

    return {
        "V": round(V, 3),
        "F": round(F, 3),
        "palanca_VF": round(F / V, 4),
        "sigma_A": round(s, 4),
        "dd": round(dd, 3),
        "pd": round(pd_val, 5),
        "pd_rn": round(pd_rn, 5),
        "d1": round(d1, 3),
        "d2": round(d2, 3),
        "equity_call": round(eq_call, 3),
        "equity_neto_dlom": round(eq_call * (1.0 - dlom), 3),
        "dlom": round(dlom, 4),
        "put_default": round(put_def, 3),
        "deuda_riesgosa": round(deuda_val, 3),
        "spread_credito": round(spread_imp, 5),
        "rating": rating,
        "sem": sem,
    }


def _cargar_fuentes():
    """Lee roic_descompuesto.json, serie.json y valuacion/base.py (sin requerir VPN)."""
    roic_raw = json.loads(ROIC_JSON.read_text(encoding="utf-8"))
    anuales = roic_raw["filas"] if isinstance(roic_raw, dict) else roic_raw
    # 30/11/2026: el EVA oficial pasó al capital EMPLEADO (proveedores operativos). El trilema es un modelo de crédito y de capacidad de
    # deuda (Merton, Donaldson): ahí los proveedores son deuda y el valor de los activos sale del capital y el WACC brutos. Se leen los
    # campos «_bruto» que el EVA oficial sigue publicando, para no mezclar los dos marcos.
    _bru = []
    for f in anuales:
        if f.get("K_bruto") is not None:
            g = dict(f)
            ii = float(f.get("interes_implicito_prov") or 0.0) * (1 - 0.35)
            g.update(K=f["K_bruto"], wacc=f.get("wacc_bruto"), nopat_aj=f.get("nopat_bruto"), nopat_rep_aj=(f.get("nopat_rep_aj") or 0.0) + ii,
                     roic=f.get("roic_bruto"), eva=f.get("eva_bruto"), eva_rep=(f.get("eva_rep") or 0.0) + ii + (f.get("cargo") or 0.0) - (f.get("wacc_bruto") or 0.0) * f["K_bruto"])
            _bru.append(g)
        else:
            _bru.append(f)
    anuales = _bru
    serie = json.loads(SERIE_JSON.read_text(encoding="utf-8"))
    # Datos de amortizaciones / CapEx / balance de valuacion/base.py
    try:
        from valuacion import base as vbase
        vb = vbase.cargar()
    except Exception:
        vb = {"amort_usd": {}, "altas_usd": {}, "balance": {}}
    return anuales, serie, vb


def _calcular_tres_flujos_anuales(anuales: list[dict], vb: dict) -> list[dict]:
    """Construye la serie histórica exacta de los 3 flujos (FCFF = FCFE + FCFD) + paradoja de crecimiento."""
    amort_map = {int(k): float(v) for k, v in (vb.get("amort_usd") or {}).items()}
    altas_map = {int(k): float(v) for k, v in (vb.get("altas_usd") or {}).items()}

    out = []
    for i, f in enumerate(anuales):
        ej = int(f["ej"])
        prev = anuales[i - 1] if i > 0 else None
        ventas = _f(f.get("ventas"), 0.0)
        K = _f(f.get("K"), 0.0)
        if ventas <= 0.1 or K <= 0.1:
            continue
        K_prev = _f(prev.get("K"), K) if (prev and _f(prev.get("K"), 0.0) > 0.1) else K
        dK = K - K_prev

        nopat = _f(f.get("nopat_aj"), 0.0)
        nopat_rep = _f(f.get("nopat_rep_aj"), nopat)
        da = amort_map.get(ej, 0.55)
        capex_neto = altas_map.get(ej, 0.45)
        capex_bruto = max(0.0, capex_neto + da)
        dCTO = dK - capex_neto

        # Identidad FCFF: NOPAT + D&A - CapEx_bruto - dCTO == NOPAT - dK
        fcff = nopat - dK
        fcff_check = (nopat + da - capex_bruto - dCTO) - fcff

        # Deuda total con costo (bancos + proveedores con interés implícito) y proveedores libres
        d_banco = max(0.0, _f(f.get("banco"), 0.0))
        d_prov_con = max(0.0, _f(f.get("prov_con"), _f(f.get("Dprov"), 0.0)))
        d_prov_sin = max(0.0, _f(f.get("prov_sin"), 0.0))
        d_con_costo = d_banco + d_prov_con
        d_total_acreed = d_con_costo + d_prov_sin

        d_banco_p = max(0.0, _f(prev.get("banco"), d_banco)) if prev else d_banco
        d_prov_con_p = max(0.0, _f(prev.get("prov_con"), _f(prev.get("Dprov"), d_prov_con))) if prev else d_prov_con
        d_prov_sin_p = max(0.0, _f(prev.get("prov_sin"), d_prov_sin)) if prev else d_prov_sin
        d_con_costo_p = d_banco_p + d_prov_con_p
        d_total_acreed_p = d_con_costo_p + d_prov_sin_p

        delta_deuda_cc = d_con_costo - d_con_costo_p
        delta_deuda_tot = d_total_acreed - d_total_acreed_p

        kd_b = _f(f.get("kd"), 0.07)
        i_prov = _f(f.get("i_prov"), 0.1113)
        intereses_bruto = d_banco * kd_b + d_prov_con * i_prov
        escudo_fiscal = intereses_bruto * T_IMP
        intereses_d_imp = intereses_bruto * (1.0 - T_IMP)

        # FCFD sobre todas las fuentes acreedoras que financian K (bancos + proveedores)
        # Convención estándar: FCFD > 0 significa salida neta hacia acreedores (pago de intereses + cancelación de deuda);
        # FCFD < 0 significa entrada neta de fondeo desde acreedores (nuevo endeudamiento supera intereses).
        fcfd_d_imp = intereses_d_imp - delta_deuda_tot
        fcfd_bruto = intereses_bruto - delta_deuda_tot
        fcfe = fcff - fcfd_d_imp

        # Verificaciones exactas (Asquith & Weiss p. 445; Manual JPR Tarea 2.5.2)
        check_after_tax = fcff - (fcfe + fcfd_d_imp)
        check_pre_tax = (fcff + escudo_fiscal) - (fcfe + fcfd_bruto)

        # Rentabilidad y Paradoja del Crecimiento (g vs g*)
        pn = max(1.0, _f(f.get("pn_contable") or f.get("patrimonio_fuente"), 10.0))   # crédito: PN contable
        rn_est = nopat - intereses_d_imp
        roe = rn_est / pn
        g_sostenible = roe * 0.85  # asumiendo retención prudente 85% (payout 15%)
        v_prev = _f(prev.get("ventas"), 0.0) if prev else 0.0
        g_ventas = (ventas / v_prev - 1.0) if v_prev > 0.1 else 0.0
        brecha_g = g_ventas - g_sostenible

        # Conversión de caja y reinversión
        conv_caja = (fcff / nopat) if abs(nopat) > 0.1 else None
        tasa_reinv = (dK / nopat) if abs(nopat) > 0.1 else None
        ebit_est = nopat / (1.0 - T_IMP)
        ebitda_est = ebit_est + da
        cobertura = (ebit_est / intereses_bruto) if intereses_bruto > 0.01 else 9.9
        dscr = ((ebitda_est - max(0.0, ebit_est * T_IMP)) / max(0.1, intereses_bruto + d_banco * 0.35))

        # Altman Z'' Emergentes simplificado sobre balance operativo + patrimonio
        activo_op = K + 6.5  # activos operativos + no operativos estimados (valuacion/motor_apv)
        dias_bu = _f((f.get("dias") or {}).get("bu"), 10.0)
        ct_neto = K - (dias_bu / 365.0 * ventas) - d_prov_con - d_prov_sin - d_banco
        pasivo_tot = max(1.0, d_total_acreed)
        # Z'' = 3.25 + 6.56*X1 + 3.26*X2 + 6.72*X3 + 1.05*X4
        x1 = ct_neto / max(1.0, activo_op)
        x2 = (pn * 0.72) / max(1.0, activo_op)
        x3 = ebit_est / max(1.0, activo_op)
        x4 = pn / pasivo_tot
        z2 = _AL.z(x1, x2, x3, x4)   # fórmula única (altman.py); los X de este módulo son aproximados: sólo mueven el simulador

        # Merton Histórico Adaptado (Empresas privadas EM — 2 lentes)
        rf = _f(f.get("rf"), 0.042)
        embi = _f(f.get("embi"), 0.065)
        wacc = _f(f.get("wacc"), 0.06)
        roic = _f(f.get("roic"), nopat / K)
        roic_rep = _f(f.get("roic_rep"), nopat_rep / K)

        # Valor de activos V_A (perímetro integral: valor operativo + activos no operativos 6,5 M USD,
        # con piso de liquidación ordenada de capital de trabajo realizable 0,72*K según práctica KMV agro)
        v_mult = max(K * 0.72, ebitda_est * EV_EBITDA_COMP)
        v_op = max(K * 0.72, K + _f(f.get("eva"), 0.0) / max(0.05, wacc))
        v_activos = (0.55 * v_op + 0.45 * v_mult) + 6.5

        # Volatilidad de activos EM: base industrial + prima de volatilidad por riesgo país
        sigma_A = sqrt(SIGMA_IND_BASE ** 2 + (LAMBDA_EMBI * max(0.02, embi * 0.45)) ** 2)
        mu_A = max(0.025, rf + 0.5 * (roic_rep - rf))

        # Dos lentes de punto de default KMV:
        # 1) Lente Bancaria: sólo deuda financiera (ilusión de baja palanca)
        # 2) Lente Agro-Integral: deuda bancaria + 65% proveedores con interés + 25% proveedores sin costo
        #    (simula un recorte severo de crédito comercial — lección Vicentin / Molinos Cañuelas)
        F_banco = max(0.5, d_banco)
        F_agro = max(1.0, d_banco + 0.80 * d_prov_con + 0.35 * d_prov_sin)

        m_banco = merton_estructural(v_activos, F_banco, sigma_A, rf, mu_A, 1.0)
        m_agro = merton_estructural(v_activos, F_agro, sigma_A, rf, mu_A, 1.0)

        out.append({
            "ej": ej,
            "ventas": round(ventas, 3),
            "K": round(K, 3),
            "dK": round(dK, 3),
            "nopat": round(nopat, 3),
            "nopat_rep": round(nopat_rep, 3),
            "da": round(da, 3),
            "capex_bruto": round(capex_bruto, 3),
            "dCTO": round(dCTO, 3),
            "roic": round(roic, 5),
            "roic_rep": round(roic_rep, 5),
            "wacc": round(wacc, 5),
            "spread": round(roic - wacc, 5),
            "spread_rep": round(roic_rep - wacc, 5),
            "eva": round(float(f.get("eva", 0.0)), 3),
            "eva_rep": round(float(f.get("eva_rep", 0.0)), 3),
            # Tres flujos exactos
            "fcff": round(fcff, 3),
            "fcfd_d_imp": round(fcfd_d_imp, 3),
            "fcfd_bruto": round(fcfd_bruto, 3),
            "escudo_fiscal": round(escudo_fiscal, 3),
            "fcfe": round(fcfe, 3),
            "check_after_tax": round(check_after_tax, 6),
            "check_pre_tax": round(check_pre_tax, 6),
            "check_fcff_comp": round(fcff_check, 6),
            # Deuda & estructura
            "d_banco": round(d_banco, 3),
            "d_prov_con": round(d_prov_con, 3),
            "d_prov_sin": round(d_prov_sin, 3),
            "d_total": round(d_total_acreed, 3),
            "pn": round(pn, 3),
            "intereses_bruto": round(intereses_bruto, 3),
            # Ratios de liquidez y crecimiento
            "conv_caja": round(conv_caja, 3) if conv_caja is not None else None,
            "tasa_reinv": round(tasa_reinv, 3) if tasa_reinv is not None else None,
            "roe": round(roe, 4),
            "g_ventas": round(g_ventas, 4),
            "g_sostenible": round(g_sostenible, 4),
            "brecha_g": round(brecha_g, 4),
            "cobertura": round(cobertura, 2),
            "dscr": round(dscr, 2),
            "ebit": round(ebit_est, 3),
            "ebitda": round(ebitda_est, 3),
            "z2": round(z2, 2),
            "z2_aprox": round(z2, 2),
            "i_prov": round(i_prov, 5),
            "embi": round(embi, 4),
            "rf": round(rf, 4),
            # Merton 2 lentes
            "merton_banco": m_banco,
            "merton_agro": m_agro,
        })
    return out


def _merton_prospectivo_5a(ultimo: dict, n_sim: int = 4000) -> dict:
    """Merton prospectivo a 5 años (Manual JPR Tarea 3.17) + Abanicos P10/P50/P90 de FCFF/FCFE/FCFD.

    Compara dos trayectorias estratégicas con shocks correlacionados (Cholesky + t-Student riesgo país):
      - Inercial ("Seguir igual"): margen y ciclo actuales.
      - Plan de Equilibrio ("Quince Campañas"): convergencia de margen repetible y capital de trabajo en 3 años.
    """
    rng = np.random.default_rng(2026)

    S0 = ultimo["ventas"]
    K0 = ultimo["K"]
    m0 = ultimo["nopat_rep"] / max(1.0, S0)
    ks0 = K0 / max(1.0, S0)
    wacc0 = ultimo["wacc"]
    rf0 = ultimo["rf"]
    d_banco0 = ultimo["d_banco"]
    d_prov_con0 = ultimo["d_prov_con"]
    d_prov_sin0 = ultimo["d_prov_sin"]
    prov_share0 = (d_prov_con0 + d_prov_sin0) / max(1.0, K0)
    con_ratio = d_prov_con0 / max(1.0, d_prov_con0 + d_prov_sin0)

    # Metas del Plan de Equilibrio (alineadas con motor_apv.py y palancas.py)
    plan_m = [max(m0, 0.0235), 0.0305, 0.0370, 0.0375, 0.0380]
    plan_ks = [min(ks0, 0.41), 0.365, 0.325, 0.320, 0.315]
    plan_prov_share = [prov_share0 * 0.94, prov_share0 * 0.87, prov_share0 * 0.80, prov_share0 * 0.78, prov_share0 * 0.76]

    # Matriz de correlación (g_ventas, shock_margen, shock_embi) — colas de crisis
    corr = np.array([
        [1.0, 0.35, -0.35],
        [0.35, 1.0, -0.50],
        [-0.35, -0.50, 1.0],
    ])
    L = np.linalg.cholesky(corr)

    resultados = {}
    for esc in ("inercial", "plan"):
        # Trayectorias (n_sim, 5)
        Z_norm = rng.standard_normal((n_sim, 5, 3))
        # Colas pesadas t-Student (gl=4) en el factor riesgo país
        chi = rng.chisquare(4.0, size=(n_sim, 5, 1))
        t_scale = np.sqrt(4.0 / chi) / np.sqrt(2.0)  # varianza unitaria
        Z_norm[:, :, 2:3] = Z_norm[:, :, 2:3] * t_scale
        E = Z_norm @ L.T

        g_sim = 0.03 + 0.055 * E[:, :, 0]
        dm_sim = 0.0085 * E[:, :, 1]
        dembi_sim = 0.025 * E[:, :, 2]

        S = np.full(n_sim, S0)
        K_prev = np.full(n_sim, K0)
        D_tot_prev = np.full(n_sim, d_banco0 + d_prov_con0 + d_prov_sin0)
        vivo = np.ones(n_sim, dtype=bool)

        anios = []
        fcff_mat = np.zeros((n_sim, 5))
        eva_mat = np.zeros((n_sim, 5))

        for t in range(5):
            S = S * np.clip(1.0 + g_sim[:, t], 0.72, 1.35)
            m_base = m0 if esc == "inercial" else plan_m[t]
            ks_base = ks0 if esc == "inercial" else plan_ks[t]
            p_sh = prov_share0 if esc == "inercial" else plan_prov_share[t]

            m_t = np.clip(m_base + dm_sim[:, t], -0.02, 0.09)
            # En crisis (EMBI sube), el ciclo se estira (+0.025 de K/S por cada +300 bps EMBI)
            ks_t = np.clip(ks_base + 0.8 * np.maximum(0.0, dembi_sim[:, t]), 0.22, 0.65)
            K_t = S * ks_t
            dK_t = K_t - K_prev

            nopat_t = S * m_t
            wacc_t = np.clip(wacc0 + 0.35 * dembi_sim[:, t], 0.035, 0.16)
            eva_t = nopat_t - wacc_t * K_prev
            fcff_t = nopat_t - dK_t

            # Fondeo y FCFD / FCFE
            prov_t = K_t * p_sh
            d_prov_con_t = prov_t * con_ratio
            d_prov_sin_t = prov_t * (1.0 - con_ratio)
            d_banco_t = np.full(n_sim, d_banco0 * (1.0 if esc == "inercial" else max(0.55, 1.0 - 0.10 * (t + 1))))
            D_tot_t = d_banco_t + prov_t
            dD_t = D_tot_t - D_tot_prev

            int_bruto_t = d_banco_t * (0.07 + np.maximum(0.0, dembi_sim[:, t] * 0.5)) + d_prov_con_t * ultimo.get("i_prov", 0.1113)
            fcfd_t = int_bruto_t * (1.0 - T_IMP) - dD_t
            fcfe_t = fcff_t - fcfd_t

            # Valor de activos V_t en cada trayectoria (DCF/EV + shock estructural de mercado emergente)
            ebitda_t = nopat_t / (1.0 - T_IMP) + 0.65
            v_fund_t = np.maximum(15.0, K_t + np.clip(eva_t / np.maximum(0.05, wacc_t), -K_t * 0.70, K_t * 1.1)) + 6.5
            # Volatilidad estructural de valuación de activos en mercado emergente (correlacionada con EMBI y margen)
            shock_val_t = np.exp(-0.5 * (0.20 ** 2) + 0.14 * E[:, t, 1] - 0.14 * E[:, t, 2])
            v_t = np.maximum(8.0, v_fund_t * shock_val_t)

            # Punto de default integral KMV en cada trayectoria (barrera de exigibilidad bancaria + comercial)
            theta_con = np.clip(0.80 + 1.5 * np.maximum(0.0, dembi_sim[:, t]), 0.80, 1.0)
            F_t = d_banco_t + theta_con * d_prov_con_t + 0.35 * d_prov_sin_t
            default_t = v_t < F_t
            pd_marg = float(np.mean(default_t))
            vivo = vivo & (~default_t)
            pd_acum = float(1.0 - np.mean(vivo))

            # DD media implícita
            dd_med = float(np.median(np.log(np.maximum(1e-3, v_t / F_t)) / 0.24))

            fcff_mat[:, t] = fcff_t
            eva_mat[:, t] = eva_t

            anios.append({
                "t": t + 1,
                "ej": int(ultimo["ej"]) + t + 1,
                "eva_p10": round(float(np.percentile(eva_t, 10)), 2),
                "eva_p50": round(float(np.percentile(eva_t, 50)), 2),
                "eva_p90": round(float(np.percentile(eva_t, 90)), 2),
                "p_eva_neg": round(float(np.mean(eva_t < 0)), 4),
                "fcff_p10": round(float(np.percentile(fcff_t, 10)), 2),
                "fcff_p50": round(float(np.percentile(fcff_t, 50)), 2),
                "fcff_p90": round(float(np.percentile(fcff_t, 90)), 2),
                "fcfe_p50": round(float(np.percentile(fcfe_t, 50)), 2),
                "fcfd_p50": round(float(np.percentile(fcfd_t, 50)), 2),
                "pd_marginal": round(pd_marg, 4),
                "pd_acumulada": round(pd_acum, 4),
                "dd_mediana": round(dd_med, 2),
                "v_mediana": round(float(np.median(v_t)), 2),
                "F_mediana": round(float(np.median(F_t)), 2),
            })
            K_prev = K_t
            D_tot_prev = D_tot_t

        # Valor presente esperado del Equity (APV simplificado + Merton Call)
        vp_fcff = float(np.mean(np.sum(fcff_mat / ((1.0 + wacc0) ** np.arange(1, 6)), axis=1)))
        tv = float(np.mean(np.maximum(0.0, fcff_mat[:, -1] * 1.03 / max(0.03, wacc0 - 0.025)))) / ((1.0 + wacc0) ** 5)
        ev_esp = max(10.0, vp_fcff + tv)
        m_fin = merton_estructural(ev_esp + 6.5, d_banco0 + 0.65 * d_prov_con0 + 0.25 * d_prov_sin0, 0.24, rf0, max(0.03, wacc0), 1.0)

        resultados[esc] = {
            "anios": anios,
            "pd_5a": anios[-1]["pd_acumulada"],
            "eva_5a_acum": round(float(np.median(np.sum(eva_mat, axis=1))), 2),
            "fcff_5a_acum": round(float(np.median(np.sum(fcff_mat, axis=1))), 2),
            "ev_esperado": round(ev_esp, 2),
            "equity_merton": m_fin["equity_call"],
            "equity_neto_dlom": m_fin["equity_neto_dlom"],
            "rating_final": _rating_pd(anios[-1]["pd_marginal"])[0],
        }
    return resultados


def simular_trilema(params: dict | None = None, base_ej: dict | None = None) -> dict:
    """Simulador acoplado de 6 palancas sobre los 3 vértices del Trilema en tiempo real.

    Parámetros (todos delta respecto de la base actual):
      - d_margen_pp:  cambio en margen operativo sobre ventas (en puntos porcentuales, ej. +1.5)
      - d_dso:        cambio en días de cobro (ej. -18 días)
      - d_dio:        cambio en días de inventario (ej. -10 días)
      - d_est_pct:    reducción/aumento de gastos de estructura (en %, ej. -10 %)
      - d_prov_pct:   sustitución de proveedores con interés caro (en %, ej. -25 %)
      - d_embi_bps:   shock en riesgo país EMBI (en bps, ej. +200 o -200)
    """
    p = params or {}
    if base_ej is None:
        anuales, _, vb = _cargar_fuentes()
        fl = _calcular_tres_flujos_anuales(anuales, vb)
        _z2_oficial(fl)
        base_ej = fl[-1]

    d_margen = float(p.get("d_margen_pp", 0.0)) / 100.0
    d_dso = float(p.get("d_dso", 0.0))
    d_dio = float(p.get("d_dio", 0.0))
    d_est = float(p.get("d_est_pct", 0.0)) / 100.0
    d_prov = float(p.get("d_prov_pct", 0.0)) / 100.0
    d_embi = float(p.get("d_embi_bps", 0.0)) / 10000.0

    S = base_ej["ventas"]
    K0 = base_ej["K"]
    nopat0 = base_ej["nopat_rep"]
    wacc0 = base_ej["wacc"]
    rf0 = base_ej["rf"]
    embi0 = base_ej["embi"]
    d_banco0 = base_ej["d_banco"]
    d_prov_con0 = base_ej["d_prov_con"]
    d_prov_sin0 = base_ej["d_prov_sin"]
    pn0 = base_ej["pn"]

    # 1) Efecto en Rentabilidad (NOPAT, K, ROIC, WACC, EVA)
    # Estructura base ~ 10.5% de ventas
    est_base = S * 0.105
    d_nopat_mg = S * d_margen * (1.0 - T_IMP)
    d_nopat_est = -est_base * d_est * (1.0 - T_IMP)
    nopat1 = nopat0 + d_nopat_mg + d_nopat_est

    # Liberación/consumo de capital de trabajo por DSO y DIO
    cmv_est = S * 0.89
    dK_dso = (S / 365.0) * d_dso
    dK_dio = (cmv_est / 365.0) * d_dio
    dK = dK_dso + dK_dio
    K1 = max(20.0, K0 + dK)
    caja_liberada = -dK

    # Efecto en estructura de financiamiento y WACC
    # La caja liberada del capital de trabajo (DSO/DIO) cancela 1-a-1 proveedor caro (11,13%) y luego banco,
    # o se acumula como caja excedente (que suma 1-a-1 al valor de activos V1).
    d_prov_con_obj = max(0.0, d_prov_con0 * (1.0 + d_prov))
    sustitucion_manual = max(0.0, d_prov_con0 - d_prov_con_obj)
    caja_para_prov = min(max(0.0, caja_liberada), d_prov_con_obj)
    d_prov_con1 = max(0.0, d_prov_con_obj - caja_para_prov)
    caja_remanente = max(0.0, caja_liberada - caja_para_prov)
    caja_para_banco = min(caja_remanente, max(0.0, d_banco0 - 0.5))
    caja_excedente = max(0.0, caja_remanente - caja_para_banco)

    # Si hubo necesidad de caja (caja_liberada < 0), se financia con deuda bancaria
    deficit_caja = max(0.0, -caja_liberada)
    d_banco1 = max(0.5, d_banco0 + sustitucion_manual + deficit_caja - caja_para_banco)
    d_prov_sin1 = d_prov_sin0

    embi1 = max(0.015, embi0 + d_embi)
    ahorro_prov_tot = max(0.0, d_prov_con0 - d_prov_con1)
    wacc_ahorro_prov = -0.0413 * (1.0 - T_IMP) * (ahorro_prov_tot / max(1.0, K1))
    wacc1 = max(0.032, wacc0 + 0.35 * d_embi + wacc_ahorro_prov)

    roic1 = nopat1 / K1
    spread1 = roic1 - wacc1
    eva1 = nopat1 - wacc1 * K1
    eva0 = base_ej["eva_rep"]

    # 2) Efecto en Liquidez (Los Tres Flujos: FCFF = FCFE + FCFD)
    fcff1 = nopat1 - dK
    intereses1 = d_banco1 * (0.07 + max(0.0, d_embi * 0.5)) + d_prov_con1 * base_ej.get("i_prov", 0.1113)
    escudo1 = intereses1 * T_IMP
    delta_D1 = (d_banco1 + d_prov_con1 + d_prov_sin1) - (d_banco0 + d_prov_con0 + d_prov_sin0)
    fcfd1_d_imp = intereses1 * (1.0 - T_IMP) - delta_D1
    fcfe1 = fcff1 - fcfd1_d_imp

    # 3) Efecto en Solvencia (Merton EM Privado + Altman Z'')
    # Valor de activos = Valor operativo (K1 + VP(EVA)) + Activos no operativos (6,5) + Caja excedente
    ebit1 = nopat1 / (1.0 - T_IMP)
    ebitda1 = ebit1 + base_ej["da"]
    v_op1 = max(K1 * 0.65, K1 + eva1 / max(0.05, wacc1))
    v_mult1 = max(K1 * 0.65, ebitda1 * EV_EBITDA_COMP)
    V1 = (0.60 * v_op1 + 0.40 * v_mult1) + 6.5 + caja_excedente

    sigma1 = sqrt(SIGMA_IND_BASE ** 2 + (LAMBDA_EMBI * max(0.02, embi1 * 0.45)) ** 2)
    mu1 = max(0.025, rf0 + 0.5 * (roic1 - rf0))
    # Barrera agro-integral: deuda bancaria + 80% proveedores con interés + 35% proveedores sin costo
    F_agro1 = max(1.0, d_banco1 + 0.80 * d_prov_con1 + 0.35 * d_prov_sin1)
    F_banco1 = max(0.5, d_banco1)

    m_agro1 = merton_estructural(V1, F_agro1, sigma1, rf0, mu1, 1.0)
    m_banco1 = merton_estructural(V1, F_banco1, sigma1, rf0, mu1, 1.0)

    # Altman Z'' actualizado
    pn1 = max(1.0, pn0 + (nopat1 - intereses1 * (1.0 - T_IMP)))
    pas1 = max(1.0, d_banco1 + d_prov_con1 + d_prov_sin1)
    act1 = K1 + 6.5
    ct1 = K1 - (S * 0.028) - pas1
    z2_1 = _AL.z(ct1 / act1, pn1 * 0.72 / act1, ebit1 / act1, pn1 / pas1)
    z2_crudo = z2_1
    if base_ej.get("z2_fuente") and any(p.get(k) for k in ("d_margen_pp", "d_dso", "d_dio", "d_est_pct", "d_prov_pct", "d_embi_bps")):
        # parte del Z″ oficial y le suma la variación que da la aproximación (auditoría 24/11/2026)
        z2_1 = base_ej["z2"] + (z2_crudo - simular_trilema({}, base_ej)["solvencia"]["z2_crudo"])
    elif base_ej.get("z2_fuente"):
        z2_1 = base_ej["z2"]

    return {
        "inputs": {
            "d_margen_pp": round(d_margen * 100, 2),
            "d_dso": round(d_dso, 1),
            "d_dio": round(d_dio, 1),
            "d_est_pct": round(d_est * 100, 1),
            "d_prov_pct": round(d_prov * 100, 1),
            "d_embi_bps": round(d_embi * 10000, 0),
        },
        "rentabilidad": {
            "nopat": round(nopat1, 3),
            "K": round(K1, 3),
            "roic": round(roic1, 5),
            "wacc": round(wacc1, 5),
            "spread": round(spread1, 5),
            "eva": round(eva1, 3),
            "d_eva": round(eva1 - eva0, 3),
        },
        "liquidez": {
            "fcff": round(fcff1, 3),
            "fcfe": round(fcfe1, 3),
            "fcfd_d_imp": round(fcfd1_d_imp, 3),
            "escudo_fiscal": round(escudo1, 3),
            "caja_liberada": round(caja_liberada, 3),
            "check": round(fcff1 - (fcfe1 + fcfd1_d_imp), 6),
        },
        "solvencia": {
            "merton_agro": m_agro1,
            "merton_banco": m_banco1,
            "z2": round(z2_1, 2),
            "z2_crudo": round(z2_crudo, 4),
            "cobertura": round(ebit1 / max(0.05, intereses1), 2),
            "d_pd_agro_pp": round((m_agro1["pd"] - base_ej["merton_agro"]["pd"]) * 100, 2),
            "d_equity": round(m_agro1["equity_call"] - base_ej["merton_agro"]["equity_call"], 2),
        },
    }


def _matriz_elasticidades(base_ej: dict) -> list[dict]:
    """Calcula la matriz de elasticidades cruzadas: 6 palancas × impacto en los 3 vértices."""
    escenarios = [
        ("Margen insumos (+1 pp)", {"d_margen_pp": 1.0}),
        ("Días de cobro (−15 d)", {"d_dso": -15.0}),
        ("Días de stock (−10 d)", {"d_dio": -10.0}),
        ("Estructura fija (−10%)", {"d_est_pct": -10.0}),
        ("Sustituir prov. caro (−25%)", {"d_prov_pct": -25.0}),
        ("Shock Riesgo País (+250 bps)", {"d_embi_bps": 250.0}),
    ]
    base_sim = simular_trilema({}, base_ej)
    filas = []
    for nombre, p in escenarios:
        s = simular_trilema(p, base_ej)
        filas.append({
            "palanca": nombre,
            "d_eva": round(s["rentabilidad"]["eva"] - base_sim["rentabilidad"]["eva"], 2),
            "d_spread_pp": round((s["rentabilidad"]["spread"] - base_sim["rentabilidad"]["spread"]) * 100, 2),
            "d_fcff": round(s["liquidez"]["fcff"] - base_sim["liquidez"]["fcff"], 2),
            "d_fcfe": round(s["liquidez"]["fcfe"] - base_sim["liquidez"]["fcfe"], 2),
            "d_dd": round(s["solvencia"]["merton_agro"]["dd"] - base_sim["solvencia"]["merton_agro"]["dd"], 2),
            "d_pd_pp": round((s["solvencia"]["merton_agro"]["pd"] - base_sim["solvencia"]["merton_agro"]["pd"]) * 100, 2),
            "d_equity": round(s["solvencia"]["merton_agro"]["equity_call"] - base_sim["solvencia"]["merton_agro"]["equity_call"], 2),
        })
    return filas


def _calidad_contable_y_cierre(anuales: list[dict], serie: dict) -> dict:
    """Conecta Calidad Contable (IIC, Beneish simplificado) con el estado de Cierre y RT 54."""
    u_ej = anuales[-1]
    p_ej = anuales[-2] if len(anuales) >= 2 else u_ej
    u_mes = next((f for f in serie["meses"] if f["ym"] == serie.get("ultimo_presentable")), serie["meses"][-1])   # mes presentable (estado_mes)

    # Índice de Ilusión Contable (ROIC total reportado vs ROIC repetible económico)
    roic_tot = float(u_mes.get("roic") or 0.0)
    roic_rep = float(u_mes.get("roic_rep") or 0.0)
    iic = round(roic_tot / roic_rep, 2) if abs(roic_rep) > 0.002 else None

    # Beneish M-Score componentes clave observables (DSRI, GMI, SGI, TATA)
    dso_hoy = float(u_mes.get("d_cobro") or 100.0)
    dso_ant = float(serie["meses"][-13].get("d_cobro") or dso_hoy) if len(serie["meses"]) > 13 else dso_hoy
    dsri = round(dso_hoy / max(1.0, dso_ant), 3)

    mb_hoy = 1.0 - float(u_mes.get("cmv", 0)) / max(1.0, float(u_mes.get("ventas", 1)))
    mb_ant = 1.0 - float(serie["meses"][-13].get("cmv", 0)) / max(1.0, float(serie["meses"][-13].get("ventas", 1))) if len(serie["meses"]) > 13 else mb_hoy
    gmi = round(mb_ant / max(0.01, mb_hoy), 3)

    sgi = round(float(u_mes.get("ventas", 1)) / max(1.0, float(serie["meses"][-13].get("ventas", 1))), 3) if len(serie["meses"]) > 13 else 1.0

    # TATA = (NOPAT - FCFF) / Activos totales ~ devengamientos sobre activos
    K_hoy = float(u_ej["K"])
    K_ant = float(p_ej["K"])
    tata = round((float(u_ej["nopat_aj"]) - (float(u_ej["nopat_aj"]) - (K_hoy - K_ant))) / max(1.0, K_hoy + 6.5), 3)

    # M-Score aproximado (componentes neutrales en 1.0 para AQI/DEPI/SGAI/LVGI cuando no hay apertura)
    m_score = round(-4.84 + 0.92 * dsri + 0.528 * gmi + 0.404 * 1.0 + 0.892 * sgi + 0.115 * 1.0 - 0.172 * 1.0 + 4.679 * tata - 0.327 * 1.0, 2)
    m_alerta = m_score > -1.78

    # Estado último cierre impositivo/contable
    cierre_res = {}
    try:
        dirs = sorted((CIERRE_DIR / "trabajo").glob("20??-??"))
        if dirs:
            ult_dir = dirs[-1]
            rp = ult_dir / "resultado.json"
            if rp.exists():
                R = json.loads(rp.read_text(encoding="utf-8"))
                res = R.get("resumen") or {}
                cierre_res = {
                    "mes": ult_dir.name,
                    "pasos_ok": res.get("ok"),
                    "pasos_tot": res.get("pasos"),
                    "controles_ok": res.get("controles_ok"),
                    "controles_tot": res.get("controles"),
                    "alertas": res.get("alertas"),
                    "errores": res.get("errores"),
                    "pagos_n": res.get("pagos"),
                }
    except Exception:
        pass

    return {
        "iic": iic,
        "dsri": dsri,
        "gmi": gmi,
        "sgi": sgi,
        "tata": tata,
        "beneish_m": m_score,
        "beneish_alerta": m_alerta,
        "beneish_umbral": -1.78,
        "cierre_ultimo": cierre_res,
    }


def buscar_rag(query: str, tema: str | None = None, k: int = 5) -> dict:
    """Consulta en modo sólo lectura la biblioteca RAG de JPR (e:\\LECTURA OBLIGADA\\_rag_jpr\\biblioteca2.db)."""
    db_path = RAG_DIR / "biblioteca2.db"
    if not db_path.exists():
        return {"disponible": False, "query": query, "resultados": [], "nota": "Biblioteca RAG no encontrada en disco."}
    try:
        rag_str = str(RAG_DIR)
        if rag_str not in sys.path:
            sys.path.insert(0, rag_str)
        import buscar as rag_buscar  # type: ignore

        con = rag_buscar.abrir()
        try:
            q_clean = " ".join(w for w in query.replace(" OR ", " ").split() if w.strip())
            filas, _ = rag_buscar.buscar(con, q_clean, min(max(1, k), 12), None, tema or None, 2, None)
            out = []
            for doc_id, pg, score, texto, titulo, autor, tm, tipo in filas:
                out.append({
                    "doc_id": doc_id,
                    "titulo": titulo,
                    "autor": autor or "JPR / Biblioteca",
                    "tema": tm or "",
                    "tipo": tipo or "libro",
                    "pagina": pg,
                    "extracto": rag_buscar.resaltar(texto, q_clean, 420),
                })
            return {"disponible": True, "query": query, "n": len(out), "resultados": out}
        finally:
            con.close()
    except Exception as e:
        return {"disponible": False, "query": query, "resultados": [], "nota": str(e)}


def _citas_fundacionales() -> list[dict]:
    """Citas verificadas del RAG de e:\\LECTURA OBLIGADA que sustentan el marco del Trilema."""
    consultas = [
        ("Rentabilidad · EVA y Key Value Driver", "ROIC WACC growth value", "MCKINSEY"),
        ("Liquidez · Reconciliación FCFF = FCFE + FCFD", "FCFF FCFE FCFD", None),
        ("Solvencia · Merton Privado y Capacidad de Deuda", "Merton distance default private", None),
        ("Mercados Emergentes · CAPM Híbrido y Riesgo País", "emerging markets country risk", "PEREIRO"),
    ]
    citas = []
    for eje, q, tema in consultas:
        r = buscar_rag(q, tema=tema, k=2)
        if r.get("resultados"):
            top = r["resultados"][0]
            citas.append({"eje": eje, **top})
    return citas


def _z2_oficial(flujos: list[dict]) -> None:
    """Auditoría 24/11/2026: el Z″ que se muestra es el oficial de valuacion/valor_solvencia.py (balance anual, fórmula única altman.py), el mismo de
    Valor y solvencia y del plan. El de este módulo (activo ≈ K + 6,5, PN × 0,72) daba 4,52 y queda como z2_aprox, sólo para mover el
    simulador por diferencia."""
    try:
        vs = json.loads((ROIC_JSON.parent.parent / "valuacion" / "datos" / "valor_solvencia.json").read_text(encoding="utf-8"))
        of = {int(a["ej"]): a for a in vs["altman"]["anual"] if a.get("z") is not None}
    except Exception:
        return
    for f in flujos:
        a = of.get(int(f["ej"]))
        if a:
            f["z2"] = round(float(a["z"]), 2)
            f["z2_fuente"] = "valuacion/valor_solvencia.py (balance anual) · " + _AL.ETIQUETA


def calcular() -> dict:
    """Calcula y cachea todo el ecosistema del Trilema de Valor para DESAB."""
    global _CACHE_TRILEMA, _CACHE_MTIME
    mtime = max(
        ROIC_JSON.stat().st_mtime if ROIC_JSON.exists() else 0.0,
        SERIE_JSON.stat().st_mtime if SERIE_JSON.exists() else 0.0,
    )
    if _CACHE_TRILEMA is not None and _CACHE_MTIME == mtime:
        return _CACHE_TRILEMA

    anuales, serie, vb = _cargar_fuentes()
    flujos = _calcular_tres_flujos_anuales(anuales, vb)
    _z2_oficial(flujos)
    ultimo_ej = flujos[-1]
    u_mes = next((f for f in serie["meses"] if f["ym"] == serie.get("ultimo_presentable")), serie["meses"][-1])   # mes presentable (estado_mes)

    # Puntajes normalizados [0..100] de los 3 vértices del Trilema para el radar ejecutivo
    # 1. Rentabilidad: 50 en spread=0, ±10 pts por cada pp de spread repetible
    sc_rent = round(max(0.0, min(100.0, 50.0 + (float(u_mes.get("spread_rep") or 0.0) * 100.0) * 10.0)), 1)
    # 2. Liquidez: combina conversión FCFF/NOPAT y CCEv vs sector
    fcff_pos = 1.0 if ultimo_ej["fcff"] >= 0 else 0.0
    sc_liq = round(max(0.0, min(100.0, 45.0 + fcff_pos * 20.0 + max(-35.0, min(35.0, ultimo_ej["fcff"] * 3.0)))), 1)
    # 3. Solvencia: basada en PD Merton Agro-Integral (0% -> 100, 10% -> 50, >=25% -> 5)
    pd_agro = ultimo_ej["merton_agro"]["pd"]
    sc_solv = round(max(5.0, min(100.0, 100.0 - pd_agro * 420.0)), 1)

    prospectivo = _merton_prospectivo_5a(ultimo_ej, n_sim=4000)
    elasticidades = _matriz_elasticidades(ultimo_ej)
    calidad = _calidad_contable_y_cierre(anuales, serie)
    citas = _citas_fundacionales()

    # Diagnóstico ejecutivo McKinsey/BCG por reglas
    alertas_trilema = []
    if float(u_mes.get("eva") or 0.0) < 0:
        alertas_trilema.append({
            "vertice": "Rentabilidad",
            "sem": "no",
            "titulo": "EVA negativo estructural",
            "detalle": f"Spread repetible {float(u_mes.get('spread_rep', 0))*100:+.2f} pp (EVA 12m USD {float(u_mes.get('eva', 0)):+.2f} M). Cada dólar adicional de capital hoy destruye valor.",
        })
    if ultimo_ej["d_prov_con"] / max(1.0, ultimo_ej["K"]) > 0.35:
        alertas_trilema.append({
            "vertice": "Solvencia",
            "sem": "av" if ultimo_ej["merton_agro"]["pd"] < 0.08 else "no",
            "titulo": "Dependencia crítica de crédito comercial caro",
            "detalle": f"Proveedores financian el {(ultimo_ej['d_prov_con']+ultimo_ej['d_prov_sin'])/ultimo_ej['K']*100:.0f}% de K ({ultimo_ej['d_prov_con']:.1f} M al {ultimo_ej['i_prov']*100:.2f}% USD, costo efectivo medido). PD Merton salta de {ultimo_ej['merton_banco']['pd']*100:.2f}% (lente bancaria) a {ultimo_ej['merton_agro']['pd']*100:.2f}% (lente agro-integral).",
        })
    if ultimo_ej["brecha_g"] > 0.02:
        alertas_trilema.append({
            "vertice": "Liquidez",
            "sem": "av",
            "titulo": "Paradoja del crecimiento activa",
            "detalle": f"Ventas crecen {ultimo_ej['g_ventas']*100:.1f}% vs crecimiento sostenible g* de {ultimo_ej['g_sostenible']*100:.1f}% (brecha +{ultimo_ej['brecha_g']*100:.1f} pp). Crecer sin mejorar margen y ciclo consume caja.",
        })

    data = {
        "ultimo_mes": u_mes["ym"],
        "ultimo_ej": ultimo_ej["ej"],
        "triangulo": {
            "rentabilidad": sc_rent,
            "liquidez": sc_liq,
            "solvencia": sc_solv,
            "equilibrio": round((sc_rent + sc_liq + sc_solv) / 3.0, 1),
        },
        "resumen_actual": {
            "eva_12m": round(float(u_mes.get("eva") or 0.0), 3),
            "eva_rep_12m": round(float(u_mes.get("eva_rep") or 0.0), 3),
            "roic_12m": round(float(u_mes.get("roic") or 0.0), 5),
            "roic_rep_12m": round(float(u_mes.get("roic_rep") or 0.0), 5),
            "wacc_12m": round(float(u_mes.get("wacc") or 0.0), 5),
            "spread_12m": round(float(u_mes.get("spread") or 0.0), 5),
            "spread_rep_12m": round(float(u_mes.get("spread_rep") or 0.0), 5),
            "fcff_ej": ultimo_ej["fcff"],
            "fcfe_ej": ultimo_ej["fcfe"],
            "fcfd_ej": ultimo_ej["fcfd_d_imp"],
            "escudo_fiscal_ej": ultimo_ej["escudo_fiscal"],
            "merton_banco": ultimo_ej["merton_banco"],
            "merton_agro": ultimo_ej["merton_agro"],
            "z2": ultimo_ej["z2"],
            "altman_version": _AL.ETIQUETA,
            "cobertura": ultimo_ej["cobertura"],
            "dscr": ultimo_ej["dscr"],
            "g_ventas": ultimo_ej["g_ventas"],
            "g_sostenible": ultimo_ej["g_sostenible"],
            "brecha_g": ultimo_ej["brecha_g"],
        },
        "flujos_anuales": flujos,
        "prospectivo_5a": prospectivo,
        "elasticidades": elasticidades,
        "calidad_contable": calidad,
        "alertas": alertas_trilema,
        "citas_rag": citas,
        "base_simulador": {
            "ventas": ultimo_ej["ventas"],
            "K": ultimo_ej["K"],
            "nopat_rep": ultimo_ej["nopat_rep"],
            "wacc": ultimo_ej["wacc"],
            "eva_rep": ultimo_ej["eva_rep"],
            "fcff": ultimo_ej["fcff"],
            "fcfe": ultimo_ej["fcfe"],
            "fcfd_d_imp": ultimo_ej["fcfd_d_imp"],
            "dd_agro": ultimo_ej["merton_agro"]["dd"],
            "pd_agro": ultimo_ej["merton_agro"]["pd"],
            "equity_call": ultimo_ej["merton_agro"]["equity_call"],
            "z2": ultimo_ej["z2"],
            "altman_version": _AL.ETIQUETA,
        },
    }
    _CACHE_TRILEMA = data
    _CACHE_MTIME = mtime
    return data
