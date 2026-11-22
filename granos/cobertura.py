"""Exposición, valuación a mercado, registro de coberturas (editable, con historial), resultado diario y propuesta de cobertura.

Reglas de la consultoría (instructivo «Cosecha, canje y granos», 22/10/2026):
  1. Al firmar un canje se vende el futuro de la posición de cosecha por los kilos pactados.
  2. Quintales del canje = (contado + recargo) ÷ futuro de la posición de cosecha neto de gastos (flete, comisión, secada).
  3. A la cosecha se vende el grano (o se entrega contra el futuro) y se cancela deuda con proveedores.
  4. Sólo se guarda si el carry (futuro posterior − disponible) supera WACC × días/365 + almacenaje (≈ 4,4 % en 4 meses con el WACC de fuentes con costo)
     y con el futuro de esa posición vendido.
  5. Nunca grano sin cubrir.
Exposición abierta = posición con precio del acopio + canje esperado − ventas con precio sin entregar + coberturas (venta = −).
La propuesta lleva cada cereal × posición a cero (o al límite configurado) con contratos de A3.
"""
from __future__ import annotations

import datetime as dt
import json
import math
from collections import defaultdict

import nucleo as N
import config as C

from . import mercado as M
from . import posiciones as P

DEFECTO = {
    "gastos_canje": 0.06,          # flete corto, comisión y secada sobre el futuro (SUPUESTO a validar con Granos)
    "almacenaje": 0.015,           # silo bolsa + mermas por guardado (consultoría: 1,5 %; con WACC de fuentes con costo × 120/365 da ≈ 4,4 %)
    "comision": 0.002,             # comisión de la ALyC + derechos de mercado sobre el nocional (SUPUESTO)
    "garantia": 0.08,              # garantía inicial de A3 sobre el nocional (SUPUESTO: cargar la real de cada operación)
    "limite_t": {"Soja": 0, "Maíz": 0, "Trigo": 0, "Girasol": 0, "Sorgo": 0, "Cebada": 0},   # exposición abierta tolerada
    "devaluacion_esperada": None,  # TNA esperada de devaluación (REM del BCRA u otra): se compara con la tasa implícita
    "limite_pesos_usd": 0,         # exposición neta en pesos tolerada, en USD
    "mora": {"A": 0.001, "B": 0.013, "C": 0.033, "D": 0.092},   # mismo modelo A–D que la lista y el cotizador
    "lgd": 0.23,
}
LADO = {"V": -1, "C": +1}
TAM_DLR = 1000.0                   # USD por contrato de dólar futuro


# ------------------------------------------------------------------ parámetros
def _con():
    c = N.sqlite("granos")
    c.execute("CREATE TABLE IF NOT EXISTS parametros(clave TEXT PRIMARY KEY, valor TEXT, usuario TEXT, modificado TEXT)")
    c.execute("""CREATE TABLE IF NOT EXISTS coberturas(id INTEGER PRIMARY KEY AUTOINCREMENT, fecha TEXT, simbolo TEXT, lado TEXT,
                 contratos REAL, t_contrato REAL, precio REAL, agente TEXT, cuenta TEXT, garantia REAL, nota TEXT, estado TEXT,
                 fecha_cierre TEXT, precio_cierre REAL, creado TEXT, usuario TEXT, modificado TEXT, borrado INTEGER DEFAULT 0)""")
    return c


def parametros() -> dict:
    p = json.loads(json.dumps(DEFECTO))
    with _con() as c:
        for k, v in c.execute("SELECT clave, valor FROM parametros"):
            try:
                p[k] = json.loads(v)
            except Exception:
                pass
    p["wacc"] = C.WACC_CON_COSTO        # guardar grano se financia en el margen: WACC de las fuentes con costo (09/11/2026)
    return p


def guardar_parametros(cambios: dict, usuario: str) -> dict:
    ahora = dt.datetime.now().isoformat(timespec="seconds")
    with _con() as c:
        for k, v in cambios.items():
            if k not in DEFECTO:
                raise ValueError(f"Parámetro desconocido: {k}")
            c.execute("INSERT OR REPLACE INTO parametros VALUES(?,?,?,?)", (k, json.dumps(v), usuario, ahora))
    N.historial(usuario, "granos", "parametros", json.dumps(cambios, ensure_ascii=False))
    return parametros()


