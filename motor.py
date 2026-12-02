"""Motor del presupuesto de DESAB: de la venta proyectada a los tres estados, mes a mes, por entidad y consolidados.

Cadena de cálculo (cada mes del ejercicio):
  venta por negocio y rubro = base del último ejercicio × (1 + crecimiento) × estacionalidad × escenario
  costo = venta × (1 − margen del rubro)            margen + recargo por plazo y pedido mínimo (palancas)
  bonificaciones = % de la venta de fitosanitarios y semillas; recuperos y otros ingresos = % de la venta
  estructura de cada entidad = dotación × costo por persona + gastos fijos + escalones + gastos variables (% de la venta)
  capital de trabajo con los días de cada mes calendario del ejercicio base (respeta la estacionalidad):
      deudores = días de cobro del mes ÷ 365 × venta de 12 meses; inventario y proveedores igual sobre el costo
  caja = caja anterior + flujo; la deuda bancaria se toma o se cancela para sostener la caja mínima
  EVA (medición oficial, la de Rentabilidad): NOPAT = (EBIT + intereses de clientes + interés implícito de proveedores) × (1 − t);
  capital = capital operativo + crédito de proveedores con costo; EVA = NOPAT − WACC de las fuentes con costo × capital del mes anterior.
  (Desde 09/11/2026: equivale a WACC de todas las fuentes × capital bruto; cada proveedor entra a su costo y ya no hay subsidio.) Parámetros: oficial().

El resultado detallado tiene el mismo formato que base.resultados(): el control compara lo mismo contra lo mismo.
"""
from __future__ import annotations

import copy
import datetime as dt
import math

import numpy as np
import pandas as pd

import base
import config as C

COSTO_PERSONA_REF = 2_400.0   # USD por mes con cargas: sólo para estimar la dotación inicial (a reemplazar por la de RR.HH.)

PALANCAS = {
    # id: (nombre, plazo de implementación en meses, efecto con intensidad 1, unidad, de dónde sale)
    "precio_plazo": ("Lista de precios por plazo (cobrar el plazo)", 2, 1_560_000, "USD/año de margen",
                     "recargo por plazo cobrado sobre la venta de insumos a plazo (central de la 4.6)"),
    "pedido_minimo": ("Pedido mínimo y cargo por pedido chico", 3, 530_000, "USD/año de margen", "motor de mix"),
    "dias_cobro": ("Bajar días de cobro (vencimiento y reclamo)", 6, 10, "días", "matriz vencimiento-reclamo y scoring (4.6)"),
    "dias_inventario": ("Política de stock ABC/XYZ", 6, 15, "días", "menos días de inventario sin tocar el piso (4.6)"),
    "estructura": ("Recorte de estructura por costeo por actividad", 6, 316_600, "USD/año", "actividades sin valor en las áreas"),
    "plazas": ("Formato de tres plazas (General Villegas, Teodelina, Marcos Juárez)", 6, 530_000, "USD/año",
               "convertir las plazas que destruyen valor hace tres ejercicios (motor de mix)"),
    "flexibilidad": ("Estructura flexible (comisiones, tercerización, temporarios)", 9, 0.30, "fracción del fijo de las plazas",
                     "pasa a variable una parte del fijo de las plazas: no cambia el central, achica la pérdida si la venta cae"),
    "mora": ("Crédito y cobranza con scoring", 3, 47_000, "USD/año", "menor pérdida esperada (2.x)"),
    "fiscal": ("Planificación impositiva lícita (4.11)", 4, 170_000, "USD/año de impuesto", "más 0,23 M de saldos a favor una vez"),
    "no_operativo": ("Reasignar capital no operativo", 9, 717_000, "USD de caja una vez",
                     "vender o usar activos que rinden menos que el WACC (4.3)"),
    "automatizacion": ("Automatizar tareas administrativas", 6, 40_000, "USD/año", "inversión 0,20 M (4.8)"),
    "tasa_proveedor": ("Negociar la tasa del proveedor, no los días", 4, 0.01, "tasa anual",
                       "1 pp menos de tasa implícita (contado contra plazo de la lista del proveedor) sobre el crédito con costo: "
                       "baja el costo de la mercadería y el WACC de las fuentes con costo"),
    # desde 09/11/2026 el WACC no tiene primas de tamaño ni de iliquidez: la palanca de tasa es cambiar crédito caro por barato
    "prima_iliquidez": ("Pasar 10 M USD de proveedor caro a préstamo bancario", 12, 0.0059, "WACC",
                        "pagar de contado a los proveedores que cobran 11,1 % en el precio con préstamos en USD al 7 %: "
                        "baja el WACC de las fuentes con costo ≈ 0,59 pp por cada 10 M USD (la fija Finanzas)"),
}
TRES_PLAZAS = ["General Villegas", "Teodelina", "Marcos Juárez"]
ESCENARIO = {"central": 0.0, "p10": -1.2816, "p25": -0.6745, "p75": 0.6745, "p90": 1.2816}


_OFICIAL: dict = {}


def oficial() -> dict:
    """Parámetros de la medición oficial de EVA (Rentabilidad) del último ejercicio cerrado con capital positivo: WACC, kd,
    tasa implícita del proveedor y parte del saldo de proveedores que paga interés (el resto es crédito sin costo)."""
    if not _OFICIAL:
        try:
            import rentabilidad
            f = [x for x in rentabilidad.serie()["filas"] if (x.get("K") or 0) > 0.5 and x.get("wacc") and x.get("proveedores")][-1]
            _OFICIAL.update(w=float(f["wacc"]), wcc=float(f.get("wacc_cc") or f["wacc"]), kd=float(f["kd"]), ip=float(f["i_prov"]),
                            phi=min(1.0, float(f["Dprov"]) / float(f["proveedores"])), ej=f["ej"])
        except Exception:
            _OFICIAL.update(w=0.0749, wcc=0.0749, kd=0.0653, ip=0.0631, phi=0.680, ej=2026)      # EJ26 oficial (capital empleado, 01/12/2026), por si Rentabilidad no está
    return _OFICIAL


def _idx(mes: str, meses: list[str]) -> int:
    """Posición de un mes «AAAA-MM» respecto del primer mes del período (negativa si es anterior: la rampa sigue de un ejercicio al otro)."""
    y, m = map(int, mes.split("-")); y0, m0 = map(int, meses[0].split("-"))
    return (y - y0) * 12 + (m - m0)


