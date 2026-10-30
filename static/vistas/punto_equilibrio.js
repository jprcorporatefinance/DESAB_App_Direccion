/* Punto de equilibrio económico, financiero y de caja, mes a mes y por familia de negocio.
   El servidor manda, por mes, la venta y la contribución de cada familia, los montos fijos de cada umbral y las obligaciones
   de caja (/api/punto_equilibrio/datos). Acá se calculan los tres puntos, la mezcla óptima por familia y los gráficos:
   cambiar el mes, la mezcla o la flexibilidad no vuelve a pedir nada al servidor. */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, tabla, seg, f, esc, col, ctx } = UI;
  let D = null, Dvid = undefined;
  const UMB = [
    { k: "economico", n: "Económico", s: "--s1", que: "La contribución paga la estructura: fijos, semifijos, cargos internos y amortizaciones. Resultado operativo (EBIT) = 0." },
    { k: "financiero", n: "Financiero", s: "--s2", que: "Además paga el resultado financiero del mes: intereses y gastos bancarios, exposición a la inflación y diferencia de cambio, neto de los intereses cobrados a los clientes. Resultado antes de impuestos = 0." },
    { k: "caja", n: "De caja", s: "--s3", que: "Paga todas las obligaciones del mes que no dependen de cuánto se vende: sueldos y gastos que salen de caja (sin amortizaciones), intereses, impuesto a las ganancias, inversiones y dividendos. Supone que lo vendido se cobra y lo comprado se paga al mismo ritmo; el desfase con los proveedores se ve abajo, en «Lo que vence en el mes»." },
  ];
  const st = { mezcla: "mes", flex: 30, deuda: false };
  const M = x => f.M(x, Math.abs(x) < 1e7 ? 2 : 1) + " M";
  const uFmt = (q, fam) => q == null || !isFinite(q) ? "–" : fam.id === "serv" ? f.usd(q) : `${f.N(q, q < 100 ? 1 : 0)} ${esc(fam.unidad)}`;

  /* --------------------------------------------------------------- cálculo de un mes */
  function calcMes(x, op = st) {
    const fams = x.familias.map((g, i) => ({ ...g, fam: D.familias[i], r: g.venta > 0 ? g.contrib / g.venta : 0 }));
    const V = fams.reduce((a, g) => a + Math.max(g.venta, 0), 0);
    const C = fams.reduce((a, g) => a + g.contrib, 0);
    const r = V > 0 ? C / V : 0;
    const U = x.umbrales;
    const opc = Object.values(U.caja.opcional || {}).reduce((a, v) => a + v, 0);
    const F = { economico: U.economico.total, financiero: U.financiero.total, caja: U.caja.total + (op.deuda ? opc : 0),
                eva: U.economico.total - (x.financiero.cobrado || 0) + (x.eva_cargo || 0) };
    const pe = {};
    for (const k in F) pe[k] = r <= 0 ? null : Math.max(F[k], 0) / r;
    const asign = {};
    for (const k of ["economico", "financiero", "caja", "eva"]) asign[k] = pe[k] == null ? null : mezcla(fams, V, pe[k], F[k], op);
    return { x, fams, V, C, r, F, pe, asign, opc };
  }

  /* Venta de cada familia en el punto: con la mezcla del mes (proporcional) o con la mezcla óptima. La óptima minimiza la
     venta total que hace falta para cubrir F (problema lineal con una sola restricción: se resuelve exacto llenando primero
     las familias de mayor contribución por dólar), con cada familia entre ±flex % de lo que le toca con la mezcla del mes. */
  function mezcla(fams, V, pe, F, op) {
    const base = fams.map(g => V > 0 && g.venta > 0 ? pe * g.venta / V : 0);
    if (op.mezcla !== "optima") return { venta: base, total: pe, falta: 0 };
    const fx = op.flex / 100, lo = base.map(b => b * (1 - fx)), hi = base.map(b => b * (1 + fx));
    const v = lo.slice();
    let cub = fams.reduce((a, g, i) => a + g.r * v[i], 0);
    const orden = fams.map((g, i) => i).filter(i => fams[i].r > 0).sort((a, b) => fams[b].r - fams[a].r);
    for (const i of orden) {
      if (cub >= F) break;
      const sube = Math.min(hi[i] - lo[i], (F - cub) / fams[i].r);
      v[i] += sube; cub += sube * fams[i].r;
    }
    return { venta: v, total: v.reduce((a, b) => a + b, 0), falta: Math.max(0, F - cub) };
  }

  /* --------------------------------------------------------------- gráfico principal: contribución contra los tres umbrales */
  function grafPrincipal(div, R) {
    const t2 = col("--text-2"), mu = col("--muted"), sup = col("--surface");
    const xs = [R.V, R.pe.economico, R.pe.financiero, R.pe.caja, R.pe.eva].filter(v => v != null && isFinite(v));
    const xmax = Math.max(...xs, 1) * 1.22, N = 80, paso = xmax / N;
    const pts = Array.from({ length: N + 1 }, (_, i) => i * paso);
    const nivel = k => pts.map(v => [v, R.F[k]]);
    const ser = [{
      name: "Contribución", type: "line", data: pts.map(v => [v, R.r * v]), symbol: "none", z: 3,
      lineStyle: { width: 2.5, color: col("--text") }, itemStyle: { color: col("--text") },
      areaStyle: { color: { type: "linear", x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: col("--accent-bg") }, { offset: 1, color: "transparent" }] }, opacity: .9 },
      markLine: { silent: true, symbol: "none", lineStyle: { color: mu, type: [4, 4], width: 1.5 },
        label: { formatter: `Venta de ${f.mes(R.x.ym)}\n${M(R.V)}`, color: t2, fontSize: 11, position: "insideEndTop" },
        data: [{ xAxis: R.V }] },
    }];
    UMB.forEach(u => {
      ser.push({ name: `Umbral ${u.n.toLowerCase()}`, type: "line", data: nivel(u.k), symbol: "none", z: 2,
        lineStyle: { width: 1.5, color: col(u.s), type: "solid", opacity: .75 }, itemStyle: { color: col(u.s) } });
    });
    ser.push({ name: "Referencia EVA = 0", type: "line", data: nivel("eva"), symbol: "none", z: 1,
      lineStyle: { width: 1.2, color: mu, type: [2, 4] }, itemStyle: { color: mu } });
    // los tres puntos (y el de EVA, más chico): marcas grandes con anillo del color de la superficie y etiqueta directa
    const puntos = UMB.filter(u => R.pe[u.k] != null).map(u => ({
      name: u.n, value: [R.pe[u.k], R.F[u.k]], k: u.k,
      itemStyle: { color: col(u.s), borderColor: sup, borderWidth: 3 }, symbolSize: 18,
      label: { show: true, formatter: `${u.n}\n${M(R.pe[u.k])}`, position: "left", distance: 10, color: col("--text"), fontWeight: 600, fontSize: 11.5, lineHeight: 15 },
    }));
    if (R.pe.eva != null) puntos.push({ name: "EVA = 0", value: [R.pe.eva, R.F.eva], k: "eva", symbolSize: 11,
      itemStyle: { color: sup, borderColor: mu, borderWidth: 2 }, label: { show: true, formatter: `EVA = 0 · ${M(R.pe.eva)}`, position: "bottom", distance: 8, color: t2, fontSize: 11 } });
    ser.push({ name: "_puntos", type: "scatter", data: puntos, z: 5, labelLayout: { hideOverlap: false, moveOverlap: "shiftY" } });

    const tipPunto = k => {
      const u = UMB.find(z => z.k === k), pe = R.pe[k], ms = R.V > 0 ? (R.V - pe) / R.V : null;
      const partes = k === "eva" ? null : (R.x.umbrales[k].partes || {});
      let h = `<div style="margin-top:6px;padding-top:6px;border-top:1px solid ${col("--line")}"><b style="color:${k === "eva" ? mu : col(u.s)}">● ${u ? "Punto " + u.n.toLowerCase() : "Referencia EVA = 0"}: ${M(pe)}</b>`;
      h += `<div style="color:${t2};margin:2px 0 4px">${esc(u ? u.que : "Además paga el costo del capital operativo del mes con el WACC del presupuesto (" + f.P(D.wacc, 1) + "): es la venta que crea valor.")}</div>`;
      if (partes) h += Object.entries(partes).filter(([, v]) => Math.abs(v) > 500).map(([n, v]) => `<div style="display:flex;justify-content:space-between;gap:10px"><span>${esc(n)}</span><b>${M(v)}</b></div>`).join("");
      if (k === "caja" && st.deuda && R.opc) h += `<div style="display:flex;justify-content:space-between;gap:10px"><span>Cancelación neta de deuda bancaria</span><b>${M(R.opc)}</b></div>`;
      h += `<div style="margin-top:4px">Fijo a cubrir <b>${M(R.F[k])}</b> ÷ contribución ${f.P(R.r, 1)} = <b>${M(pe)}</b> de venta</div>`;
      if (ms != null) h += `<div style="color:${ms >= 0 ? col("--pos") : col("--neg")}">${ms >= 0 ? "La venta del mes lo supera en " + f.P(ms, 0) + " (margen de seguridad)" : "Faltaron " + M(pe - R.V) + " de venta (" + f.P(-ms, 0) + ")"}</div>`;
      return h + "</div>";
    };
    const o = G.merge(G.base(), {
      grid: { left: 8, right: 24, top: 26, bottom: 40, containLabel: true },
      legend: { data: ["Contribución", ...UMB.map(u => `Umbral ${u.n.toLowerCase()}`), "Referencia EVA = 0"] },
      tooltip: { trigger: "axis", axisPointer: { type: "line" }, formatter: ps => {
        const v = ps[0].value[0], c = R.r * v;
        let h = `<b>Si se venden ${M(v)}</b><div style="color:${t2}">con la mezcla de ${f.mes(R.x.ym)} la contribución es ${M(c)} (${f.P(R.r, 1)})</div>`;
        const res = [["Resultado operativo (EBIT)", "economico", col("--s1")], ["Resultado antes de impuestos", "financiero", col("--s2")], ["Caja después de las obligaciones", "caja", col("--s3")], ["EVA del mes", "eva", mu]];
        h += res.map(([n, k, c0]) => { const y = c - R.F[k]; return `<div style="display:flex;justify-content:space-between;gap:12px;align-items:center"><span><i style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${c0};margin-right:7px"></i>${n}</span><b style="color:${y >= 0 ? col("--pos") : col("--neg")}">${y >= 0 ? "+" : "−"}${M(Math.abs(y))}</b></div>`; }).join("");
        const cerca = ["economico", "financiero", "caja", "eva"].find(k => R.pe[k] != null && Math.abs(R.pe[k] - v) <= paso * 1.5);
        if (cerca) h += tipPunto(cerca);
        return h; } },
      xAxis: { type: "value", min: 0, max: xmax, name: "Venta del mes", nameLocation: "middle", nameGap: 26, axisLabel: { formatter: v => f.M(v, 1) } },
      yAxis: { type: "value", min: 0, name: "Contribución y fijos (M USD)", nameTextStyle: { align: "left" }, axisLabel: { formatter: v => f.M(v, 1) } },
      series: ser,
    });
    G.montar(div, o);
  }

  /* --------------------------------------------------------------- mes a mes */
  function grafSerie(div, todos, ymSel, alClic) {
    const meses = todos.map(R => R.x.ym), cerrado = D.cerrado;
    const ini = meses.findIndex(m => m > cerrado);
    const ser = [{
      name: "Venta del mes", type: "bar", barMaxWidth: 22, z: 1,
      data: todos.map(R => ({ value: R.V, itemStyle: { color: R.x.ym === ymSel ? col("--text-2") : col(R.x.fuente === "real" ? "--line-2" : "--surface-3"),
        borderColor: R.x.fuente === "real" ? "transparent" : col("--line-2"), borderWidth: R.x.fuente === "real" ? 0 : 1, borderType: "dashed", borderRadius: [4, 4, 0, 0] } })),
      markArea: ini >= 0 ? { silent: true, itemStyle: { color: col("--surface-2"), opacity: .7 }, label: { show: true, position: "insideTop", color: col("--muted"), fontSize: 11, formatter: "Presupuesto" },
        data: [[{ xAxis: meses[ini] }, { xAxis: meses[meses.length - 1] }]] } : undefined,
    }];
    // un mes con contribución casi nula lleva el punto a cientos de millones y aplasta al resto: se corta la escala en 1,6 veces
    // la mayor venta y el punto cortado se marca con un triángulo (el tooltip da el valor verdadero)
    const tope = Math.max(...todos.map(R => R.V)) * 1.6;
    UMB.forEach(u => ser.push({ name: `Punto ${u.n.toLowerCase()}`, type: "line", symbol: "circle", symbolSize: 7, connectNulls: false,
      data: todos.map(R => R.pe[u.k] == null ? null : R.pe[u.k] > tope ? { value: tope, symbol: "triangle", symbolSize: 11 } : R.pe[u.k]),
      lineStyle: { width: 2, color: col(u.s) }, itemStyle: { color: col(u.s), borderColor: col("--surface"), borderWidth: 1.5 } }));
    const o = G.merge(G.base(), {
      grid: { bottom: 64 },
      legend: { bottom: 0 },
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, formatter: ps => {
        const R = todos[ps[0].dataIndex];
        let h = `<b>${f.mes(R.x.ym)}</b> <span style="color:${col("--muted")}">· ${R.x.fuente === "real" ? "real" : "presupuesto"}</span>`;
        h += `<div style="display:flex;justify-content:space-between;gap:12px"><span>Venta del mes</span><b>${M(R.V)}</b></div>`;
        h += `<div style="display:flex;justify-content:space-between;gap:12px;color:${col("--text-2")}"><span>Contribución</span><span>${f.P(R.r, 1)}</span></div>`;
        UMB.forEach(u => { const pe = R.pe[u.k]; const ms = pe != null && R.V ? (R.V - pe) / R.V : null;
          h += `<div style="display:flex;justify-content:space-between;gap:12px;align-items:center"><span><i style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${col(u.s)};margin-right:7px"></i>${u.n}</span><b>${pe == null ? "sin equilibrio" : M(pe)}</b><span style="color:${ms == null ? col("--muted") : ms >= 0 ? col("--pos") : col("--neg")};min-width:52px;text-align:right">${ms == null ? "" : (ms >= 0 ? "+" : "−") + f.P(Math.abs(ms), 0)}</span></div>`; });
        if (UMB.some(u => R.pe[u.k] > tope)) h += `<div style="margin-top:4px;color:${col("--text-2")}">▲ Fuera de escala: con una contribución de ${f.P(R.r, 1)} el punto se dispara (el gráfico corta en ${M(tope)}).</div>`;
        h += `<div style="margin-top:4px;color:${col("--muted")}">El % es el margen de seguridad: cuánto la venta supera (o no alcanza) al punto. Tocá la barra para ver el mes.</div>`;
        return h; } },
      xAxis: { type: "category", data: meses.map(f.mes), axisLabel: { interval: meses.length > 30 ? 2 : 0, rotate: 45, fontSize: 10.5 } },
      yAxis: { type: "value", max: tope, axisLabel: { formatter: v => f.M(v, 0) } },
      series: ser,
    });
    const ch = G.montar(div, o);
    if (ch) { ch.off("click"); ch.on("click", q => alClic(todos[q.dataIndex].x.ym)); }
  }

  /* --------------------------------------------------------------- por familia */
  function grafFamilias(div, R) {
    const fams = R.fams.filter(g => g.venta > 0);
    const idx = fams.map(g => R.fams.indexOf(g));
    const ser = UMB.filter(u => R.asign[u.k]).map(u => ({ name: `Punto ${u.n.toLowerCase()}`, type: "bar", barMaxWidth: 12, barGap: "18%",
      data: idx.map(i => R.asign[u.k].venta[i]), itemStyle: { color: col(u.s), borderRadius: [0, 4, 4, 0] } }));
    ser.push({ name: `Vendido en ${f.mes(R.x.ym)}`, type: "scatter", symbol: "diamond", symbolSize: 13, z: 5, data: fams.map(g => g.venta),
      itemStyle: { color: col("--text"), borderColor: col("--surface"), borderWidth: 2 } });
    const o = G.merge(G.base(), {
      grid: { left: 8, right: 24, top: 8, bottom: 34, containLabel: true },
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, formatter: ps => {
        const g = fams[ps[0].dataIndex], i = R.fams.indexOf(g), fam = g.fam, p = g.precio;
        let h = `<b>${esc(fam.nombre)}</b><div style="color:${col("--text-2")};max-width:340px">${esc(fam.que)}</div>`;
        h += `<div style="margin-top:4px;display:grid;grid-template-columns:auto auto;gap:1px 12px">
          <span>Contribución por dólar vendido</span><b style="color:${g.r >= 0 ? col("--text") : col("--neg")}">${f.P(g.r, 1)}</b>
          ${fam.id !== "serv" ? `<span>Precio medio</span><b>${p ? f.N(p, p < 50 ? 2 : 0) + " USD / " + esc(fam.unidad) : "–"}</b>
          <span>Contribución por ${esc(fam.unidad)}</span><b>${p ? f.N(p * g.r, p * Math.abs(g.r) < 50 ? 2 : 0) + " USD" : "–"}</b>` : ""}
          <span>Vendido en ${f.mes(R.x.ym)}</span><b>${M(g.venta)}${fam.id !== "serv" && p ? " · " + uFmt(g.venta / p, fam) : ""}</b></div>`;
        UMB.forEach(u => { const a = R.asign[u.k]; if (!a) return; const v = a.venta[i];
          h += `<div style="display:flex;justify-content:space-between;gap:12px;align-items:center"><span><i style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${col(u.s)};margin-right:7px"></i>${u.n}</span><b>${M(v)}</b><span>${p ? uFmt(v / p, fam) : ""}</span></div>`; });
        if (g.r < 0) h += `<div style="margin-top:4px;color:${col("--neg")}">Contribución negativa: cada unidad más aleja el equilibrio. La mezcla óptima la deja en su mínimo.</div>`;
        return h; } },
      xAxis: { type: "value", axisLabel: { formatter: v => f.M(v, 1) }, name: "Venta necesaria (M USD)", nameLocation: "middle", nameGap: 24 },
      yAxis: { type: "category", inverse: true, data: fams.map(g => g.fam.nombre), axisLabel: { fontSize: 11.5, color: col("--text-2") } },
      series: ser,
    });
    G.montar(div, o);
  }

  function tablaFamilias(R) {
    const filas = R.fams.filter(g => g.venta > 0).map(g => {
      const i = R.fams.indexOf(g), p = g.precio, o = { familia: g.fam.nombre, fam: g.fam, r: g.r, precio: p, q: g.q_real, qf: g.q_fisico, venta: g.venta };
      UMB.forEach(u => { const a = R.asign[u.k]; o[u.k] = a ? a.venta[i] : null; o[u.k + "_q"] = a && p ? a.venta[i] / p : null; });
      return o;
    });
    const celda = k => (v, r) => r[k] == null ? "–" : `<b>${uFmt(r[k + "_q"], r.fam)}</b><br><span class="mut" style="font-size:11px">${M(r[k])}${r.q && r[k + "_q"] != null && r.fam.id !== "serv" ? " · " + f.P(r[k + "_q"] / r.q, 0) + " de lo vendido" : ""}</span>`;
    return tabla([
      { t: "Familia", k: "familia", x: true, fmt: (v, r) => `<span data-tip="${esc(r.fam.que)}" data-tip-t="${esc(v)}">${esc(v)}</span><br><span class="mut" style="font-size:11px">${esc(r.fam.unidad_larga)}</span>` },
      { t: "Contribución", k: "r", fmt: v => `<span class="${v < 0 ? "neg" : ""}">${f.P(v, 1)}</span>` },
      { t: "Precio medio", k: "precio", fmt: (v, r) => r.fam.id === "serv" ? "–" : v ? `${f.N(v, v < 50 ? 2 : 0)} <span class="mut">USD/${esc(r.fam.unidad)}</span>` : "–" },
      { t: `Vendido en ${f.mes(R.x.ym)}`, k: "q", fmt: (v, r) => `${r.fam.id === "serv" ? f.usd(r.venta) : v != null ? uFmt(v, r.fam) : uFmt(r.precio ? r.venta / r.precio : null, r.fam)}<br><span class="mut" style="font-size:11px">${M(r.venta)}${v == null && r.fam.id !== "serv" ? " · presup." : ""}${r.qf != null && r.fam.id !== "serv" ? ` · <span data-tip="Unidades equivalentes = venta de la familia ÷ precio medio de su unidad principal (todo el mix valorizado a ese precio). Lo medido sólo en ${esc(r.fam.unidad)} en el kardex fue ${uFmt(r.qf, r.fam)}." data-tip-t="Unidades equivalentes">equiv.</span>` : ""}</span>` },
      ...UMB.map(u => ({ t: `<span style="color:${col(u.s)}">●</span> ${u.n}`, k: u.k, fmt: celda(u.k) })),
    ], filas);
  }

  /* --------------------------------------------------------------- lo que vence en el mes */
  function cascadaCaja(div, R) {
    const c = R.x.caja, U = R.x.umbrales.caja.partes;
    if (c.cobranza == null) { div.replaceWith(el(`<div class="vacio">Sin balance para medir la cobranza y los pagos de este mes.</div>`)); return null; }
    const pasos = [{ n: "Cobranza del mes", v: c.cobranza, total: true, nota: R.x.fuente === "real" ? "Venta del mes menos el aumento de los créditos por ventas (incluye IVA y cobros en granos)." : "Cobranza del presupuesto: venta menos el aumento de deudores con los días de cobro de cada plaza." },
      { n: "Proveedores", v: -c.pago_proveedores, nota: "Compras del mes menos el aumento de la deuda comercial: lo que efectivamente se pagó (o se paga) a los proveedores, sea de lo vendido este mes o de antes." }];
    const mapa = [["Sueldos y cargas", "Sueldos y cargas"], ["Otros gastos de estructura (sin amortizaciones)", "Otros gastos"], ["Intereses y gastos bancarios", "Intereses"], ["Intereses cobrados a clientes", "Int. cobrados"], ["Impuesto a las ganancias", "Ganancias"], ["Inversiones en bienes de uso", "Inversiones"], ["Dividendos", "Dividendos"]];
    mapa.forEach(([k, n]) => { const v = U[k]; if (v && Math.abs(v) > 500) pasos.push({ n, v: -v }); });
    if (st.deuda && R.opc) pasos.push({ n: "Deuda bancaria", v: -R.opc, nota: "Cancelación neta de deuda bancaria del mes (en lo real incluye la baja en dólares de la deuda en pesos)." });
    const neto = pasos.reduce((a, p) => a + p.v, 0);
    pasos.push({ n: neto >= 0 ? "Sobra" : "Falta", v: neto, total: true, nota: neto >= 0 ? "La cobranza alcanzó para todo lo que venció: el excedente baja deuda o queda en caja." : "La cobranza no alcanzó: la diferencia la cubre la caja inicial (" + M(c.caja_inicial || 0) + ") o la deuda bancaria." });
    G.cascada(div, pasos, { unidad: "M" });
    return neto;
  }

  /* --------------------------------------------------------------- pantalla */
  UI.vista({
    id: "punto-equilibrio", grupo: "Análisis", modulo: "punto_equilibrio", titulo: "Punto de equilibrio", icono: "grafico", filtros: ["version"],
    sub: "Cuánto hay que vender cada mes —y cuántas unidades de cada familia— para cubrir la estructura, el costo financiero y todas las obligaciones del mes",
    render: async root => {
      const vid = ctx.version || "";
      if (!D || Dvid !== vid) { D = await api(`/api/punto_equilibrio/datos${vid ? "?vid=" + vid : ""}`); Dvid = vid; }
      const meses = D.meses;
      if (!meses.length) { root.append(el(`<div class="vacio">Sin meses para calcular.</div>`)); return; }
      let ym = ctx.peMes && meses.find(x => x.ym === ctx.peMes) ? ctx.peMes : (meses.filter(x => x.ym <= D.cerrado).pop() || meses[meses.length - 1]).ym;
      const pintar = () => { root.innerHTML = ""; dibujar(root, ym, n => { ym = n; ctx.peMes = n; pintar(); }); };
      pintar();
    }
  });

  function dibujar(root, ym, ir) {
    const meses = D.meses, x = meses.find(m => m.ym === ym), R = calcMes(x);
    // ---- controles: mes, mezcla, flexibilidad y deuda
    const opts = g => meses.filter(m => m.fuente === g).map(m => `<option value="${m.ym}" ${m.ym === ym ? "selected" : ""}>${f.mes(m.ym)}</option>`).reverse().join("");
    const ctl = el(`<div class="pe-ctl">
      <div class="filtro"><label>Mes</label><select id="pe-mes"><optgroup label="Real (cerrado a ${f.mes(D.cerrado)})">${opts("real")}</optgroup>${meses.some(m => m.fuente !== "real") ? `<optgroup label="Presupuesto${D.version ? " v" + D.version.id : ""}">${opts("presupuesto")}</optgroup>` : ""}</select></div>
      <div class="pe-nav"><button class="btn chico" id="pe-ant" title="Mes anterior">‹</button><button class="btn chico" id="pe-sig" title="Mes siguiente">›</button></div>
      <div class="filtro"><label>Mezcla por familia</label><span id="pe-mezcla"></span></div>
      <div class="filtro pe-flex" ${st.mezcla === "optima" ? "" : 'style="opacity:.45"'}><label>Cuánto puede moverse cada familia: <b id="pe-flex-v">±${st.flex} %</b></label><input type="range" id="pe-flex" min="0" max="100" step="5" value="${st.flex}" ${st.mezcla === "optima" ? "" : "disabled"}></div>
      <label class="pe-chk" data-tip="La deuda bancaria de DESAB es casi toda renovable (línea, pagarés, descubierto). En lo real, su baja en dólares incluye la licuación de la deuda en pesos. Por eso no entra al punto de caja salvo que se pida." data-tip-t="Cancelación de deuda bancaria"><input type="checkbox" id="pe-deuda" ${st.deuda ? "checked" : ""}> Sumar la cancelación neta de deuda bancaria del mes${R.opc ? ` (${M(R.opc)})` : ""}</label>
    </div>`);
    const i = meses.indexOf(x);
    UI.$("#pe-mes", ctl).onchange = e => ir(e.target.value);
    UI.$("#pe-ant", ctl).disabled = i === 0; UI.$("#pe-sig", ctl).disabled = i === meses.length - 1;
    UI.$("#pe-ant", ctl).onclick = () => ir(meses[i - 1].ym); UI.$("#pe-sig", ctl).onclick = () => ir(meses[i + 1].ym);
    UI.$("#pe-mezcla", ctl).append(seg([["mes", "Del mes"], ["optima", "Óptima"]], st.mezcla, v => { st.mezcla = v; ir(ym); }));
    const fl = UI.$("#pe-flex", ctl); fl.oninput = () => UI.$("#pe-flex-v", ctl).textContent = `±${fl.value} %`; fl.onchange = () => { st.flex = +fl.value; ir(ym); };
    UI.$("#pe-deuda", ctl).onchange = e => { st.deuda = e.target.checked; ir(ym); };
    root.append(ctl);

    if (x.fuente !== "real") root.append(el(`<div class="aviso info">${f.mes(ym)} es un mes del presupuesto${D.version ? ` (versión ${D.version.id}: ${esc(D.version.nombre)})` : ""}: venta, márgenes, estructura y obligaciones salen del plan; las unidades, del precio del mismo mes del último año real.</div>`));
    if (R.r <= 0) root.append(el(`<div class="aviso err">En ${f.mes(ym)} la contribución total es ${f.P(R.r, 1)}: con esa mezcla y esos márgenes no hay volumen que alcance el equilibrio.</div>`));

    // ---- números de cabecera
    const ms = k => R.pe[k] == null || !R.V ? null : (R.V - R.pe[k]) / R.V;
    const kp = [{ l: `Venta de ${f.mes(ym)}`, v: M(R.V), s: `Contribución ${f.P(R.r, 1)} · ${M(R.C)}`, ayuda: "Venta de las siete familias y lo que queda después del costo, los gastos variables y las bonificaciones de proveedores." }];
    UMB.forEach(u => { const m = ms(u.k);
      kp.push({ l: `<span style="color:${col(u.s)}">●</span> Punto ${u.n.toLowerCase()}`, v: R.pe[u.k] == null ? "–" : M(R.pe[u.k]), tono: m == null ? "" : m >= 0 ? "" : "av",
        s: `Cubre ${M(R.F[u.k])} de fijos`, d: m == null ? "" : m >= 0 ? `Margen de seguridad ${f.P(m, 0)}` : `Faltaron ${M(R.pe[u.k] - R.V)}`, dc: m == null ? "" : m >= 0 ? "pos" : "neg", ayuda: u.que }); });
    root.append(el(kpis(kp)));

    // ---- gráfico principal
    const g1 = grafDiv("alto");
    const leyenda = el(`<div class="pe-puntos">${UMB.map(u => { const pe = R.pe[u.k], m = ms(u.k), P = R.x.umbrales[u.k].partes;
      const top = Object.entries(P).filter(([, v]) => v > 500).sort((a, b) => b[1] - a[1]).slice(0, 3).map(([n, v]) => `${esc(n)} ${M(v)}`).join(" · ");
      return `<div class="pe-punto" style="--c:${col(u.s)}"><div class="pe-p-t"><i></i>Punto ${u.n.toLowerCase()}</div><div class="pe-p-v">${pe == null ? "–" : M(pe)}</div>
        <div class="pe-p-s">${esc(u.que)}</div><div class="pe-p-s mut">${top}</div>
        ${m == null ? "" : `<div class="pe-p-m ${m >= 0 ? "pos" : "neg"}">${m >= 0 ? "La venta del mes lo superó en " + f.P(m, 0) : "La venta del mes quedó " + f.P(-m, 0) + " abajo"}</div>`}</div>`; }).join("")}</div>`);
    const c1 = el("<div></div>"); c1.append(g1, leyenda);
    root.append(card(`Los tres puntos de equilibrio de ${f.mes(ym)}`,
      `La línea negra es la contribución que deja cada dólar vendido con la mezcla de ${f.mes(ym)} (${f.P(R.r, 1)}). Cada línea de color es un umbral fijo: donde la contribución lo cruza está el punto de equilibrio. Pasá el mouse sobre el gráfico: a cada nivel de venta muestra el resultado en los tres umbrales y, cerca de un punto, qué lo forma.`, c1));
    setTimeout(() => grafPrincipal(g1, R));

    // ---- mes a mes
    const todos = meses.map(m => calcMes(m, { ...st, mezcla: "mes" }));
    const g2 = grafDiv("alto");
    const rango = todos.filter(T => T.pe.economico != null);
    const peor = rango.slice().sort((a, b) => b.pe.caja - a.pe.caja)[0], mejor = rango.slice().sort((a, b) => a.pe.economico - b.pe.economico)[0];
    root.append(card("Mes a mes: el punto cambia con la estructura, la mezcla y los vencimientos",
      `Barras: venta de cada mes (las del presupuesto, punteadas). Líneas: los tres puntos de cada mes con su propia mezcla. ${mejor ? `El punto económico más bajo fue ${M(mejor.pe.economico)} (${f.mes(mejor.x.ym)}); el de caja más alto, ${M(peor.pe.caja)} (${f.mes(peor.x.ym)}).` : ""} Tocá una barra para ver ese mes.`, g2));
    setTimeout(() => grafSerie(g2, todos, ym, ir));

    // ---- por familia
    const g3 = grafDiv("alto");
    const opt = st.mezcla === "optima";
    const ahorro = opt ? UMB.map(u => { const b = R.pe[u.k], a = R.asign[u.k]; return b == null || !a ? "" : `${u.n.toLowerCase()} ${M(a.total)} (${a.total <= b ? "−" : "+"}${M(Math.abs(b - a.total))})`; }).filter(Boolean).join(" · ") : "";
    const falta = opt ? UMB.filter(u => R.asign[u.k] && R.asign[u.k].falta > 1).map(u => u.n.toLowerCase()) : [];
    const c3 = el("<div></div>");
    if (falta.length) c3.append(el(`<div class="aviso">Con ±${st.flex} % por familia no alcanza para el punto ${falta.join(" y ")}: subí la flexibilidad o volvé a la mezcla del mes.</div>`));
    c3.append(g3, tablaFamilias(R));
    root.append(card(`Unidades por familia de negocio · mezcla ${opt ? "óptima" : "del mes"}`,
      opt ? `Mezcla óptima: la menor venta total que cubre cada umbral, moviendo cada familia hasta ±${st.flex} % de lo que le toca con la mezcla del mes y priorizando las de mayor contribución por dólar (fito y semillas sobre granos y fertilizantes). Venta necesaria: ${ahorro}.`
          : `Cada familia aporta al punto en la misma proporción en que vendió en ${f.mes(ym)}. Los rombos son lo vendido en el mes. Las unidades son la venta necesaria dividida por el precio medio de la familia en el mes. Con «Óptima» se busca la mezcla que llega con menos venta.`, c3));
    setTimeout(() => grafFamilias(g3, R));

    // ---- lo que vence en el mes
    const g4 = grafDiv();
    const c4 = card(`Lo que vence en ${f.mes(ym)} y con qué se paga`,
      "Cobranza del mes contra todo lo que sale de caja: los proveedores (que se pagan aunque la mercadería se haya vendido antes) y las obligaciones del punto de caja. Es la otra cara del punto de caja: mide si el capital de trabajo acompaña.", g4);
    root.append(c4);
    setTimeout(() => { const n = cascadaCaja(g4, R); if (n != null) UI.$(".nota", c4).insertAdjacentHTML("beforeend", ` <b class="${n >= 0 ? "pos" : "neg"}">${n >= 0 ? "Sobraron " : "Faltaron "}${M(Math.abs(n))}.</b>`); });

    // ---- conciliación, tabla de meses y método
    const k = x.conciliacion;
    const filasC = [["Contribución de las siete familias", k.contribucion], ["Estructura (fijos, semifijos y cargos internos)", k.estructura], ["Amortizaciones", k.amortizaciones],
      ["Ajuste al costo contable (fuera del punto)", k.ajuste_costo_contable], ["Bonificaciones: liquidado en el mes menos tasa normal", k.bonificaciones_calendario], ["EBIT", k.ebit]];
    const det = el(`<details class="pe-det"><summary>Conciliación con el estado de resultados, todos los meses y método</summary><div class="fila f2" style="margin-top:12px"></div></details>`);
    const f2 = UI.$(".fila", det);
    f2.append(card(`Conciliación de ${f.mes(ym)}`, `La contribución menos la estructura, más dos partidas que no dependen del volumen, da el EBIT del estado de resultados${k.ebit_estado != null ? ` (${M(k.ebit_estado)})` : ""}.`,
      tabla([{ t: "Partida", k: 0, x: true }, { t: "M USD", k: 1, fmt: v => `<span class="${v < 0 ? "neg" : ""}">${f.M(v, 2)}</span>` }], filasC, { tot: r => r[0] === "EBIT" })));
    f2.append(card("Todos los meses", "Con la mezcla de cada mes. Margen de seguridad = (venta − punto) ÷ venta.",
      tabla([{ t: "Mes", k: "m", fmt: (v, r) => `${f.mes(v)}${r.f !== "real" ? ' <span class="mut">ppto</span>' : ""}` }, { t: "Venta", k: "v", fmt: v => f.M(v, 2) }, { t: "Contrib.", k: "r", fmt: v => f.P(v, 1) },
        ...UMB.map(u => ({ t: u.n, k: u.k, fmt: (v, r) => v == null ? "–" : `${f.M(v, 2)} <span class="${r.V >= v ? "pos" : "neg"}" style="font-size:11px">${f.P((r.V - v) / r.V, 0)}</span>` }))],
        todos.slice().reverse().map(T => ({ m: T.x.ym, f: T.x.fuente, v: T.V, V: T.V, r: T.r, economico: T.pe.economico, financiero: T.pe.financiero, caja: T.pe.caja })), { alto: 420, clic: r => ir(r.m) })));
    det.append(el(`<p class="mut" style="font-size:12px;white-space:pre-line;margin-top:10px">${esc(D.metodo)}\n\nFoto de lo real del ${String(D.foto).replace("T", " ").slice(0, 16)}. WACC de la referencia EVA: ${f.P(D.wacc, 1)}.</p>`));
    root.append(det);
  }

  UI.onCtx(k => { if (k === "version") D = null; });
})();
