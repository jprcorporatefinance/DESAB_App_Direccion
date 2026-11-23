"""Por qué el ROIC fue negativo: árbol de causas desde la empresa hasta la mínima unidad (USD).

Empresa (12 meses móviles del pentágono) → causa (margen a reposición, granos, servicios y bonificaciones, estructura, financiación de
proveedores, tenencia, remedición en pesos, intereses en pesos, licuación) → unidad de negocio y rubro → plaza → área central → cuenta
contable → cliente o producto (EVA por factura con costeo por actividad).
Además: la brecha contra los ejercicios con spread repetible positivo (EJ16 y EJ18, pentagono/palancas.py) y qué palanca corrige cada
causa. Las causas repetibles dependen de DESAB; las no repetibles (remedición, intereses, tenencia, licuación) las pone la macro y no se
presupuestan como palanca.

    python -X utf8 -m plan_valor.roic_causas [AAAA-MM]     -> plan_valor/datos/roic_causas_AAAA-MM.json
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys

AQUI = pathlib.Path(__file__).parent
DAT = AQUI / "datos"
RAIZ = AQUI.parent
T = 0.35
REPETIBLES = ["Margen insumos a reposición", "Margen granos", "Servicios y bonificaciones", "Estructura (TC real de EJ26)", "Financiación de proveedores"]
NO_REP = ["Tenencia de stock", "Remedición en pesos", "Intereses en pesos", "Licuación de estructura"]
NOM_U = {"ins": "Insumos", "comb": "Combustibles", "gra": "Granos", "serv": "Servicios", "fito": "Fitosanitarios", "fert": "Fertilizantes",
         "sem": "Semillas", "var": "Varios"}
PALANCA_DE = {"Margen insumos a reposición": "compra (productos bajo margen mínimo) y atención por segmento",
              "Margen granos": "cuota de cosecha de los clientes de insumos (escala, comisión y servicio)",
              "Servicios y bonificaciones": "cobrar el flete y la logística dentro del pedido mínimo; negociación de bonificaciones",
              "Estructura (TC real de EJ26)": "centralizar el back office y convertir las plazas que destruyen valor",
              "Financiación de proveedores": "negociar la tasa de los planes financiados (Z41) sin perder la tasa 0",
              "capital": "stock al cuartil favorable y cobro a 85 días"}


def _ventana(ym: str | None):
    d = json.load(open(RAIZ / "pentagono" / "datos" / "negocios.json", encoding="utf-8"))
    vs = d["ventanas"]
    w = next((x for x in vs if x["ym"] == ym), None) if ym else None
    return w or min((x for x in vs if x["ym"] >= "2026-06"), key=lambda x: x["roic_emp"]), d


def generar(ym: str | None = None, con_cuentas: bool = True) -> dict:
    w, D = _ventana(ym)
    m12 = w["m12"]
    K, wacc = w["K_emp"], w["wacc"]
    U, Rb = m12["unidades"], m12["rubros"]
    causas = {c: sum(u["causas"].get(c, 0) for u in U.values()) for c in REPETIBLES + NO_REP}
    rep, norep = sum(causas[c] for c in REPETIBLES), sum(causas[c] for c in NO_REP)
    emp = {"ym": w["ym"], "ej": w["ej"], "K": K, "wacc": wacc, "roic": w["roic_emp"], "roic_rep": w["roic_rep_emp"], "roic_norep": w["roic_norep_emp"],
           "nopat_rep": rep * (1 - T), "nopat": (rep + norep) * (1 - T), "eva_rep": rep * (1 - T) - wacc * K, "eva": (rep + norep) * (1 - T) - wacc * K,
           "brecha_rep_pp": w["roic_rep_emp"] - wacc}
    # causas de la empresa: monto antes de impuesto, pp de ROIC y quién la produce
    filas_c = []
    for c in REPETIBLES + NO_REP:
        por_u = sorted(({"unidad": k, "nombre": NOM_U.get(k, k), "usd": v["causas"].get(c, 0)} for k, v in U.items()), key=lambda r: r["usd"])
        por_r = sorted(({"rubro": k, "nombre": NOM_U.get(k, k), "usd": v["causas"].get(c, 0)} for k, v in Rb.items()), key=lambda r: r["usd"])
        por_p = sorted(({"plaza": p["plaza"], "usd": p["causas"].get(c, 0)} for p in w.get("plazas") or []), key=lambda r: r["usd"])
        filas_c.append({"causa": c, "repetible": c in REPETIBLES, "usd": causas[c], "pp_roic": causas[c] * (1 - T) / K,
                        "palanca": PALANCA_DE.get(c, "macro: no se presupuesta como palanca"), "explica": D["explica"].get(c),
                        "por_unidad": por_u, "por_rubro": por_r, "plazas_peores": por_p[:6]})
    # unidades y rubros: ROIC, EVA, días y margen mínimo
    unidades = []
    for grupo, src in (("unidad", U), ("rubro", Rb)):
        for k, v in src.items():
            ku = v.get("K") or 0
            nop_rep = sum(v["causas"].get(c, 0) for c in REPETIBLES) * (1 - T)
            unidades.append({"tipo": grupo, "id": k, "nombre": NOM_U.get(k, k), "ventas": v.get("ventas"), "K": ku, "roic_rep": nop_rep / ku if ku else None,
                             "eva_rep": nop_rep - wacc * ku, "dias": v.get("dias") or {k2: v2 / (v["ventas"] or 1) * 365 for k2, v2 in (v.get("capital") or {}).items()},
                             "margen_rep": v.get("margen_rep"), "causas": v["causas"]})
    # plazas
    plazas = sorted(({k: p.get(k) for k in ("plaza", "ventas", "K", "margen_rep", "rotacion", "dias_cobro", "roic_rep", "eva_rep", "eva", "fijo_propio",
                                             "estructura_asignada")} for p in w.get("plazas") or []), key=lambda r: r.get("eva_rep") or 0)
    # mínima unidad: clientes y productos (EVA por factura con actividades, EJ26)
    UJ = json.load(open(DAT / "unidades.json", encoding="utf-8"))
    minima = {}
    for h, c in (UJ["composicion"].get("EJ26") or {}).items():
        cd = c["clientes_destructores"]
        minima[h] = {"clientes_que_destruyen": cd["n"], "clientes": c["clientes"]["n"], "eva_destruido": cd["eva"], "causa": cd.get("causa"),
                     "productos_bajo_minimo": c["productos_bajo_minimo"], "peores_productos": sorted(c["productos_top"], key=lambda p: p["eva"])[:5]}
    # cuentas de las causas más grandes en contra (estructura y remedición), del mismo período
    cuentas = {}
    if con_cuentas:
        sys.path.insert(0, str(RAIZ))
        from pentagono import causa_cuentas
        desde = f"{int(w['ym'][:4]) - (0 if int(w['ym'][5:7]) == 12 else 1)}-{int(w['ym'][5:7]) % 12 + 1:02d}"
        for c in sorted((f for f in filas_c if f["usd"] < 0), key=lambda f: f["usd"])[:3]:
            try:
                r = causa_cuentas(c["causa"], desde, w["ym"])
                cuentas[c["causa"]] = sorted(r.get("filas") or [], key=lambda x: x.get("usd") or 0)[:12]
            except Exception as e:  # noqa: BLE001
                cuentas[c["causa"]] = [{"error": str(e)}]
    PAL = json.load(open(RAIZ / "pentagono" / "datos" / "palancas.json", encoding="utf-8"))
    brecha = {"ejercicios_buenos": PAL.get("buenos"), "por_causa_pp": PAL.get("brecha"),
              "lectura": "Diferencia de ROIC repetible contra el promedio de los ejercicios con spread repetible positivo: positivo = hoy es mejor."}
    # diagnóstico automático: lo que más resta, ordenado
    contra = sorted((f for f in filas_c if f["usd"] < 0), key=lambda f: f["usd"])
    diag = [f"{f['causa']}: {f['usd']:+.2f} M USD antes de impuesto ({f['pp_roic'] * 100:+.1f} pp de ROIC); la produce sobre todo "
            f"{f['por_unidad'][0]['nombre']} ({f['por_unidad'][0]['usd']:+.2f} M) y la plaza {f['plazas_peores'][0]['plaza'] if f['plazas_peores'] else '–'}. "
            f"{'Palanca: ' + f['palanca'] if f['repetible'] else 'No repetible: lo puso la macro.'}" for f in contra]
    out = {"generado": dt.datetime.now().isoformat(timespec="seconds"), "moneda": "USD", "empresa": emp, "causas": filas_c, "unidades": unidades,
           "plazas": plazas, "areas_centrales": w.get("areas"), "minima_unidad": minima, "cuentas": cuentas, "brecha_ejercicios_buenos": brecha,
           "diagnostico": diag, "metodo": __doc__}
    DAT.mkdir(exist_ok=True)
    (DAT / f"roic_causas_{w['ym']}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    (DAT / "roic_causas.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return out


if __name__ == "__main__":
    o = generar(sys.argv[1] if len(sys.argv) > 1 else None)
    e = o["empresa"]
    print(f"{e['ym']}: ROIC {e['roic']:.1%} (repetible {e['roic_rep']:.1%}, macro {e['roic_norep']:.1%}) contra WACC {e['wacc']:.1%}; "
          f"EVA {e['eva']:.2f} M, EVA repetible {e['eva_rep']:.2f} M, K {e['K']:.1f} M")
    for t in o["diagnostico"]:
        print(" -", t)
    print("plazas peores:", [(p["plaza"], round(p["eva_rep"], 2)) for p in o["plazas"][:5]])
    print("cuentas:", {k: [(c.get("cuenta", "")[:30], round(c.get("usd", 0) / 1e6, 2)) for c in v[:4]] for k, v in o["cuentas"].items()})
