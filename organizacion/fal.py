"""Fondo de Asistencia Laboral (FAL, Ley 27.802 arts. 58-77, Decreto 408/26, Res. MECON 1276/26, RG CNV 1161/1167, RG ARCA 5907)
y readecuación de la estructura hacia la meta de costo laboral.

Qué calcula
-----------
1. INDEMNIZACIÓN DE CADA PERSONA a una fecha de egreso (LCT):
   · Antigüedad (art. 245): un mes de la mejor remuneración mensual, normal y habitual (MRMNH) por año de servicio o fracción
     mayor de 3 meses; nunca menos de un mes. Tope opcional por convenio (3 veces el promedio del CCT) con el piso del 67 %
     de la MRMNH (fallo Vizzoti).
   · Preaviso (arts. 231-232): 15 días en el período de prueba, 1 mes hasta 5 años, 2 meses desde 5 años; más su SAC.
   · Integración del mes de despido (art. 233): los días que faltan para terminar el mes, más su SAC.
   · Aparte, lo que NO cubre el FAL: SAC proporcional y vacaciones no gozadas de la liquidación final.
   La MRMNH sale de Remuneraciones (real si RRHH cargó la liquidación, estimada por centro de costo si no) o del valor que
   cargue RRHH a mano; se actualiza a la fecha de egreso con el ajuste salarial mensual del parámetro.
2. CUÁNDO ENTRA CADA PERSONA EN EL FAL: el fondo se puede usar recién después de 6 meses de aportes desde la adhesión
   (carencia) y sólo para trabajadores registrados con al menos 12 meses de antigüedad al egreso.
3. SALDO DEL FAL mes a mes: 2,5 % (MiPyme) de la masa salarial SIPA que ARCA desvía de las contribuciones del F.931 (no es
   un costo nuevo), más el rendimiento de la cartera elegida neto de la comisión (tope 1 %), menos las indemnizaciones
   pagadas con el fondo. En junio y diciembre el aporte incluye el SAC.
4. ESTRUCTURA: costo laboral anual, ventas, margen bruto, venta y margen por empleado de cada sector; límite de costo
   laboral = meta × margen bruto propio (unidades que generan margen) y, para los servicios centrales, lo que queda de la
   meta de la compañía; plan por etapas con las acciones por persona y las palancas de margen de «Causas y soluciones».

Todos los parámetros se editan en pantalla y quedan registrados. Validar con el asesor laboral el texto vigente de la
Ley 27.802 y la reglamentación de ARCA y de la Secretaría de Trabajo antes de liquidar.
"""
from __future__ import annotations

import calendar
import datetime as dt
import json
import os
import pathlib

BI = pathlib.Path(os.environ.get("DESAB_BI_DATOS", r"C:/Users/j_p_r/jpr/desab-clarion-mcp/desab_bi/datos"))

