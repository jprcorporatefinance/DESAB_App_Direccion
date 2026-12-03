"""Síntesis de la Dirección: siete indicadores para decidir creando valor (pedido de JPR del 02/12/2026).

Equilibrio entre rentabilidad, liquidez, solvencia y riesgo, cada indicador en 12 meses móviles: historia real, el mes elegido y
la proyección a 12 meses (línea de punto).

  1. EVA (rentabilidad)                     serie.json, EVA oficial coherente del 01/12/2026
  2. Margen NOPAT repetible (palanca margen) serie.json · contra el margen que hace falta para EVA repetible 0 (WACC × días ÷ 365)
  3. Días de capital empleado (palanca capital) K promedio 12 m ÷ venta diaria · contra los días que permite el margen
  4. FCFF = FCFE + FCFD (liquidez)          NOPAT − ΔK de cierre; FCFD = intereses netos − Δdeuda con costo; destino del FCFE
  5. Deuda con costo ÷ PN operativo          la D/PN que apalanca el Ke (wacc_detalle de serie.json)
  6. Merton agro (solvencia)                 trilema.merton_estructural con el método del trilema, alimentado con las cifras oficiales
  7. P(EVA < 0) a 12 meses (riesgo)          Φ(−spread ÷ σ) mes a mes; Monte Carlo oficial del mes presentable

Proyección: motor de proyección integrada (motor_proyeccion, fases 5 y 6) anclado al último mes presentable: los flujos se mueven con
la diferencia del motor (NOPAT, venta) y los saldos con su cociente (capital, préstamos, proveedores). Tasas, EMBI y σ quedan en el
último real.

Identidades que cierran al centavo (controles):
  K = PN + deuda con costo + activos no operativos (con signo)           (capital_empleado.py, usos = fuentes)
  FCFF = NOPAT − ΔK = FCFD + FCFE
  FCFE = dividendos + recompras − aportes + Δcaja excedente + Δotros no operativos + otros movimientos del patrimonio
  otros movimientos = (NOPAT − intereses netos) − ΔPN − dividendos: resultados fuera del NOPAT y remedición del PN en USD.
"""
from __future__ import annotations

import json
import math
import pathlib
import sys
from statistics import NormalDist

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(RAIZ))

ROIC_JSON = RAIZ / "rentabilidad" / "roic_descompuesto.json"
SERIE_JSON = AQUI / "datos" / "serie.json"
CAP_JSON = AQUI / "datos" / "capital_empleado.json"
DUENOS_JSON = AQUI / "datos" / "sintesis_duenos.json"
MOTOR = RAIZ / "motor_proyeccion" / "datos"
T = 0.35
DESDE = "2013-06"
HORIZ = 12
_N = NormalDist().cdf
_CACHE: dict = {}


def _j(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))


def _suma(ym: str, k: int) -> str:
    y, m = int(ym[:4]), int(ym[5:7]) - 1 + k
    return f"{y + m // 12}-{m % 12 + 1:02d}"


def _ej(ym: str) -> int:
    return int(ym[:4]) + (1 if int(ym[5:7]) >= 7 else 0)


# ------------------------------------------------------------------ movimientos con los dueños (mayor, cuentas 3.*)
def duenos() -> dict:
    """Dividendos y retiros por mes, en M USD, desde el mayor (cuentas 3.* sin AXI). Débito neto al patrimonio = retiro.
    Si la base no está disponible se usa la última lectura guardada."""
    try:
        from cierre import motor as MO
        M = MO.base()["M"]
        x = M[M.cta.str.startswith("3") & ~M.axi]
        g = x.groupby("ym").usd.sum()
        out = {ym: round(float(v) / 1e6, 6) for ym, v in g.items() if abs(v) > 1}
        det = {ym: [{"cuenta": r.cta, "usd": float(r.usd)} for r in x[x.ym == ym].itertuples() if abs(r.usd) > 1] for ym in out}
        DUENOS_JSON.write_text(json.dumps({"retiros": out, "detalle": det, "fuente": "mayor, cuentas 3.* sin ajuste por inflación"}, ensure_ascii=False, indent=1), encoding="utf-8")
        return out
    except Exception:
        if DUENOS_JSON.exists():
            return _j(DUENOS_JSON).get("retiros", {})
        return {"2023-07": 0.4}


