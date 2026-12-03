/* Etiquetas, resalte y lectura dinámica para TODOS los gráficos ECharts de la app (Pentágono y plataforma embebida).
   Se carga justo después de echarts.min.js y envuelve echarts.init: cada vez que un gráfico recibe series nuevas
   (otro mes, otra unidad, otro cliente o proveedor), este módulo
     1. pone el valor en todas las series (barras, líneas, tortas, dispersión, mapas de calor) con formato es-AR;
        si hay muchos puntos rotula sólo los relevantes: primero, último, máximo, mínimo y el período elegido;
     2. pone la cifra al final de cada línea (endLabel) y separa las que se pisan (hideOverlap + shiftY);
     3. marca lo más llamativo de la serie principal con una nota breve (cruce de la vara, cambio de signo, máximo o mínimo);
     4. escribe encima del gráfico una lectura en castellano llano que se reescribe con cada cambio de selección;
     5. reemplaza el celeste y el dorado (prohibidos) por tonos de la paleta;
     6. (03/12) mide el lugar en píxeles: rota las cifras de columnas angostas, da lugar arriba/derecha en la grilla y,
        después de cada dibujado, oculta la cifra de menor prioridad si dos chocan (antiChoque, también en pantallas con etq:false);
     7. (03/12) escribe al pie la ficha «Unidad · Mide · Series» (unidad del eje, de la bajada, de la caja IBCS o del título)
        y, si las series tienen unidades distintas, la pone en la leyenda. Opciones: etq: { unidad: '…', mide: '…', ficha: false, choque: false }.
   Para apagarlo en un gráfico: setOption({ ..., etq: false }). Opciones: etq: { lectura: false | 'texto propio', sel: índice, fmt: v => '…', nota: false }. */
