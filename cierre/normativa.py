"""Normativa e índices para el cierre contable, conectados al RAG oficial de legislación (desab-legislacion-mcp).

- Índices: la serie oficial FACPCE (Res. JG 539/18) que baja el RAG cada semana se copia sola a datos/cierre/indices_facpce.csv
  cuando trae meses nuevos (la usan la reexpresión RT 54 de la plataforma y la app de cierre).
- Normativa: búsqueda con cita (norma · párrafo/artículo · vigencia · link oficial) sobre FACPCE, CPCE, LGS e impuestos; temas
  fijos por rubro del ESP, línea del ER y estado, para abrir la norma desde el estado contable.

Sólo lee texto legal público: no manda datos de DESAB a ningún lado. Si el RAG no está instalado, todo responde «no disponible».
"""
from __future__ import annotations

import functools
import json
import os
import sys
import threading
from pathlib import Path

import nucleo as N

RAG = Path(os.environ.get("DESAB_LEGISLACION_DIR", r"C:\Users\j_p_r\jpr\desab-legislacion-mcp"))
SERIE_RAG = RAG / "corpus" / "indices_facpce" / "serie.json"
CSV = N.TRABAJO / "cierre" / "indices_facpce.csv"
FUENTE = N.TRABAJO / "cierre" / "indices_facpce_fuente.json"
_lock = threading.Lock()

# Tema → consulta al RAG (con la norma nombrada: así sale primero la RT 54 vigente y no el material de apoyo)
TEMAS = {
    # estados y cuestiones generales
    "unidad_medida": ("Unidad de medida y reexpresión", "RT 54 unidad de medida moneda homogénea reexpresión"),
    "indice": ("Índice para reexpresar (JG 539/18)", "índice reexpresión estados contables resolución JG 539/18 IPC"),
    "recpam": ("RECPAM y resultados financieros", "RT 54 resultado por exposición al cambio en el poder adquisitivo de la moneda estado de resultados"),
    "tenencia": ("Resultados por tenencia", "RT 54 resultados financieros y por tenencia presentación"),
    "comparativa": ("Información comparativa", "RT 54 información comparativa ejercicio anterior"),
    "efe": ("Estado de flujo de efectivo", "RT 54 estado de flujo de efectivo método directo indirecto"),
    "eepn": ("Estado de evolución del patrimonio neto", "RT 54 estado de evolución del patrimonio neto"),
    "notas": ("Notas e información a revelar", "RT 54 información a revelar notas estados contables"),
    "anexos": ("Anexos e información complementaria", "RT 54 información complementaria anexos bienes de uso"),
    "impdif": ("Impuesto a las ganancias diferido", "RT 54 impuesto a las ganancias diferido medición"),
    "tamano": ("Entidad pequeña o mediana (montos)", "montos de ingresos entidad pequeña mediana RT 54"),
    "modelo": ("Modelos de estados contables RT 54", "modelo estados contables RT 54 entidad mediana con fines de lucro"),
    "auditoria": ("Informe del auditor (RT 37)", "modelo informe del auditor independiente estados contables RT 37 opinión favorable"),
    "legalizacion": ("Legalización en el CPCECABA", "legalización estados contables requisitos firma CPCECABA"),
    "reserva_legal": ("Reserva legal (LGS art. 70)", "reserva legal cinco por ciento ganancias veinte por ciento capital"),
    "asamblea": ("Aprobación por asamblea (LGS)", "asamblea ordinaria consideración balance general estado de resultados memoria"),
    # rubros del estado de situación patrimonial
    "Caja y bancos": ("Efectivo y equivalentes", "RT 54 efectivo equivalentes de efectivo medición moneda extranjera"),
    "Inversiones financieras": ("Inversiones", "RT 54 inversiones medición valor razonable costo amortizado"),
    "Cuentas por cobrar a clientes en moneda": ("Créditos por ventas", "RT 54 créditos medición valor descontado intereses implícitos"),
    "Créditos impositivos": ("Créditos impositivos", "RT 54 créditos en moneda medición"),
    "Otras cuentas por cobrar en moneda": ("Otros créditos", "RT 54 créditos en moneda medición"),
    "Otras cuentas por cobrar no corrientes": ("Otros créditos no corrientes", "RT 54 créditos no corrientes valor descontado"),
    "Bienes de cambio": ("Bienes de cambio", "RT 54 bienes de cambio costo de reposición medición periódica"),
    "Participaciones en subsidiarias, asociadas y negocios conjuntos": ("Participaciones (VPP)", "RT 54 inversiones en entidades controladas asociadas método de la participación"),
    "Bienes de uso": ("Bienes de uso", "RT 54 propiedad planta y equipo bienes de uso medición depreciación revaluación"),
    "Activos intangibles": ("Activos intangibles", "RT 54 activos intangibles medición amortización"),
    "Proveedores de bienes y servicios": ("Deudas comerciales", "RT 54 pasivos en moneda medición deudas"),
    "Préstamos y otros pasivos financieros": ("Préstamos", "RT 54 préstamos pasivos financieros costo amortizado tasa de interés"),
    "Préstamos y otros pasivos financieros no corrientes": ("Préstamos no corrientes", "RT 54 préstamos pasivos financieros costo amortizado tasa de interés"),
    "Deudas fiscales": ("Deudas fiscales", "RT 54 impuesto a las ganancias corriente pasivo"),
    "Deudas fiscales no corrientes": ("Pasivo por impuesto diferido", "RT 54 impuesto a las ganancias diferido medición"),
    "Deudas laborales y previsionales": ("Deudas laborales", "RT 54 beneficios a los empleados pasivo"),
    "Otras deudas": ("Otras deudas", "RT 54 pasivos en moneda medición deudas"),
    "Otras deudas no corrientes": ("Otras deudas no corrientes", "RT 54 pasivos no corrientes valor descontado"),
    "Capital suscripto": ("Capital y ajuste de capital", "RT 54 patrimonio neto capital ajuste de capital reexpresión"),
    "Ajuste de capital": ("Ajuste de capital", "RT 54 patrimonio neto capital ajuste de capital reexpresión"),
    "Reserva legal": ("Reserva legal (LGS art. 70)", "reserva legal cinco por ciento ganancias veinte por ciento capital"),
    "Reserva voluntaria": ("Reservas (LGS art. 70)", "reservas facultativas razonables y responden a una prudente administración"),
    "Resultados no asignados": ("Resultados no asignados", "RT 54 resultados no asignados patrimonio neto"),
    # líneas del estado de resultados
    "Ventas netas de bienes y servicios": ("Ingresos por ventas", "RT 54 ingresos por ventas reconocimiento"),
    "Costo de bienes vendidos y servicios prestados": ("Costo de ventas", "RT 54 costo de ventas bienes de cambio costo de reposición"),
    "Comisiones por operaciones de cuenta y orden": ("Ingresos por comisiones", "RT 54 ingresos comisiones intermediación"),
    "Resultados financieros y por tenencia (incluido el RECPAM)": ("Resultados financieros y RECPAM", "RT 54 resultados financieros y por tenencia presentación"),
    "Impuesto a las ganancias": ("Impuesto a las ganancias", "RT 54 impuesto a las ganancias diferido medición"),
}
DOMINIOS_CIERRE = {"contable", "societario", "impositivo_nacional", "convenio_multilateral", "prov_buenos_aires",
                   "prov_santa_fe", "prov_cordoba", None}


