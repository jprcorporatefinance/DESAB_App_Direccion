"""Casos de la medición de calidad del agente de crédito (P02): clientes con saldo al corte, con su ficha tal como estaba
ese día (nada posterior) y el resultado real 12 meses después.

    python evals/credito/armar_casos.py [--corte 2025-06-30] [--n 40]

Resultado («mora»): al corte + 12 meses el cliente tiene deuda vencida hace más de 90 días por 5.000 USD o más (antigüedad
FIFO sobre la cuenta corriente en USD, la misma regla que la cartera vencida de la plataforma). Se estratifica en
mora nueva (al corte no tenía +90), mora que ya venía y sin mora, con semilla fija. Escribe casos.jsonl y casos.md.
La categoría crediticia NO se usa: el ERP guarda sólo la actual, que ya refleja lo que pasó después del corte.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import random
import sys

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent.parent))

UMBRAL_MORA = 5000.0
SALDO_MINIMO = 5000.0


def _antiguedad(fecha: str) -> str:
    """SQL del saldo por cliente a una fecha con su antigüedad FIFO: saldo, no vencido y lo vencido en los últimos 30 y 90 días."""
    return f"""SELECT c.IdCliente id, SUM(c.ImporteM2) saldo,
        SUM(CASE WHEN c.ImporteM2>0 AND c.Fecha_Vence>='{fecha}' THEN c.ImporteM2 ELSE 0 END) nv,
        SUM(CASE WHEN c.ImporteM2>0 AND c.Fecha_Vence<'{fecha}' AND c.Fecha_Vence>=DATE_SUB('{fecha}',INTERVAL 30 DAY) THEN c.ImporteM2 ELSE 0 END) p30,
        SUM(CASE WHEN c.ImporteM2>0 AND c.Fecha_Vence<DATE_SUB('{fecha}',INTERVAL 30 DAY) AND c.Fecha_Vence>=DATE_SUB('{fecha}',INTERVAL 90 DAY) THEN c.ImporteM2 ELSE 0 END) p90
        FROM ctacte c WHERE c.IdStatus<>0 AND c.Fecha<='{fecha}' GROUP BY c.IdCliente"""


def _buckets(r, _f) -> dict:
    s, nv, p30, p90 = (_f(r[k]) or 0.0 for k in ("saldo", "nv", "p30", "p90"))
    v = max(0.0, s - nv); v30 = max(0.0, v - p30); v90 = max(0.0, v30 - p90)
    return {"saldo": s, "no_vencido": nv, "vencido": v, "mas_30": v30, "mas_90": v90}


def ficha_a_fecha(ej, cliente: int, fecha: str) -> dict:
    """La ficha de crédito del cliente con lo que se sabía al cierre de «fecha» (misma forma que la herramienta ficha_cliente)."""
    from clientes.analisis import COS, RUBRO_COMB, VTA, WV, _f, _rows
    cli = int(cliente)
    v = _rows(ej, f"""SELECT
        COUNT(DISTINCT CASE WHEN c.Fecha>DATE_SUB('{fecha}',INTERVAL 12 MONTH) THEN c.IdTransaccion END) nfc,
        COUNT(DISTINCT CASE WHEN c.Fecha>DATE_SUB('{fecha}',INTERVAL 12 MONTH) THEN DATE_FORMAT(c.Fecha,'%Y-%m') END) meses,
        SUM(CASE WHEN c.Fecha>DATE_SUB('{fecha}',INTERVAL 12 MONTH) THEN {VTA} ELSE 0 END) vta,
        SUM(CASE WHEN c.Fecha>DATE_SUB('{fecha}',INTERVAL 12 MONTH) THEN {COS} ELSE 0 END) cos,
        SUM(CASE WHEN c.Fecha<=DATE_SUB('{fecha}',INTERVAL 12 MONTH) THEN {VTA} ELSE 0 END) vta_prev,
        COUNT(DISTINCT c.IdTransaccion) nfc24, DATE_FORMAT(MAX(c.Fecha),'%Y-%m-%d') ult
        FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
        WHERE {WV} AND i.Rubro<>{RUBRO_COMB} AND c.IdCliente={cli} AND c.Fecha<='{fecha}' AND c.Fecha>DATE_SUB('{fecha}',INTERVAL 24 MONTH)""", 1)
    v = v[0] if v else {}
    cc = _rows(ej, _antiguedad(fecha).replace("WHERE c.IdStatus<>0", f"WHERE c.IdStatus<>0 AND c.IdCliente={cli}"), 1)
    b = _buckets(cc[0], _f) if cc else {"saldo": 0.0, "no_vencido": 0.0, "vencido": 0.0, "mas_30": 0.0, "mas_90": 0.0}
    pl = _rows(ej, f"""SELECT SUM(ImporteM2*GREATEST(DATEDIFF(Fecha_Vence,Fecha),0))/NULLIF(SUM(ImporteM2),0) plazo FROM ctacte
        WHERE IdStatus<>0 AND IdCliente={cli} AND TipoCbte='FC' AND Fecha<='{fecha}' AND Fecha>DATE_SUB('{fecha}',INTERVAL 12 MONTH)""", 1)
    ch = _rows(ej, f"""SELECT SUM(ImporteM2) tot, SUM(CASE WHEN Fecha_Rechazo>'1990-01-01' AND Fecha_Rechazo<='{fecha}' THEN ImporteM2 ELSE 0 END) rech
        FROM valores WHERE IdCliente={cli} AND Fecha_Alta<='{fecha}' AND Fecha_Alta>DATE_SUB('{fecha}',INTERVAL 36 MONTH)""", 1)
    alta = _rows(ej, f"SELECT DATE_FORMAT(Fecha_Alta,'%Y-%m-%d') alta FROM clientes WHERE IdCliente={cli}", 1)
    vta, cos = _f(v.get("vta")) or 0.0, _f(v.get("cos")) or 0.0
    return {"cliente": cli, "fecha_de_los_datos": fecha, "alta": (alta[0]["alta"] if alta else None),
            "facturas_12m": _f(v.get("nfc")), "meses_con_compra_12m": _f(v.get("meses")), "venta_12m": round(vta), "costo_12m": round(cos),
            "margen_12m": (1 - cos / vta) if vta else None, "venta_12_a_24m": round(_f(v.get("vta_prev")) or 0), "ultima_compra": v.get("ult"),
            **{k: round(x) for k, x in b.items()}, "plazo_pactado_dias": _f(pl[0]["plazo"]) if pl else None,
            "cheques_recibidos_36m": round(_f(ch[0]["tot"]) or 0) if ch else 0, "cheques_rechazados_36m": round(_f(ch[0]["rech"]) or 0) if ch else 0,
            "limite_cargado": 0, "nosis": None, "entregas_pendientes": None,
            "campos": {"saldo/no_vencido/vencido/mas_30/mas_90": "cuenta corriente en USD al cierre del día, antigüedad FIFO",
                       "entregas_pendientes/nosis": "no disponibles a esa fecha", "limite_cargado": "el ERP no tiene límites cargados"}}


def armar(corte: str, n: int, semilla: int = 26) -> list[dict]:
    import clientes as C
    from clientes.analisis import _f, _rows
    d0 = dt.date.fromisoformat(corte)
    d1 = d0.replace(year=d0.year + 1).isoformat()
    a0 = {int(_f(r["id"])): _buckets(r, _f) for r in _rows(C._ej_int, _antiguedad(corte), 100000)}
    a1 = {int(_f(r["id"])): _buckets(r, _f) for r in _rows(C._ej_int, _antiguedad(d1), 100000)}
    univ = [c for c, b in a0.items() if b["saldo"] >= SALDO_MINIMO]
    nueva = [c for c in univ if a1.get(c, {}).get("mas_90", 0) >= UMBRAL_MORA and a0[c]["mas_90"] < UMBRAL_MORA]
    venia = [c for c in univ if a1.get(c, {}).get("mas_90", 0) >= UMBRAL_MORA and a0[c]["mas_90"] >= UMBRAL_MORA]
    sana = [c for c in univ if a1.get(c, {}).get("mas_90", 0) < UMBRAL_MORA]
    rnd = random.Random(semilla)
    k_pos = n // 2
    k_nueva = min(len(nueva), round(k_pos * 0.6))
    elegidos = ([("mora_nueva", c) for c in rnd.sample(sorted(nueva), k_nueva)] +
                [("mora_que_venia", c) for c in rnd.sample(sorted(venia), min(len(venia), k_pos - k_nueva))] +
                [("sin_mora", c) for c in rnd.sample(sorted(sana), min(len(sana), n - k_pos))])
    casos = []
    for i, (grupo, c) in enumerate(sorted(elegidos, key=lambda x: x[1])):
        f = ficha_a_fecha(C._ej_int, c, corte)
        tam = "grande" if f["saldo"] >= 100000 else "mediano" if f["saldo"] >= 25000 else "chico"
        casos.append({"prompt_id": f"c{i + 1:02d}", "cliente": c, "corte": corte, "tags": [grupo, tam],
                      "mora_12m": grupo != "sin_mora", "mas_90_a_12m": round(a1.get(c, {}).get("mas_90", 0)), "ficha": f})
    universo = {"corte": corte, "resultado_a": d1, "clientes_saldo_minimo": len(univ), "mora_nueva": len(nueva), "mora_que_venia": len(venia), "sin_mora": len(sana)}
    return casos, universo


def escribir(casos, universo):
    with open(AQUI / "casos.jsonl", "w", encoding="utf-8") as fh:
        for c in casos:
            fh.write(json.dumps(c, ensure_ascii=False) + "\n")
    L = [f"# Casos de crédito al {universo['corte']} (resultado al {universo['resultado_a']})", "",
         f"Universo: {universo['clientes_saldo_minimo']} clientes con saldo ≥ {SALDO_MINIMO:,.0f} USD al corte; "
         f"{universo['mora_nueva']} cayeron en mora nueva, {universo['mora_que_venia']} ya venían en mora y {universo['sin_mora']} no tuvieron mora "
         f"(mora = vencido a más de 90 días ≥ {UMBRAL_MORA:,.0f} USD un año después).".replace(",", "."), "",
         "| id | cliente | grupo | tamaño | saldo | vencido | +90 al corte | venta 12m | margen | plazo | cheques rech. | +90 a 12 meses |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in casos:
        f = c["ficha"]
        n = lambda x: f"{x:,}".replace(",", ".")  # noqa: E731
        margen = "–" if f["margen_12m"] is None else f"{f['margen_12m'] * 100:.1f} %".replace(".", ",")
        plazo = "–" if f["plazo_pactado_dias"] is None else str(round(f["plazo_pactado_dias"]))
        L.append(f"| {c['prompt_id']} | {c['cliente']} | {c['tags'][0]} | {c['tags'][1]} | {n(f['saldo'])} | {n(f['vencido'])} | {n(f['mas_90'])} | "
                 f"{n(f['venta_12m'])} | {margen} | {plazo} | {n(f['cheques_rechazados_36m'])} | {n(c['mas_90_a_12m'])} |")
    (AQUI / "casos.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--corte", default="2025-06-30")
    ap.add_argument("--n", type=int, default=40)
    a = ap.parse_args()
    casos, uni = armar(a.corte, a.n)
    escribir(casos, uni)
    print(json.dumps(uni, ensure_ascii=False), len(casos), "casos")
