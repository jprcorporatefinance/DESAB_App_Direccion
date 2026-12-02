"""Altman Z″ para mercados emergentes: la ÚNICA fórmula de la plataforma (revisión del Finance Council del 30/11/2026, punto 4).

Antes había ocho cálculos que no coincidían (EJ26: 5,14 en Valuación, 5,04 en Rentabilidad, 5,02 en Equilibrio, 4,52 en el Trilema) por
dos razones: tres EBIT distintos y dos definiciones de X1. Desde esta versión todos los módulos llaman a este archivo.

    Z″ = 3,25 + 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4         (Altman, Hartzell y Peck 1995; sin X5)

    X1 = capital de trabajo ÷ activo = (activo corriente − pasivo corriente) ÷ activo
         activo corriente = cuentas 1.1 del plan de DESAB; pasivo corriente = cuentas 2.1 (2.2 no corriente es cero en EJ16–EJ27).
         Bienes de uso (1.2.01–04), inversiones (1.2.05) y créditos no corrientes (1.2.06) NO son capital de trabajo.
    X2 = patrimonio neto ÷ activo (el balance de BI no separa resultados acumulados; se usa el PN, como en la valuación)
    X3 = EBIT ÷ activo, con el EBIT operativo de la capa BI (ebit_operativo: margen a reposición + tenencia + servicios − estructura,
         con la remedición y los intereses en pesos del capital de trabajo): el de la medición oficial. Para un ejercicio, la suma jul–jun;
         para un mes, los 12 meses móviles.
    X4 = patrimonio neto ÷ pasivo total

Zonas (Altman 1995, con la constante): segura ≥ 5,85 · gris 4,35–5,85 · crítica < 4,35. Sin la constante son las mismas zonas corridas
3,25 (2,60 y 1,10): nunca se compara un Z″ con constante contra los cortes sin constante. La plataforma informa siempre CON constante.

El grado equivalente (BRE, «bond rating equivalent») sale de las medianas de Z″ por calificación de Altman, Hotchkiss y Wang (2019), cap. 9.
Es una escala distinta de la de valor («V-») y de la crediticia de Merton: ver glosario_escalas.json.
"""
from __future__ import annotations

import json
import os
import pathlib
import time

RAIZ = pathlib.Path(__file__).resolve().parent
BI = pathlib.Path(os.environ.get("DESAB_BI_DATOS", str(RAIZ.parent / "desab-clarion-mcp" / "desab_bi" / "datos")))

VERSION = "1.0"
FECHA = "2026-11-30"
ETIQUETA = f"Altman Z″ v{VERSION} · {FECHA[8:10]}/{FECHA[5:7]}/{FECHA[:4]}"

CONSTANTE = 3.25
PESOS = {"X1": 6.56, "X2": 3.26, "X3": 6.72, "X4": 1.05}
SEGURA, CRITICA = 5.85, 4.35                       # con constante
ZONAS = {"con_constante": {"segura": SEGURA, "critica": CRITICA},
         "sin_constante": {"segura": round(SEGURA - CONSTANTE, 2), "critica": round(CRITICA - CONSTANTE, 2)}}
FORMULA = ("Z″ = 3,25 + 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4 (emergentes, sin X5); X1 = (activo corriente 1.1 − pasivo corriente 2.1) ÷ activo, "
           "X2 = PN ÷ activo, X3 = EBIT operativo (BI) ÷ activo, X4 = PN ÷ pasivo. Segura ≥ 5,85 · gris 4,35–5,85 · crítica < 4,35")
FUENTE = ("altman.py (fórmula única, " + ETIQUETA + "); balance al cierre de capa BI (metricas_mensuales.csv) con el activo no corriente "
          "de las cuentas 1.2 del mayor (extraer.leer → patrimonial, a dólar de cierre)")

# Altman, Hotchkiss y Wang (2019), cap. 9: medianas de Z″ por calificación (de mayor a menor)
BRE = [("AAA/AA+", 8.80), ("AA/AA-", 8.40), ("A+", 8.22), ("A", 6.94), ("A-", 6.12), ("BBB+", 5.80), ("BBB", 5.75), ("BBB-", 5.70),
       ("BB+", 5.65), ("BB", 5.52), ("BB-", 5.07), ("B+", 4.81), ("B", 4.03), ("B-", 3.74), ("CCC+", 2.84), ("CCC", 2.57),
       ("CCC-", 1.72), ("CC/D", 0.05)]


