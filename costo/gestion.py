"""Gestión del costo por kardex (v4, noviembre 2026): lo que la propuesta de automatización del costo agrega al kardex.

1. Notas de crédito y débito de proveedores sin artículo: se clasifican y se imputan al artículo (eventos_nc, que usa motor.py).
     precio   código de artículo en la descripción, factura referida o reparto por las compras al proveedor
     plan     plan o rebate del proveedor: se reparte entre las compras del plan (tabla de planes) o de los últimos 365 días
     canje    bonificación por canje de granos: igual que precio, marcada aparte
     anula    anulación o reemplazo de una factura con artículo: devuelve las unidades de esa factura
     no_inv   impuestos, percepciones, intereses, diferencias de cambio, redondeos: fuera del kardex
     sin      sin clasificar: no entra al kardex hasta que alguien la clasifique (pantalla «Notas de crédito y planes»)
2. Planes de proveedores: la bonificación se puede estimar al comprar (entra al costo el día de la compra) y la nota real ajusta
   sólo la diferencia; al vencer el plan, lo estimado y no cobrado se revierte.
3. Margen por entidad: sucursal, cliente, vendedor, zona, compañía, rubro, producto, condición, campaña y mes, con las notas de
   crédito tardías devueltas a las ventas que las originaron (las de la ventana de compras a la que se refiere el ajuste).
4. Stock valuado y rotación al día, y 5. cierre mensual del costo: controles, pendientes, integraciones y congelamiento del mes.
"""
from __future__ import annotations

import datetime as dt
import re

import numpy as np
import pandas as pd

import nucleo as N

D = N.TRABAJO / "costo"
RAW = D / "raw"
GRUPOS = {"precio": "Diferencia de precio de un artículo", "plan": "Plan o rebate del proveedor", "canje": "Canje de granos (resultado de granos, fuera del kardex)",
          "anula": "Anulación o reemplazo de una compra (devuelve unidades)", "no_inv": "No inventariable (impuestos, intereses, cambio)", "sin": "Sin clasificar"}
RX_NOINV = re.compile(r"IIBB|INGRESOS BRUTOS|PERCEP|RETENC|INTERES|\bDFC\b|DIF\.? ?(DE )?CAMBIO|DIFERENCIA DE CAMBIO|DIF\.? ?IVA|REDONDEO|SELLOS|IMPUESTO|GASTOS? BANC|COMISION BANC")
RX_PLAN = re.compile(r"REBATE|\bPLAN\b|PROGRAMA|\bCLUB\b|SELL ?OUT|INCENTIVO|RECONOCIMIENTO|ENLIST|AGROCHALLENGE|OBJETIVO|CUMPLIMIENTO|VOLUMEN|\bOTT\b|MULTIPLICADOR|BONIFICACI.N COMERCIAL|BONIF\.? COMERCIAL")
RX_CANJE = re.compile(r"GRANO|CANJE|CEREAL")
RX_ANULA = re.compile(r"ANULA|MAL CARGAD|SE REEMPLAZA|SE REEMP|SE RP CON")
RX_PRECIO = re.compile(r"APLICA|S/ ?COSTO|\bLTS?\b|\bKGS?\b|BONIF|DESCUENTO|DIF(ERENCIA)?\.? (DE )?PRECIO|\bX \d|FLETE|AJUSTE|PRECIO|\bDESC\b")
RX_ART = re.compile(r"\bART(?:ICULO)?\.?\s*(?:N[°ºO]\.?\s*)?(\d{1,5})\b")
RX_FC = re.compile(r"\b(?:FC|FAC|FACT|FACTURA)\.?\s*(?:N[°ºO]\.?\s*)?(?:[ABCM]\s*-?\s*)?(?:0*\d{1,5}-)?0*(\d{2,8})\b")
RX_CANT = re.compile(r"(\d{1,3}(?:\.\d{3})+|\d+(?:,\d+)?)\s*(?:LTS|LT|LITROS|KGS|KG|KILOS|BLS|BOLSAS|UNID)\b")
UMBRAL_DEV = 0.5         # una nota cuyo precio por unidad es ≥ 50 % del de compra devuelve unidades (anula la compra), no es un descuento
VENT_PROV = 365          # días de compras al proveedor sobre los que se reparte una nota sin factura referida
_GENERICAS = {"NOTA", "CREDITO", "DEBITO", "SEGUN", "FACTURA", "PROVEEDOR", "LTS", "KGS", "LITROS", "KILOS", "POR", "LAS", "LOS", "DEL", "CON", "SIN",
              "PARA", "AJUSTE", "SELECT", "FROM", "WHERE", "APLICA", "PRECIO", "BONIF", "BONIFICACION", "DESCUENTO", "ANULA", "SOBRE", "DIFERENCIA",
              "COSTO", "MERCADERIA", "DEVOLUCION", "LIQUIDACION", "SEMESTRE", "CAMPAÑA"}
TIPOS_COMPRA = ("FC", "FCE", "LI")


# ---------------------------------------------------------------- almacén (planes, clasificación manual, meses cerrados)
def _db():
    c = N.sqlite("costo")
    c.execute("""CREATE TABLE IF NOT EXISTS planes(id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT, idprov INTEGER, proveedor TEXT, desde TEXT, hasta TEXT,
        filtro TEXT, usd_unidad REAL, pct REAL, aplicar INTEGER, gracia INTEGER, notas TEXT, usuario TEXT, actualizado TEXT)""")
    c.execute("CREATE TABLE IF NOT EXISTS nc_clasif(idtr INTEGER, ren INTEGER, grupo TEXT, art INTEGER, usuario TEXT, fecha TEXT, PRIMARY KEY(idtr, ren))")
    c.execute("""CREATE TABLE IF NOT EXISTS cierres(mes TEXT PRIMARY KEY, ventas REAL, costo REAL, costo_ventas REAL, ajustes REAL, margen REAL, stock REAL,
        usuario TEXT, fecha TEXT, notas TEXT)""")
    return c


def planes() -> list[dict]:
    with _db() as c:
        c.row_factory = lambda cur, r: {d[0]: v for d, v in zip(cur.description, r)}
        return c.execute("SELECT * FROM planes ORDER BY desde DESC, id DESC").fetchall()


def _overrides() -> dict:
    with _db() as c:
        return {(int(a), int(b)): (g, (int(x) if x is not None else None)) for a, b, g, x in c.execute("SELECT idtr, ren, grupo, art FROM nc_clasif")}


def _arts() -> pd.DataFrame:
    return pd.read_pickle(RAW / "articulos.pkl")


def _compras_base(C=None) -> pd.DataFrame:
    """Facturas y liquidaciones de compra con artículo (las que reciben las notas sin artículo)."""
    if C is None:
        C = pd.read_pickle(RAW / "compras.pkl")
    P = C[C.tipo.isin(TIPOS_COMPRA) & (C.cant.astype(float) > 0) & (C.usd.astype(float) > 0)].copy()
    P["fecha"] = pd.to_datetime(P.fecha); P["cant"] = P.cant.astype(float); P["usd"] = P.usd.astype(float)
    P["nro"] = pd.to_numeric(P.nro, errors="coerce")
    return P


