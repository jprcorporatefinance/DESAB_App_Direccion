"""Financiar la necesidad de fondos a 0 %: qué fuentes sin costo tiene DESAB, cuánto dan, en qué orden y qué se contradice (29/11/2026).

Pedido de JPR: «cómo financiar esta necesidad de fondos a 0 % o buscar las palancas para generar con la actividad el
financiamiento que se necesita», para que la estructura de financiamiento cree valor.

No recalcula la caja: toma la necesidad y las palancas de la caja por unidad (datos/caja_unidades.json, pentagono/caja_unidades.py)
y le agrega el lado del financiamiento, medido en Clarion:
  1. Costo de cada fuente (financiamiento/datos/costo_financiamiento.json y tasas de Tesorería): de 0 % a 31 %.
  2. Fuentes a 0 % que la actividad ya genera o puede generar: préstamos a tasa 0 que subsidia el proveedor (pbi_deuda_financiera),
     cuenta corriente de Corteva, tarjetas agro (valores TAR y su costo en el mayor), endoso de cheques y consignación.
  3. Escalera: necesidad corregida → palancas de stock y cobro (de la caja por unidad) → puente a 0 % → lo que queda.
  4. Interrelaciones: las fuentes que se contradicen (pasar planes Z41/Z05 a la cuenta corriente a 0 % agranda la necesidad;
     pagar tarde a Corteva gana días y pierde el rebate; descontar cheques contra endosarlos; tarjeta contra cuenta corriente).
  5. Efecto en el valor (EVA) a la tasa oficial del costo de capital.

    python -X utf8 -m pentagono.financiamiento_cero     -> pentagono/datos/financiamiento_cero.json
    GET /api/pentagono/financiamiento-cero (?rehacer=1, ?medir=1 vuelve a leer Clarion)
"""
from __future__ import annotations

import json
import pathlib
from datetime import datetime

RAIZ = pathlib.Path(__file__).resolve().parents[1]
SAL = RAIZ / "pentagono" / "datos" / "financiamiento_cero.json"
F_MED = RAIZ / "pentagono" / "datos" / "financiamiento_cero_medicion.json"
T = 0.35
PALANCAS_ACTIVIDAD = ("cobro_", "stock_")          # las de capital de trabajo de la caja por unidad
TARJETA_EJEMPLO = 3_000_000.0                      # ventas que pasan de cuenta corriente a tarjeta (ejemplo; la pantalla lo mueve)
TASA0_META_EXTRA = 500_000.0                       # supuesto: un préstamo más a tasa 0 subsidiado por proveedor (como Industrial y Patagonia en 2025)


