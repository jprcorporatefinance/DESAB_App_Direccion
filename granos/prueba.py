"""Pruebas sin red ni base del módulo granos: conector Primary contra un servidor simulado y paginación de A3.

    python -m granos.prueba        (desde la raíz de la plataforma)
"""
from __future__ import annotations

import datetime as dt
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from . import mercado as M
from . import primary as PR

TOKEN = "tok-simulado"


class _Simulado(BaseHTTPRequestHandler):
    pedidos: list = []

    def log_message(self, *a):
        pass

    def _json(self, d, code=200):
        b = json.dumps(d).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        self.pedidos.append(("POST", self.path))
        if self.path == "/auth/getToken" and self.headers.get("X-Username") == "u" and self.headers.get("X-Password") == "p":
            self.send_response(200)
            self.send_header("X-Auth-Token", TOKEN)
            self.end_headers()
        else:
            self.send_response(401)
            self.end_headers()

    def do_GET(self):
        self.pedidos.append(("GET", self.path))
        if self.headers.get("X-Auth-Token") != TOKEN:
            return self._json({"status": "ERROR"}, 401)
        if self.path.startswith("/rest/marketdata/get"):
            return self._json({"status": "OK", "marketData": {"BI": [{"price": 352.5, "size": 10}], "OF": [{"price": 353.0, "size": 5}],
                                                              "LA": {"price": 352.8}, "SE": {"price": 353.3}}})
        if self.path.startswith("/rest/risk/position/getPositions/"):
            return self._json({"status": "OK", "positions": [{"symbol": "SOJ.ROS/MAY27", "buySize": 0, "sellSize": 12, "sellPrice": 350.0}]})
        if self.path == "/rest/accounts":
            return self._json({"status": "OK", "accounts": [{"name": "12345"}]})
        return self._json({"status": "ERROR"}, 404)


def probar_primary() -> list[str]:
    srv = HTTPServer(("127.0.0.1", 0), _Simulado)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    ok = []
    try:
        sin = PR.Primary(usuario="", clave="", url=url)
        assert not sin.configurado
        try:
            sin.precio("SOJ.ROS/MAY27")
            raise AssertionError("sin credenciales debería fallar")
        except RuntimeError as e:
            assert "ALyC" in str(e)
        ok.append("sin credenciales: avisa que falta el usuario del agente")
        p = PR.Primary(usuario="u", clave="p", cuenta="12345", url=url)
        q = p.precio("SOJ.ROS/MAY27")
        assert q["compra"] == 352.5 and q["venta"] == 353.0 and q["ultimo"] == 352.8 and q["ajuste"] == 353.3, q
        ok.append(f"precio: compra {q['compra']} / venta {q['venta']} / último {q['ultimo']} / ajuste {q['ajuste']}")
        pos = p.posiciones()
        assert pos == [{"simbolo": "SOJ.ROS/MAY27", "compradas": 0, "vendidas": 12, "precio_compra": None, "precio_venta": 350.0, "neto": -12}], pos
        ok.append("posiciones de la cuenta: SOJ.ROS/MAY27 −12")
        assert p.cuentas() == [{"name": "12345"}]
        try:
            p._pedir("/rest/order/newSingleOrder?symbol=X", "GET")
            raise AssertionError("debería rechazar órdenes")
        except PR.SoloLectura:
            ok.append("órdenes rechazadas antes de salir (sólo lectura)")
        assert not any("/order" in x[1] for x in _Simulado.pedidos)
        malo = PR.Primary(usuario="u", clave="mala", url=url)
        try:
            malo.autenticar()
            raise AssertionError("clave mala debería fallar")
        except Exception:
            ok.append("clave inválida: error")
    finally:
        srv.shutdown()
    return ok


def probar_paginacion() -> list[str]:
    """La API de A3 devuelve {data, page, pageSize, totalEntries}: se recorren las páginas hasta cubrir el total."""
    total, filas = 12_345, [{"symbol": f"X/{i}", "dateTime": "2026-10-21T00:00:00Z"} for i in range(12_345)]
    pedidos = []

    def traer(params):
        pedidos.append(params)
        pg, tam = int(params["page"]), int(params["pageSize"])
        return {"data": filas[(pg - 1) * tam: pg * tam], "page": pg, "pageSize": tam, "totalEntries": total}

    r = M.bajar(dt.date(2026, 10, 1), dt.date(2026, 10, 21), traer=traer)
    assert len(r) == total and len(pedidos) == 3 and all(p["pageSize"] == M.PAGINA for p in pedidos), (len(r), len(pedidos))
    return [f"paginación: {total:,} filas en {len(pedidos)} pedidos de {M.PAGINA}"]


def probar_simbolos() -> list[str]:
    assert M.vencimiento("SOJ.ROS/MAY27") == dt.date(2027, 5, 31)
    assert M.vencimiento("DLR102026") == dt.date(2026, 10, 30)
    assert M.vencimiento("SOJ.ROS/DIS26") is None
    assert M.vencimiento("SOJ.ROS/MAY27 360 P") == dt.date(2027, 5, 31)
    return ["símbolos y vencimientos"]


if __name__ == "__main__":
    for x in probar_simbolos() + probar_paginacion() + probar_primary():
        print("ok ·", x)
