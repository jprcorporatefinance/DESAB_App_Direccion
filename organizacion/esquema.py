"""Organigrama en esquema: árbol de nodos (personas, vacantes, monotributistas recurrentes y costo de centro sin persona) con
el costo laboral propio y el de toda la rama, para la vista static/vistas/organigrama.js.

Permisos: el esquema (puestos, personas, dotación) lo ve quien tiene «organizacion». Los montos y los monotributistas sólo
con «remuneraciones»: Dirección y RRHH ven todo; un jefe con «sólo ve» ve los montos de su equipo (como en remuneraciones).

GET  /api/organizacion/organigrama            árbol + totales (masa registrada, encubierta, real) + monotributistas
GET  /api/organizacion/monotributo            casos, criterios, umbrales, estado de la extracción del ERP
POST /api/organizacion/monotributo/umbrales   {umbrales: {...}} (remuneraciones C)
POST /api/organizacion/monotributo/clase      {clave, clase|null, nota, reporta_a?} reclasificación a mano (remuneraciones C)
POST /api/organizacion/monotributo/extraer    {meses?} foto por proveedor del ERP en segundo plano (remuneraciones C)
"""
from __future__ import annotations

import organizacion as O

from . import catalogo as K
from . import monotributo as M
from . import remuneraciones as R

RAIZ = "_raiz"
_SUBIR = {"COM_": ["REG2", "DIR_NS"], "CD_": ["LOG", "DIR_NS"], "COMB_": ["COMB_ADM", "DIR_NS"], "GRA_": ["GRA_ADM", "DIR_RB"], "OTROS": ["GG"]}


def _ancla(ps: list[dict], centro: str) -> str:
    """Persona de mayor jerarquía del centro de costo (o de su entidad); si no hay, la raíz."""
    act = [p for p in ps if not p["vacante"]]
    c = [p for p in act if p.get("centro") == centro]
    if not c:
        ent = R.CENTROS.get(centro, ("", ""))[1]
        c = [p for p in act if ent and p.get("entidad") == ent]
    for pref, alt in _SUBIR.items():                      # centro sin gente: la jefatura que lo conduce
        if not c and (centro or "").startswith(pref):
            c = next(([p for p in act if p.get("centro") == a] for a in alt if any(p.get("centro") == a for p in act)), [])
    if not c:
        return RAIZ
    return min(c, key=lambda p: (p["nivel"], -p["equipo"], p["nombre"]))["id"]


def _mono(request, yo: dict, inf: dict) -> dict:
    P = {k: v["v"] for k, v in O.params().items()}
    U = {k: v["v"] for k, v in M.umbrales().items()}
    tasas = {c["centro"]: c["tasa_contrib"] for c in inf["conciliacion"] if c.get("sueldos")}
    try:
        fal_P = {k: v["v"] for k, v in O.fal_params().items()}
    except Exception:
        fal_P = None
    return M.evaluar(U, P, tasas, inf["tc"], inf["mes"], fal_P)


