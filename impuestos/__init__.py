"""Impuestos y cierre mensual: el gemelo digital de las tareas contables e impositivas de DESAB.

Lee el ERP (sólo lectura), calcula el Convenio Multilateral, las tasas municipales y la posición de IVA, propone los
asientos del cierre para cargar en Clarion, concilia retenciones y percepciones, y busca dónde se paga de más o antes de
tiempo. Reemplaza las planillas 1, 2, 3, 5, 6 y 7 de IIBB, la DDJ IVA y las composiciones de cuentas.

GET  /api/impuestos/estado                       resumen: reglas, histórico, ERP, asientos pendientes, próximos vencimientos
GET  /api/impuestos/historico                    serie mensual de IIBB, IVA y tasas (planillas presentadas)
POST /api/impuestos/historico/importar           sube zip, xlsx o txt presentados (multipart, campo «archivos»)
GET  /api/impuestos/liquidacion?periodo=&fuente= liquidación del mes (fuente: planilla | erp)
GET  /api/impuestos/calibracion?periodo=         motor contra planilla presentada
POST /api/impuestos/calibracion/erp              aprende los factores contabilidad → base de IIBB {meses}
POST /api/impuestos/asientos/proponer            {periodo, tipos, fuente} arma y guarda las propuestas
GET  /api/impuestos/asientos?periodo=            lista · GET /api/impuestos/asientos/{id} · POST …/{id}/resolver {estado, nota}
GET  /api/impuestos/asientos/excel?ids=|periodo= Excel para cargar en Clarion
POST /api/impuestos/conciliacion                 multipart: externo (Mis Retenciones o padrón) + mayor (o cuenta y periodo)
GET  /api/impuestos/controles                    controles mensuales: libro IVA contra DDJJ, SIFERE contra liquidación
POST /api/impuestos/controles/libro              multipart: TXT del Libro IVA Digital + Mis Comprobantes → cruce por comprobante
GET  /api/impuestos/optimizador                  palancas con su efecto anual
POST /api/impuestos/optimizador/simular          {periodo, coef} recalcula un mes con otros coeficientes
GET  /api/impuestos/reglas · POST /api/impuestos/reglas {cambios, motivo}
GET  /api/impuestos/calendario?mes=              tareas y vencimientos del mes con su estado
"""
from __future__ import annotations

import calendar
import datetime as dt
import statistics as st
import threading
import traceback

from starlette.concurrency import run_in_threadpool
from starlette.responses import Response
from starlette.routing import Route

import nucleo as N

TITULO = "Impuestos y cierre mensual"
P = "/api/impuestos"
_bloqueo = threading.Lock()

# Tareas del Departamento de Impuestos (Descriptivo tareas impuestos 29/06/2026 y Controles impuestos) con su momento en el
# mes y la pantalla de la plataforma que la resuelve. dia: día del mes; «semanal» = todos los lunes; jueves = C18.
CALENDARIO = [
    ("Control de correlatividad por punto de venta", "semanal", "Contable", "Sistemas / Impuestos", "Calendario"),
    ("Cruce ARCA contra liquidaciones de granos", "semanal", "Contable", "Granos", "Calendario"),
    ("C18: compras de granos para exportación", "jueves", "Impositivo", "Impuestos", "Calendario"),
    ("Reverso de provisiones del mes anterior", 1, "Contable", "Contabilidad", "Asientos › Reverso"),
    ("Certificados de retención contra reportes y mayor (IIBB, IVA, SUSS, Ganancias)", 3, "Contable", "Impuestos", "Conciliación"),
    ("Control de libros IVA contra el mayor", 5, "Contable", "Impuestos", "IVA"),
    ("Sellos y agente de retención Santa Fe (1ª quincena)", 10, "Impositivo", "Impuestos", "Calendario"),
    ("Padrones ARBA, API, DGR Córdoba y La Pampa contra lo contabilizado", 13, "Contable", "Impuestos", "Conciliación"),
    ("Convenio Multilateral: DDJJ y deducciones en SIFERE", 14, "Impositivo", "Impuestos / Estudio", "Ingresos Brutos"),
    ("Provisión de Ingresos Brutos", 14, "Contable", "Impuestos", "Asientos › IIBB"),
    ("Régimen de compras y ventas e IVA Digital", 15, "Impositivo", "Impuestos / Estudio", "IVA"),
    ("Mis Retenciones de IVA y Ganancias", 20, "Contable", "Impuestos", "Conciliación"),
    ("DDJJ de IVA y asiento de IVA", 20, "Impositivo", "Estudio / Impuestos", "Asientos › IVA"),
    ("Tasas municipales: provisión y pago (8 municipios)", 17, "Impositivo", "Impuestos", "Asientos › Tasas"),
    ("Sellos y agente de retención Santa Fe (2ª quincena)", 25, "Impositivo", "Impuestos", "Calendario"),
    ("Retenciones SUSS (quincenal)", 7, "Impositivo", "Impuestos", "Calendario"),
    ("Provisiones de fin de mes (CyO, granos, cuentas a pagar no facturadas)", 31, "Contable", "Contabilidad", "Asientos"),
]


