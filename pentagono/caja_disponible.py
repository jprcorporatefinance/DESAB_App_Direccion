"""Caja disponible de DESAB mes por mes, real desde 2010 y proyectada hasta el 30/06 (01/12/2026, pedido de JPR).

Por qué existe: el gráfico «ROIC y WACC contra la caja» (liquidez_roic.js) mostraba el saldo del pronóstico de tesorería, que
suma bancos + caja + CARTERA de cheques de terceros. La cartera es un medio de pago (se endosa) y no es plata disponible: en
jul-26 eran ≈ 16 de los 19,2 M. La proyección, además, era la red neuronal del saldo bruto y no la posición oficial.

  UNIVERSO    el de la posición oficial (parametros_caja.UNIVERSO): disponible del mayor = bancos, caja, cajas de seguridad,
              fondos a rendir, comitentes y FCI (tesoreria/caja_multiescala.CUENTAS_CAJA). Sin cartera de cheques. Un banco en
              descubierto resta (el saldo es neto por cuenta).
  REAL        ejercicios cerrados: hacia atrás desde el asiento de CIERRE CUENTAS PATRIMONIALES de cada ejercicio (saldo al 30/06 =
              −cierre, por cuenta) menos los movimientos posteriores a cada fin de mes dentro del ejercicio. No depende de
              identificar los asientos de apertura (antes del EJ18 no tienen concepto propio). Ejercicio en curso: el saldo real de
              la caja multiescala, que cuadra con el mayor al centavo cada mes.
  VALUACIÓN   cuentas en pesos al dólar BNA divisa de Clarion (monedas_cotiza, IdMoneda 2) de la fila del día 1 del mes
              siguiente (= cierre del último día hábil, criterio de contabilidad); cuentas en dólares por su importe en dólares.
  PROYECTADO  la posición financiera oficial (pentagono/posicion_oficial.json): saldo diario con la renovación de la tabla única;
              por mes, el saldo al último día y el mínimo del mes. Nada se estima acá.

    python -X utf8 -m pentagono.caja_disponible      -> pentagono/datos/caja_disponible.json
    GET /api/pentagono/caja-disponible (?rehacer=1)
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys
import threading
from collections import defaultdict

RAIZ = pathlib.Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

SAL = RAIZ / "pentagono" / "datos" / "caja_disponible.json"
MS = RAIZ / "datos" / "tesoreria_multiescala" / "caja_multiescala.json"
PO = RAIZ / "pentagono" / "datos" / "posicion_oficial.json"
DESDE = "2010-07-01"
_lock = threading.Lock()


def _sqls():
    from tesoreria import caja_multiescala as M
    cond = M.COND_CAJA
    base = ("FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta "
            "WHERE a.IdStatus IN (2,4) AND (" + cond + ") ")
    mov = ("SELECT YEAR(i.Fecha)+(MONTH(i.Fecha)>=7) ej, DATE_FORMAT(i.Fecha,'%Y-%m') ym, p.CodCuenta cod, "
           "SUM(i.Debe-i.Haber) ars, SUM(i.ImporteM2DB-i.ImporteM2CR) usd " + base +
           f"AND a.Tipo<>'0' AND i.Fecha>='{DESDE}' GROUP BY 1,2,3")
    cierre = ("SELECT YEAR(a.Fecha)+(MONTH(a.Fecha)>=7) ej, p.CodCuenta cod, SUM(i.Debe-i.Haber) ars, SUM(i.ImporteM2DB-i.ImporteM2CR) usd "
              + base + f"AND a.Tipo='0' AND a.Concepto LIKE 'CIERRE CUENTAS PATRIMONIALES%' AND a.Fecha>='{DESDE}' GROUP BY 1,2")
    tc = ("SELECT DATE_FORMAT(Fecha_Cotiza,'%Y-%m-%d') f, Cotizacion tc FROM monedas_cotiza WHERE IdMoneda=2 "
          f"AND Fecha_Cotiza>='{DESDE}' ORDER BY 1")
    return mov, cierre, tc, M


def _grupo(cod: str) -> str:
    if cod.startswith(("1.1.01.02.003", "1.1.01.02.004", "1.1.02.01.000.001")):
        return "inversiones"
    if cod.startswith("1.1.01.02"):
        return "bancos"
    return "caja"          # caja, cajas de seguridad, fondos a rendir


def _sig_mes(ym: str) -> str:
    y, m = int(ym[:4]), int(ym[5:7])
    return f"{y + (m == 12)}-{1 if m == 12 else m + 1:02d}-01"


def construir() -> dict:
    import db
    import nucleo as N
    q_mov, q_cie, q_tc, M = _sqls()
    with db.Sesion() as s:
        mov = s.filas(q_mov)
        cie = s.filas(q_cie)
        tcs = s.filas(q_tc)
        plan = {x["cod"]: x["des"] for x in s.filas(M.SQL_PLAN_USD)}
    tc = {r["f"]: float(r["tc"]) for r in tcs if r.get("tc")}
    fechas_tc = sorted(tc)

    def tc_dia1(ym):           # fila del día 1 del mes siguiente; si falta, la última anterior
        d = _sig_mes(ym)
        import bisect
        i = bisect.bisect_right(fechas_tc, d) - 1
        return tc[fechas_tc[max(i, 0)]]

    es_usd = lambda c: M._es_usd(c, plan)
    # movimientos por ejercicio y mes, por cuenta
    MV = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))       # ej -> (ym, cod) -> [ars, usd]
    for x in mov:
        k = MV[int(x["ej"])][(x["ym"], x["cod"])]
        k[0] += float(x["ars"] or 0); k[1] += float(x["usd"] or 0)
    CI = defaultdict(dict)                                          # ej -> cod -> saldo al 30/06 [ars, usd]
    for x in cie:
        CI[int(x["ej"])][x["cod"]] = [-float(x["ars"] or 0), -float(x["usd"] or 0)]

    J = json.loads(MS.read_text(encoding="utf-8"))
    ej_curso = int(J["desde"][:4]) + 1                              # 2026-07-01 -> EJ27
    meses = {}
    for ej in sorted(CI):
        if ej >= ej_curso:
            continue
        yms = [f"{ej - 1 + (m < 7)}-{m:02d}" for m in list(range(7, 13)) + list(range(1, 7))]
        saldo = {c: list(v) for c, v in CI[ej].items()}             # saldo al 30/06 por cuenta
        por_mes_mov = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))
        for (ym, cod), v in MV[ej].items():
            por_mes_mov[ym][cod][0] += v[0]; por_mes_mov[ym][cod][1] += v[1]
        # de junio hacia atrás: saldo(fin de m−1) = saldo(fin de m) − movimientos de m
        for ym in reversed(yms):
            t = tc_dia1(ym)
            g = defaultdict(float)
            for cod, (a, u) in saldo.items():
                g[_grupo(cod)] += (u if es_usd(cod) else a / t)
            meses[ym] = {"disponible": round(sum(g.values())), **{k: round(v) for k, v in g.items()}, "tc": t, "fuente": f"cierre EJ{ej % 100:02d} hacia atrás"}
            for cod, (a, u) in por_mes_mov[ym].items():
                s_ = saldo.setdefault(cod, [0.0, 0.0])
                s_[0] -= a; s_[1] -= u
    # control: el saldo de apertura reconstruido (fin de junio del ejercicio anterior) contra el cierre de ese ejercicio
    # El cierre del ejercicio anterior deja las cuentas en cero y la apertura (julio) las reabre: los movimientos del ejercicio,
    # apertura incluida, tienen que sumar el cierre. Si no, falta o sobra un asiento de apertura y los meses de ese ejercicio no
    # empalman con el junio anterior.
    control = []
    for ej in sorted(CI):
        if ej >= ej_curso or ej - 1 not in CI:
            continue
        dif_ars = dif_usd = 0.0
        for c in set(CI[ej]) | {cc for (_, cc) in MV[ej]}:
            m_a = sum(v[0] for (ym, cc), v in MV[ej].items() if cc == c)
            m_u = sum(v[1] for (ym, cc), v in MV[ej].items() if cc == c)
            a1, u1 = CI[ej].get(c, [0, 0])
            if es_usd(c):
                dif_usd += u1 - m_u
            else:
                dif_ars += a1 - m_a
        t = tc_dia1(f"{ej}-06")
        control.append({"ej": ej, "dif_ars": round(dif_ars, 2), "dif_usd_cuentas_dolares": round(dif_usd, 2),
                        "dif_total_usd": round(dif_ars / t + dif_usd), "cuadra": abs(dif_ars / t + dif_usd) < 1000})
    # ejercicio en curso: saldo real de la multiescala (centavos), al último día de cada mes
    sr = J["saldo_real"]
    por_mes = {}
    for d, v in sr.items():
        if d >= J["desde"]:
            por_mes[d[:7]] = (d, v) if d[:7] not in por_mes or d > por_mes[d[:7]][0] else por_mes[d[:7]]
    for ym, (d, v) in sorted(por_mes.items()):
        meses[ym] = {"disponible": round(v / 100), "dia": d, "fuente": "caja multiescala (real del mayor)"}
    if "2026-06-30" in sr and "2026-06" in meses:
        meses["2026-06"]["control_multiescala"] = round(sr["2026-06-30"] / 100)
    # proyección: posición oficial
    P = json.loads(PO.read_text(encoding="utf-8"))
    dias, sal = P["serie"]["dias"], P["serie"]["saldo"]
    proy = {}
    for d, v in zip(dias, sal):
        k = proy.setdefault(d[:7], {"fin": v, "dia": d, "minimo": v, "dia_minimo": d})
        if d >= k["dia"]:
            k["fin"], k["dia"] = v, d
        if v < k["minimo"]:
            k["minimo"], k["dia_minimo"] = v, d
    out = {"generado": dt.datetime.now().isoformat(timespec="seconds"), "universo": "Disponible del mayor: bancos, caja, fondos a rendir, comitentes y FCI (sin cartera de cheques)",
           "meses": dict(sorted(meses.items())), "proyectado": proy, "ultimo_real": J["ultimo_real"],
           "posicion_oficial": {"generado": P["generado"], "foto": P["foto"], "minimo": P["oficial"]["minimo"], "fecha_minimo": P["oficial"]["fecha_minimo"],
                                "necesidad": P["oficial"]["necesidad"], "caja_minima": P["caja_minima"]},
           "control_ejercicios": control, "metodo": __doc__}
    out = N.limpio(out)
    SAL.parent.mkdir(parents=True, exist_ok=True)
    SAL.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def leer(rehacer: bool = False) -> dict:
    with _lock:
        if rehacer or not SAL.exists():
            return construir()
        o = json.loads(SAL.read_text(encoding="utf-8"))
        try:      # se rehace si la posición oficial es más nueva
            if json.loads(PO.read_text(encoding="utf-8"))["generado"] != o["posicion_oficial"]["generado"]:
                return construir()
        except Exception:  # noqa: BLE001
            pass
        return o


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.requests import Request
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    async def api(r: Request):
        try:
            return JSONResponse(await run_in_threadpool(leer, r.query_params.get("rehacer") == "1"))
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"error": f"{type(e).__name__}: {e}"}, status_code=500)
    return [Route("/api/pentagono/caja-disponible", api)]


if __name__ == "__main__":
    o = construir()
    m = o["meses"]
    for ym in [k for k in m if k.endswith(("-06", "-12"))] + [max(m)]:
        print(ym, f"{m[ym]['disponible'] / 1e6:,.2f} M", m[ym].get("fuente"), m[ym].get("control_multiescala"))
    print("control", [(c["ej"], c["dif_total_usd"], c["cuadra"]) for c in o["control_ejercicios"]])
    print("proy", {k: round(v["fin"] / 1e6, 2) for k, v in o["proyectado"].items()}, o["posicion_oficial"])
