"""Reconstruye la foto completa de los estados financieros desde el ERP (todos los ejercicios).

Es la foto que usa la página de Estados financieros (resultados, flujos, patrimonio, ROIC). La corre el botón
«Actualizar todo» de la plataforma y también se puede correr por consola:

    python -m estados.rebuild
"""
from __future__ import annotations

import base64
import datetime as dt
import gzip
import json
import pathlib

import nucleo as N
from . import erp

AQUI = pathlib.Path(__file__).resolve().parent
SALIDA = N.TRABAJO / "estados"
MAPEO = AQUI / "datos" / "mapeo_cuentas.json"
FILT = "a.IdStatus IN (2,4) AND a.Tipo<>'0'"
JOIN = "FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta"
CV = ("(p.CodCuenta LIKE '5.1.01.01%' OR p.CodCuenta LIKE '5.1.01.02%' OR p.CodCuenta LIKE '5.1.01.03%' OR "
      "p.CodCuenta LIKE '5.1.01.04%' OR p.CodCuenta LIKE '5.1.01.12%' OR p.CodCuenta LIKE '5.1.01.14%' OR "
      "p.CodCuenta LIKE '5.1.02.01%' OR p.CodCuenta LIKE '5.1.02.02.001%' OR p.CodCuenta LIKE '5.1.02.02.002%' OR "
      "p.CodCuenta LIKE '5.1.02.02.003%' OR p.CodCuenta LIKE '5.1.09.10%')")
VTA = "(p.CodCuenta LIKE '4.1.01.01%' OR p.CodCuenta LIKE '4.1.01.02%' OR p.CodCuenta LIKE '4.1.01.03%' OR p.CodCuenta LIKE '4.1.02.01%')"
# cuentas de la posición de tesorería: de ahí sale el tipo de cambio de cierre (igual que la página)
CAJA_TC = ['1.1.01.01.001', '1.1.01.01.007', '1.1.01.02.001', '1.1.01.02.002', '1.1.01.03', '1.1.01.01.002', '1.1.01.02.003',
           '1.1.01.02.004', '1.1.02', '1.1.03.03.008', '1.1.03.01.001.002', '1.1.03.01.001.003', '1.1.03.01.001.007',
           '2.1.01.01.001.003', '2.1.01.01.001.006', '2.1.01.01.004.002', '2.1.01.01.004.005']
POS_SQL = "(" + " OR ".join(f"p.CodCuenta LIKE '{c}%'" for c in CAJA_TC) + ")"


def q(sql):
    return erp.filas(sql)


