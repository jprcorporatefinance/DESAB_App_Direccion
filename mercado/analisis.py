"""Indicadores del entorno, su evolución, cómo influyen en DESAB y el tablero de semáforos para la próxima campaña.

Medida cuantitativa (sólo donde hay historia): se cruza la variación interanual del indicador (promedio del mes; log para
precios, índices y montos; diferencia en puntos para tasas y porcentajes) con la variación interanual de la venta mensual de
DESAB por rubro en USD (suma móvil de 3 meses, para sacar el ruido de la facturación). Se prueban rezagos de 0 a 6 meses
(el indicador adelanta a la venta) y se informa el de mayor correlación con:
  · n (meses), n efectivo (corrige la autocorrelación de las dos series: n·(1−ρx·ρy)/(1+ρx·ρy)),
  · p con la t de Student sobre el n efectivo, ajustado por haber probado 7 rezagos (Bonferroni),
  · elasticidad (pendiente de la regresión) y si el signo coincide con el que predice la teoría.
Es «significativa» sólo con p ajustado < 0,05 y n efectivo ≥ 8. Con ~4 años de venta mensual la mayoría no lo será: la
pantalla lo dice en vez de exagerar relaciones espurias. Una relación significativa con el signo contrario a la teoría se
marca como sospechosa (lo más probable es que otra variable mueva a las dos).
"""
from __future__ import annotations

import datetime as dt
import functools
import math
import pathlib
import sqlite3

import numpy as np
import pandas as pd

import config as C
import nucleo as N
from . import fuentes as F

RUBROS = {"fitosanitarios": [1], "fertilizantes": [2], "semillas": [3], "insumos": [1, 2, 3], "combustibles": [5]}
REZAGOS = range(0, 7)
MIN_MESES = 24      # con menos de dos años de variaciones interanuales no se informa una relación

