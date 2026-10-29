"""Comercial · vendedores: ranking, eficiencia y atención, retención y renovación de la cartera, y clientes nuevos y perdidos
por zona (plaza), integrados con el EVA de cada plaza.

GET  /api/comercial/resumen                 ranking e indicadores de cada vendedor (3 períodos), zonas, flujos de clientes por
                                            zona y ejercicio, conciliación con la foto de lo real, definiciones y hallazgos
GET  /api/comercial/vendedor?id=N           ficha del vendedor: indicadores contra la mediana, venta mensual de la cartera,
                                            plazas, rubros, plazos y sus clientes uno por uno con su estado
GET  /api/comercial/clientes?lista=&plaza=&vend=   listas: perdidos_ytd · perdidos_ltm · perdidos_ejNN · nuevos_ytd ·
                                            nuevos_ltm · nuevos_ejNN · recuperados_ltm · riesgo
GET  /api/comercial/plazas                  métricas por plaza para el mapa del módulo de mercado (forma en _plazas)
GET  /api/comercial/estado                  fuente del vendedor y estado de la extracción del ERP
POST /api/comercial/extraer                 lee del ERP el vendedor de cada comprobante desde 2022/23 (en segundo plano)

Permisos: módulo «comercial» de acceso/. Un usuario con número de vendedor (perfil Vendedor) ve sólo su cartera: su fila del
ranking (con su puesto), su ficha y sus clientes; las zonas y los flujos le llegan agregados, sin nombres de otros vendedores.
"""
from __future__ import annotations

import datetime as dt
import threading
import traceback

import numpy as np

import nucleo as N

from . import analisis as A

TITULO = "Comercial: vendedores, clientes nuevos y perdidos por zona"
_ext = {"corriendo": False, "paso": None, "error": None, "fin": None}


def _vend(request) -> int | None:
    v = getattr(request.state, "vendedor", None)
    try:
        return int(v) if v else None
    except (TypeError, ValueError):
        return None


def _publico(D: dict) -> dict:
    return {k: v for k, v in D.items() if not k.startswith("_")}


def resumen(vid: int | None = None) -> dict:
    T = A.armar()
    D = _publico(T)
    D["n_vendedores"] = len(T["vendedores"])
    D["listas"] = {k: v[:60] for k, v in T["listas"].items()}
    if vid:
        D["vendedores"] = [o for o in T["vendedores"] if o["id"] == vid]
        D["listas"] = {k: [x for x in v if x["vend"] == vid][:60] for k, v in T["listas"].items()}
        D["zonas"] = [{**z, "vendedores": [x for x in z["vendedores"] if x["id"] == vid]} for z in T["zonas"]]
        D["hallazgos"] = []
        D["sin_vendedor"] = None
        D["solo_vendedor"] = vid
    return D


def _estado_cli(r) -> str:
    if r.perdido:
        return "perdido"
    if r.riesgo:
        return "en riesgo"
    if r.nuevo_ytd or r.nuevo_ltm:
        return "nuevo"
    if r.recup_ltm:
        return "recuperado"
    if r.trad and r.v_ltm > 0.5:
        return "tradicional"
    if r.v_ltm > 0.5:
        return "activo"
    return "sin compras 12 m"


def _num(x):
    try:
        return None if x is None or x != x else float(x)
    except TypeError:
        return None


