"""Grafo de conocimiento ejecutable · piloto costo de capital (28/11/2026).

Capas:
  1. fichas tipadas con cita (fichas/costo_capital.json): concepto, fórmula, parámetro, restricción, relación, regla de elección;
  2. capa ejecutable: cada fórmula es una expresión SymPy (o una función de Python cuando es una tabla) y se compila a función;
  3. grafo (fichas/grafo_wacc.json): nodos de dato + aplicaciones de fórmulas; el orden de cálculo sale solo (orden topológico);
  4. control de unidades: álgebra de dimensiones sobre el árbol de SymPy (% contra veces, montos contra días) y control de magnitud;
  5. restricciones evaluadas después de cada recálculo.

Uso:
    from grafo_conocimiento.motor import Grafo
    g = Grafo(); g.cargar({...}); g.calcular()
    g.fijar("embi", 0.08)  -> recalcula sólo lo que depende del EMBI y devuelve qué cambió y qué restricciones se violan
"""
from __future__ import annotations

import ast
import inspect
import json
import pathlib
from graphlib import TopologicalSorter

import sympy as sp

AQUI = pathlib.Path(__file__).parent
F_FICHAS = AQUI / "fichas" / "costo_capital.json"
F_GRAFO = AQUI / "fichas" / "grafo_wacc.json"
DOMINIOS = {"costo_capital": ("costo_capital.json", "grafo_wacc.json"), "solvencia": ("solvencia.json", "grafo_solvencia.json"),
            "valor": ("valor.json", "grafo_valor.json"), "cfroi": ("cfroi.json", "grafo_cfroi.json"), "deuda": ("deuda.json", "grafo_deuda.json"),
            "manipulacion": ("manipulacion.json", "grafo_manipulacion.json"), "finanzas": ("finanzas.json", "grafo_finanzas.json")}

# ------------------------------------------------------------------ unidades
# tasa = tanto por uno por año; prop/coef/veces/puntaje = adimensionales con nombre; monto = M USD; dias = días;
# anios = años (la inversa de una tasa: r·T es adimensional); vol = volatilidad anual (σ²·T es adimensional);
# flujo = M USD por año (NOPAT, EVA, flujo libre): flujo / tasa = monto (perpetuidad) y monto × tasa = flujo (cargo por capital).
DIM = {"tasa": {"tasa": 1}, "monto": {"USD": 1}, "flujo": {"USD": 1, "tasa": 1}, "dias": {"dia": 1}, "anios": {"tasa": -1}, "vol": {"tasa": 0.5},
       "prop": {}, "coef": {}, "veces": {}, "puntaje": {}, "texto": None, "tabla": None, "lista": None}


class ErrorUnidades(ValueError):
    pass


def _limpio(d):
    return {k: v for k, v in d.items() if v}


def _mul(a, b, n=1):
    out = dict(a)
    for k, v in b.items():
        out[k] = out.get(k, 0) + n * v
    return _limpio(out)


def _fmt_dim(d):
    return "adimensional" if not d else "·".join(f"{k}^{v}" if v != 1 else k for k, v in d.items())


def dimension(expr, unidades: dict, factor=False):
    """Dimensión de una expresión SymPy. Suma de cosas distintas = error. Con factor=True se admite 1 + tasa (factor de capitalización)."""
    if expr.is_Symbol:
        u = unidades[str(expr)]
        if DIM.get(u) is None:
            raise ErrorUnidades(f"«{expr}» es {u}: no entra en una cuenta")
        return DIM[u]
    if expr.is_Number:
        return {}
    if expr.is_Add:
        dims = [(a, dimension(a, unidades, factor)) for a in expr.args]
        nonum = [d for a, d in dims if not a.is_Number]
        hay_num = any(a.is_Number for a, _ in dims)
        base = nonum[0] if nonum else {}
        for a, d in dims:
            if a.is_Number:
                continue
            if d != base:
                raise ErrorUnidades(f"suma de unidades distintas: {_fmt_dim(base)} + {_fmt_dim(d)} en «{expr}»")
        if hay_num and base:
            if factor and base == {"tasa": 1}:
                return {}
            raise ErrorUnidades(f"número puro sumado a {_fmt_dim(base)} en «{expr}»")
        return base
    if expr.is_Mul:
        d = {}
        for a in expr.args:
            d = _mul(d, dimension(a, unidades, factor))
        return d
    if expr.is_Pow:
        b, e = expr.args
        if not e.is_Number:
            if dimension(e, unidades, factor):
                raise ErrorUnidades(f"exponente con unidad en «{expr}»")
            if dimension(b, unidades, factor):
                raise ErrorUnidades(f"base con unidad y exponente simbólico en «{expr}»")
            return {}
        return _mul({}, dimension(b, unidades, factor), float(e) if not e.is_Integer else int(e))
    if expr.func in (sp.Abs, sp.Max, sp.Min):
        return dimension(expr.args[0], unidades, factor)
    if expr.func in (sp.log, sp.exp, sp.erf):
        d = dimension(expr.args[0], unidades, factor)
        if d:
            raise ErrorUnidades(f"{expr.func.__name__} de algo con unidad ({_fmt_dim(d)}) en «{expr}»")
        return {}
    raise ErrorUnidades(f"no sé la unidad de «{expr.func.__name__}»")


