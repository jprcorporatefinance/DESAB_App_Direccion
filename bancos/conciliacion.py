"""Motor de conciliación bancaria: movimientos del banco ↔ movimientos de libros (cuenta contable del banco en el ERP).

Por cuenta y mes:
  1. Ventana: desde el inicio del mes − (meses_arrastre − 1) (o el primer movimiento del banco, si es posterior) hasta fin de mes.
  2. Se sacan los ítems ya emparejados y confirmados (tabla `pares`).
  3. Pasadas automáticas (sugerencias para confirmar, con puntaje y motivo):
       a. compensaciones dentro de libros (asiento y su reverso, p. ej. «CONCILIACION BANCOS» de fin de mes y «REVERSO BANCOS»)
          y dentro del banco (débito y su anulación);
       b. 1-1 por importe (tolerancia configurable) dentro de la ventana de fechas (más larga para cheques), con puntos extra por
          número de comprobante/cheque, CUIT y cercanía de fecha;
       c. N-1: varias líneas del banco del mismo día y concepto contra un renglón de libros (el ERP contabiliza agrupado por día);
       d. 1-N: una línea del banco contra varios renglones de libros (mismo asiento o mismo día y concepto);
       e. N-M por día y categoría (p. ej. todo el impuesto ley 25.413 del día).
  4. Reglas automáticas sobre lo que queda sólo en el banco (comisiones, ley 25.413, IIBB, IVA, sellos, intereses):
     se propone el asiento faltante (debe/haber con la cuenta de la regla y la del banco).
  5. Puente: saldo según banco − partidas sólo en banco + partidas sólo en libros − diferencias aceptadas = saldo según libros.
     Lo que no cierra se muestra como «sin explicar».
"""
from __future__ import annotations

import bisect
import calendar
import datetime as dt
import json
import re
from collections import defaultdict
from itertools import combinations

from . import almacen as A
from . import erp as E

REVERSO_RE = re.compile(r"\brev(erso)?\b|reversi|concilia|anula|contrasiento|\bajuste\b|rechaz", re.I)
REVERSO_BANCO_RE = re.compile(r"anul|revers|contrasiento|devoluc|rechaz", re.I)
CHEQUE_RE = re.compile(r"cheq|ech(eq)?\b|\bch\b|cheque|clearing|camara", re.I)


# ------------------------------------------------------------------ utilidades
def fin_de_mes(mes: str) -> dt.date:
    a, m = int(mes[:4]), int(mes[5:7])
    return dt.date(a, m, calendar.monthrange(a, m)[1])


def inicio_mes(mes: str, atras: int = 0) -> dt.date:
    a, m = int(mes[:4]), int(mes[5:7]) - atras
    while m < 1:
        m += 12; a -= 1
    return dt.date(a, m, 1)


def numeros(texto: str) -> set:
    """Números de comprobante/cheque/referencia (5 o más dígitos, sin ceros a la izquierda; sin CUIT de 11)."""
    out = set()
    for n in re.findall(r"\d{5,}", texto or ""):
        n = n.lstrip("0")
        if len(n) >= 4 and len(n) != 11:
            out.add(n)
    # números cortos de cheque/e-cheq: «Q    1559», «Nro.*1552», «CHEQUE 4121»
    for n in re.findall(r"(?:\bq|nro\.?\s*\*?|cheque|ch3?\.?)\s*0*(\d{3,})", texto or "", re.I):
        if len(n) != 11:
            out.add(n.lstrip("0"))
    return out


def clave_texto(t: str) -> str:
    t = re.sub(r"[\d\W_]+", " ", (t or "").lower())
    return " ".join(t.split()[:3])


def reglas_activas() -> list[dict]:
    rs = A.filas("SELECT * FROM reglas WHERE activa=1 ORDER BY id")
    for r in rs:
        try:
            r["_re"] = re.compile(r["patron"], re.I)
        except re.error:
            r["_re"] = None
    return [r for r in rs if r["_re"]]


def categoria(texto: str, reglas) -> dict | None:
    for r in reglas:
        if r["_re"].search(texto or ""):
            return r
    return None


def origenes_visibles(modo: str) -> tuple:
    return {"api": ("api", "archivo", "erp"), "archivo": ("archivo", "erp"), "demo": ("demo",)}.get(modo, ("archivo", "erp"))


