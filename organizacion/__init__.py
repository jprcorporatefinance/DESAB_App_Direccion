"""Organización: organigrama vivo, escala jerárquica y de autorizaciones, accesos por puesto, manual de puestos y
procedimientos, remuneraciones y costo laboral, y el presupuesto integral construido por cada responsable.

Permisos (acceso/): «organizacion» (ver = todos; editar el organigrama y la escala = RRHH y Dirección) y «remuneraciones»
(Dirección y RRHH ven todo; a un Director o Gerente se le puede dar «sólo ve» y entonces ve sólo su estructura).
La carga de paquetes del presupuesto la hace cada responsable sobre lo suyo aunque su acceso sea de lectura: el control
es por fila (su paquete, el de su equipo o, para aprobar, el de quien le reporta).

GET  /api/organizacion/estructura            organigrama con nivel, división, departamento, perfil sugerido, centro y entidad
GET  /api/organizacion/manual                puestos, procedimientos, gobierno, comunes por nivel, paquetes y calendario
GET  /api/organizacion/autorizaciones        matriz de autorizaciones (con lo editado), perfiles y accesos sugeridos
POST /api/organizacion/autorizaciones        cambia un valor de la matriz (C)
POST /api/organizacion/persona               alta o cambio de una persona (C) · {accion: "baja"} la da de baja
POST /api/organizacion/usuarios              crea usuarios de la plataforma para las personas elegidas (permiso «usuarios» C)
POST /api/organizacion/dotacion-presupuesto  manda la dotación por entidad al presupuesto (dotacion_real del mes) (C)
GET  /api/organizacion/presupuesto           paquetes por responsable, estado, calendario y números de la versión del presupuesto
POST /api/organizacion/paquete               estado / nota / datos de un paquete (control por fila)
GET  /api/remuneraciones/informe?mes=AAAA-MM personas con bruto, neto, costo; subtotales; conciliación contra la contabilidad
POST /api/remuneraciones/parametros          parámetros legales (C)
POST /api/remuneraciones/importar            liquidación real del mes (CSV / pegado de Excel) (C)
POST /api/remuneraciones/actualizar          relee del ERP las cuentas de personal de un mes (C)
GET  /api/organizacion/organigrama           organigrama en esquema con costo propio y de la rama (montos sólo con «remuneraciones»)
GET  /api/organizacion/monotributo           monotributistas recurrentes: empleados encubiertos, servicios y eventuales (esquema.py)
POST /api/organizacion/monotributo/{umbrales,clase,extraer}   criterios, reclasificación a mano y foto del ERP (remuneraciones C)
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib

import nucleo as N

from . import catalogo as K
from . import remuneraciones as R

TITULO = "Organización, puestos, remuneraciones y presupuesto integral"
AQUI = pathlib.Path(__file__).resolve().parent
SEMILLA = AQUI / "datos"
MES_BASE = "2026-09"


# ===================================================================================== almacén
def _con():
    c = N.sqlite("organizacion")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS personas(id TEXT PRIMARY KEY, nombre TEXT, puesto TEXT, area TEXT, reporta_a TEXT, vacante INTEGER DEFAULT 0,
        nota TEXT, centro TEXT, legajo TEXT, usuario TEXT, convenio TEXT, alta TEXT, baja TEXT, orden INTEGER, modificado TEXT, modificado_por TEXT);
    CREATE TABLE IF NOT EXISTS doa(id TEXT, campo TEXT, valor TEXT, usuario TEXT, fecha TEXT, PRIMARY KEY(id, campo));
    CREATE TABLE IF NOT EXISTS params(clave TEXT PRIMARY KEY, valor REAL, usuario TEXT, fecha TEXT);
    CREATE TABLE IF NOT EXISTS costo_contable(ym TEXT PRIMARY KEY, filas TEXT, fuente TEXT, leido TEXT);
    CREATE TABLE IF NOT EXISTS liquidacion(periodo TEXT, persona_id TEXT, datos TEXT, usuario TEXT, fecha TEXT, PRIMARY KEY(periodo, persona_id));
    CREATE TABLE IF NOT EXISTS paquetes(persona_id TEXT, paquete TEXT, estado TEXT, nota TEXT, datos TEXT, usuario TEXT, fecha TEXT, ciclo TEXT,
        PRIMARY KEY(ciclo, persona_id, paquete));
    """)
    if not c.execute("SELECT COUNT(*) FROM personas").fetchone()[0]:
        semilla = json.loads((SEMILLA / "organigrama.json").read_text(encoding="utf-8"))
        ahora = _ahora()
        for i, p in enumerate(semilla["personas"]):
            c.execute("INSERT INTO personas VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (p["id"], p["nombre"], p["puesto"], p.get("area", ""), p.get("reporta_a"), p.get("vacante", 0), p.get("nota", ""),
                       p.get("centro"), p.get("legajo", ""), p.get("usuario", ""), p.get("convenio", ""), p.get("alta", ""), None, i, ahora, "semilla"))
    if not c.execute("SELECT COUNT(*) FROM costo_contable").fetchone()[0]:
        cc = json.loads((SEMILLA / "costo_contable.json").read_text(encoding="utf-8"))
        for ym, v in cc.items():
            c.execute("INSERT INTO costo_contable VALUES(?,?,?,?)", (ym, json.dumps(v["filas"]), v["fuente"], v["leido"]))
    return c


def _ahora():
    return dt.datetime.now().isoformat(timespec="seconds")


def _ciclo() -> str:
    """Ciclo presupuestario vigente: el ejercicio que empieza el próximo 1/7 (EJ28 si estamos en EJ27)."""
    h = dt.date.today()
    return f"EJ{(h.year + (1 if h.month >= 7 else 0) + 1) % 100}"


