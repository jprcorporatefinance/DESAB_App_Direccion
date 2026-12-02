"""Prueba con DESAB: el grafo tiene que reproducir el Ku y el Ke de la app y mostrar cuánto cambia con la ruta de Damodaran.

    python -m grafo_conocimiento.desab        (desde DESAB_plataforma)

Lee valuacion/datos/valor_solvencia.json (tasas.mercado, tasas.efectivo, tasas.comparables.damodaran.argentina, altman, calidad).
Escribe salidas/desab_costo_capital.json y .md. No toca la app.
"""
from __future__ import annotations

import json
import pathlib
import sys
from datetime import datetime

if __package__ in (None, ""):
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
    __package__ = "grafo_conocimiento"

from .motor import AQUI, Grafo  # noqa: E402

RAIZ = AQUI.parent
F_VS = RAIZ / "valuacion" / "datos" / "valor_solvencia.json"
SAL = AQUI / "salidas"
TOL = 5e-7       # la app guarda las tasas con seis decimales


def datos_desab():
    vs = json.loads(F_VS.read_text(encoding="utf-8"))
    m = vs["tasas"]["mercado"]
    dam = vs["tasas"]["comparables"]["damodaran"]["argentina"]["julio_2026"]
    ej26 = next(a for a in vs["altman"]["anual"] if a["ej"] == 2026)
    cal26 = next(a for a in vs["calidad"]["anual"] if a["ej"] == 2026)
    E = 12.93
    datos = {"rf": m["rf"]["valor"], "erp": m["erp"]["valor"], "embi": m["embi"]["valor"], "r2": m["r2"]["valor"], "beta_pais": m["beta_pais"]["valor"],
             "beta_u": m["beta_u"]["valor"], "tam": m["tamano"]["valor"], "ili": m["iliquidez"]["valor"], "dlom": 0.0, "T": vs["t"], "de": m["de"]["valor"],
             "E": E, "D": E * m["de"]["valor"], "kd": m["kd"]["valor"], "spread_pais": dam["spread_default"], "mult_vol": dam["multiplicador_vol"], "lam": 1.0,
             "ebit": ej26["ebit"], "intereses": cal26["intereses"], "tabla_rating": "chicas_2000", "pi_us": 0.0215, "cero": 0.0,
             "wacc_efectivo": vs["tasas"]["efectivo"]["wacc"]["valor"]}
    fuentes = {k: m[k2]["fuente"] for k, k2 in [("rf", "rf"), ("erp", "erp"), ("embi", "embi"), ("r2", "r2"), ("beta_pais", "beta_pais"), ("beta_u", "beta_u"),
                                                 ("tam", "tamano"), ("ili", "iliquidez"), ("de", "de"), ("kd", "kd")]}
    fuentes |= {"T": "valor_solvencia.json · t", "E": "patrimonio fuente EJ26 12,93 M USD (tasas.mercado.de); D = E × D/E",
                "D": "bancos EJ26 = E × D/E (5,56 M USD)", "spread_pais": f"Damodaran ctryprem julio 2026 ({dam['url']}), Argentina {dam['rating_moodys']}",
                "mult_vol": "Damodaran ctryprem julio 2026: σ acciones / σ bono", "lam": "λ = 1: todas las empresas igual de expuestas (Damodaran, primera vía); DESAB vende todo en el país",
                "ebit": "EBIT informado EJ26 (valor_solvencia.json · altman.anual)", "intereses": "intereses EJ26 (valor_solvencia.json · calidad.anual)",
                "tabla_rating": "tabla de empresas chicas (Damodaran ACF p. 196)", "pi_us": "break-even a 10 años 2,15 % (FRED T10YIE, 20/11/2026; tasas.mercado.ku_real)",
                "wacc_efectivo": vs["tasas"]["efectivo"]["wacc"]["fuente"], "dlom": "regla JPR: sin DLOM aparte"}
    app = {"ku": m["ku"]["valor"], "ke": m["ke"]["valor"], "beta_l": m["beta_l"]["valor"], "wacc": m["wacc_bancos"]["valor"], "ku_real": m["ku_real"]["valor"]}
    return datos, fuentes, app, vs


def correr():
    datos, fuentes, app, vs = datos_desab()
    g = Grafo()
    avisos = g.cargar(datos, fuentes)
    g.calcular()
    v = dict(g.valor)
    repro = [{"nodo": k, "app": app[k], "grafo": v[k], "diferencia": v[k] - app[k], "ok": abs(v[k] - app[k]) <= TOL} for k in app]

    # variantes del riesgo país
    var = []
    def fila(nombre, ku, ke, wacc, nota):
        var.append({"variante": nombre, "ku": ku, "ke": ke, "wacc": wacc, "dku_pp": None if ku is None else (ku - v["ku"]) * 100, "dke_pp": (ke - v["ke"]) * 100, "nota": nota})
    fila("JPR · Pereiro (1 − R²) + tamaño 3 pp + iliquidez 2 pp", v["ku_pereiro"], v["ke_pereiro"], v["wacc"], "regla de elección: es la oficial de la app")
    fila("Pereiro sin primas", v["ku_pereiro_base"], v["ke_pereiro_base"], None, "sólo el CAPM híbrido ajustado")
    g2 = Grafo(); g2.cargar(datos); g2.calcular(); g2.elegir("JPR.riesgo_pais", "riesgo_pais.damodaran")
    fila("Damodaran λ = 1 + las mismas primas", g2.valor["ku"], g2.valor["ke"], g2.valor["wacc"], "cambia sólo la ruta del riesgo país")
    fila("Damodaran puro: λ = 1, sin primas", v["ku_damodaran_base"], v["ke_damodaran_base"], v["wacc_damodaran"], "Damodaran no admite la prima de tamaño; la iliquidez la llevaría a un DLOM en el valor (no calculado)")
    fila("Damodaran λ = β (riesgo país proporcional a la beta), sin primas", None, v["ke_damodaran_beta"], None, "segunda vía del libro")
    g3 = Grafo(); g3.cargar(datos | {"spread_pais": datos["embi"]}); g3.calcular()
    fila("Damodaran puro con el EMBI como spread (648 pb × 1,55)", g3.valor["ku_damodaran_base"], g3.valor["ke_damodaran_base"], g3.valor["wacc_damodaran"], "mismo spread que usa Pereiro")
    for f in var:
        if f["ku"] is None:
            f["dku_pp"] = None

    # descomposición: de dónde sale la diferencia entre las rutas (sin primas)
    pais_p = v["embi"] + v["beta_pais"] * v["beta_u"] * v["erp"] * (1 - v["r2"]) - v["beta_u"] * v["erp"]
    pais_d = v["lam"] * v["crp_damodaran"]
    puente = {"rf": v["rf"], "beta_u_por_erp": v["beta_u"] * v["erp"], "pereiro_riesgo_pais_neto": pais_p, "damodaran_riesgo_pais": pais_d,
              "texto": (f"Ku sin primas = Rf {v['rf']*100:.2f} % + βu·ERP {v['beta_u']*v['erp']*100:.2f} % + riesgo país. Pereiro carga EMBI {v['embi']*100:.2f} % "
                        f"y corrige la prima por βpaís·(1 − R²) − 1 = {(v['beta_pais']*(1-v['r2'])-1)*100:+.1f} %: neto {pais_p*100:.2f} %. Damodaran carga "
                        f"λ·spread·σ/σ = 1 × {v['spread_pais']*100:.2f} % × {v['mult_vol']:.3f} = {pais_d*100:.2f} %. Diferencia {(pais_d-pais_p)*100:+.2f} pp.").replace(".", ",").replace(", Pereiro", ". Pereiro").replace(", Damodaran", ". Damodaran").replace(", Diferencia", ". Diferencia").replace("pp,", "pp.")}

    # recálculo incremental: el EMBI diario del 20/11 (1.070 pb, sin confirmar en otra fuente)
    g4 = Grafo(); g4.cargar(datos); g4.calcular()
    salto = g4.fijar("embi", 0.107)
    salto_txt = {"dato": "embi 0,0648 → 0,107 (dato diario del 20/11/2026, Ámbito; la app lo deja como sensibilidad)",
                 "recalculados": salto["recalculados"], "no_tocados": [n for n in g4.orden if n in g4.apl and n not in salto["recalculados"]],
                 "cambios": salto["cambios"], "violadas": [r for r in salto["restricciones"] if r["viola"]]}

    sens = {"ku": g.sensibilidad("ku"), "ke": g.sensibilidad("ke"), "ku_damodaran_base": g.sensibilidad("ku_damodaran_base")}
    simb = {n: str(g.simbolica(n)) for n in ("ku", "ke", "ku_damodaran_base", "wacc")}
    return {"generado": datetime.now().isoformat(timespec="seconds"), "datos": datos, "fuentes": fuentes, "avisos_magnitud": avisos,
            "valores": {k: g.valor[k] for k in g.orden}, "extra": {k: x for k, x in g.extra.items() if x}, "reproduccion": repro, "variantes": var, "puente": puente,
            "restricciones": g.restricciones(), "traza_ku": g.traza("ku"), "traza_wacc": g.traza("wacc"), "recalculo_embi": salto_txt,
            "sensibilidad": sens, "simbolica": simb, "regla": g.reglas["JPR.riesgo_pais"], "orden": g.orden}


