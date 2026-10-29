"""Explorador de composición (drill-down) para todos los gráficos: de cualquier monto a las operaciones que lo forman.

Niveles: grupo de centros de costo → centro de costo (sucursal, negocio o área) → cuenta (o rubro, si es venta/costo)
→ operaciones (tabla) → operación (asiento completo, contrapartidas, comprobante de origen, proveedor o cliente, auditoría).

GET /api/drill/nivel        arma un nivel. Parámetros:
    grupos   rubros de control que se suman (Ventas, Costo de ventas, Bonificaciones de proveedores, Recuperos y servicios,
             Otros ingresos operativos, Sueldos y cargas, Gastos fijos, Gastos semifijos y no recurrentes, Gastos variables,
             Amortizaciones), separados por «|»; «estructura» = sueldos + fijos + semifijos + variables + amortizaciones
    fuente   real | ppto | var (real − presupuesto)
    desde, hasta (AAAA-MM), version, gcc (grupo de centros de costo), entidad, clave (cuenta o rubro)
GET /api/drill/operaciones  renglones contables (o facturas) de una cuenta/rubro y período, leídos de la base en el momento
GET /api/drill/operacion    la ficha de una operación (asiento o factura)
Cada monto viaja con su porcentaje de la venta del mismo período y fuente.
"""
from __future__ import annotations

import copy
import re

import numpy as np
import pandas as pd
from starlette.concurrency import run_in_threadpool
from starlette.routing import Route

import config as C
import control
import motor
import nucleo as N
import ppto_servicio as PS

TITULO = "Explorador"

GRUPOS_CC = {
    "Red comercial (plazas)": list(C.PLAZAS),
    "Negocios de combustibles y granos": ["Combustibles", "Granos"],
    "Logística y abastecimiento": ["Logística de abastecimiento", "Compras", "Planta de fertilizantes CPyD"],
    "Comercial central y marketing": ["Comercialización sin sucursal", "Marketing", "Calidad, DESAT y agricultura de precisión"],
    "Administración y finanzas": ["Dirección y administración", "Tesorería y servicios de SFC", "Créditos y cobranzas",
                                  "Impuestos sobre ventas y débitos bancarios"],
    "Tecnología y personas": ["TIC y RRHH"],
    "Amortizaciones y ajustes contables": ["Amortizaciones centrales", "Diferencia de costo contable", "Corporativo"],
}
E2G = {e: g for g, es in GRUPOS_CC.items() for e in es}
ESTRUCTURA = ["Sueldos y cargas", "Gastos fijos", "Gastos semifijos y no recurrentes", "Gastos variables", "Amortizaciones"]
POR_RUBRO = {"Ventas", "Costo de ventas"}
_cache: dict = {}


def _nombres() -> dict:
    """Descripción contable de cada cuenta (de la foto de lo real)."""
    import extraer
    R = extraer.leer()
    k = ("nombres", R and R.get("generado"))
    if k not in _cache:
        _cache[k] = dict(zip(R["resultados"].cta, R["resultados"].des)) if R else {}
    return _cache[k]


# ---------------------------------------------------------------- datos base
def _ppto(vid):
    v = PS._version(int(vid)) if vid else None
    if not v:
        with PS._con() as c:
            r = c.execute("SELECT id FROM versiones ORDER BY (estado='aprobado') DESC, (optimizacion IS NOT NULL) DESC, id DESC LIMIT 1").fetchone()
        v = PS._version(r[0]) if r else None
    if not v:
        return None, None
    k = ("o", v["id"], v["modificado"])
    if k not in _cache:
        _cache[k] = motor.calcular(copy.deepcopy(v["supuestos"]))
    return _cache[k], v


def _filas(fuente: str, vid, desde: str, hasta: str) -> pd.DataFrame:
    """Filas normalizadas (ym, entidad, gcc, grupo, sub, cuenta, usd) de la fuente y el período."""
    def norm(df):
        d = control._normalizar(df[~df.linea.isin(["Resultados financieros", "Impuesto a las ganancias"])])
        d = d[(d.ym >= desde) & (d.ym <= hasta)]
        d["gcc"] = d.entidad.map(E2G).fillna("Amortizaciones y ajustes contables")
        return d[["ym", "entidad", "gcc", "grupo", "sub", "cuenta", "usd"]]
    if fuente == "real":
        return norm(PS.real()["resultados"])
    o, _ = _ppto(vid)
    p = norm(o["resultados"]) if o is not None else pd.DataFrame(columns=["ym", "entidad", "gcc", "grupo", "sub", "cuenta", "usd"])
    if fuente == "ppto":
        return p
    r = norm(PS.real()["resultados"])
    p = p.copy(); p["usd"] = -p["usd"]
    return pd.concat([r, p], ignore_index=True)          # var = real − presupuesto