# ===================================================================================== estructura
def personas(incluir_bajas=False) -> list[dict]:
    with _con() as c:
        cols = [d[0] for d in c.execute("SELECT * FROM personas LIMIT 0").description]
        filas = [dict(zip(cols, r)) for r in c.execute("SELECT * FROM personas ORDER BY orden, nombre")]
    if not incluir_bajas:
        filas = [p for p in filas if not p.get("baja")]
    por_id = {p["id"]: p for p in filas}
    hijos = {}
    for p in filas:
        hijos.setdefault(p["reporta_a"], []).append(p["id"])
    for p in filas:
        p["nivel"] = K.nivel_de(p["puesto"])
        p["convenio"] = p.get("convenio") or K.convenio_de(p["puesto"], p["nivel"])
        p["perfil"] = K.perfil_de(p["puesto"])
        p["entidad"] = R.CENTROS.get(p.get("centro") or "", ("", ""))[1]
        p["centro_nombre"] = R.CENTROS.get(p.get("centro") or "", ("", ""))[0]
        cadena, x, vistos = [], p, set()
        while x and x.get("reporta_a") and x["reporta_a"] in por_id and x["id"] not in vistos:
            vistos.add(x["id"])
            x = por_id[x["reporta_a"]]
            cadena.append(x["id"])
        p["cadena"] = cadena                      # de su jefe directo hacia arriba
        raiz = por_id[cadena[-1]] if cadena else p
        p["division"] = raiz["puesto"].replace("Director de ", "").replace("Director ", "")
        p["director"] = raiz["nombre"]
        ger = next((por_id[i] for i in [p["id"]] + cadena if K.nivel_de(por_id[i]["puesto"]) == 3), None)
        if p["nivel"] <= 2:
            p["departamento"] = "Dirección"
        elif ger:
            p["departamento"] = ger["puesto"].replace("Gerente de ", "Gerencia de ").replace("Gerente ", "Gerencia ")
        else:
            p["departamento"] = (p.get("area") or "Staff de la Dirección")
        jefe4 = next((por_id[i] for i in [p["id"]] + cadena if K.nivel_de(por_id[i]["puesto"]) == 4), None)
        p["sector"] = p.get("area") or (jefe4["puesto"] if jefe4 else "") or p["departamento"]
        p["directos"] = len(hijos.get(p["id"], []))
    def total(i):
        return sum(1 + total(h) for h in hijos.get(i, []) if not por_id[h].get("vacante"))
    for p in filas:
        p["equipo"] = total(p["id"])
    return filas


def _subarbol(ps: list[dict], pid: str) -> set:
    hijos = {}
    for p in ps:
        hijos.setdefault(p["reporta_a"], []).append(p["id"])
    out, pila = set(), [pid]
    while pila:
        x = pila.pop()
        for h in hijos.get(x, []):
            if h not in out:
                out.add(h)
                pila.append(h)
    return out


def _yo(request, ps: list[dict]) -> dict:
    """Quién pide: su persona del organigrama (por usuario o por nombre) y su alcance."""
    import acceso
    perm = getattr(request.state, "permisos", None) or {}
    fila = getattr(request.state, "fila", None) or {}
    usuario = N.usuario(request)
    yo = next((p for p in ps if (p.get("usuario") or "").lower() == usuario.lower()), None) \
        or next((p for p in ps if fila.get("nombre") and K.norm(p["nombre"]) == K.norm(fila.get("nombre"))), None)
    direccion = acceso.SIN_LOGIN or fila.get("perfil") == "DIR" or perm.get("organizacion") == "C"
    rem_total = acceso.SIN_LOGIN or fila.get("perfil") == "DIR" or perm.get("remuneraciones") == "C"
    alcance = {p["id"] for p in ps} if direccion else ((_subarbol(ps, yo["id"]) | {yo["id"]}) if yo else set())
    rem = {p["id"] for p in ps} if rem_total else ((_subarbol(ps, yo["id"])) if (yo and perm.get("remuneraciones", "-") != "-") else set())
    return {"persona": yo, "direccion": direccion, "alcance": alcance, "rem": rem, "rem_total": rem_total,
            "edita_org": acceso.SIN_LOGIN or perm.get("organizacion") == "C", "edita_rem": acceso.SIN_LOGIN or perm.get("remuneraciones") == "C",
            "admin_usuarios": acceso.SIN_LOGIN or perm.get("usuarios") == "C", "usuario": usuario}


def _publico(p: dict) -> dict:
    return {k: p.get(k) for k in ("id", "nombre", "puesto", "area", "reporta_a", "vacante", "nota", "centro", "centro_nombre", "entidad", "legajo",
                                   "usuario", "convenio", "alta", "nivel", "perfil", "cadena", "division", "director", "departamento", "sector",
                                   "directos", "equipo")}


def estructura(request) -> dict:
    ps = personas()
    yo = _yo(request, ps)
    activos = [p for p in ps if not p["vacante"]]
    porniv = {n: sum(1 for p in activos if p["nivel"] == n) for n in K.NIVELES}
    span = [p["directos"] for p in ps if p["directos"]]
    return {"personas": [_publico(p) for p in ps], "niveles": K.NIVELES, "alcance_nivel": K.ALCANCE_NIVEL,
            "kpis": {"personas": len(activos), "vacantes": sum(1 for p in ps if p["vacante"]), "directores": porniv[2], "gerentes": porniv[3],
                     "mandos_medios": porniv[4], "por_nivel": porniv, "tramo_control_medio": (sum(span) / len(span)) if span else 0,
                     "max_directos": max(span) if span else 0, "sin_centro": sum(1 for p in activos if not p.get("centro")),
                     "divisiones": len({p["director"] for p in ps})},
            "centros": {k: {"nombre": v[0], "entidad": v[1]} for k, v in R.CENTROS.items()},
            "yo": {k: yo[k] for k in ("direccion", "rem_total", "edita_org", "edita_rem", "admin_usuarios", "usuario")} | {"persona": yo["persona"]["id"] if yo["persona"] else None,
                                                                                                                           "ve_rem": bool(yo["rem"])}}


