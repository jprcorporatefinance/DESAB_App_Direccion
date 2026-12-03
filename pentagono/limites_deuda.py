"""¿Cuánto le prestan los bancos a DESAB y cuánto debe? Indicadores de deuda contra los límites de referencia (pedido de JPR, 02/12/2026).

Por ejercicio (EJ11–EJ26) y a hoy (12 meses al último mes presentable), la deuda medida como la ve un banco (balance de cierre, deuda
bancaria total del sistema, incluidos los préstamos a tasa 0) y como la ve el EVA (bancos + proveedores con costo), contra:

  · Patrimonio — BCRA, texto ordenado «Graduación del crédito» (al 21/11/2024, «A» 8135), punto 3.1: la asistencia de CADA entidad a
    un cliente no puede superar el 100 % de su responsabilidad patrimonial computable (margen básico, 3.1.1), con un margen
    complementario de 200 % que exige aprobación del directorio de la entidad (3.1.2). La responsabilidad patrimonial computable es
    capital + reservas + resultados del último balance, menos los activos no vinculados a la actividad (punto 5.2.1.1).
  · Venta — Banco Nación, línea PyME: hasta el equivalente a 3 meses de venta del solicitante (25 % de la venta anual). Es la regla
    de un producto, no una norma general.
  · EBITDA — FIX SCR (2025): mediana de deuda neta ajustada ÷ EBITDA de las compañías calificadas BBB(arg), 3,1 veces. Es una
    referencia de mercado, no un covenant fijo.
  · NOPAT y EVA — no hay referencia bancaria: se informan los años de repago con el NOPAT y la relación con el EVA, que es lo que
    dice si endeudarse para crecer crea valor.

Cifras de resultado: EVA oficial del 01/12/2026 (rentabilidad/roic_descompuesto.json). EBIT = NOPAT ÷ (1 − 35 %). Amortizaciones:
desab_bi/datos/costo/finanzas_5a.json (EJ21–EJ26, del mayor); antes del EJ21 se estiman con la tasa media EJ21–EJ26 sobre los
bienes de uso (se marca como estimada). Saldos: capital_empleado.mensual(), cierre de junio de cada ejercicio.
"""
from __future__ import annotations

import json
import pathlib

RAIZ = pathlib.Path(__file__).resolve().parents[1]
F_ROIC = RAIZ / "rentabilidad" / "roic_descompuesto.json"
F_SERIE = pathlib.Path(__file__).resolve().parent / "datos" / "serie.json"
F_AMORT = pathlib.Path(r"C:/Users/j_p_r/jpr/desab-clarion-mcp/desab_bi/datos/costo/finanzas_5a.json")
T = 0.35

REF = {
    "pn_basico": {"valor": 1.0, "nombre": "BCRA margen básico, por banco", "fuente": "BCRA, Graduación del crédito, punto 3.1.1 (texto ordenado al 21/11/2024, «A» 8135): 100 % de la responsabilidad patrimonial computable del cliente",
                  "url": "https://www.bcra.gob.ar/archivos/Pdfs/Texord/t-gracre.pdf"},
    "pn_max": {"valor": 3.0, "nombre": "BCRA con margen complementario, por banco", "fuente": "BCRA, Graduación del crédito, punto 3.1.2: margen complementario de 200 % con aprobación previa del directorio de la entidad (y si no supera el 2,5 % de la responsabilidad patrimonial de la entidad); 100 % + 200 % = 3 veces",
               "url": "https://www.bcra.gob.ar/archivos/Pdfs/Texord/t-gracre.pdf"},
    "ventas": {"valor": 0.25, "nombre": "Banco Nación, línea PyME: 3 meses de venta", "fuente": "Banco Nación, créditos PyME: hasta el equivalente a 3 meses de venta del solicitante (regla de un producto, no norma general)",
               "url": "https://www.bna.com.ar/Empresas/pymes/creditos"},
    "ebitda": {"valor": 3.1, "nombre": "FIX: mediana BBB(arg), 2025", "fuente": "FIX SCR vía Ámbito: mediana de deuda neta ajustada ÷ EBITDA de las compañías BBB(arg), 3,1 veces en 2025 (referencia de mercado, no covenant)",
               "url": "https://www.ambito.com/negocios/la-calificacion-75-empresas-argentinas-tuvo-mas-bajas-que-alzas-2025-n6284769"},
}