# ------------------------------------------------------------------ libros (caché local del ERP)
def cargar_libros(idc: int, desde: dt.date, hasta: dt.date, refrescar: bool = False, max_min: int = 15) -> list[dict]:
    """Renglones de libros de la cuenta contable en [desde, hasta]. Usa la caché local si cubre el rango y es reciente
    (o si el rango es viejo: más de 40 días antes de hoy), si no, relee el ERP y reemplaza el tramo."""
    lei = A.filas("SELECT * FROM libros_leidos WHERE idcuenta=?", (idc,))
    hoy = dt.date.today()
    fresco = False
    if lei and not refrescar:
        l = lei[0]
        cubre = l["desde"] <= desde.isoformat() and l["hasta"] >= hasta.isoformat()
        edad = (dt.datetime.now() - dt.datetime.fromisoformat(l["leido"])).total_seconds() / 60
        fresco = cubre and (edad <= max_min or hasta < hoy - dt.timedelta(days=40))
    if not fresco:
        try:
            with E.sesion() as s:
                movs = E.movimientos_libros(s, idc, desde, hasta)
        except Exception as e:
            if lei:  # sin base: se trabaja con lo que haya en caché
                movs = None
                A.poner_config(ultimo_error_erp=f"{type(e).__name__}: {e}")
            else:
                raise RuntimeError(f"No se pudo leer el ERP ({type(e).__name__}: {e}) y no hay libros guardados de esa cuenta.") from None
        if movs is not None:
            ahora = A.ahora()
            with A._lock, A.con() as c:
                c.execute("DELETE FROM libros WHERE idcuenta=? AND fecha BETWEEN ? AND ?", (idc, desde.isoformat(), hasta.isoformat()))
                c.executemany("INSERT OR REPLACE INTO libros VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                              [(idc, m["clave"], m["fecha"], m["ars"], m["usd"], m["concepto"], m["asiento"], m["tipo_cbte"],
                                m["comprobante"], int(m["manual"]), m["cuit"], m["nombre"], ahora) for m in movs])
                d0 = min(desde.isoformat(), lei[0]["desde"]) if lei and lei[0]["hasta"] >= (desde - dt.timedelta(days=1)).isoformat() else desde.isoformat()
                h0 = max(hasta.isoformat(), lei[0]["hasta"]) if lei and lei[0]["desde"] <= (hasta + dt.timedelta(days=1)).isoformat() else hasta.isoformat()
                c.execute("INSERT OR REPLACE INTO libros_leidos VALUES(?,?,?,?)", (idc, d0, h0, ahora))
    return A.filas("SELECT * FROM libros WHERE idcuenta=? AND fecha BETWEEN ? AND ? ORDER BY fecha, clave",
                   (idc, desde.isoformat(), hasta.isoformat()))


def saldo_libros(idc: int, fecha: dt.date, moneda: str, refrescar: bool = False) -> float | None:
    f = fecha.isoformat()
    c = A.filas("SELECT * FROM libros_saldos WHERE idcuenta=? AND fecha=?", (idc, f))
    viejo = fecha < dt.date.today() - dt.timedelta(days=40)
    if c and not refrescar and (viejo or (dt.datetime.now() - dt.datetime.fromisoformat(c[0]["leido"])).total_seconds() < 900):
        return c[0]["usd" if moneda == "USD" else "ars"]
    try:
        with E.sesion() as s:
            v = E.saldos_libros(s, [idc], fecha)[idc]
        A.ejecutar("INSERT OR REPLACE INTO libros_saldos VALUES(?,?,?,?,?)", (idc, f, v["ARS"], v["USD"], A.ahora()))
        return v[moneda]
    except Exception:
        return c[0]["usd" if moneda == "USD" else "ars"] if c else None


# ------------------------------------------------------------------ emparejamiento
def _item_banco(m, reglas):
    t = " ".join(x for x in (m["descripcion"], m.get("desc_banco") or "", m.get("depositante") or "") if x)
    cat = categoria(t, reglas)
    return {"id": m["uid"], "lado": "banco", "fecha": m["fecha"], "d": dt.date.fromisoformat(m["fecha"]), "importe": round(m["importe"], 2),
            "texto": t, "comprobante": m.get("comprobante") or "", "cuit": m.get("cuit") or "", "codigo": m.get("cod_ib") or "",
            "nums": numeros(t + " " + (m.get("comprobante") or "")), "cat": cat["categoria"] if cat else None,
            "cheque": bool(CHEQUE_RE.search(t)), "origen": m.get("origen")}


def _item_libro(m, moneda, reglas):
    t = m["concepto"] if m["concepto"] == m["asiento"] else f"{m['concepto']} · {m['asiento']}"
    cat = categoria(m["concepto"] or "", reglas)
    imp = m["usd"] if moneda == "USD" else m["ars"]
    return {"id": m["clave"], "lado": "libros", "fecha": m["fecha"], "d": dt.date.fromisoformat(m["fecha"]), "importe": round(imp or 0, 2),
            "texto": t, "comprobante": m.get("comprobante") or "", "cuit": m.get("cuit") or "", "nombre": m.get("nombre") or "",
            "nums": numeros(t + " " + (m.get("comprobante") or "")), "cat": cat["categoria"] if cat else None,
            "manual": bool(m.get("manual")), "asiento_id": m["clave"].split("-")[0], "tipo_cbte": m.get("tipo_cbte") or "",
            "cheque": bool(CHEQUE_RE.search(t)) or (m.get("tipo_cbte") or "") == "OP"}


def _puntaje(b, l, ventana, ventana_ch):
    dd = abs((b["d"] - l["d"]).days)
    ch = b["cheque"] or l["cheque"]
    vent = ventana_ch if ch and l["importe"] < 0 else max(ventana, 10) if ch else ventana
    if dd > vent:
        return None, ""
    s, mot = 0.55, ["mismo importe"]
    if b["nums"] & l["nums"]:
        s += 0.25; mot.append("mismo n.º de comprobante")
    if b["cuit"] and l["cuit"] and b["cuit"] == l["cuit"]:
        s += 0.12; mot.append("mismo CUIT")
    if b["cat"] and b["cat"] == l["cat"]:
        s += 0.06; mot.append(f"mismo concepto ({b['cat']})")
    s += 0.12 * (1 - dd / max(vent, 1))
    mot.append("misma fecha" if dd == 0 else f"{dd} día{'s' if dd > 1 else ''} de diferencia")
    return min(s, 1.0), ", ".join(mot)