def nivel(grupos: list[str], fuente: str, vid, desde: str, hasta: str, gcc: str | None, entidad: str | None, por: str | None = None) -> dict:
    d = _filas(fuente, vid, desde, hasta)
    venta_tot = float(_filas(fuente if fuente != "var" else "real", vid, desde, hasta).query("grupo == 'Ventas'").usd.sum())
    sel = d[d.grupo.isin(grupos)]
    ruta = [{"nivel": "gcc", "titulo": "Todos los centros de costo"}]
    if por == "grupo" and not gcc and not entidad:
        # primer nivel de un resultado (EBIT, contribución): de la venta al resultado, rubro por rubro, sin netear por centro de costo
        g = sel.groupby("grupo").usd.sum()
        items = [{"n": k, "clave": k, "v": float(g[k]), "abre": "gcc", "pct": float(g[k]) / venta_tot if venta_tot else None,
                  "partes": [{"n": e, "v": float(v)} for e, v in sel[sel.grupo == k].groupby("gcc").usd.sum().items() if abs(v) >= 1]}
                 for k in control.ORDEN_GRUPO if k in g.index and abs(g[k]) >= 1]
        total = float(sum(x["v"] for x in items))
        return N.limpio({"titulo": "De la venta al resultado", "ruta": ruta, "siguiente": "gcc", "items": items, "total": total,
                         "venta": venta_tot, "pct_total": total / venta_tot if venta_tot else None, "venta_entidad": None,
                         "fuente": fuente, "desde": desde, "hasta": hasta, "grupos": grupos, "gcc": None, "entidad": None,
                         "por": "grupo", "con_operaciones": fuente != "ppto"})
    if entidad:
        sel = sel[sel.entidad == entidad]
        ruta += [{"nivel": "entidad", "titulo": E2G.get(entidad, ""), "gcc": E2G.get(entidad)}, {"nivel": "clave", "titulo": entidad, "entidad": entidad}]
        por_rubro = set(grupos) <= POR_RUBRO
        clave = sel.groupby(["sub", "cuenta"]).usd.sum().reset_index()
        nom = _nombres()
        items = [{"n": (nom.get(r.cuenta, r.sub) if r.cuenta and r.sub in ("Granos", "Combustibles", "Ajuste contable") else r.sub), "clave": r.cuenta or r.sub, "cuenta": r.cuenta, "rubro": r.sub if por_rubro else None,
                  "v": float(r.usd), "abre": "operaciones"} for r in clave.itertuples() if abs(r.usd) >= 1]
        sig = "operaciones"
        titulo = entidad
        ven_e = float(_filas(fuente if fuente != "var" else "real", vid, desde, hasta).query("grupo == 'Ventas' and entidad == @entidad").usd.sum())
    elif gcc:
        sel = sel[sel.gcc == gcc]
        ruta += [{"nivel": "entidad", "titulo": gcc, "gcc": gcc}]
        g = sel.groupby("entidad").usd.sum()
        items = [{"n": e, "clave": e, "v": float(v), "abre": "clave"} for e, v in g.items() if abs(v) >= 1]
        sig, titulo, ven_e = "clave", gcc, None
    else:
        g = sel.groupby("gcc").usd.sum()
        orden = list(GRUPOS_CC)
        items = [{"n": k, "clave": k, "v": float(g[k]), "abre": "entidad"} for k in orden if k in g.index and abs(g[k]) >= 1]
        sig, titulo, ven_e = "entidad", "Todos los centros de costo", None
    # composición de cada barra por rubro de control (tooltip)
    for it in items:
        if not entidad:
            sub = sel[(sel.gcc == it["clave"]) if not gcc else (sel.entidad == it["clave"])]
            comp = sub.groupby("grupo").usd.sum()
            it["partes"] = [{"n": k, "v": float(v)} for k, v in comp.items() if abs(v) >= 1]
        it["pct"] = it["v"] / venta_tot if venta_tot else None
        if ven_e:
            it["pct_entidad"] = it["v"] / ven_e
    items.sort(key=lambda x: x["v"])                         # lo que más resta primero
    total = float(sum(x["v"] for x in items))
    return N.limpio({"titulo": titulo, "ruta": ruta, "siguiente": sig, "items": items, "total": total, "venta": venta_tot,
                     "pct_total": total / venta_tot if venta_tot else None, "venta_entidad": ven_e, "fuente": fuente,
                     "desde": desde, "hasta": hasta, "grupos": grupos, "gcc": gcc, "entidad": entidad,
                     "con_operaciones": fuente != "ppto"})


