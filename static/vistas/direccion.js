/* Dirección: una sola pantalla clara, didáctica y consistente para el directorio. */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, f, cls, esc, col } = UI;
  const C = UI.ctx;
  let cache = {};

  UI.vista({ id: "direccion", grupo: "Dirección", titulo: "Resumen para la Dirección", sub: "Cómo vamos, por qué y qué hay que decidir", icono: "casa", filtros: ["version", "actualizar"],
    render: async root => {
      await UI.ppto.estado();
      const k = C.version + "";
      if (!cache[k]) cache[k] = await api("/api/direccion?version=" + (C.version || ""));
      const d = cache[k], g = d.graficos;
      // titular
      root.append(el(`<div class="card" style="margin-bottom:16px;border-left:4px solid var(--accent-2)"><div class="t2" style="font-size:12px;text-transform:uppercase;letter-spacing:.06em;font-weight:650">Último mes cerrado · ${f.mes(d.mes)} · cierre ${d.cierre.ok} de ${d.cierre.total} controles en orden</div><p class="historia" style="margin:6px 0 0">${esc(d.titular)}</p></div>`));
      // números
      const tono = { ok: "pos", av: "av", no: "neg" };
      root.insertAdjacentHTML("beforeend", kpis(d.kpis.map(x => ({ l: x.l + ' <span class="mut" title="' + esc(x.ayuda) + '">ⓘ</span>', v: x.v, s: x.s, tono: tono[x.estado], ayuda: x.ayuda, d: x.estado === "ok" ? "✓ en línea" : x.estado === "av" ? "! a vigilar" : "✕ fuera de lo esperado", dc: x.estado === "ok" ? "pos" : x.estado === "no" ? "neg" : "" }))));
      // mensajes y decisiones
      const f1 = el('<div class="fila f2"></div>');
      f1.append(card("Tres cosas para saber", "Lo mejor, lo peor y el riesgo del ejercicio hasta hoy", `<div class="mensajes">${d.mensajes.map((m, i) => `<div class="mensaje ${m.tipo}"><div class="n">${i + 1}</div><div><b>${esc(m.titulo)}</b>${esc(m.texto)}</div></div>`).join("") || '<div class="vacio">Sin mensajes: no hay meses cerrados todavía.</div>'}</div>`));
      f1.append(card("Lo que hay que decidir", "Decisiones pendientes con su responsable", `<div class="mensajes">${d.decisiones.map((x, i) => `<div class="mensaje"><div class="n">${i + 1}</div><div><b>${esc(x.que)}</b>${esc(x.por_que)}<div class="mut" style="font-size:12px;margin-top:3px">${esc(x.quien)}</div></div></div>`).join("")}</div>`));
      root.append(f1);
      // venta acumulada | cascada del EBIT
      const f2 = el('<div class="fila f2"></div>'), g1 = grafDiv(), g2 = grafDiv();
      f2.append(card("¿Vendemos lo que planeamos?", "Venta acumulada del ejercicio en millones de USD. Cómo leerlo: si la línea del real va por encima del presupuesto, se vende más de lo previsto.", g1),
        card("¿Por qué ganamos más o menos que lo planeado?", "Del EBIT presupuestado al real de los meses cerrados. Cómo leerlo: verde suma, rojo resta; pasá el mouse para ver qué es cada escalón.", g2));
      root.append(f2);
      const ms = g.venta.meses.map(f.mes), n = g.venta.real.length;
      G.lineas(g1, { alClic: j => UI.drill.abrir({ grupos: ["Ventas"], fuente: j < n ? "real" : "ppto", desde: g.venta.meses[0], hasta: g.venta.meses[j], titulo: "Venta acumulada a " + f.mes(g.venta.meses[j]) }), x: ms, series: [{ n: "Real", d: g.venta.meses.map((m, i) => i < n ? g.venta.real[i] : null), slot: 0 }, ...(g.venta.ppto ? [{ n: "Presupuesto", d: g.venta.ppto, slot: 1, punteada: true }] : []), { n: "Año anterior", d: g.venta.anterior, slot: 4, punteada: true }],
        nota: j => j < n && g.venta.ppto ? `Real ${f.P(g.venta.real[j] / g.venta.ppto[j] - 1)} contra el presupuesto acumulado` : "" });
      if (g.cascada) G.cascada(g2, g.cascada, { alClic: (i, p) => !p.total && UI.drill.escalon(p.n, { fuente: "var" }) }); else g2.innerHTML = '<div class="vacio">Todavía no hay meses cerrados del ejercicio.</div>';
      // plazas | estructura | caja
      const f3 = el('<div class="fila f3"></div>'), g3 = grafDiv("alto"), g4 = grafDiv("alto"), g5 = grafDiv("alto");
      f3.append(card("¿Dónde se crea y dónde se destruye valor?", "EVA presupuestado del año por plaza y negocio (miles de USD). Verde crea valor; rojo lo destruye después de pagar el capital.", g3),
        card("¿La estructura está en su tamaño?", "Estructura sobre venta de los últimos 12 meses. Cómo leerlo: por encima de la línea roja (11 %) la estructura es más grande de lo que la venta sostiene.", g4),
        card("¿Cómo está la caja?", "Caja y deuda bancaria al cierre de cada mes (millones de USD).", g5));
      root.append(f3);
      G.barras(g3, { alClic: j => UI.drill.periodo("ppto").then(per => UI.drill.abrir({ ...per, grupos: ["Ventas", "Costo de ventas", "Bonificaciones de proveedores", "Recuperos y servicios", "Otros ingresos operativos", "Sueldos y cargas", "Gastos fijos", "Gastos semifijos y no recurrentes", "Gastos variables", "Amortizaciones"], fuente: "ppto", entidad: g.plazas[j].n, titulo: g.plazas[j].n })), cats: g.plazas.map(x => x.n), horizontal: true, unidad: "K", series: [{ n: "EVA", d: g.plazas.map(x => x.eva), colores: g.plazas.map(x => x.eva >= 0 ? col("--s3") : col("--s8")) }], nota: j => { const x = g.plazas[j]; return `Venta ${f.M(x.ventas)} M · EBIT ${f.M(x.ebit)} M · ROIC ${x.roic == null ? "–" : f.P(x.roic)}`; } });
      G.lineas(g4, { x: g.estructura.meses.map(f.mes), unidad: "%", series: [{ n: "Estructura / venta", d: g.estructura.valores, slot: 0, area: true }], limite: { n: "Tope 11 %", v: 0.11 }, escala: true, nota: j => `EVA de 12 meses a ese mes: ${f.M(g.estructura.eva[j])} M` });
      G.lineas(g5, { x: g.caja.meses.map(f.mes), series: [{ n: "Caja", d: g.caja.caja, slot: 3 }, { n: "Deuda bancaria", d: g.caja.deuda, slot: 7, area: true }] });
      // módulos operativos
      const tiles = [];
      const t = d.tesoreria, b = d.bancos, gr = d.granos;
      if (t && !t.error && t.ok !== false) tiles.push({ l: "Tesorería · posición neta del día", v: f.M(t.posicion_neta) + " M", s: t.proyeccion_validada ? `saldo mínimo de 6 meses ${f.M(t.saldo_minimo)} M (${f.fecha(t.fecha_saldo_minimo)})` : `foto ${f.fecha(t.fecha_foto)} · proyección a 6 meses en revisión`, tono: t.proyeccion_validada ? "" : "av" });
      if (b && !b.error && b.ok !== false) tiles.push(b.demo ? { l: "Bancos", v: "sin conexión", s: "modo demo: faltan las credenciales de Interbanking o importar extractos", tono: "av" }
        : { l: "Bancos · " + b.modo, v: f.M((b.saldo_total || {}).USD) + " M USD", s: `${f.M((b.saldo_total || {}).ARS)} M de pesos · ${(b.diferencias_abiertas || {}).cantidad || 0} partidas sin conciliar`, tono: ((b.diferencias_abiertas || {}).cantidad || 0) > 0 ? "av" : "pos" });
      if (gr && !gr.error && gr.ok !== false) tiles.push({ l: "Granos · cubierto con futuros", v: gr.pct_cubierto != null ? f.P(gr.pct_cubierto, 0) : "–", s: `exposición abierta ${f.M(gr.exposicion_abierta_usd)} M · ±10 USD/t mueven ${f.K(gr.sensibilidad_10usd)} mil · ajuste A3 ${f.fecha(gr.fecha_ajuste)}`, tono: gr.pct_cubierto < 0.5 ? "av" : "pos" });
      if (tiles.length) root.append(card("Tesorería, bancos y granos", "Lo que dicen hoy los módulos operativos", kpis(tiles)));
      root.append(el(`<p class="mut" style="font-size:12px">Foto de lo real del ${String(d.foto).replace("T", " ").slice(0, 16)}. Presupuesto ${d.version ? d.version.id + " · " + esc(d.version.nombre) + " (" + d.version.estado + ")" : "–"}. Todas las cifras salen de los mismos cálculos que el resto de la plataforma.</p>`));
    } });
  UI.onCtx(() => { cache = {}; });
})();
