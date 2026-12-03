"""Capital empleado de DESAB por los dos caminos (pedido de JPR del 30/11/2026), mes a mes desde el mayor de Clarion.

    Enfoque financiero (fuentes) = Deudas financieras + Patrimonio neto − Activos no operativos
    Enfoque operativo (usos)     = Caja operativa + Bienes de cambio + Clientes − Proveedores + Bienes de uso
                                   + Otros activos y pasivos operativos netos (otros créditos − deudas fiscales − otras deudas)

Los dos dan lo mismo al centavo (es el balance: activo = pasivo + patrimonio). La última línea de los usos no está en la fórmula
corta, pero sin ella los dos caminos no cierran: son créditos fiscales, anticipos, deudas sociales y fiscales del giro.

Caja operativa = un mes de estructura (12 meses de gastos de estructura ÷ 12), con tope en bancos y efectivo. Los cheques de clientes en
cartera (1.1.01.01.002) son cobranza sin depositar: van a los usos, como los clientes. Lo que sobra en bancos y efectivo es excedente de caja.

Activos no operativos (restan en las fuentes; no están en los usos):
  - excedente de caja (disponibilidades sin la comitente, menos la caja operativa);
  - cuenta comitente (1.1.01.02.003): inversión financiera, no caja del giro;
  - ROAGRO / inversiones en otras sociedades (1.1.03.03.008: Wetpampean, LS);
  - inversiones permanentes (1.2.05: UTE).
Su rendimiento no está en el NOPAT, por eso tampoco están en el capital.

Montos en USD: saldo en pesos acumulado al cierre de cada mes ÷ dólar de cierre del mes (el mismo criterio que base.balance).
Uso: python -X utf8 capital_empleado.py  → pentagono/datos/capital_empleado.json
"""
from __future__ import annotations

import json
import pathlib

import pandas as pd

import config as C

AQUI = pathlib.Path(__file__).resolve().parent
SALIDA = AQUI / "pentagono" / "datos" / "capital_empleado.json"
NO_OPERATIVOS = {"Cuenta comitente (inversión financiera)": ["1.1.01.02.003"],
                 "Inversiones en sociedades (ROAGRO, Wetpampean, LS)": ["1.1.03.03.008"],
                 "Inversiones permanentes (UTE)": ["1.2.05"]}
EXCEDENTE = "Excedente de caja (sobre un mes de estructura)"
USOS = ["Posición de IVA", "Caja operativa", "Cheques de clientes en cartera", "Clientes", "Bienes de cambio", "Otros activos operativos", "Bienes de uso",
        "Proveedores sin costo", "Préstamos a tasa 0", "Deudas fiscales y otras del giro"]
# fuentes: cada activo no operativo resta por separado (pedido de JPR, 30/11/2026)
NO_OP_FUENTE = {"Inversiones en sociedades": "Inversiones en sociedades (ROAGRO, Wetpampean, LS)", "Inversiones permanentes (UTE)": "Inversiones permanentes (UTE)",
                "Cuenta comitente": "Cuenta comitente (inversión financiera)", "Excedente de caja": "Excedente de caja (sobre un mes de estructura)"}
FUENTES = ["Patrimonio neto", "Deudas financieras con costo", "Proveedores con costo"] + list(NO_OP_FUENTE)


def prov_costo() -> dict:
    """{ejercicio: (parte de los proveedores con costo, su tasa)} medido plan por plan (financiamiento/medir.py). Sin medición: promedio EJ22–EJ27."""
    try:
        P = json.loads((AQUI / "financiamiento" / "datos" / "costo_financiamiento.json").read_text(encoding="utf-8"))["proveedores"]
        d = {int(e): (float(p["peso_con_costo"]), float(p["tasa_con_costo"])) for e, p in P.items() if p.get("peso_con_costo") is not None}
    except Exception:  # noqa: BLE001
        d = {}
    prom = (sum(v[0] for v in d.values()) / len(d), sum(v[1] for v in d.values()) / len(d)) if d else (0.0, 0.0)
    d["prom"] = prom
    return d


