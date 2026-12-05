"""Flujo de bancos día por día (26/11/2026, pedido de JPR para el Cash flow vivo). Todo en USD.

Una sola línea: el saldo de las CUENTAS BANCARIAS (1.1.01.02.001 pesos y .002 dólares; sin caja, sin FCI, sin la cartera de cheques)
día por día, con cuatro capas que se distinguen en el gráfico:

  HISTÓRICO     hasta ayer: el saldo real de los bancos, reconstruido hacia atrás desde el saldo de hoy (Clarion, cuenta por cuenta) con
                los movimientos del mayor de cada día (`directo_real3`, el mismo del cash flow directo). Las cuentas en pesos van al
                dólar de cada día; la revaluación de los saldos en pesos no se reparte (los saldos en pesos son chicos).
  NO SE DIO     en los días pasados con proyección congelada (desde el 07/11): lo que se había proyectado y no ocurrió (cobranzas que
                no entraron, pagos que se corrieron), como fantasma contra el real (desvío de la caja multiescala, concepto por concepto).
  FIRME         desde hoy: lo ya emitido y con fecha — cheques propios y de cartera, deuda con cronograma, facturas abiertas de clientes
                y proveedores con su vencimiento y la conducta de pago de cada contraparte (caja por causa, capas «cierto» y
                «comprometido»).
  ESTIMADO      encima de lo firme: ventas y compras que todavía no tienen factura, sueldos, impuestos, gastos y otros (capa
                «estimado» de la caja por causa), más el escenario elegido (diferencia de fondos del motor del presupuesto).

La deuda bancaria NO se toma: se muestra como la línea que haría falta para no bajar de la caja mínima, con su costo a la tasa
efectiva de la cartera. Antes de tomarla van las palancas (cobro, compras, proveedores, posición).
La posición financiera óptima (`tesoreria/posicion_optima`) dice cuánto tener en pesos (el pico de 15 días de sueldos, cargas,
impuestos y gastos) y dónde poner el resto; acá se lleva día por día con la misma regla.

Cada barra abre sus comprobantes: `detalle(dia, tipo)`.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import threading
import time
from collections import defaultdict

import numpy as np

import nucleo as N

PESOS_CONCEPTOS = ("sue", "fis", "gas")

# Categorías y subcategorías del flujo (las mismas en lo histórico y en lo proyectado). Lo histórico se clasifica por la familia de la
# contrapartida en el mayor de bancos (`directo_real3`: VALT depósitos y transferencias, VALC cheques, VALR cupones de tarjeta, GC/CER
# granos…, el mismo criterio de tesoreria/directo.py); lo proyectado, por el concepto y el comprobante de la caja por causa.
CATEGORIAS = [
    ("cob", "Cobranzas", [("cob_trf", "Transferencias y depósitos de clientes"), ("cob_chq", "Cheques de terceros"),
                          ("cob_echq", "E-cheq de terceros"), ("cob_tar", "Cupones de tarjeta"),
                          ("cob_gra", "Granos: liquidaciones de corredores y certificados")]),
    ("prov", "Pagos a proveedores", [("prov_corteva", "Corteva"), ("prov_trf", "Transferencias a proveedores"),
                                     ("prov_chp", "Cheques propios"), ("prov_gra", "Productores de granos")]),
    ("sue", "Sueldos y cargas", [("sue", "Sueldos y cargas sociales")]),
    ("imp", "Impuestos", [("imp_iva", "IVA"), ("imp_gan", "Ganancias"), ("imp_iibb_cm", "Ingresos Brutos (Convenio)"),
                          ("imp_iibb_ag", "Retenciones y percepciones a depositar"), ("imp_otros", "Otros impuestos"),
                          ("imp_sin", "Impuestos (sin abrir en el mayor)")]),
    ("ban", "Bancos: deuda e intereses", [("ban", "Capital e intereses de préstamos"),
                                           ("ban_ren", "Renovación de préstamos (la parte que se renovó en 24 meses)")]),
    ("gas", "Gastos", [("gas", "Gastos pagados por caja y banco")]),
    ("inv", "Inversiones y entre cuentas propias", [("inv", "Inversiones, FCI y transferencias internas")]),
    ("otr", "Otros", [("otr", "Otros movimientos")]),
    ("esc", "Escenario", [("esc", "Diferencia del escenario (motor del presupuesto)")]),
]
SUB_CAT = {sid: cid for cid, _, subs in CATEGORIAS for sid, _ in subs}
FAM_SUB = {"CLI": "cob_trf", "VTA": "cob_trf", "VALT": "cob_trf", "VALC": "cob_chq", "VALR": "cob_tar", "GC": "cob_gra", "CER": "cob_gra",
           "PRO": "prov_trf", "CPR": "prov_chp", "GP": "prov_gra", "SUE": "sue", "FIS": "imp_sin", "FIN": "ban", "GAS": "gas",
           "INV": "inv", "INT": "inv"}
CONCEPTO_SUB = {"cob_banco": "cob_trf", "vta_nueva": "cob_trf", "cob_cheque_dep": "cob_chq", "vta_nueva_chq": "cob_chq",
                "cartera_dep": "cob_chq", "granos": "cob_gra", "prov_transf": "prov_trf", "prov_cheque": "prov_chp", "chp": "prov_chp",
                "cpra_nueva": "prov_trf", "cpra_nueva_chp": "prov_chp", "deuda": "ban", "deuda_mayor": "ban", "deuda_renov": "ban_ren", "sue": "sue", "fis": "imp_otros", "gas": "gas",
                "otr": "otr"}
# Certeza de cada concepto de la caja por causa:
#   firme     documento y fecha ciertos: cheques propios emitidos, cronograma de deuda, cheques de terceros ya en cartera (salvo rechazo)
#   probable  documento emitido con la fecha que da la conducta de pago (facturas de clientes y de proveedores, liquidaciones de
#             granos a cobrar) o fecha cierta con monto estimado (sueldos, impuestos)
#   posible   todavía sin documento: ventas y compras nuevas, gastos, otros y la diferencia del escenario
CERTEZA = {"chp": "firme", "deuda": "firme", "deuda_mayor": "firme", "deuda_renov": "probable", "cartera_dep": "firme", "cob_banco": "probable", "cob_cheque_dep": "probable",
           "prov_transf": "probable", "prov_cheque": "probable", "granos": "probable", "sue": "probable", "fis": "probable",
           "vta_nueva": "posible", "vta_nueva_chq": "posible", "cpra_nueva": "posible", "cpra_nueva_chp": "posible", "gas": "posible",
           "otr": "posible"}
IMP_MULTI = {"imp_iva": "imp_iva", "imp_ganancias": "imp_gan", "imp_iibb_cm": "imp_iibb_cm", "imp_iibb_agente": "imp_iibb_ag",
             "imp_otros": "imp_otros"}


# fuentes de los modelos estadísticos (pentagono/flujo_modelos.py) → subcategorías del árbol
MODELO_SUBS = {"cobranzas_transferencia": ["cob_trf"], "cheques_depositados": ["cob_chq", "cob_echq"], "cupones": ["cob_tar"],
               "granos": ["cob_gra"], "proveedores": ["prov_trf", "prov_corteva"], "cheques_propios": ["prov_chp"],
               "productores": ["prov_gra"], "sueldos": ["sue"], "impuestos": ["imp_iva", "imp_gan", "imp_iibb_cm", "imp_iibb_ag", "imp_otros", "imp_sin"],
               "bancos_deuda": ["ban"], "gastos": ["gas"], "otros": ["otr"]}


def _modelos(df: list[str]) -> dict:
    """Proyección estadística por fuente (backtest walk-forward: Chronos-2, perfil de campañas, red, combinado), alineada a los días."""
    try:
        from pentagono import flujo_modelos as FM
        B = FM.leer()
    except Exception as e:  # noqa: BLE001
        return {"error": f"{type(e).__name__}: {e}"}
    if not B:
        return {"error": "Todavía no se corrió el backtest (python -X utf8 -m pentagono.flujo_modelos)."}
    idx = {d: i for i, d in enumerate(df)}
    n = len(df)
    fuentes = {}
    for k, v in (B.get("proyeccion") or {}).items():
        p10, p50, p90 = np.zeros(n), np.zeros(n), np.zeros(n)
        for x in v.get("dias") or []:
            i = idx.get(x.get("fecha"))
            if i is not None:
                p10[i], p50[i], p90[i] = x.get("p10") or 0, x.get("p50") or 0, x.get("p90") or 0
        fuentes[k] = {"nombre": v.get("nombre"), "modelo": v.get("modelo"), "subs": MODELO_SUBS.get(k, []), "p10": p10, "p50": p50, "p90": p90,
                      "total_p10": v.get("total_p10"), "total_p50": v.get("total_p50"), "total_p90": v.get("total_p90")}
    err = []
    for e in B.get("errores") or []:
        if isinstance(e, dict):
            err.append(e)
    return {"generado": B.get("generado"), "ultimo_real": B.get("ultimo_real"), "chronos": B.get("chronos"), "elegido": B.get("elegido"),
            "elegido_por_horizonte": B.get("elegido_por_horizonte"), "errores": B.get("errores"), "origenes": B.get("origenes"),
            "metodo": B.get("metodo"), "fuentes": fuentes}


def _sub_doc(concepto: str, grupo: str | None, doc: str | None) -> str:
    """Subcategoría de un comprobante de la caja por causa."""
    sub = CONCEPTO_SUB.get(concepto, "otr")
    if concepto == "prov_transf" and "CORTEVA" in str(grupo or "").upper():
        return "prov_corteva"
    if concepto == "cartera_dep":
        d = str(doc or "").upper()
        if d.startswith("E-CHEQ"):
            return "cob_echq"
        if d.startswith("CUP") or "TARJETA" in d:
            return "cob_tar"
    return sub


def _fam_sub(fam: str) -> str:
    return FAM_SUB.get(fam, "otr")         # lo que se paga en pesos (regla de la posición óptima: pico de 15 días)
_lock = threading.Lock()
_cache: dict = {}


def _d(s) -> dt.date:
    return s if isinstance(s, dt.date) else dt.date.fromisoformat(str(s)[:10])


def _causal() -> dict:
    """Caja por causa sin corrimientos por liquidez (muestra la necesidad) y sin caja ni FCI: sólo bancos, hasta el 30/06 del ejercicio.
    Se recalcula cuando cambia la foto de Tesorería, el comportamiento, los parámetros o los endosos (≈ 15 s)."""
    from tesoreria import caja_causal as CC, servicio as S
    foto = S.fecha_ultima_foto()
    clave = json.dumps([list(foto or []), (CC.comportamiento() or {}).get("calculado"), CC.parametros_guardados(), CC.endosos()],
                       sort_keys=True, default=str)
    with _lock:
        if _cache.get("causal_clave") == clave:
            return _cache["causal"]
    hoy = _d(foto[0]) if foto else dt.date.today()
    fin = dt.date(hoy.year + (hoy.month > 6), 6, 30)
    r = CC.calcular({"ajustar_liquidez": False, "incluir_caja": False, "horizonte_dias": (fin - hoy).days})
    with _lock:
        _cache.update(causal_clave=clave, causal=r)
    return r


def _historia(desde: str, hasta: str) -> dict:
    """{día: {fam: usd}} de las cuentas bancarias (todas las familias, también las transferencias internas: entre bancos netean)."""
    from tesoreria import servicio as S
    out = defaultdict(lambda: defaultdict(float))
    for f, fam, usd in S.q("SELECT fecha, fam, SUM(usd) FROM directo_real3 WHERE fecha>=? AND fecha<=? AND "
                           "(cod LIKE '1.1.01.02.001%' OR cod LIKE '1.1.01.02.002%') GROUP BY fecha, fam", (desde, hasta)):
        out[f][fam] += usd or 0.0
    return out


COND_BANCOS = "(p.CodCuenta LIKE '1.1.01.02.001%' OR p.CodCuenta LIKE '1.1.01.02.002%')"


def _mayor_bancos(ej: int, desde: str, hasta: str) -> dict:
    """Saldo de cada cuenta bancaria según el mayor de Clarion: apertura del ejercicio + movimiento de cada día (sin la apertura ni el
    cierre). Pesos en pesos, dólares en dólares (ImporteM2). Una consulta agregada; se guarda en memoria una hora."""
    clave = ("mayor", ej, desde, hasta)
    with _lock:
        c = _cache.get(clave)
        if c and time.time() - c[0] < 3600:
            return c[1]
    import db
    ap = (f"SELECT p.CodCuenta cod, MAX(p.Descripcion) des, SUM(i.Debe-i.Haber) ars, SUM(i.ImporteM2DB-i.ImporteM2CR) usd FROM asientos a "
          f"JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta WHERE a.IdStatus IN (2,4) AND "
          f"a.Concepto LIKE 'APERTURA EJERCICIO {ej}%' AND {COND_BANCOS} GROUP BY p.CodCuenta")
    mv = (f"SELECT DATE_FORMAT(i.Fecha,'%Y-%m-%d') f, p.CodCuenta cod, SUM(i.Debe-i.Haber) ars, SUM(i.ImporteM2DB-i.ImporteM2CR) usd "
          f"FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta WHERE a.IdStatus IN (2,4) "
          f"AND a.Tipo<>'0' AND a.Concepto NOT LIKE 'APERTURA EJERCICIO%' AND i.Fecha>='{desde}' AND i.Fecha<='{hasta}' AND {COND_BANCOS} GROUP BY 1,2")
    tc = (f"SELECT DATE_FORMAT(Fecha_Cotiza,'%Y-%m-%d') f, Cotizacion tc FROM monedas_cotiza WHERE IdMoneda=2 AND "
          f"Fecha_Cotiza>='{(_d(desde) - dt.timedelta(days=15)).isoformat()}' AND Fecha_Cotiza<='{hasta}'")
    with db.Sesion() as s:
        out = {"apertura": s.filas(ap), "mov": s.filas(mv), "tc": s.filas(tc), "leido": dt.datetime.now().isoformat(timespec="seconds")}
    with _lock:
        _cache[clave] = (time.time(), out)
    return out


def _fam_nombre(fam: str) -> str:
    from tesoreria import caja_causal as CC
    f = CC.FAM_REAL_DE.get(fam, fam)
    return CC.FAM_NOMBRE.get(f, {"INT": "Transferencias entre cuentas propias"}.get(fam, fam))


def _dias(a: dt.date, b: dt.date) -> list[str]:
    return [(a + dt.timedelta(days=i)).isoformat() for i in range((b - a).days + 1)]


VENTANA_RENOV = 30       # días alrededor de cada cancelación en los que un alta nueva cuenta como renovación
MESES_RENOV = 24
PARTE_RENOV_RESPALDO = 0.357  # medición del 29/11/2026 (dic-24 a nov-26, ±30 días); sólo si no hay conexión al mayor


def _habil_sig(d: dt.date) -> dt.date:
    while d.weekday() >= 5:
        d += dt.timedelta(days=1)
    return d


def _renovacion_historica(hoy: dt.date) -> dict:
    """Qué parte de cada vencimiento de préstamos se renovó: altas de 2.1.01.04.001 dentro de ±30 días de cada cancelación (el
    alta más cercana primero), en los 24 meses antes de hoy. Las anulaciones de movimientos bancarios salen junto con el
    movimiento que anulan. Mayor de Clarion (sólo lectura); se guarda un día."""
    clave = ("renov", hoy.isoformat())
    with _lock:
        c = _cache.get(clave)
        if c:
            return c
    corte = hoy - dt.timedelta(days=MESES_RENOV * 30)
    desde = (corte - dt.timedelta(days=VENTANA_RENOV)).isoformat()
    try:
        import db
        q = ("SELECT DATE_FORMAT(i.Fecha,'%Y-%m-%d') f, i.ImporteM2CR a, i.ImporteM2DB c, a.Concepto con FROM asientos a "
             "JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta WHERE a.IdStatus IN (2,4) "
             "AND a.Tipo<>'0' AND a.Concepto NOT LIKE 'APERTURA EJERCICIO%' AND a.Concepto NOT LIKE 'CIERRE%' "
             f"AND i.Fecha>='{desde}' AND i.Fecha<'{hoy.isoformat()}' AND p.CodCuenta LIKE '2.1.01.04.001%' "
             "AND (i.ImporteM2CR>1000 OR i.ImporteM2DB>1000)")
        with db.Sesion() as s_:
            filas = s_.filas(q)
    except Exception as e:  # noqa: BLE001
        return {"parte": PARTE_RENOV_RESPALDO, "fuente": f"sin conexión al mayor ({type(e).__name__}): medición del 29/11/2026",
                "ventana_dias": VENTANA_RENOV, "meses": MESES_RENOV}
    anul = set()
    for x in filas:
        m = re.search(r"anulacion.*?(\d{6,})", str(x["con"] or ""), re.I)
        if m:
            anul.add(m.group(1))
    mov = [x for x in filas if not re.search(r"anulacion", str(x["con"] or ""), re.I)
           and not any(str(x["con"] or "").rstrip().endswith(n) for n in anul)]
    altas = [[_d(x["f"]), float(x["a"] or 0)] for x in mov if float(x["a"] or 0) > 0]
    can = ren = 0.0
    por_ej = defaultdict(lambda: [0.0, 0.0])
    for x in sorted(mov, key=lambda z: z["f"]):
        f, c = _d(x["f"]), float(x["c"] or 0)
        if c <= 0 or f < corte:
            continue
        r_ = 0.0
        for a in sorted((a for a in altas if abs((a[0] - f).days) <= VENTANA_RENOV and a[1] > 0), key=lambda a: abs((a[0] - f).days)):
            u = min(c - r_, a[1])
            a[1] -= u
            r_ += u
            if r_ >= c:
                break
        can += c
        ren += r_
        e = f.year + (f.month > 6)
        por_ej[e][0] += c
        por_ej[e][1] += r_
    out = {"parte": ren / can if can else PARTE_RENOV_RESPALDO, "cancelado_usd": can, "renovado_usd": ren,
           "desde": corte.isoformat(), "hasta": (hoy - dt.timedelta(days=1)).isoformat(), "ventana_dias": VENTANA_RENOV, "meses": MESES_RENOV,
           "por_ejercicio": {f"EJ{k % 100}": {"cancelado_usd": v[0], "renovado_usd": v[1], "parte": v[1] / v[0] if v[0] else None}
                             for k, v in sorted(por_ej.items())},
           "fuente": f"mayor de Clarion, cuenta 2.1.01.04.001 (préstamos): altas a ±{VENTANA_RENOV} días de cada cancelación"}
    with _lock:
        _cache[clave] = out
    return out


def _filas_deuda(r: dict, J: dict, hoy: dt.date, d_fin: dt.date) -> tuple[list, dict]:
    """Dos renglones que completan la deuda de la caja por causa:
    · deuda_mayor (firme): préstamos del mayor que pbi_deuda_financiera todavía no tiene y vencen dentro del horizonte, con el
      vencimiento y la tasa que supone el cronograma validado de la caja multiescala;
    · deuda_renov (probable): la parte de cada vencimiento de capital que la historia dice que se renueva.
    Devuelve (renglones, detalle con los vencimientos para la palanca B)."""
    from pentagono import parametros_caja as PC          # tabla única de parámetros de caja (29/11/2026)
    cal = PC.leer_calibracion()
    parte = float(cal.get("parte") or PC.RENOVACION["prestamo_con_tasa"]["parte"])
    R = {"parte": parte, "meses": PC.MESES_RENOV, "ventana_dias": PC.VENTANA_RENOV_DIAS,
         "desde": (dt.date.fromisoformat(cal["hoy"]) - dt.timedelta(days=PC.MESES_RENOV * 30)).isoformat() if cal.get("hoy") else None,
         "hasta": cal.get("hoy"), "cancelado_usd": cal.get("cancelado_usd"), "renovado_usd": cal.get("renovado_usd"),
         "fuente": f"pentagono/parametros_caja.py: {cal.get('regla') or ''} ({cal.get('fuente') or ''}); pagarés y tasa 0 no se renuevan",
         "por_ejercicio": {}}
    ins = ((J.get("deuda") or {}).get("instrumentos")) or []
    dm, dr, venc = defaultdict(float), defaultdict(float), []
    for x in ins:
        v = _habil_sig(_d(x["vto"]))
        if not (hoy <= v <= d_fin):
            continue
        usd = float(x["usd"])
        intr = float(x.get("interes_al_vto") or 0)
        del_mayor = str(x.get("fuente", "")).startswith("mayor")
        if del_mayor:
            dm[v.isoformat()] -= usd + intr
        tipo, pt = PC.parte_renovacion(x.get("instrumento"), float(x.get("tasa") or 0))
        dr[v.isoformat()] += usd * pt
        venc.append({"fecha": v.isoformat(), "acreedor": x.get("acreedor"), "instrumento": x.get("instrumento"), "usd": usd, "tipo": tipo,
                     "tasa": float(x.get("tasa") or 0), "renovado_base_usd": usd * pt, "parte": pt, "del_mayor": del_mayor,
                     "fuente": x.get("fuente"), "supuesto": x.get("supuesto")})
    filas = []
    if dm:
        filas.append({"id": "deuda_mayor", "capa": "cierto", "banco": True, "dias": dict(dm),
                      "nombre": "Préstamos del mayor que la tabla de deuda no tiene"})
    if dr and parte > 0:
        filas.append({"id": "deuda_renov", "capa": "estimado", "banco": True, "dias": dict(dr),
                      "nombre": f"Renovación de vencimientos ({parte:.0%} medido en {MESES_RENOV} meses)"})
    fila_c = next((f for f in r.get("filas") or [] if f.get("id") == "deuda"), None) or {}
    return filas, {"renovacion": R, "vencimientos": venc, "vencimientos_usd": sum(v["usd"] for v in venc),
                   "renovado_base_usd": sum(v["renovado_base_usd"] for v in venc),
                   "causal_usd": -sum((fila_c.get("dias") or {}).values()), "del_mayor_usd": -sum(dm.values())}


def calcular(escenario: str = "base", desde: str | None = None, supuestos: dict | None = None) -> dict:
    from tesoreria import caja_multiescala_api as MA, posicion_optima as PO
    from pentagono import presupuesto_vivo as PV, cifras as CF
    r = _causal()
    if not r.get("fecha"):   # sin foto de Tesorería o sin comportamiento medido: caja_causal devuelve {"vacio": True, "mensaje": ...}
        raise RuntimeError(r.get("mensaje") or "Falta la caja por causa de Tesorería (foto del día y comportamiento).")
    hoy = _d(r["fecha"])
    ayer = hoy - dt.timedelta(days=1)
    si = r["saldo_inicial"]
    S0 = float(si["total_bancos"])
    bancos = si.get("bancos") or []
    d_hist = _d(desde) if desde else dt.date(hoy.year - (hoy.month < 7), 7, 1)
    d_fin = _d(r["hasta"]) if r.get("hasta") else dt.date(hoy.year + (hoy.month > 6), 6, 30)

    # ---------- histórico: hacia atrás desde el saldo de hoy, cada moneda en su moneda (los pesos al BNA de cada día)
    J = MA._json()
    H = _historia(d_hist.isoformat(), ayer.isoformat())
    dh = _dias(d_hist, ayer)
    ent_h = np.array([sum(v for v in H.get(d, {}).values() if v > 0) for d in dh], float)
    sub_h = defaultdict(lambda: np.zeros(len(dh)))
    for i, d in enumerate(dh):
        for fam, v in (H.get(d) or {}).items():
            if v:
                sub_h[_fam_sub(fam)][i] += v
    sal_h = np.array([sum(v for v in H.get(d, {}).values() if v < 0) for d in dh], float)
    tc_hoy = float(r.get("tc") or 1.0)
    ej = hoy.year + (hoy.month > 6)
    aviso_hist = None
    es_usd = lambda c: str(c).startswith("1.1.01.02.002")                             # noqa: E731
    try:
        MB = _mayor_bancos(ej, d_hist.isoformat(), ayer.isoformat())
        tcb = {x["f"]: float(x["tc"]) for x in MB["tc"] if x["tc"]}
        s_ars = sum(float(x["ars"] or 0) for x in MB["apertura"] if not es_usd(x["cod"]))
        s_usd = sum(float(x["usd"] or 0) for x in MB["apertura"] if es_usd(x["cod"]))
        por_cta = {x["cod"]: {"des": x["des"], "ars": float(x["ars"] or 0), "usd": float(x["usd"] or 0)} for x in MB["apertura"]}
        m_ars, m_usd = defaultdict(float), defaultdict(float)
        for x in MB["mov"]:
            c = por_cta.setdefault(x["cod"], {"des": x["cod"], "ars": 0.0, "usd": 0.0})
            c["ars"] += float(x["ars"] or 0); c["usd"] += float(x["usd"] or 0)
            if es_usd(x["cod"]):
                m_usd[x["f"]] += float(x["usd"] or 0)
            else:
                m_ars[x["f"]] += float(x["ars"] or 0)
        fuente_hist = f"mayor de Clarion (apertura del EJ{ej % 100} + asientos de cada día), leído {MB['leido']}"
    except Exception as e:  # noqa: BLE001 — sin la base: hacia atrás desde el saldo de hoy con el cash flow directo
        aviso_hist = f"Sin conexión al mayor ({type(e).__name__}): el histórico se reconstruye hacia atrás desde el saldo de hoy."
        tcb, por_cta = dict(J.get("tc_bna") or {}), {}
        from tesoreria import servicio as S
        m_ars, m_usd = defaultdict(float), defaultdict(float)
        for f, cod, ars, usd in S.q("SELECT fecha, substr(cod,1,13), SUM(ars), SUM(usd) FROM directo_real3 WHERE fecha>=? AND fecha<=? AND "
                                    "(cod LIKE '1.1.01.02.001%' OR cod LIKE '1.1.01.02.002%') GROUP BY fecha, substr(cod,1,13)",
                                    (d_hist.isoformat(), ayer.isoformat())):
            if es_usd(cod):
                m_usd[f] += usd or 0.0
            else:
                m_ars[f] += ars or 0.0
        s_ars = sum((b.get("usd") or 0.0) for b in bancos if b.get("moneda") == "ARS") * tc_hoy - sum(m_ars.values())
        s_usd = sum((b.get("usd") or 0.0) for b in bancos if b.get("moneda") != "ARS") - sum(m_usd.values())
        fuente_hist = "cash flow directo (directo_real3) hacia atrás desde la foto de hoy"
    ult = tc_hoy
    for k in sorted(tcb):
        if k < dh[0]:
            ult = tcb[k]
    tc_dia = []
    for d in dh:
        ult = float(tcb.get(d) or ult)
        tc_dia.append(ult)
    sa = s_ars + np.cumsum([m_ars.get(d, 0.0) for d in dh])
    su = s_usd + np.cumsum([m_usd.get(d, 0.0) for d in dh])
    saldo_h_ars, saldo_h_usd = sa / np.array(tc_dia), su
    saldo_h = saldo_h_ars + saldo_h_usd

    # ---------- lo que no se dio (proyección congelada contra real, caja multiescala)
    sp, sr = J.get("saldo_proyectado") or {}, J.get("saldo_real") or {}
    fantasma = [None] * len(dh)
    no_se_dio = [0.0] * len(dh)
    for i, d in enumerate(dh):
        if d in sp and d in sr:
            fantasma[i] = float(saldo_h[i] + (sp[d] - sr[d]) / 100)
            no_se_dio[i] = float(sum(((J["proyectado"].get(f) or {}).get(d, 0) - ((J.get("real") or {}).get(f) or {}).get(d, 0))
                                     for f in (J.get("proyectado") or {})) / 100)

    # ---------- firme y estimado (caja por causa, sólo bancos)
    df = _dias(hoy, d_fin)
    idx = {d: i for i, d in enumerate(df)}
    n = len(df)
    capa_v = {k: np.zeros(n) for k in ("firme_in", "firme_out", "est_in", "est_out")}
    pesos_out = np.zeros(n)
    sub_p = defaultdict(lambda: {"firme": np.zeros(n), "estimado": np.zeros(n)})
    sub_c = defaultdict(lambda: {"firme": np.zeros(n), "probable": np.zeros(n), "posible": np.zeros(n)})
    cert_cat = defaultdict(lambda: np.zeros(n))      # (certeza, cobros|pagos) para el Monte Carlo
    # impuestos: la caja por causa los da juntos; se abren con las claves de la caja multiescala de cada día (IVA, ganancias, IIBB…)
    pm = J.get("proyectado") or {}
    imp_tot = {d: sum((pm.get(k) or {}).get(d, 0) for k in IMP_MULTI) for d in df}
    imp_glob = {k: sum((pm.get(k) or {}).get(d, 0) for d in df) for k in IMP_MULTI}
    imp_glob_t = sum(imp_glob.values()) or 0
    filas_deuda, info_deuda = _filas_deuda(r, J, hoy, d_fin)
    for f in list(r["filas"]) + filas_deuda:
        if not f.get("banco") or f.get("capa") == "memo":
            continue
        firme = f["capa"] in ("cierto", "comprometido")
        cap = "firme" if firme else "estimado"
        cert = CERTEZA.get(f["id"], "posible")

        def poner(sub, i, x, cap=cap, cert=cert):
            sub_p[sub][cap][i] += x
            sub_c[sub][cert][i] += x
        for d, v in (f.get("dias") or {}).items():
            i = idx.get(d)
            if i is None or not v:
                continue
            k = ("firme_" if firme else "est_") + ("in" if v > 0 else "out")
            capa_v[k][i] += v
            cert_cat[(cert, "cobros" if v > 0 else "pagos")][i] += v
            if f["id"] in PESOS_CONCEPTOS and v < 0:
                pesos_out[i] += -v
            if f["id"] == "fis":
                tot = imp_tot.get(d) or 0
                pesos_k = {k2: ((pm.get(k2) or {}).get(d, 0) / tot) if tot else (imp_glob[k2] / imp_glob_t if imp_glob_t else 0)
                           for k2 in IMP_MULTI}
                if not any(pesos_k.values()):
                    pesos_k = {"imp_otros": 1.0}
                for k2, w in pesos_k.items():
                    poner(IMP_MULTI.get(k2, k2), i, v * w)
                continue
            # abrir por comprobante cuando la subcategoría depende del grupo o del documento (Corteva, e-cheq, cupones)
            if f["id"] in ("prov_transf", "cartera_dep") and f.get("hijos"):
                resto = v
                for g in f["hijos"]:
                    gv = (g.get("dias") or {}).get(d)
                    if not gv:
                        continue
                    hijos = g.get("hijos") or []
                    if f["id"] == "cartera_dep" and hijos:
                        rg = gv
                        for h in hijos:
                            hv = (h.get("dias") or {}).get(d)
                            if hv:
                                poner(_sub_doc(f["id"], g.get("nombre"), h.get("nombre")), i, hv)
                                rg -= hv
                        if abs(rg) > 0.5:
                            poner(CONCEPTO_SUB[f["id"]], i, rg)
                    else:
                        poner(_sub_doc(f["id"], g.get("nombre"), None), i, gv)
                    resto -= gv
                if abs(resto) > 0.5:
                    poner(CONCEPTO_SUB[f["id"]], i, resto)
            else:
                poner(CONCEPTO_SUB.get(f["id"], "otr"), i, v)
    flujo_firme = capa_v["firme_in"] + capa_v["firme_out"]
    flujo_est = capa_v["est_in"] + capa_v["est_out"]
    saldo_firme = S0 + np.cumsum(flujo_firme)
    saldo_total = S0 + np.cumsum(flujo_firme + flujo_est)

    # ---------- escenario: diferencia de fondos netos del motor contra la versión, repartida por día (cero hoy)
    esc_info = None
    delta = np.zeros(n)
    if escenario and escenario != "base":
        E = PV.escenarios_def()
        if escenario in E:
            v = PV._sup(PV.version_vigente())
            sup = v["supuestos"]
            b0 = PV.correr(sup, {})
            b1 = PV.correr(sup, E[escenario]["impulsores"])
            delta = PV._delta_diaria(df, b0["meses"], b1["fondos"] - b0["fondos"], ayer.isoformat())
            esc_info = {"id": escenario, "nombre": E[escenario]["nombre"], "impulsores": E[escenario]["impulsores"],
                        "version": v["id"], "desde": PV.desde_mes(sup)}
    flujo_esc = np.r_[delta[0], np.diff(delta)]
    saldo_esc = saldo_total + delta
    if np.abs(flujo_esc).sum() > 1:
        sub_p["esc"]["estimado"] += flujo_esc
        sub_c["esc"]["posible"] += flujo_esc
        cert_cat[("posible", "escenario")] += flujo_esc

    # ---------- deuda que haría falta para no bajar de la caja mínima, y su costo
    cmin = float(r.get("caja_minima") or 2_950_000)
    kd = float(((CF.canonicas() or {}).get("ej_cerrado") or {}).get("kd") or 0.0653)
    falta = np.maximum(cmin - saldo_esc, 0.0)
    falta_cero = np.maximum(-saldo_esc, 0.0)
    costo = float(falta.sum() * kd / 365)
    i_pico = int(np.argmax(falta))
    primer = next((df[i] for i in range(n) if falta[i] > 0), None)

    # ---------- posición: pesos para los próximos 15 días; el resto, donde diga el modelo
    pesos_15 = np.array([pesos_out[i:i + 15].sum() for i in range(n)])
    disponible = np.maximum(saldo_esc, 0.0)
    en_pesos = np.minimum(disponible, pesos_15)
    en_dolares = disponible - en_pesos
    try:
        P = PO.leer()
        opt = (P.get("optimizacion") or {})
        posicion = {"generado": P.get("generado"), "hoy": P.get("hoy"), "hasta": P.get("hasta"), "liquidez_hoy": P.get("liquidez_hoy"),
                    "reparto": P.get("reparto"), "recomendacion": opt.get("recomendacion"), "mezcla_actual": (opt.get("actual") or {}).get("mezcla"),
                    "mezcla_optima": (opt.get("optimo") or {}).get("mezcla"), "mejora_esperada_usd": opt.get("mejora_esperada_usd"),
                    "mejora_peor5_usd": opt.get("mejora_en_el_peor_5pct_usd"), "costo_usd": (opt.get("optimo") or {}).get("costo_usd"),
                    "necesidades": P.get("necesidades")}
    except Exception as e:  # noqa: BLE001
        posicion = {"error": f"{type(e).__name__}: {e}"}

    # ---------- conciliación del arranque: bancos por cuenta y moneda contra el resto del disponible
    por_moneda = defaultdict(float)
    for b in bancos:
        por_moneda[b.get("moneda") or "?"] += b.get("usd") or 0.0
    ms_ur = J.get("ultimo_real")
    tc_ay = tc_dia[-1] if tc_dia else tc_hoy
    foto_cta = {b["cuenta"]: b for b in bancos}
    cuentas = []
    for cod in sorted(set(foto_cta) | set(por_cta)):
        m = por_cta.get(cod); f = foto_cta.get(cod) or {}
        usd = es_usd(cod)
        mayor = None if m is None else (m["usd"] if usd else m["ars"] / tc_ay)
        if mayor is not None and abs(mayor) < 1 and not f:
            continue
        cuentas.append({"cuenta": cod, "nombre": f.get("nombre") or (m or {}).get("des"), "moneda": "USD" if usd else "ARS",
                        "mayor_cierre_ayer_usd": mayor, "mayor_cierre_ayer_ars": None if (m is None or usd) else m["ars"],
                        "foto_hoy_usd": f.get("usd"), "diferencia_usd": None if mayor is None or not f else (f.get("usd") or 0) - mayor})
    cuentas.sort(key=lambda x: -abs(x["foto_hoy_usd"] or x["mayor_cierre_ayer_usd"] or 0))
    conc = {"bancos": bancos, "cuentas": cuentas, "mayor_cierre_ayer": {"pesos_usd": float(saldo_h_ars[-1]), "dolares_usd": float(saldo_h_usd[-1]),
                                                                       "pesos_ars": float(sa[-1]), "total_usd": float(saldo_h[-1]), "tc": tc_ay},
            "diferencia_arranque": S0 - float(saldo_h[-1]), "por_moneda": dict(por_moneda), "total_bancos": S0, "caja": si.get("caja"), "inversiones": si.get("inversiones"),
            "tc": r.get("tc"), "foto": r["fecha"],
            "multiescala": {"dia": ms_ur, "saldo": (sr.get(ms_ur) or 0) / 100 if ms_ur else None,
                            "nota": "La caja multiescala mide el disponible (bancos + caja + fondos a rendir + FCI y comitentes) al cierre de "
                                    "su último día real; acá se mide sólo bancos al arranque de hoy."}}

    # palancas antes de la deuda (de la caja por causa)
    acciones = (r.get("acciones") or [])[:6]

    out = {"moneda": "USD", "aviso_historia": aviso_hist, "hoy": hoy.isoformat(), "ultimo_real": ayer.isoformat(), "hasta": d_fin.isoformat(), "caja_minima": cmin, "kd": kd,
           "saldo_hoy": S0, "escenario": esc_info or {"id": "base", "nombre": "Base"},
           "categorias": [{"id": c, "nombre": nom, "subs": [{"id": x, "nombre": y} for x, y in subs]} for c, nom, subs in CATEGORIAS],
           "historia": {"por_sub": {k: v for k, v in sub_h.items() if np.abs(v).sum() > 0.5}, "dias": dh, "saldo": saldo_h, "saldo_pesos": saldo_h_ars, "saldo_dolares": saldo_h_usd, "entradas": ent_h, "salidas": sal_h, "fantasma": fantasma, "no_se_dio": no_se_dio},
           "proyeccion": {"por_sub": {k: v for k, v in sub_p.items() if np.abs(v["firme"]).sum() + np.abs(v["estimado"]).sum() > 0.5},
                          "por_sub_cert": {k: v for k, v in sub_c.items() if sum(np.abs(a).sum() for a in v.values()) > 0.5},
                          "por_cert": {f"{a}|{b}": v for (a, b), v in cert_cat.items()},
                          "dias": df, "saldo_firme": saldo_firme, "saldo_estimado": saldo_esc, "saldo_sin_escenario": saldo_total,
                          "firme_in": capa_v["firme_in"], "firme_out": capa_v["firme_out"], "est_in": capa_v["est_in"] + np.maximum(flujo_esc, 0),
                          "est_out": capa_v["est_out"] + np.minimum(flujo_esc, 0), "deuda_necesaria": falta, "descubierto": falta_cero,
                          "pesos_15d": pesos_15, "en_pesos": en_pesos, "en_dolares": en_dolares},
           "deuda": {"pico": float(falta[i_pico]), "dia_pico": df[i_pico] if falta[i_pico] > 0 else None, "primer_dia": primer,
                     "dias_bajo_minimo": int((falta > 0).sum()), "dias_descubierto": int((falta_cero > 0).sum()),
                     "costo_usd": costo, "tasa": kd, "cronograma": info_deuda,
                     "regla": "No se toma: primero cobro, compras, proveedores y posición. La línea muestra cuánto haría falta para no bajar "
                              "de la caja mínima y cuánto costaría a la tasa efectiva de la cartera."},
           "posicion": posicion, "conciliacion": conc, "acciones": acciones, "granos": _granos_seguro(hoy, df), "modelos": _modelos(df),
           "endosos_hist": _endosos_hist(ayer), "cobranzas_totales": _cobranzas_totales(hoy),
           "control": {"saldo_estimado_causal_fin": float((r.get("saldo") or {}).get(df[-1], np.nan)) if isinstance(r.get("saldo"), dict) else None,
                       "saldo_estimado_aqui_fin": float(saldo_total[-1])},
           "fuentes": {"historia": fuente_hist, "barras_historia": "tesoreria directo_real3 (renglones del mayor de bancos)", "fantasma": "caja multiescala (proyecciones congeladas)",
                       "proyeccion": "caja por causa (tesoreria/caja_causal) sin corrimientos por liquidez, sólo bancos",
                       "escenario": "motor del presupuesto sobre la versión vigente", "posicion": "tesoreria/posicion_optima",
                       "multiescala_generada": J.get("generado")}}
    out = N.limpio(out)
    try:   # abanico Monte Carlo, punto de riesgo y decisión de liquidez (pentagono/flujo_riesgo.py)
        from pentagono import flujo_riesgo as FR
        out["riesgo"] = FR.calcular(out, supuestos=supuestos)
    except Exception as e:  # noqa: BLE001
        import traceback; traceback.print_exc()
        out["riesgo"] = {"error": f"{type(e).__name__}: {e}"}
    poner_plan(out)
    return out


def poner_plan(out: dict) -> dict:
    """Plan para cubrir el faltante (pentagono/flujo_plan.py): con las palancas, a la mitad, metas y regla. Es barato: se rearma en cada
    pedido sobre el flujo guardado, así un cambio de palancas se ve al instante sin recalcular el flujo."""
    try:
        from pentagono import flujo_plan as FP
        pl = FP.calcular(out)
        out["plan"] = {"con": pl, "mitad": FP.calcular(out, mitad=True), "metas": FP.metas(out, pl), "parametros": FP.parametros()}
    except Exception as e:  # noqa: BLE001
        import traceback; traceback.print_exc()
        out["plan"] = {"error": f"{type(e).__name__}: {e}"}
    return out


# ---- resultado guardado (05/12/2026, pedido de JPR: la pantalla tardaba ~90 s). El cálculo completo lee el ERP (posición óptima,
# granos, caja por causa) y tarda 60–95 s. Se guarda en disco por escenario y supuestos: el pedido devuelve lo guardado al instante y,
# si tiene más de FRESCO segundos, lo recalcula en segundo plano (el próximo pedido ya ve lo nuevo). Lo de otro día no se sirve sin
# avisar: se marca «desactualizado» y se recalcula. ?forzar=1 recalcula en el momento.
FRESCO = 20 * 60
_guardado_lock = threading.Lock()
_recalculando: set = set()
CACHE_DIR = N.TRABAJO / "flujo_bancos_cache"


def _clave(escenario: str, desde: str | None, supuestos: dict | None) -> str:
    import hashlib
    return hashlib.sha1(json.dumps([escenario or "base", desde or "", supuestos or {}], sort_keys=True).encode()).hexdigest()[:16]


def _leer_guardado(k: str):
    p = CACHE_DIR / f"{k}.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    except Exception:  # noqa: BLE001
        return None


def _recalcular(k: str, escenario: str, desde: str | None, supuestos: dict | None) -> dict:
    t0 = time.time()
    d = N.limpio(calcular(escenario, desde, supuestos))
    d["calculado"] = dt.datetime.now().isoformat(timespec="seconds")
    d["segundos_calculo"] = round(time.time() - t0, 1)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CACHE_DIR / f"{k}.tmp"
    tmp.write_text(json.dumps(d, ensure_ascii=False, default=str), encoding="utf-8")
    tmp.replace(CACHE_DIR / f"{k}.json")
    return d


def _en_fondo(k: str, escenario: str, desde: str | None, supuestos: dict | None):
    with _guardado_lock:
        if k in _recalculando:
            return
        _recalculando.add(k)

    def correr():
        try:
            _recalcular(k, escenario, desde, supuestos)
        except RuntimeError as e:   # falta la foto de Tesorería o el comportamiento: un aviso, no un error del servidor
            print(f"Flujo de bancos ({escenario}): no se precalcula: {e}", flush=True)
        except Exception:  # noqa: BLE001
            import traceback; traceback.print_exc()
        finally:
            with _guardado_lock:
                _recalculando.discard(k)
    threading.Thread(target=correr, daemon=True, name=f"flujo-{k}").start()


def servir(escenario: str = "base", desde: str | None = None, supuestos: dict | None = None, forzar: bool = False) -> dict:
    k = _clave(escenario, desde, supuestos)
    d = None if forzar else _leer_guardado(k)
    if d is None:
        d = _recalcular(k, escenario, desde, supuestos)
        d["origen_calculo"] = "recién calculado"
    else:
        edad = time.time() - dt.datetime.fromisoformat(d.get("calculado", "2000-01-01T00:00:00")).timestamp()
        otro_dia = d.get("calculado", "")[:10] != dt.date.today().isoformat()
        if edad > FRESCO or otro_dia:
            _en_fondo(k, escenario, desde, supuestos)
        d["origen_calculo"] = ("guardado de otro día: se está recalculando" if otro_dia else
                               "guardado; se está actualizando en segundo plano" if edad > FRESCO else "guardado (al día)")
        d["edad_minutos"] = round(edad / 60)
    d["recalculando"] = k in _recalculando
    return poner_plan(d)


def precalentar():
    """Al arrancar el servidor, deja calculado el escenario base en segundo plano."""
    _en_fondo(_clave("base", None, None), "base", None, None)


def _endosos_hist(ayer: dt.date, dias_atras: int = 60) -> dict:
    """Endosos de cheques y cupones de terceros a proveedores (no pasan por el banco), día por día: total del mayor de la cartera y
    los cheques con librador y proveedor (pentagono/flujo_composicion.py). Para el gráfico: los últimos `dias_atras` días."""
    try:
        from pentagono import flujo_composicion as FC
        E = FC.endosos((ayer - dt.timedelta(days=dias_atras)).isoformat(), ayer.isoformat())
    except Exception as e:  # noqa: BLE001
        return {"error": f"{type(e).__name__}: {e}"}
    out = {}
    for f, x in (E.get("dias") or {}).items():
        ch = sorted(x.get("cheques") or [], key=lambda c: -abs(c.get("usd") or 0))
        out[f] = {"total": x.get("total") or 0.0, "n": len(ch), "resto": x.get("resto"),
                  "cheques": [{k: c.get(k) for k in ("tipo", "nro", "echeq", "cliente", "proveedor", "vence", "usd", "comprobante")} for c in ch[:8]]}
    return {"dias": out, "conciliacion": E.get("conciliacion"), "fuente": E.get("fuente")}


def _cobranzas_totales(hoy: dt.date) -> dict:
    try:
        from pentagono import flujo_composicion as FC
        return FC.cobranzas_totales(f"{hoy.year - (hoy.month < 7) - 1}-07", hoy.strftime("%Y-%m"))
    except Exception as e:  # noqa: BLE001
        return {"error": f"{type(e).__name__}: {e}"}


def _granos_seguro(hoy: dt.date, dias: list[str]) -> dict:
    try:
        return granos_info(hoy, dias)
    except Exception as e:  # noqa: BLE001 — sin la foto de granos el flujo de caja sigue
        return {"error": f"{type(e).__name__}: {e}"}


def granos_info(hoy: dt.date, dias: list[str]) -> dict:
    """Posición de granos y liquidaciones esperadas, como INFORMACIÓN: no suma a la caja de hoy ni al saldo bancario.

    Sale del módulo Granos de la plataforma (foto del ERP de `granos.posiciones`):
      · libro de acopio por cereal y cosecha: recibido de clientes (certificados), comprado con precio a productores (fijado),
        vendido en contratos a exportadores (con precio y a fijar) y pendiente de entrega;
      · contratos de venta abiertos: toneladas pendientes de entregar con su fecha límite de entrega (al entregar, el exportador
        liquida) y toneladas sin precio con su fecha límite de fijación;
      · canje esperado: lo que cada cliente va a pagar con granos según su conducta (parte cobrada con certificados en 24 meses ×
        su deuda por tramo de vencimiento, al mes de cosecha), valuado al futuro de A3;
      · pizarra de la Cámara de Rosario del día (`bcr_pizarra`).
    """
    from granos import posiciones as GP, cobertura as COB
    F = GP.foto_erp(False)
    p = COB.parametros()
    E = COB.exposicion(F, p)
    piz = {x["grano"]: x for x in GP.pizarra(F)}
    cos0 = int(E.get("cos0") or 0)
    pos = []
    for l in E.get("libro") or []:
        if int(l.get("cosecha") or 0) < cos0 - 1 or "recibido" not in l:
            continue
        pz = (piz.get(l["cereal"]) or piz.get(GP.REFERENCIA.get(l["cereal"], "")) or {}).get("usd")
        rec, cp = float(l.get("recibido") or 0), float(l.get("compras_precio") or 0)
        pos.append({"cereal": l["cereal"], "cosecha": l.get("cosecha_txt"), "recibido_t": rec, "comprado_precio_t": cp,
                    "recibido_sin_fijar_t": max(rec - cp, 0.0), "vendido_t": float(l.get("ventas_total") or 0),
                    "vendido_precio_t": float(l.get("ventas_precio") or 0), "vendido_sin_fijar_t": float(l.get("ventas_sin_fijar") or 0),
                    "pendiente_entrega_t": float(l.get("pendiente_entrega") or 0), "posicion_precio_t": float(l.get("neto_precio") or 0),
                    "contratos_abiertos": l.get("contratos_abiertos"), "pizarra_usd": pz,
                    "pendiente_entrega_usd": (float(l.get("pendiente_entrega") or 0) * pz) if pz else None,
                    "posicion_precio_usd": (float(l.get("neto_precio") or 0) * pz) if pz else None})
    pos.sort(key=lambda x: (x["cereal"], x["cosecha"] or ""))
    # contratos abiertos: entregas pendientes (liquidación del exportador al entregar) y fijaciones pendientes
    hoy_s = hoy.isoformat()
    idx = {d: i for i, d in enumerate(dias)}
    n = len(dias)
    liq = np.zeros(n); vencidas = 0.0; vencidas_t = 0.0
    fij_mes = defaultdict(float); ent_mes = defaultdict(lambda: {"t": 0.0, "usd": 0.0})
    proximos = []
    for c in E.get("contratos") or []:
        if not c.get("abierto"):
            continue
        tp = float(c.get("t_pendientes") or 0)
        pz = (piz.get(c["cereal"]) or piz.get(GP.REFERENCIA.get(c["cereal"], "")) or {}).get("usd")
        precio = c.get("precio_usd") or pz
        usd = tp * precio if (tp and precio) else 0.0
        fe = (c.get("entrega_hasta") or "")[:10]
        if tp > 0.001:
            if not fe or fe < hoy_s:
                vencidas += usd; vencidas_t += tp
            elif fe in idx:
                liq[idx[fe]] += usd
            if fe:
                m = ent_mes[fe[:7]]; m["t"] += tp; m["usd"] += usd
        sf = float(c.get("t_sin_fijar_pend") or 0) + float(c.get("t_entregado_sin_fijar") or 0)
        ff = (c.get("fijacion_hasta") or fe or "")[:10]
        if sf > 0.001 and ff:
            fij_mes[ff[:7]] += sf
        if tp > 0.001 or sf > 0.001:
            proximos.append({"nro": c.get("nro"), "cereal": c["cereal"], "cosecha": GP.cosecha_txt(c.get("cosecha")), "tipo": c.get("tipo"),
                             "exportador": c.get("exportador"), "entrega_hasta": fe or None, "fijacion_hasta": (c.get("fijacion_hasta") or "")[:10] or None,
                             "t_pendientes": tp, "t_sin_fijar": sf, "precio_usd": c.get("precio_usd"), "usd": usd,
                             "precio_fuente": "contrato" if c.get("precio_usd") else ("pizarra" if pz else None)})
    proximos.sort(key=lambda x: (x["entrega_hasta"] or "9999", -x["usd"]))
    # canje esperado de clientes, por mes de cosecha (al día 15 en el flujo diario)
    cj = E.get("canje") or {}
    canje_mes = defaultdict(lambda: defaultdict(lambda: {"t": 0.0, "usd": 0.0}))
    canje_dia = np.zeros(n)
    for f in cj.get("filas") or []:
        m = f.get("mes")
        if not m:
            continue
        x = canje_mes[m][f["cereal"]]; x["t"] += f.get("t") or 0; x["usd"] += f.get("usd") or 0
        d15 = f"{m}-15"
        if d15 in idx:
            canje_dia[idx[d15]] += f.get("usd") or 0
        elif d15 < (dias[0] if dias else hoy_s):
            canje_dia[0] += f.get("usd") or 0
    clientes = [{k: c.get(k) for k in ("cliente", "plaza", "cereal", "deuda_usd", "parte_granos", "canje_usd", "t")}
                for c in (cj.get("clientes") or [])[:25]]
    meses = sorted(set(list(ent_mes) + list(fij_mes) + list(canje_mes)))
    return {"fuente": "módulo Granos (granos/posiciones.py y cobertura.py): foto del ERP leída " + str(F.get("leido")),
            "aviso": F.get("aviso"), "pizarra": list(piz.values()), "posicion": pos,
            "liquidaciones_dia": liq, "canje_dia": canje_dia, "vencidas_sin_entregar_usd": vencidas, "vencidas_sin_entregar_t": vencidas_t,
            "calendario": [{"mes": m, "entregas_t": ent_mes[m]["t"] if m in ent_mes else 0.0, "entregas_usd": ent_mes[m]["usd"] if m in ent_mes else 0.0,
                            "fijaciones_t": fij_mes.get(m, 0.0),
                            "canje_t": sum(v["t"] for v in canje_mes[m].values()) if m in canje_mes else 0.0,
                            "canje_usd": sum(v["usd"] for v in canje_mes[m].values()) if m in canje_mes else 0.0,
                            "canje_por_cereal": {g: v for g, v in canje_mes[m].items()} if m in canje_mes else {}} for m in meses],
            "contratos": proximos[:80], "clientes_canje": clientes, "canje_total_usd": sum(c.get("canje_usd") or 0 for c in cj.get("clientes") or []),
            "nota": "Informativo: no suma a la caja de hoy ni al saldo bancario. Las liquidaciones de los exportadores se valúan al precio del "
                    "contrato y, si es a fijar, a la pizarra de Rosario del día. El canje de clientes no es caja: cancela deuda con granos, "
                    "que después se venden. Sin precio en la base, el valor queda vacío."}


def detalle(dia: str, tipo: str, signo: str = "") -> dict:
    """Comprobantes detrás de una barra: real (renglones del mayor de bancos), no se dio (desvío por concepto), firme o estimado
    (caja por causa: concepto → contraparte → comprobante, con el porqué)."""
    tipo = tipo or "firme"
    ok = (lambda v: (v or 0) > 0) if signo == "in" else (lambda v: (v or 0) < 0) if signo == "out" else (lambda v: bool(v))   # noqa: E731
    if tipo == "real":
        from tesoreria import servicio as S
        filas = S.q("SELECT cod, fam, sub, SUM(usd), SUM(ars) FROM directo_real3 WHERE fecha=? AND "
                    "(cod LIKE '1.1.01.02.001%' OR cod LIKE '1.1.01.02.002%') GROUP BY cod, fam, sub ORDER BY ABS(SUM(usd)) DESC", (dia,))
        r = _causal()
        nom = {b["cuenta"]: b["nombre"] for b in (r["saldo_inicial"].get("bancos") or [])}
        return {"dia": dia, "tipo": tipo, "signo": signo, "filas": [{"cuenta": c, "banco": nom.get(c, c), "familia": _fam_nombre(f), "comprobante": (s or "").lstrip("T"),
                                                   "sub": _fam_sub(f), "cat": SUB_CAT.get(_fam_sub(f)), "usd": u, "ars": a} for c, f, s, u, a in filas if ok(u)],
                "fuente": "directo_real3: renglones del mayor de las cuentas bancarias de ese día"}
    if tipo == "no_se_dio":
        from tesoreria import caja_multiescala_api as MA
        J = MA._json()
        nombres = {f["id"]: f["nombre"] for f in J.get("filas_def", [])}
        out = []
        for fid, dd in (J.get("proyectado") or {}).items():
            p = (dd or {}).get(dia, 0); rr = ((J.get("real") or {}).get(fid) or {}).get(dia, 0)
            if p or rr:
                out.append({"concepto": nombres.get(fid, fid), "proyectado": p / 100, "real": rr / 100, "no_se_dio": (p - rr) / 100})
        out.sort(key=lambda x: -abs(x["no_se_dio"]))
        return {"dia": dia, "tipo": tipo, "filas": out, "fuente": "caja multiescala: proyección congelada antes de ese día contra el mayor"}
    r = _causal()
    capas = ("cierto", "comprometido") if tipo == "firme" else ("estimado",)
    cert = tipo[2:] if tipo.startswith("c_") else None          # c_firme | c_probable | c_posible: por certeza
    out = []
    for f in r["filas"]:
        if not f.get("banco") or f.get("capa") == "memo":
            continue
        if (cert and CERTEZA.get(f["id"], "posible") != cert) or (not cert and f.get("capa") not in capas):
            continue
        grupos = []
        for g in f.get("hijos") or []:
            gv = (g.get("dias") or {}).get(dia)
            if not ok(gv):
                continue
            docs = [{"nombre": h.get("nombre"), "usd": (h.get("dias") or {}).get(dia), "porque": h.get("porque"),
                     "sub": _sub_doc(f["id"], g.get("nombre"), h.get("nombre"))}
                    for h in (g.get("hijos") or []) if ok((h.get("dias") or {}).get(dia))]
            docs.sort(key=lambda x: -abs(x["usd"] or 0))
            grupos.append({"nombre": g.get("nombre"), "usd": gv, "porque": g.get("porque"), "comprobantes": docs[:40],
                           "sub": _sub_doc(f["id"], g.get("nombre"), None)})
        if not f.get("hijos"):
            v0 = (f.get("dias") or {}).get(dia)
            if ok(v0):
                grupos.append({"nombre": f["nombre"], "usd": v0, "porque": None, "comprobantes": [], "sub": CONCEPTO_SUB.get(f["id"], "otr")})
        if not grupos:
            continue
        grupos.sort(key=lambda x: -abs(x["usd"] or 0))
        sub0 = CONCEPTO_SUB.get(f["id"], "otr")
        out.append({"concepto": f["nombre"], "capa": f["capa"], "usd": sum(g["usd"] or 0 for g in grupos), "grupos": grupos[:60],
                    "sub": sub0, "cat": SUB_CAT.get(sub0)})
    out.sort(key=lambda x: -abs(x["usd"]))
    return {"dia": dia, "tipo": tipo, "filas": out, "fuente": "caja por causa: concepto → contraparte → comprobante"}


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    async def api_flujo(r):
        q = r.query_params
        try:
            t0 = time.time()
            sup = {}
            for k in ("rechazo_cheques", "tasa_descuento_cheques", "tasa_descubierto", "rho_posible"):
                if q.get(k) not in (None, ""):
                    try:
                        sup[k] = float(q.get(k))
                    except ValueError:
                        pass
            d = await run_in_threadpool(servir, q.get("escenario") or "base", q.get("desde") or None, sup or None, q.get("forzar") == "1")
            d["segundos"] = round(time.time() - t0, 1)
            return JSONResponse({"ok": True, **N.limpio(d)})
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    async def api_detalle(r):
        q = r.query_params
        try:
            return JSONResponse({"ok": True, **N.limpio(await run_in_threadpool(detalle, q.get("dia"), q.get("tipo"), q.get("signo") or ""))})
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    async def api_plan(r):
        from pentagono import flujo_plan as FP
        if r.method == "POST":
            if not N.edita(r):
                return N.solo_lectura()
            try:
                b = await r.json()
                return JSONResponse({"ok": True, **N.limpio(await run_in_threadpool(FP.guardar, b.get("palancas") or {}, N.usuario(r)))})
            except Exception as e:  # noqa: BLE001
                return N.err(e)
        return JSONResponse({"ok": True, **N.limpio(FP.parametros())})

    async def api_composicion(r):
        q = r.query_params
        try:
            from pentagono import flujo_composicion as FC
            d = await run_in_threadpool(FC.composicion, q.get("desde"), q.get("hasta") or q.get("desde"), q.get("sub") or "cob_trf",
                                        int(q.get("top") or 15))
            return JSONResponse({"ok": True, **N.limpio(d)})
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    try:
        precalentar()
    except Exception:  # noqa: BLE001
        pass
    return [Route("/api/pentagono/vivo/flujo", api_flujo), Route("/api/pentagono/vivo/flujo/detalle", api_detalle),
            Route("/api/pentagono/vivo/flujo/composicion", api_composicion),
            Route("/api/pentagono/vivo/flujo/plan", api_plan, methods=["GET", "POST"])]
