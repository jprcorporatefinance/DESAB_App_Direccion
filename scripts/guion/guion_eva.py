# -*- coding: utf-8 -*-
"""Guion: EVA del presupuesto con la medición oficial (la de Rentabilidad), 1/11/2026."""
p = "guion_datos.py"
t = open(p, encoding="utf-8").read()
R = [
    ('''y un EVA de menos 0,30. La estructura''', '''y un EVA de menos 3,76, con la misma medición que usamos en toda la exposición. La estructura'''),
    ('''el EBIT pasa de 1,68 a 6,58 y el EVA de menos 0,30 a más 3,11.''', '''el EBIT pasa de 1,68 a 6,58 y el EVA de menos 3,76 a menos 0,28: casi cero, pero todavía negativo.'''),
    ('''("¿Por qué el presupuesto da EVA −0,30 y la plataforma −5,63 para EJ26?", "Porque el presupuesto mide el EVA como la memoria, con el crédito de proveedores sin costo descontado del capital. Son escalas distintas; comparamos siempre de''',
     '''("¿Por qué antes el presupuesto daba EVA positivo?", "Porque medía el capital neto de todo el crédito de proveedores. Desde el 1/11 toda la plataforma usa una sola medición: el crédito de proveedores con interés implícito es financiación y el capital paga el costo del negocio. Así el presupuesto, el tablero de Estados y Rentabilidad dicen lo mismo. Comparamos siempre de'''),
    ('''Con estas cinco soluciones, cerca de cero. El presupuesto 2027 suma la reducción de estructura y el margen por plazo y ahí sí da positivo: 3,11 M en la medida del presupuesto.''',
     '''Con estas cinco soluciones, cerca de cero. El presupuesto 2027 presentado (versión 5) llega a −0,28 M; la versión 6, que suma la automatización administrativa y cobrar antes, pasa a +0,08 M.'''),
    ('''EVA de 3,11 y los dieciocho objetivos y topes del presupuesto cumplidos. Sin palancas, el mismo año daba EBIT 1,68 y EVA negativo.''',
     '''EVA de menos 0,28 y quince de los dieciocho objetivos cumplidos: faltan el EVA positivo y los topes de estructura de seis plazas. Sin palancas, el mismo año daba EBIT 1,68 y EVA de menos 3,76.'''),
    ('''Ir al menú Presupuesto › Resumen del presupuesto: EVA 3,11,''', '''Ir al menú Presupuesto › Resumen del presupuesto: EVA −0,28,'''),
    ('''con la proyección vigente, el EVA llega a 3,11 contra una meta de 3,49. Faltan 0,38 millones. Esa brecha es la tarea de los próximos meses: margen y días de proveedores.''',
     '''con la proyección vigente, el EVA llega a menos 0,28 contra una meta de más 0,03. Faltan 0,31 millones. Esa brecha es la tarea de los próximos meses: margen, cobro y estructura de las plazas.'''),
    ('''"Versión 5: EVA 3,11 M"''', '''"Versión 5: EVA −0,28 M (medición oficial)"'''),
    ('''("Presupuesto EJ27 v5", "venta 145,9 · EBIT 6,58 · EVA 3,11 · 18/18 · fondos jun 19,05")''', '''("Presupuesto EJ27 v5", "venta 145,9 · EBIT 6,58 · EVA −0,28 · 15/18 · fondos jun 19,05")'''),
    ('''("Presupuesto EJ27 v1 (sin palancas)", "EBIT 1,68 · EVA −0,30 · estructura 11,4 %")''', '''("Presupuesto EJ27 v1 (sin palancas)", "EBIT 1,68 · EVA −3,76 · estructura 11,4 %")'''),
    ('''EVA −0,51 vs −1,12")''', '''EVA −1,36 vs −2,03")'''),
    ('''("EVA del ejercicio: meta vs proyección", "3,49 vs 3,11 M (faltan 0,38)")''', '''("EVA del ejercicio: meta vs proyección", "+0,03 vs −0,28 M (faltan 0,31)")'''),
    ('''"El ejercicio 2027 da EVA −0,30 con la estructura fuera de tope todo el año,''', '''"El ejercicio 2027 da EVA −3,76 con la estructura fuera de tope todo el año,'''),
]
for a, b in R:
    assert t.count(a) == 1, a[:80]
    t = t.replace(a, b)
open(p, "w", encoding="utf-8").write(t)
print("ok")
