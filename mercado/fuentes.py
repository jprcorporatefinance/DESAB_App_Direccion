"""Conectores a fuentes públicas (sin credenciales) y su caché en el SQLite `mercado`.

Cada fuente se baja con reintentos (3 intentos, espera creciente), guarda sus series en la tabla `series(id, fecha, valor)`
y deja registro en `descargas` y en `fuentes_estado` (último intento, último éxito, filas, hasta qué fecha llegó, error).
Ninguna consulta lleva datos de DESAB: sólo identificadores de series públicas, fechas y, para el clima, las coordenadas
públicas de las localidades donde están las plazas.

Fuentes verificadas el 29/10/2026 (si una deja de responder queda marcada con su error; no se inventa el dato):
  bcra       api.bcra.gob.ar/estadisticas/v4.0/monetarias/{id}         diaria (y mensual en inflación, REM y tasas)
  itcrm      bcra.gob.ar/Pdfs/PublicacionesEstadisticas/ITCRMSerie.xlsx  diaria (tipo de cambio real multilateral)
  dolares    api.argentinadatos.com/v1/cotizaciones/dolares            diaria (oficial, MEP, CCL, blue, mayorista)
  riesgo     api.argentinadatos.com/v1/finanzas/indices/riesgo-pais    diaria (EMBI Argentina)
  indec      apis.datos.gob.ar/series/api/series                       mensual (IPC, EMAE, IPIM, salarios, IPI, comercio)
  worldbank  Pink Sheet mensual (link vigente leído de worldbank.org/en/research/commodity-markets)  mensual
  clima      archive-api.open-meteo.com (ERA5) + api.open-meteo.com    diaria (lluvia por plaza y pronóstico 7 días)
  magyp      datos.magyp.gob.ar (CKAN «estimaciones-agricolas»)       por campaña (área, producción y rinde por departamento)
  agro       mercado/fuentes_agro.py: retenciones, márgenes y alquiler MAGyP, compras de granos, tasas PyME, Brasil y China
  a3         granos.sqlite (lo baja el módulo Granos de A3 Mercados todos los días hábiles): se lee, no se escribe
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import re
import ssl
import threading
import time
import traceback
import urllib.parse
import urllib.request

import nucleo as N

UA = "Mozilla/5.0 (DESAB-plataforma; datos publicos)"
DESDE_DIARIO = "2019-01-01"
DESDE_MENSUAL = "2012-01-01"
_lock = threading.Lock()
_estado = {"corriendo": False, "fuente": None, "ultimo": None}

try:
    import certifi
    _CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:  # sin certifi se usa el almacén del sistema
    _CTX = ssl.create_default_context()

# ---------------------------------------------------------------- plazas con ubicación pública (georef, apis.datos.gob.ar)
# Comercios Centro, C. F. (Capital Federal, virtual) y Negocios Especiales no tienen una localidad propia: no van al mapa.
PLAZAS_GEO = {
    "Piedritas": {"lat": -34.7672, "lon": -62.9859, "localidad": "Piedritas", "depto": "06392"},
    "General Villegas": {"lat": -35.0326, "lon": -63.0150, "localidad": "General Villegas", "depto": "06392"},
    "Rufino": {"lat": -34.2619, "lon": -62.7111, "localidad": "Rufino", "depto": "82042"},
    "Teodelina": {"lat": -34.1896, "lon": -61.5265, "localidad": "Teodelina", "depto": "82042"},
    "Venado Tuerto": {"lat": -33.7455, "lon": -61.9687, "localidad": "Venado Tuerto", "depto": "82042"},
    "Chovet": {"lat": -33.5990, "lon": -61.6040, "localidad": "Chovet", "depto": "82042"},
    "Arias": {"lat": -33.6421, "lon": -62.4041, "localidad": "Arias", "depto": "14063"},
    "Marcos Juárez": {"lat": -32.6906, "lon": -62.1011, "localidad": "Marcos Juárez", "depto": "14063"},
    "Villa Dolores": {"lat": -31.9450, "lon": -65.1902, "localidad": "Villa Dolores", "depto": "14133"},
}
# sucursales del ERP en otra localidad (para el mapa por localidad cuando vuelva la VPN)
SUBPLAZAS_GEO = {"Serrano": {"lat": -34.4707, "lon": -63.5403, "plaza": "Piedritas"},
                 "Coronel Charlone": {"lat": -34.6740, "lon": -63.3694, "plaza": "Piedritas"}}


# ---------------------------------------------------------------- almacén
def con():
    c = N.sqlite("mercado")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS series(id TEXT, fecha TEXT, valor REAL, PRIMARY KEY(id, fecha));
    CREATE TABLE IF NOT EXISTS descargas(momento TEXT, fuente TEXT, filas INTEGER, segundos REAL, usuario TEXT, error TEXT);
    CREATE TABLE IF NOT EXISTS fuentes_estado(fuente TEXT PRIMARY KEY, ultimo_intento TEXT, ultimo_ok TEXT, filas INTEGER,
        hasta TEXT, error TEXT, detalle TEXT);
    CREATE TABLE IF NOT EXISTS parametros(clave TEXT PRIMARY KEY, valor TEXT, modificado TEXT, usuario TEXT);
    CREATE TABLE IF NOT EXISTS estimaciones(campania TEXT, cultivo TEXT, provincia TEXT, depto_id TEXT, departamento TEXT,
        sembrada REAL, cosechada REAL, produccion REAL, rinde REAL, PRIMARY KEY(campania, cultivo, depto_id));
    """)
    return c


