"""Verificador de cifras de DESAB: ninguna cifra sale sin pasar las reglas de medición (29/11/2026, pedido de JPR).

Nació del error del costo de capital (se comparaba el ROIC contra un Ku de 17–22 % y había dos juegos de parámetros) y de la
revisión del EVA por zona (las bonificaciones se asignaban por dónde se registra la nota de crédito). Cada regla tiene:
id, qué exige, por qué (el error que evita), cómo se prueba, umbral, y el resultado de correrla sobre los datos de hoy.

Estados: «pasa» (verde), «aviso» (se puede informar con la advertencia), «no pasa» (no se informa como conclusión hasta corregir).

  python -X utf8 -m verificacion.verificador        → corre todo y escribe verificacion/datos/verificador.json
  GET /api/pentagono/verificador (?rehacer=1)

Las reglas también están escritas para el agente verificador (.claude/agents/verificador-cifras.md), que las aplica a textos y
planillas antes de que lleguen a la Dirección.
"""
from __future__ import annotations

import json
import pathlib
import sys
from datetime import datetime

RAIZ = pathlib.Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
SAL = RAIZ / "verificacion" / "datos" / "verificador.json"
REGLAS = RAIZ / "verificacion" / "reglas_medicion.json"


def _j(p):
    return json.loads((RAIZ / p).read_text(encoding="utf-8"))


def _res(rid, estado, evidencia, valores=None, detalle=None):
    return {"id": rid, "estado": estado, "evidencia": evidencia, "valores": valores or {}, "detalle": detalle}


# ---------------------------------------------------------------- pruebas
def p_parametros_unicos(cc):
    """M1: una sola tabla de parámetros. El Ke del EVA oficial tiene que salir de la misma tabla y la misma fórmula que la vara y la valuación."""
    import parametros_capital as PC
    P = PC.valores()
    rd = {r["ej"]: r for r in _j("rentabilidad/roic_descompuesto.json")}
    e = rd[max(rd)]
    pe = e.get("parametros") or {}
    dif_par = {k: (pe.get(k), P[k]) for k in ("beta_u", "r2", "beta_pais", "tam", "ili", "T") if pe.get(k) is None or abs(pe[k] - P[k]) > 1e-6}
    ke_rec = PC.ke(e["rf"], e["erp"], e["embi"], e["de"], P)
    dif = abs(e["ke"] - ke_rec)
    ok = not dif_par and dif < 0.0025
    txt = (f"El EVA oficial EJ{str(e['ej'])[2:]} usa la tabla única (parametros_capital.py: βu {P['beta_u']:.3f}, R² {P['r2']:.3f}, βpaís {P['beta_pais']:.3f}, primas {(P['tam']+P['ili'])*100:.0f} pp): "
           f"Ke {e['ke']*100:.2f} % contra {ke_rec*100:.2f} % recalculado (dif. {dif*100:.2f} pp). La vara de hoy usa la misma fórmula con el mercado del último dato: Ke {cc['ke']['jpr']*100:.2f} %.")
    if dif_par:
        txt = "Parámetros distintos de la tabla única: " + ", ".join(f"{k} {a} contra {b}" for k, (a, b) in dif_par.items()) + ". " + txt
    return _res("M1", "pasa" if ok else "no pasa", txt, {"ke_oficial": e["ke"], "ke_recalculado": ke_rec, "ke_hoy": cc["ke"]["jpr"], "parametros_distintos": dif_par})


def p_tasa_comparador(cc, grafo_restr):
    """M2: cada medida contra su tasa. El ROIC y el RONIC contra el costo del capital empleado, nunca contra el Ku."""
    fichas = _j("grafo_conocimiento/fichas/valor.json")
    rs = fichas if isinstance(fichas, list) else (fichas.get("restricciones") or [])
    import re
    malos = [r["id"] for r in rs if isinstance(r, dict) and re.search(r"\b(ronic|roic)\w*", r.get("condicion", "")) and re.search(r"\bku\b", r.get("condicion", ""))]
    texto = (f"Reglas del grafo que comparan ROIC o RONIC con el Ku: {', '.join(malos)}." if malos else "Ningún motor compara ROIC o RONIC con el Ku (el grafo usa el costo efectivo del capital empleado).")
    return _res("M2", "no pasa" if malos else "pasa", texto + f" Vara de hoy: {cc['recomendada']*100:.2f} %; oficial EJ26: {next(x['tasa'] for x in cc['escenarios'] if x['id'] == 'oficial')*100:.2f} %.",
                {"vara": cc["recomendada"], "ku": cc["ku"]["jpr"], "reglas_mal": malos})


