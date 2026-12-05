# -*- coding: utf-8 -*-
"""Contenido del guion de la exposición (una entrada por lámina de static/presentacion/etapas.html).

HISTÓRICO (nota de la entrega 2.0.0, 05/12/2026): este guion es el de la presentación de 4 etapas del 30/10–02/11/2026 y sus
cifras son las de esa fecha (memoria razonada del 30/10). No lo lee ninguna pantalla ni «Actualizar todo». El guion vigente se
genera con las cifras canónicas de la app:  python -X utf8 -m pentagono.exposicion --base <instancia>  (Manual y Speech en
entregables/exposicion_directorio/). No usar las cifras de este archivo ante la Dirección.
"""

TITULO = "Guion de la exposición a la Dirección"
SUB = "DESAB S.A. · Qué pasó, por qué pasó, qué es probable que pase y qué proponemos"

USO = [
    "Este guion acompaña a la presentación «DESAB · Cuatro preguntas» (37 láminas) y a la plataforma DESAB · Gestión integral. Están hechas para usarse juntas: cada lámina tiene, abajo a la izquierda, botones «▸ APP» que abren la pantalla de la plataforma que respalda lo que se dice; en la plataforma aparece un botón verde «◀ Volver a la presentación» que trae de vuelta a la misma lámina.",
    "Cada lámina tiene seis partes: cuánto dura, qué tiene que quedar en la cabeza del Directorio, qué decir (el texto para aprender y decir tal cual), qué mostrar en la lámina, qué hacer en la app y cómo se conecta con lo anterior y lo siguiente. Al final de cada una van las preguntas probables con su respuesta.",
    "Lo que está entre corchetes [así] es una acción, no se dice. Las cifras están verificadas contra la plataforma y la memoria razonada del 30/10/2026; si en la app aparece otra cifra porque se actualizó desde el ERP, decí la de la app y aclarálo: «la app ya tiene la foto de hoy».",
]

TECLAS = [
    ("→, barra espaciadora o Av Pág", "lámina siguiente"),
    ("← o Re Pág", "lámina anterior"),
    ("1, 2, 3, 4", "salta a la portada de cada etapa"),
    ("N", "muestra u oculta las notas del orador abajo de la pantalla (un resumen de este guion)"),
    ("I", "índice de todas las láminas, agrupadas por etapa"),
    ("F", "pantalla completa"),
    ("T", "cambia entre tema claro y oscuro"),
    ("Clic en «▸ APP»", "abre la pantalla de la plataforma; el primer botón (verde) es el principal"),
    ("«◀ Volver a la presentación»", "en la plataforma, abajo a la derecha: vuelve a la lámina de la que saliste"),
]

PREPARACION = [
    "La noche anterior: abrir iniciar.bat en la notebook (o entrar al servidor de DESAB) y, con la VPN conectada, tocar «Sincronizar ERP» para que la foto sea la del día. Si no hay VPN, la plataforma funciona con la última foto guardada.",
    "Abrir Chrome en http://localhost:8790/static/presentacion/etapas.html (o el link del servidor seguido de /static/presentacion/etapas.html). Apretar F para pantalla completa.",
    "En la plataforma, en el filtro «Presupuesto», dejar elegida la versión 5 (reforecast). Los botones de la presentación la eligen solos, pero conviene que ya esté.",
    "Recorrer una vez todas las láminas con → y abrir cada botón «▸ APP» de las láminas 7, 12, 13, 32, 33 y 34: así la plataforma tiene los cálculos en memoria y responde rápido delante del Directorio.",
    "Comprobar que las láminas 7, 13, 26, 33 y 34 muestran arriba «● en vivo desde la app». Si dicen «cifras del 31/10», la app no respondió: la lámina funciona igual con las cifras verificadas.",
    "Si hay dos pantallas: la presentación en el proyector y la plataforma en la notebook. Con una sola pantalla, todo en la misma pestaña: el botón «▸ APP» y el «◀ Volver» hacen la ida y vuelta.",
    "Tener impreso este guion y la hoja de cifras clave del anexo.",
    "Para presentar por link (o desde la tablet): abrir el link de la plataforma seguido de /static/presentacion/etapas.html, ingresar con el usuario propio y apretar F. Mientras la plataforma esté en la PC de JPR el link es provisorio (https://jpr.tail54cdbc.ts.net:8443) y sólo anda con la PC prendida, la VPN conectada y el servidor corriendo; desde el martes pasa a ser el link del servidor de DESAB.",
    "Respaldo sin internet ni VPN: la carpeta Tablet_DESAB_AAAAMMDD trae la presentación en un solo HTML con los datos adentro (abre con Chrome en la tablet), las láminas en PDF y la memoria razonada. Las aperturas que no se guardaron avisan que necesitan la plataforma.",
]

AGENDA = [
    ("Apertura", "1 a 4", "10 min"),
    ("Etapa 1 · ¿Qué pasó?", "5 a 10", "14 min"),
    ("Etapa 2 · ¿Por qué pasó?", "11 a 18", "18 min"),
    ("Etapa 3 · ¿Qué es muy probable que pase?", "19 a 24", "14 min"),
    ("Etapa 4 · ¿Qué proponemos? (decisiones, Granos, automatización, presupuesto, caja y metas)", "25 a 36", "31 min"),
    ("Cierre y decisiones", "37", "4 min"),
    ("Preguntas", "—", "8 a 15 min"),
]

HILO = [
    "La exposición cuenta una sola historia en cuatro capítulos. Si en algún momento te perdés, volvé a esta frase: «DESAB vende el doble que hace quince años pero el capital que usa rinde menos de lo que cuesta; la macro lo tapaba; con el negocio de hoy el futuro probable destruye valor y depende del plazo de un proveedor; proponemos cambiar margen, capital y plazo, y todo eso está escrito en el presupuesto 2027 y se controla cada mes contra una meta congelada».",
    "Las interrelaciones que tenés que remarcar cada vez que aparezcan:",
]
CADENA = [
    "Margen → EBIT → NOPAT: lo que deja la operación después de la estructura y del impuesto.",
    "Días de cobro y de stock → capital empleado → cargo por capital (WACC × capital): cada día de más es capital que cuesta el 17 % anual en dólares.",
    "NOPAT ÷ capital = ROIC; ROIC contra WACC dice si se crea o se destruye valor; la diferencia por el capital es el EVA.",
    "Riesgo país → WACC (100 puntos básicos suben el WACC 1,26 puntos) → EVA y valor de la empresa.",
    "Plazo que se da al cliente → deudores → capital; y el plazo que dan los proveedores lo financia: si el proveedor acorta, aparece la necesidad de caja y sube la probabilidad de default.",
    "Causa (etapa 2) → palanca (etapa 4) → supuesto del presupuesto → objetivo con dueño → control mensual contra la meta congelada → nueva proyección → decisión.",
]

CUIDADOS = [
    ("Dos medidas del EVA", "La memoria razonada mide el EVA de EJ26 en −1,81 M USD (el crédito de proveedores sin costo se descuenta del capital: 11,55 M al 18,29 %). La plataforma lo mide en −5,63 M (el crédito de proveedores es deuda a tasa de mercado: capital 59,6 M al 17,1 %, menos el subsidio de 2,27 M que dan los proveedores con su tasa baja). Las dos dicen lo mismo: el negocio no paga su capital. Si preguntan, explicá que la segunda es más exigente porque no supone que el crédito de los proveedores es gratis."),
    ("Costo contable y costo kardex", "Lo real de julio a septiembre en la contabilidad da EBIT −0,04 M; con el costo reconstruido por kardex (el económico, el mismo con que se arma el presupuesto) da −1,18 M. La diferencia (1,08 M) es costo que la contabilidad registra tarde. La pantalla de metas lo aclara en un recuadro."),
    ("La proyección de caja a seis meses", "Está en revisión con Tesorería (proveedores vencidos, deudores, cheques y préstamos). Lo validado es la posición del día, el cash flow directo y el plan de caja a cuatro semanas. No muestres el saldo mínimo de la proyección a seis meses."),
    ("El presupuesto todavía es borrador", "Las cinco versiones están en borrador: el Directorio tiene que aprobarlo. Por eso el último pedido es «aprobar el presupuesto y fijarlo como meta»."),
    ("La meta de referencia", "Hoy la meta congelada es la versión 3 (27/10): el plan EVA proyectado de julio a junio sin lo real. Se eligió porque es la última versión que proyecta julio a septiembre sin conocerlos: es una vara honesta. Cuando el Directorio apruebe la versión 5, se fija como meta nueva con un botón y queda la historia de las dos."),
    ("Lo que todavía falta", "No escondas los pendientes: 19 de 56 respuestas de DESAB, las cuatro reuniones de cierre de etapa y la firma de los supuestos por el CFO. Mostrarlos es parte de la calidad del trabajo."),
]

# ------------------------------------------------------------------ láminas
# cada una: n, id, etapa, titulo, dur, objetivo, decir [párrafos], mostrar [pasos], app [pasos], puente, preguntas [(p, r)]
L = []
def lam(**k): L.append(k)

