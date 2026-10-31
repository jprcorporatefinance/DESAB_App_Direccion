"""Cierre contable · papeles de trabajo del contador: mapeo de cuentas, notas, partes relacionadas e impuesto diferido.

- Mapeo: cada cuenta con importe en el ejercicio, el rubro o la línea donde cae y si la asignó una persona o la regla.
- Notas: las que salen de los datos (bases de presentación, criterios, capital, resultados financieros, reserva legal) y las
  que escribe la Dirección o el contador (partes relacionadas, hechos posteriores, contingencias…), guardadas con quién y cuándo.
- Partes relacionadas: saldos y operaciones del ejercicio con directores y accionistas, leídos de las cuentas que los nombran.
- Impuesto diferido (método del pasivo, RT 54): diferencias temporarias entre el valor contable de cada rubro y su base
  fiscal, más los quebrantos, a la tasa que se espera al revertirse. Contra lo que ya está registrado, propone el ajuste.
"""
from __future__ import annotations

import datetime as dt
import json
import re

import nucleo as N
from . import ajustes as AJ
from . import indices as I
from . import motor as MO
from . import rubros as RB

NOTAS_EDITABLES = [
    ("partes", "Partes relacionadas", "Saldos al cierre y operaciones del ejercicio con directores, accionistas y sociedades vinculadas "
     "(ver el detalle que sale de las cuentas). Completar condiciones: plazos, intereses y garantías."),
    ("posteriores", "Hechos posteriores al cierre", "[Confirmar] Entre la fecha de cierre y la de emisión de estos estados no se produjeron "
     "hechos que modifiquen significativamente la situación patrimonial ni los resultados del ejercicio."),
    ("contingencias", "Contingencias", "[Completar] Juicios, reclamos fiscales o laborales en curso y su estimación. Las contingencias probables "
     "y cuantificables se registran como previsión (ajuste de cierre); las posibles sólo se informan en esta nota."),
    ("restringidos", "Bienes de disponibilidad restringida y gravámenes", "[Completar] Prendas, hipotecas, cesiones de créditos en garantía "
     "(por ejemplo, de préstamos bancarios o de proveedores) y depósitos embargados."),
    ("otras", "Otras notas", ""),
]
_KW_PARTES = re.compile(r"DIRECTOR|ACCIONISTA|SOCIO|APORTE|DIVIDENDO|VINCULAD|RELACIONAD", re.I)
_KW_DIFERIDO = re.compile(r"IMPUESTO\s+DIFERIDO", re.I)
TASA_DEFECTO = 0.35
FILAS_ID = [("Bienes de cambio", "activo"), ("Bienes de uso", "activo"), ("Activos intangibles", "activo"),
            ("Cuentas por cobrar a clientes en moneda", "activo"), ("Otras deudas", "pasivo"), ("Quebrantos impositivos acumulados", "quebranto")]


def _con():
    c = N.sqlite("cierre")
    c.executescript("""CREATE TABLE IF NOT EXISTS papeles(ej INTEGER, clave TEXT, valor TEXT, quien TEXT, cuando TEXT,
                       PRIMARY KEY(ej, clave));""")
    return c


def leer(ej: int, clave: str):
    with _con() as c:
        r = c.execute("SELECT valor, quien, cuando FROM papeles WHERE ej=? AND clave=?", (ej, clave)).fetchone()
    return (json.loads(r[0]), r[1], r[2]) if r else (None, None, None)


def guardar(ej: int, clave: str, valor, quien: str) -> dict:
    validas = {k for k, _, _ in NOTAS_EDITABLES} | {"impuesto_diferido"}
    if clave.removeprefix("nota:") not in validas:
        raise ValueError("Papel de trabajo desconocido")
    ahora = dt.datetime.now().isoformat(timespec="seconds")
    with _con() as c:
        c.execute("INSERT OR REPLACE INTO papeles(ej, clave, valor, quien, cuando) VALUES(?,?,?,?,?)",
                  (ej, clave, json.dumps(valor, ensure_ascii=False), quien, ahora))
    N.historial(quien, "cierre", "papel de trabajo", f"EJ{ej} · {clave}")
    return {"ej": ej, "clave": clave, "quien": quien, "cuando": ahora}