# ---------------------------------------------------------------- operaciones (base del ERP, sólo lectura)
_F = re.compile(r"^\d{4}-\d{2}$")
_CTA = re.compile(r"^[0-9.]+$")


def _fin_mes(ym: str) -> str:
    y, m = int(ym[:4]), int(ym[5:7])
    return f"{y + (m == 12)}-{(m % 12) + 1:02d}-01"


def operaciones(entidad: str, cuenta: str | None, rubro: str | None, desde: str, hasta: str, fuente: str, vid) -> dict:
    if not (_F.match(desde) and _F.match(hasta)):
        raise ValueError("Período inválido.")
    from db import Sesion
    if fuente == "ppto":
        return presupuesto_linea(entidad, cuenta, rubro, desde, hasta, vid)
    if rubro and not cuenta and entidad in C.PLAZAS and rubro in C.RUBROS.values():
        return facturas(entidad, rubro, desde, hasta)
    if not cuenta or not _CTA.match(cuenta):
        # sueldos u otras líneas sin cuenta única: todas las cuentas de esa línea en la entidad
        X = PS.real()["resultados"]
        d = control._normalizar(X[(X.entidad == entidad) & (X.ym >= desde) & (X.ym <= hasta)])
        ctas = sorted({c for c in d[d["sub"] == (rubro or cuenta)].cuenta.unique() if c and _CTA.match(c)} |
                      {c for c in X[(X.entidad == entidad) & X.sueldo & (X.ym >= desde) & (X.ym <= hasta)].cuenta.unique() if (rubro or cuenta) == "Sueldos y cargas" and c})
    else:
        ctas = [cuenta]
    if not ctas:
        return {"filas": [], "aviso": "No hay cuentas contables detrás de este concepto (es un reparto o un ajuste calculado)."}
    lista = ",".join(f"'{c}'" for c in ctas)
    sql = f"""SELECT a.Id idasiento, i.IdAsientoItems iditem, a.NroAsiento nro, DATE_FORMAT(i.Fecha,'%Y-%m-%d') fecha, p.CodCuenta cta, p.Descripcion cuenta,
           COALESCE(NULLIF(TRIM(i.Concepto),''), a.Concepto) concepto, i.Debe debe, i.Haber haber, (i.ImporteM2DB - i.ImporteM2CR) usd_db, i.CotizacionM2 tc,
           COALESCE(NULLIF(i.Tipo_Cbte,''), a.Tipo_Cbte) tipo_cbte, COALESCE(NULLIF(i.Suc_Cbte,0), a.Suc_Cbte) suc_cbte, COALESCE(NULLIF(i.NroCbte,0), a.NroCbte) nro_cbte,
           COALESCE(NULLIF(i.IdProveedor,0), a.IdProveedor) idprov, pr.Descripcion proveedor, COALESCE(NULLIF(i.IdCliente,0), a.IdCliente) idcli, cl.Razon_Social cliente,
           a.IdTransaccion idtr, a.Aud_Usuario usuario, DATE_FORMAT(a.Aud_Fecha,'%Y-%m-%d %H:%i') cargado, i.IdCentro_Costo cc
        FROM asientos_items i JOIN asientos a ON a.Id = i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta = i.IdCuenta
        LEFT JOIN ejercicios e ON e.IdEjercicio = a.IdEjercicio AND e.NroResultado = a.NroAsiento
        LEFT JOIN proveedores pr ON pr.IdProveedor = COALESCE(NULLIF(i.IdProveedor,0), a.IdProveedor)
        LEFT JOIN clientes cl ON cl.IdCliente = COALESCE(NULLIF(i.IdCliente,0), a.IdCliente)
        WHERE p.CodCuenta IN ({lista}) AND i.Fecha >= '{desde}-01' AND i.Fecha < '{_fin_mes(hasta)}'
          AND a.IdStatus IN (2,4) AND a.Tipo <> '0' AND e.IdEjercicio IS NULL
        ORDER BY ABS(i.ImporteM2DB - i.ImporteM2CR) DESC LIMIT 1500"""
    with Sesion() as s:
        filas = s.filas(sql)
    for f in filas:
        f["usd"] = -float(f.pop("usd_db") or 0)          # signo de resultado: + ingreso, − gasto
        f["ars"] = -(float(f.get("debe") or 0) - float(f.get("haber") or 0))
        f["contraparte"] = f.get("proveedor") or f.get("cliente") or ""
        f["comprobante"] = (f"{f.get('tipo_cbte') or ''} {int(f.get('suc_cbte') or 0):04d}-{int(f.get('nro_cbte') or 0):08d}" if f.get("nro_cbte") else "")
    tot = sum(f["usd"] for f in filas)
    return N.limpio({"tipo": "asientos", "filas": filas, "total": tot, "cuentas": ctas, "n": len(filas), "limite": len(filas) >= 1500})


