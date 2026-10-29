"""Cierre contable · motor: los estados de cada ejercicio medidos de cuatro formas y los puentes entre ellas.

1. Contabilidad registrada (pesos, como está en los libros, con el ajuste por inflación que asentó la empresa).
2. Contabilidad nominal (pesos históricos, sin los asientos de ajuste por inflación; con las diferencias de cambio).
3. Reexpresión propia a moneda de cierre (RT 54, 2.ª parte): las partidas no monetarias y los resultados se reexpresan desde
   su mes de origen; el RECPAM sale por diferencia y se controla con la posición monetaria mes a mes (método directo).
4. Contabilidad en dólares (método temporal): monetarias al tipo de cambio de cierre, no monetarias y resultados al dólar de
   cada asiento; la remedición de las partidas en pesos es el equivalente del RECPAM medido en dólares.
Y la gestión en dólares de la plataforma (Rentabilidad: costo por kardex, rentas de la macro) para conciliarla con la contabilidad.

Saldos patrimoniales: acumulados desde el origen sin asientos de apertura ni de cierre (la apertura del primer ejercicio sí),
así los resultados de ejercicios anteriores quedan en los resultados acumulados aunque la refundición no esté separada.
"""
from __future__ import annotations

import functools
import pickle

import numpy as np
import pandas as pd

import nucleo as N
from . import extraer as X
from . import indices as I
from . import rubros as RB

T = 0.35
BU_DE_LIBROS = True       # bienes de uso e intangibles reexpresados: los de la empresa (ver saldos_cierre_reexp)


# ------------------------------------------------------------------ base: movimientos con su rubro
@functools.lru_cache(maxsize=2)
def _base(firma: tuple) -> dict:
    M = X.movimientos()
    P = X.plan()
    P["CodCuenta"] = P.CodCuenta.str.strip()
    nombre = P.set_index("CodCuenta").Descripcion.astype(str).str.strip().to_dict()
    ajustable = P.set_index("CodCuenta").FlagAjustable.to_dict() if "FlagAjustable" in P else {}
    mon_patron = P.set_index("CodCuenta").IdMonedaPatron.to_dict() if "IdMonedaPatron" in P else {}
    cat = RB.categorias()
    E = pd.read_pickle(X.RAW / "ejercicios.pkl")
    ejs = {int(r.IdEjercicio): (str(r.Fecha_Desde)[:7], str(r.Fecha_Hasta)[:7], str(r.Estado or "")) for r in E.itertuples()}
    M = M[M.ym.notna()].copy()
    M["ej"] = M.ej.astype(int)
    primero = int(M.ej.min())
    # aperturas del patrimonio de cada ejercicio: el capital y sus ajustes sólo se mueven en aperturas y cierres
    AP = M[(M.clase == "APERTURA") & M.cta.str.startswith("3")].copy()
    # clase operativa de cada fila
    M = M[(M.clase != "CIERRE") & ((M.clase != "APERTURA") | (M.ej == primero))].copy()
    # lo nominal se separa por asiento entero (si no, el asiento queda sin contrapartida): las cuentas con nombre de
    # ajuste que se mueven con asientos normales (p. ej. resultado por exposición de mercadería) son operaciones normales
    # «AJUSTE POR REEXPRESION» es la actualización al cambio de cierre de las cuentas en dólares (una diferencia de cambio):
    # va con lo nominal. Sólo los asientos de ajuste por inflación (AXI) son la reexpresión de la norma.
    M["axi"] = M.clase.eq("AXI")
    M["cl"] = M.cta.str[0]
    cuentas = pd.DataFrame({"cta": sorted(M.cta.unique())})
    cuentas["nombre"] = cuentas.cta.map(nombre)
    esp = cuentas.cta.map(lambda c: RB.rubro_esp(c) if c[0] in "123" else None)
    cuentas["rubro"] = esp.map(lambda x: x[0] if x else None)
    cuentas["seccion"] = esp.map(lambda x: x[1] if x else None)
    cuentas["monetaria"] = esp.map(lambda x: x[2] if x else None)
    er = cuentas.apply(lambda r: RB.linea_er(r.cta, r.nombre or "", cat.get(r.cta)) if r.cta[0] in "45" else (None, None), axis=1)
    cuentas["linea"] = er.map(lambda x: x[0])
    cuentas["sub"] = er.map(lambda x: x[1])
    cuentas["me"] = cuentas.apply(lambda r: mon_patron.get(r.cta) == 2 or RB.moneda_extranjera(r.nombre), axis=1)
    cuentas["ajustable_erp"] = cuentas.cta.map(ajustable)
    M = M.merge(cuentas[["cta", "rubro", "seccion", "monetaria", "linea", "sub", "me"]], on="cta", how="left")
    return {"M": M, "cuentas": cuentas, "ejs": ejs, "primero": primero, "tc": _tc_cierre(), "AP": AP}