(function () {
  if (!window.echarts || window.ETQ) return;
  try { if (localStorage.getItem('etq-off') === '1') return; } catch (e) { }      // para comparar la pantalla sin el módulo
  const css = n => { try { return getComputedStyle(document.documentElement).getPropertyValue(n).trim(); } catch (e) { return ''; } };
  const tinta = () => css('--tinta') || css('--text') || '#0D0D0D';
  const tinta2 = () => css('--tinta2') || css('--text-2') || '#333333';
  const gris = () => css('--gris') || css('--muted') || '#666666';
  const NF = {}; const nf = (d, mn) => NF[d + '_' + mn] || (NF[d + '_' + mn] = new Intl.NumberFormat('es-AR', { maximumFractionDigits: d, minimumFractionDigits: mn == null ? d : mn }));
  const auto = v => v == null || !isFinite(v) ? '' : (Math.abs(v) >= 1e9 ? nf(1).format(v / 1e9) + ' mil M' : Math.abs(v) >= 1e6 ? nf(1).format(v / 1e6) + ' M' : Math.abs(v) >= 1e4 ? nf(0).format(v / 1e3) + ' mil' : Math.abs(v) >= 100 ? nf(0).format(v) : Math.abs(v) >= 10 ? nf(1).format(v) : nf(2).format(v));
  const FUENTE = '"IBM Plex Sans","Helvetica Neue",Arial,sans-serif';
  const MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];

  /* ---------------------------------------------------------------- colores prohibidos */
  const PROHIBIDOS = { '#3ebcd2': '#1E4E79', '#ebb434': '#758D99', '#c98d00': '#5F6B73', '#c98500': '#5F6B73', '#0b93c9': '#1E4E79', '#1f97cc': '#1E4E79', '#86a8ca': '#5B86B0', gold: '#758D99' };
  function limpiar(o, prof) {
    if (!o || typeof o !== 'object' || prof > 7) return;
    for (const k in o) {
      const v = o[k];
      if (typeof v === 'string') { const r = PROHIBIDOS[v.toLowerCase()]; if (r) o[k] = r; }
      else if (v && typeof v === 'object' && k !== 'data' && !(v instanceof HTMLElement)) limpiar(v, prof + 1);
      else if (k === 'data' && Array.isArray(v) && v.length < 400) v.forEach(d => d && typeof d === 'object' && !Array.isArray(d) && limpiar(d, prof + 1));
    }
  }

  /* ---------------------------------------------------------------- lectura de datos */
  const arr = x => Array.isArray(x) ? x : x ? [x] : [];
  function valorDe(d, horiz) {
    if (d == null || d === '-') return null;
    let v = d;
    if (typeof d === 'object' && !Array.isArray(d)) v = d.value;
    if (Array.isArray(v)) v = horiz ? v[0] : v[1];
    if (typeof v === 'string' && v.trim() !== '' && isFinite(+v)) v = +v;
    return typeof v === 'number' && isFinite(v) ? v : null;
  }
  const crudo = c => c != null && typeof c === 'object' && !Array.isArray(c) ? c.value : c;
  const ES_PER = [/^\d{4}-\d{2}(-\d{2})?$/, /^\d{1,2}\/\d{1,2}\/\d{2,4}$/, /^\d{1,2} (ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic)/i, /^(ene|feb|mar|abr|may|jun|jul|ago|sep|set|oct|nov|dic)[a-z]*\.?[\s\-\/']*\d{2,4}/i, /^EJ ?\d{2}/i, /^[TQ]\d/i, /^\d{1,2}\/\d{2,4}$/, /^(19|20)\d{2}\/\d{2}$/, /^(19|20)\d{2}$/, /^(ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic)[a-z]*$/i, /^sem/i, /^d[ií]a/i];
  const esPeriodo = c => ES_PER.some(r => r.test(String(c).trim()));
  function txtCat(c) {
    c = String(crudo(c) == null ? '' : crudo(c));
    let m;
    if ((m = c.match(/^(\d{4})-(\d{2})$/)) && +m[2] >= 1 && +m[2] <= 12) return MES[+m[2] - 1] + ' ' + m[1].slice(2);
    if ((m = c.match(/^(\d{4})-(\d{2})-(\d{2})/)) && +m[2] >= 1 && +m[2] <= 12) return +m[3] + ' ' + MES[+m[2] - 1] + ' ' + m[1].slice(2);
    if (/^-?\d+\.\d{4,}$/.test(c)) return nf(Math.abs(+c) < 1 ? 3 : 2).format(+c);
    return c.replace(/\n/g, ' ').trim();
  }
  /* período elegido en el Tablero (selector «Mes») o en la URL de la vista embebida (?mes=) */
  function mesElegido() {
    const s = document.getElementById('mes');
    if (s && /^\d{4}-\d{2}$/.test(s.value)) return s.value;
    const m = location.search.match(/[?&](mes|hasta)=(\d{4}-\d{2})/);
    return m ? m[2] : null;
  }
  function indiceSel(cats) {
    const ym = mesElegido(); if (!ym || !cats.length) return -1;
    const t = txtCat(ym), ej = 'EJ' + String(+ym.slice(5) >= 7 ? +ym.slice(0, 4) + 1 : +ym.slice(0, 4)).slice(2);
    let i = cats.findIndex(c => { const r = String(crudo(c)); return r === ym || r.startsWith(ym) || r === t || txtCat(r) === t || r.replace(/[-\/']/g, ' ') === t; });
    if (i < 0) i = cats.findIndex(c => String(crudo(c)).replace(' ', '').toUpperCase().startsWith(ej));
    return i;
  }

  /* formato de una serie: el de su eje de valores; si no, uno automático */
  /* El eje dice la unidad (prefijo, sufijo y escala: «USD … M», «… %», «… días»); la precisión la pone este módulo,
     porque los ejes suelen redondear a enteros y una etiqueta o una diferencia necesitan un decimal más. */
  const numDe = t => { const m = String(t).match(/^([^\d]*?)([-−]?\d[\d.]*(?:,\d+)?)(.*)$/); if (!m) return null;
    let q = m[2].replace('−', '-');
    q = q.includes(',') ? q.replace(/\./g, '').replace(',', '.') : /^-?\d{1,3}(\.\d{3})+$/.test(q) ? q.replace(/\./g, '') : q;
    const n = parseFloat(q); return isFinite(n) ? { pre: m[1], n, suf: m[3] } : null; };
  function sondear(g, ref) {
    try {
      const X = ref || 1234.5678, a = numDe(String(g(X)).replace(/\n/g, ' '));
      if (!a || !a.n) return null;
      const r = Math.abs(a.n / X), k = [1e-9, 1e-6, 1e-3, 0.01, 1, 100, 1000].reduce((m, c) => Math.abs(Math.log10(r / c)) < Math.abs(Math.log10(r / m)) ? c : m, 1);
      if (Math.abs(Math.log10(r / k)) > 0.45) return null;              // no es una escala limpia: se usa el formato tal cual
      return { pre: a.pre.replace(/[+−-]\s*$/, ''), suf: a.suf, k };
    } catch (e) { return null; }
  }
  function conPrecision(sd, ref) {
    const pct = /%/.test(sd.suf), dias = /d[ií]a|^\s*d\b/.test(sd.suf);
    return v => {
      if (v == null || !isFinite(v)) return '';
      const y = v * sd.k, m = Math.abs(ref * sd.k) || Math.abs(y);
      if (sd.k < 1 && y !== 0 && Math.abs(y) < 0.1) return (v < 0 ? '−' : '') + sd.pre + auto(Math.abs(v));   // 48 USD en un eje de «mil»
      const dec = dias ? 0 : pct ? (m >= 100 ? 0 : m >= 1 ? 1 : 2) : (m >= 100 ? 0 : m >= 10 ? 1 : m >= 0.1 ? 2 : 3);
      const t = nf(dec).format(Math.abs(y)), cero = !/[1-9]/.test(t);
      return (y < 0 && !cero ? '−' : '') + sd.pre + t + sd.suf;
    };
  }
  function formatoDe(op, s, horiz, ref) {
    const ejes = arr(horiz ? op.xAxis : op.yAxis), ax = ejes[(horiz ? s.xAxisIndex : s.yAxisIndex) || 0] || ejes[0];
    let f = ax && ax.axisLabel && ax.axisLabel.formatter;
    if (typeof f === 'string' && f.includes('{value}')) { const pl = f; f = v => pl.replace('{value}', nf(6, 0).format(v)); }
    if (typeof f === 'function') {
      const sd = sondear(f, ref);
      if (sd) return conPrecision(sd, ref || 1);
      return v => { try { const r = f(v); return typeof r === 'string' || typeof r === 'number' ? String(r).replace(/\n/g, ' ') : auto(v); } catch (e) { return auto(v); } };
    }
    return v => v == null || !isFinite(v) ? '' : (v < 0 ? '−' : '') + auto(Math.abs(v));
  }
  const difTxt = (fv, a, b) => { const t = fv(Math.abs(b - a)); return (/%\s*$/.test(t) && !/pp/.test(t) ? t.replace(/\s*%\s*$/, ' pp') : t).replace(/^[+−-]/, ''); };

  /* ---------------------------------------------------------------- envoltura de echarts */
  const vivos = new Set();
  const init0 = echarts.init;
  echarts.init = function () { const c = init0.apply(this, arguments); envolver(c); return c; };
  function envolver(c) {
    if (!c || c.__etqSet0) return;
    const set0 = c.setOption; c.__etqSet0 = set0;
    c.setOption = function (opt) {
      const args = [].slice.call(arguments);
      if (opt && typeof opt === 'object') {
        if ('etq' in opt) { c.__etqCfg = opt.etq; opt = Object.assign({}, opt); delete opt.etq; args[0] = opt; }
        else if (args[1] === true || (args[1] && args[1].notMerge)) c.__etqCfg = undefined;
        limpiar(opt, 0);
      }
      const r = set0.apply(this, args);
      if (!c.__etqPropio && opt && (opt.series || opt.dataset)) programar(c);
      return r;
    };
    c.on('legendselectchanged', () => programar(c, true));
    c.on('finished', () => { try { antiChoque(c); } catch (e) { } });
    // dibujado mientras estaba oculto (pestaña, <details>, panel): cuando toma tamaño se pule de nuevo
    const rs0 = c.resize; c.resize = function () { const r = rs0.apply(this, arguments); if (c.__etqChico && c.getWidth() >= 240 && c.getHeight() >= 110) programar(c); return r; };
    try { const dom = c.getDom(); if (window.ResizeObserver && dom) new ResizeObserver(() => { if (!c.isDisposed() && c.__etqChico && dom.clientWidth >= 240 && dom.clientHeight >= 110) { c.resize(); } }).observe(dom); } catch (e) { }
    vivos.add(c);
  }
  /* ---------------------------------------------------------------- ninguna cifra encima de otra
     Después de cada dibujado se mide el rectángulo real de cada rótulo en pantalla (con su rotación). Los ejes y la leyenda
     son fijos; entre los rótulos de las series, marcas y finales de línea, gana el de mayor prioridad (negrita, final de
     línea, el último de la serie) y el que choca se oculta. Vale también para las pantallas que rotulan solas. */
  function antiChoque(c) {
    if (c.isDisposed() || c.__etqCfg && c.__etqCfg.choque === false) return;
    const zr = c.getZr(); if (!zr) return;
    const fijos = [], cand = [];
    const rect = t => { const r = t.getBoundingRect().clone(); const m = t.getComputedTransform(); if (m) r.applyTransform(m); return r; };
    const visible = t => t && !t.ignore && !t.invisible && t.style && t.style.text != null && String(t.style.text).trim() !== '' && !(t.parent && t.parent.ignore);
    const juntar = (grupo, fijo, tipo) => {
      if (!grupo) return;
      grupo.traverse(el => {
        const ts = [];
        if (el.type === 'text') ts.push([el, el]);
        const tc = el.getTextContent && el.getTextContent(); if (tc) ts.push([tc, el]);
        ts.forEach(([t, host]) => {
          if (t.__etqOcul) { t.ignore = false; t.__etqOcul = false; }            // se vuelve a decidir en cada pasada
          if (!visible(t) || (host !== t && host.ignore)) return;
          if (fijo) { fijos.push(rect(t)); return; }
          const st = t.style || {}, fw = +st.fontWeight || (st.fontWeight === 'bold' ? 700 : 400);
          const pr = (fw >= 600 ? 4 : 0) + (el === t && tipo === 'serie' ? 2 : 0) + (tipo === 'marca' ? 1 : 0) + (/\{b\|/.test(String(st.text)) ? 3 : 0);
          cand.push({ t, pr, z: (host.z || 0) + (host.z2 || 0) / 100 });
        });
      });
    };
    (c._componentsViews || []).forEach(v => {
      const tp = v && v.__model && v.__model.mainType;
      if (tp === 'xAxis' || tp === 'yAxis' || tp === 'legend' || tp === 'title' || tp === 'singleAxis' || tp === 'radar') juntar(v.group, true);
      else if (tp === 'markPoint' || tp === 'markLine') juntar(v.group, false, 'marca');
    });
    (c._chartsViews || []).forEach(v => { if (v && v.group && !(v.__model && v.__model.get && v.__model.get('silent') && 0)) juntar(v.group, false, 'serie'); });
    if (!cand.length || cand.length > 1500) return;
    cand.forEach((x, i) => { x.i = i; x.r = rect(x.t); });
    cand.sort((a, b) => b.pr - a.pr || b.z - a.z || a.i - b.i);
    const tomados = fijos.map(r => { const q = r.clone(); return q; });
    const pad = 2;
    const choca = r => tomados.some(q => r.x < q.x + q.width + pad && r.x + r.width + pad > q.x && r.y < q.y + q.height + pad && r.y + r.height + pad > q.y);
    const ocultos = [];
    cand.forEach(x => {
      if (!x.r.width || !x.r.height) return;
      if (choca(x.r)) { x.t.ignore = true; x.t.__etqOcul = true; ocultos.push(String(x.t.style.text) + '@' + Math.round(x.r.x) + ',' + Math.round(x.r.y)); }
      else tomados.push(x.r);
    });
    // sólo se redibuja si cambió qué queda oculto (el redibujado vuelve a disparar «finished»)
    const sig = ocultos.join('|');
    if (sig !== (c.__etqSig || '')) { c.__etqSig = sig; zr.refresh(); }
  }
  function programar(c, soloLectura) {
    if (c.__etqProg) return; c.__etqProg = true;
    setTimeout(() => { c.__etqProg = false; try { if (!c.isDisposed()) pulir(c, soloLectura); } catch (e) { if (window.console) console.warn('etiquetas.js', e); } }, 16);
  }

  /* ---------------------------------------------------------------- el pulido */
  const SALTEAR = new Set(['custom', 'graph', 'map', 'lines', 'effectScatter', 'boxplot', 'candlestick', 'themeRiver', 'parallel', 'pictorialBar', 'tree', 'treemap', 'sunburst', 'sankey', 'funnel', 'gauge']);
  const marca = f => { f.__etq = true; return f; };
  /* ---- geometría: cuánto lugar hay en pantalla para cada cifra ---- */
  const anchoTxt = (t, fs) => String(t == null ? '' : t).replace(/\{\w+\||\}/g, '').length * (fs || 10.5) * 0.6;
  function paso(c, s, horiz, nCats) {                // píxeles entre dos categorías consecutivas
    const tot = (horiz ? c.getHeight() : c.getWidth()) * 0.8;
    if (nCats < 2) return tot * 0.6;
    try {
      const k = horiz ? { yAxisIndex: s.yAxisIndex || 0 } : { xAxisIndex: s.xAxisIndex || 0 };
      const a = c.convertToPixel(k, 0), b = c.convertToPixel(k, nCats - 1);
      if (isFinite(a) && isFinite(b) && a !== b) return Math.abs(b - a) / (nCats - 1);
    } catch (e) { }
    return tot / nCats;
  }
  function escalaPx(c, s, horiz, ref) {               // píxeles por unidad del eje de valores
    try {
      const k = horiz ? { xAxisIndex: s.xAxisIndex || 0 } : { yAxisIndex: s.yAxisIndex || 0 };
      const a = c.convertToPixel(k, 0), b = c.convertToPixel(k, ref);
      if (isFinite(a) && isFinite(b) && ref) return Math.abs(b - a) / Math.abs(ref);
    } catch (e) { }
    return null;
  }

  /* ---- la referencia: en qué unidad está y qué mide ---- */
  function clasificar(t, fuerte) {
    // fuerte = cifra de muestra, nombre del eje o bajada de la tarjeta (lo seguro); t = todo el texto disponible
    if (/USD\s*\/\s*t\b|U\$S\s*\/\s*t\b|por tonelada/i.test(fuerte)) return { larga: 'dólares por tonelada', corta: 'USD/t' };
    if (/\bpp\b|puntos porcentuales/i.test(fuerte)) return { larga: 'puntos porcentuales', corta: 'pp' };
    if (/%/.test(fuerte)) return { larga: 'porcentaje', corta: '%' };
    if (/\bd[ií]as?\b|\d\s?d$/i.test(fuerte)) return { larga: 'días', corta: 'días' };
    if (/×|\bveces\b|\d\s?x$/i.test(fuerte)) return { larga: 'veces', corta: '×' };
    if (/\baños\b/i.test(fuerte)) return { larga: 'años', corta: 'años' };
    if (/\bhoras?\b|\d\s?h$/i.test(fuerte)) return { larga: 'horas', corta: 'h' };
    if (/\bpb\b|puntos b[aá]sicos/i.test(fuerte)) return { larga: 'puntos básicos', corta: 'pb' };
    if (/\bpuntos\b|\bpuntaje\b|[ií]ndice|base \d/i.test(fuerte)) return { larga: 'índice (puntos)', corta: 'pts' };
    const es = /mil M\b|miles de millones/i.test(t) ? ['miles de millones de ', 'mil M '] : /\bM\b|\bmill/.test(t) ? ['millones de ', 'M '] : /\bmil\b|\bmiles\b/i.test(t) ? ['miles de ', 'mil '] : null;
    const mon = /USD|U\$S/.test(t) || /d[oó]lares/i.test(fuerte) ? ['dólares', 'USD'] : /\bARS\b|\bpesos\b|\$\s?\d/i.test(fuerte) ? ['pesos', '$'] : /\btoneladas?\b|\d\s?t$/i.test(fuerte) ? ['toneladas', 't'] : null;
    if (mon) return { larga: (es ? es[0] : '') + mon[0], corta: (es ? es[1] : '') + mon[1] };
    if (es) return { larga: es[0].replace(/ de $/, ''), corta: es[1].trim() };
    return null;
  }
  /* bajada de la tarjeta: el texto entre el título y el gráfico (ahí las pantallas suelen decir la unidad) */
  function bajadaDe(dom) {
    // la caja IBCS (si la hay) dice la medida y la unidad: «valor de … · USD · período»
    const ib = dom && dom.previousElementSibling, im = ib && ib.classList.contains('ibcs') && ib.querySelector('.ibcs-meta');
    if (im && im.textContent.trim()) return im.textContent.replace(/\s+/g, ' ').trim().slice(0, 220);
    const card = dom && dom.closest && dom.closest('.graf, .card, figure');
    if (!card) {                                       // sin tarjeta: los hermanos entre el título (h2–h5) y el gráfico
      if (!dom || !dom.previousElementSibling) return '';
      const out = [];
      for (let q = dom.previousElementSibling, j = 0; q && j < 6; q = q.previousElementSibling, j++) {
        if (q.matches && q.matches('h1, h2, h3, h4, h5')) break;
        if (q.classList.contains('etq-lectura') || q.classList.contains('ibcs') || q.classList.contains('cfo-bar') || q.classList.contains('etq-ficha')) continue;
        const t = (q.textContent || '').replace(/\s+/g, ' ').trim(); if (t && t.length < 240) out.unshift(t);
      }
      return out.join(' · ').slice(0, 220);
    }
    const h = card.querySelector(HSEL), out = [];
    let el = h ? h.nextElementSibling : card.firstElementChild;
    for (let k = 0; el && k < 4; k++, el = el.nextElementSibling) {
      if (el === dom || el.contains(dom)) break;
      if (el.classList.contains('etq-lectura') || el.classList.contains('ibcs') || el.classList.contains('etq-ficha')) continue;
      const t = (el.textContent || '').replace(/\s+/g, ' ').trim(); if (t) out.push(t);
    }
    if (!out.length && h) { const sub = h.querySelector('small, .sub, span'); if (sub) out.push(sub.textContent.trim()); }
    return out.join(' · ').slice(0, 220);
  }
  function unidadDe(op, s, horiz, ref, fv, titulo, cfgU) {
    if (cfgU) return { larga: cfgU, corta: cfgU };
    const ejes = arr(horiz ? op.xAxis : op.yAxis), ax = ejes[(horiz ? s.xAxisIndex : s.yAxisIndex) || 0] || ejes[0] || {};
    const muestra = fv ? String(fv(ref || 1)) : '', ne = String(ax.name || '');
    const fuerte = muestra + ' | ' + ne;
    const segs = (bajadaDe(s.__dom) || '').split(' · ').filter(Boolean);
    const baj = segs.length ? [segs[0].slice(0, 60)].concat(segs.slice(1).filter(x => x.length <= 40)).join(' | ') : '';
    const tit2 = (titulo || '').replace(/^.*?(\(|,)\s*/, '');
    let u = clasificar([fuerte, s.name || ''].join(' | '), fuerte)
      || (baj && clasificar(baj, baj))
      || clasificar([fuerte, s.name || '', titulo || ''].join(' | '), fuerte + ' | ' + tit2);
    // escala sin moneda («millones»): la moneda de la tarjeta o, si no la dice, la de la pantalla (la app mide en USD)
    if (u && /^(millones|miles|miles de millones)$/.test(u.larga)) {
      const dom = s.__dom, card = dom && dom.closest && dom.closest('.graf, .card, figure, section, article');
      const txt = (card ? card.textContent : '') || '';
      const usd = /USD|U\$S/.test(txt) || (!/\bpesos\b|\bARS\b/.test(txt) && /USD/.test((document.body && document.body.textContent || '').slice(0, 200000)));
      if (usd) u = { larga: u.larga + ' de dólares', corta: u.corta + ' USD' };
    }
    return u;
  }
  /* sólo las siglas y los conceptos técnicos llevan definición; «venta», «caja» o «deuda» se entienden solos */
  const GLOS = [
    [/\bP\s*\(\s*EVA\s*<\s*0\s*\)/i, 'P(EVA<0) = probabilidad de que el EVA resulte negativo'],
    [/\bEVA\b/, 'EVA = resultado operativo después de impuestos menos el costo del capital empleado'],
    [/\bRONIC\b/, 'RONIC = rendimiento del capital nuevo invertido'],
    [/\bROIC\b/, 'ROIC = resultado operativo después de impuestos ÷ capital empleado'],
    [/\bROE\b/, 'ROE = resultado neto ÷ patrimonio neto'],
    [/\bWACC\b/, 'WACC = costo promedio del capital: lo mínimo que tiene que rendir el capital empleado'],
    [/\bKe\b/, 'Ke = rendimiento que exige el accionista'],
    [/\bKu\b/, 'Ku = costo del capital sin deuda, para valuar'],
    [/\bspread\b/i, 'spread = ROIC menos WACC'],
    [/\bNOPAT\b/, 'NOPAT = resultado operativo después de impuestos'],
    [/\bEBITDA\b/, 'EBITDA = resultado operativo antes de amortizaciones'],
    [/\bEBIT\b/, 'EBIT = resultado operativo antes de intereses e impuestos'],
    [/capital empleado/i, 'capital empleado = capital de trabajo más bienes de uso con que opera la empresa'],
    [/\bFCFF\b/, 'FCFF = caja que deja la operación después de invertir y antes de pagar la deuda'],
    [/Z″|Z''|Altman/, 'Z″ de Altman = puntaje de solvencia; más alto, menor riesgo de insolvencia'],
    [/Merton/, 'Merton = probabilidad de no poder pagar la deuda según el valor de los activos y su volatilidad'],
    [/\bPN\b/, 'PN = patrimonio neto'],
    [/\bRECPAN\b/, 'RECPAN = resultado por exposición a la inflación'],
    [/\bAPV\b/, 'APV = valor presente ajustado'],
    [/\bCFROI\b/, 'CFROI = rendimiento de caja sobre la inversión bruta'],
    [/\bPVM\b/, 'PVM = efecto precio, volumen y mezcla']
  ];
  function conceptos(titulo, nombres) {
    const txt = [titulo].concat(nombres).filter(Boolean).join(' · '), out = [];
    for (const [r, d] of GLOS) { if (r.test(txt) && !out.includes(d)) out.push(d); if (out.length >= 3) break; }
    return out;
  }
  function granularidad(cats) {
    const rs = cats.map(rangoPer).filter(Boolean); if (rs.length < Math.max(2, cats.length * 0.6)) return '';
    const ej = cats.filter(c => /^EJ ?\d/i.test(String(crudo(c)))).length >= rs.length * 0.6;
    if (ej) return 'por ejercicio (julio a junio)';
    const dia = rs.filter(r => r[0] === r[1]).length >= rs.length * 0.6;
    return dia ? 'por día' : 'por mes';
  }
  function ficha(info, op, dom, cfg) {
    const tit = tituloDe(dom);
    const ser = info.filter(x => (x.t === 'line' || x.t === 'bar') && x.vis && x.uni !== undefined);
    const partes = [];
    // unidad: una sola si todas coinciden; si no, serie por serie
    if (cfg && cfg.unidad) partes.push('<b>Unidad</b> ' + esc(String(cfg.unidad).replace(/^mil M USD\b/, 'miles de millones de dólares').replace(/^M USD\b/, 'millones de dólares').replace(/^mil USD\b/, 'miles de dólares').replace(/^%/, 'porcentaje')));
    else if (ser.length) {
      const us = []; ser.forEach(x => { if (x.uni && !us.some(u => u.larga === x.uni.larga)) us.push(x.uni); });
      if (us.length === 1) partes.push('<b>Unidad</b> ' + esc(us[0].larga));
      else if (us.length > 1) partes.push('<b>Unidades</b> ' + ser.filter(x => x.uni).map(x => esc(x.name || 'serie') + ' en ' + esc(x.uni.larga)).filter((v, i, a) => a.indexOf(v) === i).slice(0, 4).join('; '));
      else { const b = bajadaDe(dom).split(' · ')[0]; if (b && b.length < 70) partes.push('<b>Unidad</b> ' + esc(b)); }
    } else {
      const sc = info.find(x => x.t === 'scatter' && x.pts) || info.find(x => x.t === 'xy');
      if (sc) {
        const nx = String(((arr(op.xAxis)[0] || {}).name) || ''), ny = String(((arr(op.yAxis)[0] || {}).name) || '') + ' ' + String(sc.fy ? sc.fy(1) : '');
        const ux = clasificar(nx, nx), uy = clasificar(ny, ny);
        const q = []; if (ux) q.push('eje horizontal en ' + ux.larga); if (uy) q.push('eje vertical en ' + uy.larga);
        if (q.length) partes.push('<b>Unidades</b> ' + esc(q.join('; ')));
      }
      const pie = info.find(x => x.t === 'pie' || x.t === 'treemap' || x.t === 'sunburst' || x.t === 'funnel');
      if (pie) { const b = bajadaDe(dom), u = clasificar(tit + ' ' + b, tit + ' ' + b); partes.push('<b>Unidad</b> ' + esc(u ? u.larga + ' y porcentaje del total' : 'porcentaje del total')); }
      if (!partes.length) {
        const b = bajadaDe(dom), sg = b.split(' · '), bf = [sg[0].slice(0, 60)].concat(sg.slice(1).filter(x => x.length <= 40)).join(' | ');
        const u = (b && clasificar(b, bf)) || clasificar(tit, tit);
        const usd = u && /^(millones|miles|miles de millones)$/.test(u.larga) && /USD|U\$S/.test(((dom.closest('section, article, .graf, .card') || document.body).textContent || '').slice(0, 200000));
        if (u) partes.push('<b>Unidad</b> ' + esc(u.larga + (usd ? ' de dólares' : '')));
      }
    }
    const nombres = info.map(x => x.name || (x.s && x.s.name) || '').filter(n => n && !/^series\d*$/i.test(n) && !/^__/.test(n) && !/año anterior|proyectado$/i.test(n));
    const per = (ser.find(x => x.tiempo && x.cats) || {}).cats;
    const g = per ? granularidad(per) : '';
    // qué mide: lo que dice el título; si no hay título, las series
    const que = cfg && cfg.mide ? cfg.mide : tit || nombres.slice(0, 4).join(', ');
    if (que) partes.push('<b>Mide</b> ' + esc(que.replace(/[.:]\s*$/, '')) + (g && !/\bpor (mes|d[ií]a|ejercicio)\b/i.test(que) ? ', ' + esc(g) : ''));
    const uniq = nombres.filter((v, i, a) => a.indexOf(v) === i);
    if (uniq.length > 1 && tit && !(cfg && cfg.mide)) partes.push('<b>Series</b> ' + esc(uniq.slice(0, 5).join(', ')));
    const cs = conceptos(tit, nombres);
    if (cs.length) partes.push('<span class="etq-def">' + esc(cs.join(' · ')) + '</span>');
    return partes.join('<span class="etq-sep"> · </span>');
  }
  const esPropia = x => !!(x && x.id && String(x.id).startsWith('__etq'));
  /* ---- reglas del 02/12: proyección punteada, pasado liviano, referencia ---- */
  const PROY = /proy|estim|previst|pron[oó]st|esperad|presupuest|ppto|\bmeta\b|\bplan\b|con el plan|sin plan|escenario|objetivo|forecast|\bp(10|50|90)\b/i;
  const MARCA_PROY = /\*|·\s*e\b|\(e\)|\be$|proy|estim/i;
  const MESN = { ene: 1, feb: 2, mar: 3, abr: 4, may: 5, jun: 6, jul: 7, ago: 8, sep: 9, set: 9, oct: 10, nov: 11, dic: 12 };
  const dos = n => String(n).padStart(2, '0');
  const anio = a => (String(a).length === 2 ? 2000 + +a : +a);
  /* [inicio, fin] de una categoría como 'aaaa-mm-dd', o null si no es un período */
  function rangoPer(c) {
    c = String(crudo(c) == null ? '' : crudo(c)).trim(); let m;
    if ((m = c.match(/^(\d{4})-(\d{2})-(\d{2})/))) return [m[0], m[0]];
    if ((m = c.match(/^(\d{4})-(\d{2})/)) && +m[2] >= 1 && +m[2] <= 12) return [`${m[1]}-${m[2]}-01`, `${m[1]}-${m[2]}-31`];
    if ((m = c.match(/^(\d{1,2})\/(\d{1,2})\/(\d{2,4})/))) { const f = `${anio(m[3])}-${dos(m[2])}-${dos(m[1])}`; return [f, f]; }
    if ((m = c.match(/^(\d{1,2}) (ene|feb|mar|abr|may|jun|jul|ago|sep|set|oct|nov|dic)[a-z]* (\d{2,4})/i))) { const f = `${anio(m[3])}-${dos(MESN[m[2].toLowerCase()])}-${dos(m[1])}`; return [f, f]; }
    if ((m = c.match(/^(ene|feb|mar|abr|may|jun|jul|ago|sep|set|oct|nov|dic)[a-z]*\.?[\s\-\/']*(\d{2,4})/i))) { const a = anio(m[2]), k = dos(MESN[m[1].toLowerCase()]); return [`${a}-${k}-01`, `${a}-${k}-31`]; }
    if ((m = c.match(/^(\d{1,2})\/(\d{2})$/)) && +m[1] <= 12) { const a = anio(m[2]); return [`${a}-${dos(m[1])}-01`, `${a}-${dos(m[1])}-31`]; }
    if ((m = c.match(/^EJ ?(\d{2}|\d{4})/i))) { const e = anio(m[1]); return [`${e - 1}-07-01`, `${e}-06-30`]; }
    return null;
  }
  /* último día con dato real: el último mes del Tablero o, si no hay, el fin del mes anterior a hoy */
  function corteReal() {
    try { const u = window.G && window.G.hor && window.G.hor.ultimo && window.G.hor.ultimo(); if (u && /^\d{4}-\d{2}/.test(u)) return u.slice(0, 7) + '-31'; } catch (e) { }
    const h = new Date(), a = h.getMonth() === 0 ? h.getFullYear() - 1 : h.getFullYear(), m = h.getMonth() === 0 ? 12 : h.getMonth();
    return `${a}-${dos(m)}-31`;
  }
  const esProyCat = (c, corte) => { const t = String(crudo(c) == null ? '' : crudo(c)); if (MARCA_PROY.test(t) && /\d/.test(t)) return true; const r = rangoPer(t); return !!(r && r[0] > corte); };
  const conAlfa = (col, a) => { const m = /^#([0-9a-f]{6})$/i.exec(String(col || '').trim()); if (!m) return null; const n = parseInt(m[1], 16); return `rgba(${n >> 16 & 255},${n >> 8 & 255},${n & 255},${a})`; };
  const GRIS_REF = '#8C959C';
  const VARA = /wacc|vara|\bke\b|ku\b|meta|umbral|l[ií]mite|costo de(l)? capital|objetivo|presupuesto|piso|techo|m[ií]nimo exigido|tasa de corte/i;

  function pulir(c, soloLectura) {
    const cfg = c.__etqCfg;
    if (cfg === false) {                                // la pantalla rotula sola: sólo se agrega la ficha de unidad y medida
      const op0 = c.getOption(), dom0 = c.getDom();
      if (!op0 || !op0.series || c.getWidth() < 240 || c.getHeight() < 110) return;
      const tit0 = tituloDe(dom0), lite = [];
      op0.series.forEach((s, si) => {
        if ((s.type !== 'line' && s.type !== 'bar') || esPropia(s) || !arr(s.data).length || /^_/.test(s.name || '')) return;
        const xs = arr(op0.xAxis), ys = arr(op0.yAxis), ax = xs[s.xAxisIndex || 0] || {}, ay = ys[s.yAxisIndex || 0] || {};
        const horiz = ay.type === 'category' && ax.type !== 'category', catAx = horiz ? ay : ax, cats = catAx.data || [];
        const vals = arr(s.data).map(d => valorDe(d, horiz)).filter(v => v != null); if (!vals.length) return;
        const ref = Math.max(...vals.map(Math.abs)) || 1, fv0 = formatoDe(op0, s, horiz, ref);
        lite.push({ si, s, t: s.type, cats, vis: true, name: s.name || '', tiempo: cats.length >= 3 && cats.filter(esPeriodo).length >= cats.length * 0.6,
          uni: unidadDe(op0, Object.assign({ __dom: dom0 }, s), horiz, ref, fv0, tit0, null) });
      });
      let f = ''; try { f = ficha(lite, op0, dom0, null); } catch (e) { }
      escribirFicha(dom0, f);
      return;
    }
    const op = c.getOption(); if (!op || !op.series) return;
    const dom = c.getDom(), W = c.getWidth(), H = c.getHeight();
    const titG = tituloDe(dom);
    const chico = W < 240 || H < 110;                  // chispas: sin rótulos extra ni lectura
    c.__etqChico = chico;
    const leg = (op.legend && op.legend[0] && op.legend[0].selected) || {};
    const visible = s => !(s.name && leg[s.name] === false);
    const series = op.series;
    const patch = series.map(() => ({}));
    let tocar = false, gridDer = 0;
    const info = [];                                   // datos de cada serie para la lectura
    const geo = [];                                    // geometría de los rótulos, para darles lugar en la grilla
    // serie principal: la primera línea o barra visible que no es una vara (WACC, meta, presupuesto) ni punteada
    const candidata = x => (x.type === 'line' || x.type === 'bar') && !esPropia(x) && arr(x.data).length && visible(x) && !x.stack && !(x.lineStyle && x.lineStyle.opacity === 0) && !/^_/.test(x.name || '') && !(x.silent && !(x.label && x.label.show));
    let iPrinc = series.findIndex(x => candidata(x) && !VARA.test(x.name || '') && !(x.lineStyle && x.lineStyle.type && x.lineStyle.type !== 'solid'));
    if (iPrinc < 0) iPrinc = series.findIndex(candidata);
    const nLineas = series.filter(x => x.type === 'line' && candidata(x)).length;
    // un gráfico a medida (custom) dibuja sus propias cifras: no se le agregan rótulos ni notas, sólo la lectura
    const aMedida = series.some(x => x.type === 'custom' && arr(x.data).length);

    series.forEach((s, si) => {
      const t = s.type;
      if (t === 'graph') { info.push({ si, s, t, data: arr(s.data || s.nodes), links: arr(s.links || s.edges) }); return; }
      if (t === 'sankey' || t === 'funnel' || t === 'treemap' || t === 'sunburst') { info.push({ si, s, t, data: arr(s.data), links: arr(s.links || s.edges) }); return; }
      if (!t || SALTEAR.has(t) && t !== 'custom') return;
      if (esPropia(s)) return;
      const ov = series.find(z => z.id === '__etq_proy_' + si), ovd = ov ? arr(ov.data) : null;
      const data = ovd ? arr(s.data).map((d, i) => (d == null || d === '-') && ovd[i] != null && ovd[i] !== '-' ? ovd[i] : d) : arr(s.data);
      const fantasma = s.silent && (!s.label || !s.label.show) || (s.lineStyle && s.lineStyle.opacity === 0) || /^_/.test(s.name || '') || !data.length;
      if (t === 'custom') { info.push({ si, s, t, data }); return; }
      if (fantasma) return;
      const xs0 = arr(op.xAxis), ys0 = arr(op.yAxis);
      const d0 = data.find(d => d != null && d !== '-'), v0 = d0 != null && typeof d0 === 'object' && !Array.isArray(d0) ? d0.value : d0;
      const scCat = t === 'scatter' && !Array.isArray(v0) && ((xs0[s.xAxisIndex || 0] || {}).type === 'category' || (ys0[s.yAxisIndex || 0] || {}).type === 'category');
      if (t === 'line' || t === 'bar' || scCat) {
        const xs = arr(op.xAxis), ys = arr(op.yAxis);
        const ax = xs[s.xAxisIndex || 0] || {}, ay = ys[s.yAxisIndex || 0] || {};
        const horiz = ay.type === 'category' && ax.type !== 'category';
        const catAx = horiz ? ay : ax;
        const cats = catAx.data && catAx.data.length ? catAx.data : data.map(d => Array.isArray(d) ? d[horiz ? 1 : 0] : (d && Array.isArray(d.value) ? d.value[horiz ? 1 : 0] : ''));
        if (catAx.type === 'value' && t !== 'bar') {                // curva sobre eje numérico (p. ej. m* = WACC ÷ rotación): sólo lectura
          const pts = data.map(d => { const v = d && typeof d === 'object' && !Array.isArray(d) ? d.value : d; return Array.isArray(v) && isFinite(+v[0]) && isFinite(+v[1]) ? [+v[0], +v[1]] : null; }).filter(Boolean);
          if (pts.length > 1 && visible(s)) { const ry = Math.max(...pts.map(q => Math.abs(q[1]))) || 1, rx = Math.max(...pts.map(q => Math.abs(q[0]))) || 1;
            info.push({ si, s, t: 'xy', pts, name: s.name || '', fy: formatoDe(op, s, false, ry), fx: formatoDe(op, s, true, rx), xn: (catAx.name || '') }); }
          return;
        }
        const ejeV = arr(horiz ? op.xAxis : op.yAxis)[(horiz ? s.xAxisIndex : s.yAxisIndex) || 0] || {};
        const lo = typeof ejeV.min === 'number' ? ejeV.min : -Infinity, hi = typeof ejeV.max === 'number' ? ejeV.max : Infinity;
        const vals = data.map(d => { const v = valorDe(d, horiz); return v != null && (v < lo || v > hi) ? null : v; });
        const nums = vals.map((v, i) => [v, i]).filter(x => x[0] != null);
        if (!nums.length) return;
        const ref = Math.max(...nums.map(x => Math.abs(x[0]))) || 1;
        const fv0 = (cfg && cfg.fmt) || formatoDe(op, s, horiz, ref);
        const orig = s.label && s.label.formatter, origVis = s.label && s.label.show && !(orig && orig.__etq);
        const fv = v => fv0(v);
        const tiempo = catAx.type === 'time' || (cats.length >= 3 && cats.filter(esPeriodo).length >= cats.length * 0.6);
        const iMax = nums.reduce((a, b) => b[0] > a[0] ? b : a)[1], iMin = nums.reduce((a, b) => b[0] < a[0] ? b : a)[1];
        const iPri = nums[0][1], iUlt = nums[nums.length - 1][1];
        const sel = cfg && cfg.sel != null ? cfg.sel : tiempo ? indiceSel(cats) : -1;
        const apilada = !!s.stack;
        const col = (s.lineStyle && typeof s.lineStyle.color === 'string' && s.lineStyle.color) || (s.itemStyle && typeof s.itemStyle.color === 'string' && s.itemStyle.color) || null;
        info.push({ si, s, t, horiz, cats, vals, fv, tiempo, iMax, iMin, iPri, iUlt, sel, apilada, col, vis: visible(s), name: s.name || '',
          uni: esPropia(s) ? undefined : unidadDe(op, Object.assign({ __dom: dom }, s), horiz, ref, fv0, titG, cfg && cfg.unidad) });
        if (soloLectura || chico || aMedida || (cfg && cfg.etiquetas === false)) return;

        const n = nums.length, esPrincT = si === iPrinc;
        // espacio real en pantalla: distancia entre categorías y ancho de la cifra más larga, en píxeles
        const pas = paso(c, s, horiz, cats.length || n);
        const nBarSer = t === 'bar' ? Math.max(1, series.filter(x => x.type === 'bar' && !x.stack && visible(x)).length) : 1;
        const slot = t === 'bar' && !horiz ? pas * 0.86 / nBarSer : pas;
        const lw = Math.max(...nums.map(x => anchoTxt(fv(x[0]))));
        let rotar = false, todos;
        if (t === 'line') todos = (n <= 6 || pas >= lw * 0.9) && (esPrincT || nLineas < 3 || pas >= lw + 8);
        else if (t === 'scatter') todos = n <= 8;
        else if (horiz) todos = pas >= 11;
        else { todos = slot >= lw + 2 || slot >= 12.5; rotar = todos && slot < lw + 2; }
        const pxU = escalaPx(c, s, horiz, ref);
        geo.push({ t, horiz, lw, rotar, apilada: !!s.stack, neg: nums.some(x => x[0] < 0) });
        // la principal lleva primero, último, máximo, mínimo y el elegido; las demás, sólo el último y el elegido.
        // Si la pantalla ya anota puntos propios (markPoint), no se agregan máximo ni mínimo.
        const anotada = series.some(z => z.markPoint && arr(z.markPoint.data).some(d => d && d.name !== '__etq'));
        const esPrinc = si === iPrinc;
        const rel = new Set((esPrinc && !anotada ? [iPri, iUlt, iMax, iMin, sel] : [iUlt, sel]).filter(i => i >= 0));
        const conEnd = t === 'line' && !todos;
        const p = patch[si];

        // 1. valor en las marcas
        if (apilada) {
          if (!origVis) {
            // cada tramo lleva su cifra si entra dentro del tramo; si no entra, no se dibuja (nunca encima de otro)
            const tope = Math.max(...nums.map(x => Math.abs(x[0]))) || 1;
            p.label = { show: true, position: 'inside', fontSize: 10, fontFamily: FUENTE, color: '#fff', formatter: marca(q => {
              const v = valorDe(q.data, horiz); if (v == null || v === 0) return '';
              const tx = fv(v), largo = Math.abs(v) * (pxU || 0), w = anchoTxt(tx, 10);
              const entra = pxU ? (horiz ? largo >= w + 6 && pas >= 12 : largo >= 13 && slot >= w + 3) : Math.abs(v) >= tope * 0.3;
              return entra ? tx : ''; }) };
            p.labelLayout = { hideOverlap: true };
            tocar = true;
          }
        } else if (!origVis || (!todos && typeof orig === 'function' && t !== 'scatter')) {
          const base0 = origVis && typeof orig === 'function' ? orig : null;
          const fmt = marca(q => {
            const i = q.dataIndex, v = valorDe(q.data, horiz);
            if (v == null) return '';
            if (!todos && !rel.has(i)) return '';
            if (conEnd && i === iUlt) return '';             // lo dice el endLabel
            let r = base0 ? base0(q) : '';
            if (r == null || r === '') r = fv(v);
            return (i === iUlt || i === sel) && !/[{}\n]/.test(String(r)) ? '{b|' + r + '}' : r;   // el último y el elegido, en negrita
          });
          const L = { show: true, formatter: fmt, fontSize: 10.5, fontFamily: FUENTE, color: t === 'line' ? (col || tinta2()) : tinta2(), distance: 4, rich: { b: { fontWeight: 600 } } };
          if (t === 'line' || t === 'scatter') Object.assign(L, { position: t === 'scatter' ? 'right' : 'top', textBorderColor: '#fff', textBorderWidth: 2.5 });
          else Object.assign(L, { position: horiz ? 'right' : 'top', textBorderColor: '#fff', textBorderWidth: 2 });
          if (rotar) Object.assign(L, { rotate: 90, align: 'left', verticalAlign: 'middle', fontSize: 10, distance: 5 });
          p.label = L; tocar = true;
          // en una línea el rótulo cuelga del símbolo: se muestran todos los símbolos, de tamaño cero salvo en los puntos relevantes
          if (t === 'line' && !todos) {
            p.showSymbol = true; p.showAllSymbol = true;
            if (!s.symbol || s.symbol === 'none' || s.symbol === 'emptyCircle') p.symbol = 'circle';
            p.symbolSize = marca((v, q) => rel.has(q.dataIndex) && !(conEnd && q.dataIndex === iUlt) ? 5 : 0.01);
          }
          // negativos: la cifra del otro lado de la barra; mínimo de una línea, debajo del punto; el último en negrita
          const hayNeg = nums.some(x => x[0] < 0);
          if (t === 'bar' && hayNeg || t === 'line') {
            p.data = data.map((d, i) => {
              const v = vals[i]; if (v == null || Array.isArray(d)) return d;      // los pares [x, y] no se tocan: hay globos que leen data[0]
              const o = d != null && typeof d === 'object' && !Array.isArray(d) ? Object.assign({}, d) : { value: d };
              const lb = Object.assign({}, o.label || {});
              if (t === 'bar' && v < 0 && !lb.position) { lb.position = horiz ? 'left' : 'bottom'; if (rotar) lb.align = 'right'; }
              if (t === 'line' && i === iMin && !todos && iMin !== iMax && !lb.position) lb.position = 'bottom';
              if (t === 'line' && !horiz && i === iPri && iPri <= 1 && !lb.align) lb.align = 'left';
              if (t === 'line' && !horiz && i === iUlt && !conEnd && !lb.align && n > 3) lb.align = 'right';
              if (!Object.keys(lb).length) return d;
              o.label = lb; return o;
            });
          }
        }
        // 2. la cifra al final de la línea
        if (conEnd && !(s.endLabel && s.endLabel.show)) {
          p.endLabel = { show: true, formatter: marca(q => { const v = valorDe(q.data, false); return v == null ? '' : fv(v); }), color: col || tinta(), fontSize: 10.5, fontWeight: 600, fontFamily: FUENTE, distance: 5, textBorderColor: '#fff', textBorderWidth: 2.5 };
          gridDer = Math.max(gridDer, 8 + fv(vals[iUlt]).length * 6.4);
          tocar = true;
        }
        // 3. que no se pisen
        //    primero se corren (shiftY); lo que aun así chocaría se oculta: nunca quedan dos cifras encimadas
        if (typeof s.labelLayout !== 'function' && !p.labelLayout) {
          p.labelLayout = t === 'line' || horiz ? { hideOverlap: true, moveOverlap: 'shiftY' } : { hideOverlap: true };
          tocar = true;
        }
        return;
      }
      if (t === 'pie') {
        const vals = data.map(d => valorDe(d)), tot = vals.reduce((a, v) => a + (v || 0), 0);
        info.push({ si, s, t, data, vals, tot, fv: (cfg && cfg.fmt) || auto });
        if (soloLectura || chico) return;
        const orig = s.label && s.label.formatter;
        if (!(s.label && s.label.show !== false && orig && !orig.__etq)) {
          const fv = (cfg && cfg.fmt) || auto;
          patch[si] = { label: { show: true, fontSize: 11, fontFamily: FUENTE, color: tinta2(), formatter: marca(q => q.percent < 2.5 ? '' : `${q.name}\n${fv(valorDe(q.data))} · ${nf(0).format(q.percent)} %`) }, labelLayout: { hideOverlap: true }, labelLine: { show: true, length: 8, length2: 8, lineStyle: { color: '#B4BDC2' } } };
          tocar = true;
        }
        return;
      }
      if (t === 'scatter') {
        const pts = data.map(d => { const v = d && typeof d === 'object' && !Array.isArray(d) ? d.value : d; return Array.isArray(v) ? { x: +v[0], y: +v[1], n: (d && (d.name || (d.p && d.p.n))) || '' } : null; }).filter(Boolean);
        if (!pts.length) return;
        const refY = Math.max(...pts.map(p => Math.abs(p.y)).filter(isFinite)) || 1;
        info.push({ si, s, t, pts, fy: formatoDe(op, s, false, refY) });
        if (soloLectura || chico || (s.label && s.label.show) || data.some(d => d && d.label && d.label.show)) return;
        const iy = pts.reduce((a, p, i) => p.y > pts[a].y ? i : a, 0), jy = pts.reduce((a, p, i) => p.y < pts[a].y ? i : a, 0);
        const fy = formatoDe(op, s, false);
        patch[si] = { label: { show: true, position: 'right', distance: 5, fontSize: 10.5, fontFamily: FUENTE, color: tinta2(), formatter: marca(q => (pts.length <= 12 || q.dataIndex === iy || q.dataIndex === jy) ? (pts[q.dataIndex] && pts[q.dataIndex].n ? pts[q.dataIndex].n : fy(pts[q.dataIndex] ? pts[q.dataIndex].y : null)) : '') }, labelLayout: { hideOverlap: true, moveOverlap: 'shiftY' } };
        tocar = true;
        return;
      }
      if (t === 'heatmap') {
        info.push({ si, s, t, data });
        if (soloLectura || chico || (s.label && s.label.show) || data.length > 160) return;
        patch[si] = { label: { show: true, fontSize: 10, fontFamily: FUENTE, color: tinta(), formatter: marca(q => { const v = Array.isArray(q.value) ? q.value[2] : q.value; return v == null || v === '-' ? '' : auto(+v); }) }, labelLayout: { hideOverlap: true } };
        tocar = true;
        return;
      }
      if (t === 'radar') {
        info.push({ si, s, t, data, ind: ((op.radar && op.radar[s.radarIndex || 0]) || {}).indicator || [] });
        if (soloLectura || chico || (s.label && s.label.show)) return;
        patch[si] = { data: data.map((d, k) => k === 0 ? Object.assign({}, d, { label: { show: true, fontSize: 10, fontFamily: FUENTE, color: tinta2(), formatter: marca(q => auto(q.value)) } }) : d) };
        tocar = true;
      }
    });

    // 3 bis. reglas del 02/12 (proyección punteada, pasado liviano, actual pleno, siempre una referencia)
    const nuevas = [];
    const corte = corteReal();
    const datosT = info.filter(x => (x.t === 'line' || x.t === 'bar') && x.cats && x.vis);
    if (!soloLectura && !chico && !(cfg && cfg.reglas === false)) datosT.forEach(x => {
      const s = x.s, si = x.si, data = arr(s.data), ovId = '__etq_proy_' + si;
      const ovd = (series.find(z => z.id === ovId) || {}).data, full = ovd ? data.map((d, i) => (d == null || d === '-') && ovd[i] != null && ovd[i] !== '-' ? ovd[i] : d) : data;
      const base = x.col || (typeof (s.itemStyle || {}).color === 'string' ? s.itemStyle.color : null);
      const proyNombre = PROY.test(x.name || '') && !/real|desv[ií]o|diferencia|error|\s[−-]\s|contra|vs\.?\s/i.test(x.name || '');
      x.proyNombre = proyNombre;
      // a) serie proyectada por su nombre: trazo punteado; barras claras con borde punteado
      if (proyNombre) {
        if (x.t === 'line' && !(s.lineStyle && s.lineStyle.type && s.lineStyle.type !== 'solid')) { patch[si].lineStyle = Object.assign({}, s.lineStyle || {}, { type: 'dashed' }); tocar = true; }
        if (x.t === 'bar' && !(s.itemStyle && s.itemStyle.borderType === 'dashed')) {
          const blanco = !base || /^#f{3}(f{3})?$/i.test(base) || /^(white|#fff)/i.test(base);
          patch[si].itemStyle = Object.assign({}, s.itemStyle || {}, blanco ? { borderType: 'dashed' } : { color: conAlfa(base, 0.18) || base, borderColor: base, borderWidth: 1.2, borderType: 'dashed' });
          tocar = true;
        }
        return;
      }
      if (!x.tiempo) return;
      // b) tramo proyectado dentro de una serie real: los períodos posteriores al último real
      const pr = x.cats.map(c => esProyCat(c, corte));
      const vv = full.map(d => valorDe(d, x.horiz));
      let iCorte = -1; vv.forEach((v, i) => { if (v != null && !pr[i]) iCorte = i; });
      const cola = iCorte >= 0 && vv.some((v, i) => v != null && pr[i] && i > iCorte);
      x.iCorte = cola ? iCorte : -1; x.cola = cola;
      if (cola && x.t === 'line') {
        const lw = (s.lineStyle && s.lineStyle.width) || 2;
        patch[si].data = (patch[si].data || full).map((d, i) => i > iCorte ? '-' : d);
        nuevas.push({ id: ovId, type: 'line', name: (x.name || 'Serie') + ' · proyectado', xAxisIndex: s.xAxisIndex || 0, yAxisIndex: s.yAxisIndex || 0,
          data: full.map((d, i) => i >= iCorte ? d : '-'), symbol: 'none', showSymbol: false, z: (s.z || 2), smooth: !!s.smooth, step: s.step || false,
          lineStyle: { type: 'dashed', width: lw, color: base || tinta() }, itemStyle: { color: base || tinta() }, label: { show: false },
          endLabel: { show: true, formatter: marca(q => { const v = valorDe(q.data, false); return v == null ? '' : x.fv(v) + ' proy.'; }), color: base || tinta(), fontSize: 10.5, fontFamily: FUENTE, distance: 5, textBorderColor: '#fff', textBorderWidth: 2.5 },
          markLine: series.some(z => z.markLine && arr(z.markLine.data).some(d => d && d.xAxis != null)) ? undefined : { silent: true, symbol: 'none', animation: false, lineStyle: { color: GRIS_REF, type: 'dotted', width: 1 },
            label: { show: true, position: 'insideEndTop', formatter: 'proyectado →', color: gris(), fontSize: 10, fontFamily: FUENTE }, data: [{ xAxis: iCorte, name: '__etq_px' }] } });
        tocar = true;
      }
      if (cola && x.t === 'bar' && base) {
        patch[si].data = (patch[si].data || full).map((d, i) => {
          if (i <= iCorte || vv[i] == null || Array.isArray(d)) return d;
          const o = d != null && typeof d === 'object' ? Object.assign({}, d) : { value: d };
          o.itemStyle = Object.assign({ color: conAlfa(base, 0.16) || base, borderColor: base, borderWidth: 1.2, borderType: 'dashed' }, o.itemStyle && o.itemStyle.borderType ? o.itemStyle : {});
          return o; });
        tocar = true;
      }
      // c) pasado más liviano, actual pleno (barras de la serie principal, con un solo color)
      const cur = x.sel >= 0 && (!cola || x.sel <= iCorte) ? x.sel : cola ? iCorte : x.iUlt;
      x.cur = cur;
      if (x.t === 'bar' && x.si === iPrinc && base && conAlfa(base, 1) && !x.apilada && typeof (s.itemStyle || {}).color !== 'function') {
        const claro = conAlfa(base, 0.42);
        patch[si].itemStyle = Object.assign({}, s.itemStyle || {}, patch[si].itemStyle || {}, { color: marca(q => q.dataIndex < cur ? claro : base) });
        tocar = true;
      }
      if (x.t === 'line' && x.si === iPrinc && cur >= 0 && x.vals.filter(v => v != null).length > 2) {
        const sz0 = patch[si].symbolSize || s.symbolSize;
        patch[si].showSymbol = true; patch[si].showAllSymbol = true;
        if (!s.symbol || s.symbol === 'none' || s.symbol === 'emptyCircle') patch[si].symbol = 'circle';
        patch[si].symbolSize = marca((v, q) => q.dataIndex === cur ? 8 : typeof sz0 === 'function' ? sz0(v, q) : (s.showSymbol === false || !s.symbol || s.symbol === 'none' ? 0.01 : (sz0 || 5)));
        tocar = true;
      }
    });
    // d) siempre una referencia contra la serie principal: si no hay vara ni otra serie, el mismo mes del año anterior o el promedio
    const conDatos = info.filter(x => (x.t === 'line' || x.t === 'bar') && x.cats && x.vis && !x.apilada);
    const ppal = conDatos.find(x => x.si === iPrinc) || conDatos[0] || null;
    const marcasRef = series.some(z => !esPropia(z) && z.markLine && arr(z.markLine.data).some(d => d && !/^__etq/.test(d.name || '') && (typeof d.yAxis === 'number' && d.yAxis !== 0)));
    const hayRef = conDatos.length >= 2 || marcasRef || (cfg && cfg.ref === false);
    const mlExtra = [];
    if (ppal && !hayRef && !chico && !soloLectura && !aMedida && !(cfg && cfg.reglas === false)) {
      const meses = ppal.tiempo ? ppal.cats.map(c => { const r = rangoPer(c); return r && r[0].slice(8) === '01' && r[1].slice(8) === '31' ? +r[0].slice(0, 4) * 12 + +r[0].slice(5, 7) : null; }) : [];
      const idxMes = {}; meses.forEach((m, i) => { if (m != null) idxMes[m] = i; });
      const ant = meses.map((m, i) => m == null || idxMes[m - 12] == null || ppal.vals[i] == null ? null : ppal.vals[idxMes[m - 12]]);
      if (!ppal.horiz && ant.filter(v => v != null).length >= 2) {
        nuevas.push({ id: '__etq_ref', type: 'line', name: 'Mismo mes del año anterior', xAxisIndex: ppal.s.xAxisIndex || 0, yAxisIndex: ppal.s.yAxisIndex || 0, data: ant.map(v => v == null ? '-' : v),
          symbol: 'none', showSymbol: false, z: 1, lineStyle: { color: GRIS_REF, width: 1.3, type: 'solid', opacity: 0.9 }, itemStyle: { color: GRIS_REF }, label: { show: false },
          endLabel: { show: true, formatter: marca(q => { const v = valorDe(q.data, false); return v == null ? '' : 'año ant. ' + ppal.fv(v); }), color: GRIS_REF, fontSize: 10, fontFamily: FUENTE, distance: 5 } });
        ppal.ref = { tipo: 'anio', vals: ant };
      } else {
        const reales = ppal.vals.filter((v, i) => v != null && !(ppal.cola && i > ppal.iCorte));
        if (reales.length >= 3) {
          const prom = reales.reduce((a, v) => a + v, 0) / reales.length;
          mlExtra.push({ name: '__etq_prom', [ppal.horiz ? 'xAxis' : 'yAxis']: prom, lineStyle: { color: GRIS_REF, type: 'dotted', width: 1.2 },
            label: { show: true, position: ppal.horiz ? 'insideEndTop' : 'insideEndTop', formatter: 'promedio ' + ppal.fv(prom), color: GRIS_REF, fontSize: 10, fontFamily: FUENTE } });
          ppal.ref = { tipo: 'prom', prom, n: reales.length };
        }
      }
    }
    if (ppal && !hayRef && !ppal.ref) ppal.sinRef = true;
    // si quedó una referencia o una proyección de una versión anterior del gráfico que ya no corresponde, se vacía
    series.forEach(z => { if (esPropia(z) && !nuevas.some(nv => nv.id === z.id) && arr(z.data).length && !soloLectura) nuevas.push({ id: z.id, data: [], endLabel: { show: false }, markLine: { data: [] } }); });
    c.__etqSinRef = !!(ppal && !hayRef && !ppal.ref);

    // 4. lo más llamativo de la serie principal: una nota breve sobre el punto
    const temporales = info.filter(x => (x.t === 'line' || x.t === 'bar' || (x.t === 'scatter' && x.cats)) && x.tiempo && x.vis && !x.apilada);
    const varas = temporales.filter(x => VARA.test(x.name));
    const princ = temporales.find(x => !varas.includes(x)) || null;
    const hecho = princ ? llamativo(princ, varas, op) : null;
    const alFinal = princ && hecho && princ.vals.length > 6 && hecho.i >= princ.vals.length - Math.max(2, Math.round(princ.vals.length * 0.06));
    if (princ && hecho && !alFinal && !aMedida && !chico && !soloLectura && !(cfg && cfg.nota === false) && !(cfg && cfg.etiquetas === false) && !series.some(z => z.markPoint && arr(z.markPoint.data).some(d => d && d.name !== '__etq'))) {
      const v = princ.vals[hecho.i], nn = princ.vals.length;
      const arriba = hecho.abajo ? false : v >= 0;
      // cerca de los bordes la nota va hacia adentro, para no pisar el eje
      const lado = !princ.horiz && nn > 4 ? (hecho.i >= nn * 0.8 ? 'left' : hecho.i <= nn * 0.12 ? 'right' : null) : null;
      patch[princ.si].markPoint = { silent: true, animation: false, symbol: princ.t === 'bar' ? 'none' : 'circle', symbolSize: princ.t === 'bar' ? 0 : 7,
        data: [{ name: '__etq', coord: [princ.horiz ? v : hecho.i, princ.horiz ? hecho.i : v], value: v,
          itemStyle: { color: '#fff', borderColor: princ.col || tinta(), borderWidth: 1.8 },
          label: { show: true, position: lado || (arriba ? 'top' : 'bottom'), distance: lado ? 10 : 20, formatter: hecho.nota, color: gris(), fontSize: 10.5, fontStyle: 'italic', fontFamily: 'Newsreader,Georgia,serif' } }] };
      tocar = true;
    }
    // el cero, más oscuro, cuando la serie principal cambia de signo y nadie lo marcó
    if (princ && !chico && !soloLectura && !aMedida && !princ.horiz && !(cfg && cfg.etiquetas === false)) {
      const nn = princ.vals.filter(v => v != null);
      const yaCero = series.some(s => s.markLine && arr(s.markLine.data).some(d => d && (d.yAxis === 0 || d.name === '__etq0')));
      if (Math.min(...nn) < 0 && Math.max(...nn) > 0 && !yaCero && !(princ.s.markLine && arr(princ.s.markLine.data).length)) {
        mlExtra.push({ yAxis: 0, name: '__etq0', lineStyle: { color: tinta(), width: 1, type: 'solid' }, label: { show: false } });
      }
    }
    if (mlExtra.length && ppal) {
      const tiene = arr((ppal.s.markLine || {}).data).filter(d => d && !/^__etq/.test(d.name || ''));
      patch[ppal.si].markLine = Object.assign({ silent: true, symbol: 'none', animation: false }, ppal.s.markLine || {}, { data: tiene.concat(mlExtra) });
      tocar = true;
    }
    if (nuevas.length) tocar = true;
    if (tocar && !soloLectura) {
      nuevas.forEach(nv => { const k = series.findIndex(z => z.id === nv.id); if (k >= 0) patch[k] = nv; else patch.push(nv); });
      const upd = { series: patch };
      // la leyenda automática no repite el tramo proyectado (es la misma serie, punteada)
      const lg = arr(op.legend)[0];
      if (lg && lg.show !== false && !(lg.data && lg.data.length && lg.__etq !== true) && nuevas.some(nv => /^__etq_proy/.test(nv.id))) {
        const nombres = []; series.concat(nuevas).forEach(z => { if (z && z.name && !/^__etq_proy/.test(z.id || '') && !nombres.includes(z.name)) nombres.push(z.name); });
        upd.legend = [{ data: nombres }];
      }
      const g = arr(op.grid)[0];
      // lugar para las cifras: arriba de las barras y columnas, a la derecha de las barras horizontales
      const gp = {};
      if (gridDer && g && typeof g.right === 'number' && g.right < gridDer) gp.right = Math.min(gridDer, 90);
      if (g && !(cfg && cfg.etiquetas === false)) {
        const vert = geo.filter(z => !z.horiz && !z.apilada && (z.t === 'bar' || z.t === 'line'));
        const hor = geo.filter(z => z.horiz && !z.apilada && z.t === 'bar');
        // si la leyenda va arriba, las cifras y el nombre del eje van debajo de ella
        const lgA = arr(op.legend)[0], legArriba = lgA && lgA.show !== false && lgA.orient !== 'vertical' && (lgA.top == null || lgA.top === 0 || lgA.top === 'top' || (typeof lgA.top === 'number' && lgA.top < 12)) && !(lgA.bottom != null && lgA.top == null);
        const nomEje = arr(op.yAxis).some(a => a && a.name && (!a.nameLocation || a.nameLocation === 'end'));
        let base = legArriba ? 26 : 0;
        if (legArriba) try {                           // alto real de la leyenda (puede ocupar dos renglones)
          const lv = (c._componentsViews || []).find(v => v && v.__model && v.__model.mainType === 'legend');
          const r = lv && lv.group && lv.group.getBoundingRect(); const m = lv && lv.group.getComputedTransform();
          if (r && r.height) { const q = r.clone(); if (m) q.applyTransform(m); base = Math.max(base, Math.ceil(q.y + q.height) + 6); }
        } catch (e) { }
        const top = vert.length ? base + Math.max(...vert.map(z => z.rotar ? z.lw + 8 : 16), nomEje ? 26 : 0) : 0;
        const der = hor.length ? Math.max(...hor.map(z => z.lw + 12)) : 0;
        const izq = hor.filter(z => z.neg).length ? Math.max(...hor.filter(z => z.neg).map(z => z.lw + 12)) : 0;
        if (top && typeof g.top === 'number' && g.top < top) gp.top = Math.min(top, 78);
        if (der && typeof g.right === 'number' && Math.max(g.right, gp.right || 0) < der) gp.right = Math.min(der, 110);
        if (izq && typeof g.left === 'number' && g.left < izq && !g.containLabel) gp.left = Math.min(izq, 110);
      }
      if (Object.keys(gp).length) upd.grid = [gp];
      // la referencia (leyenda) dice la unidad de cada serie cuando no todas tienen la misma
      const lg2 = arr(op.legend)[0];
      const conU = info.filter(x => (x.t === 'line' || x.t === 'bar') && x.uni && x.name);
      const distintas = new Set(conU.map(x => x.uni.corta)).size > 1;
      if (lg2 && lg2.show !== false && distintas && (!lg2.formatter || lg2.formatter.__etq)) {
        const mapa = {}; conU.forEach(x => { mapa[x.name] = x.uni.corta; });
        const leg0 = upd.legend ? upd.legend[0] : {};
        upd.legend = [Object.assign(leg0, { formatter: marca(nm => mapa[nm] && !String(nm).includes(mapa[nm].trim()) ? `${nm} {u|${mapa[nm]}}` : nm),
          textStyle: Object.assign({}, lg2.textStyle || {}, { rich: { u: { color: gris(), fontSize: 10, padding: [0, 0, 0, 2] } } }) })];
      }
      c.__etqPropio = true;
      try { c.__etqSet0.call(c, upd); } finally { c.__etqPropio = false; }
    }
    // 5. la lectura
    if (!chico && !(cfg && cfg.lectura === false)) escribir(c, dom, typeof (cfg && cfg.lectura) === 'string' ? cfg.lectura : leer(info, op, dom));
    // 6. al pie: en qué unidad está expresado y qué mide
    if (!chico && !(cfg && cfg.ficha === false)) { let f = ''; try { f = ficha(info, op, dom, cfg); } catch (e) { } escribirFicha(dom, f); }
  }

  /* el hecho más llamativo de la serie: cruce de la vara > cambio de signo > máximo > mínimo */
  function llamativo(p, varas, op) {
    const v = p.vals, n = v.length;
    for (const vr of varas) {
      let ult = -1, dir = 0;
      for (let i = 1; i < n; i++) {
        const a = v[i - 1], b = v[i], ra = vr.vals[i - 1], rb = vr.vals[i];
        if ([a, b, ra, rb].some(x => x == null)) continue;
        if ((a - ra) * (b - rb) < 0 || (a - ra === 0 && b - rb !== 0)) { ult = i; dir = b > rb ? 1 : -1; }
      }
      if (ult >= 0) return { i: ult, nota: (dir > 0 ? 'supera ' : 'cae bajo ') + corta(vr.name), abajo: dir < 0, tipo: 'vara', vara: vr, dir };
    }
    // vara como línea horizontal (markLine con valor fijo)
    let ult = -1, dir = 0;
    for (let i = 1; i < n; i++) { const a = v[i - 1], b = v[i]; if (a == null || b == null) continue; if (a * b < 0 || (a === 0 && b !== 0)) { ult = i; dir = b > 0 ? 1 : -1; } }
    if (ult >= 0) return { i: ult, nota: dir > 0 ? 'pasa a positivo' : 'pasa a negativo', abajo: dir < 0, tipo: 'cero', dir };
    const rango = v[p.iMax] - v[p.iMin], escala = Math.max(Math.abs(v[p.iMax]), Math.abs(v[p.iMin])) || 1;
    if (rango < escala * 0.05) return null;                                         // serie casi plana: nada que resaltar
    if (n >= 4 && p.iMax !== p.iUlt && p.iMax !== p.iPri && v[p.iMax] !== v[p.iUlt]) return { i: p.iMax, nota: 'máximo', tipo: 'max' };
    if (n >= 4 && p.iMin !== p.iUlt && p.iMin !== p.iPri && v[p.iMin] !== v[p.iUlt]) return { i: p.iMin, nota: 'mínimo', abajo: true, tipo: 'min' };
    return null;
  }
  const corta = s => String(s || '').replace(/\s*\(.*?\)\s*/g, ' ').trim().split(/\s+/).slice(0, 5).join(' ');
  const minus = t => { t = String(t || ''); return /^[A-ZÁÉÍÓÚÑ0-9]{2,}/.test(t) ? t : t.charAt(0).toLowerCase() + t.slice(1); };
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch]));
  const B = s => '<b>' + esc(s) + '</b>';

  /* ---------------------------------------------------------------- la lectura en castellano llano */
  /* título del gráfico: el de su tarjeta o el rótulo más cercano que lo precede (h2–h5, .tit, figcaption) */
  const HSEL = 'h2, h3, h4, h5, figcaption, .tit, .graf-t, .g-tit, .gt, [class*="titulo"], [class$="-tit"], [class*="-tit "]';
  function tituloDe(dom) {
    const limpio = h => { const t = h && h.textContent.replace(/\s+/g, ' ').trim(); return t && t.length < 110 ? t : ''; };
    const card = dom.closest('.graf, .card, figure');
    if (card) { const t = limpio(card.querySelector(HSEL)); if (t) return t; }
    let el = dom;
    for (let k = 0; k < 4 && el && el.id !== 'app'; k++) {
      let q = el.previousElementSibling;
      for (let j = 0; j < 6 && q; j++, q = q.previousElementSibling) {
        if (q.classList && (q.classList.contains('etq-lectura') || q.classList.contains('ibcs'))) continue;
        if (q.matches && q.matches(HSEL)) { const t = limpio(q); if (t) return t; }
        const h = q.querySelector && q.querySelector(HSEL); if (h && j < 2) { const t = limpio(h); if (t) return t; }
      }
      el = el.parentElement;
    }
    return '';
  }
  function nombreDe(x, dom) {
    if (x.name && !/^series\d*$/i.test(x.name)) return x.name;
    const tt = tituloDe(dom); if (tt) return tt;
    const box = dom.previousElementSibling, meta = box && box.classList.contains('ibcs') && box.querySelector('.ibcs-meta');
    if (meta && meta.textContent) return meta.textContent.split(' · ')[0];
    const card = dom.closest('.graf, .card, section, article'), h = card && card.querySelector('h3, h4, .graf-t, .tit');
    return h && h.textContent.trim().length < 70 ? h.textContent.trim() : 'La serie';
  }
  function notaRef(info) {
    const xs = info.filter(x => x.cats), n = [];
    if (xs.some(x => x.cola || x.proyNombre)) n.push('punteado: proyección o plan');
    const r = xs.find(x => x.ref);
    if (r && r.ref.tipo === 'anio') n.push('línea gris: la misma serie 12 meses antes');
    if (r && r.ref.tipo === 'prom') n.push('línea gris de puntos: promedio del período');
    return n.length ? ` <span class="etq-ref">${n.join(' · ')}</span>` : '';
  }
  function leer(info, op, dom) { const t = leer0(info, op, dom); return t ? t + notaRef(info) : t; }
  function leer0(info, op, dom) {
    const tempo = info.filter(x => (x.t === 'line' || x.t === 'bar' || (x.t === 'scatter' && x.cats)) && x.vis && x.tiempo);
    const cate = info.filter(x => (x.t === 'line' || x.t === 'bar' || (x.t === 'scatter' && x.cats)) && x.vis && !x.tiempo);
    try {
      if (tempo.length) return leerTiempo(tempo, dom);
      const scN = info.find(x => x.t === 'scatter' && x.pts && x.pts.some(p => p.n));
      if (scN && !cate.some(x => x.t === 'bar')) return leerDispersion(scN, op);
      if (cate.length) return leerCategorias(cate, dom);
      const pie = info.find(x => x.t === 'pie'); if (pie) return leerTorta(pie);
      const cas = info.find(x => x.t === 'custom' && x.data.length && x.data[0] && x.data[0].p && x.data[0].p.n != null); if (cas) return leerCascada(cas, op);
      const sc = info.find(x => x.t === 'scatter'); if (sc) return leerDispersion(sc, op);
      const hm = info.find(x => x.t === 'heatmap'); if (hm) return leerCalor(hm, op);
      const rd = info.find(x => x.t === 'radar'); if (rd) return leerRadar(rd);
      const sk = info.find(x => x.t === 'sankey' && x.links.length); if (sk) return leerSankey(sk);
      const gr = info.find(x => x.t === 'graph' && x.data.length); if (gr) return leerGrafo(gr);
      const xy = info.find(x => x.t === 'xy'); if (xy) return leerXY(xy, dom);
      const tr = info.find(x => (x.t === 'funnel' || x.t === 'treemap' || x.t === 'sunburst') && x.data.length); if (tr) return leerTorta({ data: tr.data, vals: tr.data.map(d => valorDe(d)), tot: tr.data.reduce((a, d) => a + (valorDe(d) || 0), 0), fv: auto });
    } catch (e) { if (window.console) console.warn('etiquetas.js lectura', e); }
    return '';
  }
  function leerTiempo(ts, dom) {
    const varas = ts.filter(x => VARA.test(x.name));
    const p = ts.find(x => !varas.includes(x) && !x.apilada) || ts[0];
    const N = nombreDe(p, dom), v = p.vals, fv = p.fv, per = i => txtCat(p.cats[i]);
    const deTitulo = !x0n(p) || N.length > 45;
    const u = v[p.iUlt], a = v[p.iPri];
    let t = `${B(N)}${deTitulo ? ':' : ''} ${p.iUlt === p.cats.length - 1 && !/cierre/i.test(N) ? 'cierra' : 'termina'} ${esc(per(p.iUlt))} en ${B(fv(u))}`;
    if (p.iPri !== p.iUlt) t += u === a ? `, igual que en ${esc(per(p.iPri))}` : `: ${u > a ? 'sube' : 'baja'} ${esc(difTxt(fv, a, u))} desde ${esc(fv(a))} en ${esc(per(p.iPri))}`;
    t += '.';
    const plano = v[p.iMax] === v[p.iMin];
    if (p.iUlt !== p.iPri && !plano) {
      if (p.iMax === p.iUlt) t += ' Es el valor más alto del período.';
      else if (p.iMin === p.iUlt) t += ' Es el valor más bajo del período.';
      const extra = [];
      if (p.iMax !== p.iUlt) extra.push(`el máximo fue ${B(fv(v[p.iMax]))} en ${esc(per(p.iMax))}`);
      if (p.iMin !== p.iUlt && p.iMin !== p.iMax) extra.push(`el mínimo, ${B(fv(v[p.iMin]))} en ${esc(per(p.iMin))}`);
      if (extra.length) t += ' ' + extra.join(' y ').replace(/^./, ch => ch.toUpperCase()) + '.';
    }
    const h = llamativo(p, varas.filter(x => x !== p));
    if (h && h.tipo === 'vara') t += ` ${h.dir > 0 ? 'Superó' : 'Quedó por debajo de'} ${esc(minus(corta(h.vara.name)))} en ${esc(per(h.i))}${h.dir > 0 ? '.' : '.'}`;
    else if (h && h.tipo === 'cero') t += ` Pasó a ${h.dir > 0 ? 'positivo' : 'negativo'} en ${esc(per(h.i))}.`;
    if (!h || h.tipo !== 'vara') {
      const vr = varas.find(x => x !== p && x.vals[p.iUlt] != null);
      if (vr) { const d = u - vr.vals[p.iUlt]; t += ` Está ${esc(difTxt(fv, vr.vals[p.iUlt], u))} ${d >= 0 ? 'por encima' : 'por debajo'} de ${esc(minus(corta(vr.name)))} (${esc(vr.fv(vr.vals[p.iUlt]))}).`; }
    }
    if (p.sel >= 0 && p.sel !== p.iUlt && v[p.sel] != null) t += ` En ${esc(per(p.sel))}, el mes elegido: ${B(fv(v[p.sel]))}.`;
    if (p.cola && p.iCorte >= 0 && p.iCorte + 1 < p.cats.length) t += ` Desde ${esc(per(p.iCorte + 1))} es proyección.`;
    const rf = ts.find(x => x.ref) || null;
    if (rf && rf.ref.tipo === 'anio') { const k = rf.cur >= 0 ? rf.cur : rf.iUlt, a0 = rf.ref.vals[k], a1 = rf.vals[k];
      if (a0 != null && a1 != null) t += ` Contra el mismo mes del año anterior (${B(rf.fv(a0))}): ${a1 > a0 ? 'sube' : a1 < a0 ? 'baja' : 'igual'}${a1 !== a0 ? ' ' + esc(difTxt(rf.fv, a0, a1)) : ''}.`; }
    if (rf && rf.ref.tipo === 'prom') { const k = rf.cur >= 0 ? rf.cur : rf.iUlt, a1 = rf.vals[k];
      t += ` El promedio de los ${rf.ref.n} períodos es ${B(rf.fv(rf.ref.prom))}` + (a1 != null && a1 !== rf.ref.prom ? `; ${esc(per(k))} está ${esc(difTxt(rf.fv, rf.ref.prom, a1))} ${a1 > rf.ref.prom ? 'arriba' : 'abajo'}.` : '.'); }
    const nombrada = (!h || h.tipo !== 'vara') ? varas.find(x => x !== p && x.vals[p.iUlt] != null) : h.vara;
    const otras = ts.filter(x => x !== p && x !== nombrada && !x.apilada && x.vals[x.iUlt] != null).slice(0, 3);
    if (otras.length && ts.length <= 5) t += ' ' + otras.map(x => `${esc(nombreDe(x, dom))}: ${esc(x.fv(x.vals[x.iUlt]))}`).join(' · ') + ` (${esc(txtCat(x0(otras).cats[x0(otras).iUlt]))}).`;
    return t;
  }
  const x0 = a => a[0];
  const x0n = p => p.name && !/^series\d*$/i.test(p.name) ? p.name : '';
  function leerCategorias(cs, dom) {
    const p = cs.find(x => !x.apilada) || cs[0], fv = p.fv;
    const its = p.vals.map((v, i) => ({ v, n: txtCat(p.cats[i]), i })).filter(x => x.v != null);
    if (!its.length) return '';
    const ord = its.slice().sort((a, b) => b.v - a.v), top = ord[0], ult = ord[ord.length - 1];
    const tit = tituloDe(dom), sn = x0n(p);
    const N = tit ? (sn && cs.length > 1 ? `${tit} (${minus(sn)})` : tit) : nombreDe(p, dom);
    // histograma: categorías numéricas (tramos)
    const numerica = its.length > 12 && its.every(z => /^[-−+]?[\d.,]+\s*\S{0,3}$/.test(z.n));
    if (numerica && p.t === 'line') {                               // curva (p. ej. Pareto acumulado por cantidad de clientes)
      const u = its[its.length - 1], mx = top;
      return `${B(N)} llega a ${B(fv(u.v))} en ${esc(u.n)}` + (mx.i !== u.i ? `; el máximo, ${B(fv(mx.v))}, está en ${esc(mx.n)}` : '') + (ult.i !== u.i && ult.i !== mx.i ? ` y el mínimo, ${esc(fv(ult.v))}, en ${esc(ult.n)}` : '') + '.';
    }
    if (numerica && p.t === 'bar') {
      const tot = its.reduce((a, z) => a + z.v, 0), moda = top;
      return `${B(N)}: el tramo más frecuente es ${B(moda.n)}` + (tot ? `, con ${esc(nf(0).format(moda.v / tot * 100))} % de los casos.` : '.');
    }
    if (its.length === 1) return `${B(N)}: ${B(top.n)} con ${B(fv(top.v))}.`;
    if (top.v === ult.v) return `${B(N)}: los ${its.length} quedan en ${B(fv(top.v))}.`;
    let t = `${B(N)}: el valor más alto es ${B(top.n)}, con ${B(fv(top.v))}; el más bajo, ${B(ult.n)}, con ${esc(fv(ult.v))}.`;
    const neg = its.filter(x => x.v < 0).length, sumable = !/%|d[ií]as|\bd$|x$|×|pp|σ/.test(fv(1)) && !its.some(z => /total|neto|saldo|capital|usos|fuentes|resultado|ebit|nopat|eva|activo|pasivo|valor|hoy|meta|sin plan|con plan|desab/i.test(z.n)) && its.length <= 25;
    if (its.length >= 3 && sumable && (neg === 0 || neg === its.length)) {
      const tot = its.reduce((a, x) => a + x.v, 0), lider = neg ? ult : top;
      if (tot) t += ` Entre los ${its.length} suman ${B(fv(tot))}; ${esc(lider.n)} explica el ${nf(0).format(lider.v / tot * 100)} %.`;
    } else if (neg && neg < its.length) t += ` ${neg} de ${its.length} quedan en negativo.`;
    if (p.ref && p.ref.tipo === 'prom') t += ` El promedio de los ${p.ref.n} es ${B(fv(p.ref.prom))}.`;
    const q = cs.find(x => x !== p && !x.apilada && x.vals.length === p.vals.length);
    if (q) {
      let mx = null;
      p.vals.forEach((v, i) => { const w = q.vals[i]; if (v == null || w == null) return; if (!mx || Math.abs(v - w) > Math.abs(mx.d)) mx = { d: v - w, i }; });
      if (mx && mx.d) t += ` La mayor distancia contra ${esc(minus(nombreDe(q, dom)))} está en ${B(txtCat(p.cats[mx.i]))}: ${esc(difTxt(fv, q.vals[mx.i], p.vals[mx.i]))} ${mx.d > 0 ? 'arriba' : 'abajo'}.`;
    }
    return t;
  }
  function leerTorta(x) {
    const its = x.data.map((d, i) => ({ n: d && d.name != null ? d.name : '', v: x.vals[i] })).filter(z => z.v != null && z.v > 0).sort((a, b) => b.v - a.v);
    if (!its.length || !x.tot) return '';
    const pc = v => nf(0).format(v / x.tot * 100) + ' %';
    let t = `${B(its[0].n)} es la mayor parte: ${B(pc(its[0].v))} del total (${esc(x.fv(x.tot))}).`;
    if (its[1]) t += ` Le sigue ${esc(its[1].n)}, con ${esc(pc(its[1].v))}.`;
    return t;
  }
  function leerCascada(x, op) {
    const ps = x.data.map(d => d.p).filter(Boolean); if (ps.length < 2) return '';
    const ref = Math.max(...ps.map(p => Math.abs(p.v)).filter(isFinite)) || 1;
    return cascada(ps, formatoDe(op, {}, false, ref));
  }
  function leerDispersion(x, op) {
    const P = x.pts.filter(p => isFinite(p.x) && isFinite(p.y)); if (P.length < 2) return '';
    const ay = arr(op.yAxis)[0] || {}, yn = ay.name ? minus(String(ay.name).replace(/\s*\(.*?\)\s*/g, ' ').replace(/\s*,\s*%.*$/, '').trim()) : 'valor';
    if (!P.some(p => p.n)) {
      const ax = arr(op.xAxis)[0] || {}, f0 = ax.axisLabel && ax.axisLabel.formatter, fx = typeof f0 === 'function' ? (v => String(f0(v))) : auto;
      const hi = P.reduce((a, p) => p.y > a.y ? p : a), lo = P.reduce((a, p) => p.y < a.y ? p : a);
      const n = P.length, mx = P.reduce((a, p) => a + p.x, 0) / n, my = P.reduce((a, p) => a + p.y, 0) / n;
      const cov = P.reduce((a, p) => a + (p.x - mx) * (p.y - my), 0), sx = Math.sqrt(P.reduce((a, p) => a + (p.x - mx) ** 2, 0)), sy = Math.sqrt(P.reduce((a, p) => a + (p.y - my) ** 2, 0));
      const r = sx && sy ? cov / sx / sy : 0;
      const rel = Math.abs(r) >= 0.5 ? (r > 0 ? 'van juntos: cuando uno sube, el otro también' : 'se mueven al revés: cuando uno sube, el otro baja') : Math.abs(r) >= 0.25 ? (r > 0 ? 'tienden a subir juntos, con mucha dispersión' : 'tienden a ir al revés, con mucha dispersión') : 'casi no se relacionan';
      return `${n} puntos. Los dos ejes ${rel} (correlación ${esc(nf(2).format(r))}). El ${esc(yn)} más alto es ${B(x.fy(hi.y))}${ax.name ? ', con ' + esc(String(ax.name).toLowerCase()) + ' ' + esc(fx(hi.x)) : ''}; el más bajo, ${esc(x.fy(lo.y))}.`;
    }
    const hi = P.reduce((a, p) => p.y > a.y ? p : a), lo = P.reduce((a, p) => p.y < a.y ? p : a);
    return `${P.length} puntos. El de mayor ${esc(yn)} es ${B(hi.n)} (${esc(x.fy(hi.y))}); el de menor, ${B(lo.n)} (${esc(x.fy(lo.y))}).`;
  }
  function leerGrafo(x) {
    const nom = (d, i) => d && (d.name != null ? d.name : d.id != null ? d.id : i);
    const grado = {}; x.links.forEach(l => { if (!l) return; [l.source, l.target].forEach(k => { grado[k] = (grado[k] || 0) + 1; }); });
    const ord = Object.keys(grado).sort((a, b) => grado[b] - grado[a]);
    const etq = k => { const d = x.data.find((z, i) => String(nom(z, i)) === String(k) || String(z && z.id) === String(k)) || {}; return (d.label && d.label.formatter && typeof d.label.formatter === 'string' ? d.label.formatter : d.name) || k; };
    return `${x.data.length} conceptos y ${x.links.length} relaciones.` + (ord[0] ? ` El más conectado es ${B(etq(ord[0]))} (${grado[ord[0]]} relaciones)` + (ord[1] ? `; le sigue ${esc(etq(ord[1]))} (${grado[ord[1]]}).` : '.') : '');
  }
  function leerXY(x, dom) {
    const P = x.pts, u = P[P.length - 1], hi = P.reduce((a, q) => q[1] > a[1] ? q : a), lo = P.reduce((a, q) => q[1] < a[1] ? q : a);
    const N = x.name || tituloDe(dom) || 'La curva', xn = x.xn ? minus(String(x.xn).replace(/\s*\(.*?\)\s*/g, ' ').trim()) + ' ' : '';
    return `${B(N)}: con ${esc(xn)}${esc(x.fx(u[0]))} llega a ${B(x.fy(u[1]))}` + (hi !== u ? `; el punto más alto es ${B(x.fy(hi[1]))} (${esc(xn)}${esc(x.fx(hi[0]))})` : '') + (lo !== u && lo !== hi ? ` y el más bajo, ${esc(x.fy(lo[1]))} (${esc(xn)}${esc(x.fx(lo[0]))})` : '') + '.';
  }
  function leerSankey(x) {
    const ls = x.links.filter(l => l && isFinite(+l.value) && +l.value > 0).sort((a, b) => b.value - a.value); if (!ls.length) return '';
    const f = l => `${B(l.source)} → ${B(l.target)} (${esc(auto(+l.value))})`;
    return `El flujo más grande es ${f(ls[0])}` + (ls[1] ? `; le sigue ${f(ls[1])}` : '') + '.';
  }
  function leerRadar(x) {
    const d = x.data[0], v = d && (Array.isArray(d) ? d : d.value); if (!Array.isArray(v) || !x.ind.length) return '';
    const its = v.map((y, i) => ({ y: +y, n: (x.ind[i] || {}).name || '' })).filter(z => isFinite(z.y) && z.n);
    if (its.length < 2) return '';
    const hi = its.reduce((a, z) => z.y > a.y ? z : a), lo = its.reduce((a, z) => z.y < a.y ? z : a);
    const otra = x.data[1] && (x.data[1].name || '');
    const sinSalto = t => String(t).split('\n').join(' ');
    return `${B(d.name || 'La figura')}: el vértice más fuerte es ${B(sinSalto(hi.n))} (${esc(auto(hi.y))}); el más débil, ${B(sinSalto(lo.n))} (${esc(auto(lo.y))})` + (otra ? `. La línea punteada es ${esc(otra)}.` : '.');
  }
  function leerCalor(x, op) {
    const vs = x.data.map(d => { const v = d && !Array.isArray(d) && typeof d === 'object' ? d.value : d; return Array.isArray(v) ? v : null; }).filter(v => v && isFinite(+v[2]));
    if (vs.length < 2) return '';
    const cx = (arr(op.xAxis)[0] || {}).data || [], cy = (arr(op.yAxis)[0] || {}).data || [];
    const nm = v => [txtCat(cx[v[0]] != null ? cx[v[0]] : v[0]), txtCat(cy[v[1]] != null ? cy[v[1]] : v[1])].join(' · ');
    const hi = vs.reduce((a, v) => +v[2] > +a[2] ? v : a), lo = vs.reduce((a, v) => +v[2] < +a[2] ? v : a);
    return `El valor más alto es ${B(auto(+hi[2]))} en ${esc(nm(hi))}; el más bajo, ${B(auto(+lo[2]))} en ${esc(nm(lo))}.`;
  }

  /* ---------------------------------------------------------------- dónde se escribe */
  (function estilo() {
    if (document.getElementById('etq-estilo')) return;
    const st = document.createElement('style'); st.id = 'etq-estilo';
    st.textContent = '.etq-lectura{font-family:var(--serif,"Newsreader",Georgia,serif);font-style:italic;font-size:14px;line-height:1.45;color:var(--tinta2,var(--text-2,#333));margin:4px 0 6px;max-width:100%;text-wrap:pretty}' +
      '.etq-lectura b{font-style:normal;font-weight:600;color:var(--tinta,var(--text,#0D0D0D));font-family:var(--sans,"IBM Plex Sans",Arial,sans-serif);font-size:13px;font-variant-numeric:tabular-nums}' +
      '.etq-ficha{font-family:var(--sans,"IBM Plex Sans",Arial,sans-serif);font-size:11px;line-height:1.45;color:var(--gris,#666);margin:6px 0 2px;padding-top:5px;border-top:1px solid var(--filete,rgba(0,0,0,.12));letter-spacing:.01em;text-wrap:pretty}' +
      '.etq-ficha b{font-weight:600;color:var(--tinta2,var(--text-2,#333));font-variant:all-small-caps;letter-spacing:.04em;font-size:12px}.etq-ficha .etq-sep{color:#B4BDC2}.etq-ficha .etq-def{font-family:var(--serif,"Newsreader",Georgia,serif);font-style:italic;font-size:11.5px}.etq-ficha:empty{display:none}' +
      '.etq-lectura:empty{display:none}.etq-lectura .etq-ref{display:block;font-style:normal;font-family:var(--sans,"IBM Plex Sans",Arial,sans-serif);font-size:11px;color:var(--gris,#666);margin-top:2px;letter-spacing:.01em}';
    (document.head || document.documentElement).appendChild(st);
  })();
  function escribir(c, dom, html) {
    if (!dom || !dom.parentNode) return;
    let p = dom.previousElementSibling;
    if (p && p.classList.contains('ibcs')) p = p.previousElementSibling;
    if (!(p && p.classList.contains('etq-lectura'))) {
      if (!html) return;
      p = document.createElement('p'); p.className = 'etq-lectura'; p.setAttribute('aria-live', 'polite');
      const ref = dom.previousElementSibling && dom.previousElementSibling.classList.contains('ibcs') ? dom.previousElementSibling : dom;
      dom.parentNode.insertBefore(p, ref);
    }
    if (p.innerHTML !== html) p.innerHTML = html || '';
  }
  function escribirFicha(dom, html) {
    if (!dom || !dom.parentNode) return;
    let p = dom.nextElementSibling;
    if (!(p && p.classList.contains('etq-ficha'))) {
      if (!html) return;
      p = document.createElement('p'); p.className = 'etq-ficha';
      dom.parentNode.insertBefore(p, dom.nextSibling);
    }
    if (p.innerHTML !== html) p.innerHTML = html || '';
  }

  /* si el selector «Mes» cambia y la pantalla no redibuja, se actualizan igual rótulos y lectura */
  document.addEventListener('change', e => { if (e.target && e.target.id === 'mes') setTimeout(() => vivos.forEach(c => { if (c.isDisposed()) vivos.delete(c); else programar(c); }), 60); });

  /* lectura de una cascada armada a mano: pasos [{n, v, total}] y un formato; la usan los gráficos a medida (custom) */
  function cascada(pasos, fv) {
    fv = fv || auto; const ps = (pasos || []).filter(p => p && isFinite(p.v)); if (ps.length < 2) return '';
    const sg = v => (v > 0 ? '+' : v < 0 ? '−' : '') + String(fv(Math.abs(v))).replace(/^[+−-]/, '');
    const a = ps[0], z = ps[ps.length - 1], mov = ps.filter(p => !p.total && !p.tot);
    const mas = mov.filter(p => p.v > 0).sort((x, y) => y.v - x.v)[0], men = mov.filter(p => p.v < 0).sort((x, y) => x.v - y.v)[0];
    return `De ${B(a.n)} (${esc(sg(a.v))}) a ${B(z.n)} (${B(sg(z.v))}).` + (mas ? ` El mayor aporte es ${B(mas.n)}: ${esc(sg(mas.v))}.` : '') + (men ? ` La mayor resta es ${B(men.n)}: ${esc(sg(men.v))}.` : '');
  }
  window.ETQ = { pulir: c => pulir(c), leer, cascada, auto, txtCat, version: '2026-12-03' };
})();