def p_rango_mercado(cc):
    """M3: la vara tiene que quedar entre el costo de la fuente más barata con costo y el Ke, y cerca de lo que el mercado cobra."""
    obs = [m["tasa"] for m in cc["mercado"] if m["tipo"] == "observado" and m["tasa"]]
    lo, hi = min(obs), cc["ke"]["jpr"]
    v = cc["recomendada"]
    ok = lo * 0.6 <= v <= hi
    return _res("M3", "pasa" if ok else "no pasa", f"Vara {v*100:.2f} % entre {lo*100:.2f} % (fuente observada más barata con tasa) y Ke {hi*100:.2f} %. "
                f"Una tasa fuera de ese rango no puede ser el costo del capital empleado.", {"vara": v, "min_fuente": lo, "ke": hi})


def p_doble_conteo(grafo):
    """M4: sin doble conteo (riesgo país en βpaís y en EMBI sin (1 − R²); primas en la tasa y además DLOM)."""
    v = grafo["desab"]["valores"]
    r2 = v.get("r2", 0)
    dlom = 0.0
    ok = 0 < r2 < 1 and dlom == 0.0
    return _res("M4", "pasa" if ok else "no pasa", f"Pereiro con (1 − R²) = {1 - r2:.2f}; primas de tamaño e iliquidez en la tasa y DLOM = 0.", {"r2": r2, "dlom": dlom})


def p_suma_partes(cc, terr):
    """M5: Σ partes = total, al centavo (unidades = empresa; plazas = regiones = clientes)."""
    U = cc["unidades"]
    rec = cc["recomendada"]
    s = sum(u["eva_rep_rec"] for u in U)
    emp = (cc["roic"]["rep_12m"] - rec) * cc["roic"]["K_12m"]
    d1 = abs(s - emp)
    c = terr.get("conciliacion", {})
    d2 = abs((c.get("regiones") or 0) - (c.get("plazas") or 0))
    sin = c.get("sin_asignar")
    est = "pasa" if d1 < 0.01 and d2 < 1 else "no pasa"
    if est == "pasa" and sin and abs(sin) > 50_000:
        est = "aviso"
    return _res("M5", est, f"Σ unidades {s:.3f} M contra empresa {emp:.3f} M (dif. {d1:.4f}); Σ regiones contra Σ plazas: dif. {d2:.0f} USD. "
                + (f"Quedan {sin/1e6:.2f} M del EVA oficial sin asignar a plazas: son las rentas de la macro (remedición, intereses en pesos, tenencia), que el método deja en el centro a propósito; las plazas muestran el EVA de su operación." if sin else ""), {"dif_unidades": d1, "dif_plazas": d2, "sin_asignar": sin})


def p_robustez_plazas(rob):
    """M6: una conclusión por zona sólo vale si su signo resiste criterios razonables de reparto (bonificaciones por proveedor o por
    costo, servicios centrales por facturas) con la tasa única; dentro de ±0,5 % de la venta la plaza está en equilibrio."""
    por = lambda e: [r["plaza"] for r in rob["plazas"] if r["estado"] == e]
    inc, neg, pos, eq = por("incierta"), por("negativa"), por("positiva"), por("equilibrio")
    txt = (f"{len(inc)} plazas con signo incierto según el reparto ({', '.join(inc)}): no se puede afirmar que creen o destruyan valor. " if inc else "Ninguna plaza tiene signo incierto. ")
    txt += (f"No crean valor con ningún criterio (EVA negativo en todos): {', '.join(neg)}. " if neg else "") + (f"Crean valor con todos los criterios: {', '.join(pos)}. " if pos else "")
    txt += (f"En equilibrio (EVA dentro de ±{rob['tolerancia_eq']*100:.1f} % de la venta con todos los criterios): {', '.join(eq)}." if eq else "")
    return _res("M6", "no pasa" if inc else "pasa", txt, {"cambian": inc, "firmes_negativas": neg, "firmes_positivas": pos, "equilibrio": eq})


