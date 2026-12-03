"""¿Por qué DESAB sigue creciendo si el capital nuevo rinde menos que el WACC? (pedido de JPR del 02/12/2026).

Venta y EVA por ejercicio (EJ13–EJ26), el EVA abierto en sus siete maneras de calcularlo, el RONIC, quién financió el crecimiento,
cómo se movió el WACC y las razones medidas por las que la actividad crece aunque no cree valor.

Todo sale del EVA OFICIAL del 01/12/2026 (rentabilidad/roic_descompuesto.json: una sola fecha, una sola deuda, sin tope de D/PN) a
través del modelo de pentagono/formacion_valor.py (mismas entradas, promedios de 12 meses de capital_empleado.py), así que cada cifra
coincide con #/formacion-valor y con el EVA oficial. No calcula nada propio que pueda divergir: sólo reordena y explica.
"""
from __future__ import annotations

from . import formacion_valor as FV

T = 0.35


def _n(x, d=1):
    """Número en castellano: coma decimal, punto de miles, signo menos tipográfico."""
    t = f"{abs(x):,.{d}f}".replace(",", "§").replace(".", ",").replace("§", ".")
    return ("−" if x < 0 and float(t.replace(".", "").replace(",", ".")) != 0 else "") + t


def _f(x, n=6):
    return None if x is None else round(float(x), n)


def _ronic(a, b, campo):
    """RONIC entre dos ejercicios: ΔNOPAT ÷ Δcapital. None si el capital no creció lo suficiente para que el cociente tenga sentido."""
    dk = b["K"] - a["K"]
    if abs(dk) < 0.5:
        return None
    return (b[campo] - a[campo]) / dk


