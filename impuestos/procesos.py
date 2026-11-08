"""Impuestos · procesos: el mapa de cada cierre contable, de cada impuesto y de cada control, para dibujarlo como flujo
(cuadros y flechas) y para traer de Clarion lo que falta registrar.

Cada proceso dice: qué cuentas toca, qué se hace, de dónde sale la información, qué se controla, qué asiento propone,
si se revierte el día 1, quién lo hace y cuándo, y qué planilla reemplaza. «pasos» es el flujo que dibuja la pantalla:
  fuente (Clarion), externo (ARCA, provincias, bancos, proveedores), proceso (lo que calcula la plataforma),
  control (contra qué se verifica), asiento (propuesta para Clarion), reverso (día 1), salida (TXT, DDJJ, pago, reclamo).
«pendientes» son consultas de lectura sobre Clarion: lo que falta registrar o reclamar. Las que usan sólo asientos,
asientos_items y plan_cuentas están validadas con el esquema conocido; las demás se validan con la base en línea.
"""
from __future__ import annotations

import calendar
import datetime as dt

F, X, P, K, A, R, S = "fuente", "externo", "proceso", "control", "asiento", "reverso", "salida"


def _p(tipo, t, d=""):
    return {"tipo": tipo, "t": t, "d": d}


# ------------------------------------------------------------------ cierres contables (devengamientos y reversos)
CONTABLES = [
    {"id": "cpnf", "nombre": "Cuentas a pagar no facturadas", "clase": "Devengamiento con reverso",
     "cuentas": [("2.1.01.01.004.004", "CUENTAS A PAGAR NO FACTURADAS")],
     "que": "Al cierre se devenga lo recibido (mercadería o servicio) cuyo proveedor todavía no facturó. El día 1 se revierte y se registra la factura cuando llega.",
     "pasos": [_p(F, "Recepciones de compra", "remitos y órdenes recibidas en Clarion"), _p(X, "Mis Comprobantes recibidos", "facturas que ARCA ya ve"),
               _p(P, "Recibido sin factura", "recepción sin factura cargada al último día"), _p(K, "¿Ya facturó el proveedor?", "si ARCA la tiene, se carga; no se provisiona"),
               _p(A, "Provisión", "Debe costo o gasto · Haber 2.1.01.01.004.004"), _p(R, "Reverso día 1", "Debe 2.1.01.01.004.004 · Haber costo"),
               _p(S, "Reclamo a proveedores", "lista de facturas a pedir")],
     "asiento": {"debe": "Costo de mercadería o gasto (por sucursal)", "haber": "2.1.01.01.004.004 Cuentas a pagar no facturadas"},
     "reverso": True, "momento": "Último día del mes · reverso el día 1", "responsable": "Contabilidad / Compras", "reemplaza": "Mayor «Ctas a Pagar No Facturadas.xls» (P20)",
     "pendientes": ["provision_no_revertida", "pasivo_sin_proveedor"]},
    {"id": "gastos", "nombre": "Gastos devengados sin factura", "clase": "Devengamiento con reverso",
     "cuentas": [("2.1.01.01.004.001", "PROVISIONES GASTOS DEVENGADOS"), ("2.1.01.01.004.010", "PROVISIONES GTOS DEVENGADOS EN PESOS")],
     "que": "Servicios del mes que se facturan después (energía, fletes, honorarios, comunicaciones). Se estiman con el gasto recurrente y se revierten el día 1.",
     "pasos": [_p(F, "Gasto recurrente", "promedio de los últimos 3 meses por proveedor y cuenta"), _p(F, "Facturas del mes", "compras registradas"),
               _p(P, "Recurrentes sin factura", "proveedor habitual sin comprobante en el mes"), _p(K, "Contra el presupuesto", "desvío de la partida"),
               _p(A, "Provisión", "Debe gasto · Haber 2.1.01.01.004.001 / .010"), _p(R, "Reverso día 1", ""), _p(S, "Reclamo de facturas", "")],
     "asiento": {"debe": "Gasto por cuenta y sucursal", "haber": "2.1.01.01.004.001 / 2.1.01.01.004.010"},
     "reverso": True, "momento": "Último día del mes · reverso el día 1", "responsable": "Contabilidad", "reemplaza": "Asiento manual de fin de mes",
     "pendientes": ["provision_no_revertida"]},
    {"id": "anticipada", "nombre": "Facturación anticipada de proveedores", "clase": "Control y regularización",
     "cuentas": [("2.1.01.01.004.003", "FACTURACION ANTICIPADA PROVEEDORES")],
     "que": "El proveedor factura antes de entregar. Al venderse la mercadería se emite la nota de crédito y el Líquido Producto (respuesta de Joaquín, P39). Al cierre la cuenta muestra lo facturado y todavía no regularizado.",
     "pasos": [_p(F, "Facturas anticipadas", "comprobantes del proveedor"), _p(F, "Ventas de esa mercadería", "renglones facturados"),
               _p(P, "Vendido sin regularizar", "anticipada vendida sin NC ni Líquido Producto"), _p(K, "Saldo contra composición", "saldo de 2.1.01.01.004.003 = suma de anticipadas abiertas"),
               _p(S, "Pedido de NC y Líquido Producto", "al proveedor")],
     "asiento": {"debe": "2.1.01.01.004.003", "haber": "Proveedor (al regularizar)"}, "reverso": False,
     "momento": "Mensual", "responsable": "Granos / Proveedores primarios", "reemplaza": "Mayor «Fact Anticipada Proveedores.xls» (P20)",
     "pendientes": ["saldo_cuentas_control"]},
    {"id": "mercpend", "nombre": "Mercadería pendiente de entrega", "clase": "Devengamiento con reverso",
     "cuentas": [("2.1.01.01.004.006", "PROVISIONES MERCADERIA PEND ENTREGA"), ("1.1.03.01.005.002", "PREV.MERCADERIA PENDIENTE DE ENTREGA")],
     "que": "Venta facturada y no entregada (pasivo: se difiere el costo) y compra facturada y no recibida (activo). Se arma desde las facturas sin remito y se revierte el día 1.",
     "pasos": [_p(F, "Facturas de venta sin remito", "por sucursal y artículo"), _p(F, "Facturas de compra sin recepción", ""),
               _p(P, "Valorizar al costo", "costo PEPS del artículo"), _p(K, "Contra stock físico", "cierre de inventario de la sucursal"),
               _p(A, "Provisión", "Debe costo · Haber 2.1.01.01.004.006 / Debe 1.1.03.01.005.002 · Haber proveedor"), _p(R, "Reverso día 1", ""),
               _p(S, "Entregas pendientes", "lista para Logística")],
     "asiento": {"debe": "Costo de ventas / 1.1.03.01.005.002", "haber": "2.1.01.01.004.006 / proveedor"}, "reverso": True,
     "momento": "Último día del mes · reverso el día 1", "responsable": "Contabilidad / Logística", "reemplaza": "Mayores «Prov/Prev Mercadería Pte Entrega» (P20)",
     "pendientes": ["provision_no_revertida"]},
    {"id": "cyo", "nombre": "Costo de ventas por cuenta y orden pendiente de liquidar", "clase": "Devengamiento con reverso",
     "cuentas": [("2.1.01.01.004.007", "PROVISIONES CUENTAS A PAGAR CYO"), ("5.1.01.0x", "COSTO CYO por rubro y sucursal")],
     "que": "Lo vendido por cuenta y orden (Corteva y otros principales) que el principal todavía no liquidó. Se devenga el costo a precio CyO y se revierte el día 1 («PEND DE LIQUIDAR CYO»).",
     "pasos": [_p(F, "Ventas CyO del mes", "renglones con condición T"), _p(X, "Liquidaciones del principal", "LI / LC recibidas"),
               _p(P, "Vendido sin liquidar", "cantidad × precio CyO"), _p(K, "Comisión esperada", "venta − costo CyO contra la comisión pactada"),
               _p(A, "Provisión", "Debe 5.1.01.0x costo CyO · Haber 2.1.01.01.004.007"), _p(R, "Reverso día 1", "«REVERSO PEND DE LIQUIDAR»"),
               _p(S, "Reclamo de liquidaciones", "al principal")],
     "asiento": {"debe": "5.1.01.0x Costo CyO (rubro y sucursal)", "haber": "2.1.01.01.004.007"}, "reverso": True,
     "momento": "Último día del mes · reverso el día 1", "responsable": "Contabilidad", "reemplaza": "3. Costo CyO (hojas COSTO MANUAL, Ctas Costo CyO)",
     "pendientes": ["provision_no_revertida"]},
    {"id": "granos", "nombre": "Costo de granos y granos vendidos sin liquidar", "clase": "Devengamiento con reverso",
     "cuentas": [("2.1.01.01.004.002", "PROVISIONES GRANOS"), ("5.1.02.02.001.0xx", "COMPRA COMMODITIES por cereal")],
     "que": "Granos entregados y vendidos sin liquidación primaria (LPG) y su costo. Se cruzan cartas de porte, COE y liquidaciones de ARCA contra Clarion; el costo se revierte el día 1 («REVERSO COSTO GRANOS»).",
     "pasos": [_p(X, "ARCA: LPG, COE y cartas de porte", "WSLPG / WSCPE"), _p(F, "Contratos y entregas en Clarion", ""),
               _p(P, "Entregado sin liquidar", "kilos × precio del contrato"), _p(K, "Cruce semanal ARCA–Clarion", "liquidación registrada contra la emitida"),
               _p(A, "Provisión de costo", "Debe 5.1.02.02.001.0xx · Haber 2.1.01.01.004.002"), _p(R, "Reverso día 1", "«REVERSO COSTO GRANOS»"),
               _p(S, "Liquidaciones a pedir", "a compradores y corredores")],
     "asiento": {"debe": "5.1.02.02.001.0xx Compra commodities", "haber": "2.1.01.01.004.002"}, "reverso": True,
     "momento": "Semanal (cruce) · último día del mes", "responsable": "Granos", "reemplaza": "5. Mayores granos (hojas MAYORES, ASIENTO COSTO)",
     "pendientes": ["provision_no_revertida"]},
    {"id": "ingresos", "nombre": "Ingresos devengados sin facturar", "clase": "Devengamiento con reverso",
     "cuentas": [("2.1.01.01.004.008", "PROVISIONES INGRESOS"), ("2.1.01.01.004.011", "PROVISIONES INGRESOS EN PESOS")],
     "que": "Servicios prestados o comisiones ganadas en el mes que se facturan después. Se devengan y se revierten el día 1.",
     "pasos": [_p(F, "Remitos y servicios sin factura", ""), _p(P, "Valorizar", "precio de lista o contrato"), _p(K, "Contra lo facturado el mes siguiente", ""),
               _p(A, "Provisión", "Debe deudores a facturar · Haber ingreso"), _p(R, "Reverso día 1", ""), _p(S, "Facturas a emitir", "lista para Créditos")],
     "asiento": {"debe": "Deudores a facturar", "haber": "Ingreso / 2.1.01.01.004.008"}, "reverso": True,
     "momento": "Último día del mes · reverso el día 1", "responsable": "Contabilidad / Créditos", "reemplaza": "Asiento manual",
     "pendientes": ["provision_no_revertida"]},
    {"id": "difcambio", "nombre": "Diferencia de cambio y reexpresión de saldos en dólares", "clase": "Valuación al cierre",
     "cuentas": [("4.1.01.10.001.xxx", "DIFERENCIA DE CAMBIO por sucursal"), ("Proveedores y clientes U$S", "")],
     "que": "Los saldos en dólares de clientes y proveedores se valúan al tipo de cambio de cierre. Se controla que no queden ajustes en pesos sin proveedor (P25: AD anulados por carga de moneda).",
     "pasos": [_p(F, "Saldos en USD", "cuentas corrientes de clientes y proveedores"), _p(X, "Tipo de cambio de cierre", "BNA comprador / vendedor"),
               _p(P, "Revaluación", "saldo USD × TC − saldo en pesos"), _p(K, "Cuenta corriente contra libros", "brecha sin proveedor asignado (P26)"),
               _p(A, "Ajuste", "Debe/Haber cuenta corriente · Haber/Debe diferencia de cambio")],
     "asiento": {"debe": "Clientes / diferencia de cambio", "haber": "Diferencia de cambio / proveedores"}, "reverso": False,
     "momento": "Último día del mes", "responsable": "Contabilidad", "reemplaza": "Ajustes manuales AD/AC", "pendientes": ["pasivo_sin_proveedor"]},
    {"id": "stock", "nombre": "Valuación de inventario y costo de ventas", "clase": "Control y ajuste",
     "cuentas": [("1.1.04.x", "Bienes de cambio"), ("5.1.01.01.x", "Costo de ventas"), ("5.1.09.10", "Costo combustibles (cuenta 510910)")],
     "que": "Se compara el costo comercial contra el contable artículo por artículo (PEPS en agronomía, precio promedio en energía), se revisan los artículos sin venta y las notas de crédito.",
     "pasos": [_p(F, "Costo de ventas por artículo", "SistemaPA"), _p(F, "Existencia final", "comercial y contable"), _p(P, "Valuación PEPS / promedio", ""),
               _p(K, "Comercial contra contable", "diferencia por artículo y rubro"), _p(A, "Ajuste de valuación", "si corresponde"),
               _p(S, "Margen por rubro y sucursal", "informe de Dirección")],
     "asiento": {"debe": "Costo de ventas / bienes de cambio", "haber": "Bienes de cambio / costo"}, "reverso": False,
     "momento": "Mensual", "responsable": "Contabilidad (Antonela)", "reemplaza": "03. AGRONOMIA PEPS y 03. ENERGIA PA", "pendientes": []},
    {"id": "puente", "nombre": "Cuentas transitorias y de imputación", "clase": "Control",
     "cuentas": [("Cuentas «a reimputar», «ajuste saldo», provisiones", "")],
     "que": "Al cierre las cuentas puente tienen que quedar en cero y las provisiones del mes anterior revertidas. Lo que queda abierto es un pendiente con nombre y fecha.",
     "pasos": [_p(F, "Saldos al cierre", "asientos de Clarion"), _p(K, "Saldo cero", "provisiones del mes anterior y cuentas puente"),
               _p(S, "Lista de pendientes", "por cuenta, asiento y responsable")],
     "asiento": None, "reverso": False, "momento": "Día 2 del mes", "responsable": "Contabilidad", "reemplaza": "—",
     "pendientes": ["provision_no_revertida", "saldo_cuentas_control"]},
    {"id": "iibb_c", "nombre": "Provisión de Ingresos Brutos y tasas", "clase": "Devengamiento",
     "cuentas": [("5.1.01.09.001.xxx", "INGRESOS BRUTOS por sucursal"), ("2.1.01.02.003.007", "DGR ING.BRUTOS A PAGAR"), ("1.1.03.02.003.014", "SALDO A FAVOR"),
                 ("5.1.01.09.006.xxx", "TASAS MUNICIPALES por sucursal"), ("2.1.01.02.006.001", "TASAS A PAGAR")],
     "que": "La liquidación del Convenio y de las tasas se lleva a resultados por sucursal y se cancelan las deducciones del mes.",
     "pasos": [_p(P, "Liquidación del Convenio", "pantalla Ingresos Brutos"), _p(P, "Prorrateo por sucursal", "facturación en USD"),
               _p(A, "Provisión IIBB y tasas", "pantalla Asientos del cierre")],
     "asiento": {"debe": "Gasto IIBB y tasas por sucursal · saldo a favor", "haber": "A pagar · retenciones · percepciones · bancarias"}, "reverso": False,
     "momento": "Día 14 a 17", "responsable": "Impuestos", "reemplaza": "6. Desab. IIBB y 7. Asientos tasas", "pendientes": []},
]

