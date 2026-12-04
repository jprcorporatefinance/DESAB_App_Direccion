"""Conocimiento del CFO digital: datos reales del ERP, mercado y macro de hoy, modelos de proyección y la biblioteca de JPR.

Herramientas (todas de lectura; se registran en agentes/herramientas.py y las tienen todos los puestos):
  caja_real          saldos reales de Clarion por cuenta (caja, bancos en pesos y en dólares, comitentes, fondos a rendir,
                     valores en cartera, inversiones) a una fecha, con la composición y el tipo de cambio usado
  mercado_dolar      curva de dólar futuro de A3 contra la paridad de tasas, la paridad de inflaciones y el REM, con bandas y brecha
  mercado_granos     futuros de A3 (Rosario) por cereal, precios internacionales (Banco Mundial), lluvia y humedad de suelo por plaza
  macro_hoy          último dato de BCRA, INDEC, REM, riesgo país y dólares, con su variación de 12 meses
  proyecciones       lo que ya proyectan los modelos de la plataforma: caja, ventas (LightGBM/red con backtest), integrada (EVA),
                     riesgo macro (Montecarlo 10.000) y presupuesto, con su precisión medida
  posicion_financiera posición financiera óptima a una fecha (tesoreria/posicion_optima.py), historia de pesos y backtest
  fuentes_publicas   pizarra de Rosario, estimaciones GEA, REM y novedades del Boletín Oficial y rentas provinciales
  pantalla_tablero   el gráfico, la tabla o la foto que se mandó a analizar desde el Tablero (serie, período, contexto, pantallas)
  api_tablero        GET de sólo lectura a la API del Tablero (los mismos datos de la pantalla)
  conocimiento_jpr   pasajes de la biblioteca de JPR (RAG: Damodaran, Pereiro, Madden, Altman, Donaldson, Koller, trading, etc.)
Fuentes: réplica de Clarion (sólo lectura), datos/mercado.sqlite (BCRA, INDEC, REM, A3, Banco Mundial, clima), granos.sqlite,
salidas de motor_proyeccion, tesoreria y pentagono, y _rag_jpr/biblioteca2.db.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import pathlib
import sqlite3

RAIZ = pathlib.Path(__file__).resolve().parent.parent
RAG = RAIZ.parent / "_fuera_de_DESAB" / "LECTURA OBLIGADA (copia sacada de DESAB)" / "_rag_jpr"


def _r(x, n=2):
    return round(x, n) if isinstance(x, (int, float)) and not (isinstance(x, float) and math.isnan(x)) else x


def _json(rel: str):
    p = RAIZ / rel
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


# ------------------------------------------------------------------ mercado.sqlite
def _serie(sid: str, desde: str | None = None) -> list[tuple[str, float]]:
    c = sqlite3.connect(RAIZ / "datos" / "mercado.sqlite")
    try:
        q = "SELECT fecha, valor FROM series WHERE id=?" + (" AND fecha>=?" if desde else "") + " ORDER BY fecha"
        return c.execute(q, (sid, desde) if desde else (sid,)).fetchall()
    finally:
        c.close()


def _ult(sid: str):
    s = _serie(sid)
    return (s[-1][1], s[-1][0]) if s else (None, None)


def _hace(sid: str, dias: int = 365):
    s = _serie(sid)
    if not s:
        return None
    f0 = (dt.date.fromisoformat(s[-1][0][:10]) - dt.timedelta(days=dias)).isoformat()
    prev = [v for f, v in s if f[:10] <= f0]
    return prev[-1] if prev else None


# ------------------------------------------------------------------ 1. caja real
GRUPOS = [("1.1.01.01.001", "Efectivo en sucursales"), ("1.1.01.01.002.001", "Valores en cartera (cheques de terceros)"),
          ("1.1.01.01.002", "Tarjetas a cobrar"), ("1.1.01.01.003", "Certificados de granos (transitoria)"),
          ("1.1.01.01.004", "Remesas de granos (transitoria)"), ("1.1.01.01.006", "Remesas (transitoria)"),
          ("1.1.01.01.007", "Cajas de seguridad (dólares)"), ("1.1.01.02.001", "Bancos en pesos"), ("1.1.01.02.002", "Bancos en dólares"),
          ("1.1.01.02.003", "Cuentas comitentes en pesos"), ("1.1.01.02.004", "Cuentas comitentes en dólares"),
          ("1.1.01.03", "Fondos a rendir"), ("1.1.02", "Inversiones (FCI, bonos, plazos fijos)")]


def _grupo(cod: str) -> str:
    for p, n in GRUPOS:
        if cod.startswith(p):
            return n
    return "Otras disponibilidades"


def _en_dolares(cod: str, nombre: str) -> bool:
    return ("U$S" in nombre.upper()) or cod.startswith(("1.1.01.02.002", "1.1.01.02.004", "1.1.01.01.007"))


def _tc_bna(fecha: str) -> tuple[float | None, str | None]:
    J = _json("datos/tesoreria_multiescala/caja_multiescala.json") or {}
    tc = {k: v for k, v in (J.get("tc_bna") or {}).items() if k <= fecha and v}
    if tc:
        f = max(tc)
        return float(tc[f]), f"BNA divisa {f} (caja multiescala)"
    v, f = _ult("usd_oficial")
    return v, f"dólar oficial {f} (mercado.sqlite)"


def caja_real(ctx, fecha: str = "") -> dict:
    """Saldos reales de Clarion por cuenta al cierre de `fecha` (AAAA-MM-DD; vacío = hoy): apertura del ejercicio + movimientos."""
    from estados import erp
    from bancos import erp as B
    f = fecha or dt.date.today().isoformat()
    d = dt.date.fromisoformat(f)
    ini = dt.date(d.year if d.month >= 7 else d.year - 1, 7, 1).isoformat()
    sql = ("SELECT p.CodCuenta, MAX(p.Descripcion) d, ROUND(SUM(i.Debe-i.Haber),2) ars, ROUND(SUM(i.ImporteM2DB-i.ImporteM2CR),2) usd "
           "FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta "
           f"WHERE (p.CodCuenta LIKE '1.1.01%' OR p.CodCuenta LIKE '1.1.02%') AND i.Fecha BETWEEN '{ini}' AND '{f}' AND {B.FILT} "
           "GROUP BY 1 HAVING ABS(SUM(i.Debe-i.Haber))>1 OR ABS(SUM(i.ImporteM2DB-i.ImporteM2CR))>1 ORDER BY 1")
    r = erp.consultar(sql)
    tc, tc_src = _tc_bna(f)
    cuentas, grupos = [], {}
    for cod, nom, ars, usd in r["filas"]:
        cod, nom, ars, usd = str(cod), str(nom or "").strip(), float(ars or 0), float(usd or 0)
        dol = _en_dolares(cod, nom)
        v = usd if dol else (ars / tc if tc else None)
        g = _grupo(cod)
        cuentas.append({"cuenta": cod, "nombre": nom, "grupo": g, "moneda": "USD" if dol else "ARS",
                        "saldo_ars": _r(ars), "saldo_usd_libros": _r(usd), "saldo_usd": _r(v)})
        x = grupos.setdefault(g, {"grupo": g, "usd": 0.0, "ars_pesos": 0.0, "cuentas": 0})
        x["usd"] += v or 0
        x["ars_pesos"] += 0 if dol else ars
        x["cuentas"] += 1
    gl = sorted(grupos.values(), key=lambda z: -abs(z["usd"]))
    for z in gl:
        z["usd"], z["ars_pesos"] = _r(z["usd"]), _r(z["ars_pesos"])
    liquidos = {"Efectivo en sucursales", "Cajas de seguridad (dólares)", "Bancos en pesos", "Bancos en dólares",
                "Cuentas comitentes en pesos", "Cuentas comitentes en dólares", "Inversiones (FCI, bonos, plazos fijos)"}
    tot = lambda pred: _r(sum(z["usd"] for z in gl if pred(z["grupo"])))  # noqa: E731
    return {"fecha": f, "fuente": "Clarion (réplica de sólo lectura): mayor de cuentas 1.1.01 y 1.1.02, apertura del ejercicio + movimientos, "
                                  "asientos en estado 2 y 4 sin cierres",
            "tipo_de_cambio": {"valor": tc, "fuente": tc_src,
                               "regla": "cuentas en pesos: saldo $ ÷ TC; cuentas en dólares (U$S, cajas de seguridad, comitentes U$S): saldo en USD del libro"},
            "totales_usd": {"liquidez_inmediata": tot(lambda g: g in liquidos),
                            "cheques_y_tarjetas_a_cobrar": tot(lambda g: g in ("Valores en cartera (cheques de terceros)", "Tarjetas a cobrar")),
                            "fondos_a_rendir": tot(lambda g: g == "Fondos a rendir"),
                            "transitorias_granos": tot(lambda g: "transitoria" in g), "total_disponibilidades": tot(lambda g: True)},
            "por_grupo": gl, "por_cuenta": [c for c in cuentas if abs(c["saldo_usd"] or 0) >= 500],
            "cuentas_chicas_omitidas": sum(1 for c in cuentas if abs(c["saldo_usd"] or 0) < 500),
            "notas": ["Saldo contable de libros: puede diferir del extracto por partidas en tránsito o sin conciliar (ver Conciliación).",
                      "Las cuentas transitorias de granos (certificados, remesas) no son liquidez: compensan entre pesos y dólares.",
                      "Un saldo negativo en una cuenta bancaria es descubierto en libros."]}


# ------------------------------------------------------------------ 2. dólar
def mercado_dolar(ctx) -> dict:
    """Curva del dólar futuro (A3) contra la paridad de tasas, la paridad de inflaciones y el REM."""
    from granos import mercado as GM
    D = GM.dolar()
    spot, f_spot = _ult("bcra_tc_mayorista")
    tamar, f_tamar = _ult("bcra_tamar")
    badlar, f_badlar = _ult("bcra_badlar")
    i_ars = (tamar or badlar or 0) / 100
    try:
        from pentagono import manual as MA
        fed = MA._fred("DFF")
        fed_v, fed_f = float(fed.dropna().iloc[-1]) / 100, str(fed.dropna().index[-1])[:10]
    except Exception:  # noqa: BLE001
        fed_v, fed_f = 0.0425, "supuesto (FRED no respondió)"
    infl_m, f_im = _ult("bcra_inflacion_mensual")
    rem_inf, f_ri = _ult("bcra_rem_inflacion_12m")
    cpi = _serie("cpi_usa")
    pi_us = (cpi[-1][1] / cpi[-13][1] - 1) if len(cpi) > 13 else 0.03
    pi_ar_12 = (rem_inf / 100) if rem_inf else (((1 + infl_m / 100) ** 12 - 1) if infl_m else None)
    rem_tc, f_rem_tc = _ult("rem_tc_12m")
    rem_p10, _ = _ult("rem_tc_12m_p10")
    rem_p90, _ = _ult("rem_tc_12m_p90")
    banda_inf, _ = _ult("bcra_banda_inferior")
    banda_sup, f_banda = _ult("bcra_banda_superior")
    ccl, _ = _ult("usd_ccl")
    mep, _ = _ult("usd_mep")
    of, f_of = _ult("usd_oficial")
    S = spot or D.get("contado_implicito")
    filas = []
    for c in D.get("curva", []):
        dias = c.get("dias") or 0
        if dias <= 0:
            continue
        F = c["ajuste"]
        f_tasas = S * (1 + i_ars * dias / 365) / (1 + fed_v * dias / 360)
        f_ppp = S * ((1 + pi_ar_12) / (1 + pi_us)) ** (dias / 365) if pi_ar_12 is not None else None
        f_rem = S * (rem_tc / S) ** (dias / 365) if rem_tc else None
        filas.append({"contrato": c["simbolo"], "vence": c["vence"], "dias": dias, "futuro": _r(F),
                      "devaluacion_implicita_acum": _r(F / S - 1, 4), "tna_implicita": _r(c.get("tna"), 4),
                      "paridad_tasas": _r(f_tasas), "futuro_vs_paridad_tasas": _r(F / f_tasas - 1, 4),
                      "paridad_inflacion": _r(f_ppp), "futuro_vs_paridad_inflacion": _r(F / f_ppp - 1, 4) if f_ppp else None,
                      "rem_interpolado": _r(f_rem), "futuro_vs_rem": _r(F / f_rem - 1, 4) if f_rem else None,
                      "interes_abierto": c.get("interes_abierto")})
    return {"fecha_curva": D.get("fecha"), "contado": {"A3500_mayorista": spot, "fecha": f_spot, "contado_implicito_A3": _r(D.get("contado_implicito"))},
            "insumos": {"tasa_pesos_TNA": i_ars, "fuente_tasa_pesos": f"TAMAR {f_tamar}" if tamar else f"BADLAR {f_badlar}",
                        "tasa_usd_fed_funds": fed_v, "fecha_fed": fed_f,
                        "inflacion_ar_12m_esperada": pi_ar_12, "fuente_inflacion_ar": f"REM inflación 12 m {f_ri}" if rem_inf else f"inflación mensual {f_im} anualizada",
                        "inflacion_us_12m": _r(pi_us, 4), "rem_tc_12m": rem_tc, "rem_p10": rem_p10, "rem_p90": rem_p90, "rem_fecha": f_rem_tc,
                        "banda_cambiaria": {"inferior": banda_inf, "superior": banda_sup, "fecha": f_banda},
                        "brecha": {"oficial": of, "mep": mep, "ccl": ccl, "brecha_ccl": _r(ccl / of - 1, 4) if ccl and of else None, "fecha": f_of}},
            "curva": filas,
            "formulas": {"paridad_tasas": "S × (1 + i$ × d/365) ÷ (1 + iUSD × d/360): lo que debería valer el futuro si da igual hacer pesos a tasa o dólares",
                         "paridad_inflacion": "S × [(1 + π AR) ÷ (1 + π EE. UU.)]^(d/365): mantiene el tipo de cambio real",
                         "rem": "S × (TC REM 12 m ÷ S)^(d/365): expectativa de los analistas, interpolada",
                         "lectura": ("Futuro < paridad de tasas: hacer pesos a tasa rinde más que la devaluación que paga el mercado (carry a favor, "
                                     "cubrirse es barato). Futuro > REM: el mercado paga más devaluación que la que esperan los analistas "
                                     "(cubrirse es caro o hay prima de riesgo).")},
            "fuentes": "A3 Mercados (ajustes), BCRA (A3500, TAMAR/BADLAR, inflación, REM, bandas), FRED (Fed funds), BLS (CPI), dolarapi (MEP/CCL)"}


# ------------------------------------------------------------------ 3. granos
def mercado_granos(ctx) -> dict:
    """Futuros de A3 por cereal, precios internacionales y clima de las plazas."""
    from granos import mercado as GM
    curvas = {}
    for k in ("Soja", "Maiz", "Trigo", "Girasol"):
        try:
            c = GM.curva(k)
            if c:
                curvas[k] = [{"posicion": x["simbolo"], "usd_t": x["ajuste"], "interes_abierto": x.get("interes_abierto")} for x in c[:8]]
        except Exception:  # noqa: BLE001
            pass
    wb = {}
    for k in ("wb_soja", "wb_maiz", "wb_trigo", "wb_urea", "wb_dap", "wb_brent"):
        v, f = _ult(k)
        a = _hace(k)
        wb[k[3:]] = {"usd_t": _r(v), "mes": f, "var_12m": _r(v / a - 1, 4) if v and a else None}
    clima = {}
    hoy = dt.date.today()
    for p in ("Arias", "Chovet", "General Villegas", "Marcos Juárez", "Piedritas", "Rufino", "Teodelina", "Venado Tuerto", "Villa Dolores"):
        ll = _serie(f"clima_lluvia:{p}", (hoy - dt.timedelta(days=30)).isoformat())
        su = _ult(f"suelo_0_28:{p}")
        pr = _serie(f"clima_pronostico:{p}")
        clima[p] = {"lluvia_30d_mm": _r(sum(v for _, v in ll), 1), "humedad_suelo_0_28": _r(su[0], 3), "pronostico_7d_mm": _r(sum(v for _, v in pr), 1)}
    return {"futuros_a3_rosario": curvas, "internacional_banco_mundial": wb, "clima_plazas": clima,
            "fuentes": "A3 Mercados (ajustes Rosario), Banco Mundial Pink Sheet, Open-Meteo (lluvia, humedad de suelo, pronóstico)",
            "nota": "Para la posición propia de granos (contratos, canje, cobertura) usá posicion_granos."}


# ------------------------------------------------------------------ 4. macro de hoy
MACRO = [("bcra_tc_mayorista", "Dólar mayorista A3500"), ("usd_ccl", "Dólar CCL"), ("usd_mep", "Dólar MEP"),
         ("bcra_banda_superior", "Banda cambiaria superior"), ("bcra_banda_inferior", "Banda cambiaria inferior"),
         ("bcra_reservas", "Reservas BCRA (M USD)"), ("bcra_tamar", "TAMAR (TNA %)"), ("bcra_badlar", "BADLAR (TNA %)"),
         ("bcra_tasa_documentos", "Tasa de documentos (TNA %)"), ("bcra_inflacion_mensual", "Inflación mensual (%)"),
         ("bcra_inflacion_ia", "Inflación interanual (%)"), ("bcra_rem_inflacion_12m", "REM inflación 12 m (%)"),
         ("rem_tc_12m", "REM dólar a 12 m"), ("riesgo_pais", "Riesgo país (pb)"), ("bcra_itcrm", "Tipo de cambio real multilateral"),
         ("bcra_prestamos_privados", "Préstamos al sector privado"), ("indec_emae", "EMAE"), ("indec_emae_agro", "EMAE agro"),
         ("indec_ipi_agroquimicos", "IPI agroquímicos"), ("indec_expo_primarios", "Exportaciones primarias"),
         ("indec_salarios", "Índice de salarios"), ("cpi_usa", "CPI EE. UU.")]


def macro_hoy(ctx) -> dict:
    out = []
    for sid, nom in MACRO:
        v, f = _ult(sid)
        a = _hace(sid)
        out.append({"serie": nom, "valor": _r(v, 4), "fecha": f, "hace_12_meses": _r(a, 4),
                    "var_12m": _r(v / a - 1, 4) if v and a and sid not in ("riesgo_pais",) and "tasa" not in nom.lower() and "%" not in nom else None})
    return {"series": out, "fuentes": "BCRA (API de estadísticas v4), INDEC, REM, A3, dolarapi, BLS", "nota": "Para la historia por ejercicio usá macro_historia."}


# ------------------------------------------------------------------ 5. proyecciones
def _resumir(x, n=1200):
    s = json.dumps(x, ensure_ascii=False, default=str)
    return json.loads(s) if len(s) <= n else s[:n] + "…"


def proyecciones(ctx, tipo: str = "todas") -> dict:
    """Lo que proyectan los modelos de la plataforma, con su precisión."""
    out = {}
    if tipo in ("todas", "ventas"):
        R = _json("motor_proyeccion/datos/fase4/resumen.json") or {}
        out["ventas"] = {"generado": R.get("generado"), "datos_hasta": R.get("datos_hasta"), "modelo_adoptado": R.get("adoptado"),
                         "pronostico_12m_total_usd": R.get("pronostico_12m_total"), "ej27_usd": R.get("ej27"),
                         "ultimos_12m_reales_usd": R.get("ultimos_12m_reales"),
                         "precision_backtest": [m for m in (R.get("medias") or []) if m.get("nivel") in ("total", "empresa", "plaza")][:8],
                         "montecarlo": R.get("montecarlo"),
                         "metodo": "Motor de proyección F4: candidatos ingenuo, ETS, LightGBM global, red neuronal; se adopta el que mejora el backtest "
                                   "walk-forward (MASE, WAPE, cobertura p10–p90) en 5 orígenes."}
    if tipo in ("todas", "caja"):
        J = _json("datos/tesoreria_multiescala/caja_multiescala.json") or {}
        P = _json("datos/tesoreria_pronostico/resumen.json")
        out["caja"] = {"ultimo_real": J.get("ultimo_real"), "minimo_proyectado": (J.get("causal") or {}).get("minimo"),
                       "dias_bajo_caja_minima": (J.get("causal") or {}).get("dias_bajo_minimo"),
                       "proyecciones_congeladas": J.get("proyecciones_congeladas"),
                       "pronostico_red_walk_forward": _resumir(P, 1500) if P else None,
                       "nota": "Saldos por mes en USD: posicion_caja (caja_multiescala). Este resumen da el mínimo, los días bajo caja mínima y la precisión del pronóstico."}
    if tipo in ("todas", "integrada"):
        I = _json("motor_proyeccion/datos/fase6/indicadores.json") or {}
        out["integrada"] = {"hasta": I.get("hasta"), "presupuesto": _resumir(I.get("presupuesto"), 1500),
                            "control_oficial": I.get("control_oficial"), "calibracion": _resumir(I.get("calibracion_proyectado"), 800),
                            "nota": "Motor de proyección integrada F5–F6: tres estados que cierran al centavo y medición oficial de EVA proyectada."}
    if tipo in ("todas", "riesgo"):
        Rk = _json("pentagono/datos/manual/riesgo.json") or {}
        out["riesgo_macro"] = {"generado": Rk.get("generado"), "simulaciones": Rk.get("n"), "exposiciones": Rk.get("exposiciones"),
                               "eva_12m_percentiles": Rk.get("sim"), "escenarios": Rk.get("escenarios"), "metodo": (Rk.get("metodo") or "")[:600]}
    if tipo in ("todas", "cobertura"):
        C = _json("pentagono/datos/manual/cobertura.json") or {}
        out["cobertura_dolar"] = {"hoy": C.get("hoy"), "resultado_historico_por_ejercicio": [
            {k: e.get(k) for k in ("ej", "tipo", "resultado", "res", "rendimiento", "costo") if k in e} for e in (C.get("ejercicios") or [])],
            "metodo": C.get("metodo")}
    return out


# ------------------------------------------------------------------ 6. biblioteca de JPR
def conocimiento_jpr(ctx, consulta: str, k: int = 6, libro: str = "") -> dict:
    """Busca en la biblioteca RAG de JPR (BM25 sobre los libros y notas). El corpus es mayormente en inglés técnico."""
    import importlib.util
    p = RAG / "buscar.py"
    if not p.exists():
        return {"error": f"No encuentro la biblioteca en {RAG}."}
    spec = importlib.util.spec_from_file_location("buscar_jpr", p)
    B = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(B)
    c = B.abrir()
    try:
        res, q = B.buscar(c, consulta, max(1, min(int(k or 6), 10)), libro or None, None, 2)
    finally:
        c.close()
    return {"consulta": consulta, "pasajes": [{"libro": r[4], "autor": r[5], "tema": r[6], "pagina": r[1], "doc_id": r[0],
                                               "texto": r[3][:1400]} for r in res],
            "como_usar": ("Citá libro y página. Consultá en inglés técnico (p. ej. 'interest rate parity forward premium', "
                          "'working capital financing seasonal', 'hedging basis risk grain merchandising'). Para leer más de una página, "
                          "pedí otra búsqueda más específica.")}


# ------------------------------------------------------------------ 7. fuentes públicas del agro y novedades normativas
NOVEDADES_DB = RAIZ.parent / "desab-legislacion-mcp" / "indices" / "novedades.db"


def fuentes_publicas(ctx, que: str = "todas", dias: int = 30) -> dict:
    """Pizarra de Rosario (con historia), estimaciones GEA de la Bolsa de Rosario, REM (consultoras privadas) y novedades del
    Boletín Oficial y de rentas provinciales que tocan a DESAB. Refresca lo público si está viejo."""
    from mercado import publicas as PB
    out = {}
    hoy = dt.date.today()
    if que in ("todas", "pizarra"):
        ult = _serie("cac_pizarra_usd:Soja")
        if not ult or ult[-1][0] < (hoy - dt.timedelta(days=1)).isoformat():
            try:
                PB.pizarra_rosario()
            except Exception as e:  # noqa: BLE001
                out["pizarra_error"] = str(e)
        hist = {}
        for g in ("Soja", "Maiz", "Trigo", "Girasol", "Sorgo"):
            sr = _serie(f"cac_pizarra_usd:{g}", (hoy - dt.timedelta(days=int(dias or 30))).isoformat())
            if sr:
                hist[g] = {"ultimo": sr[-1][1], "fecha": sr[-1][0], "primero_del_periodo": sr[0][1], "desde": sr[0][0],
                           "var": _r(sr[-1][1] / sr[0][1] - 1, 4) if sr[0][1] else None, "dias_con_dato": len(sr)}
        out["pizarra_rosario_usd_t"] = hist
        out["pizarra_nota"] = ("Cámara Arbitral de Rosario: $/t contado, entrega inmediata, zona Rosario; US$ al BNA comprador. "
                               "La historia se arma con cada consulta diaria (empezó el 25/11/2026). Para la base contra el futuro, comparar con mercado_granos.")
    if que in ("todas", "gea"):
        G = PB.leer_gea()
        if not G or G.get("bajado", "") < (hoy - dt.timedelta(days=3)).isoformat():
            try:
                G = PB.gea_estimaciones()
            except Exception as e:  # noqa: BLE001
                out["gea_error"] = str(e)
        out["estimaciones_gea_bcr"] = {k: G.get(k) for k in ("bajado", "cultivos", "informe", "nota", "fuente")} if G else None
    if que in ("todas", "privadas"):
        rem = {k: _ult(k) for k in ("rem_tc_12m", "rem_tc_12m_p10", "rem_tc_12m_p90", "bcra_rem_inflacion_12m")}
        out["proyecciones_privadas"] = {
            "rem_bcra": {k: {"valor": v[0], "fecha": v[1]} for k, v in rem.items()},
            "nota": ("El REM es la mediana de ~40 consultoras y bancos privados que releva el BCRA (p10–p90 = dispersión entre ellos). "
                     "Las estimaciones GEA son de la Bolsa de Comercio de Rosario. La Bolsa de Cereales de Buenos Aires no permite "
                     "la descarga automática.")}
    if que in ("todas", "normativa"):
        if NOVEDADES_DB.exists():
            c = sqlite3.connect(f"file:{NOVEDADES_DB}?mode=ro", uri=True)
            try:
                desde = (hoy - dt.timedelta(days=int(dias or 30))).isoformat()
                filas = c.execute("""SELECT coalesce(fecha_publicacion, fecha_detectada) f, origen, dominio, titulo, url FROM novedades
                                     WHERE relevante=1 AND coalesce(fecha_publicacion, fecha_detectada) >= ? ORDER BY 1 DESC LIMIT ?""",
                                  (desde, 18 if que == "todas" else 45)).fetchall()
                ult = c.execute("SELECT max(fecha_publicacion) FROM novedades WHERE tipo='aviso_bo'").fetchone()[0]
            finally:
                c.close()
            out["novedades_normativas"] = {"boletin_leido_hasta": ult, "desde": desde,
                                           "items": [{"fecha": f, "origen": o, "dominio": d, "titulo": (t or "")[:150], "url": u} for f, o, d, t, u in filas],
                                           "nota": ("Boletín Oficial (1.ª sección), normas de Buenos Aires y Rentas Córdoba, filtrado por impuestos, "
                                                    "sociedades, normas contables y agro/mercado (derechos de exportación, SAGyP, SENASA, INASE, "
                                                    "energía, cambios). Para el texto y la vigencia usá legislacion_leer / legislacion_vigencia. "
                                                    "Se actualiza con desab-legislacion-mcp/boletin.py.")}
    return out


# ------------------------------------------------------------------ 8. posición financiera óptima
def posicion_financiera(ctx, hasta: str = "", parte: str = "optimo") -> dict:
    """Posición financiera óptima a una fecha (por defecto 90 días), historia de los pesos de DESAB y backtest de la regla."""
    from tesoreria import posicion_historia as PH
    from tesoreria import posicion_optima as PO
    if parte == "integrado":                      # una sola decisión para valor, liquidez, solvencia y riesgo (pentagono/optimo_integrado.py)
        from pentagono import optimo_integrado as OI
        o = OI.leer()
        return {k: o.get(k) for k in ("generado", "ultimo_real", "horizonte", "parametros", "entradas", "valor", "decision", "solvencia", "riesgo",
                                      "precios_sombra", "frontera")} | {"liquidez": {k: v for k, v in (o.get("liquidez") or {}).items() if k != "saldo"},
                                                                        "formula": "max Σ(EVA−costo)·x − costo de línea/descubierto + E[R] + λ·CVaR5 %(R), s. a. caja ≥ mínima + zα·σ cada día, "
                                                                                   "deuda ≤ 3,1·EBITDA, Z″ ≥ piso en cada escenario; ver pentagono/optimo_integrado.py"}
    if parte == "historia":
        H = PH.leer()
        return {k: H[k] for k in ("por_ejercicio", "total_desde_EJ15", "carry_mercado", "ultimo_mes", "metodo")}
    if parte == "backtest":
        return PO.backtest_cache()
    if parte == "seguimiento":                    # pronósticos anteriores del modelo contra lo que pasó: su error medido
        return PO.seguimiento()
    if parte == "modelo":
        from tesoreria import modelo_posicion as MP
        M = MP.construir()
        return {x: M[x] for x in ("hoy", "hasta", "reglas", "variables", "fuentes", "devaluacion", "al_horizonte", "posicion", "roic", "macro_correlaciones")}
    if parte == "cambiaria":
        from tesoreria import posicion_cambiaria as PC
        C = PC.medir(hasta or None)
        return {k: C[k] for k in C if k != "cuentas"}
    o = PO.leer(hasta or None)
    claves = ("hoy", "hasta", "dias", "liquidez_hoy", "necesidades", "reparto", "mercado", "datos_diarios", "devaluacion",
              "alternativas_financieras", "optimizacion", "sensibilidad_aversion_al_riesgo", "alternativas_operativas", "costos")
    out = {k: o.get(k) for k in claves}
    out["como_se_lee"] = ("Todo en USD al horizonte. devaluacion: fuentes a 3 meses con su peso (inversa del error walk-forward), "
                          "probabilidad de salto (riesgo político y cambiario), percentiles al horizonte. alternativas_financieras: "
                          "esperado, p5 y CVaR5 de cada instrumento. optimizacion: mezcla actual vs óptima con E − λ·CVaR5 y costos de moverse. "
                          "Para el método completo: tesoreria/posicion_optima.py. Para la historia de DESAB: parte='historia'; para el backtest: parte='backtest'.")
    return out


# ------------------------------------------------------------------ 9. la pantalla del Tablero (gráfico, tabla o foto que se mandó a analizar)
PANTALLAS = RAIZ / "datos" / "agentes" / "pantallas"


def _corrida_raiz(cid: int) -> int:
    from . import almacen as A
    vistos = set()
    while cid and cid not in vistos:
        vistos.add(cid)
        f = A.filas("SELECT padre FROM corridas WHERE id=?", (cid,))
        if not f or not f[0]["padre"]:
            return cid
        cid = int(f[0]["padre"])
    return cid


def pantalla_tablero(ctx) -> dict:
    """Lo que la persona mandó a analizar desde el Tablero: ruta, título, subtítulo (medida · unidad · período), la serie de
    datos del gráfico o las filas de la tabla, las cifras de la pantalla y los pedidos a la API que la armaron."""
    raiz = _corrida_raiz(int(ctx["corrida"]))
    f = PANTALLAS / f"{raiz}.json"
    if not f.exists():
        return {"error": "Esta corrida no viene de un gráfico, tabla o foto del Tablero.", "corrida_raiz": raiz}
    d = json.loads(f.read_text(encoding="utf-8"))
    d.pop("imagen", None)
    d["corrida_raiz"] = raiz
    d["apis_conocidas"] = _apis_conocidas()
    d["pantallas_app"] = _pantallas_app()
    d["como_usar"] = ("La serie es la que dibuja el gráfico (los números son datos de la app, citables con su período). Para la "
                      "composición, la historia o el detalle, pedí los mismos datos con api_tablero(ruta) usando las rutas de «apis», y "
                      "cruzalos con historia_ejercicios, porque_roic, macro_historia, mercado_dolar, posicion_financiera, legislación y "
                      "conocimiento_jpr. Si es una foto: la imagen sólo sirve para saber qué pantalla es; los números salen de la app.")
    return d


_APIS = None
_PANT = None


def _pantallas_app() -> dict:
    """Todas las pantallas del Tablero {ruta: título}, sacadas del código (menú y rutas; M('x') = plataforma embebida #/m/x).
    Sirve para identificar la pantalla de una foto y para citar con link [título](#/ruta)."""
    global _PANT
    if _PANT is None:
        import re
        t = "".join(p.read_text(encoding="utf-8") for p in sorted((RAIZ / "pentagono" / "web").glob("*.js")) if p.name != "cfo.js")
        out = {}
        for m_, r, ti in re.findall(r"\[\s*(M\()?'([a-z0-9][a-z0-9/_\-]*)'\)?\s*,\s*'([^']{3,70})'", t):
            k = ("m/" if m_ else "") + r
            if k not in out and not r.startswith(("g-", "http")) and r not in ("serie", "ej", "dos", "m36"):
                out[k] = ti
        _PANT = out
    return _PANT


def _apis_conocidas() -> dict:
    """Rutas de datos que usan las pantallas del Tablero (sacadas del código de cada pantalla), para leer gráficos relacionados."""
    global _APIS
    if _APIS is None:
        import re
        out = {}
        for f in sorted((RAIZ / "pentagono" / "web").glob("*.js")) + sorted((RAIZ / "static" / "vistas").glob("*.js")):
            try:
                t = f.read_text(encoding="utf-8")
            except Exception:  # noqa: BLE001
                continue
            rs = sorted({m.split("?")[0].split("${")[0].rstrip("/") for m in re.findall(r"['\"`](/api/[a-z0-9_\-/]+[^'\"`\s]*)", t)
                         if not m.startswith(("/api/agentes", "/api/acceso"))})
            if rs:
                out[f.name] = [x for x in rs if len(x) > 5][:60]
        _APIS = out
    return _APIS


# ------------------------------------------------------------------ 10. valuación y solvencia OFICIAL (fase 5, valuacion/datos/valor_solvencia.json)
VALUACION_VIEJA = ("/api/valuacion/apv", "/api/valuacion/cfroi")


def valuacion_oficial(ctx, parte: str = "resumen") -> dict:
    """Valuación y solvencia oficiales de DESAB: Ku 17,72 % (costo de oportunidad, valúa) vs costo efectivo 4,97 % (mide el EVA), APV de
    mercado sin DLOM (status quo, plan, óptimo), Damodaran FCFF, CFROI de Madden a la tasa real oficial, calidad de utilidades, Altman Z″,
    Merton y Donaldson. Es la misma fuente que #/plan-valor y los endpoints /api/valuacion/resumen, tasas, apv_mercado, cfroi_madden."""
    d = _json("valuacion/datos/valor_solvencia.json")
    if not d:
        return {"error": "No está valuacion/datos/valor_solvencia.json (correr python -X utf8 -m valuacion.valor_solvencia)."}
    base = {"generado": d.get("generado"), "unidad": d.get("unidad"), "pantalla": "#/plan-valor",
            "regla": "Ku 17,72 % valúa (costo de oportunidad con primas de tamaño e iliquidez, sin DLOM aparte); el costo efectivo 4,97 % mide el EVA. "
                     "/api/valuacion/apv (λ sobre EMBI, βu 0,80, DLOM de Finnerty) es el MÉTODO ANTERIOR: sólo como contraste rotulado."}
    if parte == "resumen":
        return {**base, "lectura": d.get("lectura"), "apv": d.get("apv"), "decisiones": d.get("decisiones"), "sensibilidad": d.get("sensibilidad"),
                "tasas_clave": {k: (d.get("tasas") or {}).get(k) for k in ("efectivo", "por_que_no_se_mezclan")} | {
                    "mercado": {k: v for k, v in ((d.get("tasas") or {}).get("mercado") or {}).items() if k in ("ku", "ku_real", "ke_dueno", "ke", "kd", "resumen", "primas")},
                    "dueno_no_diversificado": {k: v for k, v in ((d.get("tasas") or {}).get("beta_total") or {}).items() if k in ("ke_dueno", "beta_total_u", "beta_total_l")}}}
    if parte in ("tasas", "damodaran", "cfroi", "calidad", "donaldson", "apv"):
        return {**base, parte: d.get(parte), **({"sensibilidad": d.get("sensibilidad")} if parte == "apv" else {})}
    if parte in ("altman", "merton", "solvencia"):
        return {**base, "altman": d.get("altman"), "donaldson": {k: (d.get("donaldson") or {}).get(k) for k in ("techo", "limites", "escenarios")}}
    return {"error": "parte: resumen, tasas, apv, damodaran, cfroi, calidad, altman, donaldson."}


def _resumir_api(x, prof=0):
    """Achica respuestas grandes de la API sin perder la forma: listas largas → primeras y últimas filas con el total."""
    if isinstance(x, dict):
        return {k: _resumir_api(v, prof + 1) for k, v in x.items()}
    if isinstance(x, list):
        n = len(x)
        if n > 40:
            return [_resumir_api(v, prof + 1) for v in x[:24]] + [f"… {n - 36} filas más …"] + [_resumir_api(v, prof + 1) for v in x[-12:]]
        return [_resumir_api(v, prof + 1) for v in x]
    if isinstance(x, float):
        return _r(x, 6)
    return x


def _bajar(d, campo: str):
    """«resultados.lineas.3» → d['resultados']['lineas'][3]."""
    for k in [x for x in (campo or "").split(".") if x]:
        if isinstance(d, list):
            d = d[int(k)]
        elif isinstance(d, dict):
            if k not in d:
                raise KeyError(f"No existe «{k}»; claves: {', '.join(list(d)[:40])}")
            d = d[k]
        else:
            raise KeyError(f"«{k}» no se puede abrir: es un valor.")
    return d


def _indice(d) -> dict:
    """Claves de primer y segundo nivel con su tamaño, para elegir qué abrir."""
    def tam(v):
        return len(json.dumps(v, ensure_ascii=False, default=str))
    if isinstance(d, dict):
        return {k: ({"filas": len(v), "caracteres": tam(v)} if isinstance(v, list) else
                    {"claves": list(v)[:25], "caracteres": tam(v)} if isinstance(v, dict) else v) for k, v in d.items()}
    if isinstance(d, list):
        return {"filas": len(d), "primera": d[0] if d else None}
    return {"valor": d}


_MODS = None


def _modulos_acceso() -> set:
    """Módulos que existen en los perfiles de acceso de la plataforma (acceso.PERFILES_BASE + perfiles nuevos del catálogo)."""
    global _MODS
    if _MODS is None:
        import acceso
        from organizacion import catalogo as K
        _MODS = set()
        for _n, perms in {**getattr(acceso, "PERFILES_BASE", {}), **K.PERFILES_NUEVOS}.values():
            _MODS |= set(perms)
    return _MODS


def api_tablero(ctx, ruta: str, campo: str = "") -> dict:
    """GET de sólo lectura a la API del Tablero en esta computadora (los mismos datos que dibuja la pantalla)."""
    import os
    import urllib.parse
    import urllib.request
    r = (ruta or "").strip()
    u = urllib.parse.urlsplit(r)
    camino = u.path
    if not camino.startswith(("/api/", "/cierre-app/api/")) or ".." in camino or camino.startswith("/api/agentes") or camino.startswith("/api/acceso"):
        return {"error": "Sólo rutas de datos /api/… del Tablero o /cierre-app/api/… de la app de cierre (no /api/agentes ni /api/acceso)."}
    if camino.endswith((".xlsx", ".pdf", ".csv", ".docx")):
        return {"error": "Es una descarga; pedí la ruta JSON de la misma pantalla."}
    # perfil del puesto: la ruta /api/<módulo>/… exige que el puesto vea ese módulo; lo que no es un módulo es del Tablero de la Dirección
    seg = "cierre" if camino.startswith("/cierre-app/") else (camino.split("/") + ["", "", ""])[2]
    if seg in ("usuarios", "perfiles", "acceso", "agentes"):
        return {"error": "Esa ruta es de seguridad o de usuarios: no se lee desde los agentes."}
    if ctx and ctx.get("agente"):
        from . import herramientas as H
        mod = seg if seg in _modulos_acceso() else "direccion"
        if not H._permitido(ctx["agente"], mod):
            return {"error": f"Tu puesto no ve el módulo «{mod}» (perfil de acceso). Pedile el dato al puesto que lo ve o delegá."}
    puerto = os.environ.get("DESAB_APP_PUERTO", "8796")
    url = f"http://127.0.0.1:{puerto}{camino}" + (f"?{u.query}" if u.query else "")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": "application/json"}), timeout=120) as resp:
            d = json.loads(resp.read().decode("utf-8"))
    except Exception as e:  # noqa: BLE001
        return {"error": f"No pude leer {camino}: {type(e).__name__}: {e}"}
    rq = camino + (f"?{u.query}" if u.query else "")
    vieja = camino.startswith(VALUACION_VIEJA)
    try:
        d = _bajar(d, campo)
    except (KeyError, ValueError, IndexError) as e:
        return {"ruta": rq, "error": str(e)}
    r = _resumir_api(d)
    if len(json.dumps(r, ensure_ascii=False, default=str)) > 12000:      # grande: el índice para pedir la parte que hace falta
        return {"ruta": rq, "campo": campo, "aviso": "Respuesta grande: pedí la parte que necesitás con campo (p. ej. «lineas» o «resultados.0»).",
                "indice": _indice(d), **({"METODO_ANTERIOR": AVISO_VIEJA} if vieja else {})}
    return {"ruta": rq, "campo": campo, "datos": r, **({"METODO_ANTERIOR": AVISO_VIEJA} if vieja else {})}


AVISO_VIEJA = ("NO OFICIAL: motor de valuación anterior (APV con λ sobre el EMBI, βu 0,80 y DLOM; o la tasa propia del CFROI). Para valuar usá "
               "valuacion_oficial (Ku 17,72 %, APV de mercado sin DLOM); esto sólo sirve como contraste rotulado «método anterior».")


ESQUEMAS = {
    "posicion_financiera": ("Posición financiera óptima de DESAB a una fecha (pesos, dólares, FCI, plazo fijo, dólar sintético con futuro, "
                            "y alternativas operativas: pagar Corteva, tasa 0, mercadería, crédito a clientes, SGR, bienes de uso). Modelo "
                            "determinístico (liquidez real, pesos que se necesitan según la caja diaria, colchón por el error de la proyección, "
                            "tasas, futuro, REM, costos) + estocástico (devaluación entrenada con la historia 2014→hoy, riesgo de salto político, "
                            "20.000 escenarios). parte='historia': desde cuándo y cuánto costó estar en pesos; parte='backtest': cómo le fue a la regla; parte='cambiaria' (hasta = fecha del balance): posición del balance en dólares, atada al dólar y en pesos, sensibilidad a la devaluación y remedición; parte='integrado': el óptimo integrado (palancas, línea, dólares, cobertura y garantía decididos juntos maximizando EVA − λ·CVaR con liquidez, deuda/EBITDA y Z″ como restricciones; precios sombra de cada restricción y frontera); parte='modelo': las tres reglas de calce (R1 calce total: cobrar USD + mercadería ≥ deudas en USD, R2 mercadería ≥ deuda USD, R3 pesos cubiertos según el modelo), las variables con su peso y el ROIC repetible y no repetible por causa, hoy y con la propuesta; parte='seguimiento': los pronósticos anteriores del modelo contra lo que pasó (su error medido).",
                            {"hasta": {"type": "string", "description": "AAAA-MM-DD; vacío = 90 días."},
                             "parte": {"type": "string", "enum": ["optimo", "historia", "backtest", "cambiaria", "modelo", "seguimiento"]}}, ["hasta", "parte"]),
    "pantalla_tablero": ("Lo que la persona mandó a analizar desde el Tablero de la Dirección (gráfico, tabla o foto): ruta, título, "
                         "medida · unidad · período, la serie de datos que dibuja, las cifras de la pantalla, los pedidos a la API que la "
                         "armaron y la lista de pantallas. Usala PRIMERO cuando la tarea diga que viene de un gráfico, tabla o foto del Tablero.", {}, []),
    "valuacion_oficial": ("Valuación y solvencia OFICIALES de DESAB (fase 5, #/plan-valor): Ku 17,72 % que valúa vs costo efectivo 4,97 % que mide el EVA, "
                          "APV de mercado sin DLOM (status quo, plan «Quince campañas», óptimo), patrimonio en marcha, Ke del dueño, Damodaran FCFF, "
                          "CFROI de Madden a la tasa real oficial, calidad de utilidades, Altman Z″, Merton y Donaldson. Usala SIEMPRE para valor, "
                          "tasas de descuento o solvencia; /api/valuacion/apv es el método anterior.",
                          {"parte": {"type": "string", "enum": ["resumen", "tasas", "apv", "damodaran", "cfroi", "calidad", "altman", "donaldson"]}}, ["parte"]),
    "api_tablero": ("Lee (GET, sólo lectura) cualquier ruta de datos de la API del Tablero, p. ej. /api/pentagono/eecc?h=2026-10&alcance=mes: "
                    "los mismos datos que dibuja la pantalla, para la composición, la historia y el detalle de un gráfico.",
                    {"ruta": {"type": "string", "description": "Ruta /api/… con su consulta, tal como aparece en «apis» de pantalla_tablero."},
                     "campo": {"type": "string", "description": "Vacío = todo (si es grande devuelve el índice de claves); o la parte a abrir, con puntos: «lineas», «resultados.0», «meses.2026-10»."}},
                    ["ruta", "campo"]),
    "fuentes_publicas": ("Fuentes públicas: pizarra de la Cámara Arbitral de Rosario (con su historia), estimaciones de producción GEA "
                         "de la Bolsa de Rosario con el último informe, REM del BCRA (consultoras privadas: mediana y dispersión) y "
                         "novedades del Boletín Oficial y rentas provinciales que tocan a DESAB (impuestos, sociedades, contables, agro, cambios).",
                         {"que": {"type": "string", "enum": ["todas", "pizarra", "gea", "privadas", "normativa"]},
                          "dias": {"type": "integer", "description": "Ventana en días para la historia y las novedades (por defecto 30)."}},
                         ["que", "dias"]),
    "caja_real": ("Saldos REALES de Clarion por cuenta a una fecha (caja, cajas de seguridad, bancos en pesos y en dólares, comitentes, "
                  "fondos a rendir, cheques en cartera, inversiones), agrupados y en USD con el tipo de cambio y la regla usados. "
                  "Usala cuando pidan saldos reales o de hoy; posicion_caja es una foto agregada con proyección.",
                  {"fecha": {"type": "string", "description": "AAAA-MM-DD; vacío = hoy."}}, ["fecha"]),
    "mercado_dolar": ("Dólar futuro de A3 por vencimiento contra la paridad de tasas (TAMAR/BADLAR vs Fed), la paridad de inflaciones "
                      "(REM vs CPI) y el REM de tipo de cambio, con bandas cambiarias y brecha. Para coberturas, tasas y decisiones en pesos o dólares.", {}, []),
    "mercado_granos": ("Futuros de A3 (Rosario) de soja, maíz, trigo y girasol; precios internacionales (Banco Mundial) de granos, fertilizantes "
                       "y petróleo; lluvia de 30 días, humedad de suelo y pronóstico de 7 días por plaza de DESAB.", {}, []),
    "macro_hoy": ("Último dato de la macro (BCRA, INDEC, REM, riesgo país, dólares, CPI de EE. UU.) con su valor de hace 12 meses.", {}, []),
    "proyecciones": ("Lo que ya proyectan los modelos de la plataforma con su precisión medida: ventas (LightGBM/red, backtest walk-forward), "
                     "caja (pronóstico con red y caja causal), integrada (EVA proyectado), riesgo macro (Montecarlo 10.000) y cobertura del dólar.",
                     {"tipo": {"type": "string", "enum": ["todas", "ventas", "caja", "integrada", "riesgo", "cobertura"]}}, ["tipo"]),
    "conocimiento_jpr": ("Biblioteca de JPR (RAG): finanzas corporativas, valuación, costo de capital, capital de trabajo, distress, "
                         "trading y coberturas de granos, estrategia. Devuelve pasajes con libro y página para fundamentar la respuesta.",
                         {"consulta": {"type": "string", "description": "Términos en inglés técnico; \"frases\" entre comillas exigen la frase."},
                          "k": {"type": "integer", "description": "Pasajes (1 a 10)."},
                          "libro": {"type": "string", "description": "Filtrar por título o autor (p. ej. Damodaran); vacío = todos."}},
                         ["consulta", "k", "libro"]),
}
FUNCIONES = {"posicion_financiera": posicion_financiera, "fuentes_publicas": fuentes_publicas, "caja_real": caja_real, "mercado_dolar": mercado_dolar, "mercado_granos": mercado_granos, "macro_hoy": macro_hoy,
             "proyecciones": proyecciones, "conocimiento_jpr": conocimiento_jpr,
             "pantalla_tablero": pantalla_tablero, "api_tablero": api_tablero, "valuacion_oficial": valuacion_oficial}