lam(n=1, id="portada", etapa="Apertura", titulo="Portada", dur="1 min",
    objetivo="Que el Directorio sepa desde el primer minuto que la exposición responde cuatro preguntas, en orden, y que todo lo que van a ver se puede abrir en la herramienta.",
    decir=[
        "Buenos días. Gracias por el tiempo. Hoy les vamos a presentar el trabajo completo que hicimos con DESAB, y lo vamos a hacer de la misma forma en que lo trabajamos: respondiendo cuatro preguntas, en este orden.",
        "La primera: ¿qué pasó? La segunda: ¿por qué pasó? La tercera: ¿qué es muy probable que pase si no cambiamos nada? Y la cuarta, que es la que más nos importa: ¿qué proponemos?",
        "No es un orden caprichoso. Cada pregunta se apoya en la anterior: no se puede explicar por qué pasó algo si antes no estamos de acuerdo en qué pasó, y no tiene sentido proponer si no sabemos qué es probable que ocurra.",
        "Y hay una segunda idea que quiero dejar desde ahora: esto no es un informe para archivar. Cada cifra que van a ver sale de una herramienta, la plataforma de gestión de DESAB, que lee el sistema de la empresa todos los días. Vamos a ir y volver entre la presentación y la herramienta, para que vean que todo lo que decimos se puede abrir hasta el comprobante.",
    ],
    mostrar=["[Señalar las cuatro tarjetas de la derecha, de arriba abajo, mientras nombrás cada pregunta.]", "[No hacer clic todavía: pasar con →.]"],
    app=[],
    puente="«Empecemos por el encargo: qué nos pidieron y cómo lo organizamos.»",
    preguntas=[("¿Cuánto dura la exposición?", "Unos setenta y cinco minutos, más las preguntas. Al final les vamos a pedir seis decisiones concretas.")])

lam(n=2, id="encargo", etapa="Apertura", titulo="El encargo y el plan", dur="3 min",
    objetivo="Mostrar que se trabajó con un método y un cronograma: cuatro etapas, trece semanas, cincuenta tareas, cuatro reuniones de Dirección.",
    decir=[
        "Esto es lo que nos encargaron. A la izquierda, las cuatro preguntas como una escalera: cada escalón se apoya en el anterior.",
        "A la derecha está el cronograma con que nos comprometimos: trece semanas. Las semanas uno y dos para la foto confiable, de la tres a la cinco para las causas, de la seis a la diez para el futuro probable y de la once a la trece para las propuestas y el traspaso.",
        "[Clic en la barra de la etapa 1.] La primera etapa tuvo nueve tareas, desde la conexión al sistema hasta la reunión de Dirección número uno, «La foto confiable».",
        "[Clic en la barra de la etapa 3.] La etapa predictiva fue la más larga: dieciocho tareas, porque ahí construimos los modelos de pronóstico, la simulación y la curva de riesgo.",
        "En total fueron cincuenta tareas, cuatro reuniones de Dirección, unas novecientas sesenta y siete horas del equipo de JPR y ciento noventa y cuatro horas de la gente de DESAB. Cada tarea tiene su entregable, y todos están dentro de la herramienta.",
    ],
    mostrar=["Clic en cada barra del cronograma: abajo cambian semanas, tareas, horas y la reunión de cierre.", "Pasar el mouse sobre una barra: aparece la ficha de la etapa."],
    app=["Botón «▸ APP Entregables por etapa»: abre Consultoría JPR › Entregables por etapa.", "Mostrar que cada tarea (1.1 a 4.12) tiene su informe y su estado. Abrir uno, por ejemplo 2.3 «Creación o destrucción de valor».", "Volver con «◀ Volver a la presentación»."],
    puente="«Y todo eso quedó en una sola herramienta. Veamos cómo está organizada.»",
    preguntas=[("¿Se cumplieron las trece semanas?", "El trabajo técnico se hizo; lo que está pendiente son las cuatro reuniones de cierre y la validación formal de las tareas por la Dirección. Lo mostramos al final, en la lámina de pendientes."),
               ("¿Por qué tantas horas en la etapa 3?", "Porque construimos tres escalones de modelos de pronóstico, la simulación de Monte Carlo y la curva de default. Es la etapa que hace que el presupuesto tenga probabilidades y no sólo un número.")])

lam(n=3, id="herramienta", etapa="Apertura", titulo="La herramienta", dur="4 min",
    objetivo="Que el Directorio vea que cada etapa dejó pantallas concretas en la plataforma y que todas leen el mismo ERP.",
    decir=[
        "Esta lámina es el mapa de la herramienta, ordenado por las mismas cuatro preguntas.",
        "Para ¿qué pasó?, quedaron los estados y el tablero, el costo de ventas reconstruido desde el kardex, el puente entre gestión y contabilidad, el mapa por zona, los clientes y los vendedores.",
        "Para ¿por qué pasó?, la rentabilidad separada en lo que se repite y lo que no, el ROIC de cada unidad, las causas con sus soluciones, el punto de equilibrio y el equilibrio financiero.",
        "Para ¿qué es probable?, el riesgo del presupuesto con simulación, el valor de la empresa, la proyección de caja y el entorno de mercado y granos.",
        "Y para ¿qué proponemos?, el presupuesto 2027, las metas contra lo real, el cash flow directo, el plan de caja contra lo real, el cierre del mes y los agentes por puesto.",
        "Lo importante es esto: hay una sola fuente. La plataforma lee la réplica del sistema de DESAB en modo de sólo lectura; nunca escribe en el ERP. Lo que la gente carga, como un presupuesto o un ajuste de caja, queda guardado aparte con nombre y fecha.",
        "Les muestro cómo funciona la ida y vuelta. [Clic en «Causas y soluciones».]",
    ],
    mostrar=["Señalar las cuatro columnas mientras las nombrás.", "Clic en una pantalla de la grilla (por ejemplo «Causas y soluciones»)."],
    app=["Se abre la plataforma en Análisis › Causas y soluciones. Señalar el menú de la izquierda: «todo esto es la misma herramienta».", "Señalar abajo a la derecha el botón verde «◀ Volver a la presentación · Lámina 3»: «así volvemos siempre a la lámina donde estábamos».", "Clic en «◀ Volver a la presentación»."],
    puente="«Con eso claro, entremos en la primera pregunta: ¿qué pasó?»",
    preguntas=[("¿Dónde está instalada?", "En la notebook de JPR para esta presentación y en el servidor de DESAB en AWS para el uso diario, con usuario y clave por persona y permisos por módulo."),
               ("¿Puede romper algo del sistema?", "No. La conexión es de sólo lectura: un filtro de seguridad rechaza cualquier consulta que no sea de lectura.")])

lam(n=4, id="e1", etapa="Etapa 1 · ¿Qué pasó?", titulo="Portada de la etapa 1", dur="1 min",
    objetivo="Marcar el comienzo de la etapa 1 y lo que prometía.",
    decir=[
        "Primera etapa: ¿qué pasó? Semanas uno y dos.",
        "El objetivo era conectarnos al sistema, decidir si la información merecía ser analizada y construir una foto única y confiable. A la derecha están las nueve tareas y, abajo, lo que la empresa tenía que saber al terminar la etapa: si sus números son confiables, tener una sola versión de la verdad, cuánto rinde y cuánto inmoviliza su capital, dónde se concentra el negocio, cómo la ve el fisco y qué controles tiene.",
    ],
    mostrar=["Señalar en la línea de semanas las dos semanas en bronce.", "Leer dos o tres promesas de la tabla de abajo."],
    app=[], puente="«Lo primero fue decidir si los números merecían ser analizados.»", preguntas=[])

lam(n=5, id="foto", etapa="Etapa 1 · ¿Qué pasó?", titulo="Una sola versión de la verdad", dur="3 min",
    objetivo="Que se entienda que la foto es confiable porque se reconstruyó desde los movimientos del sistema, y que el margen real es más fino que el contable.",
    decir=[
        "Antes de opinar hubo que resolver un problema: los números de la contabilidad, los de gestión y los de las planillas no coincidían. Si no se resuelve eso, cualquier conclusión se discute por el dato y no por el fondo.",
        "Hicimos tres trabajos. Primero, el dato: la plataforma lee la réplica del sistema en sólo lectura, así que lo que ven es exactamente lo que está en el ERP.",
        "Segundo, el costo. El costo contable llega tarde y en bloque. Lo reconstruimos desde el kardex, movimiento por movimiento. Y la diferencia importa: de julio a septiembre, el costo por kardex es un millón ochenta mil dólares mayor que el contable. Es decir, el margen real es más fino de lo que muestra la contabilidad.",
        "Tercero, la conciliación: el cierre contable con la norma RT 54 explica partida por partida por qué difieren el resultado de gestión y el contable.",
        "Dos notas de honestidad. Había una brecha de nueve millones de dólares entre fuentes; con la respuesta de DESAB del 31 de octubre descartamos que la expliquen las notas de crédito de proveedores. Y del pedido formal de información recibimos treinta y siete de cincuenta y seis respuestas; las diecinueve que faltan están marcadas en cada cifra que las necesita.",
    ],
    mostrar=["Señalar las tres tarjetas en orden.", "Señalar la cifra 1,08 M USD en la tarjeta del costo."],
    app=["Botón «▸ APP Costo de ventas por kardex»: mostrar la comparación del costo kardex contra el contable por mes.", "Opcional: «Gestión y contabilidad: el puente» para mostrar el puente partida por partida.", "Volver."],
    puente="«Con una foto confiable, miramos dieciséis ejercicios.»",
    preguntas=[("¿Por qué el costo contable es menor?", "Porque el costo se asigna con atraso y en bloques, y algunas notas de crédito de proveedores se registran tarde. El kardex toma cada salida de mercadería a su costo en el momento."),
               ("¿Cuál vale para el balance?", "El contable es el que se presenta; para gestionar y presupuestar usamos el económico del kardex. El puente RT 54 explica la diferencia.")])

