"""
Análisis de costos de DESAB para fijar precios (sólo lectura sobre la réplica).

  estructura(desde, hasta)  gastos variables y fijos cuenta por cuenta, ventas agro por rubro,
                            notas de crédito de proveedores, recupero de fletes, mes en curso
  proveedores(meses)        plazo, volumen, NC y tasa de financiamiento implícita de cada proveedor
  productos(n)              por producto: último costo, proveedor, plazo, tasa, días en stock, precio medio
  pendientes(cliente)       mercadería facturada que el cliente no retiró

Criterio contable: se suman los asientos operativos y manuales y se excluyen el asiento de cierre
(refundición, Tipo '0') y los ajustes (AC, AD, AJR); así cada cuenta muestra el gasto del período.
"""
from __future__ import annotations

import datetime as dt
import math
import statistics

# rubro 5 = combustibles: es otro negocio, se excluye de la base agro
RUBRO_COMB = 5
# Signo: en cbtesitems las NC ya traen Cantidad negativa (2007–2026 sin excepciones), así que Cantidad × precio ya resta.
# Antes se multiplicaba por −1 y las NC se sumaban como venta. SG = 1 deja intactas las consultas que lo usan.
SG = "1"
VTA = f"{SG}*i.Cantidad*CASE WHEN c.IdMoneda=2 THEN i.ImporteUnitarioM2 ELSE i.ImporteUnitario/NULLIF(i.CotizacionM2,0) END"
COS = f"{SG}*i.Cantidad*CASE WHEN c.IdMoneda=2 THEN i.Costo ELSE i.Costo/NULLIF(i.CotizacionM2,0) END"
WV = "c.IDStatus<>0 AND c.TipoCbte IN ('FC','NC') AND i.IdArticulo<>0"
OPER = "NOT (a.Tipo='0' OR a.Tipo_Cbte IN ('AC','AD','AJR'))"
COSTOS_MERC = "('510101','510102','510103','510104','510112','510201','510202','510910')"

# clasificación: (clave, tipo, nombre, condición SQL sobre la descripción d o la cuenta c)
CLASES = [
    ("comb", "X", "Combustibles (otro negocio)", "LEFT(c,4)='5109'"),
    ("interno", "X", "Cargos internos entre unidades", "LEFT(c,9)='510108035' OR LEFT(c,6) IN ('510117','510118','510119')"),
    ("fin", "X", "Intereses y resultados financieros (los cubre el WACC)", "d LIKE '%INTERES%PREST%' OR d LIKE '%RES. EXPOSICION%' OR d LIKE '%DIF%CAMBIO%'"),
    ("gan", "X", "Impuesto a las ganancias (va sobre la utilidad)", "d LIKE '%GANANCIAS%'"),
    ("iibb", "V", "Ingresos brutos", "d LIKE '%INGRESOS BRUTOS%' OR d LIKE '%IIBB%'"),
    ("idc", "V", "Impuesto a los débitos y créditos (neto del cómputo)", "d LIKE '%25413%' OR d LIKE '%MOVIMIENTOS BANCARIOS%'"),
    ("sellos", "V", "Impuesto de sellos", "d LIKE '%SELLOS%'"),
    ("fl_abast", "V", "Flete de abastecimiento (proveedor → depósito)", "d LIKE '%FLETE%' AND (d LIKE '%ABASTEC%' OR d LIKE '%CPYD%' OR d LIKE '%CP Y D%')"),
    ("fl_entrega", "V", "Flete de entrega y entre depósitos", "d LIKE '%FLETE%'"),
    ("comis", "V", "Comisiones y honorarios comerciales", "d LIKE '%HONORARIOS COMERCIALES%' OR d LIKE '%COMISION%'"),
    ("bonif", "V", "Bonificaciones otorgadas a clientes", "d LIKE '%BONIFICACION%'"),
    ("incob", "V", "Deudores incobrables", "d LIKE '%INCOBRABLE%'"),
    ("tarj", "V", "Costo de tarjetas agro", "d LIKE '%TARJETA%'"),
    ("banc", "V", "Gastos bancarios", "d LIKE '%GASTOS BANCARIOS%'"),
    ("pub", "V", "Publicidad y promoción", "d LIKE '%MERCHANDISING%' OR d LIKE '%PUBLICIDAD%' OR d LIKE '%AGASAJO%' OR d LIKE '%EVENTO%'"),
    ("seg", "F", "Seguros", "d LIKE '%SEGURO%'"),
    ("sueldos", "F", "Sueldos, cargas y directores", "d LIKE '%SUELDO%' OR d LIKE '%CONTRIBUCION%' OR d LIKE '%GRATIFICACION%' OR d LIKE '%HONORARIOS DIRECTORES%' OR d LIKE '%MAESTRANZA%'"),
    ("alq", "F", "Alquileres", "d LIKE '%ALQUILER%'"),
    ("amort", "F", "Amortizaciones", "d LIKE '%AMORTIZ%'"),
    ("tic", "F", "Sistemas y comunicaciones", "d LIKE '%T.I.C%' OR d LIKE '% TIC%' OR d LIKE 'TIC %' OR d LIKE '%SOFTWARE%' OR d LIKE '%HARDWARE%'"),
    ("mant", "F", "Mantenimiento", "d LIKE '%MANTENIM%'"),
    ("honor", "F", "Honorarios profesionales", "d LIKE '%HONORARIO%'"),
    ("otros_f", "F", "Otros gastos de estructura", "1=1"),
]


def _caso():
    return "CASE " + " ".join(f"WHEN {cond} THEN '{k}'" for k, _, _, cond in CLASES) + " END"


def _f(x):
    try:
        return float(x or 0)
    except Exception:
        return 0.0


def _rows(ej, sql, n=100000):
    r = ej(sql, n)
    cols = r["columnas"]
    return [dict(zip(cols, f)) for f in r["filas"]]


def ejercicio_cerrado(hoy=None):
    hoy = hoy or dt.date.today()
    fin = dt.date(hoy.year if hoy.month >= 7 else hoy.year - 1, 7, 1)
    return (dt.date(fin.year - 1, 7, 1), fin)


