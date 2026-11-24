"""Fase 4 · corrida completa del motor de predicción: validación, adopción, reconciliación, Monte Carlo, SHAP, cobros y registro.

    motor_proyeccion/.venv/Scripts/python -X utf8 -m motor_proyeccion.fase4 [--sin-validar]

Salidas en datos/fase4/: metricas.csv, adopcion.json, pronostico.parquet (p10/p50/p90 por nodo y mes, reconciliados),
shap.parquet, curvas_cobro.csv, mora.json, resumen.json; y una línea por corrida en datos/modelos/registro.jsonl.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pickle
import time

import numpy as np
import pandas as pd

from . import config as C
from . import escalones as E
from . import reconciliar as R
from . import series

SAL = C.DATOS / "fase4"
REG = C.DATOS / "modelos"


def _reconciliado(P, V, modelo):
    """Backtest del modelo después de MinT (W y cópula con la historia hasta cada origen)."""
    Y, S = P["todos"], P["S"]
    return {o: R.reconciliar_deciles(q, S, Y.loc[:o].to_numpy(float)) for o, q in V["pron"][modelo].items()}


def _shap(P, info) -> pd.DataFrame:
    """Contribución SHAP de cada variable al p50 del LightGBM, en USD (contribución en escala relativa × nivel de la serie)."""
    m, Xf, If, lvl = info["modelo"], info["Xf"], info["If"], info["lvl"]
    c = m.booster_.predict(Xf, pred_contrib=True)                       # última columna = valor esperado
    nodos = np.array(P["nodos"])
    meses = pd.period_range(pd.Period(P["hasta"], "M") + 1, periods=E.H, freq="M").astype(str)
    filas = []
    for i in range(len(Xf)):
        n, h = If[i, 2], If[i, 1]
        for k, col in enumerate(E.COLS):
            filas.append((nodos[n], meses[h - 1], col, float(Xf.iloc[i, k]), float(c[i, k] * lvl[n])))
        filas.append((nodos[n], meses[h - 1], "base (promedio del modelo)", np.nan, float(c[i, -1] * lvl[n])))
    return pd.DataFrame(filas, columns=["nodo", "mes", "variable", "valor_variable", "usd"])


MODELOS_COMPL = ["0 ingenuo estacional", "2 LightGBM global", "4 Chronos-2"]


def complementaria(nombre: str, Q: dict, F_main: pd.DataFrame, anclas: dict, log=print) -> dict:
    """Jerarquía complementaria (familias o clientes): valida 3 modelos, adopta con la regla del protocolo, pronostica con MinT y
    ancla cada grupo a la media de la jerarquía principal (reparto proporcional mes a mes), así familias y clientes suman a los rubros
    y al total que ya se proyectaron. anclas: {nodo de esta jerarquía: lista de (nodo principal, signo)}."""
    V = E.validar(Q, MODELOS_COMPL, log=log)
    T = E.tabla_metricas(Q, V)
    A = E.adopcion(T, "plaza × rubro")
    g = A["adoptado"]
    V["pron"][g + " + MinT"] = _reconciliado(Q, V, g)
    T = E.tabla_metricas(Q, V)
    if g in E.MODELOS:
        q = E.MODELOS[g](Q["todos"], E.H)
    else:                                                    # ensamble: promedio de cuantiles de los modelos del ensamble que se validaron
        q = np.sort(np.mean([E.MODELOS[m](Q["todos"], E.H) for m in E.ENSAMBLE if m in MODELOS_COMPL], axis=0), axis=0)
    MC = R.montecarlo(q, Q["S"], Q["todos"].to_numpy(float))
    meses = pd.period_range(pd.Period(Q["hasta"], "M") + 1, periods=E.H, freq="M").astype(str)
    media = pd.DataFrame(MC["media"], index=meses, columns=Q["nodos"])
    p10 = pd.DataFrame(MC["p10"], index=meses, columns=Q["nodos"])
    p90 = pd.DataFrame(MC["p90"], index=meses, columns=Q["nodos"])
    main = F_main.pivot_table(index="mes", columns="nodo", values="media")
    escala = pd.DataFrame(1.0, index=meses, columns=Q["nodos"])
    for nodo_c, refs in anclas.items():
        objetivo = sum(sg * main[n] for n, sg in refs)
        f = (objetivo / media[nodo_c]).replace([np.inf, -np.inf], np.nan).fillna(1.0)
        base = set(np.flatnonzero(Q["S"][Q["nodos"].index(nodo_c)]))
        hijos = [Q["nodos"][j] for j in range(len(Q["nodos"])) if set(np.flatnonzero(Q["S"][j])) <= base]   # el nodo y todo lo que cuelga
        for h in hijos:
            escala[h] = f
    filas = []
    for n in Q["nodos"]:
        for m in meses:
            k = escala.at[m, n]
            filas.append({"jerarquia": nombre, "nodo": n, "mes": m, "media": media.at[m, n] * k, "p10": p10.at[m, n] * k, "p90": p90.at[m, n] * k,
                          "media_sin_anclar": media.at[m, n], "factor_ancla": k, "modelo": g})
    log(f"  {nombre}: adoptado {g}; factor de anclaje medio {escala.values.mean():.3f}")
    return {"T": T, "A": A, "F": pd.DataFrame(filas), "adoptado": g}


def correr(validar: bool = True, log=print) -> dict:
    SAL.mkdir(parents=True, exist_ok=True)
    REG.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    P = series.panel()
    Y = P["todos"]
    log(f"series: {len(P['abajo'].columns)} de abajo, {len(P['nodos'])} nodos, hasta {P['hasta']}")
    cache = SAL / "validacion.pkl"
    if validar or not cache.exists():
        V = E.validar(P, log=log)
        cache.write_bytes(pickle.dumps(V))
    else:
        V = pickle.loads(cache.read_bytes())
    T = E.tabla_metricas(P, V)
    A = {lv: E.adopcion(T, lv) for lv in ("plaza × rubro", "total")}
    ganador = A["plaza × rubro"]["adoptado"]
    log(f"adoptado (nivel de abajo): {ganador}")
    # reconciliación: el ganador y el ensamble, base contra MinT
    for m in dict.fromkeys([ganador, "E ensamble (2 + 4)"]):
        V["pron"][m + " + MinT"] = _reconciliado(P, V, m)
    T = E.tabla_metricas(P, V)
    T.to_csv(SAL / "metricas.csv", index=False, sep=";")
    usar_mint = (T[(T.modelo == ganador + " + MinT")].groupby("nivel").mase.mean().mean()
                 <= T[(T.modelo == ganador)].groupby("nivel").mase.mean().mean())
    log(f"MinT {'mejora o iguala' if usar_mint else 'empeora'} el MASE medio de los cuatro niveles; se reconcilia igual (coherencia obligatoria)")

    # pronóstico final desde el último mes cerrado, 12 meses
    fn = E.MODELOS.get(ganador)
    info = None
    if ganador == "E ensamble (2 + 4)":
        partes = []
        for m in E.ENSAMBLE:
            if m == "2 LightGBM global":
                qm, info = E.lightgbm(Y, E.H, devolver_modelo=True)
            else:
                qm = E.MODELOS[m](Y, E.H)
            partes.append(qm)
        q = np.sort(np.mean(partes, axis=0), axis=0)
    else:
        q = fn(Y, E.H)
    if info is None:
        _, info = E.lightgbm(Y, E.H, devolver_modelo=True)              # SHAP siempre del LightGBM: explica los drivers aunque no gane solo
    MC = R.montecarlo(q, P["S"], Y.to_numpy(float))
    meses = pd.period_range(pd.Period(P["hasta"], "M") + 1, periods=E.H, freq="M").astype(str)
    filas = []
    for j, n in enumerate(P["nodos"]):
        for h, mes in enumerate(meses):
            filas.append({"nodo": n, "nivel": P["nivel"][j], "mes": mes, "p10": MC["p10"][h, j], "p50": MC["p50"][h, j], "p90": MC["p90"][h, j],
                          "media": MC["media"][h, j], "base_p50": q[4, h, j], "modelo": ganador, "datos_hasta": P["hasta"]})
    F = pd.DataFrame(filas)
    F.to_parquet(SAL / "pronostico.parquet", index=False)
    tot = MC["trayectorias_total"]
    ej27 = [i for i, m in enumerate(meses) if m <= "2027-06"]
    real_ej27 = float(Y.loc["2026-07":P["hasta"], "Total"].sum())
    ej27_tray = real_ej27 + tot[:, ej27].sum(1)
    sh = _shap(P, info)
    sh.to_parquet(SAL / "shap.parquet", index=False)

    # jerarquías complementarias: familias (ancladas a cada rubro) y clientes de insumos (anclados al total sin granos ni Combustibles Rufino)
    Qf = series.panel_familias(P["hasta"])
    anc_f = {"Total": [("Total", 1), ("Rubro: Granos", -1)]}                    # primero el total; después cada rubro pisa a sus familias
    anc_f.update({n: [(n, 1)] for n in Qf["nodos"] if n.startswith("Rubro: ")})
    Cf = complementaria("familias", Qf, F, anc_f, log=log)
    Qc = series.panel_clientes(P["hasta"])
    Cc = complementaria("clientes", Qc, F, {"Total": [("Total", 1), ("Rubro: Granos", -1), ("Plaza: Combustibles Rufino", -1)]}, log=log)
    pd.concat([Cf["F"], Cc["F"]]).to_parquet(SAL / "pronostico_familias_clientes.parquet", index=False)
    pd.concat([Cf["T"].assign(jerarquia="familias"), Cc["T"].assign(jerarquia="clientes")]).to_csv(SAL / "metricas_familias_clientes.csv", index=False, sep=";")

    # pagos a proveedores y compras de insumos
    from . import compras, pagos
    Kp = pagos.construir(log=log)
    Kp["curvas_ej25"].to_csv(SAL / "curvas_pago_ej25.csv", index=False, sep=";")
    vp = F[F.nivel == "rubro"].assign(r=lambda x: x.nodo.str[7:]).pivot_table(index="mes", columns="r", values="media")
    Kc = compras.construir(vp, P["hasta"], log=log)
    Kc["validacion"].to_csv(SAL / "compras_validacion.csv", index=False, sep=";")
    Kc["proyeccion"].to_parquet(SAL / "compras_proyeccion.parquet", index=False)

    # patrón de cobro y mora
    from . import cobros
    K = cobros.construir(log=log)
    K["curvas_ej25"].to_csv(SAL / "curvas_cobro_ej25.csv", index=False, sep=";")
    K["curvas_ej24"].to_csv(SAL / "curvas_cobro_ej24.csv", index=False, sep=";")
    mora = {k: v for k, v in K["mora"].items() if k != "modelo"}
    (SAL / "mora.json").write_text(json.dumps(mora, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    pickle.dump(K["mora"]["modelo"], open(REG / "mora_lightgbm.pkl", "wb"))

    medias = T.groupby(["nivel", "modelo"])[["mase", "wape", "cobertura_p10_p90", "pinball_esc"]].mean().reset_index()
    resumen = {
        "generado": dt.datetime.now().isoformat(timespec="seconds"), "datos_hasta": P["hasta"], "origenes": V["origenes"],
        "nodos": len(P["nodos"]), "series_abajo": len(P["abajo"].columns), "celdas_juntadas": P["juntadas"],
        "segundos_modelos": V["seg"], "adopcion": A, "adoptado": ganador, "mint_mejora": bool(usar_mint),
        "medias": medias.to_dict("records"),
        "montecarlo": {"iteraciones": MC["iteraciones"], "semiancho_rel": MC["semiancho_rel"], "lambda": MC["lambda_contraccion"],
                       "rho": MC["rho_temporal"]},
        "pronostico_12m_total": {"p10": float(np.percentile(tot.sum(1), 10)), "p50": float(np.percentile(tot.sum(1), 50)),
                                 "p90": float(np.percentile(tot.sum(1), 90))},
        "ej27": {"real_jul_a_oct": real_ej27, "p10": float(np.percentile(ej27_tray, 10)), "p50": float(np.percentile(ej27_tray, 50)),
                 "p90": float(np.percentile(ej27_tray, 90))},
        "ultimos_12m_reales": float(Y["Total"].tail(12).sum()),
        "familias": {"adoptado": Cf["adoptado"], "series": len(Qf["abajo"].columns), "adopcion": Cf["A"]},
        "clientes": {"adoptado": Cc["adoptado"], "series": len(Qc["abajo"].columns), "participacion_top": Qc["participacion_top"], "adopcion": Cc["A"]},
        "pagos_dias_medios_ej25": Kp["dias_medios_ej25"],
        "compras_validacion": Kc["validacion"].drop(columns=["pesos"]).to_dict("records"),
        "segundos": round(time.time() - t0)}
    (SAL / "adopcion.json").write_text(json.dumps(A, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    (SAL / "resumen.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    huella = hashlib.sha256(pd.util.hash_pandas_object(Y, index=True).values.tobytes()).hexdigest()
    with open(REG / "registro.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"version": dt.datetime.now().strftime("%Y%m%d-%H%M%S"), "datos_hasta": P["hasta"], "huella_datos": huella[:16],
                            "modelo": ganador, "mase_abajo": float(T[(T.modelo == ganador) & (T.nivel == "plaza × rubro")].mase.mean()),
                            "cobertura_abajo": float(T[(T.modelo == ganador) & (T.nivel == "plaza × rubro")].cobertura_p10_p90.mean()),
                            "iteraciones_mc": MC["iteraciones"], "salida": str(SAL)}, ensure_ascii=False) + "\n")
    log(f"listo en {resumen['segundos']} s; 12 meses total p50 {resumen['pronostico_12m_total']['p50'] / 1e6:.1f} M USD")
    return resumen


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sin-validar", action="store_true")
    a = ap.parse_args()
    correr(validar=not a.sin_validar)