lam(n=6, id="historia", etapa="Etapa 1 · ¿Qué pasó?", titulo="Dieciséis ejercicios", dur="4 min",
    objetivo="La imagen central de la etapa 1: la venta casi se duplicó y el valor no apareció; el EVA fue negativo 15 de 16 años.",
    decir=[
        "Este gráfico sale en vivo de la plataforma: es la serie de rentabilidad desde el ejercicio 2011.",
        "[Pestaña Ventas.] Primero, la venta: de setenta y cinco millones de dólares en el ejercicio 11 a ciento cuarenta en el 26, con un pico de ciento cincuenta y cuatro en el 22. DESAB casi duplicó su tamaño.",
        "[Pestaña ROIC contra WACC.] Ahora lo importante. Las barras son el ROIC: lo que rinde cada dólar de capital que usa la operación. La línea punteada es el WACC: lo que cuesta ese dólar, en dólares, con el riesgo país de cada año. Para crear valor, la barra tiene que superar la línea. Miren: salvo en el ejercicio 16, la barra nunca alcanzó a la línea.",
        "[Pestaña EVA.] Y esto es la consecuencia, el EVA: lo que queda después de pagar el costo de todo el capital. Negativo quince de dieciséis años. En el ejercicio 26, menos cinco coma sesenta y tres millones de dólares.",
        "A la derecha está el resumen: la venta neta pasó de 75 a 137 millones, el EVA fue positivo un solo año y en el último ejercicio el capital rindió 3,9 % cuando costaba 17,1 %.",
    ],
    mostrar=["Tocar las tres pestañas en orden: Ventas, ROIC contra WACC, EVA.", "Pasar el mouse por la barra del EJ16 (el único año que creó valor) y por la del EJ26: la ficha muestra la fórmula y la lectura."],
    app=["Botón «▸ APP ROIC repetible y no repetible»: es la misma serie con la apertura de cada año hasta el asiento.", "Clic en la barra de un ejercicio: se abre la composición. No profundizar todavía: esa pantalla se usa en la etapa 2.", "Volver."],
    puente="«Si vendemos el doble, ¿por qué no aparece el valor? Primero miremos dónde está la plata.»",
    preguntas=[("¿Por qué el WACC es tan alto en 2020 y 2023?", "Porque está atado al riesgo país de cada año: en esos años el EMBI de Argentina estaba muy alto. No es una tasa elegida: sale de la tasa libre de riesgo, la prima de mercado, el riesgo país y las primas de tamaño e iliquidez de una empresa como DESAB."),
               ("¿El EJ16 por qué fue positivo?", "Por la parte no repetible: devaluación y tenencia de mercadería. Lo vamos a ver en la etapa 2: sin la macro, ni ese año creó valor.")])

lam(n=7, id="capital", etapa="Etapa 1 · ¿Qué pasó?", titulo="Dónde está la plata", dur="3 min",
    objetivo="Mostrar en qué está invertido el capital (deudores e inventario) y quién lo financia (los proveedores, 81 %).",
    decir=[
        "Esta lámina responde dos preguntas simples: ¿en qué tiene DESAB su capital? y ¿quién lo pone?",
        "Arriba: de los 59,6 millones de dólares de capital que usa la operación, 40,5 están en deudores, es decir, en la calle, esperando cobrarse. Son 105 días de venta. Otros 17,4 millones están en inventario.",
        "Abajo: ¿quién financia eso? Los proveedores, con 48 millones: el 81 %. Los bancos ponen 5,6 y los accionistas el resto.",
        "Y acá aparece la primera interrelación que les pido que retengan: cada día de cobro o de stock es capital, y ese capital cuesta el 17 % anual en dólares. Más días significa más capital, más costo de capital y peor EVA. Y además significa más dependencia de los proveedores, que son los que lo están financiando.",
    ],
    mostrar=["Pasar el mouse por Deudores y por Proveedores: la ficha muestra el monto y el porcentaje."],
    app=["Botón «▸ APP ROIC por unidad de negocio»: muestra cuánto capital y cuánta venta pesa cada unidad y plaza.", "Opcional: «Posición de caja (CFO)» para mostrar la deuda con Corteva.", "Volver."],
    puente="«Y ese capital no se reparte parejo: hay plazas, negocios y pedidos que explican la mayor parte.»",
    preguntas=[("¿105 días no es lo normal en el agro?", "Es alto aun para el agro, por la venta a cosecha. Lo importante no es el número en sí sino que el precio no cobra esos días: lo vemos en la etapa 2."),
               ("¿El crédito de proveedores no es gratis?", "No: tiene una tasa implícita en la grilla de precios, aunque es más baja que la del mercado. Esa diferencia, 2,27 M por año, es un subsidio de los proveedores que la plataforma mide.")])

lam(n=8, id="mapa", etapa="Etapa 1 · ¿Qué pasó?", titulo="Dónde se gana y dónde se pierde", dur="2 min",
    objetivo="Llevar la foto a plazas, negocios y pedidos: el valor no se destruye parejo.",
    decir=[
        "El EVA negativo de la empresa no está repartido parejo. Las plazas, en conjunto, explican menos 4,77 millones; lo que no se puede asignar a una plaza, menos 0,86; juntos dan los menos 5,63 de la empresa.",
        "Granos es un caso aparte: vende mucho y usa estructura que no cobra. Según cómo se reparta la estructura central, destruye entre 1,6 y 3,8 millones.",
        "Tres plazas, General Villegas, Teodelina y Marcos Juárez, no cubren su capital. Y los pedidos chicos cuestan más de lo que dejan.",
        "Esto ya anticipa la etapa 4: cada uno de estos focos tiene una solución con su cifra.",
    ],
    mostrar=["Pasar el mouse por las barras del gráfico."],
    app=["Botón «▸ APP Mapa por zona: venta y EVA»: el mapa con la venta y el EVA de cada zona. Tocar una zona.", "Opcional: «Clientes» para mostrar el Pareto: pocos clientes explican la mayor parte del valor.", "Volver."],
    puente="«Con todo esto podemos responder la primera pregunta.»",
    preguntas=[("¿Hay que cerrar esas plazas?", "Proponemos convertirlas o cerrarlas, con un análisis plaza por plaza. Vale entre 0,34 y 0,69 M por año. La decisión es de la Dirección.")])

lam(n=9, id="c1", etapa="Etapa 1 · ¿Qué pasó?", titulo="Conclusión: ¿qué pasó?", dur="1 min",
    objetivo="Cerrar la etapa 1 con una frase.",
    decir=[
        "Entonces, ¿qué pasó? [Leer despacio la frase de la izquierda.] DESAB vende el doble que hace quince años, pero cada dólar de capital rinde menos de lo que cuesta. El crecimiento consumió capital y lo financiaron los proveedores.",
        "Las cuatro pruebas están a la derecha: la foto es confiable, el EVA fue negativo 15 de 16 años, el capital está en la calle y en el depósito, y los proveedores financian el 81 %.",
    ],
    mostrar=[], app=[],
    puente="«Ya sabemos qué pasó. Ahora, la pregunta que más discusión trae: ¿por qué?»", preguntas=[])

lam(n=10, id="e2", etapa="Etapa 2 · ¿Por qué pasó?", titulo="Portada de la etapa 2", dur="1 min",
    objetivo="Marcar el paso de los síntomas a las causas.",
    decir=["Segunda etapa: ¿por qué pasó? Semanas tres a cinco, once tareas.",
           "Pasamos de los síntomas a las causas. Al terminar, la empresa tenía que saber si crea o destruye valor y cuánto, por qué gana lo que gana, dónde está en el triángulo de rentabilidad, liquidez y solvencia, cuánto puede crecer sin pedir plata, cuál es su contingencia fiscal y qué controles fallan."],
    mostrar=[], app=[], puente="«Empecemos por la ecuación que ordena todo el diagnóstico.»", preguntas=[])

lam(n=11, id="ecuacion", etapa="Etapa 2 · ¿Por qué pasó?", titulo="La ecuación del valor", dur="3 min",
    objetivo="Que el Directorio entienda el EVA con una calculadora y vea que el capital pesa más que el margen.",
    decir=[
        "Todo el diagnóstico se ordena con una ecuación: el EVA. Crea valor quien gana más de lo que cuesta su capital.",
        "A la izquierda están los cuatro componentes del ejercicio 26, como los mide la plataforma: lo que deja la operación después del impuesto, el NOPAT, 2,32 millones; el capital, 59,6; lo que cuesta ese capital, 17,15 %; y el subsidio que dan los proveedores con su tasa baja, 2,27. El resultado: menos 5,63 millones.",
        "[Mover el capital hacia la izquierda, a unos 30.] Miren qué pasa si el capital fuera la mitad: el EVA mejora unos cinco millones. Para lograr lo mismo con margen habría que más que triplicar el NOPAT. El capital pesa más que el margen.",
        "[Clic en «EVA = 0».] Este botón calcula cuánto NOPAT haría falta para no destruir valor con este capital.",
        "[Clic en «EJ26 · memoria».] Una aclaración importante: la memoria razonada mide el mismo ejercicio en menos 1,81 millones, porque trata el crédito de los proveedores como gratis y lo descuenta del capital. La plataforma es más exigente: lo trata como deuda a tasa de mercado. Son dos medidas, pero el veredicto es el mismo: el negocio no paga su capital.",
    ],
    mostrar=["Mover las barras de NOPAT y de capital.", "Botones «EJ26 · plataforma», «EJ26 · memoria» y «EVA = 0»."],
    app=["Botón «▸ APP ROIC repetible y no repetible»: mostrar el EVA del ejercicio 26 con su apertura.", "Volver."],
    puente="«¿Y qué explica ese menos 5,63? Cuatro causas.»",
    preguntas=[("¿Por qué el costo de capital es 17 % si los bancos prestan más barato?", "Porque el capital no son sólo los bancos: la mayor parte es de los accionistas y de los proveedores, y el accionista de una pyme argentina exige una tasa en dólares con riesgo país, tamaño e iliquidez. El 17 % es el promedio ponderado."),
               ("¿Cuál de las dos medidas usamos?", "Para gestionar, la de la plataforma, porque no esconde el costo del crédito comercial. La memoria usa la otra para comparar con el mercado. Las dos llevan a las mismas decisiones.")])

