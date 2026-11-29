"""Verificación: cada fórmula contra el ejemplo numérico de su libro, y pruebas del control de unidades.

    python -m grafo_conocimiento.verificar      (desde DESAB_plataforma)

Estados:
  OK               el resultado, redondeado como lo imprime el libro, coincide;
  OK en cadena     con los datos redondeados que imprime el libro no da, pero sí con el valor sin redondear del paso anterior
                   (el libro arrastró el decimal);
  a revisar        no da ni de una forma ni de la otra: hay un error en el libro, en la ficha o en la fórmula;
  sin ejemplo      el libro no trae un ejemplo numérico de esa fórmula.
"""
from __future__ import annotations

import json
import pathlib
import sys
from datetime import datetime

if __package__ in (None, ""):
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
    __package__ = "grafo_conocimiento"

from .motor import AQUI, DOMINIOS, ErrorUnidades, Formula, cargar_dominios, cargar_fichas, control_magnitud, formulas  # noqa: E402

SAL = AQUI / "salidas"


def _cita(c, libros):
    if not c:
        return ""
    if "fuente" in c:
        return c["fuente"]
    lib = libros.get(c.get("libro"), {})
    return f"{lib.get('autor', '').split()[-1]}, {lib.get('titulo', '')} · DOC {c.get('doc')} p. {c.get('pag')}" + (f" · {c['ref']}" if c.get("ref") else "")


def correr(dominio="costo_capital"):
    propias = cargar_fichas(AQUI / "fichas" / DOMINIOS[dominio][0])
    fichas, _ = cargar_dominios(list(dict.fromkeys(["costo_capital", dominio])))      # las tablas de Damodaran sirven a los dos dominios
    F = formulas(fichas)
    libros = fichas["libros"]
    ids = {f["id"] for f in propias["formulas"]}
    ejemplos = {e["id"]: (f, e) for f in fichas["formulas"] if f["id"] in ids for e in f.get("ejemplos", [])}
    res = {}

    def evaluar(eid, cadena=False):
        f, e = ejemplos[eid]
        kw = dict(e["entradas"])
        for var, otro in (e.get("entradas_de") or {}).items():
            kw[var] = resultado(otro)["valor_cadena"]
        if cadena:
            for var, otro in (e.get("entradas_de_cadena") or {}).items():
                kw[var] = resultado(otro)["valor_cadena"]
        return F[f["id"]](**kw), kw

    def resultado(eid):
        if eid in res:
            return res[eid]
        f, e = ejemplos[eid]
        (v, extra), kw = evaluar(eid)
        (vc, extra_c), kwc = evaluar(eid, cadena=True) if e.get("entradas_de_cadena") else ((v, extra), kw)
        tol = 0.5 * 10 ** (-e["decimales"]) * (1 + 1e-9) + 1e-12
        esperado = e.get("esperado")
        if isinstance(v, str):
            v = vc = extra.get("rating", v) and v
        ok_num = esperado is None or abs(v - esperado) <= tol
        ok_num_c = esperado is None or abs(vc - esperado) <= tol
        ok_rat = e.get("esperado_rating") is None or extra.get("rating") == e["esperado_rating"]
        ok_rat_c = e.get("esperado_rating") is None or extra_c.get("rating") == e["esperado_rating"]
        estado = "OK" if ok_num and ok_rat else ("OK en cadena" if ok_num_c and ok_rat_c else "a revisar")
        if esperado is None and e.get("esperado_rating") is None:
            estado = "paso intermedio"
        unid = f["salida"]["unidad"]
        res[eid] = {"formula": f["id"], "autor": f["autor"], "ejemplo": eid, "expresion": f.get("expresion") or f.get("expresion_texto"),
                    "entradas": kw, "esperado": esperado, "esperado_rating": e.get("esperado_rating"), "decimales": e["decimales"],
                    "valor": v, "valor_cadena": vc, "rating": extra.get("rating"), "diferencia": None if esperado is None else v - esperado,
                    "unidad": unid, "estado": estado, "cita": _cita(e.get("cita"), libros), "nota": e.get("nota")}
        return res[eid]

    for eid in ejemplos:
        resultado(eid)
    filas = list(res.values())
    for f in propias["formulas"]:
        if not f.get("ejemplos"):
            filas.append({"formula": f["id"], "autor": f["autor"], "ejemplo": "—", "expresion": f.get("expresion"), "estado": "sin ejemplo",
                          "cita": _cita((f.get("cita") or [None])[0], libros), "nota": f.get("nota", "el libro no trae un ejemplo numérico; se verifica con DESAB"), "unidad": f["salida"]["unidad"]})
    unidades = pruebas_unidades(fichas)
    filas = [x for x in filas if x["estado"] != "paso intermedio"] + [x for x in filas if x["estado"] == "paso intermedio"]
    return {"generado": datetime.now().isoformat(timespec="seconds"), "dominio": dominio, "filas": filas, "unidades": unidades,
            "resumen": {k: sum(1 for x in filas if x["estado"] == k) for k in ("OK", "OK en cadena", "a revisar", "sin ejemplo")},
            "formulas_con_dimension_ok": sum(1 for f in propias["formulas"] if F[f["id"]].dim_ok), "formulas": len(propias["formulas"])}


