"""Fase 5 · motor contra caja multiescala, concepto por concepto (método directo), noviembre 2026 a junio 2027.

El motor da el flujo por el método indirecto (puente). Acá se pasa a método directo con los renglones del estado de resultados
proyectado y las variaciones del balance, y se agrupa en los mismos conceptos que la caja multiescala:

  Cobros a clientes, neto de los cheques que quedan en cartera
      motor: ventas + comisiones de cuenta y orden + otros resultados por ventas − aumento de cuentas por cobrar − aumento de la
             cartera de cheques, certificados y remesas (la multiescala no cuenta la cartera: un cheque entra cuando se deposita)
      multiescala: cobros por negocio + depósitos de cheques de terceros
  Pagos a proveedores            motor: costo de ventas − aumento de bienes de cambio + aumento de proveedores
  Impuestos y otras partidas     motor: impuesto a las ganancias + créditos impositivos, deudas fiscales, laborales y otras
  Estructura                     motor: gastos de comercialización, administración y logística sin amortización + otros ingresos
                                 y egresos + participaciones; multiescala: sueldos, cargas, gastos y otros
  Intereses y recargos           motor: resultados financieros; multiescala: intereses de la deuda
  Inversiones                    motor: bienes de uso + inversiones financieras; multiescala: inversiones, FCI y coberturas
  Capital de la deuda            motor: préstamos (toma o cancela para sostener la caja mínima); multiescala: cronograma
  = Variación del disponible

Límite de la comparación: la multiescala lleva el IVA dentro de cobros y pagos y lo paga en «impuestos»; el motor trabaja sin IVA
en el resultado y lo deja en las partidas impositivas. Por eso la lectura firme es la suma comercial (cobros − proveedores −
impuestos), no cada renglón por separado.

    motor_proyeccion/.venv/Scripts/python -X utf8 -m motor_proyeccion.caja_conceptos
"""
from __future__ import annotations

import json

import pandas as pd

from . import caja_bancos as CB
from . import config as C

F5 = C.DATOS / "fase5"
CONCEPTOS = ["Cobros a clientes (neto de cartera)", "Pagos a proveedores", "Impuestos y otras partidas operativas", "Estructura",
             "Intereses y recargos", "Inversiones", "Capital de la deuda"]
FILA_CONCEPTO = {"cob_insumos": 0, "cob_combustibles": 0, "cob_servicios": 0, "cob_granos": 0, "chq_terceros": 0,
                 "prov_corteva": 1, "prov_otros": 1, "prov_cheques": 1, "gra_pagar": 1,
                 "imp_iva": 2, "imp_ganancias": 2, "imp_iibb_cm": 2, "imp_iibb_agente": 2, "imp_otros": 2,
                 "sueldos": 3, "cargas": 3, "gastos": 3, "otros": 3, "internos": 3,
                 "fin_intereses": 4, "coberturas_a3": 5, "rend_fci": 5, "inversiones": 5, "fin_capital": 6, "fin_capital_tasa0": 6}


def multiescala(meses: list[str]) -> tuple[pd.DataFrame, dict]:
    """Por concepto y mes: lo real hasta el último día real y lo proyectado después (sin diferencia de cambio)."""
    J = json.loads((C.RAIZ / "datos" / "tesoreria_multiescala" / "caja_multiescala.json").read_text(encoding="utf-8"))
    ult = J["ultimo_real"]
    T = pd.DataFrame(0.0, index=meses, columns=CONCEPTOS)
    for fuente, cond in (("real", lambda d: d <= ult), ("proyectado", lambda d: d > ult)):
        for fila, dd in J[fuente].items():
            if fila not in FILA_CONCEPTO:
                continue
            for dia, cent in dd.items():
                if dia[:7] in T.index and cond(dia):
                    T.at[dia[:7], CONCEPTOS[FILA_CONCEPTO[fila]]] += cent / 100.0
    return T, {"ultimo_real": ult, "foto": J["foto"]}


