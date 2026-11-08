"""Impuestos · reglas: todo lo que hoy vive en hojas auxiliares de las planillas (Clasif, Act, Alíc, P Venta, ASIENTO PROV,
ASIENTO de tasas, DDJ IVA) pasa a una tabla de configuración versionada.

Las reglas se guardan en DESAB_DIR_TRABAJO/impuestos/reglas.json. Cada cambio queda en el historial con quién y cuándo, y
la versión anterior se guarda en reglas_AAAAMMDD_HHMMSS.json. Si el archivo no existe se arranca con REGLAS_BASE, que sale
de las planillas de mayo de 2026 (6. Desab. IIBB, 7. Asientos tasas Municipales) y de agosto de 2026 (DESAB - DDJ IVA).

Nada de esto es opinión: son los parámetros que el Departamento de Impuestos usa hoy. Las alícuotas y coeficientes se
revisan contra cada ley impositiva y contra el CM05; los cambios se hacen desde la pantalla «Reglas».
"""
from __future__ import annotations

import copy
import datetime as dt
import json

import nucleo as N

DIR = N.TRABAJO / "impuestos"
ARCHIVO = DIR / "reglas.json"

JUR = {  # código de jurisdicción del Convenio Multilateral (SIFERE)
    "902": "Buenos Aires", "904": "Córdoba", "911": "La Pampa", "919": "San Luis", "921": "Santa Fe",
}
JUR_INACTIVAS = {"901": "CABA", "908": "Entre Ríos", "924": "Tucumán"}   # tienen carpeta en Rentas Provincial: confirmar si siguen inscriptas

# Actividades NAES de la liquidación mensual (6. Desab. IIBB, hoja PROVISION) con su régimen y su alícuota por jurisdicción.
# régimen: «art2» se distribuye por coeficiente unificado; «art11» la base se asigna por jurisdicción de origen;
# «no_gravada» se informa sin impuesto (la diferencia entre compra y venta de granos, por ejemplo).
ACTIVIDADES = [
    {"cod": "466932", "nombre": "Venta por mayor de abonos, fertilizantes y plaguicidas", "regimen": "art2", "negocio": "agronomia",
     "alic": {"902": 0.03, "904": 0.03, "911": 0.026, "919": 0.024, "921": 0.02}},
    {"cod": "462120", "nombre": "Venta por mayor de semillas", "regimen": "art2", "negocio": "agronomia",
     "alic": {"902": 0.025, "904": 0.03, "911": 0.013, "919": 0.024, "921": 0.02}},
    {"cod": "461012", "nombre": "Venta por mayor en comisión o consignación de semillas (CyO)", "regimen": "art11", "negocio": "agronomia",
     "alic": {"902": 0.05, "904": 0.065, "911": 0.0533, "919": 0.0392, "921": 0.05}},
    {"cod": "461099", "nombre": "Venta por mayor en comisión o consignación ncp (CyO insumos)", "regimen": "art11", "negocio": "agronomia",
     "alic": {"902": 0.08, "904": 0.065, "911": 0.0533, "919": 0.0392, "921": 0.05}},
    {"cod": "461011", "nombre": "Venta por mayor en comisión o consignación de cereales (comisión granos)", "regimen": "art11", "negocio": "granos",
     "alic": {"902": 0.05, "904": 0.035, "911": 0.0533, "919": 0.0392, "921": 0.05}},
    {"cod": "462132", "nombre": "Acopio y acondicionamiento (diferencia compra-venta de granos)", "regimen": "no_gravada", "negocio": "granos",
     "alic": {"902": 0.025, "904": 0.055, "911": 0.00325, "919": 0.0392, "921": 0.0025}},
    {"cod": "201300", "nombre": "Fabricación de abonos y compuestos de nitrógeno", "regimen": "art2", "negocio": "agronomia",
     "alic": {"902": 0.015, "904": 0.012, "911": 0.02, "919": 0.0144, "921": 0.015}},
    {"cod": "523090", "nombre": "Servicios de gestión y logística (fletes)", "regimen": "art2", "negocio": "agronomia",
     "alic": {"902": 0.015, "904": 0.055, "911": 0.039, "919": 0.0336, "921": 0.05}},
    {"cod": "522099", "nombre": "Servicios de almacenamiento", "regimen": "art2", "negocio": "agronomia",
     "alic": {"902": 0.045, "904": 0.055, "911": 0.039, "919": 0.0336, "921": 0.05}},
    {"cod": "702099", "nombre": "Servicios de asesoramiento (DESAT)", "regimen": "art2", "negocio": "agronomia",
     "alic": {"902": 0.05, "904": 0.055, "911": 0.039, "919": 0.0336, "921": 0.05}},
    {"cod": "721030", "nombre": "Investigación y desarrollo (hectáreas tecnológicas)", "regimen": "art2", "negocio": "agronomia",
     "alic": {"902": 0.045, "904": 0.055, "911": 0.039, "919": 0.0336, "921": 0.05}},
    {"cod": "473003", "nombre": "Venta por menor de combustibles", "regimen": "art2", "negocio": "combustibles",
     "alic": {"902": 0.034, "904": 0.0325, "911": 0.0325, "919": 0.0115, "921": 0.03}},
    {"cod": "466110", "nombre": "Venta por mayor de combustibles", "regimen": "art2", "negocio": "combustibles",
     "alic": {"902": 0.0, "904": 0.02, "911": 0.039, "919": 0.03, "921": 0.005}},
    {"cod": "011110", "nombre": "Cultivo de cereales (producción propia y siembra conjunta)", "regimen": "art2", "negocio": "produccion",
     "alic": {"902": 0.0075, "904": 0.0, "911": 0.01, "919": 0.0096, "921": 0.0075}},
]

