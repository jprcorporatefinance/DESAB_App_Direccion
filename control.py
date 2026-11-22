"""Control del presupuesto contra lo real: por entidad, rubro de control y cuenta, y consolidado; con explicación de las variaciones.

Variaciones (USD, signo de resultado: + es mejor que el presupuesto):
  margen bruto de cada negocio = volumen + mezcla de rubros + margen (precio y costo)
  gasto variable = volumen (presupuesto flexible con la venta real) + gasto
  gasto fijo = gasto; sueldos = dotación + costo por persona (si se cargó la dotación real)
  capital de trabajo = días + volumen; caja = puente desde la caja presupuestada
Los meses abiertos (antes del cierre del día 21) se muestran como provisorios y no se explican: su costo todavía no está cargado.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import base
import config as C
from formato import es

GRUPO = {"GF": "Gastos fijos", "GO": "Gastos semifijos y no recurrentes", "GV": "Gastos variables", "CI": "Otros ingresos operativos",
         "OI": "Otros ingresos operativos", "AM": "Amortizaciones"}
ORDEN_GRUPO = ["Ventas", "Costo de ventas", "Margen bruto", "Bonificaciones de proveedores", "Recuperos y servicios",
               "Otros ingresos operativos", "Sueldos y cargas", "Gastos fijos", "Gastos semifijos y no recurrentes", "Gastos variables",
               "Amortizaciones", "Resultado de la entidad"]


def _grupo(df: pd.DataFrame) -> pd.Series:
    g = np.where(df.linea == "Ventas", "Ventas",
        np.where(df.linea == "Costo de ventas", "Costo de ventas",
        np.where((df.linea == "Bonificaciones y recuperos") & (df.detalle == "Bonificaciones de proveedores"), "Bonificaciones de proveedores",
        np.where(df.linea == "Bonificaciones y recuperos", "Recuperos y servicios",
        np.where(df.sueldo, "Sueldos y cargas",
        np.where(df.linea == "Gastos", df.capa.map(GRUPO).fillna("Gastos fijos"), df.linea))))))
    return pd.Series(g, index=df.index)


def _normalizar(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["grupo"] = _grupo(d)
    d["sub"] = np.where(d.linea.isin(["Ventas", "Costo de ventas"]), d.detalle, np.where(d.sueldo, "Sueldos y cargas", d.detalle))
    d["cuenta"] = np.where(d.sueldo, "", d.cuenta.fillna(""))   # sueldos: el presupuesto va por dotación, no por cuenta
    return d


def comparar(sup: dict, o: dict, X: dict, dotacion_real: dict | None = None) -> dict:
    ej = sup["ej"]; M = C.meses_ej(ej)
    cerr = X["cerrado"]; hasta = X["hasta"]
    mc = [m for m in M if m <= cerr]                    # meses cerrados
    ma = [m for m in M if cerr < m <= hasta]            # meses abiertos (provisorios)
    P = _normalizar(o["resultados"]); R = _normalizar(X["resultados"][X["resultados"].ym.isin(M)].assign(ej=ej))
    out = {"meses": M, "cerrados": mc, "abiertos": ma, "hasta": hasta, "cerrado": cerr, "generado": X["generado"]}
    if not mc:
        out["aviso"] = "Todavía no hay meses cerrados del ejercicio."
    # ---------------- por entidad × grupo (acumulado de meses cerrados y por mes)
    key = ["entidad", "grupo"]
    pa = P[P.ym.isin(mc)].groupby(key).usd.sum(); ra = R[R.ym.isin(mc)].groupby(key).usd.sum()
    tab = pd.DataFrame({"ppto": pa, "real": ra}).fillna(0.0)
    tab["var"] = tab.real - tab.ppto
    tab["var_pct"] = np.where(tab.ppto.abs() > 1, tab["var"] / tab.ppto.abs(), np.nan)
    out["entidad_grupo"] = tab.reset_index()
    # por cuenta (drill-down de gastos)
    kc = ["entidad", "grupo", "sub", "cuenta"]
    pc = P[P.ym.isin(mc)].groupby(kc).usd.sum(); rc = R[R.ym.isin(mc)].groupby(kc).usd.sum()
    cu = pd.DataFrame({"ppto": pc, "real": rc}).fillna(0.0); cu["var"] = cu.real - cu.ppto
    out["cuentas"] = cu.reset_index()
    # mensual por entidad (resultado de la entidad)
    pm = P[~P.linea.isin(["Resultados financieros", "Impuesto a las ganancias"])].groupby(["entidad", "ym"]).usd.sum()
    rm = R[~R.linea.isin(["Resultados financieros", "Impuesto a las ganancias"])].groupby(["entidad", "ym"]).usd.sum()
    out["entidad_mes"] = pd.DataFrame({"ppto": pm, "real": rm}).fillna(0.0).reset_index()
    # ---------------- consolidado: ER, ESP, flujo por mes
    Ep = o["er"]; Er = X["er"].reindex(M)
    out["er"] = {"ppto": Ep, "real": Er.loc[[m for m in M if m <= hasta]]}
    Bp = o["balance"]; Br = X["balance"].reindex([m for m in M if m <= hasta])
    out["balance"] = {"ppto": Bp, "real": Br}
    Fp = o["flujo"]; Fr = X["flujo"].reindex([m for m in M if m <= hasta])
    out["flujo"] = {"ppto": Fp, "real": Fr}
    # ---------------- variaciones explicadas
    out["margen"] = _var_margen(P, R, mc)
    out["estructura"] = _var_estructura(P, R, mc, sup, o, dotacion_real)
    out["capital"] = _var_capital(o, X, mc, sup)
    out["caja"] = _puente_caja(o, X, mc)
    out["eva"] = _eva_real(o, X, mc, sup)
    out["estimado"] = _estimado_cierre(o, X, mc, sup)
    out["calidad"] = _calidad(X, M, mc, ma)
    out["explicacion"] = _explicar(out, sup)
    return out


# ---------------------------------------------------------------- margen bruto: volumen, mezcla, margen
def _var_margen(P, R, mc) -> pd.DataFrame:
    filas = []
    for e in sorted(set(P.entidad) | set(R.entidad)):
        if C.TIPO.get(e) not in ("plaza", "negocio"):
            continue
        f = lambda D, lin: D[(D.entidad == e) & (D.ym.isin(mc)) & (D.linea == lin)].groupby("detalle").usd.sum()
        vp, cp, vr, cr = f(P, "Ventas"), f(P, "Costo de ventas"), f(R, "Ventas"), f(R, "Costo de ventas")
        rub = sorted(set(vp.index) | set(vr.index))
        vp, cp, vr, cr = (s.reindex(rub).fillna(0.0) for s in (vp, cp, vr, cr))
        Vp, Vr = vp.sum(), vr.sum()
        if Vp <= 0 and Vr <= 0:
            continue
        mp = np.where(vp > 0, (vp + cp) / vp.where(vp > 0, 1), 0.0)
        mr = np.where(vr > 0, (vr + cr) / vr.where(vr > 0, 1), 0.0)
        mbar_p = (vp + cp).sum() / Vp if Vp > 0 else 0.0
        sr = vr / Vr if Vr > 0 else vr * 0
        mmix = float((sr * mp).sum())
        vol = (Vr - Vp) * mbar_p
        mez = Vr * (mmix - mbar_p)
        mar = float((vr * (mr - mp)).sum())
        filas.append({"entidad": e, "ventas_ppto": Vp, "ventas_real": Vr, "margen_ppto": (vp + cp).sum(), "margen_real": (vr + cr).sum(),
                      "efecto_volumen": vol, "efecto_mezcla": mez, "efecto_margen": mar,
                      "margen_pct_ppto": mbar_p, "margen_pct_real": (vr + cr).sum() / Vr if Vr > 0 else None})
    return pd.DataFrame(filas)


# ---------------------------------------------------------------- estructura: presupuesto flexible
def _var_estructura(P, R, mc, sup, o, dot_real) -> pd.DataFrame:
    filas = []
    ven_p = P[(P.linea == "Ventas") & P.ym.isin(mc)].groupby("entidad").usd.sum()
    ven_r = R[(R.linea == "Ventas") & R.ym.isin(mc)].groupby("entidad").usd.sum()
    VTp, VTr = ven_p.sum(), ven_r.sum()
    for e in C.ENTIDADES:
        es = sup.get("estructura", {}).get(e)
        g = lambda D, grp: float(D[(D.entidad == e) & D.ym.isin(mc) & (D.grupo == grp)].usd.sum())
        if es is None and not len(R[(R.entidad == e)]):
            continue
        base_ent = es and es.get("base_variable") == "ventas_entidad"
        fv = (ven_r.get(e, 0) / ven_p.get(e, 0) if ven_p.get(e, 0) else 1.0) if base_ent else (VTr / VTp if VTp else 1.0)
        var_p, var_r = g(P, "Gastos variables"), g(R, "Gastos variables")
        flex = var_p * fv
        fij_p = g(P, "Gastos fijos") + g(P, "Gastos semifijos y no recurrentes")
        fij_r = g(R, "Gastos fijos") + g(R, "Gastos semifijos y no recurrentes")
        sue_p, sue_r = g(P, "Sueldos y cargas"), g(R, "Sueldos y cargas")
        f = {"entidad": e, "tipo": C.TIPO.get(e, "otro"), "variable_ppto": var_p, "variable_flexible": flex, "variable_real": var_r,
             "efecto_volumen_variable": flex - var_p, "efecto_gasto_variable": var_r - flex,
             "fijo_ppto": fij_p, "fijo_real": fij_r, "efecto_gasto_fijo": fij_r - fij_p,
             "sueldos_ppto": sue_p, "sueldos_real": sue_r, "efecto_sueldos": sue_r - sue_p}
        pers_p = sum(d["personas"] for d in (es or {}).get("dotacion", []))
        f["dotacion_ppto"] = pers_p
        dr = [((dot_real or {}).get(m) or {}).get(e) for m in mc]
        dr = [x for x in dr if x is not None]
        if dr and pers_p and sue_p:
            pr = float(np.mean(dr))
            cpp = sue_p / pers_p            # costo presupuestado por persona en el período (negativo)
            f["dotacion_real"] = pr
            f["efecto_dotacion"] = (pr - pers_p) * cpp
            f["efecto_costo_persona"] = sue_r - pr * cpp
        filas.append(f)
    return pd.DataFrame(filas)


# ---------------------------------------------------------------- capital de trabajo: días y volumen
def _var_capital(o, X, mc, sup) -> pd.DataFrame:
    if not mc:
        return pd.DataFrame()
    m = mc[-1]; i = o["meses"].index(m)
    Bp = o["balance"].loc[m]; Br = X["balance"].loc[m]
    v12p = float(np.r_[np.array([sum(x) for x in zip(*sup["historia"]["ventas"].values())]), o["ventas"]][i + 1: i + 13].sum())
    vr = X["er"].Ventas
    v12r = float(vr.loc[:m].iloc[-12:].sum())
    ctp = float(np.r_[np.array(sup["historia"]["costo_total"]), -o["er"]["Costo de ventas"].values][i + 1: i + 13].sum())
    ctr = float(-X["er"]["Costo de ventas"].loc[:m].iloc[-12:].sum())
    # inventario: días sobre el costo de insumos (sin granos), igual que el perfil del presupuesto
    cip_m = -sum(v for k, v in o["costo_ent"].items() if k != "Granos")
    cip = float(np.r_[np.array(sup["historia"]["costo_insumos"]), cip_m][i + 1: i + 13].sum())
    rr = X["resultados"]
    cir = float(-rr[(rr.linea == "Costo de ventas") & (rr.entidad != "Granos")].groupby("ym").usd.sum().loc[:m].iloc[-12:].sum())
    filas = []
    for nom, sal, f12p, f12r, signo in (("Créditos por ventas", "Créditos por ventas", v12p, v12r, -1),
                                       ("Bienes de cambio", "Bienes de cambio", cip, cir, -1),
                                       ("Deudas comerciales", "Deudas comerciales", ctp, ctr, 1)):
        dp = Bp[sal] / f12p * 365 if f12p else 0; dr = Br[sal] / f12r * 365 if f12r else 0
        ef_dias = (dr - dp) / 365 * f12r
        ef_vol = dp / 365 * (f12r - f12p)
        filas.append({"rubro": nom, "mes": m, "ppto": Bp[sal], "real": Br[sal], "dias_ppto": dp, "dias_real": dr,
                      "efecto_dias": ef_dias, "efecto_volumen": ef_vol, "efecto_caja": signo * (Br[sal] - Bp[sal])})
    return pd.DataFrame(filas)


def _puente_caja(o, X, mc) -> list[dict]:
    if not mc:
        return []
    Fp = o["flujo"].loc[mc].sum(); Fr = X["flujo"].reindex(mc).sum()
    m = mc[-1]
    pasos = [("Caja presupuestada", float(o["balance"].loc[m, "Disponibilidades"]))]
    for k in ("Resultado neto", "Amortizaciones", "Créditos por ventas", "Bienes de cambio", "Otros créditos", "Deudas comerciales",
              "Deudas fiscales y otras", "Inversiones en bienes de uso", "Deudas financieras", "Remedición y conversión"):
        pasos.append((k, float(Fr.get(k, 0) - Fp.get(k, 0))))
    real = float(X["balance"].loc[m, "Disponibilidades"])
    pasos.append(("Diferencia de apertura y redondeo", real - sum(v for _, v in pasos)))   # ≈ 0: ambos parten del mismo cierre
    pasos.append(("Caja real", real))
    return [{"paso": p, "usd": v} for p, v in pasos]


def _eva_real(o, X, mc, sup) -> dict:
    if not mc:
        return {}
    t = sup["finanzas"]["tasa_impuesto"]; w = sup["finanzas"]["wacc"]
    Er = X["er"].reindex(mc); Br = X["balance"]
    df = X["resultados"]
    int_cli = df[df.ym.isin(mc) & (df.linea == "Resultados financieros") & df.cuenta.str.startswith(("4.1.01.04", "4.1.01.10", "4.1.05.03"))].usd.sum()
    capf = lambda b: (b["Créditos por ventas"] + b["Bienes de cambio"] + b["Otros créditos"] + b["Bienes de uso netos"] + b["Inversiones"]
                      - b["Deudas comerciales"] - b["Deudas fiscales"] - b["Otras deudas"])
    prev = [Br.index[Br.index.get_loc(m) - 1] for m in mc]
    # medición oficial (la misma del presupuesto y de Rentabilidad): el crédito de proveedores con costo es deuda
    import motor
    PO = motor.oficial()
    dprov = PO["phi"] * float(Br.loc[prev]["Deudas comerciales"].sum())          # suma de los saldos del mes anterior
    cap_r = float(capf(Br.loc[prev]).sum()) + dprov
    nop_r = (float(Er.EBIT.sum()) + int_cli) * (1 - t) + PO["ip"] / 12 * dprov * (1 - t)
    cargo_r = PO.get("wcc", PO["w"]) / 12 * cap_r                                  # 09/11/2026: WACC de las fuentes con costo, sin subsidio
    idx = [o["meses"].index(m) for m in mc]
    return {"nopat_ppto": float(np.sum(o["nopat"][idx])), "nopat_real": nop_r, "cargo_ppto": float(np.sum(o["cargo"][idx])),
            "cargo_real": cargo_r, "eva_ppto": float(np.sum(o["eva"][idx])), "eva_real": nop_r - cargo_r}


def _estimado_cierre(o, X, mc, sup) -> dict:
    """Estimado de cierre = real de los meses cerrados + presupuesto de los meses que faltan, con la venta y lo que depende de
    ella ajustados por el cumplimiento acumulado (la estructura fija no cambia)."""
    M = o["meses"]; rest = [m for m in M if m not in mc]
    Ep = o["er"]; Er = X["er"]
    if not mc:
        return {"cumplimiento": 1.0, "er": Ep.sum()}
    cum = float(Er.loc[mc].Ventas.sum() / Ep.loc[mc].Ventas.sum()) if Ep.loc[mc].Ventas.sum() else 1.0
    k = 0.5 + 0.5 * cum                     # se ajusta la mitad del desvío: la campaña recupera parte (supuesto prudente)
    resto = Ep.loc[rest].copy()
    for c in ("Ventas", "Costo de ventas", "Margen bruto", "Bonificaciones y recuperos", "Gastos: variable"):
        resto[c] = resto[c] * k
    resto["Estructura"] = resto["Gastos: fijo"] + resto["Gastos: semifijo y no recurrente"] + resto["Gastos: variable"]
    resto["EBITDA"] = resto["Margen bruto"] + resto["Bonificaciones y recuperos"] + resto["Otros ingresos operativos"] + resto.Estructura
    resto["EBIT"] = resto.EBITDA + resto.Amortizaciones
    est = Er.loc[mc].sum().add(resto.sum(), fill_value=0)
    return {"cumplimiento": cum, "factor_resto": k, "er": est, "ppto": Ep.sum()}


def _calidad(X, M, mc, ma) -> list[str]:
    avisos = []
    if ma:
        avisos.append(f"Meses abiertos ({', '.join(ma)}): el costo y los asientos del cierre todavía no están cargados; se muestran "
                      "como provisorios y no entran en las variaciones explicadas.")
    df = X["resultados"]
    d = df[(df.entidad == "Diferencia de costo contable") & df.ym.isin(mc)].usd.sum()
    if abs(d) > 100_000:
        avisos.append(es(f"La contabilidad y las facturas difieren en {d / 1e6:+.2f} M USD de margen en los meses cerrados "
                      "(costo asignado tarde o notas de crédito sin artículo): revisar con Administración antes de leer el margen de las plazas."))
    for e in ("Granos", "Combustibles"):
        v = df[(df.entidad == e) & df.ym.isin(mc) & (df.linea == "Ventas")].usd.sum()
        c = df[(df.entidad == e) & df.ym.isin(mc) & (df.linea == "Costo de ventas")].usd.sum()
        if v > 0 and not (0.0 <= 1 + c / v <= 0.15):
            avisos.append(es(f"{e}: margen bruto de {1 + c / v:.1%} en los meses cerrados, fuera de la banda histórica (0–15 %): "
                          "probable costo cargado en otro mes."))
    return avisos


# ---------------------------------------------------------------- explicación en castellano
def _m(x):
    return f"{x / 1e6:+.2f} M" if abs(x) >= 50_000 else f"{x / 1e3:+,.0f} mil"


def _explicar(c: dict, sup: dict) -> list[dict]:
    if not c["cerrados"]:
        return [{"orden": 0, "texto": "Todavía no hay meses cerrados del ejercicio: el control empieza con el primer cierre."}]
    T = []
    per = f"{c['cerrados'][0]} a {c['cerrados'][-1]}"
    Ep = c["er"]["ppto"].loc[c["cerrados"]].sum(); Er = c["er"]["real"].loc[c["cerrados"]].sum()
    dv = Er.Ventas - Ep.Ventas; de = Er.EBIT - Ep.EBIT
    T.append((abs(de) + 1e12, f"En {per} la venta fue {Er.Ventas / 1e6:.1f} M USD contra {Ep.Ventas / 1e6:.1f} M presupuestados "
              f"({dv / Ep.Ventas:+.1%}) y el EBIT {Er.EBIT / 1e6:.2f} M contra {Ep.EBIT / 1e6:.2f} M ({_m(de)})."))
    if c.get("eva"):
        ev = c["eva"]
        T.append((1e12 - 1, f"EVA del período {ev['eva_real'] / 1e6:+.2f} M contra {ev['eva_ppto'] / 1e6:+.2f} M presupuestado: "
                  f"NOPAT {_m(ev['nopat_real'] - ev['nopat_ppto'])}, cargo por capital {_m(-(ev['cargo_real'] - ev['cargo_ppto']))}."))
    for r in c["margen"].itertuples(index=False):
        tot = r.efecto_volumen + r.efecto_mezcla + r.efecto_margen
        if abs(tot) < 20_000:
            continue
        partes = []
        if abs(r.efecto_volumen) >= 10_000:
            partes.append(f"volumen {_m(r.efecto_volumen)} (vendió {(r.ventas_real / r.ventas_ppto - 1) if r.ventas_ppto else 0:+.0%})")
        if abs(r.efecto_mezcla) >= 10_000:
            partes.append(f"mezcla de rubros {_m(r.efecto_mezcla)}")
        if abs(r.efecto_margen) >= 10_000:
            mpp = (r.margen_pct_real or 0) - r.margen_pct_ppto
            partes.append(f"margen {_m(r.efecto_margen)} ({mpp * 100:+.1f} pp)")
        T.append((abs(tot), f"{r.entidad}: margen bruto {_m(tot)} — " + ", ".join(partes) + "."))
    for r in c["estructura"].itertuples(index=False):
        tot = r.efecto_gasto_variable + r.efecto_gasto_fijo + r.efecto_sueldos
        if abs(tot) < 15_000:
            continue
        partes = []
        if abs(r.efecto_sueldos) >= 5_000:
            s = f"sueldos {_m(r.efecto_sueldos)}"
            if getattr(r, "dotacion_real", None) is not None and not pd.isna(getattr(r, "dotacion_real", np.nan)):
                s += f" (dotación {r.dotacion_real:.0f} contra {r.dotacion_ppto:.0f}: {_m(r.efecto_dotacion)}; costo por persona {_m(r.efecto_costo_persona)})"
            partes.append(s)
        if abs(r.efecto_gasto_fijo) >= 5_000:
            partes.append(f"fijo {_m(r.efecto_gasto_fijo)}")
        if abs(r.efecto_gasto_variable) >= 5_000:
            partes.append(f"variable {_m(r.efecto_gasto_variable)} sobre el presupuesto flexible")
        cu = c["cuentas"]
        cu = cu[(cu.entidad == r.entidad) & cu.grupo.isin(["Sueldos y cargas", "Gastos fijos", "Gastos semifijos y no recurrentes",
                                                            "Gastos variables"])]
        if len(cu):
            w = cu.loc[cu["var"].abs().idxmax()]
            if abs(w["var"]) >= 10_000:
                partes.append(f"la mayor diferencia es «{str(w['sub'])[:45]}» ({_m(w['var'])})")
        T.append((abs(tot), f"{r.entidad}: estructura {_m(tot)} — " + "; ".join(partes) + "."))
    for r in c["capital"].itertuples(index=False):
        if abs(r.efecto_caja) < 200_000:
            continue
        T.append((abs(r.efecto_caja) * 0.3, f"{r.rubro} a {r.mes}: {r.real / 1e6:.1f} M contra {r.ppto / 1e6:.1f} M "
                  f"({r.dias_real:.0f} días contra {r.dias_ppto:.0f}): efecto en la caja {_m(r.efecto_caja)} "
                  f"(por días {_m(-r.efecto_dias if r.rubro != 'Deudas comerciales' else r.efecto_dias)}, por volumen "
                  f"{_m(-r.efecto_volumen if r.rubro != 'Deudas comerciales' else r.efecto_volumen)})."))
    est = c["estimado"]
    if "ppto" in est:
        T.append((1e12 - 2, f"Estimado de cierre del ejercicio (cumplimiento de venta {est['cumplimiento']:.0%}): venta "
                  f"{est['er'].Ventas / 1e6:.1f} M contra {est['ppto'].Ventas / 1e6:.1f} M; EBIT {est['er'].EBIT / 1e6:.2f} M contra "
                  f"{est['ppto'].EBIT / 1e6:.2f} M."))
    T.sort(key=lambda x: -x[0])
    return [{"orden": i, "texto": es(t)} for i, (_, t) in enumerate(T)]
