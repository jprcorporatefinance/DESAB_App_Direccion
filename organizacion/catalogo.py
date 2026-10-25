"""Contenido del módulo Organización: escala jerárquica, matriz de autorizaciones, perfiles de la plataforma, manual de puestos,
procedimientos, gobierno corporativo y paquetes del presupuesto integral.

Es una PROPUESTA de JPR Consulting para que la apruebe el Directorio. Todo lo que tiene montos o porcentajes se puede cambiar
desde la pantalla (Organización → Autorizaciones → Editar) sin tocar este archivo; lo editado queda en datos/organizacion.sqlite
con quién y cuándo lo cambió.
"""
from __future__ import annotations

import re
import unicodedata


def norm(s: str) -> str:
    return unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower().strip()


# ===================================================================================== escala jerárquica
NIVELES = {
    1: {"nombre": "Directorio", "txt": "Órgano colegiado. Fija estrategia, apetito de riesgo, presupuesto y objetivos; aprueba lo que excede a cada Director."},
    2: {"nombre": "Director de área", "txt": "Responde por el EVA de su división. Aprueba dentro de su presupuesto y de su escala."},
    3: {"nombre": "Gerente", "txt": "Responde por el resultado y los procesos de su gerencia. Propone el presupuesto de su área y lo ejecuta."},
    4: {"nombre": "Responsable / Líder / Supervisor", "txt": "Conduce un equipo o una plaza. Primer nivel de aprobación y de control por oposición."},
    5: {"nombre": "Ejecutivo / Comercial / Planificador", "txt": "Ejecuta con autonomía dentro de políticas, precios y límites dados. Propone excepciones."},
    6: {"nombre": "Asistente / Operario", "txt": "Ejecuta procedimientos. Registra en el sistema en el momento. No aprueba excepciones."},
}

_REGLAS_NIVEL = [
    (r"^director", 2), (r"^gerente", 3),
    (r"^(responsable|lider|líder|supervisor|coordinador|coach)", 4),
    (r"^(ejecutiv|comercial|rtac|planificador|adm |adm de|gestion|gestión|logistica de granos)", 5),
]


def nivel_de(puesto: str) -> int:
    p = norm(puesto)
    for rx, n in _REGLAS_NIVEL:
        if re.search(norm(rx), p):
            return n
    return 6


# Peso relativo por nivel para estimar la remuneración cuando todavía no hay liquidación cargada (ver remuneraciones.py)
PESO_NIVEL = {2: 3.0, 3: 2.2, 4: 1.45, 5: 1.1, 6: 0.9}
PESO_PUESTO = {"maestranza": 0.6, "rtac": 1.15, "chofer de combustible": 1.0, "operario de deposito": 0.9}


def convenio_de(puesto: str, nivel: int) -> str:
    p = norm(puesto)
    if nivel <= 3 or p.startswith(("rtac", "coordinador tecnico", "coach")):
        return "Fuera de convenio"
    if "chofer" in p:
        return "Camioneros CCT 40/89"
    return "Comercio CCT 130/75"


# ===================================================================================== perfiles de la plataforma
# Perfiles nuevos que agrega este módulo a acceso/ (los existentes se completan con «organizacion» en sólo lectura).
PERFILES_NUEVOS = {
    "TES": ("Tesorería", {"tesoreria": "C", "bancos": "C", "reporting": "L", "explorador": "L", "direccion": "L"}),
    "LOG": ("Logística y depósitos", {"costo": "L", "analisis": "L", "presupuesto": "L", "explorador": "L"}),
    "MKT": ("Marketing", {"clientes": "L", "analisis": "L", "presupuesto": "L", "informes": "L"}),
    "ENE": ("Energía (combustibles)", {"clientes": "L", "cotizador": "C", "analisis": "L", "presupuesto": "L"}),
    "CPR": ("Compras", {"costo": "C", "analisis": "L", "presupuesto": "L", "clientes": "L", "explorador": "L"}),
    "RRH": ("Recursos Humanos", {"organizacion": "C", "remuneraciones": "C", "informes": "L", "presupuesto": "L"}),
    "OPE": ("Operativo (sólo su puesto)", {}),
}
# Qué perfil de la plataforma corresponde a cada puesto (la primera regla que coincide)
PERFIL_POR_PUESTO = [
    (r"^director", "DIR"), (r"^operario|^chofer|^auxiliar|maestranza|plantero", "OPE"),
    (r"gerente de administracion", "AYF"), (r"tesoreria", "TES"), (r"contab|contable", "CON"),
    (r"servicios financieros|cuentas corrientes|sgr", "CYC"), (r"gerente comercial|lider comercial|coach", "COM"),
    (r"^rtac|coordinador tecnico", "VEN"), (r"granos", "GRA"), (r"compras|proveedores", "CPR"),
    (r"logistica|deposito|distribucion|infraestructura", "LOG"), (r"marketing|desat", "MKT"),
    (r"energia|combustible", "ENE"), (r"rrhh|recursos humanos", "RRH"), (r"tic", "SIS"),
]


def perfil_de(puesto: str) -> str:
    p = norm(puesto)
    for rx, pf in PERFIL_POR_PUESTO:
        if re.search(rx, p):
            return pf
    return "OPE"


# Qué ve cada nivel en el módulo Organización (además de lo que diga su perfil)
ALCANCE_NIVEL = {
    1: "Todo: organigrama, remuneraciones y costo laboral de toda la empresa, todos los paquetes del presupuesto.",
    2: "Su división completa: personas, costo laboral (si el Directorio le habilita «Remuneraciones») y paquetes de sus gerencias.",
    3: "Su gerencia: equipo, puestos, objetivos y paquetes del presupuesto que carga y aprueba.",
    4: "Su equipo y su paquete del presupuesto.",
    5: "Su puesto, sus objetivos, sus autorizaciones y los datos del presupuesto que aporta.",
    6: "Su puesto, sus objetivos y sus procedimientos.",
}


