"""Acceso a la plataforma DESAB: usuarios con nombre y clave propios, perfiles por gerencia y permisos por módulo.

Cómo funciona
-------------
* Cada persona entra con SU usuario y SU clave (pantalla /entrar). La sesión es una cookie HttpOnly que vence a las
  DESAB_SESION_HORAS (12 por defecto) y se renueva mientras se use.
* Cada usuario tiene un PERFIL (Dirección, Administración y Finanzas, Contable, etc.). El perfil dice, módulo por
  módulo, si la persona ve y edita (C), sólo ve (L) o no ve (-). A un usuario se le pueden cambiar módulos puntuales
  sin tocar su perfil.
* El servidor controla cada pedido: un módulo sin permiso no aparece en el menú y su API responde 403. Con permiso
  de lectura, los botones que escriben responden «Tu acceso es de sólo consulta».
* Todo ingreso, salida, alta, baja, cambio de clave y escritura queda en el historial (módulo «acceso»).

Primer usuario
--------------
Con la base de usuarios vacía, al arrancar se crea el administrador definido en DESAB_ADMIN_USUARIO / DESAB_ADMIN_CLAVE
(perfil Dirección, debe cambiar la clave al entrar). También se puede crear por consola:  python admin.py crear ...

En la PC de desarrollo se puede arrancar sin ingreso con DESAB_SIN_LOGIN=1 (nunca en el servidor ni con un enlace público).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import ipaddress
import json
import os
import pathlib
import secrets
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from starlette.routing import Route

import nucleo as N

TITULO = "Usuarios y accesos"
AQUI = pathlib.Path(__file__).resolve().parent
HORAS = float(os.environ.get("DESAB_SESION_HORAS", "12"))
COOKIE = "desab_sesion"


def _sin_login_permitido() -> bool:
    """DESAB_SIN_LOGIN=1 sólo vale en la PC de desarrollo: servidor escuchando en 127.0.0.1 y fuera de un contenedor (entrega 2.0.0).
    En la imagen Docker (DESAB_APP_HOST=0.0.0.0, /.dockerenv) o escuchando en la red se ignora y la plataforma pide usuario y clave."""
    if os.environ.get("DESAB_SIN_LOGIN", "0") != "1":
        return False
    host = os.environ.get("DESAB_APP_HOST", "127.0.0.1").strip().lower()
    contenedor = pathlib.Path("/.dockerenv").exists() or os.environ.get("DESAB_EN_CONTENEDOR") == "1"
    if host not in ("127.0.0.1", "localhost", "::1") or contenedor:
        print("DESAB_SIN_LOGIN=1 ignorado: sólo vale en la PC de desarrollo con DESAB_APP_HOST=127.0.0.1 y fuera de Docker. "
              "Se pide usuario y clave.", flush=True)
        os.environ["DESAB_SIN_LOGIN"] = "0"   # los módulos que leen la variable (agentes, logic_lm) ven lo mismo
        return False
    return True


SIN_LOGIN = _sin_login_permitido()
# en modo sin ingreso, un pedido que llega por un proxy (Tailscale Funnel/Serve, Caddy, túnel) se rechaza: el modo es sólo para esta PC
_CABECERAS_PROXY = ("x-forwarded-for", "forwarded", "x-real-ip", "tailscale-funnel-request", "tailscale-user-login", "cf-connecting-ip")

# ------------------------------------------------------------------ módulos y perfiles
MODULOS = {
    "direccion": "Dirección (resumen y semáforos)",
    "estados": "Estados financieros y Tablero Dirección",
    "presupuesto": "Presupuesto",
    "analisis": "Análisis por entidad",
    "tesoreria": "Tesorería",
    "bancos": "Bancos",
    "granos": "Granos y cobertura",
    "reporting": "Cierre y reporting",
    "explorador": "Explorador de operaciones (asientos y facturas)",
    "rentabilidad": "Rentabilidad: ROIC repetible y no repetible, EVA",
    "valuacion": "Valuación: CFROI (Madden) y APV, con fuentes y usos de fondos",
    "costo": "Costo de ventas por kardex",
    "informes": "Informes: granos (cobertura y rentabilidad) y personal (carga y dotación)",
    "causas": "Causas y soluciones: por qué destruye valor y qué lo corrige",
    "equilibrio": "Equilibrio financiero: liquidez, rentabilidad, solvencia y riesgo con su meta",
    "punto_equilibrio": "Punto de equilibrio económico, financiero y de caja, por mes y por familia de negocio",
    "agentes": "Mellizo digital: agentes por puesto, bandeja de decisiones",
    "clientes": "Clientes: cartera y Pareto, ficha, costos y Nosis",
    "cotizador": "Cotizador y presupuestos (el vendedor ve sólo su cartera)",
    "consultoria": "Consultoría JPR: entregables por etapa y tarea",
    "actualizar": "Botón «Actualizar» desde el ERP",
    "usuarios": "Usuarios y accesos (administración)",
    "organizacion": "Organización: organigrama, mi puesto, manual, autorizaciones y presupuesto integral por responsable",
    "remuneraciones": "Remuneraciones, neto y costo laboral por persona (confidencial)",
    "cierre": "Cierre contable anual (RT 54): puente gestión–contabilidad, estados reexpresados, ajustes y anexos",
    "mercado": "Mercado y entorno: macro, granos, insumos, clima, competencia y mapa de venta y EVA por zona (fuentes públicas)",
    "impuestos": "Impuestos y cierre mensual: Convenio Multilateral, tasas, IVA, asientos propuestos, conciliación y optimizador impositivo",
    "excelencia": "Excelencia y reconversión: casos McKinsey (HBR 1980-1994) aplicados a DESAB con su EVA",
    "centros": "Centros de costo a través de la historia: cada entidad de Clarion con su serie y conclusiones",
    "valor": "Palancas de valor: historia del margen, precio y elasticidades, cobranza real, bonificaciones, proveedores, stock y verificación del plan",
}
MODULOS["pentagono"] = "Tablero de la Dirección: pentágono del valor, cierre del mes, presupuesto, caja, estados RT 54, bienes de uso y organización"
MODULOS["campanas"] = "Ventas por campaña: cosecha contra cosecha, precio, cantidad, productos y clientes nuevos, clima, suelo, granos, macro, Central de Deudores y agente"
MODULOS["comercial"] = "Comercial: ranking y eficiencia de vendedores, clientes nuevos y perdidos por zona (el vendedor ve sólo lo suyo)"
MODULOS["consejo"] = "Consejo CFO: preguntas de la Dirección al consejo de agentes (elige modelo y ve costo y tiempo antes de ejecutar)"
NIVELES = {"C": "Ve y edita", "L": "Sólo ve", "-": "No ve"}

# Perfiles de la matriz de accesos propuesta (12_Accesos_y_Seguridad/accesos_propuesta.json), llevados a los módulos
# de la plataforma. Andrés los aprueba; se pueden cambiar desde la pantalla Usuarios → Perfiles sin tocar el código.
PERFILES_BASE = {
    "DIR": ("Dirección", {}),
    "AYF": ("Administración y Finanzas", {"direccion": "L", "estados": "C", "presupuesto": "C", "analisis": "C", "tesoreria": "C",
                                          "bancos": "C", "granos": "L", "reporting": "C", "explorador": "C", "actualizar": "C", "rentabilidad": "C", "cierre": "C", "valuacion": "L", "costo": "C", "informes": "L", "causas": "L", "equilibrio": "L", "punto_equilibrio": "L", "agentes": "C",
                                          "clientes": "L", "cotizador": "L", "mercado": "C", "impuestos": "C", "valor": "C", "campanas": "C", "excelencia": "L", "centros": "L"}),
    "CON": ("Contable / Impuestos", {"direccion": "L", "estados": "C", "presupuesto": "L", "analisis": "L", "tesoreria": "L",
                                     "bancos": "L", "reporting": "C", "explorador": "C", "actualizar": "C", "cierre": "C", "impuestos": "C", "costo": "C", "centros": "L", "valor": "C", "campanas": "L"}),
    "CYC": ("Créditos y Cobranzas", {"tesoreria": "L", "granos": "L", "clientes": "C", "cotizador": "L", "valor": "C", "campanas": "L"}),
    "GRA": ("Granos", {"tesoreria": "L", "granos": "C", "mercado": "L", "valor": "C", "campanas": "L"}),
    "COM": ("Gerencia comercial", {"clientes": "C", "cotizador": "C", "mercado": "L", "campanas": "C", "valor": "L"}),
    "VEN": ("Vendedor (sólo su cartera)", {"cotizador": "C"}),
    "SIS": ("Sistemas", {"actualizar": "C", "usuarios": "C", "valor": "L"}),
    "AUD": ("Auditor / asesor externo", {"direccion": "L", "estados": "L", "presupuesto": "L", "analisis": "L", "reporting": "L",
                                         "explorador": "L", "cierre": "L", "impuestos": "L"}),
}
# 1.4: perfiles por puesto del organigrama (organizacion/catalogo.py) y «organizacion» en sólo lectura para todos
try:
    from organizacion.catalogo import PERFILES_NUEVOS as _PN
    PERFILES_BASE.update({k: v for k, v in _PN.items() if k not in PERFILES_BASE})
except Exception:  # sin el módulo Organización la plataforma sigue igual
    pass
for _k, (_n, _p) in PERFILES_BASE.items():
    _p.setdefault("organizacion", "L")
# «comercial» (vendedores): quien ve Clientes lo ve con el mismo nivel; el vendedor lo lee filtrado a su cartera
for _k, (_n, _p) in PERFILES_BASE.items():
    _p.setdefault("comercial", "L" if _k == "VEN" else _p.get("clientes", "-"))
PERFILES_BASE = {k: (n, {m: ("C" if k == "DIR" else p.get(m, "-")) for m in MODULOS}) for k, (n, p) in PERFILES_BASE.items()}
# módulos que se agregaron después de la primera instalación: al actualizar, cada perfil base recibe con su valor de fábrica
# los módulos que le falten (lo que la Dirección ya configuró a mano no se toca)
MODULOS_NUEVOS_1_2 = tuple(MODULOS)


def _con():
    c = N.sqlite("acceso")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS usuarios(usuario TEXT PRIMARY KEY, nombre TEXT, correo TEXT, perfil TEXT, permisos TEXT,
        hash TEXT, debe_cambiar INTEGER DEFAULT 1, activo INTEGER DEFAULT 1, vence TEXT, creado TEXT, creado_por TEXT,
        ultimo_ingreso TEXT, nota TEXT);
    CREATE TABLE IF NOT EXISTS sesiones(token TEXT PRIMARY KEY, usuario TEXT, creada TEXT, expira REAL, ip TEXT, agente TEXT);
    CREATE TABLE IF NOT EXISTS perfiles(id TEXT PRIMARY KEY, nombre TEXT, permisos TEXT, modificado TEXT, modificado_por TEXT);
    """)
    cols = {r[1] for r in c.execute("PRAGMA table_info(usuarios)")}
    if "vendedor" not in cols:             # 1.2: número de vendedor del ERP (restringe clientes y cotizador a su cartera)
        c.execute("ALTER TABLE usuarios ADD COLUMN vendedor INTEGER")
    existentes = {r[0]: json.loads(r[1] or "{}") for r in c.execute("SELECT id, permisos FROM perfiles")}
    for k, (nom, p) in PERFILES_BASE.items():
        if k not in existentes:
            c.execute("INSERT INTO perfiles VALUES(?,?,?,?,?)", (k, nom, json.dumps(p), _ahora(), "sistema"))
        elif any(m not in existentes[k] for m in MODULOS_NUEVOS_1_2):
            q = {**{m: p[m] for m in MODULOS_NUEVOS_1_2 if m not in existentes[k]}, **existentes[k]}
            c.execute("UPDATE perfiles SET permisos=? WHERE id=?", (json.dumps(q), k))
    return c


