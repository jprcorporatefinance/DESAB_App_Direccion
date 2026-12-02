"""Cómo se forma el valor en DESAB: flujograma ROE contra Ke (pedido de JPR del 01/12/2026).

Un solo modelo, con las definiciones coherentes acordadas el 01/12/2026:
  · todo es promedio de 12 meses del capital empleado (capital_empleado.py → datos/capital_empleado.json, «prom12»): capital,
    deuda y patrimonio en la misma fecha;
  · PN operativo = patrimonio neto − activos no operativos (comitente, sociedades, UTE, excedente de caja);
  · usos brutos = clientes + cheques + bienes de cambio + bienes de uso + caja operativa + otros + posición de IVA
                = PN operativo + bancos con costo + proveedores con costo + proveedores sin costo + préstamos a tasa 0 + deudas del giro;
  · costo de los bancos con costo = interés de toda la cartera (con la parte a tasa 0) ÷ la parte con costo;
  · D del Ke = bancos con costo + proveedores con costo, sin tope de D/PN desde el 01/12/2026 (parametros_capital.DE_MAX = None).

    ROA op = NOPAT ÷ usos brutos = margen NOPAT × rotación bruta
    ROE    = ROA op + Σ (ROA op − kⱼ·(1 − t)) · Dⱼ ÷ PN op                    (seis fuentes; las sin costo tienen k = 0)
    Ke     = Rf + EMBI + βpaís·βu·(1 − R²)·ERP + βpaís·βu·(1 − T)·D/PN·(1 − R²)·ERP + tamaño + iliquidez
    EVA    = (ROE − Ke)·PN op = (ROA op − WACC bruto)·usos brutos = (ROIC − WACC)·capital empleado = NOPAT − cargo

Fuentes del resultado: ejercicios = rentabilidad/roic_descompuesto.json (NOPAT oficial abierto en causas); 12 meses móviles =
datos/serie.json (motor.py, causas12). Mercado: Rf, ERP y EMBI de cada período (roic_descompuesto / serie.wacc_detalle);
parámetros estructurales de parametros_capital.py. No cambia el EVA oficial: lo concilia (la diferencia es la mezcla de fechas).
"""
from __future__ import annotations

import copy
import json
import pathlib

RAIZ = pathlib.Path(__file__).resolve().parents[1]
DATOS = pathlib.Path(__file__).resolve().parent / "datos"
TOL = 1e-6

REP = ["Margen insumos a reposición", "Margen granos", "Servicios y bonificaciones", "Estructura (TC real de EJ26)", "Financiación de proveedores"]
NOREP = ["Tenencia de stock", "Remedición en pesos", "Intereses en pesos", "Licuación de estructura", "Provisión de rebates al cierre"]
USOS = [("Clientes", "Clientes"), ("Cheques de clientes en cartera", "Cheques en cartera"), ("Bienes de cambio", "Stock"),
        ("Bienes de uso", "Bienes de uso"), ("Caja operativa", "Caja operativa"), ("Otros activos operativos", "Otros activos"),
        ("Posición de IVA", "Posición de IVA")]
FUENTES = [("pn", "Patrimonio operativo"), ("bc", "Bancos con costo"), ("pc", "Proveedores con costo"), ("ps", "Proveedores sin costo"),
           ("t0", "Préstamos a tasa 0"), ("dg", "Deudas fiscales y del giro")]

F_CE = "Mayor de Clarion por capital_empleado.py: promedio de 12 meses de los saldos mensuales en USD (dólar de cierre de cada mes)"
F_EJ = "rentabilidad/roic_descompuesto.json: NOPAT oficial del ejercicio abierto en causas (resultado repetible y no repetible)"
F_12 = "datos/serie.json (motor.py): suma de 12 meses de cada causa del resultado"


def _j(p: pathlib.Path):
    return json.loads(p.read_text(encoding="utf-8"))


def _cache():
    """Lee los tres archivos una vez por cambio de fecha de modificación."""
    fs = [RAIZ / "rentabilidad" / "roic_descompuesto.json", DATOS / "serie.json", DATOS / "capital_empleado.json"]
    clave = tuple(f.stat().st_mtime if f.exists() else 0 for f in fs)
    if _cache.__dict__.get("clave") != clave:
        roic = _j(fs[0])
        roic = roic["filas"] if isinstance(roic, dict) else roic
        _cache.__dict__.update(clave=clave, ej={r["ej"]: r for r in roic}, serie=_j(fs[1]), ce={m["ym"]: m for m in _j(fs[2])["meses"]})
    return _cache.__dict__


