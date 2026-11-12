"""Centros de costo de DESAB a través de la historia: cada instancia y entidad que Clarion usa (o tiene preparada) para imputar costos.

Entidades analizadas (todas desde la réplica de Clarion, sólo lectura):
  negocios    negocios especiales: unidad › subunidad › centro › subcentro (neunegocio … nescentrocosto, nemov, nemovgtos, negastos)
  flota       bienes y flota: bien, departamento, división, tipo de gasto (bien, bienes_compras)
  granos      costos asociados de granos por concepto (costos_asociados, costos_asoc_movs)
  fletes      fletes propios planificados: viajes, km y toneladas (fletes_plani)
  presupuesto presupuesto contable por ejercicio (cnt_presup, cnt_presup_item)
  contable    estructura contable por centro (cnt_ccosto, cnt_cdmovim, cnt_ccmovim) y campo de centro en compras (comprasitems)
Los importes en pesos se pasan a dólares con la cotización promedio del mes de las compras de Clarion. Ejercicio = julio a junio,
EJ26 = jul-2025 a jun-2026.

GET  /api/centros/datos        foto calculada (se arma sola la primera vez) + conclusiones (centros/conclusiones.json)
POST /api/centros/recalcular   vuelve a leer Clarion
"""
from __future__ import annotations

import json
import pathlib
import re
import time

import pandas as pd

import nucleo as N

TITULO = "Centros de costo a través de la historia"
AQUI = pathlib.Path(__file__).parent
FOTO = N.TRABAJO / "centros_foto.json"
EJ = "YEAR({f})+(MONTH({f})>=7)"

