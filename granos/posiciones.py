"""Posición de granos de DESAB tomada del ERP (sólo lectura) y llevada a cereal × mes de entrega.

Cómo está guardado en la base (verificado el 22/10/2026):
  * `contratos` son SÓLO contratos de VENTA a exportadores (Tipo_Cbte = CVT), con TipoOperacion 1 (venta propia), 2 y 3
    (con IdProveedor: venta cuyo cobro se cede a un proveedor, p. ej. Bunge, o de otra sucursal de DESAB).
    Familia: contrato base (IdTrans_CtoBase = 0) + contratos hijos de cada fijación (IdTrans_CtoBase = base). Los kilos del base
    no bajan al fijar: fijado = Σ kilos de los hijos. Tipo_Contrato 1, 2, 4 = precio hecho; 3, 5, 8 = a fijar.
  * Entregas: `cereal_aplica_cporte` (cartas de porte aplicadas a contratos, TipoCbte_D CVT o CCV) sobre el base o los hijos.
  * Compras con precio a productores: `cereal_aplica_parcial` CEC con TipoLiquidacion F/T (certificado liquidado) y LPC/FCC/LFC
    (compra directa liquidada, cosecha tomada de la carta de porte). Lo recibido en planta: `certificados_a`.
  * Las cuentas de existencia de granos (1.1.04.02) no se usan desde 2015: DESAB acopia y revende; no hay stock propio contable.
  * Deuda de clientes por vencimiento: última foto de `pbi_deuda_clie_item` (Tipo «Deuda u$s», rangos de la cabecera).
  * Parte que cada cliente paga con granos: `valores` con forma de pago CER sobre el total cobrado en 24 meses.
  * Cereal de cada cliente: certificados (`certificados_a`, IdProductor = IdCliente) de los últimos 24 meses.
  * Pizarra: `bcr_pizarra` (Cámara de Rosario, al día); `pizarra_cereal` está detenida desde 2025.

Posición con precio (la que tiene riesgo de precio) por cereal y cosecha = compras con precio − ventas con precio. Las ventas
y compras a fijar se compensan entre sí (las dos van al precio del día de fijación). Calibración: en la cosecha 24/25, ya
cerrada, este cálculo da −4,5 % en soja, −1 % en maíz y −4 % en trigo del volumen: es el error de medición (SUPUESTO a
validar con el área de Granos).
"""
from __future__ import annotations

import datetime as dt
import json
import re
import threading
import time
from collections import defaultdict

import nucleo as N
import config as C

from . import mercado as M

# ------------------------------------------------------------------ cereales
GRUPO = {23: "Soja", 24: "Soja", 2300: "Soja", 2301: "Soja", 2302: "Soja", 19: "Maíz", 26: "Maíz", 27: "Maíz",
         15: "Trigo", 10: "Trigo", 14: "Trigo", 25: "Trigo", 1: "Girasol", 2: "Girasol", 4: "Girasol", 22: "Sorgo",
         11: "Cebada", 12: "Cebada", 17: "Cebada"}
REFERENCIA = {"Cebada": "Trigo"}   # cereales sin futuro en A3: se valúan con el futuro de otro (SUPUESTO)
ORDEN = ["Soja", "Maíz", "Trigo", "Girasol", "Sorgo", "Cebada", "Otros"]
FORMAS_COBRO = ("CER", "CH3", "DEP", "TAR", "EFE", "COM", "LSA")
TTL = 900

_cache = {"t": 0.0, "foto": None, "error": None}
_lock = threading.Lock()


def grupo(cod) -> str:
    try:
        return GRUPO.get(int(cod), "Otros")
    except (TypeError, ValueError):
        return "Otros"


def cosecha_txt(c) -> str:
    c = int(c or 0)
    return f"{str(c)[:2]}/{str(c)[2:]}" if c >= 1000 else "s/d"


