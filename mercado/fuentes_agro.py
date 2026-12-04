"""Variables del productor que DESAB no medía (capítulo 11 del manual, «lo que falta medir»), como series del SQLite `mercado`.

Cada bajar_x() devuelve ({serie_id: [(fecha, valor)]}, detalle), igual que las de fuentes.py, y se registra en
fuentes.FUENTES. Ninguna consulta lleva datos de DESAB: sólo identificadores públicos (posiciones NCM, variables del
BCRA, nombres de archivo de los informes oficiales).

  retenciones   Derechos de exportación de soja, maíz y trigo: tabla de decretos del PEN (InfoLEG / Boletín Oficial),
                verificada artículo por artículo el 04/12/2026. Escalón diario hasta hoy; el cronograma futuro del
                Decreto 423/2026 queda en RETENCIONES_FUTURAS para el optimizador (no se guarda como dato «real»).
  margenes      MAGyP · Informe trimestral de Márgenes y Resultados (PDF): margen bruto USD/ha por cultivo y región y
                costo del arrendamiento (USD/ha y quintales de soja por hectárea).
  compras       MAGyP · Compras y DJVE de granos (semanal, SIO-Granos): compras de exportación e industria por campaña;
                con la producción (MAGyP serie anual + GEA de la BCR para las campañas que el MAGyP todavía no
                cerró) se obtiene el grano todavía no comprado al productor.
  tasas_agro    BCRA · API v4.0: tasa de documentos a sola firma a PyMEs, en pesos (var. 1929) y en dólares (var. 1963).
                El BCRA no publica tasas por actividad (agro): es la línea con la que se financia el productor PyME.
  brasil        FRED DEXBZUS (real por dólar, diario) y Comexstat (MDIC, Brasil): valor unitario FOB de exportación de
                soja (NCM 12019000) y maíz (NCM 10059010), USD/t por mes.
  china_ai      Comexstat: valor unitario FOB de las importaciones brasileñas DESDE CHINA de glifosato técnico
                (NCM 29319032 hasta 2016 → 29313912 2017–mar-2022 → 29314914 desde abr-2022) y de atrazina (29336913), USD/kg.
                Agropages y CCM (precio en el mercado chino) piden suscripción: no hay fuente libre; queda la carga manual.
  manual_agro   Carga manual: cada CSV en datos/mercado_manual/<serie_id>.csv con columnas «fecha,valor,fuente»
                (fecha AAAA-MM-DD, valor con punto decimal, fuente = de dónde salió el número). Los archivos que empiezan
                con «_» no se leen (plantilla). Sirve para cotizaciones de Agropages/CCM o del alquiler de la Bolsa local.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import re
import time
import unicodedata
import urllib.parse

import nucleo as N
from . import fuentes as F

DIR_MANUAL = N.TRABAJO / "mercado_manual"

# ====================================================================== 1 · derechos de exportación
# (vigencia desde, {grano: alícuota}, cita). Sólo cambia lo que se indica; lo demás sigue igual. Posiciones NCM:
# soja 1201.90.00 · maíz 1005.90.10 (en grano, excepto pisingallo y flint) · trigo 1001.99.00 (trigo pan).
RETENCIONES = [
    ("2020-03-05", {"soja": .33, "maiz": .12, "trigo": .12},
     "Decreto 230/2020 (B.O. 05/03/2020, vigencia el día de publicación), Anexo I: 1201.90.00 33 %, 1005.90.10 12 %. "
     "Trigo 1001.99.00: 12 % del art. 1 del Decreto 793/2018, sin el tope de $ 4 por dólar desde el Decreto 37/2019 (B.O. 14/12/2019)"),
    ("2020-10-06", {"soja": .30},
     "Decreto 790/2020 (B.O. 05/10/2020, vigencia día siguiente), Anexo: 1201.90.00 30 % en octubre 2020"),
    ("2020-11-01", {"soja": .315}, "Decreto 790/2020, Anexo: 31,5 % desde el 1/11/2020"),
    ("2020-12-01", {"soja": .32}, "Decreto 790/2020, Anexo: 32 % desde el 1/12/2020"),
    ("2021-01-01", {"soja": .33, "trigo": .12},
     "Decreto 790/2020, Anexo: 33 % desde el 1/1/2021. Trigo 1001.99.00 12 % por el Decreto 1060/2020 (vigencia 01/01/2021)"),
    ("2025-01-27", {"soja": .26, "maiz": .095, "trigo": .095},
     "Decreto 38/2025 (B.O. 27/01/2025, vigencia el día de publicación), art. 2 y Anexo II: alícuota temporaria hasta el 30/06/2025"),
    ("2025-07-01", {"soja": .33, "maiz": .12},
     "Vence el art. 2 del Decreto 38/2025: vuelven las alícuotas anteriores. El Decreto 439/2025 (vigencia 01/07/2025) "
     "prorroga hasta el 31/03/2026 sólo trigo y cebada (1001.99.00 9,5 %)"),
    ("2025-08-01", {"soja": .26, "maiz": .095, "trigo": .095},
     "Decreto 526/2025 (B.O. 31/07/2025, vigencia día siguiente), Anexo: 1201.90.00 26 %, 1005.90.10 9,5 %, 1001.99.00 9,5 %"),
    ("2025-09-23", {"soja": 0.0, "maiz": 0.0, "trigo": 0.0},
     "Decreto 682/2025 (B.O. 22/09/2025, vigencia día siguiente): 0 % hasta el 31/10/2025 o hasta registrar DJVE por USD 7.000 M"),
    ("2025-09-25", {"soja": .26, "maiz": .095, "trigo": .095},
     "Cupo de USD 7.000 M del Decreto 682/2025 alcanzado el 24/09/2025 (comunicado de ARCA): vuelven las alícuotas del Decreto 526/2025"),
    ("2025-12-12", {"soja": .24, "maiz": .085, "trigo": .075},
     "Decreto 877/2025 (B.O. 12/12/2025, vigencia el día de publicación), Anexo: 1201.90.00 24 %, 1005.90.10 8,5 %, 1001.99.00 7,5 %"),
    ("2026-06-04", {"trigo": .055},
     "Decreto 423/2026 (B.O. 03/06/2026, vigencia día siguiente), Anexo I: 1001.99.00 5,5 %. Soja 24 % y maíz 8,5 % sin cambio en 2026 (Anexo II)"),
]
# Cronograma ya decretado (Decreto 423/2026, Anexo II, por fecha de inicio del período de embarque de la DJVE).
_S27 = [23.75, 23.5, 23.25, 23.0, 22.75, 22.5, 22.25, 22.0, 21.75, 21.5, 21.25, 21.0]
_S28 = [20.5, 20.0, 19.5, 19.0, 18.5, 18.0, 17.5, 17.0, 16.5, 16.0, 15.5, 15.0]
_M27 = [8.25] * 3 + [8.0] * 3 + [7.75] * 3 + [7.5] * 3
_M28 = [7.0] * 3 + [6.5] * 3 + [6.0] * 3 + [5.5] * 3
RETENCIONES_FUTURAS = [(f"{a}-{m + 1:02d}-01", {"soja": s / 100, "maiz": mz / 100},
                       f"Decreto 423/2026, Anexo II: cronograma {m + 1:02d}/{a}")
                       for a, S, M in ((2027, _S27, _M27), (2028, _S28, _M28)) for m, (s, mz) in enumerate(zip(S, M))]
RETENCIONES_VERIFICADAS = "2026-12-04"


def retencion_vigente(fecha: str, grano: str, futuras: bool = True) -> tuple[float | None, str | None]:
    """Alícuota vigente a una fecha (incluye el cronograma futuro decretado si futuras=True) y la norma que la fija."""
    v, cita = None, None
    for f, al, c in RETENCIONES + (RETENCIONES_FUTURAS if futuras else []):
        if f > fecha:
            break
        if grano in al:
            v, cita = al[grano], c
    return v, cita


def bajar_retenciones() -> tuple[dict, str]:
    """No baja nada: escribe el escalón diario de la tabla de decretos desde 2020-03-05 hasta hoy."""
    hoy = dt.date.today()
    out = {}
    for g in ("soja", "maiz", "trigo"):
        pts, d = [], dt.date(2020, 3, 5)
        while d <= hoy:
            pts.append((d.isoformat(), retencion_vigente(d.isoformat(), g, futuras=False)[0]))
            d += dt.timedelta(days=1)
        out[f"dex_{g}"] = pts
    act = {g: retencion_vigente(hoy.isoformat(), g, futuras=False) for g in ("soja", "maiz", "trigo")}
    return out, (f"tabla de {len(RETENCIONES)} cambios verificada en InfoLEG al {RETENCIONES_VERIFICADAS} · hoy soja {act['soja'][0]:.2%}, "
                 f"maíz {act['maiz'][0]:.2%}, trigo {act['trigo'][0]:.2%} · un decreto nuevo se agrega a mano en RETENCIONES")


# ====================================================================== 2 · márgenes y arrendamiento (MAGyP)
MARGENES_IDX = "https://www.magyp.gob.ar/sitio/areas/analisis_economico/margenes/"
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
         "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
# regiones del informe donde están las plazas de DESAB (ver mercado/zonas.py · region_de)
REGIONES_DESAB = ["nucleo_sur", "nucleo_norte", "oeste_ba_lp", "sur_cordoba"]
_CULT = r"Trigo/Soja|Cebada/Soja|Soja 1[°º]|Soja 2[°º]|Trigo|Ma[ií]z|Girasol|Cebada|Sorgo"
_CULT_ID = {"trigo": "trigo", "maiz": "maiz", "maíz": "maiz", "soja 1°": "soja1", "soja 1º": "soja1", "soja 2°": "soja2",
            "soja 2º": "soja2", "girasol": "girasol", "trigo/soja": "trigo_soja", "cebada": "cebada", "sorgo": "sorgo",
            "cebada/soja": "cebada_soja"}


def _sin_tildes(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _region_id(nombre: str) -> str:
    n = re.sub(r"\s+", " ", _sin_tildes(nombre).upper()).strip()
    n = re.sub(r"^REGION\s+", "", n)
    if "NUCLEO NORTE" in n:
        return "nucleo_norte"
    if "NUCLEO SUR" in n:
        return "nucleo_sur"
    if "OESTE" in n and ("BUENOS" in n or "PAMPA" in n) and "SUDOESTE" not in n:
        return "oeste_ba_lp"
    if re.search(r"\bSUR (DE )?CORDOBA", n):
        return "sur_cordoba"
    n = re.sub(r"\(.*?\)|\bZONA\b|\bDE\b|\bDEL\b", " ", n)
    return re.sub(r"[^a-z]+", "_", n.lower()).strip("_")


def _num(s: str) -> float | None:
    s = s.strip()
    if not re.fullmatch(r"-?[\d.]*\d(,\d+)?", s):
        return None
    return float(s.replace(".", "").replace(",", "."))


def _fila(linea: str, n: int) -> list[float | None] | None:
    """Los n valores numéricos del final de una fila del cuadro («226/360» queda como None)."""
    tok = linea.split()
    vals = []
    for t in reversed(tok):
        if len(vals) == n:
            break
        if re.fullmatch(r"[\d.,]+/[\d.,]+|\([A-Z]\)", t):     # «226/360» (doble cultivo) o «(A)» (llamada): sin valor
            vals.append(None)
            continue
        v = _num(t)
        if v is None:
            break
        vals.append(v)
    return list(reversed(vals)) if len(vals) == n else None


def parsear_margenes(texto: str) -> dict:
    """{region_id: {"nombre", "precio": {cult: (valor, unidad)}, "mb": {cult: USD/ha}, "arriendo": {cult: USD/ha}}}."""
    out = {}
    pos = [m.start() for m in re.finditer(r"CULTIVO\s+Unidades", texto)]
    for k, p in enumerate(pos):
        antes = [l.strip() for l in texto[:p].splitlines() if l.strip()]
        nombre = antes[-1] if antes else ""
        if not re.fullmatch(r"[A-ZÁÉÍÓÚÑ0-9 ,.()\-–]+", nombre):   # formato viejo: el nombre está en el título «REGIÓN ...»
            t = texto.rfind("REGI", 0, p)
            nombre = texto[t:texto.find("\n", t)].strip() if t >= 0 else ""
        if not nombre:
            continue
        bloque = texto[p:pos[k + 1] if k + 1 < len(pos) else len(texto)]
        lineas = bloque.splitlines()
        cults = [_CULT_ID.get(c.lower().replace("º", "°"), c.lower()) for c in re.findall(_CULT, lineas[0])]
        if not cults:
            continue
        n = len(cults)
        reg = {"nombre": nombre, "precio": {}, "mb": {}, "arriendo": {}}
        vistos_mb = False
        for l in lineas[1:]:
            ls = l.strip()
            if ls.startswith("Precio a cosecha"):
                u = "qq" if re.search(r"/\s*QQ", ls, re.I) else "t"
                v = _fila(ls, n)
                if v:
                    reg["precio"] = {c: (x, u) for c, x in zip(cults, v) if x is not None}
            elif ls.upper().startswith("MARGEN BRUTO") and not vistos_mb:    # el primero es el de campo propio
                v = _fila(ls, n)
                if v:
                    reg["mb"] = {c: x for c, x in zip(cults, v) if x is not None}
                    vistos_mb = True
            elif ls.startswith("Costo arrendamiento"):
                v = _fila(ls, n)
                if v:
                    reg["arriendo"] = {c: x for c, x in zip(cults, v) if x is not None}
        rid = _region_id(nombre)
        if reg["mb"] and rid:
            out.setdefault(rid, reg)
    return out


def bajar_margenes() -> tuple[dict, str]:
    """Informes trimestrales de Márgenes y Resultados del MAGyP (desde dic-2020; los de 2020 y jun/sep-2021 tienen otro
    formato y se leen si el parser los reconoce). Baja sólo los informes que todavía no están en la base."""
    import pypdf
    h = F.http(MARGENES_IDX, timeout=120)
    links = sorted(set(l for l in re.findall(r'href=["\']([^"\']+\.pdf)', h) if "Margenes Resultados (" in l and "Otros" not in l))
    if not links:
        raise RuntimeError("La página de Márgenes y Resultados del MAGyP no lista informes")
    hechos = set(F.parametro("margenes_procesados", []) or [])
    out, leidos, sin_formato = {}, [], []
    for l in links:
        nom = l.rsplit("/", 1)[-1]
        m = re.search(r"\((\w+) (\d{4})\)", nom)
        if not m or m.group(1).lower() not in MESES:
            continue
        fecha = f"{m.group(2)}-{MESES[m.group(1).lower()]:02d}-01"
        if nom in hechos:
            continue
        url = urllib.parse.urljoin(MARGENES_IDX, urllib.parse.quote(l.replace("//", "/")))
        b = F.http(url, binario=True, timeout=180)
        tx = "\n".join(p.extract_text() or "" for p in pypdf.PdfReader(io.BytesIO(b)).pages)
        R = parsear_margenes(tx)
        if not R:
            sin_formato.append(nom)
            hechos.add(nom)
            continue
        for rid, r in R.items():
            for c, v in r["mb"].items():
                out.setdefault(f"magyp_mb:{rid}:{c}", []).append((fecha, v))
            arr = r["arriendo"].get("soja1")
            pr = r["precio"].get("soja1")
            if arr is not None:
                out.setdefault(f"magyp_arriendo_usd:{rid}", []).append((fecha, arr))
                if pr and pr[0]:     # quintales de soja por hectárea = USD/ha ÷ precio de la soja a cosecha
                    qq = arr / pr[0] if pr[1] == "qq" else arr / pr[0] * 10
                    out.setdefault(f"magyp_arriendo_qq:{rid}", []).append((fecha, round(qq, 2)))
        leidos.append(f"{fecha[:7]} ({len(R)} regiones)")
        hechos.add(nom)
    F.guardar_parametro("margenes_procesados", sorted(hechos), "automático")
    det = f"{len(leidos)} informes nuevos" + (f": {', '.join(leidos[-4:])}" if leidos else "") + \
          (f" · sin el formato de cuadro: {', '.join(sin_formato)}" if sin_formato else "")
    return out, det + f" · {len(links)} informes en {MARGENES_IDX}"


# ====================================================================== 3 · compras de granos y grano sin comprar
COMPRAS_BASE = ("https://www.magyp.gob.ar/sitio/areas/ss_mercados_agropecuarios/areas/granos/_archivos/000058_Estad%C3%ADsticas/"
                "_compras_historicos/")
COMPRAS_DESDE = "2021-11-15"    # desde esa semana el MAGyP publica «Compras y DJVE»; antes, «Compras, Ventas y Embarques»
GRANOS_COMPRAS = {"Trigo": "trigo", "Maíz": "maiz", "Soja": "soja"}
PRODUCCION_CSV = {
    "soja": "https://datos.magyp.gob.ar/dataset/8ae4865f-d2f2-45a2-9343-7a4a12728a90/resource/3bfe4630-91e2-46cd-82ad-cf8dc94d3dfb/download/soja-serie-1941-2024-anual.csv",
    "maiz": "https://datos.magyp.gob.ar/dataset/514853fc-0a78-4b6f-a42f-8e89eab784c8/resource/c4696e28-4e54-464b-bc3b-19c608371231/download/maiz-serie-1923-2024-anual.csv",
    "trigo": "https://datos.magyp.gob.ar/dataset/10105e94-c560-4b02-b15f-ef3ef764b833/resource/dc3ae069-af81-4bdd-82cb-2f57f2c296dd/download/trigo-serie-1923-2025-anual.csv",
}
# la campaña AA/AA+1 pasa a ser la «comercial vigente» cuando empieza su cosecha
INICIO_COSECHA = {"soja": (1, 4), "maiz": (1, 3), "trigo": (0, 12)}     # (años después de AA, mes)


def _paquete_csv(dataset: str, patron: str) -> str | None:
    """URL vigente de un recurso CSV de datos.magyp.gob.ar (el nombre del archivo cambia cuando suman un año)."""
    try:
        j = F.http_json(f"https://datos.magyp.gob.ar/api/3/action/package_show?id={dataset}", timeout=60)
        for r in j["result"]["resources"]:
            if re.search(patron, r.get("url") or ""):
                return r["url"]
    except Exception:
        return None
    return None


def produccion_nacional() -> dict:
    """{grano: {"2025/2026": (t, fuente)}}: serie anual del MAGyP (índice AAAA = campaña AAAA/AAAA+1); las campañas que el
    MAGyP todavía no cerró se completan con la última estimación del GEA (Bolsa de Comercio de Rosario)."""
    ds = {"soja": ("soja-siembra-cosecha-produccion-rendimiento", r"soja-serie-1941-\d{4}-anual\.csv"),
          "maiz": ("maiz-siembra-cosecha-rendimiento-produccion", r"maiz-serie-1923-\d{4}-anual\.csv"),
          "trigo": ("trigo-siembra-cosecha-produccion-rendimiento", r"trigo-serie-1923-\d{4}-anual\.csv")}
    out = {}
    for g, (d, pat) in ds.items():
        url = _paquete_csv(d, pat) or PRODUCCION_CSV[g]
        txt = F.http(url, timeout=120)
        out[g] = {}
        for r in csv.DictReader(io.StringIO(txt.lstrip("﻿"))):
            a = int(r["indice_tiempo"][:4])
            v = r.get(f"produccion_{g}_t")
            if a >= 2015 and v not in (None, ""):
                out[g][f"{a}/{a + 1}"] = (float(v), "MAGyP serie anual")
    try:
        from mercado import publicas as PB
        gea = PB.leer_gea()
        for gg, g in (("Soja", "soja"), ("Maiz", "maiz"), ("Trigo", "trigo")):
            for camp, x in ((gea.get("cultivos") or {}).get(gg) or {}).items():
                if camp not in out[g] and x.get("produccion_mt"):
                    out[g][camp] = (x["produccion_mt"] * 1e6, f"GEA BCR ({(gea.get('informe') or {}).get('fecha')})")
    except Exception:
        pass
    return out


def _campania_larga(c: str) -> str:
    a, b = c.split("/")
    return f"20{a}/20{b}"


def campania_vigente(grano: str, fecha: str) -> str:
    y = int(fecha[:4])
    da, mes = INICIO_COSECHA[grano]
    for a in range(y + 1, y - 3, -1):
        ini = f"{a + da}-{mes:02d}-01"
        if ini <= fecha:
            return f"{a}/{a + 1}"
    return f"{y - 2}/{y - 1}"


def parsear_compras(html: str) -> dict:
    """{grano: {campaña: {"comprado": miles de t, "precio_hecho": miles de t}}} del cuadro «Total» (exportación + industria)."""
    tabs = [t.strip() for t in re.findall(r'<li class="TabbedPanelsTab"[^>]*>([^<]+)</li>', html)]
    bloques = re.split(r'<div class="TabbedPanelsContent">', html)[1:]
    out = {}
    N_ = r"(-?[\d.]*\d(?:,\d+)?)"
    for nom, b in zip(tabs, bloques):
        g = GRANOS_COMPRAS.get(nom)
        if not g:
            continue
        t = re.sub(r"<[^>]+>", " ", b)
        t = re.sub(r"&nbsp;", " ", t)
        t = re.sub(r"\(\*\)", " ", t)
        t = re.sub(r"\s+", " ", t)
        i = t.rfind("Total ")
        if i < 0:
            continue
        cola = t[i:]
        for m in re.finditer(r"(\d{2}/\d{2}) " + " ".join([N_] * 7), cola):
            out.setdefault(g, {})[_campania_larga(m.group(1))] = {"comprado": _num(m.group(3)), "precio_hecho": _num(m.group(4))}
    return out


def bajar_compras() -> tuple[dict, str]:
    hoy = dt.date.today()
    ult = F.ultima("agro_comprado:soja")
    out, semanas, faltan = {}, 0, []
    for anio in range(int(COMPRAS_DESDE[:4]), hoy.year + 1):
        if ult and anio < int(ult[:4]):
            continue
        try:
            h = F.http(f"{COMPRAS_BASE}{anio}/{anio}.php", timeout=90)
        except Exception:
            if anio == hoy.year:
                raise
            continue
        for arch, f in sorted(set(re.findall(r"window\.open\('(01_embarque_(\d{4}-\d{2}-\d{2})\.php)'", h))):
            if f < COMPRAS_DESDE or (ult and f <= ult):
                continue
            try:
                C = parsear_compras(F.http(f"{COMPRAS_BASE}{anio}/{arch}", intentos=2, timeout=90))
            except Exception:       # alguna semana del índice no existe en el servidor (404): se saltea
                faltan.append(f)
                continue
            for g, cc in C.items():
                for camp, v in cc.items():
                    if v["comprado"] is not None:
                        out.setdefault(f"agro_comprado:{g}:{camp}", []).append((f, v["comprado"] / 1000))
                    if v["precio_hecho"] is not None:
                        out.setdefault(f"agro_precio_hecho:{g}:{camp}", []).append((f, v["precio_hecho"] / 1000))
            semanas += 1
            time.sleep(0.3)
    if semanas == 0 and not ult:
        raise RuntimeError("No se pudo leer ninguna semana de Compras y DJVE del MAGyP")
    # grano sin comprar de la campaña comercial vigente = producción − compras registradas (exportación + industria)
    P = produccion_nacional()
    usadas = {}
    with F.con() as c:
        ids = [r[0] for r in c.execute("SELECT DISTINCT id FROM series WHERE id LIKE 'agro_comprado:%'")]
    for g in GRANOS_COMPRAS.values():
        comp = {}
        for sid in [i for i in ids if i.startswith(f"agro_comprado:{g}:")] + [k for k in out if k.startswith(f"agro_comprado:{g}:")]:
            camp = sid.rsplit(":", 1)[1]
            for f, v in F.serie(sid) + out.get(sid, []):
                comp[(f, camp)] = v
        sv, pct = [], []
        for f in sorted({f for f, _ in comp}):
            camp = campania_vigente(g, f)
            if (f, camp) not in comp or camp not in P[g]:
                continue
            prod, fu = P[g][camp]
            v = comp[(f, camp)] * 1e6
            sv.append((f, round((prod - v) / 1e6, 3)))
            pct.append((f, round(v / prod, 4)))
            usadas[f"{g} {camp}"] = f"{prod / 1e6:.1f} Mt ({fu})"
        out[f"agro_sin_comprar:{g}"] = sv
        out[f"agro_pct_comprado:{g}"] = pct
    return out, f"{semanas} semanas nuevas" + (f" ({len(faltan)} del índice no existen: {', '.join(faltan[:5])})" if faltan else "") + " · producción usada: " + "; ".join(f"{k}: {v}" for k, v in sorted(usadas.items())[-6:])


# ====================================================================== 4 · tasas del crédito al productor (BCRA)
TASAS_AGRO = {1929: "bcra_tasa_doc_pyme_ars", 1963: "bcra_tasa_doc_pyme_usd"}


def bajar_tasas_agro() -> tuple[dict, str]:
    out = {}
    hoy = dt.date.today().isoformat()
    for vid, sid in TASAS_AGRO.items():
        u = F.ultima(sid)
        desde = (dt.date.fromisoformat(u) - dt.timedelta(days=120)).isoformat() if u else "2010-07-01"
        j = F.http_json(f"https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/{vid}?desde={desde}&hasta={hoy}&limit=3000")
        res = (j.get("results") or [{}])[0].get("detalle") or []
        out[sid] = [(d["fecha"][:10], d["valor"]) for d in res if d.get("valor") is not None]
    u = {k: (v[0] if v else None) for k, v in out.items()}
    return out, ("BCRA var. 1929 (documentos a sola firma a PyMEs, pesos, TNA) y 1963 (ídem en dólares) · últimos: "
                 + ", ".join(f"{k} {p[1]} al {p[0]}" for k, p in ((k, max(v)) for k, v in out.items() if v)))


# ====================================================================== 5 · Brasil: real y FOB de exportación
COMEX = "https://api-comexstat.mdic.gov.br/general?language=pt"
NCM_EXPO_BR = {"12019000": "soja", "10059010": "maiz"}
NCM_CHINA = {"29319032": "glifosato", "29310032": "glifosato", "29313912": "glifosato", "29314914": "glifosato", "29336913": "atrazina"}
CHINA_PAIS = "160"     # código de China en Comexstat


def _comex(flujo: str, ncms: list[str], desde: int, hasta: int, pais: str | None = None) -> list[dict]:
    """Consulta mensual de Comexstat de a un año por pedido (la respuesta se trunca con períodos largos)."""
    filas = []
    for a in range(desde, hasta + 1):
        filtros = [{"filter": "ncm", "values": ncms}] + ([{"filter": "country", "values": [pais]}] if pais else [])
        cuerpo = {"flow": flujo, "monthDetail": True, "period": {"from": f"{a}-01", "to": f"{a}-12"}, "filters": filtros,
                  "details": ["ncm"] + (["country"] if pais else []), "metrics": ["metricFOB", "metricKG"]}
        ult = None
        for i in range(3):
            try:
                req = F.urllib.request.Request(COMEX, data=json.dumps(cuerpo).encode(), headers={"User-Agent": F.UA, "Content-Type": "application/json"})
                with F.urllib.request.urlopen(req, timeout=120, context=F._CTX) as r:
                    j = json.loads(r.read().decode("utf-8"))
                filas += (j.get("data") or {}).get("list") or []
                break
            except Exception as e:
                ult = e
                time.sleep(4 * (i + 1))
        else:
            raise ult
        time.sleep(1.0)
    return filas


def _valor_unitario(filas: list[dict], mapa: dict, escala: float) -> dict:
    """{nombre: {AAAA-MM-01: FOB/kg × escala}}, sumando las posiciones NCM que se refieren al mismo producto."""
    acc = {}
    for r in filas:
        k = mapa.get(r.get("coNcm"))
        if not k:
            continue
        f = f"{r['year']}-{int(r['monthNumber']):02d}-01"
        a = acc.setdefault(k, {}).setdefault(f, [0.0, 0.0])
        a[0] += float(r.get("metricFOB") or 0)
        a[1] += float(r.get("metricKG") or 0)
    return {k: {f: round(v[0] / v[1] * escala, 4) for f, v in d.items() if v[1] > 0} for k, d in acc.items()}


def _desde_anio(sid: str, defecto: int) -> int:
    u = F.ultima(sid)
    return max(defecto, int(u[:4]) - 1) if u else defecto


def bajar_brasil() -> tuple[dict, str]:
    out = {}
    # real brasileño: FRED DEXBZUS (BRL por USD, mediodía en Nueva York); si FRED no responde, la copia del manual
    try:
        txt = F.http("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXBZUS", timeout=90)
        fuente_brl = "FRED"
    except Exception:
        txt = (N.AQUI / "pentagono" / "datos" / "manual" / "fred_DEXBZUS.csv").read_text(encoding="utf-8")
        fuente_brl = "copia local de FRED (pentagono/datos/manual/fred_DEXBZUS.csv)"
    brl = []
    for r in csv.reader(io.StringIO(txt)):
        if len(r) == 2 and re.match(r"\d{4}-\d{2}-\d{2}", r[0]) and r[0] >= "2012-01-01" and r[1] not in (".", ""):
            brl.append((r[0], float(r[1])))
    out["fred_brl_usd"] = brl
    hoy = dt.date.today().year
    filas = _comex("export", list(NCM_EXPO_BR), _desde_anio("brasil_fob:soja", 2012), hoy)
    for k, d in _valor_unitario(filas, NCM_EXPO_BR, 1000).items():
        out[f"brasil_fob:{k}"] = sorted(d.items())
    ult = {k: v[-1] for k, v in out.items() if v}
    return out, (f"real {fuente_brl} hasta {ult.get('fred_brl_usd', ('–',))[0]} · Comexstat FOB soja {ult.get('brasil_fob:soja')} "
                 f"maíz {ult.get('brasil_fob:maiz')} USD/t")


def bajar_china_ai() -> tuple[dict, str]:
    """Precio de los principios activos chinos: valor unitario FOB (USD/kg) de lo que Brasil importa desde China."""
    hoy = dt.date.today().year
    filas = _comex("import", list(NCM_CHINA), _desde_anio("china_ai:glifosato", 2012), hoy, pais=CHINA_PAIS)
    out = {f"china_ai:{k}": sorted(d.items()) for k, d in _valor_unitario(filas, NCM_CHINA, 1).items()}
    if not out:
        raise RuntimeError("Comexstat no devolvió importaciones de glifosato ni atrazina desde China")
    return out, ("Comexstat (MDIC Brasil), importaciones desde China, valor FOB ÷ kg · últimos: "
                 + ", ".join(f"{k.split(':')[1]} {v[-1][1]:.2f} USD/kg ({v[-1][0][:7]})" for k, v in out.items() if v)
                 + " · Agropages/CCM requieren suscripción: carga manual en datos/mercado_manual/")


# ====================================================================== 6 · carga manual
def bajar_manual() -> tuple[dict, str]:
    """Lee datos/mercado_manual/<serie_id>.csv (columnas fecha,valor,fuente). Un archivo = una serie; se reemplaza entera."""
    DIR_MANUAL.mkdir(parents=True, exist_ok=True)
    plantilla = DIR_MANUAL / "_plantilla.csv"
    if not plantilla.exists():
        plantilla.write_text("fecha,valor,fuente\n", encoding="utf-8")
    out, leidos = {}, []
    for p in sorted(DIR_MANUAL.glob("*.csv")):
        if p.name.startswith("_"):
            continue
        pts = []
        for r in csv.DictReader(io.StringIO(p.read_text(encoding="utf-8-sig"))):
            f, v, fu = (r.get("fecha") or "").strip(), (r.get("valor") or "").strip(), (r.get("fuente") or "").strip()
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", f) or not v:
                continue
            if not fu:      # sin fuente citada no entra
                continue
            pts.append((f, float(v.replace(",", "."))))
        if pts:
            with F.con() as c:
                c.execute("DELETE FROM series WHERE id=?", (p.stem,))
            out[p.stem] = pts
            leidos.append(f"{p.stem} ({len(pts)})")
    return out, (f"{len(leidos)} series manuales: " + ", ".join(leidos)) if leidos else f"sin archivos en {DIR_MANUAL} (columnas fecha,valor,fuente)"
