"""Flujo de bancos día por día · capa de composición de lo REAL (27/11/2026, pedido de JPR). Todo en USD.

Cuatro funciones para abrir las barras reales del Tablero (`#/vivo-flujo`, backend `pentagono/flujo_bancos.py`):

  endosos(desde, hasta)            cheques y cupones de terceros endosados a proveedores (no pasan por el banco), día por día:
                                   total del día = mayor de la cartera (directo_real3, cuentas 1.1.01.01.002, familias PRO y GP,
                                   neto) y el detalle cheque por cheque desde Clarion (valores → orden de pago), con el cliente que
                                   lo entregó, el librador, el proveedor que lo recibió y el vencimiento; «resto» = total − detalle.
  cobranzas_totales(desde, hasta)  por mes: cobranzas = transferencias al banco + caja + cheques y cupones recibidos; destino de los
                                   valores (depositados, endosados, quedan en cartera); pagos a proveedores por medio.
  composicion(desde, hasta, sub)   una barra real abierta por cliente o proveedor: monto, %, plan o condición y comprobantes; el
                                   total cierra exacto con directo_real3 para ese día o rango.
  cartera_hoy()                    cheques en cartera hoy (Clarion, valores en estado 1) para endosar, depositar o descontar.

Criterios (medidos en la base el 27/11/2026):
  * directo_real3 reparte cada renglón de una cuenta propia entre las otras cuentas del asiento en proporción a su importe. En una
    orden de pago con retenciones, parte del cheque endosado (o de la transferencia) queda en la familia FIS; en las cobranzas «sin
    especificar» (RCV) la transferencia del cliente queda 1/3 en CLI y 2/3 en VALT (el renglón de «valores transferencias» entra y
    sale en el mismo asiento). Por eso las cobranzas por transferencia son CLI + VALT en los bancos, como en el flujo de bancos.
  * valores.ImporteM2 (columna usd de directo_valores) está en cero o a otro cambio en la mayoría de los cheques en pesos: el USD
    de un cheque se calcula aquí con el cambio de su propio asiento (USD ÷ pesos de los renglones de la cartera).
  * Los rechazos de cheques NO están cargados como tales (valores.Fecha_Rechazo vacío): la probabilidad de acreditación de un
    cheque en cartera es el parámetro de Tesorería prob_cheques (supuesto, 0,98 por defecto).
"""
from __future__ import annotations

import datetime as dt
import json
import re
import threading
import time
from collections import defaultdict

_lock = threading.Lock()
_cache: dict = {}
TTL = 3600                      # lo que se lee de Clarion vale una hora en memoria (los meses cerrados, un día)
CORTEVA = ("1", "37", "7678")   # financiamiento/medir.py

GRUPO_SQL = {"banco": "(p.CodCuenta LIKE '1.1.01.02.001%' OR p.CodCuenta LIKE '1.1.01.02.002%')",
             "cartera": "p.CodCuenta LIKE '1.1.01.01.002%'",
             "caja": "p.CodCuenta LIKE '1.1.01.01.001%'"}
GRUPO_LOCAL = {"banco": "(cod LIKE '1.1.01.02.001%' OR cod LIKE '1.1.01.02.002%')",
               "cartera": "cod LIKE '1.1.01.01.002%'",
               "cartera_chq": "(cod LIKE '1.1.01.01.002%' AND cod NOT LIKE '1.1.01.01.002.003%' AND cod NOT LIKE '1.1.01.01.002.004%')",
               "cartera_tar": "cod LIKE '1.1.01.01.002.003%'",
               "caja": "cod LIKE '1.1.01.01.001%'",
               "propias": "cod LIKE '1.1.01.0%'"}
GRUPO_CLARION = {"banco": "banco", "cartera": "cartera", "cartera_chq": "cartera", "cartera_tar": "cartera", "caja": "caja"}

# subcategoría → (grupo de cuentas, familias de directo_real3, nombre, filtro de contraparte)
SUBS = {
    "cob_trf": ("banco", ("CLI", "VTA", "VALT"), "Cobranzas: transferencias y depósitos de clientes", None),
    "cob_chq": ("banco", ("VALC",), "Cobranzas: cheques de terceros depositados", None),
    "cob_tar": ("banco", ("VALR",), "Cobranzas: cupones de tarjeta acreditados", None),
    "cob_gra": ("banco", ("GC", "CER"), "Cobranzas: granos (corredores, exportadores, certificados)", None),
    "cob_rec_chq": ("cartera_chq", ("CLI",), "Cheques de clientes recibidos en cartera", None),
    "cob_rec_tar": ("cartera_tar", ("CLI",), "Cupones de tarjeta recibidos en cartera", None),
    "cob_efe": ("caja", ("CLI",), "Cobranzas en efectivo (caja)", None),
    "prov_trf": ("banco", ("PRO",), "Proveedores: transferencias (incluye Corteva)", None),
    "prov_corteva": ("banco", ("PRO",), "Proveedores: Corteva por banco", CORTEVA),
    "prov_chp": ("banco", ("CPR",), "Proveedores: cheques propios debitados", None),
    "prov_gra": ("banco", ("GP",), "Productores de granos", None),
    "prov_end": ("cartera", ("PRO", "GP"), "Proveedores: cheques y cupones de terceros endosados", None),
    "prov_efe": ("caja", ("PRO",), "Proveedores: efectivo (caja)", None),
}

# ------------------------------------------------------------------ SQL (réplica del reparto de directo_real, por asiento)
FAM_CASE = """CASE WHEN p.CodCuenta LIKE '1.1.01.01.002.004%' THEN 'VALT'
              WHEN p.CodCuenta LIKE '1.1.01.01.002.003%' THEN 'VALR'
              WHEN p.CodCuenta LIKE '1.1.01.01.002%' THEN 'VALC'
              WHEN (p.CodCuenta LIKE '1.1.01.01.001%' OR p.CodCuenta LIKE '1.1.01.01.007%' OR p.CodCuenta LIKE '1.1.01.02.001%' OR p.CodCuenta LIKE '1.1.01.02.002%' OR p.CodCuenta LIKE '1.1.01.03%') THEN 'INT'
              WHEN p.CodCuenta LIKE '1.1.01.01.003%' THEN 'CER'
              WHEN p.CodCuenta LIKE '1.1.03.01.001.002%' OR p.CodCuenta LIKE '1.1.03.01.001.003%' OR p.CodCuenta LIKE '1.1.03.01.001.007%' THEN 'GC'
              WHEN p.CodCuenta LIKE '1.1.03.01%' THEN 'CLI'
              WHEN p.CodCuenta LIKE '2.1.01.01.004.005%' THEN 'CPR'
              WHEN p.CodCuenta LIKE '2.1.01.01.001.003%' OR p.CodCuenta LIKE '2.1.01.01.001.006%' OR p.CodCuenta LIKE '2.1.01.01.004.002%' THEN 'GP'
              WHEN p.CodCuenta LIKE '2.1.01.01%' THEN 'PRO'
              WHEN p.CodCuenta LIKE '2.1.01.02%' THEN 'FIS'
              WHEN p.CodCuenta LIKE '2.1.01.03%' THEN 'SUE'
              WHEN p.CodCuenta LIKE '2.1.01.04%' OR p.CodCuenta LIKE '2.2.01%' THEN 'FIN'
              WHEN p.CodCuenta LIKE '1.1.01.02.003%' OR p.CodCuenta LIKE '1.1.01.02.004%' OR p.CodCuenta LIKE '1.1.02%' OR p.CodCuenta LIKE '1.1.03.03.008%' THEN 'INV'
              WHEN p.CodCuenta LIKE '5.%' THEN 'GAS'
              WHEN p.CodCuenta LIKE '4.%' THEN 'VTA'
              ELSE 'OTR' END"""

