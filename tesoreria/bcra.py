"""Tesorería · conexión con las APIs públicas del BCRA (07/11/2026).

Sin clave ni usuario: https://api.bcra.gob.ar (Estadísticas v4.0 y Central de Deudores v1.0). Cada respuesta se guarda en
el SQLite del módulo (tabla bcra_cache) con su fecha de lectura. Así la proyección nunca llama a internet: lee lo
guardado, y si el BCRA no responde se sigue con lo último que hay y queda avisado.

Qué se usa:
* TC de la foto = «Tipo de cambio mayorista de referencia» (Com. A 3500, serie 5) del día de la foto o del hábil
  anterior. Antes salía de monedas_cotiza del ERP, que el 26/10 tenía cargado el del 23/10 (1.528 contra 1.540,48).
* Tasas para el planificador y el CFO (en tanto por uno):
  - financiamiento = adelantos en cuenta corriente a empresas (serie 145; si falta, 13);
  - documentos a sola firma (serie 1216), como alternativa;
  - colocación = plazo fijo en pesos de personas jurídicas (serie 1192);
  - BADLAR privados (serie 7), de referencia.
  Reemplazan los fijos de 45 % y 30 % que tenía el módulo.
* Central de Deudores por CUIT del librador de cada cheque en cartera: peor situación del último período y cheques
  rechazados sin pagar. Ajusta la probabilidad de cobro del cheque (regla en `prob_cheque`, hipótesis H14 del registro
  de aprendizaje). Se consulta al actualizar la foto, no al proyectar. Los CUIT se mandan al BCRA, que es la fuente
  pública oficial de esa información.
"""
from __future__ import annotations

import datetime as dt
import json
import time
import urllib.error
import urllib.request

BASE = "https://api.bcra.gob.ar"
AGENTE = "DESAB-plataforma/1.0 (tesoreria)"
SERIES = {"tc_referencia": 5, "tc_minorista": 4, "badlar": 7, "adelantos": 145, "adelantos_alt": 13,
          "documentos": 1216, "plazo_fijo_pj": 1192, "plazo_fijo_usd_pj": 1195}
ESQUEMA = """CREATE TABLE IF NOT EXISTS bcra_cache(clave TEXT PRIMARY KEY, data TEXT, t TEXT);"""


def _q():
    from . import servicio as S
    S.q(ESQUEMA)
    return S.q