def _reglas():
    from . import reglas as RG
    return RG.leer()


def _per_anterior(per: str) -> str:
    y, m = int(per[:4]), int(per[5:7])
    y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return f"{y}-{m:02d}"


# ------------------------------------------------------------------ liquidación del mes
def liquidacion(periodo: str, fuente: str = "planilla") -> dict:
    from . import historico as H, motor as M
    R = _reglas()
    T = H.leer_todo()
    reg = T.get(periodo, {})
    if fuente == "planilla":
        if "iibb" not in reg:
            raise ValueError(f"No hay planilla presentada de {periodo}: importala en Histórico o calculá con fuente=erp")
        b = M.base_desde_historico(reg)
        L = M.liquidar_cm(R, b, coef=reg["iibb"].get("coef"))
        if reg["iibb"].get("negocio"):
            L["negocio_motor"] = L["negocio"]
            L["negocio"] = dict(reg["iibb"]["negocio"])
            prod = L["negocio_motor"].get("produccion", 0.0)
            if prod and "granos" in L["negocio"]:
                L["negocio"]["granos"] -= prod
                L["negocio"]["produccion"] = prod
        ing, tc = b["ingresos_sucursal"], b["tc"]
        tasas = M.tasas(R, ing, (reg.get("tasas") or {}).get("municipios"))
        avisos = []
    else:
        b, avisos = estimar(periodo, R, T)
        L = M.liquidar_cm(R, b)
        ing, tc = b["ingresos_sucursal"], b.get("tc")
        tasas = M.tasas(R, ing, None)
    iva = None
    if reg.get("iva"):
        v = reg["iva"]
        iva = {"entrada": v, "posicion": M.posicion_iva(v.get("df") or 0, v.get("cf") or 0, v.get("ret") or 0, v.get("perc") or 0,
                                                        v.get("sld_inicio") or 0, v.get("credito_814") or 0, v.get("devoluciones") or 0)}
    prorr = M.prorrateo(R, L["negocio"].get("agronomia", 0.0), ing)
    return N.limpio({"periodo": periodo, "fuente": fuente, "cm": L, "tasas": tasas, "iva": iva, "prorrateo": prorr, "tc": tc,
                     "origen": b.get("origen"), "avisos": avisos, "conceptos": b.get("conceptos")})


