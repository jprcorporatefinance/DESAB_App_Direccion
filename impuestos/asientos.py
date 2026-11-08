"""Impuestos · asientos propuestos: plantillas de registración del cierre mensual.

La plataforma lee el ERP pero no escribe en él (el usuario de la base es de sólo lectura). Por eso cada asiento sale como
PROPUESTA: con sus renglones (cuenta, sucursal, debe, haber, USD al tipo de cambio de cierre), el cálculo que lo respalda
y un control de que balancea. El circuito es: propuesto → aprobado (por otra persona: cuatro ojos) → cargado en Clarion.
Se baja a Excel para cargarlo; cuando Sistemas pase el formato de importación de Clarion se agrega esa salida.

Plantillas del primer alcance:
  prov_iibb   provisión mensual de Ingresos Brutos (Convenio), gasto prorrateado por sucursal, deducciones y saldos
  tasas       provisión de tasas municipales por sucursal, descuentos por pago en término
  iva         cierre de la posición de IVA: débito, crédito, retenciones, percepciones, saldo de libre disponibilidad
  reverso     reverso del día 1 de las provisiones de fin de mes (necesita el ERP en línea para leer el asiento)
  reimputa    reimputación de retenciones y percepciones que salen de la conciliación
"""
from __future__ import annotations

import calendar
import datetime as dt
import io
import json

import nucleo as N

TIPOS = {"prov_iibb": "Provisión de Ingresos Brutos", "tasas": "Provisión de tasas municipales", "iva": "Posición de IVA",
         "reverso": "Reverso de provisiones del mes anterior", "reimputa": "Reimputación de retenciones y percepciones"}
ESTADOS = ("propuesto", "aprobado", "cargado", "rechazado")


