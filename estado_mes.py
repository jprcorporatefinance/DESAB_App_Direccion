"""Estado de cada mes contable: una sola función para toda la plataforma (revisión del Finance Council, 30/11/2026, punto 3).

Cuatro estados, de más a menos firme:

- **cerrado**: el mes tiene las dos firmas (Administración en el cierre formal y el director), o pertenece a un ejercicio con balance
  anual emitido. Es el único estado sobre el que se decide.
- **cerrado_calendario**: venció el plazo de cierre (día `base.DIA_CIERRE` del mes siguiente) y ya están cargados en Clarion los asientos
  que hacen al resultado económico (costo, granos, provisiones, diferencia de cambio y sueldos), aunque falten aprobaciones o controles.
  Es lo que abre la portada mientras no haya un mes firmado más nuevo; se rotula «cerrado por calendario, sin firma».
- **en_cierre**: falta cargar alguno de esos asientos, o todavía no venció el plazo. Sus cifras son avance: sin titular ni decisión.
- **abierto**: el mes calendario en curso, o un mes sin corrida de la app de cierre posterior al último presentable.

Fuentes: la app de cierre contable e impositivo (DESAB_cierre/trabajo/AAAA-MM/resultado.json), el cierre formal de la plataforma (tabla
`cierres` de cierre_mensual.sqlite, firma de Administración) y la tabla `firmas_director` (firma del director).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import pathlib

import nucleo as N

AQUI = pathlib.Path(__file__).resolve().parent
CIERRE_DIR = pathlib.Path(os.environ.get("DESAB_CIERRE_DIR", str(AQUI.parent / "DESAB_cierre")))
# último ejercicio con balance anual emitido (Balance 2026 de DESAB, al 30/06/2026): sus meses están cerrados
EJ_BALANCE = int(os.environ.get("DESAB_EJ_BALANCE", "2026"))
# pasos de la app de cierre sin los cuales el resultado económico del mes no está completo (estado «cargar» = falta en Clarion)
PASOS_ECONOMICOS = ("kardex", "granos_dev", "provisiones", "dif_cambio", "sueldos")
NOMBRE_PASO = {"kardex": "costo de ventas", "granos_dev": "granos", "provisiones": "provisiones", "dif_cambio": "diferencia de cambio",
               "sueldos": "sueldos"}
TEXTO = {"cerrado": "Mes cerrado", "cerrado_calendario": "Cerrado por calendario, sin firma", "en_cierre": "En cierre", "abierto": "Mes abierto"}
REGLA = ("Cerrado: firmado por Administración (cierre formal) y por el director, o ejercicio con balance anual emitido. Cerrado por "
         "calendario: venció el día {dia} del mes siguiente y están cargados el costo, los granos, las provisiones, la diferencia de cambio y "
         "los sueldos; faltan firmas o controles. En cierre: falta cargar alguno de esos asientos. Abierto: el mes en curso. Sólo un mes "
         "cerrado o cerrado por calendario lleva titular y decisión; lo demás es avance.")


def _dia_cierre() -> int:
    import base as B
    return int(getattr(B, "DIA_CIERRE", 21))


def _db():
    c = N.sqlite("cierre_mensual")
    c.execute("CREATE TABLE IF NOT EXISTS firmas_director(mes TEXT PRIMARY KEY, usuario TEXT, fecha TEXT, nota TEXT)")
    return c


def vencido(mes: str, hoy: dt.date | None = None) -> bool:
    """¿Pasó el plazo de cierre (día DIA_CIERRE del mes siguiente)?"""
    hoy = hoy or dt.date.today()
    y, m = int(mes[:4]), int(mes[5:7])
    y2, m2 = (y + 1, 1) if m == 12 else (y, m + 1)
    return hoy >= dt.date(y2, m2, _dia_cierre())


def firmar_director(mes: str, usuario: str, nota: str = "") -> dict:
    with _db() as c:
        adm = c.execute("SELECT usuario FROM cierres WHERE mes=?", (mes,)).fetchone()
        if not adm:
            raise ValueError("Primero firma Administración el cierre formal del mes.")
        if adm[0] == usuario and usuario not in ("admin",):
            raise ValueError("Firma otra persona que la que cerró el mes (cuatro ojos).")
        c.execute("INSERT OR REPLACE INTO firmas_director VALUES(?,?,?,?)", (mes, usuario, dt.datetime.now().isoformat(timespec="seconds"), nota or ""))
    N.historial(usuario, "cierre", "firma del director", mes)
    return {"ok": True}


def estados(hoy: dt.date | None = None) -> dict:
    """Estado de cada mes con corrida, firma o dentro del ejercicio en curso."""
    hoy = hoy or dt.date.today()
    adm, dire = {}, {}
    try:
        with _db() as c:
            adm = {m: {"usuario": u, "fecha": f, "notas": n} for m, u, f, n in c.execute("SELECT mes, usuario, fecha, notas FROM cierres")}
            dire = {m: {"usuario": u, "fecha": f, "nota": n} for m, u, f, n in c.execute("SELECT mes, usuario, fecha, nota FROM firmas_director")}
    except Exception:
        pass
    hoy_ym = hoy.strftime("%Y-%m")
    hasta_bal = f"{EJ_BALANCE}-06"
    corridas = {d.name: d for d in sorted((CIERRE_DIR / "trabajo").glob("20??-??"))} if (CIERRE_DIR / "trabajo").exists() else {}
    # meses a informar: los del ejercicio en curso hasta el mes pasado, más los que tengan corrida o firma
    ej0 = f"{hoy.year if hoy.month >= 7 else hoy.year - 1}-07"
    todos, m = set(corridas) | set(adm) | set(dire), ej0
    while m < hoy_ym:
        todos.add(m)
        y, mm = int(m[:4]), int(m[5:7]) + 1
        m = f"{y + (mm > 12)}-{(mm - 1) % 12 + 1:02d}"
    todos.add(hoy_ym)
    todos.add(hasta_bal)                         # el cierre del último balance anual: piso del «último firmado»
    meses = []
    for mes in sorted(todos):
        x = {"mes": mes, "formal": adm.get(mes), "director": dire.get(mes), "pasos": [], "resumen": {}, "faltan": []}
        p = corridas.get(mes, None)
        p = p / "resultado.json" if p else None
        if p and p.exists():
            R = json.loads(p.read_text(encoding="utf-8"))
            res = R.get("resumen", {})
            for pid, s in (R.get("pasos") or {}).items():
                ctr = s.get("controles") or []
                x["pasos"].append({"id": pid, "estado": s.get("estado"), "resumen": s.get("resumen"), "controles": len(ctr),
                                   "controles_ok": sum(1 for k in ctr if k.get("ok")),
                                   "fallan": [{"nombre": k.get("nombre"), "dif": k.get("dif"), "a": k.get("a"), "b": k.get("b"), "ea": k.get("ea"),
                                               "eb": k.get("eb")} for k in ctr if not k.get("ok")][:6]})
            x.update({"inicio": R.get("inicio"), "fin": R.get("fin"), "quien": R.get("quien"), "tc": (R.get("params") or {}).get("tc"),
                      "resumen": {k: res.get(k) for k in ("pasos", "ok", "alertas", "errores", "controles", "controles_ok", "asientos", "pagos", "archivos")},
                      "posiciones": [{"impuesto": s.get("impuesto"), "a_pagar": s.get("a_pagar")} for s in (res.get("posiciones") or [])][:20]})
            x["faltan"] = [NOMBRE_PASO[s["id"]] for s in x["pasos"] if s["id"] in PASOS_ECONOMICOS and s["estado"] == "cargar"]
            x["corrida"] = True
        else:
            x["corrida"] = False
        if mes <= hasta_bal:
            x["estado"] = "cerrado"
            x["nota"] = f"Ejercicio {EJ_BALANCE - 1}/{EJ_BALANCE % 100:02d} cerrado con balance anual emitido."
        elif x["formal"] and x["director"]:
            x["estado"] = "cerrado"
        elif mes >= hoy_ym:
            x["estado"] = "abierto"
        elif vencido(mes, hoy) and not x["faltan"]:
            x["estado"] = "cerrado_calendario"
            if not x["corrida"]:
                x["nota"] = "Sin corrida de la app de cierre: se da por cerrado por calendario."
            elif x["formal"]:
                x["nota"] = "Firmado por Administración; falta la firma del director."
        else:
            x["estado"] = "en_cierre"
            x["nota"] = ("Falta cargar en Clarion: " + ", ".join(x["faltan"]) + ".") if x["faltan"] else \
                        f"El plazo de cierre vence el día {_dia_cierre()} del mes siguiente."
        x["texto"] = TEXTO[x["estado"]]
        meses.append(x)
    # un mes no puede ser presentable si uno anterior del mismo ejercicio está en cierre (el resultado acumulado no estaría completo)
    bloqueo = None
    for x in meses:
        if x["estado"] == "en_cierre" and bloqueo is None:
            bloqueo = x["mes"]
        elif x["estado"] == "cerrado_calendario" and bloqueo is not None:
            x["estado"], x["texto"] = "en_cierre", TEXTO["en_cierre"]
            x["nota"] = f"{_mesL(bloqueo)} sigue en cierre."
    firmado = max([x["mes"] for x in meses if x["estado"] == "cerrado"], default=None)
    presentable = max([x["mes"] for x in meses if x["estado"] in ("cerrado", "cerrado_calendario")], default=firmado)
    import base as B
    return {"meses": meses, "ultimo_firmado": firmado, "ultimo_presentable": presentable, "cerrado_hasta": hasta_bal,
            "calendario": B.ultimo_mes_cerrado(hoy), "dia_cierre": _dia_cierre(), "regla": REGLA.format(dia=_dia_cierre()), "textos": TEXTO}


def estado(mes: str) -> str:
    return next((x["estado"] for x in estados()["meses"] if x["mes"] == mes), "cerrado" if mes <= f"{EJ_BALANCE}-06" else "abierto")


def ultimo_presentable() -> str:
    """Último mes sobre el que se puede titular: cerrado o cerrado por calendario."""
    return estados()["ultimo_presentable"]


def _mesL(m: str) -> str:
    n = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
    return f"{n[int(m[5:7]) - 1]} de {m[:4]}"


if __name__ == "__main__":
    d = estados()
    for x in d["meses"][-8:]:
        print(x["mes"], x["estado"], x.get("nota") or "")
    print("firmado", d["ultimo_firmado"], "· presentable", d["ultimo_presentable"], "· calendario", d["calendario"])