SQL = {
    "tc": "SELECT YEAR(Fecha) a, MONTH(Fecha) m, AVG(CotizacionM2) tc FROM compras WHERE CotizacionM2>1 AND Fecha>='2008-01-01' GROUP BY a, m",
    "ne_unid": "SELECT idunidad, TRIM(Detalle) detalle, tipo FROM neunegocio",
    "ne_scc": "SELECT idunidad, IdSubUnidad, IdCC, IdSCC, TRIM(Detalle) detalle, Fecha_Ap, Fecha_Cierre, estado, IdStatus FROM nescentrocosto",
    "ne_mov": f"""SELECT {EJ.format(f='c.Fecha')} ej, YEAR(c.Fecha) a, MONTH(c.Fecha) m, n.IDUNIDAD idunidad, COUNT(*) n, SUM(n.IMPORTE) ars, SUM(n.IMPORTEM2) usd_m2,
        COUNT(DISTINCT CONCAT(n.IDUNIDAD,'-',n.IDSUBUNIDAD,'-',n.IDCC,'-',n.IDSCC)) sccs
        FROM nemov n JOIN compras c ON c.idtransaccion=n.IDTRANSACCION GROUP BY ej, a, m, n.IDUNIDAD""",
    "ne_gto": f"""SELECT {EJ.format(f='c.Fecha')} ej, YEAR(c.Fecha) a, MONTH(c.Fecha) m, g.IDUNIDAD idunidad, TRIM(x.DETALLE) gasto, COUNT(*) n, SUM(g.IMPORTE) ars, SUM(g.IMPORTEM2) usd_m2
        FROM nemovgtos g JOIN compras c ON c.idtransaccion=g.IDTRANSACCION LEFT JOIN negastos x ON x.IDGASTO=g.IDGASTO GROUP BY ej, a, m, g.IDUNIDAD, gasto""",
    "ne_cobertura": "SELECT (SELECT COUNT(*) FROM nemov) mov, (SELECT COUNT(*) FROM nemov n JOIN compras c ON c.idtransaccion=n.IDTRANSACCION) mov_fecha, (SELECT COUNT(*) FROM nemovgtos) gto, (SELECT COUNT(*) FROM nemovgtos n JOIN compras c ON c.idtransaccion=n.IDTRANSACCION) gto_fecha",
    "flota": f"""SELECT {EJ.format(f='b.Fecha')} ej, YEAR(b.Fecha) a, MONTH(b.Fecha) m, b.IdBien idbien, TRIM(bi.Descripcion) bien, TRIM(t.Concepto) tipo_gasto,
        TRIM(d.Descripcion) depto, TRIM(v.Descripcion) division, COUNT(*) n, SUM(b.Importe) ars
        FROM bienes_compras b LEFT JOIN bien bi ON bi.IdBien=b.IdBien LEFT JOIN bientipogasto t ON t.IdTipoGasto=b.IdTipoGasto
        LEFT JOIN biendepartamento d ON d.IdBienDpto=b.IdDepto LEFT JOIN biendivision v ON v.IdDivision=b.IdDivision
        WHERE b.Fecha IS NOT NULL GROUP BY ej, a, m, idbien, bien, tipo_gasto, depto, division""",
    "bienes": """SELECT b.IdBien idbien, TRIM(b.Descripcion) bien, b.IdStatus status, TRIM(d.Descripcion) depto, TRIM(v.Descripcion) division, b.FechaInicioCL, b.PeriodicidadCL
        FROM bien b LEFT JOIN biendepartamento d ON d.IdBienDpto=b.IdDepto LEFT JOIN biendivision v ON v.IdDivision=b.IdDivision""",
    "granos": f"""SELECT {EJ.format(f='m.fecha_cas')} ej, YEAR(m.fecha_cas) a, MONTH(m.fecha_cas) m, TRIM(c.Descripcion) concepto, COUNT(*) n, SUM(m.Importe) ars,
        COUNT(DISTINCT m.IdProductor) productores
        FROM costos_asoc_movs m LEFT JOIN costos_asociados c ON c.IdCosto=m.IdCosto WHERE m.IdStatus<>0 AND m.fecha_cas IS NOT NULL GROUP BY ej, a, m, concepto""",
    "fletes": f"""SELECT {EJ.format(f='Fecha')} ej, YEAR(Fecha) a, MONTH(Fecha) m, COUNT(DISTINCT IdTransaccion) viajes, SUM(Kms) km, SUM(TToneladas) t, SUM(Importe_Tar) ars,
        SUM(Fecha_Anula IS NOT NULL) anulados FROM fletes_plani WHERE Fecha>='2009-07-01' GROUP BY ej, a, m""",
    "presup": "SELECT p.IdEjercicio ej, COUNT(*) renglones, COUNT(DISTINCT p.IdCuenta) cuentas, SUM(p.Importe) importe FROM cnt_presup_item p GROUP BY p.IdEjercicio",
    "presup_cab": "SELECT * FROM cnt_presup",
    "contable": """SELECT (SELECT COUNT(*) FROM cnt_ccosto) ccosto, (SELECT COUNT(*) FROM cnt_cdmovim) cdmovim, (SELECT COUNT(*) FROM cnt_ccmovim) ccmovim,
        (SELECT COUNT(*) FROM cnt_area) areas, (SELECT COUNT(*) FROM cnt_departamento) deptos, (SELECT COUNT(*) FROM cnt_actividad) actividades,
        (SELECT COUNT(*) FROM cnt_tipogasto) tipos_gasto, (SELECT COUNT(*) FROM bien) bienes""",
    "cuentas": """SELECT i.IdEjercicio ej, YEAR(i.Fecha) a, MONTH(i.Fecha) m, SUBSTR(i.IdCuenta,1,4) negocio, SUBSTR(i.IdCuenta,1,6) sub6, p.IdSucursal suc, p.idarea area, p.IdDepartamento depto,
        p.IdActividad act, p.IdTipoGasto tg, (p.Descripcion REGEXP '^(COSTO|COMPRAS|AJUSTES? COSTO|VALUACION)') es_costo, COUNT(*) n, COUNT(DISTINCT i.IdCuenta) ctas,
        SUM(i.Debe-i.Haber) ars, SUM(i.IdCentro_Costo>0) con_cc
        FROM asientos_items i JOIN asientos x ON x.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
        WHERE i.IdCuenta LIKE '5%' AND i.IdEjercicio>=2011 AND x.Tipo<>'0' AND x.Concepto NOT LIKE '%nflaci%' AND x.Concepto NOT LIKE 'AJUSTE POR REEXPRESION%'
          AND NOT (DATE_FORMAT(x.Fecha,'%m-%d')='07-01' AND x.Concepto LIKE 'APERTURA%')
        GROUP BY ej, a, m, negocio, sub6, suc, area, depto, act, tg, es_costo""",
    "plan": """SELECT LEFT(IdCuenta,1) rubro, COUNT(*) ctas, SUM(EsImputable=1) imputables, SUM(IdSucursal>0) con_suc, SUM(idarea>0) con_area,
        SUM(IdDepartamento>0) con_depto, SUM(IdActividad>0) con_act, SUM(IdTipoGasto>0) con_tg FROM plan_cuentas WHERE LEFT(IdCuenta,1) IN ('4','5') GROUP BY rubro""",
    "n_neg": "SELECT SUBSTR(IdCuenta,1,4) k, TRIM(Descripcion) d FROM plan_cuentas WHERE IdCuenta LIKE '5%' AND Nivel=3",
    "n_suc": "SELECT IdSucursal k, TRIM(Descripcion) d FROM sucursales",
    "n_area": "SELECT IdArea k, TRIM(Descripcion) d FROM cnt_area",
    "n_depto": "SELECT IdDepartamento k, TRIM(Descripcion) d FROM cnt_departamento",
    "n_act": "SELECT IdActividad k, TRIM(Descripcion) d FROM cnt_actividad",
    "n_tg": "SELECT IdTipoGasto k, TRIM(Descripcion) d FROM cnt_tipogasto",
    "carga": "SELECT Ano a, COUNT(*) n, SUM(IdCentro_Costo>0) con_cc, SUM(IdSCC>0) con_scc FROM comprasitems WHERE Ano>2000 GROUP BY Ano",
}