TER_CASE = """CASE WHEN COALESCE(c.IdCliente,0)>0 THEN CONCAT('C',c.IdCliente)
              WHEN a.IdCliente>0 THEN CONCAT('C',a.IdCliente)
              WHEN COALESCE(vv.IdCliente,0)>0 THEN CONCAT('C',vv.IdCliente)
              WHEN COALESCE(c.IdProveedor,0)>0 THEN CONCAT('P',c.IdProveedor)
              WHEN a.IdProveedor>0 THEN CONCAT('P',a.IdProveedor)
              WHEN a.IdProductor>0 THEN CONCAT('P',a.IdProductor)
              WHEN a.IdCorredor>0 THEN CONCAT('K',a.IdCorredor)
              WHEN a.IdExportador>0 THEN CONCAT('E',a.IdExportador)
              WHEN m.Tipo_Movim IS NOT NULL THEN CONCAT('M',m.Tipo_Movim)
              WHEN a.Concepto LIKE '%ECHEQ-%' THEN CONCAT('Q', LEFT(TRIM(SUBSTRING_INDEX(a.Concepto,'ECHEQ-',-1)),20))
              ELSE CONCAT('T', LEFT(SUBSTRING_INDEX(a.Concepto,' - ',1),40)) END"""

SQL_ALLOC = """
WITH cbl AS (
  SELECT i.IdAsiento ida, DATE_FORMAT(i.Fecha,'%Y-%m-%d') f, p.CodCuenta cod, (i.Debe-i.Haber) n, (i.ImporteM2DB-i.ImporteM2CR) nu,
         ABS(i.Debe-i.Haber) w
  FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
  WHERE a.IdStatus IN (2,4) AND a.Tipo<>'0' AND i.Fecha>='{desde}' AND i.Fecha<='{hasta}' AND {grupo}),
ids AS (SELECT DISTINCT ida FROM cbl),
ot0 AS (SELECT i.IdAsiento ida, p.CodCuenta cta, {fam} fam, ABS(i.Debe-i.Haber) w
        FROM asientos_items i JOIN ids ON ids.ida=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta),
ot AS (SELECT ida, fam, CASE WHEN fam IN ('CLI','PRO','CPR','GP','GC') THEN '' ELSE cta END cta, SUM(w) w FROM ot0 GROUP BY 1,2,3),
tot AS (SELECT ida, SUM(w) tw FROM ot GROUP BY ida),
al AS (
  SELECT cbl.f, cbl.ida, cbl.cod, ot.fam,
         SUM(cbl.n * (ot.w - CASE WHEN (ot.fam='INT' OR ot.fam LIKE 'VAL%%') AND ot.cta=cbl.cod THEN cbl.w ELSE 0 END) / (tot.tw - cbl.w)) ars,
         SUM(cbl.nu * (ot.w - CASE WHEN (ot.fam='INT' OR ot.fam LIKE 'VAL%%') AND ot.cta=cbl.cod THEN cbl.w ELSE 0 END) / (tot.tw - cbl.w)) usd
  FROM cbl JOIN ot ON ot.ida=cbl.ida JOIN tot ON tot.ida=cbl.ida
  WHERE tot.tw - cbl.w > 0 AND (ot.w - CASE WHEN (ot.fam='INT' OR ot.fam LIKE 'VAL%%') AND ot.cta=cbl.cod THEN cbl.w ELSE 0 END) > 0
  GROUP BY cbl.f, cbl.ida, cbl.cod, ot.fam)
SELECT al.f, al.ida, al.cod, al.fam, ROUND(al.ars,2) ars, ROUND(al.usd,2) usd, a.Tipo_Cbte tc, a.Letra_Cbte le, a.Suc_Cbte su,
       a.NroCbte nro, a.IdTransaccion tr, LEFT(a.Concepto,90) con, {ter} ter, LEFT(m.Concepto,90) mbc
FROM al JOIN asientos a ON a.Id=al.ida
LEFT JOIN caja c ON c.IdTransaccion=a.IdTransaccion AND a.IdTransaccion>0 AND a.Tipo_Cbte<>'MB'
LEFT JOIN (SELECT IdTransaccion, MAX(Tipo_Movim) Tipo_Movim, MAX(Concepto) Concepto, MAX(IdTrans_valor) IdTrans_valor, MAX(IdItem) IdItem
           FROM ban_ctas_mov WHERE Fecha>=DATE_SUB('{desde}', INTERVAL 40 DAY) AND Fecha<=DATE_ADD('{hasta}', INTERVAL 40 DAY)
           GROUP BY IdTransaccion) m ON m.IdTransaccion=a.IdTransaccion AND a.IdTransaccion>0
LEFT JOIN valores vv ON vv.IdTransaccion=m.IdTrans_valor AND vv.IdItem=m.IdItem AND m.IdTrans_valor>0
WHERE ABS(al.usd)>=0.005 OR ABS(al.ars)>=0.005
"""

SQL_VALORES_SALIDA = """
SELECT DATE_FORMAT(c.Fecha,'%Y-%m-%d') f, c.IdTransaccion tr, v.IdFormaDePago fp, CAST(v.NroValor AS CHAR) nro, v.Echeq echeq,
       v.IdCliente cli, TRIM(v.Ch_Titular) lib, DATE_FORMAT(v.Fecha_Vence,'%Y-%m-%d') vence, ROUND(v.Importe,2) ars, v.IdMoneda mon,
       ROUND(COALESCE(v.ImporteM2,0),2) m2,
       COALESCE((SELECT MAX(o.IdProveedor) FROM op_valores o WHERE o.idtransaccion=v.IdTransaccion_OP),0) prv
FROM valores v JOIN caja c ON c.IdTransaccion=v.IdTransaccion_OP
WHERE v.IdTransaccion_OP>0 AND v.IdFormaDePago IN ('CH3','TAR') AND v.IdStatus<>0 AND c.Fecha BETWEEN '{desde}' AND '{hasta}'
"""

