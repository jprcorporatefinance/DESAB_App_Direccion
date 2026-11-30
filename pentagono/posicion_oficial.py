"""Posición financiera oficial de DESAB: una sola cifra de caja para todas las pantallas y el CFO (29/11/2026).

Pedido de JPR: «¿cuál es la situación, la que plantea el CFO o la que plantea el cash flow directo? No puede diferir una de otra
[…] quiero un planificador óptimo que cierre la estimación y la posición financiera, controlando lo real contra lo estimado».

  Base        caja multiescala validada (tesoreria/caja_multiescala.py): disponible del mayor, real hasta ayer y proyectado con la
              caja por causa hasta el 30/06, deuda con el cronograma validado. Mismo armado que la caja por unidad (_base).
  Parámetros  pentagono/parametros_caja.py (universo, caja mínima, renovación, tasas, tope, control). Nada se fija acá.
  Oficial     base + renovación de los préstamos que vencen según la tabla → saldo mínimo, necesidad = caja mínima − mínimo.
  Banda       error medido del pronóstico del saldo (walk-forward desde 2010, tesoreria_pronostico/resumen.json): P10–P90.
  Puente      de cada cifra que circuló (CFO, flujo de bancos, caja por unidad, corrección del 29/11, financiamiento a 0 %) a la
              oficial, con cada diferencia nombrada.
  Óptimo      programación lineal (scipy HiGHS): elige cuánto de cada palanca (cobro y stock por unidad, Corteva en término,
              rebates, renovar el resto de la deuda, tarjeta agro, tasa 0) y cuánta línea usar cada día para que la caja no baje
              de la mínima, al menor costo financiero menos el EVA que crean las palancas hasta junio. Línea ≤ tope del Director
              AyF; descubierto sólo como holgura (25,69 %); tasa 0 no se precancela; Corteva se paga en término.
  Control     cada foto de la multiescala queda congelada (proy_<fecha>.json, una por día hábil; la del viernes es la de
              referencia). Se compara lo proyectado contra el real del mayor por concepto: desvío > 15 % y > 50 mil va a revisión.

    python -X utf8 -m pentagono.posicion_oficial      -> pentagono/datos/posicion_oficial.json
    GET /api/pentagono/posicion-oficial (?rehacer=1)
"""
from __future__ import annotations

import datetime as dt
import json
import math
import pathlib
import threading
import time
from collections import defaultdict

import numpy as np

RAIZ = pathlib.Path(__file__).resolve().parents[1]
SAL = RAIZ / "pentagono" / "datos" / "posicion_oficial.json"
MS_DIR = RAIZ / "datos" / "tesoreria_multiescala"
_lock = threading.Lock()
_corriendo = {"v": False}

CIFRAS_CITADAS = {      # las cifras que circularon el 27–29/11/2026 (texto del CFO y pantallas), para el puente
    "cfo": {"necesidad": 9_140_000.0, "saldo": -6_190_000.0, "nombre": "CFO (motor causal, sólo bancos)", "cuando": "27/11/2026"},
    "vivo_flujo": {"necesidad": 9_436_334.0, "nombre": "Flujo de bancos día por día (#/vivo-flujo), sin renovar", "cuando": "29/11/2026 mañana"},
    "correccion": {"necesidad": 8_532_000.0, "nombre": "Corrección del 29/11 (renovación 35,7 %, ±30 días)", "cuando": "29/11/2026"},
    "caja_unidades_sin": {"necesidad": 8_282_406.0, "nombre": "Caja por unidad (#/caja-unidades), sin renovar", "cuando": "29/11/2026"},
    "caja_unidades": {"necesidad": 6_178_757.0, "nombre": "Caja por unidad y financiamiento a 0 % (renovando al 103 %, tope 100 %)", "cuando": "29/11/2026"},
}


def _d(s) -> dt.date:
    return s if isinstance(s, dt.date) else dt.date.fromisoformat(str(s)[:10])


def _habil(d: str) -> bool:
    return _d(d).weekday() < 5


def _m(x) -> str:
    return f"{x / 1e6:,.2f} M".replace(",", "X").replace(".", ",").replace("X", ".")