def _amort() -> dict:
    try:
        from valuacion import base as vb
        return {int(k): float(v) for k, v in (vb.cargar().get("amort_usd") or {}).items()}
    except Exception:
        return {}


# ------------------------------------------------------------------ Merton con el método del trilema
def merton(K_b, nopat, eva, wacc, da, banco, prov_con, prov_sin, embi, rf, roic_rep) -> dict:
    """Mismas fórmulas que trilema._calcular_tres_flujos_anuales (lente agro-integral), con el EVA y el WACC oficiales."""
    from pentagono import trilema as TR
    ebitda = nopat / (1 - T) + da
    mva = eva / max(0.05, wacc)
    v_op = max(K_b * 0.72, K_b + mva)
    v_mult = max(K_b * 0.72, ebitda * TR.EV_EBITDA_COMP)
    no_op = 6.5
    V = 0.55 * v_op + 0.45 * v_mult + no_op
    s_pais = TR.LAMBDA_EMBI * max(0.02, embi * 0.45)
    sigma = math.sqrt(TR.SIGMA_IND_BASE ** 2 + s_pais ** 2)
    mu = max(0.025, rf + 0.5 * (roic_rep - rf))
    F = max(1.0, banco + 0.80 * prov_con + 0.35 * prov_sin)
    m = TR.merton_estructural(V, F, sigma, rf, mu, 1.0)
    m.update(piso=K_b + mva < K_b * 0.72, v_op=round(v_op, 3), v_mult=round(v_mult, 3), mva=round(mva, 3), ebitda=round(ebitda, 3), no_op=no_op, mu=round(mu, 4),
             sigma_ind=TR.SIGMA_IND_BASE, sigma_pais=round(s_pais, 4), f_banco=round(banco, 3), f_prov_con=round(0.8 * prov_con, 3),
             f_prov_sin=round(0.35 * prov_sin, 3), ln_vf=round(math.log(V / F), 4))
    return m


def _sens(base: dict) -> list[dict]:
    """Trazabilidad: cuánto mueve la distancia al default cada palanca (diferencias finitas sobre la misma función)."""
    dd0 = merton(**base)["dd"]
    pruebas = [("EVA +1 M USD por año", "eva", 1.0), ("Deuda con costo −1 M USD (bancos)", "banco", -1.0),
               ("Proveedores con costo −1 M USD", "prov_con", -1.0), ("ROIC repetible +1 pp", "roic_rep", 0.01),
               ("Riesgo país +100 pb", "embi", 0.01), ("WACC +1 pp", "wacc", 0.01)]
    out = []
    for n, k, d in pruebas:
        b = dict(base); b[k] = b[k] + d
        if k == "eva":
            b["nopat"] = base["nopat"] + d
        m = merton(**b)
        out.append({"palanca": n, "d_dd": round(m["dd"] - dd0, 4), "pd": m["pd"]})
    return out