def guardar(filas: dict[str, list[tuple[str, float]]]) -> int:
    n = 0
    with con() as c:
        for sid, puntos in filas.items():
            pts = [(sid, f, float(v)) for f, v in puntos if f and v is not None and v == v]
            c.executemany("INSERT OR REPLACE INTO series VALUES(?,?,?)", pts)
            n += len(pts)
    return n


def ultima(sid: str) -> str | None:
    with con() as c:
        r = c.execute("SELECT MAX(fecha) FROM series WHERE id=?", (sid,)).fetchone()
    return r[0] if r else None


def serie(sid: str, desde: str | None = None) -> list[tuple[str, float]]:
    with con() as c:
        q = "SELECT fecha, valor FROM series WHERE id=?" + (" AND fecha>=?" if desde else "") + " ORDER BY fecha"
        return c.execute(q, (sid, desde) if desde else (sid,)).fetchall()


def parametro(clave: str, defecto=None):
    with con() as c:
        r = c.execute("SELECT valor FROM parametros WHERE clave=?", (clave,)).fetchone()
    return json.loads(r[0]) if r else defecto


def guardar_parametro(clave: str, valor, usuario: str):
    with con() as c:
        c.execute("INSERT OR REPLACE INTO parametros VALUES(?,?,?,?)", (clave, json.dumps(valor, ensure_ascii=False),
                                                                        dt.datetime.now().isoformat(timespec="seconds"), usuario))


# ---------------------------------------------------------------- HTTP con reintentos
def http(url: str, intentos: int = 3, timeout: int = 90, binario: bool = False):
    ult = None
    for i in range(intentos):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
                b = r.read()
            return b if binario else b.decode("utf-8", "replace")
        except Exception as e:
            ult = e
            if i < intentos - 1:
                time.sleep(3 * (i + 1))
    raise ult


def http_json(url: str, **k):
    return json.loads(http(url, **k))


# ================================================================ conectores
# BCRA · Principales variables y series monetarias (API v4.0). Sólo las que mueven el negocio de DESAB.
BCRA = {
    1: "bcra_reservas", 4: "bcra_tc_minorista", 5: "bcra_tc_mayorista", 7: "bcra_badlar", 44: "bcra_tamar",
    15: "bcra_base_monetaria", 26: "bcra_prestamos_privados", 1345: "bcra_documentos_firma", 1346: "bcra_documentos_descuento",
    27: "bcra_inflacion_mensual", 28: "bcra_inflacion_ia", 29: "bcra_rem_inflacion_12m", 1216: "bcra_tasa_documentos",
    1218: "bcra_tasa_prendarios", 1119: "bcra_prendarios_maquinaria", 1187: "bcra_banda_inferior", 1188: "bcra_banda_superior",
}


def bajar_bcra() -> tuple[dict, str]:
    out = {}
    hoy = dt.date.today().isoformat()
    for vid, sid in BCRA.items():
        u = ultima(sid)
        desde = (dt.date.fromisoformat(u) - dt.timedelta(days=45)).isoformat() if u else DESDE_DIARIO
        pts, offset = [], 0
        while True:
            j = http_json(f"https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/{vid}?desde={desde}&hasta={hoy}&limit=3000&offset={offset}")
            res = (j.get("results") or [{}])[0].get("detalle") or []
            pts += [(d["fecha"][:10], d["valor"]) for d in res]
            tot = ((j.get("metadata") or {}).get("resultset") or {}).get("count") or 0
            offset += 3000
            if not res or offset >= tot:
                break
        out[sid] = pts
    return out, f"{len(BCRA)} variables"


