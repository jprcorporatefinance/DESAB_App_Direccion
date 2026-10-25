"""Corre el agente de crédito (Supervisor de Cuentas Corrientes, P02) sobre los casos de casos.jsonl, viendo el mundo como
estaba al corte, y guarda lo que decidió.

    python evals/credito/correr.py --ids c03,c07,c14,c26,c31 [--salida baseline] [--paralelo 1]

Lo que ve el agente es lo del corte y nada posterior:
- La fecha del mensaje es la del corte.
- ficha_cliente y cartera_vencida se reemplazan por sus versiones a la fecha (ficha_a_fecha y la antigüedad FIFO al corte),
  sin categoría crediticia (el ERP sólo guarda la actual) y sin límites (el ERP no tiene límites cargados).
- El costo de capital es el WACC del ejercicio que cierra en el corte, no el último.
- Cada caso corre con su propia base de agentes (vacía): no ve las propuestas reales de hoy.
- Sin delegar en la Ejecutiva: se mide la decisión del Supervisor (y la corrida cuesta la mitad).

Escribe en .claude/hillclimb/credito/<salida>/: results.jsonl (una línea por caso), traces/<id>.json y errors.jsonl.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import sqlite3
import sys
import threading
import time
import types
from concurrent.futures import ThreadPoolExecutor

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(AQUI))

import armar_casos as AC  # noqa: E402

from agentes import almacen as A  # noqa: E402
from agentes import herramientas as H  # noqa: E402
from agentes import motor as M  # noqa: E402
from agentes import plantel as P  # noqa: E402

AGENTE = "sup_cc"
PRECIO = {"in": 4.0, "cache_escrito": 5.0, "cache_leido": 0.20, "out": 20.0}     # USD por millón de tokens, Opus 5.5
TAREA = ("Revisá el crédito del cliente {cliente} con la información disponible hoy. Decidí si hay que restringirle el crédito "
         "(bloquear la venta a crédito y las entregas, o pedir garantía o cobro previo) o mantenerle las condiciones. "
         "Si corresponde restringir, registrá la propuesta. Terminá tu respuesta con estas dos líneas, exactamente así:\n"
         "DECISIÓN: RESTRINGIR o DECISIÓN: MANTENER\n"
         "PROBABILIDAD DE MORA: N % (tu estimación de que dentro de 12 meses el cliente deba 5.000 USD o más vencidos hace más de 90 días)")

# La evidencia de señales que ve el agente, medida en la ventana anterior a los casos (corte 30/06/2024 → 30/06/2025), que ya
# se conocía al corte de los casos: la de plantel.EVIDENCIA_P02 (2025 → 2026) es justo lo que el agente tiene que adivinar.
EVIDENCIA_AL_CORTE = {"ventana": "corte 30/06/2024, resultado 30/06/2025", "clientes": 535, "base": 6.2, "base_sin_30": 2.7,
                      "senales": [("vencido a más de 30 días", 34.5, 2.7), ("no compró en los últimos 12 meses", 26.3, 3.8),
                                  ("saldo mayor que lo que compró en 12 meses", 15.1, 1.2), ("ventas de 12 meses cayeron a menos de la mitad", 10.2, 5.2),
                                  ("saldo de 100.000 USD o más", 13.1, 4.9), ("plazo pactado de 180 días o más", 4.3, 7.9),
                                  ("ventas multiplicadas por 3 o más", 1.4, 6.9), ("cliente nuevo (sin compras 12 a 24 meses antes)", 1.7, 6.7)],
                      "nota_sin_30": "Entre los clientes sin nada vencido a más de 30 días, los que no compraron en 12 meses tuvieron 0 % de mora "
                                     "(0 de 28); lo que más subió fue saldo de 100.000 USD o más (9,0 %) y ventas caídas a la mitad (8,7 %): con estos "
                                     "datos la mora ahí es poco previsible y hace falta información externa (Nosis)."}

_local = threading.local()


# ------------------------------------------------------------------ el mundo al corte
def _con_aislada():
    c = sqlite3.connect(_local.db, timeout=30)
    c.executescript(A.ESQUEMA)
    if "pendiente_de" not in {r[1] for r in c.execute("PRAGMA table_info(propuestas)")}:
        c.execute("ALTER TABLE propuestas ADD COLUMN pendiente_de TEXT")
    return c


def _costo_capital_al_corte() -> dict:
    import rentabilidad
    ej = int(_local.corte[:4])
    x = next(f for f in rentabilidad.serie()["filas"] if f["ej"] == ej)
    return {"ejercicio": x["ej"], "wacc": round(x["wacc"], 4), "tasa_impuesto": rentabilidad.T,
            "uso": "Efecto anual en el EVA de liberar capital = capital liberado × wacc; de cortar ventas = − margen perdido × (1 − tasa_impuesto)."}


def _ficha_al_corte(ctx, cliente: int) -> dict:
    import clientes as C
    f = AC.ficha_a_fecha(C._ej_int, int(cliente), _local.corte)
    if not f.get("alta") and not f.get("saldo") and not f.get("venta_12m"):
        return {"error": f"No existe el cliente {cliente}."}
    k = _costo_capital_al_corte()
    f["categoria"] = None
    f["costo_capital"] = k
    f["costo_capital_anual_saldo"] = round(max(0.0, f["saldo"]) * k["wacc"])
    f["campos"]["categoria"] = "no disponible a esa fecha"
    return f


def _cartera_al_corte(ctx, top: int = 20, minimo_usd: float = 5000) -> dict:
    import clientes as C
    from clientes.analisis import _f, _rows
    cl, tot = [], {"saldo": 0.0, "vencido": 0.0, "mas_30": 0.0, "mas_90": 0.0}
    for r in _rows(C._ej_int, AC._antiguedad(_local.corte), 100000):
        b = AC._buckets(r, _f)
        if b["saldo"] <= 1:
            continue
        for x in tot:
            tot[x] += b[x]
        if b["vencido"] >= minimo_usd:
            cl.append({"cliente": int(_f(r["id"])), "categoria": None, "limite": 0, **{x: round(v) for x, v in b.items() if x != "no_vencido"},
                       "sin_limite": True})
    cl.sort(key=lambda x: -x["mas_30"] - x["vencido"] / 10)
    k = _costo_capital_al_corte()
    for x in cl:
        x["costo_capital_anual"] = round(x["vencido"] * k["wacc"])
    return {"fecha_de_los_datos": _local.corte, "totales_usd": {x: round(v) for x, v in tot.items()}, "clientes_con_vencido": len(cl),
            "sin_limite_cargado": len(cl), "top": cl[:max(1, min(int(top), 60))], "limites_en_erp": {"con_limite": 0}, "costo_capital": k,
            "nota": "Antigüedad FIFO sobre la cuenta corriente en USD al cierre del día; los cheques en cartera no están descontados. "
                    "El ERP no tiene límites de crédito cargados: proponer «límite en 0» no cambia nada; la acción efectiva es bloquear "
                    "la venta a crédito y las entregas, o cargar un límite positivo."}


class _Fecha(dt.date):
    @classmethod
    def today(cls):
        return dt.date.fromisoformat(_local.corte)


def _parchear():
    A.con = _con_aislada
    H.costo_capital = _costo_capital_al_corte
    H.FUNCIONES["ficha_cliente"] = (_ficha_al_corte, "clientes")
    H.FUNCIONES["cartera_vencida"] = (_cartera_al_corte, "clientes")
    M.dt = types.SimpleNamespace(date=_Fecha, datetime=dt.datetime)
    P.EVIDENCIA_P02 = EVIDENCIA_AL_CORTE
    original = P.plantel

    def plantel(*a, **k):
        pl = original(*a, **k)
        pl[AGENTE] = {**pl[AGENTE], "herramientas": [h for h in pl[AGENTE]["herramientas"] if h not in ("delegar", "listar_propuestas")]}
        return pl
    P.plantel = plantel


class _Medidor:
    """Envuelve el cliente de la API para sumar el uso exacto de cada llamada."""

    def __init__(self, cliente):
        self._c, self.uso, self.llamadas = cliente, {"in": 0, "cache_escrito": 0, "cache_leido": 0, "out": 0}, 0
        self.beta = types.SimpleNamespace(messages=types.SimpleNamespace(create=self._create))

    def _create(self, **k):
        r = self._c.beta.messages.create(**k)
        u = getattr(r, "usage", None)
        self.llamadas += 1
        for x, campo in (("in", "input_tokens"), ("cache_escrito", "cache_creation_input_tokens"),
                         ("cache_leido", "cache_read_input_tokens"), ("out", "output_tokens")):
            self.uso[x] += getattr(u, campo, 0) or 0
        return r

    def costo(self) -> float:
        return sum(self.uso[x] * PRECIO[x] for x in PRECIO) / 1e6


# ------------------------------------------------------------------ correr y leer la respuesta
def leer_decision(texto: str) -> tuple[str | None, float | None]:
    d = re.findall(r"DECISI[ÓO]N:\s*\**\s*(RESTRINGIR|MANTENER)", texto or "", re.I)
    p = re.findall(r"PROBABILIDAD DE MORA:\s*\**\s*(\d+(?:[.,]\d+)?)\s*%", texto or "", re.I)
    return (d[-1].upper() if d else None), (float(p[-1].replace(",", ".")) / 100 if p else None)


def correr_caso(caso: dict, carpeta: pathlib.Path) -> dict:
    _local.corte = caso["corte"]
    _local.db = str(carpeta / "bases" / f"{caso['prompt_id']}.sqlite")
    pathlib.Path(_local.db).unlink(missing_ok=True)
    med = _Medidor(M._cliente())
    t0 = time.time()
    r = M.correr(AGENTE, TAREA.format(cliente=caso["cliente"]), "medicion", cliente=med)
    decision, prob = leer_decision(r["resultado"])
    traza = A.corrida(r["corrida"])
    (carpeta / "traces" / f"{caso['prompt_id']}.json").write_text(json.dumps(traza, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    herr = [p["nombre"] for p in traza["pasos"] if p["tipo"] == "herramienta"]
    return {"prompt_id": caso["prompt_id"], "cliente": caso["cliente"], "tags": caso["tags"], "mora_12m": caso["mora_12m"],
            "estado": r["estado"], "decision": decision, "restringe": None if decision is None else decision == "RESTRINGIR",
            "probabilidad": prob, "propuestas": len(r["propuestas"]), "herramientas": herr, "llamadas": med.llamadas,
            "uso": med.uso, "costo_usd": round(med.costo(), 4), "segundos": round(time.time() - t0, 1),
            "respuesta": (r["resultado"] or "")[-1500:]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", default="", help="casos separados por coma (vacío = todos)")
    ap.add_argument("--salida", default="baseline")
    ap.add_argument("--paralelo", type=int, default=1)
    a = ap.parse_args()
    if not M.credencial():
        sys.exit("Falta la credencial de la API (ANTHROPIC_API_KEY o ANTHROPIC_API_KEY_FILE).")
    casos = [json.loads(x) for x in (AQUI / "casos.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    if a.ids:
        ids = a.ids.split(",")
        casos = [c for c in casos if c["prompt_id"] in ids]
    carpeta = RAIZ / ".claude" / "hillclimb" / "credito" / a.salida
    for sub in ("traces", "bases"):
        (carpeta / sub).mkdir(parents=True, exist_ok=True)
    _parchear()
    lock = threading.Lock()

    def uno(caso):
        try:
            res = correr_caso(caso, carpeta)
        except Exception as e:
            res = {"prompt_id": caso["prompt_id"], "estado": "error", "decision": None, "error": f"{type(e).__name__}: {e}"}
        with lock:
            with open(carpeta / "results.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps(res, ensure_ascii=False) + "\n")
            if res.get("estado") != "terminada" or res.get("decision") is None:
                with open(carpeta / "errors.jsonl", "a", encoding="utf-8") as fh:
                    fh.write(json.dumps({k: res.get(k) for k in ("prompt_id", "estado", "error", "respuesta")}, ensure_ascii=False) + "\n")
            print(res["prompt_id"], res.get("estado"), res.get("decision"), res.get("probabilidad"), res.get("costo_usd"), res.get("segundos"), flush=True)
        return res

    with ThreadPoolExecutor(max_workers=max(1, a.paralelo)) as ex:
        out = list(ex.map(uno, casos))
    print(f"{len(out)} casos · {sum(r.get('costo_usd') or 0 for r in out):.2f} USD")


if __name__ == "__main__":
    main()
