"""Estado de resultados de gestión para comparar ejercicios, meses y presupuestos (USD).

Líneas (mismas para lo real y para cada presupuesto):
  Ventas · Costo de ventas · Margen bruto · Bonificaciones y otros ingresos · Gastos variables · Contribución marginal ·
  Gastos fijos · Gastos semifijos y no recurrentes · EBITDA · Amortizaciones · EBIT · Resultados financieros ·
  Impuesto a las ganancias · Resultado neto
  Contribución marginal = margen bruto + bonificaciones y otros ingresos + gastos variables (lo que queda para pagar la estructura).
  «Bonificaciones y otros ingresos» se toma como residuo: EBITDA − margen bruto − gastos (variables, fijos y semifijos), así el EBITDA
  de cada fuente queda idéntico al de su estado de resultados.

Fuentes de lo real:
  · desde julio de 2022: el estado de resultados de la foto de la plataforma (base.cargar → er), el mismo motor que el presupuesto y el
    explorador de operaciones (comparación de iguales contra el presupuesto y drill hasta el comprobante);
  · antes: la serie del Tablero Dirección (estados/direccion_hist.py, desde 2010). EBITDA y resultado neto coinciden con la foto en los
    ejercicios que se superponen; el margen bruto difiere por dónde se ubican las bonificaciones (la pantalla lo advierte).
Presupuestos: las versiones del motor (presupuesto.sqlite), el presupuesto por organigrama (EJ27R) y el de DESAB (TABLA, EJ26: sólo ventas y
gastos por clasificación fijo / variable / semifijo).
"""
from __future__ import annotations

import json
import pathlib

import numpy as np

import nucleo as N

AQUI = pathlib.Path(__file__).parent
LINEAS = ["Ventas", "Costo de ventas", "Margen bruto", "Bonificaciones y otros ingresos", "Gastos variables", "Contribución marginal",
          "Gastos fijos", "Gastos semifijos y no recurrentes", "EBITDA", "Amortizaciones", "EBIT", "Resultados financieros",
          "Impuesto a las ganancias", "Resultado neto"]
DESDE_BASE = "2022-07"
_cache: dict = {}
MES_TXT = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']
F_MES = lambda ym: f"{MES_TXT[int(ym[5:7]) - 1]}-{ym[2:4]}" if ym else ''


def _ej(ym: str) -> int:
    return int(ym[:4]) + (int(ym[5:7]) >= 7)


def _desde_er(E, meses) -> dict:
    """Líneas estándar desde un estado de resultados del motor (DataFrame ym × columnas de base.ORDEN_ER)."""
    g = lambda c: np.array([float(E.at[m, c]) if (m in E.index and c in E.columns and E.at[m, c] == E.at[m, c]) else 0.0 for m in meses])
    V, CV, MB = g("Ventas"), g("Costo de ventas"), g("Margen bruto")
    GV, GF, GO = g("Gastos: variable"), g("Gastos: fijo"), g("Gastos: semifijo y no recurrente")
    EB, AM, RF, IG = g("EBITDA"), g("Amortizaciones"), g("Resultados financieros"), g("Impuesto a las ganancias")
    OI = EB - MB - GV - GF - GO
    EBIT = EB + AM
    return {"Ventas": V, "Costo de ventas": CV, "Margen bruto": MB, "Bonificaciones y otros ingresos": OI, "Gastos variables": GV,
            "Contribución marginal": MB + OI + GV, "Gastos fijos": GF, "Gastos semifijos y no recurrentes": GO, "EBITDA": EB,
            "Amortizaciones": AM, "EBIT": EBIT, "Resultados financieros": RF, "Impuesto a las ganancias": IG, "Resultado neto": EBIT + RF + IG}


