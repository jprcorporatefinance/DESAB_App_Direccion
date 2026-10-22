"""Cliente de la API de Interbanking (plan «Información Financiera»): token, saldos y movimientos.

Trampas documentadas (github.com/rje1974/interbanking-api-ejemplo, verificadas con el servidor simulado de pruebas):
  1. El token se pide con POST y los parámetros OAuth en la QUERY STRING, no en el cuerpo.
  2. Header `service` = Redirect URL registrada en el portal, con `https://` exacta (si no: invalid_grant).
  3. `customer-id` (código de abonado, p. ej. E12345A) va como QUERY PARAM en cada llamada (si falta: 400).
  4. Header `client_id` (API key) en cada llamada además del Bearer (si falta: 401 «Client id missing»).
  5. El token dura 7200 s: se guarda sólo en memoria y se renueva 1 minuto antes. Nunca se persiste ni se loguea.
  6. Rango máximo 64 días por pedido: se parte en tramos de 60.
  7. Movimientos usa la base SIN /v1 y arma `/v1/accounts/{cuenta}/movements/{dia|anteriores|diferidos}` (si no: /v1/v1 → 404).
  8. El número de cuenta va en el PATH; banco, tipo de cuenta y moneda como query (`bank-number`, `account-type`, `currency`).
  9. Paginación de movimientos: `limit` (máx. 1000) y `page` desde 0.
 10. 403 = la aplicación no está suscripta al plan «Información Financiera».

Sólo usa la biblioteca estándar (urllib) para no sumar dependencias a la imagen Docker.
"""
from __future__ import annotations

import datetime as dt
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

TOKEN_URL = "https://auth.interbanking.com.ar/cas/oidc/accessToken"
API_BASE = "https://api-gw.interbanking.com.ar/api/prod/v1"
TIPOS_MOV = ("dia", "anteriores", "diferidos")
VARIABLES = ("IB_CLIENT_ID", "IB_CLIENT_SECRET", "IB_CUSTOMER_ID", "IB_SERVICE_URL")

# Códigos BCRA de los bancos (los que usa Interbanking en bank_number)
BANCOS = {"007": "Galicia", "011": "Nación", "014": "Provincia", "015": "ICBC", "016": "Citibank", "017": "BBVA",
          "020": "Bancor", "027": "Supervielle", "029": "Ciudad", "034": "Patagonia", "044": "Hipotecario", "072": "Santander",
          "093": "La Pampa", "150": "Galicia Más (ex HSBC)", "191": "Credicoop", "254": "Mariva", "259": "Itaú", "285": "Macro",
          "299": "Comafi", "319": "CMF", "322": "Industrial", "330": "Santa Fe", "338": "BST", "386": "Entre Ríos"}


class ErrorIB(Exception):
    """Error de Interbanking con una explicación en castellano de la causa probable."""

    def __init__(self, mensaje: str, estado: int | None = None, detalle: str = ""):
        super().__init__(mensaje)
        self.estado, self.detalle = estado, detalle


def explicar(estado: int | None, cuerpo: str, url: str = "") -> str:
    t = (cuerpo or "").lower()
    if "invalid_grant" in t:
        return ("Interbanking rechazó el token (invalid_grant): el header «service» tiene que ser idéntico a la Redirect URL "
                "registrada en el portal, con https:// incluido (IB_SERVICE_URL). También puede ser client_id/secret incorrectos.")
    if "invalid_client" in t or "unauthorized_client" in t:
        return "Interbanking no reconoce el client_id / client_secret (IB_CLIENT_ID / IB_CLIENT_SECRET)."
    if estado == 401:
        return ("401 de Interbanking: falta el header client_id o el token venció" +
                (" («Client id missing»)." if "client id" in t else "."))
    if estado == 400:
        if "customer" in t:
            return "400 de Interbanking: falta el customer-id (código de abonado) como parámetro de la consulta (IB_CUSTOMER_ID)."
        if "64" in t or "rango" in t or "range" in t:
            return "400 de Interbanking: el rango de fechas supera los 64 días (se parte en tramos de 60)."
        return "400 de Interbanking: parámetros inválidos (" + (cuerpo or "")[:160] + ")."
    if estado == 403:
        return ("403 de Interbanking: la aplicación no está suscripta al plan «Información Financiera» en el portal de desarrolladores, "
                "o el abonado no tiene habilitada la cuenta.")
    if estado == 404:
        return ("404 de Interbanking: la ruta no existe. Suele ser el /v1 duplicado en movimientos o un número de cuenta inexistente"
                + (f" ({urllib.parse.urlsplit(url).path})" if url else "") + ".")
    if estado == 429:
        return "429 de Interbanking: demasiadas consultas; se reintenta en la próxima actualización."
    if estado and estado >= 500:
        return f"Interbanking no respondió bien ({estado}); se reintenta en la próxima actualización."
    return f"Error de Interbanking {estado or ''}: {(cuerpo or '')[:200]}"


