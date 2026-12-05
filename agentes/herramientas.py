"""Herramientas de los agentes: leen de los módulos de la plataforma (con el perfil de acceso del puesto) y registran
propuestas y dictámenes. Ninguna escribe en el ERP: la réplica es de sólo lectura y las acciones quedan en la bandeja.

Cada herramienta = (esquema para la API, función(ctx, **entrada) → dict, módulo de la plataforma que necesita).
ctx: {"agente", "plantel", "doa", "corrida", "usuario", "delegar"}.
"""
from __future__ import annotations

import datetime as dt
import json

from . import almacen as A
from . import plantel as P

MAX_SALIDA = 30000      # 26/11: más alto para que el verificador encuentre las cifras de historias largas


# Herramientas sin módulo de la plataforma que cualquier puesto puede usar (si están en su lista): agregados de la empresa,
# mercado público, biblioteca, normativa y las de la bandeja. Toda otra herramienta sin módulo queda NEGADA (deny by default).
ABIERTAS = {"escala_autorizaciones", "listar_propuestas", "registrar_propuesta", "dictaminar", "delegar", "plan_valor_unidad", "causas_roic",
            "plan_caja", "compromisos_caja", "clasificar_compromisos", "proponer_plan_caja", "temario_directorio", "guardar_temario",
            "historia_ejercicios", "porque_roic", "macro_historia", "historia_mensual", "mercado_dolar", "mercado_granos", "macro_hoy",
            "proyecciones", "conocimiento_jpr", "fuentes_publicas", "pantalla_tablero",
            "api_tablero",          # controla el módulo de cada ruta adentro (conocimiento.api_tablero)
            "legislacion_buscar", "legislacion_leer", "legislacion_vigencia", "legislacion_novedades", "legislacion_indice_facpce"}


def _permitido(agente: dict, modulo: str | None, nombre: str | None = None) -> bool:
    """El agente ve lo mismo que vería la persona del puesto: perfil sugerido del catálogo → permisos del perfil.
    Sin módulo: sólo si la herramienta está en ABIERTAS (nombre=None lo usan los controles internos que ya pasan un módulo)."""
    if modulo is None:
        return nombre is None or nombre in ABIERTAS
    if modulo in ("organizacion",):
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
VIGENCIA_COSTO_CAPITAL = "2026-11-20"   # corridas anteriores: WACC 17,15 % (y antes 18,29 %), cifras de EVA viejas


def costo_capital() -> dict:
    """Costo de tener 1 USD inmovilizado un año: WACC de todas las fuentes del último ejercicio cerrado, con el costo EFECTIVO de
    cada fuente medido en el ERP (financiamiento/medir.py: cartera real de préstamos con los de tasa 0 subsidiados por Corteva y
    otros proveedores; cada plan de compra a su tasa). Lee la serie guardada (rentabilidad/roic_descompuesto.json), la misma que
    usa config.py, para que el agente nunca vea una cifra distinta de la del resto de la plataforma."""
    import config as C
    k = C.COSTO_CAPITAL
    fuentes = {}
    try:
        x = [f for f in json.load(open(C.__file__.replace("config.py", "rentabilidad/roic_descompuesto.json"), encoding="utf-8")) if f.get("wacc")][-1]
        fuentes = {"pesos": {"patrimonio": x["w_eq"], "bancos": x["w_banco"], "proveedores_con_costo": x["w_prov_con"], "proveedores_sin_costo": x["w_prov_sin"]},
                   "costos": {"patrimonio_ke": x["ke"], "bancos_kd": x["kd"], "bancos_fuente": x.get("fuente_kd"),
                              "proveedores_con_costo": x["i_prov"], "proveedores_fuente": x.get("fuente_prov")}}
    except Exception:  # noqa: BLE001
        pass
    return {"ejercicio": k["ej"], "wacc": round(k["wacc"], 4), "wacc_fuentes_con_costo": round(k["wacc_cc"], 4), "ke": round(k["ke"], 4),
            "kd_bancos": round(k["kd"], 4), "tasa_impuesto": C.TASA_IMPUESTO, "vigente_desde": VIGENCIA_COSTO_CAPITAL, **fuentes,
            "uso": "Efecto anual en el EVA de liberar capital = capital liberado × wacc; de cortar ventas = − margen perdido × (1 − tasa_impuesto). "
                   "Para poner precio al plazo o evaluar una inversión marginal usá wacc_fuentes_con_costo. Nunca uses 17 % ni 18 %: son mediciones viejas."}


def posicion_caja(ctx) -> dict:
    from tesoreria import servicio as S
    r = S.resumen()
    if not r.get("ok"):
        return {"error": r.get("error", "Sin foto de tesorería.")}
    claves = ("fecha_foto", "tc", "disponible", "inversiones", "cheques_terceros", "cheques_propios", "granos_a_cobrar", "granos_a_pagar",
              "posicion_neta", "caja_minima", "saldo_minimo", "fecha_saldo_minimo", "necesidad_financiamiento", "dias_bajo_caja_minima",
              "top_sucursales")
    out = {k: r.get(k) for k in claves}
    try:   # 29/11/2026: la única cifra de caja de DESAB (pentagono/posicion_oficial.py + parametros_caja.py); citar ésta
        from pentagono import posicion_oficial as _PO
        out = {"posicion_oficial": _PO.resumen_cfo(), **out}
    except Exception as e:  # noqa: BLE001
        out["posicion_oficial"] = {"error": f"{type(e).__name__}: {e}"}
    out["aviso"] = ("Citá sólo posicion_oficial (necesidad, saldo mínimo y plan óptimo): las demás cifras de abajo son insumos. "
                    "El saldo mínimo y la necesidad de esta foto vienen del flujo de 6 meses anterior. Para decidir, usá la caja multiescala "
                    "validada (abajo): deudores, proveedores, cheques y préstamos cotejados con el mayor el 22/11/2026.")
    try:                                      # caja del EJ27 día por día validada contra el mayor (tesoreria/caja_multiescala.py)
        import pathlib as _pl
        M = json.load(open(_pl.Path(__file__).parent.parent / "datos" / "tesoreria_multiescala" / "caja_multiescala.json", encoding="utf-8"))
        sp = M["saldo_proyectado"]
        fin = {}
        for d, v in sp.items():
            fin[d[:7]] = v
        # mínimo del saldo validado (caja + bancos, real hasta ayer y proyectado desde hoy), no el del motor causal, que parte
        # sólo de los bancos de la foto (29/11/2026: el −6,19 M leído como «multiescala» era el causal; el validado daba −5,33 M)
        fut = {d: v for d, v in sp.items() if d > M["ultimo_real"]}
        dmin = min(fut, key=fut.get) if fut else None
        minimo = {"fecha": dmin, "usd": round(fut[dmin] / 100)} if dmin else M["causal"]["minimo"]
        out["caja_multiescala"] = {"generado": M["generado"], "ultimo_real": M["ultimo_real"], "minimo": minimo,
                                   "minimo_motor_causal_solo_bancos": M["causal"]["minimo"],
                                   "detalle_revision": "/api/pentagono/caja-unidades (proyección corregida, por unidad y plan)",
                                   "dias_bajo_caja_minima": M["causal"]["dias_bajo_minimo"], "caja_minima": M["caja_minima_cent"] / 100,
                                   "saldo_fin_de_mes": {m: round(v / 100) for m, v in sorted(fin.items())},
                                   "nota": "USD. Sin financiamiento nuevo ni renovaciones; la deuda sale del cronograma validado (5,48 M al 21/11)."}
    except Exception as e:  # noqa: BLE001
        out["caja_multiescala"] = {"error": str(e)}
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


GRADOS_PD = {"A": .001, "B": .013, "C": .033, "D": .092, "E": .20}     # los del cotizador (modelo de riesgo de clientes)
LGD_PRECIO = 0.23                                                    # pérdida dado el incumplimiento medida, una vez por factura


def _bi(nombre: str) -> dict:
    import rentabilidad
    p = rentabilidad.BI / "costo" / nombre
    return json.load(open(p, encoding="utf-8")) if p.exists() else {}


def resumen_comercial(ctx, region: int) -> dict:
    """Vendedores de la región con venta de 12 meses (ERP) y su contribución del motor de mix (EJ26). Sin nombres."""
    import clientes as C
    from clientes import vendedores as V
    region = ctx["agente"].get("region") or int(region)
    mm = _bi("motor_mix.json")
    det = {d["id_vend"]: d for d in (mm.get("incentivos") or {}).get("detalle", [])}
    filas, tot = [], {"venta_12m": 0.0, "margen": 0.0, "bonif": 0.0, "contribucion": 0.0, "eva": 0.0}
    for v in V.lista(C._ej_int)["vendedores"]:
        if v["region"] != region:
            continue
        d = det.get(v["id"], {})
        filas.append({"vendedor": v["id"], "venta_12m": round(v["vta12"]), "clientes": v["clientes"], "clientes_facturados": v["clientes_fact"],
                      "margen_ej26": round(d.get("margen", 0)), "bonif_ej26": round(d.get("bonif", 0)), "costo_evitable_ej26": round(d.get("evitable", 0)),
                      "contribucion_ej26": round(d.get("contrib", 0)), "eva_ej26": round(d.get("eva_comp", 0))})
        tot["venta_12m"] += v["vta12"]; tot["margen"] += d.get("margen", 0); tot["bonif"] += d.get("bonif", 0)
        tot["contribucion"] += d.get("contrib", 0); tot["eva"] += d.get("eva_comp", 0)
    filas.sort(key=lambda f: f["eva_ej26"])
    return {"region": region, "vendedores": len(filas), "totales_usd": {k: round(v) for k, v in tot.items()}, "por_vendedor": filas,
            "empresa": {"pedidos_chicos": {k: (mm.get("pedidos") or {}).get(k) for k in ("chicos", "ventas_chicos", "eva_chicos", "clientes_con_chicos")},
                        "plazas_a_revisar": (mm.get("valor") or {}).get("plazas_revisar")},
            "nota": "Contribución = margen + bonificaciones − costo evitable de servir (motor de mix, EJ26). EVA con costeo por actividad. "
                    "Los vendedores se identifican por número."}


