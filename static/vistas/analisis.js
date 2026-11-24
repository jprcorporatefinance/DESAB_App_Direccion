/* Análisis interactivo: el consolidado o cualquier entidad, presupuesto contra real, con gráficos explicativos. */
"use strict";
(function () {
  const { $, api, el, card, grafDiv, kpis, f, cls, esc, col, seg } = UI;
  const C = UI.ctx, suma = a => (a || []).reduce((x, y) => x + (y || 0), 0);
  const cache = {};
  async function datos() { await UI.ppto.estado(); const k = `${C.version}|${C.entidad}|${C.escenario}`; if (!cache[k]) cache[k] = await api(`/api/analisis/${C.version}?entidad=${encodeURIComponent(C.entidad)}&escenario=${C.escenario}`); return cache[k]; }

  const TODO = ["Ventas", "Costo de ventas", "Bonificaciones de proveedores", "Recuperos y servicios", "Otros ingresos operativos", "Sueldos y cargas", "Gastos fijos", "Gastos semifijos y no recurrentes", "Gastos variables", "Amortizaciones"];
  const mesDrill = (ym, fuente) => UI.drill.abrir({ grupos: TODO, fuente, desde: ym, hasta: ym, entidad: (C.entidad === "Consolidado" ? null : C.entidad), titulo: `Resultado de ${f.mes(ym)}` });

  UI.vista({ id: "analisis", grupo: "Análisis", titulo: "Análisis por entidad", sub: "Elegí el consolidado o una plaza, negocio o área: presupuesto, real, historia y composición", icono: "lupa", filtros: ["version", "entidad", "escenario"],
    render: async root => {
      const d = await datos(), P = d.ppto, R = d.real, cer = d.cerrados, ms = d.meses.map(f.mes), area = d.tipo === "area";
      // WACC del texto: el del Pentágono (cifras canónicas), no escrito a mano (auditoría 24/11/2026)
      if (!cache.cif) cache.cif = await api("/api/pentagono/cifras").catch(() => ({}));
      const EJC = (cache.cif || {}).ej_cerrado || {};
      const txtWacc = EJC.wacc != null ? `el WACC de las fuentes con costo (${f.P(EJC.wacc_cc, 2)} anual en EJ${String(EJC.ej % 100).padStart(2, "0")}; ${f.P(EJC.wacc, 2)} con todas las fuentes)` : "el WACC de las fuentes con costo";
      const vP = suma(P.Ventas), vPc = suma(P.Ventas.slice(0, cer.length)), vR = R ? suma(R.Ventas) : null;
      const resP = suma(P.Resultado), resPc = suma(P.Resultado.slice(0, cer.length)), resR = R ? suma(R.Resultado) : null;
      const gastoP = -(suma(P["Sueldos y cargas"]) + suma(P["Gastos fijos"]) + suma(P["Gastos semifijos y no recurrentes"]) + suma(P["Gastos variables"]));
      const gastoPc = -(["Sueldos y cargas", "Gastos fijos", "Gastos semifijos y no recurrentes", "Gastos variables"].reduce((a, g) => a + suma(P[g].slice(0, cer.length)), 0));
      const gastoR = R ? -(["Sueldos y cargas", "Gastos fijos", "Gastos semifijos y no recurrentes", "Gastos variables"].reduce((a, g) => a + suma(R[g]), 0)) : null;
      const ef = d.entidad_fila, nomRes = d.tipo === "consolidado" ? "EBIT" : "Resultado propio";
      const k = area ? [
        { l: "Estructura presupuestada", v: f.M(gastoP) + " M", s: "del año" },
        { l: `Gasto real ${cer.length ? f.mes(cer[0]) + " a " + f.mes(cer.at(-1)) : ""}`, v: gastoR == null ? "–" : f.M(gastoR) + " M", s: "presupuesto " + f.M(gastoPc) + " M", d: gastoR == null ? "" : f.P(gastoR / gastoPc - 1) + " contra el presupuesto", dc: cls(gastoPc - gastoR), tono: gastoR != null && gastoR > gastoPc * 1.05 ? "neg" : "pos" },
      ] : [
        { l: "Venta presupuestada", v: f.M(vP) + " M", s: "del año" },
        { l: `Venta real ${cer.length ? f.mes(cer[0]) + " a " + f.mes(cer.at(-1)) : ""}`, v: vR == null ? "–" : f.M(vR) + " M", s: "presupuesto " + f.M(vPc) + " M", d: vR == null ? "" : f.P(vR / vPc - 1) + " contra el presupuesto", dc: cls(vR - vPc) },
        { l: "Margen bruto", v: f.P(suma(P["Margen bruto"]) / vP), s: R ? "real " + f.P(suma(R["Margen bruto"]) / vR) : "" },
        { l: nomRes + " presupuestado", v: f.M(resP) + " M", s: f.P(resP / vP) + " de la venta", vc: cls(resP) },
        { l: nomRes + " real", v: resR == null ? "–" : f.M(resR) + " M", s: "presupuesto " + f.M(resPc) + " M", d: resR == null ? "" : f.S(resR - resPc) + " M", dc: cls(resR - resPc), tono: resR == null ? "" : resR >= resPc ? "pos" : "neg" },
      ];
      if (ef) k.push({ l: "EVA del año", v: f.M(ef.eva) + " M", s: "ROIC " + (ef.roic == null ? "–" : f.P(ef.roic)) + " · capital " + f.M(ef.capital) + " M", vc: cls(ef.eva), tono: ef.eva >= 0 ? "pos" : "neg" }, { l: "Dotación", v: f.N(ef.dotacion), s: "personas" });
      if (d.eva) k.push({ l: "EVA del año", v: f.M(d.eva.eva) + " M", s: `NOPAT ${f.M(d.eva.nopat)} − capital ${f.M(d.eva.cargo)}`, vc: cls(d.eva.eva), tono: d.eva.eva >= 0 ? "pos" : "neg" });
      root.innerHTML = kpis(k);

      // fila 1: cascada | flujo del dólar
      const f1 = el('<div class="fila f2"></div>'), g1 = grafDiv("alto"), g2 = grafDiv("alto");
      f1.append(card(area ? "Composición del gasto del área" : "Del margen al " + (ef ? "EVA" : d.tipo === "consolidado" ? "resultado neto" : "resultado"), "Presupuesto del año. Pasá el mouse: cada escalón muestra sus cuentas principales", g1),
        card("A dónde va cada dólar", area ? "El área no vende: su costo se reparte entre los negocios" : "De la venta por rubro al margen, la estructura y el resultado", g2));
      root.append(f1);
      // la cascada arranca en el margen bruto: la venta y el costo (diez veces más grandes) aplastarían el resto; van en el tooltip
      const v0 = d.cascada.find(x => x.n === "Venta"), c0 = d.cascada.find(x => x.n === "Costo");
      const casc = area ? d.cascada.filter(x => !["Venta", "Costo", "Margen bruto", "Bonificaciones"].includes(x.n))
        : d.cascada.filter(x => !["Venta", "Costo"].includes(x.n)).map(x => x.n === "Margen bruto" ? { ...x, nota: `Venta ${f.M(v0.v)} M − costo ${f.M(-c0.v)} M = ${f.P(x.v / (v0.v || 1))} de la venta`, partes: v0.partes } : x);
      G.cascada(g1, casc, { alClic: (i, p) => UI.drill.escalon(p.n, { fuente: "ppto", entidad: (C.entidad === "Consolidado" ? null : C.entidad) }) });
      if (d.flujo.enlaces.length) G.flujo(g2, d.flujo); else g2.innerHTML = '<div class="vacio">Sin flujo de venta para esta entidad.</div>';
      if (d.flujo.faltante > 0) g2.insertAdjacentHTML("afterend", `<div class="aviso">El margen y los recuperos no alcanzan para cubrir la estructura: faltan ${f.M(d.flujo.faltante)} M en el año.</div>`);

      // fila 2: venta histórica | resultado ppto vs real
      const f2 = el('<div class="fila f2"></div>'), g3 = grafDiv(), g4 = grafDiv();
      f2.append(card(area ? "Gasto mes a mes" : "Venta mes a mes: tres años, presupuesto y real", area ? "Millones de USD" : "Millones de USD · mismo orden de meses del ejercicio (julio a junio)", g3),
        card(nomRes + " mes a mes", "Presupuesto contra real (meses cerrados)", g4));
      root.append(f2);
      if (area) {
        const gm = P.Resultado.map(v => -v), gr = R ? R.Resultado.map(v => -v) : [];
        G.barras(g3, { cats: ms, series: [{ n: "Presupuesto", d: gm, slot: 0 }, ...(R ? [{ n: "Real", d: d.meses.map((m, i) => i < gr.length ? gr[i] : null), slot: 1 }] : [])] });
      } else {
        const ser = Object.entries(d.historia).map(([e, h], i) => ({ n: e + " real", d: h.Ventas, slot: [4, 6, 2][i] ?? i, punteada: true }));
        ser.push({ n: "Presupuesto", d: P.Ventas, slot: 0 });
        if (R) ser.push({ n: "Real EJ" + String(d.ej).slice(2), d: d.meses.map((m, i) => i < R.Ventas.length ? R.Ventas[i] : null), slot: 3 });
        G.lineas(g3, { x: ms, series: ser, nota: j => { const h = Object.values(d.historia).map(x => x.Ventas ? x.Ventas[j] : null).filter(x => x != null); const prom = h.length ? suma(h) / h.length : null; return prom ? `Promedio de los tres años: ${f.M(prom)} M · presupuesto ${f.P(P.Ventas[j] / prom - 1)} sobre ese promedio` : ""; } });
      }
      G.barras(g4, { alClic: (j, si) => mesDrill(d.meses[j], si === 1 || j < cer.length ? "real" : "ppto"), cats: ms, series: [{ n: "Presupuesto", d: P.Resultado, slot: 0 }, ...(R ? [{ n: "Real", d: d.meses.map((m, i) => i < R.Resultado.length ? R.Resultado[i] : null), slot: 1 }] : [])], nota: j => R && j < R.Resultado.length ? `Diferencia ${f.S(R.Resultado[j] - P.Resultado[j])} M` : "Mes sin cierre todavía" });

      // fila 3: cintas | composición del gasto (treemap)
      // cintas de ranking + explorador del gasto en cascada (se abre en el mismo lugar hasta la operación)
      const g5 = grafDiv("alto");
      root.append(card(d.cintas.titulo, "Cintas: el alto es el monto y el orden es el ranking del mes; la cinta sigue a cada uno entre meses. Tocá una cinta para ver su composición en ese mes.", g5));
      if (d.cintas.series.length > 1) { const chC = G.cintas(g5, { cats: ms, series: d.cintas.series.slice(0, 12) });
        if (chC) chC.on("click", q => { const [j, i] = q.data, ser = d.cintas.series[i], ym = d.meses[j], fu = j < cer.length ? "real" : "ppto";
          UI.drill.abrir(C.entidad === "Consolidado" ? { grupos: TODO, fuente: fu, desde: ym, hasta: ym, entidad: ser.n, titulo: `${ser.n} · ${f.mes(ym)}` }
            : { grupos: ["Ventas", "Costo de ventas"], fuente: fu, desde: ym, hasta: ym, entidad: C.entidad, titulo: `${C.entidad} · ${f.mes(ym)}` }); }); } else g5.innerHTML = '<div class="vacio">Hace falta más de una serie para las cintas.</div>';
      const exp = el('<div></div>');
      root.append(card("En qué se va la estructura", "Cascada por grupo de centros de costo, con monto y % de la venta. Tocá una barra: se abre por sucursal o área, después por cuenta, después las operaciones y la ficha de cada una.", exp));
      const fuente0 = cer.length ? "real" : "ppto";
      UI.drill.panel(exp, { grupos: UI.drill.ESTRUCTURA, fuente: fuente0, desde: d.meses[0], hasta: fuente0 === "real" ? cer.at(-1) : d.meses.at(-1), entidad: (C.entidad === "Consolidado" ? null : C.entidad), titulo: (C.entidad === "Consolidado" ? null : C.entidad) || "Todos los centros de costo" });

      // fila 4: rubros | deudores
      if (!area) {
        const f4 = el('<div class="fila f2"></div>'), g7 = grafDiv(), g8 = grafDiv();
        const rb = Object.keys(d.rubros.ppto).filter(r => d.rubros.ppto[r].venta > 0);
        f4.append(card("Venta y margen por rubro", "Presupuesto a la fecha contra real (millones de USD); el tooltip trae el margen de cada uno", g7), card("Deudores", "Saldo al cierre de cada mes: presupuesto contra real", g8));
        root.append(f4);
        G.barras(g7, { alClic: (j, si) => UI.drill.abrir({ grupos: ["Ventas"], fuente: si === 1 ? "real" : "ppto", desde: d.meses[0], hasta: cer.at(-1) || d.meses[0], entidad: (C.entidad === "Consolidado" ? null : C.entidad), titulo: "Venta y costo" }), cats: rb, series: [{ n: "Presupuesto a la fecha", d: rb.map(r => (d.rubros.ppto_cerrado[r] || {}).venta || 0), slot: 0 }, { n: "Real", d: rb.map(r => (d.rubros.real[r] || {}).venta || 0), slot: 1 }],
          nota: j => { const r = rb[j], p = d.rubros.ppto_cerrado[r] || {}, q = d.rubros.real[r] || {}; return `Margen presupuestado ${p.venta ? f.P(p.margen / p.venta) : "–"} · real ${q.venta ? f.P(q.margen / q.venta) : "–"}`; } });
        if (d.deudores) G.lineas(g8, { x: ms, series: [{ n: "Presupuesto", d: d.deudores.ppto, slot: 0 }, ...(d.deudores.real ? [{ n: "Real", d: d.meses.map((m, i) => i < d.deudores.real.length ? d.deudores.real[i] : null), slot: 1 }] : [])], nota: `Cada 10 días de cobro de más es capital que cuesta ${txtWacc}.` });
        else g8.innerHTML = '<div class="vacio">Sin deudores para esta entidad.</div>';
      }

      // fila 5: dispersión entre entidades con ejes elegibles
      const ejes = { eva: ["Capital", "capital", "M", "EVA", "eva", "M", "Arriba de la línea crean valor; a la derecha usan más capital"],
        precio: ["Días de cobro promedio", "dias_cobro", "d", "Margen bruto %", "margen_pct", "%", "¿Se cobra el plazo? Más días deberían tener más margen"],
        real: ["Venta real contra presupuesto", "cumplimiento", "%", "Margen real − presupuesto", "desvio_margen", "%", "Arriba a la derecha: venden más y con mejor margen"] };
      let eje = C._eje || "eva";
      const g9 = grafDiv("alto"), c9 = card("Comparación entre plazas y negocios", ejes[eje][6] + ". Tocá un punto para analizar esa entidad.", g9);
      $(".cab", c9).append(seg([["eva", "Valor"], ["precio", "Precio y plazo"], ["real", "Real a la fecha"]], eje, v => { eje = C._eje = v; pintar9(); $(".nota", c9).textContent = ejes[v][6] + ". Tocá un punto para analizar esa entidad."; }));
      root.append(c9);
      const pintar9 = () => { const e = ejes[eje], pts = d.dispersion.filter(p => p[e[1]] != null && p[e[4]] != null);
        const ch = G.dispersion(g9, { puntos: pts.map(p => ({ n: p.n, x: p[e[1]], y: p[e[4]], r: p.ventas, g: p.n === C.entidad ? "Seleccionada" : p.tipo === "plaza" ? "Plazas" : "Negocios", txt: `Venta ${f.M(p.ventas)} M · EVA ${f.M(p.eva)} M · ROIC ${p.roic == null ? "–" : f.P(p.roic)}` })),
          grupos: ["Plazas", "Negocios", "Seleccionada"].filter(g => pts.some(p => (p.n === C.entidad ? "Seleccionada" : p.tipo === "plaza" ? "Plazas" : "Negocios") === g)), ejes: { x: { t: e[0], u: e[2] }, y: { t: e[3], u: e[5] }, r: { t: "Venta", u: "M" } }, cuadrantes: { x0: eje === "precio" ? suma(pts.map(p => p.dias_cobro)) / pts.length : 0, y0: eje === "precio" ? suma(pts.map(p => p.margen_pct)) / pts.length : 0 } });
        if (ch) { ch.off("click"); ch.on("click", q => q.data && q.data.p && UI.setCtx("entidad", q.data.p.n)); } };
      pintar9();
    } });
})();