def _ahora():
    return dt.datetime.now().isoformat(timespec="seconds")


# ------------------------------------------------------------------ claves
def _hash(clave: str) -> str:
    sal = secrets.token_bytes(16)
    h = hashlib.scrypt(clave.encode(), salt=sal, n=2 ** 14, r=8, p=1, dklen=32)
    return "scrypt$" + sal.hex() + "$" + h.hex()


def _verificar(clave: str, guardado: str | None) -> bool:
    try:
        _, sal, h = (guardado or "").split("$")
        x = hashlib.scrypt(clave.encode(), salt=bytes.fromhex(sal), n=2 ** 14, r=8, p=1, dklen=32)
        return hmac.compare_digest(x.hex(), h)
    except Exception:
        return False


def clave_temporal() -> str:
    """Clave provisoria legible: tres grupos de letras y números sin caracteres que se confunden."""
    abc = "abcdefghjkmnpqrstuvwxyz23456789"
    return "-".join("".join(secrets.choice(abc) for _ in range(4)) for _ in range(3))


def clave_valida(clave: str) -> str | None:
    if len(clave or "") < 10:
        return "La clave tiene que tener al menos 10 caracteres."
    if clave.lower() == clave or clave.upper() == clave or not any(ch.isdigit() for ch in clave):
        return "La clave tiene que combinar mayúsculas, minúsculas y números."
    return None


