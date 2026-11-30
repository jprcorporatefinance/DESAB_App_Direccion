"""Causas y soluciones: por qué DESAB destruye valor y qué lo corrige, con cada cifra atada a su fuente.

El problema y las causas 1 a 4 salen en vivo de la serie de rentabilidad (/api/rentabilidad/serie). Las soluciones leen los
análisis ya medidos en desab_bi (cosecha y canje, motor de mix) y los informes de la plataforma (personal); lo que todavía
no tiene archivo propio va en SUPUESTOS con su fuente. Todo en M USD; el EVA de cada solución es por año, después de
impuestos, comparable con la brecha del último ejercicio.

GET /api/causas/arbol?cobro=70&stock=30   problema, causas con evidencia y series, soluciones con rango y cascada de cierre
GET /api/causas/camino                   camino a superar el costo del capital (causas/camino.py)
"""
from __future__ import annotations

import json
import os
import pathlib

import nucleo as N

TITULO = "Causas y soluciones"
BI = pathlib.Path(os.environ.get("DESAB_BI_DATOS", r"C:/Users/j_p_r/jpr/desab-clarion-mcp/desab_bi/datos"))
INF = pathlib.Path(__file__).parent.parent / "informes" / "datos"

# cifras medidas que todavía no están en un archivo que la plataforma lea; cada una con su origen
SUPUESTOS = {
    "back_office_neto": (0.180, "Informe de personal (24/10): escenario A, back office de sucursales centralizado, 7 puestos, neto de herramientas y analista"),
    "corteva_pct_compras": (0.29, "Revisión de la memoria, sección 1 (21/10): compras EJ26 del grupo Corteva (IdProveedor 1, 2, 37, 5638, 7678, 7679) 31,7 M USD"),
    "mejores_cobro": (55, "Mejores clientes (14/10): top 50 por EVA, días de cobro"),
    "resto_cobro": (108, "Mejores clientes (14/10): resto de los clientes, días de cobro"),
    "mejores_margen": (0.0885, "Mejores clientes (14/10): margen del top 50"),
    "resto_margen": (0.0927, "Mejores clientes (14/10): margen del resto"),
    "granos_eva": ((-0.39, -0.17), "Granos por cereal (27/11/2026): EVA completo (con la parte de la central, = unidad Granos del Pentágono) e incremental (sólo lo evitable), 12 meses a oct-26"),
    "granos_estructura": (1.03, "Pentágono, unidad Granos, 12 meses a oct-26: estructura propia 0,638 + amortizaciones 0,056 (evitable 0,69) + parte de la central 0,339, M USD/año. "
                                "Reemplaza los 1,96 M del costeo 2.2, que cargaba 0,88 M de IIBB sobre el valor del grano: en consignación IIBB grava la comisión (CF PBA art. 195)"),
    "granos_evitable": (0.69, "Estructura que desaparece si Granos cierra: propia 0,638 + amortizaciones 0,056 (Pentágono, 12 meses a oct-26), M USD/año"),
    "granos_comision": (0.46, "Informe de granos (24/10): comisión de consignación EJ26 en cuentas, M USD (≈ 3,4 USD/t)"),
    "granos_servicios": (2.5, "Informe de granos: servicios que se recuperan al costo (fletes 1,57 M más secada y paritarias); un 10 % de margen suma 0,2 a 0,3 M → base ≈ 2,5 M (estimación)"),
    "granos_originacion": ((0.1, 0.4), "Informe de granos: originación con futuros, 2–4 USD/t sobre 50 a 100 mil t (estimación sin historia de ofertas de exportadores)"),
    "granos_mitad": (0.09, "Granos por cereal (27/11/2026): achicarlo a la mitad recupera como mucho la mitad del EVA incremental (−0,17 M); la parte de la central (0,34 M) queda"),
}


def _j(p: pathlib.Path):
    return json.load(open(p, encoding="utf-8")) if p.exists() else None


