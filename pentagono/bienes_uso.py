"""Bienes de uso de DESAB: amortización mensual por bien, asignada a sucursal y responsable, y el asiento del mes para cargar en Clarion.

Reproduce la planilla de DESAB «BIENES_DE_USO_AXI.xls» (base de Holistor, ejercicio 2025/26):
  · Valor contable (moneda de cierre) = valor actualizado al cierre anterior × índice contable (FACPCE, RT 6 / Res. JG 539/18).
  · Amortización anual = valor contable ÷ vida útil, con el año de alta completo y mientras queden años de vida; mensual = anual ÷ 12.
  · En dólares: costo de adquisición en USD ÷ vida útil ÷ 12.
  · Asignación: hoja «Base asignación» (bien → localidad, división/sucursal, departamento, responsable, % de asignación).
  · Cuenta de gasto: hoja «Contabilidad» (tipo de bien + sucursal + responsable → cuenta 5.1…); contrapartida: amortización acumulada
    por tipo de bien (asiento trimestral de la planilla).
Para meses posteriores al cierre de la planilla (junio de 2026) el valor en pesos se reexpresa con el IPC (inflación mensual de desab_bi) y se
siguen amortizando los bienes que todavía tienen vida útil. Las altas nuevas se agregan a la planilla y se vuelve a importar.
"""
from __future__ import annotations

import io
import json
import os
import pathlib

import pandas as pd

AQUI = pathlib.Path(__file__).parent
XLS = AQUI / "datos" / "bienes_uso_axi.xls"
CACHE = AQUI / "datos" / "bienes_uso.json"
BI = pathlib.Path(os.environ.get("DESAB_BI_DATOS", r"C:/Users/j_p_r/jpr/desab-clarion-mcp/desab_bi/datos"))
CIERRE_BASE = "2026-06"           # moneda de la planilla
EJ_BASE = 2026
# contrapartida por tipo de bien (asiento trimestral de la planilla, HABER)
ACUMULADA = {"RODADO PROPIO": ("1.2.02.01.000.099", "AMORTIZACIONES ACUMULADAS RODADOS DESAB"),
             "MUEBLES Y UTILES": ("1.2.02.02.000.099", "AMORTIZACIONES M Y U"),
             "MAQUINAS Y HERRAMIENTAS": ("1.2.02.04.000.099", "AMORTIZACION MAQUINARIAS Y HERRAMIENTAS")}
ACUM_CONSTR = ("1.2.02.11.000.001", "AMORTIZACIONES ACUMU. CONSTRICIONES DESAB")
ACUM_INMAT = ("1.2.04.01.001.000", "AMORTIZACIONES AC MARCAS Y PATENTES")


def _s(x) -> str:
    return " ".join(str(x).split()) if x not in (None, "") else ""


def importar() -> dict:
    import xlrd
    b = xlrd.open_workbook(XLS)
    g = b.sheet_by_name("Base GENERAL")
    bienes = []
    for i in range(2, g.nrows):
        r = g.row_values(i)
        if not r[1] or r[1] == "BIEN":
            continue
        num = lambda j: float(r[j]) if isinstance(r[j], (int, float)) else 0.0
        bienes.append({"bien": _s(r[1]), "tipo": _s(r[2]), "desc": _s(r[3]), "mes_alta": int(num(4)), "anio_alta": int(num(5)), "abm": _s(r[6]),
                       "ejercicio_alta": _s(r[7]), "clasif": _s(r[9]), "adq_ars": num(10), "adq_usd": num(11), "valor_contable": num(14),
                       "vida": num(15), "transc": num(16), "actua": num(17), "resto": num(18), "acum_inicio": num(20), "acum_inicio_usd": num(21),
                       "acum_cierre": num(22), "acum_cierre_usd": num(23), "residual": num(24), "residual_usd": num(25),
                       "amort_anual": num(27), "amort_anual_usd": num(28), "amort_mes": num(29), "amort_mes_usd": num(30)})
    a = b.sheet_by_name("Base asignación")
    asig = {}
    for i in range(1, a.nrows):
        r = a.row_values(i)
        if not r[1] or r[1] == "BIEN" or not isinstance(r[6], (int, float)):
            continue
        # una asignación por bien y por mes del ejercicio (1 = julio): puede cambiar de sucursal o de responsable durante el año
        asig.setdefault(f"{_s(r[1])}|{int(r[6])}", []).append({"localidad": _s(r[9]), "sucursal": _s(r[10]), "departamento": _s(r[11]),
                                                               "responsable": _s(r[12]), "pct": float(r[13]) if isinstance(r[13], (int, float)) else 1.0})
    c = b.sheet_by_name("Contabilidad")
    cuentas = {}
    for i in range(1, c.nrows):
        r = c.row_values(i)
        if r[1]:
            cuentas[(_s(r[1]), _s(r[2]), _s(r[3]))] = (_s(r[4]), _s(r[5]))
    # índice contable FACPCE de la planilla (mes, año, índice)
    x = b.sheet_by_name("Indice")
    ind = {}
    for i in range(3, x.nrows):
        r = x.row_values(i)
        if isinstance(r[2], (int, float)) and isinstance(r[3], (int, float)) and isinstance(r[4], (int, float)) and r[2]:
            ind[f"{int(r[3])}-{int(r[2]):02d}"] = float(r[4])
    out = {"bienes": bienes, "asig": asig, "cuentas": {"|".join(k): v for k, v in cuentas.items()}, "indice": ind,
           "fuente": "BIENES_DE_USO_AXI.xls (DESAB, base Holistor, ejercicio 2025/26)"}
    CACHE.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def leer() -> dict:
    if CACHE.exists() and CACHE.stat().st_mtime >= XLS.stat().st_mtime and CACHE.stat().st_mtime >= pathlib.Path(__file__).stat().st_mtime:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    return importar()


