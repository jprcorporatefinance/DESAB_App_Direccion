"""Cierre contable anual: puente gestión ↔ contabilidad (USD y pesos reexpresados) y estados contables según la RT 54.

GET  /api/cierre/ejercicios                 ejercicios con datos, prueba de inflación de la norma, estado de la extracción
GET  /api/cierre/historia                   resumen por ejercicio: resultado y patrimonio en libros, reexpresados y en dólares
GET  /api/cierre/puente?ej=                 el ejercicio medido de cuatro formas y los puentes (Etapa 1)
GET  /api/cierre/estados?ej=&base=          estados RT 54 con comparativo, anexos y controles (base: reexpresado | libros)
GET  /api/cierre/excel?ej=&base=            todo lo anterior en un Excel para el contador
GET  /api/cierre/ajustes?ej=                ajustes de cierre del ejercicio
POST /api/cierre/ajustes                    proponer un ajuste {ej, concepto, debe, haber, importe, nota}
POST /api/cierre/ajustes/resolver           aprobar o rechazar {id, estado, nota}
POST /api/cierre/extraer                    vuelve a leer la contabilidad del ERP (en segundo plano)
GET  /api/cierre/mapeo?ej=                  cuentas con importe y el rubro o la línea donde caen
POST /api/cierre/mapeo                      reasignar una cuenta {cta, esp | er, sub} (vacío: vuelve a la regla)
GET  /api/cierre/papeles?ej=&base=          notas (automáticas y editables), partes relacionadas e impuesto diferido
POST /api/cierre/papeles                    guardar una nota o el papel del impuesto diferido {ej, clave, valor}
GET  /api/cierre/cotejo?ej=                 app (reexpresión propia) · libros · contabilidad cerrada · balance firmado, y la composición
GET  /api/cierre/cotejo/resumen             lo mismo resumido, para todos los ejercicios con balance firmado
POST /api/cierre/cotejo/proponer            arma los ajustes que faltan para llegar al balance firmado {ej}
POST /api/cierre/cotejo/aprobar             aprueba los ajustes propuestos desde el balance firmado {ej}
GET  /api/cierre/firmado?ej=                el balance firmado cargado
POST /api/cierre/firmado                    cargar o corregir el balance firmado {ej, er, esp, tot, fuente}
"""
from __future__ import annotations

import functools
import io
import threading
import traceback

import nucleo as N

TITULO = "Cierre contable anual (RT 54)"
_estado = {"corriendo": False, "log": [], "error": None}


def _firma() -> tuple:
    from . import extraer as X
    from . import rubros as RB
    return tuple((f.name, f.stat().st_mtime) for f in sorted(X.RAW.glob("*.pkl"))) + RB.firma_mapeo()


@functools.lru_cache(maxsize=64)
def _puente(ej: int, firma: tuple) -> dict:
    from . import motor as MO
    return N.limpio(MO.puente(ej))


@functools.lru_cache(maxsize=64)
def _estados(ej: int, base: str, firma: tuple, ajustes_sello: tuple) -> dict:
    from . import rt54
    return N.limpio(rt54.estados(ej, base))


def papeles_de_trabajo(ej: int, base: str) -> dict:
    from . import papeles as PA
    E = _estados(ej, base, _firma(), _sello_ajustes(ej))
    return N.limpio({"notas": PA.notas(ej, base, E), "impuesto_diferido": PA.impuesto_diferido(ej, E)})


def _sello_ajustes(ej: int) -> tuple:
    from . import ajustes as AJ
    return tuple((a["id"], a["estado"], a["importe"]) for a in AJ.listar(ej))


def ejercicios() -> dict:
    from . import extraer as X
    from . import indices as I
    from . import motor as MO
    try:
        B = MO.base()
    except FileNotFoundError:
        return {"ejercicios": [], "extraccion": _estado, "mensaje": "Todavía no se leyó la contabilidad del ERP: tocá «Leer la contabilidad»."}
    ejs = sorted(e for e in B["ejs"] if e > B["primero"] and (X.RAW / f"mov_{e}.pkl").exists())
    out = []
    for e in ejs:
        d, h, est = B["ejs"][e]
        try:
            ctx = I.contexto(h)
        except Exception:
            ctx = None
        out.append({"ej": e, "desde": d, "hasta": h, "cerrado": est == "C", "contexto": ctx})
    return {"ejercicios": out, "extraccion": _estado}