def control_magnitud(nombre, valor, unidad):
    """Detecta el error típico: una tasa cargada en puntos (17,72) en vez de tanto por uno (0,1772)."""
    if valor is None or isinstance(valor, (str, list, dict)):
        return None
    if unidad == "tasa" and abs(valor) > 1:
        return f"«{nombre}» = {valor}: una tasa en tanto por uno no pasa de 1; ¿se cargó en puntos (% como número)?"
    if unidad == "prop" and not (-1.5 <= valor <= 1.5):
        return f"«{nombre}» = {valor}: una proporción va entre 0 y 1"
    if unidad == "dias" and not (0 <= valor <= 1000):
        return f"«{nombre}» = {valor}: fuera de rango para días"
    return None


# ------------------------------------------------------------------ funciones de Python (fórmulas que son tablas o listas)
def beta_ponderada(betas, caps):
    tot = sum(caps)
    return sum(b * c for b, c in zip(betas, caps)) / tot


TABLAS = {"grandes_2024": "damodaran.tabla_grandes_2024", "chicas_2000": "damodaran.tabla_chicas_2000"}


def _tabla(fichas, nombre):
    clave = TABLAS.get(nombre, nombre)
    return next(p for p in fichas["parametros"] if p["id"] == clave)["valor"]


def bre_altman(z, fichas=None, tabla="altman.bre_2013"):
    """Altman: grado equivalente por la mediana del Z″ de cada calificación (regla de la app: el primer grado cuya mediana no supera el Z″)."""
    for grado, mediana in _tabla(fichas, tabla):
        if z >= mediana:
            return grado, {"rating": grado, "mediana": mediana}
    return "CC/D", {"rating": "CC/D", "mediana": None}


def bre_mas_cercano(z, fichas=None, tabla="altman.bre_2013"):
    """Variante: el grado cuya mediana está más cerca del Z″."""
    grado, mediana = min(_tabla(fichas, tabla), key=lambda g: abs(z - g[1]))
    return grado, {"rating": grado, "mediana": mediana}


def mortalidad_acumulada(marginales):
    """Altman: CMR(t) = 1 − Π (1 − MMR)."""
    p = 1.0
    for m in marginales:
        p *= 1 - m
    return 1 - p


def _grado_base(rating):
    g = rating.split("/")[0].replace("+", "").replace("-", "")
    return g


def pd_grado(rating, anio, fichas=None):
    """PD acumulada del grado a 1 o 5 años (mortalidad de Altman por calificación original). Sobre BBB se usa BBB como techo."""
    t = _tabla(fichas, "altman.mortalidad_1971_2017")
    g = _grado_base(rating)
    techo = g in ("AAA", "AA", "A")
    if g in ("CC", "C", "D"):
        return 1.0, {"grado": g, "nota": "default"}
    g = "BBB" if techo else g
    return t[g][str(int(anio))], {"grado": g, "techo_bbb": techo}


def rating_a_spread(rating, tabla, fichas=None):
    """Lleva un grado de Altman a la tabla de spreads de Damodaran (BB− → B+, el más conservador de los dos vecinos)."""
    m = {"AAA/AA+": "AAA", "AA/AA-": "AA", "BBB+": "BBB", "BBB-": "BBB", "BB-": "B+", "CCC+": "CCC", "CCC-": "CCC", "CC/D": "D"}
    r = m.get(rating, rating)
    for _, g, spread in _tabla(fichas, tabla):
        if g == r:
            return spread, {"rating_damodaran": r}
    raise ValueError(f"grado {rating} sin spread")