def tramos(desde: str, hasta: str, dias: int = 60) -> list[tuple[str, str]]:
    """Parte [desde, hasta] (inclusive) en tramos de hasta `dias` días, sin solaparse."""
    d0, d1 = dt.date.fromisoformat(desde), dt.date.fromisoformat(hasta)
    if d0 > d1:
        raise ValueError("La fecha desde es posterior a la fecha hasta.")
    out, a = [], d0
    while a <= d1:
        b = min(a + dt.timedelta(days=dias - 1), d1)
        out.append((a.isoformat(), b.isoformat()))
        a = b + dt.timedelta(days=1)
    return out


class Cliente:
    """Un cliente por abonado. El token vive sólo en memoria de este objeto."""

    def __init__(self, client_id: str, client_secret: str, customer_id: str, service_url: str, *,
                 token_url: str = TOKEN_URL, api_base: str = API_BASE, param_desde: str = "date-since",
                 param_hasta: str = "date-until", timeout: int = 30, dias_tramo: int = 60, limite_pagina: int = 1000):
        faltan = [n for n, v in (("IB_CLIENT_ID", client_id), ("IB_CLIENT_SECRET", client_secret),
                                 ("IB_CUSTOMER_ID", customer_id), ("IB_SERVICE_URL", service_url)) if not (v or "").strip()]
        if faltan:
            raise ErrorIB("Faltan credenciales de Interbanking: " + ", ".join(faltan))
        if not service_url.strip().startswith("https://"):
            raise ErrorIB("IB_SERVICE_URL tiene que empezar con https:// y coincidir con la Redirect URL del portal.")
        self._id, self._secreto = client_id.strip(), client_secret.strip()
        self.customer_id, self.service_url = customer_id.strip(), service_url.strip()
        self.token_url, self.api_base = token_url, api_base.rstrip("/")
        self.param_desde, self.param_hasta = param_desde, param_hasta
        self.timeout, self.dias_tramo, self.limite_pagina = timeout, dias_tramo, limite_pagina
        self._token, self._vence = None, 0.0
        self._lock = threading.Lock()
        self.llamadas = 0

    def __repr__(self):  # nunca mostrar credenciales
        return f"<Cliente Interbanking abonado={self.customer_id[:2]}***>"

    @classmethod
    def desde_entorno(cls, secreto, **k) -> "Cliente | None":
        """Arma el cliente con N.secreto(...). Devuelve None si falta alguna credencial."""
        v = {n: secreto(n) for n in VARIABLES}
        if not all(v.values()):
            return None
        return cls(v["IB_CLIENT_ID"], v["IB_CLIENT_SECRET"], v["IB_CUSTOMER_ID"], v["IB_SERVICE_URL"], **k)

    # ------------------------------------------------------------ HTTP
    def _http(self, metodo: str, url: str, headers: dict, datos: bytes | None = None):
        self.llamadas += 1
        req = urllib.request.Request(url, data=datos, method=metodo, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                cuerpo = r.read().decode("utf-8", "replace")
                return r.status, cuerpo
        except urllib.error.HTTPError as e:
            cuerpo = e.read().decode("utf-8", "replace") if e.fp else ""
            return e.code, cuerpo
        except urllib.error.URLError as e:
            raise ErrorIB(f"No se pudo conectar con Interbanking ({e.reason}).") from None
        except TimeoutError:
            raise ErrorIB("Interbanking no respondió a tiempo.") from None

    def token(self, forzar: bool = False) -> str:
        with self._lock:
            if self._token and not forzar and time.time() < self._vence:
                return self._token
            q = urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": self._id,
                                        "client_secret": self._secreto, "scope": "info-financiera"})
            estado, cuerpo = self._http("POST", f"{self.token_url}?{q}",
                                        {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json",
                                         "service": self.service_url})
            if estado != 200:
                raise ErrorIB(explicar(estado, cuerpo), estado, cuerpo[:300])
            try:
                j = json.loads(cuerpo)
                tok, dura = j["access_token"], float(j.get("expires_in", 7200))
            except Exception:
                raise ErrorIB("Respuesta de token de Interbanking ilegible.", estado) from None
            self._token, self._vence = tok, time.time() + dura - 60
            return tok

    def _get(self, url: str, params: dict) -> dict:
        p = {"customer-id": self.customer_id, **{k: v for k, v in params.items() if v not in (None, "")}}
        full = url + "?" + urllib.parse.urlencode(p)
        for intento in (0, 1):
            h = {"Authorization": f"Bearer {self.token(forzar=intento == 1)}", "client_id": self._id, "Accept": "application/json"}
            estado, cuerpo = self._http("GET", full, h)
            if estado == 401 and intento == 0 and "client id" not in cuerpo.lower():
                continue  # token vencido: se renueva una vez
            if estado != 200:
                raise ErrorIB(explicar(estado, cuerpo, full), estado, cuerpo[:300])
            try:
                return json.loads(cuerpo) if cuerpo else {}
            except Exception:
                raise ErrorIB("Respuesta de Interbanking ilegible.", estado) from None
        raise ErrorIB("Interbanking rechazó el token renovado (401).", 401)

    # ------------------------------------------------------------ saldos
    def saldos(self, desde: str | None = None, hasta: str | None = None, banco: str | None = None, moneda: str | None = None) -> dict:
        """GET {base}/accounts/balances. Sin fechas devuelve los saldos actuales (y ~60 días de historia)."""
        return self._get(f"{self.api_base}/accounts/balances",
                         {self.param_desde: desde, self.param_hasta: hasta, "bank-number": banco, "currency": moneda})

    def saldos_rango(self, desde: str, hasta: str) -> dict:
        """Saldos históricos de un rango largo: tramos de 60 días y unión sin duplicar días."""
        res = None
        for a, b in tramos(desde, hasta, self.dias_tramo):
            d = self.saldos(a, b)
            if res is None:
                res = d
                res.setdefault("accounts", [])
                continue
            por = {clave_cuenta(x): x for x in res["accounts"]}
            for acc in d.get("accounts", []):
                k = clave_cuenta(acc)
                if k not in por:
                    res["accounts"].append(acc); por[k] = acc; continue
                vistos = {h.get("operation_date") for h in por[k].get("historical_balances", [])}
                por[k].setdefault("historical_balances", []).extend(h for h in acc.get("historical_balances", []) if h.get("operation_date") not in vistos)
                por[k]["balances"] = acc.get("balances", por[k].get("balances"))
        for acc in (res or {}).get("accounts", []):
            acc.get("historical_balances", []).sort(key=lambda h: h.get("operation_date") or "")
        return res or {"accounts": []}

    # ------------------------------------------------------------ movimientos
    def url_movimientos(self, cuenta: str, tipo: str) -> str:
        base = self.api_base[:-3] if self.api_base.endswith("/v1") else self.api_base
        return f"{base}/v1/accounts/{urllib.parse.quote(str(cuenta), safe='')}/movements/{tipo}"

    def movimientos(self, cuenta: str, banco: str, tipo: str = "anteriores", desde: str | None = None, hasta: str | None = None,
                    tipo_cuenta: str = "CC", moneda: str = "ARS") -> list[dict]:
        """Todos los movimientos de una cuenta: tramos de 60 días y todas las páginas."""
        if tipo not in TIPOS_MOV:
            raise ValueError(f"Tipo de movimiento inválido: {tipo}")
        rangos = tramos(desde, hasta, self.dias_tramo) if (desde and hasta) else [(desde, hasta)]
        out, vistos = [], set()
        for a, b in rangos:
            pagina = 0
            while True:
                d = self._get(self.url_movimientos(cuenta, tipo), {"bank-number": banco, "account-type": tipo_cuenta, "currency": moneda,
                                                                    self.param_desde: a, self.param_hasta: b,
                                                                    "limit": self.limite_pagina, "page": pagina})
                filas = d.get("movements_detail") or []
                for m in filas:
                    k = m.get("id")
                    if k is not None and k in vistos:
                        continue
                    vistos.add(k)
                    out.append(m)
                if len(filas) < self.limite_pagina:
                    break
                pagina += 1
                if pagina > 200:
                    raise ErrorIB("Interbanking devolvió demasiadas páginas: se cortó para no quedar en un bucle.")
        return out

    def probar(self) -> dict:
        """Prueba de conexión: token + saldos. No devuelve credenciales ni el token."""
        t0 = time.time()
        self.token(forzar=True)
        d = self.saldos()
        return {"ok": True, "cuentas": len(d.get("accounts", [])), "segundos": round(time.time() - t0, 2)}


def clave_cuenta(acc: dict) -> str:
    return ":".join(str(acc.get(k, "")) for k in ("bank_number", "account_type", "currency", "account_number"))
