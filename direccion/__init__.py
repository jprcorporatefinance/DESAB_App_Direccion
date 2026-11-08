"""Resumen para la Dirección: una pantalla clara, didáctica y consistente con el resto de la plataforma.

GET /api/direccion?version=   arma: titular del mes, números clave con semáforo, tres mensajes (lo mejor, lo peor, el riesgo),
decisiones pendientes, y los datos de cinco gráficos simples. Todo sale de los mismos cálculos que usan los otros módulos
(reporting, control del presupuesto, tesorería, bancos y granos): no hay cifras propias.
"""
from __future__ import annotations

import numpy as np
from starlette.concurrency import run_in_threadpool
from starlette.routing import Route

import config as C
import nucleo as N
import ppto_servicio as PS
import reporting as RP
from formato import es

TITULO = "Dirección"


def _m(x, d=2):
    return "–" if x is None else es(f"{x / 1e6:,.{d}f}") + " M"


def _p(x, d=0):
    return "–" if x is None else es(f"{x * 100:.{d}f}") + " %"


def _mod(nombre):
    try:
        return N.limpio(__import__(nombre).resumen())
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


_cache: dict = {}


def armar(vid=None) -> dict:
    X = PS.real()
    v0 = RP._version(vid)
    k = (X["generado"], v0 and v0["id"], v0 and v0["modificado"])
    if k not in _cache:
        _cache.clear()
        _cache[k] = _armar(vid)
    return _cache[k]