# ------------------------------------------------------------------ consultas (sólo SELECT)
SQL = {
    "familias": """
WITH e AS (SELECT a.IdTrans_Destino id, SUM(a.Cantidad) kg FROM cereal_aplica_cporte a
           WHERE a.TipoCbte_D IN ('CVT','CCV') AND a.IdStatus<>0 GROUP BY 1),
     fam AS (SELECT COALESCE(NULLIF(c.IdTrans_CtoBase,0), c.IdTransaccion) base, SUM(COALESCE(e.kg,0)) ent
             FROM contratos c LEFT JOIN e ON e.id=c.IdTransaccion WHERE c.idStatus_Contrato<>0 GROUP BY 1),
     h AS (SELECT IdTrans_CtoBase base, SUM(Kilos) kg,
                  SUM(Kilos*Precio_Venta*(IdMoneda=2)) usd_kg, SUM(Kilos*(IdMoneda=2)) kg_usd,
                  SUM(Kilos*Precio_Venta*(IdMoneda<>2)) ars_kg, SUM(Kilos*(IdMoneda<>2)) kg_ars,
                  SUM(Kilos*(idStatus_Contrato=1)) kg_abiertos
           FROM contratos WHERE idStatus_Contrato<>0 AND IdTrans_CtoBase<>0 GROUP BY 1)
SELECT b.IdTransaccion id, b.idStatus_Contrato st, b.TipoOperacion op, b.Tipo_Contrato tc, b.Cod_Cereal cer, b.Cosecha cos,
       DATE_FORMAT(b.Fecha,'%Y-%m-%d') f, DATE_FORMAT(b.FecVto_Entrega_D,'%Y-%m-%d') fed, DATE_FORMAT(b.FecVto_Entrega_H,'%Y-%m-%d') feh,
       DATE_FORMAT(b.FecVto_Fijacion_H,'%Y-%m-%d') ffh, b.Kilos kg, b.Precio_Venta pr, b.IdMoneda m, b.Cotizacion tc_cto,
       b.NroContrato nro, b.IdExportador ex, b.IdCorredor co, b.IdProveedor prov, COALESCE(fam.ent,0) ent,
       COALESCE(h.kg,0) fij, h.usd_kg, h.kg_usd, h.ars_kg, h.kg_ars
FROM contratos b LEFT JOIN fam ON fam.base=b.IdTransaccion LEFT JOIN h ON h.base=b.IdTransaccion
WHERE b.idStatus_Contrato<>0 AND b.IdTrans_CtoBase=0 AND (b.idStatus_Contrato=1 OR b.Cosecha>=%(cos0)s)""",
    "compras_cert": """
SELECT p.Cosecha cos, p.Cod_Cereal cer, ROUND(SUM(p.Cantidad)) kg FROM cereal_aplica_parcial p
WHERE p.IdStatus<>0 AND p.TipoCbte='CEC' AND p.TipoLiquidacion IN ('F','T') AND p.Cosecha>=%(cos0)s GROUP BY 1,2""",
    "compras_directas": """
SELECT c.Cosecha cos, c.Cod_Cereal cer, ROUND(SUM(p.Cantidad)) kg FROM cereal_aplica_parcial p JOIN cporte c ON c.IdTransaccion=p.IdTrans_Destino
WHERE p.IdStatus<>0 AND p.TipoCbte IN ('LPC','FCC','LFC') AND c.Cosecha>=%(cos0)s GROUP BY 1,2""",
    "recibido": """
SELECT Cosecha cos, Cod_Cereal cer, ROUND(SUM(Kilos_Liquidar)) kg, COUNT(*) n FROM certificados_a WHERE IdStatus<>0 AND Cosecha>=%(cos0)s GROUP BY 1,2""",
    "salidas_cert": """
SELECT p.Cosecha cos, p.Cod_Cereal cer, ROUND(SUM(p.Cantidad)) kg FROM cereal_aplica_parcial p
WHERE p.IdStatus<>0 AND p.TipoCbte IN ('CEC','CEB') AND p.TipoLiquidacion='P' AND p.Cosecha>=%(cos0)s GROUP BY 1,2""",
    "pizarra": """
SELECT b.Grano grano, DATE_FORMAT(b.FechaOperacion,'%%Y-%%m-%%d') f, b.Precio ars, b.PrecioDolar usd, b.Estimado est FROM bcr_pizarra b
WHERE b.Id IN (SELECT MAX(Id) FROM bcr_pizarra GROUP BY IdGrano)""",
    "deuda_cab": """SELECT IdAsiento id, DATE_FORMAT(FechaHasta,'%Y-%m-%d') f, CotizacionM2 tc, Rango1 r1, Rango2 r2, Rango3 r3, Rango4 r4, Rango5 r5,
Rango6 r6, Rango7 r7 FROM pbi_deuda_clie_cab ORDER BY FechaHasta DESC, IdAsiento DESC LIMIT 1""",
    "deuda": """
SELECT i.Cliente cli, i.Crediticia cat, i.IdSuc suc, i.Sucursal sucursal, i.Region region, i.Anterior a0, i.Rango1 r1, i.Rango2 r2, i.Rango3 r3,
       i.Rango4 r4, i.Rango5 r5, i.Rango6 r6, i.Rango7 r7, i.Resto r8, i.Sub_Total tot
FROM pbi_deuda_clie_item i WHERE i.IdAsiento=%(asiento)s AND i.Tipo='Deuda u$s' AND i.Sub_Total>0""",
    "cobros": """
SELECT v.IdCliente cli, ROUND(SUM(CASE WHEN v.IdFormaDePago='CER' THEN COALESCE(NULLIF(v.ImporteM2,0), v.ImporteM1/NULLIF(v.CotizacionM2,0)) ELSE 0 END)) granos,
       ROUND(SUM(COALESCE(NULLIF(v.ImporteM2,0), v.ImporteM1/NULLIF(v.CotizacionM2,0)))) total
FROM valores v WHERE v.IdCliente>0 AND v.Fecha_Alta>=DATE_SUB(CURDATE(), INTERVAL 24 MONTH) AND v.IdFormaDePago IN ('CER','CH3','DEP','TAR','EFE','COM','LSA')
GROUP BY 1 HAVING granos>0""",
    "mezcla": """
SELECT IdProductor cli, Cod_Cereal cer, ROUND(SUM(Kilos_Liquidar)) kg FROM certificados_a
WHERE IdStatus<>0 AND Fecha>=DATE_SUB(CURDATE(), INTERVAL 24 MONTH) AND Kilos_Liquidar>0 GROUP BY 1,2""",
    "cuentas": """
SELECT p.CodCuenta cod, MAX(p.Descripcion) des, ROUND(SUM(i.Debe-i.Haber),2) saldo FROM asientos a JOIN asientos_items i ON i.IdAsiento=a.Id
JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
WHERE a.IdStatus IN (2,4) AND p.CodCuenta IN ('1.1.03.01.001.002','1.1.03.01.001.003','1.1.03.01.001.007','2.1.01.01.001.003',
      '2.1.01.01.001.004','2.1.01.01.001.006','2.1.01.01.004.002') GROUP BY p.CodCuenta""",
    "nombres_ex": "SELECT IdExportador id, TRIM(Razon_Social) n FROM exportadores",
    "nombres_co": "SELECT IdCorredor id, TRIM(Razon_Social) n FROM corredores",
}
CUENTAS_PESOS = {"1.1.03.01.001.003": +1, "1.1.03.01.001.007": +1, "2.1.01.01.001.003": +1, "2.1.01.01.001.006": +1}