def _r(x, d=4):
    return None if x is None else round(float(x), d)


def _n(v, d=1, signo=False):
    """Número en castellano: coma decimal y punto de miles."""
    s = f"{v:{'+' if signo else ''},.{d}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".").replace("-", "−")


def _p(v, d=0):
    return _n(v * 100, d) + " %"


def arbol(cobro: float = 70, stock: float = 30) -> dict:
    import rentabilidad
    S = rentabilidad.serie()
    F = [x for x in S["filas"] if x["ej"] >= 2013]
    x = F[-1]
    t = S["t"]
    ej = x["ej"]
    V, K = x["ventas"], x["K"]
    rep = x["rep_musd"]

    # ---------------------------------------------------------------- problema
    brecha_pp = x["roic"] - x["costo_neto"]
    problema = {"ej": ej, "ventas": V, "K": K, "roic": x["roic"], "costo_neto": x["costo_neto"], "wacc": x["wacc"], "brecha_pp": brecha_pp,
                "eva": x["eva"], "eva_rep": x["eva_rep"], "nopat": x["nopat"], "cargo": x["cargo"], "subsidio": x["subsidio"]}

    # ---------------------------------------------------------------- causa 1: el margen no paga la estructura
    m_ins, m_gr, m_sb, est = rep["Margen insumos a reposición"], rep["Margen granos"], rep["Servicios y bonificaciones"], -rep["Estructura (TC real de EJ26)"]
    mix = _j(BI / "costo" / "motor_mix.json") or {}
    rec = sum((mix.get("recuperos") or {}).values()) if mix else None
    serie1 = [{"ej": y["ej"], "margen_insumos": (y["rep_musd"]["Margen insumos a reposición"] / y["ventas_insumos"]) if y.get("ventas_insumos") else None,
               "margen_total": (y["rep_musd"]["Margen insumos a reposición"] + y["rep_musd"]["Margen granos"] + y["rep_musd"]["Servicios y bonificaciones"]) / y["ventas"],
               "estructura": -y["rep_musd"]["Estructura (TC real de EJ26)"] / y["ventas"]} for y in F if y["ventas"]]
    plazas_neg = [p for p in (mix.get("plazas") or {}).get("plazas", []) if p["plaza"] in (mix.get("valor") or {}).get("plazas_revisar", [])]
    fito = mix.get("fitosanitarios") or {}
    c1 = {"id": "margen", "titulo": "El margen no paga la estructura",
          "tesis": f"Los tres márgenes suman {_n(m_ins + m_gr + m_sb, 1)} M y la estructura cuesta {_n(est, 1)} M: antes del crédito de proveedores el negocio queda en {_n(m_ins + m_gr + m_sb - est, 1, True)} M.",
          "cifras": {"margen_insumos": m_ins, "margen_insumos_pct": m_ins / x["ventas_insumos"], "margen_granos": m_gr, "margen_granos_pct": m_gr / x["ventas_granos"],
                     "servicios_y_bonif": m_sb, "recuperos": rec, "bonificaciones": x.get("bonificaciones"), "estructura": est, "estructura_pct": est / V,
                     "financiacion_proveedores": rep["Financiación de proveedores"]},
          "serie": serie1,
          "detras": [
              {"t": "Pedidos chicos de fitosanitarios", "v": fito.get("eva_pedidos_chicos"), "u": "USD", "d": f"Los pedidos de menos de 1.000 USD dan {_n(fito.get('eva_pedidos_chicos', 0) / 1e6, 2)} M de EVA; los de 2.500 o más, {_n(fito.get('eva_pedidos_grandes', 0) / 1e6, 2, True)} M."},
              {"t": "Tres plazas con EVA negativo hace tres ejercicios", "v": sum(p["eva"] for p in plazas_neg), "u": "USD",
               "d": ", ".join(f"{p['plaza']} {_n(p['eva'] / 1e6, 2)}" for p in plazas_neg) + " M en EJ26."},
              {"t": "Servicios es casi todo recupero", "v": rec * 1e6 if rec else None, "u": "USD", "d": "Logística, marketing y combustibles que pagan otros: no es ganancia y no hay que «crecer Servicios»."},
              {"t": "Granos usa estructura y no la paga", "v": None, "u": "", "d": f"Margen {_n(m_gr, 2)} M sobre {_n(x['ventas_granos'], 0)} M de venta; EVA {_n(SUPUESTOS['granos_eva'][0][0])} M con la parte de la central y {_n(SUPUESTOS['granos_eva'][0][1])} M sólo con lo evitable ({_n(SUPUESTOS['granos_evitable'][0], 2)} M)."}],
          "abrir": [["rentabilidad", "ROIC repetible y no repetible"], ["costo-kardex", "Costo por kardex"], ["informe-granos", "Granos"]]}

    # ---------------------------------------------------------------- causa 2: demasiado capital y nadie lo paga
    cc = _j(BI / "costo" / "cosecha_canje.json") or {}
    tramo = (cc.get("total") or {}).get("tramo") or {}
    n_ej = len(cc.get("ejercicios") or []) or 3
    c2 = {"id": "capital", "titulo": "Demasiado capital, y el plazo no se cobra",
          "tesis": f"Deudores por {_n(x['deudores'], 1)} M ({_n(x['dias']['cobro'], 0)} días de venta) e inventario por {_n(x['inventario'], 1)} M: al {_p(x['wacc'], 1)} ese capital cuesta {_n(x['cargo'], 1)} M por año. En la venta a cosecha y canje se cobró {_n(tramo.get('recargo_cobrado', 0) / 1e6, 1)} M de recargo cuando correspondían {_n(tramo.get('recargo_debido', 0) / 1e6, 1)} M.",
          "cifras": {"deudores": x["deudores"], "inventario": x["inventario"], "bienes_uso": x["bienes_uso"], "dias_cobro": x["dias"]["cobro"], "dias_stock": x["dias"]["stock"],
                     "cargo": x["cargo"], "tramo_ventas": tramo.get("ventas_usd"), "tramo_pct": tramo.get("pct_ventas"), "tramo_plazo": tramo.get("plazo_pactado"),
                     "recargo_cobrado": tramo.get("recargo_cobrado"), "recargo_debido": tramo.get("recargo_debido"), "faltante": tramo.get("faltante"),
                     "faltante_neto": tramo.get("faltante_neto_sobreprecio"), "ejercicios": n_ej},
          "serie": [{"ej": y["ej"], "cobro": y["dias"]["cobro"], "stock": y["dias"]["stock"]} for y in F],
          "detras": [
              {"t": "Los mejores clientes no tienen más margen: usan menos capital", "v": None, "u": "",
               "d": f"Margen {_p(SUPUESTOS['mejores_margen'][0], 1)} contra {_p(SUPUESTOS['resto_margen'][0], 1)} del resto, pero pagan en {SUPUESTOS['mejores_cobro'][0]} días contra {SUPUESTOS['resto_cobro'][0]}."},
              {"t": "Cosecha y canje: la mitad de los bienes", "v": tramo.get("ventas_usd"), "u": "USD",
               "d": f"{_p(tramo.get('pct_ventas', 0), 0)} de los bienes en EJ{str(min(cc.get('ejercicios') or [2024]))[2:]}–{str(max(cc.get('ejercicios') or [2026]))[2:]}, {_n(tramo.get('clientes', 0), 0)} clientes, {_n(tramo.get('plazo_pactado', 0), 0)} días de plazo pactado; tasa implícita cobrada {_p((cc.get('tasa_implicita_total') or {}).get('tasa', 0), 1)} contra un costo de capital de {_p(cc.get('wacc', 0), 1)}."}],
          "abrir": [["rentabilidad", "Capital y EVA por año"]]}

    # ---------------------------------------------------------------- causa 3: la macro lo tapaba
    nop = sum(y["nopat"] for y in F); nop_rep = sum(y["nopat_rep"] for y in F)
    c3 = {"id": "macro", "titulo": "La macro lo tapaba",
          "tesis": f"Entre EJ{str(F[0]['ej'])[2:]} y EJ{str(ej)[2:]}, {_p(1 - nop_rep / nop, 0)} de la ganancia operativa después de impuestos vino de la macro (licuación de la estructura, intereses en pesos, tenencia). Sin eso el EVA acumulado es {_n(sum(y['eva_rep'] for y in F), 1)} M. La caída reciente no es que el negocio empeoró: es el fin de las rentas.",
          "cifras": {"nopat": nop, "nopat_rep": nop_rep, "pct_macro": 1 - nop_rep / nop, "eva_acum": sum(y["eva"] for y in F), "eva_rep_acum": sum(y["eva_rep"] for y in F)},
          "serie": [{"ej": y["ej"], "rep": y["nopat_rep"], "norep": y["nopat"] - y["nopat_rep"]} for y in F],
          "detras": [], "abrir": [["rentabilidad", "ROIC repetible y no repetible"]]}

    # ---------------------------------------------------------------- causa 4: el financiamiento es frágil
    c4 = {"id": "fragil", "titulo": "Se sostiene con el crédito de proveedores, y concentrado",
          "tesis": f"Los proveedores financian el {_p(x['w_prov'], 0)} del capital y le dan a DESAB {_n(x['subsidio'], 1)} M por año de tasa por debajo del mercado. El grupo Corteva es el {_p(SUPUESTOS['corteva_pct_compras'][0], 0)} de las compras: si acorta el plazo, la caja no tiene respaldo. No explica la pérdida; explica la fragilidad.",
          "cifras": {"w_prov": x["w_prov"], "w_banco": x["w_banco"], "w_eq": x["w_eq"], "subsidio": x["subsidio"], "proveedores": x["proveedores"], "corteva_pct": SUPUESTOS["corteva_pct_compras"][0]},
          "serie": [{"ej": y["ej"], "prov": y["w_prov"], "banco": y["w_banco"], "eq": y["w_eq"]} for y in F],
          "detras": [], "abrir": [["tesoreria", "Tesorería"]]}

    # ---------------------------------------------------------------- soluciones (EVA por año, M USD)
    sol = []
    # capital: llevar cobro y stock a la meta; ahorro = capital liberado × WACC
    dk_cobro = max(0.0, x["deudores"] - V * cobro / 365); dk_stock = max(0.0, x["inventario"] - V * stock / 365)
    ev_cap = (dk_cobro + dk_stock) * x["wacc"]
    sol.append({"id": "capital", "causa": "capital", "t": f"Cobro a {_n(cobro, 0)} días y stock a {_n(stock, 0)} días",
                "como": "Límite de plazo por cliente según su calificación, cobranza preventiva en el área de Créditos y compras atadas a la venta comprometida.",
                "indicador": "Días de cobro y de stock", "hoy": f"{_n(x['dias']['cobro'], 0)} y {_n(x['dias']['stock'], 0)} días", "meta": f"{_n(cobro, 0)} y {_n(stock, 0)} días",
                "eva": [ev_cap * .7, ev_cap, ev_cap], "nota": f"Libera {_n(dk_cobro + dk_stock, 1)} M de capital ({_n(dk_cobro, 1)} de deudores y {_n(dk_stock, 1)} de stock) al {_p(x['wacc'], 1)}. Mínimo: 70 % de la meta.",
                "estado": "Por decidir"})
    # plazo: recargo que falta en cosecha y canje, ajustado por el solapamiento con la reducción de días
    if tramo:
        aj = min(1.0, cobro / x["dias"]["cobro"])
        lo, hi = tramo["faltante_neto_sobreprecio"] / n_ej / 1e6 * (1 - t), tramo["faltante"] / n_ej / 1e6 * (1 - t)
        sol.append({"id": "plazo", "causa": "capital", "t": "Lista de precios por plazo: cobrar el plazo que se da",
                    "como": "Recargo = costo de capital × días / 365 + mora esperada × 23 % de pérdida, factura por factura; en el canje, quintales sobre el futuro de la posición de cosecha neto de gastos.",
                    "indicador": "Recargo cobrado ÷ recargo que corresponde", "hoy": f"{_p(tramo['recargo_cobrado'] / tramo['recargo_debido'], 0)}", "meta": "100 %",
                    "eva": [lo * aj, (lo + hi) / 2 * aj, hi], "nota": f"Faltante de {_n(tramo['faltante'] / 1e6, 1)} M en {n_ej} ejercicios ({_n(tramo['faltante_neto_sobreprecio'] / 1e6, 1)} neto del sobreprecio del canje), después de impuestos. Central y mínimo × {_n(aj, 2)} porque con menos días el recargo base es menor.",
                    "estado": "En el cotizador; falta aplicarlo en la lista y el canje"})
    # pedidos chicos y plazas (motor de mix, EVA anual)
    pp = mix.get("palanca_pedidos") or {}
    if pp:
        sol.append({"id": "pedidos", "causa": "margen", "t": "Pedido mínimo o cargo por pedido chico",
                    "como": "Pedido mínimo de 1.000 USD en fitosanitarios, agrupar entregas o cobrar el flete del pedido chico.",
                    "indicador": "EVA de los pedidos de menos de 1.000 USD", "hoy": f"{_n(mix['pedidos']['eva_chicos'] / 1e6, 2)} M", "meta": "≥ 0",
                    "eva": [pp["min"]["eva"] / 1e6, pp["central"]["eva"] / 1e6, pp["max"]["eva"] / 1e6],
                    "nota": f"{_n(mix['pedidos']['chicos'], 0)} pedidos, {_n(mix['pedidos']['clientes_con_chicos'], 0)} clientes; incluye las ventas que se pierden.", "estado": "Por decidir"})
    if plazas_neg:
        cv, ce = sum(p["convertir"] for p in plazas_neg) / 1e6, sum(p["cerrar_80"] for p in plazas_neg) / 1e6
        sol.append({"id": "plazas", "causa": "margen", "t": "Convertir o cerrar " + ", ".join(p["plaza"] for p in plazas_neg[:-1]) + " y " + plazas_neg[-1]["plaza"],
                    "como": "Pasarlas a punto de venta atendido desde la plaza vecina (convertir); cerrar sólo si se retiene 80 % de los clientes.",
                    "indicador": "EVA por plaza", "hoy": f"{_n(sum(p['eva'] for p in plazas_neg) / 1e6, 2)} M", "meta": "≥ 0",
                    "eva": [cv, cv, ce], "nota": "Mínimo y central: convertir. Máximo: cerrar con 80 % de retención. Falta el gasto fijo evitable que confirme DESAB.", "estado": "Pide datos a DESAB"})
    bo = SUPUESTOS["back_office_neto"][0] * (1 - t)
    sol.append({"id": "back_office", "causa": "margen", "t": "Centralizar el back office de las sucursales",
                "como": "Facturación y cobranza en un centro, por bajas naturales y reasignaciones; 16 administrativos contra 23.",
                "indicador": "Dotación administrativa", "hoy": "23", "meta": "16", "eva": [0.0, bo, bo],
                "nota": "Ahorro neto de 180 mil USD por año antes de impuestos (237 mil brutos menos herramientas y un analista). Falta validar contra la nómina real.", "estado": "Pide datos a DESAB"})
    for s in sol:
        s["eva"] = [_r(v) for v in s["eva"]]
    fuera = [{"t": "Granos: cobrar la estructura que usa o achicarlo", "d": f"Su estructura evitable es {_n(SUPUESTOS['granos_evitable'][0], 2)} M (no 1,96: el costeo le cargaba IIBB sobre el valor del grano). Achicarlo a la mitad vale como mucho {_n(SUPUESTOS['granos_mitad'][0], 2, True)} M; un cargo fijo de 150 USD por liquidación o ≈ 220 mil t lo llevan a EVA incremental positivo. Regla inmediata: vender el futuro al firmar cada canje en kilos y no guardar grano sin cubrir.", "estado": "A revisar"},
             {"t": "Defensa ante Corteva", "d": "Estado de cuenta del grupo, línea bancaria de respaldo de 8,1 M y compras repartidas: baja el riesgo de que el plazo se corte, no suma EVA.", "estado": "Urgente"}]

    # Granos por separado: base para el cálculo de equilibrio que hace la vista (el plazo del canje va aparte)
    gi = _j(INF / "granos.json") or {}
    gej = next((r for r in gi.get("series_por_ej", []) if r.get("ej") == ej), {})
    canje = (cc.get("total") or {}).get("canje") or {}
    granos = {"ej": ej, "t": gej.get("t_lpg_consignacion"), "t_con_precio": gej.get("t_vendidas_con_precio"), "resultado": m_gr, "ventas": x["ventas_granos"],
              "estructura": SUPUESTOS["granos_estructura"][0], "evitable": SUPUESTOS["granos_evitable"][0], "comision": SUPUESTOS["granos_comision"][0], "servicios": SUPUESTOS["granos_servicios"][0],
              "originacion": SUPUESTOS["granos_originacion"][0], "wacc": x["wacc"], "t_imp": t,
              "t_max_hist": max((v for r in gi.get("series_por_ej", []) if r.get("ej", 0) <= ej for v in [r.get("t_lpg_consignacion")] if v is not None and v == v), default=None),
              "canje_faltante": canje.get("faltante", 0) / n_ej / 1e6 if canje else None, "canje_faltante_neto": canje.get("faltante_neto_sobreprecio", 0) / n_ej / 1e6 if canje else None,
              "carry": [gi.get("carry_casos_positivos"), gi.get("carry_casos")]}

    # cascada: del EVA de hoy al EVA con las soluciones (central)
    pasos = [{"n": f"EVA EJ{str(ej)[2:]}", "v": x["eva"], "total": True}] + [{"n": s["t"], "v": s["eva"][1], "nota": s["nota"]} for s in sol]
    fin = x["eva"] + sum(s["eva"][1] for s in sol)
    pasos.append({"n": "EVA con las soluciones", "v": fin, "total": True})
    cierre = {"hoy": x["eva"], "central": fin, "min": x["eva"] + sum(s["eva"][0] for s in sol), "max": x["eva"] + sum(s["eva"][2] for s in sol),
              "sin_capital": x["eva"] + sum(s["eva"][1] for s in sol if s["id"] != "capital")}

    fuentes = {"serie": "Serie de rentabilidad (roic_descompuesto) de la plataforma", "cosecha_canje": cc.get("generado"), "motor_mix": mix.get("generado"),
               "wacc_mix": mix.get("wacc"), "supuestos": {k: v[1] for k, v in SUPUESTOS.items()}}
    return N.limpio({"problema": problema, "causas": [c1, c2, c3, c4], "soluciones": sol, "fuera": fuera, "granos": granos, "cascada": pasos, "cierre": cierre,
                     "metas": {"cobro": cobro, "stock": stock}, "fuentes": fuentes})


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route

    async def h(r):
        try:
            q = r.query_params
            return N.ok(await run_in_threadpool(arbol, float(q.get("cobro", 70)), float(q.get("stock", 30))))
        except Exception as e:
            return N.err(e)
    async def h_camino(r):
        try:
            from causas.camino import camino
            return N.ok(await run_in_threadpool(camino))
        except Exception as e:
            return N.err(e)
    return [Route("/api/causas/arbol", h), Route("/api/causas/camino", h_camino)]
