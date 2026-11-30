"""Fase 8 · servicio del motor para la interfaz del Tablero.

Corre en el entorno del motor (motor_proyeccion/.venv: DuckDB, pandas 2.3), aparte del servidor de la plataforma (otro Python, sin
DuckDB). El servidor lo arranca la primera vez que se lo pide (pentagono/motor_proy.py) y le habla por la entrada y la salida estándar,
un pedido JSON por línea: {"id": n, "metodo": "...", "params": {...}} → {"id": n, "ok": true, "r": {...}} | {"id": n, "ok": false, "error": "..."}.
No abre puertos. El contexto de la Fase 7 (historia, relaciones, proyección base) queda en memoria: cada escenario se propaga en menos
de un segundo y los últimos se guardan en un caché chico, así la grilla, los estados y la caja del mismo escenario no se recalculan.

Todo es sólo lectura sobre la base del cliente (DuckDB local, copia de la réplica). Los escenarios grabados van a datos/fase7/escenarios.sqlite.

    motor_proyeccion/.venv/Scripts/python -X utf8 -m motor_proyeccion.servicio          (modo servicio)
    motor_proyeccion/.venv/Scripts/python -X utf8 -m motor_proyeccion.servicio --prueba (una pasada por cada método)
"""
from __future__ import annotations

import json
import math
import sys
import time
import traceback

import numpy as np
import pandas as pd

from . import caja_bancos as CB
from . import config as C
from . import escenarios as ES
from . import estados_hist as EH
from . import indicadores as IND
from . import series

F4, F5, F6, F7 = C.DATOS / "fase4", C.DATOS / "fase5", C.DATOS / "fase6", C.DATOS / "fase7"
DESDE = "2025-07"                                   # la grilla arranca en EJ26 (el ejercicio anterior completo)
SUBTOTALES_ER = {"Resultado bruto de ventas y servicios", "Ganancia bruta", "Resultado antes de impuestos", "Resultado del ejercicio"}
SECCIONES = [("AC", "Activo corriente", 1), ("ANC", "Activo no corriente", 1), ("PC", "Pasivo corriente", -1),
             ("PNC", "Pasivo no corriente", -1), ("PN", "Patrimonio neto", -1)]
CONCEPTOS_CAJA = [("Operativo", ["Cobros a clientes (neto de cartera)", "Pagos a proveedores", "Impuestos y otras partidas operativas",
                                 "Estructura", "Intereses y recargos"]),
                  ("Inversiones", ["Inversiones"]), ("Capital de la deuda", ["Capital de la deuda"])]
ESTRUCTURA = ["Gastos de comercialización", "Gastos de administración", "Gastos de logística"]
_CACHE: dict[str, dict] = {}
_MEMO: dict[str, object] = {}


# ------------------------------------------------------------------ utilidades
def _f(x):
    """Número JSON: sin NaN ni infinitos."""
    if x is None:
        return None
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    if math.isnan(x) or math.isinf(x):
        return None
    return round(x, 2) if abs(x) >= 1000 else round(x, 6)   # montos al centavo; tasas, días y razones con 6 decimales


def _ej(m: str) -> int:
    return int(m[:4]) + (1 if int(m[5:7]) >= 7 else 0)


def _periodo(m: str, agr: str) -> str:
    if agr == "trimestre":
        return f"{m[:4]}-T{(int(m[5:7]) - 1) // 3 + 1}"
    if agr == "ejercicio":
        return f"EJ{_ej(m) % 100}"
    return m


def _columnas(meses: list[str], hasta: str, agr: str) -> list[dict]:
    cols: dict[str, dict] = {}
    for m in meses:
        p = _periodo(m, agr)
        c = cols.setdefault(p, {"p": p, "meses": [], "real": 0, "proy": 0})
        c["meses"].append(m)
        c["real" if m <= hasta else "proy"] += 1
    for c in cols.values():
        c["tipo"] = "real" if not c["proy"] else "proy" if not c["real"] else "mixto"
        del c["real"], c["proy"]
    return list(cols.values())


def _sim(cambios: list[dict] | None) -> dict:
    """El escenario propagado (con indicadores). La base sale del caché de escenarios.py; los demás, de un caché de 8."""
    if not cambios:
        return ES.base()
    k = json.dumps(cambios, sort_keys=True, ensure_ascii=False)
    if k not in _CACHE:
        if len(_CACHE) >= 8:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[k] = ES.simular(cambios)
    return _CACHE[k]


def _memo(k: str, fn):
    if k not in _MEMO:
        _MEMO[k] = fn()
    return _MEMO[k]


# ------------------------------------------------------------------ estado (lo que la pantalla necesita para arrancar)
def estado(p: dict) -> dict:
    ctx = ES.contexto()
    B = ES.base(ctx)
    rel = ctx["rel"]
    hojas = list(ctx["hojas"].index)
    tor = pd.read_csv(F7 / "palancas.csv", sep=";") if (F7 / "palancas.csv").exists() else pd.DataFrame()
    f7 = json.loads((F7 / "fase7.json").read_text(encoding="utf-8")) if (F7 / "fase7.json").exists() else {}
    dias_base = {imp: {str(k): _f(v) for k, v in rel["dias"][part].items()} for imp, part in ES.DIAS.items()}
    return {"hasta": ctx["hasta"], "meses_proyectados": ctx["meses"], "ej_foco": "EJ27", "mes_foco": ES.EJ_FOCO,
            "plazas": sorted({h.split(" | ")[0] for h in hojas}), "rubros": sorted({h.split(" | ")[1] for h in hojas}), "hojas": hojas,
            "rangos": json.loads(json.dumps(ctx["rangos"], default=float)), "dias_base": dias_base,
            "relaciones": {"costo_sobre_ventas": _f(rel["costo_sobre_ventas"]), "beta_estructura": _f(rel["beta_estructura"]),
                           "kd": _f(rel["tasa_mensual_financiera"] * 12), "capex_mensual": _f(rel["capex_mensual"]),
                           "caja_minima": _f(ctx["cmin"]), "tasa_impuesto": _f(rel["tasa_impuesto"]),
                           "amortizacion_sobre_saldo": _f(rel["amortizacion_mensual_sobre_saldo"])},
            "indicadores_base": {k: _f(v) for k, v in B["I"].loc[ES.EJ_FOCO, IND.CLAVE].items()},
            "formulas": IND.FORMULAS, "tornado": json.loads(tor.to_json(orient="records")) if len(tor) else [],
            "pvm_real": f7.get("pvm_real"), "pvm_presupuesto": f7.get("pvm_presupuesto"),
            "escenarios": ES.listar(), "licencia": ""}                 # TabPFN no se usa (cobros.py): no corresponde la leyenda «Built with TabPFN»