def _armar(vid=None) -> dict:
    X = PS.real()
    mes = X["cerrado"]
    v = RP._version(vid)
    co = RP.contabilidad(mes, v and v["id"])
    ge = RP.gestion(mes, v and v["id"])
    ci = RP.cierre(mes, v and v["id"])
    er = {f["linea"]: f for f in co["er"]}
    ind = {k: x["valores"] for k, x in ge["indicadores"].items()}
    ult = lambda k: ind[k][-1]
    ctrl = PS.control_version(v) if v and v["supuestos"]["ej"] == C.ejercicio(mes) else None
    calc = PS.vista(v["supuestos"], v["optimizacion"]) if v else None
    tes, ban, gra = _mod("tesoreria"), _mod("bancos"), _mod("granos")
    # ---------------- números clave
    V, E = er["Ventas"], er["EBIT"]
    vpp, epp = V.get("acum_ppto"), E.get("acum_ppto")
    est = ult("estructura_venta"); liq = ult("liq_acida"); eva12 = ult("eva_12m"); roic = ult("roic_12m"); ccap = ult("costo_capital_12m")
    caja = X["balance"].loc[mes, "Disponibilidades"]; deuda = X["balance"].loc[mes, "Deudas financieras"]
    kpis = [
        {"l": "Venta del ejercicio", "v": _m(V["acum"]), "s": f"presupuesto {_m(vpp)} · año anterior {_m(V['acum_ly'])}" if vpp else f"año anterior {_m(V['acum_ly'])}",
         "estado": "ok" if not vpp or V["acum"] >= vpp * 0.97 else "av", "ayuda": "Venta acumulada desde julio. Verde si está a menos de 3 % del presupuesto."},
        {"l": "EBIT del ejercicio", "v": _m(E["acum"]), "s": f"presupuesto {_m(epp)}" if epp is not None else f"año anterior {_m(E['acum_ly'])}",
         "estado": "ok" if epp is None or E["acum"] >= epp else "no", "ayuda": "Resultado operativo antes de intereses e impuestos, acumulado."},
        {"l": "Estructura / venta", "v": _p(est, 1), "s": "tope 11 % (12 meses)", "estado": "ok" if est <= 0.11 else "av" if est <= 0.125 else "no",
         "ayuda": "Lo que cuesta la estructura (fijos, semifijos, variables y amortizaciones) por cada peso vendido."},
        {"l": "EVA de 12 meses", "v": _m(eva12), "s": f"ROIC {_p(roic, 1)} contra costo de capital neto {_p(ccap, 1)}", "estado": "ok" if eva12 >= 0 else "no",
         "ayuda": "Ganancia después de pagar el costo de todo el capital usado, con la medición oficial (la de Rentabilidad): el crédito de proveedores con costo es financiación. Negativo = se destruye valor aunque haya ganancia contable."},
        {"l": "Caja y deuda bancaria", "v": _m(caja), "s": f"deuda {_m(deuda)} · línea {_m(C.LINEA_COMPROMETIDA, 1)}", "estado": "ok" if caja >= C.CAJA_MINIMA * 0.9 else "av",
         "ayuda": f"Caja al cierre contra la reserva mínima de {_m(C.CAJA_MINIMA)}."},
        {"l": "Liquidez ácida", "v": es(f"{liq:.2f}"), "s": "mínimo 0,80", "estado": "ok" if liq >= 0.8 else "no",
         "ayuda": "(Caja + deudores) ÷ (proveedores + bancos): cuánto se cubre de lo que se debe con lo que se cobra rápido."},
    ]
    # ---------------- titular
    var_v = V["acum"] / vpp - 1 if vpp else V["acum"] / V["acum_ly"] - 1 if V["acum_ly"] else None
    ref = "lo presupuestado" if vpp else "el año anterior"
    gano = E["acum"] - (epp if epp is not None else E["acum_ly"])
    titular = (f"A {RP_mes(mes)} DESAB vendió {_p(abs(var_v))} {'más' if var_v >= 0 else 'menos'} que {ref}"
               f"{' pero ganó menos' if var_v >= 0 and gano < 0 else ' y ganó más' if var_v >= 0 else ' y ganó menos' if gano < 0 else ' pero ganó más'}: "
               f"el EBIT acumulado es {_m(E['acum'])} contra {_m(epp if epp is not None else E['acum_ly'])}. "
               f"En los últimos 12 meses el negocio {'creó' if eva12 >= 0 else 'destruyó'} {_m(abs(eva12))} de valor.")
    # ---------------- tres mensajes
    msgs = []
    if ctrl:
        mg = ctrl["margen"]; es_ = ctrl["estructura"]
        efectos = []
        for r in mg:
            efectos.append((r["efecto_volumen"] + r["efecto_mezcla"] + r["efecto_margen"], f"Margen de {r['entidad']}", r))
        for r in es_:
            efectos.append((r["efecto_sueldos"] + r["efecto_gasto_fijo"] + r["efecto_gasto_variable"], f"Estructura de {r['entidad']}", r))
        efectos.sort(key=lambda x: x[0])
        if efectos:
            peor, mejor = efectos[0], efectos[-1]
            if mejor[0] > 0:
                msgs.append({"tipo": "ok", "titulo": f"Lo mejor: {mejor[1].lower()}", "texto": es(f"{_m(mejor[0])} mejor que el presupuesto en lo que va del ejercicio.") + _detalle(mejor)})
            if peor[0] < 0:
                msgs.append({"tipo": "no", "titulo": f"Lo peor: {peor[1].lower()}", "texto": es(f"{_m(-peor[0])} peor que el presupuesto.") + _detalle(peor)})
        cap = {r["rubro"]: r for r in ctrl["capital"]}
        inv = cap.get("Bienes de cambio")
        if inv and inv["efecto_caja"] < -1e6:
            msgs.append({"tipo": "av", "titulo": "El riesgo: la caja atada en inventario",
                         "texto": es(f"El stock está en {inv['dias_real']:.0f} días contra {inv['dias_ppto']:.0f} presupuestados: inmoviliza {_m(-inv['efecto_caja'])} de caja que hoy se financian con proveedores y bancos.")})
    if liq < 0.8 and len(msgs) < 3:
        msgs.append({"tipo": "av", "titulo": "El riesgo: liquidez", "texto": es(f"La liquidez ácida es {liq:.2f} contra un mínimo de 0,80: lo que se cobra rápido no alcanza para lo que se debe.")})
    if est > 0.11 and len(msgs) < 3:
        msgs.append({"tipo": "av", "titulo": "La estructura sigue por encima del tope", "texto": es(f"{est * 100:.1f} % de la venta contra 11 %: cada punto equivale a {_m(V['acum'] / len(co['acum_meses']) * 12 * 0.01)} por año.")})
    msgs = msgs[:3]
    # ---------------- decisiones pendientes
    dec = []
    if v and v["estado"] != "aprobado":
        dec.append({"que": "Aprobar el presupuesto del ejercicio", "por_que": "Sin una versión aprobada, el control compara contra un borrador.", "quien": "Dirección"})
    if calc:
        for r in calc["reglas"]:
            if r["ambito"] in ("Financiamiento",) or r["regla"].startswith("Decisión estratégica"):
                dec.append({"que": r["regla"].split(":")[0], "por_que": r["valor"], "quien": r["responsable"]})
    for i in ci["items"]:
        if i["estado"] == "no":
            dec.append({"que": f"Resolver: {i['item'].lower()}", "por_que": i["detalle"], "quien": i["responsable"]})
    dec.append({"que": "Cargar la dotación real por entidad", "por_que": "La base no tiene legajos: sin ese dato no se separa dotación de costo por persona.", "quien": "RR.HH."})
    # ---------------- gráficos
    ac = co["acum_meses"]; ej = C.ejercicio(mes)
    serie_meses = C.meses_ej(ej)
    Er = X["er"]
    acum = lambda s, meses: list(np.cumsum([float(s.get(m, 0) or 0) for m in meses]))
    ly_meses = [RP._mes_ant(m, 12) for m in serie_meses]
    g_venta = {"meses": serie_meses, "real": acum(Er.Ventas, ac), "anterior": acum(Er.Ventas, ly_meses)}
    if calc:
        er_p = dict(zip(calc["er"]["columns"], zip(*calc["er"]["data"])))
        g_venta["ppto"] = list(np.cumsum(er_p["Ventas"]))
    # EVA por plaza: real del último ejercicio cerrado, la fuente única de la plataforma (cierra con el EVA de la empresa)
    try:
        import rentabilidad
        rp = rentabilidad.plazas()
        g_plazas = sorted([{"n": e["entidad"], "eva": e["eva"], "ebit": e["ebit"], "ventas": e["ventas"], "roic": e["roic"]} for e in rp["plazas"]], key=lambda x: x["eva"])
        g_plazas_ej = rp["ej"]
    except Exception:
        ent = [e for e in (calc["entidades"] if calc else []) if e["tipo"] != "area"]
        g_plazas = sorted([{"n": e["entidad"], "eva": e["eva"], "ebit": e["ebit"], "ventas": e["ventas"], "roic": e["roic"]} for e in ent], key=lambda x: x["eva"])
        g_plazas_ej = None
    meses13 = ge["meses"]
    B = X["balance"]
    g_caja = {"meses": meses13, "caja": N.num(B["Disponibilidades"].reindex(meses13).values), "deuda": N.num(B["Deudas financieras"].reindex(meses13).values)}
    g_estructura = {"meses": meses13, "valores": ind["estructura_venta"], "eva": ind["eva_12m"]}
    cascada = None
    if ctrl and ctrl["cerrados"]:
        mg = ctrl["margen"]; es_ = ctrl["estructura"]
        s = lambda arr, k: float(sum(x[k] for x in arr))
        ep = float(sum(ctrl["er"]["ppto"]["data"][i][ctrl["er"]["ppto"]["columns"].index("EBIT")] for i, m in enumerate(ctrl["er"]["ppto"]["index"]) if m in ctrl["cerrados"]))
        erl = float(sum(ctrl["er"]["real"]["data"][i][ctrl["er"]["real"]["columns"].index("EBIT")] for i, m in enumerate(ctrl["er"]["real"]["index"]) if m in ctrl["cerrados"]))
        vol, mar = s(mg, "efecto_volumen") + s(mg, "efecto_mezcla"), s(mg, "efecto_margen")
        estr = s(es_, "efecto_sueldos") + s(es_, "efecto_gasto_fijo") + s(es_, "efecto_gasto_variable") + s(es_, "efecto_volumen_variable")
        eg = ctrl["entidad_grupo"]
        gv = lambda pred: float(sum(x["var"] for x in eg if pred(x)))
        bon = gv(lambda x: x["grupo"] in ("Bonificaciones de proveedores", "Recuperos y servicios", "Otros ingresos operativos"))
        dif = gv(lambda x: x["entidad"] == "Diferencia de costo contable")
        resto = erl - ep - vol - mar - estr - bon - dif
        cascada = [{"n": "EBIT presupuestado", "v": ep, "total": True}, {"n": "Más o menos venta", "v": vol, "nota": "Volumen y mezcla de rubros al margen presupuestado"},
                   {"n": "Precio y costo", "v": mar, "nota": "Margen distinto del presupuestado en cada rubro"}, {"n": "Estructura", "v": estr, "nota": "Sueldos, gastos fijos y variables contra el presupuesto flexible"},
                   {"n": "Bonificaciones y recuperos", "v": bon, "nota": "Bonificaciones de proveedores, recuperos de fletes y otros ingresos operativos"},
                   {"n": "Ajuste contable", "v": dif, "nota": "Diferencia entre el margen contable y el de las facturas (costo asignado tarde, notas de crédito)"},
                   {"n": "Amortizaciones y otros", "v": resto}, {"n": "EBIT real", "v": erl, "total": True}]
    return N.limpio({"mes": mes, "foto": X["generado"], "titular": es(titular), "kpis": kpis, "mensajes": msgs, "decisiones": dec[:7],
                     "cierre": {"ok": ci["ok"], "total": ci["total"]}, "version": v and {"id": v["id"], "nombre": v["nombre"], "estado": v["estado"]},
                     "graficos": {"venta": g_venta, "plazas": g_plazas, "plazas_ej": g_plazas_ej, "caja": g_caja, "estructura": g_estructura, "cascada": cascada},
                     "tesoreria": tes, "bancos": ban, "granos": gra,
                     "presupuesto": calc and {"eva": calc["resumen"]["eva"], "p_eva_pos": (v["optimizacion"] or {}).get("optimo", {}).get("mc", {}).get("p_eva_pos") if v["optimizacion"] else None}})


def _detalle(x) -> str:
    r = x[2]
    if "efecto_volumen" in r:
        partes = [("volumen", r["efecto_volumen"]), ("mezcla", r["efecto_mezcla"]), ("precio y costo", r["efecto_margen"])]
    else:
        partes = [("sueldos", r["efecto_sueldos"]), ("gasto fijo", r["efecto_gasto_fijo"]), ("gasto variable", r["efecto_gasto_variable"])]
    p = max(partes, key=lambda t: abs(t[1]))
    return es(f" Lo explica sobre todo {p[0]} ({_m(p[1])}).")


def RP_mes(ym: str) -> str:
    return ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"][int(ym[5:7]) - 1] + " de " + ym[:4]


async def api_direccion(r):
    try:
        return N.ok(await run_in_threadpool(armar, r.query_params.get("version")))
    except Exception as e:
        return N.err(e)


def rutas():
    from . import margen
    return [Route("/api/direccion", api_direccion), *margen.rutas()]
