"""Herramientas de los agentes: leen de los módulos de la plataforma (con el perfil de acceso del puesto) y registran
propuestas y dictámenes. Ninguna escribe en el ERP: la réplica es de sólo lectura y las acciones quedan en la bandeja.

Cada herramienta = (esquema para la API, función(ctx, **entrada) → dict, módulo de la plataforma que necesita).
ctx: {"agente", "plantel", "doa", "corrida", "usuario", "delegar"}.
"""
from __future__ import annotations

import json

from . import almacen as A
from . import plantel as P

MAX_SALIDA = 15000


def _permitido(agente: dict, modulo: str | None) -> bool:
    """El agente ve lo mismo que vería la persona del puesto: perfil sugerido del catálogo → permisos del perfil."""
    if modulo is None or modulo in ("organizacion",):
        return True
    import acceso
    from organizacion import catalogo as K
    cod = K.perfil_de(agente["puesto"])
    perfiles = {**{k: v for k, v in getattr(acceso, "PERFILES_BASE", {}).items()}, **K.PERFILES_NUEVOS}
    nombre, perms = perfiles.get(cod, ("", {}))
    if cod == "DIR":
        return True
    return (perms.get(modulo) or "-") != "-"


# ------------------------------------------------------------------ lectura
def costo_capital() -> dict:
    """Costo de tener 1 USD inmovilizado un año (WACC del último ejercicio de la serie de rentabilidad), con lo que cada
    agente mide el capital que libera o inmoviliza una propuesta, aunque su perfil no vea el módulo de rentabilidad."""
    import rentabilidad
    x = rentabilidad.serie()["filas"][-1]
    return {"ejercicio": x["ej"], "wacc": round(x["wacc"], 4), "tasa_impuesto": rentabilidad.T,
            "uso": "Efecto anual en el EVA de liberar capital = capital liberado × wacc; de cortar ventas = − margen perdido × (1 − tasa_impuesto)."}


def posicion_caja(ctx) -> dict:
    from tesoreria import servicio as S
    r = S.resumen()
    if not r.get("ok"):
        return {"error": r.get("error", "Sin foto de tesorería.")}
    claves = ("fecha_foto", "tc", "disponible", "inversiones", "cheques_terceros", "cheques_propios", "granos_a_cobrar", "granos_a_pagar",
              "posicion_neta", "caja_minima", "saldo_minimo", "fecha_saldo_minimo", "necesidad_financiamiento", "dias_bajo_caja_minima",
              "top_sucursales")
    out = {k: r.get(k) for k in claves}
    out["aviso"] = ("La proyección a 6 meses está EN REVISIÓN (proveedores vencidos, deudores, CER, cheques y préstamos sin validar): "
                    "usá la posición del día; el saldo mínimo y la necesidad de financiamiento no son confiables todavía.")
    return out