def _sql(nombre: str, **k) -> str:
    q = SQL[nombre]
    if k:
        q = q.replace("%%", "\x00")
        for kk, v in k.items():
            q = q.replace(f"%({kk})s", str(int(v)))
        q = q.replace("\x00", "%")
    return q


def _leer_base() -> dict:
    import db
    hoy = dt.date.today()
    cos0 = (hoy.year - 1 - (1 if hoy.month < 7 else 0)) % 100 * 100 + (hoy.year - (1 if hoy.month < 7 else 0)) % 100   # campaña en curso
    cal = cos0 - 101                                                                                                     # cerrada: calibración
    out, t0 = {}, time.time()
    with db.Sesion() as s:
        for k in ("familias", "compras_cert", "compras_directas", "recibido", "salidas_cert", "nombres_ex", "nombres_co"):
            out[k] = s.filas(_sql(k, cos0=cal))
        out["pizarra"] = s.filas(SQL["pizarra"].replace("%%", "%"))
        cab = s.filas(SQL["deuda_cab"])
        out["deuda_cab"] = cab[0] if cab else None
        out["deuda"] = s.filas(_sql("deuda", asiento=cab[0]["id"])) if cab else []
        out["cobros"] = s.filas(SQL["cobros"])
        out["mezcla"] = s.filas(SQL["mezcla"])
        try:
            out["cuentas"] = s.filas(SQL["cuentas"])
        except Exception as e:     # la consulta contable es la más pesada: si falla, sigue sin ella
            out["cuentas"] = []
            out["aviso_cuentas"] = str(e)
    out["cos0"], out["cos_cal"] = cos0, cal
    out["leido"] = dt.datetime.now().isoformat(timespec="seconds")
    out["segundos"] = round(time.time() - t0, 1)
    return out


