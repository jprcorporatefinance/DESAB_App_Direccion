"""Exportación del presupuesto a Excel: resumen, estados mensuales, entidades, estructura cuenta por cuenta, dotación, reglas,
piso de precios y control contra lo real."""
from __future__ import annotations

import io

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import base
import config as C
import control
import motor
import optimizar

AZUL = PatternFill("solid", fgColor="1C5CAB")
GRIS = PatternFill("solid", fgColor="F0EFEC")
B = Font(bold=True)
BW = Font(bold=True, color="FFFFFF")
NUM = '#,##0;[Red]-#,##0'
PCT = '0.0%'


def _hoja(wb, titulo, df: pd.DataFrame, formato=NUM, ancho0=42, nota=None, pct_cols=()):
    ws = wb.create_sheet(titulo[:31])
    fila = 1
    if nota:
        ws.cell(1, 1, nota).font = Font(italic=True, color="52514E")
        fila = 3
    cols = [df.index.name or ""] + [str(c) for c in df.columns]
    for j, c in enumerate(cols, 1):
        x = ws.cell(fila, j, c); x.fill = AZUL; x.font = BW; x.alignment = Alignment(horizontal="center", wrap_text=True)
    for i, (idx, r) in enumerate(df.iterrows(), fila + 1):
        ws.cell(i, 1, str(idx))
        for j, v in enumerate(r.values, 2):
            if isinstance(v, (float, int, np.floating, np.integer)) and not (isinstance(v, float) and np.isnan(v)):
                x = ws.cell(i, j, float(v))
                x.number_format = PCT if df.columns[j - 2] in pct_cols else formato
            elif v is not None and not (isinstance(v, float) and np.isnan(v)):
                ws.cell(i, j, str(v))
    ws.column_dimensions["A"].width = ancho0
    for j in range(2, len(cols) + 1):
        ws.column_dimensions[get_column_letter(j)].width = 14
    ws.freeze_panes = ws.cell(fila + 1, 2)
    return ws


