"""Estados contables por período (mes, trimestre del ejercicio, ejercicio) con apertura rubro → familia → subfamilia → cuenta,
sobre dos bases de costo: la contable (como está en los libros) y la del kardex (procedimiento de costo por kardex, nov. 2026).

Contable: movimientos de cierre.motor.base() (sin asientos de cierre ni de apertura; el primer ejercicio con su apertura).
  · Estado de resultados: flujos del período por línea de la RT 54 (rubros.linea_er); ingresos +, egresos −. Sin refundiciones.
  · Estado de situación patrimonial: saldos acumulados al último mes del período. Los resultados de ejercicios anteriores y el
    del ejercicio salen de las cuentas de resultado (los asientos de cierre no se leen). En dólares, lo que el ERP no balancea
    al convertir cada asiento queda a la vista como «Diferencias de conversión a dólares».
  · Pesos: nominales (sin los asientos de ajuste por inflación). Dólares: el importe en dólares de cada asiento (ImporteM2).
Kardex (sólo en dólares, desde julio de 2012, primer mes con stock valuado):
  · El costo de las cuentas de insumos y combustibles (5.1.01.01/02/03/04/12 y 5.1.09.10) se reemplaza por el costo del kardex
    de cada mes: lo propio va al costo de bienes vendidos y lo de cuenta y orden a la línea de comisiones de CyO. Familia =
    rubro del artículo, subfamilia = tipo, cuenta = subtipo.
  · Desde julio de 2019 el kardex ya baja las bonificaciones de planes de proveedores del costo: la cuenta 4.1.06.01 (donde la
    contabilidad las registra como ingreso) se saca, para no contarlas dos veces.
  · Las existencias de insumos y combustibles (1.1.04.01 y 1.1.04.06) se reemplazan por el stock valuado del kardex al cierre
    de cada mes. Lo que no coincide (compras que una base registra distinto de la otra, diferencias físicas absorbidas por el
    recuento contable) queda en «Diferencia de medición kardex – contable a conciliar», dentro de bienes de cambio: así el
    estado sigue cuadrando y la diferencia se ve, no se esconde.
  · Granos, sementeras, producción en proceso y producto terminado de la planta siguen como en la contabilidad.
"""
from __future__ import annotations

import functools
import re

import numpy as np
import pandas as pd

import nucleo as N
from . import extraer as X
from . import motor as CM
from . import rubros as RB

COSTO_K = ("5.1.01.01", "5.1.01.02", "5.1.01.03", "5.1.01.04", "5.1.01.12", "5.1.09.10")
BONIF = "4.1.06.01"
BONIF_DESDE = "2019-07"
STOCK_K = ("1.1.04.01", "1.1.04.06")
INICIO_K = "2012-07"
RUB_CTA = {"001": "FITOSANITARIOS", "002": "SEMILLAS", "003": "FERTILIZANTES", "004": "VARIOS", "005": "COMBUSTIBLES"}
MAX_COLS = 40
RES_ANT = "Resultados de ejercicios anteriores"
RES_EJ = "Resultado del ejercicio"
DIF_USD = "Diferencias de conversión a dólares (redondeo del ERP)"
DIF_K = "Diferencia de medición kardex – contable a conciliar"
_YM = re.compile(r"^\d{4}-\d{2}$")


# ------------------------------------------------------------------ períodos
def ej_de(ym: str) -> int:
    return int(ym[:4]) + (int(ym[5:7]) >= 7)


def periodo(ym: str, per: str) -> str:
    if per == "mes":
        return ym
    e = ej_de(ym) % 100
    if per == "ej":
        return f"EJ{e:02d}"
    return f"EJ{e:02d} T{((int(ym[5:7]) - 7) % 12) // 3 + 1}"


def _meses(a: str, b: str) -> list[str]:
    return [p.strftime("%Y-%m") for p in pd.period_range(a, b, freq="M")]


def _fam(c: str) -> str:
    return ".".join(c.split(".")[:4])


def _sub(c: str) -> str:
    return ".".join(c.split(".")[:5])


# ------------------------------------------------------------------ firma de los datos
def _libro():
    return N.TRABAJO / "costo" / "libro.pkl"