# ------------------------------------------------------------------ fórmula
def z(x1: float, x2: float, x3: float, x4: float) -> float:
    return CONSTANTE + PESOS["X1"] * x1 + PESOS["X2"] * x2 + PESOS["X3"] * x3 + PESOS["X4"] * x4


def zona(zv: float | None) -> str | None:
    if zv is None or zv != zv:
        return None
    return "segura" if zv >= SEGURA else "gris" if zv >= CRITICA else "crítica"


def semaforo(zv: float | None) -> str | None:
    zn = zona(zv)
    return {"segura": "ok", "gris": "av", "crítica": "no"}.get(zn) if zn else None


def bre(zv: float) -> str:
    """Grado equivalente: el primer grado cuya mediana de Z″ no supera el Z″."""
    for nom, med in BRE:
        if zv >= med:
            return nom
    return "CC/D"


def ratios(activo, activo_corriente, pasivo, pasivo_corriente, pn, ebit) -> dict:
    """X1–X4 y Z″ de un balance. pasivo_corriente None = todo el pasivo es corriente (caso DESAB)."""
    pc = pasivo if pasivo_corriente is None else pasivo_corriente
    x = {"x1": (activo_corriente - pc) / activo, "x2": pn / activo, "x3": ebit / activo, "x4": pn / pasivo}
    zv = z(x["x1"], x["x2"], x["x3"], x["x4"])
    return {**x, "z": zv, "zona": zona(zv), "bre": bre(zv)}


def desde_balance(activo, pasivo, pn, no_corriente, ebit, pasivo_no_corriente: float = 0.0) -> dict:
    """Atajo para los módulos que tienen el activo no corriente en vez del corriente (proyecciones)."""
    return ratios(activo, activo - no_corriente, pasivo, pasivo - pasivo_no_corriente, pn, ebit)


def aportes(r: dict) -> dict:
    """Aporte de cada factor (peso × ratio) para los gráficos descompuestos."""
    return {"X1": PESOS["X1"] * r["x1"], "X2": PESOS["X2"] * r["x2"], "X3": PESOS["X3"] * r["x3"], "X4": PESOS["X4"] * r["x4"]}


def meta() -> dict:
    """Lo que acompaña cada salida: versión, fecha, fórmula, zonas y pesos."""
    return {"version": VERSION, "fecha": FECHA, "etiqueta": ETIQUETA, "formula": FORMULA, "constante": CONSTANTE, "pesos": PESOS,
            "zonas": ZONAS, "fuente": FUENTE}


# ------------------------------------------------------------------ datos reales
_cache: dict = {}


def _ej(mes: str) -> int:
    return int(mes[:4]) + (int(mes[5:7]) >= 7)


def _no_corriente() -> dict:
    """Activo no corriente (cuentas 1.2) por mes, en M USD a dólar de cierre; también el detalle 1.2.05 y 1.2.06."""
    import extraer
    p = extraer.DIR / "real.pkl"
    k = ("nc", p.stat().st_mtime if p.exists() else 0)
    if k in _cache:
        return _cache[k]
    import ppto_servicio
    R = extraer.leer()
    tc = ppto_servicio.real()["tc"].cierre
    P = R["patrimonial"]
    c = P.cta.astype(str)
    nc = P[c.str.startswith("1.2")].assign(g=c.str[:6]).pivot_table(index="ym", columns="g", values="ars", aggfunc="sum").fillna(0.0)
    nc = nc.reindex(sorted(set(nc.index) | set(tc.index))).fillna(0.0).cumsum()
    out = {}
    for m in nc.index:
        t = tc.get(m)
        if t is None or t != t or t <= 0:
            continue
        r = nc.loc[m] / t / 1e6
        out[m] = {"no_corriente": float(r.sum()), "bienes_uso": float(r[[g for g in r.index if g < "1.2.05"]].sum()),
                  "inversiones": float(r.get("1.2.05", 0.0)), "creditos_nc": float(r.get("1.2.06", 0.0))}
    _cache.clear()
    _cache[k] = out
    return out


def _metricas():
    import pandas as pd
    p = BI / "metricas" / "metricas_mensuales.csv"
    k = ("m", p.stat().st_mtime)
    if k not in _cache:
        _cache[k] = pd.read_csv(p, sep=";", index_col=0)
    return _cache[k]