# ===================================================================================== manual y autorizaciones
def manual() -> dict:
    ps = personas()
    ocup = {}
    for p in ps:
        ocup.setdefault(p["puesto"], []).append({"id": p["id"], "nombre": p["nombre"], "area": p.get("area"), "vacante": p["vacante"]})
    puestos = []
    for pu in sorted(ocup, key=lambda x: (K.nivel_de(x), x)):
        d = K.definicion(pu)
        n = K.nivel_de(pu)
        jefes = sorted({x["puesto"] for p in ps if p["puesto"] == pu for x in ps if x["id"] == p["reporta_a"]})
        superv = sorted({x["puesto"] for p in ps if p["puesto"] == pu for x in ps if x["reporta_a"] == p["id"]})
        puestos.append({"puesto": pu, "nivel": n, "nivel_nombre": K.NIVELES[n]["nombre"], "ocupantes": ocup[pu], "reporta_a": jefes, "supervisa": superv,
                        "perfil": K.perfil_de(pu), "convenio": K.convenio_de(pu, n), **d,
                        "derechos_todos": d["derechos"] + K.POR_NIVEL.get(n, {}).get("derechos", []) + K.COMUN["derechos"],
                        "obligaciones_todas": d["obligaciones"] + K.POR_NIVEL.get(n, {}).get("obligaciones", []) + K.COMUN["obligaciones"]})
    return {"puestos": puestos, "procedimientos": [{**p, "pasos": [{"quien": a, "que": b} for a, b in p["pasos"]]} for p in K.PROCEDIMIENTOS],
            "gobierno": {**K.GOBIERNO, "calendario": [{"cuando": a, "que": b} for a, b in K.GOBIERNO["calendario"]]},
            "niveles": K.NIVELES, "paquetes": {k: {**v, "datos": [{"dato": a, "unidad": b, "fuente": c} for a, b, c in v["datos"]]} for k, v in K.PAQUETES.items()},
            "calendario": [{"semana": a, "que": b, "quien": c} for a, b, c in K.CALENDARIO_PPTO], "alcance_nivel": K.ALCANCE_NIVEL}


def doa() -> list[dict]:
    with _con() as c:
        ov = {(i, k): (v, u, f) for i, k, v, u, f in c.execute("SELECT * FROM doa")}
    out = []
    for d in K.DOA:
        x = dict(d)
        for k in ("n5", "n4", "n3", "n2", "arriba", "regla", "quien"):
            if (d["id"], k) in ov:
                v, u, f = ov[(d["id"], k)]
                x[k] = (None if v in ("", "null", None) else float(v)) if k.startswith("n") else v
                x.setdefault("editado", []).append({"campo": k, "usuario": u, "fecha": f})
        out.append(x)
    return out


def autorizaciones(request) -> dict:
    import acceso
    ps = personas()
    usuarios = {u["usuario"]: u for u in acceso.listar()}
    por_nombre = {K.norm(u.get("nombre") or ""): u for u in usuarios.values()}
    perfiles = acceso.perfiles()
    D = doa()
    filas = []
    for p in ps:
        if p["vacante"]:
            continue
        u = usuarios.get((p.get("usuario") or "").lower()) or por_nombre.get(K.norm(p["nombre"]))
        puede = [{"id": d["id"], "concepto": d["concepto"], "unidad": d["unidad"], "limite": d.get(f"n{p['nivel']}")} for d in D
                 if p["nivel"] >= 2 and d["id"] in K.definicion(p["puesto"])["autoriza"]]
        filas.append({"id": p["id"], "nombre": p["nombre"], "puesto": p["puesto"], "nivel": p["nivel"], "division": p["division"],
                      "departamento": p["departamento"], "perfil_sugerido": p["perfil"],
                      "perfil_nombre": (perfiles.get(p["perfil"]) or {}).get("nombre", K.PERFILES_NUEVOS.get(p["perfil"], ("",))[0]),
                      "usuario": u["usuario"] if u else None, "perfil_actual": u["perfil"] if u else None, "activo": u["activo"] if u else None,
                      "coincide": bool(u and u["perfil"] == p["perfil"]), "autoriza": puede})
    return {"doa": D, "niveles": K.NIVELES, "personas": filas, "perfiles": perfiles, "modulos": acceso.MODULOS, "alcance_nivel": K.ALCANCE_NIVEL,
            "yo": {"edita": _yo(request, ps)["edita_org"], "admin_usuarios": _yo(request, ps)["admin_usuarios"]}}


def _usuario_sugerido(nombre: str, usados: set) -> str:
    partes = K.norm(nombre).split()
    base = (partes[0][0] + (partes[-1] if len(partes) > 1 else "")).replace("ñ", "n")
    base = "".join(ch for ch in base if ch.isalnum())[:20] or "usuario"
    u, i = base, 2
    while u in usados:
        u, i = f"{base}{i}", i + 1
    return u


def crear_usuarios(ids: list[str], vendedores: dict, quien: str) -> list[dict]:
    import acceso
    ps = {p["id"]: p for p in personas()}
    usados = {u["usuario"] for u in acceso.listar()}
    out = []
    for i in ids:
        p = ps.get(i)
        if not p or p["vacante"]:
            continue
        u = (p.get("usuario") or "").lower() or _usuario_sugerido(p["nombre"], usados)
        datos = {"usuario": u, "nombre": p["nombre"], "perfil": p["perfil"], "nota": f"{p['puesto']} · creado desde el organigrama"}
        if p["perfil"] == "VEN":
            datos["vendedor"] = (vendedores or {}).get(i)
            if not datos["vendedor"]:
                out.append({"id": i, "nombre": p["nombre"], "error": "Falta el número de vendedor del ERP"})
                continue
        try:
            r = acceso.crear_o_cambiar(datos, quien)
            usados.add(u)
            with _con() as c:
                c.execute("UPDATE personas SET usuario=?, modificado=?, modificado_por=? WHERE id=?", (u, _ahora(), quien, i))
            out.append({"id": i, "nombre": p["nombre"], "usuario": u, "perfil": p["perfil"], "clave_temporal": r.get("clave_temporal")})
        except ValueError as e:
            out.append({"id": i, "nombre": p["nombre"], "error": str(e)})
    N.historial(quien, "organizacion", "usuarios desde organigrama", json.dumps([{k: x.get(k) for k in ("usuario", "perfil", "error")} for x in out])[:1900])
    return out


