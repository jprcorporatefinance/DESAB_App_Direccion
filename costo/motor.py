"""Kardex de mercadería a costo promedio ponderado móvil, operación por operación, para toda la historia.

Unidad de cálculo: artículo × condición (P propia, T cuenta y orden), para toda la empresa (las transferencias entre
depósitos no cambian el costo). Orden dentro del día: compras, producción, ajustes, ventas.

Reglas
  compra (q > 0)       entra con su valor. Si había stock negativo (se vendió antes de la factura del proveedor), las unidades
                       que lo cubren se revalúan al precio real y la diferencia va a «ajuste por venta anticipada».
  devolución a prov.   (compra con q < 0) sale al promedio; la diferencia con el precio de la nota va a «diferencia en devoluciones».
  ajuste de precio     (compra con q = 0) se suma al valor del stock si hay stock; si no, va directo al costo.
  venta (q > 0)        sale al promedio del momento.
  devolución cliente   (venta con q < 0) vuelve a entrar al promedio del momento.
  ajuste de stock      (roturas, diferencias) sale o entra al promedio: «mermas y ajustes».
  producción           consume las materias primas al promedio; el terminado entra con ese costo.
Sin ninguna compra previa del artículo el costo queda sin base: se usa el costo que grabó el sistema en la factura y se marca.

Correcciones de datos (v2, noviembre 2026), cada una marcada en el libro para poder auditarla:
  cambio de código     un remito AS−/AS+ que pasa mercadería de un artículo a otro (observación «CAMBIO…», «PASE…», o un
                       par AS+/AS− del mismo día y sucursal con la misma cantidad) es un traspaso: el que entra lleva el
                       costo del que sale. Antes entraba al promedio del destino y creaba valor de la nada (MILL 522: 1,9 M).
  claves cruzadas      la alfalfa se agrupa por variedad sin espacios (WL919 = WL 919); los graneles sin código de materia
                       prima van al silo de su materia prima por producto (urea y fosfato importados); los parentales de
                       la producción de semilla llevan su propio kardex.
  tipo de cambio       una compra en pesos con una cotización a más de 20 % de la del día (o del mes) se convierte a la
                       cotización de referencia: suele ser la de antes de una devaluación.
  unidades             una compra o venta cuyo precio unitario es «relación × precio habitual» se cargó en envases y no
                       en la unidad base: la cantidad se multiplica por la relación del envase.
  grupos comerciales   (v3) el «producto» del ERP a veces agrupa productos distintos (fungicidas de una marca, todas las mezclas de
                       la planta): cada producto con precio de compra propio lleva su kardex (ver _separar_grupos).

v4 (noviembre 2026, propuesta de automatización del costo):
  ajuste de precio     una nota de crédito o débito sin unidades (o con unidades pero precio < 50 % del de compra) se reparte
                       entre lo que sigue en stock de las compras de los VENTANA_NC días anteriores (baja el promedio) y lo
                       ya vendido (va al costo del mes en que se registra). Antes iba entera al stock aunque ya se hubiera vendido.
  NC sin artículo      las notas de proveedores cargadas sin artículo se clasifican (precio, plan, canje, no inventariable) y se
                       imputan al artículo: código en la descripción, factura referida o reparto por las compras al proveedor.
                       Los planes de proveedores pueden estimar la bonificación al comprar (ver gestion.py).
"""
from __future__ import annotations

import pathlib
import re

import numpy as np
import pandas as pd

import nucleo as N

RAW = N.TRABAJO / "costo" / "raw"
INICIO = "2012-07-01"                     # primer cierre mensual del sistema con stock valuado: junio de 2012
ORDEN = {"inicial": -1, "compra": 0, "produccion": 1, "consumo": 1, "traspaso": 2, "ajuste": 2, "venta": 3, "fisico": 9}
TOL_TC = 0.20                             # desvío tolerado de la cotización de una compra en pesos contra la de referencia
REL_MIN = 4                               # relación mínima del envase para corregir cantidades cargadas en envases
MP_DE_PRODUCTO = {11: 1, 17: 2, 15: 3, 509: 4, 768: 8, 14: 15}   # producto granel → materia prima de la planta (silo)
CAMBIO_RX = r"CAMBIO|PASE|TRASPAS|RECLASIF"
TOL_GRUPO = 0.20                          # v3: desvío de precio de compra que separa a un producto de su grupo comercial
TOL_NC_PRECIO = 0.50                      # v4: NC con cantidad y precio < 50 % del de compra = ajuste de precio, no devolución
VENTANA_NC = 180                          # v4: días de compras a los que se refiere un ajuste de precio (salvo que el evento traiga otra)
# Packs que se compran armados y se venden por componente sin registrar el desarme. Al cierre de cada ejercicio el stock del
# pack se desarma: sale el pack a su promedio y entran los componentes con ese costo, repartido por el precio de compra de
# cada componente en el ejercicio. Composición verificada con los faltantes: Dual Gold x 6,5 L vendió 234.061 L sin compra
# (36.009 unidades) y Gesaprim 90 x 10 kg 334.060 kg (33.406 bolsas) frente a 36.673 packs comprados y nunca vendidos.
DESARMES = {458: [(15, 10.0), (570, 6.5)]}   # BICEP PACK GOLD = 1 GESAPRIM 90 x 10 kg + 1 DUAL GOLD x 6,5 L