def _par():
    import sys
    sys.path.insert(0, str(RAIZ))
    import parametros_capital as PC
    return PC


# ------------------------------------------------------------------ períodos
def periodos() -> list[dict]:
    C = _cache()
    s = C["serie"]
    out = [{"id": f"EJ{e % 100:02d}", "tipo": "ej", "ym": f"{e}-06", "titulo": f"Ejercicio {e - 1}/{e % 100:02d} (jul-{(e - 1) % 100:02d} a jun-{e % 100:02d})"}
           for e in sorted(C["ej"]) if 2013 <= e and f"{e}-06" in C["ce"] and (C["ce"][f"{e}-06"]["prom12"].get("K usos") is not None)]
    tope = s.get("ultimo_presentable") or s.get("ultimo")
    w = s.get("wacc_detalle", {})
    for f in s["meses"]:
        m = f["ym"]
        if m < "2015-07" or m > tope or m not in w or m not in C["ce"] or C["ce"][m]["prom12"].get("K usos") is None:
            continue
        out.append({"id": m, "tipo": "12m", "ym": m, "titulo": f"12 meses a {_mes(m)}"})
    return out


_MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def _mes(ym: str) -> str:
    return f"{_MESES[int(ym[5:7]) - 1]}-{ym[2:4]}"


# ------------------------------------------------------------------ entradas de un período
def entradas(pid: str) -> dict:
    C = _cache()
    PC = _par()
    P = PC.valores()
    T = float(P["T"])
    if pid.upper().startswith("EJ"):
        e = 2000 + int(pid[2:])
        r = C["ej"][e]
        ym = f"{e}-06"
        K = float(r["K"])
        rep = {c: float(r["rep"][c]) * K / (1 - T) for c in REP}
        norep = {c: float(r["norep"].get(c) or 0.0) * K / (1 - T) for c in NOREP}
        ventas, kd_tot, ip = float(r["ventas"]), float(r["kd"]), float(r["i_prov"])
        rf, erp, embi = float(r["rf"]), float(r["erp"]), float(r["embi"])
        of = {"roic": r.get("roic"), "wacc": r.get("wacc"), "eva": r.get("eva"), "eva_rep": r.get("eva_rep"), "ke": r.get("ke"), "K": K}
        f_res, f_merc = F_EJ, ("Rf y ERP del ejercicio: tabla cargada a mano en roic_descompuesto.py (UST 10 años promedio jul–jun, FRED DGS10; "
                               "ERP implícita de Damodaran al 1/1), marcada «EJ26 estimado»; EMBI: promedio del ejercicio, riesgo_pais_largo.csv (JP Morgan)")
        f_kd = r.get("fuente_kd") or ""
        f_ip = r.get("fuente_prov") or ""
    else:
        ym = pid
        s = C["serie"]
        f = next(x for x in s["meses"] if x["ym"] == ym)
        w = s["wacc_detalle"][ym]
        K = float(f["K_p"])
        rep = {c: float(f["causas12"].get(c) or 0.0) for c in REP}
        norep = {c: float(f["causas12"].get(c) or 0.0) for c in NOREP}
        ventas = float(f["ventas"])
        t0p = -float(C["ce"][ym]["prom12"].get("Préstamos a tasa 0") or 0.0)
        bcp = float(C["ce"][ym]["prom12"].get("Deudas financieras con costo") or 0.0)
        if w.get("kd_promedio") is not None:
            kd_tot = float(w["kd_promedio"])
        else:                                   # sin apertura de la tasa 0: «kd» es la tasa de la parte con costo
            kd_tot = float(w["kd"]) * bcp / (bcp + t0p) if bcp + t0p > 1e-9 else float(w["kd"])
        ip = float(w.get("i_prov") or C["ce"][ym]["prom12"].get("tasa proveedores con costo") or 0.0)
        rf, erp, embi = float(w["rf"]), float(w["erp"]), float(w["embi"])
        of = {"roic": f.get("roic"), "wacc": f.get("wacc"), "eva": f.get("eva"), "eva_rep": f.get("eva_rep"), "ke": w.get("ke"), "K": K}
        f_res, f_merc = F_12, "Rf, ERP y EMBI del período: serie.json → wacc_detalle (motor.py), mismas fuentes que el EVA mensual"
        f_kd, f_ip = "costo efectivo medido de la cartera de préstamos (wacc_detalle)", "tasa de los planes de compra con interés (capital_empleado.py)"
    x = C["ce"][ym]["prom12"]
    usos = {k: float(x.get(k) or 0.0) for k, _ in USOS}
    pn = float(x["Patrimonio neto"])
    af = -float(x.get("Activos no operativos") or 0.0)
    bc = float(x.get("Deudas financieras con costo") or 0.0)
    pc = float(x.get("Proveedores con costo") or 0.0)
    ps = -float(x.get("Proveedores sin costo") or 0.0)
    t0 = -float(x.get("Préstamos a tasa 0") or 0.0)
    dg = -float(x.get("Deudas fiscales y otras del giro") or 0.0)
    kB = (bc + t0) * kd_tot / bc if bc > 1e-9 else kd_tot
    no_op = {k.replace("no_op:", ""): -float(v or 0.0) for k, v in x.items() if k.startswith("no_op:")}
    return {"id": pid, "ym": ym, "T": T, "ventas": ventas, "rep": rep, "norep": norep, "usos": usos,
            "pn": pn, "af": af, "no_op": no_op, "bc": bc, "pc": pc, "ps": ps, "t0": t0, "dg": dg,
            "kB": kB, "kd_tot": kd_tot, "ip": ip, "rf": rf, "erp": erp, "embi": embi,
            "bu": float(P["beta_u"]), "r2": float(P["r2"]), "bp": float(P["beta_pais"]), "tam": float(P["tam"]), "ili": float(P["ili"]),
            "de_max": PC.DE_MAX, "K_usos": float(x["K usos"]), "K_fuentes": float(x["K fuentes"]),
            "dif_usos_fuentes": float(x.get("Diferencia") or 0.0), "control_pn": float(x.get("Control PN contra serie") or 0.0),
            "oficial": of, "fuente": {"resultado": f_res, "mercado": f_merc, "kd": f_kd, "ip": f_ip, "capital": F_CE},
            "parametros_fuente": {k: v.get("fuente", "") for k, v in PC.tabla().items() if isinstance(v, dict)}}