def estructura(ej, desde=None, hasta=None):
    if not desde or not hasta:
        d0, d1 = ejercicio_cerrado()
        desde, hasta = d0.isoformat(), d1.isoformat()
    meses = max(1, round((dt.date.fromisoformat(hasta) - dt.date.fromisoformat(desde)).days / 30.44))
    cuentas = _rows(ej, f"""
        SELECT c, d, usd, {_caso()} k FROM (
          SELECT ai.IdCuenta c, MAX(p.Descripcion) d, SUM(ai.ImporteM2DB-ai.ImporteM2CR) usd
          FROM asientos_items ai JOIN asientos a ON a.Id=ai.IdAsiento LEFT JOIN plan_cuentas p ON p.IdCuenta=ai.IdCuenta
          WHERE a.IdStatus<>0 AND ai.Fecha>='{desde}' AND ai.Fecha<'{hasta}' AND {OPER}
            AND LEFT(ai.IdCuenta,2)='51' AND LEFT(ai.IdCuenta,6) NOT IN {COSTOS_MERC}
          GROUP BY ai.IdCuenta) t""")
    ingresos = _rows(ej, f"""
        SELECT LEFT(ai.IdCuenta,6) g, MAX(p.Descripcion) d, SUM(ai.ImporteM2CR-ai.ImporteM2DB) usd
        FROM asientos_items ai JOIN asientos a ON a.Id=ai.IdAsiento
        LEFT JOIN plan_cuentas p ON p.IdCuenta=CAST(CONCAT(LEFT(ai.IdCuenta,6),'000000') AS DECIMAL(15,0))
        WHERE a.IdStatus<>0 AND ai.Fecha>='{desde}' AND ai.Fecha<'{hasta}' AND {OPER}
          AND LEFT(ai.IdCuenta,6) IN ('410104','410106','410110','410601')
        GROUP BY 1""")
    rubros = _rows(ej, f"""
        SELECT i.Rubro rub, MAX(r.Descripcion) d, SUM({VTA}) vta, SUM({COS}) cos, SUM({SG}*i.Cantidad) q,
               COUNT(DISTINCT c.IdTransaccion) nfc
        FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion LEFT JOIN rubros r ON r.Codigo=i.Rubro
        WHERE {WV} AND c.Fecha>='{desde}' AND c.Fecha<'{hasta}' GROUP BY i.Rubro""")
    mensual = _rows(ej, f"""
        SELECT DATE_FORMAT(c.Fecha,'%Y-%m') m, SUM({VTA}) vta, SUM({COS}) cos, COUNT(DISTINCT c.IdTransaccion) nfc
        FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
        WHERE {WV} AND i.Rubro<>{RUBRO_COMB} AND c.Fecha>=DATE_FORMAT(DATE_SUB(CURDATE(),INTERVAL 24 MONTH),'%Y-%m-01')
        GROUP BY 1 ORDER BY 1""")
    dia = _rows(ej, f"""
        SELECT DAY(c.Fecha) dia, SUM({VTA}) vta, SUM({COS}) cos
        FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
        WHERE {WV} AND i.Rubro<>{RUBRO_COMB} AND c.Fecha>=DATE_FORMAT(CURDATE(),'%Y-%m-01') GROUP BY 1 ORDER BY 1""")
    perc = _rows(ej, f"""
        SELECT SUM(PecepcionIB) pib, SUM(PercepcionIva) piva, SUM(ImporteGravado) grav
        FROM compras WHERE IdStatus<>0 AND TipoCbte='FC' AND Fecha>='{desde}' AND Fecha<'{hasta}'""")
    agro = [r for r in rubros if int(_f(r["rub"])) != RUBRO_COMB]
    vta_agro = sum(_f(r["vta"]) for r in agro)
    cos_agro = sum(_f(r["cos"]) for r in agro)
    nfc_agro = sum(_f(r["nfc"]) for r in agro)
    # flete de entrega por rubro: se asigna por palabra clave de la cuenta
    claves_rub = {1: "FITO", 2: "SEMILL", 3: "FERTIL"}
    grupos = {}
    for k, t, nom, _ in CLASES:
        grupos[k] = {"k": k, "tipo": t, "nombre": nom, "usd": 0.0, "cuentas": []}
    for c in cuentas:
        g = grupos.get(c["k"] or "otros_f")
        g["usd"] += _f(c["usd"])
        g["cuentas"].append({"c": str(int(_f(c["c"]))), "d": c["d"], "usd": round(_f(c["usd"]), 2)})
    for g in grupos.values():
        g["cuentas"].sort(key=lambda x: -abs(x["usd"]))
        g["pct"] = g["usd"] / vta_agro if vta_agro else 0
        g["mes"] = g["usd"] / meses
    fl_rub = {}
    for cta in grupos["fl_entrega"]["cuentas"]:
        for rub, kw in claves_rub.items():
            if kw in (cta["d"] or "").upper():
                fl_rub[rub] = fl_rub.get(rub, 0) + cta["usd"]
    ing = {r["g"]: {"d": r["d"], "usd": _f(r["usd"])} for r in ingresos}
    fijos = sum(g["usd"] for g in grupos.values() if g["tipo"] == "F")
    p = perc[0] if perc else {}
    return {
        "desde": desde, "hasta": hasta, "meses": meses,
        "ventas_agro": vta_agro, "costo_agro": cos_agro, "facturas_agro": nfc_agro,
        "rubros": [{"rub": int(_f(r["rub"])), "d": r["d"], "vta": _f(r["vta"]), "cos": _f(r["cos"]), "q": _f(r["q"]),
                    "nfc": _f(r["nfc"]), "flete_entrega": fl_rub.get(int(_f(r["rub"])), 0.0)} for r in rubros],
        "grupos": list(grupos.values()),
        "nc_proveedores": ing.get("410601", {}).get("usd", 0.0),
        "recupero_fletes": ing.get("410106", {}).get("usd", 0.0),
        "ingresos_financieros": ing.get("410110", {}).get("usd", 0.0) + ing.get("410104", {}).get("usd", 0.0),
        "fijos_anual": fijos, "fijos_mes": fijos / meses,
        "percepciones": {"iibb": _f(p.get("pib")), "iva": _f(p.get("piva")), "gravado": _f(p.get("grav"))},
        "mensual": [{"m": r["m"], "vta": _f(r["vta"]), "cos": _f(r["cos"]), "nfc": _f(r["nfc"])} for r in mensual],
        "mes_en_curso": [{"dia": int(_f(r["dia"])), "vta": _f(r["vta"]), "cos": _f(r["cos"])} for r in dia],
    }


