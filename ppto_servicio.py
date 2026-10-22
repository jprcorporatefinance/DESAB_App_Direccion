"""Servicio del presupuesto: versiones (SQLite), foto de lo real, cálculo para la pantalla, detalle por entidad y control.
Lo usan el servidor y los módulos (análisis, dirección, reporting) sin importar servidor.py (evita ciclos)."""
from __future__ import annotations

import copy
import datetime as dt
import json
import math
import sqlite3
import os
import threading
import time
import traceback

import numpy as np
import pandas as pd

import nucleo as N
from nucleo import TRABAJO
os.environ.setdefault("DESAB_DIR_DATOS_PRESUPUESTO", str(TRABAJO))

import base  # noqa: E402
import config as C  # noqa: E402
import control  # noqa: E402
import extraer  # noqa: E402
import motor  # noqa: E402
import optimizar  # noqa: E402

extraer.DIR = TRABAJO
DBF = TRABAJO / "presupuesto.sqlite"
_lock = threading.Lock()
_estado = {"actualizando": False, "ultimo_error": None, "paso": None, "optimizando": None}
_X: dict | None = None
_cache: dict = {}


# ------------------------------------------------------------------ almacén
def _con():
    c = sqlite3.connect(DBF)
    c.execute("""CREATE TABLE IF NOT EXISTS versiones(id INTEGER PRIMARY KEY, nombre TEXT, ej INTEGER, creado TEXT, autor TEXT,
                 estado TEXT DEFAULT 'borrador', supuestos TEXT, optimizacion TEXT, modificado TEXT)""")
    c.execute("CREATE TABLE IF NOT EXISTS historial(fecha TEXT, usuario TEXT, version INTEGER, accion TEXT, detalle TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS dotacion_real(ym TEXT, entidad TEXT, personas REAL, usuario TEXT, fecha TEXT, PRIMARY KEY(ym, entidad))")
    return c


def _hist(usuario, version, accion, detalle=""):
    with _con() as c:
        c.execute("INSERT INTO historial VALUES(?,?,?,?,?)", (dt.datetime.now().isoformat(timespec="seconds"), usuario, version, accion,
                                                               detalle[:2000]))


def _version(vid: int) -> dict | None:
    with _con() as c:
        r = c.execute("SELECT id,nombre,ej,creado,autor,estado,supuestos,optimizacion,modificado FROM versiones WHERE id=?", (vid,)).fetchone()
    if not r:
        return None
    return {"id": r[0], "nombre": r[1], "ej": r[2], "creado": r[3], "autor": r[4], "estado": r[5], "supuestos": json.loads(r[6]),
            "optimizacion": json.loads(r[7]) if r[7] else None, "modificado": r[8]}


def _guardar(sup: dict, usuario: str, vid: int | None = None, optim: dict | None = None, estado: str | None = None) -> int:
    ahora = dt.datetime.now().isoformat(timespec="seconds")
    with _con() as c:
        if vid:
            c.execute("UPDATE versiones SET nombre=?, supuestos=?, modificado=?" + (", optimizacion=?" if optim is not None else "")
                      + (", estado=?" if estado else "") + " WHERE id=?",
                      [sup.get("nombre"), json.dumps(sup, ensure_ascii=False), ahora]
                      + ([json.dumps(optim, ensure_ascii=False, default=_num)] if optim is not None else [])
                      + ([estado] if estado else []) + [vid])
        else:
            cur = c.execute("INSERT INTO versiones(nombre,ej,creado,autor,estado,supuestos,optimizacion,modificado) VALUES(?,?,?,?,?,?,?,?)",
                            (sup.get("nombre"), sup["ej"], ahora, usuario, estado or "borrador", json.dumps(sup, ensure_ascii=False),
                             json.dumps(optim, ensure_ascii=False, default=_num) if optim else None, ahora))
            vid = cur.lastrowid
    _cache.pop(vid, None)
    return vid


def _dotacion_real() -> dict:
    with _con() as c:
        out = {}
        for ym, e, p in c.execute("SELECT ym, entidad, personas FROM dotacion_real"):
            out.setdefault(ym, {})[e] = p
    return out