FAMILIAS = [("Semillas", r"SEMILL"), ("Alfalfas", r"ALFALF"), ("Siembras asociadas y convenios", r"CONVENIO|SIEMBRA|INVERSION"),
            ("Importaciones", r"IMPO"), ("Sojas tratadas", r"SOJA"), ("Ventas en pack", r"PACK")]


def familia(det: str) -> str:
    d = (det or "").upper()
    for f, rx in FAMILIAS:
        if re.search(rx, d):
            return f
    return "Otros"


def _ej_lbl(e) -> str:
    try:
        return f"EJ{int(e) % 100:02d}"
    except Exception:
        return "s/f"


def _leer() -> dict:
    from db import conectar
    cn = conectar()
    R, errores = {}, {}
    try:
        for k, s in SQL.items():
            try:
                R[k] = pd.read_sql(s, cn)
            except Exception as e:
                errores[k] = str(e)[:300]
                R[k] = pd.DataFrame()
    finally:
        cn.close()
    R["_errores"] = errores
    return R


def _usd(df: pd.DataFrame, tc: dict) -> pd.Series:
    return df.apply(lambda r: (r["ars"] or 0) / tc.get((int(r["a"]), int(r["m"])), float("nan")) if pd.notna(r["a"]) else 0, axis=1)


def _pivot(df, fila, col, val, orden_cols=None):
    if df.empty:
        return {"x": [], "series": []}
    p = df.pivot_table(index=fila, columns=col, values=val, aggfunc="sum", fill_value=0).sort_index()
    cols = orden_cols or list(p.sum().sort_values(ascending=False).index)
    return {"x": [_ej_lbl(e) for e in p.index], "series": [{"n": str(c), "d": [round(float(v), 4) for v in p[c]]} for c in cols if c in p]}