SQL_APLICA = """
SELECT a.IdTrans_Origen tr, a.TipoCbte t, a.TipoCbte_D td, a.LetraCbte_D ld, a.NroCbte_D nd, a.IdTrans_Destino dst,
       DATE_FORMAT(COALESCE(f.Fecha, cb.Fecha),'%Y-%m-%d') fe, DATE_FORMAT(COALESCE(f.Fecha_Vence, cb.FecVenc),'%Y-%m-%d') fv,
       ROUND(CASE WHEN COALESCE(f.IdMoneda, cb.IdMoneda)=2 THEN a.Importe ELSE a.Importe/NULLIF(a.CotizacionM2,0) END,2) usd,
       co.IdCondCpra cc, TRIM(cc.Descripcion) ccd, cb.IdCondVta cv, TRIM(cv.Descripcion) cvd
FROM cbtes_aplica_val a
LEFT JOIN ctacte_prov f ON f.idtransaccion=a.IdTrans_Destino AND f.NroRenglon=1 AND a.TipoCbte='OP'
LEFT JOIN compras co ON co.idtransaccion=a.IdTrans_Destino AND a.TipoCbte='OP'
LEFT JOIN cond_cpra cc ON cc.IdCondCpra=co.IdCondCpra
LEFT JOIN cbtes cb ON cb.IdTransaccion=a.IdTrans_Destino AND a.TipoCbte<>'OP'
LEFT JOIN cond_vta cv ON cv.IdCondVta=cb.IdCondVta
WHERE a.IdStatus<>0 AND a.IdTrans_Origen IN ({trs})
"""


# ------------------------------------------------------------------ utilidades
def _d(s) -> dt.date:
    return s if isinstance(s, dt.date) else dt.date.fromisoformat(str(s)[:10])


def _rango(desde, hasta=None) -> tuple[str, str]:
    """Acepta día (AAAA-MM-DD) o mes (AAAA-MM); hasta opcional."""
    def ini(x):
        x = str(x)
        return x + "-01" if len(x) == 7 else x[:10]

    def fin(x):
        x = str(x)
        if len(x) == 7:
            a, m = int(x[:4]), int(x[5:7])
            return (dt.date(a + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)).isoformat()
        return x[:10]
    return ini(desde), fin(hasta if hasta else desde)


def _memo(clave, fn, ttl=TTL):
    with _lock:
        c = _cache.get(clave)
        if c and time.time() - c[0] < c[2]:
            return c[1]
    v = fn()
    with _lock:
        _cache[clave] = (time.time(), v, ttl)
    return v


def _ttl(hasta: str) -> int:
    return 86400 if _d(hasta) < dt.date.today() - dt.timedelta(days=12) else TTL


def _local(sql, args=()):
    from tesoreria import servicio as S
    return S.q(sql, args)


def _nombres() -> dict:
    def leer():
        from tesoreria import directo as D
        return D._tabla("nombres") or {}
    return _memo("nombres", leer, 6 * TTL)


def _nombre(key: str | None) -> str:
    if not key:
        return "Sin contraparte identificada"
    N = _nombres()
    t, i = key[0], key[1:]
    tabla = {"C": "clientes", "P": "proveedores", "K": "corredores", "E": "exportadores", "M": "tipos_mov"}.get(t)
    nom = (N.get(tabla) or {}).get(i) if tabla else None
    if not nom and t == "P" and (N.get("clientes") or {}).get(i):      # productores de granos: IdProductor = IdCliente
        nom = f"{N['clientes'][i]} (productor)"
    pref = {"C": "Cliente", "P": "Proveedor", "K": "Corredor", "E": "Exportador", "M": "Movimiento bancario", "X": ""}.get(t, "")
    if t == "X":
        return i
    return nom or f"{pref} {i}".strip()


def _sesion():
    import db
    return db.Sesion()


def _alloc(desde: str, hasta: str, grupo: str) -> list[dict]:
    """Renglones de las cuentas propias del grupo, por asiento y familia de la contrapartida (mismo reparto que directo_real3),
    con el comprobante, el tercero y el concepto del movimiento bancario. Una consulta agregada por rango, en memoria."""
    def leer():
        sql = SQL_ALLOC.format(desde=desde, hasta=hasta, grupo=GRUPO_SQL[grupo], fam=FAM_CASE, ter=TER_CASE).replace("%%", "%")
        with _sesion() as s:
            return s.filas(sql)
    return _memo(("alloc", desde, hasta, grupo), leer, _ttl(hasta))


def _valores_salida(desde: str, hasta: str) -> list[dict]:
    def leer():
        with _sesion() as s:
            return s.filas(SQL_VALORES_SALIDA.format(desde=desde, hasta=hasta))
    return _memo(("vsal", desde, hasta), leer, _ttl(hasta))


def _aplicaciones(trs) -> dict:
    """{transacción de la OP o del recibo: [facturas que cancela]} (cbtes_aplica_val). En memoria por transacción."""
    trs = sorted({int(t) for t in trs if t and int(t) > 0})
    with _lock:
        memo = _cache.setdefault("aplica", {})
        faltan = [t for t in trs if t not in memo]
    if faltan:
        out = defaultdict(list)
        with _sesion() as s:
            for i in range(0, len(faltan), 800):
                for x in s.filas(SQL_APLICA.format(trs=",".join(map(str, faltan[i:i + 800])))):
                    out[int(x["tr"])].append(x)
        with _lock:
            for t in faltan:
                memo[t] = out.get(t, [])
    with _lock:
        return {t: memo.get(t, []) for t in trs}


def _cheques_diferidos(trs) -> dict:
    """{transacción del «Proceso Diferidos»: [cheques propios que se debitaron]} (ban_ctas_mov.Proc_Diferidos)."""
    trs = sorted({t for t in trs if t > 0})
    if not trs:
        return {}

    def leer():
        out = defaultdict(list)
        with _sesion() as s:
            for i in range(0, len(trs), 500):
                for x in s.filas("SELECT m.Proc_Diferidos pd, CAST(m.NroCheque_Emitido AS CHAR) nro, ROUND(m.Importe,2) ars, "
                                 "DATE_FORMAT(m.Fecha,'%Y-%m-%d') emi, DATE_FORMAT(m.Fecha_Acred,'%Y-%m-%d') vence, m.IdTransacion_OP op, "
                                 "COALESCE(NULLIF(m.IdProveedor,0), (SELECT MAX(o.IdProveedor) FROM op_valores o WHERE o.idtransaccion=m.IdTransacion_OP "
                                 "AND m.IdTransacion_OP>0), 0) prv, LEFT(REPLACE(m.Concepto,'Orden de Pago : ',''),40) con "
                                 f"FROM ban_ctas_mov m WHERE m.Tipo_Movim=1 AND m.Proc_Diferidos IN ({','.join(map(str, trs[i:i + 500]))})"):
                    out[int(x["pd"])].append(x)
        return dict(out)
    return _memo(("chdif", tuple(trs)), leer, TTL)


def _cuit_clientes() -> dict:
    """CUIT (sólo dígitos) → «C<IdCliente>» o, si no es cliente, «P<IdProveedor>», para reconocer al tercero en el concepto de la
    transferencia (TRANSF DE … (CUIT), CUIT/CUIL: …)."""
    def leer():
        out = {}
        with _sesion() as s:
            for pref, sql in (("C", "SELECT IdCliente id, Nro_CUIT nid FROM clientes WHERE Nro_CUIT IS NOT NULL"),
                              ("P", "SELECT IdProveedor id, Nro_CUIT nid FROM proveedores WHERE Nro_CUIT IS NOT NULL")):
                for x in s.filas(sql):
                    v = x["nid"]
                    k = str(int(v)) if isinstance(v, (int, float)) else re.sub(r"\D", "", str(v or ""))
                    if len(k) == 11:
                        out.setdefault(k, f"{pref}{x['id']}")
        return out
    return _memo("cuit_ter", leer, 6 * TTL)


