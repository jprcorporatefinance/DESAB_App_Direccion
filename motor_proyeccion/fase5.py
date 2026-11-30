"""Fase 5 · corrida de los tres estados integrados: historia desde el mayor, relaciones aprendidas, proyección con circularidad,
puente económico-financiero, caja diaria por banco y pruebas de cierre.

    motor_proyeccion/.venv/Scripts/python -X utf8 -m motor_proyeccion.fase5

Salidas en datos/fase5/: er_mensual.parquet, esp_mensual.parquet (historia + proyección), puente.parquet, caja_diaria.parquet,
relaciones.json, pruebas.json, resumen.json.
"""
from __future__ import annotations

import datetime as dt
import json

import numpy as np
import pandas as pd

from . import caja_bancos as CB
from . import caja_diaria as CD
from . import compras as CO
from . import config as C
from . import estados_hist as EH
from . import estados_proy as EP
from . import series

SAL = C.DATOS / "fase5"
F4 = C.DATOS / "fase4"


def _ej(m: str) -> int:
    return int(m[:4]) + (1 if int(m[5:7]) >= 7 else 0)


def puente(er: pd.DataFrame, esp: pd.DataFrame, sec: dict, amort: pd.Series, capex: pd.Series, conv: pd.Series | None = None) -> pd.DataFrame:
    """Del resultado a la variación de caja, partida por partida (método indirecto). esp con la convención del mayor (activo +, pasivo −).
    Un aumento de un activo resta caja; un aumento de un pasivo (más negativo) suma caja."""
    R = EH._rubros()
    d = esp.diff().iloc[1:]
    meses = d.index
    P = pd.DataFrame(index=meses)
    P["Resultado del período"] = er.loc[meses, R.RN]
    P["Amortizaciones (no mueven caja)"] = amort.reindex(meses).fillna(0.0)
    grupos = {"Cuentas por cobrar a clientes": ["Cuentas por cobrar a clientes en moneda"], "Bienes de cambio": ["Bienes de cambio"],
              "Proveedores (financiamiento espontáneo)": ["Proveedores de bienes y servicios"],
              "Otros créditos y deudas operativas": ["Créditos impositivos", "Otras cuentas por cobrar en moneda", "Deudas fiscales",
                                                     "Deudas laborales y previsionales", "Otras deudas", "Otras cuentas por cobrar no corrientes",
                                                     "Deudas fiscales no corrientes", "Otras deudas no corrientes"],
              "Inversiones financieras y participaciones": ["Inversiones financieras", "Participaciones en subsidiarias, asociadas y negocios conjuntos"],
              "Bienes de uso e intangibles (neto de amortización)": ["Bienes de uso", "Activos intangibles"],
              "Préstamos": ["Préstamos y otros pasivos financieros", "Préstamos y otros pasivos financieros no corrientes"]}
    for k, cols in grupos.items():
        P[k] = -d[[c for c in cols if c in d]].sum(1)
    P["Bienes de uso e intangibles (neto de amortización)"] -= P["Amortizaciones (no mueven caja)"]
    pn_cols = [c for c in d.columns if sec.get(c) == "PN"]
    P["Movimientos de patrimonio y diferencia de conversión"] = -d[pn_cols].sum(1) - P["Resultado del período"]
    P["Variación de caja"] = d["Caja y bancos"]
    P["Control (debe dar 0)"] = P.drop(columns=["Variación de caja"]).sum(1) - P["Variación de caja"]
    return P