# ------------------------------------------------------------------ el modelo (puro: lo usan el árbol y las palancas)
def modelo(e: dict) -> dict:
    T = e["T"]
    usos = e["usos"]
    Kb = sum(usos.values())
    pnop = e["pn"] - e["af"]
    D = {"bc": e["bc"], "pc": e["pc"], "ps": e["ps"], "t0": e["t0"], "dg": e["dg"]}
    K = pnop + e["bc"] + e["pc"]
    k_bruto = {"bc": e["kB"], "pc": e["ip"], "ps": 0.0, "t0": 0.0, "dg": 0.0}
    rep_t, norep_t = sum(e["rep"].values()), sum(e["norep"].values())
    nopat, nopat_rep = (rep_t + norep_t) * (1 - T), rep_t * (1 - T)
    iB, iP = e["bc"] * e["kB"], e["pc"] * e["ip"]
    int_net = (iB + iP) * (1 - T)
    roa, roa_rep = nopat / Kb, nopat_rep / Kb
    roic, roic_rep = (nopat / K, nopat_rep / K) if K > 1e-9 else (None, None)
    ok = pnop > 1e-6
    fu = [{"id": "pn", "nombre": "Patrimonio operativo", "monto": pnop, "w": pnop / Kb, "k": None, "kn": None}]
    roe_f, roe_fr, roe_n, roe_nr = roa, roa_rep, roic, roic_rep
    for j, nom in FUENTES[1:]:
        d, kg = D[j], k_bruto[j]
        kn = kg * (1 - T)
        x = {"id": j, "nombre": nom, "monto": d, "w": d / Kb, "k": kg, "kn": kn, "costo_anual": d * kn,
             "dpn": d / pnop if ok else None, "spread": roa - kn, "spread_rep": roa_rep - kn}
        x["aporte"] = x["spread"] * x["dpn"] if ok else None
        x["aporte_rep"] = x["spread_rep"] * x["dpn"] if ok else None
        if ok:
            roe_f += x["aporte"]
            roe_fr += x["aporte_rep"]
            if j in ("bc", "pc") and roic is not None:
                roe_n += (roic - kn) * d / pnop
                roe_nr += (roic_rep - kn) * d / pnop
        fu.append(x)
    roe = (nopat - int_net) / pnop if ok else None
    roe_rep = (nopat_rep - int_net) / pnop if ok else None
    # ---- Ke abierto en contribuciones aditivas
    Dk = e["bc"] + e["pc"]
    de_raw = Dk / pnop if ok else None
    de = (max(de_raw, 0.0) if e["de_max"] is None else min(max(de_raw, 0.0), e["de_max"])) if ok else 0.0   # sin PN op: el Ke no se usa (cargo 0)
    esc = e["bp"] * e["bu"] * (1 - e["r2"]) * e["erp"]          # prima de la acción por unidad de βu/βu
    p_neg = esc
    p_fin = esc * (1 - T) * de
    sb = e["bc"] / Dk if Dk > 1e-9 else 0.0
    ke = e["rf"] + e["embi"] + p_neg + p_fin + e["tam"] + e["ili"]
    ku = e["rf"] + e["embi"] + p_neg + e["tam"] + e["ili"]
    bl = e["bu"] * (1 + (1 - T) * de)
    kec = [
        {"id": "rf", "nombre": "Tasa libre de riesgo (Rf)", "valor": e["rf"], "op": f"UST 10 años del período = {e['rf'] * 100:.2f} %", "controlable": False},
        {"id": "embi", "nombre": "Riesgo país (EMBI)", "valor": e["embi"], "op": f"spread EMBI Argentina del período = {e['embi'] * 1e4:.0f} pb", "controlable": False},
        {"id": "p_neg", "nombre": "Prima del negocio", "valor": p_neg,
         "op": f"βpaís {e['bp']:.4f} × βu {e['bu']:.4f} × (1 − R² {e['r2']:.4f}) × ERP {e['erp'] * 100:.2f} % = {p_neg * 100:.2f} %", "controlable": False},
        {"id": "p_fin_b", "nombre": "Prima financiera · bancos", "valor": p_fin * sb,
         "op": f"prima financiera {p_fin * 100:.2f} % × bancos {e['bc']:.2f} ÷ deuda con costo {Dk:.2f} = {p_fin * sb * 100:.2f} %", "controlable": True},
        {"id": "p_fin_p", "nombre": "Prima financiera · proveedores con costo", "valor": p_fin * (1 - sb),
         "op": f"prima financiera {p_fin * 100:.2f} % × proveedores {e['pc']:.2f} ÷ deuda con costo {Dk:.2f} = {p_fin * (1 - sb) * 100:.2f} %", "controlable": True},
        {"id": "tam", "nombre": "Prima por tamaño", "valor": e["tam"], "op": "decisión de JPR del 13/10/2026: 3 pp en la tasa", "controlable": False},
        {"id": "ili", "nombre": "Prima por iliquidez", "valor": e["ili"], "op": "decisión de JPR del 13/10/2026: 2 pp en la tasa, sin DLOM aparte", "controlable": False},
    ]
    pnw = max(pnop, 0.0)
    cargo = pnw * ke + int_net
    wacc_b = cargo / Kb
    wacc = cargo / K if K > 1e-9 else None
    eva = nopat - cargo
    eva_rep = nopat_rep - cargo
    # ---- margen y rotación
    v = e["ventas"]
    causas = [{"id": "c" + str(i), "nombre": c, "grupo": "rep", "pre": e["rep"][c], "nopat": e["rep"][c] * (1 - T)} for i, c in enumerate(REP)] + \
             [{"id": "n" + str(i), "nombre": c, "grupo": "norep", "pre": e["norep"][c], "nopat": e["norep"][c] * (1 - T)} for i, c in enumerate(NOREP)]
    for c in causas:
        c["margen"] = c["nopat"] / v
        c["roa"] = c["nopat"] / Kb
        c["roe"] = c["nopat"] / pnop if ok else None
    dias = [{"id": k, "nombre": n, "monto": usos[k], "dias": usos[k] / v * 365} for k, n in USOS]
    return {"Kb": Kb, "K": K, "pnop": pnop, "nopat": nopat, "nopat_rep": nopat_rep, "rep": rep_t * (1 - T), "norep": norep_t * (1 - T),
            "ventas": v, "margen": nopat / v, "margen_rep": nopat_rep / v, "rotacion": v / Kb, "dias_total": Kb / v * 365,
            "roa": roa, "roa_rep": roa_rep, "roic": roic, "roic_rep": roic_rep, "iB": iB, "iP": iP, "int_net": int_net,
            "kd_neto": int_net / Dk if Dk > 1e-9 else None, "fuentes": fu, "causas": causas, "dias": dias,
            "roe": roe, "roe_rep": roe_rep, "roe_formula": roe_f if ok else None, "roe_formula_rep": roe_fr if ok else None,
            "roe_neto": roe_n if ok else None, "roe_neto_rep": roe_nr if ok else None,
            "D_ke": Dk, "de_raw": de_raw, "de": de, "tope": bool(ok and e["de_max"] is not None and de_raw > e["de_max"]), "bl": bl,
            "beta_ef": e["bp"] * bl * (1 - e["r2"]), "ke": ke if ok else None, "ku": ku, "ke_comp": kec, "p_neg": p_neg, "p_fin": p_fin,
            "ke_sin_tope": (e["rf"] + e["embi"] + p_neg + esc * (1 - T) * max(de_raw, 0.0) + e["tam"] + e["ili"]) if ok else None,
            "cargo": cargo, "wacc_b": wacc_b, "wacc": wacc, "eva": eva, "eva_rep": eva_rep,
            "brecha": (roe - ke) if ok else None, "brecha_rep": (roe_rep - ke) if ok else None,
            "roic_objetivo": wacc}


