"""Plan de creación de valor de DESAB (22/11/2026): supuestos únicos, unidades de negocio, presupuesto óptimo del EJ27 y la lectura
de valuación, solvencia y caja, para el tablero de la Dirección (/pentagono/#/plan). Todo en USD.

    plan_valor.supuestos    libro de supuestos (macro, A3, costo de capital, demanda, precio, logística, capital, riesgo)
    plan_valor.unidades     insumos (fito, fert, sem, var), combustibles, granos y servicios: historia, composición y palancas
    plan_valor.presupuesto  presupuesto óptimo EJ27 con caja diaria y solvencia
    vista(parte)            lo que lee el tablero: portada | unidades | presupuesto | caja | valor
"""
from __future__ import annotations

import json
import pathlib

AQUI = pathlib.Path(__file__).parent
DAT = AQUI / "datos"
RAIZ = AQUI.parent


def _j(p: pathlib.Path):
    return json.load(open(p, encoding="utf-8")) if p.exists() else None


def _propuestas() -> list[dict]:
    from agentes import almacen as A
    filas = A.filas("SELECT id, agente, concepto, titulo, monto, eva, caja, estado, aprueba, fecha, dictamenes FROM propuestas "
                    "WHERE estado <> 'rechazada' ORDER BY id")
    for p in filas:
        d = json.loads(p.pop("dictamenes") or "[]")
        p["ultimo_dictamen"] = ({"puesto": d[-1]["puesto"], "dictamen": d[-1]["dictamen"], "motivo": d[-1]["motivo"][:400]} if d else None)
    return filas


def vista(parte: str = "portada") -> dict:
    U = _j(DAT / "unidades.json") or {}
    PR = _j(DAT / "presupuesto.json") or {}
    S = _j(DAT / "supuestos.json") or {}
    VS = _j(RAIZ / "valuacion" / "datos" / "valor_solvencia.json") or {}
    # auditoría 24/11/2026: si la serie del Pentágono ya tiene un mes posterior a la ventana con que se armaron los óptimos por unidad,
    # se avisa (los óptimos se regeneran con `python -m plan_valor.unidades`, que lee el motor de mix de desab_bi)
    try:
        S = _j(RAIZ / "pentagono" / "datos" / "serie.json") or {}
        vu = ((U.get("unidad_12m") or {}).get("ventanas") or [{}])[-1].get("ym")
        ref = S.get("ultimo_presentable") or S.get("ultimo")
        if vu and ref and ref > vu:
            U["aviso_vencido"] = (f"Los óptimos por unidad están armados con los 12 meses a {vu}; el Pentágono ya llega a {ref}. "
                                  "Regenerar con «python -m plan_valor.unidades».")
    except Exception:  # noqa: BLE001
        pass
    if parte == "portada":
        return {"moneda": "USD", "unidades": {"optimos": U.get("optimos"), "nombres": U.get("nombres"), "generado": U.get("generado"),
                                              "ultima_ventana": (U.get("unidad_12m") or {}).get("ventanas", [{}])[-1], "aviso_vencido": U.get("aviso_vencido")},
                "presupuesto": {k: PR.get(k) for k in ("generado", "meses", "cerrado", "wacc", "eva_palancas_ej27", "eva_palancas_anual_pleno", "palancas", "solvencia")}
                               | {"eerr": {k: (PR.get("eerr") or {}).get(k, {}).get("total") for k in ("base", "optimo")},
                                  "caja": {k: (PR.get("caja") or {}).get(k) for k in ("caja_minima", "ultimo_real", "base", "optimo", "optimo_mitad", "renovaciones")}},
                "valor": {"lectura": VS.get("lectura"), "decisiones": VS.get("decisiones"), "apv": VS.get("apv"), "tasas": VS.get("tasas")},
                "restricciones": S.get("restricciones_del_plan"), "propuestas": _propuestas()}
    if parte == "unidades":
        return {"moneda": "USD", **U, "supuestos": {k: S.get(k) for k in ("precio", "demanda", "capital", "riesgo", "logistica")}}
    if parte == "presupuesto":
        return {"moneda": "USD", **PR}
    if parte == "valor":
        return {"moneda": "USD", **VS}
    if parte == "backtest":
        B = _j(DAT / "backtest_presupuesto.json")
        if not B:
            raise ValueError("Todavía no se corrió la prueba de métodos.")
        return {"moneda": "USD", **B}
    if parte == "backtest_caja":
        B = _j(DAT / "backtest_caja.json")
        if not B:
            raise ValueError("Todavía no se corrió la prueba de métodos de la caja.")
        return {"moneda": "USD", **B}
    if parte == "eva":
        E, RC = _j(DAT / "eva_positivo.json"), _j(DAT / "roic_causas.json")
        if not E or not RC:
            raise ValueError("Todavía no se armó el presupuesto con EVA positivo (python -m plan_valor.eva_positivo).")
        return {"moneda": "USD", "eva": E, "causas": RC}
    if parte == "supuestos":
        return {"moneda": "USD", **S}
    raise ValueError("Parte desconocida: portada, unidades, presupuesto, valor o supuestos.")
