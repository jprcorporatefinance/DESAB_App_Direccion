"""Campaña contra campaña: ventanas por cultivo, corrimiento de la siembra y puentes de venta.

Ventanas (editables en Parámetros):
  · Fina Y        insumos de marzo a julio del año Y (barbecho y siembra de trigo y cebada) + semillas de trigo y cebada.
  · Gruesa Y/Y+1  insumos de agosto de Y a febrero de Y+1 (barbecho, siembra y protección de maíz, soja, girasol y sorgo)
                  + semillas de esas especies vendidas de marzo de Y a febrero de Y+1.
  · Campaña Y/Y+1 todo lo vendido de marzo de Y a febrero de Y+1.
Corrimiento: en cada campaña cerrada se mide la fecha mediana de venta de semilla de maíz y soja contra la mediana de las
campañas anteriores; si la siembra se adelantó o atrasó, la ventana se corre un mes (como máximo, editable) para que la
venta no quede en la campaña que no es. La campaña en curso se compara «a la fecha»: mismo tramo transcurrido desde el
inicio de la ventana en las dos campañas. Siempre se informan los meses usados.
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from . import datos as D

GRUPOS = {"total": "Campaña completa", "gruesa": "Gruesa (maíz, soja, girasol, sorgo)", "fina": "Fina (trigo, cebada)"}
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def _f(y, m):
    while m > 12:
        y, m = y + 1, m - 12
    while m < 1:
        y, m = y - 1, m + 12
    return pd.Timestamp(y, m, 1)


def ventana_base(grupo: str, y: int, p: dict | None = None, corr: int = 0) -> tuple[pd.Timestamp, pd.Timestamp]:
    """[desde, hasta) de la ventana de insumos del grupo para la campaña que empieza en y, corrida corr meses."""
    p = p or D.param()
    if grupo == "fina":
        a, b = _f(y, p["fina_ini"]), _f(y, p["gruesa_ini"])
    elif grupo == "gruesa":
        a, b = _f(y, p["gruesa_ini"]), _f(y + 1, p["fin"] + 1)
    else:
        a, b = _f(y, p["fina_ini"]), _f(y + 1, p["fin"] + 1)
    return a + pd.DateOffset(months=corr), b + pd.DateOffset(months=corr)


def _mediana_siembra(v: pd.DataFrame, y: int, p: dict) -> float | None:
    """Día (desde el 1/1 de y) en que se llegó a la mitad de la venta de semilla de maíz y soja de la campaña y/y+1."""
    a, b = ventana_base("total", y, p)
    s = v[(v.rub == 3) & v.cultivo.isin(["Maíz", "Soja"]) & (v.fecha >= a - pd.DateOffset(months=1)) & (v.fecha < b) & (v.usd > 0)]
    if s.usd.sum() < 50000:
        return None
    s = s.groupby("fecha").usd.sum().sort_index().cumsum()
    t = s.index[np.searchsorted(s.values, s.values[-1] / 2)]
    return float((t - pd.Timestamp(y, 1, 1)).days)


def corrimientos(p: dict | None = None) -> dict:
    """{y: {"dias": desvío de la mediana de siembra contra el promedio de las 5 campañas previas, "meses": corrimiento aplicado}}."""
    p = p or D.param()
    v = D.ventas(); hoy = D.corte()
    k = ("corr", tuple(sorted(p.items())), hoy)
    if D._cache.get("corr_k") == k:
        return D._cache["corr"]
    med = {}
    for y in range(v.fecha.min().year, hoy.year + 1):
        if ventana_base("total", y, p)[1] <= hoy:              # sólo campañas cerradas
            m = _mediana_siembra(v, y, p)
            if m is not None:
                med[y] = m
    out = {}
    for y, m in med.items():
        prev = [med[x] for x in range(y - 5, y) if x in med]
        if len(prev) >= 2:
            d = m - float(np.median(prev))
            u = p.get("umbral_dias", 30)
            mm = int(np.clip(np.sign(d) * (abs(d) // u), -p["max_corrimiento"], p["max_corrimiento"])) if p.get("ajuste") else 0
            out[y] = {"dias": round(d), "meses": mm, "mediana": (pd.Timestamp(y, 1, 1) + pd.Timedelta(days=m)).date().isoformat()}
    D._cache["corr"] = out; D._cache["corr_k"] = k
    return out


def ventanas(grupo: str, y: int, base: int, modo: str = "auto") -> dict:
    """Ventanas efectivas de las dos campañas, con el corte «a la fecha» si la campaña y no terminó."""
    p = D.param(); hoy = D.corte(); cr = corrimientos(p)
    en_curso = ventana_base(grupo, y, p)[1] > hoy + pd.Timedelta(days=1)
    if modo == "auto":
        modo = "fecha" if en_curso else "completa"
    # «a la fecha» compara las mismas fechas del calendario: el adelanto o atraso de la campaña en curso todavía no se
    # conoce y se lee en la curva de avance y en el ritmo. El corrimiento sólo se aplica a campañas completas y cerradas.
    ca = cr.get(y, {}).get("meses", 0) if modo == "completa" else 0
    cb = cr.get(base, {}).get("meses", 0) if modo == "completa" else 0
    a0, a1 = ventana_base(grupo, y, p, ca); b0, b1 = ventana_base(grupo, base, p, cb)
    t0, t1 = ventana_base("total", y, p, ca); u0, u1 = ventana_base("total", base, p, cb)
    if modo == "fecha":
        ref = min(hoy + pd.Timedelta(days=1), a1)
        trans = ref - a0 if ref > a0 else pd.Timedelta(0)
        corte_a, corte_b = ref, min(b0 + trans, b1)
        # las semillas de la gruesa y la fina usan la ventana anual; se cortan en la misma fecha equivalente
        sc_a, sc_b = ref, u0 + (ref - t0)
    else:
        corte_a, corte_b, sc_a, sc_b = a1, b1, t1, u1
    def meses(d0, d1):
        out, x = [], d0
        while x < d1:
            out.append(f"{MESES[x.month - 1]}-{str(x.year)[2:]}"); x = x + pd.DateOffset(months=1)
        return out
    def info(d0, d1, c, s0, s1, corr, yy):
        hasta = c - pd.Timedelta(days=1)
        return {"campania": f"{yy}/{str(yy + 1)[2:]}", "desde": d0.date().isoformat(), "hasta": hasta.date().isoformat(),
                "ventana_completa": [d0.date().isoformat(), (d1 - pd.Timedelta(days=1)).date().isoformat()],
                "semillas": [s0.date().isoformat(), (s1 - pd.Timedelta(days=1)).date().isoformat()],
                "meses": meses(d0, c), "corrimiento_meses": corr, "corrimiento_dias": cr.get(yy, {}).get("dias"),
                "_d": (d0, c, s0, s1)}
    return {"grupo": grupo, "modo": modo, "en_curso": bool(en_curso), "corte_datos": hoy.date().isoformat(),
            "A": info(a0, a1, corte_a, t0, sc_a, ca, y), "B": info(b0, b1, corte_b, u0, sc_b, cb, base)}


def seleccion(v: pd.DataFrame, grupo: str, w: dict, rubro=None, plaza=None, cond=None, cultivo=None) -> pd.DataFrame:
    """Renglones de venta que caen en la ventana w (una de las dos de ventanas()) y cumplen los filtros."""
    d0, d1, s0, s1 = w["_d"]
    if grupo == "total":
        m = (v.fecha >= d0) & (v.fecha < d1)
    else:
        es_sem = v.grupo_sem.notna()
        m = (~es_sem & (v.fecha >= d0) & (v.fecha < d1)) | ((v.grupo_sem == grupo) & (v.fecha >= s0) & (v.fecha < s1))
    if rubro:
        m &= v.rub == int(rubro)
    if plaza:
        m &= v.plaza == plaza
    if cond:
        m &= v.cond == cond
    if cultivo:
        m &= v.cultivo == cultivo
    return v[m]


# ------------------------------------------------------------------ puentes
def puente_pvm(a: pd.DataFrame, b: pd.DataFrame, historia: pd.DataFrame | None = None) -> dict:
    """ΔV = precio + cantidad (artículos comparables) + artículos nuevos − discontinuados + irregulares. Exacto."""
    g1 = a.groupby("art").agg(q1=("cant", "sum"), v1=("usd", "sum"), prod=("prod", "first"), nom=("articulo", "first"))
    g0 = b.groupby("art").agg(q0=("cant", "sum"), v0=("usd", "sum"), prod0=("prod", "first"), nom0=("articulo", "first"))
    j = g1.join(g0, how="outer")
    j[["q1", "v1", "q0", "v0"]] = j[["q1", "v1", "q0", "v0"]].fillna(0)
    j["prod"] = j["prod"].fillna(j.prod0); j["nom"] = j["nom"].fillna(j.nom0)
    com = (j.q1 > 0) & (j.q0 > 0) & (j.v1 > 0) & (j.v0 > 0)
    p0 = (j.v0 / j.q0).where(com); p1 = (j.v1 / j.q1).where(com)
    j["ef_precio"] = ((p1 - p0) * j.q1).where(com, 0.0)
    j["ef_cant"] = ((j.q1 - j.q0) * p0).where(com, 0.0)
    nuevo = ~com & (j.v0.abs() < 1) & (j.v1 > 0)
    disc = ~com & (j.v1.abs() < 1) & (j.v0 > 0)
    irr = ~com & ~nuevo & ~disc
    lineas_b = set(j[j.v0 > 0]["prod"])
    vistos = set(historia.art) if historia is not None else set()
    j["estado"] = np.select([com, nuevo, disc], ["comparable", "nuevo", "discontinuado"], "irregular")
    sust = nuevo & j["prod"].isin(lineas_b)
    lanz = nuevo & ~j.index.isin(vistos)
    V1, V0 = float(j.v1.sum()), float(j.v0.sum())
    q1p0 = float((j.q1 * p0).where(com, 0).sum()); v0c = float(j.v0.where(com, 0).sum()); v1c = float(j.v1.where(com, 0).sum())
    r = {"venta_a": V1, "venta_b": V0, "delta": V1 - V0,
         "precio": float(j.ef_precio.sum()), "cantidad": float(j.ef_cant.sum()),
         "nuevos": float(j.v1.where(nuevo, 0).sum()), "nuevos_sustitutos": float(j.v1.where(sust, 0).sum()),
         "nuevos_linea_nueva": float(j.v1.where(nuevo & ~sust, 0).sum()), "nuevos_lanzamiento": float(j.v1.where(lanz, 0).sum()),
         "discontinuados": -float(j.v0.where(disc, 0).sum()), "irregulares": float((j.v1 - j.v0).where(irr, 0).sum()),
         "idx_precio": v1c / q1p0 - 1 if q1p0 else None, "idx_cantidad": q1p0 / v0c - 1 if v0c else None,
         "cobertura": v1c / V1 if V1 else None, "n_comparables": int(com.sum()), "n_nuevos": int(nuevo.sum()), "n_discontinuados": int(disc.sum())}
    lin = j.groupby("prod").agg(v1=("v1", "sum"), v0=("v0", "sum"), precio=("ef_precio", "sum"), cantidad=("ef_cant", "sum"))
    lin["delta"] = lin.v1 - lin.v0; lin["mezcla"] = lin.delta - lin.precio - lin.cantidad
    lin = lin.reindex(lin.delta.abs().sort_values(ascending=False).index)
    r["lineas"] = [{"linea": k, **{c: float(x[c]) for c in ["v1", "v0", "delta", "precio", "cantidad", "mezcla"]}} for k, x in lin.head(40).iterrows()]
    top_n = j[nuevo].sort_values("v1", ascending=False).head(15)
    r["top_nuevos"] = [{"articulo": x.nom, "linea": x["prod"], "venta": float(x.v1), "sustituto": bool(x["prod"] in lineas_b),
                        "lanzamiento": bool(i not in vistos)} for i, x in top_n.iterrows()]
    top_d = j[disc].sort_values("v0", ascending=False).head(15)
    r["top_discontinuados"] = [{"articulo": x.nom, "linea": x["prod"], "venta_b": float(x.v0)} for _, x in top_d.iterrows()]
    return r


def puente_clientes(a: pd.DataFrame, b: pd.DataFrame, historia: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    """ΔV por clientes: nuevos (primera vez o recuperados), perdidos, retenidos que suben o bajan; y el cruce con artículos."""
    c1 = a.groupby("idcli").usd.sum(); c0 = b.groupby("idcli").usd.sum()
    j = pd.concat([c1.rename("v1"), c0.rename("v0")], axis=1).fillna(0)
    j = j[(j.v1.abs() >= 1) | (j.v0.abs() >= 1)]
    antes = set(historia.idcli)
    j["estado"] = np.select([(j.v0.abs() < 1) & (j.v1 > 0), (j.v1.abs() < 1) & (j.v0 > 0)], ["nuevo", "perdido"], "retenido")
    j.loc[(j.estado == "nuevo") & j.index.isin(antes), "estado"] = "recuperado"
    j["delta"] = j.v1 - j.v0
    ret = j[j.estado == "retenido"]
    r = {"n_a": int((j.v1 > 1).sum()), "n_b": int((j.v0 > 1).sum()),
         "nuevos": float(j.v1[j.estado == "nuevo"].sum()), "n_nuevos": int((j.estado == "nuevo").sum()),
         "recuperados": float(j.v1[j.estado == "recuperado"].sum()), "n_recuperados": int((j.estado == "recuperado").sum()),
         "perdidos": -float(j.v0[j.estado == "perdido"].sum()), "n_perdidos": int((j.estado == "perdido").sum()),
         "retenidos_suben": float(ret.delta[ret.delta > 0].sum()), "n_suben": int((ret.delta > 0).sum()),
         "retenidos_bajan": float(ret.delta[ret.delta < 0].sum()), "n_bajan": int((ret.delta < 0).sum()),
         "concentracion_caida_10": float(j.delta.sort_values().head(10).sum())}
    # rubros por cliente (venta cruzada) entre los que compran
    rr1 = a[a.usd > 0].groupby("idcli").rub.nunique(); rr0 = b[b.usd > 0].groupby("idcli").rub.nunique()
    r["rubros_por_cliente"] = {"a": float(rr1.mean()) if len(rr1) else None, "b": float(rr0.mean()) if len(rr0) else None}
    # ticket por cliente
    r["venta_por_cliente"] = {"a": float(c1[c1 > 1].mean()) if (c1 > 1).any() else None, "b": float(c0[c0 > 1].mean()) if (c0 > 1).any() else None}
    return r, j


def cruce(a: pd.DataFrame, b: pd.DataFrame, jc: pd.DataFrame, pvm_estado: pd.Series) -> list[dict]:
    """Matriz cliente (nuevo, recuperado, perdido, retenido) × artículo (comparable, nuevo, discontinuado, irregular): ΔV."""
    x1 = a.assign(v=a.usd).groupby(["idcli", "art"]).v.sum(); x0 = b.assign(v=-b.usd).groupby(["idcli", "art"]).v.sum()
    x = pd.concat([x1, x0]).groupby(level=[0, 1]).sum().reset_index()
    x["cli"] = x.idcli.map(jc.estado).fillna("retenido"); x["art_e"] = x.art.map(pvm_estado).fillna("irregular")
    t = x.pivot_table(index="cli", columns="art_e", values="v", aggfunc="sum").fillna(0)
    return [{"clientes": i, **{c: float(t.loc[i].get(c, 0)) for c in ["comparable", "nuevo", "discontinuado", "irregular"]}} for i in t.index]


def margen(a: pd.DataFrame, b: pd.DataFrame) -> dict:
    v1, c1, v0, c0 = a.usd.sum(), a.costo.sum(), b.usd.sum(), b.costo.sum()
    m1 = 1 - c1 / v1 if v1 else None; m0 = 1 - c0 / v0 if v0 else None
    out = {"mg_a": m1, "mg_b": m0, "margen_a": float(v1 - c1), "margen_b": float(v0 - c0)}
    if m1 is not None and m0 is not None:
        out.update({"ef_volumen": float((v1 - v0) * m0), "ef_tasa": float(v1 * (m1 - m0))})
    return out


def curva(v: pd.DataFrame, grupo: str, y: int, filtros: dict, n_prev: int = 3) -> dict:
    """Venta acumulada por semana desde el inicio de la ventana anual (sin corrimiento) para y, y−1 … y−n: muestra adelantos y atrasos."""
    p = D.param(); out = {}
    for yy in range(y, y - n_prev - 1, -1):
        t0, t1 = ventana_base("total", yy, p)
        w = {"_d": (*ventana_base(grupo, yy, p), t0, t1)}
        s = seleccion(v, grupo, w, **filtros)
        if s.empty:
            continue
        d = ((s.fecha - t0).dt.days // 7).clip(lower=0)
        acc = s.groupby(d).usd.sum().reindex(range(0, 53), fill_value=0).cumsum()
        hoy = D.corte()
        lim = (hoy - t0).days // 7 if t1 > hoy else 52
        out[f"{yy}/{str(yy + 1)[2:]}"] = [round(float(x), 0) if i <= lim else None for i, x in enumerate(acc.values)]
    semanas = [(ventana_base("total", y, p)[0] + pd.Timedelta(weeks=i)).strftime("%d/%m") for i in range(53)]
    return {"semanas": semanas, "series": out}
