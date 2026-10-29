"""Reglas del presupuesto por organigrama: quién responde por cada entidad, qué hallazgos de la consultoría se aplican,
qué tareas tiene cada responsable y qué metas se miden con «Actualizar».

Todo lo que está acá es una PROPUESTA de JPR Consulting: el responsable de cada entidad se puede cambiar desde la pantalla
(se guarda en presupuesto_org.sqlite) y los hallazgos tienen intensidad y mes de inicio editables por la Dirección.
"""
from __future__ import annotations

CICLO = "EJ27R"            # reformulación del ejercicio 2026/27 (jul-26 a jun-27)
EJ = 2027
INICIO_PALANCAS = "2026-11"

# Responsable de cada entidad del presupuesto (persona del organigrama). Si la persona no existe o está dada de baja,
# se usa la primera persona activa de mayor nivel cuyo centro de costo cae en esa entidad, y si no, su director.
RESPONSABLE_ENTIDAD = {
    "Piedritas": "dario-greco", "General Villegas": "dario-greco",
    "Rufino": "antonela-serra", "Arias": "gisele-rena", "Marcos Juárez": "ezequiel-cornaglia",
    "Villa Dolores": "enzo-barale", "C. F.": "enzo-barale",
    "Teodelina": "jorge-mantegna", "Venado Tuerto": "jorge-mantegna", "Chovet": "jorge-mantegna",
    "Comercios Centro": "norberto-sahores", "Neg. Especiales": "norberto-sahores", "Comercialización sin sucursal": "norberto-sahores",
    "Combustibles": "sergio-ferreyra", "Granos": "joaquin-elissamburu",
    "Dirección y administración": "marcos-miretti", "Marketing": "viviana-fapitalle",
    "Tesorería y servicios de SFC": "natalia-tonetti", "Créditos y cobranzas": "ramiro-pascual",
    "Logística de abastecimiento": "leandro-tudanca", "Planta de fertilizantes CPyD": "mauro-lonzo",
    "TIC y RRHH": "andres-sahores", "Calidad, DESAT y agricultura de precisión": "elena-garnier",
    "Compras": "graciela-darder",
    "Impuestos sobre ventas y débitos bancarios": "antonela-tomera", "Amortizaciones centrales": "antonela-tomera",
    "Diferencia de costo contable": "antonela-tomera",
    "Corporativo": "natalia-tonetti",                 # resultados financieros
    "Impuesto": "antonela-tomera",                    # impuesto a las ganancias
    "Bonificaciones": "graciela-darder",              # bonificaciones de proveedores de todas las plazas
}

