"""Parámetros de la herramienta de presupuesto de DESAB: entidades, cuentas, criterios de reparto y supuestos por defecto.

Las entidades y las reglas de cuentas son las del ROIC por plaza de la consultoría (DESAB_extracciones/_claude_tmp/roic_hist.py),
con una corrección: en cbtesitems el rubro 2 es FERTILIZANTES y el 3 SEMILLAS (el ROIC por plaza los tenía invertidos).
Todo se expresa en USD; el ejercicio va del 1/7 al 30/6 y se nombra por el año en que termina (EJ27 = jul-2026 a jun-2027).
"""
from __future__ import annotations

# ---------------------------------------------------------------- entidades
# Unidades de negocio con venta propia (plazas): sucursales del ERP que agrupa cada una
PLAZAS = {
    "Piedritas": [1, 21, 38, 40, 41, 42, 43, 45, 52, 53, 58],
    "Rufino": [2, 34, 36, 39],
    "General Villegas": [3, 17, 19, 22, 48, 49, 50, 51],
    "Teodelina": [6, 31, 46, 47, 59],
    "Venado Tuerto": [4, 32, 33],
    "Arias": [5, 35],
    "Marcos Juárez": [7, 37, 44],
    "Villa Dolores": [55, 56],
    "Comercios Centro": [20, 57],
    "C. F.": [12],
    "Neg. Especiales": [10],
    "Chovet": [60, 61],
}
SUC_COMBUSTIBLES = 54
S2P = {s: p for p, ss in PLAZAS.items() for s in ss}
# sufijo de cuenta y palabra de la descripción que identifican el gasto directo de cada plaza
SUFIJOS = {"Piedritas": ["001", "016", "019", "020", "021", "022", "023", "028", "029", "050"], "Rufino": ["002", "008", "017"],
           "General Villegas": ["003", "015", "024", "025", "026", "027"], "Teodelina": ["006", "030", "046", "047"],
           "Venado Tuerto": ["004"], "Arias": ["005"], "Marcos Juárez": ["007", "009"], "Villa Dolores": ["048"],
           "Comercios Centro": ["014", "049"], "C. F.": ["013"], "Neg. Especiales": ["010"], "Chovet": ["031"]}
TOKENS = {"Piedritas": ["PIEDRITAS", "PTAS", "SERRANO"], "Rufino": ["RUFINO"], "General Villegas": ["VILLEGAS"],
          "Teodelina": ["TEODELINA"], "Venado Tuerto": ["VENADO"], "Arias": ["ARIAS"], "Marcos Juárez": ["JUAREZ", "M.J"],
          "Villa Dolores": ["DOLORES"], "Comercios Centro": ["COMERCIO"], "C. F.": ["CF", "C.F"], "Neg. Especiales": [" NE"],
          "Chovet": ["CHOVET"]}
X2P = {x: p for p, xs in SUFIJOS.items() for x in xs}
# nombres de sub-plazas que aparecen en las cuentas de comercialización
TOKENS_EXTRA = {"Piedritas": ["PTAS OESTE", "PTAS CHARLONE", "PTAS NORTE"], "Teodelina": ["TEO CENTRO"],
                "Villa Dolores": ["VILLA DOLORES"], "Arias": ["CANARIAS"]}
NEGOCIOS = list(PLAZAS) + ["Combustibles", "Granos"]

# Centros de servicio (estructura central) y el criterio con que se reparten a los negocios para el EVA por entidad
AREAS = {
    "Dirección y administración": "margen",
    "Marketing": "fs",
    "Tesorería y servicios de SFC": "ventas",
    "Logística de abastecimiento": "costo",
    "Créditos y cobranzas": "deuda",
    "TIC y RRHH": "sueldos",
    "Calidad, DESAT y agricultura de precisión": "ventas",
    "Compras": "costo",
    "Planta de fertilizantes CPyD": "fert",
    "Comercialización sin sucursal": "ventas_insumos",
    "Impuestos sobre ventas y débitos bancarios": "ventas",
    "Amortizaciones centrales": "ventas",
    "Diferencia de costo contable": "costo",
}
ENTIDADES = NEGOCIOS + list(AREAS)
TIPO = {**{e: "plaza" for e in PLAZAS}, "Combustibles": "negocio", "Granos": "negocio", **{a: "area" for a in AREAS}}
CRITERIO_TXT = {"margen": "margen bruto", "fs": "venta de fitosanitarios y semillas", "ventas": "venta total",
                "costo": "costo de lo vendido", "deuda": "saldo de deudores", "sueldos": "sueldos directos",
                "fert": "venta de fertilizantes", "ventas_insumos": "venta de insumos"}