def _usd_nc(X: pd.DataFrame) -> np.ndarray:
    usd = pd.to_numeric(X.usd, errors="coerce").abs().fillna(0)
    ars = pd.to_numeric(X.ars, errors="coerce").abs().fillna(0); tc = pd.to_numeric(X.tc, errors="coerce")
    usd = usd.where(usd > 0, ars / tc.where(tc > 0)).fillna(0)
    return np.where(X.tipo == "ND", 1.0, -1.0) * usd.values          # NC baja el costo, ND lo sube


def _nulo(x) -> bool:
    return x is None or (isinstance(x, float) and x != x)


def _cantidad(texto: str):
    """Unidades que menciona la nota («99060 LTS», «129.560 LTS»), salvo el envase («X 20 LTS»)."""
    for m in RX_CANT.finditer(str(texto or "")):
        if re.search(r"X\s*$", texto[max(0, m.start() - 3):m.start()]):
            continue
        s = m.group(1)
        v = float(s.replace(".", "")) if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s) else float(s.replace(",", "."))
        if v > 0:
            return v
    return None


def _plan_de(r, PL: list) -> int | None:
    cand = []
    for p in PL:
        if p.get("idprov"):
            if int(p["idprov"]) != int(r.idprov or 0):
                continue
        elif p.get("proveedor"):
            if p["proveedor"].upper() not in str(r.proveedor or "").upper():
                continue
        else:
            continue
        d0 = pd.Timestamp(p["desde"]); d1 = pd.Timestamp(p["hasta"]) + pd.Timedelta(days=int(p.get("gracia") or 120))
        if not (d0 <= r.fecha <= d1):
            continue
        hit = any(w in r.texto for w in re.split(r"\W+", (p.get("nombre") or "").upper()) if len(w) >= 4)
        cand.append((hit, p["desde"], p["id"]))
    return max(cand)[2] if cand else None


def clasificar(C=None) -> pd.DataFrame:
    """Notas de crédito y débito de proveedores sin artículo, con su grupo, el artículo o la factura a la que se imputan y el plan."""
    p = RAW / "nc_sin_art.pkl"
    if not p.exists():
        return pd.DataFrame()
    X = pd.read_pickle(p).copy()
    if not len(X):
        return X
    X["fecha"] = pd.to_datetime(X.fecha)
    X["texto"] = (X.descr.fillna("").astype(str) + " " + X.descr_cab.fillna("").astype(str)).str.upper()
    X["importe"] = _usd_nc(X)
    arts = set(_arts().art.astype(int))
    P = _compras_base(C)
    ov = _overrides(); PL = planes()
    g, art, fcr, man, plan = [], [], [], [], []
    for r in X.itertuples():
        t = r.texto; a = None; m = RX_FC.search(t); f = int(m.group(1)) if m else None
        o = ov.get((int(r.idtr), int(r.ren)))
        if o:
            gr, a = o
        elif RX_ANULA.search(t):
            gr = "anula"
        elif RX_NOINV.search(t):
            gr = "no_inv"
        else:
            ma = RX_ART.search(t)
            if ma and int(ma.group(1)) in arts:
                gr = "precio"; a = int(ma.group(1))
            elif RX_PLAN.search(t):
                gr = "plan"
            elif RX_CANJE.search(t):
                gr = "canje"
            elif f is not None or RX_PRECIO.search(t):
                gr = "precio"
            else:
                gr = "sin"
        g.append(gr); art.append(a); fcr.append(f); man.append(bool(o)); plan.append(_plan_de(r, PL) if gr == "plan" else None)
    X["grupo"] = g; X["art_rec"] = art; X["fc_ref"] = fcr; X["manual"] = man; X["plan_id"] = plan
    # sin clasificar pero la descripción es el nombre de un producto comprado a ese proveedor («PANZER GOLD», «FIERCE»):
    # diferencia de precio de ese producto, repartida entre sus compras del último año
    A = _arts().set_index("art")
    nom = (A.articulo.fillna("") + " " + A.producto.fillna("")).str.upper()
    compro = P.groupby("idprov").art.unique().to_dict()
    match = [None] * len(X)
    for i, r in enumerate(X.itertuples()):
        if r.grupo in ("no_inv", "anula", "plan", "canje") or r.manual or not _nulo(r.art_rec):
            continue
        tok = [w for w in re.findall(r"[A-ZÑ]{4,}", str(r.descr or "").upper()) if w not in _GENERICAS]
        if not tok:
            continue
        cand = [a for a in compro.get(r.idprov, []) if a in nom.index and all(w in nom[a] for w in tok[:3])]
        if cand:
            match[i] = tuple(int(a) for a in cand)
    X["match_arts"] = match
    X.loc[X.match_arts.notna() & (X.grupo == "sin"), "grupo"] = "precio"
    # la cuenta contable de la nota confirma su naturaleza: contra el pasivo (21…) anula o reemplaza una compra (cuenta y orden);
    # contra granos (4102 / 5102) es del negocio de granos (canje), no del costo de los insumos
    cta = X.cuenta.map(lambda v: "" if _nulo(v) else str(int(v)))
    auto = ~X.manual.astype(bool)
    X.loc[auto & cta.str.startswith("21") & X.grupo.isin(["precio", "sin", "plan"]), "grupo"] = "anula"
    X.loc[auto & (cta.str[:4].isin(["4102", "5102"])) & X.grupo.isin(["precio", "sin", "plan", "canje"]), "grupo"] = "canje"
    Pk = P.groupby(["idprov", "nro"]).idtr.max().to_dict()
    X["fc_idtr"] = [None if _nulo(r.fc_ref) else Pk.get((r.idprov, float(r.fc_ref))) for r in X.itertuples()]
    return X


def _base_plan(p: dict, P: pd.DataFrame) -> pd.DataFrame:
    """Compras alcanzadas por un plan (proveedor, período y, si hay, palabras del artículo o producto) con la bonificación estimada."""
    m = (P.fecha >= pd.Timestamp(p["desde"])) & (P.fecha <= pd.Timestamp(p["hasta"]))
    if p.get("idprov"):
        m &= P.idprov == int(p["idprov"])
    elif p.get("proveedor"):
        m &= P.proveedor.fillna("").str.upper().str.contains(re.escape(p["proveedor"].upper()))
    B = P[m].copy()
    fil = [w.strip().upper() for w in (p.get("filtro") or "").split(",") if w.strip()]
    if fil and len(B):
        A = _arts().set_index("art")
        txt = (B.art.map(A.articulo).fillna("") + " " + B.art.map(A.producto).fillna("")).str.upper()
        B = B[txt.apply(lambda s: any(w in s for w in fil))]
    B["est"] = B.cant * float(p.get("usd_unidad") or 0) + B.usd * float(p.get("pct") or 0) / 100
    return B


def _fila(fecha, art, valor, idtr, ren, tipo, suc, contraparte, idprov, origen, ventana, cant=0.0, cond="P") -> dict:
    return {"clase": "compra", "fecha": fecha, "art": int(art), "cond": cond, "cant": float(cant), "valor": float(valor), "idtr": idtr, "ren": ren,
            "tipo": tipo, "suc": suc, "contraparte": contraparte, "idprov": idprov, "origen_nc": origen, "ventana": ventana}