def correr(log=print) -> dict:
    SAL.mkdir(parents=True, exist_ok=True)
    P = series.panel()
    hasta = P["hasta"]
    H = EH.construir(hasta)
    venta_ops = P["todos"]["Total"]
    H["_venta_ops"] = venta_ops
    Hc = CO.historia(hasta)
    compras_ops = Hc["compra"].sum(1).reindex(venta_ops.index).fillna(0.0)
    H["_compras_ops"] = compras_ops
    reparto, base = EP.reparto_renglones(hasta)
    H["_venta_ins_12m"] = base["venta_insumos_12m"]
    rel = EP.relaciones(H, hasta, venta_ops, compras_ops)
    rel["reparto_renglones"] = reparto
    log(f"relaciones: costo/ventas {rel['costo_sobre_ventas']:.3f}; β estructura {rel['beta_estructura']:.2f}; tasa mensual {rel['tasa_mensual_financiera']:.4f}; "
        f"caja mínima {rel['caja_minima_sobre_venta_mes']:.2f} × venta del mes; impuesto {rel['tasa_impuesto']:.2f}")
    F = pd.read_parquet(F4 / "pronostico.parquet")
    m = F.pivot_table(index="mes", columns="nodo", values="media")
    venta = pd.DataFrame({"insumos": m["Total"] - m["Rubro: Granos"], "granos": m["Rubro: Granos"]})
    cp = pd.read_parquet(F4 / "compras_proyeccion.parquet").groupby("mes").compra_usd.sum().reindex(venta.index)
    ov = CB.otros_valores_proy(hasta, venta_ops, venta.sum(1))
    cmin = CB.caja_minima_tesoreria()
    rel["caja_minima_disponible_tesoreria"] = cmin
    X = EP.proyectar(H, rel, reparto, venta, cp, hasta, otros_valores=ov, minimo_disponible=cmin)
    log(f"circularidad: {X['iteraciones']} iteraciones; cambio máximo de la deuda en la última {X['convergencia'][-1]:.4f} USD")

    # historia + proyección, mismas columnas
    er_h = EH.totalizar_er(H["er_usd"])
    esp_h = EH.resumen_esp(H["esp_usd"])
    sec = {b: a for a, b in esp_h.columns}
    esp_h.columns = [b for a, b in esp_h.columns]
    esp_h = esp_h.T.groupby(level=0).sum().T
    ER = pd.concat([er_h.assign(tipo="real"), X["er"].assign(tipo="proyectado")])
    ESP = pd.concat([esp_h.assign(tipo="real"), X["esp"][esp_h.columns].assign(tipo="proyectado")])
    ER.to_parquet(SAL / "er_mensual.parquet")
    X["recargos"].rename("recargos").to_frame().to_parquet(SAL / "recargos_proyectados.parquet")   # intereses cobrados a clientes (dentro de financieros)
    ESP.to_parquet(SAL / "esp_mensual.parquet")
    # puente: histórico (con amortización real del mayor) y proyectado
    am_h = EP.amortizacion_hist().reindex(esp_h.index).fillna(0.0)
    E_all = ESP.drop(columns="tipo")
    pu = puente(ER.drop(columns="tipo"), E_all, sec, pd.concat([am_h, X["amortizacion"]]), pd.concat([am_h * 0, X["capex"]]))
    pu["tipo"] = ["proyectado" if mm > hasta else "real" for mm in pu.index]
    pu.to_parquet(SAL / "puente.parquet")
    # caja diaria por banco
    X["_venta_mes"] = venta.sum(1)
    # caja diaria por banco: forma de la caja multiescala, total del motor (aprobado el 23/11). caja_diaria (reparto proporcional) queda
    # como respaldo cuando no está la multiescala.
    try:
        D = CB.construir(hasta, X, venta_ops, log=log)
        D["pases"].to_parquet(SAL / "pases_internos.parquet", index=False)
        D["reconciliacion"].to_csv(SAL / "caja_motor_vs_multiescala.csv", index=False, sep=";")
    except FileNotFoundError:
        log("sin caja multiescala: se usa el reparto proporcional")
        D = CD.construir(hasta, pu.loc[pu.tipo == "proyectado"], X, log=log)
    D["diaria"].to_parquet(SAL / "caja_diaria.parquet", index=False)
    # pruebas de cierre
    proy = ESP.tipo == "proyectado"
    tot = E_all.sum(1)
    pr = {"activo_igual_pasivo_mas_pn_proyectado_max_usd": float(tot[proy].abs().max()),
          "activo_igual_pasivo_mas_pn_real_max_usd": float(tot[~proy].abs().max()),
          "real_meses_que_no_cierran": int((tot[~proy].abs() > 1).sum()),
          "real_lectura": "asientos que Clarion parte entre dos meses (Fase 3, partida doble): el acumulado vuelve a cero",
          "puente_control_proyectado_max_usd": float(pu.loc[pu.tipo == "proyectado", "Control (debe dar 0)"].abs().max()),
          "caja_diaria_vs_mensual_max_usd": D["control_max_usd"], "caja_diaria_saldos_negativos": D.get("negativos"),
          "convergencia_iteraciones": X["iteraciones"], "convergencia_ultimo_cambio_usd": X["convergencia"][-1]}
    (SAL / "pruebas.json").write_text(json.dumps(pr, ensure_ascii=False, indent=1), encoding="utf-8")
    (SAL / "relaciones.json").write_text(json.dumps(rel, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    log("pruebas: " + json.dumps(pr, ensure_ascii=False))
    return {"H": H, "X": X, "rel": rel, "ER": ER, "ESP": ESP, "puente": pu, "D": D, "pruebas": pr, "hasta": hasta}


if __name__ == "__main__":
    correr()