def cartera_vencida(ctx, top: int = 20, minimo_usd: float = 5000) -> dict:
    """Saldo de cuenta corriente por cliente con antigüedad FIFO (los cobros cancelan lo más viejo)."""
    import clientes as C
    from clientes.analisis import _f, _rows
    filas = _rows(C._ej_int, """
        SELECT c.IdCliente id, MAX(cl.Categ_Crediticia) cat, MAX(cl.Credito_Total) lim, MAX(cl.IdVendedor) vend,
               SUM(c.ImporteM2) saldo,
               SUM(CASE WHEN c.ImporteM2>0 AND c.Fecha_Vence>=CURDATE() THEN c.ImporteM2 ELSE 0 END) nv,
               SUM(CASE WHEN c.ImporteM2>0 AND c.Fecha_Vence<CURDATE() AND c.Fecha_Vence>=DATE_SUB(CURDATE(),INTERVAL 30 DAY) THEN c.ImporteM2 ELSE 0 END) p30,
               SUM(CASE WHEN c.ImporteM2>0 AND c.Fecha_Vence<DATE_SUB(CURDATE(),INTERVAL 30 DAY) AND c.Fecha_Vence>=DATE_SUB(CURDATE(),INTERVAL 90 DAY) THEN c.ImporteM2 ELSE 0 END) p90
        FROM ctacte c LEFT JOIN clientes cl ON cl.IdCliente=c.IdCliente
        WHERE c.IdStatus<>0 GROUP BY c.IdCliente HAVING SUM(c.ImporteM2) > 1""", 50000)
    cl, tot = [], {"saldo": 0.0, "vencido": 0.0, "mas_30": 0.0, "mas_90": 0.0}
    for r in filas:
        s, nv, p30, p90 = (_f(r[k]) or 0.0 for k in ("saldo", "nv", "p30", "p90"))
        v = max(0.0, s - nv); v30 = max(0.0, v - p30); v90 = max(0.0, v30 - p90)
        tot["saldo"] += s; tot["vencido"] += v; tot["mas_30"] += v30; tot["mas_90"] += v90
        if v >= minimo_usd:
            cl.append({"cliente": int(_f(r["id"])), "categoria": r["cat"], "limite": _f(r["lim"]), "vendedor": int(_f(r["vend"]) or 0),
                       "saldo": round(s), "vencido": round(v), "mas_30": round(v30), "mas_90": round(v90),
                       "sobre_limite": bool((_f(r["lim"]) or 0) > 0 and s > (_f(r["lim"]) or 0)), "sin_limite": not (_f(r["lim"]) or 0)})
    cl.sort(key=lambda x: -x["mas_30"] - x["vencido"] / 10)
    lim = _rows(C._ej_int, "SELECT COUNT(*) n, SUM(Credito_Total>0) con FROM clientes", 1)[0]
    k = costo_capital()
    for x in cl:
        x["costo_capital_anual"] = round(x["vencido"] * k["wacc"])
    return {"totales_usd": {k: round(v) for k, v in tot.items()}, "clientes_con_vencido": len(cl),
            "sin_limite_cargado": sum(1 for x in cl if x["sin_limite"]), "top": cl[:max(1, min(int(top), 60))],
            "limites_en_erp": {"clientes": int(_f(lim["n"]) or 0), "con_limite": int(_f(lim["con"]) or 0)}, "costo_capital": k,
            "nota": "Antigüedad FIFO sobre la cuenta corriente en USD; los cheques en cartera no están descontados. "
                    "Si «con_limite» es 0, el ERP no tiene límites de crédito cargados: el control de ventas sobre el límite no opera, "
                    "y proponer «límite en 0» no cambia nada; la acción efectiva es bloquear la venta a crédito y las entregas, o cargar un límite positivo."}


def ficha_cliente(ctx, cliente: int) -> dict:
    import clientes as C
    from clientes import analisis as AN
    from clientes import vendedores as V
    r = V.cartera(C._ej_int, 0, 12, int(cliente))["clientes"]
    if not r:
        return {"error": f"No existe el cliente {cliente}."}
    c = {k: v for k, v in r[0].items() if k not in ("nombre", "cuit", "asignado", "vta_vend")}     # sin datos personales
    c["vencido"] = max(0.0, (c.get("saldo") or 0) - (c.get("novenc") or 0))
    c["costo_capital"] = costo_capital()
    c["costo_capital_anual_saldo"] = round(max(0.0, c.get("saldo") or 0) * c["costo_capital"]["wacc"])
    c["margen_12m"] = (1 - c["cos"] / c["vta"]) if c.get("vta") else None
    pend = AN.pendientes(C._ej_int, int(cliente)).get("pendientes", [])
    c["pendientes_entrega"] = {"renglones": len(pend), "valor": round(sum(p.get("valor") or 0 for p in pend))}
    try:
        n = C.db_get("nosis", str(int(cliente)))
        n = (n or {}).get("data", n) if isinstance(n, dict) else None
        c["nosis"] = {k: v for k, v in n.items() if k not in ("razon_social", "cuit", "archivo")} if n else None
    except Exception:
        c["nosis"] = None
    c["campos"] = {"lim": "límite de crédito cargado (USD)", "cat": "categoría crediticia", "vta/cos": "venta y costo de 12 meses (USD)",
                   "saldo/novenc": "saldo de cuenta corriente y parte no vencida", "plazo": "plazo promedio pactado (días)",
                   "ch_tot/ch_rech": "cheques recibidos y rechazados en 36 meses"}
    return c


