"""Modelo de posición financiera de DESAB, de punta a punta, para la pantalla #/modelo-posicion.

    GET /api/tesoreria/modelo-posicion     (python -X utf8 -m tesoreria.modelo_posicion)

Junta en un solo objeto lo que la Dirección necesita ver para entender por qué el CFO aconseja lo que aconseja:

1. REGLAS DE CALCE (del balance de hoy, tesoreria/posicion_cambiaria):
   R1  calce total en dólares (04/12/2026): lo que vale dólares (cuentas a cobrar en USD, mercadería, caja y otros créditos en
       USD) ≥ lo que se debe en dólares (proveedores, bancos, provisiones de granos y canje, dividendos). Antes comparaba sólo
       clientes contra proveedores y daba alarmas falsas en precampaña: DESAB compra a crédito antes de vender y esa deuda la
       respalda la mercadería, no los clientes. Esa comparación se informa igual, como dato («clientes_vs_proveedores»).
   R2  mercadería (precio en dólares) ≥ deuda financiera y otras deudas en dólares
   R3  posición neta en pesos cubierta con dólares (caja a dólares + dólar futuro), en la medida que aconseje el modelo
2. VARIABLES Y PONDERACIÓN: variables macro de hoy con su aporte al pronóstico de devaluación (coeficiente × valor), y las seis
   fuentes del pronóstico con su peso (inversa del error histórico) — tesoreria/posicion_optima.
3. DECISIÓN: mezcla óptima de la caja y cobertura del resto de la posición en pesos, con su costo y lo que evita en la cola.
4. RESULTADO: ROIC de los 12 meses abierto en repetible y no repetible por causa (pentagono/porque.py), hoy y con la propuesta,
   y la relación de cada causa no repetible con la macro (correlaciones de 13 ejercicios).
   Propuesta (estimación, no medición):
     no repetible: la remedición en pesos pasa a ser el costo esperado de la posición en pesos cubierta (anualizado) y se suma
                   la mejora esperada de la caja; las otras rentas quedan como en los 12 meses.
     repetible:    bonificaciones de proveedores a la meta de 6,5 % de la venta de insumos (plan de bonificaciones del 25/11).
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
META_BONIF = 0.065


def _suma(rubros, *nombres):
    return sum(r["usd"] for r in rubros if r["rubro"] in nombres)


UNOM = {"ins": "Insumos", "comb": "Combustibles", "gra": "Granos", "serv": "Servicios"}
CAPN = {"deudores": "Crédito a clientes", "inventario": "Stock", "bienes_uso": "Bienes de uso", "caja_op": "Caja operativa"}


def _negocio(f: dict, Q: dict) -> dict:
    """ROIC repetible abierto por unidad de negocio: NOPAT por causa y capital por parte (días de venta × venta diaria)."""
    U = {}
    for k, u in (f.get("unidades") or {}).items():
        cap = {p: d * u["ventas"] / 365 for p, d in u["dias"].items()}
        causas = {c: u["causas"].get(c, 0) for c in Q["rep"]}
        # la provisión de rebates al cierre ya viene separada (no repetible) desde el motor del Pentágono
        U[k] = {"n": UNOM.get(k, k), "ventas": u["ventas"], "K": u["K"], "capital": cap, "dias": u["dias"],
                "causas_rep": causas, "roic_rep": u["roic_rep"], "eva_rep": u["eva_rep"],
                "margen_rep": u["margen_rep"], "rotacion": u["rotacion"], "bonificaciones": u.get("bonificaciones", 0)}
    # apertura: rubros y plazas de insumos (pentagono/negocios.json, misma ventana de 12 meses), bienes de uso y crédito en el balance de hoy
    rubros, plazas, bu = {}, [], {}
    try:
        NG = json.loads((RAIZ / "pentagono" / "datos" / "negocios.json").read_text(encoding="utf-8"))
        V = next((v for v in NG["ventanas"] if v["ym"] == f["ym"]), NG["ventanas"][-1])
        RN = {r["id"]: r["nombre"] for r in NG.get("rubros", [])}
        for k, r in (V["m12"].get("rubros") or {}).items():
            rubros[k] = {"n": RN.get(k, k), "ventas": r["ventas"], "capital": r["capital"], "rep": sum(r["causas"].get(c, 0) for c in Q["rep"])}
        for p in V.get("plazas") or []:
            plazas.append({"n": p["plaza"], "ventas": p["ventas"], "capital": p["capital"], "rep": sum(p["causas"].get(c, 0) for c in Q["rep"])})
        bu = NG.get("bienes_uso") or {}
    except Exception:
        pass
    S = json.loads((RAIZ / "pentagono" / "datos" / "serie.json").read_text(encoding="utf-8"))
    W = (S.get("wacc_detalle") or {}).get(f["ym"]) or {}
    mes = next((m for m in S["meses"] if m["ym"] == f["ym"]), {})
    prov = mes.get("proveedores_p")
    wp = W.get("pesos") or {}
    tot = prov / ((wp.get("Proveedores con interés") or 0) + (wp.get("Proveedores sin costo") or 0)) if prov and wp else None
    wacc = {**W, "fuentes_M": {k: v * tot for k, v in wp.items()} if tot else None, "financiacion_total_M": tot}
    return {"rubros": rubros, "plazas": plazas, "bienes_uso": bu, "wacc": wacc,
            "unidades": U, "capital_nombres": CAPN, "ventas_insumos": f["ventas_insumos"], "ventas_insumos_unidad": U.get("ins", {}).get("ventas"),
            "bonificaciones": f["bonificaciones"], "meta_bonif": META_BONIF, "margen_rep": f["margen_rep"], "rotacion": f["rotacion"],
            "dias_total": f["dias_total"], "explica": {c: Q["explica"].get(c) for c in Q["rep"] + Q["norep"]}}


GRUPOS_CAJA = [
    ("cobros", "Cobros de clientes", ["cob_insumos", "cob_combustibles", "cob_servicios", "chq_terceros"]),
    ("granos", "Granos (cobros y pagos, neto)", ["cob_granos", "gra_pagar"]),
    ("prov", "Pagos a proveedores", ["prov_corteva", "prov_otros", "prov_cheques"]),
    ("personal", "Sueldos y cargas", ["sueldos", "cargas"]),
    ("imp", "Impuestos", ["imp_iva", "imp_ganancias", "imp_iibb_cm", "imp_iibb_agente", "imp_otros"]),
    ("gastos", "Gastos y otros", ["gastos", "otros"]),
    ("bancos", "Bancos (capital e intereses)", ["fin_capital", "fin_capital_tasa0", "fin_intereses"]),
    ("inv", "Inversiones y movimientos internos", ["coberturas_a3", "rend_fci", "inversiones", "internos"]),
    ("dif", "Diferencia de cambio registrada", ["dif_cambio"]),
]


def _caja(hoy: str, meses: int = 3) -> dict:
    """Caja de la Dirección: real del mayor hasta el último día cargado y proyectado (caja por causa) después, día por día,
    desde el primer día del mes de hoy hasta el fin del tercer mes siguiente. USD (la fuente guarda centavos)."""
    J = json.loads((RAIZ / "datos" / "tesoreria_multiescala" / "caja_multiescala.json").read_text(encoding="utf-8"))
    d0 = dt.date.fromisoformat(hoy).replace(day=1)
    y, m = d0.year, d0.month + meses + 1
    y, m = y + (m - 1) // 12, (m - 1) % 12 + 1
    d1 = dt.date(y, m, 1) - dt.timedelta(days=1)
    dias = [(d0 + dt.timedelta(days=i)).isoformat() for i in range((d1 - d0).days + 1)]
    ur = J["ultimo_real"]
    nombres = {f["id"]: f["nombre"] for f in J["filas_def"]}
    filas = []
    for gid, gn, ids in GRUPOS_CAJA:
        sub = []
        for i in ids:
            v = [((J["real"] if d <= ur else J["proyectado"]).get(i, {}).get(d, 0) or 0) / 100 for d in dias]
            sub.append({"id": i, "n": nombres.get(i, i), "v": [round(x, 2) for x in v]})
        filas.append({"id": gid, "n": gn, "sub": sub, "v": [round(sum(x["v"][k] for x in sub), 2) for k in range(len(dias))]})
    prev = (d0 - dt.timedelta(days=1)).isoformat()
    SR = J["saldo_real"]
    ini = (SR.get(prev) if prev in SR else SR[max(k for k in SR if k <= prev)]) / 100
    return {"dias": dias, "ultimo_real": ur, "foto": J["foto"], "saldo_inicial": ini, "minima": J["caja_minima_cent"] / 100, "filas": filas,
            "fuente": "Caja multiescala: real del mayor de Clarion (bancos, caja, fondos y comitentes, sin cartera de cheques) y proyección de la caja por causa"}


def construir() -> dict:
    from tesoreria import posicion_optima as PO
    O = PO.leer()
    CB = O.get("cobertura_balance") or {}
    rub = CB.get("por_rubro") or []
    cxc = _suma(rub, "Cuentas a cobrar en dólares", "Gestión judicial (cuentas en dólares)", "Previsión para incobrables (sobre cuentas en dólares)",
                "Cobranzas con tipo de cambio ya fijado")
    cxp = -_suma(rub, "Cuentas a pagar en dólares (proveedores)", "Pagos a proveedores con tipo de cambio (a imputar)")
    deuda = -_suma(rub, "Préstamos en dólares", "Provisiones de granos y de canje (en dólares)", "Dividendos a pagar", "Otras deudas en dólares")
    merc = CB.get("mercaderia_usd", 0)
    caja_usd = _suma(rub, "Caja, bancos y comitentes en dólares", "Otros créditos en dólares")
    pos_pesos = CB.get("posicion_pesos_neta_usd", 0)
    caja_a_usd = CB.get("caja_que_pasa_a_dolares_usd", 0)
    resto = CB.get("posicion_en_pesos_que_queda_usd", 0)
    cub = {c["cubierto"]: c for c in CB.get("cubrir_con_futuro", [])}
    otros_usd = _suma(rub, "Provisiones de ingresos en dólares (rebates a cobrar)")
    vale_usd = cxc + merc + caja_usd + otros_usd
    debe_usd = cxp + deuda
    reglas = [
        {"id": "R1", "titulo": "Lo que vale dólares cubre lo que debemos en dólares",
         "activo": {"n": "Cuentas a cobrar en USD + mercadería + caja y otros créditos en USD", "usd": round(vale_usd),
                    "detalle": {"cuentas_a_cobrar": round(cxc), "mercaderia": round(merc), "caja_y_otros": round(caja_usd + otros_usd)}},
         "pasivo": {"n": "Proveedores, bancos, provisiones de granos y canje y dividendos en USD", "usd": round(debe_usd),
                    "detalle": {"proveedores": round(cxp), "bancos_y_otras": round(deuda)}},
         "holgura": round(vale_usd - debe_usd), "cumple": vale_usd >= debe_usd,
         "mercaderia_metodo": CB.get("mercaderia_metodo"),
         "clientes_vs_proveedores": {"cobrar": round(cxc), "pagar": round(cxp), "diferencia": round(cxc - cxp),
                                     "nota": "Dato, no regla: en precampaña es negativa porque se compra antes de vender."}},
        {"id": "R2", "titulo": "La mercadería cubre la deuda financiera en dólares",
         "activo": {"n": "Mercadería con precio de lista en USD", "usd": round(merc)},
         "pasivo": {"n": "Préstamos, provisiones de granos y canje y dividendos en USD", "usd": round(deuda)},
         "holgura": round(merc - deuda), "cumple": merc >= deuda},
        {"id": "R3", "titulo": "La posición neta en pesos se cubre con dólares según el modelo",
         "activo": {"n": "Posición neta en pesos (cheques, créditos y caja en pesos − deudas en pesos)", "usd": round(pos_pesos)},
         "pasivo": {"n": "Cubierta hoy (caja en USD asignada + futuros)", "usd": 0},
         "holgura": round(-pos_pesos), "cumple": pos_pesos <= 0,
         "propuesta": {"caja_a_dolares": round(caja_a_usd), "futuro_a3": round(resto),
                       "cola_sin_cubrir": cub.get(0.0, {}).get("peor_5pct_usd"), "cola_cubierta": cub.get(1.0, {}).get("peor_5pct_usd"),
                       "comision": cub.get(1.0, {}).get("costo_comision_usd"), "garantia": cub.get(1.0, {}).get("garantia_inmovilizada_usd")}},
    ]
    # ---- variables y ponderación
    D = O["devaluacion"]
    V, CO = O.get("variables_hoy", {}), D.get("coeficientes_modelo", {})
    NOMV = {"brecha": "Brecha cambiaria", "embi_k": "Riesgo país", "d_embi3_k": "Cambio del riesgo país (3 m)", "tasa_real": "Tasa real en pesos",
            "inflacion": "Inflación mensual", "desalineo_tcr": "Atraso cambiario (TCR)", "emae_yoy": "Actividad (EMAE)",
            "eleccion_6m": "Elección en 6 meses", "dev_pasada3": "Devaluación últimos 3 m"}
    # empuje de cada variable = coef × (hoy − promedio 2014→hoy): puntos de devaluación a 3 meses contra un trimestre normal.
    # base (trimestre normal) + Σ empujes = lo que ve el modelo entrenado (una de las seis miradas del pronóstico).
    MU = D.get("promedio_historico") or {}
    variables = [{"id": k, "n": NOMV[k], "valor": V.get(k), "prom": MU.get(k), "coef": CO.get(k),
                  "aporte": (CO.get(k) or 0) * ((V.get(k) or 0) - (MU.get(k) or 0))} for k in NOMV]
    modelo_desc = {"base": D.get("base_modelo"), "modelo_3m": D.get("modelo_3m"), "peso": D["fuentes_a_3_meses"].get("modelo", {}).get("peso"),
                   "entrenamiento": D.get("entrenamiento")}
    fuentes = [{"id": k, "dev3": v["dev"], "peso": v["peso"]} for k, v in D["fuentes_a_3_meses"].items()]
    # ---- ROIC de 12 meses, hoy y propuesta
    Q = json.loads((RAIZ / "pentagono" / "datos" / "porque.json").read_text(encoding="utf-8"))
    t = Q["t"]
    f = [z for z in Q["filas"] if z["clave"] == "12m"][-1]
    K, Vt = f["K"], f["ventas"]
    pp = lambda c: (1 - t) * c / K  # noqa: E731   aporte al ROIC de una causa antes de impuesto (M USD)
    rep_h = {k: f["causas"][k] for k in Q["rep"]}
    nor_h = {k: f["causas"][k] for k in Q["norep"]}
    dias = O["dias"]
    costo_cub_anual = (cub.get(1.0, {}).get("esperado_usd", 0) or 0) * 365 / dias / 1e6
    # rendimiento esperado de la caja excedente en dólares invertidos, neto del costo de moverse (lo que perdían los pesos de esa caja
    # ya no está en la remedición de la propuesta: sumar la «mejora» lo contaría dos veces)
    mejora_caja_anual = (O["optimizacion"].get("optimo", {}).get("esperado_usd", 0) or 0) * 365 / dias / 1e6
    meta_bonif = META_BONIF * f["ventas_insumos"] - f["bonificaciones"]
    rep_p = dict(rep_h)
    rep_p["Servicios y bonificaciones"] = rep_h["Servicios y bonificaciones"] + meta_bonif
    nor_p = dict(nor_h)
    nor_p["Remedición en pesos"] = costo_cub_anual
    nor_p["Intereses en pesos"] = nor_h["Intereses en pesos"] + mejora_caja_anual

    def roic(rep, nor):
        r, n = sum(pp(v) for v in rep.values()), sum(pp(v) for v in nor.values())
        return {"repetible": r, "no_repetible": n, "total": r + n, "eva_repetible": (r - f["wacc"]) * K, "eva": (r + n - f["wacc"]) * K,
                "causas_rep": {k: {"musd": v, "pp": pp(v), "pct_venta": v / Vt} for k, v in rep.items()},
                "causas_norep": {k: {"musd": v, "pp": pp(v), "pct_venta": v / Vt} for k, v in nor.items()}}
    corr = {k: {vid: x["r"] for vid, x in d.items() if x.get("r") is not None} for k, d in Q["correlaciones"].items() if k in Q["norep"]}
    varn = {v[0]: v[1] for v in Q["variables"]}
    macro_ult = [z for z in Q["filas"] if z.get("macro")][-1]
    out = {
        "generado": dt.datetime.now().isoformat(timespec="seconds"), "hoy": O["hoy"], "hasta": O["hasta"], "dias": dias,
        "tc": O["mercado"]["spot"], "reglas": reglas, "variables": variables, "modelo_macro": modelo_desc, "fuentes": fuentes,
        "devaluacion": {k: D[k] for k in ("media_3m_combinada", "prob_salto_3m", "prob_salto_historica_3m", "umbral_salto")},
        "al_horizonte": D["al_horizonte"],
        "mercado": O["mercado"], "reparto": O["reparto"], "optimizacion": O["optimizacion"],
        "alternativas": O["alternativas_financieras"], "posicion": {"pesos": pos_pesos, "dolares_monetarios": CB.get("dolares_monetarios_netos_usd"),
                                                                    "mercaderia": merc, "neta_dolares": CB.get("posicion_dolares_neta_usd"), "caja_usd": caja_usd},
        "sensibilidad": CB.get("sensibilidad"), "historia_posicion": CB.get("historia"),
        "roic": {"periodo": f["lbl"], "K": K, "ventas": Vt, "wacc": f["wacc"], "t": t, "hoy": roic(rep_h, nor_h), "propuesta": roic(rep_p, nor_p),
                 "supuestos_propuesta": {
                     "bonificaciones": f"Bonificaciones a la meta de {META_BONIF:.1%} de la venta de insumos: +{meta_bonif:.2f} M USD antes de impuesto (hoy {f['bonificaciones']:.2f} M = {f['bonificaciones'] / f['ventas_insumos']:.1%}).",
                     "remedicion": f"Remedición = costo esperado de la posición en pesos cubierta, anualizado: {costo_cub_anual:.2f} M USD (hoy en 12 meses: {nor_h['Remedición en pesos']:.2f} M).",
                     "caja": f"Caja excedente en dólares invertidos: +{mejora_caja_anual:.2f} M USD por año (rendimiento esperado neto del costo de moverse, anualizado; la pérdida que evita ya sale de la remedición).",
                     "resto": "Tenencia de stock, licuación y provisión de rebates quedan como en los 12 meses: dependen de la macro, no de la posición."}},
        "negocio": _negocio(f, Q),
        "caja": _caja(O["hoy"]),
        "macro_correlaciones": corr, "macro_nombres": varn, "macro_ultimo_ejercicio": {"ejercicio": macro_ult["lbl"], **(macro_ult.get("macro") or {})},
        "metodo": __doc__,
    }
    return out


if __name__ == "__main__":
    o = construir()
    for r in o["reglas"]:
        print(r["id"], r["activo"]["usd"], r["pasivo"]["usd"], r["holgura"], r["cumple"])
    for k in ("hoy", "propuesta"):
        z = o["roic"][k]
        print(k, f"rep {z['repetible']:.2%} norep {z['no_repetible']:.2%} total {z['total']:.2%} eva_rep {z['eva_repetible']:.2f} eva {z['eva']:.2f}")
    print(o["roic"]["supuestos_propuesta"])
