"""Módulo Bancos: posición bancaria en línea (Interbanking) y conciliación bancaria contra la contabilidad del ERP.

Tres modos, que se muestran en pantalla:
  * API     — hay credenciales de Interbanking (IB_CLIENT_ID, IB_CLIENT_SECRET, IB_CUSTOMER_ID, IB_SERVICE_URL vía N.secreto):
              saldos y movimientos en línea, con actualización programada (hilo daemon) y botón «Actualizar ahora».
  * archivo — sin credenciales, con extractos importados (CSV/XLSX/TXT/JSON) o traídos de los extractos ya cargados en el ERP.
  * demo    — sin nada de lo anterior: extractos sintéticos armados a partir de los libros reales (marcados DEMO).
Rutas bajo /api/bancos/...; datos propios en el SQLite `bancos`; la base del ERP se lee sólo en modo READ ONLY.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import threading
import time
import traceback
from collections import defaultdict

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.routing import Route

import nucleo as N

from . import almacen as A
from . import conciliacion as C
from . import demo as D
from . import erp as E
from . import importar as I
from .interbanking import BANCOS, VARIABLES, Cliente, ErrorIB

TITULO = "Bancos"
_estado = {"sincronizando": False, "paso": None, "hilo": False, "generando_demo": False}
_cache = {}
_cliente = {"obj": None, "firma": None}


# ------------------------------------------------------------------ modo y credenciales
def credenciales() -> dict:
    """Qué credenciales están presentes (sí/no). Nunca devuelve los valores."""
    return {k: bool(N.secreto(k)) for k in VARIABLES}


OPCIONALES = ("IB_TOKEN_URL", "IB_API_BASE_URL")   # vacías = producción


def origen_credenciales() -> dict:
    """De dónde sale cada credencial (entorno, archivo, plataforma o None). Nunca devuelve los valores."""
    return {k: N.origen_secreto(k) for k in VARIABLES + OPCIONALES}


def guardar_credenciales(b: dict, usuario: str) -> dict:
    """Guarda las credenciales cargadas en pantalla. Un campo vacío no cambia nada; `borrar` lista las que se eliminan.
    Una credencial que viene del entorno no se puede pisar desde acá (manda la variable)."""
    borrar = set(b.get("borrar") or []) & set(VARIABLES + OPCIONALES)
    nuevos = {k: (b.get(k) or "").strip() for k in VARIABLES + OPCIONALES if (b.get(k) or "").strip()}
    if "IB_SERVICE_URL" in nuevos and not nuevos["IB_SERVICE_URL"].startswith("https://"):
        raise ValueError("La Redirect URL tiene que empezar con https:// y ser idéntica a la registrada en el portal de Interbanking.")
    for k in OPCIONALES:
        if k in nuevos and not nuevos[k].startswith("https://"):
            raise ValueError(f"{k} tiene que empezar con https://.")
    if "IB_CUSTOMER_ID" in nuevos:
        nuevos["IB_CUSTOMER_ID"] = nuevos["IB_CUSTOMER_ID"].upper()
    fijas = [k for k in set(nuevos) | borrar if N.origen_secreto(k) in ("entorno", "archivo")]
    if fijas:
        raise ValueError("Estas credenciales vienen de variables de entorno del servidor y mandan sobre la pantalla: " + ", ".join(sorted(fijas)))
    for k in borrar:
        N.guardar_secreto(k, None)
    for k, v in nuevos.items():
        N.guardar_secreto(k, v)
    _cliente["firma"] = None
    N.historial(usuario, "bancos", "credenciales", json.dumps({"guardadas": sorted(nuevos), "borradas": sorted(borrar)}))   # nombres, nunca valores
    iniciar_hilo()
    return {"credenciales": credenciales(), "origen": origen_credenciales(), "modo": modo(), "hilo": _estado["hilo"]}


def cliente() -> Cliente | None:
    cfg = A.config()
    firma = tuple(N.secreto(k) or "" for k in VARIABLES + OPCIONALES) + (cfg["param_desde"], cfg["param_hasta"])
    if _cliente["firma"] != firma:
        _cliente["obj"] = Cliente.desde_entorno(N.secreto, param_desde=cfg["param_desde"], param_hasta=cfg["param_hasta"],
                                                token_url=N.secreto("IB_TOKEN_URL") or "https://auth.interbanking.com.ar/cas/oidc/accessToken",
                                                api_base=N.secreto("IB_API_BASE_URL") or "https://api-gw.interbanking.com.ar/api/prod/v1")
        _cliente["firma"] = firma
    return _cliente["obj"]


def modo() -> str:
    f = A.config().get("modo_forzado") or ""
    if f in ("demo", "archivo"):
        return f
    if all(credenciales().values()):
        return "api"
    if A.filas("SELECT 1 FROM movimientos WHERE origen IN ('archivo','erp') LIMIT 1") or A.filas("SELECT 1 FROM saldos WHERE origen='archivo' LIMIT 1"):
        return "archivo"
    return "demo"


EXPLICA_MODO = {
    "api": "En línea con Interbanking: saldos y movimientos se leen de la API.",
    "archivo": "Sin conexión a Interbanking: se trabaja con extractos importados (archivos o extractos ya cargados en el ERP).",
    "demo": "DEMO: no hay credenciales de Interbanking ni extractos importados. Los movimientos del banco son sintéticos, armados a partir de los libros reales.",
}


def asegurar_demo():
    if modo() != "demo" or A.filas("SELECT 1 FROM posicion WHERE origen='demo' LIMIT 1") or _estado["generando_demo"]:
        return
    _estado["generando_demo"] = True
    try:
        try:
            D.generar_demo("sistema")
        except Exception:
            traceback.print_exc()
            D.generar_demo_sin_erp()
    finally:
        _estado["generando_demo"] = False


# ------------------------------------------------------------------ sincronización con la API
def sincronizar(usuario="sistema", completo=False) -> dict:
    """Lee saldos (con historia) y movimientos del día, anteriores y diferidos de todas las cuentas del abonado."""
    if _estado["sincronizando"]:
        return {"ya": True}
    cli = cliente()
    if cli is None:
        raise ErrorIB("Faltan credenciales de Interbanking: el modo API no está disponible.")
    _estado["sincronizando"], t0, errores, nmov = True, time.time(), [], 0
    cfg = A.config()
    hoy = dt.date.today()
    try:
        _estado["paso"] = "saldos"
        d = cli.saldos()
        ahora = A.ahora()
        cuentas = []
        with A._lock, A.con() as c:
            for acc in d.get("accounts", []):
                banco = str(acc.get("bank_number") or "").zfill(3)
                mon = "USD" if str(acc.get("currency", "")).upper() in ("USD", "U$S", "DOL") else "ARS"
                cid = D.id_cuenta(banco, mon, acc.get("account_number"))
                D.alta_cuenta(c, cid, banco, mon, str(acc.get("account_number")), acc.get("account_name") or "", "api",
                              tipo=acc.get("account_type") or "CC")
                b = acc.get("balances") or {}
                c.execute("INSERT OR REPLACE INTO posicion VALUES(?,?,?,?,?,?,?,?,?)",
                          (cid, "api", b.get("countable_balance"), b.get("initial_operating_balance"), b.get("current_operating_balance"),
                           b.get("projected_balance_24hs"), b.get("projected_balance_48hs"), hoy.isoformat(), ahora))
                for h in acc.get("historical_balances") or []:
                    f = str(h.get("operation_date") or "")[:10]
                    if f:
                        c.execute("INSERT OR REPLACE INTO saldos VALUES(?,?,?,?,?,?,?)",
                                  (cid, f, "api", h.get("day_balance"), h.get("total_debits"), h.get("total_credits"), ahora))
                cuentas.append((cid, banco, mon, acc))
        for cid, banco, mon, acc in cuentas:
            num, tipo_c = str(acc.get("account_number")), acc.get("account_type") or "CC"
            ult = A.filas("SELECT MAX(fecha) f FROM movimientos WHERE cuenta=? AND origen='api' AND tipo='anteriores'", (cid,))[0]["f"]
            desde = (hoy - dt.timedelta(days=int(cfg["dias_historia"]))) if (completo or not ult) else (dt.date.fromisoformat(ult) - dt.timedelta(days=3))
            hasta = hoy - dt.timedelta(days=1)
            lotes = []
            try:
                _estado["paso"] = f"movimientos {BANCOS.get(banco, banco)} {num}"
                if desde <= hasta:
                    lotes.append(("anteriores", cli.movimientos(num, banco, "anteriores", desde.isoformat(), hasta.isoformat(), tipo_c, mon)))
                lotes.append(("dia", cli.movimientos(num, banco, "dia", tipo_cuenta=tipo_c, moneda=mon)))
                lotes.append(("diferidos", cli.movimientos(num, banco, "diferidos", tipo_cuenta=tipo_c, moneda=mon)))
            except ErrorIB as e:
                errores.append(f"{BANCOS.get(banco, banco)} {num}: {e}")
            with A._lock, A.con() as c:
                for tipo, movs in lotes:
                    if tipo == "diferidos":
                        c.execute("DELETE FROM movimientos WHERE cuenta=? AND origen='api' AND tipo='diferidos'", (cid,))
                    for m in movs:
                        uid = f"ib:{banco}:{num}:{m.get('id')}"
                        f = str(m.get("movement_date") or m.get("process_date") or hoy)[:10]
                        c.execute("INSERT OR REPLACE INTO movimientos(uid, cuenta, fecha, fecha_valor, importe, tipo, descripcion, desc_banco, "
                                  "cod_ib, cod_banco, cuit, depositante, comprobante, cbu, origen, lote, alta) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                  (uid, cid, f, str(m.get("value_date") or f)[:10], float(m.get("amount") or 0), tipo,
                                   m.get("code_description_ib") or "", m.get("code_description_bank") or "", m.get("operation_code_ib") or "",
                                   m.get("operation_code_bank") or "", "".join(ch for ch in str(m.get("customer_cuit") or "") if ch.isdigit()),
                                   m.get("depositor_description") or "", str(m.get("voucher_number") or "").replace("None", "").lstrip("0"),
                                   m.get("account_cbu") or "", "api", None, ahora))
                        nmov += 1
        A.poner_config(ultima_lectura=A.ahora(), ultimo_error="; ".join(errores) or None)
        N.historial(usuario, "bancos", "sincronizar", f"{len(cuentas)} cuentas, {nmov} movimientos, {round(time.time() - t0, 1)} s" +
                    (f"; errores: {'; '.join(errores)}" if errores else ""))
        _cache.clear()
        return {"cuentas": len(cuentas), "movimientos": nmov, "errores": errores, "segundos": round(time.time() - t0, 1)}
    except ErrorIB as e:
        A.poner_config(ultimo_error=str(e))
        raise
    finally:
        _estado["sincronizando"], _estado["paso"] = False, None


def _bucle():
    """Actualización programada: cada N minutos dentro del horario bancario (sólo modo API)."""
    while True:
        time.sleep(30)
        try:
            if modo() != "api":
                continue
            cfg, ahora = A.config(), dt.datetime.now()
            if cfg["solo_habiles"] and ahora.weekday() >= 5:
                continue
            if not (int(cfg["hora_desde"]) <= ahora.hour < int(cfg["hora_hasta"])):
                continue
            ult = cfg.get("ultima_lectura")
            if ult and (ahora - dt.datetime.fromisoformat(ult)).total_seconds() < int(cfg["frecuencia_min"]) * 60:
                continue
            sincronizar("programada")
        except Exception as e:
            A.poner_config(ultimo_error=f"Actualización programada: {e}")


def iniciar_hilo():
    if _estado["hilo"] or os.environ.get("DESAB_BANCOS_SIN_HILO") == "1":
        return
    if not all(credenciales().values()):
        return
    _estado["hilo"] = True
    threading.Thread(target=_bucle, daemon=True, name="bancos-actualizacion").start()


# ------------------------------------------------------------------ consultas para las pantallas
def _tc():
    k = "tc"
    if k in _cache and time.time() - _cache[k][0] < 3600:
        return _cache[k][1]
    try:
        with E.sesion() as s:
            v = E.tipo_cambio(s)
    except Exception:
        v = None
    _cache[k] = (time.time(), v)
    return v


def _libros_hoy(idcs):
    k = ("libros", tuple(sorted(idcs)))
    if k in _cache and time.time() - _cache[k][0] < 600:
        return _cache[k][1]
    try:
        with E.sesion() as s:
            v = E.saldos_libros(s, idcs, dt.date.today())
    except Exception:
        v = None
    _cache[k] = (time.time(), v)
    return v


def _cuentas_visibles(m=None):
    m = m or modo()
    orig = C.origenes_visibles(m)
    q = ",".join("?" * len(orig))
    pos = A.filas(f"SELECT p.*, c.banco, c.banco_nombre, c.moneda, c.numero, c.nombre, c.tipo FROM posicion p JOIN cuentas c ON c.id=p.cuenta "
                  f"WHERE p.origen IN ({q})", orig)
    pref = {o: i for i, o in enumerate(orig)}
    por = {}
    for p in sorted(pos, key=lambda x: pref.get(x["origen"], 9)):
        por.setdefault(p["cuenta"], p)
    if m != "demo":
        # Sin saldo informado por el banco (los extractos del ERP no lo traen): la cuenta igual se muestra, con su saldo en
        # libros y la última fecha de extracto; el saldo del banco queda «sin dato» hasta leerlo de Interbanking.
        ult = {r["cuenta"]: r for r in A.filas(f"SELECT cuenta, MAX(fecha) fecha, MAX(alta) leido FROM movimientos WHERE origen IN ({q}) GROUP BY cuenta", orig)}
        for c in A.filas("SELECT c.id cuenta, c.banco, c.banco_nombre, c.moneda, c.numero, c.nombre, c.tipo, c.origen FROM cuentas c "
                         "JOIN mapeo m ON m.cuenta=c.id WHERE m.idcuenta IS NOT NULL"):
            if c["cuenta"] in por:
                continue
            u = ult.get(c["cuenta"]) or {}
            por[c["cuenta"]] = {**c, "contable": None, "operativo": None, "operativo_ini": None, "proy24": None, "proy48": None,
                                "fecha": u.get("fecha"), "leido": u.get("leido"), "origen": "erp" if u else c["origen"]}
    return list(por.values())


def posicion() -> dict:
    m = modo()
    if m == "demo":
        asegurar_demo()
    ctas = _cuentas_visibles(m)
    mapeo = {r["cuenta"]: r for r in A.filas("SELECT * FROM mapeo")}
    lib = _libros_hoy([mapeo[c["cuenta"]]["idcuenta"] for c in ctas if c["cuenta"] in mapeo and mapeo[c["cuenta"]]["idcuenta"]]) or {}
    tc = _tc()
    filas = []
    for c in ctas:
        mp = mapeo.get(c["cuenta"]) or {}
        sl = lib.get(int(mp["idcuenta"]), {}).get(c["moneda"]) if mp.get("idcuenta") else None
        filas.append({"cuenta": c["cuenta"], "banco": c["banco"], "banco_nombre": c["banco_nombre"] or BANCOS.get(c["banco"], c["banco"]),
                      "numero": c["numero"], "nombre": c["nombre"], "moneda": c["moneda"], "contable": c["contable"], "operativo": c["operativo"],
                      "operativo_ini": c["operativo_ini"], "proy24": c["proy24"], "proy48": c["proy48"], "fecha": c["fecha"], "leido": c["leido"],
                      "origen": c["origen"], "cod": mp.get("cod"), "libros": sl,
                      "diferencia": None if sl is None or c["contable"] is None else round(c["contable"] - sl, 2)})
    sin_saldo_banco = bool(filas) and all(f["contable"] is None for f in filas)
    tot = defaultdict(lambda: {"saldo": 0.0, "proy24": 0.0, "proy48": 0.0, "libros": 0.0, "cuentas": 0})
    porb = defaultdict(lambda: {"ARS": 0.0, "USD": 0.0})
    for f in filas:
        t = tot[f["moneda"]]
        t["saldo"] += f["contable"] or 0; t["proy24"] += f["proy24"] if f["proy24"] is not None else (f["contable"] or 0)
        t["proy48"] += f["proy48"] if f["proy48"] is not None else (f["contable"] or 0); t["libros"] += f["libros"] or 0; t["cuentas"] += 1
        porb[f["banco_nombre"]][f["moneda"]] += (f["libros"] if sin_saldo_banco else f["contable"]) or 0
    # movimientos reales del extracto en los últimos 30 días, por cuenta (para leer la posición sin saldo del banco)
    d30 = (dt.date.today() - dt.timedelta(days=30)).isoformat()
    oq = C.origenes_visibles(m)
    flujo = {r["cuenta"]: r for r in A.filas(
        f"SELECT cuenta, SUM(CASE WHEN importe>0 THEN importe ELSE 0 END) cred, SUM(CASE WHEN importe<0 THEN -importe ELSE 0 END) deb, COUNT(*) n "
        f"FROM movimientos WHERE origen IN ({','.join('?' * len(oq))}) AND fecha>=? GROUP BY cuenta", (*oq, d30))}
    for f in filas:
        x = flujo.get(f["cuenta"]) or {}
        f["creditos_30"], f["debitos_30"], f["movs_30"] = x.get("cred"), x.get("deb"), x.get("n") or 0
        t = tot[f["moneda"]]
        t["creditos_30"] = t.get("creditos_30", 0.0) + (x.get("cred") or 0)
        t["debitos_30"] = t.get("debitos_30", 0.0) + (x.get("deb") or 0)
        t["movs_30"] = t.get("movs_30", 0) + (x.get("n") or 0)
    # serie diaria (últimos 60 días), arrastrando el último saldo conocido de cada cuenta
    orig = C.origenes_visibles(m)
    desde = (dt.date.today() - dt.timedelta(days=60)).isoformat()
    ids = [f["cuenta"] for f in filas]
    serie = {"ARS": {}, "USD": {}}
    if ids:
        rows = A.filas(f"SELECT cuenta, fecha, saldo, origen FROM saldos WHERE cuenta IN ({','.join('?' * len(ids))}) AND origen IN ({','.join('?' * len(orig))}) "
                       "AND fecha>=? ORDER BY fecha", (*ids, *orig, desde))
        org = {f["cuenta"]: f["origen"] for f in filas}
        mon = {f["cuenta"]: f["moneda"] for f in filas}
        fechas = sorted({r["fecha"] for r in rows})
        ult = {}
        idx = defaultdict(dict)
        for r in rows:
            if r["origen"] == org[r["cuenta"]]:
                idx[r["fecha"]][r["cuenta"]] = r["saldo"]
        for f in fechas:
            ult.update(idx.get(f, {}))
            for mo in ("ARS", "USD"):
                serie[mo][f] = round(sum(v for k, v in ult.items() if mon[k] == mo and v is not None), 2)
    cfg = A.config()
    orden = (lambda x: (x["moneda"], -abs(x["libros"] or 0))) if sin_saldo_banco else (lambda x: (x["moneda"], -(x["contable"] or 0)))
    return {"modo": m, "explica_modo": EXPLICA_MODO[m], "demo": m == "demo", "tc": tc, "sin_saldo_banco": sin_saldo_banco,
            "ultimo_extracto": max([f["fecha"] or "" for f in filas], default=None) or None,
            "cuentas": sorted(filas, key=orden),
            "totales": {k: dict(v) for k, v in tot.items()}, "por_banco": [{"banco": b, **v} for b, v in sorted(porb.items(), key=lambda kv: -(kv[1]["ARS"] + kv[1]["USD"] * (tc or 0)))],
            "serie": {mo: {"x": list(s.keys()), "y": list(s.values())} for mo, s in serie.items()},
            "ultima_lectura": cfg.get("ultima_lectura") if m == "api" else max([f["leido"] or "" for f in filas], default=None),
            "ultimo_error": cfg.get("ultimo_error"), "sincronizando": _estado["sincronizando"], "paso": _estado["paso"],
            "conciliacion": diferencias_abiertas()}


def diferencias_abiertas() -> dict:
    """Partidas pendientes de la última conciliación calculada de cada cuenta (mes abierto más reciente)."""
    rows = A.filas("SELECT c.*, k.banco_nombre, k.numero, k.moneda FROM concil c JOIN cuentas k ON k.id=c.cuenta WHERE c.resumen IS NOT NULL ORDER BY c.mes")
    ult = {}
    for r in rows:
        ult[r["cuenta"]] = r
    out = {"cantidad": 0, "monto": {"ARS": 0.0, "USD": 0.0}, "sin_explicar": {"ARS": 0.0, "USD": 0.0}, "mas_antigua": None, "por_cuenta": []}
    for cid, r in ult.items():
        j = json.loads(r["resumen"] or "{}")
        j = j.get("resumen", j)
        n = int(j.get("pend_banco_n", 0)) + int(j.get("pend_libros_n", 0))
        mon = r["moneda"] or "ARS"
        neto = round(float(j.get("pend_libros", 0)) - float(j.get("pend_banco", 0)), 2)
        out["cantidad"] += n
        out["monto"][mon] += neto
        out["sin_explicar"][mon] += float(j.get("residual", 0))
        out["por_cuenta"].append({"cuenta": cid, "banco": r["banco_nombre"], "numero": r["numero"], "moneda": mon, "mes": r["mes"], "estado": r["estado"],
                                  "partidas": n, "neto": neto, "sin_explicar": j.get("residual"), "mas_antigua": j.get("mas_antigua_fecha"),
                                  "dias": j.get("mas_antigua_dias")})
        if j.get("mas_antigua_fecha") and (not out["mas_antigua"] or j["mas_antigua_fecha"] < out["mas_antigua"]["fecha"]):
            out["mas_antigua"] = {"cuenta": cid, "banco": r["banco_nombre"], "fecha": j["mas_antigua_fecha"], "dias": j.get("mas_antigua_dias")}
    return out


def resumen() -> dict:
    """Para Dirección y el cierre mensual: modo, última lectura, saldos por moneda y banco, proyectado, conciliación."""
    try:
        p = posicion()
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}", "modo": modo()}
    cerradas = {}
    for r in A.filas("SELECT cuenta, MAX(mes) mes FROM concil WHERE estado='cerrada' GROUP BY cuenta"):
        cerradas[r["cuenta"]] = r["mes"]
    t = p["totales"]
    return {"ok": True, "modo": p["modo"], "demo": p["demo"], "ultima_lectura": p["ultima_lectura"],
            "saldo_total": {mo: round(t.get(mo, {}).get("saldo", 0.0), 2) for mo in ("ARS", "USD")},
            "proyectado_24h": {mo: round(t.get(mo, {}).get("proy24", 0.0), 2) for mo in ("ARS", "USD")},
            "proyectado_48h": {mo: round(t.get(mo, {}).get("proy48", 0.0), 2) for mo in ("ARS", "USD")},
            "por_banco": p["por_banco"], "tipo_cambio": p["tc"],
            "diferencias_abiertas": {k: p["conciliacion"][k] for k in ("cantidad", "monto", "sin_explicar", "mas_antigua")},
            "ultima_conciliacion_cerrada": cerradas}


def movimientos(cuenta=None, desde=None, hasta=None, tipo=None, q=None, sentido=None, limite=3000) -> dict:
    m = modo()
    orig = C.origenes_visibles(m)
    hoy = dt.date.today()
    desde = desde or (hoy - dt.timedelta(days=30)).isoformat()
    hasta = hasta or (hoy + dt.timedelta(days=5)).isoformat()
    w, a = [f"m.origen IN ({','.join('?' * len(orig))})", "m.fecha BETWEEN ? AND ?"], [*orig, desde, hasta]
    if cuenta:
        w.append("m.cuenta=?"); a.append(cuenta)
    if tipo in ("dia", "anteriores", "diferidos"):
        w.append("m.tipo=?"); a.append(tipo)
    if sentido == "creditos":
        w.append("m.importe>0")
    elif sentido == "debitos":
        w.append("m.importe<0")
    if q:
        w.append("(m.descripcion LIKE ? OR m.desc_banco LIKE ? OR m.depositante LIKE ? OR m.comprobante LIKE ? OR m.cuit LIKE ? OR CAST(m.importe AS TEXT) LIKE ?)")
        a += [f"%{q}%"] * 6
    rows = A.filas("SELECT m.*, c.banco_nombre, c.numero, c.moneda FROM movimientos m JOIN cuentas c ON c.id=m.cuenta WHERE " + " AND ".join(w) +
                   f" ORDER BY m.fecha DESC, m.uid LIMIT {int(limite)}", a)
    conc = set()
    for p in A.filas("SELECT banco FROM pares WHERE estado='confirmado'" + (" AND cuenta=?" if cuenta else ""), (cuenta,) if cuenta else ()):
        conc.update(json.loads(p["banco"]))
    for r in rows:
        r["conciliado"] = r["uid"] in conc
    tot = defaultdict(lambda: {"creditos": 0.0, "debitos": 0.0, "n": 0})
    for r in rows:
        t = tot[r["moneda"]]
        t["n"] += 1
        t["creditos" if r["importe"] > 0 else "debitos"] += r["importe"]
    return {"modo": m, "demo": m == "demo", "movimientos": rows, "totales": dict(tot), "desde": desde, "hasta": hasta, "limite": len(rows) >= limite}


def estado() -> dict:
    cfg = A.config()
    m = modo()
    lotes = A.filas("SELECT * FROM lotes ORDER BY id DESC LIMIT 30")
    ctas = A.filas("SELECT c.*, m.idcuenta, m.cod, m.cuenta_desc, m.confirmado, "
                   "(SELECT COUNT(*) FROM movimientos x WHERE x.cuenta=c.id) n_mov, (SELECT MIN(fecha) FROM movimientos x WHERE x.cuenta=c.id AND x.origen<>'demo') desde_real, "
                   "(SELECT MAX(fecha) FROM movimientos x WHERE x.cuenta=c.id AND x.origen<>'demo') hasta_real "
                   "FROM cuentas c LEFT JOIN mapeo m ON m.cuenta=c.id ORDER BY c.moneda, c.banco_nombre, c.numero")
    return {"modo": m, "explica_modo": EXPLICA_MODO[m], "credenciales": credenciales(), "origen_credenciales": origen_credenciales(), "hilo": _estado["hilo"],
            "sincronizando": _estado["sincronizando"], "paso": _estado["paso"], "generando_demo": _estado["generando_demo"],
            "config": {k: v for k, v in cfg.items() if k not in ("formatos_propios",)}, "formatos_propios": [p["nombre"] for p in cfg.get("formatos_propios") or []],
            "cuentas": ctas, "lotes": lotes, "bancos": BANCOS, "llamadas_api": getattr(_cliente["obj"], "llamadas", 0) if _cliente["obj"] else 0}


# ------------------------------------------------------------------ rutas
def _h(fn):
    """Envuelve una función síncrona en una ruta: corre en un hilo, controla edición y traduce errores."""
    async def ruta(r: Request):
        try:
            b = {}
            if r.method == "POST":
                if not N.edita(r):
                    return N.solo_lectura()
                txt = (await r.body()).decode("utf-8") or "{}"
                b = json.loads(txt)
            res = await run_in_threadpool(fn, r, b)
            return res if hasattr(res, "status_code") else N.ok(res)
        except (ValueError, ErrorIB) as e:
            return N.err(e, 400) if not isinstance(e, ErrorIB) else N.err(e, 502)
        except Exception as e:
            return N.err(e)
    return ruta


def _q(r, k, d=None):
    v = r.query_params.get(k)
    return v if v not in (None, "") else d


def r_estado(r, b):
    return estado()


def r_posicion(r, b):
    return posicion()


def r_resumen(r, b):
    return resumen()


def r_movimientos(r, b):
    return movimientos(_q(r, "cuenta"), _q(r, "desde"), _q(r, "hasta"), _q(r, "tipo"), _q(r, "q"), _q(r, "sentido"))


def r_actualizar(r, b):
    u = N.usuario(r)
    m = modo()
    if m == "api":
        return sincronizar(u, bool(b.get("completo")))
    if m == "demo":
        res = D.generar_demo(u)
        N.historial(u, "bancos", "demo", json.dumps(res))
        _cache.clear()
        return {"demo": res}
    _cache.clear()
    return {"archivo": "En modo archivo no hay lectura en línea: importá el extracto nuevo o traelo del ERP."}


def r_credenciales(r, b):
    return guardar_credenciales(b, N.usuario(r))


def r_probar(r, b):
    cli = cliente()
    if cli is None:
        faltan = [k for k, v in credenciales().items() if not v]
        raise ValueError("Faltan credenciales: " + ", ".join(faltan))
    return cli.probar()


def r_cuentas_erp(r, b):
    with E.sesion() as s:
        return {"erp": E.cuentas_erp(s), "contables": E.cuentas_contables(s), "extractos": E.resumen_extractos_erp(s)}


def r_cuentas_desde_erp(r, b):
    res = D.cuentas_desde_erp(N.usuario(r))
    N.historial(N.usuario(r), "bancos", "cuentas_desde_erp", f"{res['cuentas']} cuentas")
    return {"cuentas": res["cuentas"]}


def r_alta_cuenta(r, b):
    banco = str(b.get("banco") or "").zfill(3)
    mon = (b.get("moneda") or "ARS").upper()
    if not b.get("numero"):
        raise ValueError("Falta el número de cuenta.")
    cid = D.id_cuenta(banco, mon, b["numero"])
    with A._lock, A.con() as c:
        D.alta_cuenta(c, cid, banco, mon, str(b["numero"]), b.get("nombre") or "", "manual", tipo=b.get("tipo") or "CC", cbu=b.get("cbu") or "")
    N.historial(N.usuario(r), "bancos", "alta_cuenta", cid)
    return {"cuenta": cid}


def r_mapeo(r, b):
    cid, idc = b.get("cuenta"), b.get("idcuenta")
    if not cid:
        raise ValueError("Falta la cuenta.")
    if not idc:
        A.ejecutar("DELETE FROM mapeo WHERE cuenta=?", (cid,))
        N.historial(N.usuario(r), "bancos", "mapeo", f"{cid} sin cuenta contable", cid)
        return {}
    with E.sesion() as s:
        info = E.cuentas_por_id(s, [int(idc)]).get(int(idc))
    if not info:
        raise ValueError("Esa cuenta contable no existe en el plan de cuentas.")
    A.ejecutar("INSERT OR REPLACE INTO mapeo VALUES(?,?,?,?,?,?,?,?)",
               (cid, int(idc), info["cod"], info["descripcion"], b.get("erp_id"), 1, N.usuario(r), A.ahora()))
    if b.get("erp_id"):
        A.ejecutar("UPDATE cuentas SET erp_id=? WHERE id=?", (b["erp_id"], cid))
    N.historial(N.usuario(r), "bancos", "mapeo", f"{cid} → {info['cod']} {info['descripcion']}", cid)
    _cache.clear()
    return {"cod": info["cod"]}


def r_proponer(r, b):
    with E.sesion() as s:
        ectas = E.cuentas_erp(s)
    n = 0
    for c in A.filas("SELECT c.* FROM cuentas c LEFT JOIN mapeo m ON m.cuenta=c.id WHERE m.confirmado IS NULL OR m.confirmado=0"):
        e = D.proponer(c, ectas)
        if e:
            A.ejecutar("INSERT OR REPLACE INTO mapeo VALUES(?,?,?,?,?,?,?,?)", (c["id"], e["idcuenta"], e["cod"], e["cuenta_desc"], e["erp_id"], 0,
                                                                              N.usuario(r), A.ahora()))
            n += 1
    return {"propuestas": n}


def r_importar_previa(r, b):
    return I.previa(b.get("nombre", ""), b.get("contenido", ""), b.get("cuenta", ""), b.get("mapeo"), b.get("fila_encabezado"), bool(b.get("invertir")))


def r_importar(r, b):
    res = I.importar(b.get("nombre", ""), b.get("contenido", ""), b.get("cuenta", ""), N.usuario(r), b.get("mapeo"), b.get("fila_encabezado"),
                     bool(b.get("invertir")))
    if b.get("guardar_formato") and b.get("mapeo"):
        prev = I.previa(b.get("nombre", ""), b.get("contenido", ""), "", b.get("mapeo"), b.get("fila_encabezado"))
        I.guardar_formato(b["guardar_formato"], prev["columnas"], b["mapeo"])
    N.historial(N.usuario(r), "bancos", "importar", f"{b.get('nombre')} → {b.get('cuenta')}: {res['nuevas']} nuevas, {res['duplicadas']} ya estaban",
                b.get("cuenta"))
    _cache.clear()
    return res


def r_importar_erp(r, b):
    hoy = dt.date.today()
    desde = b.get("desde") or (hoy - dt.timedelta(days=90)).isoformat()
    hasta = b.get("hasta") or hoy.isoformat()
    cuentas = [b["cuenta"]] if b.get("cuenta") else [c["id"] for c in A.filas("SELECT id FROM cuentas WHERE erp_id IS NOT NULL")]
    out = {}
    for cid in cuentas:
        out[cid] = D.importar_extracto_erp(cid, desde, hasta, N.usuario(r))
    N.historial(N.usuario(r), "bancos", "importar_erp", json.dumps({k: v.get("nuevas") for k, v in out.items()}))
    _cache.clear()
    return {"cuentas": out}


def r_lotes(r, b):
    return {"lotes": A.filas("SELECT * FROM lotes ORDER BY id DESC LIMIT 100")}


def r_conciliacion(r, b):
    cuenta, mes = _q(r, "cuenta"), _q(r, "mes") or dt.date.today().strftime("%Y-%m")
    if not cuenta:
        ctas = A.filas("SELECT c.id, c.banco_nombre, c.numero, c.moneda, c.nombre, m.cod FROM cuentas c JOIN mapeo m ON m.cuenta=c.id "
                       "WHERE m.idcuenta IS NOT NULL ORDER BY c.moneda, c.banco_nombre")
        return {"cuentas": ctas, "modo": modo(), "abiertas": diferencias_abiertas()}
    if modo() == "demo":
        asegurar_demo()
    return C.conciliar(cuenta, mes, modo(), refrescar=_q(r, "refrescar") == "1")


def r_conc_accion(r, b):
    acc, u = r.path_params["accion"], N.usuario(r)
    cuenta, mes = b.get("cuenta"), b.get("mes")
    if not cuenta:
        raise ValueError("Falta la cuenta.")
    if acc == "confirmar":
        pid = C.confirmar(cuenta, b.get("banco"), b.get("libros"), b.get("tipo") or "sugerencia", b.get("motivo"), u, b.get("score"), modo=modo())
        N.historial(u, "bancos", "confirmar", f"{b.get('tipo')}: {len(b.get('banco') or [])} banco / {len(b.get('libros') or [])} libros", pid)
        return {"id": pid}
    if acc == "confirmar_todas":
        res = C.confirmar_lote(cuenta, b.get("sugerencias") or [], u, modo())
        N.historial(u, "bancos", "confirmar_todas", f"{cuenta} {mes}: {res['confirmadas']} emparejamientos", cuenta)
        return res
    if acc == "manual":
        pid = C.confirmar(cuenta, b.get("banco"), b.get("libros"), "manual", b.get("motivo"), u, None, bool(b.get("forzar")), modo())
        N.historial(u, "bancos", "manual", f"{len(b.get('banco') or [])} banco / {len(b.get('libros') or [])} libros. {b.get('motivo') or ''}", pid)
        return {"id": pid}
    if acc == "rechazar":
        return {"id": C.rechazar(cuenta, b.get("banco") or [], b.get("libros") or [], u)}
    if acc == "asiento":
        pid = C.aceptar_asiento(cuenta, b.get("banco") or [], b.get("asiento") or {}, u)
        N.historial(u, "bancos", "asiento_propuesto", json.dumps(b.get("asiento"))[:1500], pid)
        return {"id": pid}
    if acc == "deshacer":
        p = C.deshacer(int(b["id"]), u)
        N.historial(u, "bancos", "deshacer", f"emparejamiento {b['id']} ({p['tipo']})", b["id"])
        return {}
    if acc == "cerrar":
        res = C.cerrar(cuenta, mes, u, modo())
        N.historial(u, "bancos", "cerrar_conciliacion", f"{cuenta} {mes}: {json.dumps(res)}", cuenta)
        return res
    if acc == "reabrir":
        C.reabrir(cuenta, mes)
        N.historial(u, "bancos", "reabrir_conciliacion", f"{cuenta} {mes}", cuenta)
        return {}
    if acc == "saldo":
        v = b.get("saldo")
        C.saldo_manual(cuenta, mes, None if v in (None, "") else float(v))
        N.historial(u, "bancos", "saldo_extracto", f"{cuenta} {mes}: {v}", cuenta)
        return {}
    raise ValueError("Acción desconocida.")


CONFIG_EDITABLE = {"frecuencia_min": int, "hora_desde": int, "hora_hasta": int, "solo_habiles": bool, "dias_historia": int,
                   "param_desde": str, "param_hasta": str, "tolerancia": float, "ventana_dias": int, "ventana_cheques": int,
                   "meses_arrastre": int, "umbral_sugerencia": float, "modo_forzado": str}


def r_config(r, b):
    if r.method == "POST":
        nuevo = {}
        for k, v in b.items():
            if k in CONFIG_EDITABLE:
                nuevo[k] = CONFIG_EDITABLE[k](v) if not (CONFIG_EDITABLE[k] is bool and isinstance(v, str)) else v in ("1", "true", "sí")
        if "modo_forzado" in nuevo and nuevo["modo_forzado"] not in ("", "demo", "archivo"):
            raise ValueError("modo_forzado: vacío, demo o archivo.")
        if nuevo.get("frecuencia_min", 5) < 5:
            raise ValueError("La frecuencia mínima es de 5 minutos.")
        A.poner_config(**nuevo)
        N.historial(N.usuario(r), "bancos", "config", json.dumps(nuevo))
        _cliente["firma"] = None
        _cache.clear()
        iniciar_hilo()
    return {"config": {k: A.config()[k] for k in CONFIG_EDITABLE}}


def r_reglas(r, b):
    if r.method == "POST":
        import re as _re
        for x in b.get("reglas") or []:
            try:
                _re.compile(x["patron"])
            except _re.error as e:
                raise ValueError(f"Patrón inválido en «{x.get('categoria')}»: {e}") from None
            if x.get("id"):
                A.ejecutar("UPDATE reglas SET patron=?, categoria=?, cod=?, descripcion=?, activa=? WHERE id=?",
                           (x["patron"], x["categoria"], x.get("cod"), x.get("descripcion"), int(bool(x.get("activa", 1))), int(x["id"])))
            else:
                A.ejecutar("INSERT INTO reglas(patron, categoria, cod, descripcion, activa) VALUES(?,?,?,?,?)",
                           (x["patron"], x["categoria"], x.get("cod"), x.get("descripcion"), int(bool(x.get("activa", 1)))))
        N.historial(N.usuario(r), "bancos", "reglas", json.dumps(b.get("reglas"))[:1500])
    return {"reglas": A.filas("SELECT * FROM reglas ORDER BY id")}


def r_historial(r, b):
    return {"historial": N.leer_historial("bancos", 300)}


def rutas() -> list[Route]:
    A.con()
    iniciar_hilo()
    P = "/api/bancos"
    return [
        Route(P + "/estado", _h(r_estado)),
        Route(P + "/posicion", _h(r_posicion)),
        Route(P + "/resumen", _h(r_resumen)),
        Route(P + "/movimientos", _h(r_movimientos)),
        Route(P + "/actualizar", _h(r_actualizar), methods=["POST"]),
        Route(P + "/probar", _h(r_probar), methods=["POST"]),
        Route(P + "/credenciales", _h(r_credenciales), methods=["POST"]),
        Route(P + "/cuentas_erp", _h(r_cuentas_erp)),
        Route(P + "/cuentas/desde_erp", _h(r_cuentas_desde_erp), methods=["POST"]),
        Route(P + "/cuentas", _h(r_alta_cuenta), methods=["POST"]),
        Route(P + "/mapeo", _h(r_mapeo), methods=["POST"]),
        Route(P + "/mapeo/proponer", _h(r_proponer), methods=["POST"]),
        Route(P + "/importar/previa", _h(r_importar_previa), methods=["POST"]),
        Route(P + "/importar", _h(r_importar), methods=["POST"]),
        Route(P + "/importar/erp", _h(r_importar_erp), methods=["POST"]),
        Route(P + "/lotes", _h(r_lotes)),
        Route(P + "/conciliacion", _h(r_conciliacion)),
        Route(P + "/conciliacion/{accion}", _h(r_conc_accion), methods=["POST"]),
        Route(P + "/config", _h(r_config), methods=["GET", "POST"]),
        Route(P + "/reglas", _h(r_reglas), methods=["GET", "POST"]),
        Route(P + "/historial", _h(r_historial)),
    ]
