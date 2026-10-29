"""Presupuesto por organigrama: la reformulación del ejercicio 2026/27 construida desde la unidad mínima (cliente × rubro × mes
y cuenta × mes) hasta el estado de resultados contable de la empresa, persona por persona del organigrama, con los hallazgos
de la consultoría aplicados y el control contra lo real con «Actualizar».

Permisos: lo ve todo el que ve Organización. Cada responsable ajusta SUS partidas (control por fila, como los paquetes);
su cadena de mando aprueba u observa; la Dirección genera la propuesta, cambia hallazgos y responsables.

GET  /api/organizacion/ppto/arbol                 árbol con totales por nodo, estado, tareas y el estado de resultados consolidado
GET  /api/organizacion/ppto/nodo?id=...           ficha de un nodo: tareas, metas, partidas, hijos, resultados mensuales y control
POST /api/organizacion/ppto/generar               arma la propuesta desde lo real (Dirección)
POST /api/organizacion/ppto/ajuste                {pid, datos:{vol, mb, plazo, baja, anual, meses}} sobre una partida
POST /api/organizacion/ppto/estado                {nodo, estado, nota}
POST /api/organizacion/ppto/hallazgo              {id, intensidad, desde} (Dirección)
POST /api/organizacion/ppto/asignar               {vendedor, persona} o {entidad, persona} (Dirección)
GET  /api/organizacion/ppto/control               lo real de cada partida en los meses cerrados presupuestados, por nodo
GET  /api/organizacion/ppto/supuestos             supuestos base estimados (historia, estacionalidad, ruido y macro) y el escenario macro
POST /api/organizacion/ppto/macro                 {macro: {...}} cambia el escenario macro y re-estima (Dirección)
POST /api/organizacion/ppto/reestimar             vuelve a estimar los supuestos base sobre la propuesta (Dirección)
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import threading
import zlib

import numpy as np
import pandas as pd

import nucleo as N

from . import calculo as K
from . import estimacion as ES
from . import reglas as RG

TITULO = "Presupuesto por organigrama"
AQUI = pathlib.Path(__file__).resolve().parent
_lock = threading.Lock()
_cache: dict = {}


# ===================================================================================== almacén
def _con():
    c = N.sqlite("presupuesto_org")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS propuesta(ciclo TEXT PRIMARY KEY, datos BLOB, generado TEXT, usuario TEXT);
    CREATE TABLE IF NOT EXISTS ajustes(ciclo TEXT, pid TEXT, datos TEXT, usuario TEXT, fecha TEXT, PRIMARY KEY(ciclo, pid));
    CREATE TABLE IF NOT EXISTS hallazgos(ciclo TEXT, hid TEXT, intensidad REAL, desde TEXT, usuario TEXT, fecha TEXT, PRIMARY KEY(ciclo, hid));
    CREATE TABLE IF NOT EXISTS estados(ciclo TEXT, nodo TEXT, estado TEXT, nota TEXT, usuario TEXT, fecha TEXT, PRIMARY KEY(ciclo, nodo));
    CREATE TABLE IF NOT EXISTS asignaciones(tipo TEXT, clave TEXT, persona TEXT, usuario TEXT, fecha TEXT, PRIMARY KEY(tipo, clave));
    CREATE TABLE IF NOT EXISTS historial(fecha TEXT, usuario TEXT, accion TEXT, detalle TEXT);
    CREATE TABLE IF NOT EXISTS macro(ciclo TEXT PRIMARY KEY, datos TEXT, usuario TEXT, fecha TEXT);
    """)
    return c


def _ahora():
    return dt.datetime.now().isoformat(timespec="seconds")


def _hist(u, a, d=""):
    with _con() as c:
        c.execute("INSERT INTO historial VALUES(?,?,?,?)", (_ahora(), u, a, str(d)[:2000]))


def _propuesta() -> dict | None:
    k = "prop"
    with _con() as c:
        r = c.execute("SELECT datos, generado, usuario FROM propuesta WHERE ciclo=?", (RG.CICLO,)).fetchone()
    if not r:
        return None
    if _cache.get(k, (None,))[0] != r[1]:
        P = json.loads(zlib.decompress(r[0]).decode("utf-8"))
        P["meta"]["generado"] = r[1]; P["meta"]["generado_por"] = r[2]
        _cache[k] = (r[1], P)
    return _cache[k][1]


def _ajustes() -> dict:
    with _con() as c:
        return {pid: json.loads(d) for pid, d in c.execute("SELECT pid, datos FROM ajustes WHERE ciclo=?", (RG.CICLO,))}


def _hcfg() -> dict:
    out = {h["id"]: {"intensidad": h.get("intensidad", 1.0), "desde": h.get("mes") or RG.INICIO_PALANCAS} for h in RG.HALLAZGOS}
    with _con() as c:
        for hid, k, d, *_ in c.execute("SELECT hid, intensidad, desde, usuario, fecha FROM hallazgos WHERE ciclo=?", (RG.CICLO,)):
            out.setdefault(hid, {}).update({"intensidad": k, "desde": d or out.get(hid, {}).get("desde")})
    return out


