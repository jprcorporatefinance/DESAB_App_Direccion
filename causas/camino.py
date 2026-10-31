"""Camino a superar el costo del capital: de la economía de hoy a un EVA positivo, palanca por palanca.

Parte de lo ya medido: la serie de rentabilidad (último ejercicio cerrado, sin las rentas de la macro), las soluciones de
causas.arbol (capital, precio por plazo, pedidos chicos, plazas, back office) y el ROIC por unidad (rentabilidad.unidades)
para Granos y los clientes que destruyen valor (motor de mix). Agrega:

  · economía unitaria: cuánto EVA deja cada dólar de venta de insumos (margen, capital que inmoviliza, subsidio de
    proveedores) y la facturación de EVA cero, hoy y con cada palanca acumulada;
  · el escenario «depurar»: vender menos (pedidos chicos, clientes que sólo restan, Granos a la mitad) y ganar más;
  · el calendario de cada palanca, la trayectoria mensual del ROIC y del EVA anualizados contra el costo del capital, y la
    caja que libera el capital de trabajo;
  · las metas del presupuesto (indicador hoy → meta, responsable y dónde se carga).

Todo en M USD por año, después de impuestos, salvo que se diga otra cosa. Los calendarios son supuestos de implementación
y están marcados como tales.

GET /api/causas/camino
"""
from __future__ import annotations

import datetime as dt

import nucleo as N

T = 0.35

# calendario de implementación (supuesto): mes en que arranca y meses hasta el efecto pleno
CALENDARIO = {
    "capital": ("2026-12", 12), "plazo": ("2027-01", 6), "pedidos": ("2027-01", 3), "plazas": ("2027-03", 6),
    "back_office": ("2027-02", 9), "granos": ("2027-04", 6), "clientes": ("2027-01", 6), "crecer": ("2027-07", 12),
}
RESPONSABLE = {
    "capital": "Créditos y cobranzas (días de cobro) y Compras / Logística de abastecimiento (días de stock)",
    "plazo": "Gerencia comercial y Créditos: lista por plazo en el cotizador y en el canje",
    "pedidos": "Gerencia comercial y Logística: pedido mínimo y cargo por entrega",
    "plazas": "Dirección y jefes de plaza: Teodelina, General Villegas y Marcos Juárez",
    "back_office": "Administración: facturación y cobranza centralizadas",
    "granos": "Gerencia de Granos: comisión, servicios y originación con futuros",
    "clientes": "Gerencia comercial y vendedores: precio al piso del cotizador y contado para los que sólo restan",
    "crecer": "Gerencia comercial con la estructura congelada en dólares (Dirección y Administración)",
}
PRESUPUESTO = {
    "capital": "Supuestos base del presupuesto: días de cobro y de stock por plaza; Tesorería: cobranza proyectada",
    "plazo": "Presupuesto de ventas: recargo financiero por plazo (intereses cobrados a clientes) y precio del canje",
    "pedidos": "Presupuesto de ventas de fitosanitarios: pedidos de menos de 1.000 USD; gastos de flete",
    "plazas": "Presupuesto por organigrama: gastos fijos y dotación de las tres plazas",
    "back_office": "Presupuesto por organigrama: sueldos de Administración y de los administrativos de sucursal",
    "granos": "Presupuesto de Granos: comisión por tonelada, servicios y estructura atribuible",
    "clientes": "Presupuesto de ventas por cliente y vendedor: condición de pago y precio mínimo",
    "crecer": "Presupuesto de ventas de insumos (+ volumen) con la estructura en USD del EJ26",
}
VISTAS = {  # dónde se ve la causa en la app y en la presentación
    "capital": (["clientes", "Clientes: días de cobro y riesgo"], ["teso-planificador", "Planificador de caja"], "capital"),
    "plazo": (["cotizador", "Cotizador"], ["clientes", "Clientes"], "causas"),
    "pedidos": (["costo-kardex", "Costo por kardex"], ["vendedores", "Vendedores"], "causas"),
    "plazas": (["rentabilidad-unidades", "ROIC por unidad y plaza"], ["mercado-mapa", "Mapa por zona"], "unidades"),
    "back_office": (["org-esquema", "Organigrama en esquema"], ["ppto-org", "Presupuesto por organigrama"], "estructura"),
    "granos": (["rentabilidad-unidades", "ROIC por unidad"], ["granos", "Granos"], "unidades"),
    "clientes": (["clientes-flujo", "Clientes ganados y perdidos"], ["vendedores", "Vendedores"], "clientes"),
    "crecer": (["ppto-org", "Presupuesto por organigrama"], ["mercado-tablero", "Tablero de la campaña"], "presupuesto"),
}