def _ramp(sup: dict, pid: str, meses: list[str]) -> np.ndarray:
    """Intensidad de la palanca en cada mes: arranca en «desde» y llega a su intensidad en su plazo de implementación.
    Con «etapas» ([{desde, intensidad}, …], plan por etapas) cada escalón sube desde el nivel anterior con el mismo plazo."""
    p = sup.get("palancas", {}).get(pid) or {}
    pasos = p.get("etapas") or [{"desde": p.get("desde"), "intensidad": p.get("intensidad", 0)}]
    r, prev = np.zeros(len(meses)), 0.0
    for e in sorted(pasos, key=lambda x: x.get("desde") or ""):
        k = float(e.get("intensidad", 0) or 0)
        i0 = _idx(e.get("desde") or meses[0], meses)
        t = np.arange(len(meses)) - i0 + 1
        r += (k - prev) * np.clip(t / max(1, PALANCAS[pid][1]), 0, 1)
        prev = k
    return np.clip(r, 0, None)


def _doce(hist: np.ndarray, per: np.ndarray) -> np.ndarray:
    """Suma móvil de 12 meses de cada mes del período (con 12 meses de historia delante)."""
    s = np.r_[hist, per]
    return np.array([s[i + 1: i + 13].sum() for i in range(len(per))])


def _dias(saldo: np.ndarray, flujo12: np.ndarray) -> list[float]:
    return [round(float(s / f * 365), 1) if f > 0 else 0.0 for s, f in zip(saldo, flujo12)]


def _perfil(saldo: pd.Series, flujo: pd.Series, ej: int, n_ej: int = 3) -> tuple[list[float], dict]:
    """Días de cada mes calendario = promedio de los últimos `n_ej` ejercicios (saldo ÷ flujo de 12 meses × 365), anclado
    al último mes real: el perfil conserva la forma estacional y arranca en el nivel de la apertura (sin saltos)."""
    filas = []
    for e in range(ej - n_ej, ej):
        mm = C.meses_ej(e)
        s = saldo.reindex(mm).values
        f12 = flujo.rolling(12, min_periods=12).sum().reindex(mm).values
        if np.isnan(s).any() or np.isnan(f12).any() or (f12 <= 0).any():
            continue
        filas.append(s / f12 * 365)
    if not filas:
        return [0.0] * 12, {"ejercicios": 0}
    P = np.mean(filas, axis=0)
    ult = C.meses_ej(ej - 1)[-1]
    f12u = flujo.rolling(12, min_periods=12).sum().get(ult, np.nan)
    real_u = saldo.get(ult, np.nan) / f12u * 365 if f12u and f12u > 0 else np.nan
    k = real_u / P[-1] if (P[-1] > 0 and np.isfinite(real_u)) else 1.0
    return [round(float(x), 1) for x in P * k], {"ejercicios": len(filas), "ancla": round(float(k), 3),
                                                  "dias_apertura": round(float(real_u), 1) if np.isfinite(real_u) else None}