def politica_plazo(ctx) -> dict:
    """Cuánto recargo por plazo se cobra y cuánto correspondía (cosecha y canje, EJ24–26) y la regla vigente."""
    cc, k = _bi("cosecha_canje.json"), costo_capital()
    t = cc.get("total") or {}

    def res(x):
        return {c: (round(x[c]) if isinstance(x.get(c), (int, float)) else x.get(c)) for c in
                ("ventas_usd", "clientes", "plazo_pactado", "dias_cobro", "recargo_cobrado", "recargo_debido", "faltante", "faltante_neto_sobreprecio", "eva_usd")}
    return {"regla": "Recargo = costo de capital × días/365 + probabilidad de mora del grado × 23 %, una vez por factura a crédito (regla de la lista de precios por plazo). "
                     "La cosecha se cobra igual que cualquier plazo. En el canje: quintales = (contado + recargo) ÷ futuro de la posición de cosecha neto de gastos, "
                     "y se vende el futuro al firmar.",
            "costo_capital": k, "wacc_de_la_lista": wacc_precio(), "probabilidad_mora_por_grado": GRADOS_PD, "perdida_dado_incumplimiento": LGD_PRECIO,
            "tasa_implicita_cobrada": (cc.get("tasa_implicita_total") or {}).get("tasa"), "sobreprecio_canje": cc.get("sobreprecio_canje"),
            "ejercicios": cc.get("ejercicios"), "tramo_cosecha_y_canje": res(t.get("tramo") or {}), "solo_canje": res(t.get("solo_canje") or {}),
            "resto_a_plazo": res(t.get("resto_plazo") or {}), "tasa_implicita_por_ejercicio": {e: v.get("tasa_implicita") for e, v in (cc.get("por_ej") or {}).items()}}


def wacc_precio() -> float:
    """Tasa con la que se arma la lista de precios por plazo: desde el 09/11/2026, el WACC de las fuentes CON costo (patrimonio, bancos y
    proveedores que cobran interés; sin los proveedores gratuitos, que no se pueden ofrecer al cliente). Antes era el 18,29 % de
    valuacion/costo_capital.json."""
    import config as C
    return float(C.WACC_CON_COSTO)


def calcular_recargo(ctx, monto_usd: float, dias: int, grado: str) -> dict:
    k = wacc_precio()
    pd = GRADOS_PD.get(grado.upper(), GRADOS_PD["E"])
    fin = k * max(0, dias) / 365                      # tasa simple, como la lista de precios por plazo
    riesgo = pd * LGD_PRECIO if dias > 0 else 0.0
    return {"monto_contado": monto_usd, "dias": dias, "grado": grado.upper(), "recargo_financiero_pct": round(fin, 5), "recargo_riesgo_pct": round(riesgo, 5),
            "recargo_total_pct": round(fin + riesgo, 5), "precio_a_plazo": round(monto_usd * (1 + fin + riesgo), 2),
            "recargo_usd": round(monto_usd * (fin + riesgo), 2), "nota": "Misma regla que la lista de precios por plazo; no incluye impuestos ni costos de cobranza."}


def posicion_granos(ctx) -> dict:
    """Exposición de granos con precio, canje esperado, % cubierto, propuesta de cobertura y contratos a fijar vencidos."""
    import datetime as _dt
    from granos import cobertura as COB
    from granos import posiciones as GP
    r = COB.resumen()
    p = COB.parametros()
    E = COB.exposicion(GP.foto_erp(False), p)
    prop = COB.propuesta(E, p, "campaña")
    hoy = _dt.date.today().isoformat()
    pend = lambda c: c.get("t_sin_fijar_pend") or c.get("t_precio_pend") or 0  # noqa: E731
    venc = [c for c in E["contratos"] if c.get("abierto") and c.get("tipo") == "a fijar" and c.get("fijacion_hasta") and c["fijacion_hasta"] < hoy and pend(c) > 0]
    return {"resumen": {k: r.get(k) for k in ("fecha_ajuste", "precios", "toneladas_comprometidas", "canje_esperado_t", "canje_esperado_usd",
                                              "exposicion_abierta_usd", "exposicion_abierta_abs_usd", "exposicion_por_cereal", "avisos")},
            "propuesta_cobertura": [{k: f.get(k) for k in ("cereal", "lado", "simbolo", "contratos", "t", "abierta", "costo", "costo_t", "nota")}
                                    for f in ((prop or {}).get("filas") or [])],
            "contratos_a_fijar_vencidos": {"cantidad": len(venc), "t_pendientes": round(sum(pend(c) for c in venc), 1),
                                           "muestra": [{k: c.get(k) for k in ("nro", "cereal", "cosecha", "fijacion_hasta", "t_sin_fijar_pend", "exportador")} for c in venc[:15]]},
            "nota": "Exposición en toneladas y USD a precio de A3. Canje esperado = cobros en granos de clientes con canje."}


def informe_granos(ctx) -> dict:
    """Resultado histórico de Granos, comisión, carry y reglas (informe de granos de la plataforma)."""
    import pathlib
    p = pathlib.Path(__file__).resolve().parent.parent / "informes" / "datos" / "granos.json"
    g = json.load(open(p, encoding="utf-8")) if p.exists() else {}
    claves = ("periodo", "resultado_granos_M_EJ13_26", "ventas_granos_M_EJ13_26", "pct_ventas_medio", "t_vendidas_con_precio_EJ16_26", "usd_por_t_EJ16_26",
              "desvio_cierre_cosecha_ponderado", "margen_fijacion_venta_menos_compra_usd_t", "canje_kilos_fijos_sin_cobertura_M_EJ16_26",
              "canje_kilos_fijos_con_futuro_M_EJ21_26", "carry_casos", "carry_casos_positivos", "carry_neto_medio_usd_t")
    ult = [{k: v for k, v in r.items() if k in ("ej", "ventas_granos_M", "resultado_granos_M", "t_lpg_consignacion", "usd_por_t", "eva_M_cap15d")}
           for r in (g.get("series_por_ej") or [])[-5:]]
    return {**{k: g.get(k) for k in claves}, "ultimos_ejercicios": ult,
            "equilibrio": {"estructura_musd": 1.03, "estructura_evitable_musd": 0.69, "comision_bruta_usd_t": 3.49, "comision_neta_usd_t": 2.15,
                           "margen_por_liquidacion_usd": 249, "costo_evitable_por_liquidacion_usd": 307, "costo_completo_por_liquidacion_usd": 457,
                           "eva_incremental_musd": -0.17, "eva_completo_musd": -0.39, "t_equilibrio_evitable": 220000, "t_equilibrio_completo": 330000,
                           "nota": "27/11/2026, EJ26: 136 mil t en 2.259 liquidaciones (certificados_c tipo P). La vendedora se lleva el 38,6 % de la comisión "
                                   "(cta 5.1.02.02.004.004 sobre 4.1.02.02.001.003). Estructura del Pentágono (12 m a oct-26): propia 0,638 + amortizaciones 0,056 "
                                   "+ central 0,339. Los 1,96 M anteriores cargaban 0,88 M de IIBB sobre el valor del grano; en consignación grava la comisión. "
                                   "Cargo fijo de 150 USD por liquidación: EVA incremental +0,05 M. Script DESAB/docs/granos_por_cereal/granos_cereal.py."},
            "reglas": ["Granos opera en consignación (LPG tipo 2): gana comisión y servicios, no diferencial de precio.",
                       "A la cosecha se vende; sólo se guarda con el futuro vendido y carry > costo de capital × días/365 + almacenaje.",
                       "Canje en kilos fijos: se cubre con futuro el mismo día. Nunca grano sin cubrir por devaluación.",
                       "El plazo del canje se cobra aparte con el recargo: no paga la estructura de Granos."]}


def wacc_oficial(defecto: float = 0.0769) -> float:
    """WACC oficial del último ejercicio cerrado, de la serie del Pentágono (misma fuente que /api/pentagono/cifras)."""
    try:
        from pentagono import cifras as _cf
        ej = (_cf.serie().get("ejercicios") or [{}])[-1]
        return float(ej.get("wacc") or defecto)
    except Exception:
        return defecto