# Subcuenta 5.1.05.00.XXX (gastos por área) → área
AREA_CODIGO = {"001": "Dirección y administración", "002": "Marketing", "003": "Tesorería y servicios de SFC",
               "004": "Logística de abastecimiento", "005": "Créditos y cobranzas", "006": "TIC y RRHH",
               "007": "Calidad, DESAT y agricultura de precisión", "008": "Calidad, DESAT y agricultura de precisión",
               "009": "TIC y RRHH", "010": "Compras", "011": "Planta de fertilizantes CPyD", "012": "Dirección y administración",
               "013": "Tesorería y servicios de SFC", "014": "Calidad, DESAT y agricultura de precisión"}

RUBROS = {1: "Fitosanitarios", 2: "Fertilizantes", 3: "Semillas", 4: "Varios", 5: "Combustibles", 9: "Granos"}

# Capas de la estructura (categoría contable de la cuenta). La capa decide cómo se presupuesta y cómo se controla.
CAPAS = {"GF": "Fijo", "GO": "Semifijo y no recurrente", "GV": "Variable", "CI": "Cargos internos", "OI": "Otros ingresos",
         "AM": "Amortizaciones"}
CAPA_PRESUPUESTO = {"GF": "fijo", "GO": "escalon", "GV": "variable", "CI": "fijo", "OI": "variable", "AM": "fijo"}

# Cuentas de sueldos y cargas (se presupuestan por dotación × costo por persona)
PREFIJOS_SUELDOS = ("5.1.01.06.001", "5.1.01.06.002", "5.1.01.06.003", "5.1.01.08.001", "5.1.01.08.002", "5.1.01.08.003",
                    "5.1.09.01.001", "5.1.09.02.001", "5.1.09.03.001")
PALABRAS_SUELDOS = ("SUELDO", "JORNAL", "CARGAS SOC", "CONTRIB", "ART ", "A.R.T", "SAC", "AGUINALDO", "INDEMNIZ",
                    "VACACION", "HORAS EXTRA", "PREMIO", "GRATIFIC", "SEGURO DE VIDA")

# ---------------------------------------------------------------- estado de situación patrimonial (prefijos de CodCuenta)
BALANCE = {
    "Disponibilidades": ["1.1.01"],
    "Créditos por ventas": ["1.1.03.01"],
    "Otros créditos": ["1.1.03.02", "1.1.03.03", "1.1.03.04", "1.1.03.05", "1.1.02", "1.1.05", "1.2.06"],
    "Bienes de cambio": ["1.1.04"],
    "Bienes de uso netos": ["1.2.01", "1.2.02", "1.2.03", "1.2.04"],
    "Inversiones": ["1.2.05"],
    "Deudas comerciales": ["2.1.01.01"],
    "Deudas financieras": ["2.1.01.04", "2.2.01"],
    "Deudas fiscales": ["2.1.01.02"],
    "Otras deudas": ["2.1.01.03", "2.1.01.05", "2.1.02", "2.2.02", "2.2.03"],
}
ACTIVO = ["Disponibilidades", "Créditos por ventas", "Otros créditos", "Bienes de cambio", "Bienes de uso netos", "Inversiones"]
PASIVO = ["Deudas comerciales", "Deudas financieras", "Deudas fiscales", "Otras deudas"]

# ---------------------------------------------------------------- finanzas
# Desde el 20/11/2026 cada fuente va a su costo EFECTIVO medido en el ERP (financiamiento/medir.py): bancos con la cartera real de
# préstamos (incluye los de tasa 0 subsidiados por Corteva, Atanor e Inzira) y proveedores plan por plan (Z42 y cuenta corriente de
# Corteva a 0 %, días pagados tarde sin interés). EJ26: WACC 4,97 % / 6,48 % con costo (antes 5,80 % / 8,75 %).
# Desde el 09/11/2026: WACC de TODAS las fuentes (patrimonio, bancos, proveedores con interés y proveedores sin costo), del último
# ejercicio cerrado de la serie de Rentabilidad (rentabilidad/roic_descompuesto.py, con el riesgo país del ejercicio). Reemplaza al
# 18,29 % de la corrida del 21/10/2026 (sólo bancos y patrimonio, con primas de tamaño e iliquidez y riesgo país × 1,52).
WACC_ANTERIOR = 0.182886