lam(n=12, id="causas", etapa="Etapa 2 · ¿Por qué pasó?", titulo="Las cuatro causas", dur="4 min",
    objetivo="Presentar las cuatro causas con su cifra, y dejar claro que la cuarta explica la fragilidad, no la pérdida.",
    decir=[
        "El árbol de causas también sale en vivo de la plataforma. Son cuatro.",
        "[Causa 1.] Primera: el margen no paga la estructura. Los tres márgenes, insumos, granos y servicios, suman 17,7 millones y la estructura cuesta 17,2. Antes del crédito de proveedores el negocio queda en más 0,5 millones: casi nada.",
        "[Causa 2.] Segunda: demasiado capital, y el plazo no se cobra. Deudores por 40,5 millones e inventario por 17,4: al 17 %, ese capital cuesta 10,2 millones por año. Y en la venta a cosecha y canje se cobraron 5,2 millones de recargo cuando correspondían 13,1.",
        "[Causa 3.] Tercera: la macro lo tapaba. Entre el ejercicio 13 y el 26, el 69 % de la ganancia operativa vino de la macro: licuación de la estructura con la inflación, intereses en pesos y tenencia de mercadería. Sin eso, el EVA acumulado es menos 60,8 millones.",
        "[Causa 4.] Y cuarta: se sostiene con el crédito de los proveedores, y concentrado. Ojo con esto: esta causa no explica la pérdida; explica la fragilidad. Si el proveedor principal acorta el plazo, la caja no tiene respaldo.",
    ],
    mostrar=["Tocar cada causa en orden: abajo cambian la tesis y la evidencia."],
    app=["Botón «▸ APP Causas y soluciones»: el árbol con la cifra de cada rama y, a la derecha, la solución de cada causa con su indicador y su meta.", "Señalar que cada causa tiene una solución con dueño: «eso lo vemos en la etapa 4».", "Volver."],
    puente="«Detengámonos en la tercera, porque cambia cómo se lee la historia reciente.»",
    preguntas=[("¿Cuál es la más importante?", "En pesos, la de capital: es la que más EVA explica. En riesgo, la de los proveedores. La de la macro explica por qué esto no se vio antes.")])

lam(n=13, id="macro", etapa="Etapa 2 · ¿Por qué pasó?", titulo="La macro lo tapaba", dur="3 min",
    objetivo="La tesis de la causa raíz: el margen sin rentas siempre fue fino; la caída reciente es el fin de las rentas.",
    decir=[
        "Este gráfico separa el ROIC de cada año en dos partes. En verde claro, lo repetible: lo que rinde el negocio por sí solo. En verde oscuro, lo no repetible: lo que vino de la macro. La línea punteada es el costo del capital.",
        "Miren del ejercicio 20 al 24: las barras altas son casi todas verde oscuro. El negocio parecía rendir porque la inflación licuaba la estructura, se cobraban intereses en pesos y la mercadería se valorizaba.",
        "Los números: el 69 % de la ganancia operativa de catorce años vino de la macro. Entre el ejercicio 19 y el 26 los estados mostraron 31,7 millones de resultado operativo; el que se repite sin rentas fue menos 6,1.",
        "Y esta es la frase que les pido que se lleven: la caída reciente no es que el negocio empeoró. Es que se terminaron las rentas que tapaban un margen que siempre fue fino.",
    ],
    mostrar=["Pasar el mouse por la barra del EJ24 y del EJ26: la ficha muestra repetible + no repetible = ROIC."],
    app=["Botón «▸ APP ROIC repetible y no repetible»: la misma separación, con la apertura de cada año hasta el asiento contable.", "Volver."],
    puente="«La segunda causa tiene una parte muy concreta: el plazo.»",
    preguntas=[("¿Puede volver la macro favorable?", "Puede, pero no es gestionable ni repetible. Un plan que dependa de eso no es un plan. Lo que proponemos funciona con o sin macro.")])

lam(n=14, id="plazo", etapa="Etapa 2 · ¿Por qué pasó?", titulo="El plazo no se cobra", dur="2 min",
    objetivo="Mostrar que el plazo se vende por debajo de su costo, con tres pruebas.",
    decir=[
        "Vender a plazo es financiar al cliente. Esa financiación le cuesta a DESAB el costo de su capital.",
        "Primer gráfico: el precio cobra el plazo a 8,7 % anual; el capital cuesta 18,8 %. Se vende la financiación a la mitad de lo que cuesta.",
        "Segundo: en cosecha y canje se cobraron 5,2 millones de recargo cuando, con la tasa del capital y los días reales, correspondían 13,1.",
        "Tercero: una factura a 30 días crea alrededor de 10 % de valor; la misma a 270 días, 0,4 %. El margen es el mismo; el capital inmovilizado no.",
        "La regla está abajo y ya está en el cotizador de la app: el precio a d días es el contado por uno más el costo del capital por los días, más la mora esperada.",
    ],
    mostrar=["Pasar el mouse por las barras para ver la fórmula de cada una."],
    app=["Botón «▸ APP Canje y cosecha» o «Cotizador»: mostrar que el vendedor ve el precio por plazo, el piso y que el crédito largo pide aprobación.", "Volver."],
    puente="«La primera causa, margen contra estructura, también tiene su prueba.»",
    preguntas=[("¿No perdemos clientes si cobramos el plazo?", "Algunos. El presupuesto supone perder 5 % de la demanda y aun así conviene. Con 20 % de demanda perdida dejaría de convenir: ese es el límite.")])

lam(n=15, id="estructura", etapa="Etapa 2 · ¿Por qué pasó?", titulo="Margen contra estructura", dur="2 min",
    objetivo="El margen apenas paga la estructura, y la estructura sube con las ventas pero no baja.",
    decir=[
        "Los puntos de equilibrio del ejercicio 26, medidos sobre la venta neta del estado de resultados: el económico, donde el EBIT es cero, en 119,6 millones; el de caja en 128,1; el financiero, que cubre también los intereses, en 130,0. Ya usan la clasificación de fijos y variables que nos dio DESAB: comisiones, combustibles, viáticos, impuestos e ingresos brutos son variables. La venta neta fue 136,7. Está apenas un 5 % arriba: una caída de 4,9 % de la venta lleva a pérdida.",
        "A la derecha, el trinquete: cuando las ventas suben, la estructura sube casi uno a uno, 0,95. Cuando bajan, la estructura casi no baja: 0,07. Sube y se queda.",
    ],
    mostrar=["Pasar el mouse por cada punto de equilibrio."],
    app=["Botón «▸ APP Punto de equilibrio»: económico, financiero y de caja, por mes y por familia de negocio. [Ojo: la pantalla muestra 124,3 · 133,1 · 135,1 sobre una venta de 142,0, porque suma servicios y ajustes de precio de granos. El margen de seguridad es el mismo: 12 %, 6 % y 5 %.]", "Volver."],
    puente="«Y la cuarta causa: la fragilidad.»",
    preguntas=[("¿Qué es la elasticidad de 0,07?", "Que si las ventas caen 10 %, la estructura baja sólo 0,7 %. Por eso proponemos volver variable una parte de la estructura.")])