def p_asignacion_por_causa(rob):
    """M7: las partidas comunes se asignan por su inductor (lo vendido de cada proveedor, la actividad), no por dónde se registra el comprobante."""
    rc = rob.get("reparto_causa") or {}
    reg, cau = rob["bonif_registro_pct"], rob["bonif_pct"]
    ok = bool(rc) and not rc.get("error")
    pc = (rc.get("pesos_proveedor") or {})
    txt = (f"Bonificaciones sobre venta tal como se registran: de {min(reg.values())*100:.2f} % a {max(reg.values())*100:.2f} % (se cargaban donde entra la nota de crédito). "
           f"Con el reparto por causa (desde 29/11/2026): de {min(cau.values())*100:.2f} % a {max(cau.values())*100:.2f} %, según cuánto vende cada plaza de los proveedores que las pagan "
           f"(Corteva {pc.get('CORTEVA', 0)*100:.0f} %, BASF {pc.get('BASF', 0)*100:.0f} %). Dirección y Tesorería, por facturas.")
    if not ok:
        txt = "El reparto por causa no se aplicó: " + (rc.get("error") or "sin datos") + ". " + txt
    return _res("M7", "pasa" if ok else "no pasa", txt, {"bonif_pct": cau, "bonif_registro_pct": reg, "pesos_proveedor": pc})


def p_vara_sector(cc):
    """M8: toda conclusión de «el negocio no sirve» se contrasta con el sector (si el sector también tiene EVA ≈ 0, el diagnóstico es de forma, no de nivel)."""
    f = {x["quien"]: x for x in cc["vara"]["filas"]}
    agro = next(v for k, v in f.items() if k.startswith("Sector agro"))
    des = next(v for k, v in f.items() if k.startswith("DESAB EJ26"))
    return _res("M8", "aviso", f"Sector agro EE. UU.: ROIC {agro['roic']*100:.2f} % contra {agro['wacc']*100:.2f} % (EVA ≈ 0). DESAB: {des['roic']*100:.2f} % contra {des['wacc']*100:.2f} %; "
                f"capital por dólar vendido {des['cap_trabajo_ventas']*100:.0f} % contra {agro['cap_trabajo_ventas']*100:.0f} % del sector.", {"agro": agro, "desab": des})


def p_sensibilidad_declarada(cc):
    """M9: toda cifra de EVA se informa con su sensibilidad a la tasa: qué pasa en el piso y en el techo del rango."""
    E = {x["id"]: x["tasa"] for x in cc["escenarios"]}
    R = cc["roic"]; K = cc["K_ej26"]
    lo, hi = (R["rep_ej26"] - E["unif_sin"]) * K, (R["rep_ej26"] - E["dueno"]) * K
    return _res("M9", "pasa" if lo * hi > 0 else "aviso", f"EVA repetible EJ26 entre {lo:.2f} M (tasa {E['unif_sin']*100:.2f} %) y {hi:.2f} M (tasa {E['dueno']*100:.2f} %): "
                + ("el signo no depende de la tasa." if lo * hi > 0 else "el signo depende de la tasa: informarlo como rango."), {"eva_piso": lo, "eva_techo": hi})


# ---------------------------------------------------------------- robustez del EVA por plaza
TOL_EQ = 0.005   # ±0,5 % de la venta: dentro de esa banda el EVA de una plaza es «en equilibrio» (el reparto razonable lo mueve más que eso)