def firma() -> tuple:
    p = _libro()
    return CM.firma() + ((p.stat().st_mtime if p.exists() else 0),)


@functools.lru_cache(maxsize=2)
def _nombres(f: tuple) -> dict:
    P = X.plan()
    return dict(zip(P.CodCuenta.str.strip(), P.Descripcion.astype(str).str.strip()))


def _nom(code: str, nom: dict) -> str:
    pad = {4: ".000.000", 5: ".000"}.get(len(code.split(".")), "")
    return nom.get(code + pad) or nom.get(code) or code


# ------------------------------------------------------------------ kardex mensual
@functools.lru_cache(maxsize=1)
def kardex_mensual(f: tuple) -> dict:
    """Costo del kardex por mes (propio / cuenta y orden, rubro, tipo, subtipo), venta del kardex y stock valuado al cierre
    de cada mes por rubro, tipo y subtipo."""
    import costo as CO
    L = CO._cargar()
    ym = L.fecha.dt.strftime("%Y-%m")
    c = np.where(L.linea.isin(CO.LINEAS), L.costo_total, L.ajuste).astype(float)
    K = pd.DataFrame({"ym": ym.values, "cyo": L.cond_orig.eq("T").values, "rubro": L.rubro.values, "tipo": L.tipo.values,
                      "subtipo": L.subtipo.values, "c": c, "venta": np.where(L.clase.eq("venta"), L.valor, 0.0).astype(float),
                      "plan": np.where(L.clase.eq("compra") & L.cant.eq(0) & L.get("origen_nc", pd.Series("", index=L.index)).isin(["plan", "plan_est"]),
                                       L.valor, 0.0).astype(float),
                      "plan_est": np.where(L.clase.eq("compra") & L.cant.eq(0) & L.get("origen_nc", pd.Series("", index=L.index)).eq("plan_est"),
                                           L.valor, 0.0).astype(float),
                      "compra": np.where(L.clase.eq("compra") & ~L.cond_orig.eq("T"), L.valor, 0.0).astype(float)})
    costo = K.groupby(["cyo", "rubro", "tipo", "subtipo", "ym"], sort=False)[["c", "venta", "plan", "plan_est", "compra"]].sum().reset_index()
    S = pd.DataFrame({"clave": L.clave.values, "ym": ym.values, "f": L.fecha.values, "o": L.o.values, "vs": L.valor_stock.astype(float).values})
    S = S.sort_values(["f", "o"], kind="mergesort")
    ult = S.groupby(["clave", "ym"], sort=False).tail(1)
    meses = _meses(min(ym), max(ym))
    P = ult.pivot_table(index="clave", columns="ym", values="vs", aggfunc="last").reindex(columns=meses).ffill(axis=1).fillna(0.0)
    jer = L.groupby("clave")[["rubro", "tipo", "subtipo"]].first().reindex(P.index)
    stock = P.groupby([jer.rubro, jer.tipo, jer.subtipo]).sum()
    return {"costo": costo, "stock": stock, "meses": meses, "hasta": str(L.fecha.max().date())}


# ------------------------------------------------------------------ matrices mensuales
# Cada fila: (estado, grupo, sección, fam, fam_n, sub, sub_n, cta, cta_n); columnas: meses. ER = flujo del mes; ESP = saldo al cierre.
CLAVES = ["grupo", "sec", "fam", "fam_n", "sub", "sub_n", "cta", "cta_n"]


def _filas_cta(df: pd.DataFrame, nom: dict) -> pd.DataFrame:
    df = df.copy()
    df["fam"] = df.cta.map(_fam); df["sub"] = df.cta.map(_sub)
    df["fam_n"] = df.fam.map(lambda x: _nom(x, nom)); df["sub_n"] = df["sub"].map(lambda x: _nom(x, nom))
    df["cta_n"] = df.cta.map(lambda x: nom.get(x, x))
    return df