# ------------------------------------------------------------------ catálogo de indicadores
# signo: +1 a favor de DESAB si sube, −1 en contra si sube, 0 informativo. umbral: variación que se considera material
# (relativa si transf='log', en puntos si transf='dif'). peso: importancia para el balance de la campaña (1 a 3).
IND = [
    # --- granos y precios
    {"id": "soja_cosecha", "n": "Soja: futuro de cosecha (A3, Rosario)", "g": "Granos y precios", "u": "USD/t", "f": "D", "t": "log", "s": 1, "um": .05, "p": 3,
     "fuente": "a3", "rub": ["fitosanitarios", "semillas"],
     "como": "Precio que va a cobrar el productor por la soja que siembra ahora (posición mayo). Más precio = más ingreso por hectárea, más poder de compra de insumos y mejor cobranza de las cuentas a cosecha y canje. Es la variable que más mueve la demanda de fitosanitarios y semillas."},
    {"id": "maiz_cosecha", "n": "Maíz: futuro de cosecha (A3, Rosario)", "g": "Granos y precios", "u": "USD/t", "f": "D", "t": "log", "s": 1, "um": .05, "p": 3,
     "fuente": "a3", "rub": ["fertilizantes", "semillas"],
     "como": "Precio de cosecha del maíz (posición abril). El maíz es el cultivo que más fertilizante y semilla compra por hectárea: su precio decide cuánto maíz se siembra y con qué dosis de nitrógeno."},
    {"id": "trigo_cosecha", "n": "Trigo: futuro de cosecha (A3, Rosario)", "g": "Granos y precios", "u": "USD/t", "f": "D", "t": "log", "s": 1, "um": .05, "p": 2,
     "fuente": "a3", "rub": ["fertilizantes"],
     "como": "Precio de cosecha del trigo (posición diciembre): define la fina y la refertilización; lo que cobra el productor en diciembre-enero paga la cuenta de la gruesa."},
    {"id": "girasol_cosecha", "n": "Girasol: futuro de cosecha (A3, Rosario)", "g": "Granos y precios", "u": "USD/t", "f": "D", "t": "log", "s": 1, "um": .05, "p": 1,
     "fuente": "a3", "rub": ["semillas"], "como": "Precio de cosecha del girasol (posición febrero); pesa en el oeste (General Villegas, Rufino)."},
    {"id": "soja_cbot", "n": "Soja en Chicago (réplica A3 de CBOT)", "g": "Granos y precios", "u": "USD/t", "f": "D", "t": "log", "s": 1, "um": .05, "p": 1,
     "fuente": "a3", "rub": ["insumos"], "como": "Precio internacional: la diferencia con Rosario es, sobre todo, derechos de exportación y logística. Si Chicago sube y Rosario no, el productor no lo ve."},
    {"id": "maiz_cbot", "n": "Maíz en Chicago (réplica A3 de CBOT)", "g": "Granos y precios", "u": "USD/t", "f": "D", "t": "log", "s": 1, "um": .05, "p": 1,
     "fuente": "a3", "rub": ["insumos"], "como": "Referencia internacional del maíz."},
    {"id": "wb_soja", "n": "Soja internacional (Banco Mundial)", "g": "Granos y precios", "u": "USD/t", "f": "M", "t": "log", "s": 1, "um": .05, "p": 1,
     "fuente": "worldbank", "rub": ["insumos"], "como": "Serie mensual larga de la soja (sirve para medir la relación con la venta de DESAB, porque los futuros de A3 se guardan desde 2024)."},
    {"id": "wb_maiz", "n": "Maíz internacional (Banco Mundial)", "g": "Granos y precios", "u": "USD/t", "f": "M", "t": "log", "s": 1, "um": .05, "p": 1,
     "fuente": "worldbank", "rub": ["insumos"], "como": "Serie mensual larga del maíz."},
    {"id": "wb_trigo", "n": "Trigo internacional (Banco Mundial, HRW)", "g": "Granos y precios", "u": "USD/t", "f": "M", "t": "log", "s": 1, "um": .05, "p": 1,
     "fuente": "worldbank", "rub": ["insumos"], "como": "Serie mensual larga del trigo."},
    # --- insumos internacionales y relación insumo-producto
    {"id": "wb_urea", "n": "Urea (Banco Mundial, Medio Oriente)", "g": "Insumos", "u": "USD/t", "f": "M", "t": "log", "s": -1, "um": .08, "p": 2,
     "fuente": "worldbank", "rub": ["fertilizantes"],
     "como": "Precio internacional del nitrógeno. Si sube más que el grano, el productor baja la dosis: cae el volumen de fertilizantes (aunque suba el precio por tonelada que factura DESAB) y crece el capital de trabajo en stock."},
    {"id": "wb_dap", "n": "Fosfato diamónico DAP (Banco Mundial)", "g": "Insumos", "u": "USD/t", "f": "M", "t": "log", "s": -1, "um": .08, "p": 1,
     "fuente": "worldbank", "rub": ["fertilizantes"], "como": "Precio internacional del fósforo; se aplica a la siembra de soja, maíz y trigo."},
    {"id": "urea_maiz", "n": "Relación insumo-producto: kg de maíz para pagar 1 kg de urea", "g": "Insumos", "u": "kg/kg", "f": "M", "t": "log", "s": -1, "um": .08, "p": 3,
     "fuente": "worldbank", "rub": ["fertilizantes"],
     "como": "Cuántos kilos de maíz necesita vender el productor para comprar un kilo de urea (precios internacionales). Por encima de ~2,5 la fertilización se recorta; por debajo de ~2 se fertiliza a dosis plena."},
    {"id": "dap_soja", "n": "Relación insumo-producto: kg de soja para pagar 1 kg de DAP", "g": "Insumos", "u": "kg/kg", "f": "M", "t": "log", "s": -1, "um": .08, "p": 1,
     "fuente": "worldbank", "rub": ["fertilizantes"], "como": "Cuántos kilos de soja paga un kilo de fosfato. Si sube, la soja se fertiliza menos."},
    {"id": "wb_brent", "n": "Petróleo Brent (Banco Mundial)", "g": "Insumos", "u": "USD/bbl", "f": "M", "t": "log", "s": -1, "um": .10, "p": 1,
     "fuente": "worldbank", "rub": ["combustibles"],
     "como": "Mueve el precio del gasoil (costo de siembra, cosecha y flete del productor) y el de los fertilizantes nitrogenados. Para el negocio de Combustibles sube la facturación pero no el margen por litro."},
    # --- tipo de cambio
    {"id": "tc_mayorista", "n": "Dólar mayorista (BCRA, A3500)", "g": "Tipo de cambio", "u": "ARS/USD", "f": "D", "t": "log", "s": 0, "um": .05, "p": 1,
     "fuente": "bcra", "rub": ["insumos"], "como": "DESAB vende y se mide en dólares: el nivel nominal del dólar importa por cómo se mueve contra la inflación (ver tipo de cambio real) y por la brecha."},
    {"id": "itcrm", "n": "Tipo de cambio real multilateral (BCRA)", "g": "Tipo de cambio", "u": "índice", "f": "D", "t": "log", "s": 1, "um": .05, "p": 3,
     "fuente": "itcrm", "rub": ["insumos"],
     "como": "Un peso apreciado (índice bajo) encarece en dólares los sueldos, fletes y gastos en pesos de DESAB y del productor, y achica el ingreso del campo en pesos. Un tipo de cambio real más alto licúa la estructura en USD y mejora el margen del productor."},
    {"id": "brecha", "n": "Brecha cambiaria (contado con liquidación / mayorista)", "g": "Tipo de cambio", "u": "%", "f": "D", "t": "dif", "s": -1, "um": .03, "p": 2,
     "fuente": "dolares", "rub": ["insumos"],
     "como": "Con brecha alta el productor retiene granos esperando una devaluación, demora la compra y el pago de insumos y crece la mora; los proveedores acortan plazos. Brecha baja = ventas y cobranzas normales."},
    {"id": "dolar_futuro_tna", "n": "Devaluación implícita a 6 meses (dólar futuro A3, TNA)", "g": "Tipo de cambio", "u": "%", "f": "D", "t": "dif", "s": -1, "um": .03, "p": 1,
     "fuente": "a3", "rub": ["insumos"], "como": "Lo que el mercado espera que suba el dólar. Si sube mucho, el productor apura compras dolarizadas pero también se encarece la cobertura y crece el riesgo de los saldos en pesos."},
    {"id": "rem_tc_12m", "n": "Dólar mayorista esperado a 12 meses (REM del BCRA, mediana)", "g": "Tipo de cambio", "u": "ARS/USD", "f": "M", "t": "log", "s": 0, "um": .05, "p": 1,
     "fuente": "rem", "rub": ["insumos"],
     "como": "Lo que esperan los analistas que valga el dólar dentro de un año (encuesta de fin de mes del BCRA). Se compara con el dólar de hoy para obtener la devaluación esperada."},
    {"id": "rem_devaluacion_12m", "n": "Devaluación esperada a 12 meses (REM ÷ mayorista − 1)", "g": "Tipo de cambio", "u": "%", "f": "M", "t": "dif", "s": -1, "um": .03, "p": 2,
     "fuente": "rem", "rub": ["insumos"],
     "como": "Dólar esperado a 12 meses ÷ dólar mayorista del día de la encuesta − 1. Es lo que pierde en dólares un saldo en pesos que no gana interés. Comparada con la devaluación implícita del dólar futuro, la diferencia es la prima que cobra el mercado por cubrirse."},
    {"id": "carry_pesos", "n": "Rendimiento esperado de los pesos en dólares (TAMAR contra devaluación REM)", "g": "Tipo de cambio", "u": "%", "f": "M", "t": "dif", "s": 1, "um": .03, "p": 2,
     "fuente": "rem", "rub": ["insumos"],
     "como": "(1 + TEA de la TAMAR) ÷ (1 + devaluación esperada REM) − 1, con TEA = (1 + TNA × 30/365)^(365/30) − 1. Positivo: tener pesos a tasa rinde más que el dólar esperado y no conviene cubrirse con dólar futuro. Negativo: los saldos en pesos (cheques, clientes en pesos) pierden en dólares y conviene achicarlos o cubrirlos."},
    # --- tasas, crédito y riesgo
    {"id": "tasa_real", "n": "Tasa real en pesos (BADLAR contra inflación esperada REM)", "g": "Tasas y crédito", "u": "%", "f": "M", "t": "dif", "s": -1, "um": .03, "p": 3,
     "fuente": "bcra", "rub": ["insumos"],
     "como": "Costo real de financiarse en pesos. Si es alta, el productor y la distribuidora financian el capital de trabajo con proveedores (Corteva) y con DESAB en vez del banco: sube el plazo de cobro y el capital inmovilizado. Si es negativa, conviene endeudarse en pesos y adelantar compras."},
    {"id": "tamar", "n": "Tasa TAMAR de bancos privados (BCRA, TNA)", "g": "Tasas y crédito", "u": "%", "f": "D", "t": "dif", "s": -1, "um": .03, "p": 1,
     "fuente": "bcra", "rub": ["insumos"], "como": "Referencia de las tasas mayoristas; base de las líneas de DESAB y del costo del descuento de cheques."},
    {"id": "tasa_documentos", "n": "Tasa de documentos a sola firma (BCRA, TNA)", "g": "Tasas y crédito", "u": "%", "f": "M", "t": "dif", "s": -1, "um": .03, "p": 1,
     "fuente": "bcra", "rub": ["insumos"], "como": "Lo que paga una pyme por crédito de corto plazo: compite con la financiación comercial de DESAB."},
    {"id": "credito_usd", "n": "Préstamos al sector privado en dólares (BCRA, en pesos ÷ A3500)", "g": "Tasas y crédito", "u": "M USD", "f": "D", "t": "log", "s": 1, "um": .05, "p": 2,
     "fuente": "bcra", "rub": ["insumos"], "como": "Más crédito bancario al sector privado medido en dólares = más financiación disponible para el productor fuera de la cuenta corriente de DESAB."},
    {"id": "documentos_usd", "n": "Documentos y descuento de cheques al sector privado (en USD)", "g": "Tasas y crédito", "u": "M USD", "f": "D", "t": "log", "s": 1, "um": .05, "p": 1,
     "fuente": "bcra", "rub": ["insumos"], "como": "Crédito comercial de corto plazo: la forma en que el campo y las distribuidoras financian la campaña."},
    {"id": "prendarios_maq_usd", "n": "Préstamos prendarios para maquinaria (en USD)", "g": "Tasas y crédito", "u": "M USD", "f": "M", "t": "log", "s": 1, "um": .08, "p": 1,
     "fuente": "bcra", "rub": ["insumos"], "como": "Termómetro de la inversión del productor: cuando financia maquinaria, el ciclo es expansivo."},
    {"id": "riesgo_pais", "n": "Riesgo país (EMBI, puntos básicos)", "g": "Tasas y crédito", "u": "pb", "f": "D", "t": "log", "s": -1, "um": .10, "p": 2,
     "fuente": "riesgo", "rub": ["insumos"], "como": "Costo del financiamiento externo del país y de las empresas: con riesgo país bajo vuelven las líneas en dólares y bajan las tasas de prefinanciación."},
    {"id": "reservas", "n": "Reservas internacionales del BCRA", "g": "Tasas y crédito", "u": "M USD", "f": "D", "t": "log", "s": 1, "um": .05, "p": 1,
     "fuente": "bcra", "rub": ["insumos"], "como": "Más reservas = menos riesgo de controles de importación y de cambios que traben la llegada de fitosanitarios y fertilizantes importados."},
    # --- precios e inflación
    {"id": "inflacion", "n": "Inflación mensual (INDEC vía BCRA)", "g": "Precios e inflación", "u": "%", "f": "M", "t": "dif", "s": -1, "um": .005, "p": 2,
     "fuente": "bcra", "rub": ["insumos"], "como": "Con el dólar casi quieto, cada punto de inflación encarece en USD la estructura de DESAB (sueldos, fletes, servicios). Además erosiona los saldos en pesos que se cobran a plazo."},
    {"id": "rem_inflacion", "n": "Inflación esperada a 12 meses (REM del BCRA)", "g": "Precios e inflación", "u": "%", "f": "M", "t": "dif", "s": -1, "um": .02, "p": 1,
     "fuente": "bcra", "rub": ["insumos"], "como": "Lo que esperan los analistas: anticipa la presión sobre la estructura y las tasas."},
    {"id": "salario_usd", "n": "Salarios en dólares (índice INDEC ÷ A3500)", "g": "Precios e inflación", "u": "índice", "f": "M", "t": "log", "s": -1, "um": .05, "p": 2,
     "fuente": "indec", "rub": ["insumos"], "como": "Costo laboral medido en la moneda de DESAB: si sube, la estructura pesa más sobre el margen (la estructura es ~11 % de la venta)."},
    {"id": "ipim", "n": "Precios mayoristas (IPIM, INDEC)", "g": "Precios e inflación", "u": "índice", "f": "M", "t": "log", "s": 0, "um": .03, "p": 1,
     "fuente": "indec", "rub": ["insumos"], "como": "Inflación mayorista: anticipa costos de fletes, envases y servicios."},
    # --- actividad
    {"id": "emae", "n": "Actividad económica (EMAE desestacionalizado, INDEC)", "g": "Actividad", "u": "índice", "f": "M", "t": "log", "s": 1, "um": .02, "p": 1,
     "fuente": "indec", "rub": ["insumos"], "como": "Nivel general de actividad: influye sobre la cobranza, el crédito y los comercios de la zona."},
    {"id": "emae_agro", "n": "Actividad del agro (EMAE agricultura y ganadería, INDEC)", "g": "Actividad", "u": "índice", "f": "M", "t": "log", "s": 1, "um": .05, "p": 2,
     "fuente": "indec", "rub": ["insumos"], "como": "Producción del sector: sube en años de buena cosecha y cae con la sequía (2023: −40 %). Sigue a la cosecha, no a la siembra."},
    {"id": "ipi_agroquimicos", "n": "Producción industrial de agroquímicos (IPI, INDEC)", "g": "Actividad", "u": "índice", "f": "M", "t": "log", "s": 1, "um": .05, "p": 2,
     "fuente": "indec", "rub": ["fitosanitarios"], "como": "Lo que fabrica la industria local de fitosanitarios: anticipa la oferta y la demanda de la campaña."},
    {"id": "expo_primarios", "n": "Exportaciones de productos primarios (INDEC, M USD)", "g": "Actividad", "u": "M USD", "f": "M", "t": "log", "s": 1, "um": .08, "p": 1,
     "fuente": "indec", "rub": ["insumos"], "como": "Dólares que entran por granos sin industrializar: refleja volumen cosechado y precios."},
    # --- el productor: impuestos, márgenes, alquiler y grano sin vender (mercado/fuentes_agro.py)
    {"id": "dex_soja", "n": "Derechos de exportación de la soja (decretos del PEN)", "g": "El productor", "u": "%", "f": "D", "t": "dif", "s": -1, "um": .005, "p": 2,
     "fuente": "retenciones", "rub": ["fitosanitarios", "semillas"],
     "como": "Lo que el Estado le saca al precio FOB antes de que llegue al productor: cada punto de retención baja el precio en Rosario contra Chicago y su poder de compra de insumos. Escalón de los decretos (InfoLEG); el cronograma ya decretado hasta 2028 (Decreto 423/2026) está en mercado/fuentes_agro.RETENCIONES_FUTURAS."},
    {"id": "dex_maiz", "n": "Derechos de exportación del maíz (decretos del PEN)", "g": "El productor", "u": "%", "f": "D", "t": "dif", "s": -1, "um": .005, "p": 2,
     "fuente": "retenciones", "rub": ["fertilizantes", "semillas"],
     "como": "Retención del maíz en grano (NCM 1005.90.10). El maíz es el cultivo que más fertilizante y semilla compra por hectárea: una baja de retenciones agranda el área y la dosis."},
    {"id": "dex_trigo", "n": "Derechos de exportación del trigo (decretos del PEN)", "g": "El productor", "u": "%", "f": "D", "t": "dif", "s": -1, "um": .005, "p": 1,
     "fuente": "retenciones", "rub": ["fertilizantes"],
     "como": "Retención del trigo pan (NCM 1001.99.00): define la fina y la refertilización con nitrógeno."},
    {"id": "arriendo_qq", "n": "Alquiler de campo en la zona DESAB (qq de soja por ha, MAGyP)", "g": "El productor", "u": "qq/ha", "f": "M", "t": "log", "s": -1, "um": .05, "p": 2,
     "fuente": "margenes", "rub": ["insumos"],
     "como": "Promedio de Núcleo Sur, Núcleo Norte, Oeste de Bs. As.–norte de La Pampa y Sur de Córdoba en el informe trimestral de Márgenes y Resultados del MAGyP: costo del arrendamiento de la soja de primera (USD/ha) ÷ precio de la soja a cosecha. Más quintales de alquiler = menos margen del arrendatario para insumos y más riesgo de crédito."},
    {"id": "mb_soja", "n": "Margen bruto de la soja de primera, campo propio (zona DESAB, MAGyP)", "g": "El productor", "u": "USD/ha", "f": "M", "t": "dif", "s": 1, "um": 30, "p": 2,
     "fuente": "margenes", "rub": ["fitosanitarios", "semillas"],
     "como": "Ingreso neto menos gastos directos por hectárea con precios futuros a cosecha (MAGyP, promedio de las cuatro regiones de DESAB). Decide cuánto se siembra y con qué tecnología."},
    {"id": "mb_maiz", "n": "Margen bruto del maíz, campo propio (zona DESAB, MAGyP)", "g": "El productor", "u": "USD/ha", "f": "M", "t": "dif", "s": 1, "um": 30, "p": 2,
     "fuente": "margenes", "rub": ["fertilizantes", "semillas"],
     "como": "Margen bruto del maíz de primera por hectárea (MAGyP). Si cae contra la soja, se siembra menos maíz y se vende menos fertilizante y semilla."},
    {"id": "sin_comprar_soja", "n": "Soja de la campaña vigente todavía sin comprar por exportación e industria (Mt)", "g": "El productor", "u": "Mt", "f": "D", "t": "dif", "s": 1, "um": 2.0, "p": 2,
     "fuente": "compras", "rub": ["insumos"],
     "como": "Producción (MAGyP; GEA de la BCR si el MAGyP no cerró la campaña) menos las compras registradas de exportación e industria (MAGyP, Compras y DJVE, semanal). Es la caja en grano que le queda al productor para pagar y la garantía del canje. Sobrestima el stock en chacra: no descuenta consumo animal, semilla ni otros compradores."},
    {"id": "sin_comprar_maiz", "n": "Maíz de la campaña vigente todavía sin comprar por exportación e industria (Mt)", "g": "El productor", "u": "Mt", "f": "D", "t": "dif", "s": 1, "um": 2.0, "p": 1,
     "fuente": "compras", "rub": ["insumos"],
     "como": "Igual que la soja; el maíz tiene mucho consumo interno (feedlot, tambo, etanol) que estas compras no registran, así que la cifra es un techo."},
    {"id": "sin_comprar_trigo", "n": "Trigo de la campaña vigente todavía sin comprar por exportación e industria (Mt)", "g": "El productor", "u": "Mt", "f": "D", "t": "dif", "s": 1, "um": 1.0, "p": 1,
     "fuente": "compras", "rub": ["insumos"], "como": "Trigo de la campaña comercial vigente (desde diciembre) sin vender a la exportación ni a los molinos."},
    # --- crédito al productor
    {"id": "tasa_pyme_usd", "n": "Tasa de documentos a sola firma a PyMEs en dólares (BCRA, TNA)", "g": "Tasas y crédito", "u": "%", "f": "M", "t": "dif", "s": -1, "um": .01, "p": 2,
     "fuente": "tasas_agro", "rub": ["insumos"],
     "como": "Lo que cobra el banco al productor PyME por financiarse en dólares (el BCRA no publica tasas por actividad; es la línea con que se prefinancia la campaña). Compite con el plazo y el recargo de DESAB: si es baja, el productor paga contado con el banco y DESAB financia menos."},
    {"id": "tasa_pyme_ars", "n": "Tasa de documentos a sola firma a PyMEs en pesos (BCRA, TNA)", "g": "Tasas y crédito", "u": "%", "f": "M", "t": "dif", "s": -1, "um": .03, "p": 1,
     "fuente": "tasas_agro", "rub": ["insumos"], "como": "La misma línea en pesos. Contra la devaluación esperada dice si al productor le conviene endeudarse en pesos para comprar insumos en dólares."},
    # --- Brasil y China
    {"id": "brl", "n": "Real brasileño (BRL por USD, FRED)", "g": "Competencia: Brasil y China", "u": "BRL/USD", "f": "D", "t": "log", "s": -1, "um": .05, "p": 1,
     "fuente": "brasil", "rub": ["insumos"],
     "como": "Un real devaluado abarata la soja y el maíz de Brasil en dólares (compite con Argentina en los mismos destinos) y empuja hacia abajo el FOB que recibe el productor argentino."},
    {"id": "fob_brasil_soja", "n": "Soja: precio FOB de exportación de Brasil (Comexstat)", "g": "Competencia: Brasil y China", "u": "USD/t", "f": "M", "t": "log", "s": 1, "um": .05, "p": 1,
     "fuente": "brasil", "rub": ["insumos"], "como": "Valor unitario FOB de lo que exporta Brasil (NCM 12019000): el precio del competidor directo en China."},
    {"id": "fob_brasil_maiz", "n": "Maíz: precio FOB de exportación de Brasil (Comexstat)", "g": "Competencia: Brasil y China", "u": "USD/t", "f": "M", "t": "log", "s": 1, "um": .05, "p": 1,
     "fuente": "brasil", "rub": ["insumos"], "como": "Valor unitario FOB del maíz exportado por Brasil (NCM 10059010)."},
    {"id": "china_glifosato", "n": "Glifosato técnico chino (FOB de lo que importa Brasil desde China)", "g": "Competencia: Brasil y China", "u": "USD/kg", "f": "M", "t": "log", "s": -1, "um": .08, "p": 2,
     "fuente": "china_ai", "rub": ["fitosanitarios"],
     "como": "Valor unitario FOB (Comexstat) del glifosato que Brasil importa desde China: anticipa el precio de reposición de los genéricos. Si sube, sube la factura por litro pero el productor recorta dosis y DESAB inmoviliza más capital en stock (2022: de 3,4 a 11 USD/kg)."},
    {"id": "china_atrazina", "n": "Atrazina técnica china (FOB de lo que importa Brasil desde China)", "g": "Competencia: Brasil y China", "u": "USD/kg", "f": "M", "t": "log", "s": -1, "um": .08, "p": 1,
     "fuente": "china_ai", "rub": ["fitosanitarios"], "como": "Lo mismo para la atrazina (NCM 29336913), el herbicida de base del maíz."},
    # --- clima
    {"id": "lluvia_90", "n": "Lluvia de los últimos 90 días contra lo normal (zona DESAB)", "g": "Clima", "u": "%", "f": "D", "t": "dif", "s": 1, "um": .20, "p": 3,
     "fuente": "clima", "rub": ["insumos"],
     "como": "Con el perfil seco se siembra menos, se fertiliza menos y se aplica menos (2023 fue la sequía más grave en 60 años y la venta de insumos cayó fuerte). Con exceso hídrico se demoran las labores. Se compara con el promedio 2001–2025 del mismo período en cada plaza."},
]
IND_ID = {i["id"]: i for i in IND}