def claves(detalle: bool = False):
    """Clave de kardex de cada artículo. Los graneles de una misma materia prima (urea, fosfatos…) de distintos proveedores
    comparten silo y entran a la planta como una sola materia prima: un único kardex «MP n». La alfalfa se compra pura y se
    vende peleteada con otro código: un kardex por variedad. El resto, un kardex por artículo."""
    a = pd.read_pickle(RAW / "articulos.pkl")
    # mismo producto en distintos envases (DUAL GOLD x 20 y x 6,5 Lts): las cantidades vienen en la unidad base (litros, kilos),
    # así que el kardex se lleva por producto y unidad de medida
    med = a.medida.fillna("").str.upper().str.replace(".", "", regex=False).str.strip()
    k = ("P" + a.idprod.fillna(0).astype(int).astype(str) + " " + med).where(a.idprod.fillna(0) > 0, a.art.astype(str))
    regla = pd.Series(np.where(a.idprod.fillna(0) > 0, "producto y unidad", "artículo"), index=a.index, dtype=object)
    mp = a.mp.fillna(0).astype(int)
    pool = (mp > 0) & (a.modo.fillna("") != "PP") & (a.es_prod.fillna(0) == 0) & ~mp.isin([5, 6, 7, 18])   # sin envases
    k = k.where(~pool, "MP " + mp.astype(str)); regla[pool] = "silo de materia prima"
    d = a.articulo.fillna("").str.upper(); gr = d.str.contains("GRANEL") & (a.modo.fillna("") != "PP") & ~d.str.contains(" PP")
    for n, pre in ((1, "FOSFATO MONOAMONICO"), (2, "UREA GRANULADA"), (3, "SUPER FOSFATO SIMPLE")):   # importados sin código de MP
        x = gr & d.str.startswith(pre) & (mp == 0); k = k.where(~x, f"MP {n}"); regla[x] = "silo de materia prima"
    # v2: graneles de reventa sin código de MP (descripciones truncadas «Grane», otros proveedores) van al silo de la materia prima
    # de su producto; no los de terceros («3°»), ni las mezclas propias, ni las bolsas PP. Los importados con modo PP quedan
    # aparte a propósito: no tienen ni ventas ni consumo registrados y mezclarlos encarecería la planta sin prueba de que
    # pasaron por el silo (se informan en el control como compras sin salida).
    granel = d.str.contains("GRANE") & (a.modo.fillna("") != "PP") & ~d.str.contains("3°") & ~d.str.contains("MEZCLA") & ~d.str.contains(" PP ") & (a.es_prod.fillna(0) == 0)
    mpp = a.idprod.map(MP_DE_PRODUCTO)
    x = granel & (mp == 0) & mpp.notna() & ~k.str.startswith("MP ")
    k = k.where(~x, "MP " + mpp.fillna(0).astype(int).astype(str)); regla[x] = "v2: granel al silo de su materia prima"
    # v2: parentales (insumo de la producción propia de semilla): kardex propio, no se mezclan con la semilla comercial
    x = d.str.contains("PARENTAL"); k = k.where(~x, a.art.astype(str)); regla[x] = "v2: parental con kardex propio"
    var = d.str.extract(r"ALF\.\s*(?:PURA\s+)?(?:FS\s+)?(WL\s*\d+|PIONEER\s*\d+|[A-ZÑ]+)", expand=False)
    alf = a.subtipo.fillna("").str.contains("ALFALFA") & var.notna()
    k = k.where(~alf, "ALF " + var.fillna("").str.replace(r"\s+", "", regex=True))   # v2: WL 919 = WL919
    viejo = "ALF " + var.fillna("").str.replace(r"\s+", " ", regex=True)
    regla[alf] = np.where(viejo[alf] != k[alf], "v2: alfalfa unificada por variedad", "alfalfa por variedad")
    k, regla = _separar_grupos(a, k, regla)
    if detalle:
        return pd.DataFrame({"art": a.art.values, "articulo": a.articulo.values, "clave": k.values, "regla": regla.values})
    return pd.Series(k.values, index=a.art.values)