# =============================================================== supuestos por defecto (desde lo real)
def supuestos_base(X: dict, ej: int, crecimiento: float = 0.042) -> dict:
    """Presupuesto inicial: el último ejercicio cerrado como base, crecimiento orgánico de la consultoría (+4,2 % el año 1),
    márgenes, tasas y días reales, estructura cuenta por cuenta y dotación estimada. Todo editable."""
    ejb = ej - 1
    df = X["resultados"]
    D = df[df.ej == ejb]
    mb_, mp_ = C.meses_ej(ejb), C.meses_ej(ejb - 1)
    hist = [C.meses_ej(e) for e in (ej - 3, ej - 2, ej - 1)]
    sup = {"ej": ej, "nombre": f"Presupuesto EJ{ej % 100:02d}", "base": f"EJ{ejb % 100:02d} real",
           "creado": dt.datetime.now().isoformat(timespec="seconds"), "escenario": "central", "sd_ventas": 0.146,
           "deriva_usd_pesos": 0.0, "negocios": {}, "estructura": {}, "otros_ingresos": {}, "palancas": {},
           "historia": {"ventas": {}}}
    venta_total = D[D.linea == "Ventas"].usd.sum()
    B = X["balance"]
    serie = lambda m, meses: df[m].groupby("ym").usd.sum().reindex(meses).fillna(0.0).values
    # ---- negocios: venta, margen, estacionalidad y días de cobro de cada mes
    deud = X["deudores"]
    for e in C.NEGOCIOS:
        de = D[D.entidad == e]
        vr = de[de.linea == "Ventas"].groupby("detalle").usd.sum()
        cr = de[de.linea == "Costo de ventas"].groupby("detalle").usd.sum()
        if vr.sum() <= 0:
            continue
        rub = {}
        for r, v in vr.items():
            if v > 0:
                m = 1 + cr.get(r, 0.0) / v
                rub[r] = {"venta": round(float(v)), "crecimiento": crecimiento, "margen": round(float(np.clip(m, -0.05, 0.4)), 4)}
        mv = (df.entidad == e) & (df.linea == "Ventas")
        sh = []
        for mm in hist:
            s = np.clip(serie(mv, mm), 0, None)
            if s.sum() > 0:
                sh.append(s / s.sum())
        est = np.mean(sh, axis=0) if sh else np.full(12, 1 / 12)
        est = est / est.sum()
        vb = np.clip(serie(mv, mb_), 0, None)
        vser = df[mv].groupby("ym").usd.sum().clip(lower=0)
        if e in deud.columns:
            dc, info = _perfil(deud[e], vser, ej)
        else:
            dc, info = [0.0] * 12, {"ejercicios": 0}
        sup["negocios"][e] = {"rubros": rub, "estacionalidad": [round(float(x), 5) for x in est], "tipo": C.TIPO[e],
                              "dias_cobro": dc, "perfil_cobro": info}
        sup["historia"]["ventas"][e] = [round(float(x)) for x in vb]
    # ---- estructura por entidad: dotación + cuentas
    vend = X["vendedores"].reindex(mb_).mean() if len(X["vendedores"]) else pd.Series(dtype=float)
    G = D[D.linea == "Gastos"]
    for e in C.ENTIDADES:
        g = G[G.entidad == e]
        if g.empty:
            continue
        ven_e = D[(D.entidad == e) & (D.linea == "Ventas")].usd.sum()
        base_var = "ventas_entidad" if (C.TIPO[e] != "area" and ven_e > 0) else "ventas_total"
        den = ven_e if base_var == "ventas_entidad" else venta_total
        sueldos = -g[g.sueldo].usd.sum()
        dot = []
        if sueldos > 0:
            n_tot = max(1, round(sueldos / (COSTO_PERSONA_REF * 13)))
            nom = {"plaza": "Personal de la plaza (comercial, administración y depósito)",
                   "negocio": "Personal operativo y administrativo", "area": "Personal del área"}[C.TIPO[e]]
            dot.append({"puesto": nom, "personas": n_tot, "costo_mes": round(sueldos / (13 * n_tot)), "capa": "fijo",
                        "fuente": f"estimado: sueldos y cargas EJ{ejb % 100} ÷ {COSTO_PERSONA_REF:,.0f} USD/mes por persona (validar con RR.HH.)"})
        lineas = []
        for (cta, det, capa), s in g[~g.sueldo].groupby(["cuenta", "detalle", "capa"]).usd.sum().items():
            if abs(s) < 1:
                continue
            tipo = C.CAPA_PRESUPUESTO.get(capa, "fijo")
            l = {"cuenta": cta, "detalle": det, "capa": capa, "tipo": tipo, "real_base": round(float(s))}
            if tipo == "variable":
                l["pct"] = round(float(s / den), 6) if den else 0.0
                l["base"] = base_var
            else:
                l["anual"] = round(float(s))
            lineas.append(l)
        sup["estructura"][e] = {"dotacion": dot, "sueldos_base": round(float(-sueldos)), "lineas": lineas, "base_variable": base_var,
                                "vendedores_erp": int(round(vend.get(e, 0))) if C.TIPO[e] == "plaza" else 0}
    # ---- recuperos y otros ingresos (no bonificaciones) como % de la venta total; bonificaciones como % de fito + semillas
    O = D[(D.linea == "Bonificaciones y recuperos") & (D.detalle != "Bonificaciones de proveedores")]
    for e, s in O.groupby("entidad").usd.sum().items():
        sup["otros_ingresos"][e] = round(float(s / venta_total), 6)
    fs = D[(D.linea == "Ventas") & D.detalle.isin(["Fitosanitarios", "Semillas"]) & D.entidad.isin(list(C.PLAZAS))].usd.sum()
    bon = D[D.detalle == "Bonificaciones de proveedores"].usd.sum()
    sup["bonif_pct_fs"] = round(float(bon / fs), 5) if fs else 0.0
    sup["bonif_calendario"] = calendario_bonificaciones(df, ej)
    # ---- capital de trabajo: días de cada mes calendario del ejercicio base
    mins = (df.linea == "Costo de ventas") & (df.entidad != "Granos")
    mtot = df.linea == "Costo de ventas"
    cib, cip = -serie(mins, mb_), -serie(mins, mp_)
    ctb, ctp = -serie(mtot, mb_), -serie(mtot, mp_)
    ci_s = -df[mins].groupby("ym").usd.sum()
    ct_s = -df[mtot].groupby("ym").usd.sum()
    di, ii = _perfil(B["Bienes de cambio"], ci_s, ej)
    dp, ip = _perfil(B["Deudas comerciales"], ct_s, ej)
    sup["capital_trabajo"] = {
        "dias_inventario": di, "dias_proveedores": dp, "perfil_inventario": ii, "perfil_proveedores": ip,
        "nota": "días de cada mes calendario: promedio de los últimos tres ejercicios (saldo real ÷ costo de 12 meses × 365), "
                "anclado al último cierre real. Inventario sobre el costo de insumos; proveedores sobre el costo total. "
                "Las palancas restan días a este perfil."}
    sup["historia"]["costo_insumos"] = [round(float(x)) for x in cib]
    sup["historia"]["costo_total"] = [round(float(x)) for x in ctb]
    E = X["er"].reindex(mb_)
    am = -float(E.Amortizaciones.sum())
    rf = D[D.linea == "Resultados financieros"]
    int_cli = rf[rf.cuenta.str.startswith(("4.1.01.04", "4.1.01.10", "4.1.05.03"))].usd.sum()
    ap = B.loc[mb_[-1]]
    sup["bienes_uso"] = {"amortizacion_anual": round(am), "capex": [round(am / 12)] * 12,
                         "nota": "inversión de reposición = amortización (mantener la capacidad instalada)"}
    sup["finanzas"] = {"wacc": C.WACC, "wacc_cc": C.WACC_CON_COSTO, "tasa_impuesto": C.TASA_IMPUESTO, "tasa_deuda": C.KD_PESOS, "tasa_colocacion": 0.03,
                       "caja_minima": C.CAJA_MINIMA, "linea": C.LINEA_COMPROMETIDA, "dividendos": 0.0,
                       "intereses_clientes_pct": round(float(int_cli / venta_total), 5) if venta_total else 0.0,
                       "diferencia_cambio_anual": -184_000,
                       "impuesto_pago_mes": f"{ej - 1}-11",
                       "impuesto_a_pagar": round(float(max(-E["Impuesto a las ganancias"].sum(), 0))),
                       "nota": "sin rentas de la macro (tenencia, licuación, remedición): sólo la pérdida recurrente de cambio de la 4.4"}
    sup["apertura"] = {k: round(float(ap[k])) for k in C.ACTIVO + C.PASIVO + ["Patrimonio neto"]}
    sup["apertura_mes"] = mb_[-1]
    return sup


def calendario_bonificaciones(df: pd.DataFrame, ej: int, n_ej: int = 3) -> list[float]:
    """Parte del año que se registra en cada mes: promedio de los últimos `n_ej` ejercicios. Las bonificaciones de proveedores
    se liquidan en bloque (junio, febrero-marzo, septiembre) y julio revierte la provisión de junio: repartirlas por la venta
    del mes haría ver desvíos que son sólo de calendario."""
    b = df[df.detalle == "Bonificaciones de proveedores"].groupby("ym").usd.sum()
    filas = []
    for e in range(ej - n_ej, ej):
        x = b.reindex(C.meses_ej(e)).fillna(0.0).values
        if x.sum() > 0:
            filas.append(x / x.sum())
    return [round(float(v), 5) for v in np.mean(filas, axis=0)] if filas else None


