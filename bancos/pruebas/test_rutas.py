"""Todas las rutas /api/bancos/... con TestClient(servidor.app), contra el ERP real (READ ONLY). Se saltea si no hay base.
    python -m unittest bancos.pruebas.test_rutas -v       (desde la carpeta de la plataforma, con las variables DESAB_DB_*)
"""
import base64
import datetime as dt
import pathlib
import time
import unittest

from bancos.pruebas.test_importar_conciliar import CSV_GALICIA


def hay_base():
    try:
        import db
        with db.Sesion() as s:
            s.filas("SELECT 1")
        return True
    except Exception:
        return False


@unittest.skipUnless(hay_base(), "sin acceso a la base del ERP")
class TestRutas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from starlette.testclient import TestClient
        import servidor
        assert servidor.ESTADO_MODULOS["bancos"]["ok"], servidor.ESTADO_MODULOS["bancos"]
        cls.c = TestClient(servidor.app)
        cls.mes = dt.date.today().strftime("%Y-%m")

    def g(self, url, codigo=200):
        r = self.c.get(url)
        self.assertEqual(r.status_code, codigo, f"{url}: {r.text[:300]}")
        return r.json()

    def p(self, url, body=None, codigo=200):
        r = self.c.post(url, json=body or {})
        self.assertEqual(r.status_code, codigo, f"{url}: {r.text[:300]}")
        return r.json()

    def test_flujo_completo(self):
        t0 = time.time()
        self.assertTrue(self.g("/api/plataforma")["modulos"]["bancos"]["ok"])
        e = self.g("/api/bancos/estado")
        self.assertEqual(e["modo"], "demo")
        self.assertEqual(set(e["credenciales"].values()), {False})
        # posición: genera el demo a partir de los libros reales
        pos = self.g("/api/bancos/posicion")
        self.assertTrue(pos["demo"])
        self.assertGreater(len(pos["cuentas"]), 10)
        self.assertIn("ARS", pos["totales"])
        gal = next(x for x in pos["cuentas"] if x["cuenta"] == "007:ARS:3030")
        self.assertEqual(gal["cod"], "1.1.01.02.001.004")
        print(f"\n  posición demo: {len(pos['cuentas'])} cuentas, $ {pos['totales']['ARS']['saldo']:,.0f} · libros $ {pos['totales']['ARS']['libros']:,.0f} ({time.time() - t0:.0f} s)")
        self.assertTrue(self.g("/api/bancos/movimientos?tipo=diferidos")["movimientos"])
        self.assertTrue(self.g("/api/bancos/movimientos?cuenta=007:ARS:3030&q=25413")["movimientos"])
        # conciliación demo
        lista = self.g("/api/bancos/conciliacion")
        self.assertTrue(any(x["id"] == "007:ARS:3030" for x in lista["cuentas"]))
        r = self.g(f"/api/bancos/conciliacion?cuenta=007:ARS:3030&mes={self.mes}")
        self.assertEqual(r["puente"][0]["n"], "Saldo según banco")
        self.assertEqual(r["puente"][-1]["n"], "Saldo según libros")
        self.assertAlmostEqual(sum(p["v"] for p in r["puente"][:-1]), r["puente"][-1]["v"], delta=0.05)  # el puente cierra
        n0 = len(r["sugerencias"])
        altas = [s for s in r["sugerencias"] if s["score"] >= 0.8]
        self.assertGreater(len(altas), 50)
        ok = self.p("/api/bancos/conciliacion/confirmar_todas", {"cuenta": "007:ARS:3030", "mes": self.mes, "sugerencias": altas})
        self.assertEqual(ok["confirmadas"], len(altas))
        r2 = self.g(f"/api/bancos/conciliacion?cuenta=007:ARS:3030&mes={self.mes}")
        self.assertEqual(r2["resumen"]["n_conciliados"], len(altas))
        self.assertEqual(len(r2["sugerencias"]), n0 - len(altas))
        self.assertAlmostEqual(sum(p["v"] for p in r2["puente"][:-1]), r2["puente"][-1]["v"], delta=0.05)
        print(f"  conciliación demo Galicia: {n0} sugerencias, {len(altas)} confirmadas con puntaje >= 0,80; quedan {len(r2['pendientes_banco'])} en banco y {len(r2['pendientes_libros'])} en libros")
        # rechazar, deshacer, manual con y sin diferencia, asiento propuesto
        s = r2["sugerencias"][0]
        self.p("/api/bancos/conciliacion/rechazar", {"cuenta": "007:ARS:3030", "banco": s["banco"], "libros": s["libros"]})
        r3 = self.g(f"/api/bancos/conciliacion?cuenta=007:ARS:3030&mes={self.mes}")
        self.assertNotIn((s["banco"], s["libros"]), [(x["banco"], x["libros"]) for x in r3["sugerencias"]])
        pid = r2["conciliados"][0]["id"]
        self.p("/api/bancos/conciliacion/deshacer", {"cuenta": "007:ARS:3030", "id": pid})
        b, l = r3["pendientes_banco"][0], r3["pendientes_libros"][0]
        self.p("/api/bancos/conciliacion/manual", {"cuenta": "007:ARS:3030", "banco": [b["id"]], "libros": [l["id"]]}, 400)  # importes distintos
        self.p("/api/bancos/conciliacion/manual", {"cuenta": "007:ARS:3030", "banco": [b["id"]], "libros": [l["id"]], "forzar": True, "motivo": "prueba"})
        r4 = self.g(f"/api/bancos/conciliacion?cuenta=007:ARS:3030&mes={self.mes}")
        self.assertAlmostEqual(sum(p["v"] for p in r4["puente"][:-1]), r4["puente"][-1]["v"], delta=0.05)
        self.assertTrue(any(p["n"] == "Diferencias aceptadas" for p in r4["puente"]))
        if r4["propuestas"]:
            pr = r4["propuestas"][0]
            self.p("/api/bancos/conciliacion/asiento", {"cuenta": "007:ARS:3030", "banco": pr["banco"], "asiento": pr["asiento"]})
        self.p("/api/bancos/conciliacion/saldo", {"cuenta": "007:ARS:3030", "mes": self.mes, "saldo": r4["saldo_banco"]})
        self.p("/api/bancos/conciliacion/cerrar", {"cuenta": "007:ARS:3030", "mes": self.mes}, 400)  # el mes no terminó
        self.p("/api/bancos/conciliacion/reabrir", {"cuenta": "007:ARS:3030", "mes": self.mes})
        self.p("/api/bancos/conciliacion/nada", {"cuenta": "x"}, 400)
        # resumen para Dirección
        res = self.g("/api/bancos/resumen")
        self.assertTrue(res["ok"])
        self.assertEqual(res["modo"], "demo")
        self.assertGreater(res["diferencias_abiertas"]["cantidad"], 0)
        import bancos
        self.assertEqual(bancos.resumen()["modo"], "demo")
        # configuración, reglas, mapeo y cuentas
        self.assertEqual(self.p("/api/bancos/config", {"tolerancia": 0.05, "frecuencia_min": 15})["config"]["frecuencia_min"], 15)
        self.p("/api/bancos/config", {"frecuencia_min": 1}, 400)
        rg = self.g("/api/bancos/reglas")["reglas"]
        self.assertGreaterEqual(len(rg), 6)
        self.p("/api/bancos/reglas", {"reglas": [{"categoria": "Seguros", "patron": "seguro|poliza", "cod": "5.1.05.00.000.001", "activa": True}]})
        self.p("/api/bancos/reglas", {"reglas": [{"categoria": "Mal", "patron": "(", "cod": ""}]}, 400)
        ce = self.g("/api/bancos/cuentas_erp")
        self.assertGreaterEqual(len(ce["erp"]), 30)
        self.assertTrue(any(x["cod"] == "1.1.01.02.001.004" for x in ce["contables"]))
        self.p("/api/bancos/mapeo", {"cuenta": "007:ARS:3030", "idcuenta": 110102001004, "erp_id": "3-1"})
        self.p("/api/bancos/mapeo", {"cuenta": "007:ARS:3030", "idcuenta": 999}, 400)
        self.p("/api/bancos/cuentas", {"banco": "191", "moneda": "ARS", "numero": "191-123/4", "nombre": "Credicoop prueba"})
        self.p("/api/bancos/mapeo/proponer")
        self.p("/api/bancos/cuentas/desde_erp")
        self.p("/api/bancos/probar", codigo=400)  # sin credenciales
        self.assertIn("demo", self.p("/api/bancos/actualizar"))
        # importación de archivo → pasa a modo archivo
        cont = base64.b64encode(CSV_GALICIA.encode("cp1252")).decode()
        pv = self.p("/api/bancos/importar/previa", {"nombre": "galicia.csv", "contenido": cont, "cuenta": "007:ARS:3030"})
        self.assertEqual(pv["filas"], 6)
        im = self.p("/api/bancos/importar", {"nombre": "galicia.csv", "contenido": cont, "cuenta": "007:ARS:3030", "mapeo": pv["mapeo"], "fila_encabezado": pv["fila_encabezado"]})
        self.assertEqual(im["nuevas"], 6)
        self.assertEqual(self.g("/api/bancos/estado")["modo"], "archivo")
        # extractos que Tesorería cargó en el ERP + conciliación real contra real del mes anterior
        hoy = dt.date.today()
        ant = (hoy.replace(day=1) - dt.timedelta(days=1)).strftime("%Y-%m")
        er = self.p("/api/bancos/importar/erp", {"cuenta": "007:ARS:3030", "desde": (hoy.replace(day=1) - dt.timedelta(days=95)).isoformat(), "hasta": hoy.isoformat()})
        self.assertGreater(er["cuentas"]["007:ARS:3030"]["nuevas"], 1000)
        rr = self.g(f"/api/bancos/conciliacion?cuenta=007:ARS:3030&mes={ant}&refrescar=1")
        self.assertAlmostEqual(sum(p["v"] for p in rr["puente"][:-1]), rr["puente"][-1]["v"], delta=0.05)
        print(f"  real contra real Galicia {ant}: {rr['n_banco']} líneas del banco, {rr['n_libros']} de libros, {len(rr['sugerencias'])} sugerencias, "
              f"{len(rr['pendientes_banco'])} sólo en banco, {len(rr['pendientes_libros'])} sólo en libros, saldo libros $ {rr['saldo_libros']:,.2f}")
        self.assertGreater(len(rr["sugerencias"]), 0.6 * rr["n_libros"])
        self.assertLess(len(rr["pendientes_banco"]), 0.1 * rr["n_banco"], "lo confirmado en demo no reserva libros para el extracto real")
        mv = self.g("/api/bancos/movimientos?cuenta=007:ARS:3030")
        self.assertTrue(all(m["origen"] in ("archivo", "erp") for m in mv["movimientos"]))
        self.assertTrue(self.g("/api/bancos/lotes")["lotes"])
        h = self.g("/api/bancos/historial")["historial"]
        self.assertTrue(any(x["accion"] == "importar" for x in h))
        self.assertIn("archivo", self.p("/api/bancos/actualizar"))
        # vista
        self.assertEqual(self.c.get("/static/vistas/bancos.js").status_code, 200)
        print(f"  rutas OK en {time.time() - t0:.0f} s")


if __name__ == "__main__":
    unittest.main()
