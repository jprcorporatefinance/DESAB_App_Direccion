"""Palancas de valor: de dónde sale el margen (precio, costo, volumen, mezcla), cuánto cuesta cobrar tarde, qué dan los
proveedores, cuánto rinde el stock y cómo se verifican las cifras del plan de trabajo.

Los análisis pesados viven en valor/analisis (a_pvm, a_elast, a_cobro, a_cobro2, a_prov, a_stock, a_entorno) y escriben
datos/valor/out_*.json; se vuelven a correr con `python -m valor.calcular` al cierre de cada mes. Las bonificaciones se leen
de Clarion en vivo (cuenta 4.1.06.01) y las verificaciones independientes del plan se guardan en datos/valor/valor.sqlite.

GET  /api/valor/datos                     todos los resultados (historia del margen, elasticidades, cobranza, proveedores,
                                          stock, entorno, bonificaciones) y las cifras base del EVA
POST /api/valor/bonificaciones            vuelve a leer la cuenta 4.1.06.01 de Clarion por mes y la guarda
GET  /api/valor/verificaciones            las verificaciones del plan (V-A1 … V-D6) con su último estado
POST /api/valor/verificaciones            {codigo, valor, corrobora: si|no|pendiente, nota} registra una verificación
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sqlite3
import traceback

import nucleo as N

TITULO = "Palancas de valor y verificación del plan"
AQUI = pathlib.Path(__file__).resolve().parent
DATOS = AQUI.parent / "datos" / "valor"
DB = DATOS / "valor.sqlite"
DATOS.mkdir(parents=True, exist_ok=True)

VERIF = json.loads((AQUI / "verificaciones.json").read_text(encoding="utf-8"))

SQL_BONIF = """SELECT DATE_FORMAT(ai.Fecha,'%Y-%m') m, a.IdProveedor idp,
  ROUND(SUM(CASE WHEN a.Tipo_Cbte='NCC' THEN (ai.Haber-ai.Debe)/NULLIF(ai.CotizacionM2,0) ELSE 0 END),2) ncc,
  ROUND(SUM(CASE WHEN a.Tipo_Asiento='M' AND (a.Concepto LIKE '%REBATE%' OR a.Concepto LIKE '%DOA%' OR a.Concepto LIKE '%BONIF%'
     OR a.Concepto LIKE '%PROV%' OR a.Concepto LIKE '%PLAN%') THEN (ai.Haber-ai.Debe)/NULLIF(ai.CotizacionM2,0) ELSE 0 END),2) prov
