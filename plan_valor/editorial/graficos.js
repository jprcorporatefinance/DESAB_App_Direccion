/* JPR · gráficos editoriales en SVG, sin librerías.
   Gramática: cascada = composición, barras = comparación, líneas = serie, dispersión = relación.
   Cada marca lleva globo con la operación (op) y, si se pasa onDrill, abre el detalle al hacer clic o Enter.
   Uso: ED.barras(el, {...}); ED.cascada(el, {...}); ED.lineas(el, {...}); ED.dispersion(el, {...}); ED.redibujar(); */
(function () {
  const NS = "http://www.w3.org/2000/svg", lista = [];
  const v = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  const mk = (t, a, p) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; };
  const fmt = (x, d = 1) => x.toLocaleString("es-AR", { minimumFractionDigits: d, maximumFractionDigits: d });
  const sig = (x, d) => (x > 0 ? "+" : "") + fmt(x, d);
  function escala(lo, hi, n = 5) {               // marcas redondas que cubren [lo, hi]
    const paso0 = (hi - lo) / n, p = Math.pow(10, Math.floor(Math.log10(paso0))), m = paso0 / p;
    const paso = (m <= 1 ? 1 : m <= 2 ? 2 : m <= 2.5 ? 2.5 : m <= 5 ? 5 : 10) * p;
    const a = Math.floor(lo / paso) * paso, b = Math.ceil(hi / paso) * paso, ts = [];
    for (let x = a; x <= b + paso / 2; x += paso) ts.push(+x.toFixed(10));
    return { a, b, ts };
  }
  function globo(caja) {
    const g = document.createElement("div"); g.className = "globo"; g.hidden = true; caja.appendChild(g);
    return {
      ver(ev, h) { g.innerHTML = h; g.hidden = false; const r = caja.getBoundingClientRect();
        let x = ev.clientX - r.left + 14, y = ev.clientY - r.top + 14; if (x + g.offsetWidth > r.width) x = Math.max(0, ev.clientX - r.left - g.offsetWidth - 14);
        g.style.left = x + "px"; g.style.top = y + "px"; },
      ocultar() { g.hidden = true; }
    };
  }
  function marca(el, gl, html, drill) {
    el.classList.add("marca"); el.setAttribute("tabindex", "0"); el.setAttribute("role", "img");
    el.addEventListener("mousemove", e => gl.ver(e, html)); el.addEventListener("mouseleave", () => gl.ocultar());
    el.addEventListener("focus", () => { const b = el.getBoundingClientRect(); gl.ver({ clientX: b.left + b.width / 2, clientY: b.top }, html); });
    el.addEventListener("blur", () => gl.ocultar());
    if (drill) { el.addEventListener("click", drill); el.addEventListener("keydown", e => { if (e.key === "Enter") drill(); }); }
  }
  const html = (t, op, val) => `<b>${t}</b>${op ? `<span class="op">${op}</span><br>` : ""}${val || ""}`;
  function lienzo(caja, W, H) { caja.innerHTML = ""; caja.classList.add("graf"); const s = mk("svg", { viewBox: `0 0 ${W} ${H}` }, caja); return { s, gl: globo(caja) }; }
  function rejilla(s, y, ts, L, W, d, u) {  // filetes horizontales, rótulo encima a la izquierda, cero más oscuro
    ts.forEach(t => { mk("line", { x1: L, x2: W, y1: y(t), y2: y(t), stroke: t === 0 ? v("--tinta") : v("--filete"), "stroke-width": t === 0 ? 1.2 : 1 }, s);
      mk("text", { x: L, y: y(t) - 4 }, s).textContent = fmt(t, d) + (u || ""); });
  }
  const color = c => c && c.startsWith("--") ? v(c) : (c || v("--dato"));

  // barras verticales (una o varias series): o = {categorias, series:[{nombre, valores, color, ops?}], dec, unidad, alto, onDrill(i,j)}
  function barras(caja, o) {
    const W = 760, H = o.alto || 300, L = 52, T = 18, B = 34, { s, gl } = lienzo(caja, W, H);
    const todos = o.series.flatMap(x => x.valores); const e = escala(Math.min(0, ...todos), Math.max(0, ...todos));
    const y = x => T + (H - T - B) * (e.b - x) / (e.b - e.a); rejilla(s, y, e.ts, 0, W, o.decEje ?? 0, o.unidad);
    const n = o.categorias.length, k = o.series.length, gw = (W - L) / n, bw = Math.min(64, gw * 0.7 / k);
    o.categorias.forEach((c, i) => {
      o.series.forEach((se, j) => { const val = se.valores[i], x = L + i * gw + (gw - bw * k - 4 * (k - 1)) / 2 + j * (bw + 4);
        const r = mk("rect", { x, y: Math.min(y(0), y(val)), width: bw, height: Math.max(1, Math.abs(y(val) - y(0))), fill: color(se.colores?.[i] || se.color) }, s);
        marca(r, gl, html(`${c}${k > 1 ? " · " + se.nombre : ""}`, se.ops?.[i], `= ${sig(val, o.dec ?? 1)}${o.unidad || ""}`), o.onDrill && (() => o.onDrill(i, j)));
        if (o.etiquetas !== false) mk("text", { x: x + bw / 2, y: val >= 0 ? y(val) - 5 : y(val) + 15, "text-anchor": "middle", class: "et" }, s).textContent = sig(val, o.dec ?? 1); });
      mk("text", { x: L + i * gw + gw / 2, y: H - 14, "text-anchor": "middle" }, s).textContent = c;
      if (o.sub) mk("text", { x: L + i * gw + gw / 2, y: H, "text-anchor": "middle" }, s).textContent = o.sub[i];
    });
  }
  // cascada: o = {pasos:[{nombre, valor, total?, op}], dec, unidad}
  function cascada(caja, o) {
    const W = 760, H = o.alto || 330, T = 18, B = 78, { s, gl } = lienzo(caja, W, H);
    let acc = 0; const tramos = o.pasos.map(p => { let a, b; if (p.total) { a = 0; b = p.valor; acc = p.valor; } else { a = acc; b = acc + p.valor; acc = b; } return { ...p, a, b }; });
    const e = escala(Math.min(0, ...tramos.flatMap(t => [t.a, t.b])), Math.max(0, ...tramos.flatMap(t => [t.a, t.b])));
    const y = x => T + (H - T - B) * (e.b - x) / (e.b - e.a); rejilla(s, y, e.ts, 0, W, o.decEje ?? 1, o.unidad);
    const L = 52, gw = (W - L) / tramos.length, bw = gw * 0.6;
    tramos.forEach((t, i) => { const x = L + i * gw + (gw - bw) / 2, col = t.total ? v("--tinta-2") : t.valor >= 0 ? v("--dato") : v("--negativo");
      if (i > 0) mk("line", { x1: x - (gw - bw), x2: x, y1: y(t.a), y2: y(t.a), stroke: v("--gris"), "stroke-dasharray": "2 2" }, s);
      const r = mk("rect", { x, y: y(Math.max(t.a, t.b)), width: bw, height: Math.max(1, Math.abs(y(t.a) - y(t.b))), fill: t.especial ? v("--especial") : col }, s);
      const txt = t.total ? fmt(t.valor, o.dec ?? 2) : sig(t.valor, o.dec ?? 2);
      marca(r, gl, html(t.nombre, t.op, `= ${txt}${o.unidad || ""}`), o.onDrill && (() => o.onDrill(i)));
      const baja = t.total ? t.valor < 0 : t.valor < 0;
      mk("text", { x: x + bw / 2, y: baja ? y(Math.min(t.a, t.b)) + 15 : y(Math.max(t.a, t.b)) - 5, "text-anchor": "middle", class: "et" }, s).textContent = txt;
      const r2 = mk("text", { x: x + bw / 2, y: H - B + 16, "text-anchor": "end", transform: `rotate(-38 ${x + bw / 2} ${H - B + 16})` }, s); r2.textContent = t.nombre; });
  }
  // líneas: o = {x:[etiquetas], series:[{nombre, valores, color}], dec, unidad}
  function lineas(caja, o) {
    const W = 760, H = o.alto || 300, T = 18, B = 30, R = 90, { s, gl } = lienzo(caja, W, H);
    const todos = o.series.flatMap(x => x.valores.filter(z => z != null)); const e = escala(Math.min(...todos, o.desdeCero ? 0 : Infinity), Math.max(...todos));
    const y = z => T + (H - T - B) * (e.b - z) / (e.b - e.a), X = i => 52 + (W - R - 52) * i / Math.max(1, o.x.length - 1);
    rejilla(s, y, e.ts, 0, W - R, o.decEje ?? 0, o.unidad);
    o.x.forEach((c, i) => { if (i % Math.ceil(o.x.length / 8) === 0 || i === o.x.length - 1) mk("text", { x: X(i), y: H - 8, "text-anchor": "middle" }, s).textContent = c; });
    o.series.forEach(se => { const col = color(se.color); let d = "";
      se.valores.forEach((z, i) => { if (z != null) d += (d ? "L" : "M") + X(i) + "," + y(z); });
      mk("path", { d, fill: "none", stroke: col, "stroke-width": 2.2 }, s);
      se.valores.forEach((z, i) => { if (z == null) return; const c = mk("circle", { cx: X(i), cy: y(z), r: 6, fill: "transparent" }, s);
        marca(c, gl, html(`${se.nombre} · ${o.x[i]}`, se.ops?.[i], `= ${fmt(z, o.dec ?? 1)}${o.unidad || ""}`), o.onDrill && (() => o.onDrill(i))); });
      const u = se.valores.length - 1; mk("text", { x: X(u) + 8, y: y(se.valores[u]) + 4, fill: col, style: `fill:${col}` }, s).textContent = se.nombre; });
  }
  // dispersión: o = {puntos:[{x,y,nombre,op,tam?,especial?}], ejeX, ejeY, dec}
  function dispersion(caja, o) {
    const W = 760, H = o.alto || 340, L = 52, T = 18, B = 34, { s, gl } = lienzo(caja, W, H);
    const ex = escala(Math.min(...o.puntos.map(p => p.x)), Math.max(...o.puntos.map(p => p.x))), ey = escala(Math.min(0, ...o.puntos.map(p => p.y)), Math.max(...o.puntos.map(p => p.y)));
    const X = z => L + (W - L - 10) * (z - ex.a) / (ex.b - ex.a), y = z => T + (H - T - B) * (ey.b - z) / (ey.b - ey.a);
    rejilla(s, y, ey.ts, 0, W, o.decEje ?? 0, o.unidadY);
    ex.ts.forEach(t => mk("text", { x: X(t), y: H - 12, "text-anchor": "middle" }, s).textContent = fmt(t, 0));
    mk("text", { x: W, y: H, "text-anchor": "end" }, s).textContent = o.ejeX || "";
    o.puntos.forEach((p, i) => { const c = mk("circle", { cx: X(p.x), cy: y(p.y), r: p.tam || 5, fill: p.especial ? v("--especial") : v("--dato"), "fill-opacity": .8 }, s);
      marca(c, gl, html(p.nombre, p.op, ""), o.onDrill && (() => o.onDrill(i))); });
  }
  const tipos = { barras, cascada, lineas, dispersion };
  function registrar(t) { return (caja, o) => { lista.push([t, caja, o]); tipos[t](caja, o); }; }
  window.ED = { barras: registrar("barras"), cascada: registrar("cascada"), lineas: registrar("lineas"), dispersion: registrar("dispersion"),
    redibujar() { lista.forEach(([t, c, o]) => tipos[t](c, o)); }, fmt, sig };
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => ED.redibujar());
  new MutationObserver(() => ED.redibujar()).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
})();
