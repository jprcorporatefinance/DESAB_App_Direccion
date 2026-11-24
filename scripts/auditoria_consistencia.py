"""Auditoría de consistencia de cifras de la plataforma DESAB (24/11/2026).

Regla del usuario: «lo que decimos en un lugar tiene que ser igual en los otros lugares» y «los números del Pentágono son los que valen».
Lee por HTTP una instancia de la plataforma (por defecto http://127.0.0.1:8797, levantada con DESAB_SIN_LOGIN=1) y compara cada cifra
clave de cada pantalla contra la canónica (GET /api/pentagono/cifras = Pentágono + valor_solvencia + config).

    python -X utf8 scripts/auditoria_consistencia.py [--base http://127.0.0.1:8797] [--json salida.json]

Sale con código 1 si alguna comparación de la misma cifra, mismo período, difiere más que la tolerancia. Las cifras que son otra
medición (otra definición u otro período) se listan como «rótulo»: no fallan, pero tienen que estar rotuladas en pantalla.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request

TOL = {"M": 0.015, "%": 0.0006, "x": 0.015, "d": 0.6}


def get(base: str, ruta: str, timeout: int = 300):
    try:
        with urllib.request.urlopen(base.rstrip("/") + ruta, timeout=timeout) as r:
            return json.load(r)
    except Exception as e:  # noqa: BLE001
        return {"_error": f"{type(e).__name__}: {e}"}


def num_es(txt: str | None) -> float | None:
    """'−2,62 M' → -2.62 ; '12,2 %' → 0.122"""
    if not txt:
        return None
    m = re.search(r"([−-]?)\s*([\d.]+,\d+|\d+)", txt)
    if not m:
        return None
    v = float(m.group(2).replace(".", "").replace(",", "."))
    v = -v if m.group(1) else v
    return v / 100 if "%" in txt[m.end():m.end() + 3] else v


class Auditoria:
    def __init__(self):
        self.filas = []

    def comparar(self, cifra, unidad, periodo, canon, fuente_canon, otro, fuente_otro, tipo="igual"):
        """tipo «igual»: misma cifra y período, tiene que coincidir; «rótulo»: otra medición, sólo se informa."""
        if canon is None or otro is None:
            estado = "sin dato"
        elif tipo == "rótulo":
            estado = "rótulo"
        else:
            estado = "ok" if abs(canon - otro) <= TOL.get(unidad, 0.01) else "DIFIERE"
        self.filas.append(dict(cifra=cifra, unidad=unidad, periodo=periodo, canon=canon, fuente_canon=fuente_canon, otro=otro,
                               fuente_otro=fuente_otro, tipo=tipo, estado=estado))

    def imprimir(self):
        fmt = lambda v, u: "–" if v is None else (f"{v * 100:,.2f} %" if u == "%" else f"{v:,.3f}")
        w = max(len(f["cifra"]) for f in self.filas)
        for f in self.filas:
            print(f"{f['estado']:9} {f['cifra']:<{w}}  {fmt(f['canon'], f['unidad']):>12}  vs {fmt(f['otro'], f['unidad']):>12}  "
                  f"[{f['periodo']}] {f['fuente_otro']}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8797")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    B = a.base
    A = Auditoria()

    C = get(B, "/api/pentagono/cifras")
    if C.get("_error"):
        print("No se pudo leer /api/pentagono/cifras:", C["_error"]); return 2
    E, U = C["ej_cerrado"], C["ultimos_12m"]
    ej, ym = E["ej"], U["ym"]
    pE, pU = f"EJ{ej % 100:02d}", f"12 m a {ym}"
    CAN = "/api/pentagono/cifras"

    # ---------------------------------------------------------------- serie del Pentágono (la fuente) contra Rentabilidad
    rs = get(B, "/api/rentabilidad/serie")
    fr = next((f for f in rs.get("filas", []) if f.get("ej") == ej), {})
    for k, u in (("ventas", "M"), ("K", "M"), ("roic", "%"), ("wacc", "%"), ("eva", "M")):
        A.comparar(f"{k} (anual)", u, pE, E[k], CAN, fr.get(k), "/api/rentabilidad/serie")

    # ---------------------------------------------------------------- causas, equilibrio, comercial
    ca = get(B, "/api/causas/arbol").get("problema") or {}
    for k, u in (("ventas", "M"), ("K", "M"), ("roic", "%"), ("wacc", "%"), ("eva", "M"), ("nopat", "M")):
        A.comparar(f"{k} (anual)", u, pE, E[k], CAN, ca.get(k), "/api/causas/arbol · problema")
    eq = get(B, "/api/equilibrio/tablero")
    bs = eq.get("base_simulador") or {}
    A.comparar("wacc (anual)", "%", pE, E["wacc"], CAN, bs.get("wacc"), "/api/equilibrio/tablero · base_simulador")
    A.comparar("eva (anual)", "M", pE, E["eva"], CAN, (bs.get("eva") or 0) / 1e6 if bs.get("eva") is not None else None, "/api/equilibrio/tablero · base_simulador")
    A.comparar("capital K (anual)", "M", pE, E["K"], CAN, (bs.get("capital_inv") or 0) / 1e6 if bs.get("capital_inv") else None, "/api/equilibrio/tablero · capital_inv")
    A.comparar("ventas 12 m (contable, Equilibrio)", "M", f"12 m a {bs.get('mes')}", U["ventas"], CAN,
               (bs.get("ventas_12m") or 0) / 1e6 if bs.get("ventas_12m") else None, "/api/equilibrio/tablero · ventas_12m (estado de resultados de la plataforma, no BI)",
               "rótulo")
    cr = get(B, "/api/comercial/resumen")
    A.comparar("wacc (anual)", "%", pE, E["wacc"], CAN, cr.get("wacc"), "/api/comercial/resumen")
    A.comparar("wacc con costo (anual)", "%", pE, E["wacc_cc"], CAN, cr.get("wacc_cc"), "/api/comercial/resumen")

    # ---------------------------------------------------------------- EVA por plaza y por unidad: suman la empresa
    pl = get(B, "/api/rentabilidad/plazas")
    if pl.get("plazas"):
        s = sum(p["eva"] for p in pl["plazas"]) / 1e6
        sa = ((pl.get("sin_asignar") or {}).get("eva") or 0) / 1e6
        A.comparar("Σ EVA plazas + sin asignar", "M", pE, E["eva"], CAN, s + sa, "/api/rentabilidad/plazas")
        A.comparar("Σ EVA plazas (sin rentas macro)", "M", pE, E["eva"], CAN, s, "/api/rentabilidad/plazas (sin asignar aparte)", "rótulo")
        A.comparar("wacc (anual)", "%", pE, E["wacc"], CAN, pl.get("wacc"), "/api/rentabilidad/plazas")
    ru = get(B, "/api/rentabilidad/unidades")
    eu = next((e for e in ru.get("ejercicios", []) if e.get("ej") == ej), None)
    if eu:
        s = sum((x.get("eva") or 0) for x in eu["unidades"]) / 1e6 + ((eu.get("sin_asignar") or {}).get("eva") or 0) / 1e6
        A.comparar("Σ EVA unidades Rentabilidad + sin asignar", "M", pE, E["eva"], CAN, s, "/api/rentabilidad/unidades")
    ng = get(B, "/api/pentagono/negocios")
    v = ng.get("ventana") or {}
    if v:
        s = sum(x["eva"] for x in v["m12"]["unidades"].values())
        A.comparar("Σ EVA unidades Pentágono", "M", f"12 m a {v.get('ym')}", U["eva"], CAN, s, "/api/pentagono/negocios", "igual" if v.get("ym") == ym else "rótulo")
        A.comparar("wacc 12 m (negocios)", "%", f"12 m a {v.get('ym')}", U["wacc"], CAN, v.get("wacc"), "/api/pentagono/negocios")
    e26 = (ng.get("ejercicios") or {}).get(str(ej))
    if e26:
        s = sum(x["eva"] for x in e26["m12"]["unidades"].values())
        A.comparar("Σ EVA unidades Pentágono (ventana jun)", "M", pE, E["eva"], CAN, s, "/api/pentagono/negocios · 12 m a jun (no el anual oficial)", "rótulo")

    # ---------------------------------------------------------------- Dirección (12 meses) contra el Pentágono del mismo mes
    di = get(B, "/api/direccion")
    k = {x["l"]: x for x in di.get("kpis", [])}
    ev = k.get("EVA de 12 meses")
    if ev:
        p = get(B, f"/api/pentagono/cifras?mes={di.get('mes')}").get("mes") or {}
        A.comparar("EVA 12 m (Dirección)", "M", f"12 m a {di.get('mes')}", p.get("eva"), CAN + "?mes=", num_es(ev["v"]), "/api/direccion · KPI")
        roic_txt = re.search(r"ROIC ([^ ]+ %)", ev.get("s", ""))
        A.comparar("ROIC 12 m (Dirección)", "%", f"12 m a {di.get('mes')}", p.get("roic"), CAN + "?mes=", num_es(roic_txt.group(1)) if roic_txt else None, "/api/direccion · KPI")
    cj = k.get("Caja y deuda bancaria")
    if cj:
        A.comparar("caja mínima (Dirección)", "M", "política", C["tesoreria"]["caja_minima"], CAN, num_es(cj.get("ayuda", "").split("mínima de")[-1]), "/api/direccion · ayuda")

    # ---------------------------------------------------------------- caja mínima, tesorería, Donaldson
    tr = get(B, "/api/tesoreria/resumen")
    A.comparar("caja mínima (Tesorería)", "M", "política", C["tesoreria"]["caja_minima"], CAN, (tr.get("caja_minima") or 0) / 1e6 if tr.get("caja_minima") else None, "/api/tesoreria/resumen")
    vr = get(B, "/api/valuacion/resumen").get("cifras") or {}
    A.comparar("caja mínima (Donaldson)", "M", "política", C["tesoreria"]["caja_minima"], CAN, (vr.get("donaldson") or {}).get("caja_minima"), "/api/valuacion/resumen · donaldson")
    A.comparar("wacc (Valuación)", "%", pE, E["wacc"], CAN, vr.get("wacc_efectivo"), "/api/valuacion/resumen")
    A.comparar("Z″ (Valuación)", "x", pE, E["z2"], CAN, vr.get("z_ej26"), "/api/valuacion/resumen")
    A.comparar("PD Merton (Valuación)", "%", pE, E["merton_pd"], CAN, vr.get("merton_pd_ej26"), "/api/valuacion/resumen")

    # ---------------------------------------------------------------- plan de valor y trilema (dentro del Pentágono)
    pp = get(B, "/api/pentagono/plan")
    pr = pp.get("presupuesto") or {}
    A.comparar("wacc (plan, presupuesto)", "%", pE, E["wacc"], CAN, pr.get("wacc"), "/api/pentagono/plan · presupuesto")
    A.comparar("caja mínima (plan)", "M", "política", C["tesoreria"]["caja_minima"], CAN, (pr.get("caja") or {}).get("caja_minima"), "/api/pentagono/plan · caja")
    A.comparar("Z″ (plan)", "x", pE, E["z2"], CAN, ((pr.get("solvencia") or {}).get("ej26") or {}).get("z"), "/api/pentagono/plan · solvencia")
    uv = (pp.get("unidades") or {}).get("ultima_ventana") or {}
    if uv:
        A.comparar("wacc 12 m (plan, unidades)", "%", f"12 m a {uv.get('ym')}", U["wacc"], CAN, uv.get("wacc"), "/api/pentagono/plan · ultima_ventana",
                   "igual" if uv.get("ym") == ym else "rótulo")
        op = (pp.get("unidades") or {}).get("optimos") or {}
        A.comparar("Σ EVA unidades (plan, óptimos)", "M", f"12 m a {uv.get('ym')}", U["eva"], CAN, sum((o.get("eva_unidad_12m") or 0) for o in op.values()),
                   "/api/pentagono/plan · optimos.eva_unidad_12m", "igual" if uv.get("ym") == ym else "rótulo")
    tl = get(B, "/api/pentagono/trilema")
    ra = tl.get("resumen_actual") or {}
    A.comparar("EVA 12 m (Trilema)", "M", pU, U["eva"], CAN, ra.get("eva_12m"), "/api/pentagono/trilema", "igual" if tl.get("ultimo_mes") == ym else "rótulo")
    A.comparar("wacc 12 m (Trilema)", "%", pU, U["wacc"], CAN, ra.get("wacc_12m"), "/api/pentagono/trilema", "igual" if tl.get("ultimo_mes") == ym else "rótulo")
    A.comparar("Z″ (Trilema)", "x", pE, E["z2"], CAN, ra.get("z2"), "/api/pentagono/trilema")
    A.comparar("PD Merton agro (Trilema)", "%", pE, E["merton_pd"], CAN, (ra.get("merton_agro") or {}).get("pd"), "/api/pentagono/trilema (KMV con proveedores: otra medición)", "rótulo")

    # ---------------------------------------------------------------- manual de la Dirección
    for cap in ("roic", "capital"):
        m = get(B, f"/api/pentagono/manual/{cap}")
        f = next((x for x in m.get("ejercicios", []) if x.get("ej") == ej), {})
        for kk, u in (("ventas", "M"), ("K", "M"), ("roic", "%"), ("wacc", "%"), ("eva", "M")):
            A.comparar(f"{kk} (anual)", u, pE, E[kk], CAN, f.get(kk), f"/api/pentagono/manual/{cap}")
    mr = get(B, "/api/pentagono/manual/riesgo")
    A.comparar("eva (anual)", "M", pE, E["eva"], CAN, (mr.get("exposiciones") or {}).get("eva"), "/api/pentagono/manual/riesgo")
    A.comparar("P(EVA<0) (manual riesgo)", "%", pU, U["p_eva_neg_montecarlo"], CAN, ((mr.get("sim") or {}).get("historia") or {}).get("p_eva_neg"),
               "/api/pentagono/manual/riesgo · sim (simulación propia del capítulo)", "rótulo")

    A.imprimir()
    n = sum(f["estado"] == "DIFIERE" for f in A.filas)
    print(f"\n{len(A.filas)} comparaciones · {n} difieren · {sum(f['estado'] == 'rótulo' for f in A.filas)} con otro rótulo · "
          f"{sum(f['estado'] == 'sin dato' for f in A.filas)} sin dato")
    if a.json:
        json.dump({"canonicas": C, "comparaciones": A.filas}, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main())
