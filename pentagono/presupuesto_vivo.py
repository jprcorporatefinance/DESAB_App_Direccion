"""Presupuesto y cash flow vivos del Tablero de la Dirección (26/11/2026). Todo en USD.

No es un motor nuevo: reutiliza lo que ya existe y lo ata.
  · Presupuesto: el motor de la plataforma (`motor.calcular`, de la venta a los tres estados, la caja con caja mínima y la deuda
    que la sostiene, y el EVA con la medición oficial) sobre una versión guardada de `ppto_servicio` (por defecto la v5, la que
    se presentó y la que la Fase 6 tomó como presupuesto). Los impulsores se aplican sobre los meses sin real de la versión.
  · Real contra presupuesto y reestimación: `ppto_servicio.control_version` (lo real del ERP contra la versión, con la
    reestimación del año = real de los meses cerrados + presupuesto del resto × cumplimiento). Se congela una foto por semana.
  · Cash flow diario: la caja multiescala de Tesorería (`tesoreria/caja_multiescala`: real de Clarion hasta ayer + proyección
    causal hasta el 30/06). Un escenario mueve ese saldo con la diferencia de fondos netos (caja − deuda) que da el motor del
    presupuesto contra la versión sin cambios, repartida día por día dentro de cada mes.

Impulsores editables (todos se suman a la versión; 0 = la versión tal cual):
  ventas por unidad (%), margen bruto por unidad (puntos), días de cobro, de stock y de proveedores (días), estructura fija (%),
  dólar real contra los costos en pesos (%/año), tasa de la deuda bancaria (puntos) y WACC (puntos; sólo escenarios).

Ciclo automático (hilo propio, sin depender de variables de entorno; DESAB_VIVO_PROGRAMADOR=0 lo apaga):
  · todos los días hábiles a DESAB_CAJA_DIARIA_HORA (07:15): foto de Tesorería si no hay del día y caja multiescala;
  · los lunes a DESAB_PRESUPUESTO_SEMANAL_HORA (07:45): foto de lo real del presupuesto y reestimación congelada.
  Si dos instancias comparten los datos (8790 y 8796), la corrida del día o de la semana se reserva con una clave única: corre una.

Datos propios: SQLite «presupuesto_vivo» (escenarios, cambios guardados, corridas, reestimaciones semanales, parámetros).
"""
from __future__ import annotations

import copy
import datetime as dt
import hashlib
import json
import math
import os
import threading
import time
import traceback

import numpy as np

import nucleo as N

VERSION_DEFECTO = 5
HORA_CAJA = os.environ.get("DESAB_CAJA_DIARIA_HORA", "07:15")
HORA_SEMANA = os.environ.get("DESAB_PRESUPUESTO_SEMANAL_HORA", "07:45")
DIA_SEMANA = 0       # lunes

ESQUEMA = """
CREATE TABLE IF NOT EXISTS parametros(clave TEXT PRIMARY KEY, valor TEXT, modificado TEXT, usuario TEXT);
CREATE TABLE IF NOT EXISTS escenarios(id TEXT PRIMARY KEY, nombre TEXT, impulsores TEXT, modificado TEXT, usuario TEXT, nota TEXT);
CREATE TABLE IF NOT EXISTS cambios(id INTEGER PRIMARY KEY AUTOINCREMENT, creado TEXT, usuario TEXT, version_base INTEGER,
    version_nueva INTEGER, nombre TEXT, nota TEXT, impulsores TEXT, diferencias TEXT, resumen_antes TEXT, resumen_despues TEXT);
CREATE TABLE IF NOT EXISTS corridas(clave TEXT PRIMARY KEY, tipo TEXT, inicio TEXT, fin TEXT, usuario TEXT, estado TEXT, detalle TEXT);
CREATE TABLE IF NOT EXISTS reestimaciones(id INTEGER PRIMARY KEY AUTOINCREMENT, semana TEXT, creado TEXT, usuario TEXT, version INTEGER,
    datos TEXT);
"""

# ------------------------------------------------------------------ impulsores
# id: (nombre, grupo, unidad, pesimista, optimista, de dónde sale el rango, sólo escenarios)
#   unidad: '%' fracción del nivel; 'pp' puntos (fracción, 0,01 = 1 punto); 'd' días
SD_VENTAS = 0.146     # σ anual de la venta del motor (sup["sd_ventas"]): P10 / P90 = ∓1,2816 σ
P10 = round(1.2816 * SD_VENTAS, 3)
IMPULSORES = {
    "ventas_insumos": ("Ventas de insumos (plazas)", "Ventas", "%", -P10, P10,
                       f"P10 / P90 del motor: ∓1,28 × σ de la venta ({SD_VENTAS:.1%})".replace(".", ","), False),
    "ventas_combustibles": ("Ventas de combustibles", "Ventas", "%", -P10, P10, "P10 / P90 del motor (misma σ)", False),
    "ventas_granos": ("Ventas de granos", "Ventas", "%", -P10, P10, "P10 / P90 del motor (misma σ)", False),
    "margen_insumos": ("Margen bruto de insumos", "Márgenes", "pp", -0.01, 0.01, "±1 punto: rango de la sensibilidad de la v5 (28/10)", False),
    "margen_combustibles": ("Margen bruto de combustibles", "Márgenes", "pp", -0.01, 0.01, "±1 punto (mismo rango)", False),
    "margen_granos": ("Margen bruto de granos", "Márgenes", "pp", -0.005, 0.005, "±0,5 punto: el margen de granos es ~1/3 del de insumos", False),
    "dias_cobro": ("Días de cobro", "Capital de trabajo", "d", 10, -10, "±10 días: sensibilidad de la v5 (cobro +10 d)", False),
    "dias_stock": ("Días de stock", "Capital de trabajo", "d", 10, -10, "±10 días (palanca de stock de la v5: −5 a −10 d)", False),
    "dias_proveedores": ("Días de proveedores", "Capital de trabajo", "d", -10, 10,
                         "±10 días; pagar antes ahorra la tasa implícita del proveedor y pagar después la cuesta (motor)", False),
    "estructura": ("Estructura fija (sueldos y gastos fijos)", "Estructura", "%", 0.05, -0.05, "±5 % del fijo presupuestado", False),
    "dolar": ("Dólar real contra los costos en pesos", "Macro", "%", -0.10, 0.10,
              "±10 % en el año: un dólar más alto abarata en USD los sueldos y gastos en pesos", False),
    "tasa_deuda": ("Tasa de la deuda bancaria", "Tasas", "pp", 0.02, -0.02, "±2 puntos sobre la tasa de la versión", False),
    "wacc": ("WACC (costo de las fuentes con costo)", "Tasas", "pp", 0.009, -0.009, "±0,9 punto: banda del WACC del tablero de spread (23/11)", True),
}
UNIDADES = {"insumos": lambda e, n: n["tipo"] == "plaza", "combustibles": lambda e, n: e == "Combustibles", "granos": lambda e, n: e == "Granos"}

_lock_calc = threading.Lock()
_cache: dict = {}
_estado = {"caja": {"corriendo": False, "paso": None}, "presupuesto": {"corriendo": False, "paso": None}}


def _con():
    c = N.sqlite("presupuesto_vivo")
    c.executescript(ESQUEMA)
    return c


def _ahora() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def _param(clave: str, defecto=None):
    with _con() as c:
        r = c.execute("SELECT valor FROM parametros WHERE clave=?", (clave,)).fetchone()
    return json.loads(r[0]) if r else defecto


def _fijar_param(clave: str, valor, usuario: str):
    with _con() as c:
        c.execute("INSERT OR REPLACE INTO parametros VALUES(?,?,?,?)", (clave, json.dumps(valor), _ahora(), usuario))


def version_vigente() -> int:
    return int(_param("version_vigente", VERSION_DEFECTO))


def _P():
    import ppto_servicio as P
    return P


def _sup(vid: int) -> dict:
    v = _P()._version(int(vid))
    if not v:
        raise ValueError(f"No existe la versión {vid} del presupuesto.")
    return v