def guardar_persona(b: dict, quien: str) -> dict:
    campos = ("nombre", "puesto", "area", "reporta_a", "vacante", "nota", "centro", "legajo", "usuario", "convenio", "alta")
    with _con() as c:
        if b.get("accion") == "baja":
            c.execute("UPDATE personas SET baja=?, modificado=?, modificado_por=? WHERE id=?", (b.get("fecha") or dt.date.today().isoformat(), _ahora(), quien, b["id"]))
            c.execute("UPDATE personas SET reporta_a=(SELECT reporta_a FROM personas WHERE id=?) WHERE reporta_a=?", (b["id"], b["id"]))
            N.historial(quien, "organizacion", "baja de persona", b["id"], b["id"])
            return {"id": b["id"]}
        if b.get("reporta_a") and b.get("id") and b["reporta_a"] in _subarbol(personas(), b["id"]) | {b["id"]}:
            raise ValueError("No puede reportar a alguien de su propio equipo.")
        if b.get("id") and c.execute("SELECT 1 FROM personas WHERE id=?", (b["id"],)).fetchone():
            sets = [k for k in campos if k in b]
            c.execute(f"UPDATE personas SET {', '.join(k + '=?' for k in sets)}, modificado=?, modificado_por=? WHERE id=?",
                      [b[k] for k in sets] + [_ahora(), quien, b["id"]])
            N.historial(quien, "organizacion", "cambio de persona", json.dumps({k: b[k] for k in sets}, ensure_ascii=False), b["id"])
            return {"id": b["id"]}
        if not (b.get("nombre") and b.get("puesto")):
            raise ValueError("Nombre y puesto son obligatorios.")
        import re
        pid = re.sub(r"[^a-z0-9]+", "-", K.norm(b["nombre"])).strip("-") or "persona"
        while c.execute("SELECT 1 FROM personas WHERE id=?", (pid,)).fetchone():
            pid += "-2"
        orden = (c.execute("SELECT MAX(orden) FROM personas").fetchone()[0] or 0) + 1
        c.execute("INSERT INTO personas(id,nombre,puesto,area,reporta_a,vacante,nota,centro,legajo,usuario,convenio,alta,orden,modificado,modificado_por) "
                  "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (pid, b["nombre"], b["puesto"], b.get("area", ""), b.get("reporta_a"), int(b.get("vacante") or 0),
                                                           b.get("nota", ""), b.get("centro"), b.get("legajo", ""), b.get("usuario", ""), b.get("convenio", ""),
                                                           b.get("alta") or dt.date.today().isoformat(), orden, _ahora(), quien))
        N.historial(quien, "organizacion", "alta de persona", json.dumps(b, ensure_ascii=False)[:1500], pid)
        return {"id": pid}


def guardar_persona_control(request, b: dict, quien: str) -> dict:
    """Alta de una persona (no vacante) en un sector que ya pasa su límite de costo laboral: se frena salvo excepción fundada."""
    nuevo = not b.get("id") and b.get("accion") != "baja"
    if nuevo and not int(b.get("vacante") or 0) and b.get("centro"):
        ent = (R.CENTROS.get(b["centro"]) or (None, None))[1]
        s = control_tope(request, ent) if ent else None
        if s and (s.get("exceso_usd") or 0) > 0:
            exc = (b.get("excepcion_tope") or "").strip()
            if not exc:
                mil = f"{s['exceso_usd'] / 1000:,.0f}".replace(",", ".")
                dmax = f"{s.get('dotacion_max') or 0:.1f}".replace(".", ",")
                raise ValueError(f"«{s['entidad']}» ya pasa su límite de costo laboral en {mil} mil USD por año "
                                 f"({s['personas']} personas; con el costo medio actual el límite alcanza para {dmax}). "
                                 "Para incorporar hace falta la excepción de la Dirección con su fundamento.")
            N.historial(quien, "organizacion", "excepción al límite de costo laboral", f"{s['entidad']}: {exc}"[:1500], None)
    return guardar_persona(b, quien)


def dotacion_a_presupuesto(quien: str) -> dict:
    """Escribe la dotación del organigrama por entidad en dotacion_real del presupuesto (lo que pedía el LEEME, punto 4)."""
    ps = [p for p in personas() if not p["vacante"]]
    ym = dt.date.today().strftime("%Y-%m")
    por = {}
    for p in ps:
        por[p["entidad"] or "Dirección y administración"] = por.get(p["entidad"] or "Dirección y administración", 0) + 1
    ahora = _ahora()
    with _ppto() as c:
        c.execute("CREATE TABLE IF NOT EXISTS dotacion_real(ym TEXT, entidad TEXT, personas REAL, usuario TEXT, fecha TEXT, PRIMARY KEY(ym, entidad))")
        c.execute("CREATE TABLE IF NOT EXISTS historial(fecha TEXT, usuario TEXT, version INTEGER, accion TEXT, detalle TEXT)")
        for e, n in por.items():
            c.execute("INSERT OR REPLACE INTO dotacion_real VALUES(?,?,?,?,?)", (ym, e, float(n), quien, ahora))
        c.execute("INSERT INTO historial VALUES(?,?,?,?,?)", (ahora, quien, None, "dotacion_real", f"desde el organigrama: {json.dumps(por, ensure_ascii=False)}"[:1500]))
    return {"mes": ym, "entidades": por}