# ---------------------------------------------------------------- base y oficial
def _base():
    from tesoreria import caja_multiescala as M
    from pentagono import caja_unidades as CU
    J = M.leer()
    B = CU._base(J)
    return J, B


def _renovaciones(J: dict, dias_fut: list) -> tuple[dict, list]:
    from pentagono import parametros_caja as PC
    fin = dias_fut[-1]
    flujo, venc = defaultdict(float), []
    for x in (J.get("deuda") or {}).get("instrumentos") or []:
        v = x["vto"]
        if not (dias_fut[0] <= v <= fin):
            continue
        tipo, p = PC.parte_renovacion(x.get("instrumento"), float(x.get("tasa") or 0))
        flujo[v] += float(x["usd"]) * p
        venc.append({"fecha": v, "acreedor": x.get("acreedor"), "instrumento": x.get("instrumento"), "usd": float(x["usd"]),
                     "tasa": float(x.get("tasa") or 0), "tipo": tipo, "parte": p, "renovado": float(x["usd"]) * p, "fuente": x.get("fuente")})
    return dict(flujo), venc


def _resumen(serie: np.ndarray, dias: list, cmin: float) -> dict:
    i = int(np.argmin(serie))
    return {"minimo": float(serie[i]), "fecha_minimo": dias[i], "necesidad": float(cmin - serie[i]),
            "dias_bajo_minimo": int((serie < cmin).sum()), "fin": float(serie[-1])}


def _banda(dias: list, hoy: str) -> tuple[np.ndarray, dict]:
    """σ del error del saldo a h días (MAE × √(π/2)), interpolado entre los horizontes medidos."""
    p = RAIZ / "datos" / "tesoreria_pronostico" / "resumen.json"
    e = json.loads(p.read_text(encoding="utf-8"))["error_saldo"]
    hs = sorted(int(k) for k in e)
    mae = [e[str(h)]["final"]["mae"] * 1e6 for h in hs]
    h = np.array([(_d(d) - _d(hoy)).days for d in dias], float)
    sig = np.interp(h, [0] + hs, [0.0] + mae) * math.sqrt(math.pi / 2)
    return sig, {"horizontes": hs, "mae_usd": mae, "fuente": f"tesoreria_pronostico/resumen.json (walk-forward {json.loads(p.read_text(encoding='utf-8')).get('desde')}→, «final»)"}


