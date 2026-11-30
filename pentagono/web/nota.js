/* Tablero de la Dirección · La respuesta del CFO digital como nota de The Economist (skill jpr-diseno-editorial).
   El puesto entrega un JSON validado por agentes/nota.py y guardado en la corrida como bloque ```nota. Acá se dibuja:
     cabezal · sección con etiqueta roja · titular que afirma · bajada · firma
     el razonamiento pieza por pieza (pregunta, dato, cuenta con valores, lectura) con su gráfico al lado de la pieza
     la composición de las piezas en la respuesta general
     (a) qué se debió hacer para no quedar negativo · (b) qué se debió potenciar · (c) conclusiones · fuentes
   Gráficos en SVG sin librerías: barras, cascada, líneas, dispersión, flujograma, infografía y cintas. Cada marca tiene globo con
   la cuenta (op) y, si trae «hijo», abre el gráfico de detalle en el mismo lugar con migas de pan para volver.
   Uso: window.NOTA.html(texto, md) → HTML (o null si el texto no trae nota); se hidrata solo al entrar al documento. */
(function () {
  const NS = 'http://www.w3.org/2000/svg';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const inl = s => esc(s).replace(/\[([^\]]+)\]\((#\/[^)\s"]+)\)/g, '<a href="$2">$1</a>').replace(/\*\*(.+?)\*\*/g, '<b>$1</b>');
  const fmt = (x, d = 1) => x == null || isNaN(x) ? '–' : Number(x).toLocaleString('es-AR', { minimumFractionDigits: d, maximumFractionDigits: d });
  const sig = (x, d) => (x > 0 ? '+' : '') + fmt(x, d);
  const mk = (t, a, p) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; };
  const REG = {}; let SEQ = 0;

  // ------------------------------------------------------------------ tipografía y estilos (tokens propios: no dependen del Tablero)
  function estilos() {
    if (document.getElementById('nota-estilos')) return;
    const l = document.createElement('link'); l.rel = 'stylesheet';
    l.href = 'https://fonts.googleapis.com/css2?family=Libre+Caslon+Display&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;1,8..60,400&family=IBM+Plex+Sans+Condensed:wght@400;500;600&display=swap';
    document.head.appendChild(l);
    const s = document.createElement('style'); s.id = 'nota-estilos';
    s.textContent = `
.nota-eco{--papel:#fff;--tinta:#121212;--tinta-2:#3b3b3b;--gris:#6b6b6b;--filete:#d6d6d6;--marca:#e3120b;--dato:#1f4fa8;--dato-2:#6d8fcf;--dato-3:#b9c8e8;--especial:#1e7a4c;--negativo:#a8322b;
  --titular:"Libre Caslon Display","Libre Caslon Text",Georgia,serif;--texto:"Source Serif 4",Georgia,serif;--rotulo:"IBM Plex Sans Condensed","Arial Narrow",system-ui,sans-serif;
  background:var(--papel);color:var(--tinta);font-family:var(--texto);font-size:16.5px;line-height:1.6;-webkit-font-smoothing:antialiased;max-width:1040px;margin:0 auto}
.nota-pagina .nota-eco{font-size:18px}
.nota-eco *{box-sizing:border-box}
.nota-eco .n-cabezal{display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px 16px;border-top:4px solid var(--marca);border-bottom:1px solid var(--tinta);padding:8px 0 7px;font:12px var(--rotulo);letter-spacing:.06em;text-transform:uppercase}
.nota-eco .n-cabezal span{color:var(--gris)}
.nota-eco .n-apertura{padding:22px 0 18px;border-bottom:1px solid var(--filete)}
.nota-eco .n-seccion{font:600 13.5px var(--rotulo);letter-spacing:.04em;display:flex;gap:10px;align-items:center}
.nota-eco .n-seccion::before{content:"";width:22px;height:9px;background:var(--marca);flex:none}
.nota-eco h1{font-family:var(--titular);font-weight:400;font-size:clamp(28px,4.2vw,44px);line-height:1.06;letter-spacing:-.01em;margin:12px 0 0;text-wrap:balance;color:var(--tinta)}
.nota-pagina .nota-eco h1{font-size:clamp(34px,5.4vw,58px)}
.nota-eco .n-bajada{font-style:italic;font-size:1.18em;line-height:1.42;color:var(--tinta-2);margin:14px 0 0;text-wrap:pretty}
.nota-eco .n-firma{font:12.5px var(--rotulo);color:var(--gris);margin-top:16px;display:flex;flex-wrap:wrap;gap:6px 16px;align-items:center}
.nota-eco .n-firma button{font:600 12px var(--rotulo);letter-spacing:.03em;border:1px solid var(--tinta);background:var(--papel);color:var(--tinta);padding:4px 10px;cursor:pointer}
.nota-eco .n-firma button:hover{background:var(--tinta);color:var(--papel)}
.nota-eco h2{font-family:var(--titular);font-weight:400;font-size:clamp(22px,2.8vw,30px);line-height:1.15;margin:40px 0 0;text-wrap:balance;color:var(--tinta)}
.nota-eco h3{font:600 13px var(--rotulo);letter-spacing:.05em;text-transform:uppercase;margin:26px 0 0;color:var(--tinta)}
.nota-eco p{margin:12px 0;text-wrap:pretty}
.nota-eco a{color:var(--dato);text-underline-offset:3px}
.nota-eco .n-capitular::first-letter{font-family:var(--titular);float:left;font-size:3.9em;line-height:.82;padding:6px 9px 0 0}
.nota-eco .n-pieza{display:grid;grid-template-columns:2.4em minmax(0,1fr);gap:0 10px;padding:16px 0 6px;border-top:1px solid var(--filete);margin-top:18px}
.nota-eco .n-pieza>.n-num{font-family:var(--titular);font-size:34px;line-height:1;color:var(--gris)}
.nota-eco .n-pieza h4{font:600 16px/1.35 var(--rotulo);text-transform:none;letter-spacing:0;margin:2px 0 8px;color:var(--tinta)}
.nota-eco .n-pieza dl{display:grid;grid-template-columns:5.6em minmax(0,1fr);gap:6px 12px;margin:0}
.nota-eco .n-pieza dt{font:600 11px var(--rotulo);letter-spacing:.07em;text-transform:uppercase;color:var(--gris);padding-top:4px}
.nota-eco .n-pieza dd{margin:0}
.nota-eco .n-pieza dd.n-cuenta{font:15px/1.6 var(--rotulo);font-variant-numeric:tabular-nums;border-left:1px solid var(--tinta);padding-left:12px;overflow-x:auto}
.nota-eco .n-pieza dd.n-dato{font:15px/1.5 var(--rotulo);font-variant-numeric:tabular-nums;color:var(--tinta-2)}
.nota-eco .n-porque{font-style:italic;color:var(--tinta-2);margin:22px 0 0;max-width:62ch}
.nota-eco figure{margin:10px 0 24px;padding-top:10px;border-top:1px solid var(--tinta);position:relative}
.nota-eco figure::before{content:"";position:absolute;top:-1px;left:0;width:22px;height:9px;background:var(--marca)}
.nota-eco figcaption.t{font:600 16px var(--rotulo);margin-top:10px}
.nota-eco figcaption.s{font:13.5px var(--rotulo);color:var(--gris);margin-top:2px}
.nota-eco figcaption.f{font:11.5px var(--rotulo);color:var(--gris);margin-top:8px}
.nota-eco .n-migas{font:12.5px var(--rotulo);color:var(--gris);margin-top:6px;display:flex;flex-wrap:wrap;gap:4px}
.nota-eco .n-migas button{font:inherit;border:0;background:none;padding:0;color:var(--dato);cursor:pointer;text-decoration:underline;text-underline-offset:3px}
.nota-eco .n-migas b{font-weight:600;color:var(--tinta)}
.nota-eco .n-pista{font:12px var(--rotulo);color:var(--gris);margin-top:4px}
.nota-eco .n-graf{position:relative;margin-top:8px}
.nota-eco .n-graf svg{display:block;width:100%;height:auto;overflow:visible}
.nota-eco .n-graf text{font-family:var(--rotulo);font-size:12px;fill:var(--gris)}
.nota-eco .n-graf .n-et{fill:var(--tinta);font-size:12.5px}
.nota-eco .n-graf .n-marca{cursor:default;transition:opacity .15s}
.nota-eco .n-graf .n-marca.n-drill{cursor:pointer}
.nota-eco .n-graf .n-marca:hover,.nota-eco .n-graf .n-marca:focus{opacity:.72;outline:none}
.nota-eco .n-globo{position:absolute;z-index:5;pointer-events:none;background:var(--papel);color:var(--tinta);border:1px solid var(--tinta);font:13px/1.45 var(--rotulo);padding:8px 10px;max-width:320px;box-shadow:0 2px 10px rgb(0 0 0/.08)}
.nota-eco .n-globo b{display:block;font-weight:600}
.nota-eco .n-globo .n-op{color:var(--gris);font-variant-numeric:tabular-nums;display:block}
.nota-eco .n-globo .n-ab{color:var(--dato);display:block;margin-top:3px}
.nota-eco .n-info{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:0 24px;border-bottom:1px solid var(--filete)}
.nota-eco .n-info>div{padding:12px 0 14px;border-top:1px solid var(--filete);position:relative}
.nota-eco .n-info b{display:block;font-family:var(--titular);font-weight:400;font-size:36px;line-height:1.05;color:var(--dato)}
.nota-eco .n-info .n-esp b{color:var(--especial)} .nota-eco .n-info .n-neg b{color:var(--negativo)}
.nota-eco .n-info span{display:block;font:13.5px/1.4 var(--rotulo);color:var(--tinta-2);margin-top:6px}
.nota-eco .n-info i{display:block;height:4px;background:var(--dato-3);margin-top:8px}
.nota-eco .n-info i u{display:block;height:4px;background:var(--dato)}
.nota-eco .n-info .n-esp i u{background:var(--especial)} .nota-eco .n-info .n-neg i u{background:var(--negativo)}
.nota-eco .n-recuadro{border-top:2px solid var(--tinta);border-bottom:1px solid var(--filete);padding:12px 0 6px;margin:26px 0}
.nota-eco .n-recuadro.n-alerta{border-top-color:var(--negativo)} .nota-eco .n-recuadro.n-especial{border-top-color:var(--especial)}
.nota-eco .n-recuadro>h3:first-child{margin-top:0}
.nota-eco .n-props{list-style:none;padding:0;margin:8px 0 0;counter-reset:p}
.nota-eco .n-props li{counter-increment:p;display:grid;grid-template-columns:2em minmax(0,1fr);gap:0 8px;padding:10px 0;border-bottom:1px solid var(--filete)}
.nota-eco .n-props li:last-child{border-bottom:0}
.nota-eco .n-props li::before{content:counter(p);font-family:var(--titular);font-size:24px;line-height:1;color:var(--gris)}
.nota-eco .n-props .n-resp{font:13px var(--rotulo);color:var(--gris);display:block;margin-top:2px}
.nota-eco .n-pieza .n-fte{display:block;font:12px var(--rotulo);color:var(--gris);margin-top:3px}
.nota-eco .n-busq{font:13px/1.5 var(--rotulo);color:var(--tinta-2);margin:8px 0 0;padding-left:1.1em}
.nota-eco .n-props .n-ef{font:15px var(--rotulo);font-variant-numeric:tabular-nums;display:block;margin-top:4px}
.nota-eco .n-props .n-ef small{color:var(--gris);font-size:13px}
.nota-eco .n-recuadro.n-especial .n-props .n-ef{color:var(--especial)}
.nota-eco .n-concl{margin:8px 0 0;padding-left:1.1em} .nota-eco .n-concl li{margin:6px 0}
.nota-eco .n-fuentes{margin-top:30px;padding-top:10px;border-top:1px solid var(--tinta);font:12.5px/1.5 var(--rotulo);color:var(--gris)}
.nota-eco .n-control{margin-top:18px;font:13px/1.5 var(--rotulo);color:var(--gris)}
.nota-pagina{position:fixed;top:0;left:0;bottom:0;width:100svw;max-width:100%;z-index:80;background:#fff;overflow:auto;padding:0 16px 64px}
.nota-pagina>.n-cerrar{position:sticky;top:0;display:flex;justify-content:flex-end;max-width:1040px;margin:0 auto;padding:10px 0;background:#fff;z-index:6}
.nota-pagina>.n-cerrar button{font:600 13px "IBM Plex Sans Condensed",sans-serif;border:1px solid #121212;background:#fff;padding:5px 12px;cursor:pointer}
.mel-resp:has(.nota-host){border-top:0}.mel-resp:has(.nota-host)>h4{display:none}
@media (max-width:560px){.nota-eco .n-pieza dl{grid-template-columns:1fr}.nota-eco .n-pieza dt{padding-top:0}.nota-eco .n-info b{font-size:30px}}
@media print{.nota-eco .n-firma button,.nota-pagina>.n-cerrar{display:none}}`;
    document.head.appendChild(s);
  }
  const V = (el, n) => getComputedStyle(el).getPropertyValue(n).trim();

  // ------------------------------------------------------------------ piezas comunes de los gráficos
  function escala(lo, hi, n = 5) {
    if (lo === hi) { hi = lo + (Math.abs(lo) || 1); }
    const paso0 = (hi - lo) / n, p = Math.pow(10, Math.floor(Math.log10(paso0))), m = paso0 / p;
    const paso = (m <= 1 ? 1 : m <= 2 ? 2 : m <= 2.5 ? 2.5 : m <= 5 ? 5 : 10) * p;
    const a = Math.floor(lo / paso + 1e-9) * paso, b = Math.ceil(hi / paso - 1e-9) * paso, ts = [];
    for (let x = a; x <= b + paso / 2; x += paso) ts.push(+x.toFixed(10));
    return { a, b, ts, dec: Math.max(0, -Math.floor(Math.log10(paso) + 1e-9)) };
  }
  function globo(caja) {
    const g = document.createElement('div'); g.className = 'n-globo'; g.hidden = true; caja.appendChild(g);
    return {
      ver(ev, h) { g.innerHTML = h; g.hidden = false; const r = caja.getBoundingClientRect();
        let x = ev.clientX - r.left + 14, y = ev.clientY - r.top + 14;
        if (x + g.offsetWidth > r.width) x = Math.max(0, ev.clientX - r.left - g.offsetWidth - 14);
        g.style.left = x + 'px'; g.style.top = y + 'px'; },
      ocultar() { g.hidden = true; }
    };
  }
  const htmlG = (t, op, val, hijo) => `<b>${esc(t)}</b>${val ? esc(val) : ''}${op ? `<span class="n-op">${esc(op).replace(/ \|\| Fuente: /, '</span><span class="n-op">Fuente: ')}</span>` : ''}${hijo ? '<span class="n-ab">Clic: abrir el detalle →</span>' : ''}`;
  function marca(el, ctx, titulo, op, val, hijo, rotulo) {
    el.classList.add('n-marca'); el.setAttribute('tabindex', '0'); el.setAttribute('role', hijo ? 'button' : 'img');
    el.setAttribute('aria-label', `${titulo}${val ? ' ' + val : ''}`);
    const h = htmlG(titulo, op, val, hijo);
    el.addEventListener('mousemove', e => ctx.gl.ver(e, h)); el.addEventListener('mouseleave', () => ctx.gl.ocultar());
    el.addEventListener('focus', () => { const b = el.getBoundingClientRect(); ctx.gl.ver({ clientX: b.left + b.width / 2, clientY: b.top }, h); });
    el.addEventListener('blur', () => ctx.gl.ocultar());
    if (hijo && ctx.drill) { el.classList.add('n-drill'); const ir = () => { ctx.gl.ocultar(); ctx.drill(hijo, rotulo || titulo); };
      el.addEventListener('click', ir); el.addEventListener('keydown', e => { if (e.key === 'Enter') ir(); }); }
  }
  function lienzo(caja, W, H) { caja.innerHTML = ''; caja.classList.add('n-graf'); const s = mk('svg', { viewBox: `0 0 ${W} ${H}` }, caja); return { s, gl: globo(caja) }; }
  function rejilla(s, y, e, L, W, u, col) {
    e.ts.forEach(t => { mk('line', { x1: L, x2: W, y1: y(t), y2: y(t), stroke: t === 0 ? col.tinta : col.filete, 'stroke-width': t === 0 ? 1.2 : 1 }, s);
      mk('text', { x: L, y: y(t) - 4 }, s).textContent = fmt(t, e.dec) + (u || ''); });
  }
  function colores(caja) { const r = caja.closest('.nota-eco') || document.documentElement;
    return { tinta: V(r, '--tinta'), tinta2: V(r, '--tinta-2'), gris: V(r, '--gris'), filete: V(r, '--filete'), dato: V(r, '--dato'), dato2: V(r, '--dato-2'),
             dato3: V(r, '--dato-3'), esp: V(r, '--especial'), neg: V(r, '--negativo') }; }
  const SERIE = c => [c.dato, c.dato2, c.dato3, c.tinta2];
  const corta = (t, n) => { t = String(t || ''); return t.length > n ? t.slice(0, n - 1) + '…' : t; };
  function lineasTexto(t, n) { const out = []; let cur = ''; String(t || '').split(/\s+/).forEach(w => { if ((cur + ' ' + w).trim().length > n && cur) { out.push(cur); cur = w; } else cur = (cur + ' ' + w).trim(); }); if (cur) out.push(cur); return out; }

  // barras (verticales; horizontales si hay muchas categorías o rótulos largos)
  function barras(caja, g, ctx) {
    const col = colores(caja), cats = g.categorias || [], ser = g.series || [], u = g.unidad || '', d = g.dec ?? 1;
    const sg = (v, dd) => g.signo || (ser.flatMap(x => x.valores).some(v => v < 0)) ? sig(v, dd) : fmt(v, dd);
    const horiz = g.horizontal ?? (cats.length > 6 || cats.some(c => String(c).length > 14));
    const todos = ser.flatMap(x => x.valores).filter(v => v != null), e = escala(Math.min(0, ...todos), Math.max(0, ...todos));
    const k = ser.length, pal = SERIE(col);
    if (horiz) {
      const fila = 30 * Math.max(1, k * 0.8), W = 760, L = 190, T = 22, H = T + cats.length * fila + 10, { s, gl } = lienzo(caja, W, H); ctx.gl = gl;
      const x = v => L + (W - L - 60) * (v - e.a) / (e.b - e.a);
      e.ts.forEach(t => { mk('line', { x1: x(t), x2: x(t), y1: T - 6, y2: H - 6, stroke: t === 0 ? col.tinta : col.filete }, s);
        mk('text', { x: x(t), y: T - 10, 'text-anchor': 'middle' }, s).textContent = fmt(t, e.dec) + u; });
      cats.forEach((c, i) => { const y0 = T + i * fila;
        mk('text', { x: L - 10, y: y0 + fila / 2 + 4, 'text-anchor': 'end', class: 'n-et' }, s).textContent = corta(c, 30);
        ser.forEach((se, j) => { const v = se.valores[i]; if (v == null) return; const bh = Math.min(18, (fila - 8) / k), yy = y0 + 4 + j * (bh + 2);
          const r = mk('rect', { x: Math.min(x(0), x(v)), y: yy, width: Math.max(1, Math.abs(x(v) - x(0))), height: bh,
            fill: se.especial || (se.especiales || [])[i] ? col.esp : (v < 0 && k === 1 && g.rojoNegativo !== false ? col.neg : pal[j % 4]) }, s);
          marca(r, ctx, `${c}${k > 1 ? ' · ' + se.nombre : ''}`, (se.ops || [])[i], ` = ${sg(v, d)}${u}`, (se.hijos || [])[i], c);
          mk('text', { x: v >= 0 ? x(v) + 5 : x(v) - 5, y: yy + bh / 2 + 4, 'text-anchor': v >= 0 ? 'start' : 'end', class: 'n-et' }, s).textContent = sg(v, d); }); });
    } else {
      const W = 760, H = g.alto || 300, L = 52, T = 18, B = 40, { s, gl } = lienzo(caja, W, H); ctx.gl = gl;
      const y = v => T + (H - T - B) * (e.b - v) / (e.b - e.a); rejilla(s, y, e, 0, W, u, col);
      const n = cats.length, gw = (W - L) / n, bw = Math.min(64, gw * 0.7 / k);
      cats.forEach((c, i) => {
        ser.forEach((se, j) => { const v = se.valores[i]; if (v == null) return; const x = L + i * gw + (gw - bw * k - 4 * (k - 1)) / 2 + j * (bw + 4);
          const r = mk('rect', { x, y: Math.min(y(0), y(v)), width: bw, height: Math.max(1, Math.abs(y(v) - y(0))),
            fill: se.especial || (se.especiales || [])[i] ? col.esp : (v < 0 && k === 1 && g.rojoNegativo !== false ? col.neg : pal[j % 4]) }, s);
          marca(r, ctx, `${c}${k > 1 ? ' · ' + se.nombre : ''}`, (se.ops || [])[i], ` = ${sg(v, d)}${u}`, (se.hijos || [])[i], c);
          mk('text', { x: x + bw / 2, y: v >= 0 ? y(v) - 5 : y(v) + 15, 'text-anchor': 'middle', class: 'n-et' }, s).textContent = sg(v, d); });
        mk('text', { x: L + i * gw + gw / 2, y: H - 18, 'text-anchor': 'middle' }, s).textContent = corta(c, 16);
      });
    }
    if (k > 1) leyenda(caja, ser.map((se, j) => [se.nombre, se.especial ? col.esp : pal[j % 4]]));
  }
  function leyenda(caja, items) {
    const d = document.createElement('div'); d.style.cssText = 'display:flex;flex-wrap:wrap;gap:4px 16px;font:13px var(--rotulo);color:var(--tinta-2);margin-top:6px';
    d.innerHTML = items.map(([t, c]) => `<span><i style="display:inline-block;width:11px;height:11px;margin-right:6px;vertical-align:-1px;background:${c}"></i>${esc(t)}</span>`).join('');
    caja.appendChild(d);
  }
  // cascada: composición o puente; los totales los dibuja en tinta, las restas en rojo oscuro, lo especial en verde
  function cascada(caja, g, ctx) {
    const col = colores(caja), u = g.unidad || '', d = g.dec ?? 2, pasos = g.pasos || [];
    const W = 760, H = g.alto || 340, T = 20, B = 92, { s, gl } = lienzo(caja, W, H); ctx.gl = gl;
    let acc = 0; const tr = pasos.map(p => { let a, b; if (p.total) { a = 0; b = p.valor; acc = p.valor; } else { a = acc; b = acc + p.valor; acc = b; } return { ...p, a, b }; });
    const e = escala(Math.min(0, ...tr.flatMap(t => [t.a, t.b])), Math.max(0, ...tr.flatMap(t => [t.a, t.b])));
    const y = v => T + (H - T - B) * (e.b - v) / (e.b - e.a); rejilla(s, y, e, 0, W, u, col);
    const L = 52, gw = (W - L) / tr.length, bw = Math.min(70, gw * 0.62);
    tr.forEach((t, i) => { const x = L + i * gw + (gw - bw) / 2, c = t.especial ? col.esp : t.total ? col.tinta2 : t.valor >= 0 ? col.dato : col.neg;
      if (i > 0) mk('line', { x1: x - (gw - bw), x2: x, y1: y(t.a), y2: y(t.a), stroke: col.gris, 'stroke-dasharray': '2 2' }, s);
      const r = mk('rect', { x, y: y(Math.max(t.a, t.b)), width: bw, height: Math.max(1, Math.abs(y(t.a) - y(t.b))), fill: c }, s);
      const txt = t.total ? fmt(t.valor, d) : sig(t.valor, d);
      marca(r, ctx, t.nombre, t.op, ` = ${txt}${u}`, t.hijo, t.nombre);
      mk('text', { x: x + bw / 2, y: (t.total ? t.valor < 0 : t.valor < 0) ? y(Math.min(t.a, t.b)) + 15 : y(Math.max(t.a, t.b)) - 5, 'text-anchor': 'middle', class: 'n-et' }, s).textContent = txt;
      lineasTexto(t.nombre, Math.max(10, Math.floor(gw / 7))).slice(0, 4).forEach((ln, j) =>
        mk('text', { x: x + bw / 2, y: H - B + 18 + j * 14, 'text-anchor': 'middle' }, s).textContent = ln); });
  }
  // líneas: serie en el tiempo; «hijos» por punto de x
  function lineas(caja, g, ctx) {
    const col = colores(caja), u = g.unidad || '', d = g.dec ?? 1, xs = g.x || [], ser = g.series || [], pal = SERIE(col);
    const W = 760, H = g.alto || 300, T = 18, B = 30, R = 110, { s, gl } = lienzo(caja, W, H); ctx.gl = gl;
    const todos = ser.flatMap(x => x.valores.filter(z => z != null)), e = escala(Math.min(...todos, g.desdeCero ? 0 : Infinity), Math.max(...todos, g.desdeCero ? 0 : -Infinity));
    const y = z => T + (H - T - B) * (e.b - z) / (e.b - e.a), X = i => 52 + (W - R - 52) * i / Math.max(1, xs.length - 1);
    rejilla(s, y, e, 0, W - R, u, col);
    xs.forEach((c, i) => { if (i % Math.ceil(xs.length / 8) === 0 || i === xs.length - 1) mk('text', { x: X(i), y: H - 8, 'text-anchor': 'middle' }, s).textContent = c; });
    ser.forEach((se, j) => { const c = se.especial ? col.esp : pal[j % 4]; let dd = '';
      se.valores.forEach((z, i) => { if (z != null) dd += (dd ? 'L' : 'M') + X(i) + ',' + y(z); });
      mk('path', { d: dd, fill: 'none', stroke: c, 'stroke-width': 2.2, 'stroke-dasharray': se.especial || se.estimado ? '6 4' : '' }, s);
      se.valores.forEach((z, i) => { if (z == null) return; const hijo = (g.hijos || [])[i];
        mk('circle', { cx: X(i), cy: y(z), r: hijo ? 3.5 : 2.2, fill: c }, s);
        const ci = mk('circle', { cx: X(i), cy: y(z), r: 9, fill: 'transparent' }, s);
        marca(ci, ctx, `${se.nombre} · ${xs[i]}`, (se.ops || [])[i], ` = ${fmt(z, d)}${u}`, hijo, xs[i]); });
      let u2 = se.valores.length - 1; while (u2 > 0 && se.valores[u2] == null) u2--;
      mk('text', { x: X(u2) + 8, y: y(se.valores[u2]) + 4, style: `fill:${c}` }, s).textContent = corta(se.nombre, 16); });
  }
  // dispersión: relación entre dos medidas; rotula los puntos si son pocos
  function dispersion(caja, g, ctx) {
    const col = colores(caja), P = g.puntos || [], W = 760, H = g.alto || 340, L = 52, T = 18, B = 40, { s, gl } = lienzo(caja, W, H); ctx.gl = gl;
    const ex = escala(Math.min(...P.map(p => p.x)), Math.max(...P.map(p => p.x))), ey = escala(Math.min(0, ...P.map(p => p.y)), Math.max(0, ...P.map(p => p.y)));
    const X = z => L + (W - L - 20) * (z - ex.a) / (ex.b - ex.a), y = z => T + (H - T - B) * (ey.b - z) / (ey.b - ey.a);
    rejilla(s, y, ey, 0, W, g.unidadY || '', col);
    ex.ts.forEach(t => mk('text', { x: X(t), y: H - 20, 'text-anchor': 'middle' }, s).textContent = fmt(t, ex.dec) + (g.unidadX || ''));
    mk('text', { x: W, y: H - 2, 'text-anchor': 'end' }, s).textContent = g.ejeX || '';
    mk('text', { x: 0, y: 8 }, s).textContent = g.ejeY || '';
    const mx = Math.max(...P.map(p => Math.abs(p.tam || 0)), 1);
    P.forEach(p => { const r = p.tam ? 4 + 14 * Math.sqrt(Math.abs(p.tam) / mx) : 6;
      const c = mk('circle', { cx: X(p.x), cy: y(p.y), r, fill: p.especial ? col.esp : p.y < 0 ? col.neg : col.dato, 'fill-opacity': .78 }, s);
      marca(c, ctx, p.nombre, p.op, ` · ${fmt(p.x, g.decX ?? 1)}${g.unidadX || ''} ; ${fmt(p.y, g.decY ?? g.dec ?? 1)}${g.unidadY || ''}`, p.hijo, p.nombre);
      if (P.length <= 14) mk('text', { x: X(p.x) + r + 4, y: y(p.y) + 4, class: 'n-et' }, s).textContent = corta(p.nombre, 18); });
  }
  // flujograma: columnas por profundidad, flechas medidas; dato en azul, cálculo en tinta, resultado en negrita (verde si especial)
  function flujograma(caja, g, ctx) {
    const col = colores(caja), N = g.nodos || [], E = g.enlaces || [], prof = {};
    N.forEach(n => prof[n.id] = 0);
    for (let k = 0; k < N.length; k++) E.forEach(e => { if (prof[e.de] != null && prof[e.a] != null) prof[e.a] = Math.max(prof[e.a], prof[e.de] + 1); });
    const cols = []; N.forEach(n => (cols[prof[n.id]] = cols[prof[n.id]] || []).push(n));
    const W = 760, nc = cols.length, cw = W / nc, bw = Math.min(170, cw - 34), lh = 15;
    const alto = n => 18 + lineasTexto(n.texto, Math.floor(bw / 7)).length * lh + (n.valor != null && n.valor !== '' ? 26 : 0);
    const H = Math.max(...cols.map(c => c.reduce((a, n) => a + alto(n) + 22, 0))) + 10, { s, gl } = lienzo(caja, W, H); ctx.gl = gl;
    const pos = {};
    cols.forEach((c, i) => { const tot = c.reduce((a, n) => a + alto(n) + 22, 0); let yy = (H - tot) / 2 + 6;
      c.forEach(n => { pos[n.id] = { x: i * cw + (cw - bw) / 2, y: yy, h: alto(n) }; yy += alto(n) + 22; }); });
    const defs = mk('defs', {}, s), m = mk('marker', { id: 'fl' + (++SEQ), viewBox: '0 0 10 10', refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: 'auto' }, defs);
    mk('path', { d: 'M0,0L10,5L0,10z', fill: col.tinta2 }, m);
    E.forEach(e => { const a = pos[e.de], b = pos[e.a]; if (!a || !b) return; const x1 = a.x + bw, y1 = a.y + a.h / 2, x2 = b.x - 2, y2 = b.y + b.h / 2, mxp = (x1 + x2) / 2;
      mk('path', { d: `M${x1},${y1}C${mxp},${y1} ${mxp},${y2} ${x2},${y2}`, fill: 'none', stroke: col.tinta2, 'stroke-width': 1.2, 'marker-end': `url(#fl${SEQ})` }, s);
      if (e.texto) mk('text', { x: mxp, y: (y1 + y2) / 2 - 5, 'text-anchor': 'middle' }, s).textContent = corta(e.texto, 22); });
    N.forEach(n => { const p = pos[n.id], gr = mk('g', {}, s), cl = n.clase || 'calculo';
      const c = n.especial ? col.esp : cl === 'dato' ? col.dato : cl === 'resultado' ? (n.negativo ? col.neg : col.tinta) : col.tinta2;
      mk('rect', { x: p.x, y: p.y, width: bw, height: p.h, fill: 'transparent' }, gr);
      mk('line', { x1: p.x, x2: p.x + bw, y1: p.y, y2: p.y, stroke: c, 'stroke-width': cl === 'resultado' ? 3 : 1.5 }, gr);
      let yy = p.y + 16;
      lineasTexto(n.texto, Math.floor(bw / 7)).forEach(ln => { mk('text', { x: p.x, y: yy, class: 'n-et', style: cl === 'resultado' ? 'font-weight:600' : '' }, gr).textContent = ln; yy += lh; });
      if (n.valor != null && n.valor !== '') mk('text', { x: p.x, y: yy + 14, style: `fill:${c};font-family:var(--titular);font-size:22px` }, gr).textContent = typeof n.valor === 'number' ? fmt(n.valor, g.dec ?? 2) + (g.unidad || '') : n.valor;
      marca(gr, ctx, n.texto, n.op, n.valor != null && n.valor !== '' ? ` = ${typeof n.valor === 'number' ? fmt(n.valor, g.dec ?? 2) + (g.unidad || '') : n.valor}` : '', n.hijo, n.texto); });
  }
  // infografía: pocas cifras grandes con su proporción (barra fina contra la mayor)
  function infografia(caja, g, ctx) {
    caja.innerHTML = ''; caja.classList.add('n-graf'); ctx.gl = globo(caja);
    const C = g.cifras || [], mismaU = new Set(C.map(c => c.unidad || g.unidad || '')).size === 1, mx = Math.max(...C.map(c => Math.abs(typeof c.valor === 'number' ? c.valor : 0)), 1);
    const d = document.createElement('div'); d.className = 'n-info';
    C.forEach(c => { const v = typeof c.valor === 'number' ? c.valor : null, el = document.createElement('div');
      if (c.especial) el.className = 'n-esp'; else if (v != null && v < 0) el.className = 'n-neg';
      el.innerHTML = `<b>${v != null ? fmt(v, c.dec ?? g.dec ?? 2) : esc(c.valor)}<small style="font-size:.5em;margin-left:3px">${esc(c.unidad || g.unidad || '')}</small></b><span>${esc(c.texto)}</span>`
        + (v != null && C.length > 1 && mismaU ? `<i><u style="width:${Math.max(2, 100 * Math.abs(v) / mx)}%"></u></i>` : '');
      d.appendChild(el); marca(el, ctx, c.texto, c.op, v != null ? ` = ${fmt(v, c.dec ?? g.dec ?? 2)}${c.unidad || g.unidad || ''}` : '', c.hijo, c.texto); });
    caja.insertBefore(d, caja.firstChild);
  }
  // cintas: de dónde viene y a dónde va un monto (dos columnas unidas por cintas proporcionales)
  function cintas(caja, g, ctx) {
    const col = colores(caja), F = (g.flujos || []).filter(f => f.valor > 0), u = g.unidad || '', d = g.dec ?? 2;
    const izq = [...new Set(F.map(f => f.de))], der = [...new Set(F.map(f => f.a))];
    const sum = (k, n) => F.filter(f => f[k] === n).reduce((a, f) => a + f.valor, 0), tot = F.reduce((a, f) => a + f.valor, 0) || 1;
    const W = 760, H = g.alto || Math.max(260, 40 * Math.max(izq.length, der.length) + 40), T = 14, gap = 10, L = 200, R = 200, bw = 12, { s, gl } = lienzo(caja, W, H); ctx.gl = gl;
    const esc1 = (H - T * 2 - gap * (Math.max(izq.length, der.length) - 1)) / tot;
    const lado = (lst, k) => { let yy = T; const o = {}; lst.forEach(n => { const h = sum(k, n) * esc1; o[n] = { y: yy, h, off: 0 }; yy += h + gap; }); return o; };
    const PI = lado(izq, 'de'), PD = lado(der, 'a'), pal = SERIE(col);
    F.forEach((f, i) => { const a = PI[f.de], b = PD[f.a], h = f.valor * esc1, y1 = a.y + a.off, y2 = b.y + b.off; a.off += h; b.off += h;
      const x1 = L + bw, x2 = W - R - bw, mxp = (x1 + x2) / 2;
      const p = mk('path', { d: `M${x1},${y1}C${mxp},${y1} ${mxp},${y2} ${x2},${y2}L${x2},${y2 + h}C${mxp},${y2 + h} ${mxp},${y1 + h} ${x1},${y1 + h}Z`,
        fill: f.especial ? col.esp : f.negativo ? col.neg : pal[izq.indexOf(f.de) % 3], 'fill-opacity': .45 }, s);
      marca(p, ctx, `${f.de} → ${f.a}`, f.op, ` = ${fmt(f.valor, d)}${u} (${fmt(100 * f.valor / tot, 0)} %)`, f.hijo, `${f.de} → ${f.a}`); });
    izq.forEach(n => { const a = PI[n]; mk('rect', { x: L, y: a.y, width: bw, height: Math.max(1, a.h), fill: col.tinta }, s);
      mk('text', { x: L - 8, y: a.y + a.h / 2 + 4, 'text-anchor': 'end', class: 'n-et' }, s).textContent = `${corta(n, 22)} · ${fmt(sum('de', n), d)}`; });
    der.forEach(n => { const b = PD[n]; mk('rect', { x: W - R - bw, y: b.y, width: bw, height: Math.max(1, b.h), fill: col.tinta }, s);
      mk('text', { x: W - R + 8, y: b.y + b.h / 2 + 4, class: 'n-et' }, s).textContent = `${corta(n, 22)} · ${fmt(sum('a', n), d)}`; });
  }
  function conFuente(g) {               // copia del gráfico con la fuente de cada marca pegada a su op
    const f = (o, k = 'op') => { if (o && o.fuente && o[k] && !String(o[k]).includes(' || Fuente: ')) o[k] = o[k] + ' || Fuente: ' + o.fuente; };
    const c = JSON.parse(JSON.stringify(g));
    (c.pasos || []).forEach(x => f(x)); (c.puntos || []).forEach(x => f(x)); (c.nodos || []).forEach(x => f(x)); (c.cifras || []).forEach(x => f(x)); (c.flujos || []).forEach(x => f(x));
    (c.series || []).forEach(se => { if (se.fuente && se.ops) se.ops = se.ops.map(o => o ? o + ' || Fuente: ' + se.fuente : o); });
    return c;
  }
  const DIBUJO = { barras, cascada, lineas, dispersion, flujograma, infografia, cintas };

  // ------------------------------------------------------------------ figura con drill y migas de pan
  function figura(host, nota, gid) {
    const por = Object.fromEntries((nota.graficos || []).map(g => [g.id, g]));
    const pila = [{ id: gid, rot: null }];
    const porque = document.createElement('p'); porque.className = 'n-porque';
    const fig = document.createElement('figure'); fig.id = 'nota-' + host.dataset.notaK + '-' + gid;
    host.appendChild(porque); host.appendChild(fig);
    function pintar() {
      const cur = pila[pila.length - 1], g = por[cur.id];
      porque.innerHTML = inl(g.porque || '');
      const tieneDrill = JSON.stringify(g).includes('"hijo');
      fig.innerHTML = `<figcaption class="t">${inl(g.titulo)}</figcaption><figcaption class="s">${inl(g.sub || '')}</figcaption>`
        + (pila.length > 1 ? `<nav class="n-migas" aria-label="Migas de pan">${pila.map((p, i) => i < pila.length - 1
          ? `<button type="button" data-paso="${i}">${esc(por[p.id].titulo)}</button> ›` : `<b>${esc(p.rot || por[p.id].titulo)}</b>`).join(' ')}</nav>` : '')
        + `<div class="n-lienzo-n"></div>`
        + (tieneDrill ? `<div class="n-pista">Pasá el mouse para ver la cuenta; las marcas cuyo globo dice «abrir el detalle» se abren con un clic.</div>` : '<div class="n-pista">Pasá el mouse por cada marca para ver la cuenta.</div>')
        + (g.fuente ? `<figcaption class="f">Fuente: ${inl(g.fuente)}</figcaption>` : '');
      fig.querySelectorAll('[data-paso]').forEach(b => b.onclick = () => { pila.length = +b.dataset.paso + 1; pintar(); });
      const ctx = { drill: (h, rot) => { if (!por[h]) return; pila.push({ id: h, rot: rot && rot !== por[h].titulo ? `${por[h].titulo} · ${rot}` : por[h].titulo }); pintar(); fig.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); } };
      try { (DIBUJO[g.tipo] || barras)(fig.querySelector('.n-lienzo-n'), conFuente(g), ctx); }
      catch (e) { fig.querySelector('.n-lienzo-n').innerHTML = `<p class="n-pista">No se pudo dibujar este gráfico (${esc(e.message)}).</p>`; }
    }
    pintar();
  }

  // ------------------------------------------------------------------ la nota completa
  function propuestas(lst, cls, titulo, intro) {
    if (!lst || !lst.length) return '';
    return `<div class="n-recuadro ${cls}"><h3>${titulo}</h3><p style="margin:6px 0 0;font-size:.95em;color:var(--tinta-2)">${intro}</p><ol class="n-props">${lst.map(p => `<li><div>
      <b>${inl(p.accion)}</b>${p.quien || p.cuando ? `<span class="n-resp">${esc([p.quien, p.cuando].filter(Boolean).join(' · '))}</span>` : ''}
      <span class="n-ef">${inl(p.efecto || '')}${p.op ? ` <small>(${esc(p.op)})</small>` : ''}</span></div></li>`).join('')}</ol></div>`;
  }
  function render(host, nota, resto, md) {
    estilos();
    const k = host.dataset.notaK, gs = nota.graficos || [], hijos = new Set();
    gs.forEach(g => JSON.stringify(g).replace(/"hijos?":\s*("([^"]+)"|\[[^\]]*\])/g, (m0, a, b) => { (b ? [b] : (a.match(/"([^"]+)"/g) || []).map(x => x.slice(1, -1))).forEach(h => hijos.add(h)); }));
    const enP = new Set((nota.piezas || []).map(p => p.grafico).filter(Boolean)), raiz = gs.filter(g => !hijos.has(g.id) || enP.has(g.id)).map(g => g.id), puestos = new Set();
    const hoy = new Date().toLocaleDateString('es-AR', { day: 'numeric', month: 'long', year: 'numeric' });
    const art = document.createElement('article'); art.className = 'nota-eco';
    art.innerHTML = `<div class="n-cabezal"><b>CFO digital · DESAB</b><span>${esc(nota.seccion || 'Dirección')} · ${esc(nota.fecha || hoy)}</span></div>
      <header class="n-apertura"><div class="n-seccion">${esc(nota.seccion || 'Dirección')}</div><h1>${inl(nota.titular)}</h1><p class="n-bajada">${inl(nota.bajada)}</p>
      <div class="n-firma"><span>Por el CFO digital, con las cifras de la plataforma · Equipo JPR</span>${document.querySelector('.nota-pagina') ? '' : '<button type="button" class="n-nota-full">Leer a página completa</button>'}</div></header>
      <h2>${inl(nota.razonamiento || 'La pregunta, pieza por pieza')}</h2><div class="n-piezas"></div>
      <h2>${inl(nota.titulo_composicion || 'Cómo se arma la respuesta')}</h2><p class="n-capitular">${inl(nota.composicion)}</p><div class="n-sueltos"></div>
      ${propuestas((nota.propuestas || {}).evitar, 'n-alerta', 'Qué se debería haber hecho', 'Para no tener una posición negativa.')}
      ${propuestas((nota.propuestas || {}).potenciar, 'n-especial', 'Qué se debería haber potenciado', 'Para que la posición fuera aún más positiva.')}
      <div class="n-recuadro"><h3>Conclusiones</h3><ul class="n-concl">${(nota.conclusiones || []).map(c => `<li>${inl(c)}</li>`).join('')}</ul></div>
      ${(nota.busquedas || []).length ? `<div class="n-recuadro"><h3>Dónde se buscó lo que falta</h3><ul class="n-busq">${nota.busquedas.map(b => `<li><b>${inl(b.que || '')}</b> · ${inl(b.donde || '')}${b.resultado ? ' → ' + inl(b.resultado) : ''}</li>`).join('')}</ul></div>` : ''}
      ${(nota.fuentes || []).length ? `<div class="n-fuentes"><b>Fuentes.</b> ${[].concat(nota.fuentes).map(inl).join(' · ')}</div>` : ''}
      ${resto && resto.trim() ? `<div class="n-control">${md ? md(resto.replace(/^\s*---\s*/, '')) : esc(resto)}</div>` : ''}`;
    host.innerHTML = ''; host.appendChild(art);
    const P = art.querySelector('.n-piezas');
    (nota.piezas || []).forEach((p, i) => {
      const d = document.createElement('section'); d.className = 'n-pieza';
      d.innerHTML = `<div class="n-num">${i + 1}</div><div><h4>${inl(p.pregunta)}</h4><dl><dt>Dato</dt><dd class="n-dato">${inl(p.dato)}</dd>
        <dt>Cuenta</dt><dd class="n-cuenta">${inl(p.formula)}</dd><dt>Lectura</dt><dd>${inl(p.lectura)}${p.fuente ? `<span class="n-fte">Fuente: ${inl(p.fuente)}</span>` : ''}</dd></dl></div>`;
      P.appendChild(d);
      if (p.grafico && raiz.includes(p.grafico) && !puestos.has(p.grafico)) { puestos.add(p.grafico); const h = document.createElement('div'); h.dataset.notaK = k; P.appendChild(h); figura(h, nota, p.grafico); }
    });
    const S = art.querySelector('.n-sueltos');
    raiz.filter(id => !puestos.has(id)).forEach(id => { const h = document.createElement('div'); h.dataset.notaK = k; S.appendChild(h); figura(h, nota, id); });
    const b = art.querySelector('.n-nota-full'); if (b) b.onclick = () => pagina(nota, resto, md);
    art.querySelectorAll('a[href^="#/"]').forEach(a => a.addEventListener('click', () => { const x = document.querySelector('.nota-pagina'); if (x) x.remove(); }));
  }
  function pagina(nota, resto, md) {
    const o = document.createElement('div'); o.className = 'nota-pagina';
    o.innerHTML = '<div class="n-cerrar"><button type="button">Cerrar ×</button></div>';
    const h = document.createElement('div'); h.className = 'nota-host'; h.dataset.notaK = 'p' + (++SEQ); o.appendChild(h);
    document.body.appendChild(o); render(h, nota, resto, md);
    const fuera = () => { o.remove(); document.removeEventListener('keydown', tecla); };
    const tecla = e => { if (e.key === 'Escape') fuera(); };
    o.querySelector('.n-cerrar button').onclick = fuera; document.addEventListener('keydown', tecla);
  }

  // ------------------------------------------------------------------ detectar la nota en el texto de una corrida e hidratar
  function extraer(t) {
    t = String(t || '');
    const m = t.match(/```nota\s*\n([\s\S]*?)\n```/);
    if (m) { try { return [JSON.parse(m[1]), (t.slice(0, m.index) + t.slice(m.index + m[0].length)).trim()]; } catch (e) { return null; } }
    const s = t.trim(); if (s[0] === '{' && s.includes('"titular"')) { try { return [JSON.parse(s), '']; } catch (e) { } }
    return null;
  }
  function html(t, md) {
    const x = extraer(t); if (!x) return null;
    estilos();
    const k = 'n' + (++SEQ); REG[k] = { nota: x[0], resto: x[1], md };
    return `<div class="nota-host" data-nota-k="${k}"></div>`;
  }
  function hidratar(raiz) {
    (raiz.querySelectorAll ? raiz.querySelectorAll('.nota-host:not([data-hecha])') : []).forEach(h => {
      const r = REG[h.dataset.notaK]; if (!r) return; h.setAttribute('data-hecha', '1');
      try { render(h, r.nota, r.resto, r.md); } catch (e) { console.error(e); h.innerHTML = `<pre>${esc(JSON.stringify(r.nota, null, 1))}</pre>`; }
    });
  }
  new MutationObserver(ms => { for (const m of ms) for (const n of m.addedNodes) if (n.nodeType === 1) { if (n.matches && n.matches('.nota-host')) hidratar(n.parentNode); else hidratar(n); } })
    .observe(document.documentElement, { childList: true, subtree: true });
  window.NOTA = { html, extraer, render, pagina, hidratar };
})();