# Hallazgos de la consultoría que entran en números. efecto = USD/año con intensidad 1; plazo = meses hasta el 100 %.
# como: «cliente» (dentro de cada partida de cliente), «linea» (partida propia del responsable), «meta» (no es resultado:
# se mide con el balance de lo real).
HALLAZGOS = [
    {"id": "precio_plazo", "titulo": "Precio del plazo por grado de riesgo", "fuente": "El precio del plazo (análisis 2)",
     "como": "cliente", "plazo": 2, "responsable": "norberto-sahores", "ejecutan": "Gerentes comerciales, líderes y RTAC",
     "que": "Lista de contado y tasa del grado desde el día 16 de plazo. Se aplica cliente por cliente según su grado: "
            "8,5 % anual el grado 1, 8,7 % el 2, 9,1 % el 3 y 10,6 % el 4, menos el recargo que hoy ya trae la lista.",
     "mide": "Venta y margen de cada cliente contra su partida; tasa cobrada contra tasa del grado."},
    {"id": "grado5", "titulo": "Grado 5: no se financia sin garantía", "fuente": "El precio del plazo (análisis 2)",
     "como": "cliente", "plazo": 1, "responsable": "ramiro-pascual", "ejecutan": "Créditos, RTAC de los 71 clientes",
     "que": "Los clientes de grado 5 compran de contado o con garantía real. Se presupuesta que el 30 % de su compra se pierde.",
     "mide": "Venta a clientes grado 5 y saldo vencido del grupo."},
    {"id": "prevision", "titulo": "Previsión por pérdida esperada", "fuente": "El precio del plazo (análisis 2), decisión 6",
     "como": "linea", "plazo": 1, "responsable": "ramiro-pascual", "entidad": "Créditos y cobranzas", "linea": "Gastos: semifijo y no recurrente",
     "efecto": -890_000, "mes": "2027-06", "una_vez": True,
     "que": "Llevar la previsión a la pérdida esperada del modelo (USD 1,59 M contra USD 0,70 M registrados). Es una vez, al cierre.",
     "mide": "Saldo de la previsión contra PD × 40 % × saldo de cada cliente."},
    {"id": "mora", "titulo": "Menor incobrabilidad con scoring", "fuente": "Quince campañas y análisis 2",
     "como": "linea", "plazo": 3, "responsable": "ramiro-pascual", "entidad": "Créditos y cobranzas", "linea": "Gastos: variable", "efecto": 47_000,
     "que": "Crédito y cobranza con el grado del modelo: menos clientes que caen en mora.", "mide": "Incobrables del mes."},
    {"id": "estructura", "titulo": "Estructura: costeo por actividad", "fuente": "Quince campañas (estructura −1 pp; año 1)",
     "como": "linea", "plazo": 6, "responsable": "andres-sahores", "reparto": "areas", "linea": "Gastos: fijo", "efecto": 316_600,
     "que": "Eliminar actividades sin valor en las áreas centrales. Cada gerente compromete su parte, en proporción a su gasto fijo.",
     "mide": "Gasto fijo de cada área contra su partida."},
    {"id": "pedido_minimo", "titulo": "Pedido mínimo y cargo por pedido chico", "fuente": "Quince campañas (mix)",
     "como": "linea", "plazo": 3, "responsable": "norberto-sahores", "reparto": "plazas", "linea": "Ventas", "efecto": 530_000,
     "que": "Pedido mínimo por entrega y cargo por pedido chico. Cada plaza en proporción a su venta.", "mide": "Margen de la plaza."},
    {"id": "plazas", "titulo": "Formato de tres plazas", "fuente": "Quince campañas (mix y estructura)",
     "como": "linea", "plazo": 6, "responsable": "norberto-sahores", "reparto": "tres_plazas", "linea": "Gastos: fijo", "efecto": 530_000,
     "que": "Convertir General Villegas, Teodelina y Marcos Juárez, que destruyen valor hace tres ejercicios, al formato liviano.",
     "mide": "Resultado de cada una de las tres plazas."},
    {"id": "liquidez", "titulo": "Colchón de liquidez: línea comprometida", "fuente": "La prueba de estrés (análisis 3)",
     "como": "linea", "plazo": 1, "responsable": "marcos-miretti", "entidad": "Corporativo", "linea": "Resultados financieros", "efecto": -75_000,
     "que": "Línea bancaria comprometida de USD 10 M por 18 meses: comisión de 0,75 % anual sobre lo no usado.",
     "mide": "Línea firmada y su costo en resultados financieros."},
    {"id": "fideicomiso", "titulo": "Fideicomiso financiero de cartera", "fuente": "Cuánto vale (análisis 4)",
     "como": "linea", "plazo": 1, "responsable": "alejandro-gonzalez", "entidad": "Corporativo", "linea": "Resultados financieros",
     "efecto": -553_000, "mes": "2027-04", "setup": -80_000, "setup_mes": "2027-03",
     "que": "USD 8 M revolventes de cartera de grados 1 a 3: VDF 80 % al 8 % y administración 0,5 %. Estructuración en marzo, primera emisión en abril.",
     "mide": "Costo del fideicomiso en resultados financieros; aforo y mora de la cartera cedida."},
    {"id": "fx", "titulo": "Posición en pesos dentro de la banda", "fuente": "La tesorería en dólares (análisis 1)",
     "como": "intensidad", "plazo": 1, "responsable": "natalia-tonetti", "entidad": "Corporativo", "intensidad": 0.5,
     "que": "Diferencias de cambio y reexpresión presupuestadas a la mitad de 2025/26: la posición en pesos se mide cada semana "
            "y se mantiene entre −USD 2 M y +USD 2 M; las cobranzas en pesos se fijan en dólares en 48 horas.",
     "mide": "Resultados por reexpresión y diferencia de cambio del mes."},
    {"id": "fiscal", "titulo": "Planificación impositiva lícita", "fuente": "Consultoría 4.11",
     "como": "linea", "plazo": 4, "responsable": "antonela-tomera", "entidad": "Impuesto", "linea": "Impuesto a las ganancias", "efecto": 170_000,
     "que": "Deducciones y regímenes que hoy no se usan.", "mide": "Impuesto del ejercicio contra el 35 % del resultado."},
    {"id": "dias_cobro", "titulo": "Cobrar a 80 días", "fuente": "Quince campañas y La prueba de estrés",
     "como": "meta", "responsable": "ramiro-pascual", "meta": "Días de cobro ≤ 80 a junio 2027 (hoy 103)",
     "que": "Vencimiento y reclamo por cliente; la cobranza de cosecha se compara con las dos campañas anteriores.", "mide": "Saldo de deudores ÷ venta × 365."},
    {"id": "stock", "titulo": "Stock a 35 días", "fuente": "Quince campañas", "como": "meta", "responsable": "graciela-darder",
     "meta": "Días de inventario ≤ 35 promedio (hoy 45)", "que": "Política ABC/XYZ por rubro y depósito.", "mide": "Bienes de cambio ÷ costo × 365."},
    {"id": "proveedor", "titulo": "Ningún proveedor sobre 30 % de la deuda", "fuente": "La prueba de estrés", "como": "meta",
     "responsable": "roberto-battistino", "meta": "Proveedor principal ≤ 30 % de la deuda comercial en USD (hoy 26–32 %)",
     "que": "Diversificar el financiamiento comercial y firmar la cláusula de campaña con los tres principales.", "mide": "Deuda del principal ÷ deuda comercial."},
    {"id": "caja", "titulo": "Caja mínima de 15 días", "fuente": "La prueba de estrés", "como": "meta", "responsable": "natalia-tonetti",
     "meta": "Caja ≥ USD 6,0 M al cierre de cada mes", "que": "Piso de caja y uso de la línea por alerta, no por urgencia.", "mide": "Disponibilidades al cierre."},
    {"id": "dividendos", "titulo": "Sin dividendos hasta margen operativo 4,3 %", "fuente": "Cuánto vale (análisis 4)", "como": "meta",
     "responsable": "directorio", "meta": "Retener el 100 % del resultado del ejercicio", "que": "El negocio no cubre su costo de capital debajo de ese margen.",
     "mide": "Distribuciones del ejercicio."},
]
TRES_PLAZAS = ["General Villegas", "Teodelina", "Marcos Juárez"]
FX_PALABRAS = ("REEXP", "EXPOSICION", "DIFERENCIA DE CAMBIO", "RECPAM")

