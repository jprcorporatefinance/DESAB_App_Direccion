"""Remuneraciones, neto que percibe cada persona y costo laboral total para DESAB.

De dónde sale cada número
-------------------------
1. REAL POR PERSONA (cuando RRHH carga la liquidación del mes: Organización → Remuneraciones → Importar liquidación).
   Se toman bruto, no remunerativo, aportes, sindicato, ganancias, neto, contribuciones, ART y otros tal cual el recibo / F.931.
2. ESTIMADO POR PERSONA (mientras no hay liquidación): el ERP no tiene legajos, pero sí el costo REAL de cada centro de costo
   (cuentas de sueldos y contribuciones del mes). Ese costo se reparte entre las personas del organigrama imputadas al centro
   según el peso de su nivel jerárquico, con un tope por persona (1,35 × peso × sueldo de referencia). Lo que excede el tope
   queda a la vista como «costo del centro sin persona del organigrama» (personal fuera del organigrama, sucursales, eventuales
   o imputación cruzada). Así el total cuadra siempre con la contabilidad y nadie queda con un sueldo inflado.
3. Del bruto al neto y al costo: aportes (11 + 3 + 3 % con tope), cuota sindical según convenio, retención de Ganancias
   (cuarta categoría, escala simplificada para soltero sin cargas), contribuciones con la tasa REAL del centro, provisión de
   SAC (1/12) y de plus vacacional. Los parámetros legales se editan en la pantalla y quedan registrados.

Todo en pesos del mes y en USD al tipo de cambio implícito de la contabilidad del mes.
"""
from __future__ import annotations

import csv
import io
import statistics

from . import catalogo as K

# ------------------------------------------------------------------ centros de costo (cuentas del ERP → centro → entidad del presupuesto)
CENTROS = {
    "GG": ("Gerencia general", "Dirección y administración"),
    "DIR_RB": ("Dirección de Compras y Granos (R. B.)", "Dirección y administración"),
    "DIR_NS": ("Dirección de Marketing, Logística y Comercialización (N. S.)", "Dirección y administración"),
    "ADM": ("Administración y contabilidad", "Dirección y administración"),
    "MAES": ("Maestranza centralizada", "Dirección y administración"),
    "MKT": ("Marketing y DESAT", "Marketing"),
    "TES": ("SFC · Tesorería", "Tesorería y servicios de SFC"),
    "CYC": ("SFC · Cuentas corrientes", "Créditos y cobranzas"),
    "RRHH": ("Recursos humanos", "TIC y RRHH"),
    "TIC": ("TIC", "TIC y RRHH"),
    "COMP": ("Compras", "Compras"),
    "LOG": ("Logística de abastecimiento", "Logística de abastecimiento"),
    "CD_VILLEGAS": ("CPyD General Villegas (depósito y planta)", "Planta de fertilizantes CPyD"),
    "CD_PIEDRITAS": ("Depósito Piedritas", "Piedritas"), "CD_VENADO": ("Depósito Venado Tuerto", "Venado Tuerto"),
    "CD_TEODELINA": ("Depósito Teodelina", "Teodelina"), "CD_RUFINO": ("Depósito Rufino", "Rufino"), "CD_ARIAS": ("Depósito Arias", "Arias"),
    "CD_MJ": ("Depósito Marcos Juárez", "Marcos Juárez"), "CD_VD": ("Depósito Villa Dolores", "Villa Dolores"), "CD_CHOVET": ("Depósito Chovet", "Chovet"),
    "COMB_ADM": ("Combustibles · administración", "Combustibles"), "COMB_COM": ("Combustibles · comercial", "Combustibles"),
    "COMB_LOG": ("Combustibles · logística", "Combustibles"),
    "GRA_ADM": ("Granos · administración y operación", "Granos"), "GRA_COM": ("Granos · comercial", "Granos"),
    "REG2": ("Gerencia comercial Región II", "Comercialización sin sucursal"),
    "COM_PIEDRITAS": ("Plaza Piedritas (comercial)", "Piedritas"), "COM_RUFINO": ("Plaza Rufino (comercial)", "Rufino"),
    "COM_VILLEGAS": ("Plaza General Villegas (comercial)", "General Villegas"), "COM_TEODELINA": ("Plaza Teodelina (comercial)", "Teodelina"),
    "COM_VENADO": ("Plaza Venado Tuerto (comercial)", "Venado Tuerto"), "COM_ARIAS": ("Plaza Arias / Canarias (comercial)", "Arias"),
    "COM_MJ": ("Plaza Marcos Juárez (comercial)", "Marcos Juárez"), "COM_VD": ("Plaza Villa Dolores (comercial)", "Villa Dolores"),
    "COM_CF": ("Capital Federal (virtual)", "C. F."), "COM_CHOVET": ("Plaza Chovet (comercial)", "Chovet"), "COM_CTRO": ("Comercios Centro", "Comercios Centro"),
    "OTROS": ("Otras cuentas de personal", "Dirección y administración"),
}