def firma() -> tuple:
    """Lo que invalida los cálculos: los movimientos leídos del ERP y el mapeo de cuentas."""
    return tuple((f.name, f.stat().st_mtime) for f in sorted(X.RAW.glob("mov_*.pkl"))) + RB.firma_mapeo()


def base() -> dict:
    return _base(firma())


def _tc_cierre() -> pd.Series:
    """Tipo de cambio de cierre de cada mes: el de las facturas en dólares de los últimos 7 días (como el motor)."""
    for p in (N.TRABAJO / "real.pkl", N.AQUI / "datos" / "real.pkl") if hasattr(N, "AQUI") else (N.TRABAJO / "real.pkl",):
        if p.exists():
            R = pickle.load(open(p, "rb"))
            t = R["tc"]
            t = t[t.fin_mes == 1]
            return t.groupby("ym").apply(lambda g: float(np.average(g.cot, weights=g.peso))).sort_index()
    return pd.Series(dtype=float)


def meses_ej(ej: int) -> tuple[str, str]:
    """Primer y último mes del ejercicio; en el ejercicio abierto, el último mes con movimientos y con índice."""
    B = base()
    d, h, _ = B["ejs"][ej]
    ult = min(B["M"].ym.max(), I.indice()[0].index.max())
    return d, min(h, ult)


# ------------------------------------------------------------------ saldos y resultados
def _saldos(M: pd.DataFrame, hasta: str, col: str, sin_axi: bool) -> pd.Series:
    x = M[(M.ym <= hasta) & M.cl.isin(["1", "2", "3"])]
    if sin_axi:
        x = x[~x.axi]
    return x.groupby("cta")[col].sum()


def _resultados(M: pd.DataFrame, desde: str, hasta: str, col: str, sin_axi: bool) -> pd.Series:
    x = M[(M.ym >= desde) & (M.ym <= hasta) & M.cl.isin(["4", "5"])]
    if sin_axi:
        x = x[~x.axi]
    return x.groupby("cta")[col].sum()


def _acum_resultados(M, antes_de: str, col: str, sin_axi: bool) -> float:
    x = M[(M.ym < antes_de) & M.cl.isin(["4", "5"])]
    if sin_axi:
        x = x[~x.axi]
    return float(x[col].sum())


PN_CAP = ("Capital suscripto", "Ajuste de capital", "Reserva legal", "Otras reservas")


def pn_partes(ej: int, modo: str) -> dict | None:
    """Capital, ajuste de capital y reservas al cierre (saldo acreedor positivo).
    libros/nominal: la apertura del ejercicio que registró la empresa + los movimientos del año (nominal: sin ajuste por inflación).
    reexp: la primera apertura con capital (moneda de su mes) + los movimientos normales posteriores, todo a moneda de cierre;
    el capital suscripto queda a su valor nominal y la reexpresión va al ajuste de capital (RT 54)."""
    B = base()
    M, AP, cu = B["M"], B["AP"], B["cuentas"].set_index("cta")
    d, h = meses_ej(ej)
    rub = lambda c: cu.at[c, "rubro"] if c in cu.index else None
    out = {k: 0.0 for k in PN_CAP}
    if modo in ("libros", "nominal"):
        ap = AP[AP.ej == ej]
        if ap.empty:
            return None
        mov = M[(M.ej == ej) & (M.ym <= h) & M.cta.str.startswith(("3.1", "3.2"))]
        if modo == "nominal":
            mov = mov[~mov.axi]
        for x in (ap[ap.cta.str.startswith(("3.1", "3.2"))], mov):
            for r in x.itertuples():
                k = rub(r.cta)
                if k in out:
                    out[k] -= r.ars
        return out
    if modo == "reexp":
        # sin las fechas de aporte anteriores a 2010 (el sistema arranca en 2010) no se puede reexpresar el capital desde su
        # origen: capital, ajuste y reservas se toman de los libros (ya reexpresados por la empresa) y la diferencia de la
        # reexpresión propia queda visible en los resultados no asignados
        return pn_partes(ej, "libros")
    eje0 = sorted(AP.ej.unique())
    if not eje0:
        return None
    ap0 = AP[AP.ej == eje0[0]]
    mov = M[(M.ej >= eje0[0]) & (M.ym <= h) & M.cta.str.startswith(("3.1", "3.2")) & ~M.axi]
    x = pd.concat([ap0[ap0.cta.str.startswith(("3.1", "3.2"))], mov])
    c = I.coef(sorted(x.ym.unique()), h)
    cap_nom = 0.0
    for r in x.itertuples():
        k = rub(r.cta)
        if k is None:
            continue
        v = -r.ars * float(c[r.ym])
        if k in ("Capital suscripto", "Ajuste de capital"):
            out["Ajuste de capital"] += v
            if k == "Capital suscripto":
                cap_nom -= r.ars
        elif k in out:
            out[k] += v
    out["Capital suscripto"] = cap_nom
    out["Ajuste de capital"] -= cap_nom
    return out