def _desde_tablero(meses) -> dict:
    p = pathlib.Path(N.TRABAJO) / "estados" / "direccion.json"
    if not p.exists():
        p = AQUI.parent / "datos" / "estados" / "direccion.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    M, R = d["m"], d["r"]
    ix = {m: i for i, m in enumerate(M)}
    g = lambda k: np.array([((R.get(k) or [])[ix[m]] or 0.0) * 1e3 if m in ix else 0.0 for m in meses])
    V, CV, OI, CI, GV, GF, GO, AM, RF, IG = (g(k) for k in ("V", "CV", "OI", "CI", "GV", "GF", "GO", "AM", "RF", "IG"))
    MB = V + CV
    OIt = OI + CI
    EB = MB + OIt + GV + GF + GO
    return {"Ventas": V, "Costo de ventas": CV, "Margen bruto": MB, "Bonificaciones y otros ingresos": OIt, "Gastos variables": GV,
            "Contribución marginal": MB + OIt + GV, "Gastos fijos": GF, "Gastos semifijos y no recurrentes": GO, "EBITDA": EB,
            "Amortizaciones": AM, "EBIT": EB + AM, "Resultados financieros": RF, "Impuesto a las ganancias": IG, "Resultado neto": EB + AM + RF + IG}


def _l(d: dict) -> dict:
    return {k: [None if x is None or x != x else round(float(x), 2) for x in v] if v is not None else None for k, v in d.items()}


# Valor: NOPAT, capital, cargo por capital y EVA de cada mes (USD). ROIC = NOPAT ÷ capital promedio; WACC = cargo ÷ capital promedio.
VALOR = ["NOPAT", "Capital", "Cargo por capital", "EVA"]


def _estructura(d: dict) -> dict:
    """Gastos de estructura = gastos fijos + gastos semifijos y no recurrentes (lo que no se mueve con la venta)."""
    gf, go = d.get("Gastos fijos"), d.get("Gastos semifijos y no recurrentes")
    d["Gastos de estructura"] = None if gf is None or go is None else np.asarray(gf, float) + np.asarray(go, float)
    return d


def _valor_real(meses) -> dict:
    """NOPAT, capital, cargo y EVA de cada mes con el método de la plataforma (serie del pentágono, M USD → USD)."""
    S = json.loads((AQUI / "datos" / "serie.json").read_text(encoding="utf-8"))
    m = {x["ym"]: x.get("mes") or {} for x in S["meses"]}
    g = lambda k: [m[ym][k] * 1e6 if ym in m and m[ym].get(k) is not None else None for ym in meses]
    return {"NOPAT": g("nopat"), "Capital": g("K"), "Cargo por capital": g("cargo"), "EVA": g("eva")}