# ---------------------------------------------------------------- optimizador
def _palancas(J, B, dias_fut, venc, ejec: float) -> list:
    """Candidatas, cada una con su caja acumulada por día (vector), costo hasta junio y EVA hasta junio."""
    from pentagono import parametros_caja as PC
    CU = json.loads((RAIZ / "datos" / "caja_unidades.json").read_text(encoding="utf-8"))
    n = len(dias_fut); idx = {d: i for i, d in enumerate(dias_fut)}
    frac = (len(dias_fut)) / 365
    hab_mes = defaultdict(list)
    for d in dias_fut:
        if _habil(d):
            hab_mes[d[:7]].append(idx[d])

    def acum_mes(caja_mes: dict) -> np.ndarray:
        f = np.zeros(n)
        for ym, v in (caja_mes or {}).items():
            ds = hab_mes.get(ym) or []
            for i in ds:
                f[i] += float(v) / len(ds)
        return np.cumsum(f)
    out = []
    for p in (CU.get("plan") or {}).get("palancas") or []:
        if p["id"] == "inversiones":      # ya está en el disponible del mayor (FCI y comitentes desde el 23/11): no se suma otra vez
            continue
        out.append({"id": p["id"], "nombre": p["nombre"], "tipo": p.get("tipo"), "responsable": p.get("responsable"),
                    "cum": acum_mes(p.get("caja_mes")) * ejec, "costo": 0.0, "eva_anual": float(p.get("eva") or 0) * ejec,
                    "eva_horizonte": float(p.get("eva") or 0) * ejec * frac, "fuente": "datos/caja_unidades.json (plan por unidad)",
                    "accion": p.get("accion"), "fecha": p.get("fecha")})
    # renovar el resto de los préstamos con tasa (la base ya renueva la parte medida)
    f = np.zeros(n); costo = 0.0; det = []
    for v in venc:
        if v["tipo"] != "prestamo_con_tasa":
            continue
        resto = v["usd"] - v["renovado"]
        if v["fecha"] in idx and resto > 0:
            f[idx[v["fecha"]]] += resto
            costo += resto * v["tasa"] * (_d(dias_fut[-1]) - _d(v["fecha"])).days / 365
            det.append(f"{v['acreedor']} {_m(resto)}")
    if f.any():
        out.append({"id": "renovar_resto", "nombre": "Renovar el resto de los préstamos con tasa que vencen", "tipo": "deuda",
                    "responsable": "Director de Administración y Finanzas", "cum": np.cumsum(f), "costo": costo, "eva_anual": 0.0,
                    "eva_horizonte": 0.0, "fuente": "cronograma validado − parte renovada en la base", "accion": "; ".join(det)})
    # tarjeta agro y un préstamo más a tasa 0 (financiamiento_cero.py)
    try:
        F = json.loads((RAIZ / "pentagono" / "datos" / "financiamiento_cero.json").read_text(encoding="utf-8"))
        from pentagono import financiamiento_cero as FC
        lib = float((F.get("tarjetas") or {}).get("libera_por_millon") or 0) * FC.TARJETA_EJEMPLO / 1e6 * 1e6
        meses = sorted({d[:7] for d in dias_fut if d[:7] > dias_fut[0][:7]})
        out.append({"id": "tarjeta", "nombre": f"Ventas a tarjeta agro en lugar de cuenta corriente ({_m(FC.TARJETA_EJEMPLO)})", "tipo": "cero",
                    "responsable": "Gerente Comercial", "cum": acum_mes({m: lib / len(meses) for m in meses}),
                    "costo": FC.TARJETA_EJEMPLO * PC.TASAS["tarjeta"]["tasa"], "eva_anual": 0.0, "eva_horizonte": 0.0,
                    "fuente": "pentagono/datos/financiamiento_cero.json (tarjetas: libera 0,42 por millón; costo neto 0,37 %)"})
        g = np.zeros(n)
        d0 = next((d for d in dias_fut if d >= f"{_d(dias_fut[0]).year + (_d(dias_fut[0]).month > 2)}-03-01" and _habil(d)), None)
        if d0:
            g[idx[d0]] = FC.TASA0_META_EXTRA
            out.append({"id": "tasa0_extra", "nombre": "Un préstamo más a tasa 0 subsidiado por un proveedor", "tipo": "cero",
                        "responsable": "Gerente de Compras con el Director AyF", "cum": np.cumsum(g), "costo": 0.0, "eva_anual": 0.0,
                        "eva_horizonte": 0.0, "fuente": "financiamiento_cero.py (supuesto: como Industrial y Patagonia en 2025; fecha supuesta 1/3)",
                        "supuesto": True})
    except Exception:  # noqa: BLE001
        pass
    return out