def estimar(periodo: str, R: dict, T: dict) -> tuple[dict, list]:
    """Base del mes desde la contabilidad, corregida con los factores aprendidos de las planillas presentadas."""
    from . import erp as E
    b = E.base_mes(R, periodo)
    avisos = []
    fac = R.get("factores_erp") or {}
    if not fac.get("actividades"):
        avisos.append("Sin factores de calibración: la base sale directa de la contabilidad. Corré «Calibrar con planillas» en Ingresos Brutos.")
    else:
        art2 = {}
        for cod, f in fac["actividades"].items():
            src = f.get("desde") or cod
            tot = b["art2"].get(src, 0.0) + sum((b["art11"].get(src) or {}).values())
            if f.get("regimen") == "art11":
                rep = f.get("reparto") or {}
                b["art11"][cod] = {j: tot * f["factor"] * p for j, p in rep.items()}
            else:
                art2[cod] = tot * f["factor"]
        for cod in list(b["art11"]):
            if cod not in fac["actividades"]:
                b["art11"].pop(cod)
        b["art2"] = art2
        avisos.append(f"Base estimada con factores aprendidos de {', '.join(fac.get('meses', []))}.")
    prev = T.get(_per_anterior(periodo), {}).get("iibb")
    b["saf_anterior"] = {j: (prev["jur"][j].get("saldo_favor") or 0.0) for j in prev["jur"]} if prev else {}
    if not prev:
        avisos.append("Sin saldo a favor del mes anterior: falta la planilla o la liquidación del mes previo.")
    try:
        b["deducciones"] = E.deducciones_mes(R, periodo)
    except Exception:
        sif = T.get(periodo, {}).get("sifere") or {}
        b["deducciones"] = {}
        for tipo, d in sif.items():
            for j, v in d.items():
                b["deducciones"].setdefault(j, {})[tipo] = v
        avisos.append("Deducciones tomadas de los TXT de SIFERE del mes (sin VPN no se lee el mayor)." if sif else
                      "Sin deducciones: conectá la VPN para leer retenciones, percepciones y bancarias del mayor.")
    if prev and prev.get("prorrateo"):
        b["tc"] = prev["prorrateo"].get("tc")
    return b, avisos


def calibrar_erp(meses: list[str], quien: str) -> dict:
    """Aprende, mes a mes, cuánto de cada grupo de cuentas termina en cada actividad de la planilla presentada."""
    from . import erp as E, historico as H, reglas as RG
    R = RG.leer()
    T = H.leer_todo()
    DERIVADAS = {"201300": "466932", "466110": "473003", "522099": "523090", "702099": "466932", "721030": "466932"}
    obs, reparto = {}, {}
    usados = []
    for per in meses:
        reg = T.get(per, {}).get("iibb")
        if not reg:
            continue
        try:
            b = E.base_mes(R, per)
        except Exception:
            continue
        usados.append(per)
        for cod, a in reg["actividades"].items():
            tot_pl = sum(a["base"].values())
            src = cod if (cod in b["art2"] or cod in b["art11"]) else DERIVADAS.get(cod)
            if not src:
                continue
            tot_erp = b["art2"].get(src, 0.0) + sum((b["art11"].get(src) or {}).values())
            if abs(tot_erp) < 1:
                continue
            obs.setdefault(cod, {"desde": src if src != cod else None, "regimen": a["regimen"], "f": []})["f"].append(tot_pl / tot_erp)
            if a["regimen"] == "art11" and tot_pl:
                for j, v in a["base"].items():
                    reparto.setdefault(cod, {}).setdefault(j, []).append(v / tot_pl)
    if not usados:
        raise ValueError("No hay meses con planilla presentada y contabilidad disponible para calibrar")
    act = {}
    for cod, o in obs.items():
        act[cod] = {"factor": st.median(o["f"]), "desde": o["desde"], "regimen": o["regimen"], "dispersion": (max(o["f"]) - min(o["f"])) if len(o["f"]) > 1 else 0}
        if cod in reparto:
            act[cod]["reparto"] = {j: st.mean(v) for j, v in reparto[cod].items()}
    RG.guardar({"factores_erp": {"meses": usados, "actividades": act, "calibrado": dt.date.today().isoformat()}}, quien, f"calibración contra {len(usados)} planillas")
    return {"meses": usados, "actividades": act}


