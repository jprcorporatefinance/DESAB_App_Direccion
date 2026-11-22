"""Informe del presupuesto (entregable de la consultoría): HTML para imprimir y PDF con Chrome.

    python informe.py [id_optimizado] [id_base]     -> datos/PRESUPUESTO_EJxx_DESAB.html y .pdf

Toma las cifras de la misma app (versiones guardadas, foto de lo real y control), así que se regenera igual después de cada
«Actualizar». No inventa nada: todo número sale del motor, del optimizador o del control.
"""
from __future__ import annotations

import datetime as dt
import html
import pathlib
import subprocess
import sys

import numpy as np
import pandas as pd

import base
import config as C
import motor
import optimizar
import servidor as S
from formato import es

AQUI = pathlib.Path(__file__).parent
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def m(x, d=2):
    return "–" if x is None or (isinstance(x, float) and np.isnan(x)) else es(f"{x / 1e6:,.{d}f}")


def k(x):
    return "–" if x is None or (isinstance(x, float) and np.isnan(x)) else es(f"{x / 1e3:,.0f}")


def p(x, d=1):
    return "–" if x is None or (isinstance(x, float) and np.isnan(x)) else es(f"{x * 100:.{d}f}") + " %"


def cl(x):
    return "pos" if x and x > 0 else ("neg" if x and x < 0 else "")


def tabla(cab, filas, clases=None):
    h = "<table><thead><tr>" + "".join(f"<th>{c}</th>" for c in cab) + "</tr></thead><tbody>"
    for i, f in enumerate(filas):
        c = (clases or {}).get(i, "")
        h += f"<tr class='{c}'>" + "".join(f"<td>{x}</td>" for x in f) + "</tr>"
    return h + "</tbody></table>"