# ------------------------------------------------------------------ cálculo
def calcular() -> dict:
    mt = max(p.stat().st_mtime for p in (ROIC_JSON, SERIE_JSON, CAP_JSON, AQUI / "datos" / "sintesis_comparables.json") if p.exists())
    if _CACHE.get("mt") == mt:
        return _CACHE["d"]
    S = _j(SERIE_JSON)
    R = {int(f["ej"]): f for f in _j(ROIC_JSON)}
    CAP = _j(CAP_JSON)
    cap = {x["ym"]: x for x in CAP["meses"]}
    usos = CAP["usos"]
    W = S["wacc_detalle"]
    SM = {x["ym"]: x for x in S["meses"]}
    P = S["ultimo_presentable"]
    DU = duenos()
    AM = _amort()

    def tasas(ym):
        w = W.get(ym)
        r = R.get(_ej(ym), {})
        if w:
            return {"kd": w["kd"], "i_prov": w["i_prov"], "embi": w["embi"], "rf": w["rf"], "de": w.get("de_raw", w.get("de")), "pn_op": w.get("pn_op")}
        return {"kd": r.get("kd"), "i_prov": r.get("i_prov"), "embi": r.get("embi"), "rf": r.get("rf"), "de": r.get("de"), "pn_op": r.get("pn_op")}

    def g(d, k):
        return float(d.get(k) or 0.0)

    filas = []
    ym = DESDE
    while ym <= P:
        s, c, c12 = SM.get(ym), cap.get(ym), cap.get(_suma(ym, -12))
        if not (s and c and c12 and s.get("ventas")):
            ym = _suma(ym, 1); continue
        tz = tasas(ym)
        ci, c0, pr = c["cierre"], c12["cierre"], c["prom12"]
        ventas, nopat, nopat_rep = s["ventas"], s["nopat"], s["nopat_rep"]
        Kp, Kb, wacc = s["K_p"], s["K_bruto"], s["wacc"]
        I_b = (tz["kd"] or 0) * g(pr, "Deudas financieras con costo") * (1 - T)
        I_p = (tz["i_prov"] or 0) * g(pr, "Proveedores con costo") * (1 - T)
        I = I_b + I_p
        D, D0 = g(ci, "Deudas financieras con costo") + g(ci, "Proveedores con costo"), g(c0, "Deudas financieras con costo") + g(c0, "Proveedores con costo")
        Kc, K0 = g(ci, "K usos"), g(c0, "K usos")
        E, E0 = -g(ci, "Excedente de caja"), -g(c0, "Excedente de caja")
        N, N0 = -g(ci, "Activos no operativos") - E, -g(c0, "Activos no operativos") - E0
        PN, PN0 = g(ci, "Patrimonio neto"), g(c0, "Patrimonio neto")
        div = sum(DU.get(_suma(ym, -k), 0.0) for k in range(12))
        fcff = nopat - (Kc - K0)
        dDb = g(ci, "Deudas financieras con costo") - g(c0, "Deudas financieras con costo")
        dDp = g(ci, "Proveedores con costo") - g(c0, "Proveedores con costo")
        fcfd = I - (D - D0)
        fcfe = fcff - fcfd
        otros = (nopat - I) - (PN - PN0) - div
        dK_usos = {u: round(g(ci, u) - g(c0, u), 6) for u in usos}
        da = AM.get(_ej(ym), 0.55)
        prov_sin = -g(pr, "Proveedores sin costo")
        mb = dict(K_b=Kb, nopat=nopat, eva=s["eva"], wacc=wacc, da=da, banco=g(pr, "Deudas financieras"), prov_con=g(pr, "Proveedores con costo"),
                  prov_sin=prov_sin, embi=tz["embi"] or 0.06, rf=tz["rf"] or 0.04, roic_rep=s["roic_rep"] or 0.0)
        mm = merton(**mb)
        filas.append({
            "ym": ym, "ej": _ej(ym), "tipo": "real", "estado": "presentable",
            "ventas": ventas, "nopat": nopat, "nopat_rep": nopat_rep, "K": Kp, "K_bruto": Kb, "wacc": wacc,
            "eva": s["eva"], "eva_rep": s["eva_rep"], "roic": s["roic"], "roic_rep": s["roic_rep"],
            "margen_rep": nopat_rep / ventas, "margen": nopat / ventas, "margen_eq": wacc * Kp / ventas,
            "dias": Kp / ventas * 365, "dias_eq": (nopat_rep / wacc) / ventas * 365 if wacc else None,
            "fcff": fcff, "fcfd": fcfd, "fcfe": fcfe, "dK": Kc - K0, "dK_usos": dK_usos, "K_cierre": Kc,
            "interes_neto": I, "interes_bancos": I_b, "interes_prov": I_p, "d_deuda": D - D0, "d_bancos": dDb, "d_prov_con": dDp,
            "dividendos": div, "recompras": 0.0, "aportes": 0.0, "d_excedente": E - E0, "d_no_op": N - N0, "otros_pn": otros,
            "d_pn": PN - PN0, "pn": PN, "deuda_cc": D, "caja_excedente": E,
            "control_fcff": fcff - (fcfd + fcfe), "control_fcfe": fcfe - (div + (E - E0) + (N - N0) + otros),
            "control_K": Kc - (PN + D + g(ci, "Activos no operativos")), "control_usos": (Kc - K0) - sum(dK_usos.values()),
            "de": tz["de"], "pn_op": tz["pn_op"], "deuda_cc_p": g(pr, "Deudas financieras con costo") + g(pr, "Proveedores con costo"),
            "banco_bruto_p": g(pr, "Deudas financieras"), "banco_cc_p": g(pr, "Deudas financieras con costo"), "prov_con_p": g(pr, "Proveedores con costo"), "pn_p": g(pr, "Patrimonio neto"), "tasa0_p": -g(pr, "Préstamos a tasa 0"),
            "eva_lo": s["eva"] - 0.01 * Kp, "eva_hi": s["eva"] + 0.01 * Kp,
            "venta_yoy": (ventas / SM[_suma(ym, -12)]["ventas"] - 1) if SM.get(_suma(ym, -12)) and SM[_suma(ym, -12)].get("ventas") else None,
            "dd": mm["dd"], "pd": mm["pd"], "rating": mm["rating"], "V": mm["V"], "F": mm["F"],
            "p_eva_neg": s.get("p_eva_neg"), "sigma_tot": s.get("sigma_tot"), "spread": s.get("spread"),
            "_mb": mb,
        })
        ym = _suma(ym, 1)
    # ------------------------------------------------------------- proyección (motor anclado al último presentable)
    mc0 = (S.get("p_eva_neg_oficial") or {}).get("valor")
    for f in filas:
        f["p_eva_neg_phi"] = f["p_eva_neg"]
        if f["ym"] == P and mc0 is not None:
            f["p_eva_neg"] = mc0          # cifra oficial del mes presentable: Monte Carlo (Φ queda como referencia histórica)
            f["p_eva_metodo"] = "Monte Carlo oficial"
    proy, nota_proy = _proyectar(filas, P)
    ultimo = next(f for f in filas if f["ym"] == P)
    ctrl = {k: max(abs(f[k]) for f in filas) for k in ("control_fcff", "control_fcfe", "control_K", "control_usos")}
    # control contra el trilema (mismo método, EVA/WACC brutos)
    try:
        from pentagono import trilema as TR
        tri = {f["ej"]: f["merton_agro"] for f in TR.calcular()["flujos_anuales"]}
    except Exception:
        tri = {}
    jun = [f for f in filas if f["ym"][5:] == "06"]
    ctrl_tri = [{"ej": f["ej"], "dd_sintesis": f["dd"], "dd_trilema": tri.get(f["ej"], {}).get("dd"), "pd_sintesis": f["pd"], "pd_trilema": tri.get(f["ej"], {}).get("pd")} for f in jun if f["ej"] in tri]
    mc = S.get("p_eva_neg_oficial") or {}
    # flujograma de Merton del mes presentable y su trazabilidad
    mp = merton(**ultimo["_mb"])
    flujo = {"insumos": ultimo["_mb"], "merton": mp, "sens": _sens(ultimo["_mb"])}
    mesesF = {}
    for f in filas + proy:
        mesesF[f["ym"]] = {k: v for k, v in f.items() if not k.startswith("_")}
        if "_mb" in f:
            mesesF[f["ym"]]["merton"] = merton(**f["_mb"])
    d = {
        "presentable": P, "ultimo_dato": S.get("ultimo"), "horizonte": proy[-1]["ym"] if proy else None,
        "meses": [{k: v for k, v in f.items() if not k.startswith("_") and k != "dK_usos"} for f in filas + proy],
        "detalle": {ym: {"dK_usos": v.get("dK_usos"), "merton": v.get("merton")} for ym, v in mesesF.items()},
        "usos": usos, "flujograma": flujo, "montecarlo": {"p_eva_neg": mc.get("valor"), "mes": mc.get("mes"), "metodo": mc.get("metodo"),
                                                          "p5": S["montecarlo"].get("p5"), "p50": S["montecarlo"].get("p50"), "p95": S["montecarlo"].get("p95")},
        "duenos": DU, "controles": {**{k: round(v, 9) for k, v in ctrl.items()}, "merton_vs_trilema": ctrl_tri},
        "nota_proyeccion": nota_proy,
        "macro": _macro(SM, W),
        "comparables": _comparables(R),
        "parametros": {"t": T, "umbral_de": 3.0, "umbral_pd": 0.045, "umbral_p": 0.5},
    }
    _CACHE.update(mt=mt, d=d)
    return d


