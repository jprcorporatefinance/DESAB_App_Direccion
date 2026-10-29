r"""Monotributistas recurrentes: personas que trabajan para DESAB como empleados pero facturan como monotributistas
(relación de dependencia encubierta) y su costo laboral «real».

Dos fuentes, en este orden
--------------------------
1. POR PROVEEDOR (la buena): una foto del ERP con lo imputado a cuentas de honorarios y comisiones por proveedor y por mes,
   los datos del proveedor (CUIT, condición frente al IVA si el ERP la tiene) y la numeración de sus facturas a DESAB.
   Se saca con la VPN arriba (sólo lectura, con reintentos) y queda en DESAB_DIR_TRABAJO/organizacion/monotributo_proveedores.pkl:

     cd C:\Users\j_p_r\jpr\DESAB_plataforma
     python -m organizacion.monotributo extraer            # últimos 24 meses
     python -m organizacion.monotributo extraer --meses 36

   También desde la pantalla (Organización → Organigrama en esquema → «Detectar por proveedor en el ERP»).
2. POR CUENTA CONTABLE (respaldo, ESTIMACIÓN): mientras no hay foto, la recurrencia se mide sobre cada cuenta de honorarios
   («HONORARIOS COMERCIALES <plaza>», «HONORARIOS PAGADOS CD …», «HONORARIOS MAESTRANZA», …) con la contabilidad mensual que
   ya extrajo el cierre (DESAB_DIR_TRABAJO/cierre/raw/mov_AAAA.pkl). Una cuenta puede tener a más de una persona: la cantidad se
   estima con la mediana de renglones por mes. Queda marcado como estimación en la pantalla y en la API.

Criterios (todos editables en la pantalla y guardados con quién y cuándo)
-------------------------------------------------------------------------
recurrente      factura en al menos «meses_min» de los últimos «meses_ventana» meses cerrados
estable         coeficiente de variación ROBUSTO del importe mensual (1,4826 × desvío absoluto mediano ÷ mediana) ≤ «cv_max»
                (robusto para que un premio de fin de campaña o una reversión de provisión no lo saque de la lista)
importe         por persona y mes entre «min_usd_mes» y «max_usd_mes» (debajo es un abono; arriba, un estudio o una empresa)
monotributo     (sólo por proveedor) condición de IVA del ERP o facturas letra C
persona física  (sólo por proveedor) CUIT 20/23/24/27
correlativas    (sólo por proveedor) (último N.º − primer N.º + 1) ÷ facturas a DESAB ≤ «correlativas_max»: DESAB es su único cliente
una plaza       (sólo por proveedor) todo imputado a un único centro de costo
excluido        palabras de la cuenta o del proveedor que indican un servicio genuino (estudio contable, legales, cámara, …)

Clase automática: «encubierto» (recurrente, estable, importe de sueldo y —por proveedor— monotributo, persona física y
correlativas o una plaza); «servicio» (recurrente que no cumple lo anterior o excluido); «eventual» (no recurrente).
RRHH o la Dirección reclasifican cada caso a mano (tabla mono_clase, con usuario y fecha, y N.historial).

Costo como empleado: lo facturado se toma como remuneración bruta (× «bruto_sobre_facturado») y se le aplican las contribuciones
del centro (la tasa real de la contabilidad del mes; si no hay, la de remuneraciones), ART, SAC y plus vacacional con los
parámetros de remuneraciones.py. La contingencia cuantifica sólo lo que tiene base de cálculo (SAC y vacaciones no pagados,
aportes y contribuciones no ingresados, indemnización por antigüedad si la relación terminara hoy); las multas y agravamientos
quedan como riesgo a cuantificar por el abogado laboralista.
"""
from __future__ import annotations

import datetime as dt
import json
import pickle
import re
import statistics
import sys
import threading
import time

import pandas as pd

import nucleo as N

from . import catalogo as K
from . import remuneraciones as R

RAW_CIERRE = N.TRABAJO / "cierre" / "raw"
DIR_FOTO = N.TRABAJO / "organizacion"
FOTO = DIR_FOTO / "monotributo_proveedores.pkl"

# cuentas candidatas: honorarios y comisiones a personas (no bancarias). Los honorarios de directores ya están en remuneraciones.
PATRON_CUENTA = r"HONORAR|COMISIONES PAGADAS|AGENCIA POR COMISION|LOCACION DE SERV|LOCACION SERV"
NUNCA = r"DIRECTORES"