# ------------------------------------------------------------------ mapeo de cuentas
def mapeo(ej: int) -> dict:
    """Cuentas con importe en el ejercicio (saldo al cierre o resultado del ejercicio, en pesos de libros) y su destino."""
    B = MO.base()
    M, cu = B["M"], B["cuentas"].set_index("cta")
    d, h = MO.meses_ej(ej)
    sal = M[(M.ym <= h) & M.cl.isin(["1", "2", "3"])].groupby("cta").ars.sum()
    res = M[(M.ym >= d) & (M.ym <= h) & M.cl.isin(["4", "5"])].groupby("cta").ars.sum()
    filas = []
    for cta, v in list(sal.items()) + list(res.items()):
        if abs(v) < 1 or cta not in cu.index:
            continue
        x = cu.loc[cta]
        pat = cta[0] in "123"
        filas.append({"cta": cta, "nombre": x.nombre, "tipo": "patrimonial" if pat else "resultado", "importe": float(v if cta[0] in "15" else -v),
                      "destino": x.rubro if pat else x.linea, "sub": None if pat else x.sub, "manual": RB.manual(cta) is not None})
    filas.sort(key=lambda r: (r["tipo"], r["destino"] or "", -abs(r["importe"])))
    return {"filas": filas, "rubros": [x[0] for x in RB.ESP], "lineas": [l for l in RB.ER if l not in RB.SUBTOTALES],
            "subrubros": RB.SUB_FIN, "manuales": sum(r["manual"] for r in filas)}


# ------------------------------------------------------------------ partes relacionadas
def partes_relacionadas(ej: int, base: str) -> list[dict]:
    B = MO.base()
    M, cu = B["M"], B["cuentas"].set_index("cta")
    d, h = MO.meses_ej(ej)
    ctas = [c for c in cu.index if _KW_PARTES.search(str(cu.at[c, "nombre"] or "")) and c[0] in "1245"]
    x = M[M.cta.isin(ctas)]
    out = []
    for cta, v in x[(x.ym <= h) & x.cl.isin(["1", "2"])].groupby("cta").ars.sum().items():
        if abs(v) >= 1:
            out.append({"cuenta": cta, "nombre": cu.at[cta, "nombre"], "concepto": "Saldo al cierre",
                        "importe": float(v if cta[0] == "1" else -v), "rubro": cu.at[cta, "rubro"]})
    r = x[(x.ym >= d) & (x.ym <= h) & x.cl.isin(["4", "5"])]
    if base != "libros":
        r = r[~r.axi].assign(ars=lambda y: y.ars * y.ym.map(I.coef(sorted(y.ym.unique()), h)))
    for cta, v in r.groupby("cta").ars.sum().items():
        if abs(v) >= 1:
            out.append({"cuenta": cta, "nombre": cu.at[cta, "nombre"], "concepto": "Operaciones del ejercicio",
                        "importe": float(-v), "rubro": cu.at[cta, "linea"]})
    return out


# ------------------------------------------------------------------ impuesto diferido
def impuesto_diferido(ej: int, E: dict) -> dict:
    """Método del pasivo. Valor contable: el de los estados (con los ajustes aprobados). Base fiscal: la que carga el contador
    (vacía = igual al contable, sin diferencia). Lo registrado: las cuentas de impuesto diferido + los ajustes aprobados."""
    guard, quien, cuando = leer(ej, "impuesto_diferido")
    guard = guard or {}
    t = float(guard.get("tasa") or TASA_DEFECTO)
    B = MO.base()
    M, cu = B["M"], B["cuentas"].set_index("cta")
    _, h = MO.meses_ej(ej)
    nom = MO.contable(ej, True)["esp"]           # referencia: el valor nominal (pesos históricos) de cada rubro
    filas, neto = [], 0.0
    for rub, tipo in FILAS_ID:
        fiscal = (guard.get("fiscal") or {}).get(rub)
        if tipo == "quebranto":
            q = float(fiscal or 0.0)
            imp = -q * t
            filas.append({"rubro": rub, "tipo": tipo, "contable": None, "nominal": None, "fiscal": fiscal, "diferencia": q, "impuesto": imp})
        else:
            cont = float(E["esp"].get(rub, 0.0))
            f_ = cont if fiscal is None or fiscal == "" else float(fiscal)
            dif = cont - f_
            imp = dif * t if tipo == "activo" else -dif * t
            filas.append({"rubro": rub, "tipo": tipo, "contable": cont, "nominal": nom.get(rub), "fiscal": fiscal, "diferencia": dif, "impuesto": imp})
        neto += imp
    ctas = [c for c in cu.index if _KW_DIFERIDO.search(str(cu.at[c, "nombre"] or "")) and c[0] in "12"]
    reg_libros = -float(M[(M.ym <= h) & M.cta.isin(ctas)].ars.sum())
    reg_aj = 0.0
    for a in AJ.aprobados(ej):
        if a["concepto"].lower().startswith("impuesto diferido"):
            s = 1 if RB.actual(a["haber"]) in ("Deudas fiscales", "Deudas fiscales no corrientes", "Otras deudas no corrientes") else -1
            reg_aj += s * a["importe"]
    registrado = reg_libros + reg_aj
    ajuste = neto - registrado
    prop = None
    cargado = bool(guard.get("fiscal"))
    if cargado and abs(ajuste) >= 1:          # sin bases fiscales cargadas no se propone nada (se revertiría lo registrado)
        prop = ({"debe": "Impuesto a las ganancias", "haber": "Deudas fiscales no corrientes"} if ajuste > 0
                else {"debe": "Deudas fiscales no corrientes", "haber": "Impuesto a las ganancias"})
        prop.update(importe=abs(ajuste), concepto=f"Impuesto diferido: {'mayor pasivo' if ajuste > 0 else 'menor pasivo'} al cierre")
    return {"tasa": t, "filas": filas, "pasivo_neto_requerido": neto, "registrado_libros": reg_libros, "registrado_ajustes": reg_aj,
            "registrado": registrado, "ajuste": ajuste if cargado else None, "propuesta": prop, "cargado": cargado, "cuentas_libros": [{"cuenta": c, "nombre": cu.at[c, "nombre"]} for c in ctas],
            "guardado_por": quien, "guardado": cuando}