_ENVASE = re.compile(r"\s*(\bVEJIGA\b|\bBIDON\b|\bBOLSON\b|\bBOLSA\b)?\s*\bX\s*[\d.,]+\s*(LTS|LT|L|KGS|KG|K|TN|T|M|ML|GRS|GR|G|UNID|U|CC)?\.?(\s*\bSEM\.?)?\s*$")


def _sin_envase(d) -> str:
    """Descripción sin la presentación: «DUAL GOLD x 20 Lts.» y «DUAL GOLD x 6,5 Lts.» → «DUAL GOLD»; «… Granel» y «… Bolson x 1 Tn.» igual."""
    d = re.sub(r"\s+", " ", str(d).upper()).strip()
    d = re.sub(r"\s*\bGRANEL\b\.?\s*$", "", d)
    for _ in range(2):
        d = _ENVASE.sub("", d).strip()
    d = re.sub(r"\s*\b(BOLSON|BIDON|VEJIGA|BOLSA)\b\s*$", "", d)
    return d.strip(" .-")


def _separar_grupos(a: pd.DataFrame, k: pd.Series, regla: pd.Series):
    """v3 (noviembre 2026). El «producto» del ERP es a veces una agrupación comercial y no un producto: «FUNGICIDAS CORTEVA» junta
    Stinger (21 USD/L), Zorvec (96) y Bexfond (6,6); «MEZCLAS DESAB» junta todas las fórmulas de la planta (de 530 a 790 USD/t).
    Con un solo kardex cada venta salía al promedio del grupo: el total no cambia, pero el margen por artículo, producto y
    subfamilia sí (Zorvec salía a 20 USD/L). Regla: dentro de un grupo, cada producto (la descripción sin el envase) lleva su propio
    kardex si su precio de compra desde 2019 se aparta más de TOL_GRUPO del promedio del grupo; las fórmulas de la planta, siempre.
    Las presentaciones de un mismo producto (x 20 y x 6,5 L, granel y bolsón) siguen juntas, y lo que no tiene compras propias
    queda en el grupo (se vendió con un código y se compró con otro)."""
    C = pd.read_pickle(RAW / "compras.pkl")
    C = C[(C.tipo != "OC") & (C.cant.astype(float) > 0) & (C.usd.astype(float) > 0) & (pd.to_datetime(C.fecha) >= "2019-07-01")]
    q = C.groupby("art").cant.sum().astype(float); v = C.groupby("art").usd.sum().astype(float)
    D = pd.DataFrame({"clave": k.values, "regla": regla.values, "n": a.articulo.map(_sin_envase).values,
                      "planta": (a.es_prod.fillna(0).astype(int) == 1).values, "q": a.art.map(q).fillna(0).values, "v": a.art.map(v).fillna(0).values},
                     index=k.index)
    nueva = D.clave.copy()
    for cl, g in D[D.regla == "producto y unidad"].groupby("clave"):
        if g.n.nunique() < 2:
            continue
        gg = g.groupby("n").agg(q=("q", "sum"), v=("v", "sum"), planta=("planta", "any"))
        if gg.planta.any():
            sep = list(gg.index)
        else:
            con = gg[gg.q > 0]
            if len(con) < 2:
                continue
            pu = con.v / con.q
            med = float(np.average(pu, weights=con.v))
            sep = [n for n, p in pu.items() if abs(p / med - 1) > TOL_GRUPO]
        for n in sep:
            i = g.index[g.n == n]
            nueva[i] = f"{cl} · {n}"
    ch = nueva != D.clave
    regla = regla.copy(); regla[ch] = "v3: producto separado de su grupo comercial"
    return nueva, regla


def _tc_referencia(C: pd.DataFrame) -> pd.Series:
    """Cotización de referencia de cada compra: mediana de las cotizaciones grabadas ese día (con 3 o más comprobantes);
    si no, la mediana del mes."""
    f = pd.to_datetime(C.fecha); tc = pd.to_numeric(C.tc, errors="coerce").where(lambda x: x > 0)
    dia = tc.groupby(f.dt.date).agg(["median", "count"])
    mes = tc.groupby(f.dt.to_period("M")).median()
    r_dia = f.dt.date.map(dia["median"].where(dia["count"] >= 3))
    return r_dia.fillna(f.dt.to_period("M").map(mes)).astype(float)