# ------------------------------------------------------------------ usuarios
def _norm(u: str) -> str:
    return (u or "").strip().lower()[:60]


def perfiles() -> dict:
    with _con() as c:
        return {r[0]: {"nombre": r[1], "permisos": {**{m: "-" for m in MODULOS}, **json.loads(r[2] or "{}")}}
                for r in c.execute("SELECT id,nombre,permisos FROM perfiles ORDER BY id")}


def permisos_de(fila: dict) -> dict:
    pf = perfiles().get(fila.get("perfil") or "", {"permisos": {m: "-" for m in MODULOS}})["permisos"]
    extra = json.loads(fila.get("permisos") or "{}")
    return {m: extra.get(m, pf.get(m, "-")) for m in MODULOS}


def usuario_fila(u: str) -> dict | None:
    with _con() as c:
        r = c.execute("SELECT * FROM usuarios WHERE usuario=?", (_norm(u),)).fetchone()
        if not r:
            return None
        cols = [d[0] for d in c.execute("SELECT * FROM usuarios LIMIT 0").description]
    return dict(zip(cols, r))


def listar() -> list[dict]:
    with _con() as c:
        cols = [d[0] for d in c.execute("SELECT * FROM usuarios LIMIT 0").description]
        filas = [dict(zip(cols, r)) for r in c.execute("SELECT * FROM usuarios ORDER BY activo DESC, usuario")]
    out = []
    for f in filas:
        f.pop("hash", None)
        f["permisos_extra"] = json.loads(f.pop("permisos") or "{}")
        f["permisos_efectivos"] = permisos_de({**f, "permisos": json.dumps(f["permisos_extra"])})
        out.append(f)
    return out