@functools.lru_cache(maxsize=4)
def _historia(firma: tuple) -> list:
    from . import motor as MO
    filas = []
    for e in ejercicios()["ejercicios"]:
        try:
            p = MO.puente(e["ej"])
        except Exception as ex:
            filas.append({"ej": e["ej"], "error": str(ex)})
            continue
        L = lambda r: r["er"]["lineas"]["Resultado del ejercicio"] if r and "er" in r else None
        g = p.get("gestion") or {}
        us = p["dolares"] if "error" not in p["dolares"] else None
        tc = p.get("tc_cierre")
        filas.append({"ej": e["ej"], "tc": tc, "ventas_usd": us["er"]["lineas"].get("Ventas netas de bienes y servicios") if us else None,
                      "rn_libros": L(p["registrado"]), "rn_reexpresado": L(p["reexpresado"]), "rn_usd": L(us) if us else None,
                      "rn_gestion": g.get("resultado_neto"), "eva": g.get("eva"), "margen_eva": g.get("eva_margen"),
                      "pn_libros": p["registrado"]["tot"]["Patrimonio neto"], "pn_reexpresado": p["reexpresado"]["tot"]["Patrimonio neto"],
                      "pn_usd": us["tot"]["Patrimonio neto"] if us else None, "recpam": p["reexpresado"]["recpam"],
                      "recpam_registrado": p["control_axi"]["recpam_registrado"], "remedicion_usd": us["remedicion"] if us else None,
                      "efecto_tcr": (p.get("pesos_vs_dolares") or {}).get("efecto_tipo_de_cambio_real"),
                      "inflacion": (p.get("contexto") or {}).get("inflacion_anual")})
    return N.limpio(filas)


def _extraer_bg(quien: str):
    from . import extraer as X

    def correr():
        _estado.update(corriendo=True, log=[], error=None)
        try:
            X.extraer(log=lambda m: _estado["log"].append(m))
            _puente.cache_clear(); _estados.cache_clear(); _historia.cache_clear()
            N.historial(quien, "cierre", "lectura de la contabilidad", "")
            _proponer_cierres(quien, log=lambda m: _estado["log"].append(m))
        except Exception as e:
            _estado["error"] = str(e)
            traceback.print_exc()
        finally:
            _estado["corriendo"] = False
    threading.Thread(target=correr, daemon=True).start()


def _proponer_cierres(quien: str, log=print):
    """Después de leer el ERP: en cada ejercicio con balance firmado, propone los ajustes que falten para la contabilidad cerrada."""
    from . import cotejo as K
    for ej in K.firmados():
        try:
            n = len(K.proponer(ej, quien)["propuestos"])
            if n:
                log(f"EJ{str(ej)[2:]}: {n} ajustes propuestos para llegar al balance firmado")
        except Exception as e:
            log(f"EJ{str(ej)[2:]}: no se pudo cotejar con el balance firmado ({e})")


def actualizar(usuario: str = "sistema", log=print):
    """Para «Actualizar todo»: relee la contabilidad del ERP y deja propuestos los ajustes de cierre que falten."""
    from . import extraer as X
    X.extraer(log=log)
    _puente.cache_clear(); _estados.cache_clear(); _historia.cache_clear()
    N.historial(usuario, "cierre", "lectura de la contabilidad", "desde «Actualizar todo»")
    _proponer_cierres(usuario, log=log)


