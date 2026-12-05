"""Tabla única de parámetros de la posición financiera oficial (29/11/2026, pedido de JPR: «no puede diferir una de otra»).

Igual que parametros_capital.py para el costo de capital: todas las pantallas de caja y el CFO leen de acá (posición oficial,
flujo de bancos, caja por unidad, financiamiento a 0 %, seguimiento y la herramienta posicion_caja). Cada parámetro tiene su fuente
y su fecha. Si un número cambia, se cambia acá y en ningún otro lado.

Por qué cada regla:
  UNIVERSO    el disponible del mayor (bancos, caja, fondos a rendir, comitentes y FCI), el de la caja multiescala: cuadra con el
              mayor al centavo cada mes. La foto de Tesorería (extractos de la mañana) puede diferir del mayor de ayer: esa diferencia
              se muestra como «a conciliar» y no se suma hasta que se registre.
  CAJA MÍNIMA 2,95 M USD (caja multiescala, caja_minima_cent). Necesidad = caja mínima − saldo mínimo; las pantallas que citan el
              saldo mínimo solo tienen que decirlo.
  RENOVACIÓN  medida préstamo por préstamo en el mayor (cuenta 2.1.01.04.001), sin ajustes por reexpresión, reversiones, intereses
              ni anulaciones: cada cancelación de un préstamo bancario con un préstamo nuevo de cualquier banco dentro de ±90 días
              (DESAB rota de banco: con el mismo banco se renueva el 9–44 %). 24 meses = dos campañas. Ver calibrar_renovacion().
              · El 103 % de la caja por unidad era otra medida: altas ÷ cancelaciones de 12 meses de todos los préstamos, que suma
                deuda nueva (Supervielle 2,155 M del 09/10/2026) como si fuera renovación.
              · El 35,7 % del flujo de bancos era ±30 días con ajustes contables mezclados: el alta llega en general entre 30 y 90
                días después de la cancelación.
              Pagarés comerciales y préstamos a tasa 0 (subsidiados por el proveedor): no se renuevan en la base (pagaré: 8 % en 24
              meses; tasa 0: se paga al vencimiento, no se precancela).
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
import threading

RAIZ = pathlib.Path(__file__).resolve().parents[1]
CACHE = RAIZ / "pentagono" / "datos" / "parametros_caja_calibracion.json"
_lock = threading.Lock()

FECHA = "2026-11-29"
UNIVERSO = {"id": "disponible_mayor", "nombre": "Disponible del mayor: bancos, caja, fondos a rendir, comitentes y FCI",
            "fuente": "tesoreria/caja_multiescala.py (cuadra con el mayor de Clarion al centavo por mes)"}
CAJA_MINIMA = {"usd": 2_950_000.0, "fuente": "caja multiescala (caja_minima_cent), Tesorería"}
HORIZONTE = {"hasta": "fin del ejercicio (30/06)", "fuente": "ejercicio económico de DESAB"}
RENOVACION = {     # parte de cada vencimiento de capital que se renueva el día que vence
    "prestamo_con_tasa": {"parte": 0.77, "fuente": "calibrar_renovacion(): préstamo por préstamo, cualquier banco, ±90 días, 24 meses (medido 29/11/2026)"},
    "pagare": {"parte": 0.0, "fuente": "pagarés comerciales: 8 % renovado en 24 meses; la base los paga"},
    "tasa0": {"parte": 0.0, "fuente": "tasa 0 subsidiada por el proveedor: se paga al vencimiento y no se precancela"},
}
VENTANA_RENOV_DIAS = 90
MESES_RENOV = 24
EXCLUSIONES = {"clientes_no_se_cobra": "la curva por antigüedad no proyecta lo que no se cobra en 18 meses (caja_causal._cond)",
               "credito_sin_aplicar": "se netea FIFO contra las facturas del mismo cliente (caja_causal._neto_fifo)"}
TASAS = {"linea": {"tasa": 0.0653, "fuente": "préstamos bancarios: interés ÷ saldo promedio EJ26 (pbi_deuda_financiera)"},
         "descubierto": {"tasa": 0.2569, "fuente": "Tesorería › Parámetros (BCRA): adelantos en cuenta"},
         "documentos": {"tasa": 0.3095, "fuente": "Tesorería › Parámetros (BCRA): documentos"},
         "tarjeta": {"tasa": 0.0037, "fuente": "mayor EJ26: descuento de tarjetas 68 mil sobre 18,3 M cobrados (una vez)"}}


def _tasas_bcra_vigentes() -> None:
    """Descubierto y documentos con la MISMA tasa que usan Tesorería, la caja por unidad y el financiamiento a 0 % (BCRA del día,
    tesoreria/servicio.parametros()["_tasas_fuente"]). Antes quedaban fijas en 25,69 % / 30,95 % (foto del 29/11/2026) mientras las
    otras pantallas mostraban la del día (QA 2.0.0, 05/12/2026). Sin conexión quedan las de la foto."""
    try:
        from tesoreria import servicio as _S
        t = (_S.parametros() or {}).get("_tasas_fuente") or {}
        for k, src in (("descubierto", "adelantos"), ("documentos", "documentos")):
            v = (t.get(src) or {}).get("tna")
            if v:
                TASAS[k] = {"tasa": float(v), "fuente": f"Tesorería › Parámetros (BCRA del día): {src}", "foto_29_11": TASAS[k]["tasa"]}
    except Exception:  # noqa: BLE001
        pass


_tasas_bcra_vigentes()
TOPE_LINEA = {"usd": 8_100_000.0, "fuente": "tope de financiamiento del Director de Administración y Finanzas (nivel 2)"}
CONTROL = {"desvio_pct": 0.15, "desvio_usd": 50_000.0, "referencia": "viernes",
           "fuente": "pedido de JPR 29/11/2026: desvío > 15 % y > 50 mil va a revisión"}
RESTRICCIONES = ["Caja ≥ caja mínima todos los días hasta el 30/06.", "Línea comprometida hasta el tope del Director AyF.",
                 "No precancelar planes a tasa 0.", "No depender de alargar el plazo de Corteva (Corteva se paga en término)."]


def parte_renovacion(instrumento: str | None, tasa: float | None) -> tuple[str, float]:
    tipo = "pagare" if str(instrumento or "").upper().startswith("PAGAR") else "tasa0" if not tasa else "prestamo_con_tasa"
    cal = leer_calibracion()
    p = cal.get("parte") if (tipo == "prestamo_con_tasa" and cal.get("parte") is not None) else RENOVACION[tipo]["parte"]
    return tipo, float(p)


def tabla() -> dict:
    cal = leer_calibracion()
    return {"fecha": FECHA, "universo": UNIVERSO, "caja_minima": CAJA_MINIMA, "horizonte": HORIZONTE, "renovacion": RENOVACION,
            "renovacion_medida": cal, "exclusiones": EXCLUSIONES, "tasas": TASAS, "tope_linea": TOPE_LINEA, "control": CONTROL,
            "restricciones": RESTRICCIONES, "por_que": __doc__}


# ---------------------------------------------------------------- calibración de la renovación (mayor de Clarion, sólo lectura)
_NO_CAJA = ("AJUSTE POR REEXPRESION", "CONFEDERAR", "REV ", "INTERES", "ANULACION", "PASE DE")


def calibrar_renovacion(hoy: dt.date | None = None, guardar: bool = True) -> dict:
    """Préstamo por préstamo: para cada cancelación de un préstamo bancario (sin pagarés), qué parte tuvo un préstamo nuevo de
    cualquier banco dentro de ±90 días (el alta más cercana primero; cada alta se usa una sola vez). Se informan también las medidas
    alternativas, para que se vea por qué dan distinto."""
    import db
    hoy = hoy or dt.date.today()
    q = ("SELECT DATE_FORMAT(i.Fecha,'%Y-%m-%d') f, p.CodCuenta cod, p.Descripcion des, i.ImporteM2CR a, i.ImporteM2DB c, a.Concepto con "
         "FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta WHERE a.IdStatus IN (2,4) "
         "AND a.Tipo<>'0' AND a.Concepto NOT LIKE 'APERTURA%' AND a.Concepto NOT LIKE 'CIERRE%' "
         f"AND i.Fecha>='{(hoy - dt.timedelta(days=36 * 30 + 120)).isoformat()}' AND i.Fecha<'{hoy.isoformat()}' "
         "AND p.CodCuenta LIKE '2.1.01.04.001%' AND (i.ImporteM2CR>1000 OR i.ImporteM2DB>1000)")
    with db.Sesion() as s:
        F = s.filas(q)
    anul = set()
    for x in F:
        m = re.search(r"anulaci[oó]n.*?(\d{6,})", str(x["con"] or ""), re.I)
        if m:
            anul.add(m.group(1))
    M = []
    for x in F:
        con = str(x["con"] or "")
        if any(k in con.upper() for k in _NO_CAJA) or any(con.rstrip().endswith(n) for n in anul):
            continue
        M.append({"f": dt.date.fromisoformat(x["f"]), "cod": x["cod"], "des": x["des"], "a": float(x["a"] or 0), "c": float(x["c"] or 0),
                  "pagare": str(x["cod"]).endswith(".029")})

    def medir(meses, W, mismo, pagare):
        corte = hoy - dt.timedelta(days=meses * 30)
        sel = [x for x in M if x["pagare"] == pagare]
        pool = [[x["f"], x["a"], x["cod"]] for x in sel if x["a"] > 0]
        can = ren = 0.0
        det = []
        for x in sorted(sel, key=lambda z: z["f"]):
            if x["c"] <= 0 or x["f"] < corte:
                continue
            r = 0.0
            for p in sorted([p for p in pool if p[1] > 0 and abs((p[0] - x["f"]).days) <= W and (not mismo or p[2] == x["cod"])],
                            key=lambda p: abs((p[0] - x["f"]).days)):
                u = min(x["c"] - r, p[1]); p[1] -= u; r += u
                if r >= x["c"]:
                    break
            can += x["c"]; ren += r
            det.append({"fecha": x["f"].isoformat(), "banco": x["des"], "cancelado": round(x["c"]), "renovado": round(r)})
        alt = sum(x["a"] for x in sel if x["f"] >= corte)
        return {"parte": ren / can if can else None, "cancelado": can, "renovado": ren, "altas": alt, "detalle": det}
    elegida = medir(MESES_RENOV, VENTANA_RENOV_DIAS, False, False)
    alternativas = []
    for meses in (12, 24, 36):
        for W in (30, 60, 90):
            for mismo in (True, False):
                r = medir(meses, W, mismo, False)
                alternativas.append({"meses": meses, "ventana": W, "banco": "mismo" if mismo else "cualquiera",
                                     "parte": round(r["parte"], 3) if r["parte"] is not None else None})
        rb = medir(meses, 90, False, False)
        alternativas.append({"meses": meses, "medida": "altas ÷ cancelaciones (préstamos bancarios)",
                             "parte": round(rb["altas"] / rb["cancelado"], 3) if rb["cancelado"] else None})
    pg = medir(MESES_RENOV, VENTANA_RENOV_DIAS, False, True)
    out = {"medido": dt.datetime.now().isoformat(timespec="seconds"), "hoy": hoy.isoformat(), "parte": round(elegida["parte"], 4),
           "regla": f"préstamo por préstamo, cualquier banco, ±{VENTANA_RENOV_DIAS} días, {MESES_RENOV} meses",
           "cancelado_usd": round(elegida["cancelado"]), "renovado_usd": round(elegida["renovado"]), "detalle": elegida["detalle"],
           "pagare_parte": round(pg["parte"], 3) if pg["parte"] is not None else None, "alternativas": alternativas,
           "fuente": "mayor de Clarion, cuenta 2.1.01.04.001, sin reexpresión, reversiones, intereses ni anulaciones"}
    if guardar:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        with _lock:
            _MEM.clear()
    return out


_MEM: dict = {}


def leer_calibracion() -> dict:
    """La última calibración guardada (se rehace una vez por semana); sin archivo, la de la tabla."""
    with _lock:
        if _MEM.get("t") and (dt.datetime.now() - _MEM["t"]).seconds < 600:
            return _MEM["v"]
    v = {}
    try:
        v = json.loads(CACHE.read_text(encoding="utf-8"))
        if (dt.date.today() - dt.date.fromisoformat(v["hoy"])).days > 7:
            try:
                v = calibrar_renovacion()
            except Exception:  # noqa: BLE001 — sin conexión: la última medida
                pass
    except Exception:  # noqa: BLE001
        try:
            v = calibrar_renovacion()
        except Exception:  # noqa: BLE001
            v = {"parte": RENOVACION["prestamo_con_tasa"]["parte"], "fuente": "tabla (sin conexión al mayor)"}
    with _lock:
        _MEM.update(t=dt.datetime.now(), v=v)
    return v


if __name__ == "__main__":
    r = calibrar_renovacion()
    print(r["parte"], r["regla"], r["cancelado_usd"], r["renovado_usd"])
    for a in r["alternativas"]:
        print(a)