# ------------------------------------------------------------------ series derivadas
def _granos_ro():
    p = N.TRABAJO / "granos.sqlite"
    return sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True, timeout=30)


def _a3_rollo(producto: str, mes_cosecha: int | None) -> pd.Series:
    """Serie diaria continua: cada día, la posición de cosecha más próxima (o la más cercana si mes_cosecha es None)."""
    from granos import mercado as M
    try:
        with _granos_ro() as c:
            filas = c.execute("SELECT fecha, simbolo, ajuste FROM ajustes WHERE tipo='FUT' AND simbolo LIKE ? AND simbolo NOT LIKE '%.P/%' "
                              "AND simbolo NOT LIKE '%/DIS%' AND ajuste>0", (producto + "/%",)).fetchall()
    except Exception:
        return pd.Series(dtype=float)
    if not filas:
        return pd.Series(dtype=float)
    d = pd.DataFrame(filas, columns=["fecha", "simbolo", "ajuste"])
    d["ym"] = d.simbolo.map(M.ym)
    d = d[d.ym.notna()]
    d["fym"] = d.fecha.str[:7]
    d = d[d.ym >= d.fym]
    if mes_cosecha:
        d = d[d.ym.str[5:7].astype(int) == mes_cosecha]
    d = d.sort_values(["fecha", "ym"]).groupby("fecha").first()
    s = d["ajuste"].astype(float)
    s.index = pd.to_datetime(s.index)
    s.attrs["simbolos"] = d["simbolo"].iloc[-1] if len(d) else None
    return s


