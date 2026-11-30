"""Seguimiento diario del presupuesto óptimo contra lo real (29/11/2026, pedido de JPR). Todo en USD.

«Que no nos sorprenda a fin de mes que no se cumplió la meta»: posición a un día cualquiera, línea por línea.

  META    la meta principal fijada en /api/metas (hoy la versión 7, presupuesto EJ27 optimizado), recalculada con el motor del
          presupuesto (`motor.calcular`) y la vara vigente del costo de capital (tabla única parametros_capital, por motor.oficial):
          venta y margen por unidad y rubro, bonificaciones, estructura por área y responsable, EBIT y EVA, mes por mes.
  REAL    el mayor de Clarion del mes hasta la fecha elegida, con LAS MISMAS consultas y la MISMA regla que la foto real del
          presupuesto (extraer.Q «ventas» y «resultados», agrupadas por día en lugar de por mes, y base.resultados): la venta de
          insumos por factura (costo de la factura) y el resto por cuenta contable. El costo kardex se conoce al cierre del mes: la
          «diferencia de costo contable» va en su propia línea para que el total cierre con el mayor.
  ESTACIONALIDAD  la meta del mes se lleva a la fecha con la curva medida en el mismo mes de los dos años anteriores (parte
          acumulada del mes según la fracción de días hábiles transcurridos), por grupo: venta de insumos, combustibles, granos,
          bonificaciones y gastos. No lineal.
  PROYECCIÓN DEL CIERRE  dos lecturas: «si el resto sale como el plan» = real a la fecha + meta que falta; «al ritmo de hoy» =
          real a la fecha ÷ parte del mes transcurrida (sólo con más del 15 % del mes medido). El semáforo usa la segunda.
  EVA     el capital del mes se mide al cierre; durante el mes el EVA real se lee como EVA de la meta + diferencia de EBIT × (1 − t).
  FOTO    cada día se guarda la posición (proyección del cierre por línea) para ver cómo evolucionó dentro del mes.
"""
from __future__ import annotations

import calendar
import datetime as dt
import json
import threading
import time

import numpy as np
import pandas as pd

import nucleo as N

_lock = threading.Lock()
_cache: dict = {}
T = 0.35
TOL_VERDE, TOL_AMBAR = 0.03, 0.08

ESQUEMA = """
CREATE TABLE IF NOT EXISTS seguimiento_fotos(fecha TEXT, mes TEXT, creado TEXT, usuario TEXT, datos TEXT, PRIMARY KEY(fecha, mes));
CREATE TABLE IF NOT EXISTS seguimiento_curvas(mes TEXT PRIMARY KEY, creado TEXT, datos TEXT);
"""

# líneas de seguimiento: id, nombre, grupo de estacionalidad, filtro, sentido (+1 más es mejor; −1 menos gasto es mejor), medida, responsable
UNIDAD_PLAZA = "plaza"


def _con():
    c = N.sqlite("presupuesto_vivo")
    c.executescript(ESQUEMA)
    return c


def _ent_tipo(e: str) -> str:
    import config as C
    if e in ("Combustibles", "Granos"):
        return e
    if C.TIPO.get(e) == "plaza":
        return UNIDAD_PLAZA
    if e == "Diferencia de costo contable":
        return "ajuste"
    return "area"