# ------------------------------------------------------------------ lo real
def real() -> dict:
    global _X
    if _X is None:
        R = extraer.leer()
        if R is None:
            raise RuntimeError("Todavía no hay foto de lo real: tocá «Actualizar».")
        _X = base.cargar(R)
    return _X


def actualizar(usuario="sistema") -> dict:
    global _X
    if not _lock.acquire(blocking=False):
        raise RuntimeError("Ya hay una actualización en curso.")
    t0 = time.time()
    try:
        _estado.update(actualizando=True, ultimo_error=None, paso="leyendo la base (3 a 5 minutos)")
        R = extraer.extraer(log=lambda s: _estado.update(paso=s.strip()))
        _estado["paso"] = "armando los estados reales"
        _X = base.cargar(R)
        _cache.clear()
        _hist(usuario, None, "actualizar", f"real hasta {_X['hasta']}; cerrado {_X['cerrado']}")
        return {"hasta": _X["hasta"], "cerrado": _X["cerrado"], "segundos": round(time.time() - t0)}
    except Exception as e:
        _estado["ultimo_error"] = f"{type(e).__name__}: {e}"
        traceback.print_exc()
        raise
    finally:
        _estado.update(actualizando=False, paso=None)
        _lock.release()


# ------------------------------------------------------------------ serialización
_num, _df, _registros, _limpio = N.num, N.df_json, N.registros, N.limpio


# ------------------------------------------------------------------ cálculo para la pantalla
def vista(sup: dict, optim: dict | None = None, con_mc: bool = False) -> dict:
    o = motor.calcular(sup)
    M = o["meses"]
    ent = o["entidades"]
    topes = None
    if optim and optim.get("topes"):
        topes = pd.DataFrame(optim["topes"])
    else:
        try:
            topes = pd.concat([optimizar.topes_estructura(sup, o), optimizar.topes_areas(sup, o, 0.0)], ignore_index=True)
        except Exception:
            topes = pd.DataFrame()
    mc = motor.montecarlo(sup, 300) if con_mc else (optim or {}).get("mc_optimo")
    P = optimizar.piso_precio(sup, o)
    reg = optimizar.reglas(sup, o, topes if len(topes) else pd.DataFrame(columns=["tipo", "exceso", "entidad", "tramo_escalones",
                                                                                  "personas_menos", "fijo_actual"]),
                           mc or motor.montecarlo(sup, 150))
    I = o["indicadores"]
    oper = []
    for k, L in C.OPERATIVOS.items():
        serie = I[k] if k in I else None
        if serie is None:
            continue
        v = serie.values
        tope = sup["finanzas"]["caja_minima"] if k == "caja" else L["valor"]
        tol = 1.0 if k == "caja" else 1e-9         # la caja se sostiene exacta en el mínimo: un dólar de redondeo no es romperla
        ok = (v >= tope - tol) if L["sentido"] == ">=" else (v <= tope + tol)
        oper.append({"id": k, "txt": L["txt"], "limite": tope, "sentido": L["sentido"], "unidad": L["unidad"], "valores": _num(v),
                     "meses_fuera": [M[i] for i in range(len(M)) if not ok[i]]})
    # supuestos resumidos por negocio
    neg = []
    for e, n in sup["negocios"].items():
        v = sum(r["venta"] * (1 + r.get("crecimiento", 0)) for r in n["rubros"].values())
        neg.append({"entidad": e, "tipo": n["tipo"], "venta": v, "dias_cobro_medio": float(np.mean(n["dias_cobro"]))})
    E = o["er"]
    flujo_directo = pd.DataFrame({"Cobranzas": o["cobranzas"], "Pagos a proveedores": -o["pagos_proveedores"]}, index=M)
    return {"meta": {k: sup.get(k) for k in ("nombre", "ej", "escenario", "base", "creado", "optimizado", "sd_ventas")},
            "meses": M, "er": _df(E, base.ORDEN_ER), "balance": _df(o["balance"]), "flujo": _df(o["flujo"]),
            "flujo_directo": _df(flujo_directo), "indicadores": _df(I), "operativos": oper,
            "eva": {"anual": o["eva_anual"], "mensual": _num(o["eva"]), "nopat": _num(o["nopat"]), "cargo": _num(o["cargo"]),
                    "capital": _num(o["capital"])},
            "entidades": _registros(ent), "topes": _registros(topes) if len(topes) else [],
            "dotacion": o["dotacion"], "piso_precio": _registros(P), "piso_partes": dict(P.attrs), "reglas": reg,
            "mc": _limpio(mc) if mc else None, "negocios": neg,
            "palancas": [{"id": k, "nombre": v[0], "plazo": v[1], "efecto": v[2], "unidad": v[3], "fuente": v[4],
                          **(sup.get("palancas", {}).get(k) or {"intensidad": 0, "desde": None})} for k, v in motor.PALANCAS.items()],
            "valor_palancas": (optim or {}).get("palancas"),
            "resumen": {"ventas": float(E.Ventas.sum()), "margen_bruto": float(E["Margen bruto"].sum()), "ebitda": float(E.EBITDA.sum()),
                        "ebit": float(E.EBIT.sum()), "resultado_neto": float(E["Resultado neto"].sum()),
                        "estructura_total": float(-E["Estructura total"].sum()), "eva": o["eva_anual"],
                        "caja_min": float(o["caja"].min()), "deuda_max": float(o["deuda"].max()), "mes_deuda_max": M[int(np.argmax(o["deuda"]))],
                        "pn_final": float(o["pn"][-1]), "dotacion": int(sum(o["dotacion"].values())),
                        "capital_medio": float(np.mean(o["capital"]))}}


