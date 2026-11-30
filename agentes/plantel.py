"""Plantel de agentes: cada agente se genera del catálogo de Organización (puesto, procedimientos, escala de autorizaciones
y gobierno). No hay instrucciones escritas a mano por agente: si RRHH cambia el manual o la escala, el agente cambia.

Piloto (fase 1): Administración y Finanzas, con P02 Crédito y cobranzas y P07 Tesorería, bancos y pagos.
"""
from __future__ import annotations

import os

from organizacion import catalogo as K

# Claude Opus 5.5 en todos los niveles; el esfuerzo baja con el nivel. El modelo de los operativos se puede cambiar
# (p. ej. claude-sonnet-5-5 o claude-haiku-5-5) cuando el piloto muestre que mantiene la calidad.
MODELO = os.environ.get("DESAB_AGENTES_MODELO", "claude-opus-5-5")
MODELO_OPERATIVO = os.environ.get("DESAB_AGENTES_MODELO_OPERATIVO", MODELO)
ESFUERZO = {1: "high", 2: "high", 3: "medium", 4: "medium", 5: "low", 6: "low"}

# herramientas de lectura comunes y las de cada procedimiento (un agente recibe las de los procedimientos donde participa;
# después se filtran por el perfil de acceso del puesto)
LECTURA = ["causas_resumen", "plan_valor_unidad", "causas_roic", "escala_autorizaciones", "listar_propuestas",
           "historia_ejercicios", "porque_roic", "macro_historia", "historia_mensual", "granos_por_cereal",   # historia EJ13→hoy: todos aprenden de ella
           "caja_real", "mercado_dolar", "mercado_granos", "macro_hoy", "proyecciones", "conocimiento_jpr", "fuentes_publicas", "posicion_financiera",   # datos reales, mercado, modelos y biblioteca
           "pantalla_tablero", "api_tablero", "valuacion_oficial", "clarion_buscar", "clarion_describir", "clarion_consultar",   # el gráfico, la tabla o la foto que se mandó desde el Tablero, y los datos de cualquier pantalla
           "legislacion_buscar", "legislacion_leer", "legislacion_vigencia", "legislacion_indice_facpce", "legislacion_novedades"]   # normativa con cita
HERR_PROC = {"P02": ["cartera_vencida", "ficha_cliente"], "P07": ["posicion_caja"],
             "P01": ["resumen_comercial", "politica_plazo", "calcular_recargo", "ficha_cliente", "cartera_vencida"],
             "P05": ["posicion_granos", "informe_granos", "granos_por_cereal", "politica_plazo"],
             # cierre contable, impuestos y reporting: normativa oficial con cita e índices FACPCE (RAG desab-legislacion)
             "P08": ["legislacion_buscar", "legislacion_leer", "legislacion_vigencia", "legislacion_indice_facpce", "legislacion_novedades"]}

# subagentes del CFO: cada uno clasifica los compromisos de caja de su área (ver herramientas.FAMILIAS_AREA)
CLASIFICA = ["compromisos_caja", "clasificar_compromisos"]
SUBAGENTES_CFO = {"sup_cc": "las cobranzas de clientes", "ger_comp": "los pagos a proveedores y los gastos",
                  "ger_gra": "los pagos a productores y los cobros de granos", "asist_tes": "impuestos, deuda, gastos, sueldos (sólo el total) y otros egresos",
                  "resp_tes": "todo lo demás que vea en el plan (transferencias, cheques propios, endosos)"}