def lineas_def() -> list[dict]:
    import config as C
    L = []
    for rub, med in (("Fitosanitarios", "precio por plazo y pedido mínimo; mezcla de productos"), ("Fertilizantes", "precio por plazo; campaña de fertilización"),
                     ("Semillas", "precio por plazo; recuperar los clientes que dejaron el maíz"), ("Varios", "pedido mínimo")):
        L.append({"id": f"v_{rub[:4].lower()}", "nombre": f"Venta de insumos · {rub}", "bloque": "Venta", "grupo": "ventas_insumos", "sentido": 1,
                  "f": {"linea": ["Ventas"], "tipo": [UNIDAD_PLAZA], "detalle": [rub]},
                  "medida": med, "responsable": "Director de Marketing, Logística y Comercialización"})
    L.append({"id": "v_comb", "nombre": "Venta de combustibles", "bloque": "Venta", "grupo": "ventas_comb", "sentido": 1,
              "f": {"linea": ["Ventas"], "tipo": ["Combustibles"]}, "medida": "volumen por cliente agro; precio en surtidor",
              "responsable": "Director de Marketing, Logística y Comercialización"})
    L.append({"id": "v_gran", "nombre": "Venta de granos", "bloque": "Venta", "grupo": "ventas_granos", "sentido": 1,
              "f": {"linea": ["Ventas"], "tipo": ["Granos"]}, "medida": "cuota de la cosecha de los clientes; cargo fijo por liquidación",
              "responsable": "Director de Compras y Granos"})
    L.append({"id": "m_ins", "nombre": "Margen bruto de insumos", "bloque": "Margen", "grupo": "ventas_insumos", "sentido": 1,
              "f": {"linea": ["Ventas", "Costo de ventas"], "tipo": [UNIDAD_PLAZA]}, "medida": "precio por plazo, piso de precio, productos bajo margen mínimo",
              "responsable": "Director de Marketing, Logística y Comercialización"})
    L.append({"id": "m_comb", "nombre": "Margen bruto de combustibles", "bloque": "Margen", "grupo": "ventas_comb", "sentido": 1,
              "f": {"linea": ["Ventas", "Costo de ventas"], "tipo": ["Combustibles"]}, "medida": "precio y compra a la petrolera",
              "responsable": "Director de Marketing, Logística y Comercialización"})
    L.append({"id": "m_gran", "nombre": "Margen bruto de granos", "bloque": "Margen", "grupo": "ventas_granos", "sentido": 1,
              "f": {"linea": ["Ventas", "Costo de ventas"], "tipo": ["Granos"]}, "medida": "cargo fijo por liquidación; no tomar posición sin cobertura",
              "responsable": "Director de Compras y Granos"})
    L.append({"id": "m_aju", "nombre": "Diferencia de costo contable (factura → contabilidad)", "bloque": "Informativo", "grupo": "gastos", "sentido": 1,
              "f": {"tipo": ["ajuste"]}, "medida": "notas de crédito sin artículo y costo asignado tarde: revisar en el cierre",
              "responsable": "Gerente de Administración y Finanzas"})
    L.append({"id": "bonif", "nombre": "Bonificaciones y recuperos", "bloque": "Margen", "grupo": "bonif", "sentido": 1,
              "f": {"linea": ["Bonificaciones y recuperos"]}, "medida": "cumplir las metas de los planes de los proveedores; pagar Corteva en término",
              "responsable": "Director de Compras y Granos"})
    L.append({"id": "g_plz", "nombre": "Estructura de las plazas", "bloque": "Estructura", "grupo": "gastos", "sentido": 1,
              "f": {"linea": ["Gastos"], "tipo": [UNIDAD_PLAZA], "sin_capa": ["AM", "RF", "IG"]}, "medida": "formato de tres plazas; estructura flexible",
              "responsable": "Director de Marketing, Logística y Comercialización"})
    for e, resp in (("Combustibles", "Director de Marketing, Logística y Comercialización"), ("Granos", "Director de Compras y Granos")):
        L.append({"id": f"g_{e[:4].lower()}", "nombre": f"Estructura de {e.lower()}", "bloque": "Estructura", "grupo": "gastos", "sentido": 1,
                  "f": {"linea": ["Gastos"], "tipo": [e], "sin_capa": ["AM", "RF", "IG"]}, "medida": "gasto por unidad vendida", "responsable": resp})
    L.append({"id": "g_area", "nombre": "Estructura de las áreas centrales", "bloque": "Estructura", "grupo": "gastos", "sentido": 1,
              "f": {"linea": ["Gastos"], "tipo": ["area"], "sin_capa": ["AM", "RF", "IG"]}, "medida": "recorte por costeo por actividad; automatización administrativa",
              "responsable": "Director de Administración y Finanzas"})
    return L