def _a3_dolar_6m() -> pd.Series:
    from granos import mercado as M
    try:
        with _granos_ro() as c:
            filas = c.execute("SELECT fecha, simbolo, tasa_implicita FROM ajustes WHERE segmento='Monedas' AND tipo='FUT' "
                              "AND simbolo GLOB 'DLR[0-9]*' AND tasa_implicita IS NOT NULL").fetchall()
    except Exception:
        return pd.Series(dtype=float)
    d = pd.DataFrame(filas, columns=["fecha", "simbolo", "tna"])
    if d.empty:
        return pd.Series(dtype=float)
    d["vence"] = pd.to_datetime(d.simbolo.map(lambda s: M.vencimiento(s)))
    d["dias"] = (d.vence - pd.to_datetime(d.fecha)).dt.days
    d = d[d.dias > 20]
    d["dist"] = (d.dias - 182).abs()
    d = d.sort_values(["fecha", "dist"]).groupby("fecha").first()
    s = d["tna"].astype(float) / 100
    s.index = pd.to_datetime(s.index)
    return s


def _s(sid: str) -> pd.Series:
    pts = F.serie(sid)
    if not pts:
        return pd.Series(dtype=float)
    s = pd.Series([v for _, v in pts], index=pd.to_datetime([f for f, _ in pts]), dtype=float)
    return s[~s.index.duplicated()].sort_index()


