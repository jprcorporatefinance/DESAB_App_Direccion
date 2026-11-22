"""Zona de influencia de cada plaza, tamaño del mercado de insumos por zona y participación estimada de DESAB.

Criterio (visible y editable desde la pantalla):
  1. Cada plaza se ubica en su localidad (georef, apis.datos.gob.ar). La zona de influencia es el área a menos de `radio_km`
     (40 km por defecto) de la plaza o de sus sucursales en otra localidad (Serrano y Coronel Charlone, de Piedritas);
     donde dos plazas se superponen, cada punto va a la plaza más cercana (Voronoi
     recortado por el radio). Varias plazas comparten departamento (General López tiene Rufino, Teodelina, Venado Tuerto y
     Chovet; el partido de General Villegas tiene Piedritas y General Villegas), así que un departamento entero no sirve
     como zona: se reparte con una grilla de puntos cada ~2 km dentro de cada polígono del IGN.
  2. Mercado de la zona = Σ departamentos Σ cultivos (área sembrada del departamento según el MAGyP, última campaña
     publicada) × (fracción del departamento que cae en la zona) × gasto en insumos por hectárea del cultivo en su región
     (semilla, fertilizantes y fitosanitarios, USD/ha, del Informe de Márgenes del MAGyP de septiembre de 2026). Supone el área repartida parejo dentro
     del departamento.
  3. Participación de DESAB = venta de insumos de la plaza (fitosanitarios + fertilizantes + semillas, USD, del ejercicio
     elegido) ÷ mercado de su zona. No incluye combustibles ni granos (no se estimó ese mercado).
  4. En el mapa, la venta y el EVA de cada plaza se reparten entre los departamentos de su zona en proporción al mercado
     que aporta cada uno (Σ por departamento = total de la plaza).

Mapa por localidad del cliente: hoy la foto local no tiene la localidad de cada cliente; `consulta_localidades()` deja
preparada la lectura del ERP (sólo lectura, con reintentos) para cuando vuelva la VPN.
"""
from __future__ import annotations

import functools
import json
import math
import pathlib
import time

import numpy as np

import config as C
from . import fuentes as F

AQUI = pathlib.Path(__file__).resolve().parent
GEO = AQUI / "geo" / "departamentos.geojson"
COMPETIDORES = AQUI / "competidores.json"
BBOX = (-66.5, -36.8, -59.5, -30.8)          # oeste, sur, este, norte: cubre todas las plazas con margen
CULTIVOS = ["soja 1ra", "soja 2da", "maíz", "trigo total", "girasol", "sorgo", "cebada total"]
RUBROS_INS = {1: "fitosanitarios", 2: "fertilizantes", 3: "semillas"}

# Gasto en insumos por hectárea (USD/ha) por cultivo. Valores de fábrica de márgenes brutos públicos (ver `fuente`);
# la Dirección los puede cambiar desde la pantalla (quedan en mercado.sqlite, parámetro «gasto_ha»).
MAGYP_MARGENES = ("https://www.magyp.gob.ar/sitio/areas/analisis_economico/margenes/_archivos/000001_Informes%20de%20M%C3%A1rgenes"
                  "%20y%20Resultados/202600_2026/260900_Margenes%20Resultados%20(Septiembre%202026).pdf")