def optimo(s_of: np.ndarray, dias_fut: list, cmin: float, cand: list) -> dict:
    from scipy.optimize import linprog
    from pentagono import parametros_caja as PC
    n, K = len(dias_fut), len(cand)
    kd, rd = PC.TASAS["linea"]["tasa"], PC.TASAS["descubierto"]["tasa"]
    tope = PC.TOPE_LINEA["usd"]
    # variables: x_k (K), L_t (n), D_t (n)
    c = np.r_[[p["costo"] - p["eva_horizonte"] for p in cand], np.full(n, kd / 365), np.full(n, rd / 365)]
    # −(Σ x_k cum_kt + L_t + D_t) ≤ s_t − cmin
    A = np.zeros((n, K + 2 * n))
    for k, p in enumerate(cand):
        A[:, k] = -p["cum"]
    A[np.arange(n), K + np.arange(n)] = -1
    A[np.arange(n), K + n + np.arange(n)] = -1
    b = s_of - cmin
    bounds = [(0, 1)] * K + [(0, tope)] * n + [(0, None)] * n
    r = linprog(c, A_ub=A, b_ub=b, bounds=bounds, method="highs")
    if r.status != 0:
        return {"error": r.message}
    x, L, D = r.x[:K], r.x[K:K + n], r.x[K + n:]
    con = s_of + sum(x[k] * cand[k]["cum"] for k in range(K))
    costo_lin, costo_des = float(L.sum() * kd / 365), float(D.sum() * rd / 365)
    pal = []
    for k, p in enumerate(cand):
        pal.append({"id": p["id"], "nombre": p["nombre"], "tipo": p["tipo"], "responsable": p.get("responsable"), "uso": round(float(x[k]), 4),
                    "caja_a_junio": float(x[k] * p["cum"][-1]), "caja_maxima": float(p["cum"][-1]), "costo": float(x[k] * p["costo"]),
                    "eva_anual": float(x[k] * p["eva_anual"]), "fuente": p["fuente"], "accion": p.get("accion"), "fecha": p.get("fecha"),
                    "supuesto": bool(p.get("supuesto"))})
    pal.sort(key=lambda z: -z["caja_a_junio"])
    i_l = int(np.argmax(L))
    return {"palancas": pal, "linea": {"pico": float(L.max()), "dia_pico": dias_fut[i_l] if L.max() > 1 else None,
                                       "dias_uso": int((L > 1).sum()), "costo": costo_lin, "tasa": kd, "tope": tope,
                                       "serie": [round(float(v)) for v in L]},
            "descubierto": {"pico": float(D.max()), "dias": int((D > 1).sum()), "costo": costo_des, "tasa": rd},
            "saldo_con_palancas": [round(float(v)) for v in con], "saldo_con_todo": [round(float(v)) for v in con + L + D],
            "costo_total": float(sum(p["costo"] for p in pal) + costo_lin + costo_des),
            "eva_anual": float(sum(p["eva_anual"] for p in pal)),
            "objetivo": "mínimo de (costo financiero hasta junio − EVA de las palancas hasta junio) con caja ≥ caja mínima todos los días",
            "restricciones": PC.RESTRICCIONES}


# ---------------------------------------------------------------- control de lo real contra lo estimado
def control(J: dict) -> dict:
    from pentagono import parametros_caja as PC
    ult = J["ultimo_real"]
    nom = {f["id"]: f["nombre"] for f in J["filas_def"]}
    fotos = []
    for p in sorted(MS_DIR.glob("proy_*.json")):
        P = json.loads(p.read_text(encoding="utf-8"))
        f0 = P["foto"]
        if f0 > ult:
            fotos.append({"foto": f0, "viernes": _d(f0).weekday() == 4, "dias_comparados": 0, "conceptos": [], "revisar": 0})
            continue
        dias = sorted({d for d in J["saldo_real"] if f0 <= d <= ult})
        filas, tot_p, tot_r = [], 0.0, 0.0
        for fid in sorted(set(P["filas"]) | set(J["real"])):
            pr = sum((P["filas"].get(fid) or {}).get(d, 0) for d in dias) / 100
            re_ = sum((J["real"].get(fid) or {}).get(d, 0) for d in dias) / 100
            if fid in ("internos", "inversiones"):
                continue
            tot_p += pr; tot_r += re_
            dif = re_ - pr
            if abs(pr) < 1 and abs(re_) < 1:
                continue
            rev = abs(dif) > PC.CONTROL["desvio_usd"] and abs(dif) > PC.CONTROL["desvio_pct"] * max(abs(pr), 1.0)
            filas.append({"id": fid, "nombre": nom.get(fid, fid), "estimado": round(pr), "real": round(re_), "desvio": round(dif),
                          "desvio_pct": (dif / abs(pr)) if abs(pr) > 1 else None, "revisar": rev})
        filas.sort(key=lambda z: -abs(z["desvio"]))
        s_ini = P.get("saldo_inicial_cent", 0) / 100
        s_est = s_ini + tot_p
        s_real = J["saldo_real"].get(ult, 0) / 100
        fotos.append({"foto": f0, "viernes": _d(f0).weekday() == 4, "hecha": P.get("hecha"), "desde": dias[0] if dias else None,
                      "hasta": dias[-1] if dias else None, "dias_comparados": len(dias), "saldo_estimado": round(s_est),
                      "saldo_real": round(s_real), "desvio_saldo": round(s_real - s_est), "conceptos": filas,
                      "revisar": sum(1 for x in filas if x["revisar"])})
    ref = next((f for f in reversed(fotos) if f["viernes"] and f["dias_comparados"]), None) or next(
        (f for f in reversed(fotos) if f["dias_comparados"]), None)
    return {"fotos": fotos, "referencia": ref["foto"] if ref else None, "ultimo_real": ult, "umbral": PC.CONTROL,
            "nota": ("Cada día hábil la caja multiescala congela su proyección (proy_<fecha>.json); la del viernes es la de referencia de la "
                     "semana. Se compara lo proyectado contra el real del mayor de Clarion, por concepto, desde la foto hasta ayer."),
            "fuente": "datos/tesoreria_multiescala/proy_*.json contra caja_multiescala.json (real)"}


