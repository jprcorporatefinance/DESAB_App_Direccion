"""Cadena de recálculo de las cifras derivadas del Pentágono (auditoría de consistencia, 24/11/2026).

Los JSON que leen el tablero y el plan de valor se armaban a mano en distintas fechas (unidades.json del 22/11 con la ventana de oct-26
de una serie vieja, roic_causas con WACC 5,51 % cuando la serie dice 4,31 %, valor_solvencia con el EJ27 en curso a oct-26 de otra corrida).
Esta función los rearma en orden, sin Clarion (lee las réplicas locales de desab_bi), para que todos hablen de la misma serie:

    serie del Pentágono → negocios (unidades) → plan_valor/unidades → roic_causas (misma ventana que tenía) → eva_positivo
    → valuacion/valor_solvencia → plan_valor/presupuesto y modelo → página «Cómo DESAB agrega valor»

    python -X utf8 -m pentagono.cadena
Pensada para sumarse como paso de «Actualizar todo» (servidor._pasos_todo).
"""
from __future__ import annotations

import json
import pathlib
import time
import traceback

RAIZ = pathlib.Path(__file__).parent.parent


def regenerar(log=print) -> list[dict]:
    pasos = []

    def paso(nombre, fn):
        t0 = time.time()
        try:
            fn()
            pasos.append({"paso": nombre, "ok": True, "segundos": round(time.time() - t0, 1)})
        except Exception as e:  # noqa: BLE001 — un paso que falla no frena a los demás
            traceback.print_exc()
            pasos.append({"paso": nombre, "ok": False, "error": f"{type(e).__name__}: {e}"})
        log(f"{nombre}: {'ok' if pasos[-1]['ok'] else pasos[-1]['error']}")

    from . import motor, negocios
    paso("Serie del Pentágono", motor.generar)
    paso("Unidades de negocio del Pentágono", negocios.generar)
    from plan_valor import unidades, roic_causas, eva_positivo, presupuesto, modelo
    paso("Plan de valor: unidades y óptimos", unidades.generar)

    def _rc():
        p = RAIZ / "plan_valor" / "datos" / "roic_causas.json"
        ym = json.loads(p.read_text(encoding="utf-8"))["empresa"]["ym"] if p.exists() else None
        roic_causas.generar(ym)
    paso("Plan de valor: árbol de causas del ROIC", _rc)
    paso("Plan de valor: EVA positivo", eva_positivo.generar)
    from valuacion import valor_solvencia
    paso("Valor y solvencia (APV, Altman, Merton, Donaldson)", valor_solvencia.calcular)
    paso("Plan de valor: presupuesto óptimo EJ27", presupuesto.generar)
    paso("Plan de valor: estimación estadística EJ27", modelo.generar)
    from plan_valor import agregar_valor
    paso("Plan de valor: página «Cómo DESAB agrega valor»", agregar_valor.generar)
    from . import costo_capital   # la pantalla «Costo de capital» guardaba su cálculo y no se rehacía con datos nuevos (QA 2.0.0)
    paso("Costo de capital: tasas, puente y unidades", lambda: costo_capital.leer(rehacer=True))
    return pasos


if __name__ == "__main__":
    for p in regenerar():
        print(p)
