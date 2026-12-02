"""Plan de equilibrio entre liquidez, rentabilidad y solvencia, en tres etapas (nov-26 → jun-27, jul-27 → ene-28, feb-28 → jun-28).

El problema (Van Horne / Donaldson: endeudarse —y apretar el capital de trabajo— hasta donde la probabilidad de quedarse sin caja
iguala la tolerancia de la dirección; Hirschey: el multiplicador de cada restricción es su precio sombra):

    maximizar   EVA nov-26 → jun-28  (medición oficial de Rentabilidad: NOPAT − WACC × capital + subsidio de proveedores)
                − costo de la caja ociosa ((WACC − tasa de colocación) × caja por encima del mínimo: Koller trata la caja excedente
                como no operativa; si no rinde el costo de capital, vale más en manos de los socios o pagando al proveedor)
    sujeto a    liquidez:  liquidez corriente, prueba ácida y caja en días ≥ objetivo de la etapa;
                           deuda bancaria ≤ 85 % de la línea en el escenario central y ≤ la línea en el escenario malo (P10)
                solvencia: patrimonio / activo, Z″ de Altman ≥ objetivo; proveedores / activo y deuda / EBITDA ≤ objetivo
    objetivos   etapa 1 = umbral de alerta del tablero de equilibrio; etapa 2 = mitad de camino; etapa 3 = meta («Quince campañas»).
                Si un indicador ya está mejor que el objetivo, el objetivo es no empeorarlo.

Variables de decisión por etapa: días de cobro (intensidad de la palanca, 10 días cada 1, con pérdida de venta por elasticidad),
días de inventario (15 días cada 1), días de proveedores (± días sobre el perfil base, con precio de contado si se paga antes) y
crecimiento de la venta de EJ28. Las palancas que suben el EVA sin quitar liquidez ni solvencia (precio por plazo, pedido mínimo,
tasa del proveedor, tres plazas, estructura, mora, fiscal, capital no operativo, automatización, flexibilidad) entran en la etapa 1;
la prima de iliquidez, en la etapa 2 (necesita estados auditados y pacto de socios). Búsqueda por coordenadas sobre una grilla; cada
evaluación corre el presupuesto de EJ27 y el de EJ28 (encadenado al cierre proyectado de EJ27), en el escenario central y en el malo.
"""
from __future__ import annotations

import copy
import datetime as dt

import numpy as np
import pandas as pd

import config as C
import motor

ETAPAS = [
    {"id": "E1", "nombre": "Etapa 1 · Liquidez", "desde": None, "hasta": "2027-06",
     "foco": "Dejar de depender de que el proveedor renueve: liberar caja del capital de trabajo y bajar la deuda bancaria del pico"},
    {"id": "E2", "nombre": "Etapa 2 · Solvencia", "desde": "2027-07", "hasta": "2028-01",
     "foco": "Pasar el pico de la campaña 27/28 con menos crédito de proveedores y la deuda dentro de la línea"},
    {"id": "E3", "nombre": "Etapa 3 · Rentabilidad", "desde": "2028-02", "hasta": "2028-06",
     "foco": "Con la liquidez y la solvencia en sus metas, el capital que queda rinde por encima de su costo"},
]
LIBRES = ["precio_plazo", "pedido_minimo", "tasa_proveedor", "plazas", "estructura", "mora", "fiscal", "no_operativo",
          "automatizacion", "flexibilidad"]
ELASTICIDAD = 0.015          # SUPUESTO: 1,5 % de la venta de insumos por cada 10 días menos de plazo (validar con Comercial)
# indicadores del tablero que son restricción (los de rentabilidad son el objetivo y se informan)
LIQ = ["liq", "acida", "caja_dias"]
SOL = ["pn_activo", "prov_activo", "deuda_ebitda", "z2"]
INF = ["ebit_pct", "dso"]
# cobro: hasta 25 días (la meta de días de cobro ≤ 80 del tablero); inventario: hasta los 15 días de la 4.6, que no tocan el piso de
# stock; proveedores: ± días sobre el perfil base; dividendos: M USD por año en cada etapa
GRILLA = {"cobro": [0, 0.5, 1, 1.5, 2, 2.5], "inventario": [0, 0.5, 1], "prov": [-40, -35, -30, -25, -20, -15, -10, -5, 0, 5],
          "div": [0, 1e6, 2e6, 3e6, 4e6, 6e6, 8e6, 10e6, 12e6], "crec28": [0.0, 0.02, 0.042, 0.06]}