def p(x, d=2):
    return "—" if x is None else f"{x*100:.{d}f} %".replace(".", ",")


def escribir(R):
    SAL.mkdir(exist_ok=True)
    (SAL / "desab_costo_capital.json").write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    v = R["valores"]
    L = ["# DESAB · costo de capital desde el grafo", "", f"Generado {R['generado']} por `desab.py` con `valuacion/datos/valor_solvencia.json`.", "",
         "## ¿Reproduce la app?", "", "| Nodo | App | Grafo | Diferencia | OK |", "|---|---|---|---|---|"]
    for r in R["reproduccion"]:
        L.append(f"| {r['nodo']} | {r['app']:.6f} | {r['grafo']:.6f} | {r['diferencia']:+.1e} | {'sí' if r['ok'] else 'NO'} |")
    L += ["", f"Regla de elección aplicada: **{R['regla']['texto']}** ({R['regla']['fuente']}).", "",
          "## Las dos variantes del riesgo país", "", "| Variante | Ku | Δ Ku | Ke | Δ Ke | WACC | Nota |", "|---|---|---|---|---|---|---|"]
    for f in R["variantes"]:
        dk = "—" if f["dku_pp"] is None else f"{f['dku_pp']:+.2f} pp".replace(".", ",")
        L.append(f"| {f['variante']} | {p(f['ku'])} | {dk} | {p(f['ke'])} | {f['dke_pp']:+.2f} pp | {p(f['wacc'])} | {f['nota']} |".replace(f"{f['dke_pp']:+.2f}", f"{f['dke_pp']:+.2f}".replace(".", ",")))
    L += ["", "**De dónde sale la diferencia.** " + R["puente"]["texto"], "",
          "## Restricciones", "", "| Restricción | Tipo | ¿Se viola? | Mensaje |", "|---|---|---|---|"]
    for r in R["restricciones"]:
        L.append(f"| {r['nombre']} | {r['tipo']} | {'sí' if r['viola'] else 'no'} | {r['mensaje']} |")
    e = R["extra"].get("spread_firma", {})
    L += ["", f"Rating sintético: cobertura EBIT/intereses EJ26 = {v['icr']:.2f}".replace(".", ",") + f" → {e.get('rating')} (tabla {e.get('tabla')}), spread {p(v['spread_firma'])}; "
          f"Kd sintético = Rf + spread país + spread firma = {p(v['kd_sintetico'])} contra el observado {p(R['datos']['kd'])}.", "",
          "## Recálculo incremental", "", f"{R['recalculo_embi']['dato']}.", "",
          f"Recalculados ({len(R['recalculo_embi']['recalculados'])}): {', '.join(R['recalculo_embi']['recalculados'])}.", "",
          f"Sin tocar ({len(R['recalculo_embi']['no_tocados'])}): {', '.join(R['recalculo_embi']['no_tocados'])}.", ""]
    for n in ("ku", "ke", "wacc", "ku_damodaran"):
        c = R["recalculo_embi"]["cambios"].get(n)
        if c:
            L.append(f"- {n}: {p(c['antes'])} → {p(c['despues'])}")
    L += ["", "## Sensibilidad (derivada simbólica de SymPy, en los valores de DESAB)", "", "| Dato | ∂Ku/∂dato | ∂Ke/∂dato | ∂Ku Damodaran/∂dato |", "|---|---|---|---|"]
    claves = sorted(set(R["sensibilidad"]["ku"]) | set(R["sensibilidad"]["ke"]) | set(R["sensibilidad"]["ku_damodaran_base"]))
    for k in claves:
        L.append(f"| {k} | {R['sensibilidad']['ku'].get(k, 0):+.4f} | {R['sensibilidad']['ke'].get(k, 0):+.4f} | {R['sensibilidad']['ku_damodaran_base'].get(k, 0):+.4f} |")
    L += ["", "## Expresiones compuestas", ""] + [f"- `{n} = {s}`" for n, s in R["simbolica"].items()]
    L += ["", "## Traza del Ku", ""]
    for t in R["traza_ku"]:
        if "eleccion" in t:
            L.append(f"- **{t['nodo']}** = {t['de']} por la regla {t['eleccion']} → {p(t['valor'], 4)}")
        else:
            ent = ", ".join(f"{k}={x['valor']:.6g}" for k, x in t["entradas"].items())
            cit = "; ".join(f"DOC {c['doc']} p. {c['pag']}" if "doc" in c else c.get("fuente", "") for c in t["cita"])
            L.append(f"- **{t['nodo']}** = `{t['expresion']}` ({t['autor']}) con {ent} → {t['valor']:.6f} · {cit}")
    (SAL / "desab_costo_capital.md").write_text("\n".join(L) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ solvencia: Altman y Merton, unidos al costo de capital
def datos_solvencia():
    datos, fuentes, _, vs = datos_desab()
    a = next(x for x in vs["altman"]["anual"] if x["ej"] == 2026)
    # «bu» del grafo = activo no corriente completo (1.2), para que X1 = (PN − bu)/TA sea el capital de trabajo de altman.py
    d = datos | {"ta": a["TA"], "pn": a["PN"], "bu": a.get("no_corriente", a["BU"]), "pasivo": a["pasivo"], "ebit": a["ebit"], "ebit_rep": a["ebit_repetible"],
                 "sigma": 0.245, "r_merton": 0.042, "plazo": 1.0, "uno": 1.0, "cinco": 5.0}
    fuentes = fuentes | {k: "valor_solvencia.json · altman.anual EJ26 (balance a jun-26 en USD; EBIT del ejercicio)" for k in ("ta", "pn", "bu", "pasivo", "ebit")}
    fuentes["bu"] = "valor_solvencia.json · altman.anual EJ26 · no_corriente (cuentas 1.2; altman.py v1.0)"
    fuentes |= {"ebit_rep": "EBIT repetible EJ26 (sin tenencia, remedición, intereses en pesos ni licuación)", "sigma": vs["altman"]["merton"]["sigma_fuente"],
                "r_merton": "valor_solvencia.py · merton(r=0,042)", "plazo": "T = 1 año: todo el pasivo vence en el año (valor_solvencia.json · altman.merton.formula)"}
    app = {"x1": a["x1"], "x2": a["x2"], "x3": a["x3"], "x4": a["x4"], "z2": a["z"], "z2_rep": a["z_repetible"], "bre": a["bre"], "bre_rep": a["bre_repetible"],
           "pd1_altman": a["pd1"], "pd5_altman": a["pd5"], "dd_merton": a["merton_dd"], "pd_merton": a["merton_pd"]}
    sens = vs["altman"]["merton"]["sensibilidad_ej26"]
    return d, fuentes, app, sens, vs


def correr_solvencia():
    datos, fuentes, app, sens_app, vs = datos_solvencia()
    g = Grafo(dominios=["costo_capital", "solvencia"])
    g.cargar(datos, fuentes); g.calcular()
    v = dict(g.valor)
    repro = []
    for k, x in app.items():
        y = v[k]
        ok = (x == y) if isinstance(x, str) or isinstance(y, str) else abs(y - x) <= 1e-6
        repro.append({"nodo": k, "app": x, "grafo": y, "ok": ok})
    sens = []
    for s_app in sens_app:
        gs = Grafo(dominios=["costo_capital", "solvencia"]); gs.cargar(datos | {"sigma": s_app["sigma"]}); gs.calcular()
        sens.append({"sigma": s_app["sigma"], "dd_app": s_app["dd"], "dd": gs.valor["dd_merton"], "pd_app": s_app["pd"], "pd": gs.valor["pd_merton"],
                     "spread": gs.valor["spread_merton"], "kd_merton": gs.valor["kd_merton"], "ok": abs(gs.valor["pd_merton"] - s_app["pd"]) <= 1e-6})
    gr = Grafo(dominios=["costo_capital", "solvencia"]); gr.cargar(datos | {"r_merton": datos["rf"]}); gr.calcular()
    kd = [{"via": "Observado (préstamos reales, regla JPR.kd)", "kd": v["kd"], "detalle": "6,53 % ÷ (1 − 13,5 % a tasa 0)"},
          {"via": "Rating sintético por cobertura (Damodaran)", "kd": v["kd_sintetico"], "detalle": f"cobertura {v['icr']:.2f} → {g.extra['spread_firma']['rating']}, spread {v['spread_firma']*100:.2f} % + país {v['spread_pais']*100:.2f} %"},
          {"via": "Grado de Altman (Z″ → BRE → spread de Damodaran)", "kd": v["kd_altman"], "detalle": f"Z″ {v['z2']:.2f} → {v['bre']} → {g.extra['spread_altman']['rating_damodaran']} {v['spread_altman']*100:.2f} % + país {v['spread_pais']*100:.2f} %"},
          {"via": "Merton (spread estructural)", "kd": v["kd_merton"], "detalle": f"Rf {v['rf']*100:.2f} % + spread {v['spread_merton']*100:.2f} % (DD {v['dd_merton']:.2f}, σ 24,5 %)"}]
    for k in kd:
        k["detalle"] = k["detalle"].replace(".", ",")
    salto = Grafo(dominios=["costo_capital", "solvencia"]); salto.cargar(datos); salto.calcular()
    rec = salto.fijar("ebit", datos["ebit_rep"])
    return {"generado": datetime.now().isoformat(timespec="seconds"), "datos": {k: datos[k] for k in ("ta", "pn", "bu", "pasivo", "ebit", "ebit_rep", "sigma", "r_merton", "plazo")},
            "fuentes": fuentes, "valores": {k: v[k] for k in g.orden if k in v}, "extra": {k: x for k, x in g.extra.items() if x},
            "reproduccion": repro, "sensibilidad_sigma": sens, "kd_vias": kd,
            "merton_con_rf": {"r": datos["rf"], "dd": gr.valor["dd_merton"], "pd": gr.valor["pd_merton"], "spread": gr.valor["spread_merton"], "kd": gr.valor["kd_merton"]},
            "recalculo_ebit_repetible": {"dato": f"ebit {datos['ebit']:.4f} → {datos['ebit_rep']:.4f} (el repetible)", "recalculados": rec["recalculados"],
                                         "cambios": {k: c for k, c in rec["cambios"].items()}},
            "restricciones": g.restricciones(),
            "traza_pd_merton": g.traza("pd_merton"), "traza_pd_altman": g.traza("pd5_altman"), "traza_kd_merton": g.traza("kd_merton"),
            "simbolica": {"dd_merton": str(g.simbolica("dd_merton")), "pd_merton": str(g.simbolica("pd_merton")), "z2": str(g.simbolica("z2"))},
            "sensibilidad": {"z2": g.sensibilidad("z2"), "pd_merton": g.sensibilidad("pd_merton")}}


def escribir_solvencia(R):
    SAL.mkdir(exist_ok=True)
    (SAL / "desab_solvencia.json").write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    v = R["valores"]
    f4 = lambda x: x if isinstance(x, str) else f"{x:.6f}"  # noqa: E731
    L = ["# DESAB · solvencia desde el grafo (Altman y Merton)", "", f"Generado {R['generado']} por `desab.py` con `valuacion/datos/valor_solvencia.json` (EJ26).", "",
         "## ¿Reproduce la app?", "", "| Nodo | App | Grafo | OK |", "|---|---|---|---|"]
    L += [f"| {r['nodo']} | {f4(r['app'])} | {f4(r['grafo'])} | {'sí' if r['ok'] else 'NO'} |" for r in R["reproduccion"]]
    L += ["", "Sensibilidad a σ (la de la app):", "", "| σ | DD app | DD grafo | PD app | PD grafo | spread | Kd Merton |", "|---|---|---|---|---|---|---|"]
    L += [f"| {s['sigma']:.3f} | {s['dd_app']:.4f} | {s['dd']:.4f} | {p(s['pd_app'])} | {p(s['pd'])} | {p(s['spread'])} | {p(s['kd_merton'])} |" for s in R["sensibilidad_sigma"]]
    L += ["", "## Cuatro vías para el Kd", "", "| Vía | Kd | Detalle |", "|---|---|---|"] + [f"| {k['via']} | {p(k['kd'])} | {k['detalle']} |" for k in R["kd_vias"]]
    m = R["merton_con_rf"]
    L += ["", f"Merton con el Rf del costo de capital ({p(m['r'])}) en vez del 4,20 % de la app: DD {m['dd']:.4f}, PD {p(m['pd'])}, spread {p(m['spread'])}.", "",
          "## Restricciones", "", "| Restricción | Tipo | ¿Se viola? | Mensaje |", "|---|---|---|---|"]
    L += [f"| {r['nombre']} | {r['tipo']} | {'sí' if r['viola'] else 'no'} | {r['mensaje']} |" for r in R["restricciones"]]
    c = R["recalculo_ebit_repetible"]
    L += ["", "## Recálculo incremental", "", f"{c['dato']}: recalculados {len(c['recalculados'])} nodos ({', '.join(c['recalculados'])}).", ""]
    L += [f"- {k}: {f4(x['antes'])} → {f4(x['despues'])}" for k, x in c["cambios"].items()]
    L += ["", "## Expresiones compuestas", ""] + [f"- `{n} = {s}`" for n, s in R["simbolica"].items()]
    (SAL / "desab_solvencia.md").write_text("\n".join(L) + "\n", encoding="utf-8")


RAIZ_APP = AQUI.parent


def datos_valor():
    """EJ26: NOPAT y capital de rentabilidad/roic_descompuesto.json; proyección del status quo de valor_solvencia.json."""
    datos, fuentes, *_ = datos_solvencia()
    vs = json.loads((RAIZ_APP / "valuacion" / "datos" / "valor_solvencia.json").read_text(encoding="utf-8"))
    rd = json.loads((RAIZ_APP / "rentabilidad" / "roic_descompuesto.json").read_text(encoding="utf-8"))
    e = next(x for x in rd if x["ej"] == 2026)
    sq = vs["damodaran"]["proyeccion"]["status_quo"]; u = sq["filas"][-1]
    d = datos | {"nopat": e["nopat_aj"], "nopat_rep": e["nopat_rep_aj"], "ic": e["K"], "wacc_efectivo": e["wacc"],
                 "g_term": 0.02, "nop5": u["NOP"], "ronic_term": u["NOP"] / sq["filas"][-2]["K"], "n_expl": 5.0}  # RONIC = NOP/K del año anterior (el JSON guarda el ROIC con 6 decimales)
    f0 = "rentabilidad/roic_descompuesto.json · EJ26 (método costo efectivo medido 20/11)"
    fuentes = fuentes | {"nopat": f0 + " · nopat_aj", "nopat_rep": f0 + " · nopat_rep_aj (sin rentas de la macro)", "ic": f0 + " · K promedio",
                         "wacc_efectivo": f0 + " · wacc (costo efectivo)", "g_term": "valuacion/valor_solvencia.py · g_term = 0,02",
                         "nop5": "valor_solvencia.json · proyección status quo, NOPAT EJ31", "ronic_term": "valor_solvencia.json · status quo, RONIC = ROIC del último año (NOPAT EJ31 / K EJ30)",
                         "n_expl": "proyección de cinco años (EJ27–EJ31)"}
    app = {"roic": e["roic"], "roic_rep": e["roic_rep"], "eva": e["eva"], "eva_rep": e["eva_rep"], "cargo_capital": e["eva"], "vt_vp": sq["pv_tv"]}
    return d, fuentes, app, e, rd, vs


def correr_valor():
    datos, fuentes, app, e, rd, vs = datos_valor()
    doms = ["costo_capital", "solvencia", "valor"]
    g = Grafo(dominios=doms); g.cargar(datos, fuentes); g.calcular()
    v = dict(g.valor)
    repro = [{"nodo": k, "app": x, "grafo": v[k], "ok": abs(v[k] - x) <= 2e-6} for k, x in app.items()]  # 6 decimales: las entradas del JSON vienen redondeadas a 6
    # EVA por ejercicio con el mismo grafo
    hist = []
    for r in rd:
        if not r.get("K") or r.get("nopat_aj") is None:
            continue
        gh = Grafo(dominios=doms); gh.cargar(datos | {"nopat": r["nopat_aj"], "nopat_rep": r["nopat_rep_aj"], "ic": r["K"], "wacc_efectivo": r["wacc"]}); gh.calcular()
        hist.append({"ej": r["ej"], "K": r["K"], "roic": gh.valor["roic"], "roic_rep": gh.valor["roic_rep"], "wacc": r["wacc"], "eva": gh.valor["eva"], "eva_rep": gh.valor["eva_rep"],
                     "eva_app": r["eva"], "ok": abs(gh.valor["eva"] - r["eva"]) <= 1e-6, "k_negativo": r["K"] <= 0})
    # mapa de Koller: valor de continuidad / NOPAT según RONIC y g, a la tasa Ku
    ku = v["ku"]
    ronics = [round(v["ronic_term"], 4), 0.05, 0.10, round(ku, 4), 0.25, 0.35]
    gs = [0.0, 0.01, 0.02, 0.03, 0.04]
    grilla = [{"ronic": rn, "g": gg, "multiplo": (1 - gg / rn) / (ku - gg)} for rn in ronics for gg in gs]
    # recálculos
    def rec(k, x):
        gr = Grafo(dominios=doms); gr.cargar(datos, fuentes); gr.calcular(); c = gr.fijar(k, x)
        return {"dato": k, "valor": x, "recalculados": c["recalculados"], "vt_vp": gr.valor["vt_vp"], "vt": gr.valor["vt"], "reinversion": gr.valor["reinversion"]}
    rec_ronic = rec("ronic_term", ku)                    # convergencia: RONIC = Ku
    rec_ronic_20 = rec("ronic_term", 0.20)
    ge = Grafo(dominios=doms); ge.cargar(datos, fuentes); ge.calcular(); ge.elegir("JPR.tasa_valor", "tasa.wacc_efectivo")
    con_efectivo = {"vt": ge.valor["vt"], "vt_vp": ge.valor["vt_vp"]}
    return {"generado": datetime.now().isoformat(timespec="seconds"), "datos": {k: datos[k] for k in ("nopat", "nopat_rep", "ic", "wacc_efectivo", "g_term", "nop5", "ronic_term", "n_expl")},
            "fuentes": {k: fuentes.get(k) for k in ("nopat", "nopat_rep", "ic", "wacc_efectivo", "g_term", "nop5", "ronic_term")},
            "valores": {k: v[k] for k in ("roic", "roic_rep", "eva", "eva_efectivo", "eva_ku", "eva_rep", "cargo_capital", "reinversion", "nop6", "fcf_term", "vt_ku", "vt_efectivo", "vt", "vt_vp", "ku", "rf")},
            "reproduccion": repro, "historia": hist, "componentes": {"rep": e["rep"], "norep": e["norep"], "K": e["K"], "wacc": e["wacc"]},
            "grilla": {"ronic": ronics, "g": gs, "celdas": grilla, "ku": ku},
            "recalculo_ronic_ku": rec_ronic, "recalculo_ronic_20": rec_ronic_20, "valuar_con_efectivo": con_efectivo,
            "restricciones": [r for r in g.restricciones() if r["id"] in {x["id"] for x in g.fichas["restricciones"]}],
            "traza_eva": g.traza("eva"), "traza_vt": g.traza("vt_vp"),
            "simbolica": {n: str(g.simbolica(n)) for n in ("eva", "vt_vp")}}


def escribir_valor(R):
    SAL.mkdir(exist_ok=True)
    (SAL / "desab_valor.json").write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    v = R["valores"]
    L = ["# DESAB · valor y EVA desde el grafo (Koller)", "", f"Generado {R['generado']} por `desab.py` (EJ26).", "", "## ¿Reproduce la app?", "",
         "| Nodo | App | Grafo | OK |", "|---|---|---|---|"] + [f"| {r['nodo']} | {r['app']:.6f} | {r['grafo']:.6f} | {'sí' if r['ok'] else 'NO'} |" for r in R["reproduccion"]]
    L += ["", f"EVA por ejercicio con el mismo grafo: {sum(h['ok'] for h in R['historia'])} de {len(R['historia'])} iguales a la app. Los que no: {', '.join('EJ' + str(h['ej'] % 100) for h in R['historia'] if not h['ok'])}, con capital invertido negativo (la app toma EVA = NOPAT, sin cargo por capital; el grafo lo marca con la restricción «capital negativo»).", "",
          f"Valor de continuidad: {v['vt_ku']:.4f} M USD con el Ku ({p(v['ku'])}) y {v['vt_efectivo']:.4f} con el costo efectivo ({p(R['datos']['wacc_efectivo'])}). VP al Ku: {v['vt_vp']:.4f}.",
          f"Reinversión g/RONIC = {v['reinversion']:.4f}. Con RONIC = Ku el VP del valor de continuidad sería {R['recalculo_ronic_ku']['vt_vp']:.4f}; con RONIC 20 %, {R['recalculo_ronic_20']['vt_vp']:.4f}.", "",
          "## Restricciones", "", "| Restricción | ¿Se enciende? | Mensaje |", "|---|---|---|"] + [f"| {r['nombre']} | {'sí' if r['viola'] else 'no'} | {r['mensaje']} |" for r in R["restricciones"]]
    (SAL / "desab_valor.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def datos_cfroi():
    """CFROI de EJ26: activos brutos y flujo bruto de valor_solvencia.json (cfroi.hist); no depreciables = K − bienes de uso (motor_cfroi.historia)."""
    datos, fuentes, _, e, rd, vs = datos_valor()
    c = vs["cfroi"]; h = next(x for x in c["hist"] if x["ej"] == 2026)
    nda = lambda r: r["K"] - r["dias"]["bu"] * r["ventas"] / 365  # noqa: E731
    sq, so = c["casos"]["fade_holt"], next(x for x in c["sostenible"] if x["ej"] == 2026)
    d = datos | {"activos_brutos": h["A"], "flujo_bruto": h["gcf"], "no_depreciables": nda(e), "vida": float(c["vida"]), "cfroi_largo": 0.06,
                 "fade_holt": 0.10, "fade_propio": c["fade_propio"]["elimina"], "n_fade": 5.0, "pv_existentes": sq["pv_existentes"], "pv_futuras": sq["pv_futuras"],
                 "reinv_simple": so["P"], "retiros": so["R"], "de_madden": so["DE"]}
    f0 = "valor_solvencia.json · cfroi"
    fuentes = fuentes | {"activos_brutos": f0 + ".hist EJ26 (A: planta en USD corrientes + leasing + no depreciables)", "flujo_bruto": f0 + ".hist EJ26 (gcf)",
                         "no_depreciables": "rentabilidad/roic_descompuesto.json EJ26: K − bienes de uso (días × ventas / 365)", "vida": f0 + ".vida (promedio de vidas observadas)",
                         "cfroi_largo": "HOLT: 6 % real (Madden p. 193)", "fade_holt": "HOLT: 10 % por año (Madden p. 193)", "fade_propio": f0 + ".fade_propio (regresión EJ13–EJ26)",
                         "n_fade": "cinco años", "pv_existentes": f0 + ".casos.fade_holt", "pv_futuras": f0 + ".casos.fade_holt",
                         "reinv_simple": f0 + ".sostenible EJ26 (P)", "retiros": f0 + ".sostenible EJ26 (R)", "de_madden": f0 + ".sostenible EJ26 (D/E)"}
    app = {"cfroi": h["cfroi"], "pct_future": sq["pct_future"], "valor_madden": sq["firma"] - 6.5, "deuda_sostenible": so["dD"], "g_sostenible": so["g"]}
    return d, fuentes, app, c, rd


def correr_cfroi():
    datos, fuentes, app, c, rd = datos_cfroi()
    doms = ["costo_capital", "solvencia", "valor", "cfroi"]
    g = Grafo(dominios=doms); g.cargar(datos, fuentes); g.calcular()
    v = dict(g.valor)
    repro = [{"nodo": k, "app": x, "grafo": v[k], "ok": abs(v[k] - x) <= 2e-6} for k, x in app.items()]
    nda = {r["ej"]: r["K"] - r["dias"]["bu"] * r["ventas"] / 365 for r in rd}
    hist = []
    for h in c["hist"]:
        gh = Grafo(dominios=doms); gh.cargar(datos | {"activos_brutos": h["A"], "flujo_bruto": h["gcf"], "no_depreciables": nda[h["ej"]]}); gh.calcular()
        ta = next((t["tasa_real"] for t in c["tasa_real_anual"] if t["ej"] == h["ej"]), None)
        hist.append({"ej": h["ej"], "A": h["A"], "gcf": h["gcf"], "nda": nda[h["ej"]], "cfroi": gh.valor["cfroi"], "cfroi_app": h["cfroi"], "tasa_real": ta,
                     "valor_creado": h["A"] * (gh.valor["cfroi"] - ta) if ta is not None else None, "valor_creado_app": h["valor_creado"],
                     "ok": abs(gh.valor["cfroi"] - h["cfroi"]) <= 1e-6})
    fade = []
    for n in range(0, 16):
        gf = Grafo(dominios=doms); gf.cargar(datos | {"n_fade": float(n)}); gf.calcular()
        fade.append({"t": n, "holt": gf.valor["cfroi_fade_holt"], "propio": gf.valor["cfroi_fade_propio"]})
    return {"generado": datetime.now().isoformat(timespec="seconds"),
            "datos": {k: datos[k] for k in ("activos_brutos", "flujo_bruto", "no_depreciables", "vida", "cfroi_largo", "fade_holt", "fade_propio", "pv_existentes", "pv_futuras", "reinv_simple", "retiros", "de_madden")},
            "valores": {k: v[k] for k in ("cfroi", "spread_cfroi", "valor_creado", "cfroi_fade_holt", "cfroi_fade_propio", "cfroi_futuro", "valor_madden", "pct_future", "deuda_sostenible", "g_sostenible", "ku_real")},
            "reproduccion": repro, "historia": hist, "fade": fade, "fade_spread_app": c["fade_spread"], "linea": c["linea"],
            "restricciones": [r for r in g.restricciones() if r["id"] in {x["id"] for x in g.fichas["restricciones"]}],
            "traza_cfroi": g.traza("valor_creado"), "traza_pct": g.traza("pct_future")}


def escribir_cfroi(R):
    SAL.mkdir(exist_ok=True)
    (SAL / "desab_cfroi.json").write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    L = ["# DESAB · CFROI desde el grafo (Madden)", "", f"Generado {R['generado']} por `desab.py` (EJ26).", "", "| Nodo | App | Grafo | OK |", "|---|---|---|---|"]
    L += [f"| {r['nodo']} | {r['app']:.6f} | {r['grafo']:.6f} | {'sí' if r['ok'] else 'NO'} |" for r in R["reproduccion"]]
    L += ["", f"CFROI por ejercicio con el mismo grafo: {sum(h['ok'] for h in R['historia'])} de {len(R['historia'])} iguales a la app."]
    (SAL / "desab_cfroi.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def datos_deuda():
    """Donaldson: período cero y escenarios de valor_solvencia.json (donaldson). Van Frederikslust: balance EJ25–EJ26 de altman.anual."""
    datos, fuentes, *_ = datos_cfroi()
    vs = json.loads((RAIZ_APP / "valuacion" / "datos" / "valor_solvencia.json").read_text(encoding="utf-8"))
    dn = vs["donaldson"]; p0 = dn["periodo_cero"]; E = dn["escenarios"]
    esc = lambda v, c, f: next(x for x in E if x["ventas_margen"] == v and x["capital_trabajo"] == c and x["financiamiento"] == f)  # noqa: E731
    mpa, mal = esc("mpa", "mpa", "renueva"), esc("mal", "mal", "renueva")
    i_b = mpa["servicio"] / p0["deuda_bancaria"]
    a = {x["ej"]: x for x in vs["altman"]["anual"]}
    er = a[2026]["PN"] - a[2025]["PN"]
    d = datos | {"caja_0": p0["caja"], "ncf_mpa": mpa["ncf_sin_deuda"], "ncf_mal": mal["ncf_sin_deuda"], "deuda_banc": p0["deuda_bancaria"], "i_banco_d": i_b,
                 "renueva_u": 0.0, "u_techo": 1.0, "caja_min": dn["techo"]["caja_minima"], "caja_vf": p0["caja"], "ganancia_ret": er, "deuda_cp": a[2025]["pasivo"],
                 "pn_ant": a[2025]["PN"], "l_obs_s2": 0.111, "l_obs_s1": 0.944, "i_prestamo_vf": datos["kd"], "i_libre_vf": datos["rf"]}
    fd = "valor_solvencia.json · donaldson"
    fuentes = fuentes | {"caja_0": fd + ".periodo_cero (caja al 30/6/2026)", "ncf_mpa": fd + ": recesión más probable (ventas, margen y capital de trabajo en percentil 10/90)",
                         "ncf_mal": fd + ": recesión máxima adversa (el peor mes)", "deuda_banc": fd + ".periodo_cero", "i_banco_d": "tasa bancaria EJ26 (servicio / deuda)",
                         "renueva_u": "los bancos renuevan (0)", "u_techo": "techo: sin renovación (1)", "caja_min": "config.CAJA_MINIMA (2,95 M)",
                         "caja_vf": "caja al 30/6/2026 (aproximación de la caja al inicio)", "ganancia_ret": "aumento del patrimonio EJ26 (sin dividendos)",
                         "deuda_cp": "pasivo EJ25 (todo corriente)", "pn_ant": "patrimonio EJ25", "l_obs_s2": "van Frederikslust: P(z1 | quiebra) = 0,111 (el puntaje de DESAB queda sobre el corte)",
                         "l_obs_s1": "van Frederikslust: P(z1 | sana) = 0,944", "i_prestamo_vf": "Kd observado (grafo de costo de capital)", "i_libre_vf": "Rf (grafo de costo de capital)"}
    app = {"caja_recesion": mpa["cb_r"], "servicio_recesion": mpa["servicio"], "techo_deuda": esc("mpa", "mpa", "no_renueva")["techo_deuda"]}
    return d, fuentes, app, dn, esc


def correr_deuda():
    datos, fuentes, app, dn, esc = datos_deuda()
    doms = ["costo_capital", "solvencia", "valor", "cfroi", "deuda"]
    g = Grafo(dominios=doms); g.cargar(datos, fuentes); g.calcular()
    v = dict(g.valor)
    repro = [{"nodo": k, "app": x, "grafo": v[k], "ok": abs(v[k] - x) <= 2e-6} for k, x in app.items()]
    esc_g = []
    for e in dn["escenarios"]:
        ge = Grafo(dominios=doms); ge.cargar(datos | {"ncf_mpa": e["ncf_sin_deuda"], "renueva_u": 1.0 if e["financiamiento"] == "no_renueva" else 0.0}); ge.calcular()
        esc_g.append({"ventas_margen": e["ventas_margen"], "capital_trabajo": e["capital_trabajo"], "financiamiento": e["financiamiento"], "ncf": e["ncf_sin_deuda"],
                      "servicio": ge.valor["servicio_recesion"], "cb_r": ge.valor["caja_recesion"], "cb_r_app": e["cb_r"], "techo": ge.valor["techo_deuda"] if e["financiamiento"] == "no_renueva" else None,
                      "techo_app": e["techo_deuda"], "ok": abs(ge.valor["caja_recesion"] - e["cb_r"]) <= 2e-6 and (e["techo_deuda"] is None or abs(ge.valor["techo_deuda"] - e["techo_deuda"]) <= 2e-6)})
    # sensibilidad del a priori: qué PD a posteriori y qué decisión según la PD de partida
    sens = []
    for p in (0.0031, 0.0091, 0.0285, 0.0809, 0.185188):
        gs = Grafo(dominios=doms); gs.cargar(datos); gs.calcular()
        post = p * datos["l_obs_s2"] / (p * datos["l_obs_s2"] + (1 - p) * datos["l_obs_s1"])
        crit = (1 - p) / p * gs.valor["razon_perdidas"]
        sens.append({"a_priori": p, "posterior": post, "critico": crit, "lr": gs.valor["lr_vf"], "presta": gs.valor["lr_vf"] < crit})
    return {"generado": datetime.now().isoformat(timespec="seconds"),
            "datos": {k: datos[k] for k in ("caja_0", "ncf_mpa", "ncf_mal", "deuda_banc", "i_banco_d", "caja_min", "caja_vf", "ganancia_ret", "deuda_cp", "pn_ant", "l_obs_s2", "l_obs_s1", "i_prestamo_vf", "i_libre_vf")},
            "valores": {k: v[k] for k in ("ncf_recesion", "servicio_recesion", "caja_recesion", "techo_deuda", "x1_vf", "x2_vf", "y_vf", "pd1_altman", "pd_posterior", "lr_vf", "razon_perdidas", "critico_vf")},
            "reproduccion": repro, "escenarios": esc_g, "sensibilidad_a_priori": sens, "techo_app": dn["techo"],
            "componentes_mpa": {k: esc("mpa", "mpa", "renueva")[k] for k in ("ventas", "margen", "nopat", "d_capital_trabajo", "capex")},
            "restricciones": [r for r in g.restricciones() if r["id"] in {x["id"] for x in g.fichas["restricciones"]}],
            "traza_caja": g.traza("caja_recesion"), "traza_post": g.traza("critico_vf")}


def escribir_deuda(R):
    SAL.mkdir(exist_ok=True)
    (SAL / "desab_deuda.json").write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    L = ["# DESAB · capacidad de deuda desde el grafo (Donaldson y van Frederikslust)", "", f"Generado {R['generado']}.", "", "| Nodo | App | Grafo | OK |", "|---|---|---|---|"]
    L += [f"| {r['nodo']} | {r['app']:.6f} | {r['grafo']:.6f} | {'sí' if r['ok'] else 'NO'} |" for r in R["reproduccion"]]
    L += ["", f"Escenarios de recesión con el mismo grafo: {sum(e['ok'] for e in R['escenarios'])} de {len(R['escenarios'])} iguales a la app."]
    (SAL / "desab_deuda.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def datos_resto():
    """Beneish (EJ26 contra EJ25) y Asquith-Weiss. Fuentes: serie.json (ventas y costo 12 m a junio, días), roic_descompuesto.json (gasto de estructura),
    valuacion/base.py (amortizaciones en USD), altman.anual (activo, pasivo, bienes de uso), calidad.anual (devengados = ΔK) y donaldson.periodo_cero."""
    datos, fuentes, *_ = datos_deuda()
    if str(RAIZ_APP) not in sys.path:
        sys.path.insert(0, str(RAIZ_APP))
    from valuacion import base as _B
    vs = json.loads((RAIZ_APP / "valuacion" / "datos" / "valor_solvencia.json").read_text(encoding="utf-8"))
    se = json.loads((RAIZ_APP / "pentagono" / "datos" / "serie.json").read_text(encoding="utf-8"))
    rd = {r["ej"]: r for r in json.loads((RAIZ_APP / "rentabilidad" / "roic_descompuesto.json").read_text(encoding="utf-8"))}
    jun = {m["ym"]: m for m in se["meses"]}
    m1, m0 = jun["2026-06"], jun["2025-06"]
    a = {x["ej"]: x for x in vs["altman"]["anual"]}
    q = {x["ej"]: x for x in vs["calidad"]["anual"]}
    am = _B.SEMILLA["amort_usd"]
    est = lambda e: -rd[e]["rep"]["Estructura (TC real de EJ26)"] * rd[e]["K"]  # noqa: E731
    p0 = vs["donaldson"]["periodo_cero"]
    d = datos | {"dcobro_1": rd[2026]["dias"]["cobro"], "dcobro_0": rd[2025]["dias"]["cobro"], "ventas_1": m1["ventas"], "ventas_0": m0["ventas"], "cmv_1": m1["cmv"], "cmv_0": m0["cmv"],
                 "aqi": 1.0, "sga_1": est(2026), "sga_0": est(2025), "ventas_m1": rd[2026]["ventas"], "ventas_m0": rd[2025]["ventas"],
                 "dep_1": am[2026], "dep_0": am[2025], "depbu_1": am[2026] + a[2026]["BU"], "depbu_0": am[2025] + a[2025]["BU"],
                 "pasivo_1": a[2026]["pasivo"], "pasivo_0": a[2025]["pasivo"], "activo_1": a[2026]["TA"], "activo_0": a[2025]["TA"], "devengado_1": q[2026]["dK"],
                 "dinv_aw": m1["d_inv"], "dcob_aw": m1["d_cobro"], "dpag_aw": m1["d_prov"], "payout_aw": 0.0, "g_ventas_aw": rd[2026]["ventas"] / rd[2025]["ventas"] - 1,
                 "intereses_aw": datos["intereses"], "ventas_12m": p0["ventas_12m"], "costo_12m": p0["costo_ventas_12m"], "dcob_p0": p0["dias"]["cobro"], "dinv_p0": p0["dias"]["inventario"],
                 "bu_aw": a[2026]["BU"], "pasivo_aw": a[2026]["pasivo"]}
    fuentes = fuentes | {"dcobro_1": "roic_descompuesto.json · días de cobro EJ26", "dcobro_0": "roic_descompuesto.json · días de cobro EJ25",
                         "ventas_1": "serie.json · ventas 12 m a jun-26", "ventas_0": "serie.json · ventas 12 m a jun-25", "cmv_1": "serie.json · costo 12 m a jun-26", "cmv_0": "serie.json · costo 12 m a jun-25",
                         "aqi": "Beneish p. 6: denominador 0 → AQI = 1 (todo el activo de DESAB es corriente o bienes de uso)", "sga_1": "roic_descompuesto.json · estructura EJ26 × K",
                         "sga_0": "roic_descompuesto.json · estructura EJ25 × K", "dep_1": "valuacion/base.py · amort_usd EJ26", "dep_0": "valuacion/base.py · amort_usd EJ25",
                         "pasivo_1": "altman.anual EJ26", "pasivo_0": "altman.anual EJ25", "activo_1": "altman.anual EJ26", "activo_0": "altman.anual EJ25",
                         "devengado_1": "calidad.anual EJ26: devengados = NOPAT − flujo operativo = ΔK (aproxima el TATA de Beneish)",
                         "dinv_aw": "serie.json · días de inventario jun-26", "dcob_aw": "serie.json · días de cobro jun-26", "dpag_aw": "serie.json · días de proveedores jun-26",
                         "payout_aw": "sin dividendos relevados (app)", "g_ventas_aw": "crecimiento de ventas EJ26", "intereses_aw": "intereses EJ26 (grafo de costo de capital)",
                         "ventas_12m": "donaldson.periodo_cero", "costo_12m": "donaldson.periodo_cero", "dcob_p0": "donaldson.periodo_cero", "dinv_p0": "donaldson.periodo_cero",
                         "bu_aw": "altman.anual EJ26", "pasivo_aw": "altman.anual EJ26"}
    app = {"ciclo_caja": m1["cce"]}
    return d, fuentes, app


def correr_resto():
    from .motor import DOMINIOS
    datos, fuentes, app = datos_resto()
    g = Grafo(dominios=list(DOMINIOS)); g.cargar(datos, fuentes); g.calcular()
    v = dict(g.valor)
    repro = [{"nodo": k, "app": x, "grafo": v[k], "ok": abs(v[k] - x) <= 2e-6} for k, x in app.items()]
    coef = {"dsri": 0.92, "gmi": 0.528, "aqi": 0.404, "sgi": 0.892, "depi": 0.115, "sgai": -0.172, "tata": 4.679, "lvgi": -0.327}
    medias = {"manipuladores": {"dsri": 1.465, "gmi": 1.193, "aqi": 1.254, "sgi": 1.607, "depi": 1.077, "sgai": 1.041, "lvgi": 1.111, "tata": 0.031},
              "no_manipuladores": {"dsri": 1.031, "gmi": 1.014, "aqi": 1.039, "sgi": 1.134, "depi": 1.001, "sgai": 1.054, "lvgi": 1.037, "tata": 0.018}}
    ids = {x["id"] for f in ("manipulacion.json", "finanzas.json") for x in json.loads((AQUI / "fichas" / f).read_text(encoding="utf-8"))["restricciones"]}
    rest = [r for r in g.restricciones() if r["id"] in ids]
    ahora = datetime.now().isoformat(timespec="seconds")
    man = {"generado": ahora, "valores": {k: v[k] for k in ("dsri", "gmi", "aqi", "sgi", "depi", "sgai", "lvgi", "tata", "m_score", "prob_manipulacion")},
           "aportes": {k: coef[k] * v[k] for k in coef}, "constante": -4.84, "coef": coef, "medias_tabla2": medias,
           "datos": {k: datos[k] for k in ("dcobro_1", "dcobro_0", "ventas_1", "ventas_0", "cmv_1", "cmv_0", "sga_1", "sga_0", "dep_1", "dep_0", "pasivo_1", "pasivo_0", "activo_1", "activo_0", "devengado_1")},
           "restricciones": [r for r in rest if r["id"] in ("m_sobre_corte", "beneish_fuera_muestra", "ventas_crecen_creditos_no")], "traza": g.traza("prob_manipulacion"), "reproduccion": []}
    se = json.loads((RAIZ_APP / "pentagono" / "datos" / "serie.json").read_text(encoding="utf-8"))
    fin = {"generado": ahora, "valores": {k: v[k] for k in ("ciclo_caja", "g_sost_aw", "cobertura_aw", "creditos_aw", "inventario_aw", "colateral_aw", "cob_colateral_banco", "cob_colateral_total", "x2_vf", "ebit")},
           "datos": {k: datos[k] for k in ("dinv_aw", "dcob_aw", "dpag_aw", "payout_aw", "g_ventas_aw", "intereses_aw", "caja_0", "deuda_banc", "bu_aw", "pasivo_aw")},
           "historia_ciclo": [{"ym": m["ym"], "cobro": m["d_cobro"], "inv": m["d_inv"], "prov": m["d_prov"], "cce": m["cce"]} for m in se["meses"] if m["ym"] >= "2016-07" and m.get("cce") is not None],
           "reproduccion": repro, "restricciones": [r for r in rest if r["id"] in ("cobertura_baja", "colateral_no_cubre_pasivo", "crecer_mas_que_sostenible")], "traza": g.traza("cob_colateral_total")}
    return man, fin


def escribir_resto(man, fin):
    SAL.mkdir(exist_ok=True)
    (SAL / "desab_manipulacion.json").write_text(json.dumps(man, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    (SAL / "desab_finanzas.json").write_text(json.dumps(fin, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    S = correr_solvencia()
    escribir_solvencia(S)
    print("solvencia:", sum(r["ok"] for r in S["reproduccion"]), "/", len(S["reproduccion"]), "nodos como la app;", "σ:", [s["ok"] for s in S["sensibilidad_sigma"]])
    R = correr()
    escribir(R)
    for r in R["reproduccion"]:
        print(f"{r['nodo']:8s} app {r['app']:.6f} grafo {r['grafo']:.6f} {'OK' if r['ok'] else 'DIFIERE'}")
    V = correr_valor()
    escribir_valor(V)
    for r in V["reproduccion"]:
        print(f"valor {r['nodo']:14s} app {r['app']:.6f} grafo {r['grafo']:.6f} {'OK' if r['ok'] else 'DIFIERE'}")
    print("EVA por ejercicio:", sum(h["ok"] for h in V["historia"]), "/", len(V["historia"]), "no:", [h["ej"] for h in V["historia"] if not h["ok"]], "| violadas:", [r["id"] for r in V["restricciones"] if r["viola"]])
    print({k: round(x, 4) for k, x in V["valores"].items()})
    C = correr_cfroi()
    escribir_cfroi(C)
    for r in C["reproduccion"]:
        print(f"cfroi {r['nodo']:16s} app {r['app']:.6f} grafo {r['grafo']:.6f} {'OK' if r['ok'] else 'DIFIERE'}")
    print("CFROI por ejercicio:", sum(h["ok"] for h in C["historia"]), "/", len(C["historia"]), "| violadas:", [r["id"] for r in C["restricciones"] if r["viola"]])
    Dd = correr_deuda()
    escribir_deuda(Dd)
    for r in Dd["reproduccion"]:
        print(f"deuda {r['nodo']:18s} app {r['app']:.6f} grafo {r['grafo']:.6f} {'OK' if r['ok'] else 'DIFIERE'}")
    print("escenarios:", sum(e["ok"] for e in Dd["escenarios"]), "/", len(Dd["escenarios"]), {k: round(x, 4) for k, x in Dd["valores"].items()})
    Mn, Fn = correr_resto()
    escribir_resto(Mn, Fn)
    print("beneish", {k: round(x, 4) for k, x in Mn["valores"].items()})
    print("finanzas", {k: round(x, 4) for k, x in Fn["valores"].items()}, Fn["reproduccion"])
