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
ESFUERZO = {2: "high", 3: "medium", 4: "medium", 5: "low", 6: "low"}

# herramientas de lectura comunes y las de cada procedimiento (un agente recibe las de los procedimientos donde participa;
# después se filtran por el perfil de acceso del puesto)
LECTURA = ["causas_resumen", "escala_autorizaciones", "listar_propuestas"]
HERR_PROC = {"P02": ["cartera_vencida", "ficha_cliente"], "P07": ["posicion_caja"],
             "P01": ["resumen_comercial", "politica_plazo", "calcular_recargo", "ficha_cliente", "cartera_vencida"],
             "P05": ["posicion_granos", "informe_granos", "politica_plazo"]}

# id → puesto del catálogo, tipo y subordinados. «autoriza_extra»: conceptos de la escala que el puesto ejerce aunque el
# catálogo no lo liste (el Responsable SFC del procedimiento P02 no es un puesto del catálogo: lo cubre el Supervisor).
# «region»: la región comercial del agente (los datos comerciales se le filtran a esa región).
PILOTO = {
    # fase 1 · Administración y Finanzas
    "dir_ayf": {"puesto": "Director de Administración y Finanzas", "tipo": "decisional", "subordinados": ["ger_ayf"]},
    "ger_ayf": {"puesto": "Gerente de Administración y Finanzas", "tipo": "decisional", "subordinados": ["sup_cc", "resp_tes"]},
    "sup_cc": {"puesto": "Supervisor de Cuentas Corrientes", "tipo": "decisional", "subordinados": ["ejec_cc"],
               "autoriza_extra": ["credito"], "nota": "Hace de Responsable SFC del procedimiento P02 (aprueba límites dentro de su escala)."},
    "ejec_cc": {"puesto": "Ejecutiva de Cuentas Corrientes", "tipo": "operativo", "subordinados": []},
    "resp_tes": {"puesto": "Responsable de Tesorería", "tipo": "operativo", "subordinados": []},
    # fase 2 · Marketing, Logística y Comercialización (P01)
    "dir_mlc": {"puesto": "Director de Marketing, Logística y Comercialización", "tipo": "decisional", "subordinados": ["ger_com1", "ger_com2", "ger_com3"]},
    **{f"ger_com{k}": {"puesto": f"Gerente Comercial Región {r}", "tipo": "decisional", "subordinados": [f"rtac{k}"], "region": k}
       for k, r in ((1, "I"), (2, "II"), (3, "III"))},
    **{f"rtac{k}": {"puesto": "RTAC", "tipo": "operativo", "subordinados": [], "region": k,
                    "nota": f"Representás a los RTAC de la región comercial {k}."} for k in (1, 2, 3)},
    # fase 2 · Compras y Granos (P05)
    "dir_cyg": {"puesto": "Director de Compras y Granos", "tipo": "decisional", "subordinados": ["ger_gra"]},
    "ger_gra": {"puesto": "Gerente de Granos", "tipo": "decisional", "subordinados": ["com_gra"]},
    "com_gra": {"puesto": "Comercial de Granos Región I", "tipo": "operativo", "subordinados": []},
}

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
    h = list(dict.fromkeys(t for pr in K.PUESTOS[a["puesto"]].get("procs", []) for t in HERR_PROC.get(pr, []))) + LECTURA
    h.append("registrar_propuesta")              # todos proponen; lo propio lo dictamina el jefe (cuatro ojos)
    if a["tipo"] == "decisional":
        h.append("dictaminar")
    if a["subordinados"]:
        h.append("delegar")
    return h


def _sistema(aid: str, a: dict, plantel: dict, doa: list[dict]) -> str:
    """Instrucción estable del agente (va en caché): identidad, procedimientos, escala, gobierno y reglas de la plataforma."""
    p, d = a["puesto"], K.PUESTOS[a["puesto"]]
    niv = K.nivel_de(p)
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
    for pr in procs:
        L += ["", f"Procedimiento {pr['id']} · {pr['nombre']} (dueño: {pr['dueno']}). Objetivo: {pr['objetivo']}", "Pasos:"]
        L += [f"{i}. {rol}: {txt}" for i, (rol, txt) in enumerate(pr["pasos"], 1)]
        L += ["Controles: " + "; ".join(pr["controles"]), "Indicadores: " + "; ".join(pr["kpis"])]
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
          "- Escribí en castellano rioplatense, claro y sin jerga innecesaria."]
    return "\n".join(L)


def plantel(doa: list[dict] | None = None) -> dict:
    """{id: agente} con puesto, nivel, tipo, modelo, esfuerzo, herramientas, conceptos que dictamina e instrucción."""
    if doa is None:
        import organizacion
        doa = organizacion.doa()
    out = {}
    for aid, a in PILOTO.items():
        if a["puesto"] not in K.PUESTOS:
            continue
        niv = K.nivel_de(a["puesto"])
        d = K.PUESTOS[a["puesto"]]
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
