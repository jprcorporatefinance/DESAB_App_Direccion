"""Cuentas del ERP, extractos ya cargados en el ERP y datos DEMO.

DEMO: para cada cuenta bancaria activa del ERP se arma un extracto sintético a partir de los libros reales de los últimos
75 días: la mayoría de los renglones aparece en el banco (con 0 a 2 días de diferencia; los cheques, más tarde), algunos
quedan sólo en libros (cheques no debitados, depósitos en tránsito), algunos impuestos se parten en varias líneas y se agregan
partidas sólo del banco (comisiones, ley 25.413, SIRCREB, intereses) de los últimos días. El saldo inicial del banco es el de
libros al comienzo, así que el puente cierra. Todo queda marcado origen='demo' y nunca se mezcla con datos reales.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import random
import re

from . import almacen as A
from . import erp as E
from .interbanking import BANCOS


def id_cuenta(banco: str, moneda: str, numero: str) -> str:
    return f"{banco or '000'}:{moneda}:{re.sub(r'[^0-9A-Za-z]', '', str(numero or ''))}"


def digitos(s) -> str:
    return re.sub(r"\D", "", str(s or ""))


def _comun(a: str, b: str) -> int:
    """Largo de la subcadena común más larga de dígitos (para proponer el mapeo por número de cuenta)."""
    a, b = digitos(a).lstrip("0"), digitos(b).lstrip("0")
    best = 0
    for i in range(len(a)):
        for j in range(i + best + 1, len(a) + 1):
            if a[i:j] in b:
                best = j - i
            else:
                break
    return best


def proponer(cta: dict, erp_ctas: list[dict]) -> dict | None:
    """Cuenta contable propuesta para una cuenta bancaria: mismo banco (código BCRA), misma moneda y número parecido."""
    mejor, pmejor = None, 0.0
    for e in erp_ctas:
        if not e["idcuenta"]:
            continue
        p = 0.0
        if cta.get("erp_id") and cta["erp_id"] == e["erp_id"]:
            p += 10
        if e["bcra"] and e["bcra"] == cta.get("banco"):
            p += 3
        if e["moneda"] == cta.get("moneda"):
            p += 2
        c = _comun(cta.get("numero"), e["numero"])
        if c >= 4:
            p += c
        if "NO USAR" in (e["cuenta_desc"] or "").upper():
            p -= 5
        if p > pmejor:
            mejor, pmejor = e, p
    return mejor if pmejor >= 7 else None


def alta_cuenta(c, cid, banco, moneda, numero, nombre, origen, erp_id=None, tipo="CC", cbu=""):
    ahora = A.ahora()
    ex = c.execute("SELECT origen FROM cuentas WHERE id=?", (cid,)).fetchone()
    if ex:
        c.execute("UPDATE cuentas SET banco_nombre=COALESCE(NULLIF(?,''),banco_nombre), nombre=COALESCE(NULLIF(?,''),nombre), "
                  "erp_id=COALESCE(erp_id,?), actualizado=? WHERE id=?", (BANCOS.get(banco, ""), nombre, erp_id, ahora, cid))
    else:
        c.execute("INSERT INTO cuentas VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                  (cid, banco, BANCOS.get(banco, banco), tipo, moneda, numero, cbu, nombre, origen, erp_id, ahora, ahora))


def cuentas_desde_erp(usuario="sistema") -> dict:
    """Da de alta (o actualiza) las cuentas bancarias del ERP y propone su cuenta contable. No pisa mapeos confirmados."""
    with E.sesion() as s:
        ectas = E.cuentas_erp(s)
    n = 0
    with A._lock, A.con() as c:
        for e in ectas:
            if not e["bcra"] or not e["idcuenta"] or "NO USAR" in (e["cuenta_desc"] or "").upper():
                continue
            cid = id_cuenta(e["bcra"], e["moneda"], e["numero"])
            alta_cuenta(c, cid, e["bcra"], e["moneda"], e["numero"], f"{e['banco_erp']} · {e['descripcion']}", "erp", e["erp_id"])
            m = c.execute("SELECT confirmado FROM mapeo WHERE cuenta=?", (cid,)).fetchone()
            if not m or not m[0]:
                c.execute("INSERT OR REPLACE INTO mapeo VALUES(?,?,?,?,?,?,?,?)",
                          (cid, e["idcuenta"], e["cod"], e["cuenta_desc"], e["erp_id"], 0, usuario, A.ahora()))
            n += 1
    return {"cuentas": n, "erp": ectas}


def importar_extracto_erp(cuenta: str, desde: str, hasta: str, usuario: str) -> dict:
    """Trae al módulo las líneas de extracto que Tesorería ya cargó en el ERP (ban_movexcel) para esa cuenta."""
    from .importar import grabar
    cta = A.filas("SELECT * FROM cuentas WHERE id=?", (cuenta,))
    if not cta or not cta[0]["erp_id"]:
        raise ValueError("La cuenta no está vinculada a una cuenta bancaria del ERP.")
    ib, ic = map(int, cta[0]["erp_id"].split("-"))
    with E.sesion() as s:
        lineas = E.extracto_erp(s, ib, ic, desde, hasta)
    movs = [{"uid": f"erp:{x['id_erp']}", "fecha": x["fecha"], "fecha_valor": x["fecha"], "importe": x["importe"], "descripcion": x["concepto"],
             "comprobante": "", "cuit": x["cuit"], "codigo": x["codigo"], "depositante": "", "tipo": "anteriores"} for x in lineas]
    if not movs:
        return {"filas": 0, "nuevas": 0, "duplicadas": 0, "saldos_dias": 0}
    return grabar(cuenta, movs, {}, "erp", f"ERP ban_movexcel {cta[0]['erp_id']} {desde}..{hasta}", "Extracto cargado en el ERP", usuario)


# ------------------------------------------------------------------ demo
TEXTOS_BANCO = {"Impuesto ley 25.413": ["IMPUESTO DEBITO - LEY 25413", "IMP. LEY 25413 S/DEB"], "Ingresos brutos": ["INGRESOS BRUTOS SIRCREB"],
                "IVA": ["IVA 21% S/COMISIONES"], "Comisiones y gastos": ["COMISION MANTENIMIENTO CUENTA", "COMISION TRANSFERENCIA"],
                "Intereses": ["INTERESES SALDO DEUDOR"]}


def _rng(*k):
    return random.Random(int(hashlib.sha1("|".join(map(str, k)).encode()).hexdigest()[:12], 16))


def generar_demo(usuario="sistema", dias=75) -> dict:
    hoy = dt.date.today()
    desde = hoy - dt.timedelta(days=dias)
    info = cuentas_desde_erp(usuario)
    ectas = [e for e in info["erp"] if e["bcra"] and e["idcuenta"] and "NO USAR" not in (e["cuenta_desc"] or "").upper()]
    from .conciliacion import reglas_activas, categoria
    reglas = reglas_activas()
    with E.sesion() as s:
        ini = E.saldos_libros(s, [e["idcuenta"] for e in ectas], desde - dt.timedelta(days=1))
        datos = {e["erp_id"]: E.movimientos_libros(s, e["idcuenta"], desde, hoy) for e in ectas}
    with A._lock, A.con() as c:
        c.execute("DELETE FROM movimientos WHERE origen='demo'")
        c.execute("DELETE FROM saldos WHERE origen='demo'")
        c.execute("DELETE FROM posicion WHERE origen='demo'")
    total, cuentas = 0, 0
    for e in ectas:
        # los asientos manuales (conciliaciones de fin de mes, reversos, ajustes) son sólo de libros: no pasan al banco
        libros = [m for m in datos[e["erp_id"]] if not m["manual"]]
        if len(libros) < 3:
            continue
        cid = id_cuenta(e["bcra"], e["moneda"], e["numero"])
        col = "usd" if e["moneda"] == "USD" else "ars"
        movs, n = [], 0

        def linea(f, imp, txt, comp="", tipo="anteriores", fv=None, cuit=""):
            nonlocal n
            n += 1
            movs.append({"uid": f"demo:{cid}:{n}", "fecha": f, "fecha_valor": fv or f, "importe": round(imp, 2), "descripcion": txt[:120],
                         "comprobante": comp, "cuit": cuit, "tipo": "dia" if f == hoy.isoformat() and tipo == "anteriores" else tipo})

        for m in libros:
            imp = m[col]
            if not imp:
                continue
            r = _rng(cid, m["clave"])
            d = dt.date.fromisoformat(m["fecha"])
            cheque = m["tipo_cbte"] == "OP" or "cheq" in m["concepto"].lower()
            if (hoy - d).days <= 6 and r.random() < (0.35 if cheque and imp < 0 else 0.12):
                continue  # queda sólo en libros: cheque no debitado / depósito en tránsito
            if r.random() < 0.015:
                continue
            corr = r.randint(1, 9) if cheque and imp < 0 else (0 if r.random() < 0.8 else 1)
            f = min(d + dt.timedelta(days=corr), hoy)
            cat = categoria(m["concepto"], reglas)
            txt = (r.choice(TEXTOS_BANCO.get(cat["categoria"], [m["concepto"].upper()])) if cat else
                   (f"CHEQUE {digitos(m['comprobante'])[-8:] or r.randint(10000000, 99999999)}" if cheque and imp < 0 else
                    ("TRANSF RECIBIDA " if imp > 0 else "TRANSF ENVIADA ") + (m["nombre"] or m["concepto"]).upper()))
            if cat and r.random() < 0.3 and abs(imp) > 1:
                partes = r.randint(2, 3)
                cortes = sorted(round(imp * r.uniform(0.2, 0.8), 2) for _ in range(partes - 1))
                vals = [cortes[0]] + [b - a for a, b in zip(cortes, cortes[1:])] + [round(imp - cortes[-1], 2)]
                for v in vals:
                    linea(f.isoformat(), v, txt)
            else:
                linea(f.isoformat(), imp, txt, m["comprobante"].split("-")[-1].lstrip("0") if m["comprobante"] else "", cuit=m["cuit"])
        # partidas sólo del banco en los últimos días (lo que el banco debitó y todavía no se registró)
        r = _rng(cid, "solo-banco", hoy)
        escala = max(abs(sum(m[col] for m in libros)) / max(len(libros), 1), 1000 if e["moneda"] == "ARS" else 10)
        for k in range(r.randint(2, 5)):
            f = hoy - dt.timedelta(days=r.randint(0, 6))
            cat = r.choice(list(TEXTOS_BANCO))
            imp = -round(escala * r.uniform(0.001, 0.02), 2) if cat != "Intereses" or r.random() < 0.7 else round(escala * 0.003, 2)
            linea(f.isoformat(), imp, r.choice(TEXTOS_BANCO[cat]))
        if r.random() < 0.6:
            linea((hoy - dt.timedelta(days=r.randint(1, 4))).isoformat(), round(escala * r.uniform(0.05, 0.4), 2),
                  "TRANSF RECIBIDA CUIT 30" + str(r.randint(10000000, 99999999)) + "9 SIN IDENTIFICAR")
        # diferidos: cheques depositados que se acreditan en 24/48 h
        dif = []
        for k in range(r.randint(1, 3)):
            fv = hoy + dt.timedelta(days=r.choice([1, 2]))
            v = round(escala * r.uniform(0.1, 0.6), 2)
            dif.append((fv, v))
            linea(hoy.isoformat(), v, f"DEPOSITO CHEQUE 48HS N.{r.randint(10000000, 99999999)}", tipo="diferidos", fv=fv.isoformat())
        # saldos diarios: saldo inicial = libros al comienzo
        s0 = ini.get(e["idcuenta"], {}).get(e["moneda"], 0.0)
        por_dia = {}
        for m in movs:
            if m["tipo"] != "diferidos":
                por_dia.setdefault(m["fecha"], [0.0, 0.0])
                por_dia[m["fecha"]][0 if m["importe"] < 0 else 1] += m["importe"]
        acc, saldos, prev = s0, [], s0
        dd = desde
        while dd <= hoy:
            f = dd.isoformat()
            deb, cre = por_dia.get(f, [0.0, 0.0])
            prev = acc
            acc += deb + cre
            if dd.weekday() < 5 or f in por_dia:
                saldos.append((cid, f, "demo", round(acc, 2), round(-deb, 2), round(cre, 2), A.ahora()))
            dd += dt.timedelta(days=1)
        p24 = acc + sum(v for fv, v in dif if fv <= hoy + dt.timedelta(days=1))
        p48 = acc + sum(v for fv, v in dif)
        with A._lock, A.con() as c:
            c.executemany("INSERT OR REPLACE INTO movimientos(uid, cuenta, fecha, fecha_valor, importe, tipo, descripcion, desc_banco, cod_ib, "
                          "cod_banco, cuit, depositante, comprobante, cbu, origen, lote, alta) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          [(m["uid"], cid, m["fecha"], m["fecha_valor"], m["importe"], m["tipo"], m["descripcion"], "", "", "", m["cuit"], "",
                            m["comprobante"], "", "demo", None, A.ahora()) for m in movs])
            c.executemany("INSERT OR REPLACE INTO saldos VALUES(?,?,?,?,?,?,?)", saldos)
            c.execute("INSERT OR REPLACE INTO posicion VALUES(?,?,?,?,?,?,?,?,?)",
                      (cid, "demo", round(acc, 2), round(prev, 2), round(acc, 2), round(p24, 2), round(p48, 2), hoy.isoformat(), A.ahora()))
        total += len(movs); cuentas += 1
    A.poner_config(demo_generado=A.ahora())
    return {"cuentas": cuentas, "movimientos": total, "desde": desde.isoformat(), "hasta": hoy.isoformat()}


def generar_demo_sin_erp() -> dict:
    """Sin acceso a la base: tres cuentas sintéticas sólo para ver la posición (la conciliación necesita el ERP)."""
    hoy = dt.date.today()
    ctas = [("007", "ARS", "0003030", "Galicia · DEMO", 85e6), ("011", "ARS", "1119480", "Nación · DEMO", 22e6), ("007", "USD", "97500378", "Galicia U$S · DEMO", 4.8e5)]
    with A._lock, A.con() as c:
        c.execute("DELETE FROM movimientos WHERE origen='demo'"); c.execute("DELETE FROM saldos WHERE origen='demo'"); c.execute("DELETE FROM posicion WHERE origen='demo'")
        for banco, mon, nro, nom, base in ctas:
            cid = id_cuenta(banco, mon, nro)
            alta_cuenta(c, cid, banco, mon, nro, nom, "demo")
            r, acc, n = _rng(cid), base, 0
            for k in range(60, -1, -1):
                d = hoy - dt.timedelta(days=k)
                if d.weekday() >= 5:
                    continue
                deb, cre = 0.0, 0.0
                for j in range(r.randint(2, 6)):
                    v = round(base * r.uniform(-0.08, 0.08), 2)
                    n += 1
                    c.execute("INSERT INTO movimientos(uid, cuenta, fecha, fecha_valor, importe, tipo, descripcion, origen, alta) VALUES(?,?,?,?,?,?,?,?,?)",
                              (f"demo:{cid}:{n}", cid, d.isoformat(), d.isoformat(), v, "dia" if k == 0 else "anteriores",
                               "TRANSF RECIBIDA" if v > 0 else "TRANSF ENVIADA", "demo", A.ahora()))
                    deb, cre = (deb + v, cre) if v < 0 else (deb, cre + v)
                acc += deb + cre
                c.execute("INSERT OR REPLACE INTO saldos VALUES(?,?,?,?,?,?,?)", (cid, d.isoformat(), "demo", round(acc, 2), -deb, cre, A.ahora()))
            c.execute("INSERT OR REPLACE INTO posicion VALUES(?,?,?,?,?,?,?,?,?)", (cid, "demo", acc, acc, acc, acc * 1.01, acc * 1.02, hoy.isoformat(), A.ahora()))
    A.poner_config(demo_generado=A.ahora())
    return {"cuentas": len(ctas), "sin_erp": True}
