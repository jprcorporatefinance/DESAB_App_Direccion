"""Fase 7 · presupuesto, escenarios y palancas de valor sobre el motor de tres estados (Fase 5) y los indicadores (Fase 6).

La proyección base (la de los modelos) nunca se pisa: un escenario es una LISTA DE CAMBIOS sobre la base, que se vuelve a propagar
entera por las relaciones de la Fase 5 cada vez que se pide. Así cualquier escenario se puede rehacer cuando se reentrenan los
modelos o llega un mes real nuevo.

Cambios (dict; se aplican en orden):
  · venta     {"tipo": "venta", "nodo": "Total" | "Rubro: X" | "Plaza: X" | "Plaza | Rubro", "periodo": "2027-03" | "2027-T1"
               (trimestre calendario) | "EJ27" | "todo", "modo": "pct" | "delta" | "valor", "valor": n, "reparto": "proyectado" |
               "igual" | "historia"}
               Un agregado se reparte hacia abajo (celdas plaza × rubro y meses) según la regla elegida:
                 proyectado = la parte de cada celda-mes en la proyección base de ese nodo y período (por defecto)
                 igual      = partes iguales entre las celdas-mes del nodo y período
                 historia   = la parte de cada celda en los mismos meses del año anterior (real)
               Un detalle (celda plaza × rubro) se recompone hacia arriba sumando: los totales siempre son la suma de las celdas.
  · impulsor  {"tipo": "impulsor", "impulsor": "dias_cobro" | "dias_inventario" | "dias_proveedores" (modo delta, en días) |
               "margen_bruto" (delta en puntos de margen sobre la venta) | "estructura" | "capex" (pct) | "kd" (valor anual) |
               "caja_minima" (valor USD), "periodo": ..., "modo": ..., "valor": n}
Cada impulsor tiene un RANGO FACTIBLE medido en la historia (`rangos()`); un cambio que lo excede no se bloquea, pero vuelve con aviso.

    motor_proyeccion/.venv/Scripts/python -X utf8 -m motor_proyeccion.escenarios      (prueba: base, un escenario, palancas, PVM)
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import pickle
import sqlite3

import numpy as np
import pandas as pd

from . import caja_bancos as CB
from . import compras as CO
from . import config as C
from . import estados_hist as EH
from . import estados_proy as EP
from . import indicadores as IND
from . import series

F4, F5 = C.DATOS / "fase4", C.DATOS / "fase5"
SAL = C.DATOS / "fase7"
DB = SAL / "escenarios.sqlite"
HOJA = "plaza × rubro"
CXC, BC, PRV = "Cuentas por cobrar a clientes en moneda", "Bienes de cambio", "Proveedores de bienes y servicios"
DIAS = {"dias_cobro": CXC, "dias_inventario": BC, "dias_proveedores": PRV}
EJ_FOCO = "2027-06"            # cierre del ejercicio que se informa (EJ27)
_CTX: dict | None = None


def _ej(m: str) -> int:
    return int(m[:4]) + (1 if int(m[5:7]) >= 7 else 0)


def _meses_periodo(periodo: str, meses: list[str]) -> list[str]:
    if periodo in (None, "", "todo"):
        return list(meses)
    if periodo.startswith("EJ"):
        e = 2000 + int(periodo[2:])
        return [m for m in meses if _ej(m) == e]
    if "-T" in periodo:
        a, q = periodo.split("-T")
        return [m for m in meses if m[:4] == a and (int(m[5:7]) - 1) // 3 + 1 == int(q)]
    return [m for m in meses if m == periodo]


# ------------------------------------------------------------------ contexto (se arma una vez por corrida de la Fase 5)
def _huella() -> str:
    return "|".join(str((p).stat().st_mtime_ns) for p in (F5 / "relaciones.json", F4 / "pronostico.parquet", F5 / "er_mensual.parquet"))


def contexto(rehacer: bool = False, log=print) -> dict:
    """Todo lo que no cambia entre escenarios: historia, relaciones, proyección base por celda, rangos factibles."""
    global _CTX
    SAL.mkdir(parents=True, exist_ok=True)
    pk = SAL / "contexto.pkl"
    h = _huella()
    if _CTX is not None and _CTX["huella"] == h and not rehacer:
        return _CTX
    if pk.exists() and not rehacer:
        x = pickle.loads(pk.read_bytes())
        if x.get("huella") == h:
            _CTX = x
            return x
    P = series.panel()
    hasta = P["hasta"]
    venta_ops = P["todos"]["Total"]
    H = EH.construir(hasta)
    H["_venta_ops"] = venta_ops
    Hc = CO.historia(hasta)
    H["_compras_ops"] = Hc["compra"].sum(1).reindex(venta_ops.index).fillna(0.0)
    reparto, base = EP.reparto_renglones(hasta)
    H["_venta_ins_12m"] = base["venta_insumos_12m"]
    rel = EP.relaciones(H, hasta, venta_ops, H["_compras_ops"])
    rel["reparto_renglones"] = reparto
    fc = pd.read_parquet(F4 / "pronostico.parquet")
    hojas = fc[fc.nivel == HOJA].pivot_table(index="nodo", columns="mes", values="media")
    meses = list(hojas.columns)
    tot = fc[fc.nodo == "Total"].set_index("mes")
    # real por celda (para el reparto «historia» y para PVM)
    real_hojas = pd.DataFrame({c: P["todos"][c] for c in hojas.index if c in P["todos"]}).T
    er_h = EH.totalizar_er(H["er_usd"])
    esp_h = EH.resumen_esp(H["esp_usd"])
    sec = {b: a for a, b in esp_h.columns}
    esp_h.columns = [b for a, b in esp_h.columns]
    esp_h = esp_h.T.groupby(level=0).sum().T
    ctx = {"huella": h, "hasta": hasta, "H": H, "Hc": Hc, "rel": rel, "reparto": reparto, "hojas": hojas, "meses": meses,
           "venta_ops": venta_ops, "real_hojas": real_hojas, "total_p10": tot.p10, "total_p90": tot.p90, "total_media": tot.media,
           "ov_hist": CB.otros_valores_hist(hasta), "cmin": CB.caja_minima_tesoreria(), "er_h": er_h, "esp_h": esp_h, "sec": sec,
           "amort_h": EP.amortizacion_hist().reindex(esp_h.index).fillna(0.0), "tz": IND.tasas()}
    ctx["rangos"] = _rangos(ctx)
    pk.write_bytes(pickle.dumps(ctx))
    _CTX = ctx
    log(f"contexto armado: {len(hojas)} celdas plaza × rubro, {len(meses)} meses ({meses[0]} a {meses[-1]}), datos hasta {hasta}")
    return ctx


def _rangos(ctx: dict) -> dict:
    """Rango factible de cada impulsor, medido en la historia (últimos 5 ejercicios cerrados, jul-2021 a jun-2026)."""
    hasta, H, rel = ctx["hasta"], ctx["H"], ctx["rel"]
    er, esp = ctx["er_h"].loc[:hasta], ctx["esp_h"].loc[:hasta]
    v12 = ctx["venta_ops"].rolling(12).sum()
    c12 = (-er["Costo de bienes vendidos y servicios prestados"]).rolling(12).sum()
    q12 = H["_compras_ops"].rolling(12).sum()
    base = {CXC: v12, BC: c12, PRV: q12}
    ventana = [m for m in esp.index if "2021-07" <= m <= "2026-06"]
    R = {}
    for imp, part in DIAS.items():
        d = (esp[part].abs() / base[part].reindex(esp.index) * 365).reindex(ventana)
        por_mes = d.groupby([int(m[5:7]) for m in d.index]).agg(["min", "max", "median"])
        R[imp] = {"unidad": "días", "por_mes": {int(k): {c: float(v[c]) for c in ("min", "max", "median")} for k, v in por_mes.iterrows()},
                  "fuente": f"saldo ÷ base de 12 meses × 365, mismo mes del año, {ventana[0]} a {ventana[-1]}"}
    # Margen y estructura: rango REPETIBLE (sin rentas de la macro), de la medición de lo repetible de la plataforma
    # (desab_bi/datos/costo/resultado_repetible.json). El margen del mayor y la estructura en USD corrientes llevan tenencia y
    # licuación: en EJ22–EJ26 darían +8 pp de margen y −25 % de estructura, que no son palancas sino inflación.
    rr = {a["ej"]: a for a in json.loads((C.RAIZ.parent / "desab-clarion-mcp" / "desab_bi" / "datos" / "costo" / "resultado_repetible.json")
                                       .read_text(encoding="utf-8"))["anual"] if 2022 <= a["ej"] <= 2026}
    u = max(rr)
    m_rep = {e: a["margen_reposicion_pct"] for e, a in rr.items()}
    peso_ins = rr[u]["ventas_insumos"] / rr[u]["ventas"]
    R["margen_bruto"] = {"unidad": "pp", "min": float((min(m_rep.values()) - m_rep[u]) * 100 * peso_ins),
                         "max": float((max(m_rep.values()) - m_rep[u]) * 100 * peso_ins),
                         "fuente": f"margen a reposición de insumos EJ22–EJ26 ({min(m_rep.values()):.2%} a {max(m_rep.values()):.2%}; "
                                   f"EJ{u % 100} {m_rep[u]:.2%}), llevado a la venta total con el peso de insumos ({peso_ins:.0%})"}
    e_real = {e: (a["estructura"] + (a["licuacion"] or 0.0)) / a["ventas"] for e, a in rr.items()}
    R["estructura"] = {"unidad": "pct", "min": float(min(e_real.values()) / e_real[u] - 1), "max": float(max(e_real.values()) / e_real[u] - 1),
                       "fuente": f"estructura al tipo de cambio real de EJ26 ÷ venta, EJ22–EJ26 ({min(e_real.values()):.2%} a "
                                 f"{max(e_real.values()):.2%}; EJ{u % 100} {e_real[u]:.2%}, el mejor de la serie)"}
    ofi = ctx["tz"]["oficial"]
    kds = [ofi[e]["kd"] for e in ofi if 2022 <= e <= 2026 and ofi[e].get("kd")]
    R["kd"] = {"unidad": "tasa anual", "min": float(min(kds)), "max": float(max(kds)), "fuente": "kd de la deuda bancaria EJ22–EJ26 (roic_descompuesto)"}
    p10, p90, med = ctx["total_p10"].sum(), ctx["total_p90"].sum(), ctx["total_media"].sum()
    R["venta"] = {"unidad": "pct", "min": float(p10 / med - 1), "max": float(p90 / med - 1),
                  "fuente": "banda p10–p90 del pronóstico reconciliado (Fase 4), 12 meses"}
    capex = ctx["amort_h"]                                    # referencia: inversión de 36 meses en las facturas (relaciones)
    R["capex"] = {"unidad": "pct", "min": -1.0, "max": 1.0, "fuente": f"sin rango histórico confiable: ±100 % de {rel['capex_mensual']:,.0f} USD/mes"}
    return R


# ------------------------------------------------------------------ aplicar cambios
def _aplicar_venta(L: pd.DataFrame, c: dict, ctx: dict) -> tuple[pd.DataFrame, list]:
    avisos = []
    nodo, ms = c.get("nodo", "Total"), _meses_periodo(c.get("periodo", "todo"), list(L.columns))
    if nodo == "Total":
        filas = list(L.index)
    elif nodo.startswith("Rubro: "):
        filas = [x for x in L.index if x.split(" | ")[1] == nodo[7:]]
    elif nodo.startswith("Plaza: "):
        filas = [x for x in L.index if x.split(" | ")[0] == nodo[7:]]
    else:
        filas = [nodo] if nodo in L.index else []
    if not filas or not ms:
        return L, [f"sin celdas para {nodo} en {c.get('periodo')}: cambio ignorado"]
    blk = L.loc[filas, ms]
    actual = float(blk.values.sum())
    modo, v = c.get("modo", "pct"), float(c["valor"])
    objetivo = actual * (1 + v) if modo == "pct" else actual + v if modo == "delta" else v
    regla = c.get("reparto", "proyectado")
    if regla == "igual":
        w = pd.DataFrame(1.0, index=filas, columns=ms)
    elif regla == "historia":
        ant = {m: str(pd.Period(m, "M") - 12) for m in ms}
        w = pd.DataFrame({m: ctx["real_hojas"].reindex(filas)[ant[m]] if ant[m] in ctx["real_hojas"] else 0.0 for m in ms}).fillna(0.0).clip(lower=0)
    else:
        w = blk.clip(lower=0)
    if float(w.values.sum()) <= 0:
        w = pd.DataFrame(1.0, index=filas, columns=ms)
    w = w / float(w.values.sum())
    if modo == "pct" and regla == "proyectado":
        L.loc[filas, ms] = blk * (1 + v)                          # equivale al reparto proyectado y conserva signos
    else:
        L.loc[filas, ms] = blk + (objetivo - actual) * w
    r = ctx["rangos"]["venta"]
    var_total = (objetivo - actual) / float(ctx["hojas"].values.sum())
    if nodo == "Total" and not (r["min"] <= var_total <= r["max"]):
        avisos.append(f"venta total {var_total:+.1%}: fuera de la banda p10–p90 del pronóstico ({r['min']:+.1%} a {r['max']:+.1%})")
    return L, avisos


def _aplicar_impulsor(rel: dict, c: dict, ctx: dict, meses: list[str]) -> tuple[dict, list, dict]:
    avisos, extra = [], {}
    imp, ms = c["impulsor"], _meses_periodo(c.get("periodo", "todo"), meses)
    modo, v = c.get("modo", "delta"), float(c["valor"])
    R = ctx["rangos"]
    if imp in DIAS:
        part = DIAS[imp]
        dd = rel.setdefault("dias_delta", {}).setdefault(part, {})
        for m in ms:
            base_d = ctx["rel"]["dias"][part].get(int(m[5:7]))
            nuevo_delta = v if modo == "delta" else v - base_d
            dd[m] = dd.get(m, 0.0) + nuevo_delta
            pm = R[imp]["por_mes"].get(int(m[5:7]))
            if pm and not (pm["min"] - 0.5 <= base_d + dd[m] <= pm["max"] + 0.5):
                avisos.append(f"{imp} {m}: {base_d + dd[m]:.0f} días, fuera del rango histórico de ese mes ({pm['min']:.0f} a {pm['max']:.0f})")
    elif imp == "margen_bruto":
        cm = rel.setdefault("costo_mes", {})
        for m in ms:
            base_c = cm.get(m, ctx["rel"]["costo_sobre_ventas"])
            cm[m] = base_c - v / 100 if modo == "delta" else 1 - v / 100
        delta_pp = (ctx["rel"]["costo_sobre_ventas"] - min(cm[m] for m in ms)) * 100
        if not (R["margen_bruto"]["min"] - 0.05 <= delta_pp <= R["margen_bruto"]["max"] + 0.05):
            avisos.append(f"margen bruto {delta_pp:+.2f} pp: fuera del rango histórico ({R['margen_bruto']['min']:+.2f} a {R['margen_bruto']['max']:+.2f} pp)")
    elif imp in ("estructura", "capex"):
        clave = "estructura_mult" if imp == "estructura" else "capex_mult"
        mm = rel.setdefault(clave, {})
        for m in ms:
            mm[m] = mm.get(m, 1.0) * (1 + v) if modo == "pct" else v
        r = R[imp]
        if modo == "pct" and not (r["min"] - 1e-9 <= v <= r["max"] + 1e-9):
            avisos.append(f"{imp} {v:+.1%}: fuera del rango histórico ({r['min']:+.1%} a {r['max']:+.1%})")
    elif imp == "kd":
        rel["tasa_mensual_financiera"] = v / 12
        if not (R["kd"]["min"] - 1e-9 <= v <= R["kd"]["max"] + 1e-9):
            avisos.append(f"kd {v:.2%}: fuera del rango medido EJ22–EJ26 ({R['kd']['min']:.2%} a {R['kd']['max']:.2%})")
    elif imp == "caja_minima":
        extra["caja_minima"] = v
    else:
        avisos.append(f"impulsor desconocido: {imp}")
    return rel, avisos, extra


def _ov(ctx: dict, venta_total: pd.Series) -> pd.Series:
    """Otros valores de caja (cartera, certificados, remesas): mismo mes del año anterior × crecimiento de la venta (caja_bancos)."""
    ov_h, hasta = ctx["ov_hist"], ctx["hasta"]
    venta = pd.concat([ctx["venta_ops"].loc[:hasta], venta_total])
    out = {}
    for m in venta_total.index:
        ma = str(pd.Period(m, "M") - 12)
        out[m] = float(ov_h.get(ma, ov_h.iloc[-1]) * (venta[m] / venta[ma] if venta.get(ma) else 1.0))
    return pd.Series(out)


# ------------------------------------------------------------------ propagar
def simular(cambios: list[dict] | None = None, ctx: dict | None = None, con_indicadores: bool = True) -> dict:
    """Propaga una lista de cambios por las relaciones de la Fase 5 y devuelve estados, indicadores y avisos."""
    ctx = ctx or contexto()
    from . import fase5 as F5m
    cambios = cambios or []
    L = ctx["hojas"].copy()
    rel = copy.deepcopy(ctx["rel"])
    avisos, extra = [], {}
    for c in cambios:
        if c.get("tipo") == "venta":
            L, a = _aplicar_venta(L, c, ctx)
        else:
            rel, a, e = _aplicar_impulsor(rel, c, ctx, list(L.columns))
            extra.update(e)
        avisos += a
    rub = pd.Series([x.split(" | ")[1] for x in L.index], index=L.index)
    por_rubro = L.groupby(rub).sum().T
    venta = pd.DataFrame({"granos": por_rubro.get("Granos", 0.0)}, index=L.columns)
    venta["insumos"] = L.sum().values - venta.granos.values
    venta = venta[["insumos", "granos"]]
    cp = CO.proyectar(ctx["Hc"], por_rubro).groupby("mes").compra_usd.sum().reindex(venta.index)
    cm = rel.get("costo_mes", {})
    if cm:                                                    # el costo de reposición se mueve con el costo del escenario
        f = pd.Series({m: cm.get(m, ctx["rel"]["costo_sobre_ventas"]) / ctx["rel"]["costo_sobre_ventas"] for m in venta.index})
        cp = cp * f
    ov = _ov(ctx, venta.sum(1))
    cmin = extra.get("caja_minima", ctx["cmin"])
    X = EP.proyectar(ctx["H"], rel, ctx["reparto"], venta, cp, ctx["hasta"], otros_valores=ov, minimo_disponible=cmin)
    if rel.get("dias_delta", {}).get(PRV) and cambios:
        # Más días de proveedor no son gratis: la parte con costo (φ) cobra su tasa implícita dentro del precio de compra. El costo de
        # ventas del escenario sube ip·φ/12 × Δproveedores (y baja si se pagan antes). Sin esto, la medición oficial (que suma ese
        # interés al NOPAT) premiaba estirar a los proveedores.
        B0 = base(ctx)["X"]["esp"][PRV]
        tz = ctx["tz"]["oficial"][ctx["tz"]["ultimo_ej"]]
        d_prov = (-X["esp"][PRV]) - (-B0)
        vn = X["er"]["Ventas netas de bienes y servicios"].replace(0, np.nan)
        cm = rel.setdefault("costo_mes", {})
        for m in venta.index:
            cm[m] = cm.get(m, ctx["rel"]["costo_sobre_ventas"]) + float(tz["ip"] * tz["phi"] / 12 * d_prov.get(m, 0.0) / vn.get(m, np.nan) if vn.get(m) else 0.0)
        X = EP.proyectar(ctx["H"], rel, ctx["reparto"], venta, cp, ctx["hasta"], otros_valores=ov, minimo_disponible=cmin)
    out = {"cambios": cambios, "avisos": avisos, "X": X, "hojas": L, "venta": venta, "compras": cp, "rel": rel}
    if not con_indicadores:
        return out
    er_h, esp_h = ctx["er_h"], ctx["esp_h"]
    ER = pd.concat([er_h.assign(tipo="real"), X["er"].assign(tipo="proyectado")])
    ESP = pd.concat([esp_h.assign(tipo="real"), X["esp"][esp_h.columns].assign(tipo="proyectado")])
    PU = F5m.puente(ER.drop(columns="tipo"), ESP.drop(columns="tipo"), ctx["sec"], pd.concat([ctx["amort_h"], X["amortizacion"]]),
                    pd.concat([ctx["amort_h"] * 0, X["capex"]]))
    Fd = {"er": ER, "es": ESP, "pu": PU, "beta": rel["beta_estructura"], "hasta": ctx["hasta"],
          "venta": pd.concat([ctx["venta_ops"].loc[:ctx["hasta"]], venta.sum(1)]),
          "compras": pd.concat([ctx["H"]["_compras_ops"].loc[:ctx["hasta"]], cp])}
    M, hasta = IND._mayor(Fd)
    R = ctx.get("_R")
    if R is None:
        R = ctx["_R"] = IND.campos_real(M, hasta)
    Pr, _ = IND.campos_proyectado(M, R, hasta, rec=X["recargos"])
    I = IND.calcular(Pr, ctx["tz"])
    out.update(ER=ER, ESP=ESP, PU=PU, I=I, campos=Pr)
    return out


def _resumen(S: dict) -> dict:
    """Las cifras que lleva el trazado (ejercicio en foco y horizonte)."""
    X, I, E = S["X"], S["I"], S["X"]["esp"]
    ej = [m for m in X["er"].index if _ej(m) == _ej(EJ_FOCO)]
    deuda = -E["Préstamos y otros pasivos financieros"]
    fin = X["er"]["Resultados financieros y por tenencia (incluido el RECPAM)"] - X["recargos"].reindex(X["er"].index).fillna(0.0)
    f = I.loc[EJ_FOCO]
    return {"ventas_ej": float(f.ventas), "cxc_prom": float(E[CXC].loc[ej].mean()), "cxc_pico": float(E[CXC].max()),
            "bc_prom": float(E[BC].loc[ej].mean()), "prov_prom": float(-E[PRV].loc[ej].mean()),
            "deuda_pico": float(deuda.max()), "deuda_prom": float(deuda.loc[ej].mean()), "intereses_ej": float(fin.loc[ej].sum()),
            "rn_ej": float(f.rn), "ebit_ej": float(f.ebit), "nopat_ej": float(f.nopat), "K": float(f.K), "roic": float(f.roic),
            "wacc": float(f.wacc), "eva": float(f.eva), "z2": float(f.z2), "ccc": float(f.ccc),
            "dias_cobro": float(f.dias_cobro), "dias_inventario": float(f.dias_inventario), "dias_proveedores": float(f.dias_proveedores)}


def trazado(S: dict, B: dict) -> dict:
    """Qué tocó el cambio, eslabón por eslabón, contra la base."""
    s, b = _resumen(S), _resumen(B)
    d = {k: s[k] - b[k] for k in s}
    M = lambda x: f"{x / 1e6:+,.2f} M".replace(",", "X").replace(".", ",").replace("X", ".")
    pct = lambda x, s="": f"{x * 100:{s}.1f} %".replace(".", ",")
    pasos = [
        ("Ventas del ejercicio", d["ventas_ej"], f"{M(d['ventas_ej'])} de ventas (EJ{_ej(EJ_FOCO) % 100})"),
        ("Cuentas por cobrar", d["cxc_prom"], f"{M(d['cxc_prom'])} de cuentas por cobrar promedio (días de cobro {s['dias_cobro']:.0f})"),
        ("Bienes de cambio", d["bc_prom"], f"{M(d['bc_prom'])} de inventario promedio (días {s['dias_inventario']:.0f})"),
        ("Proveedores", d["prov_prom"], f"{M(d['prov_prom'])} de proveedores promedio (días {s['dias_proveedores']:.0f})"),
        ("Necesidad de financiamiento", d["deuda_pico"], f"{M(d['deuda_pico'])} de deuda en el pico; {M(d['deuda_prom'])} promedio"),
        ("Intereses", d["intereses_ej"], f"{M(d['intereses_ej'])} de intereses bancarios"),
        ("Resultado neto", d["rn_ej"], f"{M(d['rn_ej'])} de resultado del ejercicio"),
        ("ROIC", d["roic"], f"{d['roic'] * 100:+.2f} pp de ROIC ({pct(s['roic'])} contra WACC {pct(s['wacc'])})".replace(".", ",")),
        ("EVA", d["eva"], f"{M(d['eva'])} de EVA"),
    ]
    texto = " → ".join(p[2] for p in pasos if abs(p[1]) > (1e-4 if p[0] == "ROIC" else 500))
    return {"escenario": s, "base": b, "diferencia": d, "pasos": [{"eslabon": p[0], "delta": p[1], "texto": p[2]} for p in pasos],
            "texto": texto or "sin efecto material"}


_BASE: dict | None = None


def base(ctx: dict | None = None) -> dict:
    global _BASE
    ctx = ctx or contexto()
    if _BASE is None or _BASE.get("_huella") != ctx["huella"]:
        _BASE = simular([], ctx)
        _BASE["_huella"] = ctx["huella"]
    return _BASE


def propagar(cambios: list[dict]) -> dict:
    ctx = contexto()
    B = base(ctx)
    S = simular(cambios, ctx)
    return {"avisos": S["avisos"], "trazado": trazado(S, B), "indicadores": S["I"].loc[EJ_FOCO, IND.CLAVE].astype(float).to_dict(),
            "indicadores_base": B["I"].loc[EJ_FOCO, IND.CLAVE].astype(float).to_dict(), "_S": S}


# ------------------------------------------------------------------ grilla (jerarquía × tiempo)
def grilla(cambios: list[dict] | None = None, nivel: str = "rubro", agregacion: str = "mes") -> pd.DataFrame:
    """Venta por nodo (total / rubro / plaza / plaza × rubro) y período (mes / trimestre / ejercicio): base, escenario y diferencia."""
    ctx = contexto()
    L0 = ctx["hojas"]
    L1 = simular(cambios or [], ctx, con_indicadores=False)["hojas"] if cambios else L0
    def agr(L):
        idx = L.index
        g = {"total": pd.Series("Total", index=idx), "rubro": pd.Series(["Rubro: " + x.split(" | ")[1] for x in idx], index=idx),
             "plaza": pd.Series(["Plaza: " + x.split(" | ")[0] for x in idx], index=idx), HOJA: pd.Series(idx, index=idx)}[nivel]
        T = L.groupby(g).sum()
        per = {"mes": lambda m: m, "trimestre": lambda m: f"{m[:4]}-T{(int(m[5:7]) - 1) // 3 + 1}", "ejercicio": lambda m: f"EJ{_ej(m) % 100}"}[agregacion]
        return T.T.groupby([per(m) for m in T.columns]).sum().T
    a, b = agr(L0), agr(L1)
    return pd.concat({"base": a, "escenario": b, "diferencia": b - a}, axis=1)


# ------------------------------------------------------------------ escenarios grabados
def _db():
    SAL.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB)
    c.execute("""CREATE TABLE IF NOT EXISTS escenarios(id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, autor TEXT, creado TEXT,
                 datos_hasta TEXT, huella_base TEXT, cambios TEXT NOT NULL, resumen TEXT, nota TEXT)""")
    return c


def guardar(nombre: str, autor: str, cambios: list[dict], nota: str = "") -> int:
    r = propagar(cambios)
    ctx = contexto()
    res = {"trazado": r["trazado"]["texto"], "eva": r["indicadores"]["eva"], "roic": r["indicadores"]["roic"], "avisos": r["avisos"]}
    with _db() as c:
        cur = c.execute("INSERT INTO escenarios(nombre, autor, creado, datos_hasta, huella_base, cambios, resumen, nota) VALUES(?,?,?,?,?,?,?,?)",
                        (nombre, autor, dt.datetime.now().isoformat(timespec="seconds"), ctx["hasta"], ctx["huella"],
                         json.dumps(cambios, ensure_ascii=False), json.dumps(res, ensure_ascii=False, default=float), nota))
        return int(cur.lastrowid)


def listar() -> list[dict]:
    with _db() as c:
        return [{"id": r[0], "nombre": r[1], "autor": r[2], "creado": r[3], "datos_hasta": r[4], "cambios": json.loads(r[5]),
                 "resumen": json.loads(r[6] or "{}"), "nota": r[7]}
                for r in c.execute("SELECT id, nombre, autor, creado, datos_hasta, cambios, resumen, nota FROM escenarios ORDER BY id")]


def borrar(i: int) -> None:
    """Borra un escenario grabado (la base no se toca nunca: no vive en esta tabla)."""
    with _db() as c:
        c.execute("DELETE FROM escenarios WHERE id = ?", (i,))


def comparar(ids: list[int]) -> pd.DataFrame:
    """Indicadores del ejercicio en foco, lado a lado: base y cada escenario grabado (vuelto a propagar sobre la base vigente)."""
    esc = {e["id"]: e for e in listar()}
    cols = {"Base": base()["I"].loc[EJ_FOCO, IND.CLAVE].astype(float)}
    for i in ids:
        cols[f"{i} · {esc[i]['nombre']}"] = simular(esc[i]["cambios"])["I"].loc[EJ_FOCO, IND.CLAVE].astype(float)
    return pd.DataFrame(cols)


# ------------------------------------------------------------------ palancas
PALANCAS = [
    ("venta", "Volumen de venta (todas las celdas)", "pct"),
    ("margen_bruto", "Margen bruto", "pp"),
    ("dias_cobro", "Días de cobro", "días"),
    ("dias_inventario", "Días de inventario", "días"),
    ("dias_proveedores", "Días de proveedores", "días"),
    ("estructura", "Gastos de estructura", "pct"),
    ("kd", "Tasa de la deuda bancaria", "tasa"),
]


def _cambio_palanca(imp: str, x: float, ctx: dict) -> list[dict]:
    if imp == "venta":
        return [{"tipo": "venta", "nodo": "Total", "periodo": "todo", "modo": "pct", "valor": x}]
    if imp in DIAS:
        return [{"tipo": "impulsor", "impulsor": imp, "periodo": "todo", "modo": "delta", "valor": x}]
    if imp == "margen_bruto":
        return [{"tipo": "impulsor", "impulsor": imp, "periodo": "todo", "modo": "delta", "valor": x}]
    if imp == "estructura":
        return [{"tipo": "impulsor", "impulsor": imp, "periodo": "todo", "modo": "pct", "valor": x}]
    if imp == "kd":
        return [{"tipo": "impulsor", "impulsor": "kd", "periodo": "todo", "modo": "valor", "valor": x}]
    raise ValueError(imp)


def _extremos(imp: str, ctx: dict) -> tuple[float, float, str]:
    """Extremos factibles del impulsor (en la unidad del cambio) según la historia."""
    R = ctx["rangos"]
    if imp in DIAS:
        pm = R[imp]["por_mes"]
        base_d = np.mean([ctx["rel"]["dias"][DIAS[imp]].get(int(m[5:7])) for m in ctx["meses"]])
        lo = np.mean([pm[int(m[5:7])]["min"] for m in ctx["meses"]]) - base_d
        hi = np.mean([pm[int(m[5:7])]["max"] for m in ctx["meses"]]) - base_d
        return float(lo), float(hi), f"{lo:+.0f} a {hi:+.0f} días (mínimo y máximo de cada mes en 5 ejercicios)"
    if imp == "kd":
        return R["kd"]["min"], R["kd"]["max"], f"{R['kd']['min']:.2%} a {R['kd']['max']:.2%}"
    r = R[imp]
    u = "pp" if imp == "margen_bruto" else "%"
    f = (lambda v: f"{v:+.2f} pp") if u == "pp" else (lambda v: f"{v:+.1%}")
    return r["min"], r["max"], f"{f(r['min'])} a {f(r['max'])}"


def palancas() -> dict:
    """Tornado: EVA y ROIC del ejercicio en foco con cada impulsor en sus dos extremos factibles, el resto en la base."""
    ctx = contexto()
    B = base(ctx)
    e0, r0, rn0 = float(B["I"].at[EJ_FOCO, "eva"]), float(B["I"].at[EJ_FOCO, "roic"]), float(B["I"].at[EJ_FOCO, "rn"])
    filas = []
    for imp, nombre, unidad in PALANCAS:
        lo, hi, txt = _extremos(imp, ctx)
        res = {}
        for lado, x in (("bajo", lo), ("alto", hi)):
            S = simular(_cambio_palanca(imp, x, ctx), ctx)
            res[lado] = (x, float(S["I"].at[EJ_FOCO, "eva"]) - e0, float(S["I"].at[EJ_FOCO, "roic"]) - r0,
                         float(S["I"].at[EJ_FOCO, "rn"]) - rn0)
        unit = 1.0 if unidad in ("días", "pp") else 0.01                 # sensibilidad por día, por punto o por 1 %
        if imp == "kd":
            unit = 0.01
        span = res["alto"][0] - res["bajo"][0]
        sens = (res["alto"][1] - res["bajo"][1]) / span * unit if span else 0.0
        filas.append({"impulsor": imp, "nombre": nombre, "rango": txt, "x_bajo": res["bajo"][0], "x_alto": res["alto"][0],
                      "eva_bajo": res["bajo"][1], "eva_alto": res["alto"][1], "roic_bajo": res["bajo"][2], "roic_alto": res["alto"][2],
                      "rn_bajo": res["bajo"][3], "rn_alto": res["alto"][3],
                      "amplitud_eva": abs(res["alto"][1] - res["bajo"][1]), "eva_por_unidad": sens,
                      "unidad_sensibilidad": {"días": "por día", "pp": "por punto de margen", "pct": "por 1 %", "tasa": "por punto de tasa"}[unidad],
                      "mejor_extremo": "alto" if res["alto"][1] > res["bajo"][1] else "bajo"})
    T = pd.DataFrame(filas).sort_values("amplitud_eva", ascending=False).reset_index(drop=True)
    T["ranking"] = np.arange(1, len(T) + 1)
    return {"eva_base": e0, "roic_base": r0, "tornado": T}


# ------------------------------------------------------------------ precio, cantidad y mezcla
def pvm_real(desde: str, hasta: str, desde0: str, hasta0: str) -> dict:
    """Real contra real del año anterior, por artículo (unidad homogénea), agregado a familia y rubro.
       ventas:  Δ = precio Σ(p1 − p0)·q1 + cantidad Σ(q1 − q0)·p0 + altas/bajas (artículos que sólo están en un período)
       margen:  Δ = volumen (índice de cantidad × margen base) + mezcla (corrimiento a artículos de otro margen) + precio + costo + altas/bajas"""
    con = C.duck(lectura=True)
    q = """SELECT v.articulo, any_value(v.rubro) rubro, any_value(a.producto) familia, sum(v.cantidad) q, sum(v.usd) v,
                  sum(v.cantidad * v.costo_unit / CASE WHEN v.rubro = 5 THEN v.tc_usado ELSE 1 END) c
           FROM v_ventas v LEFT JOIN cat_articulos a USING (articulo)
           WHERE v.mes BETWEEN ? AND ? AND v.articulo > 0 GROUP BY 1"""
    A1 = con.execute(q, [desde, hasta]).df().set_index("articulo")
    A0 = con.execute(q, [desde0, hasta0]).df().set_index("articulo")
    con.close()
    J = A0.join(A1, how="outer", lsuffix="0", rsuffix="1").fillna({"q0": 0, "v0": 0, "c0": 0, "q1": 0, "v1": 0, "c1": 0})
    J["rubro"] = J.rubro1.fillna(J.rubro0).map(CO.RUBROS).fillna("Servicios y recuperos")
    J["familia"] = J.familia1.fillna(J.familia0)
    ok = (J.q0 > 0) & (J.q1 > 0)
    K = J[ok].copy()
    for s in ("0", "1"):
        K["p" + s], K["u" + s] = K["v" + s] / K["q" + s], K["c" + s] / K["q" + s]
    m0 = K.v0 - K.c0
    idx_q = float((K.q1 * K.p0).sum() / K.v0.sum())
    ef = {"ventas_base": float(J.v0.sum()), "ventas": float(J.v1.sum()),
          "ventas_precio": float(((K.p1 - K.p0) * K.q1).sum()), "ventas_cantidad": float(((K.q1 - K.q0) * K.p0).sum()),
          "ventas_altas_bajas": float(J[~ok].v1.sum() - J[~ok].v0.sum()),
          "margen_base": float((J.v0 - J.c0).sum()), "margen": float((J.v1 - J.c1).sum()),
          "margen_volumen": float(m0.sum() * (idx_q - 1)),
          "margen_mezcla": float((K.q1 * (K.p0 - K.u0)).sum() - m0.sum() * idx_q),
          "margen_precio": float(((K.p1 - K.p0) * K.q1).sum()), "margen_costo": float(-((K.u1 - K.u0) * K.q1).sum()),
          "margen_altas_bajas": float((J[~ok].v1 - J[~ok].c1).sum() - (J[~ok].v0 - J[~ok].c0).sum()),
          "indice_cantidad": idx_q}
    ef["control_ventas"] = ef["ventas"] - ef["ventas_base"] - ef["ventas_precio"] - ef["ventas_cantidad"] - ef["ventas_altas_bajas"]
    ef["control_margen"] = (ef["margen"] - ef["margen_base"] - ef["margen_volumen"] - ef["margen_mezcla"] - ef["margen_precio"]
                            - ef["margen_costo"] - ef["margen_altas_bajas"])
    K["precio"] = (K.p1 - K.p0) * K.q1
    K["cantidad"] = (K.q1 - K.q0) * K.p0
    K["costo"] = -(K.u1 - K.u0) * K.q1
    por_rubro = K.groupby("rubro")[["v0", "v1", "precio", "cantidad", "costo"]].sum()
    return {"periodo": f"{desde} a {hasta} contra {desde0} a {hasta0}", "efectos": ef, "por_rubro": por_rubro}


MAPA_PLAZA_PPTO = {"Combustibles": "Combustibles Rufino", "Neg. Especiales": "Otras plazas"}


def pvm_presupuesto(version: int = IND.VERSION_PRESUPUESTO) -> dict:
    """Proyectado (real hasta el último mes cerrado + motor) y real contra el presupuesto, por plaza, en USD (el presupuesto no
    tiene cantidades: no hay efecto precio). Margen bruto: Δ = volumen (ΔV × margen % del presupuesto) + mezcla de plazas (con los
    márgenes % del presupuesto de cada plaza) + tasa (lo que cambia el margen % dentro de cada plaza)."""
    import sys
    sys.path.insert(0, str(C.RAIZ))
    import motor as MO
    import ppto_servicio as PS
    ctx = contexto()
    o = MO.calcular(PS._version(version)["supuestos"])
    mp = list(o["meses"])
    Vb = pd.DataFrame({MAPA_PLAZA_PPTO.get(k, k): np.asarray(v, float) for k, v in o["ventas_ent"].items()}, index=mp).T.groupby(level=0).sum()
    Cb = pd.DataFrame({MAPA_PLAZA_PPTO.get(k, k): -np.asarray(v, float) for k, v in o["costo_ent"].items()}, index=mp).T.groupby(level=0).sum()
    hasta = ctx["hasta"]
    L = ctx["hojas"]
    plaza = pd.Series([x.split(" | ")[0] for x in L.index], index=L.index)
    Vp = L.groupby(plaza).sum()
    Vr = ctx["real_hojas"].groupby([x.split(" | ")[0] for x in ctx["real_hojas"].index]).sum()
    real_m = [m for m in mp if m <= hasta]
    proy_m = [m for m in mp if m > hasta]
    out = {}
    for nombre, V1, ms in (("real contra presupuesto (meses cerrados)", Vr, real_m), ("proyectado contra presupuesto (resto del ejercicio)", Vp, proy_m)):
        v1 = V1.reindex(columns=ms).sum(1)
        v0 = Vb.reindex(columns=ms).sum(1)
        c0 = Cb.reindex(columns=ms).sum(1)
        idx = sorted(set(v1.index) | set(v0.index))
        v1, v0, c0 = v1.reindex(idx).fillna(0), v0.reindex(idx).fillna(0), c0.reindex(idx).fillna(0)
        mb0 = (v0 - c0) / v0.replace(0, np.nan)
        m_tot0 = float((v0 - c0).sum() / v0.sum())
        T = pd.DataFrame({"presupuesto": v0, "actual": v1, "diferencia": v1 - v0, "margen_ppto_pct": mb0})
        vol = float((v1.sum() - v0.sum()) * m_tot0)
        mez = float((v1 * mb0.fillna(m_tot0)).sum() - v1.sum() * m_tot0)
        # margen bruto actual: lo real de la capa BI (ventas − costo kardex de insumos y granos) o el del motor (ganancia bruta)
        if ms and ms[0] <= hasta:
            bi = pd.read_csv(IND.BI / "metricas" / "metricas_mensuales.csv", sep=";", index_col=0).reindex(ms) * 1e6
            m_act = float((bi.res_ventas_insumos + bi.res_ventas_granos - bi.res_costo_insumos - bi.res_costo_granos).sum())
            fuente_m = "capa BI: ventas − costo kardex de insumos y granos"
        else:
            m_act = float(base(ctx)["X"]["er"]["Ganancia bruta"].reindex(ms).sum())
            fuente_m = "motor: ganancia bruta proyectada"
        m_ppto = float((v0 - c0).sum())
        out[nombre] = {"meses": ms, "por_plaza": T, "ventas_presupuesto": float(v0.sum()), "ventas_actual": float(v1.sum()),
                       "margen_presupuesto": m_ppto, "margen_actual": m_act, "margen_volumen": vol, "margen_mezcla_plazas": mez,
                       "margen_tasa": m_act - m_ppto - vol - mez, "margen_pct_presupuesto": m_tot0, "fuente_margen_actual": fuente_m}
    return out


def correr(log=print) -> dict:
    """Corrida de la Fase 7 para la base vigente: tornado, PVM y rangos, en datos/fase7/."""
    ctx = contexto(rehacer=True, log=log)
    P = palancas()
    P["tornado"].to_csv(SAL / "palancas.csv", sep=";", index=False)
    hasta = ctx["hasta"]
    p = pd.Period(hasta, "M")
    ini = f"{p.year if p.month >= 7 else p.year - 1}-07"
    pr = pvm_real(ini, hasta, str(pd.Period(ini, "M") - 12), str(p - 12))
    pp = pvm_presupuesto()
    res = {"eva_base": P["eva_base"], "roic_base": P["roic_base"], "rangos": ctx["rangos"],
           "pvm_real": {"periodo": pr["periodo"], "efectos": pr["efectos"], "por_rubro": pr["por_rubro"].reset_index().to_dict("records")},
           "pvm_presupuesto": {k: {kk: (vv.reset_index().to_dict("records") if isinstance(vv, pd.DataFrame) else vv) for kk, vv in v.items()}
                               for k, v in pp.items()}}
    (SAL / "fase7.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    log(f"fase 7: EVA base {P['eva_base'] / 1e6:.2f} M; palanca n.º 1 {P['tornado'].nombre.iloc[0]}")
    return {"palancas": P, "pvm_real": pr, "pvm_presupuesto": pp}


# ------------------------------------------------------------------ prueba de punta a punta
if __name__ == "__main__":
    import time
    t = time.time()
    ctx = contexto(rehacer=True)
    B = base(ctx)
    print(f"base: EVA EJ27 {B['I'].at[EJ_FOCO, 'eva'] / 1e6:.2f} M, ROIC {B['I'].at[EJ_FOCO, 'roic']:.2%} ({time.time() - t:.0f} s)")
    t = time.time()
    ej = [{"tipo": "venta", "nodo": "Plaza: Piedritas", "periodo": "EJ27", "modo": "pct", "valor": 0.10}]
    r = propagar(ej)
    print(f"escenario +10 % Piedritas ({time.time() - t:.1f} s): {r['trazado']['texto']}; avisos {r['avisos']}")