def causas_resumen(ctx) -> dict:
    import causas
    a = causas.arbol()
    p = a["problema"]
    return {"problema": {k: p[k] for k in ("ej", "eva", "roic", "costo_neto", "K", "wacc")},
            "causas": [{"titulo": c["titulo"], "tesis": c["tesis"]} for c in a["causas"]],
            "soluciones": [{"t": s["t"], "eva_anual_central": s["eva"][1], "indicador": s["indicador"], "hoy": s["hoy"], "meta": s["meta"]} for s in a["soluciones"]],
            "cierre": a["cierre"], "nota": "M USD por año, después de impuestos."}


def escala_autorizaciones(ctx, concepto: str) -> dict:
    fila = next((x for x in ctx["doa"] if x["id"] == concepto), None)
    if not fila:
        return {"error": "Concepto desconocido.", "conceptos": [x["id"] for x in ctx["doa"]]}
    return {k: fila.get(k) for k in ("id", "grupo", "concepto", "unidad", "n5", "n4", "n3", "n2", "arriba", "quien", "regla")}


def listar_propuestas(ctx, estado: str = "abiertas") -> dict:
    q = "SELECT id, agente, concepto, titulo, monto, cliente, nivel_req, aprueba, estado, fecha FROM propuestas"
    if estado == "abiertas":
        q += " WHERE estado IN ('en dictamen','para aprobar')"
    q += " ORDER BY id DESC LIMIT 40"
    return {"propuestas": A.filas(q)}


# ------------------------------------------------------------------ acción
def registrar_propuesta(ctx, concepto: str, titulo: str, monto: float, cliente: int, accion: str, fundamento: str,
                        efecto_eva_usd: float, efecto_caja_usd: float) -> dict:
    fila = next((x for x in ctx["doa"] if x["id"] == concepto), None)
    if not fila:
        return {"error": "Concepto desconocido en la escala de autorizaciones."}
    niv, quien = P.nivel_requerido(fila, float(monto))
    a = ctx["agente"]
    pid = A.guardar_propuesta(corrida=ctx["corrida"], agente=a["id"], usuario_origen=ctx["usuario"], fecha=A._ahora(), concepto=concepto,
                              titulo=titulo, monto=float(monto), cliente=int(cliente) or None, accion=accion, fundamento=fundamento,
                              eva=float(efecto_eva_usd), caja=float(efecto_caja_usd), nivel_req=niv, aprueba=quien,
                              estado="en dictamen", dictamenes="[]", pendiente_de=a.get("jefe"))
    jefe = a.get("jefe")
    return {"propuesta": pid, "nivel_requerido": niv, "aprueba": quien,
            "siguiente": f"La dictamina {ctx['plantel'][jefe]['puesto']}." if jefe else "Queda en la bandeja para la persona."}