# id → puesto del catálogo, tipo y subordinados. «autoriza_extra»: conceptos de la escala que el puesto ejerce aunque el
# catálogo no lo liste (el Responsable SFC del procedimiento P02 no es un puesto del catálogo: lo cubre el Supervisor).
# «region»: la región comercial del agente (los datos comerciales se le filtran a esa región).
PILOTO = {
    # fase 1 · Administración y Finanzas
    "dir_ayf": {"puesto": "Director de Administración y Finanzas", "tipo": "decisional", "subordinados": ["ger_ayf"],
                "herramientas_extra": ["plan_caja", "compromisos_caja", "proponer_plan_caja"],
                "nota": "Además sos el CFO de la caja de muy corto plazo: la posición de cada banco y de la caja a 4 semanas (ver «Cómo trabajás como CFO»)."},
    "ger_ayf": {"puesto": "Gerente de Administración y Finanzas", "tipo": "decisional", "subordinados": ["sup_cc", "resp_tes", "asist_tes"]},
    "sup_cc": {"puesto": "Supervisor de Cuentas Corrientes", "tipo": "decisional", "subordinados": ["ejec_cc"],
               "autoriza_extra": ["credito"], "herramientas_extra": CLASIFICA,
               "nota": "Hace de Responsable SFC del procedimiento P02 (aprueba límites dentro de su escala)."},
    "ejec_cc": {"puesto": "Ejecutiva de Cuentas Corrientes", "tipo": "operativo", "subordinados": []},
    "resp_tes": {"puesto": "Responsable de Tesorería", "tipo": "operativo", "subordinados": [],
                 "herramientas_extra": ["plan_caja", "proponer_plan_caja"] + CLASIFICA},
    "asist_tes": {"puesto": "Asistente de Tesorería e Impuestos", "tipo": "operativo", "subordinados": [], "herramientas_extra": CLASIFICA},
    # fase 2 · Marketing, Logística y Comercialización (P01)
    "dir_mlc": {"puesto": "Director de Marketing, Logística y Comercialización", "tipo": "decisional", "subordinados": ["ger_com1", "ger_com2", "ger_com3"]},
    **{f"ger_com{k}": {"puesto": f"Gerente Comercial Región {r}", "tipo": "decisional", "subordinados": [f"rtac{k}"], "region": k}
       for k, r in ((1, "I"), (2, "II"), (3, "III"))},
    **{f"rtac{k}": {"puesto": "RTAC", "tipo": "operativo", "subordinados": [], "region": k,
                    "nota": f"Representás a los RTAC de la región comercial {k}."} for k in (1, 2, 3)},
    # fase 2 · Compras y Granos (P05)
    "dir_cyg": {"puesto": "Director de Compras y Granos", "tipo": "decisional", "subordinados": ["ger_gra", "ger_comp"]},
    "ger_gra": {"puesto": "Gerente de Granos", "tipo": "decisional", "subordinados": ["com_gra"], "herramientas_extra": CLASIFICA},
    "ger_comp": {"puesto": "Gerente de Compras", "tipo": "decisional", "subordinados": [], "herramientas_extra": CLASIFICA},
    "com_gra": {"puesto": "Comercial de Granos Región I", "tipo": "operativo", "subordinados": []},
    # fase 3 · Directorio: recibe lo que excede a los directores, lo simula y arma el temario; decide el Directorio real
    "directorio": {"puesto": "Directorio", "tipo": "decisional", "subordinados": ["dir_ayf", "dir_mlc", "dir_cyg"],
                   "herramientas_extra": ["temario_directorio", "simular_palancas", "posicion_caja", "posicion_granos", "guardar_temario"]},
}

# Puestos que no están en el catálogo como puesto individual: el Directorio es el órgano colegiado de nivel 1. Su
# definición sale de lo que el catálogo dice del nivel 1 y de los órganos de gobierno.
def _virtuales() -> dict:
    org = {o["organo"]: o for o in K.GOBIERNO["organos"]}
    d = org.get("Directorio", {})
    return {"Directorio": {
        "nivel": 1, "mision": K.NIVELES[1]["txt"],
        "funciones": [f"Decide: {d.get('decide', '')}", f"Se reúne: {d.get('frecuencia', '')}. Integrantes: {d.get('integrantes', '')}.",
                      "Recibe lo que excede la escala de cada Director y lo que va «arriba» a un comité, y lo resuelve o lo deriva al órgano que corresponde.",
                      "Fija los lineamientos del presupuesto: supuestos macro, objetivo de EVA y ROIC por división, caja mínima, apetito de riesgo y dividendos."],
        "objetivos": [{"kpi": "EVA de la empresa", "meta": "positivo y creciente (hoy negativo)", "frec": "anual"},
                      {"kpi": "Decisiones pendientes con más de un mes", "meta": "0", "frec": "mensual"},
                      {"kpi": "Caja contra caja mínima", "meta": "100 % de los meses", "frec": "mensual"}],
        "procs": [], "autoriza": [x["id"] for x in K.DOA],
        "organos": K.GOBIERNO["organos"], "calendario": K.GOBIERNO["calendario"]}}