_SUC_08 = [("ABAST", "LOG"), ("VILLEGAS", "CD_VILLEGAS"), ("PIEDRITAS", "CD_PIEDRITAS"), ("VENADO", "CD_VENADO"), ("TEODELINA", "CD_TEODELINA"),
           ("RUFINO", "CD_RUFINO"), ("ARIAS", "CD_ARIAS"), ("JUAREZ", "CD_MJ"), ("DOLORES", "CD_VD"), ("CHOVET", "CD_CHOVET")]
_PLAZA = [("RUFINO", "COM_RUFINO"), ("VENADO", "COM_VENADO"), ("CANARIAS", "COM_ARIAS"), ("ARIAS", "COM_ARIAS"), ("TEO", "COM_TEODELINA"),
          ("JUAREZ", "COM_MJ"), ("M.J", "COM_MJ"), ("DOLORES", "COM_VD"), ("VILLEGAS", "COM_VILLEGAS"), ("CHOVET", "COM_CHOVET"),
          ("COMERCIO", "COM_CTRO"), ("PTAS", "COM_PIEDRITAS"), ("PIEDRITAS", "COM_PIEDRITAS"), ("SERRANO", "COM_PIEDRITAS"),
          ("CHARLONE", "COM_PIEDRITAS"), ("CAPITAL", "COM_CF"), (" CF", "COM_CF")]


def centro_de_cuenta(cta: str, des: str) -> str:
    d = K.norm(des).upper()
    if cta.startswith("5.1.04.02"):
        return "DIR_RB"
    if cta.startswith("5.1.04.03"):
        return "DIR_NS"
    if cta.startswith("5.1.04"):
        return "GG"
    if cta.startswith("5.1.05.00."):
        sub = cta[10:13]
        return {"001": "ADM", "002": "MKT", "003": "TES", "005": "CYC", "006": "RRHH", "010": "COMP", "013": "MAES",
                "007": "MKT", "008": "MKT", "014": "MKT", "009": "RRHH", "012": "ADM"}.get(sub, "OTROS")
    if cta.startswith("5.1.06.05"):
        return "TIC"
    if cta.startswith("5.1.08"):
        return next((c for t, c in _SUC_08 if t in d), "LOG")
    if cta.startswith("5.1.09.01"):
        return "COMB_ADM"
    if cta.startswith("5.1.09.02"):
        return "COMB_COM"
    if cta.startswith("5.1.09"):
        return "COMB_LOG"
    if cta.startswith("5.1.02.02.004"):
        return "GRA_COM" if "COMERC" in d else "GRA_ADM"
    if cta.startswith("5.1.01.06.200"):
        return "REG2"
    if cta.startswith(("5.1.01.06", "5.1.01.05")):
        return next((c for t, c in _PLAZA if t in d), "OTROS")
    return "OTROS"