@functools.lru_cache(maxsize=3)
def matrices(col: str, f: tuple) -> dict:
    B = CM.base(); nom = _nombres(f)
    M = B["M"]
    M = M[M.cl.isin(list("12345"))]
    if col == "ars":
        M = M[~M.axi]
    meses = _meses(M.ym.min(), M.ym.max())
    # estado de resultados
    er = M[M.cl.isin(["4", "5"]) & (M.clase != "REFUNDICION")]
    er = er.groupby(["linea", "cta", "ym"])[col].sum().reset_index()
    er = _filas_cta(er.rename(columns={"linea": "grupo"}), nom)
    er["sec"] = "ER"
    ER = er.pivot_table(index=CLAVES, columns="ym", values=col, aggfunc="sum").reindex(columns=meses).fillna(0.0) * -1.0
    # situación patrimonial: saldos acumulados (activo +, pasivo y patrimonio +)
    pa = M[M.cl.isin(["1", "2", "3"])]
    pa = pa.groupby(["rubro", "seccion", "cta", "ym"])[col].sum().reset_index()
    pa["rubro"] = pa.rubro.fillna("Otras deudas"); pa["seccion"] = pa.seccion.fillna("PC")
    pa = _filas_cta(pa.rename(columns={"rubro": "grupo", "seccion": "sec"}), nom)
    ESP = pa.pivot_table(index=CLAVES, columns="ym", values=col, aggfunc="sum").reindex(columns=meses).fillna(0.0).cumsum(axis=1)
    res = -M[M.cl.isin(["4", "5"])].groupby("ym")[col].sum().reindex(meses).fillna(0.0)
    if col == "usd":
        # método temporal: las partidas monetarias en pesos se remiden al dólar de cierre de cada mes (el ERP las deja al dólar de
        # cada asiento); la diferencia es el resultado por exposición medido en dólares (equivalente del RECPAM) y va a financieros
        tc = B["tc"].reindex(meses).ffill().bfill() if len(B["tc"]) else None
        cu = B["cuentas"].set_index("cta")
        rem = [c for c in ESP.index.get_level_values("cta") if bool(cu.monetaria.get(c)) and not bool(cu.me.get(c))]
        if tc is not None and rem:
            P = M[M.cta.isin(rem)].groupby(["cta", "ym"]).ars.sum().unstack().reindex(columns=meses).fillna(0.0).cumsum(axis=1)
            ctas = pd.Series(ESP.index.get_level_values("cta"))
            msk = ctas.isin(rem).to_numpy()
            viejo = ESP[msk]
            nuevo = P.reindex(ctas[msk].values).fillna(0.0).to_numpy() / tc.to_numpy()
            dif_bal = (nuevo - viejo.to_numpy()).sum(axis=0)                     # activo − pasivo, con el signo del saldo deudor
            ESP.loc[msk, :] = nuevo
            rmes = np.diff(np.concatenate([[0.0], dif_bal]))
            res = res + rmes
            k = _fila(RB.RFT, "ER", "RX", "Remedición de partidas monetarias en pesos (dólar de cierre)", "RX",
                      "Resultado por exposición medido en dólares", "RX", "Remedición al dólar de cierre de cada mes")
            ER.loc[k, :] = rmes
    sg = np.where(ESP.index.get_level_values("sec").isin(["AC", "ANC"]), 1.0, -1.0)
    ESP = ESP.mul(sg, axis=0)
    return {"ER": ER, "ESP": ESP, "res": res, "meses": meses}


def _fila(grupo, sec, fam, fam_n, sub, sub_n, cta, cta_n):
    return (grupo, sec, fam, fam_n, sub, sub_n, cta, cta_n)


def _resultados_en_esp(ESP: pd.DataFrame, res: pd.Series, meses: list[str]) -> pd.DataFrame:
    """Resultados acumulados (anteriores y del ejercicio) dentro del patrimonio, y el residuo de conversión a la vista."""
    acum = res.cumsum()
    ej = pd.Series([ej_de(m) for m in meses], index=meses)
    del_ej = res.groupby(ej.values).cumsum()
    ant = acum - del_ej
    G = "Resultados no asignados"
    extra = pd.DataFrame([ant.values, del_ej.values], columns=meses,
                         index=pd.MultiIndex.from_tuples([_fila(G, "PN", "R1", RES_ANT, "R1", RES_ANT, "R1", RES_ANT),
                                                          _fila(G, "PN", "R2", RES_EJ, "R2", RES_EJ, "R2", RES_EJ)], names=CLAVES))
    T = pd.concat([ESP, extra])
    sec = T.index.get_level_values("sec")
    dif = T[sec.isin(["AC", "ANC"])].sum() - T[~sec.isin(["AC", "ANC"])].sum()
    T.loc[_fila(G, "PN", "R9", DIF_USD, "R9", DIF_USD, "R9", DIF_USD), :] = dif.values
    return T