# ------------------------------------------------------------------ propagar: trazado, indicadores y series para los gráficos
def propagar(p: dict) -> dict:
    cambios = p.get("cambios") or []
    t = time.time()
    ctx = ES.contexto()
    B = ES.base(ctx)
    S = _sim(cambios)
    tr = ES.trazado(S, B)
    hasta = ctx["hasta"]
    ms = [m for m in S["I"].index if m >= DESDE]
    def serie(D, col, signo=1.0):
        return [_f(signo * D[col].get(m)) if m in D.index else None for m in ms]
    v_real = ctx["venta_ops"]
    venta_b = pd.concat([v_real.loc[:hasta], B["venta"].sum(1)])
    venta_s = pd.concat([v_real.loc[:hasta], S["venta"].sum(1)])
    disp = lambda X: X["ESP"]["Caja y bancos"]
    ej = [m for m in S["PU"].index if _ej(m) == _ej(ES.EJ_FOCO)]
    pu = S["PU"].loc[ej].drop(columns=["tipo", "Control (debe dar 0)"], errors="ignore").sum()
    pu0 = B["PU"].loc[ej].drop(columns=["tipo", "Control (debe dar 0)"], errors="ignore").sum()
    return {"segundos": round(time.time() - t, 2), "avisos": S["avisos"], "trazado": json.loads(json.dumps(tr, default=float)),
            "indicadores": {k: _f(v) for k, v in S["I"].loc[ES.EJ_FOCO, IND.CLAVE].items()},
            "indicadores_base": {k: _f(v) for k, v in B["I"].loc[ES.EJ_FOCO, IND.CLAVE].items()},
            "series": {"meses": ms, "hasta": hasta,
                       "venta_base": [_f(venta_b.get(m)) for m in ms], "venta": [_f(venta_s.get(m)) for m in ms],
                       "p10": [_f(ctx["total_p10"].get(m)) for m in ms], "p90": [_f(ctx["total_p90"].get(m)) for m in ms],
                       "eva": serie(S["I"], "eva"), "eva_base": serie(B["I"], "eva"),
                       "roic": serie(S["I"], "roic"), "roic_base": serie(B["I"], "roic"), "wacc": serie(S["I"], "wacc"),
                       "deuda": serie(S["ESP"], "Préstamos y otros pasivos financieros", -1), "deuda_base": serie(B["ESP"], "Préstamos y otros pasivos financieros", -1),
                       "caja": [_f(disp(S).get(m)) for m in ms], "caja_base": [_f(disp(B).get(m)) for m in ms]},
            "puente": {"periodo": f"EJ{_ej(ES.EJ_FOCO) % 100} (real {ej[0]} a {hasta}, proyectado después)",
                       "filas": [{"n": k, "v": _f(v), "base": _f(pu0.get(k))} for k, v in pu.items()]}}