def _partir_pn(esp: dict, partes: dict | None) -> dict:
    """Reemplaza capital y reservas por las partes del patrimonio; los resultados no asignados cierran contra el total."""
    if not partes:
        return esp
    total = sum(esp.get(k, 0.0) for k in PN_CAP + ("Resultados no asignados",))
    for k in PN_CAP:
        esp[k] = partes[k]
    esp["Resultados no asignados"] = total - sum(partes.values())
    return esp


def _esp(saldos: pd.Series, cuentas: pd.DataFrame, acum_previo: float, res_ej: float) -> dict:
    """Saldos por rubro (activo +, pasivo y patrimonio +). Resultados no asignados incluye los de ejercicios anteriores."""
    c = cuentas.set_index("cta")
    r = {}
    for cta, v in saldos.items():
        rub = c.at[cta, "rubro"] if cta in c.index else None
        if not rub:
            continue
        sec = c.at[cta, "seccion"]
        r[rub] = r.get(rub, 0.0) + (v if sec in ("AC", "ANC") else -v)
    r["Resultados no asignados"] = r.get("Resultados no asignados", 0.0) - acum_previo
    r["Resultado del ejercicio"] = -res_ej
    return r


def _er(res: pd.Series, cuentas: pd.DataFrame) -> dict:
    c = cuentas.set_index("cta")
    out, sub = {k: 0.0 for k in RB.ER}, {k: 0.0 for k in RB.SUB_FIN}
    for cta, v in res.items():
        if cta not in c.index or not c.at[cta, "linea"]:
            continue
        out[c.at[cta, "linea"]] -= v                       # ingresos +, egresos −
        if c.at[cta, "sub"]:
            sub[c.at[cta, "sub"]] -= v
    out["Resultado bruto"] = out["Ventas netas"] + out["Costo de ventas"]
    out["Resultado antes de impuestos"] = (out["Resultado bruto"] + out["Gastos de comercialización"] + out["Gastos de administración"]
                                           + out["Otros ingresos y egresos"] + out["Resultados financieros y por tenencia"])
    out["Resultado del ejercicio"] = out["Resultado antes de impuestos"] + out["Impuesto a las ganancias"]
    return {"lineas": out, "financieros": sub}


def _totales(r: dict) -> dict:
    sec = {s: 0.0 for s in RB.SECCIONES}
    rub_sec = {x[0]: x[1] for x in RB.ESP}
    rub_sec["Resultado del ejercicio"] = "PN"
    for k, v in r.items():
        sec[rub_sec.get(k, "PN")] += v
    t = {"Activo corriente": sec["AC"], "Activo no corriente": sec["ANC"], "Activo": sec["AC"] + sec["ANC"],
         "Pasivo corriente": sec["PC"], "Pasivo no corriente": sec["PNC"], "Pasivo": sec["PC"] + sec["PNC"], "Patrimonio neto": sec["PN"]}
    t["Diferencia"] = t["Activo"] - t["Pasivo"] - t["Patrimonio neto"]
    return t