@functools.lru_cache(maxsize=4)
def estados_mensuales(col: str, base: str, f: tuple) -> dict:
    """ER y ESP mes a mes, en la base pedida (contable o kardex)."""
    Mx = matrices(col, f)
    ER, ESP, res, meses = Mx["ER"].copy(), Mx["ESP"].copy(), Mx["res"].copy(), Mx["meses"]
    if base == "kardex":
        if col != "usd":
            raise ValueError("La base kardex se presenta en dólares: el kardex valúa en dólares.")
        K = kardex_mensual(f)
        mk = [m for m in meses if m >= INICIO_K]
        cta = ER.index.get_level_values("cta")
        quita = pd.Series(cta).str.startswith(COSTO_K).values
        qb = pd.Series(cta).str.startswith(BONIF).values
        mb = [m for m in mk if m >= BONIF_DESDE]
        sale = ER.loc[quita, mk].sum() + ER.loc[qb, mb].sum().reindex(mk).fillna(0.0)   # resultado contable que se reemplaza
        ER.loc[quita, mk] = 0.0
        ER.loc[qb, mb] = 0.0
        c = K["costo"]
        c = c[c.ym.isin(mk)]
        g = c.groupby(["cyo", "rubro", "tipo", "subtipo", "ym"]).c.sum().unstack("ym").reindex(columns=meses).fillna(0.0) * -1.0
        filas = []
        for (cyo, ru, ti, su), _ in g.iterrows():
            grupo = RB.CYO if cyo else RB.CV
            pre = "KC" if cyo else "KP"
            filas.append(_fila(grupo, "ER", f"{pre}:{ru}", f"Kardex · {ru.title()}", f"{pre}:{ru}|{ti}", ti.title(),
                               f"{pre}:{ru}|{ti}|{su}", su.title()))
        g.index = pd.MultiIndex.from_tuples(filas, names=CLAVES)
        ER = pd.concat([ER, g])
        delta = g.sum()[mk] - sale                                               # efecto en el resultado de cambiar de base
        res.loc[mk] += delta.reindex(mk).fillna(0.0).values
        # existencias
        ctae = pd.Series(ESP.index.get_level_values("cta"))
        qs = ctae.str.startswith(STOCK_K).values
        st_cont = ESP.loc[qs, mk].sum()
        ESP.loc[qs, mk] = 0.0
        S = K["stock"].reindex(columns=meses).fillna(0.0)
        S.loc[:, [m for m in meses if m < INICIO_K]] = 0.0
        filas = [_fila("Bienes de cambio", "AC", f"KS:{ru}", f"Existencias por kardex · {ru.title()}", f"KS:{ru}|{ti}", ti.title(),
                       f"KS:{ru}|{ti}|{su}", su.title()) for ru, ti, su in S.index]
        S.index = pd.MultiIndex.from_tuples(filas, names=CLAVES)
        ESP = pd.concat([ESP, S])
        conc = st_cont + delta.reindex(mk).fillna(0.0).cumsum() - S[mk].sum()
        r = pd.Series(0.0, index=meses); r.loc[mk] = conc.values
        ESP.loc[_fila("Bienes de cambio", "AC", "KD", DIF_K, "KD", DIF_K, "KD", DIF_K), :] = r.values
    T = _resultados_en_esp(ESP, res, meses)
    return {"ER": ER, "ESP": T, "meses": meses}


# ------------------------------------------------------------------ consulta: árbol con columnas por período
def _columnas(meses: list[str], desde: str, hasta: str, per: str) -> list[dict]:
    sel = [m for m in meses if desde <= m <= hasta]
    if not sel:
        raise ValueError("No hay meses con movimientos en ese rango.")
    cols = {}
    for m in sel:
        cols.setdefault(periodo(m, per), []).append(m)
    out = []
    for k, ms in cols.items():
        t = k
        if per != "mes":
            completo = len(ms) == (12 if per == "ej" else 3)
            t = k if completo else f"{k} (a {ms[-1][5:7]}/{ms[-1][2:4]})"
        out.append({"k": k, "t": t, "meses": ms, "ultimo": ms[-1]})
    if len(out) > MAX_COLS:
        raise ValueError(f"Son {len(out)} columnas: elegí un rango más corto o una apertura más agregada (máximo {MAX_COLS}).")
    return out