_R = lambda sem, fer, fit: {"semillas": sem, "fertilizantes": fer, "fitosanitarios": fit}
# sorgo y cebada no están en el informe: supuesto propio (sorgo ≈ 45 % del maíz; cebada ≈ trigo), marcado como tal
GASTO_HA_DEFECTO = {
    "fuente": "MAGyP, Informe de Márgenes y Resultados, septiembre 2026 (campaña 2026/27), gastos directos de semilla, "
              "fertilizantes y fitosanitarios por región. Maíz = maíz de primera (el tardío gasta ~9 % menos según la BCR). "
              "Sorgo y cebada: supuesto propio, sin fuente pública por región.",
    "url": MAGYP_MARGENES,
    "regiones": {
        "Núcleo Sur": {"soja 1ra": _R(50.4, 73.0, 61.7), "soja 2da": _R(57.6, 21.6, 58.2), "maíz": _R(170.0, 206.6, 104.5),
                       "trigo total": _R(58.9, 221.6, 23.1), "girasol": _R(67.8, 129.4, 63.6), "sorgo": _R(60, 90, 45),
                       "cebada total": _R(58.9, 221.6, 23.1)},
        "Núcleo Norte": {"soja 1ra": _R(50.4, 67.0, 82.0), "soja 2da": _R(57.6, 25.5, 58.2), "maíz": _R(170.0, 199.7, 104.5),
                         "trigo total": _R(55.2, 165.5, 23.1), "girasol": _R(67.8, 125.2, 63.6), "sorgo": _R(60, 90, 45),
                         "cebada total": _R(55.2, 165.5, 23.1)},
        "Oeste de Bs. As. y norte de La Pampa": {"soja 1ra": _R(50.4, 36.0, 55.8), "soja 2da": _R(57.6, 22.5, 57.5), "maíz": _R(153.0, 204.3, 64.8),
                                                 "trigo total": _R(50.6, 143.6, 24.1), "girasol": _R(67.8, 140.4, 63.6), "sorgo": _R(55, 90, 30),
                                                 "cebada total": _R(50.6, 143.6, 24.1)},
        "Centro norte de Córdoba": {"soja 1ra": _R(46.8, 54.0, 74.3), "soja 2da": _R(50.4, 24.5, 66.5), "maíz": _R(119.0, 168.6, 84.2),
                                    "trigo total": _R(47.4, 160.9, 26.6), "girasol": _R(67.8, 117.9, 44.0), "sorgo": _R(45, 75, 40),
                                    "cebada total": _R(47.4, 160.9, 26.6)},
    },
}
# región del informe del MAGyP para cada departamento (aproximación por provincia y vecindad)
NUCLEO_NORTE = {"14063", "14182", "14161", "14119", "14140", "14105"}     # Marcos Juárez, Unión, Tercero Arriba, Río Segundo, San Justo, Río Primero
OESTE_CBA = {"14084", "14035", "14056", "14098"}                          # Pte. Roque Sáenz Peña, General Roca, Juárez Celman, Río Cuarto


def region_de(did: str) -> str:
    if did.startswith("82") or did.startswith("30"):
        return "Núcleo Sur"
    if did.startswith("06") or did.startswith("42") or did in OESTE_CBA:
        return "Oeste de Bs. As. y norte de La Pampa"
    if did in NUCLEO_NORTE:
        return "Núcleo Norte"
    return "Centro norte de Córdoba"


RADIO_DEFECTO = 40.0


# ---------------------------------------------------------------- geometría
def _rdp(pts: np.ndarray, eps: float) -> np.ndarray:
    """Simplificación Ramer–Douglas–Peucker (iterativa). Un anillo cerrado se parte en el punto más lejano del inicio."""
    if len(pts) < 5:
        return pts
    if np.allclose(pts[0], pts[-1]):
        k = int(np.argmax(np.hypot(*(pts - pts[0]).T)))
        if 0 < k < len(pts) - 1:
            a, b = _rdp(pts[:k + 1], eps), _rdp(pts[k:], eps)
            return np.vstack([a[:-1], b])
    keep = np.zeros(len(pts), bool); keep[0] = keep[-1] = True
    pila = [(0, len(pts) - 1)]
    while pila:
        a, b = pila.pop()
        if b <= a + 1:
            continue
        p, q = pts[a], pts[b]
        seg = q - p
        L = np.hypot(*seg) or 1e-12
        v = pts[a + 1:b] - p
        d = np.abs(seg[0] * v[:, 1] - seg[1] * v[:, 0]) / L
        i = int(np.argmax(d))
        if d[i] > eps:
            k = a + 1 + i
            keep[k] = True
            pila += [(a, k), (k, b)]
    return pts[keep]


