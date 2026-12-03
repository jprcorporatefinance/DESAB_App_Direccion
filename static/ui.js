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
    // tema común de todos los gráficos: tinta de texto en etiquetas, grilla recesiva (línea fina continua), tooltip sobre la superficie
    const t2 = col("--text-2"), mu = col("--muted"), ln = col("--line"), l2 = col("--line-2"), tx = col("--text");
    return {
      animation: true, animationDuration: 520, animationEasing: "cubicOut", animationDurationUpdate: 360,
      color: [1, 2, 3, 4, 5, 6, 7, 8].map(i => col("--s" + i)),
      textStyle: { fontFamily: getComputedStyle(document.body).fontFamily, color: t2 },
      grid: { left: 8, right: 16, top: 24, bottom: 8, containLabel: true },
      tooltip: { backgroundColor: col("--surface"), borderColor: ln, borderWidth: 1, padding: [10, 13], textStyle: { color: tx, fontSize: 12.5, lineHeight: 19 },
        axisPointer: { lineStyle: { color: l2, width: 1 }, shadowStyle: { color: col("--surface-3"), opacity: .55 }, crossStyle: { color: l2 } },
        extraCssText: "box-shadow:0 12px 32px -8px rgba(16,24,40,.22),0 2px 6px rgba(16,24,40,.06);border-radius:10px;max-width:390px;white-space:normal" },
      legend: { bottom: 0, icon: "roundRect", itemWidth: 10, itemHeight: 10, itemGap: 18, inactiveColor: l2, textStyle: { color: t2, fontSize: 12 } },
      // el eje de categorías se apoya en el cero: queda marcado y se ve qué está por debajo
      xAxis: { axisLine: { onZero: true, lineStyle: { color: t2, width: 1.4 } }, axisTick: { show: false }, axisLabel: { color: mu, fontSize: 11.5, margin: 10, lineHeight: 14, formatter: ejCat }, splitLine: { show: false }, nameTextStyle: { color: t2 } },
      yAxis: { axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: mu, fontSize: 11.5, margin: 10 }, splitLine: { lineStyle: { color: ln, width: 1, type: "solid" } }, nameTextStyle: { color: t2 } },
    };
  }
  /* Ejercicios: «EJ26» se lee en el eje como «EJ26» y debajo la campaña «25/26» (julio a junio); en el tooltip, con los meses. */
  function ejCat(v) {
    const m = /^EJ(\d{2})(.*)$/.exec(String(v ?? ""));
    if (!m) return v;
    return `EJ${m[1]}${m[2]}\n${String((+m[1] + 99) % 100).padStart(2, "0")}/${m[1]}`;
  }
  function ejLargo(v) {
    const m = /^EJ(\d{2})(.*)$/.exec(String(v ?? ""));
    if (!m) return v;
    const a = 2000 + +m[1];
    return `EJ${m[1]}${m[2]} · julio ${a - 1} a junio ${a}`;
  }
  // pule cualquier opción antes de dibujarla (también los gráficos a medida de las vistas): etiquetas de ejercicio y el cero marcado
  function pulir(o) {
    const ejes = k => (Array.isArray(o[k]) ? o[k] : o[k] ? [o[k]] : []);
    [...ejes("xAxis"), ...ejes("yAxis")].forEach(ax => {
      if (ax.type === "category" && Array.isArray(ax.data) && ax.data.some(d => /^EJ\d{2}/.test(String(d && d.value != null ? d.value : d)))) {
        ax.axisLabel = { ...(ax.axisLabel || {}), lineHeight: 14 };
        if (!ax.axisLabel.formatter) ax.axisLabel.formatter = ejCat;
      }
      if (ax.type === "category") ax.axisLine = { show: true, onZero: true, ...(ax.axisLine || {}), lineStyle: { color: col("--text-2"), width: 1.4, ...((ax.axisLine || {}).lineStyle || {}) } };
    });
    (Array.isArray(o.series) ? o.series : []).forEach(s => {
      if (s.type !== "line" || s.label || s.endLabel || !Array.isArray(s.data) || s.data.length > 16 || s.name === "_lo" || (s.lineStyle && s.lineStyle.opacity === 0)) return;
      const nums = s.data.map(d => (d && typeof d === "object" ? d.value : d)).filter(v => typeof v === "number");
      if (!nums.length) return;
      // el formato sale de la magnitud de la serie: proporciones (≤ 3) en %, montos grandes (≥ 100 mil) en millones y el resto
      // (días, índices, tasas en puntos) tal cual; antes todo lo que no era % se mostraba en millones y los días daban «0,0»
      const mx = Math.max(...nums.map(Math.abs)), pct = mx <= 3, mill = mx >= 1e5, c = (s.lineStyle && s.lineStyle.color) || (s.itemStyle && s.itemStyle.color) || col("--text-2");
      s.label = { show: true, position: "top", distance: 6, fontSize: 10, color: c, backgroundColor: col("--surface"), padding: [1, 3], borderRadius: 3, formatter: q => { const v = Array.isArray(q.value) ? q.value[1] : q.value; return v == null || typeof v !== "number" ? "" : pct ? f.P(v, Math.abs(v) < 0.1 ? 1 : 0) : mill ? f.M(v, 1) : f.N(v, Math.abs(v) < 10 ? 1 : 0); } };
      s.labelLayout = { moveOverlap: "shiftY", hideOverlap: true };
    });
    return o;
  }
  function montar(div, option) {
    if (!window.echarts) { div.innerHTML = '<div class="vacio">Falta echarts.min.js</div>'; return null; }
    const ch = echarts.getInstanceByDom(div) || echarts.init(div, null, { renderer: "canvas" });
    ch.setOption(pulir(option), true); charts.add(ch);
    // si la tipografía todavía no terminó de cargar, se vuelve a pintar el texto con ella cuando llega (sólo estilo)
    if (document.fonts && document.fonts.status !== "loaded") document.fonts.ready.then(() => { try { if (!ch.isDisposed()) ch.setOption({ textStyle: { fontFamily: getComputedStyle(document.body).fontFamily } }); } catch (e) { } });
    if (!div._obs) { div._obs = new ResizeObserver(() => ch.resize()); div._obs.observe(div); }
    return ch;
  }
  const merge = (a, b) => { const o = { ...a }; for (const k in b) o[k] = (b[k] && typeof b[k] === "object" && !Array.isArray(b[k]) && a[k] && typeof a[k] === "object") ? merge(a[k], b[k]) : b[k]; return o; };
  const fmtU = (u, d = 2) => u === "%" ? (v => f.P(v)) : u === "M" ? (v => f.M(v, d) + " M") : u === "K" ? (v => f.K(v) + " mil") : u === "d" ? (v => f.N(v) + " días") : u === "x" ? (v => f.N(v, 2)) : (v => f.N(v, d));
  const ejeU = u => u === "%" ? (v => f.P(v, 0)) : u === "M" ? (v => f.M(v, Math.abs(v) < 1e7 ? 1 : 0)) : u === "K" ? (v => f.K(v)) : u === "x" ? (v => f.N(v, 2)) : (v => f.N(v));
  const filaTip = (color, n, v, extra = "") => `<div style="display:flex;gap:8px;align-items:center;justify-content:space-between;min-width:200px;padding:1px 0"><span style="display:inline-flex;align-items:center"><i style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${color};margin-right:8px;flex:none"></i>${esc(n)}</span><b style="font-variant-numeric:tabular-nums;font-weight:600">${v}</b>${extra}</div>`;

  // ayuda flotante para cualquier elemento con data-tip (concepto), data-tip-t (título) y data-tip-f (fórmula)
  (() => {
    let box = null, act = null;
    const ocultar = () => { if (box) box.style.display = "none"; act = null; };
    document.addEventListener("mouseover", e => {
      const a = e.target.closest ? e.target.closest("[data-tip]") : null;
      if (a === act) return;
      if (!a) return ocultar();
      act = a;
      if (!box) { box = document.createElement("div"); box.className = "ayuda-flot"; box.setAttribute("role", "tooltip"); document.body.append(box); }
      box.innerHTML = (a.dataset.tipT ? `<b>${esc(a.dataset.tipT)}</b>` : "") + `<div>${esc(a.dataset.tip)}</div>` + (a.dataset.tipF ? `<code>${esc(a.dataset.tipF)}</code>` : "");
      box.style.display = "block";
      const r = a.getBoundingClientRect(), w = box.offsetWidth, h = box.offsetHeight;
      const x = Math.min(window.innerWidth - w - 8, Math.max(8, r.left + r.width / 2 - w / 2));
      let y = r.bottom + 8; if (y + h > window.innerHeight - 8) y = Math.max(8, r.top - h - 8);
      box.style.left = x + "px"; box.style.top = y + "px";
    });
    window.addEventListener("scroll", ocultar, true);
  })();
  const G = {};
  G.montar = montar; G.base = base; G.merge = merge; G.ejCat = ejCat; G.ejLargo = ejLargo;   // para gráficos a medida en una vista
  // cifra corta sobre la barra o el punto: sin la unidad cuando el eje ya la dice (M), con % en porcentajes
  const etqU = u => u === "%" ? (v => f.P(v, Math.abs(v) < 0.1 ? 1 : 0)) : u === "M" ? (v => f.M(v, Math.abs(v) < 1e7 ? 1 : 0)) : u === "K" ? (v => f.K(v)) : u === "d" ? (v => f.N(v)) : u === "x" ? (v => f.N(v, 1)) : (v => f.N(v, 1));
  function etiquetaBarra(cfg, s, v) {
    if (cfg.etiquetas === false || v == null || !isFinite(v) || v === 0) return {};
    const et = etqU(cfg.unidad || "M"), n = cfg.cats.length * (cfg.apilado ? 1 : cfg.series.length);
    if (cfg.apilado) return cfg.series.length > 1 && cfg.cats.length <= 6 ? { label: { show: true, position: "inside", formatter: () => et(v), fontSize: 10, color: "#fff" } } : {};
    const vertical = !cfg.horizontal && n > 10;
    return { label: { show: true, formatter: () => et(v), fontSize: 10, color: col("--text-2"), distance: 4,
      position: cfg.horizontal ? (v < 0 ? "left" : "right") : (v < 0 ? "bottom" : "top"),
      ...(vertical ? { rotate: 90, align: v < 0 ? "right" : "left", verticalAlign: "middle" } : {}) } };
  }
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
      yAxis: { type: "value", axisLabel: { formatter: eu }, ...(op.corte != null ? { max: op.corte * 1.12 } : {}) },
      grid: { top: 30 },
      series: [{ type: "custom", data: d, encode: { x: 0, y: [1, 2] }, clip: true,
        renderItem: (params, a) => { const cte = op.corte ?? Infinity, i = a.value(0), lo = Math.min(a.value(1), cte), hi0 = a.value(2), hi = Math.min(hi0, cte), w = Math.min(46, a.size([1, 0])[0] * 0.62);
          const x = a.coord([i, 0])[0], y1 = a.coord([i, hi])[1], y0 = a.coord([i, lo])[1], it = d[params.dataIndex], p = it.p;
          const ch = [{ type: "rect", shape: { x: x - w / 2, y: y1, width: w, height: Math.max(1.5, y0 - y1), r: 4 }, style: { fill: it.color } }];
          if (hi0 > hi) ch.push({ type: "polyline", shape: { points: [[x - w / 2 - 3, y1 + 9], [x - w / 6, y1 + 4], [x + w / 6, y1 + 12], [x + w / 2 + 3, y1 + 7]] }, style: { stroke: col("--surface"), lineWidth: 4, fill: null } });
          if (op.etiquetas !== false) ch.push({ type: "text", style: { text: op.etiqueta ? op.etiqueta(p) : (p.total ? (p.v < 0 ? "−" : "") : p.v >= 0 ? "+" : "−") + eu(Math.abs(p.v)), x, y: (p.total ? p.v >= 0 : p.v >= 0) ? y1 - 4 : y0 + 4, align: "center", verticalAlign: (p.total ? p.v >= 0 : p.v >= 0) ? "bottom" : "top", fill: col("--text-2"), fontSize: 11 } });
          if (params.dataIndex + 1 < d.length) { const nx = a.coord([i + 1, 0])[0], ya = a.coord([i, p._acc])[1]; ch.push({ type: "line", shape: { x1: x + w / 2, y1: ya, x2: nx - w / 2, y2: ya }, style: { stroke: col("--line-2"), lineDash: [3, 3] } }); }
          return { type: "group", children: ch, cursor: op.alClic ? "pointer" : "default" }; } }],
    });
    const chC = montar(div, merge(o, op.extra || {}));
    if (chC) { chC.off("click"); if (op.alClic) chC.on("click", q => op.alClic(q.dataIndex, pasos[q.dataIndex])); }
    return chC;
  };
  /* Barras: {cats, series:[{n, d, etiq?:[texto sobre cada barra], partes?:[[{n,v}]], color?}], apilado, horizontal, unidad, ref?:{n,d} (línea de referencia)} */
  G.barras = (div, cfg) => {
    const u = cfg.unidad || "M", fv = fmtU(u);
    const ser = cfg.series.map((s, i) => ({ name: s.n, type: "bar", stack: cfg.apilado ? "a" : undefined, barMaxWidth: 34, barGap: "12%", color: s.color || serie(s.slot ?? i),
      data: s.d.map((v, j) => ({ value: v, itemStyle: { color: s.colores ? s.colores[j] : (s.color || serie(s.slot ?? i)), borderRadius: cfg.apilado || document.documentElement.classList.contains('embed') ? 0 : (cfg.horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0]) },
        ...(s.etiq && s.etiq[j] ? { label: { show: true, position: cfg.horizontal ? "right" : "top", formatter: s.etiq[j], fontSize: 10, color: col("--text-2"), ...(!cfg.horizontal && cfg.cats.length > 8 ? { rotate: 90, align: "left", verticalAlign: "middle", distance: 5 } : {}) } }
          : etiquetaBarra(cfg, s, v)) })),
      labelLayout: { hideOverlap: true },
      itemStyle: { borderColor: col("--surface"), borderWidth: cfg.apilado ? 1.5 : 0 }, emphasis: { focus: cfg.series.length > 1 ? "series" : "none" } }));
    if (cfg.ref) ser.push({ name: cfg.ref.n, type: "line", data: cfg.ref.d, symbol: "circle", symbolSize: 7, label: { show: false }, lineStyle: { width: 2, type: "dashed", color: cfg.ref.color || col("--text-2") }, itemStyle: { color: cfg.ref.color || col("--text-2") } });
    if (cfg.apilado && cfg.etiquetas !== false && cfg.series.length > 1) {   // total de cada pila, arriba (o abajo si es negativo)
      const tot = cfg.cats.map((_, j) => cfg.series.reduce((a, s) => a + (+s.d[j] || 0), 0)), et = etqU(u);
      ser.push({ name: "_total", type: "scatter", data: tot.map((v, j) => ({ value: cfg.horizontal ? [v, j] : [j, v], label: { show: v != null && isFinite(v), formatter: () => et(v), position: cfg.horizontal ? (v < 0 ? "left" : "right") : (v < 0 ? "bottom" : "top"), distance: 4, fontSize: 10.5, fontWeight: 600, color: col("--text"),
        ...(!cfg.horizontal && cfg.cats.length > 16 ? { rotate: 90, align: v < 0 ? "right" : "left", verticalAlign: "middle" } : {}) } })), symbolSize: 0, silent: true, tooltip: { show: false }, z: 5 });
    }
    const ejeEJ = !cfg.horizontal && cfg.cats.some(c => /^EJ\d{2}/.test(c));
    const ca = { type: "category", data: cfg.cats, axisLabel: { interval: 0, rotate: !cfg.horizontal && cfg.cats.length > 8 && !ejeEJ ? 35 : 0, fontSize: 11 } }, va = { type: "value", axisLabel: { formatter: ejeU(u) } };
    const o = merge(base(), {
      legend: { show: cfg.series.length + (cfg.ref ? 1 : 0) > 1, data: cfg.series.map(s => s.n).concat(cfg.ref ? [cfg.ref.n] : []) },
      grid: { bottom: cfg.series.length > 1 || cfg.ref ? 34 : 8, top: cfg.series.some(q => q.etiq) || (!cfg.horizontal && cfg.cats.length > 10) ? 52 : 34, ...(cfg.horizontal ? { right: 56 } : {}) },
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, formatter: ps => { ps = ps.filter(p => p.seriesName !== "_total"); if (!ps.length) return ""; const j = ps[0].dataIndex; let h = `<b>${esc(ejLargo(cfg.cats[j]))}</b>`;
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
    const etL = etqU(u), muchos = cfg.x.length > 16 || cfg.series.length > 4;
    cfg.series.forEach((s, i) => ser.push({ name: s.n, type: "line", data: s.d, smooth: false, symbol: "circle", symbolSize: s.d.length > 40 ? 0 : 7, showSymbol: s.d.length <= 40,
      label: { show: cfg.etiquetas !== false && !muchos, position: "top", distance: 6, fontSize: 10, color: s.color || serie(s.slot ?? i), backgroundColor: col("--surface"), padding: [1, 3], borderRadius: 0, formatter: q => q.value == null ? "" : etL(q.value) },
      endLabel: { show: cfg.etiquetas !== false && muchos, formatter: q => q.value == null ? "" : etL(q.value), fontSize: 10.5, fontWeight: 600, color: s.color || serie(s.slot ?? i), distance: 6 },
      labelLayout: { moveOverlap: "shiftY" },
      lineStyle: { width: 2, type: s.punteada ? "dashed" : "solid", color: s.color || serie(s.slot ?? i), cap: "round", join: "round" }, itemStyle: { color: s.color || serie(s.slot ?? i), borderColor: col("--surface"), borderWidth: 1.5 },
      areaStyle: s.area ? { opacity: .10, color: s.color || serie(s.slot ?? i) } : undefined, connectNulls: false,
      markLine: i === 0 ? { silent: true, symbol: "none", lineStyle: { color: col("--text-2"), type: "solid", width: 1.4 }, label: { show: false }, data: [{ yAxis: 0 }] } : undefined }));
    if (cfg.hoy != null && ser.length) ser[ser.length - 1].markLine = { silent: true, symbol: "none", label: { formatter: cfg.hoyTxt || "hoy", color: col("--text-2") }, lineStyle: { color: col("--muted"), type: "dashed" }, data: [{ xAxis: cfg.hoy }] };
    if (cfg.limite) ser.push({ name: cfg.limite.n, type: "line", data: cfg.x.map(() => cfg.limite.v), symbol: "none", lineStyle: { width: 1.5, type: "dashed", color: col("--critical") }, itemStyle: { color: col("--critical") } });
    const o = merge(base(), {
      legend: { show: cfg.series.length + (cfg.banda ? 1 : 0) + (cfg.limite ? 1 : 0) > 1, data: ser.filter(s => s.name !== "_lo").map(s => s.name) }, grid: { bottom: 34, top: 30, right: muchos ? 58 : 22 },
      tooltip: { trigger: "axis", formatter: ps => { const j = ps[0].dataIndex; let h = `<b>${esc(cfg.xTip ? cfg.xTip(cfg.x[j]) : ejLargo(cfg.x[j]))}</b>`;
        ps.forEach(p => { if (p.seriesName === "_lo") return; if (cfg.banda && p.seriesName === (cfg.banda.n || "Rango P10–P90")) h += filaTip(col("--line-2"), p.seriesName, `${fv(cfg.banda.lo[j])} a ${fv(cfg.banda.hi[j])}`); else if (p.value != null) h += filaTip(p.color, p.seriesName, fv(p.value)); });
        if (cfg.nota) h += `<div style="margin-top:6px;color:${col("--text-2")}">${esc(typeof cfg.nota === "function" ? cfg.nota(j) : cfg.nota)}</div>`; return h; } },
      xAxis: { type: "category", data: cfg.x, boundaryGap: false, axisLabel: { formatter: cfg.xFmt || ejCat } },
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
     las cintas unen la misma serie entre períodos: se ve el tamaño y el cambio de posición. Cada cinta lleva su nombre al final;
     al pasar el mouse se resalta sola (las demás se apagan) y el tooltip cuenta de dónde viene y el ranking completo del período. */
  G.cintas = (div, cfg) => {
    const u = cfg.unidad || "M", fv = fmtU(u), P = cfg.cats.length, S = cfg.series.length, pos = [];
    for (let j = 0; j < P; j++) { const ord = cfg.series.map((s, i) => ({ i, v: Math.max(0, s.d[j] || 0) })).sort((a, b) => b.v - a.v); let y = 0; const m = {}; ord.forEach((o, k) => { m[o.i] = { y0: y, y1: y + o.v, rk: k + 1 }; y += o.v; }); pos.push(m); }
    const tot = pos.map(m => Math.max(...Object.values(m).map(x => x.y1)));
    const data = []; for (let i = 0; i < S; i++) for (let j = 0; j < P; j++) data.push([j, i]);
    let foco = null;
    const ranking = (j, i) => cfg.series.map((s, k) => ({ k, v: s.d[j] || 0, rk: pos[j][k].rk })).sort((a, b) => a.rk - b.rk).map(o => {
      const prev = j > 0 ? pos[j - 1][o.k].rk : null, fl = prev == null ? "" : prev > o.rk ? ` <span style="color:${col("--pos")}">▲${prev - o.rk}</span>` : prev < o.rk ? ` <span style="color:${col("--neg")}">▼${o.rk - prev}</span>` : "";
      return `<div style="display:flex;gap:8px;justify-content:space-between;min-width:250px;${o.k === i ? "font-weight:700" : "opacity:.85"}"><span><i style="display:inline-block;width:9px;height:9px;border-radius:3px;background:${serie(o.k)};margin-right:6px"></i>${o.rk}. ${esc(cfg.series[o.k].n)}${fl}</span><b style="font-variant-numeric:tabular-nums">${fv(o.v)} · ${f.P(o.v / (tot[j] || 1), 0)}</b></div>`; }).join("");
    // lectura dinámica (etiquetas.js): quién lidera en el último período y quién más subió en el ranking
    const jU = P - 1, ordU = P ? cfg.series.map((s, k) => ({ k, v: s.d[jU] || 0, rk: pos[jU][k].rk })).sort((a, b) => a.rk - b.rk) : [];
    const subio = P > 1 ? cfg.series.map((s, k) => ({ k, d: pos[0][k].rk - pos[jU][k].rk })).sort((a, b) => b.d - a.d)[0] : null;
    const lectura = ordU.length ? `En ${esc(cfg.cats[jU])} lidera <b>${esc(cfg.series[ordU[0].k].n)}</b> con <b>${fv(ordU[0].v)}</b> (${f.P(ordU[0].v / (tot[jU] || 1), 0)} del total)` +
      (ordU[1] ? `; le sigue ${esc(cfg.series[ordU[1].k].n)} (${fv(ordU[1].v)})` : "") + "." + (subio && subio.d > 0 ? ` Desde ${esc(cfg.cats[0])}, el que más puestos ganó es ${esc(cfg.series[subio.k].n)} (${subio.d}).` : "") : "";
    const o = merge(base(), {
      etq: { lectura },
      legend: { show: true, type: "scroll", top: 0, bottom: "auto", data: cfg.series.map(s => s.n), itemWidth: 14, itemHeight: 10, textStyle: { fontSize: 12.5 } },
      grid: { top: 34, bottom: 8, right: 150 },
      tooltip: { trigger: "item", confine: true, formatter: q => { const [j, i] = q.data, s = cfg.series[i], m = pos[j][i], prev = j > 0 ? pos[j - 1][i] : null, d0 = j > 0 ? (s.d[j - 1] || 0) : null, v = s.d[j] || 0;
        return `<b>${esc(s.n)} · ${esc(cfg.cats[j])}</b>` + filaTip(serie(i), "Valor", fv(v)) + filaTip("transparent", "Participación", f.P(v / (tot[j] || 1))) +
          (prev ? `<div style="margin-top:4px;color:${col("--text-2")}">Viene de ${esc(cfg.cats[j - 1])}: ${fv(d0)} (${prev.rk}.º) → ${fv(v)} (${m.rk}.º). ${m.rk < prev.rk ? "Sube" : m.rk > prev.rk ? "Baja" : "Mantiene"} su lugar y ${v >= d0 ? "crece" : "cae"} ${d0 ? f.P(Math.abs(v / d0 - 1), 0) : "–"}.</div>` : "") +
          `<div style="margin-top:6px;border-top:1px solid ${col("--line")};padding-top:4px;color:${col("--muted")}">Ranking de ${esc(cfg.cats[j])}</div>` + ranking(j, i); } },
      xAxis: { type: "category", data: cfg.cats }, yAxis: { type: "value", max: Math.max(...tot) * 1.04, axisLabel: { formatter: ejeU(u) } },
      series: cfg.series.map((s, i) => ({ name: s.n, type: "custom", itemStyle: { color: serie(i) }, data: data.filter(d => d[1] === i), encode: { x: 0 },
        renderItem: (params, a) => { const j = a.value(0), k = a.value(1), m = pos[j][k], bw = a.size([1, 0])[0] * 0.42, ap = foco == null || foco === k ? 1 : .16;
          const c = a.coord([j, 0]), y0 = a.coord([j, m.y0])[1], y1 = a.coord([j, m.y1])[1], ch = [];
          ch.push({ type: "rect", shape: { x: c[0] - bw / 2, y: y1, width: bw, height: Math.max(0, y0 - y1 - 1.5), r: 2 }, style: { fill: serie(k), opacity: ap } });
          if (j + 1 < P) { const n = pos[j + 1][k], c2 = a.coord([j + 1, 0]), z0 = a.coord([j + 1, n.y0])[1], z1 = a.coord([j + 1, n.y1])[1];
            ch.push({ type: "polygon", shape: { points: [[c[0] + bw / 2, y1], [c2[0] - bw / 2, z1], [c2[0] - bw / 2, z0 - 1.5], [c[0] + bw / 2, y0 - 1.5]] }, style: { fill: serie(k), opacity: foco === k ? .55 : .28 * ap } }); }
          else if (y0 - y1 > 9) { const nm = cfg.series[k].n; ch.push({ type: "text", silent: true, style: { text: `${nm.length > 20 ? nm.slice(0, 19) + "…" : nm}  ${fv(cfg.series[k].d[j])}`, x: c[0] + bw / 2 + 6, y: (y0 + y1) / 2, verticalAlign: "middle", fill: serie(k), fontSize: 11.5, fontWeight: 600, opacity: ap } }); }
          return { type: "group", children: ch }; } })),
    });
    const ch = montar(div, merge(o, cfg.extra || {}));
    if (ch) { const pinta = k => { if (foco === k) return; foco = k; ch.setOption({ series: cfg.series.map(() => ({})) }); };
      ch.off("mouseover"); ch.off("globalout"); ch.on("mouseover", q => q.componentType === "series" && pinta(q.seriesIndex)); ch.on("globalout", () => pinta(null)); }
    return ch;
  };
  /* Flujo (Sankey): {nodos:[{n, color?, txt?, lado?}], enlaces:[{de,a,v,txt?}], base?: monto contra el que se mide el % (la venta)}
     — de dónde viene y a dónde va cada dólar. Al pasar el mouse sobre un nodo se ve todo lo que entra y sale de él y se apaga el resto. */
  G.flujo = (div, cfg) => {
    const fv = fmtU(cfg.unidad || "M"), bs = cfg.base, pct = v => bs ? ` · ${f.P(v / bs, 1)} de ${esc(cfg.baseN || "la venta")}` : "";
    const L = cfg.enlaces.filter(l => l.v > 0), nod = {}; cfg.nodos.forEach((n, i) => nod[n.n] = { ...n, i });
    const ent = n => L.filter(l => l.a === n), sal = n => L.filter(l => l.de === n), sm = a => a.reduce((x, l) => x + l.v, 0);
    const colorDe = n => nod[n] ? (nod[n].color || serie(nod[n].slot ?? nod[n].i)) : col("--muted");
    const lista = (ls, lado) => ls.slice().sort((a, b) => b.v - a.v).map(l => filaTip(colorDe(lado === "de" ? l.de : l.a), lado === "de" ? l.de : l.a, fv(l.v))).join("");
    const o = merge(base(), {
      tooltip: { trigger: "item", confine: true, formatter: q => {
        if (q.dataType === "edge") { const d = q.data, tS = sm(sal(d.source));
          return `<b>${esc(d.source)} → ${esc(d.target)}</b>` + filaTip(colorDe(d.source), "Fluye", fv(d.value)) +
            `<div style="color:${col("--text-2")}">${f.P(d.value / (tS || 1), 0)} de lo que sale de «${esc(d.source)}»${pct(d.value)}</div>` + (d.txt ? `<div style="margin-top:4px;color:${col("--text-2")}">${esc(d.txt)}</div>` : ""); }
        const n = q.name, e = ent(n), s = sal(n), N0 = nod[n] || {};
        return `<b>${esc(n)}</b> <span style="color:${col("--muted")}">${fv(q.value)}${pct(q.value)}</span>` + (N0.txt ? `<div style="margin:3px 0;color:${col("--text-2")}">${esc(N0.txt)}</div>` : "") +
          (e.length ? `<div style="margin-top:5px;color:${col("--muted")}">Entra desde</div>` + lista(e, "de") : "") + (s.length ? `<div style="margin-top:5px;color:${col("--muted")}">Sale hacia</div>` + lista(s, "a") : ""); } },
      series: [{ type: "sankey", left: cfg.izq ?? 150, right: cfg.der ?? 200, top: 12, bottom: 12, nodeWidth: 16, nodeGap: cfg.gap ?? 12, draggable: false, layoutIterations: 64, nodeAlign: cfg.alinear || "justify",
        data: cfg.nodos.map((n, i) => ({ name: n.n, itemStyle: { color: n.color || serie(n.slot ?? i), borderWidth: 0 }, label: n.lado === "izq" ? { position: "left" } : n.oculto ? { show: false } : undefined })),
        links: L.map(l => ({ source: l.de, target: l.a, value: l.v, txt: l.txt })),
        lineStyle: { color: "source", opacity: .3, curveness: .5 },
        label: { color: col("--text"), fontSize: 12, formatter: q => `{n|${q.name}}${cfg.unaLinea ? "  " : "\n"}{v|${fv(q.value)}${bs ? " · " + f.P(q.value / bs, 1) : ""}}`, rich: { n: { fontWeight: 600, fontSize: 12, color: col("--text") }, v: { fontSize: 11, color: col("--text-2") } } },
        emphasis: { focus: "trajectory", lineStyle: { opacity: .6 } }, blur: { itemStyle: { opacity: .15 }, lineStyle: { opacity: .05 }, label: { opacity: .3 } } }],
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
    "Bancos": "bancos", "Granos y cobertura": "granos", "Mercado y entorno": "mercado", "Cierre y reporting": "reporting", "Impuestos y cierre mensual": "impuestos", "Configuración": "usuarios" };   // Comercial y Consultoría declaran su módulo en cada vista
  const yo = { permisos: null, usuario: "", nombre: "", perfil: "", sin_login: false, version_app: "" };
  const puede = (modulo, nivel = "L") => !yo.permisos || (nivel === "C" ? yo.permisos[modulo] === "C" : (yo.permisos[modulo] || "-") !== "-");
  /* 1.8: el menú se ordena por el objetivo del plan (rentabilidad, liquidez, solvencia y gobierno), no por módulo técnico.
     Cada vista conserva su módulo (y su permiso); acá sólo se cambia el grupo, el título si se repetía, o se oculta del menú
     lo reemplazado (sigue abriendo por su dirección). */
  const REUBICAR = {
    "direccion": ["Dirección y gobierno"], "equilibrio": ["Dirección y gobierno"], "equilibrio/plan": ["Dirección y gobierno"],
    "presupuesto/reglas": ["Dirección y gobierno", "Reglas de decisión"], "agentes": ["Dirección y gobierno"], "consultoria": ["Dirección y gobierno", "Entregables de la consultoría"],
    "rentabilidad": ["Rentabilidad y valor"], "rentabilidad-unidades": ["Rentabilidad y valor"], "camino-wacc": ["Rentabilidad y valor"], "causas": ["Rentabilidad y valor"],
    "analisis": ["Rentabilidad y valor"], "punto-equilibrio": ["Rentabilidad y valor"], "valuacion-apv": ["Rentabilidad y valor"], "valuacion-cfroi": ["Rentabilidad y valor"],
    "costo-kardex": ["Rentabilidad y valor"], "costo-control": ["Rentabilidad y valor"], "informe-personal": ["Rentabilidad y valor", "Estructura: personal y automatización"],
    "teso-posicion": ["Liquidez y caja"], "teso-proyeccion": ["Liquidez y caja"], "teso-planificador": ["Liquidez y caja"], "teso-real": ["Liquidez y caja"],
    "teso-directo": ["Liquidez y caja"], "teso-cfo": ["Liquidez y caja"], "teso-metas": ["Liquidez y caja"], "teso-sucursales": ["Liquidez y caja", "Caja por sucursal"],
    "teso-planificacion": ["Liquidez y caja", "Planificación de pagos"], "teso-conciliacion": ["Liquidez y caja", "Conciliación de la proyección"],
    "teso-proyeccion-v3": ["Liquidez y caja", null, true],
    "informe-granos": ["Granos y cobertura", "Informe: cobertura y rentabilidad"],
    "clientes": ["Clientes y comercial"], "cotizador": ["Clientes y comercial"], "vendedores": ["Clientes y comercial"], "vendedor-ficha": ["Clientes y comercial"],
    "clientes-flujo": ["Clientes y comercial"], "zonas-comerciales": ["Clientes y comercial"],
    "metas": ["Presupuesto"], "control": ["Presupuesto"],
    "imp-calendario": ["Cierre contable y reporting"], "imp-asientos": ["Cierre contable y reporting"], "imp-cierres": ["Cierre contable y reporting"],
    "imp-controles": ["Cierre contable y reporting"], "imp-matriz": ["Cierre contable y reporting"], "estados": ["Cierre contable y reporting", "Estados financieros de gestión"],
    "reporting": ["Cierre contable y reporting"], "reporting/caja": ["Cierre contable y reporting", "Reporte: caja y bancos"], "reporting/contabilidad": ["Cierre contable y reporting", "Reporte: contabilidad"],
    "reporting/gestion": ["Cierre contable y reporting", "Reporte: indicadores de gestión"], "reporting/operaciones": ["Cierre contable y reporting", "Reporte: operaciones"],
    "reporting/sucursales": ["Cierre contable y reporting", "Reporte: sucursales y negocios"],
    "cierre-cotejo": ["Cierre contable y reporting"], "cierre-estados": ["Cierre contable y reporting"], "cierre-puente": ["Cierre contable y reporting"],
    "imp-tablero": ["Impuestos"], "imp-iibb": ["Impuestos"], "imp-conciliacion": ["Impuestos"], "imp-optimizador": ["Impuestos"], "imp-impuestos": ["Impuestos"], "imp-agenda": ["Impuestos"], "imp-reglas": ["Impuestos"],
  };
  function vista(v) { const m = v.modulo || MODULO_DE_GRUPO[v.grupo]; if (m && !puede(m)) return;
    if (!v.modulo && m) v.modulo = m;
    const r = REUBICAR[v.id]; if (r) { v.grupo = r[0]; if (r[1]) v.titulo = r[1]; if (r[2]) v.oculta = true; }
    if (!v.grupo && /^granos/.test(v.id)) v.grupo = "Granos y cobertura";
    const i = v.despues ? vistas.findIndex(x => x.id === v.despues) : -1; if (i >= 0) vistas.splice(i + 1, 0, v); else vistas.push(v); }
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
  const GRUPOS = ["Dirección y gobierno", "Rentabilidad y valor", "Excelencia y reconversión", "Centros de costo", "Liquidez y caja", "Bancos", "Clientes y comercial", "Compras, stock y proveedores", "Granos y cobertura", "Mercado y entorno", "Presupuesto", "Cierre contable y reporting", "Impuestos", "Organización", "Configuración",
    // grupos viejos: sólo aparecen si una vista nueva todavía no fue reubicada
    "Dirección", "Estados financieros", "Comercial", "Análisis", "Tesorería", "Impuestos y cierre mensual", "Cierre y reporting", "Consultoría"];
  let navCerrados = {};
  try { navCerrados = JSON.parse(localStorage.getItem("desab.navCerrados") || "{}"); } catch (e) { }
  let filtroNavTxt = "";

  function menu() {
    const actual = location.hash.slice(2) || (vistas[0] && vistas[0].id);
    const q = filtroNavTxt.trim().toLowerCase();
    let h = `<div class="marca"><div class="logo">D</div><div><b>DESAB</b><span>Gobernanza y Valor</span></div></div>`;
    h += `<div class="nav-buscar-wrap"><input type="search" class="nav-buscar" id="nav-buscar-inp" placeholder="Filtrar pantallas… (/)" value="${esc(filtroNavTxt)}"></div>`;
    GRUPOS.forEach(g => {
      const vs = vistas.filter(v => v.grupo === g && !v.oculta && (!q || v.titulo.toLowerCase().includes(q) || g.toLowerCase().includes(q) || (v.sub || "").toLowerCase().includes(q)));
      if (!vs.length) return;
      const tieneActual = vs.some(v => v.id === actual);
      const abierto = q || tieneActual || !navCerrados[g];
      h += `<details class="nav-sec" data-g="${esc(g)}" ${abierto ? "open" : ""}><summary>${esc(g)}</summary>` +
        vs.map(v => `<a href="#/${v.id}" class="${v.id === actual ? "on" : ""}" title="${esc(v.sub || v.titulo)}">${icono(v.icono)}<span>${v.titulo}</span>${v.chip ? `<span class="chip ${v.chip[0]}">${v.chip[1]}</span>` : ""}</a>`).join("") +
        `</details>`;
    });
    h += `<div class="pie" id="pieNav"></div>`;
    h += `<div class="pie yo"><b>${esc(yo.nombre || yo.usuario || "")}</b>${yo.perfil ? ` · ${esc(yo.perfil)}` : ""}${yo.sin_login ? "<br>PC de desarrollo, sin ingreso" : `<br><a href="/entrar?cambiar=1" class="lnk">Cambiar clave</a> · <a href="#" class="lnk" id="salir">Salir</a>`}${yo.version_app ? `<br><span class="mut">Versión ${esc(yo.version_app)}</span>` : ""}</div>`;
    $("#nav").innerHTML = h;
    $$("#nav a").forEach(a => a.onclick = () => document.querySelector(".app").classList.remove("menu"));
    $$("details.nav-sec", $("#nav")).forEach(d => d.ontoggle = () => {
      if (!filtroNavTxt) { navCerrados[d.dataset.g] = !d.open; try { localStorage.setItem("desab.navCerrados", JSON.stringify(navCerrados)); } catch (e) { } }
    });
    const inp = $("#nav-buscar-inp");
    if (inp) {
      inp.oninput = ev => {
        filtroNavTxt = ev.target.value;
        const pos = inp.selectionStart;
        menu();
        const ni = $("#nav-buscar-inp");
        if (ni) { ni.focus(); ni.setSelectionRange(pos, pos); }
      };
    }
    const sal = $("#salir"); if (sal) sal.onclick = async ev => { ev.preventDefault(); try { await fetch("/api/sesion", { method: "DELETE" }); } catch (e) { } location.href = "/entrar"; };
  }

  // ---------------------------------------------------------------- Pulso Corporativo y Gobernanza Siempre Conectados
  let pulsoDatos = null;
  const fmtFoco = (v, u) => v == null ? "–" : u === "%" ? f.P(v, 1) : u === "pp" ? f.PP(v, 1) : u === "M" ? (v >= 0 ? "+" : "") + f.N(v, 2) + " M" : u === "d" ? f.N(v, 0) + " d" : f.N(v, 2) + (u === "x" ? "x" : "");

  function renderPulsoBarra(P) {
    const bar = $("#pulso-barra"); if (!bar || !P) return;
    const dotTop = $("#pulso-dot-top");
    if (dotTop) dotTop.className = "pulso-dot " + (P.estado_global || "ok");
    const pil = P.pilares || {}, gob = P.gobernanza || {}, op = P.operacion || {};
    const orden = ["Liquidez", "Rentabilidad", "Solvencia", "Riesgo"];
    const itemsPil = orden.map(d => {
      const p = pil[d]; if (!p) return "";
      return `<button type="button" class="pulso-item" data-ir-dim="${esc(d)}" title="${esc(d)}: ${p.ok}/${p.total} en meta · ${esc(p.foco_lbl)}: ${fmtFoco(p.foco_val, p.foco_u)} (clic para abrir en Equilibrio)">
        <span class="pulso-dot ${p.estado}"></span>
        <span class="pi-dim">${esc(d)}</span>
        <span class="pi-val">${fmtFoco(p.foco_val, p.foco_u)}</span>
        <span class="pi-sub">${p.ok}/${p.total}</span>
      </button>`;
    }).join("");
    const nDec = (gob.decisiones_aprobar || 0) + (gob.decisiones_dictamen || 0);
    const estGob = gob.decisiones_aprobar > 0 ? "av" : "ok";
    const cobGr = op.granos && op.granos.pct_cubierto != null ? ` · Granos ${f.P(op.granos.pct_cubierto, 0)} cub.` : "";
    bar.innerHTML = `
      <button type="button" class="pulso-item" id="pi-score" title="Índice de Equilibrio Corporativo ponderado (Liquidez, Rentabilidad, Solvencia y Riesgo). Clic para abrir el Radar en vivo.">
        <span class="pulso-dot ${P.estado_global || "ok"}"></span>
        <span class="pi-dim">Equilibrio</span>
        <span class="pi-val">${P.score_global ?? "–"}/100</span>
      </button>
      <span class="pulso-sep"></span>
      ${itemsPil}
      <span class="pulso-sep"></span>
      <a href="#/agentes" class="pulso-item" title="Gobernanza Corporativa (Escala DoA y Bandeja del Mellizo Digital)">
        <span class="pulso-dot ${estGob}"></span>
        <span class="pi-dim">Gobernanza DoA</span>
        <span class="pi-val">${nDec ? nDec + " pend." : "Al día"}</span>
        <span class="pi-sub">Cierre ${gob.cierre_ok || 0}/${gob.cierre_total || 0}</span>
      </a>
      <div class="pulso-der">
        <span class="mut" style="white-space:nowrap;font-size:11px">ERP conectado · Corte <b>${esc(f.mes(P.cerrado) || P.cerrado || "")}</b>${cobGr}</span>
        <a href="#/equilibrio" class="btn chico" style="min-height:24px;padding:1px 8px;font-size:11px">Simulador ⚖</a>
      </div>`;
    const bScore = $("#pi-score", bar); if (bScore) bScore.onclick = () => abrirRadar(true);
    $$("[data-ir-dim]", bar).forEach(b => b.onclick = () => {
      ctx.eqDim = b.dataset.irDim;
      if (location.hash === "#/equilibrio") rutear(); else location.hash = "#/equilibrio";
    });
  }

  function renderRadarDrawer(P) {
    const dr = $("#radar-drawer"); if (!dr || !P) return;
    const pil = P.pilares || {}, gob = P.gobernanza || {}, op = P.operacion || {}, crit = P.criticos || [];
    const colEst = e => e === "ok" ? col("--good") : e === "av" ? col("--warning") : col("--critical");
    dr.innerHTML = `
      <div class="radar-cab">
        <div>
          <div class="migas">Monitoreo continuo conectado al ERP</div>
          <h2 style="margin:2px 0 0;font-size:16px">Radar de Equilibrio, Riesgo y Gobernanza</h2>
        </div>
        <button class="btn chico" id="cerrar-radar">✕ Cerrar</button>
      </div>
      <div class="radar-cuerpo">
        <div class="card" style="padding:12px 14px;background:var(--surface-2)">
          <div style="display:flex;justify-content:space-between;align-items:center">
            <div>
              <div class="mut" style="font-size:11px;text-transform:uppercase;letter-spacing:.05em;font-weight:650">Índice de Equilibrio Corporativo</div>
              <div style="font-size:24px;font-weight:750;font-variant-numeric:tabular-nums">${P.score_global}/100 <span class="chip ${P.estado_global}" style="vertical-align:middle">${P.estado_global === "ok" ? "En equilibrio" : P.estado_global === "av" ? "Tensión moderada" : "Desequilibrio activo"}</span></div>
            </div>
            <a href="#/equilibrio" class="btn pri chico" id="ir-eq-sim">Abrir Simulador</a>
          </div>
          <div class="nota" style="margin-top:4px">Balance en tiempo real entre Liquidez (caja), Rentabilidad (ROIC−WACC), Solvencia (estructura de fondeo) y Riesgo (crédito y granos).</div>
        </div>

        <div class="radar-pilares">
          ${["Liquidez", "Rentabilidad", "Solvencia", "Riesgo"].map(d => {
            const p = pil[d] || {};
            return `<div class="radar-pilar" data-rdim="${esc(d)}">
              <div class="rp-top"><span>${esc(d)}</span><span class="chip ${p.estado || "neu"}">${p.ok || 0}/${p.total || 0} meta</span></div>
              <div class="rp-val">${fmtFoco(p.foco_val, p.foco_u)}</div>
              <div class="rp-sub">${esc(p.foco_lbl || "")} · Meta ${fmtFoco(p.foco_meta, p.foco_u)}</div>
              <div class="radar-barra-prog"><i style="width:${p.score || 0}%;background:${colEst(p.estado)}"></i></div>
            </div>`;
          }).join("")}
        </div>

        <div>
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
            <b style="font-size:12.5px;text-transform:uppercase;letter-spacing:.05em;color:var(--text-2)">Desvíos críticos y Reglas de Gobernanza (DoA)</b>
            <a href="#/causas" class="lnk" style="font-size:12px" id="ir-causas-r">Ver árbol causal →</a>
          </div>
          <div style="display:grid;gap:8px">
            ${crit.length ? crit.slice(0, 6).map(c => `
              <div style="padding:10px 12px;border-radius:9px;border:1px solid var(--line);background:var(--surface-2);font-size:12px">
                <div style="display:flex;justify-content:space-between;gap:8px;align-items:center">
                  <b><span class="pulso-dot ${c.estado}" style="margin-right:6px"></span>${esc(c.nombre)} (${esc(c.dim)})</b>
                  <span style="font-variant-numeric:tabular-nums"><b>${fmtFoco(c.hoy, c.unidad)}</b> <span class="mut">vs ${c.sentido}${fmtFoco(c.meta, c.unidad)}</span></span>
                </div>
                ${c.gob && c.gob.puesto ? `<div class="t2" style="margin-top:4px"><b>Responsable:</b> ${esc(c.gob.puesto)} · <b>DoA:</b> ${esc(c.gob.doa)}</div>` : ""}
                <div style="display:flex;justify-content:space-between;align-items:center;margin-top:6px;gap:8px">
                  <span class="mut" style="font-size:11.5px">${esc((c.gob && c.gob.palanca) || "")}</span>
                  ${c.gob && c.gob.vista ? `<a href="#/${esc(c.gob.vista)}" class="btn chico radar-nav-lnk" style="min-height:24px;padding:1px 8px;font-size:11px">${esc(c.gob.vista_lbl || "Ir")} →</a>` : ""}
                </div>
              </div>`).join("") : `<div class="aviso info">Los 18 indicadores están dentro de la meta del Directorio.</div>`}
          </div>
        </div>

        <div>
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
            <b style="font-size:12.5px;text-transform:uppercase;letter-spacing:.05em;color:var(--text-2)">Bandeja de Decisiones y Control Interno</b>
            <a href="#/agentes" class="lnk radar-nav-lnk" style="font-size:12px">Ir a Bandeja (${(gob.decisiones_aprobar || 0) + (gob.decisiones_dictamen || 0)}) →</a>
          </div>
          ${(gob.propuestas_top || []).length ? `<div style="display:grid;gap:6px">${gob.propuestas_top.map(p => `
            <a href="#/agentes" class="radar-nav-lnk" style="display:block;padding:8px 11px;border-radius:8px;border:1px solid var(--line);background:var(--surface-2);color:var(--text);text-decoration:none;font-size:12px">
              <div style="display:flex;justify-content:space-between;gap:6px"><b>#${p.id} · ${esc(p.titulo)}</b><span class="chip ${p.estado === "para aprobar" ? "av" : "neu"}">${esc(p.estado)}</span></div>
              <div class="mut" style="margin-top:2px">Propone: ${esc(p.puesto)} · Aprueba: <b>${esc(p.aprueba)}</b>${p.impacto_eva_usd ? ` · EVA +${f.M(p.impacto_eva_usd)} M` : ""}</div>
            </a>`).join("")}</div>` : `<div class="mut" style="font-size:12px">No hay propuestas pendientes de firma en la Bandeja.</div>`}
        </div>

        <div style="padding:10px 12px;border-radius:9px;border:1px solid var(--line);background:var(--surface-2);font-size:12px;display:grid;gap:4px">
          <b style="font-size:11.5px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted)">Módulos Operativos Conectados</b>
          <div><b>Tesorería:</b> ${op.tesoreria && !op.tesoreria.error ? `Posición neta ${f.M(op.tesoreria.posicion_neta)} M · Brecha vs. mínima ${f.S(op.tesoreria.brecha_caja_minima)} M` : "Sin sincronizar"}</div>
          <div><b>Bancos:</b> ${op.bancos && !op.bancos.error ? `Saldo ${f.M(op.bancos.saldo_bancos)} M · ${op.bancos.pendientes_conciliar || 0} partidas por conciliar` : "Sin sincronizar"}</div>
          <div><b>Granos A3:</b> ${op.granos && !op.granos.error ? `Exposición neta ${f.M(op.granos.posicion_neta_usd)} M · Cobertura ${f.P(op.granos.pct_cubierto, 0)}` : "Sin sincronizar"}</div>
          <div><b>Presupuesto por puesto:</b> ${gob.ppto_aprobados || 0}/${gob.ppto_total || 0} paquetes aprobados · <b>Cierre:</b> ${gob.cierre_ok || 0}/${gob.cierre_total || 0} controles OK</div>
        </div>
      </div>`;
    const btnC = $("#cerrar-radar", dr); if (btnC) btnC.onclick = () => abrirRadar(false);
    const btnSim = $("#ir-eq-sim", dr); if (btnSim) btnSim.onclick = () => abrirRadar(false);
    $$(".radar-nav-lnk", dr).forEach(a => a.onclick = () => abrirRadar(false));
    $$("[data-rdim]", dr).forEach(elP => elP.onclick = () => {
      ctx.eqDim = elP.dataset.rdim;
      abrirRadar(false);
      if (location.hash === "#/equilibrio") rutear(); else location.hash = "#/equilibrio";
    });
  }

  function abrirRadar(mostrar) {
    const dr = $("#radar-drawer"); if (!dr) return;
    const on = mostrar === undefined ? !dr.classList.contains("abierto") : !!mostrar;
    dr.classList.toggle("abierto", on);
    dr.setAttribute("aria-hidden", on ? "false" : "true");
    if (on && pulsoDatos) renderRadarDrawer(pulsoDatos);
  }

  async function cargarPulso() {
    try {
      pulsoDatos = await api("/api/equilibrio/pulso");
      renderPulsoBarra(pulsoDatos);
      const dr = $("#radar-drawer");
      if (dr && dr.classList.contains("abierto")) renderRadarDrawer(pulsoDatos);
    } catch (e) { /* silencioso si el módulo no está disponible */ }
  }

  // ---------------------------------------------------------------- Paleta de Comandos (Ctrl+K)
  function abrirCmd(mostrar) {
    const m = $("#cmd-modal"); if (!m) return;
    const on = mostrar === undefined ? !m.classList.contains("abierto") : !!mostrar;
    m.classList.toggle("abierto", on);
    m.setAttribute("aria-hidden", on ? "false" : "true");
    if (!on) return;
    const items = [
      ...vistas.map(v => ({ t: v.titulo, sub: v.sub || "", g: v.grupo, fn: () => { location.hash = "#/" + v.id; } })),
      { t: "Abrir Radar de Equilibrio y Gobernanza en Vivo", sub: "Monitoreo simultáneo de Liquidez, Rentabilidad, Solvencia, Riesgo y DoA", g: "Acción rápida", fn: () => abrirRadar(true) },
      { t: "Simulador Interactivo de Equilibrio Financiero", sub: "Probar impacto simultáneo en Caja, EVA y Altman Z″", g: "Acción rápida", fn: () => { ctx.eqSim = true; location.hash = "#/equilibrio"; } },
      { t: "Cambiar tema visual (Claro / Oscuro)", sub: "Alternar apariencia de la plataforma", g: "Acción rápida", fn: () => $("#tema").click() },
    ];
    m.innerHTML = `<div class="cmd-box" role="dialog" aria-label="Buscador rápido">
      <input type="search" class="cmd-input" id="cmd-inp" placeholder="Buscar pantalla, indicador de equilibrio, riesgo o decisión de gobierno… (Esc para cerrar)">
      <div class="cmd-lista" id="cmd-lista"></div>
    </div>`;
    const inp = $("#cmd-inp", m), lst = $("#cmd-lista", m);
    let sel = 0, filtrados = items;
    const pintar = () => {
      const q = inp.value.trim().toLowerCase();
      filtrados = !q ? items : items.filter(x => x.t.toLowerCase().includes(q) || x.g.toLowerCase().includes(q) || x.sub.toLowerCase().includes(q));
      sel = Math.min(sel, Math.max(0, filtrados.length - 1));
      lst.innerHTML = filtrados.length ? filtrados.map((x, i) => `<div class="cmd-item ${i === sel ? "activo" : ""}" data-i="${i}">
        <div><b>${esc(x.t)}</b>${x.sub ? `<div class="mut" style="font-size:11.5px">${esc(x.sub)}</div>` : ""}</div>
        <span class="ci-g">${esc(x.g)}</span>
      </div>`).join("") : `<div class="vacio">Sin coincidencias</div>`;
      $$(".cmd-item", lst).forEach(elI => elI.onclick = () => { const it = filtrados[+elI.dataset.i]; abrirCmd(false); if (it) it.fn(); });
    };
    inp.oninput = () => { sel = 0; pintar(); };
    inp.onkeydown = ev => {
      if (ev.key === "ArrowDown") { ev.preventDefault(); sel = Math.min(sel + 1, filtrados.length - 1); pintar(); }
      else if (ev.key === "ArrowUp") { ev.preventDefault(); sel = Math.max(sel - 1, 0); pintar(); }
      else if (ev.key === "Enter" && filtrados[sel]) { ev.preventDefault(); const it = filtrados[sel]; abrirCmd(false); it.fn(); }
      else if (ev.key === "Escape") { ev.preventDefault(); abrirCmd(false); }
    };
    m.onclick = ev => { if (ev.target === m) abrirCmd(false); };
    pintar();
    setTimeout(() => inp.focus(), 20);
  }

  const filtrosDisponibles = {};   // id -> fn(ctx) => Element (los registra cada módulo; p. ej. version, entidad, escenario, mes)
  function filtro(id, fn) { filtrosDisponibles[id] = fn; }
  let rutaActual = null, renderToken = 0;
  async function rutear() {
    const id = location.hash.slice(2) || (vistas[0] && vistas[0].id);
    const v = vistas.find(x => x.id === id) || vistas[0]; if (!v) return;
    rutaActual = v; menu();
    const mg = $("#migas"); if (mg) mg.textContent = v.grupo || "Gobernanza corporativa";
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
      cargarPulso();
      rutear();
    };
    setTimeout(seguir, 3000);
  }
  function iniciar() {
    window.addEventListener("hashchange", rutear);
    if (puede("actualizar", "C")) {
      const b = el(`<button class="btn chico" id="actTodo" title="Relee el ERP para todos los módulos (5 a 10 minutos)">↻ Sincronizar ERP</button>`);
      b.onclick = () => actualizarTodo(b); $("#tema").before(b);
      api("/api/actualizar-todo").then(s => { if (s.corriendo) { b.disabled = true; b.textContent = "Actualizando…"; setTimeout(() => actualizarTodo(b), 10); } }).catch(() => { });
    }
    $("#tema").onclick = () => { const r = document.documentElement, d = r.dataset.theme === "dark" || (!r.dataset.theme && matchMedia("(prefers-color-scheme: dark)").matches); r.dataset.theme = d ? "light" : "dark"; try { localStorage.setItem("desab.tema", r.dataset.theme); } catch (e) { } rutear(); };
    try { const t = localStorage.getItem("desab.tema"); if (t) document.documentElement.dataset.theme = t; } catch (e) { }
    $("#hamb").onclick = () => document.querySelector(".app").classList.toggle("menu");
    const btnCol = $("#colapsar-nav");
    if (btnCol) {
      try { if (localStorage.getItem("desab.navCol") === "1") $(".app").classList.add("nav-colapsado"); } catch (e) { }
      btnCol.onclick = () => {
        const c = $(".app").classList.toggle("nav-colapsado");
        btnCol.textContent = c ? "⇥" : "⇤";
        try { localStorage.setItem("desab.navCol", c ? "1" : "0"); } catch (e) { }
        setTimeout(() => charts.forEach(ch => { try { ch.resize(); } catch (e) { } }), 210);
      };
    }
    const btnRadar = $("#btn-radar"); if (btnRadar) btnRadar.onclick = () => abrirRadar();
    const btnCmd = $("#btn-cmd"); if (btnCmd) btnCmd.onclick = () => abrirCmd(true);
    window.addEventListener("keydown", ev => {
      if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "k") { ev.preventDefault(); abrirCmd(); }
      else if (ev.altKey && ev.key.toLowerCase() === "m" && btnCol) { ev.preventDefault(); btnCol.click(); }
      else if (ev.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(( document.activeElement || {} ).tagName)) { ev.preventDefault(); abrirCmd(true); }
    });
    cargarPulso();
    setInterval(cargarPulso, 60000);
    rutear();
  }
  /* Dentro del Tablero (?embed=1&hor=&desde=&hasta=&uni=): el horizonte elegido arriba en el Tablero. Cada vista con filtro de período
     lo toma como valor inicial (UI.embed.desde('mes'|'dia'), UI.embed.hasta(...)); fuera del Tablero devuelve null y la vista usa su defecto. */
  const EMB = window.DESAB_EMBED || {};
  const finMes = ym => { const [y, m] = ym.split("-").map(Number); return ym + "-" + String(new Date(y, m, 0).getDate()).padStart(2, "0"); };
  const embed = { activo: !!(EMB.desde || EMB.hasta), hor: EMB.hor || null, uni: EMB.uni || null,
    desde: (fmt = "mes") => EMB.desde && EMB.desde !== "0000-00" && EMB.hor !== "serie" ? (fmt === "dia" ? EMB.desde + "-01" : EMB.desde) : null,
    hasta: (fmt = "mes") => (EMB.hasta || EMB.mes) && EMB.hor !== "serie" ? (fmt === "dia" ? finMes(EMB.hasta || EMB.mes) : (EMB.hasta || EMB.mes)) : null };
  window.UI = { embed, yo, vistas, puede, $, $$, api, toast, el, card, grafDiv, kpis, tabla, seg, pestanas, f, cls, esc, col, serie, ctx, setCtx, vista, filtro, selectFiltro, iniciar, rutear, montar, cargarPulso, abrirRadar, abrirCmd, onCtx: fn => oyentes.push(fn), icono };
  window.G = G;
})();