def _meses(desde: str, n: int) -> list[str]:
    y, m = map(int, desde.split("-"))
    out = []
    for _ in range(n):
        out.append(f"{y}-{m:02d}")
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def _avance(mes: str, ini: str, rampa: int) -> float:
    """Fracción del efecto pleno en un mes (rampa lineal desde el mes de inicio)."""
    a = (int(mes[:4]) - int(ini[:4])) * 12 + int(mes[5:]) - int(ini[5:]) + 1
    return max(0.0, min(1.0, a / max(rampa, 1)))


def camino() -> dict:
    import rentabilidad as R
    from causas import arbol
    A = arbol()
    x = next(f for f in reversed(R.serie()["filas"]) if f.get("roic") is not None)
    U = R.unidades(x["ej"])["ejercicios"]
    u = U[0] if U else None
    w, ej = x["wacc"], x["ej"]
    Vi, Vg, V = x["ventas_insumos"], x["ventas_granos"], x["ventas"]
    rep = x["rep_musd"]
    sub0, K0, BU = x["subsidio"], x["K"], x["bienes_uso"]
    est = -rep["Estructura (TC real de EJ26)"]
    mg = rep["Margen granos"]

    # ---------------------------------------------------------------- economía unitaria (por dólar de venta de insumos)
    cm = (rep["Margen insumos a reposición"] + rep["Servicios y bonificaciones"] + rep["Financiación de proveedores"]) / Vi
    k = (K0 - BU) / Vi                      # capital de trabajo que inmoviliza cada dólar vendido
    s = sub0 / Vi                           # subsidio de proveedores por dólar comprado y vendido
    pend = cm * (1 - T) - w * k + s         # EVA que deja un dólar más de venta de insumos
    fijo = (mg - est) * (1 - T) - w * BU    # lo que no depende del volumen de insumos (estructura, bienes de uso, Granos)
    eva_rep = pend * Vi + fijo              # = EVA repetible del ejercicio

    def v0(p, f):
        return -f / p if p > 0 else None

    unit = {"cm": cm, "k": k, "s": s, "pendiente": pend, "fijo": fijo, "eva_rep": eva_rep, "v0": v0(pend, fijo),
            "desglose": {"margen después de impuestos": cm * (1 - T), "cargo por el capital que inmoviliza": -w * k, "subsidio de proveedores": s},
            "dias": x["dias"], "ventas_insumos": Vi, "ventas_granos": Vg, "ventas": V}

    # ---------------------------------------------------------------- palancas
    sol = {sx["id"]: sx for sx in A["soluciones"]}
    dk_cap = 0.0
    if "capital" in sol:
        c = sol["capital"]
        dk_cap = c["eva"][1] / w
    pal = []

    def agrega(id_, t, por_que, evid, como, eva, dventas=(0.0, 0.0), dK=0.0, dfijo_pre=0.0, dmargen=0.0, indicador="", hoy="", meta="", estado="Por decidir", nota=""):
        ini, rampa = CALENDARIO[id_]
        app1, app2, lam = VISTAS[id_]
        pal.append({"id": id_, "t": t, "por_que": por_que, "evidencia": evid, "como": como, "eva": list(eva), "dventas": list(dventas), "dK": dK,
                    "dfijo_pre": dfijo_pre, "dmargen": dmargen, "indicador": indicador, "hoy": hoy, "meta": meta, "estado": estado, "nota": nota,
                    "responsable": RESPONSABLE[id_], "presupuesto": PRESUPUESTO[id_], "inicio": ini, "rampa": rampa,
                    "app": [app1, app2], "lamina": lam})

    cz = {c["id"]: c for c in A["causas"]}
    if "capital" in sol:
        c, cc = sol["capital"], cz["capital"]["cifras"]
        agrega("capital", "Cobrar a 70 días y tener 30 días de stock",
               f"Cada dólar vendido inmoviliza {k * 100:.0f} centavos de capital ({x['dias']['cobro']:.0f} días de cobro y {x['dias']['stock']:.0f} de stock). "
               f"Al {w * 100:.1f} % ese capital cuesta {w * k * 100:.1f} centavos por dólar: se come casi todo el margen.",
               [{"n": "Deudores", "v": cc["deudores"], "u": "M"}, {"n": "Inventario", "v": cc["inventario"], "u": "M"}, {"n": "Días de cobro", "v": cc["dias_cobro"], "u": "días"},
                {"n": "Días de stock", "v": cc["dias_stock"], "u": "días"}, {"n": "Cargo anual por el capital", "v": cc["cargo"], "u": "M"}],
               c["como"], c["eva"], dK=-dk_cap, indicador=c["indicador"], hoy=c["hoy"], meta=c["meta"], estado=c["estado"], nota=c["nota"])
    if "plazo" in sol:
        c, cc = sol["plazo"], cz["capital"]["cifras"]
        agrega("plazo", "Cobrar el plazo que se da: lista de precios por plazo",
               f"En cosecha y canje se cobró {(cc.get('recargo_cobrado') or 0) / max(cc.get('recargo_debido') or 1, 1) * 100:.0f} % del recargo que correspondía: "
               f"el plazo se regala y lo paga el capital.",
               [{"n": "Ventas a cosecha y canje", "v": (cc.get("tramo_ventas") or 0) / 1e6, "u": "M"}, {"n": "Recargo cobrado", "v": (cc.get("recargo_cobrado") or 0) / 1e6, "u": "M"},
                {"n": "Recargo que correspondía", "v": (cc.get("recargo_debido") or 0) / 1e6, "u": "M"}, {"n": "Faltante", "v": (cc.get("faltante") or 0) / 1e6, "u": "M"}],
               c["como"], c["eva"], dmargen=c["eva"][1] / (1 - T), indicador=c["indicador"], hoy=c["hoy"], meta=c["meta"], estado=c["estado"], nota=c["nota"])
    if "pedidos" in sol:
        c = sol["pedidos"]
        agrega("pedidos", "Pedido mínimo o cargo por pedido chico",
               "Los pedidos de menos de 1.000 USD usan logística, administración y crédito como uno grande y dejan muy poco margen: restan EVA.",
               [{"n": "EVA de los pedidos chicos", "v": -1.88, "u": "M"}, {"n": "Venta de pedidos chicos", "v": 5.35, "u": "M"}, {"n": "Pedidos", "v": 13346, "u": "n"}],
               c["como"], c["eva"], dventas=(-0.80, -0.80), indicador=c["indicador"], hoy=c["hoy"], meta=c["meta"], estado=c["estado"], nota=c["nota"])
    if "plazas" in sol:
        c = sol["plazas"]
        agrega("plazas", c["t"], "Tres plazas con EVA negativo en los últimos tres ejercicios: su margen no paga su estructura propia más la parte de la central.",
               [{"n": "EVA de las tres plazas", "v": -0.85, "u": "M"}], c["como"], c["eva"], dventas=(0.0, -5.06), dfijo_pre=-c["eva"][1] / (1 - T),
               indicador=c["indicador"], hoy=c["hoy"], meta=c["meta"], estado=c["estado"], nota=c["nota"])
    if "back_office" in sol:
        c = sol["back_office"]
        agrega("back_office", c["t"], "Cada sucursal factura y cobra por su cuenta: 23 administrativos para un trabajo que un centro hace con 16.",
               [{"n": "Dotación administrativa", "v": 23, "u": "personas"}, {"n": "Ahorro neto antes de impuestos", "v": 0.18, "u": "M"}],
               c["como"], c["eva"], dfijo_pre=-c["eva"][1] / (1 - T), indicador=c["indicador"], hoy=c["hoy"], meta=c["meta"], estado=c["estado"], nota=c["nota"])
    g = next((y for y in (u or {}).get("unidades", []) if y["unidad"] == "Granos"), None)
    if g:
        eg = -g["eva"] / 1e6
        agrega("granos", "Granos a EVA cero: que cobre la estructura que usa",
               f"Granos vende {g['ventas'] / 1e6:.0f} M ({g['peso_ventas'] * 100:.0f} % de la venta) con un margen de {g['margen_bruto'] / g['ventas'] * 100:.1f} %; "
               f"usa {-g['central'] / 1e6:.2f} M de estructura central y {-g['gastos'] / 1e6:.2f} M propios. Su EVA es {g['eva'] / 1e6:.2f} M.",
               [{"n": "Venta de Granos", "v": g["ventas"] / 1e6, "u": "M"}, {"n": "Margen bruto", "v": g["margen_bruto"] / 1e6, "u": "M"},
                {"n": "Estructura que usa", "v": -(g["central"] + g["gastos"]) / 1e6, "u": "M"}, {"n": "EVA", "v": g["eva"] / 1e6, "u": "M"}],
               "Comisión de consignación de mercado (≈ 1 % en lugar de 3,4 USD/t), servicios con margen (fletes, secada) y originación con futuros; "
               "si en dos campañas no llega, achicarlo a la mitad recortando su estructura atribuible.",
               [0.0, eg / 2, eg], dventas=(0.0, -Vg / 2), dmargen=eg / 2 / (1 - T), indicador="EVA de Granos", hoy=f"{g['eva'] / 1e6:.2f} M".replace(".", ","), meta="≥ 0",
               nota="Mínimo 0 (no se logra), central la mitad, máximo EVA cero. El escenario «depurar» lo achica a la mitad.")
    cli = {}
    try:
        import json
        m = json.load(open(R.BI / "costo" / "motor_mix.json", encoding="utf-8"))
        cli = {a["accion"]: a for a in m["clientes"]["acciones"]}
    except Exception:
        pass
    ca = next((v for k_, v in cli.items() if k_.startswith("Sólo contado")), None)
    cp = next((v for k_, v in cli.items() if k_.startswith("Precio")), None)
    if ca and cp:
        ev = (ca["palanca"] + cp["palanca"]) / 1e6
        agrega("clientes", "Clientes que sólo restan: contado o precio al piso",
               f"{ca['clientes'] + cp['clientes']:.0f} clientes compran {(ca['ventas'] + cp['ventas']) / 1e6:.1f} M con un EVA de {(ca['eva'] + cp['eva']) / 1e6:.2f} M: "
               "piden plazo, pedidos chicos y precio por debajo del piso del cotizador.",
               [{"n": "Clientes", "v": ca["clientes"] + cp["clientes"], "u": "n"}, {"n": "Venta", "v": (ca["ventas"] + cp["ventas"]) / 1e6, "u": "M"},
                {"n": "EVA", "v": (ca["eva"] + cp["eva"]) / 1e6, "u": "M"}],
               "Sólo contado o retiro en sucursal para los que retenerlos cuesta más de lo que dejan; para el resto, precio al piso del cotizador.",
               [ev * 0.5, ev, ev * 1.5], dventas=(0.0, -ca["ventas"] / 1e6), dmargen=ev / (1 - T), indicador="EVA de esos clientes",
               hoy=f"{(ca['eva'] + cp['eva']) / 1e6:.2f} M".replace(".", ","), meta="≥ 0", nota="Motor de mix: lo que se gana neto de la venta que se pierde.")

    # ---------------------------------------------------------------- después de las palancas: nueva economía unitaria
    nop0 = x["nopat_rep"]
    pre_tax_margin = sum(p["dmargen"] for p in pal)
    dfijo = sum(p["dfijo_pre"] for p in pal)
    K1 = K0 + sum(p["dK"] for p in pal)
    nop1 = nop0 + sum(p["eva"][1] for p in pal if p["id"] != "capital")
    eva1 = nop1 - w * K1 + sub0
    roic1 = nop1 / K1
    cm1 = cm + (sum(p["dmargen"] for p in pal if p["id"] in ("plazo", "clientes", "pedidos"))) / Vi
    k1 = (K1 - BU) / Vi
    pend1 = cm1 * (1 - T) - w * k1 + s
    fijo1 = eva1 - pend1 * Vi
    # crecer con la estructura congelada: lo que falta para superar con holgura (meta: ROIC ≥ costo neto + 3 pp)
    holgura = 0.03
    costo_neto1 = w - sub0 / K1
    eva_meta = holgura * K1
    falta = max(0.0, eva_meta - eva1)
    crec = falta / pend1 if pend1 > 0 else None
    if crec:
        ini, rampa = CALENDARIO["crecer"]
        agrega("crecer", f"Crecer {crec / Vi * 100:.0f} % la venta de insumos con la estructura congelada en dólares",
               f"Con las palancas, cada dólar más de venta de insumos deja {pend1 * 100:.1f} centavos de EVA (hoy {pend * 100:.1f}). Recién entonces crecer crea valor: "
               f"antes, crecer exige más capital caro.",
               [{"n": "EVA por dólar de venta, hoy", "v": pend * 100, "u": "centavos"}, {"n": "EVA por dólar, con las palancas", "v": pend1 * 100, "u": "centavos"}],
               "Presupuesto EJ28: más volumen en las plazas que ya crean valor (Rufino, Venado Tuerto, C. F., Comercios Centro, Villa Dolores) sin sumar estructura.",
               [falta * 0.5, falta, falta * 1.3], dventas=(crec, crec), indicador="Venta de insumos con estructura en USD del EJ26",
               hoy=f"{Vi:.1f} M".replace(".", ","), meta=f"{Vi + crec:.1f} M".replace(".", ","), estado="Meta del presupuesto",
               nota=f"Es lo que falta para que el ROIC supere el costo neto del capital por {holgura * 100:.0f} puntos. No cuenta una baja del riesgo país, que bajaría el WACC.")
    if crec:
        pal[-1]["dK"] = k1 * crec
        pal[-1]["nop"] = cm1 * (1 - T) * crec
        pal[-1]["dsub"] = s * crec
    nop2 = nop1 + (pal[-1]["nop"] if crec else 0.0)
    K2 = K1 + (pal[-1]["dK"] if crec else 0.0)
    sub2 = sub0 + (pal[-1]["dsub"] if crec else 0.0)
    eva2 = nop2 - w * K2 + sub2
    roic2 = nop2 / K2

    # ---------------------------------------------------------------- EVA según la facturación de insumos, en tres estructuras
    def curva(p_, f_):
        lo, hi = 40.0, 220.0
        xs = [lo + i * (hi - lo) / 60 for i in range(61)]
        return [[round(v_, 2), round(p_ * v_ + f_, 3)] for v_ in xs]
    pend_cap = pend + w * dk_cap / Vi
    fijo_cap = eva_rep + w * dk_cap - pend_cap * Vi
    estructuras = [
        {"id": "hoy", "t": "Hoy (EJ%s)" % str(ej)[2:], "pendiente": pend, "fijo": fijo, "v0": v0(pend, fijo), "curva": curva(pend, fijo)},
        {"id": "capital", "t": "Con cobro a 70 y stock a 30 días", "pendiente": pend_cap, "fijo": fijo_cap, "v0": v0(pend_cap, fijo_cap), "curva": curva(pend_cap, fijo_cap)},
        {"id": "palancas", "t": "Con todas las palancas", "pendiente": pend1, "fijo": fijo1, "v0": v0(pend1, fijo1), "curva": curva(pend1, fijo1)},
    ]
    # depurar: vender menos y ganar más (pedidos chicos, clientes que restan, tres plazas cerradas con 80 % de retención, Granos a la mitad)
    dep_v = sum(p["dventas"][1] for p in pal if p["id"] != "crecer")
    from causas import SUPUESTOS
    dep_eva = eva_rep + sum((p["eva"][2] if p["id"] == "plazas" else SUPUESTOS["granos_mitad"][0] if p["id"] == "granos" else p["eva"][1]) for p in pal if p["id"] != "crecer")
    escenarios = [
        {"id": "hoy", "t": "Hoy", "ventas": V, "eva": eva_rep, "roic": nop0 / K0},
        {"id": "palancas", "t": "Mismas ventas, con las palancas", "ventas": V + sum(p["dventas"][0] for p in pal if p["id"] != "crecer"), "eva": eva1, "roic": roic1},
        {"id": "depurar", "t": "Vender menos: depurar lo que resta", "ventas": V + dep_v, "eva": dep_eva, "roic": None},
        {"id": "crecer", "t": "Con las palancas y creciendo con la estructura congelada", "ventas": V + sum(p["dventas"][0] for p in pal), "eva": eva2, "roic": roic2},
    ]

    # ---------------------------------------------------------------- trayectoria mensual (EVA y ROIC anualizados) y caja
    hoy = dt.date.today()
    meses = _meses(f"{hoy.year}-{hoy.month:02d}", 30)
    tray = []
    caja_acum = 0.0
    prev_k = 0.0
    for mm in meses:
        dn, dk_ = 0.0, 0.0
        por = {}
        ds = 0.0
        for p in pal:
            a = _avance(mm, p["inicio"], p["rampa"])
            if p["id"] == "capital":
                dk_ += p["dK"] * a
                por[p["id"]] = -w * p["dK"] * a
            elif p["id"] == "crecer":
                dn += p["nop"] * a; dk_ += p["dK"] * a; ds += p["dsub"] * a
                por[p["id"]] = p["eva"][1] * a
            else:
                dn += p["eva"][1] * a
                por[p["id"]] = p["eva"][1] * a
        nop_, K_ = nop0 + dn, K0 + dk_
        libera = -(dk_ - prev_k); prev_k = dk_
        caja_acum += libera + (dn / 12)
        tray.append({"mes": mm, "nopat": nop_, "K": K_, "roic": nop_ / K_, "eva": nop_ - w * K_ + sub0 + ds, "costo_neto": w - (sub0 + ds) / K_, "wacc": w,
                     "caja_capital": libera, "caja_resultado": dn / 12, "caja_acum": caja_acum, "por": por})
    cruce = next((t_["mes"] for t_ in tray if t_["eva"] > 0), None)

    # ---------------------------------------------------------------- presupuesto: hoy, sin cambios y con las palancas
    ppto = [
        {"n": "Venta total", "hoy": V, "plan": V + sum(p["dventas"][0] for p in pal)},
        {"n": "Venta de insumos", "hoy": Vi, "plan": Vi + sum(p["dventas"][0] for p in pal)},
        {"n": "NOPAT repetible", "hoy": nop0, "plan": nop2},
        {"n": "Capital invertido", "hoy": K0, "plan": K2},
        {"n": "Días de cobro", "hoy": x["dias"]["cobro"], "plan": 70, "u": "días"},
        {"n": "Días de stock", "hoy": x["dias"]["stock"], "plan": 30, "u": "días"},
        {"n": "ROIC", "hoy": nop0 / K0, "plan": roic2, "u": "%"},
        {"n": "Costo neto del capital", "hoy": x["costo_neto"], "plan": w - sub2 / K2, "u": "%"},
        {"n": "WACC de mercado", "hoy": w, "plan": w, "u": "%"},
        {"n": "EVA", "hoy": eva_rep, "plan": eva2},
    ]
    return N.limpio({
        "ej": ej, "wacc": w, "costo_neto": x["costo_neto"], "subsidio": sub0, "K": K0, "nopat_rep": nop0, "eva_rep": eva_rep, "eva": x["eva"],
        "unit": unit, "palancas": pal, "estructuras": estructuras, "escenarios": escenarios,
        "despues": {"nopat": nop1, "K": K1, "roic": roic1, "eva": eva1, "costo_neto": costo_neto1, "con_crecer": {"nopat": nop2, "K": K2, "roic": roic2, "eva": eva2, "costo_neto": w - sub2 / K2}},
        "trayectoria": tray, "cruce": cruce, "presupuesto": ppto, "plan_valuacion_no_alcanza": True,
        "supuestos": {"calendario": CALENDARIO, "holgura": holgura,
                      "texto": "Los meses de inicio y las rampas son supuestos de implementación. El EVA de cada palanca sale de Causas y soluciones, "
                               "del ROIC por unidad y del motor de mix; el crecimiento es lo que falta para superar el costo neto por 3 puntos. "
                               "El WACC se mantiene en el del último ejercicio (una baja del riesgo país lo bajaría)."},
    })
