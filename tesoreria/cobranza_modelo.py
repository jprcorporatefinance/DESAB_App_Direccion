"""Tesorería · fechas de cobro de las facturas de clientes según el modelo de cobranza (`prediccion/cobranza_produccion.py`).

Cada FC/ND por vencer se reparte en 10 fechas de igual peso: vencimiento + atraso esperado del modelo + los deciles de
sus errores en validación. Las fechas anteriores a hoy se descartan (la factura sigue abierta: no se cobró antes) y el
importe se reparte entre las que quedan. La probabilidad pasa a ser la porción que el cliente suele cobrar en caja
(el resto se cancela con notas de crédito, compensaciones o no entra en los 182 días).

Las vencidas no pasan por el modelo: el modelo predice desde la emisión, no condicionado a llevar días de atraso;
siguen con la regla de recupero de vencidas.
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib

ARCHIVO = pathlib.Path(__file__).resolve().parents[1] / "datos" / "prediccion" / "cobranza_modelo.json"
_cache = {"mtime": None, "datos": None}


def datos():
    """El JSON del modelo (se relee sólo si cambió el archivo). None si no está."""
    try:
        m = ARCHIVO.stat().st_mtime
    except OSError:
        return None
    if _cache["mtime"] != m:
        d = json.loads(ARCHIVO.read_text(encoding="utf-8"))
        n = d["nucleo"]
        d["deciles"] = [n[i] for i in range(2, len(n), 5)]      # cuantiles 5 %, 15 % … 95 %
        _cache.update(mtime=m, datos=d)
    return _cache["datos"]


def version():
    """Marca del archivo del modelo, para las claves de caché (cambia al reentrenar)."""
    try:
        return ARCHIVO.stat().st_mtime
    except OSError:
        return None


def info():
    d = datos()
    if not d:
        return None
    return {k: d[k] for k in ("modelo", "fecha_datos", "generado", "backtest", "abiertas", "n_entrenamiento")}


def fechas(p, vto: dt.date, hoy: dt.date):
    """(fechas de cobro >= hoy, porción en caja, fuente) para una partida de cobranza de clientes, o None si no aplica."""
    d = datos()
    if not d:
        return None
    tipo = str(p.get("detalle") or "").split(" ")[0]
    if tipo not in ("FC", "ND"):
        return None
    ident = str(p.get("key") or "").split(":")[1:2]
    pr, fuente = d["facturas"].get(ident[0]) if ident else None, "factura"
    if pr is None:
        pr, fuente = d["clientes"].get(str(p.get("tercero") or "")), "cliente"
    if pr is None:
        pr, fuente = d["global"], "promedio"
    atraso, porcion = pr
    fs = [vto + dt.timedelta(days=round(max(-182.0, min(182.0, atraso + r)))) for r in d["deciles"]]
    fs = sorted(f for f in fs if f >= hoy)
    if not fs:
        return None
    return fs, float(porcion), fuente
