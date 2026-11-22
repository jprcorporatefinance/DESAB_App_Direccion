"""Optimizador del presupuesto y reglas de decisión.

1. Valor de cada palanca: se activa sola desde el primer mes que se puede decidir hoy y se mide su efecto en el EVA central,
   en la probabilidad de EVA positivo y en la deuda máxima del año (P90).
2. Plan: se suman las palancas que crean valor; si el presupuesto sigue fuera del apetito de riesgo, se busca el recorte
   adicional de estructura que lo hace entrar.
3. Topes de estructura por entidad (la regla que se fija ANTES del año, no después):
      tope fijo = el menor entre (a) lo que el escenario central sostiene con EVA ≥ 0 y (b) lo que el escenario malo (P10)
      sostiene sin pérdida. Lo que exceda el tope se recorta; lo que haga falta por encima, entra en escalones con disparador.
4. Reglas: piso de precio por plazo, dotación autorizada, disparadores, días objetivo, caja, deuda y dividendos.
"""
from __future__ import annotations

import copy
import datetime as dt
import math

import numpy as np
import pandas as pd

import config as C
import motor
from formato import es

MESES_SALIDA = 10       # indemnización + preaviso por persona (supuesto: antigüedad media ~8 años; validar con legales)
RECORTE_MAX = 0.25      # recorte máximo del fijo de una entidad en un ejercicio


def mes_decision(sup: dict, hoy: dt.date | None = None) -> str:
    """Primer mes en que una decisión de hoy empieza a correr (el mes siguiente)."""
    hoy = hoy or dt.date.today()
    y, m = (hoy.year, hoy.month + 1) if hoy.month < 12 else (hoy.year + 1, 1)
    ym = f"{y}-{m:02d}"
    M = C.meses_ej(sup["ej"])
    return min(max(ym, M[0]), M[-1])


def _con(sup: dict, **cambios) -> dict:
    s = copy.deepcopy(sup)
    for k, v in cambios.items():
        s[k] = v
    return s


def valor_palancas(sup: dict, n_mc: int = 200) -> list[dict]:
    desde = mes_decision(sup)
    o0 = motor.calcular(sup, detalle=False)
    m0 = motor.montecarlo(sup, n_mc)
    out = []
    for pid, (nom, plazo, efecto, unidad, fuente) in motor.PALANCAS.items():
        s = _con(sup, palancas={**sup.get("palancas", {}), pid: {"intensidad": 1.0, "desde": desde}})
        o = motor.calcular(s, detalle=False)
        m = motor.montecarlo(s, n_mc)
        out.append({"id": pid, "nombre": nom, "plazo_meses": plazo, "efecto": efecto, "unidad": unidad, "fuente": fuente,
                    "desde": desde, "d_eva": o["eva_anual"] - o0["eva_anual"], "d_rn": float(o["rn"].sum() - o0["rn"].sum()),
                    "d_p_eva_pos": m["p_eva_pos"] - m0["p_eva_pos"], "d_eva_p10": m["eva_p10"] - m0["eva_p10"],
                    "d_deuda_p90": m["deuda_p90"] - m0["deuda_p90"], "d_deuda_max": float(o["deuda"].max() - o0["deuda"].max())})
    out.sort(key=lambda r: -(r["d_eva"] + 0.5 * r["d_eva_p10"]))
    return out