def _asig(tipo) -> dict:
    with _con() as c:
        return {k: p for k, p in c.execute("SELECT clave, persona FROM asignaciones WHERE tipo=?", (tipo,))}


def _estados() -> dict:
    with _con() as c:
        return {n: {"estado": e, "nota": t, "usuario": u, "fecha": f} for n, e, t, u, f in
                c.execute("SELECT nodo, estado, nota, usuario, fecha FROM estados WHERE ciclo=?", (RG.CICLO,))}


# ===================================================================================== real
def _real():
    import base
    import extraer
    import ppto_servicio
    R = extraer.leer()
    if R is None:
        raise RuntimeError("Todavía no hay foto de lo real: tocá «Actualizar» en Presupuesto.")
    X = ppto_servicio.real()
    if X.get("generado") != R.get("generado"):       # la foto cambió desde que se cargó el servicio
        X = base.cargar(R)
    return X, R


def _grados() -> dict:
    return json.loads((AQUI / "datos" / "grados_clientes.json").read_text(encoding="utf-8"))


def generar(usuario: str) -> dict:
    from organizacion import personas
    with _lock:
        X, R = _real()
        P = K.generar(X, R, personas(), _grados(), _asig("entidad"), {int(k): v for k, v in _asig("vendedor").items()})
        P = ES.reestimar(P, X, R, _macro())
        blob = zlib.compress(json.dumps(P, ensure_ascii=False).encode("utf-8"), 6)
        with _con() as c:
            c.execute("INSERT OR REPLACE INTO propuesta VALUES(?,?,?,?)", (RG.CICLO, blob, _ahora(), usuario))
        _cache.clear()
    _hist(usuario, "generar", f"{len(P['partidas'])} partidas; real hasta {P['meta']['cerrado']}")
    return {"partidas": len(P["partidas"]), "cerrado": P["meta"]["cerrado"]}


def _macro() -> dict:
    with _con() as c:
        r = c.execute("SELECT datos FROM macro WHERE ciclo=?", (RG.CICLO,)).fetchone()
    return ES.macro_vigente(json.loads(r[0]) if r else None)


def reestimar(usuario: str) -> dict:
    """Re-estima los supuestos base sobre la propuesta guardada (sin regenerarla: no hace falta la foto por cliente)."""
    with _lock:
        X, R = _real()
        P = _propuesta()
        if P is None:
            raise RuntimeError("Todavía no hay propuesta: generala primero.")
        P = json.loads(json.dumps(P))
        P["meta"].pop("generado", None); P["meta"].pop("generado_por", None)
        P = ES.reestimar(P, X, R, _macro())
        blob = zlib.compress(json.dumps(P, ensure_ascii=False).encode("utf-8"), 6)
        with _con() as c:
            c.execute("INSERT OR REPLACE INTO propuesta VALUES(?,?,?,?)", (RG.CICLO, blob, _ahora(), usuario))
        _cache.clear()
    _hist(usuario, "reestimar", "supuestos base con historia y macro")
    return {"ok": True, "fecha": P["meta"]["estimacion"]["fecha"]}


def supuestos(request) -> dict:
    P = _propuesta()
    if P is None:
        return {"vacio": True}
    with _con() as c:
        r = c.execute("SELECT usuario, fecha FROM macro WHERE ciclo=?", (RG.CICLO,)).fetchone()
    return N.limpio({"estimacion": P["meta"].get("estimacion"), "macro": _macro(), "macro_editado": {"usuario": r[0], "fecha": r[1]} if r else None,
                     "cerrado": P["meta"]["cerrado"], "meses": P["meta"]["meses"]})


def guardar_macro(request, b: dict) -> dict:
    from organizacion import personas
    y = _yo_min(request, personas())
    if not y["direccion"]:
        raise PermissionError("El escenario macro lo define la Dirección.")
    m = b.get("macro") or {}
    for mm, v in (m.get("meses") or {}).items():
        for k_ in ("inflacion", "tc", "tamar"):
            if k_ in v and v[k_] is not None and not (float(v[k_]) >= 0):
                raise ValueError(f"Valor inválido en {mm}: {k_}")
    with _con() as c:
        c.execute("INSERT OR REPLACE INTO macro VALUES(?,?,?,?)", (RG.CICLO, json.dumps(m, ensure_ascii=False), y["usuario"], _ahora()))
    _hist(y["usuario"], "macro", json.dumps(m, ensure_ascii=False))
    return reestimar(y["usuario"])