def _mensual(s: pd.Series) -> pd.Series:
    if s.empty:
        return s
    m = s.resample("MS").mean()
    return m.dropna()


def _lluvia_90() -> tuple[pd.Series, dict]:
    """Anomalía de la lluvia de 90 días (promedio de las plazas): (lluvia 90 d / normal 2001–2025 del mismo período) − 1."""
    anomalias, detalle = [], {}
    for p in F.PLAZAS_GEO:
        s = _s(f"clima_lluvia:{p}")
        if s.empty:
            continue
        s = s.asfreq("D").fillna(0.0)
        r90 = s.rolling(90).sum()
        base = r90[(r90.index.year >= 2001) & (r90.index.year <= 2025)]
        normal = base.groupby(base.index.dayofyear).mean()
        norm = pd.Series(normal.reindex(r90.index.dayofyear).values, index=r90.index)
        an = (r90 / norm - 1).dropna()
        an = an[an.index >= "2019-01-01"]
        anomalias.append(an.rename(p))
        r30 = s.rolling(30).sum(); b30 = r30[(r30.index.year >= 2001) & (r30.index.year <= 2025)]
        n30 = b30.groupby(b30.index.dayofyear).mean()
        u = s.index[-1]
        pr = F.serie(f"clima_pronostico:{p}")
        detalle[p] = {"lluvia_90": float(r90.iloc[-1]), "normal_90": float(norm.iloc[-1]), "anomalia_90": float(an.iloc[-1]) if len(an) else None,
                      "lluvia_30": float(r30.iloc[-1]), "normal_30": float(n30.loc[u.dayofyear]),
                      "hasta": u.strftime("%Y-%m-%d"), "pronostico_7d": float(sum(v for _, v in pr)) if pr else None,
                      "lat": F.PLAZAS_GEO[p]["lat"], "lon": F.PLAZAS_GEO[p]["lon"]}
    if not anomalias:
        return pd.Series(dtype=float), {}
    return pd.concat(anomalias, axis=1).mean(1), detalle


@functools.lru_cache(maxsize=4)
def _series(sello: str) -> dict:
    """Todas las series del catálogo (diarias o mensuales) como pd.Series. `sello` invalida la caché al bajar datos nuevos."""
    tc = _s("bcra_tc_mayorista")
    tcm = _mensual(tc)
    out = {}
    out["soja_cosecha"] = _a3_rollo("SOJ.ROS", 5)
    out["maiz_cosecha"] = _a3_rollo("MAI.ROS", 4)
    out["trigo_cosecha"] = _a3_rollo("TRI.ROS", 12)
    out["girasol_cosecha"] = _a3_rollo("GIR.ROS", None)
    out["soja_cbot"] = _a3_rollo("SOY.CME", None)
    out["maiz_cbot"] = _a3_rollo("CRN.CME", None)
    out["dolar_futuro_tna"] = _a3_dolar_6m()
    for k in ("wb_soja", "wb_maiz", "wb_trigo", "wb_urea", "wb_dap", "wb_brent"):
        out[k] = _s(k)
    out["urea_maiz"] = (out["wb_urea"] / out["wb_maiz"]).dropna()
    out["dap_soja"] = (out["wb_dap"] / out["wb_soja"]).dropna()
    out["tc_mayorista"] = tc
    out["itcrm"] = _s("bcra_itcrm")
    ccl = _s("usd_ccl")
    out["brecha"] = (ccl / tc.reindex(ccl.index).ffill() - 1).dropna()
    bad = _mensual(_s("bcra_badlar")) / 100
    rem = _s("bcra_rem_inflacion_12m") / 100
    rem.index = rem.index.to_period("M").to_timestamp()
    out["tasa_real"] = ((1 + bad) / (1 + rem.reindex(bad.index)) - 1).dropna()
    out["tamar"] = _s("bcra_tamar") / 100
    # REM: dólar esperado a 12 meses (fecha de la encuesta, fin de mes) contra el mayorista de ese día
    rtc = _s("rem_tc_12m")
    if not rtc.empty and not tc.empty:
        spot = tc.reindex(tc.index.union(rtc.index)).ffill().reindex(rtc.index)
        dev = (rtc / spot - 1).dropna()
        tea = (1 + out["tamar"].reindex(out["tamar"].index.union(dev.index)).ffill().reindex(dev.index) * 30 / 365) ** (365 / 30) - 1
        carry = ((1 + tea) / (1 + dev) - 1).dropna()
        for k, s in (("rem_tc_12m", rtc), ("rem_devaluacion_12m", dev), ("carry_pesos", carry)):
            s = s.copy(); s.index = s.index.to_period("M").to_timestamp()
            out[k] = s
    else:
        out["rem_tc_12m"] = out["rem_devaluacion_12m"] = out["carry_pesos"] = pd.Series(dtype=float)
    out["tasa_documentos"] = _s("bcra_tasa_documentos") / 100
    out["tasa_documentos"].index = out["tasa_documentos"].index.to_period("M").to_timestamp()
    pr = _s("bcra_prestamos_privados")
    out["credito_usd"] = (pr / tc.reindex(pr.index).ffill()).dropna()
    doc = _s("bcra_documentos_firma").add(_s("bcra_documentos_descuento"), fill_value=0)
    out["documentos_usd"] = (doc / tc.reindex(doc.index).ffill()).dropna()
    pm = _s("bcra_prendarios_maquinaria"); pm.index = pm.index.to_period("M").to_timestamp()
    out["prendarios_maq_usd"] = (pm / tcm.reindex(pm.index)).dropna()
    out["riesgo_pais"] = _s("riesgo_pais")
    out["reservas"] = _s("bcra_reservas")
    inf = _s("bcra_inflacion_mensual") / 100; inf.index = inf.index.to_period("M").to_timestamp()
    out["inflacion"] = inf
    out["rem_inflacion"] = rem
    sal = _s("indec_salarios")
    out["salario_usd"] = (sal / tcm.reindex(sal.index)).dropna() * 1000
    out["ipim"] = _s("indec_ipim")
    out["emae"] = _s("indec_emae")
    out["emae_agro"] = _s("indec_emae_agro")
    out["ipi_agroquimicos"] = _s("indec_ipi_agroquimicos")
    out["expo_primarios"] = _s("indec_expo_primarios")
    # el productor (mercado/fuentes_agro.py): retenciones, márgenes y alquiler en la zona, grano sin comprar
    for g in ("soja", "maiz", "trigo"):
        out[f"dex_{g}"] = _s(f"dex_{g}")
        out[f"sin_comprar_{g}"] = _s(f"agro_sin_comprar:{g}")
    from .fuentes_agro import REGIONES_DESAB

    def _zona(ids: list[str]) -> pd.Series:
        """Promedio simple de las cuatro regiones de DESAB; sólo los informes que traen las cuatro (si no, cambia la mezcla)."""
        cols = [_s(i).rename(i) for i in ids]
        if any(c.empty for c in cols):
            return pd.Series(dtype=float)
        return pd.concat(cols, axis=1).dropna(how="any").mean(1)
    out["arriendo_qq"] = _zona([f"magyp_arriendo_qq:{r}" for r in REGIONES_DESAB])
    out["mb_soja"] = _zona([f"magyp_mb:{r}:soja1" for r in REGIONES_DESAB])
    out["mb_maiz"] = _zona([f"magyp_mb:{r}:maiz" for r in REGIONES_DESAB])
    out["tasa_pyme_usd"] = _s("bcra_tasa_doc_pyme_usd") / 100
    out["tasa_pyme_ars"] = _s("bcra_tasa_doc_pyme_ars") / 100
    for k in ("tasa_pyme_usd", "tasa_pyme_ars"):
        out[k].index = out[k].index.to_period("M").to_timestamp()
    out["brl"] = _s("fred_brl_usd")
    out["fob_brasil_soja"] = _s("brasil_fob:soja")
    out["fob_brasil_maiz"] = _s("brasil_fob:maiz")
    out["china_glifosato"] = _s("china_ai:glifosato")
    out["china_atrazina"] = _s("china_ai:atrazina")
    ll, det = _lluvia_90()
    out["lluvia_90"] = ll
    out["_clima"] = det
    out["_simbolos"] = {k: out[k].attrs.get("simbolos") for k in ("soja_cosecha", "maiz_cosecha", "trigo_cosecha", "girasol_cosecha", "soja_cbot", "maiz_cbot")}
    return out