def calcular() -> dict:
    import ppto_servicio as PS
    import motor
    X = PS.real()
    E = X["er"]
    hasta = str(E.index[-1])
    p = json.loads((pathlib.Path(N.TRABAJO) / "estados" / "direccion.json").read_text(encoding="utf-8")) if (pathlib.Path(N.TRABAJO) / "estados" / "direccion.json").exists() \
        else json.loads((AQUI.parent / "datos" / "estados" / "direccion.json").read_text(encoding="utf-8"))
    m0 = max(p["m"][0], "2010-07")
    meses, y, m = [], int(m0[:4]), int(m0[5:7])
    while f"{y}-{m:02d}" <= hasta:
        meses.append(f"{y}-{m:02d}"); m += 1
        if m > 12:
            m, y = 1, y + 1
    viejos = [x for x in meses if x < DESDE_BASE]
    nuevos = [x for x in meses if x >= DESDE_BASE]
    A, B = _desde_tablero(viejos), _desde_er(E, nuevos)
    real = _estructura({k: list(A[k]) + list(B[k]) for k in LINEAS})
    try:
        real.update(_valor_real(meses))
    except Exception:
        real.update({k: [None] * len(meses) for k in VALOR})
    # presupuestos
    pres = []
    try:
        with PS._con() as c:
            vers = c.execute("SELECT id, nombre, estado, modificado FROM versiones ORDER BY id").fetchall()
        for vid, nom, est, mod in vers:
            v = PS._version(vid)
            o = motor.calcular(v["supuestos"])
            Ev = o["er"]
            mm = [str(x) for x in Ev.index]
            lin = _estructura(_desde_er(Ev, mm))
            try:
                nop, car = np.asarray(o["nopat"], float), np.asarray(o["cargo"], float)
                lin.update({"NOPAT": nop, "Cargo por capital": car, "EVA": nop - car,
                            "Capital": np.asarray(o["indicadores"]["capital"], float)})
            except Exception:
                pass
            pres.append({"id": f"v{vid}", "nombre": nom, "estado": est, "modificado": mod, "ej": _ej(mm[0]), "meses": mm,
                         "lineas": _l(lin), "completo": True, "fuente": "Versión del presupuesto de la plataforma (motor)"})
    except Exception as e:
        pres.append({"id": "error_versiones", "nombre": f"Versiones no disponibles: {e}", "meses": [], "lineas": {}, "completo": False})
    try:
        import pandas as pd
        import presupuesto_org as PO
        r = PO._calc()
        if r:
            P0, V0 = r[0], r[1]
            L = {}
            for _pid, l in V0.items():
                for k, a in l.items():
                    L[k] = L.get(k, 0) + a
            D = PO.K.derivadas(L)
            meta = P0["meta"]; mm = meta["meses"]
            Eo = pd.DataFrame({k: [float(x) for x in D[k]] for k in PO.K.ORDEN}, index=mm)
            pres.append({"id": "org", "nombre": f"Presupuesto por organigrama {meta.get('ciclo', 'EJ27R')} (real hasta {F_MES(meta.get('cerrado'))})",
                         "ej": _ej(mm[0]), "meses": mm, "lineas": _l(_estructura(_desde_er(Eo, mm))), "completo": True, "real_hasta": meta.get("cerrado"),
                         "fuente": "Presupuesto por organigrama (presupuesto_org): real hasta el último cierre y presupuesto por partida después"})
    except Exception as e:
        pres.append({"id": "error_org", "nombre": f"Presupuesto por organigrama no disponible: {e}", "meses": [], "lineas": {}, "completo": False})
    try:
        from . import presupuesto as PD
        P = PD.leer()
        mm = P["meses"]
        z = lambda: np.zeros(12)
        V, GV, GF, GO = z(), z(), z(), z()
        for f in P["ventas"]:
            V += np.array(f["v"])
        for f in P["gastos"]:
            c = (f.get("Clasificación") or "").upper()
            (GV if c.startswith("VARIABLE") else GO if c.startswith("SEMI") else GF).__iadd__(-np.array(f["v"]))
        lin = {k: None for k in LINEAS}
        lin.update({"Ventas": V, "Gastos variables": GV, "Gastos fijos": GF, "Gastos semifijos y no recurrentes": GO})
        _estructura(lin)
        pres.append({"id": "desab26", "nombre": "Presupuesto de DESAB EJ26 (TABLA: ventas y gastos)", "ej": P["ej"], "meses": mm,
                     "lineas": _l(lin), "completo": False, "fuente": P["fuente"],
                     "nota": "La planilla de DESAB presupuesta ventas y gastos por clasificación; no presupuesta costo ni margen."})
    except Exception:
        pass
    lineas = LINEAS[:LINEAS.index("Gastos semifijos y no recurrentes") + 1] + ["Gastos de estructura"] + LINEAS[LINEAS.index("Gastos semifijos y no recurrentes") + 1:]
    return {"lineas": lineas, "valor": VALOR, "meses": meses, "real": _l(real), "desde_base": DESDE_BASE, "hasta": hasta,
            "cerrado": X.get("cerrado"), "presupuestos": pres,
            "nota": "Desde julio de 2022, estado de resultados de la plataforma (el mismo motor del presupuesto y del explorador). Antes, la serie "
                    "del Tablero Dirección: EBITDA y resultado neto coinciden; el margen bruto puede diferir porque ubica las bonificaciones en "
                    "otros ingresos. Contribución marginal = margen bruto + bonificaciones y otros ingresos − gastos variables."}


def leer() -> dict:
    import os
    fuentes = [pathlib.Path(N.TRABAJO) / "real.pkl", pathlib.Path(N.TRABAJO) / "presupuesto.sqlite", pathlib.Path(N.TRABAJO) / "presupuesto_org.sqlite",
               pathlib.Path(__file__), AQUI / "datos" / "presupuesto_desab.xlsx", AQUI / "datos" / "serie.json"]
    firma = tuple(os.path.getmtime(p) if p.exists() else 0 for p in fuentes)
    if _cache.get("firma") != firma:
        _cache.clear(); _cache["firma"] = firma; _cache["d"] = calcular()
    return _cache["d"]
