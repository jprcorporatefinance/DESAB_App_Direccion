/* Excelencia y reconversión: los quince ganadores del premio McKinsey (HBR, 1980-1994) llevados a DESAB.
   Un tablero con el EVA antes y con la reconversión, y una pantalla por caso: idea, inconveniente en DESAB con su cifra,
   solución con su palanca y su efecto en el EVA, indicadores y links a la pantalla de la plataforma donde se opera. */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, tabla, f, esc, col } = UI;
  const M = x => x == null ? "–" : (x >= 0 ? "+" : "−") + f.N(Math.abs(x), 2) + " M";
  const GR = "Excelencia y reconversión";
  const CASOS = [[1980, "Gestionar hacia la decadencia"], [1981, "La nueva competencia industrial"], [1982, "Como si el mañana importara"], [1983, "La calidad en la línea"],
    [1984, "Luchando con medusas"], [1985, "Innovación: caos controlado"], [1986, "La paradoja de la productividad"], [1987, "Ventaja y estrategia corporativa"],
    [1988, "El tiempo como ventaja"], [1989, "Intención estratégica"], [1990, "Motorola U: educar"], [1991, "Empresa sin activos"],
    [1992, "Federalismo corporativo"], [1993, "Predadores y presas"], [1994, "Comunicación que bloquea"]];
  let D = null;
  const datos = async () => D || (D = await api("/api/excelencia/datos"));
  const lnk = v => v ? ` <a class="lnk" href="#/${v}">abrir en la plataforma →</a>` : "";
  const estadoChip = c => c.estado === "hecho" ? `<span class="chip ok">reconvertido</span>` : `<span class="chip neu">pendiente</span>`;

  UI.vista({ id: "excelencia", grupo: GR, modulo: "excelencia", titulo: "Tablero de la reconversión", icono: "grafico", filtros: [],
    sub: "El EVA de hoy y el EVA con los consejos de los quince casos McKinsey aplicados a DESAB, palanca por palanca y sin contar dos veces",
    render: async root => {
      const R = await datos(), B = R.base;
      root.append(el(`<div>${kpis([
        { l: `EVA EJ${B.ej % 100}`, v: M(B.eva), tono: B.eva < 0 ? "neg" : "pos", s: `ROIC ${f.P(B.roic, 1)} contra WACC ${f.P(B.wacc, 1)}` },
        { l: "EVA con la reconversión", v: M(R.eva_final), tono: R.eva_final < 0 ? "neg" : "pos", s: `${R.avance.hechos} de ${R.avance.total} casos aplicados` },
        { l: "Capital invertido", v: f.N(B.K, 1) + " M", s: `venta ${f.N(B.ventas, 1)} M` },
        { l: "NOPAT de la macro", v: f.P(B.macro_pct_6ej, 0), tono: "neg", s: "últimos seis ejercicios" }])}</div>`));
      const g = grafDiv();
      root.append(card("Del EVA de hoy al EVA con la reconversión", "M USD por año. Cada escalón es un caso aplicado; las palancas que usan dos casos cuentan una sola vez. Tocá un escalón para abrir el caso.", g));
      setTimeout(() => G.cascada(g, R.cascada, { unidad: "M", alClic: (i, p) => { const c = R.casos.find(x => p.n.startsWith(String(x.anio))); if (c) location.hash = "#/exc-" + c.anio; } }));
      const ge = grafDiv(), S = B.serie;
      root.append(card("Por qué hace falta: el EVA repetible", "EVA contable y EVA sin la macro (tenencia, remedición e intereses en pesos), M USD.", ge));
      setTimeout(() => G.lineas(ge, { x: S.map(s => "EJ" + String(s.ej).slice(2)), unidad: "M", series: [
        { n: "EVA contable", d: S.map(s => s.eva * 1e6), color: col("--s1") }, { n: "EVA repetible", d: S.map(s => s.eva_rep * 1e6), color: col("--s8") }] }));
      root.append(card("Los quince casos", "Tocá un caso para ver el inconveniente, la solución y su efecto.",
        tabla([{ t: "Año", k: "anio" }, { t: "Caso", k: "titulo_es", x: 1 }, { t: "Autores", k: "autores", x: 1 }, { t: "Estado", k: "estado", fmt: (v, c) => estadoChip(c) },
          { t: "EVA M/año", k: "eva_caso", fmt: (v, c) => c.estado === "hecho" ? M(v) : "–" }], R.casos, { clic: c => location.hash = "#/exc-" + c.anio })));
      root.append(card("Palancas", "Cada palanca con su cálculo, su fuente, la línea del presupuesto donde entra y su responsable. Las «a medir» no suman hasta tener el dato.",
        tabla([{ t: "Palanca", k: "n", x: 1 }, { t: "Estado", k: "estado" }, { t: "EVA M/año", k: "eva", fmt: v => M(v) }, { t: "Caja M", k: "caja", fmt: v => v == null ? "–" : M(v) },
          { t: "Presupuesto", k: "presupuesto", x: 1 }, { t: "Responsable", k: "responsable", x: 1 }], R.palancas)));
    } });

  CASOS.forEach(([anio, corto], i) => UI.vista({ id: "exc-" + anio, despues: i ? "exc-" + CASOS[i - 1][0] : "excelencia", grupo: GR, modulo: "excelencia",
    titulo: `${anio} · ${corto}`, icono: "libro", filtros: [],
    render: async root => {
      const R = await datos(), c = R.casos.find(x => x.anio === anio), P = Object.fromEntries(R.palancas.map(p => [p.id, p]));
      root.append(el(`<div><p class="t2" style="margin:0 0 6px">${esc(c.titulo)} · ${esc(c.autores)} · Harvard Business Review, ${anio} ${estadoChip(c)}</p></div>`));
      if (c.estado !== "hecho") { root.append(card("Caso pendiente", "", `<p class="t2">Este caso todavía no está reconvertido a DESAB. Se trabaja en el orden del libro.</p>`)); return; }
      root.append(card("La idea del caso", esc(c.tesis), `<ul class="ca-lista">${c.ideas.map(x => `<li><b>${esc(x.t)}.</b> ${esc(x.d)}</li>`).join("")}</ul>`));
      if (c.razonamiento) root.append(card("Cómo llegamos a esta conclusión", "Paso por paso: qué dice el artículo, cómo se traslada a DESAB y de dónde sale cada número.",
        `<ol class="ca-lista">${c.razonamiento.map(x => `<li><b>${esc(x.t)}.</b> ${esc(x.d)}</li>`).join("")}</ol>`));
      root.append(el(`<div>${kpis(c.inconvenientes.map(x => ({ l: esc(x.t), v: esc(x.cifra), tono: "neg" })))}</div>`));
      root.append(card("El inconveniente en DESAB", "Cada punto con la cifra de Clarion o de la plataforma que lo prueba.",
        `<ol class="ca-lista">${c.inconvenientes.map(x => `<li><b>${esc(x.t)}.</b> ${esc(x.d)}${lnk(x.vista)}</li>`).join("")}</ol>`));
      (c.graficos || []).forEach(gf => { const g = grafDiv(); root.append(card(esc(gf.titulo), esc(gf.nota || ""), g));
        setTimeout(() => (gf.tipo === "barras" ? G.barras : G.lineas)(g, gf.tipo === "barras" ? { cats: gf.x, unidad: gf.unidad, series: gf.series.map((s, j) => ({ n: s.n, d: s.d.map(v => gf.unidad === "M" ? v * 1e6 : gf.unidad === "%" ? v / 100 : v), color: col(["--s1", "--s8", "--muted", "--s3"][j] || "--s1"), punteada: j === 2 })) }
          : { x: gf.x, unidad: gf.unidad, series: gf.series.map((s, j) => ({ n: s.n, d: s.d.map(v => gf.unidad === "M" ? v * 1e6 : gf.unidad === "%" ? v / 100 : v), color: col(["--s1", "--s8", "--muted", "--s3"][j] || "--s1"), punteada: j === 2 })) })); });
      root.append(card("La solución sobre la que avanzar", `Efecto del caso en el EVA: ${M(c.eva_caso)} por año (sin contar palancas ya usadas por otro caso).`,
        `<ol class="ca-lista">${c.soluciones.map(x => { const p = x.palanca && P[x.palanca];
          return `<li><b>${esc(x.t)}.</b> ${esc(x.d)}${p ? `<div class="t2" style="margin-top:4px">Palanca: ${esc(p.n)} · <b>${p.estado === "a medir" ? "a medir" : M(p.eva) + " de EVA por año"}</b>. ${esc(p.calculo)} <i>Presupuesto:</i> ${esc(p.presupuesto)}. <i>Responsable:</i> ${esc(p.responsable)}.</div>` : ""}${lnk(x.vista)}</li>`; }).join("")}</ol>`));
      (c.tablas || []).forEach(tb => root.append(card(esc(tb.titulo), esc(tb.nota || ""), tabla(tb.cols.map(([tt, k]) => ({ t: esc(tt), k, x: 1 })), tb.filas))));
      root.append(card("Indicadores y metas", "Se siguen en el tablero de metas.", tabla([{ t: "Indicador", k: "n", x: 1 }, { t: "Hoy", k: "hoy" }, { t: "Meta", k: "meta", x: 1 }], c.indicadores)));
    } }));
})();