def _arbol(T: pd.DataFrame, orden_grupos: list[str], vals) -> list[dict]:
    """grupo → familia → subfamilia → cuenta, con los valores ya calculados por columna (vals: DataFrame filas × columnas)."""
    V = vals
    vivo = (V.abs() >= 0.5).any(axis=1)
    V = V[vivo]
    idx = V.index.to_frame(index=False)
    arr = V.to_numpy()
    out = []
    for g in orden_grupos:
        mg = (idx.grupo == g).to_numpy()
        if not mg.any():
            continue
        nodo = {"id": g, "n": g, "nivel": 0, "v": arr[mg].sum(axis=0).tolist(), "hijos": []}
        for fam, df in idx[mg].groupby("fam", sort=True):
            mf = mg & (idx.fam == fam).to_numpy()
            nf = {"id": f"{g}|{fam}", "n": df.fam_n.iloc[0], "cod": fam if not ":" in fam and fam[:1].isdigit() else None, "nivel": 1,
                  "v": arr[mf].sum(axis=0).tolist(), "hijos": []}
            for sub, ds in df.groupby("sub", sort=True):
                ms = mf & (idx["sub"] == sub).to_numpy()
                ns = {"id": f"{g}|{sub}", "n": ds.sub_n.iloc[0], "cod": sub if sub[:1].isdigit() else None, "nivel": 2,
                      "v": arr[ms].sum(axis=0).tolist(), "hijos": []}
                for i in np.flatnonzero(ms):
                    r = idx.iloc[i]
                    ns["hijos"].append({"id": f"{g}|{r.cta}", "n": r.cta_n, "cta": r.cta, "nivel": 3, "v": arr[i].tolist()})
                if len(ns["hijos"]) == 1 and ns["hijos"][0]["n"] == ns["n"]:
                    ns["cta"] = ns["hijos"][0]["cta"]; ns["hijos"] = []
                nf["hijos"].append(ns)
            if len(nf["hijos"]) == 1 and nf["hijos"][0]["n"] == nf["n"]:
                h = nf["hijos"][0]; nf["hijos"] = h["hijos"]; nf["cta"] = h.get("cta")
            nodo["hijos"].append(nf)
        out.append(nodo)
    return out


def _tot(nombre, v, tipo="sub"):
    return {"id": nombre, "n": nombre, "nivel": 0, "v": [float(x) for x in v], "total": tipo}