def pruebas_unidades(fichas):
    """El control tiene que aceptar las fórmulas buenas (ya pasó al cargarlas) y rechazar las mal armadas."""
    malas = [
        ("tasa + veces", {"id": "mala1", "expresion": "ke + DE", "salida": {"simbolo": "x", "unidad": "tasa"}, "variables": {"ke": {"unidad": "tasa"}, "DE": {"unidad": "veces"}}}),
        ("monto + días", {"id": "mala2", "expresion": "ventas + dias", "salida": {"simbolo": "x", "unidad": "monto"}, "variables": {"ventas": {"unidad": "monto"}, "dias": {"unidad": "dias"}}}),
        ("1 + tasa sin declararlo factor", {"id": "mala3", "expresion": "(1 + k)*(1 + p) - 1", "salida": {"simbolo": "x", "unidad": "tasa"}, "variables": {"k": {"unidad": "tasa"}, "p": {"unidad": "tasa"}}}),
        ("salida declarada mal (cobertura como tasa)", {"id": "mala4", "expresion": "ebit/intereses", "salida": {"simbolo": "x", "unidad": "tasa"}, "variables": {"ebit": {"unidad": "monto"}, "intereses": {"unidad": "monto"}}}),
        ("capital de trabajo sin pasar días a años", {"id": "mala5", "expresion": "ventas*dias + stock", "salida": {"simbolo": "x", "unidad": "monto"}, "variables": {"ventas": {"unidad": "monto"}, "dias": {"unidad": "dias"}, "stock": {"unidad": "monto"}}}),
    ]
    buenas = [
        ("capital de trabajo con días/365", {"id": "buena1", "expresion": "ventas*dias/anio + stock", "salida": {"simbolo": "x", "unidad": "monto"}, "variables": {"ventas": {"unidad": "monto"}, "dias": {"unidad": "dias"}, "anio": {"unidad": "dias"}, "stock": {"unidad": "monto"}}}),
    ]
    out = []
    for nombre, ficha in malas:
        try:
            Formula(ficha, fichas)
            out.append({"prueba": nombre, "esperado": "rechazar", "resultado": "aceptó", "ok": False, "mensaje": ""})
        except ErrorUnidades as e:
            out.append({"prueba": nombre, "esperado": "rechazar", "resultado": "rechazó", "ok": True, "mensaje": str(e)})
    for nombre, ficha in buenas:
        try:
            Formula(ficha, fichas)
            out.append({"prueba": nombre, "esperado": "aceptar", "resultado": "aceptó", "ok": True, "mensaje": ""})
        except ErrorUnidades as e:
            out.append({"prueba": nombre, "esperado": "aceptar", "resultado": "rechazó", "ok": False, "mensaje": str(e)})
    for nombre, (n, x, u) in [("Ku cargado en puntos", ("ku", 17.72, "tasa")), ("R² cargado en %", ("r2", 47.7, "prop")), ("Ku en tanto por uno", ("ku", 0.1772, "tasa"))]:
        m = control_magnitud(n, x, u)
        esperado = "aceptar" if x < 1 else "rechazar"
        out.append({"prueba": nombre, "esperado": esperado, "resultado": "rechazó" if m else "aceptó", "ok": (m is None) == (esperado == "aceptar"), "mensaje": m or ""})
    return out