# --------------------------------------------------------------- topes de estructura por entidad
def topes_estructura(sup: dict, o: dict | None = None) -> pd.DataFrame:
    """Para cada negocio: cuánto fijo propio sostiene en el central (EVA ≥ 0) y en el P10 (resultado ≥ 0)."""
    o = o or motor.calcular(sup)
    t = sup["finanzas"]["tasa_impuesto"]; w = sup["finanzas"]["wacc"]
    z10 = math.exp(motor.ESCENARIO["p10"] * sup.get("sd_ventas", 0.146))
    ent = o["entidades"]
    filas = []
    for r in ent[ent.tipo != "area"].itertuples(index=False):
        e = r.entidad
        fijo = r.fijo_propio; var = r.variable_propio
        # contribución antes del fijo propio = margen + bonificaciones/recuperos − variable propio − estructura central asignada
        antes_fijo = r.contribucion + fijo                 # contribucion ya restó fijo y variable propios
        cargo_cap = getattr(r, "cargo_ebit", None)          # el capital se lleva su costo antes de impuestos (medición oficial)
        if cargo_cap is None or cargo_cap != cargo_cap:
            cargo_cap = w * r.capital / (1 - t)
        tope_central = antes_fijo + r.estructura_central - cargo_cap
        # escenario malo: margen, bonificaciones y variable caen con la venta; la estructura central y el fijo no
        antes_fijo_10 = (antes_fijo) * z10
        tope_p10 = antes_fijo_10 + r.estructura_central
        tope = max(min(tope_central, tope_p10), 0.0)
        tope_p90 = antes_fijo * math.exp(motor.ESCENARIO["p90"] * sup.get("sd_ventas", 0.146)) + r.estructura_central - cargo_cap * 1.1
        # un año no alcanza para cualquier ajuste: tope de recorte anual de 25 % del fijo (el que se evaluó para Granos);
        # lo que falte es una decisión estratégica (convertir, fusionar o cerrar) que el presupuesto no toma solo
        brecha = max(fijo - tope, 0.0)
        exceso = min(brecha, RECORTE_MAX * fijo)
        es = sup["estructura"].get(e, {})
        pers = sum(d["personas"] for d in es.get("dotacion", []))
        costo_p = (sum(d["personas"] * d["costo_mes"] for d in es.get("dotacion", [])) / pers) if pers else 0.0
        sue = -float(np.sum(o["sueldos_ent"].get(e, 0)))
        peso_personal = sue / fijo if fijo > 0 else 0.0
        personas_menos = int(round(exceso * peso_personal / (costo_p * 13))) if costo_p else 0
        filas.append({"entidad": e, "tipo": r.tipo, "ventas": r.ventas, "fijo_actual": fijo, "variable": var,
                      "tope_central": tope_central, "tope_p10": tope_p10, "tope": tope, "tramo_escalones": max(tope_p90 - tope, 0.0),
                      "exceso": exceso, "brecha_estrategica": brecha - exceso, "dotacion": pers, "personas_menos": min(personas_menos, pers),
                      "costo_persona_mes": costo_p, "eva": r.eva, "ebit": r.ebit,
                      "fijo_sobre_venta": fijo / r.ventas if r.ventas else None, "tope_sobre_venta": tope / r.ventas if r.ventas else None})
    return pd.DataFrame(filas)


def topes_areas(sup: dict, o: dict, recorte_pct: float) -> pd.DataFrame:
    ent = o["entidades"]
    filas = []
    for r in ent[ent.tipo == "area"].itertuples(index=False):
        es = sup["estructura"].get(r.entidad, {})
        pers = sum(d["personas"] for d in es.get("dotacion", []))
        costo_p = (sum(d["personas"] * d["costo_mes"] for d in es.get("dotacion", [])) / pers) if pers else 0.0
        fijo = r.fijo_propio
        exceso = max(fijo, 0) * recorte_pct
        sue = -float(np.sum(o["sueldos_ent"].get(r.entidad, 0)))
        pm = int(round(exceso * (sue / fijo if fijo > 0 else 0) / (costo_p * 13))) if costo_p else 0
        filas.append({"entidad": r.entidad, "tipo": "area", "criterio": r.criterio, "fijo_actual": fijo, "variable": r.variable_propio,
                      "tope": fijo - exceso, "exceso": exceso, "dotacion": pers, "personas_menos": min(pm, pers), "costo_persona_mes": costo_p})
    return pd.DataFrame(filas)


