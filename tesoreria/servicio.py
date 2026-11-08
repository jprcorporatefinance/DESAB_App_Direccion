"""Tesorería · servicio: almacén SQLite del módulo, foto del día, proyección, sucursales y resumen.

Portado de DESAB_cashflow_app/servidor.py (sin la parte HTTP, que está en rutas.py). Todo lo que la gente edita
(ajustes a partidas, partidas a mano, reglas, parámetros) va al SQLite del módulo (N.sqlite("tesoreria")) con
historial de cada cambio: quién, cuándo, antes, después y motivo. La base del ERP sólo se lee.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import sqlite3
import threading
import time
import traceback
from collections import defaultdict

import nucleo as N

from . import calculo, cobranza_modelo

MODULO = "tesoreria"
_lock = threading.RLock()
ESQUEMA = """
CREATE TABLE IF NOT EXISTS fotos(fecha TEXT PRIMARY KEY, data TEXT, t TEXT, usuario TEXT);
CREATE TABLE IF NOT EXISTS ajustes(key TEXT PRIMARY KEY, data TEXT, t TEXT, usuario TEXT);
CREATE TABLE IF NOT EXISTS manuales(id TEXT PRIMARY KEY, data TEXT, t TEXT, usuario TEXT);
CREATE TABLE IF NOT EXISTS reglas(id TEXT PRIMARY KEY, data TEXT, t TEXT, usuario TEXT);
CREATE TABLE IF NOT EXISTS parametros(k TEXT PRIMARY KEY, v TEXT, t TEXT, usuario TEXT);
CREATE TABLE IF NOT EXISTS historial(id INTEGER PRIMARY KEY AUTOINCREMENT, t TEXT, usuario TEXT, tipo TEXT,
                                     clave TEXT, antes TEXT, despues TEXT, motivo TEXT);
