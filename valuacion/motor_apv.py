"""Valor Presente Ajustado (APV) de DESAB, el método del informe «Cuánto vale».

APV = Vu (FCFF a Ku) + escudo fiscal riesgoso (T × mín(intereses; EBIT) a ψ) + subsidio de tasa del proveedor ((Kd − i) × (1 − T) × deuda
a Kd) − costos esperados de dificultades financieras (Σ supervivencia × PD × 25 % del valor a Ku). Patrimonio = APV + no operativos − deuda;
si da negativo, con responsabilidad limitada vale como una opción de compra sobre la firma (Merton). Al final, descuento por falta de
liquidez de Finnerty. Cinco años explícitos más perpetuidad por la fórmula de los generadores de valor (RONIC = ROIC del último año).
Todo en millones de USD nominales. Desde el 29/11/2026 el Ku lleva las primas de tamaño e iliquidez (tabla única, parametros_capital.py) y no se descuenta un DLOM aparte: el Finnerty se informa sólo como referencia (regla M4: primas en la tasa o DLOM, nunca las dos).
"""
from __future__ import annotations

from math import erf, exp, log, sqrt

T = 0.35
import parametros_capital as PC
_PC = PC.valores()
# desde el 29/11/2026 los parámetros de tasa salen de la tabla única (antes: βu 0,80, R² 0,30, EMBI × 1,52, «regla de la casa»)
DEF = dict(
    rf=_PC["rf"], erp=_PC["erp"], embi=_PC["embi"], beta_u=_PC["beta_u"], r2=_PC["r2"], beta_pais=_PC["beta_pais"], tamano=_PC["tam"], iliquidez=_PC["ili"], spread_pyme=0.03,
    g_ventas=0.03, g_term=0.03, i_banco=0.07, nonop=6.5, pn0=12.55, ajuste_ebit=1.0958,
    lgd=0.25, sigma_activos=0.245, anios_merton=1.0, anios_venta=2.0, sigma_tope=1.2,
    pd_liq_igual=0.081225, pd_liq_plan=0.0183,
    # plan «Quince campañas»: margen operativo después de impuestos y capital invertido sobre ventas al final de la transición
    plan_margen=[0.02340, 0.03025, 0.03711, 0.03712, 0.03713], plan_capital=[0.3876, 0.3505, 0.3135, 0.3135, 0.3135], plan_prov=0.75,
)
N_ = lambda x: 0.5 * (1 + erf(x / sqrt(2)))


def tasas(p):
    P = {**_PC, "beta_u": p["beta_u"], "r2": p["r2"], "beta_pais": p.get("beta_pais", _PC["beta_pais"]), "tam": p["tamano"], "ili": p["iliquidez"]}
    ku = PC.ku(p["rf"], p["erp"], p["embi"], P)          # Pereiro, riesgo país una sola vez, primas en la tasa (tabla única)
    kd = p["rf"] + p["embi"] + p["spread_pyme"]
    return ku, kd


def caminos(x0: dict, bal: dict, p: dict) -> dict:
    """Proyección a 5 años de los dos caminos. x0 = fila del último ejercicio de la serie de Rentabilidad."""
    S0, K0, D0p, Db, i_prov = x0["ventas"], x0["K"], x0["Dprov"], max(x0["banco"], 0), x0["i_prov"]
    m0, ks0, prov0 = x0["nopat_aj"] / S0, K0 / S0, D0p / K0
    out = {}
    for esc in ("igual", "plan"):
        filas, S = [], S0
        for t in range(5):
            S = S * (1 + p["g_ventas"])
            m = m0 if esc == "igual" else p["plan_margen"][t]
            ks = ks0 if esc == "igual" else p["plan_capital"][t]
            sp = prov0 if esc == "igual" else p["plan_prov"]
            NOP, K = S * m, S * ks
            Dp = K * sp
            Int = Dp * i_prov + Db * p["i_banco"]
            EBIT = NOP / (1 - T) - p["ajuste_ebit"]
            filas.append(dict(t=t + 1, S=S, NOP=NOP, K=K, Dp=Dp, Db=Db, Int=Int, EBIT=EBIT))
        out[esc] = filas
    return out


def _altman(bal, K0, D0p, f, pn, re):
    """Z'' de Altman para emergentes (con la constante 3,25, sin X5), con el balance del último cierre movido por el capital y la deuda."""
    tc = bal["tc"]
    TA0, PAS0, AC0 = (bal["ac"] + bal["anc"]) / tc, bal["pas"] / tc, bal["ac"] / tc
    TA = TA0 + (f["K"] - K0)
    WC = (AC0 - PAS0) + (f["K"] - K0) - (f["Dp"] - D0p)
    TL = max(TA - pn, 1e-6)
    import altman as AL                     # fórmula única (revisión 30/11/2026, punto 4)
    return AL.z(WC / TA, re / TA, f["EBIT"] / TA, pn / TL)


def merton_call(V, D, s, T_, r):
    if V <= 0:
        return 0.0
    d1 = (log(V / D) + (r + s * s / 2) * T_) / (s * sqrt(T_)); d2 = d1 - s * sqrt(T_)
    return V * N_(d1) - D * exp(-r * T_) * N_(d2)