def vendedor(vid: int) -> dict:
    D = A.armar()
    o = next((x for x in D["vendedores"] if x["id"] == vid), None)
    if o is None and vid == 0:
        o = D["sin_vendedor"]
    if o is None:
        raise ValueError("No hay cartera para ese vendedor.")
    T = D["_T"]
    d = T[T.vend == vid] if vid else T[T.vend <= 0]
    eu = f"ej{D['ej_ult'] % 100}"
    clientes = []
    for cli, r in d.sort_values("v_ltm", ascending=False).iterrows():
        if r.v_ltm == 0 and r.v_p1 == 0 and r[f"v_{eu}"] == 0 and r.v_ytd == 0:
            continue
        g = _num(r.grado)
        clientes.append({"cli": int(cli), "nombre": r.nombre, "plaza": r.plaza, "estado": _estado_cli(r),
                         "v_ltm": float(r.v_ltm), "v_p1": float(r.v_p1), "v_ytd": float(r.v_ytd), "va_ytd": float(r.va_ytd), "v_eu": float(r[f"v_{eu}"]),
                         "mb_pct": float(1 - r.k_ltm / r.v_ltm) if r.v_ltm > 1 else None, "plazo": float(r.plazo), "plazo_est": bool(r.plazo_est),
                         "grado": int(g) if g is not None else None, "pd": _num(r.pd), "atraso": _num(r.atraso),
                         "meses": int(r.mes_ltm), "rubros": int(r.rub_ltm), "fac": int(r.f_ltm), "sin_compra": int(r.sin_compra),
                         "ultima": A.ym(int(r.lp)) if r.lp >= 0 else None, "desde": A.ym(int(r.fp)) if r.fp >= 0 else None,
                         "credito": float(r.credito_ltm), "motivo": r.riesgo_motivo or None, "vfuente": r.vfuente})
    S, m0, clis = D["_S"]
    sel = np.isin(clis, d.index.values)
    c = A.mi(D["cerrado"])
    serie = {}
    for ej in (D["ej_ult"] - 1, D["ej_ult"], D["ej_act"]):
        a, b = A.ej_meses(ej)
        serie[f"EJ{ej % 100}"] = [float(S[sel, m - m0].sum()) if m0 <= m <= c else None for m in range(a, b + 1)]
    rel = [x for x in D["vendedores"] if x["ltm"]["venta"] >= A.MIN_RANK]

    def med(f):
        v = [f(x) for x in rel if f(x) is not None]
        return float(np.median(v)) if v else None
    mediana = {"mb_pct": med(lambda x: x["ltm"]["mb_pct"]), "contrib_pct": med(lambda x: x["ltm"]["contrib_pct"]),
               "crec": med(lambda x: x["ytd"]["crec"]), "nrr": med(lambda x: x["rel"]["nrr"]), "grr": med(lambda x: x["rel"]["grr"]),
               "ret_trad": med(lambda x: x["rel"]["ret_trad"]), "renov": med(lambda x: x["rel"]["renov"]), "meses": med(lambda x: x["ltm"]["meses"]),
               "rubros": med(lambda x: x["ltm"]["rubros"]), "vpc": med(lambda x: x["ltm"]["vpc"]), "hhi": med(lambda x: x["ltm"]["hhi"]),
               "plazo": med(lambda x: x["ltm"]["plazo"]), "riesgo_alto": med(lambda x: x["rel"]["riesgo_alto"]),
               "atraso": med(lambda x: x["rel"]["atraso"]), "activos": med(lambda x: x["ltm"]["activos"]), "fac": med(lambda x: x["ltm"]["fac"]),
               "multi": med(lambda x: x["ltm"]["multi"]), "n80": med(lambda x: x["ltm"]["n80"])}
    return {"vendedor": o, "clientes": clientes, "serie": serie, "mediana": mediana, "cerrado": D["cerrado"], "ej_ult": D["ej_ult"],
            "ej_act": D["ej_act"], "periodos": D["periodos"], "def": D["def"], "n_vendedores": len(D["vendedores"]), "wacc": D["wacc"],
            "n_rank": len(rel)}


def clientes(lista: str, plaza: str | None, vend: int | None) -> dict:
    D = A.armar()
    if lista not in D["listas"]:
        raise ValueError(f"Lista inexistente. Opciones: {', '.join(D['listas'])}")
    L = D["listas"][lista]
    if plaza:
        L = [x for x in L if x["plaza"] == plaza]
    if vend is not None:
        L = [x for x in L if (x["vend"] or 0) == vend]
    return {"lista": lista, "clientes": L, "total": sum(x["venta"] for x in L), "n": len(L)}