# ===================================================================================== árbol
def _calc():
    P = _propuesta()
    if P is None:
        return None
    aj, hc = _ajustes(), _hcfg()
    key = ("calc", P["meta"]["generado"], json.dumps(aj, sort_keys=True), json.dumps(hc, sort_keys=True))
    if _cache.get("calc", (None,))[0] == key:
        return _cache["calc"][1]
    V = K.calcular(P, aj, hc)
    out = (P, V, aj, hc)
    _cache["calc"] = (key, out)
    return out


def _nodos(P: dict, ps: list[dict]):
    """Personas del organigrama + carteras de vendedores del ERP sin persona asignada. Devuelve (nodos, dueño de cada partida)."""
    por = {p["id"]: p for p in ps}
    asig = {int(k): v for k, v in _asig("vendedor").items()}
    vmap = {**{int(k): v for k, v in P["meta"].get("vend_persona", {}).items()}, **asig}
    dueño = {}
    vend_ent = {}
    for p in P["partidas"]:
        n = p["nodo"]
        if n and n.startswith("v:"):
            v = int(n[2:])
            n = vmap.get(v) if vmap.get(v) in por else n
            if n.startswith("v:"):
                vend_ent.setdefault(v, {}).setdefault(p["entidad"], 0.0)
                vend_ent[v][p["entidad"]] += sum(p["base"].get("v26", [])) + sum(p["base"].get("v27", []))
        dueño[p["id"]] = n
    resp = P["meta"]["responsables"]
    nodos = {"_raiz": {"id": "_raiz", "nombre": "DESAB", "puesto": "Directorio · empresa", "nivel": 1, "padre": None, "tipo": "raiz"}}
    for p in ps:
        if p.get("vacante"):
            continue
        nodos[p["id"]] = {"id": p["id"], "nombre": p["nombre"], "puesto": p["puesto"], "nivel": p["nivel"], "padre": p.get("reporta_a") or "_raiz",
                          "tipo": "persona", "division": p.get("division"), "departamento": p.get("departamento"), "entidad": p.get("entidad")}
    for v, ents in vend_ent.items():
        e = max(ents, key=ents.get)
        padre = resp.get(e) if resp.get(e) in nodos else "_raiz"
        nodos[f"v:{v}"] = {"id": f"v:{v}", "nombre": f"Cartera del vendedor ERP {v}", "puesto": f"Sin RTAC asignado · {e}", "nivel": 5,
                           "padre": padre, "tipo": "vendedor", "vendedor": v, "entidad": e}
    for n in nodos.values():
        if n["padre"] not in nodos and n["id"] != "_raiz":
            n["padre"] = "_raiz"
    return nodos, dueño


def _anual(V: dict, nr: int) -> dict:
    """Por partida: total del ejercicio, real y presupuesto de cada línea."""
    out = {}
    for pid, L in V.items():
        out[pid] = {k: (float(a.sum()), float(a[:nr].sum()), float(a[nr:].sum())) for k, a in L.items()}
    return out


RESUMEN = ["Ventas", "Margen bruto", "Estructura", "Resultado neto"]


def _resumen_lineas(acc: dict) -> dict:
    z = lambda k: acc.get(k, 0.0)
    mb = z("Ventas") + z("Costo de ventas")
    estr = z("Gastos: fijo") + z("Gastos: semifijo y no recurrente") + z("Gastos: variable")
    tot = sum(v for k, v in acc.items() if not k.startswith("_"))
    return {"ventas": z("Ventas"), "margen": mb, "estructura": estr, "otros": tot - mb - estr, "resultado": tot,
            "recargo": z("_recargo"), "sueldos": z("_sueldos")}