RE_TRANSF = re.compile(r"TRANSF(?:ERENCIA)?\s+DE\s+(.+?)\s*\((\d{11})\)", re.I)
RE_CUIT = re.compile(r"(?<!\d)((?:20|23|24|27|30|33|34)\d{9})(?!\d)")


def _key_asiento(r: dict) -> tuple[str | None, str | None]:
    """Contraparte de un asiento de Clarion: el tercero del comprobante o, en cobranzas sin especificar, el CUIT del concepto
    del movimiento bancario. Devuelve (clave, cómo se identificó)."""
    t = str(r.get("ter") or "")
    if t[:1] in ("C", "P", "K", "E"):
        return t, "comprobante"
    txt = f"{r.get('mbc') or ''} {r.get('con') or ''}"
    m = RE_TRANSF.search(txt)
    cuit = m.group(2) if m else next(iter(RE_CUIT.findall(txt)), None)
    if cuit:
        ter = _cuit_clientes().get(cuit)
        if ter:
            return ter, "CUIT del concepto bancario" + (" (es proveedor, no cliente)" if ter[0] == "P" else "")
        nom = m.group(1).strip().title() if m else "Transferencia"
        return f"X{nom} (CUIT {cuit}, sin cliente con ese CUIT)", "CUIT del concepto bancario (no es cliente)"
    if t[:1] == "Q":
        cli = _echeq_cli().get(t[1:].strip())
        if cli:
            return f"C{cli}", "número de e-cheq"
    return None, None


def _echeq_cli() -> dict:
    return _memo("echeq_cli", lambda: {str(n).strip(): str(c) for n, c in _local("SELECT nro, cli FROM directo_valores WHERE ev='rec' AND cli<>'0'")}, TTL)


def _cbte(r: dict) -> str:
    tc = str(r.get("tc") or "").strip()
    nro = int(r.get("nro") or 0)
    if nro:
        return f"{tc} {str(r.get('le') or '').strip() or 'X'}-{int(r.get('su') or 0):04d}-{nro:08d}"
    return f"{tc} (asiento {r.get('ida')})"


def _key_local(sub: str) -> str | None:
    s = str(sub or "")
    if s[:1] in ("C", "P", "K", "E") and s[1:].strip().isdigit():
        return s
    if s[:1] == "Q":
        cli = _echeq_cli().get(s[1:].strip())
        return f"C{cli}" if cli else None
    return None


# ------------------------------------------------------------------ 1. endosos
def endosos(desde, hasta=None) -> dict:
    """Cheques y cupones de terceros endosados a proveedores, por día. Importes en USD, positivos = valor que sale de la cartera.
    total del día = −Σ directo_real3 (cartera, PRO+GP); cheques = detalle de Clarion (sólo órdenes de pago) con su USD al cambio
    del asiento (usd) y la parte que directo_real3 deja en PRO+GP (usd_mayor); movimientos_sin_valores = anulaciones de OP e
    ingresos de valores de proveedores; resto = total − Σ usd_mayor − Σ movimientos_sin_valores."""
    desde, hasta = _rango(desde, hasta)
    t0 = time.time()
    tot = defaultdict(float)
    reing = defaultdict(float)
    for f, u in _local(f"SELECT fecha, SUM(usd) FROM directo_real3 WHERE fecha>=? AND fecha<=? AND {GRUPO_LOCAL['cartera']} "
                       "AND fam IN ('PRO','GP') GROUP BY fecha", (desde, hasta)):
        tot[f] += -(u or 0.0)
    for f, u in _local(f"SELECT fecha, SUM(usd) FROM directo_real3 WHERE fecha>=? AND fecha<=? AND {GRUPO_LOCAL['cartera']} "
                       "AND fam IN ('PRO','GP') AND usd>0 GROUP BY fecha", (desde, hasta)):
        reing[f] += u or 0.0
    AL = _alloc(desde, hasta, "cartera")
    por_tr = defaultdict(lambda: {"ars": 0.0, "usd": 0.0, "pro": 0.0, "fam": defaultdict(float), "tc": None, "cbte": None, "f": None})
    for r in AL:
        x = por_tr[int(r["tr"] or 0)]
        x["ars"] += float(r["ars"] or 0); x["usd"] += float(r["usd"] or 0)
        x["fam"][r["fam"]] += float(r["usd"] or 0)
        if r["fam"] in ("PRO", "GP"):
            x["pro"] += float(r["usd"] or 0)
        x["tc"] = r["tc"]; x["cbte"] = _cbte(r); x["f"] = r["f"]
    V = _valores_salida(desde, hasta)
    apl = _aplicaciones({v["tr"] for v in V})
    dias = defaultdict(lambda: {"total": 0.0, "cheques": [], "movimientos_sin_valores": [], "otros_egresos": [], "resto": 0.0})
    nominal_op = mayor_op = ev_usd = ev_ars = op_ars = 0.0
    sin_asiento = 0
    m2_cero = 0
    for v in V:
        tr = int(v["tr"])
        x = por_tr.get(tr)
        ars = float(v["ars"] or 0)
        if float(v["m2"] or 0) == 0:
            m2_cero += 1
        if not x or not x["ars"]:
            sin_asiento += 1
            continue
        tcx = x["ars"] / x["usd"] if x["usd"] else None
        usd = (float(v["m2"]) if int(v["mon"] or 1) == 2 else ars / tcx) if tcx else 0.0
        factor = (x["pro"] / x["usd"]) if x["usd"] else 0.0
        it = {"fecha": x["f"] or v["f"], "tipo": "Cupón de tarjeta" if v["fp"] == "TAR" else ("E-cheq" if int(v["echeq"] or 0) else "Cheque"),
              "nro": str(v["nro"]).strip(), "echeq": bool(int(v["echeq"] or 0)), "cliente": _nombre(f"C{v['cli']}") if int(v["cli"] or 0) else None,
              "id_cliente": str(v["cli"]), "librador": v["lib"] or None, "vence": v["vence"], "ars": ars, "usd": round(usd, 2),
              "comprobante": x["cbte"], "tc": round(tcx, 2) if tcx else None}
        if x["tc"] == "OP":
            it.update(proveedor=_nombre(f"P{v['prv']}") if int(v["prv"] or 0) else None, id_proveedor=str(v["prv"]),
                      usd_mayor=round(usd * factor, 2))
            fac = apl.get(tr) or []
            it["facturas_op"] = [{"cbte": f"{a['td']} {a['ld'] or ''}-{a['nd']}", "usd": a["usd"], "vence": a["fv"],
                                  "plan": a["ccd"]} for a in fac[:8]]
            dias[it["fecha"]]["cheques"].append(it)
            nominal_op += usd; mayor_op += usd * factor; op_ars += ars
        else:
            it["motivo"] = "Egreso de valores (EV) sin orden de pago: cheque devuelto o rechazado al cliente, o cambiado por efectivo"
            dias[it["fecha"]]["otros_egresos"].append(it)
            ev_usd += usd; ev_ars += ars
    ligadas = {int(v["tr"]) for v in V}
    sin_val = 0.0
    for r in AL:                     # cartera ↔ PRO/GP sin valores de una OP: anulaciones de OP, ingresos de valores de proveedores (CI)
        if r["fam"] in ("PRO", "GP") and int(r["tr"] or 0) not in ligadas and abs(float(r["usd"] or 0)) > 0.005:
            k, _ = _key_asiento(r)
            dias[r["f"]]["movimientos_sin_valores"].append({"comprobante": _cbte(r), "proveedor": _nombre(k) if k else None,
                                                            "usd": round(-float(r["usd"]), 2), "concepto": (r.get("con") or "").strip()})
            sin_val += -float(r["usd"])
    for f in set(tot) | set(dias):
        d = dias[f]
        d["total"] = round(tot.get(f, 0.0), 2)
        d["cheques"].sort(key=lambda c: -c["usd"])
        d["detalle_usd_mayor"] = round(sum(c["usd_mayor"] for c in d["cheques"]), 2)
        d["detalle_usd_nominal"] = round(sum(c["usd"] for c in d["cheques"]), 2)
        d["sin_valores_usd"] = round(sum(m["usd"] for m in d["movimientos_sin_valores"]), 2)
        d["resto"] = round(d["total"] - d["detalle_usd_mayor"] - d["sin_valores_usd"], 2)
        d["reingresos_de_proveedores"] = round(reing.get(f, 0.0), 2)
    dv = _local("SELECT COALESCE(SUM(usd),0), COALESCE(SUM(ars),0), COUNT(*) FROM directo_valores WHERE ev='end' AND fecha>=? AND fecha<=?",
                (desde, hasta))[0]
    total = sum(tot.values())
    fam_op = defaultdict(float)
    for tr, x in por_tr.items():
        if x["tc"] == "OP":
            for k, u in x["fam"].items():
                fam_op[k] += -u
    conc = {
        "mayor_cartera_pro_gp_usd": round(total, 2),
        "directo_valores_end_usd": round(dv[0], 2), "directo_valores_end_ars": round(dv[1], 2), "directo_valores_end_n": dv[2],
        "valores_importem2_en_cero": m2_cero, "valores_n": len(V),
        "clarion_op_ars": round(op_ars, 2), "clarion_op_usd_cambio_del_asiento": round(nominal_op, 2),
        "clarion_ev_ars": round(ev_ars, 2), "clarion_ev_usd": round(ev_usd, 2),
        "parte_en_pro_gp_usd": round(mayor_op, 2),
        "reparto_de_las_op_por_familia_usd": {k: round(v, 2) for k, v in sorted(fam_op.items(), key=lambda z: -abs(z[1])) if abs(v) > 0.5},
        "movimientos_pro_gp_sin_valores_usd": round(sin_val, 2),
        "resto_sin_detalle_usd": round(total - mayor_op - sin_val, 2), "valores_sin_asiento": sin_asiento,
        "explicacion": (
            "directo_valores ev='end' suma valores.ImporteM2, que en la mayoría de los cheques en pesos está en cero o a otro cambio: "
            "no sirve como USD. En pesos, el detalle de valores es igual al haber de la cartera de esos asientos. Al cambio del asiento, "
            "los valores que salieron por orden de pago (OP) son clarion_op_usd; los que salieron por egreso de valores (EV: devolución, "
            "rechazo o canje por efectivo con el cliente) no son endosos y van aparte. De lo endosado por OP, directo_real3 deja en "
            "PRO+GP sólo la parte proporcional: el resto del renglón de la cartera se reparte entre las retenciones (FIS), el efectivo y "
            "otras cuentas propias del mismo asiento (reparto_de_las_op_por_familia_usd). Los movimientos de la cartera contra "
            "proveedores sin valores de una OP (anulaciones de OP que devuelven los cheques a la cartera, ingresos de valores de "
            "proveedores CI) van en movimientos_sin_valores con signo de salida (negativo = vuelve a la cartera). "
            "resto_sin_detalle = mayor − parte en PRO+GP − movimientos sin valores (diferencias de carga entre directo_real3 y Clarion)."),
    }
    return {"desde": desde, "hasta": hasta, "moneda": "USD", "dias": {f: dias[f] for f in sorted(dias)}, "conciliacion": conc,
            "fuente": "total: tesoreria directo_real3 (mayor de la cartera 1.1.01.01.002, familias PRO y GP, neto); detalle: Clarion "
                      "valores → caja (orden de pago) → op_valores (proveedor) y asientos (cambio y reparto)",
            "segundos": round(time.time() - t0, 2)}