def _corregir_unidades(X: pd.DataFrame, rel: pd.Series) -> pd.Series:
    """Renglones cargados en envases en vez de la unidad base: el precio unitario es «relación × precio habitual» del artículo.
    Devuelve la máscara y multiplica la cantidad por la relación."""
    r_ = X.art.map(rel).fillna(1).astype(float)
    q = X.cant.astype(float).abs(); v = X.usd.astype(float).abs()
    p = (v / q.where(q > 0)).where(v > 0)
    med = p.groupby(X.art).transform("median")
    x = p / med
    m = (r_ >= REL_MIN) & (x > 0.7 * r_) & (x < 1.3 * r_)
    X.loc[m, "cant"] = X.loc[m, "cant"].astype(float) * r_[m]
    return m.fillna(False)


def _traspasos(A: pd.DataFrame) -> pd.Series:
    """Grupo de traspaso de cada renglón de ajuste (NaN si es un ajuste común). Un cambio de código es el conjunto de AS+/AS−
    del mismo día y sucursal con observación de cambio o pase; sin observación, un AS+ y un AS− del mismo día y sucursal con la
    misma cantidad en artículos distintos. Sólo vale si hay salida y entrada."""
    o = A.obs.fillna("").str.upper()
    g = pd.Series(np.nan, index=A.index, dtype=object)
    cam = o.str.contains(CAMBIO_RX) & ~o.str.contains("ERROR")
    key = A.fecha.astype(str) + "|" + A.suc.astype(str)
    g[cam] = "C|" + key[cam]
    resto = ~cam & A.tipo.isin(["AS+", "AS-"])
    kq = key + "|" + A.cant.astype(float).abs().round(3).astype(str)
    R = A[resto].assign(kq=kq[resto])
    n = R.groupby("kq").agg(pos=("cant", lambda s: (s > 0).sum()), neg=("cant", lambda s: (s < 0).sum()), arts=("art", "nunique"))
    ok = n[(n.pos == 1) & (n.neg == 1) & (n.arts == 2)].index
    m = resto & kq.isin(ok)
    g[m] = "P|" + kq[m]
    # sin salida o sin entrada no es un traspaso
    sg = A.cant.astype(float).groupby(g).agg([lambda s: (s > 0).any(), lambda s: (s < 0).any()])
    val = sg[sg.iloc[:, 0] & sg.iloc[:, 1]].index
    return g.where(g.isin(val))


def _desarmes(E: pd.DataFrame, C: pd.DataFrame) -> pd.DataFrame:
    """Eventos de desarme al 30/6 de cada ejercicio: un grupo de traspaso con la salida del pack y la entrada de sus componentes."""
    filas = []
    f = pd.to_datetime(C.fecha); ejc = f.dt.year + (f.dt.month >= 7)
    Cq = C[(C.cant.astype(float) > 0) & (C.usd.astype(float) > 0)]
    pu = (Cq.usd.astype(float) / Cq.cant.astype(float))
    for pack, comps in DESARMES.items():
        g = E[E.art == pack]
        if g.empty:
            continue
        d = np.where(g.clase.isin(["venta", "consumo"]), -1.0, 1.0) * g.cant.astype(float).values
        mov = pd.Series(d, index=pd.to_datetime(g.fecha).values).sort_index()
        e0, e1 = int(mov.index.min().year + (mov.index.min().month >= 7)), int(mov.index.max().year + (mov.index.max().month >= 7))
        hecho = 0.0
        for e in range(e0, e1 + 1):
            cierre = pd.Timestamp(f"{e}-06-30")
            if cierre > pd.Timestamp.today():
                break
            q = float(mov[mov.index <= cierre].sum()) - hecho
            if q <= 1e-6:
                continue
            hecho += q
            grupo = f"D|{pack}|{e}"
            filas.append({"clase": "traspaso", "fecha": cierre, "art": pack, "cond": "P", "cant": -q, "valor": 0.0, "peso": q,
                          "tipo": "DES-", "grupo": grupo})
            for comp, x in comps:
                ref = pu[(Cq.art == comp) & (ejc[Cq.index] == e)]
                ref = float(ref.median()) if len(ref) else float(pu[Cq.art == comp].median())
                filas.append({"clase": "traspaso", "fecha": cierre, "art": comp, "cond": "P", "cant": q * x, "valor": 0.0,
                              "peso": q * x * ref, "tipo": "DES+", "grupo": grupo})
    D = pd.DataFrame(filas)
    if len(D):
        D = D.assign(idtr=0, ren=0, suc=0, contraparte="Desarme de pack al cierre", obs="desarme de pack")
    return D