def emparejar(B: list[dict], L: list[dict], cfg: dict, rechazados: set) -> list[dict]:
    tol, vent, vch = float(cfg["tolerancia"]), int(cfg["ventana_dias"]), int(cfg["ventana_cheques"])
    umbral = float(cfg["umbral_sugerencia"])
    usadosB, usadosL, sug = set(), set(), []

    def agregar(bs, ls, tipo, score, motivo):
        k = (frozenset(x["id"] for x in bs), frozenset(x["id"] for x in ls))
        if k in rechazados:
            return False
        sug.append({"banco": [x["id"] for x in bs], "libros": [x["id"] for x in ls], "tipo": tipo, "score": round(score, 3), "motivo": motivo,
                    "importe_banco": round(sum(x["importe"] for x in bs), 2), "importe_libros": round(sum(x["importe"] for x in ls), 2),
                    "fecha": min([x["fecha"] for x in bs + ls])})
        usadosB.update(x["id"] for x in bs); usadosL.update(x["id"] for x in ls)
        return True

    # a. compensaciones dentro de libros y dentro del banco
    for lado, items, rx, tipo in (("libros", L, REVERSO_RE, "compensa_libros"), ("banco", B, REVERSO_BANCO_RE, "compensa_banco")):
        usados = usadosL if lado == "libros" else usadosB
        idx = defaultdict(list)
        for x in items:
            idx[round(x["importe"], 2)].append(x)
        for x in sorted(items, key=lambda z: z["d"]):
            if x["id"] in usados or x["importe"] == 0 or not (rx.search(x["texto"]) or (lado == "libros" and x["manual"])):
                continue
            cands = [y for y in idx.get(round(-x["importe"], 2), []) if y["id"] not in usados and y["id"] != x["id"]
                     and abs((y["d"] - x["d"]).days) <= 62]
            if cands:
                y = min(cands, key=lambda z: abs((z["d"] - x["d"]).days))
                par = ([], [x, y]) if lado == "libros" else ([x, y], [])
                agregar(*par, tipo, 0.9, "asiento y su reverso en libros" if lado == "libros" else "débito y su anulación en el banco")

    # b. 1-1 por importe
    Ls = sorted((l for l in L if l["id"] not in usadosL), key=lambda z: z["importe"])
    claves = [l["importe"] for l in Ls]
    aristas = []
    for b in B:
        if b["id"] in usadosB:
            continue
        i0, i1 = bisect.bisect_left(claves, b["importe"] - tol - 1e-9), bisect.bisect_right(claves, b["importe"] + tol + 1e-9)
        for l in Ls[i0:i1]:
            s, mot = _puntaje(b, l, vent, vch)
            if s is not None and s >= umbral:
                aristas.append((s, -abs((b["d"] - l["d"]).days), b["id"], l["id"], mot, b, l))
    aristas.sort(key=lambda a: (a[0], a[1]), reverse=True)
    for s, _, bi, li, mot, b, l in aristas:
        if bi in usadosB or li in usadosL:
            continue
        agregar([b], [l], "1-1", s, mot)

    # c. N-1: varias líneas del banco (mismo día y concepto) contra un renglón de libros
    def grupos(items, usados, clave):
        g = defaultdict(list)
        for x in items:
            if x["id"] not in usados and x["importe"] != 0:
                g[clave(x)].append(x)
        return [v for v in g.values() if len(v) >= 2]

    clave_b = lambda x: (x["fecha"], x["codigo"] or x["cat"] or clave_texto(x["texto"]))  # noqa: E731
    clave_l = lambda x: (x["fecha"], x["cat"] or clave_texto(x["texto"]))  # noqa: E731
    for grupo in grupos(B, usadosB, clave_b):
        tot = round(sum(x["importe"] for x in grupo), 2)
        cands = [l for l in L if l["id"] not in usadosL and abs(l["importe"] - tot) <= tol and abs((l["d"] - grupo[0]["d"]).days) <= vent]
        if cands:
            l = min(cands, key=lambda z: abs((z["d"] - grupo[0]["d"]).days))
            agregar(grupo, [l], "N-1", 0.78, f"{len(grupo)} líneas del banco del mismo día y concepto suman lo mismo que el renglón de libros")
    # d. 1-N: una línea del banco contra varios renglones de libros (mismo asiento, o mismo día y concepto)
    for clave in (lambda x: x["asiento_id"], clave_l):
        for grupo in grupos(L, usadosL, clave):
            tot = round(sum(x["importe"] for x in grupo), 2)
            cands = [b for b in B if b["id"] not in usadosB and abs(b["importe"] - tot) <= tol and abs((b["d"] - grupo[0]["d"]).days) <= vent]
            if cands:
                b = min(cands, key=lambda z: abs((z["d"] - grupo[0]["d"]).days))
                agregar([b], grupo, "1-N", 0.74, f"{len(grupo)} renglones de libros suman lo mismo que la línea del banco")
    # e. N-M por día (±1) y categoría
    gb, gl = defaultdict(list), defaultdict(list)
    for b in B:
        if b["id"] not in usadosB and b["cat"]:
            gb[(b["fecha"], b["cat"])].append(b)
    for l in L:
        if l["id"] not in usadosL and l["cat"]:
            gl[(l["fecha"], l["cat"])].append(l)
    for (f, cat), bs in sorted(gb.items()):
        tb = round(sum(x["importe"] for x in bs), 2)
        d = dt.date.fromisoformat(f)
        for delta in (0, 1, -1, 2, 3):
            k = ((d + dt.timedelta(days=delta)).isoformat(), cat)
            ls = [x for x in gl.get(k, []) if x["id"] not in usadosL]
            if ls and abs(round(sum(x["importe"] for x in ls), 2) - tb) <= tol * max(len(bs), len(ls)) and (len(bs) > 1 or len(ls) > 1):
                if all(x["id"] not in usadosB for x in bs):
                    agregar(bs, ls, "N-M", 0.7, f"{cat}: {len(bs)} líneas del banco y {len(ls)} de libros del mismo día suman igual")
                break
    # f. suma exacta de hasta 3 líneas del banco del mismo día contra un renglón de libros (transferencias partidas)
    porDia = defaultdict(list)
    for b in B:
        if b["id"] not in usadosB:
            porDia[b["fecha"]].append(b)
    restantesL = [l for l in L if l["id"] not in usadosL and abs(l["importe"]) > 0]
    for l in sorted(restantesL, key=lambda z: -abs(z["importe"]))[:200]:
        hecho = False
        for delta in range(0, vent + 1):
            for f in {(l["d"] + dt.timedelta(days=delta)).isoformat(), (l["d"] - dt.timedelta(days=delta)).isoformat()}:
                cand = [b for b in porDia.get(f, []) if b["id"] not in usadosB and (b["importe"] > 0) == (l["importe"] > 0)][:15]
                for r in (2, 3):
                    for combo in combinations(cand, r):
                        if abs(round(sum(x["importe"] for x in combo), 2) - l["importe"]) <= tol:
                            agregar(list(combo), [l], "N-1", 0.6, f"{r} líneas del banco suman exactamente el renglón de libros")
                            hecho = True
                            break
                    if hecho:
                        break
                if hecho:
                    break
            if hecho:
                break
    return sug