# ---------------------------------------------------------------- puente entre vistas
def puente(N_of, N_ms0, N_causal, N_fb, N_fb_sin, venc, fecha_min, CU, F, a_conciliar) -> list:
    # efectos de renovación hasta el día del mínimo
    def ren(pfun):
        return sum(pfun(v) * v["usd"] for v in venc if v["fecha"] <= fecha_min)
    p_of = lambda v: v["parte"]                                             # noqa: E731
    r_of = ren(p_of)
    r_100 = ren(lambda v: 1.0 if v["tipo"] == "prestamo_con_tasa" else 0.0)
    r_357 = ren(lambda v: 0.357)
    out = []
    c = CIFRAS_CITADAS
    out.append({"id": "cfo", "nombre": c["cfo"]["nombre"], "cifra": c["cfo"]["necesidad"], "cuando": c["cfo"]["cuando"], "pasos": [
        {"paso": "Misma foto recalculada hoy (endosos, comportamiento y parámetros del día)", "valor": N_causal - c["cfo"]["necesidad"]},
        {"paso": "Universo y horizonte: de sólo bancos a todo el disponible del mayor (caja, fondos y FCI), arranque del mayor de ayer y proyección al 30/06", "valor": N_ms0 - N_causal},
        {"paso": f"Renovación de préstamos según la tabla única (con tasa al {venc[0]['parte'] if venc else 0:.0%} si aplica; tasa 0 y pagarés se pagan)", "valor": -r_of}]})
    out.append({"id": "vivo_flujo", "nombre": c["vivo_flujo"]["nombre"], "cifra": c["vivo_flujo"]["necesidad"], "cuando": c["vivo_flujo"]["cuando"], "pasos": [
        {"paso": "Misma pantalla hoy, sin renovar (cambios del día)", "valor": N_fb_sin - c["vivo_flujo"]["necesidad"]},
        {"paso": "Renovación según la tabla única (ya aplicada en la pantalla)", "valor": N_fb - N_fb_sin},
        {"paso": "Universo: de sólo bancos (foto de la mañana) a todo el disponible del mayor; motor causal con caja", "valor": N_of - N_fb}]})
    out.append({"id": "correccion", "nombre": c["correccion"]["nombre"], "cifra": c["correccion"]["necesidad"], "cuando": c["correccion"]["cuando"], "pasos": [
        {"paso": "Renovación: de 35,7 % (±30 días, con ajustes contables) sobre todo, a la tabla única (préstamo por préstamo ±90 días; tasa 0 y pagaré se pagan)", "valor": r_357 - r_of},
        {"paso": "Cambios del día en la pantalla", "valor": N_fb - (c["correccion"]["necesidad"] + r_357 - r_of)},
        {"paso": "Universo: de sólo bancos a todo el disponible del mayor", "valor": N_of - N_fb}]})
    nb, nc = c["caja_unidades_sin"]["necesidad"], c["caja_unidades"]["necesidad"]
    out.append({"id": "caja_unidades_sin", "nombre": c["caja_unidades_sin"]["nombre"], "cifra": nb, "cuando": c["caja_unidades_sin"]["cuando"], "pasos": [
        {"paso": "Cambios entre su corrida y la de hoy", "valor": N_ms0 - nb},
        {"paso": "Renovación según la tabla única", "valor": -r_of}]})
    out.append({"id": "caja_unidades", "nombre": c["caja_unidades"]["nombre"], "cifra": nc, "cuando": c["caja_unidades"]["cuando"], "pasos": [
        {"paso": "Cambios entre su corrida y la de hoy", "valor": (N_ms0 - r_100) - nc},
        {"paso": "Renovación: de 100 % de los préstamos con tasa (altas ÷ cancelaciones de 12 meses, que cuenta deuda nueva) a la parte medida préstamo por préstamo", "valor": r_100 - r_of}]})
    for v in out:
        v["llega"] = v["cifra"] + sum(p["valor"] for p in v["pasos"])
        v["cierra"] = abs(v["llega"] - N_of) < 1000
    return out


