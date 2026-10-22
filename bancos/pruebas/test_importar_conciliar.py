"""Importación de extractos (CSV Galicia, XLSX Interbanking, JSON de la API) y motor de emparejamiento con datos sintéticos.
    python -m unittest bancos.pruebas.test_importar_conciliar -v
"""
import base64
import datetime as dt
import io
import json
import os
import pathlib
import tempfile
import unittest

os.environ["DESAB_BANCOS_SIN_HILO"] = "1"

from bancos import almacen as A  # noqa: E402
from bancos import conciliacion as C  # noqa: E402
from bancos import demo as D  # noqa: E402
from bancos import importar as I  # noqa: E402

EJEMPLOS = pathlib.Path(__file__).resolve().parent.parent / "ejemplos"

# Extracto de ejemplo con el formato de Galicia Office Banking: separador «;», orden descendente, importes argentinos.
CSV_GALICIA = """Banco de Galicia - Movimientos de cuenta;;;;;;
Cuenta Corriente en Pesos 303-0;;;;;;
;;;;;;
Fecha;Descripción;Origen;Débitos;Créditos;Grupo de Conceptos;Concepto;Número de Comprobante;Saldo
21/10/2026;Imp. Deb. Ley 25413 Gral.;;1.234,56;;Impuestos;Imp. Deb.;;10.765.432,10
21/10/2026;Transf. A Proveedores;;250.000,00;;Transferencias;Transf.;00012345;10.766.666,66
20/10/2026;G.de Echeq   Q80113333 Bol79393454;;;1.016.666,66;Depósitos;Echeq;79393454;11.016.666,66
20/10/2026;Comision Servicio De Cuenta;;75.000,00;;Comisiones;Com.;;10.000.000,00
17/10/2026;Ing. Brutos S/ Cred;;3.517,00;;Impuestos;IIBB;;10.075.000,00
17/10/2026;Transf. A Proveedores;;250.000,00;;Transferencias;Transf.;00012346;10.078.517,00
;;;;;;;;
Total;;;1.830.751,56;1.016.666,66;;;;
"""


def b64(b: bytes) -> str:
    return base64.b64encode(b).decode()


def xlsx_interbanking() -> bytes:
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Interbanking - Consulta de movimientos"])
    ws.append(["Abonado: E12345A", None, "Cuenta: 007 CC $ 000123456789"])
    ws.append([])
    ws.append(["Fecha", "Fecha Valor", "Cód. Operación", "Descripción IB", "Importe", "Nro. Comprobante", "CUIT", "Depositante", "Saldo"])
    filas = [(dt.date(2026, 10, 1), dt.date(2026, 10, 1), "T01", "TRANSFERENCIA RECIBIDA", 150000.0, "", "30-71234567-8", "CLIENTE SA", 1150000.0),
             (dt.date(2026, 10, 1), dt.date(2026, 10, 1), "C05", "COMISION MANTENIMIENTO", -12100.0, "", "", "", 1137900.0),
             (dt.date(2026, 10, 2), dt.date(2026, 10, 2), "CH1", "CHEQUE PAGADO", -80000.0, "4567", "", "", 1057900.0),
             (dt.date(2026, 10, 2), dt.date(2026, 10, 2), "I25", "IMPUESTO DEBITO LEY 25413", -480.0, "", "", "", 1057420.0),
             (dt.date(2026, 10, 2), dt.date(2026, 10, 2), "I25", "IMPUESTO DEBITO LEY 25413", -480.0, "", "", "", 1056940.0)]
    for f in filas:
        ws.append(list(f))
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


class TestConversiones(unittest.TestCase):
    def test_numeros(self):
        casos = {"1.234,56": 1234.56, "-1.234,56": -1234.56, "(1.234,56)": -1234.56, "$ 1.234,56": 1234.56, "1234,56-": -1234.56,
                 "1,234.56": 1234.56, "1234.5": 1234.5, "1.234.567": 1234567.0, "0,5": 0.5, "": None, "-": None, 12.5: 12.5, "U$S 1.000,00": 1000.0}
        for t, v in casos.items():
            self.assertEqual(I.numero(t), v, t)

    def test_fechas(self):
        self.assertEqual(I.fecha("21/10/2026"), "2026-10-21")
        self.assertEqual(I.fecha("1-2-26"), "2026-02-01")
        self.assertEqual(I.fecha("2026-10-21 00:00:00"), "2026-10-21")
        self.assertEqual(I.fecha("46316"), "2026-10-21")
        self.assertIsNone(I.fecha("Total"))