def _aplicar_topes(sup: dict, T: pd.DataFrame, desde: str) -> dict:
    s = copy.deepcopy(sup)
    aj = {}
    for r in T.itertuples(index=False):
        if r.exceso <= 1_000:
            continue
        aj[r.entidad] = {"monto_anual": round(float(r.exceso)), "desde": desde, "plazo": 3, "personas": int(r.personas_menos),
                         "costo_salida": round(float(r.personas_menos * r.costo_persona_mes * MESES_SALIDA))}
    s["ajustes_estructura"] = aj
    return s


# --------------------------------------------------------------- plan óptimo
def optimizar(sup: dict, n_mc: int = 300) -> dict:
    desde = mes_decision(sup)
    vp = valor_palancas(sup, n_mc=150)
    # 1) palancas que crean valor, todas desde el primer mes decidible
    pal = {r["id"]: {"intensidad": 1.0, "desde": desde} for r in vp if r["d_eva"] > 0 or r["d_eva_p10"] > 0}
    s1 = _con(sup, palancas=pal)
    o1 = motor.calcular(s1)
    # 2) topes de estructura de los negocios
    T = topes_estructura(s1, o1)
    s2 = _aplicar_topes(s1, T, desde)
    o2 = motor.calcular(s2)
    m2 = motor.montecarlo(s2, n_mc)
    # 3) si sigue fuera del apetito, recorte parejo de las áreas centrales hasta entrar (o hasta 25 %)
    rec = 0.0
    TA = topes_areas(s2, o2, 0.0)
    if m2["p_eva_pos"] < C.APETITO["p_eva_pos"]["valor"] or m2["eva_p10"] < C.APETITO["eva_p10"]["valor"]:
        lo, hi = 0.0, 0.25
        for _ in range(8):
            mid = (lo + hi) / 2
            TA = topes_areas(s2, o2, mid)
            s3 = _aplicar_topes(s2, pd.concat([T, TA], ignore_index=True), desde)
            m3 = motor.montecarlo(s3, 150)
            if m3["p_eva_pos"] >= C.APETITO["p_eva_pos"]["valor"] and m3["eva_p10"] >= C.APETITO["eva_p10"]["valor"]:
                hi = mid
            else:
                lo = mid
        rec = hi
        TA = topes_areas(s2, o2, rec)
    s_fin = _aplicar_topes(s2, pd.concat([T, TA], ignore_index=True), desde)
    s_fin["nombre"] = sup.get("nombre", "Presupuesto") + " · optimizado"
    s_fin["optimizado"] = {"fecha": dt.datetime.now().isoformat(timespec="seconds"), "desde": desde, "recorte_areas": rec}
    o_fin = motor.calcular(s_fin)
    m_fin = motor.montecarlo(s_fin, n_mc)
    o_base = motor.calcular(sup)
    m_base = motor.montecarlo(sup, n_mc)
    # financiamiento: la línea tiene que cubrir la deuda del año malo (P90) con 10 % de margen
    s_fin["optimizado"]["linea_necesaria"] = round(max(sup["finanzas"]["linea"], m_fin["deuda_p90"] * 1.10), -4)
    return {"supuestos": s_fin, "palancas": vp, "topes": pd.concat([T, TA], ignore_index=True), "recorte_areas": rec,
            "base": {"eva": o_base["eva_anual"], "mc": m_base}, "optimo": {"eva": o_fin["eva_anual"], "mc": m_fin}, "o": o_fin}


