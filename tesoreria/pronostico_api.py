"""Tesorería · API del pronóstico de caja (lee datos/tesoreria_pronostico/pronostico.sqlite; no toca la base).

GET /api/tesoreria/pronostico?corte=AAAA-MM-DD&desde=&hasta=&agr=dia|semana|mes|trimestre|anio
  corte   cierre de mes desde el que se pronostica (por defecto, el último). Del corte en adelante: comprometido + predicho.
  desde/hasta  ventana que se muestra (real hacia atrás todo lo que haya; proyectado hasta 365 días desde el corte).
Devuelve, por período: saldo real y proyectado al cierre del período, el saldo que se había proyectado un mes antes
(cierre del mes anterior a cada día: «lo que estimamos contra lo que fue»), el flujo de cada causa real / comprometido /
predicho, la diferencia de cambio sobre los saldos en pesos y las métricas de error de la prueba walk-forward.
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
import threading

from starlette.concurrency import run_in_threadpool
from starlette.responses import Response

import nucleo as N

from . import pronostico_caja as PC

_lock = threading.Lock()
_cache: dict = {}


def _cargar():
    import pandas as pd
    if not PC.SALIDA.exists():
        raise FileNotFoundError("Todavía no se entrenó el pronóstico (python -m tesoreria.pronostico_caja)")
    firma = PC.SALIDA.stat().st_mtime
    with _lock:
        if _cache.get("firma") == firma:
            return _cache
        c = sqlite3.connect(PC.SALIDA)
        real = pd.read_sql("SELECT fecha, grupo, usd FROM real", c, parse_dates=["fecha"]).pivot_table(index="fecha", columns="grupo", values="usd", aggfunc="sum").fillna(0.0)
        saldo = pd.read_sql("SELECT fecha, usd, reval, tc FROM saldo", c, parse_dates=["fecha"]).set_index("fecha")
        pron = pd.read_sql("SELECT corte, fecha, grupo, comprometido, red, correccion, lineal FROM pron", c, parse_dates=["corte", "fecha"])
        c.close()
        real = real.reindex(saldo.index).fillna(0.0)
        pron["predicho"] = pron.red + pron.correccion
        cortes = sorted(pron.corte.unique())
        resumen = json.loads(PC.RESUMEN.read_text(encoding="utf-8")) if PC.RESUMEN.exists() else {}
        _cache.clear()
        _cache.update(firma=firma, real=real, saldo=saldo, pron=pron, cortes=cortes, resumen=resumen)
        return _cache


def _clave(fechas, agr):
    import pandas as pd
    f = pd.DatetimeIndex(fechas)
    if agr == "semana":
        lunes = f - pd.to_timedelta(f.weekday, unit="D")
        return [x.strftime("%Y-%m-%d") for x in lunes], [f"sem {x.strftime('%d/%m/%y')}" for x in lunes]
    if agr == "mes":
        return [x.strftime("%Y-%m") for x in f], [x.strftime("%m/%y") for x in f]
    if agr == "trimestre":
        return [f"{x.year}-T{(x.month - 1) // 3 + 1}" for x in f], [f"T{(x.month - 1) // 3 + 1} {x.year}" for x in f]
    if agr == "anio":
        ej = [x.year + (1 if x.month >= 7 else 0) for x in f]
        return [f"EJ{e}" for e in ej], [f"EJ{str(e)[2:]}" for e in ej]
    return [x.strftime("%Y-%m-%d") for x in f], [x.strftime("%d/%m/%y") for x in f]


def consulta(corte=None, desde=None, hasta=None, agr="mes") -> dict:
    import numpy as np
    import pandas as pd
    D = _cargar()
    real, saldo, pron, cortes = D["real"], D["saldo"], D["pron"], D["cortes"]
    ult_real = saldo.index.max()
    corte = pd.Timestamp(corte) if corte else cortes[-1]
    if corte not in set(cortes):
        corte = max([c for c in cortes if c <= corte] or [cortes[0]])
    fin_proy = corte + pd.Timedelta(days=PC.HORIZONTE)
    desde = pd.Timestamp(desde) if desde else (corte - pd.Timedelta(days=365) + pd.Timedelta(days=1))
    hasta = pd.Timestamp(hasta) if hasta else fin_proy
    desde = max(desde, saldo.index.min()); hasta = min(hasta, fin_proy if fin_proy > ult_real else ult_real)
    dias = pd.date_range(desde, hasta, freq="D")
    G = PC.G
    # proyección del corte elegido
    P = pron[pron.corte == corte]
    pc_ = P.pivot_table(index="fecha", columns="grupo", values="comprometido", aggfunc="sum").reindex(columns=G).fillna(0.0)
    pp_ = P.pivot_table(index="fecha", columns="grupo", values="predicho", aggfunc="sum").reindex(columns=G).fillna(0.0)
    s0 = float(saldo.usd.get(corte, np.nan))
    proy_dia = s0 + (pc_.sum(axis=1) + pp_.sum(axis=1)).cumsum()
    # «lo que estimamos un mes antes»: para cada día, el pronóstico del último cierre anterior (horizonte 1 a 31 días)
    P1 = pron[(pron.fecha > pron.corte) & ((pron.fecha - pron.corte).dt.days <= 31)].copy()
    P1["tot"] = P1.comprometido + P1.predicho
    t1 = P1.groupby(["corte", "fecha"]).tot.sum().reset_index()
    t1["acum"] = t1.groupby("corte").tot.cumsum()
    t1["base"] = t1.corte.map(saldo.usd)
    t1["est"] = t1.base + t1.acum
    est1 = t1.sort_values("corte").drop_duplicates("fecha", keep="last").set_index("fecha").est
    lin_dia = s0 + (pc_.sum(axis=1) + P.pivot_table(index="fecha", columns="grupo", values="lineal", aggfunc="sum").reindex(columns=G).fillna(0.0).sum(axis=1)).cumsum()

    claves, etiq = _clave(dias, agr)
    orden, et = [], {}
    for k, e in zip(claves, etiq):
        if k not in et:
            orden.append(k); et[k] = e
    idx = pd.Series(claves, index=dias)
    out_p = []
    for k in orden:
        dd = idx[idx == k].index
        d_fin = dd.max()
        fila = {"k": k, "n": et[k], "d": dd.min().strftime("%Y-%m-%d"), "h": d_fin.strftime("%Y-%m-%d"), "real": {}, "comprometido": {}, "predicho": {}}
        dreal = dd[dd <= ult_real]
        dpro = dd[dd > corte]
        d_ini = dd.min() - pd.Timedelta(days=1)
        fila["saldo_ini_real"] = float(saldo.usd.get(d_ini)) if d_ini in saldo.index else None
        fila["saldo_ini_proy"] = s0 if d_ini == corte else (float(proy_dia.get(d_ini)) if d_ini in proy_dia.index else None)
        fila["saldo_real"] = float(saldo.usd.get(d_fin)) if d_fin <= ult_real else None
        fila["saldo_proy"] = float(proy_dia.get(d_fin)) if d_fin in proy_dia.index else (s0 if d_fin == corte else None)
        fila["saldo_lineal"] = float(lin_dia.get(d_fin)) if d_fin in lin_dia.index else None
        fila["saldo_est_mes_antes"] = float(est1.get(d_fin)) if d_fin in est1.index else None
        fila["reval"] = float(saldo.reval.reindex(dreal).sum()) if len(dreal) else None
        for g in G:
            if len(dreal):
                fila["real"][g] = float(real[g].reindex(dreal).sum()) if g in real else 0.0
            if len(dpro):
                fila["comprometido"][g] = float(pc_[g].reindex(dpro).fillna(0).sum())
                fila["predicho"][g] = float(pp_[g].reindex(dpro).fillna(0).sum())
        if fila["saldo_real"] is not None and fila["saldo_proy"] is not None and d_fin > corte:
            fila["dif"] = fila["saldo_real"] - fila["saldo_proy"]
        out_p.append(fila)
    return {"corte": corte.strftime("%Y-%m-%d"), "cortes": [c.strftime("%Y-%m-%d") for c in cortes], "ultimo_real": ult_real.strftime("%Y-%m-%d"),
            "fin_proy": fin_proy.strftime("%Y-%m-%d"), "desde": desde.strftime("%Y-%m-%d"), "hasta": hasta.strftime("%Y-%m-%d"), "agr": agr,
            "saldo_corte": s0, "grupos": [{"id": g, "n": PC.NOMBRE[g]} for g in G], "periodos": out_p,
            "errores": D["resumen"].get("error_saldo", {}), "entrenado": D["resumen"].get("generado"), "historia": [D["resumen"].get("desde"), D["resumen"].get("hasta")],
            "n_cortes": D["resumen"].get("cortes")}


async def api_pronostico(request):
    q = request.query_params
    try:
        agr = q.get("agr", "mes")
        if agr not in ("dia", "semana", "mes", "trimestre", "anio"):
            agr = "mes"
        out = await run_in_threadpool(consulta, q.get("corte"), q.get("desde"), q.get("hasta"), agr)
    except Exception as e:
        return N.err(e)
    return Response(json.dumps(N.limpio(out), ensure_ascii=False, separators=(",", ":"), default=str), media_type="application/json")