# ------------------------------------------------------------------ cálculo por cuenta y mes
def _pares(cuenta, estados=("confirmado",), modo=None):
    """Emparejamientos de la cuenta. Con `modo`, sólo los de ese mundo: los hechos con movimientos DEMO no cuentan con datos
    reales y viceversa (si no, un renglón de libros emparejado en demo quedaría reservado al conciliar el extracto real).
    El modo de un emparejamiento sin líneas del banco (compensación dentro de libros) se guarda en `tipo`/`motivo`: vale en ambos."""
    q = f"SELECT * FROM pares WHERE cuenta=? AND estado IN ({','.join('?' * len(estados))}) ORDER BY id"
    out = []
    for p in A.filas(q, (cuenta, *estados)):
        p["banco"], p["libros"] = json.loads(p["banco"] or "[]"), json.loads(p["libros"] or "[]")
        p["asiento"] = json.loads(p["asiento"]) if p["asiento"] else None
        if modo and p["banco"]:
            es_demo = any(str(b).startswith("demo:") for b in p["banco"])
            if es_demo != (modo == "demo"):
                continue
        out.append(p)
    return out


def antiguedad(dias: int) -> str:
    return "0 a 7 días" if dias <= 7 else "8 a 30 días" if dias <= 30 else "31 a 60 días" if dias <= 60 else "más de 60 días"


def asiento_propuesto(b: dict, regla: dict, cod_banco: str, desc_banco: str) -> dict:
    imp = abs(b["importe"])
    contra = {"cod": regla["cod"], "descripcion": regla["descripcion"]}
    banco = {"cod": cod_banco, "descripcion": desc_banco}
    debe, haber = (contra, banco) if b["importe"] < 0 else (banco, contra)
    return {"fecha": b["fecha"], "concepto": f"{regla['categoria']}: {b['texto'][:80]}", "renglones": [
        {**debe, "debe": imp, "haber": 0.0}, {**haber, "debe": 0.0, "haber": imp}], "categoria": regla["categoria"]}