def dictaminar(ctx, propuesta: int, dictamen: str, motivo: str) -> dict:
    a, p = ctx["agente"], A.propuesta(int(propuesta))
    if not p:
        return {"error": f"No existe la propuesta {propuesta}."}
    if p["estado"] not in ("en dictamen",):
        return {"error": f"La propuesta está «{p['estado']}»: ya no se dictamina."}
    if p["agente"] == a["id"]:
        return {"error": "Cuatro ojos: quien propone no dictamina su propia propuesta."}
    if p["concepto"] not in a["conceptos"] and dictamen == "recomendar_aprobar":
        return {"error": f"Tu puesto no autoriza «{p['concepto']}»: elevala o rechazala."}
    if dictamen == "recomendar_aprobar" and (p["nivel_req"] is None or a["nivel"] > p["nivel_req"]):
        return {"error": f"El monto excede tu escala (requiere: {p['aprueba']}). Elevala con tu opinión en el motivo."}
    d = p["dictamenes"] + [{"agente": a["id"], "puesto": a["puesto"], "dictamen": dictamen, "motivo": motivo, "fecha": A._ahora()}]
    if dictamen == "recomendar_aprobar":
        A.actualizar_propuesta(p["id"], dictamenes=d, estado="para aprobar", aprueba=a["puesto"], pendiente_de=None)
        sig = f"Pasa a la bandeja de la persona del puesto «{a['puesto']}» para que la apruebe o la rechace."
    elif dictamen == "rechazar":
        A.actualizar_propuesta(p["id"], dictamenes=d, estado="rechazada por dictamen", pendiente_de=None)
        sig = "Queda rechazada; la persona puede verla en la bandeja."
    else:
        jefe = a.get("jefe")
        if jefe:
            A.actualizar_propuesta(p["id"], dictamenes=d, pendiente_de=jefe)
            sig = f"Sigue en dictamen: le toca a {ctx['plantel'][jefe]['puesto']} (se le encarga automáticamente al terminar esta tarea)."
        else:
            A.actualizar_propuesta(p["id"], dictamenes=d, estado="para aprobar", pendiente_de=None)
            sig = f"Elevada fuera de los agentes: la decide {p['aprueba']}."
    return {"propuesta": p["id"], "dictamen": dictamen, "siguiente": sig}


def delegar(ctx, agente: str, tarea: str) -> dict:
    a = ctx["agente"]
    if agente not in a["subordinados"]:
        return {"error": f"{agente} no te reporta. Podés delegar a: {', '.join(a['subordinados'])}."}
    return ctx["delegar"](agente, tarea)


# ------------------------------------------------------------------ esquemas
def _obj(props: dict, req: list[str]) -> dict:
    return {"type": "object", "properties": props, "required": req, "additionalProperties": False}


