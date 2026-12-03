/* Gráficos editoriales sobre ECharts. Un solo eje, grilla horizontal fina, etiquetas sobrias, tooltips que explican la composición. */
(function () {
  const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  const C = {
    tinta: css('--tinta') || '#121212', gris: css('--gris') || '#6E6E6E', grilla: css('--grilla') || '#E9E9E9', regla: css('--regla') || '#D7D7D7',
    real: css('--real') || '#1D1D1B', ant: css('--ant') || '#A7A9AC', sube: css('--sube') || '#2B8A3E', baja: css('--baja') || '#C8102E',
    s: ['--c1', '--c3', '--c8', '--c4', '--c5', '--c7', '--c1', '--c3'].map(css)   /* sin --c2 (celeste) ni --c6 (dorado): prohibidos */, roja: css('--roja') || '#E3120B'
  };
  const NF = (d, mn) => new Intl.NumberFormat('es-AR', { maximumFractionDigits: d, minimumFractionDigits: mn == null ? d : mn });
  const nf0 = NF(0), nf1 = NF(1), nf2 = NF(2);
  const F = {
    m: v => v == null || !isFinite(v) ? '–' : (Math.abs(v) >= 100 ? nf0 : Math.abs(v) >= 10 ? nf1 : nf2).format(v) + ' M',
    mu: v => v == null || !isFinite(v) ? '–' : 'USD ' + F.m(v),
    k: v => v == null || !isFinite(v) ? '–' : nf0.format(v / 1e3) + ' mil',
    usd: v => v == null || !isFinite(v) ? '–' : (Math.abs(v) >= 1e6 ? nf2.format(v / 1e6) + ' M' : Math.abs(v) >= 1e3 ? nf1.format(v / 1e3) + ' mil' : nf0.format(v)),
    ars: v => v == null || !isFinite(v) ? '–' : '$ ' + (Math.abs(v) >= 1e9 ? nf2.format(v / 1e9) + ' mil M' : Math.abs(v) >= 1e6 ? nf1.format(v / 1e6) + ' M' : nf0.format(v)),
    p: v => v == null || !isFinite(v) ? '–' : nf1.format(v * 100) + ' %',
    p2: v => v == null || !isFinite(v) ? '–' : nf2.format(v * 100) + ' %',
    pp: v => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : '') + nf1.format(v * 100) + ' pp',
    // momentum: variación del EVA sobre las ventas de hace 12 meses (no son puntos porcentuales; revisión del 30/11/2026, punto 4)
    pv: v => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : '') + nf1.format(v * 100) + ' % de ventas',
    d: v => v == null || !isFinite(v) ? '–' : nf0.format(v) + ' días',
    vp: v => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : '') + (Math.abs(v) >= 10 ? nf0 : nf1).format(v * 100) + ' %',
    x: v => v == null || !isFinite(v) ? '–' : nf2.format(v),
    n: v => v == null || !isFinite(v) ? '–' : nf0.format(v),
    signo: v => v == null || !isFinite(v) ? '' : v >= 0 ? 'pos' : 'neg'
  };
  const MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
  F.mes = ym => ym ? MES[+ym.slice(5, 7) - 1] + ' ' + ym.slice(2, 4) : '';
  F.mesL = ym => ym ? ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'][+ym.slice(5, 7) - 1] + ' ' + ym.slice(0, 4) : '';
  F.ej = e => 'EJ' + String(e).slice(2) + ' (' + (e - 1) + '/' + String(e).slice(2) + ')';
  const fmtU = u => ({ e: v => v == null || !isFinite(v) ? '–' : nfc(v), M: F.m, p: F.p, pp: F.pp, d: F.d, x: F.x, usd: F.usd, ars: F.ars, n: F.n }[u] || F.m);
  /* etiquetas sobre los gráficos: cortas y sin unidad repetida (la unidad está en el subtítulo) */
  const nfc = v => (Math.abs(v) >= 100 ? nf0 : Math.abs(v) >= 1 ? nf1 : nf2).format(v);
  const corto = u => ({ e: v => nfc(v), M: v => nfc(v), p: v => nf1.format(v * 100) + '%', pp: v => (v > 0 ? '+' : '') + nf1.format(v * 100), d: v => nf0.format(v),
    x: v => nf2.format(v), usd: v => Math.abs(v) >= 1e6 ? nf1.format(v / 1e6) + ' M' : Math.abs(v) >= 1e3 ? nf0.format(v / 1e3) + ' k' : nf0.format(v),
    ars: v => Math.abs(v) >= 1e9 ? nf1.format(v / 1e9) + ' mM' : nf0.format(v / 1e6) + ' M', n: v => Math.abs(v) >= 1e4 ? nf0.format(v / 1e3) + ' k' : nf0.format(v) }[u] || (v => nfc(v)));
  const chico = () => window.innerWidth < 700;
  const ETQ = { fontSize: 10.5, color: '#3D3D3D', fontFamily: 'Helvetica Neue,Arial,sans-serif' };

  /* ---------- Estándar IBCS de cada gráfico ----------
     Encima de cada lienzo: (1) qué es cada cosa (referencias: real sólido, presupuesto con contorno, año anterior gris, subas verdes,
     bajas rojas) y (2) la línea «Medida · Unidad · Período». Si la página ya trae su propia leyenda, se respeta y sólo se agrega la línea. */
  const UNI = { e: '', M: 'millones de USD', p: '%', pp: 'puntos porcentuales', d: 'días', x: 'índice', usd: 'USD', ars: '$', n: '' };
  const esMes = v => /^\d{4}-\d{2}$/.test(v);
  const MES_TXT = /^(ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic) \d{2}$|^EJ\d{2}/;
  function periodoDe(xs, fmt) {
    if (!xs || !xs.length) return '';
    const a = xs[0], b = xs[xs.length - 1], f = fmt || (v => esMes(v) ? F.mes(v) : v);
    if (!(esMes(String(a)) || MES_TXT.test(String(a)))) return '';
    return xs.length === 1 ? f(a) : f(a) + ' a ' + f(b) + ' (' + xs.length + ' ' + (String(a).startsWith('EJ') ? 'ejercicios' : 'meses') + ')';
  }
  const muestra = it => `<span><i class="${it.k || ''}" style="background:${it.c}"></i>${it.n}</span>`;
  function marco(el, info) {
    if (typeof el === 'string') el = document.querySelector(el);
    if (!el || !el.parentNode) return;
    let box = el.previousElementSibling;
    if (!box || !box.classList.contains('ibcs')) { box = document.createElement('div'); box.className = 'ibcs'; el.parentNode.insertBefore(box, el); }
    const card = el.closest('.graf'), tiene = card && [...card.querySelectorAll('.leyenda')].some(l => !l.closest('.ibcs') && l.textContent.trim());
    const items = (info.items || []).filter(x => x && x.n);
    const meta = [info.medida, info.unidad != null ? (UNI[info.unidad] != null ? UNI[info.unidad] : info.unidad) : '', info.periodo].filter(Boolean);
    box.innerHTML = (!tiene && items.length ? `<div class="leyenda">${items.map(muestra).join('')}</div>` : '') +
      (meta.length ? `<div class="ibcs-meta">${meta.join(' · ')}</div>` : '');
    if (window.CFO && window.CFO.activo) window.CFO.adjuntar(el, box);     // «Analizar con el CFO» en todo gráfico (sólo PC de JPR con el abono)
  }
  const IT = {
    real: { n: 'Real', c: C.real }, ppto: { n: 'Presupuesto', c: '#fff', k: 'cont' }, ant: { n: 'Año anterior', c: C.ant },
    sube: { n: 'Aumento', c: C.sube }, baja: { n: 'Disminución', c: C.baja }, total: { n: 'Total / subtotal', c: C.real }
  };

  /* separa las cifras del final de cada línea cuando quedan a menos de 14 px, empujándolas hacia arriba y hacia abajo */
  function separarFinales(c, idx) {
    try {
      const op = c.getOption(), pts = [];
      idx.forEach(i => { const sr = op.series[i]; if (!sr || !sr.endLabel || !sr.endLabel.show) return; const d = sr.data; let j = d.length - 1; while (j >= 0 && (d[j] == null || (typeof d[j] === 'object' && d[j].value == null))) j--; if (j < 0) return;
        const v = typeof d[j] === 'object' ? d[j].value : d[j]; const p = c.convertToPixel({ seriesIndex: i }, [j, v]); if (p) pts.push({ i, y: p[1] }); });
      pts.sort((a, b) => a.y - b.y);
      for (let k = 1; k < pts.length; k++) if (pts[k].y - pts[k - 1].y < 14) pts[k].y = pts[k - 1].y + 14;
      const upd = op.series.map(() => ({}));
      pts.forEach(p => { const sr = op.series[p.i], d = sr.data; let j = d.length - 1; while (j >= 0 && d[j] == null) j--; const v = typeof d[j] === 'object' ? d[j].value : d[j]; const y0 = c.convertToPixel({ seriesIndex: p.i }, [j, v])[1]; upd[p.i] = { endLabel: { offset: [0, p.y - y0] } }; });
      c.setOption({ series: upd });
    } catch (e) { }
  }

  const vivos = new Map();
  function montar(el) {
    if (typeof el === 'string') el = document.querySelector(el);
    if (!el) return null;
    let c = echarts.getInstanceByDom(el);
    if (c) c.dispose();
    c = echarts.init(el, null, { renderer: 'canvas' });
    vivos.set(el, c);
    return c;
  }
  window.addEventListener('resize', () => vivos.forEach((c, el) => { if (document.body.contains(el)) c.resize(); else vivos.delete(el); }));

  const tipBase = {
    trigger: 'item', confine: true, backgroundColor: '#fff', borderColor: C.tinta, borderWidth: 1, padding: [8, 10],
    textStyle: { color: C.tinta, fontSize: 12, fontFamily: 'Helvetica Neue,Arial,sans-serif' }, extraCssText: 'max-width:360px;white-space:normal;border-radius:0;box-shadow:0 4px 18px rgba(0,0,0,.12)'
  };
  const tTip = (t, filas, nota) => `<div style="font-weight:700;margin-bottom:4px">${t}</div>` +
    (filas || []).map(r => `<div style="display:flex;justify-content:space-between;gap:14px"><span style="color:#555">${r[0]}</span><b style="font-variant-numeric:tabular-nums">${r[1]}</b></div>`).join('') +
    (nota ? `<div style="margin-top:6px;color:#555;font-size:11.5px;line-height:1.35">${nota}</div>` : '');

  function base(o) {
    if (o && o.grid === undefined) delete o.grid;
    return Object.assign({
      animationDuration: 350, textStyle: { fontFamily: 'Helvetica Neue,Arial,sans-serif', color: C.tinta },
      grid: { left: 8, right: 62, top: 22, bottom: 26, containLabel: true }, tooltip: tipBase
    }, o);
  }
  const ejeY = (u, extra) => Object.assign({
    type: 'value', position: 'right', axisLine: { show: false }, axisTick: { show: false },
    splitLine: { lineStyle: { color: C.grilla } }, axisLabel: { color: C.gris, fontSize: 11, hideOverlap: true, formatter: v => fmtU(u)(v) }, splitNumber: 4
  }, extra || {});
  const ejeX = (cats, extra) => Object.assign({
    type: 'category', data: cats, axisLine: { lineStyle: { color: C.tinta } }, axisTick: { show: false },
    axisLabel: { color: C.tinta2 || '#3D3D3D', fontSize: 11, hideOverlap: true }
  }, extra || {});

  /* Horizonte global del Tablero (G.hor lo pone app.js: «Mes» y «Ver»). Toda serie con eje de meses aaaa-mm se recorta sola a
     [desde, mes elegido] y rotula su período con el texto del horizonte. No se toca: una proyección (algún mes posterior al último real),
     un gráfico con { sinHor: true } o uno que ya está dentro del horizonte. Devuelve los índices que quedan o null. */
  function recorteHor(xs, o) {
    const H = window.G && window.G.hor;
    if (!H || !H.activo || o.sinHor || !Array.isArray(xs) || xs.length < 2) return null;
    // cada valor del eje → [primer mes, último mes]: aaaa-mm, aaaa-mm-dd (diario) o EJaa / EJaaaa (julio a junio)
    const rango = v => { v = String(v); let m;
      if ((m = v.match(/^(\d{4}-\d{2})(-\d{2})?$/))) return [m[1], m[1]];
      if ((m = v.match(/^EJ ?(\d{2}|\d{4})$/))) { const e = m[1].length === 2 ? 2000 + +m[1] : +m[1]; return [`${e - 1}-07`, `${e}-06`]; }
      return null; };
    const rr = xs.map(rango);
    if (rr.some(r => !r)) return null;
    const ult = H.ultimo && H.ultimo();
    // proyección (empieza después del mes en curso): el horizonte no aplica
    const sig = ult ? (+ult.slice(5) === 12 ? `${+ult.slice(0, 4) + 1}-01` : `${ult.slice(0, 4)}-${String(+ult.slice(5) + 1).padStart(2, '0')}`) : null;
    if (sig && rr.some(r => r[0] > sig)) return null;
    const d = H.desde(), h = H.hasta() === ult && sig ? sig : H.hasta();     // con el último mes elegido, entra también el mes en curso
    const idx = rr.map((r, i) => i).filter(i => rr[i][1] >= d && rr[i][0] <= h);
    if (!idx.length || idx.length === xs.length) return null;
    return { idx, txt: H.txt() };
  }
  const tomar = (a, idx) => Array.isArray(a) ? idx.map(i => a[i]) : a;
  /* drill por categorías: { drill: (...args del clic) => ({ titulo, nivel }) } abre el panel lateral (G.abrirDrill lo pone app.js) */
  const conDrill = o => (o && o.drill && !o.alClic) ? Object.assign({}, o, { alClic: (...a) => { const r = o.drill(...a); if (r && window.G.abrirDrill) window.G.abrirDrill(r.titulo, r.nivel); } }) : o;

  /* cascada: pasos [{n, v, total, tip, color}] — totales en tinta; subas verdes, bajas rojas (IBCS). Rectángulos de inicio a fin (cruza el cero sin error). */
  function cascada(el, pasos, o = {}) {
    o = conDrill(o);
    const c = montar(el); if (!c) return;
    const u = o.unidad || 'M', f = fmtU(u);
    const anchoEt = Math.max(36, (c.getWidth() - 90) / pasos.length - 4);
    const conCosto = pasos.some(p => p.costo || p.peso);
    const rot = conCosto ? 0 : o.rot != null ? (anchoEt < 70 ? o.rot : 0) : (anchoEt < 46 ? 35 : 0);
    let acc = 0;
    const datos = pasos.map((p, i) => {
      let a, b;
      if (p.total) { a = 0; b = p.v; acc = p.v; } else { a = acc; b = acc + p.v; acc = b; }
      const col = p.color || (p.total ? C.real : p.v >= 0 ? C.sube : C.baja);
      return { value: [i, Math.min(a, b), Math.max(a, b), p.v, b], p, col };
    });
    const conectores = datos.slice(0, -1).map((d, i) => [i, d.value[4]]);
    c.setOption(base({
      grid: { left: rot ? 26 : 8, right: 54, top: [].concat(o.llave || []).filter(Boolean).length ? 74 : 26, bottom: conCosto ? 76 : rot ? 72 : 30, containLabel: true },
      xAxis: ejeX(pasos.map(p => p.n), { axisLabel: conCosto ? {
          interval: 0, rotate: 0, fontSize: 10.5, color: '#3D3D3D', lineHeight: 13,
          formatter: (n, i) => { const p = pasos[i] || {}, max = Math.max(8, Math.floor(anchoEt / 6.2)), ls = [];
            String(n).split(' ').forEach(w => { const u = ls.length - 1; if (u >= 0 && (ls[u] + ' ' + w).length <= max) ls[u] += ' ' + w; else ls.push(w); });
            return ls.map(l => `{n|${l}}`).join('\n') + (p.costo ? `\n{c|${p.costo}}` : '') + (p.peso ? `\n{p|${p.peso}}` : ''); },
          rich: { n: { fontSize: 10.5, color: '#3D3D3D', lineHeight: 12, align: 'center' },
                  c: { fontSize: 11, fontWeight: 600, color: '#006BA2', lineHeight: 16, align: 'center' },
                  p: { fontSize: 10, color: '#6E6E6E', lineHeight: 13, align: 'center' } } }
        : { interval: 0, rotate: rot, fontSize: 10.5, color: '#3D3D3D', width: rot ? 110 : anchoEt, overflow: 'break', lineHeight: 12 } }),
      yAxis: ejeY(u, { scale: false }),
      tooltip: Object.assign({}, tipBase, { formatter: x => { const p = x.data && x.data.p; if (!p) return ''; return p.tip || tTip(p.n, [[p.total ? 'Total' : 'Aporte', (p.v > 0 && !p.total ? '+' : '') + f(p.v)]], o.nota); } }),
      series: [{
        type: 'custom', data: datos, encode: { x: 0, y: [1, 2] }, z: 3,
        renderItem: (params, api) => {
          const i = api.value(0), lo = api.value(1), hi = api.value(2), v = api.value(3);
          const p0 = api.coord([i, lo]), p1 = api.coord([i, hi]), w = api.size([1, 0])[0] * 0.62;
          const d = datos[params.dataIndex], h = Math.max(Math.abs(p0[1] - p1[1]), 1);
          const maxAbs = Math.max(...datos.map(z => Math.abs(z.value[3]))) || 1;
          let txt = Math.abs(v) < maxAbs * 0.012 && !d.p.total ? '' : (d.p.total || v < 0 || u === 'pp' ? '' : '+') + corto(u)(v);
          if (txt.length * 6.2 > w + 14) txt = '';         // no se achica: si no entra, la cifra queda en el tooltip
          return { type: 'group', children: [
            { type: 'rect', shape: { x: p1[0] - w / 2, y: p1[1], width: w, height: h }, style: { fill: d.col } },
            { type: 'text', style: { x: p1[0], y: (v >= 0 ? p1[1] - 4 : p0[1] + 13), text: txt, fill: d.p.total ? '#121212' : '#3D3D3D', font: (d.p.total ? '600 ' : '') + '10.5px Helvetica Neue,Arial', textAlign: 'center', textVerticalAlign: 'bottom' } }
          ].concat(d.p.sub ? [{ type: 'text', style: { x: p1[0], y: (v >= 0 ? p1[1] - (txt ? 17 : 4) : p0[1] + (txt ? 26 : 13)), text: d.p.sub, fill: '#1F4E79', font: 'italic 600 10px Helvetica Neue,Arial', textAlign: 'center', textVerticalAlign: 'bottom' } }] : [])
 };
        }
      }, {
        type: 'custom', silent: true, data: conectores, z: 2,
        renderItem: (params, api) => {
          const i = api.value(0), y = api.value(1), a = api.coord([i, y]), b = api.coord([i + 1, y]), w = api.size([1, 0])[0] * 0.62;
          return { type: 'line', shape: { x1: a[0] + w / 2, y1: a[1], x2: b[0] - w / 2, y2: b[1] }, style: { stroke: '#9A9A9A', lineWidth: 1, lineDash: [2, 2] } };
        }
      }, { type: 'line', data: [], markLine: { silent: true, symbol: 'none', lineStyle: { color: C.tinta, width: 1 }, label: { show: false }, data: [{ yAxis: 0 }] } }]
    }));
    // clic en toda la columna (barra, rótulo o el aire de arriba): también abre los escalones de alto cero (p. ej. fuentes a tasa 0)
    if (o.alClic) c.getZr().on('click', ev => {
      const k = c.convertFromPixel({ gridIndex: 0 }, [ev.offsetX, ev.offsetY]); const i = k ? Math.round(k[0]) : -1;
      if (i >= 0 && i < pasos.length) o.alClic(pasos[i], i);
    });
    /* llaves punteadas sobre tramos de escalones, con su rótulo (p. ej. «todo esto es el WACC»). o.llave: {desde, hasta, texto, sub} o una lista */
    const llaves = [].concat(o.llave || []).filter(Boolean);
    if (llaves.length) {
      let firma = '';
      const dibujar = () => {
        const cx = k => c.convertToPixel({ xAxisIndex: 0 }, k), cy = v => c.convertToPixel({ yAxisIndex: 0 }, v);
        const paso = Math.abs(cx(1) - cx(0)) || 40, w = paso * 0.62, gr = [];
        llaves.forEach((L, n) => {
          const x0 = cx(L.desde) - w / 2, x1 = cx(L.hasta) + w / 2, xm = (x0 + x1) / 2;
          const tope = Math.min(...datos.slice(L.desde, L.hasta + 1).map(d => cy(d.value[2])));
          const y = Math.max(36, tope - 24);
          gr.push({ id: 'llave' + n, type: 'polyline', silent: true, shape: { points: [[x0, y + 7], [x0, y], [xm - 7, y], [xm, y - 7], [xm + 7, y], [x1, y], [x1, y + 7]] }, style: { stroke: L.color || C.tinta, lineWidth: 1.3, lineDash: [3, 3], fill: null } },
            (y - 26 < cy(0) + 2 && cy(0) < y)
              ? { id: 'llave-t' + n, type: 'text', silent: true, x: xm, y: y + 20, style: { text: L.texto + (L.sub ? '  ·  ' + L.sub : ''), fill: L.color || C.tinta, font: '600 12px Helvetica Neue,Arial', textAlign: 'center', textVerticalAlign: 'bottom', backgroundColor: '#fff', padding: [0, 4] } }
              : { id: 'llave-t' + n, type: 'text', silent: true, x: xm, y: y - 10, style: { text: L.texto, fill: L.color || C.tinta, font: '600 12px Helvetica Neue,Arial', textAlign: 'center', textVerticalAlign: 'bottom' } });
          if (L.sub && !(y - 26 < cy(0) + 2 && cy(0) < y)) gr.push({ id: 'llave-s' + n, type: 'text', silent: true, x: xm, y: y - 25, style: { text: L.sub, fill: C.gris, font: '11px Helvetica Neue,Arial', textAlign: 'center', textVerticalAlign: 'bottom' } });
        });
        const f2 = gr.map(g => g.shape ? g.shape.points.flat().map(Math.round).join(',') : '').join('|');
        if (f2 === firma) return; firma = f2;
        c.setOption({ graphic: gr });
      };
      c.on('finished', dibujar);
      dibujar();
    }
    const hay = k => pasos.some(p => k === 't' ? p.total : !p.total && (k === '+' ? p.v >= 0 : p.v < 0));
    const propios = pasos.some(p => !p.total && p.color);          // colores propios: la referencia es cada escalón
    marco(c.getDom(), { items: propios ? pasos.map(p => ({ n: p.n, c: p.color || (p.total ? C.real : p.v >= 0 ? C.sube : C.baja) })) : [hay('t') && IT.total, hay('+') && IT.sube, hay('-') && IT.baja], medida: o.medida || (pasos.length ? pasos[0].n + ' → ' + pasos[pasos.length - 1].n : ''), unidad: u, periodo: o.periodo });
    return c;
  }

  /* barras: series [{n, d, tipo:'real'|'ant'|'ppto'|undefined, color, apilado, tips[]}] */
  function barras(el, s, o = {}) {
    o = conDrill(o);
    const rh = !o.horizontal && recorteHor(s.cats, o);
    if (rh) {
      const ix = rh.idx, a0 = o.alClic;
      s = Object.assign({}, s, { cats: tomar(s.cats, ix), series: s.series.map(x => Object.assign({}, x, { d: tomar(x.d, ix), tips: x.tips && tomar(x.tips, ix), colores: x.colores && tomar(x.colores, ix) })) });
      o = Object.assign({}, o, { lineas: o.lineas && o.lineas.map(l => Object.assign({}, l, { d: tomar(l.d, ix) })), alClic: a0 && ((j, ...r) => a0(ix[j], ...r)), periodo: o.periodo != null ? o.periodo : rh.txt });
    }
    const c = montar(el); if (!c) return;
    const u = o.unidad || 'M', f = fmtU(u), cu = o.corto || corto(u);
    const nCat = (s.cats || []).length, nSer = s.series.filter(x => !x.apilado).length || 1;
    const etq = o.etiquetas != null ? o.etiquetas : (nCat * nSer <= (chico() ? 14 : 30));
    const ultima = !etq && o.etiquetas == null && !o.horizontal;     // muchas barras: se rotula sólo la última
    const tot = s.series.filter(x => x.apilado).reduce((a, x) => Math.max(a, ...x.d.map(v => Math.abs(v || 0))), 0);
    const umbralIn = tot * 0.18;
    const ser = s.series.map((x, i) => {
      const col = x.color || (x.tipo === 'real' ? C.real : x.tipo === 'ant' ? C.ant : x.tipo === 'ppto' ? '#fff' : C.s[i % 8]);
      return {
        type: 'bar', name: x.n, stack: x.apilado ? (x.pila || 'a') : undefined, barMaxWidth: o.ancho || 28, barGap: x.tipo === 'ppto' ? '-70%' : '15%',
        z: x.tipo === 'ppto' ? 1 : 2,
        itemStyle: x.tipo === 'ppto' ? { color: '#fff', borderColor: C.real, borderWidth: 1.4 } : { color: col },
        data: x.d.map((v, j) => ({ value: v, itemStyle: x.colores ? { color: x.colores[j] } : undefined, tip: x.tips ? x.tips[j] : null,
          label: x.apilado ? undefined : { position: o.horizontal ? (v < 0 ? 'left' : 'right') : (v < 0 ? 'bottom' : 'top') } })),
        label: etq ? (x.apilado ? { show: true, position: 'inside', fontSize: 10.5, color: '#fff', formatter: p => Math.abs(p.value) >= umbralIn ? cu(p.value) : '' }
          : Object.assign({ show: true, distance: 3, formatter: p => p.value == null ? '' : cu(p.value) }, ETQ, x.tipo === 'ppto' || x.tipo === 'ant' ? { color: '#8C8C8C' } : {}, !o.horizontal && nSer >= 3 ? { rotate: 90, align: 'left', verticalAlign: 'middle' } : {}))
          : ultima && !x.apilado ? Object.assign({ show: true, distance: 3, formatter: p => p.dataIndex === nCat - 1 && p.value != null ? cu(p.value) : '' }, ETQ, { fontWeight: 600 }) : { show: false },
        labelLayout: { hideOverlap: true }
      };
    });
    if (o.lineas) o.lineas.forEach((l, i) => ser.push({ type: 'line', name: l.n, data: l.d, symbol: 'circle', symbolSize: 4, lineStyle: { width: 2, color: l.color || C.tinta, type: l.punteada ? 'dashed' : 'solid' }, itemStyle: { color: l.color || C.tinta }, z: 5,
      endLabel: { show: true, formatter: p => p.value == null ? '' : cu(p.value), color: l.color || C.tinta, fontSize: 10.5, fontWeight: 600 }, labelLayout: { moveOverlap: 'shiftY' } }));
    c.setOption(base({
      grid: { left: 8, right: o.horizontal ? 46 : 58, top: !o.horizontal && nSer >= 3 && etq ? 40 : 22, bottom: o.rot ? 64 : 26, containLabel: true },
      xAxis: o.horizontal ? ejeY(u, { position: 'bottom', splitLine: { lineStyle: { color: C.grilla } } }) : ejeX(s.cats, o.rot ? { axisLabel: { rotate: o.rot, fontSize: 11, interval: 0 } } : {}),
      yAxis: o.horizontal ? ejeX(s.cats, { inverse: true, axisLabel: { fontSize: 11, width: o.etiq || 140, overflow: 'truncate' } }) : ejeY(u),
      tooltip: Object.assign({}, tipBase, { formatter: x => x.data && x.data.tip ? x.data.tip : tTip((s.cats || [])[x.dataIndex] || '', [[x.seriesName, f(x.value)]], o.nota) }),
      series: ser
    }));
    if (o.alClic) c.on('click', x => o.alClic(x.dataIndex, x.seriesIndex, x));
    const itB = s.series.map((x, i) => x.tipo === 'ppto' ? Object.assign({}, IT.ppto, { n: x.n }) : x.tipo === 'ant' ? Object.assign({}, IT.ant, { n: x.n })
      : { n: x.n, c: x.colores ? (x.colores.find(z => z && z !== '#fff') || C.real) : (x.color || (x.tipo === 'real' ? C.real : C.s[i % 8])) });
    const multi = s.series.some(x => x.colores && x.colores.includes(C.sube) && x.colores.includes(C.baja));
    marco(c.getDom(), { items: (s.series.length > 1 || o.lineas ? itB : []).concat((o.lineas || []).map(l => ({ n: l.n, c: l.color || C.tinta, k: 'lin' }))).concat(multi ? [IT.sube, IT.baja] : []),
      medida: o.medida || (s.series.length === 1 && !o.lineas ? s.series[0].n : ''), unidad: u, periodo: o.periodo != null ? o.periodo : (o.horizontal ? '' : periodoDe(s.cats)) });
    return c;
  }

  /* líneas: series [{n, d, color, punteada, area, ancho}] · marcas: [{x, n}] */
  function lineas(el, s, o = {}) {
    o = conDrill(o);
    const rh = recorteHor(s.x, o);
    if (rh) {
      const ix = rh.idx, a0 = o.alClic, t0 = o.tip;
      s = Object.assign({}, s, { x: tomar(s.x, ix), series: s.series.map(x => Object.assign({}, x, { d: tomar(x.d, ix) })) });
      o = Object.assign({}, o, { alClic: a0 && (j => a0(ix[j])), tip: t0 && (j => t0(ix[j])), periodo: o.periodo != null ? o.periodo : rh.txt, marcas: o.marcas && o.marcas.filter(m => s.x.includes(m.x)) });
    }
    const c = montar(el); if (!c) return;
    const u = o.unidad || 'M', f = fmtU(u), cl = o.corto || corto(u);
    const pocos = s.x.length <= (chico() ? 8 : 14);
    const conNombre = !pocos && o.etiquetas !== false && s.series.length > 1;      // varias líneas: cada una dice qué es al final
    const largo = conNombre ? Math.max(...s.series.filter(x => !x.soloArea).map(x => (x.n || '').length)) + 7 : 0;
    const ser = s.series.map((x, i) => ({
      type: 'line', name: x.n, data: o.min != null ? x.d.map(v => v == null ? null : Math.max(o.min, Math.min(o.max, v))) : x.d, smooth: false, showSymbol: false, connectNulls: false, symbol: 'circle', symbolSize: 5,
      lineStyle: { width: x.ancho || 2.2, color: x.color || C.s[i % 8], type: x.punteada ? 'dashed' : 'solid', opacity: x.soloArea ? 0 : 1 }, itemStyle: { color: x.color || C.s[i % 8] },
      areaStyle: x.area || x.soloArea ? { color: x.color || C.s[i % 8], opacity: x.soloArea ? .22 : .12, origin: 0 } : undefined, silent: !!x.soloArea, z: x.z || 3, step: x.step || false,
      showSymbol: pocos && !x.soloArea, label: pocos && o.etiquetas !== false && !x.soloArea && !x.sinEtiqueta ? Object.assign({ show: true, position: 'top', distance: 4, formatter: p => p.value == null ? '' : cl(p.value) }, ETQ, { color: x.color || C.s[i % 8] }) : { show: false },
      endLabel: !pocos && o.etiquetas !== false && !x.soloArea && !x.sinEtiqueta ? { show: true, formatter: p => p.value == null ? '' : (conNombre ? x.n + ' ' : '') + cl(p.value), color: x.color || C.s[i % 8], fontSize: 10.5, fontWeight: 600, distance: 4 } : { show: false },
      labelLayout: pocos ? { hideOverlap: true } : { moveOverlap: 'shiftY' }
    }));
    if (o.cero) ser.push({ type: 'line', data: [], markLine: { silent: true, symbol: 'none', lineStyle: { color: C.tinta, width: 1 }, label: { show: false }, data: [{ yAxis: 0 }] } });
    // marcas verticales: si dos etiquetas se pisan, la segunda sube un renglón (nunca se superponen letras)
    let renglones = 0;
    if (o.marcas && o.marcas.length) {
      const ancho = Math.max(200, (c.getWidth() || 800) - (conNombre ? Math.min(220, 14 + largo * 6.2) : 62) - 60), n = Math.max(1, s.x.length - 1);
      const ms = o.marcas.map(m => { const i = s.x.indexOf(m.x); return Object.assign({}, m, { px: (i < 0 ? 0 : i) / n * ancho }); })
        .filter((m, k, a) => a.findIndex(z => z.x === m.x && z.n === m.n) === k).sort((a, b) => a.px - b.px);
      const fin = [];                                   // fin[r] = borde derecho de la última etiqueta del renglón r
      ms.forEach(m => {
        const w = (m.n || '').length * 5.6 + 8, ini = m.px - w / 2;
        let r = 0; while (fin[r] != null && fin[r] > ini) r++;
        fin[r] = m.px + w / 2; m.r = r;
      });
      renglones = fin.length;
      ser.push({ type: 'line', data: [], markLine: { silent: true, symbol: 'none', lineStyle: { color: C.gris, type: 'dotted' },
        label: { color: C.gris, fontSize: 10, formatter: p => p.name },
        data: ms.map(m => ({ xAxis: m.x, name: m.n, label: { offset: [0, -13 * m.r] } })) } });
    }
    if (o.umbral != null) ser.push({ type: 'line', data: [], markLine: { silent: true, symbol: 'none', lineStyle: { color: C.roja, type: 'dashed', width: 1 }, label: { color: C.roja, fontSize: 10, formatter: o.umbralTxt || '' }, data: [{ yAxis: o.umbral }] } });
    /* o.bandas: [{desde, hasta, color, texto}] zonas sombreadas del eje X (p. ej. meses de estacionalidad que sube o baja) */
    if (o.bandas && o.bandas.length) {
      const bx = o.bandas.filter(b => s.x.includes(b.desde) && s.x.includes(b.hasta));
      if (bx.length) ser.push({ type: 'line', data: [], silent: true, markArea: { silent: true, label: { show: false },
        data: bx.map(b => [{ xAxis: b.desde, itemStyle: { color: b.color, opacity: 1 } }, { xAxis: b.hasta }]) } });
    }
    c.setOption(base({
      grid: conNombre || renglones > 1 ? { left: 8, right: conNombre ? Math.min(220, 14 + largo * 6.2) : 62, top: 22 + 13 * Math.max(0, renglones - 1), bottom: 26, containLabel: true } : undefined,
      xAxis: ejeX(s.x.map(o.xFmt || (v => v)), { boundaryGap: false }),
      yAxis: ejeY(u, Object.assign(conNombre ? { position: 'left' } : {}, o.min != null ? { min: o.min, max: o.max } : o.escala ? { scale: true } : {})),
      ...(o.min != null ? {} : {}),
      tooltip: Object.assign({}, tipBase, { trigger: 'axis', axisPointer: { type: 'line', lineStyle: { color: C.gris } }, formatter: ps => {
        const i = ps[0].dataIndex; if (o.tip) return o.tip(i);
        return tTip((o.xFmt || (v => v))(s.x[i]), ps.filter(p => p.seriesName && p.value != null && !(s.series[p.seriesIndex] || {}).soloArea).map(p => [p.seriesName, f(p.value)]), o.nota);
      } }),
      series: ser
    }));
    if (o.alClic) c.getZr().on('click', ev => { const p = c.convertFromPixel({ seriesIndex: 0 }, [ev.offsetX, ev.offsetY]); if (p) { const i = Math.round(p[0]); if (i >= 0 && i < s.x.length) o.alClic(i); } });
    if (!pocos) separarFinales(c, s.series.map((_, i) => i));
    marco(c.getDom(), { items: s.series.map((x, i) => ({ n: x.n, c: x.color || C.s[i % 8], k: x.soloArea ? 'area' : x.punteada ? 'lin dash' : 'lin' })).concat(o.umbral != null && o.umbralTxt ? [{ n: o.umbralTxt, c: C.roja, k: 'lin' }] : []),
      medida: o.medida || (s.series.length === 1 ? s.series[0].n : ''), unidad: u, periodo: o.periodo != null ? o.periodo : periodoDe(s.x, o.xFmt) });
    return c;
  }

  /* cinta: área entre dos curvas (a y b); verde cuando a ≥ b (crea valor), roja cuando a < b */
  function cinta(el, s, o = {}) {
    o = conDrill(o);
    const rh = !(o.extra && o.extra.length) && recorteHor(s.x, o);
    if (rh) {
      const ix = rh.idx, a0 = o.alClic, t0 = o.tip;
      s = Object.assign({}, s, { x: tomar(s.x, ix), a: Object.assign({}, s.a, { d: tomar(s.a.d, ix) }), b: Object.assign({}, s.b, { d: tomar(s.b.d, ix) }) });
      o = Object.assign({}, o, { alClic: a0 && (j => a0(ix[j])), tip: t0 && (j => t0(ix[j])), periodo: o.periodo != null ? o.periodo : rh.txt });
    }
    const c = montar(el); if (!c) return;
    const u = o.unidad || 'p', f = fmtU(u);
    const a = s.a.d, b = s.b.d;
    const lo = a.map((v, i) => v == null || b[i] == null ? null : Math.min(v, b[i]));
    const sube = a.map((v, i) => v == null || b[i] == null ? null : Math.max(v - b[i], 0));
    const baja = a.map((v, i) => v == null || b[i] == null ? null : Math.max(b[i] - v, 0));
    c.setOption(base({
      xAxis: ejeX(s.x.map(o.xFmt || (v => v)), { boundaryGap: false }), yAxis: ejeY(u, { position: 'left' }), grid: { left: 8, right: 150, top: 22, bottom: 26, containLabel: true },
      tooltip: Object.assign({}, tipBase, { trigger: 'axis', formatter: ps => {
        const i = ps[0].dataIndex; if (o.tip) return o.tip(i);
        return tTip((o.xFmt || (v => v))(s.x[i]), [[s.a.n, f(a[i])], [s.b.n, f(b[i])], ['Diferencia', F.pp(a[i] - b[i])]]);
      } }),
      series: [
        { type: 'line', data: lo, stack: 'cin', lineStyle: { opacity: 0 }, symbol: 'none', silent: true },
        { type: 'line', data: sube, stack: 'cin', lineStyle: { opacity: 0 }, symbol: 'none', areaStyle: { color: C.sube, opacity: .28 }, silent: true },
        { type: 'line', data: baja, stack: 'cin', lineStyle: { opacity: 0 }, symbol: 'none', areaStyle: { color: C.baja, opacity: .22 }, silent: true },
        { type: 'line', name: s.a.n, data: a, symbol: 'none', lineStyle: { width: 2.4, color: s.a.color || C.real }, endLabel: { show: true, formatter: p => p.value == null ? '' : s.a.n + ' ' + corto(u)(p.value), color: s.a.color || C.real, fontSize: 10.5, fontWeight: 600 }, labelLayout: { moveOverlap: 'shiftY' } },
        { type: 'line', name: s.b.n, data: b, symbol: 'none', lineStyle: { width: 1.8, color: s.b.color || C.roja, type: 'dashed' }, endLabel: { show: true, formatter: p => p.value == null ? '' : s.b.n + ' ' + corto(u)(p.value), color: s.b.color || C.roja, fontSize: 10.5, fontWeight: 600 }, labelLayout: { moveOverlap: 'shiftY' } }
      ].concat(o.extra || [])
    }));
    if (o.alClic) c.getZr().on('click', ev => { const p = c.convertFromPixel({ seriesIndex: 3 }, [ev.offsetX, ev.offsetY]); if (p) { const i = Math.round(p[0]); if (i >= 0 && i < s.x.length) o.alClic(i); } });
    separarFinales(c, [3, 4].concat((o.extra || []).map((_, k) => 5 + k)));
    marco(c.getDom(), { items: [{ n: s.a.n, c: s.a.color || C.real, k: 'lin' }].concat((o.extra || []).filter(x => x.name).map(x => ({ n: x.name, c: (x.lineStyle || {}).color || C.gris, k: 'lin' })))
      .concat([{ n: s.b.n, c: s.b.color || C.roja, k: 'lin' }, { n: s.a.n + ' sobre ' + s.b.n, c: C.sube }, { n: s.a.n + ' debajo de ' + s.b.n, c: C.baja }]),
      medida: o.medida || (s.a.n + ' contra ' + s.b.n), unidad: u, periodo: o.periodo != null ? o.periodo : periodoDe(s.x, o.xFmt) });
    return c;
  }

  /* dispersión: puntos [{x, y, n, r, color, op, tip}]
     o.cuadrantes {x0, y0, textos[4] = [arriba-izq, arriba-der, abajo-izq, abajo-der]}: fondos suaves y nombre en cada esquina
     o.trayectoria: número de últimos puntos unidos con flechas (el recorrido reciente); o.rotular: cuántos últimos puntos llevan nombre */
  function dispersion(el, s, o = {}) {
    const c = montar(el); if (!c) return;
    const fx = fmtU(o.ux || 'p'), fy = fmtU(o.uy || 'p');
    const P = s.puntos, xs = P.map(p => p.x), ys = P.map(p => p.y);
    const q = o.cuadrantes;
    const ext = (v, z) => { let lo = Math.min(...v, z != null ? z : Infinity), hi = Math.max(...v, z != null ? z : -Infinity); const m = (hi - lo) * 0.14 || 0.01; return [lo - m, hi + m]; };
    const [x0, x1] = ext(xs, q && q.x0), [y0, y1] = ext(ys, q && q.y0);
    const nRot = o.rotular != null ? o.rotular : P.length;
    const ser = [{
      type: 'scatter', z: 4,
      data: P.map((p, i) => ({ value: [p.x, p.y], p, symbolSize: p.r || 10, itemStyle: { color: p.color || C.s[0], opacity: p.op || .9, borderColor: '#fff', borderWidth: 1.5 },
        label: { show: !!o.etiquetas && i >= P.length - nRot, position: 'right', distance: 6, fontSize: 11, fontWeight: i === P.length - 1 ? 700 : 500, color: i === P.length - 1 ? (p.color || C.tinta) : C.tinta, formatter: x => x.data.p.n } })),
      labelLayout: { hideOverlap: true, moveOverlap: 'shiftY' }
    }];
    if (q) {
      const cols = q.colores || ['rgba(120,120,120,.06)', 'rgba(43,138,62,.10)', 'rgba(200,16,46,.08)', 'rgba(120,120,120,.06)'];
      const pos = ['insideTopLeft', 'insideTopRight', 'insideBottomLeft', 'insideBottomRight'];
      const caja = [[[x0, q.y0], [q.x0, y1]], [[q.x0, q.y0], [x1, y1]], [[x0, y0], [q.x0, q.y0]], [[q.x0, y0], [x1, q.y0]]];
      ser.push({ type: 'scatter', data: [], silent: true, z: 1,
        markArea: { silent: true, data: caja.map((b, i) => [{ coord: b[0], name: (q.textos || [])[i] || '', itemStyle: { color: cols[i] }, label: { show: true, position: pos[i], distance: 8, color: C.gris, fontSize: 11.5, fontStyle: 'italic', fontFamily: 'Georgia,serif' } }, { coord: b[1] }]) },
        markLine: { silent: true, symbol: 'none', lineStyle: { color: C.tinta, width: 1 }, label: { show: false }, data: [{ xAxis: q.x0 }, { yAxis: q.y0 }] } });
    }
    if (o.trayectoria) {                         // sólo el recorrido reciente, con flechas
      const k = typeof o.trayectoria === 'number' ? o.trayectoria : P.length, ult = P.slice(-k - 1);
      ser.push({ type: 'lines', coordinateSystem: 'cartesian2d', silent: true, z: 3, symbol: ['none', 'arrow'], symbolSize: 7,
        lineStyle: { color: C.tinta, width: 1.2, type: 'dashed', opacity: .7 },
        data: ult.slice(1).map((p, i) => ({ coords: [[ult[i].x, ult[i].y], [p.x, p.y]] })) });
    }
    if (o.diagonal) { const lo = o.diagonal[0], hi = o.diagonal[1]; ser.push({ type: 'line', data: [[lo, lo], [hi, hi]], symbol: 'none', lineStyle: { color: C.roja, type: 'dashed', width: 1 }, silent: true }); }
    c.setOption(base({
      grid: { left: 8, right: 54, top: 18, bottom: 34, containLabel: true },
      xAxis: { type: 'value', min: x0, max: x1, name: o.xt || '', nameLocation: 'middle', nameGap: 24, nameTextStyle: { color: C.gris, fontSize: 11 }, axisLine: { show: false }, splitLine: { show: false }, axisLabel: { color: C.gris, fontSize: 11, formatter: fx, hideOverlap: true, showMinLabel: false, showMaxLabel: false } },
      yAxis: ejeY(o.uy || 'p', { min: y0, max: y1, name: o.yt || '', nameTextStyle: { color: C.gris, fontSize: 11 }, axisLabel: { color: C.gris, fontSize: 11, formatter: fy, hideOverlap: true, showMinLabel: false, showMaxLabel: false } }),
      tooltip: Object.assign({}, tipBase, { formatter: x => x.data && x.data.p ? (x.data.p.tip || tTip(x.data.p.n, [[o.xt || 'x', fx(x.data.p.x)], [o.yt || 'y', fy(x.data.p.y)]])) : '' }),
      series: ser
    }));
    if (o.alClic) c.on('click', x => x.data && x.data.p && o.alClic(x.data.p));
    marco(c.getDom(), { items: o.leyenda || [], medida: o.medida || [o.xt, o.yt].filter(Boolean).join(' contra '), unidad: o.unidad, periodo: o.periodo });
    return c;
  }

  function radar(el, s, o = {}) {
    const c = montar(el); if (!c) return;
    c.setOption(base({
      tooltip: Object.assign({}, tipBase, { formatter: x => tTip(x.name, s.ejes.map((e, i) => [e, nf2.format(x.value[i])]), o.nota) }),
      radar: { indicator: s.ejes.map(e => ({ name: e, max: 1 })), radius: '58%', center: ['50%', '54%'], splitNumber: 4, axisName: { color: C.tinta, fontSize: 11 },
        splitLine: { lineStyle: { color: C.grilla } }, splitArea: { show: false }, axisLine: { lineStyle: { color: C.regla } } },
      series: [{ type: 'radar', symbol: 'circle', symbolSize: 5, data: s.series.map((x, i) => ({ name: x.n, value: x.d, lineStyle: { color: x.color || (i ? C.ant : C.s[0]), width: i ? 1.4 : 2.4, type: i ? 'dashed' : 'solid' }, itemStyle: { color: x.color || (i ? C.ant : C.s[0]) }, areaStyle: i ? undefined : { color: C.s[0], opacity: .12 } })) }]
    }));
    if (o.alClic) c.on('click', x => o.alClic(x));
    marco(c.getDom(), { items: s.series.map((x, i) => ({ n: x.n, c: x.color || (i ? C.ant : C.s[0]), k: 'lin' })), medida: o.medida || 'Puntaje de cada vértice (0 = peor, 1 = mejor)', periodo: o.periodo });
    return c;
  }

  /* histograma con la cola debajo del umbral en rojo */
  function histograma(el, h, o = {}) {
    const c = montar(el); if (!c) return;
    const b = h.bordes, n = h.n, tot = n.reduce((a, x) => a + x, 0);
    const cats = n.map((_, i) => (b[i] + b[i + 1]) / 2);
    const u0 = o.umbral || 0, bajo = n.reduce((a, x, i) => a + (cats[i] < u0 ? x : 0), 0), im = n.indexOf(Math.max(...n));
    const lectura = tot ? `En <b>${nf1.format(bajo / tot * 100)} %</b> de los ${nf0.format(tot)} escenarios el EVA queda por debajo de ${F.m(u0)}. ` +
      `El tramo más frecuente va de ${F.m(b[im])} a ${F.m(b[im + 1])} (${nf1.format(n[im] / tot * 100)} % de los casos).` : '';
    c.setOption(base({
      etq: { lectura, etiquetas: false },
      xAxis: { type: 'category', data: cats.map(v => F.m(v)), axisLine: { lineStyle: { color: C.tinta } }, axisTick: { show: false }, axisLabel: { color: C.gris, fontSize: 10, interval: 9 } },
      yAxis: ejeY('n', { axisLabel: { show: false } }),
      tooltip: Object.assign({}, tipBase, { formatter: x => tTip('EVA entre ' + F.m(b[x.dataIndex]) + ' y ' + F.m(b[x.dataIndex + 1]), [['Iteraciones', nf0.format(n[x.dataIndex])], ['Probabilidad', F.p(n[x.dataIndex] / tot)]], o.nota) }),
      series: [{ type: 'bar', barCategoryGap: '4%', data: n.map((v, i) => ({ value: v, itemStyle: { color: cats[i] < (o.umbral || 0) ? C.baja : C.s[0], opacity: cats[i] < (o.umbral || 0) ? .85 : .75 } })) }]
    }));
    marco(c.getDom(), { items: [{ n: 'Escenarios con EVA negativo', c: C.baja }, { n: 'Escenarios con EVA positivo', c: C.s[0] }], medida: o.medida || 'Iteraciones por tramo de EVA', unidad: 'eje en millones de USD', periodo: o.periodo });
    return c;
  }

  /* ciclo de conversión de efectivo como línea de tiempo desde la compra:
     fila 1 la operación (stock → venta → cobro), fila 2 lo que financia el proveedor, fila 3 el hueco que financia DESAB (CCE).
     d = { stock, cobro, prov (días), inv, deu, pro (USD), wacc, ventas, periodo } */
  function ciclo(el, d, o = {}) {
    const c = montar(el); if (!c) return;
    const fin = d.stock + d.cobro, cce = fin - d.prov, ktno = d.deu + d.inv - d.pro;
    const filas = ['La operación', 'Lo financia el proveedor', 'Lo financia DESAB'];
    const azul = C.s[0], azul2 = '#5B86B0', gris = C.ant;
    const segs = [
      { f: 0, a: 0, b: d.stock, col: azul, t: `Stock ${nf0.format(d.stock)} días · USD ${F.m(d.inv / 1e6)}`,
        tip: tTip('Días de stock', [['Días', F.d(d.stock)], ['Inventario promedio', F.mu(d.inv / 1e6)], ['Fórmula', 'inventario ÷ CMV × 365']], 'Desde que la mercadería entra hasta que se vende.') },
      { f: 0, a: d.stock, b: fin, col: azul2, t: `Cobro ${nf0.format(d.cobro)} días · USD ${F.m(d.deu / 1e6)}`,
        tip: tTip('Días de cobro', [['Días', F.d(d.cobro)], ['Deudores promedio', F.mu(d.deu / 1e6)], ['Fórmula', 'deudores ÷ ventas × 365']], 'Desde la venta hasta que entra el dinero.') },
      { f: 1, a: 0, b: d.prov, col: gris, t: `Proveedores ${nf0.format(d.prov)} días · USD ${F.m(d.pro / 1e6)}`,
        tip: tTip('Días de proveedores', [['Días', F.d(d.prov)], ['Proveedores promedio', F.mu(d.pro / 1e6)], ['Fórmula', 'proveedores ÷ CMV × 365']], 'Desde la compra hasta que se le paga al proveedor: es financiación (con interés implícito).') },
      { f: 2, a: Math.min(d.prov, fin), b: Math.max(d.prov, fin), col: cce >= 0 ? C.baja : C.sube,
        t: `${cce >= 0 ? 'CCE' : 'CCE negativo'} ${nf1.format(cce)} días · KTNO USD ${F.m(ktno / 1e6)}`,
        tip: tTip('Ciclo de conversión de efectivo', [['CCE = stock + cobro − proveedores', F.d(cce)], ['Capital de trabajo neto operativo', F.mu(ktno / 1e6)], ['  deudores + inventario − proveedores', `${F.m(d.deu / 1e6)} + ${F.m(d.inv / 1e6)} − ${F.m(d.pro / 1e6)}`], ['Costo anual al WACC', d.wacc ? F.mu(ktno * d.wacc / 1e6) : '–']],
          cce >= 0 ? 'Días entre el pago al proveedor y el cobro al cliente: los financia DESAB con su capital.' : 'El proveedor financia más que el ciclo completo: sobra caja operativa.') }
    ];
    const max = Math.ceil(Math.max(fin, d.prov) * 1.04 / 10) * 10;          // eje en un número redondo
    // hitos arriba del gráfico; si dos quedan a menos de ~9 % del eje, el segundo sube una línea
    const hitos = [['Compra', 0], ['Venta', d.stock], ['Pago al proveedor', d.prov], ['Cobro', fin]].sort((a, b) => a[1] - b[1])
      .map(([n, x], i, arr) => ({ xAxis: x, name: n, label: { distance: i && x - arr[i - 1][1] < max * 0.09 ? 20 : 5 } }));
    const lectura = `La mercadería tarda <b>${nf0.format(d.stock)} días</b> en venderse y <b>${nf0.format(d.cobro)}</b> más en cobrarse; el proveedor da <b>${nf0.format(d.prov)}</b>. ` +
      (cce >= 0 ? `Los <b>${nf1.format(cce)} días</b> de diferencia los financia DESAB: capital de trabajo de <b>USD ${F.m(ktno / 1e6)}</b>` + (d.wacc ? `, que al WACC cuesta USD ${F.m(ktno * d.wacc / 1e6)} por año.` : '.')
        : `El proveedor financia todo el ciclo y sobran <b>${nf1.format(-cce)} días</b> de caja.`);
    c.setOption(base({
      etq: { lectura },
      grid: { left: 8, right: 24, top: 58, bottom: 36, containLabel: true },
      xAxis: { type: 'value', min: 0, max, name: 'días desde la compra', nameLocation: 'middle', nameGap: 24, nameTextStyle: { color: C.gris, fontSize: 11 },
        axisLine: { lineStyle: { color: C.tinta } }, splitLine: { lineStyle: { color: C.grilla } }, axisLabel: { color: C.gris, fontSize: 11, formatter: v => nf0.format(v), hideOverlap: true } },
      yAxis: { type: 'category', data: filas, inverse: true, axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: C.tinta, fontSize: 12, fontWeight: 600 } },
      tooltip: Object.assign({}, tipBase, { formatter: x => x.data && x.data.tip || '' }),
      series: [{
        type: 'custom', data: segs.map(s => ({ value: [s.a, s.b, s.f], tip: s.tip, s })),
        renderItem: (params, api) => {
          const s = segs[params.dataIndex], p0 = api.coord([s.a, s.f]), p1 = api.coord([s.b, s.f]), h = api.size([0, 1])[1] * 0.52, w = Math.max(p1[0] - p0[0], 2);
          const cabe = s.t.length * 6.3 < w - 10;
          const izq = p1[0] + s.t.length * 6.3 + 12 > c.getWidth();     // sin lugar a la derecha: la cifra va a la izquierda del tramo
          return { type: 'group', children: [
            { type: 'rect', shape: { x: p0[0], y: p0[1] - h / 2, width: w, height: h }, style: { fill: s.col } },
            { type: 'text', style: { x: cabe ? p0[0] + w / 2 : (izq ? p0[0] - 6 : p1[0] + 6), y: p0[1], text: s.t, fill: cabe ? '#fff' : C.tinta, font: '600 11.5px Helvetica Neue,Arial', textAlign: cabe ? 'center' : (izq ? 'right' : 'left'), textVerticalAlign: 'middle' } }
          ] };
        }
      }, { type: 'line', data: [], markLine: { silent: true, symbol: 'none', lineStyle: { color: C.gris, type: 'dotted' }, label: { color: C.tinta, fontSize: 11, fontWeight: 600, position: 'start', formatter: p => p.name },
        data: hitos } }]
    }));
    marco(c.getDom(), { items: [{ n: 'Stock (compra → venta)', c: azul }, { n: 'Cobro (venta → cobro)', c: azul2 }, { n: 'Proveedores (compra → pago)', c: gris }, { n: cce >= 0 ? 'Ciclo que financia DESAB' : 'Caja que sobra', c: cce >= 0 ? C.baja : C.sube }],
      medida: 'Días promedio de 12 meses y saldos promedio', unidad: 'días; montos en USD', periodo: d.periodo });
    return c;
  }

  window.G = { ciclo, marco, montar, cascada, barras, lineas, cinta, dispersion, radar, histograma, tTip, F, C, fmtU, corto, chico };
})();