def eventos() -> pd.DataFrame:
    K = claves()
    a_rel = pd.read_pickle(RAW / "articulos.pkl").set_index("art").relacion.astype(float)
    C = pd.read_pickle(RAW / "compras.pkl")
    C = C[C.tipo != "OC"].copy()                                  # órdenes de compra: no son facturas
    neg = C.tipo.isin(["NC", "LC"])                               # vienen con cantidad negativa e importe positivo
    C.loc[neg, "usd"] = -C.loc[neg, "usd"].abs(); C.loc[neg, "cant"] = -C.loc[neg, "cant"].abs()
    # v2: compras en pesos convertidas con una cotización fuera de rango → cotización de referencia del día
    C["usd"] = C.usd.astype(float); ars = pd.to_numeric(C.ars, errors="coerce").abs(); tc = pd.to_numeric(C.tc, errors="coerce")
    ref = _tc_referencia(C)
    fuera = (C.moneda.fillna(1).astype(int) != 2) & (ars > 0) & (tc > 0) & ref.notna() & ((tc / ref - 1).abs() > TOL_TC)
    nuevo = np.sign(C.usd).replace(0, 1) * ars / ref
    C["corr_tc"] = np.where(fuera, nuevo - C.usd, 0.0)
    C.loc[fuera, "usd"] = nuevo[fuera]
    C["corr_unidad"] = _corregir_unidades(C, a_rel)
    # v4: nota de crédito con cantidad pero con un precio unitario menor a la mitad del de compra: es un ajuste de precio
    # (bonificación cargada con las unidades a las que se aplica), no una devolución; no saca unidades del stock
    C["cant"] = C.cant.astype(float)
    fc = C[C.tipo.isin(["FC", "FCE", "LI"]) & (C.cant > 0) & (C.usd > 0)]
    pm = fc.groupby("art").usd.sum() / fc.groupby("art").cant.sum()
    ncq = C.tipo.isin(["NC", "LC"]) & (C.cant < 0)
    r_ = (C.usd.abs() / C.cant.abs().where(C.cant.abs() > 0)) / C.art.map(pm)
    C["nc_precio"] = ncq & (r_ > 0) & (r_ < TOL_NC_PRECIO)
    C.loc[C.nc_precio, "cant"] = 0.0
    C["cond"] = np.where(C.cyo.fillna(0).astype(int) == 1, "T", "P")
    C["clase"] = "compra"
    C["valor"] = C.usd.astype(float)
    V = pd.read_pickle(RAW / "ventas.pkl")
    V["cond"] = V["cond"].where(V["cond"].isin(["P", "T"]), "P")
    V["clase"] = "venta"
    V["valor"] = V.usd.astype(float)
    V["corr_unidad"] = _corregir_unidades(V, a_rel)
    A = pd.read_pickle(RAW / "ajustes.pkl")
    A = A[A.cond == "P"].copy()
    A["clase"] = "ajuste"
    A["grupo"] = _traspasos(A)                                     # v2: cambios de código
    A.loc[A.grupo.notna(), "clase"] = "traspaso"
    A["valor"] = 0.0
    cols = ["clase", "fecha", "art", "cond", "cant", "valor", "idtr", "ren", "tipo", "suc"]
    ev = [C.assign(contraparte=C.proveedor)[cols + ["contraparte", "idprov", "letra", "pv", "nro", "corr_tc", "corr_unidad"]],
          V.assign(contraparte=None)[cols + ["costo_erp", "idcli", "letra", "nro", "corr_unidad"] + [c for c in ("idvend", "idzona", "idcv") if c in V]],
          A[cols + ["grupo", "obs"]]]
    # producción de la planta: el terminado entra (su valor sale del consumo) y las materias primas salen
    P = pd.read_pickle(RAW / "produccion.pkl"); I = pd.read_pickle(RAW / "produccion_items.pkl")
    a = pd.read_pickle(RAW / "articulos.pkl")
    mp_art = a[a.mp.fillna(0) > 0].groupby("mp").art.first()
    f = (1 - P.rech.fillna(0) / P.cant.where(P.cant > 0)).clip(0, 1).fillna(1)   # lo rechazado no se produjo
    P = P.assign(cant=P.cant * f, factor=f)
    P = P.assign(clase="produccion", cond="P", valor=0.0, idtr=P.orden, ren=0, tipo="OP+", contraparte="Planta de mezclas")
    I = I.merge(P[["orden", "fecha", "suc", "factor"]], on="orden")
    I["cant"] = I.cant * I.factor
    I = I.assign(clase="consumo", cond="P", valor=0.0, idtr=I.orden, tipo="OP-", contraparte="Planta de mezclas",
                 clave="MP " + I.mp.astype(int).astype(str), art=I.mp.map(mp_art))
    # la planta fabrica contra pedido: lo que las órdenes declaran por encima de lo vendido en el año no se produjo
    # (órdenes repetidas o parciales). Se escala cada orden por producto y ejercicio a lo vendido; el consumo, igual.
    P["clave"] = P.art.map(K); P["ej"] = pd.to_datetime(P.fecha).dt.year + (pd.to_datetime(P.fecha).dt.month >= 7)
    Vn = V.assign(clave=V.art.map(K), ej=pd.to_datetime(V.fecha).dt.year + (pd.to_datetime(V.fecha).dt.month >= 7)).groupby(["clave", "ej"]).cant.sum()
    pr = P.groupby(["clave", "ej"]).cant.sum()
    fac = (Vn.reindex(pr.index).fillna(0) / pr).clip(0.3, 1.0)
    P["escala"] = [fac.get((k, e), 1.0) for k, e in zip(P.clave, P.ej)]
    P["cant"] = P.cant * P.escala; P["factor"] = P.factor * P.escala
    I["cant"] = I.cant * I.orden.map(P.set_index("orden").escala).fillna(1.0)
    P = P.drop(columns=["clave", "ej"])
    env = I.mp.isin([5, 6, 7, 18])                                 # envases: kardex propio del artículo
    I.loc[env, "clave"] = I.loc[env, "art"].astype("Int64").astype(str)
    ev += [P[cols + ["contraparte"]], I[cols + ["contraparte", "clave"]]]
    # stock inicial al 30/6/2012: cantidad física propia y su valor según el cierre mensual del sistema (cierremitems)
    S = pd.read_pickle(RAW / "cierre.pkl"); S = S[(S.anio == 2012) & (S.fis_p > 0)]
    S = S.assign(clase="inicial", fecha=pd.Timestamp(INICIO), cond="P", cant=S.fis_p, valor=S.fis_p * S.costo, idtr=0, ren=0, tipo="INI",
                 suc=0, contraparte="Stock al 30/6/2012 (cierre del sistema)")
    ev.append(S[cols + ["contraparte"]])
    # v4: notas de crédito y débito de proveedores sin artículo (diferencias de precio, planes y rebates, canje): se imputan
    # al artículo (código en la descripción, factura referida o reparto por las compras al proveedor) como ajustes de precio
    try:
        from . import gestion as GE
        NCx = GE.eventos_nc(C, K)
        if len(NCx):
            ev.append(NCx)
    except Exception:
        import traceback
        traceback.print_exc()
    E = pd.concat(ev, ignore_index=True)
    E["ventana"] = pd.to_numeric(E["ventana"], errors="coerce").fillna(VENTANA_NC) if "ventana" in E else float(VENTANA_NC)
    E["clave"] = E["clave"].where(E["clave"].notna(), E.art.map(K)) if "clave" in E else E.art.map(K)
    E["clave"] = E["clave"].fillna(E.art.astype(str))
    E["fecha"] = pd.to_datetime(E.fecha)
    E = E[E.fecha >= INICIO].copy()
    # v2: desarme de packs y peso de reparto de cada traspaso (en un cambio de código, la cantidad)
    Dz = _desarmes(E, C)
    if len(Dz):
        Dz["clave"] = Dz.art.map(K).fillna(Dz.art.astype(str))
        E = pd.concat([E, Dz], ignore_index=True)
    if "peso" not in E:
        E["peso"] = np.nan
    E["peso"] = E.peso.where(E.peso.notna(), E.cant.astype(float).abs())
    E["cond_orig"] = E["cond"]
    E["cond"] = "U"           # propio y cuenta y orden en un solo kardex: la liquidación de CyO es la compra de lo que se vendió
    E["cant"] = E.cant.astype(float)
    # alfalfa: se compra pura y se vende peleteada (el recubrimiento suma peso). Los kilos de alfalfa pura comprados se llevan
    # a kilos vendibles con el rendimiento observado de cada variedad: (kilos vendidos − kilos comprados ya peleteados) ÷ kilos puros
    a = pd.read_pickle(RAW / "articulos.pkl"); pura = set(a.loc[a.articulo.fillna("").str.contains("PURA"), "art"])
    alf = E.clave.str.startswith("ALF ")
    E["rendimiento"] = 1.0
    for k, g in E[alf].groupby("clave"):
        cp = g[(g.clase == "compra") & g.art.isin(pura)].cant.sum()
        if cp <= 0:
            continue
        r = (g[g.clase == "venta"].cant.sum() - g[(g.clase == "compra") & ~g.art.isin(pura)].cant.sum()) / cp
        r = float(min(max(r, 1.0), 1.8))
        m = (E.clave == k) & (E.clase == "compra") & E.art.isin(pura)
        E.loc[m, "cant"] = E.loc[m, "cant"] * r; E.loc[m, "rendimiento"] = r
    E["o"] = E.clase.map(ORDEN)
    return E.sort_values(["clave", "cond", "fecha", "o", "idtr", "ren"], kind="mergesort").reset_index(drop=True)


