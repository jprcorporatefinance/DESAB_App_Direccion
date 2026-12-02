"""ROIC repetible y no repetible por unidad de negocio: Insumos agrícolas (fitosanitarios, fertilizantes, semillas y varios),
Combustibles, Granos y Servicios. Cada causa se abre en margen × rotación y baja a su causa raíz.

    python -m pentagono.negocios          -> pentagono/datos/negocios.json

Ancla: las causas de la empresa del pentágono (pentagono/datos/serie.json, 12 meses móviles y mes a mes). Cada causa se
reparte entre las siete hojas (fito, fert, sem, var, comb, gra, serv) con una clave del ERP (foto de lo real de la
plataforma, base.resultados y punto_equilibrio.clasificar), de modo que Σ negocios = empresa al centavo, causa por causa.

  Margen insumos a reposición  margen contable de cada rubro y de combustibles (venta − costo de factura) menos su parte de la
                               tenencia (por stock). Σ = margen a reposición de la empresa.
  Margen granos                Granos (su logística — fletes, secada, comisiones — está dentro del margen, como en desab_bi).
  Servicios y bonificaciones   bonificaciones de proveedores → fito y semillas por su venta; servicios cobrados (fletes, DESAT,
                               drones) → Servicios; el resto (otros recuperos e ingresos de la planta CPyD) → insumos por venta.
  Estructura y licuación       gasto variable por su familia; fijo propio de cada plaza (insumos y servicios por su venta),
                               de Combustibles, de Granos, de DESAT (Servicios) y de la planta CPyD (fertilizantes); áreas
                               centrales con su criterio de la plataforma (config.AREAS); amortizaciones por bienes de uso.
  Financiación de proveedores  insumos por su costo (combustibles y granos no tienen crédito de proveedores con interés).
  Tenencia de stock            por el stock de cada hoja (combustibles: 0,2 M, el de la plataforma; el resto por costo).
  Remedición e intereses $     por los deudores de cada hoja (quien financia en pesos gana y pierde con el peso).
Capital K = deudores + inventario + bienes de uso + un mes de estructura, igual que la empresa, repartido así:
  deudores: plazas, combustibles (16 días de venta en pesos) y granos (cuentas corrientes de granos), con el saldo contable;
            dentro de las plazas, rubros y servicios por su venta.
  inventario: combustibles 0,2 M; el resto por el costo de cada rubro.
  bienes de uso: por la sucursal del bien en el cuadro de bienes de uso (CMB → Combustibles; planta CPyD → fertilizantes;
                 centros de distribución y plazas → insumos; I+D / DESAT → Servicios; corporativos por venta).
  un mes de estructura: por la estructura de cada hoja.
ROIC de la hoja = Σ causas × (1 − t) ÷ K de la hoja = margen (NOPAT ÷ ventas) × rotación (ventas ÷ K).
Ventas de cada hoja: las de la empresa (insumos y granos de desab_bi); Servicios, sus ingresos (la empresa no los cuenta en ventas).
El WACC es el de la empresa (una sola tasa: todas las unidades usan las mismas fuentes).
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

AQUI = pathlib.Path(__file__).parent
RAIZ = AQUI.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import config as C  # noqa: E402

SALIDA = AQUI / "datos" / "negocios.json"
BI = pathlib.Path(r"C:/Users/j_p_r/jpr/desab-clarion-mcp/desab_bi/datos")
try:
    from . import motor as PM
    BI = PM.BI
except Exception:  # ejecución suelta
    import importlib
    PM = importlib.import_module("pentagono.motor")
    BI = PM.BI

T = 0.35
DESDE = "2022-07"                 # primer mes con venta por factura en la foto de lo real
STOCK_COMB = 0.199                # M USD, stock de combustibles (el mismo supuesto de motor.eva_entidades)
HOJAS = ["fito", "fert", "sem", "var", "comb", "gra", "serv"]
RUB = ["fito", "fert", "sem", "var"]
NOMBRE = {"fito": "Fitosanitarios", "fert": "Fertilizantes", "sem": "Semillas", "var": "Varios", "comb": "Combustibles",
          "gra": "Granos", "serv": "Servicios", "ins": "Insumos agrícolas"}
UNIDADES = [("ins", "Insumos agrícolas", RUB, "Fitosanitarios, fertilizantes, semillas y varios que venden las plazas"),
            ("comb", "Combustibles", ["comb"], "Gasoil y lubricantes (estaciones y plantas de Rufino y Villegas)"),
            ("gra", "Granos", ["gra"], "Compraventa y consignación de granos con su logística"),
            ("serv", "Servicios", ["serv"], "Fletes cobrados al cliente, DESAT, drones, asesoramiento y otros servicios")]
REP, NOREP = PM.REP, PM.NOREP
K_MARG, K_GRA, K_SB, K_EST, K_FIN = REP
K_TEN, K_REM, K_INT, K_LIC, K_PROV = NOREP


def _ej(ym: str) -> int:
    return int(ym[:4]) + (int(ym[5:7]) >= 7)


def _sh(v: dict, hojas=None) -> dict:
    """Participaciones (≥ 0) de un vector; si no hay base, partes iguales."""
    hojas = hojas or list(v)
    x = {h: max(float(v.get(h, 0.0) or 0.0), 0.0) for h in hojas}
    s = sum(x.values())
    return {h: (x[h] / s if s > 0 else 1.0 / len(hojas)) for h in hojas}


# ------------------------------------------------------------------ foto de lo real
def _foto():
    import base
    import extraer
    R = extraer.leer()
    if R is None:
        raise RuntimeError("No hay foto de lo real (datos/real.pkl): correr «Actualizar».")
    tc = base.tipos_de_cambio(R)
    df = base.resultados(R)
    B = base.balance(R, tc)
    return {"resultados": df, "balance": B, "deudores": base.deudores_por_negocio(R, B, df), "hasta": R["hasta"], "generado": R["generado"]}


def _bienes_uso() -> dict:
    """Participación de cada hoja en los bienes de uso, por la sucursal del bien (valor residual en USD)."""
    p = AQUI / "datos" / "bienes_uso.json"
    out = {"ins_cd": 0.0, "fert": 0.0, "comb": 0.0, "serv": 0.0, "corp": 0.0}
    det = {}
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {"part": {"corp": 1.0}, "detalle": {}}
    for b in d["bienes"]:
        if b.get("abm") != "ACTIVO":
            continue
        v = float(b.get("residual_usd") or 0.0)
        if v <= 0:
            continue
        for a in d["asig"].get(f"{b['bien']}|1", [{"sucursal": "", "departamento": "", "pct": 1.0}]):
            s, dep, tipo = str(a.get("sucursal", "")).upper(), str(a.get("departamento", "")).upper(), str(b.get("tipo", "")).upper()
            if "CMB" in s or "COMBUSTIBLE" in tipo:
                k = "comb"
            elif "FERTILIZ" in s or "FERTILIZ" in tipo:
                k = "fert"
            elif "INVESTIGACI" in tipo or "DESAT" in s or "DRON" in s:
                k = "serv"
            elif dep in ("CORPORATIVO", "DIRECTORIO", "SISTEMAS", "FINANZAS", "MKT", "COMPRAS") or s in ("CORPORATIVOS", "RRHH", "TIC", "RRHH/ADM", "CUENTAS CORRIENTES", "COMPRAS"):
                k = "corp"
            else:
                k = "ins_cd"
            x = v * float(a.get("pct", 1.0))
            out[k] += x
            det[(k, b.get("tipo", ""), a.get("sucursal", ""))] = det.get((k, b.get("tipo", ""), a.get("sucursal", "")), 0.0) + x
    tot = sum(out.values()) or 1.0
    top = sorted(det.items(), key=lambda z: -z[1])[:25]
    return {"part": {k: v / tot for k, v in out.items()}, "total_usd": tot,
            "detalle": [{"hoja": k[0], "tipo": k[1], "sucursal": k[2], "usd": v} for k, v in top]}


def _deudores_granos() -> pd.Series:
    m = pd.read_csv(BI / "raw" / "costo" / "ctacte_movs.csv.gz", sep=";", usecols=["f_mov", "id_cliente", "imp_usd", "es_granos"])
    m = m[m.es_granos.astype(int) == 1]
    m["ym"] = m.f_mov.str[:7]
    p = m.pivot_table(index="ym", columns="id_cliente", values="imp_usd", aggfunc="sum").fillna(0.0).sort_index()
    p = p.reindex(pd.period_range(p.index.min(), p.index.max(), freq="M").astype(str)).fillna(0.0).cumsum()
    return p.clip(lower=0).sum(axis=1) / 1e6


# ------------------------------------------------------------------ renglones del ERP → hojas, mes a mes
def _mensual(X: dict, meses: list[str]) -> dict:
    import punto_equilibrio as PE
    d = PE.clasificar(X["resultados"])
    d = d[d.ym.isin(meses)]
    plazas = list(C.PLAZAS)
    Z = {k: pd.DataFrame(0.0, index=meses, columns=HOJAS) for k in
         ("venta", "costo", "var", "fijo_propio", "fijo_central", "amort", "bonif", "sueldo_propio", "rec_comb")}
    PL = []                         # plazas: venta y costo de insumos, gasto fijo propio
    AR = []                         # áreas centrales: monto y a qué hojas fue
    otros_rec = pd.Series(0.0, index=meses)
    for ym, x in d.groupby("ym"):
        vt = {h: 0.0 for h in HOJAS}
        for (cl, f), v in x[x.clase.isin(["venta", "costo"])].groupby(["clase", "fam"]).usd.sum().items():
            if f in HOJAS:
                Z["venta" if cl == "venta" else "costo"].at[ym, f] += v / 1e6
        # 30/11/2026: el recupero de fletes de combustibles es de Combustibles, no de Servicios
        es_comb = x.clase.eq("serv_ing") & x.detalle.astype(str).str.upper().str.contains("COMBUSTIBLE")
        Z["rec_comb"].at[ym, "comb"] += x[es_comb].usd.sum() / 1e6
        Z["venta"].at[ym, "serv"] += x[x.clase.eq("serv_ing") & ~es_comb].usd.sum() / 1e6
        for h in HOJAS:
            vt[h] = Z["venta"].at[ym, h]
        s_rub = _sh({h: vt[h] for h in RUB})
        s_all = _sh(vt)
        # variables por su familia
        for f, v in x[x.clase == "var"].groupby("fam").usd.sum().items():
            v = v / 1e6
            if f == "*todas":
                for h, w in s_all.items():
                    Z["var"].at[ym, h] += v * w
            elif f == "*insumos":
                for h, w in s_rub.items():
                    Z["var"].at[ym, h] += v * w
            elif f in HOJAS:
                Z["var"].at[ym, f] += v
        Z["bonif"].at[ym, "fito"] += 0.0
        b = x[x.clase == "bonif"].usd.sum() / 1e6
        for h, w in _sh({"fito": vt["fito"], "sem": vt["sem"]}).items():
            Z["bonif"].at[ym, h] += b * w
        # fijo propio y central
        fx = x[x.clase == "fijo"]
        s_ps = _sh({h: vt[h] for h in RUB + ["serv"]})
        central = []
        for (ent, su), v in fx.groupby(["entidad", fx.sueldo.astype(bool)]).usd.sum().items():
            v = v / 1e6
            if ent in plazas:
                dest = s_ps
            elif ent == "Combustibles":
                dest = {"comb": 1.0}
            elif ent == "Granos":
                dest = {"gra": 1.0}
            elif ent.startswith("Calidad, DESAT"):
                dest = {"serv": 1.0}
            elif ent.startswith("Planta de fertilizantes"):
                dest = {"fert": 1.0}
            else:
                central.append((ent, v)); continue
            for h, w in dest.items():
                Z["fijo_propio"].at[ym, h] += v * w
                if su:
                    Z["sueldo_propio"].at[ym, h] += v * w
        pv = x[x.entidad.isin(plazas) & x.clase.isin(["venta", "costo"])].groupby(["entidad", "clase"]).usd.sum().unstack().reindex(columns=["venta", "costo"]).fillna(0.0)
        pf = fx[fx.entidad.isin(plazas)].groupby("entidad").usd.sum()
        for p in plazas:
            PL.append({"ym": ym, "plaza": p, "venta": float(pv.venta.get(p, 0.0)) / 1e6, "costo": float(pv.costo.get(p, 0.0)) / 1e6,
                       "fijo": float(pf.get(p, 0.0)) / 1e6})
        Z["_central"] = Z.get("_central", {})
        Z["_central"][ym] = central
        Z["amort"].loc[ym, :] = 0.0
        Z.setdefault("_amort", {})[ym] = x[x.clase == "amort"].usd.sum() / 1e6
        # bonificaciones y servicios cobrados ya están; lo que el ERP llama «otros ingresos» de plazas se ve en serv_ing
        otros_rec[ym] = 0.0
    return {"Z": Z, "plazas": pd.DataFrame(PL)}


def _central_a_hojas(Z: dict, ym: str, deu: dict, margen: dict) -> list:
    """Reparte las áreas centrales del mes con el criterio de la plataforma (config.AREAS), sobre las siete hojas."""
    vt = {h: Z["venta"].at[ym, h] for h in HOJAS}
    co = {h: -Z["costo"].at[ym, h] for h in RUB + ["comb"]}
    su = {h: -Z["sueldo_propio"].at[ym, h] for h in HOJAS}
    crit = {"ventas": _sh(vt), "costo": _sh(co), "margen": _sh(margen), "fs": _sh({"fito": vt["fito"], "sem": vt["sem"]}),
            "fert": {"fert": 1.0}, "ventas_insumos": _sh({h: vt[h] for h in RUB}), "deuda": _sh(deu), "sueldos": _sh(su)}
    out = []
    for ent, v in Z["_central"].get(ym, []):
        k = C.AREAS.get(ent, "ventas")
        cr = crit.get(k, crit["ventas"])
        if ent == "Logística de abastecimiento":        # 30/11/2026: mueve insumos agrícolas; Combustibles tiene su propia logística
            cr = _sh({h: co[h] for h in RUB})
        for h, w in cr.items():
            Z["fijo_central"].at[ym, h] += v * w
        out.append((ent, k, v))
    return out


# ------------------------------------------------------------------ cálculo
def calcular(X: dict | None = None) -> dict:
    X = X or _foto()
    S = PM.leer()
    SM = {f["ym"]: f for f in S["meses"]}
    M = pd.read_csv(BI / "metricas" / "metricas_mensuales.csv", sep=";").set_index("mes").sort_index()
    ult = S["ultimo"]
    meses = [m for m in M.index if DESDE <= m <= min(ult, X["hasta"])]
    W = _mensual(X, meses)
    Z, PLZ = W["Z"], W["plazas"]
    BU = _bienes_uso()
    DG = _deudores_granos().reindex(meses).ffill().fillna(0.0)
    try:                                   # proveedores del balance, mes a mes (capital_empleado.py), para el capital empleado por hoja
        import capital_empleado as _CE
        PROV = -_CE.mensual()["Proveedores sin costo"]
    except Exception:  # noqa: BLE001
        import traceback; traceback.print_exc()
        PROV = None

    # ---- capital mes a mes, por hoja (M USD)
    Dn = X["deudores"].reindex(meses).fillna(0.0) / 1e6
    pz = [c for c in Dn.columns if c != "Combustibles"]
    v12 = Z["venta"].rolling(12, min_periods=1).sum()
    c12 = (-Z["costo"]).rolling(12, min_periods=1).sum()
    KD, KI, KB, KC = (pd.DataFrame(0.0, index=meses, columns=HOJAS) for _ in range(4))
    est_m = M.res_gastos_estructura.reindex(M.index).fillna(0.0).rolling(12, min_periods=1).mean().reindex(meses)
    for m in meses:
        pool = {"plazas": float(Dn.loc[m, pz].sum()), "comb": float(Dn.loc[m].get("Combustibles", 0.0)), "gra": float(DG.get(m, 0.0))}
        sp = _sh(pool)
        deu_tot = float(M.at[m, "deudores"])
        ps = _sh({h: v12.at[m, h] for h in RUB + ["serv"]})
        for h, w in ps.items():
            KD.at[m, h] = deu_tot * sp["plazas"] * w
        KD.at[m, "comb"], KD.at[m, "gra"] = deu_tot * sp["comb"], deu_tot * sp["gra"]
        inv = float(M.at[m, "inventario"])
        ic = min(STOCK_COMB, max(inv, 0.0))
        KI.at[m, "comb"] = ic
        for h, w in _sh({h: c12.at[m, h] for h in RUB}).items():
            KI.at[m, h] = (inv - ic) * w
        bu = float(M.at[m, "bienes_uso"])
        P = BU["part"]
        sv = _sh({h: v12.at[m, h] for h in HOJAS})
        scd = _sh({h: c12.at[m, h] for h in RUB})
        for h in HOJAS:
            KB.at[m, h] = bu * (P.get("corp", 0.0) * sv[h] + P.get("ins_cd", 0.0) * scd.get(h, 0.0) + (P.get(h, 0.0) if h in ("fert", "comb", "serv") else 0.0))
    # áreas centrales y amortizaciones (necesitan deudores y márgenes del mes)
    areas = {}
    for m in meses:
        mg = {h: Z["venta"].at[m, h] + Z["costo"].at[m, h] for h in RUB + ["comb"]}
        mg["gra"] = Z["venta"].at[m, "gra"] + Z["costo"].at[m, "gra"] + Z["var"].at[m, "gra"]
        mg["serv"] = Z["venta"].at[m, "serv"] + Z["var"].at[m, "serv"]
        for ent, k, v in _central_a_hojas(Z, m, {h: KD.at[m, h] for h in HOJAS}, mg):
            areas.setdefault(m, []).append((ent, k, v))
        sb = _sh({h: KB.at[m, h] for h in HOJAS})
        for h, w in sb.items():
            Z["amort"].at[m, h] = Z["_amort"].get(m, 0.0) * w
    # estructura de cada hoja (positivo = costo); la logística de granos queda en su margen, como en desab_bi
    VARX = Z["var"].copy(); VARX["gra"] = 0.0
    ESTR = -(VARX + Z["fijo_propio"] + Z["fijo_central"] + Z["amort"])
    e12 = ESTR.rolling(12, min_periods=1).sum()
    for m in meses:
        se = _sh({h: e12.at[m, h] for h in HOJAS})
        for h, w in se.items():
            KC.at[m, h] = float(est_m[m]) * w
    KT = KD + KI + KB + KC
    # control: Σ hojas = K de la empresa del pentágono (sin la caja operativa propia, que es la misma regla)

    # ---- ventana: suma de causas y promedio de capital
    def ventana(ms: list[str], causas: dict, ventas_emp: float, ventas_gra: float, wacc: float, K_emp: float) -> dict:
        sm = lambda F: F.loc[ms].sum()
        V, CO, VA, BO = sm(Z["venta"]), sm(Z["costo"]), sm(Z["var"]), sm(Z["bonif"])
        FP, FC, AM, ES = sm(Z["fijo_propio"]), sm(Z["fijo_central"]), sm(Z["amort"]), sm(ESTR)
        n = len(ms)
        kd, ki, kb, kc = (F.loc[ms].mean() for F in (KD, KI, KB, KC))
        # 30/11/2026: capital EMPLEADO por hoja = activos operativos de la hoja − sus pasivos operativos. Los proveedores (promedio de la
        # ventana) van a los insumos por su costo (son las compras con crédito de proveedor); el resto de la diferencia con el capital
        # empleado de la empresa (deudas del giro, préstamos a tasa 0, IVA, cheques en cartera, otros créditos) se reparte por venta.
        kt = kd + ki + kb + kc
        provs = float(PROV.reindex(ms).mean()) if PROV is not None else 0.0
        L = float(kt.sum()) - K_emp
        sp_ = _sh({h: -CO[h] for h in RUB})
        sv_ = _sh({h: V[h] for h in HOJAS})
        kp = pd.Series({h: -(provs * sp_.get(h, 0.0) + (L - provs) * sv_[h]) for h in HOJAS})
        # 1) margen insumos a reposición = margen contable − tenencia
        cont = {h: V[h] + CO[h] for h in RUB + ["comb"]}
        sc = _sh(cont)
        si = _sh({h: ki[h] for h in RUB + ["comb"]})
        c_cont = causas[K_MARG] + causas[K_TEN]
        A = {k: {h: 0.0 for h in HOJAS} for k in REP + NOREP}
        for h in RUB + ["comb"]:
            A[K_TEN][h] = causas[K_TEN] * si[h]
            A[K_MARG][h] = c_cont * sc[h] - A[K_TEN][h]
        A[K_GRA]["gra"] = causas[K_GRA]
        # 2) servicios y bonificaciones
        serv_ing, bon = float(V["serv"]), float(BO.sum())
        rec_comb = float(sm(Z["rec_comb"])["comb"])
        sb_ = _sh({h: BO[h] for h in HOJAS})                 # la provisión de rebates al cierre, en proporción a los rebates de cada hoja
        for h in HOJAS:
            A[K_PROV][h] = causas[K_PROV] * sb_[h]
        resto = causas[K_SB] + causas[K_PROV] - serv_ing - bon - rec_comb
        sr = _sh({h: V[h] for h in RUB})
        for h in HOJAS:
            A[K_SB][h] = BO[h] - A[K_PROV][h] + (serv_ing if h == "serv" else 0.0) + (rec_comb if h == "comb" else 0.0) + resto * sr.get(h, 0.0)
        # 3) estructura y licuación
        se = _sh({h: ES[h] for h in HOJAS})
        f_est = causas[K_EST] / -sum(ES.values) if sum(ES.values) > 0 else 0.0
        for h in HOJAS:
            A[K_EST][h] = causas[K_EST] * se[h]
            A[K_LIC][h] = causas[K_LIC] * se[h]
        # 4) financiación de proveedores
        for h, w in _sh({h: -CO[h] for h in RUB}).items():
            A[K_FIN][h] = causas[K_FIN] * w
        # 5) remedición e intereses en pesos: por deudores
        sd = _sh({h: kd[h] for h in HOJAS})
        for h in HOJAS:
            A[K_REM][h] = causas[K_REM] * sd[h]
            A[K_INT][h] = causas[K_INT] * sd[h]
        # ventas por hoja: las de la empresa
        f_ins = (ventas_emp - ventas_gra) / max(sum(V[h] for h in RUB + ["comb"]), 1e-9)
        ven = {h: (V[h] * f_ins if h in RUB + ["comb"] else ventas_gra if h == "gra" else V["serv"]) for h in HOJAS}

        def bloque(hs: list[str]) -> dict:
            v = sum(ven[h] for h in hs)
            K = {"deudores": sum(kd[h] for h in hs), "inventario": sum(ki[h] for h in hs), "bienes_uso": sum(kb[h] for h in hs), "caja_op": sum(kc[h] for h in hs),
                 "pasivos_operativos": sum(kp[h] for h in hs)}
            Kt = sum(K.values())
            ca = {k: sum(A[k][h] for h in hs) for k in REP + NOREP}
            rep, nor = sum(ca[k] for k in REP), sum(ca[k] for k in NOREP)
            per = 12.0 / n                                     # para días: ventas anualizadas sólo en la ventana de un mes
            va = v * per
            o = {"ventas": v, "K": Kt, "capital": K, "causas": ca, "rep": rep, "norep": nor,
                 "nopat_rep": rep * (1 - T), "nopat": (rep + nor) * (1 - T),
                 "margen_rep": rep * (1 - T) / v if v else None, "margen": (rep + nor) * (1 - T) / v if v else None,
                 "margen_causa": {k: ca[k] * (1 - T) / v if v else None for k in REP + NOREP},
                 "rotacion": va / Kt if Kt > 1e-6 else None,
                 "dias": {k: K[k] / va * 365 if va else None for k in K},
                 "roic_rep": rep * (1 - T) * per / Kt if Kt > 1e-6 else None,
                 "roic_norep": nor * (1 - T) * per / Kt if Kt > 1e-6 else None,
                 "roic": (rep + nor) * (1 - T) * per / Kt if Kt > 1e-6 else None,
                 "aporte_empresa": (rep + nor) * (1 - T) * per / K_emp if K_emp else None,
                 "aporte_empresa_rep": rep * (1 - T) * per / K_emp if K_emp else None}
            o["spread_rep"] = o["roic_rep"] - wacc if o["roic_rep"] is not None else None
            o["eva_rep"] = rep * (1 - T) - wacc * Kt * n / 12
            o["eva"] = (rep + nor) * (1 - T) - wacc * Kt * n / 12
            o["margen_minimo"] = wacc / o["rotacion"] if o["rotacion"] else None       # margen que iguala el WACC con esta rotación
            # causa raíz (montos del ERP en la ventana, M USD; la estructura reescalada a la causa de la empresa)
            o["raiz"] = {"venta_erp": sum(V[h] for h in hs), "costo_erp": sum(CO[h] for h in hs),
                         "variable": -sum(VA[h] for h in hs if h != "gra") * f_est,
                         "logistica_granos": -float(VA["gra"]) if "gra" in hs else 0.0,
                         "fijo_propio": sum(FP[h] for h in hs) * f_est * -1, "fijo_central": sum(FC[h] for h in hs) * f_est * -1,
                         "amortizaciones": sum(AM[h] for h in hs) * f_est * -1, "bonificaciones": sum(BO[h] for h in hs),
                         "servicios_cobrados": serv_ing if "serv" in hs else 0.0, "recupero_fletes": rec_comb if "comb" in hs else 0.0,
                         "otros_recuperos": resto * sum(sr.get(h, 0.0) for h in hs)}
            return o

        U = {u: bloque(hs) for u, _, hs, _ in UNIDADES}
        H = {h: bloque([h]) for h in RUB}
        return {"unidades": U, "rubros": H, "f_est": f_est, "f_k": 1.0, "_fp": {h: float(FP[h]) for h in HOJAS},
                "_ins_frac": sum(V[h] for h in RUB) / max(sum(V[h] for h in RUB) + V["serv"], 1e-9)}

    def plazas_eco(ms: list[str], w: dict, wacc: float) -> list:
        """Cada plaza con su parte de Insumos: margen contable propio, gasto fijo propio, deudores propios; lo demás de Insumos
        (tenencia, bonificaciones, estructura central, financiación, stock, bienes de uso) por su venta o su costo.
        Σ plazas = unidad Insumos (control). Es la causa raíz geográfica del ROIC de Insumos."""
        u = w["unidades"]["ins"]
        q = PLZ[PLZ.ym.isin(ms)].groupby("plaza")[["venta", "costo", "fijo"]].sum()
        q = q[(q.venta.abs() > 0.02) | (q.fijo.abs() > 0.02)]
        if q.empty:
            return []
        dq = Dn.loc[ms, pz].mean().reindex(q.index).fillna(0.0).clip(lower=0)
        sv, sc = _sh(q.venta.to_dict()), _sh((-q.costo).to_dict())
        sm_ = _sh((q.venta + q.costo).to_dict())
        sd = _sh(dq.to_dict())
        fe, fr = w["f_est"], w["_ins_frac"]
        own = {p: -float(q.fijo[p]) * fe * fr for p in q.index}           # fijo propio (parte insumos), reescalado como la estructura
        resto_est = -u["causas"][K_EST] - sum(own.values())
        n = len(ms)
        out = []
        for p in q.index:
            ca = {K_MARG: (u["causas"][K_MARG] + u["causas"][K_TEN]) * sm_[p] - u["causas"][K_TEN] * sc[p],
                  K_GRA: 0.0, K_SB: u["causas"][K_SB] * sv[p], K_EST: -(own[p] + resto_est * sv[p]),
                  K_FIN: u["causas"][K_FIN] * sc[p], K_TEN: u["causas"][K_TEN] * sc[p], K_REM: u["causas"][K_REM] * sd[p],
                  K_INT: u["causas"][K_INT] * sd[p], K_LIC: u["causas"][K_LIC] * sv[p], K_PROV: u["causas"][K_PROV] * sv[p]}
            Kp = {"deudores": u["capital"]["deudores"] * sd[p], "inventario": u["capital"]["inventario"] * sc[p],
                  "bienes_uso": u["capital"]["bienes_uso"] * sv[p], "caja_op": u["capital"]["caja_op"] * sv[p]}
            Kt = sum(Kp.values())
            v = u["ventas"] * sv[p]
            rep, nor = sum(ca[k] for k in REP), sum(ca[k] for k in NOREP)
            out.append({"plaza": p, "ventas": v, "venta_erp": float(q.venta[p]), "margen_contable_pct": float((q.venta[p] + q.costo[p]) / q.venta[p]) if q.venta[p] else None,
                        "fijo_propio": own[p], "estructura_asignada": resto_est * sv[p], "causas": ca, "capital": Kp, "K": Kt,
                        "margen_rep": rep * (1 - T) / v if v else None, "rotacion": v * 12 / n / Kt if Kt > 1e-6 else None,
                        "dias_cobro": Kp["deudores"] / (v * 12 / n) * 365 if v else None,
                        "roic_rep": rep * (1 - T) * 12 / n / Kt if Kt > 1e-6 else None, "roic": (rep + nor) * (1 - T) * 12 / n / Kt if Kt > 1e-6 else None,
                        "eva_rep": rep * (1 - T) - wacc * Kt * n / 12, "eva": (rep + nor) * (1 - T) - wacc * Kt * n / 12})
        for k in REP + NOREP:
            assert abs(sum(o["causas"][k] for o in out) - u["causas"][k]) < 1e-6, ("plazas", k)
        out.sort(key=lambda z: z["eva_rep"])
        return out

    ventanas = {}
    VG = M.res_ventas_granos.fillna(0.0)
    for i, m in enumerate(meses):
        f = SM.get(m)
        if not f or f.get("roic") is None or i < 11:
            continue
        ms = meses[i - 11:i + 1]
        w12 = ventana(ms, f["causas12"], f["ventas"], float(VG.loc[ms].sum()), f["wacc"], f["K_p"])
        w1 = ventana([m], f["mes"]["causas"], f["mes"]["ventas"], float(VG.get(m, 0.0)), f["wacc"], f["mes"]["K"])
        pl = plazas_eco(ms, w12, f["wacc"])
        for wv in (w12, w1):
            wv.pop("_fp", None); wv.pop("_ins_frac", None)
        ventanas[m] = {"ym": m, "ej": _ej(m), "wacc": f["wacc"], "K_emp": f["K_p"], "ventas_emp": f["ventas"],
                       "roic_emp": f["roic"], "roic_rep_emp": f["roic_rep"], "roic_norep_emp": f["roic_norep"],
                       "m12": w12, "mes": w1, "plazas": pl,
                       "areas": [{"area": a, "criterio": C.CRITERIO_TXT.get(k, k), "usd": -v * w12["f_est"]} for (a, k), v in
                                 pd.DataFrame([z for mm in ms for z in areas.get(mm, [])], columns=["a", "k", "v"]).groupby(["a", "k"]).v.sum().items()]
                       if any(areas.get(mm) for mm in ms) else []}
        # cierre al centavo (control)
        for wv, ca in ((w12, f["causas12"]), (w1, f["mes"]["causas"])):
            for k in REP + NOREP:
                s = sum(wv["unidades"][u]["causas"][k] for u in wv["unidades"])
                assert abs(s - (ca[k] or 0.0)) < 1e-6, (m, k, s, ca[k])
    claves = sorted(ventanas)
    metas = _metas([ventanas[m]["m12"] for m in claves])
    return {"generado": pd.Timestamp.now().isoformat(timespec="seconds"), "foto": X["generado"], "ultimo": claves[-1], "desde": claves[0],
            "t": T, "rep": REP, "norep": NOREP, "explica": PM.EXPLICA,
            "unidades": [{"id": u, "nombre": n, "hojas": hs, "que": q} for u, n, hs, q in UNIDADES],
            "rubros": [{"id": h, "nombre": NOMBRE[h]} for h in RUB],
            "bienes_uso": BU, "ventanas": [ventanas[m] for m in claves], "metas": metas, "metodo": __doc__}


def _metas(vs: list[dict]) -> dict:
    """Cuartil favorable de la propia historia (12 meses móviles desde jun-23) por unidad: lo que DESAB ya hizo."""
    out = {}
    for u, *_ in UNIDADES:
        xs = [v["unidades"][u] for v in vs]
        q = lambda arr, p: float(np.nanpercentile([a for a in arr if a is not None], p)) if any(a is not None for a in arr) else None
        out[u] = {"margen_causa": {k: q([x["margen_causa"][k] for x in xs], 75 if True else 25) for k in REP},
                  "margen_rep": q([x["margen_rep"] for x in xs], 75),
                  "dias": {k: q([x["dias"][k] for x in xs], 25) for k in ("deudores", "inventario", "bienes_uso", "caja_op")},
                  "roic_rep": q([x["roic_rep"] for x in xs], 75)}
        # la estructura es negativa: su cuartil favorable es el 75 (el menos negativo); lo mismo vale para todas las causas
    return out


def generar(X: dict | None = None) -> dict:
    import nucleo as N
    def red(o):
        if isinstance(o, float):
            return round(o, 5)
        if isinstance(o, dict):
            return {k: red(v) for k, v in o.items()}
        if isinstance(o, list):
            return [red(v) for v in o]
        return o
    d = red(N.limpio(calcular(X)))
    SALIDA.parent.mkdir(exist_ok=True)
    SALIDA.write_text(json.dumps(d, ensure_ascii=False, allow_nan=False, default=lambda o: None), encoding="utf-8")
    return d


def leer() -> dict:
    fuentes = [AQUI / "datos" / "serie.json", RAIZ / "datos" / "real.pkl", pathlib.Path(__file__)]
    if not SALIDA.exists() or any(p.exists() and p.stat().st_mtime > SALIDA.stat().st_mtime for p in fuentes):
        return generar()
    return json.loads(SALIDA.read_text(encoding="utf-8"))


def _presentable(d: dict) -> str:
    """01/12/2026: la ventana por omisión es el último mes presentable de la serie oficial (estado_mes), no el último con datos."""
    try:
        p = json.loads((AQUI / "datos" / "serie.json").read_text(encoding="utf-8")).get("ultimo_presentable")
    except Exception:
        p = None
    V = [v["ym"] for v in d["ventanas"]]
    return max((k for k in V if p and k <= p), default=d["ultimo"])


def vista(mes: str | None = None) -> dict:
    """Lo que necesita la pantalla: la ventana del mes (12 meses y el mes solo), los cierres de junio (ejercicios), la historia
    resumida de cada unidad y las metas. Evita mandar las 40 ventanas completas."""
    d = leer()
    V = {v["ym"]: v for v in d["ventanas"]}
    mes = mes if mes in V else (max(k for k in V if k <= mes) if mes and any(k <= mes for k in V) else _presentable(d))
    hist = [{"ym": v["ym"], "ej": v["ej"], "wacc": v["wacc"], "roic_rep_emp": v["roic_rep_emp"], "roic_norep_emp": v["roic_norep_emp"],
             "u": {u: {k: x[k] for k in ("ventas", "K", "roic_rep", "roic_norep", "roic", "eva_rep", "eva", "margen_rep", "rotacion", "nopat_rep")}
                   | {"bonif": x["raiz"]["bonificaciones"], "variable": x["raiz"]["variable"], "fijo": x["raiz"]["fijo_propio"] + x["raiz"]["fijo_central"]}
                   for u, x in v["m12"]["unidades"].items()}} for v in d["ventanas"] if v["ym"] <= mes]
    ejs = {v["ej"]: v for v in d["ventanas"] if v["ym"].endswith("-06") and v["ym"] <= mes}
    sin = {k: d[k] for k in d if k != "ventanas"}
    return {**sin, "mes": mes, "ventana": V[mes], "ejercicios": {str(e): {"ym": v["ym"], "wacc": v["wacc"], "K_emp": v["K_emp"], "m12": v["m12"], "plazas": v["plazas"],
                                                                    "roic_emp": v["roic_emp"], "roic_rep_emp": v["roic_rep_emp"], "roic_norep_emp": v["roic_norep_emp"]}
                                                     for e, v in ejs.items()}, "historia": hist}


if __name__ == "__main__":
    import pickle
    X = pickle.load(open(sys.argv[1], "rb")) if len(sys.argv) > 1 else None
    d = generar(X)
    v = d["ventanas"][-1]
    print("ventanas", d["desde"], "→", d["ultimo"], "· capital reescalado f_k", round(v["m12"]["f_k"], 3), "· estructura f_est", round(v["m12"]["f_est"], 3))
    for u, x in v["m12"]["unidades"].items():
        print(f"{u:5} ventas {x['ventas']:7.2f}  K {x['K']:6.2f}  ROIC rep {100 * (x['roic_rep'] or 0):6.1f}  norep {100 * (x['roic_norep'] or 0):6.1f}  "
              f"margen rep {100 * (x['margen_rep'] or 0):5.2f}%  rot {x['rotacion'] or 0:4.2f}  EVA rep {x['eva_rep']:6.2f}  días {({k: round(z or 0) for k, z in x['dias'].items()})}")
    print("empresa ROIC", v["roic_emp"], "rep", v["roic_rep_emp"])