def excel(v: dict, ctrl: dict | None = None) -> bytes:
    sup = v["supuestos"]
    o = motor.calcular(sup)
    M = o["meses"]
    wb = Workbook(); wb.remove(wb.active)
    E = o["er"]
    # ---- resumen
    res = pd.DataFrame({"valor": {
        "Venta": E.Ventas.sum(), "Margen bruto": E["Margen bruto"].sum(), "Estructura total": -E["Estructura total"].sum(),
        "EBITDA": E.EBITDA.sum(), "EBIT": E.EBIT.sum(), "Resultado neto": E["Resultado neto"].sum(), "EVA": o["eva_anual"],
        "Capital operativo medio": float(np.mean(o["capital"])), "Caja mínima del año": float(o["caja"].min()),
        "Deuda bancaria máxima": float(o["deuda"].max()), "Patrimonio al cierre": float(o["pn"][-1]),
        "Dotación (personas)": sum(o["dotacion"].values())}})
    res.index.name = f"{sup.get('nombre')} · EJ{sup['ej'] % 100} (USD)"
    _hoja(wb, "Resumen", res, nota="Presupuesto DESAB · JPR Consulting. Cifras en USD. Escenario: " + sup.get("escenario", "central"))
    # ---- estados
    er = E[base.ORDEN_ER].T; er["Total"] = er.sum(axis=1); er.index.name = "Estado de resultados"
    _hoja(wb, "Estado de resultados", er)
    bal = o["balance"].T; bal.index.name = "Estado de situación patrimonial (cierre de cada mes)"
    _hoja(wb, "Situación patrimonial", bal)
    fl = o["flujo"].drop(columns=["Caja al cierre"], errors="ignore").T; fl["Total"] = fl.sum(axis=1)
    fl.loc["Caja al cierre"] = list(o["flujo"]["Caja al cierre"].values) + [o["flujo"]["Caja al cierre"].iloc[-1]]
    fl.index.name = "Flujo de fondos (método indirecto)"
    _hoja(wb, "Flujo de fondos", fl)
    I = o["indicadores"].T; I.index.name = "Indicadores mensuales"
    _hoja(wb, "Indicadores", I, formato='#,##0.00')
    # ---- entidades
    ent = o["entidades"].set_index("entidad"); ent.index.name = "Entidad (EVA del ejercicio)"
    _hoja(wb, "Entidades", ent, pct_cols=("roic",))
    try:
        T = pd.concat([optimizar.topes_estructura(sup, o), optimizar.topes_areas(sup, o, 0.0)], ignore_index=True).set_index("entidad")
        T.index.name = "Topes de estructura (fijo propio)"
        _hoja(wb, "Topes de estructura", T, pct_cols=("fijo_sobre_venta", "tope_sobre_venta"))
    except Exception:
        pass
    # ---- estructura por entidad, cuenta por cuenta y mes
    df = o["resultados"].copy(); df["grupo"] = control._grupo(df)
    piv = df[~df.linea.isin(["Resultados financieros", "Impuesto a las ganancias"])].pivot_table(
        index=["entidad", "grupo", "detalle", "cuenta"], columns="ym", values="usd", aggfunc="sum").reindex(columns=M).fillna(0.0)
    piv["Total"] = piv.sum(axis=1)
    piv.index = [" · ".join(str(x) for x in i if x) for i in piv.index]
    piv.index.name = "Entidad · grupo · detalle · cuenta"
    _hoja(wb, "Detalle por entidad", piv, ancho0=80)
    # ---- dotación
    dot = []
    for e, es in sup.get("estructura", {}).items():
        aj = (sup.get("ajustes_estructura") or {}).get(e, {})
        for d in es.get("dotacion", []):
            dot.append({"entidad": e, "puesto": d["puesto"], "personas": d["personas"], "costo_mes": d["costo_mes"],
                        "costo_anual": d["personas"] * d["costo_mes"] * 13, "ajuste_personas": aj.get("personas", 0),
                        "autorizada": d["personas"] - aj.get("personas", 0), "fuente": d.get("fuente", ""),
                        "vendedores_erp": es.get("vendedores_erp", 0)})
    if dot:
        _hoja(wb, "Dotación", pd.DataFrame(dot).set_index("entidad"))
    # ---- reglas y precios
    mc = motor.montecarlo(sup, 200)
    try:
        topes = pd.concat([optimizar.topes_estructura(sup, o), optimizar.topes_areas(sup, o, 0.0)], ignore_index=True)
    except Exception:
        topes = pd.DataFrame(columns=["tipo", "exceso", "entidad", "tramo_escalones", "personas_menos", "fijo_actual"])
    R = pd.DataFrame(optimizar.reglas(sup, o, topes, mc)).set_index("ambito")
    ws = _hoja(wb, "Reglas de decisión", R, ancho0=18)
    for col in "BCD":
        ws.column_dimensions[col].width = 70
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    P = optimizar.piso_precio(sup, o).set_index("plazo_dias"); P.index.name = "Plazo (días) · margen mínimo sobre la venta"
    _hoja(wb, "Piso de precios", P, formato=PCT)
    L = pd.DataFrame(mc["limites"]).set_index("txt"); L.index.name = "Apetito de riesgo del año (Monte Carlo)"
    _hoja(wb, "Apetito de riesgo", L, ancho0=70)
    # ---- control
    if ctrl and ctrl.get("cerrados"):
        eg = ctrl["entidad_grupo"].set_index(["entidad", "grupo"])
        eg.index = [" · ".join(i) for i in eg.index]; eg.index.name = f"Control {ctrl['cerrados'][0]} a {ctrl['cerrados'][-1]}"
        _hoja(wb, "Control por entidad", eg, pct_cols=("var_pct",))
        cu = ctrl["cuentas"]; cu = cu[cu["var"].abs() >= 500].set_index(["entidad", "grupo", "sub", "cuenta"])
        cu.index = [" · ".join(str(x) for x in i if x) for i in cu.index]; cu.index.name = "Control por cuenta"
        _hoja(wb, "Control por cuenta", cu, ancho0=80)
        if len(ctrl["margen"]):
            _hoja(wb, "Variación del margen", ctrl["margen"].set_index("entidad"), pct_cols=("margen_pct_ppto", "margen_pct_real"))
        if len(ctrl["estructura"]):
            _hoja(wb, "Variación de estructura", ctrl["estructura"].set_index("entidad"))
        ex = pd.DataFrame(ctrl["explicacion"]).set_index("orden")
        ws = _hoja(wb, "Explicación", ex, ancho0=8)
        ws.column_dimensions["B"].width = 160
    # ---- supuestos
    neg = []
    for e, n in sup["negocios"].items():
        for r, rr in n["rubros"].items():
            neg.append({"negocio": e, "rubro": r, "venta_base": rr["venta"], "crecimiento": rr.get("crecimiento", 0), "margen": rr["margen"],
                        "venta_presupuesto": rr["venta"] * (1 + rr.get("crecimiento", 0)),
                        "dias_cobro_medio": float(np.mean(n["dias_cobro"]))})
    _hoja(wb, "Supuestos de venta", pd.DataFrame(neg).set_index("negocio"), pct_cols=("crecimiento", "margen"))
    pal = pd.DataFrame([{"palanca": v[0], "intensidad": (sup.get("palancas", {}).get(k) or {}).get("intensidad", 0),
                         "desde": (sup.get("palancas", {}).get(k) or {}).get("desde"), "efecto_pleno": v[2], "unidad": v[3],
                         "plazo_meses": v[1], "fuente": v[4]} for k, v in motor.PALANCAS.items()]).set_index("palanca")
    _hoja(wb, "Palancas", pal, ancho0=60)
    bio = io.BytesIO(); wb.save(bio)
    return bio.getvalue()
