"""Foto del día: lee la base (sólo lectura) y la deja en la forma que usa calculo.py.

Portado de DESAB_cashflow_app/fuentes.py. Agrega las capas de la posición de la tesorería anterior
(desab-estados/app/teso/clasif.py): bancos y caja, cheques de terceros, inversiones, granos a cobrar,
granos a pagar a productores y cheques propios, cuenta por cuenta, para la posición del día.

Cada consulta está en consultas.sql. Si una consulta secundaria falla (granos, deuda,
histórico), la foto sale igual con un aviso; si fallan los saldos del mayor, no hay foto.
"""
from __future__ import annotations

import datetime as dt
import os
import pathlib
import re
import statistics
from collections import defaultdict

import db  # db.py de la raíz de la plataforma (READ ONLY)

AQUI = pathlib.Path(__file__).resolve().parent

# Capas de la posición (mismas cuentas que la app de Estados y Tesorería, clasif.py)
CB = ("1.1.01.01.001", "1.1.01.01.007", "1.1.01.02.001", "1.1.01.02.002", "1.1.01.03")
IN = ("1.1.01.02.003", "1.1.01.02.004", "1.1.02", "1.1.03.03.008")
CH = ("1.1.01.01.002",)
CER = ("1.1.01.01.003",)
DEUDORES = ("1.1.03.01",)
GC = ("1.1.03.01.001.002", "1.1.03.01.001.003", "1.1.03.01.001.007")
PROV = ("2.1.01.01.001",)
CP = ("2.1.01.01.004.005",)
FISC = ("2.1.01.02",)
SUEL = ("2.1.01.03",)
PREST = ("2.1.01.04", "2.2.01")
GP = ("2.1.01.01.001.003", "2.1.01.01.001.006", "2.1.01.01.004.002")   # granos a pagar a productores (teso/clasif.py)

# Capas de la posición del día (mismo orden y nombres que la tesorería anterior)
CAPAS = [("CB", "Bancos y caja", CB), ("CH", "Cheques de terceros en cartera", CH), ("IN", "Comitentes e inversiones", IN),
         ("GC", "Granos a cobrar", GC), ("GP", "Granos a pagar a productores", GP), ("CP", "Cheques propios pendientes de débito", CP)]


def capa_de(cod):
    for k, _, pref in CAPAS:
        if _empieza(cod, pref):
            return k
    return None


def grupo_cuenta(cod, es_usd):
    """Agrupación de la tesorería anterior para las barras por banco y capa."""
    k = capa_de(cod)
    if k == "CB":
        if str(cod).startswith("1.1.01.02"):
            return "Bancos " + ("U$S" if es_usd else "$")
        if str(cod).startswith("1.1.01.03"):
            return "Fondos a rendir"
        return "Caja " + ("U$S" if es_usd else "$")
    return dict((c[0], c[1]) for c in CAPAS).get(k, "Otras") + (" U$S" if es_usd else "")

_USD = re.compile(r"U\$S|U\$D|USD|D[OÓ]LAR", re.I)


def leer_consultas(ruta=None):
    ruta = pathlib.Path(ruta or os.environ.get("DESAB_CONSULTAS") or AQUI / "consultas.sql")
    bloques, nombre, buf = {}, None, []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*--\s*name:\s*(\w+)", linea)
        if m:
            if nombre:
                bloques[nombre] = "\n".join(buf).strip()
            nombre, buf = m.group(1), []
        elif nombre and not linea.strip().startswith("--"):
            buf.append(linea)
    if nombre:
        bloques[nombre] = "\n".join(buf).strip()
    return bloques


def _f(x):
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


def _empieza(cod, prefijos):
    return str(cod or "").strip().startswith(prefijos)


def _es_usd(m):
    return str(m).strip() == "2"


def _suc(r):
    v = r.get("suc")
    return str(int(v)) if v not in (None, "", 0, "0") else "0"


def _mas(fecha, dias):
    return (dt.date.fromisoformat(str(fecha)[:10]) + dt.timedelta(days=int(dias))).isoformat()


