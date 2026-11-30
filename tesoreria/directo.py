"""Tesorería · cash flow directo, por banco, caja y cartera de valores, día por día y con drill-down.

Qué es: una grilla conceptos × días para cada banco, la caja, la cartera de valores y el consolidado. Cada concepto se abre
en sub-conceptos (el cliente que paga, el proveedor que se paga, el corredor de granos, la cuenta de impuestos o sueldos,
el banco de un movimiento interno) y, en los conceptos de cheques, en los cheques uno por uno.

* Lo real (días que ya pasaron) sale del mayor: cada renglón de una cuenta propia (caja, bancos, cartera de valores,
  cajas de seguridad, fondos a rendir) se reparte entre las otras cuentas del asiento y se identifica el tercero del
  comprobante (consulta `directo_real`). Suma exactamente el mayor.
* La cartera de valores (1.1.01.01.002: cheques de terceros, cupones de tarjeta y transferencias en tránsito) es una
  cuenta más: el cheque entra como ingreso el día que se recibe del cliente; si se deposita, pasa al banco (movimiento
  interno); si se endosa, sale como egreso «Proveedores pagados con cheques de terceros». En el consolidado se ve todo
  bruto y se netea solo; el saldo de la cartera es lo que hay en cheques.
* Lo futuro se proyecta por el método directo, por medio de pago (ver `proyectar`), y se edita a nivel de concepto o de
  sub-concepto. Las ediciones se guardan con historial y valen hasta que el día pasa y lo real las reemplaza.

Todo en USD: las cuentas en pesos al TC de la foto, las de dólares en dólares.
"""
from __future__ import annotations

import datetime as dt
import json
import traceback
from collections import defaultdict

import nucleo as N

from . import calculo, servicio as S

DESDE_DEFECTO = "2024-07-01"
SOLAPE_DIAS = 10
TRAMO_DIAS = 61
VERSION_DATOS = 3         # si cambia, se vuelve a leer todo lo real (cambió la forma de la consulta)
MAX_SUBS = 60             # sub-conceptos por concepto que viajan a la pantalla (el resto, en «Otros»)

ESQUEMA = """
CREATE TABLE IF NOT EXISTS directo_real3(fecha TEXT, cod TEXT, suc TEXT, fam TEXT, sub TEXT, ars REAL, usd REAL, PRIMARY KEY(fecha,cod,suc,fam,sub));
CREATE INDEX IF NOT EXISTS directo_real3_f ON directo_real3(fecha);
CREATE TABLE IF NOT EXISTS directo_apertura(cod TEXT, suc TEXT, ars REAL, usd REAL, desde TEXT, PRIMARY KEY(cod,suc));
CREATE TABLE IF NOT EXISTS directo_valores(fecha TEXT, ev TEXT, fp TEXT, nro TEXT, echeq INTEGER, cli TEXT, prv TEXT, cod TEXT, vence TEXT, ars REAL, usd REAL);
CREATE INDEX IF NOT EXISTS directo_valores_f ON directo_valores(fecha);
CREATE INDEX IF NOT EXISTS directo_valores_n ON directo_valores(ev, nro);
CREATE INDEX IF NOT EXISTS directo_real3_fam ON directo_real3(fam, fecha);
CREATE TABLE IF NOT EXISTS directo_tablas(nombre TEXT PRIMARY KEY, data TEXT, t TEXT);
CREATE TABLE IF NOT EXISTS directo_ediciones2(entidad TEXT, fecha TEXT, concepto TEXT, sub TEXT, importe REAL, nota TEXT, usuario TEXT, t TEXT,
                                              PRIMARY KEY(entidad,fecha,concepto,sub));
CREATE TABLE IF NOT EXISTS directo_ajustes(id INTEGER PRIMARY KEY AUTOINCREMENT, grupo TEXT, tipo TEXT, entidad TEXT, fecha TEXT, concepto TEXT,
                                           sub TEXT, importe REAL, nota TEXT, usuario TEXT, t TEXT, ref TEXT);
CREATE INDEX IF NOT EXISTS directo_ajustes_f ON directo_ajustes(fecha);
CREATE INDEX IF NOT EXISTS directo_ajustes_g ON directo_ajustes(grupo);
"""

# ------------------------------------------------------------------ conceptos (filas de la grilla)
#   id, nombre, grupo en la cuenta, grupo en el consolidado (con cartera), qué abre el drill-down
CONCEPTOS = [
    ("cob_efectivo",        "Cobranzas en efectivo",                               "ingresos", "ingresos", "clientes"),
    ("cob_transferencia",   "Cobranzas por transferencia",                         "ingresos", "ingresos", "clientes"),
    ("rec_cheques",         "Cheques de terceros recibidos",                       "ingresos", "ingresos", "clientes"),
    ("rec_tarjetas",        "Cupones de tarjeta agro recibidos",                   "ingresos", "ingresos", "clientes"),
    # 27/11/2026: son cobranzas de clientes por transferencia acreditadas directo en el banco (fam VALT del mayor, «COBRANZA SIN
    # ESPECIFICAR»); la cuenta de transferencias de la cartera (1.1.01.01.002.004) casi no se usa. Antes figuraban como movimiento
    # entre cuentas propias y sumaban +1,4 a +3,1 M por mes a «internos»; son ingresos también en el consolidado.
    ("acr_transferencias",  "Cobranzas por transferencia acreditadas en el banco", "ingresos", "ingresos", "clientes"),
    ("acr_cheques",         "Cheques depositados acreditados",                     "ingresos", "internos", "clientes"),
    ("acr_tarjetas",        "Tarjetas acreditadas",                                "ingresos", "internos", "clientes"),
    ("cob_granos",          "Cobro de granos (corredores y exportadores)",         "ingresos", "ingresos", "corredores"),
    ("prestamos",           "Préstamos tomados",                                   "ingresos", "ingresos", "cuentas"),
    ("otros_ingresos",      "Otros ingresos",                                      "ingresos", "ingresos", "cuentas"),
    ("pago_prov_transf",    "Proveedores por transferencia",                       "egresos", "egresos", "proveedores"),
    ("pago_cheques_propios", "Cheques propios que se debitan",                     "egresos", "egresos", "proveedores"),
    ("pago_prov_valores",   "Proveedores pagados con cheques de terceros (endosos)", "egresos", "egresos", "proveedores"),
    ("pago_prov_efectivo",  "Proveedores en efectivo",                             "egresos", "egresos", "proveedores"),
    ("pago_productores",    "Productores de granos",                               "egresos", "egresos", "proveedores"),
    ("sueldos",             "Sueldos y cargas sociales",                           "egresos", "egresos", "cuentas"),
    ("impuestos",           "Impuestos",                                           "egresos", "egresos", "cuentas"),
    ("deuda",               "Deuda financiera (cuotas e intereses)",               "egresos", "egresos", "cuentas"),
    ("gastos",              "Gastos y comisiones",                                 "egresos", "egresos", "cuentas"),
    ("otros_egresos",       "Otros egresos",                                       "egresos", "egresos", "cuentas"),
    ("dep_bancos",          "Valores depositados y acreditados en bancos",         "internos", "internos", "cuentas"),
    ("int_movimientos",     "Transferencias y depósitos entre cuentas propias",    "internos", "internos", "cuentas"),
    ("int_inversiones",     "Colocaciones y rescates de inversiones",              "internos", "internos", "cuentas"),
]
CONCEPTO = {c[0]: {"id": c[0], "nombre": c[1], "grupo": c[2], "grupo_cons": c[3], "abre": c[4]} for c in CONCEPTOS}
GRUPOS = [("ingresos", "Ingresos"), ("egresos", "Egresos"), ("internos", "Movimientos internos")]
CHEQUES = {"rec_cheques": "rec", "rec_tarjetas": "rec", "acr_cheques": "dep", "acr_tarjetas": "dep", "dep_bancos": "dep",
           "pago_prov_valores": "end", "pago_cheques_propios": "chp"}

# Apertura de lo más agrupado a lo más detallado: partida (el grupo) › rubro › familia › subfamilia (el concepto, que es el
# medio de pago) › cuenta (el sub: tercero o cuenta contable) › operación (el comprobante, el cheque o la partida proyectada).
RUBROS = [("comercial", "Comercial"), ("granos", "Granos"), ("personal", "Personal"), ("fiscal", "Impuestos"),
          ("financiero", "Financiero"), ("estructura", "Estructura y gastos menores"), ("tesoreria", "Tesorería (entre cuentas propias)"),
          ("otros", "Otros")]
FAMILIAS = [
    ("cobranzas",      "Cobranzas de clientes",                 "comercial",  ("cob_efectivo", "cob_transferencia", "acr_transferencias", "rec_cheques", "rec_tarjetas")),
    ("acreditaciones", "Valores acreditados en bancos",         "tesoreria",  ("acr_cheques", "acr_tarjetas")),
    ("cobro_granos",   "Cobro de granos",                       "granos",     ("cob_granos",)),
    ("prestamos",      "Préstamos tomados",                     "financiero", ("prestamos",)),
    ("otros_ingresos", "Otros ingresos",                        "otros",      ("otros_ingresos",)),
    ("proveedores",    "Proveedores",                           "comercial",  ("pago_prov_transf", "pago_cheques_propios", "pago_prov_valores", "pago_prov_efectivo")),
    ("productores",    "Productores de granos",                 "granos",     ("pago_productores",)),
    ("sueldos",        "Sueldos y cargas sociales",             "personal",   ("sueldos",)),
    ("impuestos",      "Impuestos",                             "fiscal",     ("impuestos",)),
    ("deuda",          "Deuda financiera",                      "financiero", ("deuda",)),
    ("gastos",         "Gastos, comisiones y gastos menores",   "estructura", ("gastos",)),
    ("otros_egresos",  "Otros egresos",                         "otros",      ("otros_egresos",)),
    ("depositos",      "Depósitos de valores en bancos",        "tesoreria",  ("dep_bancos",)),
    ("transferencias", "Transferencias entre cuentas propias",  "tesoreria",  ("int_movimientos",)),
    ("inversiones",    "Colocaciones y rescates",               "financiero", ("int_inversiones",)),
]
FAMILIA_DE = {c: f[0] for f in FAMILIAS for c in f[3]}
assert set(FAMILIA_DE) == set(CONCEPTO), "cada concepto tiene que estar en una familia"

ES_BANCO = ("1.1.01.02.001", "1.1.01.02.002")
ES_CAJA = ("1.1.01.01.001",)
ES_CARTERA = ("1.1.01.01.002",)
ES_CAJASEG = ("1.1.01.01.007",)
ES_FONDOS = ("1.1.01.03",)
MIN_FILAS_BANCO = 24      # cuentas con menos asientos en 12 meses van a «Otros bancos»