def construir_geo(eps: float = 0.004) -> dict:
    """Baja los departamentos del IGN (WFS público) dentro de la zona, los simplifica y los guarda en mercado/geo/."""
    url = ("https://wms.ign.gob.ar/geoserver/ign/ows?service=WFS&version=1.0.0&request=GetFeature&typeName=ign:departamento"
           f"&outputFormat=application/json&bbox={BBOX[0]},{BBOX[1]},{BBOX[2]},{BBOX[3]}")
    j = F.http_json(url, timeout=300)
    feats = []
    for f in j["features"]:
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        nuevos = []
        for poly in polys:
            anillos = []
            for ring in poly:
                r = _rdp(np.array(ring, float), eps)
                if len(r) >= 4:
                    anillos.append([[round(x, 4), round(y, 4)] for x, y in r])
            if anillos:
                nuevos.append(anillos)
        if not nuevos:
            continue
        p = f["properties"]
        feats.append({"type": "Feature", "properties": {"id": p.get("in1"), "nombre": p.get("nam"), "tipo": p.get("gna"),
                                                         "provincia": {"06": "Buenos Aires", "14": "Córdoba", "82": "Santa Fe", "42": "La Pampa",
                                                                       "74": "San Luis", "30": "Entre Ríos", "46": "La Rioja", "50": "Mendoza"}.get((p.get("in1") or "")[:2], "")},
                      "geometry": {"type": "MultiPolygon", "coordinates": nuevos}})
    out = {"type": "FeatureCollection", "fuente": "IGN · capa ign:departamento (WFS wms.ign.gob.ar), simplificada", "features": feats}
    GEO.parent.mkdir(exist_ok=True)
    GEO.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    _geo.cache_clear(); _grilla.cache_clear()
    return {"departamentos": len(feats), "bytes": GEO.stat().st_size}


@functools.lru_cache(maxsize=1)
def _geo() -> dict:
    if not GEO.exists():
        construir_geo()
    return json.loads(GEO.read_text(encoding="utf-8"))


def geojson() -> dict:
    return _geo()


def _pip(x: np.ndarray, y: np.ndarray, ring: np.ndarray) -> np.ndarray:
    """Punto en polígono (par-impar) vectorizado sobre los puntos."""
    dentro = np.zeros(len(x), bool)
    xs, ys = ring[:, 0], ring[:, 1]
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi, xj, yj = xs[i], ys[i], xs[j], ys[j]
        cruza = ((yi > y) != (yj > y)) & (x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi)
        dentro ^= cruza
        j = i
    return dentro


@functools.lru_cache(maxsize=1)
def _grilla(paso: float = 0.02) -> dict:
    """Puntos de grilla (~2 km) dentro de cada departamento: {id: (lon[], lat[])}."""
    out = {}
    for f in _geo()["features"]:
        did = f["properties"]["id"]
        xs, ys = [], []
        for poly in f["geometry"]["coordinates"]:
            ext = np.array(poly[0])
            x0, y0 = ext.min(0); x1, y1 = ext.max(0)
            gx, gy = np.meshgrid(np.arange(x0 + paso / 2, x1, paso), np.arange(y0 + paso / 2, y1, paso))
            gx, gy = gx.ravel(), gy.ravel()
            m = _pip(gx, gy, ext)
            for hueco in poly[1:]:
                m &= ~_pip(gx, gy, np.array(hueco))
            xs.append(gx[m]); ys.append(gy[m])
        x = np.concatenate(xs) if xs else np.array([]); y = np.concatenate(ys) if ys else np.array([])
        if len(x) == 0:   # departamento muy chico: su centro
            ext = np.array(f["geometry"]["coordinates"][0][0]); x, y = ext[:, 0].mean(keepdims=True), ext[:, 1].mean(keepdims=True)
        out[did] = (x, y)
    return out


def _km(lon1, lat1, lon2, lat2):
    rx = np.radians(lon2 - lon1) * np.cos(np.radians((lat1 + lat2) / 2))
    ry = np.radians(lat2 - lat1)
    return 6371.0 * np.hypot(rx, ry)


