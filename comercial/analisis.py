"""Comercial · cálculo del análisis por vendedor y de los clientes nuevos y perdidos por zona.

Fuentes (todas locales y de sólo lectura; nada de esto escribe en otros módulos):
  * venta por renglón de factura desde 2009 (datos/costo/raw/ventas.pkl, la misma extracción del kardex): cliente, sucursal,
    artículo (→ rubro), condición (P propia · T cuenta y orden), importe y costo en USD. Concilia exacto, por mes y rubro,
    con R["ventas"] de la foto de lo real (rubros 1 a 4).
  * vendedor de cada cliente: la propuesta del presupuesto por organigrama (el que más le vendió en 2026/27 o, si no, en
    2025/26). Los clientes nuevos de 2026/27 están agrupados en la propuesta por vendedor × plaza × rubro: se asignan
    conciliando esos importes mes a mes. Si existe la extracción del ERP con vendedor por comprobante (comercial/extraer.py),
    se usa esa en su lugar y la historia queda completa desde 2022/23.
  * plazo (días de vencimiento pactados en 2025/26) por cliente: la propuesta; grado de riesgo y PD: grados_clientes.json.
  * atraso y DSO de 12 meses por cliente: la caché de la app de Clientes (cart:12), si está.
  * EVA de cada plaza: lo real de la foto (resultados, deudores y balance) con el método de motor.eva_entidades.

Definiciones (cada una va con su tooltip en la pantalla, ver DEF):
  activo: compra neta positiva en el período · nuevo: su primera compra desde 2009 cae en el período · perdido: pasó 12 meses
  o más sin comprar (en un ejercicio cerrado: compró el anterior y no éste) · recuperado: vuelve a comprar después de 12 meses
  o más sin hacerlo · tradicional: compró en los dos ejercicios anteriores.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import zlib

import numpy as np
import pandas as pd

import config as C
import nucleo as N

RAW_V = N.TRABAJO / "costo" / "raw" / "ventas.pkl"
RAW_A = N.TRABAJO / "costo" / "raw" / "articulos.pkl"
RUBROS4 = {k: C.RUBROS[k] for k in (1, 2, 3, 4)}
MIN_RANK = 150_000          # venta de 12 meses mínima para entrar al índice de eficiencia (carteras chicas quedan aparte)
_lock = threading.Lock()
_cache: dict = {}

# ---------------------------------------------------------------- definiciones (tooltips: concepto y fórmula)
DEF = {
    "venta": ("Venta", "Venta neta de insumos (fitosanitarios, fertilizantes, semillas y varios) de los clientes de la cartera, en USD. Facturas menos notas de crédito.", "Σ facturas − notas de crédito (rubros 1 a 4)"),
    "mb": ("Margen bruto", "Venta menos el costo de la mercadería según el ERP.", "venta − costo"),
    "mb_pct": ("Margen bruto %", "Cuánto queda de cada dólar vendido después del costo de la mercadería.", "(venta − costo) ÷ venta"),
    "credito": ("Costo del crédito", "Lo que cuesta financiar al cliente: el saldo que genera el plazo pactado por el WACC de las fuentes con costo (bancos, proveedores que cobran y dueños).", "venta × plazo ÷ 365 × WACC con costo"),
    "contrib": ("Contribución después del crédito", "Margen bruto menos el costo de financiar el plazo que se le da al cliente. Es lo que la cartera aporta para pagar la estructura.", "margen bruto − venta × plazo ÷ 365 × WACC con costo"),
    "contrib_pct": ("Contribución % después del crédito", "La contribución después del crédito sobre la venta.", "contribución ÷ venta"),
    "eva": ("EVA aproximado de la cartera", "Contribución de la cartera menos su parte de la estructura de la plaza y de la estructura central (por venta), después de Ganancias, menos el cargo por el capital: su parte de los deudores de la plaza (por venta × plazo pactado) y su parte del stock, proveedores y bienes de uso de la plaza.", "(MB + parte de bonif. − parte de estructura) × (1 − t) − WACC × (parte de los deudores de la plaza por venta × plazo + parte del resto del capital por venta)"),
    "crec": ("Crecimiento (mismos meses)", "Venta del ejercicio en curso hasta el último mes cerrado contra los mismos meses del ejercicio anterior, para los clientes de la cartera.", "venta jul–cierre EJ actual ÷ venta mismos meses EJ anterior − 1"),
    "crec_ltm": ("Crecimiento 12 meses", "Últimos 12 meses contra los 12 anteriores, de los clientes de la cartera actual (las bajas anteriores a EJ26 no tienen vendedor: el dato tiende a mejorar al vendedor).", "venta 12 m ÷ venta 12 m anteriores − 1"),
    "activos": ("Clientes activos", "Clientes con compra neta positiva en el período.", "# clientes con venta > 0"),
    "vpc": ("Venta por cliente", "Venta media de cada cliente activo.", "venta ÷ clientes activos"),
    "meses": ("Frecuencia: meses con compra", "En cuántos meses distintos del período compró, en promedio, cada cliente activo. Mide la atención y la presencia del vendedor.", "promedio de meses con compra por cliente activo"),
    "fac": ("Frecuencia: facturas por cliente", "Facturas emitidas por cliente activo en el período.", "# facturas ÷ clientes activos"),
    "rubros": ("Amplitud (rubros por cliente)", "Cuántos de los cuatro rubros le compra, en promedio, cada cliente. Más rubros = más venta cruzada.", "promedio de rubros con compra por cliente activo"),
    "multi": ("Venta cruzada", "Parte de los clientes activos que compran dos rubros o más.", "# clientes con ≥ 2 rubros ÷ activos"),
    "n80": ("Pareto 80 %", "Cuántos clientes hacen el 80 % de la venta de la cartera. Pocos = cartera concentrada.", "mínimo de clientes cuya venta suma el 80 %"),
    "hhi": ("Concentración (HHI)", "Índice Herfindahl–Hirschman de la venta por cliente: 10.000 si un solo cliente hace todo; menos de 1.500 es una cartera diversificada, más de 2.500 concentrada.", "Σ (participación de cada cliente en %)²"),
    "top1": ("Cliente principal", "Peso del cliente más grande en la venta de la cartera.", "venta del mayor cliente ÷ venta"),
    "trad": ("Clientes tradicionales", "Clientes de la cartera que compraron en los dos ejercicios anteriores al último cerrado.", "compró en EJ−1 y en EJ−2"),
    "ret_trad": ("Retención de tradicionales", "De los tradicionales, cuántos siguen comprando (compraron en los últimos 12 meses).", "tradicionales con compra en 12 m ÷ tradicionales"),
    "nrr_trad": ("Venta retenida de tradicionales", "Venta de los últimos 12 meses de los tradicionales contra la de los 12 anteriores.", "Σ venta 12 m ÷ Σ venta 12 m anteriores (tradicionales)"),
    "renov": ("Tasa de renovación", "Clientes nuevos (primera compra de su historia) sobre los activos. Mide cuánto renueva la cartera.", "nuevos ÷ activos"),
    "nuevos": ("Clientes nuevos", "Clientes cuya primera compra desde 2009 cae en el período.", "primera compra ∈ período"),
    "perdidos": ("Clientes perdidos", "Clientes que pasaron 12 meses o más sin comprar. En un ejercicio cerrado: compraron en el anterior y no en éste.", "última compra ≤ cierre − 12 meses"),
    "riesgo": ("Clientes en riesgo", "Activos que todavía no se perdieron pero dan señales: la venta de 12 meses cayó más de la mitad, o llevan 6 meses o más sin comprar cuando antes compraban seguido.", "venta 12 m < 50 % de la anterior · o meses sin compra ≥ máx(6, 2 × intervalo habitual)"),
    "recuperados": ("Clientes recuperados", "Volvieron a comprar después de 12 meses o más sin hacerlo.", "compra con ≥ 12 meses desde la anterior"),
    "nrr": ("Retención neta de ingresos (NRR)", "Lo que compraron en el período los clientes que ya compraban en el período anterior, contra lo que compraban antes. Más de 100 % = la base crece sola; incluye lo que se perdió y lo que se amplió.", "Σ venta actual ÷ Σ venta anterior (clientes activos en el período anterior)"),
    "grr": ("Retención bruta de ingresos (GRR)", "Como el NRR pero sin contar las ampliaciones: sólo mide lo que se pierde (bajas y caídas). Nunca pasa de 100 %.", "Σ mín(venta actual, venta anterior) ÷ Σ venta anterior"),
    "plazo": ("Plazo medio", "Días de vencimiento pactados en las facturas de 2025/26, ponderados por la venta.", "Σ venta × días ÷ Σ venta"),
    "riesgo_alto": ("Cartera de riesgo alto", "Parte de la venta hecha a clientes de grado de riesgo 3 a 5 (scoring de la consultoría).", "venta grado ≥ 3 ÷ venta con grado"),
    "pd": ("Probabilidad de incumplimiento", "PD media de la cartera, ponderada por la venta.", "Σ venta × PD ÷ Σ venta"),
    "atraso": ("Atraso medio", "Días promedio de atraso en el cobro de los últimos 12 meses (cartera de la app de Clientes), ponderado por la venta.", "Σ venta × días de atraso ÷ Σ venta"),
    "cyo": ("Cuenta y orden", "Parte de la venta en condición T (mercadería de terceros, cuenta y orden) contra la propia (P).", "venta condición T ÷ venta"),
    "indice": ("Índice de eficiencia", "Promedio de la posición relativa (percentil 0 a 100) del vendedor en ocho indicadores: contribución % después del crédito, crecimiento en los mismos meses, NRR de los mismos meses, venta retenida de tradicionales, renovación, frecuencia de compra, amplitud y riesgo de la cartera (invertido). Sólo carteras de más de USD 150 mil en 12 meses.", "promedio de percentiles de 8 indicadores"),
}


# ---------------------------------------------------------------- utilidades de meses
def mi(ym: str) -> int:
    return int(ym[:4]) * 12 + int(ym[5:7]) - 1


def ym(m: int) -> str:
    return f"{m // 12}-{m % 12 + 1:02d}"


def ej_meses(ej: int) -> tuple[int, int]:
    return mi(f"{ej - 1}-07"), mi(f"{ej}-06")


# ---------------------------------------------------------------- fuentes
def _ro(nombre: str):
    p = N.TRABAJO / f"{nombre}.sqlite"
    return sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True) if p.exists() else None


def _propuesta():
    """La propuesta del presupuesto por organigrama (sólo lectura)."""
    c = _ro("presupuesto_org")
    if c is None:
        return None, None
    try:
        r = c.execute("SELECT datos, generado FROM propuesta ORDER BY generado DESC LIMIT 1").fetchone()
    finally:
        c.close()
    if not r:
        return None, None
    return json.loads(zlib.decompress(r[0]).decode("utf-8")), r[1]


def _cache_clientes(k: str):
    p = N.TRABAJO / "clientes" / "app_clientes.sqlite"
    if not p.exists():
        return None
    c = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True)
    try:
        r = c.execute("SELECT data FROM cache WHERE k=?", (k,)).fetchone()
    finally:
        c.close()
    if not r:
        return None
    d = r[0]
    try:
        return json.loads(d)
    except Exception:
        return json.loads(zlib.decompress(d))


def _nombres_clientes() -> dict:
    c = _ro("tesoreria")
    if c is None:
        return {}
    try:
        r = c.execute("SELECT data FROM directo_tablas WHERE nombre='nombres'").fetchone()
    finally:
        c.close()
    if not r:
        return {}
    try:
        return {int(k): v for k, v in json.loads(r[0]).get("clientes", {}).items() if str(k).isdigit()}
    except Exception:
        return {}


def _grados() -> dict:
    p = N.AQUI / "presupuesto_org" / "datos" / "grados_clientes.json"
    try:
        return {int(k): v for k, v in json.loads(p.read_text(encoding="utf-8"))["clientes"].items()}
    except Exception:
        return {}


def _firma():
    import os
    fs = [RAW_V, RAW_A, N.TRABAJO / "presupuesto_org.sqlite", N.TRABAJO / "real.pkl", N.TRABAJO / "comercial" / "raw" / "meta.pkl",
          N.TRABAJO / "clientes" / "app_clientes.sqlite"]
    return tuple(os.path.getmtime(f) if f.exists() else 0 for f in fs)


def _lineas(c_max: int | None):
    if not RAW_V.exists():
        raise RuntimeError("Falta la venta por factura (datos/costo/raw/ventas.pkl): corré «Recalcular» en Costo de ventas.")
    V = pd.read_pickle(RAW_V)
    A = pd.read_pickle(RAW_A)
    V = V[V.tipo.isin(["FC", "NC", "LCV"])]
    V = V.assign(rub=V.art.map(A.set_index("art").idrubro))
    V = V[V.rub.isin([1, 2, 3, 4])]
    f = pd.to_datetime(V.fecha)
    m = (f.dt.year * 12 + f.dt.month - 1).astype(int)
    L = pd.DataFrame({"cli": V.idcli.astype(int).values, "m": m.values, "suc": V.suc.astype(int).values,
                      "rub": V.rub.astype(int).values, "usd": V.usd.fillna(0.0).values, "costo": V.costo_erp.fillna(0.0).values,
                      "fc": (V.tipo == "FC").values, "idtr": V.idtr.values, "cyo": (V.cond == "T").values})
    L["plaza"] = L.suc.map(C.S2P)
    ult = f.max()
    c = (ult.year * 12 + ult.month - 1) - (0 if (ult + pd.Timedelta(days=1)).day == 1 else 1)
    if c_max is not None:
        c = min(c, c_max)
    return L[L.m <= c], c


# ---------------------------------------------------------------- vendedor de cada cliente
def _asignar(L: pd.DataFrame, P: dict | None, ej_act: int):
    """cli → (vendedor, fuente). fuente: erp · propuesta · conciliado (nuevos de 2026/27 por vendedor × plaza × rubro)."""
    from . import extraer as EX
    E = EX.leer()
    if E is not None and len(E["cbtes"]):
        cb = E["cbtes"]
        cb = cb[cb.vend.fillna(0).astype(int) > 0].copy()
        f = pd.to_datetime(cb.fecha)
        cb["ej"] = np.where(f.dt.month >= 7, f.dt.year + 1, f.dt.year)
        x = cb.groupby(["cli", "ej", "vend"]).usd.sum().reset_index().sort_values(["cli", "ej", "usd"], ascending=[True, False, False])
        x = x[x.usd > 0].drop_duplicates("cli")
        return {int(r.cli): (int(r.vend), "erp") for r in x.itertuples()}, "erp", E
    out = {}
    if not P:
        return out, "ninguna", None
    ps = P["partidas"]
    for p in ps:
        if p.get("tipo") == "cliente" and p.get("cliente") is not None:
            out[int(p["cliente"])] = (int(p["vendedor"]), "propuesta")
    # nuevos de 2026/27: conciliar los importes de la partida de cada vendedor × plaza × rubro con los clientes sin vendedor
    a, _ = ej_meses(ej_act)
    meses = [mi(m) for m in P["meta"]["real"]] if P.get("meta", {}).get("real") else []
    if not meses:
        return out, "propuesta", None
    W = L[L.m.isin(meses) & L.plaza.notna()]
    v26a, v26b = ej_meses(ej_act - 1)
    prev = set(map(tuple, L[(L.m >= v26a) & (L.m <= v26b) & L.plaza.notna()].groupby(["cli", "plaza", "rub"]).usd.sum()
                   .loc[lambda s: s > 0].reset_index()[["cli", "plaza", "rub"]].values.tolist()))
    X = W.groupby(["plaza", "rub", "cli", "m"]).usd.sum().unstack().reindex(columns=meses).fillna(0.0)
    rinv = {v: k for k, v in RUBROS4.items()}
    nuevos: dict = {}
    for p in ps:
        if p.get("tipo") == "nuevos":
            k = (p["entidad"], rinv.get(p["rubro"]))
            nuevos.setdefault(k, {})[int(p["vendedor"])] = np.array([p["base"]["v27"][i] for i in range(len(meses))], dtype=float)
    voto: dict = {}
    for (pl, rb), vend in nuevos.items():
        if (pl, rb) not in X.index.droplevel(2).unique():
            continue
        sub = X.loc[(pl, rb)]
        res = {v: d.copy() for v, d in vend.items()}
        desconocidos = []
        for cli, fila in sub.iterrows():
            if (cli, pl, rb) in prev:
                continue                       # no es «nuevo» en esa plaza × rubro
            if cli in out:
                v = out[cli][0]
                if v in res:
                    res[v] -= fila.values
            else:
                desconocidos.append((cli, fila.values))
        desconocidos.sort(key=lambda t: -abs(t[1].sum()))
        for cli, x in desconocidos:
            if not res:
                break
            mejor = min(res, key=lambda v: np.abs(res[v] - x).sum() - np.abs(res[v]).sum())
            res[mejor] -= x
            voto.setdefault(cli, {}).setdefault(mejor, 0.0)
            voto[cli][mejor] += float(abs(x.sum()))
    for cli, vs in voto.items():
        out[int(cli)] = (int(max(vs, key=vs.get)), "conciliado")
    return out, "propuesta", None


def _nombres_vendedores(E) -> dict:
    out = {}
    lst = _cache_clientes("vend:lista")
    for v in (lst or {}).get("vendedores", []):
        out[int(v["id"])] = {"nombre": str(v.get("nombre") or "").strip().title(), "region": v.get("region")}
    if E is not None and E.get("vendedores") is not None:
        for r in E["vendedores"].itertuples():
            out[int(r.vend)] = {"nombre": str(r.nombre or "").strip().title(), "region": int(r.region or 0) or None}
    return out


# ---------------------------------------------------------------- EVA de cada plaza (lo real, método de motor.eva_entidades)
def eva_plazas(meses: list[str]) -> dict:
    """EVA por plaza en los meses dados: la fuente única de la plataforma (rentabilidad.plazas_meses), con la misma
    definición que el EVA de la empresa (capital invertido de la empresa repartido, subsidio de proveedores incluido)."""
    import rentabilidad
    r = rentabilidad.plazas_meses(meses)
    return {x["entidad"]: {**x, "wacc": r["wacc"]} for x in r["plazas"] if x["entidad"] in C.PLAZAS}


# ---------------------------------------------------------------- armado
def _pareto(v: np.ndarray):
    v = np.sort(v[v > 0])[::-1]
    if not len(v):
        return 0, None, None
    s = v.sum()
    n80 = int(np.searchsorted(np.cumsum(v), 0.8 * s) + 1)
    sh = v / s
    return n80, float((sh * 100) ** 2 @ np.ones(len(sh))), float(sh[0])


def armar() -> dict:
    k = _firma()
    with _lock:
        if _cache.get("k") == k:
            return _cache["D"]
        D = _armar()
        _cache.update(k=k, D=D)
        return D


def _armar() -> dict:
    import ppto_servicio as PS
    try:
        X = PS.real()
        cerrado = X["cerrado"]
    except Exception:
        X, cerrado = None, None
    L, c = _lineas(mi(cerrado) if cerrado else None)
    cerrado = ym(c)
    ej_act = C.ejercicio(cerrado)
    ej_ult = ej_act if cerrado[5:] == "06" else ej_act - 1
    P, P_gen = _propuesta()
    VC, fuente, E = _asignar(L, P, ej_act)
    nv = _nombres_vendedores(E)
    ncli = _nombres_clientes()
    if E is not None and E.get("clientes") is not None:
        ncli.update({int(r.cli): str(r.nombre or "").strip().title() for r in E["clientes"].itertuples()})
    grados = _grados()
    cart = (_cache_clientes("cart:12") or {}).get("clientes", {})

    fuera = float(L[L.plaza.isna()].usd.sum())
    Lp = L[L.plaza.notna()]
    clis = np.sort(Lp.cli.unique())
    ci = {cc: i for i, cc in enumerate(clis)}
    m0 = int(Lp.m.min())
    nC, nM = len(clis), c - m0 + 1
    g = Lp.groupby(["cli", "m"])
    agg = g.agg(usd=("usd", "sum"), costo=("costo", "sum")).reset_index()
    ii, jj = agg.cli.map(ci).values, (agg.m - m0).values
    S = np.zeros((nC, nM)); S[ii, jj] = agg.usd.values
    K = np.zeros((nC, nM)); K[ii, jj] = agg.costo.values
    fx = Lp[Lp.fc].groupby(["cli", "m"]).idtr.nunique().reset_index()
    F = np.zeros((nC, nM)); F[fx.cli.map(ci).values, (fx.m - m0).values] = fx.idtr.values
    cy = Lp[Lp.cyo].groupby(["cli", "m"]).usd.sum().reset_index()
    CY = np.zeros((nC, nM)); CY[cy.cli.map(ci).values, (cy.m - m0).values] = cy.usd.values
    compra = S > 0.5
    idx = np.arange(nM)
    LC = np.maximum.accumulate(np.where(compra, idx, -1), axis=1)                    # última compra hasta j
    NX = np.minimum.accumulate(np.where(compra, idx, 10 ** 6)[:, ::-1], axis=1)[:, ::-1]   # primera compra desde j
    hay = compra.any(axis=1)
    fp = np.where(hay, compra.argmax(axis=1), 10 ** 6)
    lp = LC[:, -1]
    CS = np.concatenate([np.zeros((nC, 1)), np.cumsum(S, axis=1)], axis=1)
    j = lambda m: m - m0
    sw = lambda a, b, M=S: M[:, max(j(a), 0):j(b) + 1].sum(axis=1)

    def plaza_principal(a, b, por_cli=None):
        if por_cli is None:
            x = Lp[(Lp.m >= a) & (Lp.m <= b)]
        else:
            x = Lp.merge(por_cli, on="cli")
            x = x[(x.m >= x.a) & (x.m <= x.b)]
        s = x.groupby(["cli", "plaza"]).usd.sum().reset_index().sort_values(["cli", "usd"], ascending=[True, False])
        return s.drop_duplicates("cli").set_index("cli").plaza

    def rubros_en(a, b):
        x = Lp[(Lp.m >= a) & (Lp.m <= b)].groupby(["cli", "rub"]).usd.sum()
        return (x > 0.5).groupby(level=0).sum()

    # ---------------- períodos
    LTM = (c - 11, c); P1 = (c - 23, c - 12); P2 = (c - 35, c - 24)
    ya = mi(f"{ej_act - 1}-07"); YTD = (ya, c); YTDa = (ya - 12, c - 12)
    EJU = ej_meses(ej_ult); EJU1 = ej_meses(ej_ult - 1); EJU2 = ej_meses(ej_ult - 2)
    periodos = {"ltm": {"t": f"Últimos 12 meses ({ym(LTM[0])} a {ym(LTM[1])})", "w": LTM, "a": P1},
                f"ej{ej_ult % 100}": {"t": f"Ejercicio {ej_ult - 1}/{str(ej_ult)[2:]} (EJ{ej_ult % 100})", "w": EJU, "a": EJU1},
                "ytd": {"t": f"EJ{ej_act % 100} a la fecha ({ym(YTD[0])} a {ym(YTD[1])})", "w": YTD, "a": YTDa}}

    # ---------------- tabla de clientes
    T = pd.DataFrame(index=clis)
    T.index.name = "cli"
    for pk, pd_ in periodos.items():
        a, b = pd_["w"]
        T[f"v_{pk}"] = sw(a, b); T[f"k_{pk}"] = sw(a, b, K); T[f"f_{pk}"] = sw(a, b, F); T[f"cy_{pk}"] = sw(a, b, CY)
        T[f"mes_{pk}"] = compra[:, j(a):j(b) + 1].sum(axis=1)
        T[f"va_{pk}"] = sw(*pd_["a"])
        T[f"rub_{pk}"] = rubros_en(a, b).reindex(clis).fillna(0).values
    T["v_p1"] = sw(*P1); T["v_p2"] = sw(*P2)
    T["v_eu1"] = sw(*EJU1); T["v_eu2"] = sw(*EJU2)
    T["mes_p1"] = compra[:, j(P1[0]):j(P1[1]) + 1].sum(axis=1)
    T["fp"] = fp + m0; T["lp"] = lp + m0
    T.loc[~hay, ["fp", "lp"]] = -1
    T["sin_compra"] = np.where(lp >= 0, c - (lp + m0), 999)
    T["plaza"] = plaza_principal(c - 23, c).reindex(clis).values
    pp_hist = plaza_principal(m0, c).reindex(clis)
    T["plaza"] = T["plaza"].fillna(pp_hist)
    T["vend"] = [VC.get(int(x), (0, None))[0] for x in clis]
    T["vfuente"] = [VC.get(int(x), (0, None))[1] for x in clis]
    T["nombre"] = [ncli.get(int(x)) or f"Cliente {int(x)}" for x in clis]
    T["grado"] = [grados.get(int(x), {}).get("g") for x in clis]
    T["pd"] = [grados.get(int(x), {}).get("pd") for x in clis]
    T["atraso"] = [(cart.get(str(int(x))) or {}).get("atraso") for x in clis]
    T["dso"] = [(cart.get(str(int(x))) or {}).get("dso") for x in clis]
    # plazo pactado de 2025/26 por cliente (propuesta), ponderado por la venta de cada partida; si no hay, el de su plaza
    pl_num, pl_den = {}, {}
    for p in (P or {}).get("partidas", []):
        if p.get("tipo") == "cliente":
            v = float(sum(p["base"]["v26"])) or float(sum(p["base"].get("v27", [])))
            if v > 0:
                cc = int(p["cliente"]); pl_num[cc] = pl_num.get(cc, 0) + v * p["drv"].get("plazo", 0); pl_den[cc] = pl_den.get(cc, 0) + v
    T["plazo"] = [pl_num[int(x)] / pl_den[int(x)] if pl_den.get(int(x)) else np.nan for x in clis]
    pz_pl = T[T.plazo.notna() & (T.v_ltm > 0)].groupby("plaza").apply(lambda d: np.average(d.plazo, weights=d.v_ltm.clip(lower=1)))
    T["plazo_est"] = T.plazo.isna()
    T["plazo"] = T.plazo.fillna(T.plaza.map(pz_pl)).fillna(float(pz_pl.mean()) if len(pz_pl) else 90.0)

    # estados a la fecha de cierre
    act = T.v_ltm > 0.5
    T["nuevo_ltm"] = (T.fp >= LTM[0]) & (T.fp <= LTM[1])
    T["nuevo_ytd"] = (T.fp >= YTD[0]) & (T.fp <= YTD[1])
    T["nuevo_eu"] = (T.fp >= EJU[0]) & (T.fp <= EJU[1])
    T["perdido"] = (T.lp >= 0) & (T.lp <= c - 12)
    T["perdido_ltm"] = T.perdido & (T.lp >= c - 23)
    T["perdido_ytd"] = T.perdido & (T.lp >= YTD[0] - 12)
    # recuperados en una ventana: primera compra de la ventana con ≥ 12 meses desde la anterior
    def recuperados(a, b):
        sub = compra[:, j(a):j(b) + 1]
        tiene = sub.any(axis=1)
        fw = np.where(tiene, sub.argmax(axis=1) + j(a), 0)
        prev = np.where(fw > 0, LC[np.arange(nC), np.maximum(fw - 1, 0)], -1)
        return tiene & (prev >= 0) & (fw - prev > 12)
    T["recup_ltm"] = recuperados(*LTM); T["recup_ytd"] = recuperados(*YTD); T["recup_eu"] = recuperados(*EJU)
    # tradicional: compró en los dos ejercicios anteriores al último cerrado
    T["trad"] = (T.v_eu1 > 0.5) & (T.v_eu2 > 0.5)
    # en riesgo: activo, no nuevo, con caída fuerte o meses sin compra contra su frecuencia habitual
    habit = np.where(T.mes_p1 > 0, 12 / T.mes_p1.clip(lower=1), 12)
    caida = (T.v_p1 >= 10_000) & (T.v_ltm < 0.5 * T.v_p1)
    silencio = (T.sin_compra >= np.maximum(6, 2 * habit)) & (T.mes_p1 >= 3)
    T["riesgo"] = act & ~T.nuevo_ltm & (caida | silencio)
    T["riesgo_motivo"] = np.where(caida & silencio, "cae y no compra", np.where(caida, "venta en caída", np.where(silencio, "sin compras", "")))
    T["venta_perdida"] = np.where(T.lp >= 0, CS[np.arange(nC), np.clip(lp + 1, 0, nM)] - CS[np.arange(nC), np.clip(lp - 11, 0, nM)], 0.0)
    T["credito_ltm"] = T.v_ltm.clip(lower=0) * T.plazo / 365 * C.WACC_CON_COSTO

    # ---------------- EVA de las plazas y su reparto
    evas = {}
    for pk, pd_ in periodos.items():
        a, b = pd_["w"]
        try:
            evas[pk] = eva_plazas([ym(m) for m in range(a, b + 1)])
        except Exception as e:  # sin foto de lo real: el resto del análisis sigue
            evas[pk] = {"error": str(e)}
    vp = {pk: Lp[(Lp.m >= pd_["w"][0]) & (Lp.m <= pd_["w"][1])].groupby(["cli", "plaza"]).agg(usd=("usd", "sum"), costo=("costo", "sum")).reset_index()
          for pk, pd_ in periodos.items()}

    for pk in vp:                                  # peso de cada cliente en los deudores de su plaza: venta × plazo pactado
        vp[pk]["w"] = vp[pk].usd.clip(lower=0) * vp[pk].cli.map(T.plazo).fillna(0)

    def eva_cartera(pk, clientes: pd.Index):
        """EVA de la cartera = Σ por plaza de su parte del EVA de la plaza: margen propio, parte (por venta) de bonificaciones,
        gastos de la plaza, estructura central e intereses cobrados, después de Ganancias, menos el cargo por su parte de
        los deudores de la plaza (por venta × plazo) y del resto del capital (por venta). Sumado sobre todas las carteras
        da el EVA de las plazas, salvo la diferencia entre el costo del ERP y el contable."""
        E_ = evas.get(pk) or {}
        if "error" in E_ or not E_:
            return None
        a, b = periodos[pk]["w"]; n = b - a + 1
        x = vp[pk][vp[pk].cli.isin(clientes)]
        tot_pl = vp[pk].groupby("plaza")[["usd", "w"]].sum()
        eva = 0.0
        for pl, d in x.groupby("plaza"):
            e = E_.get(pl)
            if not e or pl not in tot_pl.index or tot_pl.loc[pl, "usd"] <= 0:
                continue
            s = d.usd.sum() / tot_pl.loc[pl, "usd"]
            sw_ = d.w.sum() / tot_pl.loc[pl, "w"] if tot_pl.loc[pl, "w"] > 0 else s
            mb = d.usd.sum() - d.costo.sum()
            eva += (mb + s * (e["bonif"] + e["gastos"] + e["central"] + e["intereses"])) * (1 - C.TASA_IMPUESTO)                 - e.get("wacc", C.WACC) * (s * (e["capital"] - e["deudores"]) + sw_ * e["deudores"]) * n / 12 + s * e.get("subsidio", 0.0)
        return eva

    # ---------------- indicadores por vendedor
    def indicadores(d: pd.DataFrame, vid: int) -> dict:
        o = {"id": vid}
        for pk in periodos:
            v = d[f"v_{pk}"]; a_ = v > 0.5; ven = float(v.sum()); mb = ven - float(d[f"k_{pk}"].sum())
            cred = float((v.clip(lower=0) * d.plazo / 365).sum() * C.WACC_CON_COSTO)
            n80, hhi, top1 = _pareto(v.values)
            na = int(a_.sum())
            o[pk] = {"venta": ven, "venta_ant": float(d[f"va_{pk}"].sum()), "mb": mb, "mb_pct": mb / ven if ven else None,
                     "credito": cred, "contrib": mb - cred, "contrib_pct": (mb - cred) / ven if ven else None,
                     "activos": na, "vpc": ven / na if na else None, "meses": float(d.loc[a_, f"mes_{pk}"].mean()) if na else None,
                     "fac": float(d.loc[a_, f"f_{pk}"].mean()) if na else None, "rubros": float(d.loc[a_, f"rub_{pk}"].mean()) if na else None,
                     "multi": float((d.loc[a_, f"rub_{pk}"] >= 2).mean()) if na else None, "n80": n80, "hhi": hhi, "top1": top1,
                     "cyo": float(d[f"cy_{pk}"].sum() / ven) if ven else None,
                     "plazo": float(np.average(d.plazo, weights=v.clip(lower=0))) if v.clip(lower=0).sum() > 0 else None}
            o[pk]["crec"] = (ven / o[pk]["venta_ant"] - 1) if o[pk]["venta_ant"] > 1000 else None
            o[pk]["eva"] = eva_cartera(pk, d.index)
        # relación con los clientes
        w = d.v_ltm.clip(lower=0)
        gr = d.grado.notna() & (w > 0)
        base_y = d.va_ytd > 0.5
        tr = d.trad
        o["rel"] = {
            "trad": int(tr.sum()), "trad_ret": int((tr & (d.v_ltm > 0.5)).sum()),
            "ret_trad": float((tr & (d.v_ltm > 0.5)).sum() / tr.sum()) if tr.sum() else None,
            "nrr_trad": float(d.loc[tr, "v_ltm"].sum() / d.loc[tr, "v_p1"].sum()) if d.loc[tr, "v_p1"].sum() > 0 else None,
            "nuevos_eu": int(d.nuevo_eu.sum()), "venta_nuevos_eu": float(d.loc[d.nuevo_eu, f"v_ej{ej_ult % 100}"].sum()),
            "nuevos_ytd": int(d.nuevo_ytd.sum()), "venta_nuevos_ytd": float(d.loc[d.nuevo_ytd, "v_ytd"].sum()),
            "nuevos_ltm": int(d.nuevo_ltm.sum()),
            "recup_eu": int(d.recup_eu.sum()), "recup_ytd": int(d.recup_ytd.sum()),
            "perdidos": int(d.perdido_ytd.sum()), "venta_perdida": float(d.loc[d.perdido_ytd, "venta_perdida"].sum()),
            "riesgo": int(d.riesgo.sum()), "venta_riesgo": float(d.loc[d.riesgo, "v_p1"].sum()),
            "nrr": float(d.loc[base_y, "v_ytd"].sum() / d.loc[base_y, "va_ytd"].sum()) if d.loc[base_y, "va_ytd"].sum() > 0 else None,
            "grr": float(np.minimum(d.loc[base_y, "v_ytd"].clip(lower=0), d.loc[base_y, "va_ytd"]).sum() / d.loc[base_y, "va_ytd"].sum()) if d.loc[base_y, "va_ytd"].sum() > 0 else None,
            "riesgo_alto": float(w[gr & (d.grado >= 3)].sum() / w[gr].sum()) if w[gr].sum() > 0 else None,
            "pd": float(np.average(d.loc[gr, "pd"].astype(float), weights=w[gr])) if w[gr].sum() > 0 else None,
            "atraso": float(np.average(d.loc[d.atraso.notna() & (w > 0), "atraso"].astype(float), weights=w[d.atraso.notna() & (w > 0)]))
            if w[d.atraso.notna() & (w > 0)].sum() > 0 else None,
            "con_grado": float(w[gr].sum() / w.sum()) if w.sum() > 0 else None,
        }
        nact_eu = int((d[f"v_ej{ej_ult % 100}"] > 0.5).sum())
        o["rel"]["renov"] = o["rel"]["nuevos_eu"] / nact_eu if nact_eu else None
        o["rel"]["renov_ytd"] = o["rel"]["nuevos_ytd"] / o["ytd"]["activos"] if o["ytd"]["activos"] else None
        # mezcla de plazos y zonas / rubros
        bins = [(-1, 30, "Contado y 30 d"), (30, 90, "31 a 90 d"), (90, 180, "91 a 180 d"), (180, 1e9, "Más de 180 d")]
        o["plazos"] = {t: float(w[(d.plazo > lo) & (d.plazo <= hi)].sum()) for lo, hi, t in bins}
        x = vp["ltm"][vp["ltm"].cli.isin(d.index)].groupby("plaza").usd.sum().sort_values(ascending=False)
        o["plazas"] = {k: float(v) for k, v in x.items() if abs(v) > 1}
        o["plaza"] = x.index[0] if len(x) else None
        r = Lp[Lp.cli.isin(d.index) & (Lp.m >= LTM[0])].groupby("rub").usd.sum()
        o["rubros"] = {RUBROS4[int(k)]: float(v) for k, v in r.items()}
        o["clientes"] = int(len(d))
        return o

    vendedores = []
    for vid, d in T[T.vend > 0].groupby("vend"):
        o = indicadores(d, int(vid))
        o.update(nombre=(nv.get(int(vid)) or {}).get("nombre") or f"Vendedor {int(vid)}", region=(nv.get(int(vid)) or {}).get("region"))
        o["fuente"] = d.vfuente.value_counts().to_dict()
        vendedores.append(o)
    sinv = T[T.vend <= 0]
    sin = indicadores(sinv, 0) if len(sinv) else None
    if sin:
        sin.update(nombre="Sin vendedor identificable", region=None)

    # índice de eficiencia: percentiles entre carteras relevantes
    rel = [o for o in vendedores if o["ltm"]["venta"] >= MIN_RANK]
    comps = [("contrib_pct", lambda o: o["ltm"]["contrib_pct"], 1), ("crec", lambda o: o["ytd"]["crec"], 1), ("nrr", lambda o: o["rel"]["nrr"], 1),
             ("nrr_trad", lambda o: o["rel"]["nrr_trad"], 1), ("renov", lambda o: o["rel"]["renov"], 1), ("meses", lambda o: o["ltm"]["meses"], 1),
             ("rubros", lambda o: o["ltm"]["rubros"], 1), ("riesgo_alto", lambda o: o["rel"]["riesgo_alto"], -1)]
    for nom, fn, sg in comps:
        vals = [(o, fn(o)) for o in rel if fn(o) is not None]
        if len(vals) < 2:
            continue
        arr = np.array([v * sg for _, v in vals])
        for o, v in vals:
            o.setdefault("pct", {})[nom] = float((arr < v * sg).mean() * 100 + (arr == v * sg).mean() * 50)
    for o in vendedores:
        p = o.get("pct")
        o["indice"] = float(np.mean(list(p.values()))) if p and o in rel else None
    vendedores.sort(key=lambda o: -o["ltm"]["venta"])
    for i, o in enumerate(vendedores, 1):
        o["pos"] = i
    for i, o in enumerate(sorted([o for o in vendedores if o["indice"] is not None], key=lambda o: -o["indice"]), 1):
        o["pos_indice"] = i

    # ---------------- flujos de clientes por zona y ejercicio (cohortes)
    flujos = []
    ej_ini = max(2023, C.ejercicio(ym(m0)) + 2)
    for ej in list(range(ej_ini, ej_ult + 1)) + ["ytd"]:
        if ej == "ytd":
            a, b = YTD; pa, pb = YTDa
            v_now, v_prev = sw(a, b), sw(pa, pb)
            nuevo = (T.fp >= a) & (T.fp <= b)
            recup = T.recup_ytd
            perd = T.perdido_ytd
            ret = (v_now > 0.5) & (sw(*EJU) > 0.5)
            base = v_prev > 0.5
            pl_now = plaza_principal(a, b).reindex(clis)
            pl_prev = plaza_principal(pa, pb).reindex(clis)
            lpdf = pd.DataFrame({"cli": clis[perd.values], "a": T.lp.values[perd.values] - 11, "b": T.lp.values[perd.values]})
            pl_perd = plaza_principal(None, None, lpdf).reindex(clis) if len(lpdf) else pd.Series(index=clis, dtype=object)
            etiqueta = f"EJ{ej_act % 100} a la fecha"
            venta_perd = T.venta_perdida
            activos_ini = int((sw(*EJU) > 0.5).sum())
        else:
            a, b = ej_meses(ej); pa, pb = ej_meses(ej - 1)
            v_now, v_prev = sw(a, b), sw(pa, pb)
            nuevo = pd.Series((fp + m0 >= a) & (fp + m0 <= b) & hay, index=clis)
            base = pd.Series(v_prev > 0.5, index=clis)
            act_now = pd.Series(v_now > 0.5, index=clis)
            recup = act_now & ~base & ~nuevo
            perd = base & ~act_now
            ret = base & act_now
            pl_now = plaza_principal(a, b).reindex(clis)
            pl_prev = plaza_principal(pa, pb).reindex(clis)
            pl_perd = pl_prev
            etiqueta = f"EJ{ej % 100}"
            venta_perd = pd.Series(v_prev, index=clis)
            activos_ini = int(base.sum())
        v_now = pd.Series(v_now, index=clis); v_prev = pd.Series(v_prev, index=clis)
        base = pd.Series(np.asarray(base), index=clis)
        now = v_now > 0.5
        ret = base & now                                   # compraron en los dos períodos (mismos meses en el ejercicio en curso)
        bajas = base & ~now
        otros = now & ~base & ~nuevo & ~recup              # en curso: compraron en el ejercicio anterior, pero no en estos meses
        for pl in [None] + list(C.PLAZAS):
            def en(s, pls):
                return s if pl is None else (s & (pls == pl))
            b_ = en(base, pl_prev)
            r_ = en(ret, pl_prev); bj = en(bajas, pl_prev)
            dv = (v_now - v_prev)[r_]
            fila = {"ej": ej, "etq": etiqueta, "plaza": pl or "Total",
                    "activos_ini": int(b_.sum()),
                    "nuevos": int(en(nuevo, pl_now).sum()), "venta_nuevos": float(v_now[en(nuevo, pl_now)].sum()),
                    "recuperados": int(en(recup, pl_now).sum()), "venta_recuperados": float(v_now[en(recup, pl_now)].sum()),
                    "perdidos": int(en(perd, pl_perd).sum()), "venta_perdida": float(venta_perd[en(perd, pl_perd)].sum()),
                    "retenidos": int(r_.sum()), "bajas": int(bj.sum()), "venta_bajas": float(v_prev[bj].sum()),
                    "otros": int(en(otros, pl_now).sum()), "venta_otros": float(v_now[en(otros, pl_now)].sum()),
                    "venta_base": float(v_prev[b_].sum()), "ampliacion": float(dv.clip(lower=0).sum()),
                    "contraccion": float(dv.clip(upper=0).sum() + v_now[bj].sum()),
                    "activos": int(en(now, pl_now).sum()),
                    "venta": float(v_now[en(pd.Series(True, index=clis), pl_now)].sum()),
                    "venta_ant": float(v_prev[en(pd.Series(True, index=clis), pl_prev)].sum())}
            sb = v_prev[b_].sum()
            fila["nrr"] = float(v_now[b_].sum() / sb) if sb > 0 else None
            fila["grr"] = float(np.minimum(v_now[b_].clip(lower=0), v_prev[b_]).sum() / sb) if sb > 0 else None
            fila["renov"] = fila["nuevos"] / fila["activos"] if fila["activos"] else None
            fila["tasa_perdida"] = fila["perdidos"] / fila["activos_ini"] if fila["activos_ini"] else None
            flujos.append(fila)

    # ---------------- listas de clientes
    vnom = {o["id"]: o["nombre"] for o in vendedores}

    def lista(mask, col_v, extra=None, n=400):
        d = T[mask].copy()
        d["_v"] = d[col_v]
        d = d.sort_values("_v", ascending=False).head(n)
        out = []
        for cli, r in d.iterrows():
            o = {"cli": int(cli), "nombre": r.nombre, "plaza": r.plaza, "vend": int(r.vend) or None, "vend_nombre": vnom.get(int(r.vend)),
                 "vfuente": r.vfuente, "venta": float(r._v), "ultima": ym(int(r.lp)) if r.lp >= 0 else None,
                 "desde": ym(int(r.fp)) if r.fp >= 0 else None, "sin_compra": int(r.sin_compra), "grado": r.grado if pd.notna(r.grado) else None,
                 "v_ltm": float(r.v_ltm), "v_p1": float(r.v_p1)}
            if extra:
                o.update(extra(r))
            out.append(o)
        return out

    listas = {
        "perdidos_ytd": lista(T.perdido_ytd, "venta_perdida"),
        "perdidos_ltm": lista(T.perdido_ltm, "venta_perdida"),
        f"perdidos_ej{ej_ult % 100}": lista(pd.Series((T.v_eu1 > 0.5) & (T[f"v_ej{ej_ult % 100}"] <= 0.5), index=clis), "v_eu1"),
        "nuevos_ytd": lista(T.nuevo_ytd, "v_ytd"),
        "nuevos_ltm": lista(T.nuevo_ltm, "v_ltm"),
        f"nuevos_ej{ej_ult % 100}": lista(T.nuevo_eu, f"v_ej{ej_ult % 100}"),
        "recuperados_ltm": lista(T.recup_ltm, "v_ltm"),
        "riesgo": lista(T.riesgo, "v_p1", extra=lambda r: {"motivo": r.riesgo_motivo}),
    }

    # ---------------- zonas
    zonas = []
    for pl in C.PLAZAS:
        d = T[T.plaza == pl]
        f_ = {f["ej"]: f for f in flujos if f["plaza"] == pl}
        vs = []
        for o in vendedores:
            v = o["plazas"].get(pl, 0.0)
            if v > 0:
                vs.append({"id": o["id"], "nombre": o["nombre"], "venta": v, "peso_en_vendedor": v / o["ltm"]["venta"] if o["ltm"]["venta"] else None,
                           "indice": o["indice"], "contrib_pct": o["ltm"]["contrib_pct"], "nrr": o["rel"]["nrr"], "ret_trad": o["rel"]["ret_trad"]})
        vs.sort(key=lambda x: -x["venta"])
        tot = vp["ltm"][vp["ltm"].plaza == pl].agg({"usd": "sum", "costo": "sum"})
        tot_a = Lp[(Lp.plaza == pl) & (Lp.m >= P1[0]) & (Lp.m <= P1[1])].usd.sum()
        tot_y = Lp[(Lp.plaza == pl) & (Lp.m >= YTD[0])].usd.sum(); tot_ya = Lp[(Lp.plaza == pl) & (Lp.m >= YTDa[0]) & (Lp.m <= YTDa[1])].usd.sum()
        sin_v = float(vp["ltm"][(vp["ltm"].plaza == pl) & vp["ltm"].cli.isin(T.index[T.vend <= 0])].usd.sum())
        zonas.append({"plaza": pl, "venta": float(tot.usd), "venta_ant": float(tot_a), "crec_ltm": float(tot.usd / tot_a - 1) if tot_a > 0 else None,
                      "venta_ytd": float(tot_y), "venta_ytd_ant": float(tot_ya), "crec": float(tot_y / tot_ya - 1) if tot_ya > 0 else None,
                      "mb_pct": float(1 - tot.costo / tot.usd) if tot.usd else None,
                      "eva": (evas.get("ltm") or {}).get(pl, {}).get("eva"), "eva_ej": (evas.get(f"ej{ej_ult % 100}") or {}).get(pl, {}).get("eva"),
                      "eva_det": (evas.get("ltm") or {}).get(pl),
                      "clientes": int((d.v_ltm > 0.5).sum()), "riesgo": int(d.riesgo.sum()), "venta_riesgo": float(d.loc[d.riesgo, "v_p1"].sum()),
                      "trad": int(d.trad.sum()), "ret_trad": float((d.trad & (d.v_ltm > 0.5)).sum() / d.trad.sum()) if d.trad.sum() else None,
                      "vendedores": vs, "n_vendedores": len([x for x in vs if x["venta"] >= 0.05 * float(tot.usd)]), "venta_sin_vendedor": sin_v,
                      "flujo": {"ytd": f_.get("ytd"), "ej": f_.get(ej_ult)}})

    # ---------------- conciliación con la foto de lo real
    conc = []
    try:
        import extraer as EXR
        R = EXR.leer()
        rv = R["ventas"]
        rv = rv[rv.rub.isin([1, 2, 3, 4])]
        rv = rv.assign(m=rv.ym.map(mi))
        for pk, pd_ in periodos.items():
            a, b = pd_["w"]
            r_ = float(rv[(rv.m >= a) & (rv.m <= b)].usd.sum())
            l_ = float(L[(L.m >= a) & (L.m <= b)].usd.sum())
            lp_ = float(Lp[(Lp.m >= a) & (Lp.m <= b)].usd.sum())
            sv = sum(o[pk]["venta"] for o in vendedores)
            conc.append({"periodo": pd_["t"], "real": r_, "facturas": l_, "fuera_plazas": l_ - lp_, "plazas": lp_, "vendedores": sv,
                         "sin_vendedor": (sin or {}).get(pk, {}).get("venta", 0.0), "dif_real": l_ - r_,
                         "dif_vend": lp_ - sv - (sin or {}).get(pk, {}).get("venta", 0.0),
                         "eva_carteras": sum((o[pk]["eva"] or 0.0) for o in vendedores) + ((sin or {}).get(pk, {}).get("eva") or 0.0),
                         "eva_plazas": sum(v["eva"] for v in (evas.get(pk) or {}).values() if isinstance(v, dict))})
    except Exception as e:
        conc.append({"error": str(e)})

    # ---------------- totales de la empresa
    tot = {}
    for pk in periodos:
        v = T[f"v_{pk}"]
        tot[pk] = {"venta": float(v.sum()), "activos": int((v > 0.5).sum()), "mb": float(v.sum() - T[f"k_{pk}"].sum()),
                   "venta_ant": float(T[f"va_{pk}"].sum())}
    serie = {}
    for ej in (ej_ult - 1, ej_ult, ej_act):
        a, b = ej_meses(ej)
        serie[f"EJ{ej % 100}"] = [float(S[:, j(m)].sum()) if m <= c else None for m in range(a, b + 1)]
    D = {"cerrado": cerrado, "ej_act": ej_act, "ej_ult": ej_ult, "periodos": {k: v["t"] for k, v in periodos.items()},
         "fuente_vendedor": fuente, "propuesta": P_gen, "wacc": C.WACC, "wacc_cc": C.WACC_CON_COSTO, "tasa": C.TASA_IMPUESTO, "min_rank": MIN_RANK,
         "vendedores": vendedores, "sin_vendedor": sin, "flujos": flujos, "listas": listas, "zonas": zonas, "conciliacion": conc,
         "totales": tot, "serie": serie, "eva_plazas": evas, "def": {k: {"t": t, "d": d_, "f": f_} for k, (t, d_, f_) in DEF.items()},
         "fuera_plazas": fuera,
         "cobertura": {"clientes": int(len(T)), "con_vendedor": int((T.vend > 0).sum()),
                       "venta_ltm_con_vendedor": float(T.loc[T.vend > 0, "v_ltm"].sum()), "venta_ltm": float(T.v_ltm.sum()),
                       "conciliados": int((T.vfuente == "conciliado").sum()), "grado": float(T.loc[T.grado.notna(), "v_ltm"].clip(lower=0).sum() / T.v_ltm.clip(lower=0).sum())}}
    D["_T"] = T
    D["_S"] = (S, m0, clis)
    D["hallazgos"] = _hallazgos(D)
    return D


def _hallazgos(D) -> list[dict]:
    """Lecturas automáticas: quién retiene, quién renueva, qué zonas pierden."""
    V = [o for o in D["vendedores"] if o["ltm"]["venta"] >= MIN_RANK]
    out = []
    fm = lambda x: f"USD {x / 1e6:,.2f} M".replace(",", "X").replace(".", ",").replace("X", ".")
    pc = lambda x: f"{x * 100:,.0f} %".replace(",", ".") if x is not None else "–"
    nn = lambda x: f"{x:,}".replace(",", ".")
    r = sorted([o for o in V if o["rel"]["nrr_trad"] is not None and o["rel"]["trad"] >= 8], key=lambda o: -o["rel"]["nrr_trad"])
    if r:
        out.append({"tipo": "ok", "t": "Quiénes retienen a los tradicionales",
                    "d": "Venta de 12 meses de sus clientes tradicionales contra la de los 12 anteriores: " +
                    " · ".join(f"{o['nombre']} {pc(o['rel']['nrr_trad'])} ({o['rel']['trad_ret']} de {o['rel']['trad']} siguen)" for o in r[:3]) +
                    (". Los que más pierden: " + " · ".join(f"{o['nombre']} {pc(o['rel']['nrr_trad'])} ({o['rel']['trad_ret']} de {o['rel']['trad']})" for o in r[-3:][::-1]) if len(r) > 5 else "")})
    n = sorted([o for o in V if o["rel"]["renov"] is not None], key=lambda o: -(o["rel"]["nuevos_eu"] + o["rel"]["nuevos_ytd"]))
    if n:
        out.append({"tipo": "ok", "t": "Quiénes renuevan la cartera",
                    "d": " · ".join(f"{o['nombre']} {o['rel']['nuevos_eu']} nuevos en EJ{D['ej_ult'] % 100} y {o['rel']['nuevos_ytd']} en lo que va ({fm(o['rel']['venta_nuevos_eu'] + o['rel']['venta_nuevos_ytd'])})" for o in n[:3])})
    z = [f for f in D["flujos"] if f["ej"] == D["ej_ult"] and f["plaza"] != "Total" and f["activos_ini"] >= 20]
    z.sort(key=lambda f: (f["grr"] if f["grr"] is not None else 1))
    if z:
        out.append({"tipo": "no", "t": f"Zonas con más fuga en EJ{D['ej_ult'] % 100}",
                    "d": " · ".join(f"{f['plaza']}: GRR {pc(f['grr'])}, {f['perdidos']} perdidos ({fm(f['venta_perdida'])})" for f in z[:3])})
    tz = [f for f in D["flujos"] if f["ej"] == D["ej_ult"] and f["plaza"] == "Total"]
    if tz:
        f = tz[0]
        out.append({"tipo": "av", "t": f"La base de clientes en EJ{D['ej_ult'] % 100}",
                    "d": f"Arrancó con {nn(f['activos_ini'])} clientes, retuvo {nn(f['retenidos'])}, perdió {nn(f['perdidos'])} ({fm(f['venta_perdida'])} que compraban el año anterior), "
                         f"ganó {nn(f['nuevos'])} nuevos ({fm(f['venta_nuevos'])}) y recuperó {nn(f['recuperados'])}. NRR {pc(f['nrr'])} · GRR {pc(f['grr'])}."})
    rk = sorted([o for o in V if o["rel"]["riesgo"]], key=lambda o: -o["rel"]["venta_riesgo"])
    if rk:
        out.append({"tipo": "av", "t": "Carteras con más venta en riesgo",
                    "d": " · ".join(f"{o['nombre']}: {o['rel']['riesgo']} clientes que compraban {fm(o['rel']['venta_riesgo'])}" for o in rk[:3])})
    return out