def calcular() -> dict:
    t0 = time.time()
    R = _leer()
    tc = {(int(r.a), int(r.m)): float(r.tc) for r in R["tc"].itertuples()} if not R["tc"].empty else {}
    out = {"medido": time.strftime("%Y-%m-%d %H:%M"), "errores": R["_errores"]}

    # ---- negocios especiales
    U = R["ne_unid"].copy()
    U["familia"] = U["detalle"].map(familia)
    fam = dict(zip(U.idunidad, U.familia))
    M = R["ne_mov"].copy()
    if not M.empty:
        M["usd"] = _usd(M, tc) / 1e6
        M["familia"] = M.idunidad.map(fam).fillna("Otros")
        M = M[M.ej >= 2010]
    G = R["ne_gto"].copy()
    if not G.empty:
        G["usd"] = _usd(G, tc) / 1e6
        G["familia"] = G.idunidad.map(fam).fillna("Otros")
        G = G[G.ej >= 2010]
    S = R["ne_scc"].copy()
    S["ap"] = pd.to_datetime(S["Fecha_Ap"], errors="coerce")
    S["ej_ap"] = S.ap.dt.year + (S.ap.dt.month >= 7)
    S["cerrado"] = pd.to_datetime(S["Fecha_Cierre"], errors="coerce").notna()
    S["familia"] = S.idunidad.map(fam).fillna("Otros")
    activos = set(zip(M[M.ej >= M.ej.max() - 1].idunidad, [1] * len(M))) if not M.empty else set()
    ult = M.groupby("idunidad").ej.max().to_dict() if not M.empty else {}
    S["ult_mov"] = S.idunidad.map(ult)
    porej = M.groupby("ej").agg(n=("n", "sum"), usd=("usd", "sum"), unidades=("idunidad", "nunique")).reset_index() if not M.empty else pd.DataFrame()
    gej = G.groupby("ej").usd.sum() if not G.empty else pd.Series(dtype=float)
    out["negocios"] = {
        "kpi": {"unidades": int(len(U)), "subunidades": None, "subcentros": int(len(S)), "cerrados": int(S.cerrado.sum()),
                "sin_fecha_ap": int(S.ap.isna().sum()), "mov_total_usd": round(float(M.usd.sum()), 2) if not M.empty else 0,
                "gto_total_usd": round(float(G.usd.sum()), 2) if not G.empty else 0, "cobertura": N.registros(R["ne_cobertura"])[0] if not R["ne_cobertura"].empty else {}},
        "serie": {"x": [_ej_lbl(e) for e in porej.ej], "mov_usd": [round(float(v), 3) for v in porej.usd], "gto_usd": [round(float(gej.get(e, 0)), 3) for e in porej.ej],
                  "movimientos": [int(v) for v in porej.n], "unidades": [int(v) for v in porej.unidades]},
        "por_familia": _pivot(M, "ej", "familia", "usd"),
        "gastos_por_concepto": _pivot(G[G.ej >= 2016] if not G.empty else G, "ej", "gasto", "usd"),
        "aperturas": _pivot(S.assign(uno=1).dropna(subset=["ej_ap"]), "ej_ap", "familia", "uno"),
        "unidades": sorted([{"id": int(u.idunidad), "unidad": u.detalle, "familia": u.familia,
                             "subcentros": int((S.idunidad == u.idunidad).sum()), "cerrados": int(((S.idunidad == u.idunidad) & S.cerrado).sum()),
                             "mov_usd": round(float(M[M.idunidad == u.idunidad].usd.sum()), 3) if not M.empty else 0,
                             "gto_usd": round(float(G[G.idunidad == u.idunidad].usd.sum()), 3) if not G.empty else 0,
                             "desde": _ej_lbl(M[M.idunidad == u.idunidad].ej.min()) if not M.empty and (M.idunidad == u.idunidad).any() else "",
                             "hasta": _ej_lbl(ult.get(u.idunidad)) if u.idunidad in ult else ""} for u in U.itertuples()], key=lambda x: -x["id"]),
    }

    # ---- flota
    F = R["flota"].copy()
    if not F.empty:
        F["usd"] = _usd(F, tc) / 1e6
        F["ars_m"] = F.ars / 1e6
        F["mes"] = F.a.astype(int).astype(str) + "-" + F.m.astype(int).map("{:02d}".format)
        fm = F.groupby("mes").agg(ars=("ars_m", "sum"), usd=("usd", "sum")).reset_index().sort_values("mes")
        fe = F.groupby("ej").agg(ars=("ars_m", "sum"), usd=("usd", "sum"), n=("n", "sum"), bienes=("idbien", "nunique")).reset_index()
        ult_ej = int(F.ej.max())
        bb = F[F.ej >= ult_ej - 1].groupby(["bien", "depto"]).usd.sum().sort_values(ascending=False).head(15).reset_index()
        out["flota"] = {
            "kpi": {"desde": fm.mes.iloc[0], "hasta": fm.mes.iloc[-1], "tipos_cargados": sorted(F.tipo_gasto.dropna().unique().tolist()),
                    "bienes_con_gasto": int(F.idbien.nunique()), "bienes_maestro": int(len(R["bienes"])),
                    "sin_depto_usd": round(float(F[F.depto.isna() | F.depto.str.upper().str.contains("NO APLICA", na=False)].usd.sum()), 3)},
            "mensual": {"x": fm.mes.tolist(), "ars": [round(float(v), 3) for v in fm.ars], "usd": [round(float(v), 4) for v in fm.usd]},
            "serie": {"x": [_ej_lbl(e) for e in fe.ej], "ars": [round(float(v), 2) for v in fe.ars], "usd": [round(float(v), 3) for v in fe.usd],
                      "bienes": [int(v) for v in fe.bienes], "usd_por_bien": [round(float(u / b), 4) if b else 0 for u, b in zip(fe.usd, fe.bienes)]},
            "por_depto": _pivot(F.assign(depto=F.depto.fillna("Sin departamento")), "ej", "depto", "usd"),
            "por_division": _pivot(F.assign(division=F.division.fillna("Sin división")), "ej", "division", "usd"),
            "por_tipo": _pivot(F.assign(tipo_gasto=F.tipo_gasto.fillna("Sin tipo")), "ej", "tipo_gasto", "usd"),
            "top_bienes": N.registros(bb.round(4)),
        }
    else:
        out["flota"] = {}

    # ---- granos: costos asociados
    Gr = R["granos"].copy()
    if not Gr.empty:
        Gr["usd"] = _usd(Gr, tc) / 1e6
        Gr = Gr[Gr.ej >= 2015]
        ge = Gr.groupby("ej").agg(usd=("usd", "sum"), n=("n", "sum"), ars=("ars", "sum")).reset_index()
        top = list(Gr.groupby("concepto").usd.sum().sort_values(ascending=False).head(8).index)
        Gr["concepto8"] = Gr.concepto.where(Gr.concepto.isin(top), "Otros conceptos")
        out["granos"] = {"serie": {"x": [_ej_lbl(e) for e in ge.ej], "usd": [round(float(v), 3) for v in ge.usd], "movimientos": [int(v) for v in ge.n],
                                   "ars": [round(float(v) / 1e6, 1) for v in ge.ars]},
                         "por_concepto": _pivot(Gr, "ej", "concepto8", "usd", top + ["Otros conceptos"]),
                         "conceptos": N.registros(Gr.groupby("concepto").agg(usd=("usd", "sum"), n=("n", "sum")).sort_values("usd", ascending=False).reset_index().round(4))}
    else:
        out["granos"] = {}

    # ---- fletes propios
    Fl = R["fletes"].copy()
    if not Fl.empty:
        Fl["usd"] = _usd(Fl, tc) / 1e6
        fe = Fl.groupby("ej").agg(viajes=("viajes", "sum"), km=("km", "sum"), t=("t", "sum"), usd=("usd", "sum"), anulados=("anulados", "sum")).reset_index()
        fe = fe[fe.ej >= 2010]
        out["fletes"] = {"serie": {"x": [_ej_lbl(e) for e in fe.ej], "viajes": [int(v) for v in fe.viajes], "km_miles": [round(float(v) / 1e3, 1) for v in fe.km],
                                   "t_miles": [round(float(v) / 1e3, 1) for v in fe.t], "usd": [round(float(v), 3) for v in fe.usd],
                                   "km_por_viaje": [round(float(k / v), 1) if v else 0 for k, v in zip(fe.km, fe.viajes)],
                                   "anulados": [int(v) for v in fe.anulados]}}
    else:
        out["fletes"] = {}

    # ---- plan de cuentas: el árbol de centros de costo que DESAB usa de hecho
    Cu = R["cuentas"].copy()
    if not Cu.empty:
        Cu["usd"] = _usd(Cu, tc) / 1e6
        nm = {k: dict(zip(R["n_" + k].k, R["n_" + k].d)) if not R["n_" + k].empty else {} for k in ("neg", "suc", "area", "depto", "act", "tg")}
        Cu["negocio_n"] = Cu.negocio.map(nm["neg"]).fillna(Cu.negocio)
        for k, c in (("suc", "suc"), ("area", "area"), ("depto", "depto"), ("act", "act"), ("tg", "tg")):
            Cu[c + "_n"] = Cu[c].map(lambda v, d=nm[k]: d.get(v) if v and v > 0 else None).fillna("Sin dato")
        Cu["es_costo"] = Cu.es_costo.fillna(0).astype(int)
        COSTO6 = ("510101", "510102", "510103", "510104", "510112", "510910")
        FIN_TG = ("FINANCIEROS", "INGRESOS FINANCIEROS", "RES DE INV EN ENTES RELACIONADOS")
        Cu["clase"] = "estructura"
        Cu.loc[Cu.negocio == "5102", "clase"] = "granos"
        Cu.loc[(Cu.clase == "estructura") & ((Cu.es_costo == 1) | Cu.sub6.isin(COSTO6)), "clase"] = "costo"
        Cu.loc[(Cu.clase == "estructura") & ((Cu.sub6 == "510603") | Cu.tg_n.isin(FIN_TG)), "clase"] = "financiero"
        Gs = Cu[Cu.clase == "estructura"]
        Cm = Cu[Cu.clase == "costo"]
        Fi = Cu[Cu.clase == "financiero"].groupby("ej").usd.sum()
        ge = Gs.groupby("ej").agg(usd=("usd", "sum"), n=("n", "sum"), con_cc=("con_cc", "sum")).reset_index()
        ce = Cm.groupby("ej").usd.sum()

        def top(df, col, k=8):
            t = list(df[df.ej >= 2022].groupby(col).usd.sum().sort_values(ascending=False).head(k).index)
            return df.assign(**{col: df[col].where(df[col].isin(t), "Resto")}), t + ["Resto"]

        def piv(col, k=8):
            df, orden = top(Gs, col, k)
            return _pivot(df, "ej", col, "usd", orden)
        ult = Gs[Gs.ej == 2026]
        suc26 = ult.groupby("suc_n").usd.sum().sort_values(ascending=False)
        out["cuentas"] = {
            "plan": N.registros(R["plan"]),
            "serie": {"x": [_ej_lbl(e) for e in ge.ej], "gastos_usd": [round(float(v), 3) for v in ge.usd], "costo_usd": [round(float(ce.get(e, 0)), 3) for e in ge.ej], "financiero_usd": [round(float(Fi.get(e, 0)), 3) for e in ge.ej],
                      "renglones": [int(v) for v in ge.n], "pct_con_cc": [round(100 * float(c) / float(n), 1) if n else 0 for c, n in zip(ge.con_cc, ge.n)]},
            "por_negocio": piv("negocio_n", 9), "por_sucursal": piv("suc_n", 10), "por_area": piv("area_n", 9), "por_depto": piv("depto_n", 9),
            "por_actividad": piv("act_n", 9), "por_tipo": piv("tg_n", 9),
            "sin_dato_26": {k: round(float(ult[ult[k + "_n"] == "Sin dato"].usd.sum()), 3) for k in ("suc", "area", "depto", "act", "tg")},
            "total_gastos_26": round(float(ult.usd.sum()), 3),
            "sucursales_26": [{"sucursal": k, "usd": round(float(v), 3)} for k, v in suc26.items()],
        }
    else:
        out["cuentas"] = {}

    # ---- presupuesto y estructura contable
    out["presupuesto"] = {"items": N.registros(R["presup"]), "cabecera": N.registros(R["presup_cab"])}
    out["contable"] = {"kpi": N.registros(R["contable"])[0] if not R["contable"].empty else {},
                       "carga": N.registros(R["carga"].sort_values("a")) if not R["carga"].empty else []}
    out["segundos"] = round(time.time() - t0, 1)
    FOTO.write_text(json.dumps(N.limpio(out), ensure_ascii=False, default=str), encoding="utf-8")
    return out


def datos() -> dict:
    if not FOTO.exists():
        calcular()
    d = json.loads(FOTO.read_text(encoding="utf-8"))
    p = AQUI / "conclusiones.json"
    d["conclusiones"] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    try:
        R = json.loads((AQUI.parent / "rentabilidad" / "roic_descompuesto.json").read_text(encoding="utf-8"))
        d["ventas"] = {_ej_lbl(r["ej"]): r["ventas"] for r in R}
    except Exception:
        d["ventas"] = {}
    return d


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route

    async def h(r):
        try:
            return N.ok(await run_in_threadpool(datos))
        except Exception as e:
            return N.err(e)

    async def rc(r):
        try:
            await run_in_threadpool(calcular)
            return N.ok(await run_in_threadpool(datos))
        except Exception as e:
            return N.err(e)
    return [Route("/api/centros/datos", h), Route("/api/centros/recalcular", rc, methods=["POST"])]


if __name__ == "__main__":
    d = calcular()
    print(json.dumps(N.limpio(d), ensure_ascii=False, default=str)[:200], d["errores"], d["segundos"])