# ------------------------------------------------------------------ 2. cobranzas totales y pagos por mes
def cobranzas_totales(desde="2024-07", hasta=None) -> dict:
    """Por mes (USD, positivos): cobranzas por medio, destino de los valores y pagos a proveedores por medio. Sólo directo_real3."""
    desde, hasta = _rango(desde, hasta or dt.date.today().isoformat())
    t0 = time.time()
    G = defaultdict(lambda: defaultdict(float))
    case = ("CASE WHEN cod LIKE '1.1.01.02.00%' THEN 'B' WHEN cod LIKE '1.1.01.01.002.003%' THEN 'R' WHEN cod LIKE '1.1.01.01.002.004%' THEN 'T' "
            "WHEN cod LIKE '1.1.01.01.002%' THEN 'V' WHEN cod LIKE '1.1.01.01.001%' THEN 'C' ELSE 'O' END")
    for m, g, fam, pos, neg in _local(f"SELECT substr(fecha,1,7), {case}, fam, SUM(CASE WHEN usd>0 THEN usd ELSE 0 END), "
                                      "SUM(CASE WHEN usd<0 THEN usd ELSE 0 END) FROM directo_real3 WHERE fecha>=? AND fecha<=? "
                                      f"AND {GRUPO_LOCAL['propias']} GROUP BY 1,2,3", (desde, hasta)):
        G[m][(g, fam, "+")] += pos or 0.0
        G[m][(g, fam, "-")] += neg or 0.0
    out = []
    for m in sorted(G):
        x = G[m]
        g = lambda gr, fams, s="n": sum((x.get((a, f, "+"), 0) if s in "n+" else 0) + (x.get((a, f, "-"), 0) if s in "n-" else 0)  # noqa: E731
                                        for a in gr for f in fams)
        trf = g("B", ("CLI", "VTA", "VALT"))
        caja = g("C", ("CLI", "VTA"))
        chq = g("V", ("CLI",), "+")
        cup = g("R", ("CLI",), "+")
        dev = g("VR", ("CLI",), "-")
        depos = g("B", ("VALC", "VALR"))
        endos = -g("VRT", ("PRO", "GP"))
        cart_neto = sum(v for (a, f, s), v in x.items() if a in "VR")
        otros_cart = chq + cup + dev - depos - endos - cart_neto
        mov_cart = defaultdict(float)          # cartera (cheques y cupones), del lado de la cartera, por familia de la contrapartida
        for (a, f, sg), v in x.items():
            if a in "VR" and v:
                mov_cart[f"{f} {'entra' if sg == '+' else 'sale'}"] += v
        total = trf + caja + chq + cup + dev
        jpr_cob = sum(x.get((a, "CLI", "+"), 0) for a in "BVRTCO")
        p_trf = -g("B", ("PRO",)); p_chp = -g("B", ("CPR",)); p_gra = -g("B", ("GP",)); p_efe = -g("C", ("PRO",))
        p_otros = -g("O", ("PRO", "GP"))
        jpr_pag = -sum(x.get((a, "PRO", "-"), 0) for a in "BVRTCO")
        out.append({
            "mes": m,
            "cobranzas": {"transferencias_banco": round(trf, 2), "efectivo_caja": round(caja, 2), "cheques_recibidos": round(chq, 2),
                          "cupones_recibidos": round(cup, 2), "devueltos_a_clientes": round(dev, 2), "total": round(total, 2)},
            "destino": {"por_banco": round(trf + depos, 2), "de_eso_transferencias": round(trf, 2), "de_eso_valores_depositados": round(depos, 2),
                        "endosadas": round(endos, 2), "en_cartera_variacion": round(cart_neto, 2), "otros_egresos_cartera": round(otros_cart, 2),
                        "efectivo_caja": round(caja, 2),
                        "cartera_por_familia": {k: round(v, 2) for k, v in sorted(mov_cart.items(), key=lambda z: -abs(z[1])) if abs(v) > 0.5},
                        "nota": "total cobrado = transferencias + caja + (cheques y cupones recibidos − devueltos); de los valores: "
                                "recibidos − devueltos = depositados (lado banco: VALC+VALR) + endosados + variación de la cartera + "
                                "otros egresos de cartera (retenciones repartidas en las OP, pases a caja, diferencias entre el lado "
                                "banco y el lado cartera del depósito). Ver cartera_por_familia (lado cartera)."},
            "pagos_proveedores": {"transferencias_banco": round(p_trf, 2), "cheques_propios_debitados": round(p_chp, 2),
                                  "endosos_cartera": round(endos, 2), "efectivo_caja": round(p_efe, 2), "productores_granos_banco": round(p_gra, 2),
                                  "otras_cuentas": round(p_otros, 2),
                                  "total": round(p_trf + p_chp + endos + p_efe + p_gra + p_otros, 2)},
            "criterio_jpr": {"cobranzas_cli_bruto_todas_las_cuentas": round(jpr_cob, 2), "pagos_pro_bruto_todas_las_cuentas": round(jpr_pag, 2),
                             "nota": "CLI positivo en caja + cartera + bancos (omite las transferencias que el reparto deja en VALT) y PRO "
                                     "negativo en todas las cuentas propias (omite cheques propios debitados y productores)."},
        })
    return {"desde": desde, "hasta": hasta, "moneda": "USD", "meses": out,
            "fuente": "tesoreria directo_real3 (mayor de caja, cartera de valores y bancos repartido por contrapartida)",
            "segundos": round(time.time() - t0, 2)}