# =============================================================== cálculo
def _mes(base_: np.ndarray, mensual: list | None) -> np.ndarray:
    """Reemplaza los meses cargados a mano (lista de 12, None = el mes sigue la fórmula)."""
    x = np.array(np.broadcast_to(base_, (12,)), float)
    for i, v in enumerate(mensual or []):
        if v is not None and i < 12:
            x[i] = float(v)
    return x


def calcular(sup: dict, detalle: bool = True, choque: dict | None = None) -> dict:
    """Presupuesto mensual. `choque` (Monte Carlo): {'ventas': {ent: factor}, 'margen': pp, 'cobro': factor, 'prov': factor}."""
    ej = sup["ej"]; M = C.meses_ej(ej); n = 12
    ch = choque or {}
    sdv = sup.get("sd_ventas", 0.146)
    z = ESCENARIO.get(sup.get("escenario", "central"), 0.0)
    f_esc = math.exp(z * sdv)
    deriva = (1 + sup.get("deriva_usd_pesos", 0.0)) ** (np.arange(n) / 12)
    R = {k: _ramp(sup, k, M) for k in PALANCAS}
    filas = []

    def fila(ent, linea, det, cta, capa, vals, sueldo=False):
        if detalle:
            for i, x in enumerate(np.broadcast_to(vals, (n,))):
                if x:
                    filas.append((M[i], ent, linea, det, cta, capa, float(x), sueldo))

    # ---------- venta y margen
    V, COS, FS, FERT = {}, {}, {}, {}
    plazas_ins = sum(r["venta"] for ne in sup["negocios"].values() if ne["tipo"] == "plaza" for r in ne["rubros"].values()) or 1
    up_pp = PALANCAS["precio_plazo"][2] / plazas_ins
    pm_pp = PALANCAS["pedido_minimo"][2] / plazas_ins
    for e, ne in sup["negocios"].items():
        est = np.array(ne["estacionalidad"], float)
        fv = f_esc * ch.get("ventas", {}).get(e, 1.0)
        V[e], COS[e], FS[e], FERT[e] = (np.zeros(n) for _ in range(4))
        for r, rr in ne["rubros"].items():
            v = rr["venta"] * (1 + rr.get("crecimiento", 0)) * est * fv
            m = rr["margen"] + ch.get("margen", 0.0)
            # partidas editadas mes a mes (None = sigue la fórmula): venta en USD del escenario central y margen sobre la venta
            if rr.get("venta_mensual"):
                v = _mes(v, [None if x is None else x * fv for x in rr["venta_mensual"]])
            if rr.get("margen_mensual"):
                m = _mes(np.full(n, m), [None if x is None else x + ch.get("margen", 0.0) for x in rr["margen_mensual"]])
            if ne["tipo"] == "plaza":
                m = m + up_pp * R["precio_plazo"] + pm_pp * R["pedido_minimo"]
                # acortar el crédito cuesta venta: parte de la demanda compra por el plazo (supuesto del plan, 0 si no se cargó)
                v = v * (1 - sup.get("elasticidad_cobro", 0.0) * R["dias_cobro"])
            c = -v * (1 - m)
            V[e] += v; COS[e] += c
            if r in ("Fitosanitarios", "Semillas"):
                FS[e] += v
            if r == "Fertilizantes":
                FERT[e] += v
            fila(e, "Ventas", r, "", "", v); fila(e, "Costo de ventas", r, "", "", c)
    VT = sum(V.values()); CT = sum(COS.values())
    fs_tot = sum(FS.values())
    bon_tot = sup.get("bonif_pct_fs", 0.0) * fs_tot
    cal = sup.get("bonif_calendario")
    if cal:   # el total del año sigue a la venta de fito y semillas; el mes, al calendario real en que el proveedor las liquida
        bon_tot = bon_tot.sum() * np.array(cal, float)
    BON = {}
    fs_anual = {e: FS[e].sum() for e in sup["negocios"]}; fs_t = sum(fs_anual.values()) or 1.0
    for e in sup["negocios"]:
        BON[e] = bon_tot * (fs_anual[e] / fs_t) if cal else bon_tot * np.divide(FS[e], fs_tot, out=np.zeros(n), where=fs_tot > 0)
        fila(e, "Bonificaciones y recuperos", "Bonificaciones de proveedores", "4.1.06.01", "", BON[e])
    OI = {}
    for e, p in sup.get("otros_ingresos", {}).items():
        OI[e] = p * VT
        fila(e, "Bonificaciones y recuperos", "Recuperos y servicios", "", "", OI[e])

    # ---------- estructura
    GAS, FIJ, VAR, SUE = ({e: np.zeros(n) for e in C.ENTIDADES} for _ in range(4))
    AM = np.zeros(n); OIO = np.zeros(n); DOT = {}
    flex = PALANCAS["flexibilidad"][2] * R["flexibilidad"]          # fracción del fijo de plazas que pasa a variable
    for e, es in sup.get("estructura", {}).items():
        por_ent = es.get("base_variable") == "ventas_entidad" and e in V
        sigue = ch.get("ventas", {}).get(e, 1.0) if ch else 1.0      # el variable de la plaza sigue a su venta
        pers = 0
        for d in es.get("dotacion", []):
            pm = _mes(np.full(n, float(d["personas"])), d.get("personas_mensual"))
            c = -pm * d["costo_mes"] * 13 / 12 * deriva
            if C.TIPO.get(e) == "plaza":
                c = c * (1 - flex) + c * flex * sigue
            GAS[e] += c; FIJ[e] += c; SUE[e] += c
            pers += d["personas"]
            fila(e, "Gastos", d["puesto"], "", "GF", c, sueldo=True)
        DOT[e] = pers
        for l in es.get("lineas", []):
            capa = l["capa"]
            if l["tipo"] == "variable":
                pct = _mes(np.full(n, l.get("pct", 0.0)), l.get("pct_mensual"))
                x = pct * (V[e] if (por_ent and l.get("base") == "ventas_entidad") else VT)
            else:
                x = l.get("anual", 0.0) / 12 * (deriva if capa in ("GF", "GO") else np.ones(n))
                if C.TIPO.get(e) == "plaza" and capa in ("GF", "GO"):
                    x = x * (1 - flex) + x * flex * sigue
                x = _mes(x, l.get("mensual"))
            fila(e, "Gastos", l["detalle"], l["cuenta"], capa, x)
            if capa == "AM":
                AM += x
            elif capa in ("CI", "OI"):
                OIO += x
            else:
                GAS[e] += x
                (VAR if l["tipo"] == "variable" else FIJ)[e] += x

    def ahorro(ents: list[str], monto_anual: float, nombre: str, rampa: np.ndarray):
        tot = sum(-FIJ[e].sum() for e in ents) or 1
        for e in ents:
            a = monto_anual / 12 * rampa * (-FIJ[e].sum() / tot)
            GAS[e] += a; FIJ[e] += a
            fila(e, "Gastos", f"Palanca: {nombre}", "", "GF", a)
    if R["estructura"].any():
        ahorro([e for e in C.AREAS if e in sup.get("estructura", {}) and FIJ[e].sum() < 0], PALANCAS["estructura"][2],
               "recorte por costeo por actividad", R["estructura"])
    if R["plazas"].any():
        ahorro([e for e in TRES_PLAZAS if e in sup.get("estructura", {})], PALANCAS["plazas"][2], "formato de tres plazas", R["plazas"])
    if R["automatizacion"].any():
        ahorro(["Dirección y administración"], PALANCAS["automatizacion"][2], "automatización administrativa", R["automatizacion"])
    if R["mora"].any():
        ahorro(["Créditos y cobranzas"], PALANCAS["mora"][2], "menor pérdida por mora", R["mora"])
    # topes de estructura por entidad (salen del optimizador o se cargan a mano): ahorro anual con su rampa y el costo de salida
    for e, aj in (sup.get("ajustes_estructura") or {}).items():
        monto = float(aj.get("monto_anual", 0) or 0)
        if not monto or e not in GAS:
            continue
        i0 = _idx(aj["desde"], M) if aj.get("desde") else 0
        rampa = np.clip((np.arange(n) - i0 + 1) / max(1, int(aj.get("plazo", 3))), 0, 1)
        a = monto / 12 * rampa
        GAS[e] += a; FIJ[e] += a
        fila(e, "Gastos", "Ajuste al tope de estructura", "", "GF", a)
        salida = -float(aj.get("costo_salida", 0) or 0)
        if salida and 0 <= i0 < n:  # la indemnización se paga en el mes del ajuste (si cae en otro ejercicio, ya se pagó)
            x = np.zeros(n); x[i0] = salida
            GAS[e] += x
            fila(e, "Gastos", "Indemnizaciones del ajuste (una vez)", "", "GO", x)
        if aj.get("personas"):
            DOT[e] = max(DOT.get(e, 0) - int(aj["personas"]), 0)
    bu = sup.get("bienes_uso", {})
    capex = np.array(bu.get("capex", [0] * 12), float) + (200_000 / 6) * ((R["automatizacion"] > 0) & (np.cumsum(R["automatizacion"] > 0) <= 6))
    if not AM.any():
        AM = -bu.get("amortizacion_anual", 0.0) / 12 * np.ones(n)
        fila("Amortizaciones centrales", "Gastos", "Amortización de bienes de uso", "", "AM", AM)
    EST = sum(GAS.values())

    # ---------- capital de trabajo (días de cada mes calendario × flujo de 12 meses)
    fin = sup["finanzas"]; ct = sup["capital_trabajo"]; ap = sup["apertura"]; hv = sup["historia"]
    # las palancas de días bajan el perfil en proporción: 10 días sobre los 126 de cobro y 15 sobre los 73 de inventario de la
    # base de la consultoría (3.8), o sea −8 % y −20 % en cada mes (restar días fijos vaciaría los meses de saldo bajo)
    baja_cobro = PALANCAS["dias_cobro"][2] / 126.0
    baja_inv = PALANCAS["dias_inventario"][2] / 73.0
    DEU = {}
    for e, ne in sup["negocios"].items():
        v12 = _doce(np.array(hv["ventas"].get(e, [0] * 12), float), V[e])
        d = np.array(ne["dias_cobro"], float) * ch.get("cobro", 1.0) * (1 - R["dias_cobro"] * baja_cobro)
        DEU[e] = np.maximum(d, 0) / 365 * v12
    deud = sum(DEU.values())
    ci12 = _doce(np.array(hv["costo_insumos"], float), -sum(COS[e] for e in COS if e != "Granos"))
    ct12 = _doce(np.array(hv["costo_total"], float), -CT)
    d_inv = np.array(ct["dias_inventario"], float) * (1 - R["dias_inventario"] * baja_inv)
    inv = np.maximum(d_inv, 0) / 365 * ci12
    prov = np.array(ct["dias_proveedores"], float) * ch.get("prov", 1.0) / 365 * ct12
    # reforecast: hasta el último mes real los saldos son los del ERP; después, el capital de trabajo real que excede al plan
    # se lleva al plan en `cierre_brecha` meses (si la empresa cumple los días del plan)
    RE = sup.get("real") or {}
    kr = M.index(RE["hasta"]) if RE.get("hasta") in M else -1
    rb = RE.get("balance") or {}
    otras = ap["Otras deudas"] * np.ones(n)
    if kr >= 0:
        cierre = max(1, int(RE.get("cierre_brecha", 4))); recupera = float(RE.get("recupera_brecha", 1.0))   # fracción del exceso que se recupera
        for arr, col in ((deud, "Créditos por ventas"), (inv, "Bienes de cambio"), (prov, "Deudas comerciales")):
            gap = rb[M[kr]][col] - arr[kr]
            for i in range(n):
                arr[i] = rb[M[i]][col] if i <= kr else arr[i] + gap * (1 - recupera * min(1.0, (i - kr) / cierre))
        otras[:] = rb[M[kr]]["Otras deudas"]
        for i in range(kr + 1):
            otras[i] = rb[M[i]]["Otras deudas"]
    compras = -CT + (inv - np.r_[ap["Bienes de cambio"], inv[:-1]])
    # tasa del proveedor: lo que baja la tasa implícita sobre el crédito con costo del mes anterior sale del costo de la mercadería
    PO = oficial()
    d_ip = PALANCAS["tasa_proveedor"][2] * R["tasa_proveedor"]
    ah_prov = d_ip / 12 * PO["phi"] * np.r_[ap["Deudas comerciales"], prov[:-1]]
    # pagar antes que el perfil base es comprar a precio de contado: se ahorra la tasa implícita sobre el crédito que se deja de usar
    # (pagar después la cuesta). Sólo si el plan cargó el perfil base de días de proveedores.
    pp_prov = np.zeros(n)
    if ct.get("dias_proveedores_base"):
        dif = (np.array(ct["dias_proveedores_base"], float) * ch.get("prov", 1.0) / 365 * ct12) - prov
        pp_prov = (PO["ip"] - d_ip) / 12 * PO["phi"] * np.r_[0.0, dif[:-1]]
    ci_e = {e: -COS[e].sum() for e in COS if e not in ("Granos", "Combustibles")}
    for x_, nom in ((ah_prov, "Menor tasa implícita de proveedores"), (pp_prov, "Pago anticipado a proveedores (precio de contado)")):
        if not x_.any():
            continue
        CT = CT + x_             # a cada negocio por su costo de insumos (granos y combustibles no tienen ese crédito)
        for e, x in ci_e.items():
            a = x_ * x / (sum(ci_e.values()) or 1.0)
            COS[e] = COS[e] + a
            fila(e, "Costo de ventas", nom, "", "", a)

    # ---------- resultado, impuestos, caja y deuda (mes a mes)
    MB = VT + CT
    BONT = sum(BON.values()) + sum(OI.values())
    EBITDA = MB + BONT + OIO + EST
    EBIT = EBITDA + AM
    INT_CLI = fin.get("intereses_clientes_pct", 0.0) * VT
    for i in range(kr + 1):          # meses reales: EBIT económico (costo kardex); los intereses a clientes ya están en lo real
        EBIT[i] = RE["er"][M[i]]["EBIT"]; INT_CLI[i] = 0.0
    DIFC = fin.get("diferencia_cambio_anual", 0.0) / 12 * np.ones(n)
    t = fin["tasa_impuesto"]
    caja, deuda, pn, interes, imp, imp_pag, fisc, bu_net, otros_cr, invers, div = (np.zeros(n) for _ in range(11))
    c0, d0, p0 = ap["Disponibilidades"], ap["Deudas financieras"], ap["Patrimonio neto"]
    f0, b0, o0, i0 = ap["Deudas fiscales"], ap["Bienes de uso netos"], ap["Otros créditos"], ap["Inversiones"]
    deu_prev, prov_prev, inv_p = ap["Créditos por ventas"], ap["Deudas comerciales"], ap["Bienes de cambio"]
    fiscal_ahorro = PALANCAS["fiscal"][2] * R["fiscal"] / 12
    primer_fiscal = np.diff(np.r_[0.0, (R["fiscal"] > 0).astype(float)]) > 0
    caja_una_vez = 230_000 * primer_fiscal * (R["fiscal"].max() if R["fiscal"].any() else 0)
    desinv = PALANCAS["no_operativo"][2] * np.diff(np.r_[0.0, R["no_operativo"]])
    for i in range(n):
        interes[i] = -(d0 * fin["tasa_deuda"] / 12) + max(c0 - fin["caja_minima"], 0) * fin["tasa_colocacion"] / 12
        rai = EBIT[i] + INT_CLI[i] + DIFC[i] + interes[i]
        imp[i] = -t * rai + fiscal_ahorro[i]
        imp_pag[i] = fin.get("impuesto_a_pagar", 0.0) if M[i] == fin.get("impuesto_pago_mes") else 0.0
        f1 = f0 - imp[i] - imp_pag[i]
        rn = rai + imp[i]
        dm = fin.get("dividendos_mensual")       # el plan puede fijar el dividendo de cada mes (None = el anual ÷ 12)
        div[i] = dm[i] if dm and dm[i] is not None else fin.get("dividendos", 0.0) / 12
        b1 = b0 + capex[i] + AM[i]
        i1 = max(i0 - desinv[i], 0.0)
        o1 = o0 - caja_una_vez[i]
        flujo = (rn - AM[i] - (deud[i] - deu_prev) - (inv[i] - inv_p) + (prov[i] - prov_prev) + (f1 - f0)
                 - capex[i] + (i0 - i1) + (o0 - o1) - div[i])
        pre = c0 + flujo
        if pre < fin["caja_minima"]:
            d1, c1 = d0 + fin["caja_minima"] - pre, fin["caja_minima"]
        else:
            cancelar = min(d0, pre - fin["caja_minima"])
            d1, c1 = d0 - cancelar, pre - cancelar
        p1 = p0 + rn - div[i]
        if i <= kr:                  # mes real: el saldo es el del balance del ERP
            b = rb[M[i]]
            c1, d1, p1, f1 = b["Disponibilidades"], b["Deudas financieras"], b["Patrimonio neto"], b["Deudas fiscales"]
            b1, o1, i1 = b["Bienes de uso netos"], b["Otros créditos"], b["Inversiones"]
        caja[i], deuda[i], pn[i], fisc[i], bu_net[i], otros_cr[i], invers[i] = c1, d1, p1, f1, b1, o1, i1
        c0, d0, p0, f0, b0, o0, i0 = c1, d1, p1, f1, b1, o1, i1
        deu_prev, prov_prev, inv_p = deud[i], prov[i], inv[i]
    RN = EBIT + INT_CLI + DIFC + interes + imp
    fila("Corporativo", "Resultados financieros", "Intereses cobrados a clientes", "", "RF", INT_CLI)
    fila("Corporativo", "Resultados financieros", "Diferencia de cambio recurrente", "", "RF", DIFC)
    fila("Corporativo", "Resultados financieros", "Intereses bancarios netos", "", "RF", interes)
    fila("Corporativo", "Impuesto a las ganancias", "Impuesto devengado", "", "IG", imp)
    Bal = pd.DataFrame({"Disponibilidades": caja, "Créditos por ventas": deud, "Otros créditos": otros_cr, "Bienes de cambio": inv,
                        "Bienes de uso netos": bu_net, "Inversiones": invers, "Deudas comerciales": prov, "Deudas financieras": deuda,
                        "Deudas fiscales": fisc, "Otras deudas": otras, "Patrimonio neto": pn}, index=M)
    Bal["Activo"] = Bal[C.ACTIVO].sum(axis=1); Bal["Pasivo"] = Bal[C.PASIVO].sum(axis=1)
    Bal["Diferencia"] = Bal.Activo - Bal.Pasivo - Bal["Patrimonio neto"]
    # ---------- EVA
    capf = lambda b: (b["Créditos por ventas"] + b["Bienes de cambio"] + b["Otros créditos"] + b["Bienes de uso netos"] + b["Inversiones"]
                      - b["Deudas comerciales"] - b["Deudas fiscales"] - b["Otras deudas"])
    ip = PO["ip"] - d_ip                                       # tasa del proveedor y WACC de cada mes, con sus palancas
    w = PO["wcc"] - PALANCAS["prima_iliquidez"][2] * R["prima_iliquidez"]   # capital = operativo + proveedores con costo → WACC de fuentes con costo
    cap_n = capf(Bal).values                                  # capital neto de todo el crédito de proveedores
    dprov = PO["phi"] * Bal["Deudas comerciales"].values       # crédito de proveedores que paga interés implícito: es deuda
    cap = cap_n + dprov
    dprov_prev = np.r_[PO["phi"] * float(ap["Deudas comerciales"]), dprov[:-1]]
    cap_prev = np.r_[capf(ap), cap_n[:-1]] + dprov_prev
    imp_prov = ip / 12 * dprov_prev * (1 - t)                  # el interés implícito sale del costo de la mercadería
    subsidio = 0.0 * dprov_prev                                # sin subsidio: cada proveedor entra a su costo (09/11/2026)
    nopat = (EBIT + INT_CLI) * (1 - t) + imp_prov
    cargo = w / 12 * cap_prev - subsidio
    eva = nopat - cargo
    out = {"meses": M, "ventas": VT, "eva": eva, "eva_anual": float(eva.sum()), "caja": caja, "deuda": deuda, "pn": pn,
           "ebit": EBIT, "rn": RN, "capital": cap, "capital_neto": cap_n, "estructura": EST, "dotacion": DOT, "int_cli": INT_CLI,
           "subsidio": subsidio, "interes_proveedores": imp_prov, "wacc_mes": w, "ip_mes": ip,
           "cargo_ebit": (cargo - imp_prov) / (1 - t)}           # EBIT + intereses de clientes que hace falta para EVA = 0
    if not detalle:
        return out
    if kr >= 0:                      # meses reales: los renglones del ERP (con el ajuste a costo kardex) reemplazan a los del plan
        filas = [f for f in filas if f[0] > M[kr]] + [tuple(f) for f in RE.get("filas", [])]
    df = pd.DataFrame(filas, columns=["ym", "entidad", "linea", "detalle", "cuenta", "capa", "usd", "sueldo"])
    df["ej"] = ej
    E = base.er_consolidado(df).reindex(M).fillna(0.0)
    F = base.flujo(E, pd.concat([pd.DataFrame([ap], index=[sup["apertura_mes"]]), Bal])).reindex(M)
    out.update(resultados=df, er=E, balance=Bal, flujo=F, nopat=nopat, cargo=cargo, compras=compras, oficial=PO,
               cobranzas=VT - (deud - np.r_[ap["Créditos por ventas"], deud[:-1]]),
               pagos_proveedores=compras - (prov - np.r_[ap["Deudas comerciales"], prov[:-1]]),
               deudores_ent=DEU, ventas_ent=V, costo_ent=COS, gastos_ent=GAS, fijo_ent=FIJ, variable_ent=VAR,
               sueldos_ent=SUE, fs_ent=FS, fert_ent=FERT, impuesto_pagado=imp_pag, capex=capex, rampas=R)
    out["indicadores"] = indicadores(out, sup)
    out["entidades"] = eva_entidades(out, sup)
    return out