def reparto(radio_km: float = RADIO_DEFECTO, activas: tuple | None = None) -> dict:
    """{depto: {plaza: fracción del departamento que atiende}} con el criterio de la plaza más cercana dentro del radio.
    `activas`: sólo las plazas que vendieron en el período (una plaza que todavía no abrió no le quita zona a las vecinas)."""
    # nodos: cada plaza y las sucursales que tiene en otra localidad (Serrano y Coronel Charlone son de Piedritas)
    nodos = [(p, g["lon"], g["lat"]) for p, g in F.PLAZAS_GEO.items()] + [(g["plaza"], g["lon"], g["lat"]) for g in F.SUBPLAZAS_GEO.values()]
    if activas is not None:
        nodos = [n for n in nodos if n[0] in activas]
    plazas = [n[0] for n in nodos]
    P = np.array([[n[1], n[2]] for n in nodos])
    out = {}
    for did, (x, y) in _grilla().items():
        if len(x) == 0:
            continue
        d = np.stack([_km(x, y, P[k, 0], P[k, 1]) for k in range(len(plazas))], 1)
        k = d.argmin(1); dmin = d.min(1)
        ok = dmin <= radio_km
        if not ok.any():
            continue
        fr = {}
        for i in np.unique(k[ok]):
            fr[plazas[i]] = fr.get(plazas[i], 0.0) + float(((k == i) & ok).sum() / len(x))
        out[did] = fr
    return out


# ---------------------------------------------------------------- supuestos
def supuestos() -> dict:
    g = F.parametro("gasto_ha") or GASTO_HA_DEFECTO
    r = F.parametro("radio_km") or RADIO_DEFECTO
    return {"gasto_ha": g, "radio_km": float(r), "cultivos": CULTIVOS}


def campanias() -> list[str]:
    with F.con() as c:
        return [r[0] for r in c.execute("SELECT DISTINCT campania FROM estimaciones ORDER BY campania")]


def area_deptos(campania: str | None = None) -> tuple[str | None, dict]:
    """{depto: {cultivo: {sembrada, produccion, rinde, nombre, provincia}}} de la campaña (la última si no se pide)."""
    cs = campanias()
    if not cs:
        return None, {}
    camp = campania if campania in cs else cs[-1]
    out = {}
    with F.con() as c:
        for cult, prov, did, nom, sem, prod, rin in c.execute(
                "SELECT cultivo, provincia, depto_id, departamento, sembrada, produccion, rinde FROM estimaciones WHERE campania=?", (camp,)):
            out.setdefault(did, {})[cult] = {"sembrada": sem, "produccion": prod, "rinde": rin, "nombre": nom, "provincia": prov}
    return camp, out


def mercado_depto(areas: dict, gasto: dict) -> dict:
    """{depto: {rubro: USD, total, area: {cultivo: ha}}}."""
    out = {}
    for did, cc in areas.items():
        m = {"fitosanitarios": 0.0, "fertilizantes": 0.0, "semillas": 0.0}
        ar = {}
        for cult in CULTIVOS:
            ha = (cc.get(cult) or {}).get("sembrada") or 0.0
            if not ha:
                continue
            ar[cult] = ha
            reg = gasto.get("regiones") or {}
            g = (reg.get(region_de(did)) or next(iter(reg.values()), {})).get(cult) if reg else (gasto.get("cultivos") or {}).get(cult)
            g = g or {}
            for rub in m:
                m[rub] += ha * float(g.get(rub) or 0)
        m["total"] = sum(m.values())
        m["area"] = ar
        m["region"] = region_de(did)
        out[did] = m
    return out


# ---------------------------------------------------------------- DESAB: venta, margen y EVA por plaza
def _ej_meses(ej: int) -> list[str]:
    return C.meses_ej(ej)


def meses_periodo(R: dict, periodo: str) -> tuple[list[str], str]:
    """«ejAAAA» = ejercicio que termina en junio de AAAA; «12m» = últimos 12 meses completos de la foto."""
    v = sorted(set(R["ventas"]["ym"].astype(str)))
    gen = str(R.get("generado") or "")[:7]
    comp = [m for m in v if m < gen] if gen else v
    if periodo == "12m":
        ms = comp[-12:]
        return ms, f"últimos 12 meses ({ms[0]} a {ms[-1]})"
    ej = int(periodo[2:])
    return _ej_meses(ej), f"EJ{str(ej)[2:]} (jul-{ej - 1} a jun-{ej})"