# ------------------------------------------------------------------ cierres impositivos
IMPOSITIVOS = [
    {"id": "iva", "nombre": "IVA mensual y Libro IVA Digital", "jurisdiccion": "ARCA", "frecuencia": "Mensual",
     "pasos": [_p(F, "Comprobantes de venta y compra", "Clarion"), _p(X, "Mis Comprobantes emitidos y recibidos", "ARCA"),
               _p(K, "Libro contra ARCA", "comprobante por comprobante"), _p(K, "Libro contra mayor", "DF 2.1.01.02.001.001 · CF 1.1.03.02.001.001"),
               _p(X, "Mis Retenciones", "IVA sufrido"), _p(P, "Posición", "saldo técnico y libre disponibilidad"),
               _p(S, "TXT Libro IVA Digital", "ventas y compras: comprobantes y alícuotas"), _p(S, "DDJJ F.2002 y VEP", ""), _p(A, "Asiento de IVA", "")],
     "exportables": ["libro_iva_ventas", "libro_iva_compras"], "cuentas": ["2.1.01.02.001.001", "1.1.03.02.001.001", "1.1.03.02.001.002", "1.1.03.02.001.004"],
     "vencimiento": "Según terminación de CUIT (5) · calendario ARCA", "responsable": "Impuestos / Estudio Mellana"},
    {"id": "sicore", "nombre": "SICORE: retenciones y percepciones practicadas (IVA y Ganancias)", "jurisdiccion": "ARCA", "frecuencia": "Mensual (y quincenal según régimen)",
     "pasos": [_p(F, "Órdenes de pago con retención", "Clarion"), _p(F, "Facturas con percepción", ""), _p(K, "Contra el pasivo", "2.1.01.02.001.003 / .004 · 2.1.01.02.002.001"),
               _p(S, "TXT SICORE", "retenciones y percepciones"), _p(S, "DDJJ y VEP", "")],
     "exportables": ["sicore_ret_iva", "sicore_perc_iva"], "cuentas": ["2.1.01.02.001.003", "2.1.01.02.001.004", "2.1.01.02.002.001"],
     "vencimiento": "Calendario ARCA (SICORE)", "responsable": "Impuestos"},
    {"id": "granos_iva", "nombre": "Granos: SICORE granos, C18 y reintegro de retenciones", "jurisdiccion": "ARCA", "frecuencia": "Semanal (C18) y mensual",
     "pasos": [_p(X, "LPG / COE de ARCA", ""), _p(F, "Compras de granos para exportación", "Clarion"), _p(K, "Cruce liquidaciones", ""),
               _p(S, "C18 semanal", "jueves después de las 12 h"), _p(S, "TXT SICORE granos", ""), _p(S, "Pedido de reintegro", "retenciones RG 129/156/157")],
     "exportables": ["sicore_granos"], "cuentas": ["1.1.03.02.001.004"], "vencimiento": "Jueves de cada semana · calendario ARCA", "responsable": "Impuestos / Granos"},
    {"id": "suss", "nombre": "F.931 y retenciones SUSS", "jurisdiccion": "ARCA", "frecuencia": "Mensual y quincenal",
     "pasos": [_p(F, "Liquidación de sueldos", ""), _p(F, "Pagos a proveedores con retención SUSS", ""), _p(X, "Mis Retenciones SUSS", "sufridas"),
               _p(K, "Contra el mayor", "2.1.01.02.007.001 · 2.1.01.02.004.003"), _p(S, "F.931 y SICORE SUSS", "")],
     "exportables": [], "cuentas": ["2.1.01.02.004.003", "2.1.01.02.007.001"], "vencimiento": "Calendario ARCA", "responsable": "RRHH / Impuestos"},
    {"id": "cm03", "nombre": "Ingresos Brutos Convenio Multilateral (CM03)", "jurisdiccion": "COMARB · 5 provincias", "frecuencia": "Mensual",
     "pasos": [_p(F, "Ingresos por cuenta y sucursal", "Clarion"), _p(P, "Base por actividad", "Art. 2 y Art. 11"), _p(P, "Coeficientes CM05", ""),
               _p(X, "Padrones y deducciones", "ARBA, API, DGR, SIRCREB, SIRTAC"), _p(K, "Deducciones contra mayor", "1.1.03.02.003.xxx"),
               _p(S, "TXT SIFERE de deducciones", "retenciones, percepciones, bancarias, aduaneras"), _p(S, "DDJJ CM03 y VEP", "SIFERE WEB"), _p(A, "Provisión IIBB", "")],
     "exportables": ["sifere_ret", "sifere_perc", "sifere_banc", "sifere_sirtac"], "cuentas": ["2.1.01.02.003.007", "1.1.03.02.003.014"],
     "vencimiento": "Calendario COMARB (CUIT terminación 5)", "responsable": "Impuestos / Estudio Mellana"},
    {"id": "cm05", "nombre": "CM05 anual (coeficientes)", "jurisdiccion": "COMARB", "frecuencia": "Anual",
     "pasos": [_p(F, "Ingresos y gastos por jurisdicción", "balance"), _p(P, "Coeficientes", "simulador del Optimizador"), _p(K, "Gastos computables", ""), _p(S, "CM05", "antes del 31/12")],
     "exportables": [], "cuentas": [], "vencimiento": "31/12 (información al Estudio el 10/12)", "responsable": "Estudio Mellana / Paula"},
    {"id": "sircar_sf", "nombre": "Agente de retención Santa Fe (SIRCAR)", "jurisdiccion": "API Santa Fe", "frecuencia": "Quincenal",
     "pasos": [_p(F, "Pagos a proveedores de Santa Fe", "Clarion"), _p(X, "Padrón de alícuotas", "API"), _p(P, "Retención por proveedor", ""),
               _p(K, "Contra el pasivo", "2.1.01.02.003.003"), _p(S, "TXT SIRCAR", "")],
     "exportables": ["sircar_sf"], "cuentas": ["2.1.01.02.003.003"], "vencimiento": "Calendario SIRCAR (RG CA 21/2025)", "responsable": "Impuestos (Luli)"},
    {"id": "sircar_sl", "nombre": "Agente de recaudación San Luis (SIRCAR)", "jurisdiccion": "DPIP San Luis", "frecuencia": "Mensual",
     "pasos": [_p(F, "Pagos a proveedores de San Luis", ""), _p(S, "TXT SIRCAR San Luis", "")], "exportables": ["sircar_sl"], "cuentas": [],
     "vencimiento": "Calendario SIRCAR", "responsable": "Impuestos"},
    {"id": "arba", "nombre": "Agente de recaudación Buenos Aires (ARBA)", "jurisdiccion": "ARBA", "frecuencia": "Mensual / quincenal",
     "pasos": [_p(X, "Padrón 42/2012", "se baja el 2.º día hábil y se sube a Clarion"), _p(F, "Retenciones y percepciones practicadas", ""),
               _p(K, "Contra el pasivo", "2.1.01.02.003.001 / .004"), _p(S, "TXT ARBA", "")],
     "exportables": ["arba_perc"], "cuentas": ["2.1.01.02.003.001", "2.1.01.02.003.004"], "vencimiento": "Calendario ARBA", "responsable": "Impuestos"},
    {"id": "sellos_sf", "nombre": "Agente de retención de Sellos Santa Fe", "jurisdiccion": "API Santa Fe", "frecuencia": "Quincenal",
     "pasos": [_p(F, "Contratos y operaciones alcanzadas", ""), _p(K, "Conciliación de sellados", "2.1.01.02.008.001"), _p(S, "DDJJ y pago", "10 y 25 de cada mes")],
     "exportables": [], "cuentas": ["2.1.01.02.008.001"], "vencimiento": "10 y 25 de cada mes", "responsable": "Impuestos (Luli)"},
    {"id": "tasas", "nombre": "Tasas municipales (8 municipios)", "jurisdiccion": "Municipios", "frecuencia": "Mensual",
     "pasos": [_p(F, "Ventas por sucursal", "Clarion"), _p(P, "Base y alícuota por municipio", ""), _p(K, "Contra la ordenanza", ""),
               _p(S, "DDJJ en cada portal y pago", ""), _p(A, "Provisión de tasas", "")],
     "exportables": [], "cuentas": ["2.1.01.02.006.001"], "vencimiento": "Días 15 a 22", "responsable": "Impuestos"},
    {"id": "ganancias", "nombre": "Ganancias anual y anticipos", "jurisdiccion": "ARCA", "frecuencia": "Anual · anticipos mensuales",
     "pasos": [_p(F, "Balance RT 54", "módulo Cierre"), _p(P, "Provisión y ajuste por inflación", ""), _p(X, "Mis Retenciones Ganancias", ""),
               _p(S, "DDJJ anual", "20/10"), _p(S, "Anticipos", "")],
     "exportables": [], "cuentas": ["5.1.06.04.000.003", "1.1.03.02.002.004"], "vencimiento": "Calendario ARCA", "responsable": "Estudio Mellana"},
    {"id": "informativos", "nombre": "Regímenes informativos", "jurisdiccion": "ARCA · BCRA · Secretaría de Energía", "frecuencia": "Varios",
     "pasos": [_p(F, "Ventas de combustibles", "Res. 1104/04, día 10"), _p(F, "Activos y pasivos externos", "BCRA trimestral"), _p(F, "Derivados", "último día hábil del mes siguiente"),
               _p(S, "Presentaciones", "")],
     "exportables": [], "cuentas": [], "vencimiento": "Ver calendario", "responsable": "Impuestos"},
]

