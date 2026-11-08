"""Tesorería · planificador de caja: arma la respuesta de /api/tesoreria/planificador.

Junta tres cosas: la proyección diaria con lo ya comprometido (servicio.proyeccion), la historia diaria de caja y banco por
familia (historia.py) y el motor de decisión (prediccion.decidir). Todo en USD al TC de la foto.

Tres formas de armar el centro (la línea esperada del saldo), a elegir en pantalla:

* «mixto» (por defecto): lo firme sale de la proyección de Tesorería y lo variable, de la historia.
    - Firme (fechas y montos ciertos): cheques propios que se debitan, deuda financiera y préstamos, y las reglas recurrentes
      de sueldos, impuestos y gastos.
    - Cheques de terceros: lo que dice la cartera, pero nunca menos que el ritmo histórico (en cartera sólo están los
      cheques ya recibidos; después llegan otros).
    - Variable (depende de la actividad futura): cobranzas, pagos a proveedores y otros salen del ritmo histórico por
      día de la semana y parte del mes.
* «historia»: todo con el ritmo histórico.
* «partidas»: sólo la proyección de Tesorería (hoy en revisión: con los datos reales los proveedores vencidos dan
  más de 100 millones de USD a pagar en 6 meses contra 16 M de pagos reales en el mismo plazo).

La banda de riesgo (P10-P90) sale siempre de la historia (prediccion.banda), calibrada contra los últimos 12 meses.
"""
from __future__ import annotations

import datetime as dt
import json

import numpy as np

from . import calculo, historia, prediccion as PR, servicio as S

_cache_cal = {"sello": None, "cal": None}

FAMILIA_DE = {"cobranza_clientes": "CLI", "ventas_contado": "CLI", "venta_granos": "CLI",
              "cheques_cartera": "VAL", "cheques_depositados": "VAL", "tarjetas_transf": "VAL",
              "proveedores": "PRO", "cheques_propios": "CPR", "impuestos": "FIS", "sueldos": "SUE",
              "gastos_operativos": "GAS", "prestamos_ingreso": "FIN", "deuda_financiera": "FIN",
              "otros_ingresos": "OTR", "inversiones": "OTR", "retiros": "OTR"}
FIRMES = ("CPR", "FIN", "SUE", "FIS", "GAS")        # fechas y montos ciertos: salen de la proyección
MODOS = ("causal", "mixto", "historia", "partidas")
# 07/11/2026: el centro por defecto es «causal» = la Proyección de Tesorería (caja_causal.py): saldo de BANCOS desde los
# comprobantes y el comportamiento real de cada contraparte. Un solo número de caja en toda la plataforma.
FAMILIA_CAUSAL = {"cob_banco": "CLI", "vta_nueva": "CLI", "granos": "CLI", "cob_cheque_dep": "VAL", "cartera_dep": "VAL", "vta_nueva_chq": "VAL", "cpra_nueva_chp": "CPR",
                  "prov_transf": "PRO", "prov_cheque": "PRO", "cpra_nueva": "PRO", "chp": "CPR", "deuda": "FIN",
                  "sue": "SUE", "fis": "FIS", "gas": "GAS", "otr": "OTR"}


def _causal_por_familia(fechas):
    """({familia: np.array por día}, saldo inicial de bancos, bancos) desde caja_causal (USD)."""
    from . import caja_causal as K
    r = K.calcular_memo()
    if r.get("vacio"):
        return None
    idx = {f: i for i, f in enumerate(fechas)}
    out = {}
    for fila in r["filas"]:
        if not fila["banco"]:
            continue
        fam = FAMILIA_CAUSAL.get(fila["id"], "OTR")
        a = out.setdefault(fam, np.zeros(len(fechas)))
        for d, v in fila["dias"].items():
            if d in idx:
                a[idx[d]] += v
    return out, float(r["saldo_inicial"]["usado"]), float(r["saldo_inicial"]["total_bancos"]), r


def _calibracion(neto, feriados):
    est = historia.estado()
    sello = (est["hasta"], est["dias"])
    if _cache_cal["sello"] != sello:
        fechas, v = PR.serie_habiles(neto, feriados)
        _cache_cal.update(sello=sello, cal=PR.calibrar(fechas, v, feriados))
    return _cache_cal["cal"]