def venta_plazas(R: dict, meses: list[str]) -> dict:
    """Venta, costo y margen de la plaza por rubro (USD) en los meses pedidos. Combustibles va aparte."""
    v = R["ventas"].copy()
    v["ym"] = v["ym"].astype(str)
    v = v[v.ym.isin(meses)]
    v["suc"] = v["suc"].astype(int)
    v["plaza"] = v.suc.map(lambda s: "Combustibles" if s == C.SUC_COMBUSTIBLES else C.S2P.get(s))
    v = v[v.plaza.notna()]
    nom = {1: "fitosanitarios", 2: "fertilizantes", 3: "semillas", 4: "varios", 5: "combustibles"}
    out = {}
    for (p, r), g in v.groupby(["plaza", "rub"]):
        if int(r) not in nom:
            continue
        d = out.setdefault(p, {"rubros": {}, "venta": 0.0, "costo": 0.0, "venta_insumos": 0.0, "clientes_mes": 0})
        u, co = float(g.usd.sum()), float(g.costo.sum())
        d["rubros"][nom[int(r)]] = {"venta": u, "margen": u - co}
        d["venta"] += u; d["costo"] += co
        if int(r) in RUBROS_INS:
            d["venta_insumos"] += u
    for p, d in out.items():
        d["margen"] = d["venta"] - d["costo"]
        d["margen_pct"] = d["margen"] / d["venta"] if d["venta"] else None
    return out


def eva_plazas() -> dict:
    """EVA por plaza del último ejercicio cerrado: la fuente única de la plataforma (rentabilidad.plazas), que cierra con el
    EVA de la empresa. Del motor de mix de la consultoría quedan sólo la clase (qué hacer con la plaza) y su historia."""
    import os
    import rentabilidad
    r = rentabilidad.plazas()
    BI = pathlib.Path(os.environ.get("DESAB_BI_DATOS", r"C:/Users/j_p_r/jpr/desab-clarion-mcp/desab_bi/datos"))   # igual que causas/
    mix = {}
    try:
        m = json.loads((BI / "costo" / "motor_mix.json").read_text(encoding="utf-8"))
        mix = {x["plaza"]: x for x in (m.get("plazas") or {}).get("plazas", [])}
    except Exception:
        pass
    return {"ej": r["ej"], "fuente": "Rentabilidad por plaza (real, reconciliada con el EVA de la empresa): EVA = (EBIT + financiación de proveedores) × (1 − t) − WACC de todas las fuentes × capital bruto",
            "plazas": {x["entidad"]: {"eva": x["eva"], "ebita": x["ebit"], "capital": x["capital"], "contribucion": x["mb"] + x["bonif"] + x["gastos"],
                                      "servicios_centrales": x["central"], "clase": (mix.get(x["entidad"]) or {}).get("clase"),
                                      "eva_hist": (mix.get(x["entidad"]) or {}).get("eva_hist")} for x in r["plazas"]},
            "sin_asignar": r.get("sin_asignar"), "eva_empresa": r.get("eva_empresa")}


def competidores() -> list[dict]:
    try:
        return json.loads(COMPETIDORES.read_text(encoding="utf-8")).get("competidores", [])
    except Exception:
        return []


# ---------------------------------------------------------------- todo junto
def periodos(R: dict) -> list[list[str]]:
    v = sorted(set(R["ventas"]["ym"].astype(str)))
    ejs = sorted({C.ejercicio(m) for m in v})
    gen = str(R.get("generado") or "")[:7]
    cerrados = [e for e in ejs if f"{e}-06" < gen]
    return [["12m", "Últimos 12 meses"]] + [[f"ej{e}", f"EJ{str(e)[2:]}"] for e in reversed(cerrados)]