def consultar(estado: str = "er", per: str = "mes", desde: str | None = None, hasta: str | None = None,
              moneda: str = "usd", base: str = "contable") -> dict:
    if estado not in ("er", "esp") or per not in ("mes", "trim", "ej") or moneda not in ("usd", "ars") or base not in ("contable", "kardex"):
        raise ValueError("Parámetros inválidos.")
    if base == "kardex" and moneda == "ars":
        moneda = "usd"
    f = firma()
    E = estados_mensuales(moneda, base, f)
    meses = E["meses"]
    hasta = hasta if hasta and _YM.match(hasta) else meses[-1]
    if not (desde and _YM.match(desde)):
        e = ej_de(hasta)
        desde = {"mes": f"{e - 1}-07", "trim": f"{e - 3}-07", "ej": "2012-07"}[per]
    cols = _columnas(meses, desde, hasta, per)
    if estado == "er":
        T = E["ER"]
        V = pd.DataFrame({c["k"]: T[c["meses"]].sum(axis=1) for c in cols})
        filas = _arbol(T, RB.ER, V)
        lin = {n["id"]: np.array(n["v"]) for n in filas}
        z = np.zeros(len(cols))
        g = lambda k: lin.get(k, z)
        rbv = g(RB.V) + g(RB.CV) + g(RB.CYO); gb = rbv + g(RB.ORV)
        rai = gb + g(RB.GC) + g(RB.GA) + g(RB.GL) + g(RB.PS) + g(RB.RFT) + g(RB.OIE); rn = rai + g(RB.IG)
        sub = {RB.RBV: rbv, RB.GB: gb, RB.RAI: rai, RB.RN: rn}
        orden = []
        for k in RB.ER:
            if k in sub:
                orden.append(_tot(k, sub[k], "fin" if k == RB.RN else "sub"))
            else:
                orden += [n for n in filas if n["id"] == k]
        ventas = g(RB.V).tolist()
        control = None
    else:
        T = E["ESP"]
        V = pd.DataFrame({c["k"]: T[c["ultimo"]] for c in cols})
        sec = T.index.get_level_values("sec")
        orden = []; tot = {}
        nombres = [r[0] for r in RB.ESP]
        for s in ("AC", "ANC", "PC", "PNC", "PN"):
            gs = [x for x in nombres if x in set(T.index.get_level_values("grupo")[sec == s])] + \
                 sorted(set(T.index.get_level_values("grupo")[sec == s]) - set(nombres))
            Vs = V[sec == s]
            nodos = _arbol(T[sec == s], gs, Vs)
            tot[s] = Vs.sum().to_numpy()
            orden.append({"id": "h" + s, "n": RB.SECCIONES[s], "nivel": 0, "titulo": True, "v": [None] * len(cols)})
            orden += nodos
            orden.append(_tot(f"Total {RB.SECCIONES[s].lower()}", tot[s]))
            if s == "ANC":
                orden.append(_tot("Total del activo", tot["AC"] + tot["ANC"], "fin"))
            if s == "PNC":
                orden.append(_tot("Total del pasivo", tot["PC"] + tot["PNC"], "fin"))
        orden.append(_tot("Total del pasivo y el patrimonio neto", tot["PC"] + tot["PNC"] + tot["PN"], "fin"))
        control = (tot["AC"] + tot["ANC"] - tot["PC"] - tot["PNC"] - tot["PN"]).tolist()
        ventas = None
    return N.limpio({"estado": estado, "per": per, "desde": desde, "hasta": hasta, "moneda": moneda, "base": base,
                     "columnas": [{"k": c["k"], "t": c["t"], "desde": c["meses"][0], "hasta": c["meses"][-1]} for c in cols],
                     "filas": orden, "ventas": ventas, "control": control, "rango": {"desde": meses[0], "hasta": meses[-1]},
                     "kardex_desde": INICIO_K})


# ------------------------------------------------------------------ comparación del costo: kardex contra contable, toda la historia
def _rubro_cta(c: str) -> str:
    if c.startswith("5.1.09.10"):
        return "COMBUSTIBLES"
    s = c.split(".")
    return RUB_CTA.get(s[4] if len(s) > 4 else "", "VARIOS")


