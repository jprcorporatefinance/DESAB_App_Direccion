"""¿Qué señales de la ficha anticipan la mora? Tasa de mora a 12 meses de cada señal en todo el universo del corte
(no en la muestra), separando a los clientes que al corte no tenían nada vencido a más de 30 días: ahí la regla simple
no ve nada y es donde el agente pierde a los morosos nuevos. Gratis: sólo consultas a la réplica.

    python evals/credito/senales.py [--corte 2025-06-30]

Escribe senales.json y senales.md junto a este archivo.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent.parent))
sys.path.insert(0, str(AQUI))

import armar_casos as AC  # noqa: E402


def _anios(alta: str | None, corte: str) -> float | None:
    if not alta:
        return None
    return (dt.date.fromisoformat(corte) - dt.date.fromisoformat(alta[:10])).days / 365


SENALES = {
    "vencido a más de 30 días (la regla simple)": lambda f, c: f["mas_30"] >= 1,
    "algo vencido (aunque sea < 30 días)": lambda f, c: f["vencido"] >= 1,
    "plazo pactado ≥ 180 días": lambda f, c: (f["plazo_pactado_dias"] or 0) >= 180,
    "plazo pactado ≥ 300 días": lambda f, c: (f["plazo_pactado_dias"] or 0) >= 300,
    "no compró en 12 meses": lambda f, c: not f["venta_12m"],
    "ventas cayeron a menos de la mitad": lambda f, c: f["venta_12_a_24m"] > 0 and f["venta_12m"] < f["venta_12_a_24m"] / 2,
    "ventas se multiplicaron por 3 o más": lambda f, c: f["venta_12_a_24m"] > 0 and f["venta_12m"] >= 3 * f["venta_12_a_24m"],
    "cliente nuevo en ventas (nada en 12–24 meses)": lambda f, c: f["venta_12m"] > 0 and not f["venta_12_a_24m"],
    "margen < 5 %": lambda f, c: f["margen_12m"] is not None and f["margen_12m"] < 0.05,
    "saldo mayor que la venta de 12 meses": lambda f, c: f["saldo"] > max(1, f["venta_12m"]),
    "saldo ≥ 100.000 USD": lambda f, c: f["saldo"] >= 100000,
    "cheques rechazados en 36 meses": lambda f, c: f["cheques_rechazados_36m"] > 0,
    "alta hace menos de 2 años": lambda f, c: (_anios(f["alta"], c) or 99) < 2,
    "compró en 3 meses o menos del año": lambda f, c: 0 < (f["meses_con_compra_12m"] or 0) <= 3,
}


def fichas_a_fecha(ej, clientes: list[int], fecha: str, cuentas: dict) -> dict[int, dict]:
    """Los mismos campos de ficha_a_fecha que usan las señales, para muchos clientes con una consulta por tabla."""
    from clientes.analisis import COS, RUBRO_COMB, VTA, WV, _f, _rows
    ids = ",".join(map(str, clientes))
    v = {int(_f(r["id"])): r for r in _rows(ej, f"""SELECT c.IdCliente id,
        COUNT(DISTINCT CASE WHEN c.Fecha>DATE_SUB('{fecha}',INTERVAL 12 MONTH) THEN DATE_FORMAT(c.Fecha,'%Y-%m') END) meses,
        SUM(CASE WHEN c.Fecha>DATE_SUB('{fecha}',INTERVAL 12 MONTH) THEN {VTA} ELSE 0 END) vta,
        SUM(CASE WHEN c.Fecha>DATE_SUB('{fecha}',INTERVAL 12 MONTH) THEN {COS} ELSE 0 END) cos,
        SUM(CASE WHEN c.Fecha<=DATE_SUB('{fecha}',INTERVAL 12 MONTH) THEN {VTA} ELSE 0 END) vta_prev
        FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion
        WHERE {WV} AND i.Rubro<>{RUBRO_COMB} AND c.IdCliente IN ({ids}) AND c.Fecha<='{fecha}' AND c.Fecha>DATE_SUB('{fecha}',INTERVAL 24 MONTH)
        GROUP BY c.IdCliente""", 100000)}
    pl = {int(_f(r["id"])): _f(r["plazo"]) for r in _rows(ej, f"""SELECT IdCliente id,
        SUM(ImporteM2*GREATEST(DATEDIFF(Fecha_Vence,Fecha),0))/NULLIF(SUM(ImporteM2),0) plazo FROM ctacte
        WHERE IdStatus<>0 AND IdCliente IN ({ids}) AND TipoCbte='FC' AND Fecha<='{fecha}' AND Fecha>DATE_SUB('{fecha}',INTERVAL 12 MONTH)
        GROUP BY IdCliente""", 100000)}
    ch = {int(_f(r["id"])): _f(r["rech"]) or 0 for r in _rows(ej, f"""SELECT IdCliente id,
        SUM(CASE WHEN Fecha_Rechazo>'1990-01-01' AND Fecha_Rechazo<='{fecha}' THEN ImporteM2 ELSE 0 END) rech
        FROM valores WHERE IdCliente IN ({ids}) AND Fecha_Alta<='{fecha}' AND Fecha_Alta>DATE_SUB('{fecha}',INTERVAL 36 MONTH)
        GROUP BY IdCliente""", 100000)}
    al = {int(_f(r["id"])): r["alta"] for r in _rows(ej, f"SELECT IdCliente id, DATE_FORMAT(Fecha_Alta,'%Y-%m-%d') alta FROM clientes WHERE IdCliente IN ({ids})", 100000)}
    out = {}
    for c in clientes:
        r = v.get(c, {})
        vta, cos = _f(r.get("vta")) or 0.0, _f(r.get("cos")) or 0.0
        out[c] = {**{k: round(x) for k, x in cuentas[c].items()}, "alta": al.get(c), "meses_con_compra_12m": _f(r.get("meses")) or 0,
                  "venta_12m": round(vta), "margen_12m": (1 - cos / vta) if vta else None, "venta_12_a_24m": round(_f(r.get("vta_prev")) or 0),
                  "plazo_pactado_dias": pl.get(c), "cheques_rechazados_36m": round(ch.get(c, 0))}
    return out


def _tabla(filas: list[dict], base: float) -> list[dict]:
    out = []
    for nombre, fn in SENALES.items():
        con = [x for x in filas if fn(x["f"], x["corte"])]
        sin = [x for x in filas if not fn(x["f"], x["corte"])]
        m_con, m_sin = sum(x["mora"] for x in con), sum(x["mora"] for x in sin)
        out.append({"senal": nombre, "clientes": len(con), "moras": m_con, "tasa": m_con / len(con) if con else None,
                    "tasa_sin_senal": m_sin / len(sin) if sin else None,
                    "veces_la_base": (m_con / len(con)) / base if con and base else None,
                    "captura": m_con / max(1, m_con + m_sin)})
    return sorted(out, key=lambda x: -(x["veces_la_base"] or 0))


def main():
    import clientes as C
    from clientes.analisis import _f, _rows
    ap = argparse.ArgumentParser()
    ap.add_argument("--corte", default="2025-06-30")
    corte = ap.parse_args().corte
    d1 = dt.date.fromisoformat(corte).replace(year=int(corte[:4]) + 1).isoformat()
    a0 = {int(_f(r["id"])): AC._buckets(r, _f) for r in _rows(C._ej_int, AC._antiguedad(corte), 100000)}
    a1 = {int(_f(r["id"])): AC._buckets(r, _f) for r in _rows(C._ej_int, AC._antiguedad(d1), 100000)}
    univ = sorted(c for c, b in a0.items() if b["saldo"] >= AC.SALDO_MINIMO)
    fichas = fichas_a_fecha(C._ej_int, univ, corte, a0)
    filas = [{"cliente": c, "corte": corte, "f": fichas[c], "mora": a1.get(c, {}).get("mas_90", 0) >= AC.UMBRAL_MORA} for c in univ]
    todos = filas
    limpios = [x for x in filas if x["f"]["mas_30"] < 1]           # donde la regla simple no ve nada
    b_t = sum(x["mora"] for x in todos) / len(todos)
    b_l = sum(x["mora"] for x in limpios) / len(limpios)
    res = {"corte": corte, "resultado_a": d1,
           "todos": {"clientes": len(todos), "moras": sum(x["mora"] for x in todos), "tasa": b_t, "senales": _tabla(todos, b_t)},
           "sin_vencido_30": {"clientes": len(limpios), "moras": sum(x["mora"] for x in limpios), "tasa": b_l, "senales": _tabla(limpios, b_l)}}
    (AQUI / "senales.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    p = lambda x: "–" if x is None else f"{x * 100:.1f} %".replace(".", ",")  # noqa: E731
    L = [f"# Señales de mora al {corte} (resultado al {d1})", ""]
    for clave, titulo in (("todos", "Todos los clientes con saldo ≥ 5.000"), ("sin_vencido_30", "Clientes sin nada vencido a más de 30 días")):
        g = res[clave]
        L += [f"## {titulo}: {g['clientes']} clientes, {g['moras']} moras ({p(g['tasa'])})", "",
              "| señal | clientes | moras | tasa con señal | tasa sin señal | veces la base | moras que captura |", "|---|---|---|---|---|---|---|"]
        for s in g["senales"]:
            vb = "–" if s["veces_la_base"] is None else f"{s['veces_la_base']:.1f}".replace(".", ",")
            L.append(f"| {s['senal']} | {s['clientes']} | {s['moras']} | {p(s['tasa'])} | {p(s['tasa_sin_senal'])} | {vb} | {p(s['captura'])} |")
        L.append("")
    (AQUI / "senales.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