def facturas(entidad: str, rubro: str, desde: str, hasta: str) -> dict:
    from db import Sesion
    rub = {v: k for k, v in C.RUBROS.items()}.get(rubro)
    if rub is None:
        return {"filas": [], "aviso": "Rubro sin facturas."}
    sucs = ",".join(str(s) for s in C.PLAZAS[entidad])
    sql = f"""SELECT c.IdTransaccion idtr, DATE_FORMAT(c.Fecha,'%Y-%m-%d') fecha, c.TipoCbte tipo_cbte, c.Letra_Cbte letra, c.IdSucursal suc, c.NroCbte nro_cbte,
           c.IdCliente idcli, cl.Razon_Social cliente, c.IdVendedor vendedor, c.Condicion condicion, DATE_FORMAT(c.FecVenc,'%Y-%m-%d') vence,
           SUM(CASE WHEN c.IdMoneda=2 THEN i.Cantidad*i.ImporteUnitarioM2 ELSE IF(i.ImporteNeto<>0,i.ImporteNeto,i.Cantidad*i.ImporteUnitario)/NULLIF(i.CotizacionM2,0) END) usd,
           SUM(i.Cantidad*CASE WHEN c.IdMoneda=2 THEN i.Costo ELSE i.Costo/NULLIF(i.CotizacionM2,0) END) costo, COUNT(*) renglones
        FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion = i.IdTransaccion LEFT JOIN clientes cl ON cl.IdCliente = c.IdCliente
        WHERE c.TipoCbte IN ('FC','NC','LCV') AND c.IDStatus IN (2,4) AND i.Rubro = {int(rub)} AND c.IdSucursal IN ({sucs})
          AND i.Fecha >= '{desde}-01' AND i.Fecha < '{_fin_mes(hasta)}'
        GROUP BY 1,2,3,4,5,6,7,8,9,10,11 ORDER BY ABS(usd) DESC LIMIT 1500"""
    with Sesion() as s:
        filas = s.filas(sql)
    for f in filas:
        f["usd"] = float(f.get("usd") or 0); f["costo"] = float(f.get("costo") or 0)
        f["margen"] = f["usd"] - f["costo"]; f["margen_pct"] = f["margen"] / f["usd"] if f["usd"] else None
        f["comprobante"] = f"{f['tipo_cbte']} {f.get('letra') or ''} {int(f.get('suc') or 0):04d}-{int(f.get('nro_cbte') or 0):08d}"
        f["contraparte"] = f.get("cliente") or ""
    return N.limpio({"tipo": "facturas", "filas": filas, "total": sum(f["usd"] for f in filas), "n": len(filas), "limite": len(filas) >= 1500})