# ===================================================================================== matriz de autorizaciones (USD salvo que diga otra cosa)
# n5..n2 = monto máximo que aprueba cada nivel; arriba del Director decide el Directorio (o el comité que se indica).
# None = ese nivel no aprueba. Los montos son una propuesta: se calibran contra el volumen real (OC media, ticket medio).
DOA = [
    {"id": "oc_mercaderia", "grupo": "Compras", "concepto": "Orden de compra de mercadería dentro del plan de compras aprobado", "unidad": "USD por OC",
     "n5": None, "n4": 25_000, "n3": 250_000, "n2": 1_000_000, "arriba": "Directorio", "quien": "Compras (Gerente de Compras / Director de Compras y Granos)",
     "regla": "Fuera del plan de compras se necesita el nivel siguiente. Quien negocia no da de alta al proveedor ni libera el pago."},
    {"id": "gastos", "grupo": "Compras", "concepto": "Compra de bienes y servicios de gasto (no mercadería)", "unidad": "USD por compra",
     "n5": 500, "n4": 2_000, "n3": 10_000, "n2": 50_000, "arriba": "Directorio", "quien": "Responsable del centro de costo que tiene la partida",
     "regla": "Sólo contra partida presupuestada. Sin partida: el Director y aviso a Administración y Finanzas."},
    {"id": "capex", "grupo": "Compras", "concepto": "Inversión en bienes de uso (presupuestada)", "unidad": "USD por proyecto",
     "n5": None, "n4": None, "n3": 5_000, "n2": 50_000, "arriba": "Directorio", "quien": "Director del área + Administración y Finanzas",
     "regla": "Toda inversión no presupuestada va al Directorio con su VAN/EVA, cualquiera sea el monto."},
    {"id": "pagos", "grupo": "Tesorería", "concepto": "Liberación de pagos en banca electrónica (firma conjunta)", "unidad": "USD por lote",
     "n5": None, "n4": 50_000, "n3": 500_000, "n2": 2_000_000, "arriba": "Dos Directores", "quien": "Tesorería prepara; aprueban dos firmas",
     "regla": "Siempre dos firmas: quien prepara el lote nunca lo aprueba. Proveedor nuevo o CBU cambiado: control previo de Tesorería."},
    {"id": "financiamiento", "grupo": "Tesorería", "concepto": "Toma de deuda bancaria dentro de la línea aprobada / colocaciones", "unidad": "USD",
     "n5": None, "n4": 200_000, "n3": 1_000_000, "n2": 8_100_000, "arriba": "Directorio (líneas nuevas y garantías)", "quien": "Tesorería → Gerente AyF → Director AyF",
     "regla": "El Responsable de Tesorería sólo coloca excedentes a 30 días o menos. Garantías, avales y líneas nuevas: Directorio."},
    {"id": "descuento", "grupo": "Comercial", "concepto": "Descuento sobre precio de lista", "unidad": "puntos de margen",
     "n5": 0, "n4": 1.5, "n3": 3, "n2": 5, "arriba": "Comité Comercial", "quien": "Cotizador de la plataforma (piso de precio)",
     "regla": "Nunca por debajo del piso de precio del cotizador sin aprobación del Comité Comercial (Director + Gerente AyF)."},
    {"id": "credito", "grupo": "Créditos", "concepto": "Límite de crédito por cliente", "unidad": "USD",
     "n5": None, "n4": 50_000, "n3": 250_000, "n2": 1_000_000, "arriba": "Directorio", "quien": "Ejecutiva de cuentas propone; aprueba Créditos (no Comercial)",
     "regla": "Lo propone el área comercial con la ficha del cliente y Nosis; lo aprueba Servicios Financieros. Arriba de 250 mil: Comité de Crédito."},
    {"id": "plazo", "grupo": "Créditos", "concepto": "Plazo de pago excepcional sobre la condición estándar", "unidad": "días adicionales",
     "n5": 0, "n4": 15, "n3": 30, "n2": 60, "arriba": "Comité de Crédito", "quien": "Líder / Gerente comercial con visto de Créditos",
     "regla": "Cada día adicional lleva el interés de la política (cálculo automático en la plataforma)."},
    {"id": "nc_clientes", "grupo": "Créditos", "concepto": "Notas de crédito y bonificaciones a clientes", "unidad": "USD por comprobante",
     "n5": None, "n4": 1_000, "n3": 10_000, "n2": 50_000, "arriba": "Directorio", "quien": "Gerente comercial de la región",
     "regla": "Toda nota de crédito lleva motivo codificado. Las anulaciones se informan en el cierre del mes."},
    {"id": "incobrables", "grupo": "Créditos", "concepto": "Pase a gestión judicial o castigo de incobrables", "unidad": "USD por cliente",
     "n5": None, "n4": None, "n3": 10_000, "n2": 50_000, "arriba": "Directorio", "quien": "Responsable SFC propone",
     "regla": "Contabilidad registra la previsión con el informe de Legales."},
    {"id": "granos_posicion", "grupo": "Granos", "concepto": "Posición abierta neta de granos con precio (sin calzar)", "unidad": "toneladas",
     "n5": 0, "n4": 0, "n3": 2_000, "n2": 10_000, "arriba": "Comité de Riesgo", "quien": "Gerente de Granos",
     "regla": "La operación comercial tiene que quedar calzada en el día. Coberturas con futuros u opciones: propone Granos, aprueba el Director."},
    {"id": "canje", "grupo": "Granos", "concepto": "Operación de canje (insumo por grano)", "unidad": "USD por operación",
     "n5": None, "n4": 20_000, "n3": 100_000, "n2": 500_000, "arriba": "Comité de Riesgo", "quien": "Gerente comercial + Gerente de Granos (conjunto)",
     "regla": "Si se pacta en kilos fijos se cubre con futuro el mismo día (ver informe de granos)."},
    {"id": "stock", "grupo": "Logística", "concepto": "Ajuste de stock (diferencias de inventario)", "unidad": "USD por ajuste",
     "n5": None, "n4": 500, "n3": 2_000, "n2": 10_000, "arriba": "Directorio", "quien": "Responsable de depósito propone; aprueba Logística; registra Contabilidad",
     "regla": "Quien cuenta no ajusta. Todo ajuste negativo lleva motivo y se informa en el cierre."},
    {"id": "asientos", "grupo": "Contabilidad", "concepto": "Asientos manuales", "unidad": "USD por asiento",
     "n5": None, "n4": 10_000, "n3": 100_000, "n2": 1_000_000, "arriba": "Directorio", "quien": "Contabilidad carga; aprueba otra persona",
     "regla": "Ningún asiento manual lo aprueba quien lo cargó."},
    {"id": "personal_alta", "grupo": "Personas", "concepto": "Incorporaciones dentro de la dotación presupuestada", "unidad": "puestos",
     "n5": None, "n4": None, "n3": 0, "n2": 99, "arriba": "Directorio (fuera de presupuesto)", "quien": "Gerente propone, Director aprueba, RRHH ejecuta",
     "regla": "Fuera de la dotación aprobada en el presupuesto decide el Directorio."},
    {"id": "personal_aumento", "grupo": "Personas", "concepto": "Aumento individual fuera de la paritaria", "unidad": "% del sueldo",
     "n5": None, "n4": None, "n3": 0, "n2": 10, "arriba": "Directorio", "quien": "Director con informe de RRHH",
     "regla": "Se resuelve dos veces por año, con la evaluación de objetivos del puesto."},
    {"id": "personal_baja", "grupo": "Personas", "concepto": "Desvinculación y acuerdos", "unidad": "sueldos de indemnización",
     "n5": None, "n4": None, "n3": None, "n2": 10, "arriba": "Directorio", "quien": "Director + RRHH + Legales",
     "regla": "Acuerdos que superan 10 sueldos o con riesgo de juicio: Directorio."},
    {"id": "maestros", "grupo": "Sistemas y datos", "concepto": "Alta o cambio de clientes, proveedores, listas de precios y costos", "unidad": "regla",
     "n5": None, "n4": None, "n3": None, "n2": None, "arriba": "—", "quien": "Carga una persona, aprueba otra (cuatro ojos)",
     "regla": "Proveedor: Compras carga, Tesorería valida CBU. Precios: Compras/Marketing propone, Director aprueba. Costos: no se editan después de facturar."},
    {"id": "accesos", "grupo": "Sistemas y datos", "concepto": "Usuarios y perfiles de la plataforma y del ERP", "unidad": "regla",
     "n5": None, "n4": None, "n3": None, "n2": None, "arriba": "Directorio (perfil Dirección)", "quien": "TIC ejecuta con el pedido del Director del área",
     "regla": "Revisión semestral de accesos. Al egreso, la baja es el mismo día."},
]
NIVEL_COL = {"n5": 5, "n4": 4, "n3": 3, "n2": 2}