def granos_por_cereal(ctx) -> dict:
    """Granos por cereal (EJ26) contra su estructura con tres bases de costo, y el cargo fijo por liquidación. Mismas cifras y método
    que DESAB/docs/granos_por_cereal/granos_cereal.py (27/11/2026)."""
    neto = 1 - 276.8 / 717.8                                  # la vendedora se lleva el 38,6 % de la comisión
    margen, propia, amort, central, kap, t = 0.563e6, 0.638e6, 0.056e6, 0.339e6, 0.952e6, 0.35
    k = wacc_oficial()                                         # WACC oficial del último ejercicio (fuente única), no la tasa del 27/11
    kt = f"{k * 100:.2f} %".replace(".", ",")
    C = {"Soja": (50635, 316.5, 236209, 958), "Maíz": (61804, 180.5, 162387, 791), "Trigo": (18602, 186.6, 51749, 348),
         "Girasol": (4542, 343.2, 23326, 146), "Otros": (653, 260.0, 2080, 16)}
    tt = sum(v[0] for v in C.values()); n = sum(v[3] for v in C.values()); com = sum(v[2] for v in C.values())
    serv_t = (margen - com * neto) / tt
    bases = {}
    for clave, nom, est in (("evitable", "Evitable: estructura propia + amortizaciones", propia + amort),
                            ("completa", "Completa: con la parte de la central", propia + amort + central),
                            ("costeo_anterior", "Costeo anterior 1,96 M (IIBB sobre el valor del grano, mal asignado)", 1.96e6)):
        cl = est / n
        filas, tot = [], 0.0
        for c, (tn, precio, cm, liq) in C.items():
            m = cm * neto + serv_t * tn
            capital = kap * tn / tt
            eva = (m - cl * liq) * (1 - t) - k * capital
            tot += eva
            filas.append({"cereal": c, "t": tn, "liquidaciones": liq, "precio_usd_t": precio, "comision_bruta_usd": cm,
                          "comision_neta_usd": round(cm * neto), "servicios_usd": round(serv_t * tn), "margen_usd": round(m),
                          "margen_por_liq_usd": round(m / liq), "costo_por_liq_usd": round(cl), "capital_usd": round(capital),
                          "eva_musd": round(eva / 1e6, 3),
                          "op_eva": f"({m/1e3:,.0f} mil − {cl:,.0f} × {liq}) × (1 − 35 %) − {kt} × {capital/1e3:,.0f} mil = {eva/1e6:+.3f} M"})
        bases[clave] = {"nombre": nom, "estructura_usd": round(est), "costo_por_liq_usd": round(cl), "eva_total_musd": round(tot / 1e6, 3),
                        "t_para_eva_cero": round(tt + (-tot / (1 - t)) / 3.1), "cereales": filas}
    cargo = [{"cargo_usd_liq": cf, "eva_musd": round(((margen + cf * n - propia - amort) * (1 - t) - k * kap) / 1e6, 3),
              "op": f"(0,563 M + {cf} × {n} − 0,694 M) × 0,65 − {kt} × 0,952 M"} for cf in (0, 50, 100, 150, 200)]
    return {"periodo": "EJ26 (t, liquidaciones, comisión por cereal) y 12 meses a oct-26 (margen y estructura del Pentágono)",
            "totales": {"t": tt, "liquidaciones": n, "comision_bruta_usd": com, "comision_bruta_usd_t": round(com / tt, 2),
                        "comision_neta_usd_t": round(com * neto / tt, 2), "servicios_usd_t": round(serv_t, 2), "margen_usd": margen,
                        "margen_por_liq_usd": round(margen / n), "parte_vendedora": round(1 - neto, 3), "capital_usd": kap,
                        "costo_capital": k, "tasa_impuesto": t},
            "estructura_usd": {"propia": propia, "amortizaciones": amort, "central": central, "evitable": propia + amort, "completa": propia + amort + central,
                               "iibb_mal_asignado_en_costeo_anterior": round(1.96e6 - propia - amort - central)},
            "bases": bases, "cargo_fijo_por_liquidacion": cargo,
            "formulas": {"margen_cereal": "comisión bruta × (1 − 38,6 %) + servicios 1,99 USD/t × t",
                         "eva": f"(margen − costo por liquidación × liquidaciones) × (1 − 35 %) − {kt} (WACC oficial) × capital",
                         "t_para_eva_cero": "t actuales + (−EVA ÷ 0,65) ÷ 3,1 USD/t que deja cada t nueva"},
            "fuentes": "Clarion certificados_c (liquidaciones primarias tipo P, EJ26); mayor EJ26 cuentas 4.1.02.02.001.003 y 5.1.02.02.004.004; "
                       "Pentágono negocios.json (12 m a oct-26). En consignación el IIBB grava la comisión, no el valor del grano."}


# ------------------------------------------------------------------ Clarion completo (réplica de sólo lectura): para BUSCAR el dato
# que ninguna herramienta trae, antes de decir que no está. Misma conexión READ ONLY y el mismo validador de SQL de la plataforma.
CLARION_MAX_FILAS = 200


def _sql_texto(x: str) -> str:
    return str(x or "").replace("\\", "").replace("'", "''")[:80]


def clarion_buscar(ctx, texto: str) -> dict:
    """Tablas y columnas de Clarion cuyo nombre contiene el texto (p. ej. «comision», «certificado», «cereal»), con las filas estimadas."""
    from estados import erp
    from . import guardia_sql as G
    t = _sql_texto(texto)
    r = erp.consultar("SELECT c.TABLE_NAME, GROUP_CONCAT(c.COLUMN_NAME ORDER BY c.ORDINAL_POSITION SEPARATOR ', '), MAX(t.TABLE_ROWS) "
                      "FROM information_schema.COLUMNS c JOIN information_schema.TABLES t ON t.TABLE_SCHEMA=c.TABLE_SCHEMA AND t.TABLE_NAME=c.TABLE_NAME "
                      f"WHERE c.TABLE_SCHEMA=DATABASE() AND (c.TABLE_NAME LIKE '%{t}%' OR c.COLUMN_NAME LIKE '%{t}%') "
                      "GROUP BY c.TABLE_NAME ORDER BY MAX(t.TABLE_ROWS) DESC LIMIT 40")
    return {"texto": texto, "tablas": [{"tabla": a, "columnas_que_coinciden_o_todas": (b or "")[:600], "filas_estimadas": n} for a, b, n in r["filas"]
                                       if not G._prohibida(a)],
            "nota": "Seguí con clarion_describir(tabla) y clarion_consultar(sql). Si el nombre de la tabla coincide se listan sus primeras columnas."}


def clarion_describir(ctx, tabla: str) -> dict:
    """Columnas de una tabla de Clarion (tipo y clave) y 3 filas de muestra."""
    from estados import erp
    from . import guardia_sql as G
    t = _sql_texto(tabla)
    if G._prohibida(t):
        return {"error": f"La tabla «{tabla}» no se puede leer (seguridad, usuarios, sesiones, registros o mensajería)."}
    cols = erp.consultar("SELECT COLUMN_NAME, COLUMN_TYPE, COLUMN_KEY, COLLATION_NAME FROM information_schema.COLUMNS "
                         f"WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='{t}' ORDER BY ORDINAL_POSITION")["filas"]
    if not cols:
        return {"error": f"No existe la tabla «{tabla}» en Clarion. Buscala con clarion_buscar."}
    m = erp.consultar(f"SELECT * FROM `{t}` LIMIT 3")
    filas_m, ocultas = G.enmascarar(m["columnas"], [[str(v)[:60] if v is not None else None for v in f] for f in m["filas"]],
                                    {"personas": bool(G.TABLA_PERSONAS.search(t))})
    return {"tabla": tabla, "columnas": [{"columna": a, "tipo": b, "clave": c, "collation": d} for a, b, c, d in cols],
            "muestra": {"columnas": m["columnas"], "filas": filas_m}, **({"columnas_reservadas": ocultas} if ocultas else {}),
            "nota": "Si un JOIN entre tablas falla por collation, usá CONVERT(col USING utf8mb4) en los dos lados."}


def clarion_consultar(ctx, sql: str, para_que: str) -> dict:
    """SELECT de sólo lectura sobre la réplica de Clarion (agregá en SQL: SUM, GROUP BY; como máximo 200 filas)."""
    from estados import erp
    from . import guardia_sql as G
    import time
    t0 = time.time()
    try:
        info = G.analizar(sql)                       # guardia: una sentencia de lectura, sin tablas prohibidas; qué enmascarar
        r = erp.consultar(sql, max_filas=CLARION_MAX_FILAS + 1)
    except Exception as e:  # noqa: BLE001
        return {"error": f"{type(e).__name__}: {e}", "sql": sql}
    filas, ocultas = G.enmascarar(r["columnas"], r["filas"][:CLARION_MAX_FILAS], info)
    return {"fuente": f"Clarion (réplica de sólo lectura, base gestion), consultada el {__import__('datetime').date.today():%d/%m/%Y}",
            "para_que": para_que, "sql": sql, "columnas": r["columnas"], "filas": filas,
            **({"columnas_reservadas": ocultas, "nota_reserva": "Datos personales reservados: identificá clientes y proveedores por su número."}
               if ocultas else {}),
            "recortada": len(r["filas"]) > CLARION_MAX_FILAS, "segundos": round(time.time() - t0, 1)}


def causas_resumen(ctx) -> dict:
    import causas
    a = causas.arbol()
    p = a["problema"]
    return {"problema": {k: p[k] for k in ("ej", "eva", "roic", "costo_neto", "K", "wacc")},
            "causas": [{"titulo": c["titulo"], "tesis": c["tesis"]} for c in a["causas"]],
            "soluciones": [{"t": s["t"], "eva_anual_central": s["eva"][1], "indicador": s["indicador"], "hoy": s["hoy"], "meta": s["meta"]} for s in a["soluciones"]],
            "cierre": a["cierre"], "nota": "M USD por año, después de impuestos."}