def esquemas(agente: dict, plantel: dict, doa: list[dict]) -> list[dict]:
    conceptos = sorted({x["id"] for x in doa if x["grupo"] in {g for pr in agente["procs"] for g in P.GRUPO_PROC.get(pr, [])}} | set(agente["conceptos"]))
    E = {
        "posicion_caja": ("Posición de caja del día en USD por capas (bancos, inversiones, cheques, granos) y la caja mínima. "
                          "La proyección a 6 meses está en revisión: no la uses para decidir.", _obj({}, [])),
        "cartera_vencida": ("Cartera de clientes con saldo vencido (USD, antigüedad FIFO): totales y los clientes con más vencido a más de 30 días, "
                            "con su límite cargado.", _obj({"top": {"type": "integer", "description": "Cuántos clientes devolver (1 a 60)."},
                                                            "minimo_usd": {"type": "number", "description": "Vencido mínimo para listar un cliente."}}, ["top", "minimo_usd"])),
        "ficha_cliente": ("Ficha de crédito de un cliente por número: límite, categoría, venta y margen de 12 meses, saldo, vencido, plazo, "
                          "cheques rechazados, entregas pendientes e informe Nosis si está cargado.",
                          _obj({"cliente": {"type": "integer", "description": "Número de cliente."}}, ["cliente"])),
        "causas_resumen": ("Diagnóstico de la empresa: por qué destruye valor y qué lo corrige, con el EVA anual de cada solución (M USD).", _obj({}, [])),
        "escala_autorizaciones": ("Fila vigente de la escala de autorizaciones para un concepto: monto máximo por nivel, quién propone y la regla.",
                                  _obj({"concepto": {"type": "string", "enum": [x["id"] for x in doa]}}, ["concepto"])),
        "listar_propuestas": ("Propuestas de la bandeja (las abiertas o todas las recientes), para no repetir lo ya propuesto.",
                              _obj({"estado": {"type": "string", "enum": ["abiertas", "todas"]}}, ["estado"])),
        "registrar_propuesta": ("Registra una propuesta en la bandeja. El sistema calcula qué nivel la aprueba según la escala y la manda a dictamen. "
                                "Usala sólo con datos traídos de las herramientas.",
                                _obj({"concepto": {"type": "string", "enum": conceptos, "description": "Concepto de la escala de autorizaciones."},
                                      "titulo": {"type": "string", "description": "Una línea: qué se propone."},
                                      "monto": {"type": "number", "description": "Monto en la unidad del concepto (USD, o días en «plazo»)."},
                                      "cliente": {"type": "integer", "description": "Número de cliente, o 0 si no aplica."},
                                      "accion": {"type": "string", "description": "Qué hay que hacer exactamente si se aprueba."},
                                      "fundamento": {"type": "string", "description": "Por qué, con las cifras que lo sostienen y los riesgos."},
                                      "efecto_eva_usd": {"type": "number", "description": "Efecto estimado en el EVA anual, USD (negativo si empeora)."},
                                      "efecto_caja_usd": {"type": "number", "description": "Efecto estimado en la caja, USD."}},
                                     ["concepto", "titulo", "monto", "cliente", "accion", "fundamento", "efecto_eva_usd", "efecto_caja_usd"])),
        "dictaminar": ("Dictamina una propuesta en dictamen: recomendar_aprobar (sólo si el monto está dentro de tu escala y tu puesto autoriza el "
                       "concepto), elevar (al nivel siguiente, con tu opinión) o rechazar.",
                       _obj({"propuesta": {"type": "integer"}, "dictamen": {"type": "string", "enum": ["recomendar_aprobar", "elevar", "rechazar"]},
                             "motivo": {"type": "string", "description": "Fundamento del dictamen con cifras."}}, ["propuesta", "dictamen", "motivo"])),
        "delegar": ("Encarga una tarea a un agente que te reporta y devuelve su resumen y las propuestas que registró.",
                    _obj({"agente": {"type": "string", "enum": agente["subordinados"] or ["-"],
                                     "description": "; ".join(f"{s}: {plantel[s]['puesto']}" for s in agente["subordinados"])},
                          "tarea": {"type": "string", "description": "Qué tiene que hacer, con el alcance y lo que esperás de vuelta."}}, ["agente", "tarea"])),
    }
    return [{"name": n, "description": E[n][0], "input_schema": E[n][1], "strict": True} for n in permitidas(agente)]


def permitidas(agente: dict) -> list[str]:
    """Herramientas del agente que su perfil de acceso deja usar (las demás no se le ofrecen)."""
    return [n for n in agente["herramientas"] if n in FUNCIONES and _permitido(agente, FUNCIONES[n][1])]


FUNCIONES = {"posicion_caja": (posicion_caja, "tesoreria"), "cartera_vencida": (cartera_vencida, "clientes"),
             "ficha_cliente": (ficha_cliente, "clientes"), "causas_resumen": (causas_resumen, "causas"),
             "escala_autorizaciones": (escala_autorizaciones, None), "listar_propuestas": (listar_propuestas, None),
             "registrar_propuesta": (registrar_propuesta, None), "dictaminar": (dictaminar, None), "delegar": (delegar, None)}


def ejecutar(ctx, nombre: str, entrada: dict) -> tuple[str, bool]:
    """→ (texto del resultado, es_error). Controla que la herramienta sea del agente y que su perfil vea el módulo."""
    a = ctx["agente"]
    if nombre not in permitidas(a):
        return json.dumps({"error": f"La herramienta {nombre} no es de este agente."}), True
    fn = FUNCIONES[nombre][0]
    try:
        r = fn(ctx, **(entrada or {}))
        txt = json.dumps(r, ensure_ascii=False, default=str)
        if len(txt) > MAX_SALIDA:
            txt = txt[:MAX_SALIDA] + '… [recortado: pedí menos filas]'
        return txt, bool(isinstance(r, dict) and r.get("error"))
    except Exception as e:
        return json.dumps({"error": f"{type(e).__name__}: {e}"}, ensure_ascii=False), True