# ------------------------------------------------------------------ 1 y 2: contabilidad registrada y nominal (pesos)
def contable(ej: int, sin_axi: bool) -> dict:
    B = base()
    M, cu = B["M"], B["cuentas"]
    d, h = meses_ej(ej)
    s = _saldos(M, h, "ars", sin_axi)
    res = _resultados(M, d, h, "ars", sin_axi)
    previo = _acum_resultados(M, d, "ars", sin_axi)
    esp = _partir_pn(_esp(s, cu, previo, float(res.sum())), pn_partes(ej, "nominal" if sin_axi else "libros"))
    return {"esp": esp, "tot": _totales(esp), "er": _er(res, cu), "cierre": h}


# ------------------------------------------------------------------ 3: reexpresión propia a moneda de cierre
def edad_stock(M: pd.DataFrame, cu: pd.DataFrame, h: str) -> int:
    """Antigüedad promedio del stock al cierre, en meses: la mitad de los meses de venta que cubre (días de inventario ÷ 2).
    Con el stock rotando cada 45 días, reexpresar todos sus movimientos desde el origen deja residuos de compras y ventas
    reexpresadas con coeficientes distintos; se reexpresa el saldo por su antigüedad (RT 54, segunda parte)."""
    lin = cu.set_index("cta").linea
    rub = cu.set_index("cta").rubro
    n = M[~M.axi]
    stock = float(n[(n.ym <= h) & n.cta.map(lambda c: rub.get(c) == "Bienes de cambio")].ars.sum())
    desde = (pd.Period(h) - 11).strftime("%Y-%m")
    cmv = float(n[(n.ym >= desde) & (n.ym <= h) & n.cta.map(lambda c: lin.get(c) == "Costo de ventas")].ars.sum())
    if cmv <= 0 or stock <= 0:
        return 0
    return int(min(12, max(0, round(stock / (cmv / 12) / 2))))


def saldos_cierre_reexp(h: str) -> tuple[pd.Series, dict]:
    """Saldos de las cuentas patrimoniales al cierre h, en moneda de h (Debe − Haber):
    monetarias nominales; bienes de cambio por su antigüedad promedio; el resto de las no monetarias desde su mes de origen."""
    B = base()
    M, cu = B["M"], B["cuentas"]
    N_ = M[~M.axi & (M.ym <= h) & M.cl.isin(["1", "2", "3"])]
    c = I.coef(sorted(N_.ym.unique()), h)
    sal_nom = N_.groupby("cta").ars.sum()
    sal_r = (N_.ars * N_.ym.map(c)).groupby(N_.cta).sum()
    mon = cu.set_index("cta").monetaria
    rub = cu.set_index("cta").rubro
    edad = edad_stock(M, cu, h)
    k_stock = float(I.coef([(pd.Period(h) - edad).strftime("%Y-%m")], h).iloc[0])
    # amortizaciones acumuladas: con el coeficiente promedio del valor de origen de su clase (1.2.02.xx ↔ 1.2.01.xx,
    # 1.2.04 ↔ 1.2.03); reexpresar cada cargo mensual desde su mes subestima lo acumulado de bienes comprados antes
    k_max = float(c.max())

    def k_clase(pref_origen: str) -> float | None:
        o = [x for x in sal_nom.index if x.startswith(pref_origen)]
        vn, vr = float(sal_nom[o].sum()), float(sal_r[o].sum())
        if vn <= 1 or vr <= 0:
            return None
        k = vr / vn
        return k if 1.0 <= k <= k_max else None          # fuera de rango (clases con bajas): se reexpresa mes a mes
    out = {}
    for cta in sal_nom.index:
        if mon.get(cta, True):
            out[cta] = sal_nom[cta]
        elif rub.get(cta) == "Bienes de cambio":
            out[cta] = sal_nom[cta] * k_stock
        elif cta.startswith(("1.2.02.", "1.2.04.")):
            k = k_clase(("1.2.01." if cta.startswith("1.2.02.") else "1.2.03.") + cta[7:9])
            out[cta] = sal_nom[cta] * k if k else sal_r[cta]
        else:
            out[cta] = sal_r[cta]
    # bienes de uso e intangibles: sin las fechas de alta anteriores a 2010 y con bajas, la reexpresión desde el origen es
    # inestable (EJ26 da 2 % sobre libros y EJ25, 38 %). Si la empresa ya los reexpresó (asientos de ajuste por inflación hasta
    # este cierre), se usan los libros y la estimación propia queda como control.
    bu = [x for x in sal_nom.index if x.startswith(("1.2.01.", "1.2.02.", "1.2.03.", "1.2.04."))]
    propio = float(sum(out[x] for x in bu))
    con_axi = M[(M.ym <= h) & M.axi]
    libros_bu = None
    if not con_axi.empty and BU_DE_LIBROS:
        lb = M[(M.ym <= h) & M.cta.str.startswith(("1.2.01.", "1.2.02.", "1.2.03.", "1.2.04."))].groupby("cta").ars.sum()
        for x in set(bu) | set(lb.index):
            out[x] = float(lb.get(x, 0.0))
        libros_bu = float(lb.sum())
    return pd.Series(out), {"edad_stock_meses": edad, "coef_stock": k_stock, "bienes_de_uso_estimacion_propia": propio,
                            "bienes_de_uso_libros": libros_bu}