# ===================================================================================== remuneraciones
def params() -> dict:
    with _con() as c:
        ov = {k: v for k, v, *_ in c.execute("SELECT * FROM params")}
    return {k: {**v, "v": ov.get(k, v["v"]), "editado": k in ov} for k, v in R.PARAMS.items()}


def meses_contables() -> list[str]:
    with _con() as c:
        return [r[0] for r in c.execute("SELECT ym FROM costo_contable ORDER BY ym")]


def informe(request, mes: str | None) -> dict:
    ps = personas()
    yo = _yo(request, ps)
    if not yo["rem"]:
        raise PermissionError("Tu usuario no tiene acceso a las remuneraciones.")
    meses = meses_contables()
    mes = mes if mes in meses else (meses[-1] if meses else MES_BASE)
    with _con() as c:
        r = c.execute("SELECT filas, fuente, leido FROM costo_contable WHERE ym=?", (mes,)).fetchone()
        liq = {pid: {**json.loads(d), "periodo": per, "usuario": u} for per, pid, d, u, f in c.execute("SELECT * FROM liquidacion WHERE periodo=?", (mes,))}
    filas = json.loads(r[0]) if r else []
    P = {k: v["v"] for k, v in params().items()}
    calc = R.calcular(ps, filas, P, liq)
    porid = {p["id"]: p for p in ps}
    out = []
    for x in calc["personas"]:
        if x["id"] not in yo["rem"]:
            continue
        p = porid[x["id"]]
        out.append({**{k: p.get(k) for k in ("id", "nombre", "puesto", "nivel", "division", "director", "departamento", "sector", "centro", "centro_nombre",
                                               "entidad", "convenio", "reporta_a")}, **x})
    concil = calc["conciliacion"] if yo["rem_total"] else []
    return {"mes": mes, "meses": meses, "fuente": r[1] if r else "", "leido": r[2] if r else "", "tc": calc["tc"], "sueldo_ref": calc["sueldo_ref"],
            "total_contable_ars": calc["total_ars"] if yo["rem_total"] else None, "personas": out, "conciliacion": concil, "params": params(),
            "reales": sum(1 for x in out if x["fuente"] == "real"), "alcance": "total" if yo["rem_total"] else "equipo",
            "edita": yo["edita_rem"], "centros": {k: v[0] for k, v in R.CENTROS.items()}}


def guardar_params(b: dict, quien: str):
    with _con() as c:
        for k, v in (b.get("params") or {}).items():
            if k in R.PARAMS:
                if v is None or v == "":
                    c.execute("DELETE FROM params WHERE clave=?", (k,))
                else:
                    c.execute("INSERT OR REPLACE INTO params VALUES(?,?,?,?)", (k, float(v), quien, _ahora()))
    N.historial(quien, "organizacion", "parámetros de remuneraciones", json.dumps(b.get("params"))[:1500])


def importar(b: dict, quien: str) -> dict:
    per = b.get("periodo") or MES_BASE
    filas = R.leer_liquidacion(b.get("texto") or "")
    ps = [p for p in personas() if not p["vacante"]]
    por_leg = {(p.get("legajo") or "").strip(): p for p in ps if p.get("legajo")}
    por_nom = {K.norm(p["nombre"]): p for p in ps}
    def buscar(f):
        if f.get("legajo") and f["legajo"] in por_leg:
            return por_leg[f["legajo"]]
        n = K.norm(f.get("nombre") or "")
        if n in por_nom:
            return por_nom[n]
        pal = set(n.replace(",", " ").split())          # «Apellido, Nombre» o con segundo nombre
        cand = [p for k, p in por_nom.items() if pal and set(k.split()) <= pal]
        return cand[0] if len(cand) == 1 else None
    ok, sin = [], []
    with _con() as c:
        for f in filas:
            p = buscar(f)
            if not p:
                sin.append(f.get("nombre") or f.get("legajo"))
                continue
            c.execute("INSERT OR REPLACE INTO liquidacion VALUES(?,?,?,?,?)", (per, p["id"], json.dumps(f), quien, _ahora()))
            if f.get("legajo") and not p.get("legajo"):
                c.execute("UPDATE personas SET legajo=? WHERE id=?", (f["legajo"], p["id"]))
            ok.append(p["nombre"])
    N.historial(quien, "organizacion", "importación de liquidación", f"{per}: {len(ok)} personas, {len(sin)} sin identificar")
    return {"periodo": per, "cargadas": len(ok), "sin_identificar": sin}


def actualizar_contable(ym: str, quien: str) -> dict:
    filas = R.leer_mes_erp(ym)
    with _con() as c:
        c.execute("INSERT OR REPLACE INTO costo_contable VALUES(?,?,?,?)", (ym, json.dumps(filas), "ERP (réplica de sólo lectura), cuentas de personal del mes", _ahora()))
    N.historial(quien, "organizacion", "costo contable releído", f"{ym}: {len(filas)} cuentas")
    return {"mes": ym, "cuentas": len(filas)}


# ===================================================================================== presupuesto integral
def _ppto():
    """Base del presupuesto (la misma que usa ppto_servicio) sin importar el motor."""
    import sqlite3
    return sqlite3.connect(N.TRABAJO / "presupuesto.sqlite", timeout=30)