def foto_del_dia(P, hoy=None):
    hoy = hoy or dt.date.today()
    Q = leer_consultas()
    avisos, tiempos = [], {}
    fuente_cli = P.get("fuente_clientes", "ctacte")
    with db.Sesion() as s:
        def correr(nombre, obligatoria=False):
            try:
                r = s.filas(Q[nombre])
                tiempos[nombre] = s.ultimo_s
                return r
            except Exception as e:
                if obligatoria:
                    raise
                avisos.append(f"No se pudo leer «{nombre}»: {str(e)[:180]}")
                return None

        saldos = correr("saldos", obligatoria=True)
        tc_filas = correr("tc") or []
        filas = {n: correr(n) for n in ("cheques_cartera", "cheques_propios", "proveedores", "corredores", "certificados",
                                        "contratos", "cereales", "pizarra", "deuda_financiera", "historico",
                                        "sucursales", "plan")}
        filas["clientes"] = correr("clientes_aplicaciones" if fuente_cli == "aplicaciones" else "clientes_ctacte")
        try:   # CUIT de quien entregó cada cheque (para el BCRA); opcional
            filas["cheques_cuit"] = s.filas(Q["cheques_cuit"])
        except Exception as e:
            filas["cheques_cuit"] = []
            avisos.append(f"No se pudo leer «cheques_cuit» (sin ajuste por BCRA): {str(e)[:150]}")
        prv_ap = [int(x) for x in P.get("proveedores_por_aplicaciones") or []]
        filas["proveedores_aplicaciones"] = None
        if prv_ap:
            try:
                filas["proveedores_aplicaciones"] = s.filas(Q["proveedores_aplicaciones"].replace("{prv}", ",".join(map(str, prv_ap))))
                tiempos["proveedores_aplicaciones"] = s.ultimo_s
            except Exception as e:
                avisos.append(f"No se pudo leer «proveedores_aplicaciones»: {str(e)[:180]}; esos proveedores quedan con el saldo de ctacte_prov.")

    # ---------------- tipo de cambio
    tcs = [_f(r["tc"]) for r in tc_filas if _f(r["tc"]) > 0]
    tc = statistics.median(tcs) if tcs else float(P.get("tc") or 0)
    if not tcs:
        avisos.append(f"La base no trajo cotización del dólar: se usa el parámetro ({tc}).")
    elif tc_filas[0]["f"] < (hoy - dt.timedelta(days=5)).isoformat():
        avisos.append(f"La última cotización cargada es del {tc_filas[0]['f']}.")

    # ---------------- saldos del mayor
    cuentas = [{"cod": str(r["cod"]).strip(), "des": str(r.get("des") or "").strip(), "ars": _f(r["ars"]), "usd": _f(r["usd"]),
                "es_usd": _USD.search(str(r.get("des") or "")) is not None} for r in saldos]

    def suma(prefijos, excluir=()):
        return sum(c["ars"] for c in cuentas if _empieza(c["cod"], prefijos) and not (excluir and _empieza(c["cod"], excluir)))

    incluir_inv = P.get("incluir_inversiones", True)
    disponible = []
    for c in sorted(cuentas, key=lambda c: c["cod"]):
        capa = "CB" if _empieza(c["cod"], CB) else ("IN" if incluir_inv and _empieza(c["cod"], IN) else None)
        if not capa:
            continue
        saldo = c["usd"] * tc if c["es_usd"] else c["ars"]
        if abs(saldo) < 1:
            continue
        d = {"id": "cta:" + c["cod"], "nombre": c["des"], "cuenta": c["cod"], "saldo": round(saldo, 2),
             "moneda": "USD" if c["es_usd"] else "ARS", "capa": capa}
        if c["es_usd"]:
            d["saldo_usd"] = c["usd"]
        disponible.append(d)

    # capas de la posición (saldo del mayor, cuentas en dólares al TC del día como en el disponible)
    capas = []
    for c in sorted(cuentas, key=lambda c: c["cod"]):
        k = capa_de(c["cod"])
        if not k or (k == "IN" and not incluir_inv):
            continue
        saldo = c["usd"] * tc if c["es_usd"] else c["ars"]
        if abs(saldo) < 1:
            continue
        capas.append({"capa": k, "cuenta": c["cod"], "nombre": c["des"], "saldo": round(saldo, 2), "moneda": "USD" if c["es_usd"] else "ARS",
                      "saldo_usd": c["usd"] if c["es_usd"] else None, "grupo": grupo_cuenta(c["cod"], c["es_usd"])})

    partidas = []

    def add(imp, usd, **p):
        p.update(importe=round(imp * (tc if usd else 1), 2), moneda="USD" if usd else "ARS", importe_usd=imp if usd else None)
        partidas.append(p)

    # ---------------- cheques de terceros en cartera (se acreditan al vencimiento más el clearing)
    clearing = int(P.get("dias_clearing", 1))
    prob_ch = float(P.get("prob_cheques", 0.98))
    nid = {(str(x["id"]), str(x["it"])): "".join(ch for ch in str(x.get("nid") or "") if ch.isdigit())
           for x in (filas.get("cheques_cuit") or [])}
    for r in filas["cheques_cartera"] or []:
        add(_f(r["imp"]), _es_usd(r.get("m")), nid=nid.get((str(r["id"]), str(r["it"]))) or None,
            key=f"valor:CH3:{r['id']}:{r['it']}", concepto="cheques_cartera",
            fecha=_mas(r["f"], clearing), prob=prob_ch, contraparte=r.get("nom") or f"Cliente {r.get('cli')}",
            detalle=f"{'E-cheq' if str(r.get('echeq')) == '1' else 'Cheque'} N° {r.get('nro')} (vence {r['f']})",
            cuenta="1.1.01.01.002.002" if _es_usd(r.get("m")) else "1.1.01.01.002.001", origen="sistema", tabla="valores",
            sucursal=_suc(r), tercero=str(r.get("cli") or ""), vence=r["f"], echeq=str(r.get("echeq")) == "1", alta=r.get("alta"))

    # ---------------- cheques propios pendientes de débito
    for r in filas["cheques_propios"] or []:
        add(-abs(_f(r["imp"])), _es_usd(r.get("m")), key=f"chp:{r.get('banco')}:{r.get('cta')}:{r['nro']}",
            concepto="cheques_propios", fecha=r["f"], prob=1.0, contraparte=r.get("nom") or f"Proveedor {r.get('prv')}",
            detalle=f"Cheque propio N° {r['nro']}" + (f" · se debita de {r['cod_banco']}" if r.get("cod_banco") else ""),
            cuenta="2.1.01.01.004.005", origen="sistema", tabla="op_valores", sucursal="0", tercero=str(r.get("prv") or ""),
            cuenta_banco=str(r.get("cod_banco") or ""))

    # ---------------- clientes
    cli = []
    for r in filas["clientes"] or []:
        if fuente_cli == "aplicaciones":
            v = _f(r["total_usd"]) - _f(r["aplicado_usd"])
            cli.append((f"cxc:{r['id']}", v, True, r))
        else:
            imp, m2 = _f(r["imp"]), _f(r.get("imp_m2"))
            usd = _es_usd(r.get("m")) and m2 and abs(imp - m2) <= 0.01 * abs(imp or 1)  # importes guardados en dólares
            cli.append((f"cxc:{r['id']}:{r['ren']}", _f(r["saldo"]), bool(usd), r))
    signo = -1 if sum(v * (tc if u else 1) for _, v, u, _ in cli) < 0 else 1
    if signo < 0:
        avisos.append("Clientes: el saldo vino con signo negativo; se invirtió para leerlo como a cobrar.")
    for key, v, usd, r in cli:
        add(signo * v, usd, key=key, concepto="cobranza_clientes", fecha=r["f"], prob=float(P.get("prob_clientes", 0.95)),
            contraparte=r.get("nom") or f"Cliente {r.get('cli')}",
            detalle=f"{r.get('tcb') or ''} {r.get('id')}" + (" · granos" if str(r.get("gr")) == "1" else ""),
            cuenta=("1.1.03.01.001.002" if usd else "1.1.03.01.001.003") if str(r.get("gr")) == "1" else
            ("1.1.03.01.001.001" if usd else "1.1.03.01.001.009"), sucursal=_suc(r), tercero=str(r.get("cli") or ""),
            origen="sistema", tabla="cbtes_aplica_val" if fuente_cli == "aplicaciones" else "ctacte")

    # ---------------- proveedores (a pagar = negativo)
    prv = filas["proveedores"] or []
    ap = filas.get("proveedores_aplicaciones")
    if ap is not None:     # estos proveedores salen de lo facturado menos lo aplicado, con su vencimiento real
        quitar = {str(x) for x in P.get("proveedores_por_aplicaciones") or []}
        prv = [r for r in prv if str(r.get("prv")) not in quitar]
        hoy_s = hoy.isoformat()
        for r in ap:
            vencida = r["f"] < hoy_s
            add(-_f(r["usd"]), True, key=f"cxp:{r['id']}:{r.get('tcb')}:{r['f']}", concepto="proveedores",
                fecha=hoy_s if vencida else r["f"], prob=1.0, contraparte=r.get("nom") or f"Proveedor {r.get('prv')}",
                detalle=f"{r.get('tcb') or ''} {r['id']} del {r.get('fe')}" + (f" · {r['con'][:40]}" if r.get("con") else "") +
                        (f" · vencida el {r['f']}" if vencida else ""),
                cuenta="2.1.01.01.001.004" if str(r.get("gr")) == "1" else "2.1.01.01.001.002", sucursal=_suc(r),
                tercero=str(r.get("prv") or ""), origen="sistema", tabla="ctacte_prov − cbtes_aplica_val", vence=r["f"])
    sg = -1 if sum(_f(r["saldo"]) * (tc if _es_usd(r.get("m")) else 1) for r in prv) > 0 else 1
    if sg < 0:
        avisos.append("Proveedores: el saldo vino positivo; se invirtió para leerlo como a pagar.")
    for r in prv:
        add(sg * _f(r["saldo"]), _es_usd(r.get("m")), key=f"cxp:{r['id']}:{r.get('tcb')}:{r['f']}", concepto="proveedores",
            fecha=r["f"], prob=1.0, contraparte=r.get("nom") or f"Proveedor {r.get('prv')}",
            detalle=f"{r.get('tcb') or ''} {r['id']}" + (" · granos" if str(r.get("gr")) == "1" else ""),
            cuenta=("2.1.01.01.001.004" if _es_usd(r.get("m")) else "2.1.01.01.001.003") if str(r.get("gr")) == "1" else
            ("2.1.01.01.001.002" if _es_usd(r.get("m")) else "2.1.01.01.001.001"), sucursal=_suc(r), tercero=str(r.get("prv") or ""),
            origen="sistema", tabla="ctacte_prov")

    # ---------------- corredores: cobro de granos vendidos
    cor = filas["corredores"] or []
    sg = -1 if sum(_f(r["imp"]) for r in cor) < 0 else 1
    for r in cor:
        add(sg * _f(r["imp"]), _es_usd(r.get("m")), key=f"cor:{r['f']}:{r.get('m')}:{r.get('st')}", concepto="venta_granos",
            fecha=r["f"], prob=float(P.get("prob_corredores", 1.0)), contraparte="Corredores y exportadores",
            detalle=f"Liquidaciones a cobrar ({r.get('n')} comprobantes)",
            cuenta="1.1.03.01.001.002" if _es_usd(r.get("m")) else "1.1.03.01.001.003", origen="sistema",
            tabla="ctacte_corredor", sucursal="0")

    # ---------------- deuda financiera
    # pbi_deuda_financiera viene en MILES (07/11/2026: «PRESTAMO 500 · tasa 7,75» es el Nación de 1,5 M en tres cuotas
    # de 500 mil; el total, 3,24 M USD, cierra con los préstamos vivos del mayor). Parámetro deuda_pbi_escala.
    esc = float(P.get("deuda_pbi_escala") or 1000)
    for i, r in enumerate(filas["deuda_financiera"] or []):
        usd = _es_usd(r.get("m")) or "U" in str(r.get("mon") or "").upper()
        add(-abs(_f(r["imp"])) * esc, usd, escala=esc, key=f"deuda:{r.get('banco')}:{r.get('ins')}:{r['f']}:{i}", concepto="deuda_financiera",
            fecha=r["f"], prob=1.0, contraparte=f"Banco {r.get('banco')}", detalle=f"{r.get('ins') or 'Deuda'} · tasa {r.get('tasa')}",
            cuenta="2.1.01.04.001", origen="sistema", tabla="pbi_deuda_financiera", sucursal="0")
    if filas["deuda_financiera"] == []:
        avisos.append("No hay vencimientos en pbi_deuda_financiera: cargá las cuotas de préstamos como reglas.")

    granos, a_recibir, precios = _granos(filas, P, tc, hoy, avisos)
    historico = _historico(filas["historico"] or [])

    # ---------------- conciliación: mayor contra detalle
    def det(conc, tabla=None):
        return sum(p["importe"] for p in partidas if p["concepto"] == conc and (tabla is None or p.get("tabla") == tabla))

    cer_det = sum(_f(r["imp"]) * (tc if _es_usd(r.get("m")) else 1) for r in filas["certificados"] or [])
    saldos_c = [
        {"rubro": "Caja, bancos" + (" e inversiones líquidas" if incluir_inv else ""), "cuentas": "1.1.01.01.001/007, 1.1.01.02, 1.1.01.03" + (", 1.1.02" if incluir_inv else ""),
         "contable": suma(CB) + (suma(IN) if incluir_inv else 0), "detalle": sum(d["saldo"] for d in disponible), "concepto": "disponible",
         "nota": "El detalle valúa las cuentas en dólares al TC de hoy y el mayor al TC histórico: la diferencia es de cambio."},
        {"rubro": "Cheques de terceros en cartera", "cuentas": "1.1.01.01.002", "contable": suma(CH),
         "detalle": sum(p["importe"] for p in partidas if p["concepto"] == "cheques_cartera"), "concepto": "cheques_cartera",
         "nota": "Detalle: valores CH3 en cartera con vencimiento entre −60 y +730 días (sin ponderar por rechazo). La cuenta incluye tarjetas y transferencias."},
        {"rubro": "Certificados de granos", "cuentas": "1.1.01.01.003", "contable": suma(CER), "detalle": cer_det, "concepto": "granos",
         "nota": "Valores CER en cartera. Entran al flujo cuando se planifica su venta."},
        {"rubro": "Deudores por ventas", "cuentas": "1.1.03.01 sin granos a cobrar", "contable": suma(DEUDORES, excluir=GC),
         "detalle": det("cobranza_clientes"), "concepto": "cobranza_clientes",
         "nota": "Detalle: cuenta corriente abierta con vencimiento entre −180 y +730 días."},
        {"rubro": "Granos a cobrar (corredores)", "cuentas": "1.1.03.01.001.002/003/007", "contable": suma(GC),
         "detalle": det("venta_granos", "ctacte_corredor"), "concepto": "venta_granos"},
        {"rubro": "Granos a pagar a productores", "cuentas": "2.1.01.01.001.003/006, 2.1.01.01.004.002", "contable": suma(GP),
         "detalle": None, "concepto": "proveedores",
         "nota": "Capa de la tesorería anterior. Las facturas de granos abiertas entran en Proveedores (cuentas 2.1.01.01.001.003/004)."},
        {"rubro": "Proveedores", "cuentas": "2.1.01.01.001", "contable": suma(PROV), "detalle": det("proveedores"), "concepto": "proveedores",
         "nota": "Brecha conocida libros contra cuenta corriente (≈19 % en oct-2026): revaluaciones y provisiones sin proveedor."},
        {"rubro": "Cheques propios diferidos", "cuentas": "2.1.01.01.004.005", "contable": suma(CP), "detalle": det("cheques_propios"),
         "concepto": "cheques_propios"},
        {"rubro": "Préstamos bancarios y financieros", "cuentas": "2.1.01.04, 2.2.01", "contable": suma(PREST), "detalle": det("deuda_financiera"),
         "concepto": "deuda_financiera", "nota": "El detalle son los vencimientos informados; el mayor es el capital total."},
        {"rubro": "Deudas fiscales", "cuentas": "2.1.01.02", "contable": suma(FISC), "detalle": None, "concepto": "impuestos",
         "nota": "Se cancela con las reglas de impuestos: compará con el vencimiento del mes."},
        {"rubro": "Sueldos y cargas a pagar", "cuentas": "2.1.01.03", "contable": suma(SUEL), "detalle": None, "concepto": "sueldos",
         "nota": "Se cancela con las reglas de sueldos y cargas sociales."},
    ]
    for r in saldos_c:
        if r["detalle"] is None:
            r["detalle"], r["solo_contable"] = r["contable"], True

    return {"fecha": hoy.isoformat(), "tc": round(tc, 4), "demo": False, "disponible": disponible, "capas": capas, "partidas": partidas,
            "granos": granos, "granos_a_recibir": a_recibir, "precios_pizarra": precios, "saldos": saldos_c,
            "historico": historico, "generada": dt.datetime.now().isoformat(timespec="seconds"), "avisos": avisos,
            "tiempos": tiempos, "fuente_clientes": fuente_cli,
            "sucursales": {_suc({"suc": r["id"]}): str(r.get("des") or "").strip().title() for r in filas["sucursales"] or [] if _suc({"suc": r["id"]}) != "0"},
            "plan": {str(r["cod"]).strip(): str(r.get("des") or "").strip() for r in filas["plan"] or []}}