def costo_historia() -> dict:
    f = firma()
    Mx = matrices("usd", f)
    ER, ESP, meses = Mx["ER"], Mx["ESP"], Mx["meses"]
    K = kardex_mensual(f)
    mk = [m for m in meses if m >= INICIO_K and m <= K["meses"][-1]]
    idx = ER.index.to_frame(index=False)
    cta = idx.cta
    es_costo = cta.str.startswith(COSTO_K)
    es_cyo = es_costo & (cta.str.startswith(("5.1.01.02", "5.1.01.03")) | idx.cta_n.str.contains("CYO", case=False))
    A = ER.to_numpy()
    def serie(mask):
        return pd.Series(-A[mask.to_numpy()].sum(axis=0), index=meses)
    c_prop, c_cyo = serie(es_costo & ~es_cyo), serie(es_cyo)
    bonif = -serie(cta.str.startswith(BONIF))                                    # ingreso: positivo
    v_cont = -serie(cta.str.startswith(("4.1.01.01", "4.1.01.02", "4.1.01.03")))
    c = K["costo"]
    g = c.groupby(["cyo", "ym"])[["c", "venta", "plan"]].sum()
    kp = g.xs(False, level="cyo").reindex(meses).fillna(0.0) if False in g.index.get_level_values(0) else None
    kt = g.xs(True, level="cyo").reindex(meses).fillna(0.0) if True in g.index.get_level_values(0) else None
    st_k = K["stock"].sum().reindex(meses).ffill().fillna(0.0)
    sidx = ESP.index.get_level_values("cta")
    st_c = ESP[pd.Series(sidx).str.startswith(STOCK_K).values].sum()
    filas = []
    for m in mk:
        ck = float(kp.c[m] + kt.c[m]); cc = float(c_prop[m] + c_cyo[m]); vk = float(kp.venta[m] + kt.venta[m])
        bon = float(bonif[m]) if m >= BONIF_DESDE else 0.0
        filas.append({"mes": m, "ej": ej_de(m), "ventas": vk, "ventas_contables": float(v_cont[m]),
                      "costo_kardex": ck, "costo_kardex_propio": float(kp.c[m]), "costo_kardex_cyo": float(kt.c[m]),
                      "costo_contable": cc, "costo_contable_propio": float(c_prop[m]), "costo_contable_cyo": float(c_cyo[m]),
                      "bonif_contable": bon, "costo_contable_neto_bonif": cc - bon, "plan_kardex": float(-(kp.plan[m] + kt.plan[m])),
                      "stock_kardex": float(st_k[m]), "stock_contable": float(st_c[m])})
    D = pd.DataFrame(filas)
    D["dif"] = D.costo_kardex - D.costo_contable_neto_bonif
    D["dif_acum"] = D.dif.cumsum()
    D["margen_kardex"] = np.where(D.ventas != 0, 1 - D.costo_kardex / D.ventas.replace(0, np.nan), np.nan)
    D["margen_contable"] = np.where(D.ventas != 0, 1 - D.costo_contable_neto_bonif / D.ventas.replace(0, np.nan), np.nan)
    E = D.groupby("ej").agg(ventas=("ventas", "sum"), ventas_contables=("ventas_contables", "sum"), costo_kardex=("costo_kardex", "sum"),
                            costo_contable=("costo_contable", "sum"), bonif_contable=("bonif_contable", "sum"),
                            costo_contable_neto_bonif=("costo_contable_neto_bonif", "sum"), plan_kardex=("plan_kardex", "sum"),
                            stock_kardex=("stock_kardex", "last"), stock_contable=("stock_contable", "last"), meses=("mes", "count")).reset_index()
    E["dif"] = E.costo_kardex - E.costo_contable_neto_bonif
    E["dif_pct"] = E.dif / E.costo_contable_neto_bonif.replace(0, np.nan)
    E["margen_kardex"] = 1 - E.costo_kardex / E.ventas.replace(0, np.nan)
    E["margen_contable"] = 1 - E.costo_contable_neto_bonif / E.ventas.replace(0, np.nan)
    # por rubro y ejercicio
    rc = pd.DataFrame({"rubro": cta[es_costo].map(_rubro_cta).values})
    Ac = pd.DataFrame(-A[es_costo.to_numpy()], columns=meses)
    Ac["rubro"] = rc.rubro.values
    cr = Ac.groupby("rubro")[mk].sum().T
    cr["ej"] = [ej_de(m) for m in cr.index]
    cont_r = cr.groupby("ej").sum()
    kr = c[c.ym.isin(mk)].assign(ej=lambda x: x.ym.map(ej_de), rubro=lambda x: x.rubro.where(x.rubro.isin(list(RUB_CTA.values())), "VARIOS"))
    kar_r = kr.groupby(["ej", "rubro"]).c.sum().unstack().fillna(0.0)
    rub = []
    for e in sorted(set(cont_r.index) | set(kar_r.index)):
        for r in RUB_CTA.values():
            rub.append({"ej": int(e), "rubro": r.title(), "contable": float(cont_r.loc[e, r]) if e in cont_r.index and r in cont_r else 0.0,
                        "kardex": float(kar_r.loc[e, r]) if e in kar_r.index and r in kar_r else 0.0})
    return N.limpio({"mensual": D.replace({np.nan: None}).to_dict("records"), "ejercicios": E.replace({np.nan: None}).to_dict("records"),
                     "rubros": rub, "desde": mk[0], "hasta": mk[-1], "kardex_hasta": K["hasta"], "bonif_desde": BONIF_DESDE})