def arbol(request) -> dict:
    from organizacion import personas, _yo
    ps = personas()
    r = _calc()
    if r is None:
        return {"vacio": True, "metodo": RG.METODO, "hallazgos": RG.HALLAZGOS, "yo": _yo_min(request, ps)}
    P, V, aj, hc = r
    meta = P["meta"]; nr = len(meta["real"])
    nodos, dueño = _nodos(P, ps)
    A = _anual(V, nr)
    hijos = {}
    for n in nodos.values():
        if n["padre"]:
            hijos.setdefault(n["padre"], []).append(n["id"])
    propio = {nid: {} for nid in nodos}
    cuenta = {nid: {"clientes": 0, "nuevos": 0, "cuentas": 0, "sueldos": False, "hallazgos": set(), "entidades": set()} for nid in nodos}
    for p in P["partidas"]:
        n = dueño.get(p["id"]) if dueño.get(p["id"]) in nodos else "_raiz"
        for k, (t, _, _) in A.get(p["id"], {}).items():
            propio[n][k] = propio[n].get(k, 0.0) + t
        c = cuenta[n]
        if p["tipo"] == "cliente":
            c["clientes"] += 1
        elif p["tipo"] == "nuevos":
            c["nuevos"] += 1
        elif p["tipo"] == "cuenta":
            c["cuentas"] += 1; c["entidades"].add(p["entidad"]); c["sueldos"] = c["sueldos"] or p.get("sueldo")
        elif p["tipo"] == "hallazgo":
            c["hallazgos"].add(p["hallazgo"])
    for h in RG.HALLAZGOS:
        if h["responsable"] in cuenta:
            cuenta[h["responsable"]]["hallazgos"].add(h["id"])
    tot = {}

    def subir(nid):
        acc = dict(propio[nid])
        for h in hijos.get(nid, []):
            for k, v in subir(h).items():
                acc[k] = acc.get(k, 0.0) + v
        tot[nid] = acc
        return acc
    subir("_raiz")
    est = _estados()
    con_algo = {nid for nid in nodos if any(abs(v) > 0.5 for v in tot[nid].values()) or cuenta[nid]["hallazgos"]}
    yo = _yo_min(request, ps)
    salida = []
    for nid, n in nodos.items():
        if nid not in con_algo and nid != "_raiz":
            continue
        c = cuenta[nid]
        eq = [h for h in hijos.get(nid, []) if h in con_algo]
        tareas = RG.tareas_rol({**c, "hallazgos": [h for h in RG.HALLAZGOS if h["id"] in c["hallazgos"]], "equipo": len(eq),
                                "entidades": sorted(c["entidades"])})
        e = est.get(nid, {"estado": "pendiente"})
        salida.append({**n, "hijos": eq, "estado": e.get("estado", "pendiente"), "nota": e.get("nota"), "fecha_estado": e.get("fecha"),
                       "propio": _resumen_lineas(propio[nid]), "total": _resumen_lineas(tot[nid]),
                       "n": {"clientes": c["clientes"], "nuevos": c["nuevos"], "cuentas": c["cuentas"], "hallazgos": len(c["hallazgos"])},
                       "tareas": len(tareas), "puede_cargar": yo["direccion"] or yo["persona"] == nid,
                       "puede_aprobar": yo["direccion"] or (yo["persona"] and yo["persona"] in _cadena(nodos, nid))})
    # estado de resultados consolidado, mensual
    L = {}
    for pid, l in V.items():
        for k, a in l.items():
            L[k] = L.get(k, 0) + a
    D = K.derivadas(L)
    hal = _efectos_hallazgos(P, V, hc, nr)
    return {"meta": {k: meta[k] for k in ("ej", "ciclo", "meses", "cerrado", "real", "ppto", "foto", "generado", "generado_por")},
            "nodos": salida, "er": {k: [float(x) for x in D[k]] for k in K.ORDEN},
            "recargo": float(L.get("_recargo", np.zeros(12)).sum()), "grado5": float(L.get("_grado5", np.zeros(12)).sum()),
            "hallazgos": hal, "metodo": RG.METODO, "estados": RG.ESTADOS, "yo": yo, "comparacion": _comparacion(P)}


def _cadena(nodos, nid):
    out, x, vistos = [], nodos.get(nid), set()
    while x and x.get("padre") and x["id"] not in vistos:
        vistos.add(x["id"]); out.append(x["padre"]); x = nodos.get(x["padre"])
    return out


def _yo_min(request, ps):
    from organizacion import _yo
    y = _yo(request, ps)
    return {"direccion": bool(y["direccion"]), "persona": y["persona"]["id"] if y["persona"] else None, "usuario": y["usuario"],
            "edita": N.edita(request)}


def _efectos_hallazgos(P, V, hc, nr) -> list[dict]:
    out = []
    rec = sum(V[p["id"]]["_recargo"].sum() for p in P["partidas"] if p["tipo"] == "cliente")
    g5 = -sum(V[p["id"]]["_grado5"].sum() for p in P["partidas"] if p["tipo"] == "cliente")
    fx_base = sum(np.array(p["base"]["v26"])[nr:].sum() for p in P["partidas"] if p["tipo"] == "cuenta" and p["drv"].get("fx"))
    fis = sum(V[p["id"]].get("_fiscal", np.zeros(12)).sum() for p in P["partidas"] if p["tipo"] == "impuesto")
    for h in RG.HALLAZGOS:
        c = hc.get(h["id"], {})
        if h["id"] == "precio_plazo":
            ef = rec
        elif h["id"] == "grado5":
            ef = g5
        elif h["id"] == "fx":
            ef = -fx_base * (1 - c.get("intensidad", 0.5))
        elif h["id"] == "fiscal":
            ef = fis
        elif h["como"] == "linea":
            ef = sum(sum(a.sum() for a in V.get(p["id"], {}).values()) for p in P["partidas"] if p.get("hallazgo") == h["id"])
        else:
            ef = None
        out.append({**{k: h.get(k) for k in ("id", "titulo", "fuente", "como", "responsable", "ejecutan", "que", "mide", "meta", "efecto", "plazo")},
                    "intensidad": c.get("intensidad"), "desde": c.get("desde"), "efecto_ej27": ef})
    return out