def _nombre_cereal(cereales):
    m = {}
    for r in cereales or []:
        cod = next((r[k] for k in r if k.lower() in ("cod_cereal", "idcereal", "id", "codigo")), None)
        nom = next((r[k] for k in r if any(x in k.lower() for x in ("descrip", "nombre", "detalle"))), None)
        if cod is not None and nom:
            m[str(cod).strip()] = str(nom).strip().title()
    return m


def _granos(filas, P, tc, hoy, avisos):
    nombres = _nombre_cereal(filas.get("cereales"))
    nom = lambda c: nombres.get(str(c).strip(), f"Cereal {c}")
    signo_op = {str(k): v for k, v in (P.get("granos_signo_operacion") or {"1": 1, "2": -1, "3": 1}).items()}
    stock, n_ct, a_recibir = defaultdict(float), defaultdict(int), []
    for r in filas.get("contratos") or []:
        kg, sg = _f(r.get("kg")), signo_op.get(str(r.get("op")), 0)
        if not kg or not sg:
            continue
        g = nom(r.get("cer"))
        fe = r.get("fe") or r.get("fv") or r.get("f")
        tn = sg * kg / 1000
        if not fe or fe < hoy.isoformat():
            stock[g] += tn
            n_ct[g] += 1
        else:
            a_recibir.append({"grano": g, "tn": tn, "fecha": fe, "detalle": f"Contrato {r['id']} (operación {r.get('op')})"})
    granos = [{"grano": g, "tn": round(t, 3), "contratos": n_ct[g], "cuenta": "contratos",
               "detalle": "Contratos abiertos con entrega vencida (compras − ventas)"} for g, t in stock.items()]
    cer = filas.get("certificados") or []
    cer_total = sum(_f(r["imp"]) * (tc if _es_usd(r.get("m")) else 1) for r in cer)
    if cer_total:
        granos.append({"grano": "Certificados CER", "tn": 0.0, "valor_ars": round(cer_total, 2), "certificados": len(cer),
                       "detalle": "Certificados en cartera, valuados por su importe", "cuenta": "1.1.01.01.003"})
    precios = {}
    for r in filas.get("pizarra") or []:
        pr = _f(r.get("pr"))
        if pr > 0 and tc:
            precios[nom(r.get("cer"))] = {"usd_tn": round(pr / tc, 2), "ars_tn": pr, "fecha": r.get("f")}
    viejos = [f"{g} ({v['fecha']})" for g, v in precios.items() if str(v["fecha"]) < (hoy - dt.timedelta(days=10)).isoformat()]
    if viejos:
        avisos.append("Pizarra desactualizada en la base: " + ", ".join(viejos) + ". Se usan los precios de Parámetros.")
    if filas.get("contratos"):
        avisos.append("Granos: el sentido de cada TipoOperacion (compra suma, venta resta) es un supuesto editable en Parámetros; confirmarlo con Sistemas.")
    return granos, a_recibir, {g: v for g, v in precios.items() if g not in [x.split(" (")[0] for x in viejos]}