def _ejercicio(pid: str) -> dict:
    e = FV.entradas(pid)
    r = FV.modelo(e)
    v, K, Kb, pn = r["ventas"], r["K"], r["Kb"], r["pnop"]
    ok_pn = pn > 1e-6
    cargo_pn = max(pn, 0.0) * r["ke"] if r["ke"] is not None else 0.0
    cargo_b = r["iB"] * (1 - T)
    cargo_p = r["iP"] * (1 - T)
    causas = [{"nombre": c["nombre"], "grupo": c["grupo"], "nopat": c["nopat"]} for c in r["causas"]]
    # las siete maneras de calcular el EVA: todas tienen que dar el mismo número
    m = [
        {"id": "m1", "nombre": "Resultado menos cargo", "formula": "EVA = NOPAT − WACC × capital",
         "op": f"{_n(r['nopat'], 3)} − {_n(r['wacc'] * 100, 2)} % × {_n(K, 2)}", "valor": r["nopat"] - r["wacc"] * K,
         "lectura": "La más directa: lo que ganó la operación después de impuestos menos lo que cuesta el capital que usó."},
        {"id": "m2", "nombre": "Spread por capital", "formula": "EVA = (ROIC − WACC) × capital",
         "op": f"({_n(r['roic'] * 100, 2)} % − {_n(r['wacc'] * 100, 2)} %) × {_n(K, 2)}", "valor": (r["roic"] - r["wacc"]) * K,
         "lectura": "Muestra que el signo lo da el spread y el tamaño lo da el capital: crecer con spread negativo agranda la pérdida."},
        {"id": "m3", "nombre": "Margen contra rotación", "formula": "EVA = venta × (margen NOPAT − WACC ÷ rotación)",
         "op": f"{_n(v, 1)} × ({_n(r['margen'] * 100, 2)} % − {_n(r['wacc'] * 100, 2)} % ÷ {_n(v / K, 2)})", "valor": v * (r["margen"] - r["wacc"] / (v / K)),
         "lectura": "Cada dólar vendido deja el margen y consume capital por WACC ÷ rotación. La diferencia, por la venta, es el EVA."},
        {"id": "m4", "nombre": "La mirada del dueño", "formula": "EVA = (ROE económico − Ke) × patrimonio operativo",
         "op": (f"({_n(r['roe'] * 100, 2)} % − {_n(r['ke'] * 100, 2)} %) × {_n(pn, 2)}" if ok_pn and r["roe"] is not None else "patrimonio operativo ≤ 0: no hay ROE; se lee en dólares"),
         "valor": (r["roe"] - r["ke"]) * pn if ok_pn and r["roe"] is not None else None,
         "lectura": "El dueño gana el ROE y exige el Ke. La deuda barata sube el ROE pero también sube el Ke."},
        {"id": "m5", "nombre": "Sobre el activo bruto", "formula": "EVA = (ROA operativo − WACC bruto) × usos brutos",
         "op": f"({_n(r['roa'] * 100, 2)} % − {_n(r['wacc_b'] * 100, 2)} %) × {_n(Kb, 2)}", "valor": (r["roa"] - r["wacc_b"]) * Kb,
         "lectura": "Pone a los proveedores sin costo como fuente a 0 %: el activo completo contra la mezcla completa de fuentes."},
        {"id": "m6", "nombre": "Negocio más macro", "formula": "EVA = EVA repetible + resultado de la macro",
         "op": f"{_n(r['eva_rep'], 3)} + {_n(r['nopat'] - r['nopat_rep'], 3)}", "valor": r["eva_rep"] + (r["nopat"] - r["nopat_rep"]),
         "lectura": "Separa lo que el negocio puede repetir de lo que puso la macro (tenencia, remedición, licuación, intereses en pesos)."},
        {"id": "m7", "nombre": "Causa por causa", "formula": "EVA = Σ causas del NOPAT − cargo del patrimonio − intereses netos",
         "op": f"{_n(r['nopat'], 3)} − {_n(cargo_pn, 3)} − {_n(cargo_b, 3)} − {_n(cargo_p, 3)}", "valor": r["nopat"] - cargo_pn - cargo_b - cargo_p,
         "lectura": "Cada causa del margen suma o resta, y cada fuente cobra su parte: bancos, proveedores con costo y el dueño."},
    ]
    for x in m:
        x["valor"] = _f(x["valor"])
    vals = [x["valor"] for x in m if x["valor"] is not None]
    kc = {c["id"]: c["valor"] for c in r["ke_comp"]}
    return {
        "id": pid, "ej": int(pid[2:]) + 2000, "ventas": v, "K": K, "Kb": Kb, "pnop": pn, "bc": e["bc"], "pc": e["pc"], "ps": e["ps"],
        "t0": e["t0"], "dg": e["dg"], "af": e["af"], "pn_contable": e["pn"],
        "nopat": r["nopat"], "nopat_rep": r["nopat_rep"], "macro": r["nopat"] - r["nopat_rep"],
        "margen": r["margen"], "margen_rep": r["margen_rep"], "rotacion": v / K if K else None, "dias_capital": K / v * 365 if v else None,
        "roic": r["roic"], "roic_rep": r["roic_rep"], "roa": r["roa"], "roe": r["roe"], "roe_rep": r["roe_rep"],
        "wacc": r["wacc"], "wacc_b": r["wacc_b"], "ke": r["ke"], "ku": r["ku"], "kd_neto": r["kd_neto"], "de": r["de_raw"],
        "kB_neto": e["kB"] * (1 - T), "ip_neto": e["ip"] * (1 - T), "rf": e["rf"], "embi": e["embi"], "erp": e["erp"],
        "p_neg": kc.get("p_neg"), "p_fin": (kc.get("p_fin_b") or 0) + (kc.get("p_fin_p") or 0) if r["ke"] is not None else None,
        "primas": e["tam"] + e["ili"],
        "w_pn": pn / K if K else None, "w_bc": e["bc"] / K if K else None, "w_pc": e["pc"] / K if K else None,
        "cargo": r["cargo"], "cargo_pn": cargo_pn, "cargo_b": cargo_b, "cargo_p": cargo_p,
        "eva": r["eva"], "eva_rep": r["eva_rep"], "causas": causas, "metodos": m,
        "metodos_cierran": bool(vals) and max(vals) - min(vals) < 1e-6,
        "bonif": next((c["nopat"] for c in causas if c["nombre"].startswith("Servicios")), 0.0),
        "estructura": next((c["nopat"] for c in causas if c["nombre"].startswith("Estructura")), 0.0),
    }