def _comparacion(P) -> dict:
    """EJ26 real y presupuesto EJ27 original (la versión de la plataforma) por línea, para comparar."""
    import config as C
    out = {}
    try:
        import ppto_servicio
        X = ppto_servicio.real()
        E = X["er"].reindex(C.meses_ej(2026)).fillna(0.0)
        out["EJ26"] = {k: float(E[k].sum()) for k in K.ORDEN if k in E}
        out["EJ26_mes"] = {k: [float(x) for x in E[k].values] for k in ("Resultado neto", "Ventas", "Margen bruto", "Estructura") if k in E}
    except Exception:
        pass
    try:
        import ppto_servicio
        with ppto_servicio._con() as c:
            r = c.execute("SELECT id FROM versiones WHERE ej=2027 ORDER BY CASE estado WHEN 'aprobado' THEN 0 ELSE 1 END, id DESC LIMIT 1").fetchone()
        if r:
            v = ppto_servicio._version(r[0])
            o = ppto_servicio.motor.calcular(v["supuestos"])
            out["EJ27 original"] = {k: float(o["er"][k].sum()) for k in K.ORDEN if k in o["er"]}
            out["EJ27 original_nombre"] = v["nombre"]
    except Exception as e:
        out["error_original"] = f"{type(e).__name__}: {e}"
    return out


# ===================================================================================== ficha de un nodo
def nodo(request, nid: str) -> dict:
    from organizacion import personas
    from organizacion import catalogo as KO
    ps = personas()
    r = _calc()
    if r is None:
        raise ValueError("Todavía no se generó la propuesta.")
    P, V, aj, hc = r
    meta = P["meta"]; nr = len(meta["real"])
    nodos, dueño = _nodos(P, ps)
    if nid not in nodos:
        raise ValueError("Nodo inexistente.")
    hijos = {}
    for n in nodos.values():
        if n["padre"]:
            hijos.setdefault(n["padre"], []).append(n["id"])
    sub, pila = set(), [nid]
    while pila:
        x = pila.pop(); sub.add(x); pila += hijos.get(x, [])
    L, Lp = {}, {}
    filas = []
    for p in P["partidas"]:
        d = dueño.get(p["id"]) if dueño.get(p["id"]) in nodos else "_raiz"
        if d not in sub:
            continue
        v = V.get(p["id"], {})
        for k, a in v.items():
            L[k] = L.get(k, 0) + a
            if d == nid:
                Lp[k] = Lp.get(k, 0) + a
        if d != nid:
            continue
        res = sum(a for k, a in v.items() if not k.startswith("_"))
        f = {"id": p["id"], "tipo": p["tipo"], "entidad": p["entidad"], "detalle": p["detalle"], "rubro": p.get("rubro"), "cuenta": p.get("cuenta"),
             "linea": p.get("linea") or ("Ventas y costo" if p["tipo"] in ("cliente", "nuevos") else ""), "drv": p["drv"], "aj": aj.get(p["id"], {}),
             "resultado": float(res.sum()) if hasattr(res, "sum") else 0.0, "meses": [float(x) for x in res] if hasattr(res, "sum") else [0.0] * 12}
        if p["tipo"] in ("cliente", "nuevos"):
            f["venta"] = [float(x) for x in v["Ventas"]]; f["costo"] = [float(x) for x in v["Costo de ventas"]]
            f["venta_total"] = float(v["Ventas"].sum()); f["venta_ppto"] = float(v["Ventas"][nr:].sum())
            f["venta26"] = float(sum(p["base"]["v26"])); f["recargo"] = float(v["_recargo"].sum())
            f["cliente"] = p.get("cliente")
        filas.append(f)
    D = K.derivadas(L); Dp = K.derivadas(Lp)
    n = nodos[nid]
    pe = next((p for p in ps if p["id"] == nid), None)
    metas = []
    if pe:
        metas += [{"kpi": o["kpi"], "meta": o["meta"], "frec": o["frec"], "fuente": "Manual de puestos"} for o in KO.definicion(pe["puesto"])["objetivos"]]
    metas += [{"kpi": h["titulo"], "meta": h.get("meta") or "Efecto presupuestado en su partida", "frec": "mensual", "fuente": h["fuente"]}
              for h in RG.HALLAZGOS if h["responsable"] == nid]
    hal = [h for h in RG.HALLAZGOS if h["responsable"] == nid or any(f.get("tipo") == "hallazgo" and h["titulo"] in f["detalle"] for f in filas)]
    tiene = {"clientes": sum(1 for f in filas if f["tipo"] == "cliente"), "nuevos": sum(1 for f in filas if f["tipo"] == "nuevos"),
             "cuentas": sum(1 for f in filas if f["tipo"] == "cuenta"), "sueldos": any(f["tipo"] == "cuenta" and "_sueldos" in V.get(f["id"], {}) for f in filas),
             "entidades": sorted({f["entidad"] for f in filas if f["tipo"] == "cuenta"}), "hallazgos": hal,
             "equipo": sum(1 for h in hijos.get(nid, []) if h in nodos)}
    est = _estados().get(nid, {"estado": "pendiente"})
    ctrl = _control_partidas(P, V, [f["id"] for f in filas])
    hijos_res = []
    for h in hijos.get(nid, []):
        acc = {}
        pila = [h]; s2 = set()
        while pila:
            x = pila.pop(); s2.add(x); pila += hijos.get(x, [])
        for p in P["partidas"]:
            if (dueño.get(p["id"]) if dueño.get(p["id"]) in nodos else "_raiz") in s2:
                for k, a in V.get(p["id"], {}).items():
                    acc[k] = acc.get(k, 0.0) + float(a.sum())
        if any(abs(v) > 0.5 for v in acc.values()):
            hijos_res.append({"id": h, "nombre": nodos[h]["nombre"], "puesto": nodos[h]["puesto"], **_resumen_lineas(acc),
                              "estado": _estados().get(h, {}).get("estado", "pendiente")})
    return {"nodo": n, "cadena": [{"id": x, "nombre": nodos[x]["nombre"]} for x in reversed(_cadena(nodos, nid)) if x in nodos],
            "estado": est, "tareas": RG.tareas_rol(tiene), "metas": metas, "partidas": filas, "hijos": hijos_res,
            "er": {k: [float(x) for x in D[k]] for k in K.ORDEN}, "er_propio": {k: [float(x) for x in Dp[k]] for k in K.ORDEN},
            "meta": {k: meta[k] for k in ("meses", "cerrado", "real", "ppto")}, "control": ctrl, "estados": RG.ESTADOS}