ETIQUETAS = {
    "": "Sin identificar",
    "Rritmo_cob": "Cobranzas al ritmo real (sin cliente asignado)",
    "Rritmo_pro": "Pagos al ritmo real (sin proveedor asignado)",
    "Rasignar": "Proveedores (a asignar)",
    "Rdep": "Depósitos al banco (promedio del día de la semana)",
    "Rajuste": "Ajuste manual del total",
    "Rgranos": "Granos (corredores y exportadores)",
    "Rotros": "Otros",
    "TCOBRANZA SIN ESPECIFICAR": "Cobranza sin especificar (cliente a imputar)",
    "TProceso Diferidos": "Débito de cheques propios diferidos (proceso)",
}

_lock = S._lock
_cache = {"proy": None}


def _con():
    c = N.sqlite(S.MODULO)
    c.executescript(ESQUEMA)
    return c


def q(sql, args=(), uno=False):
    with _lock:
        c = _con()
        try:
            cur = c.execute(sql, args)
            r = cur.fetchone() if uno else cur.fetchall()
            c.commit()
            return r
        finally:
            c.close()


def _muchos(sql, filas):
    if not filas:
        return
    with _lock:
        c = _con()
        try:
            c.executemany(sql, filas)
            c.commit()
        finally:
            c.close()


_memo_tablas = {}


def _tabla(nombre, data=None):
    """Tablas chicas guardadas como JSON (nombres, medios de pago...). Se guardan en memoria hasta que se reescriben."""
    if data is None:
        if nombre in _memo_tablas:
            return _memo_tablas[nombre]
        r = q("SELECT data FROM directo_tablas WHERE nombre=?", (nombre,), uno=True)
        _memo_tablas[nombre] = json.loads(r[0]) if r else None
        return _memo_tablas[nombre]
    q("INSERT OR REPLACE INTO directo_tablas(nombre,data,t) VALUES(?,?,?)", (nombre, json.dumps(data, ensure_ascii=False), S._ahora()))
    _memo_tablas[nombre] = data
    return data


def _d(x):
    return x if isinstance(x, dt.date) else dt.date.fromisoformat(str(x)[:10])


def _desde():
    return str(S.parametros().get("directo_desde") or DESDE_DEFECTO)


# ------------------------------------------------------------------ nombres de los sub-conceptos
def _nombres():
    return _tabla("nombres") or {}


def nombre_sub(sub, nom=None):
    nom = nom if nom is not None else _nombres()
    if sub in ETIQUETAS:
        return ETIQUETAS[sub]
    t, x = sub[:1], sub[1:]
    if t == "C":
        return nom.get("clientes", {}).get(x) or f"Cliente {x}"
    if t == "P":   # los productores de granos a veces están cargados como clientes
        return nom.get("proveedores", {}).get(x) or nom.get("clientes", {}).get(x) or f"Proveedor {x}"
    if t == "K":
        return "Corredor " + (nom.get("corredores", {}).get(x) or x)
    if t == "E":
        return "Exportador " + (nom.get("exportadores", {}).get(x) or x)
    if t == "M":
        return "Mov. bancario: " + (nom.get("tipos_mov", {}).get(x) or x).capitalize()
    if t == "A":
        des = nom.get("plan", {}).get(x)
        return f"{des} ({x})" if des else x
    if t == "Q":
        return f"E-cheq {x} (cobranza sin especificar)"
    if t == "H":
        return f"Cheque {x}"
    if t == "T":
        return x.strip().capitalize() or "Sin identificar"
    if t == "R":
        return ETIQUETAS.get(sub, x)
    return sub


# ------------------------------------------------------------------ entidades
def entidad_de(cod, suc=None):
    cod = str(cod or "")
    if cod.startswith(ES_BANCO):
        return cod
    if cod.startswith(ES_CARTERA):
        return "cartera"
    if cod.startswith(ES_CAJA):
        return "caja"
    if cod.startswith(ES_CAJASEG):
        return "cajaseg"
    if cod.startswith(ES_FONDOS):
        return "fondos"
    return None


def entidades():
    plan = _nombres().get("plan", {})
    hace = (dt.date.today() - dt.timedelta(days=365)).isoformat()
    act = {r[0]: r[1] for r in q("SELECT cod, COUNT(*) FROM directo_real3 WHERE fecha>=? AND cod LIKE '1.1.01.02.00%' GROUP BY cod", (hace,))}
    out, vistos = [], set()
    for (cod,) in q("SELECT DISTINCT cod FROM directo_real3 UNION SELECT DISTINCT cod FROM directo_apertura"):
        e = entidad_de(cod)
        if not e:
            continue
        if e.startswith("1.1.01.02") and act.get(cod, 0) < MIN_FILAS_BANCO:
            e = "otros_bancos"
        if e in vistos:
            continue
        vistos.add(e)
        if e.startswith("1.1.01.02"):
            out.append({"id": e, "nombre": (plan.get(e) or e).title(), "tipo": "banco", "usd": e.startswith("1.1.01.02.002")})
        elif e == "otros_bancos":
            out.append({"id": e, "nombre": "Otros bancos (poco movimiento)", "tipo": "banco"})
        elif e == "cartera":
            out.append({"id": e, "nombre": "Cartera de valores (cheques, cupones y transferencias en tránsito)", "tipo": "cartera"})
        elif e == "caja":
            out.append({"id": e, "nombre": "Caja (efectivo de todas las sucursales)", "tipo": "caja"})
        elif e == "cajaseg":
            out.append({"id": e, "nombre": "Cajas de seguridad", "tipo": "caja"})
        elif e == "fondos":
            out.append({"id": e, "nombre": "Fondos a rendir", "tipo": "caja"})
    orden = {"banco": 0, "cartera": 1, "caja": 2}
    out.sort(key=lambda x: (orden.get(x["tipo"], 3), x["id"] == "otros_bancos", x["nombre"]))
    return out


def _mapa_entidad(ents):
    ids = {e["id"] for e in ents}

    def f(cod):
        e = entidad_de(cod)
        if e and e.startswith("1.1.01.02") and e not in ids:
            return "otros_bancos" if "otros_bancos" in ids else None
        return e if e in ids else None
    return f


def _tipo_entidad(eid):
    if eid.startswith("1.1.01.02") or eid == "otros_bancos":
        return "banco"
    return {"cartera": "cartera"}.get(eid, "caja")


# ------------------------------------------------------------------ concepto de un movimiento real
def concepto_real(tipo, cod, fam, sub, v):
    pos = v >= 0
    if tipo == "cartera":
        k = "trf" if cod.startswith("1.1.01.01.002.004") else "tar" if cod.startswith("1.1.01.01.002.003") else "chq"
        if fam in ("CLI", "VTA", "GC", "CER"):
            if pos:
                return {"trf": "cob_transferencia", "tar": "rec_tarjetas", "chq": "rec_cheques"}[k]
            return "otros_egresos"
        if fam == "INT":
            return "dep_bancos"
        if fam.startswith("VAL"):
            return "int_movimientos"
        if fam in ("PRO", "CPR"):
            return "pago_prov_valores" if not pos else "otros_ingresos"
        if fam == "GP":
            return "pago_productores" if not pos else "otros_ingresos"
    if tipo == "banco":
        if fam == "VALT":
            return "acr_transferencias"
        if fam == "VALR":
            return "acr_tarjetas"
        if fam == "VALC":
            return "acr_cheques"
        if fam in ("CLI", "VTA"):
            return "cob_transferencia" if pos else "otros_egresos"
        if fam == "PRO" and not pos:
            return "pago_prov_transf"
    if tipo == "caja":
        if fam in ("CLI", "VTA"):
            return "cob_efectivo" if pos else "otros_egresos"
        if fam == "PRO" and not pos:
            return "pago_prov_efectivo"
        if fam.startswith("VAL"):
            return "int_movimientos"
    if pos:
        return {"GC": "cob_granos", "CER": "cob_granos", "FIN": "prestamos", "INV": "int_inversiones", "INT": "int_movimientos"}.get(fam, "otros_ingresos")
    return {"PRO": "pago_prov_transf", "CPR": "pago_cheques_propios", "GP": "pago_productores", "SUE": "sueldos", "FIS": "impuestos",
            "FIN": "deuda", "GAS": "gastos", "INV": "int_inversiones", "INT": "int_movimientos"}.get(fam, "otros_egresos")


# ------------------------------------------------------------------ actualización (se llama al final de cada foto)
def actualizar(hoy=None) -> dict:
    hoy = hoy or dt.date.today()
    try:
        q("SELECT 1")
        if N.CFG["demo"]:
            from . import demo_directo
            demo_directo.cargar(hoy)
            _cache["proy"] = None
            return {"ok": True, "demo": True, **estado()}
        import db
        from . import fuentes
        Q = fuentes.leer_consultas()
        desde = _desde()
        version = _tabla("version")
        with db.Sesion() as s:
            ap = q("SELECT desde FROM directo_apertura LIMIT 1", uno=True)
            if not ap or ap[0] != desde or version != VERSION_DATOS:
                r = s.filas(Q["directo_apertura"].replace("{desde}", desde))
                q("DELETE FROM directo_apertura")
                q("DELETE FROM directo_real3")
                q("DELETE FROM directo_valores")
                _muchos("INSERT OR REPLACE INTO directo_apertura VALUES(?,?,?,?,?)",
                        [(x["cod"], str(int(x["suc"] or 0)), float(x["ars"] or 0), float(x["usd"] or 0), desde) for x in r])
                _tabla("version", VERSION_DATOS)
            ult = q("SELECT MAX(fecha) FROM directo_real3", uno=True)[0]
            ini = (_d(ult) - dt.timedelta(days=SOLAPE_DIAS)) if ult else _d(desde)
            q("DELETE FROM directo_real3 WHERE fecha>=?", (ini.isoformat(),))
            q("DELETE FROM directo_valores WHERE fecha>=?", (ini.isoformat(),))
            while ini <= hoy:
                fin = min(hoy, ini + dt.timedelta(days=TRAMO_DIAS - 1))
                rango = lambda t: t.replace("{desde}", ini.isoformat()).replace("{hasta}", fin.isoformat())
                filas = [(x["f"], x["cod"], str(int(x["suc"] or 0)), x["fam"], str(x["sub"] or ""), float(x["neto_ars"] or 0), float(x["neto_usd"] or 0))
                         for x in s.filas(rango(Q["directo_real"]))]
                _muchos("INSERT OR REPLACE INTO directo_real3 VALUES(?,?,?,?,?,?,?)", _sumar_claves(filas))
                vals = [(x["f"], x["ev"], x["fp"], str(x["nro"] or "").strip(), int(x["echeq"] or 0), str(x["cli"] or 0), str(x["prv"] or 0),
                         str(x["cod"] or ""), x["vence"], float(x["ars"] or 0), float(x["usd"] or 0)) for x in s.filas(rango(Q["directo_valores"])) if x["f"]]
                _muchos("INSERT INTO directo_valores VALUES(?,?,?,?,?,?,?,?,?,?,?)", vals)
                ini = fin + dt.timedelta(days=1)
            # tablas chicas: medios por cliente y proveedor, destino de los cheques, banco de cada depósito, nombres
            mc = defaultdict(dict)
            for x in s.filas(Q["directo_medios_clientes"]):
                mc[str(x["cli"])][x["fp"]] = {"imp": float(x["imp"] or 0), "n": int(x["n"] or 0), "plazo": float(x["plazo"]) if x.get("plazo") else None}
            _tabla("medios_clientes", mc)
            mp = defaultdict(dict)
            for x in s.filas(Q["directo_medios_proveedores"]):
                mp[str(x["prv"])][x["fp"]] = {"imp": float(x["imp"] or 0), "n": int(x["n"] or 0), "plazo": float(x["plazo"]) if x.get("plazo") else None}
            _tabla("medios_proveedores", mp)
            try:                                     # a quién ya se le pagó tarde y si hubo consecuencias (plan de caja)
                from . import historia_pagos
                historia_pagos.actualizar(s, Q, hoy)
            except Exception:
                traceback.print_exc()
            _tabla("cheques_destino", [{"fp": x["fp"], "destino": x["destino"], "echeq": str(x["echeq"]), "imp": float(x["imp"] or 0)} for x in s.filas(Q["directo_cheques_destino"])])
            _tabla("depositos_banco", [{"cod": x["cod"], "forma": x["forma"], "imp": float(x["imp"] or 0)} for x in s.filas(Q["directo_depositos_banco"])])
            nom = {"plan": {x["cod"]: str(x["des"] or "").strip().title() for x in s.filas(Q["plan"])},
                   "sucursales": {str(int(x["id"])): str(x["des"] or "").strip().title() for x in s.filas(Q["sucursales"])}}
            for clave, consulta in (("clientes", "nombres_clientes"), ("proveedores", "nombres_proveedores"), ("exportadores", "nombres_exportadores"),
                                    ("corredores", "nombres_corredores"), ("tipos_mov", "nombres_tipos_mov")):
                try:
                    nom[clave] = {str(x["id"]): str(x["des"] or "").strip().title() for x in s.filas(Q[consulta])}
                except Exception:
                    nom[clave] = {}
            _tabla("nombres", nom)
        _cache["proy"] = None
        return {"ok": True, **estado()}
    except Exception as e:
        traceback.print_exc()
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def _sumar_claves(filas):
    """La consulta puede devolver dos filas con la misma clave (fecha, cuenta, sucursal, familia, sub): se suman."""
    acc = {}
    for f, cod, suc, fam, sub, ars, usd in filas:
        k = (f, cod, suc, fam, sub)
        a = acc.get(k)
        acc[k] = (a[0] + ars, a[1] + usd) if a else (ars, usd)
    return [(*k, v[0], v[1]) for k, v in acc.items()]