lam(n=16, id="fragil", etapa="Etapa 2 · ¿Por qué pasó?", titulo="La fragilidad", dur="3 min",
    objetivo="Que el Directorio vea el riesgo concreto: proveedores, Corteva, deuda bancaria sobre el techo y cheques endosados.",
    decir=[
        "Esta causa no explica la pérdida; explica por qué un cambio externo puede convertir una empresa que pierde valor en una que se queda sin caja.",
        "Cuatro cifras. Los proveedores financian el 81 % del capital. El grupo Corteva es el 29 % de las compras, con 18,16 millones de deuda al 26 de octubre y 2,28 vencidos. La deuda bancaria estaba en 5,16 millones al 19 de octubre, cuando el techo que soporta el EBIT real es 3,2. Y hay 42,3 millones de cheques endosados con recurso: si rebotan, vuelven como deuda. Y rebotan cada vez más: 129 en lo que va de 2026, por 918 millones de pesos, y no tienen tope.",
        "El gráfico de abajo es la simulación: hoy, 36 de cada 100 futuros crean valor y casi 20 terminan en default. Si sólo Corteva acorta 30 días, crear valor baja a 31 % y el default sube a 22 %. Si acortan todos, crear valor cae a 18 % y el default sube a 33 %.",
    ],
    mostrar=["Pasar el mouse por las barras del escenario «Todos acortan»: muestra la brecha de caja de 8,1 M."],
    app=["Botón «▸ APP Posición de caja (CFO)»: la deuda y los vencimientos con Corteva, y el plan de caja por banco.", "Volver."],
    puente="«Con las cuatro causas, la respuesta a la segunda pregunta cabe en una cadena.»",
    preguntas=[("¿Corteva va a acortar?", "No lo sabemos; por eso la primera decisión que pedimos es un convenio escrito de plazo. Lo que sí sabemos es cuánto cuesta si lo hace: entre 1,3 y 2,9 M de valor; 10 M si arrastra a todos."),
               ("¿Qué son los cheques endosados con recurso?", "Cheques de clientes que DESAB usó para pagar a proveedores. Si el cliente no paga, el proveedor se los devuelve a DESAB. Son 39 % de lo cobrado. Los rechazos crecen: 104 en 2025 (333 M ARS) y 129 en 2026 hasta octubre (918 M ARS); dos de cada tres vuelven de un proveedor.")])

lam(n=17, id="c2", etapa="Etapa 2 · ¿Por qué pasó?", titulo="Conclusión: ¿por qué pasó?", dur="2 min",
    objetivo="La causa raíz en una cadena.",
    decir=[
        "La respuesta a ¿por qué pasó? es una cadena. [Señalar de izquierda a derecha.] Se terminan las rentas de la macro. Queda a la vista un margen fino. El capital y un plazo que no se cobra multiplican el costo. Los proveedores lo sostienen. Resultado: EVA de menos 5,63 millones y una empresa frágil.",
        "[Leer la frase.] La caída reciente no es que el negocio empeoró: es que se terminaron las rentas que tapaban un margen que siempre fue fino.",
    ],
    mostrar=["Recorrer las cinco cajas con el dedo o el puntero."], app=[],
    puente="«Con estas causas, ¿qué es muy probable que pase?»", preguntas=[])

lam(n=18, id="e3", etapa="Etapa 3 · ¿Qué es probable?", titulo="Portada de la etapa 3", dur="1 min",
    objetivo="Marcar el paso al futuro como rango con probabilidades.",
    decir=["Tercera etapa: ¿qué es muy probable que pase? Semanas seis a diez, dieciocho tareas.",
           "La idea central: el futuro no es un número sino un rango con probabilidades. Al terminar, la empresa tenía que ver sus ventas, márgenes y caja en un rango, saber la probabilidad de quedarse sin caja, tener su curva de riesgo de default, saber cuánto impuesto va a pagar y poder probar decisiones antes de tomarlas."],
    mostrar=[], app=[], puente="«Primero, cómo construimos los pronósticos.»", preguntas=[])

lam(n=19, id="modelos", etapa="Etapa 3 · ¿Qué es probable?", titulo="Tres escalones de pronóstico", dur="3 min",
    objetivo="Mostrar el método (del simple al complejo, gana el que menos se equivoca fuera de la muestra) y que ya está en producción en Tesorería.",
    decir=[
        "Los pronósticos se construyeron en tres escalones. Primero un modelo lineal de referencia: tendencia y estacionalidad. Después un modelo de árboles, gradient boosting, entrenado con 345 mil facturas. Y por último una red neuronal con las mismas variables.",
        "La regla es simple: se queda el que menos se equivoca con datos que no vio. Los probamos contra 41 mil facturas de julio de 2025 a junio de 2026.",
        "En la cobranza de una semana ganó el gradient boosting, con 24,9 % de error; a trece semanas, la red neuronal se equivoca menos, 5,5 %. A trece semanas los errores se compensan y el total es muy confiable.",
        "Y no quedó en un informe: está en producción en la Tesorería. Cada una de las 11.250 facturas abiertas, por 46,5 millones, tiene su fecha probable de cobro. La cobranza de las próximas trece semanas es 15,6 millones, no los 17,5 que habría si todos pagaran al vencimiento.",
    ],
    mostrar=["Pasar el mouse por las barras: la ficha explica el error (WAPE)."],
    app=["Botón «▸ APP Proyección de tesorería»: la proyección diaria con la cobranza esperada por el modelo.", "Aclarar que la proyección a seis meses está en validación con Tesorería.", "Volver."],
    puente="«Con esos modelos simulamos el futuro de la empresa.»",
    preguntas=[("¿Es inteligencia artificial?", "Es aprendizaje automático: modelos que aprenden de la historia de pagos de cada cliente. Se compararon contra un modelo simple y sólo se usan donde mejoran."),
               ("¿Reemplaza a Cobranzas?", "No: les dice a qué facturas llamar primero.")])

lam(n=20, id="montecarlo", etapa="Etapa 3 · ¿Qué es probable?", titulo="El futuro como un rango", dur="3 min",
    objetivo="Hoy el riesgo está fuera del apetito: 36 % de crear valor y 19,6 % de default; con el plan, 70 % y 3,1 %.",
    decir=[
        "Simulamos 124.000 futuros posibles a cinco años, con el costo de capital de cada año atado al riesgo país.",
        "[Hoy.] Con el negocio de hoy, 36 de cada 100 futuros crean valor y casi uno de cada cinco termina en default. Las líneas punteadas son los límites del apetito de riesgo que proponemos: al menos 50 % de crear valor y como máximo 10 % de default. Hoy estamos fuera de los dos.",
        "[Corteva acorta 30 días.] Si el proveedor principal acorta el plazo, todo empeora.",
        "[Todos acortan 30 días.] Si acortan todos, crear valor cae a 18 % y el default sube a 33 %.",
        "[Con el plan completo.] Y con el plan completo, crear valor sube a 70 % y el default baja a 3,1 %. Sólo con ejecución completa.",
    ],
    mostrar=["Tocar los cuatro escenarios en orden."],
    app=["Botón «▸ APP Riesgo del presupuesto» (versión 5): el Monte Carlo del año contra el apetito de riesgo.", "Volver."],
    puente="«¿Y si baja el riesgo país? ¿No se arregla solo?»",
    preguntas=[("¿Qué significa default acá?", "Que el valor de los activos cae por debajo de la deuda: el modelo de Merton. No es una predicción de quiebra; es la probabilidad de que la deuda supere a lo que vale la empresa.")])

lam(n=21, id="riesgopais", etapa="Etapa 3 · ¿Qué es probable?", titulo="Riesgo país y valor", dur="2 min",
    objetivo="Que la macro no arregla el negocio actual, y que el valor económico es un tercio del contable.",
    decir=[
        "El costo del capital está atado al riesgo país: cada 100 puntos básicos de EMBI suben el WACC 1,26 puntos.",
        "[Mover la barra a −400.] Aun con 400 puntos menos de riesgo país, el EVA sigue negativo. La macro no arregla el negocio actual.",
        "A la derecha, tres cifras. El patrimonio económico hoy vale 4,40 millones, contra 13,71 de libros: 0,32 veces. Con el plan completo llega a 28,78. El techo de deuda bancaria que soporta el EBIT real es 3,2 millones, y la deuda ya estaba en 5,16. Y la probabilidad de default a cinco años, 19,6 %.",
    ],
    mostrar=["Mover la barra del riesgo país a la izquierda y a la derecha."],
    app=["Botón «▸ APP Valor presente ajustado»: el valor de la empresa por APV con su sensibilidad.", "Volver."],
    puente="«Y si nada cambia, ¿cómo sería el ejercicio que empezó en julio?»",
    preguntas=[("¿Por qué vale menos que el libro?", "Porque el valor depende de lo que rinde el capital contra lo que cuesta. Si rinde menos, el mercado paga menos que el libro. Por eso el plan apunta al rendimiento del capital y no sólo a la venta.")])

lam(n=22, id="inercia", etapa="Etapa 3 · ¿Qué es probable?", titulo="Si nada cambia", dur="3 min",
    objetivo="Mostrar el ejercicio 2027 inercial (versión 1) contra el plan (versión 5).",
    decir=[
        "La versión 1 del presupuesto es el ejercicio 2027 si nada cambia: mismos márgenes, misma estructura, mismos días.",
        "Da un EBIT de 1,68 millones sobre 145,6 de venta y un EVA de menos 3,76, con la misma medición que usamos en toda la exposición. La estructura queda en 11,4 % de la venta, por encima de su tope los doce meses. Y cuatro de las siete métricas del apetito de riesgo quedan fuera de su límite.",
        "En el gráfico se ve contra el plan, la versión 5: el EBIT pasa de 1,68 a 6,58 y el EVA de menos 3,76 a menos 0,28: casi cero, pero todavía negativo.",
    ],
    mostrar=["Pasar el mouse por las barras grises (sin palancas) y verdes (plan)."],
    app=["Botón «▸ APP Presupuesto base (sin palancas)»: abre el resumen con la versión 1 elegida.", "Cambiar en el filtro a la versión 5 para mostrar la diferencia, o volver y usar la lámina 32.", "Volver."],
    puente="«La respuesta a la tercera pregunta.»",
    preguntas=[("¿Por qué antes el presupuesto daba EVA positivo?", "Porque medía el capital neto de todo el crédito de proveedores. Desde el 1/11 toda la plataforma usa una sola medición: el crédito de proveedores con interés implícito es financiación y el capital paga el costo del negocio. Así el presupuesto, el tablero de Estados y Rentabilidad dicen lo mismo. Comparamos siempre dentro de la misma medida.")])