# ===================================================================================== gobierno corporativo
GOBIERNO = {
    "principios": [
        "Separar la propiedad de la gestión: la familia propietaria decide en el Directorio y en la Asamblea; la gestión decide con la escala de autorizaciones.",
        "Una sola cifra: lo que se presupuesta, se registra y se informa sale de la misma base (ERP + plataforma) y se concilia con la contabilidad.",
        "Cuatro ojos: quien carga no aprueba, quien compra no paga, quien cuenta no ajusta, quien vende no da el crédito.",
        "Decidir por valor: toda propuesta relevante se mide por su efecto en el EVA (ROIC contra WACC) y en el riesgo de caja.",
        "Responsabilidad con nombre: cada número del presupuesto y cada indicador tiene un responsable de esta estructura.",
        "Conflictos de interés declarados: operaciones con partes relacionadas, familiares o empresas vinculadas se informan y las aprueba el Directorio.",
    ],
    "organos": [
        {"organo": "Asamblea de accionistas", "integrantes": "Accionistas", "frecuencia": "Anual (ordinaria) y cuando se convoque",
         "decide": "Estados contables, distribución de resultados, honorarios de directores, designación del Directorio, protocolo familiar."},
        {"organo": "Directorio", "integrantes": "Directores (los cuatro Directores de área)", "frecuencia": "Mensual (día 25, con el cierre)",
         "decide": "Estrategia, presupuesto integral y objetivos, apetito de riesgo, estructura y dotación, inversiones y financiamiento fuera de escala, partes relacionadas."},
        {"organo": "Comité de Dirección", "integrantes": "Directores + Gerente de Administración y Finanzas", "frecuencia": "Semanal (lunes)",
         "decide": "Seguimiento del mes: ventas, margen, caja de 4 semanas, cobranzas, posición de granos, excepciones de la semana."},
        {"organo": "Comité de Crédito", "integrantes": "Director AyF, Director Comercial, Responsable SFC", "frecuencia": "Semanal",
         "decide": "Límites de crédito > 250 mil USD, plazos excepcionales > 60 días, refinanciaciones, pases a judicial."},
        {"organo": "Comité de Riesgo (granos y financiero)", "integrantes": "Director de Compras y Granos, Director AyF, Gerente de Granos, Responsable de Tesorería", "frecuencia": "Semanal y en cosecha diario",
         "decide": "Posición abierta, coberturas, canje en kilos, dólar futuro, uso de la línea bancaria."},
        {"organo": "Comité Comercial y de Precios", "integrantes": "Director de Marketing, Logística y Comercialización, Gerentes comerciales, Gerente de Compras, Gerente de Marketing", "frecuencia": "Quincenal",
         "decide": "Listas y pisos de precio, descuentos fuera de escala, campañas, mix y surtido."},
        {"organo": "Comité de Presupuesto y Control", "integrantes": "Gerente AyF (coordina), Directores, RRHH", "frecuencia": "Mensual + ciclo anual",
         "decide": "Supuestos, consolidación, control contra lo real, re-pronóstico trimestral."},
    ],
    "calendario": [
        ("Lunes", "Comité de Dirección: tablero de la semana (plataforma → Dirección)."),
        ("Día 5 hábil", "Cierre de ventas, cobranzas, stock y granos del mes anterior."),
        ("Día 15", "Cierre contable provisorio (meta: bajar del día 21 actual al 10 en 6 meses)."),
        ("Día 20", "Control del presupuesto: cada Gerente explica sus desvíos en la plataforma."),
        ("Día 25", "Directorio: informe mensual, decisiones pendientes y semáforos."),
        ("Trimestral", "Re-pronóstico del año y revisión de objetivos de cada puesto."),
        ("Semestral", "Evaluación de desempeño y revisión de accesos y autorizaciones."),
    ],
}


# ===================================================================================== procedimientos
PROCEDIMIENTOS = [
    {"id": "P01", "nombre": "Venta, cotización y facturación", "dueno": "Director de Marketing, Logística y Comercialización",
     "objetivo": "Vender con margen y con crédito aprobado, al precio de la política.",
     "pasos": [("RTAC", "Arma la cotización en el cotizador de la plataforma (precio de lista, piso y condición)."),
               ("Líder / Gerente comercial", "Aprueba descuentos o plazos dentro de su escala; fuera de escala, Comité Comercial."),
               ("Ejecutiva de cuentas corrientes", "Verifica límite y saldo del cliente; si excede, pide aprobación a Créditos."),
               ("Administración de la plaza", "Factura desde la cotización aprobada (sin reescribir precios)."),
               ("Logística", "Entrega contra remito; el remito conformado vuelve en 48 h.")],
     "controles": ["Precio facturado = precio cotizado", "Venta bajo piso de precio sólo con aprobación registrada", "Remitos sin factura a 7 días"],
     "kpis": ["Margen bruto por plaza", "% de ventas bajo piso", "Días de remito a factura"]},
    {"id": "P02", "nombre": "Crédito y cobranzas", "dueno": "Director de Administración y Finanzas",
     "objetivo": "Cobrar en término y que el capital de trabajo en clientes no destruya valor.",
     "pasos": [("Ejecutiva de cuentas corrientes", "Arma la carpeta de crédito (ficha, Nosis, garantías, SGR)."),
               ("Responsable SFC / Comité de Crédito", "Aprueba el límite según la escala."),
               ("Ejecutiva de cuentas corrientes", "Gestiona la cartera por vencimiento: aviso a 7 días, reclamo a 1, 15 y 30 días."),
               ("Tesorería", "Registra cobros y e-cheqs el mismo día; aplica recibos automáticamente."),
               ("Responsable SFC", "Propone refinanciaciones e incobrables al Comité de Crédito.")],
     "controles": ["Ventas a clientes sobre su límite", "Mora > 30 días por cliente y vendedor", "Notas de débito por interés emitidas automáticamente"],
     "kpis": ["Días de cobro", "Mora > 30 días / cartera", "Incobrabilidad"]},
    {"id": "P03", "nombre": "Compras y abastecimiento", "dueno": "Director de Compras y Granos",
     "objetivo": "Comprar lo planificado al mejor costo total (precio, plazo, bonificación) sin sobrestock.",
     "pasos": [("Planificador de la distribución", "Calcula necesidades por depósito con la venta presupuestada y el stock."),
               ("Gestión operativa de compras", "Emite la orden de compra contra el plan."),
               ("Gerente de Compras", "Negocia con laboratorios y aprueba la OC según escala."),
               ("Responsable de depósito", "Recibe y registra la recepción contra la OC (control a tres vías)."),
               ("Administración de proveedores", "Registra la factura (ARCA Mis Comprobantes) y la deja lista para pago.")],
     "controles": ["Factura = OC = recepción", "Bonificaciones de proveedores devengadas y cobradas", "Proveedor nuevo con CBU validado por Tesorería"],
     "kpis": ["Días de inventario", "Bonificación obtenida / compras", "Días de pago a proveedores"]},
    {"id": "P04", "nombre": "Depósitos, stock y distribución", "dueno": "Gerente de Logística",
     "objetivo": "Tener el producto en la plaza correcta, con inventario confiable y costo logístico bajo.",
     "pasos": [("Operario de depósito", "Prepara y despacha con remito; registra en el momento."),
               ("Responsable de depósito", "Conteo cíclico semanal (ABC) y propuesta de ajustes con motivo."),
               ("Planificador de la distribución", "Programa entregas y transferencias entre depósitos."),
               ("Gerente de Logística", "Aprueba ajustes según escala y controla el costo por tonelada despachada.")],
     "controles": ["Ajustes de stock por depósito y motivo", "Exactitud de inventario en el conteo cíclico", "Transferencias en tránsito > 72 h"],
     "kpis": ["Exactitud de inventario", "Costo logístico / venta", "Entregas en término"]},
    {"id": "P05", "nombre": "Granos: originación, compra, logística y liquidación", "dueno": "Director de Compras y Granos",
     "objetivo": "Originar granos con margen y sin posición abierta fuera de la escala.",
     "pasos": [("Comercial de granos", "Cierra la compra o el canje con el productor y la venta al exportador en el día."),
               ("Adm de la compra de granos", "Registra contrato, fijación y liquidación primaria (servicios web de ARCA)."),
               ("Logística de granos", "Programa camiones, cupos y descargas; controla calidad y mermas."),
               ("Gerente de Granos", "Controla la posición diaria y propone coberturas al Comité de Riesgo.")],
     "controles": ["Posición abierta neta diaria contra la escala", "Contratos sin fijar vencidos", "Liquidaciones sin certificado"],
     "kpis": ["Resultado por tonelada", "Toneladas originadas", "Desvío de calce compra-venta"]},
    {"id": "P06", "nombre": "Combustibles", "dueno": "Gerente de Energía",
     "objetivo": "Vender combustibles e insumos con margen, entregas seguras y cobranza en término.",
     "pasos": [("Comercial de combustible", "Toma el pedido con precio de lista y condición."),
               ("Planificador de combustible", "Programa la ruta y la carga."),
               ("Chofer de combustible", "Entrega con remito y control de volumen; reporta incidentes."),
               ("Gerente de Energía", "Controla margen por m³, mermas y seguridad.")],
     "controles": ["Mermas por camión", "Entregas sin remito", "Mantenimiento y habilitaciones de la flota al día"],
     "kpis": ["m³ vendidos", "Margen por m³", "Incidentes de seguridad"]},
    {"id": "P07", "nombre": "Tesorería, bancos y pagos", "dueno": "Director de Administración y Finanzas",
     "objetivo": "Tener la caja necesaria cada día al menor costo y sin riesgo operativo.",
     "pasos": [("Asistente de tesorería", "Importa extractos (Interbanking) y concilia en la plataforma."),
               ("Responsable de Tesorería", "Arma la propuesta de pagos por vencimiento y el planificador de caja de 4 semanas."),
               ("Gerente / Director AyF", "Aprueban el lote con firma conjunta según escala."),
               ("Responsable de Tesorería", "Coloca excedentes o usa la línea según el plan financiero.")],
     "controles": ["Conciliación bancaria diaria", "Pagos a CBU no validado", "Caja contra caja mínima"],
     "kpis": ["Caja mínima cumplida", "Costo financiero", "Días de conciliación pendiente"]},
    {"id": "P08", "nombre": "Cierre contable, impuestos y reporting", "dueno": "Gerente de Administración y Finanzas",
     "objetivo": "Cerrar el mes al día 10 con información conciliada y publicada en la plataforma.",
     "pasos": [("Asistente contable impositivo", "Liquida impuestos y carga asientos recurrentes generados por la plataforma."),
               ("Responsable de Contabilidad", "Concilia cuentas, revisa asientos manuales de terceros y cierra."),
               ("Gerente AyF", "Revisa el informe mensual y los desvíos contra el presupuesto."),
               ("Directorio", "Recibe el informe el día 25.")],
     "controles": ["Lista de control del cierre con semáforo", "Asientos manuales aprobados por otra persona", "Diferencias de balance"],
     "kpis": ["Día de cierre", "Asientos manuales", "Ajustes posteriores al cierre"]},
    {"id": "P09", "nombre": "Presupuesto integral y control", "dueno": "Gerente de Administración y Finanzas",
     "objetivo": "Un presupuesto por entidad, construido por quien lo ejecuta, aprobado por el Directorio y controlado todos los meses.",
     "pasos": [("Directorio", "Fija lineamientos: supuestos macro, objetivos de EVA, caja mínima y apetito de riesgo."),
               ("Cada responsable", "Carga su paquete (Organización → Presupuesto integral)."),
               ("Gerente AyF", "Consolida en el motor de presupuesto y optimiza por EVA."),
               ("Directores", "Revisan y aprueban su división."),
               ("Directorio", "Aprueba la versión final; desde ahí se controla mes a mes.")],
     "controles": ["Paquetes cargados a término", "Supuestos sin fuente", "Desvíos > 5 % sin explicación"],
     "kpis": ["Cumplimiento del calendario", "Desvío de venta y de estructura", "Precisión del re-pronóstico"]},
    {"id": "P10", "nombre": "Gestión de personas", "dueno": "Director de TIC y Recursos Humanos",
     "objetivo": "Tener la dotación justa, con puestos definidos, objetivos medibles y costo conocido.",
     "pasos": [("Gerente del área", "Pide la incorporación dentro de la dotación presupuestada."),
               ("RRHH", "Selecciona, da el alta en el organigrama de la plataforma y gestiona el legajo."),
               ("RRHH", "Liquida sueldos y carga la liquidación en la plataforma (costo real por persona)."),
               ("Jefe directo", "Evalúa objetivos dos veces por año."),
               ("TIC", "Da de alta y de baja los accesos el mismo día.")],
     "controles": ["Dotación real contra presupuestada", "Personas sin puesto definido", "Accesos de personas dadas de baja"],
     "kpis": ["Costo laboral / margen bruto", "Rotación", "Evaluaciones completas"]},
    {"id": "P11", "nombre": "Sistemas, seguridad de la información y accesos", "dueno": "Gerente de TIC",
     "objetivo": "Que cada persona vea y haga sólo lo que su puesto requiere, con datos respaldados.",
     "pasos": [("Director del área", "Pide el acceso según el perfil del puesto."),
               ("Gerente de TIC", "Crea el usuario en la plataforma y el ERP; registra el pedido."),
               ("Gerente de TIC", "Respaldo diario y prueba de recuperación trimestral."),
               ("Directorio", "Revisa los accesos semestralmente.")],
     "controles": ["Usuarios genéricos", "Perfiles fuera de su puesto", "Respaldo probado"],
     "kpis": ["Altas y bajas en el día", "Incidentes", "Disponibilidad"]},
    {"id": "P12", "nombre": "Marketing, información comercial y DESAT", "dueno": "Gerente de Marketing",
     "objetivo": "Generar demanda medible y dar información comercial para decidir.",
     "pasos": [("Asistentes de marketing", "Mantienen la información de clientes, campañas y redes."),
               ("Responsable de DESAT", "Programa servicios técnicos y ensayos con los RTAC."),
               ("Gerente de Marketing", "Mide el retorno de cada acción contra el margen generado.")],
     "controles": ["Acciones sin presupuesto", "Retorno por campaña"],
     "kpis": ["Margen de clientes nuevos", "Costo de marketing / venta", "Participación en clientes objetivo"]},
]