def estado():
    r = q("SELECT MIN(fecha), MAX(fecha), COUNT(DISTINCT fecha) FROM directo_real3", uno=True)
    return {"desde": r[0], "hasta": r[1], "dias": r[2], "apertura": _desde()}


# ------------------------------------------------------------------ moneda
def _es_usd(cod, plan):
    cod = str(cod)
    return cod.startswith("1.1.01.02.002") or any(k in str(plan.get(cod, "")).upper() for k in ("U$S", "U$D", "USD", "DOLAR", "DÓLAR"))


def _valor(tc, plan):
    cache = {}

    def f(cod, ars, usd):
        u = cache.get(cod)
        if u is None:
            u = cache[cod] = _es_usd(cod, plan)
        return float(usd or 0) if u else float(ars or 0) / tc
    return f


# ------------------------------------------------------------------ lo real
def _echeq_cliente():
    """Número de e-cheq -> cliente, para las cobranzas «sin especificar» (el asiento sólo dice ECHEQ-<número>)."""
    return {nro: cli for nro, cli in q("SELECT nro, cli FROM directo_valores WHERE ev='rec' AND cli<>'0'")}


def _real(ents, desde, hasta, hoy, val):
    """{entidad: {concepto: {sub: {fecha: usd}}}} de los días < hoy del período, y saldo por entidad al inicio."""
    mapa = _mapa_entidad(ents)
    tipos = {e["id"]: e["tipo"] for e in ents}
    eq = None
    out = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(float))))
    for f, cod, fam, sub, ars, usd in q("SELECT fecha,cod,fam,sub,SUM(ars),SUM(usd) FROM directo_real3 WHERE fecha>=? AND fecha<=? AND fecha<? GROUP BY fecha,cod,fam,sub",
                                        (desde.isoformat(), hasta.isoformat(), hoy.isoformat())):
        e = mapa(cod)
        if not e:
            continue
        v = val(cod, ars, usd)
        if sub.startswith("Q"):
            if eq is None:
                eq = _echeq_cliente()
            sub = ("C" + eq[sub[1:]]) if sub[1:] in eq else "TCOBRANZA SIN ESPECIFICAR"
        out[e][concepto_real(tipos[e], cod, fam, sub, v)][sub][f] += v
    ini = defaultdict(float)
    for cod, ars, usd in q("SELECT cod,SUM(ars),SUM(usd) FROM directo_apertura GROUP BY cod"):
        e = mapa(cod)
        if e:
            ini[e] += val(cod, ars, usd)
    for cod, ars, usd in q("SELECT cod,SUM(ars),SUM(usd) FROM directo_real3 WHERE fecha<? GROUP BY cod", (desde.isoformat(),)):
        e = mapa(cod)
        if e:
            ini[e] += val(cod, ars, usd)
    return out, ini


# ------------------------------------------------------------------ parámetros que salen de la historia
def _reparto(ents, fams, signo=None, tipos=("banco",), dias=180, excluir_cartera=True):
    """Cuota de cada entidad en el movimiento histórico de unas familias (en pesos), p.ej. por qué banco salen los sueldos."""
    mapa = _mapa_entidad(ents)
    hace = (dt.date.today() - dt.timedelta(days=dias)).isoformat()
    marks = ",".join("?" * len(fams))
    cond = "" if not signo else (" AND ars>0" if signo > 0 else " AND ars<0")
    tot = defaultdict(float)
    for cod, ars in q(f"SELECT cod,SUM(ABS(ars)) FROM directo_real3 WHERE fecha>=? AND fam IN ({marks}){cond} GROUP BY cod", (hace, *fams)):
        e = mapa(cod)
        if e and _tipo_entidad(e) in tipos and not (excluir_cartera and e == "cartera"):
            tot[e] += ars or 0
    s = sum(tot.values())
    if s <= 0:
        bancos = [e["id"] for e in ents if e["tipo"] == "banco" and e["id"] != "otros_bancos"]
        return {bancos[0]: 1.0} if bancos else {}
    return {e: v / s for e, v in tot.items()}


def _reparto_depositos(ents, forma):
    mapa = _mapa_entidad(ents)
    tot = defaultdict(float)
    for x in _tabla("depositos_banco") or []:
        if x["forma"] == forma:
            e = mapa(x["cod"])
            if e:
                tot[e] += abs(x["imp"])
    s = sum(tot.values())
    if s <= 0:
        return _reparto(ents, {"EFE": ("INT",), "CH3": ("VALC",), "TAR": ("VALR",), "DEP": ("VALT",)}[forma], signo=1)
    return {e: v / s for e, v in tot.items()}


def _ritmo(fams, tc, signo, cods_excluir=(), meses=3, meses_perfil=6):
    """Promedio mensual real (USD) de los últimos `meses` meses cerrados y perfil por día del mes de los últimos `meses_perfil`."""
    hoy = dt.date.today()
    m1 = hoy.replace(day=1)
    ini_prom = (m1 - dt.timedelta(days=31 * meses)).replace(day=1)
    ini_perf = (m1 - dt.timedelta(days=31 * meses_perfil)).replace(day=1)
    marks = ",".join("?" * len(fams))
    cond = (" AND ars>0" if signo > 0 else " AND ars<0") + "".join(f" AND cod NOT LIKE '{c}%'" for c in cods_excluir)
    por_dia, por_mes = defaultdict(float), defaultdict(float)
    for f, ars in q(f"SELECT fecha, SUM(ars) FROM directo_real3 WHERE fecha>=? AND fecha<? AND fam IN ({marks}){cond} GROUP BY fecha", (ini_perf.isoformat(), m1.isoformat(), *fams)):
        v = abs(ars or 0) / tc
        por_dia[int(f[8:10])] += v
        if f >= ini_prom.isoformat():
            por_mes[f[:7]] += v
    prom = (sum(por_mes.values()) / max(1, len(por_mes))) if por_mes else 0.0
    tot = sum(por_dia.values())
    return prom, ({d: v / tot for d, v in por_dia.items()} if tot > 0 else None)


def _realizado_mes(fams, tc, ym, hoy, signo, cods_excluir=()):
    marks = ",".join("?" * len(fams))
    cond = (" AND ars>0" if signo > 0 else " AND ars<0") + "".join(f" AND cod NOT LIKE '{c}%'" for c in cods_excluir)
    r = q(f"SELECT SUM(ars) FROM directo_real3 WHERE fecha>=? AND fecha<? AND fam IN ({marks}){cond}", (ym + "-01", min(hoy.isoformat(), ym + "-32"), *fams), uno=True)
    return abs(r[0] or 0) / tc


def _mix_real(medios, signo, dias=90):
    """Cuota de cada medio en lo que realmente pasó: {medio: [(prefijo de cuenta propia, (familias))]} -> {medio: cuota}."""
    hace = (dt.date.today() - dt.timedelta(days=dias)).isoformat()
    cond = " AND ars>0" if signo > 0 else " AND ars<0"
    filas = q(f"SELECT cod,fam,SUM(ABS(ars)) FROM directo_real3 WHERE fecha>=?{cond} GROUP BY cod,fam", (hace,))
    por = defaultdict(float)
    for medio, reglas in medios.items():
        for cod, fam, ars in filas:
            if any(cod.startswith(pref) and fam in fams for pref, fams in reglas):
                por[medio] += ars or 0
    tot = sum(por.values())
    return {k: v / tot for k, v in por.items() if v > 0} if tot > 0 else None


def _depositos_caja(tc, dias=90):
    """Promedio por día de la semana de lo que la caja manda al banco (USD)."""
    hace = (dt.date.today() - dt.timedelta(days=dias)).isoformat()
    acum = defaultdict(float)
    for f, ars in q("SELECT fecha,SUM(ars) FROM directo_real3 WHERE fecha>=? AND fam='INT' AND ars<0 AND cod LIKE '1.1.01.01.001%' GROUP BY fecha", (hace,)):
        acum[_d(f).weekday()] += -(ars or 0) / tc
    semanas = max(1.0, dias / 7.0)
    return {w: v / semanas for w, v in acum.items()}


def _dias_endoso():
    """Días promedio entre que se recibe un cheque y se endosa (de los cheques reales de los últimos 6 meses)."""
    hace = (dt.date.today() - dt.timedelta(days=180)).isoformat()
    r = q("""SELECT AVG(julianday(e.fecha)-julianday(r.fecha)) FROM directo_valores e JOIN directo_valores r
             ON r.ev='rec' AND r.nro=e.nro AND r.cli=e.cli AND r.fp=e.fp WHERE e.ev='end' AND e.fecha>=? AND e.fecha>=r.fecha""", (hace,), uno=True)
    return max(1, int(round(r[0]))) if r and r[0] is not None else 7