def proveedores(ej, meses=24):
    filas = _rows(ej, f"""
        SELECT c.IdProveedor prov, ci.IdProducto art, DATE_FORMAT(c.Fecha,'%Y-%m-%d') f,
               GREATEST(DATEDIFF(c.Fecha_Vto,c.Fecha),0) plazo, ci.Importe_UnitarioM2 pu, ci.Cantidad q
        FROM comprasitems ci JOIN compras c ON c.idtransaccion=ci.IdTransaccion
        WHERE c.IdStatus<>0 AND ci.Tipo_Cbte='FC' AND ci.Cantidad>0 AND ci.Importe_UnitarioM2>0
          AND c.Fecha>=DATE_SUB(CURDATE(),INTERVAL {int(meses)} MONTH)""")
    nombres = _rows(ej, "SELECT IdProveedor id, Descripcion d FROM proveedores")
    nom = {int(_f(r["id"])): r["d"] for r in nombres}
    d0, d1 = ejercicio_cerrado()
    rap = _rows(ej, f"""
        SELECT a.IdProveedor prov, SUM(ai.ImporteM2CR-ai.ImporteM2DB) usd
        FROM asientos_items ai JOIN asientos a ON a.Id=ai.IdAsiento
        WHERE a.IdStatus<>0 AND ai.Fecha>='{d0}' AND ai.Fecha<'{d1}' AND {OPER} AND LEFT(ai.IdCuenta,6)='410601'
        GROUP BY 1""")
    rapd = {int(_f(r["prov"])): _f(r["usd"]) for r in rap}
    vart = _rows(ej, f"""
        SELECT i.IdArticulo art, SUM({VTA}) vta FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
        WHERE {WV} AND c.Fecha>='{d0}' AND c.Fecha<'{d1}' GROUP BY 1""")
    vartd = {int(_f(r["art"])): _f(r["vta"]) for r in vart}
    por = {}
    for r in filas:
        pv = int(_f(r["prov"]))
        o = por.setdefault(pv, {"usd": 0.0, "pz": 0.0, "arts": {}, "n": 0})
        u = _f(r["pu"]) * _f(r["q"])
        o["usd"] += u
        o["pz"] += u * _f(r["plazo"])
        o["n"] += 1
        o["arts"].setdefault(int(_f(r["art"])), []).append((r["f"], _f(r["plazo"]), _f(r["pu"]), u))
    out = []
    for pv, o in por.items():
        tasas, pesos = [], []
        for compras in o["arts"].values():
            compras.sort()
            for i in range(len(compras)):
                for j in range(i + 1, len(compras)):
                    fa, pa, ua, wa = compras[i]
                    fb, pb, ub, wb = compras[j]
                    dd = pb - pa
                    gap = abs((dt.date.fromisoformat(fb) - dt.date.fromisoformat(fa)).days)
                    if gap > 60:
                        break
                    if abs(dd) < 30 or ua <= 0 or ub <= 0:
                        continue
                    hi, lo = (ub, ua) if dd > 0 else (ua, ub)
                    r_ = (hi / lo) ** (365 / abs(dd)) - 1
                    if -0.02 < r_ < 0.6:
                        tasas.append(r_)
                        pesos.append(min(wa, wb))
        tasa = None
        if len(tasas) >= 2:
            orden = sorted(zip(tasas, pesos))
            tot = sum(pesos)
            acc = 0
            for t_, w_ in orden:
                acc += w_
                if acc >= tot / 2:
                    tasa = t_
                    break
        vsum = sum(vartd.get(a, 0) for a in o["arts"])
        rp = rapd.get(pv, 0.0)
        out.append({"prov": pv, "nombre": nom.get(pv, f"Proveedor {pv}"), "usd": o["usd"],
                    "plazo": o["pz"] / o["usd"] if o["usd"] else 0, "articulos": len(o["arts"]), "compras": o["n"],
                    "tasa": tasa, "pares": len(tasas), "rappel": rp, "ventas_arts": vsum,
                    "rappel_pct": (rp / vsum) if vsum > 0 and rp > 0 else 0.0,
                    "arts": sorted(a for a in o["arts"].keys() if a > 0)[:300]})
    out.sort(key=lambda x: -x["usd"])
    return {"meses": meses, "proveedores": out[:80]}


