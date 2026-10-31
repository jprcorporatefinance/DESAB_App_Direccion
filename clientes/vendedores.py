"""
Cotizador del vendedor: cartera de cada vendedor y accesos individuales (sólo lectura sobre la réplica).

  lista(ej)                     vendedores activos con ventas agro de 12 meses y cantidad de clientes
  cartera(ej, vid, meses)       clientes del vendedor (asignados en el maestro o facturados por él en 24 meses)
                                con ventas, costo, cuenta corriente, cheques rechazados y última compra
  clientes_de(ej, vid)          conjunto de clientes del vendedor, para controlar el acceso
  mercado(ej)                   tipo de cambio de la última factura en USD, pizarra de granos y curva de futuros de A3
                                (el canje se valúa al futuro del mes de entrega, regla del instructivo del 22/10/2026)

Los accesos de los vendedores (usuario = número de vendedor, clave propia) se guardan en el SQLite
de la app con PBKDF2; la clave en claro sólo se muestra una vez, al generarla.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import secrets
import urllib.parse
import urllib.request

from .analisis import COS, RUBRO_COMB, VTA, WV, _f, _rows

# A3 Mercados (ex Matba Rofex): ajustes diarios públicos, misma fuente y símbolos que el módulo Granos de la plataforma
A3_URL = "https://apicem.matbarofex.com.ar/api/v2/closing-prices"
A3_PRODUCTO = {"Soja": "SOJ.ROS", "Maíz": "MAI.ROS", "Trigo": "TRI.ROS", "Girasol": "GIR.ROS", "Sorgo": "SOR.ROS"}
MESES = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]


def _vid(v):
    v = int(v)
    if v <= 0:
        raise ValueError("vendedor inválido")
    return v


def lista(ej, meses=12):
    filas = _rows(ej, f"""
        SELECT v.IdVendedor id, v.Descripcion nombre, v.IdStatus st, v.idregion reg, v.es_cmb cmb,
               IFNULL(x.vta,0) vta, IFNULL(x.ncli,0) ncli_fact,
               (SELECT COUNT(*) FROM clientes cl WHERE cl.IdVendedor=v.IdVendedor) ncli
        FROM vendedores v
        LEFT JOIN (SELECT c.IdVendedor id, SUM({VTA}) vta, COUNT(DISTINCT c.IdCliente) ncli
                   FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
                   WHERE {WV} AND i.Rubro<>{RUBRO_COMB} AND c.Fecha>=DATE_SUB(CURDATE(),INTERVAL {int(meses)} MONTH)
                   GROUP BY c.IdVendedor) x ON x.id=v.IdVendedor
        WHERE v.IdStatus<>0""", 2000)
    out = [{"id": int(_f(r["id"])), "nombre": (r["nombre"] or "").strip(), "region": int(_f(r["reg"])),
            "combustibles": bool(_f(r["cmb"])), "vta12": _f(r["vta"]), "clientes": int(_f(r["ncli"])),
            "clientes_fact": int(_f(r["ncli_fact"]))} for r in filas]
    out = [o for o in out if o["vta12"] > 0 or o["clientes"] > 0]
    out.sort(key=lambda o: -o["vta12"])
    return {"meses": meses, "vendedores": out}


def _ids_sql(vid):
    return f"""SELECT IdCliente FROM clientes WHERE IdVendedor={vid}
               UNION SELECT DISTINCT IdCliente FROM cbtes WHERE IdVendedor={vid} AND IDStatus<>0 AND TipoCbte='FC'
                     AND Fecha>=DATE_SUB(CURDATE(),INTERVAL 24 MONTH)"""


def clientes_de(ej, vid):
    vid = _vid(vid)
    return {int(_f(r["IdCliente"])) for r in _rows(ej, _ids_sql(vid), 20000)}


def cartera(ej, vid, meses=12, cliente=None):
    """Un renglón por cliente del vendedor. La calificación se arma en el navegador con la misma regla que la
    lista de la cartera de la app de análisis (rentabilidad, puntualidad, vencido, continuidad, antigüedad, cheques).
    Con «cliente» devuelve sólo ese cliente (vid = 0: cualquiera, para administración)."""
    vid = int(vid)
    m = int(meses)
    ids = f"SELECT {int(cliente)} id" if cliente is not None else f"SELECT IdCliente id FROM ({_ids_sql(_vid(vid))}) t"
    filas = _rows(ej, f"""
        SELECT k.id, cl.Razon_Social nombre, cl.Nro_CUIT cuit, cl.IdVendedor asignado, cl.Credito_Total lim,
               cl.Categ_Crediticia cat, DATE_FORMAT(cl.Fecha_Alta,'%Y-%m-%d') alta, cl.IdStatus st,
               v.nfc, v.meses, v.vta, v.cos, DATE_FORMAT(v.ult,'%Y-%m-%d') ult, v.vta_prev, v.nfc24,
               v.vta_vend,
               cc.saldo, cc.novenc, cc.plazo, ch.tot ch_tot, ch.rech ch_rech
        FROM ({ids}) k
        LEFT JOIN clientes cl ON cl.IdCliente=k.id
        LEFT JOIN (SELECT c.IdCliente id,
                   COUNT(DISTINCT CASE WHEN c.Fecha>=DATE_SUB(CURDATE(),INTERVAL {m} MONTH) THEN c.IdTransaccion END) nfc,
                   COUNT(DISTINCT CASE WHEN c.Fecha>=DATE_SUB(CURDATE(),INTERVAL {m} MONTH) THEN DATE_FORMAT(c.Fecha,'%Y-%m') END) meses,
                   SUM(CASE WHEN c.Fecha>=DATE_SUB(CURDATE(),INTERVAL {m} MONTH) THEN {VTA} ELSE 0 END) vta,
                   SUM(CASE WHEN c.Fecha>=DATE_SUB(CURDATE(),INTERVAL {m} MONTH) THEN {COS} ELSE 0 END) cos,
                   SUM(CASE WHEN c.Fecha<DATE_SUB(CURDATE(),INTERVAL {m} MONTH) THEN {VTA} ELSE 0 END) vta_prev,
                   SUM(CASE WHEN c.Fecha>=DATE_SUB(CURDATE(),INTERVAL {m} MONTH) AND c.IdVendedor={vid} THEN {VTA} ELSE 0 END) vta_vend,
                   COUNT(DISTINCT c.IdTransaccion) nfc24, MAX(c.Fecha) ult
                   FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
                   WHERE {WV} AND i.Rubro<>{RUBRO_COMB} AND c.Fecha>=DATE_SUB(CURDATE(),INTERVAL {2 * m} MONTH)
                     AND c.IdCliente IN ({ids})
                   GROUP BY c.IdCliente) v ON v.id=k.id
        LEFT JOIN (SELECT IdCliente, SUM(ImporteM2) saldo,
                   SUM(CASE WHEN ImporteM2>0 AND Fecha_Vence>=CURDATE() THEN ImporteM2 ELSE 0 END) novenc,
                   SUM(CASE WHEN TipoCbte='FC' AND Fecha>=DATE_SUB(CURDATE(),INTERVAL {m} MONTH) THEN ImporteM2*GREATEST(DATEDIFF(Fecha_Vence,Fecha),0) END)
                     /NULLIF(SUM(CASE WHEN TipoCbte='FC' AND Fecha>=DATE_SUB(CURDATE(),INTERVAL {m} MONTH) THEN ImporteM2 END),0) plazo
                   FROM ctacte WHERE IdStatus<>0 AND IdCliente IN ({ids}) GROUP BY IdCliente) cc ON cc.IdCliente=k.id
        LEFT JOIN (SELECT IdCliente, SUM(ImporteM2) tot, SUM(CASE WHEN Fecha_Rechazo>'1990-01-01' THEN ImporteM2 ELSE 0 END) rech
                   FROM valores WHERE IdCliente IN ({ids}) AND Fecha_Alta>=DATE_SUB(CURDATE(),INTERVAL 36 MONTH)
                   GROUP BY IdCliente) ch ON ch.IdCliente=k.id""", 20000)
    out = []
    for r in filas:
        if r["id"] is None:
            continue
        out.append({"id": int(_f(r["id"])), "nombre": (r["nombre"] or "").strip(), "cuit": str(int(_f(r["cuit"]))) if _f(r["cuit"]) else str(r["cuit"] or ""),
                    "asignado": int(_f(r["asignado"])) == vid, "vendedor": int(_f(r["asignado"])), "lim": _f(r["lim"]), "cat": r["cat"], "alta": r["alta"],
                    "activo": int(_f(r["st"])) != 0, "nfc": _f(r["nfc"]), "meses": _f(r["meses"]), "vta": _f(r["vta"]),
                    "cos": _f(r["cos"]), "ult": r["ult"], "vta_prev": _f(r["vta_prev"]), "nfc24": _f(r["nfc24"]),
                    "vta_vend": _f(r["vta_vend"]), "saldo": _f(r["saldo"]), "novenc": _f(r["novenc"]), "plazo": _f(r["plazo"]),
                    "ch_tot": _f(r["ch_tot"]), "ch_rech": _f(r["ch_rech"])})
    out.sort(key=lambda o: -o["vta"])
    return {"vendedor": vid, "meses": m, "clientes": out}


def mercado(ej):
    try:                                         # base y A3 fallan por separado: sin VPN igual llegan los futuros
        tc = _rows(ej, """SELECT CotizacionM2 tc, DATE_FORMAT(Fecha,'%Y-%m-%d') f FROM cbtes
                          WHERE IDStatus<>0 AND IdMoneda=2 AND TipoCbte='FC' AND CotizacionM2>0
                          ORDER BY Fecha DESC, IdTransaccion DESC LIMIT 1""", 1)
        piz = _rows(ej, """SELECT b.Grano grano, DATE_FORMAT(b.FechaOperacion,'%Y-%m-%d') f, b.PrecioDolar usd FROM bcr_pizarra b
                           JOIN (SELECT IdGrano, MAX(FechaOperacion) mf FROM bcr_pizarra WHERE PrecioDolar>0 GROUP BY IdGrano) m
                             ON m.IdGrano=b.IdGrano AND m.mf=b.FechaOperacion WHERE b.PrecioDolar>0""", 20)
    except Exception:
        tc, piz = [], []
    try:
        fut = futuros_a3()
    except Exception as e:                       # sin A3 el cotizador sigue con la pizarra y lo avisa
        fut = {"fecha": None, "curvas": {}, "error": str(e)[:200]}
    return {"tc": _f(tc[0]["tc"]) if tc else None, "tc_fecha": tc[0]["f"] if tc else None,
            "pizarra": [{"grano": (r["grano"] or "").strip(), "f": r["f"], "usd": _f(r["usd"])} for r in piz], "futuros": fut}


def futuros_a3(dias=7):
    """Curva de futuros en USD/t (Rosario) de la última rueda de los últimos `dias`: {grano: [{simbolo, ym, ajuste, ia}]}.
    El disponible (DIS) va con ym = None; se excluyen los contratos en pesos (.P/)."""
    hoy = dt.date.today()
    q = {"segment": "Agropecuario", "type": "FUT", "excludeEmptyVol": "false", "from": (hoy - dt.timedelta(days=dias)).isoformat(),
         "to": hoy.isoformat(), "page": 1, "pageSize": 5000}
    req = urllib.request.Request(A3_URL + "?" + urllib.parse.urlencode(q), headers={"Accept": "application/json", "User-Agent": "DESAB-cotizador/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        filas = json.loads(r.read().decode("utf-8")).get("data") or []
    filas = [x for x in filas if (x.get("settlement") or 0) > 0 and x.get("symbol")]
    if not filas:
        return {"fecha": None, "curvas": {}}
    fecha = max(str(x.get("dateTime"))[:10] for x in filas)
    curvas = {}
    for g, p in A3_PRODUCTO.items():
        c = []
        for x in filas:
            s = x["symbol"]
            if str(x.get("dateTime"))[:10] != fecha or not s.startswith(p + "/"):
                continue
            m = re.search(r"/([A-Z]{3})(\d{2})$", s)
            ym = None if "/DIS" in s or not m or m.group(1) not in MESES else f"20{m.group(2)}-{MESES.index(m.group(1)) + 1:02d}"
            c.append({"simbolo": s, "ym": ym, "ajuste": _f(x["settlement"]), "ia": _f(x.get("openInterest") or 0)})
        if c:
            curvas[g] = sorted(c, key=lambda f: f["ym"] or "0000")
    return {"fecha": fecha, "curvas": curvas}


# ------------------------------------------------------------------ claves de acceso de cada vendedor
def hash_clave(clave, sal=None):
    sal = sal or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", clave.encode(), bytes.fromhex(sal), 200_000).hex()
    return sal, h


def verificar(clave, sal, h):
    return secrets.compare_digest(hash_clave(clave, sal)[1], h)


PALABRAS = ("soja maiz trigo sorgo girasol cebada avena colza alfalfa centeno lluvia surco campo siembra cosecha "
            "silo tolva rastra disco arado lote pampa monte rocio helada brote espiga grano semilla trilla").split()


def nueva_clave():
    return "-".join(secrets.choice(PALABRAS) for _ in range(3)) + "-" + f"{secrets.randbelow(10000):04d}"