def _versiones():
    return {f: json.loads(r) for f, r in S.q("SELECT fecha, resumen FROM versiones ORDER BY fecha")}


def _firme_por_familia(D, tc):
    """{familia: np.array por día} con lo que dice la proyección de Tesorería (USD)."""
    out = {}
    for i, d in enumerate(D):
        for c, v in d["conceptos"].items():
            f = FAMILIA_DE.get(c, "OTR")
            out.setdefault(f, np.zeros(len(D)))[i] += v / tc
    return out


def _centro(modo, saldo0, D, tc, esp, firme):
    """Flujo diario por familia según el modo y saldo al cierre de cada día."""
    n = len(D)
    fam = {}
    if modo == "partidas":
        fam = {f: a.copy() for f, a in firme.items()}
    elif modo == "historia":
        fam = {f: a.copy() for f, a in esp.items()}
    else:
        for f in set(esp) | set(firme):
            if f in FIRMES:
                fam[f] = firme.get(f, np.zeros(n)).copy()
            elif f == "VAL":
                fam[f] = np.maximum(firme.get(f, np.zeros(n)), esp.get(f, np.zeros(n)))
            else:
                fam[f] = esp.get(f, np.zeros(n)).copy()
    flujo = sum(fam.values()) if fam else np.zeros(n)
    return fam, saldo0 + np.cumsum(flujo)