def conciliar(cuenta: str, mes: str, modo: str, refrescar: bool = False) -> dict:
    cfg = A.config()
    cta = A.filas("SELECT * FROM cuentas WHERE id=?", (cuenta,))
    if not cta:
        raise ValueError("La cuenta no existe.")
    cta = cta[0]
    mp = A.filas("SELECT * FROM mapeo WHERE cuenta=?", (cuenta,))
    if not mp or not mp[0]["idcuenta"]:
        raise ValueError("La cuenta bancaria no tiene asignada su cuenta contable: completá el mapeo en Conexión y configuración.")
    mp = mp[0]
    idc, moneda = int(mp["idcuenta"]), cta["moneda"]
    hoy = dt.date.today()
    fin = min(fin_de_mes(mes), hoy)
    if fin < inicio_mes(mes):
        raise ValueError("El mes elegido todavía no empezó.")
    orig = origenes_visibles(modo)
    qorig = ",".join("?" * len(orig))
    primero = A.filas(f"SELECT MIN(fecha) f FROM movimientos WHERE cuenta=? AND origen IN ({qorig}) AND tipo<>'diferidos'", (cuenta, *orig))[0]["f"]
    if not primero:
        raise ValueError("No hay movimientos del banco para esta cuenta en el modo activo: importá un extracto o actualizá.")
    desde = max(inicio_mes(mes, int(cfg["meses_arrastre"]) - 1), dt.date.fromisoformat(primero))
    if desde > fin:
        raise ValueError(f"Los movimientos del banco de esta cuenta empiezan el {primero}: elegí un mes posterior.")
    reglas = reglas_activas()

    movB = A.filas(f"SELECT * FROM movimientos WHERE cuenta=? AND origen IN ({qorig}) AND tipo<>'diferidos' AND fecha BETWEEN ? AND ? "
                   "ORDER BY fecha, uid", (cuenta, *orig, desde.isoformat(), fin.isoformat()))
    movL = cargar_libros(idc, desde, fin, refrescar)
    B = [_item_banco(m, reglas) for m in movB]
    L = [_item_libro(m, moneda, reglas) for m in movL]
    L = [l for l in L if l["importe"] != 0]
    pb, pl = {x["id"]: x for x in B}, {x["id"]: x for x in L}

    conf = _pares(cuenta, ("confirmado",), modo)
    aceptados = _pares(cuenta, ("aceptado",), modo)   # asientos propuestos aceptados (falta registrarlos en el ERP)
    rech = {(frozenset(p["banco"]), frozenset(p["libros"])) for p in _pares(cuenta, ("rechazado",), modo)}
    enB, enL, conciliados, dif_aceptadas = set(), set(), [], []
    for p in conf:
        if not (set(p["banco"]) & set(pb) or set(p["libros"]) & set(pl)):
            continue
        enB.update(p["banco"]); enL.update(p["libros"])
        ib = round(sum(pb[i]["importe"] for i in p["banco"] if i in pb), 2)
        il = round(sum(pl[i]["importe"] for i in p["libros"] if i in pl), 2)
        conciliados.append({"id": p["id"], "tipo": p["tipo"], "motivo": p["motivo"], "usuario": p["usuario"], "fecha_conf": p["fecha"],
                            "banco": [_vis(pb[i]) for i in p["banco"] if i in pb], "libros": [_vis(pl[i]) for i in p["libros"] if i in pl],
                            "importe_banco": ib, "importe_libros": il, "diferencia": round(ib - il, 2)})
        if abs(ib - il) > 0.005:
            dif_aceptadas.append(round(ib - il, 2))
    Bl = [b for b in B if b["id"] not in enB]
    Ll = [l for l in L if l["id"] not in enL]
    sug = emparejar(Bl, Ll, cfg, rech)
    for s in sug:
        s["banco_det"] = [_vis(pb[i]) for i in s["banco"]]
        s["libros_det"] = [_vis(pl[i]) for i in s["libros"]]
    sugB = {i for s in sug for i in s["banco"]}
    sugL = {i for s in sug for i in s["libros"]}

    ref = min(fin, hoy)
    acept_por_uid = {u: p for p in aceptados for u in p["banco"]}
    pendB, pendL, propuestas = [], [], []
    desc_banco = mp.get("cuenta_desc") or ""
    for b in Bl:
        dias = (ref - b["d"]).days
        v = {**_vis(b), "dias": dias, "antiguedad": antiguedad(dias), "en_sugerencia": b["id"] in sugB}
        if b["id"] in acept_por_uid:
            v["asiento_aceptado"] = acept_por_uid[b["id"]]["id"]
        pendB.append(v)
        if b["id"] not in sugB and b["cat"] and b["id"] not in acept_por_uid:
            r = next(x for x in reglas if x["categoria"] == b["cat"])
            propuestas.append({"banco": [b["id"]], "detalle": v, "regla": b["cat"], "asiento": asiento_propuesto(b, r, mp["cod"], desc_banco)})
    for l in Ll:
        dias = (ref - l["d"]).days
        pendL.append({**_vis(l), "dias": dias, "antiguedad": antiguedad(dias), "en_sugerencia": l["id"] in sugL})

    # saldos y puente
    s_lib = saldo_libros(idc, fin, moneda, refrescar)
    s_lib_ini = saldo_libros(idc, desde - dt.timedelta(days=1), moneda, refrescar)
    man = A.filas("SELECT saldo_banco_manual FROM concil WHERE cuenta=? AND mes=?", (cuenta, mes))
    sal = A.filas(f"SELECT fecha, saldo, origen FROM saldos WHERE cuenta=? AND origen IN ({qorig}) AND fecha<=? ORDER BY fecha DESC LIMIT 1",
                  (cuenta, *orig, fin.isoformat()))
    neto_banco = round(sum(b["importe"] for b in B), 2)
    if man and man[0]["saldo_banco_manual"] is not None:
        s_ban, fuente_ban = float(man[0]["saldo_banco_manual"]), "informado a mano (extracto)"
    elif sal and sal[0]["fecha"] >= (fin - dt.timedelta(days=4)).isoformat():
        s_ban, fuente_ban = float(sal[0]["saldo"]), f"saldo del banco al {sal[0]['fecha']} ({sal[0]['origen']})"
        # si el último saldo es anterior a fin, se suman los movimientos posteriores
        s_ban += sum(b["importe"] for b in B if b["fecha"] > sal[0]["fecha"])
    else:
        ini = A.filas(f"SELECT saldo, fecha FROM saldos WHERE cuenta=? AND origen IN ({qorig}) AND fecha<? ORDER BY fecha DESC LIMIT 1",
                      (cuenta, *orig, desde.isoformat()))
        if ini:
            s_ban = float(ini[0]["saldo"]) + sum(b["importe"] for b in B if b["fecha"] > ini[0]["fecha"])
            fuente_ban = f"saldo del {ini[0]['fecha']} más los movimientos"
        else:
            s_ban = (s_lib_ini or 0.0) + neto_banco
            fuente_ban = ("SUPUESTO: el extracto no trae saldo; se tomó el saldo de libros al " + (desde - dt.timedelta(days=1)).isoformat() +
                          " como saldo inicial del banco más los movimientos. Informá el saldo del extracto para un puente exacto.")
    s_ban = round(s_ban, 2)
    # lo que está en una sugerencia se muestra aparte (por confirmar); los pendientes son lo que no tiene pareja
    enSug_B = [x for x in pendB if x["en_sugerencia"]]
    enSug_L = [x for x in pendL if x["en_sugerencia"]]
    pendB = [x for x in pendB if not x["en_sugerencia"]]
    pendL = [x for x in pendL if not x["en_sugerencia"]]
    tot_pb = round(sum(x["importe"] for x in pendB), 2)
    tot_pl = round(sum(x["importe"] for x in pendL), 2)
    tot_sug = round(sum(x["importe"] for x in enSug_L) - sum(x["importe"] for x in enSug_B), 2)
    tot_dif = round(sum(dif_aceptadas), 2)
    residual = round((s_lib or 0.0) - (s_ban - tot_pb + tot_pl + tot_sug - tot_dif), 2)

    pasos = [{"n": "Saldo según banco", "v": s_ban, "total": True, "nota": fuente_ban}]
    gb = defaultdict(list)
    for x in pendB:
        gb[x["cat"] or ("Créditos del banco sin registrar" if x["importe"] > 0 else "Débitos del banco sin registrar")].append(x)
    for k, xs in sorted(gb.items(), key=lambda kv: -abs(sum(x["importe"] for x in kv[1]))):
        pasos.append({"n": f"Sólo en banco: {k}", "v": round(-sum(x["importe"] for x in xs), 2),
                      "nota": f"{len(xs)} partida(s) que el banco registró y libros todavía no. Se restan para llegar a libros.",
                      "partes": [{"n": f"{x['fecha']} {x['texto'][:40]}", "v": -x["importe"]} for x in xs]})
    gl = defaultdict(list)
    for x in pendL:
        k = ("Cheques/pagos emitidos no debitados" if x["importe"] < 0 and x.get("cheque") else
             "Depósitos y cobranzas en tránsito" if x["importe"] > 0 and not x.get("manual") else
             "Asientos manuales en libros" if x.get("manual") else "Otros débitos en libros")
        gl[k].append(x)
    for k, xs in sorted(gl.items(), key=lambda kv: -abs(sum(x["importe"] for x in kv[1]))):
        pasos.append({"n": f"Sólo en libros: {k}", "v": round(sum(x["importe"] for x in xs), 2),
                      "nota": f"{len(xs)} partida(s) registradas en libros que el banco todavía no muestra.",
                      "partes": [{"n": f"{x['fecha']} {x['texto'][:40]}", "v": x["importe"]} for x in xs]})
    if abs(tot_sug) > 0.005:
        pasos.append({"n": "Sugerencias por confirmar", "v": tot_sug, "nota": f"Neto de las {len(sug)} sugerencias todavía sin confirmar "
                      "(compensaciones dentro de libros o del banco y emparejamientos con diferencia dentro de la tolerancia)."})
    if tot_dif:
        pasos.append({"n": "Diferencias aceptadas", "v": -tot_dif, "nota": "Emparejamientos manuales confirmados con diferencia de importe."})
    if abs(residual) > float(cfg["tolerancia"]):
        pasos.append({"n": "Sin explicar", "v": residual, "nota": "Diferencia que el puente no explica: partidas anteriores a la ventana, "
                      "saldo inicial del banco supuesto o movimientos que faltan en el extracto."})
    pasos.append({"n": "Saldo según libros", "v": round(s_lib or 0.0, 2), "total": True,
                  "nota": f"Cuenta {mp['cod']} al {fin.isoformat()} (apertura del ejercicio + movimientos, sin el asiento de cierre)."})

    est = A.filas("SELECT * FROM concil WHERE cuenta=? AND mes=?", (cuenta, mes))
    mas_vieja = max([x["dias"] for x in pendB + pendL], default=0)
    bruto = round(sum(abs(x["importe"]) for x in pendB + pendL), 2)
    resumen = {"pend_banco_n": len(pendB), "pend_banco": tot_pb, "pend_libros_n": len(pendL), "pend_libros": tot_pl,
               "residual": residual, "pend_bruto": bruto, "sugerencias": len(sug), "n_conciliados": len(conciliados), "por_confirmar_n": len(enSug_B) + len(enSug_L), "conciliados": len(conciliados), "mas_antigua_dias": mas_vieja,
               "mas_antigua_fecha": min([x["fecha"] for x in pendB + pendL], default=None), "moneda": moneda}
    with A._lock, A.con() as c:
        if est:
            c.execute("UPDATE concil SET saldo_banco=?, saldo_libros=?, resumen=?, calculado=? WHERE cuenta=? AND mes=? AND estado<>'cerrada'",
                      (s_ban, s_lib, json.dumps(resumen), A.ahora(), cuenta, mes))
        else:
            c.execute("INSERT INTO concil(cuenta, mes, estado, saldo_banco, saldo_libros, resumen, calculado) VALUES(?,?,?,?,?,?,?)",
                      (cuenta, mes, "abierta", s_ban, s_lib, json.dumps(resumen), A.ahora()))
    est = A.filas("SELECT * FROM concil WHERE cuenta=? AND mes=?", (cuenta, mes))[0]
    return {"cuenta": cta, "mapeo": mp, "mes": mes, "desde": desde.isoformat(), "hasta": fin.isoformat(), "moneda": moneda,
            "estado": est["estado"], "cerrada_por": est["cerrada_por"], "cerrada_en": est["cerrada_en"],
            "saldo_banco": s_ban, "fuente_saldo_banco": fuente_ban, "saldo_banco_manual": est["saldo_banco_manual"],
            "saldo_libros": s_lib, "residual": residual, "puente": pasos, "resumen": resumen,
            "sugerencias": sorted(sug, key=lambda s: (-s["score"], s["fecha"])), "propuestas": propuestas,
            "pendientes_banco": sorted(pendB, key=lambda x: (x["fecha"], x["id"])), "pendientes_libros": sorted(pendL, key=lambda x: (x["fecha"], x["id"])),
            "conciliados": conciliados[-500:], "n_banco": len(B), "n_libros": len(L), "cerrable": abs(residual) <= float(cfg["tolerancia"]) * 10}