def organigrama(request) -> dict:
    ps = O.personas()
    yo = O._yo(request, ps)
    ve = bool(yo["rem"])
    inf = O.informe(request, None) if ve else None
    tc = (inf or {}).get("tc") or None
    costo = {x["id"]: x for x in (inf or {}).get("personas", [])}
    nodos = [{"id": RAIZ, "tipo": "raiz", "padre": None, "puesto": "Directorio", "nombre": "DESAB", "nivel": 1, "dot": 0}]
    for p in ps:
        n = {"id": p["id"], "tipo": "vacante" if p["vacante"] else "persona", "padre": p["reporta_a"] or RAIZ,
             **{k: p.get(k) for k in ("nombre", "puesto", "nivel", "area", "division", "departamento", "sector", "centro", "centro_nombre", "entidad", "convenio", "nota")},
             "dot": 0 if p["vacante"] else 1}
        x = costo.get(p["id"])
        if x:
            n.update(reg_mes=x["costo_total"], reg_anual=x["costo_anual"], fuente=x["fuente"], fuente_txt=x.get("fuente_txt"),
                     bruto=x.get("bruto"), neto=x.get("neto"), percibe=x.get("percibe_total"))
        nodos.append(n)
    mono, totales = None, None
    if ve:
        visibles = yo["rem"] | ({yo["persona"]["id"]} if yo["persona"] else set())
        if yo["rem_total"]:                                 # costo de cada centro que no tiene persona en el organigrama
            for c in inf["conciliacion"]:
                if c["sin_persona_costo"] > 1 and c["centro"] != "(sin centro)":
                    a = _ancla(ps, c["centro"])
                    nodos.append({"id": f"_sp:{c['centro']}", "tipo": "sin_persona", "padre": a, "puesto": "Costo del centro sin persona en el organigrama",
                                  "nombre": c["nombre"], "centro": c["centro"], "centro_nombre": c["nombre"], "entidad": c["entidad"], "dot": 0,
                                  "equiv": (c["sin_persona"] / inf["sueldo_ref"]) if inf.get("sueldo_ref") else None,
                                  "reg_mes": c["sin_persona_costo"], "reg_anual": c["sin_persona_costo"] / (1 + O.params()["sac"]["v"]) * 13,
                                  "fuente": "contable", "fuente_txt": "Sueldos de la contabilidad del centro que exceden lo asignado a las personas (personal fuera del organigrama, eventuales o imputación cruzada)."})
        try:
            mono = _mono(request, yo, inf)
        except FileNotFoundError as e:
            mono = {"error": str(e), "casos": [], "totales": {}}
        ids = {p["id"] for p in ps}
        for c in mono.get("casos", []):
            a = c.get("reporta_a") if c.get("reporta_a") in ids else _ancla(ps, c["centro"])
            c["ancla"] = a
            c["visible"] = yo["rem_total"] or a in visibles
            if c["clase"] != "encubierto" or not c["visible"]:
                continue
            nodos.append({"id": "_m:" + c["clave"], "tipo": "mono", "padre": a, "clave": c["clave"],
                          "puesto": "Monotributista recurrente" + (" (estimado por cuenta)" if c["origen"] == "cuenta" else ""),
                          "nombre": c["nombre"] if c["origen"] == "proveedor" else c["cuenta_nombre"], "centro": c["centro"],
                          "centro_nombre": R.CENTROS.get(c["centro"], (c["centro"],))[0], "dot": c["personas_est"], "dot_enc": c["personas_est"],
                          "enc_fact_mes": c["facturado_mes"], "enc_fact_anual": c["facturado_anual"],
                          "enc_emp_mes": c["costo_empleado_mes"], "enc_emp_anual": c["costo_empleado_anual"], "origen": c["origen"],
                          "manual": bool(c.get("manual"))})
        if not yo["rem_total"]:
            mono["casos"] = [c for c in mono.get("casos", []) if c["visible"]]
        _extras(mono, yo, ps)
    # ---------------- ramas (suma de la persona y todas sus dependencias)
    hijos: dict = {}
    for n in nodos:
        hijos.setdefault(n["padre"], []).append(n["id"])
    por = {n["id"]: n for n in nodos}
    CAMPOS = ("dot", "dot_enc", "reg_mes", "reg_anual", "enc_fact_mes", "enc_fact_anual", "enc_emp_mes", "enc_emp_anual")

    def rama(i, vistos):
        n = por[i]
        acc = {k: float(n.get(k) or 0) for k in CAMPOS}
        acc["nodos"] = 0
        for h in hijos.get(i, []):
            if h in vistos:
                continue
            vistos.add(h)
            r = rama(h, vistos)
            for k in CAMPOS:
                acc[k] += r[k]
            acc["nodos"] += 1 + r["nodos"]
        n["rama"] = acc
        return acc
    rama(RAIZ, {RAIZ})
    if not ve:
        for n in nodos:
            n["rama"] = {"dot": n["rama"]["dot"], "nodos": n["rama"]["nodos"]}
    else:
        r = por[RAIZ]["rama"]
        visible_total = yo["rem_total"]
        totales = {"registrada_mes": r["reg_mes"], "registrada_anual": r["reg_anual"], "encubierta_fact_mes": r["enc_fact_mes"],
                   "encubierta_fact_anual": r["enc_fact_anual"], "encubierta_emp_mes": r["enc_emp_mes"], "encubierta_emp_anual": r["enc_emp_anual"],
                   "real_mes": r["reg_mes"] + r["enc_fact_mes"], "real_anual": r["reg_anual"] + r["enc_fact_anual"],
                   "regularizada_mes": r["reg_mes"] + r["enc_emp_mes"], "regularizada_anual": r["reg_anual"] + r["enc_emp_anual"],
                   "dotacion_registrada": sum(1 for p in ps if not p["vacante"]), "dotacion_encubierta": r["dot_enc"],
                   "contable_mes": inf["total_contable_ars"] if visible_total else None, "alcance": "total" if visible_total else "equipo"}
    return {"mes": (inf or {}).get("mes"), "tc": tc, "ve_montos": ve, "rem_total": yo["rem_total"], "edita_rem": yo["edita_rem"],
            "yo": yo["persona"]["id"] if yo["persona"] else None, "nodos": nodos, "totales": totales, "monotributo": mono,
            "niveles": K.NIVELES, "fuente_rem": (inf or {}).get("fuente"), "reales": (inf or {}).get("reales"),
            "extraccion": M.estado_extraccion() if ve else None}


