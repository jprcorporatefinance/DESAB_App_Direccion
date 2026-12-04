"""Óptimo integrado de DESAB: una sola fórmula que decide a la vez para crear valor, tener la liquidez necesaria, cuidar la
solvencia y administrar el riesgo (04/12/2026).

    python -X utf8 -m pentagono.optimo_integrado        -> pentagono/datos/optimo_integrado.json
    GET /api/pentagono/optimo-integrado (?rehacer=1&lambda=3&alfa=0.10&zmeta=5.23)

Por qué existe. Había cinco optimizadores, cada uno con su objetivo (posición óptima: E − λ·CVaR de la caja; posición
oficial: costo − EVA con caja mínima; equilibrio: EVA con penalidades; neurosimbólica: EVA con reglas; valor y solvencia:
valor del patrimonio). Cada uno mira una parte y ninguno ve lo que su decisión le hace a las otras. Este programa las junta en
un solo problema, con los mismos escenarios, y devuelve además cuánto EVA cuesta cada restricción (precio sombra): ésa es la
relación entre valor, liquidez, solvencia y riesgo, medida.

LA FÓRMULA (programa lineal estocástico, HiGHS):

  max   Σk (EVAk − costok)·xk − Σt (kd·Lt + rd·Dt)/365 + E[Rs] + λ·CVaR5 %(Rs)           valor menos riesgo
  s. a. st + Σk xk·cajak,t + Lt + Dt − g·H  ≥  Cmín + zα·σt          ∀t hasta el 30/06    liquidez (P(caja < mín) ≤ α)
        Lt + Dt ≤ Lmáx ≤ 3,1·EBITDA − deuda bancaria ;  Lt ≤ tope                          capacidad de deuda
        Z″(Lmáx, ΔPN esperado) ≥ Z″meta ;  Z″(Lmáx, ΔPNs) ≥ 4,35   ∀s                      solvencia (esperada y en cada escenario)
        Rs = P·r0s + Y·(rUSD − r0s − c) + H·(rcubs − r0s)                                   riesgo cambiario de la posición en pesos
        0 ≤ xk ≤ 1 ; 0 ≤ Y ≤ E ; 0 ≤ H ≤ P − E ; Dt ≥ 0 ; dividendos = 0 mientras el EVA sea negativo

  xk   palancas operativas (cobro y stock por unidad, Corteva en término, rebates, renovar el resto, tarjeta agro, tasa 0):
       caja acumulada por día, EVA hasta junio y costo, de la posición oficial (pentagono/posicion_oficial._palancas).
  Lt, Dt  línea en dólares (kd) y descubierto (rd) por día; parámetros de pentagono/parametros_caja.py.
  st   caja oficial (multiescala + renovación medida); σt error medido del pronóstico del saldo; zα = 1,28 con α = 10 %.
  P    posición neta en pesos del balance (tesoreria/posicion_cambiaria); E = pesos de caja que sobran sobre el pico de 15 días.
  Y    cuánto de E se pasa a dólares invertidos a 48 h; H cuánto del resto se cubre con dólar futuro A3 (garantía g = 8 %).
  r0s  resultado en USD de un peso fijo a 90 días en el escenario s (20.000 escenarios de devaluación de
       tesoreria/posicion_optima: ridge + logit de salto + errores walk-forward); rcubs = peso + futuro; c = punta + IDC.
  CVaR Rockafellar–Uryasev: CVaR = η − (1/(α·S))·Σ us, us ≥ η − Rs, us ≥ 0.
  Z″   altman.py, linealizado alrededor del balance del último cierre: deuda nueva Lmáx (activo y pasivo corriente suben) y
       cambio del patrimonio ΔPN = resultado de las decisiones; después se recalcula exacto con altman.z.

Lo que no hace (dicho para no sobrevender): no proyecta el balance completo a junio (el Z″ es el de hoy con las decisiones);
el riesgo cambiario es el de la posición de hoy a 90 días (se decide y se renueva cada día); los dividendos quedan en cero por
la regla «sólo con EVA positivo»; el techo de Donaldson se informa pero no restringe porque hoy da insolvente en sus escenarios
de recesión (ver valuacion/datos/valor_solvencia.json → donaldson).
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys
import time

import numpy as np

RAIZ = pathlib.Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
SALIDA = RAIZ / "pentagono" / "datos" / "optimo_integrado.json"

PARAM = {
    "lambda": 3.0,            # aversión al riesgo: la misma de la posición óptima (tesoreria/posicion_optima.LAMBDA)
    "alfa_cvar": 0.05,        # cola del CVaR
    "alfa_liquidez": 0.10,    # probabilidad aceptada de quedar debajo de la caja mínima en un día (z = 1,28)
    "z_piso": 4.35,           # Z″ nunca en zona crítica, en ningún escenario (altman.CRITICA)
    "z_meta": None,           # None = el piso (4,35) también para el esperado; la frontera muestra «no empeorar» y «zona segura»
    "deuda_ebitda": 3.1,      # FIX, mediana BBB(arg) 2025 (pentagono/limites_deuda.REF["ebitda"])
    "garantia_futuro": 0.08,  # tesoreria/posicion_optima.PARAM
    "escenarios": 4000,       # submuestra de los 20.000 para el programa lineal
    "horizonte_cambiario_dias": 90,
}


def _z_lineal(b: dict) -> tuple[float, float, float]:
    """Z″ del cierre y sus derivadas: +1 USD de deuda que queda en caja (activo, activo corriente y pasivo suben) y +1 USD de
    patrimonio (activo, activo corriente y PN suben). Todo el pasivo de DESAB es corriente (altman.ratios)."""
    import altman as AL
    A, AC, P, PN, E = b["activo"], b["activo_corriente"], b["pasivo"], b["pn"], b["ebit_12m"]

    def z(dA, dAC, dP, dPN):
        r = AL.ratios(A + dA, AC + dAC, P + dP, None, PN + dPN, E)
        return r["z"]
    z0, h = z(0, 0, 0, 0), 1e-3
    gP = (z(h, h, h, 0) - z0) / h
    gPN = (z(h, h, 0, h) - z0) / h
    return z0, gP / 1e6, gPN / 1e6           # por USD (el balance de altman está en M USD)


def _escenarios(dias: int, n: int, semilla: int = 11) -> dict:
    """Devaluación a 'dias' y resultado en USD de cada alternativa: mismo modelo y mismos errores que la posición óptima."""
    from tesoreria import posicion_optima as PO
    hoy = dt.date.today()
    M = PO.panel()
    T = PO.entrenar(M)
    x, _ = PO._hoy_features(M, hoy)
    bF, muF, sdF = T["ridge"]
    modelo3 = PO._pred(bF, muF, sdF, x.values)
    ult = M.dropna(subset=["uip3", "ppp3"]).iloc[-1]
    mk = PO._mercado(hoy, dias)
    uip3 = (1 + mk["tamar"] / 12) ** 3 / (1 + float(ult.fed) / 12) ** 3 - 1
    ppp3, mom3, w = float(ult.ppp3), float(M.dev3.dropna().iloc[-12:].mean()), T["pesos"]
    a3 = lambda d: (1 + d) ** (91 / dias) - 1 if d is not None else None  # noqa: E731
    fu = {"modelo": (modelo3, w["modelo"]), "paridad_tasas": (uip3, w["uip"]), "paridad_inflacion": (ppp3, w["ppp"]), "momento": (mom3, w["momento"])}
    if mk["dev_futuro"] is not None:
        fu["futuro_A3"] = (a3(mk["dev_futuro"]), w["uip"])
    if mk["dev_rem"] is not None:
        fu["REM"] = (a3(mk["dev_rem"]), w["uip"])
    mu3 = sum(v[0] * v[1] for v in fu.values()) / sum(v[1] for v in fu.values())
    wl, mul, sdl = T["logit"]
    p3 = PO._plogit(wl, mul, sdl, x.values)
    resid, pw = PO.pesos_escenarios(T["walk_forward"], p3, T["prob_salto_historica"])
    dev = PO.simular(mu3, resid, pw, dias, n=n, semilla=semilla)
    A = PO.alternativas(dev, mk, dias)
    fs = (mk["futuro_al_horizonte"] / mk["spot"]) if mk.get("futuro_al_horizonte") else 1 + float(dev.mean())
    r0 = A["pesos_en_cuenta"]
    r_cub = (1 - fs) / (1 + dev) - PO.PARAM["comision_futuro"]
    c_conv = PO.PARAM["spread_cambio_empresa"] + PO.PARAM["idc"] + PO.COSTO_ENTRADA["dolares_invertidos"]
    return {"dev": dev, "r0": r0, "r_usd": A["dolares_invertidos"], "r_cub": r_cub, "c_conv": c_conv, "mu3": mu3, "p_salto": float(p3), "mercado": mk}


def resolver(base: dict, esc: dict, prm: dict) -> dict:
    """Arma y resuelve el programa lineal. base: caja, palancas, balance y límites; esc: escenarios cambiarios."""
    from scipy.optimize import linprog
    from scipy.sparse import lil_matrix
    cand, s_of, sig, dias = base["cand"], base["s_of"], base["sig"], base["dias"]
    K, n, S = len(cand), len(dias), len(esc["r0"])
    P, E = base["P"], base["E"]
    Hmax = max(P - E, 0.0)
    kd, rd, tope, cmin = base["kd"], base["rd"], base["tope"], base["cmin"]
    lam, a = prm["lambda"], prm["alfa_cvar"]
    from scipy.stats import norm
    za = float(norm.ppf(1 - prm["alfa_liquidez"]))
    r0, au, bc = esc["r0"], esc["r_usd"] - esc["r0"] - esc["c_conv"], esc["r_cub"] - esc["r0"]
    z0, gP, gPN = base["z0"], base["gP"], base["gPN"]
    z_meta = prm["z_meta"] if prm["z_meta"] is not None else prm["z_piso"]
    lmax_cap = max(prm["deuda_ebitda"] * base["ebitda"] - base["deuda_bancaria"], 0.0)
    ck = np.array([p["eva_horizonte"] - p["costo"] for p in cand])
    # índices
    iX, iL, iD = 0, K, K + n
    iY, iH, iLm, iEta, iZs = K + 2 * n, K + 2 * n + 1, K + 2 * n + 2, K + 2 * n + 3, K + 2 * n + 4
    iU = K + 2 * n + 5
    N = iU + S
    PEN_Z = 5e7                                                   # USD por punto de Z″ que falte (holgura sólo si no hay salida)
    c = np.zeros(N)
    c[iX:iX + K] = -ck
    c[iL:iL + n] = kd / 365
    c[iD:iD + n] = rd / 365
    c[iY] = -au.mean()
    c[iH] = -bc.mean()
    c[iEta] = -lam
    c[iU:iU + S] = lam / (a * S)
    c[iZs] = PEN_Z
    c[iLm] = 1e-6                                                 # que Lmáx sea el pico real y no cualquier valor bajo el tope
    filas = n + n + S + 1 + S
    Aub = lil_matrix((filas, N)); b = np.zeros(filas); f = 0
    # liquidez: −Σ x cum − L − D + g·H ≤ s − cmin − zα σ
    for t in range(n):
        for k in range(K):
            if cand[k]["cum"][t]:
                Aub[f, iX + k] = -cand[k]["cum"][t]
        Aub[f, iL + t] = -1; Aub[f, iD + t] = -1; Aub[f, iH] = prm["garantia_futuro"]
        b[f] = s_of[t] - cmin - za * sig[t]; f += 1
    liq = (0, f)
    # pico de deuda: L + D − Lmáx ≤ 0
    for t in range(n):
        Aub[f, iL + t] = 1; Aub[f, iD + t] = 1; Aub[f, iLm] = -1; f += 1
    # CVaR: η − Y·au_s − H·bc_s − u_s ≤ P·r0_s
    cv = (f, f + S)
    for s in range(S):
        Aub[f, iEta] = 1; Aub[f, iY] = -au[s]; Aub[f, iH] = -bc[s]; Aub[f, iU + s] = -1; b[f] = P * r0[s]; f += 1
    # Z″ esperado: −gP·Lmáx − gPN·(Σ ck xk + Y·āu + H·b̄c) − zs ≤ z0 − zmeta + gPN·P·r̄0
    zf = f
    Aub[f, iLm] = -gP
    for k in range(K):
        Aub[f, iX + k] = -gPN * ck[k]
    Aub[f, iY] = -gPN * au.mean(); Aub[f, iH] = -gPN * bc.mean(); Aub[f, iZs] = -1
    b[f] = z0 - z_meta + gPN * P * r0.mean(); f += 1
    # Z″ en cada escenario ≥ piso
    zs = (f, f + S)
    for s in range(S):
        Aub[f, iLm] = -gP
        for k in range(K):
            Aub[f, iX + k] = -gPN * ck[k]
        Aub[f, iY] = -gPN * au[s]; Aub[f, iH] = -gPN * bc[s]; b[f] = z0 - prm["z_piso"] + gPN * P * r0[s]; f += 1
    bounds = [(0, 1)] * K + [(0, tope)] * n + [(0, None)] * n + [(0, E), (0, Hmax), (0, lmax_cap), (None, None), (0, None)] + [(0, None)] * S
    t0 = time.time()
    r = linprog(c, A_ub=Aub.tocsr(), b_ub=b, bounds=bounds, method="highs")
    if r.status != 0:
        return {"error": r.message, "estado": int(r.status)}
    v, du = r.x, r.ineqlin.marginals            # marginales: d(objetivo mínimo)/d(b) ≤ 0
    x, L, D = v[iX:iX + K], v[iL:iL + n], v[iD:iD + n]
    Y, H, Lm, eta, zsl = v[iY], v[iH], v[iLm], v[iEta], v[iZs]
    R = P * r0 + Y * au + H * bc
    k5 = max(int(S * a), 1)
    cvar = float(np.sort(R)[:k5].mean())
    eva_pal = float(ck @ x)
    fin = float(L.sum() * kd / 365 + D.sum() * rd / 365)
    caja = s_of + sum(x[k] * cand[k]["cum"] for k in range(K)) + L + D - prm["garantia_futuro"] * H
    p_bajo = float(np.mean([norm.cdf((cmin - caja[t]) / sig[t]) if sig[t] > 0 else float(caja[t] < cmin) for t in range(n)]))
    p_bajo_max = float(max(norm.cdf((cmin - caja[t]) / sig[t]) if sig[t] > 0 else float(caja[t] < cmin) for t in range(n)))
    dPN_e = eva_pal - fin + float(R.mean())
    z_e = z0 + gP * Lm + gPN * dPN_e
    z_s = z0 + gP * Lm + gPN * (eva_pal - fin + R)
    # Z″ exacto (sin linealizar) con el balance resultante
    import altman as AL
    bb = base["balance"]
    def zx(dP, dPN):
        return AL.ratios((bb["activo"] * 1e6 + dP + dPN) / 1e6, (bb["activo_corriente"] * 1e6 + dP + dPN) / 1e6, (bb["pasivo"] * 1e6 + dP) / 1e6, None,
                         (bb["pn"] * 1e6 + dPN) / 1e6, bb["ebit_12m"])["z"]
    sombra_liq = -du[liq[0]:liq[1]]            # EVA que se gana por USD menos de caja mínima, día por día
    i_pico = int(np.argmax(L + D))
    return {
        "segundos": round(time.time() - t0, 1),
        "objetivo_usd": float(-r.fun + PEN_Z * zsl),
        "valor": {"eva_palancas": eva_pal, "costo_financiero": fin, "cambiario_esperado": float(R.mean()), "cambiario_cvar5": cvar,
                  "neto_esperado": eva_pal - fin + float(R.mean()), "neto_ajustado_por_riesgo": eva_pal - fin + float(R.mean()) + lam * cvar},
        "decision": {
            "palancas": sorted([{"id": p["id"], "nombre": p["nombre"], "tipo": p.get("tipo"), "responsable": p.get("responsable"), "uso": round(float(x[k]), 4),
                                 "caja_a_junio": float(x[k] * p["cum"][-1]), "eva_horizonte": float(x[k] * p["eva_horizonte"]), "costo": float(x[k] * p["costo"]),
                                 "supuesto": bool(p.get("supuesto"))} for k, p in enumerate(cand)], key=lambda z: -z["caja_a_junio"]),
            "pesos_a_dolares": float(Y), "pesos_que_sobran": float(E), "cobertura_futuro": float(H), "a_cubrir_maximo": float(Hmax),
            "garantia": float(prm["garantia_futuro"] * H), "posicion_pesos": float(P),
            "linea": {"pico": float(L.max()), "dia_pico": dias[i_pico] if (L + D).max() > 1 else None, "dias_uso": int((L > 1).sum()), "costo": float(L.sum() * kd / 365)},
            "descubierto": {"pico": float(D.max()), "dias": int((D > 1).sum()), "costo": float(D.sum() * rd / 365)},
            "dividendos": 0.0},
        "liquidez": {"caja_minima": cmin, "z_alfa": za, "dias": dias, "exigido": [round(float(cmin + za * sig[t])) for t in range(n)], "alfa": prm["alfa_liquidez"], "saldo": [round(float(v_)) for v_ in caja],
                     "minimo": float(caja.min()), "fecha_minimo": dias[int(np.argmin(caja))], "prob_media_bajo_minima": p_bajo, "prob_max_un_dia": p_bajo_max},
        "solvencia": {"z_cierre": z0, "z_meta": z_meta, "z_piso": prm["z_piso"], "z_esperado": float(z_e), "z_peor_escenario": float(z_s.min()),
                      "z_esperado_exacto": float(zx(Lm, dPN_e)), "holgura_meta_faltante": float(zsl), "pico_deuda_nueva": float(Lm),
                      "deuda_a_bajar_para_la_meta": (float(zsl / abs(gP)) if zsl > 1e-9 and gP else 0.0),
                      "tope_por_ebitda": lmax_cap, "deuda_ebitda_pico": (base["deuda_bancaria"] + Lm) / base["ebitda"] if base["ebitda"] > 0 else None},
        "riesgo": {"lambda": lam, "alfa": a, "cvar5": cvar, "esperado": float(R.mean()), "p5": float(np.percentile(R, 5)), "eta": float(eta), "escenarios": S},
        "precios_sombra": {
            "liquidez_por_usd_de_caja_minima": float(sombra_liq.sum()),
            "liquidez_dias_activos": int((sombra_liq > 1e-9).sum()),
            "deuda_por_usd_de_tope": float(-r.upper.marginals[iLm]) if hasattr(r, "upper") else None,
            "linea_por_usd_de_tope": float(-np.sum(r.upper.marginals[iL:iL + n])) if hasattr(r, "upper") else None,
            "solvencia_por_punto_z_meta": (float(-du[zf]) if zsl < 1e-9 else None),
            "solvencia_falta_para_meta": float(zsl),
            "solvencia_escenarios_por_punto_z_piso": float(-du[zs[0]:zs[1]].sum()),
            "como_se_lee": "Cuánto subiría el objetivo (USD de EVA ajustado por riesgo hasta junio) si la restricción se aflojara en una unidad: "
                           "1 USD menos de caja mínima, 1 USD más de tope, 1 punto menos de Z″ exigido. Cero = la restricción no aprieta hoy."},
    }


def _base() -> dict:
    from pentagono import posicion_oficial as POF
    from pentagono import parametros_caja as PC
    from pentagono import limites_deuda as LD
    import altman as AL
    J, B = POF._base()
    ult = B["ult"]
    dias = [d for d in B["dias"] if d > ult]
    s_base = np.array([B["saldo"][d] for d in dias], float)
    fr, venc = POF._renovaciones(J, dias)
    s_of = s_base + np.cumsum([fr.get(d, 0.0) for d in dias])
    sig, _ = POF._banda(dias, ult)
    cand = POF._palancas(J, B, dias, venc, 1.0)
    cb = json.loads((RAIZ / "datos" / "posicion_optima" / "cambiaria.json").read_text(encoding="utf-8"))
    po = json.loads((RAIZ / "datos" / "posicion_optima" / "ultimo.json").read_text(encoding="utf-8"))
    P = float(cb["posicion_pesos_neta_usd"])
    E = float((po.get("cobertura_balance") or {}).get("caja_que_pasa_a_dolares_usd") or 0.0)
    Z = AL.mensual()
    mes = sorted(Z)[-1]
    bal = Z[mes]
    z0, gP, gPN = _z_lineal(bal)
    LH = LD.calcular()["hoy"]
    return {"dias": dias, "s_of": s_of, "sig": sig, "cand": cand, "ultimo_real": ult, "P": max(P, 0.0), "E": min(max(E, 0.0), max(P, 0.0)),
            "kd": PC.TASAS["linea"]["tasa"], "rd": PC.TASAS["descubierto"]["tasa"], "tope": PC.TOPE_LINEA["usd"], "cmin": PC.CAJA_MINIMA["usd"],
            "z0": z0, "gP": gP, "gPN": gPN, "balance": bal, "balance_mes": mes,
            "ebitda": float(LH["ebitda"]) * 1e6, "deuda_bancaria": float(LH["deuda_bancaria"]) * 1e6, "limites_mes": LH.get("ym"),
            "eva_12m": float(LH.get("eva") or 0) * 1e6, "fecha_cambiaria": cb.get("fecha")}


def construir(prm: dict | None = None, guardar: bool = True) -> dict:
    t0 = time.time()
    prm = {**PARAM, **(prm or {})}
    base = _base()
    esc = _escenarios(prm["horizonte_cambiario_dias"], prm["escenarios"])
    sol = resolver(base, esc, prm)
    # frontera: cómo cambia la decisión al mover el apetito de riesgo, la liquidez exigida y la solvencia exigida
    frontera = []
    for nombre, cambio in (("Sin aversión al riesgo (λ = 0)", {"lambda": 0.0}), ("Más aversión (λ = 6)", {"lambda": 6.0}),
                           ("Liquidez en el escenario central (α = 50 %)", {"alfa_liquidez": 0.5}), ("Liquidez más exigente (α = 5 %)", {"alfa_liquidez": 0.05}),
                           (f"No empeorar el Z″ del cierre (≥ {base['z0']:.2f})".replace(".", ","), {"z_meta": base["z0"]}),
                           ("Z″ en zona segura (≥ 5,85)", {"z_meta": 5.85})):
        s2 = resolver(base, esc, {**prm, **cambio})
        if "error" in s2:
            frontera.append({"caso": nombre, "error": s2["error"]}); continue
        frontera.append({"caso": nombre, "neto_ajustado": s2["valor"]["neto_ajustado_por_riesgo"], "neto_esperado": s2["valor"]["neto_esperado"],
                         "cvar5": s2["riesgo"]["cvar5"], "linea_pico": s2["decision"]["linea"]["pico"], "cobertura": s2["decision"]["cobertura_futuro"],
                         "pesos_a_dolares": s2["decision"]["pesos_a_dolares"], "z_esperado": s2["solvencia"]["z_esperado"],
                         "falta_z": s2["solvencia"]["holgura_meta_faltante"], "deuda_a_bajar": s2["solvencia"]["deuda_a_bajar_para_la_meta"],
                         "minimo_caja": s2["liquidez"]["minimo"]})
    out = {"generado": dt.datetime.now().isoformat(timespec="seconds"), "ultimo_real": base["ultimo_real"], "horizonte": base["dias"][-1],
           "parametros": prm, "formula": __doc__,
           "entradas": {"posicion_pesos": base["P"], "pesos_que_sobran": base["E"], "fecha_cambiaria": base["fecha_cambiaria"],
                        "balance_mes": base["balance_mes"], "z_cierre": base["z0"], "dz_por_millon_deuda": base["gP"] * 1e6, "dz_por_millon_pn": base["gPN"] * 1e6,
                        "ebitda_12m": base["ebitda"], "deuda_bancaria": base["deuda_bancaria"], "limites_mes": base["limites_mes"], "eva_12m": base["eva_12m"],
                        "devaluacion_3m": esc["mu3"], "kd": base["kd"], "rd": base["rd"], "tope_linea": base["tope"], "prob_salto": esc["p_salto"], "palancas": len(base["cand"]), "dias": len(base["dias"])},
           **sol, "frontera": frontera, "segundos_total": round(time.time() - t0, 1)}
    import nucleo as N
    out = N.limpio(out) if hasattr(N, "limpio") else out
    out["oficial"] = guardar
    if not guardar:                    # una prueba con otros parámetros no pisa la corrida oficial del día
        return out
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(out, ensure_ascii=False, default=float), encoding="utf-8")
    return out


def leer(rehacer: bool = False, prm: dict | None = None) -> dict:
    if prm:
        return construir(prm, guardar=False)
    if rehacer or not SALIDA.exists():
        return construir()
    return json.loads(SALIDA.read_text(encoding="utf-8"))


def rutas():
    from starlette.requests import Request
    from starlette.responses import JSONResponse
    from starlette.routing import Route
    from starlette.concurrency import run_in_threadpool

    async def api(r: Request):
        q = r.query_params
        prm = {}
        try:
            if q.get("lambda"):
                prm["lambda"] = max(0.0, min(20.0, float(q["lambda"])))
            if q.get("alfa"):
                prm["alfa_liquidez"] = max(0.01, min(0.5, float(q["alfa"])))
            if q.get("zmeta"):
                prm["z_meta"] = max(0.0, min(9.0, float(q["zmeta"])))
            o = await run_in_threadpool(leer, q.get("rehacer") == "1", prm or None)
            return JSONResponse(o)
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"error": f"{type(e).__name__}: {e}"}, status_code=500)
    return [Route("/api/pentagono/optimo-integrado", api)]


if __name__ == "__main__":
    o = construir()
    v, d, s, l = o["valor"], o["decision"], o["solvencia"], o["liquidez"]
    print("objetivo", round(o["objetivo_usd"]), "| EVA palancas", round(v["eva_palancas"]), "costo fin", round(v["costo_financiero"]),
          "cambiario E", round(v["cambiario_esperado"]), "CVaR", round(v["cambiario_cvar5"]))
    print("pesos→USD", round(d["pesos_a_dolares"]), "de", round(d["pesos_que_sobran"]), "| cobertura", round(d["cobertura_futuro"]), "de", round(d["a_cubrir_maximo"]),
          "| línea pico", round(d["linea"]["pico"]), d["linea"]["dia_pico"], "| descubierto", round(d["descubierto"]["pico"]))
    for p in d["palancas"]:
        print(f"   {p['uso']:.2f} {p['nombre'][:70]:70} caja {p['caja_a_junio']:>12,.0f} EVA {p['eva_horizonte']:>10,.0f}")
    print("liquidez: mínimo", round(l["minimo"]), l["fecha_minimo"], "P media", round(l["prob_media_bajo_minima"], 3), "P máx", round(l["prob_max_un_dia"], 3))
    print("solvencia:", {k: (round(x, 3) if isinstance(x, float) else x) for k, x in s.items()})
    print("sombra:", {k: (round(x, 3) if isinstance(x, float) else x) for k, x in o["precios_sombra"].items() if k != "como_se_lee"})
    for f in o["frontera"]:
        print("  ", {k: (round(x) if isinstance(x, float) and abs(x) > 10 else (round(x, 3) if isinstance(x, float) else x)) for k, x in f.items()})
    print("segundos", o["segundos_total"])