def mapa(R: dict, periodo: str | None = None, campania: str | None = None) -> dict:
    sup = supuestos()
    camp, areas = area_deptos(campania)
    mk = mercado_depto(areas, sup["gasto_ha"])
    if not periodo:
        pp = periodos(R)
        periodo = pp[1][0] if len(pp) > 1 else "12m"
    meses, etiqueta = meses_periodo(R, periodo)
    ej = int(periodo[2:]) if periodo.startswith("ej") else None
    ven = venta_plazas(R, meses)
    # una plaza que en el período vendió menos de 100 mil USD (recién abierta, p. ej. Chovet) no le quita zona a las vecinas
    activas = tuple(p for p, d in ven.items() if d["venta"] >= 100_000)
    rep = reparto(sup["radio_km"], activas)
    ev = eva_plazas()
    comp = competidores()
    plazas = {}
    for p, g in F.PLAZAS_GEO.items():
        mp = {"fitosanitarios": 0.0, "fertilizantes": 0.0, "semillas": 0.0, "total": 0.0}
        deptos, area = [], {}
        for did, fr in rep.items():
            if p not in fr or did not in mk:
                continue
            w = fr[p]
            for k in mp:
                mp[k] += mk[did][k] * w
            for cu, ha in mk[did]["area"].items():
                area[cu] = area.get(cu, 0.0) + ha * w
            deptos.append({"id": did, "fraccion": w, "mercado": mk[did]["total"] * w})
        v = ven.get(p) or {"rubros": {}, "venta": 0, "venta_insumos": 0, "margen": 0, "margen_pct": None}
        e = (ev["plazas"].get(p) or {})
        cerca = []
        for c in comp:
            sedes = c.get("sedes") or ([{"localidad": "", "lat": c["lat"], "lon": c["lon"]}] if c.get("lat") is not None else [])
            if not sedes:
                continue
            km, s0 = min(((float(_km(g["lon"], g["lat"], x["lon"], x["lat"])), x) for x in sedes), key=lambda z: z[0])
            if km <= sup["radio_km"] * 1.6:
                cerca.append({"nombre": c["nombre"], "km": round(km), "tipo": c.get("tipo"), "localidad": s0.get("localidad"),
                              "tamano": c.get("tamano"), "fuente": c.get("fuente")})
        cerca.sort(key=lambda x: x["km"])
        part = {k: (v["rubros"].get(k, {}).get("venta", 0.0) / mp[k] if mp[k] else None) for k in ("fitosanitarios", "fertilizantes", "semillas")}
        part["total"] = v["venta_insumos"] / mp["total"] if mp["total"] else None
        plazas[p] = {**g, "venta": v["venta"], "venta_insumos": v["venta_insumos"], "margen": v["margen"], "margen_pct": v["margen_pct"],
                     "rubros": v["rubros"], "eva": e.get("eva"), "ebita": e.get("ebita"), "capital": e.get("capital"), "clase": e.get("clase"),
                     "eva_hist": e.get("eva_hist"), "mercado": mp, "area_ha": area, "participacion": part,
                     "deptos": sorted(deptos, key=lambda d: -d["mercado"]), "competidores": cerca[:12]}
    # reparto a departamentos (para colorear el mapa)
    dep = {}
    for p, d in plazas.items():
        tot = d["mercado"]["total"] or 0.0
        for x in d["deptos"]:
            w = x["mercado"] / tot if tot else 0.0
            o = dep.setdefault(x["id"], {"venta": 0.0, "venta_insumos": 0.0, "eva": 0.0, "margen": 0.0, "plazas": [], "eva_conocido": False})
            o["venta"] += d["venta"] * w; o["venta_insumos"] += d["venta_insumos"] * w; o["margen"] += (d["margen"] or 0) * w
            if d["eva"] is not None:
                o["eva"] += d["eva"] * w; o["eva_conocido"] = True
            o["plazas"].append({"plaza": p, "fraccion": x["fraccion"], "peso": w})
    for did, m in mk.items():
        o = dep.setdefault(did, {"venta": 0.0, "venta_insumos": 0.0, "eva": None, "margen": 0.0, "plazas": [], "eva_conocido": False})
        if not o["eva_conocido"]:
            o["eva"] = None
        o.update(mercado=m["total"], region=m["region"], mercado_rubros={k: m[k] for k in ("fitosanitarios", "fertilizantes", "semillas")}, area_ha=m["area"],
                 nombre=next(iter(areas.get(did, {}).values()), {}).get("nombre"),
                 participacion=(o["venta_insumos"] / (m["total"] * sum(pp["fraccion"] for pp in o["plazas"]))
                                if o["plazas"] and m["total"] else None))
    sin_mapa = {p: {"venta": d["venta"], "venta_insumos": d["venta_insumos"], "margen": d["margen"], "eva": (ev["plazas"].get(p) or {}).get("eva")}
                for p, d in ven.items() if p not in F.PLAZAS_GEO}
    tot_mk = sum(d["mercado"]["total"] for d in plazas.values())
    tot_v = sum(d["venta_insumos"] for d in plazas.values())
    return {"ej": ej, "periodo": periodo, "periodo_txt": etiqueta, "periodos": periodos(R), "campanias": campanias(), "campania": camp, "supuestos": sup, "plazas": plazas, "deptos": dep, "sin_mapa": sin_mapa,
            "eva_fuente": ev["fuente"], "eva_ej": ev["ej"], "competidores": comp,
            "totales": {"mercado_zonas": tot_mk, "venta_insumos_zonas": tot_v, "participacion": tot_v / tot_mk if tot_mk else None},
            "criterio": __doc__}