def _vis(x: dict) -> dict:
    return {k: x.get(k) for k in ("id", "lado", "fecha", "importe", "texto", "comprobante", "cuit", "cat", "cheque", "manual", "nombre", "origen")}


# ------------------------------------------------------------------ acciones
def _modo_de(banco_ids, modo=None):
    if banco_ids:
        return "demo" if any(str(b).startswith("demo:") for b in banco_ids) else "real"
    return modo


def _items_libres(cuenta, banco_ids, libros_ids, modo=None):
    usados = _pares(cuenta, ("confirmado",), _modo_de(banco_ids, modo))
    ub = {i for p in usados for i in p["banco"]}
    ul = {i for p in usados for i in p["libros"]}
    rep = (set(banco_ids) & ub) | (set(libros_ids) & ul)
    if rep:
        raise ValueError("Alguna partida ya está emparejada: deshacé ese emparejamiento primero.")


def _importes(cuenta, banco_ids, libros_ids):
    cta = A.filas("SELECT moneda FROM cuentas WHERE id=?", (cuenta,))[0]
    mp = A.filas("SELECT idcuenta FROM mapeo WHERE cuenta=?", (cuenta,))
    ib = sum(r["importe"] for r in A.filas(f"SELECT importe FROM movimientos WHERE cuenta=? AND uid IN ({','.join('?' * len(banco_ids))})",
                                            (cuenta, *banco_ids))) if banco_ids else 0.0
    il = 0.0
    if libros_ids and mp:
        col = "usd" if cta["moneda"] == "USD" else "ars"
        il = sum(r[col] for r in A.filas(f"SELECT {col} FROM libros WHERE idcuenta=? AND clave IN ({','.join('?' * len(libros_ids))})",
                                         (mp[0]["idcuenta"], *libros_ids)))
    return round(ib, 2), round(il, 2)