# ------------------------------------------------------------------ asientos
def proponer(periodo: str, tipos: list[str], fuente: str, quien: str) -> list[dict]:
    from . import asientos as A, erp as E, reglas as RG
    R = RG.leer()
    X = liquidacion(periodo, fuente)
    out = []
    origen = "planilla presentada" if fuente == "planilla" else (X.get("origen") or "ERP")
    if "prov_iibb" in tipos:
        a = A.plantilla_iibb(R, periodo, X["cm"], X["prorrateo"], X["tc"])
        out.append({"id": A.guardar(a, quien, origen, R.get("version")), "tipo": "prov_iibb"})
    if "tasas" in tipos:
        from . import historico as H
        t = (H.leer_todo().get(periodo) or {}).get("tasas") or {}
        a = A.plantilla_tasas(R, periodo, X["tasas"], X["tc"], t.get("cmb_rufino"), t.get("descuentos"))
        out.append({"id": A.guardar(a, quien, origen, R.get("version")), "tipo": "tasas"})
    if "iva" in tipos:
        if not X.get("iva"):
            out.append({"tipo": "iva", "error": "Sin datos de IVA del mes (falta la DDJ IVA o el ERP en línea)"})
        else:
            a = A.plantilla_iva(R, periodo, X["iva"]["entrada"], X["tc"])
            out.append({"id": A.guardar(a, quien, origen, R.get("version")), "tipo": "iva"})
    if "reverso" in tipos:
        try:
            ant = _per_anterior(periodo)
            det = E.detalle_cuentas(ant, [c for c, _ in R["provisiones_reverso"]]).to_dict("records")
            a = A.plantilla_reverso(R, ant, det)
            out.append({"id": A.guardar(a, quien, "ERP en línea", R.get("version")), "tipo": "reverso"})
        except Exception as e:
            out.append({"tipo": "reverso", "error": f"Para el reverso hace falta el ERP en línea (VPN): {type(e).__name__}"})
    return out


# ------------------------------------------------------------------ calendario
def calendario(mes: str) -> list[dict]:
    from . import asientos as A
    y, m = int(mes[:4]), int(mes[5:7])
    ult = calendar.monthrange(y, m)[1]
    hechos = {a["tipo"]: a["estado"] for a in A.listar(_per_anterior(mes))}
    R = _reglas()
    filas = []
    for t, dia, grupo, resp, pantalla in CALENDARIO:
        if dia == "semanal":
            fechas = [dt.date(y, m, d) for d in range(1, ult + 1) if dt.date(y, m, d).weekday() == 0]
        elif dia == "jueves":
            fechas = [dt.date(y, m, d) for d in range(1, ult + 1) if dt.date(y, m, d).weekday() == 3]
        else:
            fechas = [dt.date(y, m, min(int(dia), ult))]
        for f in fechas:
            filas.append({"fecha": f.isoformat(), "tarea": t, "grupo": grupo, "responsable": resp, "pantalla": pantalla})
    for mun, info in R["municipios"].items():
        filas.append({"fecha": dt.date(y, m, min(int(info["vto_dia"]), ult)).isoformat(), "tarea": f"Vence la tasa de {mun}", "grupo": "Impositivo",
                      "responsable": "Impuestos", "pantalla": "Asientos › Tasas"})
    estado_por_pantalla = {"Asientos › IIBB": hechos.get("prov_iibb"), "Asientos › Tasas": hechos.get("tasas"), "Asientos › IVA": hechos.get("iva"),
                           "Asientos › Reverso": hechos.get("reverso")}
    hoy = dt.date.today().isoformat()
    for f in filas:
        f["estado"] = estado_por_pantalla.get(f["pantalla"]) or ("vencida" if f["fecha"] < hoy else "pendiente")
    return sorted(filas, key=lambda x: (x["fecha"], x["tarea"]))


# ------------------------------------------------------------------ rutas
async def api_estado(r):
    try:
        def f():
            from . import asientos as A, historico as H, reglas as RG
            R = RG.leer()
            S = H.serie()
            A_ = A.listar()
            hoy = dt.date.today()
            mes = f"{hoy.year}-{hoy.month:02d}"
            prox = [x for x in calendario(mes) if x["fecha"] >= hoy.isoformat()][:8]
            ult = next((s for s in reversed(S) if "iibb_jur" in s), None)
            return {"reglas": {"version": R.get("version"), "modificado": R.get("modificado"), "coeficientes": R["coeficientes"],
                               "calibrado": (R.get("factores_erp") or {}).get("calibrado")},
                    "historico": {"meses": len(S), "desde": S[0]["periodo"] if S else None, "hasta": S[-1]["periodo"] if S else None},
                    "ultimo": ult, "asientos": {e: sum(1 for a in A_ if a["estado"] == e) for e in ("propuesto", "aprobado", "cargado")},
                    "proximos": prox, "periodos": [s["periodo"] for s in S if "iibb_jur" in s]}
        return N.ok(**await run_in_threadpool(f))
    except Exception as e:
        return N.err(e)


async def api_historico(r):
    from . import historico as H
    try:
        return N.ok(serie=await run_in_threadpool(H.serie))
    except Exception as e:
        return N.err(e)