def detalle_entidad(sup: dict, entidad: str) -> dict:
    o = motor.calcular(sup)
    df = o["resultados"]; d = df[df.entidad == entidad].copy()
    d["grupo"] = control._grupo(d)
    M = o["meses"]
    piv = d.pivot_table(index=["grupo", "detalle", "cuenta"], columns="ym", values="usd", aggfunc="sum").reindex(columns=M).fillna(0.0)
    filas = [{"grupo": g, "detalle": det, "cuenta": cta, "meses": _num(r.values), "total": float(r.sum())}
             for (g, det, cta), r in piv.iterrows()]
    orden = {g: i for i, g in enumerate(control.ORDEN_GRUPO)}
    filas.sort(key=lambda f: (orden.get(f["grupo"], 99), -abs(f["total"])))
    es = sup.get("estructura", {}).get(entidad, {})
    neg = sup["negocios"].get(entidad)
    out = {"entidad": entidad, "tipo": C.TIPO.get(entidad), "meses": M, "filas": filas, "dotacion": es.get("dotacion", []),
           "vendedores_erp": es.get("vendedores_erp", 0), "ajuste": (sup.get("ajustes_estructura") or {}).get(entidad),
           "criterio": C.CRITERIO_TXT.get(C.AREAS.get(entidad, ""), None)}
    if neg:
        out["dias_cobro"] = neg["dias_cobro"]
        out["deudores"] = _num(o["deudores_ent"][entidad])
        out["rubros"] = neg["rubros"]
    return out


def control_version(v: dict) -> dict:
    X = real()
    o = motor.calcular(v["supuestos"])
    c = control.comparar(v["supuestos"], o, X, _dotacion_real())
    M = c["meses"]
    out = {k: c[k] for k in ("meses", "cerrados", "abiertos", "hasta", "cerrado", "generado", "calidad", "explicacion")}
    out["aviso"] = c.get("aviso")
    out["entidad_grupo"] = _registros(c["entidad_grupo"])
    out["cuentas"] = _registros(c["cuentas"][c["cuentas"]["var"].abs() >= 500])
    out["entidad_mes"] = _registros(c["entidad_mes"])
    out["margen"] = _registros(c["margen"]); out["estructura"] = _registros(c["estructura"])
    out["capital"] = _registros(c["capital"]) if len(c["capital"]) else []
    out["caja"] = c["caja"]; out["eva"] = c["eva"]
    for k in ("er", "balance", "flujo"):
        out[k] = {"ppto": _df(c[k]["ppto"]), "real": _df(c[k]["real"])}
    es = c["estimado"]
    out["estimado"] = {"cumplimiento": es.get("cumplimiento"), "factor_resto": es.get("factor_resto"),
                       "er": {k: _num(v) for k, v in es["er"].items()} if "er" in es else None,
                       "ppto": {k: _num(v) for k, v in es["ppto"].items()} if "ppto" in es else None}
    return out