def _eventos_planes(X: pd.DataFrame, P: pd.DataFrame, PL: dict) -> list:
    filas = []
    hoy = pd.Timestamp.today().normalize()
    for pid, p in PL.items():
        B = _base_plan(p, P)
        R = X[(X.grupo == "plan") & (X.plan_id == pid)].sort_values("fecha") if len(X) else X
        d0 = pd.Timestamp(p["desde"]); cierre = pd.Timestamp(p["hasta"]) + pd.Timedelta(days=int(p.get("gracia") or 120))
        base = B
        if not len(base) and len(R):            # plan sin compras alcanzadas: se reparte por las compras al proveedor
            m = (P.fecha >= d0 - pd.Timedelta(days=VENT_PROV)) & (P.fecha <= cierre)
            base = P[m & (P.idprov == R.idprov.iloc[0])].assign(est=0.0)
        if not len(base):
            continue
        peso = "est" if base.est.sum() > 0 else "usd"
        w = base.groupby("art")[peso].sum(); w = w[w > 0]

        def rep(fecha, valor, nombre, idtr=0, ren=0, suc=0):
            if abs(valor) < 0.01 or not len(w):
                return
            for a, x in w.items():
                filas.append(_fila(fecha, a, valor * x / w.sum(), idtr, ren, "PLN", suc, f"Plan «{p['nombre']}» · {nombre}", p.get("idprov"), "plan",
                                   max(1, (fecha - d0).days + 1)))
        if int(p.get("aplicar") or 0) == 1 and B.est.sum() > 0:
            for x in B.itertuples():               # la bonificación estimada entra el día de cada compra
                if x.est > 0:
                    filas.append(_fila(x.fecha, x.art, -x.est, x.idtr, x.ren, "PLN", x.suc, f"Plan «{p['nombre']}» · bonificación estimada", x.idprov, "plan_est", 0))
            saldo = float(B.est.sum())
            for r in R.itertuples():                # lo recibido primero cancela lo estimado; sólo el exceso ajusta el costo
                c = -float(r.importe); usado = min(max(c, 0.0), saldo); saldo -= usado
                rep(r.fecha, -(c - usado), "recibido por encima de lo estimado", r.idtr, r.ren, r.suc)
            if cierre <= hoy and saldo > 0.01:      # al vencer el plan, lo estimado y no cobrado se revierte
                rep(cierre, saldo, "estimado y no cobrado al vencer el plan")
        else:
            for r in R.itertuples():
                rep(r.fecha, float(r.importe), "nota del proveedor", r.idtr, r.ren, r.suc)
    return filas


def eventos_nc(C: pd.DataFrame, K: pd.Series) -> pd.DataFrame:
    """Eventos del kardex (ajustes de precio sin unidades, o devoluciones si anulan una factura) que salen de las notas sin artículo."""
    X = clasificar(C)
    if not len(X):
        return pd.DataFrame()
    P = _compras_base(C)
    arts = set(_arts().art.astype(int))
    PL = {p["id"]: p for p in planes()}
    filas = []
    for r in X.itertuples():
        if r.grupo in ("no_inv", "sin", "canje") or abs(r.importe) < 0.01:
            continue
        if r.grupo == "plan" and not _nulo(r.plan_id) and r.plan_id in PL:
            continue                                 # se tratan con su plan
        cp = f"{r.proveedor} · {GRUPOS[r.grupo]}"
        cond = "T" if (not _nulo(r.cyo) and int(r.cyo) == 1) else "P"
        fac = P[P.idtr == r.fc_idtr] if not _nulo(r.fc_idtr) else P.iloc[0:0]
        fac = fac[fac.fecha <= r.fecha]
        mt = getattr(r, "match_arts", None)
        ventana_ = (P.fecha <= r.fecha) & (P.fecha > r.fecha - pd.Timedelta(days=VENT_PROV))
        if r.grupo == "anula":
            if len(fac):
                f = min(1.0, abs(r.importe) / fac.usd.sum())
                for x in fac.itertuples():
                    filas.append(_fila(r.fecha, x.art, -x.usd * f * np.sign(-r.importe), r.idtr, r.ren, r.tipo, r.suc, cp + ": devuelve las unidades de la factura", r.idprov, "anula", None,
                                       -x.cant * f * np.sign(-r.importe), cond))
                continue
            # sin factura encontrada: si la nota dice cuántas unidades y el precio por unidad es el de compra, las devuelve
            qn = _cantidad(r.texto)
            bq = P[(P.idprov == r.idprov) & (P.art.isin(mt) if isinstance(mt, tuple) and mt else True) & ventana_]
            if qn and len(bq) and bq.cant.sum() > 0:
                pref = bq.usd.sum() / bq.cant.sum()
                if UMBRAL_DEV <= abs(r.importe) / qn / pref <= 1.5:
                    wq = bq.groupby("art").cant.sum(); wq = wq[wq > 0]
                    for a, x in wq.items():
                        s_ = x / wq.sum()
                        filas.append(_fila(r.fecha, a, r.importe * s_, r.idtr, r.ren, r.tipo, r.suc, cp + ": devuelve las unidades indicadas en la nota", r.idprov, "anula", None,
                                           -qn * s_ * np.sign(-r.importe), cond))
            continue                                 # sin unidades determinables no entra (queda informada para clasificar)
        if len(fac):
            base, vent, nota = fac, max(1, (r.fecha - fac.fecha.min()).days + 1), ": factura referida"
        elif not _nulo(r.art_rec):
            base, vent, nota = P[(P.art == r.art_rec) & ventana_], (None if r.grupo == "precio" else VENT_PROV), ": artículo indicado en la nota"
        elif isinstance(mt, tuple) and mt:
            base, vent, nota = P[(P.idprov == r.idprov) & P.art.isin(mt) & ventana_], VENT_PROV, ": producto nombrado en la nota"
        else:
            base, vent, nota = P[(P.idprov == r.idprov) & ventana_], VENT_PROV, ": repartida por las compras al proveedor del último año"
        # ¿es una devolución de unidades a precio de compra (la factura se anuló o se reemplazó por una liquidación de cuenta y orden)?
        if r.grupo == "precio" and len(base) and base.cant.sum() > 0:
            pref = base.usd.sum() / base.cant.sum(); qn = _cantidad(r.texto); dev = None
            if qn and UMBRAL_DEV <= abs(r.importe) / qn / pref <= 1.5:
                dev = qn
            elif not qn and len(fac) and abs(r.importe) >= UMBRAL_DEV * fac.usd.sum():
                dev = abs(r.importe) / pref
            if dev:
                wq = base.groupby("art").cant.sum(); wq = wq[wq > 0]
                for a, x in wq.items():
                    s_ = x / wq.sum()
                    filas.append(_fila(r.fecha, a, r.importe * s_, r.idtr, r.ren, r.tipo, r.suc, cp + ": devuelve unidades a precio de compra (anulación o reemplazo por liquidación)",
                                       r.idprov, "anula", None, -dev * s_ * np.sign(-r.importe), cond))
                continue
        if not len(base) and not _nulo(r.art_rec):
            filas.append(_fila(r.fecha, r.art_rec, r.importe, r.idtr, r.ren, r.tipo, r.suc, cp + nota, r.idprov, r.grupo, vent, cond=cond))
            continue
        w = base.groupby("art").usd.sum(); w = w[w > 0]
        for a, x in w.items():
            filas.append(_fila(r.fecha, a, r.importe * x / w.sum(), r.idtr, r.ren, r.tipo, r.suc, cp + nota, r.idprov, r.grupo, vent, cond=cond))
    filas += _eventos_planes(X, P, PL)
    E = pd.DataFrame(filas)
    if len(E):
        E = E[E.art.isin(arts)]
        E["fecha"] = pd.to_datetime(E.fecha)
    return E