# ===================================================================================== manual de puestos
# Derechos y obligaciones comunes por nivel (se suman a los propios de cada puesto)
COMUN = {
    "derechos": ["Recibir la definición de su puesto, sus objetivos y su escala de autorizaciones por escrito.",
                 "Acceder a la información de la plataforma que su puesto necesita.",
                 "Capacitación para las herramientas y procedimientos de su puesto.",
                 "Evaluación objetiva de su desempeño dos veces por año, contra objetivos medibles."],
    "obligaciones": ["Registrar cada operación en el sistema en el momento en que ocurre.",
                     "Cumplir los procedimientos y la escala de autorizaciones; las excepciones se piden, no se hacen.",
                     "Proteger la información de clientes, precios y personas; no compartir usuario ni clave.",
                     "Declarar conflictos de interés."],
}
POR_NIVEL = {
    2: {"derechos": ["Aprobar dentro de su escala sin consulta previa.", "Proponer estructura, dotación y objetivos de su división."],
        "obligaciones": ["Responder por el EVA y el presupuesto de su división ante el Directorio.", "Presentar sus desvíos en el Directorio mensual.",
                         "Asegurar reemplazo para cada puesto clave de su división."]},
    3: {"derechos": ["Aprobar dentro de su escala.", "Participar en la selección de su equipo.", "Ver el costo laboral de su gerencia (si el Directorio lo habilita)."],
        "obligaciones": ["Cargar el paquete presupuestario de su gerencia en término.", "Explicar los desvíos de su gerencia antes del día 20.",
                         "Evaluar a su equipo y mantener actualizados sus puestos."]},
    4: {"derechos": ["Aprobar dentro de su escala.", "Organizar el trabajo de su equipo."],
        "obligaciones": ["Controlar por oposición lo que carga su equipo.", "Aportar los datos de su sector al presupuesto."]},
    5: {"derechos": ["Operar con autonomía dentro de precios, políticas y límites."], "obligaciones": ["Proponer las excepciones con fundamento y registro."]},
    6: {"derechos": [], "obligaciones": ["Informar a su responsable cualquier diferencia o incidente en el día."]},
}