# ===================================================================================== control contra lo real
def _real_partidas(P: dict):
    """Lo real de cada partida en los meses del ejercicio hasta el último cierre de la foto actual (misma clave que la partida)."""
    import config as C
    X, R = _real()
    M = P["meta"]["meses"]
    cerr = X["cerrado"]
    mc = [m for m in M if m <= cerr]
    pos = {m: i for i, m in enumerate(M)}
    out = {}
    ids = {p["id"] for p in P["partidas"]}
    VC = R.get("ventas_cliente")
    if VC is not None and len(VC):
        Vx = VC[VC.ym.isin(mc)].copy()
        Vx["ent"] = Vx.suc.map(C.S2P)
        Vx = Vx[Vx.ent.notna() & Vx.rub.isin([1, 2, 3, 4])]
        Vx["rubro"] = Vx.rub.map(C.RUBROS)
        for (cli, rub, ent, vend, ym), g in Vx.groupby(["cli", "rubro", "ent", "vend", "ym"])[["usd", "costo"]]:
            pid = f"c:{int(cli)}:{rub}:{ent}"
            if pid not in ids:
                pid = f"n:{int(vend)}:{ent}:{rub}"
                if pid not in ids:
                    pid = f"x:{ent}"
            d = out.setdefault(pid, {"Ventas": np.zeros(12), "Costo de ventas": np.zeros(12)})
            d["Ventas"][pos[ym]] += g.usd.sum(); d["Costo de ventas"][pos[ym]] -= g.costo.sum()
    df = X["resultados"]
    df = df[df.ym.isin(mc) & ~(df.entidad.isin(list(C.PLAZAS)) & df.linea.isin(["Ventas", "Costo de ventas"]))].copy()
    for row in df.itertuples(index=False):
        if row.linea == "Impuesto a las ganancias":
            pid, ler = "t:impuesto", "Impuesto a las ganancias"
        else:
            ler = K.CAPA_LINEA.get(row.capa) if row.linea == "Gastos" else row.linea
            if ler is None:
                continue
            pid = f"k:{row.entidad}|{ler}|{row.cuenta or ''}|{row.detalle}|{int(bool(row.sueldo))}"
            if pid not in ids:
                pid = f"y:{row.entidad}"
        d = out.setdefault(pid, {})
        d.setdefault(ler, np.zeros(12))[pos[row.ym]] += row.usd
    return out, mc, X


def _control_partidas(P, V, pids) -> dict:
    try:
        RR, mc, X = _real_partidas(P)
    except Exception as e:
        return {"error": str(e)}
    M = P["meta"]["meses"]
    nr = len(P["meta"]["real"])
    ctl = [i for i, m in enumerate(M) if m in mc and i >= nr]
    if not ctl:
        return {"meses": [], "aviso": f"Todavía no hay meses presupuestados cerrados: el control empieza con el cierre de {M[nr] if nr < 12 else '—'}.",
                "cerrado": X["cerrado"]}
    filas = []
    for pid in pids:
        pp = V.get(pid, {}); rr = RR.get(pid, {})
        res_p = sum(float(a[ctl].sum()) for k, a in pp.items() if not k.startswith("_"))
        res_r = sum(float(a[ctl].sum()) for k, a in rr.items())
        vp = float(pp.get("Ventas", np.zeros(12))[ctl].sum()); vr = float(rr.get("Ventas", np.zeros(12))[ctl].sum())
        filas.append({"id": pid, "ppto": res_p, "real": res_r, "var": res_r - res_p, "venta_ppto": vp, "venta_real": vr})
    return {"meses": [M[i] for i in ctl], "cerrado": X["cerrado"], "filas": filas,
            "ppto": sum(f["ppto"] for f in filas), "real": sum(f["real"] for f in filas)}


