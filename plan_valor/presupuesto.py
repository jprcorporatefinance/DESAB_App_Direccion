"""Presupuesto óptimo del EJ27 (fase 6): el presupuesto por organigrama (presupuesto_org, base) más las palancas del plan de valor,
con la caja diaria validada (tesoreria/caja_multiescala) y la solvencia (valuacion/valor_solvencia) como restricciones.

Base   = propuesta de presupuesto_org (real hasta su último mes cerrado + proyección), partida por partida (cliente × rubro × plaza y
         cuenta × concepto), sin tocar.
Óptimo = base + palancas con calendario mensual. Sólo entran las que no se solapan (sin doble conteo) y que no suben precios
         donde la demanda es elástica ni toman deuda bancaria nueva:
           stock por rubro (prop. 30)            capital y caja
           plan de cobro a 85 días (prop. 29)     capital y caja
           atención por segmento (prop. 33)      actividades (gasto variable)
           productos bajo margen mínimo (31)     costo de ventas
           cuota de cosecha de granos (35)       margen de granos
           tasa del plan Z41 (negociación)       interés implícito de proveedores (costo)
Restricción de liquidez: la caja diaria del óptimo contra la caja mínima, con la regla de la propuesta 36 (renovar vencimientos
sin deuda nueva; reserva y cancelación después). Solvencia: Altman Z″ de mercados emergentes con los coeficientes de la valuación.

    python -X utf8 -m plan_valor.presupuesto      -> plan_valor/datos/presupuesto.json
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import pathlib

import numpy as np

from plan_valor import supuestos_palancas as SP

AQUI = pathlib.Path(__file__).parent
DAT = AQUI / "datos"
RAIZ = AQUI.parent
T = 0.35
LINEAS = ["Ventas", "Costo de ventas", "Bonificaciones y recuperos", "Otros ingresos operativos", "Gastos: variable", "Gastos: fijo",
          "Gastos: semifijo y no recurrente", "Amortizaciones", "Resultados financieros", "Impuesto a las ganancias"]


def _rampa(meses: list[str], desde: str, hasta: str) -> np.ndarray:
    """0 antes de «desde», sube lineal hasta 1 en «hasta» y queda en 1."""
    i0, i1 = meses.index(desde), meses.index(hasta)
    r = np.zeros(len(meses))
    for i in range(len(meses)):
        r[i] = 0.0 if i < i0 else min(1.0, (i - i0 + 1) / (i1 - i0 + 1))
    return r


# ------------------------------------------------------------------ base
def base():
    import presupuesto_org as PO
    P, V, aj, hc = PO._calc()
    meses, cerrado = P["meta"]["meses"], P["meta"]["cerrado"]
    nr = meses.index(cerrado) + 1
    lin = collections.defaultdict(lambda: np.zeros(12))
    arbol = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(lambda: {"v": np.zeros(12), "c": np.zeros(12)})))
    cuentas = collections.defaultdict(lambda: collections.defaultdict(lambda: np.zeros(12)))
    for p in P["partidas"]:
        L = V.get(p["id"]) or {}
        for k, a in L.items():
            if not k.startswith("_"):
                lin[k] += np.asarray(a, dtype=float)
        if p["tipo"] in ("cliente", "nuevos"):
            hoja = arbol[p["rubro"]][p["entidad"]][p.get("cliente") or f"nuevos:{p.get('vendedor')}"]
            hoja["v"] += np.asarray(L.get("Ventas", np.zeros(12)), dtype=float)
            hoja["c"] += np.asarray(L.get("Costo de ventas", np.zeros(12)), dtype=float)
        elif p["tipo"] in ("cuenta", "hallazgo", "impuesto"):
            for k, a in L.items():
                if not k.startswith("_"):
                    cuentas[k][f"{p.get('cuenta', '')} {p.get('detalle', '')}".strip()] += np.asarray(a, dtype=float)
    return {"meses": meses, "cerrado": cerrado, "nr": nr, "lineas": dict(lin), "arbol": arbol, "cuentas": cuentas,
            "generado": P["meta"]["generado"]}


# ------------------------------------------------------------------ palancas con calendario
def palancas(meses: list[str]) -> list[dict]:
    U = json.load(open(DAT / "unidades.json", encoding="utf-8"))
    op = U["optimos"]
    w = U["wacc"]

    def grupo(g):
        return sum(p["eva"] or 0 for h in op.values() for p in h["palancas"] if p["grupo"] == g)

    def caja_grupo(g):
        return sum(p["caja"] or 0 for h in op.values() for p in h["palancas"] if p["grupo"] == g)
    stock_caja = caja_grupo("stock")                                                  # 7,75 M
    atencion = SP.EVA_ANUAL["atencion"] / (1 - T)                                                        # prop. 33, antes de impuesto
    compra = grupo("compra") / (1 - T)
    granos = SP.EVA_ANUAL["granos"] / (1 - T)
    z41 = grupo("financiacion") / (1 - T)
    cobro_caja = SP.COBRO_CAJA                                                                  # prop. 29: 85 días a jun-27
    out = [
        {"id": "stock", "prop": 30, "t": "Stock por rubro al cuartil favorable (metas mensuales)", "linea": None,
         "capital": -stock_caja * _rampa(meses, "2026-12", "2027-06"), "pl": np.zeros(12)},
        {"id": "cobro", "prop": 29, "t": "Plan de cobro: 105 → 85 días a junio de 2027", "linea": None,
         "capital": -cobro_caja * _rampa(meses, "2026-12", "2027-06"), "pl": np.zeros(12)},
        {"id": "atencion", "prop": 33, "t": "Atención por segmento (pedido mínimo y canal de retiro)", "linea": "Gastos: variable",
         "capital": np.zeros(12), "pl": atencion / 12 * np.where(np.array(meses) >= "2027-04", 1.0, np.where(np.array(meses) >= "2027-01", 0.35, 0.0))},
        {"id": "compra", "prop": 31, "t": "Renegociar productos debajo del margen mínimo", "linea": "Costo de ventas",
         "capital": np.zeros(12), "pl": compra / 12 * _rampa(meses, "2027-01", "2027-03")},
        {"id": "granos", "prop": 35, "t": "Cuota de cosecha de los clientes de insumos", "linea": "Ventas",
         "capital": np.zeros(12), "pl": granos * np.array([0.15 if m in ("2026-12", "2027-01") else 0.233 if m in ("2027-04", "2027-05", "2027-06") else 0.0 for m in meses])},
        {"id": "z41", "prop": None, "t": "Corteva Z41: un punto menos de tasa (negociación)", "linea": "Costo de ventas",
         "capital": np.zeros(12), "pl": z41 / 12 * np.where(np.array(meses) >= "2027-03", 1.0, 0.0)},
        # estructura (causas y soluciones, EVA central después de impuestos): back office centralizado (23 → 16 personas) y
        # convertir Marcos Juárez, General Villegas y Teodelina (EVA por plaza negativo 3 ejercicios seguidos)
        {"id": "backoffice", "prop": None, "t": "Centralizar el back office de las sucursales (23 → 16 personas)", "linea": "Gastos: fijo",
         "capital": np.zeros(12), "pl": SP.EVA_ANUAL["backoffice"] / (1 - T) / 12 * _rampa(meses, "2027-02", "2027-05")},
        {"id": "plazas", "prop": None, "t": "Convertir Marcos Juárez, General Villegas y Teodelina (estructura liviana)", "linea": "Gastos: fijo",
         "capital": np.zeros(12), "pl": SP.EVA_ANUAL["plazas"] / (1 - T) / 12 * _rampa(meses, "2027-03", "2027-06")},
    ]
    for p in out:
        p["eva_mes"] = p["pl"] * (1 - T) - w / 12 * p["capital"]                     # ΔEVA mensual: ΔNOPAT − WACC/12 × ΔK
    return out


# ------------------------------------------------------------------ caja diaria con las palancas
def caja(meses: list[str], pal: list[dict]) -> dict:
    M = json.load(open(RAIZ / "datos" / "tesoreria_multiescala" / "caja_multiescala.json", encoding="utf-8"))
    sr, sp = M["saldo_real"], M["saldo_proyectado"]
    ur = M["ultimo_real"]
    dias = sorted(set(list(sr.keys()) + list(sp.keys())))
    dias = [d for d in dias if "2026-07-01" <= d <= "2027-06-30"]
    base_d = {d: (sr[d] if d <= ur and d in sr else sp.get(d, sr.get(d))) / 100 / 1e6 for d in dias}
    minimo = M["caja_minima_cent"] / 100 / 1e6
    # caja que entra por las palancas: la baja de capital del mes (repartida en los días) + el resultado del mes después de impuestos
    # (el impuesto se paga en el ejercicio siguiente: entra completo en EJ27, se nota como prudencia)
    flujo_mes = np.zeros(12)
    for p in pal:
        dk = np.diff(np.concatenate([[0.0], p["capital"]]))
        flujo_mes += -dk + p["pl"] * (1 - T)
    acum, opt_d = 0.0, {}
    por_mes = collections.Counter(d[:7] for d in dias)
    for d in dias:
        i = meses.index(d[:7])
        if d > ur:
            acum += flujo_mes[i] / por_mes[d[:7]]
        opt_d[d] = base_d[d] + acum
    # renovación de vencimientos (prop. 36): la base no renueva; el óptimo vuelve a sumar el capital que vence en el EJ27
    renov = 0.0
    venc = [x for x in M["deuda"]["instrumentos"] if x.get("vto") and "2026-11-22" <= x["vto"] <= "2027-06-30"]
    ren_d = {}
    for d in dias:
        renov = sum(x["usd"] for x in venc if x["vto"] <= d) / 1e6 if d > ur else 0.0
        ren_d[d] = renov
    opt_ren = {d: opt_d[d] + ren_d[d] for d in dias}
    # prudencia: si las palancas rinden la mitad (stock y cobro tardan el doble), con las mismas renovaciones
    mitad = {d: base_d[d] + (opt_d[d] - base_d[d]) * 0.5 + ren_d[d] for d in dias}

    def resumen(s):
        m = collections.OrderedDict()
        for d, v in s.items():
            k = d[:7]
            m.setdefault(k, {"fin": v, "min": v, "fecha_min": d})
            m[k]["fin"] = v
            if v < m[k]["min"]:
                m[k]["min"], m[k]["fecha_min"] = v, d
        fut = {d: v for d, v in s.items() if d > ur}
        dmin = min(fut, key=fut.get)
        return {"mensual": {k: {kk: (round(vv, 3) if isinstance(vv, float) else vv) for kk, vv in x.items()} for k, x in m.items()},
                "minimo": {"fecha": dmin, "usd_m": round(s[dmin], 3)}, "dias_bajo_minimo": int(sum(1 for d, v in s.items() if v < minimo and d > ur)),
                "faltante_max_vs_minimo": round(max(0.0, minimo - s[dmin]), 3)}
    return {"caja_minima": minimo, "ultimo_real": ur, "base": resumen(base_d), "optimo_sin_renovar": resumen(opt_d), "optimo": resumen(opt_ren), "optimo_mitad": resumen(mitad),
            "renovaciones": [{"acreedor": x["acreedor"], "usd_m": round(x["usd"] / 1e6, 3), "vto": x["vto"], "tasa": x["tasa"]} for x in venc],
            "flujo_palancas_mes": {m: round(v, 3) for m, v in zip(meses, flujo_mes)},
            "diario": {"dias": dias, "base": [round(base_d[d], 4) for d in dias], "optimo": [round(opt_ren[d], 4) for d in dias], "mitad": [round(mitad[d], 4) for d in dias]},
            "nota": "M USD. Base = caja multiescala validada (real hasta el último día y proyección sin financiamiento). Óptimo = base + caja de las "
                    "palancas (baja de capital y resultado después de impuestos) + renovación de los vencimientos del EJ27 sin deuda nueva (prop. 36)."}


# ------------------------------------------------------------------ solvencia
def solvencia(eerr: dict, pal: list[dict]) -> dict:
    VS = json.load(open(RAIZ / "valuacion" / "datos" / "valor_solvencia.json", encoding="utf-8"))
    a = [x for x in VS["altman"]["anual"] if x.get("ej") == 2026]
    if not a:
        return {"error": "sin Altman EJ26"}
    a = a[0]
    TA, PN, pas = a["TA"], a["PN"], a["pasivo"]
    wc = a["x1"] * TA
    re_ = a["x2"] * TA

    import altman as AL                     # fórmula única (revisión 30/11/2026, punto 4)

    def z(ebit, ta, wc_, re__, pn, pasivo):
        x1, x2, x3, x4 = wc_ / ta, re__ / ta, ebit / ta, pn / pasivo
        return AL.z(x1, x2, x3, x4), (x1, x2, x3, x4)
    res_b = eerr["base"]["resultado"]
    res_o = eerr["optimo"]["resultado"]
    ebit_b = res_b - eerr["base"]["Resultados financieros"]
    ebit_o = res_o - eerr["optimo"]["Resultados financieros"]
    # la baja de capital (stock y deudores) se convierte en caja: el activo total no cambia en EJ27 (no se cancela deuda), el capital
    # de trabajo tampoco; mejora el resultado y, con él, el patrimonio y los resultados acumulados
    zb, xb = z(ebit_b, TA, wc + res_b * (1 - T), re_ + res_b * (1 - T), PN + res_b * (1 - T), pas)
    zo, xo = z(ebit_o, TA, wc + res_o * (1 - T), re_ + res_o * (1 - T), PN + res_o * (1 - T), pas)
    return {"ej26": {"z": a["z"], "z_repetible": a.get("z_repetible"), "bre": a.get("bre"), "x": [a["x1"], a["x2"], a["x3"], a["x4"]]},
            "ej27_base": {"z": round(zb, 3), "x": [round(v, 4) for v in xb]}, "ej27_optimo": {"z": round(zo, 3), "x": [round(v, 4) for v in xo]},
            "donaldson": {k: VS["donaldson"].get(k) for k in ("periodo_cero",)} | {"lectura": "Techo de deuda bancaria negativo: no se toma deuda nueva."},
            "formula": AL.FORMULA, "altman_version": AL.ETIQUETA,
            "nota": "Aproximación: EJ27 = balance EJ26 + resultado del ejercicio después de impuestos; el activo no cambia porque la caja liberada "
                    "tapa el faltante y no cancela deuda en EJ27."}


# ------------------------------------------------------------------ armado
def generar() -> dict:
    import config as C
    B = base()
    meses, nr = B["meses"], B["nr"]
    pal = palancas(meses)
    lin_b = {k: B["lineas"].get(k, np.zeros(12)) for k in LINEAS}
    lin_o = {k: v.copy() for k, v in lin_b.items()}
    for p in pal:
        if p["linea"]:
            lin_o[p["linea"]] = lin_o[p["linea"]] + p["pl"] * (1e6 if p["linea"] != "Gastos: variable" else 1e6)
    # en «Gastos: variable» el ahorro reduce el gasto (gasto es negativo): suma positiva = menos gasto. Costo de ventas: ídem.

    def eerr(L):
        z = {k: L[k] / 1e6 for k in LINEAS}
        tot = {k: float(v.sum()) for k, v in z.items()}
        tot["margen_bruto"] = tot["Ventas"] + tot["Costo de ventas"]
        tot["resultado"] = sum(tot[k] for k in LINEAS if k != "Impuesto a las ganancias")
        return tot, {k: [round(x, 4) for x in v] for k, v in z.items()}
    tb, mb = eerr(lin_b)
    to, mo = eerr(lin_o)
    eva_pal = {p["id"]: round(float(p["eva_mes"].sum()), 4) for p in pal}
    cap_fin = {p["id"]: round(float(p["capital"][-1]), 3) for p in pal}
    cj = caja(meses, pal)
    sv = solvencia({"base": tb, "optimo": to}, pal)
    # apertura: rubro → plaza → cliente (top 40 por rubro) con base; el óptimo de cada cliente se informa a nivel rubro porque las palancas
    # se miden por rubro (las de servicio caen en los clientes chicos: ver unidades.json → clientes_destructores)
    arb = []
    for rub, ents in B["arbol"].items():
        filas = [(e, c, x) for e, cs in ents.items() for c, x in cs.items()]
        filas.sort(key=lambda t: -float(t[2]["v"].sum()))
        tv = sum(float(x["v"].sum()) for _, _, x in filas)
        tc = sum(float(x["c"].sum()) for _, _, x in filas)
        plazas = collections.defaultdict(lambda: [0.0, 0.0])
        for e, c, x in filas:
            plazas[e][0] += float(x["v"].sum())
            plazas[e][1] += float(x["c"].sum())
        arb.append({"rubro": rub, "ventas": round(tv / 1e6, 3), "margen": round((tv + tc) / 1e6, 3),
                    "plazas": [{"plaza": e, "ventas": round(v / 1e6, 3), "margen": round((v + c) / 1e6, 3)} for e, (v, c) in sorted(plazas.items(), key=lambda t: -t[1][0])],
                    "clientes": [{"cliente": c, "plaza": e, "ventas_mes": [round(v / 1e3, 1) for v in x["v"]], "margen": round(float((x["v"] + x["c"]).sum()) / 1e6, 4),
                                  "drill": f"/api/clientes/ficha?id={c}" if isinstance(c, int) else None} for e, c, x in filas[:40]]})
    cuentas = {k: sorted([{"cuenta": n, "mes": [round(x / 1e3, 1) for x in a], "total": round(float(a.sum()) / 1e6, 4)} for n, a in d.items()],
                         key=lambda r: r["total"])[:60] for k, d in B["cuentas"].items()}
    out = {"generado": dt.datetime.now().isoformat(timespec="seconds"), "base_generada": B["generado"], "meses": meses, "cerrado": B["cerrado"],
           "wacc": C.WACC, "eerr": {"base": {"total": tb, "mes": mb}, "optimo": {"total": to, "mes": mo}},
           "palancas": [{"id": p["id"], "prop": p["prop"], "t": p["t"], "linea": p["linea"], "pl_mes": [round(x, 4) for x in p["pl"]],
                         "capital_mes": [round(x, 3) for x in p["capital"]], "eva_ej27": eva_pal[p["id"]], "capital_fin": cap_fin[p["id"]]} for p in pal],
           "eva_palancas_ej27": round(sum(eva_pal.values()), 4), "eva_palancas_anual_pleno": round(sum(SP.EVA_ANUAL.values()) + sum(p["eva"] or 0 for h in json.load(open(DAT / "unidades.json", encoding="utf-8"))["optimos"].values()
                                                                      for p in h["palancas"] if p["grupo"] in ("compra", "financiacion"))
                                              - C.WACC * sum(p["capital"][-1] for p in pal), 4),
           "caja": cj, "solvencia": sv, "arbol": arb, "cuentas": cuentas,
           "metodo": __doc__}
    DAT.mkdir(exist_ok=True)
    (DAT / "presupuesto.json").write_text(json.dumps(out, ensure_ascii=False, default=float), encoding="utf-8")
    return out


if __name__ == "__main__":
    o = generar()
    for k in ("base", "optimo"):
        t = o["eerr"][k]["total"]
        print(k, {x: round(t[x], 2) for x in ("Ventas", "margen_bruto", "Gastos: variable", "resultado")})
    print("EVA palancas EJ27", o["eva_palancas_ej27"], "anual pleno", o["eva_palancas_anual_pleno"])
    for k in ("base", "optimo_sin_renovar", "optimo", "optimo_mitad"):
        print(k, o["caja"][k]["minimo"], "días bajo mínimo", o["caja"][k]["dias_bajo_minimo"], "faltante", o["caja"][k]["faltante_max_vs_minimo"])
    print("Z″", o["solvencia"].get("ej26", {}).get("z"), o["solvencia"].get("ej27_base", {}).get("z"), o["solvencia"].get("ej27_optimo", {}).get("z"))
