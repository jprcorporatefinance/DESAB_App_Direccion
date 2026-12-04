"""Tablero de la Dirección · El Pentágono del Valor (DESAB).

Una sola pantalla para el Directorio, ordenada como un flujograma: estado del cierre del mes → pentágono del valor (spread, momentum,
ciclo, RONIC, probabilidad de EVA negativo) → ROIC repetible y no repetible con sus causas → presupuesto contra real con las clasificaciones
de DESAB → caja diaria → estados contables RT 54 (mes, trimestre y ejercicio contra el mismo período del año anterior reexpresado) →
tablero tradicional → bienes de uso y su asiento → organización. Todo baja hasta el comprobante.

Rutas:
  GET  /pentagono/                         página (HTML propio, estilo editorial)
  GET  /api/pentagono/serie                pentágono mensual (12 m móviles) y anual, ROIC repetible/no repetible, alertas, Monte Carlo
  GET  /api/pentagono/cierre               estado del cierre de cada mes (app de cierre contable e impositivo + cierre formal)
  GET  /api/pentagono/porque             por qué cambia el ROIC repetible entre ejercicios; macro de lo no repetible y cobertura
  GET  /api/pentagono/neurosimbolica      finanzas neurosimbólicas: los 22 capítulos del libro de JPR aplicados a DESAB (?rehacer=1)
  GET  /api/pentagono/negocios?mes         ROIC repetible y no repetible por unidad de negocio (Insumos, Combustibles, Granos, Servicios),
                                           cada causa en margen × rotación, causa raíz por rubro y plaza, metas de la propia historia
  GET  /api/pentagono/causa?causa&desde&hasta        cuentas contables que forman una causa del ROIC en el período
  GET  /api/pentagono/asientos?cuenta&desde&hasta    asientos de una cuenta en el período (luego /api/drill/operacion para el comprobante)
  GET  /api/pentagono/presupuesto?dim&filtros&meses  presupuesto de DESAB (EJ26) contra real por cualquier clasificación
  GET  /api/pentagono/presupuesto/celda?filtros&meses renglones y cuentas de una celda
  GET  /api/pentagono/palancas?mes       palancas del ROIC repetible: capital con cheques, atribución contra los ejercicios buenos y metas EJ27–EJ28 (+ /documento)
  GET  /api/pentagono/bienes?mes           amortizaciones del mes por bien, sucursal y responsable, y el asiento
  GET  /api/pentagono/bienes/serie?desde&hasta
  GET  /api/pentagono/bienes/asiento.xlsx?mes
  GET  /api/pentagono/eecc?h&alcance       estados RT 54 (proxy a la app de cierre, puerto 8795)
  GET  /api/pentagono/eecc/cuenta?...      detalle de una línea (proxy)
  GET  /api/pentagono/plan?parte           plan de creación de valor (plan_valor/): portada, unidades, presupuesto, valor, supuestos (USD)
  POST /api/pentagono/regenerar            recalcula la serie
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import pathlib
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, Response
from starlette.routing import Route

import nucleo as N

TITULO = "Tablero de la Dirección · Pentágono del Valor"
AQUI = pathlib.Path(__file__).parent
CIERRE_DIR = pathlib.Path(os.environ.get("DESAB_CIERRE_DIR", str(AQUI.parent.parent / "DESAB_cierre")))
CIERRE_URL = os.environ.get("DESAB_CIERRE_URL", "http://127.0.0.1:8795")
# último ejercicio con balance anual emitido (Balance 2026 de DESAB, al 30/06/2026): sus meses se consideran cerrados
EJ_BALANCE = int(os.environ.get("DESAB_EJ_BALANCE", "2026"))


def _sync(fn, *a, **k):
    return asyncio.get_running_loop().run_in_executor(None, lambda: fn(*a, **k))


# ------------------------------------------------------------------ página
async def pagina(r: Request):
    if r.url.path == "/pentagono":
        return RedirectResponse("/pentagono/", status_code=302)
    return HTMLResponse((AQUI / "web" / "index.html").read_text(encoding="utf-8"), headers={"Cache-Control": "no-store"})


async def estatico(r: Request):
    nombre = r.path_params["nombre"]
    p = (AQUI / "web" / nombre).resolve()
    if p.parent != (AQUI / "web").resolve() or not p.exists():
        return Response("no existe", status_code=404)
    tipo = {".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml"}.get(p.suffix, "application/octet-stream")
    return Response(p.read_bytes(), media_type=tipo + "; charset=utf-8", headers={"Cache-Control": "no-store"})


# ------------------------------------------------------------------ serie del pentágono
async def api_serie(r: Request):
    try:
        from . import motor
        return N.ok(**(await _sync(motor.leer)))
    except Exception as e:
        return N.err(e)


async def api_cifras(r: Request):
    """Cifras canónicas (las del Pentágono) para los textos de todas las pantallas: GET /api/pentagono/cifras[?mes=YYYY-MM]."""
    try:
        from . import cifras
        d = await _sync(cifras.canonicas)
        if r.query_params.get("mes"):
            d["mes"] = await _sync(cifras.doce_meses, r.query_params["mes"])
        return N.ok(**d)
    except Exception as e:
        return N.err(e)


async def api_regenerar(r: Request):
    try:
        from . import motor
        d = await _sync(motor.generar)
        try:
            from . import negocios
            await _sync(negocios.generar)          # la apertura por negocio se ancla en la serie recién generada
        except Exception:
            import traceback; traceback.print_exc()
        return N.ok(ultimo=d["ultimo"])
    except Exception as e:
        return N.err(e)


# ------------------------------------------------------------------ estado del cierre
def estado_cierre() -> dict:
    """Estado de cada mes: lo decide estado_mes.estados(), la única función de la plataforma (revisión del 30/11/2026, punto 3)."""
    import estado_mes
    return estado_mes.estados()


async def api_capital_empleado(r: Request):
    """Capital empleado por usos y por fuentes, mes a mes (capital_empleado.py), con ROIC, WACC y EVA de cada ejercicio."""
    try:
        import capital_empleado as CE
        if r.query_params.get("rehacer"):
            await _sync(CE.generar)
        return N.ok(**(await _sync(CE.vista)))
    except Exception as e:
        return N.err(e)


async def api_formacion_valor(r: Request):
    """Flujograma de la formación del valor: ROE por causas y fuentes contra Ke por componentes (pentagono/formacion_valor.py, 01/12/2026)."""
    try:
        from . import formacion_valor as FV
        return N.ok(**(await _sync(FV.calcular, r.query_params.get("periodo"))))
    except Exception as e:
        return N.err(e)


async def api_crecimiento_valor(r: Request):
    """¿Por qué crece si no crea valor? Venta, EVA en siete maneras, RONIC, financiamiento y WACC (pentagono/crecimiento_valor.py, 02/12/2026)."""
    try:
        from . import crecimiento_valor as CV
        return N.ok(**(await _sync(CV.calcular)))
    except Exception as e:
        return N.err(e)


async def api_limites_deuda(r: Request):
    """Deuda de DESAB contra los límites de referencia de los bancos: patrimonio, venta, EBITDA, NOPAT y EVA (pentagono/limites_deuda.py, 02/12/2026)."""
    try:
        from . import limites_deuda as LD
        return N.ok(**(await _sync(LD.calcular)))
    except Exception as e:
        return N.err(e)


async def api_sintesis(r: Request):
    """Síntesis de la Dirección: siete indicadores con historia, mes elegido y proyección a 12 meses (pentagono/sintesis.py, 02/12/2026)."""
    try:
        from . import sintesis as SI
        return N.ok(**(await _sync(SI.calcular)))
    except Exception as e:
        return N.err(e)


def _caja_historia() -> dict:
    """Caja disponible al cierre de cada mes (bancos y efectivo + cuenta comitente), de capital_empleado.json (M USD). 02/12/2026."""
    d = json.loads((pathlib.Path(__file__).resolve().parent / "datos" / "capital_empleado.json").read_text(encoding="utf-8"))
    out = {}
    for m in d.get("meses", []):
        c = m.get("cierre") or {}
        disp = float(c.get("Disponibilidades sin comitente") or 0.0)
        com = abs(float(c.get("Cuenta comitente") or 0.0))
        out[m["ym"]] = {"caja": disp + com, "bancos": disp, "comitente": com}
    return {"meses": out, "fuente": "capital_empleado.py: disponibilidades (bancos y efectivo) + cuenta comitente, saldo al cierre del mes"}


async def api_caja_historia(r: Request):
    try:
        return N.ok(**(await _sync(_caja_historia)))
    except Exception as e:
        return N.err(e)


def _estructura_variable() -> dict:
    """Estructura separada en variables y fijos y margen de contribución por ejercicio (rentabilidad/estructura_variable.py, 03/12/2026)."""
    f = pathlib.Path(__file__).resolve().parents[1] / "rentabilidad" / "estructura_variable.json"
    if not f.exists():
        import rentabilidad.estructura_variable as EV
        EV.calcular()
    d = json.loads(f.read_text(encoding="utf-8"))
    for x in d.get("serie", []):
        x.pop("conceptos", None)
    return d


async def api_estructura_variable(r: Request):
    try:
        return N.ok(**(await _sync(_estructura_variable)))
    except Exception as e:
        return N.err(e)


async def api_cierre(r: Request):
    try:
        return N.ok(**(await _sync(estado_cierre)))
    except Exception as e:
        return N.err(e)


async def api_firmar_director(r: Request):
    """POST /api/pentagono/cierre/firmar {mes, nota}: segunda firma del cierre (el director), distinta de quien cerró."""
    try:
        import estado_mes
        b = await r.json()
        u = getattr(r.state, "usuario", None) or os.environ.get("DESAB_USUARIO_LOCAL", "")
        if not u:
            raise ValueError("Hace falta ingresar con usuario para firmar.")
        return N.ok(**(await _sync(estado_mes.firmar_director, b["mes"], u, b.get("nota", ""))))
    except Exception as e:
        return N.err(e)


# ------------------------------------------------------------------ drill de las causas del ROIC (cualquier rango de meses)
def _cta_sql(prefijos, excluir=()) -> str:
    """Filtro por cuenta con rangos numéricos (IdCuenta es un entero de 12 dígitos): usa el índice, a diferencia de CAST(...) LIKE."""
    def r(p):
        p = str(p).replace(".", "")
        n = 12 - len(p)
        return f"i.IdCuenta BETWEEN {int(p) * 10 ** n} AND {(int(p) + 1) * 10 ** n - 1}"
    inc = " OR ".join(r(p) for p in prefijos)
    exc = " AND ".join("NOT (" + r(p) + ")" for p in excluir)
    return f"({inc})" + (f" AND {exc}" if exc else "")


def _rango(desde: str, hasta: str) -> tuple[str, str]:
    import pandas as pd
    if not (len(desde) == 7 and len(hasta) == 7):
        raise ValueError("Período inválido (AAAA-MM).")
    fin = (pd.Period(hasta, "M") + 1).strftime("%Y-%m-01")
    return f"{desde}-01", fin


# Rentas en pesos: las mismas cuentas (FIN9 de desab_metrics/config.py) con que se arman fin_fx_capital_trabajo,
# fin_interes_clientes y fin_costo_fin_comercial. Son resultados en pesos sin contrapartida en la columna USD del
# asiento (la diferencia de cambio vale 0 en dólares), así que se convierten con el TC de referencia del mes, como la métrica.
CUENTAS_RENTA = {
    "Remedición en pesos": [("Remedición del capital de trabajo", ["410110001", "410110002", "410110003", "510603005", "410602003"])],
    "Intereses en pesos": [("Intereses cobrados a clientes", ["410104", "410503"]),
                           ("Costo financiero comercial", ["510603001", "510603002", "510603004", "510603010", "510603011"])],
}


def _causa_renta(causa: str, desde: str, hasta: str, d0: str, d1: str) -> dict:
    import pandas as pd
    from db import Sesion
    import rentabilidad as RT
    from . import motor as M
    tc = pd.read_csv(M.BI / "metricas" / "metricas_mensuales.csv", sep=";", usecols=["mes", "tc_referencia"]).set_index("mes").tc_referencia
    por = {}
    for titulo, ctas in CUENTAS_RENTA[causa]:
        sql = f"""SELECT CAST(i.IdCuenta AS CHAR) cta, MAX(TRIM(p.Descripcion)) cuenta, DATE_FORMAT(i.Fecha,'%Y-%m') mes,
                SUM(i.Debe - i.Haber) ars, COUNT(*) n
            FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
            WHERE a.IdStatus<>0 AND i.Fecha>='{d0}' AND i.Fecha<'{d1}' AND {_cta_sql(ctas)} AND ({RT.CLASE_ASIENTO}) NOT IN ('CIERRE','APERTURA','AXI')
            GROUP BY i.IdCuenta, mes"""
        with Sesion() as s:
            ff = s.filas(sql)
        for f in ff:
            ars = -float(f["ars"] or 0)          # resultado: haber positivo
            t = tc.get(f["mes"])
            x = por.setdefault(f["cta"], {"cta": f["cta"], "cuenta": f["cuenta"], "concepto": titulo, "ars": 0.0, "usd": 0.0, "n": 0, "saldo": False})
            x["ars"] += ars
            x["usd"] += ars / t if t else 0.0
            x["n"] += int(f["n"] or 0)
    filas = sorted((x for x in por.values() if abs(x["ars"]) > 1), key=lambda f: -abs(f["usd"]))
    return N.limpio({"causa": causa, "explica": M.EXPLICA.get(causa, ""), "desde": desde, "hasta": hasta, "filas": filas,
                     "total_usd": sum(f["usd"] for f in filas),
                     "aviso": "Resultado en pesos de cada cuenta, llevado a dólares con el tipo de cambio de referencia de cada mes "
                              "(el mismo con que se calcula la causa). Son las cuentas exactas que la forman; el total coincide con el resumen."})


def causa_cuentas(causa: str, desde: str, hasta: str) -> dict:
    from db import Sesion
    import rentabilidad as RT
    from . import motor
    conceptos = motor.CONCEPTO_DE.get(causa)
    if not conceptos:
        raise ValueError("Causa desconocida.")
    d0, d1 = _rango(desde, hasta)
    if causa in CUENTAS_RENTA:
        return _causa_renta(causa, desde, hasta, d0, d1)
    filas = []
    for k in conceptos:
        c = RT.CONCEPTOS[k]
        if c.get("saldo"):
            sql = f"""SELECT CAST(i.IdCuenta AS CHAR) cta, MAX(TRIM(p.Descripcion)) cuenta, SUM(i.Debe - i.Haber) ars, SUM(i.ImporteM2DB - i.ImporteM2CR) usd, COUNT(*) n
                FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
                WHERE a.IdStatus<>0 AND i.Fecha<'{d1}' AND {_cta_sql(c['inc'], c.get('exc', []))} AND ({RT.CLASE_ASIENTO}) NOT IN ('CIERRE','APERTURA')
                GROUP BY i.IdCuenta HAVING ABS(SUM(i.Debe - i.Haber)) > 1"""
        else:
            sql = f"""SELECT CAST(i.IdCuenta AS CHAR) cta, MAX(TRIM(p.Descripcion)) cuenta, SUM(i.Debe - i.Haber) ars, SUM(i.ImporteM2DB - i.ImporteM2CR) usd, COUNT(*) n
                FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
                WHERE a.IdStatus<>0 AND i.Fecha>='{d0}' AND i.Fecha<'{d1}' AND {_cta_sql(c['inc'], c.get('exc', []))} AND ({RT.CLASE_ASIENTO}) NOT IN ('CIERRE','APERTURA','AXI')
                GROUP BY i.IdCuenta HAVING ABS(SUM(i.Debe - i.Haber)) > 1"""
        with Sesion() as s:
            ff = s.filas(sql)
        sg = c.get("signo", 1)
        for f in ff:
            f["res"] = -float(f["usd"] or 0)          # signo de resultado (ingreso +, costo −), igual para todos los conceptos
            f["ars"] = float(f["ars"] or 0) * sg
            f["usd"] = float(f["usd"] or 0) * sg
            f["concepto"] = c["t"]
            f["saldo"] = bool(c.get("saldo"))
        filas += ff
    filas.sort(key=lambda f: -abs(f["usd"]))
    from . import motor as M
    # subtotales (pedido del 30/11/2026): venta, costo, otros ingresos y gastos de la causa, su resultado, el NOPAT y el margen NOPAT ÷ venta
    def grupo(f):
        nom, c, con = (f.get("cuenta") or "").upper(), str(f.get("cta") or ""), (f.get("concepto") or "")
        if c.startswith("4"):
            return "Venta" if ("VENTA" in nom or con.startswith("Ventas")) else "Otros ingresos"
        return "Costo" if c.startswith("5") and (con.startswith("Costo") or c.startswith("510201") or "COSTO" in nom) else "Gastos y otros"
    sub = {k: 0.0 for k in ("Venta", "Costo", "Otros ingresos", "Gastos y otros")}
    for f in filas:
        if not f["saldo"]:
            sub[grupo(f)] += f["res"]
    res = sum(sub.values())
    nopat = res * (1 - M.T)
    # conciliación con la medida del Tablero (la causa sale de la serie mensual de métricas, no del mayor)
    try:
        S = M.leer()
        tab = sum(((f.get("mes") or {}).get("causas") or {}).get(causa) or 0.0 for f in S["meses"] if desde <= f["ym"] <= hasta) * 1e6
    except Exception:  # noqa: BLE001
        tab = None
    subtotales = {"filas": [{"n": k, "usd": v} for k, v in sub.items()], "resultado": res, "t": M.T, "nopat": nopat, "tablero": tab,
                  "margen_bruto": sub["Venta"] + sub["Costo"],
                  # base del margen: la venta; si la causa vive de otros ingresos (servicios, bonificaciones), venta + otros ingresos
                  "base_margen": "venta" if sub["Venta"] >= 0.5 * (sub["Venta"] + sub["Otros ingresos"]) else "venta y otros ingresos",
                  "base_usd": sub["Venta"] if sub["Venta"] >= 0.5 * (sub["Venta"] + sub["Otros ingresos"]) else sub["Venta"] + sub["Otros ingresos"],
                  "explica_dif": {"Margen insumos a reposición": "La diferencia es la tenencia de stock: el Tablero mide el margen a costo de reposición "
                                                                  "y el mayor, a costo contable (la tenencia va como causa no repetible)."}.get(causa, ""),
                  "regla": "Venta: cuentas 4 de ventas; otros ingresos: el resto de las 4 (recuperos, comisiones, bonificaciones); costo: cuentas 5 "
                           "del costo de lo vendido (incluida la valuación de inventario); gastos y otros: el resto (fletes, secadas, sueldos). "
                           "NOPAT = resultado de la causa × (1 − t)."}
    subtotales["margen_nopat"] = nopat / subtotales["base_usd"] if subtotales["base_usd"] else None
    return N.limpio({"causa": causa, "explica": M.EXPLICA.get(causa, ""), "desde": desde, "hasta": hasta, "filas": filas, "subtotales": subtotales,
                     "total_usd": sum(f["usd"] for f in filas if not f["saldo"]),
                     "aviso": "Movimiento del período en USD de cada renglón contable (sin asientos de apertura, cierre ni ajuste por inflación). "
                              "La causa se calcula sobre estas cuentas: por ejemplo, la tenencia es la parte del costo contable que excede el costo a reposición."})


def asientos_cuenta(cuenta: str, desde: str, hasta: str) -> dict:
    from db import Sesion
    import rentabilidad as RT
    if not cuenta.replace(".", "").isdigit():
        raise ValueError("Cuenta inválida.")
    cuenta = cuenta.replace(".", "")
    d0, d1 = _rango(desde, hasta)
    sql = f"""SELECT a.Id idasiento, a.NroAsiento nro, DATE_FORMAT(i.Fecha,'%Y-%m-%d') fecha, CAST(i.IdCuenta AS CHAR) cta, TRIM(p.Descripcion) cuenta,
        COALESCE(NULLIF(TRIM(i.Concepto),''), a.Concepto) concepto, (i.ImporteM2DB - i.ImporteM2CR) usd, (i.Debe - i.Haber) ars, i.CotizacionM2 tc,
        COALESCE(NULLIF(i.Tipo_Cbte,''), a.Tipo_Cbte) tipo_cbte, COALESCE(NULLIF(i.NroCbte,0), a.NroCbte) nro_cbte, pr.Descripcion proveedor, cl.Razon_Social cliente,
        a.Aud_Usuario usuario, a.IdTransaccion idtr
        FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
        LEFT JOIN proveedores pr ON pr.IdProveedor = COALESCE(NULLIF(i.IdProveedor,0), a.IdProveedor)
        LEFT JOIN clientes cl ON cl.IdCliente = COALESCE(NULLIF(i.IdCliente,0), a.IdCliente)
        WHERE a.IdStatus<>0 AND i.Fecha>='{d0}' AND i.Fecha<'{d1}' AND {_cta_sql([cuenta])}
          AND ({RT.CLASE_ASIENTO}) NOT IN ('CIERRE','APERTURA','AXI')
        ORDER BY ABS(i.Debe - i.Haber) DESC LIMIT 2000"""
    with Sesion() as s:
        filas = s.filas(sql)
    por = {}
    for f in filas:
        f["usd"] = float(f["usd"] or 0); f["ars"] = float(f["ars"] or 0)
        f["contraparte"] = (f.get("proveedor") or f.get("cliente") or "").strip() or "Sin contraparte"
        p = por.setdefault(f["contraparte"], {"n": f["contraparte"], "usd": 0.0, "ars": 0.0, "k": 0, "tipo": "proveedor" if f.get("proveedor") else "cliente" if f.get("cliente") else ""})
        p["usd"] += f["usd"]; p["ars"] += f["ars"]; p["k"] += 1
    return N.limpio({"filas": filas, "n": len(filas), "limite": len(filas) >= 2000, "total_usd": sum(f["usd"] for f in filas),
                     "por_contraparte": sorted(por.values(), key=lambda x: -abs(x["usd"]))[:60], "cuenta": cuenta, "desde": desde, "hasta": hasta})


async def api_causa(r: Request):
    q = r.query_params
    try:
        return N.ok(**(await _sync(causa_cuentas, q["causa"], q["desde"], q["hasta"])))
    except Exception as e:
        return N.err(e)


async def api_asientos(r: Request):
    q = r.query_params
    try:
        return N.ok(**(await _sync(asientos_cuenta, q["cuenta"], q["desde"], q["hasta"])))
    except Exception as e:
        return N.err(e)


# ------------------------------------------------------------------ presupuesto de DESAB
async def api_presupuesto(r: Request):
    q = r.query_params
    try:
        from . import presupuesto as P
        f = json.loads(q.get("filtros") or "{}")
        meses = [m for m in (q.get("meses") or "").split(",") if m] or None
        return N.ok(**(await _sync(P.comparar, q.get("dim", "Departamento"), f, meses)))
    except Exception as e:
        return N.err(e)


async def api_presupuesto_celda(r: Request):
    q = r.query_params
    try:
        from . import presupuesto as P
        f = json.loads(q.get("filtros") or "{}")
        meses = [m for m in (q.get("meses") or "").split(",") if m] or None
        return N.ok(**(await _sync(P.renglones, f, meses)))
    except Exception as e:
        return N.err(e)


async def api_resultados(r: Request):
    try:
        from . import resultados as RS
        return N.ok(**(await _sync(RS.leer)))
    except Exception as e:
        return N.err(e)


# ------------------------------------------------------------------ palancas del ROIC repetible (método del 19/11/2026)
_PAL: dict = {}


def _palancas(mes: str | None) -> dict:
    from . import palancas as PL
    if mes and not re.fullmatch(r"\d{4}-\d{2}", mes):
        raise ValueError("mes inválido")
    firma = (mes, PL.SERIE.stat().st_mtime, PL.CHEQUES.stat().st_mtime if PL.CHEQUES.exists() else 0)
    if firma not in _PAL:
        _PAL.clear()
        _PAL[firma] = PL.calcular(mes)
    return _PAL[firma]


async def api_palancas(r: Request):
    try:
        return N.ok(**(await _sync(_palancas, r.query_params.get("mes"))))
    except KeyError:
        return N.err(ValueError("Ese mes no tiene 12 meses de serie para medir las palancas"), 404)
    except Exception as e:
        return N.err(e)


async def api_palancas_doc(r: Request):
    try:
        from . import palancas as PL
        R = await _sync(_palancas, r.query_params.get("mes"))
        return HTMLResponse(PL.armar(R), headers={"Cache-Control": "no-store"})
    except Exception as e:
        return N.err(e)


# ------------------------------------------------------------------ bienes de uso
async def api_bienes(r: Request):
    try:
        from . import bienes_uso as BU
        return N.ok(**(await _sync(BU.calcular, r.query_params["mes"])))
    except Exception as e:
        return N.err(e)


async def api_bienes_serie(r: Request):
    try:
        from . import bienes_uso as BU
        q = r.query_params
        return N.ok(serie=await _sync(BU.serie, q.get("desde", "2025-07"), q.get("hasta", "2027-06")))
    except Exception as e:
        return N.err(e)


async def api_bienes_xlsx(r: Request):
    try:
        from . import bienes_uso as BU
        mes = r.query_params["mes"]
        data = await _sync(BU.asiento_xlsx, mes)
        return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="ASIENTO_AMORTIZACIONES_{mes}_DESAB.xlsx"'})
    except Exception as e:
        return N.err(e)


# ------------------------------------------------------------------ estados contables RT 54 (proxy a la app de cierre)
_jar = CookieJar()
_opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(_jar))


def _clave_cierre() -> str:
    v = os.environ.get("DESAB_CIERRE_CLAVE", "")
    if v:
        return v
    env = CIERRE_DIR / ".env"
    if env.exists():
        for ln in env.read_text(encoding="utf-8").splitlines():
            if ln.strip().startswith("DESAB_CIERRE_CLAVE="):
                return ln.split("=", 1)[1].strip().strip('"')
    return ""


def _ingresar_cierre():
    req = urllib.request.Request(CIERRE_URL + "/api/ingresar", data=json.dumps({"clave": _clave_cierre()}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    _opener.open(req, timeout=30).read()


def _cierre_get(ruta: str, params: dict, crudo: bool = False):
    """GET a la app de cierre con su sesión. Sin sesión la app redirige a la pantalla de ingreso (303 → HTML): se ingresa y se repite."""
    url = CIERRE_URL + ruta + ("?" + urllib.parse.urlencode(params) if params else "")
    if not any(c.name == "cierre" for c in _jar):
        _ingresar_cierre()
    for intento in (0, 1):
        try:
            with _opener.open(url, timeout=300) as resp:
                b = resp.read()
                html = resp.headers.get_content_type() == "text/html"
        except urllib.error.HTTPError as e:
            if e.code in (401, 403) and intento == 0:
                _ingresar_cierre(); continue
            raise
        if html and intento == 0:
            _ingresar_cierre(); continue
        return b if crudo else json.loads(b)
    raise RuntimeError("La app de cierre no aceptó el ingreso.")


async def api_eecc(r: Request):
    try:
        d = await _sync(_cierre_get, "/api/eecc", dict(r.query_params))
        if isinstance(d, dict) and d.get("login"):
            raise RuntimeError("La app de cierre pide clave y no se pudo ingresar.")
        return N.ok(**d) if isinstance(d, dict) else N.ok(datos=d)
    except Exception as e:
        return N.err(RuntimeError(f"Estados contables (app de cierre {CIERRE_URL}): {e}"))


async def api_eecc_sub(r: Request):
    sub = r.path_params["sub"]
    if sub not in ("cuenta", "asiento", "periodos", "serie"):
        return N.err(ValueError("ruta"), 404)
    try:
        d = await _sync(_cierre_get, f"/api/eecc/{sub}", dict(r.query_params))
        return N.ok(**d) if isinstance(d, dict) else N.ok(datos=d)
    except Exception as e:
        return N.err(e)


async def api_eecc_xlsx(r: Request):
    try:
        data = await _sync(_cierre_get, "/api/eecc.xlsx", dict(r.query_params), True)
        return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="EECC_RT54_{r.query_params.get("h", "")}_{r.query_params.get("alcance", "")}_DESAB.xlsx"'})
    except Exception as e:
        return N.err(e)


async def api_trilema(r: Request):
    try:
        from . import trilema
        return N.ok(**(await _sync(trilema.calcular)))
    except Exception as e:
        return N.err(e)


async def api_trilema_simular(r: Request):
    try:
        from . import trilema
        body = await r.json()
        return N.ok(**(await _sync(trilema.simular_trilema, body)))
    except Exception as e:
        return N.err(e)


async def api_rag(r: Request):
    try:
        from . import trilema
        q = (r.query_params.get("q") or "").strip()
        if not q:
            return N.ok(disponible=True, query="", n=0, resultados=[])
        tema = (r.query_params.get("tema") or "").strip() or None
        k = int(r.query_params.get("k") or 6)
        return N.ok(**(await _sync(trilema.buscar_rag, q, tema, k)))
    except Exception as e:
        return N.err(e)


async def api_porque(r: Request):
    """Por qué cambia el ROIC repetible entre ejercicios y qué de la macro explica lo no repetible (pentagono/porque.py)."""
    try:
        from . import porque
        return N.ok(**(await _sync(porque.leer)))
    except Exception as e:
        return N.err(e)


async def api_neurosimbolica(r: Request):
    """Finanzas neurosimbólicas aplicadas a DESAB: los 22 capítulos del libro de JPR con datos reales (pentagono/neurosimbolica.py)."""
    try:
        from . import neurosimbolica
        return N.ok(**(await _sync(neurosimbolica.leer, r.query_params.get("rehacer") == "1")))
    except Exception as e:
        return N.err(e)


async def api_negocios(r: Request):
    try:
        from . import negocios
        return N.ok(**(await _sync(negocios.vista, r.query_params.get("mes"))))
    except Exception as e:
        return N.err(e)


async def api_plan(r: Request):
    """Plan de creación de valor (plan_valor/): portada | unidades | presupuesto | valor | supuestos. Todo en USD."""
    try:
        import plan_valor
        return N.ok(**(await _sync(plan_valor.vista, r.query_params.get("parte") or "portada")))
    except ValueError as e:
        return N.err(e, 400)
    except Exception as e:
        return N.err(e)


async def api_plan_caja(r: Request):
    """Caja del EJ27 con los cambios de estimación aplicados: real o estimado contra presupuestado, en cualquier escala (USD)."""
    try:
        from plan_valor import caja_editable as CE
        q = r.query_params
        return N.ok(**(await _sync(CE.consulta, q.get("escala") or "mes", q.get("desde") or None, q.get("hasta") or None, q.get("version") or None)))
    except ValueError as e:
        return N.err(e, 400)
    except Exception as e:
        return N.err(e)


async def api_plan_caja_ajuste(r: Request):
    """{concepto, dia, valor_usd (null = volver a la proyección), motivo}: cambia la estimación de un día futuro y lo guarda en el historial."""
    if not N.edita(r):
        return N.solo_lectura()
    try:
        from plan_valor import caja_editable as CE
        b = await r.json()
        return N.ok(**(await _sync(CE.guardar, b.get("concepto"), b.get("dia"), b.get("valor_usd"), b.get("motivo") or "", N.usuario(r))))
    except ValueError as e:
        return N.err(e, 400)
    except Exception as e:
        return N.err(e)


async def api_plan_caja_historial(r: Request):
    try:
        from plan_valor import caja_editable as CE
        return N.ok(historial=await _sync(CE.historial))
    except Exception as e:
        return N.err(e)


async def api_plan_versiones(r: Request):
    try:
        from plan_valor import versiones as VER
        return N.ok(versiones=await _sync(VER.listar))
    except Exception as e:
        return N.err(e)


async def api_plan_version_fijar(r: Request):
    """{nombre, nota}: guarda una versión del presupuesto (base, óptimo, estimación) y de la caja día por día con los cambios vigentes."""
    if not N.edita(r):
        return N.solo_lectura()
    try:
        from plan_valor import versiones as VER
        b = await r.json()
        return N.ok(**(await _sync(VER.fijar, b.get("nombre") or "", b.get("nota") or "", N.usuario(r))))
    except ValueError as e:
        return N.err(e, 400)
    except Exception as e:
        return N.err(e)


async def api_plan_recalcular(r: Request):
    """Vuelve a armar el presupuesto óptimo con los cambios guardados en el presupuesto por organigrama."""
    if not N.edita(r):
        return N.solo_lectura()
    try:
        from plan_valor import presupuesto as PV
        from plan_valor import modelo as MO
        o = await _sync(PV.generar)
        await _sync(MO.generar)          # la estimación estadística con lo real que haya hasta hoy
        return N.ok(generado=o["generado"], resultado_base=o["eerr"]["base"]["total"]["resultado"], resultado_optimo=o["eerr"]["optimo"]["total"]["resultado"])
    except Exception as e:
        return N.err(e)


def _rutas_cierre_app() -> list[Route]:
    """Proceso de cierre de la app DESAB_cierre servido dentro de la plataforma (cierre_app/: proxy /cierre-app/…).
    Se suma desde acá para que ande aunque servidor.py no lo liste en MODULOS; si también lo lista, la ruta repetida no molesta."""
    try:
        import cierre_app
        return cierre_app.rutas()
    except Exception:
        import traceback
        traceback.print_exc()
        return []


def rutas() -> list[Route]:
    from . import manual as MAN
    try:   # presupuesto y cash flow vivos (26/11/2026): editables, versiones, escenarios, sensibilidad y ciclo diario/semanal
        from . import presupuesto_vivo as PV
        _vivo = PV.rutas()
    except Exception:  # noqa: BLE001 — un módulo roto no tumba el Tablero
        import traceback; traceback.print_exc(); _vivo = []
    try:   # drill-down del WACC por categorías (27/11/2026): préstamos por banco y proveedores por plan, sólo lectura
        from . import wacc_drill as WD
        _vivo = _vivo + WD.rutas()
    except Exception:  # noqa: BLE001
        import traceback; traceback.print_exc()
    try:   # glosario de escalas (V-, Merton, BRE) y Z″ único (revisión del Finance Council 30/11/2026, punto 4; glosario_escalas.py)
        import glosario_escalas as GE
        _vivo = _vivo + GE.rutas()
    except Exception:  # noqa: BLE001
        import traceback; traceback.print_exc()
    try:   # verificador de cifras: reglas de medición antes de emitir (29/11/2026, verificacion/verificador.py)
        from verificacion import verificador as VF
        _vivo = _vivo + VF.rutas()
    except Exception:  # noqa: BLE001
        import traceback; traceback.print_exc()
    try:   # financiar la necesidad de fondos a 0 %: fuentes sin costo, orden e interrelaciones (29/11/2026, pentagono/financiamiento_cero.py)
        from . import financiamiento_cero as F0
        _vivo = _vivo + F0.rutas()
    except Exception:  # noqa: BLE001
        import traceback; traceback.print_exc()
    try:   # costo de capital: qué tasa se compara con qué y por qué rinde poco el capital, por unidad (29/11/2026, pentagono/costo_capital.py)
        from . import costo_capital as CC
        _vivo = _vivo + CC.rutas()
    except Exception:  # noqa: BLE001
        import traceback; traceback.print_exc()
    try:   # motor de reglas tipo Logic-LM: pregunta → consulta formal → reglas → cálculo → respuesta verificada (28/11/2026, pentagono/logic_lm.py)
        from . import logic_lm as LL
        _vivo = _vivo + LL.rutas()
    except Exception:  # noqa: BLE001
        import traceback; traceback.print_exc()
    try:   # valor por región, plaza, localidad y cliente con reglas y modelo (29/11/2026, pentagono/territorio.py)
        from . import territorio as TE
        _vivo = _vivo + TE.rutas()
    except Exception:  # noqa: BLE001
        import traceback; traceback.print_exc()
    try:   # caja por unidad, revisión de la necesidad de 9,1 M, plan sin financiamiento y real contra estimado (29/11/2026, pentagono/caja_unidades.py)
        from . import caja_unidades as CU
        _vivo = _vivo + CU.rutas()
    except Exception:  # noqa: BLE001
        import traceback; traceback.print_exc()
    try:   # ¿alcanzan los fondos? vencimiento a vencimiento, mes por mes, real y proyectado a jun-27 (30/11/2026, pentagono/cobertura_vencimientos.py)
        from . import cobertura_vencimientos as CV
        _vivo = _vivo + CV.rutas()
    except Exception:  # noqa: BLE001
        import traceback; traceback.print_exc()
    try:   # motor de proyección integrada: grillas, estados, caja, escenarios y palancas en vivo (Fase 8, 30/11/2026, pentagono/motor_proy.py)
        from . import motor_proy as MP
        _vivo = _vivo + MP.rutas()
    except Exception:  # noqa: BLE001
        import traceback; traceback.print_exc()
    try:   # óptimo integrado: valor, liquidez, solvencia y riesgo en un solo programa lineal (04/12/2026, pentagono/optimo_integrado.py)
        from . import optimo_integrado as OI
        _vivo = _vivo + OI.rutas()
    except Exception:  # noqa: BLE001
        import traceback; traceback.print_exc()
    try:   # ¿se pagó bien o mal? efecto financiero y económico de cada pago a proveedores (27/11/2026, tesoreria/pago_proveedores.py)
        from tesoreria import pago_proveedores as PP
        _vivo = _vivo + PP.rutas()
    except Exception:  # noqa: BLE001
        import traceback; traceback.print_exc()
    return _vivo + MAN.rutas() + _rutas_cierre_app() + [Route("/pentagono", pagina), Route("/pentagono/", pagina), Route("/pentagono/web/{nombre}", estatico),
            Route("/api/pentagono/serie", api_serie), Route("/api/pentagono/regenerar", api_regenerar, methods=["POST"]),
            Route("/api/pentagono/negocios", api_negocios), Route("/api/pentagono/porque", api_porque), Route("/api/pentagono/neurosimbolica", api_neurosimbolica), Route("/api/pentagono/plan", api_plan), Route("/api/pentagono/plan/caja", api_plan_caja), Route("/api/pentagono/plan/caja/ajuste", api_plan_caja_ajuste, methods=["POST"]), Route("/api/pentagono/plan/caja/historial", api_plan_caja_historial), Route("/api/pentagono/plan/recalcular", api_plan_recalcular, methods=["POST"]), Route("/api/pentagono/plan/versiones", api_plan_versiones), Route("/api/pentagono/plan/versiones/fijar", api_plan_version_fijar, methods=["POST"]),
            Route("/api/pentagono/cifras", api_cifras),
            Route("/api/pentagono/trilema", api_trilema),
            Route("/api/pentagono/trilema/simular", api_trilema_simular, methods=["POST"]),
            Route("/api/pentagono/rag", api_rag),
            Route("/api/pentagono/cierre", api_cierre),
            Route("/api/pentagono/capital-empleado", api_capital_empleado),
            Route("/api/pentagono/formacion-valor", api_formacion_valor),
            Route("/api/pentagono/crecimiento-valor", api_crecimiento_valor),
            Route("/api/pentagono/limites-deuda", api_limites_deuda),
            Route("/api/pentagono/caja-historia", api_caja_historia),
            Route("/api/pentagono/estructura-variable", api_estructura_variable),
            Route("/api/pentagono/sintesis", api_sintesis),
            Route("/api/pentagono/cierre/firmar", api_firmar_director, methods=["POST"]),
            Route("/api/pentagono/causa", api_causa), Route("/api/pentagono/asientos", api_asientos),
            Route("/api/pentagono/presupuesto", api_presupuesto), Route("/api/pentagono/resultados", api_resultados), Route("/api/pentagono/palancas", api_palancas), Route("/api/pentagono/palancas/documento", api_palancas_doc), Route("/api/pentagono/presupuesto/celda", api_presupuesto_celda),
            Route("/api/pentagono/bienes", api_bienes), Route("/api/pentagono/bienes/serie", api_bienes_serie),
            Route("/api/pentagono/bienes/asiento.xlsx", api_bienes_xlsx),
            Route("/api/pentagono/eecc", api_eecc), Route("/api/pentagono/eecc.xlsx", api_eecc_xlsx),
            Route("/api/pentagono/eecc/{sub}", api_eecc_sub)]