def _meses(sup: dict) -> list[str]:
    import config as C
    return C.meses_ej(sup["ej"])


def _kr(sup: dict) -> int:
    """Índice del último mes con real cargado en la versión (−1 si no tiene real)."""
    M = _meses(sup)
    h = (sup.get("real") or {}).get("hasta")
    return M.index(h) if h in M else -1


def desde_idx(sup: dict, hoy: dt.date | None = None) -> int:
    """Primer mes en que rigen los impulsores: el primer mes completo por delante (lo que ya pasó o está en curso lo cuenta la caja
    diaria con lo real de Clarion) y nunca un mes con real cargado en la versión."""
    M = _meses(sup)
    h = hoy or dt.date.today()
    prox = f"{h.year + (h.month == 12)}-{h.month % 12 + 1:02d}"
    i = next((k for k, m in enumerate(M) if m >= prox), len(M))
    return max(_kr(sup) + 1, i)


def desde_mes(sup: dict) -> str | None:
    M = _meses(sup)
    i = desde_idx(sup)
    return M[i] if i < len(M) else None


def _limpia(imp: dict | None) -> dict:
    out = {}
    for k, v in (imp or {}).items():
        if k in IMPULSORES and v not in (None, ""):
            x = float(v)
            if math.isfinite(x) and abs(x) > 1e-12:
                out[k] = x
    return out


def aplicar(sup: dict, imp: dict) -> dict:
    """Copia de los supuestos con los impulsores aplicados a los meses sin real de la versión."""
    s = copy.deepcopy(sup)
    imp = _limpia(imp)
    if not imp:
        return s
    n12 = 12
    i0 = desde_idx(s)
    fut = lambda i: i >= i0                                                   # noqa: E731
    for u, es_u in UNIDADES.items():
        dv, dm = imp.get(f"ventas_{u}", 0.0), imp.get(f"margen_{u}", 0.0)
        if not (dv or dm):
            continue
        for e, n in s["negocios"].items():
            if not es_u(e, n):
                continue
            est = n["estacionalidad"]
            for r in n["rubros"].values():
                # cada mes queda explícito: los anteriores a «desde» con su valor de la versión, los siguientes con el impulsor
                if dv:
                    vm = r.get("venta_mensual") or [None] * n12
                    base_v = [r["venta"] * (1 + r.get("crecimiento", 0)) * est[i] if vm[i] is None else vm[i] for i in range(n12)]
                    r["venta_mensual"] = [base_v[i] * (1 + dv) if fut(i) else (vm[i] if vm[i] is not None else base_v[i]) for i in range(n12)]
                if dm:
                    mm = r.get("margen_mensual") or [None] * n12
                    r["margen_mensual"] = [(r["margen"] if mm[i] is None else mm[i]) + (dm if fut(i) else 0.0) for i in range(n12)]
    if imp.get("dias_cobro"):
        d = imp["dias_cobro"]
        for n in s["negocios"].values():
            n["dias_cobro"] = [max(0.0, x + d) if fut(i) else x for i, x in enumerate(n["dias_cobro"])]
    ct = s["capital_trabajo"]
    if imp.get("dias_stock"):
        ct["dias_inventario"] = [max(0.0, x + imp["dias_stock"]) if fut(i) else x for i, x in enumerate(ct["dias_inventario"])]
    if imp.get("dias_proveedores"):
        # el perfil anterior queda como base: el motor cobra (o ahorra) la tasa implícita del proveedor por los días que se mueven
        ct.setdefault("dias_proveedores_base", list(ct["dias_proveedores"]))
        ct["dias_proveedores"] = [max(0.0, x + imp["dias_proveedores"]) if fut(i) else x for i, x in enumerate(ct["dias_proveedores"])]
    fe, fd = imp.get("estructura", 0.0), imp.get("dolar", 0.0)
    if fe or fd:
        # factor por mes sobre el gasto fijo: estructura (todo el fijo) × dólar (sólo lo que está en pesos: sueldos y capas GF/GO, como la
        # deriva del motor). El dólar sube parejo desde «desde» hasta junio: los costos en pesos medidos en USD llegan a ÷ (1 + x).
        resto = max(1, n12 - i0)
        g = [1.0 if not fut(i) else 1.0 / (1 + fd) ** ((i - i0 + 1) / resto) for i in range(n12)]
        deriva = [(1 + s.get("deriva_usd_pesos", 0.0)) ** (i / 12) for i in range(n12)]
        for es in s.get("estructura", {}).values():
            for d in es.get("dotacion", []):
                pm = d.get("personas_mensual") or [None] * n12
                d["personas_mensual"] = [(d["personas"] if pm[i] is None else pm[i]) * ((1 + fe) * g[i] if fut(i) else 1.0) for i in range(n12)]
            for ln in es.get("lineas", []):
                if ln.get("tipo") == "variable" or ln.get("capa") in ("AM", "CI", "OI"):
                    continue
                pesos = ln.get("capa") in ("GF", "GO")
                f_i = [((1 + fe) * (g[i] if pesos else 1.0)) if fut(i) else 1.0 for i in range(n12)]
                if all(abs(x - 1.0) < 1e-12 for x in f_i):
                    continue
                mm = ln.get("mensual") or [None] * n12
                base_l = [(ln.get("anual") or 0.0) / 12 * (deriva[i] if pesos else 1.0) if mm[i] is None else mm[i] for i in range(n12)]
                ln["mensual"] = [base_l[i] * f_i[i] if fut(i) else mm[i] for i in range(n12)]
    if imp.get("tasa_deuda"):
        s["finanzas"]["tasa_deuda"] = max(0.0, s["finanzas"]["tasa_deuda"] + imp["tasa_deuda"])
    return s


def niveles(sup: dict) -> dict:
    """Nivel de cada impulsor en la versión (para la araña, en % de cambio de la variable, y para mostrar qué se mueve)."""
    import motor
    kr = desde_idx(sup) - 1
    out = {}
    for u, es_u in UNIDADES.items():
        ven = mar = 0.0
        for e, n in sup["negocios"].items():
            if es_u(e, n):
                for r in n["rubros"].values():
                    v = r["venta"] * (1 + r.get("crecimiento", 0))
                    ven += v; mar += v * r["margen"]
        out[f"ventas_{u}"] = ven
        out[f"margen_{u}"] = mar / ven if ven else 0.0
    pond = [(np.mean([x for i, x in enumerate(n["dias_cobro"]) if i > kr] or n["dias_cobro"]),
             sum(r["venta"] for r in n["rubros"].values())) for n in sup["negocios"].values()]
    tv = sum(w for _, w in pond) or 1.0
    out["dias_cobro"] = sum(d * w for d, w in pond) / tv
    ct = sup["capital_trabajo"]
    out["dias_stock"] = float(np.mean([x for i, x in enumerate(ct["dias_inventario"]) if i > kr] or ct["dias_inventario"]))
    out["dias_proveedores"] = float(np.mean([x for i, x in enumerate(ct["dias_proveedores"]) if i > kr] or ct["dias_proveedores"]))
    fijo = 0.0
    for es in sup.get("estructura", {}).values():
        fijo += sum(d["personas"] * d["costo_mes"] * 13 for d in es.get("dotacion", []))
        fijo += sum(abs(ln.get("anual") or 0.0) for ln in es.get("lineas", []) if ln.get("tipo") != "variable" and ln.get("capa") not in ("AM", "CI", "OI"))
    out["estructura"] = fijo
    out["dolar"] = 1.0
    out["tasa_deuda"] = sup["finanzas"]["tasa_deuda"]
    out["wacc"] = motor.oficial()["wcc"]
    return out


def a_delta(k: str, pct: float, niv: dict) -> float:
    """Cambio porcentual del nivel de la variable → valor del impulsor."""
    u = IMPULSORES[k][2]
    return pct if u == "%" else pct * niv[k]