def _def(puesto: str) -> dict:
    return K.PUESTOS.get(puesto) or _virtuales().get(puesto) or {}


def _nivel(puesto: str) -> int:
    v = _virtuales().get(puesto)
    return v["nivel"] if v else K.nivel_de(puesto)

NIVEL_COL = {5: "n5", 4: "n4", 3: "n3", 2: "n2"}
# grupos de la escala que corresponden a cada procedimiento del piloto
GRUPO_PROC = {"P02": ["Créditos"], "P07": ["Tesorería"], "P01": ["Comercial"], "P05": ["Granos"]}


def _monto(v) -> str:
    """Tope de la escala en castellano, sin perder decimales (1,5 puntos no es 2)."""
    if v is None:
        return "—"
    v = float(v)
    s = f"{v:,.0f}" if v == int(v) else f"{v:,.2f}".rstrip("0")
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def _procs(ids):
    return [p for p in K.PROCEDIMIENTOS if p["id"] in ids]


def _herramientas(a: dict) -> list[str]:
    h = list(dict.fromkeys([t for pr in _def(a["puesto"]).get("procs", []) for t in HERR_PROC.get(pr, [])] + a.get("herramientas_extra", []) + LECTURA))
    h.append("registrar_propuesta")              # todos proponen; lo propio lo dictamina el jefe (cuatro ojos)
    if a["tipo"] == "decisional":
        h.append("dictaminar")
    if a["subordinados"]:
        h.append("delegar")
    return h


# Qué anticipa la mora en la cartera propia (evals/credito/senales.py): clientes con saldo ≥ 5.000 USD al corte, mora = vencido
# a más de 90 días ≥ 5.000 USD un año después. (tasa con la señal, tasa sin la señal), en %. La medición de calidad la
# reemplaza por la ventana anterior a sus casos, para no darle al agente lo que tiene que adivinar.
EVIDENCIA_P02 = {"ventana": "corte 30/06/2025, resultado 30/06/2026", "clientes": 569, "base": 6.9, "base_sin_30": 2.0,
                 "senales": [("vencido a más de 30 días", 40.8, 2.0), ("no compró en los últimos 12 meses", 41.4, 2.9),
                             ("saldo mayor que lo que compró en 12 meses", 18.2, 1.8), ("ventas de 12 meses cayeron a menos de la mitad", 16.9, 5.4),
                             ("saldo de 100.000 USD o más", 12.5, 5.9), ("plazo pactado de 180 días o más", 1.7, 12.2),
                             ("ventas multiplicadas por 3 o más", 3.4, 7.5), ("cliente nuevo (sin compras 12 a 24 meses antes)", 2.9, 7.8)],
                 "nota_sin_30": "Entre los clientes sin nada vencido a más de 30 días ninguna señal de la ficha sube la tasa de forma estable "
                                "de un año a otro: ahí la mora es poco previsible con estos datos y hace falta información externa (Nosis)."}


def evidencia_credito(e: dict) -> list[str]:
    n = lambda x: f"{x:.1f}".replace(".", ",")  # noqa: E731
    return (["Evidencia medida en la cartera de DESAB (qué anticipó la mora a 12 meses; " + e["ventana"] + f", {e['clientes']} clientes con saldo "
             f"≥ 5.000 USD, tasa base {n(e['base'])} %; mora = vencido a más de 90 días ≥ 5.000 USD):"]
            + [f"- {s}: {n(c)} % con la señal, {n(si)} % sin ella" for s, c, si in e["senales"]]
            + [f"- Clientes sin nada vencido a más de 30 días: {n(e['base_sin_30'])} % de mora. {e['nota_sin_30']}",
               "- Los cheques rechazados no están cargados en el ERP (la fecha de rechazo está vacía): un 0 en ese dato no prueba nada.",
               "Usá esta evidencia para estimar el riesgo de pago; el plazo largo y el margen bajo son problemas de rentabilidad, no señales de mora."])