def finnerty(s, T_):
    v2 = s * s * T_ + log(2 * (exp(s * s * T_) - s * s * T_ - 1)) - 2 * log(exp(s * s * T_) - 1)
    a = sqrt(max(v2, 0)) / 2
    return N_(a) - N_(-a)


def _nucleo(x0: dict, bal: dict, p: dict) -> dict:
    ku, kd = tasas(p)
    C = caminos(x0, bal, p)
    K0, D0p, Db = x0["K"], x0["Dprov"], max(x0["banco"], 0)
    i_prov = x0["i_prov"]
    D0 = D0p + Db
    res = {}
    for esc, filas in C.items():
        pn = p["pn0"]; re = bal["resultados"] / bal["tc"]; Kprev = K0
        pv_fcff = pv_ts = pv_sub = 0.0; fts = fsub = 1.0
        surv = 1.0; cfd_flujos = []
        pdliq = p["pd_liq_igual"] if esc == "igual" else p["pd_liq_plan"]
        for f in filas:
            t = f["t"]
            f["roic"] = f["NOP"] / Kprev                      # retorno sobre el capital del inicio del año
            f["FCFF"] = f["NOP"] - (f["K"] - Kprev); Kprev = f["K"]
            f["cov"] = f["EBIT"] / f["Int"] if f["Int"] else 9
            f["TS"] = T * max(0.0, min(f["Int"], f["EBIT"]))
            wd = min(1.0, max(0.0, f["cov"] - 1)); f["psi"] = wd * kd + (1 - wd) * ku
            f["SUB"] = (kd - i_prov) * (1 - T) * f["Dp"]
            f["RN"] = f["NOP"] - f["Int"] * (1 - T)
            pn += f["RN"]; re += f["RN"]; f["PN"] = pn
            f["Z"] = _altman(bal, K0, D0p, f, pn, re)
            pd_alt = 1 / (1 + exp(-5.18 + 1.55 * f["Z"]))
            f["PD_altman"] = pd_alt; f["PD"] = max(pd_alt, pdliq)
            pv_fcff += f["FCFF"] / (1 + ku) ** t
            pv_ts += f["TS"] / (1 + f["psi"]) ** t; fts = (1 + f["psi"]) ** t
            pv_sub += f["SUB"] / (1 + kd) ** t
            cfd_flujos.append((t, surv * f["PD"])); surv *= 1 - f["PD"]
        u = filas[-1]; g = p["g_term"]
        ronic = u["roic"]
        nop6 = u["NOP"] * (1 + g)
        tv = nop6 * (1 - g / ronic) / (ku - g) if ronic > 0 else nop6 / (ku - g)
        pv_tv = tv / (1 + ku) ** 5
        Vu = pv_fcff + pv_tv
        TS = pv_ts + u["TS"] * (1 + g) / (u["psi"] - g) / fts
        SUB = pv_sub + u["SUB"] * (1 + g) / (kd - g) / (1 + kd) ** 5
        V_pre = Vu + TS + SUB
        perd = lambda t: p["lgd"] * V_pre * (1 + g) ** t           # el valor en juego crece con el negocio
        CFD = sum(q * perd(t) / (1 + ku) ** t for t, q in cfd_flujos) + surv * u["PD"] * perd(6) / (ku + u["PD"] - g) / (1 + ku) ** 5
        APV = V_pre - CFD
        E = APV + p["nonop"] - D0
        E_opt = merton_call(APV + p["nonop"], D0, p["sigma_activos"], p["anios_merton"], p["rf"])
        E_val = E if E > 0 else E_opt
        lev = (APV + p["nonop"]) / max(E_val, 1e-6)
        sigE = min(p["sigma_activos"] * lev, p["sigma_tope"])
        dlom = finnerty(sigE, p["anios_venta"])
        res[esc] = dict(Vu=Vu, pv_fcff=pv_fcff, pv_tv=pv_tv, TS=TS, SUB=SUB, CFD=CFD, APV=APV, D0=D0, nonop=p["nonop"], E=E, E_opcion=E_opt,
                        E_valor=E_val, sigE=sigE, dlom=0.0, dlom_finnerty_referencia=dlom, E_liq=E_val, dependencia_proveedor=SUB / APV if APV else None, yrs=filas)
    return res


def valuar(x0: dict, bal: dict, params: dict | None = None) -> dict:
    p = {**DEF, **(params or {})}
    ku, kd = tasas(p)
    res = _nucleo(x0, bal, p)
    sens = []
    for dk in (-0.03, -0.015, 0.0, 0.015, 0.03):
        fila = {"ku": ku + dk}
        for g in (0.01, 0.02, 0.03, 0.04):
            q = dict(p, tamano=p["tamano"] + dk, g_term=g)
            r = _nucleo(x0, bal, q)
            fila[f"{g:.2f}"] = {e: r[e]["E"] for e in r}
        sens.append(fila)
    return dict(ku=ku, ku_plataforma=ku, kd=kd, params=p, res=res, sens=sens, metodo=__doc__.strip())
