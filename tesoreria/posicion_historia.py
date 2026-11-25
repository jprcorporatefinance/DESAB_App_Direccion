"""Historia de la posición en pesos de DESAB y de lo que pagó (o costó) estar en pesos.

    python -X utf8 -m tesoreria.posicion_historia      -> datos/posicion_optima/historia.json

1) Saldos líquidos a fin de cada mes desde 2010, de Clarion (apertura del ejercicio + movimientos, estados 2 y 4, sin cierres):
   pesos ociosos (caja, bancos en pesos, fondos a rendir), pesos invertidos (FCI, bonos, plazos fijos, cuentas comitentes),
   dólares (caja U$S, cajas de seguridad, bancos U$S, comitentes U$S) y cheques de terceros en cartera (aparte: son cobranza).
2) Mercado de cada mes: dólar oficial BNA, dólar libre, BADLAR, inflación, riesgo país, actividad.
3) Resultado de estar en pesos, en USD, contra haber estado en dólares:
     pesos ociosos:    saldo_usd × [1 ÷ (1 + devaluación del mes) − 1]                (no ganan tasa)
     pesos invertidos: saldo_usd × [(1 + tasa del mes) ÷ (1 + devaluación del mes) − 1] (tasa = BADLAR − 2 pp, proxy de un FCI
                       de dinero o un plazo fijo mayorista; DESAB no registra por separado el rendimiento de sus fondos)
   y el carry de mercado del mes (cuánto rindió un peso a tasa medido en dólares).
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib

import numpy as np
import pandas as pd

RAIZ = pathlib.Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "datos" / "posicion_optima"
SPREAD_FCI = 0.02          # FCI de dinero / plazo fijo ≈ BADLAR − 2 pp (TNA)

GRUPOS_SQL = ("CASE WHEN p.CodCuenta LIKE '1.1.01.01.001.002%' OR p.CodCuenta LIKE '1.1.01.01.007%' OR p.CodCuenta LIKE '1.1.01.02.002%' "
              "OR p.CodCuenta LIKE '1.1.01.02.004%' THEN 'usd' WHEN p.CodCuenta LIKE '1.1.02%' OR p.CodCuenta LIKE '1.1.01.02.003%' THEN 'inv' "
              "WHEN p.CodCuenta LIKE '1.1.01.01.001%' OR p.CodCuenta LIKE '1.1.01.02.001%' OR p.CodCuenta LIKE '1.1.01.03%' THEN 'ars' "
              "WHEN p.CodCuenta LIKE '1.1.01.01.002.001%' THEN 'cheques' ELSE 'otro' END")


def macro_mensual() -> pd.DataFrame:
    from pentagono import motor as PM
    d = PM.BI / "macro"

    def s(n):
        x = pd.read_csv(d / f"{n}.csv")
        x.columns = ["mes", "v"]
        return x.set_index(x.mes.astype(str).str[:7]).v.astype(float)
    M = pd.DataFrame({"tc": s("bna_largo"), "blue": s("blue_largo"), "badlar": s("badlar_largo") / 100,
                      "inflacion": s("inflacion_largo") / 100, "embi": s("riesgo_pais_largo"), "emae": s("emae_largo")})
    M = M[M.index >= "2010-01"].sort_index()
    return M


def saldos_mensuales() -> pd.DataFrame:
    from estados import erp
    from bancos import erp as B
    sql = (f"SELECT DATE_FORMAT(i.Fecha,'%Y-%m') m, {GRUPOS_SQL} g, ROUND(SUM(i.Debe-i.Haber),2) ars, ROUND(SUM(i.ImporteM2DB-i.ImporteM2CR),2) usd "
           "FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta "
           f"WHERE (p.CodCuenta LIKE '1.1.01%' OR p.CodCuenta LIKE '1.1.02%') AND {B.FILT} GROUP BY 1,2 ORDER BY 1")
    r = erp.consultar(sql)
    D = pd.DataFrame(r["filas"], columns=["mes", "g", "ars", "usd"])
    D[["ars", "usd"]] = D[["ars", "usd"]].astype(float)
    P_ars = D.pivot_table(index="mes", columns="g", values="ars", aggfunc="sum").fillna(0)
    P_usd = D.pivot_table(index="mes", columns="g", values="usd", aggfunc="sum").fillna(0)
    meses = pd.period_range(P_ars.index.min(), dt.date.today().strftime("%Y-%m"), freq="M").astype(str)
    P_ars, P_usd = P_ars.reindex(meses, fill_value=0), P_usd.reindex(meses, fill_value=0)
    # saldo = acumulado dentro de cada ejercicio (julio trae la apertura)
    ej = [int(m[:4]) + (int(m[5:]) >= 7) for m in meses]
    S_ars = P_ars.groupby(ej).cumsum()
    S_usd = P_usd.groupby(ej).cumsum()
    out = pd.DataFrame(index=meses)
    for g in ("ars", "inv", "cheques"):
        out[g + "_ars"] = S_ars.get(g, 0.0)
    out["usd_usd"] = S_usd.get("usd", 0.0)
    return out


def construir() -> dict:
    M = macro_mensual()
    S = saldos_mensuales()
    X = S.join(M, how="left")
    X["tc"] = X["tc"].ffill()
    X = X[X.tc.notna()]
    X["pesos_ociosos_usd"] = X.ars_ars / X.tc
    X["pesos_invertidos_usd"] = X.inv_ars / X.tc
    X["dolares_usd"] = X.usd_usd
    X["cheques_usd"] = X.cheques_ars / X.tc
    X["dev_sig"] = X.tc.shift(-1) / X.tc - 1                               # devaluación del mes siguiente
    X["tasa_mes"] = (X.badlar - SPREAD_FCI).clip(lower=0) / 12
    X["carry_mes"] = (1 + X.tasa_mes) / (1 + X.dev_sig) - 1                # rendimiento en USD de un peso a tasa
    X["res_ociosos_usd"] = X.pesos_ociosos_usd * (1 / (1 + X.dev_sig) - 1)
    X["res_invertidos_usd"] = X.pesos_invertidos_usd * X.carry_mes
    X["peso_pesos"] = (X.pesos_ociosos_usd + X.pesos_invertidos_usd) / (X.pesos_ociosos_usd + X.pesos_invertidos_usd + X.dolares_usd)
    X = X[X.index >= "2014-07"]                                             # BADLAR desde jul-14
    X["ej"] = [int(m[:4]) + (int(m[5:]) >= 7) for m in X.index]
    por_ej = []
    for e, g in X.groupby("ej"):
        g2 = g[g.dev_sig.notna()]
        por_ej.append({
            "ejercicio": f"EJ{e % 100:02d}", "meses": int(len(g2)),
            "pesos_ociosos_promedio_usd": round(g.pesos_ociosos_usd.mean()),
            "pesos_invertidos_promedio_usd": round(g.pesos_invertidos_usd.mean()),
            "dolares_promedio_usd": round(g.dolares_usd.mean()),
            "peso_en_pesos_promedio": round(float(g.peso_pesos.mean()), 3),
            "devaluacion_oficial": round(float(np.prod(1 + g2.dev_sig) - 1), 4),
            "tasa_fci_acumulada": round(float(np.prod(1 + g2.tasa_mes) - 1), 4),
            "carry_usd_de_un_peso_a_tasa": round(float(np.prod(1 + g2.carry_mes) - 1), 4),
            "resultado_pesos_ociosos_usd": round(float(g2.res_ociosos_usd.sum())),
            "resultado_pesos_invertidos_usd": round(float(g2.res_invertidos_usd.sum())),
            "resultado_total_vs_dolares_usd": round(float(g2.res_ociosos_usd.sum() + g2.res_invertidos_usd.sum())),
        })
    mens = X.reset_index().rename(columns={"index": "mes"})
    cols = ["mes", "pesos_ociosos_usd", "pesos_invertidos_usd", "dolares_usd", "cheques_usd", "tc", "blue", "badlar", "inflacion", "embi",
            "emae", "dev_sig", "tasa_mes", "carry_mes", "res_ociosos_usd", "res_invertidos_usd"]
    hoy = X.iloc[-1]
    d = {"generado": dt.datetime.now().isoformat(timespec="seconds"),
         "metodo": __doc__,
         "por_ejercicio": por_ej,
         "total_desde_EJ15": {k: round(float(sum(p[k] for p in por_ej))) for k in
                              ("resultado_pesos_ociosos_usd", "resultado_pesos_invertidos_usd", "resultado_total_vs_dolares_usd")},
         "carry_mercado": {"meses": int(X.carry_mes.notna().sum()), "meses_a_favor_de_pesos": int((X.carry_mes > 0).sum()),
                           "promedio_mensual": round(float(X.carry_mes.mean()), 4), "mediana_mensual": round(float(X.carry_mes.median()), 4),
                           "peor_mes": {"mes": X.carry_mes.idxmin(), "carry": round(float(X.carry_mes.min()), 4)},
                           "mejor_mes": {"mes": X.carry_mes.idxmax(), "carry": round(float(X.carry_mes.max()), 4)}},
         "ultimo_mes": {"mes": X.index[-1], "pesos_ociosos_usd": round(float(hoy.pesos_ociosos_usd)), "pesos_invertidos_usd": round(float(hoy.pesos_invertidos_usd)),
                        "dolares_usd": round(float(hoy.dolares_usd)), "cheques_usd": round(float(hoy.cheques_usd))},
         "mensual": json.loads(mens[cols].replace({np.nan: None}).to_json(orient="records"))}
    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / "historia.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


def leer() -> dict:
    p = SALIDA / "historia.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else construir()


if __name__ == "__main__":
    d = construir()
    for p in d["por_ejercicio"]:
        print(p["ejercicio"], f"ociosos {p['pesos_ociosos_promedio_usd']:>10,} inv {p['pesos_invertidos_promedio_usd']:>10,} usd {p['dolares_promedio_usd']:>10,}",
              f"dev {p['devaluacion_oficial']:7.1%} tasa {p['tasa_fci_acumulada']:6.1%} carry {p['carry_usd_de_un_peso_a_tasa']:7.1%}",
              f"res ociosos {p['resultado_pesos_ociosos_usd']:>10,} inv {p['resultado_pesos_invertidos_usd']:>9,}")
    print(d["total_desde_EJ15"], d["carry_mercado"])