# ---------------------------------------------------------------- notas de crédito y planes (pantalla)
def planes_estado() -> list[dict]:
    P = _compras_base(); X = clasificar(); hoy = pd.Timestamp.today()
    out = []
    for p in planes():
        B = _base_plan(p, P)
        R = X[(X.grupo == "plan") & (X.plan_id == p["id"])] if len(X) else X
        est = float(B.est.sum()); rec = -float(R.importe.sum()) if len(R) else 0.0
        cierre = pd.Timestamp(p["hasta"]) + pd.Timedelta(days=int(p.get("gracia") or 120))
        out.append({**p, "compras_usd": float(B.usd.sum()), "unidades": float(B.cant.sum()), "renglones": int(len(B)), "estimado": est, "recibido": rec,
                    "diferencia": rec - est, "a_cobrar": max(est - rec, 0.0) if cierre > hoy else 0.0, "vencido": bool(cierre <= hoy),
                    "cierre": str(cierre.date()), "desvio": (rec - est) / est if est else None, "notas_recibidas": int(len(R))})
    return out


def nc_listado(desde=None, hasta=None, grupo=None) -> dict:
    X = clasificar()
    if not len(X):
        return {"filas": [], "resumen": [], "reparto": [], "aviso": "Todavía no se leyeron las notas de proveedores sin artículo: tocá «Recalcular desde el ERP»."}
    h = pd.Timestamp(hasta) if hasta else X.fecha.max()
    d = pd.Timestamp(desde) if desde else h - pd.Timedelta(days=365)
    Y = X[(X.fecha >= d) & (X.fecha <= h)]
    res = [{"grupo": k, "n": v, "renglones": int((Y.grupo == k).sum()), "usd": float(Y.loc[Y.grupo == k, "importe"].sum())} for k, v in GRUPOS.items()]
    if grupo:
        Y = Y[Y.grupo == grupo]
    Y = Y.reindex(Y.importe.abs().sort_values(ascending=False).index).head(1500)
    A = _arts().set_index("art")
    s = lambda v: "" if _nulo(v) else str(v)
    ni = lambda v: 0 if _nulo(v) else int(v)
    filas = [{"idtr": int(r.idtr), "ren": int(r.ren), "fecha": str(r.fecha.date()), "comprobante": f"{r.tipo} {s(r.letra)} {ni(r.pv):04d}-{ni(r.nro):08d}",
              "proveedor": s(r.proveedor), "descr": s(r.descr) or s(r.descr_cab), "usd": float(r.importe), "grupo": r.grupo, "grupo_n": GRUPOS[r.grupo],
              "art": None if _nulo(r.art_rec) else int(r.art_rec), "articulo": "" if _nulo(r.art_rec) else s(A.articulo.get(int(r.art_rec), "")),
              "factura": None if _nulo(r.fc_idtr) else int(r.fc_idtr), "fc_ref": None if _nulo(r.fc_ref) else int(r.fc_ref),
              "plan_id": None if _nulo(r.plan_id) else int(r.plan_id), "manual": bool(r.manual)} for r in Y.itertuples()]
    reparto = []
    try:
        from . import _cargar
        L = _cargar()
        if "al_stock" in L:
            Z = L[(L.clase == "compra") & (L.cant == 0) & ((L.al_stock != 0) | (L.al_costo != 0))]
            o = Z.origen_nc.fillna("nota con artículo") if "origen_nc" in Z else pd.Series("nota con artículo", index=Z.index)
            for (e, g), q in Z.groupby([Z.ej, o]):
                reparto.append({"ej": int(e), "origen": GRUPOS.get(g, {"plan_est": "Plan: bonificación estimada"}.get(g, g)), "al_stock": float(q.al_stock.sum()), "al_costo": float(q.al_costo.sum()), "n": int(len(q))})
    except Exception:
        pass
    return N.limpio({"filas": filas, "resumen": res, "desde": str(d.date()), "hasta": str(h.date()), "grupos": GRUPOS, "reparto": reparto})


def clasificar_manual(idtr: int, ren: int, grupo: str, art, usuario: str) -> dict:
    if grupo not in GRUPOS and grupo != "auto":
        raise ValueError("Grupo inválido.")
    with _db() as c:
        if grupo == "auto":
            c.execute("DELETE FROM nc_clasif WHERE idtr=? AND ren=?", (int(idtr), int(ren)))
        else:
            a = int(art) if art not in (None, "", 0, "0") else None
            if grupo == "precio" and a is not None and a not in set(_arts().art.astype(int)):
                raise ValueError(f"El artículo {a} no existe.")
            c.execute("INSERT OR REPLACE INTO nc_clasif VALUES(?,?,?,?,?,?)", (int(idtr), int(ren), grupo, a, usuario, dt.datetime.now().isoformat(timespec="seconds")))
    N.historial(usuario, "costo", "clasificar nota de proveedor", f"{idtr}/{ren} → {grupo} {art or ''}", idtr)
    return {"ok": True}


def guardar_plan(p: dict, usuario: str) -> dict:
    for k in ("nombre", "desde", "hasta"):
        if not p.get(k):
            raise ValueError(f"Falta «{k}».")
    if not (p.get("idprov") or p.get("proveedor")):
        raise ValueError("Indicá el proveedor (código o parte del nombre).")
    pd.Timestamp(p["desde"]); pd.Timestamp(p["hasta"])
    v = (p.get("nombre"), int(p["idprov"]) if p.get("idprov") else None, p.get("proveedor") or None, p["desde"], p["hasta"], p.get("filtro") or "",
         float(p.get("usd_unidad") or 0), float(p.get("pct") or 0), 1 if p.get("aplicar") in (1, True, "1", "true") else 0, int(p.get("gracia") or 120),
         p.get("notas") or "", usuario, dt.datetime.now().isoformat(timespec="seconds"))
    with _db() as c:
        if p.get("id"):
            c.execute("UPDATE planes SET nombre=?, idprov=?, proveedor=?, desde=?, hasta=?, filtro=?, usd_unidad=?, pct=?, aplicar=?, gracia=?, notas=?, usuario=?, actualizado=? WHERE id=?", v + (int(p["id"]),))
        else:
            c.execute("INSERT INTO planes(nombre, idprov, proveedor, desde, hasta, filtro, usd_unidad, pct, aplicar, gracia, notas, usuario, actualizado) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", v)
    N.historial(usuario, "costo", "guardar plan de proveedor", str(p.get("nombre")))
    return {"ok": True}