def _macro(SM: dict, W: dict) -> dict:
    """Contexto de la economía, mes a mes: actividad (EMAE y EMAE agro, var. interanual del promedio de 12 meses), riesgo país (EMBI,
    promedio del mes), dólar real (ITCRM) y lo que espera el mercado (REM). Fuente: módulo mercado (BCRA, INDEC, argentinadatos)."""
    out = {"fuente": "INDEC (EMAE), BCRA (ITCRM, REM), argentinadatos.com (riesgo país, desde 2019)", "series": {}}
    try:
        from mercado import fuentes as MF
        import pandas as pd

        def mens(sid):
            x = MF.serie(sid)
            if not x:
                return pd.Series(dtype=float)
            sr = pd.Series({f: v for f, v in x}, dtype=float)
            sr.index = pd.to_datetime(sr.index)
            return sr.groupby(sr.index.strftime("%Y-%m")).mean()

        for sid, n in (("indec_emae", "emae"), ("indec_emae_agro", "emae_agro")):
            m = mens(sid)
            r12 = m.rolling(12, min_periods=12).mean()
            yoy = (r12 / r12.shift(12) - 1).dropna()
            out["series"][n] = {k: round(float(v), 5) for k, v in yoy.items() if k >= "2013-01"}
        rp = mens("riesgo_pais")
        out["series"]["embi"] = {k: round(float(v), 0) for k, v in sorted(rp.items())}      # una sola fuente (argentinadatos), desde 2019
        out["series"]["itcrm"] = {k: round(float(v), 2) for k, v in mens("bcra_itcrm").items()}
        rem = mens("rem_tc_12m"); tc = mens("bcra_tc_mayorista")
        if len(rem) and len(tc):
            u = rem.index[-1]
            out["rem"] = {"mes": u, "tc_esperado_12m": round(float(rem.iloc[-1]), 1), "tc_hoy": round(float(tc.get(u, tc.iloc[-1])), 1)}
        inf = mens("bcra_rem_inflacion_12m")
        if len(inf):
            out.setdefault("rem", {})["inflacion_12m"] = round(float(inf.iloc[-1]), 4) if inf.iloc[-1] < 5 else round(float(inf.iloc[-1]) / 100, 4)
    except Exception as e:
        out["error"] = str(e)
    return out