def sello() -> str:
    with F.con() as c:
        r = c.execute("SELECT MAX(ultimo_ok) FROM fuentes_estado").fetchone()
    try:
        with _granos_ro() as g:
            a = g.execute("SELECT MAX(fecha) FROM ajustes").fetchone()[0]
    except Exception:
        a = None
    return f"{r[0] if r else ''}|{a}"


def series() -> dict:
    return _series(sello())


# ------------------------------------------------------------------ venta de DESAB por rubro (USD por mes)
def venta_mensual(R: dict) -> pd.DataFrame:
    v = R["ventas"].copy()
    v["ym"] = v["ym"].astype(str)
    ult = max(v.ym)
    gen = str(R.get("generado") or "")[:7]
    if ult >= gen:      # el mes en curso está incompleto
        v = v[v.ym < gen]
    v["rub"] = v["rub"].astype(int)
    out = {}
    for k, rr in RUBROS.items():
        out[k] = v[v.rub.isin(rr)].groupby("ym").usd.sum()
    d = pd.DataFrame(out).fillna(0.0)
    d.index = pd.to_datetime(d.index + "-01")
    return d.sort_index()


# ------------------------------------------------------------------ estadística
def _yoy(s: pd.Series, transf: str) -> pd.Series:
    if transf == "log":
        s = s[s > 0]
        return (np.log(s) - np.log(s.shift(12))).dropna()
    return (s - s.shift(12)).dropna()


def _ar1(x: np.ndarray) -> float:
    if len(x) < 4:
        return 0.0
    a = x - x.mean()
    d = (a[:-1] * a[1:]).sum() / ((a * a).sum() or 1)
    return float(max(min(d, 0.99), -0.99))


def relacion(ind: pd.Series, venta: pd.Series, transf: str, signo: int) -> dict | None:
    """Correlación de la variación interanual del indicador (mensual) con la de la venta (suma móvil de 3 meses)."""
    from scipy import stats
    if ind.empty or venta.empty:
        return None
    x = _yoy(_mensual(ind) if len(ind) > 400 or ind.index.to_series().diff().dt.days.median() < 20 else ind, transf)
    v3 = venta.rolling(3).sum()
    y = _yoy(v3[v3 > 0], "log")
    mejor = None
    for k in REZAGOS:
        xs = x.copy(); xs.index = xs.index + pd.DateOffset(months=k)
        j = pd.concat([xs.rename("x"), y.rename("y")], axis=1).dropna()
        n = len(j)
        if n < MIN_MESES or j.x.std() == 0 or j.y.std() == 0:
            continue
        r = float(np.corrcoef(j.x, j.y)[0, 1])
        if mejor is None or abs(r) > abs(mejor["r"]):
            rx, ry = _ar1(j.x.values), _ar1(j.y.values)
            ne = max(3.0, n * (1 - rx * ry) / (1 + rx * ry))
            t = r * math.sqrt(max(ne - 2, 1) / max(1 - r * r, 1e-9))
            p = float(2 * stats.t.sf(abs(t), max(ne - 2, 1)))
            pend = float(np.polyfit(j.x, j.y, 1)[0])
            mejor = {"rezago": k, "r": r, "n": n, "n_ef": round(ne, 1), "p": p, "p_aj": min(1.0, p * len(REZAGOS)), "elasticidad": pend,
                     "desde": j.index[0].strftime("%Y-%m"), "hasta": j.index[-1].strftime("%Y-%m")}
    if not mejor:
        return {"corta": True, "lectura": f"Historia corta: menos de {MIN_MESES} meses de variación interanual en común con la venta; no se mide."}
    mejor["significativa"] = mejor["p_aj"] < 0.05 and mejor["n_ef"] >= 8
    mejor["coherente"] = (signo == 0) or (np.sign(mejor["r"]) == signo)
    if mejor["significativa"] and not mejor["coherente"]:
        mejor["lectura"] = "Significativa pero con el signo contrario al que predice la teoría: probablemente otra variable mueve a las dos (espuria)."
    elif mejor["significativa"]:
        mejor["lectura"] = (f"Cuando el indicador {'sube' if mejor['r'] > 0 else 'baja'} 10 % interanual, la venta se mueve {mejor['elasticidad'] * 10:+.1f} % "
                            f"interanual {mejor['rezago']} meses después" if transf == "log" else
                            f"Cada punto de suba del indicador se asocia con {mejor['elasticidad'] / 100 * 100:+.2f} % de venta interanual {mejor['rezago']} meses después")
    else:
        mejor["lectura"] = f"Sin evidencia estadística con {mejor['n']} meses (n efectivo {mejor['n_ef']}): la influencia es la que dice la teoría, no se puede medir todavía."
    return mejor