def _amortizaciones() -> dict[int, float]:
    try:
        a = json.loads(F_AMORT.read_text(encoding="utf-8"))["anual"]
        return {int(k): float(v["amortizaciones"]) for k, v in a.items() if v.get("amortizaciones") is not None}
    except Exception:  # noqa: BLE001
        return {}


def _fila(ej: int, ym: str, M, ventas, nopat, nopat_rep, eva, eva_rep, kd, amort, amort_est, ip) -> dict:
    x = M.loc[ym]
    pn = float(x["Patrimonio neto"])
    part = -float(x.get("Inversiones en sociedades") or 0.0) - float(x.get("Inversiones permanentes (UTE)") or 0.0)
    rpc = pn - part                                   # BCRA 5.2.1.1: menos los activos no vinculados a la actividad
    db = max(float(x["Deudas financieras"]), 0.0)     # deuda bancaria total, con los préstamos a tasa 0 (la ve el banco); saldo acreedor = 0
    t0 = -float(x.get("Préstamos a tasa 0") or 0.0)
    pc = float(x["Proveedores con costo"])
    caja = float(x.get("Disponibilidades sin comitente") or 0.0) + max(-float(x.get("Cuenta comitente") or 0.0), 0.0)
    ebit = nopat / (1 - T)
    ebitda = ebit + amort
    ebitda_rep = nopat_rep / (1 - T) + amort
    i_b = max(db - t0, 0.0) * kd if kd is not None else None   # interés de la parte con costo, a la tasa medida de la cartera
    d_eva = db + pc
    q = lambda a, b: a / b if b and abs(b) > 1e-9 else None
    return {
        "ej": ej, "id": f"EJ{ej % 100:02d}", "ym": ym, "ventas": ventas, "pn": pn, "participaciones": part, "rpc": rpc,
        "deuda_bancaria": db, "tasa0": t0, "prov_con": pc, "deuda_eva": d_eva, "caja": caja, "deuda_neta": db - caja,
        "ebit": ebit, "amort": amort, "amort_estimada": amort_est, "ebitda": ebitda, "ebitda_rep": ebitda_rep,
        "nopat": nopat, "nopat_rep": nopat_rep, "eva": eva, "eva_rep": eva_rep, "interes_bancario": i_b, "kd": kd, "ip": ip,
        "r_pn": q(db, rpc) if rpc > 1e-6 else None, "r_pn_eva": q(d_eva, rpc) if rpc > 1e-6 else None,
        "r_ventas": q(db, ventas), "r_ventas_eva": q(d_eva, ventas),
        "r_ebitda": q(db, ebitda) if ebitda > 0 else None, "r_ebitda_neta": q(db - caja, ebitda) if ebitda > 0 else None,
        "r_ebitda_eva": q(d_eva, ebitda) if ebitda > 0 else None, "r_ebitda_rep": q(db, ebitda_rep) if ebitda_rep > 0 else None,
        "cobertura": q(ebitda, i_b) if i_b and i_b > 0.05 and ebitda > 0 else None,   # con menos de 50 mil USD de interés el cociente no informa
        "r_nopat": q(db, nopat) if nopat > 0 else None, "r_nopat_rep": q(db, nopat_rep) if nopat_rep > 0 else None,
        "r_nopat_eva": q(d_eva, nopat) if nopat > 0 else None,
        "eva_sobre_deuda": q(eva, db), "eva_rep_sobre_deuda": q(eva_rep, db),
        # cuánto prestaría cada regla (M USD) y cuánto margen queda contra la deuda bancaria
        "limite": {"pn_basico": REF["pn_basico"]["valor"] * max(rpc, 0.0), "pn_max": REF["pn_max"]["valor"] * max(rpc, 0.0),
                   "ventas": REF["ventas"]["valor"] * ventas, "ebitda": REF["ebitda"]["valor"] * max(ebitda, 0.0)},
    }