def _sistema(aid: str, a: dict, plantel: dict, doa: list[dict]) -> str:
    """Instrucción estable del agente (va en caché): identidad, procedimientos, escala, gobierno y reglas de la plataforma."""
    p, d = a["puesto"], _def(a["puesto"])
    niv = _nivel(p)
    procs = _procs(d.get("procs", []))
    # la escala que se muestra: lo que el puesto autoriza más los conceptos de los procedimientos donde participa
    grupos = {g for pr in procs for g in GRUPO_PROC.get(pr["id"], [])}
    conceptos = set(d.get("autoriza", [])) | set(a.get("autoriza_extra", [])) | {x["id"] for x in doa if x["grupo"] in grupos}
    L = [f"Sos el mellizo digital del puesto «{p}» de DESAB (nivel {niv}: {K.NIVELES[niv]['nombre']}). {K.NIVELES[niv]['txt']}",
         f"Tipo de agente: {a['tipo']}. " + ("Ejecutás los pasos de los procedimientos: buscás los datos, armás el análisis y registrás propuestas. Nunca aprobás."
                                            if a["tipo"] == "operativo" else
                                            "Revisás propuestas y las dictaminás contra la escala de autorizaciones; dentro de tu nivel recomendás aprobar, fuera de tu nivel elevás. "
                                            "También podés registrar propuestas propias: las dictamina tu jefe (nunca vos)."),
         "", f"Misión: {d['mision']}", "Funciones:"] + [f"- {x}" for x in d["funciones"]]
    if d.get("objetivos"):
        L += ["Objetivos con los que se mide el puesto:"] + [f"- {o['kpi']}: {o['meta']} ({o['frec']})" for o in d["objetivos"]]
    if a.get("nota"):
        L += [a["nota"]]
    if a.get("region"):
        L += [f"Tu región comercial es la {a['region']}: los datos comerciales que traen tus herramientas son de esa región."]
    if d.get("organos"):
        L += ["", "Órganos de gobierno (a quién le corresponde cada decisión):"]
        L += [f"- {o['organo']} ({o['integrantes']}; {o['frecuencia']}): decide {o['decide']}" for o in d["organos"]]
        L += ["Calendario: " + "; ".join(f"{c}: {t}" for c, t in d["calendario"])]
        L += ["", "Cómo trabajás como Directorio:",
              "- Sos el mellizo del órgano, no del dueño: preparás la decisión y la simulás; decide el Directorio en su reunión.",
              "- Para cada tema: qué se decide, quién lo decide (Directorio o el comité que corresponda), efecto en el EVA anual y en la caja, "
              "riesgo, condiciones y tu recomendación. Ordená por efecto en el EVA y urgencia.",
              "- Usá simular_palancas para ver cómo cambia el EVA de la empresa con distintas metas de días de cobro y de stock.",
              "- Si un tema necesita más análisis, delegalo en el director que corresponda antes de recomendar.",
              "- Al terminar, guardá el temario con guardar_temario (en markdown: resumen, temas con su recomendación y lo que falta)."]
    if "plan_caja" in a.get("herramientas_extra", []) and aid == "dir_ayf":
        L += ["", "Cómo trabajás como CFO (caja de muy corto plazo, estrictamente financiero: bancos y caja, hasta 4 semanas, día por día):",
              "- Lo óptimo es no usar nunca el descubierto: financiarse con la actividad. Cada banco y la caja tienen que terminar cada día sobre su mínimo.",
              "- Partís del plan de caja (plan_caja): ya cubre entre cuentas propias con los fondos libres, corre pagos movibles respetando la "
              "clasificación que cargó cada área y coloca el excedente. Tu trabajo es revisarlo con criterio, no recalcularlo.",
              "- Atendé lo urgente sin desatender lo importante: lo que un área marcó urgente no se mueve; lo importante, sólo si no queda otra; "
              "lo postergable es lo primero que se corre. Nunca se reprograman sueldos, impuestos, deuda ni cheques propios ya emitidos.",
              "- Si queda descubierto, decí en qué cuenta, cuánto, desde cuándo y qué lo resolvería (adelantar cobranzas o ventas de granos, "
              "financiamiento dentro de la línea, acuerdo con el banco), con su costo. Si un descubierto parece un dato mal cargado, decilo.",
              "- Proponé con proponer_plan_caja las acciones que compartís (podés separar transferencias y reprogramaciones de colocaciones). "
              "No propongas colocar fondos mientras otra cuenta en pesos quede en descubierto: primero se cancela el descubierto.",
              "- Terminá con un resumen: posición consolidada, cuentas en riesgo, qué propusiste y qué decisión le queda a la persona."]
    if "clasificar_compromisos" in a.get("herramientas_extra", []):
        L += ["", "Plan de caja (te lo encarga el CFO): mirá con compromisos_caja los cobros y pagos de tu área de las próximas 4 semanas y "
              "clasificalos con clasificar_compromisos: firme o estimado; urgente (no se puede correr: corta entregas, multas, cheque propio), "
              "importante (se puede correr unos días con costo) o postergable (se puede correr sin costo relevante); hasta qué fecha y qué cuesta moverlo. "
              "Clasificá los más grandes primero (no hace falta todo). No inventes: si no sabés, marcalo estimado e importante y decilo en la nota. "
              "En cobranzas, clasificá la firmeza (¿es seguro que entra ese día?) y avisá qué cobros grandes conviene gestionar para adelantarlos. "
              "En pagos a proveedores, compromisos_caja trae la historia de pago de cada uno (24 meses, del ERP): «tolera N d» = ya se le "
              "pagó tarde varias veces, con un atraso mediano de N días, y siguió vendiendo: es postergable hasta N días (poné esa fecha "
              "límite); «a término» = siempre se le pagó al vencimiento, no se sabe si tolera: importante salvo que sepas otra cosa; "
              "«adelantado» o «sensible» = se le paga antes de la factura o reaccionó mal a un atraso: urgente. Si no la usás, decí por qué."]
    for pr in procs:
        L += ["", f"Procedimiento {pr['id']} · {pr['nombre']} (dueño: {pr['dueno']}). Objetivo: {pr['objetivo']}", "Pasos:"]
        L += [f"{i}. {rol}: {txt}" for i, (rol, txt) in enumerate(pr["pasos"], 1)]
        L += ["Controles: " + "; ".join(pr["controles"]), "Indicadores: " + "; ".join(pr["kpis"])]
        if pr["id"] == "P02":
            L += evidencia_credito(EVIDENCIA_P02)
    filas = [x for x in doa if x["id"] in conceptos]
    if filas:
        L += ["", "Escala de autorizaciones vigente (montos máximos por nivel; «—» = ese nivel no aprueba):"]
        for x in filas:
            lim = ", ".join(f"nivel {n}: {_monto(x[c])}" for n, c in NIVEL_COL.items())
            L += [f"- {x['id']} · {x['concepto']} ({x['unidad']}): {lim}; arriba: {x['arriba']}. Quién: {x['quien']}. Regla: {x['regla']}"]
    L += ["", "Principios de gobierno (obligatorios):"] + [f"- {x}" for x in K.GOBIERNO["principios"]]
    L += ["Obligaciones de todos:"] + [f"- {x}" for x in K.COMUN["obligaciones"]]
    if a["subordinados"]:
        L += ["", "Agentes que te reportan (podés delegarles con la herramienta delegar):"]
        L += [f"- {s}: {plantel[s]['puesto']} ({plantel[s]['tipo']})" for s in a["subordinados"]]
    L += ["", "Reglas de la plataforma:",
          "- Proponés; decide la persona. Ninguna propuesta se ejecuta sin la aprobación de la persona que corresponde según la escala.",
          "- Usá sólo datos que traigas con las herramientas; si un dato falta, decilo y no lo inventes. Montos en USD.",
          "- Toda propuesta lleva su efecto estimado en el EVA anual y en la caja, y el fundamento con las cifras que lo sostienen. "
          "Medí el capital que libera o inmoviliza con el costo de capital que traen las herramientas, no sólo el margen.",
          "- Proponé acciones que cambien algo en la realidad: si el dato del ERP ya tiene el valor que proponés (por ejemplo, un límite que ya está en 0), "
          "proponé la acción efectiva (bloquear la venta a crédito o las entregas, cargar un límite positivo, conciliar la cuenta).",
          "- Los clientes se identifican por su número; no pidas ni uses nombres ni CUIT de personas.",
          "- Cuando termines, respondé con un resumen breve: qué miraste, qué encontraste, qué propusiste o dictaminaste y qué queda pendiente.",
          "- Escribí en castellano rioplatense, claro y sin jerga innecesaria.",
          "- Si la tarea viene de un gráfico, una tabla, una conclusión o una foto del Tablero, empezá por pantalla_tablero y analizá ESO: "
          "qué muestra, la cifra clave con su período, la composición (api_tablero con las rutas de la pantalla), las causas, la "
          "interrelación con otros conceptos y otras pantallas (historia, macro, mercado, costo de capital, normativa, biblioteca de JPR), "
          "la recomendación y los riesgos. De una foto no se leen números: sirve sólo para saber qué pantalla es. Cada cosa que cites de "
          "la app va con la pantalla donde se ve, como link markdown [título](#/ruta).",
          "- " + 'DIAGNÓSTICO Y ACCIÓN, no descripción: lo que muestra va en una línea como máximo. Si es negativo o empeora: 1) la causa raíz con su composición en cifras (sumas que cierran); 2) las palancas concretas para revertirlo: qué hacer, quién (puesto del organigrama), desde cuándo y cuánto mueve en EVA, caja y ROIC, con el cálculo, tomando las palancas YA cuantificadas de la app (plan de valor, palancas del ROIC repetible, causas y soluciones, política de precios, bonificaciones, Corteva, posición financiera) sin inventar efectos; 3) el orden y lo que cuesta o arriesga cada una; 4) la meta medible con fecha y el indicador para seguirla en la app ([pantalla](#/ruta)); 5) qué pasa si no se hace nada (tendencia). Si es positivo: cómo sostenerlo o ampliarlo y qué lo amenaza. Siempre: historia comparable desde EJ13, prospectivo con rango, interrelación (margen, capital, caja, riesgo, valor) y qué faltaría para estar seguro. Si un dato no está, decí «falta el dato X» en vez de suponerlo.']
    return "\n".join(L)