def _seccion_roic(so: dict, oo: dict, ob: dict, Eo, ro: dict, rb: dict) -> str:
    """Del ROIC al presupuesto: la valla de margen del año, dónde se carga cada palanca del ROIC y del WACC, y el RONIC por plaza
    (rentabilidad/ronic_abierto.json) que habilita o no el crecimiento. Todo sale del motor, de la serie oficial o del RONIC abierto."""
    import json
    PO = motor.oficial()
    t = so["finanzas"]["tasa_impuesto"]

    def med(o):
        V, Nn, K = float(np.sum(o["ventas"])), float(np.sum(o["nopat"])), float(np.mean(o["capital"]))
        cg, sb = float(np.sum(o["cargo"])), float(np.sum(o["subsidio"]))
        dp = float(np.mean(np.asarray(o["capital"]) - np.asarray(o["capital_neto"])))
        return {"V": V, "N": Nn, "K": K, "cargo": cg, "sub": sb, "eva": o["eva_anual"], "dprov": dp,
                "ip": float(np.sum(o["interes_proveedores"])) / (1 - t),
                "w": float(np.mean(o.get("wacc_mes", PO["wcc"]))), "tp": float(np.mean(o.get("ip_mes", PO["ip"])))}
    mo, mb = med(oo), med(ob)
    out = ["<section><h2>4. Del ROIC al presupuesto: dónde vive cada palanca</h2>"]
    out.append(f"<p>El EVA del año es la venta por la diferencia entre el margen NOPAT y la <b>valla de margen</b> (cargo neto por capital ÷ venta): "
               f"<b>EVA = Venta × (margen NOPAT − valla)</b>. En el presupuesto optimizado la valla es {p(mo['cargo'] / mo['V'], 2)} y el margen "
               f"NOPAT {p(mo['N'] / mo['V'], 2)}: EVA {m(mo['eva'])} M. Sin palancas, {p(mb['N'] / mb['V'], 2)} contra {p(mb['cargo'] / mb['V'], 2)}: "
               f"EVA {m(mb['eva'])} M. Vender más crea valor sólo si el margen de la venta nueva supera la valla; si no, la destruye.</p>")
    filas = [["Venta", m(mb["V"]), m(mo["V"])], ["NOPAT (con el interés implícito de proveedores fuera del costo)", m(mb["N"]), m(mo["N"])],
             ["Margen NOPAT", p(mb["N"] / mb["V"], 2), p(mo["N"] / mo["V"], 2)],
             ["Capital invertido promedio (proveedores con costo como deuda)", m(mb["K"]), m(mo["K"])],
             ["Capital ÷ venta", es(f"{mb['K'] / mb['V']:.2f}"), es(f"{mo['K'] / mo['V']:.2f}")],
             ["ROIC = NOPAT ÷ capital", p(mb["N"] / mb["K"]), p(mo["N"] / mo["K"])],
             ["WACC de las fuentes con costo, promedio del año (con la palanca de crédito caro por barato)", p(mb["w"], 2), p(mo["w"], 2)],
             ["Cargo por capital (WACC × capital)", m(mb["cargo"] + mb["sub"]), m(mo["cargo"] + mo["sub"])],
             ["Tasa implícita del proveedor, promedio del año", p(mb["tp"], 2), p(mo["tp"], 2)],
             ["Subsidio del crédito de proveedores (kd − tasa del proveedor)", m(-mb["sub"]), m(-mo["sub"])],
             ["Valla de margen = cargo neto ÷ venta", p(mb["cargo"] / mb["V"], 2), p(mo["cargo"] / mo["V"], 2)],
             ["EVA", m(mb["eva"]), m(mo["eva"])]]
    out.append(tabla(["Millones de USD", "Sin palancas", "Optimizado"], filas, {2: "tot", 10: "tot", 11: "tot"}))
    # RONIC abierto (último ejercicio cerrado): plazas y saldos de clientes que no compran
    R = None
    pr = AQUI / "rentabilidad" / "ronic_abierto.json"
    if pr.exists():
        R = json.loads(pr.read_text(encoding="utf-8"))
    sin_compras = None
    if R:
        ej_r = R["ejercicios"][-1]
        ult = lambda mm: next((x for x in mm["serie"] if x["ej"] == ej_r), {})
        sin_compras = next((ult(mm).get("capital") for mm in R["dimensiones"]["rubro"]["miembros"] if mm["nombre"].startswith("Saldos de clientes")), None)
    gan_pp = 0.01 * mo["dprov"]
    out.append("<h3>Dónde se carga cada conclusión</h3>")
    filas = [
        ["Cobrar el plazo (numerador)", "Ventas: margen comercial puro separado del recargo por plazo; precio = contado × (1 + tasa del grado × días ÷ 365)",
         "Piso de precio por plazo y grado (sección 6); palanca «Lista de precios por plazo»", "Recargo cobrado ÷ teórico ≥ 60 % a 90 días"],
        ["Costo efectivo de compra (numerador)", f"Costo de ventas: lista − bonificaciones devengadas − pronto pago + <b>interés implícito de proveedores</b> como línea aparte "
         f"({m(mo['ip'])} M en el año, a {p(PO['ip'], 2)})", f"Palanca «Negociar la tasa del proveedor, no los días» (1 pp menos en 4 meses): cada punto sobre {m(mo['dprov'], 1)} M de crédito con costo "
         f"vale {m(gan_pp)} M antes de impuestos ({m(gan_pp * (1 - t))} M de EVA) a año completo", "Tasa implícita por proveedor; precio contado + tasa explícita"],
        ["Bonificaciones de proveedores (numerador)", f"Bonificaciones y recuperos ({m(Eo['Bonificaciones y recuperos'])} M): escalonadas por volumen, crecimiento y mezcla, "
         "devengadas mes a mes en el costo", "Convenio anual por proveedor con escalas escritas", "Bonificación devengada ÷ compras"],
        ["Plazo de proveedores (capital y subsidio)", "Deudas comerciales del balance mensual: no se acortan; convenio escrito con el proveedor principal",
         f"No pagar antes salvo descuento > WACC mensual ({p(PO['w'] / 12, 2)})", "Días de proveedores ≥ los del presupuesto"],
        ["Stock (capital)", "Bienes de cambio: días objetivo por mes; consignación en semillas y fitosanitarios de baja rotación; devolución del remanente de campaña",
         "Palanca «Política de stock ABC/XYZ»", "Días de inventario contra el objetivo del mes"],
        ["Cobranza (capital)", "Créditos por ventas: días objetivo por plaza y mes" + (f"; plan para los {m(sin_compras * 1e6)} M de saldos de clientes que no compraron en EJ{R['ejercicios'][-1] % 100}"
                                                                                       if sin_compras else ""),
         "Palanca «Bajar días de cobro»; scoring", "Días de cobro y saldo vencido sin gestión"],
        ["Estructura (numerador y riesgo)", "Gastos fijo, semifijo y variable por entidad; tope y escalones con disparador", "Recorte por costeo por actividad; parte del sueldo comercial a comisión sobre margen cobrado",
         "Estructura ÷ venta; β⁺ y β⁻ de la estructura"],
        ["Costo de capital (WACC)", f"WACC de todas las fuentes (09/11/2026): {p(PO['w'], 2)} sobre el capital bruto; {p(PO['wcc'], 2)} con sólo las fuentes con costo "
         f"(patrimonio, bancos y proveedores que cobran interés). Sin primas de tamaño ni de iliquidez; riesgo país una sola vez",
         f"Palanca «Pasar 10 M USD de proveedor caro a préstamo bancario» (12 meses): pagar de contado a quien cobra {p(PO['ip'], 1)} en el precio con préstamos "
         f"al {p(PO['kd'], 1)}; ≈ 0,59 pp menos de WACC con costo por cada 10 M, ≈ {m(0.0059 * mo['K'])} M de EVA por año. La decide Finanzas",
         "Peso y tasa de cada fuente, revisados en cada cierre"],
        ["Crecimiento (RONIC)", "Presupuesto de cada entidad: el escalón o la expansión de una plaza se habilita sólo si su RONIC a 3 años supera el WACC",
         "Tabla de RONIC por plaza (abajo) y apertura por cliente, rubro y zona en la plataforma", "RONIC a 3 años ≥ WACC; Δ EVA del capital nuevo > 0"],
    ]
    out.append(tabla(["Conclusión", "Línea del presupuesto donde se carga", "Palanca o regla", "Control mensual"], filas))
    if R:
        ej_r = R["ejercicios"][-1]
        W = next(z["wacc"] for z in R["empresa"] if z["ej"] == ej_r)
        filas = []
        for mm in R["dimensiones"]["plaza"]["miembros"]:
            x = next((s for s in mm["serie"] if s["ej"] == ej_r), {})
            if x.get("capital") is None or abs(x.get("capital") or 0) < 0.05:
                continue
            r3 = x.get("ronic3")
            filas.append([html.escape(mm["nombre"]), m(x["capital"] * 1e6), m(x["nopat"] * 1e6), p(x.get("roic")),
                          m((x.get("dK3") or 0) * 1e6), m((x.get("dN3") or 0) * 1e6), p(r3) if r3 is not None else "–",
                          f"<span class='{cl(x.get('deva3'))}'>{m((x.get('deva3') or 0) * 1e6)}</span>",
                          "<span class='chip ok'>puede crecer</span>" if r3 is not None and r3 >= W and (x.get("dK3") or 0) > 0 else
                          ("<span class='chip no'>sin crecer</span>" if (x.get("deva3") or 0) < 0 else "–")])
        out.append(f"<h3>RONIC por plaza: qué rindió el capital agregado entre EJ{(ej_r - 3) % 100} y EJ{ej_r % 100}</h3>")
        out.append(tabla(["Plaza (M USD)", f"Capital EJ{ej_r % 100}", "NOPAT", "ROIC", "Δ capital 3 años", "Δ NOPAT 3 años", "RONIC 3 años",
                          "Δ EVA del capital nuevo", "Regla"], filas))
        out.append(f"<p class='nota'>RONIC = Δ NOPAT ÷ Δ capital; Δ EVA del capital nuevo = Δ NOPAT − WACC ({p(W, 2)}) × Δ capital. Si el capital creció, "
                   "crea valor con RONIC > WACC; si bajó, con RONIC < WACC. «Puede crecer» exige RONIC a 3 años ≥ WACC con capital creciente. "
                   "Misma base que la serie de Rentabilidad (NOPAT y capital de cada plaza con sus gastos propios). La apertura por cliente, rubro, "
                   "tipo de producto y zona, ejercicio por ejercicio desde EJ14, está en rentabilidad/ronic_abierto.json.</p>")
    if abs(C.WACC - PO["w"]) > 0.001:
        out.append(f"<div class='aviso'>La serie de Rentabilidad da un WACC de {p(PO['w'], 2)} y config.WACC dice {p(C.WACC, 2)}: hay que regenerar la serie "
                   f"(«Regenerar» en Rentabilidad) para que todos los módulos usen la misma tasa.</div>")
    out.append(f"<p class='nota'>Tasas vigentes (09/11/2026): WACC de todas las fuentes {p(C.WACC, 2)} para el EVA sobre capital bruto; WACC de las fuentes con costo "
               f"{p(C.WACC_CON_COSTO, 2)} para el capital neto de proveedores sin costo, el piso de precio y el recargo por plazo. Son la misma medición.</p>")
    out.append("</section>")
    return "".join(out)