def tc_cierre(fys, hoy=None):
    hoy = hoy or dt.date.today()
    fins = {fy: min(dt.date(fy, 6, 30), hoy) for fy in fys}
    rangos = " OR ".join(f"(i.Fecha BETWEEN '{(f - dt.timedelta(days=20)).isoformat()}' AND '{f.isoformat()}')" for f in fins.values())
    por = {}
    for f, tc, n in q(f"SELECT DATE_FORMAT(i.Fecha,'%Y-%m-%d'), i.CotizacionM2, COUNT(*) {JOIN} WHERE {FILT} AND {POS_SQL} "
                      f"AND i.CotizacionM2>1 AND ({rangos}) GROUP BY 1,2"):
        por.setdefault(f, []).append((float(tc), int(n)))
    out = {}
    for fy, fin in fins.items():
        ds = [d for d in por if (fin - dt.timedelta(days=20)).isoformat() <= d <= fin.isoformat()]
        if not ds:
            continue
        xs = sorted(x for t, n in por[max(ds)] for x in [t] * n)
        m = len(xs)
        out[str(fy)] = round(xs[m // 2] if m % 2 else (xs[m // 2 - 1] + xs[m // 2]) / 2, 4)
    return out


def main(log=print):
    log("Estados: ejercicios…")
    ej = q("SELECT IdEjercicio, Estado FROM ejercicios ORDER BY IdEjercicio")
    abiertos = [int(r[0]) for r in ej if r[1] != "C" and int(r[0]) >= 2013]
    fys = [int(r[0]) for r in ej if int(r[0]) >= 2010]
    log("Estados: saldos por cuenta y ejercicio…")
    mov = {}
    for r in q(f"SELECT a.IdEjercicio, p.CodCuenta, ROUND(SUM(i.Debe-i.Haber),2), ROUND(SUM(i.ImporteM2DB-i.ImporteM2CR),2), COUNT(*) {JOIN} WHERE {FILT} GROUP BY 1,2"):
        if int(r[0]) in fys and (abs(r[2] or 0) > 0.005 or abs(r[3] or 0) > 0.005):
            mov.setdefault(str(int(r[0])), []).append([r[1].strip(), float(r[2] or 0), float(r[3] or 0), int(r[4])])
    plan = q("SELECT CodCuenta, Descripcion, Nivel FROM plan_cuentas")
    desc = {r[0].strip(): (r[1] or "") for r in plan}
    pref = {r[0].strip(): (r[1] or r[0]) for r in plan if int(r[2]) <= 5}
    acc = json.loads(MAPEO.read_text(encoding="utf-8"))["acc"]
    for rows in mov.values():
        for r in rows:
            c = r[0]
            if c not in acc:
                acc[c] = [desc.get(c, "")]
            else:
                acc[c][0] = desc.get(c, acc[c][0])
    log("Estados: serie mensual…")
    mon = {}
    for r in q(f"SELECT DATE_FORMAT(i.Fecha,'%Y-%m'), CASE WHEN {VTA} THEN 'V' WHEN {CV} THEN 'CV' ELSE 'O' END, ROUND(SUM(i.Debe-i.Haber),2), "
               f"ROUND(SUM(i.ImporteM2DB-i.ImporteM2CR),2) {JOIN} WHERE {FILT} AND i.Fecha IS NOT NULL AND LEFT(p.CodCuenta,1) IN ('4','5') GROUP BY 1,2"):
        if not r[0]:
            continue
        mon.setdefault(r[0], {})[r[1]] = [float(r[2] or 0), float(r[3] or 0)]
    desde = min(fys)
    log("Estados: operaciones mayores de cada cuenta…")
    ops = {}
    sql = (f"WITH x AS (SELECT a.IdEjercicio ej, i.IdCuenta, DATE_FORMAT(i.Fecha,'%Y-%m-%d') f, a.NroAsiento na, "
           f"CONCAT(IFNULL(i.Tipo_Cbte,''),IF(IFNULL(i.NroCbte,0)>0,CONCAT(' ',IFNULL(i.Letra_Cbte,''),' ',LPAD(IFNULL(i.Suc_Cbte,0),4,'0'),'-',LPAD(i.NroCbte,8,'0')),'')) cb, "
           f"ROUND(i.Debe-i.Haber,2) ars, ROUND(i.ImporteM2DB-i.ImporteM2CR,2) usd, i.IdProveedor pv, i.IdCliente cl, "
           f"ROW_NUMBER() OVER (PARTITION BY a.IdEjercicio, i.IdCuenta ORDER BY ABS(i.ImporteM2DB-i.ImporteM2CR) DESC) rn "
           f"FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id WHERE {FILT} AND a.IdEjercicio>={desde}) "
           f"SELECT x.ej, p.CodCuenta, x.f, x.na, x.cb, x.ars, x.usd, x.pv, x.cl FROM x JOIN plan_cuentas p ON p.IdCuenta=x.IdCuenta WHERE x.rn<=6")
    tot = {(fy, r[0]): abs(r[2]) for fy, rows in mov.items() for r in rows}
    for r in q(sql):
        fy, c = str(int(r[0])), r[1].strip()
        if tot.get((fy, c), 0) >= 200:
            ops.setdefault(fy, {}).setdefault(c, []).append([r[2], int(r[3]), r[4], float(r[5] or 0), float(r[6] or 0), int(r[7] or 0), int(r[8] or 0)])
    log("Estados: tipo de cambio de cierre…")
    tcc = tc_cierre(sorted(int(k) for k in mov))
    log("Estados: precio, volumen y elasticidades…")
    try:
        from . import pvm
        pv = pvm.calcular(*pvm.leer(lambda s: erp.consultar(s)))
    except Exception as e:
        log(f"  precio y volumen no disponible: {e}")
        pv = None
    try:
        from . import bonif
        bo = bonif.leer(lambda s: erp.consultar(s))
    except Exception as e:
        log(f"  bonificaciones no disponibles: {e}")
        bo = None
    snap = {"v": 1, "tcc": tcc, "pvm": pv, "bonif": bo, "generado": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "fuente": "Base gestion del ERP, asientos estado 2 y 4 sin asientos de cierre",
            "origen": "Reconstruida en el servidor de Desab", "acc": acc, "pref": pref, "mov": mov,
            "mon": mon, "ops": ops, "opsDesde": desde, "abiertos": abiertos}
    raw = json.dumps(snap, ensure_ascii=False, separators=(",", ":"), default=N.num)
    SALIDA.mkdir(parents=True, exist_ok=True)
    out = SALIDA / "snapshot.b64"
    tmp = out.with_suffix(".tmp")
    tmp.write_text(base64.b64encode(gzip.compress(raw.encode(), 9)).decode())
    tmp.replace(out)
    log(f"Estados listos: {len(mov)} ejercicios")
    return {"ejercicios": len(mov)}


if __name__ == "__main__":
    main()
