"""Riesgo de la caja bancaria y decisión de liquidez (27/11/2026, pedido de JPR para el Flujo de bancos). Todo en USD.

1. ABANICO. Monte Carlo sobre el flujo diario de la caja por causa, separado por certeza y por sentido:
     firme     cheques propios emitidos, deuda con cronograma, cheques de terceros en cartera (sólo el riesgo de rechazo)
     probable  facturas emitidas de clientes y proveedores con la fecha de su conducta de pago, liquidaciones de granos a cobrar,
               sueldos e impuestos (fecha cierta, monto estimado)
     posible   ventas y compras sin factura, gastos, otros y el escenario
   Cada mes y cada grupo (cobros / pagos) lleva un multiplicador aleatorio N(1, σ); cobros y pagos «posibles» se mueven juntos
   (ρ) porque se compensan con los endosos. σ NO es un supuesto: se calibra para que el desvío del saldo simulado a 30, 90 y 180
   días reproduzca el error medido del pronóstico de caja (walk-forward con 170 cortes desde 2011, `datos/tesoreria_pronostico/
   resumen.json`, error_saldo «final»: MAE → σ = MAE × √(π/2)).
   Salida: P10, P50, P90 y media del saldo por día, probabilidad de estar bajo la caja mínima y el «punto de riesgo»
   (primer día en que el P10 cae bajo la caja mínima, y bajo cero).

2. DECISIÓN DE LIQUIDEZ. Sobre los mismos futuros (números aleatorios comunes) se evalúan estrategias:
     · todo a la vista (referencia);
     · el excedente sobre la caja mínima en dólares invertidos a 48 h;
     · plazo fijo o caución a 30 días por un monto (inmoviliza la plata);
     · FCI de dinero en pesos (rinde en USD lo que diga la posición óptima, con su riesgo cambiario);
     · descontar cheques de la cartera (entra hoy, se paga la tasa y se pierde la entrada al vencimiento).
   El faltante contra la caja mínima de cada día se cubre con la fuente más barata disponible, en este orden:
     diferir pagos a proveedores que toleran atrasos (tasa implícita del proveedor, canónica; capacidad = deuda abierta con
     proveedores de clase «tolera» en la caja por causa) → línea bancaria comprometida (tasa efectiva de la cartera, canónica;
     hasta la línea) → descuento de cheques (tasa: SUPUESTO editable) → descubierto (tasa: SUPUESTO editable).
   Para 30, 60, 90 días y hasta el cierre: rendimiento esperado, costo esperado del faltante, neto, probabilidad de quedar bajo
   la caja mínima y de descubierto, días esperados bajo la mínima y efecto en el resultado neto (× (1 − t)). En la medición
   oficial del EVA el resultado financiero no entra al NOPAT ni la caja al capital: el EVA oficial no cambia; cambia el resultado
   neto y, por el costo del faltante, la deuda.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import pathlib

import numpy as np

import nucleo as N

RAIZ = pathlib.Path(__file__).resolve().parent.parent
SUPUESTOS = {
    "rechazo_cheques": (0.01, "Tasa de rechazo de cheques de terceros: los rechazos no están cargados en el ERP; supuesto editable."),
    "tasa_descuento_cheques": (0.09, "Tasa anual en USD de descontar cheques de la cartera: supuesto editable (confirmar con los bancos)."),
    "tasa_descubierto": (0.15, "Tasa anual en USD del descubierto por encima de la línea: supuesto editable."),
    "rho_posible": (0.6, "Correlación entre cobros y pagos «posibles» (se compensan con endosos, APRENDIZAJE de tesorería): supuesto."),
    }
HORIZONTES = (30, 60, 90)


def _error_medido() -> dict:
    p = RAIZ / "datos" / "tesoreria_pronostico" / "resumen.json"
    try:
        e = json.loads(p.read_text(encoding="utf-8"))["error_saldo"]
        return {int(h): float(v["final"]["mae"]) * 1e6 for h, v in e.items() if "final" in v}
    except Exception:  # noqa: BLE001
        return {}


def _grupos(D: dict) -> dict:
    pc = (D.get("proyeccion") or {}).get("por_cert") or {}
    n = len(D["proyeccion"]["dias"])
    z = np.zeros(n)
    g = {k: np.array(v, float) for k, v in pc.items()}
    return {"firme_cob": g.get("firme|cobros", z), "firme_pag": g.get("firme|pagos", z),
            "prob_cob": g.get("probable|cobros", z), "prob_pag": g.get("probable|pagos", z),
            "pos_cob": g.get("posible|cobros", z) + np.maximum(g.get("posible|escenario", z), 0),
            "pos_pag": g.get("posible|pagos", z) + np.minimum(g.get("posible|escenario", z), 0)}


def _multiplicadores(rng, n_sim: int, n_mes: int, s_pos: float, sup: dict, s_prob: float | None = None):
    rho = sup["rho_posible"]
    s_prob = s_pos * sup["sigma_probable_sobre_posible"] if s_prob is None else s_prob
    comun = rng.standard_normal((n_sim, n_mes))
    e1, e2 = rng.standard_normal((n_sim, n_mes)), rng.standard_normal((n_sim, n_mes))
    pos_cob = 1 + s_pos * (math.sqrt(rho) * comun + math.sqrt(1 - rho) * e1)
    pos_pag = 1 + s_pos * (math.sqrt(rho) * comun + math.sqrt(1 - rho) * e2)
    prob_cob = 1 + s_prob * rng.standard_normal((n_sim, n_mes))
    prob_pag = 1 + s_prob * rng.standard_normal((n_sim, n_mes))
    p = sup["rechazo_cheques"]
    firme_cob = 1 - rng.binomial(20, p, (n_sim, n_mes)) / 20.0          # rechazo por mes (≈ 20 lotes de cheques)
    return {"firme_cob": firme_cob, "firme_pag": np.ones((n_sim, n_mes)), "prob_cob": np.maximum(prob_cob, 0),
            "prob_pag": np.maximum(prob_pag, 0), "pos_cob": np.maximum(pos_cob, 0), "pos_pag": np.maximum(pos_pag, 0)}


def _flujos_sim(G: dict, mes_idx: np.ndarray, M: dict) -> np.ndarray:
    """Flujo diario simulado (n_sim × n_días)."""
    out = 0.0
    for k, serie in G.items():
        out = out + M[k][:, mes_idx] * serie[None, :]
    return out


def simular(D: dict, n_sim: int = 2000, semilla: int = 2026, sup: dict | None = None) -> dict:
    sup = {k: v[0] for k, v in SUPUESTOS.items()} | (sup or {})
    P = D["proyeccion"]
    dias = P["dias"]; n = len(dias)
    meses = sorted({d[:7] for d in dias}); mi = {m: i for i, m in enumerate(meses)}
    mes_idx = np.array([mi[d[:7]] for d in dias])
    G = _grupos(D)
    S0 = float(D["saldo_hoy"])
    err = _error_medido()
    obj = {h: err[h] * math.sqrt(math.pi / 2) for h in (30, 90, 180) if h in err and h <= n}
    # calibración de σ (lo posible) contra el error medido
    # dos niveles: lo probable domina el corto plazo y lo posible el largo; se buscan los dos contra los tres horizontes medidos
    mejor, s_ok, sp_ok = None, 0.25, 0.125
    if obj:
        grilla = np.r_[np.linspace(0.02, 0.3, 8), np.linspace(0.4, 1.4, 6)]
        for s in grilla:
            for sp in grilla:
                rng = np.random.default_rng(semilla)
                F = _flujos_sim(G, mes_idx, _multiplicadores(rng, 400, len(meses), s, sup, sp))
                cum = np.cumsum(F, axis=1)
                dif = sum(((cum[:, h - 1].std() - o) / o) ** 2 for h, o in obj.items())
                if mejor is None or dif < mejor:
                    mejor, s_ok, sp_ok = dif, float(s), float(sp)
    rng = np.random.default_rng(semilla)
    Msim = _multiplicadores(rng, n_sim, len(meses), s_ok, sup, sp_ok)
    F = _flujos_sim(G, mes_idx, Msim)
    saldo = S0 + np.cumsum(F, axis=1)
    calib = {str(h): {"objetivo_sigma": o, "simulado_sigma": float(np.cumsum(F, axis=1)[:, h - 1].std()), "mae_medido": err[h]}
             for h, o in obj.items()}
    return {"saldo": saldo, "flujo": F, "sigma_posible": s_ok, "sigma_probable": sp_ok, "calibracion": calib, "supuestos": sup, "S0": S0, "dias": dias,
            "grupos": G, "mes_idx": mes_idx, "n_meses": len(meses), "Msim": Msim}


def abanico(D: dict, R: dict) -> dict:
    s = R["saldo"]; dias = R["dias"]
    cmin = float(D["caja_minima"])
    q = np.percentile(s, [10, 50, 90], axis=0)
    p_bajo = (s < cmin).mean(axis=0)
    p_desc = (s < 0).mean(axis=0)

    def primero(cond):
        i = np.argmax(cond) if cond.any() else None
        return dias[int(i)] if i is not None and cond[int(i)] else None
    return {"p10": q[0], "p50": q[1], "p90": q[2], "media": s.mean(axis=0), "p_bajo_minimo": p_bajo, "p_descubierto": p_desc,
            "punto_riesgo_minimo": primero(q[0] < cmin), "punto_riesgo_cero": primero(q[0] < 0),
            "punto_mediana_minimo": primero(q[1] < cmin),
            "p_alguna_vez": {str(h): float((s[:, :h] < cmin).any(axis=1).mean()) for h in HORIZONTES if h <= len(dias)}
                           | {"cierre": float((s < cmin).any(axis=1).mean())},
            "p_descubierto_alguna_vez": {str(h): float((s[:, :h] < 0).any(axis=1).mean()) for h in HORIZONTES if h <= len(dias)}
                                        | {"cierre": float((s < 0).any(axis=1).mean())}}


# ------------------------------------------------------------------ decisión de liquidez
def _parametros_decision(D: dict) -> dict:
    from pentagono import cifras as CF, flujo_bancos as FB
    K = CF.canonicas() or {}
    ec, te = K.get("ej_cerrado") or {}, K.get("tesoreria") or {}
    P = D.get("posicion") or {}
    r = FB._causal()
    # se puede diferir lo que vence en el horizonte con los proveedores que ya aceptaron atrasos sin dejar de vender (clase «tolera»)
    tolera = sum(float(x.get("a_pagar_horizonte") or 0) for x in (r.get("negociacion") or []) if x.get("clase") == "tolera")
    # cheques de cartera que van al banco (el resto se endosa a proveedores): fila «cartera_dep» de la caja por causa, por vencimiento
    cd = next((f for f in r.get("filas") or [] if f.get("id") == "cartera_dep"), None) or {}
    cartera = [{"vence": d, "usd": float(v)} for d, v in sorted((cd.get("dias") or {}).items()) if v and v > 0]
    car_info = r.get("cartera") if isinstance(r.get("cartera"), dict) else {}
    try:
        from tesoreria import posicion_optima as PO
        PL = PO.leer()
        alt = {a["instrumento"]: a for a in PL.get("alternativas_financieras") or []}
        hasta = PL.get("hasta"); hoy = PL.get("hoy")
        dias_h = max(1, (dt.date.fromisoformat(hasta) - dt.date.fromisoformat(hoy)).days) if hasta and hoy else 90
        costos = PL.get("costos") or {}
    except Exception:  # noqa: BLE001
        alt, dias_h, costos = {}, 90, {}
    anual = lambda k: (alt[k]["esperado"] * 365 / dias_h) if k in alt else None          # noqa: E731
    p5 = lambda k: (alt[k]["p5"] * 365 / dias_h) if k in alt else None                    # noqa: E731
    return {"kd": float(ec.get("kd") or 0.0653), "ip": float(ec.get("i_prov_con_costo") or 0.0631),
            "linea": float((te.get("linea_comprometida") or 8.1) * 1e6), "t": float(K.get("impuesto") or 0.35),
            "cap_diferir": tolera, "cartera": cartera, "cartera_info": car_info,
            "r_usd48": anual("dolares_invertidos") if anual("dolares_invertidos") is not None else float(costos.get("usd_invertido_tasa") or 0.035),
            "r_pf_pesos": anual("pesos_plazo_fijo"), "r_pf_pesos_p5": p5("pesos_plazo_fijo"),
            "r_fci_pesos": anual("pesos_fci_dinero"), "r_fci_pesos_p5": p5("pesos_fci_dinero"),
            "fuente_tasas": f"tesoreria/posicion_optima (rendimiento esperado en USD a {dias_h} días, anualizado; modelo de devaluación entrenado 2014→hoy)"}


def _costo_faltante(saldo: np.ndarray, cmin: float, P: dict, sup: dict) -> tuple[np.ndarray, dict]:
    """Costo diario (n_sim × n_días) de cubrir el faltante contra la caja mínima con la escalera de fuentes."""
    falta = np.maximum(cmin - saldo, 0.0)
    escalera = [("diferir", P["cap_diferir"], P["ip"]), ("linea", P["linea"], P["kd"]),
                ("descuento", sum(float(it.get("usd") or 0) for it in P["cartera"]), sup["tasa_descuento_cheques"]),
                ("descubierto", float("inf"), sup["tasa_descubierto"])]
    resto, costo, uso = falta.copy(), np.zeros_like(falta), {}
    for nom, cap, tasa in escalera:
        x = np.minimum(resto, cap)
        costo += x * tasa / 365
        uso[nom] = {"capacidad": None if math.isinf(cap) else cap, "tasa": tasa, "uso_medio_usd_dia": float(x.mean())}
        resto = resto - x
    return costo, uso


def decision(D: dict, R: dict) -> dict:
    sup = R["supuestos"]
    P = _parametros_decision(D)
    cmin = float(D["caja_minima"])
    s0 = R["saldo"]; n_sim, n = s0.shape
    dias = R["dias"]
    hz = {str(h): h for h in HORIZONTES if h <= n} | {"cierre": n}

    def evaluar(nombre, saldo, rinde, extra=None):
        costo, uso = _costo_faltante(saldo, cmin, P, sup)
        out = {"estrategia": nombre, **(extra or {}), "horizontes": {}}
        for k, h in hz.items():
            r_ = float(rinde[:, :h].sum(axis=1).mean())
            c_ = float(costo[:, :h].sum(axis=1).mean())
            out["horizontes"][k] = {"rendimiento": r_, "costo_faltante": c_, "neto": r_ - c_,
                                    "p_bajo_minimo": float((saldo[:, :h] < cmin).any(axis=1).mean()),
                                    "p_descubierto": float((saldo[:, :h] < 0).any(axis=1).mean()),
                                    "dias_bajo_minimo": float((saldo[:, :h] < cmin).sum(axis=1).mean()),
                                    "faltante_medio": float(np.maximum(cmin - saldo[:, :h], 0).mean())}
        out["uso_fuentes"] = uso
        return out

    cero = np.zeros_like(s0)
    E = [evaluar("Todo a la vista", s0, cero, {"id": "vista", "monto": 0.0, "liquidez": "inmediata",
                                                    "fuente": "referencia"})]
    exc = np.maximum(s0 - cmin, 0.0)
    E.append(evaluar("Excedente sobre la caja mínima en dólares invertidos (48 h)", s0, exc * P["r_usd48"] / 365,
                     {"id": "usd48", "monto": float(exc[:, 0].mean()), "liquidez": "48 h", "tasa": P["r_usd48"], "fuente": P["fuente_tasas"]}))
    for m in (250_000, 500_000, 1_000_000, 2_000_000):
        sa = s0.copy(); L = min(30, n)
        sa[:, :L] -= m
        rinde = np.zeros_like(s0)
        if P["r_pf_pesos"] is not None and L < n:
            rinde[:, L - 1] = m * P["r_pf_pesos"] * L / 365
        sa[:, L - 1:] += rinde[:, L - 1:L] if L < n else 0
        E.append(evaluar(f"Plazo fijo o caución en pesos a 30 días: {m / 1e6:.2f} M".replace(".", ","), sa, rinde,
                         {"id": f"pf{m}", "monto": m, "liquidez": "30 días", "tasa": P["r_pf_pesos"], "tasa_p5": P["r_pf_pesos_p5"],
                          "fuente": P["fuente_tasas"]}))
    if P["r_fci_pesos"] is not None:
        m = 1_000_000
        E.append(evaluar("FCI de dinero en pesos: 1,00 M (T+0, riesgo cambiario)", s0, np.full_like(s0, m * P["r_fci_pesos"] / 365),
                         {"id": "fci", "monto": m, "liquidez": "inmediata", "tasa": P["r_fci_pesos"], "tasa_p5": P["r_fci_pesos_p5"],
                          "fuente": P["fuente_tasas"]}))
    # descontar cheques de la cartera: entra hoy, se pierde la entrada al vencimiento
    idx = {d: i for i, d in enumerate(dias)}
    for frac, nom in ((0.5, "la mitad"), (1.0, "toda")):
        sa = s0.copy(); rinde = np.zeros_like(s0); tot = 0.0
        for it in P["cartera"]:
            usd = float(it.get("usd") or 0) * frac
            ve = (it.get("vence") or "")[:10]
            if usd <= 0 or ve not in idx:
                continue
            k = idx[ve]
            dd = max(1, k)
            neto = usd * (1 - sup["tasa_descuento_cheques"] * dd / 365)
            sa[:, :k] += neto
            sa[:, k:] += neto - usd
            rinde[:, 0] -= usd - neto
            tot += usd
        E.append(evaluar(f"Descontar {nom} los cheques de cartera que van al banco ({tot / 1e6:.2f} M)".replace(".", ","), sa, rinde,
                         {"id": f"desc{int(frac * 100)}", "monto": tot, "liquidez": "entra hoy", "tasa": sup["tasa_descuento_cheques"],
                          "fuente": "cheques de cartera a depositar de la caja por causa (el resto se endosa); tasa de descuento: supuesto editable"}))
    falta = np.maximum(cmin - s0, 0.0)
    usd_dias = float(falta.sum(axis=1).mean())
    por_fuente = [{"fuente": nom, "tasa": tasa, "costo_cierre": usd_dias * tasa / 365, "capacidad": cap, "nota": nota} for nom, tasa, cap, nota in (
        ("Diferir pagos a proveedores que toleran atrasos", P["ip"], P["cap_diferir"], "tasa implícita del proveedor con costo (canónica); riesgo comercial"),
        ("Línea bancaria comprometida", P["kd"], P["linea"], "tasa efectiva de la cartera de deuda (canónica)"),
        ("Descontar cheques", sup["tasa_descuento_cheques"], sum(float(it.get("usd") or 0) for it in P["cartera"]), "supuesto editable"),
        ("Descubierto", sup["tasa_descubierto"], None, "supuesto editable"))]
    base = E[0]["horizontes"]
    for e in E:
        for k, v in e["horizontes"].items():
            v["neto_incremental"] = v["neto"] - base[k]["neto"]
            v["resultado_neto_incremental"] = v["neto_incremental"] * (1 - P["t"])
    rec = max(E, key=lambda e: (e["horizontes"]["cierre"]["neto_incremental"], -e["horizontes"]["cierre"]["p_descubierto"]))
    mil = lambda x: f"{x:+,.0f}".replace(",", ".")                              # noqa: E731
    hc = rec["horizontes"]["cierre"]
    fund = (f"Entre las estrategias evaluadas, «{rec['estrategia']}» deja el mayor neto esperado hasta el cierre "
            f"({mil(hc['neto_incremental'])} USD contra todo a la vista), con probabilidad de descubierto {hc['p_descubierto'] * 100:.0f} %. ")
    if rec["id"] != "vista" and abs(hc["neto_incremental"]) < 1000:
        fund += ("La diferencia es mínima: con la caja bajo la mínima casi no hay excedente para invertir; la decisión real es de dónde "
                 "sale la liquidez que falta (ver el costo por fuente). ")
    if rec["id"] == "vista":
        fund += "Ninguna inversión rinde más que lo que cuesta cubrir el faltante que genera: la caja ya está bajo la mínima."
    return {"estrategias": E, "recomendada": rec["id"], "fundamento": fund, "faltante_usd_dias": usd_dias, "costo_por_fuente": por_fuente,
            "parametros": {k: v for k, v in P.items() if k not in ("cartera", "cartera_info")}
                          | {"cartera_a_depositar_usd": sum(float(it.get("usd") or 0) for it in P["cartera"]), "cartera_hoy": P.get("cartera_info")},
            "eva": "En la medición oficial (NOPAT operativo, capital sin caja) el resultado financiero y la caja no cambian el EVA. "
                   "Cambia el resultado neto (neto × (1 − t)) y la deuda que haría falta.",
            "escalera": "diferir proveedores que toleran (tasa implícita canónica) → línea comprometida (tasa efectiva de la cartera) → "
                        "descuento de cheques (supuesto) → descubierto (supuesto)"}


def endosos_futuro(D: dict) -> dict:
    """Cheques en cartera disponibles para endosar, depositar o descontar, por semana de vencimiento."""
    from pentagono import flujo_bancos as FB
    r = FB._causal()
    info = r.get("cartera") if isinstance(r.get("cartera"), dict) else {}
    cd = next((f for f in r.get("filas") or [] if f.get("id") == "cartera_dep"), None) or {}
    cart = [{"vence": d, "usd": float(v), "usado": 0.0} for d, v in (cd.get("dias") or {}).items() if v and v > 0]
    por_sem = {}
    for it in cart:
        ve = (it.get("vence") or "")[:10]
        if not ve:
            continue
        d = dt.date.fromisoformat(ve)
        lunes = (d - dt.timedelta(days=d.weekday())).isoformat()
        x = por_sem.setdefault(lunes, {"semana": lunes, "usd": 0.0, "usado": 0.0, "n": 0})
        x["usd"] += float(it.get("usd") or 0); x["usado"] += float(it.get("usado") or 0); x["n"] += 1
    endoso_prev = sum(abs(v) for f in r.get("filas") or [] if f.get("id") in ("m_endoso", "m_endoso_nuevas")
                      for v in (f.get("dias") or {}).values())
    return {"cheques": info.get("hoy_n"), "total_usd": info.get("hoy_usd"), "entran_usd": info.get("entra_usd"),
            "se_endosan_usd": info.get("endosado_usd"), "se_depositan_usd": info.get("depositado_usd"), "cuota_deposito": info.get("cuota_deposito"),
            "por_semana_deposito": sorted(por_sem.values(), key=lambda x: x["semana"]),
            "endosos_previstos_usd": endoso_prev,
            "lectura": "Depositar: entra al banco al vencimiento (ya está en lo firme). Endosar: no pasa por el banco; cancela un pago a "
                       "proveedor (neto 0 en el banco; mejora la caja si el pago vencía antes que el cheque). Descontar: entra hoy, "
                       "se paga la tasa y se pierde la entrada al vencimiento (ver la decisión de liquidez)."}


def calcular(D: dict, n_sim: int = 2000, supuestos: dict | None = None) -> dict:
    R = simular(D, n_sim=n_sim, sup=supuestos)
    A = abanico(D, R)
    De = decision(D, R)
    return N.limpio({"abanico": A, "decision": De, "endosos": endosos_futuro(D), "sigma_posible": R["sigma_posible"],
                     "sigma_probable": R["sigma_probable"],
                     "calibracion": R["calibracion"], "supuestos": {k: {"valor": R["supuestos"][k], "nota": v[1]} for k, v in SUPUESTOS.items()},
                     "metodo": __doc__.split("\n\n")[1].strip() if __doc__ else ""})