def _filtrar(df: pd.DataFrame, f: dict) -> pd.DataFrame:
    x = df
    if f.get("linea"):
        x = x[x.linea.isin(f["linea"])]
    if f.get("tipo"):
        x = x[x.tipo.isin(f["tipo"])]
    if f.get("detalle"):
        x = x[x.detalle.isin(f["detalle"])]
    if f.get("sin_capa"):
        x = x[~x.capa.isin(f["sin_capa"])]
    return x


def _ebit(df: pd.DataFrame) -> float:
    return float(df[~df.linea.isin(["Resultados financieros", "Impuesto a las ganancias"])].usd.sum())


# ------------------------------------------------------------------ meta
def meta(mid: int | None = None) -> dict:
    """La meta principal recalculada con el motor y la vara vigente: renglones mensuales, EBIT y EVA por mes."""
    import motor
    import ppto_servicio as P
    from metas import listar
    ms = listar() if callable(listar) else []
    m = next((x for x in ms if (mid and x["id"] == mid) or (not mid and x.get("principal"))), None) or (ms[0] if ms else None)
    if not m:
        raise RuntimeError("No hay una meta fijada en /api/metas.")
    v = P._version(int(m["version"]))
    clave = ("meta", m["id"], v["modificado"], json.dumps(motor.oficial(), sort_keys=True))
    with _lock:
        if clave in _cache:
            return _cache[clave]
    o = motor.calcular(v["supuestos"])
    df = o["resultados"].copy()
    df["tipo"] = [_ent_tipo(e) for e in df.entidad]
    out = {"meta": m, "version": {"id": v["id"], "nombre": v["nombre"]}, "df": df, "meses": o["meses"],
           "eva": dict(zip(o["meses"], map(float, o["eva"]))), "ebit": dict(zip(o["meses"], map(float, o["ebit"]))),
           "oficial": motor.oficial(), "palancas": {k: x for k, x in (v["supuestos"].get("palancas") or {}).items() if x and x.get("intensidad")}}
    with _lock:
        _cache[clave] = out
    return out


# ------------------------------------------------------------------ real diario (mismas consultas que la foto del presupuesto)
def _sql_dia(q: str) -> str:
    return q.replace("DATE_FORMAT(i.Fecha,'%Y-%m') ym", "DATE_FORMAT(i.Fecha,'%Y-%m-%d') ym")


def real_dias(desde: str, hasta: str, ttl: int = 600) -> pd.DataFrame:
    """Renglones reales por día (formato de base.resultados: ym = día), de Clarion, para [desde, hasta]."""
    clave = ("real", desde, hasta)
    with _lock:
        c = _cache.get(clave)
        if c and time.time() - c[0] < ttl:
            return c[1]
    import base
    import db
    import extraer
    qv = _sql_dia(extraer.Q["ventas"]).replace(f"i.Fecha>='{extraer.DESDE}'", f"i.Fecha>='{desde}' AND i.Fecha<='{hasta}'")
    qr = _sql_dia(extraer.Q["resultados"]).replace(f"i.Fecha>='{extraer.DESDE}'", f"i.Fecha>='{desde}' AND i.Fecha<='{hasta}'")
    with db.Sesion() as s:
        V = pd.DataFrame(s.filas(qv)); A = pd.DataFrame(s.filas(qr))
    for col in ("usd", "costo"):
        if col in V:
            V[col] = V[col].astype(float).fillna(0.0)
    if len(A):
        A["usd"] = A["usd"].astype(float).fillna(0.0)
    if not len(V):
        V = pd.DataFrame(columns=["suc", "ym", "cond", "rub", "usd", "costo", "cli", "fac"])
    if not len(A):
        A = pd.DataFrame(columns=["cta", "des", "tg", "ym", "ars", "usd"])
    V["rub"] = V["rub"].astype(int) if len(V) else V["rub"]
    df = base.resultados({"ventas": V, "resultados": A})
    df = _ajuste_por_dia(df, V, A)
    df["tipo"] = [_ent_tipo(e) for e in df.entidad]
    with _lock:
        _cache[clave] = (time.time(), df)
    return df


