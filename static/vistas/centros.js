/* Centros de costo a través de la historia: cada instancia y entidad que Clarion usa (o tiene preparada) para imputar costos,
   con su serie por ejercicio en dólares, sus aperturas y las conclusiones. Datos: /api/centros/datos (foto de Clarion). */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, tabla, f, esc, col } = UI;
  const GR = "Centros de costo";
  const PAL = ["--s1", "--s2", "--s3", "--s4", "--s5", "--s6", "--s7", "--s8", "--muted", "--s1"];
  let D = null;
  const datos = async () => D || (D = await api("/api/centros/datos"));
  const U = v => (v || 0) * 1e6;
  const usd = x => x == null ? "–" : f.N(x, x < 1 ? 2 : 1) + " M USD";

  function conclusiones(root, c) {
    if (!c) return;
    root.append(card(esc(c.titulo), "Conclusiones sacadas de los datos de esta pantalla.",
      `<ol class="ca-lista">${c.puntos.map(p => `<li>${esc(p)}</li>`).join("")}</ol>` +
      (c.accion ? `<p class="t2" style="margin:10px 0 4px"><b>Qué hacer</b></p><ul class="ca-lista">${c.accion.map(p => `<li>${esc(p)}</li>`).join("")}</ul>` : "")));
  }
  function linea(root, titulo, nota, x, series, unidad = "M") {
    const g = grafDiv(); root.append(card(titulo, nota, g));
    setTimeout(() => G.lineas(g, { x, unidad, series: series.map((s, i) => ({ n: s.n, d: s.d, color: col(s.c || PAL[i % PAL.length]), punteada: !!s.p })) }));
  }
  function barras(root, titulo, nota, cats, series, op = {}) {
    const g = grafDiv(); root.append(card(titulo, nota, g));
    setTimeout(() => G.barras(g, { cats, unidad: op.unidad || "M", apilado: !!op.apilado, horizontal: !!op.horizontal,
      series: series.map((s, i) => ({ n: s.n, d: s.d, color: col(s.c || PAL[i % PAL.length]) })) }));
  }
  const pivUSD = p => (p.series || []).map(s => ({ n: s.n, d: s.d.map(U) }));
  const desde = (p, ej) => { const i = Math.max(0, p.x.indexOf(ej)); return { x: p.x.slice(i), series: p.series.map(s => ({ ...s, d: s.d.slice(i) })) }; };

  // ---------------------------------------------------------------- resumen
  UI.vista({ id: "centros", grupo: GR, modulo: "centros", titulo: "Mapa y conclusiones", icono: "arbol", filtros: [],
    sub: "Todas las instancias y entidades que DESAB usó para imputar costos, de 2010 a hoy, con lo que dicen los datos",
    render: async root => {
      const R = await datos(), C = R.cuentas, S = C.serie, NE = R.negocios, Fl = R.flota, Gr = R.granos;
      const i26 = S.x.indexOf("EJ26"), g26 = S.gastos_usd[i26], v26 = R.ventas.EJ26;
      root.append(el(`<div>${kpis([
        { l: "Gastos de estructura EJ26", v: usd(g26), s: v26 ? `${f.P(g26 / v26, 1)} de la venta` : "" },
        { l: "Cuentas de egresos", v: f.N((C.plan.find(p => p.rubro === "5") || {}).ctas || 0), s: "cada una con sucursal y área" },
        { l: "Subcentros de negocios especiales", v: f.N(NE.kpi.subcentros), tono: "neg", s: `${NE.kpi.cerrados} cerrados` },
        { l: "Renglones con centro contable", v: "0", tono: "neg", s: "cnt_cdmovim, desde 2001" }])}</div>`));
      conclusiones(root, R.conclusiones.resumen);
      const ej = S.x, pct = ej.map((e, i) => R.ventas[e] ? S.gastos_usd[i] / R.ventas[e] : null);
      linea(root, "Gastos de estructura y su peso sobre la venta", "M USD por ejercicio (EJ27 hasta hoy) y % de la venta. Sin costo de mercadería, sin granos y sin resultados financieros.",
        ej, [{ n: "Gastos de estructura", d: S.gastos_usd.map(U) }]);
      linea(root, "Gastos de estructura sobre ventas", "En % de la venta de cada ejercicio (hasta EJ26).", ej.slice(0, -1), [{ n: "Estructura / ventas", d: pct.slice(0, -1) }], "%");
      const ent = [
        { e: "Plan de cuentas (negocio › sucursal › concepto)", t: "plan_cuentas, asientos_items", d: "EJ11", u: "Se usa: es el centro de costo de hecho", v: "centros-plan" },
        { e: "Negocios especiales (unidad › subunidad › centro › subcentro)", t: "neunegocio … nescentrocosto, nemov, nemovgtos", d: "EJ10", u: "Se usa, sin cerrar campañas", v: "centros-negocios" },
        { e: "Costos asociados de granos (por carta de porte)", t: "costos_asociados, costos_asoc_movs", d: "EJ15", u: "Se usa, fuera de la contabilidad por centros", v: "centros-granos" },
        { e: "Flota y bienes (bien, departamento, división)", t: "bien, bienes_compras", d: "EJ23", u: "A medias: sólo combustible", v: "centros-flota" },
        { e: "Fletes propios planificados", t: "fletes_plani", d: "EJ10", u: "Viajes y km, sin costo", v: "centros-fletes" },
        { e: "Centros contables y presupuesto", t: "cnt_ccosto, cnt_cdmovim, cnt_presup", d: "—", u: "No se usa", v: "centros-contable" }];
      root.append(card("Las seis entidades", "Tocá una para ver su historia.", tabla([{ t: "Entidad", k: "e", x: 1 }, { t: "Tablas de Clarion", k: "t", x: 1 }, { t: "Desde", k: "d" }, { t: "Uso", k: "u", x: 1 }, { t: "", k: "l", x: 1 }],
        ent.map(x => ({ ...x, l: `<a class="lnk" href="#/${x.v}">abrir →</a>` })))));
    } });

  // ---------------------------------------------------------------- plan de cuentas
  UI.vista({ id: "centros-plan", despues: "centros", grupo: GR, modulo: "centros", titulo: "Plan de cuentas como centro de costo", icono: "lista", filtros: [],
    sub: "Gastos de estructura por negocio, sucursal, departamento y tipo de gasto, EJ11 a hoy",
    render: async root => {
      const R = await datos(), C = R.cuentas, S = C.serie;
      const p5 = C.plan.find(p => p.rubro === "5") || {};
      root.append(el(`<div>${kpis([
        { l: "Cuentas de egresos", v: f.N(p5.ctas), s: `${f.N(p5.imputables)} imputables` },
        { l: "Con sucursal", v: f.N(p5.con_suc), s: `con área ${f.N(p5.con_area)}` },
        { l: "Con departamento", v: f.N(p5.con_depto), s: `con tipo de gasto ${f.N(p5.con_tg)}` },
        { l: "Gastos de estructura EJ26", v: usd(C.total_gastos_26) }])}</div>`));
      conclusiones(root, R.conclusiones.plan);
      linea(root, "Estructura, costo de mercadería y resultados financieros", "M USD por ejercicio. Los financieros incluyen diferencia de cambio, reexpresión e intereses.", S.x,
        [{ n: "Gastos de estructura", d: S.gastos_usd.map(U) }, { n: "Costo de mercadería (insumos y combustibles)", d: S.costo_usd.map(U), c: "--s8" }, { n: "Resultados financieros", d: S.financiero_usd.map(U), c: "--muted", p: 1 }]);
      const pn = C.por_negocio; barras(root, "Gastos de estructura por negocio", "M USD por ejercicio, apilado.", pn.x, pivUSD(pn), { apilado: true });
      const pd = C.por_depto; linea(root, "Por departamento", "M USD por ejercicio.", pd.x, pivUSD(pd));
      const pt = C.por_tipo; linea(root, "Por tipo de gasto", "M USD por ejercicio. Administración es el que más creció.", pt.x, pivUSD(pt));
      const ps = C.por_sucursal; linea(root, "Por sucursal o área (las diez mayores desde EJ22)", "M USD por ejercicio; el resto, agrupado.", ps.x, pivUSD(ps).filter(s => s.n !== "Resto"));
      const s26 = C.sucursales_26.slice(0, 30);
      barras(root, "Sucursales y áreas en EJ26", "Las 30 con más gasto de estructura, M USD.", s26.map(x => x.sucursal), [{ n: "EJ26", d: s26.map(x => U(x.usd)) }], { horizontal: true });
    } });

  // ---------------------------------------------------------------- negocios especiales
  UI.vista({ id: "centros-negocios", despues: "centros-plan", grupo: GR, modulo: "centros", titulo: "Negocios especiales", icono: "semilla", filtros: [],
    sub: "Unidades, subcentros y lo imputado por campaña desde EJ10",
    render: async root => {
      const R = await datos(), N = R.negocios, k = N.kpi, S = N.serie;
      root.append(el(`<div>${kpis([
        { l: "Unidades", v: f.N(k.unidades) }, { l: "Subcentros", v: f.N(k.subcentros), s: `${k.cerrados} cerrados · ${k.sin_fecha_ap} sin fecha de apertura`, tono: "neg" },
        { l: "Imputado desde EJ10", v: usd(k.mov_total_usd) },
        { l: "Movimientos con fecha", v: k.cobertura.mov ? f.P(k.cobertura.mov_fecha / k.cobertura.mov, 0) : "–", s: `${f.N(k.cobertura.mov_fecha)} de ${f.N(k.cobertura.mov)}` }])}</div>`));
      conclusiones(root, R.conclusiones.negocios);
      barras(root, "Lo imputado por familia de negocio", "M USD por ejercicio, apilado.", N.por_familia.x, pivUSD(N.por_familia), { apilado: true });
      linea(root, "Movimientos y unidades activas", "Cantidad de renglones imputados y de unidades con movimiento en el ejercicio.", S.x,
        [{ n: "Renglones", d: S.movimientos }, { n: "Unidades activas (×100)", d: S.unidades.map(v => v * 100), c: "--s8" }], "d");
      barras(root, "Subcentros abiertos por ejercicio", "Por fecha de apertura y familia. Ninguno tiene fecha de cierre.", N.aperturas.x, N.aperturas.series, { apilado: true, unidad: "d" });
      const gc = desde(N.gastos_por_concepto, "EJ16"); linea(root, "Apertura por concepto de gasto", "M USD por ejercicio, EJ16 a hoy, los conceptos con más importe.", gc.x, pivUSD(gc).slice(0, 8));
      root.append(card("Las 53 unidades", "Lo imputado en toda su vida, M USD, con fecha por la compra que lo originó.", tabla(
        [{ t: "Id", k: "id" }, { t: "Unidad", k: "unidad", x: 1 }, { t: "Familia", k: "familia", x: 1 }, { t: "Subcentros", k: "subcentros" }, { t: "Cerrados", k: "cerrados" }, { t: "Imputado", k: "mov", x: 1 }, { t: "Desde", k: "desde" }, { t: "Hasta", k: "hasta" }],
        N.unidades.map(u => ({ ...u, unidad: esc(u.unidad), mov: f.N(u.mov_usd, 3) })))));
    } });

  // ---------------------------------------------------------------- flota
  UI.vista({ id: "centros-flota", despues: "centros-negocios", grupo: GR, modulo: "centros", titulo: "Flota y bienes", icono: "camion", filtros: [],
    sub: "Gasto imputado por vehículo, departamento y división desde julio de 2022",
    render: async root => {
      const R = await datos(), F = R.flota, k = F.kpi;
      root.append(el(`<div>${kpis([
        { l: "Datos desde", v: esc(k.desde), s: `hasta ${esc(k.hasta)}` }, { l: "Tipos de gasto cargados", v: String(k.tipos_cargados.length), s: esc(k.tipos_cargados.join(", ")) + " de 11", tono: "neg" },
        { l: "Bienes con gasto", v: f.N(k.bienes_con_gasto), s: `de ${f.N(k.bienes_maestro)} en el maestro` },
        { l: "EJ26", v: usd(F.serie.usd[F.serie.x.indexOf("EJ26")]), s: f.N(F.serie.ars[F.serie.x.indexOf("EJ26")], 0) + " M de pesos" }])}</div>`));
      conclusiones(root, R.conclusiones.flota);
      linea(root, "Combustible imputado por mes, en pesos", "Millones de pesos nominales.", F.mensual.x, [{ n: "Pesos", d: F.mensual.ars.map(U) }]);
      linea(root, "Combustible imputado por mes, en dólares", "M USD a la cotización del mes: la comparación justa.", F.mensual.x, [{ n: "Dólares", d: F.mensual.usd.map(U), c: "--s8" }]);
      barras(root, "Por departamento del bien", "M USD por ejercicio, apilado.", F.por_depto.x, pivUSD(F.por_depto), { apilado: true });
      barras(root, "Por división", "M USD por ejercicio, apilado.", F.por_division.x, pivUSD(F.por_division).slice(0, 8), { apilado: true });
      root.append(card("Los quince vehículos con más gasto (EJ26 y EJ27)", "M USD.", tabla([{ t: "Bien", k: "bien", x: 1 }, { t: "Departamento", k: "depto", x: 1 }, { t: "M USD", k: "u" }],
        F.top_bienes.map(b => ({ bien: esc(b.bien), depto: esc(b.depto || ""), u: f.N(b.usd, 3) })))));
    } });

  // ---------------------------------------------------------------- granos
  UI.vista({ id: "centros-granos", despues: "centros-flota", grupo: GR, modulo: "centros", titulo: "Costos asociados de granos", icono: "grano", filtros: [],
    sub: "Gastos por carta de porte y concepto desde EJ15",
    render: async root => {
      const R = await datos(), Gr = R.granos, S = Gr.serie;
      const i = S.x.indexOf("EJ26");
      root.append(el(`<div>${kpis([{ l: "EJ26", v: usd(S.usd[i]), s: f.N(S.movimientos[i]) + " movimientos" }, { l: "EJ15", v: usd(S.usd[0]) },
        { l: "EJ27 a la fecha", v: usd(S.usd[S.usd.length - 1]), tono: "neg" }, { l: "Conceptos", v: String(Gr.conceptos.length) }])}</div>`));
      conclusiones(root, R.conclusiones.granos);
      barras(root, "Costos asociados por concepto", "M USD por ejercicio, apilado (EJ27 hasta hoy).", Gr.por_concepto.x, pivUSD(Gr.por_concepto), { apilado: true });
      root.append(card("Conceptos en toda la serie", "M USD y movimientos desde EJ15.", tabla([{ t: "Concepto", k: "c", x: 1 }, { t: "M USD", k: "u" }, { t: "Movimientos", k: "n" }],
        Gr.conceptos.map(c => ({ c: esc(c.concepto || "Sin concepto"), u: f.N(c.usd, 2), n: f.N(c.n) })))));
    } });

  // ---------------------------------------------------------------- fletes propios
  UI.vista({ id: "centros-fletes", despues: "centros-granos", grupo: GR, modulo: "centros", titulo: "Fletes propios", icono: "camion", filtros: [],
    sub: "Viajes, kilómetros y toneladas planificados desde EJ10",
    render: async root => {
      const R = await datos(), S = R.fletes.serie, i = S.x.indexOf("EJ26");
      root.append(el(`<div>${kpis([{ l: "Viajes EJ26", v: f.N(S.viajes[i]) }, { l: "Km EJ26", v: f.N(S.km_miles[i], 0) + " mil" },
        { l: "Km por viaje", v: f.N(S.km_por_viaje[i], 0), s: "83 en EJ17" }, { l: "Costo por km", v: "sin dato", tono: "neg", s: "fletes_liquidacion vacía" }])}</div>`));
      conclusiones(root, R.conclusiones.fletes);
      linea(root, "Viajes y kilómetros", "Viajes por ejercicio y miles de kilómetros.", S.x, [{ n: "Viajes", d: S.viajes }, { n: "Miles de km", d: S.km_miles, c: "--s8" }], "d");
      linea(root, "Kilómetros por viaje", "Promedio por ejercicio.", S.x, [{ n: "Km por viaje", d: S.km_por_viaje }], "x");
      barras(root, "Toneladas planificadas", "Miles de toneladas por ejercicio.", S.x, [{ n: "Miles de t", d: S.t_miles }], { unidad: "x" });
    } });

  // ---------------------------------------------------------------- contable y presupuesto
  UI.vista({ id: "centros-contable", despues: "centros-fletes", grupo: GR, modulo: "centros", titulo: "Centros contables y presupuesto", icono: "libro", filtros: [],
    sub: "La estructura preparada para centros de costo y su uso en la historia",
    render: async root => {
      const R = await datos(), K = R.contable.kpi, P = R.presupuesto.items;
      root.append(el(`<div>${kpis([{ l: "Centros en cnt_ccosto", v: f.N(K.ccosto) }, { l: "Asientos repartidos por centro", v: f.N(K.cdmovim + K.ccmovim), tono: "neg", s: "cnt_cdmovim y cnt_ccmovim" },
        { l: "Catálogos", v: `${K.areas} · ${K.deptos} · ${K.actividades} · ${K.tipos_gasto}`, s: "áreas, departamentos, actividades, tipos de gasto" },
        { l: "Presupuestos contables", v: String(P.length), s: P.map(p => "ejercicio " + p.ej).join(", "), tono: "neg" }])}</div>`));
      conclusiones(root, R.conclusiones.contable);
      const c = R.contable.carga.filter(r => r.a >= 2010);
      barras(root, "Renglones de compras por año y cuántos tienen centro de costo", "Cantidad de renglones de comprasitems; el campo de centro y el de subcentro están en cero en todos.", c.map(r => String(r.a)),
        [{ n: "Renglones", d: c.map(r => r.n) }, { n: "Con centro de costo", d: c.map(r => r.con_cc), c: "--s2" }], { unidad: "d" });
    } });
})();
