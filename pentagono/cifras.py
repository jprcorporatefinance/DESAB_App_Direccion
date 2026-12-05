"""Cifras canónicas de DESAB (auditoría de consistencia, 24/11/2026).

Regla: «lo que decimos en un lugar tiene que ser igual en los otros» y «los números del Pentágono son los que valen».
Este módulo NO calcula nada propio: junta, en un solo lugar y con su rótulo, las cifras que ya calcula el Pentágono
(pentagono/motor.py → serie.json) y las que el Pentágono toma de otros motores (Altman/Merton/Ku de valuacion/valor_solvencia.py,
costo efectivo medido de financiamiento/medir.py, caja mínima de config.py). Las pantallas que necesitan una cifra en un texto
(«WACC 4,97 %», «Z″ 4,93», «caja mínima 2,95 M») la leen de GET /api/pentagono/cifras en vez de escribirla a mano.

Período de cada cifra:
  ej_cerrado   último ejercicio cerrado (jul–jun), anual oficial de Rentabilidad (rentabilidad/roic_descompuesto.json)
  ultimos_12m  doce meses móviles al último mes de la serie del Pentágono (NOPAT de 12 meses ÷ capital promedio de 12 meses)
  por_mes      la misma medición para cualquier mes (para que Dirección, reporting y el tablero digan lo mismo)
"""
from __future__ import annotations

import json
import pathlib

AQUI = pathlib.Path(__file__).parent
RAIZ = AQUI.parent