def productos(ej, n=60, ids_pedidos=None):
    n = max(5, min(int(n), 300))
    filtro_ids = f"AND i.IdArticulo IN ({','.join(str(int(x)) for x in ids_pedidos)})" if ids_pedidos else ""
    top = _rows(ej, f"""
        SELECT i.IdArticulo art, MAX(i.Descripcion) des, MAX(i.Rubro) rub, SUM({VTA}) vta, SUM({COS}) cos,
               SUM({SG}*i.Cantidad) q, MAX(i.PIva_Insc) iva,
               SUM(CASE WHEN i.Condicion='T' THEN {VTA} ELSE 0 END) vta_cyo
        FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
        WHERE {WV} AND c.Fecha>=DATE_SUB(CURDATE(),INTERVAL {24 if ids_pedidos else 12} MONTH)
          {filtro_ids if ids_pedidos else f"AND i.Rubro<>{RUBRO_COMB}"}
        GROUP BY 1 {"" if ids_pedidos else f"HAVING SUM({VTA})>0"} ORDER BY 4 DESC LIMIT {n}""")
    if not top:
        return {"productos": []}
    ids = ",".join(str(int(_f(r["art"]))) for r in top)
    ult = _rows(ej, f"""
        SELECT ci.IdProducto art, DATE_FORMAT(c.Fecha,'%Y-%m-%d') f, c.IdProveedor prov, ci.Importe_UnitarioM2 pu,
               GREATEST(DATEDIFF(c.Fecha_Vto,c.Fecha),0) plazo
        FROM comprasitems ci JOIN compras c ON c.idtransaccion=ci.IdTransaccion
        JOIN (SELECT ci2.IdProducto a, MAX(ci2.IdTransaccion) t FROM comprasitems ci2 JOIN compras c2 ON c2.idtransaccion=ci2.IdTransaccion
              WHERE c2.IdStatus<>0 AND ci2.Tipo_Cbte='FC' AND ci2.Cantidad>0 AND ci2.IdProducto IN ({ids}) GROUP BY 1) u
          ON u.a=ci.IdProducto AND u.t=ci.IdTransaccion
        WHERE ci.Tipo_Cbte='FC' AND ci.Cantidad>0""")
    movs = _rows(ej, f"""
        SELECT 'C' t, ci.IdProducto art, DATE_FORMAT(ci.Fecha,'%Y-%m-%d') f, ci.Cantidad q
        FROM comprasitems ci JOIN compras c ON c.idtransaccion=ci.IdTransaccion
        WHERE c.IdStatus<>0 AND ci.Tipo_Cbte='FC' AND ci.Cantidad>0 AND ci.IdProducto IN ({ids})
          AND c.Fecha>=DATE_SUB(CURDATE(),INTERVAL 24 MONTH)
        UNION ALL
        SELECT 'V', i.IdArticulo, DATE_FORMAT(c.Fecha,'%Y-%m-%d'), i.Cantidad
        FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
        WHERE c.IDStatus<>0 AND c.TipoCbte='FC' AND i.Cantidad>0 AND i.Condicion='P' AND i.IdArticulo IN ({ids})
          AND c.Fecha>=DATE_SUB(CURDATE(),INTERVAL 24 MONTH)""")
    DIO = {}
    porart = {}
    for m in movs:
        porart.setdefault(int(_f(m["art"])), []).append((m["f"], 0 if m["t"] == "C" else 1, _f(m["q"])))
    for a, lst in porart.items():
        lst.sort()
        cola, acc_d, acc_q = [], 0.0, 0.0
        for f, tipo, q in lst:
            if tipo == 0:
                cola.append([f, q])
                continue
            while q > 1e-9 and cola:
                u = min(q, cola[0][1])
                try:
                    acc_d += u * max(0, (dt.date.fromisoformat(f) - dt.date.fromisoformat(cola[0][0])).days)
                    acc_q += u
                except ValueError:
                    pass
                cola[0][1] -= u
                q -= u
                if cola[0][1] <= 1e-9:
                    cola.pop(0)
        if acc_q > 0:
            DIO[a] = acc_d / acc_q
    p90 = _rows(ej, f"""
        SELECT i.IdArticulo art, AVG(CASE WHEN c.IdMoneda=2 THEN i.ImporteUnitarioM2 ELSE i.ImporteUnitario/NULLIF(i.CotizacionM2,0) END) pm,
               MAX(CASE WHEN c.IdMoneda=2 THEN i.ImporteUnitarioM2 ELSE i.ImporteUnitario/NULLIF(i.CotizacionM2,0) END) pmax,
               AVG(GREATEST(DATEDIFF(c.FecVenc,c.Fecha),0)) plazo_vta
        FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
        WHERE c.IDStatus<>0 AND c.TipoCbte='FC' AND i.Cantidad>0 AND i.IdArticulo IN ({ids})
          AND c.Fecha>=DATE_SUB(CURDATE(),INTERVAL 90 DAY) GROUP BY 1""")
    U = {}
    for r in ult:
        U.setdefault(int(_f(r["art"])), r)
    PV = {int(_f(r["art"])): r for r in p90}
    out = []
    for r in top:
        a = int(_f(r["art"]))
        u, p = U.get(a, {}), PV.get(a, {})
        dio = DIO.get(a)
        q = _f(r["q"])
        out.append({"art": a, "des": r["des"], "rub": int(_f(r["rub"])), "vta": _f(r["vta"]), "cos": _f(r["cos"]), "q": q,
                    "iva": _f(r["iva"]) / 100 if _f(r["iva"]) > 1 else _f(r["iva"]),
                    "pu_medio": _f(r["vta"]) / q if q else 0, "pu_90": _f(p.get("pm")) or None, "pu_max90": _f(p.get("pmax")) or None,
                    "plazo_vta": _f(p.get("plazo_vta")) if p else None,
                    "costo_ult": _f(u.get("pu")) or None, "f_compra": u.get("f"), "prov": int(_f(u.get("prov"))) if u else None,
                    "dpo": _f(u.get("plazo")) if u else None, "dio": dio,
                    "cyo_pct": _f(r["vta_cyo"]) / _f(r["vta"]) if _f(r["vta"]) else 0})
    return {"productos": out}