# ------------------------------------------------------------------ cálculo
def _cap0(sup: dict) -> float:
    import motor
    ap, PO = sup["apertura"], motor.oficial()
    cap_n = (ap["Créditos por ventas"] + ap["Bienes de cambio"] + ap["Otros créditos"] + ap["Bienes de uso netos"] + ap["Inversiones"]
             - ap["Deudas comerciales"] - ap["Deudas fiscales"] - ap["Otras deudas"])
    return cap_n + PO["phi"] * ap["Deudas comerciales"]


def correr(sup: dict, imp: dict | None = None, detalle: bool = False) -> dict:
    import motor
    imp = _limpia(imp)
    s = aplicar(sup, imp)
    o = motor.calcular(s, detalle=detalle)
    eva = np.array(o["eva"], float)
    if imp.get("wacc"):
        cap_prev = np.r_[_cap0(s), np.array(o["capital"], float)[:-1]]
        eva = eva - imp["wacc"] / 12 * cap_prev
    caja, deuda = np.array(o["caja"], float), np.array(o["deuda"], float)
    ebit, rn = np.array(o["ebit"], float), np.array(o["rn"], float)
    c_ebit, c_rn = np.zeros(len(ebit)), np.zeros(len(ebit))
    if imp.get("dias_proveedores") and not sup["capital_trabajo"].get("dias_proveedores_base"):
        # al fijar la base de proveedores, el motor compara días crudos contra el saldo que ya incluye el cierre de la brecha con el real:
        # aparece un costo de tasa implícita aunque no se mueva ningún día (≈ 12 mil USD/año en la v5). Se resta para medir sólo el impulsor.
        ref = copy.deepcopy(sup)
        ref["capital_trabajo"]["dias_proveedores_base"] = list(ref["capital_trabajo"]["dias_proveedores"])
        a, b = motor.calcular(sup, detalle=False), motor.calcular(ref, detalle=False)
        eva = eva - (np.array(b["eva"]) - np.array(a["eva"]))
        deuda = deuda - (np.array(b["deuda"]) - np.array(a["deuda"]))
        c_ebit, c_rn = np.array(b["ebit"]) - np.array(a["ebit"]), np.array(b["rn"]) - np.array(a["rn"])
        ebit, rn = ebit - c_ebit, rn - c_rn
    fin = s["finanzas"]
    r = {"meses": o["meses"], "eva": eva, "caja": caja, "deuda": deuda, "fondos": caja - deuda, "ebit": ebit,
         "rn": rn, "ventas": np.array(o["ventas"], float), "capital": np.array(o["capital"], float),
         "linea": float(fin.get("linea", 0.0)), "caja_minima": float(fin.get("caja_minima", 0.0))}
    if detalle:
        E = o["er"]
        r["er"] = {k: np.array(E[k].values, float) for k in ("Ventas", "Costo de ventas", "Margen bruto", "Bonificaciones y recuperos",
                                                           "Estructura total", "EBITDA", "EBIT", "Resultados financieros",
                                                           "Impuesto a las ganancias", "Resultado neto") if k in E}
        for k in ("Costo de ventas", "Margen bruto", "EBITDA", "EBIT"):
            r["er"][k] = r["er"][k] - c_ebit
        r["er"]["Resultado neto"] = r["er"]["Resultado neto"] - c_rn
        r["ventas"] = r["er"]["Ventas"]
        r["cobranzas"] = np.array(o["cobranzas"], float)
        r["pagos_proveedores"] = np.array(o["pagos_proveedores"], float)
        r["nopat"], r["cargo"] = np.array(o["nopat"], float), np.array(o["cargo"], float)
        r["balance"] = {k: np.array(o["balance"][k].values, float) for k in ("Créditos por ventas", "Bienes de cambio", "Deudas comerciales",
                                                                             "Deudas financieras", "Disponibilidades", "Patrimonio neto")}
    return r


def resumen(r: dict) -> dict:
    M = r["meses"]
    im = int(np.argmax(r["deuda"])); ifo = int(np.argmin(r["fondos"]))
    exc = np.maximum(r["deuda"] - r["linea"], 0.0) if r["linea"] else np.zeros(len(M))
    out = {"ventas": float(r["ventas"].sum()), "ebit": float(r["ebit"].sum()), "resultado_neto": float(r["rn"].sum()),
           "eva": float(r["eva"].sum()), "deuda_max": float(r["deuda"][im]), "mes_deuda_max": M[im],
           "fondos_min": float(r["fondos"][ifo]), "mes_fondos_min": M[ifo], "fondos_fin": float(r["fondos"][-1]),
           "exceso_linea_max": float(exc.max()), "meses_sobre_linea": [M[i] for i in range(len(M)) if exc[i] > 1.0],
           "capital_medio": float(r["capital"].mean())}
    if "er" in r:
        out["margen_bruto"] = float(r["er"]["Margen bruto"].sum())
        out["ebitda"] = float(r["er"]["EBITDA"].sum())
    return out


# ------------------------------------------------------------------ caja diaria (multiescala) + escenario
def _diaria_base() -> dict:
    from tesoreria import caja_multiescala_api as MA
    J = MA._json()
    import tesoreria.caja_multiescala as M
    D = M.agregar(J, "dia", None, None)
    dias = [p["clave"] for p in D["periodos"]]
    saldo = [s["saldo_final"] for s in D["saldos"]]
    return {"dias": dias, "saldo": saldo, "ultimo_real": D.get("ultimo_real"), "foto": D.get("foto"), "generado": J.get("generado"),
            "caja_minima": (D["saldos"][0].get("caja_minima") if D["saldos"] else None)}


def _delta_diaria(dias: list[str], meses: list[str], d_mes: np.ndarray, ultimo_real: str | None) -> np.ndarray:
    """Diferencia de fondos netos del escenario (fin de cada mes) llevada a cada día: lineal dentro del mes, cero en los días con real."""
    ini = dt.date.fromisoformat(meses[0] + "-01")
    puntos_x = [ini.toordinal()]
    puntos_y = [0.0]
    for i, m in enumerate(meses):
        y, mm = map(int, m.split("-"))
        fin = (dt.date(y + (mm == 12), mm % 12 + 1, 1) - dt.timedelta(days=1))
        puntos_x.append(fin.toordinal()); puntos_y.append(float(d_mes[i]))
    xs = np.array([dt.date.fromisoformat(d).toordinal() for d in dias], float)
    delta = np.interp(xs, puntos_x, puntos_y)
    if ultimo_real:
        u = dt.date.fromisoformat(ultimo_real).toordinal()
        base_u = float(np.interp(u, puntos_x, puntos_y))
        delta = np.where(xs <= u, 0.0, delta - base_u)
    return delta


def metricas_diarias(dias: list[str], saldo: np.ndarray, ultimo_real: str | None, caja_minima: float) -> dict:
    idx = [i for i, d in enumerate(dias) if not ultimo_real or d > ultimo_real]
    if not idx:
        return {}
    s = saldo[idx]
    j = int(np.argmin(s))
    return {"saldo_min": float(s[j]), "fecha_min": dias[idx[j]], "descubierto_max": float(max(0.0, -s[j])),
            "dias_descubierto": int((s < 0).sum()), "dias_bajo_minimo": int((s < caja_minima).sum()),
            "faltante_minimo_max": float(max(0.0, caja_minima - s[j])), "saldo_fin": float(s[-1]), "fecha_fin": dias[idx[-1]]}


# ------------------------------------------------------------------ escenarios
def _escenarios_defecto() -> dict:
    return {"base": {"nombre": "Base", "impulsores": {}, "nota": "La versión vigente tal cual."},
            "pesimista": {"nombre": "Pesimista", "impulsores": {k: v[3] for k, v in IMPULSORES.items()},
                          "nota": "Cada variable en su valor desfavorable a la vez (ver rango y fuente de cada una)."},
            "optimista": {"nombre": "Optimista", "impulsores": {k: v[4] for k, v in IMPULSORES.items()},
                          "nota": "Cada variable en su valor favorable a la vez."},
            "propio": {"nombre": "Propio", "impulsores": {}, "nota": "El escenario de la Dirección: cargalo y guardalo."}}