def borrar_plan(pid: int, usuario: str) -> dict:
    with _db() as c:
        c.execute("DELETE FROM planes WHERE id=?", (int(pid),))
    N.historial(usuario, "costo", "borrar plan de proveedor", str(pid))
    return {"ok": True}


# ---------------------------------------------------------------- margen por entidad
DIMS = {"sucursal": "Sucursal", "cliente": "Cliente", "vendedor": "Vendedor", "zona": "Zona", "compania": "Compañía (marca)", "rubro": "Rubro",
        "tipo": "Familia", "producto": "Producto", "articulo": "Artículo", "condicion": "Propia / cuenta y orden", "condvta": "Condición de venta",
        "campana": "Campaña (ejercicio)", "mes": "Mes"}
_cache: dict = {}


def _nombres(k: str) -> dict:
    p = RAW / f"{k}.pkl"
    if not p.exists():
        return {}
    d = pd.read_pickle(p)
    return {int(i): str(n) for i, n in zip(d.id, d.n) if not _nulo(i)}


def _ajuste_a_ventas(L: pd.DataFrame) -> pd.Series:
    """Parte «al costo» de cada ajuste de precio sin unidades devuelta a las ventas de la misma clave de su ventana de compras
    (por unidades vendidas). Devuelve, por índice de venta, el ajuste que le toca; lo que no encuentra ventas queda en el índice -1."""
    k = ("AJV", len(L), float(L.al_costo.abs().sum()) if "al_costo" in L else 0.0)
    if k in _cache:
        return _cache[k]
    out = pd.Series(0.0, index=L.index)
    sin = 0.0
    if "al_costo" in L:
        A = L[(L.clase == "compra") & (L.cant == 0) & (L.al_costo.abs() > 0.005)]
        V = L[(L.clase == "venta") & (L.cant > 0)]
        dv = V.fecha.values.astype("datetime64[D]").astype(np.int64)
        pos = pd.Series(np.arange(len(V))).groupby(V.clave.values).indices
        vi, vq = V.index.values, V.cant.values.astype(float)
        grp = {c: (vi[p], dv[p], vq[p]) for c, p in pos.items()}
        acc = np.zeros(int(L.index.max()) + 1)
        da = A.fecha.values.astype("datetime64[D]").astype(np.int64)
        for j, (cl, val, w) in enumerate(zip(A.clave.values, A.al_costo.values, A.ventana.fillna(180).values if "ventana" in A else np.full(len(A), 180.0))):
            g = grp.get(cl)
            if g is None:
                sin += val; continue
            ix, d, q = g
            m = (d <= da[j]) & (d >= da[j] - max(float(w), 30.0))
            if not m.any() or q[m].sum() <= 0:
                sin += val; continue
            np.add.at(acc, ix[m], val * q[m] / q[m].sum())
        out = pd.Series(acc[L.index.values], index=L.index)
    out.loc[-1] = sin
    _cache.clear(); _cache[k] = out
    return out


def _ventas_con_entidades(L: pd.DataFrame) -> pd.DataFrame:
    k = ("VE", len(L), str(L.fecha.max()))
    if k in _cache:
        return _cache[k]
    V = L[L.clase == "venta"].copy()
    A = _arts().set_index("art")
    suc, ven, zon, cv = _nombres("sucursales"), _nombres("vendedores"), _nombres("zonas"), _nombres("condvta")
    num = lambda s: pd.to_numeric(s, errors="coerce")
    V["sucursal"] = num(V.suc).map(lambda i: suc.get(int(i), f"Sucursal {int(i)}") if i == i else "(sin sucursal)")
    V["vendedor"] = num(V.get("idvend")).map(lambda i: ven.get(int(i), f"Vendedor {int(i)}") if i == i else "(sin dato: recalcular desde el ERP)") if "idvend" in V else "(sin dato: recalcular desde el ERP)"
    V["zona"] = num(V.get("idzona")).map(lambda i: zon.get(int(i), f"Zona {int(i)}") if i == i else "(sin dato)") if "idzona" in V else "(sin dato: recalcular desde el ERP)"
    V["condvta"] = num(V.get("idcv")).map(lambda i: cv.get(int(i), f"Condición {int(i)}") if i == i else "(sin dato)") if "idcv" in V else "(sin dato: recalcular desde el ERP)"
    V["compania"] = V.art.map(A.compania).fillna("(sin compañía)") if "compania" in A else "(sin dato: recalcular desde el ERP)"
    V["condicion"] = np.where(V.cond_orig == "T", "Cuenta y orden", "Propia")
    V["campana"] = "Campaña " + (V.ej - 1).astype(str).str[2:] + "/" + V.ej.astype(str).str[2:]
    V["mes"] = V.fecha.dt.strftime("%Y-%m")
    V["cliente_id"] = num(V.idcli)
    aj = _ajuste_a_ventas(L)
    V["ajuste_nc"] = aj.reindex(V.index).fillna(0.0).values
    _cache[k] = V
    return V