def _p_deposito(P):
    """Qué parte de los cheques (físicos / e-cheq) y de los cupones de tarjeta se deposita; el resto se endosa."""
    dest = _tabla("cheques_destino") or []
    out = {}
    for fp, echeq in (("CH3", "0"), ("CH3", "1"), ("TAR", "0")):
        xs = [x for x in dest if x.get("fp", "CH3") == fp and (fp == "TAR" or x["echeq"] == echeq)]
        tot = sum(x["imp"] for x in xs)
        dep = sum(x["imp"] for x in xs if x["destino"] == "depositado")
        out["TAR" if fp == "TAR" else echeq] = (dep / tot) if tot > 0 else float(P.get("cheques_pct_deposito", 0.16))
    return out


# ------------------------------------------------------------------ proyección por el método directo
MIX_CLI_DEFECTO = ({"DEP": 0.45, "CH3": 0.33, "EFE": 0.10, "TAR": 0.07, "CER": 0.05}, {"CH3": 15.0})
MIX_PRV_DEFECTO = ({"CH3": 0.40, "DEP": 0.24, "TAR": 0.15, "COM": 0.14, "CHE": 0.04, "EFE": 0.02, "IVA": 0.01}, {"CHE": 13.0})


def _mix(tabla, clave):
    d = (tabla or {}).get(str(clave)) or {}
    tot = sum(v["imp"] for v in d.values())
    if tot <= 0:
        return None
    return {k: v["imp"] / tot for k, v in d.items()}, {k: v.get("plazo") for k, v in d.items()}


def _mix_global(tabla, defecto):
    if not tabla:
        return defecto
    acum, plazos = defaultdict(float), defaultdict(list)
    for d in tabla.values():
        for k, v in d.items():
            acum[k] += v["imp"]
            if v.get("plazo"):
                plazos[k].append(v["plazo"])
    tot = sum(acum.values()) or 1.0
    return {k: v / tot for k, v in acum.items()}, {k: (sum(p) / len(p) if p else None) for k, p in plazos.items()}


def _dias_mes(ym):
    y, m = int(ym[:4]), int(ym[5:7])
    d, out = dt.date(y, m, 1), []
    while d.month == m:
        out.append(d)
        d += dt.timedelta(days=1)
    return out