def _ajuste_por_dia(df: pd.DataFrame, V: pd.DataFrame, A: pd.DataFrame) -> pd.DataFrame:
    """base.resultados arma la «diferencia de costo contable» sólo en los períodos que tienen facturas o venta contable: por día pierde
    los asientos de costo de los días sin ventas (el costo kardex se asienta a fin de mes). Se rehace con la misma regla en todos los días,
    así el mes suma exactamente lo mismo que la foto mensual del presupuesto."""
    import base
    import config as C
    cont_v, cont_c = {}, {}
    for r in A.itertuples(index=False):
        cta = str(r.cta); x = -float(r.usd or 0); cat = base.categoria(cta)
        if cat in ("RF", "IG") or cta.startswith(("4.1.01.01.005", "5.1.09", "4.1.02", "5.1.02", "4.1.06.01")):
            continue
        if cat in ("V", "CV") or cta.startswith(("5.1.01.12", "5.1.01.14")):
            d = cont_v if cat == "V" else cont_c
            d[r.ym] = d.get(r.ym, 0.0) + x
    W = V.copy()
    if len(W):
        W["ent"] = W.suc.map(C.S2P)
        W = W[W.ent.notna() & W.rub.isin([1, 2, 3, 4])]
    fv = W.groupby("ym").usd.sum().to_dict() if len(W) else {}
    fc = W.groupby("ym").costo.sum().to_dict() if len(W) else {}
    filas = []
    for d in sorted(set(cont_v) | set(cont_c) | set(fv)):
        filas.append((d, "Diferencia de costo contable", "Ventas", "Ajuste contable", "", "", cont_v.get(d, 0.0) - fv.get(d, 0.0)))
        filas.append((d, "Diferencia de costo contable", "Costo de ventas", "Ajuste contable", "", "", cont_c.get(d, 0.0) + fc.get(d, 0.0)))
    nuevo = pd.DataFrame(filas, columns=["ym", "entidad", "linea", "detalle", "cuenta", "capa", "usd"])
    return pd.concat([df[df.entidad != "Diferencia de costo contable"], nuevo], ignore_index=True)


# ------------------------------------------------------------------ estacionalidad diaria medida
GRUPOS = ("ventas_insumos", "ventas_comb", "ventas_granos", "bonif", "gastos")


def _habiles(y: int, m: int) -> list[str]:
    n = calendar.monthrange(y, m)[1]
    return [dt.date(y, m, d).isoformat() for d in range(1, n + 1) if dt.date(y, m, d).weekday() < 5]


def _grupo_df(df: pd.DataFrame, g: str) -> pd.DataFrame:
    if g == "ventas_insumos":
        return df[(df.linea == "Ventas") & (df.tipo == UNIDAD_PLAZA)]
    if g == "ventas_comb":
        return df[(df.linea == "Ventas") & (df.tipo == "Combustibles")]
    if g == "ventas_granos":
        return df[(df.linea == "Ventas") & (df.tipo == "Granos")]
    if g == "bonif":
        return df[df.linea == "Bonificaciones y recuperos"]
    return df[(df.linea == "Gastos") & ~df.capa.isin(["AM", "RF", "IG"])]