def rating_sintetico(icr, tabla, fichas=None):
    for minimo, rating, spread in _tabla(fichas, tabla):
        if icr >= minimo:
            return spread, {"rating": rating, "tabla": tabla}
    raise ValueError("tabla de rating vacía")


def cfroi_tir(A, gcf, nda, L):
    """Madden: CFROI = TIR real que iguala los activos brutos con L flujos brutos constantes y la liberación de los no depreciables.
    0 = −A + gcf·[1 − (1+c)^−L]/c + nda/(1+c)^L. Se resuelve por bisección entre −50 % y 100 %."""
    L = int(round(L))
    ann = lambda r: (1 - (1 + r) ** -L) / r if abs(r) > 1e-12 else L  # noqa: E731
    f = lambda c: -A + gcf * ann(c) + nda / (1 + c) ** L  # noqa: E731
    lo, hi = -0.5, 1.0
    if f(lo) < 0 or f(hi) > 0:
        return None
    for _ in range(200):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if f(m) > 0 else (lo, m)
    return (lo + hi) / 2


PY = {"cfroi_tir": cfroi_tir, "beta_ponderada": beta_ponderada, "rating_sintetico": rating_sintetico, "bre_altman": bre_altman, "bre_mas_cercano": bre_mas_cercano,
      "mortalidad_acumulada": mortalidad_acumulada, "pd_grado": pd_grado, "rating_a_spread": rating_a_spread}


# ------------------------------------------------------------------ fórmula ejecutable
class Formula:
    def __init__(self, ficha: dict, fichas: dict):
        self.ficha, self.fichas = ficha, fichas
        self.id = ficha["id"]
        self.salida = ficha["salida"]
        self.vars = ficha["variables"]
        self.unidades = {k: v["unidad"] for k, v in self.vars.items()}
        self.py = PY.get(ficha.get("funcion_python"))
        self.expr = None
        if not self.py:
            simbolos = {k: sp.Symbol(k) for k in self.vars}
            self.expr = sp.sympify(ficha["expresion"], locals=simbolos | {"erf": sp.erf, "log": sp.log, "exp": sp.exp, "sqrt": sp.sqrt})
            faltan = {str(s) for s in self.expr.free_symbols} - set(self.vars)
            if faltan:
                raise ValueError(f"{self.id}: símbolos sin ficha de variable {faltan}")
            self._f = sp.lambdify([simbolos[k] for k in self.vars], self.expr, "math")
        self.control_unidades()

    def control_unidades(self):
        if self.expr is None:
            self.dim_ok = True
            return
        d = dimension(self.expr, self.unidades, factor=bool(self.ficha.get("factor")))
        esperada = DIM[self.salida["unidad"]]
        if self.ficha.get("factor") and esperada == {"tasa": 1} and d == {}:
            d = esperada
        if d != esperada:
            raise ErrorUnidades(f"{self.id}: da {_fmt_dim(d)} y la ficha dice {self.salida['unidad']} ({_fmt_dim(esperada)})")
        self.dim_ok = True

    def __call__(self, **kw):
        if self.py:
            r = self.py(**kw, fichas=self.fichas) if "fichas" in inspect.signature(self.py).parameters else self.py(**kw)
            return r if isinstance(r, tuple) else (r, {})
        return float(self._f(*[kw[k] for k in self.vars])), {}

    def texto(self):
        return self.ficha.get("expresion") or self.ficha.get("expresion_texto")


def cargar_fichas(p=F_FICHAS) -> dict:
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))


def cargar_dominios(nombres=("costo_capital",)):
    """Fichas y grafo de uno o varios dominios. Al juntarlos, los nodos con el mismo nombre son el mismo nodo: así se conectan los grafos."""
    fichas, grafo = None, {"id": "+".join(nombres), "nodos_dato": {}, "aplicaciones": []}
    for n in nombres:
        ff, fg = DOMINIOS[n]
        f = cargar_fichas(AQUI / "fichas" / ff)
        g = json.loads((AQUI / "fichas" / fg).read_text(encoding="utf-8"))
        if fichas is None:
            fichas = {k: (list(v) if isinstance(v, list) else v) for k, v in f.items()}
        else:
            for k in ("conceptos", "formulas", "parametros", "restricciones", "relaciones", "reglas_eleccion"):
                fichas[k] = fichas.get(k, []) + f.get(k, [])
            fichas["libros"] = {**fichas.get("libros", {}), **f.get("libros", {})}
        ya = {a["id"] for a in grafo["aplicaciones"]}
        grafo["nodos_dato"].update(g["nodos_dato"])
        grafo["aplicaciones"] += [a for a in g["aplicaciones"] if a["id"] not in ya]
    producidos = {a["id"] for a in grafo["aplicaciones"]}
    grafo["nodos_dato"] = {k: v for k, v in grafo["nodos_dato"].items() if k not in producidos}
    return fichas, grafo