def calcular(dias=28, criterio="prudente", caja_min=None, tna_inv=None, tna_fin=None, eventos=None, anticipacion=None, centro="causal"):
    res = S.proyeccion()
    if res is None:
        return {"vacio": True, "mensaje": "Todavía no hay foto del día: tocá Actualizar."}
    P = S.parametros()
    modo = centro if centro in MODOS else "causal"
    tc = float(res["tc"] or 1)
    dias = max(7, min(int(dias), 90))
    fer = list(P.get("feriados") or calculo.FERIADOS_BASE)
    tna_inv = float(P["tna_inversion"] if tna_inv is None else tna_inv)
    tna_fin = float(P["tna_financiamiento"] if tna_fin is None else tna_fin)
    caja_min = float(caja_min) if caja_min not in (None, "") else float(res["parametros"]["colchon_minimo"]) / tc
    linea = float(res["parametros"].get("linea_credito") or 0) / tc
    ant = int(P["anticipacion_dias_habiles"] if anticipacion is None else anticipacion)
    D = res["dias"][:dias]
    F = [dt.date.fromisoformat(d["fecha"]) for d in D]
    saldo0 = res["cierre"]["saldo_inicial"] / tc

    # --- historia
    fam_h = historia.familias()
    neto = historia.serie(fam_h)
    fechas_h, v = PR.serie_habiles(neto, fer)
    riesgo_ok = len(v) >= 250
    esp = PR.esperado_familias(fam_h, F, fer) if riesgo_ok else {}
    firme = _firme_por_familia(D, tc)
    if modo != "partidas" and not riesgo_ok:
        modo = "partidas"          # sin historia no hay con qué armar el centro histórico
    causal = _causal_por_familia([d["fecha"] for d in D]) if modo == "causal" else None
    if modo == "causal" and causal is None:
        modo = "mixto"
    if causal:
        fam_dia, saldo0, en_bancos, rc = causal[0], causal[1], causal[2], causal[3]
        if caja_min in (None, ""):
            caja_min = float(rc["caja_minima"])
        centro_ = saldo0 + np.cumsum(sum(fam_dia.values()) if fam_dia else np.zeros(len(D)))
    else:
        fam_dia, centro_ = _centro(modo, saldo0, D, tc, esp, firme)
    _, historico = _centro("historia", saldo0, D, tc, esp, firme) if esp else (None, np.full(len(D), saldo0))

    # --- movimientos que el usuario quiere probar (entran al saldo desde su fecha)
    evs = []
    for e in eventos or []:
        try:
            f, imp = dt.date.fromisoformat(str(e["fecha"])[:10]), float(e["importe"])
        except Exception:
            continue
        evs.append({"fecha": f.isoformat(), "importe": imp, "nota": str(e.get("nota") or "")[:80]})
        centro_ = centro_ + np.array([imp if x >= f else 0.0 for x in F])

    # --- riesgo medido en la historia
    cal = _calibracion(neto, fer) if len(v) else {"bloque": 10, "ok": False, "detalle": [], "motivo": "Todavía no hay historia de caja."}
    if riesgo_ok:
        factor = PR.intensidad_por_mes(fechas_h, v)
        z = PR.estandarizada(fechas_h, v, factor)
        lo, med, hi = PR.banda(z, F, set(fer), factor, bloque=cal["bloque"], escala=float(P.get("escala_riesgo") or 1.0))
    else:
        factor, lo, med, hi = {m: 1.0 for m in range(1, 13)}, np.zeros(len(F)), np.zeros(len(F)), np.zeros(len(F))
    p10, p90 = centro_ + lo, centro_ + hi

    # --- decisiones (sólo se puede colocar lo que está en caja y bancos: lo ya invertido no se vuelve a invertir)
    capas = {}
    for c in res.get("capas") or []:
        capas[c["capa"]] = capas.get(c["capa"], 0.0) + float(c["saldo"]) / tc
    en_cb, en_inv = capas.get("CB"), capas.get("IN", 0.0)
    if causal:
        en_cb = en_bancos      # sólo bancos (caja e inversiones aparte, como en la Proyección)
    dec = PR.decidir([d["fecha"] for d in D], centro_, p10, p90, saldo0, caja_min, tna_inv, tna_fin, linea=linea,
                     criterio=criterio, anticipacion=ant, feriados=fer, tope=en_cb)
    flujo_dia = np.diff(np.concatenate([[saldo0], centro_]))
    filas = []
    for i, d in enumerate(D):
        comp = sorted(((historia.NOMBRES.get(f, f), float(a[i])) for f, a in fam_dia.items() if abs(a[i]) > 1), key=lambda kv: -abs(kv[1]))[:4]
        estado = "falta" if centro_[i] < caja_min else ("alerta" if p10[i] < caja_min else "ok")
        filas.append({
            "fecha": d["fecha"], "habil": d["habil"], "neto": float(flujo_dia[i]),
            "ingresos": float(sum(a[i] for a in fam_dia.values() if a[i] > 0)),
            "egresos": float(-sum(a[i] for a in fam_dia.values() if a[i] < 0)),
            "saldo": float(centro_[i]), "p10": float(p10[i]), "p90": float(p90[i]),
            "historico": float(historico[i]), "estado": estado,
            "top": [{"n": n_, "v": v_} for n_, v_ in comp],
        })
    ruta = np.array(p10 if criterio == "prudente" else centro_)
    primera = next((f["fecha"] for f in filas if (f["p10"] if criterio == "prudente" else f["saldo"]) < caja_min), None)
    seg = PR.seguimiento(_versiones(), fer)
    est = historia.estado()
    return {
        "vacio": False, "demo": bool(res.get("demo")), "fecha": res["fecha"], "hasta": filas[-1]["fecha"], "tc": tc,
        "dias_horizonte": dias, "criterio": criterio, "centro": modo,
        "parametros": {"caja_min": caja_min, "tna_inversion": tna_inv, "tna_financiamiento": tna_fin, "linea": linea,
                       "anticipacion": ant, "caja_min_fuente": res["parametros"].get("colchon_fuente", "")},
        "saldo_hoy": saldo0, "en_caja_bancos": en_cb, "en_inversiones": en_inv, "dias": filas, "eventos": evs, **dec,
        "kpis": {"minimo": float(centro_.min()), "minimo_fecha": filas[int(centro_.argmin())]["fecha"],
                 "minimo_prudente": float(p10.min()), "minimo_prudente_fecha": filas[int(p10.argmin())]["fecha"],
                 "primer_faltante": primera, "saldo_fin": float(centro_[-1]),
                 "libre_7d": next((e["libre"] for e in dec["escalera"] if e["plazo"] == 7), 0.0),
                 "rend_7d": next((e["rendimiento"] for e in dec["escalera"] if e["plazo"] == 7), 0.0),
                 "ruta_min": float(ruta.min())},
        "riesgo": {"ok": riesgo_ok, "bloque": cal.get("bloque"), "calibracion": cal, "historia": est,
                   "intensidad": {str(m): round(x, 2) for m, x in factor.items()}},
        "seguimiento": seg,
        "proyeccion_validada": bool(res["parametros"].get("proyeccion_validada", False)),
    }