def controles(e: dict, r: dict) -> list[dict]:
    """Los seis controles de integridad: cada uno con sus dos lados y la diferencia."""
    fb = r["pnop"] + e["bc"] + e["pc"] + e["ps"] + e["t0"] + e["dg"]
    out = [
        ("Usos brutos = suma de las seis fuentes", r["Kb"], fb, "clientes + cheques + stock + bienes de uso + caja + otros + IVA  =  PN op + bancos + proveedores con y sin costo + tasa 0 + giro"),
        ("Capital empleado: usos = fuentes", e["K_usos"], e["K_fuentes"], "capital_empleado.py, promedio de 12 meses; también el capital del modelo = PN op + bancos + proveedores con costo"),
        ("Capital del modelo = capital empleado", r["K"], e["K_usos"], "PN op + bancos con costo + proveedores con costo  =  K usos"),
        ("Σ participaciones = 100 %", sum(f["w"] for f in r["fuentes"]), 1.0, "monto de cada fuente ÷ usos brutos"),
    ]
    if r["roe"] is not None:
        out += [
            ("ROE por fuentes = ROE directo", r["roe_formula"], r["roe"], "ROA op + Σ (ROA op − kⱼ neto) × Dⱼ/PN  =  (NOPAT − intereses netos) ÷ PN op"),
            ("ROE bruto = ROE neto", r["roe_formula"], r["roe_neto"], "con ROA op sobre usos brutos  =  con ROIC sobre capital empleado"),
            ("EVA = (ROE − Ke) × PN op", (r["roe"] - r["ke"]) * r["pnop"], r["eva"], "brecha del dueño × patrimonio operativo  =  NOPAT − cargo"),
        ]
    if r["wacc"] is not None:
        out += [("EVA = (ROA op − WACC bruto) × usos brutos = (ROIC − WACC) × K", (r["roa"] - r["wacc_b"]) * r["Kb"], (r["roic"] - r["wacc"]) * r["K"],
                 "las tres miradas del EVA dan el mismo número porque el cargo es el mismo")]
    res = []
    for n, a, b, op in out:
        d = a - b
        res.append({"nombre": n, "a": a, "b": b, "dif": d, "ok": abs(d) <= TOL * max(1.0, abs(a), abs(b)), "op": op})
    return res


