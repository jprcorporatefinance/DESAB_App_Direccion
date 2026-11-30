"""Impuestos · motor: Convenio Multilateral, prorrateo por sucursal, tasas municipales y posición de IVA.

Recibe una «base del mes» con la misma forma venga de donde venga (la planilla presentada, el ERP o una simulación):

  base = {"periodo": "2026-05",
          "por_jur": {actividad: {jur: base}}        ← base ya distribuida (planilla o simulación)
             ó "art2": {actividad: total}            ← se distribuye con el coeficiente unificado
          "art11": {actividad: {jur: base}},         ← comisiones de CyO y de granos (Art. 11)
          "deducciones": {jur: {ret, perc, aduana, banc, sirtac}},
          "saf_anterior": {jur: saldo a favor del mes anterior},
          "ingresos_sucursal": {sucursal: {"ars", "usd"}}, "tc": tipo de cambio de cierre}

y devuelve la liquidación por jurisdicción y actividad, el impuesto por negocio, el saldo a favor o a pagar y el prorrateo.
"""
from __future__ import annotations

from . import reglas as RG

DED = ("ret", "perc", "aduana", "banc", "sirtac")


def liquidar_cm(R: dict, base: dict, coef: dict | None = None) -> dict:
    coef = coef or R["coeficientes"]["valores"]
    jurs = list(coef)
    acts = {a["cod"]: a for a in R["actividades"]}
    por_jur = {k: dict(v) for k, v in (base.get("por_jur") or {}).items()}
    for cod, total in (base.get("art2") or {}).items():
        por_jur[cod] = {j: total * coef[j] for j in jurs}
    for cod, d in (base.get("art11") or {}).items():
        por_jur[cod] = {j: d.get(j, 0.0) for j in jurs}
    detalle, J = [], {j: {"base": 0.0, "impuesto": 0.0} for j in jurs}
    negocio = {}
    for cod, d in por_jur.items():
        a = acts.get(cod) or {"cod": cod, "nombre": cod, "regimen": "art2", "negocio": "otros", "alic": {}}
        if a["regimen"] == "no_gravada":
            detalle.append({"actividad": cod, "nombre": a["nombre"], "regimen": a["regimen"], "base": d, "impuesto": {j: 0.0 for j in jurs}})
            continue
        alic = base.get("alicuotas", {}).get(cod) or a["alic"]
        imp = {j: d.get(j, 0.0) * float(alic.get(j, 0.0)) for j in jurs}
        for j in jurs:
            J[j]["base"] += d.get(j, 0.0)
            J[j]["impuesto"] += imp[j]
        negocio[a.get("negocio", "otros")] = negocio.get(a.get("negocio", "otros"), 0.0) + sum(imp.values())
        detalle.append({"actividad": cod, "nombre": a["nombre"], "regimen": a["regimen"], "base": d, "alic": {j: alic.get(j, 0) for j in jurs}, "impuesto": imp})
    ded = {j: dict(v or {}) for j, v in (base.get("deducciones") or {}).items()}
    # SIRCREB y SIRTAC se registran en una sola cuenta (jurisdicción «*»): se reparten con el coeficiente unificado, que es
    # el que usa el padrón de la Comisión Arbitral para distribuir la recaudación. Si se carga el detalle por jurisdicción
    # de la consulta SIRCREB, ese reemplaza al reparto.
    glob = ded.pop("*", None) or {}
    for k, v in glob.items():
        for j in jurs:
            d = ded.setdefault(j, {})   # una jurisdicción sin deducciones propias (p. ej. 911 en 11-2026) también recibe su parte
            d[k] = float(d.get(k) or 0.0) + float(v or 0.0) * float(coef.get(j) or 0.0)
    saf = base.get("saf_anterior") or {}
    for j in jurs:
        x = J[j]
        for k in DED:
            x[k] = float((ded.get(j) or {}).get(k) or 0.0)
        x["saf_anterior"] = float(saf.get(j) or 0.0)
        neto = x["impuesto"] - x["saf_anterior"] - sum(x[k] for k in DED)
        x["a_pagar"] = max(neto, 0.0)
        x["saldo_favor"] = max(-neto, 0.0)
        x["nombre"] = RG.JUR.get(j, j)
        x["coef"] = coef.get(j)
    tot = {k: sum(J[j][k] for j in jurs) for k in ("base", "impuesto", "saf_anterior", "a_pagar", "saldo_favor") + DED}
    return {"periodo": base.get("periodo"), "jur": J, "total": tot, "actividades": detalle, "negocio": negocio, "coef": coef}


