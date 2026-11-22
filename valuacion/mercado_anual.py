"""Mercado por ejercicio (julio–junio) para la tasa real de descuento del CFROI: Rf, ERP implícita, EMBI e inflación esperada de EE.UU.

Fuentes (se bajan con internet; el EMBI sale de la copia del BI):
  · Rf: Treasury de EE.UU. a 10 años, diario (FRED DGS10).
  · Inflación esperada: break-even a 10 años, diario (FRED T10YIE = Treasury nominal − TIPS).
  · ERP: implícita de Damodaran, mensual al inicio de cada mes (ERPbymonth.xlsx, «ERP (T12 m with sustainable payout)»; antes de que exista
    esa columna, «ERP (T12m)»).
  · EMBI Argentina: promedio mensual (desab_bi/datos/macro/riesgo_pais.csv, vía valuacion/datos/insumos_bi.json).
Cada valor es el promedio simple de los datos del ejercicio. El EJ27 en curso es el promedio jul-26 a la fecha y «vigente» el último dato.
Uso: python -X utf8 -m valuacion.mercado_anual   → valuacion/datos/mercado_anual.json
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import pathlib
import urllib.request

AQUI = pathlib.Path(__file__).resolve().parent
SALIDA = AQUI / "datos" / "mercado_anual.json"
URL = {"rf": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10",
       "pi": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=T10YIE",
       "erp": "https://pages.stern.nyu.edu/~adamodar/pc/implprem/ERPbymonth.xlsx"}


def _get(u):
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        return urllib.request.urlopen(req, timeout=30).read()
    except Exception:          # FRED a veces no responde a urllib desde Windows; curl sí
        import subprocess
        return subprocess.run(["curl", "-s", "-m", "120", u], capture_output=True, check=True).stdout


def _ej(y, m):
    return y + (m >= 7)


def _fred(u):
    out = {}
    for r in csv.reader(io.StringIO(_get(u).decode())):
        if r and r[0][:2] in ("19", "20") and r[1] not in ("", "."):
            out[r[0]] = float(r[1]) / 100
    return out


def construir() -> dict:
    import openpyxl
    rf, pi = _fred(URL["rf"]), _fred(URL["pi"])
    wb = openpyxl.load_workbook(io.BytesIO(_get(URL["erp"])), read_only=True, data_only=True)
    ws = wb["Historical ERP"]
    erp, col = {}, {}
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if i == 0 or not isinstance(row[0], dt.datetime):
            continue
        v8, v9 = row[8], row[9]
        v = v8 if isinstance(v8, (int, float)) else v9 if isinstance(v9, (int, float)) else None
        if v is not None:
            k = row[0].strftime("%Y-%m"); erp[k] = float(v); col[k] = "T12m sustainable payout" if isinstance(v8, (int, float)) else "T12m"
    emb = json.load(open(AQUI / "datos" / "insumos_bi.json", encoding="utf-8"))["embi"]

    def prom(d, ej, mensual=False):
        v = [x for k, x in d.items() if _ej(int(k[:4]), int(k[5:7])) == ej]
        return (sum(v) / len(v), len(v)) if v else (None, 0)
    filas = []
    for ej in range(2011, 2028):
        r, nr = prom(rf, ej); p, npi = prom(pi, ej); e, ne = prom(erp, ej); m, nm = prom({k: x / 10000 for k, x in emb.items()}, ej)
        cols = sorted({col[k] for k in erp if _ej(int(k[:4]), int(k[5:7])) == ej})
        filas.append(dict(ej=ej, rf=r, pi_esperada=p, erp=e, embi=m, n=dict(rf=nr, pi=npi, erp=ne, embi=nm), erp_columna=cols,
                          en_curso=ej == 2027))
    ult = lambda d: (max(d), d[max(d)])
    out = dict(generado=dt.datetime.now().isoformat(timespec="minutes"), anual=filas,
               vigente=dict(rf=ult(rf), pi_esperada=ult(pi), erp=ult(erp), embi=ult(emb)),
               fuentes=dict(rf=URL["rf"] + " (FRED DGS10, diario)", pi=URL["pi"] + " (FRED T10YIE, break-even a 10 años, diario)",
                            erp=URL["erp"] + " (Damodaran, ERP implícita mensual)", embi="desab_bi/datos/macro/riesgo_pais.csv (EMBI Argentina, promedio mensual)"))
    SALIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    o = construir()
    for f in o["anual"]:
        print(f["ej"], *(f"{k} {f[k]:.4f}" if f[k] is not None else f"{k} -" for k in ("rf", "pi_esperada", "erp", "embi")), f["n"])
    print("vigente", o["vigente"])