def curva(mes: str) -> dict:
    """Parte acumulada del mes por fracción de días hábiles (0..1 en 21 puntos), medida en el mismo mes de los dos años anteriores."""
    with _con() as c:
        r = c.execute("SELECT datos FROM seguimiento_curvas WHERE mes=?", (mes,)).fetchone()
    if r:
        return json.loads(r[0])
    y, m = map(int, mes.split("-"))
    xs = np.linspace(0, 1, 21)
    acum = {g: [] for g in GRUPOS}
    for k in (1, 2):
        yy = y - k
        d0, d1 = f"{yy}-{m:02d}-01", f"{yy}-{m:02d}-{calendar.monthrange(yy, m)[1]:02d}"
        try:
            df = real_dias(d0, d1, ttl=10 ** 9)
        except Exception:  # noqa: BLE001
            continue
        hab = _habiles(yy, m)
        pos = {d: (i + 1) / len(hab) for i, d in enumerate(hab)}
        for g in GRUPOS:
            x = _grupo_df(df, g).groupby("ym").usd.sum()
            tot = float(x.sum())
            if abs(tot) < 1:
                continue
            # cada día (también los no hábiles) cuenta en la fracción del último hábil anterior
            frac = []
            for d, v in x.items():
                p = max([pos[h] for h in hab if h <= d] or [0.0])
                frac.append((p, v / tot))
            ys = [sum(v for p, v in frac if p <= xx + 1e-9) for xx in xs]
            acum[g].append(ys)
    out = {"mes": mes, "xs": list(xs), "fuente": f"mismo mes de {y - 2} y {y - 1} (mayor y facturas de Clarion)", "grupos": {}}
    for g in GRUPOS:
        if acum[g]:
            ys = np.clip(np.mean(acum[g], axis=0), 0, 1.2)
            ys[-1] = 1.0
            out["grupos"][g] = list(map(float, ys))
        else:
            out["grupos"][g] = list(map(float, xs))           # sin historia: lineal (se dice en la pantalla)
            out.setdefault("lineal", []).append(g)
    with _con() as c:
        c.execute("INSERT OR REPLACE INTO seguimiento_curvas VALUES(?,?,?)", (mes, dt.datetime.now().isoformat(timespec="seconds"), json.dumps(out)))
    return out


def _parte(cur: dict, g: str, fecha: str) -> tuple[float, float]:
    """(parte del mes en la meta, fracción de días hábiles transcurridos) a la fecha."""
    y, m = int(fecha[:4]), int(fecha[5:7])
    hab = _habiles(y, m)
    f = len([h for h in hab if h <= fecha]) / len(hab) if hab else 1.0
    ys = cur["grupos"].get(g) or cur["xs"]
    return float(np.interp(f, cur["xs"], ys)), f