def prorrateo(R: dict, importe: float, ingresos_sucursal: dict, clave: str = "usd") -> list[dict]:
    """Reparte un importe entre sucursales en proporción a sus ingresos (la planilla usa la facturación en USD)."""
    cat = {s["nombre"]: s for s in R["sucursales"]}
    tot = sum(max(v.get(clave) or 0.0, 0.0) for v in ingresos_sucursal.values())
    out = []
    for n, v in ingresos_sucursal.items():
        p = max(v.get(clave) or 0.0, 0.0) / tot if tot else 0.0
        s = cat.get(n, {})
        out.append({"sucursal": n, "proporcion": p, "importe": importe * p, "cta_iibb": s.get("cta_iibb", ""), "cta_tasa": s.get("cta_tasa", ""),
                    "municipio": s.get("municipio", ""), "jur": s.get("jur", "")})
    return out


def tasas(R: dict, ingresos_sucursal: dict, montos_planilla: dict | None = None) -> dict:
    """Tasa de cada municipio: si hay planilla presentada se usa su monto; si no, venta del mes de las sucursales del
    municipio × alícuota efectiva de las reglas, menos el descuento por pago en término. Se reparte entre sus sucursales."""
    cat = {s["nombre"]: s for s in R["sucursales"]}
    por_mun = {}
    for n, v in ingresos_sucursal.items():
        m = (cat.get(n) or {}).get("municipio")
        if m:
            por_mun.setdefault(m, []).append((n, max(v.get("ars") or 0.0, 0.0)))
    out = {}
    planilla = {k.upper(): v for k, v in (montos_planilla or {}).items()}
    alias = {"GENERAL VILLEGAS": "VILLEGAS", "VENADO TUERTO": "VENADO", "MARCOS JUÁREZ": "MARCOS JUAREZ"}
    for m, info in R["municipios"].items():
        filas = por_mun.get(m, [])
        base = sum(x for _, x in filas)
        p = planilla.get(m.upper()) or planilla.get(alias.get(m.upper(), "")) or planilla.get(m.upper().replace("Á", "A"))
        if p is not None:
            monto, origen = float(p["monto"] if isinstance(p, dict) else p), "planilla presentada"
        else:
            bruto = base * float(R["tasas_alicuota"].get(m, 0.0))
            monto, origen = bruto * (1 - float(info.get("descuento", 0.0))), "regla (alícuota efectiva)"
        rep = [{"sucursal": n, "importe": monto * (x / base if base else (1 / len(filas) if filas else 0)), "cta_tasa": (cat.get(n) or {}).get("cta_tasa", "")}
               for n, x in filas]
        out[m] = {"base": base, "monto": monto, "origen": origen, "vto_dia": info.get("vto_dia"), "reparto": rep,
                  "alicuota_efectiva": monto / base if base else None}
    return out


def posicion_iva(df: float, cf: float, ret: float, perc: float, sld_inicio: float, credito_814: float = 0.0, devoluciones: float = 0.0) -> dict:
    """Saldo técnico (débito − crédito) y saldo de libre disponibilidad (retenciones, percepciones y saldo anterior)."""
    tecnico = df - cf - credito_814
    a_cuenta = ret + perc + sld_inicio - devoluciones
    if tecnico <= 0:
        return {"saldo_tecnico_fisco": 0.0, "saldo_tecnico_favor": -tecnico, "a_pagar": 0.0, "sld_cierre": a_cuenta, "tecnico": tecnico}
    neto = tecnico - a_cuenta
    return {"saldo_tecnico_fisco": tecnico, "saldo_tecnico_favor": 0.0, "a_pagar": max(neto, 0.0), "sld_cierre": max(-neto, 0.0), "tecnico": tecnico}


def base_desde_historico(reg: dict) -> dict:
    """La base del mes tal como la presentó la planilla 6. Desab. IIBB (para calibrar y para reproducir el asiento)."""
    I = reg["iibb"]
    por_jur, alic = {}, {}
    for cod, a in I["actividades"].items():
        por_jur[cod] = {j: v for j, v in a["base"].items()}
        if a.get("alic"):
            alic[cod] = a["alic"]
    ded = {j: {k: (I["jur"][j].get(k) or 0.0) for k in DED} for j in I["jur"]}
    saf = {j: I["jur"][j].get("saf_anterior") or 0.0 for j in I["jur"]}
    pr = (I.get("prorrateo") or {})
    return {"por_jur": por_jur, "alicuotas": alic, "deducciones": ded, "saf_anterior": saf,
            "ingresos_sucursal": pr.get("sucursales") or {}, "tc": pr.get("tc"), "origen": "planilla"}


def calibrar(R: dict, reg: dict) -> dict:
    """Recalcula el mes con el motor y lo compara contra la planilla presentada, jurisdicción por jurisdicción."""
    b = base_desde_historico(reg)
    L = liquidar_cm(R, b, coef=reg["iibb"].get("coef") or None)
    filas = []
    for j, x in L["jur"].items():
        p = reg["iibb"]["jur"].get(j, {})
        for k in ("impuesto", "saldo_favor", "a_pagar"):
            filas.append({"jur": j, "concepto": k, "motor": x[k], "planilla": p.get(k) or 0.0, "dif": x[k] - (p.get(k) or 0.0)})
    return {"liquidacion": L, "control": filas, "max_dif": max(abs(f["dif"]) for f in filas) if filas else None}