def crear_o_cambiar(datos: dict, quien: str, clave: str | None = None) -> dict:
    """Alta o cambio de un usuario. Devuelve {usuario, clave_temporal?}."""
    u = _norm(datos.get("usuario"))
    if not u or not all(ch.isalnum() or ch in "._-@" for ch in u):
        raise ValueError("El usuario sólo admite letras, números, punto, guion y @.")
    pf = datos.get("perfil")
    if pf not in perfiles():
        raise ValueError("Perfil inexistente.")
    extra = {m: v for m, v in (datos.get("permisos_extra") or {}).items() if m in MODULOS and v in NIVELES}
    vence = (datos.get("vence") or None)
    if vence:
        dt.date.fromisoformat(vence)
    vend = str(datos.get("vendedor") or "").strip().lower().lstrip("v")
    if vend and not vend.isdigit():
        raise ValueError("El número de vendedor tiene que ser el número del ERP (por ejemplo 89).")
    vend = int(vend) if vend else None
    if pf == "VEN" and not vend:
        raise ValueError("Un usuario con perfil Vendedor necesita su número de vendedor del ERP.")
    fila = usuario_fila(u)
    out = {"usuario": u}
    with _con() as c:
        if fila:
            c.execute("UPDATE usuarios SET nombre=?, correo=?, perfil=?, permisos=?, activo=?, vence=?, nota=?, vendedor=? WHERE usuario=?",
                      (datos.get("nombre") or fila["nombre"], datos.get("correo") or "", pf, json.dumps(extra),
                       1 if datos.get("activo", True) else 0, vence, datos.get("nota") or "", vend, u))
            accion = "cambio de usuario"
        else:
            clave = clave or clave_temporal()
            c.execute("INSERT INTO usuarios(usuario,nombre,correo,perfil,permisos,hash,debe_cambiar,activo,vence,creado,creado_por,nota,vendedor) "
                      "VALUES(?,?,?,?,?,?,1,1,?,?,?,?,?)", (u, datos.get("nombre") or u, datos.get("correo") or "", pf, json.dumps(extra),
                                                            _hash(clave), vence, _ahora(), quien, datos.get("nota") or "", vend))
            out["clave_temporal"] = clave
            accion = "alta de usuario"
        if not datos.get("activo", True):
            c.execute("DELETE FROM sesiones WHERE usuario=?", (u,))
    _garantizar_admin()
    N.historial(quien, "acceso", accion, json.dumps({k: datos.get(k) for k in ("nombre", "perfil", "activo", "vence")} | {"vendedor": vend, "extra": extra}), u)
    return out


def _garantizar_admin():
    """Siempre tiene que quedar al menos un usuario activo que pueda administrar usuarios."""
    act = [f for f in listar() if f["activo"] and f["permisos_efectivos"]["usuarios"] == "C"]
    if not act and listar():
        raise ValueError("Tiene que quedar al menos un usuario activo con permiso para administrar usuarios.")


