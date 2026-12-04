"""Posición cambiaria de DESAB: qué parte del balance está en dólares, atada al dólar o fija en pesos, y cuánto pierde o gana
con cada punto de devaluación.

    python -X utf8 -m tesoreria.posicion_cambiaria [AAAA-MM-DD]   -> datos/posicion_optima/cambiaria.json

Saldos de Clarion por cuenta (apertura del ejercicio + movimientos, estados 2 y 4, sin cierres) a la fecha, clasificados así:
  USD        monetarios en dólares: bancos y cajas U$S, cuentas a cobrar U$S, préstamos U$S, cuentas a pagar U$S, cobranzas
             y pagos con tipo de cambio ya fijado, créditos en dólares.
  ATADO      no monetarios con precio en dólares: mercadería (lista en USD, a costo de reposición). No es un crédito, pero su
             valor en dólares no cae si el peso se devalúa: cubre como un dólar.
  PESOS      monetarios fijos en pesos: caja y bancos en pesos, cheques de terceros en cartera, cuentas a cobrar en pesos,
             créditos y deudas impositivas, cobranzas sin fijar tipo de cambio (el cliente ya pagó pesos), cheques diferidos
             propios, provisiones de gastos, deudas en pesos.
  FUERA      bienes de uso, intangibles, inversiones permanentes y patrimonio: no se remiden con el dólar.
Posición en pesos neta = activos en pesos − pasivos en pesos. Si es positiva, DESAB está «largo pesos»: una devaluación d le
resta  posición × [1 − 1/(1 + d)]  dólares. Posición en dólares neta = USD + ATADO − pasivos en dólares (el espejo).
El resultado contable de la remedición también tiene una parte de flujo (cuándo se fija el cambio de cada compra y cada venta);
esa parte se lee en pentagono/datos/manual/remedicion.json y se informa al lado.

Saldos deudores en deudas en pesos (04/12/2026): una deuda en pesos con saldo deudor casi siempre es un pago registrado antes que
la deuda (sueldos pagados antes del devengamiento del mes, pagos a proveedores antes de cargar la factura, OSDE). No es un crédito
en pesos: se excluye de la posición y se informa aparte en «excluidos_saldo_deudor» para que se revise.

Mercadería (04/12/2026): el mayor sólo tiene el inventario bien valuado el último día de un mes con el asiento «COSTO PROPIO»
(se revierte el día 1 del mes siguiente). Entre medio, y si el costo de los meses siguientes todavía no se asentó, el saldo de
1.1.04 no sirve (al 04/12/2026 daba 10,8 M porque faltaban octubre y noviembre). Se estima así:
   mercadería(f) = inventario contable al último fin de mes con COSTO (M*) + variación del kardex valorizado entre M* y f
Probado en los fines de mes jul-25 a sep-26: error medio −0,1 M; error típico 2,0 M a un mes y 2,3 M a dos (el contable viejo
sin ajustar erra 2,4 y 2,6). El kardex incluye cuenta y orden y su nivel no coincide con el contable: sólo se usa su variación.
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
import sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
SALIDA = RAIZ / "datos" / "posicion_optima"

# (patrón sobre código, patrón sobre descripción, clase, rubro). El primero que coincide gana.
REGLAS = [
    (r"^1\.2|^1\.3|^3\.", None, "FUERA", "Bienes de uso, intangibles, inversiones permanentes y patrimonio"),
    (r"^1\.1\.04", None, "ATADO", "Mercadería (precio en dólares)"),
    (r"^1\.1\.01\.01\.002\.001", None, "PESOS", "Cheques de terceros en cartera"),
    (r"^1\.1\.01\.01\.002", None, "PESOS", "Tarjetas a cobrar"),
    (r"^1\.1\.01\.01\.00[34]", None, "PESOS", "Certificados y remesas de granos (transitorias)"),
    (r"^1\.1\.01", r"U\$S|USD|DOLAR|SEGURIDAD", "USD", "Caja, bancos y comitentes en dólares"),
    (r"^1\.1\.01\.02\.00[24]", None, "USD", "Caja, bancos y comitentes en dólares"),
    (r"^1\.1\.01", None, "PESOS", "Caja, bancos, comitentes y fondos a rendir en pesos"),
    (r"^1\.1\.02", None, "PESOS", "Inversiones transitorias en pesos (FCI, bonos, plazos fijos)"),
    (r"^1\.1\.03\.01\.001\.001", None, "USD", "Cuentas a cobrar en dólares"),
    (r"^1\.1\.03\.01\.005\.001", None, "USD", "Previsión para incobrables (sobre cuentas en dólares)"),
    (r"^1\.1\.03\.01\.001\.005", None, "USD", "Gestión judicial (cuentas en dólares)"),
    (r"^1\.1\.03\.01\.004", None, "USD", "Cobranzas con tipo de cambio ya fijado"),
    (r"^1\.1\.03\.01\.003", None, "PESOS", "Cobranzas sin fijar tipo de cambio (el cliente ya pagó en pesos)"),
    (r"^1\.1\.03\.01", r"PESOS|\$", "PESOS", "Cuentas a cobrar en pesos y cheques rechazados"),
    (r"^1\.1\.03\.01", None, "PESOS", "Cuentas a cobrar en pesos y cheques rechazados"),
    (r"^1\.1\.03\.02", None, "PESOS", "Créditos impositivos"),
    (r"^1\.1\.03", r"DOLAR|U\$S|USD", "USD", "Otros créditos en dólares"),
    (r"^1\.1\.03", None, "PESOS", "Otros créditos en pesos"),
    (r"^1\.2\.06", r"INZIRA|DOLAR|U\$S", "USD", "Otros créditos en dólares"),
    (r"^2\.1\.01\.01\.001\.002", None, "USD", "Cuentas a pagar en dólares (proveedores)"),
    (r"^2\.1\.01\.01\.002", None, "USD", "Pagos a proveedores con tipo de cambio (a imputar)"),
    (r"^2\.1\.01\.01\.004\.00[27]", None, "USD", "Provisiones de granos y de canje (en dólares)"),
    (r"^2\.1\.01\.01\.004\.008", None, "USD", "Provisiones de ingresos en dólares (rebates a cobrar)"),   # 04/12/2026: la de pesos es la .011
    (r"^2\.1\.01\.01\.004\.011", None, "PESOS", "Provisiones de ingresos en pesos (a cobrar)"),
    (r"^2\.1\.01\.01\.004\.005", None, "PESOS", "Ajuste de valores posdatados en pesos"),
    (r"^2\.1\.01\.01", r"U\$S|USD|DOLAR", "USD", "Cuentas a pagar en dólares (proveedores)"),
    (r"^2\.1\.01\.01", None, "PESOS", "Cuentas a pagar, provisiones y cheques diferidos en pesos"),
    (r"^2\.1\.01\.02", None, "PESOS", "Deudas impositivas"),
    (r"^2\.1\.01\.03", None, "PESOS", "Deudas sociales"),
    (r"^2\.1\.01\.04", r"U\$S|USD|DOLAR", "USD", "Préstamos en dólares"),
    (r"^2\.1\.01\.04", None, "PESOS", "Préstamos en pesos"),
    (r"^2\.1\.01\.05\.001", None, "USD", "Dividendos a pagar"),
    (r"^2\.", r"U\$S|USD|DOLAR", "USD", "Otras deudas en dólares"),
    (r"^2\.2", None, "PESOS", "Deudas no corrientes"),
    (r"^2\.", None, "PESOS", "Otras deudas en pesos"),
    (r"^1\.", None, "PESOS", "Otros activos"),
]


def _clase(cod: str, des: str) -> tuple[str, str]:
    for rc, rd, cl, rub in REGLAS:
        if re.search(rc, cod) and (rd is None or re.search(rd, des.upper())):
            return cl, rub
    return "FUERA", "Sin clasificar"


def _tc(f: str):
    from agentes import conocimiento as K
    tc, src = K._tc_bna(f)
    if not src.startswith("BNA divisa " + f[:7]):
        sr = [(x, v) for x, v in K._serie("usd_oficial") if x[:10] <= f]
        if sr:
            tc, src = sr[-1][1], f"dólar oficial BNA {sr[-1][0][:10]} (mercado.sqlite)"
    return tc, src


def mercaderia_estimada(f: str, contable_usd: float) -> dict:
    """Inventario contable al último fin de mes con el asiento de COSTO + variación del kardex hasta f (ver el método arriba)."""
    from estados import erp
    from bancos import erp as B
    d = dt.date.fromisoformat(f)
    desde = (d - dt.timedelta(days=200)).isoformat()
    # el asiento de valuación del mes: «COSTO PROPIO» (abr-26 «COSTO»), más de 1 M USD en 1.1.04; no «Costo de granos», «COSTO CMB», etc.
    r = erp.consultar("SELECT MAX(x.f) FROM (SELECT MAX(i.Fecha) f FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento "
                      "JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta "
                      f"WHERE p.CodCuenta LIKE '1.1.04%' AND (a.Concepto LIKE 'COSTO PROPIO%' OR a.Concepto = 'COSTO') "
                      f"AND i.Fecha BETWEEN '{desde}' AND '{f}' AND i.Fecha = LAST_DAY(i.Fecha) AND {B.FILT} "
                      "GROUP BY a.Id HAVING ABS(SUM(i.ImporteM2DB - i.ImporteM2CR)) > 1000000) x")["filas"]
    m = str(r[0][0])[:10] if r and r[0][0] else None
    base = {"metodo": "contable (sin asiento de costo en 200 días)", "contable_sin_ajuste_usd": round(contable_usd), "estimada_usd": round(contable_usd)}
    if not m:
        return base
    if m == f:
        return {**base, "metodo": "contable (fin de mes con asiento de costo)", "valuada_al": m}
    md = dt.date.fromisoformat(m)
    ini = dt.date(md.year if md.month >= 7 else md.year - 1, 7, 1).isoformat()
    ars = erp.consultar("SELECT SUM(i.Debe-i.Haber) FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta "
                        f"WHERE p.CodCuenta LIKE '1.1.04%' AND i.Fecha BETWEEN '{ini}' AND '{m}' AND {B.FILT}")["filas"][0][0]
    tcm, _ = _tc(m)
    cont_m = float(ars or 0) / tcm
    try:
        import pandas as pd
        import costo as CO
        L = CO._cargar()
        hasta_k = min(pd.Timestamp(f), L.fecha.max())
        k_m = float(CO._stock_al(L, pd.Timestamp(m)).valor_stock.sum())
        k_f = float(CO._stock_al(L, hasta_k).valor_stock.sum())
    except Exception as e:  # noqa: BLE001
        return {**base, "metodo": f"contable (kardex no disponible: {type(e).__name__})", "valuada_al": m}
    est = cont_m + (k_f - k_m)
    return {"metodo": "contable al último fin de mes con COSTO + variación del kardex", "valuada_al": m,
            "contable_valuado_usd": round(cont_m), "kardex_al_valuado_usd": round(k_m), "kardex_hoy_usd": round(k_f),
            "kardex_fecha": hasta_k.date().isoformat(), "variacion_kardex_usd": round(k_f - k_m),
            "contable_sin_ajuste_usd": round(contable_usd), "estimada_usd": round(est), "ajuste_usd": round(est - contable_usd),
            "error_tipico_usd": 2_000_000 if (d - md).days <= 45 else 2_300_000}


def medir(fecha: str | None = None) -> dict:
    from estados import erp
    from bancos import erp as B
    f = fecha or dt.date.today().isoformat()
    d = dt.date.fromisoformat(f)
    ini = dt.date(d.year if d.month >= 7 else d.year - 1, 7, 1).isoformat()
    r = erp.consultar("SELECT p.CodCuenta, MAX(p.Descripcion) d, ROUND(SUM(i.Debe-i.Haber),2) ars, ROUND(SUM(i.ImporteM2DB-i.ImporteM2CR),2) usd "
                      "FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta "
                      f"WHERE (p.CodCuenta LIKE '1.%' OR p.CodCuenta LIKE '2.%') AND i.Fecha BETWEEN '{ini}' AND '{f}' AND {B.FILT} "
                      "GROUP BY 1 HAVING ABS(SUM(i.Debe-i.Haber))>1000")
    from agentes import conocimiento as K
    tc, tc_src = K._tc_bna(f)
    if not tc_src.startswith("BNA divisa " + f[:7]):            # fuera de la caja multiescala: dólar oficial de esa fecha
        sr = [(x, v) for x, v in K._serie("usd_oficial") if x[:10] <= f]
        if sr:
            tc, tc_src = sr[-1][1], f"dólar oficial BNA {sr[-1][0][:10]} (mercado.sqlite)"
    cuentas = []
    for cod, des, ars, usd in r["filas"]:
        cod, des, ars, usd = str(cod), str(des or "").strip(), float(ars or 0), float(usd or 0)
        cl, rub = _clase(cod, des)
        # valor en USD de hoy: en pesos = saldo $ ÷ TC; en dólares = saldo $ ÷ TC (el mayor ya está al cambio del cierre) salvo
        # bancos/cajas U$S que llevan el USD del libro; atado al dólar = saldo $ ÷ TC (costo en pesos al cambio de hoy)
        v = usd if (cl == "USD" and cod.startswith("1.1.01")) else ars / tc
        lado = "activo" if cod.startswith("1") else "pasivo"
        if cl == "PESOS" and lado == "pasivo" and v > 0 and not rub.startswith("Provisiones de ingresos"):     # deuda en pesos con saldo deudor: pago antes de cargar la deuda
            cl, rub = "FUERA", "Saldo deudor en deudas en pesos (pago registrado antes que la deuda)"
        cuentas.append({"cuenta": cod, "nombre": des, "clase": cl, "rubro": rub, "lado": lado, "usd": round(v)})
    atado0 = sum(c["usd"] for c in cuentas if c["clase"] == "ATADO")
    merc = mercaderia_estimada(f, atado0)
    if merc.get("ajuste_usd"):
        cuentas.append({"cuenta": "AJUSTE.KARDEX", "nombre": f"Mercadería: costo no asentado desde {merc['valuada_al']} (variación del kardex)",
                        "clase": "ATADO", "rubro": "Mercadería (precio en dólares)", "lado": "activo", "usd": merc["ajuste_usd"]})
    tot = lambda cl, lado=None: sum(c["usd"] for c in cuentas if c["clase"] == cl and (lado is None or c["lado"] == lado))  # noqa: E731
    pesos_act, pesos_pas = tot("PESOS", "activo"), tot("PESOS", "pasivo")
    usd_act, usd_pas, atado = tot("USD", "activo"), tot("USD", "pasivo"), tot("ATADO")
    pos_pesos = pesos_act + pesos_pas            # los pasivos vienen negativos
    pos_usd = usd_act + usd_pas + atado
    rubros = {}
    for c in cuentas:
        if c["clase"] == "FUERA":
            continue
        k = (c["clase"], c["lado"], c["rubro"])
        rubros[k] = rubros.get(k, 0) + c["usd"]
    tabla = [{"clase": k[0], "lado": k[1], "rubro": k[2], "usd": round(v)} for k, v in sorted(rubros.items(), key=lambda kv: (kv[0][0], kv[0][1], -abs(kv[1])))
             if abs(v) >= 5000]
    sens = [{"devaluacion": dv, "resultado_usd": round(-pos_pesos * (1 - 1 / (1 + dv)))} for dv in (-0.05, 0.05, 0.10, 0.20, 0.30, 0.50)]
    # parte de flujo: piezas de la remedición por ejercicio (manual, capítulo 3)
    flujo = None
    try:
        R = json.loads((RAIZ / "pentagono" / "datos" / "manual" / "remedicion.json").read_text(encoding="utf-8"))
        flujo = [{"ejercicio": f"EJ{z['ej'] % 100:02d}", **{k: round(v, 2) for k, v in (z.get("piezas") or {}).items()}} for z in R.get("ejercicios", [])[-4:]]
    except Exception:  # noqa: BLE001
        pass
    out = {"fecha": f, "tc": tc, "tc_fuente": tc_src, "metodo": __doc__,
           "posicion_pesos_neta_usd": round(pos_pesos), "posicion_dolares_neta_usd": round(pos_usd),
           "activos_pesos_usd": round(pesos_act), "pasivos_pesos_usd": round(pesos_pas),
           "activos_dolares_usd": round(usd_act), "pasivos_dolares_usd": round(usd_pas), "mercaderia_atada_al_dolar_usd": round(atado), "mercaderia_metodo": merc,
           "lectura": ("Largo pesos: una devaluación resta" if pos_pesos > 0 else "Corto pesos: una devaluación suma") +
                      f" {abs(round(pos_pesos * (1 - 1 / 1.10))):,} USD por cada 10 % (posición neta en pesos {round(pos_pesos):,} USD).".replace(",", "."),
           "por_rubro": tabla, "sensibilidad": sens, "remedicion_por_pieza_M_usd": flujo,
           "sin_clasificar": [c for c in cuentas if c["rubro"] == "Sin clasificar" and abs(c["usd"]) >= 5000],
           "excluidos_saldo_deudor": [c for c in cuentas if c["rubro"].startswith("Saldo deudor en deudas en pesos") and c["usd"] >= 5000],
           "excluidos_saldo_deudor_usd": round(sum(c["usd"] for c in cuentas if c["rubro"].startswith("Saldo deudor en deudas en pesos"))),
           "cuentas": cuentas}
    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / "cambiaria.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    o = medir(sys.argv[1] if len(sys.argv) > 1 else None)
    print(o["fecha"], "TC", o["tc"])
    for t in o["por_rubro"]:
        print(f"  {t['clase']:6} {t['lado']:7} {t['rubro'][:70]:70} {t['usd']:>14,}")
    print("Pesos: activos", f"{o['activos_pesos_usd']:,}", "pasivos", f"{o['pasivos_pesos_usd']:,}", "neta", f"{o['posicion_pesos_neta_usd']:,}")
    print("Dólares: activos", f"{o['activos_dolares_usd']:,}", "pasivos", f"{o['pasivos_dolares_usd']:,}", "mercadería", f"{o['mercaderia_atada_al_dolar_usd']:,}", "neta", f"{o['posicion_dolares_neta_usd']:,}")
    print(o["lectura"]); print(o["sensibilidad"]); print(o["remedicion_por_pieza_M_usd"]); print("sin clasificar", o["sin_clasificar"][:10])
    print("excluidos (saldo deudor en deudas en pesos)", f"{o['excluidos_saldo_deudor_usd']:,}", [(c["cuenta"], c["nombre"][:30], c["usd"]) for c in o["excluidos_saldo_deudor"]])
