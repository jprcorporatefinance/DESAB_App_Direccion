# -*- coding: utf-8 -*-
"""Guion: tres láminas nuevas (entregables, granos, automatización) y la renumeración.
Se aplica al final de guion_datos.py con:  from guion_nuevas import aplicar; aplicar(L)"""

ENTREGABLES = dict(
    id="entregables", etapa="Apertura", titulo="Qué se entrega", dur="2 min",
    objetivo="Que la Dirección sepa qué recibe y para qué sirve cada pieza: la memoria para leer, la plataforma para trabajar, la presentación para decidir y un informe por tarea.",
    decir=[
        "Antes de entrar en las preguntas, una aclaración sobre qué les entregamos, porque son cuatro piezas y conviene saber para qué sirve cada una.",
        "La memoria razonada, de doscientas veintidós páginas, es el documento para leer con calma: once capítulos, y cada número tiene su fórmula y su interpretación económica. Es el respaldo de todo lo que van a escuchar hoy.",
        "La plataforma de gestión es la herramienta que se usa todos los meses: lee el sistema de la empresa en sólo lectura y convierte cada análisis en presupuesto, caja y control. Esta presentación es la que usamos para decidir, y cada lámina abre su pantalla en la plataforma.",
        "Y por último, un informe por cada una de las cincuenta tareas, organizado en las cuatro etapas y las trece semanas del cronograma que vieron recién. Todas las piezas salen de la misma fuente, así que las cifras coinciden. Si alguna difiere (por ejemplo, la memoria trata el crédito de proveedores sin costo explícito y la plataforma lo trata como deuda) vale la de la plataforma, y la memoria explica la diferencia.",
    ],
    mostrar=["[Señalar las cuatro tarjetas de izquierda a derecha.]", "[No hacer clic todavía: pasar con →.]"],
    app=["Botón «▸ APP Entregables por etapa»: mostrar que cada tarea (1.1 a 4.13) tiene su informe y su estado.", "Volver con «◀ Volver a la presentación»."],
    puente="«Con eso claro, entremos en la primera pregunta: ¿qué pasó?»",
    preguntas=[("¿Cuál es el documento oficial?", "La memoria razonada es el documento de respaldo y la plataforma es la fuente viva de las cifras. Si difieren porque la plataforma se actualizó con el ERP, vale la plataforma.")],
)

GRANOS = dict(
    id="granos", etapa="Etapa 4 · ¿Qué proponemos?", titulo="Granos: servicio y escala", dur="3 min",
    objetivo="Que el Directorio entienda que Granos no se arregla con arbitraje de carry sino con servicio y escala, y qué hay que vender y qué no.",
    decir=[
        "Una conclusión sobre Granos, que es casi un tercio de la venta: el veintinueve coma siete por ciento en el ejercicio 26. Hay una idea muy instalada: que con los futuros se puede ganar un arbitraje sin riesgo de precio. Lo medimos con los datos de DESAB y con la bibliografía de la consultoría, y no se sostiene.",
        "El carry cubierto, entre 2020 y 2026, sólo fue positivo el dos coma siete por ciento de los días con la valla de la mesa cubierta, y el cero coma tres con el costo de capital de la empresa. La curva estuvo invertida más de la mitad de los días.",
        "Probamos además modelos de pronóstico, entre ellos una red neuronal: fuera de muestra, en 2025 y 2026, ninguno le ganó a la regla simple de trabar hoy. Y aun con una previsión perfecta, la mejora sería de apenas trece centavos de dólar por tonelada.",
        "Entonces, ¿qué sí? Granos es un negocio de servicio y de volumen contra un costo fijo. Con las palancas (comisión, servicios, originación cubierta y el carry cuando es positivo) y una estructura veinticinco por ciento más chica, el EVA queda en menos cero coma cuarenta y cinco con las ciento setenta y siete mil toneladas de hoy. Con doscientas sesenta mil toneladas llega a cero, y con trescientas mil el retorno es de casi dieciséis por ciento.",
        "Una advertencia: el recargo del canje no es de Granos; remunera el capital de los deudores y no hay que sumárselo a la mesa. Y decimos con honestidad lo que falta: las ofertas diarias de los exportadores y los bienes de uso de Granos.",
    ],
    mostrar=["[Señalar las cuatro cifras de la izquierda y después las dos tarjetas de la derecha: «Qué sí» y «Qué no».]", "[No prometer la escala: es una condición, no una proyección.]"],
    app=["Botón «▸ APP Granos: cobertura y rentabilidad»: mostrar si las posiciones están calzadas y qué gana el treinta por ciento de la venta.", "Botón «▸ APP Canje y cosecha»: los quintales a cobrar en granos por cosecha, cliente y plaza.", "Volver."],
    puente="«Y en valor de la empresa, el plan se ve así.»",
    preguntas=[("¿Entonces cerramos Granos?", "No: lo que decimos es que Granos tiene que ser un negocio de servicio y de escala, no de spread. Con las palancas y 260 mil toneladas llega a cero; con 300 mil, a casi 16 % de retorno."),
               ("¿Y si un modelo mejor pronostica los precios?", "Ni con una previsión perfecta la mejora supera los 13 centavos de dólar por tonelada sobre trabar hoy. No hay ahí un negocio.")],
)