lam(n=23, id="c3", etapa="Etapa 3 · ¿Qué es probable?", titulo="Conclusión: ¿qué es probable?", dur="1 min",
    objetivo="Cerrar la etapa 3.",
    decir=["[Leer la frase.] Con el negocio de hoy, sólo uno de cada tres futuros crea valor y uno de cada cinco termina en default. El riesgo más grande no está en el mercado: está en el plazo de un proveedor.",
           "Pero el futuro probable no es un destino. La etapa 4 dice qué cambiar para moverlo."],
    mostrar=[], app=[], puente="«Vamos a la pregunta por la que nos contrataron: ¿qué proponemos?»", preguntas=[])

lam(n=24, id="e4", etapa="Etapa 4 · ¿Qué proponemos?", titulo="Portada de la etapa 4", dur="1 min",
    objetivo="Marcar la etapa de decisiones y traspaso.",
    decir=["Cuarta etapa: ¿qué proponemos? Semanas once a trece, doce tareas.",
           "Esta etapa convierte el diagnóstico en decisiones con valor, en un presupuesto con dueños y en un control que se repite cada mes. La última promesa de la tabla es la más importante: que DESAB repita todo esto cada mes, sin nosotros."],
    mostrar=[], app=[], puente="«Primero, la solución de cada causa con su cifra.»", preguntas=[])

lam(n=25, id="soluciones", etapa="Etapa 4 · ¿Qué proponemos?", titulo="Las soluciones y su efecto", dur="3 min",
    objetivo="Cada causa tiene su solución y su efecto en el EVA: de −5,63 a −0,45 en el escenario central.",
    decir=[
        "Esta cascada también sale en vivo de la plataforma. Parte del EVA del ejercicio 26, menos 5,63, y suma el efecto de cada solución.",
        "La más grande: cobrar a 70 días y tener stock a 30 días. Libera 19,5 millones de capital y suma 3,34 al EVA. Después, la lista de precios por plazo, 1,03; el pedido mínimo, 0,35; convertir o cerrar tres plazas, 0,34; y centralizar el back office, 0,12.",
        "Con todas, el EVA llega a menos 0,45 en el escenario central, con un rango de menos 1,92 a más 0,74. [Apagar «Cobro a 70 días».] Miren: si no hacemos la de capital, quedamos cerca de menos 3,8. No hay plan sin capital.",
    ],
    mostrar=["Apagar y prender la primera solución en la lista de la derecha."],
    app=["Botón «▸ APP Causas y soluciones»: cada solución con su indicador, su valor hoy, su meta y su estado.", "Volver."],
    puente="«En valor de la empresa, el plan se ve así.»",
    preguntas=[("¿Llegamos a EVA positivo?", "Con estas cinco soluciones, cerca de cero. El presupuesto 2027 presentado (versión 5) llega a −0,28 M; la versión 6, que suma la automatización administrativa y cobrar antes, pasa a +0,08 M.")])

lam(n=26, id="valor", etapa="Etapa 4 · ¿Qué proponemos?", titulo="Cuánto vale el plan", dur="3 min",
    objetivo="El plan vale entre 6,9 y 23,8 M según la ejecución, separado en tres tipos.",
    decir=[
        "En valor, el plan lleva el patrimonio económico de 4,97 a 28,78 millones en el escenario central: más 23,8.",
        "Lo separamos en tres tipos, porque no valen lo mismo. Mejora que se repite cada año: 8 millones. Caja que se libera una sola vez, por bajar días de cobro y de stock: 12,3. Y una opción que sólo paga si las ventas caen: 3,4.",
        "[Clic en Esperado.] Si multiplicamos cada palanca por su probabilidad de ejecución, el valor esperado es 13,8. [Clic en Piso.] Y el piso, 6,9.",
        "Así lo presentamos: sin prometer de más. Y una advertencia: el primer año, el EVA sigue negativo, menos 1,12. El plan reduce la destrucción el primer año y crea valor después.",
    ],
    mostrar=["Tocar Central, Esperado y Piso."],
    app=["Botón «▸ APP Valor por CFROI»: el valor por CFROI con fuentes y usos de fondos.", "Volver."],
    puente="«Mientras las palancas maduran, hay cinco decisiones defensivas para los próximos treinta días.»",
    preguntas=[("¿Por qué no se suman las palancas a mano?", "Porque comparten clientes, capital y estructura. Cada cifra sale de correr el motor en secuencia con los mismos escenarios.")])

lam(n=27, id="decisiones", etapa="Etapa 4 · ¿Qué proponemos?", titulo="Cinco decisiones", dur="3 min",
    objetivo="Presentar las cinco decisiones defensivas con responsable y plazo.",
    decir=[
        "[Abrir la 1.] Primera: un convenio de plazo con Corteva, firmado en treinta días, con su vigencia y un preaviso. Evita perder entre 1,3 y 2,9 millones de valor; cada treinta días menos de plazo cuestan 1,48 millones por año.",
        "[Abrir la 2.] Segunda: una línea bancaria comprometida de 8,1 millones, de respaldo, no para usar. Lleva la cobertura de caja de 0,55 a 1,35 veces.",
        "[Abrir la 3.] Tercera: dividendos en cero hasta volver al apetito de riesgo. La probabilidad de patrimonio negativo es 5,9 %, sobre el límite de 5 %.",
        "[Abrir la 4.] Cuarta: la lista de precios por plazo, con un piloto en Teodelina. Ya está en el cotizador.",
        "[Abrir la 5.] Quinta: firmar los límites del apetito de riesgo: siete métricas. Hoy estamos fuera de cuatro.",
    ],
    mostrar=["Abrir cada decisión con un clic."],
    app=["Botón «▸ APP Reglas de decisión» (versión 5): qué decidir hoy para que el año dé lo presupuestado.", "Volver."],
    puente="«¿Quién hace qué y cuándo?»", preguntas=[("¿Cuánto cuesta la línea?", "Una comisión de 0,5 % a 1 % anual sobre el monto comprometido: entre 40 y 80 mil dólares por año.")])

lam(n=28, id="ruta", etapa="Etapa 4 · ¿Qué proponemos?", titulo="Hoja de ruta y organización", dur="2 min",
    objetivo="La hoja de ruta 30-60-90 y la organización que la ejecuta.",
    decir=[
        "A treinta días: el convenio con Corteva y la línea, la lista por plazo, el scoring de crédito y los dividendos en cero. A sesenta: el stock por ABC, bajar días de cobro, la planificación impositiva y el costeo por actividad. A noventa: reasignar capital no operativo y volver variable parte de la estructura.",
        "Y la organización que lo ejecuta: cada puesto tiene su manual y sus autorizaciones; quince agentes por puesto, en Administración y Finanzas, Comercial y Granos, buscan los datos y proponen. Decide la persona. Y cada responsable carga su parte del presupuesto en su semana.",
    ],
    mostrar=[], app=["Botón «▸ APP Mellizo digital»: la bandeja de un agente, por ejemplo el de Tesorería, con su propuesta.", "Volver."],
    puente="«Y ahora, lo más importante: cómo todo esto termina en el presupuesto.»", preguntas=[])

lam(n=29, id="presupuesto", etapa="Etapa 4 · ¿Qué proponemos?", titulo="Todo termina en el presupuesto", dur="5 min",
    objetivo="LA LÁMINA CENTRAL: cada causa del diagnóstico es un supuesto del presupuesto 2027 con un objetivo que se controla.",
    decir=[
        "Esta es la lámina que resume todo el trabajo. Cada causa que encontramos en la etapa 2 se convirtió en una palanca en la etapa 4, y cada palanca es hoy un supuesto escrito en el presupuesto 2027, con un objetivo que se controla.",
        "Primera fila: el margen no paga la estructura. Palanca: recortar estructura y cobrarle a Granos lo que usa. Supuesto: fijos y sueldos menos 15 %, variables menos 10 %, Granos a 6 dólares por tonelada. Objetivo: estructura de 14,5 millones, 9,9 % de la venta, con tope por entidad.",
        "Segunda: demasiado capital. Palanca: bajar días de stock y de cobro. Supuesto: inventario menos 5 días desde noviembre y otros 5 desde diciembre; cobro menos 6 días desde enero. Objetivo: capital medio de 9,4 millones.",
        "Tercera: el plazo no se cobra. Palanca: la lista por plazo. Supuesto: el margen del ejercicio 26 más 2,4 puntos, aun perdiendo 5 % de la demanda. Objetivo: margen bruto de 10,9 %; el margen necesario para no perder es 6,4 % y para crear valor, 8,2 %.",
        "Cuarta: la dependencia de los proveedores. Palanca: pronto pago a Corteva y deuda acotada. Supuesto: un punto más de nota de crédito por pronto pago. Objetivo: deuda máxima de 4,66 millones en octubre, cancelada en enero.",
        "El resultado está abajo: venta de 145,9 millones, EBIT de 6,58, EVA de menos 0,28 y quince de los dieciocho objetivos cumplidos: faltan el EVA positivo y los topes de estructura de seis plazas. Sin palancas, el mismo año daba EBIT 1,68 y EVA de menos 3,76. [Pausa.] Esto es lo que el diagnóstico compra.",
    ],
    mostrar=["Recorrer la tabla fila por fila, de izquierda a derecha.", "Cada fila tiene su botón «▸ App» que abre el supuesto o el objetivo."],
    app=["Botón «▸ APP Supuestos» (versión 5): mostrar los supuestos editables (venta, margen, días, estructura, dotación, finanzas, palancas). Señalar inventario, cobro y Granos.", "Ir al menú Presupuesto › Resumen del presupuesto: EVA −0,28, fondos a junio 19,05 y 18 de 18 objetivos.", "Opcional: Presupuesto › Estado de resultados por partida, para mostrar la cascada de la venta al EBIT y el margen necesario.", "Volver."],
    puente="«El presupuesto dice cuánto. La tesorería dice cuándo.»",
    preguntas=[("¿Por qué Granos a 6 dólares por tonelada?", "Es lo que tiene que cobrar Granos para pagar la estructura que usa. Se cobra en el precio del canje en quintales."),
               ("¿El presupuesto está aprobado?", "Todavía no: es la sexta decisión que pedimos hoy. Aprobar exige que se cumplan los 18 objetivos; la versión 5 los cumple."),
               ("¿Qué pasa si cobramos 10 días más tarde?", "El EVA baja a 2,77 y los fondos a junio a 15,3. Con 20 días más, la deuda pasa la línea. Está en la pantalla de reglas.")])

