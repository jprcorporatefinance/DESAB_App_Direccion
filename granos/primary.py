"""Conector de SÓLO LECTURA a la API Primary (A3 Mercados / Matba Rofex) para tiempo real y posiciones de la cuenta.

    Producción: https://api.primary.com.ar      Prueba (reMarkets): https://api.remarkets.primary.com.ar
    POST /auth/getToken  (headers X-Username / X-Password)        -> header X-Auth-Token
    GET  /rest/marketdata/get?marketId=ROFX&symbol=..&entries=BI,OF,LA,SE   -> {status, marketData:{BI:[{price,size}], OF, LA:{price}, SE:{price}}}
    GET  /rest/risk/position/getPositions/{cuenta}                           -> {status, positions:[{symbol, buySize, sellSize, ...}]}
    GET  /rest/accounts                                                      -> cuentas del usuario

Credenciales (nunca en el código): PRIMARY_USER, PRIMARY_PASSWORD, PRIMARY_ACCOUNT, PRIMARY_ENTORNO (prueba|produccion), por
variable de entorno o archivo <NOMBRE>_FILE (N.secreto). Las da el agente (ALyC) con el que DESAB opere en A3.

No envía órdenes: cualquier ruta de órdenes (/rest/order/...) se rechaza antes de salir. Probado contra un servidor simulado
(granos/prueba.py); NO probado contra Primary real porque todavía no hay usuario.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request

import nucleo as N

ENTORNOS = {"produccion": "https://api.primary.com.ar", "prueba": "https://api.remarkets.primary.com.ar"}
PROHIBIDO = ("/rest/order", "/rest/orders", "newsingleorder", "cancelorder", "replaceorder")
AVISO = ("El tiempo real y las posiciones de la cuenta requieren el usuario de la API Primary que da el agente (ALyC) de DESAB. "
         "Cargar PRIMARY_USER, PRIMARY_PASSWORD, PRIMARY_ACCOUNT y PRIMARY_ENTORNO en el servidor. Mientras tanto se usan los "
         "ajustes públicos de A3 (cierre del día anterior).")


class SoloLectura(Exception):
    pass


class Primary:
    def __init__(self, usuario: str | None = None, clave: str | None = None, cuenta: str | None = None, entorno: str | None = None,
                 url: str | None = None, timeout: int = 15):
        self.usuario = usuario if usuario is not None else N.secreto("PRIMARY_USER")
        self.clave = clave if clave is not None else N.secreto("PRIMARY_PASSWORD")
        self.cuenta = cuenta if cuenta is not None else N.secreto("PRIMARY_ACCOUNT")
        self.entorno = (entorno or N.secreto("PRIMARY_ENTORNO") or "prueba").lower()
        self.url = (url or ENTORNOS.get(self.entorno) or ENTORNOS["prueba"]).rstrip("/")
        self.timeout = timeout
        self.token, self.t_token = None, 0.0

    @property
    def configurado(self) -> bool:
        return bool(self.usuario and self.clave)

    def _pedir(self, ruta: str, metodo: str = "GET", headers: dict | None = None):
        if any(x in ruta.lower() for x in PROHIBIDO):
            raise SoloLectura("La plataforma no envía órdenes al mercado: sólo consulta precios y posiciones.")
        req = urllib.request.Request(self.url + ruta, method=metodo, headers={"Accept": "application/json", **(headers or {})},
                                     data=b"" if metodo == "POST" else None)
        return urllib.request.urlopen(req, timeout=self.timeout)

    def autenticar(self) -> str:
        if not self.configurado:
            raise RuntimeError(AVISO)
        if self.token and time.time() - self.t_token < 3600 * 20:      # el token dura un día
            return self.token
        with self._pedir("/auth/getToken", "POST", {"X-Username": self.usuario, "X-Password": self.clave}) as r:
            tok = r.headers.get("X-Auth-Token")
        if not tok:
            raise RuntimeError("Primary no devolvió token: revisar usuario y clave.")
        self.token, self.t_token = tok, time.time()
        return tok

    def _get(self, ruta: str) -> dict:
        h = {"X-Auth-Token": self.autenticar()}
        try:
            with self._pedir(ruta, "GET", h) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 401:                                           # token vencido: uno nuevo y se reintenta una vez
                self.token = None
                with self._pedir(ruta, "GET", {"X-Auth-Token": self.autenticar()}) as r:
                    return json.loads(r.read().decode("utf-8"))
            raise

    def precio(self, simbolo: str, entradas: str = "BI,OF,LA,SE") -> dict:
        d = self._get(f"/rest/marketdata/get?marketId=ROFX&symbol={urllib.parse.quote(simbolo, safe='')}&entries={entradas}&depth=1")
        md = d.get("marketData") or {}
        top = lambda k: (md.get(k) or [{}])[0] if isinstance(md.get(k), list) else (md.get(k) or {})
        return {"simbolo": simbolo, "estado": d.get("status"), "compra": top("BI").get("price"), "venta": top("OF").get("price"),
                "ultimo": (md.get("LA") or {}).get("price"), "ajuste": (md.get("SE") or {}).get("price"),
                "cantidad_compra": top("BI").get("size"), "cantidad_venta": top("OF").get("size")}

    def precios(self, simbolos: list[str]) -> list[dict]:
        out = []
        for s in simbolos:
            try:
                out.append(self.precio(s))
            except Exception as e:
                out.append({"simbolo": s, "error": f"{type(e).__name__}: {e}"})
        return out

    def posiciones(self, cuenta: str | None = None) -> list[dict]:
        cta = cuenta or self.cuenta
        if not cta:
            raise RuntimeError("Falta PRIMARY_ACCOUNT (número de cuenta comitente en el agente).")
        d = self._get(f"/rest/risk/position/getPositions/{urllib.parse.quote(str(cta))}")
        out = []
        for x in d.get("positions") or []:
            ins = x.get("instrument") or {}
            sym = x.get("symbol") or ins.get("symbolReference") or ins.get("symbol")
            out.append({"simbolo": sym, "compradas": x.get("buySize") or 0, "vendidas": x.get("sellSize") or 0,
                        "precio_compra": x.get("buyPrice"), "precio_venta": x.get("sellPrice"),
                        "neto": (x.get("buySize") or 0) - (x.get("sellSize") or 0)})
        return out

    def cuentas(self) -> list:
        return self._get("/rest/accounts").get("accounts") or []


def estado() -> dict:
    p = Primary()
    return {"configurado": p.configurado, "entorno": p.entorno, "url": p.url, "cuenta": bool(p.cuenta), "aviso": None if p.configurado else AVISO}


def tiempo_real(simbolos: list[str]) -> dict:
    p = Primary()
    if not p.configurado:
        return {**estado(), "precios": [], "posiciones": []}
    out = {**estado(), "precios": p.precios(simbolos)}
    try:
        out["posiciones"] = p.posiciones() if p.cuenta else []
    except Exception as e:
        out["posiciones"], out["error_posiciones"] = [], f"{type(e).__name__}: {e}"
    return out