def mensual() -> dict:
    """Z″ al cierre de cada mes (balance BI + no corriente del mayor; EBIT operativo de 12 meses móviles). {mes: fila}."""
    M = _metricas()
    NC = _no_corriente()
    e12 = M.ebit_operativo.fillna(0.0).rolling(12, min_periods=12).sum()
    out = {}
    for mes, b in M.iterrows():
        nc = NC.get(mes)
        A, P, PN = b.activo_total, b.pasivo_total, b.patrimonio
        if nc is None or not A or A <= 1 or not P or P <= 0 or e12.get(mes) != e12.get(mes):
            continue
        r = ratios(A, A - nc["no_corriente"], P, None, PN, float(e12[mes]))
        out[mes] = {"mes": mes, "activo": A, "activo_corriente": A - nc["no_corriente"], "no_corriente": nc["no_corriente"], "pasivo": P,
                    "pn": PN, "bienes_uso": b.bienes_uso, "ebit_12m": float(e12[mes]), **r}
    return out


def ejercicio(ej: int, ebit: float | None = None) -> dict | None:
    """Z″ de un ejercicio: balance al 30/6 y EBIT operativo jul–jun (o el EBIT que se pase, p. ej. el repetible)."""
    M = _metricas()
    mes = f"{ej}-06"
    if mes not in M.index:
        return None
    b = M.loc[mes]
    nc = _no_corriente().get(mes)
    if nc is None:
        return None
    meses = [m for m in M.index if _ej(m) == ej]
    eb = float(M.loc[meses, "ebit_operativo"].fillna(0.0).sum()) if ebit is None else float(ebit)
    A, P, PN = float(b.activo_total), float(b.pasivo_total), float(b.patrimonio)
    r = ratios(A, A - nc["no_corriente"], P, None, PN, eb)
    return {"ej": ej, "TA": A, "PN": PN, "pasivo": P, "BU": float(b.bienes_uso), "activo_corriente": A - nc["no_corriente"],
            "no_corriente": nc["no_corriente"], "inversiones": nc["inversiones"], "creditos_nc": nc["creditos_nc"], "ebit": eb, **r,
            "aporte": aportes(r), "version": VERSION}


def otros_no_corrientes(hasta: str | None = None) -> float:
    """Inversiones (1.2.05) + créditos no corrientes (1.2.06) del último cierre real: se mantienen fijos en las proyecciones."""
    NC = _no_corriente()
    ms = [m for m in sorted(NC) if hasta is None or m <= hasta]
    if not ms:
        return 0.0
    u = NC[ms[-1]]
    return u["inversiones"] + u["creditos_nc"]


def creditos_no_corrientes(hasta: str | None = None) -> float:
    """Sólo los créditos no corrientes (1.2.06) del último cierre real, para balances que ya traen las inversiones aparte."""
    NC = _no_corriente()
    ms = [m for m in sorted(NC) if hasta is None or m <= hasta]
    return NC[ms[-1]]["creditos_nc"] if ms else 0.0


def z_vector(activo, pasivo, pn, no_corriente, ebit):
    """La misma fórmula sobre series de pandas o arrays (proyecciones mes a mes)."""
    return z((activo - no_corriente - pasivo) / activo, pn / activo, ebit / activo, pn / pasivo)


def oficial_json() -> dict:
    """{ej: z} de valuacion/datos/valor_solvencia.json (la salida publicada)."""
    p = RAIZ / "valuacion" / "datos" / "valor_solvencia.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    return {int(a["ej"]): a for a in d["altman"]["anual"]}


# ------------------------------------------------------------------ control: un solo Z″ en todas las salidas
EJ_CONTROL = (2024, 2025, 2026)