async def api_importar(r):
    if not N.edita(r):
        return N.solo_lectura()
    from . import historico as H
    try:
        form = await r.form()
        destino = H.DIR / "papeles"
        destino.mkdir(parents=True, exist_ok=True)
        rutas = []
        for f in form.getlist("archivos"):
            p = destino / f.filename.replace("/", "_").replace("\\", "_")
            p.write_bytes(await f.read())
            rutas.append(p)
        log = []
        with _bloqueo:
            await run_in_threadpool(H.importar, rutas, log.append)
        N.historial(N.usuario(r), "impuestos", "histórico importado", ", ".join(p.name for p in rutas)[:300])
        return N.ok(log=log, archivos=len(rutas))
    except Exception as e:
        return N.err(e)


async def api_liquidacion(r):
    try:
        q = r.query_params
        return N.ok(**await run_in_threadpool(liquidacion, q["periodo"], q.get("fuente", "planilla")))
    except Exception as e:
        return N.err(e, 400 if isinstance(e, (ValueError, KeyError, RuntimeError)) else 500)


async def api_calibracion(r):
    from . import historico as H, motor as M
    try:
        per = r.query_params["periodo"]
        reg = H.leer_todo().get(per)
        if not reg or "iibb" not in reg:
            raise ValueError(f"No hay planilla de {per}")
        return N.ok(**N.limpio(await run_in_threadpool(M.calibrar, _reglas(), reg)))
    except Exception as e:
        return N.err(e, 400)


async def api_calibrar_erp(r):
    if not N.edita(r):
        return N.solo_lectura()
    try:
        b = await r.json()
        from . import historico as H
        meses = b.get("meses") or [s["periodo"] for s in H.serie() if "iibb_jur" in s][-6:]
        return N.ok(**N.limpio(await run_in_threadpool(calibrar_erp, meses, N.usuario(r))))
    except Exception as e:
        return N.err(e, 400)


async def api_proponer(r):
    if not N.edita(r):
        return N.solo_lectura()
    try:
        b = await r.json()
        res = await run_in_threadpool(proponer, b["periodo"], b.get("tipos") or ["prov_iibb", "tasas", "iva"], b.get("fuente", "planilla"), N.usuario(r))
        return N.ok(propuestas=res)
    except Exception as e:
        return N.err(e, 400)


async def api_asientos(r):
    from . import asientos as A
    return N.ok(asientos=await run_in_threadpool(A.listar, r.query_params.get("periodo")))


async def api_asiento(r):
    from . import asientos as A
    a = await run_in_threadpool(A.leer, int(r.path_params["aid"]))
    return N.ok(asiento=N.limpio(a)) if a else N.err(ValueError("No existe"), 404)


async def api_resolver(r):
    if not N.edita(r):
        return N.solo_lectura()
    from . import asientos as A
    try:
        b = await r.json()
        return N.ok(**A.resolver(int(r.path_params["aid"]), b["estado"], N.usuario(r), b.get("nota", "")))
    except Exception as e:
        return N.err(e, 400)


async def api_excel(r):
    from . import asientos as A
    q = r.query_params
    ids = [int(x) for x in q.get("ids", "").split(",") if x.strip().isdigit()] or [a["id"] for a in A.listar(q.get("periodo")) if a["estado"] != "rechazado"]
    data = await run_in_threadpool(A.excel, ids)
    nombre = f"DESAB_asientos_propuestos_{q.get('periodo') or 'seleccion'}.xlsx"
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


async def api_conciliacion(r):
    from . import conciliacion as K, erp as E
    try:
        form = await r.form()
        ext = form.get("externo")
        if not ext:
            raise ValueError("Subí el archivo del agente (Mis Retenciones o el padrón de la provincia)")
        X = K.leer_externo(await ext.read(), ext.filename)
        may = form.get("mayor")
        if may and getattr(may, "filename", ""):
            Mx = K.leer_mayor(await may.read(), may.filename)
            fuente = f"mayor subido ({may.filename})"
        else:
            cta, per = form.get("cuenta"), form.get("periodo")
            if not cta or not per:
                raise ValueError("Subí el mayor de la cuenta o indicá cuenta y período para leerlo del ERP")
            Mx = await run_in_threadpool(E.detalle_cuentas, per, [cta])
            fuente = "ERP en línea"
        res = await run_in_threadpool(K.conciliar, X, Mx)
        res["fuente_mayor"] = fuente
        return N.ok(**N.limpio(res))
    except Exception as e:
        return N.err(e, 400)