def presupuesto_linea(entidad, cuenta, rubro, desde, hasta, vid) -> dict:
    """En el presupuesto no hay operaciones: se muestra de dónde sale cada línea (fórmula y supuesto)."""
    o, v = _ppto(vid)
    sup = v["supuestos"]
    es = sup.get("estructura", {}).get(entidad, {})
    filas = []
    d = o["resultados"]
    d = d[(d.entidad == entidad) & (d.ym >= desde) & (d.ym <= hasta)]
    for l in es.get("lineas", []):
        if (cuenta and l["cuenta"] == cuenta) or (not cuenta and rubro and l["detalle"] == rubro):
            base = "% de la venta de la entidad" if l.get("base") == "ventas_entidad" else "% de la venta total"
            filas.append({"concepto": l["detalle"], "cuenta": l["cuenta"], "tipo": l["tipo"],
                          "formula": (f"{l['pct'] * 100:.3f} {base}".replace(".", ",") if l["tipo"] == "variable" else f"{l.get('anual', 0):,.0f} USD por año ÷ 12".replace(",", ".")),
                          "real_base": l.get("real_base"), "usd": float(d[d.cuenta == l["cuenta"]].usd.sum())})
    if (rubro or cuenta) in ("Sueldos y cargas",) or not filas:
        for x in es.get("dotacion", []):
            filas.append({"concepto": x["puesto"], "cuenta": "", "tipo": "dotación", "formula": f"{x['personas']} personas × {x['costo_mes']:,.0f} USD × 13 ÷ 12".replace(",", "."),
                          "real_base": None, "usd": float(d[d.detalle == x["puesto"]].usd.sum()), "fuente": x.get("fuente", "")})
    if rubro and entidad in sup.get("negocios", {}) and rubro in sup["negocios"][entidad]["rubros"]:
        rr = sup["negocios"][entidad]["rubros"][rubro]
        filas.append({"concepto": f"Venta de {rubro}", "tipo": "venta", "formula": f"{rr['venta']:,.0f} USD base × (1 + {rr['crecimiento'] * 100:.1f} %) × estacionalidad; margen {rr['margen'] * 100:.2f} %".replace(",", "X").replace(".", ",").replace("X", "."),
                      "usd": float(d[(d.detalle == rubro) & (d.linea == "Ventas")].usd.sum())})
    return N.limpio({"tipo": "presupuesto", "filas": filas, "total": sum(f["usd"] for f in filas), "n": len(filas)})


def operacion(tipo: str, ident: int) -> dict:
    from db import Sesion
    ident = int(ident)
    with Sesion() as s:
        if tipo == "factura":
            cab = s.filas(f"""SELECT c.IdTransaccion idtr, DATE_FORMAT(c.Fecha,'%Y-%m-%d') fecha, c.TipoCbte, c.Letra_Cbte, c.IdSucursal, c.NroCbte, c.IdCliente, cl.Razon_Social cliente,
                cl.Nro_CUIT cuit_cliente, c.IdVendedor, c.Condicion, c.IdCondVta, DATE_FORMAT(c.FecVenc,'%Y-%m-%d') vence, c.IdMoneda, c.CotizacionM2, c.ImporteNeto, c.ImporteTotal,
                c.ImporteTotalM2, c.Descripcion, c.Observaciones, c.Aud_Usuario usuario, DATE_FORMAT(c.Aud_Fecha,'%Y-%m-%d %H:%i') cargado
                FROM cbtes c LEFT JOIN clientes cl ON cl.IdCliente=c.IdCliente WHERE c.IdTransaccion={ident}""")
            items = s.filas(f"""SELECT i.NroRenglon renglon, i.IdArticulo articulo, i.Descripcion descripcion, i.Rubro rubro, i.Cantidad cantidad, i.ImporteUnitario precio_ars,
                i.ImporteUnitarioM2 precio_usd, i.Costo costo, i.ImporteNeto neto FROM cbtesitems i WHERE i.IdTransaccion={ident} ORDER BY 1""")
            asi = s.filas(f"""SELECT a.Id idasiento, a.NroAsiento nro, DATE_FORMAT(a.Fecha,'%Y-%m-%d') fecha, a.Concepto concepto FROM asientos a WHERE a.IdTransaccion={ident} LIMIT 5""")
            return N.limpio({"tipo": "factura", "cabecera": cab[0] if cab else {}, "renglones": items, "asientos": asi})
        cab = s.filas(f"""SELECT a.Id idasiento, a.NroAsiento nro, DATE_FORMAT(a.Fecha,'%Y-%m-%d') fecha, a.Concepto concepto, a.Tipo_Asiento tipo_asiento, a.Tipo tipo,
            a.IdStatus estado, a.Tipo_Cbte tipo_cbte, a.Suc_Cbte suc_cbte, a.Letra_Cbte letra, a.NroCbte nro_cbte, a.IdProveedor idprov, pr.Descripcion proveedor, pr.Nro_CUIT cuit_proveedor,
            a.IdCliente idcli, cl.Razon_Social cliente, a.IdTransaccion idtr, a.IdSucursal sucursal, a.CotizacionM2 tc, a.TotalDebitos debitos, a.TotalCreditos creditos,
            a.Aud_Usuario usuario, a.Aud_Usuario_M usuario_mod, DATE_FORMAT(a.Aud_Fecha,'%Y-%m-%d %H:%i') cargado, a.Es_Reversable reversable
            FROM asientos a LEFT JOIN proveedores pr ON pr.IdProveedor=a.IdProveedor LEFT JOIN clientes cl ON cl.IdCliente=a.IdCliente WHERE a.Id={ident}""")
        items = s.filas(f"""SELECT i.NroItem item, p.CodCuenta cta, p.Descripcion cuenta, i.Concepto concepto, i.Debe debe, i.Haber haber, i.ImporteM2DB usd_debe, i.ImporteM2CR usd_haber,
            i.IdCentro_Costo cc, COALESCE(NULLIF(i.IdProveedor,0),'') idprov, COALESCE(NULLIF(i.IdCliente,0),'') idcli
            FROM asientos_items i JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta WHERE i.IdAsiento={ident} ORDER BY i.NroItem""")
        origen = None
        c0 = cab[0] if cab else {}
        tr = int(c0.get("idtr") or 0)
        if tr:
            comp = s.filas(f"""SELECT c.idtransaccion idtr, c.TipoCbte tipo, c.Letra_Cbte letra, c.NroCbte nro, DATE_FORMAT(c.Fecha,'%Y-%m-%d') fecha, c.Descripcion descripcion,
                c.ImporteTotal total_ars, c.ImporteTotalM2 total_usd, c.IdMoneda moneda, c.CotizacionM2 tc, DATE_FORMAT(c.Fecha_Vto,'%Y-%m-%d') vence, pr.Descripcion proveedor, pr.Nro_CUIT cuit
                FROM compras c LEFT JOIN proveedores pr ON pr.IdProveedor=c.IdProveedor WHERE c.idtransaccion={tr}""")
            if comp:
                ren = s.filas(f"""SELECT NroRenglon renglon, Descripcion descripcion, Cantidad cantidad, Importe_Unitario precio_ars, Importe_UnitarioM2 precio_usd,
                    Importe_Neto neto_ars, Importe_NetoM2 neto_usd FROM comprasitems WHERE IdTransaccion={tr} ORDER BY 1""")
                origen = {"tipo": "compra", "cabecera": comp[0], "renglones": ren}
            else:
                fc = s.filas(f"""SELECT c.IdTransaccion idtr, c.TipoCbte tipo, c.Letra_Cbte letra, c.NroCbte nro, DATE_FORMAT(c.Fecha,'%Y-%m-%d') fecha, cl.Razon_Social cliente,
                    c.ImporteTotal total_ars, c.ImporteTotalM2 total_usd FROM cbtes c LEFT JOIN clientes cl ON cl.IdCliente=c.IdCliente WHERE c.IdTransaccion={tr}""")
                if fc:
                    origen = {"tipo": "factura", "cabecera": fc[0], "id": tr}
    return N.limpio({"tipo": "asiento", "cabecera": c0, "renglones": items, "origen": origen})