# Paquetes del presupuesto integral (qué aporta cada responsable). destino = dónde entra en el motor de presupuesto.
PAQUETES = {
    "lineamientos": {"nombre": "Lineamientos y aprobación", "nivel": 1, "semana": 1, "destino": "finanzas, apetito de riesgo",
                     "datos": [("Supuestos macro: tipo de cambio, inflación, tasa", "mensual", "Directorio con AyF"), ("Objetivo de EVA y ROIC por división", "anual", "Directorio"),
                               ("Caja mínima y línea comprometida", "anual", "Directorio"), ("Apetito de riesgo (P10 de EVA, deuda P90)", "anual", "Directorio"),
                               ("Política de dividendos e inversiones mayores", "anual", "Directorio")]},
    "ventas_region": {"nombre": "Ventas y margen de la región", "nivel": 3, "semana": 2, "destino": "negocios[plaza].rubros, estacionalidad",
                      "datos": [("Venta por plaza y rubro (fito, fertilizantes, semillas, varios)", "mensual, USD", "historia de la plataforma + cartera"), ("Margen bruto objetivo por rubro", "% por rubro", "lista y piso de precio"),
                                ("Clientes nuevos y perdidos", "lista", "cartera del cotizador"), ("Días de cobro por plaza", "días", "Créditos"),
                                ("Dotación comercial y gastos de la plaza (vehículos, viáticos, honorarios)", "mensual", "centro de costo")]},
    "ventas_plaza": {"nombre": "Venta de la plaza por cliente y rubro", "nivel": 4, "semana": 2, "destino": "insumo del paquete de la región",
                     "datos": [("Venta por cliente principal y rubro", "campaña", "cartera"), ("Canje esperado en toneladas", "campaña", "RTAC"), ("Necesidad de stock en la plaza", "mensual", "planificador")]},
    "ventas_rtac": {"nombre": "Pronóstico de la cartera del RTAC", "nivel": 5, "semana": 2, "destino": "insumo del paquete de la plaza",
                    "datos": [("Venta esperada por cliente y rubro", "campaña", "cotizador y ficha del cliente"), ("Hectáreas y paquete tecnológico por cliente", "campaña", "visitas")]},
    "energia": {"nombre": "Combustibles", "nivel": 3, "semana": 2, "destino": "negocios[Combustibles]",
                "datos": [("Volumen por producto", "m³ por mes", "historia"), ("Margen por m³", "USD", "precio de compra"), ("Flota, choferes y mantenimiento", "mensual", "Energía"), ("Inversiones en tanques y camiones", "proyecto", "Energía")]},
    "granos": {"nombre": "Granos y canje", "nivel": 3, "semana": 2, "destino": "negocios[Granos]",
               "datos": [("Toneladas a originar por cereal", "cosecha", "Granos"), ("Resultado por tonelada", "USD/t", "historia"), ("Canje esperado y su cobertura", "t y USD", "Comercial + Granos"),
                         ("Costo de logística de granos", "USD/t", "Logística de granos"), ("Posición máxima y coberturas", "t", "Comité de Riesgo")]},
    "compras": {"nombre": "Compras, proveedores e inventario", "nivel": 3, "semana": 3, "destino": "bonif_pct_fs, bonif_calendario, capital_trabajo",
                "datos": [("Plan de compras por rubro y proveedor", "mensual, USD", "venta presupuestada"), ("Bonificaciones y rappels por proveedor", "% y calendario", "acuerdos"),
                          ("Días de pago a proveedores", "días", "acuerdos"), ("Días de inventario objetivo por rubro", "días", "Logística"), ("Precio de lista y variación esperada", "%", "laboratorios")]},
    "logistica": {"nombre": "Logística y depósitos", "nivel": 3, "semana": 3, "destino": "estructura[Logística, depósitos, Planta CPyD]",
                  "datos": [("Costo por depósito (personal, alquileres, servicios)", "mensual", "centros de costo"), ("Fletes y transferencias", "USD/t", "historia"), ("Dotación por depósito", "personas", "RRHH"), ("Inversiones en depósitos y planta", "proyecto", "Logística")]},
    "deposito": {"nombre": "Necesidades del depósito", "nivel": 4, "semana": 3, "destino": "insumo del paquete de Logística",
                 "datos": [("Personal y horas extra de campaña", "mensual", "depósito"), ("Mantenimiento y equipos", "mensual", "depósito")]},
    "marketing": {"nombre": "Plan de marketing y DESAT", "nivel": 3, "semana": 3, "destino": "estructura[Marketing; Calidad, DESAT]",
                  "datos": [("Acciones y eventos con su retorno esperado", "mensual, USD", "plan"), ("Capacitación comercial", "mensual", "Coach"), ("Servicios DESAT e ingresos", "mensual", "DESAT")]},
    "creditos": {"nombre": "Créditos y cobranzas", "nivel": 4, "semana": 3, "destino": "negocios[*].dias_cobro, perfil_cobro, intereses_clientes_pct",
                 "datos": [("Días de cobro por plaza y rubro", "días", "cartera"), ("Incobrabilidad esperada", "% de la venta", "historia"), ("Intereses a clientes", "% de la venta", "política"), ("Uso de SGR y descuento de documentos", "USD", "SFC")]},
    "tesoreria": {"nombre": "Financiamiento y caja", "nivel": 4, "semana": 4, "destino": "finanzas",
                  "datos": [("Líneas bancarias y tasas", "por banco", "bancos"), ("Calendario de vencimientos de deuda", "mensual", "Tesorería"), ("Colocaciones y tasa", "%", "mercado")]},
    "contabilidad": {"nombre": "Base real, impuestos y amortizaciones", "nivel": 4, "semana": 1, "destino": "apertura, bienes_uso, impuestos",
                     "datos": [("Cierre real del último mes (base)", "balance", "ERP"), ("Amortizaciones e inversiones en curso", "mensual", "bienes de uso"), ("Impuesto a las ganancias y anticipos", "mensual", "liquidación"), ("Ingresos brutos y débitos bancarios", "% de la venta", "historia")]},
    "rrhh": {"nombre": "Dotación y costo laboral", "nivel": 2, "semana": 2, "destino": "estructura[*].dotacion (personas × costo por persona)",
             "datos": [("Dotación por entidad y puesto (desde el organigrama)", "personas", "Organización"), ("Costo laboral por persona (desde la liquidación)", "USD/mes", "Remuneraciones"),
                       ("Paritarias y aumentos por convenio", "% y mes", "CCT"), ("SAC, vacaciones, indemnizaciones previstas", "mensual", "RRHH"), ("Capacitación y búsquedas", "mensual", "RRHH")]},
    "tic": {"nombre": "Sistemas y tecnología", "nivel": 3, "semana": 3, "destino": "estructura[TIC y RRHH], bienes_uso",
            "datos": [("Licencias y servicios", "mensual, USD", "contratos"), ("Proyectos e inversiones de tecnología", "proyecto", "TIC")]},
    "consolidacion": {"nombre": "Consolidación, estados proyectados y optimización", "nivel": 3, "semana": 4, "destino": "versión del presupuesto",
                      "datos": [("Consolidar paquetes en una versión", "versión", "motor de presupuesto"), ("Estados de resultados, situación patrimonial y flujo", "mensual", "motor"),
                                ("Optimización por EVA dentro del apetito de riesgo", "versión", "optimizador"), ("Informe para el Directorio", "documento", "plataforma")]},
    "aprobacion_div": {"nombre": "Revisión y aprobación de la división", "nivel": 2, "semana": 5, "destino": "estado de la versión",
                       "datos": [("Revisión de los paquetes de sus gerencias", "lista", "plataforma"), ("Compromiso de objetivos de la división", "EVA, venta, margen, estructura", "Directorio")]},
}
CALENDARIO_PPTO = [
    (1, "Lineamientos del Directorio y base real cerrada", "Directorio, Contabilidad"),
    (2, "Carga de ventas, granos, combustibles y dotación", "Gerentes comerciales, Líderes, RTAC, Granos, Energía, RRHH"),
    (3, "Carga de compras, logística, marketing, créditos y TIC", "Compras, Logística, Depósitos, Marketing, SFC, TIC"),
    (4, "Financiamiento, consolidación y optimización por EVA", "Tesorería, Gerente AyF"),
    (5, "Revisión y aprobación de cada división", "Directores"),
    (6, "Aprobación del presupuesto integral y objetivos de cada puesto", "Directorio"),
]