def control(request) -> dict:
    from organizacion import personas
    r = _calc()
    if r is None:
        raise ValueError("Todavía no se generó la propuesta.")
    P, V, aj, hc = r
    ps = personas()
    nodos, dueño = _nodos(P, ps)
    RR, mc, X = _real_partidas(P)
    M = P["meta"]["meses"]; nr = len(P["meta"]["real"])
    ctl = [i for i, m in enumerate(M) if m in mc and i >= nr]
    por = {}
    for p in P["partidas"]:
        n = dueño.get(p["id"]) if dueño.get(p["id"]) in nodos else "_raiz"
        pp = V.get(p["id"], {}); rr = RR.get(p["id"], {})
        a = por.setdefault(n, {"ppto": 0.0, "real": 0.0, "venta_ppto": 0.0, "venta_real": 0.0})
        if ctl:
            a["ppto"] += sum(float(x[ctl].sum()) for k, x in pp.items() if not k.startswith("_"))
            a["real"] += sum(float(x[ctl].sum()) for x in rr.values())
            a["venta_ppto"] += float(pp.get("Ventas", np.zeros(12))[ctl].sum()); a["venta_real"] += float(rr.get("Ventas", np.zeros(12))[ctl].sum())
    sin = {k: {l: float(a[ctl].sum()) for l, a in v.items()} for k, v in RR.items() if k[:2] in ("x:", "y:")} if ctl else {}
    # estado de resultados: real contra presupuesto en los meses controlados
    Lp = {}
    for v in V.values():
        for k, a in v.items():
            Lp[k] = Lp.get(k, 0) + a
    Dp = K.derivadas(Lp)
    Er = X["er"].reindex(M).fillna(0.0)
    er = [{"linea": k, "ppto": float(Dp[k][ctl].sum()) if ctl else 0.0, "real": float(Er[k].iloc[ctl].sum()) if ctl and k in Er else 0.0} for k in K.ORDEN]
    return {"meses": [M[i] for i in ctl], "cerrado": X["cerrado"], "hasta": X["hasta"], "foto": X["generado"], "por_nodo": por, "sin_partida": sin, "er": er,
            "aviso": None if ctl else f"Todavía no hay meses presupuestados cerrados. El control empieza con el cierre de {f_mes(M[nr]) if nr < 12 else '—'} (alrededor del día 21 del mes siguiente)."}


def f_mes(ym):
    return ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"][int(ym[5:7]) - 1] + "-" + ym[2:4]


# ===================================================================================== escrituras
def _permiso_partida(request, pid: str, aprobar=False):
    from organizacion import personas
    ps = personas()
    y = _yo_min(request, ps)
    if y["direccion"]:
        return y
    P = _propuesta()
    nodos, dueño = _nodos(P, ps)
    d = dueño.get(pid)
    if not y["persona"] or not d:
        raise PermissionError("Sólo el responsable de la partida o su cadena de mando la pueden cambiar.")
    if d == y["persona"] or y["persona"] in _cadena(nodos, d):
        return y
    raise PermissionError("Sólo el responsable de la partida o su cadena de mando la pueden cambiar.")


def ajuste(request, b: dict) -> dict:
    pid = b.get("pid")
    P = _propuesta()
    if not P or pid not in {p["id"] for p in P["partidas"]}:
        raise ValueError("Partida inexistente.")
    y = _permiso_partida(request, pid)
    est = _estados()
    datos = {k: v for k, v in (b.get("datos") or {}).items() if k in ("vol", "mb", "plazo", "baja", "anual", "meses", "nota", "tasa")}
    with _con() as c:
        if not datos:
            c.execute("DELETE FROM ajustes WHERE ciclo=? AND pid=?", (RG.CICLO, pid))
        else:
            c.execute("INSERT OR REPLACE INTO ajustes VALUES(?,?,?,?,?)", (RG.CICLO, pid, json.dumps(datos, ensure_ascii=False), y["usuario"], _ahora()))
    _cache.pop("calc", None)
    _hist(y["usuario"], "ajuste", f"{pid}: {json.dumps(datos, ensure_ascii=False)}")
    return {"ok": True}