def pendientes(ej, cliente=None):
    filtro = f"AND n.IdCliente={int(cliente)}" if cliente else ""
    filas = _rows(ej, f"""
        SELECT n.IdCliente cli, n.IdTransaccion nv, n.Renglon ren, DATE_FORMAT(n.Fecha,'%Y-%m-%d') f_nv,
               n.IdArticulo art, n.Descripcion des, d.CANTIDAD cant, d.ENTREGADO ent, IFNULL(d.RECHAZADO,0) rech,
               d.FLAGCLIRET retira, DATE_FORMAT(d.RetiraDesde,'%Y-%m-%d') desde, DATE_FORMAT(d.FECHAENTREGA,'%Y-%m-%d') f_ent,
               n.Precio precio, n.IdTrans_Cbte fc, DATE_FORMAT(cb.Fecha,'%Y-%m-%d') f_fc, cb.TipoCbte tfc, cb.NroCbte nfc
        FROM despachos d JOIN nventaitem n ON n.IdTransaccion=d.IDTRANSACCION AND n.Renglon=d.RENGLON
        LEFT JOIN cbtes cb ON cb.IdTransaccion=n.IdTrans_Cbte
        WHERE n.IdStatus<>0 AND d.FLAGPENDIENTE=1 AND d.CANTIDAD-d.ENTREGADO-IFNULL(d.RECHAZADO,0)>0.01 {filtro}
        ORDER BY n.Fecha""", 20000)
    hoy = dt.date.today()
    out = []
    for r in filas:
        pend = _f(r["cant"]) - _f(r["ent"]) - _f(r["rech"])
        f = r["f_fc"] or r["f_nv"]
        try:
            dias = (hoy - dt.date.fromisoformat(f)).days if f else None
        except ValueError:
            dias = None
        out.append({"cli": int(_f(r["cli"])), "nv": int(_f(r["nv"])), "ren": int(_f(r["ren"])), "f_nv": r["f_nv"],
                    "art": int(_f(r["art"])), "des": r["des"], "pend": pend, "precio": _f(r["precio"]),
                    "valor": pend * _f(r["precio"]), "facturado": bool(_f(r["fc"])), "f_fc": r["f_fc"],
                    "comprobante": f"{r['tfc'] or ''} {r['nfc'] or ''}".strip(), "retira": bool(_f(r["retira"])),
                    "dias": dias})
    return {"pendientes": out}


def cartera_ajustes(ej, meses=12, prov=None):
    """Datos para medir el EVA por cliente sin sesgos:
    ventas agro / cuenta y orden / combustibles por cliente, rappel de proveedores asignado según lo que
    compró cada cliente, días reales de cobro (primero entrado, primero salido) y plazo y stock medios."""
    meses = int(meses)
    prov = prov or proveedores(ej, 24)
    # artículo -> % de rappel de su proveedor principal (el de mayor compra)
    pct_art = {}
    for p in prov["proveedores"]:
        for a in p.get("arts", []):
            if a not in pct_art:
                pct_art[a] = p.get("rappel_pct", 0.0) or 0.0
    cli = _rows(ej, f"""
        SELECT c.IdCliente cli,
               SUM(CASE WHEN i.Rubro<>{RUBRO_COMB} THEN {VTA} ELSE 0 END) vta_agro,
               SUM(CASE WHEN i.Rubro<>{RUBRO_COMB} THEN {COS} ELSE 0 END) cos_agro,
               SUM(CASE WHEN i.Rubro<>{RUBRO_COMB} AND i.Condicion='T' THEN {VTA} ELSE 0 END) vta_cyo,
               SUM(CASE WHEN i.Rubro<>{RUBRO_COMB} AND i.Condicion='T' THEN {COS} ELSE 0 END) cos_cyo,
               SUM(CASE WHEN i.Rubro={RUBRO_COMB} THEN {VTA} ELSE 0 END) vta_comb,
               SUM(CASE WHEN i.Rubro={RUBRO_COMB} THEN {COS} ELSE 0 END) cos_comb
        FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
        WHERE {WV} AND c.Fecha>=DATE_SUB(CURDATE(),INTERVAL {meses} MONTH) GROUP BY 1""")
    art = _rows(ej, f"""
        SELECT c.IdCliente cli, i.IdArticulo art, SUM({VTA}) vta
        FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
        WHERE {WV} AND i.Rubro<>{RUBRO_COMB} AND c.Fecha>=DATE_SUB(CURDATE(),INTERVAL {meses} MONTH)
        GROUP BY 1,2""", 400000)
    rap = {}
    for r in art:
        c = int(_f(r["cli"]))
        rap[c] = rap.get(c, 0.0) + _f(r["vta"]) * pct_art.get(int(_f(r["art"])), 0.0)
    # cuenta corriente mensual, 48 meses, para los días reales de cobro
    cc = _rows(ej, """
        SELECT IdCliente cli, DATE_FORMAT(Fecha,'%Y-%m') per,
               SUM(CASE WHEN ImporteM2>0 THEN ImporteM2 ELSE 0 END) deb,
               SUM(CASE WHEN ImporteM2<0 THEN -ImporteM2 ELSE 0 END) cred,
               SUM(CASE WHEN ImporteM2>0 THEN ImporteM2*GREATEST(DATEDIFF(Fecha_Vence,Fecha),0) END)
                 /NULLIF(SUM(CASE WHEN ImporteM2>0 THEN ImporteM2 END),0) plazo
        FROM ctacte WHERE IdStatus<>0 AND IdCliente>0 AND Fecha>=DATE_FORMAT(DATE_SUB(CURDATE(),INTERVAL 48 MONTH),'%Y-%m-01')
        GROUP BY 1,2 ORDER BY 1,2""", 400000)
    hoy = dt.date.today()
    lim = dt.date(hoy.year - 2 if hoy.month < 12 else hoy.year - 1, (hoy.month % 12) + 1, 1).isoformat()[:7]
    porcli = {}
    for r in cc:
        porcli.setdefault(int(_f(r["cli"])), []).append(r)
    dso = {}
    for c, lst in porcli.items():
        cola, d_, a_, w_ = [], 0.0, 0.0, 0.0
        for r in lst:
            f = dt.date.fromisoformat(r["per"] + "-15")
            if _f(r["deb"]) > 0:
                cola.append([f, f + dt.timedelta(days=_f(r["plazo"])), _f(r["deb"]), r["per"]])
            cr = _f(r["cred"])
            while cr > 1e-6 and cola:
                d = cola[0]
                u = min(cr, d[2])
                if d[3] >= lim:
                    d_ += max(0, (f - d[0]).days) * u
                    a_ += max(0, (f - d[1]).days) * u
                    w_ += u
                d[2] -= u
                cr -= u
                if d[2] <= 1e-6:
                    cola.pop(0)
        if w_ > 0:
            dso[c] = (d_ / w_, a_ / w_)
    # plazo medio de proveedores (sin combustibles) y días de stock medios ponderados
    fuel = {int(_f(r["art"])) for r in _rows(ej, f"""
        SELECT DISTINCT i.IdArticulo art FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
        WHERE {WV} AND i.Rubro={RUBRO_COMB} AND c.Fecha>=DATE_SUB(CURDATE(),INTERVAL 24 MONTH)""")}
    num = den = 0.0
    for p in prov["proveedores"]:
        if p.get("arts") and all(a in fuel for a in p["arts"]):
            continue
        num += p["plazo"] * p["usd"]
        den += p["usd"]
    dpo = num / den if den else None
    pr = productos(ej, 120)["productos"]
    nd = sum(x["cos"] * (1 - x["cyo_pct"]) for x in pr if x.get("dio") is not None)
    dio = sum(x["dio"] * x["cos"] * (1 - x["cyo_pct"]) for x in pr if x.get("dio") is not None) / nd if nd else None
    out = {}
    for r in cli:
        c = int(_f(r["cli"]))
        ds = dso.get(c)
        out[c] = {"vta_agro": _f(r["vta_agro"]), "cos_agro": _f(r["cos_agro"]), "vta_cyo": _f(r["vta_cyo"]),
                  "cos_cyo": _f(r["cos_cyo"]), "vta_comb": _f(r["vta_comb"]), "cos_comb": _f(r["cos_comb"]),
                  "rappel": rap.get(c, 0.0), "dso": ds[0] if ds else None, "atraso": ds[1] if ds else None}
    return {"meses": meses, "dpo": dpo, "dio": dio, "clientes": out}