def blanquear(u: str, quien: str) -> str:
    fila = usuario_fila(u)
    if not fila:
        raise ValueError("No existe ese usuario.")
    nueva = clave_temporal()
    with _con() as c:
        c.execute("UPDATE usuarios SET hash=?, debe_cambiar=1 WHERE usuario=?", (_hash(nueva), fila["usuario"]))
        c.execute("DELETE FROM sesiones WHERE usuario=?", (fila["usuario"],))
    N.historial(quien, "acceso", "blanqueo de clave", "", fila["usuario"])
    return nueva


def cambiar_clave(u: str, actual: str, nueva: str) -> None:
    fila = usuario_fila(u)
    if not fila or not _verificar(actual, fila["hash"]):
        raise ValueError("La clave actual no es correcta.")
    msj = clave_valida(nueva)
    if msj:
        raise ValueError(msj)
    if actual == nueva:
        raise ValueError("La clave nueva tiene que ser distinta de la actual.")
    with _con() as c:
        c.execute("UPDATE usuarios SET hash=?, debe_cambiar=0 WHERE usuario=?", (_hash(nueva), fila["usuario"]))
    N.historial(fila["usuario"], "acceso", "cambio de clave propia", "", fila["usuario"])


def guardar_perfil(pid: str, nombre: str, permisos: dict, quien: str):
    pid = (pid or "").strip().upper()[:12]
    if not pid.isalnum():
        raise ValueError("El código del perfil sólo admite letras y números.")
    p = {m: (permisos or {}).get(m, "-") for m in MODULOS}
    if any(v not in NIVELES for v in p.values()):
        raise ValueError("Nivel inválido: usá C, L o -.")
    with _con() as c:
        ant = c.execute("SELECT permisos FROM perfiles WHERE id=?", (pid,)).fetchone()
        c.execute("INSERT OR REPLACE INTO perfiles VALUES(?,?,?,?,?)", (pid, nombre or pid, json.dumps(p), _ahora(), quien))
    try:
        _garantizar_admin()
    except ValueError:
        with _con() as c:
            if ant:
                c.execute("UPDATE perfiles SET permisos=? WHERE id=?", (ant[0], pid))
        raise
    N.historial(quien, "acceso", "cambio de perfil", json.dumps(p), pid)


def asegurar_admin_inicial():
    """Si no hay usuarios y están DESAB_ADMIN_USUARIO / DESAB_ADMIN_CLAVE, crea el primer administrador (perfil DIR)."""
    with _con() as c:
        n = c.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
    u, k = os.environ.get("DESAB_ADMIN_USUARIO", "").strip(), os.environ.get("DESAB_ADMIN_CLAVE", "")
    if not n and u and k:
        crear_o_cambiar({"usuario": u, "nombre": os.environ.get("DESAB_ADMIN_NOMBRE", u), "perfil": "DIR"}, "instalación", clave=k)
        print(f"Usuario administrador inicial creado: {u} (debe cambiar la clave al entrar)")


