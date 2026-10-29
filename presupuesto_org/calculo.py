"""Cálculo del presupuesto por organigrama: de la partida mínima (cliente × rubro × mes o cuenta × mes) al estado de
resultados contable de la empresa, pasando por cada persona del organigrama.

Partida = la unidad mínima que alguien presupuesta y que después se controla contra lo real con la misma clave:
  cliente   (cliente, rubro, plaza)            → Ventas y Costo de ventas; su dueño es el RTAC que le vende
  nuevos    (vendedor, plaza, rubro)           → clientes que empezaron a comprar en 2026/27
  cuenta    (entidad, cuenta contable, línea)  → todo lo demás del estado de resultados; su dueño es el responsable de la entidad
  hallazgo  (hallazgo, entidad)                → efecto de un hallazgo de la consultoría que no vive dentro de otra partida
  impuesto                                     → impuesto a las ganancias del ejercicio (35 % del resultado, menos planificación)
Cada partida guarda su base (2025/26 mes a mes y lo real de 2026/27 hasta el último cierre) y sus impulsores (ritmo, margen,
plazo, grado). Los ajustes de cada responsable se guardan aparte y se aplican encima: la base no se pisa nunca.
Signo de resultado: + ingreso, − gasto (igual que base.resultados()).
"""
from __future__ import annotations

import math
import re
import unicodedata

import numpy as np
import pandas as pd

import config as C

from . import reglas as RG

LINEAS = ["Ventas", "Costo de ventas", "Bonificaciones y recuperos", "Otros ingresos operativos", "Gastos: fijo",
          "Gastos: semifijo y no recurrente", "Gastos: variable", "Amortizaciones", "Resultados financieros", "Impuesto a las ganancias"]
CAPA_LINEA = {"GF": "Gastos: fijo", "GO": "Gastos: semifijo y no recurrente", "GV": "Gastos: variable", "CI": "Otros ingresos operativos",
              "OI": "Otros ingresos operativos", "AM": "Amortizaciones"}
VARIABLES = ("GV", "OI")
CRECIMIENTO_CONSULTORIA = 0.042


def norm(s) -> str:
    return unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower().strip()


def derivadas(L: dict) -> dict:
    """Agrega al dict de líneas (arrays de 12) los subtotales del estado de resultados contable."""
    z = np.zeros(12)
    g = lambda k: L.get(k, z)
    out = {k: g(k) for k in LINEAS}
    out["Margen bruto"] = g("Ventas") + g("Costo de ventas")
    out["Estructura"] = g("Gastos: fijo") + g("Gastos: semifijo y no recurrente") + g("Gastos: variable")
    out["EBITDA"] = out["Margen bruto"] + g("Bonificaciones y recuperos") + g("Otros ingresos operativos") + out["Estructura"]
    out["EBIT"] = out["EBITDA"] + g("Amortizaciones")
    out["Resultado antes de impuestos"] = out["EBIT"] + g("Resultados financieros")
    out["Resultado neto"] = out["Resultado antes de impuestos"] + g("Impuesto a las ganancias")
    out["Sueldos y cargas"] = g("_sueldos")
    return out


ORDEN = ["Ventas", "Costo de ventas", "Margen bruto", "Bonificaciones y recuperos", "Otros ingresos operativos", "Gastos: fijo",
         "Gastos: semifijo y no recurrente", "Gastos: variable", "Estructura", "EBITDA", "Amortizaciones", "EBIT",
         "Resultados financieros", "Resultado antes de impuestos", "Impuesto a las ganancias", "Resultado neto", "Sueldos y cargas"]


# ===================================================================================== responsables y vendedores
def responsables(ps: list[dict], override: dict) -> dict:
    """entidad → persona responsable (override de pantalla > regla > primera persona de mayor nivel de la entidad > director)."""
    act = {p["id"]: p for p in ps if not p.get("vacante")}
    out = {}
    ents = set(RG.RESPONSABLE_ENTIDAD) | set(C.ENTIDADES) | {"Corporativo"}
    for e in ents:
        pid = override.get(e) or RG.RESPONSABLE_ENTIDAD.get(e)
        if pid not in act:
            cand = sorted([p for p in act.values() if p.get("entidad") == e], key=lambda p: (p["nivel"], p["nombre"]))
            pid = cand[0]["id"] if cand else next((p["id"] for p in act.values() if p["nivel"] == 2), None)
        out[e] = pid
    return out