# ------------------------------------------------------------------ parámetros (valor, texto, unidad)
PARAMS = {
    "adhesion": ("2026-11-01", "Fecha en que DESAB eligió la entidad habilitada y su FAL (ID FAL informado a la CNV)", "fecha"),
    "primer_aporte": ("2026-11", "Primer mes devengado con aporte al FAL (si el ID FAL se informa antes del día 10)", "mes"),
    "carencia_meses": (6, "Meses consecutivos de aportes antes de poder usar el fondo", "meses"),
    "alicuota": (0.025, "Aporte al FAL sobre la masa salarial SIPA (MiPyme 2,5 %; el PEN puede llevarlo hasta 3 %)", "%"),
    "tna": (0.2684, "Rendimiento anual estimado de la cartera (Balanz FAL Short, TIR al 28/09/2026)", "%"),
    "comision": (0.01, "Comisión total anual de la entidad habilitada (tope legal 1 %)", "%"),
    "ajuste_salarial": (0.02, "Ajuste salarial mensual supuesto (paritarias) para proyectar sueldos, aportes e indemnizaciones", "%"),
    "antig_minima_meses": (12, "Antigüedad mínima del trabajador para que el FAL pague su indemnización", "meses"),
    "prueba_meses": (6, "Período de prueba (preaviso de 15 días y sin indemnización por antigüedad)", "meses"),
    "antig_supuesta": (5, "Antigüedad que se supone mientras RRHH no carga la fecha de ingreso (queda marcada como supuesto)", "años"),
    "tope_comercio": (0, "Tope art. 245 Comercio CCT 130/75 (3 × promedio del convenio, pesos de hoy; 0 = sin tope)", "ARS"),
    "tope_camioneros": (0, "Tope art. 245 Camioneros CCT 40/89 (pesos de hoy; 0 = sin tope)", "ARS"),
    "meta": (0.11, "Meta: costo laboral sobre el margen bruto de la compañía", "%"),
    "meta_directa": (0.11, "Límite de las unidades con margen propio (plazas, combustibles, granos): costo laboral ÷ su margen bruto", "%"),
    "base": ("margen", "Base de la meta: «margen» (margen bruto) o «venta»", "texto"),
    "palanca_plazo": (1_590_000, "Margen adicional por cobrar el plazo que se da (lista por plazo) · USD por año antes de impuestos", "USD"),
    "palanca_pedido": (530_000, "Margen adicional por pedido mínimo o cargo por pedido chico · USD por año", "USD"),
    "palanca_granos": (340_000, "Margen adicional de Granos: cargo fijo de 150 USD por liquidación (2.259 liquidaciones en EJ26), sin tocar el 1,5 % de comisión · USD por año", "USD"),
    "etapa_plazo": (1, "Etapa en la que entra la lista por plazo", "etapa"),
    "etapa_pedido": (2, "Etapa en la que entra el pedido mínimo", "etapa"),
    "etapa_granos": (2, "Etapa en la que entra el cargo fijo por liquidación de granos", "etapa"),
    "ahorro_centralizar": (0.30, "Parte del costo que se libera al centralizar el back office (bajas naturales y reasignaciones: 23 → 16)", "%"),
    "ahorro_reubicar": (0.50, "Parte del costo que se evita al reubicar en la plaza vecina (cubre bajas y búsquedas que no se hacen)", "%"),
}

ACCIONES = {
    "mantener": "Mantener: genera margen o presta un servicio esencial",
    "reforzar": "Reforzar: falta capacidad (no se toca)",
    "reubicar": "Reubicar en la plaza vecina o en otra área (sin despido)",
    "centralizar": "Centralizar en el back office (bajas naturales y reasignaciones)",
    "no_reponer": "No reponer cuando se vaya (renuncia o jubilación)",
    "retiro_fal": "Retiro acordado o despido pagado con el FAL",
}
ETAPAS = {
    1: "Etapa 1 · Carencia del FAL (adhesión a mes 6)",
    2: "Etapa 2 · Primer año con el FAL disponible",
    3: "Etapa 3 · Estructura objetivo (segundo año)",
}
TRES_PLAZAS = {"General Villegas", "Teodelina", "Marcos Juárez", "Chovet"}
MIX_DE = {"Chovet": "Teodelina"}  # Chovet se reporta dentro de la plaza Teodelina en el motor de mix
UNIDADES_MARGEN = {"Arias", "C. F.", "Chovet", "Combustibles", "General Villegas", "Marcos Juárez", "Piedritas", "Rufino", "Teodelina",
                   "Venado Tuerto", "Villa Dolores", "Comercios Centro", "Neg. Especiales", "Granos"}
MES_BASE = "2026-09"   # mes de las remuneraciones de referencia


# ------------------------------------------------------------------ fechas
def _d(s) -> dt.date | None:
    if not s:
        return None
    if isinstance(s, dt.date):
        return s
    s = str(s).strip()[:10]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y-%m"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def _mes(s) -> dt.date:
    d = _d(s if len(str(s)) > 7 else f"{s}-01")
    return dt.date(d.year, d.month, 1)