def concepto_de(des: str) -> str | None:
    d = K.norm(des).upper()
    if "HONORARIOS DIRECT" in d:
        return "hon_dir"
    if "PREPAGA" in d:
        return "prepaga"
    if "INDEMNIZ" in d:
        return "indemn"
    if any(k in d for k in ("CONTRIB", "CARGAS SOC", "A.R.T", "SEGURO DE VIDA")):
        return "contrib"
    if any(k in d for k in ("SUELDO", "JORNAL", "AGUINALDO", "SAC", "VACACION", "HORAS EXTRA", "PREMIO", "GRATIFIC")):
        return "sueldo"
    return None


SQL_MES = """
SELECT p.CodCuenta cta, p.Descripcion des, SUM(i.Debe-i.Haber) ars, SUM(i.ImporteM2DB-i.ImporteM2CR) usd
FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
LEFT JOIN ejercicios e ON e.IdEjercicio=a.IdEjercicio AND e.NroResultado=a.NroAsiento
WHERE p.CodCuenta LIKE '5%%' AND e.IdEjercicio IS NULL AND a.IdStatus IN (2,4) AND a.Tipo<>'0'
  AND i.Fecha>='{desde}' AND i.Fecha<'{hasta}'
  AND (p.Descripcion LIKE '%%SUELDO%%' OR p.Descripcion LIKE '%%JORNAL%%' OR p.Descripcion LIKE '%%CONTRIB%%' OR p.Descripcion LIKE '%%CARGAS SOC%%'
       OR p.Descripcion LIKE '%%AGUINALDO%%' OR p.Descripcion LIKE '%%INDEMNIZ%%' OR p.Descripcion LIKE '%%VACACION%%' OR p.Descripcion LIKE '%%HORAS EXTRA%%'
       OR p.Descripcion LIKE '%%PREMIO%%' OR p.Descripcion LIKE '%%GRATIFIC%%' OR p.Descripcion LIKE '%%SEGURO DE VIDA%%'
       OR (p.CodCuenta LIKE '5.1.04%%' AND (p.Descripcion LIKE '%%HONORARIOS DIRECT%%' OR p.Descripcion LIKE '%%PREPAGA%%')))
GROUP BY 1,2 HAVING ABS(SUM(i.Debe-i.Haber))>0"""


def leer_mes_erp(ym: str) -> list[dict]:
    """Lee del ERP (sólo lectura) las cuentas de personal del mes. Necesita la conexión de db.py (red de DESAB o VPN)."""
    from db import Sesion
    a, m = int(ym[:4]), int(ym[5:7])
    hasta = f"{a + (m == 12)}-{(m % 12) + 1:02d}-01"
    with Sesion() as s:
        filas = s.filas(SQL_MES.replace("%%", "%").format(desde=f"{ym}-01", hasta=hasta))
    return [{"cta": f["cta"], "des": f["des"], "ars": float(f["ars"] or 0), "usd": float(f["usd"] or 0)} for f in filas]