def escenarios_def() -> dict:
    E = _escenarios_defecto()
    with _con() as c:
        for i, n, imp, mod, u, nota in c.execute("SELECT id, nombre, impulsores, modificado, usuario, nota FROM escenarios"):
            if i in E and i != "base":
                E[i].update(nombre=n or E[i]["nombre"], impulsores=json.loads(imp or "{}"), modificado=mod, usuario=u, nota=nota or E[i]["nota"])
    return E


def guardar_escenario(eid: str, impulsores: dict, nombre: str | None, nota: str | None, usuario: str) -> dict:
    if eid not in ("pesimista", "optimista", "propio"):
        raise ValueError("Se pueden editar los escenarios pesimista, optimista y propio (el base es la versión).")
    imp = _limpia(impulsores)
    with _con() as c:
        c.execute("INSERT OR REPLACE INTO escenarios VALUES(?,?,?,?,?,?)", (eid, (nombre or "").strip() or None, json.dumps(imp), _ahora(), usuario,
                                                                          (nota or "").strip() or None))
    N.historial(usuario, "presupuesto_vivo", "escenario guardado", f"{eid}: {json.dumps(imp)}", eid)
    _cache.clear()
    return {"id": eid, "impulsores": imp}


def _firma(*a) -> str:
    return hashlib.sha1(json.dumps(a, sort_keys=True, default=str).encode()).hexdigest()


def _firma_datos(vid: int) -> str:
    """Cambia cuando cambia la versión o la caja multiescala (así el caché nunca muestra una caja vieja)."""
    import tesoreria.caja_multiescala as M
    v = _sup(vid)
    return _firma(vid, v.get("modificado"), M.SALIDA.stat().st_mtime if M.SALIDA.exists() else None)


def escenarios(vid: int | None = None) -> dict:
    vid = int(vid or version_vigente())
    E = escenarios_def()
    clave = ("esc", _firma_datos(vid), _firma(E))
    if clave in _cache:
        return _cache[clave]
    v = _sup(vid); sup = v["supuestos"]
    base = correr(sup, {}, detalle=True)
    try:
        D = _diaria_base()
    except Exception as e:  # noqa: BLE001
        D = {"error": f"{type(e).__name__}: {e}"}
    out = {"version": {"id": vid, "nombre": v["nombre"]}, "moneda": "USD", "meses": base["meses"], "escenarios": [], "desde": desde_mes(sup), "linea": base["linea"], "caja_minima": base["caja_minima"]}
    if "dias" in D:
        out["diaria"] = {k: D[k] for k in ("dias", "ultimo_real", "foto", "generado", "caja_minima")}
    else:
        out["diaria_error"] = D.get("error")
    for eid, e in E.items():
        r = correr(sup, e["impulsores"], detalle=True)
        fila = {"id": eid, "nombre": e["nombre"], "nota": e.get("nota"), "impulsores": e["impulsores"], "modificado": e.get("modificado"),
                "usuario": e.get("usuario"), "resumen": resumen(r), "eva_mes": r["eva"], "fondos_mes": r["fondos"], "deuda_mes": r["deuda"]}
        if "dias" in D:
            dd = _delta_diaria(D["dias"], r["meses"], r["fondos"] - base["fondos"], D["ultimo_real"])
            s = np.array(D["saldo"], float) + dd
            fila["saldo_dia"] = s
            fila["diaria"] = metricas_diarias(D["dias"], s, D["ultimo_real"], D.get("caja_minima") or r["caja_minima"])
        out["escenarios"].append(fila)
    out = N.limpio(out)
    _cache[clave] = out
    return out


def sensibilidad(vid: int | None = None) -> dict:
    """Tornado (cada variable sola de su valor pesimista al optimista) y araña (cada variable de −20 % a +20 % de su nivel), medidos en
    EVA, saldo mínimo diario, descubierto máximo y deuda máxima."""
    vid = int(vid or version_vigente())
    E = escenarios_def()
    clave = ("sen", _firma_datos(vid), _firma(E))
    if clave in _cache:
        return _cache[clave]
    v = _sup(vid); sup = v["supuestos"]
    niv = niveles(sup)
    base = correr(sup, {}, detalle=False)
    try:
        D = _diaria_base()
    except Exception:  # noqa: BLE001
        D = None
    cmin = (D or {}).get("caja_minima") or base["caja_minima"]

    def medir(imp):
        r = correr(sup, imp, detalle=False)
        m = {"eva": float(r["eva"].sum()), "deuda_max": float(r["deuda"].max()), "fondos_min": float(r["fondos"].min()),
             "resultado_neto": float(r["rn"].sum())}
        if D:
            s = np.array(D["saldo"], float) + _delta_diaria(D["dias"], r["meses"], r["fondos"] - base["fondos"], D["ultimo_real"])
            md = metricas_diarias(D["dias"], s, D["ultimo_real"], cmin)
            m.update(saldo_min=md.get("saldo_min"), descubierto_max=md.get("descubierto_max"), dias_bajo_minimo=md.get("dias_bajo_minimo"))
        return m

    m0 = medir({})
    pes, opt = E["pesimista"]["impulsores"], E["optimista"]["impulsores"]
    tornado = []
    for k, d in IMPULSORES.items():
        lo, hi = pes.get(k, d[3]), opt.get(k, d[4])
        a, b = medir({k: lo}), medir({k: hi})
        tornado.append({"id": k, "nombre": d[0], "grupo": d[1], "unidad": d[2], "pesimista": lo, "optimista": hi, "fuente": d[5],
                        "solo_escenarios": d[6], "en_pesimista": a, "en_optimista": b,
                        "rango_eva": abs(b["eva"] - a["eva"])})
    tornado.sort(key=lambda t: -t["rango_eva"])
    pasos = [-0.20, -0.10, -0.05, 0.0, 0.05, 0.10, 0.20]
    arana = []
    for k, d in IMPULSORES.items():
        pts = []
        for p in pasos:
            m = m0 if p == 0 else medir({k: a_delta(k, p, niv)})
            pts.append({"pct": p, "valor": a_delta(k, p, niv), **m})
        arana.append({"id": k, "nombre": d[0], "unidad": d[2], "nivel": niv[k], "puntos": pts})
    out = N.limpio({"version": {"id": vid, "nombre": v["nombre"]}, "moneda": "USD", "base": m0, "niveles": niv, "tornado": tornado,
                    "arana": arana, "pasos": pasos, "caja_minima": cmin, "desde": desde_mes(sup),
                    "diaria": {k: D[k] for k in ("ultimo_real", "foto", "generado")} if D else None,
                    "metodo": "Cada corrida es el motor del presupuesto completo (venta → tres estados → caja con caja mínima y deuda → EVA oficial). "
                              "El saldo diario es la caja multiescala más la diferencia de fondos netos del motor contra la versión."})
    _cache[clave] = out
    return out


# ------------------------------------------------------------------ simular y guardar versiones
def _serie(r: dict) -> dict:
    out = {k: r[k] for k in ("eva", "caja", "deuda", "fondos", "ebit", "rn", "ventas")}
    if "er" in r:
        out["er"] = r["er"]
        out["cobranzas"], out["pagos_proveedores"] = r["cobranzas"], r["pagos_proveedores"]
    return out


def atribucion(sup: dict, imp: dict, r0: dict, r1: dict) -> list[dict]:
    """Cuánto aporta cada impulsor al cambio del EVA y de los fondos (cada uno solo; el resto es interacción)."""
    imp = _limpia(imp)
    out = []
    for k, v in imp.items():
        r = correr(sup, {k: v}, detalle=False)
        out.append({"id": k, "nombre": IMPULSORES[k][0], "valor": v, "unidad": IMPULSORES[k][2],
                    "eva": float(r["eva"].sum() - r0["eva"].sum()), "fondos_fin": float(r["fondos"][-1] - r0["fondos"][-1]),
                    "deuda_max": float(r["deuda"].max() - r0["deuda"].max())})
    if len(out) > 1:
        out.append({"id": "interaccion", "nombre": "Interacción entre impulsores", "valor": None, "unidad": "",
                    "eva": float(r1["eva"].sum() - r0["eva"].sum()) - sum(x["eva"] for x in out),
                    "fondos_fin": float(r1["fondos"][-1] - r0["fondos"][-1]) - sum(x["fondos_fin"] for x in out),
                    "deuda_max": None})
    return out