def vendedores_a_personas(R: dict, ps: list[dict], asignado: dict) -> dict:
    """IdVendedor del ERP → persona del organigrama: primero la asignación hecha en pantalla, después por nombre
    (las palabras del nombre de la persona contenidas en la descripción del vendedor del ERP)."""
    out = {int(k): v for k, v in asignado.items()}
    V = R.get("vendedores_nom")
    if V is None or not len(V):
        return out
    pal = [(p["id"], set(norm(p["nombre"]).replace(",", " ").split())) for p in ps if not p.get("vacante")]
    for r in V.itertuples(index=False):
        vid = int(r.vend)
        if vid in out:
            continue
        d = set(re.sub(r"[^a-z ]", " ", norm(r.nombre)).split())
        hits = [pid for pid, w in pal if len(w) >= 2 and w <= d]
        if len(hits) == 1:
            out[vid] = hits[0]
    return out


def _rec_actual(plazo: float, tabla) -> float:
    xs, ys = zip(*tabla)
    return float(np.interp(min(plazo, xs[-1]), xs, ys))


def ramp(meses: list[str], desde: str, plazo: int, intensidad: float = 1.0) -> np.ndarray:
    i0 = meses.index(desde) if desde in meses else (0 if desde < meses[0] else len(meses))
    t = np.arange(len(meses)) - i0 + 1
    return intensidad * np.clip(t / max(1, plazo), 0, 1)