# ---------------------------------------------------------------- rutas
def _q(r, k, d=None):
    v = r.query_params.get(k)
    return v if v not in (None, "", "null", "undefined") else d


def _periodo(r):
    X = PS.real()
    ej = C.ejercicio(X["cerrado"])
    M = C.meses_ej(ej)
    return _q(r, "desde", M[0]), _q(r, "hasta", M[-1])


async def api_nivel(r):
    try:
        g = _q(r, "grupos", "estructura")
        grupos = ESTRUCTURA if g == "estructura" else [x for x in g.split("|") if x]
        desde, hasta = _periodo(r)
        return N.ok(await run_in_threadpool(nivel, grupos, _q(r, "fuente", "real"), _q(r, "version"), desde, hasta, _q(r, "gcc"), _q(r, "entidad"), _q(r, "por")))
    except Exception as e:
        return N.err(e)


async def api_operaciones(r):
    try:
        desde, hasta = _periodo(r)
        return N.ok(await run_in_threadpool(operaciones, _q(r, "entidad"), _q(r, "cuenta"), _q(r, "rubro"), desde, hasta, _q(r, "fuente", "real"), _q(r, "version")))
    except Exception as e:
        return N.err(e, 503)


async def api_operacion(r):
    try:
        return N.ok(await run_in_threadpool(operacion, _q(r, "tipo", "asiento"), int(_q(r, "id"))))
    except Exception as e:
        return N.err(e, 503)


def rutas():
    return [Route("/api/drill/nivel", api_nivel), Route("/api/drill/operaciones", api_operaciones), Route("/api/drill/operacion", api_operacion)]