# ------------------------------------------------------------------ palancas: se recalcula el modelo entero con la entrada cambiada
def _cancelar(e: dict, monto: float) -> list[tuple[str, float]]:
    """El capital liberado cancela primero la fuente con costo más cara después de impuestos y después devuelve patrimonio."""
    orden = sorted([("bc", e["kB"]), ("pc", e["ip"])], key=lambda x: -x[1])
    hecho, resto = [], monto
    for j, _ in orden:
        q = min(resto, e[j])
        if q > 0:
            e[j] -= q
            hecho.append((j, q))
            resto -= q
    if resto > 1e-12:
        e["pn"] -= resto
        hecho.append(("pn", resto))
    return hecho


def palancas(e: dict, base: dict) -> list[dict]:
    v = e["ventas"]
    dia = v / 365
    est = "Estructura (TC real de EJ26)"

    def margen(x):
        x["rep"]["Margen insumos a reposición"] += 0.01 * v

    def estructura(x):
        x["rep"][est] *= 0.99

    def dia_de(k):
        def f(x):
            q = min(dia, x["usos"][k])
            x["usos"][k] -= q
            _cancelar(x, q)
        return f

    def sin_costo(x):
        x["ps"] += 1.0
        x["usos"]["Clientes"] += 0.0
        _cancelar(x, 1.0)

    def ip(x):
        x["ip"] = max(x["ip"] - 0.01, 0.0)

    def kb(x):
        x["kB"] = max(x["kB"] - 0.01, 0.0)

    def embi(x):
        x["embi"] -= 0.01

    def palanca_fin(x):
        x["bc"] += 1.0
        x["pn"] -= 1.0

    L = [
        ("margen", "+1 pp de margen sobre la venta", "Insumos: +1 % de la venta de 12 meses en el margen a reposición", True, margen, "#/porque-roic"),
        ("estructura", "−1 % de estructura", "Gasto de estructura 1 % menor", True, estructura, "#/porque-roic"),
        ("clientes", "−1 día de clientes", "Cobrar un día antes: libera una venta diaria; cancela la deuda más cara", True, dia_de("Clientes"), "#/capital-empleado"),
        ("stock", "−1 día de stock", "Un día menos de stock: libera una venta diaria; cancela la deuda más cara", True, dia_de("Bienes de cambio"), "#/capital-empleado"),
        ("sin_costo", "+1 M de proveedores sin costo", "Reemplaza 1 M de deuda con costo por plazo sin interés", True, sin_costo, "#/financiamiento-cero"),
        ("ip", "−1 pp de tasa de proveedores con costo", "Negociar el interés de los planes de compra", True, ip, "#/pagos-proveedores"),
        ("kb", "−1 pp de tasa bancaria", "Bajar el costo de los préstamos con costo", True, kb, "#/capital-empleado"),
        ("apalanca", "+1 M de bancos para retirar 1 M de patrimonio", "Más deuda: sube el ROE y también el Ke", True, palanca_fin, "#/costo-capital"),
        ("embi", "−100 pb de riesgo país", "No depende de DESAB: baja la vara", False, embi, "#/costo-capital"),
    ]
    out = []
    for pid, nom, que, ctl, fn, drill in L:
        x = copy.deepcopy(e)
        fn(x)
        r = modelo(x)
        d = lambda k: (r[k] - base[k]) if r.get(k) is not None and base.get(k) is not None else None
        out.append({"id": pid, "nombre": nom, "que": que, "controlable": ctl, "drill": drill,
                    "d_roe": d("roe"), "d_roe_rep": d("roe_rep"), "d_ke": d("ke"), "d_ke_sin_tope": d("ke_sin_tope"), "d_eva": d("eva"), "d_eva_rep": d("eva_rep"),
                    "roe": r["roe"], "ke": r["ke"], "eva": r["eva"]})
    return out