def confirmar(cuenta, banco_ids, libros_ids, tipo, motivo, usuario, score=None, forzar=False, modo=None) -> int:
    banco_ids, libros_ids = list(banco_ids or []), list(libros_ids or [])
    if not banco_ids and not libros_ids:
        raise ValueError("Elegí al menos una partida.")
    _items_libres(cuenta, banco_ids, libros_ids, modo)
    ib, il = _importes(cuenta, banco_ids, libros_ids)
    tol = float(A.config()["tolerancia"])
    if tipo == "compensa_libros":
        ok = abs(il) <= tol and not banco_ids
    elif tipo == "compensa_banco":
        ok = abs(ib) <= tol and not libros_ids
    else:
        ok = abs(ib - il) <= tol and banco_ids and libros_ids
    if not ok and not forzar:
        raise ValueError(f"Los importes no coinciden (banco {ib:,.2f} · libros {il:,.2f}). Para aceptarlo igual, marcá «aceptar con diferencia» y escribí el motivo.")
    if not ok and not (motivo or "").strip():
        raise ValueError("Para aceptar con diferencia hace falta el motivo.")
    cur = A.ejecutar("INSERT INTO pares(cuenta, banco, libros, tipo, estado, score, motivo, asiento, usuario, fecha) VALUES(?,?,?,?,?,?,?,?,?,?)",
                     (cuenta, json.dumps(banco_ids), json.dumps(libros_ids), tipo, "confirmado", score, motivo, None, usuario, A.ahora()))
    return cur.lastrowid