# Cuentas de ingreso del ERP → actividad. «4.1.01.01.RRR.SSS»: ventas propias del rubro RRR en la sucursal SSS.
# El orden importa: gana la primera regla cuyo prefijo coincide. «excluir» = no integra la base (granos en consignación:
# la venta del cereal de terceros no es ingreso propio; se grava sólo la comisión).
CUENTAS_INGRESO = [
    {"prefijo": "4.1.01.01.001", "actividad": "466932", "concepto": "Ventas propias fitosanitarios"},
    {"prefijo": "4.1.01.01.002", "actividad": "462120", "concepto": "Ventas propias semillas"},
    {"prefijo": "4.1.01.01.003", "actividad": "466932", "concepto": "Ventas propias fertilizantes"},
    {"prefijo": "4.1.01.01.004", "actividad": "466932", "concepto": "Ventas propias varios"},
    {"prefijo": "4.1.01.01.005", "actividad": "473003", "concepto": "Combustibles"},
    {"prefijo": "4.1.01.02.002", "actividad": "461012", "concepto": "Ventas CyO semillas (se grava la comisión)", "cyo": True},
    {"prefijo": "4.1.01.02", "actividad": "461099", "concepto": "Ventas CyO insumos (se grava la comisión)", "cyo": True},
    {"prefijo": "4.1.01.10.001", "actividad": "466932", "concepto": "Diferencia de cambio de ventas"},
    {"prefijo": "4.1.01.10.002", "actividad": None, "concepto": "Resultado por reexpresión contable", "excluir": True},
    {"prefijo": "4.1.01.04", "actividad": "466932", "concepto": "Intereses por refinanciación (OTROS → INSUMOS en la planilla)"},
    {"prefijo": "4.1.01.06", "actividad": "523090", "concepto": "Recupero de fletes de agronomía"},
    {"prefijo": "4.1.01.08", "actividad": None, "concepto": "Recupero Decreto 814/01 (no es ingreso gravado)", "excluir": True},
    {"prefijo": "4.1.01.09", "actividad": "466932", "concepto": "Emprendimiento Villegas"},
    {"prefijo": "4.1.01.03", "actividad": None, "concepto": "Ajuste de saldos de clientes", "excluir": True},
    {"prefijo": "4.1.02.01", "actividad": "462132", "concepto": "Ventas de granos en consignación", "excluir": True},
    {"prefijo": "4.1.02.02.001.003", "actividad": "461011", "concepto": "Comisiones de granos"},
    {"prefijo": "4.1.02.02", "actividad": None, "concepto": "Recuperos de gastos de granos (se netean contra el gasto)", "excluir": True},
    {"prefijo": "4.1.03", "actividad": "461011", "concepto": "Servicios de granos (clasificación)"},
    {"prefijo": "4.1.05.01", "actividad": "523090", "concepto": "Servicios de logística y recupero de fletes"},
    {"prefijo": "4.1.05.02", "actividad": "523090", "concepto": "Servicios de logística y recupero de fletes"},
    {"prefijo": "4.1.05", "actividad": "466932", "concepto": "Servicios centralizados, intereses y marketing"},
    {"prefijo": "4.1.06", "actividad": None, "concepto": "Resultado por exposición y bonificaciones obtenidas", "excluir": True},
    {"prefijo": "4.1.08.02.002", "actividad": "473003", "concepto": "Recupero de fletes de combustibles"},
    {"prefijo": "4.1.08", "actividad": None, "concepto": "Recupero de impuestos", "excluir": True},
]
COSTO_CYO = "5.1.01.0"      # costo de las ventas por cuenta y orden: la base CyO es venta − costo (la comisión)