def _extras(m: dict, yo: dict, ps: list[dict]):
    m.update(umbrales_def=M.umbrales(), edita=yo["edita_rem"], extraccion=M.estado_extraccion(),
             personas=[{"id": p["id"], "nombre": p["nombre"], "puesto": p["puesto"]} for p in ps if not p["vacante"]])


def monotributo(request) -> dict:
    ps = O.personas()
    yo = O._yo(request, ps)
    if not yo["rem"]:
        raise PermissionError("Los monotributistas y sus montos los ven quienes tienen acceso a las remuneraciones.")
    inf = O.informe(request, None)
    m = _mono(request, yo, inf)
    ids = {p["id"] for p in ps}
    vis = yo["rem"] | ({yo["persona"]["id"]} if yo["persona"] else set())
    for c in m["casos"]:
        c["ancla"] = c.get("reporta_a") if c.get("reporta_a") in ids else _ancla(ps, c["centro"])
    if not yo["rem_total"]:
        m["casos"] = [c for c in m["casos"] if c["ancla"] in vis]
    _extras(m, yo, ps)
    m.update(mes=inf["mes"], tc=inf["tc"])
    return m


def _exige_rem_c(request):
    yo = O._yo(request, O.personas())
    if not yo["edita_rem"]:
        raise PermissionError("Hace falta el permiso de modificar remuneraciones.")
    return yo


def rutas(envolver):
    from starlette.routing import Route
    import nucleo as N

    def r_umbrales(r, b):
        _exige_rem_c(r)
        return {"umbrales": M.guardar_umbrales(b, N.usuario(r))}

    def r_clase(r, b):
        _exige_rem_c(r)
        return M.reclasificar(b, N.usuario(r))

    def r_extraer(r, b):
        _exige_rem_c(r)
        return M.extraer_en_segundo_plano(N.usuario(r), int(b.get("meses") or 24))

    return [
        Route("/api/organizacion/organigrama", envolver(lambda r, b: organigrama(r))),
        Route("/api/organizacion/monotributo", envolver(lambda r, b: monotributo(r))),
        Route("/api/organizacion/monotributo/umbrales", envolver(r_umbrales, escribe=True), methods=["POST"]),
        Route("/api/organizacion/monotributo/clase", envolver(r_clase, escribe=True), methods=["POST"]),
        Route("/api/organizacion/monotributo/extraer", envolver(r_extraer, escribe=True), methods=["POST"]),
    ]