TASA_CAJA = 0.03             # lo que rinde la caja colocada (finanzas.tasa_colocacion)
PENAL = 25e6                 # USD de EVA por unidad de brecha normalizada (la factibilidad manda sobre el EVA)


def _meta(i: str) -> tuple:
    from . import IND
    x = next(r for r in IND if r[0] == i)
    return x[4], x[5], x[6]      # sentido, meta, umbral de alerta


def _mes_mas(m: str, k: int) -> str:
    y, mm = map(int, m.split("-")); t = y * 12 + mm - 1 + k
    return f"{t // 12}-{t % 12 + 1:02d}"


# ---------------------------------------------------------------- base, decisiones y encadenamiento
def base27(vid: int, X: dict | None = None) -> dict:
    """Presupuesto EJ27 de partida: la versión indicada con lo real cerrado actualizado y sin palancas (las decide el plan)."""
    import ppto_servicio as PS
    from . import real as RR
    v = PS._version(vid)
    s = copy.deepcopy(v["supuestos"])
    X = X or PS.real()
    b = RR.bloque_real(s, X)
    if b:
        s["real"] = b
    ct = s["capital_trabajo"]
    ct["dias_proveedores_base"] = list(ct.get("dias_proveedores_base") or ct["dias_proveedores"])
    s["palancas"] = {}
    s["elasticidad_cobro"] = ELASTICIDAD
    s["plan_base"] = {"version": vid, "nombre": v["nombre"]}
    return s


def etapas(sup27: dict) -> list[dict]:
    d0 = (sup27.get("real") or {}).get("decide_desde") or C.meses_ej(sup27["ej"])[0]
    E = copy.deepcopy(ETAPAS)
    E[0]["desde"] = d0
    return E


def _perfil_prov(base: list, meses: list, E: list, deltas: list) -> list:
    """Días de proveedores de cada mes: perfil base + el cambio de la etapa, que se alcanza en dos meses desde su inicio."""
    out = []
    for i, m in enumerate(meses):
        d, prev = 0.0, 0.0
        for k, e in enumerate(E):
            if m >= e["desde"]:
                t = motor._idx(m, [e["desde"]]) + 1
                d = prev + (deltas[k] - prev) * min(1.0, t / 2)
                prev = deltas[k]
        out.append(max(float(base[i]) + d, 5.0))
    return out


def _finanzas_etapas(s: dict, d: dict, E: list):
    """Días de proveedores y dividendos de cada mes del ejercicio de `s` según la etapa en que cae el mes."""
    M = C.meses_ej(s["ej"])
    ct = s["capital_trabajo"]
    ct["dias_proveedores"] = _perfil_prov(ct["dias_proveedores_base"], M, E, d["prov"])
    hasta = (s.get("real") or {}).get("hasta", "")
    dv = []
    for m in M:
        k = max([j for j, e in enumerate(E) if m >= e["desde"]], default=None)
        dv.append(0.0 if k is None or hasta >= m else d.get("div", [0, 0, 0])[k] / 12)
    s["finanzas"]["dividendos_mensual"] = dv


def aplicar(sup: dict, d: dict, E: list) -> dict:
    s = copy.deepcopy(sup)
    pal = {}
    if d.get("libres", True):
        for p in LIBRES:
            pal[p] = {"etapas": [{"desde": E[0]["desde"], "intensidad": 1.0}]}
    if d.get("prima", True):
        pal["prima_iliquidez"] = {"etapas": [{"desde": E[1]["desde"], "intensidad": 1.0}]}
    pal["dias_cobro"] = {"etapas": [{"desde": e["desde"], "intensidad": k} for e, k in zip(E, d["cobro"])]}
    pal["dias_inventario"] = {"etapas": [{"desde": e["desde"], "intensidad": k} for e, k in zip(E, d["inventario"])]}
    s["palancas"] = pal
    _finanzas_etapas(s, d, E)
    return s