def bajar_itcrm() -> tuple[dict, str]:
    import pandas as pd
    b = http("https://www.bcra.gob.ar/Pdfs/PublicacionesEstadisticas/ITCRMSerie.xlsx", binario=True, timeout=180)
    d = pd.read_excel(io.BytesIO(b), sheet_name=0, header=1)
    d = d.rename(columns={d.columns[0]: "fecha"})
    col = [c for c in d.columns if str(c).strip().upper() == "ITCRM"][0]
    d = d[pd.to_datetime(d["fecha"], errors="coerce").notna()]
    d["fecha"] = pd.to_datetime(d["fecha"]).dt.strftime("%Y-%m-%d")
    d = d[d["fecha"] >= DESDE_DIARIO]
    usa = [c for c in d.columns if "Estados Unidos" in str(c)]
    bra = [c for c in d.columns if "Brasil" in str(c)]
    out = {"bcra_itcrm": list(zip(d["fecha"], pd.to_numeric(d[col], errors="coerce")))}
    if bra:
        out["bcra_itcrb_brasil"] = list(zip(d["fecha"], pd.to_numeric(d[bra[0]], errors="coerce")))
    if usa:
        out["bcra_itcrb_eeuu"] = list(zip(d["fecha"], pd.to_numeric(d[usa[0]], errors="coerce")))
    return out, "ITCRM diario (base 17-12-15 = 100)"


REM_XLSX = "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/informes/relevamiento-expectativas-mercado-historico.xlsx"
REM_PAGINA = "https://www.bcra.gob.ar/PublicacionesEstadisticas/Relevamiento_Expectativas_de_Mercado.asp"


def bajar_rem() -> tuple[dict, str]:
    """Tipo de cambio esperado por el REM del BCRA (no está en la API v4.0: sólo en el Excel histórico de la encuesta).
    Una fila por encuesta (fecha de pronóstico, fin de cada mes): dólar mayorista esperado a 12 meses, mediana y
    percentiles 10 y 90 de los participantes."""
    import pandas as pd
    try:
        b = http(REM_XLSX, binario=True, timeout=180)
    except Exception:    # si el BCRA mueve el archivo, se busca el enlace en la página del REM
        m = re.search(r'href="([^"]*relevamiento-expectativas-mercado-historico\.xlsx)"', http(REM_PAGINA))
        if not m:
            raise RuntimeError("No se encontró el Excel histórico del REM en la página del BCRA")
        b = http(urllib.parse.urljoin(REM_PAGINA, m.group(1)), binario=True, timeout=180)
    d = pd.read_excel(io.BytesIO(b), sheet_name="Base de Datos Completa", header=1)
    d.columns = ["fecha", "variable", "ref", "periodo", "mediana", "promedio", "desvio", "max", "min", "p90", "p75", "p25", "p10", "n"][:len(d.columns)]
    t = d[d["variable"].astype(str).str.startswith("Tipo de cambio nominal") & d["periodo"].astype(str).str.contains("12 meses")].copy()
    if t.empty:
        raise RuntimeError("El Excel del REM no trae el tipo de cambio esperado a 12 meses")
    t["fecha"] = pd.to_datetime(t["fecha"], errors="coerce").dt.strftime("%Y-%m-%d")
    t = t.dropna(subset=["fecha"])
    out = {sid: list(zip(t["fecha"], pd.to_numeric(t[col], errors="coerce")))
           for sid, col in (("rem_tc_12m", "mediana"), ("rem_tc_12m_p10", "p10"), ("rem_tc_12m_p90", "p90")) if col in t}
    u = t.iloc[-1]
    return out, f"{len(t)} encuestas · última {u['fecha']}: {float(u['mediana']):,.0f} $/USD a 12 meses (mediana)"


DOLARES = {"oficial": "usd_oficial", "bolsa": "usd_mep", "contadoconliqui": "usd_ccl", "blue": "usd_blue", "mayorista": "usd_mayorista"}


def bajar_dolares() -> tuple[dict, str]:
    j = http_json("https://api.argentinadatos.com/v1/cotizaciones/dolares", timeout=120)
    out = {v: [] for v in DOLARES.values()}
    for r in j:
        sid = DOLARES.get(r.get("casa"))
        if sid and r.get("fecha", "") >= DESDE_DIARIO and r.get("venta"):
            out[sid].append((r["fecha"][:10], r["venta"]))
    return out, "cotizaciones de venta por casa"


def bajar_riesgo() -> tuple[dict, str]:
    j = http_json("https://api.argentinadatos.com/v1/finanzas/indices/riesgo-pais", timeout=120)
    return {"riesgo_pais": [(r["fecha"][:10], r["valor"]) for r in j if r.get("fecha", "") >= DESDE_DIARIO]}, "puntos básicos"


# INDEC y otros organismos vía la API de series de tiempo de datos.gob.ar
INDEC = {
    "148.3_INIVELNAL_DICI_M_26": "indec_ipc", "148.3_INUCLEONAL_DICI_M_19": "indec_ipc_nucleo",
    "143.3_NO_PR_2004_A_31": "indec_emae", "11.3_ISOM_2004_M_39": "indec_emae_agro",
    "448.1_NIVEL_GENERAL_0_0_13_46": "indec_ipim", "149.1_TL_INDIIOS_OCTU_0_21": "indec_salarios",
    "453.2_AGROQUIMICCOS_0_0_12_6": "indec_ipi_agroquimicos", "74.3_IET_0_M_16": "indec_expo_total",
    "151.1_AARIADOTAC_2012_M_26": "indec_empleo_privado", "42.3_EPH_PUNTUATAL_0_M_30": "indec_desocupacion",
    "153.1_RNERACIDIO_2009_M_21": "indec_remuneracion_privada",
    "74.3_IEPP_0_M_35": "indec_expo_primarios", "74.3_IEMOA_0_M_48": "indec_expo_moa",
}