def entidades(dim: str, desde=None, hasta=None, rubro=None, compania=None, sucursal=None) -> dict:
    from . import _cargar, _nombres_clientes
    if dim not in DIMS:
        raise ValueError("Entidad inválida.")
    L = _cargar()
    V = _ventas_con_entidades(L)
    h = pd.Timestamp(hasta) if hasta else L.fecha.max()
    d = pd.Timestamp(desde) if desde else (h - pd.DateOffset(months=12) + pd.Timedelta(days=1)).normalize()
    W = V[(V.fecha >= d) & (V.fecha <= h)]
    for c, v in (("rubro", rubro), ("compania", compania), ("sucursal", sucursal)):
        if v:
            W = W[W[c] == v]
    clave = "cliente_id" if dim == "cliente" else dim
    g = W.groupby(clave).agg(ventas=("valor", "sum"), costo=("costo", "sum"), ajuste_nc=("ajuste_nc", "sum"), costo_erp=("costo_erp", "sum"),
                             cant=("cant", "sum"), ops=("idtr", "nunique"))
    g["costo_total"] = g.costo + g.ajuste_nc
    g["margen"] = g.ventas - g.costo_total
    g = g[(g.ventas.abs() > 1) | (g.costo.abs() > 1)].sort_values("ventas", ascending=False)
    nombres = {}
    if dim == "cliente":
        try:
            nombres = _nombres_clientes(g.index[:400])
        except Exception:
            nombres = {}
    tv = float(W.valor.sum())
    items = []
    for kx, r in g.head(400).iterrows():
        n = nombres.get(int(kx), f"Cliente {int(kx)}") if dim == "cliente" and kx == kx else str(kx)
        items.append({"n": n, "id": None if dim != "cliente" or kx != kx else int(kx), "ventas": float(r.ventas), "costo": float(r.costo), "ajuste_nc": float(r.ajuste_nc),
                      "costo_total": float(r.costo_total), "margen": float(r.margen), "margen_pct": float(r.margen / r.ventas) if r.ventas else None,
                      "margen_sistema_pct": float(1 - r.costo_erp / r.ventas) if r.ventas else None, "part": float(r.ventas / tv) if tv else None,
                      "part_margen": None, "cant": float(r.cant), "ops": int(r.ops)})
    mt = float(g.margen.sum())
    for x in items:
        x["part_margen"] = x["margen"] / mt if mt else None
    resto = g.iloc[400:]
    X = L[(L.fecha >= d) & (L.fecha <= h)]
    otros = float(X[~X.clase.isin(["venta"]) & ~((X.clase == "compra") & (X.cant == 0))].ajuste.sum())
    sin_asig = float(_ajuste_a_ventas(L).get(-1, 0.0)) if not (rubro or compania or sucursal) else 0.0
    mes = W.groupby("mes").agg(v=("valor", "sum"), c=("costo", "sum"), a=("ajuste_nc", "sum"))
    return N.limpio({"dim": dim, "nombre": DIMS[dim], "dims": DIMS, "desde": str(d.date()), "hasta": str(h.date()), "items": items,
                     "resto": {"n": len(resto), "ventas": float(resto.ventas.sum()), "margen": float(resto.margen.sum())} if len(resto) else None,
                     "total": {"ventas": tv, "costo": float(W.costo.sum()), "ajuste_nc": float(W.ajuste_nc.sum()), "margen": tv - float(W.costo.sum()) - float(W.ajuste_nc.sum()),
                               "costo_erp": float(W.costo_erp.fillna(0).sum())},
                     "otros_ajustes": otros, "nc_sin_ventas": sin_asig,
                     "evolucion": [{"mes": m, "ventas": float(r.v), "margen_pct": float(1 - (r.c + r.a) / r.v) if r.v else None} for m, r in mes.iterrows()],
                     "filtros": {"rubro": sorted(V.rubro.dropna().unique().tolist()), "compania": sorted(V.compania.dropna().astype(str).unique().tolist())[:300],
                                 "sucursal": sorted(V.sucursal.dropna().astype(str).unique().tolist())}})


# ---------------------------------------------------------------- stock valuado y rotación
def stock() -> dict:
    from . import _cargar, _stock_al
    L = _cargar()
    k = ("ST", len(L), str(L.fecha.max()))
    if k in _cache:
        return _cache[k]
    hoy = L.fecha.max()
    st = _stock_al(L, hoy)
    cmv = L[(L.fecha > hoy - pd.Timedelta(days=365)) & L.clase.isin(["venta", "consumo"])].groupby("clave").costo.sum()
    st = st.join(cmv.rename("cmv12"))
    st["cmv12"] = st.cmv12.fillna(0.0)
    pos = st[st.valor_stock > 0].copy()
    pos["dias"] = np.where(pos.cmv12 > 0, pos.valor_stock / pos.cmv12 * 365, np.nan)
    pos["sin_salida"] = pos.ult_salida.isna() | (pos.ult_salida < hoy - pd.Timedelta(days=365))
    rub = []
    for n, g in pos.groupby("rubro"):
        c12 = float(st[st.rubro == n].cmv12.sum())
        rub.append({"n": n, "valor": float(g.valor_stock.sum()), "cmv12": c12, "dias": float(g.valor_stock.sum() / c12 * 365) if c12 > 0 else None,
                    "sin_salida": float(g[g.sin_salida].valor_stock.sum()), "claves": int(len(g))})
    rub.sort(key=lambda x: -x["valor"])
    serie = []
    for m in [x - pd.Timedelta(days=1) for x in pd.date_range(hoy - pd.DateOffset(months=24), hoy, freq="MS")]:
        x = L[L.fecha <= m].groupby("clave").tail(1)
        c = L[(L.fecha > m - pd.Timedelta(days=365)) & (L.fecha <= m) & L.clase.isin(["venta", "consumo"])].costo.sum()
        v = float(x.valor_stock.clip(lower=0).sum())
        serie.append({"mes": m.strftime("%Y-%m"), "valor": v, "dias": v / c * 365 if c > 0 else None})

    def lista(df, n=60):
        return [{"clave": c, "producto": r.producto, "rubro": r.rubro, "stock": float(r.stock), "valor": float(r.valor_stock), "promedio": float(r.promedio) if r.promedio == r.promedio else None,
                 "dias": None if r.dias != r.dias else float(r.dias), "ult_salida": None if pd.isna(r.ult_salida) else str(r.ult_salida.date()),
                 "ult_entrada": None if pd.isna(r.ult_entrada) else str(r.ult_entrada.date())} for c, r in df.head(n).iterrows()]
    sem = pos[(pos.rubro == "SEMILLAS") & ((pos.dias > 120) | pos.sin_salida) & (pos.valor_stock > 1000)].sort_values("valor_stock", ascending=False)
    lar = pos[(pos.dias > 365) & ~pos.sin_salida & (pos.valor_stock > 1000)].sort_values("valor_stock", ascending=False)
    sin = pos[pos.sin_salida & (pos.valor_stock > 1000)].sort_values("valor_stock", ascending=False)
    neg = st[st.stock < -1]
    tot_c = float(st.cmv12.sum()); tot_v = float(pos.valor_stock.sum())
    out = N.limpio({"hasta": str(hoy.date()), "valor": tot_v, "cmv12": tot_c, "dias": tot_v / tot_c * 365 if tot_c else None,
                    "sin_salida": float(sin.valor_stock.sum()), "cobertura_larga": float(lar.valor_stock.sum()), "semillas_riesgo": float(sem.valor_stock.sum()),
                    "negativos": {"n": int(len(neg)), "valor": float(neg.valor_stock.sum())}, "rubros": rub, "serie": serie,
                    "top": lista(pos.sort_values("valor_stock", ascending=False), 80), "lista_sin_salida": lista(sin), "lista_larga": lista(lar), "lista_semillas": lista(sem),
                    "nota": "El kardex se lleva por producto para toda la empresa: el stock por sucursal requiere llevar el promedio por depósito (decisión pendiente de la Dirección)."})
    _cache[k] = out
    return out


# ---------------------------------------------------------------- cierre mensual del costo
# coincidencia kardex / físico: hoy ronda el 55 % (el kardex mueve con la factura y el físico con el remito); la meta es subirla con
# las reglas de carga (factura vinculada al remito, sin remitir sin stock) y el recuento
TOL = {"coinciden": (0.80, 0.50), "sistema": (0.02, 0.05), "contable": (0.02, 0.05)}


def _sem(x, verde, amarillo, mayor_mejor=False):
    if x is None or x != x:
        return "gris"
    if mayor_mejor:
        return "verde" if x >= verde else ("amarillo" if x >= amarillo else "rojo")
    x = abs(x)
    return "verde" if x <= verde else ("amarillo" if x <= amarillo else "rojo")