def _j(p):
    return json.loads((RAIZ / p).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- medición en Clarion (sólo lectura; queda una copia)
def medir() -> dict:
    from db import Sesion
    with Sesion() as s:
        hist = s.filas("""SELECT DATE_FORMAT(Fecha_hasta,'%Y-%m') mes, SUM(CASE WHEN Tasa=0 THEN Importe ELSE 0 END) t0, SUM(Importe) total
            FROM pbi_deuda_financiera GROUP BY mes ORDER BY mes""")
        dest = s.filas("""SELECT COALESCE(NULLIF(TRIM(Destino),''),'(sin destino)') destino, COUNT(*) n, MAX(Importe) maximo
            FROM pbi_deuda_financiera WHERE Tasa=0 GROUP BY destino ORDER BY n DESC""")
        cob = s.filas("""SELECT IdFormaDePago f, SUM(COALESCE(NULLIF(ImporteM2,0), ImporteM1/NULLIF(CotizacionM2,0))) usd
            FROM valores WHERE IdCliente>0 AND IdStatus<>0 AND Fecha_Alta>='2025-07-01' AND Fecha_Alta<'2026-07-01' GROUP BY f""")
        tar = s.filas("""SELECT CAST(p.IdCuenta AS CHAR) cta, TRIM(p.Descripcion) cuenta, SUM(i.ImporteM2DB - i.ImporteM2CR) usd
            FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
            WHERE a.IdStatus<>0 AND a.Tipo<>'0' AND i.Fecha>='2025-07-01' AND i.Fecha<'2026-07-01'
              AND CAST(p.IdCuenta AS CHAR) IN ('410503003006','410503003008','510603001017','510603004001') GROUP BY p.IdCuenta""")
    d = {"leido": datetime.now().isoformat(timespec="seconds"),
         "tasa0_hist": [{"mes": x["mes"], "tasa0": float(x["t0"] or 0) * 1000, "total": float(x["total"] or 0) * 1000} for x in hist],
         "tasa0_destinos": [{"destino": x["destino"], "n": int(x["n"]), "maximo": float(x["maximo"] or 0) * 1000} for x in dest],
         "cobros_ej26": {x["f"]: float(x["usd"] or 0) for x in cob},
         "tarjetas_mayor": [{"cuenta": x["cuenta"], "cta": x["cta"], "usd": float(x["usd"] or 0)} for x in tar],
         "fuente": "Clarion (réplica de sólo lectura): pbi_deuda_financiera (miles de USD), valores EJ26 por forma de pago, mayor EJ26 de las cuentas de tarjetas"}
    F_MED.parent.mkdir(exist_ok=True)
    F_MED.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


def medicion(rehacer: bool = False) -> dict:
    if rehacer or not F_MED.exists():
        try:
            return medir()
        except Exception:  # noqa: BLE001
            if not F_MED.exists():
                raise
    return json.loads(F_MED.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- cálculo
def calcular(rehacer_medicion: bool = False) -> dict:
    CU = _j("datos/caja_unidades.json")
    CF = _j("financiamiento/datos/costo_financiamiento.json")
    rd = {r["ej"]: r for r in _j("rentabilidad/roic_descompuesto.json")}
    e26 = rd[2026]
    try:
        vara = _j("pentagono/datos/costo_capital.json")["recomendada"]
    except Exception:  # noqa: BLE001
        vara = e26["wacc"]
    w = vara   # 01/12/2026: es una decisión hacia adelante: se mide contra el WACC marginal (misma cifra que #/capital-empleado), no contra el devengado
    MED = medicion(rehacer_medicion)
    tz = CU["tasas"]
    plan = CU["plan"]
    P = {x["id"]: x for x in plan["palancas"]}
    pv = CF["proveedores"]["2026"]
    planes = pv["planes"]
    bancos = CF["bancos"]["2026"]

    # ---- 1 · costo de cada fuente (tasa anual en USD, antes de impuestos)
    z = [x for x in planes if x["plan"].startswith(("Z41", "Z05"))]
    cc_cort = next(x for x in planes if x["grupo"] == "corteva" and x["plan"].startswith("Cuenta corriente"))
    cc_resto = next(x for x in planes if x["grupo"] == "resto" and x["plan"].startswith("Cuenta corriente"))
    fw = next((x for x in planes if x["grupo"] == "resto" and x["plan"].startswith("FW")), None)
    tm = {x["cuenta"]: x["usd"] for x in MED["tarjetas_mayor"]}
    tar_ing = -sum(v for k, v in tm.items() if k.startswith("INTERES POR TARJETAS"))
    tar_cost = sum(v for k, v in tm.items() if "DESCUENTO DE TARJETAS" in k or "COMISIONES TARJETAS" in k)
    tar_cob = MED["cobros_ej26"].get("TAR", 0.0)
    costo_tar = tar_cost / tar_cob if tar_cob else None
    fuentes_costo = [
        {"id": "documentos", "nombre": "Descuento de cheques", "tasa": tz["documentos"], "tipo": "evitar", "fuente": tz["fuente"]},
        {"id": "descubierto", "nombre": "Descubierto bancario", "tasa": tz["descubierto"], "tipo": "evitar", "fuente": tz["fuente"]},
        {"id": "ke", "nombre": "Capital de los dueños (Ke oficial EJ26)", "tasa": e26["ke"], "tipo": "referencia", "fuente": "rentabilidad/roic_descompuesto.json · tabla única de parámetros"},
        {"id": "z41", "nombre": "Planes Z41/Z05 de Corteva", "tasa": z[0]["tasa"] if z else None, "tipo": "con costo", "fuente": z[0]["fuente_tasa"] if z else ""},
        {"id": "bancos", "nombre": "Préstamos bancarios (cartera real)", "tasa": bancos["tasa"], "tipo": "con costo", "fuente": "pbi_deuda_financiera: interés ÷ saldo promedio EJ26"},
        {"id": "vara", "nombre": "WACC marginal de hoy (para decidir)", "tasa": vara, "tipo": "referencia", "fuente": "pentagono/costo_capital.py"},
        {"id": "fw", "nombre": "Canje futuro (FW) de otros proveedores", "tasa": fw["tasa"] if fw else None, "tipo": "con costo", "fuente": fw["fuente_tasa"] if fw else ""},
        {"id": "cc_resto", "nombre": "Cuenta corriente de otros proveedores", "tasa": cc_resto["tasa"], "tipo": "con costo", "fuente": cc_resto["fuente_tasa"]},
        {"id": "tarjeta", "nombre": "Tarjetas agro de los clientes (costo neto)", "tasa": max(costo_tar or 0, 0.0), "tipo": "cero", "unidad": "una vez, sobre lo cobrado",
         "fuente": f"mayor EJ26: descuento de tarjetas {tar_cost/1e3:.0f} mil sobre {tar_cob/1e6:.1f} M cobrados; intereses ganados por tarjetas {tar_ing/1e3:.0f} mil"},
        {"id": "cc_corteva", "nombre": "Cuenta corriente de Corteva pagada en término", "tasa": cc_cort["tasa"], "tipo": "cero", "fuente": cc_cort["fuente_tasa"]},
        {"id": "tasa0", "nombre": "Préstamos a tasa 0 que paga el proveedor", "tasa": 0.0, "tipo": "cero", "fuente": "pbi_deuda_financiera: Tasa = 0 (Corteva, Atanor, Inzira)"},
        {"id": "actividad", "nombre": "Capital liberado de stock y cobro", "tasa": 0.0, "tipo": "cero", "fuente": "datos/caja_unidades.json (palancas por unidad)"},
    ]
    fuentes_costo = [f for f in fuentes_costo if f["tasa"] is not None]

    # ---- 2 · necesidad y escalera
    esc = plan["escenarios"]
    nec_base = CU["resumen"]["necesidad_base"]
    nec_corr = CU["resumen"]["necesidad_corregida"]
    tope = CU["tope_nivel2"]
    act = [x for x in plan["palancas"] if x["id"].startswith(PALANCAS_ACTIVIDAD)]
    act_junio = sum(x.get("caja_a_junio") or 0 for x in act)
    act_anual = sum(x["caja_anual"] for x in act)
    act_eva = sum(x.get("eva") or 0 for x in act)
    e75 = esc["75"]["renovando"]
    resto75 = e75["necesidad"]
    falta_hoy = e75.get("falta_hoy") or 0.0

    # puente a 0 %: lo que el plan de la caja por unidad NO incluye
    hist = MED["tasa0_hist"]
    t0_max = max((h["tasa0"] for h in hist), default=0.0)
    t0_hoy = hist[-1]["tasa0"] if hist else 0.0
    sv = e26["ventas"] * 1e6
    dias_cobro_ins = (e26.get("dias") or {}).get("cobro") or 0.0
    try:
        fila = next(x for x in __import__("rentabilidad").serie()["filas"] if x["ej"] == 2026)
        if fila.get("deudores") and fila.get("ventas_insumos"):
            dias_cobro_ins = fila["deudores"] / fila["ventas_insumos"] * 365
    except Exception:  # noqa: BLE001
        pass
    lib_tar = TARJETA_EJEMPLO * dias_cobro_ins / 365
    puente = [
        {"id": "tasa0_extra", "nombre": "Un préstamo más a tasa 0 subsidiado por el proveedor", "monto": TASA0_META_EXTRA, "tasa": 0.0, "cuando": "dic-2026 (vence Nación 0,5 M al 7,75 % el 26/12)",
         "base": f"supuesto: hoy hay {t0_hoy/1e6:.1f} M a tasa 0; el máximo observado a la vez fue {t0_max/1e6:.1f} M (2025–26, Industrial, Patagonia y Nación con Corteva, Atanor e Inzira)",
         "responsable": "Director AyF con Compras, en la negociación de la compra 26/27"},
        {"id": "tarjeta", "nombre": f"{TARJETA_EJEMPLO/1e6:.0f} M de ventas a tarjeta agro en lugar de cuenta corriente", "monto": lib_tar, "tasa": costo_tar or 0.0,
         "cuando": "ventas de campaña dic-2026 a mar-2027",
         "base": f"regla: cada 1 M de venta que pasa a tarjeta libera {dias_cobro_ins:.0f}/365 = {dias_cobro_ins/365:.2f} M de deudores (días de cobro de insumos EJ26) a un costo de {(costo_tar or 0)*100:.2f} % por única vez",
         "responsable": "Gerentes comerciales y Créditos y cobranzas"},
    ]
    puente_total = sum(x["monto"] for x in puente)
    queda = max(resto75 - puente_total, 0.0)
    escalera = [
        {"paso": "Necesidad sin plan (proyección corregida, renovando la deuda que vence)", "valor": nec_corr, "total": True},
        {"paso": "Liquidez fuera del banco (inversiones)", "valor": esc["0"]["renovando"]["necesidad"] - nec_corr, "total": False},
        {"paso": "Palancas de stock y cobro al 75 % y pagos en término (caja por unidad)", "valor": resto75 - esc["0"]["renovando"]["necesidad"], "total": False},
        {"paso": "Queda con el plan al 75 %", "valor": resto75, "total": True},
        *[{"paso": x["nombre"], "valor": -x["monto"], "total": False} for x in puente],
        {"paso": "Queda para una línea comprometida (no descubierto)", "valor": queda, "total": True},
    ]

    # ---- 3 · interrelaciones
    comp_z = sum(x["compras"] for x in z)
    saldo_z = sum(x["saldo_equivalente"] for x in z)
    int_z = sum(x["interes"] for x in z)
    extra_nec = sum(x["compras"] * (x["dias"] - cc_cort["dias"]) / 365 for x in z)
    neto_vara = int_z - extra_nec * w
    neto_desc = int_z - extra_nec * tz["descubierto"]
    reb = P.get("rebate", {})
    inter = [
        {"id": "z41_a_cc", "titulo": "Pasar los planes Z41/Z05 a la cuenta corriente de Corteva a 0 %",
         "a_favor": f"ahorra {int_z:.2f} M/año de interés ({saldo_z:.1f} M a {z[0]['tasa']*100:.2f} %)",
         "en_contra": f"la cuenta corriente vence a {cc_cort['dias']:.0f} días contra {sum(x['compras']*x['dias'] for x in z)/comp_z:.0f}: la necesidad sube {extra_nec:.2f} M",
         "neto_si_actividad": neto_vara, "neto_si_descubierto": neto_desc,
         "regla": f"Hacerlo sólo con caja liberada por la actividad: rinde {neto_vara:+.2f} M/año (al {w*100:.2f} %). Con descubierto, {neto_desc:+.2f} M/año.",
         "formula": f"{int_z:.2f} − {extra_nec:.2f} × tasa de la fuente que cubre la diferencia"},
        {"id": "corteva_tarde", "titulo": "Pagarle tarde a Corteva para ganar días",
         "a_favor": "gana días de caja sin interés explícito",
         "en_contra": f"pierde el rebate condicionado (2,33 %): {reb.get('caja_anual', 313000)/1e6:.2f} M en 12 meses",
         "regla": "El rebate le gana a la colocación de la caja hasta unos 243 días de atraso: pagar Corteva en término, ni antes ni después.",
         "formula": "2,33 % de rebate contra 3,5 % anual de colocación × días ÷ 365"},
        {"id": "cheques", "titulo": "Descontar cheques de clientes o endosarlos",
         "a_favor": "descontar trae la caja hoy", "en_contra": f"cuesta {tz['documentos']*100:.1f} % anual; endosarlos a un proveedor cuesta 0",
         "regla": "Endosar antes que descontar. Hoy la cartera ya se endosa casi entera y aporta poco: no es una fuente grande.",
         "formula": f"plazo medio de los cheques EJ26 ≈ 27 días: descontar 1 M cuesta {tz['documentos']*27/365*1e3:.0f} mil"},
        {"id": "tarjeta", "titulo": "Tarjeta agro en lugar de cuenta corriente",
         "a_favor": f"el banco o el proveedor financia al productor; DESAB cobra y libera {dias_cobro_ins:.0f} días de deudores",
         "en_contra": f"costo de descuento {(costo_tar or 0)*100:.2f} % por única vez; parte se compensa con los intereses que DESAB gana con tarjetas ({tar_ing/1e3:.0f} mil en EJ26)",
         "regla": f"Conviene si el costo ({(costo_tar or 0)*100:.2f} %) es menor que tener el capital en la calle: {w*100:.2f} % × {dias_cobro_ins:.0f}/365 = {w*dias_cobro_ins/365*100:.2f} %.",
         "formula": "costo de descuento ÷ lo cobrado con tarjeta, contra tasa × días ÷ 365"},
        {"id": "stock_proveedor", "titulo": "Bajar el stock achica también el crédito de proveedores",
         "a_favor": "menos stock = menos capital", "en_contra": "lo que no se compra tampoco se financia: parte del crédito a 0 % desaparece con la compra",
         "regla": "La caja que libera el stock llega cuando vencían los planes de lo que no se compró (abr–jun), no al decidir la compra. La caja por unidad ya lo cuenta así (2/3 antes de junio).",
         "formula": "capital liberado neto = stock evitado − crédito de proveedores que lo financiaba"},
    ]

    # ---- 4 · efecto en el valor (EVA, M USD por año)
    costo_sin = esc["0"]["renovando"].get("costo_descubierto") or 0.0
    costo_75 = e75.get("costo_descubierto") or 0.0
    valor = [
        {"concepto": "Capital liberado por stock y cobro (cargo de capital evitado)", "eva": act_eva, "fuente": "palancas de la caja por unidad (EVA de cada una)"},
        {"concepto": "Descubierto que no se toma", "eva": (costo_sin - costo_75) * (1 - T), "fuente": f"costo del descubierto sin plan {costo_sin/1e3:.0f} mil contra {costo_75/1e3:.0f} mil con el plan al 75 %, × (1 − 35 %)"},
        {"concepto": "Rebate de Corteva por pagar en término", "eva": (reb.get("eva") or 0.0), "fuente": "palanca «rebate» de la caja por unidad"},
    ]
    eva_total = sum(x["eva"] for x in valor)
    # segunda etapa: necesita caja que en este horizonte no sobra (la actividad al 75 % apenas cubre la necesidad)
    valor_etapa2 = {"concepto": "Segunda etapa: planes Z41/Z05 a cuenta corriente, con caja liberada por la actividad", "eva": neto_vara * 1e6 * (1 - T),
                    "caja_necesaria": extra_nec * 1e6,
                    "fuente": f"interrelación 1, después de impuestos; necesita {extra_nec:.2f} M de caja propia, que recién habría si la actividad libera más de lo que pide la necesidad"}

    avisos = []
    if any("11,13" in (x.get("accion") or "") for x in plan["palancas"]):
        avisos.append(f"La caja por unidad cita planes de Corteva al 11,13 % (tasa anterior); la medición vigente da {z[0]['tasa']*100:.2f} % para Z41/Z05 y "
                      f"{pv['tasa_con_costo']*100:.2f} % para todos los planes con interés. Hay que alinear la palanca «un punto menos de tasa».")
    avisos.append("La capacidad de préstamos a tasa 0 no está medida: el máximo observado a la vez fue "
                  f"{t0_max/1e6:.1f} M. El préstamo adicional de {TASA0_META_EXTRA/1e6:.1f} M es un supuesto a confirmar con Corteva, Atanor e Inzira.")
    avisos.append("La consignación de fitosanitarios de terceros no tiene registro en Clarion: no se cuenta.")

    return {"generado": datetime.now().isoformat(timespec="seconds"), "medicion": {"leido": MED["leido"], "fuente": MED["fuente"]},
            "foto_caja": CU.get("foto"), "caja_minima": CU["caja_minima"], "tope": tope, "wacc": w, "vara": vara,
            "necesidad": {"base": nec_base, "corregida": nec_corr, "plan75": resto75, "falta_hoy": falta_hoy, "puente": puente_total, "queda": queda,
                          "escenarios": {k: {kk: {a: v.get(a) for a in ("necesidad", "minimo", "fecha_minimo", "costo_descubierto")} for kk, v in e.items()} for k, e in esc.items()},
                          "meses_corregida": CU["corregida"]["meses"], "meses_75": esc["75"]["renovando"].get("meses") or []},
            "actividad": {"caja_a_junio": act_junio, "caja_anual": act_anual, "eva": act_eva,
                          "palancas": [{k: x.get(k) for k in ("id", "nombre", "unidad", "tipo", "caja_anual", "caja_a_junio", "eva", "responsable", "fecha", "evidencia")} for x in act]},
            "fuentes_costo": fuentes_costo, "puente": puente, "escalera": escalera, "interrelaciones": inter, "valor": valor, "eva_total": eva_total, "valor_etapa2": valor_etapa2,
            "tasa0": {"hist": hist, "destinos": MED["tasa0_destinos"], "hoy": t0_hoy, "maximo": t0_max},
            "tarjetas": {"cobrado_ej26": tar_cob, "costo": tar_cost, "ingreso": tar_ing, "costo_pct": costo_tar, "dias_cobro_insumos": dias_cobro_ins,
                         "libera_por_millon": dias_cobro_ins / 365, "participacion": tar_cob / sum(v for k, v in MED["cobros_ej26"].items() if k not in ("NC", "AJU", "RET")) if tar_cob else None},
            "corteva": {"cc_compras": cc_cort["compras"], "cc_dias": cc_cort["dias"], "cc_saldo": cc_cort["saldo_equivalente"], "z_compras": comp_z, "z_saldo": saldo_z, "z_interes": int_z,
                        "z_tasa": z[0]["tasa"] if z else None, "extra_necesidad": extra_nec},
            "avisos": avisos,
            "metodo": "Necesidad y palancas: caja por unidad (proyección validada de la app). Fuentes y costos: Clarion y financiamiento/medir.py. "
                      "Puente a 0 %: sólo lo que el plan de la caja por unidad no incluye (para no contar dos veces). Valor: EVA a la tasa oficial."}


def leer(rehacer: bool = False, medir_de_nuevo: bool = False) -> dict:
    fuentes = [RAIZ / "datos" / "caja_unidades.json", RAIZ / "rentabilidad" / "roic_descompuesto.json"]
    viejo = SAL.exists() and any(f.exists() and f.stat().st_mtime > SAL.stat().st_mtime for f in fuentes)
    if rehacer or medir_de_nuevo or viejo or not SAL.exists():
        d = calcular(medir_de_nuevo)
        SAL.parent.mkdir(exist_ok=True)
        SAL.write_text(json.dumps(d, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
        return d
    return json.loads(SAL.read_text(encoding="utf-8"))


def rutas():
    import asyncio

    from starlette.requests import Request
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    async def api(r: Request):
        try:
            d = await asyncio.to_thread(leer, r.query_params.get("rehacer") == "1", r.query_params.get("medir") == "1")
            return JSONResponse(json.loads(json.dumps({"ok": True, **d}, default=float)))
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)
    return [Route("/api/pentagono/financiamiento-cero", api)]


if __name__ == "__main__":
    d = leer(True, True)
    print(json.dumps({k: d[k] for k in ("necesidad", "eva_total", "avisos")}, ensure_ascii=False, indent=1, default=float)[:3000])
    for x in d["escalera"]:
        print(f"{x['paso'][:70]:70s} {x['valor']/1e6:7.2f}")
    for x in d["interrelaciones"]:
        print("·", x["titulo"], "→", x["regla"])