def bajar_indec() -> tuple[dict, str]:
    ids = list(INDEC)
    out = {}
    for i in range(0, len(ids), 10):
        lote = ids[i:i + 10]
        j = http_json("https://apis.datos.gob.ar/series/api/series/?ids=" + ",".join(lote) +
                      f"&start_date={DESDE_MENSUAL}&limit=5000&format=json", timeout=120)
        for fila in j.get("data") or []:
            for k, sid in enumerate(lote):
                v = fila[k + 1]
                if v is not None:
                    out.setdefault(INDEC[sid], []).append((fila[0][:10], v))
    return out, f"{len(INDEC)} series"


WB = {"Soybeans": "wb_soja", "Maize": "wb_maiz", "Wheat, US HRW": "wb_trigo", "Urea": "wb_urea", "DAP": "wb_dap",
      "Crude oil, Brent": "wb_brent", "Sunflower oil": "wb_aceite_girasol", "Potassium chloride": "wb_potasio"}


def bajar_worldbank() -> tuple[dict, str]:
    import pandas as pd
    h = http("https://www.worldbank.org/en/research/commodity-markets")
    links = re.findall(r'https?://[^"\']+CMO-Historical-Data-Monthly\.xlsx', h)
    if not links:
        raise RuntimeError("No se encontró el enlace vigente del Pink Sheet en la página del Banco Mundial")
    b = http(links[0], binario=True, timeout=180)
    d = pd.read_excel(io.BytesIO(b), sheet_name="Monthly Prices", header=None)
    fila = next(i for i in range(12) if any(isinstance(x, str) and x.strip() == "Soybeans" for x in d.iloc[i]))
    hdr = [str(x).strip().rstrip("*").strip() if isinstance(x, str) else "" for x in d.iloc[fila]]
    out = {}
    for nom, sid in WB.items():
        if nom not in hdr:
            continue
        j = hdr.index(nom)
        pts = []
        for _, r in d.iloc[fila + 2:].iterrows():
            p = str(r.iloc[0])
            m = re.match(r"^(\d{4})M(\d{2})$", p)
            if m and p[:4] >= DESDE_MENSUAL[:4]:
                v = pd.to_numeric(r.iloc[j], errors="coerce")
                if v == v:
                    pts.append((f"{m.group(1)}-{m.group(2)}-01", float(v)))
        out[sid] = pts
    act = re.search(r"Updated on ([A-Za-z]+ \d+, \d{4})", " ".join(str(x) for x in d.iloc[:6, 0]))
    return out, f"Pink Sheet {act.group(1) if act else ''} · {links[0]}"


def bajar_clima() -> tuple[dict, str]:
    """Lluvia diaria por plaza (ERA5 vía Open-Meteo, desde 2001 para tener la normal) y pronóstico de 7 días."""
    out = {}
    hoy = dt.date.today()
    for p, g in PLAZAS_GEO.items():
        sid = f"clima_lluvia:{p}"
        u = ultima(sid)
        desde = (dt.date.fromisoformat(u) - dt.timedelta(days=20)).isoformat() if u else "2001-01-01"
        hasta = (hoy - dt.timedelta(days=1)).isoformat()
        j = http_json(f"https://archive-api.open-meteo.com/v1/archive?latitude={g['lat']}&longitude={g['lon']}&start_date={desde}"
                      f"&end_date={hasta}&daily=precipitation_sum&timezone=America%2FArgentina%2FBuenos_Aires", timeout=180)
        d = j.get("daily") or {}
        out[sid] = [(f, v) for f, v in zip(d.get("time", []), d.get("precipitation_sum", [])) if v is not None]
        j = http_json(f"https://api.open-meteo.com/v1/forecast?latitude={g['lat']}&longitude={g['lon']}&daily=precipitation_sum"
                      f"&forecast_days=7&timezone=America%2FArgentina%2FBuenos_Aires")
        d = j.get("daily") or {}
        with con() as c:   # el pronóstico se reemplaza entero en cada bajada
            c.execute("DELETE FROM series WHERE id=?", (f"clima_pronostico:{p}",))
        out[f"clima_pronostico:{p}"] = [(f, v) for f, v in zip(d.get("time", []), d.get("precipitation_sum", [])) if v is not None]
    return out, f"{len(PLAZAS_GEO)} plazas"