# ------------------------------------------------------------------ drill: asientos de una cuenta y composición kardex
def asientos_cuenta(cta: str, desde: str, hasta: str) -> dict:
    if not re.match(r"^[0-9.]+$", cta or "") or not (_YM.match(desde) and _YM.match(hasta)):
        raise ValueError("Cuenta o período inválido.")
    from db import Sesion
    from costo import CLASE_ASIENTO
    h = (pd.Period(hasta, "M") + 1).strftime("%Y-%m") + "-01"
    sql = f"""SELECT a.Id idasiento, a.NroAsiento nro, DATE_FORMAT(i.Fecha,'%Y-%m-%d') fecha, COALESCE(NULLIF(TRIM(i.Concepto),''), a.Concepto) concepto,
        (i.Debe - i.Haber) ars, (i.ImporteM2DB - i.ImporteM2CR) usd, a.Aud_Usuario usuario, a.IdTransaccion idtr
        FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
        WHERE a.IdStatus<>0 AND TRIM(p.CodCuenta)='{cta}' AND i.Fecha>='{desde}-01' AND i.Fecha<'{h}' AND ({CLASE_ASIENTO}) NOT IN ('CIERRE','APERTURA')
        ORDER BY ABS(i.ImporteM2DB - i.ImporteM2CR) DESC LIMIT 1000"""
    with Sesion() as s:
        filas = s.filas(sql)
    for x in filas:
        x["usd"] = float(x["usd"] or 0); x["ars"] = float(x["ars"] or 0)
    return N.limpio({"cta": cta, "nombre": _nombres(firma()).get(cta, cta), "filas": filas, "n": len(filas),
                     "usd": sum(x["usd"] for x in filas), "ars": sum(x["ars"] for x in filas), "limite": len(filas) >= 1000})


def kardex_composicion(clave: str, desde: str, hasta: str) -> dict:
    """Artículos detrás de una fila del kardex (KP/KC = costo propio o de cuenta y orden; KS = existencias)."""
    import costo as CO
    pre, _, resto = (clave or "").partition(":")
    partes = resto.split("|")
    if pre not in ("KP", "KC", "KS") or not partes[0]:
        raise ValueError("Fila inválida.")
    L = CO._cargar()
    sel = L.rubro.eq(partes[0])
    if len(partes) > 1:
        sel &= L.tipo.eq(partes[1])
    if len(partes) > 2:
        sel &= L.subtipo.eq(partes[2])
    fin = pd.Period(hasta, "M").end_time
    if pre == "KS":
        X = L[sel & (L.fecha <= fin)].groupby("clave").tail(1)
        X = X[X.valor_stock.abs() > 0.5].sort_values("valor_stock", ascending=False).head(300)
        filas = [{"articulo": r.articulo, "producto": r.producto, "clave": r.clave, "stock": float(r.stock), "promedio": float(r.promedio) if r.promedio == r.promedio else None,
                  "valor": float(r.valor_stock)} for r in X.itertuples()]
        return N.limpio({"tipo": "stock", "filas": filas, "total": float(X.valor_stock.sum())})
    ini = pd.Period(desde, "M").start_time
    X = L[sel & (L.fecha >= ini) & (L.fecha <= fin) & (L.cond_orig.eq("T") if pre == "KC" else ~L.cond_orig.eq("T"))]
    c = np.where(X.linea.isin(CO.LINEAS), X.costo_total, X.ajuste)
    X = X.assign(c=c, v=np.where(X.clase.eq("venta"), X.valor, 0.0))
    g = X.groupby(["articulo", "clave"]).agg(costo=("c", "sum"), venta=("v", "sum"), cant=("cant", lambda s: float(s[X.loc[s.index, "clase"].eq("venta")].sum()))).reset_index()
    g = g[(g.costo.abs() > 0.5) | (g.venta.abs() > 0.5)].sort_values("costo", ascending=False).head(300)
    filas = [{"articulo": r.articulo, "clave": r.clave, "cant": float(r.cant), "venta": float(r.venta), "costo": float(r.costo),
              "margen_pct": float(1 - r.costo / r.venta) if r.venta else None} for r in g.itertuples()]
    return N.limpio({"tipo": "costo", "filas": filas, "total": float(X.c.sum()), "venta": float(X.v.sum())})