def _guardar_foto(f: dict):
    with N.sqlite("granos") as c:
        c.execute("CREATE TABLE IF NOT EXISTS fotos_erp(momento TEXT PRIMARY KEY, datos TEXT)")
        c.execute("INSERT OR REPLACE INTO fotos_erp VALUES(?,?)", (f["leido"], json.dumps(f, default=str)))
        c.execute("DELETE FROM fotos_erp WHERE momento NOT IN (SELECT momento FROM fotos_erp ORDER BY momento DESC LIMIT 5)")


def _ultima_foto() -> dict | None:
    with N.sqlite("granos") as c:
        c.execute("CREATE TABLE IF NOT EXISTS fotos_erp(momento TEXT PRIMARY KEY, datos TEXT)")
        r = c.execute("SELECT datos FROM fotos_erp ORDER BY momento DESC LIMIT 1").fetchone()
    return json.loads(r[0]) if r else None


def foto_erp(refrescar: bool = False) -> dict:
    """Lectura de la base con caché de 15 minutos; si la base no responde, la última foto guardada (con aviso)."""
    with _lock:
        if not refrescar and _cache["foto"] and time.time() - _cache["t"] < TTL:
            return _cache["foto"]
        try:
            f = _leer_base()
            _guardar_foto(f)
            _cache.update(t=time.time(), foto=f, error=None)
        except Exception as e:
            f = _cache["foto"] or _ultima_foto()
            if not f:
                raise RuntimeError(f"No se pudo leer la base del ERP y no hay foto guardada: {e}")
            f = {**f, "aviso": f"La base no respondió ({type(e).__name__}); se usa la foto del {f['leido'][:16].replace('T', ' ')}."}
            _cache.update(t=time.time(), foto=f, error=str(e))
        return f


# ------------------------------------------------------------------ armado
def _ym_hoy() -> str:
    return dt.date.today().strftime("%Y-%m")


def _mes_entrega(fecha: str | None) -> str:
    """Mes de entrega del contrato; lo vencido va al mes en curso (disponible)."""
    hoy = _ym_hoy()
    if not fecha or fecha[:4] in ("0000", "1899"):
        return hoy
    return max(fecha[:7], hoy)


def _tc(F: dict) -> float:
    cab = F.get("deuda_cab") or {}
    return float(cab.get("tc") or 0) or 1500.0


def contratos(F: dict) -> list[dict]:
    """Contratos de venta abiertos (familias) con kilos, fijado, entregado, pendiente, precio en USD/t y estado de precio."""
    tc = _tc(F)
    ex = {r["id"]: r["n"] for r in F.get("nombres_ex", [])}
    co = {r["id"]: r["n"] for r in F.get("nombres_co", [])}
    out = []
    for r in F["familias"]:
        kg, ent, fij = float(r["kg"] or 0), float(r["ent"] or 0), float(r["fij"] or 0)
        a_fijar = int(r["tc"] or 0) in (3, 5, 8)
        if a_fijar:
            fij = min(fij, kg)
            pr_usd = None
            if (r.get("kg_usd") or 0) + (r.get("kg_ars") or 0) > 0:
                usd = (r.get("usd_kg") or 0) + (r.get("ars_kg") or 0) / tc
                pr_usd = usd / ((r.get("kg_usd") or 0) + (r.get("kg_ars") or 0))
        else:
            fij = kg
            tcc = float(r.get("tc_cto") or 0) or tc
            pr_usd = float(r["pr"] or 0) / (tcc if int(r["m"] or 1) != 2 else 1) if r["pr"] else None
        pend = max(kg - ent, 0.0)
        if int(r["st"]) == 2:    # cerrado: lo que vale es lo entregado
            kg_ef, pend = ent, 0.0
            fij = ent if not a_fijar else min(fij, ent)
        else:
            kg_ef = kg
        out.append({
            "id": r["id"], "nro": r["nro"], "cereal": grupo(r["cer"]), "cod_cereal": r["cer"], "cosecha": int(r["cos"] or 0),
            "abierto": int(r["st"]) == 1, "tipo": "a fijar" if a_fijar else "precio hecho", "tipo_contrato": r["tc"], "operacion": r["op"],
            "fecha": r["f"], "entrega_desde": r["fed"], "entrega_hasta": r["feh"], "fijacion_hasta": r["ffh"], "mes": _mes_entrega(r["feh"]),
            "t": kg_ef / 1000, "t_fijadas": fij / 1000, "t_entregadas": ent / 1000, "t_pendientes": pend / 1000,
            # con precio y sin entregar: venta en corto; entregado sin fijar: el precio lo pone el mercado al fijar (largo)
            "t_precio_pend": max(fij - ent, 0) / 1000, "t_entregado_sin_fijar": max(ent - fij, 0) / 1000,
            "t_sin_fijar_pend": max(kg_ef - max(fij, ent), 0) / 1000,
            "precio_usd": pr_usd, "moneda": "USD" if int(r["m"] or 1) == 2 else "ARS", "precio_original": r["pr"],
            "exportador": ex.get(r["ex"], str(r["ex"] or "")), "corredor": co.get(r["co"], str(r["co"] or "")),
            "cede_a_proveedor": bool(r.get("prov")),
        })
    return out