def _costo_capital_vigente() -> dict:
    import json as _j, pathlib as _p
    try:
        S = [x for x in _j.load(open(_p.Path(__file__).parent / "rentabilidad" / "roic_descompuesto.json", encoding="utf-8")) if x.get("wacc")]
        x = S[-1]
        return {"ej": x["ej"], "wacc": float(x["wacc"]), "wacc_cc": float(x["wacc_cc"]), "ke": float(x["ke"]), "kd": float(x["kd"]), "embi": float(x["embi"])}
    except Exception:   # noqa: BLE001 — valores de EJ26 si la serie no está
        return {"ej": 2026, "wacc": 0.0749, "wacc_cc": 0.0749, "ke": 0.1734, "kd": 0.0653, "embi": 0.0652}   # EJ26 oficial (capital empleado, 01/12/2026)


COSTO_CAPITAL = _costo_capital_vigente()
WACC = COSTO_CAPITAL["wacc"]                  # cargo por capital: EVA = NOPAT − WACC × capital bruto
WACC_CON_COSTO = COSTO_CAPITAL["wacc_cc"]     # sólo fuentes con costo: piso para poner precio al plazo y valla de inversión marginal
KE = COSTO_CAPITAL["ke"]
TASA_IMPUESTO = 0.35
KD_BANCO = COSTO_CAPITAL["kd"]               # préstamos en USD: tasa efectiva de la cartera real (6,53 % en EJ26)
KD_PESOS = KD_BANCO                           # nombre histórico: costo de la deuda bancaria antes de impuestos (USD)

LINEA_COMPROMETIDA = 8_100_000   # línea bancaria del plan de financiamiento (4.4)
CAJA_MINIMA = 2_950_000          # reserva de caja del plan de financiamiento (4.4)

# Apetito de riesgo de la hoja de ruta (4.7), llevado al año presupuestado y medido con Monte Carlo sobre el presupuesto
APETITO = {
    "eva_p10": {"txt": "EVA del año en el futuro malo (P10)", "valor": -3_000_000, "sentido": ">=", "unidad": "usd"},
    "p_eva_pos": {"txt": "Probabilidad de EVA positivo en el año", "valor": 0.50, "sentido": ">=", "unidad": "pct"},
    "deuda_p90": {"txt": "Deuda bancaria máxima del año (P90) contra la línea comprometida", "valor": LINEA_COMPROMETIDA,
                  "sentido": "<=", "unidad": "usd"},
    "cfar": {"txt": "Caja en riesgo (mediana − P5 de la caja mínima del año) contra la línea no usada", "valor": None,
             "sentido": "<=", "unidad": "usd"},
    "pn_min_p10": {"txt": "Patrimonio mínimo del año (P10)", "valor": 0, "sentido": ">=", "unidad": "usd"},
    "p_pn_neg": {"txt": "Probabilidad de patrimonio negativo", "valor": 0.05, "sentido": "<=", "unidad": "pct"},
    "p_caja_min": {"txt": "Probabilidad de romper la caja mínima algún mes", "valor": 0.10, "sentido": "<=", "unidad": "pct"},
}
# Límites operativos que se miran todos los meses (umbrales del tablero de estructura financiera y de la estructura)
OPERATIVOS = {
    "caja": {"txt": "Caja al cierre del mes", "valor": CAJA_MINIMA, "sentido": ">=", "unidad": "usd"},
    "liq_acida": {"txt": "Liquidez ácida: (caja + deudores) / (proveedores + bancos)", "valor": 0.80, "sentido": ">=", "unidad": "x"},
    "pct_proveedores": {"txt": "Proveedores / (proveedores + bancos + patrimonio)", "valor": 0.75, "sentido": "<=", "unidad": "pct"},
    "apalancamiento": {"txt": "(Proveedores + bancos) / patrimonio", "valor": 4.5, "sentido": "<=", "unidad": "x"},
    "uso_linea": {"txt": "Deuda bancaria / línea comprometida", "valor": 0.85, "sentido": "<=", "unidad": "pct"},
    "estructura_venta": {"txt": "Estructura / venta (12 meses)", "valor": 0.11, "sentido": "<=", "unidad": "pct"},
}


def ejercicio(ym: str) -> int:
    a, m = int(ym[:4]), int(ym[5:7])
    return a + 1 if m >= 7 else a


def meses_ej(ej: int) -> list[str]:
    return [f"{ej - 1}-{m:02d}" for m in range(7, 13)] + [f"{ej}-{m:02d}" for m in range(1, 7)]