def _indice(D: dict, mes: str) -> float:
    """Índice del mes; después del último de la planilla se extiende con la inflación mensual (IPC INDEC, desab_bi)."""
    ind = D["indice"]
    if mes in ind:
        return ind[mes]
    ult = max(ind)
    v = ind[ult]
    try:
        inf = pd.read_csv(BI / "macro" / "inflacion_largo.csv").set_index("mes").valor / 100
        for m in sorted(x for x in inf.index if ult < x <= mes):
            v *= 1 + float(inf[m])
    except Exception:
        pass
    return v


def _ej(mes: str) -> int:
    return int(mes[:4]) + (int(mes[5:7]) >= 7)


def calcular(mes: str) -> dict:
    """Amortización del mes por bien y su asignación; asiento con debe por cuenta de gasto y haber por amortización acumulada."""
    D = leer()
    ej = _ej(mes)
    k = _indice(D, mes) / _indice(D, CIERRE_BASE)
    filas, sin_cuenta = [], []
    for b in D["bienes"]:
        if b["abm"] == "BAJA":
            continue
        # vida restante al inicio del ejercicio pedido (la planilla está al inicio de EJ26: transc años ya amortizados, actua = el año en curso)
        usados = b["transc"] + (ej - EJ_BASE)
        alta_ej = int(b["anio_alta"]) + (int(b["mes_alta"]) >= 7)
        if alta_ej > ej or b["vida"] <= 0 or usados >= b["vida"]:
            continue
        pesos = b["valor_contable"] / b["vida"] / 12 * k if b["vida"] else 0.0
        usd = b["adq_usd"] / b["vida"] / 12 if b["vida"] else 0.0
        if ej == EJ_BASE and b["amort_mes"]:
            pesos, usd = b["amort_mes"] * k, b["amort_mes_usd"]          # el mismo número que la planilla en su ejercicio
        if not pesos and not usd:
            continue
        orden = (int(mes[5:7]) - 7) % 12 + 1 if ej == EJ_BASE else 12      # después de la planilla, la última asignación conocida (junio)
        lista = D["asig"].get(f"{b['bien']}|{orden}") or D["asig"].get(f"{b['bien']}|12") or [
            {"localidad": "", "sucursal": "SIN ASIGNAR", "departamento": "", "responsable": "", "pct": 1.0}]
        for a in lista:
            cta = D["cuentas"].get(f"{b['tipo']}|{a['sucursal']}|{a['responsable']}", ("NO TIENE", "NO TIENE"))
            f = {**{x: b[x] for x in ("bien", "tipo", "desc", "vida", "adq_ars", "adq_usd", "valor_contable", "mes_alta", "anio_alta")},
                 **a, "cuenta": cta[0], "cuenta_des": cta[1], "pesos": pesos * a["pct"], "usd": usd * a["pct"]}
            filas.append(f)
            if not cta[0] or cta[0] == "NO TIENE":
                sin_cuenta.append(f)
    df = pd.DataFrame(filas)
    debe = (df.groupby(["cuenta", "cuenta_des"])[["pesos", "usd"]].sum().reset_index().sort_values("cuenta").to_dict("records") if len(df) else [])
    haber = {}
    for f in filas:
        t = f["tipo"]
        c = ACUMULADA.get(t) or (ACUM_INMAT if t in ("INVESTIGACIÓN Y DESARROLLO", "DESARROLLO RRHH") else ACUM_CONSTR)
        h = haber.setdefault(c[0], {"cuenta": c[0], "cuenta_des": c[1], "pesos": 0.0, "usd": 0.0})
        h["pesos"] += f["pesos"]; h["usd"] += f["usd"]
    por = lambda c: (df.groupby(c)[["pesos", "usd"]].sum().sort_values("pesos", ascending=False).reset_index().to_dict("records") if len(df) else [])
    return {"mes": mes, "ej": ej, "coef": k, "indice_mes": _indice(D, mes), "filas": filas, "debe": debe, "haber": list(haber.values()),
            "total_pesos": float(df.pesos.sum()) if len(df) else 0.0, "total_usd": float(df.usd.sum()) if len(df) else 0.0,
            "por_tipo": por("tipo"), "por_sucursal": por("sucursal"), "por_responsable": por("responsable"), "sin_cuenta": len(sin_cuenta),
            "sin_cuenta_pesos": sum(f["pesos"] for f in sin_cuenta), "fuente": D["fuente"],
            "metodo": "Valor contable ÷ vida útil ÷ 12 (año de alta completo), reexpresado al mes con el índice FACPCE; USD = costo en USD ÷ vida ÷ 12."}