def costo_ventas_reexp(ej: int) -> dict | None:
    """Costo de ventas en moneda de cierre: existencia inicial + compras y producción − existencia final, con la existencia
    medida por su antigüedad y las compras de cada mes (costo del mes + variación del stock) reexpresadas desde ese mes."""
    B = base()
    M, cu = B["M"], B["cuentas"]
    d, h = meses_ej(ej)
    rub = cu.set_index("cta").rubro
    lin = cu.set_index("cta").linea
    n = M[~M.axi]
    st = n[n.cta.map(lambda c: rub.get(c) == "Bienes de cambio")].groupby("ym").ars.sum().sort_index().cumsum()
    cv = n[(n.ym >= d) & (n.ym <= h) & n.cta.map(lambda c: lin.get(c) == "Costo de ventas")].groupby("ym").ars.sum()
    if cv.empty:
        return None
    meses = pd.period_range(d, h, freq="M").strftime("%Y-%m")
    ini_m = (pd.Period(d) - 1).strftime("%Y-%m")
    saldo = lambda m: float(st[st.index <= m].iloc[-1]) if (st.index <= m).any() else 0.0
    c = I.coef(list(meses) + [ini_m], h)
    compras = sum((float(cv.get(m, 0.0)) + saldo(m) - saldo((pd.Period(m) - 1).strftime("%Y-%m"))) * float(c[m]) for m in meses)
    k_ini = float(I.coef([(pd.Period(ini_m) - edad_stock(M, cu, ini_m)).strftime("%Y-%m")], ini_m).iloc[0]) * float(c[ini_m])
    k_fin = float(I.coef([(pd.Period(h) - edad_stock(M, cu, h)).strftime("%Y-%m")], h).iloc[0])
    ei, ef = saldo(ini_m) * k_ini, saldo(h) * k_fin
    return {"existencia_inicial": ei, "compras": compras, "existencia_final": ef, "cmv": ei + compras - ef}