# ------------------------------------------------------------------ maestro de costos para el cotizador
DIAS_COSTO_VIEJO = 90      # costo de reposición más viejo que esto: pedir lista vigente al proveedor
DESVIO_ALERTA = 0.10       # diferencia entre bases de costo que se marca


def _lista_vigente(lst, hoy):
    """La lista de costos vigente es la de fecha de corte más reciente según su nombre («LP 30-9-2026 AGRO»,
    «Lista de Precios 31-07-26»), no la de fecha de carga: el ERP recarga listas viejas con fecha nueva.
    A igual corte se prefiere la «REPO» (reposición) y después la de número más alto."""
    import re as _re
    mejor = None
    for r in lst:
        # las listas de combustibles («LP 30-9-2026 CMB») y las de «última compra» no son la lista de costos agro
        if _re.search(r"\bCMB\b|COMBUST|LTIMA COMPRA", (r.get("d") or "").upper()):
            continue
        m = _re.search(r"(\d{1,2})-(\d{1,2})-(\d{2,4})", r.get("d") or "")
        try:
            if m:
                y = int(m.group(3))
                corte = dt.date(y + 2000 if y < 100 else y, int(m.group(2)), int(m.group(1)))
            else:
                corte = dt.date.fromisoformat(r["f"])
        except Exception:
            continue
        if corte > hoy:
            continue
        k = (corte, "REPO" in (r.get("d") or "").upper(), int(_f(r["id"])))
        if mejor is None or k > mejor[0]:
            mejor = (k, {"id": int(_f(r["id"])), "d": (r.get("d") or "").strip(), "f": corte.isoformat()})
    return mejor[1] if mejor else None