def libro_acopio(F: dict, cts: list[dict]) -> list[dict]:
    """Por cereal y cosecha: recibido, compras con precio, ventas con precio y la posición neta con precio."""
    agg = defaultdict(lambda: defaultdict(float))
    for r in F["recibido"]:
        agg[(grupo(r["cer"]), int(r["cos"]))]["recibido"] += float(r["kg"] or 0) / 1000
    for r in F["salidas_cert"]:
        agg[(grupo(r["cer"]), int(r["cos"]))]["salido_cert"] += float(r["kg"] or 0) / 1000
    for k in ("compras_cert", "compras_directas"):
        for r in F[k]:
            agg[(grupo(r["cer"]), int(r["cos"]))]["compras_precio"] += float(r["kg"] or 0) / 1000
    for c in cts:
        a = agg[(c["cereal"], c["cosecha"])]
        a["ventas_precio"] += c["t_fijadas"] if c["tipo"] == "a fijar" else c["t"]
        a["ventas_total"] += c["t"]
        a["ventas_sin_fijar"] += c["t"] - (c["t_fijadas"] if c["tipo"] == "a fijar" else c["t"])
        a["entregado"] += c["t_entregadas"]
        a["pendiente_entrega"] += c["t_pendientes"]
        a["precio_pend"] += c["t_precio_pend"]
        a["contratos_abiertos"] += 1 if c["abierto"] else 0
    out = []
    for (g, cos), a in agg.items():
        if cos < F.get("cos_cal", F["cos0"]):
            continue
        cal = cos < F["cos0"]
        neto = a["compras_precio"] - a["ventas_precio"]
        out.append({"cereal": g, "cosecha": cos, "cosecha_txt": cosecha_txt(cos), **{k: round(v, 1) for k, v in a.items()},
                    "neto_precio": round(neto, 1), "calibracion": cal,
                    "desvio_pct": (neto / a["ventas_precio"]) if cal and a["ventas_precio"] else None})
    return sorted(out, key=lambda x: (ORDEN.index(x["cereal"]) if x["cereal"] in ORDEN else 99, x["cosecha"]))


def _rangos(cab: dict) -> list[tuple[dt.date | None, dt.date | None]]:
    out = []
    for k in ("r1", "r2", "r3", "r4", "r5", "r6", "r7"):
        m = re.findall(r"(\d{1,2})/(\d{2})/(\d{2})", str(cab.get(k) or ""))
        fechas = []
        for d, mm, a in m:
            a = int(a)
            if a == 0:
                fechas.append(None)
                continue
            try:
                fechas.append(dt.date(2000 + a, int(mm), int(d)))
            except ValueError:
                fechas.append(None)
        out.append((fechas[0] if fechas else None, fechas[1] if len(fechas) > 1 else None))
    return out


def _mes_canje(cereal: str, desde: dt.date | None, hasta: dt.date | None) -> str:
    """Mes en que se espera cobrar en granos un tramo de vencimientos: vencido -> ya (disponible); un mes -> ese mes;
    un año entero -> el mes de cosecha del cereal dentro del tramo."""
    hoy = dt.date.today()
    if hasta and hasta < hoy:
        return _ym_hoy()
    if desde and hasta and (desde.year, desde.month) == (hasta.year, hasta.month):
        return max(desde.strftime("%Y-%m"), _ym_hoy())
    ini = max(desde or hoy, hoy)
    cand = [dt.date(a, m, 15) for m in M.COSECHA.get(cereal, [5]) for a in (ini.year, ini.year + 1)]
    cand = [c for c in cand if c >= ini and (hasta is None or c <= hasta)]
    return min(cand).strftime("%Y-%m") if cand else (hasta or ini).strftime("%Y-%m")


def plaza_de(suc) -> str:
    try:
        return C.S2P.get(int(suc), "Otras")
    except (TypeError, ValueError):
        return "Otras"