# ------------------------------------------------------------------ posición a una fecha
def posicion(fecha: str | None = None, mid: int | None = None, guardar: bool = False, usuario: str = "sistema") -> dict:
    fecha = fecha or (dt.date.today() - dt.timedelta(days=1)).isoformat()
    mes = fecha[:7]
    M = meta(mid)
    if mes not in M["meses"]:
        raise ValueError(f"La meta cubre {M['meses'][0]} a {M['meses'][-1]}.")
    d0 = f"{mes}-01"
    R = real_dias(d0, fecha)
    cur = curva(mes)
    dm = M["df"][M["df"].ym == mes]
    filas = []
    for L in lineas_def():
        mm = float(_filtrar(dm, L["f"]).usd.sum())
        rr = _filtrar(R, L["f"])
        ra = float(rr.usd.sum())
        nota = None
        # margen de combustibles y granos: el costo sale de las cuentas y se registra con el cierre; si todavía no está, se estima
        if L["id"] in ("m_comb", "m_gran"):
            v_r = float(rr[rr.linea == "Ventas"].usd.sum()); c_r = float(rr[rr.linea == "Costo de ventas"].usd.sum())
            mv = float(_filtrar(dm, {**L["f"], "linea": ["Ventas"]}).usd.sum())
            mpct = mm / mv if abs(mv) > 1 else 0.0
            if abs(v_r) > 1 and abs(c_r) < 0.3 * abs(v_r * (1 - mpct)):
                ra = v_r * mpct
                nota = f"costo del mes todavía sin registrar ({c_r / 1e6:,.2f} M): margen estimado con el {mpct:.1%} de la meta".replace(",", "X").replace(".", ",").replace("X", ".")
        if L["id"] == "m_aju":
            nota = "informativa: se define al cierre con el costo kardex; no entra al EBIT ni al EVA del seguimiento"
        parte, frac = _parte(cur, L["grupo"], fecha)
        ma = mm * parte
        p_plan = ra + mm * (1 - parte)
        p_ritmo = ra / parte if parte > 0.15 else p_plan
        base_ref = abs(mm) if abs(mm) > 1 else max(abs(ma), 1.0)
        desv_f = (ra - ma) / max(abs(ma), 1.0) if abs(ma) > 1 else 0.0
        desv_c = (p_ritmo - mm) / base_ref
        sem = lambda d: "verde" if d * 1 >= -TOL_VERDE else ("ambar" if d >= -TOL_AMBAR else "rojo")      # noqa: E731
        # para gastos, la meta es negativa: más negativo = peor → (real − meta)/|meta| ya da negativo cuando se gasta de más
        ebit_like = L["bloque"] != "Venta"
        brecha_c = p_ritmo - mm
        filas.append({**{k: L[k] for k in ("id", "nombre", "bloque", "grupo", "medida", "responsable")},
                      "meta_mes": mm, "meta_a_fecha": ma, "real_a_fecha": ra, "parte_meta": parte, "frac_habiles": frac,
                      "cumplimiento": (ra / ma) if abs(ma) > 1 else None, "proy_plan": p_plan, "proy_ritmo": p_ritmo,
                      "brecha_a_fecha": ra - ma, "brecha_cierre": brecha_c, "desvio_fecha": desv_f, "desvio_cierre": desv_c,
                      "sem_fecha": sem(desv_f), "sem_cierre": sem(desv_c),
                      "eva_brecha_cierre": brecha_c * (1 - T) if (ebit_like and L["bloque"] != "Informativo") else None, "nota": nota,
                      "por_entidad": rr.groupby("entidad").usd.sum().round(2).to_dict(), "meta_por_entidad": _filtrar(dm, L["f"]).groupby("entidad").usd.sum().round(2).to_dict(),
                      "cuentas": rr[rr.cuenta != ""].groupby(["cuenta", "detalle"]).usd.sum().round(2).reset_index().sort_values("usd").head(40).to_dict("records")})
    # totales: EBIT y EVA (las líneas de margen y estructura + el resto: amortizaciones y lo no asignado, que sigue el plan)
    ebit_m = _ebit(dm)
    try:
        import ppto_servicio as PS
        cerrado = PS.real().get("cerrado") or ""
    except Exception:  # noqa: BLE001
        cerrado = ""
    fin_mes = f"{mes}-{calendar.monthrange(int(mes[:4]), int(mes[5:7]))[1]:02d}"
    mes_cerrado = mes <= cerrado and fecha >= fin_mes
    ebit_r = _ebit(R if mes_cerrado else R[R.tipo != "ajuste"])
    if mes_cerrado:
        for f in filas:
            if f["id"] == "m_aju":
                f["bloque"] = "Margen"
                f["nota"] = "mes cerrado: el costo contable del mes entra al EBIT, como en la foto mensual del presupuesto"
    lin_e = [f for f in filas if f["bloque"] not in ("Venta", "Informativo")]
    if mes_cerrado:
        lin_e = [f for f in lin_e if f["id"] != "m_aju"]          # va en el «resto» real: no tiene meta
    # el margen real estimado (costo sin registrar) reemplaza al registrado en el EBIT real
    for f in lin_e:
        if f.get("nota") and f["id"] in ("m_comb", "m_gran"):
            reg = float(_filtrar(R, next(L for L in lineas_def() if L["id"] == f["id"])["f"]).usd.sum())
            ebit_r += f["real_a_fecha"] - reg
    pg = _parte(cur, "gastos", fecha)[0]
    otros_m = ebit_m - sum(f["meta_mes"] for f in lin_e)
    otros_r = ebit_r - sum(f["real_a_fecha"] for f in lin_e)
    ebit_ma = sum(f["meta_a_fecha"] for f in lin_e) + otros_m * pg
    ebit_ra = ebit_r
    ebit_proy = sum(f["proy_ritmo"] for f in lin_e) + otros_r + otros_m * (1 - pg)
    ebit_plan = sum(f["proy_plan"] for f in lin_e) + otros_r + otros_m * (1 - pg)
    eva_m = M["eva"].get(mes, 0.0)
    eva_proy = eva_m + (ebit_proy - ebit_m) * (1 - T)
    rojas = [f for f in filas if f["sem_cierre"] == "rojo" and f["bloque"] not in ("Venta", "Informativo")]
    meses_rest = [m for m in M["meses"] if m > mes]
    ajustar = (eva_proy - eva_m) < -0.05e6 or len(rojas) >= 2
    eva_ej_meta = float(sum(M["eva"].values()))
    out = {"fecha": fecha, "mes": mes, "mes_cerrado": mes_cerrado, "meta": M["meta"], "version": M["version"], "moneda": "USD",
           "vara": {"wacc": M["oficial"]["w"], "wacc_cc": M["oficial"]["wcc"], "fuente": "tabla única de costo de capital (motor.oficial)"},
           "curva": {"fuente": cur.get("fuente"), "lineal": cur.get("lineal") or [], "frac_habiles": filas[0]["frac_habiles"]},
           "lineas": filas,
           "totales": {"ebit_meta_mes": ebit_m, "ebit_real_a_fecha": ebit_ra, "ebit_meta_a_fecha": ebit_ma, "ebit_proy_cierre": ebit_proy, "ebit_proy_plan": ebit_plan,
                       "resto_meta_mes": otros_m, "resto_real_a_fecha": otros_r,
                       "eva_meta_mes": eva_m, "eva_proy_cierre": eva_proy, "eva_brecha_mes": eva_proy - eva_m,
                       "eva_meta_ejercicio": eva_ej_meta, "meses_que_faltan": len(meses_rest),
                       "eva_ejercicio_si_se_repite": eva_ej_meta + (eva_proy - eva_m) * (1 + len(meses_rest)),
                       "eva_ejercicio_con_este_mes": eva_ej_meta + (eva_proy - eva_m),
                       "ventas_meta_mes": sum(f["meta_mes"] for f in filas if f["bloque"] == "Venta"),
                       "ventas_real_a_fecha": sum(f["real_a_fecha"] for f in filas if f["bloque"] == "Venta"),
                       "ventas_meta_a_fecha": sum(f["meta_a_fecha"] for f in filas if f["bloque"] == "Venta"),
                       "ventas_proy_cierre": sum(f["proy_ritmo"] for f in filas if f["bloque"] == "Venta")},
           "decision": {"ajustar": ajustar,
                        "texto": (("Ajustar: " if (eva_proy - eva_m) < -0.05e6 else
                                   f"El mes cierra cerca de la meta (EVA {(eva_proy - eva_m) / 1e6:+.2f} M) porque compensan ".replace(".", ",")
                                   + ", ".join(f["nombre"].lower() for f in sorted([x for x in filas if x["bloque"] not in ("Venta", "Informativo") and x["brecha_cierre"] > 0], key=lambda x: -x["brecha_cierre"])[:3])
                                   + "; pero hay líneas en rojo que hay que corregir: ")
                                  + "; ".join(f"{f['nombre']} ({fs_mil(f['brecha_cierre'])}: {f['medida']}; {f['responsable']})" for f in sorted(rojas, key=lambda f: f['brecha_cierre'])[:4])
                                  if ajustar else "Ratificar el rumbo: la proyección del cierre del mes está dentro de la meta o la brecha es chica."),
                        "regla": f"Se ajusta si la proyección del EVA del mes queda más de 0,05 M debajo de la meta o hay dos o más líneas de margen o estructura en rojo (tolerancia: verde ±{TOL_VERDE:.0%}, ámbar hasta −{TOL_AMBAR:.0%})."},
           "metodo": __doc__.strip()}
    out = N.limpio(out)
    if guardar:
        foto(out, usuario)
    return out