def simular(vid: int | None, impulsores: dict) -> dict:
    vid = int(vid or version_vigente())
    v = _sup(vid); sup = v["supuestos"]
    imp = _limpia(impulsores)
    r0 = correr(sup, {}, detalle=True)
    r1 = correr(sup, imp, detalle=True) if imp else r0
    niv = niveles(sup)
    out = {"version": {"id": vid, "nombre": v["nombre"], "autor": v["autor"], "creado": v["creado"], "modificado": v["modificado"]},
           "moneda": "USD", "meses": r0["meses"], "real_hasta": (sup.get("real") or {}).get("hasta"), "desde": desde_mes(sup),
           "impulsores": imp, "niveles": niv, "antes": {"resumen": resumen(r0), "serie": _serie(r0)},
           "despues": {"resumen": resumen(r1), "serie": _serie(r1)}, "atribucion": atribucion(sup, imp, r0, r1) if imp else [],
           "linea": r0["linea"], "caja_minima": r0["caja_minima"]}
    try:
        D = _diaria_base()
        dd = _delta_diaria(D["dias"], r0["meses"], r1["fondos"] - r0["fondos"], D["ultimo_real"])
        s0 = np.array(D["saldo"], float)
        cm = D.get("caja_minima") or r0["caja_minima"]
        out["diaria"] = {"dias": D["dias"], "ultimo_real": D["ultimo_real"], "foto": D["foto"], "generado": D["generado"], "caja_minima": cm,
                         "saldo_antes": s0, "saldo_despues": s0 + dd, "antes": metricas_diarias(D["dias"], s0, D["ultimo_real"], cm),
                         "despues": metricas_diarias(D["dias"], s0 + dd, D["ultimo_real"], cm)}
    except Exception as e:  # noqa: BLE001
        out["diaria_error"] = f"{type(e).__name__}: {e}"
    return N.limpio(out)


def _txt_imp(k: str, x: float) -> str:
    u = IMPULSORES[k][2]
    if u == "%":
        return f"{x * 100:+.1f} %".replace(".", ",")
    if u == "pp":
        return f"{x * 100:+.2f} pp".replace(".", ",")
    return f"{x:+.0f} días"


def guardar_version(vid: int | None, impulsores: dict, nombre: str, nota: str, usuario: str) -> dict:
    vid = int(vid or version_vigente())
    imp = _limpia(impulsores)
    if not imp:
        raise ValueError("No hay cambios para guardar: mové al menos un impulsor.")
    solo_esc = [k for k in imp if IMPULSORES[k][6]]
    if solo_esc:
        raise ValueError("El WACC no se guarda en la versión: sale de la medición oficial. Usalo en escenarios y sensibilidad.")
    if not (nombre or "").strip():
        raise ValueError("Poné un nombre a la versión.")
    P = _P()
    v = _sup(vid); sup = v["supuestos"]
    niv = niveles(sup)
    r0, r1 = correr(sup, {}), correr(sup, imp)
    nuevo = aplicar(sup, imp)
    nuevo["nombre"] = nombre.strip()
    nuevo["creado"] = _ahora()
    nuevo["base"] = f"versión {vid} + impulsores del presupuesto vivo"
    nuevo.setdefault("historial_vivo", []).append({"fecha": _ahora(), "usuario": usuario, "desde_version": vid, "impulsores": imp, "nota": nota})
    nid = P._guardar(nuevo, usuario)
    dif = [{"id": k, "nombre": IMPULSORES[k][0], "valor": x, "texto": _txt_imp(k, x), "nivel_antes": niv[k],
            "nivel_despues": (niv[k] * (1 + x) if IMPULSORES[k][2] == "%" else niv[k] + x)} for k, x in imp.items()]
    ra, rd = resumen(r0), resumen(r1)
    with _con() as c:
        c.execute("INSERT INTO cambios(creado, usuario, version_base, version_nueva, nombre, nota, impulsores, diferencias, resumen_antes, resumen_despues) "
                  "VALUES(?,?,?,?,?,?,?,?,?,?)", (_ahora(), usuario, vid, nid, nombre.strip(), (nota or "").strip(), json.dumps(imp),
                                                  json.dumps(N.limpio(dif), ensure_ascii=False), json.dumps(N.limpio(ra)), json.dumps(N.limpio(rd))))
    detalle = "; ".join(f"{d['nombre']} {d['texto']}" for d in dif)
    P._hist(usuario, nid, "presupuesto vivo", f"desde v{vid}: {detalle}. EVA {ra['eva'] / 1e6:.2f} → {rd['eva'] / 1e6:.2f} M")
    N.historial(usuario, "presupuesto_vivo", "versión guardada", f"v{nid} desde v{vid}: {detalle}", nid)
    _fijar_param("version_vigente", nid, usuario)
    _cache.clear()
    return {"id": nid, "nombre": nombre.strip(), "diferencias": dif, "antes": ra, "despues": rd}


def fijar_vigente(vid: int, usuario: str) -> dict:
    v = _sup(vid)
    _fijar_param("version_vigente", int(vid), usuario)
    N.historial(usuario, "presupuesto_vivo", "versión vigente", f"v{vid} · {v['nombre']}", vid)
    _cache.clear()
    return {"id": int(vid), "nombre": v["nombre"]}


def cambios(limite: int = 100) -> list[dict]:
    with _con() as c:
        cur = c.execute("SELECT id, creado, usuario, version_base, version_nueva, nombre, nota, diferencias, resumen_antes, resumen_despues "
                        "FROM cambios ORDER BY id DESC LIMIT ?", (limite,))
        cols = [x[0] for x in cur.description]
        filas = [dict(zip(cols, f)) for f in cur.fetchall()]
    for f in filas:
        for k in ("diferencias", "resumen_antes", "resumen_despues"):
            f[k] = json.loads(f[k] or "null")
    # también lo que la gente cambió en las otras pantallas del presupuesto (editor mes a mes, versiones)
    try:
        with _P()._con() as c:
            otros = [{"fecha": a, "usuario": b, "version": v, "accion": d, "detalle": e} for a, b, v, d, e in
                     c.execute("SELECT fecha, usuario, version, accion, detalle FROM historial ORDER BY fecha DESC LIMIT 60").fetchall()]
    except Exception:  # noqa: BLE001
        otros = []
    return {"cambios": filas, "historial_presupuesto": otros}


def versiones() -> list[dict]:
    with _P()._con() as c:
        return [{"id": i, "nombre": n, "ej": e, "creado": cr, "autor": a, "estado": es, "modificado": m} for i, n, e, cr, a, es, m in
                c.execute("SELECT id, nombre, ej, creado, autor, estado, modificado FROM versiones ORDER BY id DESC").fetchall()]


# ------------------------------------------------------------------ real contra presupuesto (semanal)
def _semana(d: dt.date | None = None) -> str:
    y, w, _ = (d or dt.date.today()).isocalendar()
    return f"{y}-S{w:02d}"


def _df_col(dfj: dict, col: str) -> dict:
    """De un DataFrame serializado por N.df_json ({index, columns, data}) a {mes: valor} para una columna."""
    if not dfj or col not in dfj.get("columns", []):
        return {}
    j = dfj["columns"].index(col)
    return {str(i): row[j] for i, row in zip(dfj["index"], dfj["data"])}