def canje(F: dict, gastos: float) -> dict:
    """Canje esperado: deuda en USD de cada cliente × parte que paga con granos × su mezcla de cereales, al mes de cosecha
    del tramo de vencimiento. Toneladas = USD ÷ (futuro de esa posición × (1 − gastos))."""
    cab = F.get("deuda_cab")
    if not cab:
        return {"filas": [], "clientes": [], "corte": None}
    rangos = _rangos(cab)
    share = {int(r["cli"]): (float(r["granos"] or 0) / float(r["total"])) for r in F["cobros"] if r.get("total")}
    mez = defaultdict(lambda: defaultdict(float))
    for r in F["mezcla"]:
        g = grupo(r["cer"])
        if g != "Otros":
            mez[int(r["cli"])][g] += float(r["kg"] or 0)
    filas, clientes = [], []
    for d in F["deuda"]:
        m = re.search(r"\((\d+)-(\d+)\)\s*$", d["cli"] or "")
        if not m:
            continue
        cid = int(m.group(1)) * 1_000_000 + int(m.group(2))
        sh = min(max(share.get(cid, 0.0), 0.0), 1.0)
        if sh <= 0:
            continue
        mx = mez.get(cid) or {"Soja": 1.0}
        tot_mx = sum(mx.values()) or 1.0
        nombre = re.sub(r"^[A-Z]--", "", re.sub(r"\s*\(\d+-\d+\)\s*$", "", d["cli"])).strip()
        plaza = plaza_de(d["suc"])
        cli_usd, cli_t = 0.0, 0.0
        for i, k in enumerate(("r1", "r2", "r3", "r4", "r5", "r6", "r7")):
            usd = float(d.get(k) or 0) * sh
            if k == "r1":
                usd += float(d.get("a0") or 0) * sh
            if usd <= 1:
                continue
            for g, w in mx.items():
                u = usd * w / tot_mx
                mes = _mes_canje(g, *rangos[i])
                fut = M.futuro_para(REFERENCIA.get(g, g), mes)
                F_ = fut["ajuste"] if fut else None
                t = u / (F_ * (1 - gastos)) if F_ else None
                filas.append({"cliente_id": cid, "cliente": nombre, "categoria": d.get("cat"), "plaza": plaza, "sucursal": d.get("sucursal"),
                              "cereal": g, "mes": mes, "usd": u, "t": t, "simbolo": fut["simbolo"] if fut else None, "futuro": F_,
                              "parte_granos": sh})
                cli_usd += u
                cli_t += t or 0
        clientes.append({"cliente_id": cid, "cliente": nombre, "categoria": d.get("cat"), "plaza": plaza, "sucursal": d.get("sucursal"),
                         "deuda_usd": float(d["tot"] or 0), "parte_granos": sh, "canje_usd": cli_usd, "t": cli_t,
                         "cereal": max(mx, key=mx.get)})
    clientes.sort(key=lambda x: -x["canje_usd"])
    return {"filas": filas, "clientes": clientes, "corte": cab.get("f"), "tc": cab.get("tc"),
            "rangos": [f"{a.isoformat() if a else '…'} a {b.isoformat() if b else '…'}" for a, b in rangos]}


def pesos(F: dict, cts: list[dict]) -> dict:
    """Exposición en pesos de granos: saldos contables de granos a cobrar y a pagar en pesos + ventas en pesos con precio sin entregar."""
    tc = _tc(F)
    cuentas = [{"cuenta": r["cod"], "descripcion": r["des"], "saldo_ars": float(r["saldo"] or 0)} for r in F.get("cuentas", [])]
    neto_ctas = sum(c["saldo_ars"] for c in cuentas if c["cuenta"] in CUENTAS_PESOS)
    ventas_ars = sum(c["t_precio_pend"] * (c["precio_usd"] or 0) * tc for c in cts if c["abierto"] and c["moneda"] == "ARS")
    neto = neto_ctas + ventas_ars
    return {"tc": tc, "cuentas": cuentas, "neto_cuentas_ars": neto_ctas, "ventas_pesos_pend_ars": ventas_ars, "neto_ars": neto,
            "neto_usd": neto / tc, "aviso": F.get("aviso_cuentas")}


def pizarra(F: dict) -> list[dict]:
    return [{"grano": r["grano"], "fecha": r["f"], "ars": r["ars"], "usd": r["usd"], "estimado": bool(r["est"])} for r in F.get("pizarra", [])]