# ------------------------------------------------------------------ grilla de venta (presupuesto): jerarquía × tiempo, editable
def _matriz_venta(cambios: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    ctx = ES.contexto()
    L0 = ctx["hojas"]
    L1 = _sim(cambios)["hojas"] if cambios else L0
    R = ctx["real_hojas"]
    real_ms = [m for m in R.columns if DESDE <= m <= ctx["hasta"]]
    hojas = list(L0.index)
    A0 = pd.concat([R.reindex(hojas)[real_ms], L0.reindex(hojas)], axis=1).fillna(0.0)
    A1 = pd.concat([R.reindex(hojas)[real_ms], L1.reindex(hojas)], axis=1).fillna(0.0)
    return A0, A1, list(A0.columns)


def venta(p: dict) -> dict:
    cambios, dim, agr = p.get("cambios") or [], p.get("dim", "rubro"), p.get("agr", "mes")
    ctx = ES.contexto()
    hasta = ctx["hasta"]
    if dim in ("familia", "cliente"):
        return _venta_complementaria(dim, agr)
    A0, A1, meses = _matriz_venta(cambios)
    cols = _columnas(meses, hasta, agr)
    per = [_periodo(m, agr) for m in meses]
    fc = pd.read_parquet(F4 / "pronostico.parquet")
    banda = {(n, m): (a, b) for n, m, a, b in zip(fc.nodo, fc.mes, fc.p10, fc.p90)}
    def fila(id_, padre, nivel, nombre, nodo, idx):
        s1 = A1.loc[idx].sum() if len(idx) else pd.Series(0.0, index=meses)
        s0 = A0.loc[idx].sum() if len(idx) else pd.Series(0.0, index=meses)
        g1 = s1.groupby(per, sort=False).sum()
        g0 = s0.groupby(per, sort=False).sum()
        b = []
        for c in cols:
            if agr == "mes" and c["tipo"] == "proy" and (nodo, c["p"]) in banda:
                lo, hi = banda[(nodo, c["p"])]
                b.append([_f(lo), _f(hi)])
            else:
                b.append(None)
        return {"id": id_, "padre": padre, "nivel": nivel, "nombre": nombre, "nodo": nodo,
                "v": [_f(g1[c["p"]]) for c in cols], "base": [_f(g0[c["p"]]) for c in cols],
                "edit": [bool(c["tipo"] != "real" and abs(g1[c["p"]] - g0[c["p"]]) > 1.0) for c in cols], "banda": b}
    hojas = list(A0.index)
    filas = [fila("T", None, 0, "Venta total", "Total", hojas)]
    if dim == "plaza":
        grupos = sorted({h.split(" | ")[0] for h in hojas})
        for g in grupos:
            hs = [h for h in hojas if h.split(" | ")[0] == g]
            filas.append(fila("P:" + g, "T", 1, g, "Plaza: " + g, hs))
            filas += [fila("H:" + h, "P:" + g, 2, h.split(" | ")[1], h, [h]) for h in hs]
    else:
        grupos = sorted({h.split(" | ")[1] for h in hojas})
        for g in grupos:
            hs = [h for h in hojas if h.split(" | ")[1] == g]
            filas.append(fila("R:" + g, "T", 1, g, "Rubro: " + g, hs))
            filas += [fila("H:" + h, "R:" + g, 2, h.split(" | ")[0], h, [h]) for h in hs]
    return {"columnas": cols, "filas": filas, "hasta": hasta, "dim": dim, "agr": agr, "editable": True,
            "nota": "Real: operaciones de Clarion (facturas y liquidaciones de granos) hasta " + hasta + ". Proyectado: pronóstico reconciliado "
                    "de la Fase 4 (LightGBM global + MinT) con los cambios del escenario. Banda p10–p90 sólo en meses (los cuantiles no se suman)."}


def _venta_complementaria(dim: str, agr: str) -> dict:
    """Familias (rubro → familia) y clientes (top 40 de insumos): sólo la base, porque el escenario se edita en plaza × rubro."""
    ctx = ES.contexto()
    hasta = ctx["hasta"]
    P = _memo("panel_" + dim, lambda: series.panel_familias(hasta) if dim == "familia" else series.panel_clientes(hasta))
    W = P["abajo"] if "abajo" in P else None
    if W is None:
        raise ValueError("panel sin series de abajo")
    ff = pd.read_parquet(F4 / "pronostico_familias_clientes.parquet")
    ff = ff[ff.jerarquia == ("familias" if dim == "familia" else "clientes")]
    proy = ff.pivot_table(index="nodo", columns="mes", values="media")
    hojas = [c for c in W.columns if c in proy.index]
    real_ms = [m for m in W.index if DESDE <= m <= hasta]
    proy_ms = [m for m in proy.columns]
    A = pd.concat([W.loc[real_ms, hojas].T, proy.loc[hojas, proy_ms]], axis=1).fillna(0.0)
    meses = list(A.columns)
    cols = _columnas(meses, hasta, agr)
    per = [_periodo(m, agr) for m in meses]
    def fila(id_, padre, nivel, nombre, idx):
        g = A.loc[idx].sum().groupby(per, sort=False).sum()
        return {"id": id_, "padre": padre, "nivel": nivel, "nombre": nombre, "nodo": None, "v": [_f(g[c["p"]]) for c in cols],
                "base": [_f(g[c["p"]]) for c in cols], "edit": [False] * len(cols), "banda": [None] * len(cols)}
    filas = [fila("T", None, 0, "Total sin granos" if dim == "familia" else "Insumos sin Combustibles Rufino", hojas)]
    grupos = sorted({h.split(" | ")[1] for h in hojas})
    for g in grupos:
        hs = sorted([h for h in hojas if h.split(" | ")[1] == g], key=lambda h: -float(A.loc[h].sum()))
        if len(grupos) > 1:
            filas.append(fila("R:" + g, "T", 1, g, hs))
        filas += [fila("H:" + h, "R:" + g if len(grupos) > 1 else "T", 2 if len(grupos) > 1 else 1, h.split(" | ")[0], [h]) for h in hs]
    return {"columnas": cols, "filas": filas, "hasta": hasta, "dim": dim, "agr": agr, "editable": False,
            "nota": ("Familias (artículos.CodigoProducto), sin granos. " if dim == "familia" else "Los 40 clientes de mayor venta de insumos de los últimos 12 meses y el resto. ")
                    + "Proyección de la Fase 4 anclada a la jerarquía principal. Vista de sólo lectura sobre la base: los escenarios se editan en rubro y plaza."}


# ------------------------------------------------------------------ operaciones detrás de una celda real de venta
def ops_venta(p: dict) -> dict:
    nodo, d0, d1 = p.get("nodo", "Total"), p["desde"], p["hasta"]
    ctx = ES.contexto()
    hojas = set(ctx["hojas"].index)
    s2p = series._plazas()
    con = C.duck(lectura=True)
    v = con.execute("""SELECT v.id_trans, min(CAST(v.fecha AS DATE)) fecha, any_value(v.tipo) tipo, any_value(v.letra) letra, any_value(v.nro) nro,
                              any_value(v.sucursal) sucursal, v.rubro, any_value(v.cliente) cliente, any_value(c.nombre) contraparte, sum(v.usd) usd, sum(v.ars) ars
                       FROM v_ventas v LEFT JOIN cat_clientes c USING (cliente) WHERE v.mes BETWEEN ? AND ? GROUP BY v.id_trans, v.rubro""", [d0, d1]).df()
    g = con.execute("""SELECT g.id_trans, min(CAST(g.fecha AS DATE)) fecha, any_value(g.tipo) tipo, '' letra, any_value(g.id_trans) nro, any_value(g.sucursal) sucursal,
                              9 rubro, any_value(g.contraparte) cliente, any_value(c.nombre) contraparte, sum(g.usd) usd, sum(g.ars) ars, sum(g.toneladas) toneladas
                       FROM v_granos_venta g LEFT JOIN cat_clientes c ON c.cliente = g.contraparte WHERE g.mes BETWEEN ? AND ? GROUP BY g.id_trans""", [d0, d1]).df()
    con.close()
    d = pd.concat([v, g], ignore_index=True)
    d["plaza"] = d.sucursal.map(s2p).fillna("Otras sucursales")
    d.loc[d.rubro == 9, "plaza"] = "Granos"
    d["rubro_n"] = d.rubro.map(series.RUBROS).fillna("Servicios y recuperos")
    d["celda"] = d.plaza + " | " + d.rubro_n
    d.loc[~d.celda.isin(hojas), "celda"] = "Otras plazas | " + d.rubro_n
    if nodo.startswith("Rubro: "):
        d = d[d.rubro_n == nodo[7:]]
    elif nodo.startswith("Plaza: "):
        d = d[d.celda.str.split(" | ", regex=False).str[0] == nodo[7:]]
    elif nodo != "Total":
        d = d[d.celda == nodo]
    d["contraparte"] = d.contraparte.fillna("Sin nombre").str.strip()
    d["comprobante"] = (d.tipo.fillna("") + " " + d.letra.fillna("") + " " + d.nro.fillna(0).astype("int64").astype(str)).str.replace("  ", " ")
    por = d.groupby("contraparte").agg(usd=("usd", "sum"), n=("usd", "size")).sort_values("usd", key=abs, ascending=False).head(15)
    top = d.reindex(d.usd.abs().sort_values(ascending=False).index).head(400)
    return {"nodo": nodo, "desde": d0, "hasta": d1, "n": int(len(d)), "total_usd": _f(d.usd.sum()),
            "por_contraparte": [{"n": k, "usd": _f(r.usd), "k": int(r.n)} for k, r in por.iterrows()],
            "filas": [{"fecha": str(r.fecha)[:10], "comprobante": r.comprobante, "contraparte": r.contraparte, "celda": r.celda,
                       "usd": _f(r.usd), "ars": _f(r.ars), "id_trans": int(r.id_trans)} for r in top.itertuples()],
            "nota": "Facturas, notas de débito y crédito (v_ventas, neto sin IVA) y liquidaciones de granos (v_granos_venta), en USD del día."}


# ------------------------------------------------------------------ estados: resultado y situación patrimonial
def estados(p: dict) -> dict:
    cambios, agr = p.get("cambios") or [], p.get("agr", "mes")
    ctx = ES.contexto()
    hasta = ctx["hasta"]
    S, B = _sim(cambios), ES.base(ctx)
    ER, ER0 = S["ER"].drop(columns="tipo"), B["ER"].drop(columns="tipo")
    meses = [m for m in ER.index if m >= DESDE]
    cols = _columnas(meses, hasta, agr)
    per = [_periodo(m, agr) for m in meses]
    def flujos(D, col):
        return D[col].reindex(meses).fillna(0.0).groupby(per, sort=False).sum()
    def stock(D, col):
        return D[col].reindex(meses).fillna(0.0).groupby(per, sort=False).last()
    er = []
    for col in ER.columns:
        g1, g0 = flujos(ER, col), flujos(ER0, col)
        er.append({"id": "ER:" + col, "padre": None, "nivel": 0 if col in SUBTOTALES_ER else 1, "nombre": col, "linea": col, "subtotal": col in SUBTOTALES_ER,
                   "editable": col in ("Ventas netas de bienes y servicios", "Costo de bienes vendidos y servicios prestados", *ESTRUCTURA),
                   "v": [_f(g1[c["p"]]) for c in cols], "base": [_f(g0[c["p"]]) for c in cols],
                   "edit": [bool(c["tipo"] != "real" and abs(g1[c["p"]] - g0[c["p"]]) > 1.0) for c in cols]})
    # ESP: sección → rubro (real y proyectado) → subrubro (sólo real: el motor proyecta por rubro)
    ESP, ESP0 = S["ESP"].drop(columns="tipo"), B["ESP"].drop(columns="tipo")
    sub = ctx["H"]["esp_usd"]
    sec = ctx["sec"]
    esp = []
    tot = {}
    for s, nom, signo in SECCIONES:
        rubros = [r for r in ESP.columns if sec.get(r) == s]
        g1 = sum((stock(ESP, r) for r in rubros), pd.Series(0.0, index=[c["p"] for c in cols])) * signo
        g0 = sum((stock(ESP0, r) for r in rubros), pd.Series(0.0, index=[c["p"] for c in cols])) * signo
        tot[s] = g1
        esp.append({"id": "S:" + s, "padre": None, "nivel": 0, "nombre": nom, "subtotal": True, "editable": False,
                    "v": [_f(g1[c["p"]]) for c in cols], "base": [_f(g0[c["p"]]) for c in cols],
                    "edit": [bool(c["tipo"] != "real" and abs(g1[c["p"]] - g0[c["p"]]) > 1.0) for c in cols]})
        for r in sorted(rubros, key=lambda r: -abs(float(ESP[r].iloc[-1]))):
            r1, r0 = stock(ESP, r) * signo, stock(ESP0, r) * signo
            if not (r1.abs() > 1).any():
                continue
            esp.append({"id": "R:" + r, "padre": "S:" + s, "nivel": 1, "nombre": r, "rubro": r, "seccion": s, "signo": signo,
                        "editable": r in ES.DIAS.values(), "v": [_f(r1[c["p"]]) for c in cols], "base": [_f(r0[c["p"]]) for c in cols],
                        "edit": [bool(c["tipo"] != "real" and abs(r1[c["p"]] - r0[c["p"]]) > 1.0) for c in cols]})
            subs = [k for k in sub.columns if k[0] == s and k[1] == r]
            if len(subs) > 1 or (subs and subs[0][2] != r):
                for k in sorted(subs, key=lambda k: -abs(float(sub[k].loc[:hasta].iloc[-1]))):
                    x = sub[k].reindex(meses)
                    vals = [(_f(x.loc[c["meses"][-1]] * signo) if c["tipo"] == "real" else None) for c in cols]
                    if not any(v and abs(v) > 1 for v in vals):
                        continue
                    esp.append({"id": "U:" + r + "|" + k[2], "padre": "R:" + r, "nivel": 2, "nombre": str(k[2]).capitalize(),
                                "rubro": r, "subrubro": k[2], "seccion": s, "signo": signo, "editable": False, "solo_real": True,
                                "v": vals, "base": vals, "edit": [False] * len(cols)})
    ctrl = tot["AC"] + tot["ANC"] - tot["PC"] - tot["PNC"] - tot["PN"]
    esp.append({"id": "CTRL", "padre": None, "nivel": 0, "nombre": "Control: activo − pasivo − patrimonio (debe dar 0)", "control": True,
                "v": [_f(ctrl[c["p"]]) for c in cols], "base": [None] * len(cols), "edit": [False] * len(cols)})
    return {"columnas": cols, "er": er, "esp": esp, "hasta": hasta, "agr": agr,
            "nota": "ER en USD del día de cada asiento; ESP = saldo en pesos ÷ dólar de fin de mes (pasivo y patrimonio con signo positivo). "
                    "Real: mayor de Clarion sin apertura, cierre ni reexpresión de junio; el costo de granos (5.1.02.02) va al costo. "
                    "Proyectado: motor de tres estados (Fase 5) con los cambios del escenario. Subrubros sólo en meses reales: el motor proyecta por rubro."}


def cuentas(p: dict) -> dict:
    """Cuentas detrás de un renglón real del ER (movimiento del período) o de un rubro o subrubro del ESP (saldo al cierre del período)."""
    est, d0, d1 = p["estado"], p["desde"], p["hasta"]
    ctx = ES.contexto()
    M = ctx["H"]["mapa"]
    con = C.duck(lectura=True)
    if est == "ER":
        k = M[(M.estado == "ER") & (M.rubro == p["linea"])]
        if not len(k):
            con.close()
            return {"filas": [], "nota": "renglón sin cuentas propias (subtotal)"}
        con.register("k", k[["cuenta", "codigo", "descripcion", "subrubro"]])
        d = con.execute(f"""WITH t AS (SELECT CAST(fecha AS DATE) f, tc FROM tc_diario WHERE tc > 0),
                a AS (SELECT CAST(fecha AS DATE) f, cuenta, debe - haber ars FROM asientos WHERE status <> 0
                      AND asiento NOT IN (SELECT asiento FROM cat_apertura_cierre) AND asiento NOT IN {EH.REEXPRESION_SQL}
                      AND strftime(fecha, '%Y-%m') BETWEEN ? AND ? AND cuenta IN (SELECT cuenta FROM k))
                SELECT k.codigo, k.descripcion, k.subrubro, -sum(a.ars / t.tc) usd, -sum(a.ars) ars
                FROM a ASOF LEFT JOIN t ON a.f >= t.f JOIN k USING (cuenta) GROUP BY ALL""", [d0, d1]).df()
        nota = "Movimiento del período por cuenta, en USD del día (ingresos +, egresos −), sin apertura, cierre ni reexpresión."
    else:
        k = M[(M.estado == "ESP") & (M.rubro == p["rubro"])]
        if p.get("subrubro"):
            k = k[k.subrubro == p["subrubro"]]
        con.register("k", k[["cuenta", "codigo", "descripcion", "subrubro"]])
        d = con.execute("""SELECT k.codigo, k.descripcion, k.subrubro, sum(a.debe - a.haber) ars FROM asientos a JOIN k USING (cuenta)
                           WHERE a.status <> 0 AND a.asiento NOT IN (SELECT asiento FROM cat_apertura_cierre) AND strftime(a.fecha, '%Y-%m') <= ?
                           GROUP BY ALL""", [d1]).df()
        tc = EH.tc_fin_de_mes().get(d1)
        d["usd"] = d.ars / tc * float(p.get("signo", 1))
        d["ars"] = d.ars * float(p.get("signo", 1))
        nota = f"Saldo al cierre de {d1} por cuenta: pesos del mayor ÷ dólar de fin de mes ({tc:,.2f})."
    con.close()
    d = d[d.usd.abs() > 0.5].sort_values("usd", key=abs, ascending=False)
    return {"filas": [{"codigo": r.codigo, "descripcion": r.descripcion, "subrubro": "" if r.subrubro is None or str(r.subrubro) in ("None", "nan") else str(r.subrubro), "usd": _f(r.usd), "ars": _f(r.ars)}
                      for r in d.head(300).itertuples()], "total_usd": _f(d.usd.sum()), "n": int(len(d)), "nota": nota}


# ------------------------------------------------------------------ edición inline de un renglón de los estados → cambio del escenario
def convertir(p: dict) -> dict:
    """Lleva un valor objetivo de un renglón del ER o del ESP a un cambio de impulsor (lo que el motor sabe propagar)."""
    cambios, linea, periodo, valor = p.get("cambios") or [], p["linea"], p["periodo"], float(p["valor"])
    ctx = ES.contexto()
    S = _sim(cambios)
    ms = ES._meses_periodo(periodo, ctx["meses"])
    if not ms:
        raise ValueError("Sólo se editan meses proyectados.")
    ER, ESP = S["X"]["er"], S["X"]["esp"]
    if linea == "Ventas netas de bienes y servicios":
        actual = float(ER[linea].reindex(ms).sum())
        c = {"tipo": "venta", "nodo": "Total", "periodo": periodo, "modo": "pct", "valor": valor / actual - 1, "reparto": "proyectado"}
        txt = f"venta total {valor / actual - 1:+.1%} en {periodo} (los renglones de venta se mueven con la venta de operaciones)"
    elif linea == "Costo de bienes vendidos y servicios prestados":
        vn = float(ER["Ventas netas de bienes y servicios"].reindex(ms).sum())
        actual = float(ER[linea].reindex(ms).sum())
        pp = (abs(actual) - abs(valor)) / vn * 100
        c = {"tipo": "impulsor", "impulsor": "margen_bruto", "periodo": periodo, "modo": "delta", "valor": pp}
        txt = f"margen bruto {pp:+.2f} pp en {periodo}"
    elif linea in ESTRUCTURA:
        actual = float(ER[linea].reindex(ms).sum())
        total = float(ER[ESTRUCTURA].reindex(ms).sum().sum())
        pct = (abs(valor) - abs(actual)) / abs(total)
        c = {"tipo": "impulsor", "impulsor": "estructura", "periodo": periodo, "modo": "pct", "valor": pct}
        txt = f"estructura {pct:+.1%} en {periodo}: el motor mueve la estructura entera (lo que pediste en {linea} queda igual en el total)"
    elif linea in ES.DIAS.values():
        if len(ms) != 1:
            raise ValueError("Los saldos del balance se editan mes por mes.")
        m = ms[0]
        imp = next(k for k, v in ES.DIAS.items() if v == linea)
        actual = abs(float(ESP[linea].get(m)))
        dias = ctx["rel"]["dias"][linea].get(int(m[5:7])) + S["rel"].get("dias_delta", {}).get(linea, {}).get(m, 0.0)
        dd = dias * (abs(valor) / actual - 1)
        c = {"tipo": "impulsor", "impulsor": imp, "periodo": m, "modo": "delta", "valor": dd}
        txt = f"{imp.replace('_', ' ')} {dd:+.0f} días en {m} (el saldo es días × base de 12 meses ÷ 365)"
    else:
        raise ValueError(f"«{linea}» no se edita directo: sale de otras relaciones del motor.")
    return {"cambio": c, "texto": txt, "actual": _f(actual)}


# ------------------------------------------------------------------ caja: flujo por concepto (método directo) y saldo diario por banco
def _directo(ER: pd.DataFrame, PU: pd.DataFrame, ov: pd.Series, meses: list[str]) -> pd.DataFrame:
    d_ov = ov.diff().reindex(meses).fillna(0.0)
    e, p = ER.reindex(meses).fillna(0.0), PU.reindex(meses).fillna(0.0)
    K = [c for _, cs in CONCEPTOS_CAJA for c in cs]
    T = pd.DataFrame(index=meses, columns=K, dtype=float)
    T[K[0]] = (e["Ventas netas de bienes y servicios"] + e["Comisiones por operaciones de cuenta y orden"]
               + e["Otros resultados por ventas de bienes y servicios"] + p["Cuentas por cobrar a clientes"] - d_ov)
    T[K[1]] = e["Costo de bienes vendidos y servicios prestados"] + p["Bienes de cambio"] + p["Proveedores (financiamiento espontáneo)"]
    T[K[2]] = e["Impuesto a las ganancias"] + p["Otros créditos y deudas operativas"]
    T[K[3]] = (e[ESTRUCTURA + ["Otros ingresos y egresos", "Resultado por participaciones en subsidiarias, asociadas y negocios conjuntos"]].sum(1)
               + p["Amortizaciones (no mueven caja)"] + p["Movimientos de patrimonio y diferencia de conversión"])
    T[K[4]] = e["Resultados financieros y por tenencia (incluido el RECPAM)"]
    T[K[5]] = p["Inversiones financieras y participaciones"] + p["Bienes de uso e intangibles (neto de amortización)"]
    T[K[6]] = p["Préstamos"]
    return T


def _bancos_real(d0: str, d1: str) -> pd.DataFrame:
    """Saldo diario real de cada cuenta de caja (1.1.01): pesos acumulados del mayor ÷ dólar del día."""
    def leer():
        con = C.duck(lectura=True)
        a = con.execute("""SELECT CAST(a.fecha AS DATE) f, k.codigo, any_value(k.descripcion) descripcion, sum(a.debe - a.haber) ars
                           FROM asientos a JOIN cat_cuentas k ON k.cuenta = a.cuenta
                           WHERE a.status <> 0 AND k.codigo LIKE '1.1.01%' AND a.asiento NOT IN (SELECT asiento FROM cat_apertura_cierre)
                           GROUP BY 1, 2""").df()
        tc = con.execute("SELECT CAST(fecha AS DATE) f, tc FROM tc_diario WHERE tc > 0 ORDER BY 1").df()
        con.close()
        return a, tc
    a, tc = _memo("bancos_real", leer)
    a["f"] = pd.to_datetime(a.f)
    W = a.pivot_table(index="f", columns="codigo", values="ars", aggfunc="sum").sort_index().fillna(0.0).cumsum()
    dias = pd.date_range(d0, d1, freq="D")
    W = W.reindex(W.index.union(dias)).ffill().reindex(dias).fillna(0.0)
    t = tc.assign(f=pd.to_datetime(tc.f)).set_index("f").tc
    t = t.reindex(t.index.union(dias)).ffill().reindex(dias)
    U = W.div(t.values, axis=0)
    desc = a.groupby("codigo").descripcion.first()
    L = U.stack().rename("saldo_usd").reset_index()
    L.columns = ["fecha", "cuenta", "saldo_usd"]
    L["descripcion"] = L.cuenta.map(desc)
    return L


def caja(p: dict) -> dict:
    cambios, agr = p.get("cambios") or [], p.get("agr", "mes")
    ctx = ES.contexto()
    hasta = ctx["hasta"]
    out = {"hasta": hasta, "agr": agr}
    if agr in ("mes", "trimestre", "ejercicio"):
        S, B = _sim(cambios), ES.base(ctx)
        meses = [m for m in S["ER"].index if m >= DESDE]
        ov_h = _memo("ov_hist", lambda: CB.otros_valores_hist(hasta))
        def conceptos(X):
            ov = pd.concat([ov_h.loc[:hasta], ES._ov(ctx, X["venta"].sum(1))])
            return _directo(X["ER"].drop(columns="tipo"), X["PU"].drop(columns="tipo", errors="ignore"), ov, meses), ov
        T1, ov1 = conceptos(S)
        T0, _ = conceptos(B)
        cols = _columnas(meses, hasta, agr)
        per = [_periodo(m, agr) for m in meses]
        filas = []
        def fila(id_, padre, nivel, nombre, s1, s0, sub=False, stock=False):
            g1 = (s1.groupby(per, sort=False).last() if stock else s1.groupby(per, sort=False).sum())
            g0 = (s0.groupby(per, sort=False).last() if stock else s0.groupby(per, sort=False).sum())
            filas.append({"id": id_, "padre": padre, "nivel": nivel, "nombre": nombre, "concepto": nombre if nivel == 1 else None, "subtotal": sub,
                          "v": [_f(g1[c["p"]]) for c in cols], "base": [_f(g0[c["p"]]) for c in cols],
                          "edit": [bool(c["tipo"] != "real" and abs(g1[c["p"]] - g0[c["p"]]) > 1.0) for c in cols]})
        for sec, cs in CONCEPTOS_CAJA:
            fila("S:" + sec, None, 0, sec, T1[cs].sum(1), T0[cs].sum(1), sub=True)
            for c in cs:
                if len(cs) > 1:
                    fila("C:" + c, "S:" + sec, 1, c, T1[c], T0[c])
        fila("VAR", None, 0, "Variación del disponible", T1.sum(1), T0.sum(1), sub=True)
        disp1 = (S["ESP"]["Caja y bancos"].reindex(meses) - ov1.reindex(meses))
        disp0 = (B["ESP"]["Caja y bancos"].reindex(meses) - pd.concat([ov_h.loc[:hasta], ES._ov(ctx, B["venta"].sum(1))]).reindex(meses))
        fila("DISP", None, 0, "Disponible al cierre", disp1, disp0, sub=True, stock=True)
        fila("DEUDA", None, 0, "Deuda bancaria al cierre", -S["ESP"]["Préstamos y otros pasivos financieros"].reindex(meses),
             -B["ESP"]["Préstamos y otros pasivos financieros"].reindex(meses), sub=True, stock=True)
        out.update(columnas=cols, filas=filas,
                   nota="Método directo desde el resultado y las variaciones del balance (el motor proyecta por el indirecto y lo pasa a directo con "
                        "las mismas fórmulas en lo real y en lo proyectado). Cobros netos de los cheques que quedan en cartera. Disponible = caja y "
                        "bancos del balance menos cartera de cheques, certificados y remesas. La deuda se toma o se cancela para sostener la caja mínima.")
    # saldo por banco: día, semana, mes, trimestre o ejercicio (la base: el reparto diario por banco no se rehace por escenario)
    d0 = p.get("d0") or (pd.Period(hasta, "M") - 1).start_time.strftime("%Y-%m-%d")
    d1 = p.get("d1") or (pd.Period(hasta, "M") + 2).end_time.strftime("%Y-%m-%d")
    if agr in ("trimestre", "ejercicio", "mes") and not p.get("d0"):
        d0 = DESDE + "-01"
        d1 = "2027-10-31"
    fin_real = pd.Period(hasta, "M").end_time.strftime("%Y-%m-%d")
    R = _bancos_real(d0, min(d1, fin_real)) if d0 <= fin_real else pd.DataFrame(columns=["fecha", "cuenta", "saldo_usd", "descripcion"])
    R["tipo"] = "real"
    P = pd.read_parquet(F5 / "caja_diaria.parquet")
    P["fecha"] = pd.to_datetime(P.fecha)
    P = P[(P.fecha >= pd.Timestamp(d0)) & (P.fecha <= pd.Timestamp(d1)) & (P.fecha > pd.Timestamp(fin_real))]
    P["tipo"] = "proy"
    P = P[~P.cuenta.isin({"DISPONIBLE", "TOTAL"})]
    # La cartera de cheques, certificados y remesas se proyecta en conjunto (mismo mes del año anterior × crecimiento de la venta):
    # en lo real también se junta, para que real y proyectado se lean igual y no aparezca un salto que no existe.
    if len(R):
        ov = ~R.cuenta.map(CB._disp)
        R.loc[ov, "cuenta"] = "OTROS VALORES"
        R = R.groupby(["fecha", "cuenta", "tipo"], as_index=False).saldo_usd.sum()
    D = pd.concat([R, P], ignore_index=True)
    D = D[pd.to_datetime(D.fecha).dt.weekday < 5]
    D["fecha"] = pd.to_datetime(D.fecha)

    gr = {"dia": lambda f: f.strftime("%Y-%m-%d"), "semana": lambda f: (f - pd.Timedelta(days=f.weekday())).strftime("%Y-%m-%d"),
          "mes": lambda f: f.strftime("%Y-%m"), "trimestre": lambda f: f"{f.year}-T{(f.month - 1) // 3 + 1}",
          "ejercicio": lambda f: f"EJ{(f.year + (1 if f.month >= 7 else 0)) % 100}"}[agr]
    D["p"] = D.fecha.map(gr)
    pers = list(dict.fromkeys(D.sort_values("fecha").p))
    tipo_p = D.groupby("p").tipo.agg(lambda s: "real" if (s == "real").all() else "proy" if (s == "proy").all() else "mixto")
    # Fase 9 (prueba 2): una cuenta que queda en cero no tiene renglón ese día. Se arma la matriz fecha × cuenta con ceros y se toma el
    # último día de cada período; antes se tomaba el último renglón de cada cuenta y una cuenta vaciada arrastraba un saldo viejo.
    dd = D.pivot_table(index="fecha", columns="cuenta", values="saldo_usd", aggfunc="sum").sort_index().fillna(0.0)
    piv = dd.groupby(dd.index.map(gr)).last().T.reindex(columns=pers)
    cat = _memo("cat_cajas", lambda: _cat_cajas())
    filas_b = []
    def agrega(id_, padre, nivel, nombre, idx, cuenta=None):
        s = piv.reindex(idx).sum() if len(idx) else pd.Series(0.0, index=pers)
        filas_b.append({"id": id_, "padre": padre, "nivel": nivel, "nombre": nombre, "cuenta": cuenta, "subtotal": nivel == 0,
                        "v": [_f(s.get(x)) for x in pers]})
    disp = [c for c in piv.index if CB._disp(c)]
    otros = [c for c in piv.index if not CB._disp(c)]
    agrega("B:DISP", None, 0, "Disponible", disp)
    for grupo in sorted({c[:13] for c in disp}):
        hs = [c for c in disp if c[:13] == grupo and (piv.loc[c].abs() > 0.5).any()]
        if not hs:
            continue
        agrega("G:" + grupo, "B:DISP", 1, cat.get(grupo + ".000", grupo), hs)
        for h in sorted(hs, key=lambda h: -abs(float(piv.loc[h].fillna(0).iloc[-1]))):
            agrega("A:" + h, "G:" + grupo, 2, f"{cat.get(h, h)} · {h}", [h], cuenta=h)
    agrega("B:OV", None, 0, "Cartera de cheques, certificados y remesas", otros)
    agrega("B:TOT", None, 0, "Caja y bancos (total del balance)", list(piv.index))
    out["bancos"] = {"columnas": [{"p": x, "tipo": tipo_p.get(x, "proy")} for x in pers], "filas": filas_b, "d0": d0, "d1": d1,
                     "nota": "Saldo de cada cuenta al último día hábil del período. Real: mayor de Clarion (pesos acumulados ÷ dólar del día) hasta "
                             f"{fin_real}. Proyectado: caja diaria por banco de la Fase 5 (forma diaria de la caja multiescala, total del motor, reparto "
                             "por banco según el tipo de movimiento y pases internos para que ninguna cuenta quede negativa). La cartera de cheques, "
                             "certificados y remesas va en conjunto: se proyecta así (mismo mes del año anterior × crecimiento de la venta); su apertura "
                             "real está en el balance (Caja y bancos). Es la base: el reparto por banco no se rehace con cada escenario."}
    return out


def _cat_cajas() -> dict:
    con = C.duck(lectura=True)
    k = con.execute("SELECT codigo, descripcion FROM cat_cuentas WHERE codigo LIKE '1.1.01%'").df()
    con.close()
    return dict(zip(k.codigo, k.descripcion.str.strip()))


# ------------------------------------------------------------------ escenarios grabados y comparación
def guardar(p: dict) -> dict:
    i = ES.guardar(p["nombre"], p.get("autor") or "", p.get("cambios") or [], p.get("nota") or "")
    return {"id": i, "escenarios": ES.listar()}


def borrar(p: dict) -> dict:
    ES.borrar(int(p["id"]))
    return {"escenarios": ES.listar()}


def listar(p: dict) -> dict:
    return {"escenarios": ES.listar()}


def comparar(p: dict) -> dict:
    ids = [int(x) for x in p.get("ids") or []]
    esc = {e["id"]: e for e in ES.listar()}
    cols = [{"id": 0, "nombre": "Base", "ind": {k: _f(v) for k, v in ES.base()["I"].loc[ES.EJ_FOCO, IND.CLAVE].items()}}]
    for i in ids:
        if i in esc:
            S = _sim(esc[i]["cambios"])
            cols.append({"id": i, "nombre": esc[i]["nombre"], "ind": {k: _f(v) for k, v in S["I"].loc[ES.EJ_FOCO, IND.CLAVE].items()}})
    return {"columnas": cols, "formulas": IND.FORMULAS}


# ------------------------------------------------------------------ mapa de valor: margen NOPAT × rotación por ejercicio
def mapa(p: dict) -> dict:
    cambios = p.get("cambios") or []
    R = pd.read_parquet(F6 / "indicadores_real.parquet")
    pts = []
    for m in R.index:
        if m.endswith("-06") and "2016-06" <= m <= "2026-06":
            f = R.loc[m]
            pts.append({"n": f"EJ{int(m[2:4])}", "tipo": "real", "margen": _f(f.margen), "rotacion": _f(f.rotacion), "roic": _f(f.roic),
                        "eva": _f(f.eva), "ventas": _f(f.ventas), "K": _f(f.K), "wacc": _f(f.wacc)})
    try:
        Pp = pd.read_parquet(F6 / f"indicadores_presupuesto_v{IND.VERSION_PRESUPUESTO}.parquet")
        f = Pp.iloc[-1]
        pts.append({"n": "EJ27 presupuesto v5", "tipo": "presupuesto", "margen": _f(f.margen), "rotacion": _f(f.rotacion), "roic": _f(f.roic),
                    "eva": _f(f.eva), "ventas": _f(f.ventas), "K": _f(f.K), "wacc": _f(f.wacc)})
    except Exception:  # noqa: BLE001 — el presupuesto es opcional en el mapa
        pass
    for nom, X, tipo in (("EJ27 proyectado (base)", ES.base(), "proyectado"),) + ((("EJ27 escenario", _sim(cambios), "escenario"),) if cambios else ()):
        f = X["I"].loc[ES.EJ_FOCO]
        pts.append({"n": nom, "tipo": tipo, "margen": _f(f.margen), "rotacion": _f(f.rotacion), "roic": _f(f.roic), "eva": _f(f.eva),
                    "ventas": _f(f.ventas), "K": _f(f.K), "wacc": _f(f.wacc)})
    return {"puntos": pts, "wacc": _f(ES.base()["I"].at[ES.EJ_FOCO, "wacc"]),
            "nota": "ROIC = margen NOPAT × rotación del capital (ventas ÷ K promedio de 13 cierres). Cada curva une los puntos con el mismo ROIC."}


METODOS = {"estado": estado, "propagar": propagar, "venta": venta, "ops_venta": ops_venta, "estados": estados, "cuentas": cuentas,
           "convertir": convertir, "caja": caja, "guardar": guardar, "borrar": borrar, "listar": listar, "comparar": comparar, "mapa": mapa}


_HUELLA = {"h": None}


def _vigente() -> None:
    """Después de la corrida nocturna cambian los archivos de las fases 4 y 5: se vacían los cachés de escenarios y memos
    (el contexto de escenarios.py se rehace solo con su propia huella)."""
    try:
        h = ES._huella()
    except Exception:  # noqa: BLE001
        return
    if h != _HUELLA["h"]:
        _CACHE.clear(); _MEMO.clear()
        _HUELLA["h"] = h


def atender(pedido: dict) -> dict:
    try:
        _vigente()
        fn = METODOS[pedido["metodo"]]
        return {"id": pedido.get("id"), "ok": True, "r": fn(pedido.get("params") or {})}
    except Exception as e:  # noqa: BLE001 — el error vuelve a la pantalla, el servicio sigue vivo
        traceback.print_exc(file=sys.stderr)
        return {"id": pedido.get("id"), "ok": False, "error": f"{type(e).__name__}: {e}"}


def servir() -> None:
    ES.contexto(log=lambda *a: print(*a, file=sys.stderr))
    ES.base()
    sys.stdout.write(json.dumps({"id": None, "ok": True, "r": {"listo": True}}) + "\n")
    sys.stdout.flush()
    for linea in sys.stdin:
        linea = linea.strip()
        if not linea:
            continue
        try:
            pedido = json.loads(linea)
        except json.JSONDecodeError as e:
            r = {"id": None, "ok": False, "error": f"pedido inválido: {e}"}
        else:
            r = atender(pedido)
        sys.stdout.write(json.dumps(r, ensure_ascii=False, default=_f) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    if "--prueba" in sys.argv:
        cam = [{"tipo": "venta", "nodo": "Plaza: Piedritas", "periodo": "EJ27", "modo": "pct", "valor": 0.10}]
        for met, par in (("estado", {}), ("propagar", {"cambios": cam}), ("venta", {"cambios": cam, "agr": "trimestre"}),
                         ("venta", {"dim": "familia", "agr": "ejercicio"}), ("ops_venta", {"nodo": "Plaza: Piedritas", "desde": "2026-10", "hasta": "2026-10"}),
                         ("estados", {"cambios": cam, "agr": "ejercicio"}), ("cuentas", {"estado": "ER", "linea": "Gastos de logística", "desde": "2026-10", "hasta": "2026-10"}),
                         ("cuentas", {"estado": "ESP", "rubro": "Bienes de cambio", "desde": "2026-10", "hasta": "2026-10"}),
                         ("convertir", {"linea": "Costo de bienes vendidos y servicios prestados", "periodo": "2027-03", "valor": -9e6}),
                         ("caja", {"agr": "mes"}), ("caja", {"agr": "dia"}), ("mapa", {"cambios": cam}), ("comparar", {"ids": []})):
            t = time.time()
            r = atender({"id": 1, "metodo": met, "params": par})
            txt = json.dumps(r, ensure_ascii=False, default=_f)
            print(f"{met:10s} {'ok ' if r['ok'] else 'ERR'} {time.time() - t:5.1f} s {len(txt) / 1e3:7.0f} kB  {'' if r['ok'] else r['error']}")
    else:
        servir()