def _economico(meses: list[str], r: dict) -> dict:
    """Real económico de cada mes cerrado desde la serie canónica del Pentágono (costo kardex, medición oficial; la misma de
    /api/pentagono/cifras) contra el presupuesto del motor. El EVA repetible es el comparable: la versión no tiene rentas de la macro."""
    from pentagono import cifras as CF
    pm = CF.por_mes()
    ppto = {m: {"ventas": float(r["er"]["Ventas"][i]) if "er" in r else float(r["ventas"][i]), "nopat": float(r["nopat"][i]),
                "eva": float(r["eva"][i])} for i, m in enumerate(meses)}
    real = {}
    for m in meses:
        x = (pm.get(m) or {}).get("mes")
        if x:
            real[m] = {k: (x.get(k) * 1e6 if x.get(k) is not None else None) for k in ("ventas", "nopat", "nopat_rep", "eva", "eva_rep", "cargo")}
    cer = [m for m in meses if m in real]
    resto = [m for m in meses if m not in real]
    suma = lambda d, ms, k: float(sum((d[m].get(k) or 0.0) for m in ms))          # noqa: E731
    return {"fuente": "Pentágono del Valor (pentagono/motor.py, serie.json), generada " + str(CF.serie().get("generado") or ""),
            "cerrados": cer, "resto": resto, "real": real, "ppto": ppto,
            "cerrados_real": {"ventas": suma(real, cer, "ventas"), "eva": suma(real, cer, "eva"), "eva_rep": suma(real, cer, "eva_rep"),
                              "nopat_rep": suma(real, cer, "nopat_rep")},
            "cerrados_ppto": {"ventas": suma(ppto, cer, "ventas"), "eva": suma(ppto, cer, "eva"), "nopat": suma(ppto, cer, "nopat")},
            "anio_ppto": {"ventas": suma(ppto, meses, "ventas"), "eva": suma(ppto, meses, "eva")},
            "anio_reestimado": {"ventas": suma(real, cer, "ventas") + suma(ppto, resto, "ventas"),
                                "eva_rep": suma(real, cer, "eva_rep") + suma(ppto, resto, "eva"),
                                "eva": suma(real, cer, "eva") + suma(ppto, resto, "eva")}}


def reestimar(usuario: str = "sistema", vid: int | None = None) -> dict:
    """Foto de real contra presupuesto con la reestimación del año, guardada con la semana."""
    vid = int(vid or version_vigente())
    P = _P()
    v = _sup(vid)
    r = correr(v["supuestos"], {}, detalle=True)
    eco = _economico(r["meses"], r)
    try:
        c = P.control_version(v)
        lineas = ("Ventas", "Margen bruto", "EBITDA", "EBIT", "Resultado neto")
        es = c["estimado"]
        contable = {"cerrados": c["cerrados"], "hasta": c["hasta"], "cerrado": c["cerrado"], "foto_real": c.get("generado"), "aviso": c.get("aviso"),
                    "mensual": {ln: {"ppto": _df_col(c["er"]["ppto"], ln), "real": _df_col(c["er"]["real"], ln)} for ln in lineas},
                    "eva": c["eva"], "reestimacion": {"cumplimiento": es.get("cumplimiento"), "er": es.get("er"), "ppto": es.get("ppto")}}
    except Exception as e:  # noqa: BLE001 — sin foto de lo real del ERP queda sólo el económico
        contable = {"error": f"{type(e).__name__}: {e}"}
    datos = {"version": {"id": vid, "nombre": v["nombre"]}, "meses": r["meses"], "economico": eco, "contable": contable,
             "nota": "Real económico = serie canónica del Pentágono (costo kardex, medición oficial de EVA). El EVA repetible es el comparable con "
                     "la versión, que no tiene rentas de la macro (tenencia, licuación, remedición). Reestimación del año = real de los meses "
                     "cerrados + presupuesto de los meses que faltan. El control contable de la plataforma (costo contable del ERP) queda como referencia."}
    datos = N.limpio(datos)
    with _con() as cn:
        cn.execute("INSERT INTO reestimaciones(semana, creado, usuario, version, datos) VALUES(?,?,?,?,?)",
                   (_semana(), _ahora(), usuario, vid, json.dumps(datos, ensure_ascii=False)))
    return datos


def control(vid: int | None = None) -> dict:
    vid = int(vid or version_vigente())

    def fila(s, cr, u, vv, d):
        e = (json.loads(d).get("economico") or {})
        return {"semana": s, "creado": cr, "usuario": u, "version": vv, "cerrados": e.get("cerrados"),
                "eva_rep_real": (e.get("cerrados_real") or {}).get("eva_rep"), "eva_ppto": (e.get("cerrados_ppto") or {}).get("eva"),
                "eva_rep_reest": (e.get("anio_reestimado") or {}).get("eva_rep"), "eva_anio_ppto": (e.get("anio_ppto") or {}).get("eva"),
                "ventas_reest": (e.get("anio_reestimado") or {}).get("ventas")}
    with _con() as c:
        r = c.execute("SELECT semana, creado, usuario, datos FROM reestimaciones WHERE version=? AND datos LIKE '%\"economico\"%' "
                      "ORDER BY id DESC LIMIT 1", (vid,)).fetchone()
        hist = [fila(*x) for x in c.execute("SELECT semana, creado, usuario, version, datos FROM reestimaciones WHERE datos LIKE '%\"economico\"%' "
                                            "ORDER BY id DESC LIMIT 26")]
    if r:
        d = json.loads(r[3])
        d.update(semana=r[0], congelada=r[1], congelada_por=r[2])
    else:
        d = reestimar("primera consulta", vid)
        d.update(semana=_semana(), congelada=_ahora(), congelada_por="primera consulta")
        with _con() as c:
            hist = [fila(*x) for x in c.execute("SELECT semana, creado, usuario, version, datos FROM reestimaciones WHERE datos LIKE '%\"economico\"%' "
                                                "ORDER BY id DESC LIMIT 26")]
    d["historia_semanas"] = hist
    return d


# ------------------------------------------------------------------ ciclo automático
def _reservar(clave: str, tipo: str, usuario: str) -> bool:
    """Toma la corrida del día / semana. Si ya la tomó otra instancia, no corre; salvo que haya quedado trabada (más de 2 horas
    «corriendo», p. ej. un proceso que se cerró) o haya terminado con error hace más de una hora (p. ej. sin VPN): ahí se reintenta."""
    try:
        with _con() as c:
            c.execute("INSERT INTO corridas(clave, tipo, inicio, usuario, estado) VALUES(?,?,?,?,?)", (clave, tipo, _ahora(), usuario, "corriendo"))
        return True
    except Exception:  # noqa: BLE001 — ya existe
        pass
    ahora = dt.datetime.now()
    trabada = (ahora - dt.timedelta(hours=2)).isoformat(timespec="seconds")
    fallida = (ahora - dt.timedelta(hours=1)).isoformat(timespec="seconds")
    with _con() as c:
        n = c.execute("UPDATE corridas SET inicio=?, fin=NULL, usuario=?, estado='corriendo', detalle=NULL WHERE clave=? AND "
                      "((estado='corriendo' AND inicio < ?) OR (estado='error' AND fin < ?))", (_ahora(), usuario, clave, trabada, fallida)).rowcount
    return n == 1


def _terminar(clave: str, estado: str, detalle: dict):
    with _con() as c:
        c.execute("UPDATE corridas SET fin=?, estado=?, detalle=? WHERE clave=?", (_ahora(), estado, json.dumps(N.limpio(detalle), ensure_ascii=False, default=str), clave))