def correr(E: pd.DataFrame) -> pd.DataFrame:
    """Recorre los eventos y devuelve el libro: por evento, costo imputado, stock y valor después, promedio y la línea de costo."""
    n = len(E)
    costo = np.zeros(n); ajuste = np.zeros(n); q_desp = np.zeros(n); v_desp = np.zeros(n); prom = np.full(n, np.nan)
    linea = np.empty(n, dtype=object); sin_base = np.zeros(n, dtype=bool)
    art = E.clave.values; cond = E.cond.values; clase = E.clase.values; q = E.cant.values; val = E.valor.values
    tipo_ = E.tipo.values
    ejv = (E.fecha.dt.year + (E.fecha.dt.month >= 7)).values
    reg_q = np.zeros(n); reg_v = np.zeros(n)
    erp = E.costo_erp.fillna(0).astype(float).values if "costo_erp" in E else np.zeros(n)
    # v4: un ajuste de precio sin unidades (nota de crédito o débito, bonificación de un plan) se reparte entre lo que sigue en
    # stock y lo ya vendido de las compras a las que se refiere (las de los «ventana» días anteriores)
    dia = E.fecha.values.astype("datetime64[D]").astype(np.int64)
    vent = E.ventana.fillna(VENTANA_NC).astype(float).values if "ventana" in E else np.full(n, float(VENTANA_NC))
    al_st = np.zeros(n); al_co = np.zeros(n)
    hist_d: list = []; hist_q: list = []
    Q = V = 0.0; ult = np.nan; clave = None; ej_act = None; neg_prev = False
    for i in range(n):
        k = (art[i], cond[i])
        if k != clave:
            clave = k; Q = V = 0.0; ult = np.nan; ej_act = ejv[i]; neg_prev = False; hist_d = []; hist_q = []
        if ejv[i] != ej_act:
            # cierre de ejercicio: un faltante que sigue negativo dos cierres seguidos no es un desfase de facturas sino
            # ventas sin compra registrada en este producto; se regulariza a cero (sin efecto en el costo) y se informa
            neg = Q < -1e-6
            if neg and neg_prev:
                reg_q[i] = -Q; reg_v[i] = -V; Q = V = 0.0; neg = False
            neg_prev = neg
            ej_act = ejv[i]
        c = clase[i]; qi = q[i]
        avg = V / Q if Q > 1e-9 else (V / Q if Q < -1e-9 else ult)
        if c == "fisico":
            a = (V / Q) if Q > 1e-9 else ult
            if not (a == a):
                a = 0.0
            ajuste[i] = V - qi * a                    # lo que desaparece (o aparece) contra el físico va al costo
            linea[i] = "Diferencias de inventario al cierre"
            Q = qi; V = qi * a
            q_desp[i] = Q; v_desp[i] = V; prom[i] = a if a else np.nan
            continue
        tr = c == "traspaso"
        if tr:                                        # v2: el que entra es una compra al costo del que sale; el que sale, un ajuste
            c = "compra" if qi > 0 else "ajuste"
        if c in ("produccion", "inicial"):
            c = "compra"
        if c == "compra":
            if qi > 1e-9:
                p = val[i] / qi
                if Q < -1e-9:
                    B = min(qi, -Q); avg_b = V / Q
                    A = B * (p - avg_b)
                    ajuste[i] = A; linea[i] = "Ajuste por venta anticipada"
                    V = V + B * avg_b + (qi - B) * p
                else:
                    V += val[i]; linea[i] = "Compra"
                Q += qi
                ult = p if Q <= 1e-9 else V / Q
                if clase[i] == "compra":
                    hist_d.append(dia[i]); hist_q.append(qi)
            elif qi < -1e-9:
                a = avg if avg == avg else val[i] / qi
                ajuste[i] = val[i] - qi * a          # lo que no explica el promedio
                V += qi * a; Q += qi; linea[i] = "Diferencia en devoluciones a proveedor"
            else:
                if Q > 1e-9:
                    # unidades compradas en la ventana del ajuste; lo que de ellas sigue en stock recibe su parte, el resto va al costo
                    desde = dia[i] - vent[i]; comp = 0.0
                    for j in range(len(hist_d) - 1, -1, -1):
                        if hist_d[j] < desde:
                            break
                        comp += hist_q[j]
                    share = 1.0 if comp <= 1e-9 else min(1.0, Q / comp)
                    st = share * val[i]
                    if V + st < 0.1 * V:                  # el stock no puede quedar casi sin valor por un ajuste: el exceso va al costo
                        st = -0.9 * V
                    al_st[i] = st; al_co[i] = val[i] - st
                    V += st; ajuste[i] = al_co[i]
                    linea[i] = "Ajuste de precio de compra (al costo)" if abs(al_co[i]) > 1e-6 else "Ajuste de precio de compra (al stock)"
                else:
                    ajuste[i] = val[i]; al_co[i] = val[i]; linea[i] = "Ajuste de precio de compra (al costo)"
        else:                                         # venta o ajuste: q > 0 sale, q < 0 entra
            salida = qi if c in ("venta", "consumo") else -qi
            a = avg
            if not (a == a):                          # nunca hubo compra
                a = (erp[i] / qi) if (c == "venta" and abs(qi) > 1e-9) else 0.0
                sin_base[i] = True
            costo[i] = salida * a
            Q -= salida; V -= salida * a
            linea[i] = ("Costo de ventas" if salida > 0 else "Devoluciones de clientes") if c == "venta" else ("Consumo de la planta" if c == "consumo" else "Mermas y ajustes de stock")
            if Q > 1e-9:
                ult = V / Q
        if tr:
            nom = "Desarme de pack" if str(tipo_[i]).startswith("DES") else "Cambio de código"
            linea[i] = f"{nom} (entra)" if qi > 0 and linea[i] == "Compra" else (f"{nom} (sale)" if qi < 0 else linea[i])
        if abs(Q) <= 1e-6 and abs(V) > 1e-6:          # residuo de redondeo al vaciar
            ajuste[i] += V; V = 0.0
        q_desp[i] = Q; v_desp[i] = V; prom[i] = (V / Q) if abs(Q) > 1e-9 else ult
    L = E.copy()
    L["costo"] = costo; L["ajuste"] = ajuste; L["stock"] = q_desp; L["valor_stock"] = v_desp; L["promedio"] = prom
    L["linea"] = linea; L["sin_base"] = sin_base; L["regulariza_q"] = reg_q; L["regulariza_v"] = reg_v
    L["al_stock"] = al_st; L["al_costo"] = al_co
    L["ej"] = L.fecha.dt.year + (L.fecha.dt.month >= 7)
    return L