def calcular() -> dict:
    import capital_empleado as CE
    M = CE.mensual()
    O = {r["ej"]: r for r in json.loads(F_ROIC.read_text(encoding="utf-8"))}
    A = _amortizaciones()
    # tasa media de amortización EJ21–EJ26 sobre los bienes de uso promedio, para estimar los años sin dato
    bu12 = M["Bienes de uso"].rolling(12, min_periods=12).mean()
    tasas = [A[e] / float(bu12[f"{e}-06"]) for e in A if f"{e}-06" in bu12.index and float(bu12[f"{e}-06"]) > 0.1]
    tasa_am = sum(tasas) / len(tasas) if tasas else 0.1
    filas = []
    for ej in sorted(O):
        ym = f"{ej}-06"
        if ym not in M.index or O[ej].get("eva") is None:
            continue
        o = O[ej]
        if ej in A:
            am, est = A[ej], False
        else:
            am, est = tasa_am * float(bu12.get(ym, M.loc[ym, "Bienes de uso"])), True
        filas.append(_fila(ej, ym, M, float(o["ventas"]), float(o["nopat_aj"]), float(o["nopat_rep_aj"]), float(o["eva"]), float(o["eva_rep"]),
                           o.get("kd"), am, est, o.get("i_prov")))
    # hoy: balance del último mes presentable y resultados de los 12 meses que terminan ahí
    hoy = None
    try:
        s = json.loads(F_SERIE.read_text(encoding="utf-8"))
        ym = s.get("ultimo_presentable") or s["ultimo"]
        f = next(x for x in s["meses"] if x["ym"] == ym)
        w = s.get("wacc_detalle", {}).get(ym, {})
        kd = w.get("kd_promedio") or w.get("kd")
        am = filas[-1]["amort"] if filas else 0.0          # amortización del último ejercicio como anual de los 12 meses
        hoy = _fila(int(ym[:4]) + (1 if int(ym[5:7]) >= 7 else 0), ym, M, float(f["ventas"]), float(f["nopat"]), float(f["nopat_rep"]),
                    float(f["eva"]), float(f["eva_rep"]), kd, am, True, w.get("i_prov"))
        hoy["id"] = f"12 m a {ym[5:7]}/{ym[2:4]}"
    except Exception:  # noqa: BLE001
        hoy = None
    return {
        "referencias": REF, "serie": filas, "hoy": hoy, "tasa_amortizacion_estimada": tasa_am,
        "notas": [
            "El límite del BCRA es por entidad: cada banco puede prestar hasta 1 vez (3 con aprobación del directorio) la responsabilidad patrimonial computable del cliente. Con varios bancos, el total del sistema puede superar ese número sin violar la norma.",
            "Deuda bancaria = todas las deudas financieras del balance de cierre, incluidos los préstamos a tasa 0 (el banco los ve en la Central de Deudores aunque el interés lo pague un proveedor).",
            "Deuda que paga interés = deuda bancaria + proveedores con costo: es la que usa el EVA. Un banco no la ve como deuda financiera, pero cobra interés dentro del precio.",
            "EBITDA = NOPAT oficial ÷ 0,65 + amortizaciones. Incluye los resultados de la macro (tenencia, remedición, intereses en pesos), como el balance que mira el banco; el repetible los saca.",
        ],
        "fuente": "EVA oficial del 01/12/2026 (rentabilidad/roic_descompuesto.json); saldos de cierre de capital_empleado.py; amortizaciones del mayor (finanzas_5a.json)",
    }


if __name__ == "__main__":
    d = calcular()
    for x in d["serie"] + ([d["hoy"]] if d["hoy"] else []):
        f = lambda v, n=2: "  n/c" if v is None else f"{v:5.{n}f}"
        print(f"{x['id']:10} RPC {x['rpc']:6.2f} DB {x['deuda_bancaria']:5.2f} +PC {x['deuda_eva']:6.2f} | D/PN {f(x['r_pn'])} ({f(x['r_pn_eva'],1)}) "
              f"D/V {f(x['r_ventas'],3)} ({f(x['r_ventas_eva'],3)}) D/EBITDA {f(x['r_ebitda'])} ({f(x['r_ebitda_eva'],1)}) cob {f(x['cobertura'],1)} "
              f"D/NOPAT {f(x['r_nopat'])} EVA {x['eva']:5.2f}{' *am' if x['amort_estimada'] else ''}")
    print("tasa amortización estimada", round(d["tasa_amortizacion_estimada"], 4))
