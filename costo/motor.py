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
"""
from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd

import nucleo as N

RAW = N.TRABAJO / "costo" / "raw"
INICIO = "2012-07-01"                     # primer cierre mensual del sistema con stock valuado: junio de 2012
ORDEN = {"inicial": -1, "compra": 0, "produccion": 1, "consumo": 1, "ajuste": 2, "venta": 3, "fisico": 9}


def claves() -> pd.Series:
    """Clave de kardex de cada artículo. Los graneles de una misma materia prima (urea, fosfatos…) de distintos proveedores
    comparten silo y entran a la planta como una sola materia prima: un único kardex «MP n». La alfalfa se compra pura y se
    vende peleteada con otro código: un kardex por variedad. El resto, un kardex por artículo."""
    a = pd.read_pickle(RAW / "articulos.pkl")
    # mismo producto en distintos envases (DUAL GOLD x 20 y x 6,5 Lts): las cantidades vienen en la unidad base (litros, kilos),
    # así que el kardex se lleva por producto y unidad de medida
    med = a.medida.fillna("").str.upper().str.replace(".", "", regex=False).str.strip()
    k = ("P" + a.idprod.fillna(0).astype(int).astype(str) + " " + med).where(a.idprod.fillna(0) > 0, a.art.astype(str))
    mp = a.mp.fillna(0).astype(int)
    pool = (mp > 0) & (a.modo.fillna("") != "PP") & (a.es_prod.fillna(0) == 0) & ~mp.isin([5, 6, 7, 18])   # sin envases
    k = k.where(~pool, "MP " + mp.astype(str))
    d = a.articulo.fillna("").str.upper(); gr = d.str.contains("GRANEL") & (a.modo.fillna("") != "PP") & ~d.str.contains(" PP")
    for n, pre in ((1, "FOSFATO MONOAMONICO"), (2, "UREA GRANULADA"), (3, "SUPER FOSFATO SIMPLE")):   # importados sin código de MP
        k = k.where(~(gr & d.str.startswith(pre) & (mp == 0)), f"MP {n}")
    var = a.articulo.fillna("").str.extract(r"ALF\.\s*(?:PURA\s+)?(WL\s*\d+|PIONEER\s*\d+|[A-ZÑ]+)", expand=False)
    alf = a.subtipo.fillna("").str.contains("ALFALFA") & var.notna()
    k = k.where(~alf, "ALF " + var.fillna("").str.replace(r"\s+", " ", regex=True))
    return pd.Series(k.values, index=a.art.values)


def eventos() -> pd.DataFrame:
    K = claves()
    C = pd.read_pickle(RAW / "compras.pkl")
    C = C[C.tipo != "OC"].copy()                                  # órdenes de compra: no son facturas
    neg = C.tipo.isin(["NC", "LC"])                               # vienen con cantidad negativa e importe positivo
    C.loc[neg, "usd"] = -C.loc[neg, "usd"].abs(); C.loc[neg, "cant"] = -C.loc[neg, "cant"].abs()
    C["cond"] = np.where(C.cyo.fillna(0).astype(int) == 1, "T", "P")
    C["clase"] = "compra"
    C["valor"] = C.usd.astype(float)
    V = pd.read_pickle(RAW / "ventas.pkl")
    V["cond"] = V["cond"].where(V["cond"].isin(["P", "T"]), "P")
    V["clase"] = "venta"
    V["valor"] = V.usd.astype(float)
    A = pd.read_pickle(RAW / "ajustes.pkl")
    A = A[A.cond == "P"].copy()
    A["clase"] = "ajuste"
    A["valor"] = 0.0
    cols = ["clase", "fecha", "art", "cond", "cant", "valor", "idtr", "ren", "tipo", "suc"]
    ev = [C.assign(contraparte=C.proveedor)[cols + ["contraparte", "idprov", "letra", "pv", "nro"]],
          V.assign(contraparte=None)[cols + ["costo_erp", "idcli", "letra", "nro"]],
          A[cols]]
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
    E = pd.concat(ev, ignore_index=True)
    E["clave"] = E["clave"].where(E["clave"].notna(), E.art.map(K)) if "clave" in E else E.art.map(K)
    E["clave"] = E["clave"].fillna(E.art.astype(str))
    E["fecha"] = pd.to_datetime(E.fecha)
    E = E[E.fecha >= INICIO].copy()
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
    ejv = (E.fecha.dt.year + (E.fecha.dt.month >= 7)).values
    reg_q = np.zeros(n); reg_v = np.zeros(n)
    erp = E.costo_erp.fillna(0).astype(float).values if "costo_erp" in E else np.zeros(n)
    Q = V = 0.0; ult = np.nan; clave = None; ej_act = None; neg_prev = False
    for i in range(n):
        k = (art[i], cond[i])
        if k != clave:
            clave = k; Q = V = 0.0; ult = np.nan; ej_act = ejv[i]; neg_prev = False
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
            elif qi < -1e-9:
                a = avg if avg == avg else val[i] / qi
                ajuste[i] = val[i] - qi * a          # lo que no explica el promedio
                V += qi * a; Q += qi; linea[i] = "Diferencia en devoluciones a proveedor"
            else:
                if Q > 1e-9:
                    V += val[i]; linea[i] = "Ajuste de precio de compra (al stock)"
                else:
                    ajuste[i] = val[i]; linea[i] = "Ajuste de precio de compra (al costo)"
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
        if abs(Q) <= 1e-6 and abs(V) > 1e-6:          # residuo de redondeo al vaciar
            ajuste[i] += V; V = 0.0
        q_desp[i] = Q; v_desp[i] = V; prom[i] = (V / Q) if abs(Q) > 1e-9 else ult
    L = E.copy()
    L["costo"] = costo; L["ajuste"] = ajuste; L["stock"] = q_desp; L["valor_stock"] = v_desp; L["promedio"] = prom
    L["linea"] = linea; L["sin_base"] = sin_base; L["regulariza_q"] = reg_q; L["regulariza_v"] = reg_v
    L["ej"] = L.fecha.dt.year + (L.fecha.dt.month >= 7)
    return L


def libro() -> pd.DataFrame:
    """Dos pasadas: 1) materias primas y artículos sin producción (el consumo de cada orden queda valuado);
    2) productos de la planta, que entran con el costo de lo que consumieron. Si una orden produce dentro de un grupo de
    materia prima (p. ej. fosfato + aditivo), se valúa con una segunda iteración de la primera pasada."""
    E = eventos()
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
