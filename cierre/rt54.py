"""Cierre contable · estados contables del ejercicio según la RT 54 (FACPCE), en moneda de cierre, con comparativo.

Base: los libros (contabilidad registrada, con el ajuste por inflación que asentó la empresa) o la reexpresión propia de la
plataforma, a elección; más los ajustes de cierre aprobados (ajustes.py). El comparativo es el ejercicio anterior reexpresado a
la moneda del cierre actual.

Arma: estado de situación patrimonial, estado de resultados (por función, con el RECPAM dentro de los resultados financieros
y por tenencia), estado de evolución del patrimonio neto, estado de flujo de efectivo (método indirecto, con el resultado
financiero generado por el efectivo), anexos (bienes de uso, costo de ventas, moneda extranjera, gastos por naturaleza y
función) y el borrador de las notas. Es un borrador para el contador público que firma: no reemplaza su revisión.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from . import ajustes as AJ
from . import indices as I
from . import motor as MO
from . import rubros as RB

ORDEN_ESP = [x[0] for x in RB.ESP]
PN_COLS = ["Capital suscripto", "Ajuste de capital", "Reserva legal", "Reserva voluntaria", "Resultados no asignados"]

NATURALEZA = [  # anexo de gastos (Ley 19.550, art. 64, inc. b) con los conceptos del anexo de DESAB: naturaleza por el nombre
    ("Cargas sociales", r"CONTRIB|CARGAS SOC|APORTE|\bART\b|F\.?931|OBRA SOCIAL"),
    ("Sueldos y jornales", r"SUELDO|JORNAL|INDEMNI|VACACION|AGUINALDO|\bSAC\b|REMUNER|PERSONAL"),
    ("Honorarios profesionales", r"HONORAR|ASESORAM|DIRECCION COMERCIAL|DIRECCION ADMINISTRATIVA|GERENCIA GENERAL"),
    ("Depreciaciones y amortizaciones", r"AMORTIZ|DEPRECIA"),
    ("Fletes y manipuleos", r"FLETE|MANIPULEO|ACARREO|TRANSPORTE|LOG\. ABASTECIMIENTO|GESTION LOG"),
    ("Impuestos y tasas", r"IMPUEST|IIBB|INGRESOS BRUTOS|TASA|ITC|IDC|LEY 25413|DEBITOS Y CREDITOS|MUNICIP|PATENTE|BS PERSONALES|INSPECC"),
    ("Sellados", r"SELLO|SELLAD"),
    ("Alquileres", r"ALQUIL|ARRENDAM"),
    ("Combustibles y lubricantes", r"COMBUSTIBLE|LUBRICANTE"),
    ("Viáticos y movilidad", r"MOVILID|VIATIC|PEAJE|TRASLADO"),
    ("Alojamiento y comida", r"ALOJAM|COMIDA|COMESTIBLE"),
    ("Conservación y mantenimiento", r"MANTEN|REPARAC|REPUEST|CONSERVAC"),
    ("Seguros", r"SEGURO"),
    ("Seguridad y EPP", r"SEGURIDAD|EPP|INDUMENTARIA|HIGIENE"),
    ("Promoción y publicidad", r"PUBLICID|MARKETING|PROPAGANDA|MKT|EVENTO|PROMOCION"),
    ("Tecnología inf. y comunicación", r"T\.?I\.?C\b|TECNOLOG|SISTEMA|SOFTWARE|CONECTIV"),
    ("Telefonía y comunicación", r"TELEF|INTERNET|COMUNICAC"),
    ("Servicios públicos", r"LUZ|ENERG|\bGAS\b|AGUA|SERVICIOS BASICOS|ELECT"),
    ("Pap., útiles y correspondencia", r"PAPEL|UTILES|CORRESPOND|LIBRERIA|MATERIALES E INSUMOS PARA OFICINA"),
    ("Donaciones y colaboraciones", r"DONACI|COLABORAC"),
    ("Comisiones", r"COMISION"),
    ("Deudores incobrables", r"INCOBR"),
]


def _k(ej_prev: int, ej: int) -> float:
    """Coeficiente para llevar el cierre del ejercicio anterior a la moneda del cierre actual."""
    return float(I.coef([MO.meses_ej(ej_prev)[1]], MO.meses_ej(ej)[1]).iloc[0])


def _medicion(ej: int, base: str) -> dict:
    return MO.contable(ej, False) if base == "libros" else MO.reexpresado(ej)


def _con_ajustes(m: dict, ej: int, base: str) -> tuple[dict, dict, list]:
    """Aplica los ajustes de cierre aprobados del ejercicio que corresponden a la medición (base) sobre rubros y líneas."""
    esp, er = dict(m["esp"]), dict(m["er"]["lineas"])
    aplicados = AJ.aprobados(ej, base)
    for a in aplicados:
        for lado, signo in (("debe", 1), ("haber", -1)):
            dest = RB.actual(a[lado])
            v = a["importe"] * signo
            if dest in ORDEN_ESP:
                sec = next(x[1] for x in RB.ESP if x[0] == dest)
                esp[dest] = esp.get(dest, 0.0) + (v if sec in ("AC", "ANC") else -v)
            elif dest in RB.ER:
                er[dest] = er.get(dest, 0.0) - v           # en resultados el debe es pérdida
                esp["Resultado del ejercicio"] = esp.get("Resultado del ejercicio", 0.0) - v
    RB.totalizar(er)
    return esp, er, aplicados


def estados(ej: int, base: str = "reexpresado") -> dict:
    act = _medicion(ej, base)
    esp, er, aplicados = _con_ajustes(act, ej, base)
    prev = None
    if (ej - 1) in MO.base()["ejs"] and ej - 1 > MO.base()["primero"]:
        p = _medicion(ej - 1, base)
        pe, pr, _ = _con_ajustes(p, ej - 1, base)
        k = _k(ej - 1, ej)
        prev = {"esp": {a: v * k for a, v in pe.items()}, "er": {a: v * k for a, v in pr.items()}, "coef": k,
                "financieros": {a: v * k for a, v in p["er"]["financieros"].items() if v is not None}}
    fin = dict(act["er"]["financieros"])
    out = {"ej": ej, "base": base, "cierre": act["cierre"], "contexto": I.contexto(act["cierre"]),
           "esp": esp, "tot": MO._totales(esp), "er": er, "financieros": fin, "ajustes": aplicados,
           "anterior": prev, "tot_anterior": MO._totales(prev["esp"]) if prev else None}
    out["eepn"] = eepn(ej, esp, prev)
    out["efe"] = efe(ej, esp, er, prev, base)
    out["anexos"] = anexos(ej, base, esp, er, prev)
    out["indicadores"] = indicadores(esp, er, out["tot"])
    out["control"] = control(ej, act, base)
    return out


# ------------------------------------------------------------------ estado de evolución del patrimonio neto
def eepn(ej: int, esp: dict, prev: dict | None) -> dict:
    B = MO.base()
    M, cu = B["M"], B["cuentas"].set_index("cta")
    d, h = MO.meses_ej(ej)
    cierre = {c: esp.get(c, 0.0) for c in PN_COLS[:-1]}
    cierre["Resultados no asignados"] = esp.get("Resultados no asignados", 0.0) + esp.get("Resultado del ejercicio", 0.0)
    inicio = {c: 0.0 for c in PN_COLS}
    if prev:
        for c in PN_COLS[:-1]:
            inicio[c] = prev["esp"].get(c, 0.0)
        inicio["Resultados no asignados"] = prev["esp"].get("Resultados no asignados", 0.0) + prev["esp"].get("Resultado del ejercicio", 0.0)
    # movimientos con los dueños y entre cuentas del patrimonio (dividendos, reservas), en moneda de cierre
    x = M[(M.ym >= d) & (M.ym <= h) & M.cta.str.startswith("3") & ~M.axi]
    c = I.coef(sorted(x.ym.unique()) or [h], h)
    mov = {k: 0.0 for k in PN_COLS}
    for r in x.itertuples():
        rub = cu.at[r.cta, "rubro"] if r.cta in cu.index else "Resultados no asignados"
        mov[rub if rub in mov else "Resultados no asignados"] += -r.ars * float(c.get(r.ym, 1.0))
    res = esp.get("Resultado del ejercicio", 0.0)
    # lo que no explican los movimientos y el resultado (reexpresión del capital, diferencias de medición) queda visible
    otros = {k: cierre[k] - inicio[k] - mov[k] - (res if k == "Resultados no asignados" else 0.0) for k in PN_COLS}
    filas = [("Saldos al inicio (en moneda de cierre)", inicio), ("Distribuciones, reservas y otros movimientos de los dueños", mov),
             ("Resultado del ejercicio", {k: (res if k == "Resultados no asignados" else 0.0) for k in PN_COLS}),
             ("Reexpresión y diferencias de medición", otros), ("Saldos al cierre", cierre)]
    return {"columnas": PN_COLS, "filas": [{"concepto": n, **{k: v.get(k, 0.0) for k in PN_COLS}, "Total": sum(v.get(k, 0.0) for k in PN_COLS)} for n, v in filas]}


# ------------------------------------------------------------------ estado de flujo de efectivo (método indirecto)
def efe(ej: int, esp: dict, er: dict, prev: dict | None, base: str) -> dict | None:
    if not prev:
        return None
    pe = prev["esp"]
    d = lambda k: esp.get(k, 0.0) - pe.get(k, 0.0)
    B = MO.base()
    M, cu = B["M"], B["cuentas"].set_index("cta")
    dd, h = MO.meses_ej(ej)
    am = M[(M.ym >= dd) & (M.ym <= h) & M.cl.eq("5") & ~M.axi & M.cta.map(lambda c: bool(re.search("AMORTIZ", str(cu.at[c, "nombre"]) if c in cu.index else "")))]
    c = I.coef(sorted(am.ym.unique()) or [h], h)
    amort = float((am.ars * am.ym.map(c)).sum())
    efectivo = lambda e: e.get("Caja y bancos", 0.0) + e.get("Inversiones financieras", 0.0)
    oper = {"Resultado del ejercicio": er["Resultado del ejercicio"], "Amortizaciones": amort,
            "Cuentas por cobrar a clientes": -d("Cuentas por cobrar a clientes en moneda"),
            "Créditos impositivos": -d("Créditos impositivos"),
            "Otras cuentas por cobrar": -(d("Otras cuentas por cobrar en moneda") + d("Otras cuentas por cobrar no corrientes")),
            "Bienes de cambio": -d("Bienes de cambio"), "Proveedores de bienes y servicios": d("Proveedores de bienes y servicios"),
            "Deudas laborales y previsionales": d("Deudas laborales y previsionales"),
            "Deudas fiscales": d("Deudas fiscales") + d("Deudas fiscales no corrientes"),
            "Otras deudas": d("Otras deudas") + d("Otras deudas no corrientes")}
    inv = {"Bienes de uso e intangibles (neto de amortizaciones)": -(d("Bienes de uso") + d("Activos intangibles") + amort),
           "Participaciones en subsidiarias, asociadas y negocios conjuntos": -d("Participaciones en subsidiarias, asociadas y negocios conjuntos")}
    ee = eepn(ej, esp, prev)
    divid = next(f for f in ee["filas"] if f["concepto"].startswith("Distribuciones"))["Total"]
    fin = {"Préstamos y otros pasivos financieros": d("Préstamos y otros pasivos financieros") + d("Préstamos y otros pasivos financieros no corrientes"),
           "Dividendos y movimientos con los dueños": divid}
    var = efectivo(esp) - efectivo(pe)
    to, ti, tf = sum(oper.values()), sum(inv.values()), sum(fin.values())
    resid = var - to - ti - tf
    return {"efectivo_inicio": efectivo(pe), "efectivo_cierre": efectivo(esp), "variacion": var,
            "operativas": oper, "total_operativas": to, "inversion": inv, "total_inversion": ti, "financiacion": fin, "total_financiacion": tf,
            "resultados_del_efectivo": resid,
            "nota": "Resultados financieros y por tenencia generados por el efectivo (incluido su RECPAM) y diferencias de medición: "
                    "la diferencia entre la variación del efectivo en moneda homogénea y los flujos de las actividades."}


# ------------------------------------------------------------------ anexos
def anexos(ej: int, base: str, esp: dict, er: dict, prev: dict | None) -> dict:
    B = MO.base()
    M, cu = B["M"], B["cuentas"].set_index("cta")
    d, h = MO.meses_ej(ej)
    if base == "libros":                  # los libros ya están en moneda de cierre con el ajuste que registró la empresa
        N_ = M.assign(r=M.ars)
    else:
        c_all = I.coef(sorted(M.ym.unique()), h)
        N_ = M[~M.axi].assign(r=lambda x: x.ars * x.ym.map(c_all))
    # bienes de uso: valor de origen (1.2.01) y amortizaciones acumuladas (1.2.02) por clase, reexpresados desde el origen
    if MO.BU_DE_LIBROS and base != "libros":   # los estados toman bienes de uso de los libros: el anexo también
        N_ = pd.concat([N_[~N_.cta.str.startswith(("1.2.01.", "1.2.02."))],
                        M[M.cta.str.startswith(("1.2.01.", "1.2.02."))].assign(r=lambda x: x.ars)])
    plan = MO.X.plan()
    plan["CodCuenta"] = plan.CodCuenta.str.strip()
    nom4 = {r.CodCuenta[:10]: str(r.Descripcion).strip() for r in plan.itertuples() if len(r.CodCuenta) >= 10 and r.CodCuenta.endswith(".000.000")}
    bu = []
    for clase in sorted({c[:10] for c in N_.cta.unique() if c.startswith("1.2.01.")}):
        amc = "1.2.02." + clase[7:10]
        vo = N_[N_.cta.str.startswith(clase)]
        am = N_[N_.cta.str.startswith(amc)]
        ini_vo = float(vo[vo.ym < d].r.sum()); ini_am = float(am[am.ym < d].r.sum())
        e = vo[(vo.ym >= d) & (vo.ym <= h)].groupby("ym").r.sum()
        a = am[(am.ym >= d) & (am.ym <= h)].groupby("ym").r.sum()
        fila = {"clase": nom4.get(clase, clase), "origen_inicio": ini_vo, "altas": float(e[e > 0].sum()), "bajas": float(e[e < 0].sum()),
                "origen_cierre": ini_vo + float(e.sum()), "amort_inicio": -ini_am, "amort_ejercicio": -float(a[a < 0].sum()),
                "amort_bajas": -float(a[a > 0].sum()), "amort_cierre": -(ini_am + float(a.sum()))}
        fila["neto_cierre"] = fila["origen_cierre"] - fila["amort_cierre"]
        if abs(fila["origen_cierre"]) > 1 or abs(fila["neto_cierre"]) > 1:
            bu.append(fila)
    # costo de ventas: existencia inicial + compras y producción (por diferencia) − existencia final
    ei = prev["esp"].get("Bienes de cambio", 0.0) if prev else None
    ef = esp.get("Bienes de cambio", 0.0)
    cmv = -er[RB.CV]
    costo = {"existencia_inicial": ei, "compras_y_produccion": (cmv + ef - ei) if ei is not None else None, "existencia_final": ef, "costo_de_ventas": cmv}
    # moneda extranjera: cuentas en dólares al cierre (saldo contable en pesos ÷ cambio de cierre)
    tc = B["tc"].get(h)
    sal = M[(M.ym <= h) & M.cl.isin(["1", "2"])].groupby("cta").ars.sum()
    me = []
    if tc:
        for rub in ORDEN_ESP:
            ctas = [x for x in sal.index if x in cu.index and cu.at[x, "me"] and cu.at[x, "rubro"] == rub]
            if not ctas:
                continue
            v = float(sal[ctas].sum())
            sec = next(x[1] for x in RB.ESP if x[0] == rub)
            v = v if sec in ("AC", "ANC") else -v
            if abs(v) > 1:
                me.append({"rubro": rub, "seccion": RB.SECCIONES[sec], "usd": v / tc, "cambio": tc, "pesos": v})
    # gastos por naturaleza y función (moneda de cierre), con los recuperos de la sección 4.1.05 netos dentro de su gasto
    res = N_[(N_.ym >= d) & (N_.ym <= h) & N_.cl.isin(["4", "5"])]
    gastos = {}
    for cta, v in res.groupby("cta").r.sum().items():
        if cta not in cu.index:
            continue
        lin = cu.at[cta, "linea"]
        if lin not in RB.GASTOS:
            continue
        nom = str(cu.at[cta, "nombre"]).upper()
        nat = next((n for n, p in NATURALEZA if re.search(p, nom)), "Recuperos y servicios facturados" if cta[0] == "4" else "Gastos varios")
        g = gastos.setdefault(nat, {k: 0.0 for k in RB.GASTOS})
        g[lin] += float(v)
    gastos_f = [{"naturaleza": n, **v, "total": sum(v.values())} for n, v in sorted(gastos.items(), key=lambda kv: -abs(sum(kv[1].values())))]
    return {"bienes_de_uso": bu, "costo_de_ventas": costo, "moneda_extranjera": me, "gastos": gastos_f, "tc_cierre": tc,
            "composicion": composicion(ej, base)}


def composicion(ej: int, base: str, n: int = 6) -> dict:
    """Las cuentas que más pesan en cada rubro patrimonial (para las notas de composición)."""
    B = MO.base()
    M, cu = B["M"], B["cuentas"].set_index("cta")
    _, h = MO.meses_ej(ej)
    sal = M[(M.ym <= h) & M.cl.isin(["1", "2"]) & (~M.axi if base != "libros" else True)].groupby("cta").ars.sum()
    out = {}
    for cta, v in sal.items():
        if cta not in cu.index or abs(v) < 1:
            continue
        rub, sec = cu.at[cta, "rubro"], cu.at[cta, "seccion"]
        out.setdefault(rub, []).append({"cuenta": cta, "nombre": cu.at[cta, "nombre"], "saldo": float(v if sec in ("AC", "ANC") else -v)})
    return {k: sorted(v, key=lambda x: -abs(x["saldo"]))[:n] for k, v in out.items()}


# ------------------------------------------------------------------ indicadores que piden las notas y el análisis
def indicadores(esp: dict, er: dict, tot: dict) -> dict:
    s = lambda a, b: a / b if b else None
    return {"liquidez_corriente": s(tot["Activo corriente"], tot["Pasivo corriente"]),
            "prueba_acida": s(tot["Activo corriente"] - esp.get("Bienes de cambio", 0.0), tot["Pasivo corriente"]),
            "solvencia": s(tot["Patrimonio neto"], tot["Pasivo"]), "endeudamiento": s(tot["Pasivo"], tot["Patrimonio neto"]),
            "inmovilizacion": s(tot["Activo no corriente"], tot["Activo"]),
            "rentabilidad_pn": s(er["Resultado del ejercicio"], tot["Patrimonio neto"] - er["Resultado del ejercicio"]),
            "margen_neto": s(er["Resultado del ejercicio"], er[RB.V])}


def control(ej: int, act: dict, base: str) -> dict:
    """Controles antes de entregar: el balance cierra, el RECPAM por diferencia contra el directo, libros contra reexpresión."""
    t = act["tot"]
    out = {"balance_cierra": abs(t["Diferencia"]) < max(100.0, 1e-7 * abs(t["Activo"])), "diferencia": t["Diferencia"]}
    rx = MO.reexpresado(ej)
    reg = MO.contable(ej, False)
    out["recpam_por_diferencia"] = rx["recpam"]
    out["recpam_directo"] = rx["recpam_directo"]
    out["recpam_cuadra"] = rx["recpam"] is not None and abs(rx["recpam"] - rx["recpam_directo"]) <= max(1.0, 0.005 * abs(rx["recpam_directo"]))
    out["pn_libros"] = reg["tot"]["Patrimonio neto"]
    out["pn_reexpresado"] = rx["tot"]["Patrimonio neto"]
    out["resultado_libros"] = reg["er"]["lineas"]["Resultado del ejercicio"]
    out["resultado_reexpresado"] = rx["er"]["lineas"]["Resultado del ejercicio"]
    out["dif_pn_pct"] = (out["pn_libros"] / out["pn_reexpresado"] - 1) if out["pn_reexpresado"] else None
    return out
