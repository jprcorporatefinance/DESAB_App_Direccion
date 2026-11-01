"""RONIC abierto: retorno sobre el capital NUEVO por sucursal (plaza), zona, rubro, tipo de producto y cliente, ejercicio por ejercicio.

    python -m rentabilidad.ronic_abierto        -> rentabilidad/ronic_abierto.json

Misma base que la serie de la empresa (rentabilidad.serie(): proveedores con costo como deuda, capital 59,6 M en EJ26). Cada
ejercicio, el NOPAT y el capital de la empresa se reparten entre los miembros de cada apertura, de modo que Σ miembros = empresa:

  NOPAT  = [margen de factura (venta − costo) + bonificaciones de proveedores por costo de insumos
            + resto del resultado operativo (estructura, servicios, ajustes) por venta] × (1 − t)
  capital = deudores por saldo propio del cliente (cuenta corriente, promedio de los 12 cierres de mes)
            + stock neto del crédito sin costo de proveedores por costo de insumos + bienes de uso por venta
  Combustibles: margen bruto contable de la entidad (el costo de factura trae impuestos internos).
  EJ23 en adelante, cada plaza y negocio cierra con su NOPAT y capital de rentabilidad.unidades (con sus gastos propios), y lo que
  ésta no asigna (rentas de la macro) es un miembro aparte. Antes de EJ23 no hay resultados por entidad: la estructura va por venta.
  Granos es un miembro más (venta y costo de granos de las métricas; deudores de los movimientos de granos; sin stock propio,
  como en rentabilidad.unidades).

  RONIC   = Δ NOPAT ÷ Δ capital (contra el ejercicio anterior, y a 3 años contra t − 3); sin dato si el capital cambió menos del 5 %
  Δ EVA por el capital nuevo = Δ NOPAT − WACC × Δ capital = Δ capital × (RONIC − WACC)
  Si el capital CRECE, crea valor con RONIC > WACC. Si el capital BAJA, crea valor con RONIC < WACC (se retiró capital que rendía
  menos de lo que cuesta). Por eso la lectura va por el signo del Δ EVA, no por el RONIC solo.

"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd

import config as C
import nucleo as N
from rentabilidad import AQUI, BI, T, serie

SALIDA = AQUI / "ronic_abierto.json"
EJ_DESDE = 2013
TOP_CLIENTES = 40
GRANOS = "Granos"
# zona agrícola de cada plaza, con la regla de mercado/zonas.region_de (provincia y departamento de la localidad de la plaza)
ZONA = {"Rufino": "Núcleo Sur (sur de Santa Fe)", "Teodelina": "Núcleo Sur (sur de Santa Fe)",
        "Venado Tuerto": "Núcleo Sur (sur de Santa Fe)", "Chovet": "Núcleo Sur (sur de Santa Fe)",
        "Piedritas": "Oeste de Buenos Aires", "General Villegas": "Oeste de Buenos Aires",
        "Arias": "Núcleo Norte (este de Córdoba)", "Marcos Juárez": "Núcleo Norte (este de Córdoba)",
        "Villa Dolores": "Centro y oeste de Córdoba"}
SIN_ZONA = "Canales y negocios centrales"
SIN_VENTA = "Saldos de clientes sin compras en el año"
SIN_ASIGNAR = "Rentas de la macro y diferencias (sin asignar)"


def _ej(fechas: pd.Series) -> np.ndarray:
    f = pd.to_datetime(fechas)
    return np.where(f.dt.month >= 7, f.dt.year + 1, f.dt.year)


def _lineas() -> pd.DataFrame:
    """Venta y costo de factura por ejercicio × cliente × plaza × rubro × tipo (USD)."""
    v = pd.read_pickle(N.TRABAJO / "costo" / "raw" / "ventas.pkl")
    a = pd.read_pickle(N.TRABAJO / "costo" / "raw" / "articulos.pkl")[["art", "rubro", "tipo"]].rename(columns={"tipo": "tipo_prod"})
    v = v.merge(a, on="art", how="left")
    v["ej"] = _ej(v.fecha)
    v["plaza"] = v.suc.map(C.S2P).fillna(v.suc.map({C.SUC_COMBUSTIBLES: "Combustibles"})).fillna("Otras sucursales")
    v["rubro"] = v.rubro.fillna("SIN RUBRO").str.title()
    v["tipo"] = v.tipo_prod.fillna("SIN TIPO").str.title()
    return v.groupby(["ej", "idcli", "plaza", "rubro", "tipo"], as_index=False).agg(venta=("usd", "sum"), costo=("costo_erp", "sum"))


def _deudores() -> tuple[pd.DataFrame, pd.Series]:
    """Saldo promedio de cuenta corriente por ejercicio y cliente (insumos) y de granos (todos los clientes), USD."""
    m = pd.read_csv(BI / "raw" / "costo" / "ctacte_movs.csv.gz", sep=";", usecols=["f_mov", "id_cliente", "imp_usd", "es_granos"])
    m["ym"] = m.f_mov.str[:7]
    out = {}
    for g, d in m.groupby(m.es_granos.astype(int)):
        p = d.pivot_table(index="ym", columns="id_cliente", values="imp_usd", aggfunc="sum").fillna(0.0).sort_index()
        p = p.reindex(pd.period_range(p.index.min(), p.index.max(), freq="M").astype(str)).fillna(0.0).cumsum()
        p["ej"] = _ej(pd.Series(p.index + "-01", index=p.index))
        out[g] = p.groupby("ej").mean().clip(lower=0.0)
    ins = out[0].stack().rename("deu").reset_index().rename(columns={"level_1": "idcli", "id_cliente": "idcli"})
    gra = out.get(1, pd.DataFrame()).sum(axis=1) if 1 in out else pd.Series(dtype=float)
    return ins, gra


def _nombres() -> dict:
    p = N.TRABAJO / "comercial" / "raw" / "clientes.pkl"
    if not p.exists():
        return {}
    c = pd.read_pickle(p)
    return {int(r.cli): str(r.nombre).strip().title() for r in c.itertuples()}


def _entidades() -> dict:
    """NOPAT y capital de cada plaza y negocio (USD) por ejercicio, con sus gastos propios: rentabilidad.unidades (EJ23 en adelante)."""
    from rentabilidad import unidades
    return {e["ej"]: {p["entidad"]: p for u in e["unidades"] for p in u["plazas"]} for e in unidades()["ejercicios"]}


def calcular() -> dict:
    S = {f["ej"]: f for f in serie()["filas"]}
    E = _entidades()
    # margen contable de combustibles: el costo de factura trae impuestos internos y da margen negativo
    MC = {e: z["Combustibles"]["margen_bruto"] / z["Combustibles"]["ventas"] for e, z in E.items() if z.get("Combustibles", {}).get("ventas")}
    A = pd.read_csv(BI / "metricas" / "metricas_anuales.csv", sep=";", index_col=0)
    L = _lineas()
    D, DG = _deudores()
    nom = _nombres()
    # plaza principal de cada cliente (la de más venta histórica): ahí queda el saldo de un año en que no compró
    pp = L.groupby(["idcli", "plaza"]).venta.sum().reset_index().sort_values("venta").groupby("idcli").plaza.last()
    ejs = [e for e in sorted(S) if e >= EJ_DESDE and e in A.index and S[e].get("K", 0) > 0.5 and e in set(L.ej)]
    filas = []          # una fila por ejercicio × cliente × plaza × rubro × tipo, con su NOPAT y capital asignados (M USD)
    empresa = []
    for e in ejs:
        f, a = S[e], A.loc[e]
        l = L[L.ej == e].copy()
        if MC:
            cmb = l.rubro == "Combustibles"
            l.loc[cmb, "costo"] = l.loc[cmb, "venta"] * (1 - MC.get(e, MC[min(MC)]))
        g = pd.DataFrame([{"ej": e, "idcli": -1, "plaza": GRANOS, "rubro": GRANOS, "tipo": GRANOS,
                           "venta": float(a.ventas_granos) * 1e6, "costo": float(a.costo_granos) * 1e6}])
        V = l.venta.sum() + g.venta.sum()
        Ci = l.costo.clip(lower=0).sum() or 1.0
        P = f["nopat"] / (1 - T) * 1e6                                   # resultado operativo antes de impuestos (base serie)
        bon = float(a.bonificaciones) * 1e6
        resto = P - (l.venta - l.costo).sum() - (g.venta - g.costo).sum() - bon
        # deudores: insumos por saldo propio del cliente, repartido en sus renglones por su venta del año; granos por su saldo
        d = D[D.ej == e].set_index("idcli").deu
        vc = l.groupby("idcli").venta.transform("sum")
        l["d_bruto"] = l.idcli.map(d).fillna(0.0) * np.where(vc > 0, l.venta.clip(lower=0) / vc.where(vc > 0, 1), 0)
        # clientes con saldo y sin compras en el año: fila propia en su plaza principal, para no perder su capital
        sin = d[~d.index.isin(l.idcli.unique()) & (d > 0)]
        if len(sin):
            l = pd.concat([l, pd.DataFrame({"ej": e, "idcli": sin.index, "plaza": sin.index.map(pp).fillna("Otras sucursales"),
                                            "rubro": SIN_VENTA, "tipo": SIN_VENTA, "venta": 0.0, "costo": 0.0, "d_bruto": sin.values})])
        g["d_bruto"] = float(DG.get(e, 0.0))
        x = pd.concat([l, g], ignore_index=True)
        Kt, deu, bu = f["K"] * 1e6, float(a.deudores) * 1e6, float(a.bienes_uso) * 1e6
        stock_neto = Kt - deu - bu                                       # stock − crédito sin costo de proveedores (cierra con K)
        db = x.d_bruto.sum() or 1.0
        ci = np.where(x.rubro == GRANOS, 0.0, x.costo.clip(lower=0)) / Ci
        x["nopat"] = ((x.venta - x.costo) + bon * ci + resto * x.venta / V) * (1 - T)
        x["capital"] = deu * x.d_bruto / db + stock_neto * ci + bu * x.venta / V
        # EJ23 en adelante: cada plaza y negocio cierra con su NOPAT y capital de la plataforma (gastos propios); dentro de cada uno se
        # reparte con las claves de arriba. Lo que la plataforma no asigna (rentas de la macro) queda como miembro propio.
        z = E.get(e)
        if z:
            for ent, q in x.groupby("plaza"):
                if ent not in z:
                    continue
                ve = q.venta.clip(lower=0).sum() or 1.0
                x.loc[q.index, "nopat"] += (z[ent]["nopat"] - q.nopat.sum()) * q.venta.clip(lower=0) / ve
                kq = q.capital.sum()
                x.loc[q.index, "capital"] = (q.capital * z[ent]["capital"] / kq if kq > 1 else
                                             q.capital + (z[ent]["capital"] - kq) * q.venta.clip(lower=0) / ve)
            x = pd.concat([x, pd.DataFrame([{"ej": e, "idcli": -2, "plaza": SIN_ASIGNAR, "rubro": SIN_ASIGNAR, "tipo": SIN_ASIGNAR, "venta": 0.0,
                                             "nopat": f["nopat"] * 1e6 - x.nopat.sum(), "capital": Kt - x.capital.sum()}])], ignore_index=True)
        x[["venta", "nopat", "capital"]] /= 1e6
        x["zona"] = x.plaza.map(ZONA).fillna(SIN_ZONA).where(x.plaza != SIN_ASIGNAR, SIN_ASIGNAR)
        filas.append(x[["ej", "idcli", "plaza", "zona", "rubro", "tipo", "venta", "nopat", "capital"]])
        empresa.append({"ej": e, "ventas": f["ventas"], "nopat": f["nopat"], "K": f["K"], "wacc": f["wacc"], "roic": f["roic"], "eva": f["eva"],
                        "check_nopat": float(x.nopat.sum()), "check_K": float(x.capital.sum()), "anclado": bool(z)})
    X = pd.concat(filas, ignore_index=True)
    W = {r["ej"]: r["wacc"] for r in empresa}
    anc = {r["ej"]: r["anclado"] for r in empresa}
    # clientes: los TOP por capital promedio de los últimos 3 ejercicios; el resto se agrupa
    ult = X[(X.ej >= ejs[-1] - 2) & (X.idcli > 0)].groupby("idcli").capital.sum().sort_values(ascending=False)
    top = set(ult.index[:TOP_CLIENTES])
    X["cliente"] = np.where(X.idcli == -1, GRANOS, np.where(X.idcli == -2, SIN_ASIGNAR, np.where(X.idcli.isin(top), X.idcli.map(lambda c: nom.get(int(c), f"Cliente {int(c)}")),
                                                             "Resto de clientes")))
    dims = {"plaza": "Sucursal (plaza)", "zona": "Zona", "rubro": "Rubro", "tipo": "Tipo de producto", "cliente": "Cliente"}
    out = {}
    for dcol in dims:
        G = X.groupby([dcol, "ej"])[["venta", "nopat", "capital"]].sum()
        miembros = []
        for mbr, q in G.groupby(level=0):
            q = q.droplevel(0).reindex(ejs)
            if q.capital.abs().max() < 0.05 and q.venta.abs().max() < 0.1:
                continue                                                 # sucursales sin volumen: ruido
            sin_k = mbr in (SIN_VENTA, SIN_ASIGNAR)                      # sin NOPAT o sin capital propio: el RONIC no significa nada
            # un miembro que aparece trae todo su capital como capital nuevo; uno que desaparece lo retira: así Σ miembros = empresa
            act = q.notna().any(axis=1)
            q = q.fillna(0.0)
            serie_m = []
            for i, e in enumerate(ejs):
                if not (act[e] or any(i >= n and act[ejs[i - n]] for n in (1, 3))):
                    serie_m.append({"ej": e}); continue
                r = q.loc[e]
                o = {"ej": e, "venta": r.venta, "nopat": r.nopat, "capital": r.capital,
                     "roic": r.nopat / r.capital if r.capital > 0.05 else None, "eva": r.nopat - W[e] * r.capital}
                for n, k in ((1, ""), (3, "3")):
                    if i >= n and (act[e] or act[ejs[i - n]]):
                        a0 = q.loc[ejs[i - n]]
                        dK, dN = r.capital - a0.capital, r.nopat - a0.nopat
                        base = max(abs(r.capital), abs(a0.capital))
                        o["dK" + k], o["dN" + k] = dK, dN
                        o["ronic" + k] = dN / dK if not sin_k and base > 0.05 and abs(dK) > 0.05 * base else None
                        o["deva" + k] = dN - W[e] * dK
                        if anc[e] != anc[ejs[i - n]]:
                            o["mixto" + k] = True                        # compara estructura por venta (antes de EJ23) con gastos propios
                serie_m.append(o)
            peso = float(q.capital.fillna(0).iloc[-3:].sum())
            miembros.append({"nombre": str(mbr), "peso": peso, "serie": serie_m})
        miembros.sort(key=lambda z: (z["nombre"] in ("Resto de clientes", SIN_VENTA, GRANOS, SIN_ASIGNAR), -z["peso"]))
        out[dcol] = {"titulo": dims[dcol], "miembros": miembros}
    return N.limpio({"generado": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"), "ejercicios": ejs, "empresa": empresa, "dimensiones": out,
                     "n_clientes": int(X[X.idcli > 0].idcli.nunique()), "top_clientes": TOP_CLIENTES, "metodo": __doc__})


if __name__ == "__main__":
    r = calcular()
    SALIDA.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    for z in r["empresa"]:
        print(z["ej"], round(z["nopat"], 3), round(z["check_nopat"], 3), round(z["K"], 2), round(z["check_K"], 2))
    print("→", SALIDA)