def reexpresado(ej: int) -> dict:
    B = base()
    M, cu = B["M"], B["cuentas"]
    d, h = meses_ej(ej)
    N_ = M[~M.axi]
    c = I.coef(sorted(N_.ym.unique()), h)
    N_ = N_.assign(k=N_.ym.map(c))
    N_["ars_r"] = N_.ars * N_.k
    # saldos al cierre: monetarias nominales (las de moneda extranjera, al cambio de cierre que ya registró la empresa),
    # bienes de cambio por su antigüedad, el resto de las no monetarias desde su mes de origen
    s, info_stock = saldos_cierre_reexp(h)
    # resultados del ejercicio reexpresados mes a mes
    res = N_[(N_.ym >= d) & (N_.ym <= h) & N_.cl.isin(["4", "5"])]
    res_r = res.groupby("cta").ars_r.sum()
    er = _er(res_r, cu)
    cmv = costo_ventas_reexp(ej)
    if cmv is not None:          # reemplaza el costo reexpresado por mes de venta (la mercadería se compró antes)
        dif = -cmv["cmv"] - er["lineas"]["Costo de ventas"]
        for k in ("Costo de ventas", "Resultado bruto", "Resultado antes de impuestos", "Resultado del ejercicio"):
            er["lineas"][k] += dif
    # patrimonio: capital y reservas desde su origen; el resultado acumulado y el RECPAM salen del balance reexpresado
    esp = _esp(s[[x for x in s.index if x[0] in "12"]], cu, 0.0, 0.0)
    capres = s[[x for x in s.index if x[0] == "3" and not x.startswith("3.3")]]
    for cta, v in capres.items():
        rub = cu.set_index("cta").at[cta, "rubro"]
        esp[rub] = esp.get(rub, 0.0) - v
    activo = sum(v for k, v in esp.items() if k in {x[0] for x in RB.ESP if x[1] in ("AC", "ANC")})
    pasivo = sum(v for k, v in esp.items() if k in {x[0] for x in RB.ESP if x[1] in ("PC", "PNC")})
    pn = activo - pasivo
    cap_res = sum(-v for v in capres.values)
    # patrimonio de inicio reexpresado a esta moneda y transacciones con los dueños del año (dividendos), reexpresadas
    ini = None
    if (ej - 1) in B["ejs"] and ej - 1 >= B["primero"]:
        pi = reexpresado_pn(ej - 1)
        ini = pi * float(I.coef([meses_ej(ej - 1)[1]], h).iloc[0])
    duenos = -float(N_[(N_.ym >= d) & (N_.ym <= h) & N_.cta.str.startswith("3")].ars_r.sum())
    resultado_total = (pn - ini - duenos) if ini is not None else None
    lineas = er["lineas"]
    sin_recpam = lineas["Resultado del ejercicio"]
    # lo que el balance reexpresado explica además de los resultados reexpresados mes a mes = RECPAM (método directo sobre la
    # posición monetaria) + resultado por tenencia y medición del stock (por diferencia)
    residuo = resultado_total - sin_recpam if resultado_total is not None else None
    recpam = recpam_directo(ej) if residuo is not None else None
    tenencia = residuo - recpam if residuo is not None else None
    if residuo is not None:
        lineas = dict(lineas)
        for k in ("Resultados financieros y por tenencia", "Resultado antes de impuestos", "Resultado del ejercicio"):
            lineas[k] += residuo
        er = {"lineas": lineas, "financieros": dict(er["financieros"], **{"RECPAM determinado": recpam,
                                                                         "Tenencia y medición del stock": tenencia})}
    esp["Resultados no asignados"] = pn - cap_res - (resultado_total if resultado_total is not None else sin_recpam)
    esp["Resultado del ejercicio"] = resultado_total if resultado_total is not None else sin_recpam
    esp = _partir_pn(esp, pn_partes(ej, "reexp"))
    return {"esp": esp, "tot": _totales(esp), "er": er, "cierre": h, "recpam": recpam, "recpam_directo": recpam, "tenencia_stock": tenencia,
            "pn_inicio_reexp": ini, "dividendos_y_aportes": duenos, "contexto": I.contexto(h), "stock": info_stock}


@functools.lru_cache(maxsize=64)
def _pn_cache(ej: int, firma: tuple) -> float:
    _, h = meses_ej(ej)
    s, _ = saldos_cierre_reexp(h)
    return float(s[[c for c in s.index if c[0] in "12"]].sum())      # activo − pasivo (Debe − Haber)


def reexpresado_pn(ej: int) -> float:
    return _pn_cache(ej, firma())


def recpam_directo(ej: int) -> float:
    """Control del RECPAM: la posición monetaria neta de cada mes (en pesos nominales) pierde la inflación del mes,
    llevada a moneda de cierre. Positiva (más activos que pasivos monetarios): pérdida."""
    B = base()
    M, cu = B["M"], B["cuentas"]
    d, h = meses_ej(ej)
    mon = cu.set_index("cta").monetaria
    x = M[~M.axi & M.cl.isin(["1", "2"]) & M.cta.map(lambda c: bool(mon.get(c, True)))]
    pm = x.groupby("ym").ars.sum().sort_index().cumsum()           # posición monetaria neta al cierre de cada mes
    meses = pd.period_range(d, h, freq="M").strftime("%Y-%m")
    idx, _ = I.indice()
    out = 0.0
    for m in meses:
        prev = (pd.Period(m) - 1).strftime("%Y-%m")
        pos = float(pm[pm.index <= prev].iloc[-1]) if (pm.index <= prev).any() else 0.0
        inf = float(idx.reindex([m]).iloc[0] / idx.reindex([prev]).iloc[0] - 1)
        out -= pos * inf * float(I.coef([m], h).iloc[0])
    return out