lam(n=30, id="caja", etapa="Etapa 4 · ¿Qué proponemos?", titulo="Y baja a la caja", dur="3 min",
    objetivo="Mostrar que el presupuesto baja a la caja: posición del día, cash flow directo, plan a cuatro semanas.",
    decir=[
        "El presupuesto dice cuánto; la tesorería dice cuándo. Esta cascada sale en vivo: es la posición neta de la última foto. Bancos y caja, más los cheques de terceros en cartera, las inversiones y los granos a cobrar, menos los cheques propios que todavía no se debitaron y los granos a pagar: una posición neta de unos 20,5 millones de dólares.",
        "La tesorería tiene tres herramientas. El cash flow directo: lo real sale del mayor de cada banco, la caja y la cartera, con el cliente o el proveedor de cada movimiento, y lo futuro se proyecta por medio de pago. El plan de caja a cuatro semanas: el agente CFO propone qué pagar, con qué banco y cuándo; las áreas clasifican sus compromisos y Tesorería aprueba. Y la cobranza esperada por el modelo que vimos en la etapa 3.",
        "Con honestidad: la proyección a seis meses está en revisión con Tesorería. Lo validado es la posición, el directo y el plan a cuatro semanas.",
    ],
    mostrar=["Pasar el mouse por cada escalón de la cascada."],
    app=["Botón «▸ APP Posición del día».", "Botón «Cash flow directo»: la grilla de conceptos por día; abrir «Cobranzas de clientes» para mostrar los clientes uno por uno.", "Botón «Posición de caja (CFO)»: el plan por banco a cuatro semanas.", "Volver."],
    puente="«Y acá viene lo nuevo, que es la clave del control.»",
    preguntas=[("¿Por qué la posición incluye cheques?", "Porque en DESAB una parte grande de la cobranza llega en cheques: son caja que todavía no está en el banco. Los propios, a la inversa, son pagos ya hechos que todavía no se debitaron.")])

lam(n=31, id="metas", etapa="Etapa 4 · ¿Qué proponemos?", titulo="Meta contra real", dur="5 min",
    objetivo="LA SEGUNDA LÁMINA CLAVE: la meta queda congelada y cada mes se sabe si se cumple, en el presupuesto y en la caja.",
    decir=[
        "Esto es lo que convierte el presupuesto en gestión. Un problema conocido: cuando pasan los meses, el reforecast reemplaza lo presupuestado por lo real, y la caja reemplaza cada día proyectado por el real. Si sólo queda lo real, se pierde de vista a dónde teníamos que llegar.",
        "Por eso las dos herramientas tienen ahora una meta congelada: una versión del presupuesto que se fija con nombre, fecha y autor, y que nunca se recalcula. Contra ella se mide lo real y la proyección de cierre.",
        "La tabla sale en vivo. La meta de referencia es la versión 3 del 27 de octubre: el plan proyectado de julio a junio antes de conocer lo real. Contra esa vara, de julio a septiembre:",
        "Se vendió más que la meta: 38,7 millones contra 35,4. Pero con menos margen: 7,1 % contra 8,8 %. Por eso el EBIT quedó en menos 1,18 contra menos 0,40, y el EVA en menos 1,12 contra menos 0,51.",
        "En la caja: lo cobrado superó la meta, 38,7 contra 34. Pero se pagó antes a los proveedores, 38,3 contra 31,5, y se tomó deuda bancaria: 3,1 millones a septiembre contra 0,3 previstos.",
        "Y la columna de la derecha dice adónde llega el año: con la proyección vigente, el EVA llega a menos 0,28 contra una meta de más 0,03. Faltan 0,31 millones. Esa brecha es la tarea de los próximos meses: margen, cobro y estructura de las plazas.",
    ],
    mostrar=["Recorrer la tabla: primero la columna «¿Cumple?», después «¿Llega?»."],
    app=["Botón «▸ APP Metas: plan contra real» (versión 5): arriba, «Meta de referencia», con el selector de metas y el botón «Fijar la versión vigente como meta».", "Mostrar las tres tarjetas (la meta, lo real, la proyección de cierre) y la tabla «¿Cumplimos la meta?»: pasar el mouse por un indicador para ver su fórmula.", "Abajo, «Mes a mes: meta, real y proyección»: tocar EBIT y EVA. Después, el gráfico «Dónde teníamos que llegar y dónde vamos».", "Ir al menú Tesorería › Plan de caja contra real: cobranzas y pagos meta contra real mes a mes, cuánto de lo cobrado entró por caja y los fondos netos contra la meta. Abajo, «Cada proyección contra lo que pasó»: cada foto de la caja deja guardada su proyección y se compara sola con el mayor.", "Volver."],
    puente="«Y este control no es de una vez: se repite cada mes.»",
    preguntas=[("¿Por qué la meta es la versión 3 y no la 5?", "Porque la 5 ya tiene lo real de julio a septiembre: compararla contra lo real daría cero. La 3 es la última que proyectó esos meses sin conocerlos. Cuando ustedes aprueben la 5, se fija como meta nueva con un botón y quedan las dos."),
               ("¿El EBIT real no era −0,04?", "Con el costo contable sí. Con el costo kardex, el mismo con que se arma el presupuesto, es −1,18. La pantalla lo aclara en un recuadro."),
               ("¿Por qué cobramos más pero la caja entró menos?", "Porque una parte de lo cobrado no pasa por caja: canje en granos que se liquida después, compensaciones y retenciones. La pantalla de caja muestra que entró por caja el 64 %; hay que conciliarlo con Créditos y Cobranzas.")])

lam(n=32, id="ciclo", etapa="Etapa 4 · ¿Qué proponemos?", titulo="El control de cada mes", dur="2 min",
    objetivo="El ciclo mensual: cerrar, comparar contra la meta, explicar, proyectar, decidir, planificar la caja.",
    decir=[
        "Cada mes, el mismo ciclo. Uno: el cierre del mes, desde el ERP. Dos: el control contra la meta congelada: ¿cumplimos? Tres: por qué se desvió, por volumen, mezcla, margen, estructura y caja, hasta el comprobante. Cuatro: una nueva proyección, lo real más lo que falta, sin tocar la meta. Cinco: la decisión, con las reglas y el apetito de riesgo. Seis: la caja de la semana.",
        "Y arriba de cada pantalla de la app está el pulso del equilibrio financiero: liquidez, rentabilidad, solvencia y riesgo contra su meta.",
    ],
    mostrar=["Tocar una caja del ciclo: abre su pantalla."],
    app=["Botón «▸ APP Control del presupuesto»: la cascada del EBIT presupuestado al real por causa, con apertura por entidad y cuenta.", "Volver."],
    puente="«Antes de cerrar, lo que todavía falta, dicho por nosotros.»", preguntas=[])

lam(n=33, id="pendiente", etapa="Etapa 4 · ¿Qué proponemos?", titulo="Lo que falta cerrar", dur="2 min",
    objetivo="Mostrar con transparencia las observaciones de la revisión crítica y los pendientes.",
    decir=[
        "Pedimos una revisión crítica externa de la memoria. Encontró trece observaciones: cinco ya están incorporadas, seis parcialmente y dos siguen abiertas: conciliar los días de stock y de cobro, y valuar el capital no operativo a su rendimiento real.",
        "Lo que necesitamos de DESAB: diecinueve respuestas al pedido de información, la firma de los supuestos por el CFO y las cuatro reuniones de cierre de etapa.",
        "Y de la plataforma: medir lo real con costo kardex también en el control, validar la proyección de caja a seis meses y registrar los cheques endosados.",
        "Mostrar esto es parte de la calidad del trabajo.",
    ],
    mostrar=[], app=["Botón «▸ APP Entregables por etapa»: el estado de cada tarea.", "Volver."],
    puente="«Y para pasar del diagnóstico a la gestión, les pedimos seis decisiones.»", preguntas=[])