def confirmar_lote(cuenta, sugerencias, usuario, modo=None) -> dict:
    """Confirma muchas sugerencias de una vez: valida contra lo ya emparejado y los importes, y graba en una sola transacción."""
    usados = _pares(cuenta, ("confirmado",), modo)
    ub = {i for p in usados for i in p["banco"]}
    ul = {i for p in usados for i in p["libros"]}
    cta = A.filas("SELECT moneda FROM cuentas WHERE id=?", (cuenta,))[0]
    mp = A.filas("SELECT idcuenta FROM mapeo WHERE cuenta=?", (cuenta,))
    col = "usd" if cta["moneda"] == "USD" else "ars"
    ib = {r["uid"]: r["importe"] for r in A.filas("SELECT uid, importe FROM movimientos WHERE cuenta=?", (cuenta,))}
    il = {r["clave"]: r[col] for r in A.filas(f"SELECT clave, {col} FROM libros WHERE idcuenta=?", (mp[0]["idcuenta"] if mp else -1,))}
    tol = float(A.config()["tolerancia"])
    filas, errores = [], []
    for s in sugerencias:
        bs, ls = list(s.get("banco") or []), list(s.get("libros") or [])
        if set(bs) & ub or set(ls) & ul:
            errores.append("partida ya emparejada"); continue
        if any(b not in ib for b in bs) or any(l not in il for l in ls):
            errores.append("partida inexistente"); continue
        db = round(sum(ib[b] for b in bs), 2) - round(sum(il[l] for l in ls), 2)
        if abs(db) > tol * max(len(bs) + len(ls), 1):
            errores.append(f"importes distintos ({db:,.2f})"); continue
        ub.update(bs); ul.update(ls)
        filas.append((cuenta, json.dumps(bs), json.dumps(ls), s.get("tipo") or "sugerencia", "confirmado", s.get("score"), s.get("motivo"), None, usuario, A.ahora()))
    A.muchos("INSERT INTO pares(cuenta, banco, libros, tipo, estado, score, motivo, asiento, usuario, fecha) VALUES(?,?,?,?,?,?,?,?,?,?)", filas)
    return {"confirmadas": len(filas), "errores": errores[:10]}


def rechazar(cuenta, banco_ids, libros_ids, usuario) -> int:
    cur = A.ejecutar("INSERT INTO pares(cuenta, banco, libros, tipo, estado, score, motivo, asiento, usuario, fecha) VALUES(?,?,?,?,?,?,?,?,?,?)",
                     (cuenta, json.dumps(list(banco_ids)), json.dumps(list(libros_ids)), "sugerencia", "rechazado", None, "rechazada", None, usuario, A.ahora()))
    return cur.lastrowid


def aceptar_asiento(cuenta, banco_ids, asiento, usuario) -> int:
    cur = A.ejecutar("INSERT INTO pares(cuenta, banco, libros, tipo, estado, score, motivo, asiento, usuario, fecha) VALUES(?,?,?,?,?,?,?,?,?,?)",
                     (cuenta, json.dumps(list(banco_ids)), "[]", "regla", "aceptado", None, "asiento propuesto aceptado: falta registrarlo en el ERP",
                      json.dumps(asiento), usuario, A.ahora()))
    return cur.lastrowid


def deshacer(par_id: int, usuario: str) -> dict:
    p = A.filas("SELECT * FROM pares WHERE id=?", (par_id,))
    if not p:
        raise ValueError("No existe ese emparejamiento.")
    A.ejecutar("UPDATE pares SET estado='deshecho', motivo=COALESCE(motivo,'')||' · deshecho por '||?, fecha=? WHERE id=?", (usuario, A.ahora(), par_id))
    return p[0]


def cerrar(cuenta, mes, usuario, modo) -> dict:
    r = conciliar(cuenta, mes, modo)
    if fin_de_mes(mes) >= dt.date.today():
        raise ValueError("No se puede cerrar un mes que todavía no terminó.")
    if r["sugerencias"]:
        raise ValueError(f"Quedan {len(r['sugerencias'])} sugerencias sin confirmar ni rechazar.")
    if not r["cerrable"]:
        raise ValueError(f"La diferencia sin explicar ({r['residual']:,.2f}) es demasiado grande para cerrar. Revisá el saldo del extracto y las partidas.")
    foto = {"resumen": r["resumen"], "puente": r["puente"], "saldo_banco": r["saldo_banco"], "saldo_libros": r["saldo_libros"],
            "pendientes_banco": r["pendientes_banco"], "pendientes_libros": r["pendientes_libros"]}
    A.ejecutar("UPDATE concil SET estado='cerrada', resumen=?, cerrada_por=?, cerrada_en=? WHERE cuenta=? AND mes=?",
               (json.dumps(foto, default=str), usuario, A.ahora(), cuenta, mes))
    return r["resumen"]


def reabrir(cuenta, mes):
    A.ejecutar("UPDATE concil SET estado='abierta', cerrada_por=NULL, cerrada_en=NULL WHERE cuenta=? AND mes=?", (cuenta, mes))


def saldo_manual(cuenta, mes, saldo):
    if not A.filas("SELECT 1 FROM concil WHERE cuenta=? AND mes=?", (cuenta, mes)):
        A.ejecutar("INSERT INTO concil(cuenta, mes, estado) VALUES(?,?,'abierta')", (cuenta, mes))
    A.ejecutar("UPDATE concil SET saldo_banco_manual=? WHERE cuenta=? AND mes=?", (saldo, cuenta, mes))