class TestImportar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with A._lock, A.con() as c:
            D.alta_cuenta(c, "007:ARS:3030", "007", "ARS", "303-0", "Galicia 303-0 prueba", "manual")
            D.alta_cuenta(c, "007:ARS:000123456789", "007", "ARS", "000123456789", "Galicia IB prueba", "manual")
        EJEMPLOS.mkdir(exist_ok=True)
        (EJEMPLOS / "extracto_galicia_ejemplo.csv").write_bytes(CSV_GALICIA.encode("cp1252"))
        (EJEMPLOS / "interbanking_movimientos_ejemplo.xlsx").write_bytes(xlsx_interbanking())

    def test_csv_galicia(self):
        cont = b64(CSV_GALICIA.encode("cp1252"))
        p = I.previa("extracto.csv", cont, "007:ARS:3030")
        self.assertEqual(p["formato"], "Galicia (Office Banking)")
        self.assertEqual(p["fila_encabezado"], 3)
        self.assertEqual(p["filas"], 6)
        self.assertAlmostEqual(p["debitos"], -579751.56, places=2)
        self.assertAlmostEqual(p["creditos"], 1016666.66, places=2)
        self.assertEqual(p["saldos_dias"], 3)
        r = I.importar("extracto.csv", cont, "007:ARS:3030", "prueba")
        self.assertEqual((r["nuevas"], r["duplicadas"]), (6, 0))
        r2 = I.importar("extracto.csv", cont, "007:ARS:3030", "prueba")
        self.assertEqual((r2["nuevas"], r2["duplicadas"]), (0, 6), "reimportar no duplica")
        # el saldo de cierre de cada día sale del extracto aunque venga en orden descendente
        s = {x["fecha"]: x["saldo"] for x in A.filas("SELECT fecha, saldo FROM saldos WHERE cuenta='007:ARS:3030' AND origen='archivo'")}
        self.assertAlmostEqual(s["2026-10-21"], 10765432.10)
        self.assertAlmostEqual(s["2026-10-20"], 11016666.66)
        self.assertAlmostEqual(s["2026-10-17"], 10075000.00)
        # dos transferencias iguales con distinto comprobante son dos movimientos distintos
        n = A.filas("SELECT COUNT(*) n FROM movimientos WHERE cuenta='007:ARS:3030' AND importe=-250000")[0]["n"]
        self.assertEqual(n, 2)

    def test_xlsx_interbanking_repetidos_legitimos(self):
        cont = b64(xlsx_interbanking())
        p = I.previa("ib.xlsx", cont, "007:ARS:000123456789")
        self.assertEqual(p["formato"], "Interbanking")
        self.assertEqual(p["filas"], 5)
        r = I.importar("ib.xlsx", cont, "007:ARS:000123456789", "prueba")
        self.assertEqual(r["nuevas"], 5, "dos impuestos idénticos del mismo día cuentan como dos líneas")
        m = A.filas("SELECT * FROM movimientos WHERE cuenta='007:ARS:000123456789' AND importe=150000")[0]
        self.assertEqual(m["cuit"], "30712345678")
        self.assertEqual(m["depositante"], "CLIENTE SA")
        self.assertEqual(I.importar("ib.xlsx", cont, "007:ARS:000123456789", "prueba")["nuevas"], 0)

    def test_json_api(self):
        j = {"movements_detail": [{"id": 1, "amount": -5500.0, "movement_date": "2026-10-15T00:00:00", "value_date": "2026-10-15T00:00:00",
                                   "code_description_ib": "TRANSFERENCIA EMITIDA", "voucher_number": 0, "customer_cuit": "30-12345678-9"}]}
        p = I.previa("movs.json", b64(json.dumps(j).encode()), "007:ARS:000123456789")
        self.assertEqual(p["formato"], "Interbanking (API exportada)")
        self.assertEqual(p["muestra"][0]["importe"], -5500.0)
        self.assertEqual(p["muestra"][0]["comprobante"], "")

    def test_mapeo_manual(self):
        txt = "fch|texto|plata\n01/10/2026|algo|1.000,00\n02/10/2026|otro|-50,00\n"
        with self.assertRaises(ValueError):
            I.previa("raro.txt", b64(txt.encode()))
        p = I.previa("raro.txt", b64(txt.encode()), "007:ARS:3030", mapeo={"fecha": 0, "descripcion": 1, "importe": 2}, fila_encabezado=0)
        self.assertEqual(p["filas"], 2)
        self.assertEqual(p["creditos"], 1000.0)

    def test_cuenta_inexistente(self):
        with self.assertRaises(ValueError):
            I.importar("extracto.csv", b64(CSV_GALICIA.encode()), "999:ARS:1", "prueba")