def actualizar_caja(usuario: str = "sistema", clave: str | None = None) -> dict:
    """Foto de Tesorería del día (si falta) y caja multiescala desde Clarion."""
    clave = clave or f"caja-manual-{_ahora()}"
    if clave.startswith("caja-manual") and not _reservar(clave, "caja", usuario):
        raise RuntimeError("Ya hay una actualización con esa clave.")
    st = _estado["caja"]
    if st["corriendo"]:
        raise RuntimeError("Ya se está actualizando la caja.")
    st.update(corriendo=True, paso="foto de Tesorería")
    det = {}
    try:
        from tesoreria import servicio as S
        import tesoreria.caja_multiescala as M
        f = S.fecha_ultima_foto()
        hoy = dt.date.today().isoformat()
        if not f or f[0] != hoy:
            foto = S.actualizar(usuario)
            det["foto"] = foto.get("fecha"); det["avisos"] = (foto.get("avisos") or [])[:5]
        else:
            det["foto"] = f[0]; det["foto_ya_estaba"] = True
        st["paso"] = "caja multiescala (Clarion + proyección)"
        J = M.construir()
        det.update(multiescala_foto=J.get("foto"), ultimo_real=J.get("ultimo_real"), generado=J.get("generado"))
        try:
            det["verificacion"] = M.verificar(J)
        except Exception as e:  # noqa: BLE001
            det["verificacion"] = f"{type(e).__name__}: {e}"
        try:   # foto diaria del seguimiento del presupuesto óptimo contra lo real (pentagono/seguimiento.py), al cierre de ayer
            from pentagono import seguimiento as SG
            ayer = (dt.date.today() - dt.timedelta(days=1)).isoformat()
            SG.posicion(ayer, guardar=True, usuario=usuario)
            det["seguimiento"] = ayer
        except Exception as e:  # noqa: BLE001
            det["seguimiento"] = f"{type(e).__name__}: {e}"
        try:   # caja por unidad y posición financiera oficial con la misma foto (pentagono/posicion_oficial.py, 29/11/2026)
            st["paso"] = "posición financiera oficial"
            from pentagono import caja_unidades as CU, posicion_oficial as PO
            CU.leer(forzar=True)
            o = PO.construir()
            det["posicion_oficial"] = {"necesidad": round(o["oficial"]["necesidad"]), "fecha_minimo": o["oficial"]["fecha_minimo"]}
        except Exception as e:  # noqa: BLE001
            det["posicion_oficial"] = f"{type(e).__name__}: {e}"
        try:   # óptimo integrado: valor, liquidez, solvencia y riesgo en un solo programa (pentagono/optimo_integrado.py, 04/12/2026)
            st["paso"] = "óptimo integrado"
            from pentagono import optimo_integrado as OI
            oi = OI.construir()
            det["optimo_integrado"] = {"objetivo": round(oi.get("objetivo_usd") or 0), "linea_pico": round(((oi.get("decision") or {}).get("linea") or {}).get("pico") or 0)}
        except Exception as e:  # noqa: BLE001
            det["optimo_integrado"] = f"{type(e).__name__}: {e}"
        _terminar(clave, "ok", det)
        _cache.clear()
        return det
    except Exception as e:
        det["error"] = f"{type(e).__name__}: {e}"
        traceback.print_exc()
        _terminar(clave, "error", det)
        raise
    finally:
        st.update(corriendo=False, paso=None)


def actualizar_presupuesto(usuario: str = "sistema", clave: str | None = None, releer_real: bool = True) -> dict:
    """Foto de lo real del presupuesto (ERP, 3 a 5 minutos) y reestimación congelada de la semana."""
    clave = clave or f"presupuesto-manual-{_ahora()}"
    if clave.startswith("presupuesto-manual") and not _reservar(clave, "presupuesto", usuario):
        raise RuntimeError("Ya hay una actualización con esa clave.")
    st = _estado["presupuesto"]
    if st["corriendo"]:
        raise RuntimeError("Ya se está actualizando el presupuesto.")
    st.update(corriendo=True, paso="leyendo lo real del ERP (3 a 5 minutos)")
    det = {}
    try:
        P = _P()
        if releer_real:
            try:
                det["real"] = P.actualizar(usuario)
            except Exception as e:  # noqa: BLE001 — sin VPN se reestima con la última foto, y se dice
                det["real_error"] = f"{type(e).__name__}: {e}"
        st["paso"] = "reestimación"
        d = reestimar(usuario)
        det.update(semana=_semana(), hasta=(d.get("contable") or {}).get("hasta"), cerrado=(d.get("contable") or {}).get("cerrado"),
                   meses_con_real=(d.get("economico") or {}).get("cerrados"))
        _terminar(clave, "ok" if "real_error" not in det else "parcial", det)
        _cache.clear()
        return det
    except Exception as e:
        det["error"] = f"{type(e).__name__}: {e}"
        traceback.print_exc()
        _terminar(clave, "error", det)
        raise
    finally:
        st.update(corriendo=False, paso=None)


def _hhmm(s: str) -> tuple[int, int]:
    h, m = s.split(":")
    return int(h), int(m)


def programador():
    """Cada minuto mira si toca la caja (días hábiles) o el presupuesto (lunes). La clave del día / semana evita correr dos veces."""
    hc, hs = _hhmm(HORA_CAJA), _hhmm(HORA_SEMANA)
    while True:
        try:
            ahora = dt.datetime.now()
            if ahora.weekday() < 5 and (ahora.hour, ahora.minute) >= hc:
                clave = f"caja-{ahora.date().isoformat()}"
                if _reservar(clave, "caja", "programado"):
                    try:
                        actualizar_caja("programado", clave)
                    except Exception:  # noqa: BLE001
                        pass
            if ahora.weekday() == DIA_SEMANA and (ahora.hour, ahora.minute) >= hs:
                clave = f"presupuesto-{_semana(ahora.date())}"
                if _reservar(clave, "presupuesto", "programado"):
                    try:
                        actualizar_presupuesto("programado", clave)
                    except Exception:  # noqa: BLE001
                        pass
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        time.sleep(60)


_iniciado = {"ok": False}


def iniciar_programador():
    if _iniciado["ok"] or os.environ.get("DESAB_VIVO_PROGRAMADOR", "1") == "0":
        return
    import sys
    # sólo el servidor web (8790 / 8796 corren «python servidor.py»): ni la consola, ni los MCP ni los scripts que importan el Pentágono
    if os.path.basename(sys.argv[0] or "") != "servidor.py" or any(a.startswith("--") for a in sys.argv[1:]):
        if os.environ.get("DESAB_VIVO_PROGRAMADOR") != "1":
            return
    _iniciado["ok"] = True
    threading.Thread(target=programador, daemon=True, name="presupuesto_vivo").start()


def actualizaciones() -> dict:
    """Fechas de la última actualización de cada pieza, para mostrarlas en cada pantalla."""
    out = {"programacion": {"caja": f"días hábiles a las {HORA_CAJA}", "presupuesto": f"los lunes a las {HORA_SEMANA}",
                            "activo": _iniciado["ok"]}, "estado": _estado}
    with _con() as c:
        for tipo in ("caja", "presupuesto"):
            r = c.execute("SELECT clave, inicio, fin, usuario, estado, detalle FROM corridas WHERE tipo=? ORDER BY inicio DESC LIMIT 1", (tipo,)).fetchone()
            ok = c.execute("SELECT clave, inicio, fin, usuario, detalle FROM corridas WHERE tipo=? AND estado IN ('ok','parcial') ORDER BY inicio DESC LIMIT 1",
                           (tipo,)).fetchone()
            out[tipo] = {"ultima": None if not r else {"clave": r[0], "inicio": r[1], "fin": r[2], "usuario": r[3], "estado": r[4],
                                                      "detalle": json.loads(r[5] or "null")},
                         "ultima_ok": None if not ok else {"inicio": ok[1], "fin": ok[2], "usuario": ok[3], "detalle": json.loads(ok[4] or "null")}}
    # lo que dicen los propios archivos (aunque no los haya actualizado este ciclo)
    try:
        from tesoreria import caja_multiescala_api as MA
        J = MA._json()
        out["caja"]["multiescala"] = {"generado": J.get("generado"), "foto": J.get("foto"), "ultimo_real": J.get("ultimo_real")}
    except Exception as e:  # noqa: BLE001
        out["caja"]["multiescala"] = {"error": f"{type(e).__name__}: {e}"}
    try:
        P = _P()
        X = P.real()
        out["presupuesto"]["foto_real"] = {"hasta": X.get("hasta"), "cerrado": X.get("cerrado"),
                                           "generado": (X.get("generado") if isinstance(X.get("generado"), str) else None)}
        with P._con() as c:
            g = c.execute("SELECT fecha FROM historial WHERE accion='actualizar' ORDER BY fecha DESC LIMIT 1").fetchone()
        out["presupuesto"]["foto_real"]["leida"] = g[0] if g else None
    except Exception as e:  # noqa: BLE001
        out["presupuesto"]["foto_real"] = {"error": f"{type(e).__name__}: {e}"}
    with _con() as c:
        r = c.execute("SELECT semana, creado FROM reestimaciones ORDER BY id DESC LIMIT 1").fetchone()
    out["presupuesto"]["reestimacion"] = {"semana": r[0], "creado": r[1]} if r else None
    return N.limpio(out)