# ------------------------------------------------------------------ parámetros legales (editables)
PARAMS = {
    "jubilacion": {"v": 0.11, "txt": "Aporte jubilatorio (SIPA)", "u": "%"},
    "pami": {"v": 0.03, "txt": "Aporte Ley 19.032 (PAMI)", "u": "%"},
    "obra_social": {"v": 0.03, "txt": "Aporte obra social", "u": "%"},
    "tope_aportes": {"v": 4_600_000, "txt": "Base imponible máxima de aportes del mes (ARS) — validar con la resolución ANSES vigente", "u": "ARS"},
    "sind_comercio": {"v": 0.025, "txt": "Comercio CCT 130/75: cuota sindical 2 % + FAECYS 0,5 %", "u": "%"},
    "sind_camioneros": {"v": 0.03, "txt": "Camioneros CCT 40/89: cuota sindical", "u": "%"},
    "ganancias_mni": {"v": 30_660_000, "txt": "Ganancias 4.ª: ganancia no imponible + deducción especial ANUAL (soltero) — validar con la tabla ARCA vigente", "u": "ARS"},
    "ganancias_factor": {"v": 1.6, "txt": "Actualización de la escala del art. 94 respecto de la de 2024", "u": "x"},
    "contrib_defecto": {"v": 0.264, "txt": "Contribuciones patronales cuando el centro no tiene dato (20,4 % + 6 % obra social)", "u": "%"},
    "art": {"v": 0.0, "txt": "ART adicional (si no está incluida en las cuentas de contribuciones)", "u": "%"},
    "sac": {"v": 1 / 12, "txt": "Provisión de SAC sobre remuneración y contribuciones", "u": "%"},
    "plus_vacacional": {"v": 0.0078, "txt": "Provisión de plus vacacional (14 días/año: bruto/25 − bruto/30)", "u": "%"},
    "tope_estimacion": {"v": 1.35, "txt": "Tope de la estimación: veces el sueldo de referencia de su nivel", "u": "x"},
}
# Escala del art. 94 LIG (anual, vigente 2024) — se actualiza con «ganancias_factor»
ESCALA_2024 = [(1_360_200, .05), (2_720_400, .09), (4_080_600, .12), (6_120_900, .15), (12_241_800, .19), (18_362_700, .23),
               (27_544_050, .27), (41_316_075, .31), (float("inf"), .35)]


def _impuesto_anual(base: float, f: float) -> float:
    imp, ant = 0.0, 0.0
    for lim, t in ESCALA_2024:
        lim = lim * f
        if base <= ant:
            break
        imp += (min(base, lim) - ant) * t
        ant = lim
    return imp


def de_bruto_a_neto(bruto: float, no_rem: float, convenio: str, contrib_tasa: float, P: dict) -> dict:
    """Del bruto mensual al neto que cobra y al costo laboral para DESAB (mensual devengado y anual)."""
    base_ap = min(bruto, P["tope_aportes"]) if P["tope_aportes"] else bruto
    aportes = base_ap * (P["jubilacion"] + P["pami"] + P["obra_social"])
    c = K.norm(convenio)
    sind = (bruto + no_rem) * (P["sind_comercio"] if "comercio" in c else P["sind_camioneros"] if "camioneros" in c else 0.0)
    base_g = max(0.0, (bruto + no_rem - aportes - sind) * 13 - P["ganancias_mni"])
    ganancias = _impuesto_anual(base_g, P["ganancias_factor"]) / 13
    neto = bruto + no_rem - aportes - sind - ganancias
    contrib = bruto * (contrib_tasa + P["art"])
    sac = (bruto + contrib) * P["sac"]
    vac = bruto * P["plus_vacacional"]
    costo_mes = bruto + no_rem + contrib + sac + vac
    return {"bruto": bruto, "no_rem": no_rem, "aportes": aportes, "sindicato": sind, "ganancias": ganancias, "neto": neto,
            "contribuciones": contrib, "prov_sac": sac, "prov_vac": vac, "costo_mes": costo_mes}


# ------------------------------------------------------------------ costo contable del mes por centro
def por_centro(filas: list[dict]) -> dict:
    out = {}
    for f in filas:
        ce, co = centro_de_cuenta(f["cta"], f["des"]), concepto_de(f["des"])
        if not co:
            continue
        x = out.setdefault(ce, {"sueldo": 0.0, "contrib": 0.0, "indemn": 0.0, "hon_dir": 0.0, "prepaga": 0.0, "usd": 0.0, "ars": 0.0, "cuentas": []})
        x[co] += f["ars"]
        x["ars"] += f["ars"]
        x["usd"] += f["usd"]
        x["cuentas"].append({"cta": f["cta"], "des": f["des"], "concepto": co, "ars": f["ars"], "usd": f["usd"]})
    return out


def peso(p: dict) -> float:
    pu = K.norm(p["puesto"])
    return K.PESO_NIVEL.get(p["nivel"], 1.0) * next((v for k, v in K.PESO_PUESTO.items() if pu.startswith(k)), 1.0)