UMBRALES = {
    "meses_ventana": (12, "Meses que se miran (los últimos cerrados)", "meses"),
    "meses_min": (9, "Meses con facturación para considerarlo recurrente", "meses"),
    "meses_min_nuevo": (3, "Si empezó dentro de la ventana: mínimo de meses facturados", "meses"),
    "proporcion_nuevo": (0.75, "Si empezó dentro de la ventana: proporción de meses facturados desde su primera factura", "x"),
    "cv_max": (0.5, "Variación máxima del importe mensual (coeficiente de variación robusto)", "x"),
    "min_usd_mes": (300, "Importe mínimo por persona y mes para que pueda ser un sueldo (USD)", "USD"),
    "max_usd_mes": (8000, "Importe máximo por persona y mes; por encima parece un estudio o una empresa (USD)", "USD"),
    "correlativas_max": (1.5, "Facturas correlativas: (último N.º − primer N.º + 1) ÷ facturas a DESAB (cerca de 1 = DESAB es su único cliente)", "x"),
    "bruto_sobre_facturado": (1.0, "Remuneración bruta equivalente ÷ lo facturado", "x"),
    "meses_dif_laborales": (24, "Meses hacia atrás para SAC y vacaciones no pagados (prescripción del art. 256 LCT)", "meses"),
    "meses_seg_social": (120, "Meses hacia atrás para aportes y contribuciones no ingresados (prescripción de la seguridad social)", "meses"),
    "excluir": ("LEGALES|CONTABLES CORPORATIVO|CAMARA|AUDITOR|DESARROLLOS|ESCRIBAN",
                "Palabras de la cuenta o del proveedor que indican un servicio genuino (separadas por |)", "texto"),
}

CLASES = {"encubierto": "Recurrente · empleado encubierto", "servicio": "Recurrente · servicio genuino", "eventual": "Eventual"}

MULTAS = [
    "Diferencias salariales por convenio (la categoría que le correspondería puede pagar más que lo facturado).",
    "Indemnización por antigüedad, preaviso e integración (art. 245, 232 y 233 LCT): estimada abajo si la relación terminara hoy sin causa.",
    "Multas de la Ley 24.013 (arts. 8, 9, 10 y 15) y de la Ley 25.323 (arts. 1 y 2): la Ley 27.742 (2024) las derogó; el abogado "
    "debe ver si alcanzan relaciones o hechos anteriores a su vigencia.",
    "Multa del art. 80 LCT por no entregar los certificados de trabajo y de aportes.",
    "Determinación de deuda de ARCA por aportes y contribuciones, con intereses resarcitorios y multas de la Ley 11.683; "
    "y el riesgo penal tributario y previsional (Ley 27.430) si se superan sus montos.",
    "Presunción del art. 23 LCT: desde la Ley 27.742 no rige cuando hay facturas por servicios, pero la relación se prueba por los "
    "hechos (horario, subordinación, exclusividad, herramientas y lugar de DESAB, pago fijo mensual).",
    "Reclamos de ART y obra social si hay un accidente o una enfermedad sin cobertura.",
]


def _ahora():
    return dt.datetime.now().isoformat(timespec="seconds")


