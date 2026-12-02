"""Control de consistencia de las tasas en toda la plataforma (01/12/2026, pedido de JPR).

Una sola fuente de verdad:
  · ROIC y WACC devengado del ejercicio  → /api/pentagono/cifras (ej_cerrado), que sale de rentabilidad/roic_descompuesto.py
  · ROIC y WACC devengado de 12 meses   → /api/pentagono/cifras (ultimos_12m), al último mes presentable (estado_mes)
  · WACC marginal (para decidir)         → /api/pentagono/capital-empleado (marginal), capital_empleado.vista()
  · Ku (sólo valuar)                     → /api/pentagono/cifras (valuacion)
Cada pantalla que muestra una de esas cifras tiene que dar lo mismo (tolerancia 0,01 pp). Además busca en el código tasas
escritas a mano que ya fueron reemplazadas (4,97 %, 5,79 %, 13,73 %) fuera de los respaldos declarados.

    python -X utf8 -m pentagono.control_tasas [http://localhost:8790]
Sale con código 1 si alguna cifra no coincide.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import urllib.request

RAIZ = pathlib.Path(__file__).resolve().parents[1]
TOL = 0.0001                                   # 0,01 pp
VIEJAS = {"0.0497": "WACC oficial del 20/11", "0.0579": "vara del 29/11 (retirada el 01/12)", "0.1373": "Ke viejo (βu 0,80)"}
# respaldos y valores «anterior» declarados a propósito (se muestran como historia, rotulados)
PERMITIDOS = {"pentagono/costo_capital.py", "pentagono/control_tasas.py"}   # costo_capital muestra el «anterior» 4,97 % rotulado como historia


def _get(base, p):
    return json.load(urllib.request.urlopen(base.rstrip("/") + "/api/pentagono/" + p, timeout=300))


def controles(base: str) -> list[dict]:
    ci, ce = _get(base, "cifras"), _get(base, "capital-empleado")
    ej, u12, mg = ci["ej_cerrado"], ci["ultimos_12m"], ce["marginal"]
    out = []

    def chk(pantalla, que, valor, oficial, uso):
        ok = valor is not None and oficial is not None and abs(valor - oficial) <= TOL
        out.append({"pantalla": pantalla, "cifra": que, "uso": uso, "valor": valor, "oficial": oficial, "ok": ok})

    def intento(pantalla, f):
        try:
            f()
        except Exception as e:  # noqa: BLE001
            out.append({"pantalla": pantalla, "cifra": "lectura", "uso": "-", "valor": None, "oficial": None, "ok": False, "error": str(e)[:120]})

    e26 = next(x for x in ce["ejercicios"] if x["ej"] == ej["ej"])
    chk("capital-empleado", f"WACC devengado EJ{ej['ej'] % 100}", e26["wacc"], ej["wacc"], "medir")
    chk("capital-empleado", f"ROIC EJ{ej['ej'] % 100}", e26["roic"], ej["roic"], "medir")
    intento("serie", lambda: chk("serie", "WACC devengado EJ", next(x for x in _get(base, "serie")["ejercicios"] if x["ej"] == ej["ej"])["wacc"], ej["wacc"], "medir"))
    intento("seguimiento", lambda: chk("seguimiento", "vara (WACC devengado EJ)", _get(base, "seguimiento")["vara"]["wacc"], ej["wacc"], "medir"))
    intento("territorio", lambda: chk("territorio", "WACC EJ", _get(base, "territorio")["wacc"], ej["wacc"], "medir"))

    def neg():
        n = _get(base, "negocios")
        chk("negocios", "WACC devengado EJ", n["ejercicios"][str(ej["ej"])]["wacc"], ej["wacc"], "medir")
        chk("negocios", f"WACC 12 meses a {n['ventana']['ym']}", n["ventana"]["wacc"], u12["wacc"], "medir")
        chk("negocios", "mes de la ventana = último presentable", 0.0 if n["ventana"]["ym"] == u12["ym"] else 1.0, 0.0, "ventana")
    intento("negocios", neg)

    def por():
        f = _get(base, "porque")["filas"][-1]
        chk("porque", "WACC 12 meses", f["wacc"], u12["wacc"], "medir")
    intento("porque", por)

    def pal():
        h = _get(base, "palancas")["hoy"]
        chk("palancas", f"WACC 12 meses a {h['ym']}", h["wacc"], u12["wacc"], "medir")
    intento("palancas", pal)
    intento("trilema", lambda: chk("trilema", "WACC 12 meses", _get(base, "trilema")["resumen_actual"]["wacc_12m"], u12["wacc"], "medir"))

    def cc():
        d = _get(base, "costo-capital")
        E = {x["id"]: x["tasa"] for x in d["escenarios"]}
        chk("costo-capital", "WACC devengado EJ (oficial)", E["oficial"], ej["wacc"], "medir")
        chk("costo-capital", "WACC marginal (recomendada)", E["recomendada"], mg["wacc"], "decidir")
        chk("costo-capital", "Ku", E["ku"], ci["valuacion"]["ku"], "valuar")
        s = next(x for x in d["roic"]["serie"] if x["ej"] == ej["ej"])
        chk("costo-capital", "serie: WACC oficial EJ", s["wacc_oficial"], ej["wacc"], "medir")
        chk("costo-capital", "serie: ROIC EJ", s["roic"], ej["roic"], "medir")
    intento("costo-capital", cc)
    intento("financiamiento-cero", lambda: chk("financiamiento-cero", "WACC marginal", _get(base, "financiamiento-cero")["vara"], mg["wacc"], "decidir"))

    def lg():
        P = _get(base, "logic")
        par = (P.get("reglas_json") or P.get("calibracion") or P.get("parametros") or {})
        if isinstance(par, dict) and "wacc" in par:
            chk("logic", "WACC devengado EJ", par["wacc"]["valor"] if isinstance(par["wacc"], dict) else par["wacc"], ej["wacc"], "medir")
        vals = set(re.findall(r'"wacc": ([0-9.]+)', json.dumps(P)))
        chk("logic", "ejemplos con el WACC oficial", 0.0 if vals <= {str(ej["wacc"])} or all(abs(float(v) - ej["wacc"]) <= TOL for v in vals) else 1.0, 0.0, "medir")
    intento("logic", lg)
    return out


def literales() -> list[dict]:
    hall = []
    for p in RAIZ.rglob("*.py"):
        r = p.relative_to(RAIZ).as_posix()
        if any(s in r for s in (".venv", "worktrees", "_respaldo", "__pycache__", "entregables/", "site-packages")) or r in PERMITIDOS:
            continue
        try:
            txt = p.read_text(encoding="utf-8")
        except Exception:  # noqa: BLE001
            continue
        for k, que in VIEJAS.items():
            for m in re.finditer(r"(?<![0-9])" + re.escape(k) + r"(?![0-9])", txt):
                hall.append({"archivo": r, "linea": txt.count("\n", 0, m.start()) + 1, "valor": k, "que": que})
    return hall


def main(base="http://localhost:8803"):
    C = controles(base)
    L = literales()
    for c in C:
        v = "–" if c["valor"] is None else f"{c['valor']*100:.2f} %"
        o = "–" if c["oficial"] is None else f"{c['oficial']*100:.2f} %"
        print(f"{'OK ' if c['ok'] else 'DIF'} {c['pantalla']:20s} {c['cifra']:42s} {c['uso']:8s} {v:>9s} contra {o:>9s} {c.get('error', '')}")
    for h in L:
        print(f"LIT {h['archivo']}:{h['linea']} {h['valor']} ({h['que']})")
    malos = [c for c in C if not c["ok"]] + L
    print(f"\n{len(C) - len([c for c in C if not c['ok']])}/{len(C)} cifras coinciden; {len(L)} tasas viejas escritas a mano.")
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main(*(sys.argv[1:2] or [])))