def estado() -> dict:
    vid = version_vigente()
    v = _sup(vid)
    niv = niveles(v["supuestos"])
    return N.limpio({"vigente": {"id": vid, "nombre": v["nombre"], "autor": v["autor"], "creado": v["creado"], "modificado": v["modificado"],
                                 "real_hasta": (v["supuestos"].get("real") or {}).get("hasta"), "desde": desde_mes(v["supuestos"])},
                     "versiones": versiones(),
                     "impulsores": [{"id": k, "nombre": d[0], "grupo": d[1], "unidad": d[2], "pesimista": d[3], "optimista": d[4], "fuente": d[5],
                                     "solo_escenarios": d[6], "nivel": niv[k]} for k, d in IMPULSORES.items()],
                     "actualizaciones": actualizaciones()})


def controles() -> dict:
    """Las cifras que comparte con el resto del Tablero, contra /api/pentagono/cifras (canónicas)."""
    import motor
    from pentagono import cifras as CF
    K = CF.canonicas()
    PO = motor.oficial()
    v = _sup(version_vigente())
    fin = v["supuestos"]["finanzas"]
    ec = (K or {}).get("ej_cerrado") or {}
    te = (K or {}).get("tesoreria") or {}
    filas = [("WACC de todas las fuentes (EJ26)", PO["w"], ec.get("wacc")),
             ("WACC de las fuentes con costo (EJ26)", PO["wcc"], ec.get("wacc_cc")),
             ("Tasa implícita de proveedores con costo", PO["ip"], ec.get("i_prov_con_costo")),
             ("Tasa del impuesto", fin["tasa_impuesto"], (K or {}).get("impuesto")),
             ("Caja mínima (M USD)", fin["caja_minima"] / 1e6, te.get("caja_minima")),
             ("Línea comprometida (M USD)", fin["linea"] / 1e6, te.get("linea_comprometida"))]
    try:
        D = _diaria_base()
        filas.append(("Caja mínima de la caja diaria (M USD)", (D.get("caja_minima") or 0) / 1e6, te.get("caja_minima")))
    except Exception:  # noqa: BLE001
        pass
    out = [{"cifra": n, "aqui": a, "canonica": b, "coincide": (b is not None and a is not None and abs(a - b) <= max(1e-6, abs(b) * 1e-4))}
           for n, a, b in filas]
    return {"controles": out, "todas": all(x["coincide"] for x in out)}


# ------------------------------------------------------------------ rutas
def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    iniciar_programador()

    def _vid(r):
        q = r.query_params.get("version")
        return int(q) if q else None

    async def _cuerpo(r):
        try:
            return await r.json()
        except Exception:  # noqa: BLE001
            return {}

    def _resp(d):
        return JSONResponse({"ok": True, **d} if isinstance(d, dict) else {"ok": True, "datos": d})

    async def api_estado(r):
        try:
            return _resp(await run_in_threadpool(estado))
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    async def api_simular(r):
        b = await _cuerpo(r)
        try:
            return _resp(await run_in_threadpool(simular, b.get("version"), b.get("impulsores") or {}))
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    async def api_guardar(r):
        if not N.edita(r):
            return N.solo_lectura()
        b = await _cuerpo(r)
        try:
            return _resp(await run_in_threadpool(guardar_version, b.get("version"), b.get("impulsores") or {}, b.get("nombre") or "",
                                                 b.get("nota") or "", N.usuario(r)))
        except ValueError as e:
            return JSONResponse({"error": str(e)}, status_code=400)
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    async def api_vigente(r):
        if not N.edita(r):
            return N.solo_lectura()
        b = await _cuerpo(r)
        try:
            return _resp(await run_in_threadpool(fijar_vigente, int(b.get("version")), N.usuario(r)))
        except Exception as e:  # noqa: BLE001
            return N.err(e, 400)

    async def api_cambios(r):
        try:
            return _resp(await run_in_threadpool(cambios))
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    async def api_escenarios(r):
        if r.method == "POST":
            if not N.edita(r):
                return N.solo_lectura()
            b = await _cuerpo(r)
            try:
                return _resp(await run_in_threadpool(guardar_escenario, b.get("id"), b.get("impulsores") or {}, b.get("nombre"), b.get("nota"),
                                                     N.usuario(r)))
            except ValueError as e:
                return JSONResponse({"error": str(e)}, status_code=400)
            except Exception as e:  # noqa: BLE001
                return N.err(e)
        try:
            return _resp(await run_in_threadpool(escenarios, _vid(r)))
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    async def api_sensibilidad(r):
        try:
            return _resp(await run_in_threadpool(sensibilidad, _vid(r)))
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    async def api_control(r):
        try:
            return _resp(await run_in_threadpool(control, _vid(r)))
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    async def api_actualizaciones(r):
        try:
            return _resp(await run_in_threadpool(actualizaciones))
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    async def api_actualizar(r):
        if not N.edita(r):
            return N.solo_lectura()
        b = await _cuerpo(r)
        que = b.get("que")
        if que not in ("caja", "presupuesto"):
            return JSONResponse({"error": "que: caja | presupuesto"}, status_code=400)
        if _estado[que]["corriendo"]:
            return _resp({"ya": True, "estado": _estado[que]})
        fn = actualizar_caja if que == "caja" else actualizar_presupuesto
        threading.Thread(target=lambda: _seguro(fn, N.usuario(r)), daemon=True).start()
        return _resp({"lanzado": que})

    async def api_controles(r):
        try:
            return _resp(await run_in_threadpool(controles))
        except Exception as e:  # noqa: BLE001
            return N.err(e)

    return [Route("/api/pentagono/vivo/estado", api_estado),
            Route("/api/pentagono/vivo/simular", api_simular, methods=["POST"]),
            Route("/api/pentagono/vivo/guardar", api_guardar, methods=["POST"]),
            Route("/api/pentagono/vivo/vigente", api_vigente, methods=["POST"]),
            Route("/api/pentagono/vivo/cambios", api_cambios),
            Route("/api/pentagono/vivo/escenarios", api_escenarios, methods=["GET", "POST"]),
            Route("/api/pentagono/vivo/sensibilidad", api_sensibilidad),
            Route("/api/pentagono/vivo/control", api_control),
            Route("/api/pentagono/vivo/actualizaciones", api_actualizaciones),
            Route("/api/pentagono/vivo/actualizar", api_actualizar, methods=["POST"]),
            Route("/api/pentagono/vivo/controles", api_controles)] + _rutas_flujo()


def _rutas_flujo():
    out = []
    try:   # flujo de bancos día por día (pentagono/flujo_bancos.py)
        from pentagono import flujo_bancos as FB
        out += FB.rutas()
    except Exception:  # noqa: BLE001
        traceback.print_exc()
    try:   # seguimiento diario del presupuesto óptimo contra lo real (pentagono/seguimiento.py)
        from pentagono import seguimiento as SG
        out += SG.rutas()
    except Exception:  # noqa: BLE001
        traceback.print_exc()
    try:   # posición financiera oficial: cifra única, puente, plan óptimo y control (pentagono/posicion_oficial.py)
        from pentagono import posicion_oficial as PO
        out += PO.rutas()
    except Exception:  # noqa: BLE001
        traceback.print_exc()
    try:   # caja disponible mes por mes, real desde 2010 y proyectada con la posición oficial (pentagono/caja_disponible.py)
        from pentagono import caja_disponible as CD
        out += CD.rutas()
    except Exception:  # noqa: BLE001
        traceback.print_exc()
    return out


def _seguro(fn, *a):
    try:
        fn(*a)
    except Exception:  # noqa: BLE001
        traceback.print_exc()