def fs_mil(v: float) -> str:
    return (f"{v / 1e6:+.2f} M" if abs(v) >= 5000 else f"{v / 1e3:+.1f} mil").replace(".", ",")


def foto(pos: dict, usuario: str = "sistema"):
    resumen = {"fecha": pos["fecha"], "totales": pos["totales"],
               "lineas": {f["id"]: {k: f[k] for k in ("real_a_fecha", "meta_a_fecha", "proy_ritmo", "proy_plan", "meta_mes", "sem_cierre")} for f in pos["lineas"]}}
    with _con() as c:
        c.execute("INSERT OR REPLACE INTO seguimiento_fotos VALUES(?,?,?,?,?)",
                  (pos["fecha"], pos["mes"], dt.datetime.now().isoformat(timespec="seconds"), usuario, json.dumps(N.limpio(resumen))))


def historia(mes: str) -> list[dict]:
    with _con() as c:
        filas = c.execute("SELECT fecha, creado, usuario, datos FROM seguimiento_fotos WHERE mes=? ORDER BY fecha", (mes,)).fetchall()
    return [{"fecha": f, "creado": cr, "usuario": u, **json.loads(d)} for f, cr, u, d in filas]


def reconstruir_historia(mes: str, usuario: str = "reconstrucción") -> int:
    """Rehace la foto de cada día hábil del mes con lo que hoy dice el mayor (para arrancar la historia)."""
    y, m = map(int, mes.split("-"))
    hoy = dt.date.today()
    n = 0
    for d in _habiles(y, m):
        if dt.date.fromisoformat(d) >= hoy:
            break
        try:
            posicion(d, guardar=True, usuario=usuario); n += 1
        except Exception:  # noqa: BLE001
            pass
    return n