def bajar_suelo() -> tuple[dict, str]:
    """Humedad del suelo por plaza (ERA5 vía Open-Meteo): promedio diario de la capa 0–28 cm (0–7 y 7–28 cm ponderadas por
    espesor) y de la capa 28–100 cm, en m³/m³. Es la reserva que determina si se puede sembrar y cómo arranca el cultivo.
    Desde 2010 para tener una normal; después baja sólo lo nuevo."""
    out = {}
    hoy = dt.date.today()
    for p, g in PLAZAS_GEO.items():
        u = ultima(f"suelo_0_28:{p}")
        ini = (dt.date.fromisoformat(u) - dt.timedelta(days=10)) if u else dt.date(2010, 1, 1)
        while ini < hoy:
            fin = min(dt.date(ini.year + 4, 12, 31), hoy - dt.timedelta(days=1))
            j = http_json(f"https://archive-api.open-meteo.com/v1/archive?latitude={g['lat']}&longitude={g['lon']}&start_date={ini}&end_date={fin}"
                          "&hourly=soil_moisture_0_to_7cm,soil_moisture_7_to_28cm,soil_moisture_28_to_100cm&timezone=America%2FArgentina%2FBuenos_Aires",
                          timeout=240)
            h = j.get("hourly") or {}
            dia = {}
            for t, a, b, c in zip(h.get("time", []), h.get("soil_moisture_0_to_7cm", []), h.get("soil_moisture_7_to_28cm", []),
                                  h.get("soil_moisture_28_to_100cm", [])):
                if a is None or b is None:
                    continue
                d = dia.setdefault(t[:10], [0.0, 0.0, 0])
                d[0] += (a * 7 + b * 21) / 28; d[1] += c if c is not None else 0; d[2] += 1
            out.setdefault(f"suelo_0_28:{p}", []).extend((k, round(v[0] / v[2], 4)) for k, v in dia.items() if v[2] >= 12)
            out.setdefault(f"suelo_28_100:{p}", []).extend((k, round(v[1] / v[2], 4)) for k, v in dia.items() if v[2] >= 12)
            ini = fin + dt.timedelta(days=1)
    return out, f"{len(PLAZAS_GEO)} plazas · humedad de suelo 0–28 y 28–100 cm"


def bajar_cpi_usa() -> tuple[dict, str]:
    """Inflación del dólar: CPI-U de EE. UU. (BLS, serie CUUR0000SA0, sin desestacionalizar). Sirve para comparar ventas
    en dólares constantes. La API pública sin clave da hasta 10 años por pedido: se piden de a tramos."""
    hoy = dt.date.today().year
    pts = []
    for a in range(2012, hoy + 1, 10):
        j = http_json(f"https://api.bls.gov/publicAPI/v1/timeseries/data/CUUR0000SA0?startyear={a}&endyear={min(a + 9, hoy)}", timeout=60)
        if j.get("status") != "REQUEST_SUCCEEDED":
            raise RuntimeError("BLS: " + "; ".join(j.get("message") or ["respuesta sin datos"]))
        for s in j["Results"]["series"]:
            for d in s["data"]:
                if d["period"].startswith("M") and d["period"] != "M13" and d["value"] not in ("-", ""):
                    pts.append((f"{d['year']}-{d['period'][1:]}-01", float(d["value"])))
    return {"cpi_usa": pts}, f"{len(pts)} meses · BLS CPI-U (CUUR0000SA0)"


PROVINCIAS_ZONA = {"Buenos Aires", "Córdoba", "Santa Fe", "La Pampa", "San Luis"}
CULTIVOS_ZONA = {"soja 1ra", "soja 2da", "soja total", "maíz", "trigo total", "girasol", "sorgo", "cebada total"}


def bajar_magyp() -> tuple[dict, str]:
    """Estimaciones agrícolas por departamento (MAGyP). Se ubica el CSV vigente con la API CKAN del portal."""
    j = http_json("https://datos.magyp.gob.ar/api/3/action/package_show?id=estimaciones-agricolas")
    rec = [r for r in j["result"]["resources"] if (r.get("format") or "").upper() == "CSV" and "estimaciones-agricolas" in (r.get("url") or "")]
    if not rec:
        raise RuntimeError("El portal no publica el CSV de estimaciones agrícolas")
    url = rec[0]["url"]
    b = http(url, binario=True, timeout=300)
    texto = b.decode("utf-8-sig", "replace") if b[:3] == b"\xef\xbb\xbf" or b"\xc3" in b[:200000] else b.decode("latin-1")
    filas = []
    for r in csv.DictReader(io.StringIO(texto)):
        if r.get("provincia") in PROVINCIAS_ZONA and r.get("cultivo") in CULTIVOS_ZONA and (r.get("campania") or "") >= "2015/2016":
            try:
                did = str(int(float(r["departamento_id"]))).zfill(5)
            except Exception:
                continue
            num = lambda k: float(r.get(k) or 0) if (r.get(k) or "").replace(".", "", 1).isdigit() else 0.0
            filas.append((r["campania"], r["cultivo"], r["provincia"], did, r["departamento"], num("superficie_sembrada_ha"),
                           num("superficie_cosechada_ha"), num("produccion_tm"), num("rendimiento_kgxha")))
    with con() as c:
        c.executemany("INSERT OR REPLACE INTO estimaciones VALUES(?,?,?,?,?,?,?,?,?)", filas)
    ult = max((f[0] for f in filas), default=None)
    return {"magyp_campania": [(f"{ult[:4]}-07-01", float(ult[:4]))] if ult else []}, f"{len(filas):,} filas · última campaña {ult} · {url}"