# =============================================================== indicadores y EVA por entidad
def indicadores(o: dict, sup: dict) -> pd.DataFrame:
    B = o["balance"]; E = o["er"]
    I = pd.DataFrame(index=o["meses"])
    I["caja"] = B.Disponibilidades
    I["liq_acida"] = (B.Disponibilidades + B["Créditos por ventas"]) / (B["Deudas comerciales"] + B["Deudas financieras"])
    I["pct_proveedores"] = B["Deudas comerciales"] / (B["Deudas comerciales"] + B["Deudas financieras"] + B["Patrimonio neto"])
    I["apalancamiento"] = (B["Deudas comerciales"] + B["Deudas financieras"]) / B["Patrimonio neto"]
    I["uso_linea"] = B["Deudas financieras"] / sup["finanzas"]["linea"]
    I["estructura_venta"] = -E["Estructura total"].sum() / E.Ventas.sum()
    I["eva"] = o["eva"]; I["capital"] = o["capital"]
    return I


def eva_entidades(o: dict, sup: dict) -> pd.DataFrame:
    """EBIT y EVA del ejercicio por negocio con la estructura central repartida por su criterio, y la estructura de cada área."""
    df = o["resultados"]
    t = sup["finanzas"]["tasa_impuesto"]; PO = oficial()
    w, ip = float(np.mean(o.get("wacc_mes", PO["wcc"]))), float(np.mean(o.get("ip_mes", PO["ip"])))   # con las palancas de tasa
    neg = list(sup["negocios"])
    s_ = lambda d, e: float(np.sum(d.get(e, 0)))
    drv = {"ventas": {e: s_(o["ventas_ent"], e) for e in neg}, "costo": {e: -s_(o["costo_ent"], e) for e in neg},
           "margen": {e: s_(o["ventas_ent"], e) + s_(o["costo_ent"], e) for e in neg},
           "fs": {e: s_(o["fs_ent"], e) for e in neg}, "fert": {e: s_(o["fert_ent"], e) for e in neg},
           "deuda": {e: float(np.mean(o["deudores_ent"][e])) for e in neg},
           "sueldos": {e: -s_(o["sueldos_ent"], e) for e in neg},
           "ventas_insumos": {e: (s_(o["ventas_ent"], e) if sup["negocios"][e]["tipo"] == "plaza" else 0.0) for e in neg}}
    for k, d in drv.items():
        s = sum(max(v, 0) for v in d.values()) or 1
        drv[k] = {e: max(v, 0) / s for e, v in d.items()}
    op = df[~df.linea.isin(["Resultados financieros", "Impuesto a las ganancias"])]
    res = op.groupby(["entidad", "linea"]).usd.sum().unstack().fillna(0.0)
    filas = []
    cargo_area = {e: 0.0 for e in neg}
    for a, crit in C.AREAS.items():
        if a not in res.index:
            continue
        x = float(res.loc[a].sum())
        for e in neg:
            cargo_area[e] += x * drv[crit][e]
        filas.append({"entidad": a, "tipo": "area", "criterio": C.CRITERIO_TXT.get(crit, crit), "resultado": x,
                      "estructura_propia": -float(np.sum(o["gastos_ent"].get(a, 0))), "fijo_propio": -float(np.sum(o["fijo_ent"].get(a, 0))),
                      "variable_propio": -float(np.sum(o["variable_ent"].get(a, 0))), "dotacion": o["dotacion"].get(a, 0)})
    # capital por negocio: deudores propios; inventario y proveedores por el costo de insumos (granos no tiene stock de
    # insumos ni proveedores de insumos); el resto (otros créditos, bienes de uso, deudas fiscales y otras) por la venta
    # Combustibles: stock 0,2 M (ROIC por plaza) y 15 días de proveedores (supuesto: la petrolera no financia como Corteva)
    Bm = o["balance"].mean()
    ins = {e: (-s_(o["costo_ent"], e) if e not in ("Granos", "Combustibles") else 0.0) for e in neg}
    s_ins = sum(ins.values()) or 1
    resto = (Bm["Otros créditos"] + Bm["Bienes de uso netos"] + Bm["Inversiones"] - Bm["Deudas fiscales"] - Bm["Otras deudas"])
    comb_bc, comb_dc = 199_000.0, (-s_(o["costo_ent"], "Combustibles") * 15 / 365 if "Combustibles" in neg else 0.0)
    for e in neg:
        r = res.loc[e] if e in res.index else pd.Series(dtype=float)
        ven = float(r.get("Ventas", 0)); mb = ven + float(r.get("Costo de ventas", 0))
        con = mb + float(r.get("Bonificaciones y recuperos", 0)) + float(r.get("Gastos", 0))
        ebit = con + cargo_area[e]
        if e == "Combustibles":
            ctr = comb_bc - comb_dc
        else:
            ctr = (Bm["Bienes de cambio"] - comb_bc - (Bm["Deudas comerciales"] - comb_dc)) * ins[e] / s_ins
        # el crédito de proveedores con costo es deuda del negocio que compra (Combustibles: la petrolera no financia con interés)
        dp_e = 0.0 if e in ("Granos", "Combustibles") else PO["phi"] * (Bm["Deudas comerciales"] - comb_dc) * ins[e] / s_ins
        cap_e = float(np.mean(o["deudores_ent"][e])) + ctr + resto * drv["ventas"][e] + dp_e
        icli = float(np.sum(o["int_cli"])) * drv["deuda"][e]        # intereses cobrados a clientes: según lo que financia cada negocio
        iprov = ip * dp_e * (1 - t)
        nop = (ebit + icli) * (1 - t) + iprov
        cargo_e = w * cap_e
        filas.append({"entidad": e, "tipo": sup["negocios"][e]["tipo"], "ventas": ven, "margen_bruto": mb, "contribucion": con,
                      "estructura_central": cargo_area[e], "ebit": ebit, "intereses_clientes": icli, "capital": cap_e, "roic": nop / cap_e if cap_e > 0 else None,
                      "interes_proveedores": iprov, "cargo": cargo_e, "cargo_ebit": (cargo_e - iprov) / (1 - t),
                      "eva": nop - cargo_e, "dotacion": o["dotacion"].get(e, 0),
                      "estructura_propia": -float(np.sum(o["gastos_ent"].get(e, 0))), "fijo_propio": -float(np.sum(o["fijo_ent"].get(e, 0))),
                      "variable_propio": -float(np.sum(o["variable_ent"].get(e, 0)))})
    return pd.DataFrame(filas)


