"""Fase 9 · pruebas automáticas del motor de proyección integrada.

Seis familias de pruebas, todas sobre el motor tal como lo usa la app (servicio.py y escenarios.py), con la base y con un escenario:

1. Identidad contable: activo − pasivo − patrimonio = 0 en cada período proyectado (y residuo acotado en lo real).
2. Caja contra bancos: el disponible del flujo coincide con la suma de los saldos por banco al cierre de cada mes.
3. Sumas jerárquicas: total = Σ rubros = Σ plazas = Σ plaza × rubro, en el pronóstico y en la grilla editable.
4. Coherencia temporal: meses contiguos, la variación del disponible es el flujo del mes y los saldos encadenan (cierre t = apertura t+1).
5. Propagación: un cambio en ventas mueve exactamente lo que dice el trazado (ventas, resultado y EVA contra los estados).
6. Backtest: las métricas del modelo adoptado quedan dentro de los umbrales de la Fase 4.

Uso:  motor_proyeccion\\.venv\\Scripts\\python.exe -X utf8 -m motor_proyeccion.pruebas_fase9
Sale con código 1 si alguna prueba falla; deja el detalle en datos/pruebas_fase9.json.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time

import numpy as np
import pandas as pd

from . import config as C
from . import escenarios as ES
from . import servicio as SV

TOL_USD = 1.0                    # identidades del motor proyectado: al dólar
TOL_REAL_USD = 50_000.0          # real: asientos que Clarion parte entre dos meses (Fase 3); el acumulado vuelve a cero
TOL_BANCOS_USD = 5_000.0         # disponible del flujo (fin de mes) contra saldo por banco (último día hábil)
UMBRALES = {"mase_abajo_max": 1.0, "cobertura_min": 0.70, "cobertura_max": 0.90, "error_total_12m_max": 0.05}
ESCENARIO = [{"tipo": "venta", "nodo": "Rubro: Fitosanitarios", "periodo": "2027-03", "modo": "valor", "valor": 9.5e6, "reparto": "proyectado"},
             {"tipo": "impulsor", "impulsor": "dias_cobro", "periodo": "EJ27", "valor": -10}]


def _r(ok: bool, **k) -> dict:
    return {"ok": bool(ok), **k}


# ------------------------------------------------------------------ 1 · identidad contable
def identidad() -> dict:
    out = {}
    for nom, cam in (("base", []), ("escenario", ESCENARIO)):
        E = SV.estados({"cambios": cam, "agr": "mes"})
        ctrl = next(f for f in E["esp"] if f.get("control"))
        tipos = [c["tipo"] for c in E["columnas"]]
        pro = [abs(v or 0) for v, t in zip(ctrl["v"], tipos) if t != "real"]
        rea = [abs(v or 0) for v, t in zip(ctrl["v"], tipos) if t == "real"]
        out[nom] = {"proyectado_max_usd": max(pro, default=0.0), "real_max_usd": max(rea, default=0.0), "meses": len(tipos)}
    ok = all(x["proyectado_max_usd"] < TOL_USD and x["real_max_usd"] < TOL_REAL_USD for x in out.values())
    return _r(ok, **out, regla=f"proyectado < {TOL_USD} USD; real < {TOL_REAL_USD:,.0f} USD (asientos partidos entre meses)")


# ------------------------------------------------------------------ 2 · caja contra bancos
def caja_bancos() -> dict:
    K = SV.caja({"agr": "mes"})
    cols = [c["p"] for c in K["columnas"]]
    disp = next(f for f in K["filas"] if f["id"] == "DISP")["v"]
    bc = {c["p"]: i for i, c in enumerate(K["bancos"]["columnas"])}
    bd = next(f for f in K["bancos"]["filas"] if f["id"] == "B:DISP")["v"]
    tipos = [c["tipo"] for c in K["columnas"]]
    difs = []
    for i, p in enumerate(cols):
        fin = pd.Period(p, "M").end_time
        # misma fecha: el flujo es a fin de mes calendario y la grilla de bancos, al último día hábil. En lo real se comparan sólo los
        # meses que terminan en día hábil; lo proyectado no mueve fondos en fin de semana, así que se compara siempre.
        if p in bc and disp[i] is not None and bd[bc[p]] is not None and (tipos[i] != "real" or fin.weekday() < 5):
            difs.append({"mes": p, "tipo": tipos[i], "flujo": disp[i], "bancos": bd[bc[p]], "dif": disp[i] - bd[bc[p]]})
    mx = max((abs(d["dif"]) for d in difs), default=None)
    peor = max(difs, key=lambda d: abs(d["dif"])) if difs else None
    return _r(mx is not None and mx < TOL_BANCOS_USD, meses_comparados=len(difs), max_dif_usd=mx, peor=peor,
              regla=f"|disponible del flujo − Σ saldos por banco| < {TOL_BANCOS_USD:,.0f} USD a la misma fecha (real: meses que terminan en día hábil; proyectado: todos)")


# ------------------------------------------------------------------ 3 · sumas jerárquicas
def jerarquia() -> dict:
    P = pd.read_parquet(C.DATOS / "fase4" / "pronostico.parquet")
    res = {"pronostico": {}}
    q = "media"          # MinT reconcilia la media; los cuantiles (p10, p50, p90) no son aditivos y no se suman
    nodo = "nodo" if "nodo" in P.columns else P.columns[0]
    mes = "mes" if "mes" in P.columns else ("ds" if "ds" in P.columns else P.columns[1])
    W = P.pivot_table(index=mes, columns=nodo, values=q, aggfunc="sum")
    hojas = [c for c in W.columns if " | " in str(c)]
    rubros = sorted({h.split(" | ")[1] for h in hojas})
    plazas = sorted({h.split(" | ")[0] for h in hojas})
    tot = W["Total"] if "Total" in W.columns else None
    d_hojas = (W[hojas].sum(1) - tot).abs().max() if tot is not None else np.nan
    rcol = [c for c in W.columns if str(c).startswith("Rubro: ")] or [c for c in W.columns if c in rubros]
    pcol = [c for c in W.columns if str(c).startswith("Plaza: ")] or [c for c in W.columns if c in plazas]
    d_rub = (W[rcol].sum(1) - tot).abs().max() if rcol and tot is not None else np.nan
    d_pla = (W[pcol].sum(1) - tot).abs().max() if pcol and tot is not None else np.nan
    res["pronostico"] = {"columna": q, "nodos": int(W.shape[1]), "hojas": len(hojas), "max_dif_hojas_usd": float(d_hojas),
                         "max_dif_rubros_usd": float(d_rub), "max_dif_plazas_usd": float(d_pla)}
    # grilla editable (lo que ve la pantalla), base y escenario
    for nom, cam in (("grilla_base", []), ("grilla_escenario", ESCENARIO[:1])):
        G = SV.venta({"cambios": cam, "dim": "rubro", "agr": "mes"})
        filas = {f["id"]: f for f in G["filas"]}
        T = next(f for f in G["filas"] if f.get("nivel") == 0 or f["id"] == "Total")
        hijos = [f for f in G["filas"] if f.get("padre") == T["id"]]
        mx_r = max(abs((T["v"][i] or 0) - sum((h["v"][i] or 0) for h in hijos)) for i in range(len(T["v"])))
        mx_h = 0.0
        for h in hijos:
            nietos = [f for f in G["filas"] if f.get("padre") == h["id"]]
            if nietos:
                mx_h = max(mx_h, max(abs((h["v"][i] or 0) - sum((n["v"][i] or 0) for n in nietos)) for i in range(len(h["v"]))))
        res[nom] = {"max_dif_total_rubros_usd": mx_r, "max_dif_rubro_celdas_usd": mx_h, "filas": len(filas)}
    vals = [res["pronostico"]["max_dif_hojas_usd"], res["pronostico"]["max_dif_rubros_usd"], res["pronostico"]["max_dif_plazas_usd"],
            res["grilla_base"]["max_dif_total_rubros_usd"], res["grilla_base"]["max_dif_rubro_celdas_usd"],
            res["grilla_escenario"]["max_dif_total_rubros_usd"], res["grilla_escenario"]["max_dif_rubro_celdas_usd"]]
    ok = all((v < TOL_USD) for v in vals if not (isinstance(v, float) and np.isnan(v)))
    return _r(ok, **res, regla=f"cada padre = Σ hijos, < {TOL_USD} USD (MinT reconcilia el pronóstico; la grilla suma las hojas)")


# ------------------------------------------------------------------ 4 · coherencia temporal
def temporal() -> dict:
    ctx = ES.contexto()
    meses = list(ctx["hojas"].columns)
    esperado = [str(pd.Period(meses[0], "M") + i) for i in range(len(meses))]
    contiguos = meses == esperado and str(pd.Period(ctx["hasta"], "M") + 1) == meses[0]
    K = SV.caja({"agr": "mes"})
    var = next(f for f in K["filas"] if f["id"] == "VAR")["v"]
    disp = next(f for f in K["filas"] if f["id"] == "DISP")["v"]
    tipos = [c["tipo"] for c in K["columnas"]]
    difs = [abs((disp[i] - disp[i - 1]) - var[i]) for i in range(1, len(disp)) if tipos[i] != "real" and None not in (disp[i], disp[i - 1], var[i])]
    B = ES.base(ctx)
    pu = B["PU"]
    ctrl_pu = float(pu["Control (debe dar 0)"].loc[meses].abs().max()) if "Control (debe dar 0)" in pu.columns else 0.0
    mx = max(difs, default=0.0)
    return _r(contiguos and mx < TOL_USD and ctrl_pu < TOL_USD, meses_contiguos=contiguos, primero=meses[0], ultimo=meses[-1],
              max_dif_variacion_vs_flujo_usd=mx, puente_control_max_usd=ctrl_pu,
              regla="meses sin huecos desde el mes siguiente al último real; Δ disponible = flujo del mes; control del puente = 0")


# ------------------------------------------------------------------ 5 · propagación
def propagacion() -> dict:
    ctx = ES.contexto()
    B = ES.base(ctx)
    delta = 1_000_000.0
    cam = [{"tipo": "venta", "nodo": "Total", "periodo": "2027-03", "modo": "delta", "valor": delta, "reparto": "proyectado"}]
    S = ES.simular(cam, ctx)
    tr = ES.trazado(S, B)
    vn = "Ventas netas de bienes y servicios"
    d_er_mes = float(S["X"]["er"][vn].loc["2027-03"] - B["X"]["er"][vn].loc["2027-03"])
    d_hojas = float(S["hojas"]["2027-03"].sum() - B["hojas"]["2027-03"].sum())
    d_otros = float((S["hojas"].drop(columns="2027-03").values - B["hojas"].drop(columns="2027-03").values).__abs__().max())
    d = tr["diferencia"]
    dv = S["venta"].loc["2027-03"] - B["venta"].loc["2027-03"]
    rp = ctx["reparto"]
    esperado_er = float(dv["insumos"] * rp["insumos"].get(vn, 0) + dv["granos"] * rp["granos"].get(vn, 0))
    I1, I0 = S["I"].loc[ES.EJ_FOCO], B["I"].loc[ES.EJ_FOCO]
    k = d["ventas_ej"] / d_hojas if d_hojas else None        # cociente venta de la plataforma ÷ venta de operaciones (último ejercicio cerrado)
    chk = {"ventas_hojas": d_hojas, "ventas_er_mes": d_er_mes, "ventas_er_esperado_por_reparto": esperado_er, "ventas_trazado_ej": d["ventas_ej"],
           "k_ventas": k, "otros_meses_max": d_otros,
           "eva_trazado": d["eva"], "eva_estados": float(I1.eva - I0.eva), "rn_trazado": d["rn_ej"], "rn_estados": float(I1.rn - I0.rn),
           "texto": tr["texto"]}
    ok = (abs(d_hojas - delta) < TOL_USD and abs(d_er_mes - esperado_er) < TOL_USD and k is not None and 0.9 < k < 1.1 and d_otros < TOL_USD
          and abs(d["eva"] - chk["eva_estados"]) < TOL_USD and abs(d["rn_ej"] - chk["rn_estados"]) < TOL_USD)
    # el escenario de la app (venta + días) también tiene que dejar el balance cerrado: lo cubre la prueba 1
    return _r(ok, **chk, regla=f"+{delta:,.0f} USD de venta en mar-27 → exactamente +{delta:,.0f} en las hojas; en el ER del mes, lo que dice el "
                               "reparto de la Fase 5 (ventas netas, cuenta y orden, recargos, otros); en el trazado, × el cociente de ventas de la plataforma; "
                               "ningún otro mes cambia; ΔEVA y Δresultado del trazado = los de los estados")


# ------------------------------------------------------------------ 6 · backtest
def backtest() -> dict:
    A = json.loads((C.DATOS / "fase4" / "adopcion.json").read_text(encoding="utf-8"))
    M = pd.read_csv(C.DATOS / "fase4" / "metricas.csv", sep=";")
    ad = ((A.get("plaza × rubro") or {}).get("adoptado") or "2 LightGBM global") + " + MinT"     # el adoptado es el reconciliado
    ab = M[(M.modelo == ad) & (M.nivel == "plaza × rubro")]
    tot = M[(M.modelo == ad) & (M.nivel == "total")]
    ing = M[(M.modelo.str.startswith("0")) & (M.nivel == "plaza × rubro")]
    r = {"modelo_adoptado": ad, "origenes": int(ab.origen.nunique()), "mase_abajo": float(ab.mase.mean()),
         "mase_ingenuo_abajo": float(ing.mase.mean()), "cobertura_p10_p90": float(ab.cobertura_p10_p90.mean()),
         "error_total_12m_abs": float(tot.error_total_12m.abs().mean()) if len(tot) else None}
    u = UMBRALES
    ok = (r["mase_abajo"] <= u["mase_abajo_max"] and r["mase_abajo"] < r["mase_ingenuo_abajo"]
          and u["cobertura_min"] <= r["cobertura_p10_p90"] <= u["cobertura_max"]
          and (r["error_total_12m_abs"] is None or r["error_total_12m_abs"] <= u["error_total_12m_max"]))
    return _r(ok, **r, umbrales=u, regla="MASE abajo ≤ 1 y menor que el ingenuo estacional; cobertura p10–p90 entre 70 % y 90 %; "
                                          "error del total a 12 meses ≤ 5 % (promedio de los orígenes del backtest)")


PRUEBAS = [("1 identidad contable", identidad), ("2 caja contra bancos", caja_bancos), ("3 sumas jerárquicas", jerarquia),
           ("4 coherencia temporal", temporal), ("5 propagación", propagacion), ("6 backtest", backtest)]


def correr(log=print) -> dict:
    out = {"fecha": dt.datetime.now().isoformat(timespec="seconds"), "pruebas": {}}
    for nom, fn in PRUEBAS:
        t = time.time()
        try:
            r = fn()
        except Exception as e:  # noqa: BLE001
            import traceback
            r = {"ok": False, "error": f"{type(e).__name__}: {e}", "traza": traceback.format_exc()[-1500:]}
        r["segundos"] = round(time.time() - t, 1)
        out["pruebas"][nom] = r
        res = {k: v for k, v in r.items() if not isinstance(v, (dict, list)) and k not in ("regla", "traza")}
        log(f"{'PASA' if r['ok'] else 'FALLA'}  {nom}  {json.dumps(res, ensure_ascii=False, default=str)}")
    out["pasan"] = sum(1 for r in out["pruebas"].values() if r["ok"])
    out["total"] = len(PRUEBAS)
    (C.DATOS / "pruebas_fase9.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    log(f"{out['pasan']} de {out['total']} pruebas pasan")
    return out


if __name__ == "__main__":
    sys.exit(0 if correr()["pasan"] == len(PRUEBAS) else 1)