def maestro_costos(ej, prov=None, meses=24):
    """Un renglón por artículo con movimiento en los últimos `meses`, con todas las bases de costo y la
    regla única que elige el costo de decisión. Se calcula de una vez (≈ 30 s) y el servidor lo guarda en
    caché: el cotizador no vuelve a consultar la base por cada producto.

    Bases de costo (USD por unidad):
      rep_compra  última factura de compra (Importe_UnitarioM2: pesos al tipo de cambio de ese día)
      rep_lista   lista de costos vigente del ERP (la última «LP … AGRO» / «Lista de precios …»)
      ppp         promedio ponderado del stock actual, suponiendo que el stock son las últimas compras (PEPS)
      grabado     costo que el ERP grabó en las facturas de venta de los últimos 90 días
    Regla única: el costo de decisión es el de REPOSICIÓN más reciente entre la última compra y la lista de
    costos; si ninguno existe, el grabado. PPP y grabado quedan como referencia y generan alertas.
    """
    meses = int(meses)
    hoy = dt.date.today()
    vtas = _rows(ej, f"""
        SELECT i.IdArticulo art, MAX(i.Descripcion) des, MAX(i.Rubro) rub, MAX(i.PIva_Insc) iva,
               SUM(CASE WHEN c.Fecha>=DATE_SUB(CURDATE(),INTERVAL 12 MONTH) THEN {VTA} ELSE 0 END) v12,
               SUM(CASE WHEN c.Fecha>=DATE_SUB(CURDATE(),INTERVAL 12 MONTH) THEN {SG}*i.Cantidad ELSE 0 END) q12,
               SUM(CASE WHEN c.Fecha>=DATE_SUB(CURDATE(),INTERVAL 12 MONTH) AND i.Condicion='T' THEN {VTA} ELSE 0 END) v12cyo,
               SUM(CASE WHEN c.Fecha>=DATE_SUB(CURDATE(),INTERVAL 90 DAY) AND c.TipoCbte='FC' THEN {COS} ELSE 0 END) c90,
               SUM(CASE WHEN c.Fecha>=DATE_SUB(CURDATE(),INTERVAL 90 DAY) AND c.TipoCbte='FC' THEN {VTA} ELSE 0 END) v90,
               SUM(CASE WHEN c.Fecha>=DATE_SUB(CURDATE(),INTERVAL 90 DAY) AND c.TipoCbte='FC' THEN i.Cantidad ELSE 0 END) q90,
               SUM(CASE WHEN c.Fecha>=DATE_SUB(CURDATE(),INTERVAL 90 DAY) AND c.TipoCbte='FC' THEN i.Cantidad*GREATEST(DATEDIFF(c.FecVenc,c.Fecha),0) ELSE 0 END) pz90,
               MAX(CASE WHEN c.Fecha>=DATE_SUB(CURDATE(),INTERVAL 90 DAY) AND c.TipoCbte='FC' AND i.Cantidad>0
                        THEN CASE WHEN c.IdMoneda=2 THEN i.ImporteUnitarioM2 ELSE i.ImporteUnitario/NULLIF(i.CotizacionM2,0) END END) pmax90,
               DATE_FORMAT(MAX(c.Fecha),'%Y-%m-%d') uv
        FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
        WHERE {WV} AND c.Fecha>=DATE_SUB(CURDATE(),INTERVAL {meses} MONTH)
        GROUP BY 1""")
    comp = _rows(ej, f"""
        SELECT ci.IdProducto art, DATE_FORMAT(c.Fecha,'%Y-%m-%d') f, c.IdMoneda mon, ci.Importe_Unitario pa,
               ci.Importe_UnitarioM2 pm, c.IdProveedor prov, GREATEST(DATEDIFF(c.Fecha_Vto,c.Fecha),0) dpo,
               ci.Cantidad q, ci.IdTransaccion t
        FROM comprasitems ci JOIN compras c ON c.idtransaccion=ci.IdTransaccion
        WHERE c.IdStatus<>0 AND ci.Tipo_Cbte='FC' AND ci.Cantidad>0 AND ci.IdProducto<>0
          AND c.Fecha>=DATE_SUB(CURDATE(),INTERVAL {meses} MONTH)""")
    stock = _rows(ej, """
        SELECT i.IdArticulo art,
               SUM(CASE WHEN i.Sentido='I' THEN i.Cantidad WHEN i.Sentido='E' THEN -i.Cantidad ELSE 0 END) st,
               SUM(CASE WHEN i.Sentido='E' AND r.Tipo_Cbte NOT IN ('TRA','ORG') AND i.Fecha>=DATE_SUB(CURDATE(),INTERVAL 365 DAY)
                        THEN i.Cantidad ELSE 0 END) sal365
        FROM remitositems i JOIN remitos r ON r.IdTransaccion=i.IdTransaccion
        WHERE r.IdStatus<>0 GROUP BY 1""")
    lst = _rows(ej, """SELECT IdLista id, Descripcion d, DATE_FORMAT(Fecha,'%Y-%m-%d') f FROM precios WHERE IdStatus<>0""")
    lista = _lista_vigente(lst, hoy)
    lp = _rows(ej, f"""SELECT IdProducto art, PrecioM2 pm, Precio pa, DATE_FORMAT(IFNULL(Aud_FechaM,Aud_Fecha),'%Y-%m-%d') f
                       FROM productos_precio WHERE IdLista={int(lista['id'])} AND (PrecioM2>0 OR Precio>0)""") if lista else []
    tcr = _rows(ej, "SELECT CotizacionM2 tc FROM cbtes WHERE IdMoneda<>2 AND CotizacionM2>1 ORDER BY Fecha DESC, IdTransaccion DESC LIMIT 1")
    tc_hoy = _f(tcr[0]["tc"]) if tcr else None
    ncp = _rows(ej, """SELECT IdProveedor prov, SUM(CASE WHEN TipoCbte='NC' THEN ImporteTotal ELSE 0 END)/NULLIF(SUM(CASE WHEN TipoCbte='FC' THEN ImporteTotal ELSE 0 END),0) r
                       FROM compras WHERE IdStatus<>0 AND Fecha>=DATE_SUB(CURDATE(),INTERVAL 12 MONTH) GROUP BY 1""")
    rub = _rows(ej, "SELECT Codigo rub, PorcentajeFlete pf FROM rubros")
    arts = _rows(ej, "SELECT Codigo art, Descripcion des, Medida med FROM articulos")

    NC = {int(_f(r["prov"])): min(max(_f(r["r"]), 0), 0.3) for r in ncp}
    FL = {}
    for r in rub:
        pf = _f(r["pf"])
        FL[int(_f(r["rub"]))] = pf / 100 if pf > 1 else pf
    TASA = {p["prov"]: p.get("tasa") for p in (prov or {}).get("proveedores", [])}
    AR = {int(_f(r["art"])): r for r in arts}
    ST = {int(_f(r["art"])): r for r in stock}
    LP = {int(_f(r["art"])): r for r in lp}
    CP = {}
    for r in comp:
        CP.setdefault(int(_f(r["art"])), []).append(r)
    VT = {int(_f(r["art"])): r for r in vtas}

    def dias(f):
        try:
            return (hoy - dt.date.fromisoformat(f)).days
        except Exception:
            return None

    out = []
    for a in sorted(set(VT) | set(CP)):
        if a <= 0:
            continue
        v, s, ar = VT.get(a, {}), ST.get(a, {}), AR.get(a, {})
        cps = sorted(CP.get(a, []), key=lambda r: (r["f"], _f(r["t"])), reverse=True)
        usd = lambda r: _f(r["pm"]) if _f(r["pm"]) > 0 else (_f(r["pa"]) / tc_hoy if tc_hoy else 0)  # noqa: E731
        u = cps[0] if cps else None
        rep_c = usd(u) if u else None
        # en pesos: el costo en dólares depende de cuándo se paga; se informa también a TC de hoy
        rep_c_hoy = (_f(u["pa"]) / tc_hoy) if u and int(_f(u["mon"])) != 2 and tc_hoy else None
        l = LP.get(a)
        rep_l = (_f(l["pm"]) if _f(l["pm"]) > 0 else (_f(l["pa"]) / tc_hoy if tc_hoy else None)) if l else None
        f_l = (lista or {}).get("f")
        st = _f(s.get("st"))
        sal = _f(s.get("sal365"))
        # PPP del stock: las últimas compras hasta cubrir el stock (PEPS)
        ppp = None
        if st > 0 and cps:
            falta, val, qq = st, 0.0, 0.0
            for r in cps:
                x = min(falta, _f(r["q"]))
                val += x * usd(r)
                qq += x
                falta -= x
                if falta <= 1e-9:
                    break
            ppp = val / qq if qq > 0 else None
        q90 = _f(v.get("q90"))
        grab = _f(v.get("c90")) / q90 if q90 > 0 and _f(v.get("c90")) > 0 else None
        p90 = _f(v.get("v90")) / q90 if q90 > 0 else None
        # regla única: reposición más reciente entre compra y lista
        cand = []
        if rep_c:
            cand.append((u["f"], rep_c, "compra", f"última compra {u['f']}" + ("" if int(_f(u["mon"])) == 2 else " (en pesos, al TC de ese día)")))
        if rep_l and f_l:
            cand.append((f_l, rep_l, "lista", f"lista de costos «{lista['d']}» del {f_l}"))
        if cand:
            cand.sort(reverse=True)
            f_dec, c_dec, base, fuente = cand[0]
        elif grab:
            f_dec, c_dec, base, fuente = v.get("uv"), grab, "grabado", "sin compras ni lista: costo grabado por el ERP en las ventas de 90 días"
        else:
            f_dec, c_dec, base, fuente = None, None, "manual", "sin costo: cargarlo a mano"
        alertas = []
        d_dec = dias(f_dec) if f_dec else None
        if d_dec is not None and d_dec > DIAS_COSTO_VIEJO and base != "grabado":
            alertas.append(f"costo de hace {d_dec} días: confirmar la lista vigente del proveedor")
        if c_dec and ppp and abs(ppp / c_dec - 1) > DESVIO_ALERTA:
            alertas.append(f"el stock costó {'más' if ppp > c_dec else 'menos'} ({(ppp / c_dec - 1) * 100:+.0f} %) que la reposición")
        if c_dec and grab and abs(grab / c_dec - 1) > DESVIO_ALERTA:
            alertas.append(f"el ERP graba un costo {(grab / c_dec - 1) * 100:+.0f} % distinto de la reposición: el margen de los informes está desviado")
        if rep_c and rep_l and abs(rep_l / rep_c - 1) > DESVIO_ALERTA:
            alertas.append(f"la lista de costos difiere {(rep_l / rep_c - 1) * 100:+.0f} % de la última compra")
        pv = int(_f(u["prov"])) if u else None
        rb = int(_f(v.get("rub"))) if v.get("rub") is not None else None
        v12 = _f(v.get("v12"))
        out.append({
            "art": a, "des": (ar.get("des") or v.get("des") or f"Artículo {a}").strip(), "med": (ar.get("med") or "").strip(),
            "rub": rb, "iva": (_f(v.get("iva")) / 100 if _f(v.get("iva")) > 1 else _f(v.get("iva"))) or 0.21,
            "v12": v12, "q12": _f(v.get("q12")), "uv": v.get("uv"), "cyo": _f(v.get("v12cyo")) / v12 if v12 > 0 else 0,
            "p90": p90, "pmax90": _f(v.get("pmax90")) or None, "plazo90": _f(v.get("pz90")) / q90 if q90 > 0 else None,
            "costo": c_dec, "base": base, "f_costo": f_dec, "fuente": fuente, "alertas": alertas,
            "rep_compra": rep_c, "f_compra": u["f"] if u else None, "mon_compra": int(_f(u["mon"])) if u else None,
            "rep_compra_tc_hoy": rep_c_hoy, "rep_lista": rep_l, "ppp": ppp, "grabado": grab,
            "prov": pv, "dpo": _f(u["dpo"]) if u else None, "iprov": TASA.get(pv), "nc": NC.get(pv, 0.0),
            "flete": FL.get(rb, 0.0) if rb is not None else 0.0,
            "stock": st, "sal365": sal, "dio": min(365, round(st / (sal / 365))) if st > 0 and sal > 0 else None,
            "compras": [{"f": r["f"], "usd": usd(r), "mon": int(_f(r["mon"])), "dpo": _f(r["dpo"]), "q": _f(r["q"]),
                         "prov": int(_f(r["prov"]))} for r in cps[:6]],
        })
    out.sort(key=lambda x: -x["v12"])
    return {"generado": dt.datetime.now().isoformat(timespec="seconds"), "tc_hoy": tc_hoy,
            "lista": lista, "dias_costo_viejo": DIAS_COSTO_VIEJO, "desvio_alerta": DESVIO_ALERTA, "articulos": out}