# ---------------------------------------------------------------- ERP: localidad de cada cliente (para cuando vuelva la VPN)
SQL_COLUMNAS_CLIENTES = """SELECT COLUMN_NAME c FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='clientes'"""


def consulta_localidades(desde: str = "2025-07-01", intentos: int = 3) -> dict:
    """Venta de insumos por localidad del cliente (sólo lectura). Detecta las columnas de localidad/código postal/provincia
    de `clientes` en el esquema (no se conocen hasta poder consultar) y agrupa la venta. Con reintentos ante cortes de VPN.
    Uso: python -c "from mercado import zonas; print(zonas.consulta_localidades())"   (guarda datos/mercado_localidades.json)"""
    import db
    ult = None
    for i in range(intentos):
        try:
            with db.Sesion() as s:
                cols = [r["c"] for r in s.filas(SQL_COLUMNAS_CLIENTES)]
                pick = lambda *pat: next((c for c in cols if any(p in c.lower() for p in pat)), None)
                loc, cp, prov = pick("localidad", "ciudad"), pick("codpostal", "cod_postal", "cp"), pick("provincia")
                if not (loc or cp):
                    return {"ok": False, "error": "clientes no tiene columna de localidad ni de código postal", "columnas": cols}
                campos = ", ".join(f"cl.{c} {a}" for c, a in ((loc, "localidad"), (cp, "cp"), (prov, "provincia")) if c)
                grupo = ", ".join(str(k + 1) for k in range(sum(1 for c in (loc, cp, prov) if c)))
                sql = f"""SELECT {campos}, i.Rubro rub, COUNT(DISTINCT c.IdCliente) clientes,
                       SUM(CASE WHEN c.IdMoneda=2 THEN i.Cantidad*i.ImporteUnitarioM2
                                ELSE IF(i.ImporteNeto<>0,i.ImporteNeto,i.Cantidad*i.ImporteUnitario)/NULLIF(i.CotizacionM2,0) END) usd
                       FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion JOIN clientes cl ON cl.IdCliente=c.IdCliente
                       WHERE c.TipoCbte IN ('FC','NC','LCV') AND c.IDStatus IN (2,4) AND i.Fecha>='{desde}' AND i.Rubro IN (1,2,3)
                       GROUP BY {grupo}, {len(grupo.split(',')) + 1}"""
                filas = s.filas(sql)
            out = {"ok": True, "desde": desde, "columnas_usadas": {"localidad": loc, "cp": cp, "provincia": prov}, "filas": filas}
            (F.N.TRABAJO / "mercado_localidades.json").write_text(json.dumps(out, ensure_ascii=False, default=str), encoding="utf-8")
            return out
        except Exception as e:
            ult = e
            time.sleep(5 * (i + 1))
    return {"ok": False, "error": f"{type(ult).__name__}: {ult}"}