# =============================================================== Monte Carlo (apetito de riesgo del año)
def montecarlo(sup: dict, n: int = 500, semilla: int = 7) -> dict:
    """Futuros posibles del año: venta (factor común + propio de cada negocio, desvío histórico ±14,6 %), margen (±0,6 pp),
    días de cobro (±10 %) y de proveedores (±8 %). La estructura fija no se mueve; la variable sigue a la venta."""
    rng = np.random.default_rng(semilla)
    sd = sup.get("sd_ventas", 0.146)
    neg = list(sup["negocios"])
    s0 = copy.deepcopy(sup); s0["escenario"] = "central"
    sc, si = sd * 0.85, sd * 0.5
    res = []
    for _ in range(n):
        comun = rng.normal(0, sc); idio = rng.normal(0, si, len(neg))
        ch = {"ventas": {e: math.exp(comun + idio[k] - 0.5 * (sc ** 2 + si ** 2)) for k, e in enumerate(neg)},
              "margen": rng.normal(0, 0.006), "cobro": max(0.6, rng.normal(1, 0.10)), "prov": max(0.6, rng.normal(1, 0.08))}
        o = calcular(s0, detalle=False, choque=ch)
        res.append((o["eva_anual"], o["caja"].min(), o["deuda"].max(), o["pn"].min(), o["ventas"].sum(), float(o["rn"].sum())))
    eva, cmin, dmax, pmin, ven, rn = np.array(res).T
    fin = sup["finanzas"]
    q = lambda x, p: float(np.percentile(x, p))
    out = {"n": n, "eva_media": float(eva.mean()), "eva_p10": q(eva, 10), "eva_p50": q(eva, 50), "eva_p90": q(eva, 90),
           "p_eva_pos": float((eva > 0).mean()), "deuda_p90": q(dmax, 90), "deuda_p50": q(dmax, 50),
           "pn_min_p10": q(pmin, 10), "p_pn_neg": float((pmin < 0).mean()),
           "p_caja_min": float((dmax > fin["linea"]).mean()),      # sin línea suficiente no se sostiene la caja mínima
           "cfar": q(dmax, 95) - q(dmax, 50),                     # la caja en riesgo aparece como deuda adicional
           "ventas_p10": q(ven, 10), "ventas_p50": q(ven, 50), "ventas_p90": q(ven, 90), "rn_p10": q(rn, 10)}
    h = np.histogram(eva, bins=30)
    out["hist_eva"] = [h[0].tolist(), h[1].tolist()]
    lim = []
    for k, L in C.APETITO.items():
        v = out.get(k)
        tope = L["valor"] if L["valor"] is not None else max(fin["linea"] - out["deuda_p50"], 0.0)
        ok = (v >= tope) if L["sentido"] == ">=" else (v <= tope)
        lim.append({"id": k, "txt": L["txt"], "valor": v, "limite": tope, "sentido": L["sentido"], "unidad": L["unidad"], "dentro": bool(ok)})
    out["limites"] = lim
    out["dentro"] = sum(l["dentro"] for l in lim)
    return out
