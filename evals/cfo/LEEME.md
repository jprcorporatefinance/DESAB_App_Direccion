# Medición de calidad del agente CFO (plan de caja de 4 semanas)

Tres partes, ninguna con juez ni con costo de API:

| Qué | Cómo | Script |
|---|---|---|
| La base: ¿la proyección por banco y caja se cumple? | Foto del plan de cada día contra lo real del mayor en los días que pasaron | `foto.py`, `calificar.py` |
| Las decisiones del agente | Reglas, cifras con respaldo en sus herramientas, clasificación de las áreas | `agente.py <corrida>` |
| La clasificación de las áreas (firme/estimado, urgente/importante/postergable) | Si el concepto se movió ese día o ± 3 días, por clasificación | `calificar.py` (a medida que pasan los días) |

Cada «Actualizar» de Tesorería guarda la foto del día y recalifica todo (`tesoreria/cfo.py: seguimiento`). El informe queda
en `calificacion.md`.

## Línea de base (25/10/2026)

**Proyección, foto del 22/10 contra lo real del 22 al 24/10** (3 días, 2 hábiles: es poco y se completa con las fotos diarias):

| | Antes | Después de corregir |
|---|---:|---:|
| Error del saldo consolidado en pesos | 515 mil USD (15,9 %) | 302 mil USD (9,3 %) |
| Descubiertos anticipados que no pasaron | 3 | 0 |
| Descubiertos no anticipados | 0 | 0 |

Correcciones que salieron de la prueba (`tesoreria/directo.py`, cheques propios):
1. El sistema mostraba 47 cheques propios vencidos hace 8 a 30 días, por 820 mil USD, todavía pendientes, y la proyección los
   cargaba todos al primer día; ninguno se debitó. Ahora los vencidos hace más de 7 días (parámetro `chp_vencidos_dias`) no se
   proyectan y se muestran «a conciliar» en Posición de caja.
2. El banco del cheque viene en el detalle («se debita de …») y no en `cuenta_banco`: se repartía entre bancos. Ahora va al
   banco del cheque.

Ojo: la regla de los 7 días se eligió mirando estos mismos 3 días; vale cuando las fotos siguientes la confirmen.
Lo que más error deja ahora: endosos (proyectado 889 mil, real 569 mil), tarjetas (240 contra 377 mil) y egresos sin
proyección (93 mil en «otros egresos»).

**Agente, corrida 21** (5 áreas + CFO; 267 mil tokens de entrada, 89 mil de ellos en caché, y 39 mil de salida):
- Reglas: no propuso colocaciones con descubierto en pesos; ningún error de herramienta; 1 propuesta (24 transferencias).
- Cifras: 21 en el resumen; 18 salen tal cual de las herramientas y 3 son sumas que hizo el agente, verificadas correctas.
  Ninguna inventada. Control del calificador: de 4 cifras falsas agregadas detecta 3 (la cuarta coincide con un dato real).
- Errores de criterio (no los mide el control de cifras): dijo que Supervielle «parece un dato mal cargado» (es real: OP a
  Corteva del 15/10) y que la cuenta en dólares se calculaba a tasa en pesos (era 3 %; la herramienta no mostraba esa tasa,
  ya la muestra).
- Clasificación: 115 compromisos; 81 % «importante», 19 % urgente, 0 postergable. Así el plan no tiene qué correr. Cobranzas y
  Granos marcaron todo igual (estimado e importante): la clasificación no discrimina.
