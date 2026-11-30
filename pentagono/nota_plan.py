"""Nota de actualización del informe al Directorio del 18/11/2026 (revisión del Finance Council del 30/11/2026, puntos 8, 9 y 10).

Rehace el plan de diez medidas desde la serie del Pentágono:
- base: EVA de 12 meses al último mes presentable (estado_mes), no el mes en cierre;
- cada medida con banda baja / central / alta, recurrente o única vez;
- el capital liberado vale lo que cuesta la fuente que cancela (banco o proveedor con interés, con la tasa MEDIDA), nunca WACC + tasa,
  y nada si la caja queda ociosa;
- la medida de los pesos se separa en 2a (lista con tipo de cambio futuro) y 2b (facturar en dólares el excedente sobre una banda, a decidir).

Salida: pentagono/informes/nota_actualizacion_<fecha>_fuente.html (armar con la skill jpr-diseno-editorial).
Uso: python -X utf8 -m pentagono.nota_plan
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib

AQUI = pathlib.Path(__file__).resolve().parent
T = 0.35


def _n(x, d=2):
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _s(x, d=2):
    return ("+" if x > 0 else "−" if x < 0 else "") + _n(abs(x), d)


def _mesL(m):
    n = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
    return f"{n[int(m[5:7]) - 1]} de {m[:4]}"


def calcular() -> dict:
    from . import motor
    S = motor.leer()
    pres = S["ultimo_presentable"]
    f = next(x for x in S["meses"] if x["ym"] == pres)
    w = S["wacc_detalle"][pres]
    ventas, K, wacc, eva = f["ventas"], f["K_p"], f["wacc"], f["eva"]
    kd, i_prov = w["kd"], w.get("i_prov") or 0.0
    rem = f["causas12"]["Remedición en pesos"]
    # medidas: (n, nombre, responde, baja, central, alta, tipo, cálculo)
    capital = 6.5 + 3.5
    cap_banco = capital * kd * (1 - T)
    cap_prov = capital * i_prov * (1 - T)
    cap_alta = max(cap_banco, cap_prov)
    M = [
        ("2a", "Lista en pesos con el tipo de cambio futuro del plazo", "Comercial y Finanzas", 0.07, 0.12, 0.17, "recurrente",
         "Supuesto hasta tener la lista: rendimiento de 4,8 % sobre la venta en pesos a plazo (Finance Council). Mantiene la exposición; no la elimina."),
        ("3", "Ajustes de estructura ya diseñados (v8)", "Gerente general", 1.31 * (1 - T) * 0.5, 1.31 * (1 - T) * 0.75, 1.31 * (1 - T), "recurrente",
         f"1,31 M de ahorro × (1 − 0,35) = {_n(1.31 * (1 - T))}; banda por implementación en el año 1: 50 %, 75 % y 100 %."),
        ("4–6", "Bajar cobro (107 → 90 días) y stock (−10 días); con la caja, cancelar la fuente más cara", "Créditos, Compras y Finanzas",
         cap_alta * 0.5, cap_alta * 0.75, cap_alta, "recurrente",
         f"Capital liberado {_n(capital, 1)} M × costo de lo que se cancela, después de impuestos: banco {_n(kd * 100)} % → {_n(cap_banco)}; "
         f"proveedor con interés (tasa medida {_n(i_prov * 100)} %) → {_n(cap_prov)}. Si la caja queda ociosa, 0. Banda: 50 %, 75 % y 100 % del año."),
        ("7", "Piso de margen a costo de reposición", "Comercial", ventas * 0.0025 * (1 - T), ventas * 0.00375 * (1 - T), ventas * 0.005 * (1 - T), "recurrente",
         f"Ventas de 12 meses {_n(ventas, 1)} M × (0,25 a 0,50 pp de margen) × 0,65."),
        ("8", "Recuperar bonificaciones: renegociar escalas", "Compras y Dirección comercial", 0.5 * (1 - T), 0.75 * (1 - T), 1.0 * (1 - T), "recurrente",
         "0,5 a 1,0 M por año × 0,65. Las notas de crédito pendientes (Corteva en v5) son única vez y no entran al EVA recurrente."),
    ]
    unica = [("3", "Costo de salida de los ajustes de estructura", -0.14 * (1 - T) / (1 - T), "única vez, año 1")]
    tot = {k: sum(m[i] for m in M) for k, i in (("baja", 3), ("central", 4), ("alta", 5))}
    return {"pres": pres, "f": f, "ventas": ventas, "K": K, "wacc": wacc, "eva": eva, "eva_rep": f["eva_rep"], "kd": kd, "i_prov": i_prov,
            "rem": rem, "M": M, "unica": unica, "tot": tot, "mc": S["montecarlo"], "generado": S["generado"],
            "wacc_neto": f.get("wacc_neto"), "spread_neto": f.get("spread_neto")}


def fuente(D: dict) -> str:
    pres, eva, tot = D["pres"], D["eva"], D["tot"]
    filas = "".join(f"<tr><td>{m[0]}</td><td>{m[1]}<br><span class='nota'>{m[7]}</span></td><td>{m[2]}</td><td class='num'>{_n(m[3])}</td>"
                    f"<td class='num'><b>{_n(m[4])}</b></td><td class='num'>{_n(m[5])}</td><td>{m[6]}</td></tr>" for m in D["M"])
    pasos = [{"nombre": f"EVA 12 meses a {pres[5:7]}/{pres[2:4]}", "valor": round(eva, 2), "total": True,
              "op": f"NOPAT {_n(D['f']['nopat'])} − WACC {_n(D['wacc'] * 100)} % × capital {_n(D['K'], 1)} = {_n(eva)}"}]
    for m in D["M"]:
        pasos.append({"nombre": f"Medida {m[0]}", "valor": round(m[4], 2), "op": m[7]})
    pasos.append({"nombre": "Con las medidas", "valor": round(eva + tot["central"], 2), "total": True, "especial": True,
                  "op": f"{_n(eva)} + {_n(tot['central'])} (punto medio de cada banda)"})
    hoy = dt.date.today()
    return f"""<title>Nota de actualización del plan</title>