# ------------------------------------------------------------------ controles: qué se controla contra qué
CONTROLES = [
    # (id, qué, fuente A, fuente B, frecuencia, cómo, pantalla, estado)
    ("K01", "Correlatividad de comprobantes", "Clarion (numeración por punto de venta)", "Secuencia esperada / ARCA", "Semanal", "automático con la base", "Controles", "con base"),
    ("K02", "Libro IVA Ventas", "TXT de Clarion", "Mis Comprobantes emitidos (ARCA)", "Mensual", "automático", "Controles", "operativo"),
    ("K03", "Libro IVA Compras", "TXT de Clarion", "Mis Comprobantes recibidos (ARCA)", "Mensual", "automático", "Controles", "operativo"),
    ("K04", "Libro IVA contra la contabilidad", "Libro IVA (alícuotas)", "Mayor DF 2.1.01.02.001.001 y CF 1.1.03.02.001.001", "Mensual", "automático con la base", "Controles", "con base"),
    ("K05", "Libro IVA contra lo presentado", "Libro IVA (alícuotas)", "DDJJ de IVA", "Mensual", "automático", "Controles", "operativo"),
    ("K06", "Retenciones y percepciones de IVA, Ganancias y SUSS sufridas", "Mis Retenciones (ARCA)", "Mayor 1.1.03.02.001.x / 002.x", "Mensual (día 3 y 20)", "automático", "Conciliación", "operativo"),
    ("K07", "Retenciones, percepciones y bancarias de IIBB sufridas", "Padrones ARBA, API, DGR, SIRCREB, SIRTAC", "Mayor 1.1.03.02.003.x", "Mensual (días 11 a 13)", "automático", "Conciliación", "operativo"),
    ("K08", "Deducciones del Convenio", "TXT de SIFERE", "Liquidación del mes", "Mensual", "automático", "Controles", "operativo"),
    ("K09", "Liquidación de IIBB", "Motor de la plataforma", "Planilla / DDJJ presentada", "Mensual", "automático", "Ingresos Brutos", "operativo"),
    ("K10", "Base de IIBB contra lo facturado", "Ingresos por cuenta (mayor)", "Renglones facturados", "Mensual", "automático con la base", "Ingresos Brutos", "con base"),
    ("K11", "Retenciones practicadas", "Órdenes de pago con retención", "TXT SIRCAR / SICORE / ARBA y pasivo 2.1.01.02.x", "Quincenal", "automático con la base", "Exportables", "con base"),
    ("K12", "Liquidaciones de granos", "LPG / COE de ARCA", "Clarion", "Semanal", "automático con la base", "Cierres contables", "con base"),
    ("K13", "Provisiones revertidas", "Asientos del último día", "Reverso del día 1", "Mensual (día 2)", "automático", "Cierres contables", "operativo con base"),
    ("K14", "Cuentas puente en cero", "Saldos al cierre", "Cero", "Mensual", "automático", "Cierres contables", "operativo con base"),
    ("K15", "Stock comercial contra contable", "Existencia y costo comercial", "Existencia y costo contable", "Mensual", "semiautomático", "Cierres contables", "con base"),
    ("K16", "Bancos", "Extractos (Interbanking)", "Mayor de bancos", "Diario", "automático", "Bancos › Conciliación", "operativo"),
    ("K17", "Tasas municipales", "Base declarada en cada portal", "Venta de las sucursales del municipio", "Mensual", "automático", "Ingresos Brutos", "operativo"),
    ("K18", "Moneda de los comprobantes", "Libro IVA (moneda y tipo de cambio)", "ARCA (moneda del CAE)", "Mensual", "automático", "Controles", "operativo"),
]