def serie(desde: str, hasta: str) -> list[dict]:
    meses = pd.period_range(desde, hasta, freq="M").strftime("%Y-%m").tolist()
    out = []
    for m in meses:
        c = calcular(m)
        out.append({"mes": m, "pesos": c["total_pesos"], "usd": c["total_usd"], "por_tipo": {x["tipo"]: x["usd"] for x in c["por_tipo"]}})
    return out


def asiento_xlsx(mes: str) -> bytes:
    """Asiento del mes con el formato de la planilla de DESAB (DEBE gasto por cuenta, HABER amortización acumulada), más el detalle por bien."""
    import openpyxl
    from openpyxl.styles import Font, Alignment, PatternFill
    c = calcular(mes)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Asiento"
    neg = Font(bold=True)
    ws.append([f"DESAB S.A. · Asiento de amortizaciones de bienes de uso · {mes}"]); ws["A1"].font = Font(bold=True, size=13)
    ws.append([f"Moneda del mes (índice FACPCE, coeficiente {c['coef']:.6f} sobre junio 2026). Propuesta: se carga en Clarion con revisión."])
    ws.append([])
    ws.append(["Cuenta", "Descripción", "Debe $", "Haber $", "Debe USD", "Haber USD"])
    for x in ws[4]:
        x.font = neg; x.fill = PatternFill("solid", fgColor="E8E4DC")
    for d in c["debe"]:
        ws.append([d["cuenta"], d["cuenta_des"], round(d["pesos"], 2), None, round(d["usd"], 2), None])
    for h in c["haber"]:
        ws.append([h["cuenta"], h["cuenta_des"], None, round(h["pesos"], 2), None, round(h["usd"], 2)])
    n = ws.max_row
    ws.append(["", "Totales", f"=SUM(C5:C{n})", f"=SUM(D5:D{n})", f"=SUM(E5:E{n})", f"=SUM(F5:F{n})"])
    for x in ws[ws.max_row]:
        x.font = neg
    for col, w in zip("ABCDEF", (22, 52, 18, 18, 14, 14)):
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=5, min_col=3, max_col=6):
        for x in row:
            x.number_format = "#,##0.00"
    if c["sin_cuenta"]:
        ws.append([]); ws.append([f"Atención: {c['sin_cuenta']} asignaciones sin cuenta de gasto («NO TIENE») por $ {c['sin_cuenta_pesos']:,.2f}: completar la hoja Contabilidad."])
    d = wb.create_sheet("Detalle por bien")
    cols = ["bien", "tipo", "desc", "sucursal", "departamento", "responsable", "pct", "vida", "valor_contable", "cuenta", "cuenta_des", "pesos", "usd"]
    d.append(["Bien", "Tipo", "Descripción", "Sucursal", "Departamento", "Responsable", "% asignación", "Vida útil", "Valor contable jun-26", "Cuenta", "Descripción cuenta", "Amortización $", "Amortización USD"])
    for x in d[1]:
        x.font = neg
    for f in c["filas"]:
        d.append([f.get(k) for k in cols])
    b = io.BytesIO(); wb.save(b)
    return b.getvalue()


if __name__ == "__main__":
    D = importar()
    print(len(D["bienes"]), "bienes;", len(D["asig"]), "asignaciones bien-mes;", len(D["cuentas"]), "cuentas")
    for m in ("2025-07", "2026-06", "2026-10"):
        c = calcular(m)
        print(m, "pesos", round(c["total_pesos"]), "usd", round(c["total_usd"]), "sin cuenta", c["sin_cuenta"], "debe", round(sum(x["pesos"] for x in c["debe"])), "haber", round(sum(x["pesos"] for x in c["haber"])))
    print("planilla (POR BIEN, moneda de junio 2026): 103.334.742 $ y 55.703 USD por mes")
