"""Glosario de escalas de la plataforma (revisión del Finance Council del 30/11/2026, punto 4): que «BB» no signifique dos cosas.

Tres escalas distintas conviven en el Tablero y se parecen en las letras:

  1. Escala de VALOR, prefijo «V-» (pentagono/motor.py, Monte Carlo del EVA): cuántos desvíos separan el spread esperado (ROIC − WACC)
     del cero. No mide riesgo de crédito: mide la probabilidad de crear valor.
  2. Calificación CREDITICIA por la probabilidad de default de Merton (pentagono/trilema.py, _rating_pd): PD a un año → AAA…CC/D.
     Dos lentes: bancaria (sólo deuda financiera) y agro (toda la deuda, proveedores incluidos).
  3. Grado equivalente de Altman (BRE, «bond rating equivalent», altman.py): el Z″ de mercados emergentes llevado a la mediana de Z″ de
     cada calificación (Altman, Hotchkiss y Wang 2019, cap. 9). Se informa con el sufijo «(BRE)».

Regla de escritura: una letra de calificación nunca va sola. Siempre «V-BB», «BB (Merton agro)» o «B+ (BRE)».

  python -X utf8 glosario_escalas.py     → escribe glosario_escalas.json (y la copia que lee el Tablero en pentagono/web/)
  GET /api/pentagono/glosario-escalas    (?rehacer=1)
"""
from __future__ import annotations

import json
import pathlib
import sys
from datetime import datetime

RAIZ = pathlib.Path(__file__).resolve().parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
SAL = RAIZ / "glosario_escalas.json"
SAL_WEB = RAIZ / "pentagono" / "web" / "glosario_escalas.json"

import altman as AL  # noqa: E402

VERSION = "1.0"
FECHA = "2026-11-30"

# cortes tal como están en el código (se verifican contra el código en verificar())
ESCALA_VALOR = [("V-AAA", "DEZ ≥ 2", 2.0), ("V-A", "1 ≤ DEZ < 2", 1.0), ("V-BBB", "0 ≤ DEZ < 1", 0.0), ("V-BB", "−1 ≤ DEZ < 0", -1.0),
                ("V-C", "DEZ < −1", None)]
ESCALA_MERTON = [("AAA", 0.0005, "ok"), ("AA", 0.0020, "ok"), ("A", 0.0050, "ok"), ("BBB", 0.0150, "ok"), ("BB", 0.0450, "av"),
                 ("B", 0.1200, "av"), ("CCC", 0.2500, "no"), ("CC/D", None, "no")]


