"""Presupuesto con EVA positivo: cada palanca llevada a las partidas del presupuesto por organigrama donde actúa, con su área, su
responsable, su efecto mes a mes y su factibilidad, y el puente del EVA repetible desde los 12 meses del ROIC negativo (USD).

Reglas: sólo se mueve lo que se puede mover (sin subir precios de lista donde la demanda es elástica, sin deuda bancaria nueva, sin
alargar el plazo de Corteva); lo no repetible (remedición, intereses, tenencia, licuación) no se presupuesta como palanca.
Factibilidad: alta = depende de una decisión interna y hay evidencia medida en el ERP; media = depende de la reacción de clientes o
de un tercero; baja = requiere una decisión estructural del Directorio y tiempo.

    python -X utf8 -m plan_valor.eva_positivo      -> plan_valor/datos/eva_positivo.json
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import pathlib

import numpy as np

AQUI = pathlib.Path(__file__).parent
DAT = AQUI / "datos"
T = 0.35
PLAZAS_SERV = {"Piedritas", "Venado Tuerto", "General Villegas", "Teodelina", "Rufino", "Arias", "Marcos Juárez", "Chovet", "Villa Dolores",
               "C. F.", "Comercios Centro", "Logística de abastecimiento", "Comercialización sin sucursal"}
CENTRALES = {"Dirección y administración", "Créditos y cobranzas", "Tesorería y servicios de SFC", "TIC y RRHH", "Compras"}
PLAZAS_CONVERTIR = {"Marcos Juárez", "General Villegas", "Teodelina"}
REGLA = {   # palanca → (filtro de partidas, línea, factibilidad, por qué)
    "atencion": (lambda p: p["tipo"] == "cuenta" and p.get("linea") == "Gastos: variable" and p["entidad"] in PLAZAS_SERV, "Gastos: variable", "media",
                 "Depende de que los clientes chicos acepten el pedido mínimo o el retiro (escenario central: se pierde el 15 % de los pedidos chicos)."),
    "compra": (lambda p: p["tipo"] in ("cliente", "nuevos") and p.get("rubro") in ("Fitosanitarios", "Fertilizantes"), "Costo de ventas", "media",
               "Depende de que el proveedor acepte otro costo o plazo; la lista de 90 productos está medida en el ERP."),
    "z41": (lambda p: p["tipo"] in ("cliente", "nuevos") and p.get("rubro") in ("Fitosanitarios", "Semillas"), "Costo de ventas", "media",
            "Depende de Corteva; nunca a costa de perder la tasa 0."),
    "granos": (lambda p: p["tipo"] == "cuenta" and p["entidad"] == "Granos" and p.get("linea") == "Ventas", "Ventas", "media",
               "Depende de captar el 15 % de los clientes de insumos que no entregan; sin riesgo de precio si el canje se cubre en el día."),
    "backoffice": (lambda p: p["tipo"] == "cuenta" and p.get("linea") == "Gastos: fijo" and p["entidad"] in CENTRALES, "Gastos: fijo", "media",
                   "Decisión interna (23 → 16 personas); requiere automatizar procesos antes de reducir dotación."),
    "plazas": (lambda p: p["tipo"] == "cuenta" and p.get("linea") in ("Gastos: fijo", "Gastos: variable") and p["entidad"] in PLAZAS_CONVERTIR,
               "Gastos: fijo", "baja", "Decisión estructural del Directorio: convertir a punto de retiro o cerrar, con riesgo de perder clientes."),
}
# EVA anual a régimen de cada palanca (después de impuestos), el mismo del puente
# atención, granos, back office y plazas: supuestos de la consultoría (plan_valor/supuestos_palancas.py); compra y Z41 se leen de
# unidades.json en generar() (antes 0,226 y 0,067 escritos a mano), igual que en plan_valor/presupuesto.py
from plan_valor import supuestos_palancas as _SP
ANUAL = {"atencion": _SP.EVA_ANUAL["atencion"], "compra": 0.226, "granos": _SP.EVA_ANUAL["granos"], "z41": 0.067,
         "backoffice": _SP.EVA_ANUAL["backoffice"], "plazas": _SP.EVA_ANUAL["plazas"]}


def _anual_de_unidades() -> None:
    """Compra y Corteva Z41 con el EVA de las palancas de plan_valor/datos/unidades.json (los mismos grupos que presupuesto.py)."""
    try:
        op = json.load(open(DAT / "unidades.json", encoding="utf-8"))["optimos"]
    except Exception:  # noqa: BLE001 — sin unidades.json quedan los valores medidos el 22/11/2026
        return
    g = lambda G: sum(p["eva"] or 0 for h in op.values() for p in h["palancas"] if p["grupo"] == G)  # noqa: E731
    ANUAL["compra"], ANUAL["z41"] = round(g("compra"), 4), round(g("financiacion"), 4)
CAPITAL = {"stock": ("Compras y Logística de abastecimiento", "alta", "Decisión interna: comprar contra pedido y metas mensuales de stock por rubro."),
           "cobro": ("Créditos y cobranzas", "media", "Depende de la conducta de pago de los clientes; requiere límites cargados en el ERP.")}


def generar() -> dict:
    import config as C
    import presupuesto_org as PO
    _anual_de_unidades()
    PR = json.load(open(DAT / "presupuesto.json", encoding="utf-8"))
    RC = json.load(open(DAT / "roic_causas.json", encoding="utf-8"))
    P, V, aj, hc = PO._calc()
    meses = P["meta"]["meses"]
    resp_de = {}
    # personas del organigrama para nombrar al responsable
    try:
        from organizacion import personas
        resp_de = {x["id"]: (x.get("nombre"), x.get("puesto")) for x in personas()}
    except Exception:
        pass
    partidas_out = []
    por_area = collections.defaultdict(lambda: {"ej27": 0.0, "regimen": 0.0, "palancas": set(), "responsable": None})
    for pal in PR["palancas"]:
        pid = pal["id"]
        if pid not in REGLA:
            continue
        filtro, linea, fact, porque = REGLA[pid]
        ps = [p for p in P["partidas"] if p["id"] in V and filtro(p)]
        base = np.array([np.abs(np.asarray(V[p["id"]].get(linea, np.zeros(12)), float)).sum() for p in ps])
        if not len(ps) or base.sum() == 0:
            continue
        w = base / base.sum()
        pl = np.asarray(pal["pl_mes"], float) * 1e6           # USD por mes antes de impuesto (favorable)
        reg = ANUAL[pid] / (1 - T) * 1e6                          # a régimen: efecto anual antes de impuesto (no el último mes × 12: Granos es estacional)
        orden = np.argsort(-w)
        for i in orden[:60]:
            p = ps[i]
            d = (pl * w[i]).tolist()
            partidas_out.append({"palanca": pid, "titulo": pal["t"], "partida": p["id"], "entidad": p["entidad"], "linea": linea,
                                 "detalle": p.get("detalle"), "nodo": p["nodo"], "responsable": (resp_de.get(p["nodo"]) or (p["nodo"], None))[0],
                                 "ej27": float(sum(d)), "regimen": float(reg * w[i]), "mes": d, "factibilidad": fact})
        for i in range(len(ps)):
            a = por_area[(ps[i]["entidad"], ps[i]["nodo"])]
            a["ej27"] += float(pl.sum() * w[i]); a["regimen"] += float(reg * w[i]); a["palancas"].add(pal["t"])
            a["responsable"] = (resp_de.get(ps[i]["nodo"]) or (ps[i]["nodo"], None))[0]
    areas = sorted(({"entidad": e, "nodo": n, "responsable": v["responsable"], "ej27_usd": v["ej27"], "regimen_usd": v["regimen"],
                     "palancas": sorted(v["palancas"])} for (e, n), v in por_area.items()), key=lambda r: -r["regimen_usd"])
    capital = []
    for pal in PR["palancas"]:
        if pal["id"] in CAPITAL:
            area, fact, porque = CAPITAL[pal["id"]]
            capital.append({"palanca": pal["id"], "titulo": pal["t"], "area": area, "capital_fin_musd": pal["capital_fin"], "factibilidad": fact, "por_que": porque,
                            "eva_anual_musd": -pal["capital_fin"] * C.WACC})
    # puente del EVA repetible: 12 meses del ROIC negativo → con las palancas a régimen
    e = RC["empresa"]
    pasos = [{"t": "EVA repetible 12 meses a " + e["ym"], "usd_m": e["eva_rep"], "total": True}]
    nopat = e["nopat_rep"]
    K = e["K"]
    regimen_pl = {p["id"]: p["pl_mes"][-1] * 12 for p in PR["palancas"]}
    nombres = {p["id"]: p["t"] for p in PR["palancas"]}
    fact_de = {k: v[2] for k, v in REGLA.items()} | {k: v[1] for k, v in CAPITAL.items()}
    for pid in ("atencion", "compra", "granos", "z41", "backoffice", "plazas"):
        v = ANUAL[pid]
        pasos.append({"t": nombres.get(pid, pid), "usd_m": v, "palanca": pid, "factibilidad": fact_de.get(pid)})
        nopat += v
    dK = sum(-p["capital_fin"] for p in PR["palancas"] if p["id"] in CAPITAL)
    for p in PR["palancas"]:
        if p["id"] in CAPITAL:
            pasos.append({"t": p["t"] + " (menos capital)", "usd_m": -p["capital_fin"] * e["wacc"], "palanca": p["id"], "factibilidad": fact_de.get(p["id"])})
    K2 = K - dK
    eva2 = nopat - e["wacc"] * K2
    pasos.append({"t": "EVA repetible con las palancas", "usd_m": eva2, "total": True})
    # factibilidad: sólo lo de factibilidad alta, alta + media, todo
    def eva_con(fs):
        n_, k_ = e["nopat_rep"], K
        for s_ in pasos[1:-1]:
            if s_.get("factibilidad") in fs:
                if s_["palanca"] in CAPITAL:
                    k_ -= -next(p["capital_fin"] for p in PR["palancas"] if p["id"] == s_["palanca"])
                else:
                    n_ += s_["usd_m"]
        return {"nopat": n_, "K": k_, "roic": n_ / k_, "eva": n_ - e["wacc"] * k_}
    escen = {"solo_alta": eva_con({"alta"}), "alta_y_media": eva_con({"alta", "media"}), "todo": eva_con({"alta", "media", "baja"})}
    mitad = {"nopat": e["nopat_rep"] + (nopat - e["nopat_rep"]) / 2, "K": K - dK / 2}
    mitad["roic"], mitad["eva"] = mitad["nopat"] / mitad["K"], mitad["nopat"] - e["wacc"] * mitad["K"]
    escen["todo_a_la_mitad"] = mitad
    out = {"generado": dt.datetime.now().isoformat(timespec="seconds"), "moneda": "USD", "ventana": e["ym"], "wacc": e["wacc"],
           "empresa": e, "puente": pasos, "roic_con_palancas": nopat / K2, "K_con_palancas": K2, "eva_con_palancas": eva2,
           "escenarios": escen, "areas": areas, "partidas": partidas_out, "capital": capital,
           "no_presupuestable": [c for c in RC["causas"] if not c["repetible"]],
           "no_recurrentes_estructura": (RC.get("cuentas") or {}).get("Estructura (TC real de EJ26)", [])[:6],
           "metodo": __doc__}
    DAT.mkdir(exist_ok=True)
    (DAT / "eva_positivo.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return out


if __name__ == "__main__":
    o = generar()
    for p in o["puente"]:
        print(f"  {p['t'][:70]:70s} {p['usd_m']:+.2f}  {p.get('factibilidad') or ''}")
    print(f"ROIC repetible con palancas {o['roic_con_palancas']:.1%} contra WACC {o['wacc']:.1%}; K {o['K_con_palancas']:.1f}")
    for k, v in o["escenarios"].items():
        print(f"  {k:16s} ROIC {v['roic']:.1%} EVA {v['eva']:+.2f}")
    print("áreas:", [(a["entidad"], a["responsable"], round(a["regimen_usd"] / 1e6, 3)) for a in o["areas"][:8]])
