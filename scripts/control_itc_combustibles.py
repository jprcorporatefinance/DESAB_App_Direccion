# -*- coding: utf-8 -*-
"""Control del impuesto a los combustibles (ITC/IDC) en el costo del gasoil. Correr con la VPN y acceso a la base:

    python scripts/control_itc_combustibles.py

1) Busca en compras, comprasitems, cbtes y cbtesitems las columnas de impuestos internos / combustibles (ITC, IDC, ICL).
2) Suma, por mes del EJ26 y EJ27, neto e impuestos de las compras de combustible (rubro COMBUSTIBLES) y de las ventas.
3) Trae los movimientos contables de «Existencia combustibles ITC/IDC» (1.1.04.06.001.002), «Compras combustibles»
   (5.1.01.04.005) y «Costos combustibles» (5.1.09.10).
Deja todo en datos/costo/control_itc.xlsx. Responde: ¿el ITC/IDC lo paga DESAB y no lo traslada (es costo) o se traslada al cliente?
"""
import pathlib, sys
import pandas as pd
AQUI = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI))
from db import conectar

PAT = ("%mp%nt%", "%ITC%", "%IDC%", "%ICL%", "%ombust%", "%Internos%")
cn = conectar()
q = lambda s: pd.read_sql(s, cn)
cols = q("SELECT TABLE_NAME t, COLUMN_NAME c FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME IN "
         "('compras','comprasitems','cbtes','cbtesitems') AND (" + " OR ".join(f"COLUMN_NAME LIKE '{p}'" for p in PAT) + ")")
print(cols.to_string())
fuel = "(SELECT a.Codigo FROM articulos a JOIN producto p ON p.Codigo=a.CodigoProducto JOIN subtipo s ON s.Codigo=p.CodigoSubTipo " \
       "JOIN tipo t ON t.Codigo=s.CodigoTipo JOIN rubros r ON r.Codigo=t.CodigoRubro WHERE TRIM(r.Descripcion)='COMBUSTIBLES')"
out = {"columnas": cols}
ci = [c for t, c in cols.values if t == "comprasitems"]; vi = [c for t, c in cols.values if t == "cbtesitems"]
out["compras"] = q("SELECT DATE_FORMAT(ci.Fecha,'%Y-%m') mes, SUM(ci.Cantidad) litros, SUM(ci.Importe_Neto) neto_ars" +
                   "".join(f", SUM(ci.`{c}`) `{c}`" for c in ci) +
                   f" FROM comprasitems ci JOIN compras c ON c.idtransaccion=ci.IdTransaccion WHERE c.IdStatus<>0 AND ci.Fecha>='2025-07-01' AND ci.IdProducto IN {fuel} GROUP BY 1")
out["ventas"] = q("SELECT DATE_FORMAT(i.Fecha,'%Y-%m') mes, SUM(i.Cantidad) litros, SUM(i.ImporteNeto) neto_ars, SUM(i.Cantidad*i.Costo) costo_sistema" +
                  "".join(f", SUM(i.`{c}`) `{c}`" for c in vi) +
                  f" FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion WHERE c.IDStatus IN (2,4) AND i.Fecha>='2025-07-01' AND i.IdArticulo IN {fuel} GROUP BY 1")
out["contable"] = q("SELECT DATE_FORMAT(i.Fecha,'%Y-%m') mes, CAST(i.IdCuenta AS CHAR) cuenta, SUM(i.Debe-i.Haber) ars, SUM(i.ImporteM2DB-i.ImporteM2CR) usd "
                    "FROM asientos_items i JOIN asientos a ON a.Id=i.IdAsiento WHERE a.IdStatus<>0 AND i.Fecha>='2025-07-01' AND "
                    "(CAST(i.IdCuenta AS CHAR) LIKE '110406001002%' OR CAST(i.IdCuenta AS CHAR) LIKE '510104005%' OR CAST(i.IdCuenta AS CHAR) LIKE '510910%') GROUP BY 1,2")
cn.close()
dst = AQUI / "datos" / "costo" / "control_itc.xlsx"
with pd.ExcelWriter(dst) as w:
    for k, d in out.items(): d.to_excel(w, sheet_name=k, index=False)
print("listo:", dst)