def _j(p: pathlib.Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def _actuales() -> dict:
    """Valores de hoy de cada escala, con su fuente y fecha."""
    out = {}
    S = _j(RAIZ / "pentagono" / "datos" / "serie.json") or {}
    mc = S.get("montecarlo") or {}
    if mc:
        out["valor"] = {"calificacion": mc.get("calificacion"), "dez": mc.get("dez"), "p_eva_neg": mc.get("p_eva_neg"),
                        "mes": (S.get("p_eva_neg_oficial") or {}).get("mes") or S.get("ultimo_presentable"),
                        "fuente": f"pentagono/datos/serie.json · montecarlo (generado {S.get('generado', 's/d')})"}
    try:
        from pentagono import trilema as T
        ra = T.calcular().get("resumen_actual") or {}
        out["merton"] = {k: {"rating": (ra.get(k) or {}).get("rating"), "pd": (ra.get(k) or {}).get("pd"), "dd": (ra.get(k) or {}).get("dd")}
                         for k in ("merton_banco", "merton_agro")}
        out["merton"]["fuente"] = "pentagono/trilema.py · resumen_actual (12 meses móviles)"
    except Exception as e:  # noqa: BLE001
        out["merton"] = {"error": str(e)}
    of = AL.oficial_json()
    ej = max(of)
    a = of[ej]
    out["altman"] = {"ej": ej, "z": a["z"], "zona": AL.zona(a["z"]), "bre": a["bre"], "z_repetible": a.get("z_repetible"),
                     "bre_repetible": a.get("bre_repetible"), "pd1": a.get("pd1"), "pd5": a.get("pd5"),
                     "fuente": "valuacion/datos/valor_solvencia.json · altman.anual (" + AL.ETIQUETA + ")"}
    return out


def construir() -> dict:
    act = _actuales()
    m_b = (act.get("merton") or {}).get("merton_banco") or {}
    m_a = (act.get("merton") or {}).get("merton_agro") or {}
    v = act.get("valor") or {}
    al = act.get("altman") or {}
    escalas = [
        {"id": "valor", "nombre": "Escala de valor (V-)", "prefijo": "V-", "escribir_como": "V-BB",
         "pregunta": "¿Crea valor? Distancia del spread esperado al cero, en desvíos.",
         "mide": "DEZ = E[ROIC − WACC] ÷ σ(ROIC − WACC) en 10.000 escenarios del Monte Carlo del EVA de los próximos 12 meses.",
         "no_mide": "No es una calificación de crédito ni una probabilidad de default: una empresa puede pagar sus deudas y estar en V-C.",
         "modulo": "pentagono/motor.py · montecarlo()", "fuente": "Monte Carlo propio (impulsores del EVA con su volatilidad histórica)",
         "cortes": [{"grado": g, "regla": r, "desde": d} for g, r, d in ESCALA_VALOR],
         "hoy": {"grado": v.get("calificacion"), "valor": v.get("dez"), "unidad": "desvíos", "mes": v.get("mes"),
                 "extra": {"P(EVA<0)": v.get("p_eva_neg")}, "fuente": v.get("fuente")}},
        {"id": "merton", "nombre": "Calificación crediticia por Merton", "prefijo": "", "sufijo": "(Merton bancario) / (Merton agro)",
         "escribir_como": "BB (Merton agro)",
         "pregunta": "¿Puede pagar? Probabilidad de que el valor de los activos quede debajo de la deuda en un año.",
         "mide": "PD a un año = N(−DD) del modelo de Merton (activo como opción). Lente bancaria: sólo deuda financiera. Lente agro: toda la deuda, proveedores incluidos.",
         "no_mide": "No mide si se crea valor. Con la lente bancaria DESAB sale AAA porque casi no tiene bancos; la lente agro es la que mira a los proveedores.",
         "modulo": "pentagono/trilema.py · _rating_pd()", "fuente": "Merton (1974); cortes de PD por grado del módulo Trilema",
         "cortes": [{"grado": g, "pd_hasta": p, "semaforo": s} for g, p, s in ESCALA_MERTON],
         "hoy": {"grado": m_a.get("rating"), "valor": m_a.get("pd"), "unidad": "PD a 1 año (lente agro)",
                 "extra": {"Merton bancario": m_b.get("rating"), "PD bancaria": m_b.get("pd")},
                 "fuente": (act.get("merton") or {}).get("fuente")}},
        {"id": "bre", "nombre": "Grado equivalente de Altman (BRE)", "prefijo": "", "sufijo": "(BRE)", "escribir_como": "B+ (BRE)",
         "pregunta": "¿Se parece su balance al de las empresas que quebraron? El Z″ llevado a la calificación cuya mediana de Z″ es la más cercana por debajo.",
         "mide": AL.FORMULA + ". Grado = el primero de la tabla cuya mediana de Z″ no supera el Z″ de DESAB.",
         "no_mide": "Es contable (balance al cierre), no de mercado; no mide valor. Las zonas (segura, gris, crítica) son otra lectura del mismo Z″.",
         "modulo": "altman.py · bre()", "fuente": "Altman, Hotchkiss y Wang (2019), cap. 9: medianas de Z″ por calificación (94 presentaciones 2010–2013)",
         "cortes": [{"grado": g, "z_mediana": z} for g, z in AL.BRE],
         "zonas": {"segura": f"Z″ ≥ {AL.SEGURA:.2f}".replace(".", ","), "gris": f"{AL.CRITICA:.2f}–{AL.SEGURA:.2f}".replace(".", ","),
                   "critica": f"Z″ < {AL.CRITICA:.2f}".replace(".", ","), "sin_constante": AL.ZONAS["sin_constante"]},
         "hoy": {"grado": al.get("bre"), "valor": al.get("z"), "unidad": f"Z″ EJ{str(al.get('ej', ''))[2:]}", "zona": al.get("zona"),
                 "extra": {"Z″ repetible": al.get("z_repetible"), "BRE repetible": al.get("bre_repetible"), "PD 1 año del grado": al.get("pd1")},
                 "fuente": al.get("fuente")}},
    ]
    choques = []
    hoy = {e["id"]: (e["hoy"] or {}).get("grado") for e in escalas}
    base = lambda g: (g or "").replace("V-", "").rstrip("+-")
    ids = list(hoy)
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            if hoy[ids[i]] and hoy[ids[j]] and base(hoy[ids[i]]) == base(hoy[ids[j]]):
                choques.append(f"{hoy[ids[i]]} ({ids[i]}) y {hoy[ids[j]]} ({ids[j]}) comparten letras y miden cosas distintas")
    out = {"version": VERSION, "fecha": FECHA, "generado": datetime.now().isoformat(timespec="seconds"),
           "regla": "Una letra de calificación nunca va sola: «V-BB» (valor), «BB (Merton agro)» (crédito), «B+ (BRE)» (Altman).",
           "escalas": escalas, "choques_de_letras_hoy": choques, "altman": AL.meta()}
    try:
        out["control_z2"] = AL.control()
    except Exception as e:  # noqa: BLE001
        out["control_z2"] = {"ok": False, "error": str(e)}
    return out


def verificar(d: dict | None = None) -> list[str]:
    """Que los cortes del glosario sean los del código (si alguien cambia un corte, el glosario avisa)."""
    import inspect
    errores = []
    from pentagono import motor as MO
    from pentagono import trilema as T
    src = inspect.getsource(MO)
    for g, _, dsd in ESCALA_VALOR:
        if dsd is not None and f'"{g}" if dez >= {dsd:g}' not in src:
            errores.append(f"corte de {g} distinto en pentagono/motor.py")
    for g, p, s in ESCALA_MERTON:
        if p is not None and T._rating_pd(p) != (g, s):
            errores.append(f"corte de {g} (PD ≤ {p}) distinto en pentagono/trilema.py")
    return errores


def leer(rehacer: bool = False) -> dict:
    if rehacer or not SAL.exists():
        d = construir()
        d["verificacion_cortes"] = verificar(d)
        txt = json.dumps(d, ensure_ascii=False, indent=1, default=float)
        SAL.write_text(txt, encoding="utf-8")
        SAL_WEB.write_text(txt, encoding="utf-8")
        return d
    return json.loads(SAL.read_text(encoding="utf-8"))


def rutas():
    import asyncio

    from starlette.requests import Request
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    async def api(req: Request):
        try:
            return JSONResponse(await asyncio.to_thread(leer, req.query_params.get("rehacer") == "1"))
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)
    return [Route("/api/pentagono/glosario-escalas", api)]


if __name__ == "__main__":
    d = leer(True)
    for e in d["escalas"]:
        h = e["hoy"]
        print(f"{e['nombre']:40s} hoy {h.get('grado')}  ({h.get('valor')})")
    print("choques:", d["choques_de_letras_hoy"])
    print("cortes:", d["verificacion_cortes"] or "iguales al código")
