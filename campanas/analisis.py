"""Arma el análisis completo campaña contra campaña: ventanas, puentes, clientes, plazas, contexto y diagnóstico."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import contexto as X
from . import datos as D
from . import deudores as B
from . import motor as M


def _f(x):
    if x is None:
        return None
    try:
        x = float(x)
    except Exception:
        return None
    return None if (np.isnan(x) or np.isinf(x)) else x


def opciones() -> dict:
    v = D.ventas(); hoy = D.corte(); p = D.param()
    y_act = hoy.year if hoy.month >= p["fina_ini"] else hoy.year - 1
    camps = [{"y": y, "nombre": f"{y}/{str(y + 1)[2:]}"} for y in range(y_act, max(v.fecha.min().year, 2013) - 1, -1)]
    return {"campanias": camps, "actual": y_act, "grupos": M.GRUPOS, "rubros": D.RUBROS,
            "plazas": sorted(v.plaza.dropna().unique().tolist()), "cultivos": sorted([c for c in v.cultivo.dropna().unique()]),
            "param": p, "corte": hoy.date().isoformat(), "corrimientos": M.corrimientos(p), "clarion": D.estado_clarion()}


def comparar(grupo="total", y=None, base=None, modo="auto", rubro=None, plaza=None, cond=None, cultivo=None, detalle=True) -> dict:
    o = opciones()
    y = int(y or o["actual"]); base = int(base or (y - 1))
    v = D.ventas()
    w = M.ventanas(grupo, y, base, modo)
    filt = {"rubro": rubro or None, "plaza": plaza or None, "cond": cond or None, "cultivo": cultivo or None}
    a = M.seleccion(v, grupo, w["A"], **filt); b = M.seleccion(v, grupo, w["B"], **filt)
    hist = v[v.fecha < w["B"]["_d"][0]]
    pvm = M.puente_pvm(a, b, hist)
    cl, jc = M.puente_clientes(a, b, hist)
    out = {"ventanas": {k: ({kk: vv for kk, vv in w[k].items() if kk != "_d"} if isinstance(w[k], dict) else w[k]) for k in w},
           "filtros": filt, "pvm": pvm, "clientes": cl, "margen": M.margen(a, b)}
    # estado de cada artículo para el cruce
    est = _estado_articulos(a, b)
    out["cruce"] = M.cruce(a, b, jc, est)
    # por rubro
    out["rubros"] = []
    for r, nom in D.RUBROS.items():
        if rubro and int(rubro) != r:
            continue
        aa, bb = a[a.rub == r], b[b.rub == r]
        if aa.usd.sum() == 0 and bb.usd.sum() == 0:
            continue
        p = M.puente_pvm(aa, bb, hist)
        out["rubros"].append({"rubro": nom, **{k: p[k] for k in ["venta_a", "venta_b", "delta", "precio", "cantidad", "nuevos", "discontinuados", "irregulares", "idx_precio", "idx_cantidad", "cobertura"]},
                              **{f"mg_{k}": vv for k, vv in M.margen(aa, bb).items() if k in ("mg_a", "mg_b")}})
    if not detalle:
        return out
    # contexto
    clim_a, clim_b = {r["plaza"]: r for r in X.clima(w["A"])}, {r["plaza"]: r for r in X.clima(w["B"])}
    tk = X.granos_por_cliente(y)
    tkp = _granos_plaza(y)
    # plazas
    filas = []
    for pl in sorted(set(a.plaza) | set(b.plaza)):
        aa, bb = a[a.plaza == pl], b[b.plaza == pl]
        p = M.puente_pvm(aa, bb); c, _ = M.puente_clientes(aa, bb, hist[hist.plaza == pl])
        ca, cb = clim_a.get(pl, {}), clim_b.get(pl, {})
        g = tkp.get(pl, {})
        filas.append({"plaza": pl, "venta_a": p["venta_a"], "venta_b": p["venta_b"], "delta": p["delta"],
                      "var": p["delta"] / p["venta_b"] if p["venta_b"] else None, "precio": p["precio"], "cantidad": p["cantidad"],
                      "nuevos_art": p["nuevos"], "disc_art": p["discontinuados"], "cli_nuevos": c["nuevos"] + c["recuperados"], "cli_perdidos": c["perdidos"],
                      "lluvia_a": ca.get("lluvia"), "anom_lluvia_a": ca.get("anom_lluvia"), "anom_lluvia_b": cb.get("anom_lluvia"),
                      "anom_lluvia_previa_a": ca.get("anom_lluvia_previa"), "anom_suelo_a": ca.get("anom_suelo"), "anom_suelo_b": cb.get("anom_suelo"),
                      "suelo_hoy": ca.get("suelo_hoy"), "granos_kg_a": g.get("a"), "granos_kg_b": g.get("b"),
                      "granos_var": (g["a"] / g["b"] - 1) if g.get("b") else None})
    out["plazas"] = filas
    out["corr_plazas"] = _corr_plazas(filas)
    # clientes: perdidos y nuevos con motivo probable
    out["perdidos"], out["motivos"] = _perdidos(a, b, jc, v, w, tk)
    out["nuevos_top"] = _nuevos(jc, a, tk)
    out["retenidos_caen"] = _retenidos(jc, a, b, tk)
    out["deudores"] = _deudores_cruce(jc)
    out["contexto"] = {"clima_a": list(clim_a.values()), "clima_b": list(clim_b.values()),
                       "mercados_a": X.mercados(w["A"]), "mercados_b": X.mercados(w["B"]),
                       "precios_desab_a": X.precios_desab(a), "precios_desab_b": X.precios_desab(b),
                       "macro_a": X.macro(w["A"]), "macro_b": X.macro(w["B"]), "cosecha": X.cosecha(y, filt)}
    out["curva"] = M.curva(v, grupo, y, filt)
    out["ritmo"] = _ritmo(v, grupo, y, filt) if w["en_curso"] else None
    out["diagnostico"] = diagnostico(out)
    return _limpio(out)


def _estado_articulos(a, b) -> pd.Series:
    g1 = a.groupby("art").agg(q1=("cant", "sum"), v1=("usd", "sum")); g0 = b.groupby("art").agg(q0=("cant", "sum"), v0=("usd", "sum"))
    j = g1.join(g0, how="outer").fillna(0)
    com = (j.q1 > 0) & (j.q0 > 0) & (j.v1 > 0) & (j.v0 > 0)
    return pd.Series(np.select([com, ~com & (j.v0.abs() < 1) & (j.v1 > 0), ~com & (j.v1.abs() < 1) & (j.v0 > 0)],
                               ["comparable", "nuevo", "discontinuado"], "irregular"), index=j.index)


def _granos_plaza(y) -> dict:
    t = D.granos()
    if t.empty:
        return {}
    ca, cb = D.nombre_cosecha(y - 1), D.nombre_cosecha(y - 2)
    g = t[t.cosecha.isin([ca, cb])].pivot_table(index="plaza", columns="cosecha", values="kg", aggfunc="sum").fillna(0)
    return {p: {"a": float(r.get(ca, 0)), "b": float(r.get(cb, 0))} for p, r in g.iterrows()}


def _corr_plazas(filas) -> list[dict]:
    d = pd.DataFrame(filas)
    d = d[d.venta_b.fillna(0) > 50000]
    out = []
    for c, n in [("anom_lluvia_a", "Lluvia en la ventana (anomalía)"), ("anom_lluvia_previa_a", "Lluvia de los 90 días previos"),
                 ("anom_suelo_a", "Humedad del suelo (anomalía)"), ("granos_var", "Granos recibidos de la cosecha previa")]:
        if c in d and d[c].notna().sum() >= 5:
            x = d[["var", c]].dropna()
            out.append({"factor": n, "r": _f(x["var"].rank().corr(x[c].rank())), "n": int(len(x))})
    return out


def _motivo(r) -> str:
    if r.get("sit") and r["sit"] >= 3:
        return "Crédito: situación BCRA ≥ 3"
    if r.get("cheques_impagos"):
        return "Crédito: cheques rechazados impagos"
    if r.get("sit") == 2 or (r.get("sit") and r.get("sit_hace_12m") and r["sit"] > r["sit_hace_12m"]):
        return "Crédito: empeoró en el BCRA"
    if (r.get("otros_rubros") or 0) > 0:
        return "Sigue comprando otros rubros: perdimos el rubro"
    if (r.get("kg_actual") or 0) + (r.get("kg_a") or 0) > 0:
        return "Sigue entregando granos: compra insumos en otro lado"
    if (r.get("fuera_ventana") or 0) > 0:
        return "Compró fuera de la ventana: calendario"
    return "Dejó de operar con DESAB"


def _perdidos(a, b, jc, v, w, tk):
    cli = D.clientes(); NOM = cli["nombre"].to_dict() if "nombre" in cli else {}; deu = B.por_cliente()
    per = jc[jc.estado == "perdido"].sort_values("v0", ascending=False)
    d0a, d1a = w["A"]["_d"][0], w["A"]["_d"][1]
    otros = v[(v.fecha >= d0a) & (v.fecha < d1a) & (v.usd > 0)].groupby("idcli").usd.sum()   # cualquier insumo en la ventana A
    en_a = a.groupby("idcli").usd.sum()
    fuera = v[(v.fecha >= d0a - pd.DateOffset(months=2)) & (v.fecha < d1a + pd.DateOffset(months=1)) & (v.usd > 0)].groupby("idcli").usd.sum()
    filas = []
    for i, r in per.iterrows():
        f = {"idcli": int(i), "venta_b": float(r.v0), "nombre": NOM.get(int(i)),
             "plaza": b[b.idcli == i].plaza.mode().iat[0] if (b.idcli == i).any() else None,
             "otros_rubros": float(otros.get(i, 0) - en_a.get(i, 0)), "fuera_ventana": float(fuera.get(i, 0) - otros.get(i, 0)),
             "kg_a": float(tk.kg_a.get(i, 0)) if len(tk) else 0, "kg_b": float(tk.kg_b.get(i, 0)) if len(tk) else 0,
             "kg_actual": float(tk.kg_actual.get(i, 0)) if len(tk) else 0}
        if not deu.empty and i in deu.index:
            d = deu.loc[i]
            f.update({"sit": _i(d.sit_max), "sit_hace_12m": _i(d.sit_hace_12m), "deuda_miles": _f(d.monto), "cheques_impagos": _i(d.cheques_impagos), "bcra": True})
        f["motivo"] = _motivo(f)
        filas.append(f)
    df = pd.DataFrame(filas)
    mot = []
    if not df.empty:
        g = df.groupby("motivo").agg(n=("idcli", "size"), venta=("venta_b", "sum")).sort_values("venta", ascending=False)
        mot = [{"motivo": k, "clientes": int(x.n), "venta_b": float(x.venta)} for k, x in g.iterrows()]
    return filas[:60], mot


def _i(x):
    try:
        return None if pd.isna(x) else int(x)
    except Exception:
        return None


def _nuevos(jc, a, tk):
    cli = D.clientes(); NOM = cli["nombre"].to_dict() if "nombre" in cli else {}
    n = jc[jc.estado.isin(["nuevo", "recuperado"])].sort_values("v1", ascending=False).head(30)
    return [{"idcli": int(i), "nombre": NOM.get(int(i)), "venta_a": float(r.v1), "estado": r.estado,
             "plaza": a[a.idcli == i].plaza.mode().iat[0] if (a.idcli == i).any() else None,
             "kg_a": float(tk.kg_a.get(i, 0)) if len(tk) else 0} for i, r in n.iterrows()]


def _retenidos(jc, a, b, tk):
    cli = D.clientes(); NOM = cli["nombre"].to_dict() if "nombre" in cli else {}
    r = jc[jc.estado == "retenido"].sort_values("delta").head(30)
    return [{"idcli": int(i), "nombre": NOM.get(int(i)), "venta_a": float(x.v1), "venta_b": float(x.v0), "delta": float(x.delta),
             "kg_a": float(tk.kg_a.get(i, 0)) if len(tk) else 0, "kg_b": float(tk.kg_b.get(i, 0)) if len(tk) else 0} for i, x in r.iterrows()]


def _deudores_cruce(jc) -> dict:
    deu = B.por_cliente()
    if deu.empty:
        return {"disponible": False}
    j = jc.join(deu[["sit_max", "sit_hace_12m", "cheques_impagos"]], how="left")
    j["grupo_sit"] = np.select([j.sit_max.isna(), j.sit_max.fillna(0) <= 1, j.sit_max == 2], ["Sin consultar", "Normal o sin deuda", "Situación 2"], "Situación 3 o peor")
    t = j.groupby(["grupo_sit", "estado"]).agg(n=("delta", "size"), delta=("delta", "sum")).reset_index()
    return {"disponible": True, "filas": [{"situacion": r.grupo_sit, "estado": r.estado, "clientes": int(r.n), "delta": float(r.delta)} for r in t.itertuples()]}


def _ritmo(v, grupo, y, filt) -> dict:
    """Campaña en curso: qué parte de la campaña completa se suele haber vendido a esta fecha y la proyección por ritmo."""
    p = D.param(); hoy = D.corte(); fr = []
    for yy in range(y - 1, y - 6, -1):
        t0, t1 = M.ventana_base("total", yy, p)
        a0, a1 = M.ventana_base(grupo, yy, p)
        w_full = {"_d": (a0, a1, t0, t1)}
        ref = hoy - pd.DateOffset(years=y - yy)
        w_hoy = {"_d": (a0, min(ref + pd.Timedelta(days=1), a1), t0, min(ref + pd.Timedelta(days=1), t1))}
        tot = M.seleccion(v, grupo, w_full, **filt).usd.sum(); par = M.seleccion(v, grupo, w_hoy, **filt).usd.sum()
        if tot > 0:
            fr.append({"campania": f"{yy}/{str(yy + 1)[2:]}", "avance": float(par / tot), "total": float(tot)})
    t0, t1 = M.ventana_base("total", y, p); a0, a1 = M.ventana_base(grupo, y, p)
    hoy_v = M.seleccion(v, grupo, {"_d": (a0, min(hoy + pd.Timedelta(days=1), a1), t0, min(hoy + pd.Timedelta(days=1), t1))}, **filt).usd.sum()
    med = float(np.median([f["avance"] for f in fr])) if fr else None
    return {"historia": fr, "avance_mediano": med, "venta_a_la_fecha": float(hoy_v),
            "proyeccion": float(hoy_v / med) if med else None, "rango": [float(hoy_v / max(f["avance"] for f in fr)), float(hoy_v / min(f["avance"] for f in fr))] if fr and min(f["avance"] for f in fr) > 0 else None}


def diagnostico(o: dict) -> list[str]:
    """Lectura automática con números (sin IA): ordena los efectos por tamaño y marca las relaciones más claras."""
    p, c, m = o["pvm"], o["clientes"], o["margen"]
    w = o["ventanas"]; A, Bv = w["A"], w["B"]
    k = lambda x: f"{x / 1e3:,.0f} mil USD".replace(",", ".") if abs(x) < 1e6 else f"{x / 1e6:,.2f} M USD".replace(".", ",")
    pc = lambda x: "–" if x is None else f"{x * 100:+.1f} %".replace(".", ",")
    t = []
    var = p["delta"] / p["venta_b"] if p["venta_b"] else None
    t.append(f"Se compara {A['campania']} ({A['desde']} a {A['hasta']}, {len(A['meses'])} meses) contra {Bv['campania']} ({Bv['desde']} a {Bv['hasta']}). "
             f"Venta {k(p['venta_a'])} contra {k(p['venta_b'])}: {pc(var)}.")
    if A.get("corrimiento_meses") or Bv.get("corrimiento_meses"):
        t.append(f"Siembra corrida: la ventana de {A['campania']} se movió {A['corrimiento_meses'] or 0} mes(es) y la de {Bv['campania']} "
                 f"{Bv['corrimiento_meses'] or 0}, según la fecha mediana de venta de semilla de maíz y soja.")
    ef = {"precio": p["precio"], "cantidad": p["cantidad"], "artículos nuevos": p["nuevos"], "artículos discontinuados": p["discontinuados"],
          "clientes nuevos y recuperados": c["nuevos"] + c["recuperados"], "clientes perdidos": c["perdidos"]}
    orden = sorted(ef.items(), key=lambda x: -abs(x[1]))
    t.append("Efectos más grandes: " + "; ".join(f"{n} {k(x)}" for n, x in orden[:4]) + ". (Precio, cantidad y artículos suman la variación; "
             "clientes es otra forma de abrir la misma variación.)")
    if p.get("idx_precio") is not None:
        t.append(f"En los artículos vendidos en las dos campañas ({pc(p['cobertura']).replace('+', '')} de la venta actual) el precio "
                 f"varió {pc(p['idx_precio'])} y la cantidad {pc(p['idx_cantidad'])}.")
    if p["nuevos"] > 0:
        t.append(f"Artículos nuevos: {k(p['nuevos'])}, de los cuales {k(p['nuevos_sustitutos'])} reemplazan a una línea que ya se vendía "
                 f"y {k(p['nuevos_linea_nueva'])} son líneas nuevas; {k(p['nuevos_lanzamiento'])} nunca se habían vendido.")
    t.append(f"Clientes: {c['n_a']} compraron contra {c['n_b']}. Perdidos {c['n_perdidos']} ({k(c['perdidos'])}), nuevos {c['n_nuevos']} "
             f"({k(c['nuevos'])}) y recuperados {c['n_recuperados']} ({k(c['recuperados'])}); los retenidos que bajaron restan {k(c['retenidos_bajan'])} "
             f"y los que subieron suman {k(c['retenidos_suben'])}. Los 10 clientes que más cayeron explican {k(c['concentracion_caida_10'])}.")
    if o.get("motivos"):
        mm = o["motivos"][0]
        t.append(f"Motivo probable más frecuente entre los perdidos (por venta): «{mm['motivo']}» ({mm['clientes']} clientes, {k(mm['venta_b'])}).")
    if m.get("mg_a") is not None and m.get("mg_b") is not None:
        t.append(f"Margen bruto {pc(m['mg_a']).replace('+', '')} contra {pc(m['mg_b']).replace('+', '')}: efecto volumen {k(m['ef_volumen'])}, efecto tasa {k(m['ef_tasa'])}.")
    if o.get("ritmo") and o["ritmo"].get("proyeccion"):
        r = o["ritmo"]
        t.append(f"Campaña en curso: a esta fecha normalmente se vendió el {r['avance_mediano'] * 100:.0f} % de la campaña; por ese ritmo, "
                 f"{A['campania']} terminaría cerca de {k(r['proyeccion'])} (rango {k(r['rango'][0])} a {k(r['rango'][1])}) contra {k(r['historia'][0]['total'])} de {r['historia'][0]['campania']}." if r.get("rango") else "")
    cp = [x for x in o.get("corr_plazas", []) if x.get("r") is not None and abs(x["r"]) >= 0.4]
    for x in cp:
        t.append(f"Entre plazas, la variación de la venta se mueve {'con' if x['r'] > 0 else 'contra'} {x['factor'].lower()} (r = {x['r']:.2f}, {x['n']} plazas).")
    cs = o["contexto"]["cosecha"]
    if cs.get("disponible") and cs["a"]:
        tot_a = sum(x["kg"] for x in cs["a"].values()); tot_b = sum(x["kg"] for x in cs["b"].values()) or None
        if tot_b:
            t.append(f"Granos recibidos de la cosecha {cs['previa_a'][:2]}/{cs['previa_a'][2:]}: {tot_a / 1e6:,.1f} millones de kg contra {tot_b / 1e6:,.1f} de la anterior ({pc(tot_a / tot_b - 1)}).".replace(",", "."))
    return [x for x in t if x]


def _limpio(o):
    if isinstance(o, dict):
        return {k: _limpio(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_limpio(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return _f(o)
    if isinstance(o, (pd.Timestamp,)):
        return o.isoformat()
    return o


def cliente(idcli: int, y: int, base: int, grupo="total") -> dict:
    """Ficha de un cliente: compra por rubro en las dos campañas, granos entregados y situación BCRA."""
    v = D.ventas(); w = M.ventanas(grupo, y, base)
    a = M.seleccion(v, grupo, w["A"]); b = M.seleccion(v, grupo, w["B"])
    a, b = a[a.idcli == idcli], b[b.idcli == idcli]
    rub = pd.concat([a.groupby("rub").usd.sum().rename("a"), b.groupby("rub").usd.sum().rename("b")], axis=1).fillna(0)
    cli = D.clientes(); deu = B.por_cliente(); tk = D.granos(); NOM = cli["nombre"].to_dict() if "nombre" in cli else {}
    g = tk[tk.idcli == idcli].groupby(["cosecha", "cultivo"]).agg(kg=("kg", "sum"), mh=("kg_mh", "sum")).reset_index() if not tk.empty else pd.DataFrame()
    hist = v[v.idcli == idcli].groupby(v.fecha.dt.year).usd.sum()
    d = deu.loc[idcli].to_dict() if (not deu.empty and idcli in deu.index) else None
    if d:
        d.pop("cuit", None)
    return _limpio({"idcli": idcli, "nombre": NOM.get(int(idcli)),
                    "localidad": (cli["localidad"].to_dict().get(int(idcli)) if "localidad" in cli else None),
                    "rubros": [{"rubro": D.RUBROS.get(int(k)), "a": float(r.a), "b": float(r.b)} for k, r in rub.iterrows()],
                    "granos": g.to_dict("records") if len(g) else [], "compra_por_anio": {int(k): float(x) for k, x in hist.items()}, "bcra": d})
