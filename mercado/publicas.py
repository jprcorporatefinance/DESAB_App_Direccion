"""Fuentes públicas del agro que no tienen API: pizarra de la Cámara Arbitral de Rosario y estimaciones GEA de la Bolsa de Rosario.

    python -X utf8 -m mercado.publicas        -> baja las dos y guarda

  pizarra_rosario()  precios de pizarra del día (Cámara Arbitral de Cereales, BCR) en $/t y US$/t, con el TC BNA que usa la Cámara.
                     Cada corrida agrega el día a datos/mercado.sqlite (series «cac_pizarra_usd:<grano>» y «cac_pizarra_ars:<grano>»),
                     así se arma la historia.
  gea_estimaciones() estimación nacional de producción (área, rinde, producción) de la campaña en curso y la anterior, y el último
                     informe mensual (título, fecha, resumen, PDF). Se guarda en datos/mercado/gea.json con su historia.
Sólo lee páginas públicas; no envía datos. La Bolsa de Cereales de Buenos Aires rechaza la descarga automática (403).
"""
from __future__ import annotations

import datetime as dt
import html
import json
import pathlib
import re
import sqlite3
import urllib.request

RAIZ = pathlib.Path(__file__).resolve().parent.parent
DB = RAIZ / "datos" / "mercado.sqlite"
GEA_JSON = RAIZ / "datos" / "mercado" / "gea.json"
UA = {"User-Agent": "Mozilla/5.0 (DESAB plataforma; lectura de datos públicos)"}
URL_PIZARRA = "https://www.cac.bcr.com.ar/es/precios-de-pizarra"
URL_GEA = "https://www.bcr.com.ar/es/mercados/gea/estimaciones-nacionales-de-produccion/estimaciones"


def _texto(url: str) -> tuple[str, str]:
    raw = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read().decode("utf-8", "replace")
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))), raw


def _num(s: str) -> float | None:
    s = s.strip().replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def pizarra_rosario(guardar: bool = True) -> dict:
    t, _ = _texto(URL_PIZARRA)
    m = re.search(r"Pizarra del d[ií]a (\d{2}/\d{2}/\d{4})", t)
    fecha = dt.datetime.strptime(m.group(1), "%d/%m/%Y").date().isoformat() if m else None
    precios = {}
    for g in ("Trigo", "Maíz", "Girasol", "Soja", "Sorgo"):
        mm = re.search(g + r"\s+(S/C\s+)?(\(E\)\s*)?\$\s*([\d.,]+)\s+US\$\s*(\(E\)\s*)?([\d.,]+)", t)
        if mm:
            precios[g] = {"ars_t": _num(mm.group(3)), "usd_t": _num(mm.group(5)),
                          "estimado": bool(mm.group(2) or mm.group(4)), "sin_cotizacion": bool(mm.group(1))}
    tc = re.search(r"TC BNA Divisas Comprador (\d{2}/\d{2}/\d{4}): \$\s*([\d.,]+)", t)
    out = {"fecha": fecha, "precios": precios, "tc_bna_comprador": _num(tc.group(2)) if tc else None,
           "condicion": "$/t, entrega inmediata, pago contado, sobre camión o vagón en zona Rosario; (E) = estimado por la Cámara",
           "fuente": URL_PIZARRA}
    if guardar and fecha and precios:
        c = sqlite3.connect(DB)
        try:
            for g, p in precios.items():
                k = g.replace("í", "i")
                for sid, v in ((f"cac_pizarra_usd:{k}", p["usd_t"]), (f"cac_pizarra_ars:{k}", p["ars_t"])):
                    if v is not None:
                        c.execute("DELETE FROM series WHERE id=? AND fecha=?", (sid, fecha))
                        c.execute("INSERT INTO series(id, fecha, valor) VALUES(?,?,?)", (sid, fecha, v))
            c.commit()
        finally:
            c.close()
    return out


def gea_estimaciones(guardar: bool = True) -> dict:
    t, raw = _texto(URL_GEA)
    cultivos = {}
    for g in ("Trigo", "Maiz", "Soja", "Girasol"):
        m = re.search(g + r" Area Sembrada Rinde Produccion (.*?)(?= (?:Trigo|Maiz|Soja|Girasol) Area Sembrada| Informe de Estimaci)", t)
        if not m:
            continue
        camp = {}
        for cm in re.finditer(r"(\d{4}/\d{4}) ([\d,.]*) ?MILLONES HA ([\d,.]*) ?QQ/HA ([\d,.]*) ?MILLONES TN", m.group(1)):
            camp[cm.group(1)] = {"area_mha": _num(cm.group(2)) if cm.group(2) else None, "rinde_qq_ha": _num(cm.group(3)) if cm.group(3) else None,
                                 "produccion_mt": _num(cm.group(4)) if cm.group(4) else None}
        cultivos[g] = camp
    inf = re.search(r"Informe de Estimación Mensual Nacional (.*?) Descargar - (\d{1,2} de \w+ de \d{4}) Por ([^.]+?) (.{0,900})", t)
    pdf = re.findall(r'href="([^"]+\.pdf)"', raw)
    out = {"bajado": dt.date.today().isoformat(), "cultivos": cultivos,
           "informe": {"titulo": inf.group(1).strip() if inf else None, "fecha": inf.group(2) if inf else None,
                       "autor": inf.group(3).strip() if inf else None, "resumen": inf.group(4).strip() if inf else None,
                       "pdf": pdf[0] if pdf else None},
           "nota": "Campaña en curso sin rinde ni producción = todavía no estimada por GEA.", "fuente": URL_GEA}
    if guardar and cultivos:
        GEA_JSON.parent.mkdir(parents=True, exist_ok=True)
        prev = json.loads(GEA_JSON.read_text(encoding="utf-8")) if GEA_JSON.exists() else {}
        hist = prev.get("historia", [])
        hist = [h for h in hist if h.get("bajado") != out["bajado"]] + [{"bajado": out["bajado"], "cultivos": cultivos,
                                                                         "informe_fecha": out["informe"]["fecha"]}]
        GEA_JSON.write_text(json.dumps({**out, "historia": hist[-120:]}, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def leer_gea() -> dict:
    return json.loads(GEA_JSON.read_text(encoding="utf-8")) if GEA_JSON.exists() else {}


if __name__ == "__main__":
    p = pizarra_rosario()
    print("Pizarra", p["fecha"], {g: v["usd_t"] for g, v in p["precios"].items()}, "TC", p["tc_bna_comprador"])
    g = gea_estimaciones()
    print("GEA", {k: v for k, v in g["cultivos"].items()}, "|", g["informe"]["titulo"], g["informe"]["fecha"])