# ------------------------------------------------------------------ la vista completa
def calcular(pid: str | None = None) -> dict:
    P = periodos()
    ids = [p["id"] for p in P]
    if not pid or pid not in ids:
        pid = next((p["id"] for p in reversed(P) if p["tipo"] == "12m"), ids[-1])
    per = next(p for p in P if p["id"] == pid)
    e = entradas(pid)
    r = modelo(e)
    # período anterior del mismo tipo (ejercicio anterior o 12 meses antes) para marcar si cada componente sube o baja
    ant = None
    if per["tipo"] == "ej":
        q = f"EJ{int(pid[2:]) - 1:02d}"
    else:
        y, m = int(pid[:4]), int(pid[5:7])
        q = f"{y - 1}-{m:02d}"
    if q in ids:
        ea = entradas(q)
        ra = modelo(ea)
        ant = {"id": q, "titulo": next(p["titulo"] for p in P if p["id"] == q), "roe": ra["roe"], "roe_rep": ra["roe_rep"], "ke": ra["ke"],
               "eva": ra["eva"], "roa": ra["roa"], "margen": ra["margen"], "rotacion": ra["rotacion"],
               "ke_comp": {c["id"]: c["valor"] for c in ra["ke_comp"]}, "fuentes": {f["id"]: f.get("aporte") for f in ra["fuentes"]},
               "causas": {c["nombre"]: c["roe"] for c in ra["causas"]}, "dias": {d["id"]: d["dias"] for d in ra["dias"]}}
    of = e["oficial"]
    conc = None
    if of.get("eva") is not None:
        conc = {"eva_oficial": of["eva"], "eva": r["eva"], "dif": r["eva"] - of["eva"], "roic_oficial": of.get("roic"), "wacc_oficial": of.get("wacc"),
                "ke_oficial": of.get("ke"),
                "por_que": ("Coinciden: desde el 01/12/2026 el EVA oficial usa el mismo método (una sola fecha, promedio de 12 meses, y el Ke "
                            "apalancado con bancos y proveedores con costo sobre el PN operativo)." if abs(r["eva"] - of["eva"]) < 0.0005 else
                            "La diferencia viene de redondeos o de una fuente distinta del período; el método es el mismo que el oficial desde el 01/12/2026.")}
    serie = []
    for p in P:
        try:
            rr = modelo(entradas(p["id"]))
            serie.append({"id": p["id"], "tipo": p["tipo"], "roe": rr["roe"], "roe_rep": rr["roe_rep"], "ke": rr["ke"], "eva": rr["eva"],
                          "eva_rep": rr["eva_rep"], "roa": rr["roa"], "wacc_b": rr["wacc_b"]})
        except Exception:  # noqa: BLE001
            continue
    return {"periodo": per, "periodos": P, "entradas": {k: e[k] for k in ("T", "ventas", "rf", "erp", "embi", "bu", "r2", "bp", "tam", "ili", "de_max",
                                                                         "kB", "kd_tot", "ip", "pn", "af", "no_op", "bc", "pc", "ps", "t0", "dg")},
            "fuente": e["fuente"], "parametros_fuente": e["parametros_fuente"], "r": r, "controles": controles(e, r),
            "palancas": palancas(e, r), "anterior": ant, "conciliacion": conc, "serie": serie,
            "formula": {"roe": "ROE = ROA op + Σ (ROA op − kⱼ·(1 − t)) · Dⱼ ÷ PN op",
                        "ke": "Ke = Rf + EMBI + βpaís·βu·(1 − R²)·ERP · [1 + (1 − T)·D/PN] + tamaño + iliquidez",
                        "eva": "EVA = (ROE − Ke)·PN op = (ROA op − WACC bruto)·usos brutos = (ROIC − WACC)·K"}}


if __name__ == "__main__":
    import sys
    pid = sys.argv[1] if len(sys.argv) > 1 else "EJ26"
    d = calcular(pid)
    r = d["r"]
    print(d["periodo"]["titulo"])
    print(f"ROA {r['roa']*100:.3f}  ROE {r['roe']*100:.3f} rep {r['roe_rep']*100:.3f}  Ke {r['ke']*100:.3f}  EVA {r['eva']:.3f} rep {r['eva_rep']:.3f}  WACCb {r['wacc_b']*100:.3f} WACC {r['wacc']*100:.3f}")
    for c in d["controles"]:
        print(("OK " if c["ok"] else "NO ") + c["nombre"], f"{c['dif']:.2e}")
    for p in d["palancas"]:
        print(f"{p['nombre']:48} ΔROE {p['d_roe']*100:6.2f} pp  ΔKe {p['d_ke']*100:6.2f} pp  ΔEVA {p['d_eva']:6.3f}")
