"""Unidades de negocio por separado (fase 2): insumos (fitosanitarios, fertilizantes, semillas, varios), combustibles, granos y
servicios. Cada una con su historia, su composición (productos, clientes, proveedores) y sus puntos óptimos.

Dos lentes, dichas siempre por su nombre:
  · EVA completo de la unidad (12 meses móviles, EJ23 en adelante): pentagono/datos/negocios.json. Incluye estructura, licuación y
    remedición, y suma exacto a la empresa causa por causa. Es la cifra oficial de la unidad.
  · EVA de la operación (EJ11 en adelante, por factura): desab_bi eva_renglones.csv.gz con el costo efectivo medido (margen + interés de
    proveedores − WACC × capital de la factura). No incluye la estructura: sirve para ordenar productos y clientes dentro de la unidad.
Óptimo = dónde el EVA marginal deja de ser positivo, con las restricciones del libro de supuestos (precio fijo, caja, riesgo).

    python -X utf8 -m plan_valor.unidades [--extraer]      -> plan_valor/datos/unidades.json
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys

import numpy as np
import pandas as pd


def _wacc_of() -> float:
    from agentes.herramientas import wacc_oficial
    return wacc_oficial()

AQUI = pathlib.Path(__file__).parent
DAT = AQUI / "datos"
BI = __import__("rutas_datos").BI
NEG = AQUI.parent / "pentagono" / "datos" / "negocios.json"
HOJA = {"FITOSANITARIOS": "fito", "SEMILLAS": "sem", "FERTILIZANTES": "fert", "VARIOS": "var", "COMBUSTIBLES": "comb"}
NOMBRE = {"fito": "Fitosanitarios", "sem": "Semillas", "fert": "Fertilizantes", "var": "Varios", "comb": "Combustibles", "gra": "Granos",
          "serv": "Servicios", "ins": "Insumos agrícolas"}
RUBRO_ID = {1: "fito", 2: "fert", 3: "sem", 4: "var", 5: "comb"}
CORTEVA = (1, 37, 7678)
T = 0.35


# ------------------------------------------------------------------ datos
def extraer_compras():
    """Compras por ejercicio, rubro, proveedor y plan (FC y LI, ImporteTotalM2 = USD) desde la réplica de Clarion."""
    import clientes as C
    from clientes import analisis as AN
    # comprasitems.IdRubro viene en 0: el rubro se asigna por producto con el maestro de ventas (eva_renglones)
    sql = """SELECT YEAR(c.Fecha)+(MONTH(c.Fecha)>=7) ej, c.TipoCbte tipo, i.IdProducto art, c.IdProveedor prov, p.Descripcion nombre,
             c.IdCondCpra cond, SUM(i.ImporteTotalM2) usd
             FROM comprasitems i JOIN compras c ON c.IdTransaccion=i.IdTransaccion LEFT JOIN proveedores p ON p.IdProveedor=c.IdProveedor
             WHERE c.IdStatus<>0 AND c.TipoCbte IN ('FC','LI','NC') AND i.ImporteTotalM2>0 AND c.Fecha>='2022-07-01'
             GROUP BY 1,2,3,4,5,6"""
    r = AN._rows(C._ej_int, sql, 400000)
    DAT.mkdir(exist_ok=True)
    json.dump(r, open(DAT / "compras_prov.json", "w", encoding="utf-8"), ensure_ascii=False, default=str)
    return r


def _renglones() -> pd.DataFrame:
    x = pd.read_csv(BI / "costo" / "eva_renglones.csv.gz", sep=";", low_memory=False,
                    usecols=["ej", "f_mov", "id_cliente", "rubro_nombre", "unidad_negocio", "id_art", "articulo", "venta_usd", "costo_usd",
                             "margen_usd", "dias_stock", "dias_cobro", "dias_prov", "capital_dias", "interes_prov_usd", "cargo_capital", "eva_usd",
                             "pct_corteva", "plazo_pactado"])
    x["hoja"] = x.rubro_nombre.map(HOJA)
    x = x[x.hoja.notna() & (x.ej >= 2011)].copy()
    x["cap_bruto"] = (x.capital_dias + x.costo_usd * x.dias_prov) / 365       # USD-año de capital (stock + cobro)
    return x


def _renglones_actividad() -> pd.DataFrame:
    """EJ26 por factura con el costeo por actividad del motor de mix (actividades netas de recuperos y bonificaciones):
    eva_comp = EVA de la operación − actividades × (1 − t) + bonificaciones × (1 − t)."""
    sys.path.insert(0, str(BI.parent))
    import os
    antes = os.getcwd()
    os.chdir(BI.parent)                 # desab_bi lee sus datos con rutas relativas
    try:
        import analisis_motor_mix as MM
        x, B = MM._renglones()
        MM._lecturas(x, B)
    finally:
        os.chdir(antes)
    x["hoja"] = x.rubro_nombre.map(HOJA)
    x = x[x.hoja.notna()].copy()
    x["cap_bruto"] = (x.capital_dias + x.costo_usd * x.dias_prov) / 365
    x["chico"] = x.groupby("id_trans").venta_usd.transform("sum") < 1000        # factura de menos de 1.000 USD (umbral del motor de mix)
    # lo que gana la empresa si deja de atender al cliente: ahorra lo evitable de sus actividades y pierde su margen, bonificación y cargo
    x["valor_dejar"] = -x.eva_usd - x.bonif * (1 - T) + x.evitable * (1 - T)
    return x


# ------------------------------------------------------------------ historia por factura (EJ11 →)
def historia(x: pd.DataFrame) -> dict:
    def agg(g):
        v = g.venta_usd.sum()
        c = g.costo_usd.sum()
        return pd.Series({"ventas": v / 1e6, "margen": g.margen_usd.sum() / 1e6, "margen_pct": g.margen_usd.sum() / v if v else np.nan,
                          "interes_prov": g.interes_prov_usd.sum() / 1e6, "capital": g.cap_bruto.sum() / 1e6, "eva_operacion": g.eva_usd.sum() / 1e6,
                          "dias_cobro": np.average(g.dias_cobro, weights=g.venta_usd.clip(lower=1e-9)),
                          "dias_stock": np.average(g.dias_stock, weights=g.costo_usd.clip(lower=1e-9)) if c > 0 else np.nan,
                          "clientes": g.id_cliente.nunique(), "productos": g.id_art.nunique()})
    h = x.groupby(["hoja", "ej"]).apply(agg, include_groups=False).reset_index()
    out = {}
    for hj, g in h.groupby("hoja"):
        out[hj] = [{k: (round(float(v), 4) if isinstance(v, (float, np.floating)) else int(v)) for k, v in r.items() if k != "hoja"} for r in g.to_dict("records")]
    return out


# ------------------------------------------------------------------ EVA completo de la unidad (12 meses móviles)
def unidades_12m() -> dict:
    d = json.load(open(NEG, encoding="utf-8"))
    # la ventana de hoy es la del último mes PRESENTABLE del Pentágono (cerrado o cerrado por calendario), la misma de «ROIC por negocio»;
    # antes era la última con datos (un mes en cierre), y Unidades y ROIC por negocio mostraban cifras distintas (QA 2.0.0, 05/12/2026)
    try:
        _S = json.load(open(AQUI.parent / "pentagono" / "datos" / "serie.json", encoding="utf-8"))
        _pres = _S.get("ultimo_presentable")
    except Exception:  # noqa: BLE001
        _pres = None
    _hoy = next((w for w in d["ventanas"] if w["ym"] == _pres), d["ventanas"][-1])
    vent = [w for w in d["ventanas"] if (w["ym"].endswith("-06") and w["ym"] <= _hoy["ym"]) or w is _hoy]
    out = {"metodo": "pentagono/negocios.py: Σ unidades = empresa, causa por causa; WACC de la empresa (una sola tasa)", "ventanas": []}
    for w in vent:
        u = {}
        for grupo in ("unidades", "rubros"):
            for hj, v in (w["m12"].get(grupo) or {}).items():
                u[hj] = {k: (round(v[k], 4) if isinstance(v.get(k), float) else v.get(k)) for k in
                         ("ventas", "K", "nopat_rep", "nopat", "roic_rep", "roic", "spread_rep", "eva_rep", "eva", "margen_rep", "rotacion", "margen_minimo")}
                u[hj]["dias"] = {k: round(x, 1) for k, x in (v.get("dias") or {}).items()}
                u[hj]["causas"] = {k: round(x, 3) for k, x in (v.get("causas") or {}).items()}
                u[hj]["raiz"] = {k: round(x, 3) for k, x in (v.get("raiz") or {}).items()}
        out["ventanas"].append({"ym": w["ym"], "ej": w["ej"], "wacc": w["wacc"], "empresa": {"ventas": w["ventas_emp"], "K": w["K_emp"],
                                "roic": w["roic_emp"], "roic_rep": w["roic_rep_emp"]}, "unidades": u})
    return out


# ------------------------------------------------------------------ composición y óptimos dentro de cada unidad
def _ballena(serie: pd.Series) -> dict:
    """Curva ballena: EVA acumulado ordenando de mayor a menor. El pico es el conjunto óptimo; lo que sigue destruye."""
    s = serie.sort_values(ascending=False)
    acum = s.cumsum()
    n = len(s)
    pico = int(acum.values.argmax()) + 1 if n else 0
    puntos = sorted(set([0] + [int(round(n * q)) for q in np.linspace(0.02, 1, 50)]))
    return {"n": n, "pico_n": pico, "pico_eva": round(float(acum.max()) / 1e6, 4) if n else 0, "total_eva": round(float(s.sum()) / 1e6, 4),
            "destruyen_n": int((s < 0).sum()), "destruyen_eva": round(float(s[s < 0].sum()) / 1e6, 4),
            "curva": [{"pct": round(i / n, 3), "eva": round(float(acum.iloc[i - 1]) / 1e6, 4) if i else 0.0} for i in puntos if n]}


def composicion(x: pd.DataFrame, ej: int, wacc: float, col: str = "eva_usd") -> dict:
    """col: eva_usd (operación) o eva_comp (con actividades y bonificaciones, sólo EJ26)."""
    x = x.assign(eva=x[col])
    g0 = x[x.ej == ej]
    out = {}
    for hj, g in g0.groupby("hoja"):
        cob_med = float(np.average(g.dias_cobro, weights=g.venta_usd.clip(lower=1e-9)))
        # productos
        p = g.groupby(["id_art", "articulo"]).agg(ventas=("venta_usd", "sum"), margen=("margen_usd", "sum"), eva=("eva", "sum"),
                                                  capital=("cap_bruto", "sum"), clientes=("id_cliente", "nunique")).reset_index()
        p["margen_pct"] = p.margen / p.ventas.replace(0, np.nan)
        p["m_min"] = wacc * p.capital / p.ventas.replace(0, np.nan) / (1 - T)      # margen antes de impuesto que paga su capital
        p = p.sort_values("ventas", ascending=False)
        top = [{"art": int(r.id_art), "producto": str(r.articulo)[:40], "ventas": round(r.ventas / 1e6, 3), "margen_pct": round(r.margen_pct, 4),
                "m_min": round(r.m_min, 4), "eva": round(r.eva / 1e3, 1), "clientes": int(r.clientes)} for r in p.head(25).itertuples()]
        # clientes
        c = g.groupby("id_cliente").agg(ventas=("venta_usd", "sum"), margen=("margen_usd", "sum"), eva=("eva", "sum"),
                                        capital=("cap_bruto", "sum"), cob=("dias_cobro", lambda s: np.average(s, weights=g.loc[s.index, "venta_usd"].clip(lower=1e-9))))
        neg = c[c.eva < 0]
        causa = {}
        if "act_neta" in g:
            gn = g[g.id_cliente.isin(neg.index)]
            causa = {"actividades": round(float(gn.act_neta.sum()) * (1 - T) / 1e6, 4),
                     "actividades_en_pedidos_chicos": round(float(gn.act_neta[gn.chico].sum()) * (1 - T) / 1e6, 4),
                     "margen_mas_bonif": round(float((gn.margen_usd + gn.bonif).sum()) * (1 - T) / 1e6, 4),
                     "cargo_capital_neto": round(float((gn.cargo_capital - gn.interes_prov_usd * (1 - T)).sum()) / 1e6, 4),
                     "valor_de_dejarlos": round(float(gn.groupby("id_cliente").valor_dejar.sum().clip(lower=0).sum()) / 1e6, 4),
                     "clientes_que_conviene_dejar": int((gn.groupby("id_cliente").valor_dejar.sum() > 0).sum()),
                     "lectura": "Valor de dejarlos = lo evitable de sus actividades menos su margen, bonificación y cargo de capital, "
                                "sólo para los clientes donde da positivo. El resto se corrige con condiciones (pedido mínimo, retiro, cobro)."}
        # palanca sin tocar el precio: llevar a los clientes que destruyen al cobro mediano de la unidad
        exceso = ((neg.cob - cob_med).clip(lower=0) / 365 * neg.ventas)
        extra = {}
        if "act_neta" in g:
            extra = {"act_chicos_total": round(float(g.act_neta[g.chico].sum()) / 1e6, 4), "act_total": round(float(g.act_neta.sum()) / 1e6, 4),
                     "costo": round(float(g.costo_usd.sum()) / 1e6, 3)}
        out[hj] = {**extra,
            "ventas": round(g.venta_usd.sum() / 1e6, 3), "lente": col, "eva_operacion": round(g.eva_usd.sum() / 1e6, 4), "eva_lente": round(g.eva.sum() / 1e6, 4), "cobro_mediano": round(cob_med, 1),
            "productos_top": top, "productos": _ballena(p.set_index("id_art").eva),
            "productos_bajo_minimo": {"n": int((p.margen_pct < p.m_min).sum()), "ventas": round(float(p.ventas[p.margen_pct < p.m_min].sum()) / 1e6, 3),
                                      "eva": round(float(p.eva[p.margen_pct < p.m_min].sum()) / 1e6, 4)},
            "clientes": _ballena(c.eva),
            "clientes_destructores": {"n": int(len(neg)), "ventas": round(float(neg.ventas.sum()) / 1e6, 3), "eva": round(float(neg.eva.sum()) / 1e6, 4),
                                      "cobro_medio": round(float(np.average(neg.cob, weights=neg.ventas.clip(lower=1e-9))), 1) if len(neg) else None,
                                      "capital_por_cobro_largo": round(float(exceso.sum()) / 1e6, 3),
                                      "eva_si_cobran_a_la_mediana": round(float(exceso.sum()) * wacc / 1e6, 4), "causa": causa},
        }
    return out


def proveedores(compras: list[dict], fin: dict, mapa_art: dict) -> dict:
    if not compras:
        return {}
    c = pd.DataFrame(compras)
    c["usd"] = c.usd.astype(float) * np.where(c.tipo == "NC", -1, 1)       # NC de compras: importe positivo que resta
    c["nc"] = np.where(c.tipo == "NC", -c.usd, 0.0)
    c["hoja"] = c.art.astype(int).map(mapa_art).fillna("otros")
    c["grupo"] = np.where(c.prov.astype(int).isin(CORTEVA), "corteva", "resto")
    tasas = fin.get("tasas_plan", {})

    from financiamiento.medir import COND_SIN_FINANCIACION, COND_TASA_CERO

    def tasa(grp, cond):
        if int(cond) in COND_SIN_FINANCIACION or int(cond) in COND_TASA_CERO:
            return 0.0
        k = f"{grp}|{int(cond)}"
        return (tasas.get(k) or tasas.get(f"{grp}|grupo") or {}).get("tasa")
    out = {}
    for (hj, ej), g in c.groupby(["hoja", "ej"]):
        tot = g.usd.sum()
        bruto = g.usd[g.tipo != "NC"].sum()
        pv = g.groupby(["prov", "nombre", "grupo"]).usd.sum().sort_values(ascending=False)
        ncp = g.groupby("prov").nc.sum()
        plan = g[g.tipo != "NC"].groupby(["grupo", "cond"]).usd.sum().sort_values(ascending=False)
        out.setdefault(hj, {})[int(ej)] = {
            "compras": round(tot / 1e6, 3), "compras_brutas": round(bruto / 1e6, 3), "notas_credito": round(float(g.nc.sum()) / 1e6, 3),
            "proveedores": int(g.prov.nunique()),
            "corteva_pct": round(float(g.usd[g.grupo == "corteva"].sum() / tot), 4) if tot else 0,
            "top": [{"prov": int(p), "nombre": str(n)[:40], "grupo": gr, "usd": round(v / 1e6, 3), "pct": round(v / tot, 4),
                     "nc": round(float(ncp.get(p, 0)) / 1e6, 3)} for (p, n, gr), v in pv.head(10).items()],
            "hhi": round(float(((pv / tot) ** 2).sum()), 4) if tot else None,
            "planes": [{"grupo": gr, "cond": int(cd), "usd": round(v / 1e6, 3), "tasa": tasa(gr, cd)} for (gr, cd), v in plan.head(8).items()]}
    return out


# ------------------------------------------------------------------ granos y servicios (no están en las facturas de insumos)
def granos() -> dict:
    from agentes import herramientas as H
    out = {"informe": H.informe_granos({})}
    for f in ("b1_cuota_toneladas.json", "b2_propuesta.json"):
        p = __import__("rutas_datos").DOCS / "granos_propuesta" / f
        if p.exists():
            out[f.split(".")[0]] = json.load(open(p, encoding="utf-8"))
    return out


def servicios() -> dict:
    mm = json.load(open(BI / "costo" / "motor_mix.json", encoding="utf-8"))
    return {"cuentas_musd": {k: round(v, 3) for k, v in mm["servicios"].items()}, "nombres": mm.get("lecturas", {}).get("servicios_nombres") or {},
            "lectura": "Servicios es casi todo recupero de logística (cuentas 410501, 410502, 410106), marketing pagado por proveedores y "
                       "combustibles: su rentabilidad propia es chica. DESAT, drones y agricultura de precisión suman menos de 0,01 M."}


# ------------------------------------------------------------------ óptimos
def _p(t, eva, caja, riesgo, evidencia, grupo, fuente):
    return {"t": t, "eva": None if eva is None else round(float(eva), 4), "caja": None if caja is None else round(float(caja), 3),
            "riesgo": riesgo, "evidencia": evidencia, "grupo": grupo, "fuente": fuente}


def optimos(hist: dict, u12: dict, comp: dict, wacc: float, fin: dict, mm: dict) -> dict:
    """Palancas por unidad, con EVA anual después de impuestos (M USD), caja que libera (M USD) y riesgo. «grupo» marca las que se
    solapan: dentro de un grupo se suma sólo la mayor, así no hay doble conteo."""
    ult = u12["ventanas"][-1]["unidades"]
    ped = mm["palanca_pedidos"]["central"]["eva"] / 1e6                     # pedido mínimo, empresa, escenario central
    chicos_tot = sum((comp[h].get("act_chicos_total") or 0) for h in comp)
    out = {}
    for hj, cp in comp.items():
        u, cd = ult.get(hj) or {}, cp["clientes_destructores"]
        ca = cd.get("causa") or {}
        h = {r["ej"]: r for r in hist.get(hj, [])}
        st26 = h.get(2026, {}).get("dias_stock")
        serie = [r["dias_stock"] for e, r in h.items() if 2013 <= e <= 2026 and r.get("dias_stock") == r.get("dias_stock") and r.get("dias_stock") is not None]
        meta_st = float(np.percentile(serie, 25)) if serie else None
        cap_st = (cp.get("costo") or 0) / 365 * max(0.0, (st26 or 0) - (meta_st or 0)) if st26 and meta_st else 0.0
        pal = [
            _p("Pedido mínimo, consolidación y retiro en planta (servicio, no precio)",
               ped * (cp.get("act_chicos_total") or 0) / chicos_tot if chicos_tot else 0, 0.0,
               "Clientes que se van (escenario central: 15 % de los pedidos chicos)",
               f"Actividades en facturas de menos de 1.000 USD: {cp.get('act_chicos_total')} M; la empresa recupera {ped:.2f} M en el escenario central.",
               "servicio", "motor de mix (costo por actividad EJ26)"),
            _p("Dejar de atender a los clientes donde lo evitable supera lo que aportan", ca.get("valor_de_dejarlos"), 0.0,
               "Volumen; la estructura no baja sola (β⁻ 0,07)",
               f"{ca.get('clientes_que_conviene_dejar')} clientes; sólo se ahorra la parte evitable de sus actividades.", "servicio",
               "motor de mix + EVA por factura"),
            _p("Clientes que destruyen: cobro a la mediana de la unidad", cd["eva_si_cobran_a_la_mediana"], cd["capital_por_cobro_largo"],
               "Venta a plazo que se muda a la competencia", f"{cd['n']} clientes; cobran a {cd['cobro_medio']} días contra {cp['cobro_mediano']}.",
               "cobro", "EVA por factura (días de cobro reales)"),
            _p(f"Stock al cuartil favorable de su historia ({meta_st:.0f} días contra {st26:.0f})" if st26 and meta_st else "Stock al cuartil favorable",
               cap_st * wacc, cap_st, "Quiebre de stock en campaña", "Días de stock ponderados por costo, EJ13–EJ26.", "stock", "EVA por factura (kardex)"),
            _p("Productos debajo del margen mínimo que paga su capital: compra, plazo o stock", -min(cp["productos_bajo_minimo"]["eva"], 0), None,
               "El proveedor no acepta", f"{cp['productos_bajo_minimo']['n']} productos con {cp['productos_bajo_minimo']['ventas']} M de venta.",
               "compra", "EVA por factura"),
        ]
        out[hj] = {"eva_unidad_12m": u.get("eva"), "eva_rep_12m": u.get("eva_rep"), "roic_rep_12m": u.get("roic_rep"),
                   "margen_minimo": u.get("margen_minimo"), "eva_lente_ej26": cp["eva_lente"], "palancas": pal}
    z41 = next((p for p in fin["proveedores"]["2026"]["planes"] if p["grupo"] == "corteva" and p["cond"] == 39), None)
    kd = fin["cartera_hoy"]["tasa"]
    if z41:
        # El techo de Donaldson es negativo (valuacion/valor_solvencia.json): no hay deuda bancaria para reemplazar el plan, y pagar antes al
        # proveedor resta valor (la relación con Corteva vale 5–7 M de subsidio). Queda negociar la tasa: supuesto, 1 punto menos.
        ahorro = z41["saldo_equivalente"] * 0.01 * (1 - T)
        ev = (f"Saldo equivalente {z41['saldo_equivalente']:.1f} M al {z41['tasa']:.1%}. Reemplazarlo con bancos no es viable: el techo de deuda de "
              "Donaldson es negativo y pagar antes a los proveedores resta valor. Supuesto: 1 punto menos de tasa; 80 % fito y 20 % semillas.")
        out["fito"]["palancas"].append(_p("Corteva Z41: negociar la tasa del plan (sin deuda bancaria nueva ni pagar antes)", ahorro * 0.8, 0.0,
                                          "Que Corteva no acepte; nunca a costa de perder la tasa 0", ev, "financiacion", "financiamiento/medir.py + valuacion"))
        out["sem"]["palancas"].append(_p("Corteva Z41: negociar la tasa (parte semillas)", ahorro * 0.2, 0.0, "Igual que fito", ev, "financiacion",
                                         "financiamiento/medir.py + valuacion"))
    if "comb" in out:
        out["comb"]["palancas"].append(_p("Revisar el precio de combustibles: es la única demanda inelástica (−0,32)", 0.169 * 0.68 * (1 - T), None,
                                          "Competencia de estaciones; un solo proveedor (100 % de las compras a PAN AMERICAN ENERGY)",
                                          "+1 % de precio sobre 16,9 M baja la cantidad 0,32 %: margen +0,07 M después de impuestos. Validar con el mercado.",
                                          "precio", "valor/analisis a_elast"))
    gr = ult.get("gra") or {}
    out["gra"] = {"eva_unidad_12m": gr.get("eva"), "eva_rep_12m": gr.get("eva_rep"), "roic_rep_12m": gr.get("roic_rep"),
                  "palancas": [_p("Cuota de la cosecha de los clientes de insumos: originación cubierta, comisión y servicio", __import__("plan_valor.supuestos_palancas", fromlist=["x"]).EVA_ANUAL["granos"], None,
                                  "Sin riesgo de precio si se calza en el día (propuesta 28)",
                                  "Propuesta de granos del 16/11: 177 mil t hoy y 224 mil t en 26/27 con 15 % de captación de los 1.643 clientes que no entregan.",
                                  "escala", "DESAB/docs/granos_propuesta/b2_propuesta.json"),
                               _p("No arbitrar carry ni pronosticar spreads", 0.0, None, "Evita pérdidas como los −2,77 M de canjes sin cubrir",
                                  "Carry cubierto positivo el 0,3 % de los días 2020–26.", "riesgo", "informe de granos")],
                  "lectura": f"En el EVA oficial de la unidad (Σ = empresa) Granos da {(gr.get('eva') or 0):+.2f} M en 12 meses".replace(".", ",") + " porque lleva su estructura propia y una parte de la "
                             "central. Su estructura evitable es 0,69 M (propia + amortizaciones, medición por cereal del 27/11/2026; los 1,96 M del costeo cargaban IIBB sobre el valor del grano): EVA incremental " + f"{(0.563 - 0.694) * 0.65 - _wacc_of() * 0.952:+.2f}".replace(".", ",").replace("-", "−") + " M al WACC oficial, y la central (0,34 M) no desaparece si Granos "
                             "cierra. Para decidir crecer se usa el EVA incremental de la propuesta."}
    sv = ult.get("serv") or {}
    out["serv"] = {"eva_unidad_12m": sv.get("eva"), "eva_rep_12m": sv.get("eva_rep"), "roic_rep_12m": sv.get("roic_rep"),
                   "palancas": [_p("Cobrar el flete y la logística a quien la genera (dentro del pedido mínimo)", 0.0, None, "Se solapa con el pedido mínimo",
                                   "Actividades de logística 5,10 M contra recuperos 3,77 M en EJ26: 1,33 M sin recuperar.", "servicio", "motor de mix")],
                   "lectura": "Servicios es casi todo recupero de logística: no es una unidad para crecer por sí misma."}
    for v in out.values():
        por_grupo = {}
        for p in v["palancas"]:
            if p["eva"] is not None:
                por_grupo[p["grupo"]] = max(por_grupo.get(p["grupo"], 0.0), p["eva"])
        v["eva_palancas_sin_doble_conteo"] = round(sum(por_grupo.values()), 4)
        v["caja_palancas"] = round(sum((p["caja"] or 0) for p in v["palancas"]), 3)
    return out


def generar(extraer: bool = False) -> dict:
    import config as C
    wacc = float(C.WACC)
    compras = extraer_compras() if extraer or not (DAT / "compras_prov.json").exists() else json.load(open(DAT / "compras_prov.json", encoding="utf-8"))
    fin = json.load(open(AQUI.parent / "financiamiento" / "datos" / "costo_financiamiento.json", encoding="utf-8"))
    x = _renglones()
    hist = historia(x)
    u12 = unidades_12m()
    xa = _renglones_actividad()
    comp = {"EJ26": composicion(xa, 2026, wacc, "eva_comp"), "EJ26_operacion": composicion(x, 2026, wacc), "EJ27_parcial": composicion(x, 2027, wacc)}
    out = {"generado": dt.datetime.now().isoformat(timespec="seconds"), "wacc": wacc, "nombres": NOMBRE,
           "historia_operacion": hist, "unidad_12m": u12, "composicion": comp, "proveedores": proveedores(compras, fin, x.drop_duplicates("id_art").set_index("id_art").hoja.to_dict()),
           "granos": granos(), "servicios": servicios(),
           "optimos": optimos(hist, u12, comp["EJ26"], wacc, fin, json.load(open(BI / "costo" / "motor_mix.json", encoding="utf-8")))}
    DAT.mkdir(exist_ok=True)
    (DAT / "unidades.json").write_text(json.dumps(out, ensure_ascii=False, default=float), encoding="utf-8")
    return out


if __name__ == "__main__":
    o = generar("--extraer" in sys.argv)
    for hj, v in o["optimos"].items():
        print(hj, "EVA 12m", v["eva_unidad_12m"], "palancas", v["eva_palancas_sin_doble_conteo"], "caja", v["caja_palancas"])
        for p in v["palancas"]:
            print("    ", p["grupo"], p["eva"], p["caja"], p["t"][:70])