def libro() -> pd.DataFrame:
    """Kardex completo. Los traspasos (cambios de código y desarmes de packs) se valúan iterando: lo que entra toma el costo con
    que salió el origen en el mismo traspaso, repartido por el peso de cada renglón (cantidad, o cantidad × precio de compra en
    un desarme)."""
    E = eventos()
    m = (E.clase == "traspaso") & (E.cant > 0)
    L = None
    for _ in range(4):
        L = _libro(E)
        s = L[(L.clase == "traspaso") & (L.cant < 0)]
        sale = s.groupby("grupo").costo.sum()                          # valor que sale (al promedio del origen)
        pe = E.loc[m].groupby("grupo").peso.sum()
        nv = (E.loc[m, "grupo"].map(sale) * E.loc[m, "peso"] / E.loc[m, "grupo"].map(pe)).fillna(0.0)
        if np.allclose(nv.values, E.loc[m, "valor"].astype(float).values, atol=1.0):
            break
        E.loc[m, "valor"] = nv.values
    return L


def _libro(E: pd.DataFrame) -> pd.DataFrame:
    """Dos pasadas: 1) materias primas y artículos sin producción (el consumo de cada orden queda valuado);
    2) productos de la planta, que entran con el costo de lo que consumieron. Si una orden produce dentro de un grupo de
    materia prima (p. ej. fosfato + aditivo), se valúa con una segunda iteración de la primera pasada."""
    crudo = set(E.loc[E.clase == "consumo", "clave"])
    prod = set(E.loc[E.clase == "produccion", "clave"]) - crudo
    E1 = E[~E.clave.isin(prod)].reset_index(drop=True)
    m1 = E1.clase == "produccion"
    for _ in range(2):
        L1 = correr(E1)
        cons = L1[L1.clase == "consumo"].groupby("idtr").costo.sum()
        E1.loc[m1, "valor"] = E1.loc[m1, "idtr"].map(cons).fillna(0.0).values
    L1 = correr(E1)
    cons = L1[L1.clase == "consumo"].groupby("idtr").costo.sum()
    E2 = E[E.clave.isin(prod)].copy()
    m = E2.clase == "produccion"
    E2.loc[m, "valor"] = E2.loc[m, "idtr"].map(cons).fillna(0.0).values
    L2 = correr(E2.reset_index(drop=True))
    L = pd.concat([L1, L2], ignore_index=True)
    L.loc[L.clase == "consumo", "linea"] = "Consumo de la planta"
    L.loc[L.clase == "produccion", "linea"] = "Producción de la planta"
    return L
