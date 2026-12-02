"""Tabla ÚNICA de parámetros del costo de capital de DESAB (regla M1 del verificador, 29/11/2026).

Hasta el 29/11/2026 el EVA oficial (rentabilidad/roic_descompuesto.py) usaba βu 0,80 y R² 0,30 sin βpaís ni primas, y la
valuación βu 0,465, R² 0,48, βpaís 1,24 y 5 pp de primas: dos juegos de parámetros para la misma empresa. Desde hoy todos los
motores leen los parámetros estructurales de acá, y acá se leen de la medición de mercado de la valuación
(valuacion/datos/valor_solvencia.json → tasas.mercado, con su fuente y fecha).

    Ke = Rf + EMBI + βpaís · βL · (1 − R²) · ERP + tamaño + iliquidez       (Pereiro: riesgo país una sola vez; primas en la tasa, sin DLOM)
    βL = βu · (1 + (1 − T) · deuda bancaria ÷ patrimonio)                  (D/E acotado a [0; 3])
    Ku = el mismo Ke con βu (sin deuda)

Los parámetros estructurales (βu, R², βpaís, primas, T) son uno solo. Los de mercado (Rf, ERP, EMBI) dependen de la fecha: el EVA
de cada ejercicio usa el promedio de ese ejercicio; la vara de hoy, el último dato. Misma fórmula, distinta fecha.
"""
from __future__ import annotations

import json
import pathlib

AQUI = pathlib.Path(__file__).resolve().parent
F_MERCADO = AQUI / "valuacion" / "datos" / "valor_solvencia.json"
DE_MAX = None   # 01/12/2026 (JPR, «sacalo»): sin tope de D/PN. Con PN operativo ≤ 0 el Ke no existe (cargo del patrimonio = 0).
# copia de la medición del 26/11/2026, por si la valuación no está
_FIJO = {"beta_u": 0.464784, "r2": 0.477384, "beta_pais": 1.235753, "tam": 0.03, "ili": 0.02, "T": 0.35,
         "rf": 0.0492, "erp": 0.0441, "embi": 0.0648}
_cache: dict = {}


def tabla() -> dict:
    """Parámetros con valor y fuente: {clave: {"valor", "fuente"}} más «fecha»."""
    mt = F_MERCADO.stat().st_mtime if F_MERCADO.exists() else 0
    if _cache.get("mt") == mt:
        return _cache["t"]
    t = {k: {"valor": v, "fuente": "copia del 26/11/2026 (parametros_capital._FIJO)"} for k, v in _FIJO.items()}
    fecha = "26/11/2026"
    try:
        vs = json.loads(F_MERCADO.read_text(encoding="utf-8"))
        m = vs["tasas"]["mercado"]
        for k, k2 in (("beta_u", "beta_u"), ("r2", "r2"), ("beta_pais", "beta_pais"), ("tam", "tamano"), ("ili", "iliquidez"),
                      ("rf", "rf"), ("erp", "erp"), ("embi", "embi")):
            t[k] = {"valor": float(m[k2]["valor"]), "fuente": m[k2].get("fuente") or ""}
        t["T"] = {"valor": float(vs.get("t", 0.35)), "fuente": "impuesto a las ganancias"}
        fecha = (vs.get("generado") or "")[:10]
    except Exception:  # noqa: BLE001
        pass
    t["fecha"] = fecha
    _cache.update(mt=mt, t=t)
    return t


def valores() -> dict:
    return {k: v["valor"] for k, v in tabla().items() if isinstance(v, dict)}


def beta_l(de: float, P: dict | None = None) -> float:
    P = P or valores()
    d = max(de, 0.0) if DE_MAX is None else min(max(de, 0.0), DE_MAX)
    return P["beta_u"] * (1 + (1 - P["T"]) * d)


def ke(rf: float, erp: float, embi: float, de: float, P: dict | None = None, primas: bool = True) -> float:
    P = P or valores()
    return rf + embi + P["beta_pais"] * beta_l(de, P) * (1 - P["r2"]) * erp + ((P["tam"] + P["ili"]) if primas else 0.0)


def ku(rf: float, erp: float, embi: float, P: dict | None = None, primas: bool = True) -> float:
    P = P or valores()
    return rf + embi + P["beta_pais"] * P["beta_u"] * (1 - P["r2"]) * erp + ((P["tam"] + P["ili"]) if primas else 0.0)


FORMULA = "Ke = Rf + EMBI + βpaís·βL·(1 − R²)·ERP + tamaño + iliquidez; βL = βu·(1 + (1 − T)·D/PN op), D = bancos con costo + proveedores con costo"


def costo_coherente(K: float, bc: float, pc: float, b_tot: float, kd: float, ip: float,
                    rf: float, erp: float, embi: float, P: dict | None = None) -> dict:
    """Costo del capital con UNA sola fecha y UNA sola deuda (pedido de JPR del 01/12/2026, «corregilo»).

    Todo en promedio de 12 meses del capital empleado (capital_empleado.mensual):
      PN op = K − bancos con costo − proveedores con costo   (= patrimonio − activos no operativos)
      D del Ke = bancos con costo + proveedores con costo     (las fuentes sin costo no apalancan: son operativas)
      interés bancario = toda la cartera (con la tasa 0) × kd medido, lo pagan los préstamos con costo
      WACC = (PN op·Ke + b_tot·kd·(1 − T) + pc·ip·(1 − T)) ÷ K
    Así (ROE − Ke)·PN op = (ROIC − WACC)·K = EVA exacto.
    """
    P = P or valores()
    T = P["T"]
    pnop = K - bc - pc
    D = bc + pc
    de_raw = D / pnop if pnop > 1e-6 else None
    if de_raw is None:                       # PN operativo ≤ 0: no hay Ke (el patrimonio no financia la operación)
        de, k_e = None, None
    else:
        de = max(de_raw, 0.0) if DE_MAX is None else min(max(de_raw, 0.0), DE_MAX)
        k_e = ke(rf, erp, embi, de, P)
    int_net = (b_tot * kd + pc * ip) * (1 - T)
    wacc = ((max(pnop, 0.0) * k_e if k_e is not None else 0.0) + int_net) / K if K > 0.5 else None
    return {"pnop": pnop, "D": D, "de_raw": de_raw, "de": de, "tope": DE_MAX is not None and de_raw is not None and de_raw > DE_MAX,
            "beta_l": beta_l(de, P) if de is not None else None, "ke": k_e, "int_net": int_net, "wacc": wacc,
            "w_eq": max(pnop, 0.0) / K if K > 0.5 else None, "w_banco": bc / K if K > 0.5 else None,
            "w_prov_con": pc / K if K > 0.5 else None}