async def api_controles(r):
    from . import controles as K
    try:
        return N.ok(controles=await run_in_threadpool(K.mensuales))
    except Exception as e:
        return N.err(e)


async def api_control_libro(r):
    from . import controles as K
    try:
        form = await r.form()
        lado = form.get("lado") or "ventas"
        cb, al, mc = form.get("cbte"), form.get("alicuotas"), form.get("arca")
        if not cb or not mc:
            raise ValueError("Subí el TXT de comprobantes del Libro IVA Digital (Clarion) y el export de Mis Comprobantes (ARCA)")
        L = K.leer_libro(await cb.read(), (await al.read()) if al and getattr(al, "filename", "") else None, lado)
        A = K.leer_mis_comprobantes(await mc.read(), mc.filename)
        res = await run_in_threadpool(K.cruzar_libro, L, A)
        N.historial(N.usuario(r), "impuestos", "control libro IVA", f"{lado}: {res['resumen']['estado']}")
        return N.ok(**N.limpio(res))
    except Exception as e:
        return N.err(e, 400)


async def api_optimizador(r):
    from . import optimizador as O
    try:
        return N.ok(**N.limpio(await run_in_threadpool(O.palancas, _reglas())))
    except Exception as e:
        return N.err(e)


async def api_simular(r):
    from . import optimizador as O
    try:
        b = await r.json()
        return N.ok(**N.limpio(await run_in_threadpool(O.simular_coeficientes, _reglas(), b["periodo"], {k: float(v) for k, v in b["coef"].items()})))
    except Exception as e:
        return N.err(e, 400)


async def api_reglas(r):
    from . import reglas as RG
    if r.method == "POST":
        if not N.edita(r):
            return N.solo_lectura()
        try:
            b = await r.json()
            return N.ok(reglas=RG.guardar(b["cambios"], N.usuario(r), b.get("motivo", "")))
        except Exception as e:
            return N.err(e, 400)
    return N.ok(reglas=RG.leer(), jurisdicciones=RG.JUR, inactivas=RG.JUR_INACTIVAS)


async def api_calendario(r):
    try:
        hoy = dt.date.today()
        return N.ok(tareas=await run_in_threadpool(calendario, r.query_params.get("mes") or f"{hoy.year}-{hoy.month:02d}"))
    except Exception as e:
        return N.err(e)



# ------------------------------------------------------------------ procesos, pendientes, agenda y exportables
async def api_procesos(r):
    from . import procesos as PR
    return N.ok(**PR.catalogo())


async def api_pendientes(r):
    from . import procesos as PR
    q = r.query_params
    try:
        return N.ok(**N.limpio(await run_in_threadpool(PR.pendientes, q["clave"], q["periodo"])))
    except Exception as e:
        msg = str(e)
        if "1045" in msg or "Access denied" in msg:
            msg = "La base de Clarion rechazó la contraseña: volvé a guardarla en el conector (--guardar-clave) o pedila a Sistemas."
        elif "2003" in msg or "connect" in msg.lower():
            msg = "No se llega a la base de Clarion: conectá la VPN."
        return N.err(RuntimeError(msg), 503)


async def api_agenda(r):
    from . import agenda as AG
    hoy = dt.date.today()
    m = r.query_params.get("mes") or f"{hoy.year}-{hoy.month:02d}"
    A = AG.leer()
    return N.ok(vencimientos=await run_in_threadpool(AG.mes, int(m[:4]), int(m[5:7])), fuente=A.get("fuente"), importado=A.get("importado"),
                obligaciones=len(A.get("obligaciones", [])), fechas=len(A.get("fechas", [])))


async def api_agenda_importar(r):
    if not N.edita(r):
        return N.solo_lectura()
    from . import agenda as AG
    try:
        form = await r.form()
        res = []
        for f in form.getlist("archivos"):
            res.append({"archivo": f.filename, **(await run_in_threadpool(AG.importar_errepar, await f.read(), f.filename))})
        N.historial(N.usuario(r), "impuestos", "agenda importada", ", ".join(x["archivo"] for x in res))
        return N.ok(resultados=res)
    except Exception as e:
        return N.err(e, 400)