# Sucursales: nombre de la planilla de prorrateo, sufijo de las cuentas de venta (4.1.01.0x.RRR.SSS), cuenta de Ingresos
# Brutos (5.1.01.09.001.xxx), cuenta de tasas (5.1.01.09.006.xxx), provincia y municipio de la tasa.
SUCURSALES = [
    ("Piedritas", "001", "5.1.01.09.001.001", "5.1.01.09.006.001", "902", "General Villegas"),
    ("Villegas", "003", "5.1.01.09.001.003", "5.1.01.09.006.003", "902", "General Villegas"),
    ("Villegas II", "015", "5.1.01.09.001.015", "5.1.01.09.006.021", "902", "General Villegas"),
    ("Ptas Oeste", "019", "5.1.01.09.001.020", "5.1.01.09.006.017", "902", "General Villegas"),
    ("Ptas Norte", "020", "5.1.01.09.001.021", "5.1.01.09.006.018", "902", "General Villegas"),
    ("Ptas Centro", "021", "5.1.01.09.001.022", "5.1.01.09.006.019", "902", "General Villegas"),
    ("Serrano", "022", "5.1.01.09.001.023", "5.1.01.09.006.020", "902", "General Villegas"),
    ("Serrano II", "023", "5.1.01.09.001.009", "5.1.01.09.006.012", "902", "General Villegas"),
    ("Ptas Este", "028", "5.1.01.09.001.028", "5.1.01.09.006.026", "902", "General Villegas"),
    ("Ptas Charlone", "029", "5.1.01.09.001.029", "5.1.01.09.006.027", "902", "General Villegas"),
    ("Villegas Este", "024", "5.1.01.09.001.024", "5.1.01.09.006.022", "902", "General Villegas"),
    ("Villegas Sur", "025", "5.1.01.09.001.025", "5.1.01.09.006.023", "902", "General Villegas"),
    ("Villegas Oeste", "026", "5.1.01.09.001.026", "5.1.01.09.006.024", "902", "General Villegas"),
    ("Villegas Centro", "027", "5.1.01.09.001.027", "5.1.01.09.006.025", "902", "General Villegas"),
    ("Piedritas II", "050", "5.1.01.09.001.050", "5.1.01.09.006.050", "902", "General Villegas"),
    ("Comercio Centro", "014", "5.1.01.09.001.014", "5.1.01.09.006.014", "902", "General Villegas"),
    ("Comercio Centro II", "049", "5.1.01.09.001.049", "5.1.01.09.006.049", "902", "General Villegas"),
    ("Neg. Especiales", "010", "5.1.01.09.001.010", "5.1.01.09.006.010", "902", "General Villegas"),
    ("Rufino", "002", "5.1.01.09.001.002", "5.1.01.09.006.002", "921", "Rufino"),
    ("Rufino II", "008", "5.1.01.09.001.036", "5.1.01.09.006.008", "921", "Rufino"),
    ("Virtual Rufino", "017", "5.1.01.09.001.018", "5.1.01.09.006.016", "921", "Rufino"),
    ("Vdo. Tuerto", "004", "5.1.01.09.001.004", "5.1.01.09.006.004", "921", "Venado Tuerto"),
    ("Teodelina", "006", "5.1.01.09.001.006", "5.1.01.09.006.006", "921", "Teodelina"),
    ("Teo Centro", "047", "5.1.01.09.001.047", "5.1.01.09.006.047", "921", "Teodelina"),
    ("Teodelina II", "030", "5.1.01.09.001.030", "5.1.01.09.006.051", "921", "Teodelina"),
    ("Virtual Teo", "046", "5.1.01.09.001.046", "5.1.01.09.006.046", "921", "Teodelina"),
    ("Ms. Juarez", "007", "5.1.01.09.001.007", "5.1.01.09.006.007", "904", "Marcos Juárez"),
    ("Ms. Juarez II", "009", "5.1.01.09.001.008", "5.1.01.09.006.009", "904", "Marcos Juárez"),
    ("Canarias", "005", "5.1.01.09.001.005", "5.1.01.09.006.005", "904", "Arias"),
    ("Villa Dolores", "048", "5.1.01.09.001.048", "5.1.01.09.006.048", "904", "Villa Dolores"),
    ("Cap. Federal", "013", "5.1.01.09.001.013", "5.1.01.09.006.013", "901", ""),
    ("CMB Rufino", "cmb", "5.1.09.04.002.001", "5.1.09.04.003.001", "921", "Rufino"),   # combustibles: 4.1.01.01.005.*
]