# ===================================================================================== almacén (umbrales y reclasificaciones)
def _con():
    c = N.sqlite("organizacion")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS mono_params(clave TEXT PRIMARY KEY, valor TEXT, usuario TEXT, fecha TEXT);
    CREATE TABLE IF NOT EXISTS mono_clase(clave TEXT PRIMARY KEY, clase TEXT, nota TEXT, reporta_a TEXT, usuario TEXT, fecha TEXT);
    """)
    return c


def umbrales() -> dict:
    with _con() as c:
        ov = {k: (json.loads(v), u, f) for k, v, u, f in c.execute("SELECT * FROM mono_params")}
    return {k: {"v": ov[k][0] if k in ov else v[0], "txt": v[1], "u": v[2], "editado": k in ov,
                "usuario": ov[k][1] if k in ov else None, "fecha": ov[k][2] if k in ov else None} for k, v in UMBRALES.items()}


def guardar_umbrales(b: dict, quien: str) -> dict:
    with _con() as c:
        for k, v in (b.get("umbrales") or {}).items():
            if k not in UMBRALES:
                continue
            if v in (None, ""):
                c.execute("DELETE FROM mono_params WHERE clave=?", (k,))
                continue
            if UMBRALES[k][2] == "texto":
                v = str(v)[:500]
                try:
                    re.compile(v)                   # que sea un patrón válido
                except re.error as e:
                    raise ValueError(f"Patrón de palabras inválido: {e}") from e
            else:
                v = float(str(v).replace(",", "."))
            c.execute("INSERT OR REPLACE INTO mono_params VALUES(?,?,?,?)", (k, json.dumps(v), quien, _ahora()))
    N.historial(quien, "remuneraciones", "monotributistas · umbrales", json.dumps(b.get("umbrales"), ensure_ascii=False)[:1500])
    return umbrales()


def reclasificaciones() -> dict:
    with _con() as c:
        return {r[0]: {"clase": r[1], "nota": r[2], "reporta_a": r[3], "usuario": r[4], "fecha": r[5]} for r in c.execute("SELECT * FROM mono_clase")}


def reclasificar(b: dict, quien: str) -> dict:
    clave = (b.get("clave") or "").strip()
    if not re.match(r"^(cta|prov):[\w.\-]+$", clave):
        raise ValueError("Caso inválido.")
    clase = b.get("clase") or None
    if clase and clase not in CLASES:
        raise ValueError("Clase inválida.")
    with _con() as c:
        if not clase and not b.get("reporta_a"):
            c.execute("DELETE FROM mono_clase WHERE clave=?", (clave,))
            N.historial(quien, "remuneraciones", "monotributistas · vuelve a la clase automática", "", clave)
            return {"clave": clave, "clase": None}
        nota = (b.get("nota") or "").strip()
        if clase and not nota:
            raise ValueError("Escribí el fundamento de la reclasificación (queda registrado).")
        c.execute("INSERT OR REPLACE INTO mono_clase VALUES(?,?,?,?,?,?)", (clave, clase, nota[:1000], b.get("reporta_a") or None, quien, _ahora()))
    N.historial(quien, "remuneraciones", f"monotributistas · reclasificación → {clase or 'automática'}",
                json.dumps({"nota": nota, "reporta_a": b.get("reporta_a")}, ensure_ascii=False)[:1500], clave)
    return {"clave": clave, "clase": clase}


# ===================================================================================== estadística
def cv_robusto(xs: list[float]) -> float | None:
    xs = [x for x in xs if x is not None]
    if len(xs) < 2:
        return None
    med = statistics.median(xs)
    if med <= 0:
        return None
    mad = statistics.median([abs(x - med) for x in xs])
    return 1.4826 * mad / med


def _meses(fin: str, n: int) -> list[str]:
    a, m = int(fin[:4]), int(fin[5:7])
    out = []
    for _ in range(n):
        out.append(f"{a}-{m:02d}")
        m -= 1
        if m == 0:
            a, m = a - 1, 12
    return out[::-1]


def _mes_anterior(ym: str) -> str:
    return _meses(ym, 2)[0]


def _inicio_relacion(activos: set, fin: str, hueco_max: int = 3, tope: int = 240) -> tuple[str | None, int]:
    """Primer mes de la racha de actividad que llega hasta «fin», tolerando huecos de hasta «hueco_max» meses."""
    serie = _meses(fin, tope)[::-1]
    inicio, hueco, n = None, 0, 0
    for ym in serie:
        if ym in activos:
            inicio, hueco = ym, 0
            n = serie.index(ym) + 1
        else:
            hueco += 1
            if hueco > hueco_max and inicio:
                break
            if hueco > hueco_max + 12 and not inicio:
                break
    return inicio, n


# ===================================================================================== respaldo: por cuenta contable (pkl del cierre)
_CACHE: dict = {}


def _mov_cuentas() -> tuple[pd.DataFrame, dict]:
    fs = sorted(RAW_CIERRE.glob("mov_*.pkl"))
    if not fs or not (RAW_CIERRE / "plan.pkl").exists():
        raise FileNotFoundError("No está la contabilidad mensual del cierre (python -m cierre.extraer).")
    clave = tuple((f.name, f.stat().st_mtime) for f in fs)
    if _CACHE.get("clave") == clave:
        return _CACHE["mov"], _CACHE["des"]
    plan = pd.read_pickle(RAW_CIERRE / "plan.pkl")
    des = dict(zip(plan.CodCuenta.astype(str).str.strip(), plan.Descripcion.astype(str).str.strip()))
    cand = {c for c, d in des.items() if c.startswith("5") and re.search(PATRON_CUENTA, K.norm(d).upper()) and not re.search(NUNCA, K.norm(d).upper())}
    partes = []
    for f in fs:
        d = pd.read_pickle(f)
        d = d[(d.clase == "NORMAL") & d.st.isin([2, 4]) & d.cta.isin(cand)]
        if len(d):
            partes.append(d.groupby(["cta", "ym"], as_index=False).agg(ars=("ars", "sum"), usd=("usd", "sum"), n=("n", "sum")))
    mov = pd.concat(partes, ignore_index=True).groupby(["cta", "ym"], as_index=False).sum() if partes else pd.DataFrame(columns=["cta", "ym", "ars", "usd", "n"])
    _CACHE.update(clave=clave, mov=mov, des=des)
    return mov, des


def _fin_ventana(yms) -> str:
    hoy = dt.date.today().strftime("%Y-%m")
    cerrado = _mes_anterior(hoy)
    mx = max(yms) if len(yms) else cerrado
    return min(cerrado, mx)


def casos_por_cuenta(U: dict) -> dict:
    mov, des = _mov_cuentas()
    fin = _fin_ventana(mov.ym.unique())
    vent = _meses(fin, int(U["meses_ventana"]))
    excl = re.compile(U["excluir"], re.I) if U["excluir"] else None
    out = []
    for cta, x in mov.groupby("cta"):
        s = x.set_index("ym")
        usd = [float(s.usd.get(m, 0.0)) for m in vent]
        if sum(usd) <= 0:
            continue
        nren = [float(s.n.get(m, 0.0)) for m in vent]
        act = [i for i, v in enumerate(usd) if v > 50]
        if not act:
            continue
        med = statistics.median([usd[i] for i in act])
        personas = max(1, int(round(statistics.median([nren[i] for i in act]))))
        activos_hist = set(x.loc[x.usd > 50, "ym"])
        inicio, meses_rel = _inicio_relacion(activos_hist, fin)
        primer = min(activos_hist) if activos_hist else None
        d = des.get(cta, cta)
        out.append({"clave": f"cta:{cta}", "origen": "cuenta", "cuenta": cta, "cuenta_nombre": d, "nombre": d, "cuit": None,
                    "centro": R.centro_de_cuenta(cta, d), "meses_activos": len(act), "serie_usd": usd, "meses": vent,
                    "mediana_usd": med, "cv": cv_robusto([usd[i] for i in act]), "personas_est": personas, "por_persona_usd": med / personas,
                    "total_ventana_usd": sum(usd), "total_ventana_ars": float(sum(s.ars.get(m, 0.0) for m in vent)),
                    "inicio": inicio, "meses_relacion": meses_rel, "primer_mes": primer, "meses_desde": sum(1 for m in vent if not primer or m >= primer),
                    "campanas": None, "excluido": bool(excl and excl.search(K.norm(d).upper())),
                    "monotributo": None, "persona_fisica": None, "correlativas": None, "una_plaza": None, "plazas": 1})
    return {"fin": fin, "meses": vent, "casos": out}


# ===================================================================================== la buena: por proveedor (foto del ERP)
SQL_MOV_PROV = r"""SELECT COALESCE(NULLIF(i.IdProveedor,0), a.IdProveedor) idprov, p.CodCuenta cta, TRIM(p.Descripcion) des,
  DATE_FORMAT(i.Fecha,'%Y-%m') ym, SUM(i.Debe-i.Haber) ars, SUM(i.ImporteM2DB-i.ImporteM2CR) usd, COUNT(*) n,
  COUNT(DISTINCT COALESCE(NULLIF(i.NroCbte,0), a.NroCbte)) cbtes
FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento JOIN plan_cuentas p ON p.IdCuenta=i.IdCuenta
LEFT JOIN ejercicios e ON e.IdEjercicio=a.IdEjercicio AND e.NroResultado=a.NroAsiento
WHERE p.CodCuenta LIKE '5%%' AND UPPER(p.Descripcion) REGEXP '{patron}' AND UPPER(p.Descripcion) NOT REGEXP '{nunca}'
  AND a.IdStatus IN (2,4) AND a.Tipo<>'0' AND e.IdEjercicio IS NULL AND i.Fecha>='{desde}' AND i.Fecha<'{hasta}'
GROUP BY 1,2,3,4"""

SQL_CBTES = r"""SELECT IdProveedor idprov, DATE_FORMAT(Fecha,'%Y-%m') ym, TipoCbte tipo, Letra_Cbte letra, GrupoCbte pv, NroCbte nro
FROM compras WHERE IdStatus<>0 AND Fecha>='{desde}' AND Fecha<'{hasta}' AND IdProveedor IN ({ids})"""

_COL = re.compile(r"^[A-Za-z0-9_]+$")
ESTADO_EXTRACCION = {"corriendo": False, "log": [], "inicio": None, "fin": None, "error": None}


def _df(sql: str) -> pd.DataFrame:
    import db
    con = db.conectar()
    try:
        with con.cursor() as cur:
            cur.execute("SET SESSION TRANSACTION READ ONLY")
            cur.execute("START TRANSACTION READ ONLY")
            cur.execute(sql)
            cols = [d[0] for d in cur.description]
            filas = cur.fetchall()
        con.rollback()
    finally:
        con.close()
    return pd.DataFrame(filas, columns=cols)


def _reintentos(fn, intentos=60, espera=20, log=print):
    for k in range(1, intentos + 1):
        try:
            return fn()
        except Exception as e:  # la VPN se corta: esperar y volver a probar
            if k == intentos:
                raise RuntimeError(f"No se pudo leer el ERP después de {intentos} intentos ({type(e).__name__}: {str(e)[:160]})") from e
            log(f"  intento {k}/{intentos} falló ({type(e).__name__}: {str(e)[:90]}); reintento en {espera} s")
            time.sleep(espera)


def extraer(meses: int = 24, intentos: int = 60, espera: int = 20, log=print) -> dict:
    """Foto por proveedor desde el ERP (sólo lectura). Explora el esquema de proveedores y compras antes de leer."""
    t0 = time.time()
    hoy = dt.date.today()
    hasta = hoy.replace(day=1).isoformat()
    desde = _meses(_mes_anterior(hoy.strftime("%Y-%m")), meses)[0] + "-01"
    log(f"Monotributistas: esquema de proveedores y compras… ({desde} a {hasta})")
    cprov = _reintentos(lambda: _df("SHOW COLUMNS FROM proveedores"), intentos, espera, log)
    ccomp = _reintentos(lambda: _df("SHOW COLUMNS FROM compras"), intentos, espera, log)
    tablas_iva = _reintentos(lambda: _df("SHOW TABLES LIKE '%iva%'"), intentos, espera, log)
    cols_prov = [str(c) for c in cprov.iloc[:, 0]]
    cols_iva = [c for c in cols_prov if re.search(r"iva|monotrib|categ|condic|resp", c, re.I) and _COL.match(c)]
    log(f"  columnas de proveedores que hablan del IVA: {', '.join(cols_iva) or 'ninguna'}")
    log("Monotributistas: lo imputado a honorarios y comisiones por proveedor y mes…")
    mov = _reintentos(lambda: _df(SQL_MOV_PROV.replace("%%", "%").format(patron=PATRON_CUENTA, nunca=NUNCA, desde=desde, hasta=hasta)), intentos, espera, log)
    for c in ("ars", "usd"):
        mov[c] = mov[c].astype(float)
    mov["cta"] = mov.cta.astype(str).str.strip()
    ids = sorted({int(x) for x in mov.idprov.dropna() if int(x) > 0})
    log(f"  {len(mov):,} renglones de {len(ids)} proveedores")
    prov, cbtes = pd.DataFrame(), pd.DataFrame()
    if ids:
        sel = ", ".join(["IdProveedor idprov", "TRIM(Descripcion) nombre"] + (["Nro_CUIT cuit"] if "Nro_CUIT" in cols_prov else []) + [f"{c} `iva_{c}`" for c in cols_iva])
        prov = pd.concat([_reintentos(lambda l=ids[i:i + 800]: _df(f"SELECT {sel} FROM proveedores WHERE IdProveedor IN ({','.join(map(str, l))})"), intentos, espera, log)
                          for i in range(0, len(ids), 800)], ignore_index=True)
        log("Monotributistas: numeración de las facturas de esos proveedores…")
        cbtes = pd.concat([_reintentos(lambda l=ids[i:i + 800]: _df(SQL_CBTES.format(desde=desde, hasta=hasta, ids=",".join(map(str, l)))), intentos, espera, log)
                           for i in range(0, len(ids), 800)], ignore_index=True)
    iva = {}
    for t in [str(x) for x in tablas_iva.iloc[:, 0]] if len(tablas_iva) else []:
        if _COL.match(t) and re.match(r"^(tipos?_iva|condicion(es)?_iva)$", t, re.I):     # sólo la tabla de condiciones (chica)
            try:
                iva[t] = _reintentos(lambda t=t: _df(f"SELECT * FROM `{t}` LIMIT 200"), 3, 5, log)
            except Exception as e:
                log(f"  no se pudo leer {t}: {e}")
    foto = {"generado": _ahora(), "desde": desde, "hasta": hasta, "columnas_proveedores": cols_prov, "columnas_iva": cols_iva,
            "columnas_compras": [str(c) for c in ccomp.iloc[:, 0]], "mov": mov, "prov": prov, "cbtes": cbtes, "tablas_iva": iva}
    DIR_FOTO.mkdir(parents=True, exist_ok=True)
    tmp = FOTO.with_suffix(".tmp")
    with open(tmp, "wb") as fh:
        pickle.dump(foto, fh)
    tmp.replace(FOTO)
    log(f"Monotributistas: foto lista en {time.time() - t0:.0f} s → {FOTO}")
    return {"generado": foto["generado"], "proveedores": len(ids), "renglones": len(mov)}


def extraer_en_segundo_plano(quien: str, meses: int = 24) -> dict:
    if ESTADO_EXTRACCION["corriendo"]:
        return estado_extraccion()
    ESTADO_EXTRACCION.update(corriendo=True, log=[], inicio=_ahora(), fin=None, error=None)

    def log(t):
        ESTADO_EXTRACCION["log"] = (ESTADO_EXTRACCION["log"] + [f"{dt.datetime.now():%H:%M:%S} {t}"])[-40:]

    def correr():
        try:
            r = extraer(meses=meses, intentos=4, espera=15, log=log)
            N.historial(quien, "remuneraciones", "monotributistas · foto por proveedor del ERP", json.dumps(r))
        except Exception as e:
            ESTADO_EXTRACCION["error"] = f"{type(e).__name__}: {e}"
            log(ESTADO_EXTRACCION["error"])
        finally:
            ESTADO_EXTRACCION.update(corriendo=False, fin=_ahora())
    threading.Thread(target=correr, daemon=True).start()
    return estado_extraccion()


def estado_extraccion() -> dict:
    return {k: ESTADO_EXTRACCION[k] for k in ("corriendo", "log", "inicio", "fin", "error")}


def _foto() -> dict | None:
    if not FOTO.exists():
        return None
    k = FOTO.stat().st_mtime
    if _CACHE.get("foto_k") != k:
        with open(FOTO, "rb") as fh:
            _CACHE.update(foto=pickle.load(fh), foto_k=k)
    return _CACHE["foto"]


def _tipos_iva(foto: dict) -> dict:
    """IdTipoIva → descripción (tabla tipos_iva del ERP: 12 = Responsable Monotributo, 4 = Exento, 1 = Inscripto…)."""
    for k, t in (foto.get("tablas_iva") or {}).items():
        if re.match(r"^tipos?_iva$", k, re.I) and "IdTipoIva" in t.columns:
            return {int(r["IdTipoIva"]): str(r.get("Descripcion") or r.get("TipoIva") or "").strip() for r in t.to_dict("records")}
    return {}


def _condicion_iva(fila: dict, tipos: dict) -> str | None:
    try:
        return tipos.get(int(fila.get("iva_IdTipoIva")))
    except (TypeError, ValueError):
        return None


def _es_monotributo(cond: str | None, letras: list[str]) -> bool | None:
    if cond:
        return "MONOTRIB" in cond.upper()
    if letras:
        return sum(1 for x in letras if (x or "").strip().upper() == "C") >= 0.8 * len(letras)
    return None


def _cuit(x) -> str:
    try:
        return str(int(float(x))) if x not in (None, "") and float(x) > 0 else ""
    except (TypeError, ValueError):
        return re.sub(r"\D", "", str(x or ""))


def casos_por_proveedor(U: dict, foto: dict) -> dict:
    mov = foto["mov"]
    fin = _fin_ventana(mov.ym.unique())
    vent = _meses(fin, int(U["meses_ventana"]))
    excl = re.compile(U["excluir"], re.I) if U["excluir"] else None
    prov = {int(r["idprov"]): r for r in foto["prov"].to_dict("records")} if len(foto["prov"]) else {}
    cb = foto["cbtes"]
    if len(cb):                                           # sólo facturas (no notas, ajustes ni comprobantes internos X)
        cb = cb[cb.tipo.astype(str).str.strip().str.upper().str.startswith("F") & cb.letra.astype(str).str.strip().str.upper().isin(["A", "B", "C", "M"])]
    tipos = _tipos_iva(foto)
    out = []
    for idp, x in mov[mov.idprov.fillna(0).astype(int) > 0].groupby(mov.idprov.astype(int)):
        s = x.groupby("ym").agg(usd=("usd", "sum"), ars=("ars", "sum"))
        usd = [float(s.usd.get(m, 0.0)) for m in vent]
        act = [i for i, v in enumerate(usd) if v > 50]
        if not act or sum(usd) <= 0:
            continue
        por_cta = x.groupby(["cta", "des"]).usd.sum().sort_values(ascending=False)
        cta, des = por_cta.index[0]
        centros = {R.centro_de_cuenta(c, d) for (c, d), v in por_cta.items() if v > 0}
        p = prov.get(int(idp), {})
        nombre = str(p.get("nombre") or f"Proveedor {idp}")
        cuit = _cuit(p.get("cuit"))
        cond = _condicion_iva(p, tipos)
        c = cb[cb.idprov.astype(int) == int(idp)] if len(cb) else cb
        letras = [str(v) for v in c.letra] if len(c) else []
        corr = None
        if len(c) >= 3:
            g = c[c.nro.astype(float) > 0].groupby("pv").nro.agg(["min", "max", "count"])
            g = g[g["count"] >= 3]
            if len(g):
                top = g.sort_values("count").iloc[-1]
                corr = (float(top["max"]) - float(top["min"]) + 1) / float(top["count"])
        med = statistics.median([usd[i] for i in act])
        out.append({"clave": f"prov:{int(idp)}", "origen": "proveedor", "idprov": int(idp), "nombre": nombre, "cuit": cuit or None,
                    "cuenta": cta, "cuenta_nombre": des, "centro": R.centro_de_cuenta(cta, des), "plazas": len(centros),
                    "meses_activos": len(act), "serie_usd": usd, "meses": vent, "mediana_usd": med, "cv": cv_robusto([usd[i] for i in act]),
                    "personas_est": 1, "por_persona_usd": med, "total_ventana_usd": sum(usd),
                    "total_ventana_ars": float(sum(s.ars.get(m, 0.0) for m in vent)),
                    "inicio": None, "meses_relacion": None,
                    "excluido": bool(excl and (excl.search(K.norm(des).upper()) or excl.search(K.norm(nombre).upper()))),
                    "monotributo": _es_monotributo(cond, letras), "condicion_iva": cond,
                    "persona_fisica": (cuit[:2] in ("20", "23", "24", "27")) if len(cuit) == 11 else None,
                    "correlativas": corr, "una_plaza": len(centros) == 1, "letras": sorted(set(letras))})
        act_hist = set(s.index[s.usd > 50])
        inicio, n = _inicio_relacion(act_hist, fin)
        primer = min(act_hist) if act_hist else None
        mitad = _meses(fin, 24)
        out[-1].update(inicio=inicio, meses_relacion=n, primer_mes=primer, meses_desde=sum(1 for m in vent if not primer or m >= primer),
                       campanas=int(any(m in act_hist for m in mitad[:12])) + int(any(m in act_hist for m in mitad[12:])))
    return {"fin": fin, "meses": vent, "casos": out}


# ===================================================================================== clasificación, costo como empleado y contingencia
def clasificar(c: dict, U: dict) -> tuple[str, list[dict], str | None]:
    """Clase automática, criterios con su resultado y, si no es «encubierto» pero hay indicios, por qué revisarlo a mano."""
    nuevo = bool(c.get("primer_mes") and c["meses"] and c["primer_mes"] >= c["meses"][0])
    rec = c["meses_activos"] >= U["meses_min"] or (nuevo and c["meses_activos"] >= U["meses_min_nuevo"]
                                                   and c["meses_activos"] / max(1, c.get("meses_desde") or 1) >= U["proporcion_nuevo"])
    est = c["cv"] is not None and c["cv"] <= U["cv_max"]
    rango = U["min_usd_mes"] <= c["por_persona_usd"] <= U["max_usd_mes"]
    cvt = "–" if c["cv"] is None else f"{c['cv']:.2f}".replace(".", ",")
    rtxt = (f"{c['meses_activos']} de {c.get('meses_desde')} meses desde su primera factura ({c['primer_mes']})" if nuevo
            else f"{c['meses_activos']} de {int(U['meses_ventana'])} meses (mínimo {int(U['meses_min'])})")
    crit = [{"k": "recurrente", "ok": rec, "txt": rtxt},
            {"k": "estable", "ok": est, "txt": f"variación {cvt} (máximo {str(U['cv_max']).replace('.', ',')})"},
            {"k": "importe de sueldo", "ok": rango, "txt": f"≈ {c['por_persona_usd']:,.0f} USD por persona y mes".replace(",", ".")
                                                            + (f" ({c['personas_est']} personas estimadas)" if c["origen"] == "cuenta" else "")},
            {"k": "no excluido", "ok": not c["excluido"], "txt": "la cuenta o el proveedor parecen un servicio genuino" if c["excluido"] else "no coincide con las palabras de servicio genuino"}]
    extra_ok = True
    if c["origen"] == "proveedor":
        corr_ok = c["correlativas"] is not None and c["correlativas"] <= U["correlativas_max"]
        crit += [{"k": "monotributo", "ok": c["monotributo"], "txt": (c.get("condicion_iva") or "") + (" · facturas " + "/".join(c.get("letras") or []) if c.get("letras") else "") or "sin dato"},
                 {"k": "persona física", "ok": c["persona_fisica"], "txt": f"CUIT {c['cuit'] or 'sin dato'}"},
                 {"k": "facturas correlativas", "ok": corr_ok, "txt": "sin datos suficientes" if c["correlativas"] is None else f"{c['correlativas']:.1f} números por factura a DESAB".replace(".", ",")},
                 {"k": "una sola plaza", "ok": c["una_plaza"], "txt": f"{c['plazas']} centro{'s' if c['plazas'] != 1 else ''} de costo"}]
        extra_ok = c["monotributo"] is not False and c["persona_fisica"] is not False and (corr_ok or c["una_plaza"])
    if not rec:
        clase = "eventual"
    elif c["excluido"] or not (est and rango and extra_ok):
        clase = "servicio"
    else:
        clase = "encubierto"
    revisar = None
    if clase != "encubierto" and not c["excluido"]:
        if rec and [est, rango, extra_ok].count(False) == 1:
            revisar = "Cumple todos los criterios menos uno."
        if c["origen"] == "proveedor" and c["persona_fisica"] and c["monotributo"] is False and rec and est and rango and c["una_plaza"]:
            revisar = "Persona física inscripta en IVA con un pago mensual estable en una sola plaza: también puede ser una relación encubierta."
        if c["origen"] == "proveedor" and c["persona_fisica"] and c["monotributo"] and not rec and (c.get("campanas") or 0) >= 2:
            revisar = "Monotributista que cobra por campaña en los dos últimos años (comisión de fin de campaña)."
    return clase, crit, revisar


def evaluar(U: dict, P: dict, tasas: dict, tc: float, mes: str, fal_P: dict | None) -> dict:
    """Casos con su clase (automática o reclasificada), el costo como empleado y la contingencia. Montos en pesos del mes."""
    foto = _foto()
    aviso = None
    if foto is not None:
        base = casos_por_proveedor(U, foto)
        fuente = {"tipo": "proveedor", "txt": f"Por proveedor: foto del ERP del {foto['generado'][:16].replace('T', ' ')} ({foto['desde']} a {foto['hasta']})",
                  "estimacion": False, "columnas_iva": foto.get("columnas_iva")}
    else:
        base = casos_por_cuenta(U)
        fuente = {"tipo": "cuenta", "estimacion": True,
                  "txt": "ESTIMACIÓN por cuenta contable: recurrencia de cada cuenta de honorarios y comisiones en la contabilidad mensual del cierre. "
                         "Falta la detección por proveedor (CUIT, condición frente al IVA, numeración de facturas): correrla cuando vuelva la VPN."}
        aviso = fuente["txt"]
    man = reclasificaciones()
    from . import fal as F
    hoy_fin = F.fin_de_mes(dt.date.today())
    out = []
    for c in base["casos"]:
        auto, crit, revisar = clasificar(c, U)
        m = man.get(c["clave"]) or {}
        clase = m.get("clase") or auto
        bruto_mes = c["mediana_usd"] * (tc or 0) * float(U["bruto_sobre_facturado"])   # USD de la mediana a pesos del mes
        fact_mes = c["mediana_usd"] * (tc or 0)
        tasa = tasas.get(c["centro"]) or P["contrib_defecto"]
        e = R.de_bruto_a_neto(bruto_mes, 0.0, "Comercio CCT 130/75", tasa, P)
        emp_anual = (e["bruto"] + e["contribuciones"]) * 13 + e["prov_vac"] * 12
        x = {**{k: v for k, v in c.items() if k not in ("serie_usd",)}, "serie_usd": c["serie_usd"], "clase_auto": auto, "clase": clase,
             "manual": m or None, "criterios": crit, "revisar": revisar if not m.get("clase") else None, "tasa_contrib": tasa,
             "facturado_mes": fact_mes, "facturado_anual": fact_mes * 12, "costo_empleado_mes": e["costo_mes"], "costo_empleado_anual": emp_anual,
             "contribuciones_mes": e["contribuciones"], "aportes_mes": e["aportes"], "bruto_mes": e["bruto"],
             "diferencia_mes": e["costo_mes"] - fact_mes, "diferencia_anual": emp_anual - fact_mes * 12, "reporta_a": m.get("reporta_a")}
        if clase == "encubierto":
            mr = c.get("meses_relacion") or 0
            dl = min(mr, int(U["meses_dif_laborales"]))
            ss = min(mr, int(U["meses_seg_social"]))
            per = c["personas_est"] or 1
            ind = None
            if fal_P and c.get("inicio"):
                try:
                    alta = dt.date(int(c["inicio"][:4]), int(c["inicio"][5:7]), 1)
                    i = F.indemnizacion(bruto_mes / per, alta, hoy_fin, fal_P, "Comercio CCT 130/75", base_mes=mes)
                    ind = i["fal_cubre"] * per
                except Exception:
                    ind = None
            x["contingencia"] = {"meses_relacion": mr, "inicio": c.get("inicio"),
                                 "sac_vacaciones": (e["bruto"] / 12 + e["prov_vac"]) * dl, "meses_sac_vac": dl,
                                 "contribuciones": e["contribuciones"] * ss, "aportes": e["aportes"] * ss, "meses_seg_social": ss,
                                 "indemnizacion": ind,
                                 "nota": ("Antigüedad aproximada: la de la cuenta contable, no la de cada persona." if c["origen"] == "cuenta"
                                          else "Antigüedad desde la primera factura de la foto (puede ser mayor).")}
            x["contingencia"]["total_cuantificado"] = sum(v for k, v in x["contingencia"].items() if k in ("sac_vacaciones", "contribuciones", "aportes", "indemnizacion") and v)
        out.append(x)
    out.sort(key=lambda z: (["encubierto", "servicio", "eventual"].index(z["clase"]), -z["facturado_mes"]))
    enc = [x for x in out if x["clase"] == "encubierto"]
    tot = {"casos": len(out), "encubiertos": len(enc), "personas_encubiertas": sum(x["personas_est"] for x in enc),
           "servicio": sum(1 for x in out if x["clase"] == "servicio"), "eventual": sum(1 for x in out if x["clase"] == "eventual"),
           "revisar": sum(1 for x in out if x.get("revisar")),
           "facturado_mes": sum(x["facturado_mes"] for x in enc), "facturado_anual": sum(x["facturado_anual"] for x in enc),
           "costo_empleado_mes": sum(x["costo_empleado_mes"] for x in enc), "costo_empleado_anual": sum(x["costo_empleado_anual"] for x in enc),
           "diferencia_anual": sum(x["diferencia_anual"] for x in enc),
           "contingencia": {k: sum((x["contingencia"].get(k) or 0) for x in enc) for k in ("sac_vacaciones", "contribuciones", "aportes", "indemnizacion", "total_cuantificado")}}
    return {"fuente": fuente, "aviso": aviso, "fin": base["fin"], "meses": base["meses"], "casos": out, "totales": tot,
            "umbrales": U, "clases": CLASES, "multas": MULTAS}


# ===================================================================================== línea de comandos
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "extraer":
        meses = int(sys.argv[sys.argv.index("--meses") + 1]) if "--meses" in sys.argv else 24
        print(extraer(meses=meses))
    else:
        U = {k: v["v"] for k, v in umbrales().items()}
        r = casos_por_cuenta(U)
        for c in r["casos"]:
            cl, _, rv = clasificar(c, U)
            print(f"{cl:11} {c['cuenta']} {c['cuenta_nombre'][:45]:45} {c['meses_activos']:2}m cv={c['cv'] if c['cv'] is None else round(c['cv'], 2)} "
                  f"{c['por_persona_usd']:9,.0f} USD/pers × {c['personas_est']}")