# ------------------------------------------------------------------ 3. composición por contraparte
def _candidatos(desde, hasta, grupo, fams) -> dict:
    """{(fecha, cuenta): [(clave, peso usd, comprobante)]} para repartir lo que directo_real3 no atribuye a un tercero."""
    out = defaultdict(list)
    fams = set(fams)
    if fams & {"VALC", "VALR"}:
        fps = tuple(f for f, k in (("CH3", "VALC"), ("TAR", "VALR")) if k in fams)
        mk = ",".join("?" * len(fps))
        for f, nro, echeq, cli, cod, vence, ars in _local(f"SELECT fecha, nro, echeq, cli, cod, vence, ars FROM directo_valores WHERE ev='dep' "
                                                         f"AND fecha>=? AND fecha<=? AND fp IN ({mk})", (desde, hasta, *fps)):
            out[(f, cod)].append((f"C{cli}" if str(cli) not in ("0", "") else None, float(ars or 0),
                                  {"cbte": f"{'E-cheq' if echeq else 'Cheque'} N° {nro} depositado", "vence": vence, "ars": ars}))
    if "CPR" in fams:              # débito de cheques propios diferidos: ban_ctas_mov.Proc_Diferidos → cheque → OP → proveedor
        rows = [r for r in _alloc(desde, hasta, GRUPO_CLARION[grupo]) if r["fam"] == "CPR"]
        chq = _cheques_diferidos({int(r["tr"]) for r in rows if r["tr"]})
        for r in rows:
            cs = chq.get(int(r["tr"] or 0)) or []
            tot_ars = sum(float(c["ars"] or 0) for c in cs)
            if not cs or not tot_ars:
                out[(r["f"], r["cod"])].append((None, abs(float(r["usd"] or 0)), {"cbte": _cbte(r), "concepto": (r.get("con") or "").strip()}))
                continue
            for c in cs:
                k = f"P{c['prv']}" if int(c["prv"] or 0) else (f"X{c['con'].strip().title()}" if c.get("con") and c["con"].strip(". ") else None)
                out[(r["f"], r["cod"])].append((k, abs(float(r["usd"] or 0)) * float(c["ars"] or 0) / tot_ars,
                                                {"cbte": f"Cheque propio N° {c['nro']} (emitido {c['emi']}, OP {c['op']})", "vence": c["vence"],
                                                 "ars": c["ars"], "como": "cheque propio → orden de pago", "tr": c["op"]}))
    if fams - {"VALC", "VALR", "CPR"}:
        for r in _alloc(desde, hasta, GRUPO_CLARION[grupo]):
            if r["fam"] not in fams:
                continue
            k, como = _key_asiento(r)
            out[(r["f"], r["cod"], "al")].append((k, abs(float(r["usd"] or 0)),
                                                 {"cbte": _cbte(r), "concepto": (r.get("mbc") or r.get("con") or "").strip(), "como": como,
                                                  "tr": r["tr"]}))
    return out