def proyectar(ents, dias_futuros, hoy, tc, res):
    """{entidad: {concepto: {sub: {fecha: usd}}}} para los días >= hoy, los memos de lo que no es caja, la lista de cheques
    proyectados, los ritmos usados y las operaciones: {(entidad, concepto, sub, fecha): {de dónde sale: usd}} (la partida de la
    foto, la regla del ritmo real o el cheque). Cada cobro y pago va al día y a la cuenta en que pasa por caja según su medio."""
    P = S.parametros()
    fer = set(P.get("feriados") or calculo.FERIADOS_BASE)
    cal = calculo.Calendario(fer)
    fechas = set(d.isoformat() for d in dias_futuros)
    fin = max(dias_futuros).isoformat()
    ids = {e["id"] for e in ents}
    out = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(float))))
    memo = defaultdict(lambda: defaultdict(float))
    valores = []                         # nivel 3: cheques uno por uno
    programado = defaultdict(float)      # (grupo, mes) -> lo ya ubicado con fecha cierta
    endosos = []                         # cheques que se van a endosar: el proveedor se asigna al final
    pool_prv = defaultdict(lambda: defaultdict(float))   # semana -> proveedor -> lo que se le paga con cheques de terceros
    cartera = "cartera" if "cartera" in ids else None
    caja = "caja" if "caja" in ids else None
    ops = defaultdict(lambda: defaultdict(float))
    ctx = {"op": ""}                     # de dónde sale lo que se está poniendo (la operación)

    def habil(f, n=0):
        d = cal.proximo_habil(_d(f))
        while n > 0:
            d = cal.proximo_habil(d + dt.timedelta(days=1))
            n -= 1
        return d.isoformat()

    def poner(ent, concepto, fecha, usd, sub, grupo=None):
        if ent is None or fecha not in fechas or abs(usd) < 0.5:
            return
        out[ent][concepto][sub][fecha] += usd
        ops[(ent, concepto, sub, fecha)][ctx["op"] or "Proyección"] += usd
        if grupo:
            programado[(grupo, fecha[:7])] += usd

    def repartir(rep, concepto, fecha, usd, sub, grupo=None):
        if fecha not in fechas:
            return
        for ent, cuota in rep.items():
            if ent in ids:
                poner(ent, concepto, fecha, usd * cuota, sub)
        if grupo:
            programado[(grupo, fecha[:7])] += usd

    clearing = int(P.get("dias_clearing", 2))
    dias_tarjeta = int(P.get("dias_tarjeta", 2))
    d_endoso = _dias_endoso()
    p_dep = _p_deposito(P)
    deps = _tabla("depositos_banco") or []
    rep = {"chq": _reparto_depositos(ents, "CH3"), "efe": _reparto_depositos(ents, "EFE"), "tar": _reparto_depositos(ents, "TAR"),
           "trf": _reparto(ents, ("VALT", "CLI"), signo=1), "gc": _reparto(ents, ("GC", "CER"), signo=1),
           "pro": _reparto(ents, ("PRO",), signo=-1), "cpr": _reparto(ents, ("CPR",), signo=-1),
           "gp": _reparto(ents, ("GP",), signo=-1), "sue": _reparto(ents, ("SUE",), signo=-1), "fis": _reparto(ents, ("FIS",), signo=-1),
           "gas": _reparto(ents, ("GAS",), signo=-1, tipos=("banco", "caja")), "fin": _reparto(ents, ("FIN",))}
    mcli, mprv = _tabla("medios_clientes"), _tabla("medios_proveedores")
    gcli, gprv = _mix_global(mcli, MIX_CLI_DEFECTO), _mix_global(mprv, MIX_PRV_DEFECTO)
    # proveedores que se suponen pagados todo por banco, no con su mezcla histórica de medios (versión prudente: los
    # cheques de terceros y la tarjeta para pagarles no están asegurados)
    pago_banco = {str(x) for x in P.get("proveedores_pago_banco") or []}

    def deposito(f, usd, sub, nro=None, cli=None, vence=None, tipo="chq"):
        """Un valor de la cartera que se deposita: sale de la cartera y entra al banco el mismo día."""
        if f not in fechas or abs(usd) < 0.5:
            return
        r = rep["tar"] if tipo == "tar" else rep["chq"]
        poner(cartera, "dep_bancos", f, -usd, sub)
        repartir(r, "acr_tarjetas" if tipo == "tar" else "acr_cheques", f, usd, sub)
        valores.append({"f": f, "ev": "dep", "fp": "TAR" if tipo == "tar" else "CH3", "nro": nro, "cli": cli, "vence": vence, "usd": round(usd, 2),
                        "bancos": {k: round(v, 4) for k, v in r.items()}, "est": True})

    def endoso(f, usd, nro=None, cli=None, vence=None, fp="CH3"):
        if f in fechas and abs(usd) >= 0.5:
            endosos.append((f, usd, nro, cli, vence, fp))

    def cobrar(f, v, mix, plazos, sub, suc="0", grupo="cob", nro=None):
        """Una cobranza de clientes del día f, partida por medio de pago."""
        cli = sub[1:] if sub.startswith("C") else None
        for medio, cuota in mix.items():
            x = v * cuota
            if abs(x) < 0.5:
                continue
            f2 = habil(f)
            if medio == "EFE":
                poner(caja, "cob_efectivo", f2, x, sub, grupo)
                memo["suc:" + str(suc or "0")][f2] += x
            elif medio == "DEP":     # la transferencia pasa por la cartera (en tránsito) y se acredita el mismo día
                poner(cartera, "cob_transferencia", f2, x, sub, grupo)
                poner(cartera, "dep_bancos", f2, -x, sub)
                repartir(rep["trf"], "acr_transferencias", f2, x, sub)
            elif medio == "TAR":
                poner(cartera, "rec_tarjetas", f2, x, sub, grupo)
                valores.append({"f": f2, "ev": "rec", "fp": "TAR", "nro": nro, "cli": cli, "usd": round(x, 2), "est": True})
                pt = p_dep["TAR"]
                deposito(habil(f, dias_tarjeta), x * pt, sub, cli=cli, tipo="tar")
                endoso(habil((_d(f) + dt.timedelta(days=d_endoso)).isoformat()), x * (1 - pt), cli=cli, fp="TAR")
            elif medio == "CH3":
                plazo = int(plazos.get("CH3") or gcli[1].get("CH3") or 15)
                vence = (_d(f) + dt.timedelta(days=plazo)).isoformat()
                poner(cartera, "rec_cheques", f2, x, sub, grupo)
                valores.append({"f": f2, "ev": "rec", "fp": "CH3", "nro": nro, "cli": cli, "vence": vence, "usd": round(x, 2), "est": True})
                pd = p_dep["1"]
                deposito(habil(vence, clearing), x * pd, sub, cli=cli, vence=vence)
                endoso(habil((_d(f) + dt.timedelta(days=min(d_endoso, plazo))).isoformat()), x * (1 - pd), cli=cli, vence=vence)
            else:
                memo["memo_nocaja_cob"][f2] += x

    def pagar(f, v, mix, plazos, sub, suc="0", grupo="pro"):
        """Un pago a proveedores del día f (v negativo), partido por medio de pago. La parte en cheques de terceros no se pone
        acá: sale de la cartera (endosos) y sirve para asignarle a este proveedor los endosos de esa semana."""
        for medio, cuota in mix.items():
            x = v * cuota
            if abs(x) < 0.5:
                continue
            if medio == "DEP":
                repartir(rep["pro"], "pago_prov_transf", habil(f), x, sub, grupo)
            elif medio == "CHE":
                plazo = int(plazos.get("CHE") or gprv[1].get("CHE") or 10)
                repartir(rep["cpr"], "pago_cheques_propios", habil((_d(f) + dt.timedelta(days=plazo)).isoformat()), x, sub, grupo)
            elif medio == "EFE":
                poner(caja, "pago_prov_efectivo", habil(f), x, sub, grupo)
                memo["suc:" + str(suc or "0")][habil(f)] += x
            elif medio in ("CH3", "TAR"):
                pool_prv[_d(f).isocalendar()[:2]][sub] += -x
            else:
                memo["memo_nocaja_pag"][habil(f)] += x

    # ---- 1. partidas con fecha cierta (lo vencido y las obligaciones mensuales van después, al ritmo real)
    cuentas_reglas = defaultdict(lambda: defaultdict(float))
    for p in res["partidas"]:
        c = p["concepto"]
        if c in ("sueldos", "impuestos", "gastos_operativos") and p.get("origen") == "regla":
            g = {"gastos_operativos": "gastos"}.get(c, c)
            cuentas_reglas[g]["A" + str(p.get("cuenta") or "")] += abs(float(p["importe"]))
            continue
        if p.get("cuotas") and c in ("cobranza_clientes", "proveedores") and not p.get("modelo"):  # vencidas: al ritmo real
            continue
        fechas_p = [f for f in (p.get("cuotas") or [p["fecha"]]) if f <= fin]
        if not fechas_p:
            continue
        usd = float(p["importe"]) * float(p["prob"]) / tc
        ter = str(p.get("tercero") or "")
        quien = (p.get("contraparte") or p.get("nombre") or p.get("detalle") or c)[:50]
        suc = p.get("sucursal")
        det = str(p.get("detalle") or "").strip()
        prob = float(p["prob"])
        base = quien + (f" · {det[:70]}" if det and det[:50] != quien else "") + (f" · probabilidad {prob:.0%}" if prob < 0.999 else "")
        for f in fechas_p:
            ctx["op"] = f"{base} · vence {f}"
            if c == "cheques_cartera":       # ya está en la cartera: se deposita al vencimiento o se endosa antes
                sub = ("C" + ter) if ter else "T" + quien
                nro = (str(p.get("detalle") or "").split("N°")[-1].split("(")[0].strip()) or None
                vence = p.get("vence") or f
                pd = p_dep["1" if p.get("echeq") else "0"]
                deposito(habil(f), usd * pd, sub, nro=nro, cli=ter or None, vence=vence)
                alta = p.get("alta")
                fe = _d(alta) + dt.timedelta(days=d_endoso) if alta else _d(vence) - dt.timedelta(days=3)
                fe = max(hoy, min(fe, _d(vence)))
                endoso(habil(fe.isoformat()), usd * (1 - pd), nro=nro, cli=ter or None, vence=vence)
            elif c in ("cobranza_clientes", "ventas_contado"):
                mix, plazos = _mix(mcli, ter) or gcli
                cobrar(f, usd, mix, plazos, ("C" + ter) if ter else "T" + quien, suc)
            elif c == "proveedores":
                mix, plazos = ({"DEP": 1.0}, {}) if ter in pago_banco else (_mix(mprv, ter) or gprv)
                pagar(f, usd, mix, plazos, ("P" + ter) if ter else "T" + quien, suc)
            elif c == "venta_granos":
                repartir(rep["gc"], "cob_granos", habil(f), usd, "Rgranos")
            elif c == "prestamos_ingreso":
                repartir(rep["fin"], "prestamos", habil(f), usd, "T" + quien)
            elif c == "otros_ingresos":
                repartir(rep["trf"], "otros_ingresos", habil(f), usd, "T" + quien)
            elif c == "cheques_propios":
                # vencido hace más de N días y todavía pendiente en el sistema: en la prueba contra lo real (evals/cfo) no se
                # debitaron; se toman como ya debitados y se informan para conciliar, en vez de cargarlos todos al primer día
                if p.get("vencida") and p.get("fecha_sistema") and (hoy - _d(p["fecha_sistema"])).days > int(P.get("chp_vencidos_dias") or 7):
                    memo["chp_a_conciliar"][p["fecha_sistema"]] += usd
                    continue
                ent = p.get("cuenta_banco") or ""
                if not ent and "se debita de " in str(p.get("detalle") or ""):          # el banco del cheque viene en el detalle
                    ent = str(p["detalle"]).split("se debita de ")[-1].split()[0].strip(" ·.")
                ent = ent if ent in ids else ("otros_bancos" if ent.startswith("1.1.01.02") and "otros_bancos" in ids else None)
                sub = ("P" + ter) if ter else "T" + quien
                nro = (str(p.get("detalle") or "").split("N°")[-1].split("·")[0].strip()) or None
                f2 = habil(f)
                if ent:
                    poner(ent, "pago_cheques_propios", f2, usd, sub, "pro")
                else:
                    repartir(rep["cpr"], "pago_cheques_propios", f2, usd, sub, "pro")
                if f2 in fechas:
                    valores.append({"f": f2, "ev": "chp", "fp": "CHE", "nro": nro, "prv": ter or None, "usd": round(usd, 2),
                                    "bancos": {ent: 1.0} if ent else rep["cpr"], "est": False, "quien": quien})
            elif c == "deuda_financiera":
                repartir(rep["fin"], "deuda", habil(f), usd, "T" + quien)
            elif c in ("inversiones", "retiros"):
                repartir(rep["fin"], "otros_egresos", habil(f), usd, "T" + quien)
            elif c in ("sueldos", "impuestos", "gastos_operativos"):     # a mano, sin regla: va al día que dice
                g = {"gastos_operativos": "gastos"}.get(c, c)
                repartir({"sueldos": rep["sue"], "impuestos": rep["fis"]}.get(c, rep["gas"]), g, habil(f), usd,
                         ("A" + p["cuenta"]) if p.get("cuenta") else "T" + quien, g)
            elif c in ("cheques_depositados", "tarjetas_transf"):
                deposito(habil(f), usd, ("C" + ter) if ter else "T" + quien, cli=ter or None, tipo="tar" if c == "tarjetas_transf" else "chq")
            else:
                repartir(rep["trf"] if usd > 0 else rep["pro"], "otros_ingresos" if usd > 0 else "otros_egresos", habil(f), usd, "T" + quien)

    # ---- 2. al ritmo real: cobranzas y pagos vencidos, sueldos, impuestos, gastos, productores
    #      Objetivo del mes = promedio real de los últimos 3 meses cerrados; se descuenta lo ya realizado en el mes y lo ya
    #      ubicado con fecha cierta, y el resto se reparte en los días que faltan con el perfil real por día del mes.
    meses = sorted({d.strftime("%Y-%m") for d in dias_futuros})
    mix_cli = _mix_real({"EFE": [("1.1.01.01.001", ("CLI", "VTA"))], "DEP": [("1.1.01.01.002.004", ("CLI", "VTA")), ("1.1.01.02", ("CLI", "VTA"))],
                         "CH3": [("1.1.01.01.002.001", ("CLI", "VTA")), ("1.1.01.01.002.002", ("CLI", "VTA"))], "TAR": [("1.1.01.01.002.003", ("CLI", "VTA"))]}, +1) or {"DEP": 1.0}
    mix_prv = _mix_real({"DEP": [("1.1.01.02", ("PRO",))], "CHE": [("1.1.01.02", ("CPR",))], "EFE": [("1.1.01.01.001", ("PRO",))]}, -1) or {"DEP": 1.0}
    RITMOS = [("cob", ("CLI", "VTA"), +1, None, ()), ("pro", ("PRO", "CPR"), -1, None, ("1.1.01.01.002",)),
              ("sueldos", ("SUE",), -1, "sueldos", ()), ("impuestos", ("FIS",), -1, "impuestos", ("1.1.01.01.002",)),
              ("gastos", ("GAS",), -1, "gastos", ()), ("pago_productores", ("GP",), -1, "pago_productores", ("1.1.01.01.002",))]
    ritmos = {}
    for grupo, fams, signo, concepto, excl in RITMOS:
        prom, perfil = _ritmo(fams, tc, signo, excl)
        ritmos[grupo] = {"promedio": prom}
        if prom <= 0:
            continue
        subs = dict(cuentas_reglas.get(grupo, {})) if concepto else {}
        if concepto and not subs:    # las cuentas reales del último trimestre
            hace = (dt.date.today().replace(day=1) - dt.timedelta(days=93)).isoformat()
            marks = ",".join("?" * len(fams))
            for sub, ars in q(f"SELECT sub, SUM(ABS(ars)) FROM directo_real3 WHERE fecha>=? AND fam IN ({marks}) AND {'ars>0' if signo > 0 else 'ars<0'} GROUP BY sub ORDER BY 2 DESC LIMIT 12", (hace, *fams)):
                subs[sub] = ars or 0
        tot_subs = sum(subs.values()) or 1.0
        ctx["op"] = (f"Al ritmo real: promedio de {prom / 1e3:,.0f} mil USD por mes de los últimos 3 meses cerrados, menos lo ya "
                     "hecho en el mes y lo que ya tiene fecha, repartido con el perfil real por día del mes").replace(",", ".")
        for ym in meses:
            objetivo = prom * signo
            hecho = _realizado_mes(fams, tc, ym, hoy, signo, excl) * signo if ym == hoy.strftime("%Y-%m") else 0.0
            resto = objetivo - hecho - programado.get((grupo, ym), 0.0)
            if (resto > 0) != (signo > 0) or abs(resto) < 1:
                continue
            dias_rest = [d for d in _dias_mes(ym) if d >= hoy]
            habiles = [d for d in dias_rest if cal.habil(d)] or dias_rest
            pesos = {d: (perfil or {}).get(d.day, 0.0) for d in dias_rest}
            tot = sum(pesos.values())
            if tot <= 0:
                pesos, tot = {d: 1.0 for d in habiles}, float(len(habiles))
            for d, w in pesos.items():
                if w <= 0:
                    continue
                v, f = resto * w / tot, habil(d.isoformat())
                if grupo == "cob":
                    cobrar(f, v, mix_cli, gcli[1], "Rritmo_cob", grupo=None)
                elif grupo == "pro":
                    pagar(f, v, mix_prv, gprv[1], "Rritmo_pro", grupo=None)
                else:
                    r = {"sueldos": rep["sue"], "impuestos": rep["fis"], "gastos": rep["gas"], "pago_productores": rep["gp"]}[grupo]
                    if subs:
                        for sub, peso in subs.items():
                            repartir(r, concepto, f, v * peso / tot_subs, sub)
                    else:
                        repartir(r, concepto, f, v, "Rritmo_pro")

    # ---- 3. endosos: egreso de la cartera, asignado a los proveedores que esa semana cobran con cheques de terceros
    for f, usd, nro, cli, vence, fp in endosos:
        ctx["op"] = ((f"Cheque {nro}" if nro else "Cheques a recibir") + (" (cupón de tarjeta)" if fp == "TAR" else "") +
                     (f" del cliente {cli}" if cli else "") + (f", vence {vence}" if vence else "") +
                     " · se endosa a los proveedores que esa semana se pagan con cheques de terceros")
        pool = pool_prv.get(_d(f).isocalendar()[:2])
        tot = sum(pool.values()) if pool else 0.0
        if tot > 0:
            for prv, w in pool.items():
                poner(cartera, "pago_prov_valores", f, -usd * w / tot, prv)
            mayor = max(pool, key=pool.get)
        else:
            poner(cartera, "pago_prov_valores", f, -usd, "Rasignar")
            mayor = None
        valores.append({"f": f, "ev": "end", "fp": fp, "nro": nro, "cli": cli, "vence": vence, "usd": round(usd, 2), "est": True,
                        "prv": mayor[1:] if mayor and mayor.startswith("P") else None,
                        "quien": nombre_sub(mayor) if mayor and not mayor.startswith("P") else ""})

    # ---- 4. depósitos de efectivo de la caja al banco
    dep_caja = _depositos_caja(tc)
    ctx["op"] = "Depósito del efectivo de la caja al banco (promedio real de ese día de la semana, últimos 90 días)"
    for d in dias_futuros:
        v = dep_caja.get(d.weekday(), 0.0)
        if v > 0.5 and cal.habil(d):
            poner(caja, "int_movimientos", d.isoformat(), -v, "Rdep")
            repartir(rep["efe"], "int_movimientos", d.isoformat(), v, "A1.1.01.01.001.001")
    return out, memo, valores, ritmos, ops