CREATE TABLE IF NOT EXISTS versiones(fecha TEXT PRIMARY KEY, t TEXT, resumen TEXT);
CREATE TABLE IF NOT EXISTS migracion(origen TEXT PRIMARY KEY, t TEXT, detalle TEXT);
CREATE TABLE IF NOT EXISTS resumen(sello TEXT PRIMARY KEY, t TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS caja_hist_fam(fecha TEXT, fam TEXT, neto_usd REAL, neto_ars REAL, t TEXT, PRIMARY KEY(fecha, fam));
"""
TABLAS = ("fotos", "ajustes", "manuales", "reglas", "parametros", "historial", "versiones")

# Caja mínima de la plataforma (reserva del plan de financiamiento, 4.4): 2,95 M USD. Si en Parámetros hay un
# colchón propio en pesos (colchon_minimo > 0) se usa ése; si no, colchon_minimo_usd × TC de la foto.
try:
    import config as _C
    CAJA_MINIMA_USD = float(_C.CAJA_MINIMA)
except Exception:  # pragma: no cover
    CAJA_MINIMA_USD = 2_950_000.0
# Planificador de caja: tasas de referencia (TNA, editables en Parámetros; son supuestos hasta que se carguen las vigentes),
# desde cuándo leer la historia diaria y escala del riesgo (1 = el riesgo medido en la historia, sin recortes).
PARAMETROS_EXTRA = {"colchon_minimo_usd": CAJA_MINIMA_USD, "tna_inversion": 0.30, "tna_financiamiento": 0.45,
                    "historia_desde": "2022-01-01", "escala_riesgo": 1.0, "anticipacion_dias_habiles": 2,
                    "directo_desde": "2024-07-01", "dias_tarjeta": 2, "cheques_pct_deposito": 0.16}

_version = {"n": 0}          # sube con cada cambio: invalida el cache de la proyección
_cache = {"clave": None, "res": None}
_estado = {"actualizando": False, "ultimo_error": None, "ultima": None, "migracion": None}


def _con():
    c = N.sqlite(MODULO)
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


def _ahora():
    return dt.datetime.now().isoformat(timespec="seconds")


def _tocar():
    _version["n"] += 1


def historial(usuario, tipo, clave, antes, despues, motivo=""):
    """Historial propio (con antes y después, para ver la historia de cada partida) y el común de la plataforma."""
    q("INSERT INTO historial(t,usuario,tipo,clave,antes,despues,motivo) VALUES(?,?,?,?,?,?,?)",
      (_ahora(), usuario, tipo, clave, json.dumps(antes, ensure_ascii=False, default=str) if antes is not None else None,
       json.dumps(despues, ensure_ascii=False, default=str) if despues is not None else None, motivo or ""))
    try:
        accion = {"ajuste": "ajuste de partida", "manual": "partida a mano", "regla": "regla recurrente",
                  "parametro": "parámetro", "actualizar": "foto del día"}.get(tipo, tipo)
        if despues is None and tipo != "actualizar":
            accion += " (baja)"
        N.historial(usuario, MODULO, accion, motivo or "", clave)
    except Exception:
        traceback.print_exc()


def _cargar(tabla, col="id"):
    return {r[0]: json.loads(r[1]) for r in q(f"SELECT {col}, data FROM {tabla}")}


def guardar(tabla, clave, data, usuario, tipo, motivo="", col="id"):
    """Alta/modificación/baja con historial. data=None borra."""
    with _lock:
        r = q(f"SELECT data FROM {tabla} WHERE {col}=?", (clave,), uno=True)
        antes = json.loads(r[0]) if r else None
        if data is None:
            q(f"DELETE FROM {tabla} WHERE {col}=?", (clave,))
        else:
            q(f"INSERT OR REPLACE INTO {tabla}({col},data,t,usuario) VALUES(?,?,?,?)",
              (clave, json.dumps(data, ensure_ascii=False, default=str), _ahora(), usuario))
        historial(usuario, tipo, clave, antes, data, motivo)
        _tocar()
    return antes


def parametros():
    P = {k: json.loads(v) for k, v in q("SELECT k, v FROM parametros")}
    out = {**calculo.PARAMETROS_BASE, **PARAMETROS_EXTRA, **P}
    # Tasas del BCRA (bcra.py) cuando no hay una propia cargada en Parámetros: financiarse = adelantos en cuenta
    # corriente a empresas (o documentos a sola firma); colocar = plazo fijo en pesos de personas jurídicas.
    if out.get("tasas_bcra", True) and not N.CFG.get("demo"):
        try:
            from . import bcra
            t = bcra.tasas(dt.date.today().isoformat())
            fin = t["adelantos"]["tna"] or t["documentos"]["tna"]
            if fin and "tna_financiamiento" not in P:
                out["tna_financiamiento"] = fin
            if t["plazo_fijo_pj"]["tna"] and "tna_inversion" not in P:
                out["tna_inversion"] = t["plazo_fijo_pj"]["tna"]
            out["_tasas_fuente"] = t
        except Exception:
            pass
    return out


def guardar_parametros(b: dict, usuario: str):
    motivo = b.pop("_motivo", "")
    cambios = 0
    validos = {**calculo.PARAMETROS_BASE, **PARAMETROS_EXTRA}
    for k, v in b.items():
        if k not in validos:
            continue
        r = q("SELECT v FROM parametros WHERE k=?", (k,), uno=True)
        antes = json.loads(r[0]) if r else validos.get(k)
        if antes == v:
            continue
        q("INSERT OR REPLACE INTO parametros(k,v,t,usuario) VALUES(?,?,?,?)", (k, json.dumps(v, ensure_ascii=False), _ahora(), usuario))
        historial(usuario, "parametro", k, antes, v, motivo)
        cambios += 1
    _tocar()
    return cambios


def ultima_foto():
    r = q("SELECT data FROM fotos ORDER BY fecha DESC LIMIT 1", uno=True)
    return json.loads(r[0]) if r else None


def foto_de(fecha):
    r = q("SELECT data FROM fotos WHERE fecha=?", (fecha,), uno=True)
    return json.loads(r[0]) if r else None


def fecha_ultima_foto():
    r = q("SELECT fecha, t FROM fotos ORDER BY fecha DESC LIMIT 1", uno=True)
    return r


# ------------------------------------------------------------------ migración del SQLite de la app de flujo de fondos
def _rutas_viejas():
    out = []
    if os.environ.get("DESAB_FLUJO_SQLITE"):
        out.append(pathlib.Path(os.environ["DESAB_FLUJO_SQLITE"]))
    out += [pathlib.Path.home() / "jpr" / "DESAB_extracciones" / "flujo" / "flujo_fondos.sqlite",
            pathlib.Path.home() / "DESAB_extracciones" / "flujo" / "flujo_fondos.sqlite",
            pathlib.Path(__file__).resolve().parents[2] / "DESAB_extracciones" / "flujo" / "flujo_fondos.sqlite",
            N.TRABAJO / "flujo_fondos.sqlite"]
    vistas, res = set(), []
    for p in out:
        try:
            k = str(p.resolve())
        except Exception:
            continue
        if k not in vistas and p.exists():
            vistas.add(k)
            res.append(p)
    return res


def migrar():
    """Copia fotos, ajustes, partidas a mano, reglas, parámetros, historial y versiones del SQLite de la app de flujo de
    fondos (8780) al almacén del módulo. No pisa lo que ya existe (INSERT OR IGNORE) y se hace una sola vez por archivo
    (queda anotado en la tabla migracion). El historial viejo se copia con su fecha, usuario y motivo."""
    informe = []
    for p in _rutas_viejas():
        clave = str(p.resolve())
        if q("SELECT 1 FROM migracion WHERE origen=?", (clave,), uno=True):
            continue
        try:
            v = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=10)
            tablas = {r[0] for r in v.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            cuenta = {}
            with _lock:
                c = _con()
                try:
                    for t in TABLAS:
                        if t not in tablas:
                            continue
                        filas = v.execute(f"SELECT * FROM {t}").fetchall()
                        if t == "historial":
                            filas = [r[1:] for r in filas]
                            c.executemany("INSERT INTO historial(t,usuario,tipo,clave,antes,despues,motivo) VALUES(?,?,?,?,?,?,?)",
                                          [r for r in filas if not c.execute("SELECT 1 FROM historial WHERE t=? AND usuario=? AND tipo=? AND clave IS ?",
                                                                             (r[0], r[1], r[2], r[3])).fetchone()])
                        elif filas:
                            ph = ",".join("?" * len(filas[0]))
                            c.executemany(f"INSERT OR IGNORE INTO {t} VALUES({ph})", filas)
                        cuenta[t] = len(filas)
                    det = json.dumps(cuenta, ensure_ascii=False)
                    c.execute("INSERT OR REPLACE INTO migracion VALUES(?,?,?)", (clave, _ahora(), det))
                    c.commit()
                finally:
                    c.close()
            v.close()
            informe.append({"origen": clave, "filas": cuenta})
            if any(cuenta.values()):
                N.historial("sistema", MODULO, "migración", f"Desde la app de flujo de fondos: {det}", clave)
            _tocar()
        except Exception as e:
            traceback.print_exc()
            informe.append({"origen": clave, "error": f"{type(e).__name__}: {e}"})
    _estado["migracion"] = informe or _estado.get("migracion")
    return informe


def migraciones():
    return [{"origen": r[0], "t": r[1], "filas": json.loads(r[2] or "{}")} for r in q("SELECT origen, t, detalle FROM migracion")]


# ------------------------------------------------------------------ reglas iniciales a partir del histórico contable
def reglas_iniciales(foto):
    """Una regla por cuenta contable, con el promedio mensual de los últimos meses cerrados y su reparto por sucursal."""
    h = foto.get("historico") or {}
    out = []
    for c in h.get("cuentas", []):
        des = c["des"].upper()
        base = {"concepto": {"sueldos": "sueldos", "impuestos": "impuestos", "gastos": "gastos_operativos"}[c["clase"]],
                "nombre": c["des"].capitalize(), "cuenta": c["cod"], "reparto": c.get("reparto"), "prob": 1.0, "activo": True,
                "base": f"promedio contable {', '.join(h.get('meses', []))}"}
        if c["clase"] == "gastos":
            out.append({**base, "id": "g_" + c["cod"], "tipo": "diaria", "importe": round(c["mensual"] / 21, 2)})
            continue
        if c["clase"] == "sueldos":
            dia = {"dia_habil": 4} if ("SUELDO" in des or "REMUNER" in des or "JORNAL" in des) else \
                  {"dia": 15} if "SINDIC" in des else {"dia": 10}
        else:
            dia = {"dia": 20} if "IVA" in des else {"dia": 15} if ("BRUTOS" in des or "IIBB" in des) else \
                  {"dia": 13} if "GANANC" in des else {"dia": 10} if ("SUSS" in des or "RETENC" in des or "PERCEP" in des) else {"dia": 18}
        out.append({**base, "id": ("s_" if c["clase"] == "sueldos" else "i_") + c["cod"], "tipo": "mensual",
                    "importe": c["mensual"], **dia})
        if c["clase"] == "sueldos" and dia.get("dia_habil"):
            out.append({**base, "id": "sac_" + c["cod"], "nombre": "Aguinaldo · " + c["des"].capitalize(), "tipo": "mensual",
                        "dia": 18, "meses": [6, 12], "importe": round(c["mensual"] / 2, 2), "base": "medio sueldo mensual"})
    if h.get("ventas_contado_diario"):
        out.append({"id": "contado", "concepto": "ventas_contado", "nombre": "Ventas de contado (promedio por día hábil)",
                    "importe": h["ventas_contado_diario"], "tipo": "diaria", "prob": 0.9, "activo": True})
    return out


# ------------------------------------------------------------------ actualizar (foto del día)
def actualizar(usuario="sistema"):
    from . import fuentes

    if _estado["actualizando"]:
        raise RuntimeError("Ya hay una actualización en curso.")
    _estado["actualizando"] = True
    t0 = time.time()
    try:
        if N.CFG["demo"]:
            from . import demo
            foto = demo.foto_demo()
            if not q("SELECT 1 FROM parametros LIMIT 1"):  # la demo arranca con línea para mostrar la necesidad
                q("INSERT INTO parametros(k,v,t,usuario) VALUES(?,?,?,?)", ("linea_credito", json.dumps(250_000_000.0), _ahora(), "demo"))
        else:
            foto = fuentes.foto_del_dia(parametros())
        if not N.CFG["demo"]:
            try:   # BCRA: series (TC de referencia y tasas) y Central de Deudores de quien entregó cada cheque
                from . import bcra
                b = bcra.actualizar([p.get("nid") for p in foto.get("partidas", []) if p.get("concepto") == "cheques_cartera"])
                foto["bcra"] = {"series": b["series"], "deudores": b["deudores"]}
                foto.setdefault("avisos", []).extend(b["avisos"][:5])
            except Exception as e:
                foto.setdefault("avisos", []).append(f"BCRA: {type(e).__name__}: {e}"[:200])
        foto["usuario"] = usuario
        foto["segundos"] = round(time.time() - t0, 1)
        q("INSERT OR REPLACE INTO fotos(fecha,data,t,usuario) VALUES(?,?,?,?)",
          (foto["fecha"], json.dumps(foto, ensure_ascii=False, default=str), _ahora(), usuario))
        _tocar()
        if not q("SELECT 1 FROM reglas LIMIT 1"):
            for rg in reglas_iniciales(foto):
                guardar("reglas", rg["id"], rg, "sistema", "regla", "Regla inicial desde el promedio contable")
        res = proyeccion(foto)
        q("INSERT OR REPLACE INTO versiones(fecha,t,resumen) VALUES(?,?,?)",
          (foto["fecha"], _ahora(), json.dumps(_resumen_version(res), ensure_ascii=False)))
        historial(usuario, "actualizar", foto["fecha"], None,
                  {"partidas": len(foto.get("partidas", [])), "segundos": foto["segundos"], "avisos": foto.get("avisos", [])},
                  "Foto del día tomada de la base")
        _estado.update(ultimo_error=None, ultima=_ahora())
        try:   # el día anterior queda cargado en la historia de caja (el planificador se calibra con eso)
            from . import historia
            h = historia.actualizar()
            if not h.get("ok"):
                foto.setdefault("avisos", []).append("Historia de caja: " + h.get("error", ""))
        except Exception:
            traceback.print_exc()
        try:   # lo real del cash flow directo (bancos y cajas por día) y las tablas de medios de pago
            from . import directo
            h = directo.actualizar()
            if not h.get("ok"):
                foto.setdefault("avisos", []).append("Cash flow directo: " + h.get("error", ""))
        except Exception:
            traceback.print_exc()
        try:
            resumen()   # queda guardado para Dirección y el cierre
        except Exception:
            traceback.print_exc()
        return foto
    except Exception as e:
        _estado["ultimo_error"] = f"{type(e).__name__}: {e}"
        traceback.print_exc()
        raise
    finally:
        _estado["actualizando"] = False


def _resumen_version(res):
    return {"dias": [{"fecha": d["fecha"], "saldo_final": round(d["saldo_final"], 2), "ingresos": round(d["ingresos"], 2),
                      "egresos": round(d["egresos"], 2)} for d in res["dias"]],
            "saldo_inicial": res["cierre"]["saldo_inicial"], "necesidad_maxima": res["necesidad_maxima"], "tc": res["tc"]}


def _parametros_calculo(foto):
    """Parámetros para el cálculo: el colchón en pesos sale del parámetro propio o de la caja mínima en USD × TC."""
    P = parametros()
    tc = float(foto.get("tc") or P.get("tc") or 1)
    if not float(P.get("colchon_minimo") or 0):
        P["colchon_minimo"] = float(P.get("colchon_minimo_usd") or 0) * tc
        P["_colchon_fuente"] = f"caja mínima de la plataforma ({float(P.get('colchon_minimo_usd') or 0) / 1e6:.2f} M USD × TC)"
    else:
        P["_colchon_fuente"] = "parámetro propio del módulo (pesos)"
    try:   # historia de pagos por proveedor, para el calendario de proveedores (calculo.PARAMETROS_BASE)
        from . import historia_pagos
        P["_historia_proveedores"] = historia_pagos.leer() or {}
    except Exception:
        P["_historia_proveedores"] = {}
    try:
        P["_ritmo_proveedores"] = _ritmo_proveedores(foto["fecha"])
    except Exception:
        P["_ritmo_proveedores"] = {}
    try:
        P["_ritmo_total_usd_mes"] = _ritmo_total(foto["fecha"])
    except Exception:
        P["_ritmo_total_usd_mes"] = 0.0
    return P


def _con_bcra(foto: dict) -> dict:
    """TC de la foto = mayorista de referencia del BCRA (A3500) de ese día; las cuentas en dólares del disponible se
    revalúan con ese TC. Cada cheque en cartera toma la probabilidad según la Central de Deudores de quien lo entregó
    (bcra.prob_cheque; sólo lo guardado, sin llamar a internet). Parámetros tc_fuente ('bcra' | 'erp') y cheques_bcra."""
    P = parametros()
    try:
        from . import bcra
    except Exception:
        return foto
    foto = dict(foto)
    if P.get("tc_fuente", "bcra") == "bcra":
        v, f = bcra.valor("tc_referencia", foto["fecha"])
        viejo = float(foto.get("tc") or 0)
        if v and viejo:
            foto["tc_erp"], foto["tc"], foto["tc_fuente"] = viejo, float(v), f"BCRA A3500 del {f}"
            foto["disponible"] = [dict(d, saldo=d["saldo"] * v / viejo) if d.get("moneda") == "USD" else d
                                  for d in foto.get("disponible", [])]
    if P.get("cheques_bcra", True):
        base = float(P.get("prob_cheques", 0.98))
        parts, n = [], 0
        for p in foto.get("partidas", []):
            if p.get("concepto") == "cheques_cartera" and p.get("nid"):
                info, _ = bcra._leer(f"deudor:{p['nid']}")
                pr, mot = bcra.prob_cheque(base, info)
                if pr != p.get("prob"):
                    p = dict(p, prob=pr, nota_bcra=mot)
                    n += pr < base
            parts.append(p)
        foto["partidas"] = parts
        foto["cheques_bcra_ajustados"] = n
    return foto


def _ritmo_total(hasta: str) -> float:
    """Promedio mensual pagado a proveedores en los 12 meses cerrados antes de `hasta` (USD): transferencias (familia PRO
    de caja_hist_fam) más cheques de terceros endosados. Los cheques propios van aparte (concepto cheques_propios)."""
    d = dt.date.fromisoformat(hasta[:10]).replace(day=1)
    desde = f"{d.year - 1}-{d.month:02d}-01"
    pro = q("SELECT COALESCE(SUM(neto_usd),0) FROM caja_hist_fam WHERE fam='PRO' AND fecha>=? AND fecha<?",
            (desde, d.isoformat()), uno=True)[0]
    end = q("SELECT COALESCE(SUM(usd),0) FROM directo_valores WHERE ev='end' AND fecha>=? AND fecha<?",
            (desde, d.isoformat()), uno=True)[0]
    return (-(pro or 0.0) + (end or 0.0)) / 12.0


def _ritmo_proveedores(hasta: str) -> dict:
    """Máximo pagado en un mes a cada proveedor en los 12 meses cerrados antes de `hasta` (USD): banco y cheques propios
    (directo_real3, familias PRO y CPR, sub P<proveedor>) más cheques de terceros endosados (directo_valores ev='end')."""
    import collections
    d = dt.date.fromisoformat(hasta[:10]).replace(day=1)
    a, m = d.year - 1, d.month
    desde = f"{a}-{m:02d}-01"
    pm = collections.defaultdict(collections.Counter)
    for f, sub, u in q("SELECT substr(fecha,1,7), sub, SUM(usd) FROM directo_real3 WHERE fam IN ('PRO','CPR') AND fecha>=? "
                       "AND fecha<? GROUP BY 1,2", (desde, d.isoformat())):
        if sub and sub[0] == "P":
            pm[sub[1:]][f] += -(u or 0.0)
    for f, prv, u in q("SELECT substr(fecha,1,7), prv, SUM(usd) FROM directo_valores WHERE ev='end' AND fecha>=? AND fecha<? "
                       "GROUP BY 1,2", (desde, d.isoformat())):
        pm[str(prv)][f] += u or 0.0
    return {k: max(v.values()) for k, v in pm.items() if v and max(v.values()) > 0}


def proyeccion(foto=None, usar_cache=True):
    es_ultima = foto is None
    if es_ultima:   # sin leer la foto entera: la clave es la fecha y la hora de grabación de la última foto
        clave = (tuple(fecha_ultima_foto() or ()), _version["n"], cobranza_modelo.version())
        if usar_cache and _cache["clave"] == clave:
            return _cache["res"]
    foto = foto or ultima_foto()
    if not foto:
        return None
    reglas = list(_cargar("reglas").values())
    manuales = list(_cargar("manuales").values())
    ajustes = _cargar("ajustes", "key")
    if not foto.get("demo"):
        foto = _con_bcra(foto)
    P = _parametros_calculo(foto)
    # IVA (07/11/2026): la regla de la cuenta 2.1.01.02.001.001 es el débito fiscal BRUTO (2,3 M USD/mes); lo que se paga es
    # débito − crédito − retenciones y percepciones sufridas. La caja pagó por impuestos 0,64 M/mes (prom. 12 m) contra
    # 0,73 de las demás reglas. Mientras no haya posición de IVA del ERP, esa regla queda fuera (parámetro iva_debito_bruto).
    if not P.get("iva_debito_bruto", False):
        reglas = [r for r in reglas if r.get("cuenta") != "2.1.01.02.001.001"]
    res = calculo.proyectar(foto, reglas, manuales, ajustes, P)
    vid = int(P.get("presupuesto_version", 5) or 0)
    if vid:   # operación nueva del presupuesto (presupuesto_nuevo.py): segunda pasada con la venta y la compra que faltan
        try:
            from . import presupuesto_nuevo
            extra, info = presupuesto_nuevo.partidas(res, vid, calculo.Calendario(P.get("feriados")))
            if extra:
                res = calculo.proyectar(dict(foto, partidas=list(foto.get("partidas", [])) + extra), reglas, manuales, ajustes, P)
            res["presupuesto_nuevo"] = info
        except Exception as e:
            res["presupuesto_nuevo"] = {"aplicado": False, "motivo": f"{type(e).__name__}: {e}"[:300]}
    else:
        res["presupuesto_nuevo"] = {"aplicado": False, "motivo": "apagada (presupuesto_version = 0)"}
    res["parametros"]["colchon_fuente"] = P["_colchon_fuente"]
    res["parametros"]["colchon_minimo_usd"] = P["colchon_minimo"] / (res["tc"] or 1)
    res["demo"] = bool(foto.get("demo"))
    res["foto"] = {k: foto.get(k) for k in ("fecha", "generada", "usuario", "segundos", "avisos", "demo", "tiempos")}
    res["disponible"] = foto.get("disponible", [])
    res["granos_a_recibir"] = foto.get("granos_a_recibir", [])
    for d in res["disponible"]:
        d.setdefault("sucursal", calculo.SUCURSAL_CENTRAL)
    res["capas"] = capas_de(foto)
    res["conciliacion"] = conciliacion(foto, res)
    res["reglas"] = reglas
    res["manuales"] = manuales
    if usar_cache and es_ultima:
        _cache.update(clave=clave, res=res)
    return res


CAPAS_N = {"CB": "Bancos y caja", "CH": "Cheques de terceros en cartera", "IN": "Comitentes e inversiones",
           "GC": "Granos a cobrar", "GP": "Granos a pagar a productores", "CP": "Cheques propios pendientes de débito"}


def capas_de(foto):
    """Cuentas de la posición del día por capa. Las fotos anteriores a la integración (o la demo) no traen `capas`:
    se arman con el disponible (CB e IN) y los saldos contables de la conciliación."""
    if foto.get("capas"):
        return foto["capas"]
    out = [{"capa": d.get("capa") or "CB", "cuenta": d.get("cuenta"), "nombre": d.get("nombre"), "saldo": d["saldo"],
            "moneda": d.get("moneda", "ARS"), "saldo_usd": d.get("saldo_usd"),
            "grupo": ("Bancos " + ("U$S" if d.get("moneda") == "USD" else "$")) if str(d.get("cuenta", "")).startswith("1.1.01.02")
            else ("Caja " + ("U$S" if d.get("moneda") == "USD" else "$")) if (d.get("capa") or "CB") == "CB" else CAPAS_N["IN"]}
           for d in foto.get("disponible", [])]
    por_rubro = {"cheques_cartera": "CH", "cheques_propios": "CP"}
    for s in foto.get("saldos", []):
        k = por_rubro.get(s.get("concepto"))
        if s.get("rubro", "").startswith("Granos a cobrar"):
            k = "GC"
        if s.get("rubro", "").startswith("Granos a pagar"):
            k = "GP"
        if k and abs(float(s.get("contable") or 0)) >= 1:
            out.append({"capa": k, "cuenta": s.get("cuentas"), "nombre": s.get("rubro"), "saldo": float(s["contable"]), "moneda": "ARS",
                        "saldo_usd": None, "grupo": CAPAS_N[k]})
    return out


def conciliacion(foto, res):
    """Saldo contable de cada rubro contra el detalle que usa el flujo, y el cierre del flujo."""
    filas = []
    for s in foto.get("saldos", []):
        dif = float(s.get("contable") or 0) - float(s.get("detalle") or 0)
        base = abs(float(s.get("contable") or 0)) or 1
        filas.append({**s, "diferencia": dif, "pct": dif / base,
                      "estado": "ok" if abs(dif) <= max(1000, base * 0.005) else ("revisar" if abs(dif) <= base * 0.03 else "diferencia")})
    c = res["cierre"]
    return {"rubros": filas, "cierre": c, "cierra": abs(c["diferencia"]) < 0.5}


# ------------------------------------------------------------------ sucursales
def por_sucursal(res):
    """Flujo propio de cada sucursal en el horizonte (mismo cálculo que la pestaña Sucursales de la app original):
    saldo propio = disponible asignado + flujo acumulado; lo que queda negativo en el peor día lo financia la central."""
    dias = res["dias"]
    n = len(dias)
    idx = {d["fecha"]: i for i, d in enumerate(dias)}
    nombres = res.get("sucursales") or {}
    S = {}

    def suc(k):
        if k not in S:
            S[k] = {"id": k, "nombre": nombres.get(k) or f"Sucursal {k}", "ing": 0.0, "egr": 0.0, "arr": [0.0] * n, "S0": 0.0,
                    "mes": defaultdict(float)}
        return S[k]
    for k in nombres:
        suc(str(k))
    for d in res.get("disponible", []):
        suc(str(d.get("sucursal") or "0"))["S0"] += float(d["saldo"])
    for p in res["partidas"]:
        s = suc(str(p.get("sucursal") or "0"))
        v = p["importe"] * p["prob"]
        ingreso = calculo.CONCEPTO[p["concepto"]]["signo"] > 0
        for f in p.get("cuotas") or (p["fecha"],):
            i = idx.get(f)
            if i is None:
                continue
            s["arr"][i] += v
            if ingreso:
                s["ing"] += v
            else:
                s["egr"] += v
            s["mes"][f[:7]] += v
    lista = [s for s in S.values() if s["ing"] or s["egr"] or s["S0"]]
    meses = sorted({d["fecha"][:7] for d in dias})
    for s in lista:
        acc, mn, dmin, serie = s["S0"], s["S0"], 0, []
        nec_mes = defaultdict(float)
        for i in range(n):
            acc += s["arr"][i]
            serie.append(acc)
            if acc < mn:
                mn, dmin = acc, i
            m = dias[i]["fecha"][:7]
            nec_mes[m] = max(nec_mes[m], -acc)
        s.update(serie=serie, neto=s["ing"] + s["egr"], minimo=mn, fecha_minimo=dias[dmin]["fecha"] if n else None,
                 necesidad=max(0.0, -mn), necesidad_mes=[max(0.0, nec_mes[m]) for m in meses], neto_mes=[s["mes"].get(m, 0.0) for m in meses])
        del s["arr"]
        s["mes"] = dict(s["mes"])
    lista.sort(key=lambda s: (s["id"] != "0", s["nombre"]))
    return {"meses": meses, "sucursales": lista, "fechas": [d["fecha"] for d in dias]}


# ------------------------------------------------------------------ resumen para Dirección y el cierre mensual
def _sello():
    """Identifica el estado: última foto (fecha y hora de grabación) + último cambio registrado en el historial."""
    f = fecha_ultima_foto()
    h = q("SELECT MAX(id) FROM historial", uno=True)
    try:
        from . import caja_causal as K
        cc = [(K.comportamiento() or {}).get("calculado"), K.parametros_guardados(), K.endosos()]
    except Exception:
        cc = None
    return json.dumps([list(f) if f else None, h[0] if h else None, cobranza_modelo.version(), cc], default=str)


def resumen() -> dict:
    """Resumen de la tesorería en USD (ver _resumen). Se guarda calculado: si no cambió la foto ni nada editado, se
    devuelve sin recalcular (milisegundos). Si cambió, se recalcula con la última foto (unos segundos, sin ir a la base)."""
    sello = _sello()
    r = q("SELECT data FROM resumen WHERE sello=?", (sello,), uno=True)
    if r:
        return json.loads(r[0])
    out = _resumen()
    if out.get("ok"):
        _con_causal(out)
        q("DELETE FROM resumen")
        q("INSERT OR REPLACE INTO resumen VALUES(?,?,?)", (sello, _ahora(), json.dumps(N.limpio(out), ensure_ascii=False)))
    return out


def _con_causal(out: dict):
    """07/11/2026: un solo número de caja. La proyección del resumen (Dirección, cierre) sale de «caja por causa»
    (caja_causal.py: saldo de bancos desde comprobantes y comportamiento real), no de la proyección v3."""
    try:
        from . import caja_causal as K
        r = K.calcular_memo()
        if r.get("vacio"):
            return
        fm = [d for d in r["dias"] if d[:7] == r["fecha"][:7]]
        out.update({
            "proyeccion_metodo": "caja por causa", "bancos": r["saldo_inicial"]["usado"],
            "saldo_minimo": r["minimo"]["usd"], "fecha_saldo_minimo": r["minimo"]["fecha"], "caja_minima": r["caja_minima"],
            "necesidad_financiamiento": r["faltante_max"], "dias_bajo_caja_minima": r["dias_bajo_minimo"],
            "saldo_final_horizonte": r["saldo"][r["dias"][-1]], "hasta": r["hasta"],
            "saldo_fin_de_mes": r["saldo"][fm[-1]] if fm else None,
            "notas": out.get("notas", "") + " Proyección: caja por causa (saldo de bancos; inversiones aparte).",
        })
    except Exception:
        traceback.print_exc()


def _resumen() -> dict:
    """Resumen rápido de la tesorería (USD): sale de la última foto guardada y no va a la base.

    Posición del día por capas (saldo del mayor): bancos y caja, inversiones, cheques de terceros en cartera, granos a
    cobrar y a pagar, cheques propios a debitar; posición financiera neta = suma de las capas. Proyección a 6 meses:
    saldo mínimo y su fecha, necesidad de financiamiento (lo que falta para la caja mínima en el peor día) y las tres
    sucursales que más financiamiento necesitan de la central."""
    try:
        res = proyeccion()
    except Exception as e:
        traceback.print_exc()
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    if not res:
        return {"ok": False, "error": "Todavía no hay foto del día de tesorería: tocá Actualizar en Tesorería."}
    tc = float(res["tc"] or 1)
    u = lambda x: round(float(x or 0) / tc, 2)
    cap = defaultdict(float)
    for c in res["capas"]:
        cap[c["capa"]] += float(c["saldo"])
    neta = sum(cap.values())
    m = res["minimo"] or {}
    suc = por_sucursal(res)
    top = sorted([s for s in suc["sucursales"] if s["id"] != "0" and s["necesidad"] > 0], key=lambda s: -s["necesidad"])[:3]
    central = next((s for s in suc["sucursales"] if s["id"] == "0"), None)
    return {
        "ok": True, "moneda": "USD", "tc": tc, "fecha_foto": res["fecha"], "generada": res["foto"].get("generada"),
        "demo": res.get("demo", False), "hasta": res["hasta"],
        "disponible": u(cap["CB"]), "bancos_y_caja": u(cap["CB"]), "inversiones": u(cap["IN"]),
        "cheques_terceros": u(cap["CH"]), "cheques_propios": u(cap["CP"]),
        "granos_a_cobrar": u(cap["GC"]), "granos_a_pagar": u(cap["GP"]),
        "posicion_neta": u(neta),
        "posicion_ampliada": u(res["posicion"]["neta"]),
        "saldo_minimo": u(m.get("saldo_final")), "fecha_saldo_minimo": m.get("fecha"),
        "caja_minima": u(res["parametros"]["colchon_minimo"]),
        "necesidad_financiamiento": u(res["necesidad_maxima"]),
        "dias_bajo_caja_minima": len(res["dias_bajo_colchon"]), "dias_deficit": len(res["dias_deficit"]),
        "saldo_final_horizonte": u(res["cierre"]["saldo_final"]),
        "top_sucursales": [{"id": s["id"], "sucursal": s["nombre"], "necesidad": u(s["necesidad"]), "fecha": s["fecha_minimo"],
                            "flujo_neto": u(s["neto"])} for s in top],
        "central_necesidad": u(central["necesidad"]) if central else 0.0,
        "flujo_cierra": res["conciliacion"]["cierra"],
        # la proyección todavía no está validada contra el mayor (proveedores vencidos, deudores, CER, cheques, préstamos):
        # Dirección y el cierre muestran la posición del día y marcan la proyección «en revisión» hasta que se valide
        "proyeccion_validada": bool(res["parametros"].get("proyeccion_validada", False)),
        "estado_cierre": "ok" if res["parametros"].get("proyeccion_validada", False) else "av",
        "texto_cierre": (f"Posición neta {f'{u(neta) / 1e6:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')} M USD (foto {res['fecha']}). " +
                         ("Proyección validada." if res["parametros"].get("proyeccion_validada", False) else
                          "La proyección a 6 meses está en revisión: proveedores vencidos, deudores, certificados y préstamos no "
                          "concilian todavía con el mayor (ver tesoreria/LEEME.md).")),
        "notas": "Capas al saldo del mayor (cuentas en USD al TC de la foto). Proyección ponderada por probabilidad; "
                 "caja mínima: " + res["parametros"]["colchon_fuente"] + ".",
    }


# ------------------------------------------------------------------ actualización automática diaria (opcional)
def programador(hora: str):
    """Con DESAB_ACTUALIZAR_HORA=HH:MM: toma la foto al arrancar si no hay del día y después de lunes a viernes a esa hora."""
    f = fecha_ultima_foto()
    if not f or f[0] != dt.date.today().isoformat():
        try:
            actualizar("inicio")
        except Exception:
            pass
    hh, mm = (int(x) for x in hora.split(":"))
    while True:
        ahora = dt.datetime.now()
        prox = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if prox <= ahora:
            prox += dt.timedelta(days=1)
        time.sleep((prox - ahora).total_seconds())
        if prox.weekday() < 5:
            try:
                actualizar("automática")
            except Exception:
                pass