def calcular() -> dict:
    ids = [p["id"] for p in FV.periodos() if p["tipo"] == "ej"]
    S = [_ejercicio(i) for i in ids]
    for i, x in enumerate(S):
        a1 = S[i - 1] if i >= 1 else None
        a3 = S[i - 3] if i >= 3 else None
        x["g_ventas"] = x["ventas"] / a1["ventas"] - 1 if a1 and a1["ventas"] else None
        x["ronic1"] = _ronic(a1, x, "nopat") if a1 else None
        x["ronic3"] = _ronic(a3, x, "nopat") if a3 else None
        x["ronic3_rep"] = _ronic(a3, x, "nopat_rep") if a3 else None
        x["dK"] = x["K"] - a1["K"] if a1 else None
    a, b = S[0], S[-1]
    dK = b["K"] - a["K"]
    dKb = b["Kb"] - a["Kb"]
    fuentes = [  # quién financió el crecimiento del activo operativo bruto, del primer al último ejercicio
        ("Proveedores con costo", b["pc"] - a["pc"], "ip_neto"), ("Proveedores sin costo", b["ps"] - a["ps"], None),
        ("Bancos con costo", b["bc"] - a["bc"], "kB_neto"), ("Préstamos a tasa 0", b["t0"] - a["t0"], None),
        ("Deudas fiscales y del giro", b["dg"] - a["dg"], None), ("Patrimonio operativo", b["pnop"] - a["pnop"], "ke")]
    fin = [{"nombre": n, "delta": d, "parte": d / dKb if dKb else None, "costo": b[k] if k else 0.0} for n, d, k in fuentes]
    tot = lambda c, desde=None: sum(x[c] for x in S if desde is None or x["ej"] >= desde)
    acum = {"nopat": tot("nopat"), "nopat_rep": tot("nopat_rep"), "macro": tot("macro"), "eva": tot("eva"), "eva_rep": tot("eva_rep"),
            "cargo": tot("cargo"), "cargo_pn": tot("cargo_pn"), "intereses": tot("cargo_b") + tot("cargo_p")}
    ronic_total = (b["nopat"] - a["nopat"]) / dK if abs(dK) > 0.5 else None
    ronic_total_rep = (b["nopat_rep"] - a["nopat_rep"]) / dK if abs(dK) > 0.5 else None
    wacc_prom = sum(x["wacc"] * x["K"] for x in S) / sum(x["K"] for x in S)
    pos_nopat = sum(1 for x in S if x["nopat"] > 0)
    pos_eva = sum(1 for x in S if x["eva"] > 0)
    pos_rep = sum(1 for x in S if x["eva_rep"] > 0)
    gratis = sum(f["delta"] for f in fin if f["costo"] == 0.0)
    barato = sum(f["delta"] for f in fin if f["nombre"] != "Patrimonio operativo" and f["costo"])
    roe_mayor_kd = sum(1 for x in S if x["roe"] is not None and x["kd_neto"] is not None and x["roe"] > x["kd_neto"])
    razones = [
        {"id": "contable", "titulo": "Resultado contable y EVA",
         "dato": f"El NOPAT fue positivo en {pos_nopat} de {len(S)} ejercicios; el EVA, en {pos_eva}; el EVA repetible, en {pos_rep}.",
         "porque": "El estado de resultados no cobra el costo del patrimonio. El EVA agrega ese costo: por eso un año puede tener NOPAT positivo y EVA negativo."},
        {"id": "macro", "titulo": "Resultado del negocio y resultado de la macro",
         "dato": f"De {_n(acum['nopat'], 1)} M de NOPAT acumulado, {_n(acum['macro'], 1)} M vinieron de la macro (tenencia, remedición, licuación, intereses en pesos). Sin ella, el EVA acumulado es {_n(acum['eva_rep'], 1)} M en lugar de {_n(acum['eva'], 1)} M.",
         "porque": "En los años de inflación y brecha, el stock y la deuda en pesos generaron resultados de tenencia, remedición y licuación, que el EVA repetible separa."},
        {"id": "proveedores", "titulo": "Quién financió el crecimiento",
         "dato": f"Del aumento de {_n(dKb, 1)} M del activo operativo bruto, {_n(gratis, 1)} M lo pusieron fuentes sin costo y {_n(barato, 1)} M deuda con costo; el patrimonio operativo puso {_n(b['pnop'] - a['pnop'], 1)} M.",
         "porque": "Si el proveedor financia el stock y el crédito al cliente, el crecimiento pide menos aporte del dueño; el costo de esas fuentes entra en el WACC."},
        {"id": "palanca", "titulo": "ROE, costo de la deuda y Ke",
         "dato": f"El ROE económico le ganó al costo neto de la deuda en {roe_mayor_kd} de {sum(1 for x in S if x['roe'] is not None)} ejercicios con patrimonio positivo; contra el Ke ganó en {sum(1 for x in S if x['roe'] is not None and x['roe'] >= x['ke'])}.",
         "porque": "Mientras el ROIC supere al costo de la deuda, endeudarse sube el ROE. El Ke también sube con el endeudamiento; el EVA compara ROE contra Ke."},
        {"id": "bonif", "titulo": "Bonificaciones y volumen",
         "dato": f"Servicios y bonificaciones aportaron {_n(b['bonif'], 2)} M de NOPAT en el último ejercicio ({_n(b['bonif'] / b['nopat'] * 100 if b['nopat'] else 0, 0)} % del NOPAT); la estructura restó {_n(abs(b['estructura']), 2)} M.",
         "porque": "Los rebates de los proveedores dependen de cuánto se compra. El volumen comprado incide en el rebate que se cobra."},
        {"id": "ronic", "titulo": "Rendimiento del capital nuevo contra el WACC",
         "dato": (f"Del {a['id']} al {b['id']} el capital creció {_n(dK, 1)} M y el NOPAT {_n(b['nopat'] - a['nopat'], 2)} M: RONIC {_n(ronic_total * 100, 1)} % (repetible {_n(ronic_total_rep * 100, 1)} %) contra un WACC promedio de {_n(wacc_prom * 100, 1)} %."
                  if ronic_total is not None else "El capital casi no cambió entre puntas: no hay RONIC."),
         "porque": "El RONIC mide cuánto rindió el capital agregado; se compara con el WACC del mismo período."},
    ]
    return {
        "periodos": ids, "serie": S, "desde": a["id"], "hasta": b["id"],
        "crecimiento": {"ventas": b["ventas"] - a["ventas"], "ventas_x": b["ventas"] / a["ventas"] if a["ventas"] else None,
                        "K": dK, "Kb": dKb, "nopat": b["nopat"] - a["nopat"], "nopat_rep": b["nopat_rep"] - a["nopat_rep"],
                        "ronic": ronic_total, "ronic_rep": ronic_total_rep, "wacc_prom": wacc_prom, "financiamiento": fin},
        "acumulado": acum, "razones": razones,
        "controles": {"metodos_cierran": all(x["metodos_cierran"] for x in S),
                      "eva_oficial": all(abs(x["eva"] - (FV.entradas(x["id"])["oficial"].get("eva") or x["eva"])) < 5e-4 for x in S)},
        "fuente": "rentabilidad/roic_descompuesto.json (EVA oficial del 01/12/2026) a través de pentagono/formacion_valor.py; capital: capital_empleado.py, promedio de 12 meses",
    }


if __name__ == "__main__":
    d = calcular()
    for x in d["serie"]:
        print(x["id"], f"venta {x['ventas']:6.1f} K {x['K']:5.1f} ROIC {x['roic'] * 100:5.1f} WACC {x['wacc'] * 100:5.2f} EVA {x['eva']:6.2f} rep {x['eva_rep']:6.2f}",
              "RONIC3", None if x["ronic3"] is None else round(x["ronic3"] * 100, 1), "métodos", x["metodos_cierran"], [m["valor"] for m in x["metodos"]][:3])
    print(d["crecimiento"]); print(d["acumulado"]); print(d["controles"])
    for r in d["razones"]:
        print("-", r["titulo"], "|", r["dato"])