def acumulado(fecha: str) -> dict:
    """Meta acumulada (con la curva) contra real acumulado por día del mes, para las líneas grandes."""
    mes = fecha[:7]
    M = meta(); R = real_dias(f"{mes}-01", fecha); cur = curva(mes)
    y, m = int(mes[:4]), int(mes[5:7])
    dias = [dt.date(y, m, d).isoformat() for d in range(1, calendar.monthrange(y, m)[1] + 1)]
    dm = M["df"][M["df"].ym == mes]
    out = {}
    for g, nom in (("ventas_insumos", "Venta de insumos"), ("ventas_comb", "Venta de combustibles"), ("ventas_granos", "Venta de granos"), ("gastos", "Estructura")):
        mm = float(_grupo_df(dm, g).usd.sum())
        rd = _grupo_df(R, g).groupby("ym").usd.sum()
        meta_ac = [mm * _parte(cur, g, d)[0] for d in dias]
        real_ac, acc = [], 0.0
        for d in dias:
            acc += float(rd.get(d, 0.0))
            real_ac.append(acc if d <= fecha else None)
        out[g] = {"nombre": nom, "meta_mes": mm, "meta_acum": meta_ac, "real_acum": real_ac}
    return N.limpio({"mes": mes, "fecha": fecha, "dias": dias, "series": out})


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    async def api_pos(r):
        q = r.query_params
        try:
            d = await run_in_threadpool(posicion, q.get("fecha") or None, int(q["meta"]) if q.get("meta") else None, q.get("guardar") == "1", N.usuario(r))
            d["historia"] = await run_in_threadpool(historia, d["mes"])
            d["acumulado"] = await run_in_threadpool(acumulado, d["fecha"])
            return JSONResponse({"ok": True, **N.limpio(d)})
        except ValueError as e:
            return JSONResponse({"error": str(e)}, status_code=400)
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    async def api_reconstruir(r):
        if not N.edita(r):
            return N.solo_lectura()
        b = await r.json()
        try:
            n = await run_in_threadpool(reconstruir_historia, b.get("mes"), N.usuario(r))
            return JSONResponse({"ok": True, "fotos": n})
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    return [Route("/api/pentagono/seguimiento", api_pos), Route("/api/pentagono/seguimiento/reconstruir", api_reconstruir, methods=["POST"])]
