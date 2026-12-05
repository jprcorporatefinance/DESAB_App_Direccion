"""Supuestos de las palancas del plan de valor que NO salen de la base: una sola tabla (QA de la entrega 2.0.0, 05/12/2026).

Antes estaban escritos a mano, repetidos, en plan_valor/presupuesto.py (0,471 / 0,369 / 0,117 / 0,2925 / 7,7), en
plan_valor/eva_positivo.py (ANUAL) y en plan_valor/unidades.py (0,369). Son efectos estimados en estudios puntuales de la
consultoría (propuestas y «causas y soluciones»), no lecturas del ERP: no se recalculan con datos nuevos. Si la Dirección
cambia una meta, se cambia acá y lo toman las tres pantallas (presupuesto óptimo EJ27, EVA positivo y unidades) en el
próximo «Actualizar todo». Las palancas que sí salen de la base (compra y Corteva Z41) se leen de plan_valor/datos/unidades.json.

EVA anual a régimen, M USD, después de impuestos (T = 35 %).
"""
from __future__ import annotations

EVA_ANUAL = {
    "atencion": 0.471,     # propuesta 33: atención por segmento (pedido mínimo y canal de retiro); motor de mix, 3 plazas y pedidos chicos
    "granos": 0.369,       # propuesta 35: cuota de la cosecha de los clientes de insumos (propuesta de granos del 16/11/2026, 15 % de captación)
    "backoffice": 0.117,   # causas y soluciones: centralizar el back office de las sucursales (23 → 16 personas)
    "plazas": 0.2925,      # causas y soluciones: convertir Marcos Juárez, General Villegas y Teodelina en estructura liviana
}

# capital (M USD) que libera el plan de cobro de la propuesta 29: 105 → 85 días a junio de 2027
COBRO_CAJA = 7.7

FUENTE = ("Supuestos de la consultoría (propuestas 29, 33 y 35; causas y soluciones), plan_valor/supuestos_palancas.py. "
          "No salen del ERP: se revisan cuando la Dirección fija las metas.")