def _comparables(R: dict) -> dict:
    """Sector (Damodaran, ene-2026, en costo_capital.json → vara) y comparables cotizantes (sintesis_comparables.json)."""
    out = {}
    try:
        cc = _j(AQUI / "datos" / "costo_capital.json")
        out["sector"] = cc["vara"]["filas"]
    except Exception as e:
        out["sector_error"] = str(e)
    p = AQUI / "datos" / "sintesis_comparables.json"
    if p.exists():
        out.update(_j(p))
    return out


def _proyectar(filas: list[dict], P: str):
    import pandas as pd
    try:
        r = pd.read_parquet(MOTOR / "fase6" / "indicadores_real.parquet")
        p = pd.read_parquet(MOTOR / "fase6" / "indicadores_proyectado.parquet")
        x = pd.concat([r, p[p.tipo == "proyectado"]])
        x = x[~x.index.duplicated(keep="last")]
    except Exception as ex:
        return [], f"Sin proyección: {ex}"
    if P not in x.index:
        return [], "El motor no tiene el mes presentable."
    u = next(f for f in filas if f["ym"] == P)
    porm = {f["ym"]: f for f in filas}
    a = x.loc[P]
    mb0 = u["_mb"]
    out = []
    for k in range(1, HORIZ + 1):
        ym = _suma(P, k)
        if ym not in x.index:
            break
        b = x.loc[ym]
        rK = float(b.K / a.K)
        dn = float(b.nopat - a.nopat) / 1e6
        ventas = u["ventas"] + float(b.ventas - a.ventas) / 1e6
        nopat, nopat_rep = u["nopat"] + dn, u["nopat_rep"] + dn
        K, Kc = u["K"] * rK, u["K_cierre"] * rK
        wacc = u["wacc"]
        eva, eva_rep = nopat - wacc * K, nopat_rep - wacc * K
        D = u["deuda_cc"] * rK          # supuesto neutro: la deuda con costo acompaña al capital (el motor no da Δdeuda y Δcaja coherentes)
        I = u["interes_neto"] * rK
        a12 = porm.get(_suma(ym, -12))
        K0, D0 = (a12["K_cierre"], a12["deuda_cc"]) if a12 else (u["K_cierre"], u["deuda_cc"])
        fcff = nopat - (Kc - K0)
        fcfd = fcfe = None            # sin proyección: hace falta Δdeuda y Δcaja coherentes del motor
        pn_op = (u["pn_op"] or 0) + k / 12 * (nopat - I)
        de = (u["de"] or 0) * rK * ((u["pn_op"] or 1) / pn_op) if pn_op > 0 else None
        mb = dict(mb0, K_b=mb0["K_b"] * rK, nopat=nopat, eva=eva, banco=mb0["banco"] * rK, prov_con=mb0["prov_con"] * rK, prov_sin=mb0["prov_sin"] * rK,
                  roic_rep=nopat_rep / K if K else mb0["roic_rep"])
        mm = merton(**mb)
        spread = eva / K if K else None
        sg = u["sigma_tot"]
        out.append({"ym": ym, "ej": _ej(ym), "tipo": "proyectado", "estado": "proyección",
                    "ventas": ventas, "nopat": nopat, "nopat_rep": nopat_rep, "K": K, "K_bruto": mb["K_b"], "wacc": wacc,
                    "eva": eva, "eva_rep": eva_rep, "roic": nopat / K, "roic_rep": nopat_rep / K,
                    "margen_rep": nopat_rep / ventas, "margen": nopat / ventas, "margen_eq": wacc * K / ventas,
                    "dias": K / ventas * 365, "dias_eq": nopat_rep / wacc / ventas * 365,
                    "fcff": fcff, "fcfd": fcfd, "fcfe": fcfe, "dK": Kc - K0, "K_cierre": Kc, "interes_neto": I, "d_deuda": D - D0,
                    "dividendos": 0.0, "recompras": 0.0, "aportes": 0.0, "d_excedente": None, "d_no_op": 0.0, "otros_pn": 0.0,
                    "deuda_cc": D, "deuda_cc_p": u["deuda_cc_p"] * rK, "de": de, "eva_lo": eva - 0.01 * K, "eva_hi": eva + 0.01 * K, "venta_yoy": None, "p_eva_neg_phi": None, "pn_op": pn_op, "dd": mm["dd"], "pd": mm["pd"], "rating": mm["rating"], "V": mm["V"], "F": mm["F"],
                    "p_eva_neg": _N(-spread / sg) if (spread is not None and sg) else None, "p_eva_neg_phi_proy": True, "sigma_tot": sg, "spread": spread, "_mb": mb})
    nota = (f"Proyección a 12 meses desde {P}: motor de proyección integrada (fases 5 y 6, sin decisiones nuevas ni devaluación) anclado a la cifra "
            f"oficial de {P}. NOPAT y venta se mueven con la diferencia del motor; el capital con su cociente y la deuda con costo acompaña al capital (supuesto neutro); WACC, EMBI y σ quedan en el último real. "
            "Se proyecta el FCFF; el FCFD y el FCFE no, porque el motor todavía no da la deuda y la caja coherentes entre sí.")
    return out, nota


if __name__ == "__main__":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    d = calcular()
    print("presentable", d["presentable"], "horizonte", d["horizonte"])
    print("controles", {k: v for k, v in d["controles"].items() if k != "merton_vs_trilema"})
    for c in d["controles"]["merton_vs_trilema"]:
        print(c)
    for f in d["meses"]:
        if f["ym"][5:] == "06" or f["ym"] in (d["presentable"], d["horizonte"]):
            print(f["ym"], f["tipo"][:4], "EVA %.2f rep %.2f mg %.2f%% eq %.2f%% dias %.0f eq %.0f FCFF %.2f FCFD %.2f FCFE %.2f div %.2f dE %s D/PN %s DD %.2f PD %.3f %s P %s" % (
                f["eva"], f["eva_rep"], f["margen_rep"] * 100, f["margen_eq"] * 100, f["dias"], f["dias_eq"] or 0, f["fcff"], f["fcfd"] or 0, f["fcfe"] or 0,
                f["dividendos"], None if f["d_excedente"] is None else round(f["d_excedente"], 2), None if f["de"] is None else round(f["de"], 2), f["dd"], f["pd"], f["rating"],
                None if f["p_eva_neg"] is None else round(f["p_eva_neg"], 3)))
