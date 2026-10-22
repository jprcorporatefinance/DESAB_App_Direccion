"""Pruebas del cliente de Interbanking contra el servidor simulado (sin red ni credenciales reales).
    python -m unittest bancos.pruebas.test_interbanking -v      (desde la carpeta de la plataforma)
"""
import datetime as dt
import os
import tempfile
import time
import unittest

os.environ["DESAB_BANCOS_SIN_HILO"] = "1"

from bancos.interbanking import Cliente, ErrorIB, tramos  # noqa: E402
from bancos.pruebas import mock_interbanking as M  # noqa: E402


def cliente(sim, cid=M.CLIENT_ID, customer=M.CUSTOMER, service=M.SERVICE, **k):
    k.setdefault("token_url", sim.base + "/cas/oidc/accessToken")
    k.setdefault("api_base", sim.base + "/api/prod/v1")
    return Cliente(cid, M.CLIENT_SECRET, customer, service, **k)


class TestTramos(unittest.TestCase):
    def test_tramos(self):
        t = tramos("2026-01-01", "2026-05-10", 60)
        self.assertEqual(t[0], ("2026-01-01", "2026-03-01"))
        self.assertEqual(t[-1][1], "2026-05-10")
        for (a, b), (c, d) in zip(t, t[1:]):  # sin solapamiento ni huecos
            self.assertEqual(dt.date.fromisoformat(b) + dt.timedelta(days=1), dt.date.fromisoformat(c))
        self.assertTrue(all((dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days < 60 for a, b in t))
        self.assertEqual(tramos("2026-01-01", "2026-01-01"), [("2026-01-01", "2026-01-01")])
        with self.assertRaises(ValueError):
            tramos("2026-02-01", "2026-01-01")


class TestCliente(unittest.TestCase):
    def setUp(self):
        self.sim = M.Simulador().iniciar()

    def tearDown(self):
        self.sim.detener()

    def test_token_en_query_y_cacheado(self):
        c = cliente(self.sim)
        t1, t2 = c.token(), c.token()
        self.assertEqual(t1, t2)
        posts = [p for p in self.sim.pedidos if p[0] == "POST"]
        self.assertEqual(len(posts), 1, "el token se pide una sola vez y se cachea")
        _, ruta, q, h = posts[0]
        self.assertEqual(q["grant_type"], "client_credentials")
        self.assertEqual(q["scope"], "info-financiera")
        self.assertEqual(q["client_id"], M.CLIENT_ID)
        self.assertEqual(h.get("service"), M.SERVICE)
        self.assertNotIn(M.CLIENT_SECRET, repr(c))

    def test_service_sin_https(self):
        with self.assertRaises(ErrorIB) as e:
            cliente(self.sim, service="desab.local/callback")
        self.assertIn("https://", str(e.exception))

    def test_service_distinto_invalid_grant(self):
        c = cliente(self.sim, service="https://otra.url")
        with self.assertRaises(ErrorIB) as e:
            c.token()
        self.assertIn("invalid_grant", str(e.exception))
        self.assertIn("Redirect URL", str(e.exception))

    def test_credenciales_incorrectas(self):
        c = Cliente("otro", "malo", M.CUSTOMER, M.SERVICE, token_url=self.sim.base + "/cas/oidc/accessToken", api_base=self.sim.base + "/api/prod/v1")
        with self.assertRaises(ErrorIB) as e:
            c.token()
        self.assertIn("client_id", str(e.exception))

    def test_faltan_credenciales(self):
        with self.assertRaises(ErrorIB):
            Cliente("", "x", "y", "https://z")
        self.assertIsNone(Cliente.desde_entorno(lambda n: None))

    def test_saldos_headers_y_customer_id(self):
        c = cliente(self.sim)
        d = c.saldos()
        self.assertEqual(len(d["accounts"]), 2)
        self.assertEqual(d["accounts"][0]["balances"]["projected_balance_48hs"], 1650000.0)
        _, ruta, q, h = [p for p in self.sim.pedidos if p[0] == "GET"][-1]
        self.assertEqual(ruta, "/api/prod/v1/accounts/balances")
        self.assertEqual(q["customer-id"], M.CUSTOMER)      # como query param
        self.assertEqual(h.get("client_id"), M.CLIENT_ID)   # header client_id
        self.assertTrue(h.get("authorization", "").startswith("Bearer AT-"))

    def test_401_sin_client_id(self):
        c = cliente(self.sim)
        c.token()
        c._id = "no-coincide"  # el gateway no reconoce el client_id del header
        with self.assertRaises(ErrorIB) as e:
            c.saldos()
        self.assertEqual(e.exception.estado, 401)
        self.assertIn("client_id", str(e.exception))

    def test_400_sin_customer_id(self):
        c = cliente(self.sim)
        c.customer_id = ""
        with self.assertRaises(ErrorIB) as e:
            c.saldos()
        self.assertEqual(e.exception.estado, 400)
        self.assertIn("customer-id", str(e.exception))

    def test_403_sin_plan(self):
        c = cliente(self.sim, customer="SINPLAN")
        with self.assertRaises(ErrorIB) as e:
            c.saldos()
        self.assertEqual(e.exception.estado, 403)
        self.assertIn("Información Financiera", str(e.exception))

    def test_404_v1_duplicado(self):
        c = cliente(self.sim)
        self.assertNotIn("/v1/v1/", c.url_movimientos("000123456789", "anteriores"))
        mal = cliente(self.sim, api_base=self.sim.base + "/api/prod/v1/v1")
        with self.assertRaises(ErrorIB) as e:
            mal.movimientos("000123456789", "007", "dia")
        self.assertEqual(e.exception.estado, 404)
        self.assertIn("/v1", str(e.exception))

    def test_400_rango_mayor_64(self):
        c = cliente(self.sim, dias_tramo=70)
        hoy = dt.date.today()
        with self.assertRaises(ErrorIB) as e:
            c.movimientos("000123456789", "007", "anteriores", (hoy - dt.timedelta(days=69)).isoformat(), hoy.isoformat())
        self.assertEqual(e.exception.estado, 400)
        self.assertIn("64", str(e.exception))

    def test_movimientos_tramos_y_paginas(self):
        c = cliente(self.sim)
        hoy = dt.date.today()
        d0 = hoy - dt.timedelta(days=129)
        movs = c.movimientos("000123456789", "007", "anteriores", d0.isoformat(), hoy.isoformat())
        esperados = [m for m in self.sim.movs["000123456789"] if m["movement_date"][:10] >= d0.isoformat()]
        self.assertEqual(len(movs), len(esperados))
        self.assertEqual(len({m["id"] for m in movs}), len(movs), "sin duplicados")
        gets = [p for p in self.sim.pedidos if p[0] == "GET" and "/movements/" in p[1]]
        self.assertGreaterEqual(len({(p[2]["date-since"], p[2]["date-until"]) for p in gets}), 3, "tres tramos de 60 días")
        self.assertTrue(any(p[2]["page"] == "1" for p in gets), "pidió la segunda página")
        p = gets[0]
        self.assertEqual(p[2]["bank-number"], "007")
        self.assertEqual(p[2]["customer-id"], M.CUSTOMER)
        self.assertTrue(p[1].startswith("/api/prod/v1/accounts/000123456789/movements/anteriores"))

    def test_nombre_de_parametros_configurable(self):
        c = cliente(self.sim, param_desde="dateSince", param_hasta="dateUntil")
        hoy = dt.date.today().isoformat()
        c.movimientos("000123456789", "007", "anteriores", hoy, hoy)
        q = [p for p in self.sim.pedidos if p[0] == "GET"][-1][2]
        self.assertIn("dateSince", q)
        self.assertNotIn("date-since", q)

    def test_token_renovado_antes_de_vencer(self):
        sim = M.Simulador(expira=61).iniciar()  # dura 61 s → se renueva a los 1 s
        try:
            c = cliente(sim)
            t1 = c.token()
            time.sleep(1.2)
            t2 = c.token()
            self.assertNotEqual(t1, t2)
        finally:
            sim.detener()

    def test_reintento_con_token_vencido(self):
        c = cliente(self.sim)
        c.token()
        self.sim.tokens.clear()  # el servidor ya no reconoce el token cacheado
        d = c.saldos()
        self.assertEqual(len(d["accounts"]), 2)

    def test_sin_conexion(self):
        c = Cliente(M.CLIENT_ID, M.CLIENT_SECRET, M.CUSTOMER, M.SERVICE, token_url="http://127.0.0.1:9/x", api_base="http://127.0.0.1:9/v1", timeout=2)
        with self.assertRaises(ErrorIB) as e:
            c.token()
        self.assertIn("conectar", str(e.exception))


class TestSincronizar(unittest.TestCase):
    """Modo API completo: credenciales por entorno apuntando al simulador → cuentas, posición, saldos y movimientos en el SQLite."""

    def test_sincronizar(self):
        sim = M.Simulador().iniciar()
        claves = {"IB_CLIENT_ID": M.CLIENT_ID, "IB_CLIENT_SECRET": M.CLIENT_SECRET, "IB_CUSTOMER_ID": M.CUSTOMER, "IB_SERVICE_URL": M.SERVICE,
                  "IB_TOKEN_URL": sim.base + "/cas/oidc/accessToken", "IB_API_BASE_URL": sim.base + "/api/prod/v1"}
        viejo = {k: os.environ.get(k) for k in claves}
        os.environ.update(claves)
        try:
            import pathlib
            import nucleo
            import bancos
            from bancos import almacen as A
            nucleo.TRABAJO, A._listo = pathlib.Path(tempfile.mkdtemp(prefix="bancos_api_")), False  # carpeta propia
            self.assertEqual(bancos.modo(), "api")
            r = bancos.sincronizar("prueba")
            self.assertEqual(r["cuentas"], 2)
            self.assertFalse(r["errores"])
            pos = A.filas("SELECT * FROM posicion WHERE origen='api' ORDER BY cuenta")
            self.assertEqual(len(pos), 2)
            self.assertEqual(pos[0]["proy24"], 1600000.0)
            n1 = A.filas("SELECT COUNT(*) n FROM movimientos WHERE origen='api'")[0]["n"]
            self.assertGreater(n1, 1000)
            bancos.sincronizar("prueba")  # segunda vez: no duplica
            n2 = A.filas("SELECT COUNT(*) n FROM movimientos WHERE origen='api'")[0]["n"]
            self.assertEqual(n1, n2)
            res = bancos.resumen()
            self.assertEqual(res["modo"], "api")
            self.assertAlmostEqual(res["saldo_total"]["ARS"], 1500000.5)
            self.assertAlmostEqual(res["saldo_total"]["USD"], 25000.0)
            self.assertAlmostEqual(res["proyectado_48h"]["ARS"], 1650000.0)
            for v in A.filas("SELECT v FROM config"):  # nunca se guardan credenciales ni token
                self.assertNotIn(M.CLIENT_SECRET, v["v"])
                self.assertNotIn("AT-", v["v"])
        finally:
            for k, v in viejo.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
            sim.detener()


if __name__ == "__main__":
    unittest.main()