def _con():
    c = N.sqlite("impuestos")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS asientos(id INTEGER PRIMARY KEY AUTOINCREMENT, periodo TEXT, tipo TEXT, fecha TEXT, concepto TEXT,
        estado TEXT, origen TEXT, calculo TEXT, nota TEXT, creado TEXT, creado_por TEXT, resuelto TEXT, resuelto_por TEXT,
        tc REAL, version_reglas INTEGER);
    CREATE TABLE IF NOT EXISTS lineas(id INTEGER PRIMARY KEY AUTOINCREMENT, asiento INTEGER, orden INTEGER, cuenta TEXT, nombre TEXT,
        sucursal TEXT, debe REAL, haber REAL, usd REAL, nota TEXT);
    """)
    return c


def _ultimo_dia(per: str) -> str:
    y, m = int(per[:4]), int(per[5:7])
    return f"{per}-{calendar.monthrange(y, m)[1]:02d}"


def _primer_dia_siguiente(per: str) -> str:
    y, m = int(per[:4]), int(per[5:7])
    y, m = (y, m + 1) if m < 12 else (y + 1, 1)
    return f"{y}-{m:02d}-01"


def _l(cuenta, nombre, debe=0.0, haber=0.0, sucursal="", nota=""):
    return {"cuenta": cuenta, "nombre": nombre, "sucursal": sucursal, "debe": round(float(debe or 0), 2), "haber": round(float(haber or 0), 2), "nota": nota}


def _neto(lineas):
    """Junta renglones de la misma cuenta y sucursal y deja cada uno de un solo lado."""
    acc = {}
    for x in lineas:
        k = (x["cuenta"], x["sucursal"], x["nombre"])
        a = acc.setdefault(k, {**x, "debe": 0.0, "haber": 0.0})
        a["debe"] += x["debe"]; a["haber"] += x["haber"]
    out = []
    for a in acc.values():
        n = a["debe"] - a["haber"]
        if abs(n) < 0.005:
            continue
        a["debe"], a["haber"] = (round(n, 2), 0.0) if n > 0 else (0.0, round(-n, 2))
        out.append(a)
    return sorted(out, key=lambda x: (x["haber"] > 0, x["cuenta"]))


def _cuadrar(lineas, R, nota="redondeo"):
    d = round(sum(x["debe"] for x in lineas) - sum(x["haber"] for x in lineas), 2)
    if abs(d) >= 0.01 and abs(d) <= 1.0:
        c = R["cuentas"]["intereses_impuestos"]
        lineas.append(_l(c[0], c[1], haber=d) if d > 0 else _l(c[0], c[1], debe=-d)); lineas[-1]["nota"] = nota
    return lineas


# ------------------------------------------------------------------ plantillas
def plantilla_iibb(R: dict, per: str, L: dict, prorr: list, tc: float | None) -> dict:
    C, CD = R["cuentas"], R["cuentas_deduccion"]
    neg = L.get("negocio", {})
    lineas = []
    agro = neg.get("agronomia", 0.0)
    for p in prorr:
        if p["importe"]:
            lineas.append(_l(p["cta_iibb"] or "¿cuenta?", f"INGRESOS BRUTOS {p['sucursal'].upper()}", debe=agro * p["proporcion"], sucursal=p["sucursal"]))
    for k, (cta, nom) in (("combustibles", C["iibb_combustibles"]), ("granos", C["iibb_granos"]), ("produccion", C["iibb_produccion"])):
        if neg.get(k):
            lineas.append(_l(cta, nom, debe=neg[k]))
    otros = sum(v for k, v in neg.items() if k not in ("agronomia", "combustibles", "granos", "produccion"))
    if otros:
        lineas.append(_l(C["iibb_granos"][0], "IIBB otras actividades", debe=otros))
    T = L["total"]
    if T["saldo_favor"]:
        lineas.append(_l(C["iibb_saldo_favor"][0], C["iibb_saldo_favor"][1] + " (queda para el mes siguiente)", debe=T["saldo_favor"]))
    if T["a_pagar"]:
        lineas.append(_l(*C["iibb_a_pagar"], haber=T["a_pagar"]))
    if T["saf_anterior"]:
        lineas.append(_l(C["iibb_saldo_favor"][0], C["iibb_saldo_favor"][1] + " (del mes anterior)", haber=T["saf_anterior"]))
    for j, x in L["jur"].items():
        for tipo in ("ret", "perc"):
            if x[tipo]:
                cta = CD[tipo].get(j, "")
                lineas.append(_l(cta, f"IIBB {'RETENCIONES' if tipo == 'ret' else 'PERCEPCIONES'} {x['nombre'].upper()}", haber=x[tipo]))
        if x["aduana"]:
            lineas.append(_l(CD["perc"].get(j, ""), f"IIBB PERCEPCIONES ADUANERAS {x['nombre'].upper()}", haber=x["aduana"]))
    banc = sum(x["banc"] for x in L["jur"].values())
    sirtac = sum(x["sirtac"] for x in L["jur"].values())
    if banc:
        lineas.append(_l(*C["iibb_sircreb"], haber=banc))
    if sirtac:
        lineas.append(_l(*C["iibb_sirtac"], haber=sirtac))
    lineas = _cuadrar(_neto(lineas), R)
    return {"tipo": "prov_iibb", "periodo": per, "fecha": _ultimo_dia(per), "tc": tc,
            "concepto": f"PROVISION INGRESOS BRUTOS {per[5:]}/{per[:4]}", "lineas": lineas,
            "calculo": {"jurisdicciones": L["jur"], "negocio": neg, "prorrateo": prorr, "coef": L["coef"]}}


def plantilla_tasas(R: dict, per: str, T: dict, tc: float | None, cmb_rufino: float | None = None, descuentos: dict | None = None) -> dict:
    C = R["cuentas"]
    lineas, total = [], 0.0
    for m, x in T.items():
        if not x["monto"]:
            continue
        total += x["monto"]
        resto = x["monto"]
        if m == "Rufino" and cmb_rufino:
            lineas.append(_l(*C["tasas_cmb_rufino"], debe=cmb_rufino, sucursal="CMB Rufino"))
            resto -= cmb_rufino
        rep = [r for r in x["reparto"] if r["sucursal"] != "CMB Rufino"]
        base = sum(r["importe"] for r in rep) or 1.0
        for r in rep:
            lineas.append(_l(r["cta_tasa"] or "¿cuenta?", f"TASAS MUNICIPALES {r['sucursal'].upper()}", debe=resto * r["importe"] / base, sucursal=r["sucursal"]))
        if not rep:
            lineas.append(_l("¿cuenta?", f"TASAS MUNICIPALES {m.upper()}", debe=resto, nota="sin sucursales con venta en el mes"))
    for k, v in (descuentos or {}).items():
        if v:
            lineas.append(_l("¿cuenta?", f"TASA BRUTA ANTES DEL DESCUENTO ({k})", debe=v, nota="sumar a la sucursal del municipio"))
            lineas.append(_l(*C["intereses_impuestos"], haber=v, nota=k))
    lineas.append(_l(*C["tasas_a_pagar"], haber=total))
    return {"tipo": "tasas", "periodo": per, "fecha": _ultimo_dia(per), "tc": tc, "concepto": f"PROVISION TASAS MUNICIPALES {per[5:]}/{per[:4]}",
            "lineas": _cuadrar(_neto(lineas), R), "calculo": {"municipios": {m: {k: v for k, v in x.items() if k != "reparto"} for m, x in T.items()}}}


def plantilla_iva(R: dict, per: str, iva: dict, tc: float | None) -> dict:
    C = R["cuentas"]
    df, cf = iva.get("df") or 0.0, iva.get("cf") or 0.0
    ret, perc = iva.get("ret") or 0.0, iva.get("perc") or 0.0
    dev, c814 = iva.get("devoluciones") or 0.0, iva.get("credito_814") or 0.0
    sld_ini = iva.get("sld_inicio") or 0.0
    from .motor import posicion_iva
    P = posicion_iva(df, cf, ret, perc, sld_ini, c814, dev)
    lineas = [_l(*C["iva_df"], debe=df), _l(*C["iva_cf"], haber=cf, nota="crédito fiscal de compras del mes")]
    if sld_ini:
        lineas.append(_l(C["iva_cf"][0], C["iva_cf"][1] + " (saldo libre disponibilidad inicial)", haber=sld_ini))
    if ret - dev:
        lineas.append(_l(*C["iva_ret_4310"], haber=ret - dev, nota="abrir RG 2854 / RG 4310 según Mis Retenciones"))
    if perc:
        lineas.append(_l(*C["iva_perc_3337"], haber=perc))
    if c814:
        lineas.append(_l(*C["iva_recupero_814"], haber=c814, nota="crédito Decreto 814/01 sobre contribuciones (F.931)"))
    if P["sld_cierre"]:
        lineas.append(_l(C["iva_cf"][0], C["iva_cf"][1] + " (saldo libre disponibilidad final)", debe=P["sld_cierre"]))
    if P["a_pagar"]:
        lineas.append(_l(*C["iva_saldo_ddjj_pasivo"], haber=P["a_pagar"]))
    return {"tipo": "iva", "periodo": per, "fecha": _ultimo_dia(per), "tc": tc, "concepto": f"ASIENTO CONTABLE IVA {per[5:]}/{per[:4]}",
            "lineas": _cuadrar(_neto(lineas), R, "diferencia contra la DDJJ"), "calculo": {"entrada": iva, "posicion": P}}


def plantilla_reverso(R: dict, per_anterior: str, detalle: list[dict]) -> dict:
    """detalle: renglones de las cuentas de provisión del último día del mes anterior (erp.detalle_cuentas)."""
    ult = _ultimo_dia(per_anterior)
    lineas = [_l(d["cta"], d.get("concepto", "")[:60], debe=d["haber"], haber=d["debe"], nota=f"reverso del asiento {d.get('nro')}")
              for d in detalle if d.get("fecha") == ult]
    per = _primer_dia_siguiente(per_anterior)[:7]
    return {"tipo": "reverso", "periodo": per, "fecha": _primer_dia_siguiente(per_anterior), "tc": None,
            "concepto": f"REVERSO PROVISIONES {per_anterior[5:]}/{per_anterior[:4]}", "lineas": _neto(lineas),
            "calculo": {"renglones_revertidos": len(lineas), "fecha_original": ult}}


def plantilla_reimputa(R: dict, per: str, movimientos: list[dict]) -> dict:
    """movimientos: [{cuenta_correcta, cuenta_actual, importe, detalle}] que salen de la conciliación."""
    lineas = []
    for m in movimientos:
        lineas.append(_l(m["cuenta_correcta"], m.get("nombre_correcta", ""), debe=m["importe"], nota=m.get("detalle", "")))
        lineas.append(_l(m["cuenta_actual"], m.get("nombre_actual", ""), haber=m["importe"], nota=m.get("detalle", "")))
    return {"tipo": "reimputa", "periodo": per, "fecha": _ultimo_dia(per), "tc": None, "concepto": f"REIMPUTACION RET/PERC {per[5:]}/{per[:4]}",
            "lineas": _neto(lineas), "calculo": {"movimientos": movimientos}}


# ------------------------------------------------------------------ registro y circuito
def guardar(a: dict, quien: str, origen: str, version_reglas: int | None = None) -> int:
    with _con() as c:
        # una sola propuesta viva por tipo y período: la anterior queda rechazada
        c.execute("UPDATE asientos SET estado='rechazado', nota=COALESCE(nota,'')||' · reemplazado por una propuesta nueva' "
                  "WHERE periodo=? AND tipo=? AND estado='propuesto'", (a["periodo"], a["tipo"]))
        cur = c.execute("INSERT INTO asientos(periodo,tipo,fecha,concepto,estado,origen,calculo,nota,creado,creado_por,tc,version_reglas) "
                        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                        (a["periodo"], a["tipo"], a["fecha"], a["concepto"], "propuesto", origen, json.dumps(N.limpio(a.get("calculo", {})), ensure_ascii=False),
                         "", dt.datetime.now().isoformat(timespec="seconds"), quien, a.get("tc"), version_reglas))
        i = cur.lastrowid
        tc = a.get("tc") or 0
        for k, x in enumerate(a["lineas"]):
            usd = (x["debe"] - x["haber"]) / tc if tc else None
            c.execute("INSERT INTO lineas(asiento,orden,cuenta,nombre,sucursal,debe,haber,usd,nota) VALUES(?,?,?,?,?,?,?,?,?)",
                      (i, k, x["cuenta"], x["nombre"], x["sucursal"], x["debe"], x["haber"], usd, x.get("nota", "")))
    N.historial(quien, "impuestos", "asiento propuesto", f"#{i} {a['concepto']}")
    return i


def leer(i: int) -> dict | None:
    with _con() as c:
        c.row_factory = __import__("sqlite3").Row
        a = c.execute("SELECT * FROM asientos WHERE id=?", (i,)).fetchone()
        if not a:
            return None
        a = dict(a)
        a["calculo"] = json.loads(a["calculo"] or "{}")
        a["lineas"] = [dict(r) for r in c.execute("SELECT * FROM lineas WHERE asiento=? ORDER BY orden", (i,))]
    a["debe"] = round(sum(x["debe"] for x in a["lineas"]), 2)
    a["haber"] = round(sum(x["haber"] for x in a["lineas"]), 2)
    a["balancea"] = abs(a["debe"] - a["haber"]) < 0.01
    a["faltan_cuentas"] = sum(1 for x in a["lineas"] if not x["cuenta"] or "?" in x["cuenta"])
    a["tipo_nombre"] = TIPOS.get(a["tipo"], a["tipo"])
    return a


def listar(periodo: str | None = None) -> list[dict]:
    with _con() as c:
        q = "SELECT a.id, a.periodo, a.tipo, a.fecha, a.concepto, a.estado, a.origen, a.creado, a.creado_por, a.resuelto, a.resuelto_por, " \
            "SUM(l.debe), SUM(l.haber), COUNT(l.id) FROM asientos a LEFT JOIN lineas l ON l.asiento=a.id " + \
            ("WHERE a.periodo=? " if periodo else "") + "GROUP BY a.id ORDER BY a.periodo DESC, a.id DESC"
        filas = c.execute(q, (periodo,) if periodo else ()).fetchall()
    cols = ("id", "periodo", "tipo", "fecha", "concepto", "estado", "origen", "creado", "creado_por", "resuelto", "resuelto_por", "debe", "haber", "renglones")
    out = [dict(zip(cols, f)) for f in filas]
    for a in out:
        a["tipo_nombre"] = TIPOS.get(a["tipo"], a["tipo"])
        a["balancea"] = abs((a["debe"] or 0) - (a["haber"] or 0)) < 0.01
    return out


def resolver(i: int, estado: str, quien: str, nota: str = "") -> dict:
    if estado not in ESTADOS:
        raise ValueError("Estado inválido")
    a = leer(i)
    if not a:
        raise ValueError("No existe ese asiento")
    import acceso
    if estado == "aprobado":
        if a["creado_por"] == quien and not acceso.SIN_LOGIN:
            raise ValueError("El asiento lo aprueba otra persona, no quien lo propuso (cuatro ojos)")
        if not a["balancea"]:
            raise ValueError("El asiento no balancea: revisá el cálculo antes de aprobarlo")
        if a["faltan_cuentas"]:
            raise ValueError(f"Faltan {a['faltan_cuentas']} cuentas contables: completalas en Reglas antes de aprobar")
    if estado == "cargado" and a["estado"] != "aprobado":
        raise ValueError("Sólo se marca como cargado en Clarion un asiento aprobado")
    with _con() as c:
        c.execute("UPDATE asientos SET estado=?, resuelto=?, resuelto_por=?, nota=CASE WHEN ?<>'' THEN COALESCE(nota,'')||' · '||? ELSE nota END WHERE id=?",
                  (estado, dt.datetime.now().isoformat(timespec="seconds"), quien, nota, nota, i))
    N.historial(quien, "impuestos", f"asiento {estado}", f"#{i} {a['concepto']}")
    return {"id": i, "estado": estado}


def excel(ids: list[int]) -> bytes:
    """Un libro con el resumen y una hoja por asiento, listo para cargar en Clarion."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    wb = Workbook()
    ws = wb.active
    ws.title = "Resumen"
    neg, gris = Font(bold=True), PatternFill("solid", fgColor="EEF2F7")
    fino = Border(bottom=Side(style="thin", color="BBBBBB"))
    ws.append(["DESAB S.A. · Asientos propuestos por la plataforma (para cargar en Clarion)"]); ws["A1"].font = Font(bold=True, size=13)
    ws.append(["Generado", dt.datetime.now().strftime("%d/%m/%Y %H:%M"), "", "Sólo se cargan los asientos en estado «aprobado»."])
    ws.append([])
    ws.append(["N°", "Período", "Fecha", "Concepto", "Estado", "Debe", "Haber", "Balancea", "Hoja"])
    for c in ws[4]:
        c.font, c.fill = neg, gris
    for i in ids:
        a = leer(i)
        if not a:
            continue
        hoja = f"{a['id']} {a['tipo']}"[:31]
        ws.append([a["id"], a["periodo"], a["fecha"], a["concepto"], a["estado"], a["debe"], a["haber"], "sí" if a["balancea"] else "NO", hoja])
        h = wb.create_sheet(hoja)
        h.append([a["concepto"]]); h["A1"].font = Font(bold=True, size=12)
        h.append(["Fecha", a["fecha"], "Estado", a["estado"], "Origen", a["origen"]])
        h.append(["Tipo de cambio de cierre", a.get("tc") or "", "Propuso", a["creado_por"], "Aprobó", a["resuelto_por"] if a["estado"] in ("aprobado", "cargado") else ""])
        h.append([])
        h.append(["Cuenta", "Nombre de la cuenta", "Sucursal", "Debe", "Haber", "USD", "Nota"])
        for c in h[5]:
            c.font, c.fill = neg, gris
        for x in a["lineas"]:
            h.append([x["cuenta"], x["nombre"], x["sucursal"], x["debe"] or None, x["haber"] or None, round(x["usd"], 2) if x["usd"] is not None else None, x["nota"]])
        h.append(["", "TOTALES", "", a["debe"], a["haber"]])
        for c in h[h.max_row]:
            c.font, c.border = neg, fino
        for col, w in zip("ABCDEFG", (20, 46, 18, 18, 18, 12, 50)):
            h.column_dimensions[col].width = w
        for fila in h.iter_rows(min_row=6, min_col=4, max_col=6):
            for c in fila:
                c.number_format = "#,##0.00"
    for col, w in zip("ABCDEFGHI", (6, 10, 12, 46, 12, 18, 18, 10, 18)):
        ws.column_dimensions[col].width = w
    for fila in ws.iter_rows(min_row=5, min_col=6, max_col=7):
        for c in fila:
            c.number_format = "#,##0.00"
    b = io.BytesIO(); wb.save(b)
    return b.getvalue()