def encadenar(s27: dict, o27: dict, crec: float, o27_sin_elas: dict | None = None) -> dict:
    """EJ28 desde el cierre proyectado de EJ27: apertura = balance de jun-27, historia = los 12 meses de EJ27, venta base = la de EJ27
    sin la pérdida por elasticidad (la palanca sigue activa y la vuelve a aplicar), impuesto de EJ27 que se paga en noviembre."""
    s = copy.deepcopy(s27)
    s["ej"] = s27["ej"] + 1
    s.pop("real", None); s.pop("optimizado", None)
    s["nombre"] = s27.get("nombre", "").replace(f"EJ{s27['ej'] % 100}", f"EJ{s['ej'] % 100}")
    ob = o27_sin_elas or o27
    df = ob["resultados"]
    vt = df[df.linea == "Ventas"].groupby(["entidad", "detalle"]).usd.sum()
    for e, ne in s["negocios"].items():
        for r, rr in ne["rubros"].items():
            rr["venta"] = round(float(vt.get((e, r), rr["venta"] * (1 + rr.get("crecimiento", 0))))) if (e, r) in vt.index else \
                round(rr["venta"] * (1 + rr.get("crecimiento", 0)))
            rr["crecimiento"] = crec
            rr.pop("venta_mensual", None)
    s["historia"] = {"ventas": {e: [round(float(x)) for x in o27["ventas_ent"][e]] for e in s["negocios"]},
                     "costo_insumos": [round(float(-sum(o27["costo_ent"][e][i] for e in o27["costo_ent"] if e != "Granos"))) for i in range(12)],
                     "costo_total": [round(float(-sum(o27["costo_ent"][e][i] for e in o27["costo_ent"]))) for i in range(12)]}
    B = o27["balance"].iloc[-1]
    s["apertura"] = {k: round(float(B[k])) for k in C.ACTIVO + C.PASIVO + ["Patrimonio neto"]}
    s["apertura_mes"] = o27["meses"][-1]
    fin = s["finanzas"]
    fin["impuesto_pago_mes"] = f"{s27['ej']}-11"
    fin["impuesto_a_pagar"] = round(float(max(-o27["er"]["Impuesto a las ganancias"].sum(), 0)))
    for es in s.get("estructura", {}).values():
        for dd in es.get("dotacion", []):
            if dd.get("personas_mensual"):
                ult = [x for x in dd["personas_mensual"] if x is not None]
                if ult:
                    dd["personas"] = ult[-1]
                dd.pop("personas_mensual", None)
        for l in es.get("lineas", []):
            l.pop("mensual", None); l.pop("pct_mensual", None)
    return s


def correr(base: dict, d: dict, E: list, escenario: str = "central", detalle: bool = True) -> tuple:
    s27 = aplicar(base, d, E); s27["escenario"] = escenario
    o27 = motor.calcular(s27, detalle=True)
    o27b = motor.calcular({**s27, "elasticidad_cobro": 0.0}, detalle=True)
    s28 = encadenar(s27, o27, d["crec28"], o27b); s28["escenario"] = escenario
    _finanzas_etapas(s28, d, E)
    o28 = motor.calcular(s28, detalle=detalle)
    return s27, o27, s28, o28