def _integraciones() -> list[dict]:
    """Estado de los datos de planta en el ERP: tanques de combustible y planta de granos (lo que la telemetría tiene que llenar)."""
    out = []
    try:
        from db import Sesion
        with Sesion() as s:
            t = s.filas("SELECT COUNT(*) n FROM tanques")[0]["n"]
            u = s.filas("SELECT SUM(IdTanque<>0) n, COUNT(*) tot FROM remitositems WHERE Fecha>=DATE_SUB(CURDATE(), INTERVAL 90 DAY)")[0]
            k = s.filas("""SELECT COUNT(*) tot, SUM(IdSilo<>0) silo, SUM(Kilos_Ent_Bal<>0) bal, SUM(Humedad<>0) hum, SUM(Carta_Porte<>'' AND Carta_Porte IS NOT NULL) cp
                FROM tickets WHERE Fecha>=DATE_SUB(CURDATE(), INTERVAL 365 DAY)""")[0]
        tot = float(k["tot"] or 0) or 1.0
        out.append({"n": "Combustibles: tanques cargados en el ERP", "valor": int(t or 0), "estado": "verde" if t else "rojo",
                    "que": "Cargar cada tanque (planta, producto, capacidad) y conectar las sondas de nivel y temperatura para conciliar litros a 15 °C todos los días."})
        out.append({"n": "Combustibles: movimientos con tanque (90 días)", "valor": int(u["n"] or 0), "estado": "verde" if (u["n"] or 0) else "rojo",
                    "que": "El controlador de playa tiene que informar cada despacho con su pico y tanque."})
        for c, n, q in (("silo", "Granos: tickets con silo o celda", "Asignar el silo en cada ticket para llevar stock de kilos por silo."),
                        ("bal", "Granos: tickets con pesada de balanza integrada", "Pasar el peso de entrada y salida directo de la balanza al ticket."),
                        ("hum", "Granos: tickets con humedad cargada", "Cargar humedad y zarandeo desde el calador para calcular mermas con las tablas oficiales."),
                        ("cp", "Granos: tickets con carta de porte", "Vincular la carta de porte electrónica de ARCA.")):
            p = float(k[c] or 0) / tot
            out.append({"n": n, "valor": p, "pct": True, "estado": _sem(p, 0.9, 0.5, True), "que": q})
    except Exception as e:
        out.append({"n": "Integraciones de planta", "valor": None, "estado": "gris", "que": f"No se pudo consultar el ERP: {e}"})
    return out


def _snap(mes: str):
    with _db() as c:
        r = c.execute("SELECT mes, ventas, costo, costo_ventas, ajustes, margen, stock, usuario, fecha, notas FROM cierres WHERE mes=?", (mes,)).fetchone()
    if not r:
        return None
    return dict(zip(["mes", "ventas", "costo", "costo_ventas", "ajustes", "margen", "stock", "usuario", "fecha", "notas"], r))


def _mes(L: pd.DataFrame, mes: str) -> dict:
    from . import LINEAS
    ini = pd.Timestamp(mes + "-01"); fin = ini + pd.offsets.MonthEnd(0)
    X = L[(L.fecha >= ini) & (L.fecha <= fin)]
    V = X[X.clase == "venta"]
    lin = {n: float(X[X.linea == n].costo_total.sum()) for n in LINEAS}
    lin["Residuos al vaciar el stock"] = float(X[~X.linea.isin(LINEAS)].ajuste.sum())
    costo = sum(lin.values()); ventas = float(V.valor.sum())
    st = L[L.fecha <= fin].groupby("clave").tail(1)
    previos = float(X[(X.clase == "compra") & (X.cant == 0)].al_costo.sum()) if "al_costo" in X else 0.0
    return {"ini": ini, "fin": fin, "X": X, "V": V, "lineas": lin, "costo": costo, "ventas": ventas, "costo_ventas": float(V.costo.sum()),
            "costo_erp": float(V.costo_erp.fillna(0).sum()), "stock": float(st.valor_stock.clip(lower=0).sum()), "st": st, "ajustes_previos": previos}


