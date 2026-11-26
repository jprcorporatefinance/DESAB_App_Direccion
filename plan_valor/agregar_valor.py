"""Página «Cómo DESAB agrega valor» (26/11/2026): las ocho palancas, el presupuesto EJ27 resaltado, el cash flow que compone la
diferencia base → propuesta, el puente de valor, lo real y el detalle hasta cada factura.

Lee los JSON del plan de valor (presupuesto, eva_positivo, unidades), la valuación, la serie del Pentágono, el motor de mix y el EVA
por renglón (réplicas locales de desab_bi, sin Clarion). Escribe plan_valor/datos/agregar_valor.json y arma la página editorial
autocontenida static/presentacion/agregar_valor.html, que el Tablero muestra en #/agregar-valor.

    python -X utf8 -m plan_valor.agregar_valor          (también es un paso de pentagono.cadena)
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib

import pandas as pd

AQUI = pathlib.Path(__file__).parent
P = AQUI.parent
COSTO = P.parent / "desab-clarion-mcp" / "desab_bi" / "datos" / "costo"
SALIDA = P / "static" / "presentacion" / "agregar_valor.html"
JSON_SAL = AQUI / "datos" / "agregar_valor.json"
T = 0.35
COLS = ["id_trans", "renglon", "f_mov", "ej", "id_cliente", "unidad_negocio", "rubro_nombre", "id_art", "articulo", "cant", "venta_usd", "costo_usd",
        "margen_usd", "dias_stock", "dias_cobro", "modalidad", "cargo_capital", "eva_usd"]
FUENTES = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n'
           '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Libre+Caslon+Display&family=Libre+Caslon+Text:ital@0;1'
           '&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;1,8..60,400&family=IBM+Plex+Sans+Condensed:wght@400;500;600&display=swap">')
J = lambda p: json.loads(pathlib.Path(p).read_text(encoding="utf-8"))


def _renglones() -> pd.DataFrame:
    """EVA por renglón de factura del EJ26 en adelante (réplica local)."""
    d = pd.read_csv(COSTO / "eva_renglones.csv.gz", sep=";", usecols=COLS)
    return d[d.ej >= 2026]


def datos() -> dict:
    pre = J(AQUI / "datos" / "presupuesto.json")
    eva = J(AQUI / "datos" / "eva_positivo.json")
    uni = J(AQUI / "datos" / "unidades.json")
    val = J(P / "valuacion" / "datos" / "valor_solvencia.json")
    ser = J(P / "pentagono" / "datos" / "serie.json")
    mix = J(COSTO / "motor_mix.json")
    out = {"generado": dt.datetime.now().isoformat(timespec="minutes"), "meses": pre["meses"], "cerrado": pre["cerrado"]}

    # presupuesto base contra propuesta
    out["eerr"] = {k: {l: [round(x, 4) for x in v] for l, v in pre["eerr"][k]["mes"].items()} for k in ("base", "optimo")}
    out["palancas_ppto"] = [{"id": p["id"], "t": p["t"], "linea": p["linea"], "pl_mes": [round(x, 4) for x in p["pl_mes"]],
                             "capital_mes": [round(x, 4) for x in p["capital_mes"]], "eva_ej27": p["eva_ej27"], "capital_fin": p["capital_fin"]}
                            for p in pre["palancas"]]
    sm = {x["ym"]: x.get("mes") or {} for x in ser["meses"]}

    def mes_real(ym):
        m = sm.get(ym) or {}
        return {k: (round(m[k], 4) if m.get(k) is not None else None) for k in ("ventas", "cmv", "ebit_inf", "nopat", "nopat_rep", "K", "cargo", "eva", "eva_rep")}

    out["real_ej27"] = {ym: mes_real(ym) for ym in pre["meses"] if ym in sm}
    out["real_ej26"] = {ym: mes_real(f"{int(ym[:4]) - 1}{ym[4:]}") for ym in pre["meses"]}
    u = ser["meses"][-1]
    out["ltm_oct"] = {k: u.get(k) for k in ("ym", "ventas", "nopat", "nopat_rep", "K_p", "roic", "roic_rep", "wacc", "eva", "eva_rep", "d_cobro", "d_inv",
                                            "d_prov", "deudores_p", "inventario_p", "proveedores_p", "rep", "norep", "p_eva_neg")}
    out["ltm_oct"]["causas12"] = u["causas12"]

    # caja
    cj = pre["caja"]
    out["caja"] = {"minima": cj["caja_minima"], "ultimo_real": cj["ultimo_real"], "renovaciones": cj["renovaciones"],
                   "flujo_palancas_mes": cj["flujo_palancas_mes"],
                   "esc": {k: {"mensual": cj[k]["mensual"], "minimo": cj[k]["minimo"], "dias_bajo_minimo": cj[k]["dias_bajo_minimo"]}
                           for k in ("base", "optimo", "optimo_mitad")}}
    d = cj["diario"]
    idx = list(range(0, len(d["dias"]), 7))
    for k in ("base", "optimo", "mitad"):                      # el día del mínimo de cada escenario
        idx.append(min(range(len(d[k])), key=lambda j: d[k][j]))
    idx = sorted(set(idx + [len(d["dias"]) - 1]))
    out["caja"]["diario"] = {"dias": [d["dias"][i] for i in idx], **{k: [round(d[k][i], 3) for i in idx] for k in ("base", "optimo", "mitad")}}

    # EVA: puente y escenarios
    out["eva"] = {"empresa": eva["empresa"], "puente": eva["puente"], "escenarios": eva["escenarios"], "capital": eva["capital"],
                  "no_presupuestable": [{k: v for k, v in x.items() if k in ("causa", "usd", "explica", "por_unidad")} for x in eva["no_presupuestable"]],
                  "no_recurrentes": eva["no_recurrentes_estructura"], "roic_con": eva["roic_con_palancas"], "K_con": eva["K_con_palancas"],
                  "eva_con": eva["eva_con_palancas"]}
    parts = {}
    for x in eva["partidas"]:                                   # sin nombres de personas: entidad del organigrama
        parts.setdefault(x["palanca"], []).append({"entidad": x["entidad"], "linea": x["linea"], "detalle": x["detalle"], "ej27": round(x["ej27"]),
                                                   "regimen": round(x["regimen"]), "mes": [round(m) for m in x["mes"]], "fact": x["factibilidad"]})
    for k in parts:
        parts[k].sort(key=lambda z: -abs(z["regimen"]))
    out["partidas"] = parts

    # valuación y valor presente de la propuesta
    ap = val["apv"]
    out["apv"] = {k: {a: ap[k][a] for a in ("Vu", "pv_tv", "TS", "SUB", "CFD", "APV", "E", "E_valor", "ronic", "z_min", "pd_max", "dividendos_5a")}
                  for k in ("status_quo", "optimo_sin_margen", "optimo", "plan")}
    ku = val["tasas"]["mercado"]["ku"]
    KU = float(ku.get("valor", ku.get("v")) if isinstance(ku, dict) else ku)
    out["ku"] = KU
    out["decisiones"] = val["decisiones"]
    out["solvencia"] = pre["solvencia"]
    out["donaldson"] = val["donaldson"]["techo"]
    km = (1 + KU) ** (1 / 12) - 1
    reg = {x["palanca"]: x["usd_m"] for x in eva["puente"] if x.get("palanca")}
    fact = {"stock": "alta", "cobro": "media", "atencion": "media", "compra": "media", "granos": "media", "z41": "media", "backoffice": "media", "plazas": "baja"}
    prob = {"alta": 0.9, "media": 0.6, "baja": 0.3}            # supuesto declarado en la página
    i0 = pre["meses"].index("2026-11") if "2026-11" in pre["meses"] else 4
    vp = {}
    for p in pre["palancas"]:
        v = 0.0
        for i, m in enumerate(pre["meses"]):
            if i < i0:
                continue
            n = i - i0 + 1
            f = -(p["capital_mes"][i] - (p["capital_mes"][i - 1] if i else 0)) + p["pl_mes"][i] * (1 - T)
            v += f / (1 + km) ** n
        n_fin = len(pre["meses"]) - i0
        perp = 0.0 if p["id"] in ("stock", "cobro") else reg[p["id"]] / KU / (1 + km) ** n_fin   # margen permanente, sin crecimiento
        vp[p["id"]] = {"ej27": round(v, 4), "perpetuidad": round(perp, 4), "total": round(v + perp, 4), "fact": fact[p["id"]],
                       "ponderado": round((v + perp) * prob[fact[p["id"]]], 4), "regimen": reg[p["id"]]}
    out["vp"] = {"ku": KU, "prob": prob, "palancas": vp, "total": round(sum(x["total"] for x in vp.values()), 3),
                 "ponderado": round(sum(x["ponderado"] for x in vp.values()), 3), "mix_delta_valor": mix["valor"]["plan"]["delta_valor"]}

    # unidades, granos, motor de mix
    out["unidades"] = {k: {"nombre": uni["nombres"][k], **{a: o.get(a) for a in ("eva_unidad_12m", "eva_rep_12m", "roic_rep_12m", "margen_minimo",
                                                                                   "eva_palancas_sin_doble_conteo", "caja_palancas", "lectura")},
                           "palancas": o["palancas"]} for k, o in uni["optimos"].items()}
    out["granos"] = {"plan": uni["granos"]["b2_propuesta"]["plan"], "puente": uni["granos"]["b2_propuesta"]["puente"], "hoy": uni["granos"]["b2_propuesta"]["hoy"],
                     "equilibrio": uni["granos"]["informe"]["equilibrio"]}
    out["mix"] = {"pedidos": mix["pedidos"], "palanca_pedidos": mix["palanca_pedidos"], "escenarios": mix["escenarios_supuestos"],
                  "plazas": [{a: x.get(a) for a in ("plaza", "ventas", "margen", "contribucion", "servicios_centrales", "ebita", "capital", "eva")}
                             for x in mix["plazas"]["plazas"]],
                  "clientes_causas": mix["clientes"]["causas"], "recuperos": mix["recuperos"], "pools": mix["pools_bienes"]}
    out["ops"] = _operaciones(uni)
    return out


def _operaciones(uni: dict) -> dict:
    """Operaciones del ERP que justifican cada palanca: EVA por renglón del EJ26 y del EJ27 hasta el último dato."""
    r = _renglones()
    r = r[r.unidad_negocio == "Insumos"].copy()
    rub = {"FITOSANITARIOS": "fito", "FERTILIZANTES": "fert", "SEMILLAS": "sem", "VARIOS": "var"}
    r["u"] = r.rubro_nombre.map(rub)
    r["ym"] = r.f_mov.str[:7]
    e26 = r[r.ej == 2026]
    ops = {"hasta": str(r.f_mov.max())}
    # 1) pedidos chicos: facturas de menos de 1.000 USD
    f = r.groupby(["id_trans", "ej", "ym", "id_cliente"], as_index=False).agg(venta=("venta_usd", "sum"), margen=("margen_usd", "sum"),
                                                                              eva=("eva_usd", "sum"), renglones=("renglon", "size"))
    pos = f[f.venta > 0]
    ch = pos[pos.venta < 1000]
    mes = ch.groupby("ym").agg(n=("id_trans", "size"), venta=("venta", "sum")).reset_index()
    tot_m = pos.groupby("ym").size()
    mes["pct"] = [n / tot_m.get(ym, 1) for ym, n in zip(mes.ym, mes.n)]
    cli = ch[ch.ej == 2026].groupby("id_cliente").agg(n=("id_trans", "size"), venta=("venta", "sum"), margen=("margen", "sum")).reset_index()
    ops["pedidos"] = {"meses": mes.round(4).to_dict("records"), "clientes": cli.sort_values("n", ascending=False).head(25).round(0).to_dict("records"),
                      "muestra": ch[ch.ej == 2027].sort_values("ym", ascending=False).head(40).round(1).to_dict("records"),
                      "n26": int((ch.ej == 2026).sum()), "facturas26": int((pos.ej == 2026).sum()), "venta26": round(ch[ch.ej == 2026].venta.sum() / 1e6, 3),
                      "n27": int((ch.ej == 2027).sum()), "facturas27": int((pos.ej == 2027).sum())}
    # 2) productos cuyo margen no paga el cargo por su capital (EVA de la operación < 0)
    a = e26.groupby(["u", "id_art", "articulo"], as_index=False).agg(venta=("venta_usd", "sum"), margen=("margen_usd", "sum"), eva=("eva_usd", "sum"),
                                                                      ops=("id_trans", "nunique"), clientes=("id_cliente", "nunique"))
    a["mpct"] = a.margen / a.venta.where(a.venta != 0)
    a["mmin"] = (a.margen - a.eva / (1 - T)) / a.venta.where(a.venta != 0)      # margen que deja EVA = 0
    bm = a[(a.venta > 5000) & (a.eva < 0)].sort_values("venta", ascending=False).copy()
    bm["falta"] = -bm.eva
    prods = []
    for _, z in bm.head(40).iterrows():
        o = e26[e26.id_art == z.id_art].sort_values("f_mov", ascending=False).head(8)
        prods.append({**{k: (round(float(z[k]), 4) if k not in ("u", "articulo") else z[k]) for k in ("u", "id_art", "articulo", "venta", "margen", "mpct", "mmin",
                                                                                                       "eva", "ops", "clientes", "falta")},
                      "ops_det": o[["id_trans", "f_mov", "id_cliente", "cant", "venta_usd", "costo_usd", "margen_usd", "dias_cobro", "eva_usd"]].round(1).to_dict("records")})
    ops["compra"] = {"n": int(len(bm)), "venta": round(bm.venta.sum() / 1e6, 3), "falta": round(bm.falta.sum() / 1e6, 3),
                     "por_u": bm.groupby("u").agg(n=("id_art", "size"), venta=("venta", "sum")).round(0).reset_index().to_dict("records"), "productos": prods}
    # 3) stock: días de stock contra el cuartil favorable de su historia
    meta = {"fert": 84, "fito": 53, "sem": 31, "var": 78}
    s = e26.dropna(subset=["dias_stock"]).copy()
    s = s[s.costo_usd > 0]
    s["meta"] = s.u.map(meta)
    s["exceso"] = s.costo_usd * (s.dias_stock - s.meta).clip(lower=0) / 365
    s["dc"] = s.dias_stock * s.costo_usd
    rs = s.groupby("u").agg(costo=("costo_usd", "sum"), dc=("dc", "sum"), exceso=("exceso", "sum")).reset_index()
    rs["dias"] = rs.dc / rs.costo
    rs["meta"] = rs.u.map(meta)
    art = s.groupby(["u", "id_art", "articulo"], as_index=False).agg(costo=("costo_usd", "sum"), dc=("dc", "sum"), exceso=("exceso", "sum"), ops=("id_trans", "nunique"))
    art["dias"] = art.dc / art.costo
    art = art.sort_values("exceso", ascending=False)
    sa = []
    for _, z in art.head(30).iterrows():
        o = s[s.id_art == z.id_art].sort_values("dias_stock", ascending=False).head(6)
        sa.append({"u": z.u, "id_art": int(z.id_art), "articulo": z.articulo, "costo": round(z.costo, 0), "exceso": round(z.exceso, 0), "ops": int(z.ops),
                   "dias": round(z.dias, 1), "meta": meta[z.u],
                   "ops_det": o[["id_trans", "f_mov", "id_cliente", "cant", "costo_usd", "dias_stock"]].round(1).to_dict("records")})
    ops["stock"] = {"rubros": rs.drop(columns="dc").round(3).to_dict("records"), "articulos": sa, "conc_top30": round(art.head(30).exceso.sum() / art.exceso.sum(), 3)}
    # 4) cobro: clientes que cobran por encima de la mediana de su rubro
    med = {k: uni["composicion"]["EJ26"][k]["cobro_mediano"] for k in rub.values()}
    c = e26.dropna(subset=["dias_cobro"]).copy()
    c["med"] = c.u.map(med)
    c["exc"] = c.venta_usd * (c.dias_cobro - c.med).clip(lower=0) / 365
    c["dv"] = c.dias_cobro * c.venta_usd
    cc = c.groupby("id_cliente").agg(venta=("venta_usd", "sum"), dv=("dv", "sum"), exceso=("exc", "sum"), eva=("eva_usd", "sum"),
                                     facturas=("id_trans", "nunique")).reset_index()
    cc["dias"] = cc.dv / cc.venta.where(cc.venta != 0)
    cc = cc.sort_values("exceso", ascending=False)
    cl = []
    for _, z in cc.head(30).iterrows():
        o = c[c.id_cliente == z.id_cliente].sort_values("exc", ascending=False).head(6)
        cl.append({"id_cliente": int(z.id_cliente), "venta": round(z.venta, 0), "dias": round(z.dias, 1), "exceso": round(z.exceso, 0), "eva": round(z.eva, 0),
                   "facturas": int(z.facturas),
                   "ops_det": o[["id_trans", "f_mov", "articulo", "venta_usd", "dias_cobro", "med", "exc", "modalidad"]].round(1).to_dict("records")})
    ops["cobro"] = {"clientes": cl, "total_exceso": round(cc.exceso.sum() / 1e6, 3), "n_sobre_mediana": int((cc.exceso > 0).sum()), "n_clientes": int(len(cc)),
                    "conc_top30": round(cc.head(30).exceso.sum() / cc.exceso.sum(), 3), "mediana": med}
    return ops


def armar(d: dict) -> pathlib.Path:
    """Inyecta los datos y el diseño editorial (hoja, gráficos y fuentes) en una sola página autocontenida."""
    h = (AQUI / "agregar_valor_fuente.html").read_text(encoding="utf-8")
    css = (AQUI / "editorial" / "editorial.css").read_text(encoding="utf-8")
    js = (AQUI / "editorial" / "graficos.js").read_text(encoding="utf-8")
    h = h.replace("<!--ED:CABEZA-->", '<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
                  + FUENTES + "\n<style>\n" + css + "\n</style>")
    h = h.replace("<!--ED:GRAFICOS-->", "<script>\n" + js + "\n</script>")
    h = h.replace("/*DATOS*/null", json.dumps(d, ensure_ascii=False, default=float).replace("</", "<\\/"))
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text("<!doctype html>\n<html lang=\"es\">\n" + h + "\n</html>\n", encoding="utf-8")
    return SALIDA


def generar() -> dict:
    d = datos()
    JSON_SAL.write_text(json.dumps(d, ensure_ascii=False, default=float), encoding="utf-8")
    p = armar(d)
    return {"json": str(JSON_SAL), "html": str(p), "kb": round(p.stat().st_size / 1024), "vp": d["vp"]["total"], "ponderado": d["vp"]["ponderado"]}


if __name__ == "__main__":
    print(generar())