<meta name="claude:viewport-fit-sides" content="cover">
<!--ED:CABEZA-->
<main class="ed">
  <div class="cabezal"><b>DESAB S.A. · Informe al Directorio</b><span>{hoy.day} de {_mesL(hoy.strftime('%Y-%m')).split(' de ')[0]} de {hoy.year}</span><span>Equipo JPR</span></div>
  <header class="apertura col">
    <div class="seccion">Nota de actualización <i>· informe del 18/11/2026</i></div>
    <h1>Con base en el mes cerrado, las medidas llevan el EVA cerca de cero, no a +2,6 M</h1>
    <p class="bajada">El EVA de doce meses a {_mesL(pres)} es {_s(eva)} M USD. Sin doble conteo y con el capital liberado valuado a lo que cuesta la fuente que cancela,
    el plan rinde entre {_n(tot['baja'])} y {_n(tot['alta'])} M USD por año (central {_n(tot['central'])}): el EVA quedaría entre {_s(eva + tot['baja'])} y {_s(eva + tot['alta'])} M.</p>
    <div class="firma">Equipo JPR · para el Directorio</div>
  </header>
  <div class="col">
    <div class="cifras">
      <div><b>{_s(eva)}</b><span>EVA de 12 meses a {_mesL(pres)}, M USD (cerrado por calendario, sin firma)</span></div>
      <div><b>{_n(tot['baja'])}–{_n(tot['alta'])}</b><span>efecto anual del plan, M USD de EVA (central {_n(tot['central'])})</span></div>
      <div class="esp"><b>{_s(eva + tot['central'])}</b><span>EVA con las medidas, central, M USD por año</span></div>
      <div><b>{_s(eva / 12)}</b><span>urgencia: EVA por mes que se pierde mientras no se ejecuta, M USD</span></div>
    </div>
    <p class="capitular">El informe del 18 de noviembre sumó 3,8 M USD de EVA por año a la base provisoria de octubre y llegó a +2,6 M. La revisión del Finance Council del 30 de noviembre encontró cuatro problemas: la base era un mes en cierre, la medida de los pesos recuperaba «la mitad» de la remedición sin sustento, el capital liberado se valuaba al WACC «más» la tasa de proveedores y las medidas 2 y 4 se superponían. Esta nota corrige las cuatro con la serie del Tablero de hoy.</p>
    <h2>La base cambió por dos correcciones de método, no por la operación</h2>
    <p>Desde el 18/11 el resultado por exposición a la inflación (RECPAN) pasó a ser ajuste por inflación y salió de la remedición en pesos (24/11), y el costo del capital se unificó en una sola tabla con primas de tamaño e iliquidez (29/11). Con eso, el EVA de doce meses a septiembre es {_s(eva)} M (repetible {_s(D['eva_rep'])}), con un WACC de {_n(D['wacc'] * 100)} % revisado al trimestre. La remedición en pesos de doce meses es {_s(D['rem'])} M antes de impuestos, no −3,93.</p>
    <h2>Cada medida, con su banda y su cálculo</h2>
    <div class="tabla"><table><thead><tr><th>#</th><th>Medida y cálculo</th><th>Responde</th><th>Baja</th><th>Central</th><th>Alta</th><th>Tipo</th></tr></thead>
    <tbody>{filas}<tr class="destacada"><td></td><td><b>Total recurrente</b></td><td></td><td class="num">{_n(tot['baja'])}</td><td class="num"><b>{_n(tot['central'])}</b></td><td class="num">{_n(tot['alta'])}</td><td>M USD de EVA por año</td></tr>
    <tr><td>3</td><td>Costo de salida de los ajustes de estructura</td><td>Gerente general</td><td class="num" colspan="3">−0,14</td><td>única vez, año 1</td></tr></tbody></table></div>
    <div class="recuadro alerta"><h3>Lo que sale del plan</h3><p><b>Los 1,28 M de «cobrar los pesos con la devaluación esperada» salen.</b> La remedición esperada a doce meses con el relevamiento del Banco Central es cercana a cero, y el Monte Carlo de la plataforma muestra que cubrir toda la cartera en pesos sube la probabilidad de EVA negativo (la estructura en pesos ya compensa ese riesgo). Queda la 2a (lista con tipo de cambio futuro). La 2b, facturar en dólares sólo el excedente sobre una banda de posición neta en pesos (propuesta: 50 % a 100 % de la neutral), la decide el Directorio y no suma EVA hasta que se decida.</p></div>
    <div class="recuadro"><h3>Capital liberado: a la tasa de lo que se cancela</h3><p>El informe valuaba los 10 M a 5,45 % «más el 11,13 %». La tasa de proveedores con interés hoy está medida plan por plan: {_n(D['i_prov'] * 100)} % antes de impuestos, por debajo del banco ({_n(D['kd'] * 100)} %). Cancelar banco o proveedor rinde casi lo mismo después de impuestos, y no hay que prepagar nada mientras la proyección de tesorería no esté validada: la banda baja supone medio año.</p></div>
  </div>
  <figure>
    <figcaption class="t">Del EVA cerrado al EVA con las medidas</figcaption>
    <figcaption class="s">M USD, EVA de doce meses · base: 12 meses a {_mesL(pres)} · punto medio de cada banda</figcaption>
    <div id="g1"></div>
    <figcaption class="f">Fuente: Tablero de la Dirección (serie del pentágono al {D['generado'][:10]}); Finance Council (30/11/2026); Equipo JPR. Las medidas son estimaciones: ninguna está en los libros.</figcaption>
  </figure>
  <div class="col">
    <h2>La meta: inercia más medidas firmadas</h2>
    <p>El Directorio recibió tres metas distintas (spread repetible a cero en tres años, v8 como meta y el «plan EVA 2,9 M» del reforecast v4). La propuesta es una sola: <b>meta EJ27 = inercia + medidas firmadas</b>, con un presupuesto vigente y la varianza mensual abierta en volumen, precio y margen, mezcla, estructura y remedición. La v8 queda como aspiración y las metas de largo plazo van a un cuadro único con su puente. Lo decide el Directorio.</p>
    <div class="recuadro especial"><h3>Cómo leerlo</h3><p>Con una implementación del 50 % en el año 1 (banda baja), el EVA sigue en {_s(eva + tot['baja'])} M. El signo depende de ejecutar: cada mes de demora cuesta {_n(abs(eva / 12))} M de EVA. La probabilidad de EVA negativo de los próximos doce meses, sin medidas, es {_n(D['mc']['p_eva_neg'] * 100, 0)} % (Monte Carlo de 10.000 escenarios a {_mesL(pres)}).</p></div>
    <ol class="pasos">
      <li><div>Firmar septiembre: Administración y el director, con la diferencia de balance explicada.<span class="resp">Cliente</span></div></li>
      <li><div>Ficha por medida, con indicador, umbral, fecha de verificación y responsable; real contra plan mensual por medida.<span class="resp">Equipo JPR</span></div></li>
      <li><div>Decidir la banda de la posición neta en pesos (medida 2b) y aprobar el presupuesto vigente (inercia + medidas).<span class="resp">Cliente</span></div></li>
    </ol>
  </div>
  <div class="pie col">Responsables: Equipo JPR · Cliente. Cifras en millones de USD; indicadores de doce meses móviles. EVA = NOPAT − WACC × capital promedio. Reemplaza la sección «Qué hacer» del informe del 18/11/2026.</div>
</main>
<!--ED:GRAFICOS-->
<script>
ED.cascada(document.getElementById("g1"), {{pasos: {json.dumps(pasos, ensure_ascii=False)}, dec: 2}});
</script>
"""


if __name__ == "__main__":
    D = calcular()
    hoy = dt.date.today().isoformat()
    out = AQUI / "informes" / f"nota_actualizacion_{hoy}_fuente.html"
    out.write_text(fuente(D), encoding="utf-8")
    print(out)
    print("base", D["pres"], round(D["eva"], 3), "total", {k: round(v, 3) for k, v in D["tot"].items()}, "kd", D["kd"], "i_prov", D["i_prov"])