def _p(mision, funciones, objetivos, derechos=(), obligaciones=(), autoriza=(), paquetes=(), procs=()):
    return {"mision": mision, "funciones": list(funciones), "objetivos": [{"kpi": k, "meta": m, "frec": f} for k, m, f in objetivos],
            "derechos": list(derechos), "obligaciones": list(obligaciones), "autoriza": list(autoriza), "paquetes": list(paquetes), "procs": list(procs)}


PUESTOS = {
    # ------------------------------------------------------------------ Dirección
    "Director de Administración y Finanzas": _p(
        "Asegurar la solvencia, la liquidez y la información confiable de DESAB, y que cada decisión financiera cree valor (ROIC sobre WACC).",
        ["Conducir Administración y Finanzas: tesorería, créditos y cobranzas, contabilidad e impuestos.", "Proponer al Directorio la estructura de financiamiento, la caja mínima y el apetito de riesgo.",
         "Presidir el Comité de Crédito y participar del Comité de Riesgo.", "Patrocinar el presupuesto integral y el control mensual.", "Relación con bancos, SGR y auditores; gestión del JV con Corteva."],
        [("EVA de la empresa", "≥ objetivo del Directorio", "anual"), ("Caja mínima cumplida", "100 % de los meses", "mensual"), ("Días de cobro", "≤ objetivo del presupuesto", "mensual"),
         ("Día de cierre contable", "≤ día 10", "mensual"), ("Costo financiero neto / venta", "≤ presupuesto", "mensual")],
        autoriza=["pagos", "financiamiento", "credito", "incobrables", "asientos", "capex", "gastos"], paquetes=["lineamientos", "aprobacion_div"], procs=["P02", "P07", "P08", "P09"]),
    "Director de Compras y Granos": _p(
        "Abastecer a DESAB al mejor costo total y originar granos con margen y riesgo controlado.",
        ["Conducir Compras y Granos.", "Negociar los acuerdos anuales con laboratorios y proveedores estratégicos.", "Presidir el Comité de Riesgo de granos.", "Aprobar coberturas y canjes fuera de la escala de las gerencias."],
        [("Bonificación obtenida / compras", "≥ presupuesto", "trimestral"), ("Resultado de granos por tonelada", "≥ presupuesto", "mensual"), ("Posición abierta neta", "dentro de la escala", "diario"), ("Días de inventario", "≤ objetivo", "mensual")],
        autoriza=["oc_mercaderia", "granos_posicion", "canje", "gastos", "capex"], paquetes=["lineamientos", "aprobacion_div"], procs=["P03", "P05"]),
    "Director de Marketing, Logística y Comercialización": _p(
        "Hacer crecer la venta con margen en todas las plazas y entregarla con un costo logístico competitivo.",
        ["Conducir las tres regiones comerciales, Energía, Marketing y Logística.", "Fijar con el Comité Comercial las listas y pisos de precio.", "Asignar territorio, cartera y objetivos a cada región.", "Aprobar descuentos y plazos fuera de escala de las gerencias."],
        [("Margen bruto total", "≥ presupuesto", "mensual"), ("EVA por plaza", "positivo en todas las plazas en 2 años", "trimestral"), ("Costo logístico / venta", "≤ presupuesto", "mensual"), ("Venta bajo piso", "≤ 2 % de la venta", "mensual")],
        autoriza=["descuento", "plazo", "nc_clientes", "stock", "gastos", "capex"], paquetes=["lineamientos", "aprobacion_div"], procs=["P01", "P04", "P06", "P12"]),
    "Director de TIC y Recursos Humanos": _p(
        "Tener la organización, las personas y los sistemas que la estrategia necesita, con costo conocido y seguridad de la información.",
        ["Conducir RRHH y TIC.", "Proponer al Directorio estructura, dotación y política de remuneraciones.", "Aprobar perfiles de acceso y su revisión semestral.", "Patrocinar la plataforma de gestión y la automatización."],
        [("Costo laboral / margen bruto", "≤ presupuesto", "mensual"), ("Puestos con definición y objetivos", "100 %", "semestral"), ("Accesos revisados", "100 % semestral", "semestral"), ("Disponibilidad de sistemas", "≥ 99 %", "mensual")],
        autoriza=["personal_alta", "personal_aumento", "personal_baja", "accesos", "gastos", "capex"], paquetes=["lineamientos", "rrhh", "aprobacion_div"], procs=["P10", "P11"]),
    # ------------------------------------------------------------------ Administración y Finanzas
    "Gerente de Administración y Finanzas": _p(
        "Gestionar el día a día de tesorería, créditos, contabilidad e impuestos y coordinar el presupuesto integral.",
        ["Coordinar el ciclo del presupuesto integral y el control mensual.", "Aprobar pagos, asientos y límites de crédito según escala.", "Supervisar el cierre y el informe mensual al Directorio.", "Planificar la caja de 4 semanas con Tesorería."],
        [("Presupuesto aprobado en término", "100 % del calendario", "anual"), ("Día de cierre", "≤ 10", "mensual"), ("Precisión del planificador de caja a 4 semanas", "± 10 %", "semanal"), ("Mora > 30 días", "≤ objetivo", "mensual")],
        autoriza=["pagos", "financiamiento", "credito", "asientos", "incobrables", "gastos"], paquetes=["consolidacion"], procs=["P02", "P07", "P08", "P09"]),
    "Responsable de Servicios Financieros para Clientes": _p(
        "Otorgar y administrar el crédito a clientes para vender más sin perder capital.",
        ["Conducir a las ejecutivas de cuentas corrientes y SGR.", "Aprobar límites hasta su escala y llevar el resto al Comité de Crédito.", "Gestionar la mora y las refinanciaciones.", "Definir intereses y condiciones financieras."],
        [("Días de cobro", "≤ objetivo", "mensual"), ("Mora > 30 días / cartera", "≤ objetivo", "mensual"), ("Incobrabilidad", "≤ 0,5 % de la venta", "anual")],
        autoriza=["credito", "plazo", "incobrables"], paquetes=["creditos"], procs=["P02"]),
    "Supervisor de Cuentas Corrientes": _p(
        "Supervisar la gestión de cuentas corrientes y la calidad de las imputaciones.",
        ["Distribuir la cartera entre ejecutivas.", "Controlar aplicaciones de cobros y notas de débito.", "Reemplazar al Responsable SFC."],
        [("Cobros aplicados en el día", "≥ 95 %", "semanal"), ("Mora > 30 días de su cartera", "≤ objetivo", "mensual")], autoriza=["plazo"], paquetes=["creditos"], procs=["P02"]),
    "Ejecutiva de Cuentas Corrientes": _p(
        "Mantener al día las cuentas de los clientes de su cartera y cobrar en término.",
        ["Armar carpetas de crédito.", "Gestionar la cobranza por vencimiento.", "Aplicar cobros y emitir notas de débito por interés.", "Atender a clientes y vendedores sobre saldos y condiciones."],
        [("Mora > 30 días de su cartera", "≤ objetivo", "mensual"), ("Reclamos en término", "100 %", "semanal")], paquetes=["creditos"], procs=["P02"]),
    "Ejecutiva de SGR": _p(
        "Usar las SGR y los instrumentos de financiamiento de clientes para vender con menos riesgo.",
        ["Gestionar avales de SGR para clientes.", "Descontar documentos y cheques avalados.", "Controlar vencimientos de garantías."],
        [("Venta avalada por SGR", "≥ presupuesto", "trimestral"), ("Garantías vencidas sin renovar", "0", "mensual")], paquetes=["creditos"], procs=["P02"]),
    "Responsable de Tesorería": _p(
        "Asegurar la caja diaria al menor costo y sin errores operativos.",
        ["Planificador de caja diario a 4 semanas.", "Propuesta de pagos por vencimiento.", "Conciliación bancaria diaria en la plataforma.", "Colocaciones de corto plazo dentro de la escala."],
        [("Caja mínima cumplida", "100 %", "diario"), ("Conciliación al día", "≤ 1 día de atraso", "diario"), ("Desvío del planificador", "± 10 %", "semanal")],
        autoriza=["pagos", "financiamiento"], paquetes=["tesoreria"], procs=["P07"]),
    "Asistente de Tesorería": _p("Registrar cobros, pagos y movimientos bancarios en el día.",
        ["Importar extractos y e-cheqs.", "Registrar cobros y depósitos.", "Preparar lotes de pago."], [("Movimientos registrados en el día", "≥ 98 %", "diario")], procs=["P07"]),
    "Asistente de Tesorería e Impuestos": _p("Registrar movimientos de tesorería y preparar liquidaciones de impuestos.",
        ["Registrar movimientos bancarios.", "Preparar retenciones y percepciones.", "Apoyar la liquidación de impuestos."], [("Vencimientos impositivos cumplidos", "100 %", "mensual")], procs=["P07", "P08"]),
    "Responsable de Contabilidad": _p(
        "Cerrar el mes con información conciliada, a tiempo y sin errores.",
        ["Cierre contable mensual con lista de control.", "Conciliaciones de cuentas patrimoniales.", "Aprobación de asientos manuales de terceros.", "Base real para el presupuesto."],
        [("Día de cierre", "≤ 10", "mensual"), ("Diferencias de balance", "0", "mensual"), ("Asientos manuales", "−70 % con recurrentes automáticos", "semestral")],
        autoriza=["asientos"], paquetes=["contabilidad"], procs=["P08"]),
    "Asistente Contable Impositivo": _p("Liquidar impuestos y registrar asientos con calidad y en término.",
        ["Liquidaciones de IVA, IIBB, ganancias y regímenes de información.", "Asientos recurrentes generados.", "Archivo de respaldo."], [("Vencimientos cumplidos", "100 %", "mensual")], paquetes=["contabilidad"], procs=["P08"]),
    "Maestranza": _p("Mantener las instalaciones limpias, ordenadas y seguras.", ["Limpieza y orden de oficinas.", "Reposición de insumos.", "Aviso de desperfectos."], [("Plan de limpieza cumplido", "100 %", "semanal")]),
    # ------------------------------------------------------------------ Compras y Granos
    "Gerente de Granos": _p(
        "Originar y comercializar granos con margen y con la posición dentro de la escala.",
        ["Conducir comercial, administración y logística de granos.", "Controlar la posición diaria y proponer coberturas.", "Negociar con exportadores y acopios.", "Coordinar el canje con las regiones comerciales."],
        [("Resultado por tonelada", "≥ presupuesto", "mensual"), ("Toneladas originadas", "≥ presupuesto", "cosecha"), ("Contratos sin fijar vencidos", "0", "semanal")],
        autoriza=["granos_posicion", "canje"], paquetes=["granos"], procs=["P05"]),
    "Comercial de Granos Región I": _p("Originar granos en la Región I con precio calzado.", ["Comprar al productor y vender en el día.", "Captar canje con los RTAC."], [("Toneladas originadas", "≥ objetivo", "cosecha"), ("Margen por tonelada", "≥ objetivo", "mensual")], paquetes=["granos"], procs=["P05"]),
    "Comercial de Granos (Exportadores)": _p("Vender a exportadores y fábricas las mejores condiciones.", ["Negociar ventas y fijaciones.", "Calzar la compra del día."], [("Desvío de calce", "≤ 1 %", "cosecha"), ("Precio contra pizarra", "≥ referencia", "mensual")], paquetes=["granos"], procs=["P05"]),
    "Adm de la Compra de Granos": _p("Registrar contratos, fijaciones y liquidaciones de granos sin errores.", ["Contratos y fijaciones.", "Liquidaciones primarias (ARCA).", "Certificados."], [("Liquidaciones en término", "100 %", "semanal")], procs=["P05"]),
    "Adm Logística de Granos": _p("Administrar cupos, cartas de porte y descargas.", ["Cupos y turnos.", "Cartas de porte.", "Control de mermas."], [("Descargas conciliadas", "100 %", "semanal")], procs=["P05"]),
    "Logística de Granos Región I": _p("Programar la logística de granos de la Región I.", ["Camiones y cupos.", "Calidad en origen."], [("Costo de flete por t", "≤ presupuesto", "mensual")], paquetes=["granos"], procs=["P05"]),
    "Auxiliar Logística de Granos": _p("Asistir en la logística de granos.", ["Seguimiento de camiones.", "Documentación."], [("Documentación completa", "100 %", "semanal")], procs=["P05"]),
    "Asistente de Granos": _p("Asistir al Gerente de Granos en la operación y la posición.", ["Planilla de posición.", "Seguimiento de contratos."], [("Posición actualizada", "diaria", "diario")], procs=["P05"]),
    "Adm de Proveedores": _p("Registrar facturas de proveedores y dejarlas listas para pagar.", ["Control a tres vías.", "Carga desde ARCA Mis Comprobantes.", "Cuenta corriente de proveedores."], [("Facturas registradas a 48 h", "≥ 95 %", "semanal")], procs=["P03"]),
    "Asistente de Compras": _p("Asistir a Compras e imputar cobranzas centrales.", ["Órdenes de compra.", "Imputaciones centrales."], [("Imputaciones en el día", "≥ 95 %", "diario")], procs=["P03", "P02"]),
    "Plantero": _p("Operar la planta y el acopio de la sucursal.", ["Recepción y acondicionamiento de granos.", "Seguridad de la planta."], [("Mermas", "≤ estándar", "cosecha")], procs=["P05"]),
    "Gerente de Compras": _p(
        "Comprar el surtido planificado al mejor costo total.",
        ["Negociar con laboratorios y proveedores.", "Aprobar órdenes de compra según escala.", "Gestionar bonificaciones y rappels.", "Proponer listas de precios con Marketing."],
        [("Bonificación / compras", "≥ presupuesto", "trimestral"), ("Días de inventario", "≤ objetivo", "mensual"), ("Faltantes de productos A", "≤ 2 %", "mensual")],
        autoriza=["oc_mercaderia", "gastos"], paquetes=["compras"], procs=["P03"]),
    "Gestión Operativa de Compras": _p("Emitir y seguir las órdenes de compra.", ["OC contra plan.", "Seguimiento de entregas.", "Liquidaciones de cuenta y orden."], [("OC entregadas en término", "≥ 95 %", "mensual"), ("Anulaciones", "≤ 3 %", "mensual")], procs=["P03"]),
    # ------------------------------------------------------------------ Marketing, Logística y Comercialización
    "Gerente de Logística": _p(
        "Tener el producto disponible en cada plaza con inventario confiable y costo logístico bajo.",
        ["Conducir depósitos, planificación y abastecimiento.", "Aprobar ajustes de stock según escala.", "Planificar la campaña de despacho.", "Controlar el costo por tonelada."],
        [("Exactitud de inventario", "≥ 99 %", "mensual"), ("Costo logístico / venta", "≤ presupuesto", "mensual"), ("Ajustes negativos", "−50 % en un año", "trimestral")],
        autoriza=["stock", "gastos"], paquetes=["logistica"], procs=["P04"]),
    "Responsable de Depósito": _p("Conducir el depósito con stock exacto y despachos en término.", ["Recepción contra OC.", "Despachos con remito.", "Conteo cíclico.", "Seguridad e higiene."], [("Exactitud del conteo", "≥ 99 %", "semanal"), ("Despachos en término", "≥ 97 %", "mensual")], autoriza=["stock"], paquetes=["deposito"], procs=["P04"]),
    "Operario de Depósito": _p("Preparar, cargar y despachar con registro en el momento.", ["Preparación de pedidos.", "Carga y descarga.", "Orden del depósito."], [("Errores de preparación", "≤ 0,5 %", "mensual")], procs=["P04"]),
    "Planificador de la Distribución": _p("Programar entregas y transferencias, y administrar el depósito en el sistema.", ["Programa de entregas.", "Transferencias entre depósitos.", "Necesidades de reposición."], [("Entregas en término", "≥ 97 %", "mensual"), ("Tránsitos > 72 h", "0", "semanal")], procs=["P04", "P03"]),
    "Asistente de Infraestructura y Stock": _p("Asistir en infraestructura de sistemas y control de stock del depósito.", ["Soporte de equipos.", "Conteos."], [("Incidentes resueltos en el día", "≥ 90 %", "mensual")], procs=["P04", "P11"]),
    "Gerente Comercial Región I": _p(
        "Vender con margen en la Región I y desarrollar la cartera.",
        ["Conducir RTAC y coordinadores de la región.", "Asignar objetivos por cliente y RTAC.", "Aprobar descuentos y plazos según escala.", "Cargar el paquete de ventas de la región."],
        [("Margen bruto de la región", "≥ presupuesto", "mensual"), ("EVA de las plazas", "≥ presupuesto", "trimestral"), ("Mora > 30 días de la región", "≤ objetivo", "mensual")],
        autoriza=["descuento", "plazo", "nc_clientes", "canje"], paquetes=["ventas_region"], procs=["P01"]),
    "Gerente Comercial Región II": _p(
        "Vender con margen en la Región II y desarrollar la cartera.",
        ["Conducir líderes comerciales y RTAC.", "Asignar objetivos.", "Aprobar descuentos y plazos según escala.", "Cargar el paquete de ventas de la región."],
        [("Margen bruto de la región", "≥ presupuesto", "mensual"), ("EVA de las plazas", "≥ presupuesto", "trimestral"), ("Mora > 30 días de la región", "≤ objetivo", "mensual")],
        autoriza=["descuento", "plazo", "nc_clientes", "canje"], paquetes=["ventas_region"], procs=["P01"]),
    "Gerente Comercial Región III": _p(
        "Vender con margen en la Región III y desarrollar la cartera.",
        ["Conducir RTAC y coordinadores.", "Asignar objetivos.", "Aprobar descuentos y plazos según escala.", "Cargar el paquete de ventas de la región."],
        [("Margen bruto de la región", "≥ presupuesto", "mensual"), ("EVA de las plazas", "≥ presupuesto", "trimestral"), ("Mora > 30 días de la región", "≤ objetivo", "mensual")],
        autoriza=["descuento", "plazo", "nc_clientes", "canje"], paquetes=["ventas_region"], procs=["P01"]),
    "Líder Comercial": _p("Conducir la plaza: venta, margen, cobranza y equipo.", ["Conducir a los RTAC de la plaza.", "Aprobar descuentos dentro de su escala.", "Seguir la mora con Créditos.", "Consolidar el pronóstico de la plaza."],
        [("Margen bruto de la plaza", "≥ presupuesto", "mensual"), ("Mora > 30 días de la plaza", "≤ objetivo", "mensual")], autoriza=["descuento", "plazo", "nc_clientes"], paquetes=["ventas_plaza"], procs=["P01"]),
    "Coordinador Técnico": _p("Coordinar la asistencia técnica de la plaza y apoyar la venta técnica.", ["Ensayos y recomendaciones.", "Capacitación técnica de RTAC.", "Pronóstico de la plaza."], [("Clientes con plan técnico", "≥ objetivo", "campaña")], autoriza=["descuento"], paquetes=["ventas_plaza"], procs=["P01", "P12"]),
    "RTAC": _p("Asesorar técnicamente y vender a su cartera con margen y cobranza en término.",
        ["Visitas y recomendación técnica.", "Cotizaciones en el cotizador.", "Seguimiento de la cobranza de su cartera.", "Pronóstico de venta de sus clientes."],
        [("Margen bruto de su cartera", "≥ objetivo", "mensual"), ("Mora > 30 días de su cartera", "≤ objetivo", "mensual"), ("Clientes nuevos", "≥ objetivo", "campaña")], paquetes=["ventas_rtac"], procs=["P01"]),
    "Coach Comercial": _p("Desarrollar las capacidades comerciales de los equipos.", ["Plan de capacitación.", "Acompañamiento en campo.", "Medición del impacto."], [("RTAC capacitados", "100 % por año", "anual")], paquetes=["marketing"], procs=["P12"]),
    "Gerente de Energía": _p("Vender combustibles e insumos con margen, entregas seguras y flota disponible.",
        ["Conducir comerciales, planificación y choferes.", "Precio y margen por m³.", "Seguridad y habilitaciones."], [("Margen por m³", "≥ presupuesto", "mensual"), ("Volumen", "≥ presupuesto", "mensual"), ("Incidentes", "0", "mensual")],
        autoriza=["descuento", "plazo", "gastos"], paquetes=["energia"], procs=["P06"]),
    "Comercial de Combustible": _p("Vender combustibles a su cartera.", ["Pedidos y precios.", "Cobranza."], [("Volumen", "≥ objetivo", "mensual")], paquetes=["energia"], procs=["P06"]),
    "Comercial de Combustible e Insumos": _p("Vender combustibles e insumos a su cartera.", ["Pedidos y precios.", "Venta cruzada de insumos."], [("Volumen y margen", "≥ objetivo", "mensual")], paquetes=["energia"], procs=["P06"]),
    "Chofer de Combustible": _p("Entregar combustible en forma segura y con volumen controlado.", ["Entregas con remito.", "Control de la unidad.", "Reporte de incidentes."], [("Mermas", "≤ estándar", "mensual"), ("Incidentes", "0", "mensual")], procs=["P06"]),
    "Planificador de Combustible": _p("Programar rutas y cargas de combustible.", ["Ruteo.", "Stock de tanques."], [("Entregas en término", "≥ 97 %", "mensual")], procs=["P06"]),
    "Gerente de Marketing": _p("Generar demanda medible y dar información comercial para decidir.",
        ["Plan de marketing y presupuesto.", "Información comercial y redes.", "DESAT."], [("Retorno de las acciones", "≥ 3 × su costo en margen", "trimestral"), ("Costo de marketing / venta", "≤ presupuesto", "mensual")],
        autoriza=["gastos"], paquetes=["marketing"], procs=["P12"]),
    "Responsable de DESAT": _p("Prestar servicios técnicos (DESAT) con calidad y rentabilidad.", ["Programa de servicios.", "Ensayos."], [("Servicios prestados", "≥ objetivo", "campaña")], paquetes=["marketing"], procs=["P12"]),
    "Asistente de Marketing (Información)": _p("Mantener la información comercial confiable.", ["Bases de clientes.", "Reportes comerciales."], [("Reportes en término", "100 %", "mensual")], procs=["P12"]),
    "Asistente de Marketing (Redes)": _p("Gestionar redes y comunicación.", ["Contenidos.", "Métricas de redes."], [("Plan de contenidos cumplido", "100 %", "mensual")], procs=["P12"]),
    # ------------------------------------------------------------------ TIC y RRHH
    "Responsable de RRHH Soft": _p("Gestionar las personas: selección, legajo, liquidación, desarrollo y clima.",
        ["Altas y bajas en el organigrama de la plataforma.", "Liquidación y carga del costo real por persona.", "Evaluación de desempeño.", "Capacitación."], [("Liquidación cargada en la plataforma", "día 5", "mensual"), ("Evaluaciones completas", "100 %", "semestral")],
        paquetes=["rrhh"], procs=["P10"]),
    "Gerente de TIC": _p("Que los sistemas funcionen, estén seguros y den la información que la organización necesita.",
        ["ERP y plataforma de gestión.", "Usuarios y accesos.", "Infraestructura y respaldo."], [("Disponibilidad", "≥ 99 %", "mensual"), ("Altas y bajas de usuarios en el día", "100 %", "mensual")],
        autoriza=["accesos", "gastos"], paquetes=["tic"], procs=["P11"]),
}

# Sinónimos (el puesto en el organigrama → la definición)
ALIAS = {}


def definicion(puesto: str) -> dict:
    p = PUESTOS.get(puesto) or PUESTOS.get(ALIAS.get(puesto, ""))
    if not p:
        n = norm(puesto)
        for k, v in PUESTOS.items():
            if norm(k) == n:
                p = v
                break
    return p or _p("Definición pendiente: RRHH tiene que completarla.", [], [])