ESTADOS = {"pendiente": "Pendiente", "en_carga": "En carga", "enviado": "Enviado para aprobar", "observado": "Observado", "aprobado": "Aprobado"}

# Pasos del método, de la unidad mínima a la empresa
METODO = [
    {"n": 1, "t": "Cliente × rubro × mes", "quien": "RTAC y comerciales",
     "txt": "Cada RTAC revisa su cartera cliente por cliente: cuánto compra de cada rubro y en qué mes, a qué margen y a qué plazo. "
            "La propuesta trae lo que el cliente compró en 2025/26, el ritmo de la plaza en 2026/27 y el precio del plazo de su grado."},
    {"n": 2, "t": "Cartera del RTAC", "quien": "RTAC → Líder de la plaza",
     "txt": "La suma de sus clientes, más los clientes nuevos. El RTAC la envía y su líder la aprueba u observa."},
    {"n": 3, "t": "Plaza", "quien": "Líder o gerente de la plaza",
     "txt": "Carteras aprobadas más los gastos de la plaza cuenta por cuenta (sueldos, vehículos, viáticos, alquileres) y su parte de los hallazgos."},
    {"n": 4, "t": "Región, negocio o área", "quien": "Gerentes",
     "txt": "Las plazas de la región, Combustibles, Granos, o el gasto de cada área central con su ahorro comprometido."},
    {"n": 5, "t": "División", "quien": "Directores",
     "txt": "Cada director revisa sus gerencias, los hallazgos que le tocan y firma el compromiso de su división."},
    {"n": 6, "t": "Empresa", "quien": "Directorio",
     "txt": "Estado de resultados contable consolidado: lo real hasta el último cierre más lo presupuestado. La utilidad del plan es el objetivo; "
            "«Actualizar» trae lo real de cada partida y muestra dónde y por qué se desvía."},
]


def tareas_rol(tiene: dict) -> list[dict]:
    """Tareas de un nodo según lo que tiene a cargo. tiene: {'clientes': n, 'nuevos': n, 'cuentas': n, 'sueldos': bool,
    'hallazgos': [ids], 'equipo': n_subordinados_con_partidas, 'entidades': [..], 'metas': [..]}."""
    t = []
    if tiene.get("clientes"):
        t.append({"id": "cartera", "t": f"Revisar la cartera: {tiene['clientes']} clientes × rubro × mes",
                  "d": "Confirmá o corregí volumen (%), margen y plazo de cada cliente. Marcá los perdidos. La tasa del plazo sale del grado del cliente."})
    if tiene.get("nuevos"):
        t.append({"id": "nuevos", "t": "Clientes nuevos y recuperados", "d": "Estimá la compra de los clientes que empezaron a comprar en 2026/27 o que vas a sumar."})
    if tiene.get("cuentas"):
        t.append({"id": "gastos", "t": f"Gastos de {', '.join(tiene.get('entidades', [])[:3])}: {tiene['cuentas']} cuentas",
                  "d": "Cada cuenta trae 2025/26 mes a mes ajustado al ritmo real de 2026/27. Corregí lo que ya sepas que cambia."})
    if tiene.get("sueldos"):
        t.append({"id": "dotacion", "t": "Dotación y sueldos", "d": "Confirmá la dotación del organigrama y los aumentos previstos; el costo se controla contra la liquidación."})
    for h in tiene.get("hallazgos", []):
        t.append({"id": "h_" + h["id"], "t": f"Hallazgo a cargo: {h['titulo']}", "d": h["que"]})
    if tiene.get("equipo"):
        t.append({"id": "aprobar", "t": f"Aprobar a tu equipo ({tiene['equipo']} responsables)", "d": "Revisá lo que cargó cada uno; aprobalo u observalo con una nota."})
    t.append({"id": "enviar", "t": "Enviar para aprobar", "d": "Cuando tu parte está completa, enviala a tu jefe directo."})
    return t