# ------------------------------------------------------------------ 4: contabilidad en dólares (método temporal)
def dolares(ej: int) -> dict:
    B = base()
    M, cu, tc = B["M"], B["cuentas"], B["tc"]
    d, h = meses_ej(ej)
    if h not in tc.index:
        return {"error": f"Sin tipo de cambio de cierre para {h}"}
    t = float(tc[h])
    N_ = M[~M.axi]
    mon = cu.set_index("cta").monetaria
    me = cu.set_index("cta").me

    def esp_al(mes: str, tcm: float) -> tuple[dict, float]:
        # monetarias: su saldo en pesos al tipo de cambio de cierre (la empresa lleva las de moneda extranjera al cambio de
        # cierre con las diferencias de cambio; el campo en dólares del ERP no suma un saldo confiable en esas cuentas:
        # p. ej. CUENTAS A COBRAR U$S da −10,5 M USD con 15,7 M de pesos deudores en 2014). No monetarias: dólar histórico.
        p = N_[(N_.ym <= mes) & N_.cl.isin(["1", "2", "3"])]
        sn, su = p.groupby("cta").ars.sum(), p.groupby("cta").usd.sum()
        s = pd.Series({c: (sn[c] / tcm if mon.get(c, True) else su[c]) for c in sn.index})
        e = _esp(s[[x for x in s.index if x[0] in "12"]], cu, 0.0, 0.0)
        caps = s[[x for x in s.index if x[0] == "3" and not x.startswith("3.3")]]
        for cta, v in caps.items():
            rub = cu.set_index("cta").at[cta, "rubro"]
            e[rub] = e.get(rub, 0.0) - v
        a = sum(v for k, v in e.items() if k in {x[0] for x in RB.ESP if x[1] in ("AC", "ANC")})
        pa = sum(v for k, v in e.items() if k in {x[0] for x in RB.ESP if x[1] in ("PC", "PNC")})
        return e, a - pa

    esp, pn = esp_al(h, t)
    res = _resultados(M, d, h, "usd", True)
    er = _er(res, cu)
    pi = None
    ini_mes = (pd.Period(d) - 1).strftime("%Y-%m")
    if ini_mes in tc.index:
        _, pi = esp_al(ini_mes, float(tc[ini_mes]))
    duenos = -float(N_[(N_.ym >= d) & (N_.ym <= h) & N_.cta.str.startswith("3")].usd.sum())
    total = pn - pi - duenos if pi is not None else None
    lineas = dict(er["lineas"])
    remed = total - lineas["Resultado del ejercicio"] if total is not None else None
    if remed is not None:
        for k in ("Resultados financieros y por tenencia", "Resultado antes de impuestos", "Resultado del ejercicio"):
            lineas[k] += remed
    cap_res = sum(esp.get(k, 0.0) for k in ("Capital suscripto", "Ajuste de capital", "Reserva legal", "Otras reservas"))
    esp["Resultado del ejercicio"] = total if total is not None else er["lineas"]["Resultado del ejercicio"]
    esp["Resultados no asignados"] = pn - cap_res - esp["Resultado del ejercicio"]
    return {"esp": esp, "tot": _totales(esp), "er": {"lineas": lineas, "financieros": dict(er["financieros"], **{"Remedición de partidas en pesos": remed})},
            "remedicion": remed, "tc_cierre": t, "cierre": h}