def composicion(desde, hasta=None, sub: str = "cob_trf", top: int = 15) -> dict:
    """La barra real de una subcategoría abierta por contraparte. desde/hasta: día o mes. El total es Σ directo_real3 del grupo de
    cuentas y familias de la subcategoría (signo natural: cobranzas +, pagos −) y las filas suman exactamente ese total."""
    if sub not in SUBS:
        raise ValueError(f"Subcategoría «{sub}» sin composición real. Disponibles: {', '.join(SUBS)} "
                         "(cob_echq no existe en lo real: el mayor no separa e-cheq de cheque físico).")
    desde, hasta = _rango(desde, hasta)
    t0 = time.time()
    grupo, fams, nombre, filtro = SUBS[sub]
    fams = set(fams)
    mk = ",".join("?" * len(fams))
    filas = _local(f"SELECT fecha, cod, fam, sub, ars, usd FROM directo_real3 WHERE fecha>=? AND fecha<=? AND {GRUPO_LOCAL[grupo]} "
                   f"AND fam IN ({mk})", (desde, hasta, *sorted(fams)))
    if filtro:
        filas = [r for r in filas if str(r[3])[:1] == "P" and str(r[3])[1:] in filtro]
    suma = sum(float(r[5] or 0) for r in filas)
    acc = defaultdict(lambda: {"usd": 0.0, "comprobantes": {}, "como": set()})
    pool = defaultdict(float)                     # (fecha, cuenta, fam) → USD sin tercero en directo_real3
    for f, cod, fam, s, ars, usd in filas:
        k = _key_local(s)
        if k:
            acc[k]["usd"] += float(usd or 0); acc[k]["como"].add("directo_real3")
        else:
            pool[(f, cod, fam)] += float(usd or 0)
    cand = _candidatos(desde, hasta, grupo, fams) if pool else {}
    sin = 0.0
    sin_det = defaultdict(float)
    for (f, cod, fam), u in pool.items():
        cs = cand.get((f, cod)) if fam in ("VALC", "VALR", "CPR") else cand.get((f, cod, "al"))
        cs = [c for c in (cs or []) if c[1] > 0]
        tot_w = sum(c[1] for c in cs)
        if not cs or not tot_w:
            sin += u; sin_det["sin detalle en Clarion para ese día y cuenta"] += u
            continue
        for k, w, cb in cs:
            part = u * w / tot_w
            if k is None:
                sin += part; sin_det[cb.get("concepto") or cb.get("cbte") or "sin tercero"] += part
                continue
            a = acc[k]
            a["usd"] += part
            a["como"].add(cb.get("como") or "detalle del día")
            ck = cb["cbte"]
            prev = a["comprobantes"].get(ck)
            a["comprobantes"][ck] = {**cb, "fecha": f, "usd": (prev["usd"] if prev else 0.0) + part}
    # comprobantes de los terceros que directo_real3 ya identifica (OP, recibos): Clarion, con las facturas que cancelan
    trs = set()
    if grupo in ("banco", "caja", "cartera", "cartera_chq", "cartera_tar") and fams & {"PRO", "GP", "CLI", "GC"}:
        for r in _alloc(desde, hasta, GRUPO_CLARION[grupo]):
            if r["fam"] not in fams:
                continue
            if grupo == "cartera_tar" and not str(r["cod"]).startswith("1.1.01.01.002.003"):
                continue
            if grupo == "cartera_chq" and str(r["cod"])[:17] in ("1.1.01.01.002.003", "1.1.01.01.002.004"):
                continue
            k, _ = _key_asiento(r)
            if not k or k not in acc:
                continue
            ck = _cbte(r)
            prev = acc[k]["comprobantes"].get(ck)
            acc[k]["comprobantes"][ck] = {"cbte": ck, "fecha": r["f"], "tr": r["tr"], "usd": (prev["usd"] if prev else 0.0) + float(r["usd"] or 0),
                                          "concepto": (r.get("mbc") or r.get("con") or "").strip()}
            if r["tc"] in ("OP", "RA", "RC", "RCV"):
                trs.add(r["tr"])
    if sub == "prov_end":
        E = endosos(desde, hasta)
        for d in E["dias"].values():
            for c in d["cheques"]:
                k = f"P{c.get('id_proveedor')}"
                if k in acc:
                    lst = acc[k].setdefault("cheques", [])
                    lst.append({x: c.get(x) for x in ("fecha", "tipo", "nro", "librador", "cliente", "vence", "usd", "usd_mayor", "comprobante")})
    for a in acc.values():
        for c in a["comprobantes"].values():
            if c.get("tr"):
                trs.add(c["tr"])
    apl = _aplicaciones(trs) if trs else {}
    tot_abs = abs(suma) or 1.0
    res = []
    for k, a in acc.items():
        comp = sorted(a["comprobantes"].values(), key=lambda c: -abs(c["usd"]))
        planes = defaultdict(float)
        for c in comp:
            fac = apl.get(int(c.get("tr") or 0)) or []
            if fac:
                c["facturas"] = [{"cbte": f"{x['td']} {x['ld'] or ''}-{x['nd']}", "fecha": x["fe"], "vence": x["fv"], "usd": x["usd"],
                                  "plan": x["ccd"] or x["cvd"]} for x in fac[:12]]
                for x in fac:
                    planes[x["ccd"] or x["cvd"] or "sin plan"] += abs(float(x["usd"] or 0))
            c.pop("tr", None)
            c["usd"] = round(c["usd"], 2)
        tp = sum(planes.values())
        cond = ", ".join(f"{p} {v / tp:.0%}" for p, v in sorted(planes.items(), key=lambda z: -z[1])[:3]) if tp else None
        fila = {"clave": k, "contraparte": _nombre(k), "usd": round(a["usd"], 2), "_raw": a["usd"], "pct": a["usd"] / suma if suma else None,
                "condicion": cond, "identificado_por": sorted(a["como"]), "comprobantes": comp[:25], "n_comprobantes": len(comp)}
        if a.get("cheques"):
            fila["cheques"] = sorted(a["cheques"], key=lambda c: -c["usd"])[:40]
        res.append(fila)
    if grupo in ("cartera_chq", "cartera_tar", "caja", "banco") and fams & {"CLI"}:
        _condicion_clientes(res)
    res.sort(key=lambda x: -abs(x["_raw"]))
    suma_filas = sum(x["_raw"] for x in res) + sin
    rcola = sum(x["_raw"] for x in res[top:])
    for x in res:
        x.pop("_raw", None)
    cab, cola = res[:top], res[top:]
    resto = {"usd": round(rcola, 2), "pct": (rcola / suma) if suma else None, "n": len(cola),
             "contrapartes": [{"contraparte": x["contraparte"], "usd": x["usd"]} for x in cola[:50]]}
    return {"desde": desde, "hasta": hasta, "sub": sub, "nombre": nombre, "moneda": "USD", "total": round(suma, 2), "filas": cab,
            "resto": resto, "sin_contraparte": {"usd": round(sin, 2), "pct": sin / suma if suma else None,
                                                "detalle": {k: round(v, 2) for k, v in sorted(sin_det.items(), key=lambda z: -abs(z[1]))[:10]}},
            "control": {"suma_mayor": round(suma, 2), "suma_filas": round(suma_filas, 2), "cierra": abs(suma_filas - suma) < 0.01,
                        "pct_identificado": (1 - abs(sin) / tot_abs) if suma else None},
            "fuente": "importes: tesoreria directo_real3 (mismo grupo de cuentas y familias que la barra); contraparte: el tercero de "
                      "directo_real3 y, si falta, Clarion (asientos y movimientos bancarios del día: CUIT de la transferencia, cheques "
                      "depositados, cheques propios debitados); comprobantes y facturas: Clarion (cbtes_aplica_val, compras, cond_cpra)",
            "segundos": round(time.time() - t0, 2)}


def _condicion_clientes(res: list):
    """Condición de venta habitual del cliente (clientes.IdCondVta) cuando no salió de las facturas canceladas."""
    ids = [x["clave"][1:] for x in res if x["clave"].startswith("C") and not x["condicion"] and x["clave"][1:].isdigit()]
    if not ids:
        return
    def leer():
        with _sesion() as s:
            return {str(r["id"]): r["des"] for r in s.filas("SELECT c.IdCliente id, TRIM(v.Descripcion) des FROM clientes c "
                                                             "JOIN cond_vta v ON v.IdCondVta=c.IdCondVta")}
    cv = _memo("cond_cli", leer, 6 * TTL)
    for x in res:
        if x["clave"].startswith("C") and not x["condicion"] and cv.get(x["clave"][1:]):
            x["condicion"] = f"{cv[x['clave'][1:]]} (condición habitual del cliente)"