# ------------------------------------------------------------------ sesiones
def _token_hash(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()


def abrir_sesion(u: str, ip: str, agente: str) -> str:
    t = secrets.token_urlsafe(32)
    with _con() as c:
        c.execute("DELETE FROM sesiones WHERE expira<?", (time.time(),))
        c.execute("INSERT INTO sesiones VALUES(?,?,?,?,?,?)", (_token_hash(t), u, _ahora(), time.time() + HORAS * 3600, ip, (agente or "")[:200]))
        c.execute("UPDATE usuarios SET ultimo_ingreso=? WHERE usuario=?", (_ahora(), u))
    return t


def sesion(t: str | None) -> dict | None:
    if not t:
        return None
    with _con() as c:
        r = c.execute("SELECT usuario, expira FROM sesiones WHERE token=?", (_token_hash(t),)).fetchone()
        if not r or r[1] < time.time():
            return None
        if r[1] - time.time() < HORAS * 3600 * 0.75:           # renovación deslizante
            c.execute("UPDATE sesiones SET expira=? WHERE token=?", (time.time() + HORAS * 3600, _token_hash(t)))
    f = usuario_fila(r[0])
    if not f or not f["activo"] or (f["vence"] and dt.date.today().isoformat() > f["vence"]):
        return None
    return f


def cerrar_sesion(t: str | None):
    if t:
        with _con() as c:
            c.execute("DELETE FROM sesiones WHERE token=?", (_token_hash(t),))


# ------------------------------------------------------------------ qué módulo pide cada ruta
_PPTO = ("/api/estado", "/api/nuevo", "/api/version", "/api/calculo", "/api/previa", "/api/entidad", "/api/control",
         "/api/dotacion", "/api/historial", "/api/excel", "/api/pyg")
_PREFIJOS = [("/api/actualizar-todo", "actualizar"), ("/api/actualizar", "actualizar"), ("/api/direccion", "direccion"),
             ("/api/analisis", "analisis"), ("/api/reporting", "reporting"), ("/reporting", "reporting"),
             ("/api/tesoreria", "tesoreria"), ("/api/bancos/credenciales", "usuarios"), ("/api/bancos", "bancos"), ("/api/granos", "granos"), ("/api/drill", "explorador"), ("/api/rentabilidad", "rentabilidad"), ("/api/valuacion", "valuacion"), ("/api/costo", "costo"), ("/api/informes", "informes"), ("/api/causas", "causas"), ("/api/equilibrio", "equilibrio"), ("/api/punto_equilibrio", "punto_equilibrio"), ("/api/campanas/credencial", "usuarios"), ("/api/campanas", "campanas"), ("/api/valor", "valor"), ("/api/excelencia", "excelencia"), ("/api/centros", "centros"), ("/api/agentes", "agentes"), ("/api/consejo", "consejo"), ("/api/organizacion", "organizacion"), ("/api/remuneraciones", "remuneraciones"), ("/api/cierre", "cierre"), ("/cierre-app", "cierre"), ("/api/mercado", "mercado"), ("/api/comercial", "comercial"), ("/api/metas", "presupuesto"), ("/api/impuestos", "impuestos"), ("/api/pentagono", "pentagono"), ("/pentagono", "pentagono"),
             ("/estados", "estados"), ("/clientes", "clientes"), ("/cotizador", "cotizador"), ("/consultoria", "consultoria"),
             ("/api/usuarios", "usuarios"), ("/api/perfiles", "usuarios"), ("/api/accesos", "usuarios")]
LIBRES = {"/salud", "/entrar", "/api/sesion", "/favicon.ico"}
COMUNES = {"/", "/api/plataforma", "/api/mi-clave"}
# POST que sólo leen (una vista previa o una consulta de lectura): se permiten con acceso de consulta
POST_DE_LECTURA = {"/api/pentagono/motor/propagar", "/api/pentagono/motor/convertir", "/api/consejo/estimar", "/api/impuestos/exportables/validar", "/api/impuestos/exportables/libro-iva/control", "/api/impuestos/exportables/libro-iva/corregido", "/api/impuestos/exportables/ret79", "/api/impuestos/controles/libro", "/api/impuestos/optimizador/simular", "/api/impuestos/conciliacion", "/api/organizacion/paquete", "/api/previa", "/estados/api/consultar", "/clientes/api/consultar", "/clientes/api/ia", "/cotizador/api/ia"}
_API = ("/api/", "/estados/api/", "/clientes/api/", "/cotizador/api/", "/consultoria/api/")


def modulo_de(path: str) -> str | None:
    if path.startswith(_PPTO):
        return "presupuesto"
    for p, m in _PREFIJOS:
        if path == p or path.startswith(p + "/"):
            return m
    return None


def nivel(permisos: dict, path: str, metodo: str) -> str:
    """Nivel efectivo para la ruta: C, L o -."""
    if path.startswith("/static/presentacion/"):
        return permisos["consultoria"]      # la presentación al Directorio y la memoria: como la Consultoría JPR
    if path in COMUNES or path.startswith("/static/"):
        return "C"
    m = modulo_de(path)
    if m is None:
        return "C" if all(v == "C" for v in permisos.values()) else "-"
    if path == "/api/actualizar-todo" and metodo == "GET":
        return "L" if any(v != "-" for v in permisos.values()) else "-"
    if m == "presupuesto":
        p = permisos["presupuesto"]
        if p == "-" and metodo == "GET" and any(permisos[x] != "-" for x in ("direccion", "analisis", "reporting")):
            return "L"          # Dirección, Análisis y Cierre leen las versiones del presupuesto
        if p == "-" and path.startswith("/api/estado") and any(v != "-" for v in permisos.values()):
            return "L"
        return p
    return permisos[m]


# ------------------------------------------------------------------ middleware
_fallos: dict = {}


def _redes(v: str) -> list:
    out = []
    for x in (v or "").replace(";", ",").split(","):
        if x.strip():
            out.append(ipaddress.ip_network(x.strip(), strict=False))
    return out


# Redes desde las que se puede entrar (red interna y VPN). Vacío = sin restricción por red.
REDES = _redes(os.environ.get("DESAB_REDES_PERMITIDAS", ""))
# Proxies propios (el HTTPS interno de docker compose): sólo de ellos se cree el encabezado X-Forwarded-For.
PROXIES = _redes(os.environ.get("DESAB_PROXIES", "127.0.0.1/32,172.16.0.0/12"))


def _en(ip: str, redes: list) -> bool:
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(a in n for n in redes)


def _ip(r: Request) -> str:
    directo = r.client.host if r.client else "?"
    xff = r.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return xff if xff and _en(directo, PROXIES) else directo


class Acceso(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path, metodo = request.url.path, request.method
        if REDES and path != "/salud" and not _en(_ip(request), REDES):
            return Response("Esta plataforma sólo se abre desde la red de DESAB o conectado a la VPN.", status_code=403,
                            media_type="text/plain; charset=utf-8")
        if SIN_LOGIN:
            directo = request.client.host if request.client else ""
            if directo not in ("127.0.0.1", "::1", "localhost", "testclient") or any(h in request.headers for h in _CABECERAS_PROXY):
                return Response("Esta instancia corre sin ingreso (PC de desarrollo) y sólo atiende pedidos de la misma PC.", status_code=403,
                                media_type="text/plain; charset=utf-8")
            request.state.usuario, request.state.rol = os.environ.get("DESAB_USUARIO_LOCAL", "jpr"), "edicion"
            request.state.permisos = {m: "C" for m in MODULOS}
            request.state.vendedor = int(os.environ["DESAB_VENDEDOR_LOCAL"]) if os.environ.get("DESAB_VENDEDOR_LOCAL") else None
            return await call_next(request)
        if path in LIBRES:
            return await call_next(request)
        f = sesion(request.cookies.get(COOKIE))
        if not f:
            if path.startswith(_API) or metodo != "GET":
                return JSONResponse({"error": "Tu sesión venció o no ingresaste. Volvé a entrar.", "entrar": "/entrar"}, status_code=401)
            return RedirectResponse("/entrar?volver=" + (path if path.startswith("/") and not path.startswith("//") else "/"), status_code=302)
        perms = permisos_de(f)
        request.state.usuario, request.state.permisos, request.state.fila = f["usuario"], perms, f
        request.state.vendedor = f.get("vendedor")
        if f["debe_cambiar"] and path not in ("/api/mi-clave", "/api/plataforma") and not path.startswith("/static/"):
            if path.startswith(_API):
                return JSONResponse({"error": "Tenés que cambiar la clave provisoria antes de seguir.", "entrar": "/entrar?cambiar=1"}, status_code=403)
            return RedirectResponse("/entrar?cambiar=1", status_code=302)
        nv = nivel(perms, path, metodo)
        if nv == "-":
            return JSONResponse({"error": "Tu usuario no tiene acceso a esta sección. Pedíselo a la Dirección."}, status_code=403)
        request.state.rol = "edicion" if nv == "C" else "lectura"
        if nv == "L" and metodo not in ("GET", "HEAD") and path not in POST_DE_LECTURA and path not in COMUNES:
            return N.solo_lectura()
        resp = await call_next(request)
        if metodo not in ("GET", "HEAD") and path not in POST_DE_LECTURA and resp.status_code < 400:
            try:
                N.historial(f["usuario"], "acceso", "escritura", f"{metodo} {path}", modulo_de(path))
            except Exception:
                pass
        return resp


# ------------------------------------------------------------------ rutas
def _seguro(request: Request) -> bool:
    return request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https" or "https" in request.headers.get("cf-visitor", "")


async def pagina_entrar(request):
    return HTMLResponse((AQUI / "entrar.html").read_text(encoding="utf-8"), headers={"Cache-Control": "no-store"})


async def api_sesion(request: Request):
    if request.method == "GET":
        f = sesion(request.cookies.get(COOKIE))
        if SIN_LOGIN:
            return JSONResponse({"ok": True, "usuario": "local", "sin_login": True})
        if not f:
            return JSONResponse({"ok": False}, status_code=401)
        return JSONResponse({"ok": True, "usuario": f["usuario"], "nombre": f["nombre"], "debe_cambiar": bool(f["debe_cambiar"])})
    if request.method == "DELETE":
        t = request.cookies.get(COOKIE)
        f = sesion(t)
        cerrar_sesion(t)
        if f:
            N.historial(f["usuario"], "acceso", "salida", _ip(request))
        r = JSONResponse({"ok": True})
        r.delete_cookie(COOKIE, path="/")
        return r
    ip, ahora = _ip(request), time.time()
    b = N.json_body((await request.body()).decode() or "{}")
    u = _norm(b.get("usuario"))
    for k in (ip, "u:" + u):
        _fallos[k] = [t for t in _fallos.get(k, []) if ahora - t < 900]
    if len(_fallos[ip]) >= 10 or len(_fallos["u:" + u]) >= 6:
        return JSONResponse({"error": "Demasiados intentos fallidos. Esperá 15 minutos y volvé a probar."}, status_code=429)
    f = usuario_fila(u)
    if not f or not _verificar(b.get("clave") or "", f["hash"]):
        _fallos[ip].append(ahora); _fallos["u:" + u].append(ahora)
        N.historial(u or "?", "acceso", "ingreso rechazado", ip)
        return JSONResponse({"error": "Usuario o clave incorrectos."}, status_code=401)
    if not f["activo"]:
        return JSONResponse({"error": "Tu usuario está dado de baja. Hablá con la Dirección."}, status_code=403)
    if f["vence"] and dt.date.today().isoformat() > f["vence"]:
        return JSONResponse({"error": f"Tu acceso venció el {f['vence']}. Pedí que lo renueven."}, status_code=403)
    t = abrir_sesion(f["usuario"], ip, request.headers.get("user-agent", ""))
    N.historial(f["usuario"], "acceso", "ingreso", ip)
    r = JSONResponse({"ok": True, "debe_cambiar": bool(f["debe_cambiar"]), "nombre": f["nombre"]})
    r.set_cookie(COOKIE, t, max_age=int(HORAS * 3600), httponly=True, samesite="lax", secure=_seguro(request), path="/")
    return r


async def api_mi_clave(request: Request):
    if SIN_LOGIN:
        return JSONResponse({"error": "La PC de desarrollo no usa claves."}, status_code=400)
    b = await request.json()
    try:
        cambiar_clave(request.state.usuario, b.get("actual") or "", b.get("nueva") or "")
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    return JSONResponse({"ok": True})


async def api_usuarios(request: Request):
    quien = N.usuario(request)
    if request.method == "GET":
        return N.ok(usuarios=listar(), perfiles=perfiles(), modulos=MODULOS, niveles=NIVELES)
    if not N.edita(request):
        return N.solo_lectura()
    b = await request.json()
    try:
        return N.ok(crear_o_cambiar(b, quien))
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)


async def api_usuario_accion(request: Request):
    if not N.edita(request):
        return N.solo_lectura()
    u, acc, quien = request.path_params["u"], request.path_params["accion"], N.usuario(request)
    try:
        if acc == "clave":
            return N.ok(clave_temporal=blanquear(u, quien))
        if acc in ("baja", "alta"):
            f = usuario_fila(u)
            if not f:
                raise ValueError("No existe ese usuario.")
            if acc == "baja" and f["usuario"] == quien:
                raise ValueError("No podés darte de baja a vos mismo.")
            crear_o_cambiar({**f, "permisos_extra": json.loads(f["permisos"] or "{}"), "activo": acc == "alta"}, quien)
            return N.ok()
        if acc == "cerrar-sesiones":
            with _con() as c:
                c.execute("DELETE FROM sesiones WHERE usuario=?", (_norm(u),))
            N.historial(quien, "acceso", "cierre de sesiones", "", _norm(u))
            return N.ok()
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    return JSONResponse({"error": "Acción desconocida."}, status_code=404)


async def api_perfiles(request: Request):
    if request.method == "GET":
        return N.ok(perfiles=perfiles(), modulos=MODULOS)
    if not N.edita(request):
        return N.solo_lectura()
    b = await request.json()
    try:
        guardar_perfil(b.get("id"), b.get("nombre"), b.get("permisos"), N.usuario(request))
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    return N.ok(perfiles=perfiles())


async def api_accesos(request: Request):
    return N.ok(historial=N.leer_historial("acceso", 400))


def yo(request: Request) -> dict:
    """Datos del usuario para la interfaz."""
    f = getattr(request.state, "fila", None) or {}
    return {"usuario": N.usuario(request), "nombre": f.get("nombre") or N.usuario(request), "perfil": f.get("perfil"),
            "permisos": getattr(request.state, "permisos", {m: "C" for m in MODULOS}), "sin_login": SIN_LOGIN,
            "vendedor": getattr(request.state, "vendedor", None)}


def rutas():
    _con().close()
    asegurar_admin_inicial()
    return [Route("/entrar", pagina_entrar), Route("/api/sesion", api_sesion, methods=["GET", "POST", "DELETE"]),
            Route("/api/mi-clave", api_mi_clave, methods=["POST"]),
            Route("/api/usuarios", api_usuarios, methods=["GET", "POST"]),
            Route("/api/usuarios/{u}/{accion}", api_usuario_accion, methods=["POST"]),
            Route("/api/perfiles", api_perfiles, methods=["GET", "POST"]),
            Route("/api/accesos/historial", api_accesos)]