def calcular(personas: list[dict], filas: list[dict], P: dict, liquidacion: dict) -> dict:
    """personas: con id, nombre, puesto, nivel, centro, convenio, vacante. liquidacion: {persona_id: fila real}.
    Devuelve personas con remuneración y costo, conciliación por centro y totales."""
    tot_ars = sum(f["ars"] for f in filas)
    tot_usd = sum(f["usd"] for f in filas)
    tc = tot_ars / tot_usd if tot_usd else None
    PC = por_centro(filas)
    activos = [p for p in personas if not p.get("vacante") and not p.get("baja")]
    # sueldo de referencia por unidad de peso: mediana de (sueldo del centro / suma de pesos) entre los centros con gente
    grupos = {}
    for p in activos:
        grupos.setdefault(p.get("centro") or "", []).append(p)
    ref = [PC[c]["sueldo"] / sum(peso(p) for p in ps) for c, ps in grupos.items() if c in PC and PC[c]["sueldo"] > 0]
    B = statistics.median(ref) if ref else 0.0
    res, concil = [], []
    for c in sorted(set(PC) | set(grupos)):
        x = PC.get(c, {"sueldo": 0.0, "contrib": 0.0, "indemn": 0.0, "hon_dir": 0.0, "prepaga": 0.0, "usd": 0.0, "ars": 0.0, "cuentas": []})
        ps = grupos.get(c, []) if c else grupos.get("", [])
        tasa = (x["contrib"] / x["sueldo"]) if x["sueldo"] > 0 else P["contrib_defecto"]
        sw = sum(peso(p) for p in ps) or 1.0
        asignado = 0.0
        for p in ps:
            real = liquidacion.get(p["id"])
            if real:
                r = {k: float(real.get(k) or 0) for k in ("bruto", "no_rem", "aportes", "sindicato", "ganancias", "neto", "contribuciones")}
                r["prov_sac"] = (r["bruto"] + r["contribuciones"]) * P["sac"]
                r["prov_vac"] = r["bruto"] * P["plus_vacacional"]
                r["costo_mes"] = r["bruto"] + r["no_rem"] + r["contribuciones"] + float(real.get("art") or 0) + float(real.get("otros_costos") or 0) + r["prov_sac"] + r["prov_vac"]
                r["fuente"] = "real"
                r["fuente_txt"] = f"Liquidación {real.get('periodo')} cargada por {real.get('usuario') or 'RRHH'}"
            else:
                tope = P["tope_estimacion"] * peso(p) * B
                bruto = min(x["sueldo"] * peso(p) / sw, tope) if x["sueldo"] > 0 else 0.0
                r = de_bruto_a_neto(bruto, 0.0, p.get("convenio") or "", tasa, P)
                r["fuente"] = "estimado" if bruto > 0 else "sin dato"
                r["fuente_txt"] = (f"Estimado: costo real de «{CENTROS.get(c, (c,))[0]}» repartido por nivel"
                                   + (" (con tope)" if x["sueldo"] * peso(p) / sw > tope else "")) if bruto > 0 else "Su centro de costo no tiene sueldos en la contabilidad del mes"
            # otros conceptos «por todo concepto»: honorarios de directorio y prepaga imputados a su dirección (sólo si es el único del centro)
            r["hon_dir"] = x["hon_dir"] if len(ps) == 1 and p["nivel"] <= 2 else 0.0
            r["beneficios"] = x["prepaga"] if len(ps) == 1 and p["nivel"] <= 2 else 0.0
            r["percibe_total"] = r["neto"] + r["hon_dir"] + r["beneficios"]
            r["costo_total"] = r["costo_mes"] + r["hon_dir"] + r["beneficios"]
            r["costo_anual"] = (r["bruto"] + r["no_rem"] + r["contribuciones"]) * 13 + r["prov_vac"] * 12 + (r["hon_dir"] + r["beneficios"]) * 12
            r["tasa_contrib"] = tasa
            asignado += r["bruto"]
            res.append({"id": p["id"], **r})
        sin_persona = max(0.0, x["sueldo"] - asignado)
        concil.append({"centro": c or "(sin centro)", "nombre": CENTROS.get(c, (c or "Personas sin centro de costo asignado", ""))[0],
                       "entidad": CENTROS.get(c, ("", ""))[1], "personas": len(ps), "sueldos": x["sueldo"], "contribuciones": x["contrib"],
                       "honorarios_dir": x["hon_dir"], "prepaga": x["prepaga"], "indemnizaciones": x["indemn"], "tasa_contrib": tasa,
                       "asignado": asignado, "sin_persona": sin_persona, "sin_persona_costo": sin_persona * (1 + tasa) * (1 + P["sac"]),
                       "puestos_equiv": (x["sueldo"] / B if B else 0.0), "usd": x["usd"], "cuentas": x["cuentas"]})
    return {"personas": res, "conciliacion": concil, "tc": tc, "total_ars": tot_ars, "total_usd": tot_usd, "sueldo_ref": B}