# --------------------------------------------------------------- reglas de decisión
def piso_precio(sup: dict, o: dict) -> pd.DataFrame:
    """Margen mínimo sobre el costo (markup) para que una venta no destruya valor, por plazo de cobro.
    = gasto variable por venta + costo fijo que cada dólar vendido tiene que cubrir + costo del plazo (WACC × d/365)
      + pérdida esperada por mora (mora del grado × 23 %), menos lo que aporta en bonificaciones."""
    E = o["er"].sum()
    ven = E.Ventas
    fin = sup["finanzas"]
    var = -sum(float(np.sum(v)) for v in o["variable_ent"].values()) / ven
    fijo = -sum(float(np.sum(v)) for v in o["fijo_ent"].values()) / ven - E["Amortizaciones"] / ven
    bon = (E["Bonificaciones y recuperos"] + E["Otros ingresos operativos"]) / ven
    kt = fin.get("wacc_cc", fin["wacc"])                      # tasa del tiempo: WACC de las fuentes con costo (09/11/2026)
    stock = kt * float(np.mean(o["balance"]["Bienes de cambio"])) / ven
    mora = {"A": 0.001, "B": 0.013, "C": 0.033, "D": 0.092}
    filas = []
    for d in (0, 30, 60, 90, 120, 180, 240):
        f = {"plazo_dias": d}
        for g, pm in mora.items():
            m = var + fijo - bon + stock + kt * d / 365 + (pm * 0.23 if d > 0 else 0.0)
            f[f"grado_{g}"] = m
        filas.append(f)
    P = pd.DataFrame(filas)
    P.attrs.update(variable=var, fijo=fijo, bonif=bon, stock=stock)
    return P