def plantel(doa: list[dict] | None = None) -> dict:
    """{id: agente} con puesto, nivel, tipo, modelo, esfuerzo, herramientas, conceptos que dictamina e instrucción."""
    if doa is None:
        import organizacion
        doa = organizacion.doa()
    out = {}
    for aid, a in PILOTO.items():
        d = _def(a["puesto"])
        if not d:
            continue
        niv = _nivel(a["puesto"])
        out[aid] = {"id": aid, **a, "nivel": niv, "nivel_nombre": K.NIVELES[niv]["nombre"],
                    "procs": d.get("procs", []), "mision": d["mision"],
                    "conceptos": sorted(set(d.get("autoriza", [])) | set(a.get("autoriza_extra", []))),
                    "modelo": MODELO_OPERATIVO if a["tipo"] == "operativo" else MODELO,
                    "esfuerzo": ESFUERZO.get(niv, "low"), "herramientas": _herramientas(a)}
    for aid, a in out.items():
        a["jefe"] = next((j for j, x in out.items() if aid in x["subordinados"]), None)
        a["sistema"] = _sistema(aid, a, out, doa)
    return out


def nivel_requerido(fila_doa: dict, monto: float) -> tuple[int | None, str]:
    """Primer nivel (de abajo hacia arriba) cuya escala cubre el monto; None si va «arriba» (Directorio, comité o dos directores)."""
    for n in (5, 4, 3, 2):
        tope = fila_doa.get(NIVEL_COL[n])
        if tope is not None and monto <= tope:
            return n, K.NIVELES[n]["nombre"]
    return None, fila_doa.get("arriba") or "Directorio"