def bajar_a3() -> tuple[dict, str]:
    """No baja nada: A3 lo trae el módulo Granos. Sólo informa hasta qué día hay ajustes en granos.sqlite."""
    from granos import mercado as M
    f = M.fecha_ajuste()
    if not f:
        raise RuntimeError("granos.sqlite no tiene ajustes de A3: abrí Granos y cobertura para que los baje")
    return {}, f"ajustes de A3 hasta {f} (los baja el módulo Granos los días hábiles después de las 17:30)"


def bajar_pizarra() -> tuple[dict, str]:
    """Pizarra de la Cámara Arbitral de Rosario del día ($/t y US$/t por grano): la historia se arma día a día."""
    from mercado import publicas as PB
    p = PB.pizarra_rosario(guardar=False)
    if not p.get("fecha") or not p.get("precios"):
        raise RuntimeError("la página de la Cámara Arbitral no trajo precios")
    out = {}
    for g, v in p["precios"].items():
        k = g.replace("í", "i")
        if v.get("usd_t") is not None:
            out[f"cac_pizarra_usd:{k}"] = [(p["fecha"], v["usd_t"])]
        if v.get("ars_t") is not None:
            out[f"cac_pizarra_ars:{k}"] = [(p["fecha"], v["ars_t"])]
    return out, f"pizarra del {p['fecha']} · TC BNA comprador {p.get('tc_bna_comprador')}"


def bajar_gea() -> tuple[dict, str]:
    """Estimaciones nacionales de producción GEA (Bolsa de Comercio de Rosario); se guardan en datos/mercado/gea.json."""
    from mercado import publicas as PB
    g = PB.gea_estimaciones()
    inf = g.get("informe") or {}
    return {}, f"{len(g.get('cultivos') or {})} cultivos · informe «{(inf.get('titulo') or '')[:60]}» ({inf.get('fecha')})"


def bajar_boletin() -> tuple[dict, str]:
    """Novedades del Boletín Oficial, normas de Buenos Aires y Rentas Córdoba (desab-legislacion-mcp/boletin.py)."""
    import pathlib
    import subprocess
    import sys as _sys
    leg = pathlib.Path(__file__).resolve().parent.parent.parent / "desab-legislacion-mcp"
    r = subprocess.run([_sys.executable, "-X", "utf8", str(leg / "boletin.py")], cwd=leg, capture_output=True, text=True,
                       timeout=900, stdin=subprocess.DEVNULL)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout)[-400:])
    lin = [x for x in (r.stdout or "").splitlines() if x.startswith("Novedades relevantes")]
    return {}, (lin[-1] if lin else "boletín leído")


def correr_posicion_optima() -> tuple[dict, str]:
    """Corrida diaria de la posición financiera óptima a 90 días (tesoreria/posicion_optima.py), con su seguimiento de errores."""
    from tesoreria import posicion_historia as PH
    from tesoreria import posicion_optima as PO
    PH.construir()
    o = PO.calcular()          # incluye la posición cambiaria del balance (tesoreria/posicion_cambiaria.py)
    op = o["optimizacion"]
    return {}, (f"óptimo a {o['hasta']}: {op['optimo']['mezcla']} · {op['recomendacion']} · "
                f"devaluación esperada {o['devaluacion']['al_horizonte']['esperada']:.1%}, P(salto 3m) {o['devaluacion']['prob_salto_3m']:.0%}")


