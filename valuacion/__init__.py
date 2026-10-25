"""Valuación de DESAB por dos métodos que se controlan entre sí.

  · CFROI (Madden / HOLT, «El mapa de Madden»): retorno real sobre activos brutos, ciclo de vida y fade, tasa real derivada del
    mercado con diferenciales; valor = activos existentes + inversiones futuras; fijar la línea; fuentes y usos (figura 3.2).
  · APV (Myers / Vélez-Pareja, «Cuánto vale»): operación sin deuda a Ku + escudo fiscal riesgoso + subsidio del proveedor
    − dificultades financieras; patrimonio como opción (Merton) y descuento por falta de liquidez (Finnerty).

GET  /api/valuacion/cfroi        ?tasa=0.18&cfroi_largo=0.06&g_largo=0.02&fade=0.10&tamano=0.03&nonop=6.5
GET  /api/valuacion/apv          ?rf=&erp=&embi=&tamano=&g_ventas=&g_term=&nonop=&plan_margen_final=&plan_capital_final=&plan_prov=
GET  /api/valuacion/base         de dónde salen los datos y cuándo se leyeron
POST /api/valuacion/releer       relee la base del ERP (bienes de uso, amortizaciones, alquileres, balance); requiere VPN
Los dos motores usan la serie del módulo Rentabilidad: si se regenera esa serie, la valuación se actualiza sola.
"""
from __future__ import annotations

import threading
import time

import nucleo as N
from . import base as B, motor_apv as MA, motor_cfroi as MC

TITULO = "Valuación: CFROI (Madden) y APV"
_cache: dict = {}
_lock = threading.Lock()
_lectura = {"corriendo": False, "paso": None, "error": None, "fin": None}

P_CFROI = ("tasa", "cfroi_largo", "g_largo", "fade", "tamano", "nonop", "lev_max", "pi_e")
P_APV = ("rf", "erp", "embi", "beta_u", "tamano", "iliquidez", "g_ventas", "g_term", "nonop", "lgd", "anios_venta", "pd_liq_igual", "pd_liq_plan", "plan_prov")


def _num(q, k):
    v = q.get(k)
    try:
        return None if v in (None, "") else float(v)
    except ValueError:
        raise ValueError(f"El parámetro {k} tiene que ser un número.")


def _insumos():
    b = B.base(); R = B.serie_rentabilidad()
    ej = max(e for e in R if e in b["cierre"])
    bal = dict(b["balance"]); bal["tc"] = b["tc_junio"].get(bal["ej"], 1.0)
    return b, R, R[ej], bal


def _apv_params(q):
    p = {k: _num(q, k) for k in P_APV}
    p = {k: v for k, v in p.items() if v is not None}
    mf, cf = _num(q, "plan_margen_final"), _num(q, "plan_capital_final")
    if mf is not None or cf is not None:      # el plan llega a su objetivo en tres años, como en la «Quince campañas»
        d = MA.DEF
        if mf is not None:
            m0 = d["plan_margen"][0]; p["plan_margen"] = [m0, (m0 + mf) / 2, mf, mf, mf]
        if cf is not None:
            c0 = d["plan_capital"][0]; p["plan_capital"] = [c0, (c0 + cf) / 2, cf, cf, cf]
    return p


def apv(q: dict) -> dict:
    p = _apv_params(q)
    k = ("apv", tuple(sorted((a, str(b)) for a, b in p.items())), B.CACHE.stat().st_mtime if B.CACHE.exists() else 0)
    if k in _cache:
        return _cache[k]
    b, R, x0, bal = _insumos()
    r = MA.valuar(x0, bal, p)
    r["base"] = dict(ej=x0["ej"], leido=b["leido"], origen=b["origen"], ventas=x0["ventas"], K=x0["K"], Dprov=x0["Dprov"], banco=x0["banco"],
                     i_prov=x0["i_prov"], nopat=x0["nopat_aj"], tc=bal["tc"])
    out = N.limpio(r); _cache[k] = out
    return out


def cfroi(q: dict) -> dict:
    pc = {k: _num(q, k) for k in P_CFROI}
    pa = _apv_params(q)
    k = ("cfroi", tuple(sorted((a, str(b)) for a, b in {**pc, **pa}.items())), B.CACHE.stat().st_mtime if B.CACHE.exists() else 0)
    if k in _cache:
        return _cache[k]
    b, R, x0, bal = _insumos()
    a = MA.valuar(x0, bal, pa)
    cam = MA.caminos(x0, bal, a["params"])
    r = MC.valuar(R, b, cam, {e: a["res"][e]["SUB"] for e in a["res"]}, pc)
    r["apv"] = {e: dict(E=a["res"][e]["E"], E_liq=a["res"][e]["E_liq"], APV=a["res"][e]["APV"], SUB=a["res"][e]["SUB"]) for e in a["res"]}
    r["base"] = dict(ej=x0["ej"], leido=b["leido"], origen=b["origen"])
    out = N.limpio(r); _cache[k] = out
    return out


def _releer(usuario):
    _lectura.update(corriendo=True, error=None, paso="Conectando con la base")
    try:
        B.leer_erp(log=lambda t: _lectura.update(paso=t))
        _cache.clear()
        N.historial(usuario, "valuacion", "releer base del ERP")
    except Exception as e:
        _lectura["error"] = f"{type(e).__name__}: {e}"
    finally:
        _lectura.update(corriendo=False, paso=None, fin=time.strftime("%Y-%m-%d %H:%M"))


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route

    async def h_cfroi(r):
        try:
            return N.ok(await run_in_threadpool(cfroi, dict(r.query_params)))
        except Exception as e:
            return N.err(e)

    async def h_apv(r):
        try:
            return N.ok(await run_in_threadpool(apv, dict(r.query_params)))
        except Exception as e:
            return N.err(e)

    async def h_base(r):
        b = B.base()
        return N.ok(leido=b["leido"], origen=b["origen"], lectura=_lectura, metodo=__doc__.strip())

    async def h_releer(r):
        if not N.edita(r):
            return N.err(PermissionError("Tu perfil sólo puede ver la valuación."), 403)
        with _lock:
            if _lectura["corriendo"]:
                return N.ok(lectura=_lectura)
            yo = getattr(r.state, "usuario", None) or "plataforma"
            threading.Thread(target=_releer, args=(yo,), daemon=True).start()
        return N.ok(lectura=_lectura)
    return [Route("/api/valuacion/cfroi", h_cfroi), Route("/api/valuacion/apv", h_apv), Route("/api/valuacion/base", h_base),
            Route("/api/valuacion/releer", h_releer, methods=["POST"])]