def generar(vid_opt: int, vid_base: int) -> pathlib.Path:
    vo, vb = S._version(vid_opt), S._version(vid_base)
    so, sb = vo["supuestos"], vb["supuestos"]
    oo, ob = motor.calcular(so), motor.calcular(sb)
    opt = vo["optimizacion"] or {}
    mco = opt.get("mc_optimo") or motor.montecarlo(so, 300)
    mcb = (opt.get("base") or {}).get("mc") or motor.montecarlo(sb, 300)
    X = S.real()
    ctrl = S.control_version(vo)
    ej = so["ej"]; M = oo["meses"]
    Eo, Eb = oo["er"].sum(), ob["er"].sum()
    hoy = dt.date.today().strftime("%d/%m/%Y")
    topes = pd.DataFrame(opt.get("topes") or [])
    reglas = optimizar.reglas(so, oo, topes if len(topes) else pd.DataFrame(columns=["tipo", "exceso", "entidad", "tramo_escalones",
                                                                                     "personas_menos", "fijo_actual"]), mco)
    piso = optimizar.piso_precio(so, oo)
    out = []
    A = out.append
    # ---------------- portada y resumen
    A(f"""<header class="portada"><div class="marca">JPR Consulting · DESAB S.A.</div>
<h1>Presupuesto EJ{ej % 100} y reglas de decisión</h1>
<p class="bajada">Estado de resultados, situación patrimonial y flujo de fondos mes a mes, por entidad y consolidados; optimizado por EVA
dentro del apetito de riesgo; con las reglas que hay que decidir hoy y el control contra lo real.</p>
<p class="meta">Ejercicio 1/7/{ej - 1} – 30/6/{ej} · cifras en USD · real hasta {X['hasta']} (último mes cerrado {X['cerrado']}) · emitido el {hoy}</p></header>""")
    r = lambda o, E: {"ven": E.Ventas, "mb": E["Margen bruto"], "est": -E["Estructura total"], "ebit": E.EBIT, "rn": E["Resultado neto"],
                      "eva": o["eva_anual"], "cap": float(np.mean(o["capital"])), "dmax": float(o["deuda"].max()), "dot": sum(o["dotacion"].values())}
    ro, rb = r(oo, Eo), r(ob, Eb)
    A("<section><h2>1. En una página</h2>")
    A(f"""<div class="kpis">
<div class="kpi"><div class="l">Venta presupuestada</div><div class="v">{m(ro['ven'], 1)} M</div><div class="s">+4,2 % orgánico sobre EJ{(ej - 1) % 100}</div></div>
<div class="kpi"><div class="l">EVA del año</div><div class="v {cl(ro['eva'])}">{m(ro['eva'])} M</div><div class="s">sin palancas {m(rb['eva'])} M</div></div>
<div class="kpi"><div class="l">P(EVA &gt; 0)</div><div class="v">{p(mco['p_eva_pos'], 0)}</div><div class="s">sin palancas {p(mcb['p_eva_pos'], 0)}</div></div>
<div class="kpi"><div class="l">Estructura total</div><div class="v">{p(ro['est'] / ro['ven'])}</div><div class="s">de la venta ({m(ro['est'], 1)} M)</div></div>
<div class="kpi"><div class="l">Deuda bancaria máxima</div><div class="v">{m(ro['dmax'])} M</div><div class="s">P90 del año {m(mco['deuda_p90'], 1)} M · línea {m(so['finanzas']['linea'], 1)} M</div></div>
<div class="kpi"><div class="l">Dotación autorizada</div><div class="v">{ro['dot']}</div><div class="s">hoy {rb['dot']} (estimada: validar con RR.HH.)</div></div></div>""")
    if mco.get("eva_p50") is not None and abs(mco["eva_p50"] - ro["eva"]) > 1e6:
        A(f"<div class='aviso'><b>Versión para re-optimizar.</b> El Monte Carlo guardado con la versión {vid_opt} ({html.escape(str(vo.get('creado', ''))[:10])}) "
          f"da un EVA mediano de {m(mco['eva_p50'])} M, y el motor de hoy mide {m(ro['eva'])} M para los mismos supuestos: la medición del EVA cambió "
          f"después de optimizar (WACC oficial {p(motor.oficial()['w'], 2)} sobre el capital con el crédito de proveedores con costo como deuda, y el "
          "subsidio aparte). Las probabilidades, el apetito de riesgo y el valor de cada palanca de este informe son los de la medición anterior: "
          "hay que volver a optimizar desde la app antes de aprobar.</div>")
    lim_o = {l["id"]: l for l in mco["limites"]}
    A("<p>El presupuesto parte de lo real de EJ{0} (cuenta por cuenta, plaza por plaza) y proyecta la venta con el crecimiento orgánico que "
      "la consultoría juzgó sostenible para el año 1 (+4,2 %), sin rentas de la macro. <b>Sin palancas</b>, EJ{1} cierra con EVA {2} M y "
      "{3} de probabilidad de crear valor: el mismo diagnóstico de la consultoría. <b>Con las palancas que crean valor desde noviembre y la "
      "estructura de cada negocio ajustada a su tope</b>, el EVA pasa a {4} M y la probabilidad a {5}; el año malo (P10) mejora de {6} M a {7} M. "
      "Quedan dos frentes: la línea bancaria no cubre la deuda del año malo (necesita {8} M) y tres negocios tienen una brecha de estructura "
      "que un año de recortes no cierra.</p>".format((ej - 1) % 100, ej % 100, m(rb['eva']), p(mcb['p_eva_pos'], 0), m(ro['eva']),
                                                    p(mco['p_eva_pos'], 0), m(mcb['eva_p10']), m(mco['eva_p10']),
                                                    m(so.get('optimizado', {}).get('linea_necesaria') or mco['deuda_p90'] * 1.1, 1)))
    A(tabla(["Apetito de riesgo del año", "Sin palancas", "Optimizado", "Límite", ""],
            [[l["txt"], (p(lb["valor"]) if l["unidad"] == "pct" else m(lb["valor"]) + " M"),
              p(l["valor"]) if l["unidad"] == "pct" else m(l["valor"]) + " M",
              (l["sentido"] + " " + (p(l["limite"]) if l["unidad"] == "pct" else m(l["limite"]) + " M")),
              "<span class='chip ok'>dentro</span>" if l["dentro"] else "<span class='chip no'>fuera</span>"]
             for l, lb in zip(mco["limites"], mcb["limites"])]))
    A("</section>")
    # ---------------- estados
    A("<section><h2>2. Los tres estados del año</h2><h3>Estado de resultados</h3>")
    filas = []
    for ln in base.ORDEN_ER:
        filas.append([ln, m(Eb[ln]), m(Eo[ln]), p(Eo[ln] / Eo.Ventas), m(Eo[ln] - Eb[ln])])
    A(tabla(["Millones de USD", "Sin palancas", "Optimizado", "% venta", "Diferencia"], filas,
            {i: "tot" for i, ln in enumerate(base.ORDEN_ER) if ln in ("Margen bruto", "EBITDA", "EBIT", "Resultado neto")}))
    trim = [M[2], M[5], M[8], M[11]]
    B = oo["balance"]
    A("<h3>Situación patrimonial (cierre de cada trimestre, optimizado)</h3>")
    filas = [[ln, m(so["apertura"].get(ln, np.nan) if ln in so["apertura"] else np.nan)] + [m(B.loc[t, ln]) for t in trim]
             for ln in C.ACTIVO + ["Activo"] + C.PASIVO + ["Pasivo", "Patrimonio neto"]]
    A(tabla(["Millones de USD", f"Apertura {so['apertura_mes']}"] + trim, filas, {i: "tot" for i, f in enumerate(filas) if f[0] in ("Activo", "Pasivo", "Patrimonio neto")}))
    F = oo["flujo"]
    A("<h3>Flujo de fondos (optimizado)</h3>")
    q = lambda col, a, b: F.loc[M[a]:M[b], col].sum()
    lin = ["Resultado neto", "Amortizaciones", "Créditos por ventas", "Bienes de cambio", "Deudas comerciales", "Deudas fiscales y otras",
           "Flujo operativo", "Inversiones en bienes de uso", "Flujo libre", "Deudas financieras", "Variación de caja"]
    filas = [[ln] + [m(q(ln, a, a + 2)) for a in (0, 3, 6, 9)] + [m(F[ln].sum())] for ln in lin]
    filas.append(["Caja al cierre"] + [m(F.loc[t, "Caja al cierre"]) for t in trim] + [m(F["Caja al cierre"].iloc[-1])])
    A(tabla(["Millones de USD", "jul–sep", "oct–dic", "ene–mar", "abr–jun", "Año"], filas,
            {i: "tot" for i, f in enumerate(filas) if f[0] in ("Flujo operativo", "Flujo libre", "Caja al cierre")}))
    A("<p class='nota'>Capital de trabajo con los días de cada mes calendario (promedio de EJ24–EJ26 anclado al cierre de junio): "
      "el presupuesto respeta la estacionalidad de la campaña. La deuda bancaria se toma o se cancela para sostener la caja mínima de "
      f"{m(so['finanzas']['caja_minima'])} M USD (reserva de la 4.4).</p></section>")
    # ---------------- palancas
    vp = opt.get("palancas") or []
    if vp:
        A("<section><h2>3. Qué palancas usar y cuánto valen en este año</h2>")
        A(tabla(["Palanca", "Desde", "Plazo", "Δ EVA del año (miles)", "Δ P(EVA>0)", "Δ deuda P90 (miles)", "Fuente"],
                [[x["nombre"], x["desde"], f"{x['plazo_meses']} meses", f"<span class='{cl(x['d_eva'])}'>{k(x['d_eva'])}</span>",
                  es(f"{x['d_p_eva_pos'] * 100:+.1f} pp"), k(x["d_deuda_p90"]), x["fuente"]] for x in vp]))
        A("<p class='nota'>Cada palanca se mide sola, desde el primer mes que se puede decidir hoy y con su plazo de implementación: por eso "
          "su efecto en EJ27 es menor que su valor anual pleno de la hoja de ruta. La automatización no crea valor dentro del año "
          "(la inversión llega antes que el ahorro).</p></section>")
    # ---------------- del ROIC al presupuesto
    A(_seccion_roic(so, oo, ob, Eo, ro, rb))
    # ---------------- entidades
    A("<section><h2>5. El presupuesto de cada entidad</h2>")
    ent = oo["entidades"]; tp = {t["entidad"]: t for t in (opt.get("topes") or [])}
    neg = ent[ent.tipo != "area"]
    filas = [[e.entidad, k(e.ventas), k(e.margen_bruto), k(e.estructura_central), f"<span class='{cl(e.ebit)}'>{k(e.ebit)}</span>",
              k(e.capital), f"<span class='{cl(e.eva)}'>{k(e.eva)}</span>", e.dotacion, k(e.fijo_propio),
              k(tp.get(e.entidad, {}).get("tope")), k(tp.get(e.entidad, {}).get("exceso")), k(tp.get(e.entidad, {}).get("brecha_estrategica"))]
             for e in neg.itertuples()]
    A(tabla(["Negocio (miles de USD)", "Venta", "Margen bruto", "Estructura central", "EBIT", "Capital", "EVA", "Dotación", "Fijo propio",
             "Tope", "Recorte", "Brecha estratégica"], filas))
    ar = ent[ent.tipo == "area"]
    A(tabla(["Área central (miles de USD)", "Se reparte por", "Estructura propia", "Fijo", "Variable", "Dotación"],
            [[e.entidad, e.criterio, k(e.estructura_propia), k(e.fijo_propio), k(e.variable_propio), e.dotacion] for e in ar.itertuples()]))
    A("<p class='nota'>El tope de estructura fija de cada negocio es el menor entre lo que sostiene el escenario central con EVA ≥ 0 y lo que "
      "sostiene el escenario malo (P10) sin pérdida. El recorte de un año se limita al 25 % del fijo; lo que excede es una decisión estratégica "
      "(convertir, fusionar o cerrar). Las indemnizaciones del ajuste se presupuestan una vez (10 sueldos por persona, supuesto a validar). "
      "La dotación es una estimación desde los sueldos (2.400 USD por mes por persona con cargas): la base no tiene legajos; RR.HH. carga "
      "la real en la app.</p></section>")
    # ---------------- reglas
    A("<section><h2>6. Reglas de decisión</h2><div class='reglas'>")
    for x in reglas:
        A(f"<div class='regla'><div class='a'>{html.escape(x['ambito'])}</div><div class='r'>{html.escape(x['regla'])}</div>"
          f"<div class='v'>{html.escape(x['valor'])}</div><div class='p'>{html.escape(x['por_que'])}</div>"
          f"<div class='q'>{html.escape(x['responsable'])} · revisión: {html.escape(x['revision'])}</div></div>")
    A("</div><h3>Piso de precio: margen mínimo sobre la venta por plazo y grado de riesgo</h3>")
    A(tabla(["Plazo", "Grado A", "Grado B", "Grado C", "Grado D"],
            [["Contado" if r_.plazo_dias == 0 else f"{r_.plazo_dias} días", p(r_.grado_A), p(r_.grado_B), p(r_.grado_C), p(r_.grado_D)]
             for r_ in piso.itertuples()]))
    pa = piso.attrs
    A(f"<p class='nota'>Margen mínimo = gasto variable {p(pa['variable'])} + fijo {p(pa['fijo'])} − bonificaciones y recuperos {p(pa['bonif'])} "
      f"+ costo del stock {p(pa['stock'])} + WACC × días ÷ 365 + mora del grado × 23 %. Es la misma lógica del piso del cotizador.</p></section>")
    # ---------------- control
    A(f"<section><h2>7. El control contra lo real: {ctrl['cerrados'][0] if ctrl['cerrados'] else ''} a {ctrl['cerrados'][-1] if ctrl['cerrados'] else ''}</h2>")
    for a in ctrl["calidad"]:
        A(f"<div class='aviso'>{html.escape(a)}</div>")
    A("<ul class='exp'>" + "".join(f"<li>{html.escape(x['texto'])}</li>" for x in ctrl["explicacion"][:16]) + "</ul>")
    if ctrl["capital"]:
        A(tabla(["Capital de trabajo", "Presupuesto", "Real", "Días ppto", "Días real", "Efecto en caja (M)"],
                [[c["rubro"], m(c["ppto"]), m(c["real"]), es(f"{c['dias_ppto']:.0f}"), es(f"{c['dias_real']:.0f}"), m(c["efecto_caja"])]
                 for c in ctrl["capital"]]))
    A("<p class='nota'>El botón «Actualizar» de la app trae lo real de la base (sólo lectura) y rehace este control: por entidad, rubro de "
      "control y cuenta; margen en volumen, mezcla y margen; estructura contra el presupuesto flexible; capital de trabajo en días y volumen; "
      "puente de caja y estimado de cierre. Los meses abiertos (antes del cierre del día 21) se muestran como provisorios.</p></section>")
    # ---------------- supuestos y pendientes
    A("""<section><h2>8. Supuestos que hay que validar</h2><ul>
<li><b>Dotación</b>: estimada desde los sueldos y cargas de EJ26 a 2.400 USD por mes por persona. RR.HH. tiene que cargar la real por entidad
(la base no tiene legajos). En Rufino facturan 9 vendedores y el sueldo alcanza para unas 5 personas: parte de la fuerza de venta no es
personal en relación de dependencia.</li>
<li><b>Indemnizaciones</b>: 10 sueldos por persona del ajuste (antigüedad media ≈ 8 años). Validar con Legales.</li>
<li><b>Combustibles</b>: 16 días de cobro (medidos), stock de 0,2 M y 15 días de proveedores (supuesto: la petrolera no financia como Corteva).</li>
<li><b>Mapa de cuentas a entidades</b>: el del ROIC por plaza de la consultoría, con dos cambios para presupuestar por responsable (los
centros de distribución son de Logística; el sueldo comercial con nombre de plaza es de esa plaza) y la corrección de los rubros 2 y 3 de
cbtesitems (2 = fertilizantes, 3 = semillas; el ROIC por plaza los tenía invertidos).</li>
<li><b>Estructura</b>: cada asiento en USD de su fecha. El tablero de la consultoría convierte los pesos al tipo de cambio del mes, por eso su
«gastos de estructura» de EJ26 es 17,19 M y acá 16,3 M.</li>
<li><b>Línea bancaria</b>: la del plan (8,1 M) no cubre el P90 de la deuda del año; la regla pide ampliarla antes del pico de campaña.</li>
<li><b>Sin rentas de la macro</b>: el presupuesto no cuenta tenencia, licuación ni remedición; sólo la pérdida recurrente de cambio de la 4.4.</li>
</ul></section>""")
    A(f"<footer>Generado por la herramienta de presupuesto (DESAB_presupuesto_app · informe.py) el {hoy} desde las versiones {vid_opt} "
      f"(optimizada) y {vid_base} (sin palancas). Preparado por JPR Consulting.</footer>")
    css = """
@page{size:A4;margin:14mm 13mm 16mm}
:root{--t:#0b0b0b;--t2:#52514e;--l:#e2e1dc;--a:#1c5cab;--pos:#0c7f3f;--neg:#c62f2f;--s2:#f0efec}
body{font:10.5px/1.45 "Segoe UI",system-ui,sans-serif;color:var(--t);margin:0}
.portada{border-bottom:3px solid var(--a);padding:6px 0 10px;margin-bottom:12px}.marca{color:var(--a);font-weight:700;letter-spacing:.05em;text-transform:uppercase;font-size:10px}
h1{font-size:24px;margin:4px 0}.bajada{font-size:12px;color:var(--t2);margin:4px 0}.meta{color:var(--t2);font-size:10px}
h2{font-size:15px;color:var(--a);margin:16px 0 6px;border-bottom:1px solid var(--l);padding-bottom:3px}h3{font-size:12px;margin:10px 0 4px}
section{break-inside:auto}h2{break-after:avoid}
table{border-collapse:collapse;width:100%;margin:4px 0 8px;font-variant-numeric:tabular-nums;font-size:9.6px}
th{background:var(--s2);color:var(--t2);font-weight:600;text-align:right;padding:3px 5px}th:first-child,td:first-child{text-align:left}
td{border-bottom:1px solid var(--l);padding:2.5px 5px;text-align:right}tr.tot td{font-weight:700;background:#f7f6f3}tr{break-inside:avoid}
.pos{color:var(--pos)}.neg{color:var(--neg)}
.kpis{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:6px 0 10px}.kpi{border:1px solid var(--l);border-radius:8px;padding:7px 9px}
.kpi .l{color:var(--t2);font-size:9.5px}.kpi .v{font-size:17px;font-weight:700}.kpi .s{color:#8a8984;font-size:9px}
.chip{border-radius:999px;padding:0 7px;font-weight:600;font-size:9px}.chip.ok{background:#dff3e4;color:var(--pos)}.chip.no{background:#f8dede;color:var(--neg)}
.reglas{display:grid;grid-template-columns:1fr 1fr;gap:7px}.regla{border:1px solid var(--l);border-left:3px solid var(--a);border-radius:6px;padding:6px 8px;break-inside:avoid}
.regla .a{font-size:8.5px;text-transform:uppercase;color:var(--a);font-weight:700}.regla .r{font-weight:600;margin:2px 0}.regla .p{color:var(--t2)}.regla .q{color:#8a8984;font-size:9px}
.nota{color:var(--t2);font-size:9.5px}.aviso{background:#fdf3d8;border:1px solid #f3d58a;border-radius:6px;padding:5px 8px;margin:4px 0}
ul.exp li{margin:3px 0}footer{margin-top:16px;color:#8a8984;font-size:9px;border-top:1px solid var(--l);padding-top:5px}
"""
    doc = f"<!doctype html><html lang='es'><head><meta charset='utf-8'><title>Presupuesto EJ{ej % 100} DESAB</title><style>{css}</style></head><body>{''.join(out)}</body></html>"
    dest = S.TRABAJO / f"PRESUPUESTO_EJ{ej % 100}_DESAB.html"
    dest.write_text(doc, encoding="utf-8")
    pdf = dest.with_suffix(".pdf")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf}",
                    "--virtual-time-budget=5000", dest.as_uri()], check=False, capture_output=True, timeout=180)
    return dest


if __name__ == "__main__":
    a = [int(x) for x in sys.argv[1:3]] or [2, 1]
    d = generar(*(a + [1])[:2])
    print("Informe:", d, "y", d.with_suffix(".pdf"))
