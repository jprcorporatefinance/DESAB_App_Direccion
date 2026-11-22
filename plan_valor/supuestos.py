"""Libro de supuestos únicos del plan de creación de valor (fase 1).

Una sola fuente para todo el plan: macro, mercado de granos (A3), costo de capital, demanda habitual, restricción de precio,
logística, capital de trabajo, riesgo y liquidez. Cada supuesto lleva su valor, su fuente y su fecha de medición; no se
calcula nada nuevo que ya exista en la plataforma: se lee de donde vive.

    python -X utf8 -m plan_valor.supuestos      -> plan_valor/datos/supuestos.json
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib

import pandas as pd

AQUI = pathlib.Path(__file__).parent
SALIDA = AQUI / "datos" / "supuestos.json"
BI = pathlib.Path("C:/Users/j_p_r/jpr/desab-clarion-mcp/desab_bi/datos")
VALOR = AQUI.parent / "datos" / "valor"
MESES_EJ27 = [f"{2026 + (i >= 6)}-{(i + 6) % 12 + 1:02d}" for i in range(12)]          # 2026-07 … 2027-06
UNIDAD_RUBRO = {"FITOSANITARIOS": "fito", "SEMILLAS": "sem", "FERTILIZANTES": "fert", "VARIOS": "var", "COMBUSTIBLES": "comb"}


def _s(valor, fuente: str, fecha: str | None = None, nota: str | None = None) -> dict:
    d = {"valor": valor, "fuente": fuente}
    if fecha:
        d["fecha"] = fecha
    if nota:
        d["nota"] = nota
    return d


def _json(p: pathlib.Path) -> dict:
    return json.load(open(p, encoding="utf-8"))


def costo_capital() -> dict:
    import config as C
    from agentes import herramientas as H
    k = H.costo_capital()
    return {
        "eva": _s({"wacc": C.WACC, "wacc_fuentes_con_costo": C.WACC_CON_COSTO, "ke": C.KE, "kd_bancos": C.KD_BANCO, "t": C.TASA_IMPUESTO},
                  "rentabilidad/roic_descompuesto.json (costo efectivo medido)", H.VIGENCIA_COSTO_CAPITAL,
                  "Mide el EVA: capital bruto × WACC de todas las fuentes a su costo efectivo, incluidos los proveedores a tasa 0."),
        "pesos": _s(k.get("pesos"), "agentes.herramientas.costo_capital", H.VIGENCIA_COSTO_CAPITAL),
        "valuacion": _s(None, "valuacion/ (sesión valor-solvencia)", None,
                        "Para valuar se usa el costo de oportunidad de mercado (Damodaran–Pereiro, sin doble conteo); el subsidio del "
                        "proveedor entra aparte en el APV. No se mezcla con el 4,97 % del EVA."),
    }


def macro() -> dict:
    import presupuesto_org as PO
    m = PO._macro()
    return {"escenario": _s(m, m.get("fuente", "presupuesto_org MACRO_DEFECTO"), "2026-10-06",
                            "Escenario de la Dirección (tabla macro de presupuesto_org; se edita allí)."),
            "sensibilidad_ventas": _s({"elasticidad_ingreso_productor": m.get("elasticidad_ingreso"), "sigma_macro": m.get("sigma_macro"),
                                       "peso_soja": m.get("peso_soja")}, "presupuesto_org/estimacion.py", "2026-10-29",
                                      "Venta plaza × rubro = tendencia + ritmo + macro por 1/σ²; el ruido año a año es ~46 %: domina la macro.")}


def granos_a3() -> dict:
    from agentes import herramientas as H
    try:
        p = H.posicion_granos({})
        r = p["resumen"]
        return {"precios": _s(r["precios"], "A3 (ajustes diarios, módulo granos)", r["fecha_ajuste"]),
                "exposicion_abierta_usd": _s(round(r["exposicion_abierta_usd"]), "granos.cobertura", r["fecha_ajuste"]),
                "canje_esperado": _s({"usd": round(r["canje_esperado_usd"]), "t": r["canje_esperado_t"]}, "granos.posiciones (ERP)", r["fecha_ajuste"]),
                "regla": _s("Consignación: comisión y servicio, no diferencial de precio. Canje en kilos fijos cubierto el mismo día; "
                            "se guarda sólo con el futuro vendido y carry > costo × días/365 + almacenaje.", "informe de granos y propuesta 28")}
    except Exception as e:   # noqa: BLE001 — sin VPN o sin ajustes del día
        return {"error": str(e)}


def demanda_habitual() -> dict:
    """Perfil mensual y tendencia de venta por rubro (EJ22–EJ26), desde el EVA por renglón."""
    x = pd.read_csv(BI / "costo" / "eva_renglones.csv.gz", sep=";", low_memory=False, usecols=["f_mov", "ej", "rubro_nombre", "unidad_negocio", "venta_usd"])
    x = x[(x.ej >= 2022) & (x.ej <= 2026)]
    x["mes"] = pd.to_datetime(x.f_mov, errors="coerce").dt.month
    x["hoja"] = x.rubro_nombre.map(UNIDAD_RUBRO).fillna("otro")
    out = {}
    for h, g in x.groupby("hoja"):
        anual = g.groupby("ej").venta_usd.sum()
        perfil = (g.groupby(["ej", "mes"]).venta_usd.sum() / anual).groupby("mes").mean()
        disp = (g.groupby(["ej", "mes"]).venta_usd.sum() / anual).groupby("mes").std()
        out[h] = {"venta_anual_musd": {int(e): round(v / 1e6, 2) for e, v in anual.items()},
                  "perfil_mensual": {int(m): round(v, 4) for m, v in perfil.items()},
                  "desvio_perfil": {int(m): round(v, 4) for m, v in disp.items()},
                  "variacion_anual_media": round(float(anual.pct_change().abs().mean()), 3)}
    return _s(out, "desab_bi eva_renglones.csv.gz (venta por factura en USD)", "EJ22–EJ26",
              "La demanda de insumos sigue la campaña: fina (mar–jun) y gruesa (ago–dic). Granos va aparte (informe de granos).")


def precio() -> dict:
    e = _json(VALOR / "out_elast.json")["rubro"]
    pvm = _json(VALOR / "out_pvm.json")["total"]
    ult = [r for r in pvm if r.get("ej", 0) >= 2022]
    return {"elasticidad": _s({k: {"beta": round(v["beta"], 2), "se": round(v["se"], 2)} for k, v in e.items()},
                              "valor/analisis a_elast (cantidad contra precio relativo por producto)", "out_elast.json",
                              "Fito −2,8, semillas −2,1, fertilizantes −1,4: subir el precio 1 % baja la cantidad más de 1 %. "
                              "El precio no es palanca: las palancas son mezcla, costo, servicio, capital y volumen."),
            "efecto_precio_reciente": _s([{"ej": r["ej"], "precio": round(r["precio"]), "costo": round(r["costo"]), "volumen": round(r["volumen"]),
                                           "mix": round(r["mix"])} for r in ult], "valor/analisis a_pvm (precio–volumen–mezcla del margen)"),
            "regla": _s("Precio = lista del cotizador con piso; el plazo se cobra con la lista por plazo (WACC con costo 6,48 %).",
                        "cotizador y política de precios 21/11/2026")}


def logistica() -> dict:
    mm = _json(BI / "costo" / "motor_mix.json")
    return {"actividades_musd": _s({k: round(v, 2) for k, v in mm["pools_bienes"].items()}, "motor de mix (costeo por actividad EJ26)", mm["generado"][:10]),
            "recuperos_musd": _s({k: round(v, 2) for k, v in mm["recuperos"].items()}, "motor de mix: recuperos registrados en Servicios", mm["generado"][:10]),
            "pedidos_chicos": _s({k: mm["pedidos"][k] for k in ("facturas", "chicos", "ventas_chicos", "act_chicos", "eva_chicos", "mediana_chico")},
                                 "motor de mix", mm["generado"][:10], "Las facturas de menos de 1.000 USD consumen 3,55 M de actividades."),
            "evitable": _s(mm["evitable"], "supuesto JPR del motor de mix (parte de cada actividad que desaparece en 12 meses)"),
            "capacidad": _s(None, "a relevar", None, "Falta la capacidad física (planta de fertilizantes, depósitos, flota y tiempos de "
                                                      "despacho): pedido al cliente pendiente desde el 20/10.")}


def capital() -> dict:
    st = pd.DataFrame(_json(VALOR / "out_stock.json")["rubro"])
    st = st[st.dio.notna()]
    ult = st[st.ej == st.ej.max()][["rubro", "dio", "gmroi"]]          # último ejercicio cerrado con días de stock medidos
    pal = _json(AQUI.parent / "pentagono" / "datos" / "palancas.json") if (AQUI.parent / "pentagono" / "datos" / "palancas.json").exists() else {}
    return {"dias_stock_por_rubro": _s({r.rubro: round(r.dio, 1) for r in ult.itertuples()}, "valor/analisis a_stock", f"EJ{int(st.ej.max()) % 100}"),
            "metas_palancas": _s(pal.get("metas"), "pentagono/palancas.py (cuartil favorable de los ejercicios con spread repetible > 0)", "2026-11-19"),
            "deudores_dias": _s(105, "causas_resumen (deudores 40,5 M / venta diaria EJ26)", "EJ26"),
            "caja_minima": _s(2_950_000, "tesorería (posicion_caja)", "2026-11-09")}


def riesgo() -> dict:
    return {"concentracion_corteva": _s(0.29, "causas: grupo Corteva sobre compras", "EJ26", "Si acorta el plazo, la caja no tiene respaldo."),
            "proveedores_sobre_capital": _s(0.73, "causas: proveedores financian el capital", "EJ26"),
            "macro_en_el_resultado": _s(0.80, "resultado repetible: parte del NOPAT EJ13–26 que vino de la macro", "EJ13–EJ26",
                                        "Sin las rentas macro el EVA acumulado es −18,5 M: el plan no puede contar con ellas.")}


def generar() -> dict:
    out = {"generado": dt.datetime.now().isoformat(timespec="seconds"), "ejercicio": "EJ27 (jul-2026 a jun-2027)", "meses": MESES_EJ27,
           "costo_capital": costo_capital(), "macro": macro(), "granos_a3": granos_a3(), "demanda": demanda_habitual(), "precio": precio(),
           "logistica": logistica(), "capital": capital(), "riesgo": riesgo(),
           "restricciones_del_plan": {
               "liquidez": "La caja diaria proyectada nunca debajo de la caja mínima (2,95 M USD) sin financiamiento ya acordado.",
               "solvencia": "Cada ejercicio mejora Altman Z″ y deuda / flujo; la deuda no supera el techo de Donaldson (sesión valor-solvencia).",
               "riesgo": "Posición de granos calzada en el día; ninguna palanca depende de alargar el plazo de Corteva.",
               "precio": "Sin subas de precio de lista por encima del mercado (elasticidades > 1 en valor absoluto)."}}
    SALIDA.parent.mkdir(exist_ok=True)
    SALIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return out


if __name__ == "__main__":
    o = generar()
    print("supuestos:", {k: ("error" if isinstance(v, dict) and "error" in v else "ok") for k, v in o.items() if isinstance(v, dict)})