# ------------------------------------------------------------------ pendientes (consultas de lectura sobre Clarion)
def _ult(per):
    y, m = int(per[:4]), int(per[5:7])
    return f"{per}-{calendar.monthrange(y, m)[1]:02d}"


def _sig1(per):
    y, m = int(per[:4]), int(per[5:7])
    y, m = (y, m + 1) if m < 12 else (y + 1, 1)
    return f"{y}-{m:02d}-01"


PROVISIONES = ["2.1.01.01.004.001", "2.1.01.01.004.002", "2.1.01.01.004.003", "2.1.01.01.004.004", "2.1.01.01.004.006",
               "2.1.01.01.004.007", "2.1.01.01.004.008", "2.1.01.01.004.010", "2.1.01.01.004.011", "1.1.03.01.005.002"]


def pendientes(clave: str, per: str) -> dict:
    """Ejecuta una consulta de pendientes. Devuelve {titulo, filas, nota} o lanza la excepción de la base."""
    from . import erp as E
    ctas = ",".join(f"'{c}'" for c in PROVISIONES)
    if clave == "provision_no_revertida":
        sql = f"""SELECT TRIM(p.CodCuenta) cuenta, MAX(p.Descripcion) nombre,
              SUM(CASE WHEN a.Fecha = '{_ult(per)}' THEN i.Haber - i.Debe ELSE 0 END) provisionado,
              SUM(CASE WHEN a.Fecha = '{_sig1(per)}' THEN i.Debe - i.Haber ELSE 0 END) revertido
            FROM asientos a JOIN asientos_items i ON i.IdAsiento = a.Id JOIN plan_cuentas p ON p.IdCuenta = i.IdCuenta
            WHERE a.IdStatus <> 0 AND a.Fecha IN ('{_ult(per)}', '{_sig1(per)}') AND TRIM(p.CodCuenta) IN ({ctas})
            GROUP BY 1 HAVING ABS(provisionado - revertido) > 1"""
        d = E._df(sql)
        d["sin_revertir"] = d.provisionado - d.revertido
        return {"titulo": f"Provisiones del {_ult(per)} sin revertir el {_sig1(per)}", "filas": d.to_dict("records"),
                "nota": "Diferencia entre lo provisionado el último día y lo revertido el día 1, por cuenta."}
    if clave == "pasivo_sin_proveedor":
        sql = f"""SELECT DATE_FORMAT(a.Fecha,'%Y-%m-%d') fecha, a.NroAsiento nro, LEFT(a.Concepto,90) concepto, TRIM(p.CodCuenta) cuenta,
              i.Debe debe, i.Haber haber
            FROM asientos a JOIN asientos_items i ON i.IdAsiento = a.Id JOIN plan_cuentas p ON p.IdCuenta = i.IdCuenta
            WHERE a.IdStatus <> 0 AND a.Fecha BETWEEN '{per}-01' AND '{_ult(per)}' AND p.CodCuenta LIKE '2.1.01.01.001%'
              AND COALESCE(i.IdProveedor, 0) = 0 ORDER BY ABS(i.Haber - i.Debe) DESC LIMIT 300"""
        d = E._df(sql)
        return {"titulo": "Movimientos de proveedores sin proveedor asignado", "filas": d.to_dict("records"),
                "nota": "La brecha libros − cuenta corriente de P26: asientos de fin de mes cargados sin proveedor."}
    if clave == "saldo_cuentas_control":
        d = E.saldos_al(_ult(per), PROVISIONES)
        d = d[d.ars.abs() > 1]
        return {"titulo": f"Saldo de cuentas de provisión al {_ult(per)}", "filas": d.to_dict("records"),
                "nota": "Después del reverso del día 1 estas cuentas deberían volver a cero; lo que queda es composición a justificar."}
    raise ValueError(f"Pendiente desconocido: {clave}")


def catalogo() -> dict:
    return {"contables": CONTABLES, "impositivos": IMPOSITIVOS,
            "controles": [dict(zip(("id", "que", "fuente_a", "fuente_b", "frecuencia", "como", "pantalla", "estado"), c)) for c in CONTROLES]}