def item(lado, id_, fecha, imp, texto, **k):
    reglas = C.reglas_activas()
    cat = C.categoria(texto, reglas)
    d = {"id": id_, "lado": lado, "fecha": fecha, "d": dt.date.fromisoformat(fecha), "importe": imp, "texto": texto, "comprobante": k.get("comp", ""),
         "cuit": k.get("cuit", ""), "codigo": k.get("codigo", ""), "nums": C.numeros(texto + " " + k.get("comp", "")),
         "cat": cat["categoria"] if cat else None, "cheque": bool(C.CHEQUE_RE.search(texto)) or k.get("op", False),
         "manual": k.get("manual", False), "asiento_id": k.get("asiento", id_), "tipo_cbte": "OP" if k.get("op") else ""}
    return d


class TestEmparejar(unittest.TestCase):
    def setUp(self):
        self.cfg = {**A.CONFIG_DEFECTO}

    def test_pasadas(self):
        B = [item("banco", "b1", "2026-09-02", -100000.0, "TRANSF A PROVEEDOR", cuit="30712345678"),
             item("banco", "b2", "2026-09-02", -100000.0, "TRANSF A PROVEEDOR", cuit="20111111112"),
             item("banco", "b3", "2026-09-03", -79.2, "IMPUESTO DEBITO - LEY 25413"),
             item("banco", "b4", "2026-09-03", -20.8, "IMPUESTO DEBITO - LEY 25413"),
             item("banco", "b5", "2026-09-04", 500000.0, "G.de Echeq Q80113333 Bol79393454"),
             item("banco", "b6", "2026-09-10", -40000.0, "Cheque 4567 pagado"),
             item("banco", "b7", "2026-09-11", -13200.0, "COMISION EXTRACTO DE CUENTA"),
             item("banco", "b8", "2026-09-12", -2738321.11, "Transferencia B To B"),
             item("banco", "b9", "2026-09-12", 1000.0, "DEBITO ERRONEO"), item("banco", "b10", "2026-09-13", -1000.0, "ANULACION DEBITO ERRONEO")]
        L = [item("libros", "l1", "2026-09-02", -100000.0, "OP proveedor B", cuit="20111111112"),
             item("libros", "l2", "2026-09-01", -100000.0, "OP proveedor A", cuit="30712345678"),
             item("libros", "l3", "2026-09-03", -100.0, "Imp. Deb. Ley 25413 Gral."),
             item("libros", "l4", "2026-09-01", 500000.0, "Deposito CH3 Nro.*80113333 (BD)"),
             item("libros", "l5", "2026-08-20", -40000.0, "1 * 303-0 PROVEEDOR · OP-0098-00004567", op=True),
             item("libros", "l6", "2026-09-12", -2738321.08, "EDENOR"),
             item("libros", "l7", "2026-08-31", -56243173.37, "CONCILIACION BANCOS", manual=True),
             item("libros", "l8", "2026-09-01", 56243173.37, "REVERSO BANCOS", manual=True)]
        s = C.emparejar(B, L, self.cfg, set())
        par = {tuple(sorted(x["banco"] + x["libros"])): x for x in s}
        self.assertIn(("b1", "l2"), par, "CUIT desempata dos transferencias iguales")
        self.assertIn(("b2", "l1"), par)
        self.assertIn(("b3", "b4", "l3"), par, "N-1: dos líneas de impuesto contra un renglón")
        self.assertIn(("b5", "l4"), par, "cheque depositado por número")
        self.assertIn(("b6", "l5"), par, "cheque propio debitado 21 días después")
        self.assertIn(("b8", "l6"), par, "diferencia de 3 centavos dentro de la tolerancia")
        self.assertIn(("l7", "l8"), par, "asiento de conciliación y su reverso se compensan")
        self.assertIn(("b10", "b9"), par, "débito y su anulación en el banco")
        self.assertNotIn("b7", [i for x in s for i in x["banco"]], "la comisión queda sólo en banco")
        self.assertGreater(par[("b1", "l2")]["score"], 0.7)

    def test_rechazadas_no_se_vuelven_a_sugerir(self):
        B = [item("banco", "b1", "2026-09-02", -500.0, "X")]
        L = [item("libros", "l1", "2026-09-02", -500.0, "Y")]
        self.assertEqual(len(C.emparejar(B, L, self.cfg, set())), 1)
        self.assertEqual(len(C.emparejar(B, L, self.cfg, {(frozenset(["b1"]), frozenset(["l1"]))})), 0)

    def test_reglas_y_asiento(self):
        reglas = C.reglas_activas()
        casos = {"IMPUESTO DEBITO - LEY 25413": "Impuesto ley 25.413", "Imp. Cre. Ley 25413": "Impuesto ley 25.413",
                 "INGRESOS BRUTOS SIRCREB": "Ingresos brutos", "Ing. Brutos S/ Cred": "Ingresos brutos", "Percep. Iva": "IVA",
                 "Intereses Sobre Saldos Deudores": "Intereses", "COMISION DATANET": "Comisiones y gastos", "Impuesto De Sellos": "Impuesto de sellos",
                 "TRANSF DE ROBERTO OSCAR": None}
        for t, cat in casos.items():
            r = C.categoria(t, reglas)
            self.assertEqual(r["categoria"] if r else None, cat, t)
        b = item("banco", "b", "2026-09-01", -13200.0, "COMISION EXTRACTO")
        a = C.asiento_propuesto(b, C.categoria(b["texto"], reglas), "1.1.01.02.001.004", "BANCO GALICIA")
        self.assertEqual(a["renglones"][0]["debe"], 13200.0)
        self.assertEqual(a["renglones"][1]["cod"], "1.1.01.02.001.004")
        self.assertEqual(a["renglones"][1]["haber"], 13200.0)