# Tasa por municipio: alícuota efectiva sobre la venta de las sucursales del municipio (calibrada con mayo de 2026: monto
# de la planilla ÷ venta en pesos de esas sucursales), día de vencimiento y descuento por pago en término.
MUNICIPIOS = {
    "General Villegas": {"provincia": "902", "vto_dia": 17, "descuento": 0.0, "nota": "100 % sin Piedritas (planilla CALCULO)"},
    "Rufino": {"provincia": "921", "vto_dia": 17, "descuento": 0.0, "nota": "incluye combustibles (CMB Rufino, cuenta 5.1.09.04.003.001)"},
    "Venado Tuerto": {"provincia": "921", "vto_dia": 17, "descuento": 0.0, "nota": ""},
    "Teodelina": {"provincia": "921", "vto_dia": 19, "descuento": 0.0, "nota": "pago con tarjeta"},
    "Marcos Juárez": {"provincia": "904", "vto_dia": 19, "descuento": 0.1, "nota": "descuento por pago en término"},
    "Arias": {"provincia": "904", "vto_dia": 22, "descuento": 0.0, "nota": ""},
    "Canals": {"provincia": "904", "vto_dia": 22, "descuento": 0.0, "nota": "sólo el punto de venta 1034"},
    "Villa Dolores": {"provincia": "904", "vto_dia": 18, "descuento": 0.27, "nota": "descuento por pago en término"},
}