def tasa_cero() -> pd.Series:
    """Saldo de préstamos a tasa 0 (líneas atadas a Corteva, Atanor, Inzira) al cierre de cada mes, M USD (financiamiento/datos/prestamos.json:
    la cartera mes a mes de Clarion; existe desde jun-2025). Antes no hay medición: queda en 0 y se avisa."""
    import collections
    f = AQUI / "financiamiento" / "datos" / "prestamos.json"
    if not f.exists():
        return pd.Series(dtype=float)
    m = collections.defaultdict(float)
    for r in json.loads(f.read_text(encoding="utf-8")):
        if float(r["Tasa"]) == 0:
            m[r["fh"][:7]] += float(r["Importe"]) / 1000
        else:
            m.setdefault(r["fh"][:7], 0.0)
    return pd.Series(m).sort_index()


def mensual(R: dict | None = None) -> pd.DataFrame:
    import base
    import extraer
    R = R or extraer.leer()
    tc = base.tipos_de_cambio(R)
    P = R["patrimonial"]
    piv = P.pivot_table(index="ym", columns="cta", values="ars", aggfunc="sum").fillna(0.0).sort_index().cumsum()
    t = tc.cierre.reindex(piv.index).ffill()
    piv = piv[t.notna()]
    t = t[t.notna()]
    col = lambda prefs: [c for c in piv.columns if c.startswith(tuple(prefs))]
    s = lambda prefs: piv[col(prefs)].sum(axis=1) if col(prefs) else pd.Series(0.0, index=piv.index)
    B = {k: s(v) for k, v in C.BALANCE.items()}
    usados = set(c for v in C.BALANCE.values() for c in col(v))
    resto = [c for c in piv.columns if c not in usados and c[0] in "12"]
    ra = piv[[c for c in resto if c[0] == "1"]].sum(axis=1) if resto else 0.0
    rp = piv[[c for c in resto if c[0] == "2"]].sum(axis=1) if resto else 0.0
    no_op = {k: s(v) for k, v in NO_OPERATIVOS.items()}
    cartera = s(["1.1.01.01.002"])
    # patrimonio = activo − pasivo (identidad del balance). Reconstruirlo con capital + resultados acumulados no cierra antes de jun-22
    # (faltan los resultados de los años previos a la extracción); el control es contra el patrimonio de la serie mensual (desab_bi).
    pn = piv[[c for c in piv.columns if c[0] in "12"]].sum(axis=1)
    D = pd.DataFrame(index=piv.index)
    # usos (activos +, pasivos −)
    D["Caja operativa"] = B["Disponibilidades"] - no_op["Cuenta comitente (inversión financiera)"]
    D["Clientes"] = B["Créditos por ventas"]
    D["Bienes de cambio"] = B["Bienes de cambio"]
    D["Bienes de uso"] = B["Bienes de uso netos"]
    D["Otros activos operativos"] = B["Otros créditos"] + ra - no_op["Inversiones en sociedades (ROAGRO, Wetpampean, LS)"]
    D["Proveedores"] = B["Deudas comerciales"]                      # saldo acreedor: negativo
    D["Deudas fiscales y otras del giro"] = B["Deudas fiscales"] + B["Otras deudas"] + rp
    # posición de IVA (pedido de JPR, 30/11/2026): crédito fiscal (1.1.03.02.001) menos IVA a depositar (2.1.01.02.001), su propia línea de capital a financiar
    iva_a, iva_p = s(["1.1.03.02.001"]), s(["2.1.01.02.001"])
    D["Posición de IVA"] = iva_a + iva_p
    D["Otros activos operativos"] = D["Otros activos operativos"] - iva_a
    D["Deudas fiscales y otras del giro"] = D["Deudas fiscales y otras del giro"] - iva_p
    # fuentes (pasivo y patrimonio +, activos no operativos −)
    D["Patrimonio neto"] = pn
    D["Deudas financieras"] = -B["Deudas financieras"]          # total; abajo se separa la parte a tasa 0
    for k, v in no_op.items():
        D["no_op:" + k] = -v
    D["Activos no operativos"] = sum(D["no_op:" + k] for k in NO_OPERATIVOS)
    D = D.div(t, axis=0) / 1e6
    # caja operativa = un mes de estructura (promedio de 12 meses de los gastos de estructura, la misma regla del capital bruto);
    # lo que sobra de las disponibilidades es excedente de caja: activo no operativo, resta en las fuentes (JPR, 30/11/2026)
    try:
        import pentagono.motor as PM
        M = pd.read_csv(PM.BI / "metricas" / "metricas_mensuales.csv", sep=";").set_index("mes")
        un_mes = M.res_gastos_estructura.reindex(D.index).fillna(0.0).rolling(12, min_periods=1).mean()
    except Exception:  # noqa: BLE001
        M, un_mes = None, pd.Series(0.0, index=D.index)
    # los cheques de clientes en cartera (1.1.01.01.002, «Valores en cartera») son cobranza sin depositar: operativos, como los clientes
    D["Cheques de clientes en cartera"] = cartera.reindex(D.index).fillna(0.0) / t / 1e6
    disp_libre = D["Caja operativa"].copy()
    banco_caja = disp_libre - D["Cheques de clientes en cartera"]
    D["Caja operativa"] = pd.concat([banco_caja, un_mes], axis=1).min(axis=1).clip(lower=0.0)
    D["no_op:" + EXCEDENTE] = -(banco_caja - D["Caja operativa"])
    D["Activos no operativos"] = sum(D["no_op:" + k] for k in list(NO_OPERATIVOS) + [EXCEDENTE])
    # préstamos a tasa 0: financiamiento operativo atado a proveedores (pedido de JPR, 30/11/2026): restan en los usos, como los proveedores
    t0 = tasa_cero().reindex(D.index)
    D["Medición tasa 0"] = t0.notna().astype(float)
    D["Préstamos a tasa 0"] = -t0.fillna(0.0).clip(upper=D["Deudas financieras"].clip(lower=0.0))
    D["Deudas financieras con costo"] = D["Deudas financieras"] + D["Préstamos a tasa 0"]
    # proveedores (pedido de JPR, 30/11/2026, segunda versión): los SIN costo son operativos (restan en los usos); los CON costo son una
    # fuente de financiamiento con su tasa (van a las fuentes). La parte con costo es la medida plan por plan de cada ejercicio.
    PC = prov_costo()
    ej = pd.Series([int(m[:4]) + (int(m[5:7]) >= 7) for m in D.index], index=D.index)
    peso = ej.map(lambda e: PC.get(e, PC["prom"])[0])
    D["tasa proveedores con costo"] = ej.map(lambda e: PC.get(e, PC["prom"])[1])
    D["peso proveedores con costo"] = peso
    D["Proveedores sin costo"] = D["Proveedores"] * (1 - peso)
    D["Proveedores con costo"] = -D["Proveedores"] * peso
    D["Disponibilidades sin comitente"] = disp_libre
    for corto, largo in NO_OP_FUENTE.items():
        D[corto] = D["no_op:" + largo]
    D["Un mes de estructura"] = un_mes
    D["K usos"] = D[USOS].sum(axis=1)
    D["K fuentes"] = D[FUENTES].sum(axis=1)
    D["Diferencia"] = D["K usos"] - D["K fuentes"]
    if M is not None:
        D["Control PN contra serie"] = D["Patrimonio neto"] - M.patrimonio.reindex(D.index)
        # ventas de 12 meses (M USD): base de los días de venta de cada componente (ciclo de conversión equivalente)
        D["Ventas 12m"] = M.res_ventas_totales.reindex(D.index).fillna(0.0).rolling(12, min_periods=12).sum()
    return D