class TestMapeo(unittest.TestCase):
    def test_propuesta(self):
        erp = [{"erp_id": "3-1", "bcra": "007", "moneda": "ARS", "numero": "303-0", "idcuenta": 110102001004, "cod": "1.1.01.02.001.004", "cuenta_desc": "BANCO GALICIA VILLEGAS 303-0"},
               {"erp_id": "84-1", "bcra": "007", "moneda": "USD", "numero": "9750037-8  296-9", "idcuenta": 110102002001, "cod": "1.1.01.02.002.001", "cuenta_desc": "GALICIA U$S"},
               {"erp_id": "2-1", "bcra": "011", "moneda": "ARS", "numero": "211194/80", "idcuenta": 110102001003, "cod": "1.1.01.02.001.003", "cuenta_desc": "NACION"}]
        self.assertEqual(D.proponer({"banco": "007", "moneda": "ARS", "numero": "0000303000"}, erp)["erp_id"], "3-1")
        self.assertEqual(D.proponer({"banco": "007", "moneda": "USD", "numero": "000097500378"}, erp)["erp_id"], "84-1")
        self.assertEqual(D.proponer({"banco": "011", "moneda": "ARS", "numero": "4211194800"}, erp)["erp_id"], "2-1")
        self.assertIsNone(D.proponer({"banco": "285", "moneda": "ARS", "numero": "99"}, erp))


if __name__ == "__main__":
    unittest.main()