# ---------------------------------------------------------------- triángulo mes a mes
def serie(o27: dict, o28: dict, X: dict | None = None) -> pd.DataFrame:
    """Estados e indicadores de jul-26 a jun-28 (con los 12 meses reales de EJ26 delante para las sumas móviles)."""
    E = pd.concat([o27["er"], o28["er"]]) if "er" in o28 else o27["er"]
    B = pd.concat([o27["balance"], o28["balance"]])
    if X is not None:
        pre = [m for m in C.meses_ej(o27["meses"][0][:4] and int(o27["meses"][-1][:4])) if m < o27["meses"][0]]
        pre = [m for m in X["er"].index if m < o27["meses"][0]][-12:]
        E = pd.concat([X["er"].reindex(pre).reindex(columns=E.columns).fillna(0.0), E])
    T = pd.DataFrame(index=B.index)
    r12 = lambda c: E[c].rolling(12, min_periods=12).sum().reindex(B.index)
    V, EBIT, EBITDA = r12("Ventas"), r12("EBIT"), r12("EBITDA")
    EGR = -(r12("Costo de ventas") + r12("Estructura"))
    CV12 = pd.concat([X["balance"]["Créditos por ventas"].reindex([m for m in X["balance"].index if m < B.index[0]][-11:]) if X is not None else pd.Series(dtype=float),
                      B["Créditos por ventas"]]).rolling(12, min_periods=1).mean().reindex(B.index)
    AC = B.Disponibilidades + B["Créditos por ventas"] + B["Otros créditos"] + B["Bienes de cambio"]
    PC = B.Pasivo
    A = B.Activo
    T["liq"] = AC / PC
    T["acida"] = (AC - B["Bienes de cambio"]) / PC
    T["caja_dias"] = B.Disponibilidades / (EGR / 365)
    T["ebit_pct"] = EBIT / V
    T["pn_activo"] = B["Patrimonio neto"] / A
    T["prov_activo"] = B["Deudas comerciales"] / A
    T["deuda_ebitda"] = (B["Deudas financieras"] / EBITDA).where(EBITDA > 0)
    import altman as AL                     # fórmula única (revisión 30/11/2026, punto 4); créditos no corrientes fijos al último cierre
    T["z2"] = AL.z_vector(A, PC, B["Patrimonio neto"], B["Bienes de uso netos"] + B["Inversiones"] + AL.creditos_no_corrientes() * 1e6, EBIT)
    T["dso"] = CV12 / V * 365
    eva = pd.Series(np.r_[o27["eva"], o28["eva"]], index=B.index)
    nop = pd.Series(np.r_[o27["nopat"], o28["nopat"]], index=B.index) if "nopat" in o28 else None
    cap = pd.Series(np.r_[o27["capital"], o28["capital"]], index=B.index)
    w = pd.Series(np.r_[o27["wacc_mes"], o28["wacc_mes"]], index=B.index)
    T["eva"] = eva
    T["eva12"] = eva.rolling(12, min_periods=12).sum()
    if nop is not None:
        T["roic12"] = nop.rolling(12, min_periods=12).sum() / cap.rolling(12, min_periods=12).mean()
        T["spread"] = T.roic12 - w
    T["ventas"] = E.Ventas.reindex(B.index); T["ebit"] = E.EBIT.reindex(B.index); T["ebitda"] = E.EBITDA.reindex(B.index)
    for c in ["Disponibilidades", "Créditos por ventas", "Bienes de cambio", "Deudas comerciales", "Deudas financieras", "Patrimonio neto", "Activo"]:
        T[c] = B[c]
    T["capital"] = cap; T["wacc"] = w
    return T


def objetivos(T0: pd.Series, E: list) -> dict:
    """Objetivo de cada indicador al cierre de cada etapa: alerta → mitad de camino → meta, sin empeorar lo que ya está mejor."""
    out = {}
    for i in LIQ + SOL:
        sen, meta, cerca = _meta(i)
        act = T0.get(i)
        obj = [cerca, (cerca + meta) / 2, meta]
        if act is not None and act == act:
            obj = [max(o, min(act, meta)) if sen == ">=" else min(o, max(act, meta)) for o in obj]
        out[i] = {"sentido": sen, "meta": meta, "alerta": cerca, "actual": act, "etapas": obj}
    return out