# ------------------------------------------------------------------ indicadores: evolución, variación y semáforo
def _valor_en(s: pd.Series, fecha: pd.Timestamp) -> float | None:
    a = s[s.index <= fecha]
    return float(a.iloc[-1]) if len(a) else None


def _cambio(a, b, transf):
    if a is None or b is None:
        return None
    if transf == "log":
        return (a / b - 1) if b else None
    return a - b


def _estado(ind: dict, s: pd.Series, cambio: float | None) -> tuple[str, str]:
    """a favor / en contra / neutro, con la razón."""
    if ind["id"] == "lluvia_90" and len(s):
        v = float(s.iloc[-1])
        if v < -0.30:
            return "en_contra", f"Lluvia {v:+.0%} contra lo normal: perfil seco, riesgo de siembra y aplicaciones más chicas."
        if v > 0.60:
            return "neutro", f"Lluvia {v:+.0%} contra lo normal: exceso, puede demorar labores."
        if v >= -0.10:
            return "a_favor", f"Lluvia {v:+.0%} contra lo normal: buena humedad para sembrar y aplicar."
        return "neutro", f"Lluvia {v:+.0%} contra lo normal: algo por debajo, sin alarma."
    if ind["id"] == "brecha" and len(s):
        v = float(s.iloc[-1])
        if v > 0.15:
            return "en_contra", f"Brecha de {v:.0%}: incentiva retener granos y demorar pagos."
        if v < 0.05:
            return "a_favor", f"Brecha de {v:.1%}: el productor vende y paga con normalidad."
    if ind["id"] == "urea_maiz" and len(s):
        v = float(s.iloc[-1])
        if v > 2.5:
            return "en_contra", f"{v:.2f} kg de maíz por kg de urea: relación cara, se recortan dosis."
        if v < 2.0:
            return "a_favor", f"{v:.2f} kg de maíz por kg de urea: relación barata, se fertiliza a dosis plena."
    if ind["id"] == "tasa_real" and len(s):
        v = float(s.iloc[-1])
        if v > 0.08:
            return "en_contra", f"Tasa real de {v:.1%}: financiarse en pesos es caro; la cadena se financia con proveedores y con DESAB."
        if v < 0:
            return "a_favor", f"Tasa real de {v:.1%}: crédito en pesos barato."
    if cambio is None or ind["s"] == 0:
        return "neutro", "Indicador informativo (su efecto depende de otras variables)." if ind["s"] == 0 else "Sin dato para comparar con un año atrás."
    if abs(cambio) < ind["um"]:
        return "neutro", "Cambio interanual chico: no mueve la aguja."
    bueno = (cambio > 0) == (ind["s"] > 0)
    return ("a_favor" if bueno else "en_contra"), ("Se movió en la dirección que favorece a DESAB." if bueno else "Se movió en la dirección que perjudica a DESAB.")


def _fmt(v, u):
    if v is None:
        return "–"
    if u == "%":
        return f"{v * 100:.1f} %".replace(".", ",")
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


_cache_ind: dict = {}


def indicadores(R: dict | None, con_series: bool = False, ids: list[str] | None = None) -> dict:
    k = (sello(), (R or {}).get("generado"), con_series, tuple(ids or ()))
    if k not in _cache_ind:
        if len(_cache_ind) > 20:
            _cache_ind.clear()
        _cache_ind[k] = _indicadores(R, con_series, ids)
    return _cache_ind[k]


def _indicadores(R: dict | None, con_series: bool = False, ids: list[str] | None = None) -> dict:
    S = series()
    venta = venta_mensual(R) if R else pd.DataFrame()
    v12 = {k: float(venta[k].iloc[-12:].sum()) for k in venta.columns} if len(venta) else {}
    out = []
    for ind in IND:
        if ids and ind["id"] not in ids:
            continue
        s = S.get(ind["id"], pd.Series(dtype=float))
        s = s.dropna() if isinstance(s, pd.Series) else pd.Series(dtype=float)
        if s.empty:
            out.append({**{k: ind[k] for k in ("id", "n", "g", "u", "f", "s", "p", "como", "fuente", "rub")}, "sin_datos": True,
                        "estado": "neutro", "razon": "La fuente no devolvió datos todavía."})
            continue
        u = s.index[-1]
        ult = float(s.iloc[-1])
        diaria = ind["f"] == "D"
        hace_mes = _valor_en(s, u - pd.Timedelta(days=30) if diaria else u - pd.DateOffset(months=1))
        hace_anio = _valor_en(s, u - pd.Timedelta(days=365) if diaria else u - pd.DateOffset(months=12))
        c_mes, c_anio = _cambio(ult, hace_mes, ind["t"]), _cambio(ult, hace_anio, ind["t"])
        est, razon = _estado(ind, s, c_anio)
        rels = {}
        if len(venta):
            for rub in ind["rub"] + ([] if "insumos" in ind["rub"] else ["insumos"]):
                if rub in venta:
                    r = relacion(s, venta[rub], ind["t"], ind["s"])
                    if r:
                        rels[rub] = r
        # impacto cuantificado sólo con relación significativa y coherente
        impacto = None
        rels = {k: r for k, r in rels.items() if not r.get("corta")} or {k: r for k, r in list(rels.items())[:1]}
        sig = [(k, r) for k, r in rels.items() if r.get("significativa") and r.get("coherente")]
        if sig and c_anio is not None:
            k, r = max(sig, key=lambda x: abs(x[1]["r"]))
            ch = math.log1p(c_anio) if ind["t"] == "log" and c_anio > -1 else c_anio
            pct = r["elasticidad"] * ch
            impacto = {"rubro": k, "pct": pct, "usd": pct * v12.get(k, 0.0), "rezago": r["rezago"], "venta_12m": v12.get(k, 0.0)}
        o = {**{k: ind[k] for k in ("id", "n", "g", "u", "f", "t", "s", "p", "um", "como", "fuente", "rub")},
             "ultimo": ult, "fecha": u.strftime("%Y-%m-%d"), "hace_mes": hace_mes, "hace_anio": hace_anio, "var_mes": c_mes, "var_anio": c_anio,
             "estado": est, "razon": razon, "relaciones": rels, "impacto": impacto, "simbolo": S["_simbolos"].get(ind["id"]),
             "puntos": len(s), "desde": s.index[0].strftime("%Y-%m-%d")}
        if con_series:
            corte = u - pd.Timedelta(days=3 * 365)
            ss = s[s.index >= corte]
            o["serie"] = [[d.strftime("%Y-%m-%d"), float(v)] for d, v in ss.items()]
            m = _mensual(s) if diaria else s
            o["mensual"] = [[d.strftime("%Y-%m"), float(v)] for d, v in m[m.index >= "2019-01-01"].items()]
        out.append(o)
    return {"indicadores": out, "venta_12m": v12, "clima": S.get("_clima", {}),
            "venta_mensual": {k: [[d.strftime("%Y-%m"), float(v)] for d, v in venta[k].items()] for k in venta.columns} if len(venta) else {}}