def cierre(mes: str | None = None) -> dict:
    from . import _cargar, _contable, CTA_COSTO, motor as K
    L = _cargar()
    hoy = L.fecha.max()
    meses = sorted(L[L.fecha >= hoy - pd.DateOffset(months=18)].fecha.dt.strftime("%Y-%m").unique().tolist(), reverse=True)
    if not mes:
        mes = (hoy.replace(day=1) - pd.Timedelta(days=1)).strftime("%Y-%m")      # último mes completo
    m = _mes(L, mes)
    X, V, st = m["X"], m["V"], m["st"]
    ctl = []
    # 1. kardex contra el físico del cierre mensual del sistema
    cm = RAW / "cierre_mes.pkl"; pend = None
    if cm.exists():
        S = pd.read_pickle(cm); S = S[(S.anio == m["fin"].year) & (S.mes == m["fin"].month)]
        if len(S):
            kk = K.claves()
            S = S.assign(clave=S.art.map(kk))
            # lo de cuenta y orden entra al kardex recién con la liquidación (cuando ya se vendió): se compara contra el físico propio
            fq = S.groupby("clave").fis_p.sum().astype(float)
            t = st.set_index("clave")[["stock", "promedio"]].join(fq.rename("fis"), how="outer").fillna({"stock": 0.0, "fis": 0.0})
            t = t[(t.stock.abs() > 0.5) | (t.fis.abs() > 0.5)]
            p_ = t.promedio.where(t.promedio > 0).fillna(0.0)
            ok = (t.stock - t.fis).abs() <= np.maximum(1.0, 0.02 * t.fis.abs())
            co = float(ok.mean()) if len(t) else None
            ctl.append({"n": "Kardex contra el físico del sistema", "valor": co, "pct": True, "estado": _sem(co, *TOL["coinciden"], True),
                        "detalle": f"claves que coinciden en cantidad (±2 %); diferencia valuada {float(((t.stock - t.fis) * p_).abs().sum()):,.0f} USD"})
            c = S.costo.astype(float).fillna(0)
            pend = [{"n": "Vendido pendiente de entrega (notas de venta)", "usd": float((S.nv_p.astype(float) * c).sum())},
                    {"n": "Comprado pendiente de ingreso (órdenes de compra)", "usd": float((S.oc_p.astype(float) * c).sum())},
                    {"n": "Devoluciones a proveedor pendientes", "usd": float((S.odp_p.astype(float) * c).sum())},
                    {"n": "Traslados entre depósitos pendientes de ingreso", "usd": float((S.orp_ing.astype(float) * c).sum())},
                    {"n": "Traslados pendientes de despacho", "usd": float((S.orp_desp.astype(float) * c).sum())}]
    if not any(x["n"].startswith("Kardex contra") for x in ctl):
        ctl.append({"n": "Kardex contra el físico del sistema", "valor": None, "estado": "gris", "detalle": "el sistema todavía no generó el cierre de ese mes (o falta recalcular desde el ERP)"})
    # 2. existencias negativas
    neg = st[st.stock < -1]
    ctl.append({"n": "Existencias negativas al cierre", "valor": int(len(neg)), "estado": "verde" if len(neg) == 0 else ("amarillo" if len(neg) < 30 else "rojo"),
                "detalle": f"valor {float(neg.valor_stock.sum()):,.0f} USD: ventas remitidas antes de la factura de compra o con otro código"})
    # 3. ventas debajo del costo
    bc = V[(V.cant > 0) & (V.valor < V.costo - 0.5)]
    ctl.append({"n": "Ventas debajo del costo", "valor": int(len(bc)), "estado": "verde" if len(bc) == 0 else ("amarillo" if len(bc) < 50 else "rojo"),
                "detalle": f"pérdida {float((bc.costo - bc.valor).sum()):,.0f} USD en {bc.idtr.nunique()} facturas"})
    # 4. costo que graba el sistema contra el kardex
    gs = (m["costo_erp"] - m["costo_ventas"]) / m["costo_ventas"] if m["costo_ventas"] else None
    ctl.append({"n": "Costo de lista del sistema contra el kardex", "valor": gs, "pct": True, "estado": _sem(gs, *TOL["sistema"]),
                "detalle": "si es grande, la lista de costos comercial está desactualizada y los precios se arman sobre un costo que no es el real"})
    # 5. costo contable del mes
    C = _contable()
    cc = float(C[(C.mes == mes) & C.cta6.isin(CTA_COSTO)].usd.sum()) if len(C) else 0.0
    gc = (m["costo"] - cc) / cc if cc else None
    ctl.append({"n": "Kardex contra el costo contable del mes", "valor": gc, "pct": True, "estado": _sem(gc, *TOL["contable"]) if cc else "gris",
                "detalle": f"contable {cc:,.0f} USD (el contable cierra por diferencia de inventario: la brecha mensual es normal hasta el recuento)"})
    # 6. notas de proveedores sin clasificar
    Xn = clasificar()
    if len(Xn):
        q = Xn[(Xn.fecha >= m["ini"]) & (Xn.fecha <= m["fin"])]
        sc = q[q.grupo == "sin"]
        ctl.append({"n": "Notas de proveedores sin clasificar", "valor": int(len(sc)), "estado": "verde" if len(sc) == 0 else "amarillo",
                    "detalle": f"{float(sc.importe.sum()):,.0f} USD que todavía no entran al kardex"})
        nc_mes = [{"n": GRUPOS[g], "usd": float(q[q.grupo == g].importe.sum()), "renglones": int((q.grupo == g).sum())} for g in GRUPOS]
    else:
        nc_mes = []
    # 7. ventas sin costo de compra en su código
    sb = V[V.sin_base] if "sin_base" in V else V.iloc[0:0]
    ctl.append({"n": "Ventas sin compra previa en su código", "valor": int(len(sb)), "estado": "verde" if len(sb) == 0 else "amarillo",
                "detalle": f"costo tomado del sistema: {float(sb.costo.sum()):,.0f} USD"})
    # 8. planes de proveedores
    try:
        pe = planes_estado()
        des = [p for p in pe if p["desvio"] is not None and abs(p["desvio"]) > 0.10 and p["vencido"]]
        ctl.append({"n": "Planes de proveedores: recibido contra estimado", "valor": len(des), "estado": "verde" if not des else "amarillo",
                    "detalle": f"{len(pe)} planes cargados; a cobrar {sum(p['a_cobrar'] for p in pe):,.0f} USD"})
    except Exception:
        pe = []
    snap = _snap(mes)
    top_bc = [{"fecha": str(r.fecha.date()), "idtr": int(r.idtr), "articulo": r.articulo, "cant": float(r.cant), "venta": float(r.valor), "costo": float(r.costo),
               "perdida": float(r.costo - r.valor)} for r in bc.assign(p=bc.costo - bc.valor).sort_values("p", ascending=False).head(40).itertuples()]
    out = {"mes": mes, "meses": meses, "ventas": m["ventas"], "costo": m["costo"], "costo_ventas": m["costo_ventas"], "costo_erp": m["costo_erp"],
           "margen": m["ventas"] - m["costo"], "margen_pct": 1 - m["costo"] / m["ventas"] if m["ventas"] else None, "lineas": m["lineas"], "stock": m["stock"],
           "ajustes_previos": m["ajustes_previos"], "controles": ctl, "pendientes": pend, "nc_mes": nc_mes, "ventas_bajo_costo": top_bc,
           "integraciones": _integraciones(), "congelado": snap}
    if snap:
        out["despues_del_cierre"] = {"costo": m["costo"] - (snap["costo"] or 0), "ventas": m["ventas"] - (snap["ventas"] or 0)}
    return N.limpio(out)


def congelar(mes: str, usuario: str, notas: str = "") -> dict:
    from . import _cargar
    L = _cargar(); m = _mes(L, mes)
    with _db() as c:
        c.execute("INSERT OR REPLACE INTO cierres VALUES(?,?,?,?,?,?,?,?,?,?)", (mes, m["ventas"], m["costo"], m["costo_ventas"], m["costo"] - m["costo_ventas"],
                                                                               m["ventas"] - m["costo"], m["stock"], usuario, dt.datetime.now().isoformat(timespec="seconds"), notas))
    N.historial(usuario, "costo", "congelar cierre del costo", mes)
    return {"ok": True}


def cierres() -> list[dict]:
    with _db() as c:
        c.row_factory = lambda cur, r: {d[0]: v for d, v in zip(cur.description, r)}
        return c.execute("SELECT * FROM cierres ORDER BY mes DESC").fetchall()


# ---------------------------------------------------------------- rutas
def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route

    def q(r, k, d=None):
        v = r.query_params.get(k)
        return v if v not in (None, "", "null", "undefined") else d

    def get(fn):
        async def h(r):
            try:
                return N.ok(await run_in_threadpool(fn, r))
            except Exception as e:
                return N.err(e)
        return h

    def post(fn):
        async def h(r):
            if not N.edita(r):
                return N.solo_lectura()
            try:
                b = await r.json()
                return N.ok(await run_in_threadpool(fn, b, N.usuario(r)))
            except Exception as e:
                return N.err(e, 400)
        return h

    return [
        Route("/api/costo/entidades", get(lambda r: entidades(q(r, "dim", "sucursal"), q(r, "desde"), q(r, "hasta"), q(r, "rubro"), q(r, "compania"), q(r, "sucursal")))),
        Route("/api/costo/nc", get(lambda r: nc_listado(q(r, "desde"), q(r, "hasta"), q(r, "grupo")))),
        Route("/api/costo/nc/clasificar", post(lambda b, u: clasificar_manual(b["idtr"], b["ren"], b["grupo"], b.get("art"), u)), methods=["POST"]),
        Route("/api/costo/planes", get(lambda r: N.limpio({"planes": planes_estado()}))),
        Route("/api/costo/planes/guardar", post(lambda b, u: guardar_plan(b, u)), methods=["POST"]),
        Route("/api/costo/planes/borrar", post(lambda b, u: borrar_plan(b["id"], u)), methods=["POST"]),
        Route("/api/costo/stock", get(lambda r: stock())),
        Route("/api/costo/cierre", get(lambda r: cierre(q(r, "mes")))),
        Route("/api/costo/cierre/congelar", post(lambda b, u: congelar(b["mes"], u, b.get("notas", ""))), methods=["POST"]),
        Route("/api/costo/cierres", get(lambda r: N.limpio({"cierres": cierres()}))),
    ]