# ===================================================================================== propuesta inicial
def generar(X: dict, R: dict, ps: list[dict], grados: dict, resp_override: dict, vend_asig: dict) -> dict:
    """Arma la propuesta de la reformulación EJ27: lo real hasta el último cierre y, desde el mes siguiente, la base de
    2025/26 al ritmo de 2026/27 con los hallazgos. Devuelve {meta, partidas}."""
    M = C.meses_ej(RG.EJ)
    M26 = C.meses_ej(RG.EJ - 1)
    cp = X["cerrado"]
    ir = [i for i, m in enumerate(M) if m <= cp]
    ib = [i for i, m in enumerate(M) if m > cp]
    resp = responsables(ps, resp_override)
    v2p = vendedores_a_personas(R, ps, vend_asig)
    partidas = []

    # ---------------- 1) clientes × rubro × plaza
    VC = R.get("ventas_cliente")
    if VC is None or not len(VC):
        raise RuntimeError("Falta la venta por cliente en la foto de lo real: tocá «Actualizar» en Presupuesto.")
    V = VC.copy()
    V["ent"] = V.suc.map(C.S2P)
    V = V[V.ent.notna() & V.rub.isin([1, 2, 3, 4]) & V.ym.isin(M + M26)]
    V["rubro"] = V.rub.map(C.RUBROS)
    pos = {m: i for i, m in enumerate(M)}
    pos26 = {m: i for i, m in enumerate(M26)}
    V["i"] = V.ym.map(lambda m: pos.get(m, pos26.get(m)))
    V["ej"] = np.where(V.ym.isin(M), 27, 26)
    noms = {}
    if R.get("clientes_nom") is not None and len(R["clientes_nom"]):
        noms = {int(r.cli): str(r.nombre).strip() for r in R["clientes_nom"].itertuples(index=False)}
    # vendedor de cada cliente: el que más le vendió en 2026/27; si no le compró, el de 2025/26
    vv = V.groupby(["cli", "ej", "vend"]).usd.sum().reset_index().sort_values(["cli", "ej", "usd"], ascending=[True, False, False])
    vend_cli = vv.drop_duplicates("cli").set_index("cli").vend.to_dict()
    # ritmo de cada plaza: venta total 2026/27 hasta el cierre contra los mismos meses de 2025/26 (clientes que siguen + nuevos),
    # a mitad de camino con el crecimiento de la consultoría. El total de la plaza se reparte después entre clientes y nuevos.
    ytd = V[V.i.isin(ir)].groupby(["ent", "ej"]).usd.sum().unstack().fillna(0.0)
    resto26 = V[(V.ej == 26) & V.i.isin(ib)].groupby("ent").usd.sum()
    ritmo = {}
    for e in C.PLAZAS:
        a27, a26 = (ytd.loc[e, 27] if 27 in ytd and e in ytd.index else 0.0), (ytd.loc[e, 26] if 26 in ytd and e in ytd.index else 0.0)
        r = float(np.clip(a27 / a26, 0.8, 1.2)) if a26 > 50_000 else 1.0
        ritmo[e] = {"real": round(a27 / a26, 4) if a26 else None, "g": round(0.5 * r + 0.5 * (1 + CRECIMIENTO_CONSULTORIA), 4),
                    "resto26": float(resto26.get(e, 0.0))}
    # margen de referencia por plaza y rubro (2025/26)
    pr = V[V.ej == 26].groupby(["ent", "rubro"])[["usd", "costo"]].sum()
    mb_pr = {k: float(np.clip(1 - r.costo / r.usd, -0.05, 0.35)) if r.usd > 0 else 0.08 for k, r in pr.iterrows()}
    # estacionalidad de la plaza × rubro (2025/26)
    est = V[V.ej == 26].groupby(["ent", "rubro", "i"]).usd.sum()
    tasas = {int(k): v for k, v in grados["tasas_grado"].items()}
    tabla_rec = grados["recargo_actual"]
    G = grados["clientes"]
    k = ["cli", "rubro", "ent"]
    A = V.groupby(k + ["ej", "i"])[["usd", "costo", "pl"]].sum()
    tot = V.groupby(k + ["ej"])[["usd", "costo", "pl"]].sum()
    claves = sorted(set((c, r, e) for c, r, e, _ in tot.index))
    nuevos = {}
    for (c, r, e) in claves:
        t26 = tot.loc[(c, r, e, 26)] if (c, r, e, 26) in tot.index else None
        t27 = tot.loc[(c, r, e, 27)] if (c, r, e, 27) in tot.index else None
        v26, c26, v27, c27 = (np.zeros(12) for _ in range(4))
        for ej, vv_, cc_ in ((26, v26, c26), (27, v27, c27)):
            if (c, r, e, ej) in tot.index:
                sub = A.loc[(c, r, e, ej)]
                for i, row in sub.iterrows():
                    vv_[int(i)] += row.usd; cc_[int(i)] += row.costo
        vend = int(vend_cli.get(c, 0))
        if t26 is None or t26.usd <= 0:            # cliente nuevo en 2026/27: va a la partida de nuevos de su vendedor
            kk = (vend, e, r)
            n = nuevos.setdefault(kk, {"v27": np.zeros(12), "c27": np.zeros(12), "clientes": 0})
            n["v27"] += v27; n["c27"] += c27; n["clientes"] += 1
            continue
        plazo = float(t26.pl / t26.usd) if t26.usd > 0 else 0.0
        if v26.sum() >= 20_000 and c26.sum() > 0:
            mb = float(np.clip(1 - c26.sum() / v26.sum(), -0.05, 0.35))
        else:
            mb = mb_pr.get((e, r), 0.08)
        gr = G.get(str(int(c)))
        g = gr["g"] if gr else None
        inc = max(0.0, tasas[g] * (min(plazo, 365) - 15) / 365 - _rec_actual(plazo, tabla_rec)) if g in (1, 2, 3, 4) else 0.0
        partidas.append({
            "id": f"c:{int(c)}:{r}:{e}", "tipo": "cliente", "nodo": f"v:{vend}", "vendedor": vend, "entidad": e, "rubro": r,
            "cliente": int(c), "detalle": noms.get(int(c)) or f"Cliente {int(c)}",
            "base": {"v26": v26.round(2).tolist(), "c26": c26.round(2).tolist(), "v27": v27.round(2).tolist(), "c27": c27.round(2).tolist()},
            "drv": {"g": ritmo[e]["g"], "mb": round(mb, 4), "plazo": round(plazo, 1), "grado": g, "pd": gr["pd"] if gr else None,
                    "tasa": tasas.get(g) if g else None, "inc": round(inc, 5), "cat": gr["cat"] if gr else None}})
    for (vend, e, r), n in nuevos.items():
        s = np.array([est.get((e, r, i), 0.0) for i in range(12)])
        sy = s[ir].sum()
        f = (n["v27"][ir].sum() / sy) if sy > 0 else 0.0
        mb = mb_pr.get((e, r), 0.08)
        partidas.append({
            "id": f"n:{vend}:{e}:{r}", "tipo": "nuevos", "nodo": f"v:{vend}", "vendedor": vend, "entidad": e, "rubro": r,
            "detalle": f"Clientes nuevos 2026/27 ({n['clientes']})",
            "base": {"v26": (s * f).round(2).tolist(), "c26": (-(s * f) * (1 - mb)).round(2).tolist(),
                     "v27": n["v27"].round(2).tolist(), "c27": n["c27"].round(2).tolist()},
            "drv": {"g": 1.0, "mb": round(mb, 4), "plazo": 0, "grado": None, "inc": 0.0, "clientes": n["clientes"]}})

    # reparto del total de cada plaza: los nuevos (hasta 35 % del total) y el resto a los clientes que ya compraban
    for e, rr in ritmo.items():
        T = rr["resto26"] * rr["g"]
        nuev = [p for p in partidas if p["tipo"] == "nuevos" and p["entidad"] == e]
        N = sum(np.array(p["base"]["v26"])[ib].sum() for p in nuev)
        if N > 0.35 * T and N > 0:
            k_ = 0.35 * T / N
            for p in nuev:
                p["base"]["v26"] = (np.array(p["base"]["v26"]) * k_).round(2).tolist(); p["base"]["c26"] = (np.array(p["base"]["c26"]) * k_).round(2).tolist()
                p["drv"]["tope"] = round(k_, 3)
            N = 0.35 * T
        gc = (T - N) / rr["resto26"] if rr["resto26"] > 0 else rr["g"]
        rr["g_clientes"] = round(gc, 4); rr["nuevos"] = round(N); rr["total"] = round(T)
        for p in partidas:
            if p["tipo"] == "cliente" and p["entidad"] == e:
                p["drv"]["g"] = round(gc, 4)
    # ---------------- 2) cuentas contables por entidad
    df = X["resultados"]
    df = df[df.ym.isin(M + M26)].copy()
    plaza_fact = df.entidad.isin(list(C.PLAZAS)) & df.linea.isin(["Ventas", "Costo de ventas"])
    df = df[~plaza_fact]
    df["i"] = df.ym.map(lambda m: pos.get(m, pos26.get(m)))
    df["ej2"] = np.where(df.ym.isin(M), 27, 26)
    df["cuenta"] = df.cuenta.fillna("")
    df["capa"] = df.capa.fillna("")

    def linea_er(linea, capa):
        if linea == "Gastos":
            return CAPA_LINEA.get(capa)
        return linea
    df["ler"] = [linea_er(l, c) for l, c in zip(df.linea, df.capa)]
    df = df[df.ler.notna()]
    # factores de nivel: fijo por entidad (ritmo real del gasto), variable con la venta
    fij = df[(df.ler.isin(["Gastos: fijo", "Gastos: semifijo y no recurrente", "Amortizaciones"]) | df.sueldo) & df.i.isin(ir)]
    fy = fij.groupby(["entidad", "ej2"]).usd.sum().unstack().fillna(0.0)
    f_fijo = {}
    for e in fy.index:
        a27, a26 = fy.loc[e].get(27, 0.0), fy.loc[e].get(26, 0.0)
        f_fijo[e] = float(np.clip(a27 / a26, 0.8, 1.3)) if abs(a26) > 5_000 and a27 * a26 > 0 else 1.0
    # venta presupuestada de insumos por plaza (para gastos variables y bonificaciones): sale de las partidas de clientes
    vb = {}
    for p in partidas:
        g = p["drv"]["g"]
        v = np.array(p["base"]["v26"]) * g
        vb[p["entidad"]] = vb.get(p["entidad"], 0.0) + v[ib].sum()
    v26e = V[(V.ej == 26) & V.i.isin(ib)].groupby("ent").usd.sum().to_dict()
    f_vta = {e: (vb.get(e, 0.0) / v26e[e]) if v26e.get(e) else 1.0 for e in C.PLAZAS}
    f_emp = sum(vb.values()) / max(1.0, sum(v26e.values()))
    neg = df[df.entidad.isin(["Combustibles", "Granos"]) & (df.ler == "Ventas") & df.i.isin(ir)].groupby(["entidad", "ej2"]).usd.sum().unstack().fillna(0.0)
    for e in ("Combustibles", "Granos"):
        if e in neg.index and neg.loc[e].get(26, 0) > 0:
            f_vta[e] = 0.5 * float(np.clip(neg.loc[e].get(27, 0) / neg.loc[e][26], 0.8, 1.2)) + 0.5
        else:
            f_vta[e] = 1.0
    claves = ["entidad", "ler", "capa", "cuenta", "detalle", "sueldo"]
    agg = df.groupby(claves + ["ej2", "i"]).usd.sum()
    for key, sub in df.groupby(claves):
        e, ler, capa, cta, det, sue = key
        if ler == "Impuesto a las ganancias":
            continue
        v26, v27 = np.zeros(12), np.zeros(12)
        for (ej2, i), x in agg.loc[key].items():
            (v27 if ej2 == 27 else v26)[int(i)] += x
        if not v26.any() and not v27.any():
            continue
        es_bonif = ler == "Bonificaciones y recuperos" and str(det).startswith("Bonificaciones de proveedores")
        fx = ler == "Resultados financieros" and any(w in str(det).upper() for w in RG.FX_PALABRAS)
        if e == "Diferencia de costo contable":
            regla, f = "cero", 0.0
        elif fx:
            regla, f = "fx", 1.0
        elif ler in ("Ventas", "Costo de ventas") or capa in VARIABLES or es_bonif or ler == "Bonificaciones y recuperos":
            regla, f = "venta", f_vta.get(e, f_emp)
        elif ler == "Resultados financieros":
            regla, f = "nivel", 1.0
        else:
            regla, f = "fijo", f_fijo.get(e, 1.0)
        dueño = resp["Bonificaciones"] if es_bonif else resp.get("Corporativo" if e == "Corporativo" else e)
        partidas.append({
            "id": f"k:{e}|{ler}|{cta}|{det}|{int(bool(sue))}", "tipo": "cuenta", "nodo": dueño, "entidad": e, "linea": ler,
            "cuenta": cta, "detalle": str(det), "capa": capa, "sueldo": bool(sue),
            "base": {"v26": v26.round(2).tolist(), "v27": v27.round(2).tolist()},
            "drv": {"regla": regla, "f": round(float(f), 4), "fx": fx}})

    # ---------------- 3) hallazgos con partida propia
    gfijo = df[(df.ej2 == 26) & (df.ler == "Gastos: fijo") & df.entidad.isin(list(C.AREAS))].groupby("entidad").usd.sum().abs()
    gfijo = gfijo.drop([x for x in ("Impuestos sobre ventas y débitos bancarios", "Amortizaciones centrales", "Diferencia de costo contable") if x in gfijo.index])
    g3 = df[(df.ej2 == 26) & (df.ler.isin(["Gastos: fijo", "Gastos: semifijo y no recurrente"])) & df.entidad.isin(RG.TRES_PLAZAS)].groupby("entidad").usd.sum().abs()
    for h in RG.HALLAZGOS:
        if h["como"] != "linea":
            continue
        if h.get("reparto") == "areas":
            reparto = (gfijo / gfijo.sum()).to_dict()
        elif h.get("reparto") == "plazas":
            reparto = {e: v / sum(vb.values()) for e, v in vb.items()}
        elif h.get("reparto") == "tres_plazas":
            reparto = (g3 / g3.sum()).to_dict()
        else:
            reparto = {h["entidad"]: 1.0}
        for e, w in reparto.items():
            dueño = resp.get(e) if h.get("reparto") else h["responsable"]
            partidas.append({"id": f"h:{h['id']}:{e}", "tipo": "hallazgo", "nodo": dueño, "entidad": e, "linea": h["linea"], "hallazgo": h["id"],
                             "detalle": h["titulo"] + (f" · {e}" if h.get("reparto") else ""), "base": {}, "drv": {"peso": round(float(w), 5)}})
    # ---------------- 4) impuesto a las ganancias
    ig = X["resultados"]
    ig27 = ig[(ig.linea == "Impuesto a las ganancias") & ig.ym.isin(M)].groupby("ym").usd.sum()
    ig26 = ig[(ig.linea == "Impuesto a las ganancias") & ig.ym.isin(M26)].groupby("ym").usd.sum()
    partidas.append({"id": "t:impuesto", "tipo": "impuesto", "nodo": resp["Impuesto"], "entidad": "Corporativo", "linea": "Impuesto a las ganancias",
                     "detalle": "Impuesto a las ganancias del ejercicio (35 %)",
                     "base": {"v27": [float(ig27.get(m, 0.0)) for m in M], "v26": [float(ig26.get(m, 0.0)) for m in M26]}, "drv": {"tasa": 0.35}})
    meta = {"ej": RG.EJ, "ciclo": RG.CICLO, "meses": M, "cerrado": cp, "real": [M[i] for i in ir], "ppto": [M[i] for i in ib],
            "ritmo_plazas": ritmo, "f_fijo": f_fijo, "f_vta": f_vta, "f_emp": f_emp, "vend_persona": {str(k): v for k, v in v2p.items()},
            "responsables": resp, "foto": X.get("generado")}
    return {"meta": meta, "partidas": partidas}