def plan_valor_unidad(ctx, unidad: str) -> dict:
    """Plan de creación de valor de una unidad de negocio (plan_valor/datos/unidades.json): EVA oficial de 12 meses, palancas con EVA, caja y
    riesgo (sin doble conteo por grupo), composición de EJ26 con costeo por actividad, proveedores y la historia de la operación."""
    import pathlib as _pl
    base = _pl.Path(__file__).parent.parent / "plan_valor" / "datos"
    U = json.load(open(base / "unidades.json", encoding="utf-8"))
    S = json.load(open(base / "supuestos.json", encoding="utf-8"))
    hojas = ["fito", "fert", "sem", "var"] if unidad == "ins" else [unidad]
    n_top, n_hist = (3, 2) if unidad == "ins" else (10, 6)            # cuatro rubros juntos: menos detalle para no recortar la salida
    out = {"generado": U["generado"], "wacc_eva": U["wacc"], "restricciones": S.get("restricciones_del_plan"),
           "precio": {"elasticidad": S["precio"]["elasticidad"]["valor"], "nota": S["precio"]["elasticidad"].get("nota")}, "hojas": {}}
    for h in hojas:
        o = U["optimos"].get(h) or {}
        c = (U["composicion"].get("EJ26") or {}).get(h) or {}
        pv = (U["proveedores"].get(h) or {}).get("2026") or {}
        out["hojas"][h] = {
            "nombre": U["nombres"].get(h, h), "eva_unidad_12m": o.get("eva_unidad_12m"), "eva_rep_12m": o.get("eva_rep_12m"),
            "roic_rep_12m": o.get("roic_rep_12m"),
            "palancas": o.get("palancas") if unidad != "ins" else [{k: p.get(k) for k in ("t", "eva", "caja", "grupo")} for p in o.get("palancas") or []],
            "eva_palancas_sin_doble_conteo": o.get("eva_palancas_sin_doble_conteo"),
            "caja_palancas": o.get("caja_palancas"), "lectura": o.get("lectura"),
            "composicion_ej26": {k: c.get(k) for k in ("ventas", "eva_lente", "cobro_mediano", "act_total", "act_chicos_total", "clientes_destructores",
                                                       "productos_bajo_minimo")} | {"productos_top": (c.get("productos_top") or [])[:n_top],
                                                                                    "clientes_ballena": {k: (c.get("clientes") or {}).get(k) for k in ("n", "pico_n", "pico_eva", "total_eva", "destruyen_n", "destruyen_eva")}},
            "proveedores_ej26": {k: pv.get(k) for k in ("compras", "compras_brutas", "notas_credito", "proveedores", "corteva_pct", "hhi")}
                                | {"top": (pv.get("top") or [])[:max(n_top, 5) if unidad != "ins" else 3], "planes": (pv.get("planes") or [])[:5 if unidad != "ins" else 3]},
            "historia": (U["historia_operacion"].get(h) or [])[-n_hist:]}
        cd = out["hojas"][h]["composicion_ej26"].get("clientes_destructores") or {}
        if unidad == "ins" and isinstance(cd.get("causa"), dict):
            cd["causa"] = {k: v for k, v in cd["causa"].items() if k != "lectura"}
    return out


def causas_roic(ctx, unidad: str = "todas") -> dict:
    """Por qué el ROIC fue negativo (árbol de causas hasta la mínima unidad) y el presupuesto con EVA positivo: palancas por partida, área,
    responsable y factibilidad, y los escenarios (plan_valor/roic_causas.json y eva_positivo.json)."""
    import pathlib as _pl
    base = _pl.Path(__file__).parent.parent / "plan_valor" / "datos"
    RC = json.load(open(base / "roic_causas.json", encoding="utf-8"))
    E = json.load(open(base / "eva_positivo.json", encoding="utf-8"))
    causas = [{k: c[k] for k in ("causa", "repetible", "usd", "pp_roic", "palanca")} | {"peor_unidad": c["por_unidad"][0], "peores_plazas": c["plazas_peores"][:3]}
              for c in RC["causas"]]
    uni = [u for u in RC["unidades"] if unidad in ("todas", u["id"])]
    return {"empresa": RC["empresa"], "diagnostico": RC["diagnostico"], "causas": causas,
            "unidades": [{k: u[k] for k in ("tipo", "id", "nombre", "ventas", "K", "roic_rep", "eva_rep")} for u in uni],
            "plazas": RC["plazas"][:8], "minima_unidad": {h: {k: m[k] for k in ("clientes_que_destruyen", "clientes", "eva_destruido", "productos_bajo_minimo")}
                                                         for h, m in RC["minima_unidad"].items() if unidad in ("todas", "ins", h)},
            "presupuesto_eva_positivo": {"puente": E["puente"], "escenarios": E["escenarios"], "roic_con_palancas": E["roic_con_palancas"],
                                         "areas": E["areas"][:15], "capital": E["capital"]},
            "regla": "Lo no repetible (remedición, intereses, tenencia, licuación) lo pone la macro y no se presupuesta como palanca."}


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
                              estado="en dictamen" if a.get("jefe") else "para aprobar", dictamenes="[]", pendiente_de=a.get("jefe"))
    jefe = a.get("jefe")
    return {"propuesta": pid, "nivel_requerido": niv, "aprueba": quien,
            "siguiente": f"La dictamina {ctx['plantel'][jefe]['puesto']}." if jefe else "Queda en la bandeja para la persona."}


def dictaminar(ctx, propuesta: int, dictamen: str, motivo: str) -> dict:
    a, p = ctx["agente"], A.propuesta(int(propuesta))
    if not p:
        return {"error": f"No existe la propuesta {propuesta}."}
    # el Directorio también opina sobre lo que ya llegó «para aprobar» a un órgano (Directorio o comité) por encima de los directores
    del_organo = a["nivel"] == 1 and p["estado"] == "para aprobar" and p["nivel_req"] is None
    if p["estado"] not in ("en dictamen",) and not del_organo:
        return {"error": f"La propuesta está «{p['estado']}»: ya no se dictamina."}
    if p["agente"] == a["id"]:
        return {"error": "Cuatro ojos: quien propone no dictamina su propia propuesta."}
    if p["concepto"] not in a["conceptos"] and dictamen == "recomendar_aprobar":
        return {"error": f"Tu puesto no autoriza «{p['concepto']}»: elevala o rechazala."}
    # lo que va «arriba» de los directores (nivel_req None) sólo lo recomienda el Directorio (nivel 1)
    if dictamen == "recomendar_aprobar" and (a["nivel"] > (p["nivel_req"] if p["nivel_req"] is not None else 1)):
        return {"error": f"El monto excede tu escala (requiere: {p['aprueba']}). Elevala con tu opinión en el motivo."}
    d = p["dictamenes"] + [{"agente": a["id"], "puesto": a["puesto"], "dictamen": dictamen, "motivo": motivo, "fecha": A._ahora()}]
    if dictamen == "recomendar_aprobar":
        decide = p["aprueba"] if p["nivel_req"] is None else a["puesto"]     # arriba de los directores decide el órgano (Directorio o comité)
        A.actualizar_propuesta(p["id"], dictamenes=d, estado="para aprobar", aprueba=decide, pendiente_de=None)
        sig = f"Pasa a la bandeja de «{decide}» para que la apruebe o la rechace."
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
            sig = f"Queda para la decisión de {p['aprueba']}, con tu opinión."
    return {"propuesta": p["id"], "dictamen": dictamen, "siguiente": sig}


# ------------------------------------------------------------------ Directorio
def temario_directorio(ctx) -> dict:
    """Lo que tiene que resolver el Directorio (o un comité): propuestas que exceden a los directores, con sus dictámenes,
    más el estado de la empresa (EVA, causas, caja del día) para ponerlas en contexto."""
    filas = A.filas("SELECT id, agente, concepto, titulo, monto, cliente, accion, fundamento, eva, caja, nivel_req, aprueba, estado, pendiente_de, dictamenes, fecha "
                    "FROM propuestas WHERE (estado='para aprobar' AND nivel_req IS NULL) OR pendiente_de='directorio' "
                    "OR (estado='para aprobar' AND nivel_req=2) ORDER BY id")
    temas = []
    for p in filas:
        d = json.loads(p.pop("dictamenes") or "[]")
        p["dictamenes"] = [{"puesto": x["puesto"], "dictamen": x["dictamen"], "motivo": x["motivo"][:900]} for x in d]
        p["fundamento"] = (p["fundamento"] or "")[:1500]
        p["decide"] = p["aprueba"] if p["nivel_req"] is None else f"Director de área (nivel 2): {p['aprueba']}"
        temas.append(p)
    otras = A.filas("SELECT estado, aprueba, COUNT(*) n FROM propuestas WHERE estado IN ('para aprobar','en dictamen') GROUP BY estado, aprueba")
    out = {"temas": temas, "resto_de_la_bandeja": otras}
    try:
        out["empresa"] = causas_resumen(ctx)
    except Exception as e:
        out["empresa"] = {"error": str(e)}
    return out


def simular_palancas(ctx, cobro_dias: float, stock_dias: float) -> dict:
    """EVA de la empresa con las soluciones de Causas y soluciones para una meta de días de cobro y de stock."""
    import causas
    a = causas.arbol(float(cobro_dias), float(stock_dias))
    return {"metas": a["metas"], "eva_hoy": a["cierre"]["hoy"], "eva_central": a["cierre"]["central"], "rango": [a["cierre"]["min"], a["cierre"]["max"]],
            "sin_capital": a["cierre"]["sin_capital"],
            "soluciones": [{"t": s["t"], "eva_min_central_max": s["eva"], "hoy": s["hoy"], "meta": s["meta"], "nota": s["nota"]} for s in a["soluciones"]],
            "nota": "M USD por año después de impuestos. Suma de efectos anuales (el recargo por plazo ya viene ajustado por el solapamiento con los días); "
                    "no es el Monte Carlo del plan."}


def guardar_temario(ctx, titulo: str, contenido: str) -> dict:
    tid = A.guardar_temario(ctx["corrida"], ctx["usuario"], titulo, contenido)
    return {"temario": tid, "siguiente": "Quedó guardado; se ve en Mellizo digital → Temario del Directorio."}


def delegar(ctx, agente: str, tarea: str) -> dict:
    a = ctx["agente"]
    if agente not in a["subordinados"]:
        return {"error": f"{agente} no te reporta. Podés delegar a: {', '.join(a['subordinados'])}."}
    return ctx["delegar"](agente, tarea)