async def api_validar_txt(r):
    from . import exportables as X
    try:
        form = await r.form()
        return N.ok(resultados=[await run_in_threadpool(X.validar, await f.read(), f.filename) for f in form.getlist("archivos")])
    except Exception as e:
        return N.err(e, 400)


async def _form_libro(r):
    from . import controles as K
    form = await r.form()
    cb, mc = form.get("cbte"), form.get("arca")
    if not cb:
        raise ValueError("Subí el TXT de comprobantes del Libro IVA Digital")
    datos = await cb.read()
    arca = K.leer_mis_comprobantes(await mc.read(), mc.filename) if mc and getattr(mc, "filename", "") else None
    return cb.filename, datos, arca


async def api_libro_control(r):
    from . import exportables as X
    try:
        nombre, datos, arca = await _form_libro(r)
        rep = X.ida_y_vuelta(datos, nombre)
        if arca is not None and "VENTAS" in nombre.upper():
            _, cambios = X.corregir_moneda(datos, arca)
            rep["moneda_a_corregir"] = cambios[:500]
            rep["n_moneda_a_corregir"] = len(cambios)
        return N.ok(**N.limpio(rep))
    except Exception as e:
        return N.err(e, 400)


async def api_libro_corregido(r):
    from . import exportables as X
    try:
        nombre, datos, arca = await _form_libro(r)
        if arca is None:
            raise ValueError("Para corregir la moneda hace falta Mis Comprobantes emitidos de ARCA")
        out, cambios = await run_in_threadpool(X.corregir_moneda, datos, arca)
        N.historial(N.usuario(r), "impuestos", "libro IVA corregido", f"{nombre}: {len(cambios)} comprobantes a PES")
        return Response(out, media_type="text/plain", headers={"Content-Disposition": f'attachment; filename="{nombre}"'})
    except Exception as e:
        return N.err(e, 400)


async def api_ret79(r):
    from . import exportables as X
    try:
        b = await r.json()
        return Response(X.ret79(b["filas"]), media_type="text/plain", headers={"Content-Disposition": f'attachment; filename="{b.get("nombre", "retenciones.txt")}"'})
    except Exception as e:
        return N.err(e, 400)

def rutas():
    return [
        Route(P + "/estado", api_estado),
        Route(P + "/historico", api_historico),
        Route(P + "/historico/importar", api_importar, methods=["POST"]),
        Route(P + "/liquidacion", api_liquidacion),
        Route(P + "/calibracion", api_calibracion),
        Route(P + "/calibracion/erp", api_calibrar_erp, methods=["POST"]),
        Route(P + "/asientos/proponer", api_proponer, methods=["POST"]),
        Route(P + "/asientos/excel", api_excel),
        Route(P + "/asientos", api_asientos),
        Route(P + "/asientos/{aid:int}", api_asiento),
        Route(P + "/asientos/{aid:int}/resolver", api_resolver, methods=["POST"]),
        Route(P + "/conciliacion", api_conciliacion, methods=["POST"]),
        Route(P + "/controles", api_controles),
        Route(P + "/controles/libro", api_control_libro, methods=["POST"]),
        Route(P + "/optimizador", api_optimizador),
        Route(P + "/optimizador/simular", api_simular, methods=["POST"]),
        Route(P + "/reglas", api_reglas, methods=["GET", "POST"]),
        Route(P + "/calendario", api_calendario),
        Route(P + "/procesos", api_procesos),
        Route(P + "/pendientes", api_pendientes),
        Route(P + "/agenda", api_agenda),
        Route(P + "/agenda/importar", api_agenda_importar, methods=["POST"]),
        Route(P + "/exportables/validar", api_validar_txt, methods=["POST"]),
        Route(P + "/exportables/libro-iva/control", api_libro_control, methods=["POST"]),
        Route(P + "/exportables/libro-iva/corregido", api_libro_corregido, methods=["POST"]),
        Route(P + "/exportables/ret79", api_ret79, methods=["POST"]),
    ]