# ------------------------------------------------------------------ registro de coberturas
CAMPOS = ("fecha", "simbolo", "lado", "contratos", "t_contrato", "precio", "agente", "cuenta", "garantia", "nota", "estado",
          "fecha_cierre", "precio_cierre")


def cereal_de_simbolo(s: str) -> str | None:
    for g, p in M.PRODUCTO.items():
        if s.startswith(p + "/") or s.startswith(p.replace(".ROS", ".MIN") + "/"):
            return g
    return "Dólar" if s.startswith("DLR") else None


def _validar(d: dict) -> dict:
    d = {k: d.get(k) for k in CAMPOS if k in d}
    if "simbolo" in d:
        d["simbolo"] = str(d["simbolo"]).strip().upper()
        if not cereal_de_simbolo(d["simbolo"]):
            raise ValueError("Símbolo no reconocido: usá SOJ.ROS/MAY27, MAI.ROS/ABR27, TRI.ROS/DIC26, GIR.ROS/FEB27 o DLR102026.")
    if "lado" in d and d["lado"] not in ("V", "C"):
        raise ValueError("Lado: V (venta) o C (compra).")
    for k in ("contratos", "t_contrato", "precio", "garantia", "precio_cierre"):
        if k not in d:
            continue
        if d[k] in ("", None):
            if k in ("contratos", "precio"):
                raise ValueError(f"Falta {k}.")
            d[k] = None
        else:
            d[k] = float(d[k])
    if d.get("contratos") is not None and d["contratos"] <= 0:
        raise ValueError("La cantidad de contratos tiene que ser positiva.")
    if d.get("estado") not in (None, "abierta", "cerrada"):
        raise ValueError("Estado: abierta o cerrada.")
    return d


def alta(d: dict, usuario: str) -> int:
    d = _validar(d)
    for k in ("fecha", "simbolo", "lado", "contratos", "precio"):
        if d.get(k) in (None, ""):
            raise ValueError(f"Falta {k}.")
    g = cereal_de_simbolo(d["simbolo"])
    if not d.get("t_contrato"):
        d["t_contrato"] = TAM_DLR if g == "Dólar" else M.tamano_contrato(g)["t"]
    d.setdefault("estado", "abierta")
    ahora = dt.datetime.now().isoformat(timespec="seconds")
    with _con() as c:
        cur = c.execute(f"INSERT INTO coberturas({','.join(d)}, creado, usuario, modificado) VALUES({','.join('?' * len(d))},?,?,?)",
                        (*d.values(), ahora, usuario, ahora))
        nid = cur.lastrowid
    N.historial(usuario, "granos", "cobertura_alta", json.dumps(d, ensure_ascii=False), nid)
    return nid


def modificar(cid: int, d: dict, usuario: str, motivo: str = ""):
    d = _validar(d)
    ahora = dt.datetime.now().isoformat(timespec="seconds")
    with _con() as c:
        ant = c.execute("SELECT * FROM coberturas WHERE id=? AND borrado=0", (cid,)).fetchone()
        if not ant:
            raise ValueError("No existe esa operación.")
        if d:
            c.execute(f"UPDATE coberturas SET {', '.join(k + '=?' for k in d)}, modificado=?, usuario=? WHERE id=?", (*d.values(), ahora, usuario, cid))
    N.historial(usuario, "granos", "cobertura_cambio", (motivo + " · " if motivo else "") + json.dumps(d, ensure_ascii=False), cid)


def baja(cid: int, usuario: str, motivo: str = ""):
    with _con() as c:
        c.execute("UPDATE coberturas SET borrado=1, modificado=?, usuario=? WHERE id=?", (dt.datetime.now().isoformat(timespec="seconds"), usuario, cid))
    N.historial(usuario, "granos", "cobertura_baja", motivo, cid)


