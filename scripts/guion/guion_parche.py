# -*- coding: utf-8 -*-
"""Aplica a guion_datos.py los cambios de la versión de 37 láminas (idempotente)."""
p = "guion_datos.py"
t = open(p, encoding="utf-8").read()

R = [
    ("(34 láminas)", "(37 láminas)"),
    ("láminas 6, 11, 12, 29, 30 y 31", "láminas 7, 12, 13, 32, 33 y 34"),
    ("láminas 6, 12, 25, 30 y 31", "láminas 7, 13, 26, 33 y 34"),
    ("o volver y usar la lámina 29.", "o volver y usar la lámina 32."),
    ('("Apertura", "1 a 3", "8 min")', '("Apertura", "1 a 4", "10 min")'),
    ('("Etapa 1 · ¿Qué pasó?", "4 a 9", "14 min")', '("Etapa 1 · ¿Qué pasó?", "5 a 10", "14 min")'),
    ('("Etapa 2 · ¿Por qué pasó?", "10 a 17", "18 min")', '("Etapa 2 · ¿Por qué pasó?", "11 a 18", "18 min")'),
    ('("Etapa 3 · ¿Qué es muy probable que pase?", "18 a 23", "14 min")', '("Etapa 3 · ¿Qué es muy probable que pase?", "19 a 24", "14 min")'),
    ('("Etapa 4 · ¿Qué proponemos? (presupuesto, caja y metas)", "24 a 33", "24 min")', '("Etapa 4 · ¿Qué proponemos? (decisiones, Granos, automatización, presupuesto, caja y metas)", "25 a 36", "31 min")'),
    ('("Cierre y decisiones", "34", "4 min")', '("Cierre y decisiones", "37", "4 min")'),
]
for a, b in R:
    if a in t:
        t = t.replace(a, b)
    elif b not in t:
        raise SystemExit("no encontré: " + a[:60])

# Preparación: el link, la tablet y el respaldo sin conexión
extra = '''    "Para presentar por link (o desde la tablet): abrir el link de la plataforma seguido de /static/presentacion/etapas.html, ingresar con el usuario propio y apretar F. Mientras la plataforma esté en la PC de JPR el link es provisorio (https://jpr.tail54cdbc.ts.net:8443) y sólo anda con la PC prendida, la VPN conectada y el servidor corriendo; desde el martes pasa a ser el link del servidor de DESAB.",
    "Respaldo sin internet ni VPN: la carpeta Tablet_DESAB_AAAAMMDD trae la presentación en un solo HTML con los datos adentro (abre con Chrome en la tablet), las láminas en PDF y la memoria razonada. Las aperturas que no se guardaron avisan que necesitan la plataforma.",
'''
marca = '    "Tener impreso este guion y la hoja de cifras clave del anexo.",\n'
if extra.strip()[:60] not in t:
    assert marca in t
    t = t.replace(marca, marca + extra, 1)

# Aplicar las láminas nuevas antes del glosario
gancho = "GLOSARIO = ["
bloque = "from guion_nuevas import aplicar\naplicar(L)\n\n"
if bloque not in t:
    t = t.replace(gancho, bloque + gancho, 1)

# Cifras clave nuevas
cif = '''    ("Granos (1/11)", "29,7 % de la venta · carry cubierto positivo 2,7 % de los días · 260 mil t para EVA ≥ 0 (hoy 177 mil)"),
    ("Automatización del cierre (4.13)", "24.055 h/año · 10.135 h netas liberadas · palanca 247.800 USD · +0,12 M de EVA por año"),
    ("Presupuesto v6 (borrador)", "EVA +0,04 M contra meta +0,035 · 16 de 18 objetivos"),
'''
marca2 = '    ("Pedido de información", "37 de 56 respondidas"),'
if "Granos (1/11)" not in t:
    assert marca2 in t
    t = t.replace(marca2, cif + marca2, 1)

open(p, "w", encoding="utf-8").write(t)
print("ok")