FROM asientos_items ai JOIN asientos a ON a.Id=ai.IdAsiento
WHERE a.IdStatus<>0 AND ai.IdCuenta LIKE '4106%' AND ai.Fecha>='2021-07-01' GROUP BY 1,2"""


def _leer(n):
    p = DATOS / f"out_{n}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def bonificaciones():
    from clientes import ejecutar
    r = ejecutar(SQL_BONIF, 100000, interno=True)
    filas = [dict(zip(r["columnas"], f)) for f in r["filas"]]
    try:
        import pandas as pd
        c = pd.read_pickle(AQUI.parent / "datos" / "costo" / "raw" / "compras.pkl")
        nom = c.groupby("idprov").proveedor.first().str.strip().to_dict()
    except Exception:
        nom = {}
    for f in filas:
        f["prov_nombre"] = nom.get(int(f.get("idp") or 0), "Sin proveedor")
    out = {"leido": dt.datetime.now().isoformat(timespec="seconds"), "filas": filas,
           "metodo": "Cuenta 4.1.06.01 (Bonificaciones obtenidas): notas de crédito de compras sin artículo (NCC) más provisiones "
                     "manuales de rebate, DOA, bonificaciones y planes; se excluyen «costo propio», asientos de cierre y ajuste por "
                     "inflación. USD a la cotización de cada asiento. Las notas de crédito con artículo son devoluciones."}
    (DATOS / "out_bonif.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def _db():
    c = sqlite3.connect(DB)
    c.execute("CREATE TABLE IF NOT EXISTS verif(id INTEGER PRIMARY KEY, codigo TEXT, valor TEXT, corrobora TEXT, nota TEXT, usuario TEXT, momento TEXT)")
    return c


def verificaciones():
    c = _db()
    ult = {r[0]: {"valor": r[1], "corrobora": r[2], "nota": r[3], "usuario": r[4], "momento": r[5]} for r in
           c.execute("SELECT codigo, valor, corrobora, nota, usuario, momento FROM verif WHERE id IN (SELECT MAX(id) FROM verif GROUP BY codigo)")}
    c.close()
    return [dict(v, **(ult.get(v["codigo"]) or {"corrobora": "pendiente"})) for v in VERIF]


def datos():
    base = {}
    try:
        serie = json.loads((AQUI.parent / "rentabilidad" / "roic_descompuesto.json").read_text(encoding="utf-8"))
        base = serie[-1]
    except Exception:
        pass
    return {"pvm": _leer("pvm"), "elast": _leer("elast"), "cobro": _leer("cobro2"), "cobro_clientes": (_leer("cobro") or {}).get("clientes"),
            "prov": _leer("prov"), "stock": _leer("stock"), "entorno": _leer("entorno"), "bonif": _leer("bonif"), "base": base}


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route

    async def h_datos(r):
        try:
            return N.ok(await run_in_threadpool(datos))
        except Exception as e:
            traceback.print_exc(); return N.err(e)

    async def h_bonif(r):
        try:
            return N.ok(await run_in_threadpool(bonificaciones))
        except Exception as e:
            traceback.print_exc(); return N.err(e)

    async def h_verif(r):
        try:
            if r.method == "POST":
                if not N.edita(r):
                    return N.err(PermissionError("sólo lectura"), 403)
                b = await r.json()
                cod = str(b.get("codigo", ""))[:10]
                if cod not in {v["codigo"] for v in VERIF}:
                    return N.err(ValueError("código desconocido"), 400)
                c = _db()
                c.execute("INSERT INTO verif(codigo, valor, corrobora, nota, usuario, momento) VALUES (?,?,?,?,?,?)",
                          (cod, str(b.get("valor", ""))[:200], b.get("corrobora") if b.get("corrobora") in ("si", "no", "pendiente") else "pendiente",
                           str(b.get("nota", ""))[:2000], N.usuario(r), dt.datetime.now().isoformat(timespec="seconds")))
                c.commit(); c.close()
            return N.ok(filas=await run_in_threadpool(verificaciones))
        except Exception as e:
            traceback.print_exc(); return N.err(e)

    from . import plan as PL

    async def h_plan(r):
        try:
            if r.method == "POST":
                if not N.edita(r):
                    return N.err(PermissionError("sólo lectura"), 403)
                await run_in_threadpool(PL.guardar_tarea, await r.json(), N.usuario(r))
            return N.ok(await run_in_threadpool(PL.estado))
        except ValueError as e:
            return N.err(e, 400)
        except Exception as e:
            traceback.print_exc(); return N.err(e)

    async def h_hist(r):
        try:
            return N.ok(filas=await run_in_threadpool(PL.historial_tarea, r.path_params["t"]))
        except Exception as e:
            return N.err(e)

    async def h_relev(r):
        try:
            if r.method == "POST":
                if not N.edita(r):
                    return N.err(PermissionError("sólo lectura"), 403)
                await run_in_threadpool(PL.guardar_relevamiento, await r.json(), N.usuario(r))
            return N.ok(await run_in_threadpool(PL.relevamiento))
        except ValueError as e:
            return N.err(e, 400)
        except Exception as e:
            traceback.print_exc(); return N.err(e)

    return [Route("/api/valor/datos", h_datos), Route("/api/valor/bonificaciones", h_bonif, methods=["POST"]),
            Route("/api/valor/verificaciones", h_verif, methods=["GET", "POST"]),
            Route("/api/valor/plan", h_plan, methods=["GET", "POST"]), Route("/api/valor/plan/historial/{t}", h_hist),
            Route("/api/valor/relevamiento", h_relev, methods=["GET", "POST"])]
