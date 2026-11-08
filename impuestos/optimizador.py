"""Impuestos · optimizador: busca, mes a mes, dónde DESAB paga de más o paga antes de tiempo, y cuánto vale cada palanca.

Trabaja sobre la serie histórica (planillas presentadas 2024–2026 y los meses que calcule la plataforma). Cada palanca
trae la evidencia con números, el efecto anual estimado, el supuesto que usa y el paso siguiente. Son caminos legales
(exclusiones y reducciones de regímenes de recaudación, uso de saldos de libre disponibilidad, correcta asignación del
Convenio, revisión de bases y alícuotas), pero cada una se valida con el Estudio antes de aplicarla.

El costo de oportunidad del dinero inmovilizado se toma de Reglas › optimizador (tasa anual en pesos).
"""
from __future__ import annotations

import statistics as st

from . import historico as H, motor as M, reglas as RG

DED = ("ret", "perc", "banc", "sirtac", "aduana")
NOM_DED = {"ret": "retenciones", "perc": "percepciones", "banc": "retenciones bancarias (SIRCREB)", "sirtac": "SIRTAC (tarjetas)", "aduana": "percepciones aduaneras"}


def _ultimos(serie, n=12):
    return serie[-n:] if len(serie) > n else serie


def palancas(R: dict | None = None) -> dict:
    R = R or RG.leer()
    tasa = float(R["optimizador"]["tasa_anual_ars"])
    S = [s for s in H.serie() if "iibb_jur" in s]
    T = H.leer_todo()
    out = []
    if not S:
        return {"palancas": [], "aviso": "Todavía no hay histórico: importá las planillas presentadas (Impuestos › Histórico)."}
    U = _ultimos(S)
    tc = next((s["tc"] for s in reversed(S) if s.get("tc")), None)

    # 1 · saldos a favor de IIBB inmovilizados, jurisdicción por jurisdicción, y qué los genera
    for j, nom in RG.JUR.items():
        saldos = [(s["iibb_jur"].get(j) or {}).get("saldo_favor") or 0.0 for s in U]
        imp = [(s["iibb_jur"].get(j) or {}).get("impuesto") or 0.0 for s in U]
        ded = {k: [(s["iibb_jur"].get(j) or {}).get(k) or 0.0 for s in U] for k in DED}
        prom = st.mean(saldos) if saldos else 0.0
        if prom < 1e6:
            continue
        meses_favor = sum(1 for x in saldos if x > 0)
        tot_ded = {k: sum(v) for k, v in ded.items()}
        principal = max(tot_ded, key=tot_ded.get)
        exceso = sum(tot_ded.values()) - sum(imp)
        estacional = exceso <= 0
        accion = ({"banc": f"El saldo de {nom} es estacional: en 12 meses el impuesto superó a las deducciones. Conviene pedir la REDUCCIÓN (no la exclusión) de la alícuota de SIRCREB para los meses de menor venta y revisar las cuentas bancarias alcanzadas.",
                   "perc": f"El saldo de {nom} es estacional: en 12 meses el impuesto superó a las deducciones. Conviene pedir REDUCCIÓN de percepciones en los meses de menor venta y controlar que los proveedores perciban con la alícuota del padrón.",
                   "ret": f"El saldo de {nom} es estacional: pedir reducción de retenciones en los meses de menor venta."}.get(principal) if estacional else None) or {
            "banc": f"Pedir la exclusión o la reducción de la alícuota de SIRCREB ante {nom}: en 12 meses las bancarias sumaron $ {tot_ded['banc']/1e6:,.1f} M contra $ {sum(imp)/1e6:,.1f} M de impuesto.",
            "perc": f"Pedir el certificado de exclusión o reducción de percepciones en {nom} (régimen para contribuyentes con saldo a favor recurrente) y revisar que los proveedores perciban con la alícuota del padrón.",
            "ret": f"Pedir la exclusión o reducción de retenciones en {nom} y revisar los agentes que retienen por encima del padrón.",
        }.get(principal, f"Revisar {NOM_DED[principal]} en {nom}.")
        out.append({"id": f"saf_{j}", "grupo": "Ingresos Brutos", "titulo": f"Saldo a favor inmovilizado en {nom}",
                    "evidencia": f"Saldo a favor promedio de los últimos {len(U)} meses: $ {prom/1e6:,.1f} M ({meses_favor} de {len(U)} meses a favor). "
                                 f"Lo genera sobre todo {NOM_DED[principal]}: $ {tot_ded[principal]/1e6:,.1f} M en el período. Deducciones menos impuesto: $ {exceso/1e6:,.1f} M.",
                    "efecto_anual": prom * tasa, "supuesto": f"Costo de oportunidad {tasa:.0%} anual sobre el saldo promedio inmovilizado.",
                    "accion": accion, "confianza": "alta" if meses_favor >= len(U) * 0.75 and not estacional else "media",
                    "serie": {"periodos": [s["periodo"] for s in U], "saldo_favor": saldos, "impuesto": imp, **ded}})

    # 2 · pagar en una jurisdicción mientras otra acumula saldo a favor
    pagado_con_favor = 0.0
    for s in U:
        J = s["iibb_jur"]
        if any((J[j].get("saldo_favor") or 0) > 1e6 for j in J):
            pagado_con_favor += sum((J[j].get("a_pagar") or 0) for j in J)
    if pagado_con_favor > 1e6:
        out.append({"id": "compensacion", "grupo": "Ingresos Brutos", "titulo": "Pagos de IIBB en una provincia con saldo a favor en otra",
                    "evidencia": f"En los últimos {len(U)} meses se pagaron $ {pagado_con_favor/1e6:,.1f} M en jurisdicciones con saldo a pagar mientras otras tenían saldo a favor.",
                    "efecto_anual": 0.0, "supuesto": "No se suma al total: es otra forma de liberar los saldos a favor de las palancas anteriores.",
                    "accion": "Evaluar con el Estudio la transferencia o compensación de saldos entre jurisdicciones: no es automática y requiere trámite ante cada fisco. Mientras tanto, priorizar exclusiones en la provincia que acumula.",
                    "confianza": "media"})

    # 3 · saldo de libre disponibilidad de IVA
    iva = [s for s in S if s.get("iva_sld_cierre") is not None] or [s for s in H.serie() if s.get("iva_sld_cierre") is not None]
    if iva:
        Ui = _ultimos(iva)
        sld = [s.get("iva_sld_cierre") or 0.0 for s in Ui]
        prom = st.mean(sld)
        ret = [s.get("iva_ret") or 0.0 for s in Ui]
        if prom > 1e6:
            out.append({"id": "iva_sld", "grupo": "IVA", "titulo": "Saldo de libre disponibilidad de IVA",
                        "evidencia": f"Saldo de libre disponibilidad promedio de {len(Ui)} meses: $ {prom/1e6:,.1f} M. Retenciones de IVA sufridas (granos, sobre todo): $ {sum(ret)/1e6:,.1f} M.",
                        "efecto_anual": prom * tasa, "supuesto": f"Costo de oportunidad {tasa:.0%} anual sobre el saldo promedio.",
                        "accion": "Usar el saldo para cancelar anticipos y saldo de Ganancias y otros impuestos nacionales (compensación), pedir la devolución del excedente de retenciones de granos y mantener vigente el certificado de exclusión de retenciones.",
                        "confianza": "alta", "serie": {"periodos": [s["periodo"] for s in Ui], "sld": sld, "ret": ret}})

    # 4 · tasas municipales: alícuota efectiva por municipio y su variación
    filas = []
    for per, reg in sorted(T.items())[-12:]:
        if "tasas" not in reg or "iibb" not in reg:
            continue
        ing = (reg["iibb"].get("prorrateo") or {}).get("sucursales") or {}
        cat = {s["nombre"]: s for s in R["sucursales"]}
        base_mun = {}
        for n, v in ing.items():
            m = (cat.get(n) or {}).get("municipio")
            if m:
                base_mun[m] = base_mun.get(m, 0.0) + (v.get("ars") or 0.0)
        for m, x in reg["tasas"]["municipios"].items():
            nombre = next((k for k in R["municipios"] if k.upper().replace("Á", "A").startswith(m.upper().replace("Á", "A")[:6])), m)
            b = base_mun.get(nombre)
            filas.append({"periodo": per, "municipio": nombre, "monto": x["monto"], "base": b, "efectiva": x["monto"] / b if b else None})
    if filas:
        anual = sum(f["monto"] for f in filas) * 12 / max(len({f["periodo"] for f in filas}), 1)
        por_mun = {}
        for f in filas:
            por_mun.setdefault(f["municipio"], []).append(f)
        volatiles = [m for m, fs in por_mun.items() if len([f for f in fs if f["efectiva"]]) >= 3 and
                     st.pstdev([f["efectiva"] for f in fs if f["efectiva"]]) > 0.5 * st.mean([f["efectiva"] for f in fs if f["efectiva"]])]
        red = float(R["optimizador"].get("reduccion_base_tasas", 0.1))
        out.append({"id": "tasas", "grupo": "Tasas municipales", "titulo": "Base imponible de las tasas municipales",
                    "evidencia": f"Tasas de los últimos 12 meses anualizadas: $ {anual/1e6:,.1f} M en {len(por_mun)} municipios. "
                                 + (f"Alícuota efectiva muy variable en {', '.join(volatiles)}: revisar qué entra en la base." if volatiles else "Alícuotas efectivas estables."),
                    "efecto_anual": anual * red, "supuesto": f"Reducción de {red:.0%} de la base al excluir conceptos que las ordenanzas no gravan (a confirmar ordenanza por ordenanza).",
                    "accion": "Comparar la base que se declara en cada municipio con su ordenanza tributaria: diferencias de cambio, recuperos de gastos, ventas por cuenta y orden y ventas de sucursales de otro municipio.",
                    "confianza": "baja", "detalle": filas})

    # 5 · valor de un punto de coeficiente del Convenio (para la carga del CM05)
    ult = next((T[p] for p in sorted(T, reverse=True) if "iibb" in T[p]), None)
    if ult:
        acts = ult["iibb"]["actividades"]
        coef = ult["iibb"]["coef"]
        base_total = {}
        for cod, a in acts.items():
            if a["regimen"] == "art2":
                tot = sum(v for j, v in a["base"].items() if coef.get(j))
                base_total[cod] = (tot, a.get("alic") or {})
        pares = []
        for j1 in RG.JUR:
            for j2 in RG.JUR:
                if j1 >= j2:
                    continue
                d = sum(tot * 0.01 * (float(al.get(j1, 0)) - float(al.get(j2, 0))) for tot, al in base_total.values()) * 12
                pares.append({"de": RG.JUR[j2], "a": RG.JUR[j1], "impuesto_anual": d})
        pares.sort(key=lambda x: -abs(x["impuesto_anual"]))
        top = pares[0] if pares else None
        if top:
            out.append({"id": "cm05", "grupo": "Ingresos Brutos", "titulo": "Asignación de ingresos y gastos en el CM05",
                        "evidencia": f"Con la base del último mes, mover 1 punto del coeficiente de {top['a']} a {top['de']} cambia el impuesto anual en $ {abs(top['impuesto_anual'])/1e6:,.1f} M (alícuotas distintas para la misma actividad).",
                        "efecto_anual": abs(top["impuesto_anual"]) * 0.5, "supuesto": "Medio punto de coeficiente corregido por una mejor asignación de gastos soportados (supuesto, a validar).",
                        "accion": "Antes de cargar el CM05 (vence el 31/12), revisar que cada gasto computable esté asignado a la jurisdicción donde se soporta (Art. 2 del Convenio) y que no se computen gastos no computables. La plataforma simula el coeficiente con cada criterio.",
                        "confianza": "media", "detalle": pares})

    out.sort(key=lambda p: -(p.get("efecto_anual") or 0))
    total = sum(p.get("efecto_anual") or 0 for p in out)
    return {"palancas": out, "total_anual": total, "total_anual_usd": total / tc if tc else None, "tc": tc,
            "meses": len(S), "desde": S[0]["periodo"], "hasta": S[-1]["periodo"], "tasa_anual": tasa}


def simular_coeficientes(R: dict, periodo: str, coef_nuevo: dict) -> dict:
    """Recalcula un mes presentado con otros coeficientes: cuánto cambia el impuesto en cada jurisdicción."""
    reg = H.leer_todo()[periodo]
    b = M.base_desde_historico(reg)
    coef_viejo = reg["iibb"]["coef"]
    art2 = {}
    for cod, a in reg["iibb"]["actividades"].items():
        if a["regimen"] == "art2":
            art2[cod] = sum(v for j, v in a["base"].items() if coef_viejo.get(j))
            b["por_jur"].pop(cod, None)
    b["art2"] = art2
    A = M.liquidar_cm(R, b, coef=coef_viejo)
    B = M.liquidar_cm(R, b, coef=coef_nuevo)
    return {"actual": {j: x["impuesto"] for j, x in A["jur"].items()}, "simulado": {j: x["impuesto"] for j, x in B["jur"].items()},
            "diferencia_mes": B["total"]["impuesto"] - A["total"]["impuesto"]}