# ------------------------------------------------------------------ Excel para el contador
def excel(ej: int, base: str) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from . import ajustes as AJ
    from . import rubros as RB
    E = _estados(ej, base, _firma(), _sello_ajustes(ej))
    P = _puente(ej, _firma())
    wb = Workbook()
    neg, cab = Font(bold=True), PatternFill("solid", fgColor="1F3A5F")
    blanco = Font(bold=True, color="FFFFFF")
    fmt = '#,##0;[Red]-#,##0'
    leyenda = (f"DESAB · Ejercicio cerrado el {E['cierre']} · moneda de cierre "
               f"({'reexpresión propia según la RT 54' if base != 'libros' else 'libros de la empresa'}) · BORRADOR para el contador que firma")

    def hoja(nombre, titulo, cols, filas, ancho=(46,)):
        ws = wb.create_sheet(nombre[:31])
        ws.append([titulo]); ws["A1"].font = Font(bold=True, size=13)
        ws.append([leyenda])
        ws.append([])
        ws.append(cols)
        for c in ws[4]:
            c.font, c.fill = blanco, cab
        for f in filas:
            ws.append(f)
        for i in range(1, len(cols) + 1):
            ws.column_dimensions[get_column_letter(i)].width = ancho[i - 1] if i <= len(ancho) else 18
        for row in ws.iter_rows(min_row=5):
            for c in row[1:]:
                if isinstance(c.value, (int, float)):
                    c.number_format = fmt
        return ws

    ant = E.get("anterior") or {"esp": {}, "er": {}}
    ta = E.get("tot_anterior") or {}
    wb.remove(wb.active)
    filas = []
    for sec, nom in RB.SECCIONES.items():
        filas.append([nom.upper()])
        for r in [x[0] for x in RB.ESP if x[1] == sec] + (["Resultado del ejercicio"] if sec == "PN" else []):
            filas.append([r, E["esp"].get(r, 0.0), ant["esp"].get(r)])
        filas.append([f"Total {nom.lower()}", E["tot"][nom], ta.get(nom)])
    filas += [["TOTAL DEL ACTIVO", E["tot"]["Activo"], ta.get("Activo")], ["TOTAL DEL PASIVO", E["tot"]["Pasivo"], ta.get("Pasivo")]]
    hoja("Situación patrimonial", "Estado de situación patrimonial", ["Rubro", f"Al {E['cierre']}", "Ejercicio anterior"], filas)
    hoja("Resultados", "Estado de resultados", ["Concepto", "Ejercicio", "Ejercicio anterior"],
         [[k, E["er"].get(k, 0.0), ant["er"].get(k)] for k in RB.ER] + [[], ["Resultados financieros y por tenencia (incluido el RECPAM): apertura"]] +
         [[k, v] for k, v in (E.get("financieros") or {}).items() if v is not None])
    ee = E["eepn"]
    hoja("Evolución del PN", "Estado de evolución del patrimonio neto", ["Concepto"] + ee["columnas"] + ["Total"],
         [[f["concepto"]] + [f[c] for c in ee["columnas"]] + [f["Total"]] for f in ee["filas"]])
    if E.get("efe"):
        F = E["efe"]
        filas = ([["Efectivo al inicio", F["efectivo_inicio"]], ["Efectivo al cierre", F["efectivo_cierre"]], ["Variación neta del efectivo", F["variacion"]], [],
                  ["ACTIVIDADES OPERATIVAS"]] + [[k, v] for k, v in F["operativas"].items()] + [["Total actividades operativas", F["total_operativas"]], [],
                 ["ACTIVIDADES DE INVERSIÓN"]] + [[k, v] for k, v in F["inversion"].items()] + [["Total actividades de inversión", F["total_inversion"]], [],
                 ["ACTIVIDADES DE FINANCIACIÓN"]] + [[k, v] for k, v in F["financiacion"].items()] + [["Total actividades de financiación", F["total_financiacion"]], [],
                 ["Resultados financieros y por tenencia generados por el efectivo (incl. RECPAM)", F["resultados_del_efectivo"]]])
        hoja("Flujo de efectivo", "Estado de flujo de efectivo (método indirecto)", ["Concepto", "Ejercicio"], filas, (72,))
    A = E["anexos"]
    hoja("Anexo bienes de uso", "Anexo · Bienes de uso", ["Clase", "Origen al inicio", "Altas", "Bajas", "Origen al cierre", "Amort. acum. inicio",
         "Amort. del ejercicio", "Amort. de bajas", "Amort. acum. cierre", "Neto al cierre"],
         [[b["clase"], b["origen_inicio"], b["altas"], b["bajas"], b["origen_cierre"], b["amort_inicio"], b["amort_ejercicio"], b["amort_bajas"],
           b["amort_cierre"], b["neto_cierre"]] for b in A["bienes_de_uso"]], (38,))
    c = A["costo_de_ventas"]
    hoja("Anexo costo de ventas", "Anexo · Costo de las mercaderías vendidas", ["Concepto", "Importe"],
         [["Existencia al inicio", c["existencia_inicial"]], ["Compras y producción (por diferencia)", c["compras_y_produccion"]],
          ["Existencia al cierre", -c["existencia_final"] if c["existencia_final"] is not None else None], ["Costo de las mercaderías vendidas", c["costo_de_ventas"]]])
    hoja("Anexo moneda extranjera", "Anexo · Activos y pasivos en moneda extranjera", ["Rubro", "Sección", "Monto en USD", "Cambio vigente", "Monto en pesos"],
         [[m["rubro"], m["seccion"], m["usd"], m["cambio"], m["pesos"]] for m in A["moneda_extranjera"]], (34, 22))
    hoja("Anexo gastos", "Anexo · Gastos por naturaleza y función (Ley 19.550, art. 64)", ["Naturaleza", "Comerciales", "Administrativos",
         "Logística", "Total"], [[g["naturaleza"], g["Gastos de comercialización"], g["Gastos de administración"], g["Gastos de logística"], g["total"]]
                                 for g in A["gastos"]], (40,))
    filas = []
    for rub, cs in A["composicion"].items():
        filas.append([str(rub).upper()])
        filas += [[f"  {x['cuenta']} {x['nombre']}", x["saldo"]] for x in cs]
    hoja("Notas composición", "Notas · Composición de los principales rubros (cuentas de mayor saldo)", ["Cuenta", "Saldo"], filas, (64,))
    hoja("Ajustes de cierre", "Ajustes de cierre", ["#", "Concepto", "Debe", "Haber", "Importe", "Estado", "Propuso", "Resolvió", "Nota"],
         [[a["id"], a["concepto"], a["debe"], a["haber"], a["importe"], a["estado"], a["creado_por"], a["resuelto_por"], a["nota"]] for a in AJ.listar(ej)],
         (6, 40, 26, 26))
    PP = papeles_de_trabajo(ej, base)
    NT = PP["notas"]
    filas = []
    for i, n in enumerate(NT["automaticas"] + [{"titulo": x["titulo"], "texto": x["texto"]} for x in NT["editables"] if x["texto"]], 1):
        filas += [[f"{i}. {n['titulo']}".upper()], [n["texto"]], []]
    ws = hoja("Notas", "Notas a los estados contables (borrador)", ["Nota"], filas, (120,))
    for row in ws.iter_rows(min_row=5):
        row[0].alignment = Alignment(wrap_text=True, vertical="top")
    hoja("Partes relacionadas", "Partes relacionadas · saldos y operaciones (cuentas que nombran directores o accionistas)",
         ["Cuenta", "Nombre", "Concepto", "Rubro / línea", "Importe"],
         [[x["cuenta"], x["nombre"], x["concepto"], x["rubro"], x["importe"]] for x in NT["partes_relacionadas"]], (20, 52, 24, 30))
    D = PP["impuesto_diferido"]
    hoja("Impuesto diferido", f"Impuesto diferido · método del pasivo · tasa {D['tasa']:.0%}",
         ["Rubro", "Valor contable", "Valor nominal (ref.)", "Base fiscal", "Diferencia temporaria", "Impuesto diferido (+ pasivo)"],
         [[f["rubro"], f["contable"], f["nominal"], f["fiscal"], f["diferencia"], f["impuesto"]] for f in D["filas"]] +
         [[], ["Pasivo neto por impuesto diferido requerido", None, None, None, None, D["pasivo_neto_requerido"]],
          ["Registrado en libros", None, None, None, None, D["registrado_libros"]], ["Registrado por ajustes aprobados", None, None, None, None, D["registrado_ajustes"]],
          ["AJUSTE PENDIENTE", None, None, None, None, D["ajuste"]]], (44,))
    k = E["control"]
    hoja("Controles", "Controles del cierre", ["Control", "Valor"],
         [["El balance cierra (activo = pasivo + patrimonio)", "Sí" if k["balance_cierra"] else "NO"], ["Diferencia", k["diferencia"]],
          ["RECPAM por diferencia del balance", k["recpam_por_diferencia"]], ["RECPAM directo (posición monetaria mes a mes)", k["recpam_directo"]],
          ["Los dos RECPAM coinciden", "Sí" if k["recpam_cuadra"] else "NO"], ["Patrimonio neto en libros", k["pn_libros"]],
          ["Patrimonio neto reexpresado (propio)", k["pn_reexpresado"]], ["Resultado en libros", k["resultado_libros"]],
          ["Resultado reexpresado (propio)", k["resultado_reexpresado"]],
          ["Inflación de 3 años al cierre", (E["contexto"] or {}).get("inflacion_3_anios")], ["Índice usado", (E["contexto"] or {}).get("fuente")]], (60,))
    pv, gc = P.get("pesos_vs_dolares") or {}, P.get("gestion_vs_contable") or {}
    hoja("Puente gestión", "Puente: libros, reexpresión, dólares y gestión", ["Concepto", "Importe"],
         [["Resultado en libros (pesos)", P["registrado"]["er"]["lineas"]["Resultado del ejercicio"]],
          ["Resultado reexpresado propio (pesos de cierre)", P["reexpresado"]["er"]["lineas"]["Resultado del ejercicio"]],
          ["Resultado contable en dólares (método temporal)", ((P["dolares"].get("er") or {}).get("lineas") or {}).get("Resultado del ejercicio")],
          ["Resultado de gestión en dólares (Rentabilidad)", gc.get("resultado_gestion")],
          ["Reexpresado en dólares (÷ cambio de cierre)", pv.get("resultado_pesos_al_cierre_en_usd")],
          ["Efecto del tipo de cambio real (pesos − dólares)", pv.get("efecto_tipo_de_cambio_real")],
          ["RECPAM en dólares", pv.get("recpam_en_usd")], ["Remedición de partidas en pesos (USD)", pv.get("remedicion_usd")],
          ["Ajuste costo por kardex (contable − kardex, USD)", gc.get("ajuste_costo_kardex")],
          ["Rentas de la macro dentro del resultado (USD)", gc.get("rentas_macro")]], (60,))
    for ws in wb.worksheets:
        ws.sheet_view.showGridLines = False
        for row in ws.iter_rows(min_row=5):
            v = row[0].value if row else None
            if isinstance(v, str) and (v.isupper() or v.startswith(("Total", "TOTAL"))):
                for cc in row:
                    cc.font = neg
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def _rutas_normativa():
    from cierre import normativa
    return normativa.rutas()


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.responses import Response
    from starlette.routing import Route

    def _ej(r):
        return int(r.query_params.get("ej") or 0)

    async def h_ejercicios(r):
        try:
            return N.ok(await run_in_threadpool(ejercicios))
        except Exception as e:
            return N.err(e)

    async def h_historia(r):
        try:
            return N.ok({"filas": await run_in_threadpool(lambda: _historia(_firma()))})
        except Exception as e:
            return N.err(e)

    async def h_puente(r):
        try:
            return N.ok(await run_in_threadpool(lambda: _puente(_ej(r), _firma())))
        except Exception as e:
            return N.err(e)

    async def h_estados(r):
        try:
            ej, base = _ej(r), r.query_params.get("base") or "reexpresado"
            return N.ok(await run_in_threadpool(lambda: _estados(ej, base, _firma(), _sello_ajustes(ej))))
        except Exception as e:
            return N.err(e)

    async def h_excel(r):
        try:
            ej, base = _ej(r), r.query_params.get("base") or "reexpresado"
            data = await run_in_threadpool(lambda: excel(ej, base))
            return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            headers={"Content-Disposition": f'attachment; filename="DESAB_estados_contables_EJ{ej}_{base}.xlsx"'})
        except Exception as e:
            return N.err(e)

    async def h_ajustes(r):
        from . import ajustes as AJ
        try:
            if r.method == "GET":
                return N.ok({"ajustes": AJ.listar(_ej(r))})
            b = N.json_body((await r.body()).decode() or "{}")
            return N.ok(AJ.proponer(int(b.get("ej")), b.get("concepto") or "", b.get("debe"), b.get("haber"), float(b.get("importe") or 0),
                                    b.get("nota") or "", N.usuario(r), base=b.get("base") or "todas"))
        except Exception as e:
            return N.err(e, 400 if isinstance(e, ValueError) else 500)

    async def h_resolver(r):
        from . import ajustes as AJ
        try:
            b = N.json_body((await r.body()).decode() or "{}")
            return N.ok(AJ.resolver(int(b.get("id")), b.get("estado"), N.usuario(r), b.get("nota") or ""))
        except Exception as e:
            return N.err(e, 400 if isinstance(e, ValueError) else 500)

    async def h_mapeo(r):
        from . import papeles as PA
        from . import rubros as RB
        try:
            if r.method == "GET":
                return N.ok(N.limpio(await run_in_threadpool(lambda: PA.mapeo(_ej(r)))))
            b = N.json_body((await r.body()).decode() or "{}")
            return N.ok(RB.reasignar(str(b.get("cta") or "").strip(), b.get("esp") or None, b.get("er") or None, b.get("sub") or None, N.usuario(r)))
        except Exception as e:
            return N.err(e, 400 if isinstance(e, ValueError) else 500)

    async def h_papeles(r):
        from . import papeles as PA
        try:
            if r.method == "GET":
                ej, base = _ej(r), r.query_params.get("base") or "reexpresado"
                return N.ok(await run_in_threadpool(lambda: papeles_de_trabajo(ej, base)))
            b = N.json_body((await r.body()).decode() or "{}")
            return N.ok(PA.guardar(int(b.get("ej")), str(b.get("clave") or ""), b.get("valor"), N.usuario(r)))
        except Exception as e:
            return N.err(e, 400 if isinstance(e, ValueError) else 500)

    async def h_extraer(r):
        try:
            if not _estado["corriendo"]:
                _extraer_bg(N.usuario(r))
            return N.ok({"corriendo": True})
        except Exception as e:
            return N.err(e)

    async def h_cotejo(r):
        from . import cotejo as K
        try:
            return N.ok(await run_in_threadpool(lambda: K.cotejo(_ej(r))))
        except Exception as e:
            return N.err(e)

    async def h_cotejo_resumen(r):
        from . import cotejo as K
        try:
            return N.ok({"filas": await run_in_threadpool(lambda: K.resumen(K.firmados()))})
        except Exception as e:
            return N.err(e)

    async def h_cotejo_accion(r):
        from . import cotejo as K
        try:
            if not N.edita(r):
                raise PermissionError("Sólo quien edita el cierre puede proponer o aprobar ajustes")
            b = N.json_body((await r.body()).decode() or "{}")
            fn = K.proponer if r.url.path.endswith("proponer") else K.aprobar_propuestos
            return N.ok(await run_in_threadpool(lambda: fn(int(b.get("ej")), N.usuario(r))))
        except Exception as e:
            return N.err(e, 400 if isinstance(e, (ValueError, PermissionError)) else 500)

    async def h_firmado(r):
        from . import cotejo as K
        try:
            if r.method == "GET":
                return N.ok({"firmado": K.firmado(_ej(r)), "ejercicios": K.firmados()})
            if not N.edita(r):
                raise PermissionError("Sólo quien edita el cierre puede cargar el balance firmado")
            b = N.json_body((await r.body()).decode() or "{}")
            return N.ok(K.guardar_firmado(int(b.get("ej")), b, b.get("fuente") or "", N.usuario(r)))
        except Exception as e:
            return N.err(e, 400 if isinstance(e, (ValueError, PermissionError)) else 500)

    return [Route("/api/cierre/ejercicios", h_ejercicios), Route("/api/cierre/historia", h_historia),
            Route("/api/cierre/cotejo", h_cotejo), Route("/api/cierre/cotejo/resumen", h_cotejo_resumen),
            Route("/api/cierre/cotejo/proponer", h_cotejo_accion, methods=["POST"]), Route("/api/cierre/cotejo/aprobar", h_cotejo_accion, methods=["POST"]),
            Route("/api/cierre/firmado", h_firmado, methods=["GET", "POST"]),
            Route("/api/cierre/puente", h_puente), Route("/api/cierre/estados", h_estados), Route("/api/cierre/excel", h_excel),
            Route("/api/cierre/ajustes", h_ajustes, methods=["GET", "POST"]),
            Route("/api/cierre/ajustes/resolver", h_resolver, methods=["POST"]),
            Route("/api/cierre/extraer", h_extraer, methods=["POST"]),
            Route("/api/cierre/mapeo", h_mapeo, methods=["GET", "POST"]),
            Route("/api/cierre/papeles", h_papeles, methods=["GET", "POST"])] + _rutas_mensual() + _rutas_normativa()