def _pct(x, u, d=2):
    if x is None:
        return "—"
    if isinstance(x, str):
        return x
    if u == "tasa":
        return f"{x*100:.{d}f} %".replace(".", ",")
    return f"{x:.4f}".replace(".", ",")


def escribir(R):
    SAL.mkdir(exist_ok=True)
    suf = "" if R.get("dominio", "costo_capital") == "costo_capital" else "_" + R["dominio"]
    (SAL / f"tabla_verificacion{suf}.json").write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    L = [f"# Tabla de verificación · {R.get('dominio', 'costo_capital').replace('_', ' ')} · fórmulas contra los ejemplos de los libros", "",
         f"Generada {R['generado']} por `verificar.py`. {R['formulas']} fórmulas, todas con control de unidades aprobado.", "",
         "Resumen: " + " · ".join(f"{k}: {v}" for k, v in R["resumen"].items()), "",
         "| Fórmula | Autor | Ejemplo del libro | Esperado | Resultado | Estado | Cita |", "|---|---|---|---|---|---|---|"]
    for x in R["filas"]:
        if x["estado"] == "paso intermedio":
            continue
        if x["estado"] == "sin ejemplo":
            L.append(f"| `{x['formula']}` | {x['autor']} | — | — | — | sin ejemplo | {x['cita']} |")
            continue
        u, d = x["unidad"], max(0, x["decimales"] - 2) if x["unidad"] == "tasa" else x["decimales"]
        esp = (_pct(x["esperado"], u, d) if x["esperado"] is not None else "") + (f" {x['esperado_rating']}" if x.get("esperado_rating") else "")
        val = _pct(x["valor"], u, d + 1) + (f" {x['rating']}" if x.get("rating") else "")
        if x["estado"] == "OK en cadena":
            val += f" (en cadena {_pct(x['valor_cadena'], u, d + 1)})"
        L.append(f"| `{x['formula']}` | {x['autor']} | {x['ejemplo']} | {esp} | {val} | **{x['estado']}** | {x['cita']} |")
    revisar = [x for x in R["filas"] if x["estado"] in ("a revisar", "OK en cadena")]
    if revisar:
        L += ["", "## Casos que no dan con los datos impresos", ""]
        for x in revisar:
            L.append(f"- **{x['ejemplo']}** ({x['estado']}): el libro dice {_pct(x['esperado'], x['unidad'], 2)}, la fórmula da {_pct(x['valor'], x['unidad'], 3)}"
                     + (f" y en cadena {_pct(x['valor_cadena'], x['unidad'], 3)}" if x['valor_cadena'] != x['valor'] else "") + f". {x['cita']}.")
    L += ["", "## Control de unidades", "", "| Prueba | Esperado | Resultado | OK | Mensaje |", "|---|---|---|---|---|"]
    for u in R["unidades"]:
        L.append(f"| {u['prueba']} | {u['esperado']} | {u['resultado']} | {'sí' if u['ok'] else 'NO'} | {u['mensaje']} |")
    (SAL / f"tabla_verificacion{suf}.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    for dom in (sys.argv[1:] or list(DOMINIOS)):
        R = correr(dom)
        escribir(R)
        print(dom, json.dumps(R["resumen"], ensure_ascii=False), "· unidades:", sum(u["ok"] for u in R["unidades"]), "/", len(R["unidades"]))
        for x in R["filas"]:
            if x["estado"] not in ("OK", "sin ejemplo", "paso intermedio"):
                print(f"  {x['estado']:13s} {x['ejemplo']}: esperado {x['esperado']} {x.get('esperado_rating') or ''} valor {x['valor']} {x.get('rating') or ''}")