# ===================================================================================== valores de cada partida
def valores(p: dict, meta: dict, aj: dict, hcfg: dict) -> dict:
    """Líneas del estado de resultados de una partida (arrays de 12): real hasta el cierre de la propuesta, presupuesto después.
    aj = ajustes del responsable sobre esta partida; hcfg = intensidad y mes de inicio de cada hallazgo."""
    M = meta["meses"]
    nr = len(meta["real"])
    b = np.arange(12) >= nr
    out = {}
    t = p["tipo"]
    if t in ("cliente", "nuevos"):
        B = p["base"]; d = {**p["drv"], **{k: v for k, v in aj.items() if k in ("mb", "plazo")}}
        vol = float(aj.get("vol", 1.0))
        if aj.get("baja"):
            vol = 0.0
        v26 = np.array(B["v26"])
        if d.get("s") and d.get("alfa"):     # estacionalidad: mezcla del año del cliente con el perfil de varios años de su plaza × rubro
            s = np.array(d["s"]) * b
            if s.sum() > 0:
                v26 = np.where(b, (1 - d["alfa"]) * v26 + d["alfa"] * v26[b].sum() * s / s.sum(), v26)
        vbase = v26 * d["g"] * vol
        man = np.zeros(12, dtype=bool)
        if aj.get("meses") and len(aj["meses"]) == 12:     # el responsable escribió la venta total del mes (con el recargo)
            man = np.array([x is not None for x in aj["meses"]])
            vbase = np.array([float(x) if x is not None else vbase[i] for i, x in enumerate(aj["meses"])])
        # hallazgo grado 5: sin crédito sin garantía
        h5 = hcfg.get("grado5", {})
        if p["drv"].get("grado") == 5 and t == "cliente":
            vbase = vbase * (1 - 0.30 * ramp(M, h5.get("desde", RG.INICIO_PALANCAS), 1, h5.get("intensidad", 1.0)))
        hp = hcfg.get("precio_plazo", {})
        inc = d.get("inc", 0.0)
        if "plazo" in aj and d.get("tasa"):
            inc = max(0.0, d["tasa"] * (min(float(aj["plazo"]), 365) - 15) / 365 - _rec_actual(float(aj["plazo"]), meta.get("tabla_rec", [[0, 0], [90, 0], [141, 0.0331], [231, 0.0513], [365, 0.0577]])))
        rr = inc * ramp(M, hp.get("desde", RG.INICIO_PALANCAS), 2, hp.get("intensidad", 1.0))
        vbase = np.where(man, vbase / (1 + rr), vbase)
        rec = vbase * rr
        venta = np.where(b, vbase + rec, np.array(B["v27"]))
        costo = np.where(b, -vbase * (1 - d["mb"]), -np.array(B["c27"]))
        out = {"Ventas": venta, "Costo de ventas": costo, "_recargo": np.where(b, rec, 0.0),
               "_grado5": np.where(b, (v26 * d["g"] * vol - vbase) * d["mb"], 0.0) if p["drv"].get("grado") == 5 else np.zeros(12)}
    elif t == "cuenta":
        B = p["base"]; d = p["drv"]
        v26 = np.array(B["v26"])
        if d["regla"] == "cero":
            pb = np.zeros(12)
        elif d["regla"] == "fx":
            pb = v26 * hcfg.get("fx", {}).get("intensidad", 0.5)
        else:
            pb = v26 * d["f"] * np.array(d.get("m") or np.ones(12))   # m: tipo de cambio real y nivel estimados (estimacion.py)
        if "anual" in aj and aj["anual"] is not None:            # total de los meses presupuestados, repartido como la base
            tot_b = pb[b].sum()
            pb = pb * (float(aj["anual"]) / tot_b) if abs(tot_b) > 1 else np.where(b, float(aj["anual"]) / max(1, b.sum()), 0.0)
        if aj.get("meses") and len(aj["meses"]) == 12:
            pb = np.array([float(x) if x is not None else pb[i] for i, x in enumerate(aj["meses"])])
        out = {p["linea"]: np.where(b, pb, np.array(B["v27"]))}
        if p.get("sueldo"):
            out["_sueldos"] = out[p["linea"]]
    elif t == "hallazgo":
        h = next(x for x in RG.HALLAZGOS if x["id"] == p["hallazgo"])
        c = hcfg.get(h["id"], {})
        k = c.get("intensidad", 1.0)
        if h.get("una_vez"):
            v = np.array([h["efecto"] * k if m == c.get("desde", h.get("mes")) else 0.0 for m in M])
        elif h["id"] == "fideicomiso":
            v = np.array([(h["efecto"] / 12 * k if m >= c.get("desde", h["mes"]) else 0.0) + (h["setup"] * k if m == h["setup_mes"] else 0.0) for m in M])
        else:
            v = h["efecto"] / 12 * ramp(M, c.get("desde", RG.INICIO_PALANCAS), h["plazo"], k)
        if "anual" in aj and aj["anual"] is not None and abs(v.sum()) > 1:
            v = v * float(aj["anual"]) / v.sum()
        out = {p["linea"]: np.where(b, v * p["drv"]["peso"], 0.0)}
    return out