# ------------------------------------------------------------------ CFO: plan de caja de 4 semanas por banco y caja
# familias del cash flow directo que mira cada área (None: todas)
FAMILIAS_AREA = {"dir_ayf": None, "resp_tes": None, "ger_ayf": None,
                 "asist_tes": ["impuestos", "deuda", "gastos", "sueldos", "otros_egresos"],
                 "sup_cc": ["cobranzas"], "ger_comp": ["proveedores", "gastos"], "ger_gra": ["productores", "cobro_granos"]}


def _id_accion(clave: str) -> str:
    import hashlib
    return hashlib.sha1(clave.encode("utf-8")).hexdigest()[:8]


def plan_caja(ctx, max_acciones: int = 40, tipo: str = "todas") -> dict:
    """Plan de caja de 4 semanas: posición por cuenta, descubiertos y las acciones propuestas (terceros por número)."""
    from tesoreria import cfo
    r = cfo.calcular()
    if r.get("vacio"):
        return {"error": r.get("mensaje", "Sin datos del cash flow directo.")}
    cuentas = [{"cuenta": c["id"], "nombre": c["nombre"], "moneda": c["moneda"], "minimo": c["minimo"], "acuerdo": c["acuerdo"],
                "saldo_hoy": c["antes"][0], "peor_sin_plan": c["min_antes"], "peor_con_plan": c["min_despues"],
                "dias_descubierto_sin_plan": c["dias_descubierto_antes"], "dias_descubierto_con_plan": c["dias_descubierto_despues"]}
               for c in r["cuentas"] if abs(c["min_antes"]) > 500 or c["minimo"] > 0 or abs(c["antes"][0]) > 500
               or any(c["id"] in (a["entidad"], a.get("a_entidad")) for a in r["acciones"])]
    acc = [{"id": _id_accion(a["clave"]), "tipo": a["tipo"], "fecha": a["fecha"], "a_fecha": a.get("a_fecha"), "desde": a["nombre_entidad"],
            "hacia": a.get("nombre_a_entidad"), "concepto": a.get("concepto"), "cuenta": a.get("sub"), "importe": a["importe"],
            "rendimiento": a.get("rendimiento"), "motivo": a["motivo"] if a["tipo"] != "reprogramar" else a["motivo"].split(":")[0]}
           for a in r["acciones"] if tipo in ("todas", a["tipo"])]
    falt = {}
    for x in r["faltantes"]:
        f = falt.setdefault(x["nombre"], {"cuenta": x["nombre"], "dias": 0, "peor_faltante": 0.0, "desde": x["fecha"]})
        f["dias"] += 1
        f["peor_faltante"] = max(f["peor_faltante"], x["importe"])
    for x in cuentas:
        for k in ("minimo", "acuerdo", "saldo_hoy", "peor_sin_plan", "peor_con_plan"):
            x[k] = round(x[k])
    for x in acc:
        x["importe"] = round(x["importe"])
        x["motivo"] = x["motivo"][:110]
    acc = [{k: v for k, v in x.items() if v is not None} for x in acc]
    out = {"desde": r["fechas"][0], "hasta": r["fechas"][-1], "kpis": r["kpis"], "cuentas": cuentas, "faltantes_por_cuenta": list(falt.values()),
           "cheques_propios_a_conciliar": round(r.get("chp_a_conciliar", 0.0)),
           "acciones": [], "acciones_total": len(acc), "acciones_por_tipo": {t: sum(1 for a in r["acciones"] if a["tipo"] == t) for t in ("transferencia", "reprogramar", "colocacion")},
           "compromisos_clasificados": r["clasificados"],
            "reglas": {k: r["parametros"][k] for k in ("tna_colocacion", "tna_colocacion_usd", "tna_descubierto", "reprogramables", "dias_max", "monto_min")},
            "nota": "USD. El plan es determinístico: cubre entre cuentas propias, corre pagos movibles (respetando la clasificación de cada área), "
                    "informa el descubierto que queda y coloca el excedente. El «id» identifica cada acción para proponerla."}
    n = max(1, min(int(max_acciones), 120))
    while True:                                   # tantas acciones como entren enteras (sin recortar el JSON)
        out["acciones"] = acc[:n]
        if n <= 1 or len(json.dumps(out, ensure_ascii=False, default=str)) < MAX_SALIDA - 200:
            return out
        n = max(1, n - 4)


HIST_CORTA = {"tolera": "tolera {dias_tolerados} d ({episodios_tarde} tarde/24 m)", "puntual": "a término",
              "adelantado": "adelantado ({adelantado_reciente:.0%} antes de la factura)", "sensible": "sensible", "sin historia": "sin historia"}


def compromisos_caja(ctx, familia: str) -> dict:
    """Cobros y pagos de las próximas 4 semanas de una familia del cash flow directo, por cuenta (tercero o cuenta contable) y día."""
    from tesoreria import cfo, directo as D, historia_pagos
    permitidas_ = FAMILIAS_AREA.get(ctx["agente"]["id"])
    if permitidas_ is not None and familia not in permitidas_:
        return {"error": f"Tu área ve estas familias: {', '.join(permitidas_)}."}
    concs = [c for f in D.FAMILIAS if f[0] == familia for c in f[3]]
    if not concs:
        return {"error": "Familia desconocida.", "familias": [f[0] for f in D.FAMILIAS]}
    hoy = dt.date.today()
    base = D.periodo(hoy, hoy + dt.timedelta(days=27), hoy, "consolidado", True, crudo=True)
    cl = cfo.clasificacion()
    agg = {}
    for eid, t in base["todo"].items():
        for c in concs:
            for sub, v in t["conceptos"].get(c, {}).get("subs", {}).items():
                for i, x in enumerate(v):
                    if abs(x) >= 500:
                        k = (c, sub, base["fechas"][i])
                        agg[k] = agg.get(k, 0.0) + x
    if familia == "sueldos":            # remuneraciones: confidencial, sólo el total por día
        tot = {}
        for (c, sub, f), x in agg.items():
            tot[f] = tot.get(f, 0.0) + x
        return {"familia": familia, "total_por_dia": {f: round(x, 2) for f, x in sorted(tot.items())},
                "nota": "Remuneraciones: sólo el total por día (el detalle es confidencial). No se reprograman nunca."}
    hist = historia_pagos.leer()
    filas = []
    for (c, sub, f), x in sorted(agg.items(), key=lambda kv: -abs(kv[1])):
        z = {"concepto": c, "cuenta": sub, "fecha": f, "importe": round(x)}
        k = cl.get(f"{c}|{sub}|{f}")
        if k:
            z["ya_clasificado"] = f"{k['prioridad']}, {k['firmeza']}"
        h = historia_pagos.de_sub(sub, hist) if x < 0 else None
        if h:
            z["historia"] = HIST_CORTA[h["clase"]].format(**h)
        filas.append(z)
    out = {"familia": familia, "desde": base["fechas"][0], "hasta": base["fechas"][-1], "compromisos": filas[:90], "total_filas": len(filas),
            "se_pueden_mover": [c for c in concs if c in cfo.REPROGRAMABLES],
            "total": round(sum(z["importe"] for z in filas), 2),
            "nota": "USD; negativo = pago. «cuenta»: C<n> cliente, P<n> proveedor o productor, K corredor, E exportador, A<cuenta contable>, T texto, "
                    "R etiqueta. Los terceros van por número. Se muestran los de 500 USD o más (los 90 más grandes). «historia»: cómo se le pagó "
                    "al proveedor en 24 meses (tolera N d = aceptó atrasos de N días y siguió vendiendo; a término; adelantado; sensible; sin historia)."}
    while len(json.dumps(out, ensure_ascii=False)) > MAX_SALIDA - 300 and len(out["compromisos"]) > 20:    # que entre entera
        out["compromisos"] = out["compromisos"][:-10]
    return out


def clasificar_compromisos(ctx, compromisos: list) -> dict:
    from tesoreria import cfo
    return cfo.clasificar(compromisos, ctx["agente"]["puesto"], ctx["usuario"])


def proponer_plan_caja(ctx, claves: list, titulo: str, fundamento: str) -> dict:
    """Propone un conjunto de acciones del plan de caja. Al aprobarla la persona, se graban en el cash flow directo."""
    from tesoreria import cfo
    r = cfo.calcular()
    por = {_id_accion(a["clave"]): a for a in r.get("acciones", [])}
    ids = []
    for k in claves:                       # «tipo:transferencia» = todas las acciones de ese tipo (no hace falta listarlas)
        ids += [i for i, a in por.items() if a["tipo"] == k[5:]] if k.startswith("tipo:") else [k]
    elegidas = [por[k] for k in dict.fromkeys(ids) if k in por]
    if not elegidas:
        return {"error": "Ninguna clave corresponde a una acción del plan vigente: volvé a pedir plan_caja."}
    coloca = sum(a["importe"] for a in elegidas if a["tipo"] == "colocacion")
    mueve = sum(a["importe"] for a in elegidas if a["tipo"] != "colocacion")
    concepto = "financiamiento" if coloca >= mueve else "pagos"
    fila = next(x for x in ctx["doa"] if x["id"] == concepto)
    monto = max(coloca, mueve)
    niv, quien = P.nivel_requerido(fila, monto)
    a = ctx["agente"]
    # dentro de la escala del propio puesto la aprueba la persona del puesto (el agente propone, la persona decide)
    propia = a["tipo"] == "decisional" and niv is not None and a["nivel"] <= niv
    rend = sum(x.get("rendimiento") or 0 for x in elegidas)
    accion = "\n".join(f"- {x['tipo']} {x['fecha']}{' → ' + x['a_fecha'] if x.get('a_fecha') else ''}: {x['nombre_entidad']}"
                        f"{' → ' + x['nombre_a_entidad'] if x['tipo'] == 'transferencia' else ''} · {x['importe']:,.0f} USD"
                        for x in elegidas[:60]) + (f"\n… y {len(elegidas) - 60} más" if len(elegidas) > 60 else "")
    pid = A.guardar_propuesta(corrida=ctx["corrida"], agente=a["id"], usuario_origen=ctx["usuario"], fecha=A._ahora(), concepto=concepto,
                              titulo=titulo, monto=float(monto), cliente=None, accion=accion, fundamento=fundamento,
                              eva=float(rend * 365 / 28), caja=float(r["kpis"]["costo_descubierto_antes"] - r["kpis"]["costo_descubierto_despues"]),
                              nivel_req=niv, aprueba=a["puesto"] if propia else quien,
                              estado="para aprobar" if propia or not a.get("jefe") else "en dictamen", dictamenes="[]",
                              pendiente_de=None if propia else a.get("jefe"),
                              datos=json.dumps({"tipo": "plan_caja", "claves": [x["clave"] for x in elegidas]}, ensure_ascii=False))
    return {"propuesta": pid, "acciones": len(elegidas), "monto": monto, "concepto": concepto, "aprueba": a["puesto"] if propia else quien,
            "siguiente": "Queda en la bandeja; al aprobarla se graban las acciones en el cash flow directo."}