_EXCL_GASTO = re.compile(r"SUELDO|CARGAS|CONTRIB|JORNAL|AMORTIZ|IMPUESTO|INGRESOS BRUTOS|IIBB|GANANCIA|INTERES|DIF.*CAMBIO|"
                         r"PREVISI|INCOBRABLE|COSTO|MERCADER|INFLACI|REEXPRES|DEUDORES", re.I)
_EXCL_PREF6 = {"510101", "510102", "510103", "510104", "510112", "510201", "510202", "510910"}


def _clase_historico(cod, des):
    if _empieza(cod, SUEL):
        return "sueldos"
    if _empieza(cod, FISC):
        return "impuestos"
    c = str(cod).replace(".", "")
    if c.startswith("51") and c[:6] not in _EXCL_PREF6 and not c.startswith("5102") and not _EXCL_GASTO.search(str(des or "")):
        return "gastos"
    return None


def _historico(rows, max_gastos=12):
    """Promedio mensual por cuenta de los últimos meses cerrados, con su reparto por sucursal.
    Sueldos: lo devengado a pagar (haber de 2.1.01.03). Impuestos: lo cancelado (debe de 2.1.01.02).
    Gastos: lo imputado a resultados (5.1 sin costo de venta, sueldos, impuestos, intereses ni amortizaciones)."""
    meses = sorted({r["ym"] for r in rows}) or ["sin datos"]
    n = len(meses)
    cta = {}
    for r in rows:
        clase = _clase_historico(r["cod"], r.get("des"))
        if not clase:
            continue
        v = _f(r["haber"]) if clase == "sueldos" else _f(r["debe"]) if clase == "impuestos" else _f(r["debe"]) - _f(r["haber"])
        c = cta.setdefault(r["cod"], {"cod": str(r["cod"]).strip(), "des": str(r.get("des") or "").strip(), "clase": clase,
                                      "mensual": 0.0, "reparto": defaultdict(float)})
        c["mensual"] += v / n
        c["reparto"][_suc(r)] += v
    out = [c for c in cta.values() if c["mensual"] > 0]
    gastos = sorted([c for c in out if c["clase"] == "gastos"], key=lambda c: -c["mensual"])
    resto = gastos[max_gastos:]
    out = [c for c in out if c["clase"] != "gastos"] + gastos[:max_gastos]
    if resto:
        rep = defaultdict(float)
        for c in resto:
            for k, v in c["reparto"].items():
                rep[k] += v
        out.append({"cod": "5.1", "des": f"Otros gastos ({len(resto)} cuentas)", "clase": "gastos",
                    "mensual": sum(c["mensual"] for c in resto), "reparto": rep})
    for c in out:
        tot = sum(v for v in c["reparto"].values() if v > 0)
        c["reparto"] = {k: round(v / tot, 4) for k, v in c["reparto"].items() if v > 0} if tot else {"0": 1.0}
        c["mensual"] = round(c["mensual"], 2)
    return {"meses": meses, "cuentas": out, "ventas_contado_diario": 0.0}


def probar():
    """Corre cada consulta y muestra filas y segundos, sin imprimir nombres ni importes."""
    Q = leer_consultas()
    print(f"Base {db.CFG['database']} en {db.CFG['host']} como {db.CFG['user']}")
    with db.Sesion() as s:
        for n, sql in Q.items():
            try:
                r = s.filas(sql)
                print(f"  ok    {n:24s} {len(r):7d} filas  {s.ultimo_s:6.1f} s  columnas: {', '.join(list(r[0])[:8]) if r else '-'}")
            except Exception as e:
                print(f"  FALLA {n:24s} {str(e)[:160]}")