# fuente -> (función, cada cuántas horas se refresca, periodicidad que se informa, nombre)
FUENTES = {
    "boletin": (bajar_boletin, 24, "diaria", "Boletín Oficial (1.ª sección), normas de Buenos Aires y Rentas Córdoba · novedades que tocan a DESAB",
                "https://www.boletinoficial.gob.ar/seccion/primera"),
    "pizarra": (bajar_pizarra, 12, "diaria", "Cámara Arbitral de Cereales de Rosario (BCR) · precios de pizarra",
                "https://www.cac.bcr.com.ar/es/precios-de-pizarra"),
    "gea": (bajar_gea, 72, "mensual", "Bolsa de Comercio de Rosario · GEA, estimaciones nacionales de producción",
            "https://www.bcr.com.ar/es/mercados/gea/estimaciones-nacionales-de-produccion/estimaciones"),
    "bcra": (bajar_bcra, 4, "diaria", "BCRA · API de estadísticas v4.0 (variables monetarias y cambiarias)",
             "https://api.bcra.gob.ar/estadisticas/v4.0/monetarias"),
    "rem": (bajar_rem, 24, "mensual", "BCRA · Relevamiento de Expectativas de Mercado (REM): tipo de cambio esperado a 12 meses",
            REM_XLSX),
    "dolares": (bajar_dolares, 3, "diaria", "Cotizaciones del dólar (oficial, MEP, CCL, blue) · ArgentinaDatos",
                "https://api.argentinadatos.com/v1/cotizaciones/dolares"),
    "riesgo": (bajar_riesgo, 6, "diaria", "Riesgo país (EMBI) · ArgentinaDatos", "https://api.argentinadatos.com/v1/finanzas/indices/riesgo-pais"),
    "itcrm": (bajar_itcrm, 24, "diaria", "BCRA · Índice de tipo de cambio real multilateral",
              "https://www.bcra.gob.ar/Pdfs/PublicacionesEstadisticas/ITCRMSerie.xlsx"),
    "a3": (bajar_a3, 6, "diaria", "A3 Mercados (ex ROFEX/MATba) · futuros de granos, réplicas de Chicago y dólar futuro (módulo Granos)",
           "https://apicem.matbarofex.com.ar/api/v2/closing-prices"),
    "clima": (bajar_clima, 12, "diaria", "Lluvia por plaza · Open-Meteo (reanálisis ERA5 y pronóstico)", "https://open-meteo.com"),
    "suelo": (bajar_suelo, 24, "diaria", "Humedad del suelo por plaza · Open-Meteo (reanálisis ERA5, 0–28 y 28–100 cm)", "https://open-meteo.com"),
    "indec": (bajar_indec, 24, "mensual", "INDEC y otros organismos · API de series de tiempo (datos.gob.ar)",
              "https://apis.datos.gob.ar/series/api/series"),
    "worldbank": (bajar_worldbank, 72, "mensual", "Banco Mundial · Pink Sheet (granos, urea, DAP, petróleo)",
                  "https://www.worldbank.org/en/research/commodity-markets"),
    "cpi_usa": (bajar_cpi_usa, 24 * 7, "mensual", "BLS · Índice de precios al consumidor de EE. UU. (CPI-U): inflación del dólar",
                "https://api.bls.gov/publicAPI/v1/timeseries/data/CUUR0000SA0"),
    "magyp": (bajar_magyp, 24 * 7, "por campaña", "MAGyP · Estimaciones agrícolas por departamento",
              "https://datos.magyp.gob.ar/dataset/estimaciones-agricolas"),
}


def _agro(nombre: str):
    """Conector de mercado/fuentes_agro.py (se importa al correr para no crear un import circular)."""
    def f():
        from mercado import fuentes_agro as A
        return getattr(A, nombre)()
    f.__name__ = nombre
    return f


# variables del productor que el manual (capítulo 11) listaba como «lo que DESAB todavía no mide»
FUENTES.update({
    "retenciones": (_agro("bajar_retenciones"), 24 * 7, "por decreto", "Derechos de exportación de soja, maíz y trigo · decretos del PEN (InfoLEG)",
                    "https://servicios.infoleg.gob.ar/infolegInternet/verNorma.do?id=426351"),
    "margenes": (_agro("bajar_margenes"), 24 * 7, "trimestral", "MAGyP · Márgenes y Resultados: margen bruto por cultivo y región y arrendamiento (qq de soja/ha)",
                 "https://www.magyp.gob.ar/sitio/areas/analisis_economico/margenes/"),
    "compras": (_agro("bajar_compras"), 24, "semanal", "MAGyP · Compras y DJVE de granos (SIO-Granos) y grano todavía sin comprar al productor",
                "https://www.magyp.gob.ar/sitio/areas/ss_mercados_agropecuarios/areas/granos/_archivos/000058_Estad%C3%ADsticas/000020_Compras%20y%20DJVE%20de%20Granos.php"),
    "tasas_agro": (_agro("bajar_tasas_agro"), 24, "mensual", "BCRA · Tasa de documentos a sola firma a PyMEs, en pesos y en dólares (vars. 1929 y 1963)",
                   "https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/1963"),
    "brasil": (_agro("bajar_brasil"), 24, "diaria", "Brasil · real por dólar (FRED DEXBZUS) y precio FOB de exportación de soja y maíz (Comexstat)",
               "https://api-comexstat.mdic.gov.br/general"),
    "china_ai": (_agro("bajar_china_ai"), 24 * 7, "mensual", "Principios activos chinos · glifosato y atrazina importados por Brasil desde China (Comexstat, USD/kg)",
                 "https://api-comexstat.mdic.gov.br/general"),
    "manual_agro": (_agro("bajar_manual"), 6, "manual", "Carga manual · datos/mercado_manual/<serie>.csv (fecha,valor,fuente)", "datos/mercado_manual"),
})
# va última: usa el dólar, las tasas y la curva que las fuentes de arriba acaban de bajar
FUENTES["posicion_optima"] = (correr_posicion_optima, 24, "diaria", "Posición financiera óptima a 90 días (modelo propio; usa las demás fuentes)",
                              "tesoreria/posicion_optima.py")