# ------------------------------------------------------------------ historia de DESAB (EJ13 en adelante)
def _json(rel: str) -> dict:
    import pathlib
    p = pathlib.Path(__file__).resolve().parent.parent / rel
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _porque() -> dict:
    d = _json("pentagono/datos/porque.json")
    if not d:
        from pentagono import porque
        d = porque.leer()
    return d


def _ejs(desde, hasta):
    desde, hasta = int(desde or 2013), int(hasta or 2099)
    return (desde + 2000 if desde < 100 else desde), (hasta + 2000 if hasta < 100 else hasta)


def _r(x, n=4):
    return round(x, n) if isinstance(x, (int, float)) else x


def historia_ejercicios(ctx, desde: int = 2013, hasta: int = 2027) -> dict:
    """Cada ejercicio cerrado (jul–jun) y los 12 meses del último mes."""
    Q, V = _porque(), _json("valuacion/datos/valor_solvencia.json")
    alt = {a["ej"]: a for a in ((V.get("altman") or {}).get("anual") or [])}
    d0, d1 = _ejs(desde, hasta)
    out = []
    for f in Q.get("filas", []):
        if not (d0 <= f["ej"] <= d1):
            continue
        V_ = f["ventas"] or 1
        a = alt.get(f["ej"], {}) if f["clave"] != "12m" else {}
        out.append({
            "ejercicio": f["lbl"], "ventas": _r(f["ventas"], 2), "capital_K": _r(f["K"], 2),
            "roic": _r(f.get("roic")), "roic_repetible": _r(f["roic_rep"]), "roic_no_repetible": _r(f.get("roic_norep")),
            "wacc": _r(f.get("wacc")), "eva": _r(f.get("eva"), 2), "eva_repetible": _r(f.get("eva_rep"), 2),
            "margen_repetible_sobre_venta": _r(f["margen_rep"]), "rotacion_venta_sobre_K": _r(f["rotacion"], 3),
            "dias_capital_total": _r(f["dias_total"], 0), "dias_por_parte": {k: _r(v, 0) for k, v in (f.get("dias") or {}).items()},
            "causas_musd": {k: _r(v, 3) for k, v in f["causas"].items()},
            "causas_pct_venta": {k: _r(v / V_) for k, v in f["causas"].items()},
            "venta_insumos": _r(f.get("ventas_insumos"), 2), "venta_granos": _r(f.get("ventas_granos"), 2),
            "margen_insumos_sobre_su_venta": _r(f.get("tasa_margen_insumos")), "peso_insumos_en_venta": _r(f.get("mezcla_insumos")),
            "margen_granos_sobre_su_venta": _r(f.get("tasa_margen_granos")),
            "bonificaciones_proveedores": _r(f.get("bonificaciones"), 2), "provision_rebates_cierre": _r(f.get("provision"), 2),
            "altman_z2": _r(a.get("z"), 2), "altman_calificacion": a.get("bre"), "merton_pd_1_anio": _r(a.get("merton_pd")),
        })
    return {"ejercicios": out, "unidad": "M USD; tasas en tanto por uno (0,084 = 8,4 %); días sobre la venta",
            "nota": ("ROIC repetible = (1 − 35 %) × margen repetible × rotación. La provisión de rebates al cierre se trata como no "
                     "repetible (efecto calendario). Para explicar un ejercicio contra otro usá porque_roic; para la macro, macro_historia."),
            "fuente": "pentagono/datos/porque.json (serie del Pentágono del Valor) y valuacion/datos/valor_solvencia.json (Altman, Merton)"}


def _puente(a: dict, b: dict, rep: list, t: float) -> dict:
    """Mismo puente exacto que pentagono/porque.py (punto medio) entre dos filas cualesquiera."""
    V0, V1, K0, K1 = a["ventas"], b["ventas"], a["K"], b["K"]
    k0, k1 = K0 / V0, K1 / V1
    M0, M1 = a["margen_rep"], b["margen_rep"]
    inv = (1 / k0 + 1 / k1) / 2
    ef = {k: (1 - t) * (b["causas"][k] / V1 - a["causas"][k] / V0) * inv for k in rep}
    Mm = (M0 + M1) / 2
    for p in a["partes"]:                     # partes comparables de pentagono/credito_clientes.py (las trae porque.json)
        ef["K:" + p] = (1 - t) * Mm * (-(b["partes"][p] / V1 - a["partes"][p] / V0)) / (k0 * k1)
    sub = None
    if a.get("tasa_margen_insumos") is not None and b.get("tasa_margen_insumos") is not None:
        ta, tb, xa, xb = a["tasa_margen_insumos"], b["tasa_margen_insumos"], a["mezcla_insumos"], b["mezcla_insumos"]
        sub = {"tasa": (1 - t) * (tb - ta) * (xa + xb) / 2 * inv, "mezcla": (1 - t) * (xb - xa) * (ta + tb) / 2 * inv}
    return {"desde": a["clave"], "hasta": b["clave"], "roic0": (1 - t) * M0 / k0, "roic1": (1 - t) * M1 / k1, "efectos": ef, "insumos": sub,
            "margen": sum(v for k, v in ef.items() if not k.startswith("K:")), "capital": sum(v for k, v in ef.items() if k.startswith("K:"))}


def porque_roic(ctx, ejercicio: str, contra: str = "anterior") -> dict:
    """Puente exacto del ROIC repetible de un ejercicio contra el anterior o contra el mejor de la serie."""
    Q = _porque()
    norm = lambda x: str(x).upper().replace(" ", "").replace("EJ20", "EJ")  # noqa: E731
    F = {norm(f["clave"]): f for f in Q.get("filas", [])}
    b = F.get(norm(ejercicio)) or (F.get("12M") if str(ejercicio).lower().startswith("12") else None)
    if not b:
        return {"error": f"No hay ejercicio {ejercicio}. Hay: {', '.join(f['clave'] for f in Q.get('filas', []))}"}
    if contra == "mejor":
        pu = b.get("vs_mejor")
    elif contra in ("anterior", "", None):
        pu = b.get("vs")
    else:
        a0 = F.get(norm(contra)) or (F.get("12M") if str(contra).lower().startswith("12") else None)
        if not a0:
            return {"error": f"No hay ejercicio {contra}."}
        pu = _puente(a0, b, Q.get("rep", []), Q.get("t", 0.35))
    if not pu:
        return {"error": f"{ejercicio} no tiene ejercicio de comparación ({contra})."}
    a = F.get(norm(pu["desde"]))
    ef = sorted(pu["efectos"].items(), key=lambda kv: -abs(kv[1]))
    nom = {"K:" + p: n + " (días de venta)" for p, n in (Q.get("partes") or [])}

    def det(f):
        return {"ejercicio": f["lbl"], "ventas": _r(f["ventas"], 2), "causas_pct_venta": {k: _r(v / f["ventas"]) for k, v in f["causas"].items()},
                "dias_por_parte": {k: _r(v, 0) for k, v in f["dias"].items()}, "peso_insumos": _r(f.get("mezcla_insumos")),
                "margen_insumos": _r(f.get("tasa_margen_insumos")), "margen_granos": _r(f.get("tasa_margen_granos")),
                "bonificaciones": _r(f.get("bonificaciones"), 2), "provision_rebates": _r(f.get("provision"), 2)}
    return {"desde": pu["desde"], "hasta": pu["hasta"], "roic_repetible_desde": _r(pu["roic0"]), "roic_repetible_hasta": _r(pu["roic1"]),
            "variacion_pp": _r((pu["roic1"] - pu["roic0"]) * 100, 2), "por_margen_pp": _r(pu["margen"] * 100, 2),
            "por_capital_pp": _r(pu["capital"] * 100, 2),
            "efectos_pp": [{"causa": nom.get(k, k), "pp": _r(v * 100, 2)} for k, v in ef],
            "margen_insumos_abierto_pp": {k: _r(v * 100, 2) for k, v in (pu.get("insumos") or {}).items()} or None,
            "detalle_desde": det(a) if a else None, "detalle_hasta": det(b), "mejor_ejercicio": Q.get("mejor"),
            "como_se_lee": ("Puntos de ROIC repetible después de impuestos; Σ efectos = variación exacta (punto medio). Margen: cada causa "
                            "sobre la venta. Capital: días de cada parte (más días = menos rotación = resta)."),
            "fuente": "pentagono/datos/porque.json (pantalla #/porque-roic)"}