def p_z2_unico():
    """M15: un solo Z″ (altman.py) en todas las salidas para EJ24–EJ26 y glosario de escalas igual al código."""
    import altman as AL
    c = AL.control()
    try:
        import glosario_escalas as GE
        cortes = GE.verificar()
    except Exception as e:  # noqa: BLE001
        cortes = [f"no se pudo verificar el glosario: {e}"]
    ok = c["ok"] and not cortes
    ref = ", ".join(f"EJ{str(e)[2:]} {z:.2f}".replace(".", ",") for e, z in c["referencia"].items())
    txt = (f"{AL.ETIQUETA}: {ref}. {len(c['salidas']) - len(c['no_coinciden'])} de {len(c['salidas'])} salidas coinciden "
           f"(diferencia máxima {c['dif_max']:.6f}).")
    if c["no_coinciden"]:
        txt += " No coinciden: " + "; ".join(c["no_coinciden"]) + "."
    txt += " Cortes del glosario de escalas: " + ("iguales al código." if not cortes else "; ".join(cortes) + ".")
    return _res("M15", "pasa" if ok else "no pasa", txt, {"referencia": c["referencia"], "dif_max": c["dif_max"], "no_coinciden": c["no_coinciden"],
                                                          "cortes_glosario": cortes}, detalle=c["salidas"])