def habituales(ej, cliente, meses=24):
    """Lo que compra un cliente: un renglón por artículo con cantidad, frecuencia y último precio en USD."""
    filas = _rows(ej, f"""
        SELECT i.IdArticulo art, DATE_FORMAT(c.Fecha,'%Y-%m-%d') f, i.Cantidad q,
               CASE WHEN c.IdMoneda=2 THEN i.ImporteUnitarioM2 ELSE i.ImporteUnitario/NULLIF(i.CotizacionM2,0) END pu,
               GREATEST(DATEDIFF(c.FecVenc,c.Fecha),0) plazo, c.IdTransaccion t
        FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
        WHERE c.IDStatus<>0 AND c.TipoCbte='FC' AND i.IdArticulo<>0 AND i.Cantidad>0 AND c.IdCliente={int(cliente)}
          AND c.Fecha>=DATE_SUB(CURDATE(),INTERVAL {int(meses)} MONTH)""", 20000)
    por = {}
    for r in filas:
        por.setdefault(int(_f(r["art"])), []).append(r)
    out = []
    for a, lst in por.items():
        lst.sort(key=lambda r: (r["f"], _f(r["t"])))
        u = lst[-1]
        q = sum(_f(r["q"]) for r in lst)
        usd = sum(_f(r["q"]) * _f(r["pu"]) for r in lst)
        n = len({r["t"] for r in lst})
        out.append({"art": a, "q": q, "usd": usd, "veces": n, "q_vez": q / n if n else q, "ult_f": u["f"],
                    "ult_pu": _f(u["pu"]), "ult_plazo": _f(u["plazo"])})
    out.sort(key=lambda x: -x["usd"])
    return {"cliente": int(cliente), "meses": meses, "articulos": out}