# ------------------------------------------------------------------ importación de la liquidación (CSV o pegado desde Excel)
COLUMNAS = {
    "legajo": ["legajo", "leg", "nro legajo"], "nombre": ["nombre", "apellido y nombre", "empleado", "apellido nombre"], "cuil": ["cuil"],
    "bruto": ["bruto", "remunerativo", "total remunerativo", "rem", "haberes remunerativos"],
    "no_rem": ["no remunerativo", "no_rem", "no rem", "total no remunerativo"], "aportes": ["aportes", "total aportes", "seguridad social"],
    "sindicato": ["sindicato", "cuota sindical", "sindical"], "ganancias": ["ganancias", "impuesto a las ganancias", "retencion ganancias"],
    "otras_ded": ["otras deducciones", "otros descuentos", "descuentos"], "neto": ["neto", "neto a cobrar", "total neto"],
    "contribuciones": ["contribuciones", "contribuciones patronales", "cargas sociales"], "art": ["art"], "otros_costos": ["seguro de vida", "otros costos"],
}


def _num(s) -> float:
    s = str(s or "").strip().replace("$", "").replace(" ", "")
    if not s:
        return 0.0
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    return float(s)


def leer_liquidacion(texto: str) -> list[dict]:
    muestra = texto[:2000]
    sep = "\t" if "\t" in muestra else ";" if muestra.count(";") > muestra.count(",") else ","
    rd = csv.reader(io.StringIO(texto), delimiter=sep)
    filas = [r for r in rd if any(c.strip() for c in r)]
    if not filas:
        raise ValueError("El archivo está vacío.")
    cab = [K.norm(c) for c in filas[0]]
    idx = {}
    for k, alias in COLUMNAS.items():
        for i, c in enumerate(cab):
            if c in alias or c == k:
                idx[k] = i
                break
    if "nombre" not in idx and "legajo" not in idx and "cuil" not in idx:
        raise ValueError("Falta la columna «nombre» (o «legajo» / «cuil») en la primera fila.")
    if "bruto" not in idx:
        raise ValueError("Falta la columna «bruto» (total remunerativo).")
    out = []
    for r in filas[1:]:
        g = lambda k: r[idx[k]] if k in idx and idx[k] < len(r) else ""  # noqa: E731
        d = {k: g(k).strip() for k in ("legajo", "nombre", "cuil")}
        for k in ("bruto", "no_rem", "aportes", "sindicato", "ganancias", "otras_ded", "neto", "contribuciones", "art", "otros_costos"):
            d[k] = _num(g(k))
        if not d["neto"]:
            d["neto"] = d["bruto"] + d["no_rem"] - d["aportes"] - d["sindicato"] - d["ganancias"] - d["otras_ded"]
        out.append(d)
    return out