def estado(request, b: dict) -> dict:
    from organizacion import personas
    nid, e = b.get("nodo"), b.get("estado")
    if e not in RG.ESTADOS:
        raise ValueError("Estado inválido.")
    ps = personas()
    y = _yo_min(request, ps)
    P = _propuesta()
    nodos, _ = _nodos(P, ps)
    mio = y["persona"] == nid
    jefe = bool(y["persona"]) and y["persona"] in _cadena(nodos, nid)
    if not (y["direccion"] or (mio and e in ("en_carga", "enviado")) or (jefe and e in ("aprobado", "observado", "en_carga"))):
        raise PermissionError("Sólo el responsable envía su parte y sólo su cadena de mando la aprueba u observa.")
    with _con() as c:
        c.execute("INSERT OR REPLACE INTO estados VALUES(?,?,?,?,?,?)", (RG.CICLO, nid, e, (b.get("nota") or "")[:2000], y["usuario"], _ahora()))
    _hist(y["usuario"], f"estado {e}", nid)
    return {"ok": True}


def hallazgo(request, b: dict) -> dict:
    from organizacion import personas
    y = _yo_min(request, personas())
    if not y["direccion"]:
        raise PermissionError("Los hallazgos los ajusta la Dirección.")
    if b.get("id") not in {h["id"] for h in RG.HALLAZGOS}:
        raise ValueError("Hallazgo inexistente.")
    with _con() as c:
        c.execute("INSERT OR REPLACE INTO hallazgos VALUES(?,?,?,?,?,?)", (RG.CICLO, b["id"], float(b.get("intensidad", 1.0)), b.get("desde"), y["usuario"], _ahora()))
    _cache.pop("calc", None)
    _hist(y["usuario"], "hallazgo", json.dumps(b, ensure_ascii=False))
    return {"ok": True}


def asignar(request, b: dict) -> dict:
    from organizacion import personas
    y = _yo_min(request, personas())
    if not y["direccion"]:
        raise PermissionError("Las asignaciones las hace la Dirección.")
    if b.get("vendedor") is not None:
        t, k = "vendedor", str(int(b["vendedor"]))
    elif b.get("entidad"):
        t, k = "entidad", b["entidad"]
    else:
        raise ValueError("Falta el vendedor o la entidad.")
    with _con() as c:
        if b.get("persona"):
            c.execute("INSERT OR REPLACE INTO asignaciones VALUES(?,?,?,?,?)", (t, k, b["persona"], y["usuario"], _ahora()))
        else:
            c.execute("DELETE FROM asignaciones WHERE tipo=? AND clave=?", (t, k))
    _cache.clear()
    _hist(y["usuario"], "asignar", json.dumps(b, ensure_ascii=False))
    return {"ok": True, "aviso": "Las carteras se reasignan al instante; un cambio de responsable de entidad se aplica al regenerar la propuesta." if t == "entidad" else None}


# ===================================================================================== rutas
def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    _con().close()

    def envolver(fn, escribe=False):
        async def h(request):
            try:
                if escribe and request.method == "POST" and not N.edita(request) and fn not in (ajuste, estado):
                    return N.solo_lectura()
                b = await request.json() if request.method == "POST" else {}
                return N.ok(await run_in_threadpool(fn, request, b))
            except PermissionError as e:
                return JSONResponse({"error": str(e)}, status_code=403)
            except (ValueError, RuntimeError) as e:
                return JSONResponse({"error": str(e)}, status_code=400)
            except Exception as e:
                return N.err(e)
        return h

    def r_generar(request, b):
        from organizacion import personas
        y = _yo_min(request, personas())
        if not y["direccion"]:
            raise PermissionError("La propuesta la genera la Dirección.")
        return generar(y["usuario"])

    def r_reestimar(request, b):
        from organizacion import personas
        y = _yo_min(request, personas())
        if not y["direccion"]:
            raise PermissionError("Los supuestos base los re-estima la Dirección.")
        return reestimar(y["usuario"])

    return [
        Route("/api/organizacion/ppto/arbol", envolver(lambda r, b: arbol(r))),
        Route("/api/organizacion/ppto/nodo", envolver(lambda r, b: nodo(r, r.query_params.get("id") or "_raiz"))),
        Route("/api/organizacion/ppto/control", envolver(lambda r, b: control(r))),
        Route("/api/organizacion/ppto/generar", envolver(r_generar, escribe=True), methods=["POST"]),
        Route("/api/organizacion/ppto/supuestos", envolver(lambda r, b: supuestos(r))),
        Route("/api/organizacion/ppto/macro", envolver(guardar_macro, escribe=True), methods=["POST"]),
        Route("/api/organizacion/ppto/reestimar", envolver(r_reestimar, escribe=True), methods=["POST"]),
        Route("/api/organizacion/ppto/ajuste", envolver(ajuste, escribe=True), methods=["POST"]),
        Route("/api/organizacion/ppto/estado", envolver(estado, escribe=True), methods=["POST"]),
        Route("/api/organizacion/ppto/hallazgo", envolver(hallazgo, escribe=True), methods=["POST"]),
        Route("/api/organizacion/ppto/asignar", envolver(asignar, escribe=True), methods=["POST"]),
    ]