lam(n=34, id="cierre", etapa="Cierre", titulo="Lo que pedimos hoy", dur="4 min",
    objetivo="Que el Directorio tome las seis decisiones, en voz alta y en orden.",
    decir=[
        "Les pedimos seis decisiones.",
        "Uno: el convenio de plazo con Corteva, firmado en treinta días. Dos: la línea comprometida de 8,1 millones: ofertas en treinta días, firmada en sesenta. Tres: dividendos en cero hasta volver al apetito de riesgo. Cuatro: la lista de precios por plazo, con piloto en Teodelina en treinta días. Cinco: firmar hoy los límites del apetito de riesgo.",
        "Y seis, la que convierte todo esto en gestión: aprobar el presupuesto 2027 y fijarlo como meta. Desde noviembre, cada cierre se mide contra esa meta.",
        "[Botón «▸ APP Metas: plan contra real».] Si lo aprueban hoy, lo fijamos ahora mismo: [en la app, filtro Presupuesto en la versión 5, botón «Fijar la versión vigente como meta», nombre «Presupuesto EJ27 aprobado por el Directorio el …»].",
        "Desde mañana, cada mes la plataforma dice si cumplimos la meta, por qué no, y qué cambia el cierre del ejercicio. Muchas gracias.",
    ],
    mostrar=["Leer las seis tarjetas en orden."],
    app=["Si el Directorio aprueba: Metas › «Fijar la versión vigente como meta» con la versión 5 elegida, y «Usar ésta por defecto»."],
    puente="Abrir las preguntas.",
    preguntas=[("¿Cuándo vemos el primer control?", "Con el cierre de noviembre: la pantalla de metas se actualiza sola con el botón «Sincronizar ERP».")])

from guion_nuevas import aplicar
aplicar(L)

GLOSARIO = [
    ("EVA", "Lo que queda después de pagar el costo de todo el capital.", "NOPAT − WACC × capital (+ subsidio de proveedores en la medida de la plataforma)", "EJ26: −5,63 M (plataforma) · −1,81 M (memoria)"),
    ("NOPAT", "Lo que deja la operación después del impuesto, antes de intereses.", "EBIT × (1 − 35 %)", "EJ26: 2,32 M (plataforma)"),
    ("Capital empleado", "Lo que la operación tiene invertido para vender.", "Deudores + inventario + bienes de uso − crédito sin costo", "EJ26: 59,6 M"),
    ("ROIC", "Lo que rinde cada dólar de capital.", "NOPAT ÷ capital empleado", "EJ26: 3,9 %"),
    ("WACC", "Lo que cuesta cada dólar de capital, en dólares, con riesgo país.", "Ke × E/V + Kd × (1 − t) × D/V", "EJ26: 5,80 % con todas las fuentes (09/11/2026); 8,75 % con sólo las fuentes con costo · antes 18,29 % (memoria)"),
    ("Repetible / no repetible", "Lo que rinde el negocio sin la macro / lo que vino de la inflación, los intereses en pesos y la tenencia.", "ROIC = repetible + no repetible", "69 % de la ganancia EJ13–EJ26 fue no repetible"),
    ("Días de cobro", "Cuántos días de venta están sin cobrar.", "Deudores ÷ venta × días", "105 días (EJ26)"),
    ("Punto de equilibrio", "Venta en la que el resultado es cero.", "Estructura ÷ margen de contribución %", "Sobre la venta neta: económico 119,6 · caja 128,1 · financiero 130,0 (venta 136,7). En la app: 124,3 · 133,1 · 135,1 sobre 142,0"),
    ("P(EVA > 0)", "Porción de futuros simulados que crean valor.", "Monte Carlo, 124.000 trayectorias a 5 años", "Hoy 35,6 % · con el plan 70,4 %"),
    ("PD a 5 años", "Probabilidad de que la deuda supere al valor de la empresa.", "Merton prospectivo", "Hoy 19,6 % · con el plan 3,1 %"),
    ("Meta congelada", "Una versión del presupuesto fijada con nombre, fecha y autor que nunca se recalcula.", "Meta contra real contra proyección de cierre", "Meta de referencia: versión 3 (27/10)"),
    ("Reforecast", "Nueva versión del presupuesto: lo real de los meses cerrados más lo que falta.", "Real (meses cerrados) + plan (meses abiertos)", "Versión 5: EVA −0,28 M (medición oficial)"),
]

CIFRAS = [
    ("Venta neta EJ11 → EJ26", "74,8 → 136,7 M USD (la del estado de resultados)"), ("EVA repetible negativo", "13 de 16 ejercicios (informado: 5 de 16)"), ("ROIC / WACC EJ26", "3,6 % / 5,8 %"),
    ("Capital empleado EJ26", "59,6 M (deudores 40,5 · inventario 17,4)"), ("Proveedores en el financiamiento", "81 % · subsidio 2,27 M/año"),
    ("Corteva", "29 % de las compras · 18,16 M de deuda · 2,28 M vencidos (26/10)"), ("Deuda bancaria 19/10", "5,16 M (techo 3,2 M)"),
    ("Cheques endosados con recurso", "42,30 M (39 % de lo cobrado)"), ("Macro en la ganancia EJ13–EJ26", "69 % · EVA sin macro −60,8 M"),
    ("Mostrado vs repetible EJ19–EJ26", "31,7 vs −6,1 M"), ("Plazo: cobra vs cuesta", "8,7 % vs 18,8 % anual"), ("Recargo cosecha y canje", "5,2 cobrado vs 13,1 M"),
    ("Márgenes vs estructura EJ26", "17,7 vs 17,2 M"), ("Puntos de equilibrio EJ26", "119,6 · 128,1 · 130,0 sobre la venta neta de 136,7"),
    ("Monte Carlo", "124.000 trayectorias · P(EVA>0) 35,6 % · PD 19,6 %"), ("Con el plan", "P(EVA>0) 70,4 % · PD 3,1 %"),
    ("Patrimonio económico", "4,40 M vs 13,71 M de libros (0,32×)"), ("Plan de valor", "central 23,8 · esperado 13,8 · piso 6,9 M"),
    ("Soluciones (EVA plataforma)", "−5,63 → −0,45 M (rango −1,92 a +0,74)"), ("Presupuesto EJ27 v5", "venta 145,9 · EBIT 6,58 · EVA −0,28 · 15/18 · fondos jun 19,05"),
    ("Presupuesto EJ27 v1 (sin palancas)", "EBIT 1,68 · EVA −3,76 · estructura 11,4 %"), ("Meta v3 vs real jul–sep", "venta 35,4 vs 38,7 · EBIT −0,40 vs −1,18 · EVA −1,36 vs −2,03"),
    ("EVA del ejercicio: meta vs proyección", "+0,03 vs −0,28 M (faltan 0,31)"), ("Cobranza 13 semanas (modelo)", "15,60 M (17,48 al vencimiento)"),
    ("Granos (1/11)", "29,7 % de la venta · carry cubierto positivo 2,7 % de los días · 260 mil t para EVA ≥ 0 (hoy 177 mil)"),
    ("Automatización del cierre (4.13)", "24.055 h/año · 10.135 h netas liberadas · palanca 247.800 USD · +0,12 M de EVA por año"),
    ("Presupuesto v6 (borrador)", "EVA +0,04 M contra meta +0,035 · 16 de 18 objetivos"),
    ("Pedido de información", "37 de 56 respondidas"), ("Revisión crítica", "13 observaciones: 5 incorporadas · 6 parciales · 2 abiertas"),
]

DIFICILES = [
    ("¿Por qué en algún informe la venta del ejercicio 26 da 140 y acá 136,7?", "La venta es 136,7: la del estado de resultados. La serie de rentabilidad suma además 3,4 millones de bonificaciones y ajustes de precio de granos, que no son venta sino otros ingresos. El resultado y el EVA no cambian: sólo cambia dónde se muestran esos 3,4 millones."),
    ("¿Por qué deberíamos creer en estos números si la contabilidad dice otra cosa?", "Porque se reconstruyeron desde los movimientos del ERP y el puente RT 54 explica cada diferencia con la contabilidad. Cualquier cifra se abre en la app hasta el asiento o la factura. [Mostrarlo en ROIC repetible: clic en un año.]"),
    ("Si siempre destruimos valor, ¿cómo crecimos tanto?", "Porque la macro lo tapaba y los proveedores lo financiaban. Crecer con capital que rinde menos de lo que cuesta es crecer destruyendo valor: la paradoja del crecimiento."),
    ("¿No es todo culpa de la macro?", "La macro explica por qué antes no se veía. Pero ni con 400 puntos menos de riesgo país el negocio actual crea valor. Las causas son internas: margen, capital y plazo."),
    ("¿Qué pasa si no hacemos nada?", "El ejercicio 2027 da EVA −3,76 con la estructura fuera de tope todo el año, y a cinco años uno de cada cinco futuros termina en default."),
    ("¿Cuánto cuesta implementar esto?", "La plataforma ya está instalada y es de DESAB. Lo que cuesta es la gestión: la línea bancaria (0,5 % a 1 % anual) y el tiempo de las áreas para el control mensual."),
    ("¿Qué pasa si Corteva no firma?", "Se refuerza la línea comprometida y se acelera la baja de días de stock, que libera caja propia. El plan de caja a cuatro semanas avisa con tiempo."),
    ("¿Por qué el presupuesto da EVA positivo si la app dice −5,63?", "Son dos medidas: el presupuesto usa la de la memoria (proveedores sin costo). Dentro de cada medida la mejora es la misma; nunca mezclamos medidas en una comparación."),
]