def reglas(sup: dict, o: dict, topes: pd.DataFrame, mc: dict) -> list[dict]:
    """Reglas claras para decidir hoy. Cada regla: ámbito, regla, valor, por qué, quién, cuándo se revisa."""
    fin = sup["finanzas"]; M = o["meses"]
    E = o["er"]; B = o["balance"]; I = o["indicadores"]
    P = piso_precio(sup, o)
    R = []
    add = lambda amb, regla, valor, porque, quien, cuando: R.append(
        {"ambito": amb, "regla": es(regla), "valor": es(valor), "por_que": es(porque), "responsable": quien, "revision": cuando})
    # ---- precios
    add("Precios", "Ninguna venta por debajo del margen mínimo de su plazo y grado de riesgo (contado, 30, 60, 90, 120, 180 y 240 días).",
        "Tabla de márgenes mínimos (pestaña Reglas): contado {:.1%}; 90 días grado B {:.1%}; 180 días grado C {:.1%}".format(
            P.grado_A[0], P.grado_B[3], P.grado_C[5]),
        "Por debajo de ese margen la venta no cubre su variable, su parte del fijo, el costo del plazo y la mora: destruye valor.",
        "Comercial (cotizador)", "Cada lista de precios (quincenal)")
    add("Precios", "La cosecha y el canje se cobran como cualquier plazo: recargo completo al costo del capital.",
        f"Recargo = WACC {fin['wacc']:.1%} × días ÷ 365 + mora del grado × 23 %",
        "Entre EJ24 y EJ26 se dejaron de cobrar 7,9 M USD de recargo en ventas a cosecha.", "Comercial + Finanzas", "Cada lista")
    # ---- ventas
    v = E.Ventas
    acum = v.cumsum()
    add("Ventas", "Meta mensual de venta por plaza y rubro (pestaña Entidades). Si la venta acumulada queda 2 meses seguidos por "
        "debajo del 90 % de la meta, se activa la contingencia: se congelan escalones y altas, y el variable baja con la venta.",
        "Meta del ejercicio {:.1f} M USD; a diciembre {:.1f} M".format(v.sum() / 1e6, acum.iloc[5] / 1e6),
        "El 90 % equivale aproximadamente al escenario P25: esperar al cierre del año es decidir sobre costo hundido.",
        "Dirección comercial", "Mensual (cierre del día 21)")
    # ---- estructura
    t_neg = topes[topes.tipo != "area"]
    exc = t_neg[t_neg.exceso > 1000]
    add("Estructura", "El fijo de cada negocio no supera su tope: lo que el escenario central sostiene con EVA ≥ 0 y el escenario "
        "malo (P10) sin pérdida. Por encima del tope sólo se agrega estructura en escalones con disparador.",
        "Exceso sobre el tope: {:.2f} M USD en {} negocios ({})".format(exc.exceso.sum() / 1e6, len(exc),
                                                                         ", ".join(exc.entidad.head(6))),
        "La estructura sube con la venta y casi no baja (β⁺ 0,95; β⁻ 0,07): se fija antes del año con la venta probable.",
        "Dirección + cada responsable de plaza", "Al aprobar el presupuesto y en cada punto de control")
    ta = topes[topes.tipo == "area"]
    if len(ta) and ta.exceso.sum() > 0:
        add("Estructura", "Las áreas centrales bajan su fijo en forma pareja hasta entrar en el apetito de riesgo.",
            "Recorte de {:.1%}: {:.2f} M USD por año".format(ta.exceso.sum() / max(ta.fijo_actual.sum(), 1), ta.exceso.sum() / 1e6),
            "Con las palancas y los topes de los negocios todavía no se llega a P(EVA > 0) ≥ 50 %.", "Dirección", "Trimestral")
    add("Personal", "Dotación autorizada por entidad (pestaña Entidades). Ninguna alta permanente fuera de la dotación autorizada; "
        "los picos de campaña se cubren con temporarios, horas extra o terceros.",
        "Dotación autorizada {} personas (hoy {}; ajuste −{})".format(int(sum(o['dotacion'].values())),
            int(sum(o['dotacion'].values()) + topes.personas_menos.sum()), int(topes.personas_menos.sum())),
        "Cada alta permanente es estructura fija que no baja si la venta cae.", "RR.HH. + Dirección", "Mensual")
    add("Personal", "Parte del sueldo comercial pasa a comisión sobre el margen cobrado (no sobre la venta facturada).",
        "30 % del fijo de las plazas a variable en 9 meses",
        "Así el gasto acompaña a la venta: en el P10 el resultado mejora sin tocar el central.", "Dirección + RR.HH.", "Al renovar acuerdos")
    add("Gastos", "El gasto variable de cada entidad no supera su porcentaje de la venta presupuestado; el fijo no supera su monto "
        "mensual. Desvíos de más de 5 % se explican en el control del mes.", "Pestaña Control: presupuesto flexible",
        "Comparar contra la venta real separa el desvío por volumen del desvío por gasto.", "Cada responsable", "Mensual")
    # ---- escalones y disparadores
    add("Escalones", "Un escalón de estructura (vendedor, camión, depósito, temporario) se habilita sólo si se cumple su disparador: "
        "pedidos anticipados y contratos de canje firmados ≥ 100 % de la meta de la campaña al punto de control "
        "(31/08 para la gruesa y 30/04 para la fina), y con contrato hasta el fin de la campaña.",
        "Tramo disponible por encima del tope: {:.2f} M USD".format(t_neg.tramo_escalones.sum() / 1e6),
        "Se contrata la capacidad cuando la venta se confirma, no cuando se espera.", "Dirección comercial", "Puntos de control")
    # ---- capital de trabajo
    dc = {e: n["dias_cobro"] for e, n in sup["negocios"].items()}
    add("Crédito y cobranza", "Días de cobro objetivo por plaza y mes (perfil estacional menos la palanca). Cliente que supera su "
        "plazo pactado en 30 días no recibe nueva mercadería sin aprobación de Créditos.",
        "Deudores a diciembre {:.1f} M; a junio {:.1f} M".format(B['Créditos por ventas'].iloc[5] / 1e6, B['Créditos por ventas'].iloc[11] / 1e6),
        "Cada 10 días de cobro valen ≈ {:.1f} M USD de capital.".format(v.sum() * 10 / 365 / 1e6), "Créditos y cobranzas", "Semanal")
    add("Inventario", "Se compra para cubrir los días de inventario objetivo del mes siguiente, no más: "
        "compra del mes = costo presupuestado de los próximos días objetivo − stock actual.",
        "Stock objetivo a diciembre {:.1f} M; a junio {:.1f} M".format(B['Bienes de cambio'].iloc[5] / 1e6, B['Bienes de cambio'].iloc[11] / 1e6),
        "Cada 15 días de inventario cuestan ≈ {:.2f} M USD por año de capital.".format(
            fin['wacc'] * (-E['Costo de ventas'].sum()) * 15 / 365 / 1e6), "Abastecimiento", "Mensual")
    add("Proveedores", "No se paga antes del vencimiento salvo descuento por pronto pago mayor al WACC mensual ({:.2%}).".format(fin['wacc'] / 12),
        "Proveedores a diciembre {:.1f} M".format(B['Deudas comerciales'].iloc[5] / 1e6),
        "Pagar antes es financiar al proveedor con capital que cuesta el WACC.", "Tesorería", "Cada pago")
    # ---- caja, deuda, dividendos
    add("Caja", f"Caja mínima {fin['caja_minima'] / 1e6:.2f} M USD. Si la deuda bancaria supera el 85 % de la línea, se frenan las "
        "compras anticipadas y se adelanta la cobranza.",
        "Deuda máxima presupuestada {:.2f} M (mes {}); línea {:.1f} M".format(o['deuda'].max() / 1e6, M[int(np.argmax(o['deuda']))],
                                                                           fin['linea'] / 1e6),
        "La línea comprometida es la reserva contra el año malo (P90 de la deuda {:.1f} M).".format(mc['deuda_p90'] / 1e6),
        "Tesorería", "Diaria / semanal")
    nec = sup.get("optimizado", {}).get("linea_necesaria") or max(fin["linea"], mc["deuda_p90"] * 1.1)
    if nec > fin["linea"] * 1.001:
        add("Financiamiento", "Ampliar la línea bancaria comprometida antes del pico de la campaña: la del plan no cubre la deuda "
            "del año malo.", "Línea necesaria {:.1f} M USD (hoy {:.1f} M); P90 de la deuda máxima {:.1f} M".format(
                nec / 1e6, fin["linea"] / 1e6, mc["deuda_p90"] / 1e6),
            "Sin línea, en el año malo no se sostiene la caja mínima y se paga a los proveedores con atraso (el costo se va al precio).",
            "Finanzas + Directorio", "Antes del 31/12")
    brecha = topes[topes.get("brecha_estrategica", pd.Series(0, index=topes.index)).fillna(0) > 1_000] if "brecha_estrategica" in topes else topes.iloc[0:0]
    if len(brecha):
        add("Estructura", "Decisión estratégica pendiente: negocios cuyo fijo excede su tope en más de lo que se puede recortar en un año "
            "(25 % del fijo): convertir, fusionar o cerrar se decide en la dirección, no en el presupuesto.",
            "; ".join(f"{r.entidad} {r.brecha_estrategica / 1e3:,.0f} mil USD" for r in brecha.itertuples()),
            "Coincide con el motor de mix: plazas y negocios con EVA negativo hace tres ejercicios.", "Directorio", "Reunión de dirección")
    add("Dividendos", "No se distribuyen dividendos mientras P(EVA > 0) < 50 % o P(patrimonio < 0) > 5 %.",
        "P(EVA > 0) presupuestado {:.0%}".format(mc['p_eva_pos']),
        "Política de la 4.5: reinvertir mientras el RONIC sea menor al WACC destruye valor, pero hoy no se puede distribuir.",
        "Directorio", "Al cierre del ejercicio")
    add("Riesgo", "Cada mes se recalcula el apetito de riesgo con el estimado de cierre (botón Actualizar). Dos límites fuera = "
        "reunión de dirección en la semana.", "{} de {} límites dentro".format(mc['dentro'], len(mc['limites'])),
        "El presupuesto se corrige con lo que viene, no con lo que ya pasó.", "Finanzas", "Mensual")
    return R