# ---------------------------------------------------------------- armado
def construir(ejecucion: float = 1.0, con_flujo: bool = True) -> dict:
    from pentagono import parametros_caja as PC
    t0 = time.time()
    J, B = _base()
    cmin = PC.CAJA_MINIMA["usd"]
    ms_cmin = J["caja_minima_cent"] / 100
    ult = B["ult"]
    dias_fut = [d for d in B["dias"] if d > ult]
    s_base = np.array([B["saldo"][d] for d in dias_fut], float)
    flujo_ren, venc = _renovaciones(J, dias_fut)
    ren_cum = np.cumsum([flujo_ren.get(d, 0.0) for d in dias_fut])
    s_of = s_base + ren_cum
    res0, res = _resumen(s_base, dias_fut, cmin), _resumen(s_of, dias_fut, cmin)
    sig, banda_info = _banda(dias_fut, ult)
    z = 1.2816
    # foto de Tesorería contra el disponible del mayor (a conciliar; no se suma)
    try:
        from pentagono import flujo_bancos as FB
        r = FB._causal()
        si = r.get("saldo_inicial") or {}
        foto_total = float(si.get("usado") or 0) + float(si.get("caja") or 0) + float(si.get("inversiones") or 0)
        N_causal = cmin - float(min((r.get("saldo") or {}).values())) if isinstance(r.get("saldo"), dict) and r.get("saldo") else None
    except Exception:  # noqa: BLE001
        r, si, foto_total, N_causal = {}, {}, None, None
    if N_causal is None:
        N_causal = cmin - float(((J.get("causal") or {}).get("minimo") or {}).get("usd") or 0)
    disp_mayor = B["saldo"][ult]
    a_conciliar = {"foto_tesoreria": foto_total, "bancos_foto": si.get("usado"), "caja_foto": si.get("caja"), "inversiones_foto": si.get("inversiones"),
                   "disponible_mayor": disp_mayor, "dia_mayor": ult, "diferencia": (foto_total - disp_mayor) if foto_total is not None else None,
                   "regla": "No se suma: la foto de la mañana (extractos y comitentes) contra el mayor de ayer. Se suma cuando se registra en Clarion."}
    # flujo de bancos (misma tabla de renovación)
    N_fb = N_fb_sin = None
    if con_flujo:
        try:
            from pentagono import flujo_bancos as FB
            D = FB.calcular("base")
            N_fb = float(D["deuda"]["pico"])
            cr = (D["deuda"].get("cronograma") or {})
            dp = D["deuda"].get("dia_pico") or dias_fut[-1]
            N_fb_sin = N_fb + sum(v["renovado_base_usd"] for v in cr.get("vencimientos") or [] if v["fecha"] <= dp)
        except Exception as e:  # noqa: BLE001
            N_fb = N_fb_sin = None
            print("flujo de bancos:", e)
    CU = json.loads((RAIZ / "datos" / "caja_unidades.json").read_text(encoding="utf-8"))
    try:
        F = json.loads((RAIZ / "pentagono" / "datos" / "financiamiento_cero.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        F = {}
    P = puente(res["necesidad"], res0["necesidad"], N_causal, N_fb if N_fb is not None else res["necesidad"],
               N_fb_sin if N_fb_sin is not None else res0["necesidad"], venc, res["fecha_minimo"], CU, F, a_conciliar)
    cand = _palancas(J, B, dias_fut, venc, ejecucion)
    OP = optimo(s_of, dias_fut, cmin, cand)
    CT = control(J)
    avisos = []
    if abs(ms_cmin - cmin) > 1:
        avisos.append(f"La caja mínima de la multiescala ({_m(ms_cmin)}) no es la de la tabla ({_m(cmin)}).")
    inv = next((p for p in (CU.get("plan") or {}).get("palancas") or [] if p["id"] == "inversiones"), None)
    if inv:
        avisos.append(f"La caja por unidad y el financiamiento a 0 % suman «rescatar inversiones» {_m(inv['caja_anual'])} como palanca, pero desde el "
                      "23/11 los FCI y comitentes ya están en el disponible de la multiescala: se cuentan dos veces. La posición oficial no la suma.")
    for nom_, v_ in (("caja por unidad", float(CU["corregida"]["necesidad"])),
                     ("financiamiento a 0 %", float((F.get("necesidad") or {}).get("corregida") or 0) if isinstance(F.get("necesidad"), dict) else None)):
        if v_ is not None and abs(v_ - res["necesidad"]) > 1000:
            avisos.append(f"La pantalla de {nom_} muestra {_m(v_)} y la oficial {_m(res['necesidad'])}: falta regenerarla con la foto de hoy.")
    out = {"generado": dt.datetime.now().isoformat(timespec="seconds"), "segundos": None, "foto": J["foto"], "ultimo_real": ult,
           "multiescala_generada": J.get("generado"), "parametros": PC.tabla(), "caja_minima": cmin,
           "oficial": {**res, "saldo_inicial": float(disp_mayor), "renovado_hasta_minimo": float(sum(v["renovado"] for v in venc if v["fecha"] <= res["fecha_minimo"])),
                       "renovado_total": float(sum(v["renovado"] for v in venc)), "vencimientos": venc},
           "sin_renovar": res0,
           "serie": {"dias": dias_fut, "saldo": [round(float(v)) for v in s_of], "saldo_sin_renovar": [round(float(v)) for v in s_base],
                     "p10": [round(float(v)) for v in s_of - z * sig], "p90": [round(float(v)) for v in s_of + z * sig],
                     "real_previo": {d: round(B["saldo"][d]) for d in B["dias"] if d <= ult and d >= (_d(ult) - dt.timedelta(days=60)).isoformat()}},
           "banda": {**banda_info, "z": z, "nota": "P10–P90 con el error medido del pronóstico del saldo; cuando haya 60 días de fotos congeladas se reemplaza por el error propio de esta proyección."},
           "riesgo": {"necesidad_p90": float(cmin - (s_of - z * sig).min()), "necesidad_p10": float(cmin - (s_of + z * sig).min())},
           "puente": P, "a_conciliar": a_conciliar, "optimo": OP, "control": CT, "ejecucion": ejecucion, "avisos": avisos,
           "otras": {"flujo_bancos": N_fb, "flujo_bancos_sin_renovar": N_fb_sin, "causal_solo_bancos": N_causal,
                     "caja_unidades_sin": float(CU["base"]["necesidad"]), "caja_unidades_100": float(CU["corregida"]["necesidad"]),
                     "financiamiento_cero": float((F.get("necesidad") or {}).get("corregida") or 0) if isinstance(F.get("necesidad"), dict) else None},
           "metodo": __doc__}
    out["segundos"] = round(time.time() - t0, 1)
    import nucleo as N
    out = N.limpio(out)
    SAL.parent.mkdir(parents=True, exist_ok=True)
    SAL.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def leer(rehacer: bool = False) -> dict:
    if rehacer or not SAL.exists():
        with _lock:
            if _corriendo["v"]:
                raise RuntimeError("Se está armando la posición oficial: probá en un minuto.")
            _corriendo["v"] = True
        try:
            return construir()
        finally:
            _corriendo["v"] = False
    o = json.loads(SAL.read_text(encoding="utf-8"))
    ms = MS_DIR / "caja_multiescala.json"
    if ms.exists() and json.loads(ms.read_text(encoding="utf-8")).get("generado") != o.get("multiescala_generada") and not _corriendo["v"]:
        o["aviso_actualizar"] = "Hay una caja multiescala más nueva: tocá «Rehacer» para recalcular la posición oficial."
    return o


def resumen_cfo() -> dict:
    """Lo que lee la herramienta posicion_caja del CFO: la cifra única y de dónde sale."""
    o = leer()
    of = o["oficial"]
    return {"necesidad_oficial": round(of["necesidad"]), "saldo_minimo": round(of["minimo"]), "fecha_minimo": of["fecha_minimo"],
            "caja_minima": o["caja_minima"], "renovado_hasta_minimo": round(of["renovado_hasta_minimo"]),
            "necesidad_sin_renovar": round(o["sin_renovar"]["necesidad"]), "rango_p10_p90": [round(o["riesgo"]["necesidad_p10"]), round(o["riesgo"]["necesidad_p90"])],
            "plan_optimo": {"costo": round(o["optimo"].get("costo_total") or 0), "eva_anual": round(o["optimo"].get("eva_anual") or 0),
                            "linea_pico": round((o["optimo"].get("linea") or {}).get("pico") or 0)},
            "generado": o["generado"], "foto": o["foto"], "pantalla": "/pentagono/#/posicion-oficial",
            "regla": "Única cifra de caja de DESAB (pentagono/posicion_oficial.py con pentagono/parametros_caja.py). No citar otras."}


def rutas():
    from starlette.requests import Request
    from starlette.responses import JSONResponse
    from starlette.routing import Route
    from starlette.concurrency import run_in_threadpool

    async def api(r: Request):
        try:
            o = await run_in_threadpool(leer, r.query_params.get("rehacer") == "1")
            return JSONResponse(o)
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"error": f"{type(e).__name__}: {e}"}, status_code=500)

    async def api_opt(r: Request):      # re-optimiza con otra ejecución de las palancas (0–1), sin rehacer la base
        try:
            ej = max(0.0, min(1.0, float(r.query_params.get("ejecucion") or 1)))

            def f():
                from pentagono import parametros_caja as PC
                J, B = _base()
                ult = B["ult"]; dias_fut = [d for d in B["dias"] if d > ult]
                s_base = np.array([B["saldo"][d] for d in dias_fut], float)
                fr, venc = _renovaciones(J, dias_fut)
                s_of = s_base + np.cumsum([fr.get(d, 0.0) for d in dias_fut])
                import nucleo as N
                return N.limpio(optimo(s_of, dias_fut, PC.CAJA_MINIMA["usd"], _palancas(J, B, dias_fut, venc, ej)))
            return JSONResponse(await run_in_threadpool(f))
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"error": f"{type(e).__name__}: {e}"}, status_code=500)
    return [Route("/api/pentagono/posicion-oficial", api), Route("/api/pentagono/posicion-oficial/optimo", api_opt)]


if __name__ == "__main__":
    o = construir()
    of = o["oficial"]
    print("oficial", _m(of["necesidad"]), of["fecha_minimo"], "min", _m(of["minimo"]), "sin renovar", _m(o["sin_renovar"]["necesidad"]), "s", o["segundos"])
    for v in o["puente"]:
        print(v["id"], _m(v["cifra"]), [(_m(p["valor"])) for p in v["pasos"]], "→", _m(v["llega"]), v["cierra"])
    op = o["optimo"]
    print("optimo costo", round(op.get("costo_total", 0)), "eva", round(op.get("eva_anual", 0)), "linea", op.get("linea", {}).get("pico"), op.get("descubierto"))
    for p in op.get("palancas", []):
        print("  ", p["id"], p["uso"], _m(p["caja_a_junio"]), round(p["costo"]), round(p["eva_anual"]))
    print("a conciliar", o["a_conciliar"])
    print("control", o["control"]["referencia"], [(f["foto"], f["dias_comparados"], f.get("desvio_saldo"), f["revisar"]) for f in o["control"]["fotos"]])
    print("avisos", o["avisos"])