# ------------------------------------------------------------------ gestión en dólares (Rentabilidad y costo por kardex)
def gestion(ej: int) -> dict | None:
    try:
        import rentabilidad
        f = next((x for x in rentabilidad.serie()["filas"] if x["ej"] == ej), None)
    except Exception:
        f = None
    if not f:
        return None
    M_ = 1e6
    kx = None
    try:
        import costo
        kx = next((x for x in costo.resumen()["filas"] if x["ej"] == ej), None)
    except Exception:
        pass
    g = {"ventas": f["ventas"] * M_, "ventas_insumos": (f.get("ventas_insumos") or 0) * M_, "costo_insumos_contable": (f.get("costo_insumos") or 0) * M_,
         "costo_insumos_kardex": kx["costo_kardex"] * M_ if kx else None,      # el resumen del costo viene en M USD "margen_granos": ((f.get("ventas_granos") or 0) - (f.get("costo_granos") or 0)) * M_,
         "servicios_y_bonif": (f.get("servicios_y_bonif") or 0) * M_, "estructura": -(f.get("gastos_estructura") or 0) * M_,
         "ebit": (f.get("ebit") or 0) * M_, "resultado_neto": (f.get("resultado_neto") or 0) * M_, "nopat": f["nopat"] * M_,
         "eva": f["eva"] * M_, "rentas": {k: (v or 0) * M_ for k, v in (f.get("rentas") or {}).items()},
         "patrimonio": (f.get("patrimonio") or 0) * M_, "capital_invertido": f["K"] * M_, "wacc": f.get("wacc"), "costo_neto": f.get("costo_neto"),
         "eva_margen": f.get("eva_margen"), "interes_proveedores": (f.get("rep_musd") or {}).get("Financiación de proveedores", 0) * M_}
    return g


# ------------------------------------------------------------------ el puente completo de un ejercicio
def puente(ej: int) -> dict:
    reg = contable(ej, False)
    nom = contable(ej, True)
    rx = reexpresado(ej)
    us = dolares(ej)
    ge = gestion(ej)
    h = rx["cierre"]
    tc = base()["tc"].get(h)
    L = lambda r, k: r["er"]["lineas"][k]
    out = {"ej": ej, "cierre": h, "tc_cierre": tc, "contexto": rx["contexto"],
           "registrado": reg, "nominal": nom, "reexpresado": rx, "dolares": us, "gestion": ge}
    # control del ajuste por inflación registrado por la empresa contra la reexpresión propia
    out["control_axi"] = {
        "resultado_registrado": L(reg, "Resultado del ejercicio"), "resultado_reexpresado": L(rx, "Resultado del ejercicio"),
        "pn_registrado": reg["tot"]["Patrimonio neto"], "pn_reexpresado": rx["tot"]["Patrimonio neto"],
        "recpam_registrado": reg["er"]["financieros"].get("RECPAM y reexpresión registrados", 0.0),
        "recpam_propio": rx["recpam"], "recpam_directo": rx["recpam_directo"],
        "rubros": {k: {"registrado": reg["esp"].get(k, 0.0), "reexpresado": rx["esp"].get(k, 0.0)} for k in [x[0] for x in RB.ESP] + ["Resultado del ejercicio"]}}
    # pesos reexpresados contra dólares: lo que separa a los dos es el tipo de cambio real
    if tc and "error" not in us:
        rn_ars_usd = L(rx, "Resultado del ejercicio") / tc
        out["pesos_vs_dolares"] = {"resultado_pesos_al_cierre_en_usd": rn_ars_usd, "resultado_dolares": L(us, "Resultado del ejercicio"),
                                   "efecto_tipo_de_cambio_real": rn_ars_usd - L(us, "Resultado del ejercicio"),
                                   "recpam_en_usd": (rx["recpam"] or 0) / tc, "remedicion_usd": us["remedicion"],
                                   "pn_pesos_en_usd": rx["tot"]["Patrimonio neto"] / tc, "pn_dolares": us["tot"]["Patrimonio neto"]}
    # gestión contra contabilidad, en dólares
    if ge and "error" not in us:
        lu = us["er"]["lineas"]
        k = ge["costo_insumos_kardex"]
        dk = (ge["costo_insumos_contable"] - k) if k is not None else 0.0
        out["gestion_vs_contable"] = {
            "ventas_gestion": ge["ventas"], "ventas_contables_usd": lu["Ventas netas"],
            "resultado_gestion": ge["resultado_neto"], "resultado_contable_usd": lu["Resultado del ejercicio"],
            "ajuste_costo_kardex": dk,
            "resultado_gestion_con_kardex": ge["resultado_neto"] + dk * (1 - T),
            "rentas_macro": sum(ge["rentas"].values()), "interes_proveedores_reclasificado": ge["interes_proveedores"],
            "metodo_de_conversion": lu["Resultado del ejercicio"] - ge["resultado_neto"],
            "nopat": ge["nopat"], "eva": ge["eva"], "margen_neto_contable": lu["Resultado del ejercicio"] / lu["Ventas netas"] if lu["Ventas netas"] else None,
            "margen_eva": ge["eva_margen"]}
    return out