def _rutas_mensual():
    """Estados por período con drill-down, comparación del costo kardex/contable y cierre mensual automático (nov. 2026)."""
    from starlette.concurrency import run_in_threadpool
    from starlette.responses import Response
    from starlette.routing import Route
    from . import mensual as CMN
    from . import periodos as PE

    def q(r, k, d=None):
        v = r.query_params.get(k)
        return v if v not in (None, "", "null", "undefined") else d

    def get(fn):
        async def h(r):
            try:
                return N.ok(await run_in_threadpool(fn, r))
            except Exception as e:
                return N.err(e, 400 if isinstance(e, ValueError) else 500)
        return h

    def post(fn):
        async def h(r):
            if not N.edita(r):
                return N.err(PermissionError("Sólo quien edita el cierre puede hacer esto."), 403)
            try:
                b = N.json_body((await r.body()).decode() or "{}")
                return N.ok(await run_in_threadpool(fn, b, N.usuario(r)))
            except Exception as e:
                return N.err(e, 400 if isinstance(e, (ValueError, RuntimeError)) else 500)
        return h

    async def h_xls(r):
        try:
            mes = q(r, "mes") or CMN.ultimo_mes()
            data = await run_in_threadpool(lambda: CMN.excel(mes))
            return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            headers={"Content-Disposition": f'attachment; filename="DESAB_asientos_cierre_{mes}.xlsx"'})
        except Exception as e:
            return N.err(e)

    return [
        Route("/api/cierre/periodos", get(lambda r: PE.consultar(q(r, "estado", "er"), q(r, "per", "mes"), q(r, "desde"), q(r, "hasta"),
                                                                  q(r, "moneda", "usd"), q(r, "base", "contable")))),
        Route("/api/cierre/periodos/asientos", get(lambda r: PE.asientos_cuenta(q(r, "cta"), q(r, "desde"), q(r, "hasta")))),
        Route("/api/cierre/periodos/kardex", get(lambda r: PE.kardex_composicion(q(r, "clave"), q(r, "desde"), q(r, "hasta")))),
        Route("/api/cierre/costo_historia", get(lambda r: PE.costo_historia())),
        Route("/api/cierre/mensual", get(lambda r: CMN.corrida(q(r, "mes")))),
        Route("/api/cierre/mensual/estado", get(lambda r: CMN.estado())),
        Route("/api/cierre/mensual/procesar", post(lambda b, u: CMN.procesar(b.get("mes"), u, bool(b.get("leer_erp", True)))), methods=["POST"]),
        Route("/api/cierre/mensual/asiento", post(lambda b, u: CMN.resolver_asiento(int(b["id"]), b["estado"], b.get("nota", ""), u)), methods=["POST"]),
        Route("/api/cierre/mensual/cerrar", post(lambda b, u: CMN.cerrar_mes(b["mes"], u, b.get("notas", ""))), methods=["POST"]),
        Route("/api/cierre/mensual/excel", h_xls),
    ]