def _plazas(vid: int | None = None) -> dict:
    """Para el mapa por zonas (mercado/). Forma:
    {cerrado, ej_ult, ej_act, plazas: [{plaza, venta_12m, venta_12m_ant, crec_12m, venta_ytd, venta_ytd_ant, crec_ytd, mb_pct,
      eva_12m, eva_ej, clientes_activos, tradicionales, retencion_tradicionales, clientes_en_riesgo,
      ej:{ej, etq, nuevos, venta_nuevos, perdidos, venta_perdida, recuperados, venta_recuperados, retenidos, activos_ini, activos, nrr, grr},
      ytd:{… lo mismo para el ejercicio en curso a la fecha …},
      vendedores:[{id, nombre, venta_12m, indice}], n_vendedores}]}"""
    D = A.armar()
    keep = ("nuevos", "venta_nuevos", "perdidos", "venta_perdida", "recuperados", "venta_recuperados", "retenidos", "activos_ini",
            "activos", "nrr", "grr")

    def fl(f):
        return ({k: f[k] for k in keep} | {"ej": f["ej"], "etq": f["etq"]}) if f else None
    out = []
    for z in D["zonas"]:
        vs = [{"id": v["id"], "nombre": v["nombre"], "venta_12m": v["venta"], "indice": v["indice"]} for v in z["vendedores"]]
        if vid:
            vs = [v for v in vs if v["id"] == vid]
        out.append({"plaza": z["plaza"], "venta_12m": z["venta"], "venta_12m_ant": z["venta_ant"], "crec_12m": z["crec_ltm"],
                    "venta_ytd": z["venta_ytd"], "venta_ytd_ant": z["venta_ytd_ant"], "crec_ytd": z["crec"], "mb_pct": z["mb_pct"],
                    "eva_12m": z["eva"], "eva_ej": z["eva_ej"], "clientes_activos": z["clientes"], "tradicionales": z["trad"],
                    "retencion_tradicionales": z["ret_trad"], "clientes_en_riesgo": z["riesgo"],
                    "ej": fl(z["flujo"]["ej"]), "ytd": fl(z["flujo"]["ytd"]), "vendedores": vs, "n_vendedores": z["n_vendedores"]})
    return {"cerrado": D["cerrado"], "ej_ult": D["ej_ult"], "ej_act": D["ej_act"], "plazas": out}


def _extraer(usuario):
    from . import extraer as EX
    _ext.update(corriendo=True, error=None, paso="leyendo comprobantes con vendedor")
    try:
        EX.extraer(log=lambda t: _ext.update(paso=str(t).strip()))
        N.historial(usuario, "comercial", "extraer vendedor por comprobante", "")
    except Exception as e:
        traceback.print_exc()
        _ext["error"] = f"{type(e).__name__}: {e}"
    finally:
        _ext.update(corriendo=False, fin=dt.datetime.now().isoformat(timespec="seconds"), paso=None)


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route

    def q(r, k, d=None):
        return r.query_params.get(k) or d

    async def h_resumen(r):
        try:
            return N.ok(await run_in_threadpool(resumen, _vend(r)))
        except Exception as e:
            return N.err(e)

    async def h_vendedor(r):
        try:
            v = _vend(r)
            vid = v if v else int(q(r, "id", "0"))
            return N.ok(await run_in_threadpool(vendedor, vid))
        except ValueError as e:
            return N.err(e, 404)
        except Exception as e:
            return N.err(e)

    async def h_clientes(r):
        try:
            v = _vend(r)
            vq = q(r, "vend")
            vend = v if v else (int(vq) if vq not in (None, "") else None)
            return N.ok(await run_in_threadpool(clientes, q(r, "lista", "perdidos_ytd"), q(r, "plaza"), vend))
        except ValueError as e:
            return N.err(e, 400)
        except Exception as e:
            return N.err(e)

    async def h_plazas(r):
        try:
            return N.ok(await run_in_threadpool(_plazas, _vend(r)))
        except Exception as e:
            return N.err(e)

    async def h_estado(r):
        from . import extraer as EX
        meta = None
        try:
            E = EX.leer()
            meta = E["meta"] if E else None
        except Exception:
            pass
        return N.ok(extraccion=_ext, erp=meta, fuente="erp" if meta else "propuesta")

    async def h_extraer(r):
        if not N.edita(r) or _vend(r):
            return N.solo_lectura()
        if _ext["corriendo"]:
            return N.ok(ya=True)
        threading.Thread(target=_extraer, args=(N.usuario(r),), daemon=True).start()
        return N.ok()

    return [Route("/api/comercial/resumen", h_resumen), Route("/api/comercial/vendedor", h_vendedor),
            Route("/api/comercial/clientes", h_clientes), Route("/api/comercial/plazas", h_plazas),
            Route("/api/comercial/estado", h_estado), Route("/api/comercial/extraer", h_extraer, methods=["POST"])]