def formulas(fichas=None) -> dict[str, Formula]:
    fichas = fichas or cargar_fichas()
    return {f["id"]: Formula(f, fichas) for f in fichas["formulas"]}


# ------------------------------------------------------------------ evaluador seguro de condiciones
_OK = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.Compare, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq, ast.BinOp,
       ast.UnaryOp, ast.USub, ast.Not, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Name, ast.Load, ast.Constant, ast.Call)


def condicion(expr: str, v: dict) -> bool:
    arbol = ast.parse(expr, mode="eval")
    for n in ast.walk(arbol):
        if not isinstance(n, _OK) or (isinstance(n, ast.Call) and not (isinstance(n.func, ast.Name) and n.func.id == "abs")):
            raise ValueError(f"condición no permitida: {expr}")
    return bool(eval(compile(arbol, "<restriccion>", "eval"), {"__builtins__": {}}, {**v, "abs": abs}))


# ------------------------------------------------------------------ grafo
class Grafo:
    def __init__(self, fichas: dict | None = None, grafo: dict | None = None, eleccion: dict | None = None, dominios=None):
        if dominios:
            fichas, grafo = cargar_dominios(dominios)
        self.fichas = fichas or cargar_fichas()
        self.spec = grafo or json.loads(F_GRAFO.read_text(encoding="utf-8"))
        self.F = formulas(self.fichas)
        self.reglas = {r["id"]: r for r in self.fichas["reglas_eleccion"]}
        self.eleccion = {k: r["elige"] for k, r in self.reglas.items()} | (eleccion or {})
        self.unidad = {k: d["unidad"] for k, d in self.spec["nodos_dato"].items()}
        self.apl = {a["id"]: a for a in self.spec["aplicaciones"]}
        self.valor, self.extra, self.fuente = {}, {}, {}
        self.deps = {}
        for a in self.spec["aplicaciones"]:
            if "eleccion" in a:
                self.deps[a["id"]] = set(a["opciones"].values())
                self.unidad[a["id"]] = a["unidad"]
            else:
                f = self.F[a["formula"]]
                self.deps[a["id"]] = set(a["enlaces"].values())
                self.unidad[a["id"]] = f.salida["unidad"]
        self.orden = list(TopologicalSorter({k: v for k, v in self.deps.items()}).static_order())
        self._control_enlaces()

    def _control_enlaces(self):
        """Unidad del nodo = unidad de la variable de la fórmula a la que se enlaza."""
        self.errores_unidad = []
        for a in self.spec["aplicaciones"]:
            if "eleccion" in a:
                us = {self.unidad[n] for n in a["opciones"].values()}
                if us != {a["unidad"]}:
                    self.errores_unidad.append(f"{a['id']}: opciones con unidades {us}")
                continue
            f = self.F[a["formula"]]
            for var, nodo in a["enlaces"].items():
                if self.unidad.get(nodo) != f.unidades[var]:
                    self.errores_unidad.append(f"{a['id']}: «{nodo}» es {self.unidad.get(nodo)} y «{var}» de {f.id} pide {f.unidades[var]}")
        if self.errores_unidad:
            raise ErrorUnidades("; ".join(self.errores_unidad))

    # ---- datos
    def cargar(self, datos: dict, fuentes: dict | None = None):
        avisos = []
        for k, x in datos.items():
            if k not in self.spec["nodos_dato"]:
                raise KeyError(f"«{k}» no es un nodo de dato del grafo")
            m = control_magnitud(k, x, self.unidad[k])
            if m:
                avisos.append(m)
            self.valor[k] = x
        self.fuente.update(fuentes or {})
        self.avisos_magnitud = avisos
        return avisos

    def _calc(self, n):
        a = self.apl[n]
        if "eleccion" in a:
            regla = a["eleccion"]
            origen = a["opciones"][self.eleccion[regla]]
            self.valor[n] = self.valor[origen]
            self.extra[n] = {"eleccion": regla, "elegido": self.eleccion[regla], "nodo": origen}
            return
        f = self.F[a["formula"]]
        kw = {var: self.valor[nodo] for var, nodo in a["enlaces"].items()}
        self.valor[n], self.extra[n] = f(**kw)

    def calcular(self, solo=None):
        hechos = []
        for n in self.orden:
            if n in self.apl and (solo is None or n in solo):
                self._calc(n)
                hechos.append(n)
        return hechos

    def descendientes(self, nodo):
        hijos = {k for k, d in self.deps.items() if nodo in d}
        out = set(hijos)
        for h in hijos:
            out |= self.descendientes(h)
        return out

    def fijar(self, nodo, x):
        """Cambia un dato, recalcula sólo lo que depende de él y evalúa las restricciones."""
        antes = dict(self.valor)
        aviso = self.cargar({nodo: x})
        afect = self.descendientes(nodo)
        hechos = self.calcular(solo=afect)
        cambios = {n: {"antes": antes.get(n), "despues": self.valor[n]} for n in [nodo] + hechos if antes.get(n) != self.valor[n]}
        return {"recalculados": hechos, "cambios": cambios, "restricciones": self.restricciones(), "avisos": aviso}

    def elegir(self, regla, variante):
        self.eleccion[regla] = variante
        sel = {k for k, a in self.apl.items() if a.get("eleccion") == regla}
        afect = set(sel)
        for s in sel:
            afect |= self.descendientes(s)
        return self.calcular(solo=afect)

    # ---- restricciones
    def restricciones(self):
        out = []
        for r in self.fichas["restricciones"]:
            try:
                viola = condicion(r["condicion"], self.valor)
            except NameError:
                continue        # la restricción habla de un nodo que este grafo no tiene
            out.append({"id": r["id"], "nombre": r["nombre"], "tipo": r["tipo"], "viola": viola, "mensaje": r["mensaje"] if viola else "",
                        "valores": {n: self.valor.get(n) for n in r.get("aplica_a", [])}, "cita": r.get("cita", []),
                        **{k: r.get(k) for k in ("clase", "condicion", "condicion_texto", "umbral", "unidad", "fuente", "dueno", "negociable", "frecuencia", "firma")}})
        return out

    # ---- explicación
    def traza(self, nodo):
        """Cadena de cálculo hasta el nodo, con la fórmula y la cita de cada paso."""
        pasos, vistos = [], set()

        def ir(n):
            if n in vistos or n not in self.apl:
                return
            vistos.add(n)
            for d in sorted(self.deps[n]):
                ir(d)
            a = self.apl[n]
            if "eleccion" in a:
                r = self.reglas[a["eleccion"]]
                pasos.append({"nodo": n, "eleccion": r["id"], "elegido": self.eleccion[a["eleccion"]], "de": a["opciones"][self.eleccion[a["eleccion"]]],
                              "valor": self.valor.get(n), "texto": r["texto"], "fuente": r["fuente"]})
            else:
                f = self.F[a["formula"]]
                pasos.append({"nodo": n, "formula": f.id, "autor": f.ficha["autor"], "expresion": f.texto(),
                              "entradas": {v: {"nodo": nd, "valor": self.valor.get(nd)} for v, nd in a["enlaces"].items()},
                              "valor": self.valor.get(n), "extra": self.extra.get(n) or None, "cita": f.ficha.get("cita", [])})
        ir(nodo)
        return pasos

    def simbolica(self, nodo):
        """Expresión SymPy del nodo en función de los datos (sustituye hacia atrás). Las tablas quedan como símbolo."""
        if nodo not in self.apl:
            return sp.Symbol(nodo)
        a = self.apl[nodo]
        if "eleccion" in a:
            return self.simbolica(a["opciones"][self.eleccion[a["eleccion"]]])
        f = self.F[a["formula"]]
        if f.expr is None:
            return sp.Symbol(nodo)
        return f.expr.subs({sp.Symbol(v): self.simbolica(nd) for v, nd in a["enlaces"].items()}, simultaneous=True)

    def sensibilidad(self, nodo, datos=None):
        """∂nodo/∂dato evaluada en los valores cargados (derivada simbólica de SymPy)."""
        e = self.simbolica(nodo)
        subs = {s: self.valor[str(s)] for s in e.free_symbols if isinstance(self.valor.get(str(s)), (int, float))}
        out = {}
        for s in sorted(e.free_symbols, key=str):
            if datos and str(s) not in datos:
                continue
            out[str(s)] = float(sp.diff(e, s).subs(subs))
        return out
