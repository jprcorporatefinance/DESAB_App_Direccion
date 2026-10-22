"""Interbanking falso (servidor HTTP local) que reproduce las respuestas y las trampas documentadas:
  * token: POST con parámetros en la query (en el cuerpo → 400 invalid_request); header `service` exacto con https:// (si no → 400 invalid_grant);
    credenciales incorrectas → 401 invalid_client; expires_in configurable.
  * API: sin header client_id → 401 «Client id missing»; Bearer inválido o vencido → 401; sin customer-id en la query → 400;
    customer-id con header en vez de query → 400; abonado sin plan → 403; /v1/v1 → 404; rango > 64 días → 400;
    movimientos paginados (limit/page) y sólo en el rango pedido.
Uso: srv = Simulador(); srv.iniciar(); ... srv.base ...; srv.detener()
"""
from __future__ import annotations

import datetime as dt
import json
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CLIENT_ID, CLIENT_SECRET, SERVICE, CUSTOMER = "id-prueba", "secreto-prueba", "https://desab.local/callback", "E12345A"


def _movs(cuenta: str, n: int = 2600, hasta: dt.date | None = None):
    hasta = hasta or dt.date.today()
    out = []
    for i in range(n):
        f = hasta - dt.timedelta(days=i // 20)
        imp = round(((i * 7919) % 100000) / 10 - 5000, 2) or 1.0
        out.append({"id": 16000000000 + i, "amount": imp, "debit_credit_type": "D" if imp < 0 else "C",
                    "movement_date": f"{f}T00:00:00", "process_date": f"{f}T00:00:00", "value_date": f"{f}T00:00:00",
                    "code_description_ib": "TRANSFERENCIA EMITIDA" if imp < 0 else "TRANSFERENCIA RECIBIDA",
                    "code_description_bank": "TRANSF.INMEDIATA", "operation_code_ib": "T01", "operation_code_bank": "00501",
                    "customer_cuit": "30-12345678-9", "depositor_description": "PROVEEDOR S.R.L.", "voucher_number": 1000 + i, "account_cbu": ""})
    return out


class Simulador:
    def __init__(self, expira=7200, sin_plan=False):
        self.expira, self.sin_plan = expira, sin_plan
        self.tokens, self.pedidos = set(), []
        self.movs = {"000123456789": _movs("000123456789")}
        sim = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _resp(self, code, obj):
                b = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_POST(self):
                u = urllib.parse.urlsplit(self.path)
                q = dict(urllib.parse.parse_qsl(u.query))
                largo = int(self.headers.get("Content-Length") or 0)
                cuerpo = self.rfile.read(largo).decode() if largo else ""
                sim.pedidos.append(("POST", u.path, q, {k.lower(): v for k, v in self.headers.items()}))
                if u.path != "/cas/oidc/accessToken":
                    return self._resp(404, {"error": "not_found"})
                if "client_id" not in q and "client_id" in cuerpo:
                    return self._resp(400, {"error": "invalid_request", "error_description": "parameters must be in query string"})
                if self.headers.get("service") != SERVICE:
                    return self._resp(400, {"error": "invalid_grant", "error_description": "service mismatch"})
                if q.get("client_id") != CLIENT_ID or q.get("client_secret") != CLIENT_SECRET or q.get("grant_type") != "client_credentials":
                    return self._resp(401, {"error": "invalid_client"})
                tok = f"AT-{len(sim.tokens) + 1}"
                sim.tokens.add(tok)
                return self._resp(200, {"access_token": tok, "token_type": "Bearer", "expires_in": sim.expira})

            def do_GET(self):
                u = urllib.parse.urlsplit(self.path)
                q = dict(urllib.parse.parse_qsl(u.query))
                sim.pedidos.append(("GET", u.path, q, {k.lower(): v for k, v in self.headers.items()}))
                if self.headers.get("client_id") != CLIENT_ID:
                    return self._resp(401, {"httpCode": "401", "moreInformation": "Client id missing"})
                auth = self.headers.get("Authorization", "")
                if not auth.startswith("Bearer ") or auth[7:] not in sim.tokens:
                    return self._resp(401, {"httpCode": "401", "moreInformation": "Invalid token"})
                if "customer-id" not in q:
                    return self._resp(400, {"message": "customer-id is required"})
                if sim.sin_plan or q["customer-id"] == "SINPLAN":
                    return self._resp(403, {"message": "Not subscribed to plan Informacion Financiera"})
                if "/v1/v1/" in u.path:
                    return self._resp(404, {"message": "Not found"})
                d0, d1 = q.get("date-since"), q.get("date-until")
                if d0 and d1 and (dt.date.fromisoformat(d1) - dt.date.fromisoformat(d0)).days > 64:
                    return self._resp(400, {"message": "El rango de fechas no puede superar los 64 dias"})
                if u.path == "/api/prod/v1/accounts/balances":
                    hoy = dt.date.today()
                    hist = [{"operation_date": f"{hoy - dt.timedelta(days=i)}T00:00:00", "day_balance": 1500000.5 - i * 1000,
                             "total_debits": 250000.0, "total_credits": 249000.0} for i in range(0, 10)]
                    return self._resp(200, {"general_data": {"bank_number": "Todos", "total_rows": 2}, "accounts": [
                        {"bank_number": "007", "currency": "ARS", "account_number": "000123456789", "account_type": "CC",
                         "account_name": "DESAB S.A.", "balances": {"countable_balance": 1500000.5, "initial_operating_balance": 1400000.0,
                                                                     "current_operating_balance": 1500000.5, "projected_balance_24hs": 1600000.0,
                                                                     "projected_balance_48hs": 1650000.0}, "historical_balances": hist},
                        {"bank_number": "011", "currency": "USD", "account_number": "000999888777", "account_type": "CC",
                         "account_name": "DESAB S.A. U$S", "balances": {"countable_balance": 25000.0, "initial_operating_balance": 25000.0,
                                                                         "current_operating_balance": 25000.0, "projected_balance_24hs": 25000.0,
                                                                         "projected_balance_48hs": 25000.0}, "historical_balances": []}]})
                partes = u.path.split("/")
                # /api/prod/v1/accounts/{cuenta}/movements/{tipo}
                if len(partes) == 8 and partes[4] == "accounts" and partes[6] == "movements":
                    cuenta, tipo = partes[5], partes[7]
                    todos = sim.movs.get(cuenta, [])
                    if tipo == "dia":
                        sel = [m for m in todos if m["movement_date"][:10] == dt.date.today().isoformat()]
                    elif tipo == "diferidos":
                        sel = todos[:3]
                    else:
                        sel = [m for m in todos if (not d0 or m["movement_date"][:10] >= d0) and (not d1 or m["movement_date"][:10] <= d1)]
                    lim, pag = min(int(q.get("limit", 1000)), 1000), int(q.get("page", 0))
                    pagina = sel[pag * lim:(pag + 1) * lim]
                    return self._resp(200, {"general_data": {"account_number": cuenta, "total_rows": len(sel)}, "movements_detail": pagina})
                return self._resp(404, {"message": "Not found"})

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.puerto = self.srv.server_address[1]
        self.base = f"http://127.0.0.1:{self.puerto}"

    def iniciar(self):
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return self

    def detener(self):
        self.srv.shutdown()
        self.srv.server_close()
