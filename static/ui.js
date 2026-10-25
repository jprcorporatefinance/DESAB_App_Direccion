/* DESAB · Gestión integral — librería común de la interfaz.
   UI.vista(...)   registra una pantalla (aparece en el menú lateral)
   UI.ctx          filtros globales: version, entidad, escenario, mes
   UI.api(url)     JSON con manejo de errores
   UI.f            formatos en castellano (M, K, P, N, mes)
   UI.card / UI.kpis / UI.tabla / UI.seg / UI.pestanas   piezas de pantalla
   G.cascada / G.barras / G.lineas / G.dispersion / G.cintas / G.flujo / G.mapa / G.anillo   gráficos con tooltip explicativo
   Reglas de gráficos: un solo eje y; colores de serie en orden fijo; texto en tinta de texto; tooltip siempre. */
"use strict";
(function () {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const es = "es-AR";
  const nf = d => new Intl.NumberFormat(es, { minimumFractionDigits: d, maximumFractionDigits: d });
  const NF = [nf(0), nf(1), nf(2), nf(3)];
  const vacio = x => x == null || (typeof x === "number" && !isFinite(x));
  // d = decimales; si llega otra cosa (p. ej. la fila de una tabla que pasa (valor, fila)) se usa el valor por defecto
  const D = (d, def) => NF[typeof d === "number" && d >= 0 && d <= 3 ? d : def];
  const f = {
    M: (x, d) => vacio(x) ? "–" : D(d, 2).format(x / 1e6),           // millones
    K: (x, d) => vacio(x) ? "–" : D(d, 0).format(x / 1e3),           // miles
    N: (x, d) => vacio(x) ? "–" : D(d, 0).format(x),
    P: (x, d) => vacio(x) ? "–" : D(d, 1).format(x * 100) + " %",
    PP: (x, d) => vacio(x) ? "–" : (x > 0 ? "+" : "") + D(d, 1).format(x * 100) + " pp",
    S: (x, d) => vacio(x) ? "–" : (x > 0 ? "+" : "") + D(d, 2).format(x / 1e6),   // millones con signo
    usd: x => vacio(x) ? "–" : (Math.abs(x) >= 1e6 ? NF[2].format(x / 1e6) + " M" : NF[0].format(x / 1e3) + " mil"),
    mes: ym => { if (!ym) return ""; const m = +String(ym).slice(5, 7); return ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"][m - 1] + "-" + String(ym).slice(2, 4); },
    fecha: s => s ? String(s).slice(0, 10).split("-").reverse().join("/") : "",
  };
  const cls = x => x > 0 ? "pos" : x < 0 ? "neg" : "";
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const col = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const serie = i => col("--s" + ((i % 8) + 1));

  // ---------------------------------------------------------------- API
  async function api(url, opt = {}) {
    const o = { headers: { "Content-Type": "application/json" }, ...opt };
    if (o.body && typeof o.body !== "string") o.body = JSON.stringify(o.body);
    const r = await fetch(url, o);
    if (r.status === 401) { location.href = "/entrar?volver=" + encodeURIComponent(location.pathname); throw new Error("Tu sesión venció. Volvé a entrar."); }
    let j; try { j = await r.json(); } catch (e) { throw new Error("Respuesta inválida del servidor (" + r.status + ")"); }
    if (!r.ok || j.error) throw new Error(j.error || ("Error " + r.status));
    return j;
  }
  function toast(t, ms = 3800) { const e = $("#toast"); e.textContent = t; e.style.display = "block"; clearTimeout(e._t); e._t = setTimeout(() => e.style.display = "none", ms); }

  // ---------------------------------------------------------------- piezas
  function el(html) { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; }
  function card(titulo, nota = "", cuerpo = "", { acc = "", clase = "" } = {}) {
    const c = el(`<div class="card ${clase}"><div class="cab"><div><h2>${titulo}</h2>${nota ? `<p class="nota">${nota}</p>` : ""}</div>${acc ? `<div class="acc">${acc}</div>` : ""}</div><div class="cuerpo"></div></div>`);
    const b = $(".cuerpo", c); if (typeof cuerpo === "string") b.innerHTML = cuerpo; else if (cuerpo) b.append(cuerpo);
    return c;
  }
  const grafDiv = (clase = "") => el(`<div class="graf ${clase}"></div>`);
  function kpis(items) {
    return `<div class="kpis">${items.map(k => `<div class="kpi ${k.tono ? "tono-" + k.tono : ""}" title="${esc(k.ayuda || "")}"><div class="l">${k.l}</div><div class="v ${k.vc || ""}">${k.v}</div>${k.s ? `<div class="s">${k.s}</div>` : ""}${k.d ? `<div class="d ${k.dc || ""}">${k.d}</div>` : ""}</div>`).join("")}</div>`;
  }
  /* tabla(cols, filas, op): cols [{t, k, fmt?, x?(texto largo), clase?}], filas: objetos; op.tot(fila)->bool, op.clic(fila), op.barra(k) */
  function tabla(cols, filas, op = {}) {
    const max = {}; (op.barras || []).forEach(k => max[k] = Math.max(...filas.map(r => Math.abs(r[k] || 0)), 1));
    const h = `<div class="tw" ${op.alto ? `style="max-height:${op.alto}px"` : ""}><table class="t"><thead><tr>${cols.map(c => `<th>${c.t}</th>`).join("")}</tr></thead><tbody>` +
      filas.map((r, i) => `<tr class="${op.tot && op.tot(r) ? "tot" : ""} ${op.sec && op.sec(r) ? "sec" : ""} ${op.clic ? "clic" : ""}" data-i="${i}">` + cols.map(c => {
        const v = r[c.k]; let s = c.fmt ? c.fmt(v, r) : (v ?? "");
        if (op.barras && op.barras.includes(c.k) && typeof v === "number") s += `<span class="barra-c" style="width:${Math.round(40 * Math.abs(v) / max[c.k])}px;background:${v < 0 ? col("--s8") : col("--s1")}"></span>`;
        const cl = (c.x ? "x " : "") + (c.signo ? cls(v) : "") + (c.clase ? " " + c.clase : "");
        return `<td class="${cl}">${s}</td>`;
      }).join("") + "</tr>").join("") + "</tbody></table></div>";
    const e = el(h);
    if (op.clic) $$("tr.clic", e).forEach(tr => tr.onclick = () => op.clic(filas[+tr.dataset.i], tr));
    return e;
  }
  function seg(opciones, valor, cambio) {
    const e = el(`<div class="seg">${opciones.map(([v, t]) => `<button data-v="${esc(v)}" class="${v === valor ? "on" : ""}">${t}</button>`).join("")}</div>`);
    $$("button", e).forEach(b => b.onclick = () => { $$("button", e).forEach(x => x.classList.toggle("on", x === b)); cambio(b.dataset.v); });
    return e;
  }
  function pestanas(lista, valor, cambio) {
    const e = el(`<div class="pestanas">${lista.map(([v, t]) => `<button data-v="${v}" class="${v === valor ? "on" : ""}">${t}</button>`).join("")}</div>`);
    $$("button", e).forEach(b => b.onclick = () => { $$("button", e).forEach(x => x.classList.toggle("on", x === b)); cambio(b.dataset.v); });
    return e;
  }

  // ---------------------------------------------------------------- gráficos (ECharts)
  const charts = new Set();
  function base() {
    const t2 = col("--text-2"), ln = col("--line"), tx = col("--text");
    return {
      animation: false, textStyle: { fontFamily: getComputedStyle(document.body).fontFamily, color: t2 },
      grid: { left: 8, right: 14, top: 22, bottom: 8, containLabel: true },
      tooltip: { backgroundColor: col("--surface"), borderColor: col("--line-2"), textStyle: { color: tx, fontSize: 12 }, extraCssText: "box-shadow:0 6px 20px rgba(0,0,0,.14);border-radius:8px;max-width:380px;white-space:normal" },
      legend: { bottom: 0, icon: "roundRect", itemWidth: 10, itemHeight: 10, textStyle: { color: t2, fontSize: 12 } },
      xAxis: { axisLine: { lineStyle: { color: ln } }, axisTick: { show: false }, axisLabel: { color: t2, fontSize: 11.5 }, splitLine: { show: false } },
      yAxis: { axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: t2, fontSize: 11.5 }, splitLine: { lineStyle: { color: ln, type: [3, 3] } } },
    };
  }
  function montar(div, option) {
    if (!window.echarts) { div.innerHTML = '<div class="vacio">Falta echarts.min.js</div>'; return null; }
    const ch = echarts.getInstanceByDom(div) || echarts.init(div, null, { renderer: "canvas" });
    ch.setOption(option, true); charts.add(ch);
    if (!div._obs) { div._obs = new ResizeObserver(() => ch.resize()); div._obs.observe(div); }
    return ch;
  }
  const merge = (a, b) => { const o = { ...a }; for (const k in b) o[k] = (b[k] && typeof b[k] === "object" && !Array.isArray(b[k]) && a[k] && typeof a[k] === "object") ? merge(a[k], b[k]) : b[k]; return o; };
  const fmtU = (u, d = 2) => u === "%" ? (v => f.P(v)) : u === "M" ? (v => f.M(v, d) + " M") : u === "K" ? (v => f.K(v) + " mil") : u === "d" ? (v => f.N(v) + " días") : (v => f.N(v, d));
  const ejeU = u => u === "%" ? (v => f.P(v, 0)) : u === "M" ? (v => f.M(v, Math.abs(v) < 1e7 ? 1 : 0)) : u === "K" ? (v => f.K(v)) : (v => f.N(v));
  const filaTip = (color, n, v, extra = "") => `<div style="display:flex;gap:8px;align-items:center;justify-content:space-between;min-width:200px"><span><i style="display:inline-block;width:9px;height:9px;border-radius:3px;background:${color};margin-right:6px"></i>${esc(n)}</span><b style="font-variant-numeric:tabular-nums">${v}</b>${extra}</div>`;

  const G = {};
  /* Cascada: pasos [{n, v, total?, partes?:[{n,v}], nota?}]. Total = barra desde 0; delta = sube (+) o baja (−) desde el acumulado.
     Tooltip: valor, acumulado y la composición del paso (sus partes ordenadas). */
  G.cascada = (div, pasos, op = {}) => {
    // cada barra se dibuja de su piso a su techo (sirve con totales negativos y con escalones que cruzan el cero)
    const u = op.unidad || "M", fv = fmtU(u), eu = ejeU(u);
    const cc = { total: col("--s1"), sube: col("--s3"), baja: col("--s8"), ...(op.colores || {}) };
    let acc = 0; const d = pasos.map((p, i) => { let lo, hi, c;
      if (p.total) { lo = Math.min(0, p.v); hi = Math.max(0, p.v); acc = p.v; c = p.v >= 0 ? cc.total : cc.baja; }
      else { const ini = acc, fin = acc + p.v; lo = Math.min(ini, fin); hi = Math.max(ini, fin); acc = fin; c = p.v >= 0 ? cc.sube : cc.baja; }
      p._acc = acc; return { value: [i, lo, hi], color: c, p }; });
    const o = merge(base(), {
      tooltip: { trigger: "item", formatter: q => { const p = q.data.p;
        let h = `<b>${esc(p.n)}</b><br>${p.total ? "Total" : (p.v >= 0 ? "Suma" : "Resta")}: <b>${fv(p.v)}</b>${p.total ? "" : `<br><span style="color:${col("--muted")}">Acumulado: ${fv(p._acc)}</span>`}`;
        if (p.nota) h += `<div style="margin-top:4px;color:${col("--text-2")}">${esc(p.nota)}</div>`;
        if (p.partes && p.partes.length) { const tot = p.partes.reduce((a, x) => a + Math.abs(x.v), 0) || 1;
          h += `<div style="margin-top:6px;border-top:1px solid ${col("--line")};padding-top:4px">Composición:</div>` + p.partes.slice().sort((a, b) => Math.abs(b.v) - Math.abs(a.v)).slice(0, 8).map(x => filaTip(x.v >= 0 ? cc.sube : cc.baja, x.n, `${fv(x.v)} · ${f.P(Math.abs(x.v) / tot, 0)}`)).join(""); }
        return h; } },
      xAxis: { type: "category", data: pasos.map(p => p.n), axisLabel: { interval: 0, rotate: pasos.length > 7 ? 30 : 0, fontSize: 11 } },
      yAxis: { type: "value", axisLabel: { formatter: eu } },
      series: [{ type: "custom", data: d, encode: { x: 0, y: [1, 2] },
        renderItem: (params, a) => { const i = a.value(0), lo = a.value(1), hi = a.value(2), w = Math.min(46, a.size([1, 0])[0] * 0.62);
          const x = a.coord([i, 0])[0], y1 = a.coord([i, hi])[1], y0 = a.coord([i, lo])[1], it = d[params.dataIndex], p = it.p;
          const ch = [{ type: "rect", shape: { x: x - w / 2, y: y1, width: w, height: Math.max(1.5, y0 - y1), r: 3 }, style: { fill: it.color } }];
          if (op.etiquetas !== false) ch.push({ type: "text", style: { text: op.etiqueta ? op.etiqueta(p) : (p.total ? "" : p.v >= 0 ? "+" : "−") + eu(p.total ? p.v : Math.abs(p.v)), x, y: (p.total ? p.v >= 0 : p.v >= 0) ? y1 - 4 : y0 + 4, align: "center", verticalAlign: (p.total ? p.v >= 0 : p.v >= 0) ? "bottom" : "top", fill: col("--text-2"), fontSize: 11 } });
          if (params.dataIndex + 1 < d.length) { const nx = a.coord([i + 1, 0])[0], ya = a.coord([i, p._acc])[1]; ch.push({ type: "line", shape: { x1: x + w / 2, y1: ya, x2: nx - w / 2, y2: ya }, style: { stroke: col("--line-2"), lineDash: [3, 3] } }); }
          return { type: "group", children: ch, cursor: op.alClic ? "pointer" : "default" }; } }],
    });
    const chC = montar(div, merge(o, op.extra || {}));
    if (chC) { chC.off("click"); if (op.alClic) chC.on("click", q => op.alClic(q.dataIndex, pasos[q.dataIndex])); }
    return chC;
  };
  /* Barras: {cats, series:[{n, d, partes?:[[{n,v}]], color?}], apilado, horizontal, unidad, ref?:{n,d} (línea de referencia)} */
  G.barras = (div, cfg) => {
    const u = cfg.unidad || "M", fv = fmtU(u);
    const ser = cfg.series.map((s, i) => ({ name: s.n, type: "bar", stack: cfg.apilado ? "a" : undefined, barMaxWidth: 34, barGap: "12%", color: s.color || serie(s.slot ?? i),
      data: s.d.map((v, j) => ({ value: v, itemStyle: { color: s.colores ? s.colores[j] : (s.color || serie(s.slot ?? i)), borderRadius: cfg.apilado ? 0 : (cfg.horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0]) } })),
      itemStyle: { borderColor: col("--surface"), borderWidth: cfg.apilado ? 1 : 0 } }));
    if (cfg.ref) ser.push({ name: cfg.ref.n, type: "line", data: cfg.ref.d, symbol: "circle", symbolSize: 7, lineStyle: { width: 2, type: "dashed", color: cfg.ref.color || col("--text-2") }, itemStyle: { color: cfg.ref.color || col("--text-2") } });
    const ca = { type: "category", data: cfg.cats, axisLabel: { interval: 0, rotate: !cfg.horizontal && cfg.cats.length > 8 ? 35 : 0, fontSize: 11 } }, va = { type: "value", axisLabel: { formatter: ejeU(u) } };
    const o = merge(base(), {
      legend: { show: cfg.series.length + (cfg.ref ? 1 : 0) > 1 }, grid: { bottom: cfg.series.length > 1 || cfg.ref ? 34 : 8 },
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, formatter: ps => { const j = ps[0].dataIndex; let h = `<b>${esc(cfg.cats[j])}</b>`;
        // el total suma sólo las barras: la línea de referencia (p. ej. el WACC) es la vara, no un componente
        const pb = ps.filter(p => p.seriesType === "bar"), pr = ps.filter(p => p.seriesType !== "bar");
        let tot = 0; pb.forEach(p => { tot += +p.value || 0; h += filaTip(p.color, p.seriesName, fv(p.value)); });
        if (cfg.apilado && pb.length > 1) h += filaTip("transparent", "Total", fv(tot));
        pr.forEach(p => { h += filaTip(p.color, p.seriesName, fv(p.value)); });
        const rv = cfg.ref && cfg.ref.d[j];
        if (cfg.ref && cfg.ref.brecha && rv != null && pb.length) { const b = tot - rv;
          h += `<div style="margin-top:4px;border-top:1px solid ${col("--line")};padding-top:4px">` + filaTip(b >= 0 ? col("--pos") : col("--neg"), b >= 0 ? cfg.ref.brecha[0] : cfg.ref.brecha[1], `<span style="color:${b >= 0 ? col("--pos") : col("--neg")}">${b >= 0 ? "+" : "−"}${fv(Math.abs(b))}</span>`) + "</div>"; }
        cfg.series.forEach(s => { if (s.partes && s.partes[j] && s.partes[j].length) h += `<div style="margin-top:6px;color:${col("--muted")}">${esc(s.n)} se compone de:</div>` + s.partes[j].slice(0, 8).map(x => filaTip(col("--line-2"), x.n, fv(x.v))).join(""); });
        if (cfg.nota) h += `<div style="margin-top:6px;color:${col("--text-2")}">${esc(typeof cfg.nota === "function" ? cfg.nota(j) : cfg.nota)}</div>`;
        return h; } },
      xAxis: cfg.horizontal ? va : ca, yAxis: cfg.horizontal ? { ...ca, inverse: true, axisLabel: { fontSize: 11.5 } } : va, series: ser,
    });
    const chB = montar(div, merge(o, cfg.extra || {}));
    if (chB) { chB.off("click"); if (cfg.alClic) { chB.on("click", q => cfg.alClic(q.dataIndex, q.seriesIndex)); } }
    return chB;
  };
  /* Líneas: {x, series:[{n,d,area?,punteada?}], banda?:{lo,hi,n}, unidad, hoy?:índice o categoría, marcas?:[{x,t}]} — banda P10–P90 sombreada */
  G.lineas = (div, cfg) => {
    const u = cfg.unidad || "M", fv = fmtU(u), ser = [];
    if (cfg.banda) {
      ser.push({ name: "_lo", type: "line", data: cfg.banda.lo, stack: "b", symbol: "none", lineStyle: { opacity: 0 }, tooltip: { show: false }, silent: true });
      ser.push({ name: cfg.banda.n || "Rango P10–P90", type: "line", data: cfg.banda.hi.map((h, i) => h - cfg.banda.lo[i]), stack: "b", symbol: "none", lineStyle: { opacity: 0 }, areaStyle: { color: col("--s1"), opacity: .14 }, silent: true });
    }
    cfg.series.forEach((s, i) => ser.push({ name: s.n, type: "line", data: s.d, smooth: false, symbol: "circle", symbolSize: s.d.length > 40 ? 0 : 6, showSymbol: s.d.length <= 40,
      lineStyle: { width: 2, type: s.punteada ? "dashed" : "solid", color: s.color || serie(s.slot ?? i) }, itemStyle: { color: s.color || serie(s.slot ?? i) },
      areaStyle: s.area ? { opacity: .10, color: s.color || serie(s.slot ?? i) } : undefined, connectNulls: false,
      markLine: i === 0 && cfg.cero ? { silent: true, symbol: "none", lineStyle: { color: col("--muted"), type: "solid", width: 1 }, label: { show: false }, data: [{ yAxis: 0 }] } : undefined }));
    if (cfg.hoy != null && ser.length) ser[ser.length - 1].markLine = { silent: true, symbol: "none", label: { formatter: cfg.hoyTxt || "hoy", color: col("--text-2") }, lineStyle: { color: col("--muted"), type: "dashed" }, data: [{ xAxis: cfg.hoy }] };
    if (cfg.limite) ser.push({ name: cfg.limite.n, type: "line", data: cfg.x.map(() => cfg.limite.v), symbol: "none", lineStyle: { width: 1.5, type: "dashed", color: col("--critical") }, itemStyle: { color: col("--critical") } });
    const o = merge(base(), {
      legend: { show: cfg.series.length + (cfg.banda ? 1 : 0) + (cfg.limite ? 1 : 0) > 1, data: ser.filter(s => s.name !== "_lo").map(s => s.name) }, grid: { bottom: 34 },
      tooltip: { trigger: "axis", formatter: ps => { const j = ps[0].dataIndex; let h = `<b>${esc(cfg.xTip ? cfg.xTip(cfg.x[j]) : cfg.x[j])}</b>`;
        ps.forEach(p => { if (p.seriesName === "_lo") return; if (cfg.banda && p.seriesName === (cfg.banda.n || "Rango P10–P90")) h += filaTip(col("--line-2"), p.seriesName, `${fv(cfg.banda.lo[j])} a ${fv(cfg.banda.hi[j])}`); else if (p.value != null) h += filaTip(p.color, p.seriesName, fv(p.value)); });
        if (cfg.nota) h += `<div style="margin-top:6px;color:${col("--text-2")}">${esc(typeof cfg.nota === "function" ? cfg.nota(j) : cfg.nota)}</div>`; return h; } },
      xAxis: { type: "category", data: cfg.x, boundaryGap: false, axisLabel: { formatter: cfg.xFmt || (v => v) } },
      yAxis: { type: "value", scale: !!cfg.escala, axisLabel: { formatter: ejeU(u) } }, series: ser,
    });
    const chL = montar(div, merge(o, cfg.extra || {}));
    if (chL) { chL.off("click"); if (cfg.alClic) chL.on("click", q => cfg.alClic(q.dataIndex, q.seriesIndex)); }
    return chL;
  };
  /* Dispersión: {puntos:[{n,x,y,r?,g?,txt?}], ejes:{x:{t,u},y:{t,u}}, cuadrantes?:{x0,y0,textos:[sup-der, sup-izq, inf-izq, inf-der]}, grupos?:[nombres]} */
  G.dispersion = (div, cfg) => {
    const ux = cfg.ejes.x.u || "M", uy = cfg.ejes.y.u || "M", grupos = cfg.grupos || [...new Set(cfg.puntos.map(p => p.g || ""))];
    const rmax = Math.max(...cfg.puntos.map(p => Math.abs(p.r || 0)), 1);
    const ser = grupos.map((g, i) => ({ name: g || "Entidades", type: "scatter", data: cfg.puntos.filter(p => (p.g || "") === g).map(p => ({ value: [p.x, p.y], p })),
      symbolSize: q => 10 + 34 * Math.sqrt(Math.abs(q.p ? q.p.r || 0 : 0) / rmax), itemStyle: { color: serie(i), opacity: .82, borderColor: col("--surface"), borderWidth: 2 },
      label: { show: true, formatter: q => q.data.p.n, position: "right", color: col("--text-2"), fontSize: 11 }, labelLayout: { hideOverlap: true } }));
    if (cfg.cuadrantes) ser[0].markLine = { silent: true, symbol: "none", lineStyle: { color: col("--muted"), type: "dashed" }, label: { show: false }, data: [{ xAxis: cfg.cuadrantes.x0 }, { yAxis: cfg.cuadrantes.y0 }] };
    const o = merge(base(), {
      legend: { show: grupos.length > 1 }, grid: { bottom: grupos.length > 1 ? 34 : 24, left: 14, right: 40 },
      tooltip: { trigger: "item", formatter: q => { const p = q.data.p; return `<b>${esc(p.n)}</b>` + filaTip(q.color, cfg.ejes.x.t, fmtU(ux)(p.x)) + filaTip(q.color, cfg.ejes.y.t, fmtU(uy)(p.y)) + (p.r != null && cfg.ejes.r ? filaTip(q.color, cfg.ejes.r.t, fmtU(cfg.ejes.r.u || "M")(p.r)) : "") + (p.txt ? `<div style="margin-top:6px;color:${col("--text-2")}">${esc(p.txt)}</div>` : ""); } },
      xAxis: { type: "value", name: cfg.ejes.x.t, nameLocation: "middle", nameGap: 26, nameTextStyle: { color: col("--text-2") }, axisLabel: { formatter: ejeU(ux) }, splitLine: { lineStyle: { color: col("--line"), type: [3, 3] } } },
      yAxis: { type: "value", name: cfg.ejes.y.t, nameTextStyle: { color: col("--text-2"), align: "left" }, axisLabel: { formatter: ejeU(uy) } }, series: ser,
    });
    if (cfg.cuadrantes && cfg.cuadrantes.textos) o.graphic = cfg.cuadrantes.textos.map((t, i) => ({ type: "text", [i < 2 ? "top" : "bottom"]: i < 2 ? 26 : 44, [i === 0 || i === 3 ? "right" : "left"]: i === 0 || i === 3 ? 48 : 70, style: { text: t, fill: col("--muted"), fontSize: 11 } }));
    return montar(div, merge(o, cfg.extra || {}));
  };
  /* Cintas (ribbon chart): {cats(periodos), series:[{n,d}]}. En cada período las series se ordenan de mayor a menor;
     las cintas unen la misma serie entre períodos: se ve el tamaño y el cambio de posición. */
  G.cintas = (div, cfg) => {
    const u = cfg.unidad || "M", fv = fmtU(u), P = cfg.cats.length, S = cfg.series.length, pos = [];
    for (let j = 0; j < P; j++) { const ord = cfg.series.map((s, i) => ({ i, v: Math.max(0, s.d[j] || 0) })).sort((a, b) => b.v - a.v); let y = 0; const m = {}; ord.forEach((o, k) => { m[o.i] = { y0: y, y1: y + o.v, rk: k + 1 }; y += o.v; }); pos.push(m); }
    const tot = pos.map(m => Math.max(...Object.values(m).map(x => x.y1)));
    const data = []; for (let i = 0; i < S; i++) for (let j = 0; j < P; j++) data.push([j, i]);
    const o = merge(base(), {
      legend: { show: true, type: "scroll", data: cfg.series.map(s => s.n) }, grid: { bottom: 40 },
      tooltip: { trigger: "item", formatter: q => { const [j, i] = q.data, s = cfg.series[i], m = pos[j][i], prev = j > 0 ? pos[j - 1][i] : null;
        return `<b>${esc(s.n)} · ${esc(cfg.cats[j])}</b>` + filaTip(serie(i), "Valor", fv(s.d[j])) + filaTip("transparent", "Participación", f.P((s.d[j] || 0) / (tot[j] || 1))) + filaTip("transparent", "Posición", `${m.rk}.º de ${S}`) + (prev ? `<div style="margin-top:4px;color:${col("--text-2")}">${m.rk < prev.rk ? "Subió" : m.rk > prev.rk ? "Bajó" : "Mantuvo"} su posición respecto de ${esc(cfg.cats[j - 1])} (${prev.rk}.º)</div>` : ""); } },
      xAxis: { type: "category", data: cfg.cats }, yAxis: { type: "value", max: Math.max(...tot) * 1.04, axisLabel: { formatter: ejeU(u) } },
      series: cfg.series.map((s, i) => ({ name: s.n, type: "custom", itemStyle: { color: serie(i) }, data: data.filter(d => d[1] === i), encode: { x: 0 },
        renderItem: (params, a) => { const j = a.value(0), k = a.value(1), m = pos[j][k], bw = a.size([1, 0])[0] * 0.42;
          const c = a.coord([j, 0]), y0 = a.coord([j, m.y0])[1], y1 = a.coord([j, m.y1])[1], ch = [];
          ch.push({ type: "rect", shape: { x: c[0] - bw / 2, y: y1, width: bw, height: Math.max(0, y0 - y1 - 1.5), r: 2 }, style: { fill: serie(k) } });
          if (j + 1 < P) { const n = pos[j + 1][k], c2 = a.coord([j + 1, 0]), z0 = a.coord([j + 1, n.y0])[1], z1 = a.coord([j + 1, n.y1])[1];
            ch.push({ type: "polygon", shape: { points: [[c[0] + bw / 2, y1], [c2[0] - bw / 2, z1], [c2[0] - bw / 2, z0 - 1.5], [c[0] + bw / 2, y0 - 1.5]] }, style: { fill: serie(k), opacity: .28 } }); }
          return { type: "group", children: ch }; } })),
    });
    return montar(div, merge(o, cfg.extra || {}));
  };
  /* Flujo (Sankey): {nodos:[{n, color?}], enlaces:[{de,a,v,txt?}]} — de dónde viene y a dónde va cada dólar */
  G.flujo = (div, cfg) => {
    const fv = fmtU(cfg.unidad || "M");
    const o = merge(base(), {
      tooltip: { trigger: "item", formatter: q => q.dataType === "edge" ? `<b>${esc(q.data.source)} → ${esc(q.data.target)}</b><br>${fv(q.data.value)}${q.data.txt ? `<div style="margin-top:4px;color:${col("--text-2")}">${esc(q.data.txt)}</div>` : ""}` : `<b>${esc(q.name)}</b><br>${fv(q.value)}` },
      series: [{ type: "sankey", left: 8, right: 190, top: 10, bottom: 10, nodeWidth: 14, nodeGap: 10, draggable: false, layoutIterations: 64,
        data: cfg.nodos.map((n, i) => ({ name: n.n, itemStyle: { color: n.color || serie(n.slot ?? i), borderWidth: 0 } })),
        links: cfg.enlaces.filter(l => l.v > 0).map(l => ({ source: l.de, target: l.a, value: l.v, txt: l.txt })),
        lineStyle: { color: "gradient", opacity: .32, curveness: .5 }, label: { color: col("--text"), fontSize: 11.5, formatter: q => `${q.name}  ${fv(q.value)}` }, emphasis: { focus: "adjacency" } }],
    });
    return montar(div, merge(o, cfg.extra || {}));
  };
  /* Mapa de composición (treemap): {arbol:[{n, v, hijos?}]} — tamaño = monto, tooltip con participación */
  G.mapa = (div, cfg) => {
    const fv = fmtU(cfg.unidad || "M");
    const conv = (a, i) => a.map((x, k) => ({ name: x.n, value: Math.abs(x.v), real: x.v, children: x.hijos ? conv(x.hijos, i) : undefined, itemStyle: i == null ? { color: serie(k) } : undefined }));
    const tot = cfg.arbol.reduce((s, x) => s + Math.abs(x.v), 0) || 1;
    const o = merge(base(), {
      tooltip: { formatter: q => `<b>${esc(q.treePathInfo.slice(1).map(t => t.name).join(" › "))}</b><br>${fv(q.data.real ?? q.value)} · ${f.P(q.value / tot)} del total` },
      series: [{ type: "treemap", roam: false, nodeClick: "zoomToNode", breadcrumb: { show: true, bottom: 0, itemStyle: { color: col("--surface-3"), textStyle: { color: col("--text") } } }, top: 4, left: 2, right: 2, bottom: 26,
        data: conv(cfg.arbol), leafDepth: cfg.profundidad || 1, label: { color: "#fff", fontSize: 11.5, formatter: q => `${q.name}\n${fv(q.data.real ?? q.value)}` }, upperLabel: { show: true, height: 18, color: "#fff" },
        levels: [{ itemStyle: { borderColor: col("--surface"), borderWidth: 2, gapWidth: 2 } }, { itemStyle: { borderColor: col("--surface"), borderWidth: 1, gapWidth: 1 }, colorSaturation: [0.35, 0.6] }] }],
    });
    return montar(div, merge(o, cfg.extra || {}));
  };
  /* Medidor de avance contra la meta (barra horizontal simple, sin pie charts) */
  G.avance = (div, cfg) => G.barras(div, { cats: cfg.cats, series: [{ n: cfg.n || "Real", d: cfg.real, colores: cfg.real.map((v, i) => v >= cfg.meta[i] ? col("--s3") : col("--s2")) }], ref: { n: cfg.refN || "Presupuesto", d: cfg.meta }, horizontal: true, unidad: cfg.unidad });

  // ---------------------------------------------------------------- vistas, menú y filtros globales
  const vistas = [], oyentes = [];
  const ctx = { version: null, entidad: "Consolidado", escenario: "central", mes: null, datos: {} };
  try { Object.assign(ctx, JSON.parse(localStorage.getItem("desab.ctx") || "{}")); } catch (e) { }
  const guardarCtx = () => { try { localStorage.setItem("desab.ctx", JSON.stringify({ version: ctx.version, entidad: ctx.entidad, escenario: ctx.escenario, mes: ctx.mes })); } catch (e) { } };
  /* Permisos del usuario (los manda el servidor en /api/plataforma). Una pantalla sin permiso no se registra:
     no aparece en el menú. El servidor igual rechaza su API, así que esto es sólo para no mostrar lo que no corresponde. */
  const MODULO_DE_GRUPO = { "Dirección": "direccion", "Estados financieros": "estados", "Presupuesto": "presupuesto", "Análisis": "analisis", "Tesorería": "tesoreria",
    "Bancos": "bancos", "Granos y cobertura": "granos", "Cierre y reporting": "reporting", "Configuración": "usuarios" };   // Comercial y Consultoría declaran su módulo en cada vista
  const yo = { permisos: null, usuario: "", nombre: "", perfil: "", sin_login: false, version_app: "" };
  const puede = (modulo, nivel = "L") => !yo.permisos || (nivel === "C" ? yo.permisos[modulo] === "C" : (yo.permisos[modulo] || "-") !== "-");
  function vista(v) { const m = v.modulo || MODULO_DE_GRUPO[v.grupo]; if (m && !puede(m)) return; vistas.push(v); }
  function setCtx(k, v) { ctx[k] = v; guardarCtx(); oyentes.forEach(fn => fn(k, v)); rutear(); }
  const ICON = {
    casa: '<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>', grafico: '<path d="M4 19V5M4 19h16M8 15v-4m4 4V8m4 7v-6"/>',
    tabla: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M9 4v16"/>', caja: '<rect x="3" y="7" width="18" height="12" rx="2"/><path d="M3 11h18M7 15h3"/>',
    banco: '<path d="M3 10l9-5 9 5M5 10v8m4-8v8m6-8v8m4-8v8M3 20h18"/>', grano: '<path d="M12 21V9M12 9c0-3 2-6 5-6 0 3-2 6-5 6zm0 4c0-3-2-6-5-6 0 3 2 6 5 6zm0 4c0-3 2-6 5-6 0 3-2 6-5 6z"/>',
    check: '<path d="M4 12l5 5L20 6"/>', regla: '<path d="M4 6h16M4 12h10M4 18h7"/>', riesgo: '<path d="M12 3l9 16H3zM12 10v4m0 3v.01"/>',
    engranaje: '<circle cx="12" cy="12" r="3"/><path d="M19 12a7 7 0 0 0-.1-1.2l2-1.6-2-3.4-2.4 1a7 7 0 0 0-2-1.2L14 3h-4l-.5 2.6a7 7 0 0 0-2 1.2l-2.4-1-2 3.4 2 1.6A7 7 0 0 0 5 12c0 .4 0 .8.1 1.2l-2 1.6 2 3.4 2.4-1a7 7 0 0 0 2 1.2L10 21h4l.5-2.6a7 7 0 0 0 2-1.2l2.4 1 2-3.4-2-1.6c.1-.4.1-.8.1-1.2z"/>',
    gente: '<circle cx="9" cy="8" r="3"/><path d="M3 20c0-3 3-5 6-5s6 2 6 5M16 11a3 3 0 1 0 0-6M18 20c0-2-1-4-3-5"/>', doc: '<path d="M6 3h9l4 4v14H6zM14 3v5h5M9 13h7M9 17h7"/>',
    calendario: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    etiqueta: '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="8.5" r="1.5"/>', libro: '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2zM4 21V5M8 7h7"/>',
    lupa: '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4-4"/>', flecha: '<path d="M4 12h16M14 6l6 6-6 6"/>', mundo: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
  };
  const icono = n => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ICON[n] || ICON.grafico}</svg>`;
  const GRUPOS = ["Dirección", "Organización", "Estados financieros", "Comercial", "Presupuesto", "Análisis", "Tesorería", "Bancos", "Granos y cobertura", "Cierre y reporting", "Consultoría", "Configuración"];
  function menu() {
    const actual = location.hash.slice(2) || (vistas[0] && vistas[0].id);
    let h = `<div class="marca"><div class="logo">D</div><div><b>DESAB</b><span>Gestión integral</span></div></div>`;
    GRUPOS.forEach(g => { const vs = vistas.filter(v => v.grupo === g); if (!vs.length) return; h += `<div class="grupo">${g}</div>` + vs.map(v => `<a href="#/${v.id}" class="${v.id === actual ? "on" : ""}">${icono(v.icono)}<span>${v.titulo}</span>${v.chip ? `<span class="chip ${v.chip[0]}">${v.chip[1]}</span>` : ""}</a>`).join(""); });
    h += `<div class="pie" id="pieNav"></div>`;
    h += `<div class="pie yo"><b>${esc(yo.nombre || yo.usuario || "")}</b>${yo.perfil ? ` · ${esc(yo.perfil)}` : ""}${yo.sin_login ? "<br>PC de desarrollo, sin ingreso" : `<br><a href="/entrar?cambiar=1" class="lnk">Cambiar clave</a> · <a href="#" class="lnk" id="salir">Salir</a>`}${yo.version_app ? `<br><span class="mut">Versión ${esc(yo.version_app)}</span>` : ""}</div>`;
    $("#nav").innerHTML = h;
    $$("#nav a").forEach(a => a.onclick = () => document.querySelector(".app").classList.remove("menu"));
    const sal = $("#salir"); if (sal) sal.onclick = async ev => { ev.preventDefault(); try { await fetch("/api/sesion", { method: "DELETE" }); } catch (e) { } location.href = "/entrar"; };
  }
  const filtrosDisponibles = {};   // id -> fn(ctx) => Element (los registra cada módulo; p. ej. version, entidad, escenario, mes)
  function filtro(id, fn) { filtrosDisponibles[id] = fn; }
  let rutaActual = null, renderToken = 0;
  async function rutear() {
    const id = location.hash.slice(2) || (vistas[0] && vistas[0].id);
    const v = vistas.find(x => x.id === id) || vistas[0]; if (!v) return;
    rutaActual = v; menu();
    $("#titulo").textContent = v.titulo; $("#subtitulo").textContent = v.sub || "";
    const fl = $("#filtros"); fl.innerHTML = "";
    (v.filtros || []).forEach(k => { const fn = filtrosDisponibles[k]; if (fn) { const e = fn(ctx); if (e) fl.append(e); } });
    const root = $("#contenido"); const tok = ++renderToken;
    root.innerHTML = '<div class="cargando">Cargando…</div>';
    try {
      const frag = document.createElement("div");
      await v.render(frag, ctx);
      if (tok !== renderToken) return;
      root.innerHTML = ""; root.append(...frag.childNodes);
      charts.forEach(c => { try { c.resize(); } catch (e) { charts.delete(c); } });
    } catch (e) { if (tok === renderToken) root.innerHTML = `<div class="aviso err">${esc(e.message)}</div>`; console.error(e); }
  }
  function selectFiltro(etq, opciones, valor, cambio) {
    const e = el(`<div class="filtro"><label>${etq}</label><select>${opciones.map(([v, t]) => `<option value="${esc(v)}" ${String(v) === String(valor) ? "selected" : ""}>${esc(t)}</option>`).join("")}</select></div>`);
    $("select", e).onchange = ev => cambio(ev.target.value); return e;
  }
  /* «Actualizar todo»: relee el ERP para estados, Tablero Dirección, presupuesto, análisis, cierre y tesorería. */
  async function actualizarTodo(btn) {
    try { await api("/api/actualizar-todo", { method: "POST", body: {} }); } catch (e) { toast(e.message); return; }
    btn.disabled = true; btn.textContent = "Actualizando…";
    const seguir = async () => {
      let s; try { s = await api("/api/actualizar-todo"); } catch (e) { setTimeout(seguir, 8000); return; }
      const ult = s.pasos[s.pasos.length - 1];
      btn.title = (s.paso || (ult ? ult.nombre : "")) || "";
      if (s.corriendo) { btn.textContent = "Actualizando " + s.pasos.length + "/3…"; setTimeout(seguir, 5000); return; }
      btn.disabled = false; btn.textContent = "Actualizar todo";
      const err = s.pasos.filter(p => p.estado === "error");
      toast(err.length ? "Terminó con errores: " + err.map(p => p.nombre + " (" + p.error + ")").join(" · ") : "Listo: todo actualizado desde el ERP.", 9000);
      rutear();
    };
    setTimeout(seguir, 3000);
  }
  function iniciar() {
    window.addEventListener("hashchange", rutear);
    if (puede("actualizar", "C")) {
      const b = el(`<button class="btn chico" id="actTodo" title="Relee el ERP para todos los módulos (5 a 10 minutos)">Actualizar todo</button>`);
      b.onclick = () => actualizarTodo(b); $("#tema").before(b);
      api("/api/actualizar-todo").then(s => { if (s.corriendo) { b.disabled = true; b.textContent = "Actualizando…"; setTimeout(() => actualizarTodo(b), 10); } }).catch(() => { });
    }
    $("#tema").onclick = () => { const r = document.documentElement, d = r.dataset.theme === "dark" || (!r.dataset.theme && matchMedia("(prefers-color-scheme: dark)").matches); r.dataset.theme = d ? "light" : "dark"; try { localStorage.setItem("desab.tema", r.dataset.theme); } catch (e) { } rutear(); };
    try { const t = localStorage.getItem("desab.tema"); if (t) document.documentElement.dataset.theme = t; } catch (e) { }
    $("#hamb").onclick = () => document.querySelector(".app").classList.toggle("menu");
    rutear();
  }
  window.UI = { yo, puede, $, $$, api, toast, el, card, grafDiv, kpis, tabla, seg, pestanas, f, cls, esc, col, serie, ctx, setCtx, vista, filtro, selectFiltro, iniciar, rutear, montar, onCtx: fn => oyentes.push(fn), icono };
  window.G = G;
})();