def generar() -> dict:
    D = mensual()
    D12 = D.rolling(12, min_periods=12).mean()
    out = {"unidad": "M USD", "usos": USOS, "fuentes": FUENTES, "no_operativos": list(NO_OPERATIVOS) + [EXCEDENTE],
           "formula": {"fuentes": "Patrimonio neto + deuda bancaria con costo + proveedores con costo − activos financieros (corto y largo plazo)",
                       "usos": "Posición de IVA + caja operativa (un mes de estructura) + cheques de clientes + clientes + bienes de cambio + otros activos operativos + bienes de uso − proveedores sin costo − préstamos a tasa 0 − deudas fiscales y otras operativas"},
           "meses": [{"ym": m, "cierre": {c: round(float(D.at[m, c]), 6) for c in D.columns},
                      "prom12": {c: (round(float(D12.at[m, c]), 6) if pd.notna(D12.at[m, c]) else None) for c in D.columns}} for m in D.index],
           "control_max": float(D["Diferencia"].abs().max())}
    SALIDA.parent.mkdir(exist_ok=True)
    SALIDA.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def vista() -> dict:
    """Lo que muestra la pantalla: cierre de cada ejercicio (junio) y del último mes, y la rentabilidad con las dos definiciones."""
    d = leer()
    M = {f["ym"]: f for f in d["meses"]}
    try:
        F = json.loads((AQUI / "rentabilidad" / "roic_descompuesto.json").read_text(encoding="utf-8"))
        F = F["filas"] if isinstance(F, dict) else F
    except Exception:  # noqa: BLE001
        F = []
    ej = []
    for f in F:                                  # cifras oficiales (rentabilidad/roic_descompuesto.py, capital empleado promedio de 12 meses)
        if f.get("roic") is None and f.get("eva") is None:
            continue
        ej.append({"ej": f["ej"], "K_bruto": f.get("K_bruto"), "K": f["K"], "nopat_bruto": f.get("nopat_bruto"), "nopat": f["nopat_aj"],
                   "roic_bruto": f.get("roic_bruto"), "roic": f.get("roic"), "wacc_bruto": f.get("wacc_bruto"), "wacc": f.get("wacc"),
                   "spread": (f["roic"] - f["wacc"]) if f.get("roic") is not None and f.get("wacc") is not None else None,
                   "eva_bruto": f.get("eva_bruto"), "eva": f.get("eva"), "ke": f.get("ke"), "kd": f.get("kd"), "pn": f.get("patrimonio_fuente"),
                   "banco": f.get("banco"), "tasa0": f.get("tasa0"), "con_costo": f.get("banco_con_costo"), "prov_con": f.get("prov_con"), "i_prov": f.get("i_prov"),
                   "ventas": f.get("ventas"), "margen": f["nopat_aj"] / f["ventas"] if f.get("ventas") else None,
                   # costo de cada fuente (WACC devengado del ejercicio): peso sobre PN + bancos con costo + proveedores con costo
                   "T": (f.get("parametros") or {}).get("T"), "cargo": f.get("cargo"), "w_eq": f.get("w_eq"), "w_banco": f.get("w_banco"),
                   "w_prov_con": f.get("w_prov_con"), "aporte": list((f.get("aporte") or {}).values())[:3],
                   # 01/12/2026: de dónde sale cada tasa del período (medida en el ERP o estimada) para rotularla en pantalla y en los documentos
                   "fuente_kd": f.get("fuente_kd"), "kd_medido": (f.get("fuente_kd") or "").startswith("cartera real"),
                   "fuente_prov": f.get("fuente_prov"), "i_prov_medido": (f.get("fuente_prov") or "").startswith("planes de compra")})
    ult = d["meses"][-1]["ym"]
    try:                                        # el último mes presentable (estado_mes), no el mes en curso
        import estado_mes
        ult = min(ult, estado_mes.ultimo_presentable() or ult)
    except Exception:  # noqa: BLE001
        pass
    cort = [f"{x['ej']}-06" for x in ej] + ([ult] if not ult.endswith("-06") else [])
    try:                                        # cartera de hoy: tasa de los préstamos con costo (la que se ahorra al reemplazarlos por tasa 0)
        ch = json.loads((AQUI / "financiamiento" / "datos" / "costo_financiamiento.json").read_text(encoding="utf-8"))["cartera_hoy"]
        cc = ch["saldo"] - ch["tasa_cero"]
        cartera = {"mes": ch["mes"], "saldo": ch["saldo"], "tasa0": ch["tasa_cero"], "con_costo": cc, "kd_con_costo": ch["saldo"] * ch["tasa"] / cc if cc > 0.01 else None}
    except Exception:  # noqa: BLE001
        cartera = None
    marginal = None
    try:                                        # WACC marginal: lo que cuesta HOY la próxima unidad, con la estructura del último cierre
        import parametros_capital as PC
        P = PC.valores()
        x = M[ult]["cierre"]
        # 03/12/2026: mismo método que el oficial (parametros_capital.costo_coherente, 01/12): una fecha, una deuda.
        #   PN op = K − bancos con costo − proveedores con costo; D del Ke = bancos con costo + proveedores con costo; sin tope.
        K = x["K usos"]
        bc, pc = max(x["Deudas financieras con costo"], 0.0), max(x["Proveedores con costo"], 0.0)
        b_tot = max(x.get("Deudas financieras") or 0.0, bc)
        kd_cc = (cartera or {}).get("kd_con_costo") or (ej[-1]["kd"] if ej else None)
        ip_h = x.get("tasa proveedores con costo")
        if K > 0.5 and kd_cc is not None and ip_h is not None:
            kd_tot = kd_cc * bc / b_tot if b_tot > 1e-6 else kd_cc          # tasa de toda la cartera (con la tasa 0), la pagan los préstamos con costo
            c = PC.costo_coherente(K, bc, pc, b_tot, kd_tot, ip_h, P["rf"], P["erp"], P["embi"], P)
            T = P["T"]
            marginal = {"mes": ult, "fecha_mercado": PC.tabla().get("fecha"), "T": T, "pn": max(c["pnop"], 0.0), "pn_contable": x["Patrimonio neto"],
                        "banco": bc, "banco_total": b_tot, "prov_con": pc, "K": K,
                        "prov_sin": max(-(x.get("Proveedores sin costo") or 0.0), 0.0), "de": c["de"],
                        "ke": c["ke"], "kd": kd_cc, "i_prov": ip_h, "rf": P["rf"], "erp": P["erp"], "embi": P["embi"],
                        "wacc": c["wacc"], "metodo": "coherente (01/12/2026): PN op, D = bancos + proveedores con costo, sin tope"}
    except Exception:  # noqa: BLE001
        marginal = None
    return {**{k: d[k] for k in ("unidad", "usos", "fuentes", "no_operativos", "formula", "control_max")}, "cartera": cartera, "marginal": marginal,
            "cierres": [{"ym": m, **M[m]} for m in cort if m in M], "ejercicios": ej,
            "nota": "K bruto: deudores + inventario + bienes de uso + un mes de estructura (proveedores como fuente, dentro del WACC). "
                    "K empleado: por usos y por fuentes, con los proveedores restando. NOPAT empleado: sin sumar el interés implícito de "
                    "proveedores (queda dentro del costo, como gasto operativo). WACC empleado: patrimonio y bancos (las fuentes que quedan)."}


def leer() -> dict:
    if not SALIDA.exists():
        return generar()
    return json.loads(SALIDA.read_text(encoding="utf-8"))


if __name__ == "__main__":
    d = generar()
    print("control", d["control_max"])
    for f in d["meses"]:
        if f["ym"] in ("2016-06", "2020-06", "2024-06", "2025-06", "2026-06", "2026-09"):
            c = f["cierre"]
            print(f["ym"], {k: round(c[k], 2) for k in USOS + FUENTES + ["K usos", "K fuentes"]})