# ------------------------------------------------------------------ ediciones (sólo hacia adelante)
def _migrar_ediciones():
    try:
        viejas = q("SELECT entidad,fecha,concepto,importe,nota,usuario,t FROM directo_ediciones")
    except Exception:
        return
    for e, f, c, imp, nota, u, t in viejas:
        q("INSERT OR IGNORE INTO directo_ediciones2 VALUES(?,?,?,?,?,?,?,?)", (e, f, c, "", imp, nota, u, t))
    q("DROP TABLE directo_ediciones")


def ediciones(desde, hasta):
    _migrar_ediciones()
    out = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
    for e, f, c, sub, imp, nota, u, t in q("SELECT entidad,fecha,concepto,sub,importe,nota,usuario,t FROM directo_ediciones2 WHERE fecha>=? AND fecha<=?",
                                           (desde.isoformat(), hasta.isoformat())):
        out[e][c][sub or ""][f] = {"importe": imp, "nota": nota, "usuario": u, "t": t}
    return out


def editar(entidad, fecha, concepto, sub, importe, nota, usuario, hoy=None):
    hoy = hoy or dt.date.today()
    if _d(fecha) < hoy:
        raise ValueError("Ese día ya pasó: viene del sistema y no se edita.")
    if concepto not in CONCEPTO:
        raise ValueError("Concepto desconocido.")
    if entidad in ("consolidado", "", None):
        raise ValueError("El consolidado no se edita: elegí un banco, la caja o la cartera.")
    sub = sub or ""
    if sub in ("Rotros", "Rajuste"):
        raise ValueError("Esa fila es un total: editá el concepto o un sub-concepto con nombre.")
    r = q("SELECT importe,nota FROM directo_ediciones2 WHERE entidad=? AND fecha=? AND concepto=? AND sub=?", (entidad, fecha, concepto, sub), uno=True)
    antes = {"importe": r[0], "nota": r[1]} if r else None
    if importe is not None:     # el importe es lo que se quiere ver en la celda: lo que ya movieron las reasignaciones se descuenta
        cond, args = ("", (entidad, fecha, concepto)) if sub == "" else (" AND sub=?", (entidad, fecha, concepto, sub))
        importe = float(importe) - (q("SELECT SUM(importe) FROM directo_ajustes WHERE entidad=? AND fecha=? AND concepto=?" + cond, args, uno=True)[0] or 0.0)
    if importe is None:
        q("DELETE FROM directo_ediciones2 WHERE entidad=? AND fecha=? AND concepto=? AND sub=?", (entidad, fecha, concepto, sub))
        despues = None
    else:
        q("INSERT OR REPLACE INTO directo_ediciones2 VALUES(?,?,?,?,?,?,?,?)", (entidad, fecha, concepto, sub, float(importe), nota or "", usuario, S._ahora()))
        despues = {"importe": float(importe), "nota": nota or ""}
    S.historial(usuario, "directo", f"{entidad}|{fecha}|{concepto}|{sub}", antes, despues, nota or "")
    return antes


def cambios(hoy=None):
    """Ediciones vigentes (de hoy en adelante), por cuenta: cuántas hay y entre qué fechas."""
    hoy = hoy or dt.date.today()
    _migrar_ediciones()
    out = {e: {"n": n, "desde": a, "hasta": b, "ajustes": 0} for e, n, a, b in
           q("SELECT entidad, COUNT(*), MIN(fecha), MAX(fecha) FROM directo_ediciones2 WHERE fecha>=? GROUP BY entidad", (hoy.isoformat(),))}
    for e, n, a, b in q("SELECT entidad, COUNT(DISTINCT grupo), MIN(fecha), MAX(fecha) FROM directo_ajustes WHERE fecha>=? GROUP BY entidad", (hoy.isoformat(),)):
        x = out.setdefault(e, {"n": 0, "desde": a, "hasta": b, "ajustes": 0})
        x["n"] += n
        x["ajustes"] = n
        x["desde"], x["hasta"] = min(x["desde"], a), max(x["hasta"], b)
    return out


def restablecer(usuario, entidad=None, desde=None, hasta=None, hoy=None):
    """Borra las ediciones hacia adelante y vuelve a lo que estima el sistema. entidad=None: todas las cuentas;
    desde/hasta: sólo ese período (nunca antes de hoy). Lo pasado no se toca (viene del sistema)."""
    hoy = hoy or dt.date.today()
    ini = max(hoy, _d(desde)) if desde else hoy
    sql, args = "FROM directo_ediciones2 WHERE fecha>=?", [ini.isoformat()]
    if hasta:
        sql += " AND fecha<=?"
        args.append(_d(hasta).isoformat())
    if entidad and entidad != "consolidado":
        sql += " AND entidad=?"
        args.append(entidad)
    filas = q("SELECT entidad,fecha,concepto,sub,importe,nota " + sql, tuple(args))
    q("DELETE " + sql, tuple(args))
    grupos = [g for (g,) in q("SELECT DISTINCT grupo " + sql.replace("directo_ediciones2", "directo_ajustes"), tuple(args))]
    for g in grupos:
        quitar_ajuste(g, usuario, motivo="Restablecer lo proyectado por el sistema")
    if filas:
        S.historial(usuario, "directo", f"restablecer|{entidad or 'todas'}|{ini.isoformat()}|{hasta or ''}",
                    [{"entidad": e, "fecha": f, "concepto": c, "sub": sb, "importe": i, "nota": n} for e, f, c, sb, i, n in filas], None,
                    f"Restablecer lo proyectado por el sistema ({len(filas)} cambios)")
    return len(filas) + len(grupos)


# ------------------------------------------------------------------ reasignaciones y movimientos (deltas que se suman a lo proyectado)
#   Un ajuste es un grupo de renglones que se suman a las celdas: reasignar un pago a otro día, a otra cuenta o a otro medio
#   (sale de una celda y entra en otra), una transferencia entre bancos propios, una colocación. Se deshace el grupo entero.
TIPOS_AJUSTE = {"reasignar": "Reasignado", "reprogramar": "Reprogramado", "transferencia": "Transferencia entre cuentas propias",
                "colocacion": "Colocación del excedente", "rescate": "Rescate de inversiones"}


def ajustes(desde, hasta):
    out = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(list))))
    for g, tipo, e, f, c, sub, imp, nota, u, t, ref in q("SELECT grupo,tipo,entidad,fecha,concepto,sub,importe,nota,usuario,t,ref FROM directo_ajustes "
                                                          "WHERE fecha>=? AND fecha<=? ORDER BY id", (_d(desde).isoformat(), _d(hasta).isoformat())):
        out[e][c][sub or ""][f].append({"grupo": g, "tipo": tipo, "importe": imp, "nota": nota, "usuario": u, "t": t, "ref": ref})
    return out