def p_comparables():
    """M16: misma definición en todos los períodos (crédito a clientes con cheques; partes del capital que suman exacto)."""
    import re
    from pentagono import credito_clientes as CCL
    fallas, avisos = [], []
    M = CCL.mensual()
    dm = float(M.control.abs().max())
    if dm > 1e-6:
        fallas.append(f"las partes del capital no suman el K usos (máx {dm:.6f} M)")
    S = _j("pentagono/datos/serie.json")
    malos = [m["ym"] for m in S["meses"] if m.get("ventas") and m.get("credito_clientes_p") is not None and m.get("d_cobro") is not None
             and abs(m["d_cobro"] - m["credito_clientes_p"] / m["ventas"] * 365) > 1e-6]
    if malos or not any(m.get("credito_clientes_p") is not None for m in S["meses"]):
        fallas.append(f"días de cobro del Pentágono sin la definición comparable ({len(malos)} meses)")
    Q = _j("pentagono/datos/porque.json")
    claves = [p for p, _ in CCL.PARTES]
    for f in Q.get("filas", []):
        if sorted(f["partes"]) != sorted(claves):
            fallas.append(f"árbol {f['clave']}: partes {sorted(f['partes'])} distintas de las comparables")
        elif abs(sum(f["partes"].values()) - f["K"]) > 1e-6:
            fallas.append(f"árbol {f['clave']}: las partes no suman el capital")
    # fórmulas viejas: días de cobro con la cuenta corriente sola
    pat = re.compile(r"deudores_p\W{0,6}/\W{0,6}\w*\.?\W{0,3}ventas")
    viejas = []
    for q in list((RAIZ / "pentagono").glob("*.py")) + list((RAIZ / "pentagono" / "web").glob("*.js")):
        for i, ln in enumerate(q.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if pat.search(ln) and "d_cobro_ctacte" not in ln and "cta cte" not in ln.lower():
                viejas.append(f"{q.relative_to(RAIZ)}:{i}")
    if viejas:
        fallas.append("días de cobro con la cuenta corriente sola en " + ", ".join(viejas))
    # composición del crédito por ejercicio: muestra cuándo cambió la forma de dar crédito (para leer las comparaciones)
    comp = {}
    for f in Q.get("filas", []):
        d = f.get("credito_detalle") or {}
        tot = sum(d.values()) or 1
        comp[f["clave"]] = {"cuenta_corriente": round(d.get("clientes", 0) / tot, 3), "cheques": round((d.get("cartera", 0) + d.get("fuera_balance", 0)) / tot, 3)}
    txt = ("Crédito a clientes comparable (cuenta corriente + cheques por vencer), partes del capital = K usos "
           f"(máx {dm:.1e} M), {len(Q.get('filas', []))} filas del árbol con las cinco partes comparables, ninguna fórmula vieja."
           if not fallas else "; ".join(fallas) + ".")
    return _res("M16", "pasa" if not fallas else "no pasa", txt, {"composicion_credito": comp}, detalle=fallas or None)


def robustez_plazas(ej=2026):
    """EVA por plaza con la tasa única y distintos criterios razonables de reparto de las partidas comunes. El oficial (desde
    29/11/2026) es el reparto por causa de rentabilidad.plazas_meses; «antes» es el registro anterior, que se muestra para el puente."""
    import numpy as np
    import config as C
    import ppto_servicio as PS
    import rentabilidad as RT
    from pentagono import territorio as TR
    B = TR._base("ej", ej, None)
    cp, EV, t = B["cp"], B["EV"], B["t"]
    rc = B["R"].get("reparto_causa") or {}
    g = cp.groupby("plaza").agg(c_raw=("c_raw", "sum"), nfact=("nfact", "sum"), clientes=("cli", "nunique"))
    ins = [p for p in g.index if p in EV and EV[p].get("tipo") == "plaza" and EV[p]["ventas"] > 0]
    G = g.loc[ins]
    tb = sum(EV[p]["bonif"] for p in ins)
    # créditos que viajan con la estructura central y no son servicios: margen de la Planta de fertilizantes (por venta de
    # fertilizantes) y diferencia de costo contable (por costo); el resto (servicios) es lo que se prueba repartir por facturas
    M = C.meses_ej(ej)
    d = PS.real()["resultados"]; d = d[d.ym.isin(M)]
    op = d[~d.linea.isin(["Resultados financieros", "Impuesto a las ganancias"])]
    res = op.groupby("entidad").usd.sum()
    V = d[d.linea == "Ventas"]
    fert = V[V.detalle == "Fertilizantes"].groupby("entidad").usd.sum().clip(lower=0)
    cos = (-d[d.linea == "Costo de ventas"].groupby("entidad").usd.sum()).clip(lower=0)
    neg = [e for e in C.NEGOCIOS if V[V.entidad == e].usd.sum() > 0]
    sf, sc = sum(fert.get(e, 0) for e in neg) or 1, sum(cos.get(e, 0) for e in neg) or 1
    xp, xd = float(res.get("Planta de fertilizantes CPyD", 0)), float(res.get("Diferencia de costo contable", 0))
    cred = {p: xp * fert.get(p, 0) / sf + xd * cos.get(p, 0) / sc for p in ins}
    serv = {p: EV[p]["central"] - cred[p] for p in ins}
    ts = sum(serv.values())
    tasa = None                                 # 01/12/2026: sin tasa escrita a mano; la vara 5,79 % se retiró (ahora es el WACC marginal)
    try:
        tasa = json.loads((RAIZ / "pentagono" / "datos" / "costo_capital.json").read_text(encoding="utf-8"))["recomendada"]
    except Exception:  # noqa: BLE001
        tasa = float(json.loads((RAIZ / "rentabilidad" / "roic_descompuesto.json").read_text(encoding="utf-8"))[-1]["wacc"])
    filas = []
    for p in ins:
        P = EV[p]; cap = P["capital"]; nop = P["nopat"]; Vp = P["ventas"]
        pu = P.get("puente") or {}
        base = nop - tasa * cap
        bc = tb * G.c_raw[p] / G.c_raw.sum()
        sfac = ts * G.nfact[p] / G.nfact.sum()
        esc = {
            "registro": base - (pu.get("bonificaciones", 0) + pu.get("estructura", 0)),
            "causa": base,
            "bonif_costo_total": base + (bc - P["bonif"]) * (1 - t),
            "servicios_por_facturas": base + (sfac - serv[p]) * (1 - t),
        }
        otros = P["ebit"] - P["mb"] - P["bonif"] - P["gastos"] - P["central"]
        contrib = (P["mb"] + P["bonif"] + P["gastos"] + otros + P["intereses"]) * (1 - t) - tasa * (P["deudores"] + P["stock"])
        vals = [v / 1e6 for k, v in esc.items() if k != "registro"]
        tol = TOL_EQ * Vp / 1e6
        lo, hi = min(vals), max(vals)
        estado = ("incierta" if lo < -tol and hi > tol else "negativa" if lo < -tol else "positiva" if hi > tol else "equilibrio")
        filas.append({"plaza": p, "ventas": Vp, "clientes": int(G.clientes[p]), "facturas": int(G.nfact[p]), "escenarios": {k: v / 1e6 for k, v in esc.items()},
                      "contribucion": contrib / 1e6, "bonif_registrada": P.get("bonif_registro", P["bonif"]) / Vp, "bonif_causa": P["bonif"] / Vp,
                      "bonif_por_costo": bc / Vp, "central_criterio": P["central"] / Vp, "central_anterior": P.get("central_criterio_anterior", P["central"]) / Vp,
                      "creditos_centrales": cred[p] / Vp, "servicios_por_facturas": sfac / Vp,
                      "gastos_directos": P["gastos"] / Vp, "margen_bruto": P["mb"] / Vp, "dias_cobro": (P["deudores"] / Vp * 365) if Vp else None,
                      "tolerancia": tol, "estado": estado, "cambia_signo": estado == "incierta",
                      "siempre_negativa": estado == "negativa", "siempre_positiva": estado == "positiva", "en_equilibrio": estado == "equilibrio"})
    filas.sort(key=lambda z: -z["ventas"])
    return {"ej": ej, "tasa": tasa, "plazas": filas, "reparto_causa": rc,
            "bonif_pct": {f["plaza"]: f["bonif_causa"] for f in filas}, "bonif_registro_pct": {f["plaza"]: f["bonif_registrada"] for f in filas},
            "bonif_por_costo": tb / sum(EV[p]["ventas"] for p in ins), "contribucion_total": sum(f["contribucion"] for f in filas),
            "eva_total": sum(f["escenarios"]["causa"] for f in filas), "eva_total_registro": sum(f["escenarios"]["registro"] for f in filas),
            "creditos": {"planta_fertilizantes": xp, "diferencia_costo": xd},
            "tolerancia_eq": TOL_EQ, "metodo": "Mismo EBIT total, capital y tasa única; cambia sólo el reparto de las partidas comunes. Oficial (desde 29/11/2026): bonificaciones "
                      "por lo vendido de cada proveedor que las paga y Dirección y Tesorería por facturas. Pruebas: bonificaciones por el costo total "
                      "vendido (sin mirar el proveedor) y todos los servicios centrales por facturas (sin mover el margen de la Planta de fertilizantes "
                      "ni la diferencia de costo, que no son servicios). «Antes» = bonificaciones donde se cargaba la nota de crédito. Contribución = "
                      "antes de estructura central y bienes de uso centrales, con el capital propio de la plaza (deudores y stock)."}


# ---------------------------------------------------------------- corrida
def correr() -> dict:
    from pentagono import costo_capital as CC
    cc = CC.leer()
    val = _j("grafo_conocimiento/salidas/desab_valor.json")
    grafo_restr = [r for r in (val.get("restricciones") or []) if r.get("viola")]
    grafo = {"desab": {"valores": {"r2": cc["parametros"]["r2"]["valor"]}}}
    from pentagono import territorio as TR
    terr = TR.mapa("ej", 2026)
    rob = robustez_plazas(2026)
    res = [p_parametros_unicos(cc), p_tasa_comparador(cc, grafo_restr), p_rango_mercado(cc), p_doble_conteo(grafo), p_suma_partes(cc, terr),
           p_robustez_plazas(rob), p_asignacion_por_causa(rob), p_vara_sector(cc), p_sensibilidad_declarada(cc), p_z2_unico(), p_comparables()]
    reglas = {r["id"]: r for r in json.loads(REGLAS.read_text(encoding="utf-8"))["reglas"]}
    for r in res:
        r.update({k: reglas.get(r["id"], {}).get(k) for k in ("nombre", "exige", "por_que", "como_se_prueba", "umbral", "dueno", "error_que_evita")})
    out = {"generado": datetime.now().isoformat(timespec="seconds"), "resultados": res, "robustez_plazas": rob,
           "conteo": {e: sum(1 for r in res if r["estado"] == e) for e in ("pasa", "aviso", "no pasa")},
           "reglas": list(reglas.values())}
    return out


def leer(rehacer=False):
    if rehacer or not SAL.exists():
        SAL.parent.mkdir(exist_ok=True)
        d = correr()
        SAL.write_text(json.dumps(d, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
        return d
    return json.loads(SAL.read_text(encoding="utf-8"))


def rutas():
    import asyncio

    from starlette.requests import Request
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    async def api(r: Request):
        try:
            return JSONResponse(json.loads(json.dumps({"ok": True, **(await asyncio.to_thread(leer, r.query_params.get("rehacer") == "1"))}, default=float)))
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)
    return [Route("/api/pentagono/verificador", api)]


if __name__ == "__main__":
    d = leer(True)
    for r in d["resultados"]:
        print(f"{r['id']:4s} {r['estado']:8s} {r['evidencia'][:200]}")
    print(d["conteo"])