def _sumar_meses(d: dt.date, n: int) -> dt.date:
    y, m = divmod(d.month - 1 + n, 12)
    y += d.year
    return dt.date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def _meses_entre(a: dt.date, b: dt.date) -> float:
    """Meses (con fracción por días) de a hasta b."""
    m = (b.year - a.year) * 12 + (b.month - a.month)
    dias = b.day - a.day
    return m + dias / 30.0


def fin_de_mes(d: dt.date) -> dt.date:
    return dt.date(d.year, d.month, calendar.monthrange(d.year, d.month)[1])


def disponible_desde(P: dict) -> dt.date:
    return _sumar_meses(_mes(P["primer_aporte"]), int(P["carencia_meses"]))


# ------------------------------------------------------------------ indemnización
def indemnizacion(rem_base: float, alta: dt.date, egreso: dt.date, P: dict, convenio: str = "", base_mes: str = MES_BASE) -> dict:
    """Indemnización por despido sin causa a la fecha de egreso, en pesos de esa fecha."""
    g = float(P["ajuste_salarial"])
    m_idx = max(0.0, _meses_entre(_mes(base_mes), _mes(egreso.strftime("%Y-%m"))))
    R = rem_base * (1 + g) ** m_idx
    meses = max(0.0, _meses_entre(alta, egreso))
    anios_enteros = int(meses // 12)
    fraccion = meses - anios_enteros * 12
    anios = anios_enteros + (1 if fraccion > 3 else 0)
    # tope del convenio actualizado con el mismo ajuste, con el piso del 67 % (Vizzoti)
    tope = 0.0
    cv = (convenio or "").lower()
    if "comercio" in cv:
        tope = float(P["tope_comercio"])
    elif "camioner" in cv:
        tope = float(P["tope_camioneros"])
    tope_e = tope * (1 + g) ** max(0.0, _meses_entre(dt.date.today().replace(day=1), _mes(egreso.strftime("%Y-%m")))) if tope else 0.0
    base245 = R if not tope_e else max(min(R, tope_e), 0.67 * R)
    en_prueba = meses < float(P["prueba_meses"])
    art245 = 0.0 if en_prueba else max(1, anios) * base245
    preaviso = R * (0.5 if en_prueba else (1 if anios_enteros < 5 else 2))
    sac_preaviso = preaviso / 12
    dm = calendar.monthrange(egreso.year, egreso.month)[1]
    integ = 0.0 if en_prueba else R * (dm - egreso.day) / dm
    sac_integ = integ / 12
    fal_cubre = art245 + preaviso + sac_preaviso + integ + sac_integ
    # liquidación final (no la cubre el FAL)
    dias_vac = 14 if anios_enteros < 5 else 21 if anios_enteros < 10 else 28 if anios_enteros < 20 else 35
    ini_anio = dt.date(egreso.year, 1, 1)
    trabajados = (egreso - max(ini_anio, alta)).days + 1
    vac = dias_vac * min(1.0, trabajados / 365) * R / 25
    ini_sem = dt.date(egreso.year, 1 if egreso.month <= 6 else 7, 1)
    sac_prop = R / 2 * ((egreso - max(ini_sem, alta)).days + 1) / ((dt.date(egreso.year, 7, 1) if egreso.month <= 6 else dt.date(egreso.year + 1, 1, 1)) - ini_sem).days
    final = vac + vac / 12 + sac_prop
    return {"egreso": egreso.isoformat(), "rem": R, "base245": base245, "tope_aplicado": bool(tope_e and R > tope_e), "meses": meses,
            "anios": anios, "anios_enteros": anios_enteros, "en_prueba": en_prueba,
            "art245": art245, "preaviso": preaviso, "sac_preaviso": sac_preaviso, "integracion": integ, "sac_integracion": sac_integ,
            "fal_cubre": fal_cubre, "vacaciones": vac + vac / 12, "dias_vac": dias_vac, "sac_prop": sac_prop, "liq_final": final,
            "total": fal_cubre + final, "deflactor": (1 + g) ** m_idx}


def elegible(alta: dt.date, egreso: dt.date, P: dict) -> dict:
    disp = disponible_desde(P)
    antig_ok = _meses_entre(alta, egreso) >= float(P["antig_minima_meses"])
    fal_ok = egreso >= disp
    desde = max(disp, _sumar_meses(alta, int(P["antig_minima_meses"])))
    motivo = "Entra en el FAL" if antig_ok and fal_ok else (
        f"El FAL se puede usar desde el {disp.strftime('%d/%m/%Y')} (6 meses de aportes)" if not fal_ok else
        f"Le faltan meses para los {int(P['antig_minima_meses'])} de antigüedad")
    return {"entra": antig_ok and fal_ok, "desde": desde.isoformat(), "motivo": motivo, "antig_ok": antig_ok, "fal_ok": fal_ok}


# ------------------------------------------------------------------ saldo del FAL
def proyeccion(masa0: float, P: dict, retiros: list[dict], meses: int = 36, base_mes: str = MES_BASE) -> list[dict]:
    """Saldo mensual en pesos corrientes. retiros: [{fecha, monto, nombre}] (monto en pesos de esa fecha, ya calculado)."""
    g = float(P["ajuste_salarial"]); r = (float(P["tna"]) - float(P["comision"])) / 12
    ini = _mes(P["primer_aporte"]); disp = disponible_desde(P)
    saldo = 0.0; pend = 0.0; out = []
    por_mes = {}
    for x in retiros:
        f = _d(x["fecha"])
        por_mes.setdefault((f.year, f.month), []).append(x)
    for k in range(meses + 1):
        mes = _sumar_meses(ini, k)
        rend = saldo * r
        saldo += rend + pend                      # se acredita el aporte devengado el mes anterior
        acredita = pend
        masa = masa0 * (1 + g) ** _meses_entre(_mes(base_mes), mes)
        sac = 1.5 if mes.month in (6, 12) else 1.0
        pend = float(P["alicuota"]) * masa * sac  # aporte devengado este mes (se acredita el siguiente)
        pagado, desab = 0.0, 0.0
        for x in por_mes.get((mes.year, mes.month), []):
            usa = min(saldo, x["monto"]) if mes >= disp and x.get("entra") else 0.0
            saldo -= usa; pagado += usa; desab += x["monto"] - usa
        out.append({"mes": mes.strftime("%Y-%m"), "aporte_devengado": pend, "acreditado": acredita, "rendimiento": rend, "pagado": pagado,
                    "desab_completa": desab, "saldo": saldo, "saldo_hoy": saldo / (1 + g) ** _meses_entre(_mes(base_mes), mes),
                    "masa": masa, "disponible": mes >= disp})
    return out


def saldo_a(proy: list[dict], fecha: dt.date) -> float:
    k = fecha.strftime("%Y-%m"); v = 0.0
    for x in proy:
        if x["mes"] <= k:
            v = x["saldo"]
    return v


# ------------------------------------------------------------------ acción propuesta (nunca propone despidos)
def accion_propuesta(p: dict) -> tuple[str, int, str]:
    pu, ent, sec = p.get("puesto", ""), p.get("entidad", ""), p.get("sector", "")
    if p.get("nivel", 9) <= 3:
        return "mantener", 0, "Conducción: sostiene la estructura."
    if "Contabilidad" in sec or "Contab" in pu or "Impuestos" in pu:
        return "reforzar", 0, "Contabilidad está corta: dos personas cargan el 98 % de los asientos y el cierre llega al día 21."
    if "Cuentas Corrientes" in pu:
        return "centralizar", 2, "Back office de sucursales: facturación y cobranza en un centro (23 → 16 por bajas naturales y reasignaciones)."
    if "Marketing (Informaci" in pu:
        return "no_reponer", 3, "El reporting con drill-down de la plataforma reemplaza la carga manual de información."
    if ent in TRES_PLAZAS and any(w in pu for w in ("Depósito", "Planificador", "Operario")):
        return "reubicar", 2, "Plaza con EVA negativo hace tres ejercicios: convertir a punto de venta atendido desde la plaza vecina."
    if pu.startswith("RTAC") or "Comercial" in pu or "Líder" in pu or "Coordinador Técnico" in pu:
        return "mantener", 0, "Genera el margen: vender y asesorar es lo que paga la estructura."
    if any(w in pu for w in ("Depósito", "Operario", "Planificador", "Chofer", "Plantero")):
        return "mantener", 0, "Servicio físico al cliente (preparar, cargar, entregar): no se mide en el sistema y no se toca."
    return "mantener", 0, "Sin cambios propuestos."


# ------------------------------------------------------------------ cálculo integral
def calcular(personas: list[dict], conciliacion: list[dict], tc: float, mix: dict, cifras: dict, P: dict, dec: dict, altas: dict,
             hoy: dt.date | None = None, ventas_cia: float | None = None) -> dict:
    hoy = hoy or dt.date.today()
    disp = disponible_desde(P)
    masa0 = sum(c.get("sueldos", 0) for c in conciliacion) or sum(p.get("bruto", 0) for p in personas)
    # ---- personas: indemnización hoy y al primer día en que podría pagarla el FAL
    filas = []
    for p in personas:
        d = dec.get(p["id"], {})
        alta = _d(altas.get(p["id"]))
        supuesto = alta is None
        if supuesto:
            alta = _sumar_meses(hoy, -int(round(float(P["antig_supuesta"]) * 12)))
        rem = float(d.get("mejor_rem") or 0) or float(p.get("bruto") or 0)
        ac0, et0, por0 = accion_propuesta(p)
        accion = d.get("accion") or ac0
        etapa = int(d.get("etapa") or (et0 if accion == ac0 else 2) or 0)
        eg_hoy = fin_de_mes(hoy)
        i_hoy = indemnizacion(rem, alta, eg_hoy, P, p.get("convenio", ""))
        el = elegible(alta, max(eg_hoy, disp), P)
        eg_fal = fin_de_mes(_d(el["desde"]))
        i_fal = indemnizacion(rem, alta, eg_fal, P, p.get("convenio", ""))
        eg_plan = _d(d.get("fecha_egreso")) if d.get("fecha_egreso") else None
        filas.append({**{k: p.get(k) for k in ("id", "nombre", "puesto", "nivel", "division", "departamento", "sector", "centro", "entidad", "convenio",
                                                "reporta_a", "fuente")},
                      "alta": alta.isoformat(), "alta_supuesta": supuesto, "rem": rem, "rem_editada": bool(d.get("mejor_rem")),
                      "costo_anual_usd": float(p.get("costo_anual") or 0) / tc, "costo_mes": float(p.get("costo_total") or 0),
                      "antig_anios": _meses_entre(alta, hoy) / 12, "indem_hoy": i_hoy, "fal": el, "indem_fal": i_fal,
                      "accion": accion, "accion_propuesta": ac0, "porque": por0, "etapa": etapa, "fecha_egreso": eg_plan.isoformat() if eg_plan else None,
                      "nota": d.get("nota", ""), "decidido": bool(d.get("accion"))})
    # ---- retiros planificados (sólo los que decidió la Dirección) y saldo del FAL
    retiros = []
    for x in filas:
        if x["accion"] == "retiro_fal":
            eg = _d(x["fecha_egreso"]) or fin_de_mes(_d(x["fal"]["desde"]))
            alta = _d(x["alta"])
            i = indemnizacion(x["rem"], alta, eg, P, x["convenio"])
            e = elegible(alta, eg, P)
            x["indem_plan"] = i; x["fal_plan"] = e
            retiros.append({"fecha": eg.isoformat(), "monto": i["fal_cubre"], "entra": e["entra"], "nombre": x["nombre"], "id": x["id"]})
    proy = proyeccion(masa0, P, retiros)
    # ---- sectores
    plazas = {x["plaza"]: x for x in (mix.get("plazas") or [])}
    gr = mix.get("granos") or {}
    mb_total = (cifras.get("margen_insumos") or 0) * 1e6 + (cifras.get("margen_granos") or 0) * 1e6 + (cifras.get("servicios_y_bonif") or 0) * 1e6
    ventas_total = float(ventas_cia or 0) or (float((mix.get("desab") or {}).get("ventas") or 0) + float(gr.get("ventas") or 0))
    costo_ent, pers_ent = {}, {}
    for x in filas:
        costo_ent[x["entidad"]] = costo_ent.get(x["entidad"], 0) + x["costo_anual_usd"]
        pers_ent[x["entidad"]] = pers_ent.get(x["entidad"], 0) + 1
    for c in conciliacion:   # costo contable sin persona del organigrama (eventuales, imputación cruzada)
        costo_ent[c["entidad"]] = costo_ent.get(c["entidad"], 0) + float(c.get("sin_persona_costo") or 0) * 13 / tc
    ents = sorted(set(costo_ent) | {k for k in plazas if k in UNIDADES_MARGEN} | {"Granos"})
    sect = []
    for e in ents:
        k = MIX_DE.get(e, e)
        if e == "Granos":
            v, m = float(gr.get("ventas") or 0), (cifras.get("margen_granos") or 0) * 1e6
        elif e in plazas and e not in MIX_DE:
            v, m = float(plazas[e]["ventas"]), float(plazas[e]["margen"]) + float(plazas[e].get("bonif") or 0)
        else:
            v, m = None, None
        if e in MIX_DE:
            v, m = 0.0, 0.0  # su venta y margen están dentro de la plaza madre
        tipo = "unidad" if e in UNIDADES_MARGEN else "central"
        sect.append({"entidad": e, "tipo": tipo, "madre": MIX_DE.get(e), "personas": pers_ent.get(e, 0), "costo_usd": costo_ent.get(e, 0.0),
                     "ventas": v, "margen": m})
    # Chovet suma a Teodelina para el límite (comparten venta y margen)
    for s in sect:
        if s["madre"]:
            mad = next((y for y in sect if y["entidad"] == s["madre"]), None)
            if mad:
                mad.setdefault("incluye", []).append(s["entidad"]); mad["costo_usd"] += s["costo_usd"]; mad["personas"] += s["personas"]
    meta, md = float(P["meta"]), float(P["meta_directa"])
    base_v = P.get("base") == "venta"
    unidades = [s for s in sect if s["tipo"] == "unidad" and not s["madre"]]
    centrales = [s for s in sect if s["tipo"] == "central"]
    mb_unidades = sum(s["margen"] or 0 for s in unidades)
    v_unidades = sum(s["ventas"] or 0 for s in unidades)
    base_tot = ventas_total if base_v else mb_total
    limite_cia = meta * base_tot
    for s in unidades:
        s["limite_usd"] = md * ((s["ventas"] if base_v else s["margen"]) or 0)
    pool = max(0.0, limite_cia - sum(s["limite_usd"] for s in unidades))
    c_cent = sum(s["costo_usd"] for s in centrales) or 1
    for s in centrales:
        s["limite_usd"] = pool * s["costo_usd"] / c_cent
        s["margen_central"] = True
    personas_tot = sum(1 for x in filas)
    for s in sect:
        n = s["personas"] or 0
        s["venta_por_empleado"] = (s["ventas"] / n) if (s["ventas"] and n) else None
        s["margen_por_empleado"] = (s["margen"] / n) if (s["margen"] and n) else None
        s["costo_por_empleado"] = s["costo_usd"] / n if n else None
        b = (s["ventas"] if base_v else s["margen"]) if s["tipo"] == "unidad" else None
        s["ratio"] = s["costo_usd"] / b if b else None
        s["exceso_usd"] = s["costo_usd"] - s.get("limite_usd", 0) if not s["madre"] else None
        # venta (o margen) mínima por empleado para quedar dentro del límite con el costo medio actual
        if s["tipo"] == "unidad" and n and not s["madre"] and s["ventas"]:
            mpct = (s["margen"] / s["ventas"]) if s["ventas"] else 0
            s["venta_min_por_empleado"] = (s["costo_por_empleado"] / (md * (1 if base_v else mpct))) if mpct else None
            s["dotacion_max"] = s["limite_usd"] / s["costo_por_empleado"] if s["costo_por_empleado"] else None
        else:
            s["venta_min_por_empleado"] = None
            s["dotacion_max"] = s["limite_usd"] / s["costo_por_empleado"] if s.get("costo_por_empleado") and not s["madre"] else None
    costo_tot = sum(s["costo_usd"] for s in sect if not s["madre"])
    # ---- plan por etapas
    ah = {"mantener": 0.0, "reforzar": 0.0, "reubicar": float(P["ahorro_reubicar"]), "centralizar": float(P["ahorro_centralizar"]),
          "no_reponer": 1.0, "retiro_fal": 1.0}
    pal = [("palanca_plazo", "etapa_plazo", "Lista de precios por plazo"), ("palanca_pedido", "etapa_pedido", "Pedido mínimo"),
           ("palanca_granos", "etapa_granos", "Cargo fijo por liquidación de granos")]
    etapas = []
    for k in (0, 1, 2, 3):
        acc = [x for x in filas if x["etapa"] and x["etapa"] <= k and ah.get(x["accion"], 0) > 0]
        ahorro = sum(x["costo_anual_usd"] * ah[x["accion"]] for x in acc)
        mas = sum(float(P[a]) for a, e, _ in pal if int(P[e]) <= k) if k else 0.0
        c, m = costo_tot - ahorro, mb_total + mas
        b = ventas_total if base_v else m
        etapas.append({"etapa": k, "nombre": ETAPAS.get(k, "Hoy (costo de septiembre 2026 × 13)"), "costo_usd": c, "margen": m, "ahorro": ahorro,
                       "palancas": mas, "ratio": c / b if b else None, "personas_afectadas": len(acc),
                       "costo_max_meta": meta * b, "margen_necesario": c / meta if not base_v else None,
                       "brecha_usd": c - meta * b})
    # ---- cascada de readecuación (hoy → etapa 3)
    resumen_acc = {}
    for x in filas:
        a = resumen_acc.setdefault(x["accion"], {"accion": x["accion"], "txt": ACCIONES[x["accion"]], "personas": 0, "costo_usd": 0.0, "ahorro_usd": 0.0,
                                                  "indem_fal_ars": 0.0})
        a["personas"] += 1; a["costo_usd"] += x["costo_anual_usd"]; a["ahorro_usd"] += x["costo_anual_usd"] * ah.get(x["accion"], 0)
        if x["accion"] == "retiro_fal":
            a["indem_fal_ars"] += (x.get("indem_plan") or x["indem_fal"])["fal_cubre"]
    pasivo_hoy = sum(x["indem_hoy"]["fal_cubre"] for x in filas)
    return {
        "hoy": hoy.isoformat(), "tc": tc, "masa_mes": masa0, "disponible": disp.isoformat(),
        "personas": filas, "proyeccion": proy, "sectores": sect, "etapas": etapas, "acciones": list(resumen_acc.values()),
        "totales": {"personas": len(filas), "costo_usd": costo_tot, "margen": mb_total, "ventas": ventas_total,
                    "ratio_margen": costo_tot / mb_total if mb_total else None, "ratio_venta": costo_tot / ventas_total if ventas_total else None,
                    "limite_cia": limite_cia, "pasivo_indem_hoy_ars": pasivo_hoy, "pasivo_indem_hoy_usd": pasivo_hoy / tc,
                    "altas_faltantes": sum(1 for x in filas if x["alta_supuesta"]),
                    "aporte_mes": float(P["alicuota"]) * masa0, "saldo_disponible": saldo_a(proy, disp),
                    "saldo_12m": saldo_a(proy, _sumar_meses(_mes(P["primer_aporte"]), 12)),
                    "cobertura_disponible": saldo_a(proy, disp) / max(1.0, sum(x["indem_fal"]["fal_cubre"] for x in filas if x["fal"]["entra"]))},
        "mb_unidades": mb_unidades, "v_unidades": v_unidades, "pool_central": pool,
        "acciones_txt": ACCIONES, "etapas_txt": ETAPAS,
    }