def ajustar(filas, tipo, nota, usuario, ref=None, hoy=None):
    """Graba un grupo de renglones [(entidad, fecha, concepto, sub, importe usd)] que se suman a lo proyectado. Sólo hacia adelante,
    en cuentas (no en el consolidado). Devuelve el número de grupo."""
    import uuid
    hoy = hoy or dt.date.today()
    if tipo not in TIPOS_AJUSTE:
        raise ValueError("Tipo de ajuste desconocido.")
    ids = {e["id"] for e in entidades()}
    limpias = []
    for e, f, c, sub, imp in filas:
        f = _d(f).isoformat()
        if _d(f) < hoy:
            raise ValueError(f"El {f} ya pasó: lo pasado viene del sistema y no se mueve.")
        if e not in ids:
            raise ValueError("Elegí un banco, la caja o la cartera (el consolidado no se edita).")
        if c not in CONCEPTO:
            raise ValueError("Concepto desconocido.")
        if (sub or "") in ("Rotros", "Rajuste", ""):
            raise ValueError("Elegí una cuenta con nombre (abrí el concepto): «Otros» y el total no se mueven.")
        if abs(float(imp)) >= 0.005:
            limpias.append((e, f, c, sub, round(float(imp), 2)))
    if not limpias:
        raise ValueError("No hay nada que mover.")
    g = uuid.uuid4().hex[:10]
    t = S._ahora()
    _muchos("INSERT INTO directo_ajustes(grupo,tipo,entidad,fecha,concepto,sub,importe,nota,usuario,t,ref) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            [(g, tipo, e, f, c, sub, imp, nota or "", usuario, t, ref) for e, f, c, sub, imp in limpias])
    S.historial(usuario, "directo", f"ajuste|{g}|{tipo}", None, [{"entidad": e, "fecha": f, "concepto": c, "sub": sub, "importe": imp} for e, f, c, sub, imp in limpias],
                nota or TIPOS_AJUSTE[tipo])
    return g


def reasignar(entidad, fecha, concepto, sub, importe, a_entidad=None, a_fecha=None, a_concepto=None, a_sub=None, nota="", usuario="", hoy=None):
    """Pasa `importe` (con el signo de la celda: negativo si es un pago) de una celda a otro día, otra cuenta, otro medio u otra
    cuenta contable o tercero. Lo que no se dice queda igual."""
    a_entidad, a_fecha = a_entidad or entidad, a_fecha or fecha
    a_concepto, a_sub = a_concepto or concepto, a_sub or sub
    if (a_entidad, _d(a_fecha), a_concepto, a_sub) == (entidad, _d(fecha), concepto, sub):
        raise ValueError("El destino es la misma celda: cambiá el día, la cuenta o el medio.")
    importe = float(importe or 0)
    tipo = "reprogramar" if (a_entidad, a_concepto, a_sub) == (entidad, concepto, sub) else "reasignar"
    return ajustar([(entidad, fecha, concepto, sub, -importe), (a_entidad, a_fecha, a_concepto, a_sub, importe)], tipo, nota, usuario, hoy=hoy)


def quitar_ajuste(grupo, usuario, motivo=""):
    filas = q("SELECT tipo,entidad,fecha,concepto,sub,importe,nota FROM directo_ajustes WHERE grupo=?", (grupo,))
    if not filas:
        return 0
    q("DELETE FROM directo_ajustes WHERE grupo=?", (grupo,))
    S.historial(usuario, "directo", f"ajuste|{grupo}|quitar", [{"tipo": t, "entidad": e, "fecha": f, "concepto": c, "sub": sb, "importe": i, "nota": n}
                                                               for t, e, f, c, sb, i, n in filas], None, motivo or "Deshacer")
    return len(filas)


# ------------------------------------------------------------------ armado del período
def _proyeccion_cacheada(ents, futuros, hoy, tc, res):
    clave = (res.get("fecha"), S._version["n"], (res.get("modelo_cobranza") or {}).get("generado"), hoy.isoformat(), futuros[0].isoformat(), futuros[-1].isoformat(), estado()["hasta"])
    if _cache["proy"] and _cache["proy"][0] == clave:
        return _cache["proy"][1]
    r = proyectar(ents, futuros, hoy, tc, res)
    _cache["proy"] = (clave, r)
    return r


def periodo(desde, hasta, hoy=None, ent="consolidado", con_cartera=True, crudo=False):
    """Arma el cash flow de un período. Para la entidad elegida (o el consolidado) devuelve conceptos y sub-conceptos;
    para todas, el saldo diario (para el selector y el gráfico). `crudo`: devuelve las series por cuenta sin armar la vista
    (lo usa el plan de caja)."""
    hoy = hoy or dt.date.today()
    desde, hasta = _d(desde), _d(hasta)
    if (hasta - desde).days > 70:
        hasta = desde + dt.timedelta(days=70)
    ents = entidades()
    if not ents:
        return {"vacio": True, "mensaje": "Todavía no hay historia del cash flow directo: tocá «Releer lo real»."}
    dias = [desde + dt.timedelta(days=i) for i in range((hasta - desde).days + 1)]
    fechas = [d.isoformat() for d in dias]
    idx = {f: i for i, f in enumerate(fechas)}
    n = len(dias)
    futuros = [d for d in dias if d >= hoy]
    res = S.proyeccion()
    P0 = S.parametros()
    tc = float((res or {}).get("tc") or P0.get("tc") or 1)
    nom = _nombres()
    val = _valor(tc, nom.get("plan", {}))
    real, saldo_ini = _real(ents, desde, hasta, hoy, val)
    proy, memo, _vals, ritmos, _ops = _proyeccion_cacheada(ents, futuros, hoy, tc, res) if (futuros and res) else ({}, {}, [], {}, {})
    eds = ediciones(desde, hasta)
    ajs = ajustes(desde, hasta)
    fer = set(P0.get("feriados") or calculo.FERIADOS_BASE)

    # --- sub-conceptos por entidad: real (pasado) + proyección (futuro) + ediciones (futuro)
    todo = {}
    for e in ents:
        eid = e["id"]
        conc = {}
        for c in CONCEPTO:
            subs = defaultdict(lambda: [0.0] * n)
            for sub, serie in real.get(eid, {}).get(c, {}).items():
                for f, v in serie.items():
                    subs[sub][idx[f]] += v
            for sub, serie in proy.get(eid, {}).get(c, {}).items():
                for f, v in serie.items():
                    if f in idx:
                        subs[sub][idx[f]] += v
            ed = eds.get(eid, {}).get(c, {})
            editados = {}
            for sub, porf in ed.items():
                if sub == "":
                    continue
                for f, x in porf.items():
                    subs[sub][idx[f]] = float(x["importe"])
                    editados[f"{sub}|{f}"] = x
            for f, x in ed.get("", {}).items():       # el total del concepto se fija a mano: la diferencia va a «Ajuste manual»
                i = idx[f]
                actual = sum(v[i] for k, v in subs.items() if k != "Rajuste")
                subs["Rajuste"][i] = float(x["importe"]) - actual
                editados[f"|{f}"] = x
            ajustados = {}
            for sub, porf in ajs.get(eid, {}).get(c, {}).items():     # reasignaciones y movimientos: se suman
                for f, lista in porf.items():
                    if f in idx:
                        subs[sub][idx[f]] += sum(x["importe"] for x in lista)
                        ajustados[f"{sub}|{f}"] = lista
            if subs or editados or ajustados:
                conc[c] = {"subs": dict(subs), "editados": editados, "ajustados": ajustados}
        tot = [sum(sum(s[i] for s in d["subs"].values()) for d in conc.values()) for i in range(n)]
        ini = saldo_ini.get(eid, 0.0)
        saldo, s = [], ini
        for i in range(n):
            s += tot[i]
            saldo.append(round(s, 2))
        todo[eid] = {"conceptos": conc, "saldo_inicial": round(ini, 2), "saldo": saldo}
    if crudo:
        return {"vacio": False, "todo": todo, "fechas": fechas, "entidades": ents, "nom": nom, "tc": tc, "foto": (res or {}).get("fecha"),
                "chp_a_conciliar": round(sum(memo.get("chp_a_conciliar", {}).values()), 2),
                "habil": [d.weekday() < 5 and d.isoformat() not in fer for d in dias]}

    # --- la vista pedida
    if ent != "consolidado" and ent in todo:
        incluidas = [ent]
        grupo_de = {c: CONCEPTO[c]["grupo"] for c in CONCEPTO}
    else:
        ent = "consolidado"
        incluidas = [e["id"] for e in ents if con_cartera or e["id"] != "cartera"]
        grupo_de = {c: (CONCEPTO[c]["grupo_cons"] if con_cartera else CONCEPTO[c]["grupo"]) for c in CONCEPTO}
    filas, subfilas, editado, ajustado = {}, {}, {}, {}
    for c in CONCEPTO:
        acc = defaultdict(lambda: [0.0] * n)
        for eid in incluidas:
            d = todo[eid]["conceptos"].get(c)
            if not d:
                continue
            for sub, v in d["subs"].items():
                a = acc[sub]
                for i in range(n):
                    a[i] += v[i]
            if len(incluidas) == 1:
                editado.update({f"{c}|{k}": x for k, x in d["editados"].items()})
            for k, x in d.get("ajustados", {}).items():
                ajustado.setdefault(f"{c}|{k}", []).extend(x)
        total = [round(sum(v[i] for v in acc.values()), 2) for i in range(n)]
        if not any(abs(x) > 0.5 for x in total) and not any(k.startswith(c + "|") for k in editado) and not any(k.startswith(c + "|") for k in ajustado):
            continue
        filas[c] = total
        # el mismo tercero puede venir con dos claves (id del sistema y nombre de la partida): se juntan por nombre
        por_nombre = {}
        for k, v in sorted(acc.items(), key=lambda kv: (not kv[0][:1] in "CPKEA", -sum(abs(x) for x in kv[1]))):
            nm = nombre_sub(k, nom).strip().lower()
            if nm in por_nombre:
                a = por_nombre[nm][1]
                for i in range(n):
                    a[i] += v[i]
            else:
                por_nombre[nm] = (k, list(v))
        acc = dict(por_nombre.values())
        orden = sorted(acc.items(), key=lambda kv: -sum(abs(x) for x in kv[1]))
        lista = [{"k": k, "n": nombre_sub(k, nom), "v": [round(x, 2) for x in v]} for k, v in orden[:MAX_SUBS] if any(abs(x) > 0.5 for x in v)]
        resto = orden[MAX_SUBS:]
        if resto:
            lista.append({"k": "Rotros", "n": f"Otros ({len(resto)})", "v": [round(sum(v[i] for _, v in resto), 2) for i in range(n)]})
        subfilas[c] = lista
    saldo_ini_vista = sum(todo[e]["saldo_inicial"] for e in incluidas)
    saldo, s = [], saldo_ini_vista
    for i in range(n):
        s += sum(filas[c][i] for c in filas)
        saldo.append(round(s, 2))

    # --- efectivo por sucursal (con la caja elegida)
    por_sucursal = []
    if ent == "caja":
        suc = defaultdict(lambda: [0.0] * n)
        for f, s_, cod, ars, usd in q("SELECT fecha,suc,cod,SUM(ars),SUM(usd) FROM directo_real3 WHERE fecha>=? AND fecha<=? AND fecha<? AND cod LIKE '1.1.01.01.001%' "
                                      "AND fam NOT IN ('INT','VALT','VALR','VALC') GROUP BY fecha,suc,cod", (desde.isoformat(), hasta.isoformat(), hoy.isoformat())):
            suc[str(s_)][idx[f]] += val(cod, ars, usd)
        for k, v in memo.items():
            if k.startswith("suc:"):
                for f, x in v.items():
                    if f in idx:
                        suc[k[4:]][idx[f]] += x
        sucs = nom.get("sucursales", {})
        por_sucursal = sorted([{"id": k, "nombre": sucs.get(k) or ("Central" if k == "0" else "Sucursal " + k), "valores": [round(x, 2) for x in v]}
                               for k, v in suc.items() if any(abs(x) > 0.5 for x in v)], key=lambda r: -sum(abs(x) for x in r["valores"]))

    return {"vacio": False, "desde": fechas[0], "hasta": fechas[-1], "hoy": hoy.isoformat(), "fechas": fechas,
            "habil": [d.weekday() < 5 and d.isoformat() not in fer for d in dias],
            "conceptos": [{"id": c[0], "n": c[1], "grupo": grupo_de[c[0]], "abre": c[4], "cheques": c[0] in CHEQUES, "familia": FAMILIA_DE[c[0]]} for c in CONCEPTOS],
            "familias": [{"id": x[0], "n": x[1], "rubro": x[2]} for x in FAMILIAS], "rubros": [{"id": r, "n": nm} for r, nm in RUBROS],
            "grupos": GRUPOS, "entidades": ents, "ent": ent, "con_cartera": con_cartera,
            "saldos": {eid: {"saldo_inicial": t["saldo_inicial"], "saldo": t["saldo"]} for eid, t in todo.items()},
            "vista": {"saldo_inicial": round(saldo_ini_vista, 2), "saldo": saldo, "filas": filas, "subs": subfilas, "editado": editado, "ajustado": ajustado,
                      "memo": {m: [round(memo.get(m, {}).get(f, 0.0), 2) for f in fechas] for m in ("memo_nocaja_cob", "memo_nocaja_pag")}},
            "por_sucursal": por_sucursal, "directo": estado(), "cambios": cambios(hoy), "demo": bool(N.CFG["demo"]), "tc": tc, "foto": (res or {}).get("fecha"),
            "ritmos": {k: {"promedio": round(v["promedio"], 2)} for k, v in ritmos.items()}}


# ------------------------------------------------------------------ nivel 3: los cheques de una celda
def cheques(fecha, concepto, ent="consolidado", sub=None, hoy=None):
    hoy = hoy or dt.date.today()
    ev = CHEQUES.get(concepto)
    if not ev:
        return {"cheques": [], "n": 0, "total": 0, "mensaje": "Este concepto no tiene cheques."}
    nom = _nombres()
    res = S.proyeccion()
    tc = float((res or {}).get("tc") or 1)
    out = []
    if _d(fecha) < hoy:
        fps = {"rec_cheques": ("CH3",), "rec_tarjetas": ("TAR",), "acr_cheques": ("CH3",), "acr_tarjetas": ("TAR",)}.get(concepto, ("CH3", "TAR", "CHE"))
        marks = ",".join("?" * len(fps))
        ids = {e["id"] for e in entidades()}
        mapa = _mapa_entidad([{"id": i} for i in ids])
        for f, e, fp, nro, echeq, cli, prv, cod, vence, ars, usd in q(f"SELECT * FROM directo_valores WHERE fecha=? AND ev=? AND fp IN ({marks})", (fecha, ev, *fps)):
            if ent not in ("consolidado", "cartera") and ev in ("dep", "chp") and mapa(cod) != ent:
                continue
            if sub and sub.startswith("C") and cli != sub[1:]:
                continue
            if sub and sub.startswith("P") and prv != sub[1:]:
                continue
            out.append({"nro": nro, "fp": fp, "echeq": bool(echeq), "cliente": nombre_sub("C" + cli, nom) if cli not in ("", "0") else "",
                        "proveedor": nombre_sub("P" + prv, nom) if prv not in ("", "0") else "", "banco": (nom.get("plan", {}).get(cod, cod) or "").title() if cod else "",
                        "vence": vence, "usd": round((ars or 0) / tc, 2) if ars else round(usd or 0, 2), "estimado": False})
    else:
        lista = _cache["proy"][1][2] if _cache["proy"] else []
        for x in lista:
            if x["f"] != fecha or x["ev"] != ev:
                continue
            if concepto in ("rec_tarjetas", "acr_tarjetas") and x.get("fp") != "TAR":
                continue
            if concepto in ("rec_cheques", "acr_cheques") and x.get("fp") == "TAR":
                continue
            cuota = 1.0
            if ent not in ("consolidado", "cartera") and x.get("bancos"):
                cuota = x["bancos"].get(ent, 0.0)
                if cuota <= 0:
                    continue
            if sub and sub.startswith("C") and str(x.get("cli")) != sub[1:]:
                continue
            if sub and sub.startswith("P") and str(x.get("prv")) != sub[1:]:
                continue
            out.append({"nro": x.get("nro") or "", "fp": x.get("fp"), "cliente": nombre_sub("C" + str(x["cli"]), nom) if x.get("cli") else "",
                        "proveedor": nombre_sub("P" + str(x["prv"]), nom) if x.get("prv") else (x.get("quien") or ""),
                        "banco": "", "vence": x.get("vence"), "usd": round(x["usd"] * cuota * (-1 if ev in ("end", "chp") and x["usd"] > 0 else 1), 2),
                        "estimado": bool(x.get("est"))})
    out.sort(key=lambda z: -abs(z["usd"] or 0))
    return {"cheques": out[:400], "total": round(sum(z["usd"] or 0 for z in out), 2), "n": len(out)}


# ------------------------------------------------------------------ nivel operación: de qué comprobantes o partidas sale una celda
_memo_ops = {}


def _ops_reales(fecha):
    """Los asientos de un día que mueven las cuentas propias, repartidos como en `directo_real` (mismas CTE, misma cuenta del
    renglón), pero sin sumar: uno por asiento, con su comprobante. Se lee del ERP cuando se abre la celda."""
    clave = (fecha, estado()["hasta"])
    if clave in _memo_ops:
        return _memo_ops[clave]
    import db
    from . import fuentes
    sql = fuentes.leer_consultas()["directo_real"].replace("{desde}", fecha).replace("{hasta}", fecha)
    cte = sql[:sql.rindex("\nSELECT ")]
    peso = "(ot.w - CASE WHEN (ot.fam='INT' OR ot.fam LIKE 'VAL%') AND ot.cta=cbl.cod THEN cbl.w ELSE 0 END) / (tot.tw - cbl.w)"
    subx = "CASE WHEN ot.fam LIKE 'VAL%' THEN ter.t WHEN ot.cta<>'' THEN CONCAT('A',ot.cta) ELSE ter.t END"
    final = f"""
SELECT cbl.ida, cbl.cod, ot.fam, {subx} sub, a.NroAsiento nro_as, a.Tipo_Cbte tcb, a.Suc_Cbte scb, a.Letra_Cbte lcb, a.NroCbte ncb,
       a.Concepto txt, ROUND(SUM(cbl.n * {peso}),2) ars, ROUND(SUM(cbl.nu * {peso}),2) usd
FROM cbl JOIN ot ON ot.ida=cbl.ida JOIN tot ON tot.ida=cbl.ida JOIN ter ON ter.ida=cbl.ida JOIN asientos a ON a.Id=cbl.ida
WHERE tot.tw - cbl.w > 0 AND (ot.w - CASE WHEN (ot.fam='INT' OR ot.fam LIKE 'VAL%') AND ot.cta=cbl.cod THEN cbl.w ELSE 0 END) > 0
GROUP BY cbl.ida, cbl.cod, ot.fam, {subx}, a.NroAsiento, a.Tipo_Cbte, a.Suc_Cbte, a.Letra_Cbte, a.NroCbte, a.Concepto"""
    with db.Sesion() as ses:
        filas = ses.filas(cte + final)
    if len(_memo_ops) > 60:
        _memo_ops.clear()
    _memo_ops[clave] = filas
    return filas


def _comprobante(tcb, scb, lcb, ncb):
    tcb = str(tcb or "").strip()
    try:
        ncb, scb = int(ncb or 0), int(scb or 0)
    except (TypeError, ValueError):
        return tcb
    if not ncb:
        return tcb
    return f"{tcb} {str(lcb or '').strip()} {scb:04d}-{ncb:08d}".replace("  ", " ")


def operaciones(fecha, concepto, ent="consolidado", sub=None, con_cartera=True, desde=None, hasta=None, hoy=None):
    """Las operaciones de una celda (concepto o cuenta, un día, una cuenta propia o el consolidado). Días pasados: los asientos del
    ERP con su comprobante (suman la celda). Días futuros: las partidas de la foto y las reglas de la proyección de las que sale,
    las ediciones a mano y las reasignaciones. `desde`/`hasta`: el período que se está viendo (la proyección depende de él)."""
    hoy = hoy or dt.date.today()
    fecha = _d(fecha).isoformat()
    if concepto not in CONCEPTO:
        raise ValueError("Concepto desconocido.")
    ents = entidades()
    nom = _nombres()
    nombre_ent = {e["id"]: e["nombre"] for e in ents}
    tipos = {e["id"]: e["tipo"] for e in ents}
    incl = {ent} if ent not in ("consolidado", "", None) else {e["id"] for e in ents if con_cartera or e["id"] != "cartera"}
    quiero = nombre_sub(sub, nom).strip().lower() if sub and sub not in ("Rotros",) else None
    coincide = lambda k: quiero is None or nombre_sub(k, nom).strip().lower() == quiero  # noqa: E731  (las cuentas se juntan por nombre)
    res = S.proyeccion()
    tc = float((res or {}).get("tc") or S.parametros().get("tc") or 1)
    out = []
    if _d(fecha) < hoy:
        if N.CFG["demo"]:
            return {"operaciones": [], "n": 0, "total": 0, "mensaje": "En el modo demo no hay comprobantes del sistema."}
        val = _valor(tc, nom.get("plan", {}))
        mapa = _mapa_entidad(ents)
        eq = None
        for x in _ops_reales(fecha):
            e = mapa(x["cod"])
            if e not in incl:
                continue
            k = str(x["sub"] or "")
            if k.startswith("Q"):
                eq = eq if eq is not None else _echeq_cliente()
                k = ("C" + eq[k[1:]]) if k[1:] in eq else "TCOBRANZA SIN ESPECIFICAR"
            v = val(x["cod"], x["ars"], x["usd"])
            if abs(v) < 0.005 or concepto_real(tipos[e], x["cod"], x["fam"], k, v) != concepto or not coincide(k):
                continue
            out.append({"tipo": "real", "entidad": nombre_ent.get(e, e), "cuenta": nombre_sub(k, nom), "comprobante": _comprobante(x["tcb"], x["scb"], x["lcb"], x["ncb"]),
                        "asiento": x["nro_as"], "texto": str(x["txt"] or "").strip()[:120], "usd": round(v, 2)})
    else:
        ini, fin = max(_d(desde or hoy), hoy), _d(hasta or (hoy + dt.timedelta(days=27)))
        futuros = [ini + dt.timedelta(days=i) for i in range((fin - ini).days + 1)]
        if res and futuros and _d(fecha) <= fin:
            ops = _proyeccion_cacheada(ents, futuros, hoy, tc, res)[4]
            for (e, c, k, f), por in ops.items():
                if f != fecha or c != concepto or e not in incl or not coincide(k):
                    continue
                for desc, v in por.items():
                    if abs(v) >= 0.5:
                        out.append({"tipo": "proyectado", "entidad": nombre_ent.get(e, e), "cuenta": nombre_sub(k, nom), "comprobante": "", "texto": desc,
                                    "usd": round(v, 2), "_c": (e, k)})
        delta = defaultdict(float)          # lo que mueven las reasignaciones, por (cuenta propia, sub)
        for e, porc in ajustes(fecha, fecha).items():
            if e not in incl:
                continue
            for k, porf in porc.get(concepto, {}).items():
                for x in porf.get(fecha, []):
                    delta[(e, k)] += float(x["importe"])
                    if coincide(k):
                        out.append({"tipo": "ajuste", "entidad": nombre_ent.get(e, e), "cuenta": nombre_sub(k, nom), "comprobante": TIPOS_AJUSTE.get(x["tipo"], x["tipo"]),
                                    "texto": (f"{x['usuario']}" + (f": {x['nota']}" if x.get("nota") else "") + (f" · propuesta {x['ref']}" if x.get("ref") else "")),
                                    "usd": round(float(x["importe"]), 2), "grupo": x["grupo"], "_c": (e, k)})
        tapadas = set()                     # celdas fijadas a mano: valen lo que dice la edición (ya con las reasignaciones)
        for e, porc in ediciones(_d(fecha), _d(fecha)).items():
            if e not in incl:
                continue
            for k, porf in porc.get(concepto, {}).items():
                x = porf.get(fecha)
                if x and (k == "" or coincide(k)):
                    d_ = sum(v for (e2, k2), v in delta.items() if e2 == e and (k == "" or k2 == k))
                    tapadas |= {(e, None)} if k == "" else {(e, k)}
                    out.append({"tipo": "edicion", "entidad": nombre_ent.get(e, e), "cuenta": nombre_sub(k, nom) if k else "Total del concepto",
                                "comprobante": "", "texto": f"Editado a mano por {x['usuario']}" + (f": {x['nota']}" if x.get("nota") else "") +
                                " · reemplaza a lo proyectado", "usd": round(float(x["importe"]) + d_, 2)})
    for z in out:
        c_ = z.pop("_c", None)
        if c_ and z["tipo"] != "edicion" and (c_ in tapadas or (c_[0], None) in tapadas):
            z["dentro"] = True              # ya está dentro del valor editado: se muestra, no se suma
    out.sort(key=lambda z: (z["tipo"] != "edicion", -abs(z["usd"] or 0)))
    total = sum(z["usd"] for z in out if not z.get("dentro"))
    return {"operaciones": out[:500], "n": len(out), "total": round(total, 2), "real": _d(fecha) < hoy}