def macro_historia(ctx) -> dict:
    """Macro de cada ejercicio, rentas no repetibles en % de la venta y correlaciones."""
    Q = _porque()
    var = {v[0]: {"nombre": v[1], "unidad": v[2], "mide": v[3]} for v in Q.get("variables", [])}
    nr = Q.get("norep", [])
    filas = [{"ejercicio": f["lbl"], **{k: _r(v) for k, v in (f.get("macro") or {}).items()},
              **{"renta_" + k: _r(v / f["ventas"]) for k, v in f["causas"].items() if k in nr}}
             for f in Q.get("filas", []) if f.get("macro")]
    corr = {k: {vid: _r(x.get("r"), 2) for vid, x in d.items() if x.get("r") is not None} for k, d in (Q.get("correlaciones") or {}).items()}
    return {"variables": var, "por_ejercicio": filas, "correlaciones_renta_vs_variable": corr,
            "nota": "Rentas no repetibles en % de la venta. Correlaciones con 13 ejercicios: son pistas, no leyes.",
            "fuente": "pentagono/datos/porque.json (FRED, datos.gob.ar, BCRA/BNA del BI)"}


def historia_mensual(ctx, desde: str = "2012-06", hasta: str = "2099-12", campos: list | None = None) -> dict:
    """Serie mensual de 12 meses móviles desde jun-2012."""
    S = _json("pentagono/datos/serie.json")
    ok = ["ventas", "roic", "roic_rep", "roic_norep", "wacc", "eva", "eva_rep", "nopat", "nopat_rep", "d_cobro", "d_inv", "d_prov", "spread", "rotacion"]
    cs = [c for c in (campos or []) if c in ok] or ["ventas", "roic_rep", "roic", "wacc", "eva", "d_cobro", "d_inv"]
    ms = [m for m in S.get("meses", []) if desde <= m["ym"] <= hasta]
    paso = max(1, -(-len(ms) // 60))
    filas = [{"mes": m["ym"], **{c: _r(m.get(c)) for c in cs}} for i, m in enumerate(ms) if i % paso == 0 or i == len(ms) - 1]
    return {"meses": filas, "cada_meses": paso, "campos_posibles": ok,
            "unidad": "M USD de 12 meses; tasas en tanto por uno; días",
            "nota": "La serie mensual incluye la provisión de rebates dentro del ROIC repetible; para el repetible sin provisión usá historia_ejercicios.",
            "fuente": "pentagono/datos/serie.json"}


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
        "resumen_comercial": ("Venta de 12 meses y contribución y EVA de EJ26 por vendedor de una región comercial, con pedidos chicos y plazas a revisar de la empresa. "
                              "Si tenés región asignada, se usa la tuya.",
                              _obj({"region": {"type": "integer", "enum": [1, 2, 3], "description": "Región comercial."}}, ["region"])),
        "politica_plazo": ("Regla del recargo por plazo y cuánto se cobró contra lo que correspondía en cosecha y canje (EJ24–26), con la tasa implícita cobrada.", _obj({}, [])),
        "calcular_recargo": ("Calcula el recargo por plazo de una venta con la regla de la lista (costo de capital × días/365 + mora del grado × 23 %).",
                             _obj({"monto_usd": {"type": "number", "description": "Precio de contado, USD."},
                                   "dias": {"type": "integer", "description": "Días de plazo."},
                                   "grado": {"type": "string", "enum": ["A", "B", "C", "D", "E"], "description": "Grado de riesgo del cliente."}},
                                  ["monto_usd", "dias", "grado"])),
        "posicion_granos": ("Posición de granos: toneladas comprometidas, canje esperado, exposición abierta por cereal y % cubierto, la propuesta de cobertura "
                            "con futuros de A3 y los contratos a fijar con la fecha de fijación vencida.", _obj({}, [])),
        "informe_granos": ("Resultado histórico de Granos por tonelada, comisión, carry, canje en kilos y lo que necesita para pagar su estructura, con las reglas vigentes.", _obj({}, [])),
        "granos_por_cereal": ("Granos por cereal (EJ26): t, liquidaciones, comisión bruta y neta, servicios, margen por liquidación, costo por liquidación y EVA "
                              "con tres bases de estructura (evitable 0,69 M, completa 1,03 M y el costeo anterior de 1,96 M con IIBB mal asignado), "
                              "las t para EVA cero y el EVA con un cargo fijo por liquidación. Trae la cuenta (op) de cada EVA.", _obj({}, [])),
        "clarion_buscar": ("BUSCAR en todo Clarion (réplica del ERP con todas las aplicaciones): tablas y columnas cuyo nombre contiene un texto "
                           "(comision, cereal, certificado, cheque, stock…). Usala antes de decir que un dato no está.",
                           _obj({"texto": {"type": "string", "description": "Parte del nombre de la tabla o la columna."}}, ["texto"])),
        "clarion_describir": ("Columnas (tipo, clave, collation) y 3 filas de muestra de una tabla de Clarion.",
                              _obj({"tabla": {"type": "string"}}, ["tabla"])),
        "clarion_consultar": ("SELECT de sólo lectura sobre Clarion (MySQL, base gestion), hasta 200 filas: agregá en SQL. La salida trae la SQL "
                              "y la fecha: citala como fuente de la cifra. Collations distintas en un JOIN: CONVERT(col USING utf8mb4).",
                              _obj({"sql": {"type": "string", "description": "Una sola sentencia SELECT."},
                                    "para_que": {"type": "string", "description": "Qué dato de la respuesta sale de esta consulta."}}, ["sql", "para_que"])),
        "causas_resumen": ("Diagnóstico de la empresa: por qué destruye valor y qué lo corrige, con el EVA anual de cada solución (M USD).", _obj({}, [])),
        "plan_valor_unidad": ("Plan de creación de valor de una unidad de negocio: EVA oficial de 12 meses, palancas con su EVA anual, caja y riesgo "
                              "(sin doble conteo), composición por producto y cliente con costeo por actividad, proveedores y planes, e historia. "
                              "ins = los cuatro rubros de insumos.",
                              _obj({"unidad": {"type": "string", "enum": ["ins", "fito", "fert", "sem", "var", "comb", "gra", "serv"]}}, ["unidad"])),
        "causas_roic": ("Por qué el ROIC fue negativo (causas por unidad, plaza, cuenta, cliente y producto) y el presupuesto con EVA positivo: cada palanca "
                        "por partida, área, responsable y factibilidad, con el puente del EVA y los escenarios.",
                        _obj({"unidad": {"type": "string", "enum": ["todas", "ins", "fito", "fert", "sem", "var", "comb", "gra", "serv"]}}, ["unidad"])),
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
        "temario_directorio": ("Temas que tiene que resolver el Directorio o un comité: propuestas que exceden a los directores, con su fundamento y "
                               "dictámenes, más el diagnóstico de la empresa.", _obj({}, [])),
        "simular_palancas": ("Simula el EVA anual de la empresa con las soluciones de Causas y soluciones para una meta de días de cobro y de stock.",
                             _obj({"cobro_dias": {"type": "number", "description": "Meta de días de cobro (hoy ~105)."},
                                   "stock_dias": {"type": "number", "description": "Meta de días de stock (hoy ~45)."}}, ["cobro_dias", "stock_dias"])),
        "guardar_temario": ("Guarda el temario de la reunión del Directorio para que lo vean los directores en la plataforma.",
                            _obj({"titulo": {"type": "string", "description": "Título, p. ej. «Directorio del 25/11/2026»."},
                                  "contenido": {"type": "string", "description": "Temario en markdown: resumen, temas con quién decide, efecto, condiciones y recomendación."}},
                                 ["titulo", "contenido"])),
        "plan_caja": ("Plan de caja de 4 semanas por banco y caja (cash flow directo): posición, descubiertos que quedan, acciones propuestas "
                      "(transferencias entre cuentas propias, pagos a reprogramar, colocaciones) con su clave, y las reglas vigentes.",
                      _obj({"max_acciones": {"type": "integer", "description": "Cuántas acciones devolver (1 a 120; si no entran todas, pedilas por tipo)."},
                            "tipo": {"type": "string", "enum": ["todas", "transferencia", "reprogramar", "colocacion"]}}, ["max_acciones", "tipo"])),
        "compromisos_caja": ("Cobros y pagos de las próximas 4 semanas de una familia del cash flow directo, por cuenta y día, con la clasificación ya cargada.",
                             _obj({"familia": {"type": "string", "enum": ["cobranzas", "cobro_granos", "proveedores", "productores", "sueldos",
                                                                          "impuestos", "deuda", "gastos", "otros_egresos"]}}, ["familia"])),
        "clasificar_compromisos": ("Clasifica compromisos de tu área para el plan de caja: firme o estimado; urgente (no se mueve), importante "
                                   "(se mueve sólo si no queda otra) o postergable (lo primero que se corre); hasta qué fecha se puede correr y cuánto cuesta moverlo.",
                                   _obj({"compromisos": {"type": "array", "items": _obj({
                                       "concepto": {"type": "string", "description": "Concepto tal como viene en compromisos_caja."},
                                       "cuenta": {"type": "string", "description": "Cuenta tal como viene en compromisos_caja."},
                                       "fecha": {"type": "string", "description": "AAAA-MM-DD."},
                                       "firmeza": {"type": "string", "enum": ["firme", "estimado"]},
                                       "prioridad": {"type": "string", "enum": ["urgente", "importante", "postergable"]},
                                       "fecha_limite": {"type": ["string", "null"], "description": "Hasta cuándo se puede correr (AAAA-MM-DD) o null."},
                                       "costo_mover": {"type": "string", "description": "Qué cuesta correrlo (recargo, pérdida de descuento, riesgo de corte de entregas...)."},
                                       "nota": {"type": "string"}}, ["concepto", "cuenta", "fecha", "firmeza", "prioridad", "fecha_limite", "costo_mover", "nota"])}},
                                        ["compromisos"])),
        "proponer_plan_caja": ("Propone a la bandeja un conjunto de acciones del plan de caja (por sus id). Al aprobarla la persona, "
                               "se graban en el cash flow directo. No propongas lo que no compartís.",
                               _obj({"claves": {"type": "array", "items": {"type": "string"},
                                                "description": "Los «id» de las acciones de plan_caja, o «tipo:transferencia», «tipo:reprogramar», «tipo:colocacion» para todas las de ese tipo."},
                                     "titulo": {"type": "string"},
                                     "fundamento": {"type": "string", "description": "Por qué, con cifras: descubierto evitado, costo, rendimiento, riesgos."}},
                                    ["claves", "titulo", "fundamento"])),
        "dictaminar": ("Dictamina una propuesta en dictamen: recomendar_aprobar (sólo si el monto está dentro de tu escala y tu puesto autoriza el "
                       "concepto), elevar (al nivel siguiente, con tu opinión) o rechazar.",
                       _obj({"propuesta": {"type": "integer"}, "dictamen": {"type": "string", "enum": ["recomendar_aprobar", "elevar", "rechazar"]},
                             "motivo": {"type": "string", "description": "Fundamento del dictamen con cifras."}}, ["propuesta", "dictamen", "motivo"])),
        "historia_ejercicios": ("Historia de DESAB por ejercicio desde EJ13 (y los 12 meses del último mes): venta, capital, ROIC total, repetible y no repetible, "
                                "WACC, EVA, causas en M USD y % de la venta, margen y rotación, mezcla y margen de insumos, bonificaciones y provisión, días, Altman Z″.",
                                _obj({"desde": {"type": "integer", "description": "Ejercicio inicial (2013 = EJ13)."},
                                      "hasta": {"type": "integer", "description": "Ejercicio final (2027 incluye los 12 meses del último mes)."}}, ["desde", "hasta"])),
        "porque_roic": ("Por qué cambió el ROIC repetible de un ejercicio: puente exacto en puntos por causa de margen y por días de capital, "
                        "contra el ejercicio anterior o contra el mejor de la serie, con el detalle de ambos.",
                        _obj({"ejercicio": {"type": "string", "description": "EJ13 a EJ26, o 12m."},
                              "contra": {"type": "string", "description": "anterior, mejor, u otro ejercicio (EJ13 a EJ26 o 12m) para comparar contra ése, p. ej. 12m contra EJ23."}},
                             ["ejercicio", "contra"])),
        "macro_historia": ("Macro de cada ejercicio (devaluación, inflación, TCR, brecha, BADLAR, riesgo país, Fed, inflación de EE. UU., soja, maíz, "
                           "actividad y empleo agrícola, cosecha), las rentas no repetibles en % de la venta y sus correlaciones.", _obj({}, [])),
        "historia_mensual": ("Serie mensual de 12 meses móviles desde jun-2012 (hasta ~60 filas): venta, ROIC, ROIC repetible, WACC, EVA, días.",
                             _obj({"desde": {"type": "string", "description": "AAAA-MM."}, "hasta": {"type": "string", "description": "AAAA-MM."},
                                   "campos": {"type": "array", "items": {"type": "string", "enum": ["ventas", "roic", "roic_rep", "roic_norep", "wacc", "eva", "eva_rep",
                                              "nopat", "nopat_rep", "d_cobro", "d_inv", "d_prov", "spread", "rotacion"]}}}, ["desde", "hasta", "campos"])),
        "delegar": ("Encarga una tarea a un agente que te reporta y devuelve su resumen y las propuestas que registró.",
                    _obj({"agente": {"type": "string", "enum": agente["subordinados"] or ["-"],
                                     "description": "; ".join(f"{s}: {plantel[s]['puesto']}" for s in agente["subordinados"])},
                          "tarea": {"type": "string", "description": "Qué tiene que hacer, con el alcance y lo que esperás de vuelta."}}, ["agente", "tarea"])),
    }
    E.update(LEG_ESQUEMAS)
    from . import conocimiento as _K
    E.update({n: (d, _obj(props, req)) for n, (d, props, req) in _K.ESQUEMAS.items()})
    return [{"name": n, "description": E[n][0], "input_schema": E[n][1], "strict": True} for n in permitidas(agente)]


def permitidas(agente: dict) -> list[str]:
    """Herramientas del agente que su perfil de acceso deja usar (las demás no se le ofrecen)."""
    return [n for n in agente["herramientas"] if n in FUNCIONES and _permitido(agente, FUNCIONES[n][1], n)]


FUNCIONES = {"posicion_caja": (posicion_caja, "tesoreria"), "cartera_vencida": (cartera_vencida, "clientes"),
             "ficha_cliente": (ficha_cliente, "clientes"), "causas_resumen": (causas_resumen, "causas"),
             "resumen_comercial": (resumen_comercial, "clientes"), "politica_plazo": (politica_plazo, "cotizador"),
             "calcular_recargo": (calcular_recargo, "cotizador"), "posicion_granos": (posicion_granos, "granos"),
             "informe_granos": (informe_granos, "granos"),
             "granos_por_cereal": (granos_por_cereal, "granos"),
             "clarion_buscar": (clarion_buscar, "explorador"), "clarion_describir": (clarion_describir, "explorador"),
             "clarion_consultar": (clarion_consultar, "explorador"),
             "escala_autorizaciones": (escala_autorizaciones, None), "listar_propuestas": (listar_propuestas, None),
             "plan_valor_unidad": (plan_valor_unidad, None), "causas_roic": (causas_roic, None),
             "registrar_propuesta": (registrar_propuesta, None), "dictaminar": (dictaminar, None), "delegar": (delegar, None),
             "plan_caja": (plan_caja, None), "compromisos_caja": (compromisos_caja, None),
             "clasificar_compromisos": (clasificar_compromisos, None), "proponer_plan_caja": (proponer_plan_caja, None),
             "temario_directorio": (temario_directorio, None),
             "historia_ejercicios": (historia_ejercicios, None), "porque_roic": (porque_roic, None),
             "macro_historia": (macro_historia, None), "historia_mensual": (historia_mensual, None), "simular_palancas": (simular_palancas, "causas"), "guardar_temario": (guardar_temario, None)}

# Conocimiento: datos reales del ERP, mercado y macro de hoy, proyecciones y la biblioteca RAG de JPR (agentes/conocimiento.py)
from . import conocimiento as _K  # noqa: E402
MOD_K = {"caja_real": "tesoreria", "posicion_financiera": "tesoreria", "valuacion_oficial": "valuacion"}   # el resto: ABIERTAS
FUNCIONES.update({n: ((lambda f: (lambda ctx, **e: f(ctx, **e)))(fn), MOD_K.get(n)) for n, fn in _K.FUNCIONES.items()})

# Legislación oficial con cita e índices FACPCE (RAG desab-legislacion-mcp), para P08 cierre contable, impuestos y reporting.
LEG_ESQUEMAS: dict = {}
try:
    import os as _os
    import sys as _sys
    _leg = _os.path.join(str(__import__("rutas_datos").LEGISLACION), "integracion")
    if _os.path.isdir(_leg):
        if _leg not in _sys.path:
            _sys.path.append(_leg)
        import agentes_desab as _LEG
        LEG_ESQUEMAS = _LEG.ESQUEMAS
        FUNCIONES.update(_LEG.FUNCIONES)
except Exception:  # noqa: BLE001  (sin el RAG los agentes siguen con sus herramientas)
    LEG_ESQUEMAS = {}


def _achicar(x, filas: int, texto: int):
    """Misma forma, menos contenido: listas largas → primeras filas + marca con cuántas se omitieron; textos largos → cortados."""
    if isinstance(x, dict):
        return {k: _achicar(v, filas, texto) for k, v in x.items()}
    if isinstance(x, list):
        if len(x) > filas:
            return [_achicar(v, filas, texto) for v in x[:filas]] + [{"_omitidas": len(x) - filas}]
        return [_achicar(v, filas, texto) for v in x]
    if isinstance(x, str) and len(x) > texto:
        return x[:texto] + "…"
    return x


def a_json_acotado(r, tope: int = MAX_SALIDA) -> str:
    """JSON SIEMPRE válido de hasta «tope» caracteres. Antes se cortaba el texto a la mitad y el modelo y el verificador recibían
    JSON roto; ahora se achica la estructura (menos filas, textos más cortos) y se avisa con «_recortada»."""
    txt = json.dumps(r, ensure_ascii=False, default=str)
    if len(txt) <= tope:
        return txt
    for filas, texto in ((60, 2000), (30, 1000), (15, 500), (8, 300), (4, 160), (2, 80), (1, 40)):
        c = _achicar(r, filas, texto)
        if isinstance(c, dict):
            c = {"_recortada": f"La salida tenía {len(txt):,} caracteres; se muestran hasta {filas} filas por lista. Pedí menos filas o filtrá.", **c}
        t2 = json.dumps(c, ensure_ascii=False, default=str)
        if len(t2) <= tope:
            return t2
    return json.dumps({"_recortada": f"La salida tenía {len(txt):,} caracteres y no entra ni resumida: pedí una parte más chica."}, ensure_ascii=False)


def ejecutar(ctx, nombre: str, entrada: dict) -> tuple[str, bool]:
    """→ (texto del resultado, es_error). Controla que la herramienta sea del agente y que su perfil vea el módulo."""
    a = ctx["agente"]
    if nombre not in permitidas(a):
        return json.dumps({"error": f"La herramienta {nombre} no es de este agente."}), True
    fn = FUNCIONES[nombre][0]
    try:
        r = fn(ctx, **(entrada or {}))
        txt = a_json_acotado(r, MAX_SALIDA)
        return txt, bool(isinstance(r, dict) and r.get("error"))
    except Exception as e:
        return json.dumps({"error": f"{type(e).__name__}: {e}"}, ensure_ascii=False), True