def motor(meses: list[str], real: bool = False) -> pd.DataFrame:
    """Método directo desde el resultado y el balance. real=True: los mismos renglones sobre meses reales (mayor), para comparar."""
    er = pd.read_parquet(F5 / "er_mensual.parquet")
    pu = pd.read_parquet(F5 / "puente.parquet")
    if real:
        ov = CB.otros_valores_hist(meses[-1])
    else:
        rc = pd.read_csv(F5 / "caja_motor_vs_multiescala.csv", sep=";").set_index("mes")
        hasta = str(pd.Period(meses[0], "M") - 1)
        ov = pd.concat([CB.otros_valores_hist(hasta).loc[[hasta]], rc.otros_valores_fin])
    d_ov = ov.diff().reindex(meses)
    e, p = er.loc[meses], pu.loc[meses]
    T = pd.DataFrame(index=meses, columns=CONCEPTOS, dtype=float)
    T[CONCEPTOS[0]] = (e["Ventas netas de bienes y servicios"] + e["Comisiones por operaciones de cuenta y orden"]
                       + e["Otros resultados por ventas de bienes y servicios"] + p["Cuentas por cobrar a clientes"] - d_ov)
    T[CONCEPTOS[1]] = e["Costo de bienes vendidos y servicios prestados"] + p["Bienes de cambio"] + p["Proveedores (financiamiento espontáneo)"]
    T[CONCEPTOS[2]] = e["Impuesto a las ganancias"] + p["Otros créditos y deudas operativas"]
    T[CONCEPTOS[3]] = (e[["Gastos de comercialización", "Gastos de administración", "Gastos de logística", "Otros ingresos y egresos",
                          "Resultado por participaciones en subsidiarias, asociadas y negocios conjuntos"]].sum(1)
                       + p["Amortizaciones (no mueven caja)"] + p["Movimientos de patrimonio y diferencia de conversión"])
    T[CONCEPTOS[4]] = e["Resultados financieros y por tenencia (incluido el RECPAM)"]
    T[CONCEPTOS[5]] = p["Inversiones financieras y participaciones"] + p["Bienes de uso e intangibles (neto de amortización)"]
    T[CONCEPTOS[6]] = p["Préstamos"]
    ctrl = (T.sum(1) - (p["Variación de caja"] - d_ov)).abs().max()
    # en lo real quedan los asientos que Clarion parte entre dos meses (Fase 3): se tolera hasta 0,1 M USD en un mes
    assert ctrl < (1e5 if real else 1.0), f"el método directo no cierra con el puente: {ctrl}"
    return T


def comparar(log=print) -> dict:
    rc = pd.read_csv(F5 / "caja_motor_vs_multiescala.csv", sep=";")
    meses = [m for m in rc.mes if m <= "2027-06"]
    Mo = motor(meses)
    Mu, info = multiescala(meses)
    meses_ant = [str(pd.Period(m, "M") - 12) for m in meses]
    Ra = motor(meses_ant, real=True)
    Ra.index = meses                                   # real del año anterior, alineado al mes
    filas = []
    for c in CONCEPTOS:
        for m in meses:
            filas.append({"concepto": c, "mes": m, "motor": float(Mo.at[m, c]), "multiescala": float(Mu.at[m, c]),
                          "real_anio_anterior": float(Ra.at[m, c])})
    D = pd.DataFrame(filas)
    D["diferencia"] = D.motor - D.multiescala
    D.to_csv(F5 / "caja_por_concepto.csv", index=False, sep=";")
    R = D.groupby("concepto", sort=False)[["motor", "multiescala", "real_anio_anterior", "diferencia"]].sum()
    # lectura firme: operativo (cobros − proveedores − impuestos − estructura − intereses), inversiones y capital de la deuda
    grupo = {c: ("Operativo" if i <= 4 else "Inversiones" if i == 5 else "Capital de la deuda") for i, c in enumerate(CONCEPTOS)}
    G = {k: X.T.groupby(grupo).sum().T for k, X in (("motor", Mo), ("multiescala", Mu), ("real_anio_anterior", Ra))}
    log((R / 1e6).round(2).to_string())
    return {"detalle": D, "resumen": R, "info": info, "motor": Mo, "multiescala": Mu, "real_anio_anterior": Ra, "grupos": G}


if __name__ == "__main__":
    r = comparar()
    pd.set_option("display.width", 250)
    for k, G in r["grupos"].items():
        print(k)
        G = G.assign(Total=G.sum(1))
        print((G.T / 1e6).round(2).assign(suma=lambda x: x.sum(1)).to_string())