AUTOMATIZACION = dict(
    id="automatizacion", etapa="Etapa 4 · ¿Qué proponemos?", titulo="Automatizar el cierre", dur="2 min",
    objetivo="Mostrar que automatizar el cierre es una palanca de estructura con horas medidas, cuál es su efecto en el EVA y qué parte es todavía supuesto.",
    decir=[
        "Una palanca de estructura con respaldo de horas medidas. El informe de personal midió, con las operaciones del ERP, qué hace cada área: hoy se dedican veinticuatro mil cincuenta y cinco horas al año a registrar, cerrar y reportar.",
        "Automatizar el registro, el cierre y el reporting libera once mil cuatrocientas horas brutas; con un diez por ciento de control, diez mil ciento treinta y cinco netas. Son unos seis puestos, que se reasignan según el organigrama.",
        "Les decimos con claridad qué es medido y qué es supuesto: diez mil cuatrocientas ochenta y cinco horas son medidas; novecientas quince son tareas del cierre que todavía no se cronometraron, como el ajuste por inflación y las ganancias. Las medimos en noviembre.",
        "La palanca propuesta es de doscientos cuarenta y siete mil ochocientos dólares y vale más cero coma doce millones de EVA por año, la mitad en 2027. No se suma a la palanca de costeo por actividad de la versión cinco, para no contar dos veces. Decide la Dirección con el CFO; el agente de cada puesto prepara los datos.",
    ],
    mostrar=["[Leer las cuatro tarjetas de izquierda a derecha y detenerse en lo medido contra lo supuesto.]"],
    app=["Botón «▸ APP Personal y automatización»: la dotación actual contra la necesaria con el reporting automatizado.", "Botón «▸ APP Mellizo digital»: la bandeja de un agente.", "Volver."],
    puente="«Y ahora, lo más importante: cómo todo esto termina en el presupuesto.»",
    preguntas=[("¿Se despide gente?", "No es el planteo: se trata de reasignar puestos según el organigrama. La decisión es de la Dirección con el CFO."),
               ("¿Por qué 0,12 M y no más?", "Porque en 2027 sólo rinde la mitad, por la rampa de seis meses, y porque no se suma al costeo por actividad: sería contarlo dos veces.")],
)

PUENTES = {
    "herramienta": "«Y antes de entrar en las preguntas, una lámina sobre qué se entrega: el trabajo completo.»",
    "soluciones": "«Hay una conclusión sobre Granos que cambia cómo se mira ese negocio.»",
    "ruta": "«Hay una palanca de estructura con respaldo de horas medidas: la automatización del cierre.»",
}


def aplicar(L):
    """Inserta las láminas nuevas en su lugar, ajusta los puentes y renumera todo por posición."""
    if any(d["id"] == "entregables" for d in L):
        return
    orden = []
    for d in L:
        if d["id"] in PUENTES:
            d["puente"] = PUENTES[d["id"]]
        orden.append(d)
        if d["id"] == "herramienta":
            orden.append(ENTREGABLES)
        elif d["id"] == "soluciones":
            orden.append(GRANOS)
        elif d["id"] == "ruta":
            orden.append(AUTOMATIZACION)
    L[:] = orden
    for i, d in enumerate(L, 1):
        d["n"] = i
