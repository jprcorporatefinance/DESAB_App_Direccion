"""Servicio del plan de equilibrio: optimizar (en segundo plano), guardar las versiones EJ27 y EJ28 del presupuesto, armar la vista
(triángulo mes a mes, presupuesto por etapa, cash flow directo de 24 meses, cantidades y dotación) y comparar el plan aprobado con lo real
después de cada «Actualizar».

    optimizar(usuario)   -> lanza la búsqueda del óptimo, los precios sombra y la frontera; guarda datos/equilibrio_plan.json
    vista()              -> todo lo que muestra la pantalla «Plan de equilibrio», con lo real al último cierre
    actualizar(usuario)  -> lee el ERP (presupuesto y kardex), rehace lo real de las versiones del plan y recalcula la vista
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import threading
import time
import traceback

import numpy as np
import pandas as pd

import config as C
import nucleo as N

from . import cantidades as Q
from . import plan as P

ARCH = N.TRABAJO / "equilibrio_plan.json"
_estado = {"corriendo": False, "paso": None, "error": None, "log": []}
_lock = threading.Lock()
_cache: dict = {}


def _leer() -> dict | None:
    return json.loads(ARCH.read_text(encoding="utf-8")) if ARCH.exists() else None


def _escribir(d: dict):
    ARCH.write_text(json.dumps(N.limpio(d), ensure_ascii=False, default=N.num), encoding="utf-8")
    _cache.clear()


# ---------------------------------------------------------------- piezas de la vista
FLUJO = ["Cobranzas de clientes", "Pagos a proveedores", "Bonificaciones y otros ingresos cobrados", "Sueldos y gastos de estructura",
         "Impuestos pagados", "Inversiones en bienes de uso", "Intereses bancarios", "Otros (fiscales, otros créditos y deudas)",
         "Flujo antes de financiamiento", "Dividendos a los socios", "Toma (+) o cancelación (−) de deuda bancaria", "Variación de caja", "Caja al cierre"]


def flujo_directo(o: dict, ap_caja: float, ap_deuda: float, sup: dict | None = None) -> pd.DataFrame:
    E = o["er"]; B = o["balance"]
    caja = B.Disponibilidades.values; deuda = B["Deudas financieras"].values
    dcaja = caja - np.r_[ap_caja, caja[:-1]]
    ddeuda = deuda - np.r_[ap_deuda, deuda[:-1]]
    F = pd.DataFrame(index=o["meses"])
    F[FLUJO[0]] = o["cobranzas"]
    F[FLUJO[1]] = -o["pagos_proveedores"]
    F[FLUJO[2]] = (E["Bonificaciones y recuperos"] + E.get("Otros ingresos operativos", 0)).values
    F[FLUJO[3]] = (E["Estructura total"] - E["Amortizaciones"]).values if "Estructura total" in E else E["Estructura"].values
    F[FLUJO[4]] = -np.asarray(o["impuesto_pagado"], float)
    F[FLUJO[5]] = -np.asarray(o["capex"], float)
    F[FLUJO[6]] = E["Resultados financieros"].values
    dm = ((sup or {}).get("finanzas") or {}).get("dividendos_mensual")
    hasta = ((sup or {}).get("real") or {}).get("hasta", "")
    F[FLUJO[9]] = [-(dm[i] or 0.0) if dm and m > hasta else 0.0 for i, m in enumerate(o["meses"])]
    F[FLUJO[10]] = ddeuda
    F[FLUJO[11]] = dcaja
    F[FLUJO[7]] = dcaja - ddeuda - F[FLUJO[9]] - F[FLUJO[:7]].sum(axis=1)
    F[FLUJO[8]] = F[FLUJO[:8]].sum(axis=1)
    F[FLUJO[12]] = caja
    return F[FLUJO]


ER = ["Ventas", "Costo de ventas", "Margen bruto", "Bonificaciones y recuperos", "Estructura", "EBITDA", "Amortizaciones", "EBIT",
      "Resultados financieros", "Impuesto a las ganancias", "Resultado neto"]


def por_etapa(T: pd.DataFrame, E: pd.DataFrame, etapas: list) -> list:
    out = []
    for e in etapas:
        ms = [m for m in E.index if e["desde"] <= m <= e["hasta"]]
        x = E.loc[ms]
        out.append({"id": e["id"], "nombre": e["nombre"], "desde": e["desde"], "hasta": e["hasta"], "meses": len(ms),
                    "er": {k: float(x[k].sum()) for k in ER if k in x}, "eva": float(T.loc[ms, "eva"].sum()),
                    "cierre": {k: float(T.at[e["hasta"], k]) for k in ("Disponibilidades", "Créditos por ventas", "Bienes de cambio",
                                                                        "Deudas comerciales", "Deudas financieras", "Patrimonio neto", "Activo")}})
    return out


def _reg(df: pd.DataFrame) -> list:
    return N.registros(df.reset_index()) if len(df) else []


def armar(base: dict, d: dict, etapas: list, X: dict) -> dict:
    """Corre el plan con lo real de hoy y arma todas las tablas de la pantalla."""
    s27, o27, s28, o28 = P.correr(base, d, etapas, "central", detalle=True)
    T = P.serie(o27, o28, X)
    E = pd.concat([o27["er"], o28["er"]])
    ap = s27["apertura"]
    F = pd.concat([flujo_directo(o27, ap["Disponibilidades"], ap["Deudas financieras"], s27),
                   flujo_directo(o28, s28["apertura"]["Disponibilidades"], s28["apertura"]["Deudas financieras"], s28)])
    Bal = pd.concat([o27["balance"], o28["balance"]])
    hasta_real = (s27.get("real") or {}).get("hasta")
    U = Q.unitarios(hasta_real or C.meses_ej(s27["ej"] - 1)[-1])
    u27, u28 = Q.plan_unidades(o27, U), Q.plan_unidades(o28, U)
    ven = pd.concat([u27["ventas"], u28["ventas"]])
    rub = pd.concat([u27["rubro"], u28["rubro"]])
    dot = pd.concat([Q.plan_dotacion(s27, o27), Q.plan_dotacion(s28, o28)])
    # días de capital de trabajo del plan
    V12 = T.ventas.rolling(12, min_periods=1).sum()
    dias = pd.DataFrame({"cobro": Bal["Créditos por ventas"] / (pd.concat([o27["er"], o28["er"]]).Ventas.rolling(12, min_periods=1).sum()) * 365,
                         "inventario": Bal["Bienes de cambio"] / (-(E["Costo de ventas"]).rolling(12, min_periods=1).sum()) * 365,
                         "proveedores": Bal["Deudas comerciales"] / (-(E["Costo de ventas"]).rolling(12, min_periods=1).sum()) * 365})
    cmp = {"Unidades": U["empresa"].assign(part=lambda x: x.part.round(4))}
    return {"T": T, "E": E, "F": F, "B": Bal, "ventas_u": ven, "rubro_u": rub, "dot": dot, "dias": dias, "unitarios": U,
            "s27": s27, "s28": s28, "o27": o27, "o28": o28, "hasta_real": hasta_real, "V12": V12}


# ---------------------------------------------------------------- optimización (segundo plano)
def _guardar_versiones(r: dict, plan_prev: dict | None, usuario: str) -> dict:
    import ppto_servicio as PS
    out = {}
    for ej, s in ((r["s27"]["ej"], r["s27"]), (r["s28"]["ej"], r["s28"])):
        s = copy.deepcopy(s)
        s["nombre"] = f"Plan de equilibrio · EJ{ej % 100} ({'etapa 1' if ej == r['s27']['ej'] else 'etapas 2 y 3'})"
        s["plan_equilibrio"] = {"decision": r["decision"], "generado": dt.datetime.now().isoformat(timespec="seconds")}
        vid = (plan_prev or {}).get("versiones", {}).get(str(ej))
        if vid and not PS._version(int(vid)):
            vid = None
        vid = PS._guardar(s, usuario, int(vid) if vid else None)
        PS._hist(usuario, vid, "plan de equilibrio", f"optimizado: {json.dumps(r['decision'])}")
        out[str(ej)] = vid
    return out


def _congelar(A: dict) -> dict:
    """Foto del plan aprobado: lo que después se compara con lo real, mes a mes."""
    T, E, F = A["T"], A["E"], A["F"]
    rub = A["rubro_u"].groupby(["ym", "rub", "medida"])[["vendidas", "stock_u", "compras_u"]].sum().reset_index()
    dot = A["dot"].groupby(["ym", "ent"])[["personas", "costo_mes"]].sum().reset_index()
    return {"T": _reg(T), "E": _reg(E), "F": _reg(F), "rubro_u": N.registros(rub), "dot": N.registros(dot)}


def optimizar(usuario: str = "sistema", vid_base: int | None = None, rapido: bool = False):
    if _estado["corriendo"]:
        return False

    def log(t):
        _estado["log"].append(f"{time.strftime('%H:%M:%S')} {t}"); _estado["paso"] = t

    def tarea():
        _estado.update(corriendo=True, error=None, log=[])
        try:
            import ppto_servicio as PS
            X = PS.real()
            prev = _leer()
            vb = vid_base or (prev or {}).get("base_version") or 6
            base = P.base27(int(vb), X)
            log(f"base: versión {vb} con lo real a {(base.get('real') or {}).get('hasta')}")
            r = P.optimizar(base, X, log=log)
            sombra = {}
            for nom, rel in (("liquidez", ("liquidez",)), ("solvencia", ("solvencia",)), ("ambas", ("liquidez", "solvencia"))):
                if rapido:
                    break
                log(f"precio sombra: sin restricciones de {nom}")
                rr = P.optimizar(base, X, relajar=rel, d0=r["decision"], pasadas=2)
                sombra[nom] = {"eva": rr["eva"], "decision": rr["decision"], "costo": rr["eva"] - r["eva"],
                               "T_fin": {k: float(rr["T"].iloc[-1][k]) for k in P.LIQ + P.SOL + ["eva12", "Disponibilidades", "Deudas comerciales"]}}
            frontera = []
            for esc in ([] if rapido else [0.0, 0.33, 0.67, 1.0]):
                log(f"frontera: objetivos al {esc:.0%}")
                rr = r if esc == 1.0 else P.optimizar(base, X, escala=esc, d0=r["decision"], pasadas=2)
                t = rr["T"]
                frontera.append({"escala": esc, "eva": rr["eva"], "decision": rr["decision"], "brechas": len(rr["brechas"]),
                                 **{k: float(t.at["2028-06", k]) for k in P.LIQ + P.SOL + ["eva12", "spread"] if k in t}})
            versiones = _guardar_versiones(r, prev, usuario)
            A = armar(base, r["decision"], r["etapas"], X)
            mc = {}
            import motor
            for k in ("s27", "s28"):
                log(f"Monte Carlo {k}")
                m = motor.montecarlo(A[k], 300)
                mc[k] = {x: m[x] for x in ("eva_p10", "eva_p50", "eva_p90", "p_eva_pos", "deuda_p90", "deuda_p50", "pn_min_p10", "p_caja_min", "cfar")}
            d = {"generado": dt.datetime.now().isoformat(timespec="seconds"), "usuario": usuario, "base_version": int(vb),
                 "base_nombre": base["plan_base"]["nombre"], "decision": r["decision"], "etapas": r["etapas"], "objetivos": r["objetivos"],
                 "eva": r["eva"], "eva_sin_plan": r["sin_plan"]["eva"], "brechas": r["brechas"], "evaluaciones": r["evaluaciones"],
                 "sombra": sombra, "frontera": frontera, "versiones": versiones, "montecarlo": mc, "elasticidad": P.ELASTICIDAD,
                 "real_hasta": A["hasta_real"], "congelado": _congelar(A), "sin_plan_T": _reg(r["sin_plan"]["T"]), "log": _estado["log"]}
            _escribir(d)
            log("listo")
        except Exception as e:
            traceback.print_exc(); _estado["error"] = f"{type(e).__name__}: {e}"
        finally:
            _estado["corriendo"] = False

    threading.Thread(target=tarea, daemon=True, name="plan-equilibrio").start()
    return True


# ---------------------------------------------------------------- actualizar con lo real
def actualizar(usuario: str = "sistema", leer_presupuesto: bool = True) -> dict:
    """Trae lo real: foto del ERP del presupuesto y kardex; rehace el bloque real de las versiones del plan (reforecast).
    «Actualizar todo» ya leyó la foto del presupuesto en su paso anterior: ahí se llama con leer_presupuesto=False."""
    import ppto_servicio as PS
    pasos = []
    t = time.time()
    if leer_presupuesto:
        try:
            r = PS.actualizar(usuario); pasos.append({"paso": "Estados y balance del ERP", "ok": True, "detalle": f"real a {r.get('hasta')}"})
        except Exception as e:
            pasos.append({"paso": "Estados y balance del ERP", "ok": False, "detalle": str(e)})
    try:
        import costo
        costo.extraer(); costo._calcular()
        pasos.append({"paso": "Kardex y cantidades", "ok": True, "detalle": "unidades y costo por kardex recalculados"})
    except Exception as e:
        pasos.append({"paso": "Kardex y cantidades", "ok": False, "detalle": f"{type(e).__name__}: {e} (se usa el último kardex guardado)"})
    d = _leer()
    if d:
        from . import real as RR
        X = PS.real()
        for ej, vid in (d.get("versiones") or {}).items():
            v = PS._version(int(vid))
            if not v:
                continue
            s = v["supuestos"]
            b = RR.bloque_real(s, X)
            if b:
                s["real"] = b
                PS._guardar(s, usuario, int(vid))
                pasos.append({"paso": f"Reforecast EJ{int(ej) % 100}", "ok": True, "detalle": f"real a {b['hasta']}"})
    _cache.clear()
    return {"pasos": pasos, "segundos": round(time.time() - t)}


# ---------------------------------------------------------------- vista
def _comparar(cong: list, actual: pd.DataFrame, meses: list, cols: list) -> list:
    c = pd.DataFrame(cong).set_index(cong and list(cong[0].keys())[0])
    out = []
    for m in meses:
        if m not in c.index or m not in actual.index:
            continue
        out.append({"ym": m, **{f"{k}_plan": float(c.at[m, k]) for k in cols if k in c}, **{f"{k}_real": float(actual.at[m, k]) for k in cols if k in actual}})
    return out


def vista() -> dict:
    d = _leer()
    if not d:
        return {"plan": None, "estado": _estado}
    k = ("v", ARCH.stat().st_mtime, (N.TRABAJO / "real.pkl").stat().st_mtime if (N.TRABAJO / "real.pkl").exists() else 0)
    if k in _cache:
        return {**_cache[k], "estado": _estado}
    import ppto_servicio as PS
    X = PS.real()
    base = P.base27(int(d["base_version"]), X)
    E = P.etapas(base)
    A = armar(base, d["decision"], E, X)
    T = A["T"]
    hasta = A["hasta_real"]
    # sólo los meses que cerraron después de optimizar: los anteriores ya eran reales en el plan y su desvío es cero por construcción
    reales = [m for m in T.index if hasta and (d.get("real_hasta") or "") < m <= hasta]
    cmp_cols = ["ventas", "ebit", "eva", "Disponibilidades", "Créditos por ventas", "Bienes de cambio", "Deudas comerciales",
                "Deudas financieras", "Patrimonio neto"] + P.LIQ + P.SOL
    comp = _comparar(d["congelado"]["T"], T, reales, cmp_cols)
    # cantidades reales de los meses cerrados contra el plan congelado
    q_comp = []
    if reales:
        from . import real as RR
        try:
            qr = RR.cantidades_reales(reales).groupby(["ym", "rub", "medida"])[["vendidas", "compradas", "stock"]].sum()
            qp = pd.DataFrame(d["congelado"]["rubro_u"]).set_index(["ym", "rub", "medida"])
            for idx in qp.index:
                if idx[0] in reales:
                    q_comp.append({"ym": idx[0], "rub": idx[1], "medida": idx[2], "vendidas_plan": float(qp.at[idx, "vendidas"]),
                                   "vendidas_real": float(qr["vendidas"].get(idx, 0.0)), "stock_plan": float(qp.at[idx, "stock_u"]),
                                   "stock_real": float(qr["stock"].get(idx, 0.0)), "compras_plan": float(qp.at[idx, "compras_u"]),
                                   "compras_real": float(qr["compradas"].get(idx, 0.0))})
        except Exception as e:
            q_comp = [{"error": str(e)}]
    obj = d["objetivos"]
    tri = []
    for i in P.LIQ + P.SOL + P.INF + ["spread", "eva12"]:
        fam = "Liquidez" if i in P.LIQ else "Solvencia" if i in P.SOL else "Rentabilidad" if i in ("ebit_pct", "spread", "eva12") else "Riesgo"
        tri.append({"id": i, "familia": fam, "objetivo": obj.get(i), "serie": [None if v != v else float(v) for v in T[i].values] if i in T else []})
    out = {"plan": {k: d[k] for k in ("generado", "usuario", "base_version", "base_nombre", "decision", "objetivos", "eva", "eva_sin_plan",
                                     "brechas", "evaluaciones", "sombra", "frontera", "versiones", "montecarlo", "elasticidad")},
           "etapas": E, "meses": list(T.index), "real_hasta": hasta, "triangulo": tri,
           "T": _reg(T), "sin_plan_T": d.get("sin_plan_T"),
           "estados": {"er": _reg(A["E"][[c for c in ER if c in A["E"]]]), "balance": _reg(A["B"]), "dias": _reg(A["dias"])},
           "por_etapa": por_etapa(T, A["E"], E),
           "flujo": _reg(A["F"]),
           "cantidades": {"ventas": N.registros(A["ventas_u"].groupby(["ym", "ent", "rub", "medida"])[["unidades", "venta"]].sum().reset_index()),
                          "rubro": N.registros(A["rubro_u"]),
                          "unitarios": N.registros(A["unitarios"]["empresa"]), "stock_mix": N.registros(A["unitarios"]["stock"])},
           "dotacion": N.registros(A["dot"]), "dotacion_real": PS._dotacion_real(),
           "real_vs_plan": comp, "cantidades_real_vs_plan": q_comp}
    _cache.clear(); _cache[k] = out
    return {**out, "estado": _estado}