def _version_ppto() -> dict | None:
    try:
        if not (N.TRABAJO / "presupuesto.sqlite").exists():
            return None
        with _ppto() as c:
            r = c.execute("SELECT id, nombre, estado, modificado, supuestos FROM versiones ORDER BY CASE estado WHEN 'aprobado' THEN 0 ELSE 1 END, id DESC LIMIT 1").fetchone()
        if not r:
            return None
        s = json.loads(r[4])
        ent = {}
        for e, n in (s.get("negocios") or {}).items():
            ent.setdefault(e, {})["ventas"] = sum(x["venta"] * (1 + x.get("crecimiento", 0)) for x in n["rubros"].values())
            ent[e]["margen"] = sum(x["venta"] * (1 + x.get("crecimiento", 0)) * x.get("margen", 0) for x in n["rubros"].values())
        for e, x in (s.get("estructura") or {}).items():
            ent.setdefault(e, {})["sueldos"] = abs(x.get("sueldos_base") or 0)
            ent[e]["dotacion"] = sum(d.get("personas", 0) for d in x.get("dotacion", []))
            ent[e]["estructura"] = abs(sum(l.get("anual", l.get("real_base", 0)) or 0 for l in x.get("lineas", [])))
        return {"id": r[0], "nombre": r[1], "estado": r[2], "modificado": r[3], "ej": s.get("ej"), "entidades": ent}
    except Exception as e:  # el presupuesto puede no estar instalado o vacío
        return {"error": f"{type(e).__name__}: {e}"}


ESTADOS = {"pendiente": "Pendiente", "en_carga": "En carga", "enviado": "Enviado para aprobar", "observado": "Observado", "aprobado": "Aprobado"}


def presupuesto(request) -> dict:
    ps = personas()
    yo = _yo(request, ps)
    ciclo = _ciclo()
    with _con() as c:
        reg = {(pid, paq): {"estado": e, "nota": n, "datos": json.loads(d or "{}"), "usuario": u, "fecha": f}
               for pid, paq, e, n, d, u, f, cic in c.execute("SELECT * FROM paquetes WHERE ciclo=?", (ciclo,))}
    porid = {p["id"]: p for p in ps}
    sub = {p["id"]: _subarbol(ps, p["id"]) for p in ps}
    inst = []
    for p in ps:
        if p["vacante"]:
            continue
        for k in K.definicion(p["puesto"])["paquetes"]:
            if k not in K.PAQUETES:
                continue
            r = reg.get((p["id"], k), {"estado": "pendiente", "nota": "", "datos": {}, "usuario": None, "fecha": None})
            ents = sorted({porid[i]["entidad"] for i in sub[p["id"]] | {p["id"]} if porid[i]["entidad"]})
            jefe = porid.get(p["reporta_a"])
            inst.append({"persona": p["id"], "nombre": p["nombre"], "puesto": p["puesto"], "nivel": p["nivel"], "division": p["division"],
                         "departamento": p["departamento"], "paquete": k, "paquete_nombre": K.PAQUETES[k]["nombre"], "semana": K.PAQUETES[k]["semana"],
                         "aprueba": jefe["nombre"] if jefe else "Directorio", "aprueba_id": jefe["id"] if jefe else None, "entidades": ents,
                         "puede_cargar": yo["direccion"] or (yo["persona"] and yo["persona"]["id"] == p["id"]),
                         "puede_aprobar": yo["direccion"] or bool(yo["persona"] and p["id"] in sub.get(yo["persona"]["id"], set())),
                         "es_mio": bool(yo["persona"] and yo["persona"]["id"] == p["id"]), **r})
    v = _version_ppto()
    costo = {}
    if yo["rem_total"]:
        try:
            inf = informe(request, None)
            for x in inf["personas"]:
                e = x.get("entidad") or "Dirección y administración"
                costo[e] = costo.get(e, 0) + x["costo_total"] / (inf["tc"] or 1)
            for c in inf["conciliacion"]:                 # el costo del centro sin persona también es de la entidad
                costo[c["entidad"] or "Dirección y administración"] = costo.get(c["entidad"] or "Dirección y administración", 0) + c["sin_persona_costo"] / (inf["tc"] or 1)
        except Exception:
            costo = {}
    return {"ciclo": ciclo, "paquetes": inst, "definiciones": {k: {**v_, "datos": [{"dato": a, "unidad": b, "fuente": c} for a, b, c in v_["datos"]]} for k, v_ in K.PAQUETES.items()},
            "calendario": [{"semana": a, "que": b, "quien": c} for a, b, c in K.CALENDARIO_PPTO], "estados": ESTADOS, "version": v,
            "costo_laboral_usd_mes": costo, "yo": {"direccion": yo["direccion"], "persona": yo["persona"]["id"] if yo["persona"] else None}}


def guardar_paquete(request, b: dict) -> dict:
    ps = personas()
    yo = _yo(request, ps)
    pid, k = b.get("persona"), b.get("paquete")
    if k not in K.PAQUETES or pid not in {p["id"] for p in ps}:
        raise ValueError("Paquete inexistente.")
    mio = bool(yo["persona"] and yo["persona"]["id"] == pid)
    jefe = bool(yo["persona"] and pid in _subarbol(ps, yo["persona"]["id"]))
    est = b.get("estado")
    if est not in ESTADOS:
        raise ValueError("Estado inválido.")
    if not (yo["direccion"] or (mio and est in ("en_carga", "enviado")) or (jefe and est in ("aprobado", "observado", "en_carga", "enviado"))):
        raise PermissionError("Sólo el responsable carga su paquete y sólo su cadena de mando lo aprueba.")
    ciclo = _ciclo()
    with _con() as c:
        c.execute("INSERT OR REPLACE INTO paquetes VALUES(?,?,?,?,?,?,?,?)", (pid, k, est, (b.get("nota") or "")[:4000], json.dumps(b.get("datos") or {}, ensure_ascii=False),
                                                                          yo["usuario"], _ahora(), ciclo))
    N.historial(yo["usuario"], "organizacion", f"paquete {k} → {est}", (b.get("nota") or "")[:500], pid)
    return {"ok": True}