def _j(p: pathlib.Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


_cache: dict = {}


def _v(x):
    return x.get("valor") if isinstance(x, dict) else x


def serie() -> dict:
    """serie.json del Pentágono (motor.leer la regenera si cambió una fuente); en memoria mientras el archivo no cambie."""
    from . import motor
    d = motor.leer()
    k = motor.SALIDA.stat().st_mtime if motor.SALIDA.exists() else None
    if _cache.get("k") != k or "d" not in _cache:
        _cache.clear()
        _cache.update(k=k, d=d, pm={m["ym"]: m for m in d.get("meses", [])})
    return _cache["d"]


def por_mes(S: dict | None = None) -> dict:
    """{ym: fila de 12 meses móviles del Pentágono}."""
    if S is None:
        serie()
        return _cache["pm"]
    return {m["ym"]: m for m in S.get("meses", [])}


def doce_meses(ym: str, S: dict | None = None) -> dict | None:
    """EVA, ROIC y WACC de 12 meses móviles del Pentágono para el mes ym (None si la serie no llega a ese mes)."""
    f = por_mes(S).get(ym)
    if not f:
        return None
    return {"ym": ym, "ventas": f.get("ventas"), "K": f.get("K_p"), "nopat": f.get("nopat"), "roic": f.get("roic"), "roic_rep": f.get("roic_rep"),
            "wacc": f.get("wacc"), "eva": f.get("eva"), "eva_rep": f.get("eva_rep"), "p_eva_neg": f.get("p_eva_neg")}


def canonicas() -> dict:
    import config as C
    S = serie()
    ej = (S.get("ejercicios") or [{}])[-1]
    # el último mes presentable (cerrado o cerrado por calendario, estado_mes), no el último con datos: lo posterior es avance
    u = por_mes(S).get(S.get("ultimo_presentable")) or (S.get("meses") or [{}])[-1]
    RD = _j(RAIZ / "rentabilidad" / "roic_descompuesto.json")
    RD = RD["filas"] if isinstance(RD, dict) else (RD or [])
    rd = next((f for f in RD if f.get("ej") == ej.get("ej")), {})
    VS = _j(RAIZ / "valuacion" / "datos" / "valor_solvencia.json") or {}
    alt = next((a for a in (VS.get("altman") or {}).get("anual", []) if a.get("ej") == ej.get("ej")), {})
    tm = (VS.get("tasas") or {}).get("mercado") or {}
    mc = S.get("montecarlo") or {}
    return {
        "fuente": "Pentágono del Valor (pentagono/motor.py, serie.json) + valuacion/valor_solvencia.json + config.py",
        "generado_serie": S.get("generado"), "generado_valor_solvencia": VS.get("generado"), "unidad": "M USD salvo indicación",
        "ej_cerrado": {
            "ej": ej.get("ej"), "periodo": f"EJ{(ej.get('ej') or 0) % 100:02d} (jul–jun, anual oficial)",
            "ventas": ej.get("ventas"), "K": ej.get("K"), "nopat": rd.get("nopat_aj"), "nopat_rep": rd.get("nopat_rep_aj"),
            "roic": ej.get("roic"), "roic_rep": ej.get("roic_rep"), "roic_norep": ej.get("roic_norep"),
            "wacc": ej.get("wacc"), "wacc_cc": ej.get("wacc_cc"), "ke": ej.get("ke"), "kd": ej.get("kd"),
            "i_prov_con_costo": rd.get("i_prov"), "prov_con_costo": rd.get("prov_con"), "prov_sin_costo": rd.get("prov_sin"), "deuda_bancaria": rd.get("banco"),
            "eva": ej.get("eva"), "eva_rep": ej.get("eva_rep"), "eva_norep": ej.get("eva_norep"), "dias": ej.get("dias"),
            "z2": alt.get("z"), "z2_repetible": alt.get("z_repetible"), "z2_rating": alt.get("bre"), "merton_pd": alt.get("merton_pd"),
            # días de crédito a clientes OFICIALES del ejercicio (regla M16, comparables: cuenta corriente + cheques por vencer), 12 meses a junio
            "d_cobro": (por_mes(S).get(f"{ej.get('ej')}-06") or {}).get("d_cobro"),
            "d_cobro_ctacte": (por_mes(S).get(f"{ej.get('ej')}-06") or {}).get("d_cobro_ctacte"),
            "d_cobro_nota": ("Oficial: d_cobro (cuenta corriente + cheques por vencer, saldos promedio de 12 meses a junio, M16). "
                             "dias.cobro es la descomposición del capital de Rentabilidad (deudores ÷ ventas del ejercicio): otra base, no se cita como días de cobro."),
        },
        "ultimos_12m": {
            "ym": u.get("ym"), "periodo": f"12 meses móviles a {u.get('ym')}", "estado_mes": u.get("estado_mes"),
            "ventas": u.get("ventas"), "K": u.get("K_p"), "nopat": u.get("nopat"), "roic": u.get("roic"), "roic_rep": u.get("roic_rep"),
            "wacc": u.get("wacc"), "eva": u.get("eva"), "eva_rep": u.get("eva_rep"), "spread": u.get("spread"),
            "p_eva_neg": mc.get("p_eva_neg"), "p_eva_neg_montecarlo": mc.get("p_eva_neg"), "p_eva_neg_historica": u.get("p_eva_neg"),
            "p_eva_neg_nota": "Cifra oficial: Monte Carlo de 10.000 iteraciones (próximos 12 meses). La analítica Φ(−spread ÷ σ) es referencia histórica.",
            "d_cobro": u.get("d_cobro"), "d_inv": u.get("d_inv"), "d_prov": u.get("d_prov"), "cce": u.get("cce"), "ccev": u.get("ccev"),
            "d_cobro_ctacte": u.get("d_cobro_ctacte"), "credito_clientes": u.get("credito_clientes_p"),
            "d_cobro_nota": "Días de crédito a clientes comparables: cuenta corriente + cheques de clientes por vencer (pentagono/credito_clientes.py, 01/12/2026).",
        },
        "valuacion": {"ku": _v(tm.get("ku")), "ke_mercado": _v(tm.get("ke")), "kd_mercado": _v(tm.get("kd")),
                      "nota": "Ku valúa (costo de oportunidad del negocio, con primas de tamaño e iliquidez); el WACC efectivo mide el EVA."},
        "tesoreria": {"caja_minima": C.CAJA_MINIMA / 1e6, "linea_comprometida": C.LINEA_COMPROMETIDA / 1e6,
                      "nota": "Reserva mínima de caja del plan de financiamiento (config.CAJA_MINIMA), la misma en Tesorería, Dirección, plan y Donaldson."},
        "impuesto": C.TASA_IMPUESTO,
    }