# ------------------------------------------------------------------ notas
def notas(ej: int, base: str, E: dict) -> dict:
    c = E.get("contexto") or {}
    A = E["anexos"]
    ar = lambda x, d=0: f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    pc = lambda x: "–" if x is None else ar(x * 100, 1) + " %"
    ps = lambda x: "–" if x is None else "$ " + ar(x)
    B = MO.base()
    AP = B["AP"]
    cap = -float(AP[(AP.ej == ej) & AP.cta.str.startswith("3.1.01")].ars.sum())
    fin = E.get("financieros") or {}
    rl = E["er"]["Resultado del ejercicio"] * 0.05
    auto = [
        ("Bases de presentación", f"Los estados contables se prepararon según las normas contables profesionales argentinas (RT 54 de la FACPCE). "
         f"Están expresados en moneda homogénea del cierre: la inflación acumulada de los tres años anteriores fue {pc(c.get('inflacion_3_anios'))}, "
         f"por encima del 100 %, por lo que corresponde la reexpresión. Índice usado: {c.get('fuente', '')}. Las cifras del ejercicio anterior se "
         f"reexpresaron a la moneda de este cierre (coeficiente {ar((E.get('anterior') or {}).get('coef') or 0, 4)})."),
        ("Criterios de medición", f"Caja, créditos y deudas en pesos: valor nominal. Activos y pasivos en moneda extranjera: al tipo de cambio de "
         f"cierre ({ar(A.get('tc_cierre') or 0, 2)}). Bienes de cambio: costo reexpresado según su antigüedad promedio, sin superar su valor "
         "recuperable. Bienes de uso e intangibles: costo de origen reexpresado menos amortizaciones acumuladas por el método de la línea recta. "
         "Patrimonio neto: reexpresado desde las fechas de aporte o de origen. Impuesto a las ganancias: método del impuesto diferido."),
        ("Capital social", f"El capital suscripto e integrado es de {ps(cap)} (valor nominal); su reexpresión se expone en «Ajuste de capital» "
         f"({ps(E['esp'].get('Ajuste de capital'))})."),
        ("Resultados financieros y por tenencia (incluido el RECPAM)", "Incluyen las diferencias de cambio, los intereses, el resultado por tenencia de los bienes "
         f"de cambio y el resultado por exposición al cambio en el poder adquisitivo de la moneda (RECPAM) de {ps(fin.get('RECPAM determinado'))}."),
        ("Restricciones a la distribución de utilidades", "El 5 % del resultado del ejercicio debe destinarse a la reserva legal hasta "
         f"alcanzar el 20 % del capital ajustado (Ley 19.550, art. 70): {ps(max(rl, 0.0))} sobre el resultado de este ejercicio."),
    ]
    edit = []
    for k, titulo, defecto in NOTAS_EDITABLES:
        v, quien, cuando = leer(ej, "nota:" + k)
        edit.append({"clave": k, "titulo": titulo, "texto": v if v is not None else defecto, "propia": v is not None, "quien": quien, "cuando": cuando})
    return {"automaticas": [{"titulo": t, "texto": x} for t, x in auto], "editables": edit, "partes_relacionadas": partes_relacionadas(ej, base)}