@functools.lru_cache(maxsize=1)
def _S():
    """Importa el servidor del RAG (funciones buscar, leer_norma, vigencia, indice_facpce). None si no está."""
    if not (RAG / "servidor_legislacion.py").exists():
        return None
    if str(RAG) not in sys.path:
        sys.path.append(str(RAG))   # al final: el RAG tiene comun.py, que no choca con módulos de la plataforma
    import servidor_legislacion as S  # noqa: E402
    return S


def disponible() -> bool:
    try:
        return _S() is not None
    except Exception:  # noqa: BLE001
        return False


# ------------------------------------------------------------------ índices
def sincronizar_indices(forzar: bool = False) -> dict:
    """Copia la serie oficial FACPCE del RAG a datos/cierre/indices_facpce.csv si trae meses nuevos o cambió."""
    if not SERIE_RAG.exists():
        return {"ok": False, "motivo": f"No está la serie del RAG ({SERIE_RAG})"}
    with _lock:
        d = json.loads(SERIE_RAG.read_text(encoding="utf-8"))
        previo = json.loads(FUENTE.read_text(encoding="utf-8")) if FUENTE.exists() else {}
        if not forzar and CSV.exists() and previo.get("hasta") == d["hasta"] and previo.get("fecha_descarga") == d["fecha_descarga"]:
            return {"ok": True, "cambio": False, "hasta": d["hasta"]}
        CSV.parent.mkdir(parents=True, exist_ok=True)
        tmp = CSV.with_suffix(".tmp")
        tmp.write_text("mes,indice\n" + "".join(f"{m},{v!r}\n" for m, v in d["serie"].items()), encoding="utf-8")
        os.replace(tmp, CSV)
        meta = {k: d[k] for k in ("fuente", "url", "pagina", "metodologia", "fecha_descarga", "desde", "hasta")}
        FUENTE.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        return {"ok": True, "cambio": True, "hasta": d["hasta"], "antes": previo.get("hasta")}


_ULT = [0.0]