def _salidas() -> list[tuple[str, str, dict, int | None]]:
    """(salida, de dónde sale, {ej: z}, decimales publicados o None = sin redondeo). Cada lectura en su try: una salida rota se informa."""
    out = []

    def leer(nombre, origen, fn, dec=None):
        try:
            out.append((nombre, origen, {int(k): float(v) for k, v in fn().items() if v is not None}, dec))
        except Exception as e:  # noqa: BLE001
            out.append((nombre, origen + f" — error: {e}", {}, dec))

    leer("Valuación · valor y solvencia", "valuacion/datos/valor_solvencia.json · altman.anual",
         lambda: {e: a["z"] for e, a in oficial_json().items() if e in EJ_CONTROL})

    def _rent():
        import rentabilidad as R
        return {f["ej"]: f.get("z") for f in R.serie()["filas"] if f["ej"] in EJ_CONTROL}
    leer("Rentabilidad · serie", "rentabilidad.serie() · filas[].z (/api/rentabilidad/serie)", _rent)

    def _equi():
        import extraer
        import ppto_servicio
        import equilibrio as E
        F, _ = E._desde_foto(ppto_servicio.real(), extraer.leer())
        return {e: (F.get(f"{e}-06") or {}).get("z2") for e in EJ_CONTROL}
    leer("Equilibrio financiero · tablero mensual (junio)", "equilibrio._desde_foto() · z2 del mes de cierre", _equi)

    def _motor():
        import pandas as pd
        d = pd.read_parquet(RAIZ / "motor_proyeccion" / "datos" / "fase6" / "indicadores_real.parquet")
        return {e: float(d.at[f"{e}-06", "z2"]) for e in EJ_CONTROL if f"{e}-06" in d.index}
    leer("Motor de proyección · indicadores reales (junio)", "motor_proyeccion/datos/fase6/indicadores_real.parquet · z2", _motor)

    def _tri():
        from pentagono import trilema as T
        fl = [{"ej": e} for e in EJ_CONTROL]
        T._z2_oficial(fl)
        return {f["ej"]: f.get("z2") for f in fl}
    leer("Trilema · flujos anuales", "pentagono/trilema.py · _z2_oficial (redondeado a 2 decimales)", _tri, 2)

    def _cif():
        from pentagono import cifras as CF
        e = CF.canonicas()["ej_cerrado"]
        return {e["ej"]: e["z2"]}
    leer("Pentágono · cifras canónicas", "pentagono/cifras.py · canonicas().ej_cerrado.z2 (/api/pentagono/cifras)", _cif)

    def _pres(p):
        return lambda: {2026: json.loads((RAIZ / p).read_text(encoding="utf-8"))["solvencia"]["ej26"]["z"]}
    leer("Plan de valor · presupuesto óptimo", "plan_valor/datos/presupuesto.json · solvencia.ej26.z", _pres("plan_valor/datos/presupuesto.json"), 6)
    leer("Plan de valor · cómo agregar valor", "plan_valor/datos/agregar_valor.json · solvencia.ej26.z", _pres("plan_valor/datos/agregar_valor.json"), 6)
    leer("Neurosimbólica · regla de solvencia", "pentagono/datos/neurosimbolica.json · oficiales.z_ej26",
         lambda: {2026: json.loads((RAIZ / "pentagono" / "datos" / "neurosimbolica.json").read_text(encoding="utf-8"))["oficiales"]["z_ej26"]}, 6)
    leer("Grafo de conocimiento · solvencia", "grafo_conocimiento/salidas/desab_solvencia.json · valores.z2 (recalculado por el grafo)",
         lambda: {2026: json.loads((RAIZ / "grafo_conocimiento" / "salidas" / "desab_solvencia.json").read_text(encoding="utf-8"))["valores"]["z2"]})
    return out


def control() -> dict:
    """Compara el Z″ de EJ24–EJ26 de cada salida contra el cálculo de esta fórmula. Pasa si la diferencia es 0 a la precisión publicada
    (sin redondeo: < 1e-6; redondeada a n decimales: el valor es el cálculo redondeado a n decimales)."""
    ref = {e: ejercicio(e)["z"] for e in EJ_CONTROL}
    filas, malas = [], []
    for nombre, origen, val, dec in _salidas():
        f = {"salida": nombre, "origen": origen, "decimales": dec, "valores": {}, "dif": {}}
        for e in EJ_CONTROL:
            if e not in val:
                continue
            v = val[e]
            r = round(ref[e], dec) if dec is not None else ref[e]
            d = abs(v - r)
            f["valores"][e] = v
            f["dif"][e] = d if d >= 1e-6 else 0.0
        f["sin_dato"] = [e for e in EJ_CONTROL if e not in val]
        f["ok"] = bool(f["valores"]) and all(x == 0.0 for x in f["dif"].values())
        if not f["ok"]:
            malas.append(nombre)
        filas.append(f)
    return {"version": VERSION, "fecha": FECHA, "etiqueta": ETIQUETA, "referencia": ref, "salidas": filas, "no_coinciden": malas,
            "ok": not malas, "dif_max": max((d for f in filas for d in f["dif"].values()), default=0.0)}


if __name__ == "__main__":
    t = time.time()
    for e in (2024, 2025, 2026):
        f = ejercicio(e)
        print(e, round(f["z"], 4), f["zona"], f["bre"], {k: round(f[k], 4) for k in ("x1", "x2", "x3", "x4")}, "EBIT", round(f["ebit"], 4))
    print(ETIQUETA, round(time.time() - t, 1), "s")