# ------------------------------------------------------------------ 4. cartera hoy
SQL_CARTERA = """
SELECT v.IdTransaccion id, v.IdItem it, v.IdFormaDePago fp, CAST(v.NroValor AS CHAR) nro, v.Echeq echeq, v.IdCliente cli,
       TRIM(v.Ch_Titular) lib, v.IdBanco banco, DATE_FORMAT(v.Fecha_Alta,'%Y-%m-%d') alta, DATE_FORMAT(v.Fecha_Vence,'%Y-%m-%d') vence,
       v.IdMoneda mon, ROUND(v.Importe,2) imp, ROUND(COALESCE(v.ImporteM2,0),2) m2, v.Es_NoDisponible nd, v.Es_Endosable endo, v.IdSucursal suc
FROM valores v WHERE v.IdFormaDePago IN ('CH3','TAR') AND v.IdStatus=1
"""
SQL_RECHAZOS = """
SELECT v.IdCliente cli, COUNT(*) n, ROUND(SUM(v.Importe),2) imp FROM valores v
WHERE v.IdFormaDePago='CH3' AND v.Fecha_Alta>=DATE_SUB(CURDATE(), INTERVAL 24 MONTH)
  AND (v.IdStatus=7 OR v.IdTransaccion_OP IN (SELECT c.IdTransaccion FROM caja c WHERE c.Fecha>=DATE_SUB(CURDATE(), INTERVAL 24 MONTH)
       AND c.Tipo_Cbte='CE' AND (c.Detalle LIKE '%rechaz%' OR c.Detalle LIKE '%sin fondo%')))
GROUP BY v.IdCliente
"""


def cartera_hoy(dias_deposito: int = 2) -> dict:
    """Cheques (y cupones) de terceros en cartera hoy según Clarion (valores en estado 1). USD al dólar BNA del día."""
    t0 = time.time()

    def leer():
        with _sesion() as s:
            return {"v": s.filas(SQL_CARTERA), "rech": s.filas(SQL_RECHAZOS),
                    "tc": s.filas("SELECT DATE_FORMAT(Fecha_Cotiza,'%Y-%m-%d') f, Cotizacion tc FROM monedas_cotiza WHERE IdMoneda=2 "
                                  "AND Cotizacion>0 AND Fecha_Cotiza<=CURDATE() ORDER BY Fecha_Cotiza DESC LIMIT 1"),
                    "rec": s.filas("SELECT COUNT(*) n, SUM(Importe) imp FROM valores WHERE IdFormaDePago='CH3' AND Fecha_Alta>=DATE_SUB(CURDATE(), INTERVAL 24 MONTH) AND IdStatus<>0")}
    R = _memo("cartera_hoy", leer, 900)
    from tesoreria import calculo, servicio as S
    try:
        P = {**calculo.PARAMETROS_BASE, **{k: json.loads(v) for k, v in S.q("SELECT k, v FROM parametros")}}
    except Exception:  # noqa: BLE001
        P = dict(calculo.PARAMETROS_BASE)
    prob = float(P.get("prob_cheques", 0.98))
    clearing = int(P.get("dias_clearing", 1))
    tc = float(R["tc"][0]["tc"]) if R["tc"] else None
    hoy = dt.date.today()
    rech = {str(x["cli"]): x for x in R["rech"]}
    out = []
    for v in R["v"]:
        ars = float(v["imp"] or 0)
        usd = float(v["m2"]) if int(v["mon"] or 1) == 2 else (ars / tc if tc else None)
        ve = _d(v["vence"]) if v["vence"] else None
        dias = (ve - hoy).days if ve else None
        if int(v["nd"] or 0):
            estado, p = "no disponible (marcado en Clarion)", None
        elif dias is not None and dias < -5:
            estado, p = "vencido hace más de 5 días y sigue en cartera: revisar (rechazo o movimiento no registrado)", None
        else:
            estado, p = "disponible", prob
        usos = []
        if estado == "disponible":
            usos.append("endosar")
            if dias is not None and dias <= dias_deposito:
                usos.append("depositar")
            if dias is not None and dias > dias_deposito:
                usos.append("descontar")
        rc = rech.get(str(v["cli"]))
        out.append({"tipo": "Cupón de tarjeta" if v["fp"] == "TAR" else ("E-cheq" if int(v["echeq"] or 0) else "Cheque"),
                    "nro": str(v["nro"]).strip(), "echeq": bool(int(v["echeq"] or 0)), "cliente": _nombre(f"C{v['cli']}"), "id_cliente": str(v["cli"]),
                    "librador": v["lib"] or None, "alta": v["alta"], "vence": v["vence"], "dias_al_vencimiento": dias,
                    "acredita": (ve + dt.timedelta(days=clearing)).isoformat() if ve else None, "ars": ars, "moneda": "USD" if int(v["mon"] or 1) == 2 else "ARS",
                    "usd": round(usd, 2) if usd is not None else None, "estado": estado, "usos": usos,
                    "prob_acreditacion": p, "usd_esperado": round(usd * p, 2) if (usd is not None and p is not None) else None,
                    "rechazos_registrados_cliente_24m": {"n": rc["n"], "ars": rc["imp"]} if rc else None, "sucursal": v["suc"]})
    out.sort(key=lambda x: (x["vence"] or "9999", -(x["usd"] or 0)))
    disp = [x for x in out if x["estado"] == "disponible"]
    n_rech = sum(int(x["n"]) for x in R["rech"])
    n_rec = int(R["rec"][0]["n"]) if R["rec"] else 0
    a_rech = sum(float(x["imp"] or 0) for x in R["rech"])
    a_rec = float(R["rec"][0]["imp"] or 0) if R["rec"] else 0.0
    tasa_obs = a_rech / a_rec if a_rec else None
    return {"hoy": hoy.isoformat(), "tc": tc, "moneda": "USD", "cheques": out,
            "resumen": {"n": len(out), "usd": round(sum(x["usd"] or 0 for x in out), 2), "disponibles_n": len(disp),
                        "disponibles_usd": round(sum(x["usd"] or 0 for x in disp), 2),
                        "disponibles_usd_esperado": round(sum(x["usd_esperado"] or 0 for x in disp), 2),
                        "echeq_usd": round(sum(x["usd"] or 0 for x in disp if x["echeq"]), 2),
                        "vencen_7_dias_usd": round(sum(x["usd"] or 0 for x in disp if (x["dias_al_vencimiento"] or 0) <= 7), 2),
                        "no_disponibles_usd": round(sum(x["usd"] or 0 for x in out if x["estado"].startswith("no disponible")), 2),
                        "a_revisar_usd": round(sum(x["usd"] or 0 for x in out if x["estado"].startswith("vencido")), 2)},
            "probabilidad": {"valor": prob, "es_supuesto": True, "devueltos_observados_24m": {"n": n_rech, "de": n_rec, "pct_importe": tasa_obs},
                             "nota": f"prob_cheques de Tesorería = 1 − tasa de rechazo supuesta. Los rechazos no están cargados en el ERP "
                                     f"(valores.Fecha_Rechazo vacío); lo único visible son cheques devueltos al cliente (estado 7 o egreso de "
                                     f"valores con detalle «rechazado / sin fondos»): {n_rech} de {n_rec} cheques recibidos en 24 meses"
                                     + (f", {tasa_obs:.1%} del importe" if tasa_obs is not None else "") +
                                     ". Es un piso (un rechazo que no se devuelve por egreso de valores no aparece), no la tasa real."},
            "fuente": "Clarion valores (IdStatus=1: en cartera), monedas_cotiza (dólar del día), clientes; parámetros de Tesorería",
            "segundos": round(time.time() - t0, 2)}