def sincronizar_si_toca() -> None:
    """Llamada barata desde indices.indice(): revisa el RAG como mucho cada 10 minutos."""
    import time
    if time.time() - _ULT[0] < 600:
        return
    _ULT[0] = time.time()
    try:
        sincronizar_indices()
    except Exception:  # noqa: BLE001  (el cierre sigue con la tabla que tenga)
        pass


def fuente_indices() -> dict:
    return json.loads(FUENTE.read_text(encoding="utf-8")) if FUENTE.exists() else {}


def cita_indices() -> str:
    f = fuente_indices()
    return f"{f['fuente']} · {f['url']} · descargado el {f['fecha_descarga']}" if f else ""


def indices(desde: str | None = None, hasta: str | None = None) -> dict:
    """Serie, coeficiente entre dos meses y prueba de la norma (inflación de 3 años) con la cita oficial."""
    from cierre import indices as I
    sincronizar_indices()
    s, fuente = I.indice()
    hasta = hasta or s.index[-1]
    desde = desde or f"{int(hasta[:4]) - 1}-{hasta[5:]}"
    ult = s.loc[: hasta].tail(61)
    serie = [{"mes": m, "indice": round(float(v), 4), "var_mensual": (round(float(v / p - 1), 6) if p else None)}
             for (m, v), p in zip(ult.items(), [None] + list(ult.values[:-1]))]
    return {"desde": desde, "hasta": hasta, "indice_desde": float(s.get(desde, float("nan"))), "indice_hasta": float(s.get(hasta, float("nan"))),
            "coeficiente": float(s[hasta] / s[desde]) if desde in s.index and hasta in s.index else None,
            "ultimo_publicado": s.index[-1], "contexto": I.contexto(hasta), "serie": serie, "fuente": fuente,
            "cita": cita_indices(), "formula": "coeficiente = índice del mes de cierre ÷ índice del mes de origen"}


# ------------------------------------------------------------------ normativa
def temas() -> list[dict]:
    return [{"clave": k, "titulo": t, "consulta": q} for k, (t, q) in TEMAS.items()]


def buscar(consulta: str, dominio: str | None = "contable", jurisdiccion: str | None = None, k: int = 6) -> dict:
    S = _S()
    if S is None:
        return {"disponible": False, "resultados": [], "aviso": "El RAG de legislación no está instalado en este servidor"}
    if dominio not in DOMINIOS_CIERRE:
        dominio = None
    r = S.buscar(consulta, dominio, jurisdiccion, None, k=max(1, min(int(k), 12)))
    r["disponible"] = True
    return r


def tema(clave: str, k: int = 5) -> dict:
    t = TEMAS.get(clave)
    if not t:
        return {"error": f"Tema desconocido: {clave}"}
    dom = "societario" if clave in ("reserva_legal", "asamblea", "Reserva legal", "Reserva voluntaria") else "contable"
    jur = "CABA" if clave == "legalizacion" else None
    r = buscar(t[1], dom, jur, k)
    r["tema"] = {"clave": clave, "titulo": t[0], "consulta": t[1]}
    return r


def leer(id_: str, articulo: str | None = None) -> dict:
    S = _S()
    if S is None:
        return {"disponible": False}
    return S.leer_norma(id_, articulo or None)


def rutas():
    from starlette.concurrency import run_in_threadpool
    from starlette.routing import Route

    def q(r, k, d=None):
        v = r.query_params.get(k)
        return v if v not in (None, "", "null") else d

    async def h_temas(r):
        return N.ok({"disponible": disponible(), "temas": temas()})

    async def h_buscar(r):
        try:
            return N.ok(await run_in_threadpool(lambda: buscar(q(r, "q", ""), q(r, "dominio", "contable"), q(r, "jurisdiccion"), int(q(r, "k", 6)))))
        except Exception as e:
            return N.err(e)

    async def h_tema(r):
        try:
            return N.ok(await run_in_threadpool(lambda: tema(q(r, "clave", ""), int(q(r, "k", 5)))))
        except Exception as e:
            return N.err(e)

    async def h_leer(r):
        try:
            return N.ok(await run_in_threadpool(lambda: leer(q(r, "id", ""), q(r, "articulo"))))
        except Exception as e:
            return N.err(e)

    async def h_indices(r):
        try:
            return N.ok(await run_in_threadpool(lambda: indices(q(r, "desde"), q(r, "hasta"))))
        except Exception as e:
            return N.err(e)

    async def h_sync(r):
        try:
            return N.ok(await run_in_threadpool(lambda: sincronizar_indices(True)))
        except Exception as e:
            return N.err(e)

    return [Route("/api/cierre/normativa/temas", h_temas), Route("/api/cierre/normativa/buscar", h_buscar),
            Route("/api/cierre/normativa/tema", h_tema), Route("/api/cierre/normativa/leer", h_leer),
            Route("/api/cierre/indices", h_indices), Route("/api/cierre/indices/sincronizar", h_sync, methods=["POST"])]