# ===================================================================================== rutas
# ===================================================================================== FAL y readecuación de la estructura
def _fal_con():
    c = _con()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS fal_params(clave TEXT PRIMARY KEY, valor TEXT, usuario TEXT, fecha TEXT);
    CREATE TABLE IF NOT EXISTS fal_decision(id TEXT PRIMARY KEY, accion TEXT, etapa INTEGER, fecha_egreso TEXT, mejor_rem REAL, nota TEXT,
        usuario TEXT, fecha TEXT);
    """)
    return c


def fal_params() -> dict:
    from . import fal as F  # noqa
    with _fal_con() as c:
        ov = {k: json.loads(v) for k, v, *_ in c.execute("SELECT * FROM fal_params")}
    return {k: {"v": ov.get(k, v[0]), "txt": v[1], "u": v[2], "editado": k in ov} for k, v in F.PARAMS.items()}


def _fal_datos(request):
    from . import fal as F  # noqa
    R = informe(request, None)
    if R.get("alcance") != "total":
        raise PermissionError("El FAL y la readecuación de la estructura los ven Dirección y RRHH (hace falta ver todas las remuneraciones).")
    P = {k: v["v"] for k, v in fal_params().items()}
    with _fal_con() as c:
        dec = {r[0]: {"accion": r[1], "etapa": r[2], "fecha_egreso": r[3], "mejor_rem": r[4], "nota": r[5]} for r in c.execute("SELECT * FROM fal_decision")}
    altas = {p["id"]: p.get("alta") for p in personas()}
    try:
        from causas import arbol, BI
        A = arbol()
        cifras, ventas = A["causas"][0]["cifras"], A["problema"]["ventas"] * 1e6
        mix = (json.loads((BI / "costo" / "motor_mix.json").read_text(encoding="utf-8")) or {}).get("plazas") or {}
    except Exception as e:  # sin las bases de BI no hay margen por plaza: se informa y se calcula lo que se puede
        cifras, ventas, mix = {}, None, {}
        R["aviso_margen"] = f"No se pudo leer el margen por plaza ({e})."
    return F, R, P, dec, altas, cifras, ventas, mix


def fal_informe(request) -> dict:
    F, R, P, dec, altas, cifras, ventas, mix = _fal_datos(request)
    out = F.calcular(R["personas"], R["conciliacion"], R["tc"], mix, cifras, P, dec, altas, ventas_cia=ventas)
    out.update({"params": fal_params(), "mes": R["mes"], "fuente_rem": R["fuente"], "reales": R["reales"], "edita": R["edita"],
                "aviso_margen": R.get("aviso_margen"), "ejercicio_margen": mix.get("ejercicio")})
    return out


def fal_simular(request, pid: str, egreso: str) -> dict:
    F, R, P, dec, altas, *_ = _fal_datos(request)
    p = next((x for x in R["personas"] if x["id"] == pid), None)
    if not p:
        raise ValueError("Persona no encontrada.")
    d = dec.get(pid, {})
    alta = F._d(altas.get(pid))
    supuesto = alta is None
    if supuesto:
        alta = F._sumar_meses(dt.date.today(), -int(round(float(P["antig_supuesta"]) * 12)))
    eg = F._d(egreso) or F.fin_de_mes(dt.date.today())
    rem = float(d.get("mejor_rem") or 0) or float(p.get("bruto") or 0)
    i = F.indemnizacion(rem, alta, eg, P, p.get("convenio", ""))
    e = F.elegible(alta, eg, P)
    proy = F.proyeccion(sum(c.get("sueldos", 0) for c in R["conciliacion"]), P, [])
    return {"indem": i, "fal": e, "saldo_fal": F.saldo_a(proy, eg) if eg >= F.disponible_desde(P) else 0.0, "alta": alta.isoformat(), "alta_supuesta": supuesto}


def fal_guardar_params(b: dict, quien: str):
    from . import fal as F  # noqa
    with _fal_con() as c:
        for k, v in (b.get("params") or {}).items():
            if k not in F.PARAMS:
                continue
            if v in (None, ""):
                c.execute("DELETE FROM fal_params WHERE clave=?", (k,))
            else:
                c.execute("INSERT OR REPLACE INTO fal_params VALUES(?,?,?,?)", (k, json.dumps(v), quien, _ahora()))
    N.historial(quien, "remuneraciones", "parámetros del FAL", json.dumps(b.get("params"), ensure_ascii=False)[:1500], None)


def fal_guardar_persona(b: dict, quien: str) -> dict:
    from . import fal as F  # noqa
    pid = b.get("id")
    if not pid:
        raise ValueError("Falta la persona.")
    if b.get("accion") and b["accion"] not in F.ACCIONES:
        raise ValueError("Acción desconocida.")
    if "alta" in b:
        a = F._d(b["alta"]) if b["alta"] else None
        if b["alta"] and not a:
            raise ValueError("Fecha de ingreso inválida (usá AAAA-MM-DD o DD/MM/AAAA).")
        with _con() as c:
            c.execute("UPDATE personas SET alta=?, modificado=?, modificado_por=? WHERE id=?", (a.isoformat() if a else "", _ahora(), quien, pid))
    campos = {k: b[k] for k in ("accion", "etapa", "fecha_egreso", "mejor_rem", "nota") if k in b}
    if campos:
        if campos.get("accion") == "retiro_fal" and not (b.get("nota") or "").strip():
            raise ValueError("Un retiro pagado con el FAL necesita el fundamento (nota) y lo decide la Dirección.")
        with _fal_con() as c:
            r = c.execute("SELECT accion, etapa, fecha_egreso, mejor_rem, nota FROM fal_decision WHERE id=?", (pid,)).fetchone()
            cur = dict(zip(("accion", "etapa", "fecha_egreso", "mejor_rem", "nota"), r)) if r else {}
            cur.update({k: (None if v in ("", None) else v) for k, v in campos.items()})
            c.execute("INSERT OR REPLACE INTO fal_decision VALUES(?,?,?,?,?,?,?,?)",
                      (pid, cur.get("accion"), cur.get("etapa"), cur.get("fecha_egreso"), cur.get("mejor_rem"), cur.get("nota"), quien, _ahora()))
    N.historial(quien, "remuneraciones", "FAL y readecuación · persona", json.dumps(b, ensure_ascii=False)[:1500], pid)
    return {"id": pid}


def fal_importar(b: dict, quien: str) -> dict:
    """Pega o sube «nombre o legajo; fecha de ingreso; mejor remuneración (opcional)» separado por ; o tabulación."""
    from . import fal as F  # noqa
    ps = personas()
    por = {}
    for p in ps:
        por[K.norm(p["nombre"]).lower()] = p["id"]
        if p.get("legajo"):
            por[str(p["legajo"]).strip()] = p["id"]
    ok, mal = 0, []
    for ln in (b.get("texto") or "").splitlines():
        cs = [x.strip() for x in (ln.split("\t") if "\t" in ln else ln.split(";"))]
        if len(cs) < 2 or not cs[0] or cs[0].lower() in ("nombre", "legajo"):
            continue
        pid = por.get(cs[0]) or por.get(K.norm(cs[0]).lower())
        a = F._d(cs[1])
        if not pid or not a:
            mal.append(cs[0]); continue
        d = {"id": pid, "alta": a.isoformat()}
        if len(cs) > 2 and cs[2]:
            try:
                d["mejor_rem"] = float(cs[2].replace(".", "").replace(",", ".")) if "," in cs[2] else float(cs[2])
            except ValueError:
                pass
        fal_guardar_persona(d, quien); ok += 1
    return {"cargadas": ok, "sin_identificar": mal}


def control_tope(request, entidad: str) -> dict | None:
    """Situación del sector frente a su límite de costo laboral (para frenar altas que lo pasan)."""
    try:
        out = fal_informe(request)
    except Exception:
        return None
    s = next((x for x in out["sectores"] if x["entidad"] == entidad), None)
    if s and s.get("madre"):
        s = next((x for x in out["sectores"] if x["entidad"] == s["madre"]), s)
    return s


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    _con().close()

    def envolver(fn, escribe=False, permiso_extra=None):
        async def h(request):
            try:
                if escribe and request.method == "POST":
                    if permiso_extra == "usuarios":
                        if not _yo(request, personas())["admin_usuarios"]:
                            return JSONResponse({"error": "Hace falta el permiso de administrar usuarios."}, status_code=403)
                    elif not N.edita(request):
                        return N.solo_lectura()
                b = await request.json() if request.method == "POST" else {}
                return N.ok(await run_in_threadpool(fn, request, b))
            except PermissionError as e:
                return JSONResponse({"error": str(e)}, status_code=403)
            except ValueError as e:
                return JSONResponse({"error": str(e)}, status_code=400)
            except Exception as e:
                return N.err(e)
        return h

    def r_aut(request, b):
        if request.method == "POST":
            with _con() as c:
                for campo, valor in (b.get("cambios") or {}).items():
                    c.execute("INSERT OR REPLACE INTO doa VALUES(?,?,?,?,?)", (b["id"], campo, None if valor in (None, "") else str(valor), N.usuario(request), _ahora()))
            N.historial(N.usuario(request), "organizacion", "matriz de autorizaciones", json.dumps(b, ensure_ascii=False)[:1500], b.get("id"))
        return autorizaciones(request)

    from . import esquema
    return esquema.rutas(envolver) + [
        Route("/api/organizacion/estructura", envolver(lambda r, b: estructura(r))),
        Route("/api/organizacion/manual", envolver(lambda r, b: manual())),
        Route("/api/organizacion/autorizaciones", envolver(r_aut, escribe=True), methods=["GET", "POST"]),
        Route("/api/organizacion/persona", envolver(lambda r, b: guardar_persona_control(r, b, N.usuario(r)), escribe=True), methods=["POST"]),
        Route("/api/organizacion/usuarios", envolver(lambda r, b: {"resultado": crear_usuarios(b.get("ids") or [], b.get("vendedores") or {}, N.usuario(r))},
                                                     escribe=True, permiso_extra="usuarios"), methods=["POST"]),
        Route("/api/organizacion/dotacion-presupuesto", envolver(lambda r, b: dotacion_a_presupuesto(N.usuario(r)), escribe=True), methods=["POST"]),
        Route("/api/organizacion/presupuesto", envolver(lambda r, b: presupuesto(r))),
        Route("/api/organizacion/paquete", envolver(lambda r, b: guardar_paquete(r, b)), methods=["POST"]),
        Route("/api/remuneraciones/fal", envolver(lambda r, b: fal_informe(r))),
        Route("/api/remuneraciones/fal/simular", envolver(lambda r, b: fal_simular(r, r.query_params.get("id"), r.query_params.get("egreso")))),
        Route("/api/remuneraciones/fal/parametros", envolver(lambda r, b: (fal_guardar_params(b, N.usuario(r)), {"params": fal_params()})[1], escribe=True), methods=["POST"]),
        Route("/api/remuneraciones/fal/persona", envolver(lambda r, b: fal_guardar_persona(b, N.usuario(r)), escribe=True), methods=["POST"]),
        Route("/api/remuneraciones/fal/importar", envolver(lambda r, b: fal_importar(b, N.usuario(r)), escribe=True), methods=["POST"]),
        Route("/api/remuneraciones/informe", envolver(lambda r, b: informe(r, r.query_params.get("mes")))),
        Route("/api/remuneraciones/parametros", envolver(lambda r, b: (guardar_params(b, N.usuario(r)), {"params": params()})[1], escribe=True), methods=["POST"]),
        Route("/api/remuneraciones/importar", envolver(lambda r, b: importar(b, N.usuario(r)), escribe=True), methods=["POST"]),
        Route("/api/remuneraciones/actualizar", envolver(lambda r, b: actualizar_contable(b.get("mes") or MES_BASE, N.usuario(r)), escribe=True), methods=["POST"]),
    ]