def calcular(P: dict, ajustes: dict, hcfg: dict) -> dict:
    """Valores de todas las partidas y el impuesto del ejercicio. Devuelve {pid: {linea: array}}."""
    meta = P["meta"]
    nr = len(meta["real"]); b = np.arange(12) >= nr
    V = {}
    for p in P["partidas"]:
        if p["tipo"] == "impuesto":
            continue
        V[p["id"]] = valores(p, meta, ajustes.get(p["id"], {}), hcfg)
    # impuesto: 35 % del resultado antes de impuestos del ejercicio, menos la planificación fiscal; el saldo va al cierre (junio)
    tot = np.zeros(12)
    for v in V.values():
        for k, a in v.items():
            if not k.startswith("_") and k != "Impuesto a las ganancias":
                tot = tot + a
    fis = sum(a.sum() for pid, v in V.items() if pid.startswith("h:fiscal") for a in v.values())
    for pid in [x for x in V if x.startswith("h:fiscal")]:
        V.pop(pid)
    pt = next(p for p in P["partidas"] if p["tipo"] == "impuesto")
    real_ig = np.array(pt["base"]["v27"])
    aj = ajustes.get(pt["id"], {})
    tasa = float(aj.get("tasa", pt["drv"]["tasa"]))
    imp_total = max(0.0, tasa * tot.sum() - fis)
    resto = -imp_total - real_ig[~b].sum()
    v = np.where(b, 0.0, real_ig)
    v[11] = v[11] + resto if b[11] else v[11]
    V[pt["id"]] = {"Impuesto a las ganancias": v, "_fiscal": np.where(np.arange(12) == 11, min(fis, tasa * max(0, tot.sum())), 0.0)}
    return V