def _get(ruta: str, timeout: int = 20):
    req = urllib.request.Request(BASE + ruta, headers={"User-Agent": AGENTE, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode("utf-8"))
        except Exception:
            return {"status": e.code, "errorMessages": [str(e)]}


def _guardar(clave, data):
    _q()("INSERT OR REPLACE INTO bcra_cache(clave,data,t) VALUES(?,?,?)",
         (clave, json.dumps(data, ensure_ascii=False), dt.datetime.now().isoformat(timespec="seconds")))


def _leer(clave):
    r = _q()("SELECT data,t FROM bcra_cache WHERE clave=?", (clave,), uno=True)
    return (json.loads(r[0]), r[1]) if r else (None, None)


# ------------------------------------------------------------------ series
def bajar_serie(nombre: str, desde: str, hasta: str) -> list:
    sid = SERIES[nombre]
    d = _get(f"/estadisticas/v4.0/monetarias/{sid}?desde={desde}&hasta={hasta}")
    det = []
    for r in d.get("results") or []:
        det += r.get("detalle") or []
    if det:
        viejo, _ = _leer(f"serie:{nombre}")
        m = {x["fecha"]: x["valor"] for x in (viejo or [])}
        m.update({x["fecha"]: float(x["valor"]) for x in det})
        _guardar(f"serie:{nombre}", [{"fecha": k, "valor": v} for k, v in sorted(m.items())])
    return det


def valor(nombre: str, fecha: str):
    """Último valor guardado con fecha <= `fecha`: (valor, fecha del dato) o (None, None)."""
    s, _ = _leer(f"serie:{nombre}")
    xs = [x for x in (s or []) if x["fecha"] <= fecha[:10]]
    return (xs[-1]["valor"], xs[-1]["fecha"]) if xs else (None, None)


def tasas(fecha: str) -> dict:
    out = {}
    for k in ("adelantos", "documentos", "plazo_fijo_pj", "badlar", "plazo_fijo_usd_pj"):
        v, f = valor(k, fecha)
        if v is None and k == "adelantos":
            v, f = valor("adelantos_alt", fecha)
        out[k] = {"tna": v / 100 if v is not None else None, "fecha": f}
    return out


# ------------------------------------------------------------------ central de deudores
def deudor(cuit: str, max_dias: int = 30) -> dict | None:
    """Situación de un CUIT (guardada hasta `max_dias` días). Devuelve un resumen, no la respuesta entera."""
    cuit = "".join(ch for ch in str(cuit or "") if ch.isdigit())
    if len(cuit) != 11:
        return None
    viejo, t = _leer(f"deudor:{cuit}")
    if viejo and t and (dt.datetime.now() - dt.datetime.fromisoformat(t)).days < max_dias:
        return viejo
    d = _get(f"/centraldedeudores/v1.0/Deudas/{cuit}")
    c = _get(f"/centraldedeudores/v1.0/Deudas/ChequesRechazados/{cuit}")
    res = {"cuit": cuit, "situacion": None, "periodo": None, "deuda_miles": 0.0, "entidades": 0,
           "rechazados_sin_pagar": 0, "rechazados_monto": 0.0, "encontrado": False}
    per = ((d.get("results") or {}).get("periodos") or []) if d.get("status") == 200 else []
    if per:
        ult = per[0]
        ents = ult.get("entidades") or []
        res.update(encontrado=True, periodo=ult.get("periodo"), entidades=len(ents),
                   situacion=max((e.get("situacion") or 1) for e in ents) if ents else 1,
                   deuda_miles=sum(float(e.get("monto") or 0) for e in ents))
    if c.get("status") == 200:
        res["encontrado"] = True
        for causal in (c.get("results") or {}).get("causales") or []:
            for ent in causal.get("entidades") or []:
                for ch in ent.get("detalle") or []:
                    if not ch.get("fechaPago") and str(causal.get("causal", "")).upper().startswith("SIN FONDOS"):
                        res["rechazados_sin_pagar"] += 1
                        res["rechazados_monto"] += float(ch.get("monto") or 0)
    _guardar(f"deudor:{cuit}", res)
    return res


def prob_cheque(base: float, info: dict | None) -> tuple[float, str]:
    """Probabilidad de cobro de un cheque según el librador (H14, a calibrar con los rechazos reales)."""
    if not info or not info.get("encontrado"):
        return base, "sin dato BCRA"
    if info.get("rechazados_sin_pagar", 0) > 0:
        return min(base, 0.80), f"librador con {info['rechazados_sin_pagar']} cheques rechazados sin fondos impagos"
    s = info.get("situacion") or 1
    if s >= 3:
        return min(base, 0.85), f"situación {s} en la Central de Deudores"
    if s == 2:
        return min(base, 0.93), "situación 2 en la Central de Deudores"
    return base, "situación 1"


# ------------------------------------------------------------------ actualización
def actualizar(cuits=(), dias=45, pausa=0.15) -> dict:
    """Baja las series de los últimos `dias` días y la situación de los CUIT pedidos. No falla: devuelve avisos."""
    hoy = dt.date.today()
    desde = (hoy - dt.timedelta(days=dias)).isoformat()
    out = {"series": {}, "deudores": 0, "avisos": []}
    for k in SERIES:
        try:
            out["series"][k] = len(bajar_serie(k, desde, hoy.isoformat()))
        except Exception as e:
            out["avisos"].append(f"BCRA serie {k}: {type(e).__name__}: {e}"[:200])
    for cu in dict.fromkeys(c for c in cuits if c):
        try:
            if deudor(cu):
                out["deudores"] += 1
            time.sleep(pausa)
        except Exception as e:
            out["avisos"].append(f"BCRA deudor {cu}: {type(e).__name__}"[:120])
    _guardar("ultima_actualizacion", {"t": dt.datetime.now().isoformat(timespec="seconds"), **out})
    return out


def estado() -> dict:
    u, _ = _leer("ultima_actualizacion")
    return u or {"t": None}