CUENTAS = {
    # Ingresos Brutos
    "iibb_a_pagar": ("2.1.01.02.003.007", "DGR ING.BRUTOS A PAGAR"),
    "iibb_saldo_favor": ("1.1.03.02.003.014", "DGR ING.BRUTOS SALDO A FAVOR"),
    "iibb_anticipos": ("1.1.03.02.003.013", "DGR ING.BRUTOS ANTICIPOS"),
    "iibb_sircreb": ("1.1.03.02.003.006", "DGR ING.BRUTOS-RETENCIONES SIRCREB"),
    "iibb_sirtac": ("1.1.03.02.003.012", "DGR ING.BRUTOS-RETENCIONES-SIRTAC"),
    "iibb_combustibles": ("5.1.09.04.002.001", "IMPUESTO A LOS IIBB COMBUSTIBLE"),
    "iibb_granos": ("5.1.02.02.004.043", "IMPUESTO A LOS IIBB COMODITTIES"),
    "iibb_produccion": ("1.1.04.03.000.004", "EXISTENCIA SEMENTERAS CONVENIOS"),
    # Tasas
    "tasas_a_pagar": ("2.1.01.02.006.001", "TASAS A PAGAR"),
    "tasas_cmb_rufino": ("5.1.09.04.003.001", "TASAS MUNICIPALES CMB RUFINO"),
    "intereses_impuestos": ("5.1.06.04.000.006", "INTERESES IMPUESTOS"),
    # IVA
    "iva_df": ("2.1.01.02.001.001", "DGI IVA DEBITO FISCAL"),
    "iva_cf": ("1.1.03.02.001.001", "DGI IVA CREDITO FISCAL"),
    "iva_perc_3337": ("1.1.03.02.001.002", "DGI IVA PERCEP. RG 3337"),
    "iva_ret_2854": ("1.1.03.02.001.003", "DGI IVA RETENCIONES RG 2854"),
    "iva_ret_4310": ("1.1.03.02.001.004", "DGI IVA RETENCIONES RG 4310"),
    "iva_perc_4326": ("1.1.03.02.001.005", "DGI IVA PERCEPCIONES RG 4326"),
    "iva_creditos_computados": ("1.1.03.02.001.010", "DGI IVA CREDITOS COMPUTADOS"),
    "iva_saldo_ddjj_pasivo": ("2.1.01.02.001.009", "DGI IVA SALDO DDJJ"),
    "iva_saldo_ddjj_activo": ("1.1.03.02.001.006", "DGI IVA SALDO DDJJ"),
    "iva_recupero_814": ("4.1.01.08.005.001", "OTROS RECUPEROS CONT. DTO. 814/01"),
}
# retenciones, percepciones y bancarias de IIBB por jurisdicción
CUENTAS_DEDUCCION = {
    "ret": {"902": "1.1.03.02.003.001", "921": "1.1.03.02.003.002", "901": "1.1.03.02.003.003", "904": "1.1.03.02.003.004",
            "911": "1.1.03.02.003.005", "919": "1.1.03.02.003.019"},
    "perc": {"902": "1.1.03.02.003.007", "921": "1.1.03.02.003.008", "901": "1.1.03.02.003.009", "904": "1.1.03.02.003.010",
             "911": "1.1.03.02.003.011", "919": "1.1.03.02.003.020"},
    "banc": {"921": "1.1.03.02.003.015", "901": "1.1.03.02.003.016", "911": "1.1.03.02.003.017", "902": "1.1.03.02.003.018",
             "904": "1.1.03.02.003.021"},
}
# provisiones de fin de mes que se revierten el día 1 (carpeta P20 y respuesta de Joaquín en P26)
PROVISIONES_REVERSO = [
    ("2.1.01.01.004.001", "PROVISIONES GASTOS DEVENGADOS"),
    ("2.1.01.01.004.002", "PROVISIONES GRANOS"),
    ("2.1.01.01.004.003", "FACTURACION ANTICIPADA PROVEEDORES"),
    ("2.1.01.01.004.004", "CUENTAS A PAGAR NO FACTURADAS"),
    ("2.1.01.01.004.006", "PROVISIONES MERCADERIA PEND ENTREGA"),
    ("2.1.01.01.004.007", "PROVISIONES CUENTAS A PAGAR CYO"),
    ("2.1.01.01.004.008", "PROVISIONES INGRESOS"),
    ("2.1.01.01.004.010", "PROVISIONES GTOS DEVENGADOS EN PESOS"),
    ("2.1.01.01.004.011", "PROVISIONES INGRESOS EN PESOS"),
    ("1.1.03.01.005.002", "PREV.MERCADERIA PENDIENTE DE ENTREGA"),
]