def _hasta(datos: dict) -> str | None:
    fs = [p[0] for k, pts in datos.items() if "pronostico" not in k for p in pts]
    return max(fs) if fs else None


def actualizar(fuentes: list[str] | None = None, usuario: str = "sistema", forzar: bool = True) -> dict:
    """Baja las fuentes pedidas (o las vencidas si forzar=False). Una fuente que falla no frena a las demás."""
    if not _lock.acquire(blocking=False):
        return {"ok": True, "ya": True}
    res = {}
    try:
        _estado["corriendo"] = True
        est = estado_fuentes()
        for k in (fuentes or list(FUENTES)):
            if k not in FUENTES:
                continue
            if not forzar and not vencida(k, est.get(k)):
                continue
            fn = FUENTES[k][0]
            _estado["fuente"] = k
            t0 = time.time()
            ahora = dt.datetime.now().isoformat(timespec="seconds")
            try:
                datos, detalle = fn()
                n = guardar(datos)
                hasta = _hasta(datos) or (est.get(k) or {}).get("hasta")
                if k == "a3":
                    hasta = re.search(r"hasta (\S+)", detalle).group(1)
                with con() as c:
                    c.execute("INSERT OR REPLACE INTO fuentes_estado VALUES(?,?,?,?,?,?,?)", (k, ahora, ahora, n, hasta, None, detalle))
                    c.execute("INSERT INTO descargas VALUES(?,?,?,?,?,?)", (ahora, k, n, round(time.time() - t0, 1), usuario, None))
                res[k] = {"ok": True, "filas": n, "hasta": hasta}
            except Exception as e:
                err = f"{type(e).__name__}: {e}"[:500]
                traceback.print_exc()
                with con() as c:
                    prev = c.execute("SELECT ultimo_ok, filas, hasta, detalle FROM fuentes_estado WHERE fuente=?", (k,)).fetchone()
                    c.execute("INSERT OR REPLACE INTO fuentes_estado VALUES(?,?,?,?,?,?,?)",
                              (k, ahora, prev[0] if prev else None, prev[1] if prev else 0, prev[2] if prev else None, err, prev[3] if prev else None))
                    c.execute("INSERT INTO descargas VALUES(?,?,?,?,?,?)", (ahora, k, 0, round(time.time() - t0, 1), usuario, err))
                res[k] = {"ok": False, "error": err}
        if res:
            N.historial(usuario, "mercado", "actualizar fuentes", json.dumps(res, ensure_ascii=False)[:1800])
        _estado["ultimo"] = dt.datetime.now().isoformat(timespec="seconds")
        return {"ok": True, "fuentes": res}
    finally:
        _estado.update(corriendo=False, fuente=None)
        _lock.release()


def estado_fuentes() -> dict:
    with con() as c:
        filas = c.execute("SELECT * FROM fuentes_estado").fetchall()
    return {r[0]: dict(zip(("fuente", "ultimo_intento", "ultimo_ok", "filas", "hasta", "error", "detalle"), r)) for r in filas}


def vencida(k: str, e: dict | None) -> bool:
    if not e or not e.get("ultimo_ok"):
        # nunca anduvo: se reintenta cada hora como máximo
        return not e or not e.get("ultimo_intento") or (dt.datetime.now() - dt.datetime.fromisoformat(e["ultimo_intento"])).total_seconds() > 3600
    horas = FUENTES[k][1]
    ref = e["ultimo_ok"]
    if e.get("error") and e.get("ultimo_intento"):   # falló la última vez: reintento en una hora (o en su período si es menor)
        ref = e["ultimo_intento"]
        horas = min(horas, 1)
    return (dt.datetime.now() - dt.datetime.fromisoformat(ref)).total_seconds() > horas * 3600


def catalogo_fuentes() -> list[dict]:
    est = estado_fuentes()
    return [{"fuente": k, "nombre": v[3], "url": v[4], "periodicidad": v[2], "cada_horas": v[1], **(est.get(k) or {})} for k, v in FUENTES.items()]


def programador():
    """Hilo: al arrancar baja lo que falte y después, cada 20 minutos, refresca las fuentes vencidas (diarias cada pocas
    horas, mensuales una vez por día, las estimaciones por campaña una vez por semana)."""
    time.sleep(20)
    while True:
        try:
            actualizar(usuario="automático", forzar=False)
        except Exception:
            traceback.print_exc()
        time.sleep(1200)
