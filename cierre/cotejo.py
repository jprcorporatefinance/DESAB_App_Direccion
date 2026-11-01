"""Cierre contable · cotejo con la contabilidad cerrada y el balance firmado.

Cada ejercicio se mide de cuatro formas:
  A · app        reexpresión propia RT 54, calculada de forma independiente desde los movimientos del ERP (sin ajustes)
  L · libros     la contabilidad del ERP con el ajuste por inflación que registró la empresa
  C · cerrada    libros + ajustes de cierre aprobados (los del contador: impuesto, exposición, valuación del inventario, aperturas)
  F · firmado    el balance presentado ante el Consejo Profesional (se carga una vez por ejercicio)

La diferencia C − A se compone línea por línea y se abre en medición (L − A: cómo registró la empresa la inflación contra la
reexpresión propia) y ajustes del contador (C − L). El resultado antes de impuestos casi no cambia: la reexpresión propia carga la
inflación en cada partida (ventas, costo, gastos) y la empresa la registra en bloque en resultados financieros (RECPAM). Son la
misma inflación en distinta línea: la diferencia de financieros compensa la suma de las demás.

proponer() arma, desde el balance firmado, los ajustes que faltan para que C = F: el impuesto, la reclasificación de clientes que
son proveedores y las reasignaciones entre líneas del estado de resultados. Quedan propuestos: los aprueba otra persona.
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib

import nucleo as N

from . import ajustes as AJ
from . import rubros as RB

AQUI = pathlib.Path(__file__).parent
SEMILLA = AQUI / "datos" / "balances_firmados.json"
ORIGEN = "balance firmado"
CLI, PROV, FISC = "Cuentas por cobrar a clientes en moneda", "Proveedores de bienes y servicios", "Deudas fiscales"
IG, RAI, RN = "Impuesto a las ganancias", "Resultado antes de impuestos", "Resultado del ejercicio"
RFT = "Resultados financieros y por tenencia (incluido el RECPAM)"
GRUPOS = [("Ventas, comisiones y otros resultados por ventas", ["Ventas netas de bienes y servicios", "Comisiones por operaciones de cuenta y orden",
                                                                 "Otros resultados por ventas de bienes y servicios"]),
          ("Costo de ventas", ["Costo de bienes vendidos y servicios prestados"]),
          ("Gastos por función", ["Gastos de comercialización", "Gastos de administración", "Gastos de logística"]),
          ("Participaciones", ["Resultado por participaciones en subsidiarias, asociadas y negocios conjuntos"]),
          ("Otros ingresos y egresos", ["Otros ingresos y egresos"]),
          ("RECPAM y resultados financieros", [RFT])]
# por qué se mueve cada línea entre los libros y el balance firmado (lo que informó DESAB y lo que muestra el cotejo)
POR_QUE = {"Costo de bienes vendidos y servicios prestados": "inventario final definido por la Dirección en cada cierre",
           "Resultado por participaciones en subsidiarias, asociadas y negocios conjuntos": "valuación de la UTE por el método de participación",
           "Gastos de comercialización": "apertura de gastos por función", "Gastos de administración": "apertura de gastos por función",
           "Gastos de logística": "apertura de gastos por función"}
# rubro del balance → nota de la diferencia que queda (hoja «Diferencias» del cotejo)
NOTA_RUBRO = {"Caja y bancos": "Caja y bancos", "Créditos impositivos": "Créditos impositivos / Deudas fiscales", FISC: "Créditos impositivos / Deudas fiscales",
              "Otras cuentas por cobrar en moneda": "Otras cuentas por cobrar", "Bienes de cambio": "Bienes de cambio",
              "Préstamos y otros pasivos financieros": "Préstamos y otros pasivos financieros", "Resultados no asignados": "Resultados no asignados (app)",
              CLI: "Cuentas por cobrar ↔ Proveedores (exposición)", PROV: "Cuentas por cobrar ↔ Proveedores (exposición)"}
TOL = 1.0          # pesos


# ------------------------------------------------------------------ balances firmados
def _con():
    c = N.sqlite("cierre")
    c.execute("CREATE TABLE IF NOT EXISTS firmados(ej INTEGER PRIMARY KEY, datos TEXT, fuente TEXT, cargado TEXT, cargado_por TEXT)")
    return c


def _semilla() -> dict:
    return json.load(open(SEMILLA, encoding="utf-8")) if SEMILLA.exists() else {"ejercicios": {}, "notas_diferencias": {}}


def firmado(ej: int) -> dict | None:
    with _con() as c:
        r = c.execute("SELECT datos, fuente, cargado, cargado_por FROM firmados WHERE ej=?", (ej,)).fetchone()
    if r:
        d = json.loads(r[0]); d.update(fuente=r[1], cargado=r[2], cargado_por=r[3])
        return d
    s = _semilla()["ejercicios"].get(str(ej))
    return dict(s, cargado=None, cargado_por="semilla") if s else None


def firmados() -> list[int]:
    with _con() as c:
        g = {r[0] for r in c.execute("SELECT ej FROM firmados")}
    return sorted(g | {int(e) for e in _semilla()["ejercicios"]})


def guardar_firmado(ej: int, datos: dict, fuente: str, quien: str) -> dict:
    er = {k: float(v) for k, v in (datos.get("er") or {}).items() if v not in (None, "")}
    esp = {k: float(v) for k, v in (datos.get("esp") or {}).items() if v not in (None, "")}
    if RAI not in er:
        raise ValueError("Falta el resultado antes de impuestos del balance firmado")
    validos = set(RB.ER) | {x[0] for x in RB.ESP}
    raros = [k for k in list(er) + list(esp) if k not in validos]
    if raros:
        raise ValueError("Líneas que no existen en el estado: " + ", ".join(raros[:5]))
    tot = {k: float(v) for k, v in (datos.get("tot") or {}).items() if v not in (None, "")}
    with _con() as c:
        c.execute("INSERT OR REPLACE INTO firmados VALUES(?,?,?,?,?)", (ej, json.dumps({"er": er, "esp": esp, "tot": tot}, ensure_ascii=False),
                                                                      fuente or "", dt.datetime.now().isoformat(timespec="seconds"), quien))
    N.historial(quien, "cierre", "balance firmado cargado", f"EJ{ej}: resultado antes de impuestos {er[RAI]:,.2f} · {fuente}")
    return {"ej": ej}


# ------------------------------------------------------------------ las cuatro mediciones
_cache: dict = {}


def mediciones(ej: int) -> dict:
    from . import motor as MO
    clave = (ej, MO.firma(), tuple((a["id"], a["estado"], a["importe"], a.get("base")) for a in AJ.listar(ej)))
    if clave not in _cache:
        _cache[clave] = _mediciones(ej)
    return _cache[clave]


def _mediciones(ej: int) -> dict:
    from . import motor as MO
    from . import rt54
    A = MO.reexpresado(ej)
    L = MO.contable(ej, False)
    Cesp, Cer, aplicados = rt54._con_ajustes(L, ej, "libros")
    return {"A": {"esp": A["esp"], "er": A["er"]["lineas"], "tot": A["tot"], "recpam": A.get("recpam")},
            "L": {"esp": L["esp"], "er": L["er"]["lineas"], "tot": L["tot"]},
            "C": {"esp": Cesp, "er": Cer, "tot": MO._totales(Cesp)}, "ajustes": aplicados, "cierre": L["cierre"]}


def _lineas_er() -> list[str]:
    return [l for l in RB.ER if l not in RB.SUBTOTALES]


def cotejo(ej: int) -> dict:
    M = mediciones(ej)
    A, L, C = M["A"], M["L"], M["C"]
    F = firmado(ej)
    notas = _semilla().get("notas_diferencias", {})
    g = lambda m, k: float(m.get(k) or 0.0)
    er = []
    for k in RB.ER:
        a, l, c = g(A["er"], k), g(L["er"], k), g(C["er"], k)
        f = F["er"].get(k) if F else None
        er.append({"linea": k, "subtotal": k in RB.SUBTOTALES, "app": a, "libros": l, "cerrada": c, "firmado": f,
                   "medicion": l - a, "ajustes": c - l, "dif": c - a, "vs_firmado": (c - f) if f is not None else None})
    # composición de C − A al resultado antes de impuestos
    comp = []
    for n, ls in GRUPOS:
        partes = [{"n": x, "v": g(C["er"], x) - g(A["er"], x), "medicion": g(L["er"], x) - g(A["er"], x), "ajustes": g(C["er"], x) - g(L["er"], x)} for x in ls]
        comp.append({"n": n, "v": sum(p["v"] for p in partes), "medicion": sum(p["medicion"] for p in partes),
                     "ajustes": sum(p["ajustes"] for p in partes), "partes": partes})
    otras = sum(x["v"] for x in comp if x["n"] != "RECPAM y resultados financieros")
    fin = next(x["v"] for x in comp if x["n"] == "RECPAM y resultados financieros")
    inv = _inventario(ej, A, C)
    esp = []
    for rub, sec, *_ in RB.ESP:
        a, l, c = g(A["esp"], rub), g(L["esp"], rub), g(C["esp"], rub)
        f = F["esp"].get(rub) if F else None
        if max(abs(a), abs(l), abs(c), abs(f or 0)) < TOL:
            continue
        d = (c - f) if f is not None else None
        nt = notas.get(NOTA_RUBRO.get(rub, ""), {}) if d is not None and abs(d) >= TOL else {}
        esp.append({"rubro": rub, "seccion": sec, "app": a, "libros": l, "cerrada": c, "firmado": f, "dif": c - a, "vs_firmado": d,
                    "nota": nt.get("que"), "hacer": nt.get("hacer")})
    tot = [{"rubro": k, "app": A["tot"].get(k), "libros": L["tot"].get(k), "cerrada": C["tot"].get(k),
            "firmado": (F.get("tot") or {}).get(k) if F else None} for k in ("Activo", "Pasivo", "Patrimonio neto")]
    for t in tot:
        t["vs_firmado"] = t["cerrada"] - t["firmado"] if t["firmado"] is not None and t["cerrada"] is not None else None
    er_cuadra = F is not None and all(x["vs_firmado"] is None or abs(x["vs_firmado"]) < TOL for x in er)
    pend = [a for a in AJ.listar(ej) if a["estado"] == "propuesto"]
    return N.limpio({
        "ej": ej, "cierre": M["cierre"], "firmado": {"fuente": F.get("fuente"), "cargado": F.get("cargado"), "cargado_por": F.get("cargado_por")} if F else None,
        "rai": {"app": g(A["er"], RAI), "libros": g(L["er"], RAI), "cerrada": g(C["er"], RAI), "firmado": F["er"].get(RAI) if F else None},
        "rn": {"app": g(A["er"], RN), "libros": g(L["er"], RN), "cerrada": g(C["er"], RN), "firmado": F["er"].get(RN) if F else None},
        "recpam_app": A.get("recpam"), "er": er, "composicion": comp,
        "compensacion": {"lineas_operativas": otras, "financieros": fin, "neto_rai": otras + fin}, "inventario": inv,
        "esp": esp, "tot": tot, "er_cuadra": er_cuadra, "ajustes": M["ajustes"], "pendientes": pend,
        "faltan": _faltantes(ej, C, F) if F else []})


def _inventario(ej: int, A: dict, C: dict) -> dict | None:
    """Explica la diferencia del resultado antes de impuestos (cerrada − app) por la valuación del stock.

    La app valúa el stock de cierre por antigüedad; la contabilidad, con el inventario que fija la Dirección. La diferencia de
    stock al cierre anterior (llevada a moneda de este cierre) entra como existencia inicial y vuelve a salir: es temporaria.
    efecto = (stock app − stock cerrada) al inicio − (stock app − stock cerrada) al cierre; el resto es la reexpresión de las
    demás partidas contra el RECPAM, que se compensa."""
    from . import motor as MO
    from . import rt54
    bc = "Bienes de cambio"
    ef = float(A["esp"].get(bc) or 0) - float(C["esp"].get(bc) or 0)
    ei = k = None
    if (ej - 1) in MO.base()["ejs"] and ej - 1 > MO.base()["primero"]:
        try:
            P = mediciones(ej - 1)
            k = rt54._k(ej - 1, ej)
            ei = (float(P["A"]["esp"].get(bc) or 0) - float(P["C"]["esp"].get(bc) or 0)) * k
        except Exception:
            ei = None
    dr = float(C["er"].get(RAI) or 0) - float(A["er"].get(RAI) or 0)
    efecto = (ei - ef) if ei is not None else None
    return {"stock_inicio": ei, "stock_cierre": ef, "coef": k, "efecto_rai": efecto, "dif_rai": dr,
            "resto": dr - efecto if efecto is not None else None,
            "pn_app": A["tot"].get("Patrimonio neto"), "pn_cerrada": C["tot"].get("Patrimonio neto")}


# ------------------------------------------------------------------ propuesta de ajustes desde el balance firmado
def _faltantes(ej: int, C: dict, F: dict) -> list[dict]:
    """Ajustes que faltan para que la contabilidad cerrada sea igual al balance firmado."""
    g = lambda m, k: float(m.get(k) or 0.0)
    nota = f"Cotejo con el balance firmado del EJ{str(ej)[2:]} ({F.get('fuente') or 'sin fuente'})."
    out = []
    if IG in F["er"]:
        d = round(F["er"][IG] - g(C["er"], IG), 2)            # + : el firmado tiene menos impuesto
        if abs(d) >= TOL:
            out.append(dict(concepto=f"Impuesto a las ganancias del ejercicio según el balance firmado ({'menor' if d > 0 else 'mayor'} que el registrado en el ERP)",
                            debe=FISC if d > 0 else IG, haber=IG if d > 0 else FISC, importe=abs(d), base="todas", nota=nota))
    if CLI in F["esp"] and PROV in F["esp"]:
        dc, dp = F["esp"][CLI] - g(C["esp"], CLI), F["esp"][PROV] - g(C["esp"], PROV)
        if abs(dc) >= 1e6 and abs(dp) >= 1e6 and (dc > 0) == (dp > 0):
            m = round(min(abs(dc), abs(dp)), 2)
            out.append(dict(concepto="Reclasificación de exposición: saldos de clientes que son proveedores (el balance agranda ambos rubros)" if dc > 0
                            else "Reclasificación de exposición: el balance achica clientes y proveedores en el mismo importe",
                            debe=CLI if dc > 0 else PROV, haber=PROV if dc > 0 else CLI, importe=m, base="todas", nota=nota))
    for ln in _lineas_er():
        if ln in (RFT, IG) or ln not in F["er"]:
            continue
        d = round(F["er"][ln] - g(C["er"], ln), 2)             # + : más ganancia en la línea
        if abs(d) < TOL:
            continue
        out.append(dict(concepto=f"Reasignación del balance firmado: {ln} contra resultados financieros y RECPAM ({POR_QUE.get(ln, 'exposición del contador')})",
                        debe=RFT if d > 0 else ln, haber=ln if d > 0 else RFT, importe=abs(d), base="libros", nota=nota))
    return out


def proponer(ej: int, quien: str) -> dict:
    """Reemplaza las propuestas pendientes que salieron del balance firmado por las que faltan hoy."""
    F = firmado(ej)
    if not F:
        raise ValueError(f"No hay balance firmado cargado para el EJ{str(ej)[2:]}")
    for a in AJ.listar(ej):
        if a["estado"] == "propuesto" and a.get("origen") == ORIGEN:
            AJ.resolver(a["id"], "rechazado", quien, "reemplazado por una propuesta nueva del cotejo")
    M = mediciones(ej)
    ids = [AJ.proponer(ej, x["concepto"], x["debe"], x["haber"], x["importe"], x["nota"], quien, base=x["base"], origen=ORIGEN)["id"]
           for x in _faltantes(ej, M["C"], F)]
    return {"ej": ej, "propuestos": ids}


def aprobar_propuestos(ej: int, quien: str) -> dict:
    ok = []
    for a in AJ.listar(ej):
        if a["estado"] == "propuesto" and a.get("origen") == ORIGEN:
            AJ.resolver(a["id"], "aprobado", quien, "aprobado desde el cotejo con el balance firmado")
            ok.append(a["id"])
    return {"ej": ej, "aprobados": ok}


def resumen(ejercicios: list[int]) -> list[dict]:
    """Por ejercicio con balance firmado: resultado antes de impuestos en las cuatro mediciones y si la contabilidad cerrada cuadra."""
    out = []
    for e in ejercicios:
        try:
            k = cotejo(e)
        except Exception as ex:
            out.append({"ej": e, "error": str(ex)})
            continue
        out.append({"ej": e, "rai": k["rai"], "rn": k["rn"], "er_cuadra": k["er_cuadra"], "ajustes": len(k["ajustes"]),
                    "pendientes": len(k["pendientes"]), "faltan": len(k["faltan"]),
                    "pn": next(t for t in k["tot"] if t["rubro"] == "Patrimonio neto")})
    return N.limpio(out)