REGLAS_BASE = {
    "version": 1,
    "fuente": "Planillas 6. Desab. IIBB y 7. Asientos tasas Municipales 05/2026, DESAB - DDJ IVA 08/2026",
    "coeficientes": {"anio": 2026, "valores": {"902": 0.4211, "904": 0.1382, "911": 0.0032, "919": 0.0014, "921": 0.4361}},
    "art11_reparto_granos": {"902": 0.2, "origen": 0.8},
    "actividades": ACTIVIDADES,
    "cuentas_ingreso": CUENTAS_INGRESO,
    "costo_cyo": COSTO_CYO,
    "sucursales": [dict(zip(("nombre", "sufijo", "cta_iibb", "cta_tasa", "jur", "municipio"), s)) for s in SUCURSALES],
    "municipios": MUNICIPIOS,
    "tasas_alicuota": {"General Villegas": 0.00058, "Rufino": 0.0047, "Venado Tuerto": 0.0013, "Teodelina": 0.0011,
                       "Marcos Juárez": 0.0011, "Arias": 0.00033, "Canals": 0.005, "Villa Dolores": 0.00054},
    "cuentas": {k: list(v) for k, v in CUENTAS.items()},
    "cuentas_deduccion": CUENTAS_DEDUCCION,
    "provisiones_reverso": [list(x) for x in PROVISIONES_REVERSO],
    "factores_erp": {},     # base de la planilla ÷ base estimada desde la contabilidad, por actividad (impuestos.calibrar)
    "optimizador": {"tasa_anual_ars": 0.30, "tasa_anual_usd": 0.08,
                    "nota": "Costo de oportunidad del dinero inmovilizado en saldos a favor. Se cambia en Reglas."},
}


def leer() -> dict:
    if ARCHIVO.exists():
        try:
            r = json.loads(ARCHIVO.read_text(encoding="utf-8"))
            base = copy.deepcopy(REGLAS_BASE)
            base.update(r)
            return base
        except Exception:
            pass
    return copy.deepcopy(REGLAS_BASE)


def guardar(nuevas: dict, quien: str, motivo: str = "") -> dict:
    DIR.mkdir(parents=True, exist_ok=True)
    actual = leer()
    if ARCHIVO.exists():
        sello = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        (DIR / f"reglas_{sello}.json").write_text(ARCHIVO.read_text(encoding="utf-8"), encoding="utf-8")
    actual.update({k: v for k, v in nuevas.items() if k in REGLAS_BASE})
    actual["version"] = int(actual.get("version", 1)) + 1
    actual["modificado"] = dt.datetime.now().isoformat(timespec="seconds")
    actual["modificado_por"] = quien
    _validar(actual)
    ARCHIVO.write_text(json.dumps(actual, ensure_ascii=False, indent=1), encoding="utf-8")
    N.historial(quien, "impuestos", "reglas", f"versión {actual['version']}: {motivo or ', '.join(nuevas)}")
    return actual


def _validar(r: dict):
    s = sum(r["coeficientes"]["valores"].values())
    if abs(s - 1) > 0.0005:
        raise ValueError(f"Los coeficientes del Convenio suman {s:.4f}: tienen que sumar 1")
    for a in r["actividades"]:
        if a["regimen"] not in ("art2", "art11", "no_gravada"):
            raise ValueError(f"Régimen inválido en {a['cod']}")
        for j, v in a["alic"].items():
            if not 0 <= float(v) < 0.2:
                raise ValueError(f"Alícuota fuera de rango: {a['cod']} {j} {v}")


def actividad(r: dict, cod: str) -> dict | None:
    return next((a for a in r["actividades"] if a["cod"] == cod), None)


def sucursal_por_sufijo(r: dict) -> dict:
    return {s["sufijo"]: s for s in r["sucursales"]}