# ---------------------------------------------------------------- evaluación y búsqueda
def evaluar(base: dict, d: dict, E: list, OBJ: dict, X=None, relajar: tuple = (), escala: float = 1.0) -> dict:
    s27, o27, s28, o28 = correr(base, d, E, "central", detalle=True)
    _, p27, _, p28 = correr(base, d, E, "p10", detalle=True)
    T = serie(o27, o28, X)
    linea = s27["finanzas"]["linea"]
    dmax_c = max(o27["deuda"].max(), o28["deuda"].max())
    dmax_p = max(p27["deuda"].max(), p28["deuda"].max())
    i0 = list(T.index).index(E[0]["desde"])
    eva = float(T.eva.iloc[i0:].sum())
    # la caja por encima del mínimo rinde la tasa de colocación y los socios le piden el WACC: ése es el precio de la liquidez
    exc = (T.Disponibilidades - s27["finanzas"]["caja_minima"]).clip(lower=0)
    cargo_caja = float((exc * (T.wacc - TASA_CAJA) / 12).iloc[i0:].sum())
    div = float(sum(s27["finanzas"]["dividendos_mensual"]) + sum(s28["finanzas"]["dividendos_mensual"]))
    brechas = []
    for k, e in enumerate(E):
        m = e["hasta"]
        for i, ob in OBJ.items():
            fam = "liquidez" if i in LIQ else "solvencia"
            if fam in relajar:
                continue
            v = T.at[m, i]
            meta = ob["actual"] + (ob["etapas"][k] - ob["actual"]) * escala if ob["actual"] == ob["actual"] and ob["actual"] is not None else ob["etapas"][k]
            if v != v or v is None:
                gap = 1.0 if i != "deuda_ebitda" else 0.0
            else:
                gap = max(0.0, (meta - v) if ob["sentido"] == ">=" else (v - meta))
            norm = abs(ob["meta"] - ob["alerta"]) or 1.0
            if gap > 1e-9:
                brechas.append({"etapa": e["id"], "id": i, "familia": fam, "valor": None if v != v else float(v), "objetivo": float(meta), "brecha": gap / norm})
        if "liquidez" not in relajar:
            ms = [mm for mm in T.index if (mm >= e["desde"]) and mm <= m]
            dc = float(T.loc[ms, "Deudas financieras"].max())
            if dc > 0.85 * linea * (escala if escala < 1 else 1) + (1 - escala) * 2 * linea:
                brechas.append({"etapa": e["id"], "id": "uso_linea", "familia": "liquidez", "valor": dc / linea, "objetivo": 0.85, "brecha": (dc - 0.85 * linea) / (0.15 * linea)})
    if "liquidez" not in relajar and dmax_p > linea * (1 + (1 - escala) * 2):
        brechas.append({"etapa": "todas", "id": "linea_p10", "familia": "liquidez", "valor": dmax_p / linea, "objetivo": 1.0, "brecha": (dmax_p - linea) / (0.15 * linea)})
    pen = sum(b["brecha"] for b in brechas)
    return {"score": eva - cargo_caja - PENAL * pen, "eva": eva, "cargo_caja": cargo_caja, "valor": eva - cargo_caja, "dividendos": div, "brechas": brechas, "deuda_max": dmax_c, "deuda_max_p10": dmax_p, "T": T,
            "s27": s27, "s28": s28, "o27": o27, "o28": o28}


def inicial() -> dict:
    return {"cobro": [0, 0, 0], "inventario": [0, 0, 0], "prov": [0, 0, 0], "div": [0, 0, 0], "crec28": 0.042, "libres": True, "prima": True}


def optimizar(base: dict, X=None, relajar: tuple = (), escala: float = 1.0, d0: dict | None = None, pasadas: int = 4, log=None) -> dict:
    E = etapas(base)
    r0 = evaluar(base, inicial(), E, {}, X)
    i0 = list(r0["T"].index).index(E[0]["desde"]) - 1
    OBJ = objetivos(r0["T"].iloc[i0], E)
    d = copy.deepcopy(d0 or inicial())
    best = evaluar(base, d, E, OBJ, X, relajar, escala)
    n = 1
    for _ in range(pasadas):
        mejoro = False
        for var in ("cobro", "inventario", "prov", "div"):
            for k in range(3):
                for val in GRILLA[var]:
                    if val == d[var][k]:
                        continue
                    c = copy.deepcopy(d); c[var][k] = val
                    if var in ("cobro", "inventario"):
                        if k > 0 and val < c[var][k - 1]:
                            continue      # el plan es progresivo: una etapa no deshace lo que logró la anterior
                        for j in range(k + 1, 3):
                            c[var][j] = max(c[var][j], val)
                    r = evaluar(base, c, E, OBJ, X, relajar, escala); n += 1
                    if r["score"] > best["score"] + 1e3:
                        d, best, mejoro = c, r, True
        for val in GRILLA["crec28"]:
            if val == d["crec28"]:
                continue
            c = copy.deepcopy(d); c["crec28"] = val
            r = evaluar(base, c, E, OBJ, X, relajar, escala); n += 1
            if r["score"] > best["score"] + 1e3:
                d, best, mejoro = c, r, True
        if log:
            log(f"pasada: EVA {best['eva'] / 1e6:.2f} M, caja ociosa {best['cargo_caja'] / 1e6:.2f} M, brechas {len(best['brechas'])}, {n} evaluaciones, {d}")
        if not mejoro:
            break
    best.update(decision=d, objetivos=OBJ, etapas=E, evaluaciones=n, sin_plan=r0)
    return best