def lista(incluir_cerradas: bool = True) -> list[dict]:
    with _con() as c:
        cur = c.execute("SELECT * FROM coberturas WHERE borrado=0" + ("" if incluir_cerradas else " AND estado='abierta'") + " ORDER BY fecha DESC, id DESC")
        cols = [x[0] for x in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def mtm(op: dict, hasta: str | None = None) -> dict:
    """Resultado a mercado de una operación: diario (ajuste contra ajuste) y acumulado desde el precio pactado.
    Venta: gana si el futuro baja. Cerrada: el último tramo va al precio de cierre."""
    s = op["simbolo"]
    t = float(op["contratos"]) * float(op["t_contrato"] or 0)
    sg = LADO[op["lado"]]
    fin = op.get("fecha_cierre") if op.get("estado") == "cerrada" and op.get("fecha_cierre") else (hasta or dt.date.today().isoformat())
    ser = [x for x in M.serie(s, op["fecha"]) if x["fecha"] <= fin and x["ajuste"]]
    dias, ant = [], float(op["precio"])
    for x in ser:
        r = sg * t * (x["ajuste"] - ant)
        dias.append({"fecha": x["fecha"], "ajuste": x["ajuste"], "resultado": r})
        ant = x["ajuste"]
    if op.get("estado") == "cerrada" and op.get("precio_cierre") is not None:
        r = sg * t * (float(op["precio_cierre"]) - ant)
        dias.append({"fecha": op.get("fecha_cierre") or fin, "ajuste": float(op["precio_cierre"]), "resultado": r, "cierre": True})
        ant = float(op["precio_cierre"])
    acum = sg * t * (ant - float(op["precio"]))
    return {"t": t, "ultimo": ant, "acumulado": acum, "dias": dias,
            "hoy": sum(x["resultado"] for x in dias if x["fecha"] == M.fecha_ajuste())}


def coberturas_con_mtm(p: dict | None = None) -> dict:
    p = p or parametros()
    ops = lista()
    mes = dt.date.today().strftime("%Y-%m")
    por_dia = defaultdict(float)
    tot = {"acumulado": 0.0, "mes": 0.0, "hoy": 0.0, "garantia": 0.0, "abiertas": 0}
    for o in ops:
        r = mtm(o)
        g = cereal_de_simbolo(o["simbolo"])
        o.update(cereal=g, ym=M.ym(o["simbolo"]), t=r["t"], ultimo=r["ultimo"], resultado=r["acumulado"], resultado_hoy=r["hoy"],
                 resultado_mes=sum(x["resultado"] for x in r["dias"] if x["fecha"][:7] == mes))
        nocional = r["t"] * (r["ultimo"] or o["precio"])
        if g == "Dólar":
            nocional = r["t"]          # en USD
        o["garantia_est"] = o["garantia"] if o.get("garantia") is not None else (nocional * p["garantia"] if o["estado"] == "abierta" else 0.0)
        for x in r["dias"]:
            por_dia[x["fecha"]] += x["resultado"] / (r["ultimo"] if g == "Dólar" and r["ultimo"] else 1)
        if g == "Dólar" and r["ultimo"]:   # el DLR liquida en pesos: resultado en USD al último ajuste
            for k in ("resultado", "resultado_hoy", "resultado_mes"):
                o[k] = o[k] / r["ultimo"]
        tot["acumulado"] += o["resultado"]
        tot["mes"] += o["resultado_mes"]
        tot["hoy"] += o["resultado_hoy"]
        if o["estado"] == "abierta":
            tot["garantia"] += o["garantia_est"] or 0
            tot["abiertas"] += 1
    serie, ac = [], 0.0
    for f in sorted(por_dia):
        ac += por_dia[f]
        serie.append({"fecha": f, "dia": por_dia[f], "acumulado": ac})
    return {"operaciones": ops, "totales": tot, "serie": serie}


def coberturas_por_celda() -> dict:
    """Toneladas cubiertas (con signo) por cereal y mes de la posición, de las operaciones abiertas."""
    out = defaultdict(float)
    for o in lista(False):
        g = cereal_de_simbolo(o["simbolo"])
        if g and g != "Dólar":
            out[(g, M.ym(o["simbolo"]))] += LADO[o["lado"]] * float(o["contratos"]) * float(o["t_contrato"] or 0)
    return out


# ------------------------------------------------------------------ exposición
def _mes_cosecha_de(cereal: str, cosecha: int) -> str:
    """Mes de cosecha de una campaña: 26/27 -> trigo y cebada dic-2026; soja may-2027; maíz abr-2027; girasol feb-2027."""
    a1, a2 = 2000 + cosecha // 100, 2000 + cosecha % 100
    m = M.COSECHA.get(cereal, [5])[0]
    a = a1 if m >= 10 else a2
    return max(f"{a}-{m:02d}", dt.date.today().strftime("%Y-%m"))


def exposicion(F: dict | None = None, p: dict | None = None) -> dict:
    p = p or parametros()
    F = F or P.foto_erp()
    cts = P.contratos(F)
    libro = P.libro_acopio(F, cts)
    cj = P.canje(F, p["gastos_canje"])
    cob = coberturas_por_celda()
    hoy = dt.date.today().strftime("%Y-%m")
    cel = defaultdict(lambda: defaultdict(float))
    ventas_pend = defaultdict(float)
    for c in cts:
        if c["abierto"] and c["cosecha"] >= F["cos0"] and c["t_precio_pend"] > 0:
            cel[(c["cereal"], c["mes"])]["ventas_precio"] -= c["t_precio_pend"]
            ventas_pend[(c["cereal"], c["cosecha"])] += c["t_precio_pend"]
    for l in libro:
        if l["calibracion"]:
            continue
        fisico = l["neto_precio"] + ventas_pend[(l["cereal"], l["cosecha"])]     # con precio, antes de las ventas sin entregar
        mes = hoy if l["cosecha"] <= F["cos0"] else _mes_cosecha_de(l["cereal"], l["cosecha"])
        cel[(l["cereal"], mes)]["fisico_precio"] += fisico
    for f in cj["filas"]:
        if f["t"]:
            cel[(f["cereal"], f["mes"])]["canje"] += f["t"]
            cel[(f["cereal"], f["mes"])]["canje_usd"] += f["usd"]
    for (g, ym_), t in cob.items():
        cel[(g, max(ym_ or hoy, hoy))]["coberturas"] += t
    filas = []
    for (g, ym_), v in cel.items():
        bruta = v["fisico_precio"] + v["ventas_precio"] + v["canje"]
        abierta = bruta + v["coberturas"]
        ref = P.REFERENCIA.get(g, g)
        fut = M.futuro_para(ref, ym_)
        F_ = fut["ajuste"] if fut else None
        filas.append({"cereal": g, "mes": ym_, "fisico_precio": v["fisico_precio"], "ventas_precio": v["ventas_precio"], "canje": v["canje"],
                      "canje_usd": v["canje_usd"], "coberturas": v["coberturas"], "bruta": bruta, "abierta": abierta,
                      "simbolo": fut["simbolo"] if fut else None, "futuro": F_, "valor_bruto_usd": bruta * F_ if F_ else None,
                      "valor_abierto_usd": abierta * F_ if F_ else None, "sens_10": abierta * 10.0, "referencia": ref if ref != g else None})
    filas.sort(key=lambda x: (P.ORDEN.index(x["cereal"]) if x["cereal"] in P.ORDEN else 99, x["mes"]))
    por_cereal = {}
    for x in filas:
        a = por_cereal.setdefault(x["cereal"], defaultdict(float))
        for k in ("fisico_precio", "ventas_precio", "canje", "canje_usd", "coberturas", "bruta", "abierta", "valor_bruto_usd", "valor_abierto_usd", "sens_10"):
            a[k] += x[k] or 0
    for g, a in por_cereal.items():
        larga = sum(max(x["bruta"], 0) for x in filas if x["cereal"] == g)
        corta = sum(-min(x["bruta"], 0) for x in filas if x["cereal"] == g)
        cub = sum(min(abs(x["coberturas"]), abs(x["bruta"])) for x in filas if x["cereal"] == g and x["bruta"] * x["coberturas"] < 0)
        a["pct_cubierto"] = cub / (larga + corta) if larga + corta else None
        a["abierta_abs_usd"] = sum(abs(x["valor_abierto_usd"] or 0) for x in filas if x["cereal"] == g)
    # resultado latente de las ventas con precio sin entregar contra el futuro de su mes
    latente = 0.0
    for c in cts:
        if c["abierto"] and c["t_precio_pend"] > 0 and c["precio_usd"]:
            fut = M.futuro_para(P.REFERENCIA.get(c["cereal"], c["cereal"]), c["mes"])
            if fut:
                c["futuro"] = fut["ajuste"]
                c["latente_usd"] = (c["precio_usd"] - fut["ajuste"]) * c["t_precio_pend"]
                latente += c["latente_usd"]
    return {"filas": filas, "por_cereal": {g: dict(a) for g, a in por_cereal.items()}, "contratos": cts, "libro": libro, "canje": cj,
            "latente_ventas_usd": latente, "leido": F.get("leido"), "aviso": F.get("aviso"), "cos0": F["cos0"]}


# ------------------------------------------------------------------ propuesta
def mes_campana(cereal: str, mes: str) -> str:
    """Mes de la posición de cosecha a la que pertenece un mes de entrega: la primera cosecha del cereal que empiece a
    partir de dos meses antes (lo que se entrega hasta dos meses después de la cosecha es de esa cosecha)."""
    a, m = int(mes[:4]), int(mes[5:7])
    a0, m0 = (a, m - 2) if m > 2 else (a - 1, m + 10)
    cand = []
    for mc in M.COSECHA.get(cereal, [5]):
        for aa in (a0, a0 + 1, a0 + 2):
            if (aa, mc) >= (a0, m0):
                cand.append((aa, mc))
    aa, mc = min(cand)
    return f"{aa}-{mc:02d}"


def propuesta(E: dict, p: dict | None = None, agrupar: str = "campaña") -> dict:
    """Contratos a vender o comprar por cereal y posición de A3 para que la exposición abierta quede en cero (o en el límite).
    Cada mes de entrega se lleva al futuro que le corresponde (el de ese mes o el siguiente que cotice; lo disponible, a la
    posición más cercana con interés abierto) y se netea por símbolo antes de operar."""
    p = p or parametros()
    hoy = dt.date.today()
    grupos = {}
    for x in E["filas"]:
        g = x["cereal"]
        ref = P.REFERENCIA.get(g, g)
        mes = x["mes"]
        if agrupar == "campaña" and mes > hoy.strftime("%Y-%m"):
            mes = mes_campana(ref, mes)
        fut = M.futuro_para(ref, mes) if ref in M.PRODUCTO else None
        if fut and fut.get("disponible"):
            fut = M.cercana(ref)
        k = (g, fut["simbolo"] if fut and g in M.PRODUCTO else None)
        a = grupos.setdefault(k, {"cereal": g, "simbolo": k[1], "futuro": fut["ajuste"] if fut else None, "abierta": 0.0, "meses": []})
        a["abierta"] += x["abierta"]
        a["meses"].append(x["mes"])
    filas = []
    for (g, sim), a in grupos.items():
        lim = float((p.get("limite_t") or {}).get(g, 0) or 0)
        exceso = abs(a["abierta"]) - lim
        base = {"cereal": g, "meses": sorted(set(a["meses"])), "abierta": a["abierta"], "lado": "V" if a["abierta"] > 0 else "C",
                "simbolo": sim, "contratos": 0}
        if exceso <= 0.5:
            continue
        if not sim:
            filas.append({**base, "nota": "Sin futuro líquido en A3: cubrir con venta forward a un exportador (contrato con precio)."})
            continue
        tam = M.tamano_contrato(g)["t"]
        n = int(math.floor(exceso / tam + 0.5))
        if n == 0:
            filas.append({**base, "nota": f"Menos de medio contrato ({tam:,.0f} t): no se cubre."})
            continue
        lado = base["lado"]
        t = n * tam
        nocional = t * a["futuro"]
        venc = M.vencimiento(sim) or hoy
        dias = max((venc - hoy).days, 0)
        gar = nocional * p["garantia"]
        costo = nocional * p["comision"] + gar * C.WACC_CON_COSTO * dias / 365
        queda = a["abierta"] + (-t if lado == "V" else t)
        ia = next((f.get("interes_abierto") for f in M.curva(g) if f["simbolo"] == sim), None)
        filas.append({**base, "contratos": n, "t": t, "futuro": a["futuro"], "nocional": nocional, "garantia": gar, "dias": dias,
                      "costo": costo, "costo_t": costo / t, "queda": queda, "interes_abierto": ia,
                      "nota": ("Vender" if lado == "V" else "Comprar") + f" {n} contrato{'s' if n > 1 else ''} de {sim} ({t:,.0f} t) para llevar "
                              f"la exposición de {a['abierta']:,.0f} t a {queda:,.0f} t."
                              + (f" Poco interés abierto ({ia:,.0f} contratos): operar con orden límite o forward." if ia is not None and ia < 5 * n else "")})
    filas.sort(key=lambda f: (P.ORDEN.index(f["cereal"]) if f["cereal"] in P.ORDEN else 99, M.vencimiento(f["simbolo"]) or hoy if f["simbolo"] else hoy))
    tot = {"contratos": sum(f["contratos"] for f in filas), "costo": sum(f.get("costo") or 0 for f in filas),
           "garantia": sum(f.get("garantia") or 0 for f in filas),
           "vender": sum(f["contratos"] for f in filas if f["lado"] == "V"), "comprar": sum(f["contratos"] for f in filas if f["lado"] == "C")}
    linea = "; ".join(f"{'vender' if f['lado'] == 'V' else 'comprar'} {f['contratos']} {f['simbolo']}" for f in filas if f["contratos"])
    tot["linea"] = (linea + f" (costo estimado {tot['costo'] / 1e3:,.1f} mil USD)") if linea else "Exposición dentro de los límites: no hace falta operar."
    return {"filas": filas, "totales": tot, "agrupar": agrupar}


def carry(p: dict | None = None) -> list[dict]:
    """¿Conviene guardar? Carry de cada posición contra el disponible frente a WACC × días/365 + almacenaje."""
    p = p or parametros()
    hoy = dt.date.today()
    out = []
    for g in M.PRODUCTO:
        cv = M.curva(g)
        dis = next((f for f in cv if f["disponible"]), None)
        if not dis:
            continue
        for f in cv:
            if not f["ym"] or f["ym"] <= hoy.strftime("%Y-%m"):
                continue
            d = (M.vencimiento(f["simbolo"]) - hoy).days
            c_ = f["ajuste"] / dis["ajuste"] - 1
            valla = C.WACC_CON_COSTO * d / 365 + p["almacenaje"]
            out.append({"cereal": g, "simbolo": f["simbolo"], "dias": d, "disponible": dis["ajuste"], "futuro": f["ajuste"], "carry": c_,
                        "valla": valla, "conviene": c_ > valla, "margen_usd_t": f["ajuste"] - dis["ajuste"] * (1 + valla)})
    return out


# ------------------------------------------------------------------ dólar
def dolar(F: dict | None = None, p: dict | None = None) -> dict:
    p = p or parametros()
    d = M.dolar()
    F = F or P.foto_erp()
    pe = P.pesos(F, P.contratos(F))
    cob_usd = sum(LADO[o["lado"]] * o["contratos"] * (o["t_contrato"] or TAM_DLR) for o in lista(False) if str(o["simbolo"]).startswith("DLR"))
    neto_usd = pe["neto_usd"]                 # activos netos en pesos de granos (pierden si sube el dólar)
    abierto = neto_usd - cob_usd               # una compra de DLR cubre un activo en pesos
    curva = d["curva"]
    cerca = next((x for x in curva if x["dias"] >= 20), curva[0] if curva else None)
    prop = None
    if cerca and abs(abierto) > (p.get("limite_pesos_usd") or 0) + TAM_DLR / 2:
        n = int(math.floor((abs(abierto) - (p.get("limite_pesos_usd") or 0)) / TAM_DLR + 0.5))
        lado = "C" if abierto > 0 else "V"
        costo = n * TAM_DLR * (cerca["deval_acum"] or 0) * (1 if lado == "C" else -1)
        prop = {"lado": lado, "contratos": n, "simbolo": cerca["simbolo"], "precio": cerca["ajuste"], "tna": cerca["tna"],
                "costo_usd": costo, "nota": f"{'Comprar' if lado == 'C' else 'Vender'} {n} {cerca['simbolo']} (USD {n * TAM_DLR:,.0f}) "
                f"para cubrir los pesos netos de granos; cuesta la devaluación implícita ({(cerca['deval_acum'] or 0):.1%} a {cerca['dias']} días)."}
    comp = None
    if p.get("devaluacion_esperada") is not None and cerca and cerca.get("tna") is not None:
        de = float(p["devaluacion_esperada"])
        comp = {"tna_implicita": cerca["tna"], "devaluacion_esperada": de, "conviene_cubrir": de > cerca["tna"],
                "texto": ("La devaluación esperada supera a la tasa implícita: cubrir con DLR es barato." if de > cerca["tna"]
                          else "La tasa implícita supera la devaluación esperada: cubrirse cuesta más de lo que se espera perder; "
                               "cubrir sólo el residuo que exceda el límite.")}
    return {**d, "pesos": pe, "cobertura_usd": cob_usd, "abierto_usd": abierto, "propuesta": prop, "comparacion": comp}


# ------------------------------------------------------------------ resumen para Dirección y el cierre
def resumen() -> dict:
    p = parametros()
    out = {"modulo": "granos", "fecha_ajuste": M.fecha_ajuste(), "precios": {}, "avisos": []}
    for g in ("Soja", "Maíz", "Trigo"):
        c, k = M.cercana(g), M.posicion_cosecha(g)
        out["precios"][g] = {"cercana": {"simbolo": c["simbolo"], "usd_t": c["ajuste"]} if c else None,
                             "cosecha": {"simbolo": k["simbolo"], "usd_t": k["ajuste"]} if k else None}
    try:
        E = exposicion(p=p)
    except Exception as e:
        out["avisos"].append(f"Posiciones del ERP no disponibles: {e}")
        cm = coberturas_con_mtm(p)
        out["coberturas"] = {"resultado_mes_usd": cm["totales"]["mes"], "resultado_acumulado_usd": cm["totales"]["acumulado"]}
        return out
    if E.get("aviso"):
        out["avisos"].append(E["aviso"])
    pc = E["por_cereal"]
    comp = defaultdict(float)
    for c in E["contratos"]:
        if c["abierto"]:
            comp[c["cereal"]] += c["t_pendientes"]
    cj = defaultdict(float)
    for f in E["canje"]["filas"]:
        cj[f["cereal"]] += f["t"] or 0
    out["toneladas_comprometidas"] = {g: round(v, 1) for g, v in comp.items()}
    out["canje_esperado_t"] = {g: round(v, 1) for g, v in cj.items()}
    out["canje_esperado_usd"] = sum(c["canje_usd"] for c in E["canje"]["clientes"])
    out["exposicion_abierta_usd"] = sum(a["valor_abierto_usd"] for a in pc.values())
    out["exposicion_abierta_abs_usd"] = sum(a["abierta_abs_usd"] for a in pc.values())
    out["exposicion_por_cereal"] = {g: {"t": a["abierta"], "usd": a["valor_abierto_usd"], "pct_cubierto": a["pct_cubierto"]} for g, a in pc.items()}
    bruta = sum(abs(x["bruta"]) for x in E["filas"])
    cub = sum(min(abs(x["coberturas"]), abs(x["bruta"])) for x in E["filas"] if x["bruta"] * x["coberturas"] < 0)
    out["pct_cubierto"] = cub / bruta if bruta else None
    out["sensibilidad_10usd"] = sum(a["sens_10"] for a in pc.values())
    cm = coberturas_con_mtm(p)
    out["coberturas"] = {"resultado_mes_usd": cm["totales"]["mes"], "resultado_acumulado_usd": cm["totales"]["acumulado"],
                         "abiertas": cm["totales"]["abiertas"], "garantia_usd": cm["totales"]["garantia"]}
    out["propuesta"] = propuesta(E, p)["totales"]["linea"]
    out["propuesta_detalle"] = propuesta(E, p)["totales"]
    out["leido"] = E["leido"]
    return out