def tablero(R: dict | None) -> dict:
    """Semáforos de la próxima campaña, balance ponderado y los impactos medidos."""
    I = indicadores(R)
    inds = [i for i in I["indicadores"] if not i.get("sin_datos")]
    pts = {"a_favor": 0, "en_contra": 0, "neutro": 0}
    for i in inds:
        pts[i["estado"]] += i["p"]
    tot = sum(pts.values()) or 1
    bal = (pts["a_favor"] - pts["en_contra"]) / tot
    grupos = {}
    for i in I["indicadores"]:
        grupos.setdefault(i["g"], []).append(i)
    imp = sorted([i for i in inds if i.get("impacto")], key=lambda i: -abs(i["impacto"]["usd"]))
    lectura = ("El entorno juega a favor de la campaña" if bal > 0.15 else "El entorno juega en contra de la campaña" if bal < -0.15
               else "El entorno está parejo: hay tantas fuerzas a favor como en contra")
    claves = sorted(inds, key=lambda i: (-i["p"], i["estado"] != "en_contra"))[:8]
    return {"balance": bal, "puntos": pts, "lectura": lectura, "grupos": grupos, "impactos": imp, "claves": claves,
            "venta_12m": I["venta_12m"], "clima": I["clima"], "metodo": __doc__, "presupuesto": seguimiento_presupuesto()}


# ------------------------------------------------------------------ granos: curvas, relación insumo-producto, poder de compra
def granos(gasto_ha: dict, rindes: dict) -> dict:
    from granos import mercado as M
    S = series()
    fecha = M.fecha_ajuste()
    out = {"fecha": fecha, "curvas": {}, "curvas_mes": {}, "cosecha": {}, "dolar": None, "poder": [], "insumo_producto": []}
    if fecha:
        fm = M.fecha_anterior(fecha, 30)
        for g in ("Soja", "Maíz", "Trigo", "Girasol"):
            out["curvas"][g] = [{"simbolo": f["simbolo"], "ym": f["ym"], "ajuste": f["ajuste"], "ia": f.get("interes_abierto")} for f in M.curva(g, fecha)]
            out["curvas_mes"][g] = [{"ym": f["ym"], "ajuste": f["ajuste"]} for f in M.curva(g, fm)] if fm else []
        out["fecha_mes"] = fm
        try:
            d = M.dolar(fecha)
            out["dolar"] = {"fecha": d["fecha"], "contado": d["contado_implicito"],
                            "curva": [{"simbolo": f["simbolo"], "ym": f["ym"], "ajuste": f["ajuste"], "tna": f["tna"], "deval_acum": f["deval_acum"]} for f in d["curva"]]}
        except Exception:
            pass
    for k in ("soja_cosecha", "maiz_cosecha", "trigo_cosecha", "girasol_cosecha", "soja_cbot", "maiz_cbot"):
        s = S.get(k)
        if s is not None and len(s):
            out["cosecha"][k] = {"serie": [[d.strftime("%Y-%m-%d"), float(v)] for d, v in s.items()], "simbolo": S["_simbolos"].get(k)}
    # poder de compra: ingreso por hectárea con el precio de cosecha y el rinde medio de la zona contra el gasto en insumos
    for cult, k, cg in (("Soja de primera", "soja_cosecha", "soja 1ra"), ("Soja de segunda", "soja_cosecha", "soja 2da"),
                        ("Maíz", "maiz_cosecha", "maíz"), ("Trigo", "trigo_cosecha", "trigo total")):
        s = S.get(k)
        rin = rindes.get(cg)
        reg = gasto_ha.get("regiones") or {}
        g = ((reg.get("Núcleo Sur") or next(iter(reg.values()), {})).get(cg) if reg else (gasto_ha.get("cultivos") or {}).get(cg)) or {}
        gt = sum(float(v or 0) for v in g.values())
        if s is None or not len(s) or not rin or not gt:
            continue
        p0 = float(s.iloc[-1]); p1 = _valor_en(s, s.index[-1] - pd.Timedelta(days=365))
        ing = p0 * rin / 1000
        out["poder"].append({"cultivo": cult, "precio": p0, "precio_hace_anio": p1, "rinde_kg_ha": rin, "ingreso_ha": ing, "insumos_ha": gt,
                             "veces": ing / gt, "veces_hace_anio": (p1 * rin / 1000 / gt) if p1 else None,
                             "qq_insumos": gt / p0 * 10 if p0 else None})
    for k, nom in (("urea_maiz", "kg de maíz por kg de urea"), ("dap_soja", "kg de soja por kg de DAP")):
        s = S.get(k)
        if s is not None and len(s):
            out["insumo_producto"].append({"id": k, "n": nom, "ultimo": float(s.iloc[-1]), "fecha": s.index[-1].strftime("%Y-%m"),
                                           "hace_anio": _valor_en(s, s.index[-1] - pd.DateOffset(months=12)),
                                           "promedio_10a": float(s[s.index >= s.index[-1] - pd.DateOffset(years=10)].mean()),
                                           "serie": [[d.strftime("%Y-%m"), float(v)] for d, v in s[s.index >= "2015-01-01"].items()]})
    # con el precio local de A3: urea internacional ÷ maíz de cosecha
    u, m = S.get("wb_urea"), S.get("maiz_cosecha")
    if u is not None and len(u) and m is not None and len(m):
        out["urea_maiz_local"] = {"valor": float(u.iloc[-1]) / float(m.iloc[-1]), "urea": float(u.iloc[-1]), "maiz": float(m.iloc[-1]),
                                  "nota": "Urea internacional del mes (sin flete ni impuestos) ÷ maíz de cosecha en Rosario: la relación en chacra es más cara."}
    return out


def rindes_zona(deptos: list[str]) -> dict:
    """Rinde medio (kg/ha) de las 5 últimas campañas en los departamentos de la zona, ponderado por área cosechada."""
    if not deptos:
        return {}
    q = ",".join("?" * len(deptos))
    with F.con() as c:
        camps = [r[0] for r in c.execute("SELECT DISTINCT campania FROM estimaciones ORDER BY campania DESC LIMIT 5")]
        if not camps:
            return {}
        qc = ",".join("?" * len(camps))
        filas = c.execute(f"SELECT cultivo, SUM(produccion), SUM(cosechada) FROM estimaciones WHERE depto_id IN ({q}) AND campania IN ({qc}) "
                          "GROUP BY cultivo", (*deptos, *camps)).fetchall()
    return {cu: (p / a * 1000 if a else None) for cu, p, a in filas}


# ------------------------------------------------------------------ escenario macro del presupuesto contra lo que pasa
def seguimiento_presupuesto() -> dict | None:
    try:
        from presupuesto_org.estimacion import MACRO_DEFECTO as MD
    except Exception:
        return None
    tc = _mensual(_s("bcra_tc_mayorista"))
    inf = _s("bcra_inflacion_mensual") / 100; inf.index = inf.index.to_period("M").to_timestamp()
    tam = _mensual(_s("bcra_tamar")) / 100
    filas = []
    for m, v in sorted((MD.get("meses") or {}).items()):
        t = pd.Timestamp(m + "-01")
        filas.append({"mes": m, "tc_ppto": v.get("tc"), "tc_real": float(tc[t]) if t in tc.index else None,
                      "inflacion_ppto": v.get("inflacion"), "inflacion_real": float(inf[t]) if t in inf.index else None,
                      "tamar_ppto": v.get("tamar"), "tamar_real": float(tam[t]) if t in tam.index else None})
    return {"fuente": MD.get("fuente"), "meses": filas}
